"""Abschnitt „Auswertungen“ im Statistik-Reiter: Rückstand beim Mitschreiben,
Fehlerarten je Woche, Ermüdung im Durchgang, Verwechslungspaare im Verlauf und
wieder wackelige Zeichen (Zahlen aus core/insights). Jede Auswertung sagt in
Worten, was sie zeigt, und schweigt, solange die Daten nicht reichen. Alles
steht auch in `spoken()` für die Vorlese-Taste F11 und den Knopf oben, weil
Screenreader die Tk-Texte nicht lesen."""
import sys
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Optional

from morsetrainer import i18n
from morsetrainer.core import errorlog, insights, stats
from morsetrainer.core.morse import display_text
from morsetrainer.i18n import N_, number, tr
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.help_window import HelpWindow
from morsetrainer.widgets.ui_widgets import ScrollableFrame, focus_keeper
from morsetrainer.widgets.stats_widget import MODE_NAMES

CAUSE_NAMES = {stats.HEARD: N_("verwechselt"), insights.SWAPPED: N_("vertauscht"),
               insights.UNRECOGNISED: N_("nicht erkannt")}
VERDICT_WORDS = {insights.LESS: N_("seltener"), insights.MORE: N_("häufiger"), insights.SAME: N_("unverändert"),
                 insights.UNSURE: N_("kein sicherer Unterschied")}
CHAR_WORDS = {insights.LESS: N_("weniger Fehler"), insights.MORE: N_("mehr Fehler"), insights.SAME: N_("unverändert"),
              insights.UNSURE: N_("kein sicherer Unterschied")}


# Zahlen einer Paar- oder Zeichenzeile stehen eingerückt unter dem Urteil, damit die Zeile
# nicht mitten im Urteil umbricht.
DETAIL_INDENT = "    "


def _pct(share: float) -> int:
    """Prozent ohne auf 100 zu runden, solange es Fehler gab (wie die Vergleichszeile)."""
    return 100 if share >= 100 else min(int(share + 0.5), 99)


def _chars(chars) -> str:
    return " ".join(display_text(ch) for ch in chars)


def lag_text(lag: dict) -> str:
    """„Rückstand am Stück (Median der Durchgänge): letzte 14 Tage: 1,4 Zeichen, 92 % richtig,
    3 % nicht getippt (aus 6 Durchgängen), früher: …“ oder ""."""
    parts = []
    for key, label in (("recent", tr("letzte {days} Tage").format(days=insights.RECENT_DAYS)),
                       ("before", tr("früher"))):
        values = lag[key]
        if len(values) >= insights.MIN_LAG_SESSIONS:
            text = tr("{label}: {n} Zeichen").format(label=label, n=number(insights.median(values), 1))
            accuracy = lag.get("accuracy", {}).get(key)
            if accuracy is not None:
                text += ", " + tr("{pct} % richtig").format(pct=_pct(accuracy))
            untyped = lag.get("untyped", {}).get(key)
            if untyped is not None:
                # Nie „0 %“, solange es welche gab, und nie „100 %“ (wie bei der Trefferquote).
                text += ", " + (tr("unter 1 % nicht getippt") if 0 < untyped < 0.5
                                else tr("{pct} % nicht getippt").format(pct=_pct(untyped)))
            parts.append(text + " " + tr("(aus {n} Durchgängen)").format(n=len(values)))
    if not parts:
        return ""
    return tr("Rückstand am Stück (Median der Durchgänge): {parts}.").format(parts=", ".join(parts))


def _week_label(day) -> str:
    return f"{day.month}/{day.day}" if i18n.LANG == "en" else f"{day.day}.{day.month}."


def _week_line(week: dict, spoken: bool = False) -> str:
    counts = week["counts"]
    total = sum(counts.values())
    head = tr("Woche ab {day}").format(day=_week_label(week["first"]))
    if week["current"]:
        head += " " + tr("(läuft noch)")
    if week.get("partial"):
        head += " " + tr("(unvollständig, Daten erst ab Wochenmitte)")
    if total < insights.MIN_WEEK_ERRORS:
        return f"{head}: " + tr("{n} Fehler (zu wenige für eine Aufteilung)").format(n=total)
    shares = ", ".join(f"{tr(CAUSE_NAMES.get(cause, cause))} {_pct(count / total * 100)} %"
                       for cause, count in sorted(counts.items(), key=lambda item: -item[1]))
    rate = total / week["chars"] * 100 if week["chars"] else 0
    line = f"{head}: " + tr("{rate} Fehler je 100 Zeichen, davon {shares} ({n} Fehler)").format(
        rate=number(rate, 1), shares=shares, n=total)
    top = [ch for ch, n in week["unrecognised"].most_common(insights.WEEK_CHARS_SHOWN)
           if n >= insights.MIN_WEEK_CHAR_ERRORS]
    if top:
        spell = announcer.spell if spoken else display_text  # Satzzeichen liest die Stimme sonst nicht
        line += "; " + tr("nicht erkannt vor allem: {chars}").format(chars=", ".join(spell(ch) for ch in top))
    return line


def _overview_line(week: dict) -> str:
    total = sum(week["counts"].values())
    head = tr("Woche ab {day}").format(day=_week_label(week["first"]))
    if week["current"]:
        head += " " + tr("(läuft noch)")
    if week.get("partial"):
        head += " " + tr("(unvollständig)")
    if not week["chars"]:
        return f"{head}: " + tr("{n} Fehler").format(n=total)
    return f"{head}: " + tr("{pct} % richtig").format(pct=_pct((1 - total / week["chars"]) * 100)) + ", " + tr(
        "{rate} Fehler je 100 Zeichen ({n} Fehler bei {chars} Zeichen)").format(
        rate=number(total / week["chars"] * 100, 1), n=total, chars=week["chars"])


def overview_text(weeks: list) -> str:
    """Eine Zeile je Woche mit der Fehlerrate insgesamt, ohne Aufteilung nach Art:
    „Woche ab 12.10.: 92 % richtig, 7,5 Fehler je 100 Zeichen (273 Fehler bei 3640 Zeichen)“."""
    return "\n".join(_overview_line(week) for week in weeks)


def causes_text(weeks: list) -> str:
    """Eine Zeile je Woche: „Woche ab 12.10.: 7,5 Fehler je 100 Zeichen, davon nicht erkannt
    86 %, verwechselt 14 % (273 Fehler); nicht erkannt vor allem: 6, X“."""
    return "\n".join(_week_line(week) for week in weeks)


def fatigue_text(data: dict) -> str:
    """Erstes, mittleres und letztes Drittel samt Urteil; "" bei zu wenigen Durchgängen."""
    if data["sessions"] < insights.FATIGUE_MIN_SESSIONS:
        return ""
    names = (tr("Erstes Drittel"), tr("Mittleres Drittel"), tr("Letztes Drittel"))
    shares, lines = [], []
    for name, part in zip(names, data["thirds"]):
        total = part["good"] + part["wrong"]
        if not total:
            return ""
        share = part["good"] / total * 100
        shares.append(share)
        latency = insights.median(part["latencies"])
        reaction = "" if latency is None else ", " + tr("Reaktion {s} s").format(s=number(latency, 2))
        lines.append(f"{name}: " + tr("{pct} % richtig").format(pct=_pct(share)) + reaction)
    drop = insights.fatigue_drop(data)
    if drop is None:
        return "\n".join(lines)
    mean, low, high = drop
    lines.append(tr("Erstes minus letztes Drittel: {mean} Prozentpunkte (zwischen {low} und {high})").format(
        mean=("−" if mean < -0.05 else "") + number(abs(mean), 1), low=_signed(low), high=_signed(high)))
    if data["sessions"] < insights.FATIGUE_VERDICT_SESSIONS:
        verdict = tr("Für ein Urteil zum Nachlassen sind es noch zu wenige Durchgänge (ab {n}).").format(
            n=insights.FATIGUE_VERDICT_SESSIONS)
    elif low > 0:
        verdict = tr("Zum Ende lässt es nach: kürzere Durchgänge oder eine Pause in der Mitte könnten sich lohnen.")
    elif high < 0:
        verdict = tr("Gegen Ende klappt es besser, kein Nachlassen.")
    else:
        verdict = tr("Kein sicheres Nachlassen erkennbar.")
    return "\n".join(lines + [verdict])


def mode_label(mode: str) -> str:
    """Name des Übungsmodus; unbekannte Modi zeigen ihren Schlüssel."""
    return tr(MODE_NAMES[mode]) if mode in MODE_NAMES else mode or tr("Übung")


def fatigue_blocks(by_mode: dict) -> list:
    """[(Modus, Text)] je Modus mit genug Durchgängen (fatigue_text, leere fallen weg)."""
    blocks = [(mode, fatigue_text(part)) for mode, part in by_mode.items()]
    return [(mode, text) for mode, text in blocks if text]


def fatigue_text_by_mode(blocks: list) -> str:
    """Je Modus eine Überschrift mit den Dritteln und dem Urteil darunter; "" ohne Block."""
    return "\n".join(f"{mode_label(mode)}:\n{text}" for mode, text in blocks)


def _signed(value: float) -> str:
    """„+6“ oder „−2“ (ganze Prozentpunkte)."""
    rounded = round(value)
    return ("+" if rounded >= 0 else "−") + str(abs(rounded))


def _pair_line(row: dict, spoken: bool = False) -> str:
    spell = announcer.spell if spoken else display_text
    sent, typed = spell(row["sent"]), spell(row["typed"])
    name = tr("{sent} als {typed} getippt").format(sent=sent, typed=typed)
    before, recent = row["before"], row["recent"]
    if row["new"]:
        return f"{name}: " + (tr("neu dabei, zuletzt {recent} %").format(recent=number(recent, 0))
                              if recent is not None else tr("neu dabei, {n}-mal verwechselt").format(n=row["count"]))
    if before is None or recent is None:
        return f"{name}: " + tr("{n}-mal verwechselt, für den Vergleich zu wenig Daten").format(n=row["count"])
    word = tr(VERDICT_WORDS[insights.pair_verdict(row)])
    detail = tr("früher {before} % ({k_before} von {n_before}), zuletzt {recent} % ({k_recent} von {n_recent})").format(
        before=number(before, 0), recent=number(recent, 0), n_before=row["n_before"],
        n_recent=row["n_recent"], k_before=row["k_before"], k_recent=row["k_recent"])
    return f"{name}: {detail}: {word}" if spoken else f"{name}: {word}\n{DETAIL_INDENT}{detail}"


def pairs_text(rows: list, spoken: bool = False) -> str:
    """Eine Zeile je Richtung, die beiden Richtungen eines Paares untereinander:
    „D als U getippt: seltener“ und darunter eingerückt „früher 18 % (7 von 40), zuletzt 9 % (5 von 52)“
    (für die Stimme in einer Zeile: „D als U getippt: früher …: seltener“)."""
    return "\n".join(_pair_line(row, spoken) for row in rows)


def pair_chars(rows: list) -> str:
    """Die Zeichen der angezeigten Paare, jedes einmal."""
    chars = []
    for row in rows:
        for ch in (row["sent"], row["typed"]):
            if ch not in chars:
                chars.append(ch)
    return "".join(chars)


def chars_text(rows: list, spoken: bool = False) -> str:
    """Je Zeichen „6: kein sicherer Unterschied“ und darunter eingerückt „früher 51 % falsch (55 von 108),
    zuletzt 43 % (39 von 90)“ (für die Stimme in einer Zeile: „6: früher …: kein sicherer Unterschied“); die schwächsten Zeichen zuerst."""
    lines = []
    for row in rows:
        name = announcer.spell(row["char"]) if spoken else display_text(row["char"])
        name += f" ({mode_label(row['mode'])})"
        word = tr(CHAR_WORDS[row["verdict"]])
        detail = tr(
            "früher {before} % falsch ({k_before} von {n_before}), zuletzt {recent} % ({k_recent} von {n_recent})"
        ).format(before=number(row["before"], 0), recent=number(row["recent"], 0), n_before=row["n_before"],
                 n_recent=row["n_recent"], k_before=row["k_before"], k_recent=row["k_recent"])
        lines.append(f"{name}: {detail}: {word}" if spoken else f"{name}: {word}\n{DETAIL_INDENT}{detail}")
    return "\n".join(lines)


def wobbly_text(rows: list) -> str:
    """„6 (Fach 5 → 1), X (Fach 4 → 2)“ oder ""."""
    return ", ".join(tr("{char} (Fach {best} → {box})").format(char=display_text(ch), best=best, box=box)
                     for ch, best, box in rows)


SECTION_KEYS = ("lag", "causes", "fatigue", "pairs", "chars", "wobbly")


class InsightsPanel:
    """Karte mit den Auswertungen; `refresh()` liest die Daten neu."""
    def __init__(self, parent, on_drill=None):
        """`on_drill(chars, meldung)`: Übung mit diesen Zeichen starten (die Meldung
        sagt, was fehlt, wenn es zu wenige sind)."""
        self.on_drill = on_drill
        self.locked = False
        self.root = parent.winfo_toplevel()
        self.window = None  # das Fenster mit den Einzelheiten, solange es offen ist
        self.restore_focus: Optional[Callable[[], None]] = None  # gibt den Fokus von vor dem Öffnen zurück
        self.help_open = False
        self.help_button = None
        self.explanations = []  # (Text, Zahlenzeile davor): Erklärung steht direkt darunter
        self.vars = {}
        self.buttons = {}
        self.drill = {"pairs": "", "weak": ""}
        box = theme.card(parent, tr("Auswertungen"))
        # Oben ein Bedienelement: Der Sprung aus der Sprungzeile landet hier, im Blick, und die
        # Sprachausgabe bekommt die Texte, die Screenreader in Tk-Beschriftungen nicht lesen.
        ttk.Button(box, text=tr("Auswertungen vorlesen"), command=self.speak).pack(anchor="w")
        ttk.Label(box, text=tr("Fehlerrate je Woche (letzte {weeks} Wochen)").format(weeks=insights.WEEKS_SHOWN),
                  font=theme.HEADING).pack(anchor="w", pady=(6, 0))
        self.overview_var = tk.StringVar(value="")
        theme.fit_wrap(ttk.Label(box, textvariable=self.overview_var, justify="left"), 560).pack(
            anchor="w", pady=(2, 0))
        theme.hint(box, wrap=560, text=tr(
            "Weniger ist besser. Die Rate hängt auch von Tempo, Zeichensatz und Übungsart ab; die erste Woche "
            "ist oft unvollständig. Rückstand, Fehlerarten, Ermüdung, Verwechslungspaare und wackelige Zeichen "
            "stehen in den Einzelheiten.")).pack(anchor="w", pady=(2, 0))
        if on_drill is not None:
            for drill in ("weak", "pairs"):
                button = ttk.Button(box, command=lambda kind=drill: self._start_drill(kind))
                button.pack(anchor="w", pady=(6, 0))
                self.buttons[drill] = button
        details = ttk.Button(box, text=tr("Einzelheiten …"), command=self.open_details)
        details.pack(anchor="w", pady=(6, 0))
        announcer.name(details, tr("Einzelheiten zu den Auswertungen öffnen"))
        self.card = box

    def open_details(self) -> None:
        """Eigenes Fenster mit allen Auswertungen; ein zweiter Aufruf holt es nach vorn."""
        if self.window is not None:
            self.window.lift()
            self.window.focus_force()
            return
        self.restore_focus = focus_keeper(self.root)
        self.window = window = tk.Toplevel(self.root)
        window.title(tr("Auswertungen – Einzelheiten"))
        window.configure(background=theme.BG)
        window.transient(self.root)
        window.geometry(theme.scaled_geometry(window, 640, 640))
        outer = ttk.Frame(window, padding=12)
        outer.pack(fill="both", expand=True)
        bar = ttk.Frame(outer)  # zuerst gepackt: bleibt auch auf kleinem Bildschirm sichtbar
        bar.pack(side="bottom", fill="x", pady=(10, 0))
        close = ttk.Button(bar, text=tr("Schließen"), style="Accent.TButton", command=self.close_details)
        close.pack(side="right")
        holder = ttk.Frame(outer)
        holder.pack(side="top", fill="both", expand=True)
        self._build_details(ScrollableFrame(holder).inner)
        window.bind("<Escape>", lambda e: self.close_details())
        window.bind("<F11>", lambda e: self.speak())
        window.protocol("WM_DELETE_WINDOW", self.close_details)
        self.refresh()
        close.focus_set()
        announcer.say(tr("Einzelheiten zu den Auswertungen. F11 liest sie vor, Escape schließt."))

    def close_details(self) -> None:
        if self.window is None:
            return
        self.window.destroy()
        self.window = None
        self.vars, self.explanations, self.help_button = {}, [], None
        self.restore_focus()

    def _build_details(self, box) -> None:
        theme.hint(box, wrap=560, text=tr(
            "Die Auswertungen füllen sich mit dem Üben; was noch fehlt, steht jeweils dabei.")).pack(anchor="w")
        # Die Erklärtexte (zusammen über 3000 Zeichen) stehen zugeklappt; ein Schalter zeigt alle.
        self.help_open = False
        self.help_button = ttk.Button(box, style="Flat.TButton", command=self._toggle_help)
        self.help_button.pack(anchor="w", pady=(2, 0))
        announcer.name(self.help_button, tr("Erklärungen zu den Auswertungen"),
                       value=lambda: tr("aufgeklappt") if self.help_open else tr("zugeklappt"))
        sections = (
            ("lag", tr("Rückstand beim Mitschreiben"), tr(
                "So viele Zeichen hängst du im Reiter Am Stück hinter dem Ton her. Mehr Rückstand heißt, dass du "
                "mit Abstand mitschreibst wie beim Kopf-Hören; entscheidend ist, dass die Trefferquote dabei hält. "
                "Gezählt werden nur Durchgänge, die den Rückstand aufgezeichnet haben, auch zu späte Tasten; jeder "
                "Durchgang zählt einmal (Median seiner Zeichen), ein Vergleich braucht {n} Durchgänge je Seite. "
                "Zeichen ohne Taste fehlen im Median; ihr Anteil steht dabei.").format(n=insights.MIN_LAG_SESSIONS),
             tr("Noch keine Messung: übe im Reiter Am Stück.")),
            ("causes", tr("Fehlerarten je Woche (letzte {weeks} Wochen)").format(weeks=insights.WEEKS_SHOWN), tr(
                "Verwechselt: ein anderes Zeichen getippt. Vertauscht: zwei Zeichen in falscher Reihenfolge. Nicht "
                "erkannt: nichts getippt, zu spät oder erst nach Wiederholung. Viel „nicht erkannt“ ist am Anfang "
                "normal; sinkt die Rate je 100 Zeichen, erkennst du mehr. Ein Wechsel der Übungsart (freie Übung, "
                "Tagesübung mit schwachen Zeichen), der Modi, des Tempos oder der Lektion verändert die Rate. Die erste "
                "Woche ist oft unvollständig. Wenn aus Aussetzern Verwechslungen werden, hörst du die Zeichen schon, "
                "trennst sie aber noch nicht sicher."),
             tr("Noch keine Fehler in den letzten Wochen.")),
            ("fatigue", tr("Ermüdung im Durchgang"), tr(
                "Alle Durchgänge ab {n} Zeichen, jeder in drei Teile geteilt, je Übungsmodus zusammengezählt. Das erste Drittel fällt "
                "oft besser aus (Aufwärmen, bekannte Zeichen). Die Reaktion stammt nur aus Einzelzeichen. Die Spanne "
                "in Klammern ist das 95-%-Intervall über die Durchgänge; ein Urteil gibt es erst ab {verdict} "
                "Durchgängen und nur, wenn die Spanne die Null nicht einschließt. Tempo und Zeichensatz passen sich "
                "beim Üben an, der Vergleich ist ein Anhaltspunkt.").format(
                n=insights.FATIGUE_MIN_CHARS, verdict=insights.FATIGUE_VERDICT_SESSIONS),
             tr("Noch zu wenige lange Durchgänge (ab {n} Durchgängen in einem Modus mit je mindestens {chars} Zeichen).").format(
                 n=insights.FATIGUE_MIN_SESSIONS, chars=insights.FATIGUE_MIN_CHARS)),
            ("pairs", tr("Verwechslungspaare im Verlauf"), tr(
                "Wie oft du ein Zeichen für ein anderes getippt hast. „6 als B getippt“ mit „zuletzt 14 %“ heißt: Von 100 "
                "gesendeten 6 hast du 14-mal B getippt. In Klammern steht, wie oft das war und von wie vielen. „Zuletzt“ sind die "
                "letzten {days} Tage, „früher“ die Zeit davor (bis {total} Tage zurück). Seltener ist besser. Ein "
                "Unterschied zählt erst, wenn er sich vom Zufall abhebt; sonst steht „kein sicherer Unterschied“. Andere "
                "Fehler (nichts getippt, vertauscht) zählen hier nicht, sie zeigt „Zeichen im Verlauf“. Ein Tempowechsel "
                "dazwischen verfälscht den Vergleich, und ein Zeichen, das gerade neu geübt wird, sieht kurz schlechter "
                "aus. Zeichen, die früher nicht vorkamen, sind „neu dabei“.").format(
                days=insights.RECENT_DAYS, total=insights.INSIGHT_DAYS),
             tr("Noch keine Verwechslungen zum Vergleichen.")),
            ("chars", tr("Zeichen im Verlauf"), tr(
                "Wie oft ein Zeichen falsch war, gleich welche Fehlerart (verwechselt, vertauscht, nichts getippt). "
                "Bei der 6 heißt „zuletzt 39 % (91 von 235)“: Von 235 gesendeten 6 war die Antwort 91-mal falsch. "
                "Verglichen werden die letzten {days} Tage mit der Zeit davor. Gezeigt werden Zeichen mit mindestens {n} "
                "Antworten in beiden Zeiträumen, die schwächsten zuerst, höchstens {shown}. Je Übungsmodus gerechnet, "
                "denn dasselbe Zeichen ist einzeln, in Gruppen und am Stück verschieden schwer. Ein Unterschied "
                "zählt erst, wenn er sich über die Durchgänge hinweg vom Zufall abhebt, dafür braucht es "
                "mindestens {sessions} Durchgänge je Zeitraum.").format(
                days=insights.RECENT_DAYS, n=insights.CHAR_MIN_CASES, shown=insights.CHARS_SHOWN,
                sessions=insights.CLUSTER_MIN_SESSIONS),
             tr("Noch kein Zeichen hat auf beiden Seiten genug Antworten zum Vergleichen.")),
            ("wobbly", tr("Wieder wackelig"), tr(
                "Zeichen, die in der Lernkartei schon in Fach 3 oder höher lagen und um mindestens zwei Fächer "
                "zurückgestuft wurden, und zwar an mindestens zwei verschiedenen Tagen nicht sicher waren (ein einzelner "
                "schlechter Tag kann Zufall sein). Sie sind keine Anfänger-Fehler, sondern Zeichen, die einmal saßen; "
                "ein paar Wiederholungen bringen sie meist zurück. Ein Rückfall um nur ein Fach zählt nicht, er ist normal."),
             tr("Kein Zeichen ist aus Fach 3 oder höher um zwei Fächer zurückgefallen.")),
        )
        for key, heading, explanation, empty in sections:
            ttk.Label(box, text=heading, font=theme.HEADING).pack(anchor="w", pady=(6, 0))
            var = tk.StringVar(value="")
            self.vars[key] = (var, empty)
            numbers = theme.fit_wrap(ttk.Label(box, textvariable=var, justify="left"), 560)
            numbers.pack(anchor="w", pady=(2, 0))
            self.explanations.append((theme.hint(box, wrap=560, text=explanation), numbers))
        self._show_help()

    def _show_help(self) -> None:
        """Erklärtexte ein- oder ausblenden, Beschriftung des Schalters nachführen."""
        self.help_button.config(text=tr("▾ Was die Zahlen bedeuten") if self.help_open
                                else tr("▸ Was die Zahlen bedeuten"))
        for label, numbers in self.explanations:
            if self.help_open:
                label.pack(anchor="w", pady=(2, 0), after=numbers)
            else:
                label.pack_forget()
        self._label_buttons()

    def _toggle_help(self) -> None:
        self.help_open = not self.help_open
        self._show_help()
        announcer.say(tr("Erklärungen aufgeklappt.") if self.help_open else tr("Erklärungen zugeklappt."))

    def _label_buttons(self) -> None:
        labels = {"pairs": tr("Diese Zeichen gezielt üben: {chars}"),
                  "weak": tr("Nicht erkannte Zeichen gezielt üben: {chars}")}
        for drill, button in self.buttons.items():
            chars = self.drill[drill]
            button.config(text=labels[drill].format(chars=_chars(chars)) if chars
                          else labels[drill].replace(": {chars}", ""),
                          state="disabled" if self.locked or len(chars) < 2 else "normal")

    def _start_drill(self, drill: str) -> None:
        message = (tr("Noch zu wenige Verwechslungen zum gezielten Üben.") if drill == "pairs"
                   else tr("Noch zu wenige nicht erkannte Zeichen zum gezielten Üben."))
        self.close_details()  # die Übung läuft im Hauptfenster; die Einzelheiten stehen dann im Weg
        self.on_drill(self.drill[drill], message)

    def set_locked(self, locked: bool) -> None:
        """Während eines Durchgangs sind die Übungsknöpfe gesperrt."""
        self.locked = locked
        self._label_buttons()

    @staticmethod
    def _texts() -> dict:
        """Die Texte der Abschnitte; ein Abschnitt, der scheitert, bleibt leer (und steht im
        Fehlerprotokoll), die anderen laufen weiter."""
        version = getattr(HelpWindow, "version", None) or ""
        texts = {}

        def guarded(key, make):
            try:
                texts[key] = make()
            except Exception:
                errorlog.record(*sys.exc_info(), version=version)
                texts[key] = None

        try:
            data = insights.load()
        except Exception:
            errorlog.record(*sys.exc_info(), version=version)
            data = None
        if data is None:
            return {key: None for key in ("overview", *SECTION_KEYS)}
        pairs = []
        weeks = []
        char_rows = []
        guarded("lag", lambda: lag_text(insights.lag_chars(data)))
        fatigue = []

        def make_fatigue():
            fatigue.extend(fatigue_blocks(insights.fatigue_by_mode(data)))
            return fatigue_text_by_mode(fatigue)
        guarded("fatigue", make_fatigue)

        def make_overview():
            weeks.extend(insights.causes_by_week(data))
            return overview_text(weeks)

        def make_pairs():
            pairs.extend(insights.confusion_trend(data))
            return pairs_text(pairs)
        def make_chars():
            char_rows.extend(insights.char_trend(data))
            return chars_text(char_rows)
        guarded("overview", make_overview)
        guarded("causes", lambda: None if texts["overview"] is None else causes_text(weeks))
        guarded("pairs", make_pairs)
        guarded("chars", make_chars)
        guarded("wobbly", lambda: wobbly_text(insights.wobbly()))
        try:
            if not insights.reached_high_box():
                texts["_wobbly_empty"] = tr("Noch kein Zeichen hat Fach 3 erreicht (Wiederholung nach 4 Tagen), "
                                            "deshalb kann noch keines zurückfallen.")
        except Exception:
            errorlog.record(*sys.exc_info(), version=version)
        texts["_pairs"], texts["_weeks"], texts["_chars"] = pairs, weeks, char_rows
        texts["_fatigue"] = fatigue
        try:
            texts["_weak"] = "".join(ch for ch, _n in insights.weak_chars(data))
        except Exception:
            errorlog.record(*sys.exc_info(), version=version)
            texts["_weak"] = ""
        return texts

    def refresh(self):
        texts = self._texts()
        failed = tr("Nicht auswertbar, Einzelheiten im Fehlerprotokoll.")
        overview = texts.get("overview")
        self.overview_var.set(failed if overview is None else overview or tr("Noch keine Fehler in den letzten Wochen."))
        for key, (var, empty) in self.vars.items():
            text = texts.get(key)
            var.set(failed if text is None else text or texts.get("_" + key + "_empty", empty))
        self.drill["pairs"] = pair_chars(texts.get("_pairs", []))
        self.drill["weak"] = texts.get("_weak", "")
        self._label_buttons()

    def spoken_parts(self) -> list:
        """Die Auswertungen für die Stimme: Rückstand, die letzte Fehlerwoche, das Urteil zur
        Ermüdung, die Paare und die wackeligen Zeichen; nur, was Daten hat."""
        texts = self._texts()
        parts = []
        if texts.get("lag"):
            parts.append(texts["lag"])
        weeks = texts.get("_weeks") or []
        if weeks:
            parts.append(_week_line(weeks[-1], spoken=True))
        for mode, text in texts.get("_fatigue") or []:
            parts.append(f"{mode_label(mode)}: " + text.split("\n")[-1])
        if texts.get("_pairs"):
            parts.extend(_pair_line(row, spoken=True) for row in texts["_pairs"])
        if texts.get("_chars"):
            parts.extend(chars_text(texts["_chars"][:3], spoken=True).split("\n"))
        if texts.get("wobbly"):
            parts.append(tr("Wieder wackelig: ") + ", ".join(
                tr("{char} von Fach {best} auf {box}").format(char=announcer.spell(ch), best=best, box=box)
                for ch, best, box in insights.wobbly()))
        return parts

    def spoken(self) -> str:
        """Alle Auswertungen als Sätze; mit Titel, oder der Hinweis, dass noch nichts da ist."""
        parts = self.spoken_parts()
        return announcer.sentences([tr("Auswertungen")] + (parts or [tr("Noch keine Auswertungen.")]))

    def speak(self) -> None:
        announcer.say(self.spoken())
