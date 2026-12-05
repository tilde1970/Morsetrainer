"""Abgleich der Übungsdaten zwischen mehreren Geräten über einen Ordner, den
etwa Nextcloud synchron hält.

Die laufende Datenbank wird nie selbst synchronisiert. Beim Beenden schreibt
write() eine Sicherung (core/backup.py) als REMOTE_NAME in den Ordner; jede
trägt eine eigene Nummer (sync_id) und die ihrer Vorgänger. check() prüft beim
Start, was zu tun ist, take_over() liest den Stand ein. Zusammengeführt wird
nichts: Wurde auf beiden Seiten geübt, entscheidet der Benutzer.

Die Herkunft steht in der Datenbank selbst (meta, CHAIN_KEY). Überschrieben
wird ein Stand im Ordner nur, wenn die eigene Datenbank von ihm abstammt: Eine
neue, leere, ersetzte oder aus einer alten Sicherung eingelesene tut das nicht.

Ordner und Haken stehen in CONFIG_NAME im Datenordner; diese Datei gehört zum
Gerät und ist in keiner Sicherung."""
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import tempfile
import time
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from morsetrainer import DATA_DIR, i18n
from morsetrainer.core import backup, db, storage

CONFIG_NAME = "abgleich.json"
REMOTE_NAME = "morsetrainer-abgleich.zip"
PREVIOUS_NAME = "morsetrainer-abgleich-vorher.zip"  # der Stand vor dem letzten Schreiben
PLACEHOLDER_SUFFIX = ".nextcloud"  # virtuelle Datei: noch nicht geladen
STATE_NAME = "window_state.json"
CHAIN_KEY = "sync_chain"  # meta: Nummern der Stände, aus denen die Datenbank entstanden ist
CHAIN_MAX = 300
# Sicherungen im Datenordner: vor einer Übernahme, und die verworfene Seite eines Konflikts.
BEFORE_TAKE_OVER = "vor-abgleich"
DISCARDED = "vor-konflikt"
BEFORE_TAKE_OVER_KEEP = 20
DISCARDED_KEEP = 10
STALE_TMP_S = 3600  # so alt muss eine liegengebliebene Hilfsdatei im Ordner sein, bevor sie weg darf

# Einstellungen, die zum Lernstand gehören und immer mitwandern.
ALWAYS_SHARED = ("charset", "wpm", "farnsworth_enabled", "farnsworth_wpm", "daily_goal", "daily_qso",
                 "daily_relaxed", "station_call", "station_name", "station_locator")
# Einträge in window_state.json, die immer beim Gerät bleiben.
LOCAL_STATE = ("geometry", "header_open", "one_by_one", "seen_version", "update_declined", "update_declined_on")
# Tabellen, deren Inhalt den Lernstand ausmacht (digests lässt sich neu berechnen, meta ist Verwaltung).
TABLES = {"sessions": "id", "events": "id", "results": "id", "state": "key"}

# Befunde von check()
UNREACHABLE = "unreachable"  # Ordner nicht da
UNREADABLE = "unreadable"    # Datei im Ordner ist keine lesbare Sicherung (auch noch nicht geladen)
TOO_NEW = "too_new"          # Datenbank im Ordner kann diese Fassung nicht lesen
NEWER = "newer"              # Nachfolger des eigenen Stands, hier nicht geübt
CONFLICT = "conflict"        # beide Stände passen nicht zueinander
MISSING = "missing"          # hier wurde abgeglichen, im Ordner liegt nichts mehr
BROKEN = "broken"            # CONFIG_NAME war beschädigt, der Abgleich ist aus

# Ergebnisse von write()
FOREIGN = "foreign"          # nicht geschrieben: Die eigenen Daten stammen nicht von dem Stand im Ordner ab
WRITTEN = "written"


class Replaced(Exception):
    """Beim Übernehmen scheiterte etwas, nachdem die Daten schon ersetzt waren."""


@dataclass
class Config:
    folder: Optional[Path] = None
    settings: bool = False          # Haken „Einstellungen mit abgleichen“
    synced: Optional[str] = None    # sync_id des zuletzt gelesenen, geschriebenen oder verworfenen Stands
    digest: Optional[str] = None    # Fingerabdruck aller abgeglichenen Daten beim letzten Abgleich
    learning: Optional[str] = None  # ebenso, nur Lernstand
    last: Optional[str] = None      # Zeitpunkt des letzten Abgleichs (ISO)


@dataclass
class Status:
    kind: Optional[str] = None      # None: nichts zu tun
    info: Optional[dict] = None     # Kopfdaten der Datei im Ordner
    copies: tuple = ()              # Namen von Konfliktkopien im Ordner


def load_config(data_dir: Path = DATA_DIR) -> Config:
    data = storage.load_json(data_dir / CONFIG_NAME, {})

    def text(key):
        value = data.get(key)
        return value if isinstance(value, str) and value else None

    folder = text("folder")
    return Config(Path(folder) if folder else None, data.get("settings") is True,
                  text("synced"), text("digest"), text("learning"), text("last"))


def save_config(config: Config, data_dir: Path = DATA_DIR) -> None:
    """Wirft OSError, wenn das Schreiben scheitert."""
    storage.write_json_atomic(data_dir / CONFIG_NAME, {
        "folder": str(config.folder) if config.folder else None, "settings": config.settings,
        "synced": config.synced, "digest": config.digest, "learning": config.learning,
        "last": config.last}, indent=2)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _database(data_dir: Path) -> Path:
    return data_dir / backup.STATS / db.DB_FILE_NAME


def _query(database: Path, sql: str):
    """Alle Zeilen von `sql`, nur lesend (legt nichts an). Wirft OSError."""
    try:
        conn = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=db.BUSY_TIMEOUT_MS / 1000)
        try:
            yield from conn.execute(sql)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise OSError(f"{database.name}: {exc}") from exc


def chain(data_dir: Path = DATA_DIR) -> list:
    """Herkunft der eigenen Datenbank, älteste Nummer zuerst; leer, wenn sie
    keine hat oder sich nicht lesen lässt."""
    database = _database(data_dir)
    if not database.is_file():
        return []
    try:
        rows = list(_query(database, f"SELECT value FROM meta WHERE key = '{CHAIN_KEY}'"))
        value = json.loads(rows[0][0]) if rows else []
    except (OSError, ValueError, TypeError):
        return []
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _set_chain(ids: list) -> None:
    """Wirft OSError."""
    try:
        db.set_meta(CHAIN_KEY, json.dumps(ids[-CHAIN_MAX:]))
    except sqlite3.Error as exc:
        raise OSError(str(exc)) from exc


def _ancestors(info: dict) -> list:
    value = info.get("ancestors")
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _descends(mine: list, config: Config, info: dict) -> bool:
    """Stammt die eigene Datenbank vom Stand im Ordner ab (oder ist sie er)?
    Die zweite Bedingung deckt ein Schreiben ab, das nach dem Eintrag der
    neuen Nummer abbrach."""
    theirs = info["sync_id"]
    return bool(mine) and (mine[-1] == theirs or (config.synced == theirs and theirs in mine))


def fingerprints(data_dir: Path = DATA_DIR) -> tuple:
    """(alles Abgeglichene, nur Lernstand) als Fingerabdrücke. Lernstand:
    Datenbank, ALWAYS_SHARED, Wort- und Rufzeichenliste; dazu kommen die
    übrigen nicht gerätegebundenen Einstellungen. Wirft OSError."""
    learning = hashlib.sha256()
    database = _database(data_dir)
    if database.is_file():
        for table, order in TABLES.items():
            learning.update(table.encode())
            for row in _query(database, f"SELECT * FROM {table} ORDER BY {order}"):
                learning.update(repr(row).encode("utf-8", "backslashreplace"))
    state = {k: v for k, v in _state(data_dir / STATE_NAME).items() if k not in LOCAL_STATE}
    shared = state.get("shared")
    shared = shared if isinstance(shared, dict) else {}
    learning.update(json.dumps({k: shared[k] for k in ALWAYS_SHARED if k in shared}, sort_keys=True).encode())
    for name in ("woerter.txt", "callsigns.scp"):
        path = data_dir / name
        if path.is_file():
            learning.update(name.encode() + path.read_bytes())
    everything = learning.copy()
    everything.update(json.dumps(state, sort_keys=True).encode())
    return everything.hexdigest(), learning.hexdigest()


def remote_info(folder: Path) -> Optional[dict]:
    """Kopfdaten des Stands im Ordner, None, wenn dort keiner liegt. Wirft
    backup.BackupError, wenn die Datei sich nicht als Stand lesen lässt oder
    erst als Platzhalter da ist."""
    path = folder / REMOTE_NAME
    if (folder / (REMOTE_NAME + PLACEHOLDER_SUFFIX)).exists():
        raise backup.BackupError("placeholder")
    if not path.exists():
        return None
    info = backup.read_info(path)
    if not isinstance(info.get("sync_id"), str):
        raise backup.BackupError("sync_id")
    return info


def too_new(info: dict) -> bool:
    schema = info.get("schema")
    return isinstance(schema, int) and schema > db.SCHEMA_VERSION


def conflict_copies(folder: Path) -> tuple:
    """Namen weiterer Abgleichdateien, etwa „… (conflicted copy …).zip“."""
    stem = Path(REMOTE_NAME).stem
    try:
        return tuple(sorted(p.name for p in folder.glob(f"{stem}*.zip")
                            if p.name not in (REMOTE_NAME, PREVIOUS_NAME)))
    except OSError:
        return ()


def check(data_dir: Path = DATA_DIR) -> Status:
    """Was beim Start zu tun ist. Vor allem anderen aufrufen, was die Daten
    verändern könnte. Haben sich im Ordner nur Einstellungen geändert und hier
    der Lernstand, wird ohne Frage der eigene behalten (_keep_mine)."""
    existed = (data_dir / CONFIG_NAME).is_file()
    config = load_config(data_dir)
    if config.folder is None:
        return Status(BROKEN if existed and not (data_dir / CONFIG_NAME).exists() else None)
    if not config.folder.is_dir():
        return Status(UNREACHABLE)
    copies = conflict_copies(config.folder)
    try:
        info = remote_info(config.folder)
    except backup.BackupError:
        return Status(UNREADABLE, copies=copies)
    if info is None:
        return Status(MISSING if config.synced else None, copies=copies)
    if too_new(info):
        return Status(TOO_NEW, info, copies)
    mine = chain(data_dir)
    if _descends(mine, config, info):
        return Status(copies=copies)
    successor = bool(mine) and mine[-1] == config.synced and config.synced in _ancestors(info)
    try:
        changed = fingerprints(data_dir)[1] != config.learning
    except OSError:
        changed = True
    if successor and not changed:
        return Status(NEWER, info, copies)
    if successor and config.learning and info.get("learning") == config.learning:
        try:
            _keep_mine(data_dir, config, info)
            return Status(copies=copies)
        except (OSError, backup.BackupError, *backup.ZIP_ERRORS):
            pass  # dann entscheidet der Benutzer
    return Status(CONFLICT, info, copies)


def _keep_mine(data_dir: Path, config: Config, info: dict) -> None:
    """Der Stand im Ordner bringt nur andere Einstellungen: ihn als gesehen
    verbuchen und, mit Haken, die Einstellungen übernehmen. Die Sprache bleibt,
    sie steht beim Start schon fest."""
    if config.settings:
        with zipfile.ZipFile(config.folder / REMOTE_NAME) as archive:
            theirs = json.loads(archive.read(STATE_NAME).decode("utf-8"))
        mine = _state(data_dir / STATE_NAME)
        if isinstance(theirs, dict) and mine:
            merged = merged_state(mine, theirs, True)
            # Lernstand und Sprache vom eigenen Gerät zurücksetzen.
            own, shared = mine.get("shared"), merged.get("shared")
            own = own if isinstance(own, dict) else {}
            shared = dict(shared) if isinstance(shared, dict) else {}
            for key in ALWAYS_SHARED:
                shared.pop(key, None)
            shared.update({k: own[k] for k in ALWAYS_SHARED if k in own})
            merged["shared"] = shared
            if i18n.SETTING_KEY in mine:
                merged[i18n.SETTING_KEY] = mine[i18n.SETTING_KEY]
            storage.write_json_atomic(data_dir / STATE_NAME, merged, indent=2)
    _adopt(data_dir, config, info)


def _adopt(data_dir: Path, config: Config, info: dict) -> None:
    """Die eigene Datenbank als Nachfolger des Stands im Ordner führen: Das
    nächste write() darf ihn überschreiben."""
    _set_chain(_ancestors(info) + [info["sync_id"]])
    config.synced, config.digest = info["sync_id"], None
    save_config(config, data_dir)


def _stamped(data_dir: Path, prefix: str) -> Path:
    return data_dir / f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.zip"


def replace_remote(data_dir: Path = DATA_DIR) -> None:
    """Der Benutzer will den Stand im Ordner mit dem eigenen ersetzen. Der
    verworfene bleibt als DISCARDED-…zip im Datenordner. Wirft OSError oder
    backup.BackupError; ein Stand einer neueren Fassung wird nie ersetzt."""
    config = load_config(data_dir)
    info = remote_info(config.folder) if config.folder else None
    if info is None:  # nichts mehr da: neu anlegen lassen
        config.synced = config.digest = None
        save_config(config, data_dir)
        return
    if too_new(info):
        raise backup.BackupError("schema")
    shutil.copyfile(config.folder / REMOTE_NAME, _stamped(data_dir, DISCARDED))
    backup.prune_copies(data_dir, DISCARDED, DISCARDED_KEEP)
    _adopt(data_dir, config, info)


def _remove_stale_tmp(folder: Path) -> None:
    """Reste eines hart beendeten Schreibens enthalten persönliche Daten."""
    for name in (REMOTE_NAME, PREVIOUS_NAME):
        for path in folder.glob(f"{name}.tmp*"):
            try:
                if time.time() - path.stat().st_mtime > STALE_TMP_S:
                    path.unlink()
            except OSError:
                pass


def write(version: str, data_dir: Path = DATA_DIR) -> Optional[str]:
    """Den eigenen Stand in den Ordner schreiben, wenn er sich geändert hat.
    Gibt WRITTEN, FOREIGN, MISSING, UNREADABLE oder None (nichts zu tun)
    zurück. Wirft OSError, wenn der Ordner fehlt oder das Schreiben scheitert."""
    config = load_config(data_dir)
    database = _database(data_dir)
    # Erst nach der Datei fragen: db.problem() legt eine fehlende an.
    if config.folder is None or not database.is_file() or db.aside_file is not None or db.problem():
        return None
    if not config.folder.is_dir():
        raise FileNotFoundError(str(config.folder))
    try:
        info = remote_info(config.folder)
    except backup.BackupError:
        return UNREADABLE
    mine = chain(data_dir)
    if info is None:
        if config.synced:
            return MISSING
    elif too_new(info) or not _descends(mine, config, info):
        return FOREIGN
    digest, learning = fingerprints(data_dir)
    if info is not None and digest == config.digest:
        return None
    target = config.folder / REMOTE_NAME
    _remove_stale_tmp(config.folder)
    if info is not None:
        previous = config.folder / PREVIOUS_NAME
        tmp = previous.with_name(f"{previous.name}.tmp{os.getpid()}")
        try:
            shutil.copyfile(target, tmp)
            os.replace(tmp, previous)
        finally:
            tmp.unlink(missing_ok=True)
    sync_id = uuid.uuid4().hex
    _set_chain(mine + [sync_id])  # vor dem Schnappschuss, damit er seine Nummer trägt
    backup.export_data(target, version, data_dir, extra={
        "sync_id": sync_id, "ancestors": mine[-CHAIN_MAX:], "learning": learning,
        "device": socket.gethostname(), "schema": db.SCHEMA_VERSION})
    config.synced, config.digest, config.learning, config.last = sync_id, digest, learning, _now()
    save_config(config, data_dir)
    return WRITTEN


def merged_state(mine: dict, theirs: dict, with_settings: bool) -> dict:
    """window_state.json nach dem Übernehmen: Gerätegebundenes bleibt, der
    Lernstand kommt aus dem Ordner, alles Übrige nur `with_settings`."""
    if with_settings:
        result = {k: v for k, v in theirs.items() if k not in LOCAL_STATE}
        result.update({k: mine[k] for k in LOCAL_STATE if k in mine})
        return result
    result = dict(mine)
    own, other = mine.get("shared"), theirs.get("shared")
    shared = dict(own) if isinstance(own, dict) else {}
    if isinstance(other, dict):
        shared.update({k: other[k] for k in ALWAYS_SHARED if k in other})
    result["shared"] = shared
    return result


def take_over(version: str, data_dir: Path = DATA_DIR, conflict: bool = False) -> None:
    """Den Stand aus dem Ordner einlesen. Der bisherige bleibt im Datenordner
    (BEFORE_TAKE_OVER, im Konflikt DISCARDED). Danach muss das Programm neu
    starten, ohne seine Einstellungen zu speichern. Wirft OSError oder
    backup.BackupError, wenn nichts ersetzt wurde, sonst Replaced."""
    config = load_config(data_dir)
    if config.folder is None:
        raise backup.BackupError("folder")
    mine = _state(data_dir / STATE_NAME)

    def merge_settings(staging: Path) -> None:
        # Noch im Zwischenlager: So liegen nie die ungefilterten Einstellungen im Datenordner.
        if (staging / STATE_NAME).is_file():
            merged = merged_state(mine, _state(staging / STATE_NAME), config.settings)
            storage.write_json_atomic(staging / STATE_NAME, merged, indent=2)

    with tempfile.TemporaryDirectory(dir=data_dir, prefix=backup.WORK_PREFIXES[1]) as work:
        # Eine eigene Kopie: Die Datei im Ordner kann sich währenddessen ändern.
        source = Path(work) / REMOTE_NAME
        shutil.copyfile(config.folder / REMOTE_NAME, source)
        info = backup.read_info(source)
        if too_new(info) or not isinstance(info.get("sync_id"), str):
            raise backup.BackupError("schema")
        try:
            backup.import_data(source, version, data_dir, prefix=DISCARDED if conflict else BEFORE_TAKE_OVER,
                               keep=DISCARDED_KEEP if conflict else BEFORE_TAKE_OVER_KEEP, adjust=merge_settings)
        except (OSError, backup.BackupError) as exc:
            if chain(data_dir)[-1:] == [info["sync_id"]]:
                raise Replaced(str(exc)) from exc
            raise
    try:
        config.synced, config.last = info["sync_id"], _now()
        config.digest, config.learning = fingerprints(data_dir)
        save_config(config, data_dir)
    except OSError as exc:
        raise Replaced(str(exc)) from exc
