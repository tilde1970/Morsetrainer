"""Fehlerprotokoll für unerwartete Fehler (Programmfehler).

exe und AppImage laufen ohne Konsole: Ein Fehler in einem Knopf oder
einem Hintergrund-Thread wäre sonst unsichtbar – es passiert einfach
nichts. record() hängt den Traceback an fehler.log im Datenverzeichnis
an; das Hauptfenster zeigt dann einmal, wo die Datei liegt, damit sie
einem Fehlerbericht beigelegt werden kann.

Erwartete Fehler (kein Audiogerät, Datei nicht schreibbar, kein Netz)
behandeln die Module selbst; hier landet nur, was keiner erwartet hat."""
import threading
import traceback
from datetime import datetime
from typing import Optional

from morsetrainer import DATA_DIR

LOG_FILE = DATA_DIR / "fehler.log"
# Größer wird die Datei nicht: Sie wird dann neu begonnen.
MAX_BYTES = 1 << 20

_lock = threading.Lock()
# Zahl der protokollierten Fehler, die das Hauptfenster noch nicht gemeldet hat.
unseen = 0
# Kurzfassung des letzten Fehlers, der nicht ins Protokoll geschrieben werden konnte (sonst None).
unwritten: Optional[str] = None


def record(exc_type, exc, tb, version="", quiet=False) -> bool:
    """Schreibt den Fehler ins Protokoll. False, wenn das nicht ging. `quiet`: nur
    protokollieren, das Hauptfenster meldet ihn nicht (erwartbare Fehler wie eine
    gesperrte Datenbank, bei denen die Übung weitergeht)."""
    global unseen, unwritten
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        from morsetrainer.core import audio
        text = f"Tonausgabe: {audio.active_path()}\n{text}"
    except Exception:  # der Eintrag zählt mehr als diese Zeile
        pass
    stamp = datetime.now().isoformat(sep=" ", timespec="seconds")
    with _lock:
        if not quiet:
            unseen += 1
        try:
            mode = "w" if LOG_FILE.exists() and LOG_FILE.stat().st_size > MAX_BYTES else "a"
            with open(LOG_FILE, mode, encoding="utf-8") as fp:
                fp.write(f"--- {stamp} Morsetrainer {version} ---\n{text}\n")
        except OSError as err:
            unwritten = "".join(traceback.format_exception_only(type(err), err)).strip()
            return False
        unwritten = None
    return True


def take_unseen() -> int:
    """Zahl der neuen Fehler seit dem letzten Aufruf (und zurücksetzen)."""
    global unseen
    with _lock:
        count, unseen = unseen, 0
    return count
