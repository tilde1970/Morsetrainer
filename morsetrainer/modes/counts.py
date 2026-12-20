"""Die Zeile „Zählt für: …“ der Übungsreiter. Eigenes Modul ohne weitere
Abhängigkeiten, damit jeder Reiter es laden kann."""

from morsetrainer.i18n import tr


def counts_text(lesson: bool = False, cards: bool = False, awards: bool = False) -> str:
    """Zeile „Zählt für: …“ unter der Wahl einer Übung; die Übungszeit zählt immer."""
    if lesson and cards:
        return tr("Zählt für: Lektion, Lernkartei, Diplome und Übungszeit")
    if lesson:
        return tr("Zählt für: Lektion, Diplome und Übungszeit")
    if cards:
        return tr("Zählt für: Lernkartei, Diplome und Übungszeit")
    if awards:
        return tr("Zählt für: Diplome und Übungszeit")
    return tr("Zählt für: Übungszeit")
