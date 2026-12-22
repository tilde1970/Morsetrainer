"""Tonausgabe mit Fehlerbehandlung. Ohne Audiogerät, bei abgezogenem
Headset oder einem exklusiv belegten Gerät wirft sounddevice einen Fehler;
der soll den laufenden Modus sauber beenden und angezeigt werden, statt
unsichtbar in der Konsole zu landen und die Reiter gesperrt zu lassen.

- play(): für Töne, ohne die ein Durchgang nicht weitergeht; wirft
  AudioError mit einer lesbaren Meldung.
- play_quietly() und stop(): Nebensächliches (Quittungston, Schlusszeichen
  nach dem Stop); Fehler werden ignoriert.
- output_stream(): für die Modi mit eigenem Audio-Thread. Deren Fehler
  fängt der Thread mit ERRORS ab und übergibt describe(exc) an die
  Oberfläche; jeden anderen Fehler meldet er mit unexpected(exc) und gibt
  ihn weiter ans Fehlerprotokoll, damit die Übung nicht auf „läuft“
  stehen bleibt.
- keep_awake() / release(): ein stiller Ausgabestrom, solange das Programm
  läuft. PipeWire und PulseAudio legen ein Ausgabegerät nach wenigen
  Sekunden Stille schlafen; das Aufwecken dauert (bei Bluetooth-Kopfhörern
  spürbar), und der Anfang des nächsten Tons fehlt dann – meist das erste
  Zeichen nach Start, Blockwechsel oder Pause.

Öffnen und Schließen von Strömen ist in PortAudio auf keiner Plattform
threadsicher; play() und stop() öffnen bzw. schließen intern auch einen.
Alles davon läuft deshalb unter einer gemeinsamen Sperre (_lock), damit
etwa der Pausen-Thread seinen Strom nicht genau dann schließt, wenn die
Oberfläche das Schlusszeichen startet. Schreiben läuft ohne Sperre."""
import contextlib
import os
import re
import sys
import threading
import time
from collections.abc import Callable
from typing import Any, Optional

import sounddevice as sd

from morsetrainer.core import errorlog, pulse
from morsetrainer.core.morse import AUDIO_LATENCY, SAMPLE_RATE
from morsetrainer.i18n import N_, tr

ERRORS = (getattr(sd, "PortAudioError", OSError), OSError, ValueError)

# Ausgabeweg: unter Linux zuerst PulseAudio direkt (pipewire-pulse bedient es
# mit), sonst PortAudio über ALSA. MORSETRAINER_AUDIO=portaudio schaltet
# PulseAudio ab, =pulse erzwingt es nicht, nur den Versuch.
_pulse_failed: bool = False
_player: Optional[pulse.Player] = None


def _use_pulse() -> bool:
    return (not _pulse_failed and sys.platform.startswith("linux")
            and os.environ.get("MORSETRAINER_AUDIO", "auto").lower() != "portaudio" and pulse.available())


def active_path() -> str:
    """„PulseAudio“ oder „PortAudio“: der Weg, den die Tonausgabe gerade
    nimmt. Öffnet nichts (anders als backend_description), taugt also für
    Fehlerprotokoll und andere Stellen, die nicht warten dürfen."""
    return "PulseAudio" if _use_pulse() else "PortAudio"


def backend_description() -> str:
    """Kurztext, welchen Ausgabeweg der Trainer nimmt und warum (Selbsttest,
    Fehlerberichte). Öffnet zur Probe kurz einen Strom, spielt aber nichts."""
    if not sys.platform.startswith("linux"):
        return "PortAudio"
    if os.environ.get("MORSETRAINER_AUDIO", "auto").lower() == "portaudio":
        return "PortAudio (MORSETRAINER_AUDIO=portaudio)"
    if not pulse.available():
        return "PortAudio (libpulse-simple nicht gefunden)"
    if _pulse_failed:
        return "PortAudio (PulseAudio ließ sich nicht öffnen)"
    try:
        pulse.PulseStream(SAMPLE_RATE, AUDIO_LATENCY, "Morsetrainer Selbsttest").close()
    except OSError as exc:
        return f"PortAudio (kein PulseAudio-Server: {exc})"
    return "PulseAudio direkt"


def _pulse_player():
    """Der Einzelton-Spieler (wird bei Bedarf geöffnet); None, wenn PulseAudio
    nicht geht – dann gilt ab jetzt PortAudio."""
    global _player, _pulse_failed
    with _lock:
        if _player is not None and not _player.alive:
            if _player.stalled:
                hang = pulse.PulseError("PulseAudio: Wiedergabe hängt, Strom neu geöffnet")
                errorlog.record(type(hang), hang, None, quiet=True)
            _player.close()
            _player = None
        if _player is None:
            try:
                _player = pulse.Player(SAMPLE_RATE, AUDIO_LATENCY)
            except OSError:
                _pulse_failed = True
                return None
        return _player
_lock = threading.RLock()
# Wann der zuletzt mit play() gestartete Ton zu Ende ist (time.time()).
_tone_until = 0.0


class AudioError(Exception):
    """Tonausgabe gescheitert; die Meldung ist schon für die Anzeige formuliert."""


# Häufige PortAudio-Fehler mit dem, was man dagegen tun kann.
_HINTS = {
    -9985: N_("Das Audiogerät ist belegt. Gibt ein anderes Programm (etwa SDR- oder Audio-Software im "
              "Exklusivmodus) es frei, geht es weiter."),
    -9996: N_("Kein Audiogerät gefunden. Kopfhörer oder Lautsprecher anschließen, im System als "
              "Standardausgabe wählen und noch einmal starten."),
    -9997: N_("Das Audiogerät kann die Abtastrate von 48 kHz nicht. Im System ein anderes Gerät als "
              "Standardausgabe wählen."),
    -9986: N_("Das Audiogerät ist nicht mehr verfügbar (abgezogen?). Wieder anschließen oder im System ein "
              "anderes wählen und noch einmal starten."),
}


def _error_code(exc: Exception) -> Optional[int]:
    """PortAudio-Fehlercode aus `exc` (zweites Argument oder „[PaErrorCode -9985]“), sonst None."""
    if len(exc.args) > 1 and isinstance(exc.args[1], int):
        return exc.args[1]
    found = re.search(r"PaErrorCode (-?\d+)", str(exc))
    return int(found.group(1)) if found else None


NO_SOUND_HELP = N_("Mehr dazu in der Hilfe (F1) unter „Kein Ton?“.")


def describe(exc: Exception) -> str:
    """Lesbare Meldung für einen Fehler der Tonausgabe (`exc` aus ERRORS):
    bei bekannten Fehlern mit dem nächsten Schritt, der rohe Text dahinter
    für Fehlerberichte."""
    code = _error_code(exc)
    hint = _HINTS.get(code) if code is not None else None
    # PortAudio hängt den Code manchmal selbst zweimal an.
    error = re.sub(r"(\[PaErrorCode -?\d+])(?:\s*\1)+", r"\1", str(exc))
    if hint:
        message = tr("Keine Tonausgabe möglich. {hint} ({error})").format(hint=tr(hint), error=error)
    else:
        message = tr("Keine Tonausgabe möglich: {error}").format(error=error)
    return f"{message} {tr(NO_SOUND_HELP)}"


def unexpected(exc: Exception) -> str:
    """Lesbare Meldung für einen unerwarteten Fehler im Audio-Thread."""
    return tr("Durchgang abgebrochen, unerwarteter Fehler: {error}").format(error=str(exc) or type(exc).__name__)


# Gerät abgezogen bzw. keins gefunden: PortAudio kennt nur die Geräte vom
# Programmstart (unter macOS folgt es einem Wechsel sonst gar nicht).
_REINIT_CODES = (-9986, -9996)


def _reinit() -> bool:
    """PortAudio neu starten, damit es die aktuellen Geräte und das neue
    Standardgerät kennt. Schließt alle offenen Ströme (auch den stillen von
    keep_awake, der danach neu geöffnet wird). False, wenn das nicht geht."""
    global _keepalive
    terminate: Optional[Callable[[], Any]] = getattr(sd, "_terminate", None)
    initialize: Optional[Callable[[], Any]] = getattr(sd, "_initialize", None)
    if terminate is None or initialize is None:
        return False
    with _lock:
        had_keepalive, _keepalive = _keepalive is not None, None
        try:
            terminate()
            initialize()
        except ERRORS:
            return False
    if had_keepalive:
        keep_awake()
    return True


def play(samples) -> None:
    """Spielt `samples` ab, ohne zu warten. Wirft AudioError, wenn es keine
    Tonausgabe gibt; ist das Gerät verschwunden, wird einmal mit neu
    eingelesenen Geräten wiederholt."""
    global _tone_until
    if _use_pulse():
        player = _pulse_player()
        if player is not None:
            try:
                player.play(samples)
            except OSError as exc:
                raise AudioError(describe(exc)) from exc
            _tone_until = time.time() + len(samples) / SAMPLE_RATE + AUDIO_LATENCY
            return
    if _keepalive is not None:
        keep_awake()  # nur wirksam, wenn der stille Strom inzwischen gestorben ist
    try:
        with _lock:
            sd.play(samples, SAMPLE_RATE, latency=AUDIO_LATENCY)
            _tone_until = time.time() + len(samples) / SAMPLE_RATE + AUDIO_LATENCY
        return
    except ERRORS as exc:
        if _error_code(exc) not in _REINIT_CODES or not _reinit():
            raise AudioError(describe(exc)) from exc
    try:
        with _lock:
            sd.play(samples, SAMPLE_RATE, latency=AUDIO_LATENCY)
            _tone_until = time.time() + len(samples) / SAMPLE_RATE + AUDIO_LATENCY
    except ERRORS as exc:
        raise AudioError(describe(exc)) from exc


def tone_remaining() -> float:
    """Sekunden, bis der mit play() gestartete Ton zu Ende ist (0, wenn keiner
    läuft). Die Ansage wartet darauf, statt ihn mit sd.play abzuschneiden."""
    return max(_tone_until - time.time(), 0.0)


def play_quietly(samples) -> None:
    """Wie play(), aber Fehler werden still übergangen (für Nebensächliches
    wie den Quittungston)."""
    if _use_pulse():
        try:
            player = _pulse_player()
            if player is not None:
                player.play(samples)
                return
        except OSError:
            return
    try:
        with _lock:
            sd.play(samples, SAMPLE_RATE, latency=AUDIO_LATENCY)
    except ERRORS:
        pass


def stop() -> None:
    """Bricht eine laufende Wiedergabe von play()/play_quietly() ab."""
    global _tone_until
    _tone_until = 0.0
    if _player is not None:
        _player.cancel()
    try:
        with _lock:
            sd.stop()
    except ERRORS:
        pass


def _open_stream():
    """Ausgabestrom öffnen und starten, unter der Sperre."""
    global _pulse_failed
    if _use_pulse():
        try:
            return pulse.PulseStream(SAMPLE_RATE, AUDIO_LATENCY)
        except OSError:
            _pulse_failed = True  # PulseAudio geht nicht: ab jetzt PortAudio
    with _lock:
        stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", latency=AUDIO_LATENCY)
        try:
            stream.start()
        except BaseException:
            stream.close()
            raise
    return stream


@contextlib.contextmanager
def output_stream():
    """Neuer Ausgabestrom (mono, float32) für Modi mit eigenem Audio-Thread,
    als Kontextmanager: geöffnet und geschlossen unter der Sperre, am Ende
    erst ausgespielt; ist das Gerät verschwunden, einmal mit neu
    eingelesenen Geräten versucht."""
    try:
        stream = _open_stream()
    except ERRORS as exc:
        if _error_code(exc) not in _REINIT_CODES or not _reinit():
            raise
        stream = _open_stream()  # mit neu eingelesenen Geräten
    try:
        yield stream
    finally:
        try:
            stream.stop()  # wartet, bis der Puffer ausgespielt ist; ohne Sperre
        finally:
            with _lock:
                stream.close()


_keepalive: Optional[Any] = None  # stiller sounddevice-Strom von keep_awake()


def _silence(outdata, _frames, _time_info, _status) -> None:
    outdata.fill(0)


def keep_awake() -> None:
    """Stillen Strom öffnen (einmal); ohne Audiogerät ohne Wirkung. Ein
    gestorbener Strom (Gerät weg, Ruhezustand) wird neu geöffnet. Mit
    PulseAudio hält der Einzelton-Spieler das Gerät wach."""
    global _keepalive
    if _use_pulse():
        _pulse_player()
        if _use_pulse():
            return
    if _keepalive is not None:
        if getattr(_keepalive, "active", True):
            return
        try:
            with _lock:
                _keepalive.close()
        except ERRORS:
            pass
        _keepalive = None
    try:
        with _lock:
            stream = sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", latency="high",
                                     callback=_silence)
            try:
                stream.start()
            except BaseException:  # Gerät belegt oder weg: den angelegten Strom nicht offen lassen
                try:
                    stream.close()
                except ERRORS:
                    pass
                raise
    except (*ERRORS, TypeError, AttributeError):
        return
    _keepalive = stream


def release() -> None:
    """Schließt den stillen Strom von keep_awake() (beim Programmende)."""
    global _keepalive, _player
    with _lock:
        player, _player = _player, None
    if player is not None:
        player.close()
    if _keepalive is None:
        return
    try:
        with _lock:
            _keepalive.close()
    except ERRORS:
        pass
    _keepalive = None
