"""Rufzeichen-Modus: sendet echte Amateurfunk-Rufzeichen aus der Super
Check Partial-Datenbank (callsigns.scp, ~50.000 aktive Contest-Rufzeichen,
https://www.supercheckpartial.com – dieselbe Liste, die auch Morse Runner
und viele Contest-Logger verwenden). Der Knopf „Rufzeichenliste laden“
holt die aktuelle MASTER.SCP von dort und legt sie als callsigns.scp ab;
von Hand dort abgelegt geht es genauso.

Optional lässt sich die Liste per Präfix-Filter einschränken (z. B. nur
DL/DK/DJ). Fehlt die Datei, werden zufällige Rufzeichen nach
dem Muster Präfix + Ziffer + Suffix erzeugt. Auf Wunsch bekommt ein kleiner
Teil der Rufzeichen einen Anhang (/P, /M, selten /MM, /AM) oder ein
Gast-Präfix (OE/DL4YM), etwa so häufig wie im Contest.

Rufz-Durchgang (angelehnt an RufzXP): genau RUFZ_CALLS Rufzeichen, je ein
Versuch, kein Wiederholen, das Tempo wächst immer mit; Punkte je richtiges
Rufzeichen = Länge × effektives Tempo (eigene Formel, nicht die von
RufzXP). Vollständige Durchgänge landen im Verlauf, der Bestwert wird
gespeichert.

Standardmäßig kommen nur Rufzeichen aus Zeichen, die im Zeichensatz oben
stehen (auch Anhänge): Ungelernte Zeichen zu raten untergräbt die
Koch-Methode. Abschaltbar für alle, die schon alle Zeichen können."""
import random
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from morsetrainer import DATA_DIR
from morsetrainer.core import audio, koch, stats, tempo
from morsetrainer.core.morse import SAMPLE_RATE, build_text
from morsetrainer.net import scp
from morsetrainer.modes.sequence_mode import HEAD, SequenceModeFrame, clean_input
from morsetrainer.widgets import announcer, theme
from morsetrainer.core.weighting import CharPicker
from morsetrainer.i18n import N_, number, tr

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
CALL_CHARS = LETTERS + DIGITS + "/"
CALLSIGN_FILE = DATA_DIR / "callsigns.scp"

# Bei gewichteter Auswahl wird aus so vielen zufälligen Kandidaten eines
# bevorzugt, je schwächer sein schwächstes Zeichen ist.
WEIGHTED_CANDIDATES = 50
# Weniger passende Rufzeichen reichen nicht für einen Durchgang (man würde
# sie auswendig lernen).
MIN_POOL = 30
# Rufzeichen je Rufz-Durchgang.
RUFZ_CALLS = 50
# Nachhören: Pause bis zur zweiten Wiedergabe (mit Lösung) und bis zum
# nächsten verpassten Rufzeichen.
REVIEW_REPLAY_MS = 600
REVIEW_GAP_MS = 2000
# Wie oft der GUI-Thread nach dem Laden der Liste schaut.
SCP_POLL_MS = 200
# Warum das Laden scheiterte (scp.ScpError.kind), in Worten; danach kommt
# immer SCP_NEXT_STEP. Der technische Text steht nur sichtbar in Klammern.
SCP_ERRORS = {
    scp.OFFLINE: N_("Keine Verbindung zu supercheckpartial.com (Internet oder Proxy)."),
    scp.TIMEOUT: N_("supercheckpartial.com antwortet nicht."),
    scp.CERTIFICATE: N_("Keine sichere Verbindung zu supercheckpartial.com möglich (Zertifikate fehlen)."),
    scp.SERVER: N_("supercheckpartial.com meldet Fehler {code}."),
    scp.INCOMPLETE: N_("Die Übertragung ist abgebrochen."),
    scp.TOO_LARGE: N_("Die geladene Datei ist viel zu groß für eine Rufzeichenliste."),
    scp.NOT_A_LIST: N_("Statt der Rufzeichenliste kam etwas anderes, etwa die Anmeldeseite eines WLANs."),
    scp.PERMISSION: N_("Die Liste lässt sich nicht speichern: kein Schreibrecht, oder ein anderes Programm hat "
                       "die Datei geöffnet."),
    scp.WRITE: N_("Die Liste lässt sich nicht speichern (Datenträger voll?)."),
    None: N_("Unerwarteter Fehler beim Laden."),
}
SCP_NEXT_STEP = N_("Die bisherige Liste bleibt. Später noch einmal versuchen, oder MASTER.SCP von "
                   "supercheckpartial.com im Browser laden und als callsigns.scp in den Datenordner legen "
                   "(Einstellungen … → Daten → Datenordner öffnen).")


def load_callsigns(path: Path = CALLSIGN_FILE):
    """Liest eine SCP-Datei. Gibt (Rufzeichen-Liste, Release-String) zurück;
    die Liste ist leer, wenn die Datei fehlt."""
    calls, release = [], ""
    try:
        with open(path, "rt", encoding="ascii", errors="ignore") as fp:
            for line in fp:
                line = line.strip().upper()
                if line.startswith("# RELEASE"):
                    release = line[len("# RELEASE"):].strip()
                if not line or line[0] in "#!":
                    continue
                if all(ch in CALL_CHARS for ch in line):
                    calls.append(line)
    except OSError:
        pass
    return calls, release


# Anteil der Rufzeichen, die einen Anhang oder ein Gast-Präfix bekommen
# (grob wie im Contest; in der SCP-Liste selbst gibt es praktisch keine).
AFFIX_PROBABILITY = 0.08

# Anhänge mit grober Häufigkeit: /P und /M dominieren; /MM (maritime mobile)
# und /AM (aeronautical mobile) sind rar.
SUFFIXES = {"/P": 60, "/M": 25, "/MM": 4, "/AM": 1}

# Gast-Präfixe beim Funken im Ausland (CEPT), z. B. OE/DL4YM. Portugal: CT7 (Festland), CT8 (Azoren) und
# CT9 (Madeira) nach den Regeln von ICP-ANACOM (2009); CT und CT3 gelten dafür nicht mehr.
GUEST_PREFIXES = [
    "OE", "HB9", "PA", "ON", "F", "LX", "OZ", "SM", "LA", "OH", "G", "GM", "GW",
    "EI", "EA", "EA8", "CT7", "CT8", "CT9", "I", "IS0", "SV", "SV9", "9A", "S5", "OK",
    "OM", "SP", "HA", "YO", "LZ", "TF", "9H", "5B",
]


def is_us_call(call: str) -> bool:
    """Ist es ein US-Rufzeichen (K, N, W oder AA–AL)?"""
    return call[0] in "KNW" or ("AA" <= call[:2] <= "AL")


def _fits(text: str, allowed) -> bool:
    return allowed is None or all(ch in allowed for ch in text)


def add_affix(call: str, allowed=None) -> str:
    """Hängt mit AFFIX_PROBABILITY einen Anhang an oder stellt ein
    Gast-Präfix voran, nur aus Zeichen in `allowed` (None = alle).
    Rufzeichen, die schon einen '/' enthalten, bleiben unverändert."""
    if "/" in call or random.random() >= AFFIX_PROBABILITY or not _fits("/", allowed):
        return call
    options = []  # (Ergebnis-Funktion, Gewicht)
    suffixes = {s: w for s, w in SUFFIXES.items() if _fits(s, allowed)}
    guests = [p for p in GUEST_PREFIXES if not call.startswith(p) and _fits(p, allowed)]
    digits = [d for d in DIGITS if _fits(d, allowed)]
    if suffixes:
        options.append((lambda: call + random.choices(list(suffixes), weights=list(suffixes.values()))[0], 7))
    if guests:
        options.append((lambda: f"{random.choice(guests)}/{call}", 3))
    if digits and is_us_call(call):
        # US-Stationen außerhalb ihres Rufzeichenbezirks, z. B. W1AW/4 (selten).
        options.append((lambda: f"{call}/{random.choice(digits)}", 0.5))
    if not options:
        return call
    make = random.choices([o for o, _ in options], weights=[w for _, w in options])[0]
    return make()


def filter_calls(calls, prefixes, allowed):
    """Rufzeichen mit einem der Präfixe (leer = alle), nur aus Zeichen in
    `allowed` (None = alle)."""
    if prefixes:
        calls = [c for c in calls if c.startswith(tuple(prefixes))]
    if allowed is not None:
        calls = [c for c in calls if all(ch in allowed for ch in c)]
    return calls


def parse_prefixes(text: str):
    """Präfix-Filter aus dem Eingabefeld: durch Leerzeichen oder Kommas getrennt,
    in Großbuchstaben."""
    return [p for p in text.upper().replace(",", " ").split() if p]


def generate_callsign(letters: CharPicker, digits: CharPicker) -> str:
    """Erfundenes Rufzeichen nach dem Muster Präfix + Ziffer + Suffix, die
    Zeichen über die (gewichtete) Auswahl `letters` bzw. `digits`."""
    prefix_len = random.choices([1, 2], weights=[1, 3])[0]
    prefix = letters.pick(prefix_len)
    digit = digits.pick()
    suffix_len = random.choices([1, 2, 3], weights=[1, 4, 5])[0]
    suffix = letters.pick(suffix_len)
    return f"{prefix}{digit}{suffix}"


class CallsignModeFrame(SequenceModeFrame):
    """Reiter Rufzeichen: echte Rufzeichen aus der SCP-Liste (sonst erfundene)
    hören und eintippen, mit Präfix-Filter, Anhängen wie /P und dem
    Rufz-Durchgang (50 Rufzeichen, Tempo passt sich an, Punkte wie bei RufZ)."""
    session_mode = "callsign"
    daily_keys = SequenceModeFrame.daily_keys + ("prefixes", "learned_only", "rufz")
    intro_text = N_(
        "Du hörst Rufzeichen. Ist die Contest-Liste geladen (Knopf unten), sind es echte, sonst "
        "erfundene. Mit dem Präfix-Filter beschränkst du sie auf Länder, z. B. „DL DK“."
    )

    def _build_extra_settings(self, parent):
        """Eigene Einstellungen des Reiters: Präfix-Filter, Anhänge, nur gelernte
        Zeichen, Rufz-Durchgang mit Bestwert, dazu der Stand der SCP-Liste."""
        self.all_calls, release = load_callsigns()
        self.pool = []

        settings = ttk.Frame(parent)
        settings.pack(fill="x", pady=1)
        ttk.Label(settings, text=tr("Präfix-Filter:")).pack(side="left", padx=(0, 4))
        self.prefix_var = tk.StringVar(value="")
        prefix_entry = ttk.Entry(settings, textvariable=self.prefix_var, width=24)
        prefix_entry.pack(side="left")
        announcer.echo(prefix_entry)
        theme.hint(settings, text=tr("(leer = alle)")).pack(side="left", padx=(6, 0))

        self.learned_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            parent, text=tr("Nur gelernte Zeichen (Zeichensatz oben)"), variable=self.learned_var,
        ).pack(anchor="w", pady=1)

        self.affix_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            parent, text=tr("Anhänge und Gast-Präfixe (/P, /M, OE/…, gelegentlich)"),
            variable=self.affix_var,
        ).pack(anchor="w", pady=1)

        self.rufz_var = tk.BooleanVar(value=False)
        rufz = ttk.Frame(parent)
        rufz.pack(fill="x", pady=1)
        ttk.Checkbutton(
            rufz, text=tr("Rufz-Durchgang: {n} Rufzeichen, je ein Versuch, Tempo wächst mit, Punkte").format(n=RUFZ_CALLS),
            variable=self.rufz_var,
        ).pack(side="left")
        self.rufz_best = 0
        self.rufz_best_start = ""  # Starttempo des Bestwerts, z. B. "20/10 WPM"
        self.rufz_best_var = tk.StringVar(value="")
        theme.hint(rufz, textvariable=self.rufz_best_var).pack(side="left", padx=(8, 0))
        self.review_button = ttk.Button(rufz, text=tr("▶ Verpasste nachhören (F6)"), command=self._review_missed)
        # [(Rufzeichen, getippt, WPM, Hz, Farnsworth, zu langsam)] des letzten Durchgangs
        self.rufz_missed = []
        self.rufz_band = False  # letzter Durchgang lief mit Bandbedingungen
        self.review_token = 0
        self.review_index = None  # gerade nachgehörtes Rufzeichen
        self.rufz_done = self.rufz_correct = self.rufz_score = 0
        self._run_allowed = None  # erlaubte Zeichen beim Start des Durchgangs
        self.rufz_active = False  # Rufz-Durchgang läuft (Schalter beim Start)
        self.rufz_summary = ""
        self.rufz_used = set()
        self.rufz_start_wpm = 0
        self.rufz_start_char_wpm = None

        self.list_info_var = tk.StringVar(value="")
        theme.hint(parent, textvariable=self.list_info_var, wrap=540).pack(anchor="w", pady=(0, 2))
        self.scp_button = ttk.Button(parent, command=self._download_list)
        self.scp_button.pack(anchor="w", pady=(0, 4))
        self.scp_status = None  # {"calls" | "error"} während des Ladens
        self._set_list_text(release)
        self.rufz_var.trace_add("write", lambda *_: self._update_option_rows())
        for var in (self.prefix_var, self.learned_var, self.charset_var, self.rufz_var):
            var.trace_add("write", lambda *_: self._update_pool())
        self._update_pool()

    def _fixed_options(self) -> bool:
        return self.rufz_var.get()

    def _set_list_text(self, release: str):
        """Stand der Liste und Beschriftung des Ladeknopfs."""
        if self.all_calls:
            self.list_text = tr("Liste: {n} Rufzeichen").format(n=number(len(self.all_calls)))
            if release:
                self.list_text += f" (SCP {release})"
            # Ist die Liste da, braucht man den Knopf selten: flach, kurz
            # beschriftet, mit vollem Namen für die Ansage.
            self.scp_button.config(text=tr("Liste aktualisieren"), style="Flat.TButton")
            announcer.name(self.scp_button, tr("Rufzeichenliste aktualisieren"))
        else:
            self.list_text = tr("Noch keine Rufzeichenliste – die Rufzeichen werden nach Muster erfunden.")
            self.scp_button.config(text=tr("Rufzeichenliste laden (supercheckpartial.com)"), style="TButton")
            announcer.name(self.scp_button, tr("Rufzeichenliste laden (supercheckpartial.com)"))
        self.list_info_var.set(self.list_text)

    def _download_list(self):
        """Die aktuelle MASTER.SCP im Hintergrund laden; nicht während einer Übung,
        sonst wechselte die Auswahl mitten im Durchgang."""
        if self.scp_status is not None:
            return
        if self.running:
            announcer.problem(self.status_var, tr("Die Rufzeichenliste lässt sich nach der Übung laden."))
            return
        status = self.scp_status = {}

        def run():
            try:
                status["calls"] = scp.download(CALLSIGN_FILE)
            except scp.ScpError as exc:
                status["error"] = exc
            except Exception as exc:
                status["error"] = scp.ScpError(None, str(exc) or type(exc).__name__)
                raise  # ins Fehlerprotokoll (threading.excepthook)
        self.scp_button.state(["disabled"])
        loading = tr("Rufzeichenliste wird geladen …")
        self.list_info_var.set(f"{self.list_text}\n{loading}")  # auch direkt über dem Knopf
        announcer.problem(self.status_var, loading)
        threading.Thread(target=run, daemon=True).start()
        self.root.after(SCP_POLL_MS, self._await_list)

    def _await_list(self):
        """Im GUI-Thread: nach dem Laden die Liste neu einlesen oder den Fehler melden;
        läuft inzwischen eine Übung, erst nach deren Ende."""
        status = self.scp_status
        if not status or self.running:
            self.root.after(SCP_POLL_MS, self._await_list)
            return
        self.scp_status = None
        self.scp_button.state(["!disabled"])
        if "error" in status:
            self._report_scp_error(status["error"])
            return
        self.all_calls, release = load_callsigns(CALLSIGN_FILE)
        from morsetrainer.core import qso_text  # qso_text importiert dieses Modul
        qso_text.reset_pool()  # QSO und Contest ziehen ihre Rufzeichen aus derselben Liste
        self._set_list_text(release)
        self._update_pool()
        announcer.problem(self.status_var, tr("Rufzeichenliste geladen: {n} Rufzeichen.").format(
            n=number(len(self.all_calls))))

    def _report_scp_error(self, error) -> None:
        """Warum das Laden scheiterte und was man tun kann; angezeigt mit dem
        technischen Text in Klammern und dem Datenordner, angesagt ohne beides."""
        reason = tr(SCP_ERRORS.get(error.kind, SCP_ERRORS[None])).format(code=error.code)
        spoken = " ".join([tr("Rufzeichenliste nicht geladen."), reason, tr(SCP_NEXT_STEP)])
        shown = f"{spoken} ({CALLSIGN_FILE.parent})"
        if error.detail:
            shown += "\n" + tr("Technisch: {detail}").format(detail=error.detail)
        self.list_info_var.set(f"{self.list_text}\n{reason}")
        announcer.show(self.status_var, shown, spoken)
        announcer.say(spoken)

    # --- Rufz-Durchgang --------------------------------------------------------
    def _fixed_run(self) -> bool:
        return self.rufz_active

    def _run_complete(self) -> bool:
        return self.rufz_active and self.rufz_done >= RUFZ_CALLS

    def _show_rufz_best(self):
        if not self.rufz_best:
            self.rufz_best_var.set("")
            return
        text = tr("Bestwert {score} Punkte").format(score=number(self.rufz_best))
        if self.rufz_best_start:
            text += tr(" (Start {tempo})").format(tempo=self.rufz_best_start)
        self.rufz_best_var.set(text)

    def _review_missed(self, start=0):
        """Die im letzten Rufz verpassten (auch die zu langsam erkannten)
        Rufzeichen nacheinander vorspielen: erst nur hören, dann mit
        aufgedeckter Lösung noch einmal – im Originaltempo, denn an diesem
        Klangbild lag es. Ohne Bandbedingungen, zum Einprägen."""
        if self.running or not self.rufz_missed:
            return
        self.review_token += 1
        self.root.focus_set()  # Esc soll ankommen, nicht im Eingabefeld hängen
        self._review_step(start, self.review_token)

    def _review_alive(self, token) -> bool:
        # Reiter gewechselt (Knopf nicht mehr zu sehen): aufhören, sonst
        # bräche der Ton einen dort gestarteten Durchgang ab.
        return token == self.review_token and not self.running and self.review_button.winfo_viewable()

    def _review_play(self, index) -> int:
        """Spielt das verpasste Rufzeichen `index`; Dauer in ms, 0 bei Fehler."""
        call, _typed, wpm, freq, fw, _slow = self.rufz_missed[index]
        samples = build_text(call, wpm, freq, fw)
        try:
            audio.play(samples)
        except audio.AudioError as exc:
            self.review_token += 1
            announcer.problem(self.status_var, str(exc))
            return 0
        return int(len(samples) / SAMPLE_RATE * 1000)

    def _review_step(self, index, token):
        """Nachhören nach dem Rufz: das verpasste Rufzeichen Nr. `index` erst ohne
        Lösung vorspielen, danach (_review_reveal) mit Lösung und eigener Eingabe."""
        if not self._review_alive(token):
            return
        if index >= len(self.rufz_missed):
            self.review_index = None
            self.status_var.set(tr("Nachhören beendet. F6 fängt von vorn an."))
            return
        self.review_index = index
        # Erst unvoreingenommen hören; Lösung und eigene Eingabe danach.
        noise = tr(" · ohne QRM/QRN") if self.rufz_band else ""
        self.status_var.set(tr("Verpasst {n}/{total} – hör hin…").format(n=index + 1, total=len(self.rufz_missed))
                            + noise)
        ms = self._review_play(index)
        if ms:
            self.root.after(ms + REVIEW_REPLAY_MS, self._review_reveal, index, token)

    def _review_reveal(self, index, token):
        """Lösung aufdecken und dasselbe Rufzeichen noch einmal spielen."""
        if not self._review_alive(token):
            return
        call, typed, *_rest, slow = self.rufz_missed[index]
        if slow:
            mine = tr(" (zu langsam)")
        else:
            mine = tr(" (du: {typed})").format(typed=typed) if typed else tr(" (nichts getippt)")
        self.status_var.set(tr("Verpasst {n}/{total}: {call}").format(n=index + 1, total=len(self.rufz_missed),
                                                                    call=call)
                            + mine + tr(" · F6 nochmal, F7 von vorn, Esc Stopp"))
        ms = self._review_play(index)
        if ms:
            self.root.after(ms + REVIEW_GAP_MS, self._review_step, index + 1, token)

    def _review_stop(self):
        if self.review_index is not None:
            self.review_token += 1
            self.review_index = None
            self.status_var.set(tr("Nachhören angehalten. F6 fängt von vorn an."))

    def on_function_key(self, key: str):
        # Wie im QSO-Reiter: F6 = nochmal (das aktuelle, erst hören, dann
        # Lösung); ohne laufendes Nachhören fängt es an. F7 = von vorn.
        """F5 startet bzw. beendet; nach einem Rufz-Durchgang spielt F6 das
        aktuelle verpasste Rufzeichen noch einmal, F7 beginnt das Nachhören
        von vorn."""
        if key == "F5":
            super().on_function_key(key)
            return
        if self.running or not self.rufz_missed or not self.review_button.winfo_viewable():
            return
        if key == "F6":
            self._review_missed(self.review_index or 0)
        elif key == "F7":
            self._review_missed()

    def on_key(self, event):
        """Esc beendet nach dem Durchgang das Nachhören; sonst wie in
        SequenceModeFrame."""
        if event.keysym == "Escape" and not self.running:
            self._review_stop()
        else:
            super().on_key(event)

    def _show_rufz_progress(self):
        self.remaining_var.set(tr("Rufzeichen {n}/{total} · {score} Punkte").format(
            n=self.rufz_done, total=RUFZ_CALLS, score=number(self.rufz_score)))

    def start(self):
        """Wie SequenceModeFrame.start(), dazu beim Rufz-Durchgang Punkte und
        Starttempo zurücksetzen und ein laufendes Nachhören beenden."""
        self.rufz_active = self.rufz_var.get()
        self.rufz_done = self.rufz_correct = self.rufz_score = 0
        self.rufz_used = set()  # im Durchgang schon gesendete Rufzeichen
        self.review_token += 1  # laufendes Nachhören beenden
        self.review_index = None
        super().start()
        if self.running and self.tempo is not None:
            self.rufz_start_wpm = tempo.effective(self.tempo, self.tempo_fw)
            self.rufz_start_char_wpm = self.tempo
            self.rufz_start_label = tempo.label(self.tempo, self.tempo_fw)
        if self.running and self.rufz_active:
            self.rufz_missed = []
            self.rufz_band = self.band is not None
            self.review_button.pack_forget()
            self.repeat_button.config(state="disabled")  # kein „nochmal“ im Rufz
            self._show_rufz_progress()

    def _after_result(self, correct: bool, attempts: int):
        """Rufz-Durchgang: zählt das Ergebnis (Punkte nur für richtig und
        rechtzeitig, nach Länge und Tempo) und merkt verpasste Rufzeichen zum
        Nachhören."""
        if not self.rufz_active:
            return
        self.rufz_done += 1
        # Auch richtig, aber zu langsam: das wurde noch zusammengesetzt, nicht erkannt.
        if not correct or attempts > 1:
            self.rufz_missed.append((self.current_sequence, clean_input(self.input_var.get()), *self.voice,
                                     self._farnsworth(), correct))
        # attempts > 1 heißt hier: richtig, aber zu langsam (nur ein Versuch).
        if correct and attempts == 1:
            # Vor der Tempo-Anpassung: das Tempo, mit dem es gesendet wurde.
            self.rufz_correct += 1
            self.rufz_score += len(self.current_sequence) * tempo.effective(self.tempo, self.tempo_fw)
        self._show_rufz_progress()

    def _finalize_session(self):
        """Wie SequenceModeFrame, dazu beim vollen Rufz-Durchgang das Ergebnis
        protokollieren (samt Bedingungen fürs Diplom) und einen neuen Bestwert
        merken."""
        self.rufz_summary = ""
        self.rufz_used = set()
        self.rufz_start_wpm = 0
        if self.rufz_active and self.session_stats is not None:
            score = number(self.rufz_score)
            if self.rufz_done >= RUFZ_CALLS:
                new_best = self.rufz_score > self.rufz_best
                stats.log_result("rufz", self.rufz_correct, self.rufz_done,
                                 self.tempo_best or self.rufz_start_wpm, score=self.rufz_score,
                                 # Bedingungen des Durchgangs (Rufz-Diplom)
                                 start_wpm=self.rufz_start_char_wpm,
                                 prefixes=parse_prefixes(self.prefix_var.get()),
                                 learned_only=self.learned_var.get())
                if new_best:
                    self.rufz_best = self.rufz_score
                    self.rufz_best_start = getattr(self, "rufz_start_label", "")
                    self._show_rufz_best()
                if self.rufz_missed:
                    self.review_button.config(text=tr("▶ Verpasste nachhören ({n}, F6)").format(n=len(self.rufz_missed)))
                    self.review_button.pack(side="left", padx=(8, 0))
                self.rufz_summary = (tr("Rufz: {score} Punkte, {correct} von {total} richtig").format(
                    score=score, correct=self.rufz_correct, total=self.rufz_done)
                    + (tr(" – neuer Bestwert!") if new_best else ""))
            else:
                self.rufz_summary = tr("Rufz abgebrochen nach {n} Rufzeichen ({score} Punkte, nicht gewertet).").format(
                    n=self.rufz_done, score=score)
        super()._finalize_session()

    def stop(self):
        """Wie SequenceModeFrame.stop(); nach einem Rufz-Durchgang steht dessen
        Ergebnis in der Statuszeile."""
        super().stop()
        if self.rufz_summary:
            self.status_var.set(self.rufz_summary)
        self.rufz_active = False
        self._update_pool()

    def _allowed(self):
        """Erlaubte Zeichen (Zeichensatz oben) oder None, wenn alle."""
        if not self.learned_var.get():
            return None
        return set(self.charset_var.get().upper())

    def _update_pool(self):
        """Passende Rufzeichen neu bestimmen und die Anzahl anzeigen. Nicht
        während eines Durchgangs: Das Feld „Zeichen“ oben bleibt bedienbar, und
        eine geänderte Auswahl mischte erfundene oder fremde Rufzeichen in
        einen laufenden Rufz-Durchgang; stop() holt es nach."""
        if self.running:
            return
        allowed = self._allowed()
        if self.all_calls:
            self.pool = filter_calls(self.all_calls, parse_prefixes(self.prefix_var.get()), allowed)
            if allowed is not None or self.prefix_var.get().strip():
                text = self.list_text + tr(" · passend: {n}").format(n=number(len(self.pool)))
                if self._invents_calls(allowed):
                    text += "\n" + tr("Zu wenige echte Rufzeichen aus deinen Zeichen – es werden passende erfunden.")
                self.list_info_var.set(text)
            else:
                self.list_info_var.set(self.list_text)

    def _needed(self) -> int:
        """So viele passende Rufzeichen braucht ein Durchgang."""
        return max(MIN_POOL, RUFZ_CALLS) if self.rufz_var.get() else MIN_POOL

    def _invents_calls(self, allowed) -> bool:
        """Bei zu wenigen passenden Rufzeichen erfundene aus den gelernten
        Zeichen nehmen (wie ohne Liste), statt den Start zu sperren – nur ohne
        Präfix-Filter, den erfundene Rufzeichen nicht einhalten."""
        return (len(self.pool) < self._needed() and allowed is not None and bool(allowed & set(LETTERS))
                and bool(allowed & set(DIGITS)) and not self.prefix_var.get().strip())

    def _validate_settings(self) -> bool:
        """Passen Eingabeart und Zeichensatz? Rufz braucht eine Eingabe, und es muss
        genug Rufzeichen aus den erlaubten Zeichen geben; sonst steht der Grund in
        der Statuszeile."""
        if self.rufz_var.get() and self.style_var.get() == HEAD:
            announcer.problem(self.status_var,
                              tr("Der Rufz-Durchgang braucht eine Eingabe – Mitschreiben oder Erst merken."))
            return False
        allowed = self._allowed()
        if not self.all_calls:
            self.pool = []
            if allowed is not None and not (allowed & set(LETTERS) and allowed & set(DIGITS)):
                announcer.problem(self.status_var,
                                  tr("Für Rufzeichen braucht der Zeichensatz Buchstaben und eine Ziffer."))
                return False
            return True
        self._update_pool()
        if self._invents_calls(allowed):
            self.pool = []
            return True
        if len(self.pool) < self._needed():
            if allowed is not None and not allowed & set(DIGITS):
                first = next(n for n in range(1, koch.MAX_LESSON + 1) if koch.newest_char(n) in DIGITS)
                hint = tr("Die erste Ziffer kommt mit Koch-Lektion {lesson}.").format(lesson=first)
            elif allowed is not None:
                hint = tr("Weitere Lektionen lernen oder „Nur gelernte Zeichen“ ausschalten.")
            else:
                hint = tr("Präfix-Filter erweitern.")
            announcer.problem(self.status_var,
                              tr("Nur {n} passende Rufzeichen.").format(n=len(self.pool)) + "\n" + hint)
            return False
        return True

    def _setup_pickers(self, weighted: bool):
        self.weighted = weighted
        allowed = self._run_allowed = self._allowed()  # Anhänge folgen dem Zeichensatz vom Start
        letters = "".join(ch for ch in LETTERS if allowed is None or ch in allowed)
        digits = "".join(ch for ch in DIGITS if allowed is None or ch in allowed)
        self.char_picker = CharPicker(CALL_CHARS, weighted, self.session_stats)
        self.letter_picker = CharPicker(letters, weighted, self.session_stats)
        self.digit_picker = CharPicker(digits, weighted, self.session_stats)

    def _generate_sequence(self) -> str:
        call = self._pick_base_call()
        allowed = self._run_allowed if self.running else self._allowed()
        return add_affix(call, allowed) if self.affix_var.get() else call

    def _pick_base_call(self) -> str:
        if not self.pool:
            return generate_callsign(self.letter_picker, self.digit_picker)
        pool = self.pool
        if self.rufz_active:
            # Im Rufz kein Rufzeichen zweimal: Wiedererkennen schönte die Punkte.
            pool = [c for c in self.pool if c not in self.rufz_used] or self.pool
        call = self._choose(pool)
        if self.rufz_active:
            self.rufz_used.add(call)
        return call

    def _choose(self, pool) -> str:
        if not self.weighted:
            return random.choice(pool)
        candidates = random.sample(pool, min(WEIGHTED_CANDIDATES, len(pool)))
        char_weight = dict(zip(CALL_CHARS, self.char_picker.weights()))
        # Nach dem schwächsten Zeichen: im Mittelwert ginge ein schwaches
        # Zeichen unter fünf sicheren unter.
        scores: list[float] = [max(char_weight[ch] for ch in call) for call in candidates]
        return random.choices(candidates, weights=scores)[0]

    def _latency_charset(self) -> str:
        return CALL_CHARS  # _log_charset ist hier nur eine Beschriftung

    def _log_charset(self) -> str:
        if not self.pool:
            return "A-Z0-9 (Rufzeichen-Muster)"
        return "callsigns.scp"

    def _session_group_len(self):
        if not self.pool:
            return {"pattern": "prefix(1-2 Buchstaben) + Ziffer + suffix(1-3 Buchstaben)",
                    "learned_only": self.learned_var.get(),
                    "charset": "".join(sorted(self._allowed() or "")) if self.learned_var.get() else None}
        return {"source": "callsigns.scp", "prefixes": parse_prefixes(self.prefix_var.get()),
                "pool_size": len(self.pool), "affixes": self.affix_var.get(),
                "learned_only": self.learned_var.get()}

    def settings(self) -> dict:
        """Einstellungen zum Speichern: wie SequenceModeFrame, dazu Präfix-Filter,
        Anhänge, nur gelernte Zeichen, Rufz an/aus und Rufz-Bestwert."""
        data = super().settings()
        data["prefixes"] = self.prefix_var.get()
        data["affix"] = self.affix_var.get()
        data["learned_only"] = self.learned_var.get()
        data["rufz"] = self.rufz_var.get()
        data["rufz_best"] = self.rufz_best
        data["rufz_best_start"] = self.rufz_best_start
        return data

    def restore_settings(self, data: dict) -> None:
        """Gegenstück zu settings(); ungültige Werte werden übergangen."""
        super().restore_settings(data)
        if isinstance(data.get("prefixes"), str):
            self.prefix_var.set(data["prefixes"])
        if isinstance(data.get("affix"), bool):
            self.affix_var.set(data["affix"])
        if isinstance(data.get("learned_only"), bool):
            self.learned_var.set(data["learned_only"])
        if isinstance(data.get("rufz"), bool):
            self.rufz_var.set(data["rufz"])
        best = data.get("rufz_best")
        if isinstance(best, int) and not isinstance(best, bool) and best >= 0:
            self.rufz_best = best
            if isinstance(data.get("rufz_best_start"), str):
                self.rufz_best_start = data["rufz_best_start"]
            self._show_rufz_best()
