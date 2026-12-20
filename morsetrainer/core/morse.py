"""Morse code table and audio generation."""
import random

import numpy as np

from morsetrainer.i18n import tr

MORSE_CODE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".",
    "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---",
    "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---",
    "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-",
    "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--",
    "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "/": "-..-.",
    "=": "-...-", "+": ".-.-.",
    # Zusammengezogene Betriebszeichen ohne eigenes Satzzeichen; im Text
    # steht dafür ein Platzhalter (siehe PROSIGNS).
    "*": "...-.-", "(": "-.--.", "#": "-...-.-",
}

# Platzhalter -> Name der Betriebszeichen, die in Texten nur als Platzhalter
# vorkommen (angezeigt als <SK> usw.). AR (+) und BT (=) sind eigene Zeichen
# und werden wie gewohnt geschrieben. KN entspricht der öffnenden Klammer.
PROSIGNS = {"*": "SK", "(": "KN", "#": "BK"}
SK, KN, BK = "*", "(", "#"


# Betriebszeichen, die als einzelnes Zeichen geübt werden (Koch-Lektionen
# 41–44): Zeichen bzw. Platzhalter -> Name. Die Taste ist das Zeichen selbst.
PROSIGN_KEYS = {"+": "AR", "(": "KN", "*": "SK", "#": "BK"}


def display_text(text: str) -> str:
    """Text mit Betriebszeichen-Platzhaltern lesbar machen (* -> <SK>)."""
    return "".join(f"<{PROSIGNS[ch]}>" if ch in PROSIGNS else ch for ch in text)


def key_hint(ch: str) -> str:
    """Anzeige eines zu lernenden Zeichens samt Taste bei Betriebszeichen,
    z. B. "<SK> · Taste *"; sonst das Zeichen selbst."""
    if ch in PROSIGN_KEYS:
        return tr("<{prosign}> · Taste {key}").format(prosign=PROSIGN_KEYS[ch], key=ch)
    return ch

# 48 kHz ist die native Rate von PipeWire/PulseAudio und den meisten
# Soundkarten; bei 44,1 kHz würde der Soundserver umrechnen.
SAMPLE_RATE = 48000

# Betriebstechnik am Anfang und Ende eines Übungsdurchgangs:
# "VVV =" (Achtung, Trennung) und "+" (AR, Ende der Nachricht).
START_TEXT = "VVV ="
END_TEXT = "+"

# Deutlich unter Vollaussteuerung, damit Resampling oder Mixer im
# Soundserver nicht übersteuern (Übersteuern klingt nach Knistern).
AMPLITUDE = 0.5

# Ausgabelatenz für alle Streams. Mit sounddevice' "high" (~35 ms) zwingt
# das Programm PipeWire auf einen Takt von nur 256 Samples; dann reicht kurze
# Systemlast für Aussetzer (leichte Spratzer mitten im Ton). 100 ms geben
# PipeWire 1024er-Blöcke und sind fürs Morsen unkritisch – die Verzögerung
# wird bei der Reaktionszeit herausgerechnet.
AUDIO_LATENCY = 0.1

# Feste Flankenlänge für Ein-/Ausblenden, unabhängig von der Tonlänge.
# 5 ms mit Raised-Cosine-Form ist üblicher CW-Standard: kurz genug für
# hohe Geschwindigkeiten, lang genug gegen Tastklicks.
RAMP_SECONDS = 0.005


def shaped_tone(freq: float, duration: float, amplitude: float = AMPLITUDE, harmonics=(1,), chirp=None) -> np.ndarray:
    """Sinuston mit weichen Raised-Cosine-Flanken, als float32.

    `chirp=(delta_hz, tau_s)` simuliert einen schlecht stabilisierten Sender:
    beim Tasten liegt die Frequenz um delta_hz daneben und läuft mit der
    Zeitkonstante tau_s auf `freq` zurück."""
    n = int(round(SAMPLE_RATE * duration))
    t = np.arange(n) / SAMPLE_RATE
    phase = 2 * np.pi * freq * t
    if chirp is not None:
        delta, tau = chirp
        # Integral der Momentanfrequenz freq + delta * exp(-t / tau).
        phase = phase + 2 * np.pi * delta * tau * (1 - np.exp(-t / tau))
    wave = np.zeros(n)
    for h in harmonics:
        wave += np.sin(h * phase)
    wave /= len(harmonics)
    ramp_len = min(int(SAMPLE_RATE * RAMP_SECONDS), n // 2)
    if ramp_len > 0:
        ramp = 0.5 * (1 - np.cos(np.pi * np.arange(ramp_len) / ramp_len))
        wave[:ramp_len] *= ramp
        wave[n - ramp_len:] *= ramp[::-1]
    return (wave * amplitude).astype(np.float32)


def silence(duration: float) -> np.ndarray:
    """Stille von `duration` Sekunden."""
    return np.zeros(int(round(SAMPLE_RATE * duration)), dtype=np.float32)


# Variation gegen Gewöhnung an genau einen Klang: Tonhöhe um bis zu
# ±VARY_FREQ_HZ, Tempo um bis zu ±VARY_WPM_SHARE.
VARY_FREQ_HZ = 100
VARY_WPM_SHARE = 0.1


def vary_voice(wpm: int, freq: int, rng=random) -> tuple[int, int]:
    """Zufällig leicht verstimmte Tonhöhe und leicht geändertes Tempo."""
    new_freq = min(max(freq + rng.randint(-VARY_FREQ_HZ, VARY_FREQ_HZ), 300), 1000)
    new_wpm = max(round(wpm * rng.uniform(1 - VARY_WPM_SHARE, 1 + VARY_WPM_SHARE)), 5)
    return new_wpm, new_freq


def char_gap_seconds(wpm: int, farnsworth_wpm=None) -> float:
    """Pause nach einem Zeichen. Normal 3 Dits; mit Farnsworth (effektive
    Geschwindigkeit `farnsworth_wpm` < `wpm`) wird sie nach der ARRL-Formel
    gestreckt: Die Zeichen selbst bleiben bei `wpm`, die 19 Pausen-Einheiten
    im Wort "PARIS " (4 Zeichenpausen à 3 + 1 Wortpause à 7) werden so
    verlängert, dass sich insgesamt `farnsworth_wpm` ergibt."""
    if farnsworth_wpm and farnsworth_wpm < wpm:
        total_delay = (60 * wpm - 37.2 * farnsworth_wpm) / (farnsworth_wpm * wpm)
        return 3 * total_delay / 19
    return 3 * 1.2 / wpm


def build_samples(char: str, wpm: int, freq: int, farnsworth_wpm=None, chirp=None) -> np.ndarray:
    """Ein einzelnes Zeichen als Mono-Signal (float32).

    Zeitmaß nach der üblichen Morse-Regel: ein Punkt dauert 1,2/WpM Sekunden,
    die Pause zwischen den Elementen 1 Punkt, die Pause nach dem Zeichen 3 Punkte
    (hinten angehängt, damit aufeinanderfolgende Zeichen natürlich klingen) bzw.
    die gestreckte Farnsworth-Pause, wenn `farnsworth_wpm` angegeben ist. `chirp`
    geht an shaped_tone weiter."""
    code = MORSE_CODE.get(char.upper())
    if code is None:
        return np.zeros(0, dtype=np.float32)

    dit = 1.2 / wpm
    dah = dit * 3
    gap = dit  # Pause zwischen den Elementen eines Zeichens
    char_gap = char_gap_seconds(wpm, farnsworth_wpm)  # Pause nach dem Zeichen
    # Die Flanken liegen halb außerhalb des Elements: Ton um RAMP_SECONDS
    # länger, die folgende Pause um so viel kürzer. Dann ist der Ton
    # zwischen den Halbwertspunkten genau einen Punkt bzw. Strich lang
    # (sonst klängen Punkte bei hohem Tempo bis zu einem Viertel zu kurz),
    # und das Zeichen dauert insgesamt gleich lang.
    overlap = min(RAMP_SECONDS, gap / 2)

    tone_dit = shaped_tone(freq, dit + overlap, chirp=chirp)
    tone_dah = shaped_tone(freq, dah + overlap, chirp=chirp)
    silence_gap = silence(gap - overlap)
    silence_char = silence(char_gap - overlap)

    parts = []
    for i, symbol in enumerate(code):
        if i > 0:
            parts.append(silence_gap)
        parts.append(tone_dit if symbol == "." else tone_dah)
    parts.append(silence_char)

    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def word_gap_extra_seconds(wpm: int, farnsworth_wpm=None, factor: float = 1) -> float:
    """Zusätzliche Pause für einen Wortabstand: 7 statt 3 Einheiten, also
    4 Einheiten über die Zeichenpause hinaus (bei Farnsworth gestreckt).
    `factor` verlängert den ganzen Wortabstand, die Zeichenpausen nicht."""
    return char_gap_seconds(wpm, farnsworth_wpm) * (7 * factor / 3 - 1)


def build_text(text: str, wpm: int, freq: int, farnsworth_wpm=None, chirp=None) -> np.ndarray:
    """Wie build_samples, aber für einen ganzen Text; Leerzeichen werden zu
    Wortabständen."""
    parts = [
        silence(word_gap_extra_seconds(wpm, farnsworth_wpm)) if ch == " "
        else build_samples(ch, wpm, freq, farnsworth_wpm, chirp)
        for ch in text
    ]
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def duration_seconds(char: str, wpm: int, farnsworth_wpm=None) -> float:
    """Dauer eines Zeichens samt Pause danach in Sekunden (wie build_samples,
    ohne das Signal zu erzeugen); 0 für unbekannte Zeichen."""
    code = MORSE_CODE.get(char.upper())
    if code is None:
        return 0.0
    dit = 1.2 / wpm
    dah = dit * 3
    gap = dit
    total = char_gap_seconds(wpm, farnsworth_wpm)
    for i, symbol in enumerate(code):
        if i > 0:
            total += gap
        total += dit if symbol == "." else dah
    return total


def code_units(char: str) -> float:
    """Länge eines Zeichens in Punkt-Einheiten (Punkt 1, Strich 3, Pause
    zwischen den Elementen 1, Pause nach dem Zeichen 3), unabhängig vom Tempo.

    Damit wird eine gemessene Antwortzeit in ein „effektives WpM“ umgerechnet:
    effective_wpm = code_units(char) * 1.2 / elapsed_seconds. Das ist die übliche
    PARIS-Formel (Punkt = 1,2 / WpM), nur je Zeichen statt je Normwort."""
    code = MORSE_CODE.get(char.upper())
    if code is None:
        return 0.0
    units = 3.0  # Pause nach dem Zeichen
    for i, symbol in enumerate(code):
        if i > 0:
            units += 1  # Pause zwischen den Elementen
        units += 1 if symbol == "." else 3
    return units

def tone_seconds(char: str, wpm: int) -> float:
    """Hörbare Dauer eines Zeichens ohne die Pause danach: vom ersten bis zum
    Ende des letzten Punkts oder Strichs; 0 für unbekannte Zeichen."""
    if char.upper() not in MORSE_CODE:
        return 0.0
    return duration_seconds(char, wpm) - char_gap_seconds(wpm)


def effective_wpm(char: str, since_start: float, wpm=None) -> float:
    """Effektives Tempo einer Antwort: Länge des Zeichens (code_units) geteilt
    durch die Zeit vom Beginn des Tons bis zur Taste. Mit `wpm` (gesendetes
    Zeichentempo) höchstens so schnell wie gesendet – wer gleich nach dem
    letzten Element tippt, hat das Zeichen in dessen Tempo erkannt."""
    units = code_units(char)
    if wpm:
        since_start = max(since_start, units * 1.2 / wpm)
    return units * 1.2 / max(since_start, 0.001)


# Ab diesem Abstand der Punkt-Strich-Muster klingen zwei Zeichen nicht mehr
# ähnlich genug, um verhört zu werden (B/6: 1, S/H: 1, D/U: 2 gespiegelt).
SIMILAR_MAX_DISTANCE = 2


def code_distance(a: str, b: str):
    """Editierabstand der Punkt-Strich-Muster zweier Zeichen (Einfügen,
    Löschen, Ersetzen je 1); None, wenn eins kein Morsezeichen ist."""
    first, second = MORSE_CODE.get(a.upper()), MORSE_CODE.get(b.upper())
    if first is None or second is None:
        return None
    previous = list(range(len(second) + 1))
    for i, x in enumerate(first, 1):
        row = [i]
        for j, y in enumerate(second, 1):
            row.append(min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = row
    return previous[-1]


def sounds_similar(a: str, b: str) -> bool:
    """Können `a` und `b` verhört werden? Wenn sich die Muster höchstens um
    SIMILAR_MAX_DISTANCE unterscheiden oder gespiegelt sind (A/N, D/U). Andere
    Paare (etwa E und 7) sind eher ein Tippfehler."""
    distance = code_distance(a, b)
    if distance is None:
        return False
    return distance <= SIMILAR_MAX_DISTANCE or MORSE_CODE[a.upper()] == MORSE_CODE[b.upper()][::-1]
