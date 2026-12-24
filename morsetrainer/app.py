"""Morsetrainer von DL4YM.

Trainingsmodi über Tabs (Einzelzeichen, Gruppen, Wörter, Rufzeichen,
Kontinuierlich, QSO-Hörtraining, aktiver Contest-Betrieb, Netzwerk für
Gruppen) plus Statistik, mit
gemeinsamen Einstellungen für Zeichensatz (frei oder als Koch-Lektion),
Geschwindigkeit und Tonhöhe."""
import os
import re
import sys
import threading
import time
import traceback
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional, Union
import tkinter as tk
from tkinter import ttk

from morsetrainer import DATA_DIR, i18n
from morsetrainer.core import (audio, awards, backup, band, daily, db, errorlog, instances, koch, migration, practice, qso_text, review,
                                screenreader, sfx, speech, stats, sync, storage, tempo, week, weighting)
from morsetrainer.core.morse import build_text, display_text, key_hint, sounds_similar
from morsetrainer.daily_runner import FIRST_START_NOTE, DailyRunner, spoken_note
from morsetrainer.i18n import N_, ctrl_key, tr
from morsetrainer.modes.callsign_mode import CallsignModeFrame
from morsetrainer.modes.continuous_mode import ContinuousModeFrame
from morsetrainer.modes.group_mode import GroupModeFrame
from morsetrainer.modes.listen_mode import ListenModeFrame
from morsetrainer.modes.network_mode import NetworkModeFrame
from morsetrainer.modes.qso_mode import QsoModeFrame
from morsetrainer.modes.run_mode import RunModeFrame
from morsetrainer.modes.single_mode import RETRY_EXCLUDE_MIN, SingleModeFrame
from morsetrainer.modes.word_mode import WordModeFrame
from morsetrainer.net import certs, update
from morsetrainer.widgets.awards_panel import AwardsPanel, DiplomaWindow
from morsetrainer.widgets.band_settings import BandSettings
from morsetrainer.widgets.banner import Banner, paint_gradient
from morsetrainer.widgets.daily_panel import DailyBar, WeekStrip, week_goal_text, week_legend, week_spoken
from morsetrainer.widgets.folder_sync import FolderSync
from morsetrainer.widgets.fsrs_panel import TAB_NAME as FSRS_TAB_NAME, FsrsPanel
from morsetrainer.widgets.help_window import HelpWindow
from morsetrainer.widgets.insights_panel import InsightsPanel
from morsetrainer.widgets.lifeline_widget import LifelinePanel
from morsetrainer.widgets.progress_widget import ProgressPanel
from morsetrainer.widgets.stats_widget import StatsPanel, comparison_text
from morsetrainer.widgets.updater import DECLINED, HINT, STARTED, Updater
from morsetrainer.widgets import announcer, dialog, theme
from morsetrainer.widgets.ui_widgets import (
    Fold,
    RangedIntVar, ScrollableFrame, focus_keeper, handled, one_tab_stop, settle_on_leave, wrap_pair)
from morsetrainer.widgets import tkcompat
from morsetrainer.widgets.tkcompat import is_enabled, set_enabled

__author__ = "DL4YM"
__version__ = "2.99"

# Wer neu anfängt, beginnt mit Koch-Lektion 1.
DEFAULT_CHARSET = koch.lesson_charset(1)
DEFAULT_GEOMETRY = "720x900"
# Mindestbreite des Hauptfensters (Kopfleiste und Reiter haben Platz, auch
# englisch); eine kleinere gespeicherte Breite wird angehoben.
MIN_WIDTH = 720
MIN_HEIGHT = 400  # eine gemerkte Höhe darunter (minimiertes Fenster, Fehler) wird angehoben
WINDOW_STATE_FILE = DATA_DIR / "window_state.json"
# Einstellungsfenster: Abstand zum Bildschirmrand (Rahmen, Rollbalken) und
# höchster Anteil an der Bildschirmhöhe (wie das Bandfenster).
SCREEN_MARGIN_X = 60
SETTINGS_MAX_SCREEN_SHARE = 0.85
# Ab dieser Schriftgröße (Prozent) zeigt die Leiste der Tagesübung nur das
# Wochenziel, ohne Wochenstreifen und Legende: Platz für die Übung.
COMPACT_ZOOM = 200
# Höchstens so viel der Bildschirmhöhe darf die aufgeklappte Kopfleiste beim Start einnehmen.
HEADER_MAX_SCREEN_SHARE = 0.35
# Offene Kopfleiste im Kompaktmodus: So viel der Bildschirmhöhe sollen die Reiter mindestens behalten.
TABS_MIN_SCREEN_SHARE = 0.4
# Platz, den Fensterrahmen, Leisten und Taskleiste vom Bildschirm nehmen: Was
# ausgeklappt höher ist als Bildschirm minus dies, wird zusammengeklappt.
SCREEN_MARGIN = 80
# So viele Zeichen des Zeichensatzes nennt die zugeklappte Kopfleiste.
HEADER_CHARSET_CHARS = 12
# Platzhalter-Rufzeichen, das in alten Einstellungsdateien im Contest-Reiter
# stehen kann. Beim Übernehmen in die zentralen Einstellungen gilt es nicht
# als eigenes Rufzeichen und wird verworfen (siehe _follow_station).
OLD_CONTEST_PLACEHOLDER_CALL = "DL4YM"
FUNCTION_KEYS = {f"F{i}" for i in range(1, 13)}
# Startet die Tagesübung; von keinem Reiter belegt.
DAILY_KEY = "F12"
# Esc bzw. F5 beenden die Tagesübung erst, wenn sie innerhalb dieser Zeit
# zweimal gedrückt werden.
DAILY_END_CONFIRM_S = 3.0
# Hat während eines Durchgangs so lange kein Fenster des Programms den Fokus, hält
# die Übung an: Die Tasten kämen sonst in einem fremden Programm an. Zwischen zwei
# Feldern oder Fenstern des Programms wechselt der Fokus in Millisekunden.
FOCUS_LOST_MS = 800
# Vor dem Anhalten holt das Programm den Fokus zurück: so oft, mit so viel Wartezeit
# dazwischen. Klappt es nicht (etwa weil der Fenstermanager es verbietet), hält die Übung an.
FOCUS_REGAIN_TRIES = 2
FOCUS_REGAIN_MS = 400
# Bedienelemente, die Leertaste, Enter und Pfeile selbst auswerten, wenn sie
# den Tastaturfokus haben.
FOCUS_OWNS_KEYS = (ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.Notebook, ttk.Treeview, ttk.Scale,
                   ttk.Combobox)
# Sprachansage an/aus und „wo bin ich?“ (widgets/announcer.py).
ANNOUNCE_KEY = "F9"
# Sprechtempo und Lautstärke der Ansage in Prozent (Einstellungen).
VOICE_RATE_STEPS = (70, 85, 100, 115, 130, 150, 175, 200)
VOICE_VOLUME_STEPS = (25, 50, 75, 100)
# Hinweis auf zu langsames Zeichentempo: nach dem Echo der Ziffer ansagen.
SLOW_HINT_SPOKEN_MS = 600
# Begrüßung beim ersten Start erst, wenn das Fenster steht (die Stimme zu
# laden hält das Zeichnen sonst auf).
FIRST_START_GREETING_MS = 800
# Mit Screenreader noch etwas später: Er liest beim Erscheinen selbst den
# Fenstertitel vor, die Begrüßung redete sonst hinein.
SCREEN_READER_GREETING_MS = 2500
STATUS_KEY = "F11"
# Hilfe beim aktuellen Reiter; im Contest sendet F1 CQ wie in
# Contest-Programmen, dort bleibt der Knopf.
HELP_KEY = "F1"
# Zeichen je Zeile in der Übersicht der Lernkartei-Fächer (Reiter Statistik).
BOX_CHARS_PER_LINE = 20
# So viele Verwechslungspaare (die häufigsten) übt "Diese Verwechslungen üben".
CONFUSION_PAIRS = 4
# Ab diesem Fach (Index, 2 = Fach 3) gilt ein Zeichen in der Statistik als „sitzt sicher“.
SAFE_FROM_BOX = 2
# Übungszeit in der Fußzeile während eines Durchgangs so oft auffrischen.
PRACTICE_TICK_MS = 15000
# Programmicon (aus packaging/morsetrainer.svg, wie im AppImage); in
# AppImage und exe per --add-data mit eingepackt.
ICON_DIR = Path(__file__).resolve().parent / "assets"
# Höchstens 128: ein 256er-Icon kommt unter X leer an (Tk 8.6).
ICON_SIZES = (128, 64, 32)
# Updateprüfung beim Start: so lange nach dem Öffnen, Abfrage alle
# UPDATE_POLL_MS (die Anfrage selbst gibt ohne Internet nach 5 s auf).
UPDATE_CHECK_DELAY_MS = 1500
# Hinweis beim Start, wenn die Datenbank nicht wie gewohnt geöffnet wurde.
DATABASE_PROBLEM_TITLES = {
    "too_new": N_("Daten von neuerer Version"),
    "migration": N_("Daten nicht aktualisiert"),
    "aside": N_("Daten beiseitegelegt"),
    "unavailable": N_("Daten nicht verfügbar"),
}
DATABASE_PROBLEMS = {
    "too_new": N_("Die Daten stammen von einer neueren Version. Neue Ergebnisse werden nicht gespeichert, "
                  "Statistik, Diplome und Tagesübung bleiben leer. Bitte den Morsetrainer aktualisieren: "
                  "Hilfe, F1."),
    "migration": N_("Die Daten ließen sich nicht auf diese Version aktualisieren. Neue Ergebnisse werden nicht "
                    "gespeichert, die Daten bleiben unverändert. Bitte den Morsetrainer aktualisieren: Hilfe, F1."),
    "aside": N_("Die Datei mit deinen Daten war beschädigt und wurde beiseitegelegt. Statistik, Diplome und "
                "Tagesübung beginnen leer. Ältere Sicherungen bleiben im Ordner auto-sicherung erhalten. Wie du "
                "sie zurückholst, steht in der Anleitung unter Hilfe, F1."),
    "unavailable": N_("Die Datei mit deinen Daten lässt sich nicht öffnen (gesperrt, schreibgeschützt oder "
                      "vom Virenscanner blockiert). Neue Ergebnisse werden nicht gespeichert, Statistik, Diplome "
                      "und Tagesübung bleiben leer; die Daten selbst bleiben unverändert. Bitte schließe andere "
                      "Morsetrainer-Fenster oder prüfe den Datenordner und starte neu."),
}
WHATS_NEW_DELAY_MS = 800  # Hinweis nach einem Update, wenn das Fenster steht
SYNC_NOTICE_DELAY_MS = 400  # Frage zum Abgleich, vor Update-Angebot und Neuerungen
# So oft wird nachgesehen, ob ein Hintergrund-Thread einen Fehler protokolliert hat.
ERROR_POLL_MS = 1000
UPDATE_POLL_MS = 500
UPDATE_ASK_AGAIN_DAYS = 7  # nach „Später“ fragt der Start erst so viele Tage danach wieder
# Programmende: so lange auf eine laufende Ansage oder den MP3-Export warten
# (ein Stück Piper-Synthese lässt sich nicht unterbrechen).
SPEECH_SHUTDOWN_S = 3.0
# Übungen, die einzeln abfragen (hören, antworten, das nächste), teilen sich
# den Reiter „Einzeln“; oben wählt man, welche. Die Titel bleiben Schlüssel
# der gespeicherten Einstellungen.
ONE_BY_ONE = (N_("Einzelzeichen"), N_("Gruppen"), N_("Wörter"), N_("Rufzeichen"))
ONE_BY_ONE_LABELS = {"Einzelzeichen": N_("Zeichen")}  # sonst wie der Titel
ONE_BY_ONE_HINTS = {
    "Einzelzeichen": N_("Eins nach dem anderen: hören, antworten, das nächste. Ohne Pause fortlaufend "
                        "mitschreiben: Reiter „Am Stück“."),
    "Gruppen": N_("Mehrere Zeichen hintereinander hören und als Gruppe beantworten, wie unter „Eingabe“ "
                  "gewählt. Ohne Pause fortlaufend mitschreiben: Reiter „Am Stück“."),
}
# Gruppen mit „Kopfhören“: nichts wird geschrieben, also auch kein Verweis aufs Mitschreiben.
GROUPS_HEAD_HINT = N_("Mehrere Zeichen hintereinander hören und im Kopf behalten.")
# Angezeigter Reitername, wo er vom Schlüssel abweicht.
TAB_NAMES = {"Kontinuierlich": N_("Am Stück")}
# Einmaliger Hinweis nach einem Update auf (mindestens) diese Version, für
# Änderungen, bei denen man sonst etwas Gewohntes nicht wiederfindet oder
# Gewohntes sich ohne Erklärung anders anfühlt.
WHATS_NEW = {
    "3.0": N_("„Tempo wächst mit“ rechnet neu: richtig +1 WPM, falsch −3, mit Wiederholen oder zu spät −1. "
              "Die Zeichen werden nie langsamer als eingestellt, und in der Statistik zählt der Median statt "
              "der schnellsten Sequenz. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.97": N_("Die Übungsreiter sind neu geordnet: Start, Eingabe und Ergebnis stehen oben, die Optionen klappen "
               "beim Start ein, und jede Übung sagt, wofür sie zählt. Neu in „Am Stück“: nur zuhören, eigener Text "
               "und längere Wortpausen. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.83": N_("Im Reiter Statistik stehen die Erklärungen zu den Auswertungen jetzt zugeklappt hinter „Was die "
               "Zahlen bedeuten“. Im Wochenstreifen der Tagesübung zeigt „○“ den heutigen Tag, solange du noch nicht "
               "geübt hast („–“ ist ein verpasster Tag). Nach mindestens 14 Tagen Pause beginnt die Tagesübung etwas "
               "langsamer. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.68": N_("In den Übungsreitern steht der Verlauf jetzt über der Statistik, und beim Öffnen des Antwortfelds "
               "rollt die Ansicht so, dass Antwortfeld, Rückmeldung und Verlauf zusammen zu sehen sind. Im Reiter "
               "Statistik steht „Nach oben“ jetzt oben in jedem Abschnitt. Alles Weitere steht unter Hilfe, "
               "Änderungen."),
    "2.67": N_("Im Reiter Statistik gibt es den neuen Abschnitt „Auswertungen“ (Knopf in der Sprungzeile, "
               "vorlesbar mit F11): Rückstand beim Mitschreiben, Fehlerarten, Ermüdung, Verwechslungspaare und "
               "Fehlerquote je Zeichen. Die Vergleichszeile nennt die Trefferquote jetzt auch je Modus, die "
               "Tageszeit-Zeile aus 2.66 ist wieder weg. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.40": N_("Zeichen, Gruppen, Wörter und Rufzeichen stehen jetzt gemeinsam im Reiter „Einzeln“; den "
               "Inhalt wählst du dort oben unter „Inhalt“ (oder Alt+1 noch einmal drücken). „Kontinuierlich“ "
               "heißt jetzt „Am Stück“. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.45": N_("Das Tagesziel stellst du jetzt unter „Einstellungen …“ ein (Karte „Üben“). Die Tagesübung "
               "beendet Esc oder F5 erst beim zweiten Druck; dafür gibt es den Knopf „Tagesübung beenden“. "
               "Alles Weitere steht unter Hilfe, Änderungen."),
    "2.49": N_("Die Bandbedingungen klingen jetzt echter: Das Fading hat ab und zu tiefe Löcher, und zwischen "
               "den Zeichen wird das Rauschen lauter wie bei einem echten Empfänger. „leicht“ und „mittel“ sind "
               "dadurch etwas schwerer. Sind deine Werte mit Band schlechter als vorher, liegt das am Band, nicht "
               "an dir; für die Zeichenstatistik zählen Durchgänge mit Band weiterhin nicht. Alles Weitere steht "
               "unter Hilfe, Änderungen."),
    "2.50": N_("Die bisherige Auswahl „Wörter“ heißt jetzt „Abkürzungen“; neu daneben steht „Klartext“ mit "
               "ausgeschriebenen englischen QSO-Wörtern (Wörter, Am Stück, Sprechen, Netzwerk). Nach Koch "
               "wechselt der Ausklang der Tagesübung zwischen Rufzeichen, einem QSO zum Kopfhören, einem "
               "Contest-Run und Bandbedingungen. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.51": N_("Die englische Ansage spricht jetzt mit einer neuen Stimme (LJ Speech). In der Hilfe steht ein "
               "neuer Reiter „Lizenzen“. Beim Band-Ausklang der Tagesübung zählt je Tag nur der erste ganze "
               "Durchgang. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.52": N_("Die Ansage ist verlässlicher: F11 wartet auf den Morseton, buchstabiert Satzzeichen in der "
               "Rückmeldung und hilft in aufgeklappten Listen. Die Hilfe ist mit Tab wieder erreichbar, Fenster "
               "nennen beim Öffnen den Fokus, und markierter Text ist besser lesbar. Alles Weitere steht unter "
               "Hilfe, Änderungen."),
    "2.53": N_("Die Rufzeichenliste lässt sich jetzt per Knopf laden (Reiter Einzeln, Rufzeichen). F11 kostet im "
               "Zeitlimit keine Antwortzeit mehr und buchstabiert im Contest das Call-Feld. Bei 200 % Schrift "
               "ist die Kopfleiste zugeklappt, damit die Übung ins Fenster passt. Neu im Reiter Statistik: die "
               "letzten 7 Tage im Vergleich zu den 30 davor, damit du siehst, ob du besser wirst. Alles Weitere "
               "steht unter Hilfe, Änderungen."),
    "2.54": N_("Die erzeugten Stationen in QSO und Contest kommen jetzt von dort, wo du sitzt: Trag in den "
               "Einstellungen unter „Station“ deinen Locator ein (zum Beispiel JO41), sonst zählt das Land deines "
               "Rufzeichens. Die Länderliste ist von 19 auf 78 Länder gewachsen. Alles Weitere steht unter Hilfe, "
               "Änderungen."),
    "2.55": N_("Neu in den weiteren Optionen: der Haken „Wiedereinsteiger“ für alle, die CW früher konnten (die "
               "Tagesübung steigt schneller auf). Im Reiter Am Stück gibt es den Inhalt „Zahlen“, und neu ist "
               "das Diplom „High-Speed“. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.56": N_("Die Statistik nennt jetzt bei jedem Vergleich, aus wie vielen Zeichen er stammt, und F11 liest sie "
               "kürzer vor. Auf niedrigen Bildschirmen klappt die Kopfleiste von selbst zu, und das Fenster ist nie "
               "größer als der Bildschirm. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.60": N_("Unter einer gekürzten Tabelle steht bei großer Schrift, welche Zeilen zu sehen sind, und die Ansage "
               "nennt beim Tab in eine Tabelle die Zeilenzahl. Fehlermeldungen lesen den ganzen Pfad vor. Alles "
               "Weitere steht unter Hilfe, Änderungen."),
    "2.59": N_("Die Vergleichszeile im Reiter Statistik nennt neue Zeichen. Tabellen sind bei großer Schrift "
               "niedriger, und die Ansage nennt beim Tab in eine Tabelle Name und erste Zeile zusammen. Die "
               "Rufzeichen-Auswahl bleibt im Durchgang fest. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.58": N_("Der Morsetrainer sichert deine Daten jetzt von selbst, höchstens einmal pro Woche beim Beenden "
               "(Einstellungen, Daten). Meldungen beim Start sind klarer, und das Rauschen in der Antwortpause "
               "bleibt gleich laut. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.64": N_("Die Sprungzeile im Reiter Statistik setzt jetzt den Fokus in den Abschnitt und sagt ihn an, auch mit "
               "Tastatur und Screenreader. Im Reiter Üben zeigt und spielt Lektion 1 beide neuen Zeichen, K und M. "
               "Alles Weitere steht unter Hilfe, Änderungen."),
    "2.63": N_("Der Reiter Statistik hat oben eine Zeile „Springe zu“, jeder Abschnitt unten einen Knopf „Nach oben“. "
               "Der Beenden-Knopf der Tagesübung heißt im Reiter wie in der Leiste, und nach einer längeren Pause "
               "sagt die Zwischenkarte, wie viele früher sichere Zeichen gleich wieder saßen. Alles Weitere steht "
               "unter Hilfe, Änderungen."),
    "2.62": N_("Neu unter „Einstellungen …“: der Haken „Entspannte Tagesübung“ (Aufwärmen ohne Zeitlimit). Das "
               "Wochenziel sind jetzt 8 Sterne, die Zeichentabelle der Statistik ist nach Fehlerquote sortiert, "
               "und die Lernkartei entscheidet erst ab 8 Versuchen. Strg+Q beendet das Programm, in der "
               "Tagesübung erst beim zweiten Druck. Alles Weitere steht unter Hilfe, Änderungen."),
    "2.57": N_("Die Datenbank ist sicherer: Ein Hinweis meldet Daten von einer neueren Version, vor einem "
               "Format-Wechsel bleibt eine Kopie liegen, und ein beschädigtes Journal geht nicht mehr verloren. "
               "Alles Weitere steht unter Hilfe, Änderungen."),
}


# Restzeit „3:12“: für die Ansage als „3 Min. 12 s“ (announcer.speakable
# macht daraus Minuten und Sekunden).
_CLOCK = re.compile(r"\b(\d+):(\d{2})\b")


_PROGRESS = re.compile(r"^(\d+)/(\d+)$")


def _spoken_progress(match: re.Match[str]) -> str:
    return tr("{done} von {total}").format(done=match.group(1), total=match.group(2))


def _spoken_clock(match: re.Match[str]) -> str:
    minutes, seconds = int(match.group(1)), int(match.group(2))
    parts = ([f"{minutes} Min."] if minutes else []) + ([f"{seconds} s"] if seconds or not minutes else [])
    return " ".join(parts)


# Zustandsbits einer Taste (Tk): Strg; Alt bzw. Cmd (Mod1) unter X11 und auf dem
# Mac; unter Windows ist Mod1 die Num-Taste, Alt ist dort 0x20000.
STATE_CONTROL, STATE_MOD1, STATE_WIN_ALT = 0x4, 0x8, 0x20000


def _is_shortcut(event) -> bool:
    """Taste mit Strg, Alt oder Cmd: ein Kürzel und nie eine Antwort. Unter
    Windows meldet AltGr Strg und Alt zugleich; damit getippte Zeichen (etwa
    „@“) bleiben Antworten."""
    state = event.state if isinstance(event.state, int) else 0
    if sys.platform == "win32":
        return bool(state & STATE_CONTROL) != bool(state & STATE_WIN_ALT)  # beides zugleich ist AltGr
    return bool(state & (STATE_CONTROL | STATE_MOD1))


def _focusable(widget):
    """Die Bedienelemente in `widget` (Knöpfe, Tabellen, Felder), von oben nach unten."""
    for child in widget.winfo_children():
        if child.winfo_class() in ("TButton", "TCheckbutton", "TRadiobutton", "Treeview", "TEntry", "TCombobox"):
            yield child
        yield from _focusable(child)


class MorseTrainerApp:
    """Das Hauptfenster: Kopfleiste mit den gemeinsamen Einstellungen
    (Zeichensatz, Tempo, Tonhöhe, Lektion), Tagesübung, die Übungs-Reiter und
    der Reiter Statistik, Fußzeile, Einstellungsfenster und Tastenkürzel.
    Speichert beim Schließen alles in window_state.json."""
    def __init__(self, root):
        self.root = root
        # Eingabemethode (ibus u. a., XIM) aus: Unter X11 kostet sie jedes
        # Fenster eine Rundreise zum IM-Server, das Hauptfenster bräuchte
        # dann mehrere Sekunden, und antwortet der Server nicht, hängt Tk.
        # Umlaute der Tastatur gehen weiter, nur Tottasten/Compose nicht.
        if root.tk.call("tk", "windowingsystem") == "x11":
            root.tk.call("tk", "useinputmethods", "0")
        self.running_mode = False
        self.focus_seen = False      # das Hauptfenster hatte schon einmal den Fokus
        self.focus_check_id = None   # geplante Prüfung, ob ein fremdes Programm ihn hat
        # „Fällige gezielt üben“: (Zeichensatz davor, erweiterter Zeichensatz);
        # nach dem Durchgang kommt der alte zurück, siehe _handle_mode_stop.
        self.drill_restore = None
        self.keep_seen_version = False  # Neustart mit --join: „Neu in Version …“ kam nicht, also nicht als gesehen speichern
        self.closing = False  # on_close läuft schon (ein Dialog darin darf es nicht erneut auslösen)
        self.keep_files_on_close = False  # Sicherung eingelesen: beim Beenden nichts darüberschreiben
        self.restart_args = None  # nach einem Update: neu starten mit diesen Argumenten
        self.restart_command = None  # „Jetzt neu starten“ (Sprache, Kontrast): dieser Befehl
        self.groups_offered = set()  # Lektionen, für die der Gruppen-Hinweis schon kam
        self.error_shown = False  # Hinweis auf fehler.log kommt einmal je Sitzung
        self.settings_restore_focus: Optional[Callable[[], None]] = None  # gibt den Fokus nach dem Einstellungsfenster zurück
        self.silent_tab: Optional[str] = None  # Reiter, dessen nächster Wechsel nicht angesagt wird (show_mode)
        self.fsrs_panel: Optional[FsrsPanel] = None  # erst beim Einschalten des Reiters gebaut
        self.back_buttons: set[str] = set()  # „▲ Nach oben“ in der Statistik: beim Sprung nicht gemeint
        root.title("Morsetrainer")  # kurz: Fensterliste und Screenreader brauchen einen Namen
        self._set_icon()
        self.saved_state = self._load_state()
        self.first_start = not self.saved_state  # noch nie geschlossen: kein gespeicherter Zustand
        self.updater = Updater(root, __version__, self.restart_for_update)
        HelpWindow.version = __version__
        declined = self.saved_state.get("update_declined")
        self.update_declined = declined if isinstance(declined, str) else None  # „Später“ zu dieser Version
        declined_on = self.saved_state.get("update_declined_on")
        try:
            if not isinstance(declined_on, str):
                raise TypeError("kein Datum gespeichert")
            self.update_declined_on = date.fromisoformat(declined_on)
        except (TypeError, ValueError):
            self.update_declined_on = date.today() if self.update_declined else None
        self.update_available = None  # (Version, Neuerungen) des neueren Releases
        self.start_notice_open = False  # Start-Hinweis zur Datenbank steht auf dem Schirm
        self.update_checked = False  # Updateprüfung beim Start abgeschlossen
        root.geometry(self._initial_geometry())
        root.resizable(True, True)

        # Farbschema vor dem Aufbau (wirkt daher erst nach einem Neustart).
        shared = self.saved_state.get("shared")
        self.contrast_at_start = isinstance(shared, dict) and shared.get("contrast") is True
        self.dark_at_start = isinstance(shared, dict) and shared.get("dark") is True
        # Hoher Kontrast geht vor: wer ihn braucht, bekommt ihn auch, wenn das dunkle Design gewählt ist.
        theme.set_palette("contrast" if self.contrast_at_start else "dark" if self.dark_at_start else "light")
        theme.apply(root)
        self.announcer = announcer.install(root)
        # Zierband ganz oben; bei hohem Kontrast und im Kompaktmodus nie sichtbar (_place_banner).
        self.banner_var = tk.BooleanVar(value=True)
        self.banner_hint_var = tk.StringVar(value="")
        self.banner = Banner(self.root)
        self.banner_var.trace_add("write", lambda *_: self._place_banner())
        announcer.set_main_place(lambda: tr("Reiter {name}.").format(name=self._tab_name()))
        self._build_settings()
        self._restore_shared_settings()
        self._update_more()
        self._build_footer()
        # Vor dem Notizbuch gepackt: steht über den Reitern.
        self.daily_bar = DailyBar(self.root, on_start=lambda: self.daily.start(ready_card=True),
                                  on_continue=lambda: self.daily.continue_now(),
                                  on_end=lambda: self.daily.abort(),
                                  on_skip=lambda: self.daily.skip_qso())
        self.daily_end_pressed = 0.0  # Zeitpunkt des ersten Esc/F5 (siehe _confirm_daily_end)
        self.daily_bar.pack()
        self.compact_note = ""  # Ansage nach dem Wechsel in den Kompaktmodus (zoom)
        self.compact = theme.scale() >= COMPACT_ZOOM  # vorläufig; genau erst mit dem Reiter (unten)
        self.daily_bar.set_compact(self.compact)
        self._place_header(open_=not self.compact)
        self._build_notebook()
        self._follow_station()
        self._build_all_time_tab()
        # Bei großer Schrift oder wenig Bildschirmhöhe zugeklappt, außer die
        # Leiste war beim Beenden aufgeklappt und der Bildschirm hat Platz dafür.
        self._update_compact(header_open=self.saved_state.get("header_open") is True)
        try:
            stats.recover_unfinished()  # Durchgänge, die ein Absturz ohne Zusammenfassung ließ, nachtragen
        except Exception:
            errorlog.record(*sys.exc_info(), version=__version__)
        # Diplome und Lebenslinie füllt _check_awards_at_start, wenn das
        # Fenster schon steht: Die Auswertung braucht nach Jahren Übung Zeit.
        self._refresh_all_time(with_awards=False)
        # Tab-Reihenfolge folgt der Stapelreihenfolge: die Fußzeile (Hilfe)
        # zuletzt, nach Tagesübung und Reitern.
        tk.Misc.lift(self.footer)  # Canvas.lift wäre „tag_raise“
        self.daily = DailyRunner(self, self.daily_bar)
        self.pending_seals = []  # neue Siegel, die noch kein Diplom-Fenster gezeigt hat
        self.diploma_window = None
        self.root.after(500, self._check_awards_at_start)
        if db.problem() or self._auto_backup_failure() or stats.clock_ahead():
            # Der Hinweis zuerst und allein: Begrüßung und Update-Angebot kämen sonst mitten hinein.
            self.root.after(300, self._warn_if_database_too_new)
        elif self.first_start:
            self.root.after(FIRST_START_GREETING_MS, self._greet_first_start)
        # Ausgabegerät wach halten, damit kein Zeichenanfang verloren geht.
        audio.keep_awake()

        root.bind("<Key>", self._dispatch_key)
        root.bind("<FocusIn>", self._focus_gained, add="+")
        root.bind("<FocusOut>", self._focus_maybe_lost, add="+")
        # Schriftgröße in jedem Fenster, auch in Eingabefeldern.
        for keys, direction in ((("plus", "equal", "KP_Add"), 1), (("minus", "KP_Subtract"), -1),
                                (("0", "KP_0", "KP_Insert"), 0)):
            for key in keys:
                for modifier in ("Control", "Command") if sys.platform == "darwin" else ("Control",):
                    root.bind_all(f"<{modifier}-{key}>", lambda e, d=direction: handled(self.zoom, d))
        # Die Reiter sind erst nach dem Einlesen der Schriftgröße entstanden:
        # ihre Umbruchbreiten jetzt an die Schriftgröße anpassen.
        theme.scale_wraps(root)
        # Alt+1 … Alt+7: die Reiter, Alt+0 zusätzlich der letzte (Statistik,
        # wie vor dem Zusammenlegen der Reiter); auf dem Mac Cmd, Option+Ziffer
        # schreibt dort Sonderzeichen. Strg+B: Bandbedingungen.
        tab_modifier = "Command" if sys.platform == "darwin" else "Alt"
        # Cmd+0 bleibt auf dem Mac der Schrift (normal groß), wie in
        # Mac-Programmen üblich.
        for number in range(1, 10) if sys.platform == "darwin" else range(10):
            root.bind_all(f"<{tab_modifier}-Key-{number}>",
                          lambda e, n=number: handled(self.select_tab, n - 1 if n else -1))
        # Groß und klein, damit es auch mit Feststelltaste geht; auf dem Mac auch Cmd+B.
        for modifier in ("Control", "Command") if sys.platform == "darwin" else ("Control",):
            for key in ("b", "B"):
                root.bind_all(f"<{modifier}-{key}>", lambda e: handled(self.band_settings.open_window))
        for modifier in ("Control", "Command") if sys.platform == "darwin" else ("Control",):
            for key in ("n", "N"):
                root.bind_all(f"<{modifier}-Shift-{key}>", lambda e: handled(self.daily.skip_qso))
            root.bind_all(f"<{modifier}-comma>", lambda e: handled(self.open_settings))
            # Versteckter Entwicklerreiter (nicht in der Anleitung): FSRS-Auswertung.
            for key in ("F", "f"):
                root.bind_all(f"<{modifier}-Shift-{key}>", lambda e: handled(self.toggle_fsrs_tab))
        # F9 und F11 auch in den anderen Fenstern (Einstellungen,
        # Bandbedingungen, Hilfe, Netzwerk …); im Hauptfenster gilt _dispatch_key.
        for key in (ANNOUNCE_KEY, STATUS_KEY):
            root.bind_all(f"<{key}>", self._window_key, add="+")
        root.protocol("WM_DELETE_WINDOW", lambda: self._request_close("Schließen"))
        if sys.platform == "darwin":
            self._bind_mac_keys()
        else:
            for letter in ("q", "Q"):  # groß und klein, damit es auch mit Feststelltaste geht
                root.bind_all(f"<Control-{letter}>", lambda e: handled(self._request_close, "Strg+Q"))

    def _bind_mac_keys(self):
        """Mac: Cmd+Q und „Einstellungen …“ im App-Menü laufen über Tk
        selbst (ohne ::tk::mac::Quit beendet Tk ohne on_close, also ohne zu
        speichern). F9, F11 und F12 sind dort Medientasten bzw. vom System
        belegt (Fn+F11 zeigt den Schreibtisch): zusätzlich Cmd+Umschalt+A
        (Ansage), W (wo bin ich), T (Tagesübung) und H (Hilfe)."""
        self.root.createcommand("::tk::mac::Quit", lambda: self._request_close("Cmd+Q"))
        self.root.createcommand("::tk::mac::ShowPreferences", self.open_settings)
        for letter, action in (("A", self.toggle_announce), ("W", self.read_status),
                               ("T", self._start_daily), ("H", self.open_help)):
            for key in (letter, letter.lower()):
                self.root.bind_all(f"<Command-Shift-{key}>", lambda e, a=action: a() or "break")

    def open_help(self):
        """Hilfe beim Abschnitt des aktuellen Reiters (Knopf, F1); während der
        Tagesübung bei ihrem Kapitel, denn sie hat keinen eigenen Reiter."""
        topic = tr("Tagesübung") if self.daily.active else self.notebook.tab("current", "text")
        HelpWindow.show(self.root, topic)

    def _set_icon(self):
        """Fenstericon, auch für das Hilfefenster (default=True). Fehlt die
        Datei, bleibt das Standardicon."""
        try:
            self.icons = [tk.PhotoImage(master=self.root, file=ICON_DIR / f"icon-{n}.png") for n in ICON_SIZES]
            self.root.iconphoto(True, *self.icons)
        except tk.TclError:
            self.icons = []

    @staticmethod
    def _load_state() -> dict:
        """window_state.json: Fenstergröße, gemeinsame Einstellungen und die
        Einstellungen der Reiter, die welche speichern (siehe _mode_settings)."""
        return storage.load_json(WINDOW_STATE_FILE, {})

    def _initial_geometry(self) -> str:
        saved = self.saved_state.get("geometry")
        geometry: str = saved if isinstance(saved, str) and self._geometry_fits_screen(saved) \
            else DEFAULT_GEOMETRY
        # Nie größer als der Bildschirm (Standard 720×900 auf kleinen Anzeigen,
        # gemerkte Größe von einem größeren Monitor).
        max_width = self.root.winfo_screenwidth() - 40
        max_height = self.root.winfo_screenheight() - SCREEN_MARGIN

        def clamp(m: re.Match[str]) -> str:
            return (f"{min(max(int(m.group(1)), MIN_WIDTH), max_width)}"
                    f"x{min(max(int(m.group(2)), MIN_HEIGHT), max_height)}")

        return re.sub(r"^(\d{1,5})x(\d{1,5})", clamp, geometry)

    def _geometry_fits_screen(self, geometry: str) -> bool:
        match = re.fullmatch(r"(\d{1,5})x(\d{1,5})(?:\+(-?\d{1,5})\+(-?\d{1,5}))?", geometry)  # kurze Zahlen: int() lehnt sehr lange ab
        if not match:
            return False
        width, height, x, y = match.groups()
        width, height = int(width), int(height)
        if x is None or y is None:
            return True
        x, y = int(x), int(y)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        return -width < x < screen_w and -height < y < screen_h

    def _saved_mode_settings(self, title: str) -> dict:
        modes = self.saved_state.get("modes")
        settings = modes.get(title) if isinstance(modes, dict) else None
        return settings if isinstance(settings, dict) else {}

    def _mode_settings(self) -> dict:
        """Einstellungen aller Modi mit settings()/restore_settings()."""
        return {
            title: mode.settings()
            for title, mode in zip(self.mode_titles, self.modes)
            if hasattr(mode, "settings")
        }

    def _seen_version_to_save(self) -> str:
        """Welche Version als „Neuerungen gesehen“ gespeichert wird: die eigene, nur nicht nach
        dem Neustart mit --join (dort erscheint der Hinweis nicht): dann bleibt der bisherige
        Stand, und die Neuerungen kommen beim nächsten normalen Start."""
        seen = self.saved_state.get("seen_version")
        if self.keep_seen_version and isinstance(seen, str) and seen:
            return seen
        return __version__

    def _save_state(self) -> Optional[str]:
        state = {
            "geometry": self.root.geometry(),
            "shared": self._shared_settings(),
            "modes": self._mode_settings(),
            i18n.SETTING_KEY: self.language_var.get() if self.language_chosen else i18n.STORED,
            "update_declined": self.update_declined,
            "update_declined_on": self.update_declined_on.isoformat() if self.update_declined_on else None,
            "one_by_one": self.one_by_one_var.get(),
            "header_open": self.header_open,
            "folded": [title for title, mode in zip(self.mode_titles, self.modes)
                       if getattr(mode, "options_fold", None) and mode.options_fold.folded],
            "seen_version": self._seen_version_to_save(),
        }
        try:
            storage.write_json_atomic(WINDOW_STATE_FILE, state, indent=2)
        except OSError as exc:
            return str(exc)
        return None

    def show_whats_new(self) -> None:
        """Nach einem Update einmal zeigen, was sich an der Bedienung geändert
        hat (WHATS_NEW); bei einer frischen Installation nichts."""
        if not self.saved_state:
            return
        if self.start_notice_open:
            self.root.after(UPDATE_POLL_MS, self.show_whats_new)  # erst nach dem Hinweis
            return
        seen = self.saved_state.get("seen_version")
        versions = sorted(WHATS_NEW, key=lambda v: update.parse_version(v) or ())
        notes = [tr(WHATS_NEW[version]) for version in versions
                 if (seen is None or update.is_newer(version, seen)) and not update.is_newer(version, __version__)]
        if notes:
            dialog.showinfo(tr("Neu in Version {version}").format(version=__version__), "\n\n".join(notes),
                                parent=self.root)

    def _build_settings(self):
        """Kopfleiste: Koch-Lektion, Tempo, Tonhöhe und Zeichensatz immer
        sichtbar; seltener gebrauchte Optionen klappen darunter auf."""
        # Ab COMPACT_ZOOM klappt die Kopfleiste zu einer Zeile zusammen
        # (_place_header), damit unter großer Schrift Platz für die Übung bleibt.
        header_box = ttk.Frame(self.root)
        header_box.pack(fill="x")
        # Zeile der zugeklappten Leiste: Aufklappen links, Einstellungen rechts
        # (dort liegen Schriftgröße und Kontrast; sonst nur über Strg+, erreichbar).
        self.header_row = ttk.Frame(header_box)
        self.header_toggle = ttk.Button(self.header_row, style="Flat.TButton", command=self._toggle_header)
        self.header_toggle.pack(side="left")
        announcer.name(self.header_toggle, tr("Kopfleiste"), value=self._header_spoken)
        self.header_settings = ttk.Button(self.header_row, text=tr("Einstellungen … ({key})").format(
            key=ctrl_key(",")), style="Flat.TButton", command=lambda: self.open_settings())
        header = self.header = ttk.Frame(header_box, padding=(10, 8, 10, 4))
        header.pack(fill="x")
        header.columnconfigure(1, weight=1)
        self.header_open = True

        # Lektion links, Tempo und Ton rechts; reicht die Breite nicht (große
        # Schrift, schmales Fenster), rutschen Tempo und Ton in eine zweite
        # Zeile, statt sich mit der Lektion zu überdecken.
        top = ttk.Frame(header)
        top.grid(row=0, column=0, columnspan=2, sticky="we")
        lesson_row, tone_row = ttk.Frame(top), ttk.Frame(top)
        wrap_pair(top, lesson_row, tone_row)
        self.charset_var = tk.StringVar(value=DEFAULT_CHARSET)
        self._build_koch_row(lesson_row)
        self.freq_var = RangedIntVar(value=600, low=300, high=1000)
        ttk.Label(tone_row, text="Hz").pack(side="right", padx=(4, 0))
        freq_spin = ttk.Spinbox(tone_row, from_=300, to=1000, increment=50, textvariable=self.freq_var, width=5)
        freq_spin.pack(side="right")
        ttk.Label(tone_row, text=tr("Tonhöhe")).pack(side="right", padx=(0, 4))  # „Hz“ allein sagt es nicht
        announcer.name(freq_spin, tr("Tonhöhe"), value=lambda: f"{freq_spin.get()} Hz")
        settle_on_leave(freq_spin, self.freq_var, tr("Tonhöhe"), "Hz")
        # Standard für Einsteiger: Koch-Tempo, Zeichen schnell, Pausen lang.
        self.wpm_var = RangedIntVar(value=koch.RECOMMENDED_WPM, low=5, high=40)
        ttk.Label(tone_row, text="WPM").pack(side="right", padx=(4, 16))
        wpm_spin = ttk.Spinbox(tone_row, from_=5, to=40, textvariable=self.wpm_var, width=4)
        wpm_spin.pack(side="right")
        announcer.name(wpm_spin, tr("Tempo"), value=lambda: f"{wpm_spin.get()} WPM")
        settle_on_leave(wpm_spin, self.wpm_var, tr("Tempo"), "WPM")
        freq_spin.lift()  # Tab wie auf dem Bildschirm: erst Tempo, dann Tonhöhe

        ttk.Label(header, text=tr("Zeichen")).grid(row=1, column=0, sticky="w", pady=(6, 0), padx=(0, 8))
        charset_entry = ttk.Entry(header, textvariable=self.charset_var, font=theme.MONO)
        charset_entry.grid(row=1, column=1, sticky="we", pady=(6, 0))
        # Zeichensatz Zeichen für Zeichen (mit Punkt, Komma … ist er kein Wort).
        announcer.name(charset_entry, tr("Zeichen"),
                       value=lambda: announcer.spell_chars(self.charset_var.get().strip()) or tr("leer"))
        announcer.echo(charset_entry)

        toggle_row = ttk.Frame(header)
        toggle_row.grid(row=2, column=0, columnspan=2, sticky="we", pady=(4, 0))
        more_part, settings_part = ttk.Frame(toggle_row), ttk.Frame(toggle_row)
        wrap_pair(toggle_row, more_part, settings_part)
        self.more_var = tk.BooleanVar(value=False)
        self.more_button = ttk.Button(more_part, style="Flat.TButton", command=self._toggle_more)
        self.more_button.pack(side="left")
        self.extras_var = tk.StringVar(value="")
        theme.hint(more_part, textvariable=self.extras_var).pack(side="left", padx=(8, 0))
        # Umrechnung für alle, die in ZpM/BpM denken (DL-Kurse, RufZ, HST);
        # hier statt neben dem WPM-Feld, weil die obere Zeile voll ist.
        self.cpm_var = tk.StringVar(value="")
        theme.hint(settings_part, textvariable=self.cpm_var).pack(side="right")
        ttk.Button(settings_part, text=tr("Einstellungen … ({key})").format(key=ctrl_key(",")),
                   style="Flat.TButton", command=self.open_settings).pack(side="right", padx=(0, 12))

        # Hinweis bei zu langsamem Zeichentempo (koch.SLOW_CHAR_WPM), sonst
        # ausgeblendet; unter den aufklappbaren Optionen (Zeile 3).
        self.slow_hint = ttk.Frame(header)
        self.slow_hint_var = tk.StringVar(value="")
        theme.hint(self.slow_hint, textvariable=self.slow_hint_var, wrap=520).pack(side="left")
        ttk.Button(self.slow_hint, text=tr("Koch-Tempo {wpm}/{effective}").format(
            wpm=koch.RECOMMENDED_WPM, effective=koch.RECOMMENDED_EFFECTIVE_WPM),
            command=self._set_koch_tempo).pack(side="right")

        self.more_frame = ttk.Frame(header)
        farnsworth = ttk.Frame(self.more_frame)
        farnsworth.pack(fill="x", pady=2)
        self.farnsworth_enabled_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(farnsworth, text=tr("Farnsworth, effektiv"), variable=self.farnsworth_enabled_var).pack(
            side="left"
        )
        self.farnsworth_wpm_var = RangedIntVar(value=koch.RECOMMENDED_EFFECTIVE_WPM, low=3, high=39)
        farnsworth_spin = ttk.Spinbox(farnsworth, from_=3, to=39, textvariable=self.farnsworth_wpm_var, width=4)
        farnsworth_spin.pack(side="left", padx=4)
        announcer.name(farnsworth_spin, tr("Effektives Tempo"), value=lambda: f"{farnsworth_spin.get()} WPM")
        settle_on_leave(farnsworth_spin, self.farnsworth_wpm_var, tr("Effektives Tempo"), "WPM")
        self.farnsworth_cpm_var = tk.StringVar(value="")
        theme.hint(farnsworth, textvariable=self.farnsworth_cpm_var).pack(side="left")
        ttk.Button(
            farnsworth, text=tr("Koch-Tempo {wpm}/{effective}").format(
                wpm=koch.RECOMMENDED_WPM, effective=koch.RECOMMENDED_EFFECTIVE_WPM),
            command=self._set_koch_tempo,
        ).pack(side="right")

        self.weighted_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            self.more_frame, text=tr("Schwache Zeichen bevorzugen (ab dem nächsten Durchgang)"),
            variable=self.weighted_var,
        ).pack(anchor="w", pady=2)

        self.vary_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self.more_frame, text=tr("Tonhöhe und Tempo leicht variieren (gegen Gewöhnung an einen Klang)"),
            variable=self.vary_var,
        ).pack(anchor="w", pady=2)

        # Wer CW schon kann: die Tagesübung steigt schneller auf (core/daily.py, REFRESH_STEPS).
        self.refresh_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self.more_frame, text=tr("Wiedereinsteiger: Tagesübung steigt schneller auf (drei Lektionen bei 95 %)"),
            variable=self.refresh_var,
        ).pack(anchor="w", pady=2)

        # Die Lektion der Kopfleiste gilt für die Tagesübung nur beim allerersten Start; danach
        # steigt sie von selbst auf. Hier lässt sie sich jederzeit setzen (Wiedereinsteiger).
        lesson_row = ttk.Frame(self.more_frame)
        lesson_row.pack(fill="x", pady=2)
        ttk.Label(lesson_row, text=tr("Tagesübung ab Lektion")).pack(side="left", padx=(0, 6))
        self.daily_lesson_var = tk.IntVar(value=1)
        self.daily_lesson_spinbox = ttk.Spinbox(lesson_row, from_=1, to=daily.POST_KOCH,
                                                textvariable=self.daily_lesson_var, width=3)
        self.daily_lesson_spinbox.pack(side="left")
        self.daily_lesson_spinbox.bind("<Return>", lambda e: self._set_daily_lesson())
        ttk.Button(lesson_row, text=tr("Setzen"), command=self._set_daily_lesson).pack(side="left", padx=(6, 8))
        theme.hint(lesson_row, text=tr("Sterne und Verlauf bleiben; 42 = nach Koch")).pack(side="left")

        # Einstellungen, die man einmal vornimmt (Station, Sprache,
        # Barrierefreiheit, Daten): eigenes Fenster (Strg+Komma), damit der
        # Bereich über den Reitern nur Übungsoptionen enthält. Beim Start
        # versteckt gebaut und dann nur ein- und ausgeblendet.
        window = self.settings_window = tk.Toplevel(self.root)
        window.withdraw()
        window.title(tr("Einstellungen"))
        window.transient(self.root)
        window.configure(background=theme.BG)
        window.protocol("WM_DELETE_WINDOW", self.close_settings)
        window.bind("<Escape>", lambda e: self.close_settings())
        # Schließen fest unten, der Rest rollt: Bei großer Schrift oder kleinem
        # Bildschirm passt das Fenster sonst nicht auf den Bildschirm.
        bottom = self.settings_bottom = ttk.Frame(window, padding=(10, 6, 10, 10))
        bottom.pack(side="bottom", fill="x")
        ttk.Separator(window).pack(side="bottom", fill="x")
        self.settings_scroller = ScrollableFrame(window)
        bottom.lift()  # Tab-Reihenfolge wie auf dem Bildschirm: die Knöpfe zuletzt
        body = self.settings_body = ttk.Frame(self.settings_scroller.inner, padding=10)
        body.pack(fill="both", expand=True)
        # Zeilen mit Hinweis rechts daneben (Zeile, Bedienelemente, Hinweis);
        # _fit_settings setzt den Hinweis darunter, wenn die Breite nicht reicht.
        self.settings_hinted = []
        self.settings_hints_below = False

        def hinted(card, **pack):
            row = ttk.Frame(card)
            row.pack(fill="x", pady=2, **pack)
            controls = ttk.Frame(row)
            self.settings_hinted.append((row, controls))
            return controls

        station_card = theme.card(body, tr("Station"), padx=0)
        practice_card = theme.card(body, tr("Üben"), padx=0)
        language_card = theme.card(body, tr("Sprache / Language"), padx=0)
        access_card = theme.card(body, tr("Barrierefreiheit"), padx=0)
        data_card = theme.card(body, tr("Daten"), padx=0)
        ttk.Button(bottom, text=tr("Schließen"), command=self.close_settings).pack(side="right")
        # Erst sichtbar, wenn eine Einstellung erst nach einem Neustart wirkt.
        self.restart_button = ttk.Button(bottom, text=tr("Jetzt neu starten"), command=self.restart_now)

        # Eigenes Rufzeichen und Name: für die Diplome und als Vorgabe in
        # den Reitern Contest und Netzwerk (siehe _follow_station).
        station = hinted(station_card)
        self.station_call_var = tk.StringVar(value="")
        self.station_name_var = tk.StringVar(value="")
        self.station_locator_var = tk.StringVar(value="")
        ttk.Label(station, text=tr("Rufzeichen", context="eigenes")).pack(side="left")
        call_entry = self.settings_first = ttk.Entry(station, textvariable=self.station_call_var, width=12)
        call_entry.pack(side="left", padx=(6, 12))
        ttk.Label(station, text=tr("Name")).pack(side="left")
        name_entry = ttk.Entry(station, textvariable=self.station_name_var, width=14)
        name_entry.pack(side="left", padx=(6, 8))
        announcer.echo(call_entry)
        announcer.echo(name_entry)
        theme.hint(station.master, text=tr("falls vorhanden; für Diplome, Contest und Netzwerk"))
        # Der Locator bestimmt, aus welchen Weltgegenden die erzeugten Stationen
        # stammen; ohne ihn zählt das Land des Rufzeichens (core/qso_text.py).
        locator = hinted(station_card)
        ttk.Label(locator, text=tr("Locator")).pack(side="left")
        locator_entry = ttk.Entry(locator, textvariable=self.station_locator_var, width=8)
        locator_entry.pack(side="left", padx=(6, 8))
        announcer.echo(locator_entry)
        self.locator_hint_var = tk.StringVar(value="")
        theme.hint(locator.master, textvariable=self.locator_hint_var, wrap=420)
        self.station_locator_var.trace_add("write", lambda *_: self._apply_locator())
        self._apply_locator()

        # Tagesziel, angezeigt in der Fußzeile; so lang wie die Tagesübung
        # (core/daily.py).
        self.daily_goal_var = tk.IntVar(value=10)
        goal = hinted(practice_card)
        ttk.Label(goal, text=tr("Tagesziel")).pack(side="left")
        goal_spin = ttk.Spinbox(goal, from_=0, to=240, increment=5, textvariable=self.daily_goal_var, width=5)
        goal_spin.pack(side="left", padx=(6, 4))
        announcer.name(goal_spin, tr("Tagesziel"), value=lambda: tr("{n} Minuten").format(n=goal_spin.get()))
        ttk.Label(goal, text=tr("Min. pro Tag")).pack(side="left")
        theme.hint(goal.master, text=tr("0 = ohne Ziel. Lieber täglich kurz als selten lang."))
        # Für alle, die je Antwort länger als das Zeitlimit des Aufwärmens (höchstens 1,5 s) brauchen.
        self.daily_relaxed_var = tk.BooleanVar(value=False)
        relaxed = ttk.Checkbutton(hinted(practice_card), text=tr("Entspannte Tagesübung (kein Zeitlimit im Aufwärmen)"),
                                  variable=self.daily_relaxed_var)
        relaxed.pack(anchor="w")
        theme.hint(relaxed.master.master, wrap=420, text=tr(
            "Das Aufwärmen läuft ohne Zeitlimit. Diese Blöcke zählen nicht für die Lernkartei und die Diplome, die an ihr hängen "
            "(Worked All Letters, Alle Ziffern), damit deren Zahlen ehrlich bleiben."))

        # Wer QSO-Hören und Contest-Logs noch nicht üben will, bekommt im Ausklang Rufzeichen
        # oder Bandbedingungen.
        self.daily_qso_var = tk.BooleanVar(value=True)
        qso = ttk.Checkbutton(hinted(practice_card), text=tr("QSO oder Contest-Run im Ausklang der Tagesübung"),
                              variable=self.daily_qso_var)
        qso.pack(anchor="w")
        theme.hint(qso.master.master, wrap=420, text=tr(
            "Mit Haken kommt im Ausklang nach Koch an manchen Tagen ein QSO oder Contest-Run mit Log. "
            "Ohne Haken üben die Ausklänge Rufzeichen und Bandbedingungen. Gilt ab der nächsten Tagesübung."))
        theme.hint(qso.master.master, wrap=420, text=tr(
            "Start-Lektion und „Wiedereinsteiger“ stehen in der Kopfleiste unter „▸ Weitere Optionen“."))

        # Zweisprachig beschriftet, damit man auch nach versehentlichem
        # Umschalten zurückfindet; wirkt ab dem nächsten Start (i18n.py).
        language = hinted(language_card)
        self.language_var = tk.StringVar(value=i18n.LANG)
        self.language_chosen = False
        self.language_box = ttk.Combobox(language, values=list(i18n.LANGUAGES.values()), state="readonly",
                                         width=10)
        self.language_box.set(i18n.LANGUAGES[i18n.LANG])
        self.language_box.pack(side="left", padx=(0, 8))
        self.language_box.bind("<<ComboboxSelected>>", lambda e: self._choose_language())
        self.language_hint_var = tk.StringVar(value="")
        theme.hint(language.master, textvariable=self.language_hint_var)

        # Schriftgröße (Barrierefreiheit), auch per Strg+Plus/Minus/0.
        zoom = hinted(access_card)
        ttk.Label(zoom, text=tr("Schriftgröße")).pack(side="left")
        self.font_scale_var = tk.IntVar(value=theme.NORMAL_ZOOM)
        self.zoom_box = ttk.Combobox(zoom, values=[f"{step} %" for step in theme.ZOOM_STEPS], state="readonly",
                                     width=7)
        self.zoom_box.set(f"{theme.NORMAL_ZOOM} %")
        self.zoom_box.pack(side="left", padx=(6, 8))
        self.zoom_box.bind("<<ComboboxSelected>>", lambda e: self.set_font_scale(int(self.zoom_box.get().split()[0])))
        theme.hint(zoom.master, text=tr("Strg+Plus größer, Strg+Minus kleiner, Strg+0 normal"))
        self.font_scale_var.trace_add("write", lambda *_: self._apply_font_scale())

        # Hoher Kontrast (Barrierefreiheit), ab dem nächsten Start.
        contrast = hinted(access_card)
        self.contrast_var = tk.BooleanVar(value=self.contrast_at_start)
        self.contrast_check = ttk.Checkbutton(contrast, text=tr("Hoher Kontrast (Schwarz, Weiß, Gelb)"),
                                              variable=self.contrast_var, command=self._contrast_toggled)
        self.contrast_check.pack(side="left")
        announcer.value_of(self.contrast_check, lambda: self._theme_spoken(self.contrast_var))
        self.contrast_hint_var = tk.StringVar(value="")
        theme.hint(contrast.master, textvariable=self.contrast_hint_var)

        # Dunkles Design (Geschmack, nicht Barrierefreiheit), ab dem nächsten Start; hoher Kontrast geht vor.
        dark = hinted(access_card)
        self.dark_var = tk.BooleanVar(value=self.dark_at_start)
        self.dark_check = ttk.Checkbutton(dark, text=tr("Dunkles Design"), variable=self.dark_var,
                                          command=self._dark_toggled,
                                          state="disabled" if self.contrast_at_start else "normal")
        self.dark_check.pack(side="left")
        # Ansage mit Neustart-Hinweis im Zustand: eine zweite Ansage würde vom „an.“ nach dem Umlegen verdrängt.
        announcer.value_of(self.dark_check, lambda: self._theme_spoken(self.dark_var))
        self.dark_hint_var = tk.StringVar(value="")
        theme.hint(dark.master, textvariable=self.dark_hint_var, wrap=420)
        self._show_theme_hints()

        # Zierband über dem Fenster (nur im normalen Farbschema).
        banner = hinted(access_card)
        ttk.Checkbutton(banner, text=tr("Kopfband mit Morsemotiv zeigen"), variable=self.banner_var,
                        state="disabled" if self.contrast_at_start else "normal").pack(side="left")
        theme.hint(banner.master, textvariable=self.banner_hint_var, wrap=420)

        # Sprachansage für Blinde und Sehbehinderte (widgets/announcer.py).
        speak = hinted(access_card)
        ttk.Checkbutton(speak, text=tr("Rückmeldung ansagen (F9)"), variable=self.announcer.var,
                        command=self._announce_toggled).pack(side="left")
        self.announce_hint_var = tk.StringVar(value=tr("F11 liest vor, wo du bist"))
        theme.hint(speak.master, textvariable=self.announce_hint_var, wrap=420)
        # Eingerückt unter „Rückmeldung ansagen“: gilt nur für die Ansage.
        voice = ttk.Frame(access_card)
        voice.pack(fill="x", pady=2, padx=(24, 0))
        for label, var, steps in ((tr("Sprechtempo"), self.announcer.rate_var, VOICE_RATE_STEPS),
                                  (tr("Lautstärke der Ansage"), self.announcer.volume_var, VOICE_VOLUME_STEPS)):
            ttk.Label(voice, text=label).pack(side="left")
            box = ttk.Combobox(voice, values=[f"{step} %" for step in steps], state="readonly", width=7)
            box.pack(side="left", padx=(6, 14))
            announcer.name(box, label)
            box.bind("<<ComboboxSelected>>", lambda e, b=box, v=var: v.set(int(b.get().split()[0])))
            var.trace_add("write", lambda *_, b=box, v=var: b.set(f"{v.get()} %"))
            box.set(f"{var.get()} %")
        # Dass es um die Ansage geht, sagen Einrückung und Beschriftung schon.
        theme.hint(access_card, text=tr("100 % ist normal.")).pack(anchor="w", padx=(24, 0))

        # Bandbedingungen für alle Reiter; dort nur an/aus (band_settings.py).
        self.band_settings = BandSettings(self.root)
        self.band_settings.pitch = self._pitch_or_none
        self.freq_var.trace_add("write", lambda *_: self.band_settings.pitch_changed())
        self.band_settings.attach_preview(
            lambda: (self.wpm_var.get(), self.freq_var.get(), self.station_call()), self._preview_blocked)
        band_row = ttk.Frame(self.more_frame)
        band_row.pack(fill="x", pady=2)
        ttk.Label(band_row, text=tr("Bandbedingungen")).pack(side="left")
        ttk.Button(band_row, text=tr("Einstellen … ({key})").format(key=ctrl_key("B")),
                   command=self.band_settings.open_window).pack(side="left", padx=(6, 8))
        self.band_summary_var = tk.StringVar(value="")
        # Eigene Zeile unter dem Knopf: Neben ihm reicht die Breite des Standardfensters nicht.
        theme.hint(self.more_frame, textvariable=self.band_summary_var, wrap=640).pack(anchor="w")
        self.band_settings.subscribe(lambda: self.band_summary_var.set(self.band_settings.summary()))

        # Sichern und Einlesen aller Einstellungen und Daten (core/backup.py),
        # etwa für den Umzug auf einen neuen Rechner.
        data = hinted(data_card)
        ttk.Button(data, text=tr("Sichern …"), command=self._export_data).pack(side="left", padx=(0, 4))
        ttk.Button(data, text=tr("Einlesen …"), command=self._import_data).pack(side="left", padx=(0, 4))
        # Etwa um callsigns.scp von Hand abzulegen oder ein Fehlerprotokoll zu finden.
        ttk.Button(data, text=tr("Datenordner öffnen"), command=self._open_data_folder).pack(side="left", padx=(0, 8))
        # Beim Beenden, höchstens alle 7 Tage, die letzten 4 bleiben (core/backup.py).
        self.auto_backup_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(data_card, text=tr("Automatisch sichern (wöchentlich, beim Beenden)"),
                        variable=self.auto_backup_var).pack(anchor="w", pady=2)
        theme.hint(data.master, text=tr("Sichern und Einlesen: alle Einstellungen und Statistiken, z. B. für einen neuen Rechner"),
                   wrap=440)
        # Abgleich zwischen Geräten über einen Ordner (core/sync.py).
        self.folder_sync = FolderSync(self, __version__)
        self.folder_sync.build(data_card, hinted(data_card))

        for var in (self.more_var, self.farnsworth_enabled_var, self.farnsworth_wpm_var, self.wpm_var,
                    self.weighted_var, self.vary_var, self.refresh_var):
            var.trace_add("write", lambda *_: self._update_more())
        for var in (self.wpm_var, self.farnsworth_wpm_var, self.farnsworth_enabled_var):
            var.trace_add("write", lambda *_: self._update_cpm())
        self._update_cpm()
        for var in (self.lesson_var, self.wpm_var, self.freq_var, self.charset_var, self.farnsworth_enabled_var,
                    self.farnsworth_wpm_var):
            var.trace_add("write", lambda *_: self._show_header_summary())
        self._announce_settings_hints()
        self._fit_settings()

    def open_settings(self) -> None:
        """Einstellungsfenster zeigen (Strg+Komma); der Fokus geht hinein."""
        window = self.settings_window
        hidden = window.state() == "withdrawn"
        if hidden:
            self.settings_restore_focus = focus_keeper(self.root)
            self._fit_settings()  # Hinweise können sich seit dem letzten Mal geändert haben
        window.deiconify()
        window.lift()
        window.focus_force()
        if hidden:
            # Fokus aufs erste Bedienelement und es nennen (wie im Bandfenster);
            # den Fensternamen stellt die Fensteransage beim Erscheinen davor.
            # Fest das Rufzeichenfeld: tk_focusNext fände im noch nicht
            # gezeichneten Fenster nichts.
            self.settings_first.focus_set()
            announcer.say(announcer.describe(self.settings_first))
            return
        text = tr("Fenster {title}.").format(title=window.title())
        try:
            focus = window.focus_get()
            if isinstance(focus, tk.Misc) and focus is not window and focus.winfo_toplevel() is window:
                text += " " + announcer.describe(focus)
        except (KeyError, tk.TclError):
            pass
        announcer.say(text)

    def close_settings(self) -> None:
        """Ausblenden und den Fokus zurückgeben, etwa ans Eingabefeld."""
        self.settings_window.withdraw()
        restore, self.settings_restore_focus = self.settings_restore_focus, None
        if restore is not None:
            restore()

    def _choose_language(self):
        """Gewählte Sprache merken (gespeichert in _save_state); sie gilt ab
        dem nächsten Start, siehe i18n.py."""
        chosen = next(k for k, v in i18n.LANGUAGES.items() if v == self.language_box.get())
        self.language_var.set(chosen)
        self.language_chosen = True
        self.language_hint_var.set("" if chosen == i18n.LANG else tr("wirkt nach Neustart des Programms"))
        self._place_settings_hints(self.settings_hints_below)
        if self.language_hint_var.get():
            announcer.say(self.language_hint_var.get())
        self._show_restart_button()

    def _export_data(self):
        """Einstellungen und Daten als ZIP an einen frei gewählten Ort sichern."""
        self._save_state()  # damit die aktuellen Einstellungen mit hineinkommen
        dialog.asksaveasfilename(
            self._write_export, parent=self.root, title=tr("Daten sichern"), defaultextension=".zip",
            initialfile=tr("Morsetrainer-Sicherung-{date}.zip").format(date=date.today().isoformat()),
            initialdir=str(Path.home()), filetypes=[("ZIP", "*.zip")],
        )

    def _write_export(self, path):
        if not path:
            return
        try:
            count = backup.export_data(Path(path), __version__)
        except OSError as exc:
            dialog.showerror(tr("Daten sichern"), tr("Die Sicherung konnte nicht geschrieben werden:\n{error}")
                                 .format(error=exc), parent=self.root)
            return
        dialog.showinfo(tr("Daten sichern"), tr(
            "{count} Dateien gesichert in\n{path}\n\nAuf dem neuen Rechner unter „Einstellungen → Daten → "
            "Einlesen …“ wieder einlesen.").format(count=count, path=path), parent=self.root,
            full_paths=True)  # wer nichts sieht, muss den Ort der Sicherung hören

    def _import_data(self):
        """Sicherung einlesen; ersetzt alle Daten, danach beendet sich das
        Programm, ohne die alten Einstellungen zurückzuschreiben."""
        if self._exercise_blocks_import():
            return
        dialog.askopenfilename(
            self._read_import, parent=self.root, title=tr("Daten einlesen"), initialdir=str(Path.home()),
            filetypes=[("ZIP", "*.zip"), (tr("Alle Dateien"), "*")],
        )

    def _exercise_blocks_import(self) -> bool:
        """Läuft eine Übung oder ein anderes Fenster? Dann Hinweis und True: Das Einlesen ersetzt die
        Daten, und das Beenden danach schriebe den laufenden Durchgang
        bzw. den Tagesstand in die eingelesene Sicherung. Dasselbe gilt für
        ein zweites Programmfenster."""
        if self.running_mode or self.daily.active:
            dialog.showinfo(tr("Daten einlesen"), tr("Bitte zuerst die laufende Übung beenden."),
                            parent=self.root)
            return True
        if instances.others(DATA_DIR):
            dialog.showinfo(tr("Daten einlesen"), tr(
                "Es ist noch ein anderes Morsetrainer-Fenster geöffnet. Bitte zuerst alle anderen Fenster "
                "schließen: Sie würden sonst in die eingelesenen Daten schreiben. Läuft keines mehr, lösche den "
                "Ordner „.fenster“ im Datenordner {folder}.").format(folder=DATA_DIR), parent=self.root)
            return True
        return False

    def _read_import(self, path):
        # Der Dateidialog öffnet erst nach seiner Ansage; in der Zeit kann
        # eine Übung gestartet worden sein.
        if not path or self._exercise_blocks_import():
            return
        try:
            info = backup.read_info(Path(path))
        except backup.BackupError:
            dialog.showerror(tr("Daten einlesen"), tr("Das ist keine Sicherung des Morsetrainers."),
                                 parent=self.root)
            return
        if not dialog.askyesno(tr("Daten einlesen"), tr(
                "Sicherung vom {created} (Version {version}) einlesen?\n\nAlle bisherigen Einstellungen und "
                "Statistiken auf diesem Rechner werden ersetzt; der bisherige Stand wird vorher als Datei "
                "vor-import-….zip im Datenordner {folder} gesichert. Danach beendet sich das Programm, bitte neu "
                "starten.").format(
                created=str(info.get("created", "?")).replace("T", " "), version=info.get("version", "?"),
                folder=DATA_DIR), parent=self.root, confirm=tr("Daten ersetzen")):
            return
        try:
            backup.import_data(Path(path), __version__)
        except (OSError, backup.BackupError) as exc:
            dialog.showerror(tr("Daten einlesen"), tr("Einlesen fehlgeschlagen:\n{error}").format(error=exc),
                                 parent=self.root)
            return
        self.keep_files_on_close = True  # schon während der Meldung: Strg+Q darin darf nichts überschreiben
        dialog.showinfo(tr("Daten einlesen"), tr(
            "Daten eingelesen. Das Programm beendet sich jetzt; beim nächsten Start gelten die eingelesenen "
            "Einstellungen."), parent=self.root)
        self.on_close(keep_files=True)

    def _open_data_folder(self) -> None:
        """Den Datenordner im Dateimanager des Systems zeigen; geht das nicht,
        steht der Pfad in der Meldung."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            storage.open_with_system(DATA_DIR)
        except OSError as exc:
            dialog.showerror(tr("Datenordner"), tr(
                "Der Datenordner lässt sich nicht öffnen ({error}). Er liegt hier:\n{folder}").format(
                error=exc, folder=DATA_DIR), parent=self.settings_window)
            return
        announcer.say(tr("Datenordner wird geöffnet."))

    def _update_cpm(self):
        """ZpM-Hinweise zu den WPM-Feldern (PARIS-Umrechnung, core/tempo.py),
        mit Farnsworth fürs effektive Tempo; leer bzw. ohne ZpM, solange ein
        Feld keine Zahl enthält."""
        try:
            wpm = self.wpm_var.get()
            effective = self.farnsworth_wpm()
            if effective is None:
                self.cpm_var.set(tr("{wpm} WPM ≈ {cpm} ZpM").format(wpm=wpm, cpm=tempo.cpm(wpm)))
            else:
                # Gehört wird das effektive Tempo (daneben steht „Farnsworth
                # 10“); nur das Zeichentempo umzurechnen hieße bei 20/10
                # „100 ZpM“ statt rund 50.
                self.cpm_var.set(tr("≈ {cpm} ZpM effektiv").format(cpm=tempo.cpm(effective)))
        except tk.TclError:
            wpm = None
            self.cpm_var.set("")
        if wpm is not None and wpm < koch.SLOW_CHAR_WPM:
            self.slow_hint_var.set(tr(
                "Zeichentempo {wpm} WPM: So langsame Zeichen lassen sich mitzählen. Besser schnelle Zeichen "
                "mit längeren Pausen (Farnsworth).").format(wpm=wpm))
            if not self.slow_hint.winfo_manager():
                # Einmal beim Erscheinen, nach dem Echo der getippten Ziffer.
                self.root.after(SLOW_HINT_SPOKEN_MS, lambda: announcer.say(self.slow_hint_var.get()))
            self.slow_hint.grid(row=4, column=0, columnspan=2, sticky="we", pady=(4, 0))
        else:
            self.slow_hint.grid_remove()
        try:
            fw = tr("WPM ≈ {cpm} ZpM").format(cpm=tempo.cpm(self.farnsworth_wpm_var.get()))
        except tk.TclError:
            fw = "WPM"
        self.farnsworth_cpm_var.set(tr("{wpm} (nicht bei einzelnen Zeichen)").format(wpm=fw))

    def _palette_name(self) -> str:
        """Farbschema, das der nächste Start wählt (hoher Kontrast geht vor)."""
        return "contrast" if self.contrast_var.get() else "dark" if self.dark_var.get() else "light"

    def _show_theme_hints(self) -> None:
        """Hinweise neben „Hoher Kontrast“ und „Dunkles Design“; „Dunkles Design“ ist bei
        hohem Kontrast ausgegraut, denn es bliebe ohne Wirkung."""
        contrast_on = self.contrast_var.get()
        pending = tr("wirkt nach Neustart des Programms")
        if contrast_on != self.contrast_at_start:
            self.contrast_hint_var.set(pending)
        else:
            self.contrast_hint_var.set(tr("gilt vor „Dunkles Design“"))
        if contrast_on:
            self.dark_hint_var.set(tr("bei hohem Kontrast ohne Wirkung"))
        elif self.dark_var.get() != self.dark_at_start:
            self.dark_hint_var.set(pending)
        else:
            self.dark_hint_var.set(tr("gedämpft und augenschonend; für starke Kontraste „Hoher Kontrast“"))
        self.dark_check.state(["disabled"] if contrast_on else ["!disabled"])
        self._place_settings_hints(getattr(self, "settings_hints_below", False))

    def _theme_spoken(self, var: tk.BooleanVar) -> str:
        """Gesprochener Zustand eines Farbschalters: „an“ oder „aus“, dazu ob und wann es wirkt."""
        text = tr("an") if var.get() else tr("aus")
        if var is self.dark_var and self.contrast_var.get():
            return f"{text}. {tr('Bei hohem Kontrast ohne Wirkung')}"
        if self._palette_name() != theme.PALETTE:
            return f"{text}. {tr('Wirkt nach Neustart')}"
        return text

    def _contrast_toggled(self) -> None:
        self._show_theme_hints()
        self._show_restart_button()

    def _dark_toggled(self) -> None:
        self._show_theme_hints()
        self._show_restart_button()

    def _show_restart_button(self) -> None:
        """„Jetzt neu starten“ zeigen, solange Sprache oder Kontrast anders
        eingestellt sind als beim Start (und der Neustart möglich ist)."""
        pending = self.language_var.get() != i18n.LANG or self._palette_name() != theme.PALETTE
        if pending and update.restart_command() is not None:
            self.restart_button.pack(side="left")
        else:
            self.restart_button.pack_forget()

    def restart_now(self) -> None:
        """Alles speichern wie beim Schließen, danach startet main() das
        Programm neu."""
        self.restart_command = update.restart_command()
        self.on_close()

    def _greet_first_start(self) -> None:
        """Beim allerersten Start sagen, wie man die Ansage einschaltet – auch
        bei ausgeschalteter Ansage, sonst erführe niemand ohne Blick auf den
        Bildschirm von F9. Läuft ein Screenreader, gleich einschalten."""
        if self.announcer.available() is not None:
            return  # keine Stimme: statt Ansage käme nur der Fehlerton
        keys = {"announce": i18n.announce_key(), "where": i18n.where_key(), "daily": i18n.daily_key()}
        if screenreader.running():
            self.announcer.var.set(True)
            # Der Screenreader spräche sonst über den Morseton.
            text = tr("Morsetrainer. Die Sprachansage ist eingeschaltet, weil ein Screenreader läuft. "
                      "{announce} schaltet sie aus. {where} sagt, wo du bist. {daily} startet die Tagesübung. "
                      "Stell den Screenreader beim Üben stumm; die Anleitung sagt wie.").format(**keys)
            text += " " + spoken_note(tr(FIRST_START_NOTE))
            self.root.after(SCREEN_READER_GREETING_MS, lambda: self.announcer.say(text, force=True))
            return
        text = tr("Morsetrainer. {announce} schaltet die Sprachansage ein. "
                  "{where} sagt, wo du bist. {daily} startet die Tagesübung.").format(**keys)
        text += " " + spoken_note(tr(FIRST_START_NOTE))
        self.announcer.say(text, force=True)

    def toggle_announce(self) -> None:
        """F9: Ansage an/aus, hörbar bestätigt."""
        self.announcer.var.set(not self.announcer.var.get())
        self._announce_toggled()

    def _announce_toggled(self) -> None:
        reason = self.announcer.available()
        if reason is not None:
            # Ohne Stimme: Fehlerton (wer nichts sieht, merkt es so) und der
            # Grund auch dort, wo man gerade hinschaut.
            self.announce_hint_var.set(reason)
            mode = self._active_mode()
            if mode is not None and hasattr(mode, "status_var"):
                mode.status_var.set(reason)
            sfx.play_error()
            return
        self.announcer.say(tr("Ansage an.") if self.announcer.enabled() else tr("Ansage aus."), force=True)

    def _window_key(self, event):
        """F9/F11 in einem anderen Fenster als dem Hauptfenster. Fenster mit
        eigener Belegung (Meldungen, Abendbilanz, Diplom …) machen es selbst.
        Bei aufgeklappter Klappliste hat deren Liste den Fokus; sie gehört zu
        keinem Fenster von uns, die Taste gilt dann dem Fenster der Klappliste."""
        box = self._popdown_owner(event.widget)
        top = self._window_of(box or event.widget)
        if not isinstance(top, (tk.Tk, tk.Toplevel)):
            return None
        if (top is self.root and box is None) or top.bind(f"<{event.keysym}>"):
            return None
        if event.keysym == ANNOUNCE_KEY:
            self.toggle_announce()
        elif top is self.root:
            self.read_status(listed=str(event.widget))
        else:
            self.read_window(top, box, listed=str(event.widget))
        return "break"

    def _popdown_owner(self, widget):
        """Die Klappliste, deren aufgeklappte Liste `widget` ist (Tk meldet sie
        nur als Pfad „….popdown.f.l“), sonst None."""
        if not isinstance(widget, str) or ".popdown" not in widget:
            return None
        try:
            return self.root.nametowidget(widget.split(".popdown")[0])
        except KeyError:
            return None

    @staticmethod
    def _window_of(widget: Optional[tk.Misc]) -> Optional[Union[tk.Tk, tk.Toplevel]]:
        """Das Fenster von `widget`, None bei Tks eigenen Dialogen."""
        if not isinstance(widget, tk.Misc):
            return None
        try:
            return widget.winfo_toplevel()
        except (tk.TclError, KeyError):
            return None

    def read_window(self, top: Union[tk.Tk, tk.Toplevel], focus: Optional[tk.Misc] = None,
                    listed: Optional[str] = None) -> None:
        """F11 in einem anderen Fenster: sein Name und das Bedienelement mit
        dem Fokus („Fenster Einstellungen. Schriftgröße, Klappliste, 100 Prozent.“);
        bei aufgeklappter Liste `listed` auch ihr markierter Eintrag."""
        try:
            text = tr("Fenster {title}.").format(title=top.title())
            focus = focus or top.focus_get()
            if isinstance(focus, tk.Misc) and focus is not top and focus.winfo_toplevel() is top:
                text += " " + announcer.describe(focus)
        except (tk.TclError, KeyError):
            return
        self.announcer.say(text + self._list_text(listed), force=True)

    @staticmethod
    def _list_text(listed) -> str:
        """„ Liste offen. 150 Prozent, 5 von 8.“ für eine aufgeklappte Liste;
        ihr Wert gilt erst mit Enter, markiert kann ein anderer sein."""
        item = announcer.list_item(listed) if listed else ""
        return " " + tr("Liste offen.") + " " + item if item else ""

    def read_status(self, listed=None) -> None:
        """F11: vorlesen, wo man ist – Reiter, Status, Rückmeldung, Restzeit
        oder die Karte der Tagesübung; in einem anderen Fenster dieses (auf
        dem Mac kommt Cmd+Umschalt+W in jedem Fenster hierher). `listed`:
        aufgeklappte Liste, deren markierter Eintrag dazukommt."""
        box = None
        try:
            top = self._window_of(self.root.focus_get())
        except KeyError:  # Fokus in einer aufgeklappten Liste (Tk kennt sie nur als Pfad)
            listed = listed or str(self.root.tk.call("focus"))
            box = self._popdown_owner(listed)
            top = self._window_of(box) if box is not None else None
        if isinstance(top, (tk.Tk, tk.Toplevel)) and top is not self.root:
            if top.bind(f"<{STATUS_KEY}>"):
                top.event_generate(f"<{STATUS_KEY}>")
            else:
                self.read_window(top, box, listed=listed)
            return
        if self.daily.active and self.daily.card_open:
            self.announcer.say(self.daily.card_text, force=True)
            return
        fsrs = self.fsrs_panel
        if fsrs is not None and self.notebook.select() == str(fsrs.frame):
            self.announcer.say(fsrs.text_var.get(), force=True)
            return
        if self._active_mode() is None:  # Reiter Statistik
            self.announcer.say(self.statistics_spoken() + self._list_text(listed), force=True)
            return
        mode = self._active_mode()
        hold = getattr(mode, "hold_for_status", None)
        if hold is not None:
            hold()  # Zeitlimit: die Ansage soll keine Antwortzeit fressen
        parts = [self._tab_name()]
        if self.daily.active and self.daily.mode is not None:
            parts.insert(0, _CLOCK.sub(_spoken_clock, self.daily.spoken_status()).rstrip("."))
        # session_info_var: Adresse und PIN des Trainers im Netzwerk; live_var
        # (Am Stück) und score_var (Contest, Quiz) mit Zwischenstand und Restzeit.
        for attr in ("status_var", "session_info_var", "feedback_var", "live_var", "score_var", "remaining_var",
                     "progress_var"):
            var = getattr(mode, attr, None)
            text: str = announcer.spoken_value(var).strip() if var is not None else ""
            if attr in ("live_var", "score_var", "remaining_var"):
                text = _CLOCK.sub(_spoken_clock, text)
            if (attr == "status_var" and text.startswith(tr("Deine Eingabe?"))
                    and not getattr(mode, "waiting_for_input", True)):
                text = ""  # schon beantwortet; die Zeile wechselt erst mit dem nächsten Ton
            if attr == "progress_var":  # „3/20“ im Reiter Sprechen
                text = _PROGRESS.sub(_spoken_progress, text)
            parts.append(text)
        # Contest: buchstabierter Inhalt des Call- bzw. Austauschfelds mit dem
        # Fokus, zuerst – beim Tippen ist das die Frage, den Rest kennt man.
        field_text = getattr(mode, "field_text", None)
        if field_text is not None and listed is None:
            parts.insert(0, field_text(self.root.focus_get()))
        # Vor dem Start: was der Reiter zur Auswahl sagt (Wörter: wie viele passen).
        idle_hint = getattr(mode, "idle_hint", None)
        if idle_hint is not None and not getattr(mode, "running", False):
            parts.append(idle_hint())
        if not getattr(mode, "running", False):
            counts = getattr(mode, "counts_var", None) or getattr(mode, "lesson_hint_var", None)
            if counts is not None:
                parts.append(counts.get())
        # Hinweis der Tagesübungs-Leiste (Wochenrückblick, Einstieg): wer nicht hinsieht,
        # erführe sonst nie davon.
        parts.append(self.daily.idle_note_spoken())
        self.announcer.say(announcer.sentences(parts) + self._list_text(listed), force=True)

    def select_tab(self, index: int) -> None:
        """Reiter Nr. `index` (ab 0, −1 der letzte) zeigen, wenn er nicht
        gesperrt ist (während eines Durchgangs sind die anderen Reiter
        gesperrt). Eine Ziffer ohne Reiter sagt, wie viele es gibt; die des
        Reiters „Einzeln“ schaltet dort den Inhalt weiter."""
        fsrs = self.fsrs_panel
        tabs = [t for t in self.notebook.tabs() if fsrs is None or t != str(fsrs.frame)]  # der versteckte zählt nicht
        if index >= len(tabs):
            announcer.say(tr("Es gibt nur {n} Reiter.").format(n=len(tabs)))
            return
        if self.one_by_one_tab is not None and tabs[index] == str(self.one_by_one_tab) \
                and self.notebook.select() == tabs[index]:
            # Schon in „Einzeln“: dieselbe Taste noch einmal schaltet den Inhalt weiter.
            self._step_content(1)
            return
        if str(self.notebook.tab(tabs[index], "state")) == "normal":
            self.notebook.select(tabs[index])
        else:
            announcer.say(tr("Während der Übung gesperrt. Zum Wechseln erst stoppen."))

    def toggle_fsrs_tab(self) -> None:
        """Strg+Umschalt+F: den versteckten Reiter „FSRS-Auswertung“ ans Ende setzen
        und zeigen, beim zweiten Mal wieder entfernen. Nicht während einer Übung."""
        if self.running_mode or self.daily.active:  # zwischen zwei Blöcken der Tagesübung ebenso
            return
        panel = self.fsrs_panel
        if panel is not None and str(panel.frame) in self.notebook.tabs():
            if self.notebook.select() == str(panel.frame):
                self.notebook.select(self.stats_tab)  # zurück zur Statistik
            self.notebook.forget(panel.frame)
            return
        if panel is None:
            panel = self.fsrs_panel = FsrsPanel(self.notebook)
        else:
            panel.refresh()
        self.notebook.add(panel.frame, text=FSRS_TAB_NAME)
        self.notebook.select(panel.frame)
        panel.refresh_button.focus_set()

    def statistics_spoken(self) -> str:
        """Der Reiter Statistik zum Vorlesen (F11): Gesamtergebnis, Vergleich mit
        davor, schwächste Zeichen, häufigste Verwechslungen, Lernkartei, Siegel, heute geübt."""
        spell = announcer.spell
        data = stats.load_all_time()
        summary = stats.all_time_summary(data)
        parts = [tr("Statistik")]
        if summary["total"]:
            parts.append(tr("Insgesamt {correct} von {total} Zeichen richtig, {percent} Prozent").format(
                correct=summary["correct"], total=summary["total"], percent=round(summary["accuracy_pct"])))
            comparison = comparison_text(stats.period_comparison(), spoken=True)
            if comparison:
                parts.append(comparison)
            weak = stats.weakest_chars(stats.recent_char_data(weighting.RECENT_DAYS), data)
            if weak:
                parts.append(tr("Zuletzt am schwächsten: ") + ", ".join(
                    tr("{char} {percent} Prozent falsch").format(char=spell(char), percent=round(rate * 100))
                    for char, rate in weak))
        else:
            parts.append(tr("Noch keine Durchgänge"))
        days, stars = self._week()
        parts.append(tr("Diese Woche: {days}; {goal}").format(days=week_spoken(days), goal=week_goal_text(stars)))
        pairs = stats.top_confusions(stats.recent_char_data(), limit=3, min_count=stats.MIN_CONFUSION_COUNT)
        if pairs:
            parts.append(tr("Häufigste Verwechslungen: ") + ", ".join(
                tr("{sent} als {typed} getippt, {times}").format(sent=spell(sent), typed=spell(typed),
                                                                 times=announcer.times(count))
                + ("" if sounds_similar(sent, typed) else tr(", vermutlich Tippfehler"))
                for sent, typed, count, _ in pairs))
        review_data = review.load()
        due = review.due_chars(review_data)
        parts.append((tr("Heute in der Lernkartei fällig: ") + ", ".join(spell(ch) for ch in due)) if due
                     else tr("In der Lernkartei ist heute nichts fällig"))
        boxes = [tr("Fach {n}: {chars}").format(n=index + 1, chars=", ".join(spell(ch) for ch in chars))
                 for index, chars in enumerate(review.by_box(review_data)) if chars]
        if boxes:
            parts.append(tr("In der Lernkartei liegen ") + "; ".join(boxes))
        insights = self.insights_panel.spoken_parts()
        if insights:
            parts.append(tr("Auswertungen"))
            parts.extend(insights)
        parts.append(self.awards_panel.summary_var.get())
        if self.progress_panel.mode_var.get():
            parts.append(tr("Fortschritt {mode}: {info}").format(mode=self.progress_panel.mode_var.get(),
                                                                 info=self.progress_panel.info_var.get()))
        parts.append(tr("Lebenslinie: {info}").format(info=self.lifeline_panel.info_var.get()))
        if self.practice_var.get():
            parts.append(self.practice_var.get())
        return announcer.sentences(parts)

    def _tab_name(self) -> str:
        """Name des sichtbaren Reiters, wie er angezeigt (und angesagt) wird."""
        name = self.notebook.tab("current", "text")
        if self.one_by_one_tab is not None and self.notebook.select() == str(self.one_by_one_tab):
            current = self.one_by_one_var.get()
            name += ", " + tr(ONE_BY_ONE_LABELS.get(current, current))
        return name

    def _tab_changed(self) -> None:
        """Nach dem Wechsel des Reiters: Hilfeknopf beschriften, den Fokus von einem
        unsichtbar gewordenen Element holen und die Kopfleiste nur dort in die
        Tab-Folge nehmen, wo sie gilt."""
        self._update_help_button()
        try:
            focus = self.root.focus_get()
            if focus is not None and not focus.winfo_viewable():
                self.notebook.focus_set()  # sonst löste die Leertaste den Knopf des alten Reiters aus
        except (tk.TclError, KeyError):
            pass
        self._set_header_tab_stops(self._active_mode() is not None)

    def _set_header_tab_stops(self, wanted: bool) -> None:
        """Felder und Knöpfe der Kopfleiste in die Tab-Folge nehmen oder daraus lösen
        (im Reiter Statistik gelten Lektion, Tempo und Tonhöhe nicht)."""
        if wanted == getattr(self, "_header_stops", True):
            return
        self._header_stops = wanted
        saved = self.__dict__.setdefault("_header_takefocus", {})

        def walk(widget):
            for child in widget.winfo_children():
                try:
                    if wanted:
                        if str(child) in saved:
                            child.configure(takefocus=saved.pop(str(child)))
                    elif child.winfo_class() in ("TEntry", "TSpinbox", "TButton", "TCheckbutton", "TCombobox",
                                                 "TRadiobutton", "TScale"):
                        saved.setdefault(str(child), child.cget("takefocus"))
                        child.configure(takefocus=0)
                except tk.TclError:
                    pass
                walk(child)
        walk(self.header)

    def _update_help_button(self) -> None:
        """Im Contest-Reiter sendet F1 CQ: dort heißt der Hilfeknopf ohne Kürzel."""
        button = getattr(self, "help_button", None)
        if button is None:
            return
        claimed = getattr(self._active_mode(), "claims_help_key", False)
        button.config(text=tr("Hilfe ({key})").format(key=ctrl_key("F1")) if claimed else tr("Hilfe (F1)"))

    def _announce_tab(self, _event=None) -> None:
        if self.silent_tab is not None:
            silent, self.silent_tab = self.silent_tab, None
            if silent == self.notebook.select():
                return
        hint = " " + tr("F11 liest die Übersicht vor.") if self._active_mode() is None else ""
        announcer.say(tr("Reiter {name}.").format(name=self._tab_name()) + hint)

    def zoom(self, direction: int) -> None:
        """Strg+Plus (1), Strg+Minus (−1), Strg+0 (0 = normal); angesagt, weil
        man die neue Größe sonst nur sieht."""
        current = self.font_scale_var.get()
        self.set_font_scale(theme.NORMAL_ZOOM if direction == 0 else theme.zoom_step(current, direction))
        percent = self.font_scale_var.get()
        if percent == current and direction:
            text = tr("Schriftgröße {percent} %, größte Stufe.") if direction > 0 else \
                tr("Schriftgröße {percent} %, kleinste Stufe.")
        else:
            text = tr("Schriftgröße {percent} %.")
        if audio.tone_remaining() > announcer.TONE_WAIT_MAX_S:
            return  # Die Ansage wartet nur auf kurze Töne und ersetzte sonst den laufenden Ton
        note, self.compact_note = self.compact_note, ""
        announcer.say(announcer.sentences([text.format(percent=percent), note]))

    def set_font_scale(self, percent: int) -> None:
        """Schriftgröße in Prozent setzen, begrenzt auf die Stufen in
        theme.ZOOM_STEPS (wirkt sofort)."""
        self.font_scale_var.set(min(max(percent, theme.ZOOM_STEPS[0]), theme.ZOOM_STEPS[-1]))

    def _apply_font_scale(self) -> None:
        try:
            percent = self.font_scale_var.get()
        except tk.TclError:
            return
        if percent != theme.scale():
            theme.set_scale(self.root, percent)
            if getattr(self, "daily_bar", None) is not None:
                was_compact, was_open = self.compact, self.header_open
                # Eine von Hand aufgeklappte Leiste bleibt offen, solange der Platz reicht.
                self._update_compact(header_open=was_compact and was_open)
                if not was_compact and self.compact:
                    self.compact_note = tr("Kopfleiste zugeklappt.")  # sagt zoom() mit an
            if getattr(self, "version_label", None) is not None:
                self._set_version_text()
            self._fit_window()
            self._fit_settings()
            if getattr(self, "band_settings", None) is not None:
                self.band_settings.refit()
        self.zoom_box.set(f"{theme.scale()} %")

    def _fit_window(self) -> None:
        """Nach dem Vergrößern der Schrift: Fenster so weit wachsen lassen,
        dass alles hineinpasst (höchstens bildschirmgroß, nie kleiner)."""
        root = self.root
        if root.state() != "normal":
            return  # maximiert oder minimiert: nicht anfassen
        root.update_idletasks()
        width = min(max(root.winfo_width(), root.winfo_reqwidth()), root.winfo_screenwidth() - 40)
        height = min(max(root.winfo_height(), root.winfo_reqheight()), root.winfo_screenheight() - 80)
        if (width, height) != (root.winfo_width(), root.winfo_height()):
            root.geometry(f"{width}x{height}")

    def _place_settings_hints(self, below: bool) -> None:
        """Hinweise im Einstellungsfenster neben (`below` False) oder unter
        ihre Bedienelemente; darunter ohne leere Hinweise (Sprache, Kontrast
        vor einer Änderung), die sonst eine Leerzeile hinterließen."""
        self.settings_hints_below = below
        for row, controls in self.settings_hinted:
            hints = [hint for hint in row.winfo_children() if hint is not controls]
            controls.grid(row=0, column=0, rowspan=1 if below else max(1, len(hints)), sticky="w")
            line = 0

            paragraph = theme.scaled(10)  # ein weiterer Hinweis ist ein eigener Absatz, keine Fortsetzung des ersten
            for hint in hints:
                if below and not self._hint_text(hint):
                    hint.grid_remove()
                elif below:
                    line += 1
                    hint.grid(row=line, column=0, sticky="w", padx=0, pady=(2 if line == 1 else paragraph, 0))
                else:
                    hint.grid(row=line, column=1, sticky="w", padx=(theme.scaled(8), 0), pady=(0 if line == 0 else paragraph, 0))
                    line += 1

    def _announce_settings_hints(self) -> None:
        """Die Hinweise neben oder unter den Bedienelementen des Einstellungsfensters
        mit vorlesen, sonst bleiben sie Blinden verborgen, und beim Hinrollen mit
        ins Bild holen, sonst bleiben sie Sehbehinderten verborgen."""
        def controls_in(widget):
            for child in widget.winfo_children():
                if announcer.widget_class(child) in announcer.ROLES:
                    yield child
                yield from controls_in(child)
        for row, controls in self.settings_hinted:
            hints = [hint for hint in row.winfo_children() if hint is not controls]
            for control in controls_in(controls):
                announcer.hint(control, lambda hints=hints: " ".join(
                    text for text in (self._hint_text(hint) for hint in hints) if text))
                self.settings_scroller.companion(control, hints)  # und beim Hinrollen mit ins Bild

    @staticmethod
    def _hint_text(hint) -> str:
        variable = str(hint.cget("textvariable"))
        return hint.getvar(variable) if variable else str(hint.cget("text"))

    def _fit_settings(self) -> None:
        """Einstellungsfenster so groß wie der Inhalt, aber höchstens so groß
        wie der Bildschirm: Ist es zu breit, rutschen die Hinweise unter ihre
        Zeile; ist es zu hoch, rollt der Inhalt (Knöpfe bleiben unten)."""
        window, body = self.settings_window, self.settings_body
        scroller = self.settings_scroller
        self._place_settings_hints(below=False)
        window.update_idletasks()
        max_width = window.winfo_screenwidth() - SCREEN_MARGIN_X
        need = scroller.natural_width()
        if need > max_width:
            self._place_settings_hints(below=True)
            window.update_idletasks()
            need = scroller.natural_width()
        scroller.set_min_width(need if need > max_width else 0)  # sonst rollt der Rest waagerecht
        window.update_idletasks()
        max_height = (int(window.winfo_screenheight() * SETTINGS_MAX_SCREEN_SHARE)
                      - self.settings_bottom.winfo_reqheight())
        scroller.canvas.config(width=min(need, max_width), height=min(body.winfo_reqheight(), max_height))
        window.geometry("")  # wieder die natürliche Größe, auch nach einer früheren Schriftgröße
        self.settings_scroller.keep_focus_in_view()

    def _header_parts(self):
        """Lektion, Tempo (angezeigt, gesprochen), Tonhöhe und Zeichensatz der Kopfleiste."""
        charset = self.charset_var.get().strip().upper()
        lesson = koch.lesson_of(charset)
        lesson_text = tr("eigene Zeichen") if lesson is None else tr("Koch-Lektion {n}").format(n=lesson)
        try:
            wpm, freq = self.wpm_var.get(), self.freq_var.get()
        except tk.TclError:  # Feld gerade leer getippt
            return lesson_text, "– WPM", "– WPM", "– Hz", charset
        # Mit Farnsworth beide Tempi („20/10 WPM“): Zu hören ist das effektive.
        fw = self.farnsworth_wpm()
        effective = tempo.effective(wpm, fw)
        spoken = (f"{wpm} WPM" if effective == wpm
                  else tr("{wpm} WPM, effektiv {effective}").format(wpm=wpm, effective=effective))
        return lesson_text, tempo.label(wpm, fw), spoken, f"{freq} Hz", charset

    def _header_summary(self) -> str:
        """„Koch-Lektion 3 · 20/10 WPM · 600 Hz · KMUR“ für die zugeklappte Kopfleiste."""
        lesson_text, shown, _, freq, charset = self._header_parts()
        if len(charset) > HEADER_CHARSET_CHARS:
            charset = charset[:HEADER_CHARSET_CHARS] + "…"
        return " · ".join([lesson_text, shown, freq, charset])

    def _header_spoken(self) -> str:
        lesson_text, _, spoken, freq, charset = self._header_parts()
        state = tr("aufgeklappt") if self.header_open else tr("zugeklappt")
        if koch.lesson_of(charset) is None:  # eigene Zeichen: welche, steht sonst nirgends in der Ansage
            lesson_text = f"{lesson_text}: {announcer.spell(charset)}"
        return f"{state}, {lesson_text}, {spoken}, {freq}"

    def _show_header_summary(self) -> None:
        arrow = "▾" if self.header_open else "▸"
        self.header_toggle.config(text=f"{arrow} {self._header_summary()}")

    def _update_compact(self, header_open: bool = False) -> None:
        """Kompakte Anordnung (Kopfleiste zu einer Zeile, Tagesübung ohne
        Wochenstreifen) ab COMPACT_ZOOM oder wenn die Fenster sonst höher
        würde als der Bildschirm. `header_open`: im Kompaktmodus aufgeklappt
        lassen, wenn der Platz reicht."""
        self.compact = theme.scale() >= COMPACT_ZOOM
        if not self.compact:
            # Probe: so hoch wie ausgeklappt? Ohne Kopfband: Schmuck darf nie den Kompaktmodus auslösen.
            self.banner.pack_forget()
            self.daily_bar.set_compact(False)
            self._place_header(open_=True)
            self.root.update_idletasks()
            self.compact = self.root.winfo_reqheight() > self.root.winfo_screenheight() - SCREEN_MARGIN
        self.daily_bar.set_compact(self.compact)
        open_ = header_open and self._header_fits_screen()
        self._place_header(open_=open_)
        if open_ and self.compact:
            # Auch offen muss das ganze Fenster noch auf den Bildschirm passen.
            self.root.update_idletasks()
            if self.root.winfo_reqheight() > self.root.winfo_screenheight() - SCREEN_MARGIN:
                self._place_header(open_=False)
        self._place_banner()

    def _place_banner(self) -> None:
        """Kopfband zeigen, wenn eingeschaltet, nicht im Kompaktmodus und nicht bei hohem Kontrast."""
        compact = getattr(self, "compact", False)
        wanted = self.banner_var.get() and not compact and not self.contrast_at_start
        if wanted and not self.banner.winfo_manager():
            slaves = [w for w in self.root.pack_slaves() if w is not self.banner]
            self.banner.pack(fill="x", **({"before": slaves[0]} if slaves else {}))
            if getattr(self, "daily_bar", None) is not None:
                # Das Band darf das Fenster nicht höher machen als den Bildschirm: dann lieber ohne.
                self.root.update_idletasks()
                if self.root.winfo_reqheight() > self.root.winfo_screenheight() - SCREEN_MARGIN:
                    self.banner.pack_forget()
                    wanted = False
        elif not wanted:
            self.banner.pack_forget()
        if self.contrast_at_start:
            hint = tr("bei hohem Kontrast ausgeblendet")
        elif self.banner_var.get() and not self.banner.winfo_manager():
            hint = tr("bei sehr großer Schrift oder wenig Platz ausgeblendet")
        else:
            hint = ""
        self.banner_hint_var.set(hint)

    def _header_fits_screen(self) -> bool:
        """Lässt die aufgeklappte Kopfleiste genug Bildschirmhöhe für den Reiter?"""
        self.header.update_idletasks()
        return self.header.winfo_reqheight() <= self.root.winfo_screenheight() * HEADER_MAX_SCREEN_SHARE

    def _place_header(self, open_: bool) -> None:
        """Kopfleiste offen oder zu; außerhalb des Kompaktmodus immer offen, ohne Knopf."""
        compact = self.compact
        self.header_open = open_ or not compact
        try:
            focus = self.root.focus_get()
        except KeyError:  # Fokus in einer aufgeklappten Liste (Tk kennt sie nur als Pfad)
            focus = None
        if compact:
            order = {"before": self.header} if self.header.winfo_manager() else {}
            self.header_row.pack(fill="x", padx=10, pady=(6, 0), **order)
            if self.header_open:
                if focus is self.header_settings:
                    self.header_toggle.focus_set()
                self.header_settings.pack_forget()  # offen steht der Knopf in der Leiste
            else:
                self.header_settings.pack(side="right")
        else:
            if focus in (self.header_toggle, self.header_settings):
                self.lesson_spinbox.focus_set()  # die Zeile verschwindet: aufs erste Feld der Leiste
            self.header_row.pack_forget()
        if self.header_open:
            self.header.pack(fill="x")
        else:
            if focus is not None and str(focus).startswith(str(self.header) + "."):
                self.header_toggle.focus_set()  # sonst stünde der Fokus in der unsichtbaren Leiste
            self.header.pack_forget()
        self._show_header_summary()

    def _toggle_header(self) -> None:
        self._place_header(open_=not self.header_open)
        self._make_room_for_tabs()
        announcer.say(tr("Kopfleiste aufgeklappt.") if self.header_open else tr("Kopfleiste zugeklappt."))

    def _make_room_for_tabs(self) -> None:
        """Offene Kopfleiste im Kompaktmodus: Bleibt den Reitern weniger als TABS_MIN_SCREEN_SHARE
        der Bildschirmhöhe, tritt die Tagesübungsleiste im Ruhezustand zurück, bis die
        Kopfleiste wieder zu ist (bei 200 % auf 1024×600 verschwanden sonst die Reiter)."""
        self.daily_bar.squeeze(False, before=self.notebook)
        if not (self.compact and self.header_open):
            return
        self.root.update_idletasks()
        others = sum(child.winfo_reqheight() for child in self.root.pack_slaves() if child is not self.notebook)
        room = self.root.winfo_height() - others  # was dem Notizbuch bleibt (die Höhe selbst folgt erst später)
        if room < self.root.winfo_screenheight() * TABS_MIN_SCREEN_SHARE:
            self.daily_bar.squeeze(True, before=self.notebook)

    def _toggle_more(self):
        self.more_var.set(not self.more_var.get())
        if self.more_var.get():
            announcer.say(tr("Weitere Optionen aufgeklappt."))
        else:
            active = self.extras_var.get()
            announcer.say(tr("Weitere Optionen zugeklappt.") + (" " + active if active else ""))

    def _update_more(self):
        """Weitere Optionen ein-/ausklappen; zugeklappt steht daneben, was
        davon gerade aktiv ist."""
        expanded = self.more_var.get()
        self.more_button.config(text=tr("▾ Weitere Optionen") if expanded else tr("▸ Weitere Optionen"))
        if expanded:
            self.more_frame.grid(row=3, column=0, columnspan=2, sticky="we", pady=(2, 0))
            self.extras_var.set("")
            return
        self.more_frame.grid_remove()
        active = []
        effective = self.farnsworth_wpm()
        if effective is not None:
            active.append(tr("Farnsworth {wpm}").format(wpm=effective))
        if self.weighted_var.get():
            active.append(tr("schwache bevorzugt"))
        if self.vary_var.get():
            active.append(tr("variiert"))
        if self.refresh_var.get():
            active.append(tr("Wiedereinsteiger"))
        self.extras_var.set(" · ".join(active))

    def _build_koch_row(self, parent):
        """Koch-Lektion: setzt den Zeichensatz auf die ersten Zeichen der
        Koch-Reihenfolge. Das Feld "Zeichen" bleibt frei editierbar; passt
        es zu keiner Lektion, steht dort "eigene Zeichen"."""
        ttk.Label(parent, text=tr("Koch-Lektion")).pack(side="left", padx=(0, 6))
        self.lesson_var = tk.IntVar(value=1)
        spinbox = self.lesson_spinbox = ttk.Spinbox(
            parent, from_=1, to=koch.MAX_LESSON, textvariable=self.lesson_var, width=3, command=self._apply_lesson
        )
        spinbox.pack(side="left")
        spinbox.bind("<Return>", lambda e: self._apply_lesson())
        spinbox.bind("<FocusOut>", lambda e: self._lesson_field_left())
        self.lesson_info_var = tk.StringVar(value="")
        theme.hint(parent, textvariable=self.lesson_info_var).pack(side="left", padx=(8, 4))
        # Spielt das neue Zeichen vor; bei eigenem Zeichensatz (z. B. nach
        # "Verwechslungen üben") führt er zurück zur Lektion.
        self.new_char_button = ttk.Button(parent, text=tr("▶ anhören"), command=self._lesson_button)
        self.new_char_button.pack(side="left")
        self.charset_var.trace_add("write", lambda *_: self._sync_lesson())
        self._sync_lesson()

    def show_daily_lesson(self, lesson: int) -> None:
        """Das Feld „Tagesübung ab Lektion“ auf die geltende Lektion stellen."""
        if getattr(self, "daily_lesson_var", None) is not None:
            self.daily_lesson_var.set(lesson)

    def _set_daily_lesson(self) -> None:
        try:
            lesson = self.daily_lesson_var.get()
        except tk.TclError:
            self.show_daily_lesson(self.daily.lesson_now())  # keine Zahl im Feld: es zeigt wieder, was gilt
            return
        announcer.say(self.daily.set_lesson(lesson))
        self.show_daily_lesson(self.daily.lesson_now())

    def _lesson_field_left(self):
        """Eine getippte andere Lektion gilt auch ohne Enter. Bei eigenen Zeichen im
        Feld „Zeichen“ bleibt es, wie es ist (zurück führt der Knopf neben dem Feld)."""
        current = koch.lesson_of(self.charset_var.get().strip().upper())
        try:
            typed = self.lesson_var.get()
        except tk.TclError:
            return
        if current is not None and typed != current:
            self._apply_lesson()

    def _apply_lesson(self):
        try:
            lesson = self.lesson_var.get()
        except tk.TclError:
            return
        if not 1 <= lesson <= koch.MAX_LESSON:  # das Feld zeigt, was gilt
            lesson = min(max(lesson, 1), koch.MAX_LESSON)
            self.lesson_var.set(lesson)
            announcer.say(tr("Lektion {lesson} gesetzt, {count} Zeichen.").format(
                lesson=lesson, count=len(koch.lesson_charset(lesson))))
        self.charset_var.set(koch.lesson_charset(lesson))

    def start_prosign_lessons(self):
        """Aus der Abendbilanz: oben die erste Betriebszeichen-Lektion (42)
        einstellen; die nächste wird danach wie gewohnt angeboten."""
        lesson = koch.FINAL_LESSON + 1
        self.lesson_var.set(lesson)
        self._apply_lesson()
        text = tr("Lektion {lesson} eingestellt, neu: {char}.").format(
            lesson=lesson, char=key_hint(koch.newest_char(lesson)))
        announcer.say(text)

    def _sync_lesson(self):
        """Lektion und Knopf „Neues Zeichen“ an den Zeichensatz anpassen; ein
        eigener Zeichensatz zeigt „(eigene Zeichen)“ und den Weg zurück zur
        Lektion."""
        lesson = koch.lesson_of(self.charset_var.get().strip().upper())
        if lesson is None:
            self.lesson_info_var.set(tr("(eigene Zeichen)"))
            try:
                back = self.lesson_var.get()
            except tk.TclError:
                back = 1
            self.new_char_button.config(text=tr("↩ Lektion {lesson}").format(lesson=back))
        else:
            self.lesson_var.set(lesson)
            new_char = koch.new_chars(lesson)
            if new_char:
                self.lesson_info_var.set(tr("neu: {char}").format(char=", ".join(key_hint(ch) for ch in new_char)))
            elif lesson == koch.FINAL_LESSON:
                self.lesson_info_var.set(tr("alle Zeichen · Betriebszeichen ab Lektion {next}").format(next=lesson + 1))
            else:
                self.lesson_info_var.set(tr("alle Zeichen, keins bevorzugt"))
            self.new_char_button.config(text=tr("▶ anhören"))
            if not new_char:
                self.new_char_button.config(state="disabled")
                return
        self.new_char_button.config(state="disabled" if self.running_mode else "normal")

    def _lesson_button(self):
        if koch.lesson_of(self.charset_var.get().strip().upper()) is None:
            self._apply_lesson()
        else:
            self.play_new_char()

    def play_new_char(self, chars: str = ""):
        """Das neueste Zeichen der Lektion dreimal vorspielen; mit `chars` diese
        Zeichen nacheinander, jedes dreimal (Lektion 1 bringt zwei)."""
        if not chars:
            lesson = koch.lesson_of(self.charset_var.get().strip().upper())
            if lesson is None:
                return
            chars = koch.new_chars(lesson)
        if not chars:
            return
        text = " ".join(" ".join([ch] * 3) for ch in chars)
        try:
            wpm, freq = self.wpm_var.get(), self.freq_var.get()
        except tk.TclError:
            wpm, freq = koch.RECOMMENDED_WPM, 600
        try:
            audio.play(build_text(text, wpm, freq, self.farnsworth_wpm()))
        except audio.AudioError as exc:
            dialog.showwarning(tr("Tonausgabe"), str(exc))

    def _set_koch_tempo(self):
        self.wpm_var.set(koch.RECOMMENDED_WPM)
        self.farnsworth_wpm_var.set(koch.RECOMMENDED_EFFECTIVE_WPM)
        self.farnsworth_enabled_var.set(True)

    def _offer_next_lesson(self, mode):
        """Nach einem Durchgang: bei mindestens 90 % in einer Koch-Lektion
        das nächste Zeichen anbieten."""
        result = getattr(mode, "koch_result", None)
        if result is None:
            return
        mode.koch_result = None
        charset, correct, total = result
        if not koch.can_advance(charset, correct, total):
            return
        lesson = koch.lesson_of(charset)
        new_char = koch.newest_char(lesson + 1)
        text = tr("Lektion {lesson} geschafft: {correct} von {total} Zeichen richtig ({share:.0%}).").format(
            lesson=lesson, correct=correct, total=total, share=correct / total) + "\n\n"
        if new_char:
            text += tr("Mit Lektion {next} weitermachen? Neu dazu kommt „{char}“.").format(
                next=lesson + 1, char=key_hint(new_char))
        else:
            text += tr("Du kennst jetzt alle Zeichen. Mit der Abschlusslektion {next} weitermachen? Dort ist "
                       "kein Zeichen mehr neu, alle kommen gleichmäßig (schwache weiter öfter). Die "
                       "Betriebszeichen AR, KN, SK und BK kannst du danach in den Lektionen {first}–{last} "
                       "dazunehmen.").format(next=lesson + 1, first=koch.FINAL_LESSON + 1, last=koch.MAX_LESSON)
        try:
            wpm = self.wpm_var.get()
        except tk.TclError:
            wpm = koch.RECOMMENDED_WPM
        if wpm < koch.SLOW_CHAR_WPM:
            # So langsame Zeichen lassen sich mitzählen statt als Klangbild
            # erkennen; darauf hinweisen.
            text += "\n\n" + tr(
                "Hinweis: Die Zeichen kamen mit {wpm} WPM, so langsam lassen sie sich mitzählen. Besser mit "
                "Koch-Tempo {rec}/{eff} weiterüben, damit sich das Klangbild einprägt. Für das Koch-Diplom "
                "zählen Läufe erst ab {min} WPM Zeichentempo.").format(
                wpm=wpm, rec=koch.RECOMMENDED_WPM, eff=koch.RECOMMENDED_EFFECTIVE_WPM, min=koch.SLOW_CHAR_WPM)
        if dialog.askyesno(tr("Nächste Koch-Lektion"), text):
            self.charset_var.set(koch.lesson_charset(lesson + 1))
            self.play_new_char()

    def _offer_groups(self, mode):
        """Nach einem Einzelzeichen-Durchgang mit Zeitlimit und mindestens
        90 %: vorschlagen, im Reiter Gruppen weiterzuüben. Einzelzeichen
        allein reichen nicht, im Funkbetrieb kommen die Zeichen ohne Pause
        hintereinander. Je Lektion nur einmal pro Programmstart."""
        result = getattr(mode, "groups_result", None)
        if result is None:
            return
        mode.groups_result = None
        charset, correct, total = result
        lesson = koch.lesson_of(charset)
        if lesson is None or lesson in self.groups_offered or not koch.passed(correct, total):
            return
        self.groups_offered.add(lesson)
        if dialog.askyesno(
            tr("Weiter mit Gruppen"),
            tr("Die Zeichen von Lektion {lesson} sitzen: {correct} von {total} richtig ({share:.0%}), "
               "mit Zeitlimit.\n\n"
               "Bei den Gruppen (Reiter Einzeln) hörst du mehrere Zeichen direkt hintereinander, wie im Funkbetrieb, "
               "und tippst sie dann. "
               "Dort wird dir auch die nächste Lektion angeboten.\n\n"
               "Zu den Gruppen wechseln?").format(lesson=lesson, correct=correct, total=total,
                                                     share=correct / total),
        ):
            self.show_mode("Gruppen")

    def _build_footer(self):
        # Vor dem Notebook gepackt, damit es bei kleinem Fenster nicht verdrängt wird.
        """Fußzeile: Übungszeit heute, Hinweis auf Updates, Version und Autor,
        Knopf Hilfe."""
        # Canvas mit Verlauf; die Elemente sind hineingepackt und liegen mit ihrer Mittelfarbe (BAND) darauf.
        footer = self.footer = tk.Canvas(self.root, highlightthickness=0, bd=0, takefocus=0)
        footer.bind("<Configure>", lambda _e: paint_gradient(footer, theme.BAND_TOP, theme.BAND_BOTTOM))
        footer.pack(side="bottom", fill="x")
        self.practice_var = tk.StringVar(value="")
        ttk.Label(footer, textvariable=self.practice_var, style="Band.TLabel").pack(side="left", padx=(10, 0), pady=4)
        self.update_var = tk.StringVar(value="")  # Updateprüfung beim Start
        update_box = ttk.Frame(footer, style="Band.TFrame")
        update_box.pack(side="left", padx=(12, 0), pady=4)
        ttk.Label(update_box, textvariable=self.update_var, style="BandFooter.TLabel", wraplength=420).pack(side="left")
        # Erst sichtbar, wenn ein neueres Release da ist: holt das Update-Fenster wieder.
        self.update_button = ttk.Button(update_box, text=tr("Aktualisieren …"), style="Band.TButton",
                                        command=self.offer_update)
        self.help_button = ttk.Button(footer, text=tr("Hilfe (F1)"), style="Band.TButton", command=self.open_help)
        # Vor dem Update-Block gepackt, damit eine lange Meldung „Hilfe“ nie verdrängt (Tab-Reihenfolge bleibt).
        self.help_button.pack(side="right", padx=(8, 10), pady=4, before=update_box)
        self.version_label = ttk.Label(footer, style="BandFooter.TLabel")
        self.version_label.pack(side="right", pady=4)
        self._set_version_text()
        ttk.Separator(self.root).pack(side="bottom", fill="x", padx=10)
        self.practice_started = None  # time.monotonic() beim Start eines Durchgangs (Ruhezustand zählt nicht mit)
        self.practice_tick_id = None
        self.daily_goal_var.trace_add("write", lambda *_: self._update_practice())
        self._update_practice()

    def _set_version_text(self) -> None:
        """Version und Autor; ab COMPACT_ZOOM kürzer, sonst schneidet die
        Fußzeile auf 1024 Pixel Breite ab."""
        text = (tr("Morsetrainer {version} · {author} · 73!") if theme.scale() >= COMPACT_ZOOM
                else tr("Morsetrainer {version} · entwickelt von {author} · 73!"))
        self.version_label.config(text=text.format(version=__version__, author=__author__))

    def daily_goal_minutes(self) -> int:
        """Tagesziel in Minuten aus dem Reiter Statistik (0 bei ungültigem Feld)."""
        try:
            return max(self.daily_goal_var.get(), 0)
        except tk.TclError:
            return 0

    def _update_practice(self):
        """Fußzeile: heutige Übungszeit und Tagesziel; dazu der
        Wochenstreifen (frei geübte Tage). Ein laufender Durchgang zählt
        schon mit."""
        data = practice.load()
        today = date.today()
        if self.practice_started is not None:
            data[today.isoformat()] = practice.seconds_on(data, today) + time.monotonic() - self.practice_started
        minutes = int(practice.seconds_on(data, today) // 60)
        goal = self.daily_goal_minutes()
        if goal:
            text = tr("Heute {minutes} von {goal} Min").format(minutes=minutes, goal=goal)
            if minutes >= goal:
                text += " ✓"
        else:
            text = tr("Heute {minutes} Min").format(minutes=minutes)
        self.practice_var.set(text)
        if hasattr(self, "daily"):  # beim Aufbau der Fußzeile gibt es die Leiste noch nicht
            self.daily.refresh_week(data)

    def _practice_tick(self):
        try:
            self._update_practice()
        finally:
            self.practice_tick_id = self.root.after(PRACTICE_TICK_MS, self._practice_tick)

    def _record_practice(self):
        if self.practice_tick_id is not None:
            self.root.after_cancel(self.practice_tick_id)
            self.practice_tick_id = None
        if self.practice_started is not None:
            practice.add(time.monotonic() - self.practice_started)
            self.practice_started = None

    def _shared_vars(self) -> dict:
        """Gemeinsame Einstellungen: Schlüssel -> (Variable, erlaubter Bereich
        für Zahlen oder None)."""
        return {
            "charset": (self.charset_var, None),
            "wpm": (self.wpm_var, (5, 40)),
            "freq": (self.freq_var, (300, 1000)),
            "farnsworth_enabled": (self.farnsworth_enabled_var, None),
            "farnsworth_wpm": (self.farnsworth_wpm_var, (3, 39)),
            "weighted": (self.weighted_var, None),
            "vary": (self.vary_var, None),
            "refresh": (self.refresh_var, None),
            "daily_goal": (self.daily_goal_var, (0, 240)),
            "daily_relaxed": (self.daily_relaxed_var, None),
            "daily_qso": (self.daily_qso_var, None),
            "more_options": (self.more_var, None),
            "station_call": (self.station_call_var, None),
            "station_name": (self.station_name_var, None),
            "station_locator": (self.station_locator_var, None),
            "font_scale": (self.font_scale_var, (theme.ZOOM_STEPS[0], theme.ZOOM_STEPS[-1])),
            "announce": (self.announcer.var, None),
            "announce_rate": (self.announcer.rate_var, (VOICE_RATE_STEPS[0], VOICE_RATE_STEPS[-1])),
            "announce_volume": (self.announcer.volume_var, (VOICE_VOLUME_STEPS[0], VOICE_VOLUME_STEPS[-1])),
            "contrast": (self.contrast_var, None),
            "dark": (self.dark_var, None),
            "banner": (self.banner_var, None),
            "auto_backup": (self.auto_backup_var, None),
        }

    def _shared_settings(self) -> dict:
        saved = self.saved_state.get("shared")
        settings = dict(saved) if isinstance(saved, dict) else {}
        for key, (var, _) in self._shared_vars().items():
            try:
                settings[key] = var.get()
            except tk.TclError:
                pass  # Feld gerade leer/ungültig: zuletzt gespeicherten Wert behalten
        settings["band"] = self.band_settings.settings()
        return settings

    def _restore_shared_settings(self) -> None:
        """Unbekannte, falsch typisierte oder außerhalb des Bereichs liegende
        Werte werden ignoriert, dann bleibt der Standardwert."""
        saved = self.saved_state.get("shared")
        if not isinstance(saved, dict):
            saved = {}
        if not self.band_settings.restore(saved.get("band")):
            self._migrate_band_settings()
        self.band_summary_var.set(self.band_settings.summary())
        for key, (var, limits) in self._shared_vars().items():
            value = saved.get(key)
            if isinstance(var, tk.BooleanVar):
                if isinstance(value, bool):
                    var.set(value)
            elif isinstance(var, tk.IntVar):
                if isinstance(value, int) and not isinstance(value, bool) and limits[0] <= value <= limits[1]:
                    var.set(value)
            elif isinstance(value, str) and value.strip():
                var.set(value)

    def _migrate_band_settings(self) -> None:
        """Übernimmt Bandbedingungen aus alten Einstellungsdateien, in denen
        jeder Reiter eigene hatte (QSO und Contest je Störung, die übrigen
        eine Stufe, Gruppen, Wörter und Rufzeichen dazu eine Lautstärke).
        Die erste eingeschaltete Einstellung wird die zentrale."""
        if not any(self.band_settings.restore_panel(self._saved_mode_settings(title).get("band"))
                   for title in ("QSO", "Contest")):
            for title in ("Gruppen", "Wörter", "Rufzeichen", "Kontinuierlich", "Netzwerk"):
                preset = self._saved_mode_settings(title).get("band")
                if storage.is_key(preset, band.PRESETS):
                    self.band_settings.set_preset(preset, notify=False)
                    break
        for title in ("Gruppen", "Wörter", "Rufzeichen"):
            data = self._saved_mode_settings(title)
            gain = data.get("band_gain")
            if storage.is_key(data.get("band"), band.PRESETS) and isinstance(gain, int) and not isinstance(gain, bool):
                spec = self.band_settings.spec()
                self.band_settings.restore({**spec, "gain": gain / 100})
                break

    def farnsworth_wpm(self):
        """Effektive Farnsworth-Geschwindigkeit, oder None wenn aus bzw.
        nicht langsamer als die Zeichengeschwindigkeit (dann normales Timing)."""
        if not self.farnsworth_enabled_var.get():
            return None
        try:
            effective, wpm = self.farnsworth_wpm_var.get(), self.wpm_var.get()
        except tk.TclError:
            return None
        return effective if 0 < effective < wpm else None

    def adjust_tempo(self, delta: int):
        """Gemeinsames Tempo um `delta` WPM effektiv ändern (core/tempo.py);
        gibt (vorher, nachher) als Text zurück oder None bei ungültigen Feldern."""
        try:
            wpm = self.wpm_var.get()
        except tk.TclError:
            return None
        fw = self.farnsworth_wpm()
        limits = self._shared_vars()["wpm"][1]
        new_wpm, new_fw = tempo.step(wpm, fw, delta, limits)
        self.wpm_var.set(new_wpm)
        if new_fw is None:
            self.farnsworth_enabled_var.set(False)
        else:
            self.farnsworth_wpm_var.set(new_fw)
            self.farnsworth_enabled_var.set(True)
        return tempo.label(wpm, fw), tempo.label(new_wpm, new_fw)

    def _build_all_time_tab(self):
        """Eigener Reiter hinter den Trainingsmodi; ist kein Modus, Tasten
        werden dort nicht ausgewertet (siehe _active_mode)."""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=tr("Statistik"))
        self.stats_tab = str(tab)
        scroller = ScrollableFrame(tab)
        frame = scroller.inner
        jump_bar = ttk.Frame(frame)
        jump_bar.pack(fill="x", padx=10, pady=(5, 0))
        self.all_time_panel = StatsPanel(
            frame, title=tr("Gesamtstatistik (alle Durchgänge)"), tree_height=12, show_save_label=False,
            compare=True)

        # Wochenstreifen auch hier: Bei großer Schrift zeigt ihn die Leiste der
        # Tagesübung nicht.
        week_box = theme.card(frame, tr("Diese Woche"))
        self.week_strip = WeekStrip(week_box)
        self.week_strip.pack(anchor="w", pady=(2, 0))
        self.week_goal_var = tk.StringVar(value="")
        ttk.Label(week_box, textvariable=self.week_goal_var, font=theme.HEADING).pack(anchor="w", pady=(2, 0))
        theme.hint(week_box, text=week_legend(), wrap=560).pack(anchor="w", pady=(2, 4))

        self.awards_panel = AwardsPanel(frame, on_show=lambda seal: self._show_diplomas([seal], tr("Diplom")),
                                        station=lambda: (self.station_call(), self.station_name_var.get().strip()))
        awards_card = frame.winfo_children()[-1]  # jedes Panel baut seine Karte zuletzt in den Rahmen
        self.lifeline_panel = LifelinePanel(frame)
        lifeline_card = frame.winfo_children()[-1]

        review_box = theme.card(frame, tr("Wiederholung über Tage (Lernkartei)"))
        self.review_var = tk.StringVar(value="")
        ttk.Label(review_box, textvariable=self.review_var, justify="left", wraplength=520).pack(anchor="w", pady=4)
        # Welche Zeichen in welchem Fach liegen, ein Fach je Zeile.
        self.boxes_var = tk.StringVar(value="")
        ttk.Label(review_box, textvariable=self.boxes_var, font=theme.MONO, justify="left").pack(
            anchor="w", pady=(0, 6))
        theme.hint(
            review_box, wrap=520,
            text=tr("Sicher und flüssig erkannte Zeichen kommen nach 1, 2, 4, 8, 16 und 32 Tagen wieder, "
                    "unsichere schon am nächsten Tag. Mit „schwache bevorzugt“ kommen fällige Zeichen öfter "
                    "dran. Hochgestuft wird nur aus Zufallszeichen (Zeichen und Gruppen im Reiter Einzeln, Am Stück, Netzwerk) ab 8 verschiedenen Zeichen, "
                    "entschieden ab 20 Versuchen, auch über mehrere Tage gesammelt; hoch geht es nur, wenn auch "
                    "8 Versuche ab dem Termin zu 85 % sitzen; zwischen 70 und 85 % bleibt "
                    "ein Zeichen, wo es ist. Rufzeichen und Wörter zählen nicht."),
        ).pack(anchor="w", pady=(0, 6))
        self.review_button = ttk.Button(review_box, text=tr("Fällige gezielt üben"), command=self._drill_due)
        self.review_button.pack(anchor="w")

        confusion_box = theme.card(frame, tr("Häufigste Verwechslungen (letzte {days} Tage)").format(days=stats.RECENT_DAYS))
        self.confusion_var = tk.StringVar(value="")
        ttk.Label(confusion_box, textvariable=self.confusion_var, font=theme.MONO, justify="left").pack(
            anchor="w", pady=4
        )
        theme.hint(
            confusion_box, wrap=520,
            text=tr("Gesendet → getippt. Paare, die in beide Richtungen auftauchen (↔), sind "
                    "typische Klangverwandte – am besten gezielt zusammen üben."),
        ).pack(anchor="w", pady=(0, 6))
        self.confusion_button = ttk.Button(
            confusion_box, text=tr("Die {n} häufigsten gezielt üben").format(n=CONFUSION_PAIRS), command=self._drill_confusions
        )
        self.confusion_button.pack(anchor="w")
        self.insights_panel = InsightsPanel(frame, on_drill=self._start_drill)
        self.progress_panel = ProgressPanel(frame)
        progress_card = frame.winfo_children()[-1]

        ttk.Button(frame, text=tr("Gesamtstatistik zurücksetzen"), command=self._reset_all_time).pack(
            anchor="e", padx=10, pady=(4, 10)
        )
        # Sprungzeile: Der Reiter ist mehrere Bildschirmseiten lang.
        sections = ((tr("Woche"), week_box), (tr("Diplome"), awards_card), (tr("Lebenslinie"), lifeline_card),
                    (tr("Lernkartei"), review_box), (tr("Verwechslungen"), confusion_box),
                    (tr("Auswertungen"), self.insights_panel.card), (tr("Fortschritt"), progress_card))
        ttk.Label(jump_bar, text=tr("Springe zu:")).grid(row=0, column=0, sticky="w", padx=(0, 6))
        for column in (1, 2, 3):
            jump_bar.columnconfigure(column, uniform="jump", weight=1)  # alle Knöpfe gleich breit
        jump_buttons = []
        # Auch unten einen Rücksprung, wo der Abschnitt höher ist als der sichtbare Rollbereich (bei 100 %
        # Schrift: Diplome, Lebenslinie, Fortschritt); kurze Abschnitte haben ihn nur oben.
        tall = (awards_card, lifeline_card, progress_card)
        for index, (name, card) in enumerate(sections):
            button = ttk.Button(jump_bar, text=name, command=lambda target=card, label=name: self._jump_to(
                scroller, target, tr("Abschnitt {name}.").format(name=label)))
            button.grid(row=index // 3, column=index % 3 + 1, sticky="ew", padx=(0, 4), pady=1)
            jump_buttons.append(button)
            first = card.pack_slaves()
            for at_top in (True, False) if card in tall else (True,):
                back = ttk.Button(card, text=tr("▲ Nach oben"), command=lambda: self._jump_to(
                    scroller, jump_bar, tr("Sprungzeile."), jump_buttons[0]))
                if at_top:  # oben, rechts: sonst müsste man erst durch den langen Abschnitt rollen
                    back.pack(anchor="e", pady=(0, 4), **({"before": first[0]} if first else {}))
                else:
                    back.pack(anchor="e", pady=(4, 0))
                self.back_buttons.add(str(back))
                announcer.name(back, tr("Nach oben zur Sprungzeile"))

    def _jump_to(self, scroller, target, spoken: str, focus=None) -> None:
        """Statistik: `target` an den oberen Rand rollen, den Fokus in den Abschnitt
        setzen (sonst bliebe er auf dem Knopf, außer Sicht, und die nächste Tab-Taste
        rollte zurück) und den Abschnitt ansagen."""
        if focus is None:  # der Rücksprungknopf oben im Abschnitt ist nicht das Ziel des Sprungs
            focus = next((w for w in _focusable(target) if str(w) not in self.back_buttons), None)
        if focus is not None:
            focus.focus_set()
        scroller.canvas.update_idletasks()
        scroller.show_top(target)
        announcer.say(spoken)

    # --- Rufzeichen und Name ---------------------------------------------------------
    def _station_name(self) -> str:
        """Vorgabe für den Netzwerk-Reiter: der Name, sonst das Rufzeichen."""
        return self.station_name_var.get().strip() or self.station_call()

    def _pitch_or_none(self):
        """Tonhöhe der Kopfleiste, None bei ungültiger Eingabe."""
        try:
            return self.freq_var.get()
        except tk.TclError:
            return None

    def _apply_locator(self):
        """Locator an die Rufzeichenwahl weitergeben; ein ungültiger wird
        im Hinweis genannt, dann zählt das Land des Rufzeichens."""
        locator = self.station_locator_var.get()
        if qso_text.set_station_locator(locator):
            self.locator_hint_var.set(tr("Maidenhead, z. B. JO41: bestimmt, woher die erzeugten Stationen kommen")
                                      if not locator.strip() else
                                      tr("Locator gilt: die erzeugten Stationen kommen aus deiner Weltgegend"))
        else:
            self.locator_hint_var.set(tr("Kein gültiger Locator (4 oder 6 Zeichen, z. B. JO41); es zählt das "
                                         "Land des Rufzeichens"))

    def station_call(self) -> str:
        """Eigenes Rufzeichen aus den Einstellungen, in Großbuchstaben (leer, wenn
        keins eingetragen ist)."""
        return self.station_call_var.get().strip().upper()

    def _follow_station(self):
        """Rufzeichen im Contest und Name im Netzwerk sind eigene Felder (ein
        Contest-Rufzeichen kann anders lauten) mit den zentralen Werten als
        Vorgabe: Sie ziehen mit, solange sie leer sind oder noch den
        vorigen zentralen Wert zeigen.

        Fehlen die zentralen Werte in den gespeicherten Einstellungen, werden
        sie aus den beiden Feldern übernommen – außer dem Platzhalter
        OLD_CONTEST_PLACEHOLDER_CALL."""
        contest = self.modes[self.mode_titles.index("Contest")].my_call_var
        network = self.modes[self.mode_titles.index("Netzwerk")].name_var
        shared = self.saved_state.get("shared")
        shared = shared if isinstance(shared, dict) else {}
        if "station_call" not in shared:
            call = contest.get().strip().upper()
            if call == OLD_CONTEST_PLACEHOLDER_CALL:
                contest.set("")
            else:
                self.station_call_var.set(call)
        if "station_name" not in shared:
            self.station_name_var.set(network.get().strip())

        def follow(field, central):
            last = [central()]

            def refill(*_):
                value = central()
                if field.get().strip().upper() in ("", last[0].upper()):
                    field.set(value)
                last[0] = value
            if not field.get().strip():
                field.set(last[0])
            return refill

        contest_follow = follow(contest, self.station_call)
        network_follow = follow(network, self._station_name)
        self.station_call_var.trace_add("write", contest_follow)
        self.station_call_var.trace_add("write", lambda *_: qso_text.set_station_call(self.station_call()))
        qso_text.set_station_call(self.station_call())
        self.station_call_var.trace_add("write", network_follow)
        self.station_name_var.trace_add("write", network_follow)

    # --- Diplome ---------------------------------------------------------------------
    def _check_awards(self):
        """Neue Siegel eintragen und für das Diplom-Fenster vormerken;
        Rückgabe wie awards.check(): Zahl der nachgetragenen Diplome beim
        allerersten Mal, sonst None."""
        statuses = awards.evaluate()  # einmal für Siegel und Übersicht
        new, seeded = awards.check(statuses=statuses)
        today = date.today()
        self.pending_seals += [(key, level, today) for key, level in new]
        self.awards_panel.refresh(awards.overview(statuses=statuses))
        self.lifeline_panel.refresh()
        return seeded

    def _warn_if_database_too_new(self):
        """Ging beim Öffnen der Daten etwas schief (neuere Version, gescheiterte
        Migration, beiseitegelegte Datei), ist die Statistik leer: das einmal
        beim Start sagen, auch bei ausgeschalteter Ansage. Beim allerersten
        Start folgt danach die Begrüßung, das Update-Angebot wartet."""
        kind = db.problem()
        if kind:
            self.start_notice_open = True
            try:
                dialog.showwarning(tr(DATABASE_PROBLEM_TITLES[kind]), tr(DATABASE_PROBLEMS[kind]),
                                   parent=self.root, always_speak=True)
            finally:
                self.start_notice_open = False
        reason = self._auto_backup_failure()
        if reason:
            self.start_notice_open = True
            try:
                dialog.showwarning(tr("Automatische Sicherung gescheitert"), tr(
                    "Die automatische Sicherung beim letzten Beenden ist nicht gelungen: {error}. Bitte "
                    "prüfe den Platz im Datenordner oder sichere von Hand: Einstellungen, Daten, Sichern.")
                    .format(error=reason), parent=self.root, always_speak=True)
            finally:
                self.start_notice_open = False
        ahead = stats.clock_ahead()
        if ahead:
            self.start_notice_open = True
            try:
                dialog.showwarning(tr("Uhr geht vor"), tr(
                    "Die letzte gespeicherte Übung beginnt am {date}, also in der Zukunft. Entweder geht die "
                    "Uhr dieses Rechners falsch oder ging es bei einer früheren Übung. Bitte stelle die Uhr "
                    "richtig. Tagesziel, Wochenstreifen und Diplome rechnen mit dem Datum der Übung.")
                    .format(date=ahead.strftime("%d.%m.%Y")), parent=self.root, always_speak=True)
            finally:
                self.start_notice_open = False
        if self.first_start:
            self._greet_first_start()

    def _auto_backup_failure(self):
        """Grund der gescheiterten automatischen Sicherung vom letzten Beenden,
        sonst None (auch, wenn sie abgeschaltet ist)."""
        return backup.auto_backup_failure(stats.STATS_DIR.parent) if self.auto_backup_var.get() else None

    def _check_awards_at_start(self):
        """Beim allerersten Start still nachtragen, mit einem Hinweis."""
        if self.start_notice_open:
            self.root.after(UPDATE_POLL_MS, self._check_awards_at_start)  # erst nach dem Hinweis
            return
        if self.running_mode:
            return  # nach der Übung prüft _handle_mode_stop
        seeded = self._check_awards()
        if seeded:
            dialog.showinfo(tr("Diplome"), tr(
                "Aus deinem bisherigen Üben wurden {n} Diplome nachgetragen. Du findest sie im Reiter "
                "Statistik unter „Diplome“ und kannst sie dort ansehen und drucken.").format(n=seeded))
        else:
            self.show_pending_seals()

    def show_pending_seals(self):
        """Zeigt vorgemerkte neue Siegel im Diplom-Fenster, sobald keine Übung
        mehr läuft."""
        if self.pending_seals and not self.running_mode:
            seals, self.pending_seals = self.pending_seals, []
            self._show_diplomas(seals)

    def _show_diplomas(self, seals, title=None):
        if self.diploma_window is not None and self.diploma_window.window is not None:
            self.diploma_window.close()
        self.diploma_window = DiplomaWindow(self.root, seals, self.station_call_var, self.station_name_var,
                                            title)

    def _refresh_all_time(self, with_awards=True):
        """Reiter Statistik neu füllen; ohne `with_awards` bleiben Diplome und
        Lebenslinie für ein gleich folgendes _check_awards() liegen."""
        data = stats.load_all_time()
        boxes = review.by_box()
        self.all_time_panel.refresh(stats.all_time_summary(data), stats.all_time_char_rows(data),
                                    stats.period_comparison(), safe="".join(boxes[SAFE_FROM_BOX:]))
        self.confusion_var.set(self._confusion_text(stats.recent_char_data()))
        self.insights_panel.refresh()
        days, stars = self._week()
        self.week_strip.show(days)
        self.week_goal_var.set(week_goal_text(stars))
        review_data = review.load()
        self.review_var.set(self._review_text(review_data))
        self.boxes_var.set(self._boxes_text(review_data))
        self.progress_panel.refresh()
        if with_awards:
            self.awards_panel.refresh()
            self.lifeline_panel.refresh()

    def _week(self):
        """Wochenstreifen und Sterne der laufenden Woche (core/week.py)."""
        state, today = daily.load(), date.today()
        return (week.strip(state, practice.load(), self.daily_goal_minutes() * 60, today),
                week.stars_in_week(state, today))

    @staticmethod
    def _review_text(data: dict, today=None) -> str:
        """Zeile der Lernkartei im Reiter Statistik: heute fällige Zeichen, sonst
        wann die nächsten kommen."""
        due = review.due_chars(data, today)
        if due:
            return tr("Heute fällig ({n}): ").format(n=len(due)) + " ".join(display_text(ch) for ch in due)
        upcoming = review.next_due(data, today)
        if upcoming is None:
            return tr("Noch nichts in der Lernkartei – sie füllt sich mit jedem Durchgang.")
        day, chars = upcoming
        if day == (today or date.today()) + timedelta(days=1):
            when = tr("morgen")
        else:
            when = tr("am {date}").format(date=day.strftime(tr("%d.%m.")))
        return tr("Heute ist nichts fällig. Als Nächstes {when}: ").format(when=when) + " ".join(display_text(ch) for ch in chars)

    @staticmethod
    def _box_label(index: int) -> str:
        """„Fach 1 · jeden Tag“, „Fach 3 · alle 4 Tage“."""
        days = review.INTERVALS[index]
        every = tr("jeden Tag") if days == 1 else tr("alle {days} Tage").format(days=days)
        return tr("Fach {n}").format(n=index + 1) + " · " + every

    @classmethod
    def _boxes_text(cls, data: dict) -> str:
        """Die Fächer der Lernkartei mit ihren Zeichen, ein Fach je Zeile
        („–“ für ein leeres Fach); leer, solange nichts in der Kartei liegt."""
        boxes = review.by_box(data)
        if not any(boxes):
            return ""
        labels = [cls._box_label(index) for index in range(len(boxes))]
        width = max(len(label) for label in labels)
        lines = []
        for label, chars in zip(labels, boxes):
            # Volle Fächer umbrechen, damit die Zeile ins Fenster passt.
            chunks = [chars[i:i + BOX_CHARS_PER_LINE] for i in range(0, len(chars), BOX_CHARS_PER_LINE)] or [""]
            for number, chunk in enumerate(chunks):
                head = label.ljust(width) if number == 0 else " " * width
                lines.append(f"{head}  " + (" ".join(display_text(ch) for ch in chunk) or "–"))
        return "\n".join(lines)

    def _drill_due(self):
        """Fällige Zeichen gezielt: stark gewichtet unter dem ganzen
        Zeichensatz (bei nur zwei, drei Zeichen wäre Raten zu leicht), in
        den Einzelzeichen. Die Gewichtung wird dafür eingeschaltet. Fehlende
        fällige Zeichen kommen nur für diesen Durchgang dazu; danach gilt
        wieder der Zeichensatz der Lektion."""
        due = review.due_chars()
        if not due:
            self.review_var.set(self._review_text(review.load()))
            return
        charset = self.charset_var.get()
        if self.drill_restore is not None and charset == self.drill_restore[1]:
            # Zweimal gedrückt: vom Zeichensatz vor dem ersten Druck ausgehen.
            charset = self.drill_restore[0]
        extended = charset.upper() + "".join(ch for ch in due if ch not in charset.upper())
        self.drill_restore = (charset, extended) if extended != charset else None
        self.charset_var.set(extended)
        review.focus = set(due)
        self.weighted_var.set(True)
        self.show_mode("Einzelzeichen")

    @staticmethod
    def _confusion_text(data: dict) -> str:
        pairs = stats.top_confusions(data, min_count=stats.MIN_CONFUSION_COUNT)
        if not pairs:
            if stats.top_confusions(data, limit=1):
                return tr("Bisher nur einzelne Verwechslungen – noch kein Muster.")
            return tr("Keine Verwechslungen in den letzten {days} Tagen.").format(days=stats.RECENT_DAYS)
        seen = {(sent, typed) for sent, typed, _, _ in pairs}
        lines = []
        for sent, typed, count, share in pairs:
            arrow = "↔" if (typed, sent) in seen else "→"
            plausible = sounds_similar(sent, typed)
            shown_sent, shown_typed = display_text(sent), display_text(typed)
            line = tr("{sent} {arrow} {typed}   {count:>3}×   ({share:.0%} der {sent})").format(
                sent=shown_sent, arrow=arrow, typed=shown_typed, count=count, share=share)
            lines.append(line if plausible else line + tr("   klingt verschieden: Tippfehler?"))
        return "\n".join(lines)

    @staticmethod
    def confusion_charset(data: dict, sent=None) -> str:
        """Zeichen der häufigsten Verwechslungspaare aus `data`, in
        Reihenfolge. Nur Paare, die mindestens MIN_CONFUSION_COUNT mal vorkamen
        (ein einzelner Fehler ist noch kein Muster), klanglich verwechselbar
        sind (kein Tippfehler) und deren getipptes Zeichen schon einmal
        gesendet wurde (`sent`, Standard `data`): ein Vertipper wie „(“
        statt „/“ (Umschalttaste) soll nicht in den Übungs-Zeichensatz."""
        sent = data if sent is None else sent
        chars = []
        pairs = [p for p in stats.top_confusions(data, limit=None, min_count=stats.MIN_CONFUSION_COUNT,
                                                 similar_only=True) if p[1] in sent]
        for sent, typed, _, _ in pairs[:CONFUSION_PAIRS]:
            for ch in (sent, typed):
                if ch not in chars:
                    chars.append(ch)
        return "".join(chars)

    def _drill_confusions(self):
        """Setzt den Zeichensatz auf die verwechselten Zeichen und wechselt zu
        den Einzelzeichen: ähnlich klingende Zeichen direkt gegeneinander. Die
        Gewichtung wird dafür eingeschaltet; nach dem Durchgang gilt wieder der
        Zeichensatz davor."""
        self._start_drill(self.confusion_charset(stats.recent_char_data(), stats.load_all_time()),
                          tr("Noch zu wenige Verwechslungen zum gezielten Üben."))

    def _start_drill(self, chars: str, too_few: str):
        """Übung mit genau diesen Zeichen: Zeichensatz setzen, Gewichtung an, zu den
        Einzelzeichen wechseln und ansagen, was gilt. Bei weniger als zwei Zeichen
        steht `too_few` in der Zeile unter den Verwechslungen und wird angesagt."""
        if len(chars) < 2:
            self.confusion_var.set(too_few)
            announcer.say(too_few)
            return
        before = self.charset_var.get()
        if self.drill_restore is not None and before == self.drill_restore[1]:
            before = self.drill_restore[0]  # zweimal gedrückt: vom Zeichensatz davor ausgehen
        filler = self._drill_filler(chars, before)
        shown = chars + filler
        self.drill_restore = (before, shown) if shown != before else None
        self.charset_var.set(shown)
        review.focus = set(chars) if filler else set()
        self.weighted_var.set(True)
        self.show_mode("Einzelzeichen")
        spelled = ", ".join(announcer.spell(ch) for ch in chars)
        if filler:
            announcer.say(tr("Übung mit {chars}, dazu {filler} zum Auseinanderhalten, Gewichtung an.").format(
                chars=spelled, filler=", ".join(announcer.spell(ch) for ch in filler)))
        else:
            announcer.say(tr("Übung mit {chars}, Gewichtung an.").format(chars=spelled))

    @staticmethod
    def _drill_filler(chars: str, base: str) -> str:
        """Zeichen aus dem Zeichensatz `base`, mit denen eine Übung mit wenigen
        Zeichen auf RETRY_EXCLUDE_MIN aufgefüllt wird: bei 2 bis 4 Zeichen wäre jede
        Antwort ein Raten, und falsche Zeichen kämen nicht mit Abstand wieder.
        Die schwächsten Zeichen zuerst, dann in der Reihenfolge des Zeichensatzes;
        leer, wenn nicht genug da sind."""
        missing = RETRY_EXCLUDE_MIN - len(set(chars))
        if missing <= 0:
            return ""
        pool = [ch for ch in dict.fromkeys(base.upper()) if ch not in chars and ch.strip()]
        weak = [ch for ch, _ in stats.weakest_chars(stats.recent_char_data(), stats.load_all_time(),
                                                    limit=len(pool) or 1) if ch in pool]
        ordered = weak + [ch for ch in pool if ch not in weak]
        return "".join(ordered[:missing]) if len(ordered) >= missing else ""

    def _reset_all_time(self):
        """Gesamtstatistik und Lernkartei nach Rückfrage löschen; Durchgänge,
        Lektion, Diplome und Einstellungen bleiben."""
        if dialog.askyesno(
            tr("Gesamtstatistik zurücksetzen"),
            tr("Gesamtstatistik wirklich zurücksetzen?\n\n"
               "Gelöscht werden die Statistik je Zeichen, die Lernkartei (alle Zeichen fangen "
               "wieder in Fach 1 an) und die bisherigen Verwechslungen.\n\n"
               "Erhalten bleiben die einzelnen Durchgänge, Koch-Lektion, Tagesübung, "
               "Lebenslinie, erreichte Diplome und Einstellungen.\n\n"
               "Das kann nicht rückgängig gemacht werden – vorher am besten unter "
               "„Einstellungen → Daten“ sichern."),
            confirm=tr("Statistik löschen"),
        ):
            error = stats.reset_all_time()
            if error:
                dialog.showerror(tr("Gesamtstatistik zurücksetzen"), tr(
                    "Das Zurücksetzen ist nicht gelungen, die Statistik ist unverändert:\n{error}").format(
                    error=error), parent=self.root)
                return
            self._refresh_all_time()

    def _build_notebook(self):
        """Legt die Übungs-Reiter an (mit den Extras, die jeder bestellt, siehe
        modes/__init__.py) und stellt ihre gespeicherten Einstellungen wieder
        her. Den Reiter Statistik baut danach _build_all_time_tab()."""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=(6, 4))
        # Mit Tab auf die Reiterleiste: „Reiter, Einzeln, Gruppen“ statt nur „Einzeln“.
        announcer.value_of(self.notebook, self._tab_name)

        # Die deutschen Titel sind zugleich die Schlüssel der gespeicherten
        # Einstellungen (window_state.json); angezeigt wird die Übersetzung.
        mode_classes = [
            (N_("Einzelzeichen"), SingleModeFrame),
            (N_("Gruppen"), GroupModeFrame),
            (N_("Wörter"), WordModeFrame),
            (N_("Rufzeichen"), CallsignModeFrame),
            (N_("Kontinuierlich"), ContinuousModeFrame),
            (N_("Sprechen"), ListenModeFrame),
            (N_("QSO"), QsoModeFrame),
            (N_("Contest"), RunModeFrame),
            (N_("Netzwerk"), NetworkModeFrame),
        ]

        self.modes = []
        self.mode_titles = []
        self.tab_ids = []  # je Modus der Reiter, in dem er steht (bei „Einzeln“ derselbe)
        self.one_by_one_tab = None
        self.one_by_one_frames = {}
        saved = self.saved_state.get("one_by_one")
        self.one_by_one_var = tk.StringVar(value=saved if saved in ONE_BY_ONE else ONE_BY_ONE[0])
        for title, frame_cls in mode_classes:
            if title in ONE_BY_ONE:
                if self.one_by_one_tab is None:
                    self._build_one_by_one_tab()
                tab = self.one_by_one_frames[title] = ttk.Frame(self.one_by_one_body)
                tab_id = str(self.one_by_one_tab)
            else:
                tab = ttk.Frame(self.notebook)
                self.notebook.add(tab, text=tr(TAB_NAMES.get(title, title)))
                tab_id = str(tab)
            extra: dict[str, Any] = {"vary_var": self.vary_var} if getattr(frame_cls, "uses_vary", False) else {}
            if getattr(frame_cls, "uses_band", False):
                extra["band_settings"] = self.band_settings
            if getattr(frame_cls, "uses_tempo_adjust", False):
                extra["adjust_tempo"] = self.adjust_tempo
            if getattr(frame_cls, "uses_network_hooks", False):
                extra.update(practice_start=self._start_practice,
                             practice_stop=self._pause_practice, version=__version__,
                             updater=self.updater, session_closed=self._network_session_closed)
            mode = frame_cls(
                tab, self.charset_var, self.wpm_var, self.freq_var, self.weighted_var, self.farnsworth_wpm,
                on_start=self._lock_tabs, on_stop=self._handle_mode_stop, **extra,
            )
            if hasattr(mode, "restore_settings"):
                try:
                    mode.restore_settings(self._saved_mode_settings(title))
                except Exception:  # kaputte gespeicherte Werte: der Reiter startet mit Standardwerten
                    errorlog.record(*sys.exc_info(), version=__version__)
            # Erklärung zu Zeichen und Gruppen: unter „Zählt für: …“ im rollenden
            # Teil der Übung, damit das Fenster nicht höher wird. Wörter und
            # Rufzeichen erklären sich selbst.
            hint = ONE_BY_ONE_HINTS.get(title)
            if hint:
                label = theme.hint(mode.counts_label.master, wrap=640)
                label.pack(anchor="w", padx=8, after=mode.counts_label)
                if title == "Gruppen":
                    self._follow_input_style(mode, label, hint)
                else:
                    mode.set_intro(label, lambda hint=hint: tr(hint))
            card = getattr(mode, "fold_card", None) or getattr(mode, "options_card", None)
            if card is not None:
                mode.options_fold = Fold(card)
                saved = self.saved_state.get("folded")
                mode.options_fold.set_folded(isinstance(saved, list) and title in saved)
            self.modes.append(mode)
            self.mode_titles.append(title)
            self.tab_ids.append(tab_id)
        self._show_one_by_one()
        self.notebook.bind("<<NotebookTabChanged>>", self._announce_tab, add="+")
        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self._tab_changed(), add="+")
        # Tastatur: Strg+Tab / Strg+Umschalt+Tab blättern durch die Reiter.
        self.notebook.enable_traversal()

    def _build_one_by_one_tab(self):
        """Reiter „Einzeln“: oben die Wahl des Inhalts (Zeichen, Gruppen, Wörter,
        Rufzeichen), darunter die gewählte Übung; die anderen sind ausgeblendet."""
        tab = self.one_by_one_tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=tr("Einzeln"))
        bar = ttk.Frame(tab, padding=(8, 6, 8, 0))
        bar.pack(fill="x")
        # „Inhalt:“ wie in Am Stück, Sprechen und Netzwerk.
        ttk.Label(bar, text=tr("Inhalt:")).pack(side="left", padx=(0, 8))
        self.one_by_one_buttons = []
        for title in ONE_BY_ONE:
            label = tr(ONE_BY_ONE_LABELS.get(title, title))
            button = ttk.Radiobutton(bar, text=label, value=title,
                                     variable=self.one_by_one_var, command=self._show_one_by_one)
            button.pack(side="left", padx=(0, 12))
            announcer.name(button, tr("Inhalt {name}").format(name=label))
            # Pfeiltasten wie in einer Optionsgruppe üblich: der Nachbar wird gewählt.
            for key, step in (("Left", -1), ("Up", -1), ("Right", 1), ("Down", 1)):
                button.bind(f"<{key}>", lambda e, d=step: self._step_content(d, focus=True) or "break")
            self.one_by_one_buttons.append(button)
        one_tab_stop(self.one_by_one_buttons, self.one_by_one_var)
        self.one_by_one_body = ttk.Frame(tab)
        self.one_by_one_body.pack(fill="both", expand=True)

    @staticmethod
    def _follow_input_style(mode, label, hint: str):
        """Erklärung der Gruppen passend zur gewählten Eingabe."""
        mode.set_intro(label, lambda: tr(GROUPS_HEAD_HINT if mode.style_var.get() == "head" else hint))
        mode.style_var.trace_add("write", lambda *_: mode.show_intro())

    def _show_one_by_one(self):
        """Im Reiter „Einzeln“ nur die gewählte Übung zeigen."""
        current = self.one_by_one_var.get()
        for title, frame in self.one_by_one_frames.items():
            if title == current:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

    def _step_content(self, step: int, focus=False) -> bool:
        """Im Reiter „Einzeln“ den nächsten (1) oder vorigen (−1) Inhalt
        wählen und ansagen; nicht während eines Durchgangs. `focus`: auch den
        Fokus auf dessen Optionsfeld setzen (Pfeiltasten)."""
        if not self.one_by_one_buttons or not is_enabled(self.one_by_one_buttons[0]):
            return False
        index = (ONE_BY_ONE.index(self.one_by_one_var.get()) + step) % len(ONE_BY_ONE)
        self.show_content(ONE_BY_ONE[index])
        if focus:
            self.one_by_one_buttons[index].focus_set()
            announcer.say(tr("Inhalt {name}.").format(name=tr(ONE_BY_ONE_LABELS.get(ONE_BY_ONE[index],
                                                                                   ONE_BY_ONE[index]))))
        else:
            announcer.say(tr("Reiter {name}.").format(name=self._tab_name()))
        return True

    def show_content(self, title: str) -> None:
        """Im Reiter „Einzeln“ den Inhalt `title` wählen, ohne den Reiter zu
        wechseln."""
        if title in ONE_BY_ONE:
            self.one_by_one_var.set(title)
            self._show_one_by_one()

    def show_mode(self, title: str, announce: bool = True) -> None:
        """Die Übung `title` (Schlüssel aus mode_classes) zeigen: ihren Reiter
        wählen, in „Einzeln“ auch die Übung. `announce` False: den Wechsel
        nicht ansagen (die Tagesübung sagt ihren Block selbst an)."""
        self.show_content(title)
        tab_id = self.tab_ids[self.mode_titles.index(title)]
        if not announce and self.notebook.select() != tab_id:
            self.silent_tab = tab_id  # <<NotebookTabChanged>> kommt erst später
        self.notebook.select(tab_id)

    def _lock_tabs(self):
        # Fokus aus Eingabefeldern oben (Zeichen, WPM …) nehmen, sonst
        # landen die Antworten dort; Modi mit eigenem Feld setzen ihn danach.
        """Ein Durchgang beginnt (on_start der Reiter): andere Reiter, Knöpfe der
        Kopfleiste, Tagesübung und Probehören sperren, Übungszeit starten."""
        self.root.focus_set()
        self._fold_for_run(True)
        current = self.notebook.select()
        for tab_id in self.notebook.tabs():
            if tab_id != current:
                self.notebook.tab(tab_id, state="disabled")
        for button in self.one_by_one_buttons:
            set_enabled(button, False)
            button.configure(takefocus=False)  # Tab hielte sonst auf einem gesperrten Feld ohne Grund
        # Eigene Tonausgabe würde die des laufenden Modus abbrechen.
        self.running_mode = True
        self.band_settings.stop_preview()
        self.new_char_button.config(state="disabled")
        self.confusion_button.config(state="disabled")
        self.insights_panel.set_locked(True)
        self.review_button.config(state="disabled")
        self.daily_bar.set_enabled(False)
        # Der Netzwerk-Reiter zählt selbst nur die Durchgänge, nicht das
        # Warten auf den Trainer.
        if not getattr(self._active_mode(), "uses_network_hooks", False):
            self._start_practice()

    def _focus_gained(self, _event=None) -> None:
        self.focus_seen = True

    def _focus_maybe_lost(self, _event=None) -> None:
        """Ein Feld hat den Fokus verloren: Läuft ein Durchgang, kurz danach prüfen, ob er an
        ein fremdes Programm gegangen ist."""
        if self.running_mode and self.focus_seen and self.focus_check_id is None:
            self.focus_check_id = self.root.after(FOCUS_LOST_MS, self._focus_check)

    def _regain_focus(self) -> None:
        """Das Hauptfenster nach vorn holen, mit dem Feld, das zuletzt den Fokus hatte."""
        try:
            self.root.deiconify()
            self.root.lift()
            (self.root.focus_lastfor() or self.root).focus_force()
        except tk.TclError:
            pass  # Fenster gerade im Umbau oder weg: die nächste Prüfung entscheidet

    def _focus_check(self, attempt: int = 0) -> None:
        """Hat kein Fenster des Programms den Fokus mehr, landen die Tasten woanders: den Fokus
        bis zu FOCUS_REGAIN_TRIES-mal zurückholen, erst dann den Durchgang anhalten (die
        Statistik bis dahin bleibt) und es sagen. In der Tagesübung und im Netzwerk (der
        Trainer gibt den Takt vor) kein Anhalten, nur der Hinweis."""
        self.focus_check_id = None
        mode = self._active_mode()
        if not self.running_mode or mode is None or self.root.focus_displayof() is not None:
            return
        if attempt < FOCUS_REGAIN_TRIES:
            self._regain_focus()
            self.focus_check_id = self.root.after(FOCUS_REGAIN_MS, self._focus_check, attempt + 1)
            return
        if self.daily.active:
            text = tr("Achtung: Ein anderes Programm hat den Fokus, deine Eingaben kommen im Morsetrainer nicht an.")
            self.daily_bar.show_notice(text)
            self.announcer.say(text)
        elif getattr(mode, "uses_network_hooks", False):
            self.announcer.say(tr("Achtung: Ein anderes Programm hat den Fokus, deine Eingaben kommen im "
                                  "Morsetrainer nicht an."))
        elif getattr(mode, "listen_only_run", False):
            return  # beim reinen Zuhören wird nichts getippt
        elif getattr(mode, "running", False):
            mode.stop()
            text = tr("Angehalten: Ein anderes Programm hatte den Fokus, deine Eingaben kamen dort an, nicht im "
                      "Morsetrainer. Zum Weitermachen den Durchgang neu starten.")
            if hasattr(mode, "status_var"):
                announcer.problem(mode.status_var, text)
            else:
                self.announcer.say(text)

    def _start_practice(self):
        if self.practice_started is None:
            self.practice_started = time.monotonic()
            self.practice_tick_id = self.root.after(PRACTICE_TICK_MS, self._practice_tick)

    def _pause_practice(self):
        """Durchgang im Netzwerk zu Ende, verbunden bleibt man: Übungszeit
        und Statistik nachtragen, die Reiter bleiben gesperrt."""
        self._record_practice()
        self._update_practice()
        self._refresh_all_time(with_awards=False)
        self._check_awards()  # angezeigt erst nach dem Trennen

    def _network_session_closed(self):
        """Trainer hat seine Sitzung geschlossen: Clubabend gilt auch fürs
        Leiten; das Diplom-Fenster erst jetzt, nicht vor der Gruppe."""
        self._check_awards()
        self.show_pending_seals()

    def _preview_blocked(self):
        """Grund, warum das Probehören der Bandbedingungen gerade nicht geht."""
        if self.running_mode:
            return tr("Probehören erst nach dem Durchgang.")
        network = self.modes[self.mode_titles.index("Netzwerk")]
        if network.server is not None or network.client is not None:
            return tr("Probehören nicht während einer Netzwerk-Sitzung; dort bestimmt der Trainer die "
                      "Bedingungen.")
        return None

    def _unlock_tabs(self):
        for tab_id in self.notebook.tabs():
            self.notebook.tab(tab_id, state="normal")
        for button in self.one_by_one_buttons:
            set_enabled(button, True)
        self.one_by_one_var.set(self.one_by_one_var.get())  # Tab wieder nur auf dem gewählten Feld
        self.running_mode = False
        self.band_settings.stop_preview()  # Knopf wieder frei
        self.confusion_button.config(state="normal")
        self.insights_panel.set_locked(False)
        self.review_button.config(state="normal")
        self.daily_bar.set_enabled(True)
        self._sync_lesson()

    def _fold_for_run(self, running: bool):
        """Im Durchgang sind die Optionen jeder Übung zu, danach wie vorher.
        Netzwerk klappt selbst (nur beim Trainer)."""
        mode = self._active_mode()
        fold = getattr(mode, "options_fold", None)
        if fold is not None and not isinstance(mode, NetworkModeFrame) and not getattr(mode, "daily_minutes", None):
            fold.set_auto(running)

    def _handle_mode_stop(self):
        """Ein Durchgang ist zu Ende (on_stop der Reiter): Übungszeit buchen, in der
        Tagesübung zum nächsten Block, sonst Reiter freigeben, Statistik,
        Lektionsaufstieg und Diplome prüfen."""
        review.focus = set()  # gezieltes Üben der Fälligen endet mit dem Durchgang
        self._restore_drill_charset()
        self._record_practice()
        self._update_practice()
        if self.daily.active:
            # Tagesübung: kein Ja/Nein-Dialog, der Ablauf geht weiter (oder endet
            # über finish_daily).
            self._refresh_all_time()
            self.daily.on_block_end(self._active_mode())
            return
        self._fold_for_run(False)
        self._unlock_tabs()
        self._refresh_all_time(with_awards=False)
        self._check_awards()
        mode = self._active_mode()
        if mode is not None:
            self._offer_next_lesson(mode)
            self._offer_groups(mode)
        self.show_pending_seals()

    def finish_daily(self):
        """Tagesübung zu Ende (DailyRunner): Reiter wieder frei."""
        self.running_mode = False
        self._unlock_tabs()
        self._refresh_all_time(with_awards=False)
        self._update_practice()
        self._check_awards()  # angezeigt nach der Abendbilanz

    def _restore_drill_charset(self):
        """Nach „Fällige gezielt üben“ wieder der Zeichensatz davor, sofern
        er zwischendurch nicht von Hand geändert wurde."""
        if self.drill_restore is not None:
            before, extended = self.drill_restore
            self.drill_restore = None
            if self.charset_var.get() == extended:
                self.charset_var.set(before)

    def _active_mode(self) -> Optional[Any]:
        current = self.notebook.select()
        if self.one_by_one_tab is not None and current == str(self.one_by_one_tab):
            return self.modes[self.mode_titles.index(self.one_by_one_var.get())]
        for tab_id, mode in zip(self.tab_ids, self.modes):
            if tab_id == current:
                return mode
        return None

    def _dispatch_key(self, event):
        # Funktionstasten sind Kürzel des aktiven Reiters und gelten auch in
        # Eingabefeldern (dort haben sie sonst keine Bedeutung).
        """Jede Taste im Hauptfenster: Tagesübung (Esc, F5, Enter), Ansage (F9, F11),
        Tagesübung starten (F12), Funktionstasten an den aktiven Reiter, sonst
        an dessen on_key – außer die Taste gehört einem Eingabefeld oder dem
        Bedienelement mit dem Fokus. F1 öffnet die Hilfe, außer im Contest."""
        if event.keysym in ("Escape", "F5") and self.daily.active:
            self._confirm_daily_end(event.keysym)
            return
        if event.keysym == "Return" and self.daily.card_open:
            self.daily.continue_now()
            return
        if event.keysym == HELP_KEY and isinstance(event.state, int) and event.state & 0x4:  # Strg+F1: Hilfe auch im Contest, wo F1 CQ sendet
            self.open_help()
            return
        if event.keysym == ANNOUNCE_KEY:
            self.toggle_announce()
            return
        if event.keysym == STATUS_KEY:
            self.read_status()
            return
        if event.keysym == DAILY_KEY and self._start_daily():
            return
        if event.keysym == HELP_KEY and not getattr(self._active_mode(), "claims_help_key", False):
            self.open_help()
            return
        if event.keysym in FUNCTION_KEYS:
            mode = self._active_mode()
            if mode is not None and hasattr(mode, "on_function_key"):
                mode.on_function_key(event.keysym)
            return
        # Esc beendet in jedem Übungsreiter den Durchgang, auch aus dem
        # Antwortfeld heraus (im Contest bricht es nur das Senden ab).
        if event.keysym == "Escape":
            if not self.running_mode and self.announcer.cancel():
                return  # im Leerlauf bricht Esc eine lange Ansage ab
            mode = self._active_mode()
            if mode is not None:
                mode.on_key(event)
            return
        # Tastendrücke, die eigentlich für ein Eingabefeld gedacht sind (z. B.
        # das WPM-Feld beim Ändern der Geschwindigkeit, oder das Antwortfeld im
        # Gruppen-/Rufzeichen-Modus), sollen nicht zusätzlich als Morse-Antwort
        # gewertet werden.
        if isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text)):
            return
        # Mit der Tastatur auf einen Knopf, Schalter, Reiter oder eine Tabelle
        # gegangen: Leertaste, Enter und Pfeile gehören diesem Element.
        if (isinstance(event.widget, FOCUS_OWNS_KEYS)
                and event.keysym in ("space", "Return", "KP_Enter", "Up", "Down", "Left", "Right")):
            return
        if _is_shortcut(event):
            return  # Strg+Plus, Strg+Komma … sind Kürzel, keine Antwort
        mode = self._active_mode()
        if mode is not None:
            mode.on_key(event)

    def _request_close(self, key: str) -> None:
        """Strg+Q, Cmd+Q oder Schließkreuz: Während der Tagesübung erst beim
        zweiten Druck (wie Esc), sonst sofort."""
        if self.daily.active:
            self._confirm_daily_end(key, then_close=True)
        else:
            self.on_close()

    def _confirm_daily_end(self, keysym: str, then_close: bool = False) -> None:
        """Esc oder F5 in der Tagesübung: beendet sie erst beim zweiten Druck
        innerhalb von DAILY_END_CONFIRM_S. Ein einzelner Fehlgriff (etwa Esc,
        um ein Nebenfenster zu schließen) soll nicht den Tag kosten; ohne
        Dialog, der Ablauf und Ansage unterbräche. `then_close`: danach auch
        das Programm beenden (Strg+Q, Schließkreuz)."""
        now = time.time()
        if now - self.daily_end_pressed <= DAILY_END_CONFIRM_S:
            self.daily_end_pressed = 0.0
            self.daily_bar.show_notice("")
            if then_close:
                self.on_close()
            else:
                self.daily.abort()
            return
        self.daily_end_pressed = now
        key = "Esc" if keysym == "Escape" else keysym
        if then_close:
            text = tr("Noch einmal {key} beendet die Tagesübung und das Programm.").format(key=key)
        else:
            text = tr("Noch einmal {key} beendet die Tagesübung.").format(key=key)
        self.daily_bar.show_notice(text)
        announcer.say(text)
        self.root.after(int(DAILY_END_CONFIRM_S * 1000), self._clear_daily_notice)

    def _clear_daily_notice(self) -> None:
        if time.time() - self.daily_end_pressed >= DAILY_END_CONFIRM_S:
            self.daily_bar.show_notice("")

    def _start_daily(self) -> bool:
        """Tagesübung starten, wenn gerade nichts läuft; True, wenn gestartet."""
        if self.running_mode or self.daily.active:
            return False
        self.daily.start(ready_card=True)
        return True

    def check_for_update(self):
        """Beim Start im Hintergrund: Gibt es auf GitHub ein neueres
        Release? Ohne Internet (oder bei jedem anderen Fehler) bleibt es
        still – das Programm läuft ganz normal weiter."""
        result = {}

        def run():
            try:
                version, notes = update.latest_release(lang=i18n.LANG)
                result["notes"] = notes
                result["version"] = version  # zuletzt: _await_update_check wartet auf diesen Schlüssel
            except update.UpdateError:
                result["version"] = None
            except Exception:
                result["version"] = None
                raise  # ins Fehlerprotokoll (threading.excepthook)
        threading.Thread(target=run, daemon=True).start()
        self._await_update_check(result)

    def _await_update_check(self, result):
        """Wartet auf das Ergebnis der Updateprüfung beim Start; bei neuerer
        Version Frage, ob geladen werden soll, sonst Hinweis und Knopf in
        der Fußzeile."""
        if "version" not in result or self.start_notice_open:
            self.root.after(UPDATE_POLL_MS, lambda: self._await_update_check(result))
            return
        version = result["version"]
        self.update_checked = True
        if not update.is_newer(version, __version__):
            return
        self.update_available = (version, result.get("notes", ""))
        if self._update_recently_declined(version) or self.running_mode:
            # Kürzlich „Später“, oder es läuft gerade eine Übung: nicht dazwischenfragen.
            self._show_update_available()
            return
        self.offer_update(again=False)

    def _update_recently_declined(self, version: str) -> bool:
        """Hat der Nutzer diese Version vor weniger als UPDATE_ASK_AGAIN_DAYS
        Tagen mit „Später“ abgelehnt? Liegt das Datum in der Zukunft (Uhr ging beim
        Ablehnen vor), gilt es nicht: Sonst käme das Angebot bis dahin nie wieder."""
        return (version == self.update_declined and self.update_declined_on is not None
                and timedelta(0) <= date.today() - self.update_declined_on < timedelta(days=UPDATE_ASK_AGAIN_DAYS))

    def _show_update_available(self) -> None:
        """Fußzeile: „Version … verfügbar“ und der Knopf „Aktualisieren …“."""
        if self.update_available is None or self.updater.busy:
            return
        self.update_var.set(tr("Version {version} verfügbar").format(version=self.update_available[0]))
        self.update_button.pack(side="left", padx=(4, 0))

    def offer_update(self, again=True) -> None:
        """Fenster „Update verfügbar“ zum neueren Release, beim Start oder
        wieder über den Knopf in der Fußzeile (`again`)."""
        if self.update_available is None:
            return
        if self.running_mode:
            # Nicht mitten im Durchgang aktualisieren.
            text = tr("Erst den Durchgang beenden, dann aktualisieren.")
            self.update_var.set(text)
            announcer.say(text)
            return
        version, notes = self.update_available
        outcome = self.updater.offer(version, tr("Version {theirs} ist erschienen, du hast {mine}.").format(
            theirs=version, mine=__version__), self.update_var.set,
            failed=lambda: self.update_button.pack(side="left", padx=(4, 0)), notes=notes, again=again)
        if outcome == DECLINED:
            self.update_declined, self.update_declined_on = version, date.today()
            self._show_update_available()
        elif outcome in (STARTED, HINT):
            self.update_button.pack_forget()  # lädt schon, oder der Link steht in der Fußzeile

    def restart_for_update(self, args):
        """Update ist installiert: wie beim Schließen alles speichern, nach
        dem Ende der Hauptschleife startet main() das neue Programm."""
        self.restart_args = list(args)
        self.on_close()

    def join_network(self, pin: str):
        """Nach dem Neustart durch ein Update (--join PIN): Reiter Netzwerk,
        wieder als Teilnehmer verbinden."""
        self.keep_seen_version = True
        for title, mode in zip(self.mode_titles, self.modes):
            if hasattr(mode, "rejoin"):
                self.show_mode(title)
                mode.rejoin(pin)

    def on_close(self, keep_files=False):
        # Jeder Schritt für sich: Ein Fehler beim Speichern oder in einem
        # Reiter darf das Schließen nicht verhindern.
        # Zuerst die Tagesübung beenden: Sie stellt die gemeinsamen Einstellungen
        # zurück, bevor sie gespeichert werden.
        # keep_files: nach dem Einlesen einer Sicherung; Übungszeit und
        # Einstellungen dieses Laufs würden die eingelesenen überschreiben.
        """Programmende: Tagesübung abbrechen, Übungszeit und Einstellungen
        speichern (außer `keep_files`), alle Reiter schließen, Fenster zu."""
        if self.closing:
            return
        self.closing = True
        keep_files = keep_files or self.keep_files_on_close
        saving = () if keep_files else (self._record_practice, self._save_state_or_warn)
        for step in (lambda: self.daily.abort(quiet=True), *saving,
                     *(mode.on_close for mode in self.modes),
                     *(() if keep_files else (self._auto_backup, self.folder_sync.write_on_close)),
                     db.close, audio.release):
            try:
                step()
            except Exception:
                errorlog.record(*sys.exc_info(), version=__version__)
        self.root.destroy()

    def _auto_backup(self) -> None:
        """Beim Beenden die wöchentliche Sicherung anlegen (falls gewünscht);
        scheitert sie, steht es im Fehlerprotokoll, das Schließen läuft weiter."""
        if not self.auto_backup_var.get():
            return
        data_dir = stats.STATS_DIR.parent
        try:
            if backup.auto_backup_due(data_dir):
                self.root.withdraw()  # sonst steht das Fenster ohne Rückmeldung da, bis die Sicherung fertig ist
            backup.auto_backup(__version__, data_dir)
        except Exception:
            errorlog.record(*sys.exc_info(), version=__version__)

    def _save_state_or_warn(self) -> None:
        """Einstellungen speichern; geht das nicht (etwa ein schreibgeschützter
        Ordner beim Start aus dem Quelltext), es sagen statt still zu verlieren."""
        error = self._save_state()
        if error:
            dialog.showwarning(tr("Einstellungen nicht gespeichert"),
                                   tr("Die Einstellungen ließen sich nicht speichern: {error}").format(error=error),
                                   parent=self.root)

    # --- Unerwartete Fehler -------------------------------------------------
    def report_callback_exception(self, exc_type, exc, tb):
        """Fehler in einem Tk-Callback (Knopf, Taste, after): protokollieren
        und einmal melden, statt ihn ohne Konsole zu verschlucken."""
        errorlog.record(exc_type, exc, tb, version=__version__)
        self.check_errors(poll=False)

    @staticmethod
    def thread_exception(args) -> None:
        """Fehler in einem Hintergrund-Thread: nur protokollieren; gemeldet
        wird im Tk-Thread (check_errors)."""
        errorlog.record(args.exc_type, args.exc_value, args.exc_traceback, version=__version__)

    def check_errors(self, poll=True):
        try:
            if errorlog.take_unseen() and not self.error_shown:
                self.error_shown = True
                if errorlog.unwritten:
                    text = tr("Im Programm ist ein unerwarteter Fehler aufgetreten. Er ließ sich nicht in die "
                              "Datei {path} schreiben:\n{error}\n\nBitte nenne diesen Text, wenn du den Fehler meldest.").format(
                                  path=errorlog.LOG_FILE, error=errorlog.unwritten)
                else:
                    text = tr("Im Programm ist ein unerwarteter Fehler aufgetreten. Einzelheiten stehen in\n{path}\n\n"
                              "Bitte schick diese Datei mit, wenn du den Fehler meldest.").format(path=errorlog.LOG_FILE)
                dialog.showerror(tr("Unerwarteter Fehler"), text, parent=self.root)
        finally:
            if poll:
                self.root.after(ERROR_POLL_MS, self.check_errors)


def _excepthook(*exc) -> None:
    """Unerwarteter Fehler außerhalb von Tk: ins Protokoll und, wenn es eine
    Konsole gibt, auch dorthin (exe und App haben keine; dort hilft das
    Meldungsfenster von _fatal)."""
    errorlog.record(*exc, version=__version__)
    if sys.__stderr__ is not None:
        traceback.print_exception(*exc, file=sys.__stderr__)


def _fatal(text: str) -> None:
    """Der Start scheitert vor dem ersten Fenster: Meldung samt Ort des
    Fehlerprotokolls auf die Konsole, unter Windows (ohne Konsole) auch als
    Meldungsfenster – sonst verschwände das Programm wortlos."""
    message = text + "\n" + tr("Einzelheiten stehen in {path}").format(path=errorlog.LOG_FILE)
    if sys.__stderr__ is not None:
        print(message, file=sys.__stderr__)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Morsetrainer", 0x10)
        except (AttributeError, OSError):
            pass


def _restart_if_asked(app) -> None:
    """Nach dem Ende der Hauptschleife das Programm neu starten (Update, Sprache,
    Kontrast). Scheitert der Start (Virenscanner, Datenträger ohne Ausführrecht),
    steht es im Protokoll und in einer Meldung: Das Fenster ist schon zu, sonst
    wäre das Programm wortlos weg."""
    found = update.installed()
    try:
        if app.restart_args is not None and found is not None:
            update.relaunch(found[0], app.restart_args)
        elif app.restart_command is not None:
            update.relaunch(Path(app.restart_command[0]), app.restart_command[1:])
    except OSError as exc:
        errorlog.record(*sys.exc_info(), version=__version__)
        _fatal(tr("Neustart nicht möglich: {error}. Bitte den Morsetrainer selbst starten.").format(error=exc))


def main():
    """Startet das Programm: Fehlerprotokoll einrichten, Reste eines Updates
    entfernen, alte Daten übernehmen, Hauptfenster öffnen."""
    sys.excepthook = _excepthook
    # Vor jedem HTTPS-Abruf (Update-Prüfung, Rufzeichenliste): Mac-App und
    # AppImage fänden sonst auf vielen Systemen keine Zertifikate.
    certs.use_system_certificates()
    certs.use_https_only_redirects()
    update.cleanup()
    update.record_installed_version(__version__)
    # Übungsdaten aus alten JSON-Dateien in die Datenbank übernehmen
    # (core/migration.py). Scheitert das, bleiben die Dateien liegen und es
    # gibt beim nächsten Start einen neuen Versuch; das Fehlerprotokoll meldet es.
    try:
        migration.run()
    except Exception:
        errorlog.record(*sys.exc_info(), version=__version__)
    instances.register(DATA_DIR)  # damit ein anderes Fenster vor dem Einlesen einer Sicherung warnt
    # Vor dem Aufbau, der schon in die Daten schreiben kann: Liegt im
    # Abgleichordner ein anderer Stand, und wurde hier etwas geändert?
    joining = len(sys.argv) == 3 and sys.argv[1] == "--join"
    sync_status = sync.Status()
    if not joining:
        try:
            sync_status = sync.check(stats.STATS_DIR.parent)
        except Exception:
            errorlog.record(*sys.exc_info(), version=__version__)
    # Feste Fensterklasse, passend zu StartupWMClass in der .desktop-Datei:
    # So ordnen Dock und Taskleiste das Fenster dem AppImage-Icon zu.
    try:
        root = tk.Tk(className="Morsetrainer")
    except tk.TclError as exc:  # kein Bildschirm, kaputtes Tk
        errorlog.record(*sys.exc_info(), version=__version__)
        _fatal(tr("Der Morsetrainer kann kein Fenster öffnen: {error}").format(error=exc))
        sys.exit(1)
    hint = tkcompat.bitmap_fonts_hint(root)
    if hint and sys.stderr is not None:
        print(hint, file=sys.stderr)
    try:
        app = MorseTrainerApp(root)
    except Exception as exc:  # sonst verschwände das Programm unter Windows und macOS wortlos
        errorlog.record(*sys.exc_info(), version=__version__)
        _fatal(tr("Der Morsetrainer konnte nicht starten: {error}").format(error=exc))
        sys.exit(1)
    root.report_callback_exception = app.report_callback_exception
    threading.excepthook = app.thread_exception
    root.after(ERROR_POLL_MS, app.check_errors)
    if joining:
        app.keep_seen_version = True  # schon vor dem Verbinden: Schließen davor soll die Neuerungen nicht als gesehen verbuchen
        root.after(300, lambda: app.join_network(sys.argv[2]))
    else:
        if not db.problem():
            root.after(SYNC_NOTICE_DELAY_MS, lambda: app.folder_sync.show(sync_status))
        root.after(UPDATE_CHECK_DELAY_MS, app.check_for_update)
        root.after(WHATS_NEW_DELAY_MS, app.show_whats_new)
    root.mainloop()
    idle = speech.shut_down(SPEECH_SHUTDOWN_S)
    _restart_if_asked(app)
    if not idle:
        # Rechnet die Stimme noch, bricht das normale Python-Ende onnxruntime
        # hart ab (Core-Dump). Gespeichert ist alles schon in on_close.
        sys.stdout.flush()
        sys.stderr.flush()
        db.close()  # schreibt die WAL zurück: Die .db allein ist dann vollständig
        instances.unregister()  # os._exit überspringt atexit
        os._exit(0)


if __name__ == "__main__":
    main()