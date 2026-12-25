"""Tagesübung: zehn Minuten ohne Entscheidungen, mit drei Sternen.

Die App stellt die Übung aus dem zusammen, was dran ist (siehe plan()):
Aufwärmen mit Einzelzeichen (fällige Zeichen der Lernkartei bevorzugt),
Hauptteil mit Gruppen, Ausklang mit Wörtern, Rufzeichen oder
Kontinuierlich – je nach Stufe (stage()). Geübt wird in den vorhandenen
Reitern; dieses Modul enthält nur die Regeln und den gespeicherten Stand.

Regeln, die das Hören-Lernen schützen:
- Im Hauptteil bleibt das Tempo fest; angepasst wird von Tag zu Tag
  (next_tempo(), wirksam ab dem nächsten Tag wie der Aufstieg).
  Mitwachsendes Tempo pendelt bei etwa der Hälfte richtig ein, ★ Sauber
  wäre dann nie erreichbar. Solange neue Lektionen kommen, wird es nur
  langsamer, nie schneller: Ein guter Tag bringt schon das neue Zeichen,
  beides zugleich wäre zu steil (wie bei Koch: Tempo fest, Zeichen
  dazu). Das Zeichentempo steigt erst nach Koch. Nur die Pausen werden
  schon vorher kürzer (effektives Tempo +1), und zwar an einem Tag ohne
  Lektionsaufstieg, nicht in den ersten Tagen einer neuen Lektion, bei
  mindestens PAUSES_MIN_CHARS Zeichen und PAUSES_UP_SHARE im ersten Versuch:
  Lange Pausen über Monate machten den Weg zum Funktempo sonst weit.
- Die Lektion steigt automatisch auf, wirksam ab dem nächsten Tag
  (apply_pending_lesson()); so lohnt es sich nicht, für sichere Sterne in
  der alten Lektion zu bleiben. In den ersten Tagen einer neuen Lektion
  reicht für ★ Sauber ein niedrigerer Anteil.
- Sterne gehen nie verloren; am selben Tag gibt es jeden höchstens einmal.

Gespeichert in der Datenbank unter "daily" (bleibt beim Zurücksetzen der
Gesamtstatistik stehen):
{"lesson", "lesson_since", "lesson_from" (Lektion vor dem letzten Aufstieg),
 "pause_from" (letzter Übungstag vor der Pause, für die das Tempo schon gesenkt wurde),
 "pending_lesson", "pending_since",
 "tempo": {"wpm", "effective"}, "pending_tempo", "pending_tempo_since",
 "tempo_best" (höchstes effektives Tagestempo), "plateau_hint" (Tag des
 letzten Stillstand-Hinweises),
 "days": {"JJJJ-MM-TT": {"stars", "minutes", "blocks", "progress", "lesson",
 "lesson_to" (Ziel eines Aufstiegs an diesem Tag),
 "tempo" (effektives Tagestempo im Hauptteil, für die Lebenslinie)}}}"""
import math
from dataclasses import dataclass, field
from datetime import date
from statistics import NormalDist
from typing import Optional, Union

from morsetrainer.core import db, koch, review, tempo

STATE_KEY = "daily"

TOTAL_MINUTES = 10
# Etwas Spielraum für ★ Dabei: die letzte Eingabe nach Ablauf der Zeit,
# auf Sekunden gerundete Blockenden.
DABEI_TOLERANCE_MIN = 0.25

# Nach der Abschlusslektion 41 (alle Zeichen): „nach Koch“. Die
# Betriebszeichen-Lektionen 42–45 gibt es nur von Hand, nicht hier.
POST_KOCH = koch.FINAL_LESSON + 1
EARLY, WORDS, MIXED, POST = "early", "words", "mixed", "post"
WORDS_FROM_LESSON = 10   # Wörter ab dieser Lektion; davor gibt es zu wenige (core/words.py)
CALLS_FROM_LESSON = 30   # Rufzeichen ab dieser Lektion; davor zu wenige aus gelernten Zeichen
# Ab hier mischt der Wörter-Ausklang Wendungen unter (Reiter Wörter, „gemischt“);
# früher gäbe es zu wenige, man kennte sie bald auswendig.
PHRASES_FROM_LESSON = 35

# Aufwärmen: fällige Zeichen sollen je DAY_ATTEMPTS Versuche bekommen; bei
# vielen fälligen wird der Block länger. So viele braucht es auch für „heute sicher“.
DAY_ATTEMPTS = 8
WARMUP_MINUTES = 3
WARMUP_MAX_MINUTES = 4
WARMUP_POST_MINUTES = 2
ATTEMPT_SECONDS = 2.5   # ein Versuch im Einzelmodus: Ton, Antwort, Rückmeldung
WARMUP_SLACK = 1.2      # die Auswahl ist zufällig: etwas mehr als der Durchschnitt
MAIN_MIN_MINUTES = 4
OUTRO_MINUTES = 2
OUTRO_POST_MINUTES = 4

# Ausklang nach Koch im Fünferzyklus der Übungstage: Rufzeichen, QSO zum
# Kopfhören, Wörter (als Ganzes hören, wie vor Lektion 41), Rufzeichen,
# Contest-Run mit Log. Ein QSO kommt nur, wenn es mit
# den Fragen in den Ausklang passt (die Tagesübung bleibt bei zehn Minuten),
# sonst Rufzeichen. QSO_HEAD, QSO_LOG: Modus des Blocks.
QSO_HEAD, QSO_LOG = "qso_head", "qso_quiz"
POST_CYCLE = ("callsign", QSO_HEAD, "word", "callsign", QSO_LOG)
QSO_QUESTION_MINUTES = 0.5   # Fragen beantworten bzw. Log ergänzen
QSO_MAX_MINUTES = OUTRO_POST_MINUTES - QSO_QUESTION_MINUTES
QSO_HEAD_MIN_EFFECTIVE = 15  # vorher fehlt die Grundlage fürs Kopfhören

# Der letzte Platz des Zyklus wechselt zwischen Contest-Run und Bandbedingungen:
# Am Stück mit Zufallsgruppen unter einer Stufe aus band.PRESETS, ab
# Tagestempo BAND_MIN_EFFECTIVE. Die Stufe steigt wie beim Diplom QRN-fest
# nach zwei Tagen mit mindestens BAND_UP_SHARE auf „mittel“ und fällt nach
# BAND_DOWN_RUNS Ausklängen in Folge unter BAND_DOWN_SHARE zurück; „stark“
# bleibt Kür im Reiter. BAND_PRESET: Schlüssel der Stufe in Block.params.
BAND_MIN_EFFECTIVE = 15
BAND_LEVELS = ("light", "medium")
BAND_PRESET = "band_preset"
BAND_UP_SHARE = 0.9
BAND_UP_DAYS = 2
BAND_DOWN_SHARE = 0.8
BAND_DOWN_RUNS = 2
BAND_MIN_CHARS = 100  # darunter ist der Anteil zu zufällig

# Tagestempo: aus dem Hauptteil eines Tages für den nächsten.
TEMPO_MIN_CHARS = 100
TEMPO_UP_SHARE = 0.9
TEMPO_DOWN_SHARE = 0.75
# Im Koch-Teil dürfen nur die Pausen kürzer werden, und nur bei diesem Anteil.
PAUSES_MIN_CHARS = TEMPO_MIN_CHARS
PAUSES_UP_SHARE = 0.95

# ★ Sauber: Erstversuch-Anteil im Hauptteil.
CLEAN_MIN_CHARS = koch.ADVANCE_MIN_CHARS
CLEAN_SHARE = 0.9
CLEAN_SHARE_NEW_LESSON = 0.8
NEW_LESSON_DAYS = 3

# Wiedereinsteiger („Auffrischung“, Haken in den weiteren Optionen): wer CW schon
# kann, steigt schneller auf – bei mindestens 95 % beim ersten Versuch um drei
# Lektionen, ab 85 % um eine, sonst nicht – und beginnt mit REFRESH_WPM
# effektiv, die Zeichen aber nicht langsamer als koch.SLOW_CHAR_WPM (Farnsworth):
# Unter dieser Grenze zählt der Hauptteil nicht für den Aufstieg. Das Tempo
# bleibt wie sonst bis Koch fest.
REFRESH_STEPS = ((95.0, 3), (85.0, 1))
REFRESH_WPM = 15

# ★ Weiter: ein Zeichen erreicht erstmals dieses Fach (Index, 2 = Fach 3).
PROGRESS_BOX = 2

DABEI, SAUBER, WEITER = "dabei", "sauber", "weiter"
STAR_ORDER = (DABEI, SAUBER, WEITER)
LESSON_UP, TEMPO_UP, BAND_UP, BOX_PREFIX = "lesson_up", "tempo_up", "band_up", "box:"

WARMUP, MAIN, OUTRO = "warmup", "main", "outro"
BAND = "band"  # Ausklang mit Bandbedingungen (Modus des Blocks: "continuous")
BAND_RANK: dict[str, int] = {"light": 1, "medium": 2, "heavy": 3}


@dataclass
class Block:
    """Ein Abschnitt der Tagesübung: Art (Aufwärmen, Hauptteil, Ausklang), Modus
    (Reiter), Dauer in Minuten und feste Einstellungen für den Reiter."""
    kind: str       # WARMUP, MAIN, OUTRO
    mode: str       # "single", "group", "word", "callsign", "continuous"
    minutes: float
    params: dict = field(default_factory=dict)


def load() -> dict:
    """Gespeicherter Stand der Tagesübung (Tempo, Lektion, je Tag Sterne, Blöcke
    und Fortschritt); "days" ist immer ein dict."""
    data = db.load_state(STATE_KEY, {})
    if not isinstance(data.get("days"), dict):
        data["days"] = {}
    _clean_days(data["days"])
    return data


def _clean_days(days: dict) -> None:
    """Beschädigte oder von Hand veränderte Tageseinträge brauchbar machen: Einträge
    ohne Datum als Schlüssel oder ohne dict werden verworfen, falsch typisierte
    Felder (Sterne, Blöcke, Fortschritt, Minuten) auf leere Werte gesetzt. So
    stürzen Auswertung, Wochenrückblick und Start der Tagesübung nicht ab."""
    for key in list(days):
        entry = days[key]
        try:
            date.fromisoformat(key)
        except (TypeError, ValueError):
            del days[key]
            continue
        if not isinstance(entry, dict):
            del days[key]
            continue
        for name, kind in (("stars", str), ("progress", str), ("blocks", dict)):
            if name in entry:
                value = entry[name]
                entry[name] = [item for item in value if isinstance(item, kind)] if isinstance(value, list) else []
        minutes = entry.get("minutes")
        if "minutes" in entry and not (isinstance(minutes, (int, float)) and not isinstance(minutes, bool)
                                       and math.isfinite(minutes)):
            entry["minutes"] = 0.0


def save(state: dict) -> None:
    """Speichert den Stand der Tagesübung; scheitert das, geht es ohne
    Fehlermeldung weiter."""
    try:
        db.save_state(STATE_KEY, state)
    except (db.Error, OSError):
        pass  # Stand von heute fehlt dann; die Übung selbst ist protokolliert


# --- Stufe und Ablauf ---------------------------------------------------------

def stage(lesson: int) -> str:
    """Stufe der Tagesübung nach der Lektion: EARLY (nur Zeichen und Gruppen),
    WORDS (auch Wörter), MIXED (auch Rufzeichen), POST (nach Koch)."""
    if lesson >= POST_KOCH:
        return POST
    if lesson >= CALLS_FROM_LESSON:
        return MIXED
    if lesson >= WORDS_FROM_LESSON:
        return WORDS
    return EARLY


def lesson_charset(lesson: int, learned: str = "") -> str:
    """Zeichensatz einer Lektion; nach Koch alle Zeichen. Betriebszeichen nur,
    wenn sie schon gelernt sind (`learned`: Zeichen in der Lernkartei), damit
    sie wiederholt werden – dann der Zeichensatz der Lektion bis zum letzten
    davon (42–45), so bleibt die Lektion an den Sitzungen erkennbar."""
    if lesson < POST_KOCH:
        return koch.lesson_charset(min(lesson, koch.FINAL_LESSON))
    count = max((koch.PROSIGN_ORDER.index(ch) + 1 for ch in learned if ch in koch.PROSIGN_ORDER), default=0)
    return koch.lesson_charset(koch.FINAL_LESSON + count)


def warmup_minutes(lesson: int, due_count: int) -> float:
    """Länge des Aufwärmens: länger, wenn die fälligen Zeichen sonst nicht auf
    DAY_ATTEMPTS Versuche kämen (bis WARMUP_MAX_MINUTES), nach Koch fest
    WARMUP_POST_MINUTES."""
    if stage(lesson) == POST:
        return WARMUP_POST_MINUTES
    needed = due_count * DAY_ATTEMPTS * ATTEMPT_SECONDS * WARMUP_SLACK / 60
    return min(max(WARMUP_MINUTES, needed), WARMUP_MAX_MINUTES)


def practice_days(state: dict, today: date) -> int:
    """Tage vor `today`, an denen eine Tagesübung lief (mindestens ein Block)."""
    before = today.isoformat()
    return sum(1 for day, entry in state.get("days", {}).items()
               if day < before and isinstance(entry, dict) and entry.get("blocks"))


def qso_outros(effective: int, learned: str, fits) -> set:
    """Welche QSO-Ausklänge heute gehen: QSO_HEAD ab Tagestempo
    QSO_HEAD_MIN_EFFECTIVE und mit allen Betriebszeichen in der Lernkartei
    (`learned`; das QSO sendet AR, KN, SK, BK), QSO_LOG ohne diese Bedingungen
    (Contest-Runs ohne Betriebszeichen); beide nur, wenn `fits(modus)` sagt,
    dass das QSO in QSO_MAX_MINUTES passt."""
    found = set()
    if (effective >= QSO_HEAD_MIN_EFFECTIVE and all(ch in learned for ch in koch.PROSIGN_ORDER)
            and fits(QSO_HEAD)):
        found.add(QSO_HEAD)
    if fits(QSO_LOG):
        found.add(QSO_LOG)
    return found


def band_outro(preset: str) -> Block:
    """Ausklang mit Bandbedingungen der Stufe `preset`."""
    return Block(OUTRO, "continuous", OUTRO_POST_MINUTES,
                 {"content": "chars", "group_len": 5, "band": True, BAND_PRESET: preset})


def plan(lesson: int, due_count: int, turn: int, qso=frozenset(), contest: str = "cqww", band=None) -> list:
    """Die Blöcke der heutigen Tagesübung, zusammen TOTAL_MINUTES.
    `due_count`: heute fällige Zeichen der Lernkartei im Zeichensatz; ohne
    sie übt das Aufwärmen die häufigsten Verwechslungen (die App fällt auf
    die schwächsten Zeichen zurück, wenn es keine gibt). `turn`: Zahl der
    bisherigen Übungstage (practice_days); danach wechselt der Ausklang.
    Nach dem Kalender bekäme, wer jeden zweiten Tag übt, immer denselben.
    Nach Koch: POST_CYCLE (mit Wörtern), QSOs nur, wenn sie in `qso` stehen (qso_outros);
    `contest`: Art des Contest-Runs für QSO_LOG. `band`: heutige Stufe für
    den Band-Ausklang (band_level), None: noch nicht; er ersetzt QSO_LOG in
    jedem zweiten Zyklus. Fehlt eins von beiden, kommt das andere, sonst
    Rufzeichen."""
    level = stage(lesson)
    focus = "due" if due_count else "confusions"
    warmup = Block(WARMUP, "single", warmup_minutes(lesson, due_count), {"focus": focus})
    if level == POST:
        outro_minutes = OUTRO_POST_MINUTES
        outro_mode = POST_CYCLE[turn % len(POST_CYCLE)]
        if outro_mode == QSO_LOG:
            band_turn = turn // len(POST_CYCLE) % 2 == 1
            if band and (band_turn or QSO_LOG not in qso):
                outro_mode = BAND
        if outro_mode not in qso and outro_mode not in ("callsign", "word", BAND):
            outro_mode = "callsign"
        if outro_mode == BAND:
            outro = band_outro(band)
        elif outro_mode == "word":
            outro = Block(OUTRO, "word", outro_minutes, {"content": "mixed"})
        else:
            outro = Block(OUTRO, outro_mode, outro_minutes, {"kind": contest} if outro_mode == QSO_LOG else {})
        main_mode, main_params = "continuous", {"content": "chars", "group_len": 5}
    else:
        outro_minutes = OUTRO_MINUTES
        if level == EARLY:
            outro = Block(OUTRO, "continuous", outro_minutes, {"content": "chars", "group_len": 3})
        elif level == WORDS or turn % 2 == 0:
            outro = Block(OUTRO, "word", outro_minutes,
                          {"content": "mixed"} if lesson >= PHRASES_FROM_LESSON else {})
        else:
            outro = Block(OUTRO, "callsign", outro_minutes)
        main_mode, main_params = "group", {}
    main_minutes = max(TOTAL_MINUTES - warmup.minutes - outro_minutes, MAIN_MIN_MINUTES)
    return [warmup, Block(MAIN, main_mode, main_minutes, main_params), outro]


def band_level(state: dict, today: date) -> str:
    """Stufe für den Band-Ausklang heute, nachgerechnet aus den Ausklängen der
    Tage vor `today` (wirksam ab dem nächsten Tag wie Lektion und Tempo)."""
    return _band_replay(state, today)[0]


def band_change(state: dict, today: date):
    """(Stufe bisher, Stufe beim nächsten Band-Ausklang), wenn der heutige
    Band-Ausklang die Stufe ändert, sonst None (für die Abendbilanz)."""
    entry = state.get("days", {}).get(today.isoformat(), {})
    blocks = entry.get("blocks", []) if isinstance(entry, dict) else []
    if not any(isinstance(b, dict) and b.get("kind") == OUTRO and b.get("band") for b in blocks):
        return None
    before, after = band_level(state, today), band_level(state, date.fromordinal(today.toordinal() + 1))
    return (before, after) if before != after else None


def _band_replay(state: dict, today: date):
    """(Stufe, höchste je erreichte Stufe) nach den Ausklängen vor `today`."""
    level, up_days, misses = BAND_LEVELS[0], set(), 0
    best = level
    days = state.get("days", {})
    for day in sorted(d for d in days if d < today.isoformat()):
        entry = days[day]
        blocks = entry.get("blocks", []) if isinstance(entry, dict) else []
        # Je Tag zählt nur der erste ganze Band-Ausklang: Abgebrochene sagen
        # wenig, und zwei am selben Tag (Zugabe) wären sonst schon „in Folge“.
        for block in blocks:
            if (not isinstance(block, dict) or block.get("kind") != OUTRO or block.get("band") != level
                    or block.get("stopped")):
                continue
            correct, total = _first_try(block)
            if not isinstance(total, (int, float)) or total < BAND_MIN_CHARS:
                continue
            share = correct / total
            # Zwischendurch leichter gestellt: zählt nicht für den Aufstieg und
            # löscht keinen Fehlversuch, wohl aber zählt ein Scheitern trotzdem.
            band_min = block.get("band_min")
            held = (BAND_RANK.get(band_min, 0) if isinstance(band_min, str) else 0) >= BAND_RANK[level]
            if level == BAND_LEVELS[0]:
                if held and share >= BAND_UP_SHARE:
                    up_days.add(day)
                    if len(up_days) >= BAND_UP_DAYS:
                        level, up_days, misses = BAND_LEVELS[1], set(), 0
                        best = max(best, level, key=BAND_LEVELS.index)
            elif share < BAND_DOWN_SHARE:
                misses += 1
                if misses >= BAND_DOWN_RUNS:
                    level, up_days, misses = BAND_LEVELS[0], set(), 0
            elif held:
                misses = 0
            break
    return level, best


# --- Lektion ------------------------------------------------------------------

def current_lesson(state: dict, fallback: int) -> int:
    """Gespeicherte Lektion, beim ersten Mal `fallback` (Lektion aus der
    Kopfleiste). Höhere Werte aus alten Daten werden auf POST_KOCH („nach
    Koch“) begrenzt."""
    lesson = state.get("lesson")
    if isinstance(lesson, int) and not isinstance(lesson, bool) and lesson >= 1:
        return min(lesson, POST_KOCH)
    return min(max(fallback, 1), POST_KOCH)


def apply_pending_lesson(state: dict, today: date) -> bool:
    """Einen Aufstieg vom Vortag übernehmen. True, wenn die Lektion wechselt."""
    pending, since = state.get("pending_lesson"), state.get("pending_since")
    if not isinstance(pending, int) or not isinstance(since, str) or since >= today.isoformat():
        return False
    previous = state.get("lesson")
    state.update(lesson=min(pending, POST_KOCH), lesson_since=today.isoformat(), pending_lesson=None,
                 pending_since=None)
    if isinstance(previous, int) and not isinstance(previous, bool):
        state["lesson_from"] = previous
    return True


def new_chars_since_advance(state: dict, lesson: int) -> str:
    """Die Zeichen, die der letzte Aufstieg gebracht hat: alle seit der Lektion davor
    (ein Wiedereinsteiger steigt um bis zu drei Lektionen auf), sonst das neueste Zeichen
    der Lektion. In Lektion 41 und danach keins (sie bringen keine Zeichen)."""
    start = state.get("lesson_from")
    if isinstance(start, int) and not isinstance(start, bool) and 1 <= start < lesson < koch.FINAL_LESSON:
        known = koch.lesson_charset(start)
        return "".join(ch for ch in koch.lesson_charset(lesson) if ch not in known)
    return koch.newest_char(lesson)


def apply_pending_tempo(state: dict, today: date) -> bool:
    """Tagestempo vom Vortag übernehmen. True, wenn es sich ändert."""
    pending, since = state.get("pending_tempo"), state.get("pending_tempo_since")
    if not isinstance(pending, dict) or not isinstance(since, str) or since >= today.isoformat():
        return False
    changed = pending != state.get("tempo")
    state.update(tempo=pending, pending_tempo=None, pending_tempo_since=None)
    return changed


def is_new_lesson(state: dict, today: date) -> bool:
    """In den ersten NEW_LESSON_DAYS Tagen seit dem Aufstieg."""
    try:
        since = date.fromisoformat(state.get("lesson_since") or "")
    except ValueError:
        return False
    return 0 <= (today - since).days < NEW_LESSON_DAYS


def lesson_steps(result: dict, char_wpm: int, refresh: bool = False) -> int:
    """Um wie viele Lektionen es nach dem Hauptteil weitergeht: normal eine,
    wenn passes_lesson gilt; als Wiedereinsteiger nach REFRESH_STEPS. 0 bei
    zu wenigen Zeichen oder zu langsamen Zeichen."""
    if not refresh:
        return 1 if passes_lesson(result, char_wpm) else 0
    correct, total = _first_try(result)
    if char_wpm < koch.SLOW_CHAR_WPM or total < koch.ADVANCE_MIN_CHARS:
        return 0
    share = correct / total * 100
    return next((steps for minimum, steps in REFRESH_STEPS if share >= minimum), 0)


def passes_lesson(result: dict, char_wpm: int) -> bool:
    """Koch-Kriterium im Hauptteil: genug Zeichen, 90 % beim ersten
    Versuch, Zeichen nicht so langsam, dass man mitzählen kann."""
    correct, total = _first_try(result)
    return char_wpm >= koch.SLOW_CHAR_WPM and koch.passed(correct, total)


# Ab so vielen verpassten Zeichen und diesem Anteil am Aufwärmen weist die
# Zwischenkarte auf die entspannte Tagesübung hin.
TIGHT_MIN_MISSES = 5
TIGHT_SHARE = 0.4


def too_tight(result: dict) -> bool:
    """War das Zeitlimit des Aufwärmens für diese Person zu knapp (viele Zeichen
    ohne rechtzeitige Antwort)?"""
    misses = result.get("timeouts", 0)
    return misses >= TIGHT_MIN_MISSES and misses / max(result.get("total", 0), misses) > TIGHT_SHARE


# --- Tempo --------------------------------------------------------------------

def initial_tempo(wpm: int, fw) -> dict:
    """Tagestempo beim ersten Mal aus der aktuellen Einstellung; die Zeichen
    nicht langsamer als koch.SLOW_CHAR_WPM, das effektive Tempo bleibt."""
    char = max(wpm, koch.SLOW_CHAR_WPM)
    return {"wpm": char, "effective": min(tempo.effective(wpm, fw), char)}


def current_tempo(state: dict, wpm: int, fw, refresh: bool = False) -> dict:
    """Tempo der Tagesübung {"wpm", "effective"}: das gespeicherte, wenn es
    gültig ist, sonst ein Startwert aus den Einstellungen (`wpm`, Farnsworth
    `fw`); als Wiedereinsteiger REFRESH_WPM effektiv. Die Zeichen sind nie
    langsamer als koch.SLOW_CHAR_WPM, auch in einem älteren gespeicherten Tempo."""
    saved = state.get("tempo")
    if (isinstance(saved, dict) and all(isinstance(saved.get(k), int) for k in ("wpm", "effective"))
            and tempo.LIMITS[0] <= saved["effective"] <= saved["wpm"] <= tempo.LIMITS[1]):
        return {"wpm": max(saved["wpm"], koch.SLOW_CHAR_WPM), "effective": saved["effective"]}
    if refresh:
        return initial_tempo(REFRESH_WPM, None)
    return initial_tempo(wpm, fw)


def next_tempo(current: dict, result: dict, allow_up: Union[bool, str] = True) -> dict:
    """Tempo für die nächste Tagesübung nach dem Hauptteil: ab
    TEMPO_UP_SHARE beim ersten Versuch eins schneller (nur mit `allow_up`;
    "pauses": nur die Pausen, solange das effektive Tempo unter dem
    Zeichentempo liegt), unter TEMPO_DOWN_SHARE eins langsamer, sonst gleich;
    unter TEMPO_MIN_CHARS Zeichen ist die Quote zu zufällig."""
    correct, total = _first_try(result)
    if total < TEMPO_MIN_CHARS:
        return dict(current)
    share = correct / total
    if allow_up == "pauses":
        allow_up = bool(current["effective"] < current["wpm"] and total >= PAUSES_MIN_CHARS
                        and share >= PAUSES_UP_SHARE)
    delta = 1 if share >= TEMPO_UP_SHARE and allow_up else -1 if share < TEMPO_DOWN_SHARE else 0
    if not delta:
        return dict(current)
    fw = current["effective"] if current["effective"] < current["wpm"] else None
    wpm, fw = tempo.step(current["wpm"], fw, delta)
    return {"wpm": wpm, "effective": tempo.effective(wpm, fw)}


# --- Ergebnisse und Sterne ---------------------------------------------------

def _first_try(result: dict):
    """(richtig, gesamt) beim ersten Versuch. Gruppen liefern die
    Erstversuch-Zähler; Kontinuierlich zählt überzählige Tasten als Fehler."""
    if "first_try_total" in result:
        return result.get("first_try_correct", 0), result["first_try_total"]
    correct = max(result.get("correct", 0) - result.get("extra_keys", 0), 0)
    return correct, result.get("total", 0)


def day_entry(state: dict, today: date) -> dict:
    """Eintrag des Tages `today` im Stand, bei Bedarf angelegt; fehlende oder
    ungültige Felder werden mit leeren Werten ergänzt."""
    entry = state["days"].setdefault(today.isoformat(), {})
    for key, default in (("stars", []), ("blocks", []), ("progress", []), ("minutes", 0.0)):
        if not isinstance(entry.get(key), type(default)):
            entry[key] = default
    return entry


def _add_star(entry: dict, star: str) -> bool:
    if star in entry["stars"]:
        return False
    entry["stars"] = [s for s in STAR_ORDER if s in entry["stars"] or s == star]
    return True


def _add_progress(entry: dict, item: str) -> bool:
    if item in entry["progress"]:
        return False
    entry["progress"].append(item)
    return True


def finish_block(state: dict, today: date, block: Block, result: dict, refresh: bool = False) -> list:
    """Ergebnis eines Blocks übernehmen. `result` aus dem Modus: richtig,
    gesamt, Erstversuche, überzählige Tasten, Minuten, Zeichentempo,
    Hochstufungen der Lernkartei („review_events“). Gibt die dabei neu
    verdienten Sterne zurück (für die Zwischenkarte). `refresh`: Wiedereinsteiger
    (siehe REFRESH_STEPS)."""
    entry = day_entry(state, today)
    entry.setdefault("lesson", current_lesson(state, 1))  # für den Wochenrückblick
    entry["blocks"].append({"kind": block.kind, "mode": block.mode,
                            **({"band": block.params[BAND_PRESET]} if BAND_PRESET in block.params else {}),
                            **{k: v for k, v in result.items() if k not in ("review_events", "chars", "errors")}})
    entry["minutes"] = round(entry["minutes"] + result.get("minutes", 0.0), 2)
    new_stars = []
    progress = False
    for event in result.get("review_events", []):
        if event.get("first") and event.get("box", 0) >= PROGRESS_BOX:
            progress |= _add_progress(entry, BOX_PREFIX + event["char"])
            # Für die Anzeige des Grundes: höchstes heute erreichtes Fach (1–6).
            boxes = entry.get("boxes") if isinstance(entry.get("boxes"), dict) else {}
            entry["boxes"] = {**boxes, event["char"]: event["box"] + 1}
    if block.kind == MAIN:
        correct, total = _first_try(result)
        lesson = current_lesson(state, 1)
        share = CLEAN_SHARE_NEW_LESSON if is_new_lesson(state, today) else CLEAN_SHARE
        if total >= CLEAN_MIN_CHARS and correct / total >= share and _add_star(entry, SAUBER):
            new_stars.append(SAUBER)
        steps = lesson_steps(result, result.get("wpm", 0), refresh)
        if lesson < POST_KOCH and state.get("pending_lesson") is None and steps:
            state.update(pending_lesson=min(lesson + steps, POST_KOCH), pending_since=today.isoformat())
            entry["lesson_to"] = state["pending_lesson"]  # für den Wochenrückblick
            progress |= _add_progress(entry, LESSON_UP)
        current = state.get("tempo") or {}
        if current.get("effective"):
            entry["tempo"] = current["effective"]
        # Einmal am Tag, wirksam ab morgen: eine zweite Tagesübung läuft im
        # selben Tempo und ändert es nicht noch einmal.
        if current and _first_try(result)[1] >= TEMPO_MIN_CHARS and state.get("pending_tempo_since") != today.isoformat():
            # Im Koch-Teil nur die Pausen, und nicht an einem Tag mit neuem Zeichen.
            allow_up = True if lesson >= POST_KOCH else (
                "pauses" if not steps and not is_new_lesson(state, today) else False)
            following = next_tempo(current, result, allow_up=allow_up)
            state.update(pending_tempo=following, pending_tempo_since=today.isoformat())
            best = state.get("tempo_best")
            best = best if isinstance(best, int) and not isinstance(best, bool) else current["effective"]
            # ★ Weiter nur für ein nie erreichtes Tempo, nicht fürs Zurückkommen.
            if following["effective"] > best:
                progress |= _add_progress(entry, TEMPO_UP)
                entry["tempo_to"] = following["effective"]
            state["tempo_best"] = max(best, following["effective"])
    if BAND_PRESET in block.params:
        # ★ Weiter nur für eine nie erreichte Stufe, nicht fürs Zurückkommen.
        change = band_change(state, today)
        if (change and BAND_LEVELS.index(change[1]) > BAND_LEVELS.index(change[0])
                and _band_replay(state, today)[1] != change[1]):
            progress |= _add_progress(entry, BAND_UP)
            entry["band_to"] = change[1]
    if progress and _add_star(entry, WEITER):
        new_stars.append(WEITER)
    return new_stars


def finish_day(state: dict, today: date, completed: bool) -> list:
    """Am Ende der Tagesübung: ★ Dabei, wenn alle Blöcke zu Ende liefen und
    die Zeit zusammenkam. Gibt die neu verdienten Sterne zurück."""
    entry = day_entry(state, today)
    if completed:
        entry["completed"] = True  # die Zugabe bleibt offen, auch wenn ein zweiter Durchgang abbricht
    if completed and entry["minutes"] >= TOTAL_MINUTES - DABEI_TOLERANCE_MIN and _add_star(entry, DABEI):
        return [DABEI]
    return []


def completed_on(state: dict, day: date) -> bool:
    """Lief an `day` schon eine Tagesübung bis zum Ende? ★ Dabei gibt es nur dafür."""
    entry = state.get("days", {}).get(day.isoformat(), {})
    return bool(isinstance(entry, dict) and entry.get("completed")) or DABEI in stars_on(state, day)


def percent(correct: int, total: int) -> int:
    """Anteil in ganzen Prozent, abgerundet: 74,7 % darf nicht als „75 %“ dastehen,
    solange eine Schwelle von 75 % nicht erreicht ist."""
    return correct * 100 // total if total else 0


def stars_on(state: dict, day: date) -> list:
    """Sterne der Tagesübung an `day`, in fester Reihenfolge (STAR_ORDER)."""
    entry = state.get("days", {}).get(day.isoformat(), {})
    stars = entry.get("stars", []) if isinstance(entry, dict) else []
    return [s for s in STAR_ORDER if isinstance(stars, list) and s in stars]


# --- Rückblick: Zwischenkarte und Abendbilanz ---------------------------------
# Verglichen wird nur, was sich fair vergleichen lässt: „besser“, „etwas schwächer“,
# „keine deutliche Änderung“ oder „noch zu wenig Daten“. Ein Unterschied zählt nur,
# wenn er die Hürde (BETTER_SHARE, BETTER_SECONDS) überschreitet und sich in einem
# Rangtest vom Zufall abhebt; die Fehlalarmrate je Woche (WEEK_ALPHA) wird auf die
# verglichenen Zeichen verteilt. Sonst fände man bei 5 bis 20 Zeichen und je etwa
# 40 Antworten fast jede Woche ein Zeichen, das „schneller“ kam.

WEEK_DAYS = 7
# Reaktionszeit je Zeichen: Median der Zeit nach dem Zeichen, nur aus
# Einzelzeichen bei etwa gleichem Zeichentempo (Mitschreiben in Gruppen
# misst etwas anderes). Verpasste und falsche Antworten zählen als
# unendlich langsam: Sonst sänke der Median schon, wenn ein kürzeres Limit
# die langsamen Antworten zu verpassten macht. „Besser“ erst ab beiden
# Schwellen.
LATENCY_WEEK_MIN = 20
LATENCY_WPM_SPREAD = 2
LATENCY_TODAY_MIN = 10
BETTER_SHARE = 0.15
BETTER_SECONDS = 0.1
WEEK_ALPHA = 0.15
# Gruppen: Erstversuch-Anteil bei gleichem effektivem Tempo.
GROUPS_WEEK_MIN_CHARS = 200
GROUPS_BETTER_POINTS = 0.03
MOMENTS_SHOWN = 2
BETTER_SHOWN = 3
BETTER, WORSE, HELD, FEW = "better", "worse", "held", "few"

# „Noch 5 Min“ in der Abendbilanz: einmal am Tag, nur nach einem guten
# Hauptteil, mit anderem Inhalt als heute.
EXTRA = "extra"
EXTRA_MINUTES = 5
EXTRA_MIN_SHARE = TEMPO_DOWN_SHARE
EXTRA_QSO = "extra_qso"   # Tag des letzten geprüften Zusatz-QSOs (Zustand der Tagesübung)
EXTRA_QSO_DAYS = 7
EXTRA_QSO_MAX_MINUTES = 10
RUFZ_FROM_LESSON = 27   # Rufzeichen brauchen die erste Ziffer (Lektion 23) und genug Zeichen
CONFUSIONS, RUFZ, WORD = "confusions", "rufz", "word"

# Hinweis auf die Betriebszeichen-Lektionen, sobald Lektion 41 bestanden ist:
# QSOs senden AR, KN, SK und BK. Er kommt noch zweimal, jeweils frühestens
# PROSIGN_REPEAT_DAYS nach dem letzten, wenn bis dahin keine Betriebszeichen
# gelernt wurden. Gespeichert werden der Tag des letzten Hinweises und ihre Zahl.
PROSIGN_HINT = "prosign_hint"
PROSIGN_HINT_COUNT = "prosign_hint_count"
PROSIGN_REPEAT_DAYS = 14
PROSIGN_HINT_MAX = 3


def latencies(first: date, last: date) -> dict:
    """{Zeichen: {Zeichentempo: [Sekunden]}} aus Einzelzeichen-Sitzungen;
    verpasst oder falsch = math.inf. Angenommene Zeiten zählen nicht."""
    data = {}
    for session in db.sessions(since=first, until=last, mode="single", events=True):
        config = session.config
        wpm = config.get("wpm")
        if (config.get("self_assessed") or config.get("char_stats") is False
                or not isinstance(wpm, int) or isinstance(wpm, bool)):
            continue
        for obj in session.events:
            if obj.get("type") == "char" and not obj.get("untimed"):  # ohne Zeit: weder schnell noch verpasst
                value = obj.get("latency_s")
                if obj.get("correct") and isinstance(value, (int, float)) and not isinstance(value, bool):
                    if obj.get("latency_assumed"):
                        continue
                    value = max(value, 0.0)
                else:
                    value = math.inf
                data.setdefault(obj.get("char"), {}).setdefault(wpm, []).append(value)
    return data


def group_shares(first: date, last: date) -> dict:
    """{effektives Tempo: [richtig, gesamt]} beim ersten Versuch in Gruppen
    mit festem Tempo (mitwachsendes Tempo ist nicht vergleichbar)."""
    data = {}
    for session in db.sessions(since=first, until=last, mode="group"):
        config, summary = session.config, session.summary
        if (not summary or config.get("self_assessed")
                or config.get("adaptive_tempo") or summary.get("wpm_effective_reached")
                or not summary.get("first_try_total")):
            continue
        try:
            fw = config.get("farnsworth_wpm")
            wpm = tempo.effective(int(config["wpm"]), int(fw) if fw else None)
            counts = data.setdefault(wpm, [0, 0])
            counts[0] += int(summary.get("first_try_correct", 0))
            counts[1] += int(summary["first_try_total"])
        except (KeyError, TypeError, ValueError):
            continue
    return data


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _faster(before: float, now: float) -> bool:
    return before - now >= max(before * BETTER_SHARE, BETTER_SECONDS)


def _slower(before: float, now: float) -> bool:
    """Um dieselbe Hürde langsamer (bezogen auf vorher, wie _faster)."""
    return now - before >= max(before * BETTER_SHARE, BETTER_SECONDS) - 1e-9


def _critical_z(comparisons: int) -> float:
    """Einseitige Grenze für z, wenn `comparisons` Vergleiche zusammen höchstens
    WEEK_ALPHA Fehlalarm haben sollen (Bonferroni)."""
    return NormalDist().inv_cdf(1 - WEEK_ALPHA / max(comparisons, 1))


def _rank_z(lower: list, higher: list) -> float:
    """z des Rangsummentests (Mann-Whitney) dafür, dass die Werte in `lower` kleiner sind
    als die in `higher`; groß = deutlich kleiner. Unendlich (verpasst) steht gleichauf
    am oberen Ende; Bindungen bekommen den mittleren Rang und die Korrektur der Varianz."""
    n, m = len(lower), len(higher)
    total = n + m
    pooled = sorted([(v, 0) for v in lower] + [(v, 1) for v in higher], key=lambda pair: pair[0])
    rank_sum = ties = 0.0
    start = 0
    while start < total:
        stop = start
        while stop < total and pooled[stop][0] == pooled[start][0]:
            stop += 1
        size = stop - start
        rank_sum += (start + 1 + stop) / 2 * sum(1 for k in range(start, stop) if pooled[k][1] == 0)
        ties += size ** 3 - size
        start = stop
    spread = n * m / 12 * ((total + 1) - ties / (total * (total - 1)))
    if spread <= 0:
        return 0.0
    return (n * m / 2 - (rank_sum - n * (n + 1) / 2)) / math.sqrt(spread)


def _latency_pairs(now: dict, before: dict, now_min: int):
    """(Zeichen, jetzt, vorher) mit genug Werten bei vergleichbarem
    Zeichentempo (± LATENCY_WPM_SPREAD)."""
    for char, by_wpm in now.items():
        for wpm, values in by_wpm.items():
            earlier = [v for w, vs in before.get(char, {}).items() if abs(w - wpm) <= LATENCY_WPM_SPREAD for v in vs]
            if len(values) >= now_min and len(earlier) >= LATENCY_WEEK_MIN:
                yield char, values, earlier


def _latency_changes(now: dict, before: dict, now_min: int) -> tuple:
    """(schneller, langsamer): Zeichen mit deutlicher Veränderung der Reaktion,
    [{"kind": "latency", "char", "before", "now"}] (Median in Sekunden, None für unendlich),
    je Zeichen einmal, die größte Veränderung zuerst. Beides braucht Hürde und Rangtest über
    alle verglichenen Zeichen (siehe oben). Schneller wird nicht mit unendlichem Median
    verglichen (mehr als die Hälfte verpasst); langsamer gilt auch, wenn jetzt mehr als die
    Hälfte fehlt, vorher nicht."""
    pairs = list(_latency_pairs(now, before, now_min))
    critical = _critical_z(len(pairs))
    gains, losses = {}, {}
    for char, values, earlier in pairs:
        old, new = _median(earlier), _median(values)
        old_ok, new_ok = math.isfinite(old), math.isfinite(new)
        item = {"kind": "latency", "char": char, "before": round(old, 2) if old_ok else None,
                "now": round(new, 2) if new_ok else None}
        if old_ok and new_ok and _faster(old, new) and _rank_z(values, earlier) >= critical:
            if char not in gains or new - old < gains[char]["now"] - gains[char]["before"]:
                gains[char] = item
        elif old_ok and (not new_ok or _slower(old, new)) and _rank_z(earlier, values) >= critical:
            if char not in losses or not new_ok:
                losses[char] = item
    return (sorted(gains.values(), key=lambda g: (g["now"] - g["before"], g["char"])),
            sorted(losses.values(), key=lambda g: g["char"]))


def _latency_gains(now: dict, before: dict, now_min: int) -> list:
    """Nur die Zeichen, die schneller kamen (_latency_changes)."""
    return _latency_changes(now, before, now_min)[0]


def char_moments(today: date) -> list:
    """Für die Zwischenkarte: Zeichen, die heute deutlich schneller kommen
    als in den sieben Tagen davor („R sitzt jetzt: 0,41 s“)."""
    now = latencies(today, today)
    before = latencies(date.fromordinal(today.toordinal() - WEEK_DAYS), date.fromordinal(today.toordinal() - 1))
    return _latency_gains(now, before, LATENCY_TODAY_MIN)[:MOMENTS_SHOWN]


def week_comparison(today: date) -> dict:
    """Diese Woche (heute und sechs Tage davor) gegen die Woche davor:
    {"status": BETTER/WORSE/HELD/FEW, "better": [...], "worse": [...]}; Einträge wie in
    _latency_changes oder {"kind": "groups", "wpm", "before", "now"} (Anteile).
    WORSE: nichts wurde besser, aber ein Zeichen deutlich langsamer; HELD: verglichen, keine
    deutliche Änderung (kein Beleg für „gleich geblieben“: bei etwa 40 Antworten je Zeichen
    bleiben Unterschiede von ±10 % im Rauschen)."""
    day = today.toordinal()
    this_week = (date.fromordinal(day - WEEK_DAYS + 1), today)
    last_week = (date.fromordinal(day - 2 * WEEK_DAYS + 1), date.fromordinal(day - WEEK_DAYS))
    now, before = latencies(*this_week), latencies(*last_week)
    compared = any(True for _ in _latency_pairs(now, before, LATENCY_WEEK_MIN))
    better, worse = _latency_changes(now, before, LATENCY_WEEK_MIN)
    groups_now, groups_before = group_shares(*this_week), group_shares(*last_week)
    levels = [wpm for wpm in sorted(groups_now, reverse=True)
              if groups_now[wpm][1] >= GROUPS_WEEK_MIN_CHARS and groups_before.get(wpm, (0, 0))[1] >= GROUPS_WEEK_MIN_CHARS]
    critical = _critical_z(len(levels))
    for wpm in levels:
        compared = True
        (new_ok, new_total), (old_ok, old_total) = groups_now[wpm], groups_before[wpm]
        old, new = old_ok / old_total, new_ok / new_total
        pooled = (old_ok + new_ok) / (old_total + new_total)
        noise = math.sqrt(pooled * (1 - pooled) * (1 / old_total + 1 / new_total))
        if new - old >= GROUPS_BETTER_POINTS and noise > 0 and (new - old) / noise >= critical:
            better.insert(0, {"kind": "groups", "wpm": wpm, "before": round(old, 3), "now": round(new, 3)})
    status = BETTER if better else WORSE if worse else HELD if compared else FEW
    return {"status": status, "better": better[:BETTER_SHOWN], "worse": worse[:BETTER_SHOWN]}


def block_summary(block: Block, result: dict, due: str = "") -> dict:
    """Zahlen für die Zwischenkarte: richtig/gesamt (Hauptteil beim ersten
    Versuch), beste Serie und beim Aufwärmen die geübten fälligen Zeichen
    und wie viele davon heute sicher saßen (genug Versuche, fast alle
    flüssig)."""
    correct, total = _first_try(result) if block.kind == MAIN else (result.get("correct", 0), result.get("total", 0))
    summary = {"kind": block.kind, "mode": block.mode, "correct": correct, "total": total,
               "streak": result.get("best_streak", 0)}
    if block.kind == WARMUP and due:
        chars = result.get("chars", {})
        practiced = [ch for ch in due if ch in chars]
        sure = [ch for ch in practiced
                if chars[ch][0] >= DAY_ATTEMPTS and chars[ch][1] / chars[ch][0] >= review.SURE_SHARE]
        undecided = [ch for ch in due if chars.get(ch, (0, 0))[0] < DAY_ATTEMPTS]
        summary.update(due_practiced=len(practiced), due_sure=len(sure), due_undecided=len(undecided))
    return summary


def _main_result(entry: dict):
    """Ergebnis des letzten Hauptteils des Tages, sonst None."""
    mains = [b for b in entry.get("blocks", []) if isinstance(b, dict) and b.get("kind") == MAIN]
    return mains[-1] if mains else None


def refresh_known(state: dict) -> tuple:
    """(gelernte, alle) Koch-Zeichen als Wiedereinsteiger: die der heutigen
    Lektion, nach Koch alle."""
    total = len(koch.FINAL_CHARSET)
    return min(len(koch.lesson_charset(min(current_lesson(state, 1), koch.FINAL_LESSON))), total), total


def lesson_outlook(state: dict, today: date, refresh: bool = False):
    """„Fast geschafft“: {"lesson", "pending": True} wenn der Aufstieg
    vorgemerkt ist, sonst {"lesson", "missing": Prozentpunkte} bis zum
    Koch-Kriterium im heutigen Hauptteil; None nach Koch oder ohne genug
    Zeichen. Als Wiedereinsteiger gilt die niedrigste Stufe von REFRESH_STEPS
    und es kommt "refresh": (gelernte, alle) Zeichen dazu."""
    lesson = current_lesson(state, 1)
    known = {"refresh": refresh_known(state)} if refresh else {}
    if state.get("pending_lesson"):
        return {"lesson": state["pending_lesson"], "pending": True, **known}
    main = _main_result(state.get("days", {}).get(today.isoformat(), {}))
    if lesson >= POST_KOCH or main is None:
        return None
    correct, total = _first_try(main)
    if total < CLEAN_MIN_CHARS:
        return None
    goal = REFRESH_STEPS[-1][0] if refresh else koch.ADVANCE_ACCURACY_PCT
    missing = max(round(goal - correct / total * 100), 1)
    return {"lesson": lesson + 1, "missing": missing, **known}


def _days_since(text: object, today: date) -> Optional[int]:
    """Tage seit dem gespeicherten Datum `text` (ISO-Text); None, wenn keins oder kein gültiges da ist."""
    if not isinstance(text, str):
        return None
    try:
        return (today - date.fromisoformat(text)).days
    except ValueError:
        return None


def prosign_hint_due(state: dict, header_lesson: int, learned: str, today: Optional[date] = None) -> bool:
    """True, wenn die Abendbilanz auf die Lektionen 42–45 hinweisen soll: Die
    Tagesübung hat Lektion 41 bestanden (vorgemerkt oder schon nach Koch), und wer
    schon bei den Betriebszeichen ist (Kopfleiste oder Lernkartei `learned`),
    braucht ihn nicht. Kam der Hinweis schon, wiederholt er sich (mit `today`)
    nach PROSIGN_REPEAT_DAYS, höchstens PROSIGN_HINT_MAX-mal insgesamt."""
    today = today or date.today()
    last = state.get(PROSIGN_HINT)
    if last:
        count = state.get(PROSIGN_HINT_COUNT)
        count = count if isinstance(count, int) and not isinstance(count, bool) else 1
        since = _days_since(last, today)
        if since is None:
            return False
        if count >= PROSIGN_HINT_MAX or since < PROSIGN_REPEAT_DAYS:
            return False
    pending = state.get("pending_lesson")
    passed = current_lesson(state, 1) >= POST_KOCH or (isinstance(pending, int) and pending >= POST_KOCH)
    started = header_lesson > koch.FINAL_LESSON or any(ch in learned for ch in koch.PROSIGN_ORDER)
    return passed and not started


# Stillstand: so viele Übungstage mit demselben Tagestempo, dann einmal ein
# Hinweis (frühestens nach PLATEAU_REPEAT_DAYS wieder). Gespeichert wird der Tag.
PLATEAU_DAYS = 10
PLATEAU_REPEAT_DAYS = 28
PLATEAU_HINT = "plateau_hint"


def tempo_outlook(state: dict, today: date) -> Optional[dict]:
    """Tempo für morgen nach dem heutigen Hauptteil: {"tempo", "change" (-1, 0, 1
    für langsamer, gleich, schneller), "share" (Prozent beim ersten Versuch),
    "plateau"} oder None, wenn heute keins vorgemerkt wurde."""
    if state.get("pending_tempo_since") != today.isoformat() or not isinstance(state.get("pending_tempo"), dict):
        return None
    main = _main_result(state.get("days", {}).get(today.isoformat(), {}))
    current = state.get("tempo")
    if main is None or not isinstance(current, dict):
        return None
    correct, total = _first_try(main)
    if not total:
        return None
    following = state["pending_tempo"]
    change = (following["effective"] > current["effective"]) - (following["effective"] < current["effective"])
    return {"tempo": following, "change": change, "share": percent(correct, total),
            "plateau": plateau_due(state, today), "lesson": current_lesson(state, 1)}


def plateau_due(state: dict, today: date) -> bool:
    """True, wenn die letzten PLATEAU_DAYS Übungstage dasselbe Tagestempo und
    dieselbe Lektion hatten (steigt die Lektion, geht es voran, auch wenn das
    Tempo im Koch-Teil fest bleibt) und der Hinweis in den letzten
    PLATEAU_REPEAT_DAYS Tagen nicht kam."""
    since = _days_since(state.get(PLATEAU_HINT), today)
    if since is not None and since < PLATEAU_REPEAT_DAYS:
        return False
    recent = [(entry.get("tempo"), entry.get("lesson")) for _, entry in sorted(state.get("days", {}).items())
              if isinstance(entry, dict) and entry.get("tempo")][-PLATEAU_DAYS:]
    return len(recent) >= PLATEAU_DAYS and len(set(recent)) == 1


def slower_tomorrow(state: dict, today: date) -> bool:
    """Ist für morgen ein langsameres Tempo vorgemerkt (heute nach dem Hauptteil)?"""
    pending, current = state.get("pending_tempo"), state.get("tempo")
    return (state.get("pending_tempo_since") == today.isoformat() and isinstance(pending, dict)
            and isinstance(current, dict) and pending.get("effective", 0) < current.get("effective", 0))


# Nach so vielen Tagen ohne Tagesübung begrüßt die Leiste einmal.
WELCOME_BACK_DAYS = 14


def days_since_practice(state: dict, today: date):
    """Tage seit der letzten Tagesübung (mindestens ein Block) vor `today`;
    None, wenn es noch keine gab."""
    last = [day for day, entry in state.get("days", {}).items()
            if isinstance(entry, dict) and entry.get("blocks") and day < today.isoformat()]
    try:
        return (today - date.fromisoformat(max(last))).days if last else None
    except ValueError:
        return None


# Nach einer Pause von WELCOME_BACK_DAYS Tagen beginnt die Tagesübung langsamer: je angefangene
# Pause dieser Länge PAUSE_TEMPO_STEP weniger vom effektiven Tempo, höchstens PAUSE_TEMPO_MAX_STEPS
# Stufen, aber nie unter PAUSE_TEMPO_MIN. Sonst ginge das Tempo nur um 1 WPM je Tag herunter (next_tempo).
PAUSE_TEMPO_STEP = 0.10
PAUSE_TEMPO_MAX_STEPS = 3
PAUSE_TEMPO_MIN = 10  # effektiv nie darunter (wer langsamer ist, bleibt, wo er ist)


def tempo_after_pause(state: dict, today: date):
    """Senkt das Tagestempo einmal je Pause: (Tempo davor, Tempo jetzt, Tage Pause), sonst None
    (keine Pause von WELCOME_BACK_DAYS Tagen, schon für diese Pause gesenkt, oder das Tempo
    liegt schon bei oder unter PAUSE_TEMPO_MIN). `state["tempo"]` muss gültig sein (current_tempo)."""
    gap = days_since_practice(state, today)
    if gap is None or gap < WELCOME_BACK_DAYS:
        return None
    last = max(day for day, entry in state.get("days", {}).items()
               if isinstance(entry, dict) and entry.get("blocks") and day < today.isoformat())
    if state.get("pause_from") == last:
        return None  # nach einem abgebrochenen Start nicht noch einmal
    state["pause_from"] = last
    current = state["tempo"]
    steps = min(gap // WELCOME_BACK_DAYS, PAUSE_TEMPO_MAX_STEPS)
    target = max(round(current["effective"] * (1 - PAUSE_TEMPO_STEP * steps)), PAUSE_TEMPO_MIN)
    if target >= current["effective"]:
        return None
    fw = current["effective"] if current["effective"] < current["wpm"] else None
    wpm, fw = tempo.step(current["wpm"], fw, target - current["effective"])
    state["tempo"] = {"wpm": wpm, "effective": tempo.effective(wpm, fw)}
    return dict(current), dict(state["tempo"]), gap


# Nach einer Pause zählen Zeichen ab diesem Fach als früher sicher; das
# Aufwärmen prüft sie ab PAUSE_MIN_ATTEMPTS Versuchen.
PAUSE_SURE_BOX = 3
PAUSE_MIN_ATTEMPTS = 3


def sure_before_pause(boxes: dict, charset: str) -> str:
    """Zeichen von `charset`, die in der Lernkartei (`boxes`: review.load())
    mindestens im Fach PAUSE_SURE_BOX liegen."""
    return "".join(ch for ch in charset if isinstance(boxes.get(ch), dict)
                   and isinstance(boxes[ch].get("box"), int) and boxes[ch]["box"] >= PAUSE_SURE_BOX)


def pause_check(result: dict, sure: str) -> Optional[tuple[int, int]]:
    """(geprüft, davon wieder sicher) für die früher sicheren Zeichen `sure`
    nach dem Aufwärmen; None, wenn weniger als zwei geprüft wurden."""
    chars = result.get("chars", {})
    tried = [ch for ch in sure if chars.get(ch, (0, 0))[0] >= PAUSE_MIN_ATTEMPTS]
    if len(tried) < 2:
        return None
    back = [ch for ch in tried if chars[ch][1] / chars[ch][0] >= review.SURE_SHARE]
    return len(tried), len(back)


def today_numbers(state: dict, today: date) -> dict:
    """Zähler des heutigen Tages für die Abendbilanz: {"chars": gehörte Zeichen,
    "streak": beste Serie}."""
    blocks = state.get("days", {}).get(today.isoformat(), {}).get("blocks", [])
    blocks = [b for b in blocks if isinstance(b, dict)]
    return {"chars": sum(b.get("total", 0) for b in blocks if isinstance(b.get("total"), int)),
            "streak": max((b.get("best_streak", 0) for b in blocks if isinstance(b.get("best_streak"), int)),
                          default=0)}


def extra_qso_due(state: dict, today: date) -> bool:
    """Ist das letzte geprüfte Zusatz-QSO mindestens EXTRA_QSO_DAYS Tage her
    (oder gab es noch keins)? Ein abgebrochenes oder ausgeschlagenes zählt nicht."""
    since = _days_since(state.get(EXTRA_QSO), today)
    return since is None or since >= EXTRA_QSO_DAYS


def _extra_main(entry: dict):
    """(richtig, gesamt) des besten zu Ende gelaufenen Hauptteils, sonst None."""
    mains = [b for b in entry.get("blocks", [])
             if isinstance(b, dict) and b.get("kind") == MAIN and not b.get("stopped")]
    return max(map(_first_try, mains), key=lambda r: r[0] / r[1] if r[1] else -1.0, default=None)


def extra_missed_share(state: dict, today: date, lesson: int, confusion_chars: str,
                       qso_minutes=None) -> Optional[int]:
    """Prozent des heutigen Hauptteils, wenn es „Noch 5 Min“ nur deshalb nicht
    gibt, weil er unter EXTRA_MIN_SHARE blieb; sonst None (auch, wenn es mit
    mehr Prozent nichts anzubieten gäbe)."""
    entry = state.get("days", {}).get(today.isoformat(), {})
    main = _extra_main(entry)
    if entry.get(EXTRA) or main is None or not _extra_content(state, today, lesson, confusion_chars, qso_minutes):
        return None
    correct, total = main
    return percent(correct, total) if total and correct / total < EXTRA_MIN_SHARE else None


def extra_offer(state: dict, today: date, lesson: int, confusion_chars: str, qso_minutes=None):
    """„Noch 5 Min“ oder „Noch ein QSO“: (Art, Zeichensatz bzw. bei QSO_HEAD die
    geschätzten Minuten) oder None. Nur einmal am Tag und nur, wenn der
    Hauptteil heute mindestens EXTRA_MIN_SHARE hatte. Ein normales
    Kopfhör-QSO (`qso_minutes` gesetzt, wenn es heute geht) geht vor, sobald
    das letzte EXTRA_QSO_DAYS Tage her ist; sonst Inhalt anders als heute: die
    häufigsten Verwechslungen, ein Rufz-Durchgang, sonst Wörter."""
    entry = state.get("days", {}).get(today.isoformat(), {})
    main = _extra_main(entry)
    if entry.get(EXTRA) or main is None:
        return None
    correct, total = main
    if not total or correct / total < EXTRA_MIN_SHARE:
        return None
    return _extra_content(state, today, lesson, confusion_chars, qso_minutes)


def _extra_content(state: dict, today: date, lesson: int, confusion_chars: str, qso_minutes):
    """Was die Zugabe heute enthielte (siehe `extra_offer`), oder None."""
    if qso_minutes and extra_qso_due(state, today):
        return QSO_HEAD, qso_minutes
    if len(confusion_chars) >= 2:
        return CONFUSIONS, confusion_chars
    if lesson >= RUFZ_FROM_LESSON:
        return RUFZ, ""
    if lesson >= WORDS_FROM_LESSON:
        return WORD, ""
    return None
