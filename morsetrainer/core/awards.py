"""Diplome: dauerhafte Erfolge wie bei DXCC oder WAC, in Stufen Bronze,
Silber, Gold und teils Platin (Konzept-Motivation.md, „Dauerhaft: Diplome“).

Ausgewertet wird immer alles, was schon gespeichert ist: Durchgänge,
Ergebnisse (stats.log_result), Lernkartei (höchstes je erreichtes Fach) und
Übungszeit je Tag. Vergeben wird nur aus Durchgängen ohne Selbstbewertung.
Was einmal erreicht ist, steht mit Datum in der Datenbank ("awards") und geht nie
verloren, auch nicht durch „Gesamtstatistik zurücksetzen“ (die
Durchgänge bleiben dabei ohnehin stehen).

Beim ersten Mal wird still nachgetragen, was sich aus dem bisherigen Üben
ergibt (mit dem Tag, an dem es erreicht wurde); danach gilt ein neues
Siegel ab dem Tag, an dem es auffällt.

Fächer der Lernkartei heißen hier wie in der Oberfläche 1–6 (`box` 0–5)."""
import re
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from morsetrainer.i18n import N_
from morsetrainer.core.morse import display_text
from morsetrainer.core import daily, db, errorlog, koch, practice, review, stats, words

STATE_KEY = "awards"

LEVEL_NAMES = (N_("Bronze"), N_("Silber"), N_("Gold"), N_("Platin"))
SILVER = 1

# Fach 3, 4, 6 der Oberfläche als `box` der Lernkartei.
BOX_3, BOX_4, BOX_6 = 2, 3, 5

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
# Voller Koch-Zeichensatz ohne die Betriebszeichen (wie lcwo.net).
FULL_CHARSET = koch.LCWO_ORDER

# Funkerdeutsch: die gängigen Abkürzungen und Betriebszeichen aus words.WORDS,
# ohne Q-Gruppen (eigenes Diplom); „(“ ist KN, „*“ ist SK.
LINGO = tuple("""TNX TKS TU ES FB FER HR HW UR VY GM GA GE GN GB GL OM YL XYL OP DR PSE AGN RPT CPY CFM
    SRI WX RIG ANT PWR RST 73 88 CQ DE BK CU CUL CUAGN HPE GUD CONDX SIGS MNI NW NR RR ( *""".split())
LINGO_HINT = 8                    # so viele fehlende nennt der Hinweis

# Blitzmerker: Antwortzeit je Stufe (Latenz ab Tonende, core/latency), so viele
# schnelle Treffer je Buchstabe und Ziffer, und so groß muss der Zeichensatz
# sein (unter wenigen Zeichen ist schnelles Antworten Raten).
QUICK_LIMITS = (1.0, 0.8, 0.7)
QUICK_HITS = 10
QUICK_CHARSET = 20
QUICK_HINT = 8

MIN_CHAR_WPM = koch.SLOW_CHAR_WPM  # 18: darunter lassen sich Punkte und Striche zählen
FULL_RUN_S = 180                   # „voller 3-Min.-Lauf“
DAY_GOAL_S = 600                   # Ausdauer: Tage mit ≥ 10 Min. Übung
CLUB_MIN_S = 600                   # Clubabend: ≥ 10 Min. Netzwerk-Übung an einem Tag

Q_GROUPS = tuple(word for word in words.WORDS if len(word) == 3 and word.startswith("Q"))
CONTEST_KINDS = ("cqww", "wpx", "wag", "arrldx", "iaru")
RAGCHEW = "ragchew"
# Klartext im Reiter Kontinuierlich (ohne eigene Texte, siehe modes/content.py).
PLAIN_CONTENT = {"words", "plain", "phrases", "qso"}
HIGHSPEED_CONTENT = {"phrases", "qso"}  # nur zusammenhängender Text, keine einzelnen Wörter
FLOW_WORDS_MAX = 21.9  # mit Wörtern höchstens Silber (Gold: 22 WPM)


@dataclass(frozen=True)
class Award:
    """Beschreibung eines Diploms: Schlüssel, Name, Bedingung als Text, Schwellen
    je Stufe und wie der Fortschritt angezeigt wird (Felder siehe unten)."""
    key: str
    name: str
    condition: str
    targets: tuple          # Schwelle je Stufe; ohne Stufen genau eine
    unit: str = ""          # Einheit des Fortschritts („Buchstaben“, „WPM“ …)
    from_lesson: Optional[int] = None
    levels: bool = True
    two_days: bool = False  # Silber und höher erst an zwei verschiedenen Tagen
    stepped: bool = False   # Stufen aus mehreren Bedingungen: Fortschritt ist die Stufe selbst
    steps: tuple = ()       # bei `stepped`: Bedingung je Stufe, zusätzlich zu `condition`
    together: bool = False  # nur gemeinsam mit anderen erreichbar: ohne Siegel am Ende der Übersicht
    unit_one: str = ""      # Einzahl der Einheit, wo eine Schwelle 1 ist („ab 1 Abend“)
    unit_dative: str = ""   # Dativ Mehrzahl, wo er abweicht („ab 5 Abenden“)

    def unit_for(self, amount, dative=False) -> str:
        """Einheit passend zur Menge, mit `dative` für „ab …“; noch
        unübersetzt (für tr())."""
        if amount == 1 and self.unit_one:
            return self.unit_one
        return self.unit_dative if dative and self.unit_dative else self.unit


AWARDS = (
    Award("koch", N_("Koch"), N_("Bestandener Aufstiegslauf (≥ 50 Zeichen, ≥ 90 % beim ersten Versuch, "
                                "Zeichen ≥ 18 WPM)"), (10, 25, koch.FINAL_LESSON), N_("Lektionen"), 1,
          two_days=True),
    Award("wal", N_("Worked All Letters"), N_("Fächer der Lernkartei, erreicht mit Zeichen ≥ 18 WPM"),
          (1, 2, 3), N_("Zeichen"), 1, stepped=True,
          steps=(N_("10 Buchstaben haben schon einmal Fach 3 erreicht"),
                 N_("alle 26 Buchstaben haben schon einmal Fach 3 erreicht"),
                 N_("alle Buchstaben haben schon einmal Fach 6 und alle Ziffern Fach 4 erreicht"))),
    Award("quick", N_("Blitzmerker"), N_("Jeder Buchstabe und jede Ziffer 10× sofort richtig erkannt, an "
                                         "mindestens 2 Tagen (Einzelzeichen, Zeichensatz ab 20 Zeichen, "
                                         "Zeichen ≥ 18 WPM)"), (1, 2, 3), N_("Zeichen"), 39, stepped=True,
          steps=(N_("Antwort in höchstens 1,0 s"), N_("Antwort in höchstens 0,8 s"),
                 N_("Antwort in höchstens 0,7 s"))),
    Award("flow", N_("Mitschreiben im Fluss"), N_("Am Stück mit Klartext ohne eigene Wörter, Zeichensatz "
                                                 "mindestens Lektion 15, voller 3-Min.-Lauf, ≥ 90 % abzüglich "
                                                 "überzähliger Tasten, Zeichen ≥ 18 WPM; Gold nur mit Wendungen "
                                                 "oder QSO"),
          (10, 15, 22), N_("WPM eff."), 15, two_days=True),
    Award("qrq", N_("QRQ"), N_("Am Stück mit Zufallsgruppen (≥ 5 Zeichen), voller Zeichensatz, ohne "
                               "Farnsworth, voller 3-Min.-Lauf, ≥ 90 % abzüglich überzähliger Tasten"),
          (20, 25, 30, 35), N_("WPM"), 40, two_days=True),
    Award("highspeed", N_("High-Speed"), N_("Am Stück mit Wendungen oder QSO-Klartext ohne eigene Wörter, "
                                            "voller Zeichensatz, ohne Farnsworth, voller 3-Min.-Lauf, ≥ 90 % "
                                            "abzüglich überzähliger Tasten"),
          (25, 30, 35, 40), N_("WPM"), koch.LCWO_LESSONS, two_days=True),
    Award("qrn", N_("QRN-fest"), N_("Gruppen oder Am Stück mit Zufallszeichen, ≥ 200 Zeichen, "
                                    "Bandbedingungen den ganzen Lauf an und nicht leichter gestellt, "
                                    "Störlautstärke ≥ 100 %, Zeichen ≥ 20 WPM, effektiv ≥ 12 WPM, bei Gruppen "
                                    "der rechtzeitige erste Versuch"),
          (1, 2, 3), "", 25, two_days=True, stepped=True,
          steps=(N_("Band leicht, ≥ 90 %"), N_("Band mittel, ≥ 90 %"), N_("Band stark, ≥ 85 %"))),
    Award("rufz", N_("Rufz"), N_("Voller Rufz-Durchgang mit 50 Rufzeichen, ohne Präfix-Filter, "
                                 "Zeichentempo beim Start ≥ 20 WPM"),
          (2000, 3500, 5500, 7500), N_("Punkte"), 27, unit_dative=N_("Punkten"), two_days=True),
    Award("contest", N_("Contest"), N_("Contest-Durchgang ≥ 10 Min."),
          (1, 2, 3), "", koch.FINAL_LESSON, two_days=True, stepped=True,
          steps=(N_("≥ 20 WPM, 10 QSOs in 10 Min., ≤ 10 % Fehler"),
                 N_("≥ 25 WPM, Aktivität ≥ 2, 20 QSOs in 10 Min., ≤ 5 % Fehler"),
                 N_("≥ 30 WPM, Aktivität ≥ 3, 25 QSOs in 10 Min., höchstens 1 Fehler"))),
    Award("wpx", N_("WPX"), N_("Verschiedene WPX-Präfixe, beim ersten Versuch richtig (Rufzeichen und "
                               "Contest, dort ohne Rückfrage nach dem Call), Zeichen ≥ 18 WPM"),
          (100, 400, 1200, 2000), N_("Präfixe"), 25, unit_dative=N_("Präfixen")),
    Award("globetrotter", N_("Weltenbummler"), N_("Echte Rufzeichen aus der Rufzeichenliste aus verschiedenen "
                                                  "Ländern, beim ersten Versuch richtig (Rufzeichen und Contest, "
                                                  "dort ohne Rückfrage nach dem Call), Zeichen ≥ 18 WPM"),
          (30, 50, 70), N_("Länder"), 25, unit_dative=N_("Ländern")),
    Award("headphones", N_("Kopfhörer"), N_("3 normale QSOs in Folge mit „Kopfhören + Fragen“, alle Fragen "
                                            "richtig, ohne „Nochmal“, Zeichen ≥ 18 WPM; Silber und Gold mit "
                                            "der Länge Normal oder Lang"), (15, 20, 25), N_("WPM eff."), koch.FINAL_LESSON),
    Award("confusion", N_("Verwechslung überwunden"), N_("Ein häufig verwechseltes Paar 28 Tage lang mit je "
                                                         "≥ 40 Versuchen höchstens einmal verwechselt"),
          (1, 3, 6), N_("Paare"), 5, unit_one=N_("Paar"), unit_dative=N_("Paaren")),
    Award("endurance", N_("Ausdauer"), N_("Tage mit ≥ 10 Min. Übung, nicht in Folge"),
          (10, 50, 150, 365), N_("Tage"), unit_dative=N_("Tagen")),
    Award("stars", N_("Sternstunden"), N_("Sterne der Tagesübung insgesamt"),
          (50, 200, 500, 1000), N_("Sterne"), unit_dative=N_("Sternen")),
    Award("heard", N_("Zeichen gehört"), N_("Richtig erkannte Zufallszeichen, Zeichen ≥ 18 WPM"),
          (5000, 25000, 100000, 250000), N_("Zeichen")),
    Award("first_qso", N_("Erstes QSO verstanden"), N_("Normales QSO mit Abfrage, alles richtig, ohne "
                                                       "„Nochmal“, ≥ 15 WPM effektiv, Zeichen ≥ 18 WPM"), (1,),
          from_lesson=40, levels=False),
    Award("all_contests", N_("Worked All Contests"), N_("Alle 5 Contest-Arten mit je ≥ 30 QSOs und ≤ 10 % "
                                                        "Fehlern"), (5,), N_("Contests"), koch.FINAL_LESSON,
          levels=False),
    Award("club", N_("Clubabend"), N_("Tage mit zusammen ≥ 10 Min. Netzwerk-Übung, mitgemacht oder als "
                                      "Trainer geleitet"), (1, 5, 15, 40), N_("Abende"),
          unit_one=N_("Abend"), unit_dative=N_("Abenden"), together=True),
    Award("q_groups", N_("Q-Gruppen-Kenner"), N_("Jede der 20 Q-Gruppen 3× beim ersten Hören richtig, an "
                                                 "mindestens 2 Tagen, Zeichen ≥ 18 WPM"),
          (len(Q_GROUPS),), N_("Q-Gruppen"), 40, levels=False),
    Award("lingo", N_("Funkerdeutsch"), N_("Gängige Abkürzungen und Betriebszeichen je 3× beim ersten Hören "
                                           "richtig, an mindestens 2 Tagen, Zeichen ≥ 18 WPM"),
          (20, 35, len(LINGO)), N_("Abkürzungen"), 22),
    Award("digits", N_("Alle Ziffern"), N_("Alle 10 Ziffern haben schon einmal mindestens Fach 3 erreicht, "
                                           "mit Zeichen ≥ 18 WPM"), (10,), N_("Ziffern"), 39, levels=False),
)
BY_KEY = {award.key: award for award in AWARDS}


# --- Daten ----------------------------------------------------------------------
@dataclass
class Digest:
    """Auszug eines Durchgangs mit allem, was die Diplome aus seinen Zeilen
    brauchen. Abgeschlossene Durchgänge ändern sich nicht mehr; der Auszug
    wird einmal berechnet und in der Datenbank gespeichert, damit die
    Diplome nicht bei jedem Start alle Zeilen lesen."""
    attempts: dict    # {gesendetes Zeichen: Versuche}
    correct: int      # richtig erkannte Zeichen
    confusions: list  # [(Paar als frozenset, Anzahl)], nach erstem Auftreten
    first_ok: dict    # {gesendete Gruppe: beim ersten Versuch richtig}
    legacy_ok: dict   # {gesendete Gruppe: richtig, ohne Angabe zum ersten Versuch (ältere Daten)}
    quick: dict = field(default_factory=dict)  # {Zeichen: [richtige Antworten je Grenze in QUICK_LIMITS]}


# Platzhalter für „kein Auszug übergeben“ (Session bildet ihn dann aus den Zeilen).
_NO_DIGEST = Digest({}, 0, [], {}, {})

# Steigt, wenn sich ändert, was im Auszug steht oder wie er gezählt wird:
# Gespeicherte Auszüge einer anderen Fassung werden neu berechnet.
# 3: erneute Abfragen nach einem Fehler (`retry`) zählen nicht mehr.
# 4: schnelle Antworten je Zeichen (`quick`).
DIGEST_VERSION = 4


def digest_of(chars, groups) -> Digest:
    """Auszug aus [(gesendet, getippt, richtig)] und [(gesendet, getippt,
    erster Versuch richtig oder None)]. Eine Verwechslung ist nur, was als
    anderes Zeichen gehört wurde: `chars` kann je Zeichen einen vierten Wert
    (Ursache des Fehlers) haben, und alles außer „heard“ zählt nicht. Ein
    fünfter Wert ist die gemessene Antwortzeit in Sekunden oder None."""
    attempts, confusions, first_ok, legacy_ok, quick = {}, {}, {}, {}, {}
    correct = 0
    for sent, typed, ok, *cause in chars:
        attempts[sent] = attempts.get(sent, 0) + 1
        correct += ok
        latency = cause[1] if len(cause) > 1 else None
        if ok and latency is not None and latency <= QUICK_LIMITS[0]:
            counts = quick.setdefault(sent, [0] * len(QUICK_LIMITS))
            for index, limit in enumerate(QUICK_LIMITS):
                counts[index] += latency <= limit
        if not ok and len(typed) == 1 and typed != sent and typed.strip() and (not cause or cause[0] in (None, "heard")):
            pair = frozenset((sent, typed))
            confusions[pair] = confusions.get(pair, 0) + 1
    for sent, typed, first in groups:
        if first:
            first_ok[sent] = first_ok.get(sent, 0) + 1
        elif first is None and sent == typed:
            legacy_ok[sent] = legacy_ok.get(sent, 0) + 1
    return Digest(attempts, correct, list(confusions.items()), first_ok, legacy_ok, quick)


def _digest_to_json(d: Digest) -> dict:
    return {"attempts": d.attempts, "correct": d.correct,
            "confusions": [[*sorted(pair), n] for pair, n in d.confusions],
            "first_ok": d.first_ok, "legacy_ok": d.legacy_ok, "quick": d.quick}


def _counts(obj) -> bool:
    return isinstance(obj, dict) and all(
        isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) and v >= 0 for k, v in obj.items())


def _digest_from_json(obj):
    """Gespeicherter Auszug als Digest; None, wenn er nicht zum Aufbau passt
    (von Hand verändert): Dann wird er aus den Zeilen neu berechnet."""
    if not isinstance(obj, dict) or not all(_counts(obj.get(k)) for k in ("attempts", "first_ok", "legacy_ok")):
        return None
    correct, confusions = obj.get("correct"), obj.get("confusions")
    if not isinstance(correct, int) or isinstance(correct, bool) or not isinstance(confusions, list):
        return None
    pairs = []
    for item in confusions:
        if not (isinstance(item, list) and len(item) == 3 and all(isinstance(ch, str) for ch in item[:2])
                and item[0] != item[1] and isinstance(item[2], int) and not isinstance(item[2], bool)):
            return None
        pairs.append((frozenset(item[:2]), item[2]))
    quick = obj.get("quick")
    if not isinstance(quick, dict) or not all(
            isinstance(v, list) and len(v) == len(QUICK_LIMITS) and all(type(n) is int and n >= 0 for n in v)
            for v in quick.values()):
        return None
    return Digest(obj["attempts"], correct, pairs, obj["first_ok"], obj["legacy_ok"], quick)


@dataclass
class Session:
    """Ein gespeicherter Durchgang, aufbereitet für die Diplome: Tag, config,
    summary und der Auszug seiner Zeilen. Ohne Auszug wird er aus `chars`
    und `groups` gebildet (so bauen die Tests Durchgänge)."""
    day: date
    config: dict
    summary: dict
    chars: list = field(default_factory=list)   # [(gesendet, getippt, richtig) oder mit der Ursache als viertem Wert]
    groups: list = field(default_factory=list)  # [(gesendet, getippt, erster Versuch richtig oder None)]
    digest: Digest = field(default_factory=lambda: _NO_DIGEST)  # fehlt er, wird er in __post_init__ gebildet

    def __post_init__(self):
        if self.digest is _NO_DIGEST:
            self.digest = digest_of(self.chars, self.groups)


@dataclass
class Data:
    """Alles, was die Diplome auswerten: Durchgänge, Ergebnisse der Modi ohne
    Zeichenprotokoll (QSO, Contest, Rufz …), Lernkartei, Übungszeit und die
    Sterne der Tagesübung."""
    sessions: list
    results: list   # Ergebnisse (stats.log_result) mit "day"
    review: dict
    practice: dict
    daily: Optional[dict] = None  # Stand der Tagesübung (daily.load())


# Abgeschlossene Durchgänge ändern sich nicht mehr: einmal gelesen, bleiben
# sie im Speicher (Schlüssel: db.generation und id des Durchgangs).
_session_cache = {}


def _events_digest(events: list) -> Digest:
    """Auszug aus den gespeicherten Zeilen eines Durchgangs. Erneute Abfragen
    nach einem Fehler (`retry`) zählen nicht, wie in der Gesamtstatistik, der
    Lernkartei und der Gewichtung (siehe stats.record_char)."""
    chars, groups = [], []
    for obj in events:
        kind = obj.get("type")
        if kind == "char" and obj.get("retry"):
            continue
        if kind == "char":
            cause = obj.get("cause")
            latency = obj.get("latency_s")
            if obj.get("latency_assumed") or type(latency) not in (int, float):
                latency = None  # angenommen oder nicht gemessen
            chars.append((_text(obj.get("char")), _text(obj.get("typed")), bool(obj.get("correct")),
                          cause if isinstance(cause, str) else None, latency))
        elif kind == "group":
            first = obj.get("first")
            groups.append((_text(obj.get("sent")), _text(obj.get("typed")), first if isinstance(first, bool) else None))
    return digest_of(chars, groups)


def _make_session(config: dict, summary: dict, digest: Digest):
    """Session aus config, summary und Auszug; None, wenn die Startzeit fehlt
    oder ungültig ist."""
    try:
        day = datetime.fromisoformat(config["start_time"]).date()
    except (KeyError, TypeError, ValueError):
        return None
    return Session(day, config, summary, digest=digest)


# Durchgänge je Abfrage, wenn Auszüge erst berechnet werden müssen: Alle auf
# einmal hielten jede Zeile als dict gleichzeitig im Speicher.
LOAD_CHUNK = 200


def _digests(ids: list) -> dict:
    """{id: Digest}: gespeicherte Auszüge, fehlende oder veraltete aus den
    Zeilen berechnet und gespeichert. Sind die Zeilen nicht lesbar, fehlen
    diese Durchgänge im Ergebnis: Ein leerer Auszug würde gespeichert und
    sie zählten nie wieder."""
    found = {}
    for session_id, obj in db.digests(ids, DIGEST_VERSION).items():
        digest = _digest_from_json(obj)
        if digest is not None:
            found[session_id] = digest
    todo = [session_id for session_id in ids if session_id not in found]
    if todo:
        try:
            events = db.events_by_session(todo, strict=True)
        except (db.Error, OSError):
            if "digests" not in _failed:
                _failed.add("digests")
                errorlog.record(*sys.exc_info())
            return found
        fresh = {session_id: _events_digest(events[session_id]) for session_id in todo}
        try:
            db.save_digests({session_id: _digest_to_json(d) for session_id, d in fresh.items()}, DIGEST_VERSION)
        except (db.Error, OSError):
            pass  # dann beim nächsten Programmstart noch einmal
        found.update(fresh)
    return found


def _load_sessions() -> list:
    """Abgeschlossene Durchgänge ohne Selbstbewertung, nach Startzeit; Auszüge
    nur für noch nicht gelesene Durchgänge, in Stücken."""
    wanted = [s for s in db.sessions() if s.summary is not None and not s.config.get("self_assessed")]
    generation = db.generation
    if any(key[0] != generation for key in _session_cache):
        _session_cache.clear()  # andere Datei (Sicherung zurückgespielt): Altes freigeben
    missing = [s for s in wanted if (generation, s.id) not in _session_cache]
    for start in range(0, len(missing), LOAD_CHUNK):
        chunk = missing[start:start + LOAD_CHUNK]
        digests = _digests([s.id for s in chunk])
        for s in chunk:
            if s.id in digests:  # sonst nicht lesbar: beim nächsten Mal wieder versucht
                _session_cache[(generation, s.id)] = _make_session(s.config, s.summary, digests[s.id])
    return [session for session in (_session_cache.get((generation, s.id)) for s in wanted) if session]


def load_data() -> Data:
    """Liest alle Daten für die Diplome aus der Datenbank; Ergebnisse ohne
    gültige Zeit fallen weg, die übrigen sind nach Zeit sortiert."""
    sessions = _load_sessions()
    results = []
    for obj in db.results():
        try:
            results.append({**obj, "day": datetime.fromisoformat(obj["time"]).date()})
        except (KeyError, TypeError, ValueError):
            continue
    results.sort(key=lambda r: r["time"])
    return Data(sessions, results, review.load(), practice.load(), daily.load())


# --- Hilfen ------------------------------------------------------------------------
def _text(value) -> str:
    """Text aus einer Protokollzeile; alles andere (von Hand verändert,
    beschädigt) zählt als leer."""
    return value if isinstance(value, str) else ""


def _num(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clean_share(summary: dict) -> float:
    """Trefferquote abzüglich überzähliger Tasten (Kontinuierlich)."""
    total = _num(summary.get("total"))
    if not total:
        return 0.0
    return max(_num(summary.get("correct")) - _num(summary.get("extra_keys")), 0.0) / total


def _char_wpm(config: dict) -> float:
    return _num(config.get("wpm"))


def _farnsworth(config: dict) -> bool:
    fw = config.get("farnsworth_wpm")
    return bool(fw) and _num(fw) < _char_wpm(config)


def _effective_wpm(session: Session) -> float:
    try:
        return float(stats.session_effective_wpm(session.config, session.summary))
    except (KeyError, TypeError, ValueError):
        return 0.0


def _full_run(session: Session) -> bool:
    return bool(session.summary.get("completed")) and _num(session.summary.get("duration_s")) >= FULL_RUN_S


def _contains(charset, chars: str) -> bool:
    return isinstance(charset, str) and set(chars) <= set(charset)


def _cumulative(dated_items) -> list:
    """[(Tag, Wert)] -> [(Tag, laufende Summe)], chronologisch."""
    total, out = 0, []
    for day, value in sorted(dated_items, key=lambda item: item[0]):
        total += value
        out.append((day, total))
    return out


def level_dates(events, targets, two_days=False) -> list:
    """Tag, an dem jede Stufe erreicht wurde (None: noch nicht). `events`:
    [(Tag, Wert)]; eine Stufe gilt, sobald ein Wert ihre Schwelle erreicht,
    bei `two_days` ab Silber erst am zweiten verschiedenen Tag."""
    out = []
    for index, target in enumerate(targets):
        days = sorted({day for day, value in events if value >= target})
        need = 2 if two_days and index >= SILVER else 1
        out.append(days[need - 1] if len(days) >= need else None)
    return out


@dataclass
class Status:
    """Stand eines Diploms: an welchem Tag welche Stufe erreicht wurde und wie
    nah die nächste ist."""
    dates: list           # Tag je Stufe oder None
    value: float          # aktueller Stand (bester Wert bzw. Summe; bei `stepped` die erreichte Stufe)
    progress: Optional[tuple] = None  # (erreicht, nötig) zur nächsten Stufe, wenn sich das zählen lässt
    second_day: bool = False  # Schwelle der nächsten Stufe erreicht, fehlt nur der zweite Tag
    hint: Optional[tuple] = None      # (Text mit Platzhaltern, Werte): wie nah man der nächsten Stufe ist
    level_progress: Optional[list] = None  # je Stufe (erreicht, nötig) oder None, wo sich nichts zählen lässt

    @property
    def next_level(self):
        """Nächste offene Stufe oder None, wenn alles erreicht ist."""
        return next((level for level, day in enumerate(self.dates) if day is None), None)


def _status(award: Award, dates: list, value: float) -> Status:
    status = Status(dates, value)
    level = status.next_level
    if level is not None:
        target = award.targets[level]
        status.second_day = value >= target
        # Stufen aus mehreren Bedingungen und Diplome mit nur einem Schritt
        # haben keinen zählbaren Fortschritt.
        if not award.stepped and target > 1:
            status.progress = (min(value, target), target)
    if not award.stepped:
        status.level_progress = [(min(value, t), t) if t > 1 else None for t in award.targets]
    return status


# --- Die einzelnen Diplome ---------------------------------------------------------
def _koch(data: Data) -> list:
    """Koch-Diplom: [(Tag, Lektion)] je bestandenem Aufstiegslauf (Gruppen oder
    Kontinuierlich mit Zufallszeichen, Zeichen ≥ MIN_CHAR_WPM)."""
    events = []
    for s in data.sessions:
        mode, lesson = s.config.get("mode"), s.config.get("lesson")
        if not isinstance(lesson, int) or _char_wpm(s.config) < MIN_CHAR_WPM:
            continue
        if mode == "group":
            total = _num(s.summary.get("first_try_total", s.summary.get("total")))
            correct = _num(s.summary.get("first_try_correct", s.summary.get("correct")))
        elif mode == "continuous" and s.config.get("content", "chars") == "chars":
            total = _num(s.summary.get("total"))
            correct = _clean_share(s.summary) * total
        else:
            continue
        if total and koch.passed(correct, total):
            events.append((s.day, lesson))
    return events


def _best_day(entry: dict, fallback: date) -> date:
    """Tag, an dem das für die Diplome zählende Fach erreicht wurde."""
    try:
        return date.fromisoformat(str(entry.get("award_day") or entry.get("best_day") or entry.get("day")))
    except ValueError:
        return fallback


def _wal(data: Data, today: date) -> list:
    reached = {ch: (review.award_box(e), _best_day(e, today)) for ch, e in data.review.items()}
    letters3 = sorted(day for ch, (box, day) in reached.items() if ch in LETTERS and box >= BOX_3)
    events = []
    if len(letters3) >= 10:
        events.append((letters3[9], 1))
    if len(letters3) == len(LETTERS):
        events.append((letters3[-1], 2))
    gold = [reached.get(ch, (0, None)) for ch in LETTERS] + [reached.get(ch, (0, None)) for ch in DIGITS]
    if all(box >= (BOX_6 if i < len(LETTERS) else BOX_4) for i, (box, _) in enumerate(gold)):
        events.append((max(day for _, day in gold), 3))
    return events


def wal_levels(data: Data) -> list:
    """(erreicht, nötig) je Stufe von Worked All Letters."""
    boxes = {ch: review.award_box(e) for ch, e in data.review.items()}
    letters3 = sum(boxes.get(ch, 0) >= BOX_3 for ch in LETTERS)
    gold = sum(boxes.get(ch, 0) >= BOX_6 for ch in LETTERS) + sum(boxes.get(ch, 0) >= BOX_4 for ch in DIGITS)
    return [(min(letters3, 10), 10), (letters3, len(LETTERS)), (gold, len(LETTERS) + len(DIGITS))]


def wal_progress(data: Data) -> tuple:
    """(erreicht, nötig) für die nächste Stufe von Worked All Letters."""
    levels = wal_levels(data)
    return next((step for step in levels if step[0] < step[1]), levels[-1])


def _quick_state(data: Data) -> list:
    """Je Grenze in QUICK_LIMITS: {Zeichen: Tag, an dem es die QUICK_HITS
    schnellen Treffer an zwei Tagen hatte} und {Zeichen: Treffer}."""
    totals = [{} for _ in QUICK_LIMITS]
    days = [{} for _ in QUICK_LIMITS]
    done = [{} for _ in QUICK_LIMITS]
    for s in sorted(data.sessions, key=lambda s: s.day):
        c = s.config
        if (c.get("mode") != "single" or _char_wpm(c) < MIN_CHAR_WPM
                or len(set(_text(c.get("charset")))) < QUICK_CHARSET):
            continue
        for char, counts in s.digest.quick.items():
            if char not in LETTERS + DIGITS:
                continue
            for index, n in enumerate(counts):
                if not n:
                    continue
                totals[index][char] = totals[index].get(char, 0) + n
                days[index].setdefault(char, set()).add(s.day)
                if totals[index][char] >= QUICK_HITS and len(days[index][char]) >= 2:
                    done[index].setdefault(char, s.day)
    return list(zip(done, totals))


def _quick(state: list) -> list:
    """Blitzmerker: [(Tag, Stufe)], sobald alle Buchstaben und Ziffern sitzen."""
    wanted = len(LETTERS + DIGITS)
    return [(max(done.values()), level) for level, (done, _) in enumerate(state, 1) if len(done) == wanted]


def _quick_hint(state: list, level: int) -> tuple:
    """Die ersten Zeichen, die für die nächste Stufe noch fehlen."""
    done, totals = state[level]
    missing = sorted((ch for ch in LETTERS + DIGITS if ch not in done), key=lambda ch: -totals.get(ch, 0))
    shown = " ".join(missing[:QUICK_HINT]) + (" …" if len(missing) > QUICK_HINT else "")
    return (N_("Noch offen: {words}"), {"words": shown})


def _flow(data: Data) -> list:
    """Mitschreiben im Fluss: [(Tag, effektives WPM)] je voller Klartext-Lauf in
    Kontinuierlich mit mindestens 90 % sauber; mit Wörtern höchstens Silber."""
    events = []
    for s in data.sessions:
        c = s.config
        if (c.get("mode") == "continuous" and c.get("content") in PLAIN_CONTENT and _full_run(s)
                and not c.get("user_words") and not c.get("word_gap")
                and _contains(c.get("charset"), koch.lesson_charset(15))
                and _char_wpm(c) >= MIN_CHAR_WPM and _clean_share(s.summary) >= 0.9):
            wpm = _effective_wpm(s)
            # Gold nur mit Wendungen oder QSO-Text: Einzelne Wörter (Abkürzungen
            # wie Klartext) werden bei hohem Tempo eher wiedererkannt.
            if c.get("content") in ("words", "plain"):
                wpm = min(wpm, FLOW_WORDS_MAX)
            events.append((s.day, wpm))
    return events


def _qrq(data: Data) -> list:
    events = []
    for s in data.sessions:
        c = s.config
        if (c.get("mode") == "continuous" and c.get("content", "chars") == "chars"
                and _num(c.get("group_len")) >= 5 and _contains(c.get("charset"), FULL_CHARSET)
                and not _farnsworth(c) and _full_run(s) and _clean_share(s.summary) >= 0.9):
            events.append((s.day, _char_wpm(c)))
    return events


def _highspeed(data: Data) -> list:
    """High-Speed: [(Tag, Zeichentempo)] je voller, sauberer Klartext-Lauf in
    Kontinuierlich mit Wendungen oder QSO-Text (einzelne Wörter werden bei
    hohem Tempo eher wiedererkannt), voller Zeichensatz, ohne Farnsworth."""
    events = []
    for s in data.sessions:
        c = s.config
        if (c.get("mode") == "continuous" and c.get("content") in HIGHSPEED_CONTENT and _full_run(s)
                and not c.get("user_words") and not c.get("word_gap")
                and _contains(c.get("charset"), FULL_CHARSET)
                and not _farnsworth(c) and _clean_share(s.summary) >= 0.9):
            events.append((s.day, _char_wpm(c)))
    return events


BAND_RANK = {"light": 1, "medium": 2, "heavy": 3}


def _qrn_runs(data: Data) -> list:
    """[(Tag, Band-Rang, Anteil)] der Läufe, die alle übrigen Bedingungen erfüllen."""
    runs = []
    for s in data.sessions:
        c, summary = s.config, s.summary
        mode, rank = c.get("mode"), BAND_RANK.get(_text(c.get("band")))
        if "band_min" in summary:
            # Die Bandbedingungen lassen sich mitten im Durchgang ändern: Es
            # zählt die schwächste Stufe darin (None: zwischendurch aus).
            rank = min(rank or 0, BAND_RANK.get(_text(summary.get("band_min")), 0)) or None
        if mode not in ("group", "continuous") or rank is None:
            continue
        if mode == "continuous" and c.get("content", "chars") != "chars":
            continue  # Klartext ist im Störnebel viel leichter (Zusammenhang); wie bei QRQ
        # Lautstärke der Störungen: der kleinste Wert im Durchgang. Fehlt er
        # (ältere Daten), gilt der beim Start, fehlt auch der, 100 %.
        gain = min(_num(c.get("band_gain"), 100), _num(summary.get("band_gain_min"), 100))
        if (gain < 100 or _num(summary.get("total")) < 200 or _char_wpm(c) < 20 or _effective_wpm(s) < 12
                or not _contains(c.get("charset"), koch.lesson_charset(25))):
            continue
        if mode == "continuous":
            share = _clean_share(summary)
        elif "first_try_total" in summary:
            # Wie beim Koch-Aufstieg nur der flüssige erste Versuch: kein
            # langes Überlegen, kein Wiederholen.
            share = _num(summary.get("first_try_correct")) / max(_num(summary.get("first_try_total")), 1)
        else:
            share = _num(summary.get("accuracy_pct")) / 100
        runs.append((s.day, rank, share))
    return runs


def _qrn_need(rank: int) -> float:
    return 0.85 if rank == 3 else 0.9


def _qrn(runs: list) -> list:
    return [(day, rank) for day, rank, share in runs if share >= _qrn_need(rank)]


BAND_NAMES = {1: N_("leicht"), 2: N_("mittel"), 3: N_("stark")}


def _qrn_hint(runs: list, level: int):
    rank = level + 1
    best = max(((share, r) for _, r, share in runs if r >= rank), default=None)
    if best is None:
        return N_("Noch kein Lauf ab Band {band}, der die übrigen Bedingungen erfüllt"), {"band": BAND_NAMES[rank]}
    return (N_("Bester Lauf ab Band {band}: {share} % (nötig {need} %)"),
            {"band": BAND_NAMES[rank], "share": int(best[0] * 100), "need": round(_qrn_need(rank) * 100)})


def _rufz(data: Data) -> list:
    events = []
    for r in data.results:
        if r.get("mode") != "rufz" or _num(r.get("total")) < 50 or r.get("prefixes"):
            continue
        if r.get("start_wpm") is not None and _num(r["start_wpm"]) < 20:
            continue  # Einträge ohne Starttempo (ältere Daten) zählen
        events.append((r["day"], _num(r.get("score"))))
    return events


def contest_errors(r: dict) -> int:
    """Fehler eines Contest-Ergebnisses: falsche Rufzeichen (busted), nicht im
    Log der Gegenstation (nil) und falscher Austausch zusammen."""
    return int(sum(_num(r.get(kind)) for kind in ("busted", "nil", "exchange")))


CONTEST_LEVELS = ((20, 1, 10), (25, 2, 20), (30, 3, 25))  # (WPM, Aktivität, QSOs in 10 Min.) je Stufe


def _contest_runs(data: Data) -> list:
    """[(Tag, WPM, Aktivität, QSOs in 10 Min., Fehler, Fehleranteil)] der Durchgänge ≥ 10 Min."""
    runs = []
    for r in data.results:
        minutes = _num(r.get("minutes"))
        if r.get("mode") != "contest" or minutes < 10 or not _num(r.get("total")):
            continue
        wpm, activity = _num(r.get("wpm")), _num(r.get("activity"), 1)
        rate = _num(r.get("correct")) / minutes * 10  # richtige QSOs in 10 Minuten
        errors = contest_errors(r)
        runs.append((r["day"], wpm, activity, rate, errors, errors / _num(r["total"])))
    return runs


def _contest_ok(level: int, errors: int, share: float) -> bool:
    return (share <= 0.10, share <= 0.05, errors <= 1)[level]


def _contest(runs: list) -> list:
    events = []
    for day, wpm, activity, rate, errors, share in runs:
        level = 0
        for i, (min_wpm, min_activity, min_rate) in enumerate(CONTEST_LEVELS):
            if wpm >= min_wpm and activity >= min_activity and rate >= min_rate and _contest_ok(i, errors, share):
                level = i + 1
        if level:
            events.append((day, level))
    return events


def _contest_hint(runs: list, level: int):
    min_wpm, min_activity, min_rate = CONTEST_LEVELS[level]
    fitting = [run for run in runs if run[1] >= min_wpm and run[2] >= min_activity]
    if not fitting:
        return (N_("Noch kein Durchgang mit ≥ {wpm} WPM und Aktivität ≥ {activity}"),
                {"wpm": min_wpm, "activity": min_activity})
    # Am nächsten: erst ohne zu viele Fehler, dann die höchste Rate.
    _, _, _, rate, errors, share = max(fitting, key=lambda run: (_contest_ok(level, run[4], run[5]), run[3]))
    return (N_("Bester Durchgang mit ≥ {wpm} WPM: {rate} QSOs in 10 Min. (nötig {need}), {errors} Fehler "
               "({share} %)"),
            {"wpm": min_wpm, "rate": int(rate), "need": min_rate, "errors": errors, "share": round(share * 100)})


_PORTABLE = {"P", "M", "MM", "AM", "QRP", "A"}


def wpx_prefix(call: str):
    """WPX-Präfix eines Rufzeichens (CQ-WPX-Regeln, vereinfacht): alles bis
    zur letzten Ziffer des Rufzeichenteils (DL1ABC -> DL1, S51A -> S51);
    /P und /M zählen nicht; ein Gast-Präfix ohne Ziffer zählt mit 0
    (OE/DL1ABC -> OE0), eine angehängte Ziffer ersetzt die eigene
    (W1AW/4 -> W4). None, wenn sich nichts ableiten lässt."""
    parts = [p for p in call.upper().strip().split("/") if p and p not in _PORTABLE]
    if not parts:
        return None
    base = max(parts, key=len)
    others = [p for p in parts if p is not base]
    digit = next((p for p in others if p.isdigit() and len(p) == 1), None)
    guest = next((p for p in others if not p.isdigit()), None)
    if guest:
        match = re.match(r"^(.*\d)", guest)
        return match.group(1) if match else guest + "0"
    match = re.match(r"^([A-Z0-9]*?\d+)[A-Z]*$", base)
    if not match:
        return None if not base.isalpha() else base[:2] + "0"
    prefix = match.group(1)
    if digit:
        prefix = re.sub(r"\d+$", digit, prefix)
    return prefix


def _heard_calls(data: Data):
    """(Tag, Rufzeichen) je richtig gehörtem Rufzeichen: aus dem Reiter
    Rufzeichen beim ersten Versuch, aus dem Contest ohne Rückfrage."""
    for s in data.sessions:
        if s.config.get("mode") == "callsign" and _char_wpm(s.config) >= MIN_CHAR_WPM:
            # Ohne Angabe zum ersten Versuch (ältere Daten) zählt richtig getippt.
            for sent in (*s.digest.first_ok, *s.digest.legacy_ok):
                yield s.day, sent
    for r in data.results:
        if r.get("mode") == "contest" and _num(r.get("wpm")) >= MIN_CHAR_WPM:
            # Nur Calls ohne Rückfrage (ältere Daten kennen den Unterschied nicht).
            for call in r.get("calls") or ():
                yield r["day"], _text(call)


def _wpx(data: Data) -> list:
    """WPX: laufende Zahl verschiedener Präfixe [(Tag, Anzahl)]."""
    first_day = {}
    for day, call in _heard_calls(data):
        prefix = wpx_prefix(call)
        if prefix and (prefix not in first_day or day < first_day[prefix]):
            first_day[prefix] = day
    return _cumulative((day, 1) for day in first_day.values())


def _listed_countries() -> dict:
    # Erst hier geladen: qso_text zieht die Oberfläche des Rufzeichen-Modus nach.
    from morsetrainer.core import qso_text
    return qso_text.listed_countries()


def _globetrotter(data: Data) -> list:
    """Weltenbummler: laufende Zahl verschiedener Länder [(Tag, Anzahl)]. Es
    zählen nur Rufzeichen aus der Liste, keine erfundenen; /P und /M ändern
    das Land nicht, andere Anhänge und Gast-Präfixe zählen nicht."""
    heard = list(_heard_calls(data))
    listed = _listed_countries() if heard else {}
    first_day = {}
    for day, call in heard:
        base = call[:-2] if call.endswith(("/P", "/M")) else call
        country = listed.get(base)
        if country and (country not in first_day or day < first_day[country]):
            first_day[country] = day
    return _cumulative((day, 1) for day in first_day.values())


def _globetrotter_hint() -> Optional[tuple]:
    if _listed_countries():
        return None
    return (N_("Dafür die Rufzeichenliste laden (Reiter Rufzeichen)."), {})


def _qso_understood(r: dict) -> bool:
    """Alles richtig, ohne „Nochmal“ und mit Zeichen ≥ 18 WPM; Ergebnisse
    ohne gespeichertes Zeichentempo (ältere Daten) zählen ohne diese
    Bedingung."""
    if r.get("char_wpm") is not None and _num(r["char_wpm"]) < MIN_CHAR_WPM:
        return False
    return bool(_num(r.get("total"))) and r.get("correct") == r.get("total") and not r.get("replays")


HEADPHONES_RUN = 3


def _headphones_run(data: Data):
    """Kopfhörer: ([(Tag, WPM)], Folge). Zwei Serien aus verstandenen QSOs
    (Kopfhören mit Fragen): Bronze zählt alle Längen in Folge; Silber und Gold
    zählen nur normale und lange QSOs, kurze brechen diese Serie nicht und
    verlängern sie nicht (ein kurzes QSO ist eher Merken als Kopfhören über
    längere Zeit). Ein nicht verstandenes QSO bricht beide. Je Dreierfolge
    zählt das langsamste Tempo. Die Folge ist die laufende Länge der zweiten
    Serie."""
    events, any_run, long_run = [], [], []
    bronze = BY_KEY["headphones"].targets[0]
    for r in data.results:
        if r.get("mode") != "qso_head" or r.get("kind") != RAGCHEW or r.get("word_gap"):
            continue
        if not _qso_understood(r):
            any_run, long_run = [], []
            continue
        short = r.get("length") == "Kurz"
        wpm = _num(r.get("wpm"))
        any_run.append((wpm, short))
        if len(any_run) >= HEADPHONES_RUN:
            last = any_run[-HEADPHONES_RUN:]
            found = min(w for w, _ in last)
            events.append((r["day"], min(found, bronze) if any(k for _, k in last) else found))
        if not short:
            long_run.append(wpm)
            if len(long_run) >= HEADPHONES_RUN:
                events.append((r["day"], min(long_run[-HEADPHONES_RUN:])))
    return events, len(long_run)


def _headphones(data: Data) -> list:
    return _headphones_run(data)[0]


def _headphones_hint(data: Data, level: int):
    """Silber und Gold: wie viele normale QSOs in Folge schon verstanden sind."""
    if level < 1:
        return None
    _, run = _headphones_run(data)
    return (N_("Silber und Gold: {n} von {need} normalen QSOs in Folge; kurze zählen hier nicht"),
            {"n": run % HEADPHONES_RUN, "need": HEADPHONES_RUN})


# Verwechslung überwunden: Paar war in einem 30-Tage-Fenster unter den
# häufigsten 10 (≥ 5 Verwechslungen, ≥ 5 % Anteil), danach 28 Tage lang
# beide Zeichen je ≥ 40 Versuche mit höchstens einer Verwechslung.
CONFUSION_WINDOW = 30
CONFUSION_TOP = 10
CONFUSION_MIN = 5
CONFUSION_SHARE = 0.05
CLEAN_DAYS = 28
CLEAN_ATTEMPTS = 40


def _random_chars(session: Session) -> bool:
    mode = session.config.get("mode")
    return mode in ("single", "group") or (
        mode == "continuous" and session.config.get("content", "chars") == "chars")


def _daily_char_counts(data: Data):
    """Je Tag: Versuche je Zeichen und Verwechslungen je Paar (aus Zufallszeichen)."""
    attempts, confusions = {}, {}
    for s in data.sessions:
        if not _random_chars(s):
            continue
        day_attempts = attempts.setdefault(s.day, {})
        day_confusions = confusions.setdefault(s.day, {})
        for sent, n in s.digest.attempts.items():
            day_attempts[sent] = day_attempts.get(sent, 0) + n
        for pair, n in s.digest.confusions:
            day_confusions[pair] = day_confusions.get(pair, 0) + n
    return attempts, confusions


def _joint_attempts(data: Data, pairs) -> dict:
    """Je Tag: Gelegenheiten, ein Paar zu verwechseln, aus Zufallszeichen. Nur
    Durchgänge, in denen beide Zeichen vorkamen, zählen (je Durchgang die
    kleinere der beiden Versuchszahlen); wer sie getrennt übt, kann sie nicht
    verwechseln."""
    together = {}
    for s in data.sessions:
        if not _random_chars(s):
            continue
        for pair in pairs:
            first, second = tuple(pair)
            both = min(s.digest.attempts.get(first, 0), s.digest.attempts.get(second, 0))
            if both:
                day = together.setdefault(s.day, {})
                day[pair] = day.get(pair, 0) + both
    return together


def _window_sum(per_day: dict, first: date, last: date) -> dict:
    out = {}
    day = first
    while day <= last:
        for key, n in per_day.get(day, {}).items():
            out[key] = out.get(key, 0) + n
        day += timedelta(days=1)
    return out


def _sliding_sums(per_day: dict, days: list, width: int):
    """Je Tag aus `days` (aufsteigend, alle Tage mit Einträgen in `per_day`):
    (Tag, Summen je Schlüssel über die letzten `width` Tage). Das dict wird
    weitergeschoben statt neu summiert und gilt nur bis zum nächsten Schritt;
    Schlüssel, die aus dem Fenster gefallen sind, stehen mit 0 darin."""
    window, sums = deque(), {}
    for day in days:
        for key, n in per_day.get(day, {}).items():
            sums[key] = sums.get(key, 0) + n
        window.append(day)
        start = day - timedelta(days=width - 1)
        while window[0] < start:
            for key, n in per_day.get(window.popleft(), {}).items():
                sums[key] -= n
        yield day, sums


def _ranked_windows(per_day: dict, days: list, width: int, top: int):
    """Je Tag aus `days` (aufsteigend, alle Tage mit Einträgen in `per_day`):
    (Tag, die `top` häufigsten Schlüssel der letzten `width` Tage als
    [(Schlüssel, Summe)]). Bei gleicher Summe gilt die Reihenfolge, in der die
    Schlüssel im Fenster zuerst auftauchen (wie beim Summieren von vorn)."""
    window, sums, seen, order = deque(), {}, {}, {}
    for day in days:
        entries = per_day.get(day, {})
        order[day] = {key: i for i, key in enumerate(entries)}
        for key, n in entries.items():
            sums[key] = sums.get(key, 0) + n
            seen.setdefault(key, deque()).append(day)
        window.append(day)
        start = day - timedelta(days=width - 1)
        while window[0] < start:
            old = window.popleft()
            for key, n in per_day.get(old, {}).items():
                sums[key] -= n
                seen[key].popleft()
                if not seen[key]:
                    del seen[key], sums[key]
            del order[old]
        ranked = sorted(sums.items(), key=lambda item: (-item[1], seen[item[0]][0], order[seen[item[0]][0]][item[0]]))
        yield day, ranked[:top]


def _confusion_state(data: Data):
    """(überwunden [(Tag, 1)], offene Paare {Paar: letzter Problemtag},
    Versuche je Tag, Verwechslungen je Tag)."""
    attempts, confusions = _daily_char_counts(data)
    if not attempts:
        return [], {}, attempts, confusions
    days = sorted(attempts)
    # Tage, an denen ein Paar verwechselt wurde und (im Fenster bis dahin)
    # zu den häufigsten gehörte.
    problem_days = {}
    windows = zip(_sliding_sums(attempts, days, CONFUSION_WINDOW),
                  _ranked_windows(confusions, days, CONFUSION_WINDOW, CONFUSION_TOP))
    for (day, tries), (_, ranked) in windows:
        for pair, n in ranked:
            if not confusions.get(day, {}).get(pair):
                continue
            pair_tries = sum(tries.get(ch, 0) for ch in pair)
            if n >= CONFUSION_MIN and pair_tries and n / pair_tries >= CONFUSION_SHARE:
                problem_days.setdefault(pair, []).append(day)
    overcome = []
    open_pairs = {pair: max(marked) for pair, marked in problem_days.items()}
    waiting = dict(open_pairs)
    joint = _joint_attempts(data, open_pairs)
    clean = zip(_sliding_sums(attempts, days, CLEAN_DAYS), _sliding_sums(confusions, days, CLEAN_DAYS),
                _sliding_sums(joint, days, CLEAN_DAYS))
    for (day, tries), (_, conf), (_, together) in clean:
        if not waiting:
            break
        start = day - timedelta(days=CLEAN_DAYS - 1)
        for pair, last_problem in list(waiting.items()):
            # Frühestens 28 Tage nach dem letzten Tag als Problem, Fenster danach.
            if start <= last_problem:
                continue
            if together.get(pair, 0) >= CLEAN_ATTEMPTS and conf.get(pair, 0) <= 1:
                overcome.append((day, 1))
                del open_pairs[pair], waiting[pair]
    return overcome, open_pairs, attempts, confusions


def _confusion_hint(state, today: date):
    """Hinweis für „Verwechslung überwunden“: das offene Paar, das dem Ziel am
    nächsten ist, als (Text mit Platzhaltern, Werte)."""
    _, open_pairs, attempts, confusions = state
    candidates = []
    for pair, last_problem in open_pairs.items():
        start = max(last_problem + timedelta(days=1), today - timedelta(days=CLEAN_DAYS - 1))
        tries = _window_sum(attempts, start, today)
        days_left = max(0, (last_problem + timedelta(days=CLEAN_DAYS) - today).days)
        fewest = min(tries.get(ch, 0) for ch in pair)
        candidates.append((days_left, -min(fewest, CLEAN_ATTEMPTS), pair, fewest))
    if not candidates:
        return N_("Noch kein Paar unter deinen häufigsten Verwechslungen"), {}
    days_left, _, pair, fewest = min(candidates, key=lambda candidate: candidate[:2])
    return (N_("Nächstes Paar {pair}: noch {days} Tage ohne Verwechslung, {tries} / {need} Versuche je Zeichen"),
            {"pair": "/".join(sorted(pair)), "days": days_left, "tries": fewest, "need": CLEAN_ATTEMPTS})


def _endurance(data: Data, today: date) -> list:
    """Tage mit genug Übung; Tage nach heute (falsch gestellte Uhr) zählen nicht."""
    days = []
    for key, seconds in data.practice.items():
        try:
            day = date.fromisoformat(key)
        except ValueError:
            continue
        if day <= today and seconds >= DAY_GOAL_S:
            days.append((day, 1))
    return _cumulative(days)


def _stars(data: Data, today: date) -> list:
    """Sterne der Tagesübung, aufsummiert wie in der Lebenslinie; Tage nach
    heute (falsch gestellte Uhr) zählen nicht."""
    state = data.daily or {}
    days = []
    for key in state.get("days", {}):
        try:
            day = date.fromisoformat(key)
        except (TypeError, ValueError):
            continue
        if day > today:
            continue
        days.append((day, len(daily.stars_on(state, day))))
    return _cumulative(days)


def _heard(data: Data) -> list:
    return _cumulative((s.day, s.digest.correct) for s in data.sessions
                       if _random_chars(s) and _char_wpm(s.config) >= MIN_CHAR_WPM)


def _first_qso(data: Data) -> list:
    return [(r["day"], 1) for r in data.results
            if r.get("mode") in ("qso_quiz", "qso_head") and r.get("kind") == RAGCHEW and _qso_understood(r)
            and not r.get("word_gap")
            and _num(r.get("wpm")) >= 15]


def _all_contests(data: Data) -> list:
    first_day = {}
    for r in data.results:
        total = _num(r.get("total"))
        if (r.get("mode") == "contest" and r.get("contest") in CONTEST_KINDS and total >= 30
                and contest_errors(r) / total <= 0.10):
            first_day.setdefault(r["contest"], r["day"])
    return _cumulative((day, 1) for day in first_day.values())


def _club(data: Data) -> list:
    """Tage mit zusammen ≥ 10 Min. Netzwerk-Übung, mitgemacht oder geleitet.
    Protokolle ohne Dauer (ältere Daten): Der Tag zählt schon durch die
    Teilnahme."""
    seconds = {}
    for s in data.sessions:
        if s.config.get("mode") == "network":
            duration = s.summary.get("duration_s")
            seconds[s.day] = seconds.get(s.day, 0) + (_num(duration) if duration is not None else CLUB_MIN_S)
    for r in data.results:
        if r.get("mode") == "network":
            seconds[r["day"]] = seconds.get(r["day"], 0) + _num(r.get("duration_s"))
    return _cumulative((day, 1) for day, total in seconds.items() if total >= CLUB_MIN_S)


def _learned_words(data: Data, wanted: tuple) -> list:
    """[(Tag, Wort)] für jedes Wort aus `wanted`, das im Wörter-Modus dreimal
    beim ersten Hören richtig war, an mindestens zwei Tagen."""
    hits = {}
    for s in data.sessions:
        if s.config.get("mode") != "word" or _char_wpm(s.config) < MIN_CHAR_WPM:
            continue
        for sent, n in s.digest.first_ok.items():
            if sent in wanted:
                hits.setdefault(sent, []).append((s.day, n))
    done = []
    for word, counted in hits.items():
        total, days = 0, set()
        for day, n in sorted(counted, key=lambda item: item[0]):
            total += n
            days.add(day)
            if total >= 3 and len(days) >= 2:
                done.append((day, word))
                break
    return done


def _q_groups(data: Data) -> list:
    """Q-Gruppen-Kenner: laufende Zahl der gelernten Q-Gruppen [(Tag, Anzahl)]."""
    return _cumulative((day, 1) for day, _ in _learned_words(data, Q_GROUPS))


def _lingo(data: Data) -> list:
    """Funkerdeutsch: laufende Zahl der gelernten Abkürzungen [(Tag, Anzahl)]."""
    return _cumulative((day, 1) for day, _ in _learned_words(data, LINGO))


def _lingo_hint(data: Data) -> tuple:
    """Die ersten noch offenen Abkürzungen: Sonst wüsste niemand, welche zählen."""
    learned = {word for _, word in _learned_words(data, LINGO)}
    missing = [display_text(word) for word in LINGO if word not in learned]
    shown = " ".join(missing[:LINGO_HINT]) + (" …" if len(missing) > LINGO_HINT else "")
    return (N_("Noch offen: {words}"), {"words": shown})


def _digits(data: Data, today: date) -> list:
    reached = sorted(_best_day(e, today) for ch, e in data.review.items()
                     if ch in DIGITS and review.award_box(e) >= BOX_3)
    return [(day, n) for n, day in enumerate(reached, 1)]


def evaluate(data: Optional[Data] = None, today: Optional[date] = None) -> dict:
    """Stand aller Diplome aus den gespeicherten Daten: {Schlüssel: Status}."""
    return _evaluate(data or load_data(), today or date.today())


def _evaluate(data: Data, today: date) -> dict:
    qrn_runs = _guarded("qrn", lambda: _qrn_runs(data), [])
    contest_runs = _guarded("contest", lambda: _contest_runs(data), [])
    confusion = _guarded("confusion", lambda: _confusion_state(data), None)
    quick = _guarded("quick", lambda: _quick_state(data), None)
    checks = {
        "koch": lambda: _koch(data), "quick": lambda: _quick(quick) if quick else [],
        "wal": lambda: _wal(data, today), "flow": lambda: _flow(data),
        "qrq": lambda: _qrq(data), "highspeed": lambda: _highspeed(data), "qrn": lambda: _qrn(qrn_runs), "rufz": lambda: _rufz(data),
        "contest": lambda: _contest(contest_runs), "wpx": lambda: _wpx(data),
        "globetrotter": lambda: _globetrotter(data),
        "headphones": lambda: _headphones(data),
        "confusion": lambda: _cumulative(confusion[0]) if confusion else [],
        "endurance": lambda: _endurance(data, today), "stars": lambda: _stars(data, today), "heard": lambda: _heard(data),
        "first_qso": lambda: _first_qso(data), "all_contests": lambda: _all_contests(data),
        "club": lambda: _club(data), "q_groups": lambda: _q_groups(data),
        "lingo": lambda: _lingo(data), "digits": lambda: _digits(data, today),
    }
    statuses = {}
    for award in AWARDS:
        found = _guarded(award.key, checks[award.key], [])
        value = max((v for _, v in found), default=0)
        statuses[award.key] = _status(award, level_dates(found, award.targets, award.two_days), value)
    statuses["wal"].level_progress = _guarded("wal", lambda: wal_levels(data), None)
    if statuses["wal"].next_level is not None:
        statuses["wal"].progress = _guarded("wal", lambda: wal_progress(data), None)
    if quick:
        steps = [(len(done), len(LETTERS + DIGITS)) for done, _ in quick]
        statuses["quick"].level_progress = steps
        if statuses["quick"].next_level is not None:
            statuses["quick"].progress = steps[statuses["quick"].next_level]
    hints = {"qrn": lambda level: _qrn_hint(qrn_runs, level),
             "quick": lambda level: _quick_hint(quick, level) if quick else None,
             "contest": lambda level: _contest_hint(contest_runs, level),
             "confusion": lambda level: _confusion_hint(confusion, today) if confusion else None,
             "headphones": lambda level: _headphones_hint(data, level),
             "lingo": lambda level: _lingo_hint(data),
             "globetrotter": lambda level: _globetrotter_hint()}
    for key, hint in hints.items():
        status = statuses[key]
        if status.next_level is not None and not status.second_day:
            status.hint = _guarded(key, lambda: hint(status.next_level), None)
    return statuses


# Diplome, deren Auswertung schon einmal gescheitert ist (nur einmal ins
# Fehlerprotokoll je Programmlauf).
_failed = set()


def _guarded(key: str, compute, default):
    """`compute()`, oder `default`, wenn es an unerwarteten Daten scheitert
    (von Hand veränderte oder beschädigte Dateien): Dann fehlt nur dieses
    eine Diplom, die anderen und der Rest nach der Übung laufen weiter.
    Der Fehler kommt ins Fehlerprotokoll, damit er sich finden lässt."""
    try:
        return compute()
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        if key not in _failed:
            _failed.add(key)
            errorlog.record(*sys.exc_info())
        return default


# --- Protokoll ---------------------------------------------------------------------
def load() -> dict:
    """Gespeicherter Stand der Siegel: {"seals": {Diplom: {Stufe: Tag}},
    "seeded": schon einmal nachgetragen}; Ungültiges fällt weg."""
    data = db.load_state(STATE_KEY, {})
    seals = data.get("seals") if isinstance(data.get("seals"), dict) else {}
    return {"seals": {k: v for k, v in seals.items() if isinstance(v, dict)}, "seeded": bool(data.get("seeded"))}


def save(state: dict) -> None:
    """Speichert den Stand der Siegel; scheitert das, bleibt es beim alten Stand
    ohne Fehlermeldung."""
    try:
        db.save_state(STATE_KEY, state)
    except (db.Error, OSError):
        pass


def seals_of(state: dict, key: str) -> dict:
    """{Stufe: Tag} der schon vergebenen Siegel eines Diploms. Stufen außerhalb von
    LEVEL_NAMES (von Hand geändert, neuere Version) bleiben weg: Die Lebenslinie
    kennt für sie weder Name noch Farbe."""
    out = {}
    for level, day in state["seals"].get(key, {}).items():
        try:
            number = int(level)
            if 0 <= number < len(LEVEL_NAMES):
                out[number] = date.fromisoformat(day)
        except (TypeError, ValueError):
            continue
    return out


def check(today: Optional[date] = None, data: Optional[Data] = None, statuses: Optional[dict] = None):
    """Neue Siegel eintragen. Rückgabe (neu, nachgetragen): `neu` ist eine
    Liste (Schlüssel, Stufe) für das Diplom-Fenster; beim allerersten Aufruf
    wird still nachgetragen und `nachgetragen` ist die Zahl der Diplome
    (sonst None). `statuses`: schon vorhandenes Ergebnis von evaluate()."""
    today = today or date.today()
    state = load()
    statuses = statuses if statuses is not None else evaluate(data, today)
    first_time = not state["seeded"]
    new = []
    for award in AWARDS:
        have = seals_of(state, award.key)
        for level, day in enumerate(statuses[award.key].dates):
            if day is None or level in have:
                continue
            state["seals"].setdefault(award.key, {})[str(level)] = (day if first_time else today).isoformat()
            new.append((award.key, level))
    state["seeded"] = True
    if new or first_time:
        save(state)
    if first_time:
        return [], len({key for key, _ in new})
    return new, None


def overview(state: Optional[dict] = None, statuses: Optional[dict] = None) -> list:
    """[(Diplom, Status)] für die Übersicht. Die Tage der Siegel kommen aus
    dem Protokoll, wo es sie schon gibt; was noch nicht eingetragen ist,
    zeigt den Tag aus der Auswertung. Diplome, die nur gemeinsam mit
    anderen gehen (Clubabend), stehen ohne Siegel am Ende: Wer allein übt,
    hat sonst mitten in der Liste ein Ziel, das er allein nie erreicht."""
    state = state if state is not None else load()
    statuses = statuses if statuses is not None else evaluate()
    out = []
    for award in AWARDS:
        status = statuses[award.key]
        have = seals_of(state, award.key)
        merged = [have.get(level, day) for level, day in enumerate(status.dates)]
        if merged == status.dates:
            out.append((award, status))
            continue
        shown = _status(award, merged, status.value)
        if award.stepped:
            shown.level_progress = status.level_progress  # gezählt aus den Daten, nicht aus den Tagen
        if shown.next_level == status.next_level:
            shown.hint = status.hint
            if award.key in ("wal", "quick"):
                shown.progress = status.progress
        out.append((award, shown))
    return sorted(out, key=lambda row: row[0].together and not any(row[1].dates))


def level_name(award: Award, level: int) -> str:
    """Stufenname (deutsch, über tr() anzeigen); ohne Stufen leer."""
    return LEVEL_NAMES[level] if award.levels else ""
