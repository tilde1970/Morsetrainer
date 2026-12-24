"""Gemeinsame Basis für Trainingsmodi, die eine ganze Zeichenkette am
Stück senden ("Gruppen", "Wörter", "Rufzeichen"): die komplette Sequenz
wird hintereinander abgespielt und als Ganzes beantwortet.

Drei Eingabearten:
- Mitschreiben (Standard): das Eingabefeld ist schon offen, während der Ton
  läuft, so wie man es vom Einzelzeichen gewohnt ist. Die Latenz jedes
  Zeichens (Tonende bis Tastendruck) wird einzeln gemessen.
  Mit so vielen Zeichen wie gesendet ist die Antwort fertig; Enter braucht
  es nur, wenn man weniger hat (gilt auch für „Erst merken“).
- Erst merken: getippt wird erst nach dem Ton.
- Kopfhören: nichts tippen, nur im Kopf mitlesen, dann auflösen (Enter)
  und selbst bewerten (J = gewusst, N = nicht gewusst).

Ausgewertet wird per Alignment (core/align.py): ein ausgelassenes Zeichen
ist genau ein Fehler und verschiebt nicht alle folgenden. Die falschen
Stellen werden markiert, die gesendete Sequenz aber erst beim Aufgeben
gezeigt: Bei einem Fehler kommt dieselbe Sequenz noch einmal, und dann
soll sie gehört, nicht abgeschrieben werden. Nach der eingestellten Zahl
an Fehlversuchen wird die Lösung gezeigt und noch einmal vorgespielt.

Ehrliche Messwerte: In die Zeichenstatistik (und damit Gewichtung und
Gesamtstatistik) geht nur der erste Versuch ein; nach Wiederholen oder (ohne
Latenz je Zeichen) zu langsam zählen richtige Zeichen mit doppelter üblicher Latenz (höchstens 5 s). Für den Koch-Aufstieg
zählt ein erster Versuch nur, wenn die Sequenz nicht wiederholt wurde
(Leertaste) und die Antwort innerhalb des Zeitfensters kam (answer_limit);
zu viel Getipptes zählt als Fehler. Kopfhören beruht auf Selbstbewertung
und zählt weder für den Aufstieg noch für die Gesamtstatistik.

Wahlweise wächst das Tempo mit: beim ersten Versuch richtig +1 WPM, falsch
−3 WPM, richtig nur mit Wiederholen oder zu spät −1 WPM (der Rufz-Durchgang
rechnet wie RufzXP mit ±1), angewandt auf das
effektive Tempo nach der gemeinsamen Regel in core/tempo.py (erst die
Pausen, die Zeichen bleiben schnell; sie werden nie langsamer als
eingestellt, außer im Rufz-Durchgang). Es
lassen sich Bandbedingungen unterlegen (eingestellt zentral, siehe
widgets/band_settings.py). Mit „Tonhöhe und Tempo
variieren“ (gemeinsame Einstellung) klingt jede Sequenz etwas anders.

Optional mit fester Dauer: nach Ablauf wird die laufende Sequenz noch
beantwortet, dann automatisch gestoppt.

Subklassen implementieren `_generate_sequence()` (was gesendet wird) und
können `_build_extra_settings()`, `_validate_settings()`, `_setup_pickers()`,
`_log_charset()`, `_session_group_len()`, `_after_result()`, `_explain()`,
`settings()` und `restore_settings()` überschreiben."""
import statistics
import time
import tkinter as tk
from tkinter import ttk

import numpy as np

from morsetrainer.core import align, audio, band, koch, sfx, tempo
from morsetrainer.core.latency import copy_timing
from morsetrainer.core.pause_noise import PauseNoise
from morsetrainer.core.morse import (
    AUDIO_LATENCY, END_TEXT, MORSE_CODE, SAMPLE_RATE, START_TEXT, build_samples, build_text, char_gap_seconds,
    display_text, effective_wpm, silence, vary_voice, word_gap_extra_seconds,
)
from morsetrainer.core.stats import LATENCY_CAP_S, SessionStats
from morsetrainer.core.storage import is_key
from morsetrainer.core.weighting import CharPicker
from morsetrainer.modes.daily_support import DailyModeMixin
from morsetrainer.i18n import N_, number, tr
from morsetrainer.modes.counts import counts_text
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.band_settings import BandSettings, BandToggle, toggle_value
from morsetrainer.widgets.stats_widget import StatsPanel
from morsetrainer.widgets.ui_widgets import ScrollableFrame

# Nach so vielen Fehlversuchen kommt die Lösung (gesehen und gehört), dann
# die nächste Sequenz. Standard 1: Weiterkopieren wie im Funkbetrieb statt
# an einer Gruppe zu hängen; schwache Zeichen kommen über die Gewichtung
# ohnehin wieder. Mehr als GIVE_UP_RANGE[1] Anläufe hieße nur noch
# bestätigen statt erkennen.
DEFAULT_GIVE_UP = 1
GIVE_UP_RANGE = (1, 3)

COPY, MEMORIZE, HEAD = "copy", "memorize", "head"
INPUT_STYLES = ((COPY, N_("Mitschreiben")), (MEMORIZE, N_("Erst merken")), (HEAD, N_("Kopfhören")))
STYLE_HINTS = {
    COPY: N_("Schon während des Tons tippen; mit so vielen Zeichen wie gesendet ist die Antwort fertig. "
             "Die Rücktaste korrigiert, solange noch ein Zeichen fehlt."),
    MEMORIZE: N_("Erst zu Ende hören, danach tippen; mit so vielen Zeichen wie gesendet oder mit Enter ist die "
                 "Antwort fertig. Die Rücktaste korrigiert, solange noch ein Zeichen fehlt."),
    HEAD: N_("Nichts tippen, im Kopf mitlesen, dann mit Enter auflösen und selbst bewerten (J / N)."),
}

# Mitwachsendes Tempo: Schritte in WPM (Regel siehe core/tempo.py), je nach
# erstem Versuch. Falsch zählt dreifach, damit sich das Tempo bei etwa drei
# von vier richtigen Sequenzen einpendelt; richtig, aber nur mit Wiederholen
# oder zu spät, bremst leicht. Der Rufz-Durchgang rechnet wie RufzXP:
# TEMPO_STEP nach oben wie nach unten, unsauber richtig ändert nichts.
TEMPO_STEP = 1
TEMPO_STEP_WRONG = 3
TEMPO_STEP_UNCLEAN = 1

# Zeitfenster für eine Antwort, die für den Koch-Aufstieg zählt: ab dem
# Ende des Tons so viele Sekunden plus je Zeichen der Sequenz.
ANSWER_BASE_S = 1.5
ANSWER_PER_CHAR_S = 0.6


def answer_limit(length: int) -> float:
    """Sekunden nach Tonende, in denen eine Antwort als flüssig gilt."""
    return ANSWER_BASE_S + ANSWER_PER_CHAR_S * length


# Zweigeteiltes Zeitfenster (Wendungen): erkannt ist, was nach dem Ton
# rasch angefangen wird; danach Zeit zum Tippen je Zeichen. Bei langen
# Sequenzen misst ein einziges Fenster sonst vor allem das Tippen.
FIRST_KEY_S = 2.0

# Stufen aus band.PRESETS vom leichtesten zum schwersten (für das Schwächste
# im Durchgang, siehe _band_for_play).
BAND_ORDER = (None, *band.PRESETS)


def band_config(spec, freq=None) -> dict:
    """Bandbedingungen für die config-Zeile des gespeicherten Durchgangs: die erreichte
    Stufe (für das Diplom QRN-fest; "custom", wenn schwächer als die
    leichteste) und die Lautstärke; ohne Bandbedingungen band None."""
    if spec is None:
        return {"band": None}
    return {"band": band.preset_rank(spec, freq) or "custom", "band_gain": round(spec["gain"] * 100)}


def clean_input(text: str) -> str:
    """Nur die Morsezeichen aus `text`, in Großbuchstaben (Leerzeichen und
    Unbekanntes fallen weg)."""
    return "".join(ch for ch in text.upper() if ch in MORSE_CODE)


# So viele Sequenzen zeigt „Verlauf“ (gesendet = bzw. ≠ getippt).
HISTORY_LEN = 10


class SequenceModeFrame(DailyModeMixin):
    """Gemeinsame Grundlage der Reiter Gruppen, Wörter und Rufzeichen: eine
    Sequenz hören, dann eintippen (mitschreiben, erst merken oder im Kopf
    behalten und selbst bewerten), mit Wiederholen, Aufgeben, mitwachsendem
    Tempo und Bandbedingungen. Die Unterklassen liefern die Sequenzen und
    passen die Auswertung an (siehe „Überschreibbar durch Subklassen“)."""
    daily_keys = ("input_style", "adaptive_tempo", "band", "give_up")
    session_mode = "group"
    intro_text = ""
    # "VVV =" vor der ersten und "+" nach der letzten Sequenz senden.
    send_prosigns = False
    # Ergebnis zählt für den Aufstieg in die nächste Koch-Lektion.
    koch_progress = False
    default_style = COPY  # Eingabeart, solange nichts gespeichert ist
    # Zufallszeichen: darf Zeichen in der Lernkartei hochstufen (core/review.py).
    review_promotes = False
    # Klartext (Wörter): zählt nicht für die Zeichenstatistik (SessionStats).
    char_stats = True
    # Bekommt die gemeinsame Einstellung "Tonhöhe und Tempo variieren".
    uses_vary = True
    # Sekunden bis zur ersten Taste nach dem Ton (zweigeteiltes Zeitfenster,
    # siehe FIRST_KEY_S); None: ein Fenster für die ganze Antwort.
    first_key_limit = None
    # Bekommt die zentralen Bandbedingungen (widgets/band_settings.py).
    uses_band = True

    def __init__(self, parent, charset_var, wpm_var, freq_var, weighted_var, farnsworth_wpm, on_start, on_stop,
                 vary_var=None, band_settings=None):
        self.root = parent.winfo_toplevel()
        self.charset_var = charset_var
        self.wpm_var = wpm_var
        self.freq_var = freq_var
        self.weighted_var = weighted_var
        self.farnsworth_wpm = farnsworth_wpm  # callable -> effektive WPM oder None
        self.vary_var = vary_var
        self.band_settings = band_settings or BandSettings(self.root)
        self.on_start_cb = on_start
        self.on_stop_cb = on_stop

        self.running = False
        self.style = COPY
        self.waiting_for_input = False  # Antwort wird angenommen
        self.input_open = False         # Eingabefeld nimmt Tasten an
        self.submit_pending = False     # Enter kam, während der Ton noch lief
        self.revealed = False           # Kopfhören: Lösung aufgedeckt, Bewertung steht aus
        self.current_sequence = ""
        self.voice = (15, 600)          # (WPM, Hz) der aktuellen Sequenz
        self.history = []
        self.session_stats = None
        self.play_start_time = 0.0
        self.tone_starts = []  # hörbarer Beginn jedes Zeichens (time.time())
        self.tone_ends = []    # hörbares Ende jedes Zeichens
        self.key_times = []    # Zeitpunkt jedes Zeichens im Eingabefeld
        self.typed_so_far = ""
        self.replayed = False  # Sequenz in diesem Versuch mehrfach gehört
        self.enter_time = None  # Enter schon während des Tons gedrückt (time.time())
        self.tempo_fw = None     # effektives Tempo beim mitwachsenden Tempo (Farnsworth), None = aus
        self.attempts = 0      # Versuche für die aktuelle Sequenz
        self.first_try_correct = 0
        self.first_try_total = 0
        self.koch_result = None  # (Zeichensatz, richtig, gesamt) des letzten Durchgangs
        self.tempo = None        # mitwachsendes Zeichentempo, None = aus
        self.tempo_floor = None  # eingestelltes Zeichentempo: langsamer werden die Zeichen nicht
        self.tempo_clean = []    # effektive Tempi der beim ersten Versuch sauber richtigen Sequenzen
        self.tempo_best = None   # das höchste davon (Rufz-Durchgang)
        self.band = None         # BandConditions, None = ohne Störungen
        self.pause_noise = PauseNoise()  # Band leiser weiter in der Antwortpause
        self.band_tracked = False  # Durchgang begann mit Bandbedingungen
        self.band_pitch = None  # Tonhöhe beim Start, für die Einstufung
        self.repeat_pending = False
        self.play_token = 0  # zählt die Wiedergaben; nur das Ende der letzten gilt
        self.deadline = None   # time.time(), ab der keine neue Sequenz mehr kommt
        self.session_id = 0    # damit ein alter Timer keine neue Sitzung anzeigt

        self.scroller = ScrollableFrame(parent)
        self._build_widgets(self.scroller.inner)

    # --- Überschreibbar durch Subklassen -------------------------------
    def _build_extra_settings(self, parent):
        pass

    def _validate_settings(self) -> bool:
        return True

    def _setup_pickers(self, weighted: bool):
        """Wird nach dem Anlegen von self.session_stats aufgerufen, um die
        (ggf. gewichteten) CharPicker für _generate_sequence() zu erzeugen."""
        pass

    def _generate_sequence(self) -> str:
        raise NotImplementedError

    def _log_charset(self) -> str:
        return self.charset_var.get().upper()

    def _session_group_len(self):
        return None

    def _fixed_run(self) -> bool:
        """True für einen festen Durchgang (z. B. Rufz): ein Versuch je
        Sequenz, kein Wiederholen, Tempo wächst immer mit, keine Dauer,
        Lösung nur anzeigen statt nochmal vorspielen."""
        return False

    def _run_complete(self) -> bool:
        """Fester Durchgang zu Ende (vor der nächsten Sequenz geprüft)."""
        return False

    def _after_result(self, correct: bool, attempts: int):
        """Nach jeder Auswertung; `attempts` zählt die Versuche für diese
        Sequenz einschließlich des aktuellen."""
        pass

    def _latency_charset(self) -> str:
        """Zeichen, deren übliche Latenz den Maßstab für „unsicher“ gibt."""
        return self._log_charset()

    def _explain(self, sequence: str) -> str:
        """Zusatz zur Rückmeldung, z. B. die Bedeutung einer Abkürzung."""
        return ""

    def settings(self) -> dict:
        """Einstellungen zum Speichern in window_state.json."""
        data = {
            "input_style": self.style_var.get(),
            "adaptive_tempo": self.tempo_var.get(),
            "band": self.band_var.get(),
        }
        for key, var in (("duration", self.duration_var), ("give_up", self.give_up_var)):
            try:
                data[key] = var.get()
            except tk.TclError:
                pass
        return data

    def restore_settings(self, data: dict) -> None:
        """Gegenstück zu settings(); unbekannte oder kaputte Werte werden
        ignoriert."""
        if is_key(data.get("input_style"), dict(INPUT_STYLES)):
            self.style_var.set(data["input_style"])
        if isinstance(data.get("adaptive_tempo"), bool):
            self.tempo_var.set(data["adaptive_tempo"])
        if "band" in data and toggle_value(data["band"]) is not None:
            self.band_var.set(toggle_value(data["band"]))
        for key, var, limits in (("duration", self.duration_var, (0, 120)), ("give_up", self.give_up_var, GIVE_UP_RANGE)):
            value = data.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and limits[0] <= value <= limits[1]:
                var.set(value)

    def _style_chosen(self):
        """Eingabeart per Mausklick, Leertaste oder Pfeil gewählt: die Ansage sagt auch, was sie verlangt."""
        hint = STYLE_HINTS.get(self.style_var.get())
        if hint:
            announcer.say(tr(hint))

    def _show_style_hint(self):
        """Eine Zeile unter der Eingabeart: was die gewählte Art verlangt."""
        hint = STYLE_HINTS.get(self.style_var.get())
        self.style_hint_var.set(tr(hint) if hint else "")

    # --- Widgets --------------------------------------------------------
    def _build_widgets(self, parent):
        """Baut den Reiter: Erklärung, Einstellungen (dazu die eigenen der
        Unterklasse), Start, Ausgabe, Eingabezeile bzw. Kopfhör-Knöpfe, Verlauf und
        Statistik."""
        if self.intro_text:
            intro = theme.hint(parent, wrap=560)
            intro.pack(anchor="w", padx=10, pady=(8, 2))
            self.set_intro(intro, lambda: tr(self.intro_text))

        options = self.options_card = theme.card(parent, tr("Optionen dieser Übung"))
        self.counts_var = tk.StringVar(value="")
        self._build_extra_settings(options)

        style = ttk.Frame(options)
        style.pack(fill="x", pady=1)
        ttk.Label(style, text=tr("Eingabe:")).pack(side="left", padx=(0, 6))
        self.style_var = tk.StringVar(value=self.default_style)
        for value, label in INPUT_STYLES:
            button = ttk.Radiobutton(style, text=tr(label), value=value, variable=self.style_var,
                                     command=self._style_chosen)
            button.pack(side="left", padx=(0, 10))
            announcer.name(button, tr("Eingabe {name}").format(name=tr(label)))
        self.style_hint_var = tk.StringVar(value="")
        theme.hint(options, textvariable=self.style_hint_var, wrap=560).pack(anchor="w")
        self.style_var.trace_add("write", lambda *_: self._show_style_hint())
        self._show_style_hint()

        self.give_up_row = give_up = ttk.Frame(options)
        give_up.pack(fill="x", pady=1)
        ttk.Label(give_up, text=tr("Lösung zeigen nach")).pack(side="left", padx=(0, 4))
        self.give_up_var = tk.IntVar(value=DEFAULT_GIVE_UP)
        ttk.Spinbox(give_up, from_=GIVE_UP_RANGE[0], to=GIVE_UP_RANGE[1], textvariable=self.give_up_var,
                    width=3).pack(side="left")
        ttk.Label(give_up, text=tr("Fehlversuchen")).pack(side="left", padx=(4, 0))

        self.tempo_row = tempo_row = ttk.Frame(options)
        tempo_row.pack(fill="x", pady=1)
        self.tempo_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            tempo_row, text=tr("Tempo wächst mit (richtig +{up}, falsch −{down}, zu spät −{late} WPM)").format(
                up=TEMPO_STEP, down=TEMPO_STEP_WRONG, late=TEMPO_STEP_UNCLEAN),
            variable=self.tempo_var,
        ).pack(side="left")
        self.tempo_info_var = tk.StringVar(value="")
        theme.hint(tempo_row, textvariable=self.tempo_info_var).pack(side="left", padx=(8, 0))

        self.band_var = tk.BooleanVar(value=False)
        self.band_toggle = BandToggle(options, self.band_settings, self.band_var)

        duration = ttk.Frame(options)
        duration.pack(fill="x", pady=1)
        self.duration_fields = fields = ttk.Frame(duration)
        fields.pack(side="left")
        ttk.Label(fields, text=tr("Dauer:")).pack(side="left", padx=(0, 4))
        self.duration_var = tk.IntVar(value=5)
        ttk.Spinbox(fields, from_=0, to=120, textvariable=self.duration_var, width=4).pack(side="left")
        ttk.Label(fields, text=tr("Min.")).pack(side="left", padx=(4, 0))
        theme.hint(fields, text=tr("(0 = ohne Limit)")).pack(side="left", padx=(4, 0))
        self.sound_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(duration, text=tr("Quittungston"), variable=self.sound_var).pack(side="right")
        for variable in (self.style_var, self.band_var):
            variable.trace_add("write", lambda *_: self._update_option_rows())
        self._update_option_rows()
        self.counts_label = theme.counts_line(parent, self.counts_var)

        # Der Startknopf steht über den Optionen (sonst rutscht er aus dem Bild), und Tab
        # kommt auch zuerst dorthin.
        controls = ttk.Frame(parent)
        controls.pack(fill="x", padx=10, pady=(8, 0), before=options)
        controls.lower(options)
        self.start_button = ttk.Button(controls, text=tr("Start (F5)"), style="Accent.TButton", command=self.toggle_running)
        self.start_button.pack(side="left")
        self.repeat_button = ttk.Button(
            controls, text=tr("Wiederholen (Leertaste)"), command=self.repeat_sequence, state="disabled"
        )
        self.repeat_button.pack(side="left", padx=8)
        self.remaining_var = tk.StringVar(value="")
        theme.hint(controls, textvariable=self.remaining_var).pack(side="right")

        answer = ttk.Frame(parent)
        answer.pack(fill="x")
        self.status_var = tk.StringVar(value=tr("Bereit. Start mit F5."))
        ttk.Label(answer, textvariable=self.status_var, style="Status.TLabel", wraplength=560,
                  justify="center").pack(pady=(14, 6))

        # Eingabezeile; beim Kopfhören stattdessen die Knöpfe zum Auflösen
        # und Bewerten (siehe _show_answer_row).
        self.answer_area = ttk.Frame(answer)
        self.answer_area.pack(pady=4)
        self.entry_frame = ttk.Frame(self.answer_area)
        self.entry_frame.pack()
        self.input_var = tk.StringVar(value="")
        self.input_var.trace_add("write", self._on_input_change)
        self.entry = ttk.Entry(self.entry_frame, textvariable=self.input_var, width=18, state="disabled",
                               font=theme.MONO_LARGE, justify="center")
        self.entry.pack()
        self.entry.bind("<Return>", self.on_submit)
        announcer.name(self.entry, tr("Antwort"))
        # Ein Leerzeichen gehört nie zur Antwort, die Leertaste wiederholt.
        self.entry.bind("<space>", lambda e: (self.repeat_sequence(), "break")[1])
        theme.hint(self.entry_frame, text=tr("Enter bestätigt")).pack(pady=(2, 0))

        self.head_frame = ttk.Frame(self.answer_area)
        self.reveal_button = ttk.Button(self.head_frame, text=tr("Auflösen (Enter)"), command=self.reveal,
                                        state="disabled")
        self.reveal_button.pack(side="left", padx=4)
        self.known_button = ttk.Button(self.head_frame, text=tr("Gewusst (J)"), command=lambda: self.assess(True),
                                       state="disabled")
        self.known_button.pack(side="left", padx=4)
        self.unknown_button = ttk.Button(self.head_frame, text=tr("Nicht gewusst (N)"),
                                         command=lambda: self.assess(False), state="disabled")
        self.unknown_button.pack(side="left", padx=4)

        self.feedback_var = tk.StringVar(value="")
        result = ttk.Frame(answer)  # Rückmeldung und Gegenüberstellung: dorthin rollt der Reiter
        result.pack(fill="x")
        self.feedback_label = ttk.Label(
            result, textvariable=self.feedback_var, style="Feedback.TLabel", wraplength=560, justify="center"
        )
        self.feedback_label.pack(pady=(10, 2))
        # Gesendet / getippt / Markierung untereinander, daher Festbreitenschrift.
        self.diff_var = tk.StringVar(value="")
        ttk.Label(result, textvariable=self.diff_var, font=theme.MONO_LARGE, justify="left").pack(pady=(0, 8))

        history = self.history_card = theme.card(parent, tr("Verlauf (letzte {n})").format(n=HISTORY_LEN))
        self.history_var = tk.StringVar(value="")
        ttk.Label(history, textvariable=self.history_var, font=theme.MONO, wraplength=540).pack(anchor="w")
        # Bei jeder neuen Rückmeldung: Antwortfeld, Rückmeldung und Verlauf zusammen im Blick, wenn sie
        # in den sichtbaren Teil passen, sonst Rückmeldung und Verlauf, sonst die Rückmeldung allein.
        self.result_card = result
        self.feedback_var.trace_add("write", lambda *_: self.root.after_idle(self._show_answer_area))

        self.stats_panel = StatsPanel(parent)
        theme.place_above(options, answer, history)  # Status, Eingabe, Lösung, Verlauf über den Optionen
        self.hold_result = theme.pack_when_filled(result, self.feedback_var, self.diff_var,
                                                  keep=lambda: self.running)

    def _fixed_options(self) -> bool:
        """True, wenn ein fester Durchgang (siehe _fixed_run) eingestellt ist."""
        return False

    def _update_option_rows(self):
        """Zeigt nur die Optionen, die wirken: „Lösung zeigen nach“ nicht beim
        Kopfhören (die Lösung steht schon da); im festen Durchgang weder das
        noch „Tempo wächst mit“ (immer an) noch die Dauer."""
        fixed = self._fixed_options()
        for widget in (self.give_up_row, self.tempo_row, self.duration_fields):
            widget.pack_forget()
        if not fixed and self.style_var.get() != HEAD:
            self.give_up_row.pack(fill="x", pady=1, before=self.band_toggle.frame)
        if not fixed:
            self.tempo_row.pack(fill="x", pady=1, before=self.band_toggle.frame)
            self.duration_fields.pack(side="left")
        self._update_counts()

    def _update_counts(self):
        """Sagt über den Optionen, wofür ein Durchgang zählt. Selbst Bewertetes
        (Kopfhören) zählt nur als Übungszeit."""
        self.counts_var.set(counts_text() if self.style_var.get() == HEAD else self._counts())

    def _counts(self) -> str:
        return counts_text(awards=True)

    def _show_answer_row(self):
        if self.style == HEAD:
            self.entry_frame.pack_forget()
            self.head_frame.pack()
        else:
            self.head_frame.pack_forget()
            self.entry_frame.pack()

    def _set_head_buttons(self, reveal=False, assess=False):
        self.reveal_button.config(state="normal" if reveal else "disabled")
        for button in (self.known_button, self.unknown_button):
            button.config(state="normal" if assess else "disabled")

    # --- Ablauf -----------------------------------------------------------
    def _later(self, ms: int, callback, *args):
        """root.after, das nach Stop oder Neustart nicht mehr feuert."""
        session_id = self.session_id

        def run():
            if self.running and session_id == self.session_id:
                callback(*args)
        self.root.after(ms, run)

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
        """Prüft die Einstellungen und beginnt einen Durchgang (mit „VVV =“, wo
        send_prosigns gesetzt ist); er endet nach der Dauer oder der festen Zahl
        von Sequenzen."""
        if not self._validate_settings():
            return
        try:
            minutes = 0 if self._fixed_options() else self.duration_var.get()  # sonst ausgeblendet
            wpm, freq = self.wpm_var.get(), self.freq_var.get()
        except tk.TclError:
            self.option_problem(tr("Ungültige Dauer, Geschwindigkeit oder Tonhöhe!"))
            return
        if minutes < 0:
            self.option_problem(tr("Ungültige Dauer!"))
            return
        self.deadline = time.time() + minutes * 60 if minutes and not self._fixed_run() else None
        if self.daily_minutes and not self._fixed_run():
            self.deadline = self._daily_deadline()
        self.session_id += 1
        self.running = True
        self.hold_result()
        self.band_toggle.set_locked(True)
        self.style = self.style_var.get()
        self._show_answer_row()
        self.repeat_pending = False
        self.revealed = False
        self.split_told = False  # zweigeteiltes Zeitfenster schon angesagt?
        self.first_try_correct = self.first_try_total = 0
        self._count_streak()
        self.koch_result = None
        self.tempo, self.tempo_fw = None, None
        if self.tempo_var.get() or self._fixed_run():
            self.tempo, self.tempo_fw = wpm, self.farnsworth_wpm()
        self.tempo_best, self.tempo_clean = None, []
        self.tempo_floor = None if self._fixed_run() else wpm
        self._show_tempo()
        spec = self.band_settings.spec() if self.band_var.get() else None
        # Das Schwächste im Durchgang (Schalter und Einstellung bleiben
        # bedienbar), damit das Diplom QRN-fest nicht mit heruntergedrehten
        # Störungen geht.
        self.band_tracked = spec is not None
        self.band_gain_min = round(spec["gain"] * 100) if spec else 0
        self.band_pitch = freq  # eingestellte Tonhöhe: Einstufung ohne „Tonhöhe variieren“
        self.band_rank_min = band.preset_rank(spec, freq)
        self.band = None
        self._band_for_play(freq)
        self.start_button.config(text=tr("Stop (F5)"))
        self.show_options_for_run(True)
        self.repeat_button.config(state="normal")
        self.feedback_var.set("")
        self.diff_var.set("")
        self.session_stats = SessionStats(
            self.session_mode, self._log_charset(), wpm, freq,
            group_len=self._session_group_len(), farnsworth_wpm=self.farnsworth_wpm(),
            self_assessed=self.style == HEAD, in_history=not self._fixed_run(),
            # Unter Bandbedingungen geht manches Zeichen im Rauschen oder
            # QSB-Loch unter; das sagt nichts darüber, ob man es kann.
            review_promote=self.review_promotes, char_stats=self.char_stats and spec is None,
            config_extra=self._config_extra(spec, freq),
        )
        self._setup_pickers(self.weighted_var.get())
        # Latenz für richtig, aber unsicher (siehe on_submit): doppelt so lang
        # wie üblich, höchstens LATENCY_CAP_S; ohne Messwerte die Obergrenze.
        median = CharPicker(self._latency_charset(), weighted=True).median_latency()
        self.unsure_latency = min(2 * median, LATENCY_CAP_S) if median else LATENCY_CAP_S
        self.history = []
        self.history_var.set("")
        self.stats_panel.reset()
        self.on_start_cb()
        self._update_remaining(self.session_id)
        if self.send_prosigns:
            self._play_intro()
        else:
            self.next_sequence()

    def _config_extra(self, spec, freq: float) -> dict:
        """Bedingungen des Durchgangs für seine gespeicherte config-Zeile."""
        return {"lesson": koch.lesson_of(self.charset_var.get().strip().upper()),
                **band_config(spec, freq), "adaptive_tempo": self.tempo is not None and not self._fixed_run(),
                **self._daily_config()}

    def _band_for_play(self, freq):
        """Bandbedingungen für die nächste Wiedergabe: Schalter und zentrale
        Einstellung gelten auch mitten im Durchgang. Merkt sich das Schwächste
        davon (Stufe, Lautstärke) für das Diplom."""
        spec = self.band_settings.spec() if self.band_var.get() else None
        if spec is None:
            self.band = None
        else:
            if self.band is None:
                self.band = band.BandConditions(1)
            band.apply_spec(self.band, spec)
            # QRM-Abstand zur eingestellten Tonhöhe, nicht zur verstimmten
            # („Tonhöhe variieren“): Der Nachbar bleibt, wo er ist.
            self.band.prepare(freq, qrm_freq=getattr(self, "_last_freq", freq))
        if self.band_tracked:
            self.band_gain_min = min(self.band_gain_min, round(spec["gain"] * 100) if spec else 0)
            rank = band.preset_rank(spec, self.band_pitch)
            self.band_rank_min = min(self.band_rank_min, rank, key=BAND_ORDER.index)
        return self.band

    def _with_band(self, samples):
        """Bandbedingungen auch unter Anfangs- und Schlusszeichen, damit die
        Störungen von Anfang an da sind und nicht erst mit der ersten Sequenz."""
        if self._band_for_play(self._audio_settings()[1]) is None:
            return samples
        return band.apply_preset(self.band, samples)[0]

    def _play_intro(self):
        """Sendet START_TEXT plus Wortpause, danach die erste Sequenz.
        Wird nicht ausgewertet."""
        wpm, freq = self._audio_settings()
        samples = self._with_band(build_text(START_TEXT + " ", wpm, freq, self.farnsworth_wpm()))
        self.status_var.set(tr("Achtung: {text}").format(text=START_TEXT))
        if not self._play(samples):
            return
        dur_ms = int((len(samples) / SAMPLE_RATE + AUDIO_LATENCY) * 1000)
        self._later(dur_ms, self.next_sequence)

    def stop(self):
        """Beendet den Durchgang (mit „+“, wo send_prosigns gesetzt ist), speichert
        die Statistik und gibt die Reiter frei."""
        self.running = False
        self.hold_result()
        self.band_toggle.set_locked(False)
        self.waiting_for_input = False
        self.submit_pending = False
        self.start_button.config(text=tr("Start (F5)"))
        self.show_options_for_run(False)
        self.repeat_button.config(state="disabled")
        self._set_input_open(False)
        self._set_head_buttons()
        audio.stop()
        self.pause_noise.close()
        if self.send_prosigns:
            wpm, freq = self._audio_settings()
            audio.play_quietly(self._with_band(build_text(END_TEXT, wpm, freq)))
        self.last_result = None
        self._finalize_session()
        self.status_var.set(self._stopped_text())
        self.remaining_var.set("")
        if self.tempo is not None:
            reached = self._tempo_reached()
            value = tr("{wpm} WPM effektiv").format(wpm=reached) if reached else "–"
            text = tr("Bestwert {best}, zuletzt {tempo}") if self._fixed_run() else tr("Mittel {best}, zuletzt {tempo}")
            self.tempo_info_var.set(text.format(best=value, tempo=tempo.label(self.tempo, self.tempo_fw)))
        self.on_stop_cb()

    def _time_up(self) -> bool:
        return self.deadline is not None and time.time() >= self.deadline

    def _update_remaining(self, session_id):
        if not self.running or session_id != self.session_id or self.deadline is None:
            return
        remaining = max(int(self.deadline - time.time()), 0)
        if remaining:
            self.remaining_var.set(tr("Restzeit {time}").format(time=f"{remaining // 60}:{remaining % 60:02d}"))
        else:
            self.remaining_var.set(tr("Zeit abgelaufen – letzte Eingabe noch"))
        self.root.after(1000, self._update_remaining, session_id)

    def _finalize_session(self):
        """Schließt die Statistik des Durchgangs ab: Ergebnis für den Koch-Aufstieg,
        erreichtes Tempo, schwächste Bandbedingungen und Erstversuchs-Zahlen in die
        Zusammenfassung, dann speichern und anzeigen."""
        if self.session_stats is None:
            return
        if self.koch_progress and self.first_try_total and not self.session_stats.self_assessed:
            self.koch_result = (getattr(self, "charset", ""), self.first_try_correct, self.first_try_total)
        extra = {}
        if self.tempo is not None:
            extra = {"wpm_effective_reached": self._tempo_reached(),
                     "wpm_effective_end": tempo.effective(self.tempo, self.tempo_fw)}
        if self.band_tracked:
            extra.update(band_gain_min=self.band_gain_min, band_min=self.band_rank_min)
        if not self.session_stats.self_assessed:
            # Erster Versuch, flüssig (ohne Wiederholen, im Zeitfenster): Grundlage
            # für Lektion, Tagesübung und Diplome.
            extra.update(first_try_correct=self.first_try_correct, first_try_total=self.first_try_total)
        path = self.session_stats.finalize(extra)
        self._remember_result(self.session_stats, self.session_stats.summary(),
                              **{k: v for k, v in extra.items() if k.startswith("first_try")})
        self.stats_panel.show_saved(path, self.session_stats.log_error)
        if self.session_stats.self_assessed and path is not None:
            self.stats_panel.save_var.set(
                self.stats_panel.save_var.get() + tr(" – selbst bewertet, zählt nicht für Gesamtstatistik und Lektion")
            )
        self.session_stats = None

    def on_close(self):
        """Programmende: laufenden Durchgang abschließen und speichern."""
        self._finalize_session()

    def _show_answer_area(self, entry_only: bool = False):
        """Ins Bild rollen: Antwortfeld mit Verlauf (passt beides hinein), sonst, nach einer
        Rückmeldung, Rückmeldung mit Verlauf, sonst die Rückmeldung bzw. das Antwortfeld."""
        try:
            if entry_only or not self.result_card.winfo_manager():  # noch keine Rückmeldung
                self.scroller.show_fit((self.entry, self.history_card), (self.entry, self.entry))
            else:
                self.scroller.show_fit((self.entry, self.history_card), (self.result_card, self.history_card),
                                       (self.result_card, self.result_card))
        except tk.TclError:  # Fenster schon zerstört
            pass

    def _set_input_open(self, is_open: bool):
        self.input_open = is_open
        self.entry.config(state="normal" if is_open else "disabled")
        if is_open:
            self.entry.focus_set()
            # Erst nach den Fokusereignissen (sie rollen allein zum Feld), damit unser Bereich zuletzt gilt.
            self.root.after_idle(self._show_answer_area, True)

    def _on_input_change(self, *_):
        """Merkt sich, wann jedes Zeichen im Eingabefeld dazukam. Bei
        Korrekturen behalten die unveränderten Zeichen davor ihre Zeit."""
        typed = clean_input(self.input_var.get())
        keep = 0
        while keep < min(len(typed), len(self.typed_so_far)) and typed[keep] == self.typed_so_far[keep]:
            keep += 1
        now = time.time()
        self.key_times = self.key_times[:keep] + [now] * (len(typed) - keep)
        self.typed_so_far = typed
        # So viele Zeichen wie gesendet: fertig, ohne Enter (während des Tons
        # wie ein vorzeitiges Enter), wie im Netzwerk-Reiter. Nach der Trace,
        # nicht mittendrin.
        if (self.running and self.input_open and self.style != HEAD and len(typed) > keep
                and len(typed) >= len(self._target())):
            self._later(0, self._auto_submit)

    def _auto_submit(self):
        if (self.running and self.input_open and not self.submit_pending
                and len(clean_input(self.input_var.get())) >= len(self._target())):
            self.on_submit()

    def _target(self) -> str:
        """Was getippt werden soll: die Sequenz ohne Leerzeichen (Wendungen
        werden mit Wortabstand gesendet, getippt zählt nur das Zeichen)."""
        return self.current_sequence.replace(" ", "")

    def _too_slow(self, answer_time: float, length: int) -> bool:
        """Kam die Antwort außerhalb des Zeitfensters? Ein Fenster ab Tonende
        (answer_limit) oder, mit first_key_limit, zweigeteilt: erste Taste
        rechtzeitig, dann ANSWER_PER_CHAR_S je Zeichen zum Tippen."""
        if not self.tone_ends:
            return False
        end = self.tone_ends[-1]
        if self.first_key_limit is None:
            return answer_time - end > answer_limit(length)
        first = self.key_times[0] if self.key_times else answer_time
        return first - end > self.first_key_limit or answer_time - max(first, end) > ANSWER_PER_CHAR_S * length

    def _limit_text(self) -> str:
        """Zeitfenster für die Statuszeile, etwa „zügig: 4,5 s“."""
        length = len(self._target())
        if self.first_key_limit is None:
            return tr("zügig: {limit} s").format(limit=number(answer_limit(length), 1))
        return tr("zügig: in {first} s anfangen, dann {typing} s zum Tippen").format(
            first=number(self.first_key_limit, 0), typing=number(ANSWER_PER_CHAR_S * length, 0))

    def _next_after_announcement(self):
        self.next_waiting = False
        self.next_sequence(waited=True)

    def next_sequence(self, waited=False):
        """Nächste Sequenz erzeugen und vorspielen; ist die Zeit um oder die feste
        Anzahl erreicht, endet der Durchgang. Läuft gerade eine Ansage (F11,
        Hinweis), kommt die Sequenz erst danach."""
        if not self.running:
            return
        if not waited and announcer.speaking():
            # Nur ein Warten zugleich: F5 Stop und Start während der Ansage
            # gäben sonst zwei Abläufe nebeneinander.
            if not self.next_waiting:
                self.next_waiting = True
                announcer.when_quiet(self._next_after_announcement)
            return
        if self._time_up():
            self.stop()
            self.status_var.set(tr("Zeit abgelaufen – Durchgang ausgewertet."))
            return
        if self._run_complete():
            self.stop()
            return
        self.waiting_for_input = False
        self.submit_pending = False
        self.revealed = False
        was_repeat = self.repeat_pending
        if not was_repeat:
            self.current_sequence = self._generate_sequence()
            self.attempts = 0
            self.voice = self._pick_voice()
            # Bei einer Wiederholung bleibt die Markierung der Fehler stehen.
            self.feedback_var.set("")
            self.diff_var.set("")
        self.repeat_pending = False
        self.replayed = False
        self.enter_time = None
        self.input_var.set("")
        self.status_var.set(tr("Höre zu… (Wiederholung)") if was_repeat else tr("Höre zu…"))
        if self.first_key_limit is not None and not self.split_told and announcer.active():
            # Einmal je Durchgang sagen, wie das zweigeteilte Fenster zählt; es
            # stünde sonst nur in der Statuszeile. Der Ton kommt erst danach.
            self.split_told = True
            sequence = self.current_sequence
            announcer.say(self._split_rule(),
                          then=lambda: self.running and self.current_sequence == sequence and self.play_current())
            return
        self.play_current()

    def _split_rule(self) -> str:
        """Ansage zum zweigeteilten Zeitfenster."""
        return tr("Zügig heißt hier: in {first} Sekunden anfangen, dann {typing} Sekunden je Zeichen zum Tippen.").format(
            first=number(self.first_key_limit, 0), typing=number(ANSWER_PER_CHAR_S, 1))

    def _audio_settings(self):
        # Falls das WPM-/Tonhöhe-Feld gerade mitten im Bearbeiten ist (z. B.
        # Feld geleert, um eine neue Zahl einzutippen), ist der Wert kurzzeitig
        # ungültig; dann den zuletzt bekannten Wert weiterverwenden statt
        # abzustürzen.
        """(WpM, Tonhöhe) aus der Kopfleiste; ist ein Feld gerade ungültig, der
        zuletzt bekannte Wert."""
        try:
            wpm = self.wpm_var.get()
        except tk.TclError:
            wpm = getattr(self, "_last_wpm", 15)
        try:
            freq = self.freq_var.get()
        except tk.TclError:
            freq = getattr(self, "_last_freq", 600)
        self._last_wpm, self._last_freq = wpm, freq
        return wpm, freq

    def _pick_voice(self):
        """Tempo und Tonhöhe für eine neue Sequenz; Wiederholungen behalten sie."""
        wpm, freq = self._audio_settings()
        if self.tempo is not None:
            wpm = self.tempo
        if self.vary_var is not None and self.vary_var.get():
            wpm, freq = vary_voice(wpm, freq)
        return wpm, freq

    def _show_tempo(self):
        if self.tempo is None:
            self.tempo_info_var.set("")
        else:
            self.tempo_info_var.set(tr("aktuell {tempo}").format(tempo=tempo.label(self.tempo, self.tempo_fw)))

    def _update_tempo(self, correct: bool, attempts: int, clean: bool = True):
        """Nur der erste Versuch zählt: ein Fehler bei der Wiederholung
        derselben Sequenz bremst nicht noch einmal. `clean`: ohne Wiederholen
        und im Zeitfenster."""
        if self.tempo is None or attempts != 1:
            return
        if correct and clean:
            reached = tempo.effective(self.tempo, self.tempo_fw)
            self.tempo_clean.append(reached)
            self.tempo_best = max(self.tempo_best or 0, reached)
            delta = TEMPO_STEP
        elif self._fixed_run():
            delta = 0 if correct else -TEMPO_STEP
        else:
            delta = -TEMPO_STEP_UNCLEAN if correct else -TEMPO_STEP_WRONG
        if delta:
            self.tempo, self.tempo_fw = tempo.step(self.tempo, self.tempo_fw, delta, floor=self.tempo_floor)
        self._show_tempo()

    def _tempo_reached(self):
        """Erreichtes effektives Tempo für Verlauf und Diplome: der Median der
        sauber gehörten Sequenzen, im Rufz-Durchgang der Bestwert; None ohne
        saubere Sequenz."""
        if self._fixed_run() or not self.tempo_clean:
            return self.tempo_best
        return statistics.median_low(self.tempo_clean)

    def _farnsworth(self):
        """Effektives Tempo für die Pausen: beim mitwachsenden Tempo dessen
        eigenes (solange langsamer als die Zeichen), sonst die gemeinsame
        Einstellung."""
        if self.tempo is not None:
            fw = self.tempo_fw
            return fw if fw is not None and fw < self.voice[0] else None
        return self.farnsworth_wpm()

    def play_current(self, listen_only=False, on_done=None):
        """Spielt die aktuelle Sequenz. Beim Mitschreiben ist die Eingabe
        dabei schon offen, außer bei `listen_only` (Lösung vorspielen): die
        kommt ohne Bandbedingungen, damit Klang und Lösung sicher
        zusammenfinden und nicht in einem QSB-Loch untergehen."""
        wpm, freq = self.voice
        # Farnsworth streckt nur die Pausen zwischen den Zeichen; nach dem
        # letzten Zeichen bleibt die normale Pause, damit die Eingabe nicht
        # unnötig spät freigegeben wird.
        fw = self._farnsworth()
        last = len(self.current_sequence) - 1
        conditions = None if listen_only else self._band_for_play(freq)
        chirp = conditions.chirp_for(0) if conditions is not None else None
        parts = [
            silence(word_gap_extra_seconds(wpm, fw)) if ch == " "
            else build_samples(ch, wpm, freq, fw if i < last else None, chirp)
            for i, ch in enumerate(self.current_sequence)
        ]
        samples = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
        lead = 0.0
        if conditions is not None:
            samples, lead = band.apply_preset(conditions, samples)
        # Hörbar wird der Ton erst nach der Ausgabelatenz; ab dann zählt die
        # Reaktionszeit, und erst danach ist er zu Ende.
        self.play_start_time = time.time() + AUDIO_LATENCY
        self.tone_starts, self.tone_ends = [], []
        offset = self.play_start_time + lead
        for i, (ch, part) in enumerate(zip(self.current_sequence, parts)):
            if ch == " ":  # Wortabstand: kein Zeichen, nur Zeit
                offset += len(part) / SAMPLE_RATE
                continue
            self.tone_starts.append(offset)
            offset += len(part) / SAMPLE_RATE
            self.tone_ends.append(offset - char_gap_seconds(wpm, fw if i < last else None))
        if not self._play(samples):
            return
        self.pause_noise.fade_out()
        if conditions is not None and self.band_settings.pause_var.get():
            # Danach läuft das Band leiser weiter, übergeblendet mit dem
            # Ausklang der Sequenz.
            self.pause_noise.start(conditions, len(samples) / SAMPLE_RATE - band.PRESET_FADE_SECONDS)
        self._set_input_open(self.style == COPY and not listen_only)
        if self.style == HEAD:
            # Tasten (Enter, J, N) sollen beim Fenster ankommen, nicht im Eingabefeld.
            self.root.focus_set()
            self._set_head_buttons()
        dur_ms = int(len(samples) / SAMPLE_RATE * 1000) + 150 + int(AUDIO_LATENCY * 1000)
        # Ein neues Abspielen (Wiederholen mitten im Ton) macht das Ende des
        # alten ungültig, sonst würde die Antwort schon im Ton gewertet.
        self.play_token += 1
        token = self.play_token
        self._later(dur_ms, lambda: token == self.play_token and (on_done or self.on_playback_done)())

    def _play(self, samples) -> bool:
        """Spielt `samples`; scheitert die Tonausgabe, endet der Durchgang
        mit der Fehlermeldung."""
        try:
            audio.play(samples)
        except audio.AudioError as exc:
            self.daily_audio_failed(exc)
            self.stop()
            announcer.problem(self.status_var, str(exc))
            return False
        return True

    def on_playback_done(self):
        """Ton zu Ende: Eingabe öffnen (beim Kopfhören die Knöpfe zum Auflösen bzw.
        Bewerten) und ein schon gedrücktes Enter jetzt werten."""
        self.waiting_for_input = True
        if self.style == HEAD:
            # Nach dem Auflösen noch einmal gehört: weiter mit der Bewertung.
            self._set_head_buttons(reveal=not self.revealed, assess=self.revealed)
            self.status_var.set(tr("Gewusst? J oder N") if self.revealed else tr("Erkannt? Enter löst auf."))
            return
        self._set_input_open(True)
        if self.submit_pending:
            self.submit_pending = False
            self.on_submit()
        elif self.attempts == 0 and not self.replayed:
            # Gewertet wird nur eine zügige Antwort; das soll man wissen.
            if self.koch_progress:
                limit = number(answer_limit(len(self._target())), 1)
                self.status_var.set(tr("Deine Eingabe? (für die Lektion zügig: {limit} s)").format(limit=limit))
            else:
                self.status_var.set(tr("Deine Eingabe? ({limit})").format(limit=self._limit_text()))
        else:
            self.status_var.set(tr("Deine Eingabe?"))

    def repeat_sequence(self):
        # Während die Lösung vorgespielt wird oder die Rückmeldung steht, ist
        # die Eingabe zu; dann gibt es auch nichts zu wiederholen. Im festen
        # Durchgang gibt es wie im Contest kein „nochmal“.
        """Leertaste: die aktuelle Sequenz noch einmal (nicht im festen Durchgang,
        nicht während Lösung oder Rückmeldung)."""
        if self._fixed_run():
            return
        if self.running and self.current_sequence and (self.input_open or self.waiting_for_input):
            self.waiting_for_input = False
            self.submit_pending = False
            self.enter_time = None
            self.replayed = True
            self.status_var.set(tr("Höre zu… (Wiederholung)"))
            self.play_current()

    def _char_timing(self, index: int, typed_index):
        """(Zeit ab Tonbeginn, Latenz oder None) für das gesendete Zeichen an
        `index`. Die Latenz ist nur beim Mitschreiben ohne Wiederholung
        eindeutig (siehe core/latency); sonst wird die Gesamtzeit gleichmäßig
        verteilt."""
        if (
            typed_index is not None and self.style == COPY and not self.replayed
            and typed_index < len(self.key_times)
        ):
            timing = copy_timing(index, typed_index, self.key_times, self.tone_starts, self.tone_ends)
            if timing is not None:
                return timing
        elapsed = max(time.time() - self.play_start_time, 0.001)
        return elapsed / max(len(self._target()), 1), None

    def on_submit(self, _event=None):
        """Enter im Eingabefeld: die Antwort werten (während des Tons erst nach
        dessen Ende); richtig, falsch oder nach zu vielen Versuchen die Lösung."""
        if not self.running or self.style == HEAD:
            return
        if not self.waiting_for_input:
            if self.input_open:
                # Beim Mitschreiben vorzeitig Enter gedrückt: nach dem Ton werten.
                self.submit_pending = True
                self.enter_time = time.time()
                self.status_var.set(tr("Wird nach dem Ton ausgewertet…"))
            return
        answer_time = self.enter_time or time.time()
        typed = clean_input(self.input_var.get())
        self.waiting_for_input = False
        self._set_input_open(False)

        sent = self._target()
        results = align.char_results(sent, typed)
        slow = self._too_slow(answer_time, len(sent))
        # Nur der erste Versuch geht in die Zeichenstatistik; bei der
        # Wiederholung ist die Sequenz schon bekannt. Erst nach dem Wiederholen
        # (Leertaste) erkannt zählt wie bei Einzelzeichen als nicht erkannt.
        # Ohne Latenz je Zeichen zu langsam ist ein richtiges Zeichen richtig,
        # aber nicht flüssig: es bekommt die doppelte übliche Latenz, damit die
        # Gewichtung es öfter bringt, ohne die Trefferquote zu drücken.
        if self.attempts == 0:
            unsure = slow and self.style != COPY
            swapped = align.swapped_results(sent, typed)  # mit dem Nachbarn vertauscht: keine Verwechslung
            for index, (expected, got, typed_index) in enumerate(results):
                reaction_time, latency = self._char_timing(index, typed_index)
                measured_wpm = effective_wpm(expected, reaction_time, self.voice[0])
                if self.replayed and got == expected:
                    self.session_stats.record_char(expected, "", False, reaction_time, measured_wpm, cause="replay")
                    continue
                assumed = unsure and got == expected
                if assumed:
                    latency = self.unsure_latency
                self.session_stats.record_char(
                    expected, got, got == expected, reaction_time, measured_wpm, latency=latency, assumed=assumed,
                    cause="swap" if index in swapped else None
                )
        hits = sum(1 for expected, got, _ in results if got == expected)
        correct_chars = max(hits - align.extra_count(sent, typed), 0)
        self._finish_attempt(typed, typed == sent, correct_chars, slow=slow)

    def reveal(self):
        """Kopfhören: Lösung aufdecken, danach bewerten."""
        if not self.running or self.style != HEAD or not self.waiting_for_input or self.revealed:
            return
        self.revealed = True
        explanation = self._explain(self.current_sequence)
        extra = f"\n{explanation}" if explanation else ""
        announcer.show(self.feedback_var, display_text(self.current_sequence) + extra,
                       announcer.spell(self.current_sequence) + extra)
        self.feedback_label.config(foreground="")
        self.status_var.set(tr("Gewusst? J oder N"))
        self._set_head_buttons(assess=True)
        self._quiet_for_announcement()
        announcer.say(tr("Lösung: {text}. Gewusst? J oder N.").format(text=announcer.spell(self.current_sequence)))

    def assess(self, known: bool):
        """Kopfhören: eigene Bewertung. Nicht gewusst zählt jedes Zeichen als
        verpasst (es gibt keine Eingabe, die zeigen würde, welches)."""
        if not self.running or not self.revealed:
            return
        self.revealed = False
        self.waiting_for_input = False
        self._set_head_buttons()
        sent = self._target()
        reaction_time = max(time.time() - self.play_start_time, 0.001) / max(len(sent), 1)
        for ch in sent:
            self.session_stats.record_char(
                ch, ch if known else "", known, reaction_time, effective_wpm(ch, reaction_time, self.voice[0])
            )
        self._finish_attempt(sent if known else "", known, len(sent) if known else 0, head=True)

    def _finish_attempt(self, typed: str, all_correct: bool, correct_chars: int, head=False, slow=False):
        """Gemeinsamer Abschluss eines Versuchs: Statistik, Anpassungen,
        Rückmeldung und was als Nächstes kommt."""
        sent = self._target()
        shown = self.current_sequence  # mit Wortabständen, zum Zeigen und Ansagen
        # Für den Koch-Aufstieg zählt nur ein flüssiger erster Versuch: ohne
        # Wiederholen, im Zeitfenster; Kopfhören (Selbstbewertung) gar nicht.
        clean = self.attempts == 0 and not self.replayed and not slow
        self.session_stats.record_group(
            sent, typed, wpm=self.tempo if self.tempo is None else tempo.effective(self.tempo, self.tempo_fw),
            first=None if head else clean and all_correct
        )
        self.attempts += 1
        if self.attempts == 1 and not head:
            self.first_try_total += len(sent)
            if clean:
                self.first_try_correct += correct_chars
            self._count_streak(clean and all_correct)
        try:
            give_up_after = min(max(self.give_up_var.get(), GIVE_UP_RANGE[0]), GIVE_UP_RANGE[1])
        except tk.TclError:
            give_up_after = DEFAULT_GIVE_UP
        # Beim Kopfhören gibt es keinen zweiten Versuch: die Lösung ist schon zu sehen.
        give_up = not all_correct and (head or self._fixed_run() or give_up_after <= self.attempts)
        self.repeat_pending = not all_correct and not give_up
        # Richtig, aber nur mit Wiederholen oder zu langsam, zählt für Länge und
        # Tempo wie richtig erst im zweiten Versuch (kein Aufstieg).
        rated_attempts = self.attempts if clean or not all_correct else max(self.attempts, 2)
        self._after_result(all_correct, rated_attempts)
        self._update_tempo(all_correct, self.attempts, clean)

        explanation = self._explain(shown)
        speaking = announcer.active()  # die Ansage ersetzt den Quittungston
        if head:
            spoken = ""  # die Lösung wurde schon beim Aufdecken angesagt
        elif all_correct:
            spoken = tr("Richtig, aber zu langsam.") if slow else tr("Richtig.")
        elif give_up:
            spoken = tr("Falsch. Gesendet: {sent}. Getippt: {typed}.").format(sent=announcer.spell(shown),
                                                                             typed=announcer.spell(typed))
        else:
            spoken = tr("Falsch. Hör noch einmal hin.")
        if all_correct:
            if self.sound_var.get() and not speaking:
                sfx.play_ok()
            note = ""
            if self._fixed_run():
                if slow:
                    note = "\n" + tr("(zu langsam – keine Punkte)")
            elif not self.koch_progress:
                # Zählt nicht für die Lektion, aber Tempo und Gewichtung merken es.
                if slow and self.attempts == 1:
                    note = "\n" + (tr("(zu langsam – Tempo sinkt)") if self.tempo is not None else tr("(zu langsam)"))
                elif self.replayed and self.attempts == 1 and self.tempo is not None:
                    note = "\n" + tr("(mit Wiederholen – Tempo sinkt)")
            elif slow and self.attempts == 1:
                note = "\n" + tr("(zu langsam – zählt nicht für die Lektion)")
            elif self.replayed and self.attempts == 1:
                note = "\n" + tr("(mit Wiederholen – zählt nicht für die Lektion)")
            extra = (f"\n{explanation}" if explanation else "") + note
            announcer.show(self.feedback_var, tr("Richtig: {text}").format(text=display_text(shown)) + extra,
                           tr("Richtig: {text}").format(text=announcer.spell(shown)) + extra)
            self.feedback_label.config(foreground=theme.OK)
            self.diff_var.set("")
        else:
            if self.sound_var.get() and not speaking:
                sfx.play_error()
            if give_up:
                extra = f"\n{explanation}" if explanation else ""
                announcer.show(self.feedback_var, tr("Lösung: {text}").format(text=display_text(shown)) + extra,
                               tr("Lösung: {text}").format(text=announcer.spell(shown)) + extra)
            else:
                self.feedback_var.set(tr("Leider falsch – hör noch einmal hin."))
            self.feedback_label.config(foreground=theme.ERROR)
            if not head:
                sent_row, typed_row, marks = align.diff_rows(sent, typed)
                legend = "\n" + " " * 10 + tr("– fehlt/zu viel, ^ falsch")
                typed_line = f"{tr('getippt'):<10}{typed_row}\n" + " " * 10 + f"{marks}{legend}"
                if give_up:
                    self.diff_var.set(f"{tr('gesendet'):<10}{sent_row}\n{typed_line}")
                else:
                    # Nur markieren, wo es hakt; die gesendete Sequenz zu
                    # zeigen hieße, beim nächsten Versuch abzuschreiben.
                    self.diff_var.set(typed_line)

        self.history.append(f"{sent}{'=' if all_correct else '≠'}{typed}")
        self.history = self.history[-HISTORY_LEN:]
        self.history_var.set("   ".join(self.history))

        self.stats_panel.refresh(self.session_stats.summary(), self.session_stats.char_rows())

        if spoken:
            self._quiet_for_announcement()
        announcer.say(spoken, then=lambda: self._go_on(all_correct, give_up))

    def _quiet_for_announcement(self):
        """Eine Sprachansage folgt: das Band in der Antwortpause ausblenden,
        damit die Rückmeldung gut zu verstehen ist (bis zur nächsten Sequenz)."""
        if announcer.active():
            self.pause_noise.fade_out()

    def _go_on(self, all_correct: bool, give_up: bool):
        """Nach Rückmeldung (und Ansage): Lösung noch einmal hören oder weiter."""
        if give_up and self._fixed_run():
            self._later(1500, self.next_sequence)  # Lösung lesen, weiter im Takt
        elif give_up:
            # Lösung sehen und dabei noch einmal hören, dann weiter.
            self.status_var.set(tr("Hör dir die Lösung noch einmal an…"))
            self._later(900, self.play_current, True, lambda: self._later(900, self.next_sequence))
        else:
            self._later(900 if all_correct else 1500, self.next_sequence)

    def on_key(self, event):
        # Eingabe erfolgt über das Entry-Feld (self.entry), nicht über eine
        # globale Tastenbindung; nur Esc und die Leertaste wirken auch
        # außerhalb, beim Kopfhören außerdem Enter, J und N.
        """Tasten außerhalb des Eingabefelds: Esc beendet den Durchgang (auch aus
        dem Eingabefeld), Leertaste wiederholt, beim Kopfhören löst Enter auf,
        J und N bewerten."""
        if event.keysym == "Escape":
            if self.running:
                self.stop()
        elif event.keysym == "space":
            self.repeat_sequence()
        elif self.style == HEAD and self.running:
            key = event.keysym.lower()
            if key in ("return", "kp_enter"):
                self.reveal()
            elif key == "j":
                self.assess(True)
            elif key == "n":
                self.assess(False)
