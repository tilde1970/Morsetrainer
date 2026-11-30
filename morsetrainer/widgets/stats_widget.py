"""Gemeinsames Tk-Element für Trefferquote, effektives Tempo und die
Fehlertabelle je Zeichen. Dient sowohl der Statistik eines laufenden
Durchgangs als auch der Gesamtstatistik, damit das Layout einheitlich ist
und nicht doppelt gebaut wird."""
import tkinter as tk
from tkinter import ttk

from morsetrainer.core import insights, stats
from morsetrainer.core.morse import display_text
from morsetrainer.i18n import N_, number, tr
from morsetrainer.widgets import announcer, theme


NEW_CHARS_SHOWN = 6  # so viele neue Zeichen nennt die Vergleichszeile
# Modus-Namen der Vergleichszeile (Schlüssel der Durchgänge); unbekannte Modi fehlen dort.
VERDICT_WORDS = {insights.LESS: N_("weniger Fehler"), insights.MORE: N_("mehr Fehler"),
                 insights.SAME: N_("unverändert"), insights.UNSURE: N_("kein sicherer Unterschied")}
MODE_NAMES = {"single": N_("Einzeln"), "group": N_("Gruppen"), "continuous": N_("Am Stück"),
              "callsign": N_("Rufzeichen"), "word": N_("Wörter"), "network": N_("Netzwerk")}


def _percent(accuracy: float) -> int:
    """Nie auf 100 % runden, solange es Fehler gab."""
    return 100 if accuracy >= 100 else min(int(accuracy + 0.5), 99)


def modes_text(comparison: dict, spoken: bool = False) -> str:
    """„Nach Modus: Am Stück 78 % → 87 %, Einzeln 81 % → 81 %.“ für die Modi, die auf beiden Seiten
    genug Zeichen haben; leer, wenn nur ein Modus geübt wurde (dann steht dasselbe schon oben).
    Der Schnitt über alle Modi hängt davon ab, welche Modi geübt wurden."""
    modes: dict = comparison.get("modes", {})
    if len(modes) < 2:
        return ""
    parts = []
    for mode, name in MODE_NAMES.items():
        sides = modes.get(mode)
        if sides is None:
            continue
        (rg, rw), (bg, bw) = sides[stats.RECENT], sides[stats.BEFORE]
        if min(rg + rw, bg + bw) < stats.MIN_COMPARE_COUNT:
            continue
        before, recent = _percent(bg / (bg + bw) * 100), _percent(rg / (rg + rw) * 100)
        parts.append(tr("{mode} von {before} auf {recent} Prozent").format(mode=tr(name), before=before, recent=recent)
                     if spoken else tr("{mode} {before} % → {recent} %").format(
                         mode=tr(name), before=before, recent=recent))
    if not parts:
        return ""
    return (tr("Nach Modus: ") + ", ".join(parts) + ".") if spoken else (
        tr("Nach Modus (die Gesamtzahl hängt davon ab, welche Modi du geübt hast): ") + ", ".join(parts) + ".")


def verdict_text(comparison: dict) -> str:
    """„Fehlerquote: kein sicherer Unterschied“ (oder weniger/mehr Fehler, unverändert): Urteil
    über die Trefferquote der letzten Tage gegen davor, gerechnet über die Durchgänge
    (insights.cluster_verdict), nicht über die einzelnen Antworten; "" bei weniger als
    insights.CLUSTER_MIN_SESSIONS Durchgängen je Zeitraum."""
    sessions = comparison.get("sessions")
    if not isinstance(sessions, dict) or min(len(sessions[stats.BEFORE]), len(sessions[stats.RECENT])) < insights.CLUSTER_MIN_SESSIONS:
        return ""  # mit so wenigen Durchgängen gäbe es nur „kein sicherer Unterschied“, und das sieht man ohnehin
    verdict = insights.cluster_verdict(list(sessions[stats.BEFORE].values()), list(sessions[stats.RECENT].values()))
    return tr("Fehlerquote: {word}.").format(word=tr(VERDICT_WORDS[verdict]))


def comparison_text(comparison: dict, spoken: bool = False) -> str:
    """„Davor (30 Tage): Reaktion 0,61 s, 88 % richtig (aus 412 Zeichen) · Letzte
    7 Tage: Reaktion 0,48 s, 92 % richtig (aus 96 Zeichen). Reaktion: kleiner ist
    schneller.“ (stats.period_comparison); leer, wenn kein Zeitraum genug
    Zeichen hat. `spoken` (F11): kürzer, ohne die Stichprobe des Vergleichszeitraums
    und ohne den Merksatz."""
    def numbers(period, with_count=True):
        accuracy, latency, _ = stats.period_numbers(period)
        # Nie auf 100 % runden, solange es Fehler gab.
        pct = 100 if accuracy >= 100 else min(int(accuracy + 0.5), 99)
        pieces = [] if latency is None else [tr("Reaktion {s} s").format(s=number(latency, 2))]
        line = ", ".join(pieces + [tr("{pct} % richtig").format(pct=pct)])
        return line + " " + tr("(aus {n} Zeichen)").format(n=period["good"] + period["wrong"]) if with_count else line

    def enough(period):
        return period["good"] + period["wrong"] >= stats.MIN_COMPARE_COUNT

    recent, before = comparison[stats.RECENT], comparison[stats.BEFORE]
    if not enough(recent) and not enough(before):
        return ""
    parts = []
    if enough(before):
        parts.append(tr("Davor ({days} Tage)").format(days=comparison.get("before_days", stats.BEFORE_DAYS)) + ": "
                     + numbers(before, with_count=not spoken))
    head = tr("Letzte {days} Tage").format(days=stats.COMPARE_DAYS)
    if enough(recent):
        parts.append(f"{head}: " + numbers(recent))
    else:
        parts.append(f"{head}: " + (tr("zu wenig Zeichen ({n} von {min})").format(
            n=recent["good"] + recent["wrong"], min=stats.MIN_COMPARE_COUNT)
            if recent["good"] + recent["wrong"] else tr("nicht geübt")))
    # Neue Zeichen drücken den Schnitt; sonst wirkt der Vergleich wie ein Rückschritt.
    fresh = stats.new_chars(comparison) if enough(before) and enough(recent) else []
    by_mode = modes_text(comparison, spoken) if enough(before) and enough(recent) else ""
    verdict = verdict_text(comparison) if enough(before) and enough(recent) else ""
    if verdict:
        by_mode = verdict + (" " + by_mode if by_mode else "")
    if spoken:
        text = ". ".join(parts) + "." + (" " + by_mode if by_mode else "")
        return text + " " + tr("Neue Zeichen machen den Schnitt anfangs langsamer.") if fresh else text
    text = " · ".join(parts) + ". " + tr("Reaktion: kleiner ist schneller.")
    if by_mode:
        text += " " + by_mode
    if fresh:
        letters_first = sorted(fresh, key=lambda char: (not char.isalpha(), char))
        shown = " ".join(letters_first[:NEW_CHARS_SHOWN])
        if len(fresh) > NEW_CHARS_SHOWN:
            shown += " " + tr("und {n} weitere").format(n=len(fresh) - NEW_CHARS_SHOWN)
        text += " " + tr("Neu dabei: {chars}. Neue Zeichen machen den Schnitt anfangs langsamer.").format(chars=shown)
    return text


def trend_text(trend) -> str:
    """„0,61 → 0,48“ (Median der Reaktion davor → jetzt) oder „–“."""
    return "–" if trend is None else f"{number(trend[0], 2)} → {number(trend[1], 2)}"


class StatsPanel:
    """Statistik eines Durchgangs bzw. die Gesamtstatistik: richtig/gesamt,
    effektives Tempo und Tabelle je Zeichen mit Verwechslungen. `compare`
    (Gesamtstatistik): dazu die letzten Tage gegen die davor, gesamt und je
    Zeichen."""
    def __init__(self, parent, title=None, tree_height=8, show_save_label=True, compare=False):
        box = theme.card(parent, title or tr("Statistik (aktueller Durchgang)"))
        summary = ttk.Frame(box)
        summary.pack(fill="x", pady=(0, 6))
        self.stats_var = tk.StringVar(value=tr("{correct} / {total} richtig ({pct} %)").format(correct=0, total=0, pct=0))
        ttk.Label(summary, textvariable=self.stats_var, style="Score.TLabel").pack(anchor="w")
        self.speed_var = tk.StringVar(value=tr("Ø effektive Geschwindigkeit: –"))
        # Unter dem Ergebnis, damit der Umbruch bei großer Schrift vom linken Rand
        # ausgeht (neben ihm ließe sich der Platz erst nach dem Umbruch messen).
        self.speed_label = theme.fit_wrap(ttk.Label(summary, textvariable=self.speed_var), 560)
        self.speed_label.pack(anchor="w")
        self.compare_var = tk.StringVar(value="")
        if compare:
            # Ohne Durchgänge leer und ausgeblendet (sonst bliebe eine Lücke).
            label = theme.fit_wrap(ttk.Label(box, textvariable=self.compare_var, justify="left"), 560)
            self.compare_var.trace_add("write", lambda *_: label.pack(after=summary, anchor="w", pady=(0, 6))
                                       if self.compare_var.get() else label.pack_forget())

        theme.hint(box, text=tr("Zeichen, nach Fehlerquote sortiert – oben steht, was noch Übung braucht")).pack(
            anchor="w")
        self.safe_var = tk.StringVar(value="")
        if compare:
            safe = theme.hint(box, wrap=520, textvariable=self.safe_var)

            def show_safe(*_):
                if self.safe_var.get():
                    safe.pack(anchor="w", before=self.char_tree)
                else:
                    safe.pack_forget()
            self.safe_var.trace_add("write", show_safe)
        columns = ("char", "good", "wrong", "avg_rt", "avg_wpm", "confusions")
        if compare:
            columns = columns[:4] + ("trend",) + columns[4:]
        self.compare = compare
        self.max_rows = tree_height
        self.char_tree = ttk.Treeview(box, columns=columns, show="headings", height=tree_height)
        # Sonst hieße die Tabelle beim Vorlesen wie die Vergleichszeile darüber (rund 330 Zeichen).
        announcer.name(self.char_tree, tr("Zeichen nach Fehlerquote sortiert"))
        headings = {
            "char": tr("Zeichen", context="Spalte"), "good": tr("Richtig"), "wrong": tr("Falsch"),
            "avg_rt": tr("Ø Reaktion (s)"), "avg_wpm": tr("Ø WPM"), "confusions": tr("Verwechselt mit"),
            "trend": tr("davor → jetzt (s)"),
        }
        widths = {"char": 60, "good": 60, "wrong": 55, "avg_rt": 75, "avg_wpm": 60, "confusions": 140, "trend": 110}
        for col in columns:
            self.char_tree.heading(col, text=headings[col])
            self.char_tree.column(col, anchor="w" if col == "confusions" else "center")
        self.char_tree.pack(fill="x", pady=(2, 0))
        theme.fit_columns(self.char_tree, widths)
        theme.hint(box, wrap=520, text=tr(
            "Ø Reaktion: Zeit vom letzten Punkt oder Strich bis zu deiner Taste, Ø WPM: Tempo ab Beginn des "
            "Zeichens (beides nur richtige Antworten). „–“: nicht gemessen, etwa beim Kopfhören.")).pack(
            anchor="w", pady=(2, 0))
        if compare:
            theme.hint(box, wrap=520, text=tr(
                "Reaktion in der Vergleichszeile und in „davor → jetzt“ nur aus Einzelzeichen; kleiner ist "
                "schneller. Davor: die {before} Tage vor den letzten {days}, jetzt: die letzten {days}. Die Spalte zeigt den Median, erst "
                "ab {count} Messungen auf jeder Seite (sonst „–“); kleine Unterschiede sind dort oft Zufall. „Fehlerquote“ "
                "vergleicht die Durchgänge der beiden Zeiträume und nennt einen Unterschied erst, wenn er sich vom "
                "Zufall abhebt. Neue Zeichen machen den Schnitt anfangs langsamer; "
                "das ist normal.").format(
                before=stats.BEFORE_DAYS, days=stats.COMPARE_DAYS, count=stats.MIN_TREND_COUNT)).pack(
                anchor="w", pady=(2, 0))

        self.save_var = tk.StringVar(value="")
        if show_save_label:
            theme.hint(box, textvariable=self.save_var).pack(anchor="w", pady=(4, 0))

    def reset(self):
        """Leert Anzeige und Tabelle (neuer Durchgang)."""
        self.stats_var.set(tr("{correct} / {total} richtig ({pct} %)").format(correct=0, total=0, pct=0))
        self.speed_var.set(tr("Ø effektive Geschwindigkeit: –"))
        self.compare_var.set("")
        self.save_var.set("")
        for item in self.char_tree.get_children():
            self.char_tree.delete(item)

    def refresh(self, summary: dict, rows: list, comparison=None, safe: str = ""):
        """Zeigt `summary` (wie SessionStats.summary()) und die Zeilen `rows` (wie
        char_rows()) an, mit `compare` dazu `comparison`
        (stats.period_comparison) und `safe` (Zeichen, die sicher sitzen)."""
        self.stats_var.set(tr("{correct} / {total} richtig ({pct} %)").format(
            correct=summary["correct"], total=summary["total"], pct=f"{summary['accuracy_pct']:.0f}"))
        if summary["avg_effective_wpm"]:
            speed = tr("Ø effektive Geschwindigkeit: {wpm} WPM").format(wpm=number(summary["avg_effective_wpm"], 1))
        else:
            speed = tr("Ø effektive Geschwindigkeit: –")  # noch nichts gemessen, nicht „0,0 WPM“
        if summary.get("cpm"):
            speed += tr(" · {cpm:.0f} ZpM gemessen").format(cpm=summary["cpm"])
        self.speed_var.set(speed)
        for item in self.char_tree.get_children():
            self.char_tree.delete(item)
        # Reaktion: vom Ende des Zeichens bis zur Eingabe (stats.measured_latency);
        # Reaktion und Tempo nur aus richtigen Antworten. „–“, solange es dafür
        # keinen Wert gibt (Kopfhören, nur Fehler …).
        for char, good, wrong, _total, reaction, avg_wpm, confusions in rows:
            reaction = number(reaction, 2) if reaction is not None else "–"
            avg_wpm = number(avg_wpm, 1) if avg_wpm is not None else "–"
            values = [display_text(char), good, wrong, reaction, avg_wpm, confusions]
            if self.compare:
                values.insert(4, trend_text(stats.char_trend(comparison["chars"], char) if comparison else None))
            self.char_tree.insert("", "end", values=values)
        if self.compare:
            # Die Tabelle der Gesamtstatistik füllt sonst bei Neulingen die erste Seite des Reiters.
            theme.set_tree_rows(self.char_tree, min(max(len(rows), theme.MIN_TREE_ROWS), self.max_rows))
            self.compare_var.set(comparison_text(comparison) if comparison else "")
            self.safe_var.set(tr("Sicher sitzen: {chars}").format(
                chars=" ".join(display_text(ch) for ch in safe)) if safe else "")

    def show_saved(self, session_number, error=None):
        """`session_number`: Nummer des gespeicherten Durchgangs (SessionStats.finalize)."""
        if error:
            self.save_var.set(tr("Protokoll nicht gespeichert: {error}").format(error=error))
        elif session_number is not None:
            self.save_var.set(tr("Gespeichert (Durchgang {number})").format(number=session_number))