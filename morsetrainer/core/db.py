"""Die Übungsdaten in einer SQLite-Datenbank (stats/morsetrainer.db).

Tabellen:
    sessions  ein Durchgang: Zeile "config" und, sobald abgeschlossen,
              Zeile "summary" (beide als JSON)
    events    die Zeilen dazwischen ("char", "group"), je Durchgang in
              der Reihenfolge des Schreibens
    digests   Auszug je abgeschlossenem Durchgang für die Diplome (JSON,
              mit Fassung); fehlt er, wird er aus events neu berechnet
    results   Ergebnisse ohne Zeichenstatistik (QSO-Abfrage, Contest …)
    state     Zustände als JSON unter einem Schlüssel (Gesamtstatistik,
              Tagesübung, Diplome, Lernkartei, Übungszeit)
    meta      Verwaltung (z. B. Übernahme der alten JSON-Dateien)

Die Inhalte sind JSON im selben Aufbau wie in den früheren Einzeldateien:
Die Auswertungen arbeiten mit denselben Dictionaries, die Datenbank filtert
nur nach Zeitraum und Modus vor.

Jeder Schreibvorgang wird sofort festgeschrieben (ein Absturz kostet
höchstens die laufende Zeile); mehrere zusammengehörige Änderungen
fasst transaction() zusammen. Zwei Programmfenster auf einem Rechner
dürfen gleichzeitig schreiben (WAL, Wartezeit bei Sperre). Ist die Datei
kaputt, wird sie wie eine kaputte JSON-Datei (core/storage.py) als "<Name>.defekt-<Zeitstempel>"
beiseitegelegt und eine neue begonnen.

Schreibfunktionen werfen bei Fehlern db.Error (Datenbank) oder OSError
(Ordner nicht anlegbar); Lesefunktionen liefern dann leere Ergebnisse."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

DB_FILE_NAME = "morsetrainer.db"
SCHEMA_VERSION = 1
# So lange wartet ein Fenster, wenn das andere gerade schreibt.
BUSY_TIMEOUT_MS = 5000

Error = sqlite3.Error


class SchemaTooNew(sqlite3.OperationalError):
    """Die Datei stammt von einer neueren Programmfassung. Sie bleibt
    unberührt (wie eine gesperrte), das Programm schreibt nicht hinein."""


class MigrationError(sqlite3.OperationalError):
    """Die Migration einer älteren Datei ist gescheitert. Wie bei SchemaTooNew
    bleibt die Datei unberührt: Ein Fehler im Schritt (auch ein
    IntegrityError) macht sie nicht zu einer „kaputten“, die beiseitegelegt
    würde."""


# MIGRATIONS[n](conn) hebt eine Datenbank von Schema n auf n + 1 (nur die
# Änderung, ohne eigene Transaktion); SCHEMA beschreibt den neuesten Stand.
MIGRATIONS = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    start_time TEXT NOT NULL,
    mode TEXT NOT NULL,
    config TEXT NOT NULL,
    summary TEXT
);
CREATE INDEX IF NOT EXISTS sessions_start ON sessions (start_time);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_session ON events (session_id, id);
CREATE TABLE IF NOT EXISTS digests (
    session_id INTEGER PRIMARY KEY REFERENCES sessions (id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY,
    time TEXT NOT NULL,
    mode TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS results_time ON results (time);
CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Eine Verbindung für alle Threads, geschützt durch die Sperre. Die
# Übungen schreiben aus dem Tk-Hauptthread; die Sperre hält auch dann,
# wenn das einmal anders sein sollte.
_lock = threading.RLock()
_path: Optional[Path] = None
_conn: Optional[sqlite3.Connection] = None
_conn_path: Optional[Path] = None
# Zählt jedes Öffnen einer Datenbank mit. Wer Durchgänge nach ihrer id
# zwischenspeichert, erkennt daran eine andere Datei (Tests, Import einer
# Sicherung), in der dieselbe id einen anderen Durchgang meint.
generation = 0
# Wohin die letzte kaputte Datei gelegt wurde (None: nichts beiseitegelegt).
aside_file: Optional[Path] = None
ASIDE_KEY = "aside"  # meta: Tag, an dem eine defekte Datei beiseitegelegt wurde (die neue Datei ist leer)
_failures = {}  # Datei -> "too_new"/"migration": nicht bei jedem Lesen neu öffnen
_depth: int = 0  # Tiefe verschachtelter transaction()-Blöcke
_checkpoint_due: bool = False  # Abgleich der WAL steht aus, bis die äußerste transaction() endet
# Gelesene config/summary abgeschlossener Durchgänge, {id: (config, summary)}:
# Die ändern sich nicht mehr, sessions() muss sie nicht jedes Mal neu aus
# JSON lesen. Gilt nur für die Datei der Generation in _heads_generation.
_heads = {}
_heads_generation: list[Optional[int]] = [None]
# Ebenso die Zeilen abgeschlossener Durchgänge, {id: [Zeilen]}: Die Auswertungen nach einem
# Durchgang lesen dieselben Durchgänge mehrfach (14, 37 und 90 Tage), und das JSON-Lesen ist
# der Hauptteil ihrer Zeit. Begrenzt auf EVENTS_CACHE_MAX Zeilen insgesamt (danach wird nichts
# mehr aufgenommen, bis die Datei wechselt); gilt wie _heads nur für die Datei der Generation.
EVENTS_CACHE_MAX = 50000
_events_cache = {}
_events_cached = [0]  # Zeilen im Zwischenspeicher


def _forget_events(session_id=None) -> None:
    """Zwischenspeicher der Zeilen leeren, oder nur den Durchgang `session_id` entfernen."""
    if session_id is None:
        _events_cache.clear()
        _events_cached[0] = 0
    else:
        _events_cached[0] -= len(_events_cache.pop(session_id, ()))


@dataclass
class Session:
    """Ein gespeicherter Durchgang: Nummer (id), config, summary und auf Wunsch
    seine Zeilen (events)."""
    id: int
    config: dict
    summary: Optional[dict]    # None, solange der Durchgang läuft (oder abgebrochen ist)
    events: Optional[list]     # None, wenn nicht mitgelesen


def path() -> Path:
    """stats/morsetrainer.db, oder die mit use() gesetzte Datei. Folgt
    stats.STATS_DIR, damit Tests mit eigenem Ordner ihre eigene Datenbank
    bekommen."""
    if _path is not None:
        return _path
    from morsetrainer.core import stats  # stats importiert db
    return stats.STATS_DIR / DB_FILE_NAME


def use(new_path) -> None:
    """Auf eine andere Datenbankdatei umschalten (Tests, Import einer
    Sicherung); None = wieder die übliche. Die bisherige wird geschlossen."""
    global _path
    with _lock:
        close()
        _path = Path(new_path) if new_path is not None else None


def close() -> None:
    """Verbindung schließen, z. B. bevor stats/ beim Import ersetzt wird
    (unter Windows ist eine offene Datei gesperrt). Der nächste Zugriff
    öffnet sie wieder."""
    global _conn, _depth
    with _lock:
        _failures.clear()
        _unreadable.clear()
        if _conn is not None:
            try:
                # Ohne Wartezeit: hält ein anderes Fenster die Datei offen,
                # bleibt der Abgleich der WAL eben ihm überlassen.
                _conn.execute("PRAGMA busy_timeout = 0")
                _conn.execute("PRAGMA optimize")
                _conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except Error:
                pass
            try:
                _conn.close()
            except Error:
                pass
        _conn = None
        _depth = 0


def _open(file: Path) -> sqlite3.Connection:
    """Öffnet `file` als Datenbank (WAL, Fremdschlüssel an), legt fehlende
    Tabellen an und prüft die Datei kurz. Wirft Error, wenn sie keine gültige
    Datenbank ist."""
    conn = sqlite3.connect(file, timeout=BUSY_TIMEOUT_MS / 1000, check_same_thread=False,
                           isolation_level=None)
    try:
        # Eine fremde Datei (eingelesene Sicherung) darf mit ihrem Schema keine Funktionen aufrufen.
        conn.execute("PRAGMA trusted_schema = OFF")
        # Eine Datei, die keine Datenbank ist, fällt erst beim ersten Befehl auf.
        if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("quick_check")
        # Eine zu neue Datei bleibt unberührt, auch ihr Journal-Modus.
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise SchemaTooNew(f"Datenbank hat Schema {version}, dieses Programm kennt nur {SCHEMA_VERSION}")
        # WAL braucht gemeinsamen Speicher und arbeitet auf Netzlaufwerken
        # unzuverlässig; dort das klassische Journal (ein Schreiber zur Zeit).
        mode = "DELETE" if _on_network_drive(file) else "WAL"
        try:
            conn.execute(f"PRAGMA journal_mode = {mode}")
        except sqlite3.OperationalError:
            pass  # z. B. ein anderes Fenster hält die Datei noch im alten Modus offen
        # Der Abgleich der WAL (30 bis 80 ms) soll nicht mitten in einer Übung kommen,
        # sondern nach dem Durchgang (finish_session) und beim Schließen.
        conn.execute("PRAGMA wal_autocheckpoint = 0")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        if version == 0:
            conn.executescript(SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        elif version < SCHEMA_VERSION:
            _migrate(conn, file)
    except Error:
        conn.close()
        raise
    return conn


NETWORK_FILESYSTEMS = ("nfs", "nfs4", "cifs", "smb", "smb2", "smb3", "smbfs", "afs", "afpfs", "webdav", "9p",
                       "ceph", "glusterfs", "davfs", "fuse.sshfs", "fuse.gvfsd-fuse", "fuse.rclone", "fuse.s3fs",
                       "vboxsf", "virtiofs", "vmhgfs", "fuse.vmhgfs-fuse")


# So lange darf `mount` (macOS) für die Netzlaufwerk-Erkennung brauchen.
MOUNT_TIMEOUT_S = 3


_OCTAL = re.compile(r"\\([0-7]{3})")


def _octal_char(match: re.Match[str]) -> str:
    return chr(int(match.group(1), 8))


def _unescape_mount(text: str) -> str:
    """/proc/mounts schreibt Leerzeichen, Tabulator, Zeilenumbruch und
    Rückwärtsstrich als dreistellige Oktalzahl (\\040 …)."""
    return _OCTAL.sub(_octal_char, text)


def _run_mount() -> str:
    """Ausgabe von `mount`. Hängt der Befehl (etwa bei einer toten Netzfreigabe),
    wird er nach der Frist beendet und nicht weiter abgewartet: subprocess.run
    wartete nach dem Abbruch ohne Grenze auf sein Ende und fror den Start ein."""
    proc = subprocess.Popen(["mount"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        return proc.communicate(timeout=MOUNT_TIMEOUT_S)[0]
    except subprocess.TimeoutExpired:
        proc.kill()
        raise


def _mount_table() -> list:
    """(Einhängepunkt, Dateisystemtyp) aller eingehängten Laufwerke: aus
    /proc/mounts (Linux) oder der Ausgabe von `mount` (macOS)."""
    if sys.platform == "darwin":
        out = _run_mount()
        # "//nutzer@host/freigabe on /Volumes/freigabe (smbfs, nodev, …)"
        return [(m.group(1), m.group(2)) for m in re.finditer(r"^.* on (/.*) \(([^,)]+)[^)]*\)\s*$", out, re.M)]
    table = []
    with open("/proc/mounts", encoding="utf-8") as mounts:
        for line in mounts:
            parts = line.split()
            if len(parts) > 2:
                table.append((_unescape_mount(parts[1]), parts[2]))
    return table


def _on_network_drive(file: Path) -> bool:
    """Liegt `file` auf einem Netzlaufwerk? Erkannt werden UNC-Pfade (Windows)
    und Netzdateisysteme in der Liste der eingehängten Laufwerke (Linux,
    macOS); sonst gilt "nein"."""
    try:
        resolved = file.resolve()
        text = str(resolved)
        # \\?\C:\… ist ein Langpfad auf einem lokalen Laufwerk, \\?\UNC\… eine Freigabe.
        if text.startswith("\\\\") and (not text.startswith("\\\\?\\") or text.upper().startswith("\\\\?\\UNC\\")):
            return True
        best, kind = "", ""
        for point, fs_type in _mount_table():
            if len(point) >= len(best) and resolved.is_relative_to(point):
                best, kind = point, fs_type
        return kind in NETWORK_FILESYSTEMS
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _migrate(conn: sqlite3.Connection, file: Path) -> None:
    """Hebt eine ältere Datenbank Schritt für Schritt auf SCHEMA_VERSION.
    Jeder Schritt läuft samt neuer user_version in einer Transaktion; bei
    einem Fehler bleibt der Stand vor diesem Schritt, und es geht
    MigrationError weiter (die Datei wird nicht beiseitegelegt). Die Version
    wird unter der Schreibsperre gelesen: Hat ein anderes Programmfenster
    inzwischen migriert, läuft kein Schritt ein zweites Mal. Vor dem ersten
    Schritt bleibt eine Kopie "<Name>.vor-v<Nummer>" liegen."""
    copied = False
    version = None
    while True:
        conn.execute("BEGIN IMMEDIATE")
        try:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version >= SCHEMA_VERSION:
                conn.execute("ROLLBACK")
                return
            if not copied:
                _copy_before_migration(file, version)
                copied = True
            MIGRATIONS[version](conn)
            conn.execute(f"PRAGMA user_version = {version + 1}")
            conn.execute("COMMIT")
        except BaseException as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            if isinstance(exc, Exception):
                raise MigrationError(f"Migration von Schema {version if version is not None else '?'}: {exc!r}") from exc
            raise


def _copy_before_migration(file: Path, version: int) -> None:
    """Stimmige Kopie des Stands vor der Migration nach "<Name>.vor-v<version>".
    Gelesen wird über eine zweite, schreibgeschützte Verbindung: Die
    Schreibsperre der Migration hindert Leser nicht, und die Kopie enthält
    auch, was noch in der WAL steht. Sie entsteht erst unter einem
    Hilfsnamen und ersetzt eine ältere erst, wenn sie geprüft ist."""
    target = file.with_name(f"{file.name}.vor-v{version}")
    partial = target.with_name(target.name + ".tmp")
    source = sqlite3.connect(file.as_uri() + "?mode=ro", uri=True, timeout=BUSY_TIMEOUT_MS / 1000)
    try:
        dest = sqlite3.connect(partial)
        try:
            source.backup(dest)
            if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("Kopie vor der Migration ist beschädigt")
        finally:
            dest.close()
        os.replace(partial, target)
    finally:
        source.close()
        partial.unlink(missing_ok=True)


def _hold_journal(file: Path, suffix: str = "-wal"):
    """Hält das Journal (-wal, im Netzlaufwerk-Modus -journal) mit einem zweiten
    Namen fest: SQLite löscht es
    beim Schließen einer Verbindung, die die Datei nicht öffnen konnte. Liefert
    den Zweitnamen, oder None (kein Journal). Ohne harte Links (FAT, manche
    Netzfreigaben) wird das Journal kopiert. Die Prozessnummer im Namen hält
    zwei Fenster auseinander."""
    wal = file.with_name(file.name + suffix)
    held = wal.with_name(f"{wal.name}.halt{os.getpid()}")
    try:
        held.unlink(missing_ok=True)
        try:
            os.link(wal, held)
        except FileNotFoundError:
            return None
        except OSError:
            shutil.copy2(wal, held)
    except OSError:
        held.unlink(missing_ok=True)  # halb kopiert
        return None
    return held


def _remove_stale_holds(file: Path) -> None:
    """Räumt festgehaltene Journale (-wal.halt<PID>) auf, die ein abgestürzter
    Prozess hinterließ: ältere als ein Tag. Der Name des eigenen Prozesses wird
    ohnehin beim Festhalten ersetzt."""
    cutoff = datetime.now().timestamp() - 24 * 3600
    for held in file.parent.glob(file.name + "-*.halt*"):
        try:
            if held.stat().st_mtime < cutoff:
                held.unlink()
        except OSError:
            pass


def _aside_name(file: Path) -> Path:
    """"<Name>.defekt-<Zeitstempel>", mit Zähler, wenn es den schon gibt."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    aside = file.with_name(f"{file.name}.defekt-{stamp}")
    count = 1
    while aside.exists():
        count += 1
        aside = file.with_name(f"{file.name}.defekt-{stamp}-{count}")
    return aside


def _set_aside(file: Path, held_journal=None, held_rollback=None) -> Path:
    """Legt die Datei als "<Name>.defekt-<Zeitstempel>" beiseite und gibt den
    neuen Pfad zurück. Ihr Journal (`held_journal`, siehe _hold_journal) kommt
    unter dem passenden Namen mit, denn SQLite ordnet es über den Dateinamen zu
    und dort kann noch Nicht-Zurückgeschriebenes stehen; auf die neue Datei
    wirken darf es nicht. Der Wal-Index (-shm) ist wiederherstellbar und wird
    gelöscht. Gleicher Zeitstempel bekommt einen Zähler."""
    aside = _aside_name(file)
    os.replace(file, aside)
    if held_journal is not None:
        try:
            os.replace(held_journal, aside.with_name(aside.name + "-wal"))
        except FileNotFoundError:
            pass  # ein anderes Fenster war schneller
    if held_rollback is not None:  # Netzlaufwerk-Modus: -journal statt -wal
        try:
            os.replace(held_rollback, aside.with_name(aside.name + "-journal"))
        except FileNotFoundError:
            pass
    for suffix in ("-wal", "-shm"):
        file.with_name(file.name + suffix).unlink(missing_ok=True)
    return aside


def _set_aside_orphan_journal(file: Path):
    """Liegt ein Journal (-wal) ohne Hauptdatei da (von Hand gelöscht), gehört es
    zu keiner neuen Datei: als "<Name>.defekt-<Zeit>-wal" beiseitelegen, statt es
    still zu verlieren. Gibt den neuen Pfad zurück, sonst None."""
    wal = file.with_name(file.name + "-wal")
    if file.exists() or not wal.is_file():
        return None
    name = _aside_name(file)
    aside = name.with_name(name.name + "-wal")
    os.replace(wal, aside)
    file.with_name(file.name + "-shm").unlink(missing_ok=True)
    return aside


def _connection() -> sqlite3.Connection:
    """Die offene Verbindung zur aktuellen Datei (path()), bei Bedarf geöffnet.
    Ist die Datei kaputt, wird sie beiseitegelegt und eine neue begonnen; ist
    sie nur gesperrt oder nicht lesbar, bleibt sie unberührt und der Fehler
    geht weiter."""
    global _conn, _conn_path, generation, aside_file
    file = path()
    if _conn is not None and file != _conn_path:
        close()
    if _conn is None:
        aside_file = None
        file.parent.mkdir(parents=True, exist_ok=True)
        _remove_stale_holds(file)
        orphan = _set_aside_orphan_journal(file)
        held = _hold_journal(file)
        held_rollback = _hold_journal(file, "-journal")
        try:
            try:
                _conn = _open(file)
            except sqlite3.OperationalError:
                raise  # gesperrt, keine Rechte …: Datei nicht anrühren
            except sqlite3.DatabaseError:
                aside_file = _set_aside(file, held, held_rollback)
                held = held_rollback = None
                _conn = _open(file)
        finally:
            for rest in (held, held_rollback):
                if rest is not None:
                    rest.unlink(missing_ok=True)
        _conn_path = file
        generation += 1
        if orphan is not None and aside_file is None:
            aside_file = orphan
        if aside_file is not None:
            # Die neue Datei ist leer; die Auto-Sicherung hebt ältere Sicherungen deshalb auf.
            try:
                set_meta(ASIDE_KEY, date.today().isoformat())
            except (Error, OSError):
                pass
    return _conn


def problem():
    """Was beim Öffnen der Datenbank schiefging, für einen Hinweis an die
    Person: "too_new" (Datei von neuerer Programmfassung, bleibt unberührt,
    Lesen zeigt „leer“, Schreiben scheitert), "migration" (Aufwertung einer
    älteren Datei gescheitert, bleibt unberührt), "aside" (Datei war kaputt
    und liegt jetzt beiseite, die Statistik beginnt leer), "unavailable" (Datei
    gesperrt, schreibgeschützt oder nicht zu öffnen, bleibt unberührt, nichts wird
    gespeichert) oder None."""
    with _lock:
        file = path()
        if file in _failures:
            return _failures[file]
        try:
            _connection()
        except SchemaTooNew:
            _failures[file] = "too_new"
            return "too_new"
        except MigrationError:
            _failures[file] = "migration"
            return "migration"
        except (Error, OSError):
            return "unavailable"
    return "aside" if aside_file is not None else None


def too_new() -> bool:
    """True, wenn die Datenbank von einer neueren Programmfassung stammt."""
    return problem() == "too_new"


@contextmanager
def transaction():
    """Alle Schreibvorgänge im Block gemeinsam festschreiben oder bei einem
    Fehler gemeinsam verwerfen (z. B. Zusammenfassung eines Durchgangs,
    Gesamtstatistik und Lernkartei). Darf verschachtelt werden."""
    global _depth, _checkpoint_due
    with _lock:
        conn = _connection()
        if _depth == 0:
            conn.execute("BEGIN IMMEDIATE")
        _depth += 1
        try:
            yield
        except BaseException:
            _depth -= 1
            if _depth == 0 and conn.in_transaction:
                conn.execute("ROLLBACK")
                _heads.clear()  # könnte Verworfenes enthalten
                _forget_events()
                _checkpoint_due = False
            raise
        _depth -= 1
        if _depth == 0:
            try:
                conn.execute("COMMIT")
            except Error:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                _heads.clear()
                _forget_events()
                _checkpoint_due = False
                raise
            if _checkpoint_due:
                _checkpoint_due = False
                _checkpoint()


def _write(sql: str, params=()) -> int:
    """Einen Befehl ausführen (außerhalb von transaction() sofort
    festgeschrieben); liefert die id der eingefügten Zeile."""
    with transaction():
        return _connection().execute(sql, params).lastrowid or 0


def _read(sql: str, params=(), strict: bool = False) -> list:
    """Zeilen der Abfrage; bei einem Fehler leer, mit `strict` wird er
    weitergereicht (wer aus dem Ergebnis Dauerhaftes ableitet, muss
    „nichts da“ von „nicht lesbar“ unterscheiden)."""
    with _lock:
        try:
            return _connection().execute(sql, params).fetchall()
        except (Error, OSError):
            if strict:
                raise
            return []


def _dump(data) -> str:
    return json.dumps(data, ensure_ascii=False)


def _load(text):
    """JSON aus einer Zeile, oder None, wenn sie nicht lesbar ist (von Hand
    verändert, beschädigt)."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


# --- Zustände -----------------------------------------------------------------

# Zustände, die beim letzten Lesen nicht gelesen werden konnten (gesperrt, I/O-Fehler):
# Wer sie nun als „leer“ weiterbearbeitet, würde den echten Stand überschreiben.
_unreadable = set()


def load_state(key: str, default):
    """Inhalt von `key`, oder `default`, wenn er fehlt, nicht lesbar ist
    oder nicht vom Typ von `default` ist. Ein unlesbarer Eintrag wird unter
    "<key>.defekt-<Zeitstempel>" beiseitegelegt statt beim nächsten
    Speichern stillschweigend überschrieben zu werden. Scheitert schon das
    Lesen der Datenbank, steht `default` für „unbekannt“: save_state
    verweigert dann das Speichern, bis ein Lesen gelingt."""
    try:
        rows = _read("SELECT data FROM state WHERE key = ?", (key,), strict=True)
    except (Error, OSError):
        _unreadable.add(key)
        return default
    _unreadable.discard(key)
    if not rows:
        return default
    data = _load(rows[0][0])
    if not isinstance(data, type(default)):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            _write("UPDATE state SET key = ? WHERE key = ?", (f"{key}.defekt-{stamp}", key))
        except (Error, OSError):
            pass
        return default
    return data


def save_state(key: str, data) -> None:
    """Speichert `data` als JSON unter `key` in der Tabelle state (ersetzt
    einen vorhandenen Eintrag). Wirft Error, wenn `key` beim letzten Lesen
    nicht gelesen werden konnte: `data` ginge dann von einem leeren Stand aus."""
    if key in _unreadable:
        with _lock:
            _connection()  # liegt es an der Datei, kommt ihr eigener Fehler (SchemaTooNew, OSError …)
        raise sqlite3.OperationalError(f"{key}: beim Lesen nicht verfügbar, nicht überschrieben")
    _write("INSERT INTO state (key, data) VALUES (?, ?) "
           "ON CONFLICT (key) DO UPDATE SET data = excluded.data", (key, _dump(data)))


def delete_state(key: str) -> None:
    """Löscht den Eintrag `key` aus der Tabelle state."""
    _write("DELETE FROM state WHERE key = ?", (key,))


# --- Durchgänge ---------------------------------------------------------------

def start_session(config: dict) -> int:
    """Legt einen Durchgang an; `config` braucht "start_time" (ISO) und
    "mode". Liefert seine id."""
    return _write("INSERT INTO sessions (start_time, mode, config) VALUES (?, ?, ?)",
                  (config["start_time"], config["mode"], _dump(config)))


def add_event(session_id: int, entry: dict) -> None:
    """Eine Zeile ("type": "char" oder "group") an den Durchgang anhängen."""
    _write("INSERT INTO events (session_id, type, data) VALUES (?, ?, ?)",
           (session_id, entry.get("type", ""), _dump(entry)))


def finish_session(session_id: int, summary: dict) -> None:
    """Schließt den Durchgang `session_id` mit seiner Zusammenfassung ab."""
    _heads.pop(session_id, None)
    _forget_events(session_id)
    _write("UPDATE sessions SET summary = ? WHERE id = ?", (_dump(summary), session_id))
    _request_checkpoint()


def _request_checkpoint() -> None:
    """WAL abgleichen, sobald keine Transaktion mehr offen ist (SQLite verweigert
    den Abgleich mitten in einer Schreibtransaktion; die Automatik ist aus)."""
    global _checkpoint_due
    with _lock:
        if _depth > 0:
            _checkpoint_due = True
            return
    _checkpoint()


def _checkpoint() -> None:
    """WAL in die Datei übernehmen, ohne auf andere Fenster zu warten; gelingt
    es nicht, holt es das nächste Mal oder close() nach."""
    with _lock:
        try:
            _connection().execute("PRAGMA wal_checkpoint(PASSIVE)")
        except (Error, OSError):
            pass


def unfinished_sessions() -> list:
    """[(id, config)] der Durchgänge ohne Zusammenfassung: laufende, abgestürzte
    und hart beendete."""
    out = []
    for session_id, text in _read("SELECT id, config FROM sessions WHERE summary IS NULL ORDER BY start_time, id"):
        config = _load(text)
        if isinstance(config, dict):
            out.append((session_id, config))
    return out


def latest_start():
    """Startzeit (ISO) des zuletzt begonnenen Durchgangs, oder None."""
    rows = _read("SELECT MAX(start_time) FROM sessions")
    return rows[0][0] if rows else None


def is_finished(session_id: int) -> bool:
    """Hat der Durchgang schon eine Zusammenfassung (strict: ein Lesefehler wird gemeldet)?"""
    rows = _read("SELECT summary IS NOT NULL FROM sessions WHERE id = ?", (session_id,), strict=True)
    return bool(rows and rows[0][0])


def delete_session(session_id: int) -> None:
    """Durchgang samt Zeilen entfernen (z. B. ohne ein einziges Zeichen)."""
    _heads.pop(session_id, None)  # SQLite kann die Nummer neu vergeben
    _forget_events(session_id)
    _write("DELETE FROM sessions WHERE id = ?", (session_id,))


def _day_bound(value) -> str:
    return value.isoformat() if isinstance(value, (date, datetime)) else str(value)


def sessions(since=None, until=None, mode=None, events=False) -> list:
    """Durchgänge nach Startzeit, auch nicht abgeschlossene (summary None).
    `since`: Datum oder Zeitpunkt, ab dem (einschließlich); `until`: Tag,
    bis zu dem (einschließlich); `mode`: nur dieser Modus. `events=True`
    liest die Zeilen dazwischen mit. Unlesbare Zeilen fallen weg.
    config und summary abgeschlossener Durchgänge kommen aus einem
    Zwischenspeicher und werden von allen Aufrufern geteilt: nicht ändern. Das gilt auch für
    die Zeilen (`events`) abgeschlossener Durchgänge."""
    where, params = [], []
    if since is not None:
        where.append("start_time >= ?")
        params.append(_day_bound(since))
    if until is not None:
        where.append("substr(start_time, 1, 10) <= ?")
        params.append(_day_bound(until)[:10])
    if mode is not None:
        where.append("mode = ?")
        params.append(mode)
    sql = "SELECT id, summary IS NOT NULL FROM sessions"
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = _read(sql + " ORDER BY start_time, id", params)
    gen = generation  # erst nach _read: das Öffnen kann sie hochzählen
    if _heads_generation[0] != gen:
        _heads.clear()
        _forget_events()
        _heads_generation[0] = gen
    missing = [session_id for session_id, finished in rows if not finished or session_id not in _heads]
    fetched = {}
    for start in range(0, len(missing), 500):
        chunk = missing[start:start + 500]
        for session_id, config_text, summary_text in _read(
                f"SELECT id, config, summary FROM sessions WHERE id IN ({','.join('?' * len(chunk))})", chunk):
            config = _load(config_text)
            summary = _load(summary_text) if summary_text is not None else None
            head = (config if isinstance(config, dict) else None, summary if isinstance(summary, dict) else None)
            fetched[session_id] = head
            if summary_text is not None:
                _heads[session_id] = head
    out = []
    for session_id, finished in rows:
        config, summary = fetched.get(session_id) or _heads.get(session_id, (None, None))
        if config is not None:
            out.append(Session(session_id, config, summary, None))
    if events and out:
        finished_ids = {session_id for session_id, finished in rows if finished}
        todo = [s.id for s in out if s.id not in _events_cache or s.id not in finished_ids]
        readable = True
        try:
            by_id = events_by_session(todo, strict=True) if todo else {}
        except (Error, OSError):
            # Dieses Mal ohne Zeilen, aber nicht merken: sonst blieben sie bis zum Programmende leer.
            by_id, readable = {session_id: [] for session_id in todo}, False
        for s in out:
            if s.id in by_id:
                s.events = by_id[s.id]
                if readable and s.id in finished_ids and _events_cached[0] + len(s.events) <= EVENTS_CACHE_MAX:
                    _events_cache[s.id] = s.events
                    _events_cached[0] += len(s.events)
            else:
                s.events = _events_cache[s.id]
    return out


def events_by_session(ids, strict: bool = False) -> dict:
    """{id: [Zeilen in der Reihenfolge des Schreibens]} der Durchgänge `ids`;
    `strict`: Lesefehler weiterreichen statt leere Listen."""
    by_id = {session_id: [] for session_id in ids}
    ids = list(by_id)
    # In Stücken, damit die Zahl der Platzhalter die Grenze von SQLite nicht reißt.
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        rows = _read(f"SELECT session_id, data FROM events WHERE session_id IN "
                     f"({','.join('?' * len(chunk))}) ORDER BY session_id, id", chunk, strict)
        for session_id, text in rows:
            entry = _load(text)
            if isinstance(entry, dict):
                by_id[session_id].append(entry)
    return by_id


def digests(ids, version: int) -> dict:
    """{id: Auszug} der Durchgänge `ids`, nur in der Fassung `version`;
    unlesbare fehlen."""
    out = {}
    ids = list(ids)
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        for session_id, text in _read(f"SELECT session_id, data FROM digests WHERE version = ? AND session_id IN "
                                      f"({','.join('?' * len(chunk))})", [version, *chunk]):
            entry = _load(text)
            if isinstance(entry, dict):
                out[session_id] = entry
    return out


# Auszüge sind nur ein Vorrat: Schreibt gerade ein anderes Programmfenster,
# lieber verzichten als das Fenster BUSY_TIMEOUT_MS lang anhalten.
DIGEST_BUSY_TIMEOUT_MS = 200


def save_digests(items: dict, version: int) -> None:
    """{id: Auszug} in der Fassung `version` speichern (ersetzt ältere).
    Wartet höchstens DIGEST_BUSY_TIMEOUT_MS auf eine Sperre."""
    with _lock:
        conn = _connection()
        conn.execute(f"PRAGMA busy_timeout = {DIGEST_BUSY_TIMEOUT_MS}")
        try:
            with transaction():
                conn.executemany("INSERT OR REPLACE INTO digests (session_id, version, data) VALUES (?, ?, ?)",
                                 [(session_id, version, _dump(data)) for session_id, data in items.items()])
        finally:
            conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")


def session_events(session_id: int) -> list:
    """Die Zeilen eines Durchgangs in der Reihenfolge des Schreibens."""
    entries = (_load(text) for (text,) in
               _read("SELECT data FROM events WHERE session_id = ? ORDER BY id", (session_id,)))
    return [e for e in entries if isinstance(e, dict)]


# --- Ergebnisse ---------------------------------------------------------------

def add_result(entry: dict) -> None:
    """`entry` braucht "time" (ISO) und "mode"."""
    _write("INSERT INTO results (time, mode, data) VALUES (?, ?, ?)",
           (entry["time"], entry["mode"], _dump(entry)))


def results() -> list:
    """Alle Ergebnisse in der Reihenfolge des Schreibens."""
    entries = (_load(text) for (text,) in _read("SELECT data FROM results ORDER BY id"))
    return [e for e in entries if isinstance(e, dict)]


# --- Verwaltung ---------------------------------------------------------------

def get_meta(key: str):
    """Verwaltungswert `key` aus der Tabelle meta, oder None."""
    rows = _read("SELECT value FROM meta WHERE key = ?", (key,))
    return rows[0][0] if rows else None


def set_meta(key: str, value: str) -> None:
    """Setzt den Verwaltungswert `key` in der Tabelle meta."""
    _write("INSERT INTO meta (key, value) VALUES (?, ?) "
           "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, value))
