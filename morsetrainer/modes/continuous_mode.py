"""Kontinuierlicher Modus: Audio läuft in einem Hintergrund-Thread ohne
Pause weiter, unabhängig davon ob/wie schnell du tippst (wie beim Mithören
von echtem CW-Verkehr). Du tippst fortlaufend mit; ein Levenshtein-Alignment
zwischen gesendeter und getippter Zeichenkette (analog zu morse_trainer_cont.py
in WZab/morse_trainer, hier direkt auf Strings statt mit eigenem Audio-Queue-
Player reimplementiert) ordnet am Ende jedem gesendeten Zeichen zu, ob es
richtig, falsch oder gar nicht getippt wurde – auch wenn zwischendurch
Zeichen übersprungen wurden.

Die Live-Anzeige während der Session ist nur eine grobe, jede Sekunde neu
berechnete Vorschau. Die endgültige Zuordnung für die Statistik passiert erst
beim Stop in einem einzigen Alignment-Durchlauf über die ganze Session.

Die Zeichen kommen in Gruppen (Standard 5) mit Wortpause dazwischen, wie
bei Koch-Kursen und im Funkbetrieb; das gibt dem Ohr Wortgrenzen, und mit
Farnsworth stimmt das effektive Tempo (die ARRL-Formel rechnet mit
Wortpausen). Gruppenlänge 0 = ununterbrochener Strom.

Ehrliche Wertung: Eine Taste zählt nur dann für ein gesendetes Zeichen,
wenn sie zeitlich dazu passt – nicht vor dessen Ende (Vorausraten) und
höchstens MAX_LAG_SECONDS danach; sonst gilt das Zeichen als verpasst und
die Taste als überzählig. Überzählige Tasten werden für den Koch-Aufstieg
abgezogen, sonst brächte Drauflostippen volle Punktzahl. Beim Stoppen
von Hand zählen Zeichen der letzten STOP_GRACE_SECONDS nicht als verpasst
(man war gerade dabei, sie zu tippen). Nach dem Stoppen zeigt eine
Gegenüberstellung die letzten Zeichen gesendet/getippt. F5 startet und
stoppt, Esc stoppt.

Nur zuhören: Es wird nichts getippt, gewertet oder gespeichert (nur die
Übungszeit zählt); F7 zeigt den gehörten Text. Dabei kann jedes Wort zweimal
kommen. Bei Klartext lässt sich die Wortpause verlängern, ohne die
Zeichenpausen zu ändern; solche Durchgänge zählen nicht für Diplome."""
import codecs
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import numpy as np

from morsetrainer.core import align, audio, band, koch, tempo, words
from morsetrainer.core.latency import char_latency
from morsetrainer.core.morse import (
    END_TEXT, MORSE_CODE, SAMPLE_RATE, START_TEXT, build_samples, build_text,
    char_gap_seconds, effective_wpm, silence, tone_seconds, vary_voice, word_gap_extra_seconds,
)
from morsetrainer.core.stats import SessionStats
from morsetrainer.i18n import N_, tr
from morsetrainer.widgets import announcer, dialog, theme
from morsetrainer.widgets.band_settings import BandSettings, BandToggle, toggle_value
from morsetrainer.widgets.stats_widget import StatsPanel
from morsetrainer.widgets.ui_widgets import ChoiceButtons, ScrollableFrame
from morsetrainer.core.awards import PLAIN_CONTENT
from morsetrainer.modes.content import PLAIN_TEXT, ItemSource
from morsetrainer.modes.counts import counts_text
from morsetrainer.modes.daily_support import DailyModeMixin
from morsetrainer.modes.sequence_mode import BAND_ORDER, band_config

# Der Audio-Thread schreibt die Zeichen in so großen Häppchen in den Stream,
# damit ein Stop nicht erst das ganze (evtl. lange Farnsworth-)Zeichen
# abwarten muss.
WRITE_CHUNK_SECONDS = 0.02

# Nach Ablauf der eingestellten Dauer wird nichts Neues mehr gesendet; so
# lange bleibt noch Zeit, die zuletzt gehörten Zeichen einzutippen.
FINISH_GRACE_SECONDS = 3

DEFAULT_GROUP_LEN = 5
NUMBER_LEGEND = 8  # so viele der letzten Zahlen erklärt die Auswertung
GROUP_LEN_RANGE = (0, 10)

# Inhalt: Zufallszeichen in Gruppen (zählt für die Koch-Lektion) oder
# Klartext aus Abkürzungen, Wörtern, Wendungen, Rufzeichen, QSOs (siehe
# modes/content.py).
CONTENTS = {N_("Zufallszeichen"): "chars", N_("Abkürzungen"): "words", N_("Klartext"): "plain",
            N_("Wendungen"): "phrases", N_("Rufzeichen"): "calls", N_("Zahlen"): "numbers",
            N_("QSO-Klartext"): "qso", N_("Eigener Text"): "custom"}
# Länge der Wortpause als Vielfaches der normalen, nur bei Klartext.
WORD_GAPS = {"1×": 1, "2×": 2, "3×": 3}
# So viel eigener Text wird gespeichert bzw. aus einer Datei geladen.
OWN_TEXT_MAX = 20000
# So viel vom gehörten Text liest die Ansage höchstens vor.
SPOKEN_TEXT_MAX = 1500

# Zeitliche Plausibilität einer Zuordnung Taste -> gesendetes Zeichen: so
# viel früher als das Tonende (Messungenauigkeit) bzw. höchstens so viel
# später darf die Taste kommen.
EARLY_TOLERANCE_SECONDS = 0.15
MAX_LAG_SECONDS = 5.0


# Beim Stoppen von Hand: so kurz vor dem Stopp gesendete Zeichen, die noch
# nicht getippt sind, zählen nicht als verpasst.
STOP_GRACE_SECONDS = 2.0
# So viele der letzten Zeichen zeigt die Gegenüberstellung nach dem Stopp,
# in Zeilen zu DIFF_LINE (gesendet, getippt, Markierung untereinander).
DIFF_TAIL = 90
DIFF_LINE = 30
# So viele der zuletzt getippten Zeichen zeigt „Deine Eingabe“.
TYPED_TAIL = 120
# Die ganze Auswertung (eigenes Fenster) ist nach den gesendeten Gruppen
# bzw. Wörtern gegliedert; ohne Gruppen (durchgehend) in Blöcken zu 5.
FULL_GROUP_LEN = 5
GROUP_GAP = "  "
# Schriftgröße im Fenster (Standard, kleinste, größte, Schritt).
FULL_FONT = (18, 10, 60, 2)


def grouped_lines(rows, width: int):
    """Gegenüberstellung der ganzen Sitzung, nach Gruppen gegliedert und
    auf `width` Spalten umbrochen (eine Gruppe wird nicht zerteilt):
    [(Nr. der ersten Gruppe, gesendet, getippt, Markierungen)]. `rows`:
    [(gesendet, getippt, Markierung, Gruppe)] je Zeichen, "–" = Lücke."""
    groups = []
    for sent, typed, mark, group in rows:
        if not groups or groups[-1][0] != group:
            groups.append((group, []))
        groups[-1][1].append((sent, typed, mark))
    lines, current, used = [], [], 0

    def flush():
        columns = [[cell[i] for cell in entry] for entry in current for i in range(3)]
        rows_out = [GROUP_GAP.join("".join(columns[g * 3 + i]) for g in range(len(current))) for i in range(3)]
        lines.append((first, rows_out[0], rows_out[1], rows_out[2].rstrip()))

    first = 1
    for number, (_, cells) in enumerate(groups, start=1):
        extra = len(cells) + (len(GROUP_GAP) if current else 0)
        if current and used + extra > width:
            flush()
            current, used, first = [], 0, number
            extra = len(cells)
        current.append(cells)
        used += extra
    if current:
        flush()
    return lines


def plausible(typed_time: float, tone_end: float) -> bool:
    """Passt ein Tastendruck zeitlich zu einem Zeichen mit diesem Tonende?"""
    return tone_end - EARLY_TOLERANCE_SECONDS <= typed_time <= tone_end + MAX_LAG_SECONDS


# Die vorläufige Trefferquote während der Sitzung bezieht sich auf die
# zuletzt gesendeten Zeichen; die ganze Sitzung wird erst beim Stop
# ausgewertet. Getippte Zeichen zählen zum Fenster, wenn sie höchstens
# PREVIEW_SLACK_SECONDS vor dem Ende seines ersten Zeichens kamen.
PREVIEW_CHARS = 200
PREVIEW_SLACK_SECONDS = 1.0


class ContinuousModeFrame(DailyModeMixin):
    """Reiter Kontinuierlich: der Ton läuft ohne Warten durch, du tippst mit wie
    beim Mithören. Ausgewertet wird erst nach dem Stoppen, mit Gegenüberstellung
    und auf Wunsch der ganzen Sitzung im eigenen Fenster."""
    daily_keys = ("content", "group_len", "band", "listen", "repeat", "gap", "digits")
    uses_band = True  # zentrale Bandbedingungen (widgets/band_settings.py)
    uses_vary = True

    def __init__(self, parent, charset_var, wpm_var, freq_var, weighted_var, farnsworth_wpm, on_start, on_stop,
                 band_settings=None, vary_var=None):
        self.root = parent.winfo_toplevel()
        self.vary_var = vary_var
        self.band_settings = band_settings or BandSettings(self.root)
        self.charset_var = charset_var
        self.wpm_var = wpm_var
        self.freq_var = freq_var
        self.weighted_var = weighted_var
        self.farnsworth_wpm = farnsworth_wpm  # callable -> effektive WPM oder None
        self.on_start_cb = on_start
        self.on_stop_cb = on_stop

        self.running = False
        self.charset = ""
        self.picker = None
        self.wpm = 15
        self.freq = 600
        self.vary = False
        self.voice = (15, 600)  # (WpM, Tonhöhe) der gerade gesendeten Gruppe bzw. des Worts
        self.sent_log = []    # [{"char": str, "end_time": float, "group": int, "wpm": int}]
        self.typed_log = []   # [{"char": str, "time": float}]
        self.play_thread = None
        self.session_stats = None
        self.deadline = None      # time.time(), ab der nichts Neues mehr gesendet wird
        self.finishing = False    # Zeit abgelaufen, Auto-Stop ist eingeplant
        self.end_sent = False     # Schlusszeichen schon gesendet
        self.session_id = 0       # damit ein alter Auto-Stop keine neue Sitzung beendet
        self.koch_result = None   # (Zeichensatz, richtig, gesamt) für den Koch-Aufstieg
        self.audio_error = None   # Fehlermeldung aus dem Audio-Thread
        self.band = None          # BandConditions des laufenden Durchgangs, None = ohne Störungen
        self.band_tracked = False  # Durchgang begann mit Bandbedingungen
        self.full_rows = []       # Gegenüberstellung der ganzen letzten Sitzung
        self.full_window = None
        self.full_width = None    # Spalten beim letzten Aufbau des Fensters
        self.listen = False       # laufender bzw. letzter Durchgang: nur zuhören
        self.heard = []           # beim Zuhören gesendete Gruppen bzw. Wörter
        self.gap_factor = 1
        self.digits = False       # Inhalt „Zahlen“ als Gruppen aus Zufallsziffern
        self.repeat = False
        self.text_done = False    # eigener Text ist zu Ende gesendet

        self._build_widgets(ScrollableFrame(parent).inner)

    def _build_widgets(self, parent):
        """Baut den Reiter: oben die Wahl des Inhalts (wie im Reiter Einzeln),
        Einstellungen, Start, Statuszeile, Live-Anzeige, Auswertung, eigene
        Eingabe und Statistik."""
        content = ttk.Frame(parent, padding=(8, 6, 8, 0))
        content.pack(fill="x")
        ttk.Label(content, text=tr("Inhalt:")).pack(side="left", padx=(0, 8))
        self.content_var = tk.StringVar(value="Zufallszeichen")
        self.content_buttons = ChoiceButtons(content, self.content_var, CONTENTS, tr("Inhalt"))
        self.content_buttons.pack(side="left")
        self.lesson_hint_var = tk.StringVar(value="")
        theme.hint(parent, textvariable=self.lesson_hint_var).pack(anchor="w", padx=8)
        self.intro_label = theme.hint(
            parent, wrap=560,
            text=tr("Der Ton läuft durch, ohne auf dich zu warten. Tippe mit, was du erkennst "
                    "– auch wenn du mal hinterherhinkst. Jede Taste zählt sofort, Korrigieren geht nicht: "
                    "Unklares auslassen und beim nächsten Zeichen weitermachen. Leerzeichen und Enter "
                    "braucht es nicht. Auswertung erfolgt beim Stoppen. "
                    "F5 startet und stoppt, Esc stoppt."),
        )
        self.intro_label.pack(anchor="w", padx=8, pady=(2, 2))
        self.intro_text = str(self.intro_label.cget("text"))

        options = self.options_card = theme.card(parent, tr("Optionen dieser Übung"))
        duration = ttk.Frame(options)
        duration.pack(fill="x")
        ttk.Label(duration, text=tr("Dauer:")).pack(side="left", padx=(0, 4))
        self.duration_var = tk.IntVar(value=5)
        ttk.Spinbox(duration, from_=0, to=120, textvariable=self.duration_var, width=4).pack(side="left")
        ttk.Label(duration, text=tr("Min.")).pack(side="left", padx=(4, 0))
        theme.hint(duration, text=tr("(0 = ohne Limit)")).pack(side="left", padx=(4, 0))
        self.digits_var = tk.BooleanVar(value=False)
        self.digits_box = ttk.Checkbutton(options, text=tr("Zufallsziffern in Gruppen statt üblicher Zahlen"),
                                          variable=self.digits_var)
        self.group_row = grouping = ttk.Frame(options)
        grouping.pack(fill="x", pady=(2, 0))
        ttk.Label(grouping, text=tr("Gruppen zu")).pack(side="left", padx=(0, 4))
        self.group_len_var = tk.IntVar(value=DEFAULT_GROUP_LEN)
        group_len_box = ttk.Spinbox(grouping, from_=GROUP_LEN_RANGE[0], to=GROUP_LEN_RANGE[1],
                                    textvariable=self.group_len_var, width=3)
        group_len_box.pack(side="left")
        ttk.Label(grouping, text=tr("Zeichen", context="Einheit")).pack(side="left", padx=(4, 0))
        theme.hint(grouping, text=tr("(mit Wortpause dazwischen; 0 = durchgehend)")).pack(side="left", padx=(4, 0))
        self.gap_row = gap = ttk.Frame(options)
        gap.pack(fill="x", pady=(2, 0))
        ttk.Label(gap, text=tr("Wortpause:")).pack(side="left", padx=(0, 4))
        self.gap_var = tk.StringVar(value="1×")
        self.gap_buttons = ChoiceButtons(gap, self.gap_var, WORD_GAPS, tr("Wortpause"))
        self.gap_buttons.pack(side="left")
        self.listen_var = tk.BooleanVar(value=False)
        self.listen_box = ttk.Checkbutton(options, text=tr("Nur zuhören (nichts tippen, keine Wertung)"),
                                          variable=self.listen_var)
        self.listen_box.pack(anchor="w", pady=(2, 0))
        self.repeat_var = tk.BooleanVar(value=False)
        self.repeat_box = ttk.Checkbutton(options, text=tr("Jedes Wort zweimal (nur beim Zuhören)"),
                                          variable=self.repeat_var)
        self.listen_var.trace_add("write", lambda *_: self._update_content_options())
        self._build_own_text(options)
        for variable in (self.content_var, self.digits_var, self.group_len_var, self.gap_var):
            variable.trace_add("write", lambda *_: self._update_content_options())
        self.band_var = tk.BooleanVar(value=False)
        self.band_toggle = BandToggle(options, self.band_settings, self.band_var, on_change=self._update_band,
                                      pady=(2, 0))
        self.band_var.trace_add("write", lambda *_: self._update_counts())
        self._update_content_options()

        controls = ttk.Frame(parent)
        controls.pack(fill="x", padx=10, pady=(8, 0))
        self.start_button = ttk.Button(controls, text=tr("Start (F5)"), style="Accent.TButton", command=self.toggle_running)
        self.start_button.pack(side="left")
        self.reveal_button = ttk.Button(controls, text=tr("Text zeigen (F7)"), command=self.toggle_reveal,
                                        state="disabled")
        self.reveal_button.pack(side="left", padx=8)

        self.status_var = tk.StringVar(value=tr("Bereit. Start mit F5."))
        status = ttk.Label(parent, textvariable=self.status_var, style="Status.TLabel")
        status.pack(pady=(14, 6))

        self.live_var = tk.StringVar(value="")
        live = self.live_label = ttk.Label(parent, textvariable=self.live_var)
        live.pack(anchor="w", padx=10)
        theme.place_above(self.options_card, controls, status, live)

        self.reveal_box = ttk.LabelFrame(parent, text=tr("Gehörter Text"), padding=(8, 4, 8, 8))
        self.reveal_text = tk.Text(self.reveal_box, height=8, wrap="word", font=theme.MONO, state="disabled")
        scroll = ttk.Scrollbar(self.reveal_box, orient="vertical", command=self.reveal_text.yview)
        self.reveal_text.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.reveal_text.pack(fill="x")
        announcer.name(self.reveal_text, tr("Gehörter Text"))
        self.reveal_text.bind("<Tab>", self._leave_text)

        # Fester Platz für „Gehörter Text“ und die beiden Karten darunter, die
        # beim reinen Zuhören fehlen.
        self.result_anchor = ttk.Frame(parent)
        self.result_anchor.pack()
        self.diff_box = theme.card(parent, tr("Auswertung (letzte {n} Zeichen)").format(n=DIFF_TAIL))
        self.diff_var = tk.StringVar(value=tr("Erscheint nach dem Stoppen."))
        ttk.Label(self.diff_box, textvariable=self.diff_var, font=theme.MONO, justify="left").pack(anchor="w")
        self.full_button = ttk.Button(self.diff_box, text=tr("Alles in eigenem Fenster"), command=self.show_full,
                                      state="disabled")
        self.full_button.pack(anchor="w", pady=(6, 0))

        typed = self.typed_box = theme.card(parent, tr("Deine Eingabe (letzte {n} Zeichen)").format(n=TYPED_TAIL))
        self.typed_preview_var = tk.StringVar(value="")
        ttk.Label(typed, textvariable=self.typed_preview_var, font=theme.MONO, wraplength=540).pack(anchor="w")

        self.stats_panel = StatsPanel(parent)
        theme.place_above(options, self.result_anchor, self.diff_box, typed)
        self._update_listen_view()
        self.charset_var.trace_add("write", lambda *_: self._update_counts())

    def _build_own_text(self, parent):
        """Eingabefeld für eigenen Text samt Laden aus einer Datei; nur beim
        Inhalt „Eigener Text“ zu sehen."""
        self.own_box = ttk.Frame(parent)
        ttk.Label(self.own_box, text=tr("Eigener Text:")).pack(anchor="w", pady=(4, 0))
        self.own_text = tk.Text(self.own_box, height=5, width=40, wrap="word", font=theme.MONO)
        self.own_text.pack(fill="x", pady=(4, 0))
        announcer.name(self.own_text, tr("Eigener Text"))
        self.own_text.bind("<Tab>", self._leave_text)
        ttk.Button(self.own_box, text=tr("Datei laden…"), command=self.load_file).pack(anchor="w", pady=(4, 0))
        # Der Hinweis liegt direkt in der Karte: In einem eigenen Rahmen ohne feste Breite
        # schaukelten sich Umbruch und Rahmenbreite bei verdecktem Reiter endlos auf.
        self.own_hint = theme.hint(parent, wrap=540, text=tr(
            "Umlaute und ß werden als AE, OE, UE und SS gesendet; nicht morsbare Zeichen fallen weg."))

    @staticmethod
    def _leave_text(event):
        """Tab verlässt das Textfeld, statt einen Tabulator einzufügen."""
        event.widget.tk_focusNext().focus_set()
        return "break"

    def _update_content_options(self):
        """Zeigt nur die Optionen, die wirken: Gruppenlänge bei Zufallszeichen
        und Zufallsziffern (Klartext hat seine Wörter), Wortpause bei Klartext, „zweimal“ beim
        Zuhören, Textfeld bei eigenem Text."""
        content = CONTENTS.get(self.content_var.get())
        self._update_counts()
        self._update_listen_view()
        digits = content == "numbers" and self.digits_var.get()
        try:
            stream = digits and self.group_len_var.get() == 0  # ohne Gruppen: keine Wortpausen
        except tk.TclError:
            stream = False  # Feld gerade leer
        for widget in (self.digits_box, self.group_row, self.gap_row, self.repeat_box, self.own_box, self.own_hint):
            widget.pack_forget()
        if content == "numbers":
            self.digits_box.pack(anchor="w", pady=(2, 0), before=self.listen_box)
        if content == "chars" or digits:
            self.group_row.pack(fill="x", pady=(2, 0), before=self.listen_box)
        if content != "chars" and not stream:
            self.gap_row.pack(fill="x", pady=(2, 0), before=self.listen_box)
        if self.listen_var.get():
            self.repeat_box.pack(anchor="w", padx=(20, 0), after=self.listen_box)
        if content == "custom":
            self.own_box.pack(fill="x", before=self.band_toggle.frame)
            self.own_hint.pack(anchor="w", before=self.band_toggle.frame)

    def _update_listen_view(self):
        """Beim reinen Zuhören: passende Erklärung, keine leere Auswertung."""
        listen = self.listen_var.get()
        text = (tr("Zurücklehnen und zuhören. F7 zeigt den Text, F5 startet und stoppt, Esc stoppt.")
                if listen else self.intro_text)
        content = CONTENTS.get(self.content_var.get())
        if content == "custom":
            text += " " + tr("Der Text wird einmal der Reihe nach gesendet, dann ist Schluss, spätestens nach der "
                             "eingestellten Dauer.")
        elif content == "numbers" and not listen and not self.digits_var.get():
            text += " " + tr("Tippe genau, was du hörst, auch 5NN, T und Punkt.")
        self.intro_label.config(text=text)
        if not hasattr(self, "typed_box"):
            return  # noch im Aufbau
        previous = self.result_anchor
        for box in (self.diff_box, self.typed_box):
            if listen:
                box.pack_forget()
            elif not box.winfo_manager():
                box.pack(fill="x", padx=10, pady=5, after=previous)
            previous = box

    def _update_counts(self):
        """Sagt unter „Inhalt“, wofür ein Durchgang mit dieser Auswahl zählt."""
        content = CONTENTS.get(self.content_var.get())
        chars = content == "chars" and not self.listen_var.get()
        # Im Störnebel verlorene Zeichen gehen nicht in die Lernkartei; die
        # Klartext-Diplome zählen nur mit normaler Wortpause.
        lesson = chars and koch.has_next(self._hint_charset())
        line = counts_text(
            lesson=lesson, cards=chars and not self.band_var.get(),
            awards=not self.listen_var.get() and content in PLAIN_CONTENT
            and WORD_GAPS.get(self.gap_var.get(), 1) == 1
            and not (content == "words" and ItemSource("words", self._hint_charset()).has_user_words()))
        if lesson:
            line += "\n" + tr("Nächste Lektion: ab 50 Zeichen mit 90 % richtig.")
        self.lesson_hint_var.set(line)

    def _hint_charset(self) -> str:
        return self.charset_var.get().strip().upper()

    def load_file(self):
        """Textdatei in das Feld für eigenen Text laden."""
        dialog.askopenfilename(self._read_file, parent=self.root, title=tr("Datei laden…"),
                               filetypes=[("Text", "*.txt"), (tr("Alle Dateien"), "*")])

    def _read_file(self, path):
        if not path:
            return
        try:
            with open(path, "rb") as handle:
                raw = handle.read(OWN_TEXT_MAX * 4)
        except OSError as exc:
            announcer.problem(self.status_var, tr("Datei lässt sich nicht lesen: {error}").format(error=exc.strerror))
            return
        try:
            # Schrittweise: Ein an der Lesegrenze zerschnittenes Zeichen am Ende
            # macht die Datei sonst scheinbar zu cp1252.
            text = codecs.getincrementaldecoder("utf-8-sig")().decode(raw, final=len(raw) < OWN_TEXT_MAX * 4)
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")  # ältere Windows-Dateien
        self._set_own_text(text[:OWN_TEXT_MAX])
        self.status_var.set(tr("Geladen: {n} Wörter").format(n=len(words.sendable(text[:OWN_TEXT_MAX])[0].split())))
        announcer.say(self.status_var.get())

    def _set_own_text(self, text: str):
        self.own_text.delete("1.0", "end")
        self.own_text.insert("1.0", text)

    def _own_text(self) -> str:
        return self.own_text.get("1.0", "end").strip()[:OWN_TEXT_MAX]

    def settings(self) -> dict:
        """Einstellungen zum Speichern: Inhalt, Bandbedingungen an/aus, Dauer und
        Gruppenlänge (ungültige Felder fehlen)."""
        data = {"content": CONTENTS.get(self.content_var.get()), "band": self.band_var.get(),
                "listen": self.listen_var.get(), "repeat": self.repeat_var.get(),
                "gap": WORD_GAPS.get(self.gap_var.get(), 1), "digits": self.digits_var.get(),
                "own_text": self._own_text()}
        for key, var in (("duration", self.duration_var), ("group_len", self.group_len_var)):
            try:
                data[key] = var.get()
            except tk.TclError:
                pass
        return data

    def restore_settings(self, data: dict) -> None:
        """Gegenstück zu settings(); ungültige Werte werden übergangen."""
        for label, key in CONTENTS.items():
            if data.get("content") == key:
                self.content_var.set(label)
        if "band" in data and toggle_value(data["band"]) is not None:
            self.band_var.set(toggle_value(data["band"]))
        for key, flag in (("listen", self.listen_var), ("repeat", self.repeat_var), ("digits", self.digits_var)):
            if isinstance(data.get(key), bool):
                flag.set(data[key])
        for label, factor in WORD_GAPS.items():
            if data.get("gap") == factor:
                self.gap_var.set(label)
        if isinstance(data.get("own_text"), str):
            self._set_own_text(data["own_text"][:OWN_TEXT_MAX])
        for key, var, limits in (("duration", self.duration_var, (0, 120)),
                                 ("group_len", self.group_len_var, GROUP_LEN_RANGE)):
            value = data.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and limits[0] <= value <= limits[1]:
                var.set(value)

    def daily_configure(self, minutes: float, **values) -> None:
        """Die Tagesübung wertet immer und nutzt die normale Wortpause."""
        super().daily_configure(minutes, **({"listen": False, "repeat": False, "gap": 1, "digits": False} | values))

    @property
    def listen_only_run(self) -> bool:
        return self.running and self.listen

    def _update_band(self):
        """Schalter und zentrale Einstellung wirken auch im laufenden
        Durchgang; das Schwächste davon zählt für das Diplom."""
        if not self.running:
            return
        spec = self.band_settings.spec() if self.band_var.get() else None
        if spec is None:
            self.band = None
        elif self.band is None:
            self.band = band.conditions(spec, self.freq)
            self.band.prepare(self.voice[1], qrm_freq=self.freq)
        else:
            band.apply_spec(self.band, spec)
            self.band.prepare(self.voice[1], qrm_freq=self.freq)
        if self.band_tracked:
            self.band_gain_min = min(self.band_gain_min, round(spec["gain"] * 100) if spec else 0)
            self.band_rank_min = min(self.band_rank_min, band.preset_rank(spec, self.freq), key=BAND_ORDER.index)

    def toggle_running(self):
        """Durchgang starten bzw. beenden (Knopf, F5)."""
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        """Prüft Zeichensatz, Dauer und Inhalt und startet den Audio-Thread, der
        nach „VVV =“ ohne Pause sendet, bis die Dauer um ist (0 = bis Stop)."""
        charset = "".join(ch for ch in self.charset_var.get().upper() if ch in MORSE_CODE)
        if not charset:
            self.option_problem(tr("Kein gültiges Zeichen im Zeichensatz!"))
            return
        try:
            minutes = self.duration_var.get()
        except tk.TclError:
            minutes = -1
        if minutes < 0:
            self.option_problem(tr("Ungültige Dauer!"))
            return
        self.deadline = time.time() + minutes * 60 if minutes else None
        if self.daily_minutes:
            self.deadline = self._daily_deadline()
        self.finishing = False
        self.end_sent = False
        self.koch_result = None
        self.audio_error = None
        self.session_id += 1
        self.charset = charset
        self.wpm = self.wpm_var.get()
        self.freq = self.freq_var.get()
        self.fw = self.farnsworth_wpm()
        self.vary = self.vary_var is not None and self.vary_var.get()
        self.voice = (self.wpm, self.freq)
        # Bandbedingungen laufen durchgehend unter dem ganzen Durchgang mit
        # (Rauschen und QSB reißen nicht zwischen den Zeichen ab).
        spec = self.band_settings.spec() if self.band_var.get() else None
        self.band = band.conditions(spec, self.freq) if spec else None
        self.band_tracked = spec is not None
        self.band_gain_min = round(spec["gain"] * 100) if spec else 0
        self.band_rank_min = band.preset_rank(spec, self.freq)
        self.sent_log = []
        self.typed_log = []
        self.number_meanings = []  # [(Zahl, Bedeutung)] im Inhalt „Zahlen“
        try:
            self.group_len = min(max(self.group_len_var.get(), GROUP_LEN_RANGE[0]), GROUP_LEN_RANGE[1])
        except tk.TclError:
            self.group_len = DEFAULT_GROUP_LEN
        self.content = CONTENTS.get(self.content_var.get(), "chars")
        self.listen = self.listen_var.get()
        self.repeat = self.listen and self.repeat_var.get()
        self.gap_factor = 1 if self.content == "chars" else WORD_GAPS.get(self.gap_var.get(), 1)
        self.digits = self.content == "numbers" and self.digits_var.get()
        if self.digits and not self.group_len:
            self.gap_factor = 1  # ohne Gruppen gibt es keine Wortpause
        self.text_done = False
        if self.content == "custom":
            self.source = ItemSource("custom", charset, text=self._own_text())
        elif self.content == "chars" or self.digits:
            # Gruppenlänge 0: ein Zeichen je Eintrag, ohne Wortpausen.
            self.source = ItemSource("digits" if self.digits else "groups", charset, self.group_len or 1,
                                     self.weighted_var.get())
        else:
            self.source = ItemSource(self.content, charset, weighted=self.weighted_var.get())
        problem = self.source.problem()
        if problem:
            self.live_var.set("")  # Restzeit eines früheren Durchgangs
            self.option_problem(problem)
            if self.content == "custom":
                self.own_text.focus_set()
            return
        self.session_stats = None if self.listen else SessionStats("continuous", charset, self.wpm, self.freq, farnsworth_wpm=self.fw,
                                          review_promote=self.content == "chars",
                                          # Im Störnebel verlorene Zeichen zählen nicht für die
                                          # Zeichenstatistik (wie in sequence_mode).
                                          char_stats=self.content not in PLAIN_TEXT and spec is None,
                                          group_len=self.group_len or None,
                                          config_extra={"lesson": koch.lesson_of(charset),
                                                        **band_config(spec, self.freq),
                                                        "content": self.content,
                                                        "user_words": self.source.has_user_words(),
                                                        **({"digits": True} if self.digits else {}),
                                                        **({"word_gap": self.gap_factor}
                                                           if self.gap_factor > 1 else {}),
                                                        **self._daily_config()})
        self.heard = []
        self.last_result = None
        self.reveal_box.pack_forget()
        self.reveal_button.config(text=tr("Text zeigen (F7)"), state="normal" if self.listen else "disabled")
        if self.listen:
            self.full_rows = []
            self.full_button.config(state="disabled")
            self._render_full()
        self.stats_panel.reset()
        self.live_var.set(tr("Gesendet: {n} Zeichen").format(n=0))
        self.typed_preview_var.set("")
        self.diff_var.set(tr("Erscheint nach dem Stoppen."))

        self.running = True
        self.band_toggle.set_locked(True)
        self.start_button.config(text=tr("Stop (F5)"))
        self.content_buttons.state(["disabled"])
        self.show_options_for_run(True)
        status = tr("Läuft – höre zu…") if self.listen else tr("Läuft – höre zu und tippe mit…")
        if self.content == "custom":
            unknown = "".join(sorted(set("".join(self.source.items)) - set(charset)))
            if unknown:
                status += " " + tr("Noch nicht gelernt: {chars}").format(chars=" ".join(unknown))
        self.status_var.set(status)
        self.on_start_cb()

        self.play_thread = threading.Thread(target=self._play_loop, daemon=True)
        self.play_thread.start()
        self.root.after(1000, self._tick, self.session_id)

    def _own_thread(self) -> bool:
        """Gehört der aufrufende Audio-Thread zur laufenden Sitzung? Ein
        alter Thread, der nach Stop an einem hängenden Gerät festhing, darf
        eine neue Sitzung weder beschreiben noch beenden."""
        return threading.current_thread() is self.play_thread

    def _live(self) -> bool:
        return self.running and self._own_thread()

    def _play_loop(self):
        try:
            self._play_session()
        except audio.ERRORS as exc:
            if self._own_thread():
                self.audio_error = audio.describe(exc)  # _tick beendet die Sitzung
        except Exception as exc:
            if self._own_thread():
                self.audio_error = audio.unexpected(exc)
            raise  # ins Fehlerprotokoll (threading.excepthook)

    def _play_session(self):
        # Ein durchgehender Stream für die ganze Sitzung: Zeichen werden
        # lückenlos hintergeschrieben. Ein eigener Stream pro Zeichen
        # (sd.play + sd.wait) knackt beim Öffnen/Schließen und reißt Lücken.
        """Audio-Thread: sendet „VVV =“, dann ohne Pause Zeichen bzw. Wörter aus
        der Quelle in einem durchgehenden Strom und protokolliert das hörbare
        Ende jedes Zeichens; ist die Zeit um, folgt das Schlusszeichen."""
        self.voice = (self.wpm, self.freq)
        with audio.output_stream() as stream:
            # Einleitung, wird nicht ausgewertet (landet nicht in sent_log).
            if not self._write(stream, build_text(START_TEXT + " ", self.wpm, self.freq, self.fw)):
                return
            word_gaps = not (self.content == "chars" or self.digits) or self.group_len
            first = True
            group = -1  # für die ganze Auswertung: gesendete Gruppe bzw. Wort
            while self._live() and not self._time_up():
                token, meaning = self.source.next()
                if token is None:  # eigener Text ist zu Ende
                    self.text_done = True
                    break
                if self.content == "numbers" and not self.digits:
                    self.number_meanings.append((token, meaning))
                if word_gaps or len(self.sent_log) % FULL_GROUP_LEN == 0:
                    group += 1
                    if self.vary:
                        self._vary_voice()
                wpm, freq = self.voice
                for turn in range(2 if self.repeat else 1):
                    if word_gaps and not first:
                        # Wortpause zwischen Gruppen bzw. Wörtern (zusätzlich zur Zeichenpause).
                        if not self._write(stream, silence(self._word_gap(wpm))):
                            break
                    first = False
                    for char in token:
                        if char == " ":
                            # Wortabstand innerhalb einer Wendung („TNX FER CALL“).
                            if not self._write(stream, silence(self._word_gap(wpm))):
                                break
                            group += 1
                            continue
                        conditions = self.band
                        chirp = conditions.chirp_for(0) if conditions is not None else None
                        samples = build_samples(char, wpm, freq, self.fw, chirp)
                        if not self._write(stream, samples):
                            break
                        # write() kehrt zurück, sobald die Samples im Puffer sind; zu
                        # hören ist ihr Ende erst nach stream.latency. Die Reaktionszeit
                        # zählt ab dem Ende des Tons, also vor der Pause dahinter.
                        tone_end = time.time() + stream.latency - char_gap_seconds(wpm, self.fw)
                        self.sent_log.append({"char": char, "end_time": tone_end, "group": group, "wpm": wpm})
                    if turn == 0 and self._live():
                        self.heard.append(token)
            if self._live():
                # Zeit abgelaufen: Wortpause und Schlusszeichen direkt hinterher.
                ending = np.concatenate([
                    silence(self._word_gap(self.wpm)),
                    build_text(END_TEXT, self.wpm, self.freq),
                ])
                self.end_sent = self._write(stream, ending)

    def _word_gap(self, wpm: int) -> float:
        return word_gap_extra_seconds(wpm, self.fw, self.gap_factor)

    def _vary_voice(self):
        """Neue Gruppe bzw. neues Wort: leicht andere Tonhöhe und Tempo. Das
        CW-Filter folgt der Tonhöhe wie beim Nachstimmen, das CW-QRM bleibt
        auf seiner Frequenz."""
        self.voice = vary_voice(self.wpm, self.freq)
        conditions = self.band
        if conditions is not None:
            conditions.prepare(self.voice[1], qrm_freq=self.freq)

    def _time_up(self) -> bool:
        return self.deadline is not None and time.time() >= self.deadline

    def _auto_stop(self, session_id):
        if self.running and session_id == self.session_id:
            self.stop()
            if not self.listen:
                self.status_var.set(tr("Text zu Ende – Durchgang ausgewertet.") if self.text_done
                                    else tr("Zeit abgelaufen – Durchgang ausgewertet."))

    def _write(self, stream, samples) -> bool:
        """Schreibt `samples` häppchenweise; False, wenn zwischendurch
        gestoppt wurde."""
        chunk = int(SAMPLE_RATE * WRITE_CHUNK_SECONDS)
        for start in range(0, len(samples), chunk):
            if not self._live():
                return False
            block = samples[start:start + chunk]
            conditions = self.band  # kann der GUI-Thread jederzeit tauschen (_update_band)
            stream.write(block if conditions is None else conditions.process(block, 0))
        return True

    def _tick(self, session_id=None):
        """Jede Sekunde: Fehler aus dem Audio-Thread melden, die vorläufige
        Trefferquote über die letzten PREVIEW_CHARS Zeichen und die eigene
        Eingabe zeigen. `session_id`: Ein Tick einer früheren Sitzung endet hier,
        sonst liefen nach Stop und gleich Start zwei Ketten."""
        if not self.running or session_id not in (None, self.session_id):
            return
        if self.audio_error:
            self.stop()
            announcer.problem(self.status_var, self.audio_error)
            return
        sent_log, typed_log = list(self.sent_log), list(self.typed_log)  # Audio-Thread hängt weiter an
        window = sent_log[-PREVIEW_CHARS:]
        live = tr("Gesendet: {n} Zeichen").format(n=len(sent_log))
        if window and not self.listen:
            since = window[0]["end_time"] - PREVIEW_SLACK_SECONDS
            sent_str = "".join(e["char"] for e in window)
            typed_str = "".join(e["char"] for e in typed_log if e["time"] >= since)
            ops = align.align(sent_str, typed_str)
            matches = sum(1 for op in ops if op.kind == align.OpKind.MATCH)
            expected_total = sum(
                1 for op in ops if op.kind in (align.OpKind.MATCH, align.OpKind.SUBSTITUTE, align.OpKind.DELETE)
            )
            pct = (matches / expected_total * 100) if expected_total else 0.0
            if len(sent_log) > PREVIEW_CHARS:
                live += tr(" · vorläufige Trefferquote (letzte {n}): {pct:.0f}%").format(n=PREVIEW_CHARS, pct=pct)
            else:
                live += tr(" · vorläufige Trefferquote: {pct:.0f}%").format(pct=pct)
        if self.deadline is not None:
            remaining = max(int(self.deadline - time.time()), 0)
            live += " · " + tr("Restzeit {time}").format(time=f"{remaining // 60}:{remaining % 60:02d}")
        self.live_var.set(live)
        # Erst wenn auch das letzte Zeichen fertig gesendet ist (der Audio-Thread
        # hat sich beendet), läuft die Frist fürs Nachtippen.
        if (self._time_up() or self.text_done) and not self.play_thread.is_alive() and not self.finishing:
            self.finishing = True
            if not self.listen:
                self.status_var.set(tr("Text zu Ende – tippe die letzten Zeichen noch ein…") if self.text_done
                                    else tr("Zeit abgelaufen – tippe die letzten Zeichen noch ein…"))
            self.root.after(FINISH_GRACE_SECONDS * 1000, self._auto_stop, self.session_id)
        self.typed_preview_var.set("".join(e["char"] for e in typed_log[-TYPED_TAIL:]))
        self.root.after(1000, self._tick, session_id if session_id is not None else self.session_id)

    def stop(self):
        """Beendet die Wiedergabe (bei Stop von Hand mit Schlusszeichen) und wertet
        den ganzen Durchgang aus."""
        self.running = False
        self.band_toggle.set_locked(False)
        if self.play_thread is not None:
            self.play_thread.join(timeout=2)
            self.play_thread = None
        if not self.end_sent:
            # Manueller Stop: Schlusszeichen nachschieben (eigener Stream,
            # der Sitzungs-Stream ist schon zu).
            self.end_sent = True
            audio.play_quietly(build_text(END_TEXT, self.wpm, self.freq))
        self.start_button.config(text=tr("Start (F5)"))
        self.content_buttons.state(["!disabled"])
        self.show_options_for_run(False)
        self.status_var.set(tr("Werte aus…"))
        self._finalize_session(stopped_at=None if self.finishing else time.time())
        if self.listen:
            self.diff_var.set(tr("Nur zuhören: keine Auswertung."))
            self.status_var.set(tr("Fertig. F7 zeigt den Text."))
            announcer.say(self.status_var.get())
        else:
            self.status_var.set(tr("Gestoppt."))
        self.on_stop_cb()

    def heard_text(self) -> str:
        """Der beim Zuhören gesendete Text; ohne Gruppen in Blöcken zu 5."""
        if (self.content == "chars" or self.digits) and not self.group_len:
            joined = "".join(self.heard)
            return " ".join(joined[i:i + FULL_GROUP_LEN] for i in range(0, len(joined), FULL_GROUP_LEN))
        return ("  " if self.content == "phrases" else " ").join(self.heard)

    def toggle_reveal(self):
        """Gehörten Text zeigen bzw. verbergen (Knopf, F7), nur beim Zuhören.
        Während der Ton läuft, steht da der Stand beim Aufdecken, ohne Ansage."""
        if not self.listen or str(self.reveal_button.cget("state")) == "disabled":
            return
        if self.reveal_box.winfo_manager():
            self.reveal_box.pack_forget()
            self.reveal_button.config(text=tr("Text zeigen (F7)"))
            return
        text = self.heard_text()
        self.reveal_text.config(state="normal")
        self.reveal_text.delete("1.0", "end")
        self.reveal_text.insert("1.0", text)
        self.reveal_text.config(state="disabled")
        self.reveal_box.pack(fill="x", padx=10, pady=5, after=self.live_label)
        self.reveal_button.config(text=tr("Text verbergen (F7)"))
        if not self.running:
            announcer.say(text[:SPOKEN_TEXT_MAX])

    def _finalize_session(self, stopped_at=None):
        """Wertet aus. `stopped_at`: Zeitpunkt eines Stopps von Hand; dann
        zählen gerade erst gesendete, noch nicht getippte Zeichen nicht."""
        if self.session_stats is None:
            return
        sent_str = "".join(e["char"] for e in self.sent_log)
        typed_str = "".join(e["char"] for e in self.typed_log)
        ops = align.align(sent_str, typed_str)
        swapped = align.swapped_indices(ops)  # mit dem Nachbarn vertauscht: keine Verwechslung
        extra = 0  # Tasten ohne passendes gesendetes Zeichen
        rows = []  # (gesendet, getippt, Markierung, Gruppe) für die Gegenüberstellung
        group = 0  # überzählige Tasten gehören zur Gruppe davor
        for op in ops:
            if (op.kind == align.OpKind.DELETE and stopped_at is not None and op.expected_index is not None
                    and self.sent_log[op.expected_index]["end_time"] > stopped_at - STOP_GRACE_SECONDS):
                continue  # beim Stoppen gerade erst gesendet
            late = (op.kind in (align.OpKind.MATCH, align.OpKind.SUBSTITUTE)
                    and op.expected_index is not None and op.received_index is not None
                    and not plausible(self.typed_log[op.received_index]["time"],
                                      self.sent_log[op.expected_index]["end_time"]))
            if op.expected_index is not None:
                group = self.sent_log[op.expected_index].get("group", op.expected_index // FULL_GROUP_LEN)
            rows.append((op.expected_char or "–", op.received_char or "–",
                         " " if op.kind == align.OpKind.MATCH and not late else "^", group))
            if op.kind in (align.OpKind.MATCH, align.OpKind.SUBSTITUTE):
                expected_index, received_index = op.expected_index, op.received_index
                if expected_index is None or received_index is None:
                    continue  # bei MATCH und SUBSTITUTE nie der Fall
                expected_char = op.expected_char or ""
                typed_char = op.received_char
                correct = op.kind == align.OpKind.MATCH
                play_end = self.sent_log[expected_index]["end_time"]
                typed_time = self.typed_log[received_index]["time"]
                sent_wpm = self.sent_log[expected_index].get("wpm", self.wpm)
                # Zeichen, die die Taste hinter dem Tonende kam; auch für zu späte Tasten,
                # sonst fehlten gerade die größten Rückstände.
                lag_chars = (typed_time - play_end) * tempo.effective(sent_wpm, getattr(self, "fw", None)) * 5 / 60 \
                    if typed_time >= play_end else None
                if not plausible(typed_time, play_end):
                    # Vorausgeraten oder viel zu spät: verpasst plus überzählig.
                    self.session_stats.record_char(expected_char, "", False, 0.0, 0.0, cause="late",
                                                   lag_chars=lag_chars)
                    extra += 1
                    continue
                previous_key = self.typed_log[received_index - 1]["time"] if received_index else None
                latency = char_latency(typed_time, play_end, previous_key)
                since_start = tone_seconds(expected_char, sent_wpm) + (latency or 0.0)
                self.session_stats.record_char(
                    expected_char, typed_char, correct, since_start,
                    effective_wpm(expected_char, since_start, sent_wpm), latency=latency,
                    cause="swap" if expected_index in swapped else None,
                    lag_chars=None if latency is None else lag_chars
                )
            elif op.kind == align.OpKind.DELETE:
                self.session_stats.record_char(op.expected_char or "", "", False, 0.0, 0.0)
            else:
                # INSERT: Taste ohne gesendetes Zeichen; keinem Zeichen
                # zuzuordnen, zählt aber für den Aufstieg als Fehler.
                extra += 1

        self.full_rows = rows
        self.full_button.config(state="normal" if rows else "disabled")
        self._render_full()
        tail = rows[-DIFF_TAIL:]
        if tail:
            blocks = []
            for start in range(0, len(tail), DIFF_LINE):
                line = tail[start:start + DIFF_LINE]
                blocks.append(
                    f"{tr('gesendet'):<10}" + " ".join(r[0] for r in line)
                    + f"\n{tr('getippt'):<10}" + " ".join(r[1] for r in line)
                    + "\n" + (" " * 10 + " ".join(r[2] for r in line)).rstrip())
            legend = ""
            if getattr(self, "content", "chars") == "numbers" and self.number_meanings:
                # Die letzten Zahlen mit ihrer Bedeutung, damit man Rapport, Zone
                # und Frequenz im Kopf auseinanderhält.
                last = self.number_meanings[-NUMBER_LEGEND:]
                legend = "\n\n" + tr("Bedeutung:") + " " + " · ".join(f"{token} = {meaning}" for token, meaning in last)
            self.diff_var.set("\n\n".join(blocks)
                              + "\n" + " " * 10 + tr("– fehlt/zu viel, ^ falsch oder nicht rechtzeitig") + legend)
        summary = self.session_stats.summary()
        if getattr(self, "content", "chars") == "chars":  # Klartext ist vorhersagbarer
            self.koch_result = (self.charset, max(summary["correct"] - extra, 0), summary["total"])
        self.stats_panel.refresh(summary, self.session_stats.char_rows())
        # Überzählige Tasten zählen für Lektion und Diplome als Fehler;
        # „completed“: bis zum Ende der eingestellten Dauer, nicht von Hand gestoppt.
        result = {"extra_keys": extra, "completed": self.finishing}
        if self.band_tracked:
            result.update(band_gain_min=self.band_gain_min, band_min=self.band_rank_min)
        path = self.session_stats.finalize(result)
        self._remember_result(self.session_stats, summary, extra_keys=extra, completed=self.finishing)
        self.stats_panel.show_saved(path, self.session_stats.log_error)
        self.session_stats = None

    def show_full(self):
        """Die ganze letzte Sitzung in einem eigenen Fenster (auch für den
        Beamer): gesendet, getippt und Fehler, nach Gruppen gegliedert;
        wahlweise nur der gesendete Text zum Vergleichen mit dem Zettel."""
        if self.full_window is not None:
            self.full_window.lift()
            return
        window = tk.Toplevel(self.root)
        window.title(tr("Am Stück – ganze Auswertung"))
        window.geometry(theme.scaled_geometry(window, 900, 600))
        window.configure(background=theme.BG)
        family = tkfont.nametofont("TkFixedFont", root=window).actual("family")
        size, low, high, _ = FULL_FONT
        self.full_font = tkfont.Font(root=window, family=family, size=theme.scaled_size(size, low, high))
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="A−", width=3, command=lambda: self.zoom_full(-1)).pack(side="left")
        ttk.Button(bar, text="A+", width=3, command=lambda: self.zoom_full(1)).pack(side="left", padx=(4, 0))
        ttk.Button(bar, text=tr("Kopieren"), command=self.copy_full).pack(side="left", padx=(12, 0))
        self.sent_only_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=tr("Nur gesendeter Text"), variable=self.sent_only_var,
                        command=self._render_full).pack(side="left", padx=(12, 0))
        self.full_note_var = tk.StringVar(value="")
        theme.hint(bar, textvariable=self.full_note_var).pack(side="left", padx=(12, 0))
        text = tk.Text(frame, font=self.full_font, wrap="none", padx=10, pady=10)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        text.tag_configure("error", foreground=theme.ERROR)
        text.tag_configure("number", foreground=theme.MUTED)
        # Umbruch nach der Fensterbreite: bei geänderter Breite neu aufbauen.
        text.bind("<Configure>", lambda e: self._render_full(only_if_resized=True))
        window.bind("<Key>", self._on_full_key)
        window.protocol("WM_DELETE_WINDOW", self.close_full)
        self.full_text = text
        self.full_window = window
        self.full_width = None
        self._render_full()

    def close_full(self):
        """Schließt das Fenster mit der ganzen Auswertung."""
        if self.full_window is not None:
            self.full_window.destroy()
        self.full_window = None

    def _full_columns(self) -> int:
        """So viele Zeichen passen neben die Gruppennummer in eine Zeile."""
        width = self.full_text.winfo_width()
        if width <= 1:  # noch nicht angezeigt
            width = 880
        return max((width - 40) // max(self.full_font.measure("0"), 1) - 6, 10)

    def _render_full(self, only_if_resized=False):
        """Füllt das Auswertungsfenster neu (nach Gruppen gegliedert, auf die
        Fensterbreite umbrochen, Fehler markiert); mit `only_if_resized` nur, wenn
        sich die Breite geändert hat."""
        if self.full_window is None:
            return
        columns = self._full_columns()
        if only_if_resized and columns == self.full_width:
            return
        self.full_width = columns
        text = self.full_text
        text.config(state="normal")
        text.delete("1.0", "end")
        sent_only = self.sent_only_var.get()
        rows = [row for row in self.full_rows if row[0] != "–"] if sent_only else self.full_rows
        for number, sent, typed, marks in grouped_lines(rows, columns):
            prefix = f"{number:>4}  "
            text.insert("end", prefix, ("number",))
            text.insert("end", sent + "\n")
            if sent_only:
                continue
            line = int(text.index("end-1c").split(".")[0])
            text.insert("end", " " * len(prefix) + typed + "\n")
            text.insert("end", " " * len(prefix) + marks + "\n\n")
            for column, mark in enumerate(marks):
                if mark == "^":
                    for row in (line, line + 1):
                        text.tag_add("error", f"{row}.{len(prefix) + column}")
        if not self.full_rows:
            text.insert("end", tr("Erscheint nach dem Stoppen."))
        text.config(state="disabled")
        self.full_note_var.set("" if sent_only or not self.full_rows
                               else tr("– fehlt/zu viel, ^ falsch oder nicht rechtzeitig"))

    def _on_full_key(self, event):
        if event.keysym in ("plus", "KP_Add"):
            self.zoom_full(1)
        elif event.keysym in ("minus", "KP_Subtract"):
            self.zoom_full(-1)

    def zoom_full(self, direction: int):
        """Schrift im Auswertungsfenster eine Stufe größer (1) oder kleiner (−1)."""
        size, low, high, step = FULL_FONT
        self.full_font.configure(size=min(max(self.full_font.cget("size") + direction * step, low), high))
        self._render_full()

    def copy_full(self):
        """Kopiert den Inhalt des Auswertungsfensters in die Zwischenablage."""
        if not self.full_rows:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.full_text.get("1.0", "end").rstrip() + "\n")
        self.full_note_var.set(tr("In die Zwischenablage kopiert."))

    def on_close(self):
        """Programmende: Wiedergabe beenden und den Durchgang speichern. Wie ein Stopp von
        Hand: Gerade erst gesendete Zeichen zählen nicht als verpasst."""
        stopped_at = time.time() if self.running else None
        if self.running:
            self.running = False
            if self.play_thread is not None:
                self.play_thread.join(timeout=2)
        self._finalize_session(stopped_at=stopped_at)

    def on_function_key(self, key: str):
        """F5 startet bzw. beendet den Durchgang, F7 zeigt den gehörten Text."""
        if key == "F5":
            self.toggle_running()
        elif key == "F7":
            self.toggle_reveal()

    def on_key(self, event):
        """Esc beendet den Durchgang; jedes andere Morsezeichen wird mit Zeitpunkt
        für die spätere Zuordnung mitgeschrieben."""
        if event.keysym == "Escape":
            if self.running:
                self.stop()
            return
        if not self.running or self.listen:
            return
        typed = event.char.upper()
        if not typed or typed not in MORSE_CODE:
            return
        self.typed_log.append({"char": typed, "time": time.time()})