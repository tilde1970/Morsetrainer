"""Leiste der Tagesübung über den Reitern.

Ohne laufende Tagesübung: Knopf „▶ Tagesübung“, der Wochenstreifen mit
den Sternen je Tag und dem Stand zum Wochenziel (core/week.py), daneben ein
Hinweis (Wochenrückblick oder wie die letzte Tagesübung ausging).
Während der Tagesübung: die drei Abschnitte, Zeitbalken mit
„6:10 von 10 Min“ und die schon verdienten Sterne – ruhig, ohne
Aufleuchten, damit nichts den Blick vom Hören wegzieht."""
import time
import tkinter as tk
from tkinter import ttk
from typing import Optional

from morsetrainer.core import awards, daily, qso_text, stats, week
from morsetrainer.core.morse import display_text
from morsetrainer.i18n import N_, daily_key, number, skip_key, tr
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.ui_widgets import ScrollableFrame, focus_keeper, wrap_pair

FULL_STAR, EMPTY_STAR = "★", "☆"
BLOCK_LABELS = {daily.WARMUP: N_("Aufwärmen"), daily.MAIN: N_("Hauptteil"), daily.OUTRO: N_("Ausklang"),
                daily.EXTRA: N_("Zugabe")}
STAR_NAMES = {daily.DABEI: N_("Dabei"), daily.SAUBER: N_("Sauber"), daily.WEITER: N_("Fortschritt")}
BAND_TO_NAMES = {"medium": N_("mittel"), "heavy": N_("stark")}
WEEKDAYS = (N_("Mo"), N_("Di"), N_("Mi"), N_("Do"), N_("Fr"), N_("Sa"), N_("So"))
# Eine Serie wird erst ab dieser Länge erwähnt.
STREAK_SHOWN_FROM = 5


def star_text(stars) -> str:
    """Die drei Sterne des Tages als ★/☆ in fester Reihenfolge."""
    return " ".join(FULL_STAR if s in stars else EMPTY_STAR for s in daily.STAR_ORDER)


def open_star_lines(stars, spoken: bool = False) -> list:
    """Wofür es die noch nicht erreichten Sterne gibt, eine Zeile je Stern („★ Sauber: im
    Hauptteil mindestens 50 Zeichen, davon 90 % beim ersten Versuch richtig“, mit ☆ wie in der Sternzeile); ohne Zeichen, wenn
    gesprochen. Die Zahlen kommen aus core/daily."""
    texts = {
        daily.DABEI: tr("alle Blöcke zu Ende und {minutes} Minuten geübt").format(minutes=daily.TOTAL_MINUTES),
        daily.SAUBER: tr("im Hauptteil mindestens {n} Zeichen, davon {pct} % beim ersten Versuch richtig").format(
            n=daily.CLEAN_MIN_CHARS, pct=round(daily.CLEAN_SHARE * 100)),
        daily.WEITER: tr("ein Schritt nach vorn: neue Lektion, ein Zeichen erstmals in Fach 3 oder höher, ein neues "
                         "Tagestempo oder erstmals ein stärkeres Band"),
    }
    return [f"{'' if spoken else EMPTY_STAR + ' '}{tr(STAR_NAMES[s])}: {texts[s]}"
            for s in daily.STAR_ORDER if s not in stars]


def week_cells(days: list) -> list:
    """Ein Feld je Wochentag: (Tag, Zeichen, Stand, ist heute). Stand: „done“
    geübt, „missed“ nicht geübt, „open“ heute noch offen, „future“ noch nicht
    dran. Heute ist der letzte Tag, der nicht mehr in der Zukunft liegt: Ein
    „–“ dort sähe aus wie ein verpasster Tag."""
    today = [item for item in days if item["status"] != week.FUTURE][-1:]
    cells = []
    for item in days:
        if item["stars"]:
            mark, state = FULL_STAR * item["stars"], "done"
        elif item["status"] == week.PRACTICED:
            mark, state = "✓", "done"
        elif item in today:
            mark, state = tr("heute"), "open"
        elif item["status"] == week.FUTURE:
            mark, state = "", "future"
        else:
            mark, state = "–", "missed"
        cells.append((tr(WEEKDAYS[item["day"].weekday()]), mark, state, item in today))
    return cells


class WeekStrip(ttk.Frame):
    """Die Woche als sieben Kästchen: Name des Tags, darunter sein Stand. Geübte
    Tage sind hinterlegt, heute ist dick umrandet, künftige sind leer und blass."""

    def __init__(self, parent):
        super().__init__(parent)
        self.cells = []  # [(Name, Rahmen, Inhalt)] je Wochentag
        for column in range(7):
            name = ttk.Label(self)
            name.grid(row=0, column=column)
            border = tk.Frame(self)
            border.grid(row=1, column=column, padx=(0, 4), sticky="nsew")
            mark = tk.Label(border, width=5, font="TkDefaultFont", borderwidth=0, pady=3)
            mark.pack(fill="both", expand=True)
            self.cells.append((name, border, mark))

    def show(self, days: list) -> None:
        cells = week_cells(days)
        for index, (name, border, mark) in enumerate(self.cells):
            if index >= len(cells):
                name.grid_remove()
                border.grid_remove()
                continue
            day, text, state, today = cells[index]
            name.grid()
            border.grid()
            width = 3 if today else 1
            muted = state == "future"
            name.config(text=day, foreground=theme.MUTED if muted else theme.TEXT)
            border.config(background=theme.MUTED if muted else theme.TEXT)
            mark.config(text=text, foreground=theme.TEXT,
                        background=theme.SELECT if state == "done" else theme.BG)
            # Dickerer Rand nach innen, damit das Kästchen nicht größer wird.
            mark.pack_configure(padx=width, pady=width)
            mark.config(pady=4 - width)


def week_spoken(days: list) -> str:
    """Der Wochenstreifen zum Vorlesen in einem Satz, bis heute: „3 von 4 Tagen
    geübt, heute noch offen“ (statt jeden Tag einzeln zu nennen)."""
    elapsed = [item for item in days if item["stars"] or item["status"] != week.FUTURE]
    if not elapsed:
        return ""
    practiced = [item for item in elapsed if item["stars"] or item["status"] == week.PRACTICED]
    if len(elapsed) == 1:  # erster Tag der Woche: „0 von 1 Tagen“ wäre schief
        return tr("heute geübt") if practiced else tr("heute noch offen")
    text = tr("{n} von {total} Tagen geübt").format(n=len(practiced), total=len(elapsed))
    if elapsed[-1] not in practiced:
        text += ", " + tr("heute noch offen")
    return text


def week_legend() -> str:
    """Erklärung der Zeichen in den Kästchen der Woche."""
    return tr("{star} Stern, ✓ frei geübt, – nicht geübt, dick umrandet: heute").format(
        star=FULL_STAR)


def week_goal_text(stars: int) -> str:
    """Stand des Wochenziels („5 ★ diese Woche, Ziel 8“ bzw. „erreicht“); das
    Ziel steht hinten, damit es nicht wie eine Obergrenze aussieht."""
    if stars >= week.WEEK_GOAL:
        return tr("Wochenziel erreicht: {stars} {star}").format(stars=stars, star=FULL_STAR)
    return tr("{stars} {star} diese Woche, Ziel {goal}").format(stars=stars, goal=week.WEEK_GOAL, star=FULL_STAR)


def review_line(review: dict) -> str:
    """Wochenrückblick in einem Satz."""
    days = tr("1 Tag") if review["days"] == 1 else tr("{n} Tage").format(n=review["days"])
    text = tr("Letzte Woche: {days}, {stars} {star}").format(days=days, stars=review["stars"], star=FULL_STAR)
    a, b = review["lesson_from"], review["lesson_to"]
    if a is not None and b > a and a < daily.POST_KOCH:
        if b >= daily.POST_KOCH:
            text += ", " + tr("Lektion {a} → Koch geschafft").format(a=a)
        else:
            text += ", " + tr("Lektion {a} → {b}").format(a=a, b=b)
    return text


def minutes_text(minutes: float) -> str:
    """Minuten als „M:SS“."""
    seconds = max(int(minutes * 60), 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


def progress_reasons(entry) -> str:
    """Wofür es an dem Tag den Stern „Fortschritt“ gab, z. B. „K erstmals in
    Fach 3, neue Lektion 12“; leer, wenn der Tag nichts davon festhält.
    `entry`: der Tag aus dem Stand der Tagesübung (daily.day_entry)."""
    entry = entry if isinstance(entry, dict) else {}
    progress = entry.get("progress") if isinstance(entry.get("progress"), list) else []
    boxes = entry.get("boxes") if isinstance(entry.get("boxes"), dict) else {}
    reasons, by_box = [], {}
    for item in progress:
        if isinstance(item, str) and item.startswith(daily.BOX_PREFIX):
            char = item[len(daily.BOX_PREFIX):]
            box = boxes.get(char)
            by_box.setdefault(box if type(box) is int else 0, []).append(display_text(char))
    for box, chars in sorted(by_box.items()):
        names = ", ".join(chars)
        reasons.append(tr("{chars} erstmals in Fach {box}").format(chars=names, box=box) if box
                       else tr("{chars} erstmals in Fach 3 oder höher").format(chars=names))
    if daily.LESSON_UP in progress:
        lesson = entry.get("lesson_to")
        reasons.append(tr("neue Lektion {n}").format(n=lesson) if type(lesson) is int else tr("neue Lektion"))
    if daily.TEMPO_UP in progress:
        wpm = entry.get("tempo_to")
        reasons.append(tr("neues Tagestempo {wpm} WPM").format(wpm=wpm) if type(wpm) is int
                       else tr("neues Tagestempo"))
    if daily.BAND_UP in progress:
        band = entry.get("band_to")
        reasons.append(tr("erstmals Band „{band}“").format(band=tr(BAND_TO_NAMES[band]))
                       if isinstance(band, str) and band in BAND_TO_NAMES else tr("erstmals ein stärkeres Band"))
    return ", ".join(reasons)


def star_name(star: str, entry=None) -> str:
    """Name eines Sterns; beim Fortschritt mit dem Grund aus `entry`."""
    name = tr(STAR_NAMES[star])
    reasons = progress_reasons(entry) if star == daily.WEITER else ""
    return f"{name} ({reasons})" if reasons else name


def stars_named(stars, entry=None) -> str:
    """Erreichte Sterne mit Namen („★ Dabei, ★ Sauber“)."""
    return ", ".join(f"{FULL_STAR} {star_name(s, entry)}" for s in daily.STAR_ORDER if s in stars)


def tempo_text(tempo: dict) -> str:
    """Tempo als „20/12 WPM“ (mit Farnsworth) bzw. „20 WPM“."""
    if tempo["effective"] < tempo["wpm"]:
        return f"{tempo['wpm']}/{tempo['effective']} WPM"
    return f"{tempo['wpm']} WPM"


def _share(correct: int, total: int) -> str:
    return number(daily.percent(correct, total))


def block_lines(summary: dict) -> list:
    """Ergebnis eines Blocks in ein bis zwei Sätzen."""
    lines = []
    correct, total = summary["correct"], summary["total"]
    if summary.get("due_practiced"):
        lines.append(tr("{n} fällige Zeichen geübt, {sure} davon heute sicher").format(
            n=summary["due_practiced"], sure=summary["due_sure"]))
        if summary.get("due_undecided"):
            lines.append(tr("Bei {n} waren es heute zu wenige Versuche für ein Urteil.").format(
                n=summary["due_undecided"]))
    elif summary["kind"] == daily.MAIN:
        lines.append(tr("{mode}: {correct} von {total} Zeichen beim ersten Versuch ({share} %)").format(
            mode=tr(stats.HISTORY_MODES[summary["mode"]]), correct=correct, total=total,
            share=_share(correct, total)))
    elif total:
        lines.append(tr("{correct} von {total} Zeichen richtig ({share} %)").format(
            correct=correct, total=total, share=_share(correct, total)))
    streak = summary.get("streak", 0)
    if streak >= STREAK_SHOWN_FROM:
        text = (tr("Beste Serie: {n} Zeichen in Folge beim ersten Hören") if summary["mode"] == "single"
                else tr("Beste Serie: {n} in Folge fehlerfrei"))
        lines.append(text.format(n=streak))
    return lines


def moment_line(moment: dict, spoken: bool = False) -> str:
    """Zeile „R sitzt jetzt: 0,41 s (letzte Woche 0,62 s)“ für die Zwischenkarte; zum
    Vorlesen ist das Zeichen buchstabiert (Satzzeichen wie „=“ liest die Stimme sonst nicht)."""
    return tr("{char} sitzt jetzt: {now} s (letzte Woche {before} s)").format(
        char=announcer.spell(moment["char"]) if spoken else moment["char"],
        now=number(moment["now"], 2), before=number(moment["before"], 2))


# Modi, die im Reiter „Einzeln“ laufen (der Reiter nennt sich nicht nach dem Inhalt).
ONE_BY_ONE_MODES = ("single", "group", "word", "callsign")


def mode_name(block) -> str:
    """Modus eines Blocks für Karte und Ansage mit dem Reiter, in dem er
    läuft („Einzeln, Zeichen“); beim Band-Ausklang mit Stufe („Am Stück mit
    Band leicht“), beim Contest-Run mit der Contest-Art."""
    name = tr(stats.HISTORY_MODES[block.mode])
    preset = block.params.get(daily.BAND_PRESET)
    if preset:
        return tr("{mode} mit Band {band}").format(mode=name, band=tr(awards.BAND_NAMES[daily.BAND_RANK[preset]]))
    contest = qso_text.CONTEST_NAMES.get(block.params.get("kind"))
    if block.mode == daily.QSO_LOG and contest:
        return tr("{mode}, Contest {contest}").format(mode=name, contest=tr(contest))
    if block.mode in ONE_BY_ONE_MODES:
        return tr("Einzeln, {mode}").format(mode=name)
    return name


def preview_line(block, lesson: int, tempo: dict) -> str:
    """Vorschau auf den nächsten Block: Modus, Lektion bzw. alle Zeichen, Tempo."""
    if block.mode in (daily.QSO_HEAD, daily.QSO_LOG):  # der Zeichensatz gilt im QSO nicht
        return tr("Jetzt: {mode}, {tempo}").format(mode=mode_name(block), tempo=tempo_text(tempo))
    what = (tr("alle Zeichen") if lesson >= daily.POST_KOCH
            else tr("Lektion {lesson}").format(lesson=lesson))
    return tr("Jetzt: {mode}, {what}, {tempo}").format(mode=mode_name(block), what=what, tempo=tempo_text(tempo))


def better_line(item: dict) -> str:
    """Eine Verbesserung für die Abendbilanz: Gruppen beim ersten Versuch oder
    schnellere Reaktion auf ein Zeichen."""
    if item["kind"] == "groups":
        return tr("Gruppen bei {wpm} WPM: {before} % → {now} % beim ersten Versuch").format(
            wpm=item["wpm"], before=number(round(item["before"] * 100)), now=number(round(item["now"] * 100)))
    return tr("{char} kommt schneller: {before} s → {now} s").format(
        char=item["char"], before=number(item["before"], 2), now=number(item["now"], 2))


def _spoken_better(item: dict) -> str:
    """Wie better_line, zum Vorlesen (Zeichen buchstabiert, „von … auf …“)."""
    if item["kind"] == "groups":
        return tr("Gruppen bei {wpm} WPM von {before} auf {now} Prozent beim ersten Versuch").format(
            wpm=item["wpm"], before=number(round(item["before"] * 100)), now=number(round(item["now"] * 100)))
    return tr("{char} kommt schneller, von {before} auf {now} Sekunden").format(
        char=announcer.spell(item["char"]), before=number(item["before"], 2), now=number(item["now"], 2))


def worse_line(items: list, spoken: bool = False) -> str:
    """„Etwas schwächer als in der Vorwoche: R, K.“ für die Abendbilanz; leer ohne Zeichen.
    Schwankungen sind normal (das Tempo hat sich vielleicht auch erhöht); das steht dabei."""
    if not items:
        return ""
    chars = ", ".join(announcer.spell(item["char"]) if spoken else display_text(item["char"]) for item in items)
    return tr("Etwas schwächer als in der Vorwoche: {chars}. Schwankungen sind normal.").format(chars=chars)


HELD_LINE = N_("Keine deutliche Änderung gegenüber der Vorwoche.")


def band_change_line(change) -> str:
    """Neue Stufe des Band-Ausklangs (daily.band_change) für die Abendbilanz;
    leer ohne Wechsel. Nicht „ab morgen“: Der nächste Band-Ausklang kommt
    erst nach einigen Übungstagen."""
    if not change:
        return ""
    before, after = change
    name = tr(awards.BAND_NAMES[daily.BAND_RANK[after]])
    if daily.BAND_LEVELS.index(after) > daily.BAND_LEVELS.index(before):
        return tr("Zweimal 90 % geschafft – nächster Band-Ausklang: {band}.").format(band=name)
    return tr("Zweimal hintereinander unter 80 % – nächster Band-Ausklang wieder {band}.").format(band=name)


def today_line(numbers: dict, known: int) -> str:
    """Zähler des Tages für die Abendbilanz, solange der Vergleich mit der
    Vorwoche noch nicht geht: „Heute: 190 Zeichen gehört, beste Serie 14, 5
    Zeichen schon in Fach 2 oder höher.“ (nur, was es gibt); "" ohne Zeichen."""
    if not numbers or not numbers.get("chars"):
        return ""
    parts = [tr("{n} Zeichen gehört").format(n=numbers["chars"])]
    if numbers.get("streak", 0) >= STREAK_SHOWN_FROM:
        parts.append(tr("beste Serie {n}").format(n=numbers["streak"]))
    if known:
        parts.append(tr("{n} Zeichen schon in Fach 2 oder höher").format(n=known))
    return tr("Heute: {parts}.").format(parts=", ".join(parts))


def end_note(completed: bool, stars) -> str:
    """Satz zum Ende der Tagesübung; ohne Stern kein „deine Sterne bleiben“."""
    if completed:
        return tr("Tagesübung geschafft.")
    if stars:
        return tr("Tagesübung abgebrochen – deine Sterne bleiben.")
    return tr("Tagesübung beendet – für heute kein Stern. Morgen fängt es neu an.")


def tempo_lines(outlook) -> list:
    """Tempo für morgen (daily.tempo_outlook) mit dem Grund; bei Stillstand
    dazu ein Hinweis. Leer ohne Vormerkung."""
    if not outlook:
        return []
    tempo = tempo_text(outlook["tempo"])
    share = number(outlook["share"])
    if outlook["change"] > 0:
        line = tr("Morgen: {tempo} – einen Schritt schneller, weil {share} % beim ersten Versuch richtig waren.")
    elif outlook["change"] < 0:
        line = tr("Morgen: {tempo} – einen Schritt langsamer, damit es wieder sitzt ({share} % beim ersten "
                  "Versuch richtig).")
    else:
        line = tr("Morgen: {tempo} – unverändert ({share} % beim ersten Versuch richtig).")
        if outlook.get("lesson", 0) >= daily.POST_KOCH:
            line += " " + tr("Ab {up} % geht es schneller.").format(up=round(daily.TEMPO_UP_SHARE * 100))
    lines = [line.format(tempo=tempo, share=share)]
    if outlook.get("plateau"):
        lesson = outlook.get("lesson", 0)
        advice = (PLATEAU_CALLS if lesson >= daily.CALLS_FROM_LESSON
                  else PLATEAU_WORDS if lesson >= daily.WORDS_FROM_LESSON else PLATEAU_BREAK)
        lines.append(tr(PLATEAU_TEXT) + " " + tr(advice))
    return lines


def outlook_line(outlook) -> str:
    """Ausblick auf die nächste Lektion (geschafft oder wie viel noch fehlt);
    als Wiedereinsteiger mit den bisher wiedererlangten Zeichen; leer ohne
    Ausblick."""
    if not outlook:
        return ""
    line = _outlook_text(outlook)
    if outlook.get("refresh"):
        known, total = outlook["refresh"]
        line += " · " + tr("Wiedereinsteiger: {known} von {total} Zeichen wiedererlangt").format(
            known=known, total=total)
    return line


def _outlook_text(outlook) -> str:
    done = outlook["lesson"] >= daily.POST_KOCH  # nach der Abschlusslektion: Koch geschafft
    if outlook.get("pending"):
        if done:
            return tr("Koch geschafft – ab morgen übst du mit allen Zeichen weiter!")
        return tr("Ab morgen Lektion {lesson} – geschafft!").format(lesson=outlook["lesson"])
    if done:
        return tr("Noch {missing} % beim ersten Versuch bis zum Koch-Abschluss").format(missing=outlook["missing"])
    return tr("Noch {missing} % beim ersten Versuch bis Lektion {lesson}").format(
        missing=outlook["missing"], lesson=outlook["lesson"])


def extra_label(offer) -> str:
    """Beschriftung des Angebots „Noch 5 Min“ (Verwechslungen, Rufz oder Wörter)."""
    kind, chars = offer
    if kind == daily.QSO_HEAD:
        return tr("Noch ein QSO, etwa {minutes} Min").format(minutes=chars)
    if kind == daily.CONFUSIONS:
        what = tr("Verwechslungen {chars}").format(chars=" ".join(chars))
    elif kind == daily.RUFZ:
        what = tr(stats.HISTORY_MODES["rufz"])
    else:
        what = tr(stats.HISTORY_MODES["word"])
    return tr("Noch {minutes} Min: {what}").format(minutes=daily.EXTRA_MINUTES, what=what)


def extra_spoken(offer) -> str:
    """Angebot zum Vorlesen: „Min“ liest die Stimme nicht aus; beim QSO dazu, dass es
    freiwillig ist, nur einmal gespielt wird und wie es aufhört."""
    if offer[0] != daily.QSO_HEAD:
        return extra_label(offer)
    return tr("Noch ein QSO, etwa {minutes} Minuten. Freiwillig, du hörst es einmal, „Nochmal“ gibt es "
              "dabei nicht. Zweimal Esc beendet.").format(minutes=offer[1])


class DailyBar:
    """Leiste der Tagesübung über den Reitern: Startknopf, Wochenstreifen und
    Ziel; während der Übung Block, Restzeit und die Zwischenkarte."""
    def __init__(self, parent, on_start, on_continue, on_end=None, on_skip=None):
        self.frame = ttk.Frame(parent, padding=(10, 4, 10, 0))
        self.squeezed = False  # ganz ausgeblendet (squeeze)
        self.before = None  # das Element, vor dem die Leiste wieder erscheint
        # Umrandung: hält Startknopf, Wochenstreifen und Hinweise als einen Block zusammen.
        # Genau 1 Pixel in der Schriftfarbe (ein ttk-Rahmen zeichnet je nach Auflösung dicker).
        border = tk.Frame(self.frame, background=theme.TEXT)
        border.pack(fill="x")
        self.box = ttk.Frame(border, padding=(8, 6, 8, 8))
        self.box.pack(fill="x", padx=1, pady=1)
        self.idle = ttk.Frame(self.box)
        top = ttk.Frame(self.idle)
        top.pack(fill="x")
        start_part, week_part = ttk.Frame(top), ttk.Frame(top)
        wrap_pair(top, start_part, week_part, gap=12, sticky="w")
        start_part.grid_configure(sticky="nw")  # oben, auf Höhe des Streifens, nicht mittig zur Legende
        self.start_button = ttk.Button(
            start_part, text=tr("▶ Tagesübung ({minutes} Min, {key})").format(
                minutes=daily.TOTAL_MINUTES, key=daily_key()),
            style="Accent.TButton", command=on_start)
        self.start_button.pack(side="left")
        self.week_label = WeekStrip(week_part)
        self.week_label.grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.goal_var = tk.StringVar(value="")
        self.goal_label = ttk.Label(week_part, textvariable=self.goal_var, style="Score.TLabel")
        self.goal_label.grid(row=0, column=1, sticky="w")
        # Eigene Zeile mit Umbruch: neben dem Wochenstreifen würde ein langer
        # Hinweis bei schmalem Fenster abgeschnitten.
        self.note_var = tk.StringVar(value="")
        self.note = theme.hint(self.idle, textvariable=self.note_var, wrap=640)
        # Erklärt die Zeichen im Wochenstreifen und steht direkt darunter.
        # Umbruch setzt nur _fit_wraps: mit wrap= wäre sie so schmal wie der Streifen.
        self.legend = theme.hint(week_part, text=week_legend(), justify="left")
        # Bei sehr großer Schrift (set_compact): nur das Wochenziel, ohne
        # Wochenstreifen und Legende, damit für die Übung Platz bleibt.
        self.compact = False
        # Nie breiter als die Leiste, auch wenn das Fenster bei großer Schrift
        # nicht mitwachsen kann.
        self.idle.bind("<Configure>", self._fit_wraps, add="+")

        self.active = ttk.Frame(self.box)
        self.active.columnconfigure(1, weight=1)
        ttk.Label(self.active, text=tr("Tagesübung"), style="Score.TLabel").grid(row=0, column=0, sticky="w")
        self.phases_var = tk.StringVar(value="")
        ttk.Label(self.active, textvariable=self.phases_var).grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.stars_var = tk.StringVar(value="")
        ttk.Label(self.active, textvariable=self.stars_var, style="Score.TLabel").grid(row=0, column=2, sticky="e")
        self.progress = ttk.Progressbar(self.active, maximum=daily.TOTAL_MINUTES)
        self.progress.grid(row=1, column=0, columnspan=2, sticky="we", pady=(4, 0))
        self.time_var = tk.StringVar(value="")
        theme.hint(self.active, textvariable=self.time_var).grid(row=1, column=2, sticky="e", padx=(8, 0))
        # Sichtbarer Ausstieg; Esc beendet erst beim zweiten Druck (app.py).
        # Eigene Zeile, damit die Abschnitte daneben nicht abgeschnitten werden.
        end_row = ttk.Frame(self.active)
        end_row.grid(row=2, column=0, columnspan=3, sticky="we", pady=(4, 0))
        self.end_button = ttk.Button(end_row, text=tr("Tagesübung beenden (zweimal Esc)"), command=on_end)
        self.end_button.pack(side="right")
        # Nur während eines QSO-Blocks (set_skippable).
        self.skip_button = ttk.Button(end_row, text=tr("Block überspringen ({key})").format(key=skip_key()),
                                      command=on_skip)
        self.notice_var = tk.StringVar(value="")
        theme.hint(end_row, textvariable=self.notice_var).pack(side="left")

        self.card = ttk.LabelFrame(self.box, padding=(10, 4, 10, 8))
        self.card_lines = ttk.Frame(self.card)
        self.card_lines.pack(fill="x")
        footer = ttk.Frame(self.card)
        footer.pack(fill="x", pady=(6, 0))
        ttk.Button(footer, text=tr("Weiter ▶"), style="Accent.TButton", command=on_continue).pack(side="left")
        theme.hint(footer, text=tr("Enter geht weiter, zweimal Esc beendet die Tagesübung")).pack(
            side="left", padx=(10, 0))
        self.show_idle()

    def _fit_wraps(self, _event=None) -> None:
        # Umbruch erst am Rand des Blocks, nicht schon mitten in der Zeile.
        if self.idle.winfo_width() <= 1:  # noch nicht angezeigt: keine Breite bekannt
            return
        width = max(self.idle.winfo_width() - theme.scaled(8), theme.scaled(200))
        for label in (self.note, self.legend):
            label.configure(wraplength=width)

    def pack(self, **options):
        """Packt die Leiste in voller Breite."""
        self.frame.pack(fill="x", **options)

    def squeeze(self, tight: bool, before=None) -> None:
        """Die ganze Leiste im Ruhezustand weg (`tight`) bzw. wieder da (vor `before`, dem Notizbuch):
        macht Platz für die Reiter, solange die Kopfleiste im Kompaktmodus offen ist. Während einer
        Übung bleibt die Leiste, wie sie ist. (Nur die Abschnitte auszublenden ließe die Leiste
        auf ihrer alten Höhe stehen: Tk verkleinert einen Rahmen ohne Inhalt nicht.)"""
        if tight:
            if self.idle.winfo_manager() and self.frame.winfo_manager():
                self.frame.pack_forget()
                self.squeezed = True
                self.before = before
        elif self.squeezed:
            self._unsqueeze()

    def _unsqueeze(self) -> None:
        self.squeezed = False
        self.frame.pack(fill="x", **({"before": self.before} if self.before is not None else {}))

    def show_idle(self, note: str = "") -> None:
        """Ruhezustand: Startknopf und Wochenstreifen, darunter `note`."""
        if self.squeezed:
            self._unsqueeze()
        self.hide_card()
        self.active.pack_forget()
        self.idle.pack(fill="x")
        self.note_var.set(note)
        if note:
            self.note.pack(anchor="w", pady=(2, 0))
        else:
            self.note.pack_forget()

    def show_week(self, days: list, stars: int) -> None:
        """Wochenstreifen (`days`) und Stand des Wochenziels (`stars`) anzeigen."""
        self.week_label.show(days)
        self.goal_var.set(week_goal_text(stars))
        self._place_week()

    def set_compact(self, compact: bool) -> None:
        """Wochenstreifen und Legende aus- (`compact`) bzw. wieder einblenden."""
        self.compact = compact
        self._place_week()

    def _place_week(self) -> None:
        if self.compact:
            self.week_label.grid_remove()
            self.legend.grid_remove()
        else:
            self.week_label.grid()
            self.legend.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

    def show_active(self) -> None:
        """Während der Übung: Block und Fortschritt statt des Startknopfs."""
        if self.squeezed:
            self._unsqueeze()
        self.idle.pack_forget()
        self.notice_var.set("")
        self.active.pack(fill="x")

    def show_card(self, title: str, lines, strong=()) -> None:
        """Zwischenkarte unter der Leiste; `strong`: Zeilen, die betont
        werden (neue Sterne)."""
        for child in self.card_lines.winfo_children():
            child.destroy()
        self.card.config(text=title)
        for line in lines:
            style = "Score.TLabel" if line in strong else "TLabel"
            ttk.Label(self.card_lines, text=line, style=style, wraplength=640, justify="left").pack(anchor="w")
        self.card.pack(fill="x", pady=(6, 0))

    def show_notice(self, text: str) -> None:
        """Kurzer Hinweis unter dem Zeitbalken (leer: keiner)."""
        self.notice_var.set(text)

    def hide_card(self) -> None:
        """Blendet die Zwischenkarte aus."""
        self.card.pack_forget()

    def set_skippable(self, skippable: bool) -> None:
        """Knopf „QSO überspringen“ zeigen oder verbergen."""
        if skippable:
            self.skip_button.pack(side="right", padx=(0, 8))
        else:
            self.skip_button.pack_forget()

    def set_enabled(self, enabled: bool) -> None:
        """Startknopf freigeben bzw. sperren (etwa während eines Durchgangs)."""
        self.start_button.config(state="normal" if enabled else "disabled")

    def update(self, blocks, current: int, elapsed_minutes: float, stars, timed: bool = True) -> None:
        """`current`: Index des laufenden Blocks; davor ●, ab dann ○. Ohne `timed`
        (das freiwillige Zusatz-QSO) steht keine Zeit „von 10 Min“ da."""
        marks = []
        for index, block in enumerate(blocks):
            mark = "●" if index <= current else "○"
            marks.append(f"{mark} {tr(BLOCK_LABELS[block.kind])}")
        self.phases_var.set(" ── ".join(marks))
        elapsed = min(elapsed_minutes, daily.TOTAL_MINUTES) if timed else 0
        self.progress.config(value=elapsed)
        self.time_var.set(tr("{elapsed} von {total} Min").format(
            elapsed=minutes_text(elapsed), total=daily.TOTAL_MINUTES) if timed else tr("Zusatz-QSO"))
        self.stars_var.set(star_text(stars))


# Enter direkt nach dem Erscheinen von Zwischenkarte oder Abendbilanz
# gehört noch zur letzten Antwort und soll sie nicht gleich wegklicken.
ENTER_GRACE_S = 0.8
# Platz für Fensterrahmen, Titelleiste und Taskleiste.
SCREEN_GAP = 120


# Texte des Hinweises auf die Betriebszeichen und seiner Wiederholung (siehe daily.prosign_hint_due).
PLATEAU_TEXT = N_("Seit etwa zehn Übungstagen bleibt das Tempo gleich. Das ist normal: Beim Hören kommen "
                  "Plateaus, dann geht es wieder voran.")
PLATEAU_BREAK = N_("Oft hilft ein Tag Pause.")
PLATEAU_WORDS = N_("Oft helfen ein Tag Pause oder Wörter statt Gruppen.")
PLATEAU_CALLS = N_("Oft helfen ein Tag Pause oder Wörter und Rufzeichen statt Gruppen.")
PROSIGN_REPEAT_TEXT = N_("Ohne die Betriebszeichen gibt es in der Tagesübung noch kein Kopfhör-QSO. "
                         "Mit „Lektion 42 einstellen“ geht es los.")
PROSIGN_HINT_TEXT = N_("Für QSOs fehlen noch die Betriebszeichen AR, KN, SK und BK. Sie kommen in den "
                       "Lektionen 42 bis 45 dazu; du kannst sie jetzt oder später oben bei der Lektion einstellen.")


class EveningSummary:
    """Abendbilanz: Sterne, was besser geworden ist, was fast geschafft ist,
    heute erreichte Siegel und auf Wunsch einmal „Noch 5 Min“. Enter und
    Esc schließen; danach `on_close` (zeigt die neuen Siegel)."""

    def __init__(self, root, stars, comparison: dict, outlook=None, offer=None, on_extra=None,
                 completed: bool = True, week_stars: Optional[int] = None, seals=(), on_close=None, on_prosigns=None,
                 prosign_repeat: bool = False,
                 band=None, tempo=None, today="", missed_share=None, entry=None):
        self.entry = entry  # Tag aus dem Stand der Tagesübung: Grund für den Stern „Fortschritt“
        self.on_extra = on_extra
        self.on_prosigns = on_prosigns
        self.prosign_text = tr(PROSIGN_REPEAT_TEXT if prosign_repeat else PROSIGN_HINT_TEXT)
        self.on_close = on_close
        self.offer = offer
        self.restore_focus = focus_keeper(root)
        self.window = window = tk.Toplevel(root)
        window.title(tr("Tagesübung"))
        window.configure(background=theme.BG)
        window.transient(root)
        window.resizable(False, False)
        outer = ttk.Frame(window, padding=16)
        outer.pack(fill="both", expand=True)
        # Knöpfe fest unten, der Inhalt darüber rollt, wenn er bei großer Schrift
        # nicht auf den Bildschirm passt.
        self.bar = ttk.Frame(outer)
        self.bar.pack(side="bottom", fill="x", pady=(14, 0))
        holder = ttk.Frame(outer)
        holder.pack(side="top", fill="both", expand=True)
        self.scroller = ScrollableFrame(holder)
        frame = self.scroller.inner
        title = end_note(completed, stars)
        ttk.Label(frame, text=title, style="Status.TLabel").pack(anchor="w")
        ttk.Label(frame, text=star_text(stars), style="Score.TLabel").pack(anchor="w", pady=(8, 0))
        if stars:
            ttk.Label(frame, text=stars_named(stars, entry), wraplength=theme.scaled(420), justify="left").pack(anchor="w")
        if week_stars is not None:
            ttk.Label(frame, text=week_goal_text(week_stars)).pack(anchor="w", pady=(4, 0))
        self.open_stars = open_star_lines(stars)
        if self.open_stars:
            ttk.Label(frame, text=tr("Noch offen:") + "\n" + "\n".join(self.open_stars),
                      wraplength=theme.scaled(460), justify="left").pack(anchor="w", pady=(6, 0))

        box = theme.card(frame, tr("Besser geworden (gegenüber der Vorwoche)"), padx=0, pady=(12, 0))
        lines = [better_line(item) for item in comparison.get("better", [])]
        worse = worse_line(comparison.get("worse", []))
        self.today_text = ""
        if worse:
            lines.append(worse)
        if not lines:
            held = comparison.get("status") == daily.HELD
            lines = [tr(HELD_LINE) if held else tr("Für einen Vergleich mit der Vorwoche fehlen noch Daten.")]
            if not held and today:
                # Ehrlich leer bleibt der Vergleich; die Zähler des Tages füllen die Lücke.
                self.today_text = today
                lines.append(today)
        for line in lines:
            ttk.Label(box, text=line).pack(anchor="w")
        if outlook:
            box = theme.card(frame, tr("Fast geschafft"), padx=0, pady=(8, 0))
            ttk.Label(box, text=outlook_line(outlook)).pack(anchor="w")
        self.tempo_lines = tempo_lines(tempo)
        if self.tempo_lines:
            box = theme.card(frame, tr("Tempo"), padx=0, pady=(8, 0))
            for line in self.tempo_lines:
                ttk.Label(box, text=line, wraplength=theme.scaled(460), justify="left").pack(anchor="w")
        self.band_text = band_change_line(band)
        if self.band_text:
            box = theme.card(frame, tr("Bandbedingungen"), padx=0, pady=(8, 0))
            ttk.Label(box, text=self.band_text).pack(anchor="w")
        if seals:
            box = theme.card(frame, tr("Neues Siegel") if len(seals) == 1 else tr("Neue Siegel"), padx=0, pady=(8, 0))
            for line in seals:
                ttk.Label(box, text=line).pack(anchor="w")

        if on_prosigns:
            box = theme.card(frame, tr("Betriebszeichen"), padx=0, pady=(8, 0))
            ttk.Label(box, text=self.prosign_text, wraplength=theme.scaled(460), justify="left").pack(anchor="w")

        self.missed_text = ""
        if missed_share is not None:
            self.missed_text = tr("Die Zugabe von {minutes} Minuten gibt es ab {min} % beim ersten Versuch im "
                                  "Hauptteil, heute waren es {share} %.").format(
                minutes=daily.EXTRA_MINUTES, min=round(daily.EXTRA_MIN_SHARE * 100), share=number(missed_share))
            ttk.Label(frame, text=self.missed_text, wraplength=theme.scaled(460), justify="left").pack(
                anchor="w", pady=(8, 0))

        buttons = self.bar
        self.done_button = ttk.Button(buttons, text=tr("Fertig"), style="Accent.TButton", command=self.close)
        self.done_button.pack(side="right")
        self.extra_button = None
        if offer and on_extra:
            self.extra_button = ttk.Button(buttons, text=extra_label(offer), command=self._extra)
            self.extra_button.pack(side="right", padx=(0, 8))
        self.prosign_button = None
        if on_prosigns:
            self.prosign_button = ttk.Button(buttons, text=tr("Lektion 42 einstellen"), command=self._prosigns)
            self.prosign_button.pack(side="right", padx=(0, 8))
        # Enter gleich nach dem Erscheinen gehört noch zur letzten Antwort.
        self.opened = time.time()
        window.bind("<Return>", lambda e: self._enter_closes())
        window.bind("<Escape>", lambda e: self.close())
        window.protocol("WM_DELETE_WINDOW", self.close)
        # Fokus aufs Fenster, nicht auf „Fertig“: Ein Enter oder eine Leertaste von der letzten
        # Antwort würde den Knopf sofort auslösen und die Schonfrist umgehen (wie in dialog.py).
        window.focus_force()
        self.fit_to_screen(window.winfo_screenheight())
        # Ansage (Barrierefreiheit): alles in Sätzen, F11 im Fenster wiederholt.
        self.spoken = self._spoken(title, stars, comparison, outlook, seals, week_stars, completed)
        window.bind("<F11>", lambda e: announcer.get() and announcer.get().say(self.spoken, force=True))
        announcer.say(self.spoken)

    def fit_to_screen(self, screen_height: int) -> None:
        """Der Inhalt bekommt höchstens so viel Höhe, dass das Fenster samt Knöpfen
        auf den Bildschirm passt (Rest per Bildlaufleiste); sonst läge „Fertig“
        bei 200 % Schrift auf kleinem Bildschirm außerhalb."""
        self.window.update_idletasks()
        room = screen_height - SCREEN_GAP - self.bar.winfo_reqheight() - 2 * 16 - 14
        inner = self.scroller.inner
        self.scroller.canvas.config(width=inner.winfo_reqwidth(), height=max(min(inner.winfo_reqheight(), room), 60))

    def _spoken(self, title, stars, comparison, outlook, seals, week_stars, completed=True) -> str:
        """Die Abendbilanz als gesprochener Text: Sterne, Wochenziel, Vergleich,
        Ausblick und neue Siegel in ganzen Sätzen."""
        parts = [title]
        if stars:
            parts.append(tr("{count} von {total} Sternen: {names}").format(
                count=len(stars), total=len(daily.STAR_ORDER),
                names=", ".join(star_name(s, self.entry) for s in daily.STAR_ORDER if s in stars)))
        elif completed:  # nach einem Abbruch sagt der Titel schon „kein Stern“
            parts.append(tr("Heute noch kein Stern"))
        if week_stars is not None:
            parts.append(tr("Wochenziel erreicht: {stars} Sterne").format(stars=week_stars)
                         if week_stars >= week.WEEK_GOAL
                         else (tr("1 Stern diese Woche, Ziel {goal}") if week_stars == 1
                               else tr("{stars} Sterne diese Woche, Ziel {goal}")).format(
                                   stars=week_stars, goal=week.WEEK_GOAL))
        missing = open_star_lines(stars, spoken=True)
        if missing:
            parts.append(tr("Noch offen:") + " " + "; ".join(missing))
        better = comparison.get("better", [])
        if better:
            parts.append(tr("Besser geworden: ") + "; ".join(_spoken_better(item) for item in better))
        worse = worse_line(comparison.get("worse", []), spoken=True)
        if worse:
            parts.append(worse)
        elif not better:
            if comparison.get("status") == daily.HELD:
                parts.append(tr(HELD_LINE))
            elif self.today_text:
                parts.append(self.today_text)
        if outlook:
            parts.append(outlook_line(outlook))
        parts.extend(self.tempo_lines)
        if self.band_text:
            parts.append(self.band_text)
        if self.on_prosigns:
            parts.append(self.prosign_text)
        if seals:
            parts.append((tr("Neues Siegel: ") if len(seals) == 1 else tr("Neue Siegel: ")) + "; ".join(seals))
        if self.missed_text:
            parts.append(self.missed_text)
        parts.append(tr("Enter: Fertig."))
        if self.extra_button is not None:
            parts.append(tr("Mit Tab: {label}.").format(label=extra_spoken(self.offer)))
        if self.prosign_button is not None:
            parts.append(tr("Mit Tab: {label}.").format(label=self.prosign_button.cget("text")))
        return ". ".join(part.rstrip(".") for part in parts if part) + "."

    def _prosigns(self) -> None:
        self.close()
        self.on_prosigns()

    def _extra(self) -> None:
        self.close(follow=False)  # neue Siegel erst nach der Zugabe zeigen
        self.on_extra(self.offer)

    def _enter_closes(self) -> None:
        """Enter schließt, aber nicht gleich nach dem Erscheinen (siehe ENTER_GRACE_S)."""
        if time.time() - self.opened >= ENTER_GRACE_S:
            self.close()

    def close(self, follow: bool = True) -> None:
        """Schließt die Abendbilanz; mit `follow` geht es danach weiter (on_close,
        z. B. neue Siegel zeigen)."""
        if self.window is not None:
            self.window.destroy()
            self.window = None
            self.restore_focus()
            if follow and self.on_close:
                self.on_close()
