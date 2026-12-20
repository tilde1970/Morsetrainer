"""Wörter für den Wörter-Modus: CW-Abkürzungen, Q-Gruppen und Wörter, wie
sie in QSOs vorkommen (WORDS, „Abkürzungen“), dazu ausgeschriebene Wörter
(PLAIN_WORDS, „Klartext“) und Wendungen (PHRASES). Zu Abkürzungen gibt es
eine kurze Bedeutung, die nach der Antwort angezeigt wird ("" =
selbsterklärend).

Gesendet werden nur Wörter, die ausschließlich aus Zeichen des
eingestellten Zeichensatzes bestehen; so gibt es schon in frühen
Koch-Lektionen etwas zu hören.

Eigene Wörter stehen in woerter.txt im Datenverzeichnis (siehe
load_words) und kommen zu den eingebauten dazu."""
import random
import statistics
from pathlib import Path
from typing import Optional

from morsetrainer import DATA_DIR, i18n
from morsetrainer.i18n import N_, tr
from morsetrainer.core.morse import MORSE_CODE

USER_WORDS_FILE = DATA_DIR / "woerter.txt"

USER_WORDS_TEMPLATE = N_("""\
# Eigene Wörter für „Wörter“ (Reiter Einzeln) und „Am Stück“ im Morsetrainer.
#
# Ein Wort pro Zeile, optional mit Bedeutung nach dem ersten „=“, die nach
# der Antwort angezeigt wird. Zeilen mit # sind Kommentare. Groß- und
# Kleinschreibung ist egal, Ä/Ö/Ü/ß werden zu AE/OE/UE/SS. Wörter mit
# Leerzeichen oder Zeichen, die es nicht im Morsecode gibt, werden
# übersprungen. Die Wörter kommen zu den eingebauten dazu; steht hier ein
# eingebautes Wort mit Bedeutung, gilt deine Bedeutung.
#
# Nach dem Speichern den Durchgang neu starten.
#
# Beispiele:
# DARC = Deutscher Amateur-Radio-Club
# OV = Ortsverband
# SOTA = Summits on the Air
""")

_UMLAUTS = str.maketrans({"Ä": "AE", "Ö": "OE", "Ü": "UE", "ß": "SS", "ẞ": "SS"})


def sendable(text: str):
    """Fremden Text fürs Morsen aufbereiten: groß, Umlaute und ß umschrieben
    (AE, OE, UE, SS). Gibt (Text ohne nicht sendbare Zeichen, diese Zeichen
    ohne Doppelte) zurück; Leerzeichen und Zeilenumbrüche bleiben."""
    upper = text.upper().translate(_UMLAUTS)
    kept = "".join(ch for ch in upper if ch.isspace() or ch in MORSE_CODE)
    dropped = dict.fromkeys(ch for ch in upper if not ch.isspace() and ch not in MORSE_CODE)
    return kept, "".join(dropped)

WORDS = {
    # Q-Gruppen
    "QRG": "Frequenz", "QRL": "beschäftigt / Frequenz belegt?", "QRM": "Störungen durch andere Stationen",
    "QRN": "atmosphärische Störungen", "QRO": "hohe Leistung", "QRP": "kleine Leistung",
    "QRQ": "schneller geben", "QRS": "langsamer geben", "QRT": "Sendeschluss",
    "QRU": "nichts mehr für dich", "QRV": "bereit", "QRX": "bitte warten",
    "QRZ": "wer ruft?", "QSB": "Schwund (Fading)", "QSK": "Mithören zwischen den Zeichen",
    "QSL": "Bestätigung", "QSO": "Funkverbindung", "QSY": "Frequenzwechsel",
    "QTH": "Standort", "QTR": "Uhrzeit",
    "QSP": "weitergeben (Nachricht an eine dritte Station vermitteln)",
    "QTC": "Nachrichten (im WAE-Contest: ein gemeldetes QSO)",
    # Abkürzungen
    "ABT": "about – ungefähr", "AGN": "again – nochmal", "ANT": "antenna – Antenne",
    "BK": "break – Umschalten", "CFM": "confirm – bestätige", "CL": "closing – schließe die Station",
    "CPY": "copy – aufnehmen", "CQ": "allgemeiner Anruf", "CUAGN": "see you again – auf Wiederhören",
    "CUL": "see you later – bis später", "DE": "von", "DR": "dear – lieber",
    "ES": "und", "FB": "fine business – prima", "FER": "for – für", "GA": "good afternoon / go ahead – bitte senden",
    "GB": "goodbye", "GD": "good – gut, guten Tag (auch in GD DX: viel Erfolg bei Fernverbindungen)", "GE": "good evening", "GL": "good luck – viel Glück",
    "GM": "good morning", "GN": "good night", "HI": "Lachen", "HR": "here – hier",
    "HW": "how – wie (aufgenommen)?", "MNI": "many – viele", "NR": "number / near – Nummer / nahe bei",
    "NW": "now – jetzt", "OM": "old man – Funkfreund", "OP": "operator – Funker",
    "PSE": "please – bitte", "PWR": "power – Leistung", "RIG": "Funkgerät",
    "RPT": "repeat/report – wiederholen/Rapport", "RST": "Rapport (Lesbarkeit, Stärke, Ton)",
    "SIG": "signal", "SRI": "sorry – Entschuldigung", "TEMP": "Temperatur",
    "TKS": "thanks – danke", "TNX": "thanks – danke", "TU": "thank you – danke",
    "UR": "your/you are – dein/du bist", "VY": "very – sehr", "WX": "weather – Wetter",
    "XYL": "Ehefrau", "YL": "young lady – Funkerin", "73": "viele Grüße",
    "88": "Liebe und Küsse", "5NN": "Rapport 599 (gekürzt)", "599": "bester Rapport",
    "TEST": "Contest-Anruf", "UP": "höher auf der Frequenz hören (Split); bei Antennen auch: Höhe über Grund, z. B. UP 12M (nicht das 12-m-Band)", "NIL": "nichts / nicht im Log (im Contest)",
    "OK": "", "RR": "roger – verstanden", "RE": "regarding – betreffend",
    # Wörter aus typischen QSOs
    "NAME": "", "HERE": "", "THE": "", "AND": "", "ARE": "", "IS": "", "AT": "", "IN": "",
    "ON": "", "TO": "", "FOR": "", "MY": "", "ME": "", "SO": "", "NO": "", "SURE": "",
    "NICE": "", "GOOD": "", "FINE": "", "MEET": "", "WELL": "", "SUN": "", "SUNNY": "",
    "RAIN": "", "WARM": "", "COLD": "", "WIND": "", "SNOW": "", "CLOUDY": "", "HOT": "",
    "WIRE": "", "DIPOLE": "", "YAGI": "", "VERT": "vertical – Vertikalantenne",
    "KEY": "Taste", "BUG": "halbautomatische Taste", "PADDLE": "Paddle",
    "WATT": "", "WATTS": "", "BAND": "", "MTR": "meter", "MTRS": "meters",
    "LOG": "", "CARD": "", "BURO": "QSL-Büro", "DIRECT": "", "LOTW": "Logbook of the World",
    "SWL": "Kurzwellenhörer", "RX": "receiver – Empfänger", "TX": "transmitter – Sender",
    "TRX": "Transceiver", "ALL": "", "NOT": "", "BUT": "", "NEW": "", "OLD": "",
    "YEARS": "", "AGE": "", "JOB": "", "RETIRED": "", "HOME": "", "TOWN": "", "CITY": "",
    "NEAR": "", "WORK": "", "SEE": "", "HOPE": "", "SOON": "", "TIME": "", "LATE": "",
    "EARLY": "", "BEST": "", "WISHES": "", "PSED": "pleased – erfreut", "QRPP": "sehr kleine Leistung",
    "TMW": "tomorrow – morgen", "TDY": "today – heute", "YR": "year – Jahr",
    "BCNU": "be seeing you – bis bald", "ENUF": "enough – genug", "WKD": "worked – gearbeitet",
    "WL": "well/will", "WPM": "words per minute", "INFO": "", "SPEED": "",
    "DX": "große Entfernung – Fernverbindung, ferne Station", "CU": "see you – bis dann", "RPRT": "report – Rapport",
    "GUD": "good – gut", "HPE": "hope – hoffe", "CONDX": "conditions – Ausbreitungsbedingungen",
    "SKED": "schedule – Verabredung", "OT": "old timer – alter Hase", "OB": "old boy – Funkfreund (wie OM)",
    "UFB": "ultra fine business – super", "DOK": "Distrikts-Ortsverbandskenner",
    "SIGS": "signals – Signale", "HVY": "heavy – stark (z. B. HVY QRM)", "WID": "with – mit", "FM": "from – von (auch Betriebsart FM)",
    "HV": "have – habe", "BTW": "by the way – übrigens", "ANTENNA": "", "CONTEST": "",
    "SN": "soon – bald", "BN": "been – gewesen", "OPR": "operator – Funker", "HNY": "happy new year",
    "WKG": "working – arbeite (mit)", "CONDS": "conditions – Ausbreitungsbedingungen",
    "BTU": "back to you – zurück an dich", "MW": "Milliwatt (auch Megawatt, Mittelwelle)",
    "KW": "Kilowatt (im Deutschen auch Kurzwelle)",
    "R": "roger – verstanden", "K": "kommen – bitte senden",
    # Betriebszeichen als eigene „Wörter“ (Platzhalter siehe morse.PROSIGNS);
    # AR (+) und BT (=) nicht, die rahmen den Durchgang schon ein.
    "(": "KN – nur die gerufene Station senden", "*": "SK – Ende der Verbindung",
}

# Wendungen, wie sie in QSOs am Stück fallen: als Ganzes gehört statt Wort
# für Wort (Chunking). Betriebszeichen als Platzhalter (siehe morse.PROSIGNS).
PHRASES = {
    "CQ CQ DE": "allgemeiner Anruf von …", "PSE K": "bitte kommen", "PSE (": "bitte kommen, nur du",
    "TNX FER CALL": "danke für den Anruf", "TNX FER QSO": "danke für die Verbindung",
    "TNX FER RPRT": "danke für den Rapport", "UR RST 599": "dein Rapport 599", "UR RST IS 579": "dein Rapport ist 579",
    "UR 5NN": "dein Rapport 599", "NAME HR IS": "mein Name ist", "MY NAME IS": "mein Name ist",
    "QTH HR IS": "mein Standort ist", "MY QTH IS": "mein Standort ist", "HW CPY": "wie aufgenommen?",
    "HW CPY OM": "wie aufgenommen, OM?", "SOLID CPY": "alles gut aufgenommen", "FB OM": "prima, OM",
    "R R TNX": "verstanden, danke", "ALL OK": "alles aufgenommen", "PSE AGN": "bitte nochmal",
    "PSE RPT UR NAME": "bitte deinen Namen wiederholen", "QRZ": "wer ruft?", "AGN PSE": "nochmal bitte",
    "RIG HR IS": "mein Funkgerät ist", "PWR IS 100W": "Leistung 100 Watt", "ANT IS DIPOLE": "Antenne ist ein Dipol",
    "WX HR SUNNY": "hier sonnig", "WX IS CLOUDY": "Wetter bewölkt", "TEMP IS 20C": "Temperatur 20 Grad",
    "GUD DX": "viel Erfolg bei Fernverbindungen", "73 ES GL": "viele Grüße und viel Glück",
    "73 ES CUAGN": "viele Grüße, auf Wiederhören", "CUL 73": "bis später, viele Grüße", "TU 73": "danke, viele Grüße",
    "GM OM": "guten Morgen, OM", "GA OM": "guten Tag, OM", "GE OM": "guten Abend, OM",
    "GL ES 73": "viel Glück und viele Grüße", "HPE CUAGN": "hoffe auf Wiederhören", "VY 73": "sehr viele Grüße",
    "QSL VIA BURO": "QSL über das Büro", "QSL VIA LOTW": "QSL über LoTW", "# TU": "Umschalten, danke",
    "TNX ES 73": "danke und viele Grüße", "5NN TU": "599, danke", "TU UP": "danke, höre höher",
    "QRL?": "Frequenz belegt?", "QSY UP": "gehe höher", "QRS PSE": "bitte langsamer", "QRQ": "schneller",
    "UR SIGS FB": "deine Signale sind prima", "HVY QRM": "starke Störungen", "HVY QSB": "starker Schwund",
    "CONDX NOT GUD": "Bedingungen nicht gut", "TNX FER NICE QSO": "danke für das nette QSO",
    "SRI QRM": "Entschuldigung, Störungen", "DR OM": "lieber OM", "HR QRU": "hier nichts mehr",
    "RR TU": "verstanden, danke", "TNX QSO": "danke für die Verbindung", "GM ES TNX": "guten Morgen und danke",
    "73 TU EE": "viele Grüße, danke (dit dit)", "TU 73 *": "danke, viele Grüße, Ende", "OP HR IS": "Funker hier ist",
    "UR NAME?": "dein Name?", "PSE QSL": "bitte bestätigen",
    "QSP?": "gibst du weiter an …?", "PSE QSP": "bitte weitergeben", "TNX QSP": "danke fürs Weitergeben",
    "QTC?": "wie viele Nachrichten hast du?", "QTC 3/7": "WAE-Contest: dritte Serie mit sieben gemeldeten QSOs",
    "GD DX": "viel Erfolg bei Fernverbindungen",
}


# Klartext: häufige ausgeschriebene englische Wörter aus QSOs (Reiter Wörter,
# Am Stück, Sprechen, Netzwerk: „Klartext“), getrennt von WORDS mit den
# Abkürzungen; die ausgeschriebenen Wörter dort stehen auch hier. Ohne
# Bedeutung: Sie erklären sich selbst.
PLAIN_WORDS = dict.fromkeys("""
    THE AND ARE IS AT IN ON TO FOR MY ME SO NO NOT BUT ALL OF IT AS BE WAS WERE AM BEEN HAVE HAS
    HAD WILL WOULD CAN COULD WITH FROM THIS THAT THERE THEY WE YOU YOUR OUR US HE SHE HIS HER IF
    OR VERY MUCH MORE MOST SOME ANY ONLY JUST ALSO STILL AGAIN BACK HERE NOW THEN WHEN WHAT WHERE
    HOW WHO WHY YES UP DOWN OUT ABOUT OVER AFTER BEFORE SURE WELL TODAY TOMORROW TONIGHT YESTERDAY
    WEEK WEEKEND MONTH YEAR YEARS DAY DAYS NIGHT MORNING EVENING AFTERNOON HOUR HOURS MINUTES TIME
    LATE EARLY SOON HELLO THANKS THANK DEAR FRIEND FRIENDS NICE GOOD FINE GREAT BEST WISHES
    REGARDS PLEASE SORRY HOPE MEET SEE GLAD PLEASED ENJOY ENJOYED CHAT CONTACT PLEASURE LUCK HAPPY
    NAME CALL CALLSIGN STATION REPORT SIGNAL SIGNALS STRONG WEAK LOUD CLEAR COPY SOLID NOISE
    FADING STATIC POWER WATT WATTS ANTENNA DIPOLE YAGI WIRE VERTICAL BEAM TOWER MAST LOOP FEET
    METERS HIGH LONG SHORT RIG RADIO TRANSCEIVER RECEIVER AMPLIFIER KEY BUG PADDLE KEYER BAND
    BANDS FREQUENCY CONDITIONS PROPAGATION CONTEST LOG CARD DIRECT MORSE CODE SPEED SLOW FAST HAM
    AMATEUR LICENSE CLUB MEMBER PORTABLE MOBILE HOME SHACK BATTERY SOLAR SUMMIT PARK INFO SKIP
    OPERATOR QUIET BUSY WEATHER SUN SUNNY CLOUDY RAIN WARM COLD WIND SNOW HOT STORM TEMPERATURE DEGREES SUMMER
    WINTER SPRING AGE JOB RETIRED WORK WORKING ENGINEER TEACHER FAMILY WIFE HUSBAND SON DAUGHTER
    DOG GARDEN HOBBY LIFE TOWN CITY NEAR VILLAGE COUNTRY NORTH SOUTH EAST WEST GERMANY EUROPE GO
    GOING COME COMING GET GIVE TAKE MAKE SEND SENDING HEAR HEARD LISTEN LISTENING USE USING WORKED
    TRY TRYING KNOW THINK NEED WANT LIKE LOVE SAY TELL CALLING RUNNING BUILT BUILD HOMEMADE STAY
    LEAVE ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN HUNDRED FIRST SECOND LAST NEXT NEW OLD
    LITTLE BIG AN BY DO DID DONT THEM THEIR OTHER MANY MAY INTO ITS THAN WAY WHICH EACH REALLY
    COOL LIVE SINCE AGO AROUND BETTER STRAIGHT HOMEBREW INVERTED MILES ZERO TWENTY TEST OK
""".split(), "")

# Kernwortschatz des Klartexts: die häufigsten Wörter im QSO. Sie kommen
# doppelt so oft (WordPicker, boost), damit sie zuerst als Klangbild sitzen.
PLAIN_CORE = frozenset("""
    AN THE AND ARE IS AT IN ON TO FOR MY ME SO NO NOT BUT ALL OF IT AS BE WAS AM HAVE HAS WILL
    CAN WITH FROM THIS THAT THERE YOU YOUR WE OUR BY DO HERE NOW WHEN WHAT HOW YES UP OUT ABOUT
    VERY MUCH MORE JUST ALSO AGAIN BACK TODAY TONIGHT TIME HELLO THANKS THANK DEAR FRIEND NICE
    GOOD FINE GREAT BEST WISHES REGARDS PLEASE SORRY HOPE MEET SEE GLAD NAME CALL STATION REPORT
    SIGNAL STRONG WEAK COPY NOISE POWER WATTS ANTENNA DIPOLE WIRE RIG RADIO KEY BAND CONDITIONS
    WEATHER SUN RAIN WARM COLD AGE RETIRED WORK HOME TOWN NEAR GO GET SEND HEAR WORKED TRY KNOW
    THINK LIKE ONE TWO THREE FIVE TEN FIRST LAST NEXT NEW OLD TEST OK
""".split())
CORE_FACTOR = 2.0


def shown_meaning(word: str, meaning: str) -> str:
    """Bedeutung zur Anzeige: auf Englisch die englische (i18n_en.MEANINGS),
    sofern es die eingebaute ist; eigene aus woerter.txt bleiben, wie sie
    sind. Die Sprachausgabe (deutsche Stimme) nimmt weiter die deutsche."""
    if i18n.LANG == "en" and meaning and meaning in (WORDS.get(word), PHRASES.get(word)):
        from morsetrainer.i18n_en import MEANINGS
        return MEANINGS.get(word, meaning)
    return meaning


def phrases_for_charset(charset: str, phrases=None) -> list[str]:
    """Wendungen, deren Zeichen (ohne Leerzeichen) alle im Zeichensatz sind."""
    phrases = PHRASES if phrases is None else phrases
    allowed = set(charset) | {" "}
    return sorted(p for p in phrases if set(p) <= allowed)


def parse_user_words(text: str) -> tuple[dict, list[str]]:
    """Liest den Inhalt von woerter.txt: ({Wort: Bedeutung}, übersprungene
    Zeilen)."""
    found, skipped = {}, []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        word, _, note = line.partition("=")
        word = word.strip().upper().translate(_UMLAUTS)
        if word and all(ch in MORSE_CODE for ch in word):
            found[word] = note.strip()
        else:
            skipped.append(line)
    return found, skipped


def load_words(path: Optional[Path] = None) -> tuple[dict, dict, list[str]]:
    """Eingebaute plus eigene Wörter: ({Wort: Bedeutung} gesamt, nur die
    eigenen, übersprungene Zeilen). Fehlt die Datei, gibt es nur die
    eingebauten."""
    try:
        raw = (path or USER_WORDS_FILE).read_bytes()
    except OSError:
        return dict(WORDS), {}, []
    try:
        text = raw.decode("utf-8-sig")  # UTF-8, ein BOM am Anfang gehört nicht zur ersten Zeile
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1252")  # ältere Windows-Editoren speichern „ANSI“
        except UnicodeDecodeError:
            text = raw.decode("latin-1")  # gelingt immer (ISO-8859-1/-15 mit Bytes, die cp1252 nicht kennt)
    user, skipped = parse_user_words(text)
    combined = dict(WORDS)
    for word, note in user.items():
        if note or word not in combined:
            combined[word] = note
    return combined, user, skipped


def ensure_user_file(path: Optional[Path] = None) -> Path:
    """Legt woerter.txt mit Anleitung an, falls es sie noch nicht gibt."""
    path = path or USER_WORDS_FILE
    if not path.exists():
        path.write_text(tr(USER_WORDS_TEMPLATE), encoding="utf-8")
    return path


# Unter so vielen passenden Wörtern lernt man sie auswendig, statt zu hören.
# Einzelzeichen (R, K, Betriebszeichen) zählen nicht mit: das wäre Zeichen-,
# kein Wortdrill.
MIN_WORDS = 10
# Klartext ist vorhersagbarer als Abkürzungen: Bei wenigen Wörtern stünde
# nach zwei Zeichen die Antwort fest. Mit dieser Grenze kommt er ab Lektion 10.
PLAIN_MIN_WORDS = 30


def enough_words(found, minimum: int = MIN_WORDS) -> bool:
    """Genug echte Wörter (mehr als ein Zeichen) zum Üben, mindestens `minimum`?"""
    return sum(1 for w in found if len(w) > 1) >= minimum


def first_lesson_with_words(words=None, minimum: int = MIN_WORDS):
    """Erste Koch-Lektion mit mindestens `minimum` Wörtern, oder None."""
    words = WORDS if words is None else words
    from morsetrainer.core import koch
    for lesson in range(1, koch.MAX_LESSON + 1):
        if sum(1 for w in words_for_charset(koch.lesson_charset(lesson), words) if len(w) > 1) >= minimum:
            return lesson
    return None


def words_for_charset(charset: str, words=None) -> list[str]:
    """Alle Wörter aus `words`, die nur aus Zeichen von `charset` bestehen."""
    words = WORDS if words is None else words
    allowed = set(charset)
    return sorted(w for w in words if set(w) <= allowed)


class WordPicker:
    """Wählt Wörter zufällig oder, gewichtet, bevorzugt solche mit
    schwachen Zeichen (Gewichte vom CharPicker). Dasselbe Wort kommt nicht
    zweimal direkt hintereinander; Wörter unter den letzten RECENT_BLOCK
    kommen nur mit Faktor RECENT_FACTOR. Eine harte Sperre über mehrere
    Wörter würde bei kleinen Pools die Bevorzugung neuer oder schwacher
    Zeichen aushebeln.

    `favor`: Zeichen (z. B. das neueste der Koch-Lektion); Wörter damit
    kommen mit Anteil FAVOR_SHARE, aber höchstens FAVOR_PER_WORD je
    solchem Wort – bei nur zwei passenden Wörtern käme sonst jedes etwa
    jedes vierte Mal und würde am Anfang erkannt statt gehört.

    `boost`: Wörter, die CORE_FACTOR-mal so oft kommen (Kernwortschatz des
    Klartexts, PLAIN_CORE)."""

    CANDIDATES = 12
    FAVOR_SHARE = 0.4
    FAVOR_PER_WORD = 0.1
    RECENT_BLOCK = 3
    RECENT_FACTOR = 0.3
    # Kein Wort über diesen Anteil aller Ziehungen (ab MIN_PICKS): ein
    # schwaches Zeichen soll in wechselnden Wörtern kommen, nicht immer im
    # selben – sonst wird das Wort erkannt statt das Zeichen gehört.
    MAX_WORD_SHARE = 0.2
    MIN_PICKS = 10
    # Gewichtet halb nach dem schwächsten Zeichen, halb nach dem Mittel,
    # und höchstens so viel stärker als das schwächste Wort: sonst wechselten
    # sich bei kleinen Pools zwei Wörter mit dem Problemzeichen ab.
    MAX_SCORE_RATIO = 4.0

    def __init__(self, words, char_picker=None, favor="", boost=frozenset()):
        self.words = list(words)
        self.boost = boost
        self.char_picker = char_picker
        self.favored = [w for w in self.words if favor and any(ch in w for ch in favor)]
        self.recent = []  # zuletzt gewählte Wörter, neuestes zuletzt
        self.counts = {}  # wie oft jedes Wort kam
        self.picks = 0

    def _overused(self, word) -> bool:
        return self.picks >= self.MIN_PICKS and self.counts.get(word, 0) > self.MAX_WORD_SHARE * self.picks

    def pick(self) -> str:
        """Nächstes Wort: nie zweimal dasselbe hintereinander, bevorzugt Wörter mit
        schwachen Zeichen bzw. dem neuen Zeichen, kürzlich oder zu oft gekommene
        seltener."""
        last = self.recent[-1:]
        pool = [w for w in self.words if w not in last] or self.words
        favored = [w for w in self.favored if w not in last]
        share = min(self.FAVOR_SHARE, self.FAVOR_PER_WORD * len(self.favored))
        # Mit nur einem übrigen bevorzugten Wort stünde es fest (X1 … X2 … X1).
        if len(favored) >= 2 and random.random() < share:
            pool = favored
        if self.char_picker is None or not self.char_picker.weighted:
            candidates = pool
            scores = [1.0] * len(pool)
        else:
            weight: dict[str, float] = dict(zip(self.char_picker.charset, self.char_picker.weights()))
            candidates = random.sample(pool, min(self.CANDIDATES, len(pool)))
            # Leerzeichen (Wendungen) haben kein Gewicht.
            scores = [0.5 * max(weight[ch] for ch in w if ch in weight)
                      + 0.5 * float(statistics.mean(weight[ch] for ch in w if ch in weight))
                      for w in candidates]
            cap = min(scores) * self.MAX_SCORE_RATIO
            scores = [min(score, cap) for score in scores]
        scores = [s * (self.RECENT_FACTOR if w in self.recent or self._overused(w) else 1.0)
                  * (CORE_FACTOR if w in self.boost else 1.0)
                  for w, s in zip(candidates, scores)]
        word = random.choices(candidates, weights=scores)[0]
        self.recent = (self.recent + [word])[-self.RECENT_BLOCK:]
        self.counts[word] = self.counts.get(word, 0) + 1
        self.picks += 1
        return word
