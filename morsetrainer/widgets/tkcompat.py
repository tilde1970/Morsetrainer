"""Zustand von Bedienelementen, gleich ob ttk- oder klassisches Tk-Widget.

Tk 9.1 ersetzt bei laufendem Screenreader ttk::checkbutton, ttk::radiobutton,
ttk::spinbox und (unter X11) ttk::scale durch die klassischen Widgets
(library/accessibility.tcl). Das Python-Objekt bleibt ein ttk-Objekt, der
Tk-Befehl dahinter kennt dann aber weder `state` noch `instate`, und
winfo_class() liefert „Checkbutton“ statt „TCheckbutton“. Ohne diese
Hilfen bräche das Sperren und die eigene Ansage ausgerechnet bei
Screenreader-Nutzern. Mit Tk 8.6 und 9.0 ändert sich nichts."""
import tkinter as tk

# Klassische Klasse → entsprechende ttk-Klasse.
CLASSIC = {"Checkbutton": "TCheckbutton", "Radiobutton": "TRadiobutton", "Spinbox": "TSpinbox",
           "Scale": "TScale"}


def widget_class(widget) -> str:
    """winfo_class(), klassische Widgets unter dem Namen der ttk-Klasse."""
    cls = widget.winfo_class()
    return CLASSIC.get(cls, cls)


def is_classic(widget) -> bool:
    return widget.winfo_class() in CLASSIC


def set_enabled(widget, enabled: bool) -> None:
    """Bedienbar machen bzw. sperren."""
    if is_classic(widget):
        widget.configure(state="normal" if enabled else "disabled")
    else:
        widget.state(["!disabled"] if enabled else ["disabled"])


def is_enabled(widget) -> bool:
    if is_classic(widget):
        return str(widget.cget("state")) != "disabled"
    return widget.instate(["!disabled"])


def is_selected(widget) -> bool:
    """Schalter an bzw. Optionsfeld gewählt."""
    if not is_classic(widget):
        return widget.instate(["selected"])
    variable = str(widget.cget("variable"))
    if not variable:
        return False
    try:
        current = str(widget.getvar(variable))
    except tk.TclError:
        return False
    wanted = widget.cget("onvalue") if widget.winfo_class() == "Checkbutton" else widget.cget("value")
    return current == str(wanted)


BITMAP_FONTS_HINT = """Dieses Python hat Tk ohne Xft (Schriftsystem „x11“): Das Fenster zeigt nur die alten
X11-Bitmap-Schriften, Schrift und Sonderzeichen sehen schlecht aus. Üblich bei Python von uv, pyenv
oder python-build-standalone. Besser: das Python der Linux-Verteilung mit python3-tk oder das AppImage."""


def font_system(root) -> str:
    """Schriftsystem von Tk: „xft“ (Fontconfig, gewünscht unter Linux), „x11“ (alte
    Bitmap-Schriften), „win32“, „aqua“; leer, wenn Tk es nicht nennt (Tk 8.5 und älter)."""
    try:
        return str(root.tk.call("::tk::pkgconfig", "get", "fontsystem"))
    except tk.TclError:
        return ""


def bitmap_fonts_hint(root) -> str:
    """Hinweis, wenn unter X11 ein Tk ohne Xft läuft, sonst leer."""
    if str(root.tk.call("tk", "windowingsystem")) == "x11" and font_system(root) == "x11":
        return BITMAP_FONTS_HINT
    return ""
