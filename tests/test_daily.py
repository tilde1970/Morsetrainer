"""Tests für die Regeln der Tagesübung (core/daily.py): Stufen, Ablauf,
Tagestempo, Aufstieg, Sterne, Rückblick und Vorwochenvergleich."""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (Pfad und sounddevice-Attrappe)
from morsetrainer.core import daily, db, koch, review, stats

TODAY = date(2026, 10, 5)


def main_result(correct, total, wpm=20, **extra):
    return {"first_try_correct": correct, "first_try_total": total, "correct": correct, "total": total,
            "minutes": 5.0, "wpm": wpm, **extra}


def main_block():
    return daily.Block(daily.MAIN, "group", 5)


class StageAndPlanTest(unittest.TestCase):
    def test_stage_boundaries(self):
        self.assertEqual([daily.stage(n) for n in (1, 9, 10, 29, 30, 41, 42)],
                         [daily.EARLY, daily.EARLY, daily.WORDS, daily.WORDS, daily.MIXED, daily.MIXED,
                          daily.POST])
        # Nach Koch alle Zeichen; Betriebszeichen nur, wenn schon gelernt.
        self.assertEqual(daily.lesson_charset(daily.POST_KOCH), koch.FINAL_CHARSET)
        self.assertEqual(daily.lesson_charset(daily.POST_KOCH, "KMU"), koch.FINAL_CHARSET)
        self.assertEqual(daily.lesson_charset(daily.POST_KOCH, "+K"), koch.lesson_charset(42))
        self.assertEqual(daily.lesson_charset(daily.POST_KOCH, "*+("), koch.lesson_charset(44))
        self.assertEqual(koch.lesson_of(daily.lesson_charset(daily.POST_KOCH, "#")), koch.MAX_LESSON)
        self.assertEqual(daily.lesson_charset(41, "+"), koch.FINAL_CHARSET)  # Abschlusslektion selbst ohne

    def test_blocks_add_up_to_ten_minutes(self):
        for lesson in (3, 15, 35, 41, daily.POST_KOCH):
            for due in (0, 3, 8, 20):
                blocks = daily.plan(lesson, due, 0)
                self.assertEqual([b.kind for b in blocks], [daily.WARMUP, daily.MAIN, daily.OUTRO])
                self.assertAlmostEqual(sum(b.minutes for b in blocks), daily.TOTAL_MINUTES)
                self.assertGreaterEqual(blocks[1].minutes, daily.MAIN_MIN_MINUTES)

    def test_many_due_lengthen_warmup_up_to_limit(self):
        self.assertEqual(daily.warmup_minutes(15, 7), daily.WARMUP_MINUTES)
        self.assertGreater(daily.warmup_minutes(15, 8), daily.WARMUP_MINUTES)
        self.assertEqual(daily.warmup_minutes(15, 30), daily.WARMUP_MAX_MINUTES)
        self.assertEqual(daily.warmup_minutes(daily.POST_KOCH, 30), daily.WARMUP_POST_MINUTES)

    def test_warmup_gives_each_due_char_its_attempts(self):
        """Wie viele Versuche in der Zeit Platz haben, hängt von DAY_ATTEMPTS ab."""
        for due in (4, 9, 11):
            minutes = daily.warmup_minutes(15, due)
            attempts = minutes * 60 / daily.ATTEMPT_SECONDS
            self.assertGreaterEqual(attempts, due * daily.DAY_ATTEMPTS)
        self.assertLessEqual(daily.warmup_minutes(15, 40), daily.WARMUP_MAX_MINUTES)
        self.assertAlmostEqual(sum(b.minutes for b in daily.plan(15, 40, 0)), daily.TOTAL_MINUTES)

    def test_block_summary_counts_undecided_due_chars(self):
        block = daily.Block(daily.WARMUP, "single", 3)
        result = {"correct": 20, "total": 24, "chars": {"R": [8, 8], "S": [8, 6], "K": [3, 3]}}
        summary = daily.block_summary(block, result, "RSKM")
        self.assertEqual(summary["due_undecided"], 2)  # K (3 Versuche) und M (nicht geübt)

    def test_too_tight_needs_many_misses_and_share(self):
        self.assertFalse(daily.too_tight({"timeouts": 4, "total": 8}))
        self.assertFalse(daily.too_tight({"timeouts": 5, "total": 40}))
        self.assertTrue(daily.too_tight({"timeouts": 12, "total": 24}))
        self.assertFalse(daily.too_tight({}))

    def test_nothing_due_uses_confusions(self):
        self.assertEqual(daily.plan(15, 0, 0)[0].params["focus"], "confusions")
        self.assertEqual(daily.plan(15, 2, 0)[0].params["focus"], "due")

    def test_practice_days_count_days_with_blocks_before_today(self):
        state = {"days": {}}
        self.assertEqual(daily.practice_days(state, TODAY), 0)
        # Jeden zweiten Kalendertag geübt: der Ausklang wechselt trotzdem.
        for i in (6, 4, 2):
            state["days"][(TODAY - timedelta(days=i)).isoformat()] = {"blocks": [{"kind": daily.MAIN}]}
        state["days"][(TODAY - timedelta(days=1)).isoformat()] = {"blocks": []}  # nur angefangen
        state["days"][TODAY.isoformat()] = {"blocks": [{"kind": daily.MAIN}]}  # heute zählt nicht mit
        self.assertEqual(daily.practice_days(state, TODAY), 3)
        outros = [daily.plan(35, 0, daily.practice_days(state, TODAY - timedelta(days=i)))[2].mode
                  for i in (6, 4, 2)]
        self.assertEqual(outros, ["word", "callsign", "word"])

    def test_post_koch_outro_cycle(self):
        both = {daily.QSO_HEAD, daily.QSO_LOG}
        modes = [daily.plan(daily.POST_KOCH, 0, turn, both, "wpx")[2] for turn in range(10)]
        self.assertEqual([b.mode for b in modes[:5]],
                         ["callsign", daily.QSO_HEAD, "word", "callsign", daily.QSO_LOG])
        self.assertEqual(modes[4].params, {"kind": "wpx"})
        self.assertEqual(modes[2].params, {"content": "mixed"})  # Wörter und Wendungen wie ab Lektion 35
        self.assertTrue(all(b.minutes == daily.OUTRO_POST_MINUTES for b in modes))
        # Passt kein QSO (oder fehlen die Betriebszeichen), bleiben Rufzeichen; die Wörter bleiben.
        self.assertEqual({daily.plan(daily.POST_KOCH, 0, turn)[2].mode for turn in range(5)}, {"callsign", "word"})
        self.assertEqual(daily.plan(daily.POST_KOCH, 0, 1, {daily.QSO_LOG})[2].mode, "callsign")
        self.assertEqual(daily.plan(daily.POST_KOCH, 0, 2, set())[2].mode, "word")
        for turn in range(5):
            blocks = daily.plan(daily.POST_KOCH, 0, turn, both)
            self.assertAlmostEqual(sum(b.minutes for b in blocks), daily.TOTAL_MINUTES)

    def test_post_koch_cycle_shares(self):
        """Fünf Plätze: Rufzeichen 2, Kopfhör-QSO, Wörter, Contest/Band je 1 von 5 Tagen."""
        both = {daily.QSO_HEAD, daily.QSO_LOG}
        modes = [daily.plan(daily.POST_KOCH, 0, turn, both, "wpx", "light")[2] for turn in range(20)]
        counts = {}
        for b in modes:
            key = "band" if b.params.get("band") else b.mode
            counts[key] = counts.get(key, 0) + 1
        self.assertEqual(counts, {"callsign": 8, daily.QSO_HEAD: 4, "word": 4, daily.QSO_LOG: 2, "band": 2})

    def test_band_outro_takes_every_second_contest_run(self):
        both = {daily.QSO_HEAD, daily.QSO_LOG}
        outros = [daily.plan(daily.POST_KOCH, 0, turn, both, "wpx", "light")[2] for turn in range(20)]
        self.assertEqual([b.mode for b in outros[4::5]], [daily.QSO_LOG, "continuous", daily.QSO_LOG, "continuous"])
        self.assertEqual(outros[9].params, {"content": "chars", "group_len": 5, "band": True,
                                            daily.BAND_PRESET: "light"})
        self.assertEqual(outros[9].minutes, daily.OUTRO_POST_MINUTES)
        # Noch keine Stufe (Tempo zu niedrig): Contest-Run wie bisher.
        self.assertEqual(daily.plan(daily.POST_KOCH, 0, 9, both)[2].mode, daily.QSO_LOG)
        # Passt kein Contest-Run, kommt das Band, ohne beides Rufzeichen.
        self.assertEqual(daily.plan(daily.POST_KOCH, 0, 4, set(), "wpx", "medium")[2].params[daily.BAND_PRESET],
                         "medium")
        self.assertEqual(daily.plan(daily.POST_KOCH, 0, 9, set())[2].mode, "callsign")
        # Die übrigen Plätze bleiben.
        self.assertEqual([b.mode for b in outros[:4]], ["callsign", daily.QSO_HEAD, "word", "callsign"])

    def test_band_level_rises_after_two_good_days_and_falls_back(self):
        state = {"days": {}}

        def outro(day, preset, correct, total=200, band_min=None):
            entry = state["days"].setdefault((TODAY - timedelta(days=day)).isoformat(), {"blocks": []})
            entry["blocks"].append({"kind": daily.OUTRO, "mode": "continuous", "band": preset, "correct": correct,
                                    "total": total, "extra_keys": 0, "band_min": band_min or preset})

        self.assertEqual(daily.band_level(state, TODAY), "light")
        outro(9, "light", 190)
        outro(9, "light", 195)  # derselbe Tag zählt einmal
        outro(8, "light", 190, total=50)  # zu wenige Zeichen
        outro(7, "light", 190, band_min=None)
        state["days"][(TODAY - timedelta(days=7)).isoformat()]["blocks"][-1]["band_min"] = None  # zwischendurch aus
        self.assertEqual(daily.band_level(state, TODAY), "light")
        outro(6, "light", 180)
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        self.assertEqual(daily.band_level(state, TODAY - timedelta(days=6)), "light")  # wirksam ab dem Tag danach
        outro(5, "medium", 150)
        outro(4, "medium", 170)  # dazwischen gut: kein Rückfall
        outro(3, "medium", 150)
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        outro(2, "medium", 150)
        self.assertEqual(daily.band_level(state, TODAY), "light")
        outro(1, "light", 200)  # alte gute Tage vor dem Rückfall zählen nicht mehr
        self.assertEqual(daily.band_level(state, TODAY), "light")

    def test_band_level_easier_run_counts_only_against_the_level(self):
        # Auf „mittel“ zwischendurch leichter gestellt: Ein Scheitern ist ein
        # Fehlversuch, ein gutes Ergebnis löscht den vorigen nicht.
        def days(*runs):
            # Tag 9 und 8 gut auf „leicht“: ab Tag 7 auf „mittel“.
            runs = ((9, "light", 190, "light"), (8, "light", 190, "light")) + runs
            state = {"days": {}}
            for day, preset, correct, band_min in runs:
                state["days"][(TODAY - timedelta(days=day)).isoformat()] = {"blocks": [
                    {"kind": daily.OUTRO, "mode": "continuous", "band": preset, "correct": correct,
                     "total": 200, "extra_keys": 0, "band_min": band_min}]}
            return daily.band_level(state, TODAY)

        self.assertEqual(days(), "medium")
        m = "medium"
        self.assertEqual(days((3, m, 150, m), (2, m, 170, "light"), (1, m, 150, m)), "light")
        self.assertEqual(days((3, m, 150, m), (2, m, 170, m), (1, m, 150, m)), "medium")
        self.assertEqual(days((2, m, 150, "light"), (1, m, 150, None)), "light")  # Scheitern trotz Erleichterung

    def test_band_level_counts_one_whole_outro_a_day(self):
        state = {"days": {}}

        def outro(day, preset, correct, **extra):
            entry = state["days"].setdefault((TODAY - timedelta(days=day)).isoformat(), {"blocks": []})
            entry["blocks"].append({"kind": daily.OUTRO, "mode": "continuous", "band": preset, "correct": correct,
                                    "total": 200, "extra_keys": 0, "band_min": preset, **extra})

        outro(9, "light", 190)
        outro(8, "light", 190, stopped=True)  # abgebrochen: zählt nicht als zweiter Tag
        self.assertEqual(daily.band_level(state, TODAY), "light")
        outro(7, "light", 190)
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        outro(6, "medium", 150)
        outro(6, "medium", 150)  # zweiter am selben Tag (Zugabe): nicht „in Folge“
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        outro(5, "medium", 150, stopped=True)
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        outro(4, "medium", 170)
        outro(4, "medium", 150)  # nur der erste des Tages zählt: gut
        outro(3, "medium", 150)
        self.assertEqual(daily.band_level(state, TODAY), "medium")
        outro(2, "medium", 150)
        self.assertEqual(daily.band_level(state, TODAY), "light")

    def test_band_change_and_star_only_for_a_new_stage(self):
        state = {"days": {}}

        def outro(day, preset, correct):
            today = TODAY - timedelta(days=day)
            result = {"correct": correct, "total": 200, "extra_keys": 0, "minutes": 4.0, "band_min": preset}
            return daily.finish_block(state, today, daily.band_outro(preset), result), daily.band_change(state, today)

        self.assertEqual(outro(9, "light", 190), ([], None))  # erster guter Tag: noch kein Wechsel
        self.assertEqual(outro(8, "light", 190), ([daily.WEITER], ("light", "medium")))
        self.assertEqual(outro(7, "medium", 150), ([], None))
        self.assertEqual(outro(6, "medium", 150), ([], ("medium", "light")))  # Rückfall, Sterne bleiben
        outro(5, "light", 190)
        stars, change = outro(4, "light", 190)
        self.assertEqual(change, ("light", "medium"))
        self.assertEqual(stars, [])  # wieder mittel: schon einmal erreicht, kein ★ Weiter
        self.assertIsNone(daily.band_change(state, TODAY))  # heute kein Band-Ausklang

    def test_band_outro_is_stored_with_its_stage(self):
        state = {"days": {}}
        daily.finish_block(state, TODAY, daily.band_outro("medium"), {"correct": 1, "total": 1, "minutes": 4.0})
        self.assertEqual(state["days"][TODAY.isoformat()]["blocks"][-1]["band"], "medium")

    def test_qso_outros_need_time_tempo_and_prosigns(self):
        fits = lambda mode: True  # noqa: E731
        everything = koch.FINAL_CHARSET + koch.PROSIGN_ORDER
        self.assertEqual(daily.qso_outros(20, everything, fits), {daily.QSO_HEAD, daily.QSO_LOG})
        self.assertEqual(daily.qso_outros(20, koch.FINAL_CHARSET + "+(*", fits), {daily.QSO_LOG})  # BK fehlt
        self.assertEqual(daily.qso_outros(daily.QSO_HEAD_MIN_EFFECTIVE - 1, everything, fits), {daily.QSO_LOG})
        self.assertEqual(daily.qso_outros(20, everything, lambda mode: mode == daily.QSO_LOG), {daily.QSO_LOG})
        self.assertEqual(daily.qso_outros(20, everything, lambda mode: False), set())

    def test_word_outro_mixes_phrases_from_lesson_35(self):
        def word_block(lesson):
            return next(daily.plan(lesson, 0, turn)[2] for turn in range(2) if daily.plan(lesson, 0, turn)[2].mode == "word")
        self.assertEqual(word_block(daily.PHRASES_FROM_LESSON - 1).params, {})
        self.assertEqual(word_block(daily.PHRASES_FROM_LESSON).params, {"content": "mixed"})
        self.assertEqual(word_block(20).params, {})

    def test_outro_by_stage(self):
        self.assertEqual(daily.plan(5, 0, 0)[2].mode, "continuous")
        self.assertEqual(daily.plan(15, 0, 0)[2].mode, "word")
        mixed = {daily.plan(35, 0, turn)[2].mode for turn in range(2)}
        self.assertEqual(mixed, {"word", "callsign"})  # im Wechsel der Übungstage
        post = daily.plan(daily.POST_KOCH, 0, 0)
        self.assertEqual((post[1].mode, post[2].mode), ("continuous", "callsign"))


class TempoTest(unittest.TestCase):
    def test_no_tempo_up_when_not_allowed(self):
        start = {"wpm": 20, "effective": 12}
        self.assertEqual(daily.next_tempo(start, main_result(95, 100), allow_up=False), start)
        self.assertEqual(daily.next_tempo(start, main_result(70, 100), allow_up=False),
                         {"wpm": 20, "effective": 11})

    def test_initial_tempo_keeps_chars_fast(self):
        self.assertEqual(daily.initial_tempo(20, 10), {"wpm": 20, "effective": 10})
        self.assertEqual(daily.initial_tempo(15, None), {"wpm": 18, "effective": 15})
        self.assertEqual(daily.initial_tempo(25, None), {"wpm": 25, "effective": 25})

    def test_next_tempo(self):
        start = {"wpm": 20, "effective": 12}
        self.assertEqual(daily.next_tempo(start, main_result(95, 100)), {"wpm": 20, "effective": 13})
        self.assertEqual(daily.next_tempo(start, main_result(70, 100)), {"wpm": 20, "effective": 11})
        self.assertEqual(daily.next_tempo(start, main_result(80, 100)), start)
        self.assertEqual(daily.next_tempo(start, main_result(99, 99)), start)  # zu wenige Zeichen

    def test_slower_without_farnsworth_never_below_slow_char_wpm(self):
        tempo = {"wpm": koch.SLOW_CHAR_WPM, "effective": koch.SLOW_CHAR_WPM}
        slower = daily.next_tempo(tempo, main_result(50, 100))
        self.assertEqual(slower, {"wpm": koch.SLOW_CHAR_WPM, "effective": koch.SLOW_CHAR_WPM - 1})

    def test_broken_saved_tempo_falls_back(self):
        self.assertEqual(daily.current_tempo({"tempo": {"wpm": 10, "effective": 30}}, 20, 10),
                         {"wpm": 20, "effective": 10})


class LessonTest(unittest.TestCase):
    def test_pending_lesson_applies_next_day(self):
        state = {"days": {}, "lesson": 12, "tempo": {"wpm": 20, "effective": 12}}
        stars = daily.finish_block(state, TODAY, main_block(), main_result(90, 100))
        self.assertEqual(stars, [daily.SAUBER, daily.WEITER])  # Aufstieg ist Fortschritt
        self.assertEqual((state["lesson"], state["pending_lesson"]), (12, 13))
        self.assertFalse(daily.apply_pending_lesson(state, TODAY))  # erst morgen
        tomorrow = TODAY + timedelta(days=1)
        self.assertTrue(daily.apply_pending_lesson(state, tomorrow))
        self.assertEqual((state["lesson"], state["lesson_since"], state["pending_lesson"]),
                         (13, tomorrow.isoformat(), None))
        self.assertTrue(daily.is_new_lesson(state, tomorrow + timedelta(days=2)))
        self.assertFalse(daily.is_new_lesson(state, tomorrow + timedelta(days=3)))

    def test_all_new_characters_of_a_multi_lesson_advance_are_named(self):
        # Wiedereinsteiger steigen um bis zu drei Lektionen auf: Die Karte nennt alle neuen Zeichen.
        state = {"days": {}, "lesson": 5, "pending_lesson": 8, "pending_since": TODAY.isoformat()}
        self.assertEqual(daily.new_chars_since_advance(state, 5), koch.newest_char(5))  # noch kein Aufstieg
        self.assertTrue(daily.apply_pending_lesson(state, TODAY + timedelta(days=1)))
        self.assertEqual(state["lesson_from"], 5)
        expected = koch.lesson_charset(8)[len(koch.lesson_charset(5)):]
        self.assertEqual(len(expected), 3)
        self.assertEqual(daily.new_chars_since_advance(state, 8), expected)
        # Ein Aufstieg um eine Lektion bringt ein Zeichen wie bisher.
        state.update(lesson=9, pending_lesson=None)
        state["lesson_from"] = 8
        self.assertEqual(daily.new_chars_since_advance(state, 9), koch.newest_char(9))
        # Unsinnige oder fehlende Angaben, Lektion 41: das neueste Zeichen bzw. keins.
        self.assertEqual(daily.new_chars_since_advance({"lesson_from": "x"}, 9), koch.newest_char(9))
        self.assertEqual(daily.new_chars_since_advance({"lesson_from": 12}, 9), koch.newest_char(9))
        self.assertEqual(daily.new_chars_since_advance({"lesson_from": 38}, koch.FINAL_LESSON), "")

    def test_no_advance_with_slow_chars_or_after_koch(self):
        state = {"days": {}, "lesson": 12}
        daily.finish_block(state, TODAY, main_block(), main_result(100, 100, wpm=koch.SLOW_CHAR_WPM - 1))
        self.assertNotIn("pending_lesson", state)
        state = {"days": {}, "lesson": daily.POST_KOCH}
        daily.finish_block(state, TODAY, main_block(), main_result(100, 100))
        self.assertNotIn("pending_lesson", state)

    def test_current_lesson(self):
        self.assertEqual(daily.current_lesson({}, 7), 7)
        self.assertEqual(daily.current_lesson({"lesson": 20}, 7), 20)
        self.assertEqual(daily.current_lesson({"lesson": "x"}, 99), daily.POST_KOCH)
        # Höhere gespeicherte Lektion aus alten Daten (45) gilt als „nach Koch“.
        self.assertEqual(daily.current_lesson({"lesson": 45}, 7), daily.POST_KOCH)
        state = {"lesson": 41, "pending_lesson": 45, "pending_since": "2026-01-01"}
        daily.apply_pending_lesson(state, TODAY)
        self.assertEqual(state["lesson"], daily.POST_KOCH)


class RefresherTest(unittest.TestCase):
    """Wiedereinsteiger: schneller Aufstieg und Start mit 15 WPM effektiv (Zeichen 18 WPM)."""

    def test_lessons_per_day_by_first_try_share(self):
        steps = lambda correct, **kw: daily.lesson_steps(main_result(correct, 100, **kw), 20, True)
        self.assertEqual([steps(c) for c in (100, 95, 94, 90, 85, 84, 0)], [3, 3, 1, 1, 1, 0, 0])
        # Zu wenige Zeichen oder zu langsame Zeichen zählen nicht.
        self.assertEqual(daily.lesson_steps(main_result(40, 40), 20, True), 0)
        self.assertEqual(daily.lesson_steps(main_result(100, 100), koch.SLOW_CHAR_WPM - 1, True), 0)
        # Ohne den Haken gilt die Regel wie bisher: eine Lektion bei 90 %.
        self.assertEqual([daily.lesson_steps(main_result(c, 100), 20) for c in (100, 90, 89)], [1, 1, 0])

    def test_pending_lesson_jumps_and_stops_at_koch_end(self):
        state = {"days": {}, "lesson": 12, "tempo": {"wpm": 15, "effective": 15}}
        daily.finish_block(state, TODAY, main_block(), main_result(97, 100), refresh=True)
        self.assertEqual(state["pending_lesson"], 15)
        state = {"days": {}, "lesson": 40, "tempo": {"wpm": 15, "effective": 15}}
        daily.finish_block(state, TODAY, main_block(), main_result(100, 100), refresh=True)
        self.assertEqual(state["pending_lesson"], daily.POST_KOCH)
        # Ohne den Haken bleibt es bei einer Lektion.
        state = {"days": {}, "lesson": 12}
        daily.finish_block(state, TODAY, main_block(), main_result(97, 100))
        self.assertEqual(state["pending_lesson"], 13)

    def test_only_one_jump_per_day(self):
        state = {"days": {}, "lesson": 12, "tempo": {"wpm": 15, "effective": 15}}
        daily.finish_block(state, TODAY, main_block(), main_result(97, 100), refresh=True)
        daily.finish_block(state, TODAY, main_block(), main_result(100, 100), refresh=True)
        self.assertEqual(state["pending_lesson"], 15)

    def test_start_tempo_is_15_effective_with_18_char_speed_only_when_nothing_saved(self):
        self.assertEqual(daily.current_tempo({}, 20, 10, refresh=True),
                         {"wpm": koch.SLOW_CHAR_WPM, "effective": 15})
        self.assertEqual(daily.current_tempo({}, 20, 10), {"wpm": 20, "effective": 10})
        saved = {"tempo": {"wpm": 22, "effective": 18}}
        self.assertEqual(daily.current_tempo(saved, 20, 10, refresh=True), {"wpm": 22, "effective": 18})
        # Ein älteres Tempo mit Zeichen unter 18 WPM (früher 15/15) wird angehoben, das effektive bleibt.
        old = {"tempo": {"wpm": 15, "effective": 15}}
        for refresh in (True, False):
            self.assertEqual(daily.current_tempo(old, 20, 10, refresh=refresh),
                             {"wpm": koch.SLOW_CHAR_WPM, "effective": 15})

    def test_returner_gets_through_the_lessons_at_the_start_tempo(self):
        # Mehrere Tage mit 100 %: Mit dem Starttempo zählt der Hauptteil für den Aufstieg.
        state = {"days": {}, "lesson": 12}
        state["tempo"] = daily.current_tempo(state, 20, 10, refresh=True)
        daily.finish_block(state, TODAY, main_block(),
                           main_result(100, 100, wpm=state["tempo"]["wpm"]), refresh=True)
        self.assertEqual(state["pending_lesson"], 15)

    def test_outlook_names_the_regained_characters(self):
        state = {"days": {}, "lesson": 12}
        self.assertEqual(daily.refresh_known(state), (13, 41))
        self.assertEqual(daily.refresh_known({"lesson": daily.POST_KOCH}), (41, 41))
        daily.finish_block(state, TODAY, main_block(), main_result(80, 100), refresh=True)
        outlook = daily.lesson_outlook(state, TODAY, refresh=True)
        self.assertEqual((outlook["lesson"], outlook["missing"], outlook["refresh"]), (13, 5, (13, 41)))
        self.assertNotIn("refresh", daily.lesson_outlook(state, TODAY))

    def test_outlook_line_shows_progress(self):
        from morsetrainer.widgets import daily_panel
        line = daily_panel.outlook_line({"lesson": 13, "missing": 5, "refresh": (13, 41)})
        self.assertIn("Noch 5 %", line)
        self.assertIn("13 von 41 Zeichen wiedererlangt", line)
        self.assertNotIn("wiedererlangt", daily_panel.outlook_line({"lesson": 13, "missing": 5}))


class StarsTest(unittest.TestCase):
    def setUp(self):
        # Nach Koch: kein Aufstieg, der ★ Weiter nebenbei brächte.
        self.state = {"days": {}, "lesson": daily.POST_KOCH, "tempo": {"wpm": 20, "effective": 12}}

    def test_sauber_needs_share_and_enough_chars(self):
        self.assertEqual(daily.finish_block(self.state, TODAY, main_block(), main_result(40, 49)), [])
        self.assertEqual(daily.finish_block(self.state, TODAY, main_block(), main_result(44, 50)), [])
        self.assertEqual(daily.finish_block(self.state, TODAY, main_block(), main_result(45, 50)),
                         [daily.SAUBER])
        # am selben Tag nicht noch einmal
        self.assertEqual(daily.finish_block(self.state, TODAY, main_block(), main_result(50, 50)), [])

    def test_new_lesson_needs_less(self):
        self.state.update(lesson_since=TODAY.isoformat())
        self.assertEqual(daily.finish_block(self.state, TODAY, main_block(), main_result(41, 50)),
                         [daily.SAUBER])

    def test_weiter_only_for_real_progress(self):
        warmup = daily.Block(daily.WARMUP, "single", 3)
        events = [{"char": "K", "box": 1, "first": True}, {"char": "M", "box": 2, "first": False}]
        self.assertEqual(daily.finish_block(self.state, TODAY, warmup, {"review_events": events}), [])
        events = [{"char": "G", "box": 2, "first": True}]
        self.assertEqual(daily.finish_block(self.state, TODAY, warmup, {"review_events": events}),
                         [daily.WEITER])
        self.assertIn("box:G", daily.day_entry(self.state, TODAY)["progress"])

    def day(self, offset, correct, total=100):
        """Tagesübung am Tag TODAY + offset: Tempo vom Vortag übernehmen, Hauptteil."""
        today = TODAY + timedelta(days=offset)
        daily.apply_pending_tempo(self.state, today)
        return daily.finish_block(self.state, today, main_block(), main_result(correct, total))

    def test_tempo_up_is_progress_only_at_a_new_best(self):
        self.assertEqual(self.day(0, 85), [])  # 85 %: Tempo bleibt, kein Stern
        self.assertEqual(self.day(1, 92), [daily.SAUBER, daily.WEITER])
        self.assertEqual(self.state["tempo"]["effective"], 12)  # erst ab morgen
        self.assertEqual(self.state["pending_tempo"]["effective"], 13)
        self.assertEqual(self.day(2, 70), [])
        self.assertEqual(self.state["tempo"]["effective"], 13)
        self.assertEqual(self.day(3, 92), [daily.SAUBER])  # zurück auf 13: kein neuer Höchstwert
        self.assertEqual(self.day(4, 92), [daily.SAUBER, daily.WEITER])  # morgen 14: neu
        self.assertEqual(self.state["tempo_best"], 14)

    def test_tempo_changes_once_a_day(self):
        self.day(0, 95)
        self.assertEqual(self.state["pending_tempo"]["effective"], 13)
        daily.finish_block(self.state, TODAY, main_block(), main_result(50, 100))  # zweite Tagesübung
        self.assertEqual(self.state["pending_tempo"]["effective"], 13)
        self.assertEqual(self.state["tempo"]["effective"], 12)

    def test_tempo_outlook_names_the_reason(self):
        self.day(0, 95)
        outlook = daily.tempo_outlook(self.state, TODAY)
        self.assertEqual((outlook["change"], outlook["share"], outlook["tempo"]["effective"]), (1, 95, 13))
        self.day(1, 80)
        self.assertEqual(daily.tempo_outlook(self.state, TODAY + timedelta(days=1))["change"], 0)
        self.day(2, 60)
        self.assertEqual(daily.tempo_outlook(self.state, TODAY + timedelta(days=2))["change"], -1)
        self.assertIsNone(daily.tempo_outlook(self.state, TODAY + timedelta(days=5)))  # nichts vorgemerkt

    def test_plateau_after_ten_days_at_same_tempo_once_in_a_while(self):
        for offset in range(daily.PLATEAU_DAYS):
            self.day(offset, 80)  # Tempo bleibt
        last = TODAY + timedelta(days=daily.PLATEAU_DAYS - 1)
        self.assertTrue(daily.tempo_outlook(self.state, last)["plateau"])
        self.state[daily.PLATEAU_HINT] = last.isoformat()
        self.assertFalse(daily.plateau_due(self.state, last + timedelta(days=1)))
        self.assertTrue(daily.plateau_due(self.state, last + timedelta(days=daily.PLATEAU_REPEAT_DAYS)))

    def test_no_plateau_while_lessons_come(self):
        """Im Koch-Teil bleibt das Tempo fest; steigt die Lektion, geht es voran."""
        for offset in range(daily.PLATEAU_DAYS):
            self.state["lesson"] = 3 + offset // 2
            self.day(offset, 80)
            daily.day_entry(self.state, TODAY + timedelta(days=offset))["lesson"] = self.state["lesson"]
        self.assertFalse(daily.plateau_due(self.state, TODAY + timedelta(days=daily.PLATEAU_DAYS)))

    def test_plateau_in_the_same_lesson(self):
        for offset in range(daily.PLATEAU_DAYS):
            self.state["lesson"] = 12
            self.day(offset, 80)
        self.assertTrue(daily.plateau_due(self.state, TODAY + timedelta(days=daily.PLATEAU_DAYS)))
        self.assertEqual(daily.tempo_outlook(self.state, TODAY + timedelta(days=daily.PLATEAU_DAYS - 1))["lesson"], 12)

    def test_slower_tomorrow_only_with_a_pending_slowdown(self):
        self.day(0, 60)
        self.assertTrue(daily.slower_tomorrow(self.state, TODAY))
        self.assertFalse(daily.slower_tomorrow(self.state, TODAY + timedelta(days=1)))
        self.day(1, 80)
        self.assertFalse(daily.slower_tomorrow(self.state, TODAY + timedelta(days=1)))

    def _paused_state(self, last_day, tempo):
        return {"days": {last_day: {"blocks": [{"kind": daily.MAIN}]}}, "tempo": dict(tempo)}

    def test_tempo_drops_once_after_a_long_pause(self):
        today = date(2026, 10, 5)
        state = self._paused_state("2026-09-01", {"wpm": 20, "effective": 20})  # 34 Tage: zwei Stufen
        before, now, gap = daily.tempo_after_pause(state, today)
        self.assertEqual((before, gap), ({"wpm": 20, "effective": 20}, 34))
        self.assertEqual(now, {"wpm": 20, "effective": 16})  # 20 % weniger; die Zeichen bleiben schnell (Pausen wachsen)
        self.assertEqual(state["tempo"], now)
        self.assertIsNone(daily.tempo_after_pause(state, today))  # nach einem abgebrochenen Start nicht noch einmal
        self.assertIsNone(daily.tempo_after_pause(state, today + timedelta(days=1)))  # auch am nächsten Tag nicht
        self.assertEqual(state["tempo"], now)

    def test_pause_tempo_steps_and_limits(self):
        today = date(2026, 10, 5)
        short = self._paused_state("2026-09-23", {"wpm": 20, "effective": 20})  # 12 Tage: keine Pause
        self.assertIsNone(daily.tempo_after_pause(short, today))
        self.assertNotIn("pause_from", short)
        one = self._paused_state("2026-09-21", {"wpm": 20, "effective": 20})  # genau 14 Tage: eine Stufe
        self.assertEqual(daily.tempo_after_pause(one, today)[1], {"wpm": 18, "effective": 18})
        long = self._paused_state("2026-01-01", {"wpm": 20, "effective": 20})  # Monate: höchstens 30 %
        self.assertEqual(daily.tempo_after_pause(long, today)[1], {"wpm": 20, "effective": 14})
        farnsworth = self._paused_state("2026-09-07", {"wpm": 20, "effective": 12})  # 28 Tage, Zeichen bleiben schnell
        self.assertEqual(daily.tempo_after_pause(farnsworth, today)[1], {"wpm": 20, "effective": 10})
        near = self._paused_state("2026-01-01", {"wpm": 12, "effective": 12})  # 30 % wären 8: bei 10 Schluss
        self.assertEqual(daily.tempo_after_pause(near, today)[1], {"wpm": 12, "effective": 10})
        for slow in (10, 8, 5):  # wer schon bei oder unter 10 ist, bleibt, wo er ist
            lowest = self._paused_state("2026-01-01", {"wpm": slow, "effective": slow})
            self.assertIsNone(daily.tempo_after_pause(lowest, today))
            self.assertEqual(lowest["tempo"], {"wpm": slow, "effective": slow})
        self.assertIsNone(daily.tempo_after_pause({"days": {}, "tempo": {"wpm": 20, "effective": 20}}, today))

    def test_sure_before_pause_and_pause_check(self):
        boxes = {"K": {"box": 4}, "M": {"box": 2}, "R": {"box": 3}, "S": "kaputt", "T": {"box": None}}
        self.assertEqual(daily.sure_before_pause(boxes, "KMRST"), "KR")
        result = {"chars": {"K": (8, 8), "R": (4, 2), "M": (9, 9)}}
        self.assertEqual(daily.pause_check(result, "KR"), (2, 1))
        self.assertIsNone(daily.pause_check(result, "K"))  # unter zwei geprüften
        self.assertIsNone(daily.pause_check({"chars": {"K": (2, 2), "R": (2, 2)}}, "KR"))  # zu wenige Versuche

    def test_pause_check_limits(self):
        self.assertEqual(daily.pause_check({"chars": {"K": (3, 3), "R": (3, 3)}}, "KR"), (2, 2))  # 3 Versuche zählen
        self.assertIsNone(daily.pause_check({"chars": {"K": (2, 2), "R": (3, 3)}}, "KR"))  # 2 nicht
        exact = daily.pause_check({"chars": {"K": (10, 9), "R": (10, 9)}}, "KR")
        self.assertEqual(exact, (2, 2))  # genau 90 %: wieder sicher
        self.assertEqual(daily.pause_check({"chars": {"K": (10, 8), "R": (10, 8)}}, "KR"), (2, 0))

    def test_days_since_practice_and_today_numbers(self):
        self.assertIsNone(daily.days_since_practice(self.state, TODAY))
        self.day(0, 80)
        self.assertEqual(daily.days_since_practice(self.state, TODAY + timedelta(days=20)), 20)
        self.assertIsNone(daily.days_since_practice(self.state, TODAY))  # nur vor dem Tag
        entry = daily.day_entry(self.state, TODAY)
        entry["blocks"].append({"kind": "warmup", "total": 40, "best_streak": 9})
        numbers = daily.today_numbers(self.state, TODAY)
        self.assertEqual(numbers, {"chars": 140, "streak": 9})

    def test_errors_are_not_stored_in_the_day(self):
        daily.finish_block(self.state, TODAY, main_block(), main_result(90, 100, errors={"total": 10}))
        self.assertNotIn("errors", self.state["days"][TODAY.isoformat()]["blocks"][-1])

    def test_no_plateau_when_tempo_moved(self):
        for offset in range(daily.PLATEAU_DAYS):
            self.day(offset, 80 if offset != 4 else 60)
        self.assertFalse(daily.plateau_due(self.state, TODAY + timedelta(days=daily.PLATEAU_DAYS)))

    def test_no_faster_tempo_while_lessons_come(self):
        self.state["lesson"] = 12
        self.day(0, 95)
        self.assertEqual(self.state["pending_tempo"]["effective"], 12)  # neues Zeichen reicht
        self.assertEqual(self.state["pending_lesson"], 13)
        self.day(1, 60)
        self.assertEqual(self.state["pending_tempo"]["effective"], 11)  # langsamer schon

    def test_continuous_counts_extra_keys(self):
        self.state["lesson"] = daily.POST_KOCH
        block = daily.Block(daily.MAIN, "continuous", 4)
        result = {"correct": 95, "total": 100, "extra_keys": 10, "minutes": 4.0, "wpm": 25}
        self.assertEqual(daily.finish_block(self.state, TODAY, block, result), [])

    def test_dabei_needs_completed_ten_minutes(self):
        entry = daily.day_entry(self.state, TODAY)
        entry["minutes"] = 9.5
        self.assertEqual(daily.finish_day(self.state, TODAY, completed=True), [])
        entry["minutes"] = 9.8
        self.assertEqual(daily.finish_day(self.state, TODAY, completed=False), [])
        self.assertEqual(daily.finish_day(self.state, TODAY, completed=True), [daily.DABEI])
        self.assertEqual(daily.finish_day(self.state, TODAY, completed=True), [])
        daily.finish_block(self.state, TODAY, main_block(), main_result(50, 50))
        self.assertEqual(daily.stars_on(self.state, TODAY), [daily.DABEI, daily.SAUBER])


class ThresholdBoundaryTest(unittest.TestCase):
    """Die Schwellen der Tagesübung auf den Wert genau, mit festen Zahlen statt der Konstanten:
    Wer eine Schwelle verschiebt, soll es hier merken (Mutationsproben des Test-Prüfers)."""

    def test_tempo_goes_up_from_90_percent_and_down_below_75_percent(self):
        start = {"wpm": 20, "effective": 12}
        up, down = {"wpm": 20, "effective": 13}, {"wpm": 20, "effective": 11}
        self.assertEqual(daily.next_tempo(start, main_result(90, 100)), up)
        self.assertEqual(daily.next_tempo(start, main_result(89, 100)), start)
        self.assertEqual(daily.next_tempo(start, main_result(75, 100)), start)
        self.assertEqual(daily.next_tempo(start, main_result(74, 100)), down)

    def test_tempo_needs_100_characters(self):
        start = {"wpm": 20, "effective": 12}
        self.assertEqual(daily.next_tempo(start, main_result(99, 99)), start)
        self.assertEqual(daily.next_tempo(start, main_result(50, 99)), start)  # auch nach unten erst ab 100
        self.assertEqual(daily.next_tempo(start, main_result(100, 100)), {"wpm": 20, "effective": 13})
        self.assertEqual(daily.next_tempo(start, main_result(50, 100)), {"wpm": 20, "effective": 11})

    def test_pauses_only_from_95_percent_and_100_characters(self):
        start = {"wpm": 20, "effective": 12}
        shorter = {"wpm": 20, "effective": 13}
        self.assertEqual(daily.next_tempo(start, main_result(95, 100), allow_up="pauses"), shorter)
        self.assertEqual(daily.next_tempo(start, main_result(94, 100), allow_up="pauses"), start)
        self.assertEqual(daily.next_tempo(start, main_result(99, 99), allow_up="pauses"), start)
        full = {"wpm": 20, "effective": 20}  # ohne Farnsworth gibt es keine Pausen zu kürzen
        self.assertEqual(daily.next_tempo(full, main_result(100, 100), allow_up="pauses"), full)

    def test_dabei_from_9_75_minutes(self):
        state = {"days": {}, "lesson": daily.POST_KOCH}
        entry = daily.day_entry(state, TODAY)
        entry["minutes"] = 9.74
        self.assertEqual(daily.finish_day(state, TODAY, completed=True), [])
        entry["minutes"] = 9.75
        self.assertEqual(daily.finish_day(state, TODAY, completed=True), [daily.DABEI])

    def test_too_tight_at_five_misses_and_more_than_40_percent(self):
        self.assertFalse(daily.too_tight({"timeouts": 4, "total": 4}))     # alles verpasst, aber zu wenige
        self.assertTrue(daily.too_tight({"timeouts": 5, "total": 12}))     # 41,7 %
        self.assertFalse(daily.too_tight({"timeouts": 6, "total": 15}))    # genau 40 %: nicht mehr als 40
        self.assertTrue(daily.too_tight({"timeouts": 7, "total": 15}))
        self.assertFalse(daily.too_tight({"timeouts": 5, "total": 13}))    # 38 %
        self.assertTrue(daily.too_tight({"timeouts": 30, "total": 74}))    # 40,5 %: knapp über der Grenze

    def test_head_copy_qso_from_15_wpm_effective(self):
        everything = koch.FINAL_CHARSET + koch.PROSIGN_ORDER
        always = lambda mode: True  # noqa: E731
        self.assertEqual(daily.qso_outros(14, everything, always), {daily.QSO_LOG})
        self.assertEqual(daily.qso_outros(15, everything, always), {daily.QSO_HEAD, daily.QSO_LOG})

    def test_extra_offer_from_75_percent_in_the_main_part(self):
        for correct, expected in ((74, None), (75, (daily.WORD, ""))):
            state = {"lesson": 20, "days": {}}
            daily.finish_block(state, TODAY, main_block(), main_result(correct, 100))
            self.assertEqual(daily.extra_offer(state, TODAY, 20, ""), expected, correct)

    def test_share_below_the_limit_is_rounded_down_and_named(self):
        state = {"lesson": 20, "days": {}}
        daily.finish_block(state, TODAY, main_block(), main_result(142, 190))  # 74,7 %
        self.assertEqual(daily.percent(142, 190), 74)
        self.assertEqual(daily.extra_missed_share(state, TODAY, 20, ""), 74)
        self.assertIsNone(daily.extra_offer(state, TODAY, 20, ""))
        daily.finish_block(state, TODAY, main_block(), main_result(80, 100))
        self.assertIsNone(daily.extra_missed_share(state, TODAY, 20, ""))

    def test_weaker_second_run_keeps_the_extra_offer(self):
        state = {"lesson": 20, "days": {}}
        daily.finish_block(state, TODAY, main_block(), main_result(90, 100))
        daily.finish_block(state, TODAY, main_block(), main_result(60, 100))
        self.assertEqual(daily.extra_offer(state, TODAY, 20, ""), (daily.WORD, ""))
        self.assertIsNone(daily.extra_missed_share(state, TODAY, 20, ""))

    def test_missed_share_only_when_there_would_be_an_extra(self):
        state = {"lesson": 5, "days": {}}
        daily.finish_block(state, TODAY, main_block(), main_result(60, 100))
        self.assertIsNone(daily.extra_missed_share(state, TODAY, 5, ""))
        self.assertEqual(daily.extra_missed_share(state, TODAY, 5, "BD"), 60)

    def test_no_missed_share_at_the_limit_or_after_the_extra(self):
        for correct, used in ((75, False), (74, True)):
            state = {"lesson": 20, "days": {}}
            daily.finish_block(state, TODAY, main_block(), main_result(correct, 100))
            if used:
                state["days"][TODAY.isoformat()][daily.EXTRA] = True
            self.assertIsNone(daily.extra_missed_share(state, TODAY, 20, ""), correct)

    def test_a_star_from_before_the_completed_flag_counts(self):
        state = {"days": {TODAY.isoformat(): {"stars": [daily.DABEI]}}}
        self.assertTrue(daily.completed_on(state, TODAY))

    def test_block_lines_and_tempo_outlook_round_down(self):
        from morsetrainer.widgets.daily_panel import block_lines
        tempo = {"wpm": 20, "effective": 12}
        state = {"lesson": 20, "days": {}, "tempo": tempo, "pending_tempo": tempo,
                 "pending_tempo_since": TODAY.isoformat()}
        daily.finish_block(state, TODAY, main_block(), main_result(142, 190))
        self.assertIn("74 %", " ".join(block_lines(state["days"][TODAY.isoformat()]["blocks"][-1])))
        self.assertEqual(daily.tempo_outlook(state, TODAY)["share"], 74)

    def test_stopped_main_part_of_a_second_run_keeps_the_extra_offer(self):
        state = {"lesson": 20, "days": {}}
        daily.finish_block(state, TODAY, main_block(), main_result(80, 100))
        daily.finish_day(state, TODAY, completed=True)
        daily.finish_block(state, TODAY, main_block(), {**main_result(1, 10), "stopped": True})
        self.assertTrue(daily.completed_on(state, TODAY))
        self.assertEqual(daily.extra_offer(state, TODAY, 20, ""), (daily.WORD, ""))

    def test_sauber_needs_50_characters_and_90_percent(self):
        def stars(correct, total, new_lesson=False):
            state = {"days": {}, "lesson": daily.POST_KOCH, "tempo": {"wpm": 20, "effective": 12}}
            if new_lesson:
                state["lesson_since"] = TODAY.isoformat()
            return daily.finish_block(state, TODAY, main_block(), main_result(correct, total))
        self.assertEqual(stars(45, 49), [])                       # 91,8 %, aber zu wenige Zeichen
        self.assertEqual(stars(45, 50), [daily.SAUBER])
        self.assertEqual(stars(44, 50), [])                       # 88 %
        # Ab 100 Zeichen kann das Tempo steigen (★ Weiter): hier zählt nur ★ Sauber.
        self.assertNotIn(daily.SAUBER, stars(89, 100))            # 89 %: knapp darunter
        self.assertIn(daily.SAUBER, stars(90, 100))
        self.assertEqual(stars(40, 50, new_lesson=True), [daily.SAUBER])   # neue Lektion: 80 %
        self.assertEqual(stars(39, 50, new_lesson=True), [])
        self.assertNotIn(daily.SAUBER, stars(79, 100, new_lesson=True))   # 79 %
        self.assertIn(daily.SAUBER, stars(80, 100, new_lesson=True))

    def test_next_lesson_needs_50_characters_and_90_percent_at_fast_enough_chars(self):
        self.assertEqual(daily.lesson_steps(main_result(45, 49), 20), 0)
        self.assertEqual(daily.lesson_steps(main_result(45, 50), 20), 1)
        self.assertEqual(daily.lesson_steps(main_result(44, 50), 20), 0)
        self.assertEqual(daily.lesson_steps(main_result(50, 50), 17), 0)   # Zeichen unter 18 WPM: kein Aufstieg
        self.assertEqual(daily.lesson_steps(main_result(50, 50), 18), 1)
        # Wiedereinsteiger: ab 95 % drei, ab 85 % eine Lektion, ebenfalls ab 50 Zeichen.
        self.assertEqual(daily.lesson_steps(main_result(95, 100), 20, refresh=True), 3)
        self.assertEqual(daily.lesson_steps(main_result(94, 100), 20, refresh=True), 1)
        self.assertEqual(daily.lesson_steps(main_result(85, 100), 20, refresh=True), 1)
        self.assertEqual(daily.lesson_steps(main_result(84, 100), 20, refresh=True), 0)
        self.assertEqual(daily.lesson_steps(main_result(49, 49), 20, refresh=True), 0)

    def _band_state(self, shares, preset, total=100):
        """Zustand mit einem ganzen Ausklang je Tag; `shares`: richtig von `total`, ältester Tag zuerst.
        Bei „medium“ gehen zwei gute Tage in „light“ voraus, sonst stünde die Stufe nie dort."""
        runs = [("light", 100, 100)] * 2 * (preset == "medium") + [(preset, c, total) for c in shares]
        state = {"days": {}}
        for index, (level, correct, count) in enumerate(runs):
            day = TODAY - timedelta(days=len(runs) - index)
            state["days"][day.isoformat()] = {"blocks": [{
                "kind": daily.OUTRO, "mode": "continuous", "band": level, "correct": correct,
                "total": count, "extra_keys": 0, "band_min": level}]}
        return state

    def test_band_level_rises_after_two_days_with_90_percent_and_100_characters(self):
        self.assertEqual(daily.band_level(self._band_state([90, 90], "light"), TODAY), "medium")
        self.assertEqual(daily.band_level(self._band_state([90, 89], "light"), TODAY), "light")
        self.assertEqual(daily.band_level(self._band_state([90], "light"), TODAY), "light")  # ein Tag genügt nicht
        self.assertEqual(daily.band_level(self._band_state([89, 89], "light", total=99), TODAY), "light")
        self.assertEqual(daily.band_level(self._band_state([90, 90], "light", total=99), TODAY), "light")

    def test_band_level_falls_after_two_runs_below_80_percent(self):
        self.assertEqual(daily.band_level(self._band_state([79, 79], "medium"), TODAY), "light")
        self.assertEqual(daily.band_level(self._band_state([80, 80], "medium"), TODAY), "medium")
        self.assertEqual(daily.band_level(self._band_state([79], "medium"), TODAY), "medium")  # ein Fehlversuch genügt nicht
        self.assertEqual(daily.band_level(self._band_state([79, 79], "medium", total=99), TODAY), "medium")


class StorageTest(unittest.TestCase):
    def test_round_trip_and_broken_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STATS_DIR", Path(tmp)):
            self.assertEqual(daily.load(), {"days": {}})
            state = daily.load()
            daily.finish_block(state, TODAY, main_block(), main_result(50, 50, wpm=koch.SLOW_CHAR_WPM - 1))
            daily.save(state)
            self.assertEqual(daily.stars_on(daily.load(), TODAY), [daily.SAUBER])
            db._write("UPDATE state SET data = '{kaputt' WHERE key = 'daily'")
            self.assertEqual(daily.load(), {"days": {}})
            self.assertEqual(len(db._read("SELECT key FROM state WHERE key LIKE 'daily.defekt-%'")), 1)

    def test_broken_day_entries_are_cleaned_on_load(self):
        from datetime import timedelta
        from morsetrainer.core import week
        monday = TODAY - timedelta(days=TODAY.weekday())
        last_week = monday - timedelta(days=7)
        broken = {"days": {
            last_week.isoformat(): {"blocks": [{}, "x", 3], "lesson": 5, "progress": 1, "stars": "SAUBER", "minutes": "viel"},
            (last_week + timedelta(days=1)).isoformat(): ["kein dict"],
            "gestern": {"blocks": [{}]},
            TODAY.isoformat(): {"progress": [daily.LESSON_UP, 4, None], "stars": [daily.DABEI, 7], "minutes": float("nan")},
        }}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STATS_DIR", Path(tmp)):
            db.save_state("daily", broken)
            state = daily.load()
            days = state["days"]
            self.assertEqual(set(days), {last_week.isoformat(), TODAY.isoformat()})
            entry = days[last_week.isoformat()]
            self.assertEqual((entry["blocks"], entry["progress"], entry["stars"], entry["minutes"]), ([{}], [], [], 0.0))
            today = days[TODAY.isoformat()]
            self.assertEqual((today["progress"], today["stars"], today["minutes"]), ([daily.LESSON_UP], [daily.DABEI], 0.0))
            # Weiterverarbeitung stürzt nicht ab.
            review_data = week.last_week_review(state, {last_week.isoformat(): 900}, 600, monday + timedelta(days=1))
            self.assertEqual((review_data["days"], review_data["lesson_from"]), (1, 5))
            daily.finish_block(state, TODAY, main_block(), main_result(50, 50))
            self.assertIn(daily.SAUBER, daily.stars_on(state, TODAY))

    def test_load_without_any_cleaning_needed_is_unchanged(self):
        state = {"days": {TODAY.isoformat(): {"stars": [daily.DABEI], "blocks": [{"kind": daily.MAIN}], "minutes": 10.0,
                                              "progress": [], "lesson": 12}}, "lesson": 12}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STATS_DIR", Path(tmp)):
            db.save_state("daily", state)
            self.assertEqual(daily.load(), state)


def write_session(directory: Path, day: date, mode: str, chars=(), config=None, summary=None, index=0):
    """Durchgang wie von SessionStats: config, Zeichen, summary.
    `chars`: (Zeichen, Latenz) – richtig erkannt; Latenz None = verpasst."""
    lines = [{"type": "config", "mode": mode, "wpm": 20, "farnsworth_wpm": 12,
              "start_time": f"{day.isoformat()}T12:00:{index:02d}", **(config or {})}]
    lines += [{"type": "char", "char": ch, "correct": True, "latency_s": lat} if lat is not None
              else {"type": "char", "char": ch, "correct": False} for ch, lat in chars]
    lines.append({"type": "summary", "total": len(chars), **(summary or {})})
    tests.write_session(lines)


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        patch = mock.patch.object(stats, "STATS_DIR", self.dir)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def latency_week(self, day, char, latency, count=daily.LATENCY_WEEK_MIN, **kwargs):
        write_session(self.dir, day, "single", [(char, latency)] * count, **kwargs)

    def test_latency_better_needs_both_thresholds(self):
        before = TODAY - timedelta(days=8)
        self.latency_week(before, "R", 0.65)
        self.latency_week(TODAY, "R", 0.41)
        self.latency_week(before, "K", 0.50, index=1)
        self.latency_week(TODAY, "K", 0.42, index=1)   # 16 %, aber unter 0,1 s
        result = daily.week_comparison(TODAY)
        self.assertEqual(result["status"], daily.BETTER)
        self.assertEqual(result["better"], [{"kind": "latency", "char": "R", "before": 0.65, "now": 0.41}])

    def test_held_worse_and_too_few(self):
        self.assertEqual(daily.week_comparison(TODAY), {"status": daily.FEW, "better": [], "worse": []})
        self.latency_week(TODAY - timedelta(days=8), "R", 0.5)
        self.latency_week(TODAY, "R", 0.52)  # kaum anders: keine deutliche Änderung, nicht „gehalten“
        self.assertEqual(daily.week_comparison(TODAY), {"status": daily.HELD, "better": [], "worse": []})

    def test_clearly_slower_is_named_as_weaker(self):
        self.latency_week(TODAY - timedelta(days=8), "R", 0.5)
        self.latency_week(TODAY, "R", 0.65)  # 30 % langsamer, in allen Antworten
        result = daily.week_comparison(TODAY)
        self.assertEqual(result["status"], daily.WORSE)
        self.assertEqual(result["worse"], [{"kind": "latency", "char": "R", "before": 0.5, "now": 0.65}])
        self.assertEqual(result["better"], [])

    def test_a_jump_of_the_median_in_overlapping_data_is_no_change(self):
        # Zwei Gipfel (schnell/langsam): der Median springt von 0,9 auf 0,2, die Verteilungen
        # unterscheiden sich kaum. Ohne Rangtest stünde dort „kommt schneller“.
        write_session(self.dir, TODAY - timedelta(days=8), "single", [("R", 0.2)] * 8 + [("R", 0.9)] * 12)
        write_session(self.dir, TODAY, "single", [("R", 0.2)] * 11 + [("R", 0.9)] * 9)
        self.assertEqual(daily.week_comparison(TODAY), {"status": daily.HELD, "better": [], "worse": []})

    def test_rank_z(self):
        self.assertAlmostEqual(daily._rank_z([1.0] * 10, [1.0] * 10), 0.0)  # alles gleich
        self.assertGreater(daily._rank_z([0.4] * 20, [0.9] * 20), 5)         # deutlich kleiner
        self.assertLess(daily._rank_z([0.9] * 20, [0.4] * 20), -5)           # andersherum negativ
        # Verpasst (unendlich) steht am oberen Ende.
        self.assertGreater(daily._rank_z([0.4] * 15, [float("inf")] * 15), 4)

    def test_more_compared_characters_need_a_clearer_difference(self):
        self.assertGreater(daily._critical_z(10), daily._critical_z(1))

    def test_self_assessed_and_assumed_do_not_count(self):
        self.latency_week(TODAY - timedelta(days=8), "R", 0.9)
        self.latency_week(TODAY, "R", 0.3, config={"self_assessed": True})
        self.assertEqual(daily.week_comparison(TODAY)["status"], daily.FEW)

    def test_latency_only_from_single_at_similar_char_speed(self):
        before = TODAY - timedelta(days=8)
        self.latency_week(before, "R", 0.8)
        write_session(self.dir, TODAY, "group", [("R", 0.3)] * 30)  # Mitschreiben: anderes Maß
        self.assertEqual(daily.week_comparison(TODAY)["status"], daily.FEW)
        self.latency_week(TODAY, "R", 0.4, config={"wpm": 25}, index=1)  # Zeichen deutlich schneller
        self.assertEqual(daily.week_comparison(TODAY)["status"], daily.FEW)
        self.latency_week(TODAY, "R", 0.4, config={"wpm": 22}, index=2)
        self.assertEqual(daily.week_comparison(TODAY)["better"],
                         [{"kind": "latency", "char": "R", "before": 0.8, "now": 0.4}])

    def test_missed_chars_count_as_slow(self):
        """Ein kürzeres Limit macht langsame Antworten zu verpassten; das
        darf nicht als schneller zählen."""
        before = TODAY - timedelta(days=8)
        write_session(self.dir, before, "single", [("R", 0.4)] * 10 + [("R", 0.9)] * 10)
        write_session(self.dir, TODAY, "single", [("R", 0.4)] * 10 + [("R", None)] * 10)
        result = daily.week_comparison(TODAY)
        self.assertEqual(result["better"], [])  # nicht „schneller“; es fehlt jetzt die Hälfte: eher schwächer
        self.assertEqual(result["status"], daily.WORSE)

    def test_group_share_at_same_tempo(self):
        summary = {"first_try_correct": 170, "first_try_total": 200}
        write_session(self.dir, TODAY - timedelta(days=9), "group", summary=summary)
        write_session(self.dir, TODAY, "group", summary={"first_try_correct": 188, "first_try_total": 200})
        write_session(self.dir, TODAY, "group", config={"farnsworth_wpm": 15}, index=1,
                      summary={"first_try_correct": 200, "first_try_total": 200})  # anderes Tempo
        result = daily.week_comparison(TODAY)
        self.assertEqual(result["better"], [{"kind": "groups", "wpm": 12, "before": 0.85, "now": 0.94}])

    def test_char_moments_today_against_last_week(self):
        self.latency_week(TODAY - timedelta(days=3), "R", 0.8)
        self.latency_week(TODAY, "R", 0.4, count=daily.LATENCY_TODAY_MIN)
        self.latency_week(TODAY, "K", 0.2, count=daily.LATENCY_TODAY_MIN - 1, index=1)
        self.assertEqual(daily.char_moments(TODAY), [{"kind": "latency", "char": "R", "before": 0.8, "now": 0.4}])

    def test_block_summary(self):
        warmup = daily.Block(daily.WARMUP, "single", 3)
        result = {"correct": 40, "total": 44, "best_streak": 12, "chars": {"R": [8, 8], "S": [8, 6], "K": [2, 2]}}
        summary = daily.block_summary(warmup, result, due="RSKX")
        self.assertEqual((summary["due_practiced"], summary["due_sure"], summary["streak"]), (3, 1, 12))
        summary = daily.block_summary(main_block(), main_result(90, 100))
        self.assertEqual((summary["correct"], summary["total"]), (90, 100))

    def test_lesson_outlook(self):
        state = {"lesson": 12, "days": {}}
        self.assertIsNone(daily.lesson_outlook(state, TODAY))
        daily.finish_block(state, TODAY, main_block(), main_result(84, 100, wpm=12))  # zu langsame Zeichen
        self.assertEqual(daily.lesson_outlook(state, TODAY), {"lesson": 13, "missing": 6})
        daily.finish_block(state, TODAY, main_block(), main_result(95, 100))
        self.assertEqual(daily.lesson_outlook(state, TODAY), {"lesson": 13, "pending": True})

    def test_prosign_hint_once_after_lesson_41(self):
        self.assertFalse(daily.prosign_hint_due({"lesson": 41}, 41, ""))
        self.assertTrue(daily.prosign_hint_due({"lesson": 41, "pending_lesson": daily.POST_KOCH}, 41, ""))
        state = {"lesson": daily.POST_KOCH}
        self.assertTrue(daily.prosign_hint_due(state, 41, ""))
        self.assertFalse(daily.prosign_hint_due(state, 42, ""))     # schon bei den Betriebszeichen
        self.assertFalse(daily.prosign_hint_due(state, 41, "AB+"))  # AR in der Lernkartei
        state[daily.PROSIGN_HINT] = TODAY.isoformat()
        self.assertFalse(daily.prosign_hint_due(state, 41, "", TODAY))  # heute schon gekommen

    def test_prosign_hint_repeats_after_14_days_at_most_three_times(self):
        from datetime import timedelta
        state = {"lesson": daily.POST_KOCH, daily.PROSIGN_HINT: TODAY.isoformat()}  # alter Stand: ein Hinweis
        self.assertFalse(daily.prosign_hint_due(state, 41, "", TODAY + timedelta(days=13)))
        self.assertTrue(daily.prosign_hint_due(state, 41, "", TODAY + timedelta(days=14)))
        self.assertFalse(daily.prosign_hint_due(state, 42, "", TODAY + timedelta(days=30)))  # schon bei Lektion 42
        self.assertFalse(daily.prosign_hint_due(state, 41, "AB+", TODAY + timedelta(days=30)))
        state[daily.PROSIGN_HINT_COUNT] = 2
        self.assertTrue(daily.prosign_hint_due(state, 41, "", TODAY + timedelta(days=14)))
        state[daily.PROSIGN_HINT_COUNT] = 3
        self.assertFalse(daily.prosign_hint_due(state, 41, "", TODAY + timedelta(days=400)))  # höchstens dreimal
        state[daily.PROSIGN_HINT_COUNT] = 2
        state[daily.PROSIGN_HINT] = "kaputt"
        self.assertFalse(daily.prosign_hint_due(state, 41, "", TODAY))  # unlesbarer Tag: lieber still

    def test_extra_offer_once_and_only_after_good_main_part(self):
        state = {"lesson": 30, "days": {}}
        self.assertIsNone(daily.extra_offer(state, TODAY, 30, ""))
        daily.finish_block(state, TODAY, main_block(), main_result(70, 100))
        self.assertIsNone(daily.extra_offer(state, TODAY, 30, ""))
        daily.finish_block(state, TODAY, main_block(), main_result(80, 100))
        self.assertEqual(daily.extra_offer(state, TODAY, 30, "BD"), (daily.CONFUSIONS, "BD"))
        self.assertEqual(daily.extra_offer(state, TODAY, 30, ""), (daily.RUFZ, ""))
        self.assertEqual(daily.extra_offer(state, TODAY, 15, ""), (daily.WORD, ""))
        self.assertIsNone(daily.extra_offer(state, TODAY, 5, ""))
        state["days"][TODAY.isoformat()][daily.EXTRA] = True
        self.assertIsNone(daily.extra_offer(state, TODAY, 30, "BD"))

    def test_extra_qso_is_offered_weekly_and_only_after_a_checked_one(self):
        state = {"lesson": 45, "days": {}}
        daily.finish_block(state, TODAY, main_block(), main_result(90, 100))
        self.assertEqual(daily.extra_offer(state, TODAY, 45, "BD", qso_minutes=7), (daily.QSO_HEAD, 7))
        self.assertEqual(daily.extra_offer(state, TODAY, 45, "BD"), (daily.CONFUSIONS, "BD"))  # heute nicht möglich
        state[daily.EXTRA_QSO] = (TODAY - timedelta(days=6)).isoformat()
        self.assertEqual(daily.extra_offer(state, TODAY, 45, "BD", qso_minutes=7), (daily.CONFUSIONS, "BD"))
        state[daily.EXTRA_QSO] = (TODAY - timedelta(days=7)).isoformat()
        self.assertEqual(daily.extra_offer(state, TODAY, 45, "BD", qso_minutes=7), (daily.QSO_HEAD, 7))
        state[daily.EXTRA_QSO] = "kaputt"
        self.assertTrue(daily.extra_qso_due(state, TODAY))
        state["days"][TODAY.isoformat()][daily.EXTRA] = True
        self.assertIsNone(daily.extra_offer(state, TODAY, 45, "BD", qso_minutes=7))


class PanelTextTest(unittest.TestCase):
    def test_tempo_lines_are_neutral_and_give_the_scale_after_koch(self):
        from morsetrainer.widgets.daily_panel import tempo_lines
        slower = tempo_lines({"tempo": {"wpm": 20, "effective": 11}, "change": -1, "share": 62, "lesson": 12})
        self.assertIn("einen Schritt langsamer, damit es wieder sitzt", slower[0])
        self.assertNotIn("nur", slower[0])
        same_koch = tempo_lines({"tempo": {"wpm": 20, "effective": 12}, "change": 0, "share": 82, "lesson": 12})
        self.assertNotIn("Ab 90 %", same_koch[0])  # im Koch-Teil steigt das Tempo nicht mit der Quote
        same_post = tempo_lines({"tempo": {"wpm": 20, "effective": 12}, "change": 0, "share": 82,
                                 "lesson": daily.POST_KOCH})
        self.assertIn("Ab 90 % geht es schneller.", same_post[0])

    def test_plateau_advice_fits_the_lesson(self):
        from morsetrainer.widgets.daily_panel import tempo_lines
        base = {"tempo": {"wpm": 20, "effective": 12}, "change": 0, "share": 80, "plateau": True}
        early = tempo_lines(dict(base, lesson=5))[-1]
        words = tempo_lines(dict(base, lesson=daily.WORDS_FROM_LESSON))[-1]
        calls = tempo_lines(dict(base, lesson=daily.CALLS_FROM_LESSON))[-1]
        self.assertTrue(early.endswith("Oft hilft ein Tag Pause."))
        self.assertNotIn("Wörter", early)
        self.assertTrue(words.endswith("Wörter statt Gruppen."))
        self.assertNotIn("Rufzeichen", words)
        self.assertTrue(calls.endswith("Wörter und Rufzeichen statt Gruppen."))

    def test_end_note_without_a_star(self):
        from morsetrainer.widgets.daily_panel import end_note
        self.assertEqual(end_note(True, []), "Tagesübung geschafft.")
        self.assertIn("deine Sterne bleiben", end_note(False, [daily.DABEI]))
        self.assertIn("kein Stern", end_note(False, []))
        self.assertNotIn("Sterne bleiben", end_note(False, []))

    def test_today_line_only_states_what_there_is(self):
        from morsetrainer.widgets.daily_panel import today_line
        self.assertEqual(today_line({"chars": 190, "streak": 14}, 5),
                         "Heute: 190 Zeichen gehört, beste Serie 14, 5 Zeichen schon in Fach 2 oder höher.")
        self.assertEqual(today_line({"chars": 190, "streak": 2}, 0), "Heute: 190 Zeichen gehört.")
        self.assertEqual(today_line({"chars": 0, "streak": 0}, 3), "")


class ProgressReasonTest(unittest.TestCase):
    """Der Stern „Fortschritt“ nennt, wofür es ihn gab."""

    def test_every_reason_is_named(self):
        from morsetrainer.widgets.daily_panel import progress_reasons, stars_named
        entry = {"progress": ["box:K", "box:M", "box:R", daily.LESSON_UP, daily.TEMPO_UP, daily.BAND_UP],
                 "boxes": {"K": 3, "M": 3, "R": 4}, "lesson_to": 12, "tempo_to": 14, "band_to": "medium"}
        self.assertEqual(progress_reasons(entry), "K, M erstmals in Fach 3, R erstmals in Fach 4, neue Lektion 12, "
                                                  "neues Tagestempo 14 WPM, erstmals Band „mittel“")
        self.assertIn("Fortschritt (K, M", stars_named([daily.WEITER], entry))

    def test_older_or_damaged_days_still_get_a_text(self):
        from morsetrainer.widgets.daily_panel import progress_reasons, stars_named
        self.assertEqual(progress_reasons({"progress": ["box:K", daily.TEMPO_UP], "boxes": 5, "tempo_to": "x"}),
                         "K erstmals in Fach 3 oder höher, neues Tagestempo")
        self.assertEqual(stars_named([daily.WEITER]), "★ Fortschritt")
