"""Wiederverwendbare Tk-Bausteine: scrollbarer Bereich, übersetzte
Klappliste und Optionsfelder in einer Reihe."""
from collections.abc import Callable
import tkinter as tk
from tkinter import ttk
from typing import Any, Optional

from morsetrainer.i18n import tr
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.tkcompat import is_enabled, set_enabled


def handled(action: Callable[..., Any], *args: Any) -> str:
    """Tastenkürzel ausführen und Tk sagen, dass die Taste verbraucht ist."""
    action(*args)
    return "break"


class RangedIntVar(tk.IntVar):
    """Ganzzahl-Variable (Tempo, Tonhöhe), deren get() nie außerhalb von
    [low, high] liegt: Das Feld erlaubt beliebige Eingaben, 0 oder -5 würden
    sonst im Tongenerator abbrechen. Ein leeres oder unlesbares Feld gibt den
    letzten gültigen Wert zurück (ein Start mit leerem Tempofeld bräche sonst
    mitten im Start ab)."""
    def __init__(self, master=None, value=None, low=0, high=0, **kwargs):
        super().__init__(master, value=value, **kwargs)
        self.low, self.high = low, high
        self.last = min(max(value, low), high) if isinstance(value, int) else low

    def get(self):
        try:
            self.last = min(max(super().get(), self.low), self.high)
        except (tk.TclError, ValueError, OverflowError):
            pass  # leer, Text oder „inf“/„1e400“: der letzte gültige Wert gilt
        return self.last


def settle_on_leave(spinbox, variable, name: str = "", unit: str = "") -> None:
    """Ein getippter Wert außerhalb des Bereichs (oder ein leeres Feld) wird beim
    Verlassen des Feldes und bei Enter auf den Wert gesetzt, der wirklich gilt: Das
    Feld zeigt sonst 100, während mit 40 geübt wird. Wurde etwas geändert, sagt die
    Ansage den neuen Wert (`name`, `unit`), wer nicht sieht, erfährt es sonst nie."""
    def settle(_event=None):
        try:
            shown = spinbox.get().strip()
            value = variable.get()
            variable.set(value)
        except tk.TclError:
            return
        if name and shown != str(value):
            announcer.say(tr("{name} auf {value} gesetzt.").format(name=name, value=f"{value} {unit}".strip()))
    spinbox.bind("<FocusOut>", settle, add="+")
    spinbox.bind("<Return>", settle, add="+")


class ChoiceBox(ttk.Combobox):
    """Klappliste (nur Auswahl) für deutsche Werte, die gespeichert und im
    Code verglichen werden: `variable` hält den deutschen Wert, angezeigt
    wird die Übersetzung (siehe i18n.py)."""

    def __init__(self, parent, variable, values, **kwargs):
        self._shown = tk.StringVar()
        kwargs.setdefault("state", "readonly")
        super().__init__(parent, textvariable=self._shown, **kwargs)
        self.variable = variable
        self.keys = []
        self.set_values(values)
        variable.trace_add("write", lambda *_: self._show_variable())
        self._shown.trace_add("write", lambda *_: self._take_shown())

    def set_values(self, values) -> None:
        """Neue Auswahl (`values`: deutsche Schlüssel, angezeigt übersetzt)."""
        self.keys = list(values)
        self.configure(values=[tr(key) for key in self.keys])
        self._show_variable()

    def _show_variable(self) -> None:
        shown = tr(self.variable.get())
        if self._shown.get() != shown:
            self._shown.set(shown)

    def _take_shown(self) -> None:
        labels = [tr(key) for key in self.keys]
        shown = self._shown.get()
        if shown in labels and self.variable.get() != self.keys[labels.index(shown)]:
            self.variable.set(self.keys[labels.index(shown)])


def wrap_pair(container, left, right, gap: int = 16, sticky: str = "e") -> None:
    """`left` und `right` nebeneinander in `container` (`right` rechtsbündig,
    mit sticky="w" gleich anschließend); reicht die Breite nicht (große
    Schrift, schmales Fenster), rutscht `right` in eine zweite Zeile, statt
    sich zu überdecken oder abgeschnitten zu werden."""
    container.columnconfigure(1, weight=1)
    left.grid(row=0, column=0, sticky="w")
    right.grid(row=0, column=1, sticky=sticky, padx=(theme.scaled(gap) if sticky == "w" else 0, 0))

    def update(_event=None):
        fits = left.winfo_reqwidth() + right.winfo_reqwidth() + theme.scaled(gap) <= container.winfo_width()
        wrapped = int(right.grid_info().get("row", 0)) == 1
        if fits and wrapped:
            right.grid(row=0, column=1, columnspan=1, sticky=sticky, pady=0,
                       padx=(theme.scaled(gap) if sticky == "w" else 0, 0))
        elif not fits and not wrapped:
            right.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0), padx=0)

    container.bind("<Configure>", update, add="+")
    # Auch wenn sich nur der Inhalt ändert (längerer Hinweis, andere Schrift).
    for part in (left, right):
        part.bind("<Configure>", update, add="+")


def one_tab_stop(buttons, variable) -> None:
    """Optionsfelder einer Gruppe als ein Tab-Stopp: Tab erreicht nur das
    gewählte, die Pfeiltasten wählen die anderen (wie in Optionsgruppen
    üblich, spart Tastaturnutzern Tabs)."""
    def update(*_):
        values = [str(button.cget("value")) for button in buttons]
        current = variable.get()
        chosen = values.index(current) if current in values else 0
        for index, button in enumerate(buttons):
            button.configure(takefocus=index == chosen)

    variable.trace_add("write", update)
    update()


class ChoiceButtons(ttk.Frame):
    """Optionsfelder nebeneinander für deutsche Werte (wie ChoiceBox, aber
    alle Möglichkeiten auf einen Blick): `variable` hält den deutschen Wert,
    angezeigt wird die Übersetzung. Pfeiltasten wählen den Nachbarn, die
    Ansage nennt `role` mit („Inhalt Wörter“). Passen sie bei großer Schrift
    nicht in die Breite der Zeile (`parent`), brechen sie um."""

    GAP = 10  # Abstand zwischen den Feldern (Pixel)

    def __init__(self, parent, variable, values, role: str, **kwargs):
        super().__init__(parent, **kwargs)
        self.variable = variable
        self.keys = list(values)
        self.buttons = []
        self.role = role
        self.rows = []         # Frames je Zeile, siehe _layout
        self.layout = None     # Zahl der Felder je Zeile beim letzten Aufbau
        self.pending = None    # after-ID des nächsten Aufbaus
        for key in self.keys:
            button = ttk.Radiobutton(self, text=tr(key), value=key, variable=variable)
            announcer.name(button, f"{role} {tr(key)}")
            for arrow, step in (("Left", -1), ("Up", -1), ("Right", 1), ("Down", 1)):
                button.bind(f"<{arrow}>", lambda e, d=step: handled(self.step, d))
            # Größere Schrift ändert die Breite der Felder.
            button.bind("<Configure>", self._reflow, add="+")
            self.buttons.append(button)
        one_tab_stop(self.buttons, variable)
        self._layout()
        parent.bind("<Configure>", self._reflow, add="+")

    def _reflow(self, _event=None) -> None:
        if self.pending is None:
            self.pending = self.after_idle(self._layout)

    def _layout(self) -> None:
        """Felder der Reihe nach auf Zeilen verteilen, so viele, wie in die
        Zeile passen (mindestens eins je Zeile)."""
        self.pending = None
        try:
            available = self.master.winfo_width() - self.winfo_x()
        except tk.TclError:
            return
        if available <= 1:  # noch nicht gezeichnet: alles in eine Zeile
            available = float("inf")
        counts, used = [], 0
        for button in self.buttons:
            width = button.winfo_reqwidth() + self.GAP
            if counts and used + width > available:
                counts.append(1)
                used = width
            else:
                if not counts:
                    counts.append(0)
                counts[-1] += 1
                used += width
        if counts == self.layout:
            return
        self.layout = counts
        for button in self.buttons:
            button.pack_forget()
        for row in self.rows:
            row.destroy()
        self.rows = []
        buttons = iter(self.buttons)
        for count in counts:
            row = ttk.Frame(self)
            row.pack(anchor="w")
            self.rows.append(row)
            for _ in range(count):
                button = next(buttons)
                button.pack(in_=row, side="left", padx=(0, self.GAP))
                button.lift(row)  # sonst läge der später angelegte Zeilenrahmen darüber

    def step(self, step: int) -> None:
        """Den nächsten (1) bzw. vorigen (−1) Wert wählen, Fokus mitnehmen
        und ansagen; nicht, solange die Felder gesperrt sind."""
        if not self.buttons or not is_enabled(self.buttons[0]):
            return
        current = self.variable.get()
        index = (self.keys.index(current) + step) % len(self.keys) if current in self.keys else 0
        self.variable.set(self.keys[index])
        self.buttons[index].focus_set()
        announcer.say(f"{self.role} {tr(self.keys[index])}.")

    def state(self, statespec=None):
        """Sperren bzw. freigeben wie ein einzelnes ttk-Element."""
        if statespec is None:
            return super().state()
        for button in self.buttons:
            set_enabled(button, "disabled" not in statespec)
        return None


def focus_keeper(root):
    """Den Tastaturfokus von jetzt merken (vor dem Öffnen eines Fensters);
    die zurückgegebene Funktion gibt ihn zurück, hilfsweise dem Hauptfenster.
    Ohne Fenstermanager (oder mit manchem) bliebe er sonst nirgends, und
    Tasten wie F11 oder Enter gingen ins Leere."""
    before: Optional[tk.Misc] = None
    try:
        before = root.focus_get()
    except (KeyError, tk.TclError):  # Fokus in einem Dialog von Tk selbst
        before = None

    # focus_force: Das eben geschlossene Fenster war unseres; ohne
    # Fenstermanager käme der Fokus mit focus_set nicht zurück.
    def restore():
        try:
            if before is not None and before.winfo_exists() and before.winfo_viewable():
                before.focus_force()
            else:
                root.focus_force()
        except tk.TclError:
            pass
    return restore


# Abstand zum Rand, wenn ein Bedienelement in Sicht gerollt wird (Pixel).
FOCUS_MARGIN = 8
NATURAL_PROBE_WIDTH = 10000  # so breit, dass kein umbrechender Text mehr umbricht (natural_width)


class ScrollableFrame:
    """Frame mit senkrechter Scrollleiste, falls der Inhalt (z. B. ein
    langes Contest-Log samt Klartext) nicht ins Fenster passt."""
    _wheel_owner: "Optional[ScrollableFrame]" = None  # wer das Mausrad gerade global gebunden hat

    def __init__(self, parent):
        self.canvas = tk.Canvas(parent, highlightthickness=0, borderwidth=0, background=theme.BG)
        self.scroll = ttk.Scrollbar(parent, orient="vertical", command=self.canvas.yview)
        # Waagerecht nur, wenn der Inhalt breiter ist als das Fenster (schmaler Bildschirm, große Schrift).
        self.xscroll = ttk.Scrollbar(parent, orient="horizontal", command=self.canvas.xview)
        self.canvas.config(yscrollcommand=self._on_scroll, xscrollcommand=self._on_xscroll)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.min_width = 0
        self._companions: dict[str, list] = {}  # str(Widget) -> Texte, die mit ihm ins Bild sollen (companion())
        self.inner.bind("<Configure>", lambda e: (self.canvas.config(scrollregion=self.canvas.bbox("all")),
                                                  self._fit_inner_width()))
        self.canvas.bind("<Configure>", lambda e: self._fit_inner_width())
        self.canvas.bind("<Enter>", lambda e: self._bind_wheel(True))
        self.canvas.bind("<Leave>", lambda e: self._bind_wheel(False))
        self.canvas.bind("<Destroy>", lambda e: self._bind_wheel(False), add="+")
        # Beim Schließen keine Rückrufe mehr in halb zerstörte Widgets (Tk kann dort abstürzen).
        self._closing = False
        self.canvas.bind("<Destroy>", lambda e: self._close(), add="+")
        top = parent.winfo_toplevel()
        top.bind("<Destroy>", lambda e: self._close() if e.widget is top else None, add="+")
        # Fokus mit Tab (oder Vorlesen per Tastatur) unterhalb des sichtbaren
        # Teils: hinrollen, sonst arbeitet man bei großer Schrift blind. Die
        # Bindung am Fenster sieht FocusIn aller Bedienelemente darin.
        parent.winfo_toplevel().bind("<FocusIn>", self._follow_focus, add="+")
        # Ebenso die gewählte Zeile einer hohen Tabelle (bei großer Schrift).
        parent.winfo_toplevel().bind("<<TreeviewSelect>>", self._follow_row, add="+")

    def _close(self) -> None:
        """Rückrufe und Bindungen lösen, bevor die Widgets zerstört werden."""
        if self._closing:
            return
        self._closing = True
        try:
            self.canvas.config(yscrollcommand="", xscrollcommand="")
            self.inner.unbind("<Configure>")
            self.canvas.unbind("<Configure>")
        except tk.TclError:
            pass

    def _follow_focus(self, event):
        if self._closing:
            return
        widget = event.widget
        if not isinstance(widget, tk.Misc) or not str(widget).startswith(str(self.inner) + "."):
            return
        try:
            # Tk meldet den Fokus auch den Rahmen um das Element (NotifyInferior); zu denen
            # hinzurollen holte das Antwortfeld oft wieder aus dem Bild.
            if widget.focus_get() is not widget:
                return
            self.show(widget, self._lowest_companion(widget))
        except tk.TclError:
            pass

    def companion(self, widget, others) -> None:
        """Texte (etwa Hinweise), die zu `widget` gehören und mit zu sehen sein
        sollen, wenn der Tastaturfokus dorthin kommt."""
        self._companions[str(widget)] = list(others)

    def _lowest_companion(self, widget):
        shown = [other for other in self._companions.get(str(widget), ()) if other.winfo_ismapped()]
        return max(shown, key=lambda other: other.winfo_rooty(), default=None)

    def _follow_row(self, event):
        tree = event.widget
        if not isinstance(tree, ttk.Treeview) or not str(tree).startswith(str(self.inner) + "."):
            return
        try:
            if not tree.selection():
                return
            tree.update_idletasks()
            box = tree.bbox(tree.selection()[0])  # leer, solange die Zeile nicht zu sehen ist
            if box:
                top = tree.winfo_rooty() - self.inner.winfo_rooty() + box[1]
                self._reveal(top, top + box[3])
        except tk.TclError:
            pass

    def follow(self, variable, widget, until=None) -> None:
        """Ändert sich `variable` (etwa die Rückmeldung zu einer Antwort), zu
        `widget` hinrollen: Bei großer Schrift läge es sonst unterhalb des
        sichtbaren Teils. `until`: siehe show()."""
        def show():
            try:
                widget.update_idletasks()
                if widget.winfo_manager():  # ausgeblendet: nichts zu zeigen
                    self.show(widget, until)
            except tk.TclError:
                pass
        root = widget.nametowidget(".")  # nach dem Hauptfenster geplant, das ihn auch wieder abbricht
        variable.trace_add("write", lambda *_: root.after_idle(show))

    def show(self, widget, until=None):
        """So weit rollen, dass `widget` ganz zu sehen ist (wenn es passt,
        sonst sein Anfang). `until`: ein Element darunter, das mit zu sehen sein
        soll (etwa der Verlauf unter dem Antwortfeld), aber nur, wenn beide
        zusammen in den sichtbaren Teil passen; sonst zählt allein `widget`."""
        widget.update_idletasks()  # Lage nach gerade geänderten Elementen (etwa eingeklappten Karten)
        top = widget.winfo_rooty() - self.inner.winfo_rooty()
        bottom = top + widget.winfo_height()
        if until is not None:
            both = until.winfo_rooty() + until.winfo_height() - self.inner.winfo_rooty()
            if bottom < both <= top + self.canvas.winfo_height() - 2 * FOCUS_MARGIN:
                bottom = both
        self._reveal(top, bottom)
        left = widget.winfo_rootx() - self.inner.winfo_rootx()
        self._reveal_x(left, left + widget.winfo_width())

    def keep_focus_in_view(self) -> None:
        """Nach einer anderen Schriftgröße oder Fenstergröße das Element mit
        dem Tastaturfokus wieder ins Bild rollen: Die Pixellage verschiebt
        sich, die Rollposition bleibt, und es läge sonst außerhalb."""
        try:
            self.canvas.update_idletasks()
            focus = self.canvas.focus_get()
            if focus is not None and str(focus).startswith(str(self.inner) + "."):
                self.show(focus)
        except (tk.TclError, KeyError):
            pass

    def show_fit(self, *ranges):
        """Von mehreren Bereichen (je `(oberstes, unterstes)` Element, der größte zuerst) den ersten
        ins Bild rollen, der ganz in den sichtbaren Teil passt; passt keiner, den Anfang des letzten.
        So bleiben Antwortfeld, Rückmeldung und Verlauf zusammen im Blick, solange es geht."""
        visible = self.canvas.winfo_height() - 2 * FOCUS_MARGIN
        for first, last in ranges:
            first.update_idletasks()
            top = first.winfo_rooty() - self.inner.winfo_rooty()
            bottom = last.winfo_rooty() + last.winfo_height() - self.inner.winfo_rooty()
            if bottom - top <= visible or (first, last) == ranges[-1]:
                self._reveal(top, bottom)
                return

    def show_top(self, widget):
        """`widget` an den oberen Rand rollen (so weit der Inhalt es erlaubt)."""
        total = self.inner.winfo_height()
        if total <= self.canvas.winfo_height():
            return
        top = widget.winfo_rooty() - self.inner.winfo_rooty()
        self.canvas.yview_moveto(max(top - FOCUS_MARGIN, 0) / total)

    def _reveal(self, top, bottom):
        """Den Bereich von `top` bis `bottom` (im Inhalt) ins Bild rollen."""
        total = self.inner.winfo_height()
        visible = self.canvas.winfo_height()
        if total <= visible or visible <= 1:
            return
        shown_top = self.canvas.canvasy(0)
        margin = FOCUS_MARGIN
        if top - margin < shown_top:
            target = top - margin
        elif bottom + margin > shown_top + visible:
            target = min(bottom + margin - visible, top - margin)
        else:
            return
        self.canvas.yview_moveto(max(target, 0) / total)

    def _fit_inner_width(self) -> None:
        """Inhalt so breit wie der sichtbare Teil, aber nie schmaler als
        `min_width`: Sonst würde er gestaucht und abgeschnitten."""
        if self._closing:
            return
        try:
            if self.canvas.winfo_width() <= 1 and not self.min_width:
                return  # noch nicht angeordnet: der Inhalt behält seine natürliche Breite
            width = max(self.canvas.winfo_width(), self.min_width)
            self.canvas.itemconfigure(self._window, width=width)
        except tk.TclError:
            pass  # Fenster schon zerstört

    def natural_width(self) -> int:
        """Breite, die der Inhalt von sich aus braucht. Gemessen bei sehr breitem
        Rahmen: Umbrechende Texte richten sich nach der Breite ihres Rahmens, bei
        einem schmalen läge der Wert sonst zu niedrig."""
        self.min_width = NATURAL_PROBE_WIDTH
        self._fit_inner_width()
        self.inner.update_idletasks()
        width = self.inner.winfo_reqwidth()
        self.min_width = 0
        self._fit_inner_width()
        return width

    def set_min_width(self, width: int) -> None:
        """Ist der sichtbare Teil schmaler als `width`, rollt der Inhalt waagerecht."""
        self.min_width = width
        self._fit_inner_width()

    def _on_xscroll(self, first, last):
        """Waagerechte Scrollleiste nur zeigen, wenn der Inhalt nicht ganz hineinpasst."""
        if self._closing:
            return
        try:
            self.xscroll.set(first, last)
            if float(first) <= 0.0 and float(last) >= 1.0:
                self.xscroll.pack_forget()
            elif not self.xscroll.winfo_ismapped():
                self.xscroll.pack(side="bottom", fill="x", before=self.canvas)
        except tk.TclError:
            pass  # Fenster schon zerstört

    def _reveal_x(self, left, right):
        """Den Bereich von `left` bis `right` (im Inhalt) waagerecht ins Bild rollen."""
        total = self.inner.winfo_width()
        visible = self.canvas.winfo_width()
        if total <= visible or visible <= 1:
            return
        shown_left = self.canvas.canvasx(0)
        if left - FOCUS_MARGIN < shown_left:
            target = left - FOCUS_MARGIN
        elif right + FOCUS_MARGIN > shown_left + visible:
            target = min(right + FOCUS_MARGIN - visible, left - FOCUS_MARGIN)
        else:
            return
        self.canvas.xview_moveto(max(target, 0) / total)

    def _on_scroll(self, first, last):
        """Scrollleiste nur zeigen, wenn der Inhalt nicht ganz hineinpasst."""
        if self._closing:
            return
        try:
            self.scroll.set(first, last)
            if float(first) <= 0.0 and float(last) >= 1.0:
                self.scroll.pack_forget()
            elif not self.scroll.winfo_ismapped():
                self.scroll.pack(side="right", fill="y", before=self.canvas)
        except tk.TclError:
            pass  # Fenster schon zerstört

    def _bind_wheel(self, active: bool):
        """Mausrad global an diesen Rollbereich binden (Maus darüber) bzw. lösen;
        gelöst wird nur, was dieser Rollbereich selbst gebunden hat."""
        if not active and ScrollableFrame._wheel_owner is not self:
            return
        ScrollableFrame._wheel_owner = self if active else None
        try:
            for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                if active:
                    self.canvas.bind_all(sequence, self._on_wheel)
                else:
                    self.canvas.unbind_all(sequence)
        except tk.TclError:
            pass  # Fenster schon zerstört

    def _on_wheel(self, event):
        if not self.canvas.winfo_exists():  # Fenster per Esc geschlossen, ohne dass die Maus es verließ
            self._bind_wheel(False)
            return
        # Textfelder und Tabellen scrollen selbst.
        if isinstance(event.widget, (tk.Text, ttk.Treeview)):
            return
        if self.canvas.yview() == (0.0, 1.0):
            return
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        else:
            self.canvas.yview_scroll(1, "units")


class Fold:
    """Knopf über einem Optionskasten, der ihn ein- und ausklappt. `folded` ist
    die Wahl des Nutzers (bleibt gespeichert), `auto` das Einklappen für die
    Dauer eines Durchgangs."""

    def __init__(self, card):
        self.card = card
        self.folded = self.auto = self.running = False
        self.button = ttk.Button(card.master, style="Flat.TButton", command=self.toggle)
        self.button.pack(before=card, anchor="w", padx=10, pady=(6, 0))
        self.button.lower(card)  # Tab: erst der Knopf, dann die Optionen
        self._info = card.pack_info()
        self._update()

    def toggle(self):
        hidden = self.folded or self.auto
        if self.running and not hidden:
            self.auto = True  # nur bis zum Ende des Durchgangs
        else:
            self.folded, self.auto = not hidden, False
        self._update()
        announcer.say(tr("Optionen eingeklappt.") if self.folded else tr("Optionen aufgeklappt."))

    def open(self):
        self.folded = self.auto = False
        self._update()

    def set_folded(self, folded: bool):
        self.folded = folded
        self._update()

    def set_auto(self, auto: bool):
        self.auto = self.running = auto
        self._update()

    def _update(self):
        hidden = self.folded or self.auto
        self.button.config(text=tr("▸ Optionen einblenden") if hidden else tr("▾ Optionen ausblenden"))
        if hidden and self.card.winfo_manager() == "pack":
            self._info = self.card.pack_info()
            self.card.pack_forget()
        elif not hidden and not self.card.winfo_manager():
            info = {key: value for key, value in self._info.items() if key not in ("in", "before", "after")}
            self.card.pack(after=self.button, **info)
