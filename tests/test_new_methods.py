"""Tests für Hören & Sagen (Sprache, MP3), Klartext/Wendungen und die
Lernkartei. Laufen ohne Stimme und Soundkarte: die Sprachausgabe wird
durch Stille ersetzt."""
import random
import tempfile
import threading
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

import numpy as np

import tests  # noqa: F401  (Pfad und sounddevice-Attrappe)
from morsetrainer import i18n
from morsetrainer.core import koch, mp3, review, speech, stats, words
from morsetrainer.core.morse import MORSE_CODE, SAMPLE_RATE
from morsetrainer.core import qso_text
from morsetrainer.modes import content
from morsetrainer.modes.content import ItemSource
from tests.test_modes import AppTestCase


def fake_synth(text, rate=1.0):
    return np.zeros(int(0.1 * SAMPLE_RATE), dtype=np.float32)


class SpeechTextTest(unittest.TestCase):
    def test_spelling(self):
        self.assertEqual(speech.spoken("DL4YM/P"), "De, Ell, Vier, Üpsilon, Emm, Schrägstrich, Pe")
        self.assertEqual(speech.spoken("(", "nato"), "bitte kommen")  # <KN>
        self.assertEqual(speech.spoken_words("TNX FER 599"), "tnx. fer. Fünf, Neun, Neun")
        self.assertEqual(speech.spoken("TU 73", "nato"), "Tango, Juni-form. Sieben, Drei")
        self.assertEqual(speech.spoken("*"), "Ende der Verbindung")  # <SK>
        self.assertEqual(speech.spoken("+#", "nato"), "Spruchende, Unterbrechung")  # AR, <BK>
        self.assertEqual(speech.spoken("TU =", "nato"), "Tango, Juni-form. Trennung")
        self.assertEqual(speech.spoken("TU =", "nato", lang="en"), "Tango, Uniform. separator")
        self.assertEqual(speech.spoken("+*(#", lang="en"),
                         "end of message, end of contact, over to you only, break")
        for ch in MORSE_CODE:
            self.assertTrue(speech.spoken(ch), ch)  # jedes Zeichen hat eine Ansage

    def test_resample_keeps_duration(self):
        out = speech.resample(np.ones(22050, dtype=np.float32), 22050)
        self.assertEqual(len(out), SAMPLE_RATE)

    def test_english_voice_falls_back_to_the_former_one(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with mock.patch.object(speech, "voice_dirs", lambda: [folder]):
                self.assertIsNone(speech.voice_path("en"))
                for name in ("en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json"):
                    (folder / name).write_bytes(b"")
                self.assertEqual(speech.voice_path("en").name, "en_US-lessac-medium.onnx")  # noch nicht neu geladen
                for name in ("en_US-ljspeech-medium.onnx", "en_US-ljspeech-medium.onnx.json"):
                    (folder / name).write_bytes(b"")
                self.assertEqual(speech.voice_path("en").name, "en_US-ljspeech-medium.onnx")
                self.assertIsNone(speech.voice_path("de"))  # Deutsch hat keine frühere Stimme

    def test_missing_voice_is_reported(self):
        with mock.patch.object(speech, "voice_path", lambda lang="de": None):
            reason = speech.Speaker().available()
        if reason is not None:  # ohne Piper steht dort das
            self.assertIn("nicht verfügbar", reason)

    def test_missing_voice_in_package_asks_for_download(self):
        # Im Paket hilft der Hinweis auf get_voice.sh niemandem.
        import sys
        with mock.patch.object(speech, "voice_path", lambda lang="de": None), \
                mock.patch.dict(sys.modules, {"piper": object()}), \
                mock.patch.object(sys, "frozen", True, create=True):
            reason = speech.Speaker().available()
        self.assertIn("neu herunterladen", reason)
        self.assertNotIn("get_voice", reason)
        with mock.patch.object(speech, "voice_path", lambda lang="de": None), \
                mock.patch.dict(sys.modules, {"piper": object()}):
            self.assertIn("get_voice.sh", speech.Speaker().available())


class PhraseTest(unittest.TestCase):
    def test_phrases_use_morse_chars_and_charset(self):
        for phrase in words.PHRASES:
            self.assertTrue(all(ch == " " or ch in MORSE_CODE for ch in phrase), phrase)
        found = words.phrases_for_charset(koch.lesson_charset(30))
        self.assertTrue(found)
        allowed = set(koch.lesson_charset(30)) | {" "}
        self.assertTrue(all(set(p) <= allowed for p in found))


class ItemSourceTest(unittest.TestCase):
    def test_kinds_stay_in_charset(self):
        random.seed(1)
        charset = koch.lesson_charset(40)
        for kind in ("chars", "groups", "words", "phrases", "qso"):
            source = ItemSource(kind, charset, group_len=4)
            self.assertIsNone(source.problem(), kind)
            for _ in range(30):
                text, _ = source.next()
                self.assertTrue(set(text.replace(" ", "")) <= set(charset), (kind, text))

    def test_problems_are_explained(self):
        self.assertIn("Wendungen", ItemSource("phrases", "KM").problem())
        self.assertIn("Ziffer", ItemSource("calls", "KMURES").problem())
        self.assertIn("fehlen noch", ItemSource("qso", koch.lesson_charset(20)).problem())

    def test_random_chars_may_repeat(self):
        random.seed(2)
        source = ItemSource("chars", "KM")
        picks = [source.next()[0] for _ in range(200)]
        self.assertTrue(any(a == b for a, b in zip(picks, picks[1:])))  # kein starres K M K M

    def test_words_do_not_repeat_directly(self):
        random.seed(3)
        source = ItemSource("words", koch.lesson_charset(30))
        picks = [source.next()[0] for _ in range(100)]
        self.assertFalse(any(a == b for a, b in zip(picks, picks[1:])))


class NumbersContentTest(unittest.TestCase):
    """Inhalt „Zahlen“: Rapporte, Zonen, Nummern, Frequenzen … mit Bedeutung."""

    def test_numbers_have_a_meaning_and_stay_in_the_charset(self):
        random.seed(11)
        for lesson in (30, 35, 40, 41):
            charset = koch.lesson_charset(lesson)
            source = ItemSource("numbers", charset)
            self.assertIsNone(source.problem())
            for _ in range(200):
                text, meaning = source.next()
                self.assertTrue(text and set(text) <= set(charset), (lesson, text))
                self.assertTrue(meaning)

    def test_all_kinds_appear_and_mhz_needs_the_dot(self):
        random.seed(12)
        full = ItemSource("numbers", koch.lesson_charset(41))
        meanings = {full.next()[1] for _ in range(600)}
        self.assertEqual(len(meanings), len(content.NUMBER_KINDS))
        without_dot = ItemSource("numbers", "".join(ch for ch in koch.lesson_charset(41) if ch != "."))
        picks = [without_dot.next() for _ in range(600)]
        self.assertFalse(any("." in text for text, _ in picks))
        self.assertTrue(any("." in text for text, _ in (full.next() for _ in range(600))))

    def test_frequencies_are_in_the_amateur_bands_and_rst_is_common(self):
        random.seed(13)
        source = ItemSource("numbers", koch.lesson_charset(41))
        picks = [source.next() for _ in range(1000)]
        for text, meaning in picks:
            if meaning.startswith("Frequenz in kHz"):
                self.assertTrue(any(low <= int(text) <= high for low, high in content.BAND_RANGES_KHZ), text)
            if meaning == "Rapport":
                self.assertIn(text, qso_text.RST_WEIGHTS)
        self.assertGreater(sum(1 for _, m in picks if m == "Rapport"), 150)

    def test_too_few_digits_are_explained_with_the_first_lesson(self):
        problem = ItemSource("numbers", "KMURESNAP5").problem()
        self.assertIn("vier Ziffern", problem)
        self.assertIn(str(content.first_lesson_with_digits()), problem)
        self.assertIsNone(ItemSource("numbers", "5927").problem())

    def test_numbers_are_plain_text_for_the_statistics(self):
        self.assertIn("numbers", content.PLAIN_TEXT)

    def test_no_direct_repeats(self):
        random.seed(14)
        source = ItemSource("numbers", "59271")
        picks = [source.next()[0] for _ in range(300)]
        self.assertFalse(any(a == b for a, b in zip(picks, picks[1:])))


class Mp3Test(unittest.TestCase):
    def test_writes_mp3(self):
        if mp3.available():
            self.skipTest(mp3.available())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.mp3"
            with mp3.Mp3Writer(path) as writer:
                writer.write(np.zeros(SAMPLE_RATE, dtype=np.float32))
            data = path.read_bytes()
            self.assertGreater(len(data), 1000)
            self.assertTrue(data[:3] == b"ID3" or data[0] == 0xFF)
            self.assertAlmostEqual(writer.seconds, 1.0)


class ReviewBoundaryTest(unittest.TestCase):
    """Die Schwellen der Lernkartei auf den Wert genau, mit festen Zahlen statt der Konstanten
    (Mutationsproben des Test-Prüfers): Wer eine Schwelle verschiebt, soll es hier merken."""
    TODAY = date(2026, 10, 10)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(stats, "STATS_DIR", Path(self.tmp.name))
        self.patch.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.patch.stop)

    def entry(self, box=2, n=100, fluent=100, pn=100, pfluent=100, due=True, decided=False):
        """Eintrag eines fälligen Zeichens in `box` mit den gesammelten Zählern."""
        entry = {"box": box, "n": n, "fluent": fluent, "pn": pn, "pfluent": pfluent, "decided": decided,
                 "dn": pn, "dfluent": pfluent, "day": self.TODAY.isoformat()}
        if due:
            entry["due"] = (self.TODAY - timedelta(days=1)).isoformat()
        return entry

    def decide(self, **kwargs):
        entry = self.entry(**kwargs)
        review._decide("K", entry, self.TODAY)
        return entry

    def test_decision_needs_20_attempts(self):
        self.assertFalse(self.decide(n=19, fluent=19, due=False)["decided"])
        self.assertTrue(self.decide(n=20, fluent=20, due=False)["decided"])

    def test_share_thresholds_85_70_60_percent(self):
        # (Anteil flüssig in Prozent bei 100 Versuchen) -> Fach nach der Entscheidung (Start: Fach 3, Index 2)
        for percent, box, decided in ((100, 3, True), (85, 3, True), (84, 2, False), (70, 2, False),
                                      (69, 1, True), (60, 1, True), (59, 0, True), (0, 0, True)):
            entry = self.decide(n=100, fluent=percent)
            self.assertEqual((entry["box"], entry["decided"]), (box, decided), percent)

    def test_a_shaky_character_never_falls_below_the_first_box(self):
        entry = self.decide(box=0, n=100, fluent=69)
        self.assertEqual((entry["box"], entry["decided"]), (0, True))
        self.assertEqual(self.decide(box=1, n=100, fluent=69)["box"], 0)
        self.assertEqual(self.decide(box=4, n=100, fluent=69)["box"], 3)

    def test_untimed_correct_answers_are_neither_fluent_nor_slow(self):
        # F11-Ansage ohne Zeitlimit: die Antwort ist richtig, sagt aber nichts über die Flüssigkeit.
        e = {"good": 5, "wrong": 0, "untimed": 5, "latencies": [], "assumed_latencies": [], "slow": 0}
        self.assertEqual(review.fluent_count(e), 0)
        e = {"good": 8, "wrong": 0, "untimed": 3, "latencies": [0.5] * 5, "assumed_latencies": [], "slow": 0}
        self.assertEqual(review.fluent_count(e), 5)

    def test_promotion_needs_20_plain_attempts_with_85_percent_fluent(self):
        self.assertEqual(self.decide(pn=19, pfluent=19)["box"], 2)        # zu wenige Zufallszeichen
        self.assertEqual(self.decide(pn=20, pfluent=20)["box"], 3)
        self.assertEqual(self.decide(pn=100, pfluent=84)["box"], 2)     # 84 % aus Zufallszeichen
        self.assertEqual(self.decide(pn=100, pfluent=85)["box"], 3)

    def test_only_a_due_character_moves_up(self):
        entry = self.decide(due=False, n=100, fluent=100)  # ohne Fach: neu, gleich sicher -> erstes Fach
        self.assertEqual(entry["box"], 0)
        # Ein neues Zeichen bekommt auch bei knapp unter „sicher“ sein erstes Fach und einen Termin;
        # die Schonzone (70–85 %) gilt nur für Zeichen, die schon in der Kartei liegen.
        new = self.decide(due=False, n=100, fluent=75, box=0)
        self.assertEqual((new["box"], new["decided"]), (0, True))
        self.assertIn("due", new)
        entry = self.entry(box=2)
        entry["due"] = (self.TODAY + timedelta(days=1)).isoformat()  # erst morgen fällig
        review._decide("K", entry, self.TODAY)
        self.assertEqual((entry["box"], entry["decided"]), (2, False))

    def test_one_decision_per_day(self):
        entry = self.decide(n=100, fluent=100)
        self.assertEqual(entry["box"], 3)
        entry.update(n=200, fluent=0)  # später am Tag schlechter: gilt erst morgen
        review._decide("K", entry, self.TODAY)
        self.assertEqual(entry["box"], 3)

    def test_boxes_come_back_after_1_2_4_8_16_32_days(self):
        for box, days in enumerate((1, 2, 4, 8, 16, 32)):
            entry = self.decide(box=max(box - 1, 0), n=100, fluent=100)
            if box > 0:  # fällig und sicher: ein Fach höher
                self.assertEqual(entry["box"], box)
                self.assertEqual(entry["due"], (self.TODAY + timedelta(days=days)).isoformat())
        top = self.decide(box=5, n=100, fluent=100)
        self.assertEqual(top["box"], 5)  # höher als Fach 6 geht nicht
        self.assertEqual(top["due"], (self.TODAY + timedelta(days=32)).isoformat())
        first = self.decide(box=0, n=100, fluent=0)
        self.assertEqual(first["due"], (self.TODAY + timedelta(days=1)).isoformat())

    def test_without_a_limit_fluent_means_at_most_1_5_seconds(self):
        def fluent(*latencies):
            e = {"good": len(latencies), "wrong": 0, "latencies": list(latencies), "assumed_latencies": [], "slow": 0}
            e["slow"] = sum(review.is_slow(lat, False) for lat in latencies)
            return review.fluent_count(e)
        self.assertEqual(fluent(1.5), 1)
        self.assertEqual(fluent(1.51), 0)
        self.assertEqual(fluent(1.0, 1.5, 1.6, 2.0), 2)

    def test_with_a_limit_the_limit_is_the_threshold(self):
        self.assertFalse(review.is_slow(1.8, False, limit=1.8))
        self.assertTrue(review.is_slow(1.81, False, limit=1.8))
        self.assertTrue(review.is_slow(0.2, True, limit=1.8))   # angenommen ist nie flüssig
        self.assertEqual(review.fluent_cut(None), 1.5)
        self.assertEqual(review.fluent_cut(2.4), 2.4)

    def test_only_8_or_more_different_characters_can_promote(self):
        self.assertFalse(review.can_promote("KMURESN"))
        self.assertTrue(review.can_promote("KMURESNA"))
        self.assertTrue(review.can_promote("KMURESNAK"))   # doppelte zählen einmal
        self.assertFalse(review.can_promote("KKKKKKKKKK"))

    def test_due_chars_weigh_double_and_focused_chars_fourfold(self):
        from morsetrainer.core.weighting import CharPicker
        today = date.today()
        review._save({"K": {"box": 0, "due": "2000-01-01"}, "M": {"box": 0, "due": (today + timedelta(days=9)).isoformat()},
                      "R": {"box": 0, "due": (today + timedelta(days=9)).isoformat()}})
        self.addCleanup(review.focus.clear)
        weights = dict(zip("KMR", CharPicker("KMR", weighted=True).weights()))
        self.assertAlmostEqual(weights["K"] / weights["M"], 2.0)
        review.focus.add("K")
        review.focus.add("R")
        weights = dict(zip("KMR", CharPicker("KMR", weighted=True).weights()))
        self.assertAlmostEqual(weights["K"] / weights["M"], 4.0)
        self.assertAlmostEqual(weights["R"] / weights["M"], 4.0)


class ReviewDueTest(unittest.TestCase):
    """Hochstufen nur mit Versuchen ab dem Termin; verbrauchte Zähler zählen nicht erneut."""
    TODAY = date(2026, 12, 18)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(stats, "STATS_DIR", Path(self.tmp.name))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _entry(self, **fields):
        review._save({"K": {"box": 3, "due": self.TODAY.isoformat(), **fields}})

    def _update(self, good, wrong, day=None, promote=True):
        per_char = {"K": {"good": good, "wrong": wrong, "slow": 0}}
        return review.update(per_char, promote=promote, today=day or self.TODAY)["K"]

    def test_old_hits_do_not_promote_a_forgotten_character(self):
        self._entry()
        self._update(30, 0, day=self.TODAY - timedelta(days=2))
        self.assertEqual(self._update(0, 5)["box"], 3)

    def test_due_attempts_boundary_and_collection_over_days(self):
        self._entry()
        self._update(30, 0, day=self.TODAY - timedelta(days=2))
        self.assertEqual(self._update(7, 0)["box"], 3)
        self.assertEqual(self._update(1, 0, day=self.TODAY + timedelta(days=1))["box"], 4)

    def test_due_share_must_be_sure(self):
        self._entry()
        self._update(100, 0, day=self.TODAY - timedelta(days=2))
        self.assertEqual(self._update(6, 2)["box"], 3)

    def test_unpromoting_attempts_do_not_count_as_due(self):
        self._entry()
        self._update(30, 0, day=self.TODAY - timedelta(days=2))
        self.assertEqual(self._update(8, 0, promote=False)["box"], 3)

    def test_counters_of_an_old_decision_are_not_counted_again(self):
        old = {"decided": True, "n": 30, "fluent": 30, "pn": 30, "pfluent": 30}  # Stand bis 2.93
        for day in ("2026-12-10", self.TODAY.isoformat()):
            self._entry(day=day, **old)
            entry = self._update(0, 1)
            self.assertEqual((entry["box"], entry["n"], entry["pn"]), (3, 1, 1), day)

    def test_undecided_old_counters_are_kept(self):
        self._entry(day="2026-12-10", decided=False, n=12, fluent=12, pn=12, pfluent=12)
        self.assertEqual(self._update(1, 0)["n"], 13)

    def test_halving_never_raises_the_share(self):
        self._entry()
        review._save({"K": {"box": 2, "due": (self.TODAY + timedelta(days=5)).isoformat()}})
        entry = self._update(34, 7)  # 82,9 %
        self.assertEqual((entry["n"], entry["fluent"], entry["pn"], entry["pfluent"]), (21, 17, 21, 17))

    def test_many_unpromoting_attempts_do_not_block_the_promotion(self):
        self._entry()
        for days in range(20, 0, -1):
            self._update(8, 0, day=self.TODAY - timedelta(days=days), promote=False)
            self._update(2, 0, day=self.TODAY - timedelta(days=days))
        self.assertEqual(self._update(10, 0)["box"], 4)

    def test_session_promotes_only_with_8_different_characters(self):
        for charset, box in (("KMURESN", 2), ("KMURESNA", 3)):
            review._save({"K": {"box": 2, "due": date.today().isoformat()}})
            session = stats.SessionStats("network", charset, 20, 600, review_promote=True,
                                         config_extra={"content": "groups"})
            for _ in range(20):
                session.record_char("K", "K", True, 0.5, 20.0, latency=0.5)
            session.finalize()
            self.assertEqual(review.load()["K"]["box"], box, charset)

    def test_recovered_run_keeps_its_content_kind(self):
        session = stats.SessionStats("network", "KMURESNA", 20, 600, config_extra={"content": "calls"})
        for _ in range(20):
            session.record_char("K", "K", True, 0.5, 20.0, latency=0.5)
        self.assertEqual(stats.recover_unfinished(now=datetime.now() + timedelta(hours=3)), 1)
        self.assertEqual(review.load(), {})

    def test_broken_due_counters_are_dropped(self):
        for broken in ({"dn": "x", "dfluent": 1}, {"dn": 9}):
            self._entry(**broken)
            self.assertEqual(self._update(1, 0)["dn"], 1, broken)


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(stats, "STATS_DIR", Path(self.tmp.name))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    @staticmethod
    def _chars(**results):
        """Zeichen=(richtig, falsch[, angenommen[, langsam]]) -> per_char wie
        SessionStats (Latenzen: flüssig 0,6 s, langsam 3 s, angenommen 2 s)."""
        out = {}
        for ch, (good, wrong, *rest) in results.items():
            assumed, slow = (rest + [0, 0])[:2]
            fast = good - assumed - slow
            out[ch] = {"good": good, "wrong": wrong, "assumed_latencies": [2.0] * assumed,
                       "latencies": [0.6] * fast + [3.0] * slow + [2.0] * assumed}
        return out

    def test_leitner_boxes(self):
        today = date(2026, 9, 27)
        tomorrow = today + timedelta(days=1)
        data = review.update(self._chars(K=(20, 0), M=(12, 8), U=(10, 0)), promote=True, today=today)
        self.assertEqual((data["K"]["box"], data["K"]["due"]), (0, "2026-09-28"))
        self.assertEqual(data["M"]["due"], "2026-09-28")
        self.assertNotIn("due", data["U"])  # erst 10 Versuche
        data = review.update(self._chars(U=(10, 0)), promote=True, today=tomorrow)
        self.assertEqual(data["U"]["due"], "2026-09-29")  # Versuche über die Tage zusammen
        self.assertEqual(data["U"]["n"], 0)  # nach der Entscheidung beginnt das Sammeln neu
        # Fällig und sicher, aber nur aus Klartext: kein Hochstufen
        data = review.update(self._chars(K=(20, 0)), promote=False, today=tomorrow)
        self.assertEqual(data["K"]["box"], 0)
        # Aus Zufallszeichen: ein Fach weiter (2 Tage), nur einmal am Tag
        review._save({"K": {"box": 0, "due": tomorrow.isoformat()}})
        data = review.update(self._chars(K=(20, 0)), promote=True, today=tomorrow)
        self.assertEqual((data["K"]["box"], data["K"]["due"]), (1, (tomorrow + timedelta(days=2)).isoformat()))
        data = review.update(self._chars(K=(20, 0)), promote=True, today=tomorrow)
        self.assertEqual(data["K"]["box"], 1)

    def test_old_attempts_fade_without_a_decision(self):
        today = date(2026, 9, 27)
        review._save({"K": {"box": 2, "due": today.isoformat()}})
        data = review.update(self._chars(K=(32, 8)), promote=True, today=today)  # 80 %: keine Entscheidung
        self.assertEqual((data["K"]["box"], data["K"]["n"], data["K"]["fluent"]), (2, 20, 16))

    def test_callsigns_and_words_do_not_count(self):
        for mode in ("callsign", "word"):
            session = stats.SessionStats(mode, "KM", 20, 600)
            for _ in range(20):
                session.record_char("K", "K", True, 0.5, 20.0)
            session.finalize()
        self.assertEqual(review.load(), {})

    def test_callsigns_as_content_do_not_count(self):
        for mode in ("continuous", "network"):
            session = stats.SessionStats(mode, "KM", 20, 600, config_extra={"content": "calls"})
            for _ in range(20):
                session.record_char("K", "K", True, 0.5, 20.0)
            session.finalize()
        self.assertEqual(review.load(), {})

    def test_slow_or_assumed_is_not_fluent(self):
        day = date(2026, 9, 27)
        data = review.update(self._chars(K=(10, 0, 0, 5), M=(10, 0, 3)), promote=True, today=day)
        self.assertEqual(data["K"]["fluent"], 5)
        self.assertEqual(data["M"]["fluent"], 7)
        review._save({"R": {"box": 3, "due": day.isoformat()}})
        data = review.update(self._chars(R=(20, 0, 0, 7)), promote=True, today=day)  # 65 %: ein Fach zurück
        self.assertEqual(data["R"]["box"], 2)
        review._save({"R": {"box": 3, "due": day.isoformat()}})
        data = review.update(self._chars(R=(20, 0, 0, 4)), promote=True, today=day)  # 80 %: bleibt, wo es ist
        self.assertEqual(data["R"]["box"], 3)
        self.assertFalse(data["R"]["decided"])

    def test_small_charset_cannot_promote(self):
        self.assertFalse(review.can_promote("KMUR"))
        self.assertTrue(review.can_promote(koch.lesson_charset(8)))

    def test_due_chars_and_weight(self):
        from morsetrainer.core.weighting import CharPicker
        today = date.today()
        storage_data = {"K": {"box": 2, "due": today.isoformat()}, "M": {"box": 0, "due": "2000-01-01"},
                        "R": {"box": 1, "due": (today + timedelta(days=3)).isoformat()}}
        review._save(storage_data)
        self.assertEqual(review.due_chars(), "MK")  # unteres Fach zuerst
        self.assertEqual(review.next_due()[1], "R")
        self.assertEqual(sorted(review.boxed_chars({**storage_data, "+": {"day": "2026-10-03", "n": 2}})),
                         ["K", "M", "R"])  # noch ohne Fach: nicht gelernt
        weights = dict(zip("KMR", CharPicker("KMR", weighted=True).weights()))
        self.assertAlmostEqual(weights["K"], weights["R"] * review.DUE_FACTOR)

    def test_session_updates_review_and_reset_clears_it(self):
        session = stats.SessionStats("group", "KM", 20, 600)
        for _ in range(20):
            session.record_char("K", "K", True, 0.5, 20.0)
        session.finalize()
        self.assertIn("K", review.load())
        stats.reset_all_time()
        self.assertEqual(review.load(), {})

    def test_best_box_and_promotion_events(self):
        day = date(2026, 9, 27)
        review._save({"K": {"box": 2, "due": day.isoformat()}, "M": {"box": 3, "due": day.isoformat()}})
        events = []
        data = review.update(self._chars(K=(20, 0), M=(20, 0, 0, 7)), promote=True, today=day, events=events)
        # K steigt erstmals in Fach 3 (box 3); M fällt zurück, behält aber sein bestes Fach.
        self.assertEqual(events, [{"char": "K", "box": 3, "first": True}])
        self.assertEqual((data["K"]["best_box"], data["K"]["best_day"]), (3, day.isoformat()))
        self.assertEqual((data["M"]["box"], data["M"]["best_box"]), (2, 3))
        self.assertEqual(review.best_box(data["M"]), 3)
        # Wieder hochgestuft auf ein schon erreichtes Fach: kein „erstmals“.
        later = date.fromisoformat(data["M"]["due"])
        events = []
        data = review.update(self._chars(M=(20, 0)), promote=True, today=later, events=events)
        self.assertEqual(events, [{"char": "M", "box": 3, "first": False}])
        self.assertNotIn("best_day", data["M"])

    def test_award_box_only_from_fast_sessions(self):
        day = date(2026, 9, 27)
        review._save({"K": {"box": 2, "best_box": 2, "best_day": "2026-09-01", "due": day.isoformat()},
                      "M": {"box": 2, "due": day.isoformat()}})
        data = review.update(self._chars(K=(20, 0), M=(20, 0)), promote=True, today=day, fast=False)
        # Langsam: das Fach steigt, für die Diplome bleibt das bisherige (alter Eintrag: best_box).
        self.assertEqual((data["K"]["box"], review.award_box(data["K"]), data["K"]["award_day"]),
                         (3, 2, "2026-09-01"))
        later = date.fromisoformat(data["M"]["due"])
        data = review.update(self._chars(M=(20, 0)), promote=True, today=later)
        self.assertEqual((review.award_box(data["M"]), data["M"]["award_day"]), (4, later.isoformat()))

    def test_old_entries_without_best_box(self):
        self.assertEqual(review.best_box({"box": 4}), 4)
        self.assertEqual(review.best_box({}), 0)

    def test_session_log_has_conditions_duration_and_events(self):
        charset = koch.lesson_charset(8)
        session = stats.SessionStats("group", charset, 20, 600, review_promote=True,
                                     config_extra={"lesson": 8, "band": "light"})
        for _ in range(6):
            session.record_char("K", "K", True, 0.5, 20.0, latency=0.5)
        session_id = session.finalize({"first_try_correct": 5, "first_try_total": 6})
        lines = tests.session_lines(session_id)
        self.assertEqual((lines[0]["lesson"], lines[0]["band"]), (8, "light"))
        self.assertEqual(lines[-1]["first_try_correct"], 5)
        self.assertIn("duration_s", lines[-1])
        self.assertEqual(session.review_events, [])  # neues Zeichen: erst morgen hochstufbar

    def test_damaged_entries_are_usable(self):
        review._save({
            "K": {"box": "drei", "best_box": None, "due": "2026-10-01", "day": "2026-10-03", "n": "x",
                  "fluent": 1, "pn": 0, "pfluent": 0, "decided": False},
            "M": {"box": 2, "day": "2026-10-03", "n": 3, "fluent": 3, "pn": 0, "pfluent": 0},  # ohne "decided"
            "R": "kaputt",
        })
        data = review.load()
        self.assertEqual(sorted(data), ["K", "M"])
        self.assertEqual((data["K"]["box"], review.best_box(data["K"])), (0, 0))
        self.assertNotIn("day", data["K"])  # Tageszähler beginnen neu
        self.assertNotIn("day", data["M"])
        per_char = {"K": {"good": 1, "wrong": 0, "latencies": [0.3]}, "M": {"good": 1, "wrong": 0, "latencies": [0.3]}}
        review.update(per_char, today=date(2026, 10, 3))  # kein Fehler


class ListenModeTest(AppTestCase):
    def setUp(self):
        super().setUp()
        self.listen = self.mode("Sprechen")
        self.app.charset_var.set(koch.lesson_charset(40))
        self.patches += [mock.patch.object(speech.speaker, "synth", fake_synth),
                         mock.patch.object(speech.speaker, "available", lambda: None),
                         mock.patch.object(speech.speaker, "voice", object())]
        for patch in self.patches[-3:]:
            patch.start()

    def test_item_flow_hides_solution_until_answer(self):
        from morsetrainer.modes import callsign_mode, listen_mode
        m = self.listen
        m.content_var.set("Rufzeichen")
        m.count_var.set(2)
        # Feste Liste: callsigns.scp liegt nicht im Repo, ein frischer Klon hat sie nicht.
        calls = ([f"DL{n}ABC" for n in range(10)] + [f"DK{n}XY" for n in range(10)]
                 + [f"OE{n}RR" for n in range(10)] + ["DL4YM"], "")
        with mock.patch.object(listen_mode.audio, "play") as play, \
                mock.patch.object(callsign_mode, "load_callsigns", lambda *a, **k: calls):
            m.start()
            self.assertTrue(m.running)
            self.assertIn("Hör zu", m.status_var.get())
            self.assertEqual(m.solution_var.get(), "")
            text = m.current[0]
            m._answer(np.zeros(10, dtype=np.float32), np.zeros(10, dtype=np.float32))
            self.assertEqual(m.solution_var.get(), text)
            self.assertEqual(play.call_count, 2)
            m.stop()
        self.assertFalse(m.running)

    def test_problem_blocks_start(self):
        m = self.listen
        self.app.charset_var.set("KM")
        m.content_var.set("Wendungen")
        m.start()
        self.assertFalse(m.running)
        self.assertIn("Wendungen", m.status_var.get())

    def test_announcement_with_meaning(self):
        m = self.listen
        opts = {"alphabet": "de", "meaning": True, "whole": False, "kind": "words"}
        self.assertEqual(m.announcement("TNX", "thanks – danke", opts), "Te, Enn, Ix. danke")
        opts["meaning"] = False
        self.assertEqual(m.announcement("TNX", "thanks – danke", opts), "Te, Enn, Ix")
        opts["whole"] = True  # als Ganzes: Bedeutung bzw. das Wort selbst
        self.assertEqual(m.announcement("TNX", "thanks – danke", opts), "danke")
        self.assertEqual(m.announcement("NAME", "", opts), "name")
        opts["kind"] = "calls"  # Rufzeichen immer buchstabiert
        self.assertEqual(m.announcement("DL1A", "", opts), "De, Ell, Eins, A")

    def test_announcement_in_english(self):
        m = self.listen
        opts = {"alphabet": "nato", "meaning": True, "whole": False, "kind": "words", "lang": "en"}
        with mock.patch.object(i18n, "LANG", "en"):
            self.assertEqual(m.announcement("TNX", words.WORDS["TNX"], opts), "Tango, November, X-ray. thanks")
            self.assertIs(m.speaker, speech.speaker_for("en"))

    def test_export_writes_mp3(self):
        if mp3.available():
            self.skipTest(mp3.available())
        m = self.listen
        m.content_var.set("Abkürzungen")
        m.count_var.set(5)
        opts = m._options()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uebung.mp3"
            m.cancel_export, m.export_result = False, None
            with mock.patch.object(speech.speaker, "load", lambda: True):
                m._export_worker(path, opts)
            self.assertIn("Gespeichert", m.export_result)
            self.assertGreater(path.stat().st_size, 10000)

    def test_settings_roundtrip(self):
        m = self.listen
        m.content_var.set("Wendungen")
        m.pause_var.set(3.5)
        data = m.settings()
        m.content_var.set("Zeichen")
        m.restore_settings(data)
        self.assertEqual(m.content_var.get(), "Wendungen")
        self.assertEqual(m.pause_var.get(), 3.5)

    def test_always_spelled_in_the_phonetic_alphabet(self):
        m = self.listen
        m.content_var.set("Zeichen")  # geht mit jedem Zeichensatz, auch ohne callsigns.scp
        with mock.patch.object(speech.speaker, "available", lambda: None):
            opts = m._options()
        self.assertEqual(opts["alphabet"], "nato")
        self.assertFalse(hasattr(m, "alphabet_var"))  # keine Auswahl mehr
        opts["kind"] = "calls"
        self.assertTrue(m.announcement("DL1A", "", opts).startswith("Delta"))


class ContinuousContentTest(AppTestCase):
    def test_words_come_with_word_gaps_and_no_lesson(self):
        import contextlib
        from morsetrainer.modes import continuous_mode

        class FakeStream:
            latency = 0.0

            def write(self, block):
                pass

        c = self.mode("Kontinuierlich")
        self.app.charset_var.set(koch.lesson_charset(30))
        c.content = "words"
        c.source = ItemSource("words", koch.lesson_charset(30))
        c.wpm, c.freq, c.fw, c.group_len = 20, 600, None, 5
        c.sent_log, c.running, c.deadline = [], True, None
        c.play_thread = threading.current_thread()  # Wiedergabe hier im Test-Thread
        gaps = []
        real_silence = continuous_mode.silence

        def counting_silence(seconds):
            gaps.append(seconds)
            if len(gaps) == 3:
                c.running = False
            return real_silence(seconds)

        with mock.patch.object(continuous_mode.audio, "output_stream", lambda: contextlib.nullcontext(FakeStream())), \
                mock.patch.object(continuous_mode, "silence", counting_silence):
            c._play_session()
        sent = "".join(e["char"] for e in c.sent_log)
        self.assertTrue(sent and set(sent) <= set(koch.lesson_charset(30)))


class ContinuousPhraseGapTest(AppTestCase):
    def test_phrase_has_word_gaps_inside(self):
        import contextlib
        from morsetrainer.modes import continuous_mode

        class FakeStream:
            latency = 0.0

            def write(self, block):
                pass

        class OnePhrase:
            def next(self):
                return "TNX FER CALL", ""

        c = self.mode("Kontinuierlich")
        c.content, c.source = "phrases", OnePhrase()
        c.wpm, c.freq, c.fw, c.group_len = 20, 600, None, 5
        c.sent_log, c.running, c.deadline = [], True, None
        c.play_thread = threading.current_thread()  # Wiedergabe hier im Test-Thread
        word_gap = continuous_mode.word_gap_extra_seconds(20, None)
        gaps = []
        real_silence = continuous_mode.silence

        def counting_silence(seconds):
            if abs(seconds - word_gap) < 1e-9:
                gaps.append(seconds)
                if len(gaps) == 3:  # 2 in der ersten Wendung, 1 vor der zweiten
                    c.running = False
            return real_silence(seconds)

        with mock.patch.object(continuous_mode.audio, "output_stream", lambda: contextlib.nullcontext(FakeStream())), \
                mock.patch.object(continuous_mode, "silence", counting_silence):
            c._play_session()
        self.assertEqual("".join(e["char"] for e in c.sent_log), "TNXFERCALL")  # Leerzeichen nur als Pause


class ContinuousVaryTest(AppTestCase):
    def test_each_group_gets_its_own_voice(self):
        import contextlib
        from morsetrainer.modes import continuous_mode

        class FakeStream:
            latency = 0.0

            def write(self, block):
                pass

        class Groups:
            def next(self):
                return "ABCDE", ""

        c = self.mode("Kontinuierlich")
        self.assertTrue(continuous_mode.ContinuousModeFrame.uses_vary)
        self.assertIsNotNone(c.vary_var)  # von der App übergeben
        c.content, c.source = "chars", Groups()
        c.wpm, c.freq, c.fw, c.group_len, c.vary, c.band = 20, 600, None, 5, True, None
        c.sent_log, c.running, c.deadline = [], True, None
        c.play_thread = threading.current_thread()
        voices = iter([(18, 520), (22, 690), (19, 610)])
        tones = []
        real_build = continuous_mode.build_samples

        def recording_build(char, wpm, freq, *args):
            tones.append((wpm, freq))
            if len(tones) == 15:
                c.running = False
            return real_build(char, wpm, freq, *args)

        with mock.patch.object(continuous_mode.audio, "output_stream", lambda: contextlib.nullcontext(FakeStream())), \
                mock.patch.object(continuous_mode, "build_samples", recording_build), \
                mock.patch.object(continuous_mode, "vary_voice", lambda wpm, freq: next(voices)):
            c._play_session()
        self.assertEqual(tones[:5], [(18, 520)] * 5)  # eine Gruppe, eine Stimme
        self.assertEqual(tones[5:10], [(22, 690)] * 5)
        self.assertEqual([e["wpm"] for e in c.sent_log[:6]], [18] * 5 + [22])


class StatsTabReviewTest(AppTestCase):
    def test_review_text(self):
        today = date(2026, 9, 27)
        text = self.app._review_text({"K": {"box": 0, "due": "2026-09-27"}}, today)
        self.assertIn("Heute fällig (1): K", text)
        text = self.app._review_text({"K": {"box": 0, "due": "2026-09-28"}}, today)
        self.assertIn("morgen", text)
        self.assertIn("Lernkartei", self.app._review_text({}, today))

    def test_chars_per_box(self):
        data = {"K": {"box": 0, "due": "2026-09-27"}, "5": {"box": 0, "due": "2026-09-27"},
                "A": {"box": 0, "due": "2026-09-27"}, "M": {"box": 2, "due": "2026-10-01"},
                "R": {"box": 9, "due": "2026-10-01"},  # kaputter Wert: ins letzte Fach
                "U": {"box": 1}}  # ohne Fälligkeit: noch nicht in der Kartei
        self.assertEqual(review.by_box(data), ["AK5", "", "M", "", "", "R"])
        lines = self.app._boxes_text(data).split("\n")
        self.assertEqual(len(lines), len(review.INTERVALS))
        self.assertEqual(lines[0].split(), ["Fach", "1", "·", "jeden", "Tag", "A", "K", "5"])
        self.assertTrue(lines[1].endswith("  –"))
        self.assertTrue(lines[2].startswith("Fach 3 · alle 4 Tage"))
        column = len("Fach 6 · alle 32 Tage") + 2  # Zeichen in einer Spalte hinter dem längsten Fach
        self.assertTrue(all(line[column - 1] == " " and line[column] != " " for line in lines), lines)
        self.assertEqual(self.app._boxes_text({}), "")
        full = {ch: {"box": 0, "due": "2026-09-27"} for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
        lines = self.app._boxes_text(full).split("\n")
        self.assertEqual(lines[0].split()[-1], "T")  # 20 Zeichen, dann umgebrochen
        self.assertEqual(lines[1].split(), list("UVWXYZ"))
        self.assertTrue(lines[2].startswith("Fach 2"))


class PlainWordsTest(unittest.TestCase):
    """Klartext: eigene Liste ausgeschriebener Wörter neben den Abkürzungen."""

    def test_list_holds_written_out_words_only(self):
        from morsetrainer.core import words
        self.assertGreaterEqual(len(words.PLAIN_WORDS), 300)
        self.assertTrue(all(w.isalpha() and w.isupper() and len(w) > 1 for w in words.PLAIN_WORDS))
        self.assertNotIn("TNX", words.PLAIN_WORDS)
        # Die ausgeschriebenen Wörter der Abkürzungsliste stehen auch hier.
        written = [w for w, meaning in words.WORDS.items() if not meaning and w.isalpha() and w != "OK"]
        self.assertEqual([w for w in written if w not in words.PLAIN_WORDS], [])

    def test_core_vocabulary_comes_twice_as_often(self):
        import random
        from morsetrainer.core import words
        self.assertLessEqual(words.PLAIN_CORE, set(words.PLAIN_WORDS))
        self.assertTrue(110 <= len(words.PLAIN_CORE) <= 130)
        for word in ("THEIR", "WHICH", "HOMEBREW", "TEST"):  # CW Academy, vorher gefehlt
            self.assertIn(word, words.PLAIN_WORDS)
        self.assertNotIn("FOG", words.PLAIN_WORDS)  # weniger Wetter und Landschaft
        random.seed(3)
        picker = words.WordPicker(["THE", "CAT", "DOG", "SUN"], boost=frozenset({"THE"}))
        drawn = [picker.pick() for _ in range(4000)]
        share = drawn.count("THE") / len(drawn)
        self.assertGreater(share, 0.32)  # ohne Kern 25 %, mit doppeltem Gewicht gut 30 %
        plain = words.WordPicker(["THE", "CAT", "DOG", "SUN"])
        self.assertLess([plain.pick() for _ in range(4000)].count("THE") / 4000, 0.28)

    def test_item_source_and_plain_text(self):
        from morsetrainer.modes.content import PLAIN_TEXT, ItemSource
        source = ItemSource("plain", koch.lesson_charset(41))
        self.assertIsNone(source.problem())
        self.assertFalse(source.has_user_words())
        text, meaning = source.next()
        self.assertIn(text, source.items)
        self.assertEqual(meaning, "")
        self.assertIn("plain", PLAIN_TEXT)  # zählt nicht für die Zeichenstatistik
        self.assertIsNotNone(ItemSource("plain", koch.lesson_charset(9)).problem())  # erst ab Lektion 10
        self.assertIsNone(ItemSource("words", koch.lesson_charset(9)).problem())

