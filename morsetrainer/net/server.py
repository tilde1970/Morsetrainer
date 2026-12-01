"""Trainerseite: nimmt Teilnehmer an (Name + PIN), verteilt Nachrichten an
alle und reicht Eingänge über eine Queue an die Oberfläche weiter.

Jede Verbindung hat einen eigenen Lese-Thread; die Oberfläche (Tk) holt
die Ereignisse mit poll() ab und ruft nie blockierend ins Netz:
    ("join", name)            angemeldet
    ("leave", name)           Verbindung weg
    ("answer", name, message) Antwort eines Teilnehmers
    ("paper", name, message)  abgetippte Zeile vom Papier
    ("locked", host)          zu oft falsche PIN von host, eine Weile gesperrt

Ein Teilnehmer, dessen Verbindung abgerissen ist, kann sich unter
demselben Namen wieder anmelden. Solange die alte Verbindung steht, ist
der Name für andere Rechner vergeben; vom selben Rechner (gleiche
Adresse) ersetzt die neue Anmeldung die alte sofort. Eine stillschweigend
abgerissene Verbindung (WLAN weg) fällt nach protocol.HEARTBEAT_TIMEOUT_S
ohne Lebenszeichen auf, bei älteren Teilnehmer-Versionen über das
TCP-Keepalive (protocol.enable_keepalive).

Schutz im fremden Netz (der Verkehr selbst ist nicht verschlüsselt):
- Nach PIN_MAX_FAILS falschen PINs ist die Adresse PIN_LOCK_S lang
  gesperrt, jede falsche PIN wird erst nach PIN_FAIL_DELAY_S beantwortet.
  Durchprobieren aller 10.000 PINs dauert so im Schnitt Stunden.
- kick() wirft einen Teilnehmer hinaus; seine Adresse bleibt für die
  Sitzung gesperrt.
- Höchstens MAX_CONNECTIONS Verbindungen, davon je Adresse höchstens
  MAX_PENDING_PER_HOST noch ohne Anmeldung (je Verbindung ein Thread).
- Je Verbindung höchstens MESSAGE_BURST Nachrichten am Stück, danach
  MESSAGE_RATE je Sekunde (Token-Bucket); wer mehr schickt, fliegt. Ein
  ehrlicher Teilnehmer schickt am meisten nach Kontinuierlich (eine
  Antwort je Gruppe, bis 30 Min.) oder vom Papierbogen (bis 200 Zeilen)."""
import json
import queue
import socket
import threading
import time
from typing import Optional

from morsetrainer.net import protocol

# So lange darf die Anmeldung nach dem Verbindungsaufbau dauern.
HELLO_TIMEOUT_S = 5.0
# Warten auf neue Verbindungen und Suchanfragen in solchen Schritten, damit
# stop() die Threads zuverlässig beendet (ein geschlossener Socket weckt
# ein blockiertes accept() nicht auf jedem System).
IDLE_TIMEOUT_S = 0.5
PIN_MAX_FAILS = 5
PIN_LOCK_S = 60.0
PIN_FAIL_DELAY_S = 0.5
MAX_CONNECTIONS = 100
MAX_PENDING_PER_HOST = 10
# Suchanfragen (UDP): so viele Antworten je Absender und Sekunde, damit ein gefälschter Absender den
# Trainer nicht als Verstärker benutzt (die Antwort ist etwas größer als die Anfrage).
DISCOVERY_PER_SECOND = 5
DISCOVERY_MAX_SENDERS = 256
MESSAGE_BURST = 2000
MESSAGE_RATE = 200.0


class Connection:
    """Ein Teilnehmer. Gesendet wird aus einem eigenen Thread, damit ein
    hängender Rechner weder die Oberfläche noch die anderen aufhält."""

    def __init__(self, sock, heartbeat=False):
        self.sock = sock
        self.host = _peer_host(sock)
        self.heartbeat = heartbeat  # Teilnehmer schickt Lebenszeichen (protocol.PING)
        self.outbox = queue.Queue()
        threading.Thread(target=self._write_loop, daemon=True).start()

    def send(self, message: dict) -> None:
        """Schickt `message` an diesen Teilnehmer (über den Sende-Thread)."""
        self.outbox.put(protocol.encode(message))

    def close(self) -> None:
        """Beendet den Sende-Thread und schließt die Verbindung."""
        self.outbox.put(None)
        _close(self.sock)

    def _write_loop(self) -> None:
        while True:
            data = self.outbox.get()
            if data is None:
                return
            try:
                self.sock.sendall(data)
            except OSError:
                _close(self.sock)  # der Lese-Thread merkt es und meldet "leave"
                return


class TrainerServer:
    """Die Sitzung des Trainers im Netz: Anmeldung mit Name und PIN, Verteilen
    der Nachrichten, Eingänge für die Oberfläche (siehe Modulbeschreibung)."""
    def __init__(self, session: str, pin: str, version=None):
        self.session = session
        self.pin = pin
        self.version = version  # Programmversion, geht mit welcome/reject an die Teilnehmer
        self.events = queue.Queue()
        self.connections = {}  # Name -> Connection
        self.lock = threading.Lock()
        self.pin_fails = {}    # Adresse -> falsche PINs seit der letzten Sperre
        self.locked_until = {}  # Adresse -> Ende der Sperre (time.monotonic)
        self.banned = set()    # hinausgeworfene Adressen (kick)
        self.open_count = 0    # offene Verbindungen, mit und ohne Anmeldung
        self.pending = {}      # Adresse -> Verbindungen noch ohne Anmeldung
        self.listener: Optional[socket.socket] = None
        self.discovery: Optional[socket.socket] = None
        self._discovery_seen = {}  # Absender -> Zeiten der letzten Antworten (nur im Suchthread benutzt)
        self.running = False
        self.stopped = threading.Event()
        self.port: Optional[int] = None

    # --- Starten und Beenden ----------------------------------------------------
    def start(self, port: int = protocol.DEFAULT_PORT) -> None:
        """Öffnet den Port (OSError, wenn belegt) und die Suche per UDP.
        Port 0 wählt einen freien (für Tests)."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind(("", port))
            listener.listen()
        except OSError:
            listener.close()
            raise
        self.listener = listener
        self.port = listener.getsockname()[1]
        self.running = True
        threading.Thread(target=self._accept_loop, daemon=True).start()
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        self._start_discovery()

    def _start_discovery(self) -> None:
        """Antwortet auf die Suche der Teilnehmer. Ist der Port belegt, geht es
        ohne: Teilnehmer geben dann die Adresse von Hand ein. Mit
        SO_REUSEADDR gelingt unter Linux aber auch ein zweites bind auf den
        UDP-Port: Zwei Trainer auf einem Rechner antworten dann beide auf die
        Suche (per Broadcast; die Anfrage an 127.0.0.1 erreicht nur einen). Der
        TCP-Port ist davon nicht betroffen (dort scheitert das zweite bind)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", protocol.DISCOVERY_PORT))
        except OSError:
            sock.close()
            return
        ioctl = getattr(sock, "ioctl", None)  # nur Windows
        if ioctl is not None and hasattr(socket, "SIO_UDP_CONNRESET"):
            try:
                ioctl(socket.SIO_UDP_CONNRESET, False)  # sonst bricht recvfrom nach einem Port-unreachable ab
            except OSError:
                pass
        self.discovery = sock
        threading.Thread(target=self._discovery_loop, args=(sock,), daemon=True).start()

    def stop(self) -> None:
        """Schließt die Sitzung: keine neuen Verbindungen und Suchanfragen mehr,
        alle Teilnehmer werden getrennt."""
        self.running = False
        self.stopped.set()
        for sock in (self.listener, self.discovery):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self.listener = self.discovery = None
        with self.lock:
            connections = list(self.connections.values())
            self.connections.clear()
        for conn in connections:
            conn.close()

    # --- Threads ------------------------------------------------------------------
    def _accept_loop(self) -> None:
        """Thread: nimmt neue Verbindungen an, solange Grenzen und Sperren es
        erlauben, und startet für jede einen _serve-Thread."""
        listener = self.listener
        listener.settimeout(IDLE_TIMEOUT_S)
        while self.running:
            try:
                sock, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                # Nur das Schließen durch stop() beendet die Schleife; ein abgebrochener
                # Verbindungsversuch (macOS/Windows: ConnectionAborted/-Reset) nicht.
                if not self.running or listener.fileno() == -1:
                    return
                self.stopped.wait(0.05)
                continue
            host = _peer_host(sock)
            with self.lock:
                admit = (host not in self.banned and self.open_count < MAX_CONNECTIONS
                         and self.pending.get(host, 0) < MAX_PENDING_PER_HOST)
                if admit:
                    self.open_count += 1
                    self.pending[host] = self.pending.get(host, 0) + 1
            if not admit:
                _close(sock)
                continue
            sock.settimeout(None)
            protocol.enable_keepalive(sock)
            threading.Thread(target=self._serve, args=(sock, host), daemon=True).start()

    def _heartbeat_loop(self) -> None:
        """Lebenszeichen an alle, die selbst welche schicken."""
        while not self.stopped.wait(protocol.HEARTBEAT_INTERVAL_S):
            with self.lock:
                connections = [conn for conn in self.connections.values() if conn.heartbeat]
            for conn in connections:
                conn.send(protocol.PING)

    def _discovery_loop(self, sock) -> None:
        """Thread: beantwortet Suchanfragen im lokalen Netz (UDP) mit Sitzungsname
        und Port."""
        reply = json.dumps({"session": self.session, "port": self.port}).encode("utf-8")
        sock.settimeout(IDLE_TIMEOUT_S)
        while self.running:
            try:
                data, addr = sock.recvfrom(512)
            except socket.timeout:
                continue
            except OSError:
                # Wie in der Annahme: Windows meldet ConnectionReset, wenn ein Suchender schon weg war.
                if not self.running or sock.fileno() == -1:
                    return
                self.stopped.wait(0.05)
                continue
            if data.strip() == protocol.DISCOVER_QUERY and self._discovery_allowed(addr[0], time.monotonic()):
                try:
                    sock.sendto(reply, addr)
                except OSError:
                    pass

    def _discovery_allowed(self, host: str, now: float) -> bool:
        """Darf `host` jetzt eine Antwort bekommen? Höchstens DISCOVERY_PER_SECOND je Sekunde; die
        gemerkten Absender sind begrenzt (bei Überlauf wird neu angefangen)."""
        seen = self._discovery_seen
        if host not in seen and len(seen) >= DISCOVERY_MAX_SENDERS:
            seen.clear()
        recent = [t for t in seen.get(host, ()) if now - t < 1.0]
        if len(recent) >= DISCOVERY_PER_SECOND:
            seen[host] = recent
            return False
        recent.append(now)
        seen[host] = recent
        return True

    def _serve(self, sock, host=None) -> None:
        """Thread je Verbindung: prüft die Anmeldung (Name, PIN, Sperren), meldet
        den Teilnehmer an und reicht danach seine Nachrichten an die Oberfläche
        weiter, mit Grenze für Nachrichtenfluten; am Ende „leave“."""
        name = conn = None
        pending = True
        try:
            sock.settimeout(HELLO_TIMEOUT_S)
            reader = protocol.LineReader(sock)
            hello = reader.read(deadline=time.monotonic() + HELLO_TIMEOUT_S)
            if hello is None or hello.get("type") != "hello":
                return
            # Mit Lebenszeichen: kommt so lange gar nichts, ist der Teilnehmer weg.
            heartbeat = hello.get("heartbeat") is True
            sock.settimeout(protocol.HEARTBEAT_TIMEOUT_S if heartbeat else None)
            reason, name = self._check(hello)
            if reason != "proto" and not self._pin_admitted(host, reason != "pin"):
                reason = "pin"
                self.stopped.wait(PIN_FAIL_DELAY_S)
            replaced = None
            if reason is None:
                with self.lock:
                    old = self.connections.get(name)
                    if host in self.banned:
                        reason = "name"
                    elif not self.running or old is not None and (old.host is None or old.host != _peer_host(sock)):
                        reason = "name"
                    else:
                        self.pin_fails.pop(host, None)
                        self._end_pending(host)
                        pending = False
                        # Derselbe Name vom selben Rechner: Die alte Verbindung ist
                        # abgerissen, ohne dass es schon auffiel (WLAN kurz weg).
                        replaced = old
                        conn = Connection(sock, heartbeat)
                        # Zuerst in die Sendeliste, dann erst in die Teilnehmerliste: Ein Broadcast oder
                        # Lebenszeichen von einem anderen Thread darf nicht vor dem welcome ankommen
                        # (der Teilnehmer läse „ping“ statt welcome und meldete einen Fehler).
                        conn.send({"type": "welcome", "session": self.session, "version": self.version,
                                   "heartbeat": heartbeat})
                        self.connections[name] = conn
            if replaced is not None:
                replaced.close()  # ihr Lese-Thread meldet kein "leave", der Name ist ja wieder da
            if reason is not None:
                sock.sendall(protocol.encode({"type": "reject", "reason": reason, "version": self.version}))
                return
            self.events.put(("join", name))
            tokens, last = float(MESSAGE_BURST), time.monotonic()
            while self.running:
                message = reader.read()
                if message is None:
                    break
                now = time.monotonic()
                tokens = min(MESSAGE_BURST, tokens + (now - last) * MESSAGE_RATE) - 1
                last = now
                if tokens < 0:
                    break  # Flut: trennen
                if message["type"] in ("answer", "paper"):
                    self.events.put((message["type"], name, message))
        except (OSError, protocol.ProtocolError):
            pass
        finally:
            with self.lock:
                self.open_count -= 1
                if pending:
                    self._end_pending(host)
            mine = False
            if conn is not None:
                with self.lock:
                    mine = self.connections.get(name) is conn
                    if mine:
                        del self.connections[name]
                conn.close()
            else:
                _close(sock)
            if mine:
                self.events.put(("leave", name))

    def _end_pending(self, host) -> None:
        """Unter self.lock aufrufen."""
        left = self.pending.get(host, 0) - 1
        if left > 0:
            self.pending[host] = left
        else:
            self.pending.pop(host, None)

    def _pin_admitted(self, host, correct: bool) -> bool:
        """Sperre prüfen und eine falsche PIN zählen, in einem Schritt –
        sonst kämen parallele Verbindungen auf mehr Versuche. Während der
        Sperre zählt auch die richtige PIN nicht."""
        with self.lock:
            if self.locked_until.get(host, 0) > time.monotonic():
                return False
            if correct:
                return True
            fails = self.pin_fails.get(host, 0) + 1
            if fails < PIN_MAX_FAILS:
                self.pin_fails[host] = fails
                return False
            self.pin_fails.pop(host, None)
            self.locked_until[host] = time.monotonic() + PIN_LOCK_S
        self.events.put(("locked", host))
        return False

    def _check(self, hello: dict):
        """(Ablehnungsgrund oder None, bereinigter Name)."""
        name = protocol.clean_name(hello.get("name"))
        if hello.get("proto") != protocol.PROTOCOL_VERSION:
            return "proto", name
        if str(hello.get("pin", "")).strip() != self.pin:
            return "pin", name
        if not name:
            return "name", name
        return None, name

    # --- Für die Oberfläche -------------------------------------------------------
    def names(self) -> list:
        """Namen der verbundenen Teilnehmer."""
        with self.lock:
            return list(self.connections)

    def kick(self, name: str) -> bool:
        """Trennt `name` und sperrt seine Adresse für den Rest der Sitzung.
        False, wenn `name` nicht verbunden ist."""
        with self.lock:
            conn = self.connections.pop(name, None)
            if conn is None:
                return False
            if conn.host is not None:
                self.banned.add(conn.host)
        conn.close()
        self.events.put(("leave", name))
        return True

    def broadcast(self, message: dict) -> None:
        """Schickt `message` an alle verbundenen Teilnehmer."""
        with self.lock:
            connections = list(self.connections.values())
        for conn in connections:
            conn.send(message)

    def poll(self):
        """Alle bisher eingegangenen Ereignisse, ohne zu warten."""
        events = []
        while True:
            try:
                events.append(self.events.get_nowait())
            except queue.Empty:
                return events



def _peer_host(sock):
    try:
        return sock.getpeername()[0]
    except OSError:
        return None


def _close(sock) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        sock.close()
    except OSError:
        pass
