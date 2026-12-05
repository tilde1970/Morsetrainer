"""Meldungen und Ja/Nein-Fragen, die man auch ohne Hinsehen bedienen kann.

Ersatz für tkinter.messagebox: Dessen Fenster sagt die Ansage nicht an,
F9 und F11 wirken darin nicht, und die Leertaste wählt „Ja“ – wer gerade
noch Zeichen getippt hat, bestätigte so ungewollt etwa die nächste
Koch-Lektion. Hier:

- Beim Öffnen wird der Text angesagt, dazu, was Enter und Escape tun.
- Enter: Ja bzw. OK; Escape und das Schließen des Fensters: Nein.
  Steht der Fokus (mit Tab) auf einem Knopf, gilt Enter diesem Knopf.
- Die Leertaste wirkt nur auf einen Knopf, zu dem man mit Tab gegangen ist.
- F11 wiederholt die Ansage, F9 schaltet die Ansage an oder aus.

Gleiche Aufrufe wie messagebox (askyesno, showinfo, showwarning,
showerror), damit der Umstieg nichts anderes ändert."""
import tkinter as tk
from tkinter import filedialog, ttk

from morsetrainer.i18n import tr
from morsetrainer.widgets import announcer, theme
from morsetrainer.widgets.ui_widgets import focus_keeper

WRAP = 480
SCREEN_GAP = 40  # je Seite: Fensterrahmen, Innenabstand und ein Rest Bildschirmrand


class MessageDialog:
    """Modales Fenster mit `text` und einem Knopf (Meldung) oder zweien
    (Frage). `answer` ist nach dem Schließen True (Ja/OK) oder False."""

    def __init__(self, parent, title: str, text: str, question: bool, always_speak: bool = False,
                 symbol: str = "", full_paths: bool = False, confirm: str = ""):
        self.answer = False
        # Bei `confirm` (Beschriftung des Ja-Knopfs) gilt Enter als Nein: Was sich nicht
        # rückgängig machen lässt, braucht einen bewussten Weg (Tab zum Knopf, dann Enter).
        self.safe_default = bool(confirm)
        self.full_paths = full_paths
        self.parent = parent
        self.restore_focus = focus_keeper(parent.winfo_toplevel())
        top = self.top = tk.Toplevel(parent)
        top.title(title)
        top.configure(background=theme.BG)
        top.transient(parent.winfo_toplevel())
        top.resizable(False, False)
        frame = ttk.Frame(top, padding=14)
        frame.pack(fill="both", expand=True)
        # Warnung und Fehler tragen ein Zeichen vor dem Text (nicht nur Farbe oder Titel);
        # gesprochen wird es nicht, Titel und Text sagen, was los ist.
        taken = 2 * SCREEN_GAP  # Rand des Bildschirms, Fensterrahmen und Innenabstand
        if symbol:
            body = ttk.Frame(frame)
            body.pack(anchor="w")
            mark = ttk.Label(body, text=symbol, font=theme.STATUS)
            mark.pack(side="left", anchor="n", padx=(0, 10))
            taken += mark.winfo_reqwidth() + 10
            message = ttk.Label(body, text=text, wraplength=WRAP, justify="left")
            message.pack(side="left")
        else:
            message = ttk.Label(frame, text=text, wraplength=WRAP, justify="left")
            message.pack(anchor="w")
        # Große Schrift lässt den Umbruch mitwachsen (theme.scale_wraps); das Fenster
        # bleibt dabei schmaler als der Bildschirm.
        setattr(message, "_mt_room", top.winfo_screenwidth() - taken)  # Platz fürs Umbrechen, siehe theme._set_wrap
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))
        if question:
            # „Ja“ zuerst angelegt: Tab erreicht es vor „Nein“, wie es dasteht.
            if confirm:
                yes = ttk.Button(buttons, text=confirm, command=self._yes)
                ttk.Button(buttons, text=tr("Abbrechen"), style="Accent.TButton", command=self._no).pack(side="right")
                keys = tr("Enter: abbrechen. Escape: abbrechen. Tab geht zu „{action}“.").format(action=confirm)
            else:
                yes = ttk.Button(buttons, text=tr("Ja"), style="Accent.TButton", command=self._yes)
                ttk.Button(buttons, text=tr("Nein"), command=self._no).pack(side="right")
                keys = tr("Enter: ja. Escape: nein.")
            yes.pack(side="right", padx=(0, 8))
        else:
            ttk.Button(buttons, text=tr("OK"), style="Accent.TButton", command=self._yes).pack(side="right")
            keys = tr("Enter: schließen.")
        self.spoken = f"{text} {keys}"
        self.keys = {"<Return>": self._enter, "<KP_Enter>": self._enter, "<Escape>": self._no,
                     "<F11>": lambda: self._say(force=True), "<F9>": self._toggle_announce}
        for sequence, action in self.keys.items():
            top.bind(sequence, lambda e, a=action: a())
        top.protocol("WM_DELETE_WINDOW", self._no)
        # Fokus aufs Fenster, nicht auf „Ja“: Eine Leertaste aus dem Tippen
        # davor soll nichts entscheiden. focus_force: ohne Fenstermanager
        # gingen Enter und Escape sonst ans Hauptfenster.
        top.focus_force()
        self._say(force=always_speak)

    def _say(self, force: bool = False) -> None:
        instance = announcer.get()
        if instance is not None:
            instance.say(self.spoken, force=force, full_paths=self.full_paths)

    def _toggle_announce(self) -> None:
        """F9 wie im Hauptfenster; eingeschaltet gleich die Meldung dazu."""
        instance = announcer.get()
        if instance is None:
            return
        instance.var.set(not instance.var.get())
        if instance.enabled():
            instance.say(f"{tr('Ansage an.')} {self.spoken}", force=True, full_paths=self.full_paths)
        else:
            instance.say(tr("Ansage aus."), force=True)

    def _enter(self) -> None:
        focus = self.top.focus_lastfor()
        if isinstance(focus, ttk.Button):
            focus.invoke()
        elif self.safe_default:
            self._no()
        else:
            self._yes()

    def _yes(self) -> None:
        self.answer = True
        self.close()

    def _no(self) -> None:
        self.answer = False
        self.close()

    def close(self) -> None:
        try:
            self.top.grab_release()
            self.top.destroy()
        except tk.TclError:
            return
        self.restore_focus()

    def wait(self) -> bool:
        """Wartet modal auf die Antwort."""
        try:
            self.top.grab_set()
        except tk.TclError:
            pass  # noch nicht sichtbar (etwa in Tests ohne Fenster)
        try:
            self.top.wait_window()
        except tk.TclError:
            pass
        return self.answer


def _parent(parent):
    return parent if parent is not None else tk._get_default_root()


def askyesno(title: str, text: str, parent=None, confirm: str = "") -> bool:
    """Ja/Nein-Frage; True bei Ja. Mit `confirm` (z. B. „Statistik löschen“) heißt der
    Ja-Knopf so und Enter bricht ab, für Folgen, die sich nicht zurücknehmen lassen."""
    return MessageDialog(_parent(parent), title, text, question=True, confirm=confirm).wait()


def showinfo(title: str, text: str, parent=None, always_speak: bool = False, symbol: str = "",
             full_paths: bool = False) -> None:
    """Hinweis mit einem Knopf „OK“. `always_speak`: auch bei ausgeschalteter
    Ansage sprechen, für Meldungen, die man ohne Hinsehen nicht verpassen darf.
    `full_paths`: Dateipfade ganz vorlesen statt nur ihren letzten Teil."""
    MessageDialog(_parent(parent), title, text, question=False, always_speak=always_speak, symbol=symbol,
                  full_paths=full_paths).wait()


def showwarning(title: str, text: str, parent=None, always_speak: bool = False) -> None:
    """Wie showinfo, mit Warnzeichen vor dem Text."""
    showinfo(title, text, parent, always_speak, symbol="\u26a0")


def showerror(title: str, text: str, parent=None, always_speak: bool = False) -> None:
    """Wie showinfo, mit Fehlerzeichen vor dem Text; Pfade werden ganz vorgelesen,
    denn bei einem Fehler ist der Ort oft die Ursache."""
    showinfo(title, text, parent, always_speak, symbol="\u2716", full_paths=True)


# Steht gerade ein Dateidialog aus (Ansage läuft oder Dialog offen)?
_file_pending = False


def _busy(window, busy: bool) -> None:
    """Wartezeiger während der Ansage vor dem Dateidialog: Sonst sieht man
    nach dem Klick sekundenlang nichts."""
    try:
        window.config(cursor="watch" if busy else "")
    except tk.TclError:
        pass


def _choose_file(ask, keys: str, then, **options) -> None:
    # Der Dateidialog von Tk sagt nichts an; vorher sagen, was kommt und was
    # die Tasten tun, und erst nach der Ansage öffnen (sie liefe sonst
    # über dem Dialog weiter und ginge im Tippen unter). Ein zweiter Druck
    # in der Zeit öffnet keinen zweiten Dialog.
    global _file_pending
    if _file_pending:
        return
    _file_pending = True
    window = _parent(options.get("parent"))
    _busy(window, True)

    def open_dialog():
        global _file_pending
        try:
            path = ask(**options)
        finally:
            _file_pending = False
            _busy(window, False)
        then(path)

    text = tr("Dateiauswahl {title}.").format(title=options.get("title", "")) + " " + keys
    announcer.say(text, then=open_dialog)


def asksaveasfilename(then, **options) -> None:
    """Wie filedialog.asksaveasfilename, aber angesagt; der gewählte Pfad
    (leer bei Abbruch) geht an `then(path)`."""
    _choose_file(filedialog.asksaveasfilename,
                 tr("Enter: unter dem vorgeschlagenen Namen speichern. Escape: abbrechen."),
                 then, **options)


def askdirectory(then, **options) -> None:
    """Wie filedialog.askdirectory, aber angesagt; Pfad an `then(path)`."""
    _choose_file(filedialog.askdirectory,
                 tr("Ordnernamen eingeben. Enter: wählen. Escape: abbrechen."), then, **options)


def askopenfilename(then, **options) -> None:
    """Wie filedialog.askopenfilename, aber angesagt; Pfad an `then(path)`."""
    _choose_file(filedialog.askopenfilename,
                 tr("Dateinamen eingeben. Enter: öffnen. Escape: abbrechen."), then, **options)
