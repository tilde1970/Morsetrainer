"""Oberfläche zum Abgleich über einen Ordner (core/sync.py): Zeilen unter
„Einstellungen → Daten“, Fragen beim Start, Schreiben beim Beenden.

Jede Frage, deren Ja Daten ersetzt, bricht bei Enter und Escape ab."""
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk

from morsetrainer.core import backup, errorlog, instances, stats, sync
from morsetrainer.i18n import tr
from morsetrainer.net import update
from morsetrainer.widgets import announcer, dialog, theme

RETRY_MS = 300  # solange ein anderer Start-Hinweis auf dem Schirm steht


def _data_dir() -> Path:
    return stats.STATS_DIR.parent


def _title() -> str:
    return tr("Abgleich")


def _when(info: dict) -> str:
    try:
        return datetime.fromisoformat(str(info.get("created"))).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return "?"


class FolderSync:
    def __init__(self, app, version: str):
        self.app = app
        self.version = version
        self.declined = False  # Stand im Ordner in dieser Sitzung nicht übernommen: beim Beenden nicht melden
        self.folder_var = tk.StringVar(value="")
        self.settings_var = tk.BooleanVar(value=False)

    @property
    def root(self):
        return self.app.root

    def build(self, card, controls) -> None:
        """Knöpfe in `controls` (Zeile mit Hinweisplatz), Haken darunter in `card`."""
        ttk.Button(controls, text=tr("Abgleichordner …"), command=self.choose).pack(side="left", padx=(0, 4))
        self.stop_button = ttk.Button(controls, text=tr("Abgleich beenden"), command=self.stop)
        self.stop_button.pack(side="left", padx=(0, 8))
        ttk.Checkbutton(card, text=tr("Beim Abgleich auch die Einstellungen übernehmen"),
                        variable=self.settings_var, command=self._settings_toggled).pack(anchor="w", pady=2)
        theme.hint(controls.master, textvariable=self.folder_var, wrap=440)
        self.refresh()

    def refresh(self) -> None:
        config = sync.load_config(_data_dir())
        self.settings_var.set(config.settings)
        self.stop_button.state(["!disabled"] if config.folder else ["disabled"])
        if config.folder is None:
            text = tr("Üben auf mehreren Geräten, z. B. über einen Nextcloud-Ordner")
        else:
            text = tr("Abgleich über {folder}").format(folder=config.folder)
            # Ein still ausgefallener Abgleich soll auffallen.
            text += " " + (tr("Zuletzt abgeglichen: {when}.").format(when=_when({"created": config.last}))
                           if config.last else tr("Noch nicht abgeglichen."))
        self.folder_var.set(text)

    def _save(self, config) -> bool:
        try:
            sync.save_config(config, _data_dir())
        except OSError as exc:
            dialog.showerror(_title(), tr("Die Einstellungen ließen sich nicht speichern: {error}")
                             .format(error=exc), parent=self.root)
            return False
        return True

    def _settings_toggled(self) -> None:
        config = sync.load_config(_data_dir())
        config.settings = self.settings_var.get()
        self._save(config)
        self.refresh()

    def stop(self) -> None:
        config = sync.load_config(_data_dir())
        if self._save(sync.Config(settings=config.settings)):
            self.refresh()
            announcer.say(tr("Abgleich beendet. Die Dateien im Ordner bleiben liegen."))

    def _blocked(self) -> bool:
        if self.app.running_mode or self.app.daily.active:
            dialog.showinfo(_title(), tr("Bitte zuerst die laufende Übung beenden."), parent=self.root)
            return True
        return False

    def choose(self) -> None:
        if not self._blocked():
            dialog.askdirectory(self._chosen, parent=self.root, title=tr("Abgleichordner wählen"),
                                initialdir=str(Path.home()), mustexist=True)

    def _chosen(self, path) -> None:
        if not path or self._blocked():
            return
        folder, data_dir = Path(path), _data_dir()
        if folder.resolve() == data_dir.resolve() or data_dir.resolve() in folder.resolve().parents:
            dialog.showwarning(_title(), tr("Der Abgleichordner darf nicht im Datenordner liegen."),
                               parent=self.root)
            return
        try:
            info = sync.remote_info(folder)
        except backup.BackupError:
            self._warn_unreadable(folder)
            return
        previous = sync.load_config(data_dir)
        if not self._save(sync.Config(folder, self.settings_var.get())):
            return
        if info is not None and sync.too_new(info):
            self._warn_too_new()
        elif info is None:
            dialog.showinfo(_title(), tr(
                "Abgleich eingerichtet. Beim Beenden schreibt der Morsetrainer deinen Stand in diesen Ordner."),
                parent=self.root)
        elif dialog.askyesno(_title(), tr(
                "Im Ordner liegt ein Stand vom {when} von {device}.\n\nDiesen Stand übernehmen? Er ersetzt die "
                "Übungsdaten auf diesem Gerät; der bisherige Stand wird vorher im Datenordner gesichert.")
                .format(when=_when(info), device=info.get("device", "?")), parent=self.root,
                confirm=tr("Stand übernehmen")):
            self.take_over(conflict=True)  # eigene Daten dieses Geräts länger aufheben
        elif self._ask_replace():
            self._replace()
        else:
            self._save(previous)
        self.refresh()

    def _ask_replace(self) -> bool:
        return dialog.askyesno(_title(), tr(
            "Stattdessen den Stand im Ordner beim Beenden mit dem Stand dieses Geräts ersetzen? Der Stand aus dem "
            "Ordner wird vorher im Datenordner gesichert."), parent=self.root, confirm=tr("Ordner ersetzen"))

    def _replace(self) -> None:
        try:
            sync.replace_remote(_data_dir())
        except (OSError, backup.BackupError) as exc:
            dialog.showerror(_title(), tr("Der Abgleich ist gescheitert:\n{error}").format(error=exc),
                             parent=self.root)

    def _warn_unreadable(self, folder) -> None:
        dialog.showwarning(_title(), tr(
            "Die Datei {name} im Ordner {folder} lässt sich nicht lesen. Ist sie noch nicht fertig übertragen, "
            "starte den Morsetrainer später neu. Ist sie beschädigt, benenne sie um; sie wird nicht "
            "überschrieben.").format(name=sync.REMOTE_NAME, folder=folder), parent=self.root, always_speak=True)

    def _warn_too_new(self) -> None:
        self.declined = True
        dialog.showwarning(_title(), tr(
            "Der Stand im Abgleichordner stammt von einer neueren Programmfassung. Bitte aktualisiere den "
            "Morsetrainer. Bis dahin wird nichts in den Ordner geschrieben."), parent=self.root, always_speak=True)

    def show(self, status: sync.Status) -> None:
        """Nach dem Start zeigen, was check() gefunden hat; wartet, bis andere
        Start-Hinweise weg sind."""
        if self.app.closing or (status.kind is None and not status.copies):
            return
        if self.app.start_notice_open:
            self.root.after(RETRY_MS, lambda: self.show(status))
            return
        self.app.start_notice_open = True
        try:
            self._show(status)
        finally:
            self.app.start_notice_open = False

    def _show(self, status: sync.Status) -> None:
        folder = sync.load_config(_data_dir()).folder
        if status.copies:
            dialog.showwarning(_title(), tr(
                "Im Abgleichordner liegen weitere Stände, etwa Konfliktkopien:\n{names}\n\nSie werden nicht "
                "gelesen. Brauchst du einen davon, lies ihn unter „Einstellungen → Daten → Einlesen …“ ein.")
                .format(names="\n".join(status.copies)), parent=self.root, always_speak=True)
        if status.kind == sync.UNREACHABLE:
            dialog.showwarning(_title(), tr("Der Abgleichordner {folder} ist nicht erreichbar.")
                               .format(folder=folder), parent=self.root, always_speak=True)
        elif status.kind == sync.UNREADABLE:
            self._warn_unreadable(folder)
        elif status.kind == sync.TOO_NEW:
            self._warn_too_new()
        elif status.kind == sync.BROKEN:
            dialog.showwarning(_title(), tr(
                "Die Einrichtung des Abgleichs war beschädigt, der Abgleich ist ausgeschaltet. Richte ihn unter "
                "„Einstellungen → Daten“ neu ein."), parent=self.root, always_speak=True)
        elif status.kind == sync.MISSING:
            if dialog.askyesno(_title(), tr(
                    "Im Abgleichordner liegt kein Stand mehr, obwohl dieses Gerät schon abgeglichen hat. Ist der "
                    "Ordner noch nicht fertig übertragen, antworte mit Abbrechen.\n\nDen Stand beim Beenden neu "
                    "anlegen?"), parent=self.root, confirm=tr("Neu anlegen")):
                self._replace()
            else:
                self.declined = True
        elif status.kind in (sync.NEWER, sync.CONFLICT) and status.info is not None:
            self._ask(status.kind, status.info)

    def _ask(self, kind: str, info: dict) -> None:
        values = {"when": _when(info), "device": info.get("device", "?")}
        if kind == sync.NEWER:
            if dialog.askyesno(_title(), tr(
                    "Im Abgleichordner liegt ein neuerer Stand vom {when} von {device}.\n\nÜbernehmen? Bei "
                    "Abbrechen wird in dieser Sitzung nichts in den Ordner geschrieben.").format(**values),
                    parent=self.root, confirm=tr("Stand übernehmen")):
                self.take_over()
            else:
                self.declined = True
            return
        if dialog.askyesno(_title(), tr(
                "Der Stand dieses Geräts und der im Abgleichordner passen nicht zueinander: Es wurde unabhängig "
                "voneinander geübt, oder die Daten wurden hier oder dort ersetzt. Der Stand im Ordner ist vom "
                "{when} von {device}. Zusammenführen lassen sich beide nicht.\n\nDen Stand aus dem Ordner "
                "übernehmen? Der Stand dieses Geräts wird vorher im Datenordner gesichert.").format(**values),
                parent=self.root, confirm=tr("Stand übernehmen")):
            self.take_over(conflict=True)
        elif self._ask_replace():
            self._replace()
        else:
            self.declined = True

    def _close_for_restart(self, text: str) -> None:
        """Die Daten sind ersetzt: nichts mehr speichern, melden, neu starten."""
        self.app.keep_files_on_close = True  # schon während der Meldung: nichts darüberschreiben
        command = update.restart_command()
        text += " " + (tr("Das Programm startet jetzt neu.") if command else
                       tr("Das Programm beendet sich jetzt; bitte neu starten."))
        dialog.showinfo(_title(), text, parent=self.root, full_paths=True)
        self.app.restart_command = command
        self.app.on_close(keep_files=True)

    def take_over(self, conflict: bool = False) -> None:
        """Stand aus dem Ordner einlesen und neu starten."""
        if self._blocked():
            self.declined = True
            return
        data_dir = _data_dir()
        if instances.others(data_dir):
            dialog.showinfo(_title(), tr(
                "Es ist noch ein anderes Morsetrainer-Fenster geöffnet. Bitte alle Fenster schließen und neu "
                "starten."), parent=self.root)
            self.declined = True
            return
        # Was in diesem Lauf eingestellt wurde (etwa Ansage oder Kontrast auf
        # einem neuen Gerät), muss in der Datei stehen, aus der es bleibt.
        self.app._save_state()
        try:
            sync.take_over(self.version, data_dir, conflict)
        except sync.Replaced as exc:
            errorlog.record(*sys.exc_info(), version=self.version)
            self._close_for_restart(tr(
                "Die Daten wurden ersetzt, danach ist ein Fehler aufgetreten:\n{error}\n\nDer bisherige Stand "
                "liegt im Datenordner {folder}.").format(error=exc, folder=data_dir))
            return
        except (OSError, backup.BackupError) as exc:
            self.declined = True
            dialog.showerror(_title(), tr("Der Abgleich ist gescheitert:\n{error}").format(error=exc),
                             parent=self.root)
            return
        self._close_for_restart(tr("Stand übernommen."))

    def write_on_close(self) -> None:
        """Beim Beenden den Stand in den Ordner schreiben; was nicht geklappt
        hat, wird gesagt."""
        data_dir = _data_dir()
        if sync.load_config(data_dir).folder is None:
            return
        if instances.others(data_dir):
            self._warn_on_close(tr(
                "Noch nicht abgeglichen: Es ist ein weiteres Morsetrainer-Fenster geöffnet, das zuletzt "
                "geschlossene schreibt. Läuft keines mehr, lösche den Ordner „.fenster“ im Datenordner "
                "{folder}.").format(folder=data_dir))
            return
        try:
            result = sync.write(self.version, data_dir)
        except Exception as exc:  # auch Unerwartetes sagen: Sonst fehlt der Stand am anderen Gerät unbemerkt
            errorlog.record(*sys.exc_info(), version=self.version)
            self._warn_on_close(tr("Dein Stand ließ sich nicht in den Abgleichordner schreiben:\n{error}\n\nAuf "
                                   "diesem Gerät ist er gespeichert.").format(error=exc))
            return
        if result in (sync.UNREADABLE, sync.FOREIGN, sync.MISSING) and not self.declined:
            self._warn_on_close(tr(
                "Dein Stand wurde nicht in den Abgleichordner geschrieben: Der Stand dort passt nicht zu diesem "
                "Gerät, fehlt oder ist nicht lesbar. Beim nächsten Start kannst du wählen. Auf diesem Gerät ist "
                "deiner gespeichert."))

    def _warn_on_close(self, text: str) -> None:
        self.root.deiconify()  # die automatische Sicherung blendet das Fenster aus
        dialog.showwarning(_title(), text, parent=self.root, always_speak=True)
