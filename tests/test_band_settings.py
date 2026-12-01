"""Tests für die zentralen Bandbedingungen (core/band.py, widgets/band_settings.py):
einstellen an einer Stelle, in den Reitern nur an/aus."""
import unittest
from unittest import mock

import tests  # noqa: F401  (Pfad und sounddevice-Attrappe)
from morsetrainer.core import band
from morsetrainer.modes import network_mode, sequence_mode
from morsetrainer.widgets.band_settings import level_text, toggle_value
from tests.test_modes import AppTestCase


class SpecTest(unittest.TestCase):
    def test_preset_rank_is_the_hardest_level_reached(self):
        self.assertEqual(band.preset_rank(band.spec_from_preset("medium")), "medium")
        spec = band.spec_from_preset("medium")
        spec["levels"]["noise"] = 0.5  # weniger Rauschen als mittel, mehr als leicht
        self.assertEqual(band.preset_rank(spec), "light")
        spec["levels"].update(ssb=1.0, chirp=1.0)  # Zusätzliches hebt die Stufe nicht
        self.assertEqual(band.preset_rank(spec), "light")
        self.assertIsNone(band.preset_rank({"levels": {"ssb": 1.0}, "gain": 1.0}))
        self.assertIsNone(band.preset_rank(None))

    def test_low_pitch_costs_signal_only_without_narrow_filter(self):
        self.assertAlmostEqual(band.pitch_loss_db(300), 3.0, delta=0.1)
        self.assertLess(band.pitch_loss_db(400), 0.5)
        self.assertEqual(band.pitch_loss_db(600), 0.0)
        self.assertEqual(band.pitch_loss_db(800), 0.0)  # höher wird es nicht lauter
        self.assertEqual(band.pitch_loss_db(300, 500), 0.0)  # das CW-Filter wandert mit
        self.assertEqual(band.pitch_loss_db(None), 0.0)

    def test_compensated_presets_keep_their_level_at_every_pitch(self):
        for preset in band.PRESETS:
            for freq in (300, 350, 400, 500, 600, 1000):
                spec = band.pitch_compensated(band.spec_from_preset(preset), freq)
                self.assertEqual(band.preset_rank(spec, freq), preset, (preset, freq))
                # Nicht mehr ausgeglichen als nötig: höchstens 1 % zu wenig Rauschen.
                credit = band.pitch_loss_db(freq) / 30
                self.assertLessEqual(spec["levels"]["noise"] - (band.PRESETS[preset]["noise"] - credit), 0.01 + 1e-9)
        heavy = band.pitch_compensated(band.spec_from_preset("heavy"), 300)
        self.assertLess(heavy["levels"]["noise"], band.PRESETS["heavy"]["noise"])
        self.assertEqual(band.preset_rank(heavy, 600), "medium")  # bei 600 Hz wäre das leichter
        self.assertEqual(band.preset_rank(band.spec_from_preset("heavy"), 300), "heavy")  # mehr zählt weiter
        filtered = band.spec_from_preset("heavy") | {"filter": 500}
        self.assertEqual(band.pitch_compensated(filtered, 300), filtered)

    def test_clean_spec_drops_junk_and_clamps(self):
        self.assertIsNone(band.clean_spec("medium"))
        self.assertIsNone(band.clean_spec({"levels": []}))
        spec = band.clean_spec({"levels": {"noise": 3, "qrn": True, "boom": 0.5, "qsb": 0.4}, "gain": 99})
        self.assertEqual(spec, {"levels": {"noise": 1.0, "qsb": 0.4}, "gain": band.GAIN_RANGE[1]})
        # JSON kennt auch NaN und Infinity: im Ton hätten sie nichts verloren.
        spec = band.clean_spec({"levels": {"noise": float("nan"), "qrn": float("inf")}, "gain": float("nan")})
        self.assertEqual(spec, {"levels": {}, "gain": 1.0})

    def test_apply_spec_switches_effects_and_gain(self):
        conditions = band.conditions({"levels": {"noise": 0.2}, "gain": 0.5}, 600)
        self.assertTrue(conditions.enabled["noise"])
        self.assertFalse(conditions.enabled["qsb"])
        self.assertEqual((conditions.levels["noise"], conditions.background_gain), (0.2, 0.5))
        band.apply_spec(conditions, None)
        self.assertFalse(any(conditions.enabled.values()))
        self.assertFalse(conditions.active)

    def test_old_tab_settings_become_on_or_off(self):
        self.assertIs(toggle_value("light"), True)
        self.assertIs(toggle_value(None), False)
        self.assertIs(toggle_value({"noise": {"enabled": False, "level": 40}}), False)
        self.assertIs(toggle_value({"noise": {"enabled": True, "level": 40}}), True)
        self.assertIsNone(toggle_value(7))


class LevelsTest(unittest.TestCase):
    """Rauschabstand in dB, Regelung statt Übersteuern, Fading nach Stufe."""

    def test_presets_are_whole_db_steps(self):
        self.assertEqual([round(band.noise_snr_db(band.PRESETS[p]["noise"]), 6) for p in band.PRESETS],
                         [8.0, 2.0, -4.0])
        self.assertAlmostEqual(band.noise_snr_db(1.0), -10.0)
        self.assertAlmostEqual(band.noise_snr_db(0.6, 2.0), 2.0 - 6.0206, places=3)  # doppelte Lautstärke
        self.assertEqual(band.noise_snr_db(0.5, 0.0), float("inf"))

    def test_measured_snr_matches_and_agc_prevents_clipping(self):
        import numpy as np
        for level in (0.05, 0.6, 1.0):
            conditions = band.conditions({"levels": {"noise": level}, "gain": 1.0}, 600)
            # Ohne signalgeführte AGC, die das Rauschen ohne Station hochregelt.
            noise_rms = float(np.sqrt(np.mean(conditions.mix([], band.SAMPLE_RATE, receiver_agc=False) ** 2)))
            _, agc = conditions.noise_and_agc()
            measured = 20 * np.log10(band.SIGNAL_RMS * agc / noise_rms)
            self.assertAlmostEqual(measured, band.noise_snr_db(level), delta=0.5)
            self.assertLessEqual(noise_rms, band.NOISE_RMS_CAP * 1.03)  # 1 s Messzeit schwankt etwas
        # Ein Signal unter dem Rauschen übersteuert nicht.
        tone = band.build_text("KM", 25, 600)
        mixed, _ = band.apply_preset(conditions, tone)
        self.assertLess(float(np.max(np.abs(mixed))), 1.0)

    def test_receiver_agc_raises_noise_in_pauses_only(self):
        # Beim Ton gilt der eingestellte Rauschabstand; in der Pause regelt
        # der Empfänger hoch, das Rauschen wird lauter (höchstens bis zur
        # Signalstärke, höchstens 12 dB).
        import numpy as np
        rate = band.SAMPLE_RATE
        t = np.arange(2 * rate) / rate
        signal = np.zeros(4 * rate, dtype=np.float32)
        signal[:2 * rate] = band.AMPLITUDE * np.sin(2 * np.pi * 600 * t)  # 2 s Ton, dann 2 s Pause
        block = int(rate * band.PRESET_BLOCK_SECONDS)

        def rms(x):
            return float(np.sqrt(np.mean(x.astype(float) ** 2)))
        # 0,4: normal; 0,8: so laut, dass die Rausch-AGC das Signal absenkt.
        for level in (0.4, 0.8):
            conditions = band.conditions({"levels": {"noise": level}, "gain": 1.0}, 600)
            noise_rms, agc = conditions.noise_and_agc()
            out = np.concatenate([conditions.mix([(signal[i:i + block], 0)], block)
                                  for i in range(0, len(signal), block)])
            during = rms(out[rate // 2:2 * rate] - agc * signal[rate // 2:2 * rate])
            pause = rms(out[3 * rate:])
            self.assertAlmostEqual(20 * np.log10(band.SIGNAL_RMS * agc / during), band.noise_snr_db(level),
                                   delta=0.7, msg=level)
            raised = 20 * np.log10(pause / during)
            expected = max(min(20 * np.log10(band.SIGNAL_RMS * agc / noise_rms), band.SIGNAL_AGC_MAX_DB), 0)
            self.assertAlmostEqual(raised, expected, delta=1.0, msg=level)
        # Gleich nach dem Ton noch nicht ganz oben (Loslassen ~0,25 s).
        conditions = band.conditions({"levels": {"noise": 0.4}, "gain": 1.0}, 600)
        out = np.concatenate([conditions.mix([(signal[i:i + block], 0)], block) for i in range(0, len(signal), block)])
        self.assertLess(rms(out[2 * rate:2 * rate + rate // 20]), 0.8 * rms(out[3 * rate:]))

    def test_receiver_agc_runs_on_without_station(self):
        # Contest: Zwischen zwei Anrufern ist kein Signal im Mix. Das Rauschen
        # steigt dann weich an, statt beim Ende der Station abzufallen.
        import numpy as np
        rate = band.SAMPLE_RATE
        block = 960
        tone = band.build_text("TEST", 28, 600)  # endet mit gut 0,1 s Stille
        conditions = band.conditions(dict(band.spec_from_preset("light"), seed=5), 600)
        out = [conditions.mix([(tone[i:i + block], 0)], block) for i in range(0, len(tone) - block + 1, block)]
        quiet = len(out)
        out += [conditions.mix([], block) for _ in range(int(1.5 * rate) // block)]

        def db(first, last):  # Mittel über mehrere Blöcke: Das Rauschen ist nicht geseedet
            return 10 * np.log10(np.mean(np.concatenate(out[first:last]).astype(float) ** 2))
        before, after, late = db(quiet - 5, quiet), db(quiet, quiet + 5), db(len(out) - 5, len(out))
        self.assertGreater(after - before, -1.0)  # kein Abfall am Ende der Station
        self.assertGreater(late - after, 1.0)  # ohne Station regelt der Empfänger hoch

    def test_qsb_depth_per_level(self):
        # Rice-Fading: Je höher der Regler, desto öfter und tiefer die Löcher;
        # „stark“ ist Rayleigh mit gelegentlich sehr tiefen Löchern.
        import numpy as np
        below_6db = {}
        for level in (0.3, 0.5, 0.8):
            shares, deepest = [], []
            for seed in range(4):
                conditions = band.conditions({"levels": {"qsb": level}, "gain": 1.0, "seed": seed}, 600)
                loop = conditions._fading_loop("qsb", conditions.qsb[0])
                db = 20 * np.log10(np.maximum(band.rice_gain(loop, level), 1e-6))
                shares.append(float(np.mean(db < -6)))
                deepest.append(float(db.min()))
            below_6db[level] = float(np.mean(shares))
            if level == 0.8:
                self.assertLess(max(deepest), -20)
        self.assertLess(below_6db[0.3], below_6db[0.5])
        self.assertLess(below_6db[0.5], below_6db[0.8])
        self.assertLess(below_6db[0.3], 0.12)
        self.assertTrue(0.1 < below_6db[0.8] < 0.35, below_6db)

    def test_rice_factor_per_level(self):
        # Feste Werte statt nur der Reihenfolge: „stark“ ist Rayleigh (K = 0).
        self.assertAlmostEqual(band.rice_k(0.8), 0.25, delta=0.05)
        self.assertEqual(band.rice_k(1.0), 0.0)
        # Der Regler wirkt bis zum Ende: kein Bereich mit gleichem K.
        values = [band.rice_k(level / 100) for level in range(50, 101, 5)]
        self.assertTrue(all(a > b for a, b in zip(values, values[1:])), values)
        self.assertAlmostEqual(band.rice_k(0.3), 4.3, delta=0.1)
        self.assertAlmostEqual(band.rice_k(0.5), 1.9, delta=0.1)

    def test_fading_loops_are_seamless_and_same_for_same_seed(self):
        import numpy as np
        loop = band._gauss_loop(5, band.QSB_LOOP_SECONDS, band.QSB_RATE_HZ, band.QSB_BANDWIDTH_HZ)
        steps = np.abs(np.diff(np.concatenate([loop, loop[:1]])))
        self.assertLess(steps[-1], 5 * np.median(steps))  # Übergang am Schleifenende wie überall
        np.testing.assert_array_equal(loop, band._gauss_loop(5, band.QSB_LOOP_SECONDS, band.QSB_RATE_HZ,
                                                             band.QSB_BANDWIDTH_HZ))
        a = band.conditions({"levels": {"qsb": 0.5}, "gain": 1.0, "seed": 9}, 600)
        b = band.conditions({"levels": {"qsb": 0.5}, "gain": 1.0, "seed": 9}, 600)
        np.testing.assert_array_equal(a._fading(0, 48000), b._fading(0, 48000))


class NoiseTextTest(unittest.TestCase):
    def test_no_noise_is_not_shown_as_a_signal_to_noise_ratio(self):
        self.assertEqual(level_text("noise", 0.0), "kein Rauschen")
        self.assertEqual(level_text("noise", 0.5, 0.0), "kein Rauschen")
        self.assertTrue(level_text("noise", 0.5).startswith("S/N"))


class FadeTest(unittest.TestCase):
    def test_noise_fades_in_and_out_but_signs_stay_untouched(self):
        import numpy as np
        conditions = band.conditions(band.spec_from_preset("heavy"), 600)
        tone = band.build_text("E", 20, 600)
        mixed, lead = band.apply_preset(conditions, tone)
        self.assertEqual(float(mixed[0]), 0.0)
        self.assertEqual(float(mixed[-1]), 0.0)
        fade = int(band.PRESET_FADE_SECONDS * band.SAMPLE_RATE)
        self.assertLess(fade, lead * band.SAMPLE_RATE)
        self.assertLess(fade, band.PRESET_LEAD_SECONDS[1] * band.SAMPLE_RATE)
        self.assertLess(float(np.max(np.abs(mixed[:fade // 10]))), float(np.max(np.abs(mixed[fade:2 * fade]))))


class TimeRunsOnTest(unittest.TestCase):
    """Abfragemodi: Fading und Nachbar-QRM laufen zwischen den Sequenzen
    weiter, statt jedes Mal an derselben Stelle zu beginnen."""

    def test_fading_and_qrm_continue_during_the_answer_pause(self):
        import numpy as np
        conditions = band.conditions({"levels": {"qsb": 1.0, "cw_qrm": 0.5}, "gain": 1.0}, 600)
        tone = np.full(4800, 0.5, dtype=np.float32)
        now = [1000.0]
        with mock.patch.object(band.time, "time", lambda: now[0]):
            band.apply_preset(conditions, tone)
            first = (conditions.sample_pos, conditions.cw_qrm_pos)
            now[0] += 7.0  # Antwortpause
            band.apply_preset(conditions, tone)
        self.assertGreater(conditions.sample_pos, first[0] + 6 * band.SAMPLE_RATE)
        self.assertNotEqual(conditions.cw_qrm_pos, first[1] % len(conditions.cw_qrm))
        # Noch nicht gehörter Vorlauf wird nicht übersprungen.
        with mock.patch.object(band.time, "time", lambda: now[0]):
            before = conditions.sample_pos
            conditions.catch_up()
        self.assertEqual(conditions.sample_pos, before)


class NetworkMessageTest(unittest.TestCase):
    def test_spec_travels_with_preset_for_older_versions(self):
        spec = {"levels": {"noise": 0.7, "qsb": 0.9, "qrn": 0.4}, "gain": 1.2}
        fields = network_mode.band_fields(spec)
        self.assertEqual(fields["band"], "medium")
        self.assertEqual(network_mode.message_spec(fields), spec)
        # Schwächer als jede Stufe: ältere Teilnehmer bekommen wenigstens „leicht“.
        self.assertEqual(network_mode.band_fields({"levels": {"ssb": 0.3}, "gain": 1.0})["band"], "light")
        self.assertEqual(network_mode.band_fields(None), {"band": None})
        self.assertIsNone(network_mode.message_spec({"band": None}))

    def test_everyone_hears_the_same_fading(self):
        import numpy as np
        fields = network_mode.band_fields({"levels": {"qsb": 0.8}, "gain": 1.0, "seed": 4711})
        spec = network_mode.message_spec(fields)
        self.assertEqual(spec["seed"], 4711)
        a, b = band.conditions(spec, 600), band.conditions(spec, 600)
        np.testing.assert_allclose(a.station_gain(0, 4800), b.station_gain(0, 4800))
        self.assertNotIn("seed", band.clean_spec({"levels": {}, "seed": -1}))

    def test_message_from_older_trainer_uses_preset(self):
        self.assertEqual(network_mode.message_spec({"band": "heavy"}), band.spec_from_preset("heavy"))
        self.assertIsNone(network_mode.message_spec({"band": ["heavy"]}))


class NetworkCacheTest(AppTestCase):
    def test_band_cache_stays_small(self):
        net = self.mode("Netzwerk")
        for level in range(10):
            net._band({"levels": {"noise": level / 10}, "gain": 1.0}, 600)
        self.assertLessEqual(len(net._band_cache), network_mode.BAND_CACHE_SIZE)


class FilterAndQrmTest(unittest.TestCase):
    """CW-Filter um die eigene Tonhöhe und CW-QRM in wählbarem Abstand."""

    @staticmethod
    def tone(freq, seconds=1.0):
        import numpy as np
        t = np.arange(int(seconds * band.SAMPLE_RATE)) / band.SAMPLE_RATE
        return (0.3 * np.sin(2 * np.pi * freq * t)).astype(np.float32)

    @staticmethod
    def blockwise(conditions, samples, station=0):
        import numpy as np
        block = int(band.SAMPLE_RATE * band.PRESET_BLOCK_SECONDS)
        return np.concatenate([conditions.mix([(samples[i:i + block], station)], len(samples[i:i + block]))
                               for i in range(0, len(samples), block)])

    def test_filter_is_steep(self):
        # 8. Ordnung: QRM „weit“ (300–500 Hz neben der eigenen Tonhöhe) nimmt
        # das 500-Hz-Filter deutlich weg, die Rauschminderung bleibt.
        import numpy as np
        f = np.array([600.0, 900.0, 1000.0, 1100.0])
        db = 20 * np.log10(band.filter_response(500, 600, f))
        self.assertAlmostEqual(db[0], 0.0, places=6)
        self.assertLess(db[1], -12)
        self.assertLess(db[2], -30)
        self.assertAlmostEqual(band.filter_noise_db(500), 5.8, delta=0.3)

    def test_qrn_crashes_are_single_discharges(self):
        # Knackstörung = Folge kurzer Impulse mit Lücken, keine glatte Wolke.
        import numpy as np
        conditions = band.BandConditions(1, seed=4)
        for _ in range(20):
            crash = conditions._make_crash()
            envelope = np.abs(crash)
            self.assertGreater(float(np.mean(envelope < 0.01 * envelope.max())), 0.3)  # viel Stille dazwischen
            # Echte Lücken: mindestens zwei stille 1-ms-Fenster am Stück zwischen den Entladungen.
            ms = band.SAMPLE_RATE // 1000
            peaks = envelope[:len(envelope) // ms * ms].reshape(-1, ms).max(axis=1)
            quiet = peaks < 0.01 * envelope.max()
            loud = np.flatnonzero(~quiet)
            inner = quiet[loud[0]:loud[-1] + 1]
            self.assertTrue(np.any(inner[:-1] & inner[1:]), "keine Lücke von 2 ms zwischen Entladungen")
            crest = envelope.max() / np.sqrt(np.mean(crash.astype(float) ** 2))
            self.assertGreater(crest, 4)

    def test_no_step_on_gain_change(self):
        # Rauschen mitten in einem Ton lauter gestellt bzw. zugeschaltet: Der
        # Pegel gleitet hinüber, die Hüllkurve springt nicht von Block zu Block.
        import numpy as np
        block = int(band.SAMPLE_RATE * band.PRESET_BLOCK_SECONDS)
        # Statt des ungeseedeten Rauschens ein Sinus gleicher Stärke: 1 kHz hat
        # in 5 ms ganze Perioden, der Effektivwert hängt also nicht davon ab,
        # wo die Schleife beginnt (mit Rauschen scheiterte der Test ab und zu).
        t = np.arange(band.SAMPLE_RATE) / band.SAMPLE_RATE
        steady = np.sqrt(2) * np.sin(2 * np.pi * 1000 * t)
        for before, after in ((0.2, 0.9), (None, 0.6)):
            levels = {} if before is None else {"noise": before}
            conditions = band.conditions({"levels": levels, "gain": 1.0}, 600)
            conditions.noise = (steady * np.sqrt(np.mean(conditions.noise.astype(float) ** 2))).astype(np.float32)
            silent = np.zeros(block, dtype=np.float32)
            for _ in range(5):
                previous = conditions.mix([(silent, 0)], block)
            band.apply_spec(conditions, {"levels": {"noise": after}, "gain": 1.0})
            out = conditions.mix([(silent, 0)], block)
            settled = conditions.mix([(silent, 0)], block)  # nächster Block: voller neuer Pegel

            def rms(x):
                return float(np.sqrt(np.mean(x ** 2)))
            quarter = band.SAMPLE_RATE // 200  # 5 ms, ein Viertel der Gleitzeit
            start = rms(out[:quarter])
            # Kein Sprung an der Blockgrenze: Der Anfang liegt nahe am alten
            # Pegel und deutlich unter dem neuen.
            self.assertLess(start, 0.6 * rms(settled), before)
            self.assertLess(start, rms(previous[-quarter:]) * 1.8 + 0.05, before)

    def test_gain_glides_linearly(self):
        # Pegelwechsel gleitet in GAIN_GLIDE_SECONDS linear hinüber; ohne
        # Wechsel bleibt es eine Zahl.
        conditions = band.BandConditions(1, 1)
        glide = int(band.GAIN_GLIDE_SECONDS * band.SAMPLE_RATE)
        self.assertEqual(conditions._smooth("x", 0.0, 2 * glide), 0.0)
        ramp = conditions._smooth("x", 1.0, 2 * glide)
        self.assertEqual(ramp[0], 0.0)
        self.assertAlmostEqual(ramp[glide // 4], 0.25, places=3)
        self.assertEqual(ramp[glide], 1.0)
        self.assertEqual(conditions._smooth("x", 1.0, 2 * glide), 1.0)

    def test_low_pitch_is_shaped_by_the_receiver_filter(self):
        # Ohne schmales Filter dämpft das Empfängerfilter einen sehr tiefen
        # Ton (300 Hz: −3 dB); mit CW-Filter um die Tonhöhe nicht.
        import numpy as np
        rate = band.SAMPLE_RATE
        t = np.arange(rate) / rate

        def tone_level(pitch, spec):
            conditions = band.conditions(spec, pitch)
            tone = (band.AMPLITUDE * np.sin(2 * np.pi * pitch * t)).astype(np.float32)
            out = np.concatenate([conditions.mix([(tone[i:i + 960], 0)], 960) for i in range(0, rate, 960)])
            return float(np.sqrt(np.mean(out[rate // 4:] ** 2)))
        plain = {"levels": {}, "gain": 1.0}
        self.assertAlmostEqual(20 * np.log10(tone_level(300, plain) / tone_level(600, plain)), -3.0, delta=0.3)
        self.assertAlmostEqual(20 * np.log10(tone_level(450, plain) / tone_level(600, plain)), -0.2, delta=0.2)
        narrow = {"levels": {}, "gain": 1.0, "filter": 500}
        self.assertAlmostEqual(20 * np.log10(tone_level(300, narrow) / tone_level(600, narrow)), 0.0, delta=0.3)

    def test_soft_limit_rare_in_presets(self):
        # Contest-ähnlich: eigener Mithörton und eine Gegenstation über dem
        # Band der Stufe – die weiche Begrenzung greift nur selten.
        import numpy as np
        own = band.build_text("CQ TEST DL4YM DL4YM TEST", 28, 600)
        other = band.build_text("DK2AB DK2AB 5NN 14 TU", 26, 650)
        n = max(len(own), len(other))
        mine, theirs = np.zeros(n, np.float32), np.zeros(n, np.float32)
        mine[:len(own)], theirs[:len(other)] = own, other
        for preset in band.PRESETS:
            conditions = band.conditions(dict(band.spec_from_preset(preset), seed=3), 600)
            out = np.concatenate([conditions.mix([(mine[i:i + 960], None), (theirs[i:i + 960], 0)],
                                                 len(mine[i:i + 960])) for i in range(0, n, 960)])
            self.assertLess(float(np.mean(np.abs(out) > 0.9)), 0.012, preset)

    def test_displayed_snr_matches_measured(self):
        # Angezeigter Rauschabstand = gemessener Abstand von Dauerstrich zu
        # Rauschen am Ausgang (ohne Filter, ohne Fading).
        import numpy as np
        f = np.fft.rfftfreq(band.FILTER_FFT_SIZE, 1 / band.SAMPLE_RATE)
        self.assertAlmostEqual(band.NOISE_BANDWIDTH_HZ, band._noise_bandwidth(band._passband_gain(f), f), delta=10)
        seconds = 4
        for level in (0.4, 0.6, 0.8):
            spec = {"levels": {"noise": level}, "gain": 1.0}
            silent = np.zeros(band.SAMPLE_RATE * seconds, dtype=np.float32)
            quiet = band.conditions(spec, 600)  # ohne Station und ohne AGC: Rauschen beim Ton
            noise = np.concatenate([quiet.mix([], 960, receiver_agc=False) for _ in range(len(silent) // 960)])
            t = np.arange(len(silent)) / band.SAMPLE_RATE
            tone = (band.AMPLITUDE * np.sin(2 * np.pi * 600 * t)).astype(np.float32)
            both = self.blockwise(band.conditions(spec, 600), tone)
            signal_rms = np.sqrt(max(np.mean(both ** 2) - np.mean(noise ** 2), 1e-12))
            measured = 20 * np.log10(signal_rms / np.sqrt(np.mean(noise ** 2)))
            self.assertAlmostEqual(measured, band.noise_snr_db(level), delta=1.0, msg=level)

    def test_narrow_filter_passes_own_pitch_and_removes_far_signals(self):
        import numpy as np
        half = band.SAMPLE_RATE // 2
        for width, far_db in ((500, -6), (250, -25)):
            # Ohne Störung: Ein zufälliger Knacker hob sonst ab und zu die Spitze an.
            spec = {"levels": {}, "gain": 1.0, "filter": width}
            own = self.blockwise(band.conditions(spec, 600), self.tone(600))
            far = self.blockwise(band.conditions(spec, 600), self.tone(950))
            self.assertAlmostEqual(float(np.max(np.abs(own[half:]))), 0.3, delta=0.01)
            self.assertLess(20 * np.log10(np.max(np.abs(far[half:])) / 0.3), far_db)
        # 2,4 kHz wie bisher: nichts zusätzlich gefiltert.
        wide = band.conditions({"levels": {"qrn": 0.01}, "gain": 1.0}, 600)
        self.assertIsNone(wide.filter)

    def test_switching_band_off_resets_the_filter(self):
        # QSO und Contest: Bandbedingungen im laufenden Durchgang abgeschaltet
        # (apply_spec(None)) – ein 250-Hz-Filter darf nicht stehen bleiben.
        conditions = band.conditions({"levels": {"qrn": 0.01}, "gain": 1.0, "filter": 250,
                                      "qrm_offset": "zero"}, 600)
        self.assertIsNotNone(conditions.filter)
        band.apply_spec(conditions, None)
        conditions.prepare(600)
        self.assertIsNone(conditions.filter)
        self.assertEqual(conditions.filter_width, 2400)
        self.assertEqual(conditions.qrm_offset, "far")

    def test_own_sidetone_bypasses_the_filter(self):
        import numpy as np
        conditions = band.conditions({"levels": {}, "gain": 1.0, "filter": 250}, 600)  # ohne zufällige Knacker
        out = self.blockwise(conditions, self.tone(1000), station=None)
        # Ungefiltert durch (1000 Hz bei 250-Hz-Filter um 600 Hz), nur 3 dB leiser.
        self.assertAlmostEqual(float(np.max(np.abs(out))), 0.3 * 0.708, delta=0.01)  # −3 dB, nicht die Konstante

    def test_signal_agc_recovers_with_its_time_constant(self):
        # Nach dem Ton steigt die Anhebung mit SIGNAL_AGC_RELEASE_SECONDS
        # (0,25 s): dann 63 % des Wegs zur vollen Anhebung.
        import numpy as np
        conditions = band.BandConditions(1)
        full, boost = 0.5, 2.0
        signal = np.concatenate([np.full(band.SAMPLE_RATE // 10, full), np.zeros(band.SAMPLE_RATE)])
        gain = conditions._signal_agc(signal, boost, full, len(signal))
        after = band.SAMPLE_RATE // 10
        self.assertAlmostEqual(float(gain[after - 1]), 1.0, places=6)
        self.assertAlmostEqual(float(gain[after + band.SAMPLE_RATE // 4]), 1 + (boost - 1) * (1 - np.exp(-1)),
                               delta=0.02)

    def test_agc_boost_ignores_background_gain(self):
        # Die Anhebung richtet sich nach dem Rauschabstand bei Lautstärke
        # 100 %; „Störgeräusche leiser“ darf sie nicht vergrößern.
        import numpy as np
        boosts = []
        for gain in (1.0, 0.5):
            conditions = band.conditions({"levels": {"noise": 0.5}, "gain": gain, "seed": 1}, 600)
            with mock.patch.object(conditions, "_signal_agc", wraps=conditions._signal_agc) as agc:
                conditions.mix([(self.tone(600, 0.1), 0)], 960)
            boosts.append(agc.call_args[0][1])
        self.assertAlmostEqual(boosts[0], boosts[1])
        self.assertAlmostEqual(boosts[0], 10 ** (band.noise_snr_db(0.5) / 20))

    def test_tone_at_600_hz_keeps_its_level(self):
        # Bezug des Tonhöhenausgleichs: 600 Hz ohne Störungen kommt unverändert durch.
        import numpy as np
        conditions = band.conditions({"levels": {}, "gain": 1.0}, 600)
        self.assertAlmostEqual(conditions.pitch_gain, 1.0, places=3)
        t = np.arange(band.SAMPLE_RATE) / band.SAMPLE_RATE
        tone = (band.AMPLITUDE * np.sin(2 * np.pi * 600 * t)).astype(np.float32)
        out = self.blockwise(conditions, tone)
        self.assertAlmostEqual(float(np.max(np.abs(out[band.SAMPLE_RATE // 4:]))), band.AMPLITUDE, delta=0.02)

    def test_filter_takes_away_noise(self):
        import numpy as np
        silent = np.zeros(band.SAMPLE_RATE, dtype=np.float32)
        rms = {}
        for width in band.FILTER_WIDTHS:
            out = self.blockwise(band.conditions({"levels": {"noise": 0.5}, "gain": 1.0, "filter": width}, 600),
                                 silent)
            rms[width] = float(np.sqrt(np.mean(out[4800:] ** 2)))
        for width in (500, 250):
            measured = 20 * np.log10(rms[2400] / rms[width])
            self.assertAlmostEqual(measured, band.filter_noise_db(width), delta=1.0)
        self.assertGreater(band.filter_noise_db(250), band.filter_noise_db(500) + 2)

    def test_narrow_filter_lowers_the_rank(self):
        spec = band.spec_from_preset("medium")
        self.assertEqual(band.preset_rank(spec | {"filter": 2400}), "medium")
        # Mittel (+2 dB) im 500-Hz-Filter rund +8 dB: wie leicht; im 250-Hz-Filter leichter als leicht.
        self.assertEqual(band.preset_rank(spec | {"filter": 500}), "light")
        self.assertIsNone(band.preset_rank(spec | {"filter": 250}))
        heavy = band.spec_from_preset("heavy") | {"filter": 500}
        self.assertEqual(band.preset_rank(heavy), "medium")  # −4 dB im Filter rund +2 dB

    def test_filter_takes_away_the_same_noise_at_every_pitch(self):
        # Das Filter wandert mit der Tonhöhe (wie ein ZF-CW-Filter): Bei tiefem
        # Ton fällt keine Stufe weg, auch nicht mit „Tonhöhe variieren“.
        import numpy as np
        silent = np.zeros(band.SAMPLE_RATE, dtype=np.float32)
        for pitch in (300, 450, 900):
            rms = {}
            for width in (2400, 500):
                spec = {"levels": {"noise": 0.5}, "gain": 1.0, "filter": width}
                out = self.blockwise(band.conditions(spec, pitch), silent)
                rms[width] = float(np.sqrt(np.mean(out[4800:] ** 2)))
            self.assertAlmostEqual(20 * np.log10(rms[2400] / rms[500]), band.filter_noise_db(500), delta=1.0)
        heavy = band.spec_from_preset("heavy") | {"filter": 500}
        self.assertEqual(band.preset_rank(heavy), "medium")

    def test_qrm_lies_in_the_chosen_offset(self):
        import numpy as np
        # Feste Erwartungen, nicht band.QRM_OFFSETS: sonst wandert ein falscher
        # Wert dort unbemerkt in den Test mit.
        for key, (low, high) in {"far": (300, 500), "near": (50, 200), "zero": (0, 15)}.items():
            conditions = band.conditions({"levels": {"cw_qrm": 1.0}, "gain": 1.0, "qrm_offset": key, "seed": 3},
                                         600)
            # Zweierpotenz statt der ganzen Schleife: Deren Länge hat große
            # Primfaktoren, die FFT bräuchte dafür über 1 GB Speicher.
            loop = conditions.cw_qrm[:2 ** 21]
            spectrum = np.abs(np.fft.rfft(loop))
            peak = np.fft.rfftfreq(len(loop), 1 / band.SAMPLE_RATE)[np.argmax(spectrum)]
            # Die Tastung (und gelegentlich Chirp) verschiebt die Spitze um einige Hz.
            self.assertLessEqual(abs(peak - 600), high + 10, key)
            self.assertGreaterEqual(abs(peak - 600), low - 10, key)
        # Abstand im laufenden Durchgang umgestellt: neues QRM.
        before = conditions.cw_qrm
        band.apply_spec(conditions, {"levels": {"cw_qrm": 1.0}, "gain": 1.0, "qrm_offset": "far"})
        conditions.prepare(600)
        self.assertIsNot(conditions.cw_qrm, before)
        self.assertEqual(conditions.cw_qrm_offset, "far")

    def test_cw_qrm_follows_pitch(self):
        # Tonhöhe verstellt (Einstellung, QSO, Run): Zero-Beat bleibt
        # Zero-Beat, „nah“ bleibt nah; derselbe Nachbar, nur verschoben.
        import numpy as np

        def peak(conditions):
            loop = conditions.cw_qrm[:2 ** 21]
            return np.fft.rfftfreq(len(loop), 1 / band.SAMPLE_RATE)[np.argmax(np.abs(np.fft.rfft(loop)))]

        for key, (low, high) in {"zero": (0, 15), "near": (50, 200)}.items():
            conditions = band.conditions({"levels": {"cw_qrm": 1.0}, "gain": 1.0, "qrm_offset": key, "seed": 5},
                                         600)
            first = len(conditions.cw_qrm)
            conditions.prepare(700)
            self.assertLessEqual(abs(peak(conditions) - 700), high + 10, key)
            self.assertGreaterEqual(abs(peak(conditions) - 700), low - 10, key)
            self.assertEqual(len(conditions.cw_qrm), first, key)  # gleicher Text, gleiches Tempo
            # Kleine Abweichung und verstimmte Station: kein Neubau.
            loop = conditions.cw_qrm
            conditions.prepare(703)
            conditions.prepare(780, qrm_freq=700)
            self.assertIs(conditions.cw_qrm, loop)

    def test_same_seed_same_qrm_and_storms(self):
        # Netzwerk: Gleicher Startwert ergibt auf jedem Rechner dasselbe
        # CW-QRM und dieselben Gewitter, Träger und Knacker – auch wenn das
        # Modul random dort anders steht und der QRM-Text verschieden viele
        # Zufallszahlen braucht.
        import random
        import numpy as np
        spec = {"levels": {"cw_qrm": 1.0, "storm": 1.0, "carrier": 1.0, "qrn": 0.5}, "gain": 1.0, "seed": 7}
        heard = []
        for disturb in (0, 1000):
            for _ in range(disturb):  # anderer Rechner: random steht woanders
                random.random()
            conditions = band.conditions(spec, 600)
            conditions.rewind()
            silent = np.zeros(band.SAMPLE_RATE * 3, dtype=np.float32)
            heard.append((conditions.cw_qrm, conditions.storm_start, conditions.carrier_switch,
                          conditions.noise_pos, self.blockwise(conditions, silent)))
        first, second = heard
        np.testing.assert_array_equal(first[0], second[0])
        self.assertEqual(first[1:4], second[1:4])
        np.testing.assert_array_equal(first[4], second[4])
        other = band.conditions(spec | {"seed": 8}, 600)
        self.assertFalse(len(other.cw_qrm) == len(first[0]) and np.array_equal(other.cw_qrm, first[0]))

    def test_cw_qrm_steady_without_qsb(self):
        # Ohne QSB kommt das CW-QRM unverändert durch (kein eigenes Fading);
        # mit QSB schwankt es.
        import numpy as np
        silent = np.zeros(band.SAMPLE_RATE * 2, dtype=np.float32)
        steady = band.conditions({"levels": {"cw_qrm": 1.0}, "gain": 1.0, "seed": 4}, 600)
        steady.rewind()
        out = self.blockwise(steady, silent)
        np.testing.assert_allclose(out, band.soft_limit(steady.cw_qrm[:len(silent)]), atol=1e-6)
        fading = band.conditions({"levels": {"cw_qrm": 1.0, "qsb": 1.0}, "gain": 1.0, "seed": 4}, 600)
        fading.rewind()
        self.assertFalse(np.allclose(self.blockwise(fading, silent), out, atol=1e-3))

    def test_strength_and_fading_are_separate(self):
        import numpy as np
        conditions = band.conditions({"levels": {"strength": 1.0}, "gain": 1.0, "seed": 2}, 600, stations=4)
        gains = [conditions.station_gain(station, 10) for station in range(4)]
        self.assertTrue(all(np.isscalar(gain) for gain in gains))  # ohne QSB kein Verlauf
        self.assertGreater(max(gains) - min(gains), 0.1)
        conditions = band.conditions({"levels": {"qsb": 1.0}, "gain": 1.0, "seed": 2}, 600, stations=4)
        starts = [float(conditions.station_gain(station, 1)[0]) for station in range(4)]
        peaks = [float(np.max(conditions.station_gain(station, 30 * band.SAMPLE_RATE))) for station in range(4)]
        self.assertTrue(all(peak > 0.95 for peak in peaks), (starts, peaks))  # nur Fading, keine Grundstärke

    def test_qrm_fades_with_qsb(self):
        import numpy as np
        conditions = band.conditions({"levels": {"cw_qrm": 1.0, "qsb": 1.0}, "gain": 1.0, "seed": 1}, 600)
        gains = conditions._fading(len(conditions.qsb) - 1, 30 * band.SAMPLE_RATE)  # letzter: CW-QRM
        self.assertLess(float(np.min(gains)), 0.3)
        self.assertAlmostEqual(float(np.max(gains)), 1.0, delta=0.2)

    def test_spec_keeps_valid_filter_and_offset(self):
        spec = band.clean_spec({"levels": {}, "gain": 1.0, "filter": 500, "qrm_offset": "zero"})
        self.assertEqual((spec["filter"], spec["qrm_offset"]), (500, "zero"))
        spec = band.clean_spec({"levels": {}, "gain": 1.0, "filter": 300, "qrm_offset": "beside"})
        self.assertNotIn("filter", spec)
        self.assertNotIn("qrm_offset", spec)
        self.assertNotIn("filter", band.clean_spec({"levels": {}, "gain": 1.0, "filter": True}))
        plain = {"levels": {"noise": 0.5}, "gain": 1.0}
        self.assertNotEqual(band.spec_key(plain), band.spec_key(plain | {"filter": 250}))
        self.assertNotEqual(band.spec_key(plain), band.spec_key(plain | {"qrm_offset": "near"}))


class ExtraInterferenceTest(unittest.TestCase):
    """Weitere Störungen: Gewitter, AGC-Pumpen, Flattern, Träger."""

    @staticmethod
    def run_band(spec, seconds, signal=None, seed=5):
        import numpy as np
        conditions = band.conditions(spec | {"seed": seed}, 600)
        block = 960
        out = [conditions.mix([] if signal is None else [(signal[i * block:(i + 1) * block], 0)], block)
               for i in range(int(seconds * band.SAMPLE_RATE / block))]
        return np.concatenate(out), conditions

    @staticmethod
    def tone(seconds):
        import numpy as np
        t = np.arange(int(seconds * band.SAMPLE_RATE)) / band.SAMPLE_RATE
        return (0.3 * np.sin(2 * np.pi * 600 * t)).astype(np.float32)

    def test_storm_comes_in_bursts(self):
        import numpy as np
        x, _ = self.run_band({"levels": {"storm": 1.0}, "gain": 1.0}, 60)
        second = band.SAMPLE_RATE
        loud = [bool((np.abs(x[i * second:(i + 1) * second]) > 0.05).any()) for i in range(60)]
        self.assertTrue(5 <= sum(loud) <= 40, loud)
        # In Schüben: eine Sekunde mit Knackern hat meist eine Nachbarin mit Knackern.
        neighbours = sum(1 for i in range(1, 59) if loud[i] and (loud[i - 1] or loud[i + 1]))
        self.assertGreater(neighbours, sum(loud) / 2)
        self.assertFalse(any(loud[:3]))  # nicht gleich zu Beginn

    def test_agc_pump_starts_at_the_crash_and_ignores_block_size(self):
        import numpy as np
        crashes = np.zeros(band.SAMPLE_RATE // 5)
        crashes[1000:1100] = 0.5
        gains = []
        for block in (len(crashes), 960, 256):
            conditions = band.BandConditions(1)
            conditions.levels["agc"] = 1.0
            gains.append(np.concatenate([conditions._pump(crashes[i:i + block], len(crashes[i:i + block]))
                                         for i in range(0, len(crashes), block)]))
        for other in gains[1:]:
            np.testing.assert_allclose(other, gains[0], atol=1e-9)
        self.assertEqual(gains[0][999], 1.0)  # vor dem Knacker ungeregelt
        self.assertAlmostEqual(gains[0][1000], 1 - band.AGC_PUMP_MAX_DEPTH)  # genau am Knacker unten
        release = int(band.AGC_PUMP_RELEASE_SECONDS * band.SAMPLE_RATE)
        self.assertAlmostEqual(1 - gains[0][1099 + release], band.AGC_PUMP_MAX_DEPTH / np.e, delta=0.01)

    def test_signal_agc_takes_an_empty_block(self):
        import numpy as np
        conditions = band.BandConditions(1)
        conditions.signal_hold = 0.2
        self.assertEqual(conditions._signal_agc(np.zeros(0), 2.0, 0.5, 0), 1.0)
        self.assertEqual(conditions.signal_hold, 0.2)  # die Spitze bleibt für den nächsten Block

    def test_agc_pumps_after_crashes(self):
        import numpy as np
        tone = self.tone(20)
        pumped, _ = self.run_band({"levels": {"qrn": 1.0, "agc": 1.0}, "gain": 1.0}, 20, tone)
        plain, _ = self.run_band({"levels": {"qrn": 1.0}, "gain": 1.0}, 20, tone)
        window = 480

        def lowest(x):
            return min(float(np.max(np.abs(x[i:i + window]))) for i in range(0, len(x) - window, window))
        self.assertLess(lowest(pumped), 0.15)
        self.assertGreater(lowest(plain), 0.25)
        # Ohne Knacker regelt nichts.
        quiet, _ = self.run_band({"levels": {"agc": 1.0}, "gain": 1.0}, 5, self.tone(5))
        self.assertGreater(lowest(quiet), 0.29)

    def test_flutter_trembles_at_a_few_hertz(self):
        # Flattern: Die Hüllkurve wechselt binnen Zehntelsekunden (Spreizung
        # um 10 Hz), bei 100 % mit tiefen Einbrüchen.
        import numpy as np
        x, _ = self.run_band({"levels": {"flutter": 1.0}, "gain": 1.0}, 10, self.tone(10))
        envelope = np.array([np.max(np.abs(x[i:i + 480])) for i in range(0, len(x), 480)])  # je 10 ms
        centred = envelope - envelope.mean()
        correlation = np.correlate(centred, centred, "full")[len(centred) - 1:]
        correlation /= correlation[0]
        self.assertLess(int(np.argmax(correlation < 0.5)), 15)  # nach weniger als 0,15 s nicht mehr ähnlich
        self.assertLess(float(envelope.min()), 0.15)

    def test_carrier_near_the_frequency_comes_and_goes(self):
        import numpy as np
        x, conditions = self.run_band({"levels": {"carrier": 1.0}, "gain": 1.0}, 60)
        low, high = band.CARRIER_OFFSET_HZ
        self.assertTrue(low <= abs(conditions.carrier_offset) <= high)
        spectrum = np.abs(np.fft.rfft(x))
        peak = np.fft.rfftfreq(len(x), 1 / band.SAMPLE_RATE)[np.argmax(spectrum)]
        self.assertLessEqual(abs(peak - (600 + conditions.carrier_offset)), band.CARRIER_DRIFT_HZ + 2)
        second = band.SAMPLE_RATE
        on = [float(np.max(np.abs(x[i * second:(i + 1) * second]))) > 0.1 for i in range(60)]
        self.assertTrue(any(on) and not all(on), on)
        # Ein schmales Filter nimmt einen Träger weit daneben weg.
        filtered, _ = self.run_band({"levels": {"carrier": 1.0}, "gain": 1.0, "filter": 250}, 60)
        self.assertLess(float(np.max(np.abs(filtered))), float(np.max(np.abs(x))) / 3)

    def test_extras_are_not_part_of_the_levels(self):
        spec = band.spec_from_preset("medium")
        spec["levels"].update(storm=1.0, agc=1.0, flutter=1.0, carrier=1.0)
        self.assertEqual(band.preset_rank(spec), "medium")
        self.assertEqual(band.clean_spec(spec)["levels"]["carrier"], 1.0)
        conditions = band.conditions({"levels": {"carrier": 0.5}, "gain": 1.0}, 600)
        self.assertTrue(conditions.has_background)
        for key in ("smps", "plc", "fence", "clicks"):
            spec["levels"][key] = 1.0
            self.assertEqual(band.preset_rank(spec), "medium", key)
            self.assertTrue(band.conditions({"levels": {key: 0.5}, "gain": 1.0}, 600).has_background, key)

    def test_power_supply_buzzes_at_twice_the_mains(self):
        # Gleichgerichtete Netzspannung: Der Brumm pulst mit 100 Hz, nicht mit 50 Hz.
        import numpy as np
        x, _ = self.run_band({"levels": {"smps": 1.0}, "gain": 1.0}, 10)
        power = np.abs(np.fft.rfft(x ** 2))
        f = np.fft.rfftfreq(len(x), 1 / band.SAMPLE_RATE)

        def at(hz):
            return power[np.argmin(np.abs(f - hz))]
        self.assertGreater(at(100), 20 * at(50))
        self.assertGreater(at(100), 20 * at(150))

    def test_plc_comes_in_packets(self):
        # An- und ausgetastet: viele Millisekunden fast still, viele laut –
        # anders als gleichmäßiges Rauschen.
        import numpy as np
        x, _ = self.run_band({"levels": {"plc": 1.0}, "gain": 1.0}, 12)
        ms = np.sqrt(np.mean(x[:len(x) // 48 * 48].reshape(-1, 48) ** 2, axis=1))
        self.assertGreater(np.mean(ms < 0.02), 0.15)
        self.assertGreater(np.mean(ms > 0.1), 0.3)
        noise, _ = self.run_band({"levels": {"noise": 0.5}, "gain": 1.0}, 12)
        ms = np.sqrt(np.mean(noise[:len(noise) // 48 * 48].reshape(-1, 48) ** 2, axis=1))
        self.assertLess(np.mean(ms < 0.02), 0.01)

    def test_fence_ticks_regularly(self):
        import numpy as np
        x, conditions = self.run_band({"levels": {"fence": 1.0}, "gain": 1.0}, 15)
        low, high = band.FENCE_PERIOD_SECONDS
        self.assertTrue(low <= conditions.fence_period <= high)
        # Nur der Weidezaun ist an. Die Rauschtabelle, aus der ein Tick geschnitten wird, ist bei
        # jedem Programmlauf anders; bei etwa jeder sechzigsten bleibt ein Tick unter 0,1.
        loud = np.flatnonzero(np.abs(x) > 0.01)
        onsets = loud[np.concatenate([[True], np.diff(loud) > band.SAMPLE_RATE // 10])]
        gaps = np.diff(onsets) / band.SAMPLE_RATE
        self.assertGreaterEqual(len(gaps), 8)
        self.assertTrue(np.all(np.abs(gaps - conditions.fence_period) < 0.03), gaps)
        # Gleicher Startwert, gleicher Takt (Netzwerk).
        again, _ = self.run_band({"levels": {"fence": 1.0}, "gain": 1.0}, 15)
        np.testing.assert_array_equal(x, again)

    def test_keying_envelope_in_chunks_matches_the_whole(self):
        # Die Hüllkurve wird stückweise gerechnet (Speicher); an den
        # Stückgrenzen darf sich nichts verschieben.
        import numpy as np
        rng = np.random.default_rng(5)
        magnitude = np.abs(np.repeat(rng.random(400) > 0.5, 97) * rng.uniform(0.5, 1.0, 400 * 97)).astype(np.float32)
        window = 40
        total = np.cumsum(magnitude, dtype=np.float64)
        envelope = (total[window:] - total[:-window]) / window
        expected = (envelope > 0.3 * envelope.max()).astype(np.int8)
        for chunk in (1000, 4096, 1 << 20):
            with mock.patch.object(band, "ENVELOPE_CHUNK", chunk):
                np.testing.assert_array_equal(band._keyed(magnitude, window), expected, err_msg=str(chunk))
        self.assertIsNone(band._keyed(np.zeros(500, dtype=np.float32), window))

    def test_key_clicks_get_through_a_narrow_filter(self):
        # Der Nachbar liegt weit daneben: Ein 250-Hz-Filter nimmt seinen Ton
        # fast ganz weg, seine Klicks nicht.
        import numpy as np
        tone, conditions = self.run_band({"levels": {"cw_qrm": 0.5}, "gain": 1.0, "filter": 250}, 20)
        clicks, with_clicks = self.run_band({"levels": {"clicks": 0.5}, "gain": 1.0, "filter": 250}, 20)
        self.assertLess(float(np.max(np.abs(tone))), 0.01)
        self.assertGreater(float(np.max(np.abs(clicks))), 0.05)
        # Ohne CW-QRM entsteht der Nachbar trotzdem, mit denselben Klicks an
        # seinen Tastflanken.
        self.assertEqual(len(with_clicks.key_clicks), len(with_clicks.cw_qrm))
        loop = with_clicks.cw_qrm
        clicked = np.flatnonzero(np.abs(with_clicks.key_clicks) > 0.5)
        starts = clicked[np.concatenate([[True], np.diff(clicked) > 100])]
        window = int(0.005 * band.SAMPLE_RATE)
        for start in starts[:50]:
            before = np.max(np.abs(loop[max(start - 3 * window, 0):start - window]), initial=0)
            after = np.max(np.abs(loop[start + window:start + 3 * window]), initial=0)
            self.assertNotEqual(before > 0.1, after > 0.1, start)  # an einer Flanke
        np.testing.assert_array_equal(conditions.cw_qrm, loop)  # derselbe Nachbar

    def test_fork_runs_on_alone(self):
        # Die Kopie (Pausengeräusch) läuft weiter, ohne das Original zu
        # verschieben; sie beginnt dort, wo das Original steht.
        import numpy as np
        spec = {"levels": {"noise": 0.5, "fence": 1.0, "storm": 1.0}, "gain": 1.0, "seed": 9}
        original = band.conditions(spec, 600)
        original.mix([], 960)
        state = (original.sample_pos, original.noise_pos, original.fence_next)
        twin = original.fork()
        self.assertEqual((twin.sample_pos, twin.noise_pos), state[:2])
        for _ in range(100):
            twin.mix([], 960)
        self.assertEqual((original.sample_pos, original.noise_pos, original.fence_next), state)
        self.assertEqual(twin.sample_pos, state[0] + 100 * 960)
        band.apply_spec(original, {"levels": {"noise": 0.9}, "gain": 1.0})
        self.assertEqual(twin.levels["noise"], 0.9)  # Pegel gelten für beide
        self.assertFalse(np.shares_memory(twin.fence_buf, original.fence_buf))


class PauseNoiseTest(unittest.TestCase):
    """Bandgeräusch in der Antwortpause der Abfragemodi."""

    def setUp(self):
        from morsetrainer.core import pause_noise
        self.pause_noise = pause_noise
        self.noise = pause_noise.PauseNoise()
        self.band = band.conditions({"levels": {"noise": 0.5}, "gain": 1.0, "seed": 1}, 600)

    def rms(self, blocks):
        import numpy as np
        return float(np.sqrt(np.mean(np.concatenate(blocks) ** 2)))

    def test_fades_in_quieter_and_out_again(self):
        n = 960
        with self.noise.lock:
            self.noise.pending = (self.band.fork(), 0.0)
        quiet = [self.noise.block(n) for _ in range(50)]
        # Dasselbe Band ohne Pause weitergelaufen: die Pause klingt genauso laut.
        reference = self.band.fork()
        tail = [reference.mix([], n) for _ in range(50)]
        self.assertEqual(self.pause_noise.PAUSE_GAIN, 1.0)
        self.assertAlmostEqual(self.rms(quiet[10:]), self.rms(tail[10:]), delta=self.rms(tail[10:]) * 0.05)
        self.assertLess(self.rms(quiet[:1]), self.rms(quiet[10:11]))  # weich eingeblendet
        self.noise.fade_out()
        out = [self.noise.block(n) for _ in range(10)]
        self.assertEqual(self.rms(out[5:]), 0.0)
        self.assertGreater(self.rms(out[:1]), 0.0)  # nicht abgeschnitten
        self.assertIsNone(self.noise.source)

    def test_waits_for_its_time_and_until_the_old_one_is_gone(self):
        import time
        with self.noise.lock:
            self.noise.pending = (self.band.fork(), time.time() + 60)
        self.assertEqual(self.rms([self.noise.block(960)]), 0.0)
        with self.noise.lock:
            self.noise.pending = (self.band.fork(), 0.0)
        self.noise.block(960)
        first = self.noise.source
        newer = self.band.fork()
        with self.noise.lock:
            self.noise.pending = (newer, 0.0)
        self.noise.block(960)
        self.assertIs(self.noise.source, first)  # erst ausblenden …
        self.noise.target = 0.0
        while self.noise.gain > 0:
            self.noise.block(960)
        with self.noise.lock:
            self.noise.pending = (newer, 0.0)
        self.noise.block(960)
        self.assertIs(self.noise.source, newer)  # … dann wechseln

    def test_plays_through_the_stream_until_closed(self):
        stream = FakeStream(target=20)
        with mock.patch.object(self.pause_noise.audio, "output_stream", lambda: stream):
            self.noise.start(self.band, 0.0)
            self.assertTrue(stream.reached.wait(10))
            self.noise.close()
            self.noise.thread.join(5)
        self.assertFalse(self.noise.thread.is_alive())
        self.assertGreater(self.rms(stream.blocks[10:20]), 0.0)

    def test_close_and_start_at_once_never_runs_two_streams(self):
        import threading
        streams = []
        opened = threading.Semaphore(0)

        def output_stream():
            stream = FakeStream(target=1)
            streams.append(stream)
            opened.release()
            return stream
        with mock.patch.object(self.pause_noise.audio, "output_stream", output_stream):
            self.noise.start(self.band, 0.0)
            self.assertTrue(opened.acquire(timeout=5))
            first = self.noise.thread
            self.noise.close()
            self.noise.start(self.band, 0.0)  # sofort wieder, ehe der alte Thread es merkt
            self.assertTrue(opened.acquire(timeout=5))
            first.join(5)
            self.assertFalse(first.is_alive())
            self.assertTrue(self.noise.running)
            self.noise.close()
            self.noise.thread.join(5)
        self.assertEqual(len(streams), 2)
        self.assertFalse(self.noise.running)

    def test_audio_error_is_quiet(self):
        def broken():
            raise OSError("kein Gerät")
        with mock.patch.object(self.pause_noise.audio, "output_stream", broken):
            self.noise.start(self.band, 0.0)
            self.noise.thread.join(5)
        self.assertFalse(self.noise.running)


class CentralSettingsTest(AppTestCase):
    def test_saved_and_restored_with_shared_settings(self):
        settings = self.app.band_settings
        settings.set_spec({"levels": {"noise": 0.7, "ssb": 0.2, "chirp": 0.0}, "gain": 0.8})  # 0 % wie aus
        saved = self.app._shared_settings()["band"]
        self.assertEqual(saved, {"levels": {"noise": 0.7, "ssb": 0.2}, "gain": 0.8, "version": 2})
        settings.set_preset("light")
        self.app.saved_state = {"shared": {"band": saved}}
        self.app._restore_shared_settings()
        self.assertEqual(settings.spec(), {"levels": {"noise": 0.7, "ssb": 0.2}, "gain": 0.8})
        self.assertIn("SSB-QRM 20 %", self.app.band_summary_var.get())

    def test_open_window_grows_with_the_font(self):
        """Wird die Schrift bei offenem Fenster größer, wächst das Fenster mit,
        statt den Inhalt rechts abzuschneiden."""
        settings = self.app.band_settings
        settings.open_window()
        self.addCleanup(settings.close_window)
        self.root.update()
        narrow = int(settings.scroller.canvas.cget("width"))
        self.app.set_font_scale(200)
        self.root.update()
        wide = int(settings.scroller.canvas.cget("width"))
        self.assertGreater(wide, narrow)
        self.assertGreaterEqual(wide, settings.content.winfo_reqwidth())

    def test_migrates_qso_panel_or_group_preset(self):
        settings = self.app.band_settings
        qso = {"noise": {"enabled": True, "level": 60}, "chirp": {"enabled": False, "level": 50}}
        self.app.saved_state = {"modes": {"QSO": {"band": qso}, "Gruppen": {"band": "heavy", "band_gain": 70}}}
        self.app._restore_shared_settings()
        self.assertEqual(settings.spec(), {"levels": {"noise": 0.6}, "gain": 0.7})
        self.app.saved_state = {"modes": {"QSO": {"band": {}}, "Kontinuierlich": {"band": "light"}}}
        self.app._restore_shared_settings()
        self.assertEqual(settings.spec()["levels"], band.PRESETS["light"])

    def test_window_changes_reach_running_contest_and_qso(self):
        settings = self.app.band_settings
        settings.open_window()
        try:
            qso = self.mode("QSO")
            qso.band_var.set(True)
            qso.voices = ((20, 600),)
            qso.band = band.BandConditions(1)
            settings.set_spec({"levels": {"qrn": 0.9}, "gain": 1.0})
            self.assertTrue(qso.band.enabled["qrn"])
            self.assertFalse(qso.band.enabled["noise"])
            qso.band_var.set(False)
            self.assertFalse(qso.band.active)
            settings.set_preset("heavy")
            self.assertEqual(self.app.band_settings.rank_var.get(), "Entspricht mindestens Stufe stark.")
        finally:
            settings.close_window()

    def test_strength_differences_from_older_versions(self):
        settings = self.app.band_settings
        # Alte Einstellungen ohne Formatkennung: Mit QSB werden die
        # Stärkeunterschiede mit demselben Pegel eingeschaltet.
        self.assertTrue(settings.restore({"levels": {"qsb": 0.8, "noise": 0.5}, "gain": 1.0}))
        self.assertEqual(settings.spec()["levels"]["strength"], 0.8)
        self.assertTrue(settings.restore({"levels": {"noise": 0.5}, "gain": 1.0}))
        self.assertNotIn("strength", settings.spec()["levels"])
        # Neue Fassung: ausgeschaltet bleibt aus.
        self.assertTrue(settings.restore({"levels": {"qsb": 0.8}, "gain": 1.0, "version": 2}))
        self.assertNotIn("strength", settings.spec()["levels"])
        # Stufen-Knöpfe lassen sie, wie sie sind; zur Stufe zählen sie nicht.
        settings.set_spec({"levels": {"strength": 0.7}, "gain": 1.0})
        settings.set_preset("medium")
        self.assertEqual(settings.spec()["levels"]["strength"], 0.7)
        self.assertEqual(band.preset_rank(settings.spec()), "medium")

    def test_filter_and_offset_are_kept_by_presets_and_shown(self):
        settings = self.app.band_settings
        settings.set_spec({"levels": {"noise": 0.6, "cw_qrm": 0.3}, "gain": 1.0, "filter": 500,
                           "qrm_offset": "near"})
        settings.set_preset("heavy")
        spec = settings.spec()
        self.assertEqual((spec["filter"], spec["qrm_offset"]), (500, "near"))
        summary = settings.summary()
        self.assertIn("CW-QRM 30 % Abstand nah", summary)
        self.assertIn("Filter 500 Hz", summary)
        settings.open_window()
        try:
            self.assertIn("im Filter S/N", settings.filter_shown.cget("text"))
            self.assertIn("Rauschabstand im Filter", settings.rank_var.get())
        finally:
            settings.close_window()
        # Grundeinstellung: nicht in der Spec (ältere Versionen kennen sie nicht).
        settings.set_spec({"levels": {"noise": 0.6}, "gain": 1.0})
        self.assertEqual(settings.spec(), {"levels": {"noise": 0.6}, "gain": 1.0})

    def test_extra_group_opens_when_something_is_on(self):
        settings = self.app.band_settings
        settings.open_window()
        try:
            self.assertFalse(settings.extras_open)
            self.assertEqual(settings.extra_box.winfo_manager(), "")
            settings._toggle_extras()
            self.assertEqual(settings.extra_box.winfo_manager(), "pack")
        finally:
            settings.close_window()
        settings.set_spec({"levels": {"noise": 0.6, "storm": 0.5, "carrier": 0.4}, "gain": 1.0})
        settings.open_window()
        try:
            self.assertTrue(settings.extras_open)
            self.assertIn("Gewitter 50 %", settings.summary())
            self.assertIn("Träger 40 %", settings.summary())
        finally:
            settings.close_window()

    def test_all_on_leaves_the_collapsed_extras_alone(self):
        # Sonst tickte und brummte es plötzlich, ohne dass man sähe, woher.
        from morsetrainer.widgets import band_settings
        settings = self.app.band_settings
        settings.set_spec({"levels": {"storm": 0.5}, "gain": 1.0})
        settings.open_window()
        try:
            settings._set_all(True)
            levels = settings.spec()["levels"]
            for key, _, _ in band_settings.BAND_OPTIONS:
                self.assertIn(key, levels)
            self.assertNotIn("fence", levels)
            self.assertNotIn("clicks", levels)
            self.assertIn("storm", levels)  # war schon an, bleibt an
            settings._set_all(False)
            self.assertEqual(settings.spec()["levels"], {})  # „Alle aus“ schaltet alles aus
        finally:
            settings.close_window()

    def test_key_clicks_explained_in_the_announcement(self):
        from morsetrainer.widgets import announcer
        settings = self.app.band_settings
        settings.open_window()
        try:
            spoken = list(announcer._names.values())
            self.assertTrue(any(text.startswith("Tastklicks") and "CW-QRM-Abstand gilt" in text for text in spoken))
            self.assertIn("CW-QRM-Abstand nah (50–200 Hz)", spoken)
        finally:
            settings.close_window()

    def test_tabs_only_save_on_or_off(self):
        for title in ("Gruppen", "Kontinuierlich", "QSO", "Contest", "Netzwerk"):
            mode = self.mode(title)
            mode.band_var.set(True)
            self.assertIs(mode.settings()["band"], True)
            mode.restore_settings({"band": None})
            self.assertIs(mode.band_var.get(), False)


class FakeStream:
    """Statt der Soundkarte: sammelt die Blöcke; `gate` hält das erste
    write() an, bis der Test es freigibt."""

    def __init__(self, gate=None, target=None):
        """`target`: nach so vielen Blöcken `reached` setzen (danach gebremst,
        damit der Thread bis zum Stop nicht endlos Speicher füllt)."""
        import threading
        self.blocks = []
        self.gate = gate
        self.target = target
        self.writing = threading.Event()
        self.reached = threading.Event()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, block):
        import time
        self.writing.set()
        if self.gate is not None:
            self.gate.wait(5)
        self.blocks.append(block)
        if self.target is not None and len(self.blocks) >= self.target:
            self.reached.set()
            time.sleep(0.01)


class PreviewTest(AppTestCase):
    """Probehören im Bandfenster: CQ unter den eingestellten Bedingungen,
    Änderungen gleich hörbar, gesperrt während eines Durchgangs und im
    Netzwerk."""

    def setUp(self):
        super().setUp()
        from morsetrainer.widgets import band_preview
        self.band_preview = band_preview
        self.settings = self.app.band_settings
        self.settings.set_spec({"levels": {"noise": 0.5}, "gain": 1.0})
        self.settings.open_window()

    def tearDown(self):
        self.settings.close_window()
        if self.settings.preview.thread is not None:
            self.settings.preview.thread.join(5)
        super().tearDown()

    def blocks_for(self, seconds: float) -> int:
        return round(seconds / self.band_preview.BLOCK_SECONDS)

    def wait_done(self):
        import time
        end = time.monotonic() + 5
        while self.settings.preview.running and time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)
        self.settings.preview.thread.join(5)
        end = time.monotonic() + 1  # bis die Abfrage im Fenster das Ende bemerkt
        while self.settings.preview_poll is not None and time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)

    def test_plays_cq_and_counts_for_nothing(self):
        import numpy as np
        from morsetrainer.core import db
        self.app.freq_var.set(700)
        self.app.station_call_var.set("dl4ym")
        self.assertEqual(self.band_preview.cq_text(self.app.station_call()), "CQ CQ DE DL4YM DL4YM K")
        self.assertEqual(self.band_preview.cq_text(""), "CQ CQ DE DL1ABC DL1ABC K")
        stream = FakeStream(target=self.blocks_for(1))
        sessions = len(db.sessions())
        with mock.patch.object(self.band_preview.audio, "output_stream", lambda: stream):
            self.settings.toggle_preview()
            self.assertEqual(self.settings.preview_button.cget("text"), "Probehören beenden (Strg+P)")
            self.assertTrue(stream.reached.wait(10))
            self.settings.toggle_preview()  # zweiter Druck stoppt
            self.wait_done()
        out = np.concatenate(stream.blocks[:self.blocks_for(1)])  # die erste Sekunde
        self.assertEqual(len(out), self.band_preview.SAMPLE_RATE)
        spectrum = np.abs(np.fft.rfft(out))
        peak = np.fft.rfftfreq(len(out), 1 / self.band_preview.SAMPLE_RATE)[np.argmax(spectrum)]
        self.assertAlmostEqual(peak, 700, delta=15)  # eigene Tonhöhe
        self.assertGreater(float(np.std(out[-2400:])), 0.001)  # Rauschen auch in der Pause
        self.assertEqual(self.settings.preview_button.cget("text"), "Probehören (Strg+P)")
        self.assertEqual(len(db.sessions()), sessions)  # kein Durchgang in der Statistik

    def test_quick_stop_and_start_keeps_the_new_run_going(self):
        """Stopp und gleich wieder Start (Strg+P doppelt): der alte Thread, der noch ausspielt,
        darf den neuen nicht beenden, und es läuft nie mehr als ein Strom."""
        import threading
        import time
        lock = threading.Lock()
        state = {"open": 0, "most": 0}

        class SlowStream(FakeStream):
            def __enter__(self):
                with lock:
                    state["open"] += 1
                    state["most"] = max(state["most"], state["open"])
                return self

            def __exit__(self, *exc):
                time.sleep(0.3)  # Ausspielen des Puffers
                with lock:
                    state["open"] -= 1
                return False

        streams = []

        def new_stream():
            streams.append(SlowStream())
            return streams[-1]
        with mock.patch.object(self.band_preview.audio, "output_stream", new_stream):
            preview = self.settings.preview
            preview.start()
            self.assertTrue(streams[0].writing.wait(5))
            preview.stop()
            preview.start()  # während der alte noch ausspielt
            time.sleep(0.6)
            self.assertTrue(preview.running)
            self.assertEqual(state["most"], 1)
            preview.stop()
            preview.thread.join(5)

    def test_runs_without_time_limit(self):
        # Keine Zeitgrenze: auch nach mehr als den früheren 15 Sekunden läuft
        # es weiter, bis es beendet wird.
        stream = FakeStream(target=self.blocks_for(20))
        with mock.patch.object(self.band_preview.audio, "output_stream", lambda: stream):
            self.settings.toggle_preview()
            self.assertTrue(stream.reached.wait(30))
            self.assertTrue(self.settings.preview.running)
            self.settings.close_window()  # Fenster zu beendet es auch
            self.wait_done()
        self.assertFalse(self.settings.preview.running)
        self.settings.open_window()  # für tearDown

    def test_changes_are_heard_at_once(self):
        import threading
        gate = threading.Event()
        stream = FakeStream(gate)
        with mock.patch.object(self.band_preview.audio, "output_stream", lambda: stream):
            self.settings.toggle_preview()
            self.assertTrue(stream.writing.wait(5))
            self.assertIsNone(self.settings.preview.band.filter)
            self.settings.set_spec({"levels": {"noise": 0.5, "qrn": 0.4}, "gain": 1.0, "filter": 250})
            self.assertIsNotNone(self.settings.preview.band.filter)
            self.assertTrue(self.settings.preview.band.enabled["qrn"])
            # Zweiter Druck stoppt.
            self.settings.toggle_preview()
            gate.set()
            self.wait_done()
        self.assertLess(len(stream.blocks), 5)

    def test_blocked_during_a_run_and_in_the_network(self):
        stream = FakeStream()
        with mock.patch.object(self.band_preview.audio, "output_stream", lambda: stream):
            self.app.running_mode = True
            self.settings.toggle_preview()
            self.assertFalse(self.settings.preview.running)
            self.assertIn("erst nach dem Durchgang", self.settings.preview_var.get())
            self.assertIn("disabled", self.settings.preview_button.state())
            self.app.running_mode = False
            network = self.mode("Netzwerk")
            with mock.patch.object(network, "client", object()):
                self.settings.toggle_preview()
                self.assertFalse(self.settings.preview.running)
                self.assertIn("Netzwerk-Sitzung", self.settings.preview_var.get())
            # Ein Durchgang beginnt: Probehören hört auf.
            gate_free = FakeStream()
            with mock.patch.object(self.band_preview.audio, "output_stream", lambda: gate_free):
                self.settings.toggle_preview()
                self.assertTrue(self.settings.preview.running)
                self.app._lock_tabs()
                self.assertFalse(self.settings.preview.running)
                self.wait_done()
                self.app._unlock_tabs()
        self.assertEqual(self.settings.preview_button.cget("text"), "Probehören (Strg+P)")
        self.assertNotIn("disabled", self.settings.preview_button.state())
        self.assertTrue(self.settings.window.bind("<Control-p>"))


class StatisticsTest(AppTestCase):
    def test_runs_with_band_conditions_do_not_feed_the_character_statistics(self):
        g = self.mode("Gruppen")
        g.band_var.set(True)
        g.start()
        try:
            self.assertFalse(g.session_stats.char_stats)
            self.assertIn("disabled", g.band_toggle.check.state())  # an/aus gesperrt
        finally:
            g.stop()
        self.assertNotIn("disabled", g.band_toggle.check.state())
        g.band_var.set(False)
        g.start()
        try:
            self.assertTrue(g.session_stats.char_stats)
        finally:
            g.stop()


class SequenceBandTrackingTest(AppTestCase):
    def test_weakest_conditions_of_the_run_are_logged(self):
        g = self.mode("Gruppen")
        self.app.band_settings.set_preset("heavy")
        g.band_var.set(True)
        g.start()
        g.running = True
        config = tests.session_lines(g.session_stats.session_id)[0]
        self.assertEqual((config["band"], config["band_gain"]), ("heavy", 100))
        self.app.band_settings.set_preset("light")  # mitten im Durchgang leichter gestellt
        g.current_sequence, g.voice = "KM", (20, 600)
        with mock.patch.object(g, "_play", return_value=False):
            g.play_current()
        self.assertEqual(g.band.levels["noise"], band.PRESETS["light"]["noise"])
        with mock.patch.object(g.session_stats, "finalize") as finalize:
            g._finalize_session()
        extra = finalize.call_args[0][0]
        self.assertEqual((extra["band_min"], extra["band_gain_min"]), ("light", 100))
        g.running = False

    def test_band_runs_on_in_the_answer_pause(self):
        g = self.mode("Gruppen")
        g.band_var.set(True)
        with mock.patch.object(g, "_play", return_value=True), \
                mock.patch.object(g.pause_noise, "start") as start, \
                mock.patch.object(g.pause_noise, "fade_out") as fade_out, \
                mock.patch.object(g.pause_noise, "close") as close:
            g.start()
            g.running = True
            g.current_sequence, g.voice = "KM", (20, 600)
            start.reset_mock()
            fade_out.reset_mock()
            g.play_current()
            fade_out.assert_called_once()
            conditions, delay = start.call_args[0]
            self.assertIs(conditions, g.band)
            self.assertGreater(delay, 0.5)  # erst gegen Ende der Sequenz
            # Mit Sprachansage: Band vor der Rückmeldung ausblenden.
            fade_out.reset_mock()
            with mock.patch.object(sequence_mode.announcer, "active", return_value=True):
                g._quiet_for_announcement()
            fade_out.assert_called_once()
            fade_out.reset_mock()
            with mock.patch.object(sequence_mode.announcer, "active", return_value=False):
                g._quiet_for_announcement()
            fade_out.assert_not_called()
            start.reset_mock()
            self.app.band_settings.pause_var.set(False)  # eigener Schalter: Stille in der Pause
            g.play_current()
            start.assert_not_called()
            self.app.band_settings.pause_var.set(True)
            g.play_current(listen_only=True)  # die Lösung kommt ohne Band
            start.assert_not_called()
            g.band_var.set(False)  # ohne Bandbedingungen: Stille in der Pause
            g.play_current()
            start.assert_not_called()
            g.stop()
            close.assert_called_once()

    def test_solution_after_a_mistake_is_played_clean(self):
        g = self.mode("Gruppen")
        self.app.band_settings.set_preset("heavy")
        g.band_var.set(True)
        g.current_sequence, g.voice = "KM", (20, 600)
        played = []
        with mock.patch.object(g, "_play", side_effect=lambda samples: played.append(samples) or False):
            g.play_current()
            g.play_current(listen_only=True)
        noisy, clean = played
        self.assertGreater(len(noisy), len(clean))  # ohne Vorlauf mit Rauschen
        import numpy as np
        self.assertEqual(float(np.abs(clean[-200:]).max()), 0.0)  # nach dem Ton Stille, kein Rauschen

    def test_pause_switch_is_saved_only_when_off(self):
        settings = self.app.band_settings
        self.assertNotIn("pause_band", settings.settings())
        settings.pause_var.set(False)
        saved = settings.settings()
        self.assertIs(saved["pause_band"], False)
        settings.pause_var.set(True)
        settings.restore(saved)
        self.assertFalse(settings.pause_var.get())
        settings.restore({"levels": {}, "gain": 1.0, "version": 2})
        self.assertTrue(settings.pause_var.get())


if __name__ == "__main__":
    unittest.main()


class PitchPresetTest(AppTestCase):
    def test_level_buttons_and_runs_follow_the_pitch(self):
        settings = self.app.band_settings
        self.app.freq_var.set(300)
        settings.set_preset("heavy")
        self.assertLess(settings.spec()["levels"]["noise"], band.PRESETS["heavy"]["noise"])
        self.assertEqual(band.preset_rank(settings.spec(), 300), "heavy")
        groups = self.mode("Gruppen")
        groups.band_var.set(True)
        self.app.charset_var.set("KMURES")
        with mock.patch.object(groups, "next_sequence"):
            groups.start()
        self.assertEqual(groups.band_rank_min, "heavy")
        groups.stop()
        self.app.freq_var.set(600)  # höher gestellt, ohne die Stufe neu zu wählen
        settings.set_spec(settings.spec())
        self.assertEqual(band.preset_rank(settings.spec(), self.app.freq_var.get()), "medium")
        settings.set_preset("heavy")
        self.assertEqual(settings.spec()["levels"]["noise"], band.PRESETS["heavy"]["noise"])
