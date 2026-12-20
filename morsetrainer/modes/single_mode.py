"""Einzelzeichen-Modus: spielt ein Morsezeichen ab, wartet auf Tastatureingabe,
prüft die Antwort und spielt danach das nächste Zeichen.

Nach einem Fehler (falsch oder zu langsam) wird das Zeichen noch einmal
vorgespielt, während die Lösung dasteht, damit Klang und Buchstabe
zusammenkommen. Abgefragt wird es erst wieder nach ein paar anderen
Zeichen und ohne Ankündigung: Käme es sofort, wüsste man die Antwort
schon, bevor man hinhört. Bei kleinen Zeichensätzen (unter RETRY_EXCLUDE_MIN
Zeichen) wird das vorgemerkte Zeichen dazwischen nicht ausgeschlossen,
sonst stünde die Folge fest (bei K und M käme bis dahin sicher nur M).

Die Rückmeldung nennt die Zeit bis zum Tastendruck in Sekunden, gezählt
wie das Zeitlimit ab dem Ende des Zeichens samt folgender Zeichenpause,
und daneben das aktuelle Limit (eine WPM-Angabe hinge von der
Zeichenlänge ab). War die Antwort ein anderes Zeichen, klingt beim
Korrekturton richtig – getippt – richtig: „So klingt K – und so M“.

Die Leertaste wiederholt das Zeichen, verlängert aber die Frist nicht, und
ein erst nach der Wiederholung erkanntes Zeichen gilt als nicht erkannt.
F11 (Wo bin ich?) mitten in einer Antwort mit Zeitlimit verwirft das
Zeichen: Die Ansage fräße sonst die Frist, und wer auf sie angewiesen ist,
bekäme jedes Mal „zu langsam“. Es zählt nicht, das Limit bleibt, und nach
der Ansage kommt ein neues Zeichen. Das verworfene kommt wie nach einem
Fehler nach ein paar anderen unangekündigt wieder: Sonst wäre F11 eine Taste
zum Überspringen unbekannter Zeichen, und Trefferquote, Koch-Aufstieg und
Lernkartei sähen besser aus, als sie sind.

Zeitlimit (Instant Character Recognition): Wer nach dem Ton nicht innerhalb
des Limits tippt, hat das Zeichen verpasst. So bleibt keine Zeit, Punkte
und Striche zu zählen; das Zeichen muss als Reflex kommen. Das Limit ist
fest und richtet sich nach dem effektiven Tempo (tempo.char_limit): eine
Tastenzeit plus die Zeit, die ein Zeichen in diesem Tempo hat. Wer
langsamer übt, bekommt mehr Zeit, wer schneller wird, weniger. Mit kleinem
Zeichensatz ist die Tastenzeit größer, denn Anfänger brauchen länger, das
Zeichen zu erkennen und die Taste zu finden. Eine falsche Antwort in der
Zeit ändert nichts: Wer verwechselt, braucht den Korrekturton, nicht mehr
Zeit. Das Limit ist standardmäßig an; ohne kann man Punkte und Striche
zählen, und genau diese Gewohnheit bremst später."""
import random
import time
import tkinter as tk
from tkinter import ttk

import numpy as np

from morsetrainer.core import audio, koch, sfx, tempo
from morsetrainer.core.morse import (
    AUDIO_LATENCY, MORSE_CODE, display_text, SAMPLE_RATE, build_samples, effective_wpm, silence, tone_seconds,
    vary_voice,
)
from morsetrainer.core.stats import SessionStats
from morsetrainer.modes.daily_support import DailyModeMixin
from morsetrainer.i18n import number, tr
from morsetrainer.modes.counts import counts_text
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.stats_widget import StatsPanel
from morsetrainer.widgets.ui_widgets import ScrollableFrame
from morsetrainer.core.weighting import CharPicker

# Ein falsch erkanntes Zeichen kommt nach so vielen anderen wieder.
RETRY_AFTER = (4, 8)
# Pause nach der Rückmeldung bzw. nach dem Korrekturton, in ms.
FEEDBACK_MS = 700
AFTER_CORRECTION_MS = 600
# So viele Zeichen in Folge ohne Eingabe (Zeitlimit): wer weggegangen ist, dem hält der Durchgang an.
MISSES_BEFORE_PAUSE = 10
# Ab so vielen verschiedenen Zeichen werden vorgemerkte Zeichen bis zu ihrer
# erneuten Abfrage aus der Zufallsauswahl genommen.
RETRY_EXCLUDE_MIN = 5
# Pause zwischen richtigem und getipptem Zeichen beim Korrekturton.
COMPARE_GAP_SECONDS = 0.6
# So viele Antworten zeigt „Verlauf“ (✓/✗).
HISTORY_LEN = 40


class RetryQueue:
    """Falsch erkannte Zeichen, die nach einigen anderen Zeichen erneut
    abgefragt werden. next_due() wird einmal je neuem Zeichen aufgerufen."""

    def __init__(self, rng=random):
        self.rng = rng
        self.waiting = {}  # Zeichen -> Anzahl anderer Zeichen, die noch davor kommen
        self.after_error = set()  # davon die, die nach einem Fehler kommen (nicht nach F11)
        self.last_after_error = False  # war das zuletzt von next_due gelieferte nach einem Fehler?

    def add(self, ch: str, error: bool = True) -> None:
        """Merkt `ch` zur erneuten Abfrage nach zufällig RETRY_AFTER anderen Zeichen
        vor; `error` False: nicht nach einem Fehler (F11 verwarf das Zeichen)."""
        self.waiting[ch] = self.rng.randint(*RETRY_AFTER)
        self.after_error.discard(ch)
        if error:
            self.after_error.add(ch)

    def next_due(self):
        """Das fällige Zeichen (und aus der Liste nehmen) oder None; dann
        rückt die Wartezeit aller anderen um eins vor."""
        self.last_after_error = False
        for ch, remaining in self.waiting.items():
            if remaining <= 0:
                del self.waiting[ch]
                self.last_after_error = ch in self.after_error
                self.after_error.discard(ch)
                return ch
        for ch in self.waiting:
            self.waiting[ch] -= 1
        return None

    def discard(self, ch: str) -> None:
        """Nimmt `ch` aus der Warteliste (etwa weil es zufällig schon wieder dran
        war)."""
        self.waiting.pop(ch, None)
        self.after_error.discard(ch)


class SingleModeFrame(DailyModeMixin):
    """Reiter Einzelzeichen: ein Zeichen hören, sofort die Taste drücken. Mit
    Zeitlimit (ICR) gilt ein festes Limit nach dem effektiven Tempo; falsche
    Zeichen kommen bald wieder und werden mit dem Getippten zum Vergleich
    vorgespielt."""
    uses_vary = True
    daily_keys = ("icr",)

    def __init__(self, parent, charset_var, wpm_var, freq_var, weighted_var, farnsworth_wpm, on_start, on_stop,
                 vary_var=None):
        self.root = parent.winfo_toplevel()
        self.vary_var = vary_var
        self.voice = (15, 600)      # (WPM, Hz) des aktuellen Zeichens
        self.limit = 0.0            # Zeitlimit des aktuellen Zeichens (Sekunden ab Tonende)
        self.farnsworth_wpm = farnsworth_wpm  # liefert das effektive Tempo oder None
        self.timeout_token = 0      # macht einen geplanten Timeout ungültig
        self.session_no = 0         # zählt die Durchgänge: eine späte Ansage gehört nicht in den nächsten
        self.pending_misses = []    # verpasste Zeichen, erst mit der nächsten Antwort gewertet
        self.timeouts = 0           # Zeichen ohne rechtzeitige Antwort im Durchgang
        self.current_is_retry = False  # das Zeichen ist die erneute Abfrage nach einem Fehler
        self.first_hearing = True   # Zeichen zum ersten Mal gehört (nicht wiederholt)
        self.charset_var = charset_var
        self.wpm_var = wpm_var
        self.freq_var = freq_var
        self.weighted_var = weighted_var
        self.on_start_cb = on_start
        self.on_stop_cb = on_stop

        self.running = False
        self.waiting_for_input = False
        self.current_char = None
        self.charset = ""
        self.picker = None
        self.history = []
        self.session_stats = None
        self.play_start_time = 0.0
        self.retries = RetryQueue()
        self.correcting = False     # Korrekturton läuft, keine Eingabe erwartet
        # (Zeichensatz, richtig, gesamt) eines Durchgangs mit Zeitlimit; die
        # App bietet danach ggf. den Wechsel zu den Gruppen an.
        self.groups_result = None
        self.icr_whole_session = False  # Zeitlimit den ganzen Durchgang an
        self.deadline = None        # Frist für das aktuelle Zeichen (time.time()), ab erstem Hören
        self.replayed = False       # aktuelles Zeichen mit der Leertaste wiederholt
        self.status_heard = False   # F11 bei offener Antwort ohne Zeitlimit: Zeit nicht messbar
        self.answer_open = False    # aktuelles Zeichen noch nicht beantwortet und nicht verpasst
        self.last_typed = None      # falsche Antwort, zum Vergleich mit vorgespielt
        self.block_end = None       # Ende eines Tagesübungs-Blocks (time.time())

        self.scroller = ScrollableFrame(parent)
        self._build_widgets(self.scroller.inner)

    def daily_configure(self, minutes: float, **values) -> None:
        super().daily_configure(minutes, **values)
        self._update_counts()

    def daily_release(self) -> None:
        super().daily_release()
        self._update_counts()

    def _update_counts(self):
        # Das entspannte Aufwärmen der Tagesübung geht nicht in die Lernkartei.
        self.counts_var.set(counts_text(cards=not self.daily_relaxed, awards=not self.daily_relaxed))

    def _build_widgets(self, parent):
        """Baut den Reiter: Erklärung, Zeitlimit, Start und Wiederholen, Anzeige von
        Zeichen und Rückmeldung, Verlauf und Statistik."""
        options = self.options_card = theme.card(parent, tr("Optionen dieser Übung"))
        icr = ttk.Frame(options)
        icr.pack(fill="x")
        self.icr_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            icr, text=tr("Zeitlimit (richtet sich nach deinem Tempo)"), variable=self.icr_var,
            command=self._on_icr_toggle,
        ).pack(side="left")
        self.limit_var = tk.StringVar(value="")
        theme.hint(icr, textvariable=self.limit_var).pack(side="left", padx=(8, 0))
        self.sound_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(options, text=tr("Quittungston"), variable=self.sound_var).pack(anchor="w")
        self._show_limit()
        # Ändert sich das Tempo oder der Zeichensatz, ändert sich das Limit mit.
        for variable in (self.wpm_var, self.charset_var):
            variable.trace_add("write", lambda *_: self._show_limit())

        # Start über den Optionen, und Tab kommt auch zuerst dorthin (statt nach 12 Stopps).
        controls = ttk.Frame(parent)
        controls.pack(fill="x", padx=10, pady=(8, 0), before=options)
        controls.lower(options)
        self.start_button = ttk.Button(controls, text=tr("Start (F5)"), style="Accent.TButton", command=self.toggle_running)
        self.start_button.pack(side="left")
        self.repeat_button = ttk.Button(
            controls, text=tr("Wiederholen (Leertaste)"), command=self.repeat_char, state="disabled"
        )
        self.repeat_button.pack(side="left", padx=8)
        # Wie weit es bis zum Ziel des Durchgangs ist (Gruppen-Vorschlag).
        self.progress_var = tk.StringVar(value="")
        theme.hint(controls, textvariable=self.progress_var).pack(side="right")

        answer = ttk.Frame(parent)
        answer.pack(fill="x")
        self.status_var = tk.StringVar(value=tr("Bereit. Start mit F5."))
        ttk.Label(answer, textvariable=self.status_var, style="Status.TLabel").pack(pady=(14, 4))

        self.feedback_var = tk.StringVar(value="")
        self.feedback_label = ttk.Label(answer, textvariable=self.feedback_var, style="Feedback.TLabel")
        self.feedback_label.pack(pady=(4, 10))

        history = theme.card(parent, tr("Verlauf (letzte {n})").format(n=HISTORY_LEN))
        self.history_var = tk.StringVar(value="")
        ttk.Label(history, textvariable=self.history_var, font=theme.MONO, wraplength=520).pack(anchor="w")
        # Zur Rückmeldung rollen (Status und Rückmeldung zusammen sind bei 200 % höher als der sichtbare
        # Teil, dann bliebe sie halb verdeckt), mit dem Verlauf darunter, wenn beides hineinpasst.
        self.scroller.follow(self.feedback_var, self.feedback_label, until=history)

        self.stats_panel = StatsPanel(parent)
        theme.place_above(options, answer, history)  # Status, Eingabe, Lösung, Verlauf über den Optionen
        self.hold_feedback = theme.pack_when_filled(self.feedback_label, self.feedback_var,
                                                    keep=lambda: self.running)
        self.counts_var = tk.StringVar(value=counts_text(cards=True))
        self.counts_label = theme.counts_line(parent, self.counts_var)

    def _on_icr_toggle(self):
        if self.running:
            # Mitten im Durchgang umgeschaltet: der Durchgang zählt nicht als
            # durchgehend mit Zeitlimit (Gruppen-Hinweis).
            self.icr_whole_session = False
        self._show_limit()

    def _show_limit(self):
        """Das Limit neben dem Haken: im Durchgang das des Zeichens, sonst das für Tempo und
        Zeichensatz von jetzt (sonst stünde bis zum Start „0,00 s“ oder ein altes Limit da)."""
        if not self.icr_var.get():
            self.limit_var.set("")
            return
        try:
            limit = self.limit if getattr(self, "running", False) else self._current_limit()
        except (tk.TclError, ValueError, ZeroDivisionError):
            limit = self.limit  # Feld gerade leer oder unsinnig getippt
        self.limit_var.set(f"{number(limit, 2)} s")

    def _current_limit(self) -> float:
        """Das feste Limit für Tempo und Zeichensatz von jetzt (ungültiges Feld: letzter Wert)."""
        try:
            wpm = self.wpm_var.get()
        except tk.TclError:
            wpm = getattr(self, "_last_wpm", 15)
        size = len(set(self.charset)) or len(set(self.charset_var.get()))
        return tempo.char_limit(wpm, self.farnsworth_wpm(), size)

    def _row_limit(self):
        """Das Limit, das für die Antwort galt, für die Aufzeichnung; None ohne Zeitlimit."""
        return self.limit if self.icr_var.get() else None

    def settings(self) -> dict:
        """Einstellungen zum Speichern: Zeitlimit an/aus."""
        return {"icr": self.icr_var.get()}

    def restore_settings(self, data: dict) -> None:
        """Gegenstück zu settings()."""
        if isinstance(data.get("icr"), bool):
            self.icr_var.set(data["icr"])
        self._show_limit()

    def on_function_key(self, key: str):
        """F5 startet bzw. beendet den Durchgang, wie der Knopf (nicht, wenn
        er gerade gesperrt ist, etwa in der Tagesübung)."""
        if key == "F5" and not self.start_button.instate(["disabled"]):
            self.toggle_running()

    def toggle_running(self):
        """Durchgang starten bzw. beenden (Start/Stop-Knopf)."""
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        """Beginnt einen Durchgang mit dem Zeichensatz der Kopfleiste (nur gültige
        Zeichen) und spielt das erste Zeichen."""
        charset = "".join(ch for ch in self.charset_var.get().upper() if ch in MORSE_CODE)
        if not charset:
            announcer.problem(self.status_var, tr("Kein gültiges Zeichen im Zeichensatz!"))
            return
        self.charset = charset
        self.running = True
        self.hold_feedback()
        self.session_no += 1
        self.pending_misses = []
        self.timeouts = 0
        self.retries = RetryQueue()
        self.correcting = False
        self.icr_whole_session = self.icr_var.get()
        self.limit = self._current_limit()
        self._show_limit()
        self.block_end = self._daily_deadline()
        self.start_button.config(text=tr("Stop (F5)"))
        self.repeat_button.config(state="normal")
        self.feedback_var.set("")
        self.session_stats = SessionStats("single", charset, self.wpm_var.get(), self.freq_var.get(),
                                          review_promote=True,
                                          config_extra={"lesson": koch.lesson_of(charset), "icr": self.icr_var.get(),
                                                        "limit_wpm": tempo.effective(self.wpm_var.get(),
                                                                                     self.farnsworth_wpm()),
                                                        **self._daily_config()})
        self.picker = CharPicker(charset, self.weighted_var.get(), self.session_stats)
        self.history = []
        self.history_var.set("")
        self._count_streak()
        self.stats_panel.reset()
        self._show_progress({"total": 0, "accuracy_pct": 0.0})
        self.on_start_cb()
        self.next_char()

    def stop(self):
        """Beendet den Durchgang, speichert die Statistik und gibt die Reiter frei."""
        self.running = False
        self.hold_feedback()
        self.waiting_for_input = False
        self.answer_open = False  # sonst verwürfe F11 im nächsten Durchgang ein Zeichen von diesem
        self.timeout_token += 1
        self.start_button.config(text=tr("Start (F5)"))
        self.repeat_button.config(state="disabled")
        audio.stop()
        self.last_result = None
        self._finalize_session()
        self.status_var.set(self._stopped_text())
        self.progress_var.set("")
        self.on_stop_cb()

    def _finalize_session(self):
        if self.session_stats is None:
            return
        self._count_pending_misses()
        summary = self.session_stats.summary()
        if self.icr_whole_session:
            self.groups_result = (self.charset, summary["correct"], summary["total"])
        path = self.session_stats.finalize()
        self._remember_result(self.session_stats, summary, timeouts=self.timeouts)
        self.stats_panel.show_saved(path, self.session_stats.log_error)
        self.session_stats = None

    def on_close(self):
        """Programmende: laufenden Durchgang abschließen und speichern."""
        self._finalize_session()

    def _next_after_announcement(self):
        self.next_waiting = False
        self.next_char(waited=True)

    def next_char(self, waited=False):
        """Wählt das nächste Zeichen (vorgemerkte Fehler zuerst, sonst gewichtet
        zufällig) und spielt es; endet ein Block der Tagesübung, ist hier Schluss.
        Läuft gerade eine Ansage (F11, Hinweis), kommt es erst danach."""
        if not self.running:
            return
        if not waited and announcer.speaking():
            # Nur ein Warten zugleich: F5 Stop und Start während der Ansage
            # gäben sonst zwei Abläufe nebeneinander.
            if not self.next_waiting:
                self.next_waiting = True
                announcer.when_quiet(self._next_after_announcement)
            return
        if self.block_end is not None and time.time() >= self.block_end:
            # Tagesübung: der Block endet zwischen zwei Zeichen, nie mitten in einer Antwort.
            self.stop()
            return
        self.waiting_for_input = False
        self.correcting = False
        self.replayed = False
        self.status_heard = False
        self.deadline = None
        due = self.retries.next_due()
        self.current_is_retry = due is not None and self.retries.last_after_error
        if due is not None:
            self.current_char = due
        elif len(set(self.charset)) >= RETRY_EXCLUDE_MIN:
            # Vorgemerkte Zeichen nicht vorzeitig ziehen (sie sind nach dem
            # Fehler gerade die mit dem höchsten Gewicht), und nie dasselbe
            # Zeichen zweimal hintereinander (sonst hört man es nicht, man merkt es sich).
            self.current_char = self.picker.pick(exclude="".join(self.retries.waiting) + (self.current_char or ""))
        else:
            # Wenige Zeichen: Ausschließen machte die Folge vorhersagbar. Kommt
            # das vorgemerkte Zeichen zufällig dran, ist die Abfrage erledigt.
            self.current_char = self.picker.pick()
            self.retries.discard(self.current_char)
        self.voice = self._pick_voice()
        self.limit = self._current_limit()
        self._show_limit()
        # Eine erneute Abfrage zählt wie ein erstes Hören (auch fürs Zeitlimit):
        # dazwischen lagen andere Zeichen.
        self.first_hearing = True
        self.answer_open = True
        self.feedback_var.set("")
        self.status_var.set(tr("Höre zu…"))
        self.play_current()

    def hold_for_status(self):
        """F11 vor der Ansage: Ist mit Zeitlimit eine Antwort offen, das Zeichen
        verwerfen (zählt nicht, Limit bleibt), zur erneuten Abfrage vormerken
        und nach der Ansage ein neues spielen. Ohne Zeitlimit zählt die
        Antwort, aber ohne Zeit: Die Ansage steckte sonst in ihr."""
        if not (self.running and self.answer_open):
            return
        if not self.icr_var.get():
            self.status_heard = True
            return
        self.answer_open = False
        self.waiting_for_input = False
        self.timeout_token += 1  # Frist und Tonende des verworfenen Zeichens verfallen
        self.retries.add(self.current_char, error=False)
        self.status_var.set(tr("Zeitlimit angehalten: Dieses Zeichen zählt jetzt nicht und kommt später wieder."))
        self.root.after_idle(self.next_char)

    def _count_pending_misses(self):
        """Die wartenden Verpasser in die Statistik aufnehmen."""
        for args, retry, limit in self.pending_misses:
            self.session_stats.record_char(*args, cause="late", retry=retry, limit=limit)
        self.pending_misses = []

    def _in_session(self, func, *args, **kwargs):
        """`func` für eine Ansage, die später endet: nur wenn derselbe Durchgang
        noch läuft (Esc und gleich F5 soll das erste Zeichen des neuen nicht stören)."""
        started = self.session_no

        def later():
            if self.running and started == self.session_no:
                func(*args, **kwargs)
        return later

    def _after_error(self, play_correction=True):
        """Falsches oder verpasstes Zeichen: später erneut abfragen und es
        jetzt, mit der Lösung vor Augen, noch einmal vorspielen (entfällt,
        wenn es nach der Wiederholung richtig war)."""
        self.retries.add(self.current_char)
        self.correcting = True
        self.timeout_token += 1
        token = self.timeout_token
        if play_correction:
            self.root.after(FEEDBACK_MS, self._play_correction, token)
        else:
            self.root.after(FEEDBACK_MS, self._after_correction, token)

    def _play_correction(self, token):
        """Nach einem Fehler: das richtige Zeichen vorspielen, bei einer
        Verwechslung zum Vergleich auch das getippte und zum Schluss noch einmal
        das richtige."""
        if not self.running or token != self.timeout_token:
            return
        wpm, freq = self.voice
        samples = build_samples(self.current_char, wpm, freq)
        typed = self.last_typed
        if typed and typed != self.current_char:
            # Richtig und Getipptes direkt nacheinander: so hört man den Unterschied.
            message = tr("So klingt {char} – und so {typed} (dein Tipp):")
            announcer.show(self.status_var,
                           message.format(char=display_text(self.current_char), typed=display_text(typed)),
                           message.format(char=announcer.spell(self.current_char), typed=announcer.spell(typed)))
            # Zum Schluss nochmal das richtige, damit dieses Klangbild bleibt.
            samples = np.concatenate([samples, silence(COMPARE_GAP_SECONDS), build_samples(typed, wpm, freq),
                                      silence(COMPARE_GAP_SECONDS), samples])
        else:
            announcer.show(self.status_var, tr("So klingt {char}:").format(char=display_text(self.current_char)),
                           tr("So klingt {char}:").format(char=announcer.spell(self.current_char)))
        try:
            audio.play(samples)
        except audio.AudioError as exc:
            self.daily_audio_failed(exc)
            self.stop()
            announcer.problem(self.status_var, str(exc))
            return
        dur_ms = int(len(samples) / SAMPLE_RATE * 1000) + int(AUDIO_LATENCY * 1000)
        self.root.after(dur_ms + AFTER_CORRECTION_MS, self._after_correction, token)

    def _after_correction(self, token):
        if self.running and token == self.timeout_token:
            self.next_char()

    def _pick_voice(self):
        # Falls das WPM-/Tonhöhe-Feld gerade mitten im Bearbeiten ist (z. B.
        # Feld geleert, um eine neue Zahl einzutippen), ist der Wert kurzzeitig
        # ungültig; dann den zuletzt bekannten Wert weiterverwenden statt
        # abzustürzen.
        """(WpM, Tonhöhe) für das nächste Zeichen: aus der Kopfleiste (bei
        ungültigem Feld der letzte Wert), mit „variieren“ leicht gestreut."""
        try:
            wpm = self.wpm_var.get()
        except tk.TclError:
            wpm = getattr(self, "_last_wpm", 15)
        try:
            freq = self.freq_var.get()
        except tk.TclError:
            freq = getattr(self, "_last_freq", 600)
        self._last_wpm, self._last_freq = wpm, freq
        if self.vary_var is not None and self.vary_var.get():
            wpm, freq = vary_voice(wpm, freq)
        return wpm, freq

    def play_current(self):
        """Spielt das aktuelle Zeichen und merkt den hörbaren Beginn für die
        Reaktionszeit; ohne Tonausgabe endet der Durchgang mit Meldung."""
        self.timeout_token += 1
        wpm, freq = self.voice
        samples = build_samples(self.current_char, wpm, freq)
        # Hörbar wird der Ton erst nach der Ausgabelatenz; ab dann zählt die
        # Reaktionszeit, und erst danach ist er zu Ende.
        self.play_start_time = time.time() + AUDIO_LATENCY
        try:
            audio.play(samples)
        except audio.AudioError as exc:
            self.daily_audio_failed(exc)
            self.stop()
            announcer.problem(self.status_var, str(exc))
            return
        # Die Eingabe öffnet mit dem hörbaren Ende des letzten Elements: die
        # Reflexantwort, um die es beim Zeitlimit geht, darf nicht verfallen.
        dur_ms = int((tone_seconds(self.current_char, wpm) + AUDIO_LATENCY) * 1000)
        self.root.after(dur_ms, self.on_playback_done, self.timeout_token)

    def on_playback_done(self, token=None):
        """Ton zu Ende: Eingabe freigeben und, mit Zeitlimit, die Frist ab dem
        ersten Hören setzen (nicht für ein inzwischen verworfenes Zeichen)."""
        if not self.running or token not in (None, self.timeout_token):
            return
        self.waiting_for_input = True
        self.status_var.set(tr("Deine Eingabe?"))
        if self.icr_var.get():
            # Das Limit zählt ab dem gleichen Zeitpunkt wie die Latenz, und
            # zwar ab dem ersten Hören: Wiederholen verschafft keine Zeit.
            if self.deadline is None:
                self.deadline = self.play_start_time + tone_seconds(self.current_char, self.voice[0]) + self.limit
            token = self.timeout_token
            self.root.after(max(int((self.deadline - time.time()) * 1000), 50), self._on_timeout, token)

    def _on_timeout(self, token):
        """Zeitlimit abgelaufen: als verpasst werten, das Limit lockern (nur beim
        ersten Hören), Fehlerton und Korrektur."""
        if not self.running or not self.waiting_for_input or token != self.timeout_token:
            return
        self.waiting_for_input = False
        self.answer_open = False
        wpm = self.voice[0]
        reaction_time = tone_seconds(self.current_char, wpm) + self.limit
        # Erst mit der nächsten Antwort werten: Wer weggegangen ist, soll Statistik
        # und Lernkartei nicht mit Fehlern füllen.
        self.pending_misses.append(
            ((self.current_char, "", False, reaction_time, effective_wpm(self.current_char, reaction_time, wpm)),
             self.current_is_retry, self.limit))
        self.timeouts += 1
        if len(self.pending_misses) >= MISSES_BEFORE_PAUSE:
            self.pending_misses = []
            self.stop()
            announcer.problem(self.status_var, tr(
                "Angehalten: {n} Zeichen ohne Eingabe. Diese zählen nicht. Hörst du den Ton? Sonst Lautstärke und "
                "Ausgabegerät prüfen (Hilfe F1, „Kein Ton?“). Mit F5 geht es weiter.").format(
                n=MISSES_BEFORE_PAUSE))
            return
        if self.sound_var.get() and not announcer.active():
            sfx.play_error()
        self.last_typed = None
        text = tr("Zu langsam: war {char}").format(char=display_text(self.current_char))
        spoken = tr("Zu langsam: war {char}").format(char=announcer.spell(self.current_char))
        if self.first_hearing and not self.daily_minutes:
            limit = "  " + tr("(Limit {limit} s)").format(limit=number(self.limit, 2))
            text, spoken = text + limit, spoken + limit
        announcer.show(self.feedback_var, text, spoken)
        self.feedback_label.config(foreground=theme.ERROR)
        self._add_history(False)
        announcer.say(tr("Zu langsam. Es war {char}.").format(char=announcer.spell(self.current_char)),
                      then=self._in_session(self._after_error))

    def _add_history(self, correct: bool):
        self._count_streak(correct)
        self.history.append(correct)
        self.history = self.history[-HISTORY_LEN:]
        self.history_var.set("".join("✓" if ok else "✗" for ok in self.history))
        summary = self.session_stats.summary()
        self.stats_panel.refresh(summary, self.session_stats.char_rows())
        self._show_progress(summary)

    def _show_progress(self, summary: dict) -> None:
        """Stand zum Ziel (koch.ADVANCE_MIN_CHARS Zeichen mit
        koch.ADVANCE_ACCURACY_PCT); in der Tagesübung zeigt das die Leiste."""
        if self.daily_minutes:
            self.progress_var.set("")
            return
        need, pct = koch.ADVANCE_MIN_CHARS, number(round(koch.ADVANCE_ACCURACY_PCT))
        if summary["total"] < need:
            text = tr("{n} von {need} Zeichen, Ziel {pct} %, dann Gruppen").format(n=summary["total"], need=need, pct=pct)
        else:
            text = tr("{n} Zeichen, {share} % richtig (Ziel {pct} %), dann Gruppen").format(
                n=summary["total"], share=number(round(summary["accuracy_pct"])), pct=pct)
        self.progress_var.set(text)

    def repeat_char(self):
        # Nur solange eine Antwort erwartet wird; in der Pause nach einer
        # Antwort würde sonst dasselbe Zeichen ein zweites Mal gewertet.
        """Leertaste: das aktuelle Zeichen noch einmal (zählt danach als nicht auf
        Anhieb erkannt)."""
        if self.running and self.current_char and self.waiting_for_input and not self.correcting:
            self.first_hearing = False
            self.replayed = True
            self.waiting_for_input = False
            self.status_var.set(tr("Höre zu… (Wiederholung)"))
            self.play_current()

    def on_key(self, event):
        """Taste im Reiter: Esc beendet den Durchgang, Leertaste wiederholt, ein
        Zeichen ist die Antwort (gewertet nach richtig, Zeit und Wiederholung)."""
        if event.keysym == "Escape":
            if self.running:
                self.stop()
            return
        if event.keysym == "space":
            self.repeat_char()
            return
        # Wer das Zeichen schon vor dem Tonende erkennt, dessen Taste zählt auch
        # (answer_open): sonst käme danach „Zu langsam“.
        if not (self.waiting_for_input or (self.running and self.answer_open)):
            return
        typed = event.char.upper()
        if not typed or typed not in MORSE_CODE:
            return
        self.waiting_for_input = False
        self.answer_open = False
        self.timeout_token += 1
        correct = typed == self.current_char
        # Erst nach dem Wiederholen erkannt zählt als nicht erkannt.
        helped = correct and self.replayed
        self.last_typed = typed

        self._count_pending_misses()  # jemand ist da: die Verpasser davor zählen
        reaction_time = max(time.time() - self.play_start_time, 0.001)
        measured_wpm = effective_wpm(self.current_char, reaction_time, self.voice[0])
        timed = not self.status_heard  # nach F11 ohne Zeitlimit steckt die Ansage in der Zeit
        latency = max(reaction_time - tone_seconds(self.current_char, self.voice[0]), 0.0) if timed else None
        if helped:
            self.session_stats.record_char(self.current_char, "", False, reaction_time, measured_wpm, timed=timed,
                                           cause="replay", retry=self.current_is_retry, limit=self._row_limit())
        else:
            self.session_stats.record_char(
                self.current_char, typed, correct, reaction_time, measured_wpm, latency=latency, timed=timed,
                retry=self.current_is_retry, limit=self._row_limit()
            )
        if helped:
            message = tr("{char} – erst nach Wiederholung, kommt gleich noch mal")
            announcer.show(self.feedback_var, message.format(char=display_text(self.current_char)),
                           message.format(char=announcer.spell(self.current_char)))
            self.feedback_label.config(foreground=theme.MUTED)
        elif correct:
            # Mit Ansage nur der kurze Ton: ein Wort nach jedem Zeichen hielte auf.
            if self.sound_var.get() or announcer.active():
                sfx.play_ok()
            text = tr("Richtig: {text}").format(text=display_text(self.current_char))
            spoken = tr("Richtig: {text}").format(text=announcer.spell(self.current_char))
            if not self.daily_minutes and latency is not None:
                # In der Tagesübung ohne Zahlen: bis zum nächsten Zeichen
                # bleibt keine Zeit zum Lesen.
                shown = f"{number(max(latency, 0), 2)} s"
                if self.icr_var.get():
                    shown += tr(", Limit {limit} s").format(limit=number(self.limit, 2))
                text += f"  ({shown})"
                spoken += f"  ({shown})"
            announcer.show(self.feedback_var, text, spoken)
            self.feedback_label.config(foreground=theme.OK)
        else:
            if self.sound_var.get() and not announcer.active():
                sfx.play_error()
            message = tr("Falsch: war {char}, du: {typed}")
            announcer.show(self.feedback_var,
                           message.format(char=display_text(self.current_char), typed=display_text(typed)),
                           message.format(char=announcer.spell(self.current_char), typed=announcer.spell(typed)))
            self.feedback_label.config(foreground=theme.ERROR)

        self._add_history(correct and not helped)
        if helped:
            announcer.say(tr("Erst nach Wiederholung: {char}.").format(char=announcer.spell(self.current_char)),
                          then=self._in_session(self._after_error, play_correction=False))
        elif correct:
            token = self.timeout_token
            self.root.after(FEEDBACK_MS, self._after_correction, token)
        else:
            announcer.say(tr("Falsch. {char}, nicht {typed}.").format(char=announcer.spell(self.current_char),
                                                                       typed=announcer.spell(typed)),
                          then=self._in_session(self._after_error))