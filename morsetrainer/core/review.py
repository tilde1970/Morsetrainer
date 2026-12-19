"""Wiederholung über Tage (Lernkartei nach Leitner).

Jedes Zeichen liegt in einem Fach; das Fach bestimmt, nach wie vielen
Tagen es wieder dran ist (INTERVALS). Wer ein fälliges Zeichen sicher
erkennt, schiebt es ein Fach weiter; wer es unsicher erkennt, schiebt es
zurück (deutlich unsicher: ins erste Fach, morgen wieder). Knapp unter
der Schwelle (NEUTRAL_SHARE bis SURE_SHARE) bleibt es, wo es ist. So kommt ein
Zeichen kurz vor dem Vergessen wieder – öfter, solange es wackelt,
seltener, sobald es sitzt.

Ehrliche Grundlage:
- Die Versuche werden je Zeichen auch über mehrere Tage gesammelt; ab
  MIN_ATTEMPTS Versuchen wird entschieden, höchstens einmal am Tag, danach
  beginnt das Sammeln neu. Ohne Entscheidung zählen ältere Versuche nach und
  nach weniger (WINDOW).
- Rufzeichen und Wörter zählen nicht (stats.commit): Zusammenhang und
  Wiederholen sagen wenig über das einzelne Zeichen.
- Flüssig ist ein Treffer nur ohne Wiederholen und rechtzeitig: nicht
  angenommen (siehe stats.record_char) und, wo gemessen, mit höchstens
  FLUENT_LATENCY_S Latenz; galt für das Zeichen ein Zeitlimit, ist dieses die
  Grenze (fluent_cut): Was das Limit annimmt, ist auch flüssig.
- Hochstufen nur aus Zufallszeichen (Einzelzeichen, Gruppen, Kontinuierlich
  mit Zufallszeichen) mit mindestens PROMOTE_MIN_CHARSET Zeichen im Satz:
  In Wörtern, Klartext oder QSOs verrät der Zusammenhang viele Zeichen, und
  unter wenigen Zeichen ist Raten leicht. Solche Sitzungen können Zeichen
  nur zurückstufen.
- Hochstufen nur, wenn das Zeichen auch nach der Wartezeit sitzt: Zusätzlich
  braucht es DUE_ATTEMPTS hochstufende Versuche ab dem Termin ("dn",
  "dfluent"), davon SURE_SHARE flüssig. Sonst überdeckten die Treffer von
  vorher ein am Termin vergessenes Zeichen.

Fällige Zeichen bekommen in der Gewichtung den Faktor DUE_FACTOR, beim
gezielten Üben FOCUS_FACTOR (core/weighting.py).
Gespeichert in der Datenbank unter "review": {Zeichen: {"box", "due", "day", Zähler,
"best_box", "best_day"}}. "carry" kennzeichnet Einträge, deren Zähler nach einer
Entscheidung neu beginnen; ohne das Feld sind die Zähler eines entschiedenen
Eintrags schon verbraucht und werden verworfen. "best_box" ist das höchste je erreichte Fach (für
Fortschritt und Diplome: ein späteres Zurückstufen nimmt es nicht weg);
Einträge ohne das Feld (ältere Daten) gelten mit ihrem aktuellen Fach.
"award_box" und "award_day" ebenso, aber nur aus Sitzungen mit
Zeichentempo ab koch.SLOW_CHAR_WPM: Diese Fächer zählen für die Diplome,
weil sich langsamere Zeichen mitzählen lassen. Einträge ohne diese Felder
übernehmen beim ersten Entscheiden ihr "best_box".
"s", "d" und "last" sind das Schattenmodell (core/fsrs_shadow.py): Stabilität,
Schwierigkeit und Tag der letzten Entscheidung. Sie werden nur mitgeschrieben
und haben keine Wirkung. Jede Entscheidung steht außerdem im Protokoll
LOG_KEY (Zeichen, Tag, Bewertung, Anteil, Versuche, Tage seit der letzten
Entscheidung, vorhergesagte Behaltenswahrscheinlichkeit "p", Fach davor
und danach), höchstens LOG_MAX Einträge; zum späteren Vergleich von
Vorhersage und Fach."""
import sys
from datetime import date, timedelta

from morsetrainer.core import db, errorlog, fsrs_shadow
from morsetrainer.core.morse import MORSE_CODE

INTERVALS = (1, 2, 4, 8, 16, 32)  # Tage bis zur nächsten Wiederholung je Fach
MIN_ATTEMPTS = 20   # unter so vielen gesammelten Versuchen entscheidet die Lernkartei nicht
WINDOW = 2 * MIN_ATTEMPTS  # ab so vielen ohne Entscheidung werden die Zähler halbiert
DUE_ATTEMPTS = 8    # so viele Versuche ab dem Termin braucht eine Hochstufung zusätzlich
SURE_SHARE = 0.85   # ab diesem Anteil flüssiger Treffer: sicher
NEUTRAL_SHARE = 0.7  # zwischen hier und SURE_SHARE bleibt ein Zeichen, wo es ist
SHAKY_SHARE = 0.6   # darunter: zurück ins erste Fach, sonst ein Fach zurück
FLUENT_LATENCY_S = 1.5
PROMOTE_MIN_CHARSET = 8
DUE_FACTOR = 2.0
FOCUS_FACTOR = 4.0

# Beim gezielten Üben („Fällige gezielt üben“) die fälligen Zeichen; die
# App leert die Menge, wenn der Durchgang endet.
focus = set()


STATE_KEY = "review"
LOG_KEY = "review_log"
LOG_MAX = 20000  # älteste Einträge fallen heraus
MAX_ELAPSED_DAYS = 3650  # längere Pausen (oder kaputte Daten) zählt das Schattenmodell als zehn Jahre


# Zahlenfelder eines Eintrags: Fächer und die gesammelten Zähler.
BOX_FIELDS = ("box", "best_box", "award_box")
COUNT_FIELDS = ("n", "fluent", "pn", "pfluent")
DUE_FIELDS = ("dn", "dfluent")  # Zähler ab dem Termin; fehlen sie, gelten sie als null
SHADOW_FIELDS = ("s", "d", "last")


def load() -> dict:
    """Lernkartei aus der Datenbank: {Zeichen: Eintrag}, jeder Eintrag bereinigt
    (fehlende oder ungültige Zähler auf null)."""
    data = db.load_state(STATE_KEY, {})
    return {ch: _clean(e) for ch, e in data.items() if isinstance(e, dict)}


def _clean(entry: dict) -> dict:
    """Eintrag mit falsch typisierten Feldern (von Hand verändert,
    beschädigt) brauchbar machen: ein unlesbares Fach gilt als erstes Fach,
    unlesbare Zähler beginnen neu."""
    for key in BOX_FIELDS:
        if key in entry:
            # Ein Fach außerhalb der bekannten (von Hand verändert, aus einer Version mit mehr
            # Fächern) gilt als das nächstliegende; INTERVALS[box] würde sonst abstürzen.
            entry[key] = min(max(entry[key], 0), len(INTERVALS) - 1) if _is_int(entry[key]) else 0
    shadow = [entry.get(key) for key in SHADOW_FIELDS]
    if any(key in entry for key in SHADOW_FIELDS) and not _shadow_ok(*shadow):
        for key in SHADOW_FIELDS:
            entry.pop(key, None)
    if ("dn" in entry) != ("dfluent" in entry) or not all(_is_int(entry.get(key, 0)) for key in DUE_FIELDS):
        for key in DUE_FIELDS:
            entry.pop(key, None)
    if "day" in entry and not (all(_is_int(entry.get(key)) for key in COUNT_FIELDS)
                               and isinstance(entry.get("decided"), bool)):
        del entry["day"]
    return entry


def _shadow_ok(stability, difficulty, last) -> bool:
    """Sind die Felder des Schattenmodells alle da und brauchbar?"""
    try:
        date.fromisoformat(last)
    except (TypeError, ValueError):
        return False
    return all(isinstance(v, float) and 0 < v < 1e6 for v in (stability, difficulty))


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _save(data: dict, strict: bool = False) -> bool:
    """Speichert die Lernkartei; False, wenn das nicht ging. `strict`: den Fehler
    weiterreichen (innerhalb einer Transaktion des Aufrufers, die dann zurückrollt)."""
    try:
        db.save_state(STATE_KEY, data)
    except (db.Error, OSError):
        if strict:
            raise
        return False
    return True


def _due_date(entry) -> date:
    try:
        return date.fromisoformat(entry["due"])
    except (KeyError, TypeError, ValueError):
        return date.min  # kaputter Eintrag: gleich wieder fällig


def is_due(entry, today=None) -> bool:
    """Ist das Zeichen mit `entry` an `today` (Standard: heute) zur Wiederholung
    fällig?"""
    return _due_date(entry) <= (today or date.today())


def fluent_cut(limit=None) -> float:
    """Höchste Latenz einer flüssigen Antwort: das Zeitlimit, das für sie galt
    (nur Einzelzeichen mit Zeitlimit), sonst FLUENT_LATENCY_S. Das Limit hängt
    vom Tempo und vom Zeichensatz ab (core/tempo.char_limit); eine feste Grenze
    darunter machte angenommene Antworten „nicht flüssig“."""
    return limit if limit else FLUENT_LATENCY_S


def is_slow(latency, assumed: bool, limit=None) -> bool:
    """Zählt eine richtige, gemessene Antwort nicht als flüssig? Angenommen ist
    nie flüssig."""
    return assumed or latency > fluent_cut(limit)


def fluent_count(e: dict) -> int:
    """Flüssige Treffer eines Zeichens aus SessionStats.per_char."""
    if "slow" in e:
        slow = e["slow"]  # schon je Antwort gegen ihr Limit gezählt (stats._tally)
    else:  # Zähler ohne „slow“ (ältere Daten): feste Grenze
        slow = sum(1 for lat in e.get("latencies", []) if lat > FLUENT_LATENCY_S)
        slow += sum(1 for lat in e.get("assumed_latencies", []) if lat <= FLUENT_LATENCY_S)
    # Richtige ohne Zeit (F11-Ansage ohne Zeitlimit) sind weder flüssig noch langsam.
    return max(e["good"] - e.get("untimed", 0) - slow, 0)


def can_promote(charset: str) -> bool:
    """Darf ein Durchgang mit `charset` Zeichen hochstufen? Erst ab
    PROMOTE_MIN_CHARSET verschiedenen Zeichen, darunter ist die Antwort zu oft
    zu erraten."""
    return len({ch for ch in charset.upper() if ch in MORSE_CODE}) >= PROMOTE_MIN_CHARSET


def best_box(entry: dict) -> int:
    """Höchstes je erreichtes Fach eines Eintrags (0 = erstes Fach)."""
    return max(int(entry.get("best_box", 0)), int(entry.get("box", 0)))


def award_box(entry: dict) -> int:
    """Höchstes Fach, das für die Diplome zählt (siehe Modultext)."""
    return int(entry["award_box"]) if "award_box" in entry else best_box(entry)


def load_log() -> list:
    """Protokoll der Entscheidungen (siehe Modultext), leer bei Fehlern."""
    try:
        data = db.load_state(LOG_KEY, [])
    except (db.Error, OSError):
        return []
    return [e for e in data if isinstance(e, dict)] if isinstance(data, list) else []


def _save_log(new: list) -> None:
    """Hängt `new` an das Protokoll an."""
    if not new:
        return
    try:
        db.save_state(LOG_KEY, (load_log() + new)[-LOG_MAX:])
    except (db.Error, OSError):
        errorlog.record(*sys.exc_info(), quiet=True)


def update(per_char: dict, promote: bool = False, today=None, events=None, fast: bool = True,
           strict: bool = False) -> dict:
    """Übernimmt die Ergebnisse einer Sitzung (SessionStats.per_char).
    `promote`: Die Sitzung darf Zeichen hochstufen (siehe Modultext).
    `fast`: Zeichentempo ab koch.SLOW_CHAR_WPM; nur dann zählt ein neues
    Fach auch für die Diplome ("award_box").
    `events`: Liste, an die jede Hochstufung als {"char", "box", "first"}
    angehängt wird; "first": das Fach ist für dieses Zeichen neu.
    `strict`: Scheitert das Speichern, wird der Fehler weitergereicht (siehe `_save`)."""
    today = today or date.today()
    day = today.isoformat()
    data = load()
    log = []
    for char, e in per_char.items():
        attempts = e["good"] + e["wrong"] - e.get("untimed", 0)  # ohne Zeit: zählt hier nicht
        if attempts <= 0:
            continue
        entry = data.setdefault(char, {})
        if "day" not in entry:
            entry.update(n=0, fluent=0, pn=0, pfluent=0, decided=False)
        else:
            if entry["decided"] and not entry.get("carry"):
                entry.update(n=0, fluent=0, pn=0, pfluent=0)  # schon einmal gewertet
            if entry["day"] != day:
                entry["decided"] = False
        entry.update(day=day, carry=True)
        fluent = fluent_count(e)
        entry["n"] += attempts
        entry["fluent"] += fluent
        if promote:
            entry["pn"] += attempts
            entry["pfluent"] += fluent
            if "due" in entry and is_due(entry, today):
                entry["dn"] = entry.get("dn", 0) + attempts
                entry["dfluent"] = entry.get("dfluent", 0) + fluent
        _decide(char, entry, today, events, fast, log)
        # Jedes Paar mit eigenem Fenster: Viele nicht hochstufende Versuche hielten "pn" und
        # "dn" sonst unter ihrer Mindestzahl.
        for total, hits in (("n", "fluent"), ("pn", "pfluent"), DUE_FIELDS):
            if entry.get(total, 0) >= WINDOW:
                _halve(entry, total, hits)
    if _save(data, strict):  # sonst stünde die Entscheidung im Protokoll, aber nicht in der Lernkartei
        _save_log(log)
    return data


def _halve(entry: dict, total: str, hits: str) -> None:
    """Versuche aufgerundet, Treffer abgerundet halbieren: Der Anteil steigt dabei nie."""
    entry[total] = (entry[total] + 1) // 2
    entry[hits] //= 2


def _decide(char: str, entry: dict, today: date, events=None, fast: bool = True, log=None) -> None:
    """Höchstens eine Entscheidung je Zeichen und Tag; `log`: Liste für das Protokoll."""
    if entry["decided"] or entry["n"] < MIN_ATTEMPTS:
        return
    share = entry["fluent"] / entry["n"]
    old_box = box = int(entry.get("box", 0))
    old_best = best_box(entry)
    if "award_box" not in entry:
        entry["award_box"] = old_best
        if "best_day" in entry:
            entry["award_day"] = entry["best_day"]
    if share < SURE_SHARE:
        # Das Zeitlimit der Übung pendelt sich bei rund 88 % rechtzeitiger Antworten ein: Knapp
        # unter der Schwelle ist kein Grund zurückzustufen, mehr Versuche entscheiden später.
        if share >= NEUTRAL_SHARE and "due" in entry:
            return
        box = 0 if share < SHAKY_SHARE else max(box - 1, 0)
    elif "due" not in entry:
        box = 0  # neu und gleich sicher: morgen die erste Wiederholung
    elif (is_due(entry, today) and entry["pn"] >= MIN_ATTEMPTS and entry["pfluent"] / entry["pn"] >= SURE_SHARE
          and entry.get("dn", 0) >= DUE_ATTEMPTS and entry["dfluent"] / entry["dn"] >= SURE_SHARE):
        box = min(box + 1, len(INTERVALS) - 1)
    else:
        return  # sicher, aber nicht fällig oder nur aus Klartext: Termin bleibt, später am Tag noch möglich
    shadow = _shadow(entry, share, old_box, today)
    if log is not None and shadow is not None:
        log.append({"c": char, "day": today.isoformat(), "r": shadow["rating"], "share": round(share, 3),
                    "n": entry["n"], "t": shadow["elapsed"], "p": shadow["p"], "from": old_box, "to": box})
    entry.update(box=box, due=(today + timedelta(days=INTERVALS[box])).isoformat(), decided=True,
                 n=0, fluent=0, pn=0, pfluent=0, dn=0, dfluent=0)
    if box > old_best:
        entry.update(best_box=box, best_day=today.isoformat())
    elif "best_box" not in entry:
        entry["best_box"] = old_best
    if fast and box > entry["award_box"]:
        entry.update(award_box=box, award_day=today.isoformat())
    if box > old_box and events is not None:
        events.append({"char": char, "box": box, "first": box > old_best})


def _shadow(entry: dict, share: float, old_box: int, today: date):
    """Schattenmodell fortschreiben (siehe Modultext); vor dem Setzen des neuen
    Fachs und Termins aufrufen, `old_box` ist das Fach davor. Gibt Bewertung,
    Tage seit der letzten Entscheidung und vorhergesagte Behaltenswahrscheinlichkeit
    zurück ({"rating", "elapsed", "p"}; die beiden letzten None bei einem neuen
    Zeichen), bei Fehlern None."""
    rating = (fsrs_shadow.AGAIN if share < SHAKY_SHARE
              else fsrs_shadow.HARD if share < SURE_SHARE else fsrs_shadow.GOOD)
    try:
        elapsed = predicted = None
        if "due" not in entry:  # neues Zeichen
            stability, difficulty = fsrs_shadow.first(rating)
        else:
            if _shadow_ok(*(entry.get(key) for key in SHADOW_FIELDS)):
                stability, difficulty = entry["s"], entry["d"]
                elapsed = (today - date.fromisoformat(entry["last"])).days
            else:  # Eintrag aus der Zeit vor dem Schattenmodell: aus dem Fach schätzen
                stability, difficulty = float(INTERVALS[old_box]), 5.0
                try:
                    late = (today - date.fromisoformat(entry["due"])).days
                except (KeyError, TypeError, ValueError):
                    late = 0  # kaputter Termin: nicht als uralt zählen
                elapsed = INTERVALS[old_box] + late
            elapsed = min(max(elapsed, 1), MAX_ELAPSED_DAYS)
            predicted = round(fsrs_shadow.retrievability(elapsed, stability), 4)
            stability, difficulty = fsrs_shadow.review(stability, difficulty, elapsed, rating)
    except (ArithmeticError, ValueError, TypeError, KeyError, IndexError):
        for key in SHADOW_FIELDS:
            entry.pop(key, None)
        return None
    entry.update(s=float(stability), d=float(difficulty), last=today.isoformat())
    return {"rating": rating, "elapsed": elapsed, "p": predicted}


def boxed_chars(data=None) -> str:
    """Zeichen, die schon in einem Fach liegen (also wiederholt werden)."""
    data = load() if data is None else data
    return "".join(ch for ch, e in data.items() if "due" in e)


def by_box(data=None) -> list:
    """Zeichen je Fach (Index wie "box", 0 = Fach 1), in jedem Fach erst die
    Buchstaben, dann Ziffern, dann die übrigen, jeweils sortiert."""
    data = load() if data is None else data
    boxes = [[] for _ in INTERVALS]
    for ch, e in data.items():
        if "due" in e:
            boxes[min(max(e.get("box", 0), 0), len(INTERVALS) - 1)].append(ch)
    return ["".join(sorted(chars, key=lambda char: (not char.isalpha(), not char.isdigit(), char))) for chars in boxes]


def due_chars(data=None, today=None, known=None) -> str:
    """Heute fällige Zeichen, zuerst die aus den unteren Fächern.
    `known`: nur diese Zeichen (z. B. der aktuelle Zeichensatz)."""
    data = load() if data is None else data
    due = [(int(e.get("box", 0)), ch) for ch, e in data.items()
           if "due" in e and is_due(e, today) and (known is None or ch in known)]
    return "".join(ch for _, ch in sorted(due))


def next_due(data=None, today=None):
    """(Datum, Zeichen) der nächsten Fälligkeit nach heute, oder None."""
    data = load() if data is None else data
    today = today or date.today()
    upcoming = sorted((_due_date(e), ch) for ch, e in data.items() if "due" in e and _due_date(e) > today)
    if not upcoming:
        return None
    first = upcoming[0][0]
    return first, "".join(ch for day, ch in upcoming if day == first)


def reset(strict: bool = False) -> None:
    """Lernkartei löschen (alle Zeichen wieder neu); Fehler beim Löschen werden
    übergangen, mit `strict` weitergereicht (innerhalb einer Transaktion des Aufrufers)."""
    try:
        db.delete_state(STATE_KEY)
        db.delete_state(LOG_KEY)
    except (db.Error, OSError):
        if strict:
            raise
