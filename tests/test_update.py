"""Updates: Versionsvergleich, Download und Austausch des Programms,
Updateprüfung beim Start (auch ohne Internet)."""
import hashlib
import io
import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
import urllib.error
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (Pfad und sounddevice-Attrappe)
from morsetrainer import app as app_module
from morsetrainer.net import update
from morsetrainer.widgets import updater as updater_module
from tests.test_modes import AppTestCase


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}


def serve(files: dict):
    """urlopen-Ersatz: liefert je Dateiname am Ende der URL (data, length)
    oder bytes; fehlende Dateien geben 404."""
    def urlopen(request, timeout=None):
        name = request.full_url.rsplit("/", 1)[-1]
        if name not in files:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        data = files[name]
        return FakeResponse(*data) if isinstance(data, tuple) else FakeResponse(data)
    return urlopen


def sums(data: bytes, asset=update.WINDOWS_ASSET) -> bytes:
    other = hashlib.sha256(b"anders").hexdigest()
    return f"{other}  Morsetrainer-x86_64.AppImage.zsync\n{hashlib.sha256(data).hexdigest()}  {asset}\n".encode()


class VersionTest(unittest.TestCase):
    def test_parse_and_compare(self):
        self.assertEqual(update.parse_version("2.15"), (2, 15))
        self.assertEqual(update.parse_version("2.15.1"), (2, 15, 1))
        for bad in ("", "v2.15", "2", "2.x", None, 215, "2.15; rm -rf", "٢.١٥", "２.１５"):  # auch keine fremden Ziffern
            self.assertIsNone(update.parse_version(bad))
        self.assertTrue(update.is_newer("2.16", "2.15"))
        self.assertTrue(update.is_newer("2.15.1", "2.15"))
        self.assertTrue(update.is_newer("2.100", "2.99"))  # nicht als Text vergleichen
        self.assertFalse(update.is_newer("2.15", "2.15"))
        self.assertFalse(update.is_newer("2.14", "2.15"))
        self.assertFalse(update.is_newer(None, "2.15"))
        self.assertFalse(update.is_newer("2.16", None))

    def test_latest_version(self):
        answer = FakeResponse(json.dumps({"tag_name": "v2.16"}).encode())
        with mock.patch.object(update.urllib.request, "urlopen", return_value=answer) as urlopen:
            self.assertEqual(update.latest_version(), "2.16")
        self.assertIn("api.github.com/repos/tilde1970/Morsetrainer/releases/latest", urlopen.call_args[0][0].full_url)
        self.assertEqual(urlopen.call_args[1]["timeout"], update.CHECK_TIMEOUT_S)

    def test_release_notes_without_the_links_at_the_end(self):
        body = ("- **Am Stück:** Optionsfelder.\n\nAlle Änderungen: [CHANGELOG.md](https://x), im Programm.\n\n"
                "**Full Changelog**: https://github.com/compare/v2.40...v2.41")
        answer = FakeResponse(json.dumps({"tag_name": "v2.41", "body": body}).encode())
        with mock.patch.object(update.urllib.request, "urlopen", return_value=answer):
            self.assertEqual(update.latest_release(), ("2.41", "- **Am Stück:** Optionsfelder."))
        self.assertEqual(update.release_notes(None), "")
        self.assertEqual(update.release_notes(body, "en"), "- **Am Stück:** Optionsfelder.")  # ohne englischen Teil

    def test_release_notes_in_english(self):
        body = ("- **Update:** eigenes Fenster.\n\nAlle Änderungen: [CHANGELOG.md](https://x), im Programm.\n\n"
                "### English\n\n- **Update:** a window of its own.\n\n"
                "All changes: [CHANGELOG.en.md](https://x), in the program.\n\n"
                "**Full Changelog**: https://github.com/compare/v2.42...v2.43")
        self.assertEqual(update.release_notes(body), "- **Update:** eigenes Fenster.")
        self.assertEqual(update.release_notes(body, "en"), "- **Update:** a window of its own.")

    def test_latest_version_without_internet(self):
        for problem in (urllib.error.URLError("no route"), TimeoutError(), OSError("offline")):
            with mock.patch.object(update.urllib.request, "urlopen", side_effect=problem):
                with self.assertRaises(update.UpdateError):
                    update.latest_version()
        for body in (b"<html>", json.dumps({"tag_name": "nightly"}).encode(), b"[]"):
            with mock.patch.object(update.urllib.request, "urlopen", return_value=FakeResponse(body)):
                with self.assertRaises(update.UpdateError):
                    update.latest_version()


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.target = self.dir / "Morsetrainer.exe"
        self.target.write_bytes(b"MZ old")
        patch = mock.patch.object(update, "MIN_SIZE", 10)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def fetch(self, data, length=None, asset=update.WINDOWS_ASSET):
        files = {asset: (data, length), update.SUMS_ASSET: sums(data, asset)}
        with mock.patch.object(update.urllib.request, "urlopen", side_effect=serve(files)) as urlopen:
            progress = []
            part = update.download("2.16", self.target, asset, lambda done, total: progress.append((done, total)))
        base = "https://github.com/tilde1970/Morsetrainer/releases/download/v2.16/"
        self.assertEqual([c[0][0].full_url for c in urlopen.call_args_list],
                         [base + update.SUMS_ASSET, base + asset])
        self.assertEqual(progress[-1], (len(data), len(data)))
        return part

    def test_windows_renames_the_running_exe(self):
        part = self.fetch(b"MZ" + b"x" * 100)
        self.assertEqual(part.name, "Morsetrainer.exe.new")
        update.install(part, self.target, windows=True)
        self.assertTrue(self.target.read_bytes().startswith(b"MZx"))
        old = self.dir / "Morsetrainer.old.exe"
        self.assertEqual(old.read_bytes(), b"MZ old")
        with mock.patch.object(update, "installed", return_value=(self.target, update.WINDOWS_ASSET)):
            update.cleanup()  # beim nächsten Start
        self.assertFalse(old.exists())
        self.assertTrue(self.target.exists())

    def test_a_locked_old_exe_is_removed_a_little_later(self):
        old = self.dir / "Morsetrainer.old.exe"
        old.write_bytes(b"MZ old")
        real_unlink = Path.unlink
        locked = [3]

        def unlink(path, *args, **kwargs):
            if path == old and locked[0] > 0:
                locked[0] -= 1
                raise PermissionError("in Benutzung")
            return real_unlink(path, *args, **kwargs)
        pauses = []
        with mock.patch.object(Path, "unlink", unlink):
            self.assertTrue(update._remove_later(old, tries=5, delay=2, sleep=pauses.append))
        self.assertFalse(old.exists())
        self.assertEqual(pauses, [2, 2, 2, 2])  # drei Fehlversuche, der vierte klappt

    def test_a_locked_old_exe_that_stays_locked_is_given_up_on(self):
        old = self.dir / "Morsetrainer.old.exe"
        old.write_bytes(b"MZ old")
        with mock.patch.object(Path, "unlink", side_effect=PermissionError("in Benutzung")):
            self.assertFalse(update._remove_later(old, tries=3, delay=0, sleep=lambda s: None))
        self.assertTrue(old.exists())

    def test_cleanup_starts_a_retry_only_when_the_old_exe_is_still_there(self):
        old = self.dir / "Morsetrainer.old.exe"
        old.write_bytes(b"MZ old")
        with mock.patch.object(update, "installed", return_value=(self.target, update.WINDOWS_ASSET)), \
                mock.patch.object(update.threading, "Thread") as thread:
            with mock.patch.object(Path, "unlink", side_effect=PermissionError("in Benutzung")):
                update.cleanup()
            self.assertEqual(thread.call_count, 1)
            thread.reset_mock()
            update.cleanup()  # jetzt ohne Sperre: gelöscht, kein Wiederholen
            self.assertEqual(thread.call_count, 0)
        self.assertFalse(old.exists())

    def registry(self, location, shown):
        """Attrappe für winreg: ein Eintrag des Setups; liefert (Modul, Werte)."""
        values = {"InstallLocation": location, "DisplayVersion": shown}
        winreg = mock.MagicMock()
        winreg.QueryValueEx.side_effect = lambda key, name: (values[name], 1)
        winreg.SetValueEx.side_effect = lambda key, name, reserved, kind, value: values.__setitem__(name, value)
        return winreg, values

    def record(self, winreg):
        with mock.patch.dict(update.sys.modules, {"winreg": winreg}), \
                mock.patch.object(update.sys, "platform", "win32"), \
                mock.patch.object(update, "installed", return_value=(self.target, update.WINDOWS_ASSET)):
            update.record_installed_version("2.91")

    def test_the_installed_version_follows_an_update(self):
        winreg, values = self.registry(str(self.dir) + "/", "2.90")
        self.record(winreg)
        self.assertEqual(values["DisplayVersion"], "2.91")

    def test_a_portable_exe_elsewhere_leaves_the_entry_alone(self):
        winreg, values = self.registry(str(self.dir / "installiert"), "2.90")
        self.record(winreg)
        self.assertEqual(values["DisplayVersion"], "2.90")

    def test_without_a_setup_entry_nothing_happens(self):
        winreg = mock.MagicMock()
        winreg.OpenKey.side_effect = FileNotFoundError
        self.record(winreg)
        winreg.SetValueEx.assert_not_called()

    def test_the_registry_key_matches_the_setup_script(self):
        script = (Path(__file__).resolve().parent.parent / "packaging" / "morsetrainer.iss").read_text("utf-8-sig")
        app_id = next(line for line in script.splitlines() if line.startswith("AppId="))
        # In Inno Setup steht eine öffnende geschweifte Klammer doppelt.
        self.assertTrue(update.UNINSTALL_KEY.endswith("\\" + app_id[len("AppId={"):] + "_is1"))

    def test_appimage_is_replaced_and_executable(self):
        self.target.unlink()
        self.target = self.dir / "Morsetrainer-x86_64.AppImage"
        self.target.write_bytes(b"\x7fELF old")
        part = self.fetch(b"\x7fELF" + b"x" * 100, asset=update.APPIMAGE_ASSET)
        update.install(part, self.target, windows=False)
        self.assertTrue(self.target.read_bytes().startswith(b"\x7fELFx"))
        self.assertTrue(self.target.stat().st_mode & 0o100)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [self.target.name])

    def test_broken_downloads_leave_the_program_alone(self):
        cases = [
            (b"<html>not found</html>" * 10, None),  # keine exe
            (b"MZ" + b"x" * 100, 5000),                # abgebrochen
            (b"MZ", None),                             # zu klein
        ]
        for data, length in cases:
            files = {update.WINDOWS_ASSET: (data, length), update.SUMS_ASSET: sums(data)}
            with mock.patch.object(update.urllib.request, "urlopen", side_effect=serve(files)):
                with self.assertRaises(update.UpdateError):
                    update.download("2.16", self.target, update.WINDOWS_ASSET)
        error = urllib.error.HTTPError("url", 404, "Not Found", {}, None)
        with mock.patch.object(update.urllib.request, "urlopen", side_effect=error):
            with self.assertRaises(update.UpdateError):
                update.download("2.16", self.target, update.WINDOWS_ASSET)
        with self.assertRaises(update.UpdateError):
            update.download("../evil", self.target, update.WINDOWS_ASSET)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["Morsetrainer.exe"])
        self.assertEqual(self.target.read_bytes(), b"MZ old")

    def test_oversized_download_is_stopped(self):
        data = b"MZ" + b"x" * 100
        for length in (None, 10**12):  # zu lang laut Kopfzeile, zu lang beim Lesen
            files = {update.WINDOWS_ASSET: (data, length), update.SUMS_ASSET: sums(data)}
            with self.subTest(length), mock.patch.object(update, "MAX_SIZE", 50), \
                    mock.patch.object(update.urllib.request, "urlopen", side_effect=serve(files)):
                with self.assertRaises(update.UpdateError):
                    update.download("2.16", self.target, update.WINDOWS_ASSET)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["Morsetrainer.exe"])

    @unittest.skipIf(sys.platform == "win32", "Symlinks brauchen unter Windows Rechte")
    def test_download_does_not_follow_a_planted_symlink(self):
        victim = self.dir / "fremd.txt"
        victim.write_text("bleibt", encoding="utf-8")
        (self.dir / "Morsetrainer.exe.new").symlink_to(victim)
        data = b"MZ" + b"x" * 100
        part = self.fetch(data)
        self.assertEqual(victim.read_text(encoding="utf-8"), "bleibt")
        self.assertFalse(part.is_symlink())
        self.assertEqual(part.read_bytes(), data)

    def test_checksum_must_match(self):
        good = b"MZ" + b"x" * 100
        bad = b"MZ" + b"y" * 100
        cases = {
            "falsche Datei": {update.WINDOWS_ASSET: bad, update.SUMS_ASSET: sums(good)},
            "ohne SHA256SUMS.txt": {update.WINDOWS_ASSET: good},
            "Datei nicht aufgeführt": {update.WINDOWS_ASSET: good,
                                       update.SUMS_ASSET: sums(good, update.APPIMAGE_ASSET)},
            "kaputte Zeile": {update.WINDOWS_ASSET: good,
                              update.SUMS_ASSET: f"xyz  {update.WINDOWS_ASSET}\n".encode()},
        }
        for label, files in cases.items():
            with self.subTest(label), \
                    mock.patch.object(update.urllib.request, "urlopen", side_effect=serve(files)):
                with self.assertRaises(update.UpdateError):
                    update.download("2.16", self.target, update.WINDOWS_ASSET)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["Morsetrainer.exe"])
        self.assertEqual(self.target.read_bytes(), b"MZ old")

    def test_checksum_line_with_binary_marker_and_upper_case(self):
        data = b"MZ" + b"x" * 100
        line = f"{hashlib.sha256(data).hexdigest().upper()} *{update.WINDOWS_ASSET}\n".encode()
        files = {update.WINDOWS_ASSET: data, update.SUMS_ASSET: line}
        with mock.patch.object(update.urllib.request, "urlopen", side_effect=serve(files)):
            part = update.download("2.16", self.target, update.WINDOWS_ASSET)
        self.assertEqual(part.read_bytes(), data)

    def test_relaunch_does_not_inherit_the_packed_environment(self):
        env = {"APPIMAGE": "/old.AppImage", "APPDIR": "/tmp/.mount", "LD_LIBRARY_PATH": "/tmp/.mount/lib",
               "LD_LIBRARY_PATH_ORIG": "/usr/local/lib", "HOME": "/home/x"}
        with mock.patch.dict(update.os.environ, env, clear=True), \
                mock.patch.object(update.subprocess, "Popen") as popen:
            update.relaunch(self.target, ["--join", "1234"])
        args, kwargs = popen.call_args
        self.assertEqual(args[0], [str(self.target), "--join", "1234"])
        self.assertEqual(kwargs["env"], {"HOME": "/home/x", "LD_LIBRARY_PATH": "/usr/local/lib",
                                         "PYINSTALLER_RESET_ENVIRONMENT": "1"})

    def test_failed_restart_is_reported_not_silent(self):
        """Virenscanner oder Datenträger ohne Ausführrecht: Meldung und Protokoll statt wortlosem Ende."""
        app = mock.Mock(restart_args=["--join", "1234"], restart_command=None)
        with mock.patch.object(app_module.update, "installed", return_value=(self.target, "x")), \
                mock.patch.object(app_module.update, "relaunch", side_effect=PermissionError("Zugriff verweigert")), \
                mock.patch.object(app_module.errorlog, "record") as record, \
                mock.patch.object(app_module, "_fatal") as fatal:
            app_module._restart_if_asked(app)  # wirft nicht
        record.assert_called_once()
        self.assertIn("Zugriff verweigert", fatal.call_args.args[0])
        self.assertIn("Neustart nicht möglich", fatal.call_args.args[0])

    def test_nothing_to_replace_when_run_from_source(self):
        self.assertIsNone(update.installed())


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("keine Anzeige")
        self.root.withdraw()
        self.restarts = []
        self.updater = updater_module.Updater(self.root, "2.15", self.restarts.append)
        self.shown = []

    def tearDown(self):
        if hasattr(self, "root"):
            tests.release_root(self.root, owner=self)

    def offer(self, version="2.16", answer=True, installable=True, **kwargs):
        target = (Path("/x/Morsetrainer.exe"), update.WINDOWS_ASSET)
        with mock.patch.object(updater_module.Updater, "can_install", return_value=installable), \
                mock.patch.object(update, "installed", return_value=target), \
                mock.patch.object(updater_module.UpdateDialog, "ask", return_value=answer) as asked:
            outcome = self.updater.offer(version, "Neu.", self.shown.append, **kwargs)
        return outcome, asked.call_count

    def test_download_install_and_restart(self):
        with mock.patch.object(update, "download", return_value=Path("/x/new")) as download, \
                mock.patch.object(update, "install") as install:
            outcome, asked = self.offer(prepare=lambda: ["--join", "1234"])
            self.assertEqual((outcome, asked), (updater_module.STARTED, 1))
            self.assertTrue(self.wait(lambda: self.restarts))
        self.assertEqual(download.call_args[0][:3], ("2.16", Path("/x/Morsetrainer.exe"), update.WINDOWS_ASSET))
        install.assert_called_once_with(Path("/x/new"), Path("/x/Morsetrainer.exe"))
        self.assertEqual(self.restarts, [["--join", "1234"]])
        self.assertIn("installiert", self.shown[-1])

    def test_failed_download_says_where_to_get_it(self):
        failed = []
        with mock.patch.object(update, "download", side_effect=update.UpdateError("offline")):
            self.offer(failed=lambda: failed.append(True))
            self.assertTrue(self.wait(lambda: failed))
        self.assertEqual(self.restarts, [])
        self.assertIn("offline", self.shown[-1])
        self.assertIn("releases/tag/v2.16", self.shown[-1])
        self.assertFalse(self.updater.busy)

    def test_ask_only_once_and_only_for_newer(self):
        self.assertEqual(self.offer("2.15"), (None, 0))
        self.assertEqual(self.offer("2.14"), (None, 0))
        self.assertEqual(self.offer("2.16", answer=False), (updater_module.DECLINED, 1))
        self.assertEqual(self.offer("2.16"), (None, 0))  # nicht gleich noch einmal
        self.assertEqual(self.restarts, [])

    def test_from_source_only_a_hint(self):
        self.assertEqual(self.offer(installable=False), (updater_module.HINT, 0))
        self.assertIn("releases/tag/v2.16", self.shown[-1])

    def test_ask_returns_when_main_window_is_destroyed(self):
        """Schließt man das Hauptfenster bei offenem Dialog, darf ask nicht ewig warten."""
        root = tk.Tk()
        dialog = updater_module.UpdateDialog(root, "2.16", "Neu.")
        root.after(100, root.destroy)
        hung = []
        root.after(3000, lambda: (hung.append(True), dialog.answer.set("hang")))  # Notbremse
        self.assertFalse(dialog.ask())
        self.assertEqual(hung, [])

    def test_focus_is_not_on_the_update_button(self):
        """Eine Leertaste beim Erscheinen darf kein Update starten: der Fokus liegt auf dem Fenster."""
        from tkinter import ttk
        with mock.patch.object(ttk.Button, "focus_set") as on_button:
            dialog = updater_module.UpdateDialog(self.root, "2.16", "Neu.")
        try:
            on_button.assert_not_called()
        finally:
            dialog.top.destroy()

    def test_dialog_shows_and_announces_what_is_new(self):
        from morsetrainer.widgets import announcer
        notes = "- **Am Stück:** Optionsfelder.\n- **Hilfe:** Suche toleranter."
        with mock.patch.object(announcer, "say") as say:
            dialog = updater_module.UpdateDialog(self.root, "2.16", "Version 2.16 ist erschienen, du hast 2.15.", notes)
        try:
            spoken = say.call_args.args[0]
            self.assertIn("du hast 2.15", spoken)
            self.assertIn("Neu: Am Stück, Hilfe.", spoken)
            self.assertIn("Enter: jetzt aktualisieren", spoken)
            self.assertEqual(dialog.top.title(), "Update verfügbar")
            frame = dialog.top.winfo_children()[0]
            text = [w for box in frame.winfo_children() for w in box.winfo_children() if isinstance(w, tk.Text)][0]
            self.assertIn("Am Stück: Optionsfelder.", text.get("1.0", "end"))
            self.assertNotIn("**", text.get("1.0", "end"))
            self.assertIn("bold", text.tag_names("1.2"))
            self.assertTrue(dialog.top.bind("<Escape>") and dialog.top.bind("<Return>"))
            dialog._escape()  # Esc
            self.assertEqual(dialog.answer.get(), "no")
            self.assertFalse(dialog.ask())
            self.assertFalse(dialog.top.winfo_exists())
        finally:
            dialog.close()

    def test_dialog_fits_a_small_screen_with_buttons_inside(self):
        notes = "\n".join(f"- **Punkt {n}:** Eine längere Neuerung, die einige Zeilen im Fenster braucht." for n in range(30))
        dialog = updater_module.UpdateDialog(self.root, "2.16", "Version 2.16 ist erschienen, du hast 2.15.", notes)
        try:
            for width, height in ((1024, 600), (800, 480)):
                dialog.fit_to_screen(width, height)
                self.assertLessEqual(dialog.top.winfo_reqheight(), height - 2 * updater_module.SCREEN_GAP)
                self.assertLessEqual(dialog.top.winfo_reqwidth(), width - 2 * updater_module.SCREEN_GAP)
            self.assertGreaterEqual(int(dialog.notes_text.cget("height")), updater_module.MIN_TEXT_LINES)
        finally:
            dialog.close()

    def test_dialog_shows_enter_and_escape_hint(self):
        dialog = updater_module.UpdateDialog(self.root, "2.16", "Neu.")
        try:
            labels = [str(w.cget("text")) for w in dialog.buttons.winfo_children() if w.winfo_class() in ("Label", "TLabel")]
            self.assertIn("Enter: jetzt aktualisieren. Escape: später.", labels)
        finally:
            dialog.close()

    def test_dialog_yes_shows_progress_and_failure(self):
        from morsetrainer.widgets import announcer
        with mock.patch.object(announcer, "say") as say:
            dialog = updater_module.UpdateDialog(self.root, "2.16", "Neu.")
            dialog.answer.set("yes")  # Enter
            self.assertTrue(dialog.ask())
            dialog.show_progress("Lade Version 2.16… 40 %", 40)
            self.assertEqual(dialog.progress["value"], 40)
            dialog.show_failed("Update fehlgeschlagen: offline.")
        self.assertEqual(say.call_args.args[0], "Update fehlgeschlagen: offline.")
        self.assertEqual(dialog.progress_var.get(), "Update fehlgeschlagen: offline.")
        dialog._escape()  # Esc schließt nach dem Fehler
        self.assertFalse(dialog.top.winfo_exists())

    def wait(self, condition, timeout=3.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.root.update()
            if condition():
                return True
            time.sleep(0.02)
        return False


class StartupCheckTest(AppTestCase):
    def check(self, latest, outcome=None):
        side_effect = update.UpdateError("offline") if latest is None else None
        result = None if latest is None else (latest, "")
        with mock.patch.object(update, "latest_release", return_value=result, side_effect=side_effect), \
                mock.patch.object(self.app.updater, "offer", return_value=outcome) as offer:
            self.app.update_checked = False
            self.app.check_for_update()
            end = time.monotonic() + 3
            while not self.app.update_checked and time.monotonic() < end:
                self.root.update()
                time.sleep(0.02)
        self.assertTrue(self.app.update_checked)
        return offer

    def test_offline_stays_quiet(self):
        offer = self.check(None)
        offer.assert_not_called()
        self.assertEqual(self.app.update_var.get(), "")

    def test_same_version_stays_quiet(self):
        self.check(app_module_version()).assert_not_called()

    def test_newer_release_is_offered_and_a_no_is_remembered(self):
        offer = self.check("99.0", outcome=updater_module.DECLINED)
        self.assertEqual(offer.call_args[0][0], "99.0")
        self.assertEqual(self.app.update_declined, "99.0")
        self.assertIn("99.0 verfügbar", self.app.update_var.get())
        self.app._save_state()
        self.assertEqual(self.app._load_state()["update_declined"], "99.0")
        self.assertEqual(self.app._load_state()["update_declined_on"], date.today().isoformat())
        self.check("99.0").assert_not_called()  # abgelehnt: nur der Hinweis unten
        self.root.update()
        self.assertEqual(self.app.update_button.winfo_manager(), "pack")

    def test_check_result_is_complete_when_the_version_key_appears(self):
        """_await_update_check wartet auf „version“: Die Neuerungen müssen vorher da sein,
        sonst fehlen sie im Fenster, wenn die Abfrage genau dazwischen kommt."""
        seen = {}

        def await_check(result):
            seen["result"] = result
        with mock.patch.object(update, "latest_release", return_value=("99.0", "- **Neu:** etwas")), \
                mock.patch.object(self.app, "_await_update_check", await_check):
            self.app.check_for_update()
            end = time.monotonic() + 3
            while "version" not in seen.get("result", {}) and time.monotonic() < end:
                time.sleep(0.01)
        self.assertEqual(list(seen["result"]), ["notes", "version"])  # Reihenfolge des Eintragens

    def test_asks_again_after_a_week(self):
        self.app.update_declined = "99.0"
        self.app.update_declined_on = date.today() - timedelta(days=app_module.UPDATE_ASK_AGAIN_DAYS - 1)
        self.check("99.0").assert_not_called()
        self.app.update_declined_on = date.today() - timedelta(days=app_module.UPDATE_ASK_AGAIN_DAYS)
        self.check("99.0").assert_called_once()

    def test_a_declined_date_in_the_future_does_not_silence_the_offer(self):
        """„Später“ bei vorgehender Uhr gespeichert: nach dem Richtigstellen kommt das Angebot wieder."""
        self.app.update_declined = "99.0"
        self.app.update_declined_on = date.today() + timedelta(days=400)
        self.check("99.0").assert_called_once()
        self.assertFalse(self.app._update_recently_declined("99.0"))

    def test_footer_button_offers_again(self):
        self.check("99.0", outcome=updater_module.DECLINED)
        with mock.patch.object(self.app.updater, "offer", return_value=updater_module.STARTED) as offer:
            self.app.update_button.invoke()
        self.assertTrue(offer.call_args.kwargs["again"])
        self.root.update()
        self.assertEqual(self.app.update_button.winfo_manager(), "")

    def test_no_question_during_a_running_exercise(self):
        self.app.running_mode = True
        self.check("99.0").assert_not_called()
        self.assertIn("99.0 verfügbar", self.app.update_var.get())
        with mock.patch.object(self.app.updater, "offer") as offer:
            self.app.update_button.invoke()
        offer.assert_not_called()
        self.assertIn("Durchgang beenden", self.app.update_var.get())

    def test_join_after_restart_opens_the_network_tab(self):
        network = self.mode("Netzwerk")
        with mock.patch.object(network, "rejoin") as rejoin:
            self.app.join_network("1234")
        rejoin.assert_called_once_with("1234")
        self.assertIs(self.app._active_mode(), network)

    def test_restart_command_from_source_runs_main(self):
        main = Path(app_module.__file__).resolve().parent.parent / "main.py"
        with mock.patch.object(update.sys, "argv", [str(main)]), \
                mock.patch.object(update, "installed", return_value=None):
            self.assertEqual(update.restart_command(), [update.sys.executable, str(main)])
        with mock.patch.object(update.sys, "argv", ["python -m unittest"]), \
                mock.patch.object(update, "installed", return_value=None):
            self.assertIsNone(update.restart_command())

    def test_restart_now_saves_first(self):
        with mock.patch.object(self.app, "on_close") as close, \
                mock.patch.object(app_module.update, "restart_command", return_value=["morsetrainer"]):
            self.app.restart_now()
        close.assert_called_once()
        self.assertEqual(self.app.restart_command, ["morsetrainer"])

    def test_restart_saves_first(self):
        with mock.patch.object(self.app, "on_close") as close:
            self.app.restart_for_update(("--join", "1234"))
        close.assert_called_once()
        self.assertEqual(self.app.restart_args, ["--join", "1234"])


def app_module_version():
    from morsetrainer import app
    return app.__version__


if __name__ == "__main__":
    unittest.main()
