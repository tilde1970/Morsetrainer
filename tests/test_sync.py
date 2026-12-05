"""Abgleich zwischen Geräten über einen Ordner (core/sync.py): zwei
Datenordner spielen zwei Geräte."""
import json
import shutil
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (Attrappe für sounddevice, eigene Datenordner)
from morsetrainer.core import backup, db, stats, storage, sync


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        old = stats.STATS_DIR
        self.addCleanup(setattr, stats, "STATS_DIR", old)
        self.addCleanup(db.close)
        self.folder = self.root / "wolke"
        self.folder.mkdir()
        self.a, self.b = self.device("a"), self.device("b")

    def device(self, name, settings=False):
        data = self.root / name
        data.mkdir()
        sync.save_config(sync.Config(self.folder, settings), data)
        self.use(data)
        self.practise(data, name + " Beginn")
        return data

    def use(self, data):
        db.close()
        stats.STATS_DIR = data / "stats"

    def practise(self, data, text):
        self.use(data)
        db.add_result({"time": "2026-12-05T10:00:00", "mode": "QSO", "text": text})

    def texts(self, data):
        self.use(data)
        return [entry["text"] for entry in db.results()]

    def settings(self, data, **state):
        (data / sync.STATE_NAME).write_text(json.dumps(state), encoding="utf-8")

    def write(self, data):
        self.use(data)
        return sync.write("2.91", data)

    def take_over(self, data):
        self.use(data)
        sync.take_over("2.91", data)

    def check(self, data):
        self.use(data)
        return sync.check(data).kind

    def hand_over(self):
        """A schreibt, B übernimmt."""
        self.assertEqual(self.write(self.a), sync.WRITTEN)
        self.take_over(self.b)

    def test_without_folder_nothing_happens(self):
        sync.save_config(sync.Config(), self.a)
        self.assertIsNone(self.write(self.a))
        self.assertIsNone(self.check(self.a))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_round_trip_without_questions_when_nothing_changed(self):
        self.hand_over()
        self.assertEqual(self.texts(self.b), ["a Beginn"])
        self.assertIsNone(self.check(self.b))
        self.assertIsNone(self.write(self.b))
        self.assertIsNone(self.check(self.a))
        self.assertIsNone(self.write(self.a))

    def test_newer_when_only_the_other_device_practised(self):
        self.hand_over()
        self.practise(self.b, "auf B")
        self.assertEqual(self.write(self.b), sync.WRITTEN)
        self.assertEqual(self.check(self.a), sync.NEWER)
        self.assertTrue((self.folder / sync.PREVIOUS_NAME).is_file())
        self.take_over(self.a)
        self.assertEqual(self.texts(self.a), ["a Beginn", "auf B"])

    def test_conflict_is_not_overwritten_until_accepted(self):
        self.hand_over()
        self.practise(self.a, "auf A")
        self.practise(self.b, "auf B")
        self.assertEqual(self.write(self.b), sync.WRITTEN)
        before = (self.folder / sync.REMOTE_NAME).read_bytes()
        self.assertEqual(self.check(self.a), sync.CONFLICT)
        self.assertEqual(self.write(self.a), sync.FOREIGN)
        self.assertEqual((self.folder / sync.REMOTE_NAME).read_bytes(), before)
        self.use(self.a)
        sync.replace_remote(self.a)
        self.assertEqual(self.write(self.a), sync.WRITTEN)
        self.assertEqual(self.check(self.b), sync.NEWER)

    def test_device_with_unknown_remote_does_not_overwrite_it(self):
        self.write(self.a)
        self.assertEqual(self.check(self.b), sync.CONFLICT)
        self.assertEqual(self.write(self.b), sync.FOREIGN)

    def test_without_database_the_folder_is_left_alone(self):
        self.write(self.a)
        db.close()
        shutil.rmtree(self.a / "stats")
        self.assertIsNone(self.write(self.a))

    def test_unreadable_and_missing_folder(self):
        (self.folder / sync.REMOTE_NAME).write_bytes(b"halb")
        self.assertEqual(self.check(self.a), sync.UNREADABLE)
        self.assertEqual(self.write(self.a), sync.UNREADABLE)
        self.assertEqual((self.folder / sync.REMOTE_NAME).read_bytes(), b"halb")
        shutil.rmtree(self.folder)
        self.assertEqual(self.check(self.a), sync.UNREACHABLE)
        with self.assertRaises(OSError):
            self.write(self.a)

    def test_newer_schema_is_reported(self):
        with zipfile.ZipFile(self.folder / sync.REMOTE_NAME, "w") as archive:
            archive.writestr(backup.MARKER, json.dumps(
                {"format": backup.FORMAT, "sync_id": "x", "schema": db.SCHEMA_VERSION + 1}))
        self.assertEqual(self.check(self.a), sync.TOO_NEW)
        self.assertEqual(self.write(self.a), sync.FOREIGN)

    def test_conflict_copies_are_named(self):
        self.write(self.a)
        self.write(self.a)
        copy = "morsetrainer-abgleich (conflicted copy 2026-12-05).zip"
        shutil.copy(self.folder / sync.REMOTE_NAME, self.folder / copy)
        self.assertEqual(sync.check(self.a).copies, (copy,))

    def _settings_after_take_over(self, with_settings):
        self.settings(self.a, geometry="1x1", shared={"wpm": 22, "freq": 700, "daily_goal": 20})
        self.settings(self.b, geometry="2x2", shared={"wpm": 18, "freq": 500, "daily_goal": 10})
        sync.save_config(sync.Config(self.folder, with_settings), self.b)
        self.hand_over()
        self.assertIsNone(self.check(self.b))
        return json.loads((self.b / sync.STATE_NAME).read_text(encoding="utf-8"))

    def test_learning_settings_always_travel(self):
        state = self._settings_after_take_over(False)
        self.assertEqual(state["shared"], {"wpm": 22, "freq": 500, "daily_goal": 20})
        self.assertEqual(state["geometry"], "2x2")

    def test_other_settings_travel_only_with_the_checkbox(self):
        state = self._settings_after_take_over(True)
        self.assertEqual(state["shared"]["freq"], 700)
        self.assertEqual(state["geometry"], "2x2")

    def test_sync_config_is_not_part_of_the_file(self):
        self.write(self.a)
        with zipfile.ZipFile(self.folder / sync.REMOTE_NAME) as archive:
            self.assertNotIn(sync.CONFIG_NAME, archive.namelist())

    def test_fingerprint_fails_loudly_on_a_broken_database(self):
        db.close()
        (self.a / "stats" / db.DB_FILE_NAME).write_bytes(b"kaputt" * 100)
        with self.assertRaises(OSError):
            sync.fingerprints(self.a)


    def remote(self):
        return (self.folder / sync.REMOTE_NAME).read_bytes()

    def assert_protected(self, data):
        before = self.remote()
        self.assertEqual(self.check(data), sync.CONFLICT)
        self.use(data)
        self.assertEqual(sync.write("2.91", data), sync.FOREIGN)
        self.assertEqual(self.remote(), before)

    def test_set_aside_database_never_replaces_the_remote(self):
        self.hand_over()
        db.close()
        (self.a / "stats" / db.DB_FILE_NAME).write_bytes(b"kaputt" * 100)
        self.use(self.a)
        db.add_result({"time": "2026-12-05T12:00:00", "mode": "QSO", "text": "neu"})
        db.close()  # danach weiß db.aside_file nichts mehr davon
        db.aside_file = None
        self.assert_protected(self.a)

    def test_deleted_database_never_replaces_the_remote(self):
        self.hand_over()
        db.close()
        shutil.rmtree(self.a / "stats")
        self.practise(self.a, "leer angefangen")
        self.assert_protected(self.a)

    def test_old_backup_restored_by_hand_asks_first(self):
        self.write(self.a)
        old = self.root / "alt.zip"
        backup.export_data(old, "2.91", self.a)
        self.practise(self.a, "später")
        self.write(self.a)
        self.use(self.a)
        backup.import_data(old, "2.91", self.a)
        self.assert_protected(self.a)

    def test_branched_remote_is_a_conflict_not_newer(self):
        self.hand_over()
        self.practise(self.a, "auf A")
        self.write(self.a)
        first = self.remote()
        self.take_over(self.b)
        self.practise(self.b, "auf B")
        self.write(self.b)
        # Konfliktkopie: Im Ordner gewinnt wieder A, ohne den Stand von B zu kennen.
        self.practise(self.a, "auf A, später")
        self.use(self.a)
        sync.replace_remote(self.a)
        (self.folder / sync.REMOTE_NAME).write_bytes(first)
        self.assertEqual(self.check(self.b), sync.CONFLICT)

    def test_interrupted_export_may_be_repeated(self):
        self.write(self.a)
        self.practise(self.a, "mehr")
        with mock.patch.object(backup, "export_data", side_effect=OSError("voll")), self.assertRaises(OSError):
            self.write(self.a)
        self.assertIsNone(self.check(self.a))
        self.assertEqual(self.write(self.a), sync.WRITTEN)

    def test_failed_copy_keeps_the_previous_file(self):
        self.write(self.a)
        self.practise(self.a, "eins")
        self.write(self.a)
        previous = (self.folder / sync.PREVIOUS_NAME).read_bytes()
        self.practise(self.a, "zwei")
        with mock.patch.object(sync.shutil, "copyfile", side_effect=OSError("voll")), self.assertRaises(OSError):
            self.write(self.a)
        self.assertEqual((self.folder / sync.PREVIOUS_NAME).read_bytes(), previous)

    def test_failed_take_over_leaves_everything(self):
        self.write(self.a)
        self.settings(self.a, shared={"wpm": 22})
        self.practise(self.a, "mehr")
        self.write(self.a)
        self.settings(self.b, shared={"wpm": 18})
        with mock.patch.object(storage, "write_json_atomic", side_effect=OSError("voll")), self.assertRaises(OSError):
            self.take_over(self.b)
        self.assertEqual(self.texts(self.b), ["b Beginn"])
        self.assertEqual(json.loads((self.b / sync.STATE_NAME).read_text())["shared"], {"wpm": 18})

    def test_failure_after_replacing_is_reported_as_replaced(self):
        self.write(self.a)
        with mock.patch.object(sync, "save_config", side_effect=OSError("voll")), self.assertRaises(sync.Replaced):
            self.take_over(self.b)
        self.assertEqual(self.texts(self.b), ["a Beginn"])

    def test_copies_before_take_over_are_kept_longer(self):
        self.write(self.a)
        for number in range(5):
            self.take_over(self.b)
            self.practise(self.a, str(number))
            self.write(self.a)
        self.assertEqual(len(list(self.b.glob("vor-abgleich-*.zip"))), 5)
        self.assertEqual(list(self.b.glob("vor-import-*.zip")), [])

    def test_replaced_side_is_kept(self):
        self.write(self.a)
        self.use(self.b)
        sync.replace_remote(self.b)
        self.assertEqual(len(list(self.b.glob("vor-konflikt-*.zip"))), 1)

    def test_newer_program_is_never_replaced(self):
        with zipfile.ZipFile(self.folder / sync.REMOTE_NAME, "w") as archive:
            archive.writestr(backup.MARKER, json.dumps(
                {"format": backup.FORMAT, "sync_id": "x", "schema": db.SCHEMA_VERSION + 1}))
        with self.assertRaises(backup.BackupError):
            sync.replace_remote(self.a)

    def test_missing_remote_is_not_recreated_silently(self):
        self.write(self.a)
        (self.folder / sync.REMOTE_NAME).unlink()
        self.assertEqual(self.check(self.a), sync.MISSING)
        self.assertEqual(self.write(self.a), sync.MISSING)
        sync.replace_remote(self.a)
        self.assertEqual(self.write(self.a), sync.WRITTEN)

    def test_placeholder_counts_as_unreadable(self):
        (self.folder / (sync.REMOTE_NAME + sync.PLACEHOLDER_SUFFIX)).write_bytes(b"x")
        self.assertEqual(self.check(self.a), sync.UNREADABLE)
        self.assertEqual(self.write(self.a), sync.UNREADABLE)

    def test_damaged_config_is_reported(self):
        (self.a / sync.CONFIG_NAME).write_text("{halb", encoding="utf-8")
        self.assertEqual(self.check(self.a), sync.BROKEN)

    def test_stale_temporary_files_are_removed(self):
        stale = self.folder / (sync.REMOTE_NAME + ".tmp123")
        stale.write_bytes(b"x")
        os.utime(stale, (0, 0))
        self.write(self.a)
        self.assertFalse(stale.exists())

    def _only_settings_changed(self, with_settings):
        self.settings(self.a, shared={"wpm": 20, "freq": 600})
        self.settings(self.b, shared={"wpm": 20, "freq": 600})
        sync.save_config(sync.Config(self.folder, with_settings), self.a)
        self.hand_over()
        self.take_over(self.a) if self.write(self.b) else None
        self.settings(self.b, shared={"wpm": 20, "freq": 800})
        self.assertEqual(self.write(self.b), sync.WRITTEN)
        self.practise(self.a, "auf A")
        self.assertIsNone(self.check(self.a))
        self.assertEqual(self.write(self.a), sync.WRITTEN)
        self.assertEqual(self.texts(self.a)[-1], "auf A")
        return json.loads((self.a / sync.STATE_NAME).read_text())["shared"]["freq"]

    def test_foreign_settings_alone_are_no_conflict(self):
        self.assertEqual(self._only_settings_changed(False), 600)

    def test_foreign_settings_are_taken_with_the_checkbox(self):
        self.assertEqual(self._only_settings_changed(True), 800)

    def test_fingerprint_covers_every_table(self):
        self.use(self.a)
        db.add_result({"time": "t", "mode": "m"})
        tables = {row[0] for row in sync._query(self.a / "stats" / db.DB_FILE_NAME,
                                                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertEqual(tables - {"digests", "meta"}, set(sync.TABLES))

if __name__ == "__main__":
    unittest.main()
