"""Tests für die Diplome (core/awards.py)."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (Pfad und sounddevice-Attrappe)
from morsetrainer.core import awards, daily, db, diploma, koch, stats, words
from morsetrainer.core.awards import Data, Session
from morsetrainer.widgets import awards_panel as panel

DAY = date(2026, 10, 1)


def day(offset=0):
    return DAY + timedelta(days=offset)


def session(mode, offset=0, chars=(), groups=(), **config_and_summary):
    config = {"mode": mode, "wpm": 20, "start_time": f"{day(offset).isoformat()}T20:00:00"}
    summary = {}
    for key, value in config_and_summary.items():
        (summary if key in ("total", "correct", "accuracy_pct", "extra_keys", "completed", "duration_s",
                            "first_try_correct", "first_try_total", "band_gain_min", "band_min") else config)[key] = value
    return Session(day(offset), config, summary, list(chars), list(groups))


def result(mode, offset=0, **fields):
    return {"mode": mode, "day": day(offset), "time": f"{day(offset).isoformat()}T20:00:00", **fields}


def data(sessions=(), results=(), review=None, practice=None):
    return Data(list(sessions), list(results), review or {}, practice or {})


def dates(key, d):
    return awards.evaluate(d, today=day(100))[key].dates


class LevelDatesTest(unittest.TestCase):
    def test_silver_needs_two_days(self):
        events = [(day(0), 30), (day(0), 31), (day(3), 26)]
        self.assertEqual(awards.level_dates(events, (20, 25, 30), two_days=True), [day(0), day(3), None])
        self.assertEqual(awards.level_dates(events, (20, 25, 30)), [day(0), day(0), day(0)])


class AwardsTest(unittest.TestCase):
    def test_koch_needs_first_tries_and_fast_chars(self):
        ok = session("group", 0, lesson=12, first_try_correct=46, first_try_total=50)
        slow = session("group", 1, lesson=30, wpm=15, first_try_correct=50, first_try_total=50)
        few = session("group", 2, lesson=30, first_try_correct=40, first_try_total=40)
        self.assertEqual(dates("koch", data([ok, slow, few])), [day(0), None, None])

    def test_koch_gold_with_final_lesson(self):
        runs = [session("group", 0, lesson=25, first_try_correct=50, first_try_total=50),
                session("group", 1, lesson=40, first_try_correct=50, first_try_total=50)]
        # Silber und höher an zwei verschiedenen Tagen: Lektion 40 zählt auch für 25.
        self.assertEqual(dates("koch", data(runs)), [day(0), day(1), None])
        final = koch.lesson_of(koch.FINAL_CHARSET)
        runs.append(session("group", 2, lesson=final, first_try_correct=50, first_try_total=50))
        self.assertEqual(dates("koch", data(runs)), [day(0), day(1), None])  # erst ein Tag mit 41
        runs.append(session("continuous", 4, lesson=final, content="chars", total=60, correct=60,
                            accuracy_pct=100.0))
        self.assertEqual(dates("koch", data(runs)), [day(0), day(1), day(4)])

    def test_koch_entry_at_final_lesson_needs_a_second_day(self):
        # Einstieg in Lektion 41: ein Glückstreffer bringt nur Bronze.
        final = koch.lesson_of(koch.FINAL_CHARSET)
        runs = [session("group", 0, lesson=final, first_try_correct=58, first_try_total=60),
                session("group", 0, lesson=final, first_try_correct=59, first_try_total=60)]
        self.assertEqual(dates("koch", data(runs)), [day(0), None, None])
        runs.append(session("group", 1, lesson=final, first_try_correct=57, first_try_total=60))
        self.assertEqual(dates("koch", data(runs)), [day(0), day(1), day(1)])

    def test_worked_all_letters_counts_best_box(self):
        review = {ch: {"box": 0, "best_box": 2, "best_day": day(i).isoformat()} for i, ch in enumerate("ABCDEFGHIJ")}
        self.assertEqual(dates("wal", data(review=review)), [day(9), None, None])
        self.assertEqual(awards.wal_progress(data(review=review)), (10, 26))

    def test_letter_boxes_count_only_when_reached_fast(self):
        # award_box: Fach aus Sitzungen ab 18 WPM; best_box allein (alte Einträge) zählt weiter.
        review = {ch: {"box": 3, "best_box": 3, "award_box": 1, "best_day": day(i).isoformat()}
                  for i, ch in enumerate("ABCDEFGHIJ")}
        self.assertEqual(dates("wal", data(review=review)), [None, None, None])
        review["A"].update(award_box=2, award_day=day(20).isoformat())
        review.update({ch: {"box": 2, "best_box": 2, "best_day": day(0).isoformat()} for ch in "KLMNOPQRS"})
        self.assertEqual(dates("wal", data(review=review))[0], day(20))

    def test_flow_and_qrq_need_full_clean_runs(self):
        flow = dict(content="words", completed=True, duration_s=180, total=100, correct=95, extra_keys=3,
                    farnsworth_wpm=15, charset=koch.lesson_charset(20))
        runs = [session("continuous", 0, **flow), session("continuous", 1, **{**flow, "extra_keys": 10}),
                session("continuous", 2, **{**flow, "completed": False})]
        self.assertEqual(dates("flow", data(runs)), [day(0), None, None])
        runs = [session("continuous", 0, **{**flow, "user_words": True}),
                session("continuous", 1, **{**flow, "charset": koch.lesson_charset(10)}),
                session("continuous", 2, wpm=25, **{**flow, "farnsworth_wpm": None}),
                session("continuous", 3, wpm=25, **{**flow, "farnsworth_wpm": None})]
        # Eigene Wörter und kleiner Zeichensatz zählen nicht; mit Wörtern höchstens Silber.
        self.assertEqual(dates("flow", data(runs)), [day(2), day(3), None])
        for run in runs[2:]:
            run.config["content"] = "phrases"  # Gold an zwei Tagen
        self.assertEqual(dates("flow", data(runs)), [day(2), day(3), day(3)])
        for run in runs[2:]:
            run.config["content"] = "plain"  # Klartext wie Abkürzungen: höchstens Silber
        self.assertEqual(dates("flow", data(runs)), [day(2), day(3), None])
        qrq = dict(content="chars", group_len=5, charset=koch.lesson_charset(40), completed=True,
                   duration_s=200, total=300, correct=290, extra_keys=0)
        runs = [session("continuous", 0, wpm=26, **qrq), session("continuous", 1, wpm=25, **qrq),
                session("continuous", 2, wpm=30, farnsworth_wpm=20, **qrq),
                session("continuous", 3, wpm=30, **{**qrq, "charset": "KMURES"})]
        self.assertEqual(dates("qrq", data(runs)), [day(0), day(1), None, None])

    def test_highspeed_needs_connected_text_at_full_speed(self):
        hs = dict(content="qso", charset=koch.lesson_charset(40), completed=True, duration_s=200, total=300,
                  correct=290, extra_keys=0)
        runs = [session("continuous", 0, wpm=31, **hs), session("continuous", 1, wpm=30, **{**hs, "content": "phrases"}),
                session("continuous", 2, wpm=40, farnsworth_wpm=25, **hs),                    # Farnsworth
                session("continuous", 3, wpm=40, **{**hs, "content": "words"}),               # einzelne Wörter
                session("continuous", 4, wpm=40, **{**hs, "content": "plain"}),
                session("continuous", 5, wpm=40, **{**hs, "charset": "KMURES"}),              # kleiner Zeichensatz
                session("continuous", 6, wpm=40, **{**hs, "user_words": True}),
                session("continuous", 7, wpm=40, **{**hs, "extra_keys": 40}),                 # zu viele überzählige
                session("continuous", 8, wpm=40, **{**hs, "completed": False})]
        self.assertEqual(dates("highspeed", data(runs)), [day(0), day(1), None, None])
        # Gold und Platin erst an einem zweiten Tag mit 35 bzw. 40 WPM.
        runs += [session("continuous", 9, wpm=36, **hs), session("continuous", 10, wpm=40, **hs)]
        self.assertEqual(dates("highspeed", data(runs)), [day(0), day(1), day(10), None])
        runs.append(session("continuous", 11, wpm=41, **hs))
        self.assertEqual(dates("highspeed", data(runs)), [day(0), day(1), day(10), day(11)])
        self.assertEqual(awards.BY_KEY["highspeed"].targets, (25, 30, 35, 40))
        self.assertEqual(awards.BY_KEY["highspeed"].from_lesson, koch.LCWO_LESSONS)

    def test_qrn_levels(self):
        base = dict(charset=koch.lesson_charset(30), total=200, correct=180, accuracy_pct=90.0,
                    farnsworth_wpm=12, band_gain=100)
        runs = [session("group", 0, band="medium", **base),
                session("group", 1, band="heavy", **{**base, "accuracy_pct": 86.0}),
                session("group", 2, band="heavy", **{**base, "band_gain": 50}),
                session("group", 3, band="light", **{**base, "charset": "KMURES"})]
        self.assertEqual(dates("qrn", data(runs)), [day(0), day(1), None])

    def test_qrn_counts_lowest_gain_and_fluent_first_tries(self):
        base = dict(charset=koch.lesson_charset(30), band="light", total=200, correct=200, accuracy_pct=100.0,
                    band_gain=100)
        runs = [session("group", 0, **base, band_gain_min=0),  # Regler im Lauf heruntergezogen
                session("group", 1, **base, first_try_correct=170, first_try_total=200),  # zu viel überlegt
                session("group", 2, **base, first_try_correct=185, first_try_total=200, band_gain_min=100)]
        self.assertEqual(dates("qrn", data(runs))[0], day(2))

    def test_qrn_counts_weakest_band_level_of_the_run(self):
        base = dict(charset=koch.lesson_charset(30), total=200, correct=200, accuracy_pct=100.0, band_gain=100,
                    band_gain_min=100, wpm=20, farnsworth_wpm=12, completed=True, extra_keys=0, duration_s=200)
        runs = [session("group", 0, band="heavy", band_min="light", **base),  # mittendrin leichter gestellt
                session("group", 1, band="heavy", band_min=None, **base),     # zwischendurch aus
                session("continuous", 2, band="medium", band_min="medium", **{**base, "band_gain_min": 80}),
                session("continuous", 3, band="medium", band_min="medium", content="chars", **base)]
        self.assertEqual([(d, rank) for d, rank, _ in awards._qrn_runs(data(runs))], [(day(0), 1), (day(3), 2)])
        plain = session("continuous", 4, band="medium", band_min="medium", content="words", **base)
        self.assertEqual(awards._qrn_runs(data([plain])), [])  # Klartext zählt nicht

    def test_hints_show_how_close_the_next_level_is(self):
        base = dict(charset=koch.lesson_charset(30), total=200, correct=170, accuracy_pct=85.0, band_gain=100)
        status = awards.evaluate(data([session("group", 0, band="medium", **base)]), today=day(1))["qrn"]
        self.assertEqual(status.hint[1], {"band": "leicht", "share": 85, "need": 90})
        self.assertIn("leicht: 85 % (nötig 90 %)", panel.detail_text(awards.BY_KEY["qrn"], status))
        run = result("contest", 0, wpm=22, activity=1, minutes=10, correct=8, total=9, busted=1)
        hint = awards.evaluate(data(results=[run]), today=day(1))["contest"].hint
        self.assertEqual(hint[1], {"wpm": 20, "rate": 8, "need": 10, "errors": 1, "share": 11})
        hint = awards.evaluate(data(), today=day(1))["confusion"].hint
        self.assertIn("Noch kein Paar", hint[0])
        bad = [("B", "D", False)] * 6 + [("B", "B", True)] * 50 + [("D", "D", True)] * 50
        clean = [("B", "B", True)] * 2 + [("D", "D", True)] * 2
        sessions = [session("single", 0, chars=bad)] + [session("single", i, chars=clean) for i in range(1, 11)]
        hint = awards.evaluate(data(sessions), today=day(10))["confusion"].hint
        self.assertEqual(hint[1], {"pair": "B/D", "days": 18, "tries": 20, "need": 40})

    def test_rufz_full_runs_without_prefix_filter(self):
        runs = [result("rufz", 0, total=50, score=3600, start_wpm=20, prefixes=[]),
                result("rufz", 1, total=50, score=3700, start_wpm=20, prefixes=["DL"]),
                result("rufz", 2, total=50, score=9000, start_wpm=16, prefixes=[]),
                result("rufz", 3, total=50, score=3500)]  # alter Eintrag ohne Bedingungen
        self.assertEqual(dates("rufz", data(results=runs)), [day(0), day(3), None, None])

    def test_contest_rate_and_errors(self):
        bronze = result("contest", 0, wpm=22, activity=1, minutes=10, correct=12, total=13, busted=1)
        silver = dict(wpm=25, activity=2, minutes=10, correct=20, total=20)
        short = result("contest", 3, wpm=35, activity=3, minutes=5, correct=20, total=20)
        runs = [bronze, result("contest", 1, **silver), result("contest", 2, **silver), short]
        self.assertEqual(dates("contest", data(results=runs)), [day(0), day(2), None])

    def test_wpx_prefixes(self):
        self.assertEqual(awards.wpx_prefix("DL1ABC/P"), "DL1")
        self.assertEqual(awards.wpx_prefix("OE/DL1ABC"), "OE0")
        self.assertEqual(awards.wpx_prefix("2E0ABC"), "2E0")
        self.assertEqual(awards.wpx_prefix("W1AW/4"), "W4")
        calls = [(f"DL{i}ABC", f"DL{i}ABC", True) for i in range(10)] + [("K1ABC", "K1ABC", False)]
        groups = [(f"W{i}XX", f"W{i}XX", True) for i in range(10)] * 2  # doppelt zählt einmal
        contest = result("contest", 1, wpm=22, calls=[f"{p}{i}A" for p in ("F", "G", "I", "N", "R", "S", "VE", "JA")
                                                       for i in range(10)])
        slow = [session("callsign", 2, wpm=15, groups=[(f"SP{i}X", f"SP{i}X", True) for i in range(10)]),
                result("contest", 2, wpm=16, calls=["OK1A", "HA1A"])]  # unter 18 WPM zählt nicht
        d = data([session("callsign", 0, groups=calls + groups), slow[0]], [contest, slow[1]])
        status = awards.evaluate(d, today=day(5))["wpx"]
        self.assertEqual((status.value, status.dates[0]), (100, day(1)))

    def test_headphones_needs_three_in_a_row(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0)
        runs = [result("qso_head", 0, wpm=21, **good), result("qso_head", 0, wpm=16, **good),
                result("qso_head", 1, wpm=22, **{**good, "replays": 1}),
                result("qso_head", 2, wpm=21, **good), result("qso_head", 2, wpm=20, **good),
                result("qso_head", 3, wpm=25, **good)]
        self.assertEqual(dates("headphones", data(results=runs)), [day(3), day(3), None])

    def test_headphones_silver_needs_normal_length(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=26)
        short = [result("qso_head", 0, length="Kurz", **good)] * 3
        self.assertEqual(dates("headphones", data(results=short)), [day(0), None, None])
        long = [result("qso_head", 1, length="Normal", **good)] * 3
        self.assertEqual(dates("headphones", data(results=short + long)), [day(0), day(1), day(1)])

    def test_short_qsos_neither_break_nor_extend_the_silver_series(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=26)
        normal = lambda day_: result("qso_head", day_, length="Normal", **good)
        short = lambda day_: result("qso_head", day_, length="Kurz", **good)
        mixed = [normal(0), short(0), normal(0), short(1), normal(1)]
        self.assertEqual(dates("headphones", data(results=mixed)), [day(0), day(1), day(1)])
        missed = result("qso_head", 1, length="Normal", kind="ragchew", correct=1, total=3, replays=0, wpm=26)
        broken = [normal(0), normal(0), missed, normal(1), short(1), normal(1)]
        self.assertEqual(dates("headphones", data(results=broken))[1], None)

    def test_bronze_counts_every_length(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=26)
        for lengths in (("Kurz",) * 3, ("Normal",) * 3, ("Kurz", "Normal", "Lang"), ("Lang", "Kurz", "Normal", "Kurz")):
            rows = [result("qso_head", 0, length=n, **good) for n in lengths]
            old = dates("headphones", data(results=rows))
            self.assertIsNotNone(old[0], lengths)

    def test_headphones_hint_counts_normal_qsos_in_a_row(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=16)
        rows = [result("qso_head", 0, length="Kurz", **good)] * 3 + [result("qso_head", 1, length="Normal", **good)] * 2
        status = awards.evaluate(data(results=rows), today=day(2))["headphones"]
        self.assertEqual(status.hint[1], {"n": 2, "need": 3})

    def test_qso_awards_need_fast_chars_where_known(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=16)
        slow = [result("qso_head", 0, char_wpm=16, **good)] * 3
        self.assertEqual(dates("headphones", data(results=slow))[0], None)
        self.assertEqual(dates("first_qso", data(results=slow)), [None])
        fast = [result("qso_head", 1, char_wpm=20, **good)] * 3
        self.assertEqual(dates("headphones", data(results=slow + fast))[0], day(1))
        # ohne gespeichertes Zeichentempo (ältere Daten)
        self.assertEqual(dates("first_qso", data(results=[result("qso_quiz", 2, **good)])), [day(2)])

    def test_skipped_head_copy_breaks_the_run(self):
        good = dict(kind="ragchew", correct=3, total=3, replays=0, wpm=16)
        runs = [result("qso_head", 0, **good)] * 2 + [result("qso_head", 0, kind="ragchew", correct=0, total=3,
                                                              wpm=16, skipped=True)] + [result("qso_head", 0, **good)]
        self.assertEqual(dates("headphones", data(results=runs))[0], None)

    def test_confusion_overcome_after_28_clean_days(self):
        bad = [("B", "D", False)] * 6 + [("B", "B", True)] * 50 + [("D", "D", True)] * 50
        clean = [("B", "B", True)] * 2 + [("D", "D", True)] * 2
        sessions = [session("single", 0, chars=bad)] + [session("single", i, chars=clean) for i in range(1, 29)]
        self.assertEqual(dates("confusion", data(sessions))[0], day(28))
        self.assertIsNone(dates("confusion", data(sessions[:-1]))[0])

    def test_endurance_and_heard(self):
        practice = {day(i).isoformat(): 600 for i in range(0, 20, 2)}
        practice[day(1).isoformat()] = 300
        self.assertEqual(dates("endurance", data(practice=practice))[0], day(18))
        chars = [("K", "K", True)] * 2500
        sessions = [session("single", 0, chars=chars), session("word", 1, chars=chars),
                    session("group", 2, wpm=15, chars=chars), session("group", 3, chars=chars)]
        self.assertEqual(dates("heard", data(sessions))[0], day(3))  # Wörter und 15 WPM zählen nicht

    def test_endurance_ignores_future_days(self):
        practice = {day(i).isoformat(): 900 for i in range(10)}  # ab heute: 10 Tage
        status = awards.evaluate(data(practice=practice), today=day(0))["endurance"]
        self.assertEqual((status.value, status.dates[0]), (1, None))
        self.assertEqual(dates("endurance", data(practice=practice))[0], day(9))

    def test_star_collector(self):
        all_three = {"stars": ["dabei", "sauber", "weiter"]}
        days = {day(i).isoformat(): all_three for i in range(16)}  # 48 Sterne
        days[day(20).isoformat()] = {"stars": ["dabei"]}             # 49
        days[day(30).isoformat()] = {"stars": ["dabei", "weiter"]}   # 51: Bronze
        days["kaputt"] = all_three
        d = Data([], [], {}, {}, {"days": days})
        status = awards.evaluate(d, today=day(100))["stars"]
        self.assertEqual(status.dates[0], day(30))
        self.assertEqual(status.value, 51)
        self.assertEqual(dates("stars", data()), [None] * 4)  # ohne Tagesübung

    def test_star_collector_exact_thresholds(self):
        all_three = {"stars": list(daily.STAR_ORDER)}
        days = {day(i).isoformat(): all_three for i in range(16)}  # 48 Sterne
        days[day(16).isoformat()] = {"stars": [daily.DABEI]}         # 49
        d = Data([], [], {}, {}, {"days": days})
        self.assertEqual(dates("stars", d), [None] * 4)
        days[day(17).isoformat()] = {"stars": [daily.DABEI]}         # genau 50
        self.assertEqual(dates("stars", d)[0], day(17))
        self.assertEqual(awards.BY_KEY["stars"].targets, (50, 200, 500, 1000))

    def test_star_collector_all_levels(self):
        all_three = {"stars": list(daily.STAR_ORDER)}
        days = {day(i).isoformat(): all_three for i in range(334)}  # 1002 Sterne
        status = awards.evaluate(Data([], [], {}, {}, {"days": days}), today=day(400))["stars"]
        self.assertEqual(status.dates, [day(16), day(66), day(166), day(333)])

    def test_star_collector_ignores_duplicates_and_unknown(self):
        days = {day(0).isoformat(): {"stars": [daily.DABEI] * 60 + ["x"] * 60}}
        self.assertEqual(awards.evaluate(Data([], [], {}, {}, {"days": days}), today=day(1))["stars"].value, 1)

    def test_star_collector_ignores_future_days(self):
        all_three = {"stars": list(daily.STAR_ORDER)}
        days = {day(i).isoformat(): all_three for i in range(17)}  # ab heute: 51 Sterne
        status = awards.evaluate(Data([], [], {}, {}, {"days": days}), today=day(0))["stars"]
        self.assertEqual(status.value, 3)
        self.assertEqual(status.dates, [None] * 4)

    def test_star_collector_counts_today(self):
        all_three = {"stars": list(daily.STAR_ORDER)}
        days = {day(i).isoformat(): all_three for i in range(16)}   # 48 Sterne
        days[day(16).isoformat()] = all_three                        # heute: 51
        status = awards.evaluate(Data([], [], {}, {}, {"days": days}), today=day(16))["stars"]
        self.assertEqual(status.dates[0], day(16))

    def test_star_collector_exact_silver_and_diamond(self):
        all_three = {"stars": list(daily.STAR_ORDER)}

        def reached(full_days, last_stars, level):
            days = {day(i).isoformat(): all_three for i in range(full_days)}
            days[day(full_days).isoformat()] = {"stars": list(daily.STAR_ORDER[:last_stars])}
            return awards.evaluate(Data([], [], {}, {}, {"days": days}), today=day(400))["stars"].dates[level]

        self.assertEqual(reached(66, 2, 1), day(66))   # genau 200
        self.assertIsNone(reached(66, 1, 1))           # 199
        self.assertEqual(reached(333, 1, 3), day(333))  # genau 1000
        self.assertIsNone(reached(332, 2, 3))          # 998

    def test_star_collector_ignores_damaged_star_lists(self):
        for entry in ({"stars": "dabei,sauber,weiter"}, {"stars": None}, ["dabei", "sauber"]):
            d = Data([], [], {}, {}, {"days": {day(0).isoformat(): entry}})
            self.assertEqual(awards.evaluate(d, today=day(1))["stars"].value, 0, entry)

    def test_unlevelled_awards(self):
        quiz = result("qso_quiz", 0, kind="ragchew", correct=5, total=5, replays=0, wpm=15)
        self.assertEqual(dates("first_qso", data(results=[quiz])), [day(0)])
        contests = [result("contest", i, contest=kind, total=30, correct=28, nil=2)
                    for i, kind in enumerate(awards.CONTEST_KINDS)]
        self.assertEqual(dates("all_contests", data(results=contests)), [day(4)])
        self.assertEqual(dates("club", data([session("network", 2, duration_s=600)]))[0], day(2))
        led = result("network", 1, role="trainer", duration_s=240)
        self.assertIsNone(dates("club", data([session("network", 1, duration_s=300)], [led]))[0])  # 9 Min.
        evening = [session("network", 3, duration_s=300), session("network", 3, duration_s=300)]
        self.assertEqual(dates("club", data(evening))[0], day(3))  # Durchgänge eines Abends zählen zusammen
        led_long = result("network", 4, role="trainer", duration_s=660)
        self.assertEqual(dates("club", data(results=[led_long]))[0], day(4))
        old_log = session("network", 5)  # Protokoll ohne Dauer (ältere Daten): Teilnahme genügt
        self.assertEqual(dates("club", data([old_log]))[0], day(5))

    def test_club_levels_count_evenings(self):
        evenings = [session("network", i, duration_s=600) for i in range(40)]
        self.assertEqual(dates("club", data(evenings)), [day(0), day(4), day(14), day(39)])
        same_day = [session("network", 0, duration_s=600)] * 5
        self.assertEqual(dates("club", data(same_day)), [day(0), None, None, None])  # ein Abend
        groups = [(q, q, True) for q in awards.Q_GROUPS]
        q = [session("word", 0, groups=groups * 2), session("word", 1, groups=groups)]
        self.assertEqual(dates("q_groups", data(q)), [day(1)])
        review = {d: {"box": 2, "day": day(int(d)).isoformat()} for d in awards.DIGITS}
        self.assertEqual(dates("digits", data(review=review)), [day(9)])


def reached(key, d, level=0):
    """Hat das Diplom `key` mit den Daten `d` die Stufe `level` (0 = Bronze) erreicht?"""
    return dates(key, d)[level] is not None


class LingoAwardTest(unittest.TestCase):
    """Funkerdeutsch: je Wort dreimal beim ersten Hören, an zwei Tagen."""

    def runs(self, words, days=(0, 1), per_day=(2, 1), mode="word"):
        return data([session(mode, d, groups=[(w, w, True) for w in words for _ in range(n)])
                     for d, n in zip(days, per_day)])

    def test_three_hits_on_two_days_count(self):
        self.assertIsNotNone(dates("lingo", self.runs(awards.LINGO[:20]))[0])
        self.assertIsNone(dates("lingo", self.runs(awards.LINGO[:19]))[0])
        self.assertIsNone(dates("lingo", self.runs(awards.LINGO[:20], per_day=(1, 1)))[0])
        self.assertIsNone(dates("lingo", self.runs(awards.LINGO[:20], days=(0,), per_day=(3,)))[0])
        self.assertIsNone(dates("lingo", self.runs(awards.LINGO[:20], mode="group"))[0])

    def test_every_word_can_be_sent_in_word_mode(self):
        self.assertEqual(len(set(awards.LINGO)), 50)
        self.assertLessEqual(set(awards.LINGO), set(words.WORDS))
        self.assertFalse(set(awards.LINGO) & set(awards.Q_GROUPS))

    def test_hint_names_open_words(self):
        status = awards.evaluate(self.runs(awards.LINGO[:2]), today=day(5))["lingo"]
        self.assertEqual(status.hint[1]["words"].split()[0], awards.LINGO[2])


class GlobetrotterAwardTest(unittest.TestCase):
    """Weltenbummler: nur Rufzeichen aus der Liste, je Land einmal."""

    def evaluate(self, sent, listed):
        runs = [session("callsign", 0, groups=[(c, c, True) for c in sent])]
        with mock.patch.object(awards, "_listed_countries", return_value=listed):
            return awards.evaluate(data(runs), today=day(1))["globetrotter"]

    def test_countries_count_once_and_only_listed_calls(self):
        listed = {"DL1AA": "DL", "DL2BB": "DL", "F5CC": "F", "I1DD": "I"}
        status = self.evaluate(["DL1AA", "DL2BB", "F5CC/P", "OE/I1DD", "G4ZZZ"], listed)
        self.assertEqual(status.value, 2)

    def test_bronze_needs_thirty_countries(self):
        listed = {f"A{i}B": str(i) for i in range(30)}
        self.assertIsNotNone(self.evaluate(list(listed), listed).dates[0])
        self.assertIsNone(self.evaluate(list(listed)[:29], listed).dates[0])

    def test_without_list_the_hint_says_what_is_missing(self):
        status = self.evaluate(["DL1AA"], {})
        self.assertEqual(status.value, 0)
        self.assertIn("Rufzeichenliste", status.hint[0])


class QuickAwardTest(unittest.TestCase):
    """Blitzmerker: je Zeichen zehn schnelle Treffer an zwei Tagen."""

    CHARS = awards.LETTERS + awards.DIGITS

    def evaluate(self, latency, hits=5, days=(0, 1), chars=CHARS, charset=CHARS, mode="single"):
        rows = [(c, c, True, None, latency) for c in chars for _ in range(hits)]
        runs = [session(mode, d, charset=charset) for d in days]
        for run in runs:
            run.digest = awards.digest_of(rows, [])
        return awards.evaluate(data(runs), today=day(5))["quick"]

    def test_levels_follow_the_answer_time(self):
        self.assertEqual([d is not None for d in self.evaluate(0.8).dates], [True, True, False])
        self.assertEqual([d is not None for d in self.evaluate(1.01).dates], [False, False, False])

    def test_needs_all_characters_ten_hits_two_days_and_a_large_set(self):
        for status in (self.evaluate(0.5, hits=4), self.evaluate(0.5, days=(0,), hits=10),
                       self.evaluate(0.5, chars=self.CHARS[1:]), self.evaluate(0.5, charset="ABC"),
                       self.evaluate(0.5, mode="group")):
            self.assertIsNone(status.dates[0])

    def test_assumed_and_retry_answers_do_not_count(self):
        event = {"type": "char", "char": "A", "typed": "A", "correct": True, "latency_s": 0.5}
        digest = awards._events_digest([event, {**event, "latency_assumed": True}, {**event, "retry": True}])
        self.assertEqual(digest.quick, {"A": [1, 1, 1]})
        self.assertEqual(awards._digest_from_json(awards._digest_to_json(digest)).quick, digest.quick)


class AwardBoundaryTest(unittest.TestCase):
    """Die Schwellen der Diplome auf den Wert genau, mit festen Zahlen statt der Konstanten
    (Mutationsproben des Test-Prüfers): Wer eine Schwelle verschiebt, soll es hier merken."""

    def test_levels_and_first_lessons_are_fixed(self):
        expected = {
            "koch": ((10, 25, koch.FINAL_LESSON), 1), "wal": ((1, 2, 3), 1), "flow": ((10, 15, 22), 15),
            "qrq": ((20, 25, 30, 35), 40), "highspeed": ((25, 30, 35, 40), koch.LCWO_LESSONS),
            "qrn": ((1, 2, 3), 25), "rufz": ((2000, 3500, 5500, 7500), 27),
            "contest": ((1, 2, 3), koch.FINAL_LESSON), "wpx": ((100, 400, 1200, 2000), 25),
            "headphones": ((15, 20, 25), koch.FINAL_LESSON), "confusion": ((1, 3, 6), 5),
            "endurance": ((10, 50, 150, 365), None), "stars": ((50, 200, 500, 1000), None),
            "heard": ((5000, 25000, 100000, 250000), None), "club": ((1, 5, 15, 40), None),
            "lingo": ((20, 35, 50), 22), "quick": ((1, 2, 3), 39), "globetrotter": ((30, 50, 70), 25),
        }
        for key, (targets, from_lesson) in expected.items():
            award = awards.BY_KEY[key]
            self.assertEqual((award.targets, award.from_lesson), (targets, from_lesson), key)

    def test_a_full_run_is_at_least_180_seconds(self):
        flow = dict(content="plain", charset=koch.lesson_charset(20), completed=True, total=100, correct=100,
                    extra_keys=0, wpm=20)
        qrq = dict(content="chars", group_len=5, charset=koch.lesson_charset(40), completed=True, total=100,
                   correct=100, extra_keys=0, wpm=20)
        highspeed = dict(content="qso", charset=koch.lesson_charset(40), completed=True, total=100,
                         correct=100, extra_keys=0, wpm=25)
        for key, config in (("flow", flow), ("qrq", qrq), ("highspeed", highspeed)):
            self.assertTrue(reached(key, data([session("continuous", 0, duration_s=180, **config)])), key)
            self.assertFalse(reached(key, data([session("continuous", 0, duration_s=179, **config)])), key)

    def test_clean_runs_need_90_percent_after_extra_keys(self):
        flow = dict(content="plain", charset=koch.lesson_charset(20), completed=True, duration_s=200, total=100,
                    wpm=20)
        qrq = dict(content="chars", group_len=5, charset=koch.lesson_charset(40), completed=True, duration_s=200,
                   total=100, wpm=20)
        highspeed = dict(content="qso", charset=koch.lesson_charset(40), completed=True, duration_s=200,
                         total=100, wpm=25)
        for key, config in (("flow", flow), ("qrq", qrq), ("highspeed", highspeed)):
            ok = session("continuous", 0, correct=90, extra_keys=0, **config)
            low = session("continuous", 0, correct=89, extra_keys=0, **config)
            extra = session("continuous", 0, correct=95, extra_keys=5, **config)       # 90 %
            too_many = session("continuous", 0, correct=95, extra_keys=6, **config)    # 89 %
            self.assertTrue(reached(key, data([ok])), key)
            self.assertFalse(reached(key, data([low])), key)
            self.assertTrue(reached(key, data([extra])), key)
            self.assertFalse(reached(key, data([too_many])), key)

    def test_flow_with_single_words_counts_at_most_21_9_wpm(self):
        run = dict(content="words", charset=koch.lesson_charset(20), completed=True, duration_s=200, total=100,
                   correct=100, extra_keys=0, wpm=30)
        self.assertEqual(awards.evaluate(data([session("continuous", 0, **run)]), today=day(1))["flow"].value, 21.9)
        run["content"] = "qso"
        self.assertEqual(awards.evaluate(data([session("continuous", 0, **run)]), today=day(1))["flow"].value, 30)

    def test_flow_needs_18_wpm_characters_and_qrq_5_character_groups(self):
        flow = dict(content="plain", charset=koch.lesson_charset(20), completed=True, duration_s=200, total=100,
                    correct=100, extra_keys=0)
        self.assertTrue(reached("flow", data([session("continuous", 0, wpm=18, **flow)])))
        self.assertFalse(reached("flow", data([session("continuous", 0, wpm=17, **flow)])))
        qrq = dict(content="chars", charset=koch.lesson_charset(40), completed=True, duration_s=200, total=100,
                   correct=100, extra_keys=0, wpm=20)
        self.assertTrue(reached("qrq", data([session("continuous", 0, group_len=5, **qrq)])))
        self.assertFalse(reached("qrq", data([session("continuous", 0, group_len=4, **qrq)])))

    def test_qrn_conditions_on_the_value(self):
        base = dict(charset=koch.lesson_charset(25), total=200, correct=200, accuracy_pct=100.0, band="light",
                    farnsworth_wpm=12, band_gain=100, wpm=20)
        self.assertTrue(reached("qrn", data([session("group", 0, **base)])))
        for change in ({"band_gain": 99}, {"total": 199}, {"wpm": 19}, {"farnsworth_wpm": 11},
                       {"charset": koch.lesson_charset(24)}):
            self.assertFalse(reached("qrn", data([session("group", 0, **{**base, **change})])), change)

    def test_qrn_share_85_percent_for_heavy_90_for_the_others(self):
        base = dict(charset=koch.lesson_charset(25), total=200, farnsworth_wpm=12, band_gain=100, wpm=20)

        def reaches(band, percent):
            run = session("group", 0, band=band, correct=percent * 2, accuracy_pct=float(percent), **base)
            return reached("qrn", data([run]))
        self.assertTrue(reaches("heavy", 85))
        self.assertFalse(reaches("heavy", 84))
        self.assertTrue(reaches("light", 90))
        self.assertFalse(reaches("light", 89))
        self.assertTrue(reaches("medium", 90))
        self.assertFalse(reaches("medium", 89))

    def test_rufz_needs_50_callsigns_and_20_wpm_at_the_start(self):
        self.assertTrue(reached("rufz", data(results=[result("rufz", 0, total=50, score=2000, start_wpm=20)])))
        self.assertFalse(reached("rufz", data(results=[result("rufz", 0, total=49, score=2000, start_wpm=20)])))
        self.assertFalse(reached("rufz", data(results=[result("rufz", 0, total=50, score=2000, start_wpm=19)])))

    def contest_level(self, **fields):
        """Höchste Stufe, die zwei gleiche Läufe an zwei Tagen erreichen (ab Silber nötig)."""
        run = {**dict(wpm=20, activity=1, minutes=10, correct=10, total=10), **fields}
        found = dates("contest", data(results=[result("contest", 0, **run), result("contest", 1, **run)]))
        return sum(d is not None for d in found)

    def test_contest_level_1_needs_20_wpm_10_qsos_in_10_minutes_and_10_percent_errors(self):
        self.assertEqual(self.contest_level(), 1)
        self.assertEqual(self.contest_level(wpm=19), 0)
        self.assertEqual(self.contest_level(correct=9, total=9), 0)
        self.assertEqual(self.contest_level(minutes=9.5), 0)                       # kürzer als 10 Minuten
        self.assertEqual(self.contest_level(minutes=20, correct=19, total=19), 0)  # 9,5 QSOs in 10 Minuten
        self.assertEqual(self.contest_level(minutes=20, correct=20, total=20), 1)  # 10 QSOs in 10 Minuten
        self.assertEqual(self.contest_level(correct=100, total=100, busted=10), 1)  # genau 10 %
        self.assertEqual(self.contest_level(correct=100, total=100, busted=11), 0)

    def test_contest_level_2_needs_25_wpm_activity_2_20_qsos_and_5_percent_errors(self):
        silver = dict(wpm=25, activity=2, correct=100, total=100)
        self.assertEqual(self.contest_level(**{**silver, "busted": 5}), 2)     # genau 5 %
        self.assertEqual(self.contest_level(**{**silver, "busted": 6}), 1)
        self.assertEqual(self.contest_level(**{**silver, "wpm": 24}), 1)
        self.assertEqual(self.contest_level(**{**silver, "activity": 1}), 1)
        self.assertEqual(self.contest_level(**{**silver, "correct": 19, "total": 19}), 1)
        self.assertEqual(self.contest_level(**{**silver, "correct": 20, "total": 20}), 2)

    def test_contest_level_3_needs_30_wpm_activity_3_25_qsos_and_at_most_1_error(self):
        gold = dict(wpm=30, activity=3, correct=25, total=100)
        self.assertEqual(self.contest_level(**gold), 3)
        self.assertEqual(self.contest_level(**{**gold, "busted": 1}), 3)
        self.assertEqual(self.contest_level(**{**gold, "busted": 2}), 2)      # 2 Fehler: nur 2 % -> Silber
        self.assertEqual(self.contest_level(**{**gold, "wpm": 29}), 2)
        self.assertEqual(self.contest_level(**{**gold, "activity": 2}), 2)
        self.assertEqual(self.contest_level(**{**gold, "correct": 24}), 2)

    def test_endurance_counts_days_with_10_minutes_and_club_evenings_10_minutes(self):
        practice = {day(i).isoformat(): 600 for i in range(10)}
        self.assertTrue(reached("endurance", data(practice=practice)))
        practice[day(9).isoformat()] = 599
        self.assertFalse(reached("endurance", data(practice=practice)))

        def evening(seconds):
            return data([session("network", 0, duration_s=seconds)])
        self.assertTrue(reached("club", evening(600)))
        self.assertFalse(reached("club", evening(599)))

    def test_worked_all_letters_boxes_and_counts(self):
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        def box(**by_char):
            return {ch: {"box": 0, "best_box": by_char.get(ch, 0), "award_box": by_char.get(ch, 0),
                         "best_day": day(0).isoformat(), "award_day": day(0).isoformat()}
                    for ch in letters + "0123456789"}
        nine = box(**{ch: 2 for ch in letters[:9]})
        ten = box(**{ch: 2 for ch in letters[:10]})
        self.assertFalse(reached("wal", data(review=nine)))        # 9 Buchstaben in Fach 3 reichen nicht
        self.assertTrue(reached("wal", data(review=ten)))
        gold = box(**{**{ch: 5 for ch in letters}, **{d: 3 for d in "0123456789"}})
        self.assertTrue(reached("wal", data(review=gold), level=2))
        letters_low = box(**{**{ch: 4 for ch in letters}, **{d: 3 for d in "0123456789"}})
        self.assertFalse(reached("wal", data(review=letters_low), level=2))   # Buchstaben nur in Fach 5
        digits_low = box(**{**{ch: 5 for ch in letters}, **{d: 2 for d in "0123456789"}})
        self.assertFalse(reached("wal", data(review=digits_low), level=2))    # Ziffern nur in Fach 3


class ConfusionBoundaryTest(unittest.TestCase):
    """„Verwechslung überwunden“: wann ein Paar als Problem gilt (30 Tage, die häufigsten 10,
    mindestens 5 Verwechslungen, mindestens 5 % Anteil)."""

    @staticmethod
    def pair_state(sessions):
        _overcome, open_pairs, _attempts, _confusions = awards._confusion_state(data(sessions))
        return open_pairs

    @staticmethod
    def one_run(offset, confusions, tries_each, first="B", second="D"):
        """Ein Durchgang: `confusions`-mal `first` als `second` getippt; je Zeichen `tries_each` Versuche."""
        chars = ([(first, second, False)] * confusions + [(first, first, True)] * (tries_each - confusions)
                 + [(second, second, True)] * tries_each)
        return session("single", offset, chars=chars)

    def test_at_least_5_confusions(self):
        self.assertEqual(list(self.pair_state([self.one_run(0, 5, 20)])), [frozenset("BD")])
        self.assertEqual(self.pair_state([self.one_run(0, 4, 20)]), {})

    def test_at_least_5_percent_of_the_tries(self):
        self.assertEqual(list(self.pair_state([self.one_run(0, 5, 50)])), [frozenset("BD")])   # 5 von 100
        self.assertEqual(self.pair_state([self.one_run(0, 5, 51)]), {})                         # 5 von 102

    def test_window_is_30_days(self):
        inside = [self.one_run(0, 3, 10), self.one_run(29, 2, 10)]     # Tag 0 und Tag 29: im Fenster
        outside = [self.one_run(0, 3, 10), self.one_run(30, 2, 10)]    # Tag 0 fällt heraus
        self.assertEqual(list(self.pair_state(inside)), [frozenset("BD")])
        self.assertEqual(self.pair_state(outside), {})

    def test_only_the_10_most_frequent_pairs_count(self):
        others = ["AEIOUHSTMN"[i] for i in range(10)]
        crowd = [self.one_run(0, 6, 20, first=ch, second="X") for ch in others]   # zehn Paare mit je 6
        self.assertNotIn(frozenset("BD"), self.pair_state(crowd + [self.one_run(0, 5, 20)]))   # nur Platz 11
        self.assertIn(frozenset("BD"), self.pair_state(crowd[:9] + [self.one_run(0, 5, 20)]))  # Platz 10


class OverviewTest(unittest.TestCase):
    def test_progress_and_second_day(self):
        koch_runs = [session("group", 0, lesson=18, first_try_correct=50, first_try_total=50)]
        status = awards.evaluate(data(koch_runs), today=day(5))["koch"]
        self.assertEqual((status.next_level, status.progress), (1, (18, 25)))
        self.assertEqual(panel.next_text(awards.BY_KEY["koch"], status), "Silber: 18 / 25 Lektionen")
        qrq = dict(content="chars", group_len=5, charset=koch.lesson_charset(40), completed=True,
                   duration_s=200, total=300, correct=290, extra_keys=0)
        status = awards.evaluate(data([session("continuous", 0, wpm=26, **qrq)]), today=day(5))["qrq"]
        self.assertTrue(status.second_day)
        self.assertEqual(panel.next_text(awards.BY_KEY["qrq"], status), "Silber: an einem zweiten Tag wiederholen")
        status = awards.evaluate(data(), today=day(5))["first_qso"]
        self.assertEqual((panel.seals_text(awards.BY_KEY["first_qso"], status),
                          panel.next_text(awards.BY_KEY["first_qso"], status)), ("–", "–"))

    def test_detail_shows_every_level(self):
        koch_runs = [session("group", 0, lesson=18, first_try_correct=50, first_try_total=50)]
        status = awards.evaluate(data(koch_runs), today=day(5))["koch"]
        lines = panel.detail_text(awards.BY_KEY["koch"], status).splitlines()
        self.assertIn("Bronze ab 10 Lektionen: erreicht am " + day(0).strftime("%d.%m.%Y"), lines)
        self.assertIn("Silber ab 25 Lektionen: 18 / 25", lines)
        self.assertIn(f"Gold ab {koch.FINAL_LESSON} Lektionen: 18 / {koch.FINAL_LESSON}", lines)
        qrq = dict(content="chars", group_len=5, charset=koch.lesson_charset(40), completed=True,
                   duration_s=200, total=300, correct=290, extra_keys=0)
        status = awards.evaluate(data([session("continuous", 0, wpm=26, **qrq)]), today=day(5))["qrq"]
        self.assertIn("Silber ab 25 WPM: an einem zweiten Tag wiederholen",
                      panel.detail_text(awards.BY_KEY["qrq"], status).splitlines())
        review = {ch: {"box": 2, "best_box": 2, "best_day": day(0).isoformat()} for ch in "ABCDEFG"}
        text = panel.detail_text(awards.BY_KEY["wal"], awards.evaluate(data(review=review), today=day(5))["wal"])
        self.assertIn("Bronze: 10 Buchstaben haben schon einmal Fach 3 erreicht – 7 / 10", text)
        self.assertIn("Silber: alle 26 Buchstaben haben schon einmal Fach 3 erreicht – 7 / 26", text)
        text = panel.detail_text(awards.BY_KEY["contest"], awards.evaluate(data(), today=day(5))["contest"])
        self.assertIn("Gold: ≥ 30 WPM, Aktivität ≥ 3, 25 QSOs in 10 Min., höchstens 1 Fehler – noch offen", text)

    def test_club_without_seal_comes_last(self):
        rows = awards.overview({"seals": {}, "seeded": True}, awards.evaluate(data(), today=day(5)))
        award, status = rows[-1]
        self.assertEqual(award.key, "club")
        self.assertEqual(panel.next_text(award, status), "gemeinsam im Netzwerk")
        statuses = awards.evaluate(data([session("network", 0, duration_s=600)]), today=day(5))
        keys = [a.key for a, _ in awards.overview({"seals": {}, "seeded": True}, statuses)]
        self.assertEqual(keys, [a.key for a in awards.AWARDS])

    def test_diploma_shows_only_the_reached_step(self):
        text = panel.diploma_condition(awards.BY_KEY["contest"], 2)
        self.assertIn("Gold: ≥ 30 WPM", text)
        self.assertNotIn("Bronze", text)
        self.assertIn("Bronze: ", panel.detail_text(awards.BY_KEY["qrn"], awards.evaluate(data())["qrn"]))

    def test_protocol_dates_win_and_stay(self):
        state = {"seals": {"club": {"0": day(-3).isoformat()}, "endurance": {"0": day(-9).isoformat()}},
                 "seeded": True}
        rows = dict(awards.overview(state, awards.evaluate(data([session("network", 0)]), today=day(5))))
        self.assertEqual(rows[awards.BY_KEY["club"]].dates, [day(-3), None, None, None])  # altes Siegel = Bronze
        endurance = rows[awards.BY_KEY["endurance"]]
        self.assertEqual((endurance.dates[0], endurance.next_level, endurance.progress), (day(-9), 1, (0, 50)))
        self.assertIn("Bronze ab 10 Tagen: erreicht am", panel.detail_text(awards.BY_KEY["endurance"], endurance))


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        directory = Path(self.tmp.name)
        self.patch = mock.patch.object(stats, "STATS_DIR", directory)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_first_check_seeds_silently_then_reports_new(self):
        club = data([session("network", 0, duration_s=600)])
        self.assertEqual(awards.check(today=day(5), data=club), ([], 1))
        self.assertEqual(awards.seals_of(awards.load(), "club"), {0: day(0)})  # Tag des Erreichens
        quiz = result("qso_quiz", 6, kind="ragchew", correct=5, total=5, replays=0, wpm=15)
        more = data([session("network", 0, duration_s=600)], [quiz])
        self.assertEqual(awards.check(today=day(7), data=more), ([("first_qso", 0)], None))
        self.assertEqual(awards.seals_of(awards.load(), "first_qso"), {0: day(7)})
        self.assertEqual(awards.check(today=day(8), data=data()), ([], None))  # nichts geht verloren
        self.assertIn("club", awards.load()["seals"])


    def test_star_collector_reads_saved_daily_state(self):
        all_three = {"stars": list(daily.STAR_ORDER)}
        daily.save({"days": {day(i).isoformat(): all_three for i in range(17)}})
        self.assertEqual(awards.evaluate(today=day(20))["stars"].dates[0], day(16))

    def test_check_passes_its_day_to_the_star_collector(self):
        # Weit in der Vergangenheit: Mit dem echten Datum statt `today` zählten
        # alle 51 Sterne schon beim ersten Aufruf.
        all_three = {"stars": list(daily.STAR_ORDER)}
        d = Data([], [], {}, {}, {"days": {day(i).isoformat(): all_three for i in range(-400, -383)}})
        self.assertEqual(awards.check(today=day(-395), data=d), ([], 0))
        self.assertEqual(awards.seals_of(awards.load(), "stars"), {})
        self.assertEqual(awards.check(today=day(-384), data=d), ([("stars", 0)], None))
        self.assertEqual(awards.seals_of(awards.load(), "stars"), {0: day(-384)})

DIGEST_LINES = [
    {"type": "config", "mode": "callsign", "start_time": "2026-10-01T20:00:00"},
    {"type": "char", "char": "K", "typed": "K", "correct": True},
    {"type": "char", "char": "K", "typed": "R", "correct": False},
    {"type": "char", "char": "M", "typed": "M", "correct": True},
    {"type": "group", "sent": "DL4YM", "typed": "DL4YM", "first": True},
    {"type": "group", "sent": "DK1AB", "typed": "DK1AB"},
    {"type": "group", "sent": "DF2CD", "typed": "DF2C", "first": False},
    {"type": "summary", "total": 3},
]


class DigestTest(unittest.TestCase):
    """Auszüge der Durchgänge: einmal aus den Zeilen berechnet, dann aus der
    Datenbank gelesen; veraltete werden neu berechnet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(stats, "STATS_DIR", Path(self.tmp.name))
        self.patch.start()
        awards._session_cache.clear()

    def tearDown(self):
        awards._session_cache.clear()
        self.patch.stop()
        self.tmp.cleanup()


    def test_seals_with_unknown_levels_are_ignored(self):
        """Stufen außerhalb 0–3 (von Hand geändert, neuere Version) würden die Lebenslinie abstürzen lassen."""
        odd = {"seals": {"koch": {"4": "2026-11-01", "-1": "2026-11-02", "1": "2026-11-03", "x": "2026-11-04"}}}
        self.assertEqual(awards.seals_of(odd, "koch"), {1: date(2026, 11, 3)})
    def test_digest_counts(self):
        d = awards.digest_of([("K", "K", True), ("K", "R", False), ("S", "H", False), ("H", "S", False),
                              ("M", "", False), ("M", "MM", False)],
                             [("DL4YM", "DL4YM", True), ("DK1AB", "DK1AB", None), ("DF2CD", "DF2CD", False)])
        self.assertEqual(d.attempts, {"K": 2, "S": 1, "H": 1, "M": 2})
        self.assertEqual(d.correct, 1)
        self.assertEqual(d.confusions, [(frozenset("KR"), 1), (frozenset("SH"), 2)])
        self.assertEqual(d.first_ok, {"DL4YM": 1})
        self.assertEqual(d.legacy_ok, {"DK1AB": 1})
        self.assertEqual(awards._digest_from_json(json.loads(json.dumps(awards._digest_to_json(d)))), d)

    def test_retries_after_an_error_do_not_count(self):
        # Die erneute Abfrage nach einem Fehler zählt in Statistik, Lernkartei und Gewichtung
        # nicht (stats.record_char); sonst hörte man für das Diplom „Zeichen gehört“ mehr Zeichen.
        lines = [DIGEST_LINES[0],
                 {"type": "char", "char": "K", "typed": "R", "correct": False},
                 {"type": "char", "char": "K", "typed": "K", "correct": True, "retry": True},
                 {"type": "char", "char": "M", "typed": "M", "correct": True},
                 {"type": "summary", "total": 3}]
        tests.write_session(lines)
        [loaded] = awards._load_sessions()
        self.assertEqual(loaded.digest.correct, 1)
        self.assertEqual(loaded.digest.attempts, {"K": 1, "M": 1})

    def test_stored_digest_is_used_instead_of_the_lines(self):
        session_id = tests.write_session(DIGEST_LINES)
        [first] = awards._load_sessions()
        self.assertEqual(set(db.digests([session_id], awards.DIGEST_VERSION)), {session_id})
        db._write("DELETE FROM events WHERE session_id = ?", (session_id,))
        awards._session_cache.clear()
        [again] = awards._load_sessions()
        self.assertEqual(again.digest, first.digest)
        self.assertEqual(again.digest.attempts, {"K": 2, "M": 1})

    def test_other_version_is_recomputed(self):
        session_id = tests.write_session(DIGEST_LINES)
        with mock.patch.object(awards, "DIGEST_VERSION", 0):
            awards._load_sessions()
        db._write("UPDATE digests SET data = ? WHERE session_id = ?", ('{"attempts": {}, "correct": 99, '
                  '"confusions": [], "first_ok": {}, "legacy_ok": {}}', session_id))
        awards._session_cache.clear()
        [loaded] = awards._load_sessions()
        self.assertEqual(loaded.digest.correct, 2)
        self.assertEqual(set(db.digests([session_id], awards.DIGEST_VERSION)), {session_id})

    def test_unreadable_lines_are_not_stored_as_empty_digest(self):
        session_id = tests.write_session(DIGEST_LINES)
        read = db._read

        def failing(sql, params=(), strict=False):
            if "FROM events" in sql and strict:
                raise db.Error("disk I/O error")
            return read(sql, params, strict)

        awards._failed.discard("digests")
        with mock.patch.object(db, "_read", failing), mock.patch.object(awards.errorlog, "record") as record:
            self.assertEqual(awards._load_sessions(), [])  # diesmal ohne den Durchgang
            awards._load_sessions()
        record.assert_called_once()  # einmal je Programmlauf ins Fehlerprotokoll
        self.assertEqual(db.digests([session_id], awards.DIGEST_VERSION), {})
        [loaded] = awards._load_sessions()  # wieder lesbar: richtig gezählt
        self.assertEqual(loaded.digest.correct, 2)
        awards._failed.discard("digests")

    def test_saving_digests_waits_only_briefly_for_another_window(self):
        import sqlite3
        import time
        session_id = tests.write_session(DIGEST_LINES)
        other = sqlite3.connect(db.path(), isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")  # das andere Fenster schreibt gerade
            start = time.monotonic()
            with self.assertRaises(db.Error):
                db.save_digests({session_id: {}}, awards.DIGEST_VERSION)
            self.assertLess(time.monotonic() - start, 2)
            [loaded] = awards._load_sessions()  # Auswertung geht trotzdem
            self.assertEqual(loaded.digest.correct, 2)
        finally:
            other.execute("ROLLBACK")
            other.close()
        self.assertEqual(db._read("PRAGMA busy_timeout"), [(db.BUSY_TIMEOUT_MS,)])

    def test_cache_of_another_database_is_released(self):
        tests.write_session(DIGEST_LINES)
        awards._load_sessions()
        db.close()  # z. B. Sicherung zurückgespielt: neue Generation
        awards._load_sessions()
        self.assertEqual({key[0] for key in awards._session_cache}, {db.generation})

    def test_huge_hand_edited_count_is_harmless(self):
        huge = awards.Digest({}, 0, [], {"QRL": 10 ** 12}, {})
        runs = [awards.Session(day(i), {"mode": "word", "wpm": 20}, {}, digest=huge) for i in (0, 1)]
        self.assertEqual(awards.evaluate(data(runs), today=day(5))["q_groups"].value, 1)

    def test_digest_goes_with_its_session(self):
        session_id = tests.write_session(DIGEST_LINES)
        awards._load_sessions()
        db.delete_session(session_id)
        self.assertEqual(db._read("SELECT COUNT(*) FROM digests"), [(0,)])

    def test_awards_from_database_match_awards_from_lines(self):
        lines = [{"type": "config", "mode": "callsign", "start_time": "2026-10-01T20:00:00", "wpm": 20}]
        lines += [{"type": "group", "sent": call, "typed": call, "first": True} for call in ("DL4YM", "W1AW", "JA1XY")]
        lines.append({"type": "summary", "total": 3})
        tests.write_session(lines)
        from_db = awards.evaluate(today=day(100))["wpx"]
        groups = [(call, call, True) for call in ("DL4YM", "W1AW", "JA1XY")]
        from_lines = awards.evaluate(data([session("callsign", 0, groups=groups)]), today=day(100))["wpx"]
        self.assertEqual(from_db.value, 3)
        self.assertEqual((from_db.value, from_db.dates), (from_lines.value, from_lines.dates))

class DamagedDataTest(unittest.TestCase):
    """Von Hand veränderte oder beschädigte Dateien dürfen die Prüfung nach
    der Übung nicht jedes Mal scheitern lassen."""

    def test_session_lines_with_wrong_types(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STATS_DIR", Path(tmp)):
            session_id = tests.write_session([
                {"type": "config", "mode": "single", "start_time": "2026-10-01T20:00:00"},
                {"type": "char", "char": "K", "typed": None, "correct": False},
                {"type": "char", "char": ["K"], "typed": "K", "correct": True},
                {"type": "group", "sent": "KM", "typed": 5, "first": "ja"},
                {"type": "summary", "total": 2},
            ])
            db._write("INSERT INTO events (session_id, type, data) VALUES (?, '', '[1, 2]')", (session_id,))
            [loaded] = awards._load_sessions()
        self.assertEqual(loaded.digest, awards.digest_of([("K", "", False), ("", "K", True)], [("KM", "", None)]))

    def test_damaged_stored_digest_is_recomputed(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STATS_DIR", Path(tmp)):
            session_id = tests.write_session(DIGEST_LINES)
            awards._load_sessions()
            for broken in ('{"attempts": {"K": "viele"}}', '[1]', '{"attempts": {}, "correct": 1, "confusions": '
                           '[["K", "K", 1]], "first_ok": {}, "legacy_ok": {}}'):
                db._write("UPDATE digests SET data = ? WHERE session_id = ?", (broken, session_id))
                awards._session_cache.clear()
                [loaded] = awards._load_sessions()
                self.assertEqual(loaded.digest.attempts, {"K": 2, "M": 1}, broken)

    def test_failing_award_leaves_the_others(self):
        club = data([session("network", 0, duration_s=600)])
        awards._failed.clear()
        with mock.patch.object(awards, "_koch", side_effect=TypeError("kaputt")), \
                mock.patch.object(awards.errorlog, "record") as record:
            statuses = awards.evaluate(club, today=day(1))
            awards.evaluate(club, today=day(1))
        self.assertEqual(statuses["koch"].dates, [None] * len(awards.BY_KEY["koch"].targets))
        self.assertEqual(statuses["club"].dates[0], day(0))
        record.assert_called_once()  # je Diplom und Programmlauf einmal ins Fehlerprotokoll
        awards._failed.clear()

    def test_band_of_wrong_type(self):
        broken = session("group", 0, band=["heavy"], lesson=20, total=50, correct=50)
        self.assertEqual(awards._qrn_runs(data([broken])), [])


class DiplomaTest(unittest.TestCase):
    def test_page_shows_award_level_call_and_date(self):
        award = awards.BY_KEY["koch"]
        page = diploma.diploma_html("Koch", "Silber", diploma.seal_colors(1), panel.diploma_condition(award, 1),
                                    "03.10.2026", "DL0ABC", "Erika",
                                    labels={"title": "Diplom", "awarded": "verliehen an"})
        for text in ("Koch", "Silber", "DL0ABC", "Erika", "03.10.2026", "Silber ab 25 Lektionen", "landscape"):
            self.assertIn(text, page)
        club = awards.BY_KEY["club"]
        self.assertTrue(panel.diploma_condition(club, 0).endswith("Bronze ab 1 Abend"))
        self.assertTrue(panel.diploma_condition(club, 1).endswith("Silber ab 5 Abenden"))
        self.assertTrue(panel.diploma_condition(awards.BY_KEY["confusion"], 0).endswith("Bronze ab 1 Paar"))
        plain = diploma.diploma_html("Clubabend", "", diploma.seal_colors(0, levels=False), "<b>", "1.1.", "")
        self.assertNotIn("verliehen", plain)
        self.assertIn("&lt;b&gt;", plain)

    def test_award_name_in_morse(self):
        self.assertEqual(diploma.morse_of("Koch"), [["-.-", "---", "-.-.", "...."]])
        self.assertEqual(diploma.morse_of("Hör-Test!")[0][:3], ["....", "---", "."])  # Ö als OE
        self.assertEqual(diploma.morse_svg("", "#000"), "")
        self.assertEqual(diploma.morse_svg("E", "#000").count("<rect"), 1)


class SealStarTest(unittest.TestCase):
    """Der Stern auf dem Siegel ist in jeder Palette lesbar (im Hohen Kontrast ist die Textfarbe
    Weiß, die Siegel sind hell)."""

    def test_star_is_readable_on_every_seal_in_both_palettes(self):
        from morsetrainer.widgets import theme
        before = theme.PALETTE
        self.addCleanup(theme.set_palette, before)
        fills = [fill for fill, _edge in diploma.SEAL_COLORS] + [diploma.SEAL_PLAIN[0]]
        for name in ("light", "contrast"):
            theme.set_palette(name)
            for fill in fills:
                self.assertGreaterEqual(panel._contrast(panel.star_color(fill), fill), 4.5, (name, fill))

    def test_star_keeps_the_text_color_where_that_is_readable(self):
        from morsetrainer.widgets import theme
        self.addCleanup(theme.set_palette, theme.PALETTE)
        theme.set_palette("light")
        self.assertEqual(panel.star_color("#ffffff"), theme.TEXT)
        theme.set_palette("contrast")
        self.assertEqual(panel.star_color("#e3b53b"), "#000000")  # Gold, helle Fläche: Weiß wäre kaum zu sehen


class DiplomaNumberTest(unittest.TestCase):
    DAY = date(2026, 10, 4)

    def test_number_is_readable(self):
        self.assertEqual(diploma.diploma_number("dl1abc ", "koch", 2, self.DAY), "DL1ABC-KOCH-G-20261004")
        self.assertEqual(diploma.diploma_number("DL1ABC", "qrq", 3, self.DAY), "DL1ABC-QRQ-P-20261004")
        self.assertEqual(diploma.diploma_number("DL1ABC", "first_qso", None, self.DAY), "DL1ABC-FIRSTQSO-20261004")
        self.assertEqual(diploma.diploma_number("  ", "koch", 0, self.DAY), "")

    def test_diploma_shows_number(self):
        award = awards.BY_KEY["koch"]
        page = panel.diploma_page(award, 2, self.DAY, "DL1ABC", "Max")
        for text in ("Nr. DL1ABC-KOCH-G-20261004", "Max", "Gold", "04.10.2026", "landscape"):
            self.assertIn(text, page)
        self.assertNotIn("Nr.", panel.diploma_page(award, 2, self.DAY, "", "Max"))
        plain = panel.diploma_page(awards.BY_KEY["first_qso"], 0, self.DAY, "DL1ABC", "")
        self.assertIn("DL1ABC-FIRSTQSO-20261004", plain)


class DiplomaMotifTest(unittest.TestCase):
    DAY = date(2026, 10, 4)

    def test_every_award_has_a_motif_and_the_club_house_exists(self):
        for key in list(awards.BY_KEY) + [diploma.CLUB_MOTIF]:
            svg = diploma.motif_svg(key, "left")
            self.assertTrue(svg.startswith('<svg class="motif left" viewBox="'), key)
            self.assertIn("currentColor", svg)
            self.assertIn("var(--paper", svg)

    def test_diploma_shows_award_motif_left_and_club_house_right(self):
        page = panel.diploma_page(awards.BY_KEY["koch"], 2, self.DAY, "DL1ABC", "Max")
        self.assertEqual(page.count('class="motif left"'), 1)
        self.assertEqual(page.count('class="motif right"'), 1)

    def test_preview_has_stamp_but_no_date_or_number(self):
        page = panel.diploma_page(awards.BY_KEY["headphones"], 1, None, "DL1ABC", "Max")
        for text in ("VORSCHAU", "Silber", "DL1ABC", "Datum: –", 'class="motif left"'):
            self.assertIn(text, page)
        self.assertNotIn("Nr.", page)
        self.assertNotIn("VORSCHAU", panel.diploma_page(awards.BY_KEY["headphones"], 1, self.DAY, "DL1ABC", "Max"))

    def test_missing_motif_is_left_out(self):
        self.assertEqual(diploma.motif_svg("gibt-es-nicht", "left"), "")
        with mock.patch.object(diploma, "MOTIF_DIR", Path("/nirgends")):
            page = panel.diploma_page(awards.BY_KEY["koch"], 0, self.DAY, "DL1ABC", "")
        self.assertNotIn('class="motif', page)
        self.assertIn("DL1ABC", page)


class DiplomaWindowTest(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("keine Anzeige")
        self.root.withdraw()
        self.tk = tk

    def tearDown(self):
        tests.release_root(self.root, owner=self)

    def test_print_uses_call_and_name_from_the_window(self):
        tk = self.tk
        call, name = tk.StringVar(value="dl1abc"), tk.StringVar(value="Max")
        window = panel.DiplomaWindow(self.root, [("koch", 2, date(2026, 10, 4))], call, name)
        with mock.patch.object(panel, "print_diploma", return_value=("Im Browser geöffnet", True)) as printed:
            window._print(awards.BY_KEY["koch"], 2, date(2026, 10, 4))
        printed.assert_called_once_with(awards.BY_KEY["koch"], 2, date(2026, 10, 4), "DL1ABC", "Max")
        self.assertEqual(window.note_var.get(), "Im Browser geöffnet")
        window.close()


    def test_preview_button_shows_the_next_open_level(self):
        box = self.tk.Frame(self.root)
        awards_box = panel.AwardsPanel(box, station=lambda: ("DL1ABC", "Max"))
        koch, club = awards.BY_KEY["koch"], awards.BY_KEY["club"]
        done = awards.Status([date(2026, 10, 4)] * 4, 40)
        awards_box.refresh([(koch, awards.Status([date(2026, 10, 1), None, None], 12)), (club, done)])
        awards_box.tree.selection_set("koch")
        awards_box._show_detail()
        self.assertEqual(str(awards_box.preview_button["state"]), "normal")
        with mock.patch.object(panel, "preview_diploma", return_value="ok") as preview:
            awards_box._preview()
        preview.assert_called_once_with(koch, 1, "DL1ABC", "Max")
        self.assertEqual(awards_box.note_var.get(), "ok")
        awards_box.tree.selection_set("club")  # alle Stufen erreicht: keine Vorschau
        awards_box._show_detail()
        self.assertEqual(str(awards_box.preview_button["state"]), "disabled")
        self.assertEqual(awards_box.note_var.get(), "")

if __name__ == "__main__":
    unittest.main()


class RankedWindowsTest(unittest.TestCase):
    def test_matches_summing_each_window_anew(self):
        import random
        pairs = [(a, b) for a in "ETIAN" for b in "ETIAN" if a != b]
        for seed in range(40):
            rng = random.Random(seed)
            per_day, day = {}, date(2026, 1, 1)
            for _ in range(rng.randint(1, 80)):
                day += timedelta(days=rng.choice([1, 1, 2, 9, 40]))
                per_day[day] = {p: rng.randint(1, 9) for p in rng.sample(pairs, rng.randint(0, 6))}
            days = sorted(per_day)
            expected = []
            for each in days:
                window = awards._window_sum(per_day, each - timedelta(days=awards.CONFUSION_WINDOW - 1), each)
                expected.append((each, sorted(window.items(), key=lambda item: -item[1])[:awards.CONFUSION_TOP]))
            got = list(awards._ranked_windows(per_day, days, awards.CONFUSION_WINDOW, awards.CONFUSION_TOP))
            self.assertEqual(got, expected, seed)
