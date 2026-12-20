"""Einheitliches Aussehen: ttk-Theme auf Basis von "clam" mit eigener
Farbpalette, benannten Schriften und ein paar Stilvarianten.

apply() wird einmal nach dem Erzeugen des Hauptfensters aufgerufen, vor
dem Aufbau der Reiter. Die Reiter verwenden danach nur noch die Namen
hier (Stile, Schriften, Farben) statt eigener Schrift- und Farbangaben.

Stile:
    Accent.TButton    Hauptaktion eines Reiters (Start, Neues QSO)
    Hint.TLabel       Erklärtext, Einheiten, Nebeninfos (gedämpft)
    Status.TLabel     Statuszeile eines Reiters ("Bereit. Start mit F5.")
    Feedback.TLabel   große Rückmeldung (Richtig/Falsch), Farbe per foreground
    Score.TLabel      fette Zwischenstände (Punkte, x / y richtig)
    Footer.TLabel     Fußzeile"""
import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any

from morsetrainer.i18n import tr
from morsetrainer.widgets import tkcompat

# Paletten. Hell: gedämpfte Flächen, ein Akzent, Grün/Rot nur für
# Ergebnisse. Hoher Kontrast (Barrierefreiheit, für Sehbehinderte): Schwarz,
# Weiß und Gelb, kräftige Rahmen; jede Textfarbe hat auf ihrem Grund
# mindestens 7:1 (WCAG AAA). Gewählt wird vor apply() mit set_palette();
# die Reiter lesen die Farben zur Laufzeit als theme.X.
PALETTES = {
    "light": {
        "BG": "#f3f4f6", "SURFACE": "#ffffff", "BORDER": "#d3d7de", "BUTTON": "#e8eaee",
        "BUTTON_ACTIVE": "#dde1e7", "TEXT": "#1d2127", "MUTED": "#575e68", "DISABLED": "#a0a6ae",
        "ACCENT": "#3345c4", "ACCENT_ACTIVE": "#2a3aa8",
        "FOCUS": "#3345c4",  # Rahmen des Eingabefelds mit Tastaturfokus
        # Rand von Eingabefeldern und Reglergriff: mindestens 3:1 gegen
        # Hintergrund, Feld und Schiene (WCAG 1.4.11), sonst sieht man bei
        # schwachem Sehen nicht, wo ein Feld ist.
        "EDGE": "#6b7380",
        "THUMB_ARROW": "#1d2127",  # Pfeile der Rollbalken auf dem Griff
        "THUMB": "#a8aeb8",  # Griff der Rollbalken, bewusst dezent (2,0:1); der hohe Kontrast nimmt Weiß
        "SELECT": "#d7e6fa", "OK": "#187030", "ERROR": "#a93226", "OK_BG": "#d9f2dd", "ERROR_BG": "#f9dcd9",
        "GRID": "#e4e6ea",  # Hilfslinien in Diagrammen
        "TROUGH": "#d3d7de",  # Schiene der Schieberegler
        # QSO: Station 1 bzw. Run-Station, dann abwechselnd die Gegenstationen.
        "STATION_COLORS": ("#1f5fbf", "#a35000", "#287a4c"),
        "BORDER_WIDTH": 1,
        # Fußzeile als dunkles Band (Farben des Kopfbands, widgets/banner.py).
        "BAND": "#1b174d", "BAND_TEXT": "#ffffff", "BAND_MUTED": "#b8c4e8", "BAND_LINK": "#9fe8ff",
        "BAND_ACTIVE": "#2f2380",
        # Verlauf der Fußzeile, gespiegelt zum Kopfband; BAND ist ihre Mitte (dahinter liegen die Elemente).
        "BAND_TOP": "#2a1c6b", "BAND_BOTTOM": "#0b1330",
        # Gewählter Reiter: Farbe des Kopfbands.
        "TAB_SELECTED": "#1b1450", "TAB_SELECTED_TEXT": "#ffffff", "TAB_BORDER": "#1b1450", "TAB_FOCUS": "#ffffff",
    },
    "dark": {
        "BG": "#14172a", "SURFACE": "#1d2138", "BORDER": "#343a5c", "BUTTON": "#262b48",
        "BUTTON_ACTIVE": "#323960", "TEXT": "#e9ebf7", "MUTED": "#a9b0cf", "DISABLED": "#7e87ab",
        "ACCENT": "#8c9bff", "ACCENT_ACTIVE": "#a9b5ff", "FOCUS": "#8c9bff",
        "EDGE": "#7d86ad", "THUMB_ARROW": "#e9ebf7", "THUMB": "#5a6396",
        "SELECT": "#2e3c7a", "OK": "#6fe08a", "ERROR": "#ff8f86", "OK_BG": "#16381f", "ERROR_BG": "#4a1d1d",
        "GRID": "#2a2f4d", "TROUGH": "#343a5c",
        "STATION_COLORS": ("#8cb4ff", "#ffb066", "#6fe0a0"),
        "BORDER_WIDTH": 1,
        "BAND": "#1b174d", "BAND_TEXT": "#ffffff", "BAND_MUTED": "#b8c4e8", "BAND_LINK": "#9fe8ff",
        "BAND_ACTIVE": "#2f2380",
        # Verlauf der Fußzeile, gespiegelt zum Kopfband; BAND ist ihre Mitte (dahinter liegen die Elemente).
        "BAND_TOP": "#2a1c6b", "BAND_BOTTOM": "#0b1330",
        "TAB_SELECTED": "#2f2380", "TAB_SELECTED_TEXT": "#ffffff", "TAB_BORDER": "#8c9bff", "TAB_FOCUS": "#ffffff",
    },
    "contrast": {
        "BG": "#000000", "SURFACE": "#000000", "BORDER": "#ffffff", "BUTTON": "#1a1a1a",
        "BUTTON_ACTIVE": "#333333", "TEXT": "#ffffff", "MUTED": "#e0e0e0", "DISABLED": "#9e9e9e",
        "ACCENT": "#ffd400", "ACCENT_ACTIVE": "#ffe766", "FOCUS": "#ffd400", "SELECT": "#00468c",
        "OK": "#6cf06c", "ERROR": "#ff8080", "OK_BG": "#003d00", "ERROR_BG": "#400000",
        "GRID": "#5a5a5a", "TROUGH": "#767676", "STATION_COLORS": ("#80c8ff", "#ffb84d", "#7cfc9a"),
        "EDGE": "#ffffff", "THUMB": "#ffffff", "THUMB_ARROW": "#000000",
        "BORDER_WIDTH": 2,
        "BAND": "#000000", "BAND_TEXT": "#ffffff", "BAND_MUTED": "#e0e0e0", "BAND_LINK": "#ffd400",
        "BAND_ACTIVE": "#333333", "BAND_TOP": "#000000", "BAND_BOTTOM": "#000000",
        "TAB_SELECTED": "#000000", "TAB_SELECTED_TEXT": "#ffffff", "TAB_BORDER": "#ffffff", "TAB_FOCUS": "#ffd400",
    },
}
PALETTE = "light"
# Die Farben setzt set_palette() aus der Palette ins Modul; die Typangaben machen die Namen
# für Editor und Typprüfung bekannt.
BG: str
SURFACE: str
BORDER: str
BUTTON: str
BUTTON_ACTIVE: str
TEXT: str
MUTED: str
DISABLED: str
ACCENT: str
ACCENT_ACTIVE: str
FOCUS: str
EDGE: str
THUMB: str
THUMB_ARROW: str
SELECT: str
OK: str
ERROR: str
OK_BG: str
ERROR_BG: str
GRID: str
TROUGH: str
STATION_COLORS: tuple
BAND: str
BAND_TEXT: str
BAND_MUTED: str
BAND_LINK: str
BAND_ACTIVE: str
BAND_TOP: str
BAND_BOTTOM: str
TAB_SELECTED: str
TAB_SELECTED_TEXT: str
TAB_BORDER: str
TAB_FOCUS: str
BORDER_WIDTH: int
globals().update(PALETTES[PALETTE])


def set_palette(name: str) -> None:
    """Palette wählen (vor apply(), also beim Programmstart)."""
    global PALETTE
    PALETTE = name if name in PALETTES else "light"
    globals().update(PALETTES[PALETTE])

# Benannte Schriften (erst nach apply() verwendbar).
MONO = "MtMono"             # Mitschrift, Verlauf, Notizen
MONO_LARGE = "MtMonoLarge"  # Gegenüberstellung gesendet/getippt
MONO_ENTRY = "MtMonoEntry"  # Eingabefelder im Contest
STATUS = "MtStatus"
FEEDBACK = "MtFeedback"
SCORE = "MtScore"
SMALL = "MtSmall"
SMALL_ITALIC = "MtSmallItalic"
HEADING = "MtHeading"
# Ein Font-Objekt löscht seine benannte Schrift, sobald es eingesammelt
# wird; daher hier festhalten.
_fonts = []

# Schriftgröße im Programm (Barrierefreiheit): Prozent der Größe bei
# apply(). Alle Tk- und benannten Schriften wachsen mit, ebenso die
# Zeilenhöhe der Tabellen und die Umbruchbreite mehrzeiliger Texte.
# Unter 100 % für kleine Bildschirme (Netbook, Beamer mit wenig Auflösung).
ZOOM_STEPS = (75, 90, 100, 110, 125, 150, 175, 200)
NORMAL_ZOOM = 100  # Grundeinstellung, Strg+0
_STD_FONTS = ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
              "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont")
_base_sizes = {}  # Schriftname -> Größe bei 100 %
INDICATOR_SIZE = 10  # Kästchen von Schaltern bei 100 % (wie clam)
ARROW_SIZE = 14  # Pfeile, Breite der Rollbalken, Dicke der Schieberegler bei 100 % (wie clam)
SLIDER_LENGTH = 30  # Griff der Schieberegler bei 100 % (wie clam)
_scale: int = 100


def _named_fonts(root) -> None:
    """Legt die benannten Schriften (MONO, STATUS, FEEDBACK …) an, abgeleitet
    von der Systemschrift (mindestens 10 pt), und merkt ihre Grundgrößen für
    die Schriftgröße."""
    base = tkfont.nametofont("TkDefaultFont", root=root)
    family = base.actual("family")
    size = max(base.actual("size"), 10)
    base.configure(size=size)
    tkfont.nametofont("TkTextFont", root=root).configure(size=size)
    mono = tkfont.nametofont("TkFixedFont", root=root).actual("family")
    for name, fam, sz, extra in (
        (MONO, mono, size + 1, {}),
        (MONO_LARGE, mono, size + 3, {}),
        (MONO_ENTRY, mono, size + 6, {}),
        (STATUS, family, size + 3, {}),
        (FEEDBACK, family, size + 8, {"weight": "bold"}),
        (SCORE, family, size + 2, {"weight": "bold"}),
        (SMALL, family, size - 1, {}),
        (SMALL_ITALIC, family, size - 1, {"slant": "italic"}),
        (HEADING, family, size, {"weight": "bold"}),
    ):
        _fonts.append(tkfont.Font(root=root, name=name, family=fam, size=sz, exists=False, **extra))
    global _scale
    _scale = 100
    _base_sizes.clear()
    for name in _STD_FONTS + (MONO, MONO_LARGE, MONO_ENTRY, STATUS, FEEDBACK, SCORE, SMALL, SMALL_ITALIC, HEADING):
        try:
            named = tkfont.nametofont(name, root=root)
        except tk.TclError:
            continue
        _base_sizes[name] = int(named.cget("size")) or named.actual("size")


def scale() -> int:
    """Aktuelle Schriftgröße in Prozent."""
    return _scale


def scaled(pixels: int) -> int:
    """Pixelmaß (z. B. Umbruchbreite) für die aktuelle Schriftgröße."""
    return round(pixels * _scale / 100)


def scaled_size(size: int, low: int, high: int) -> int:
    """Startgröße einer eigenen Schrift (Fenster mit eigenem A−/A+) für die
    aktuelle Schriftgröße, begrenzt auf `low` … `high`."""
    return min(max(scaled(size), low), high)


def scaled_geometry(window, width: int, height: int) -> str:
    """Fenstergröße „BxH“ für die aktuelle Schriftgröße, höchstens so groß
    wie der Bildschirm erlaubt."""
    return (f"{min(scaled(width), window.winfo_screenwidth() - 40)}"
            f"x{min(scaled(height), window.winfo_screenheight() - 80)}")


def set_scale(root, percent: int) -> None:
    """Schriftgröße für das ganze Programm (ZOOM_STEPS[0] … [-1] Prozent)."""
    global _scale
    _scale = min(max(int(percent), ZOOM_STEPS[0]), ZOOM_STEPS[-1])
    for name, size in _base_sizes.items():
        tkfont.nametofont(name, root=root).configure(size=round(size * _scale / 100))
    _row_height(ttk.Style(root), root)
    scale_wraps(root)
    _scale_trees(root)


def zoom_step(percent: int, direction: int) -> int:
    """Nächste Stufe aus ZOOM_STEPS nach oben (+1) oder unten (−1)."""
    if direction > 0:
        return next((step for step in ZOOM_STEPS if step > percent), ZOOM_STEPS[-1])
    return next((step for step in reversed(ZOOM_STEPS) if step < percent), ZOOM_STEPS[0])


# Umbruch an die Breite des Elternelements: Abstand zum rechten Rand und
# kleinste Breite, ab der das gilt (darunter wäre es nur noch ein Wort je Zeile).
WRAP_MARGIN = 4
MIN_WRAP = 120
# Längste Zeile im Hauptfenster: Sehr breite Zeilen liest man schlecht.
MAX_WRAP = 900


def scale_wraps(widget) -> None:
    """Umbruchbreiten unter `widget` an die Schriftgröße anpassen; die
    ursprüngliche Breite merkt sich jedes Widget beim ersten Mal."""
    for child in widget.winfo_children():
        base = getattr(child, "_mt_wrap", None)
        if base is None:
            try:
                base = int(float(str(child.cget("wraplength"))))
            except (tk.TclError, ValueError):
                base = 0
            setattr(child, "_mt_wrap", base)  # ursprüngliche Breite am Widget merken
        if base:
            _set_wrap(child, base)
        scale_wraps(child)


def _set_wrap(label, base: int) -> None:
    """Umbruchbreite `base` für die Schriftgröße, aber nie breiter als der
    Platz, den der Text im Fenster hat (sonst schnitte große Schrift ihn ab)."""
    wrap = scaled(base)
    room = getattr(label, "_mt_room", 0)
    if room >= scaled(MIN_WRAP):
        wrap = min(room, scaled(MAX_WRAP)) if _fills_room(label) else min(wrap, room)
    if str(label.cget("wraplength")) != str(wrap):
        label.configure(wraplength=wrap)


def _fit_wrap(label, width: int) -> None:
    """Breite des Elternelements geändert: Platz rechts vom Textanfang merken;
    enger umbrechen nur, wenn der Text wirklich übersteht, weiter nur, wenn
    wirklich mehr Platz da ist. Bestimmt der Text selbst die Breite seines
    Elternelements, ändert sich so nichts – sonst würde jede Runde den Umbruch
    um den Rand enger und das Elternelement schmaler, ohne Ende."""
    try:
        room = width - max(label.winfo_x(), 0) - _right_pad(label) - scaled(WRAP_MARGIN)
        label._mt_room = room
        full = min(room, scaled(MAX_WRAP)) if _fills_room(label) else scaled(label._mt_wrap)
        current = int(float(str(label.cget("wraplength"))))
        if label.winfo_reqwidth() > room + scaled(WRAP_MARGIN):
            wrap = max(min(full, room), scaled(MIN_WRAP))
        elif room > current:
            wrap = min(full, room)
        else:
            return
        if wrap != current:
            label.configure(wraplength=wrap)
    except (tk.TclError, ValueError):
        pass


def _fills_room(label) -> bool:
    """Darf `label` den ganzen Platz bis zum rechten Rand nutzen statt an
    seiner Grundbreite umzubrechen? Nur im Hauptfenster (Dialoge richten ihre
    Größe nach dem Inhalt), linksbündig und wenn rechts daneben nichts mehr
    kommt."""
    if str(label.winfo_toplevel()) != ".":
        return False
    # Nicht in umrandeten Kästen: Dort bestimmt der Text die Breite mit, und
    # Umbruch und Kasten schaukeln sich endlos auf.
    box = label.master
    while box is not None:
        if box.winfo_class() == "TLabelframe":
            return False
        box = box.master
    manager = label.winfo_manager()
    if manager == "grid":
        return "w" in str(label.grid_info().get("sticky", ""))
    if manager != "pack":
        return False
    info = label.pack_info()
    if str(info.get("side")) == "left":
        return label.master.pack_slaves()[-1] is label
    return str(info.get("side")) == "top" and (str(info.get("anchor")) == "w" or str(info.get("fill")) in ("x", "both"))


def _right_pad(widget) -> int:
    """Rechter Außenabstand (padx) von `widget` bei pack oder grid; der Text
    darf nicht bis in ihn hinein umbrechen, sonst fehlen rechts Buchstaben."""
    manager = widget.winfo_manager()
    if manager not in ("pack", "grid"):
        return 0
    pad: Any = (widget.pack_info() if manager == "pack" else widget.grid_info()).get("padx", 0)
    if isinstance(pad, (tuple, list)):
        pad = pad[-1] if pad else 0
    try:
        return int(pad)
    except (TypeError, ValueError):
        return 0


def _row_height(style, root) -> None:
    """Maße, die nicht von selbst mit der Schrift wachsen: Tabellenzeilen,
    die Kästchen von Schaltern, Pfeile von Zahlenfeldern und Klapplisten,
    Rollbalken und Schieberegler."""
    row_height = tkfont.nametofont("TkDefaultFont", root=root).metrics("linespace") + 8
    style.configure("Treeview", rowheight=row_height)
    for widget in ("TCheckbutton", "TRadiobutton"):
        style.configure(widget, indicatorsize=scaled(INDICATOR_SIZE))
    for widget in ("TSpinbox", "TCombobox", "TScrollbar", "TScale"):
        style.configure(widget, arrowsize=scaled(ARROW_SIZE))
    style.configure("TScale", sliderlength=scaled(SLIDER_LENGTH))


def _tree_focus_row(event) -> None:
    """Fokus in einer Tabelle ohne aktuelle Zeile: die gewählte, sonst die
    erste wird aktuell (und gewählt), damit die Pfeiltasten gehen."""
    tree = event.widget
    try:
        if tree.focus():
            tree.see(tree.focus())
            return
        rows = tree.selection() or tree.get_children()
        if rows:
            tree.focus(rows[0])
            if not tree.selection():
                tree.selection_set(rows[0])
            tree.see(rows[0])
    except tk.TclError:
        pass


def _tree_see_selection(event) -> None:
    """Gewählte Zeile in der Tabelle ins Bild rollen (auch bei Wahl per Programm)."""
    tree = event.widget
    try:
        if tree.selection():
            tree.see(tree.selection()[0])
    except tk.TclError:
        pass


def apply(root) -> None:
    """Wendet Farben, Schriften und Stile des gewählten Farbschemas auf das
    ganze Programm an (einmal beim Start, vor dem Aufbau der Fenster)."""
    _named_fonts(root)
    root.configure(background=BG)
    # Klassische Tk-Widgets (Text, Canvas, Klappliste der Combobox).
    root.option_add("*Text.background", SURFACE)
    root.option_add("*Text.foreground", TEXT)
    root.option_add("*Text.relief", "flat")
    root.option_add("*Text.highlightThickness", BORDER_WIDTH)
    root.option_add("*Text.insertBackground", TEXT)
    root.option_add("*Text.selectForeground", TEXT)
    root.option_add("*Text.highlightBackground", BORDER)
    root.option_add("*Text.highlightColor", FOCUS)
    root.option_add("*Text.selectBackground", SELECT)
    root.option_add("*Canvas.background", BG)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.background", SURFACE)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECT)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    # Schalter, Zahlenfelder und Schieberegler als klassische Widgets: So baut
    # Tk 9.1 sie bei laufendem Screenreader statt der ttk-Widgets
    # (tkcompat.py). Ohne diese Farben stünden sie grau im Fenster, im hohen
    # Kontrast unlesbar, und ohne Fokusrahmen.
    for cls in tkcompat.CLASSIC:
        # Das Zahlenfeld mit heller Eingabefläche wie die anderen Felder.
        for option, value in (("background", SURFACE if cls == "Spinbox" else BG), ("foreground", TEXT), ("activeBackground", BUTTON_ACTIVE),
                              ("activeForeground", TEXT), ("disabledForeground", DISABLED),
                              ("highlightBackground", BG), ("highlightColor", FOCUS),
                              ("highlightThickness", max(BORDER_WIDTH, 2)), ("selectColor", SURFACE),
                              ("troughColor", TROUGH), ("insertBackground", TEXT),
                              ("selectBackground", SELECT), ("selectForeground", TEXT),
                              ("buttonBackground", BUTTON), ("readonlyBackground", SURFACE)):
            root.option_add(f"*{cls}.{option}", value)
    # Knöpfe und Schalter sind per Tab erreichbar (Tastaturbedienung), nehmen
    # beim Anklicken mit der Maus aber keinen Fokus: Die Leertaste heißt in
    # den Reitern "Wiederholen" und würde sonst den zuletzt angeklickten Knopf
    # auslösen (z. B. Start/Stop).
    try:
        root.tk.eval(
            "proc ::ttk::clickToFocus {w} {"
            " if {[winfo class $w] in {TButton TCheckbutton TRadiobutton}} return;"
            " if {[ttk::takesFocus $w]} { focus $w } }")
    except tk.TclError:
        pass
    # Enter löst einen Knopf mit Tastaturfokus aus wie die Leertaste (ttk
    # kennt von sich aus nur die Leertaste). „break“: Ein Enter des Fensters
    # (etwa „Weiter“ in der Tagesübung) soll nicht zusätzlich greifen.
    for key in ("<Return>", "<KP_Enter>"):
        root.tk.eval(f"bind TButton {key} {{ ttk::button::activate %W; break }}")
    # Tabellen: Die Pfeiltasten wandern von der aktuellen Zeile aus; ohne
    # eine (mit Tab hineingesprungen) täten sie nichts.
    root.bind_class("Treeview", "<FocusIn>", _tree_focus_row, add="+")
    root.bind_class("Treeview", "<<TreeviewSelect>>", _tree_see_selection, add="+")
    # In Textfeldern (Notizen, eigener Text) führt Tab weiter, statt ein
    # Tabzeichen einzufügen; wie Tk selbst über tk::TabToWindow, damit das
    # Ziel <<TraverseIn>> bekommt (Fokus-Ansage).
    root.bind_class("Text", "<Tab>", lambda e: _tab_from(e, forward=True))
    for back in ("<Shift-Tab>", "<Shift-ISO_Left_Tab>"):  # X11 meldet Umschalt+Tab als ISO_Left_Tab
        try:
            root.bind_class("Text", back, lambda e: _tab_from(e, forward=False))
        except tk.TclError:
            pass

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        ".", background=BG, foreground=TEXT, bordercolor=BORDER, darkcolor=BG, lightcolor=BG,
        troughcolor=BUTTON, focuscolor=ACCENT, selectbackground=SELECT, selectforeground=TEXT,
        insertcolor=TEXT, font="TkDefaultFont", focusthickness=2,
    )
    # clam färbt Markierungen in Feldern ohne Fokus grau mit weißer Schrift
    # (2,8:1); wie mit Fokus bleibt der Kontrast so hoch.
    style.map(".", foreground=[("disabled", DISABLED)], selectbackground=[("!focus", SELECT)],
              selectforeground=[("!focus", TEXT)])

    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG)
    style.configure("Hint.TLabel", foreground=MUTED)
    style.configure("Status.TLabel", font=STATUS)
    style.configure("Feedback.TLabel", font=FEEDBACK)
    style.configure("Score.TLabel", font=SCORE)
    style.configure("Footer.TLabel", foreground=MUTED, font=SMALL)

    style.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid", borderwidth=BORDER_WIDTH)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED, font=HEADING)

    style.configure("TButton", background=BUTTON, bordercolor=BORDER, lightcolor=BUTTON, darkcolor=BUTTON,
                    padding=(10, 2), anchor="center", borderwidth=BORDER_WIDTH)
    # Tastaturfokus deutlich sichtbar: Rahmen innen und außen in der
    # Akzentfarbe (beim Akzent-Knopf in der Schriftfarbe), Schalter mit
    # hinterlegter Beschriftung, Schieberegler mit farbiger Schiene.
    style.map("TButton",
              background=[("disabled", BG), ("pressed", BUTTON_ACTIVE), ("active", BUTTON_ACTIVE)],
              lightcolor=[("disabled", BG), ("focus", ACCENT), ("active", BUTTON_ACTIVE)],
              darkcolor=[("disabled", BG), ("focus", ACCENT), ("active", BUTTON_ACTIVE)],
              bordercolor=[("focus", ACCENT)])
    # Schrift auf dem Akzent: weiß auf Blau, im hohen Kontrast schwarz auf Gelb.
    style.configure("Accent.TButton", background=ACCENT, foreground=SURFACE, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, font=HEADING, padding=(18, 4))
    style.map("Accent.TButton",
              background=[("disabled", BUTTON), ("pressed", ACCENT_ACTIVE), ("active", ACCENT_ACTIVE)],
              # Fokus zweifarbig: innen Hintergrund, außen Schrift – hebt sich
              # vom Knopf und von der Umgebung ab, auch Gelb auf Schwarz.
              lightcolor=[("disabled", BUTTON), ("focus", BG), ("active", ACCENT_ACTIVE)],
              darkcolor=[("disabled", BUTTON), ("focus", BG), ("active", ACCENT_ACTIVE)],
              foreground=[("disabled", DISABLED)],
              bordercolor=[("disabled", BORDER), ("focus", TEXT)])
    # Flacher Knopf ohne Rahmen, z. B. zum Auf-/Zuklappen.
    style.configure("Flat.TButton", background=BG, bordercolor=BG, lightcolor=BG, darkcolor=BG,
                    foreground=ACCENT, padding=(2, 2))
    # Fokus wie bei den anderen Knöpfen dreifach (Rand, hell, dunkel), sonst
    # ist der Rahmen um den flachen Knopf bei großer Schrift kaum zu sehen.
    style.map("Flat.TButton", background=[("active", BUTTON)],
              lightcolor=[("focus", ACCENT), ("active", BUTTON)], darkcolor=[("focus", ACCENT), ("active", BUTTON)],
              bordercolor=[("focus", ACCENT), ("active", BUTTON)])

    # Fortschrittsbalken (Tagesübung, Update): Akzentfarbe auf der Schiene statt clam-Grau.
    style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=TROUGH, bordercolor=EDGE,
                    lightcolor=ACCENT, darkcolor=ACCENT)

    # Fußzeile: dunkles Band mit heller Schrift (Kontrast je mindestens 7:1).
    style.configure("Band.TFrame", background=BAND)
    style.configure("Band.TLabel", background=BAND, foreground=BAND_TEXT)
    style.configure("BandFooter.TLabel", background=BAND, foreground=BAND_MUTED, font=SMALL)
    style.configure("Band.TButton", background=BAND, bordercolor=BAND, lightcolor=BAND, darkcolor=BAND,
                    foreground=BAND_LINK, padding=(2, 2))
    style.map("Band.TButton", background=[("active", BAND_ACTIVE)],
              lightcolor=[("focus", BAND_LINK), ("active", BAND_ACTIVE)],
              darkcolor=[("focus", BAND_LINK), ("active", BAND_ACTIVE)],
              bordercolor=[("focus", BAND_LINK), ("active", BAND_ACTIVE)])

    for widget in ("TEntry", "TSpinbox", "TCombobox"):
        style.configure(widget, fieldbackground=SURFACE, background=BUTTON, bordercolor=EDGE,
                        lightcolor=SURFACE, darkcolor=SURFACE, arrowcolor=MUTED, padding=(4, 2),
                        borderwidth=BORDER_WIDTH)
        style.map(widget, bordercolor=[("focus", FOCUS), ("disabled", BORDER)],
                  fieldbackground=[("disabled", BG), ("readonly", SURFACE)],
                  background=[("active", BUTTON_ACTIVE)])
    # clam färbt die Schrift einer fokussierten Klappliste weiß (für ein
    # blaues Feld); unser Feld bleibt weiß, also auch die Schrift dunkel.
    style.map("TCombobox", fieldbackground=[("readonly", SURFACE), ("disabled", BG)],
              foreground=[("disabled", DISABLED), ("readonly", TEXT)],
              selectbackground=[("readonly", SURFACE)], selectforeground=[("readonly", TEXT)])

    for widget in ("TCheckbutton", "TRadiobutton"):
        style.configure(widget, background=BG, indicatorbackground=SURFACE, indicatorforeground=ACCENT,
                        upperbordercolor=MUTED, lowerbordercolor=MUTED, padding=(0, 2))
        style.map(widget, background=[("focus", SELECT), ("active", BG)],
                  indicatorbackground=[("disabled", BG), ("pressed", SELECT), ("selected", SURFACE)])

    style.configure("TScale", background=BUTTON, troughcolor=TROUGH, bordercolor=EDGE,
                    lightcolor=BUTTON, darkcolor=BUTTON)
    style.map("TScale", background=[("disabled", BG), ("active", ACCENT)], troughcolor=[("focus", ACCENT)],
              bordercolor=[("disabled", BORDER)])
    # Griff in THUMB: in der hellen Palette dezent, im hohen Kontrast weiß.
    style.configure("TScrollbar", background=THUMB, troughcolor=BG, bordercolor=BG, arrowcolor=THUMB_ARROW,
                    lightcolor=THUMB, darkcolor=THUMB)
    style.map("TScrollbar", background=[("active", EDGE)], lightcolor=[("active", EDGE)],
              darkcolor=[("active", EDGE)])
    style.configure("TSeparator", background=BORDER)

    style.configure("TNotebook", background=BG, bordercolor=BORDER, tabmargins=(2, 4, 2, 0))
    style.configure("TNotebook.Tab", background=BUTTON, foreground=MUTED, bordercolor=BORDER,
                    lightcolor=BUTTON, darkcolor=BUTTON, padding=(5, 3), font=SMALL)
    style.map("TNotebook.Tab",
              background=[("selected", TAB_SELECTED), ("active", BUTTON_ACTIVE)],
              lightcolor=[("selected", TAB_SELECTED)],
              darkcolor=[("selected", TAB_SELECTED)],
              bordercolor=[("selected", TAB_BORDER)],
              # Fokusring auf dem gewählten Reiter: auf der dunklen Reiterfläche in heller Farbe sichtbar.
              focuscolor=[("selected", TAB_FOCUS)],
              foreground=[("selected", TAB_SELECTED_TEXT), ("disabled", DISABLED)],
              expand=[("selected", (1, 1, 1, 0))])

    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
                    bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE)
    _row_height(style, root)
    style.map("Treeview", background=[("selected", SELECT)], foreground=[("selected", TEXT)])
    style.configure("Treeview.Heading", background=BUTTON, foreground=MUTED, bordercolor=BORDER,
                    lightcolor=BUTTON, darkcolor=BUTTON, font=HEADING, padding=(4, 3))
    style.map("Treeview.Heading", background=[("active", BUTTON_ACTIVE)])
    # Später geöffnete Fenster: Umbruchbreiten gleich passend zur Schriftgröße.
    root.bind_class("Toplevel", "<Map>", _on_window_shown, add="+")


def _tab_from(event, forward: bool) -> str:
    """Tab bzw. Umschalt+Tab im Textfeld: zum nächsten bzw. vorigen Feld, ohne Tabzeichen."""
    _tab_to(event.widget.tk_focusNext() if forward else event.widget.tk_focusPrev())
    return "break"


def _tab_to(widget) -> None:
    if widget is not None:
        widget.tk.call("tk::TabToWindow", widget)


def _on_window_shown(event) -> None:
    if _scale != 100 and isinstance(event.widget, tk.Toplevel):
        scale_wraps(event.widget)


# Zahl und Einheit bleiben beim Umbruch zusammen („400 Hz“, nicht „400“ am
# Zeilenende und „Hz“ in der nächsten): geschütztes Leerzeichen dazwischen.
_UNIT_SPACE = re.compile(r"(\d) (k?Hz|dB|%|WPM|s|ms|Min\.?|min)(?!\w)")


def keep_units(text: str) -> str:
    return _UNIT_SPACE.sub("\\1\u00a0\\2", text)


def hint(parent, text=None, textvariable=None, wrap=None, **kwargs) -> ttk.Label:
    """Gedämpfter Erklärtext; mit `wrap` (Pixel) mehrzeilig, linksbündig."""
    if text is not None:
        kwargs["text"] = keep_units(text) if wrap else text
    if textvariable is not None:
        kwargs["textvariable"] = textvariable
    if wrap:
        kwargs.update(wraplength=wrap, justify="left")
    label = ttk.Label(parent, style="Hint.TLabel", **kwargs)
    return fit_wrap(label, wrap) if wrap else label


def fit_wrap(label, wrap: int):
    """`label` bei `wrap` Pixeln (mit der Schriftgröße wachsend) umbrechen,
    aber nie breiter als der Platz im Elternelement – sonst schnitte große
    Schrift den Text rechts ab. Im Hauptfenster nutzen linksbündige Texte den
    ganzen Platz (siehe _fills_room). Gibt `label` zurück."""
    label.configure(wraplength=scaled(wrap))
    label._mt_wrap = wrap
    label.master.bind("<Configure>", lambda e: _fit_wrap(label, e.width), add="+")
    return label


def fit_columns(tree, widths: dict) -> None:
    """Spalten von `tree` mindestens `widths` Pixel breit (bei 100 %) und so
    breit wie ihre Überschrift, mit der Schriftgröße wachsend; die letzte
    nimmt den Rest. Passt die Tabelle nicht (große Schrift, schmales
    Fenster), rollt sie waagerecht: Rollbalken darunter, sobald nötig, und
    Pfeil links/rechts. `tree` muss mit pack angeordnet sein."""
    tree._mt_columns = widths
    tree._mt_rows = int(tree.cget("height"))
    if not tree.cget("yscrollcommand"):
        # Ohne eigenen senkrechten Rollbalken: bei gekürzter Tabelle sagt eine Zeile darunter, was fehlt.
        more = tree._mt_more = ttk.Label(tree.master, style="Hint.TLabel")
        tree.configure(yscrollcommand=lambda first, last: _show_more(tree, more, first, last))
    bar = tree._mt_xbar = ttk.Scrollbar(tree.master, orient="horizontal", command=tree.xview)
    tree.configure(xscrollcommand=lambda first, last: _show_xbar(tree, bar, first, last))
    for key, step in (("<Left>", -1), ("<Right>", 1)):
        tree.bind(key, lambda e, direction=step: (tree.xview_scroll(direction * scaled(X_SCROLL_STEP), "units"), "break")[1])
    _size_columns(tree)


# Bei großer Schrift zeigt eine Tabelle weniger Zeilen (nie unter dieser Zahl), damit sie
# nicht höher wird als der Bildschirm; die übrigen Zeilen rollen.
MIN_TREE_ROWS = 4

def tree_rows(rows: int) -> int:
    """Zeilen, die eine Tabelle für `rows` Zeilen bei der jetzigen Schriftgröße zeigt."""
    return min(rows, max(MIN_TREE_ROWS, round(rows * 100 / _scale)))


def set_tree_rows(tree, rows: int) -> None:
    """Höhe einer Tabelle mit fit_columns auf `rows` Zeilen setzen (wächst mit dem Inhalt),
    bei großer Schrift gekürzt; ein Zoomwechsel rechnet von diesem Wert aus."""
    tree._mt_rows = rows
    tree.configure(height=tree_rows(rows))


def _show_more(tree, label, first, last) -> None:
    """Zeile unter einer gekürzten Tabelle: welche Zeilen zu sehen sind; weg, wenn alle passen."""
    try:
        total = len(tree.get_children())
        if (float(first) <= 0 and float(last) >= 1) or total == 0:
            if label.winfo_manager():
                label.pack_forget()
            return
        label.configure(text=tr("Zeilen {first} bis {last} von {total}, weitere mit Pfeil abwärts").format(
            first=round(float(first) * total) + 1, last=round(float(last) * total), total=total))
        if not label.winfo_manager() and tree.pack_info().get("side", "top") == "top":
            bar = getattr(tree, "_mt_xbar", None)
            label.pack(after=bar if bar is not None and bar.winfo_manager() else tree, anchor="w")
    except tk.TclError:
        pass


# So viele Pixel (bei 100 %) rollt Pfeil links/rechts eine Tabelle.
X_SCROLL_STEP = 60


def show_xbar(tree) -> None:
    """Rollbalken einer Tabelle mit fit_columns nach ihrer jetzigen Ansicht
    zeigen oder verbergen (nach erneutem Einblenden)."""
    _show_xbar(tree, tree._mt_xbar, *tree.xview())


def hide_xbar(tree) -> None:
    """Rollbalken einer Tabelle mit fit_columns verbergen (die Tabelle selbst wird ausgeblendet)."""
    bar = getattr(tree, "_mt_xbar", None)
    if bar is not None:
        bar.pack_forget()


def _show_xbar(tree, bar, first, last) -> None:
    """Waagerechten Rollbalken nur zeigen, wenn die Tabelle nicht passt."""
    bar.set(first, last)
    needed = float(first) > 0 or float(last) < 1
    try:
        if needed and not bar.winfo_manager():
            if tree.pack_info().get("side", "top") == "top":
                bar.pack(after=tree, fill="x")
            else:  # neben einem senkrechten Rollbalken: unter der Tabelle, vor ihr gepackt
                bar.pack(before=tree, side="bottom", fill="x")
        elif not needed and bar.winfo_manager():
            bar.pack_forget()
    except tk.TclError:
        pass


def _size_columns(tree) -> None:
    try:
        font = tkfont.Font(name=HEADING, exists=True)
    except tk.TclError:  # ohne apply() (einzelne Teile, Tests)
        font = tkfont.nametofont("TkHeadingFont")
    columns = tree["columns"]
    for index, column in enumerate(columns):
        width = max(scaled(tree._mt_columns.get(column, 60)), font.measure(tree.heading(column, "text")) + scaled(14))
        tree.column(column, width=width, minwidth=width, stretch=index == len(columns) - 1)
    tree.configure(height=tree_rows(tree._mt_rows))


def _scale_trees(widget) -> None:
    """Spaltenbreiten aller Tabellen mit fit_columns an die Schriftgröße anpassen."""
    for child in widget.winfo_children():
        if getattr(child, "_mt_columns", None) is not None:
            _size_columns(child)
        _scale_trees(child)


def counts_line(parent, variable, padx=10, after=None):
    """Zeile „Zählt für: …“ eines Übungsreiters, über der Erklärung: unter der
    Zeile „Inhalt:“ (`after`), sonst ganz oben. Erst aufrufen, wenn der Reiter
    gebaut ist."""
    label = hint(parent, textvariable=variable, wrap=560)
    where = {"after": after} if after else {"before": parent.pack_slaves()[0]}
    label.pack(anchor="w", padx=padx, pady=(4, 0), **where)
    return label


def place_above(anchor, *widgets) -> None:
    """Schon gepackte `widgets` in dieser Reihenfolge über `anchor` stellen,
    auch in der Tab-Reihenfolge (Startzeile über den Optionen)."""
    for widget in widgets:
        widget.pack_configure(before=anchor)
        widget.lower(anchor)


def pack_when_filled(widget, *variables, keep=lambda: False):
    """`widget` (letztes in seinem Rahmen) nur zeigen, solange eine der
    `variables` Text hat: Leer nähme es nur Platz weg. Solange `keep` gilt
    (Durchgang läuft), bleibt der Platz frei, damit darunter nichts springt.
    Zurück kommt die Funktion, die nach einem Wechsel von `keep` aufzurufen ist."""
    info = widget.pack_info()
    info.pop("in", None)

    def update(*_):
        if not keep() and not any(variable.get() for variable in variables):
            widget.pack_forget()
        elif not widget.winfo_manager():
            widget.pack(**info)

    for variable in variables:
        variable.trace_add("write", update)
    update()
    return update


def card(parent, text: str, **pack) -> ttk.LabelFrame:
    """Umrandete Gruppe mit Titel, schon gepackt (Standard: volle Breite)."""
    box = ttk.LabelFrame(parent, text=text, padding=(8, 4, 8, 8))
    box.pack(**({"fill": "x", "padx": 10, "pady": 5} | pack))
    return box

