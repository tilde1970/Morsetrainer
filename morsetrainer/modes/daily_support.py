"""Schnittstelle der Reiter für die Tagesübung (core/daily.py).

Die Tagesübung schaltet nacheinander vorhandene Reiter mit festen
Einstellungen ein. Jeder beteiligte Reiter erbt DailyModeMixin:

- daily_configure(minutes, **werte): feste Einstellungen setzen (dieselben
  Schlüssel wie settings()), Dauer des Blocks in Minuten (auch krumme
  Werte), Einstellungskarte ausblenden. Vorher werden genau die Werte der
  Schlüssel in `daily_keys` gemerkt.
- daily_release(): diese Werte zurückstellen, Karte wieder zeigen. Was der
  Reiter beim Üben lernt (Zeitlimit, Gruppenlänge, Rufz-Bestwert), bleibt.
- daily_result(): Ergebnis des zuletzt beendeten Durchgangs.

Der Reiter merkt sich dafür in `options_card` seine Einstellungskarte und
ruft beim Auswerten _remember_result() auf; die längste Serie richtiger
Antworten beim ersten Hören zählt er in _count_streak()."""
import time
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Optional

from morsetrainer.core import review, stats
from morsetrainer.i18n import N_, number, tr
from morsetrainer.widgets import announcer

# Schluss der Erklärung in jeder Übung von „Einzeln“, außerhalb der Tagesübung
# (dort beenden F5 und Esc die ganze Tagesübung).
END_HINT = N_("Weiter geht es von selbst. F5 oder Esc beendet und zeigt das Ergebnis.")


class DailyModeMixin:
    # Schlüssel aus settings(), die die Tagesübung setzt und danach zurückstellt.
    """Tagesübungs-Schnittstelle eines Reiters (siehe Modulbeschreibung)."""
    # Was der Reiter selbst mitbringt (nur Typangaben, keine Vorgaben: die Methoden des Reiters bleiben maßgeblich).
    settings: Callable[[], dict]
    restore_settings: Callable[[dict], None]
    start_button: ttk.Button
    daily_keys = ()
    daily_minutes = None   # Dauer des laufenden Tagesübungs-Blocks, sonst None
    last_result = None
    _daily_saved = None
    options_card = None
    options_fold = None  # Knopf zum Einklappen der Karte (vom Hauptfenster)
    _options_pack = None
    streak = best_streak = 0
    next_waiting = False  # nächstes Zeichen bzw. nächste Sequenz wartet auf eine Ansage
    daily_skipping = False  # Block wird übersprungen: keine Ansage vom Stoppen
    daily_relaxed = False  # Block der entspannten Tagesübung: ohne Zeitlimit, nicht für die Lernkartei
    daily_audio_error = None  # Text, wenn die Tonausgabe den Block beendet hat (AudioError)

    end_hint_label: Optional[ttk.Label] = None
    end_hint_base: Callable[[], str]

    def set_intro(self, label, base) -> None:
        """Erklärung einer Übung von „Einzeln“: `label` zeigt `base()` samt END_HINT."""
        self.end_hint_label, self.end_hint_base = label, base
        self.show_intro()

    def show_intro(self) -> None:
        if self.end_hint_label is None:
            return
        text = self.end_hint_base()
        if not self.daily_minutes:
            text += " " + tr(END_HINT)
        self.end_hint_label.config(text=text)

    def daily_audio_failed(self, exc) -> None:
        """Merkt, dass die Tonausgabe versagt hat; die Tagesübung erfährt es beim Stoppen
        und beendet sich dann mit eigener Meldung statt mit einer Bilanz."""
        self.daily_audio_error = str(exc)

    def daily_configure(self, minutes: float, **values) -> None:
        """Merkt die Werte der `daily_keys`, setzt die festen Werte `values`, die
        Blockdauer `minutes` und blendet die Einstellungskarte aus."""
        current = self.settings()
        self._daily_saved = {key: current[key] for key in self.daily_keys if key in current}
        self.restore_settings(values)
        self.daily_minutes = minutes
        self.show_intro()
        self.set_options_visible(False)

    def daily_end_button(self) -> None:
        """Der Startknopf beendet die Tagesübung: wie der Knopf in der Leiste
        beschriftet und nicht blau (blau ist der Start)."""
        self.start_button.config(text=tr("Tagesübung beenden (zweimal Esc)"), style="TButton")

    def daily_release(self) -> None:
        """Stellt die gemerkten Werte zurück und zeigt die Einstellungskarte wieder."""
        if hasattr(self, "start_button"):
            self.start_button.config(style="Accent.TButton")
        if self._daily_saved is not None:
            self.restore_settings(self._daily_saved)
            self._daily_saved = None
        self.daily_minutes = None
        self.daily_relaxed = False
        self.daily_skipping = False
        self.daily_audio_error = None
        self.show_intro()
        self.set_options_visible(True)

    def daily_result(self):
        """Ergebnis des zuletzt beendeten Durchgangs (siehe _remember_result), oder
        None."""
        return self.last_result

    def _daily_deadline(self):
        """Ende des Tagesübungs-Blocks als time.time(), sonst None."""
        return time.time() + self.daily_minutes * 60 if self.daily_minutes else None

    def _daily_config(self) -> dict:
        """Kennzeichen für die config-Zeile des gespeicherten Durchgangs."""
        if not self.daily_minutes:
            return {}
        return {"daily": True, "relaxed": True} if self.daily_relaxed else {"daily": True}

    def show_options_for_run(self, running: bool) -> None:
        """Während eines Durchgangs ist die Einstellungskarte weg, damit
        Antwortfeld, Status und Stop auch bei großer Schrift oder kleinem
        Bildschirm ohne Rollen zu sehen sind; danach ist sie wieder da (in
        der Tagesübung erst mit daily_release)."""
        card = self.options_card
        if running and card is not None:
            # Fokus in der Karte (etwa F5 im Feld „Dauer“): Tasten gingen
            # sonst an ein unsichtbares Feld.
            try:
                focus = card.focus_get()
            except (KeyError, tk.TclError):  # Fokus in einer Klappliste
                focus = None
            if focus is not None and str(focus).startswith(str(card)):
                self.start_button.focus_set()
        self.set_options_visible(not running and not self.daily_minutes)

    def option_problem(self, message: str) -> None:
        """Meldung zu einer Einstellung: dafür die Optionen aufklappen."""
        if self.options_fold is not None:
            self.options_fold.open()
        announcer.problem(self.status_var, message)

    def set_options_visible(self, visible: bool) -> None:
        """Einstellungskarte aus- und an derselben Stelle wieder einblenden."""
        card = self.options_card
        if card is None:
            return
        fold = self.options_fold
        if fold is not None:
            fold.set_auto(not visible)
            fold.button.state(["disabled"] if self.daily_minutes and not visible else ["!disabled"])
            return
        if not visible and card.winfo_manager() == "pack":
            siblings = card.master.pack_slaves()
            index = siblings.index(card)
            following = siblings[index + 1] if index + 1 < len(siblings) else None
            self._options_pack = (card.pack_info(), following)
            card.pack_forget()
        elif visible and self._options_pack is not None:
            info, following = self._options_pack
            info.pop("in", None)
            if following is not None and following.winfo_exists() and following.winfo_manager() == "pack":
                info["before"] = following
            card.pack(**info)
            self._options_pack = None

    def _remember_result(self, session, summary: dict, **extra) -> None:
        """Ergebnis eines Durchgangs für daily_result(); `session` ist die
        gerade abgeschlossene SessionStats (nach finalize())."""
        # Die Fehlerzahl hier zählt ohne die erneuten Abfragen nach einem Fehler (kept_char),
        # kann also etwas unter „gesamt − richtig“ liegen.
        errors = stats.error_review(getattr(session, "kept_char", {}))
        self.last_result = {
            "correct": summary.get("correct", 0),
            "total": summary.get("total", 0),
            "minutes": round(getattr(session, "duration_s", 0.0) / 60, 2),
            "wpm": session.wpm,
            "review_events": list(getattr(session, "review_events", [])),
            "best_streak": self.best_streak,
            # Je Zeichen [Versuche, flüssig richtig] für die Zwischenkarte.
            "chars": {ch: [e["good"] + e["wrong"] - e.get("untimed", 0), review.fluent_count(e)]
                      for ch, e in getattr(session, "kept_char", {}).items()},
            "errors": errors,
            **extra,
        }
        # In der Tagesübung sagt die Zwischenkarte das Ergebnis an.
        if not self.daily_minutes and summary.get("total"):
            announcer.say(" ".join(part for part in (
                tr("Durchgang beendet. {correct} von {total} Zeichen richtig.").format(
                    correct=summary["correct"], total=summary["total"]),
                stats.error_review_line(errors)) if part))

    def _stopped_text(self) -> str:
        """Statuszeile nach dem Stop: das Ergebnis des Durchgangs, wie es auch
        angesagt wird (_remember_result); ohne gewertete Zeichen „Gestoppt.“."""
        result = self.last_result or {}
        correct, total = result.get("correct", 0), result.get("total", 0)
        if not total:
            return tr("Gestoppt.")
        text = tr("Durchgang beendet: {correct} von {total} Zeichen richtig ({share} %).").format(
            correct=correct, total=total, share=number(round(correct / total * 100)))
        errors = result.get("errors")
        why = stats.error_review_line(errors) if isinstance(errors, dict) and errors else ""
        return f"{text} {why}" if why else text

    def _count_streak(self, clean: Optional[bool] = None) -> None:
        """Serie fortsetzen (`clean`: beim ersten Hören richtig, ohne
        Wiederholen) oder abbrechen; None beginnt einen neuen Durchgang."""
        if clean is None:
            self.streak = self.best_streak = 0
        elif clean:
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
        else:
            self.streak = 0
