"""Probehören im Fenster Bandbedingungen: ein CQ in eigener Tonhöhe und
eigenem Tempo unter den gerade eingestellten Bedingungen, ohne in einen
Reiter zu wechseln. Läuft ohne Zeitgrenze, bis es beendet wird (Knopf,
Strg+P, Fenster zu, ein Durchgang beginnt). Änderungen im Fenster wirken
sofort. Zählt für nichts (keine Statistik, keine Übungszeit, kein Diplom)."""
import threading

import numpy as np

from morsetrainer.core import audio, band
from morsetrainer.core.morse import SAMPLE_RATE, build_text, silence

BLOCK_SECONDS = 0.05
PAUSE_SECONDS = 1.5  # zwischen zwei CQ-Rufen
FALLBACK_CALL = "DL1ABC"


def cq_text(call: str) -> str:
    """CQ-Ruf mit dem eigenen Rufzeichen (ohne eins mit FALLBACK_CALL)."""
    call = call or FALLBACK_CALL
    return f"CQ CQ DE {call} {call} K"


class BandPreview:
    """`settings`: BandSettings; `params()` liefert (WpM, Tonhöhe,
    Rufzeichen). Läuft in einem eigenen Thread; Tk nur im GUI-Thread."""

    def __init__(self, settings, params):
        self.settings = settings
        self.params = params
        self.running = False
        self.error = None
        self.band = None
        self.freq = 600
        self.thread = None
        self.stop_event = threading.Event()  # je Lauf ein eigenes, damit ein alter Thread den neuen nicht berührt
        settings.subscribe(self._apply)

    def start(self) -> None:
        """Startet das Probehören mit den aktuellen Einstellungen in einem eigenen
        Thread (nichts, wenn es schon läuft)."""
        if self.running:
            return
        if self.thread is not None and self.thread.is_alive():
            self.thread.join(1)  # der alte Strom spielt noch aus; nicht zwei Ströme zugleich
        wpm, self.freq, call = self.params()
        conditions = band.BandConditions(1)
        band.apply_spec(conditions, self.settings.spec())
        conditions.prepare(self.freq)
        self.band = conditions
        self.error = None
        self.running = True
        self.stop_event = stop = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(conditions, wpm, cq_text(call), stop), daemon=True)
        self.thread.start()

    def stop(self) -> None:
        """Beendet das Probehören; der Thread hört nach dem laufenden Block auf."""
        self.running = False
        self.stop_event.set()

    def _apply(self) -> None:
        """Einstellung geändert: gleich zu hören (wie im laufenden Durchgang)."""
        if self.running and self.band is not None:
            band.apply_spec(self.band, self.settings.spec())
            self.band.prepare(self.freq)

    def _run(self, conditions, wpm: int, text: str, stop: threading.Event) -> None:
        try:
            self._play(conditions, wpm, text, stop)
        except audio.ERRORS as exc:
            self.error = audio.describe(exc)
        except Exception as exc:
            self.error = audio.unexpected(exc)
            raise  # ins Fehlerprotokoll (threading.excepthook)
        finally:
            if self.stop_event is stop:  # nicht das Flag eines neueren Laufs zurücksetzen
                self.running = False

    def _play(self, conditions, wpm: int, text: str, stop: threading.Event) -> None:
        """Schreibt CQ-Rufe mit Pausen unter den Bandbedingungen in den
        Ausgabestrom, bis stop() kommt; blockweise, damit Änderungen und Stop
        sofort wirken."""
        n = int(SAMPLE_RATE * BLOCK_SECONDS)
        signal, pos = np.zeros(0, dtype=np.float32), 0
        with audio.output_stream() as stream:
            while not stop.is_set():
                if pos >= len(signal):
                    # Je Ruf neu gebaut: ein geänderter Chirp ist beim nächsten zu hören.
                    signal = np.concatenate([build_text(text, wpm, self.freq, chirp=conditions.chirp_for(0)),
                                             silence(PAUSE_SECONDS)]).astype(np.float32)
                    pos = 0
                block = signal[pos:pos + n]
                pos += len(block)
                stream.write(conditions.mix([(block, 0)], n))
