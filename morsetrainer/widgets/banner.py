"""Kopfband: schmales Zierband über dem Fenster (Farbverlauf, Titel und eine
Morsezeile „CQ“ aus Punkten und Strichen).

Rein Schmuck und ohne Bedeutung für die Bedienung: nicht fokussierbar, für
die Sprachansage unsichtbar, ohne Bilddateien (alles wird mit Canvas-Linien
gezeichnet und passt sich der Breite und der Schriftgröße an). Bei hohem
Kontrast und im Kompaktmodus zeigt die App es nicht (siehe app.py)."""
import tkinter as tk

from morsetrainer.i18n import tr
from morsetrainer.widgets import theme

# Das Band ist in beiden Paletten gleich dunkel; Titel und Untertitel haben
# darauf mindestens 7:1.
TOP = (0x0b, 0x13, 0x30)
BOTTOM = (0x2a, 0x1c, 0x6b)
TITLE = "#ffffff"
SUBTITLE = "#9fe8ff"
DOT = "#ff9f43"
DASH = "#8fd3ff"
CQ = "-.-. --.-"  # CQ in Morsezeichen; Leerzeichen trennt die Buchstaben


def hex_mix(top: str, bottom: str, t: float) -> str:
    """Farbe zwischen `top` (t=0) und `bottom` (t=1), beide als „#rrggbb“."""
    a = [int(top[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bottom[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def paint_gradient(canvas: tk.Canvas, top: str, bottom: str, tag: str = "gradient") -> None:
    """Senkrechter Verlauf über die ganze Fläche, hinter allem anderen auf dem Canvas."""
    canvas.delete(tag)
    width, height = canvas.winfo_width(), canvas.winfo_height()
    for y in range(height):
        canvas.create_line(0, y, width, y, fill=hex_mix(top, bottom, y / max(height - 1, 1)), tags=tag)
    canvas.tag_lower(tag)


class Banner(tk.Canvas):
    HEIGHT = 46  # Pixel bei 100 % Schriftgröße

    def __init__(self, master):
        super().__init__(master, height=theme.scaled(self.HEIGHT), highlightthickness=0, bd=0, takefocus=0)
        self.bind("<Configure>", lambda _e: self.redraw())

    def redraw(self) -> None:
        self.delete("all")
        width, height = self.winfo_width(), theme.scaled(self.HEIGHT)
        self.configure(height=height)
        if width < 10:
            return
        paint_gradient(self, "#%02x%02x%02x" % TOP, "#%02x%02x%02x" % BOTTOM)
        pad = theme.scaled(14)
        self.create_text(pad, height // 2 - theme.scaled(6), anchor="w", text="MORSETRAINER", fill=TITLE,
                         font=theme.SCORE)
        self.create_text(pad, height // 2 + theme.scaled(11), anchor="w", text=tr("Hören. Verstehen. Funken."),
                         fill=SUBTITLE, font=theme.SMALL)
        # Morsezeile rechts, so oft wiederholt wie Platz ist (Abstand zwischen den Wiederholungen: Wortpause).
        unit = theme.scaled(5)
        run_width = self._run_width(unit)
        runs = max(1, min(3, (width - theme.scaled(360)) // max(run_width + 6 * unit, 1)))
        self._morse_row(width - pad - runs * run_width - (runs - 1) * 6 * unit, width - pad, height,
                        max(theme.scaled(4), 2), unit, runs=runs)

    @staticmethod
    def _run_width(unit: int) -> int:
        """Breite einer „CQ“-Zeile ohne die Pause danach."""
        return sum(unit * (n + 1) if ch != " " else 2 * unit
                   for ch, n in ((c, 1 if c == "." else 3 if c == "-" else 0) for c in CQ))

    def _morse_row(self, left: int, right: int, height: int, bar: int, unit: int, runs) -> None:
        """Zeichnet „CQ“ ab `left`, `runs`-mal (None: so oft, wie bis `right` passt)."""
        y0 = height // 2 - bar // 2
        x, count = left, 0
        while x + self._run_width(unit) <= right and (runs is None or count < runs):
            for ch in CQ:
                if ch == " ":
                    x += 2 * unit
                    continue
                n = 1 if ch == "." else 3
                self.create_rectangle(x, y0, x + n * unit, y0 + bar, outline="", fill=DOT if ch == "." else DASH)
                x += (n + 1) * unit
            x += 6 * unit
            count += 1
