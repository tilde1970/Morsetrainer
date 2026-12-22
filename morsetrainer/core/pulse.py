"""Tonausgabe direkt über PulseAudio (libpulse-simple), ohne PortAudio und
die ALSA-Schicht dazwischen. Unter Linux bedient pipewire-pulse dieselbe
Schnittstelle. Nur ctypes, keine zusätzliche Abhängigkeit; fehlt die
Bibliothek, ist available() False und audio.py bleibt bei sounddevice.

- PulseStream: wie ein sounddevice-OutputStream (write, latency, stop, close),
  schreibt blockierend.
- Player: ein dauerhaft offener Strom mit eigenem Thread für Einzeltöne
  (play() kehrt sofort zurück). Im Leerlauf schreibt er Stille; das hält das
  Ausgabegerät wach, sonst fehlt der Anfang des nächsten Tons."""
import ctypes
import ctypes.util
import queue
import shutil
import subprocess
import threading
import time
from typing import Any, Optional

import numpy as np

from morsetrainer.core import storage

_FLOAT32LE = 5
_PLAYBACK = 1
_UNSET = 0xFFFFFFFF
_IDLE_CHUNK_SECONDS = 0.02
_SINK_POLL_SECONDS = 2.0
# So lange ohne fertigen Schreibaufruf gilt der Spieler als hängen geblieben.
_STALL_SECONDS = 3.0

_lib: Optional[Any] = None  # ctypes-Bibliothek libpulse-simple
_loaded: bool = False


class _SampleSpec(ctypes.Structure):
    _fields_ = [("format", ctypes.c_int), ("rate", ctypes.c_uint32), ("channels", ctypes.c_uint8)]


class _BufferAttr(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in ("maxlength", "tlength", "prebuf", "minreq", "fragsize")]


class PulseError(OSError):
    """Fehler von libpulse-simple; erscheint in audio.ERRORS."""


def _load():
    global _lib, _loaded
    if _loaded:
        return _lib
    _loaded = True
    path = ctypes.util.find_library("pulse-simple")
    try:
        lib: Any = ctypes.CDLL(path or "libpulse-simple.so.0")
        pulse: Any = ctypes.CDLL(ctypes.util.find_library("pulse") or "libpulse.so.0")
    except OSError:
        return None
    vp, ip, c_int = ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.c_int
    lib.pa_simple_new.restype = vp
    lib.pa_simple_new.argtypes = [ctypes.c_char_p, ctypes.c_char_p, c_int, ctypes.c_char_p, ctypes.c_char_p,
                                  ctypes.POINTER(_SampleSpec), vp, ctypes.POINTER(_BufferAttr), ip]
    lib.pa_simple_write.argtypes = [vp, ctypes.c_char_p, ctypes.c_size_t, ip]
    lib.pa_simple_drain.argtypes = [vp, ip]
    lib.pa_simple_flush.argtypes = [vp, ip]
    lib.pa_simple_free.argtypes = [vp]
    lib.pa_simple_free.restype = None
    pulse.pa_strerror.restype = ctypes.c_char_p
    pulse.pa_strerror.argtypes = [c_int]
    lib.strerror = pulse.pa_strerror
    _lib = lib
    return lib


def available() -> bool:
    return _load() is not None


def _library() -> Any:
    """Die geladene libpulse-simple; PulseError, wenn es sie nicht gibt."""
    lib = _load()
    if lib is None:
        raise PulseError("PulseAudio: libpulse-simple nicht geladen")
    return lib


def _fail(what: str, code: int) -> PulseError:
    text = _library().strerror(code)
    return PulseError(f"PulseAudio: {what}: {text.decode(errors='replace') if text else code}")


class PulseStream:
    """Mono-float32-Ausgabestrom. `latency` ist die eingestellte Pufferzeit."""

    def __init__(self, samplerate: int, latency: float, name: str = "Morsetrainer"):
        lib = _load()
        if lib is None:
            raise PulseError("PulseAudio: libpulse-simple nicht gefunden")
        self.latency = latency
        self._lock = threading.Lock()
        spec = _SampleSpec(_FLOAT32LE, samplerate, 1)
        attr = _BufferAttr(_UNSET, int(latency * samplerate) * 4, _UNSET, _UNSET, _UNSET)
        error = ctypes.c_int(0)
        self._handle = lib.pa_simple_new(None, name.encode(), _PLAYBACK, None, b"Morse", ctypes.byref(spec), None,
                                         ctypes.byref(attr), ctypes.byref(error))
        if not self._handle:
            raise _fail("Verbindung", error.value)

    @property
    def active(self) -> bool:
        return self._handle is not None

    def start(self) -> None:
        """Der Strom läuft ab dem Öffnen; nur für die Schnittstelle."""

    def write(self, samples) -> bool:
        """Schreibt `samples` und wartet, bis sie im Puffer Platz haben.
        Rückgabe wie bei sounddevice (Underflow): hier immer False."""
        data = np.ascontiguousarray(samples, dtype=np.float32).tobytes()
        error = ctypes.c_int(0)
        with self._lock:
            if self._handle is None:
                raise PulseError("PulseAudio: Strom geschlossen")
            if _library().pa_simple_write(self._handle, data, len(data), ctypes.byref(error)) < 0:
                raise _fail("Schreiben", error.value)
        return False

    def flush(self) -> None:
        """Verwirft, was noch im Puffer liegt (Abbruch)."""
        error = ctypes.c_int(0)
        with self._lock:
            if self._handle is not None:
                _library().pa_simple_flush(self._handle, ctypes.byref(error))

    def stop(self) -> None:
        """Wartet, bis der Puffer ausgespielt ist."""
        error = ctypes.c_int(0)
        with self._lock:
            if self._handle is not None:
                _library().pa_simple_drain(self._handle, ctypes.byref(error))

    def close(self) -> None:
        with self._lock:
            handle, self._handle = self._handle, None
            if handle:
                _library().pa_simple_free(handle)


def default_sink():
    """Name der Standardausgabe (pactl), None wenn nicht ermittelbar. Ein offener
    Strom folgt einem später angeschlossenen Gerät (Bluetooth-Kopfhörer) nicht
    immer von selbst; der Player öffnet ihn deshalb bei Wechsel neu."""
    pactl = shutil.which("pactl")
    if pactl is None:
        return None
    try:
        # Mit der Umgebung des Systems: Im AppImage zeigt LD_LIBRARY_PATH sonst auf die mitgelieferten
        # Bibliotheken, mit denen pactl nicht immer startet (dann folgte der Ton keinem neuen Gerät).
        out = subprocess.run([pactl, "get-default-sink"], capture_output=True, text=True, timeout=2,
                             env=storage.system_env())
    except (OSError, subprocess.SubprocessError):
        return None
    return (out.stdout.strip() or None) if out.returncode == 0 else None


class Player:
    """Dauerhaft offener Strom für Einzeltöne: play() stellt den Ton in die
    Warteschlange und kehrt sofort zurück, cancel() bricht ab."""

    def __init__(self, samplerate: int, latency: float):
        self.samplerate = samplerate
        self.stream = PulseStream(samplerate, latency, "Morsetrainer")
        self._queue = queue.Queue()
        self._generation = 0
        self._closed = False
        self.error = None
        self._sink = default_sink()
        self._reopen = False
        self._progress = time.monotonic()
        self._abandoned = False
        self._thread = threading.Thread(target=self._run, name="pulse-player", daemon=True)
        self._thread.start()
        if self._sink is not None:
            threading.Thread(target=self._watch_sink, name="pulse-sink-watch", daemon=True).start()

    def _watch_sink(self) -> None:
        """Merkt einen Wechsel der Standardausgabe; der Spieler-Thread öffnet dann neu."""
        while not self._closed:
            time.sleep(_SINK_POLL_SECONDS)
            sink = default_sink()
            if sink is not None and sink != self._sink:
                self._sink = sink
                self._reopen = True

    @property
    def stalled(self) -> bool:
        """Ein Aufruf an PulseAudio kehrt nicht zurück (etwa nach einem
        Gerätewechsel): Es kommt kein Ton mehr, ohne dass ein Fehler auftritt."""
        return self._thread.is_alive() and time.monotonic() - self._progress > _STALL_SECONDS

    @property
    def alive(self) -> bool:
        return not self._closed and self.error is None and self._thread.is_alive() and not self.stalled

    def play(self, samples) -> None:
        if not self.alive:
            raise self.error or PulseError("PulseAudio: Wiedergabe beendet")
        # Nie hier verwerfen (flush): Es wartet auf den gerade blockierenden
        # Schreibaufruf des Spieler-Threads und hielt so die Oberfläche bis zu
        # Sekunden an (lange Pausen zwischen den Zeichen). Der Thread verwirft
        # den Puffer selbst, sobald er den neuen Auftrag sieht.
        self._generation += 1
        self._queue.put((self._generation, np.ascontiguousarray(samples, dtype=np.float32)))

    def cancel(self) -> None:
        self._generation += 1
        self._queue.put((self._generation, np.zeros(0, dtype=np.float32)))

    def close(self) -> None:
        # Einen hängenden Strom nicht anfassen: close() wartete auf dieselbe
        # Sperre wie der Schreibaufruf. Der Thread schließt ihn, falls er zurückkehrt.
        self._abandoned = self.stalled
        self._closed = True
        self._generation += 1
        self._queue.put(None)
        if not self._abandoned:
            self._thread.join(timeout=1.0)
            self.stream.close()

    def _write(self, samples) -> None:
        self.stream.write(samples)
        self._progress = time.monotonic()

    def _run(self) -> None:
        chunk = int(self.samplerate * _IDLE_CHUNK_SECONDS)
        silence = np.zeros(chunk, dtype=np.float32)
        try:
            while not self._closed:
                try:
                    job = self._queue.get_nowait()
                except queue.Empty:
                    if self._reopen:
                        self._reopen = False
                        self._switch_stream()
                    self._write(silence)  # blockiert im Takt des Geräts
                    continue
                if job is None:
                    return
                generation, samples = job
                if generation != self._generation:
                    continue  # überholt: ein neuerer Auftrag oder Abbruch folgt
                self.stream.flush()  # Stille und Rest des alten Tons verwerfen
                for start in range(0, len(samples), chunk):
                    if generation != self._generation:
                        break
                    self._write(samples[start:start + chunk])
        except OSError as exc:
            self.error = exc
        finally:
            if self._abandoned:
                self.stream.close()

    def _switch_stream(self) -> None:
        """Strom auf der neuen Standardausgabe öffnen; geht das nicht, bleibt der alte."""
        try:
            new = PulseStream(self.samplerate, self.stream.latency, "Morsetrainer")
        except OSError:
            return
        old, self.stream = self.stream, new
        old.close()
