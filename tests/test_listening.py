"""Eigener Text, Nur zuhören, Wortpause und Umlaute (ohne Ton, ohne Fenster)."""
from pathlib import Path
import sys
import subprocess
import unittest

from morsetrainer.core import words
from morsetrainer.core.morse import char_gap_seconds, word_gap_extra_seconds
from morsetrainer.modes.content import ItemSource


class SendableTest(unittest.TestCase):
    def test_umlauts_are_spelled_out(self):
        self.assertEqual(words.sendable("Grüße, Bär!\nÖl"), ("GRUESSE, BAER\nOEL", "!"))


class OwnTextTest(unittest.TestCase):
    def test_words_in_order_then_end(self):
        source = ItemSource("custom", "KM", text="tnx om  tnx")
        self.assertIsNone(source.problem())
        self.assertEqual([source.next()[0] for _ in range(4)], ["TNX", "OM", "TNX", None])

    def test_empty_text_is_a_problem(self):
        self.assertIsNotNone(ItemSource("custom", "KM", text=" !! ").problem())


class RandomDigitsTest(unittest.TestCase):
    def test_groups_of_learned_digits_only(self):
        source = ItemSource("digits", "KM1234", 5)
        self.assertIsNone(source.problem())
        for _ in range(20):
            text, meaning = source.next()
            self.assertEqual((len(text), set(text) <= set("1234"), meaning), (5, True, ""))
        self.assertIsNotNone(ItemSource("digits", "KM12", 5).problem())


class WordGapTest(unittest.TestCase):
    def test_factor_stretches_whole_word_gap_only(self):
        for fw in (None, 10):
            char = char_gap_seconds(20, fw)
            normal = char + word_gap_extra_seconds(20, fw)
            self.assertAlmostEqual(normal, char * 7 / 3)
            self.assertAlmostEqual(char + word_gap_extra_seconds(20, fw, 3), 3 * normal)


class ImportOrderTest(unittest.TestCase):
    def test_every_mode_module_imports_on_its_own(self):
        """Kein Kreisimport: Jedes Modul lässt sich als erstes laden."""
        root = Path(__file__).resolve().parent.parent
        for path in sorted((root / "morsetrainer" / "modes").glob("*.py")):
            name = "morsetrainer.modes." + path.stem
            done = subprocess.run([sys.executable, "-c", "import tests, " + name], cwd=root,
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, name + ": " + done.stderr[-400:])


if __name__ == "__main__":
    unittest.main()
