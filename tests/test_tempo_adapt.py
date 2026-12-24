"""Mitwachsendes Tempo in Gruppen, Wörtern und Rufzeichen."""
import types
import unittest

from morsetrainer.modes.sequence_mode import SequenceModeFrame as Mode


def fake(rufz=False, wpm=25, fw=12):
    mode = types.SimpleNamespace(tempo=wpm, tempo_fw=fw, tempo_best=None, tempo_clean=[],
                                 tempo_floor=None if rufz else wpm,
                                 _fixed_run=lambda: rufz, _show_tempo=lambda: None)
    return mode


class AdaptTest(unittest.TestCase):
    def test_steps(self):
        mode = fake()
        for correct, clean, expected in ((True, True, 13), (False, True, 10), (True, False, 9), (False, False, 6)):
            Mode._update_tempo(mode, correct, 1, clean)
            self.assertEqual(mode.tempo_fw, expected)

    def test_characters_never_below_set_speed(self):
        mode = fake()
        mode.tempo, mode.tempo_fw = 29, None
        Mode._update_tempo(mode, False, 1, True)
        self.assertEqual((mode.tempo, mode.tempo_fw), (26, None))
        Mode._update_tempo(mode, False, 1, True)
        self.assertEqual((mode.tempo, mode.tempo_fw), (25, 23))

    def test_only_first_attempt(self):
        mode = fake()
        Mode._update_tempo(mode, False, 2, False)
        self.assertEqual(mode.tempo_fw, 12)

    def test_rufz_keeps_its_rule(self):
        mode = fake(rufz=True)
        Mode._update_tempo(mode, True, 1, False)
        self.assertEqual(mode.tempo_fw, 12)
        Mode._update_tempo(mode, False, 1, True)
        self.assertEqual(mode.tempo_fw, 11)

    def test_reached_is_median_of_clean_sequences(self):
        mode = fake()
        self.assertIsNone(Mode._tempo_reached(mode))
        for _ in range(4):
            Mode._update_tempo(mode, True, 1, True)
        self.assertEqual((Mode._tempo_reached(mode), mode.tempo_best), (13, 15))

    def test_reached_in_rufz_is_best(self):
        mode = fake(rufz=True)
        for _ in range(3):
            Mode._update_tempo(mode, True, 1, True)
        self.assertEqual(Mode._tempo_reached(mode), 14)


if __name__ == "__main__":
    unittest.main()
