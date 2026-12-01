"""Übungszeit pro Tag, für das Tagesziel in der Fußzeile und frei geübte
Tage im Wochenstreifen (core/week.py).

Gezählt wird die Zeit, in der irgendein Trainingsmodus läuft (zwischen
Start und Stop), gespeichert als {"2026-09-26": Sekunden, …} in
der Datenbank unter "practice". Die Gesamtstatistik zurückzusetzen lässt sie stehen."""
import sys
from datetime import date
from typing import Optional

from morsetrainer.core import db, errorlog

STATE_KEY = "practice"


def load() -> dict:
    """Übungszeit je Tag aus der Datenbank: {"JJJJ-MM-TT": Sekunden}.
    Ungültige Einträge fallen weg."""
    data = db.load_state(STATE_KEY, {})
    return {k: float(v) for k, v in data.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def add(seconds: float, day: Optional[date] = None) -> None:
    """Zählt `seconds` zur Übungszeit von `day` (Standard: heute) hinzu.
    Scheitert das Speichern, geht die Übung ohne Fehlermeldung weiter."""
    if seconds <= 0:
        return
    key = (day or date.today()).isoformat()
    try:
        with db.transaction():  # Lesen und Schreiben zusammen: ein zweites Fenster schiebt sich nicht dazwischen
            data = load()
            data[key] = round(data.get(key, 0.0) + seconds, 1)
            db.save_state(STATE_KEY, data)
    except (db.Error, OSError):
        errorlog.record(*sys.exc_info(), quiet=True)  # die Übung geht weiter, die Ursache steht im Protokoll


def seconds_on(data: dict, day: date) -> float:
    """Übungszeit in Sekunden an `day` aus den Daten von load()."""
    return data.get(day.isoformat(), 0.0)

