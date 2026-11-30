"""Sicheres Schreiben und Lesen von JSON-Dateien (window_state.json; beim
Übernehmen alter Daten auch die früheren Dateien in stats/).

Geschrieben wird erst in eine Nachbardatei, die dann per os.replace die
alte ersetzt: Bricht das Schreiben ab (Absturz, Stromausfall, volle
Platte), bleibt die bisherige Datei vollständig erhalten statt halb
überschrieben. Ist eine Datei trotzdem kaputt, wird sie beim Laden als
"<Name>.defekt-<Zeitstempel>" beiseitegelegt, statt das Programm am Start
zu hindern oder beim nächsten Speichern stillschweigend überschrieben zu
werden."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Container, TypeGuard


def write_text_atomic(path: Path, text: str) -> None:
    """Wirft OSError, wenn das Schreiben scheitert; `path` bleibt dann
    unverändert. Die Nachbardatei hat einen eigenen Namen je Aufruf: Laufen
    zwei Programmfenster (Trainer und Teilnehmer zum Ausprobieren auf einem
    Rechner), schreiben sie sonst gleichzeitig in dieselbe .tmp-Datei."""
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    tmp = Path(name)
    try:
        with open(fd, "w", encoding="utf-8") as fp:
            fp.write(text)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def write_json_atomic(path: Path, data, **dump_options) -> None:
    """Schreibt `data` als JSON nach `path`, sicher gegen Abbruch
    (write_text_atomic); `dump_options` gehen an json.dumps."""
    write_text_atomic(path, json.dumps(data, ensure_ascii=False, **dump_options))


def load_json(path: Path, default):
    """Inhalt von `path`, oder `default`, wenn die Datei fehlt, nicht lesbar
    ist oder nicht vom Typ von `default` ist. Kaputte Dateien werden
    beiseitegelegt (siehe Moduldoku)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:  # fehlt oder nicht lesbar
        return default
    except UnicodeDecodeError:
        _set_aside(path)
        return default
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        _set_aside(path)
        return default
    if not isinstance(data, type(default)):
        _set_aside(path)
        return default
    return data


def is_key(value: object, table: Container[str]) -> TypeGuard[str]:
    """Ist `value` ein Text, der in `table` (Wörterbuch) vorkommt? Gespeicherte
    Einstellungen können beliebiges JSON enthalten; `[] in {...}` würde sonst
    mit einem TypeError abbrechen."""
    return isinstance(value, str) and value in table


def _set_aside(path: Path) -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        os.replace(path, path.with_name(f"{path.name}.defekt-{stamp}"))
    except OSError:
        pass


def system_env() -> dict:
    """Umgebung für Programme des Systems (xdg-open, gsettings, pactl): Als AppImage/PyInstaller
    zeigt LD_LIBRARY_PATH auf die mitgelieferten Bibliotheken, mit denen ein Programm des Systems
    womöglich nicht startet oder abstürzt. Den ursprünglichen Wert hat der PyInstaller-Starter
    aufbewahrt."""
    env = dict(os.environ)
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def open_with_system(path) -> None:
    """Öffnet `path` mit dem Standardprogramm des Systems (Editor, Browser,
    bei einem Ordner der Dateimanager). Wirft OSError, wenn das nicht geht."""
    if sys.platform == "win32":
        os.startfile(path)
        return
    command = ["open" if sys.platform == "darwin" else "xdg-open", str(path)]
    subprocess.Popen(command, env=system_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
