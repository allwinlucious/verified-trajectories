"""The check of the fast planner next to ties follows motions in fractions, and finds an answer that is longer, wrong or missing."""
import json
import math
import random
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from fractions import Fraction as F
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fast
import check_fast_group
import measure_sided
from measure_sided import judge, upper_displacement
from check_fast import (FIXED, INF, LAST, LONGEST, PACES, Motion, Ramps, allowed, allowing, around, blend, drawn, ends, faulty, follow, judged, last,
                        last_steep, may_ask, mix_to, on_pace, one, reach, repaired, spare, table, through, up, whole)

REST = (0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 2.0, 1.0, 1.0)
PLAIN = (0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 2.0, 1.0, INF)


def words(*row, flip=0, given=None):
    return Motion(3, flip, (*(given or REST)[:6], (given or REST)[8], 0.0, *row))


def time_of(phases):
    return sum(length for length, _ in phases)


class FastChecker(unittest.TestCase):
    def test_refused_exact_motion_fails_even_if_later_draws_pass(self):
        library = SimpleNamespace(fast_sided=lambda q, out: check_fast.NO_ANSWER)
        refused = measure_sided.measure(library, measure_sided.bounded, 128, 1)
        self.assertEqual(len(refused["misses"]), 1)
        clean = {"misses": []}
        with patch.object(measure_sided, "measure", side_effect=[refused, clean, clean]), redirect_stdout(StringIO()) as log:
            self.assertEqual(measure_sided.main(library), 1)
        self.assertEqual(len(log.getvalue().splitlines()), 3)
        with patch.object(measure_sided, "measure", return_value=clean), redirect_stdout(StringIO()):
            self.assertEqual(measure_sided.main(library), 0)

    def test_exact_directional_cutoff(self):
        def rest(distance):
            return judge((distance, 0., 0., 0., 0., -2., 1., -1., 1., 1.), ramps=True)

        self.assertEqual(rest(6998.), "miss at cutoff")
        self.assertEqual(rest(6998.1), "over by table")
        self.assertEqual(rest(6999.1), "over by ramps")
        self.assertEqual(rest(7001.), "over by speed or acceleration")
        self.assertEqual(judge((0., 1., 0., 1., 0., -1e-6, 1., -1e-6, 1., 1.), ramps=True), "miss before gap")
        self.assertEqual(upper_displacement(F(0), F(0), F(4000), F(1), F(1)), 3500**2)
        self.assertEqual(upper_displacement(F(-2), F(-1), F(1), F(1, 3500), F(1, 3500)), -5250)

    def test_follows_a_motion(self):
        state, speed, acceleration, rate = follow(REST, drawn(REST, (1, 1, 0, 0, 0), 1))
        self.assertEqual((state, speed, acceleration, rate), ((2, 0, 0), 1, 1, 1))
        # The speed is greatest within a phase, where the acceleration passes 0.
        self.assertEqual(follow((0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 9.0, 9.0, 1.0), [(F(2), F(-1))])[1], F(1, 2))
        self.assertIsNone(follow(REST, [(F(-1), F(1))]))
        self.assertEqual(follow(PLAIN, [(F(1), F(1)), (F(1), F(-1))])[0], (1, 0, -1))

    def test_a_motion_has_to_keep_the_limits_as_given(self):
        phases = drawn(REST, (1, 1, 0, 0, 0), 1)
        self.assertTrue(ends(REST, phases))
        for name, limits in (("speed", (1 - 2.0 ** -53, 1.0, 1.0)), ("acceleration", (2.0, 1 - 2.0 ** -53, 1.0)), ("jerk", (2.0, 1.0, 1 - 2.0 ** -53))):
            self.assertFalse(ends((*REST[:6], *limits), phases), name)
        self.assertFalse(ends((*REST[:5], 2.0 ** -60, *REST[6:]), phases), "another acceleration at the end")

    def test_only_what_ends_within_half_counts(self):
        passing = (0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 4.0, 1.0, 1.0)
        cruise = [(F(1), F(0))]
        speed, way = table(passing, F(1))
        self.assertEqual((speed, way), (F(4, 2 ** 43), F(4, 2 ** 43) + F(1, 2 ** 49)))
        for share, counts in ((.49, True), (.51, False)):
            for sign in (-1, 1):
                self.assertEqual(ends((*passing[:3], float(1 + sign * F(share) * way), *passing[4:]), cruise), counts)
                self.assertEqual(ends((*passing[:4], float(1 + sign * F(share) * speed), *passing[5:]), cruise), counts)
        # The place counts with what the speed misses in the time.
        both = (*passing[:3], float(1 + F(3, 8) * way), float(1 + F(3, 8) * speed), *passing[5:])
        self.assertFalse(ends(both, cruise))

    def test_the_table(self):
        passing = (0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 4.0, 1.0, 1.0)
        for given in (passing, (0.0, 1.0, 0.0, 1.0, 2.0, 0.0, 4.0, 3.0, 1.0)):
            self.assertEqual(table(given, F(3)), (F(4, 2 ** 43), F(12, 2 ** 43) + F(1, 2 ** 49)))
        self.assertEqual(table((*passing[:8], INF), F(1)), (0, F(4, 2 ** 48) + F(1, 2 ** 49)))
        self.assertEqual(table(PLAIN, F(3)), (0, F(6, 2 ** 48)))

    def test_the_rounding_of_the_positions_counts_but_not_between_states_at_rest(self):
        cruise = [(1 - F(1, 2 ** 40), F(0))]
        for start, counts in ((0.0, False), (2.0 ** 30, True)):
            self.assertEqual(ends((start, 1.0, 0.0, start + 1, 1.0, 0.0, 4.0, 1.0, 1.0), cruise), counts)
        self.assertEqual(check_fast.rounded((1.0, 0.0, 0.0, 2.0, 0.0, 0.0, 4.0, 1.0, 1.0)), 0)
        phases = drawn(REST, (1, 1, 0, 0, 0), 1)
        self.assertFalse(ends((*REST[:3], math.nextafter(2.0, 3.0), *REST[4:]), phases))

    def test_without_a_jerk_limit_half_of_the_row_counts(self):
        # Half of it is 2^-48 m for each second from rest to rest, and 2^-50 m for each metre of the places besides that for a joint in motion.
        there = [(F(1), F(1)), (F(1), F(-1))]
        for more, counts in ((2, True), (2.0625, False)):
            for sign in (1, -1):
                self.assertEqual(ends((*PLAIN[:3], 1 + sign * more * 2.0 ** -48, *PLAIN[4:]), there), counts)
        given = (4.0, 1.0, 0.0, 6.0, 1.0, 0.0, 2.0, 1.0, INF)
        for more, counts in ((4.25, True), (4.75, False)):
            self.assertEqual(ends((*given[:3], 6 + more * 2.0 ** -48, *given[4:]), [(F(2), F(0))]), counts)
        self.assertFalse(ends((*given[:4], 1 + 2.0 ** -52, *given[5:]), [(F(2), F(0))]), "the speed at the end is that of the target")

    def test_the_joints_of_a_group_have_one_time(self):
        asked = [(0.0, 0.0, 0.0, way, 0.0, 0.0, 3.0, 1.0, INF) for way in (3.0, 4.0)]
        joints = [check_fast.joint(x) for x in asked]
        for first, said in ((Ramps(3.5, 1.5, 1.5, .5, 1.5), "wrong"), (Ramps(4, 1, 1, 2, 1), "right")):
            with patch.object(check_fast, "planned", lambda planner, asked: (0, list(zip(joints, (first, Ramps(4, 2, 2, 0, 2)))))):
                self.assertEqual(judged(None, asked, F(4))[0], said)

        still = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 3.0, 1.0, INF)
        for zero, said in ((-0.0, "wrong"), (0.0, "right")):
            answers = [(check_fast.joint(still), Ramps(time, 0, 0, 0, 0)) for time in (0.0, zero)]
            with patch.object(check_fast, "planned", lambda planner, asked: (0, answers)):
                self.assertEqual(judged(None, [still] * 2, F(0))[0], said, "the times are the same words")

    def test_no_answer_takes_more_than_7000_s(self):
        for long, said in ((7000, "right"), (7001, "wrong")):
            given = (0.0, 1.0, 0.0, float(long), 1.0, 0.0, 2.0, 1.0, 1.0)
            row = check_fast_group.Row(0, 0, 0, 0, long)
            move = check_fast_group.Move(long, 1, 1, row, row, 2)
            with patch.object(check_fast, "planned", lambda planner, asked: (0, [(check_fast.joint(given), move)] * 2)):
                self.assertEqual(judged(None, [given] * 2, F(long))[0], said)
            with patch.object(check_fast, "planned", lambda planner, asked: (0, [(None, words(0, 0, 0, 0, long, given=given))])):
                self.assertEqual(judged(None, [given], F(long))[0], said)

    def test_both_motions_of_a_mix_keep_the_limits(self):
        row = check_fast_group.Row(1, 1, 0, 0, 0)
        still = check_fast_group.Move(4, 1, .5, row, row, 2)
        for a, wrong in ((.5, True), (1.0, False)):
            given = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, a, 1.0)
            self.assertEqual(faulty(given, check_fast.joint(given), still, True), wrong)

    def test_fixed_requests(self):
        for what, ((given, s, row),) in FIXED[:2]:
            phases = drawn(given, row, s)
            self.assertTrue(may_ask(given) and ends(given, phases), what)
            detour, flip = {.2: ((1.3902556780486928, 1.3938474989562635, 0, 0, 0), 1),
                      .0167: ((0.7545719185757138, 0.7545719185757138, 18.881590199972663, 18.881920674782478, 0), 0)}[round(float(time_of(phases)), 4)]
            answer = words(*detour, flip=flip, given=given)
            with patch.object(check_fast, "planned", lambda planner, asked: (0, [(None, answer)])):
                said, longest = judged(None, [given], time_of(phases))
            self.assertEqual(said, "longer", what)
            self.assertGreater(longest, 25 * time_of(phases))

    def test_judges_an_answer(self):
        request = check_fast.joint((0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 2.0, 1.0, INF))
        for given, time, code, answer, said in (
                (REST, F(4), 0, words(1, 1, 0, 0, 0), "right"), (REST, F(4) - F(1, 2 ** 20), 0, words(1, 1, 0, 0, 0), "longer"),
                (REST, F(4), 0, words(0, 0, 0, 0, 0), "wrong"), (REST, F(4), 0, words(1, 1, 0, 0, 0, flip=1), "wrong"),
                (REST, F(4), 0, words(1, 1, 0, 0, -1), "wrong"), (REST, F(4), 0, words(float("nan"), 1, 0, 0, 0), "wrong"),
                (REST, F(4), 9, words(1, 1, 0, 0, 0), "refused"),
                (PLAIN, F(2), 0, Ramps(2, 1, 1, 0, 1), "right"), (PLAIN, F(2), 0, Ramps(2.5, .5, .5, 1.5, .5), "longer"),
                (PLAIN, F(2), 0, Ramps(0, 0, 0, 0, 0), "wrong"), (PLAIN, F(2), 0, Ramps(3, 1, 1, 0, 1), "wrong"), (PLAIN, F(2), 0, Ramps(0, 1, 1, 0, 1), "wrong")):
            with patch.object(check_fast, "planned", lambda planner, asked: (code, [(request, answer)])):
                self.assertEqual(judged(None, [given], time)[0], said, (given, time, code))
        self.assertEqual(allowed(F(0)), F(1, 2 ** 40))

    def test_the_speed_limit_of_an_answer(self):
        self.assertFalse(faulty(REST, None, words(1, 1, 0, 0, 0), False))
        self.assertTrue(faulty((*REST[:6], .99, 1.0, 1.0), None, words(1, 1, 0, 0, 0), False))

    def test_mixes_two_motions(self):
        low, high = reach(F(0), F(0), F(9), F(1), F(2))
        self.assertEqual([follow(PLAIN, phases)[0][:2] for phases in (low, high)], [(-1, 0), (1, 0)])
        mixed = blend(low, high, F(3, 4))
        self.assertEqual((follow(PLAIN, mixed)[0][:2], time_of(mixed)), ((F(1, 2), 0), 2))
        held = mix_to((0.0, 0.0, 0.0, 9.0, 0.0, 0.0, 1.0, 1.0, INF), F(0), F(5))
        self.assertEqual(follow(PLAIN, held)[:2], ((4, 0, 0), 1))
        self.assertIsNone(mix_to((0.0, 0.0, 0.0, 9.0, 0.0, 0.0, 1.0, 1.0, INF), F(1), F(1, 2)))

    def test_a_motion_is_read_as_the_library_reads_it(self):
        given = (0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 2.0, 1.0, 1.0)
        right = lambda: words(0, 0, 0, 0, 1, given=given)
        self.assertFalse(faulty(given, None, right(), False))
        for name, wrong in (("row", 99), ("flip", 2), ("lead", 1), ("down", 1)):
            answer = right()
            setattr(answer, name, wrong)
            self.assertTrue(faulty(given, None, answer, False), name)
        for at, wrong in ((0, 1.0), (4, 2.0), (6, 0.0), (7, 1.0)):
            answer = right()
            answer.words[at] = wrong
            self.assertTrue(faulty(given, None, answer, False), at)
        for wrong in (1.0, -0.0):
            answer = right()
            answer.way[2] = wrong
            self.assertTrue(faulty(given, None, answer, False), wrong)

    def test_repairs_what_is_left_of_a_motion(self):
        start = (0.0, 1.0, 2.0 ** -52, 6.0, 1.0, 0.0, 2.0, 1.0, 1.0)
        phases = drawn(REST, (1, 1, 0, 0, 0), 1)
        self.assertFalse(ends(start, phases))
        found = repaired(start, phases, F(1, 2 ** 50))
        self.assertTrue(ends(start, found))
        self.assertEqual(time_of(found), 4 + F(1, 2 ** 50))

    def test_the_known_motions_of_the_draws(self):
        rng = random.Random(3)
        for jerk in (True, False):
            for kind in ("at a tie", "at the speed limit", "tiny move"):
                for n in (1, 2, 3, 7):
                    asked, time = around(rng, kind, jerk, n)
                    self.assertEqual(len(asked), n)
                    self.assertTrue(time > 0 and all(map(may_ask, asked)))
                    self.assertEqual(len({x[6:9] for x in asked}), n, "limits of their own")
                    if kind == "tiny move":
                        self.assertTrue(all(0 < abs(F(x[3]) - F(x[0])) < abs(F(x[0])) / 2 ** 20 for x in asked))
                    if kind == "at the speed limit":
                        self.assertTrue(all(max(abs(x[1]), abs(x[4])) >= x[6] * (1 - 2.0 ** -42) for x in asked))

    def test_the_known_motions_in_round_phases(self):
        for kind in check_fast.DRAWN:
            rng, signs = random.Random(1), set()
            for _ in range(200):
                (given, phases), = check_fast.gathered(rng, kind, True, 1)
                self.assertTrue(may_ask(given) and ends(given, phases))
                (way, speed, acceleration), *_ = follow(given, phases)
                hair = F(math.ulp(given[1])) + F(math.ulp(given[4]))
                self.assertLessEqual(abs(way - F(given[3])), 3 * F(math.ulp(given[3])) + hair * time_of(phases))
                self.assertLessEqual(abs(speed - F(given[4])), hair)
                start, end = [p[1] == 0 and abs(p[2]) == given[7] for p in (given[:3], given[3:6])]
                self.assertTrue(start if kind == check_fast.LIMIT else end if kind == check_fast.ENDING else True)
                self.assertTrue(kind in (check_fast.LIMIT, check_fast.ENDING) or all((x * 64).is_integer() for x in (given[2], given[5], *given[7:])))
                signs.add((given[1] == 0, (given[2] if given[1] == 0 else given[5]) > 0))
            self.assertGreaterEqual(len(signs), 2 if kind in (check_fast.LIMIT, check_fast.ENDING) else 4, "both directions, and both ends where these are free")

    def test_a_slow_plan_is_no_pass(self):
        class Slow:
            def plan(self, joints, jerk):
                time.sleep(wait)
                return 1, None
        for wait, failed in ((0, False), (.002, True)):
            with patch.dict(check_fast.SLOWEST, {"ordinary": .001, "at a tie": .001}, clear=True), redirect_stdout(StringIO()) as out:
                self.assertEqual(check_fast.timed(Slow(), 3, 2), failed)
            self.assertEqual(out.getvalue().count("FAIL"), 2 * failed)

    def test_how_many_requests_may_go_without_an_answer(self):
        self.assertEqual(check_fast.most_unanswered(check_fast.MEETING, True, 1, 4000), 0)
        self.assertEqual(check_fast.most_unanswered("at a tie", True, 2, 4000), 0)
        self.assertEqual(check_fast.most_unanswered("at a tie", False, 1, 4000), 0)
        self.assertLess(check_fast.most_unanswered(check_fast.LIMIT, True, 1, 4000), .004 * 4000)

    def test_the_known_motions_with_a_pace(self):
        rng = random.Random(5)
        for jerk, n in ((True, 2), (False, 3), (None, 3), (None, 20)):
            for pace in PACES:
                asked, least, cycle, time, _ = allowing(rng, "at a tie", jerk, n, pace)
                self.assertEqual(len(asked), n)
                self.assertEqual((least > 0, cycle > 0), (pace != "cycles", pace != "a duration"))
                self.assertLessEqual(least, time)
                if cycle:
                    self.assertEqual(time, up(round(time / F(cycle)) * F(cycle)))
        self.assertEqual({x[8] < INF for x in asked}, {True, False})

    def test_joints_that_wait_have_motions_of_their_own(self):
        rng = random.Random(6)
        for jerk in (True, False, None):
            asked, _, _, time, waits = allowing(rng, check_fast.LATER, jerk, 4, "a duration")
            self.assertEqual((len(asked), len(waits), len(set(waits))), (4, 4, 4))
            self.assertTrue(all(high > 0 and high + low == high and F(high) + F(low) < time for high, low in waits))

    def test_only_one_joint_waits(self):
        rng = random.Random(331)
        for jerk in (True, False, None):
            for pace in PACES:
                asked, _, _, time, waits = allowing(rng, check_fast.ONE_WAIT, jerk, 4, pace)
                self.assertEqual((len(asked), len(waits), waits.count((0., 0.))), (4, 4, 3))
                self.assertEqual(sum(0 < F(h) + F(l) < time for h, l in waits), 1)

    def test_the_first_time_that_a_pace_allows(self):
        self.assertEqual(whole(1.5, 0.0), (F(3, 2), 0))
        self.assertEqual(whole(1.5, .5), (F(3, 2), 3))
        self.assertEqual(whole(math.nextafter(1.5, 2), .5), (F(2), 4))
        self.assertEqual(whole(0.0, .5), (0, 0))
        # Three cycles of 0.1 s are less than this number, which they are rounded up to.
        self.assertEqual(whole(0.0, .1, 0.30000000000000004), (3 * F(.1), 3))
        self.assertEqual(whole(0.30000000000000004, .1), (4 * F(.1), 4))
        self.assertEqual(whole(0.0, .1, math.nextafter(0.30000000000000004, 1)), (4 * F(.1), 4))
        self.assertEqual(whole(1.0, 0.0, 2.0), (2, 0))

    def test_an_answer_at_a_time_that_the_pace_does_not_allow_is_wrong(self):
        # From rest to rest over 1 with an acceleration of 1: 2 s, and every time after that with a lower peak.
        def answer(time):
            w = time / 2 - math.sqrt(time * time / 4 - 1)
            return Ramps(time, w, w, time - 2 * w, w)

        class Group:
            raised = False

            def __init__(self, time, cycles, code=0):
                self.time, self.cycles, self.code = time, cycles, code

            def call(self, name, joints, answers, least, cycle, cycles, tries):
                answers[0] = answers[1] = answer(self.time)
                cycles._obj.value = self.cycles
                return self.code

        # 2.5 s: peaks of a half, held for 1.5 s.
        for time, cycles, least, cycle, known, said in ((2.5, 0, 2.5, 0.0, F(5, 2), "right"), (2.0, 0, 2.5, 0.0, F(5, 2), "wrong"), (2.5, 0, 2.0, 0.0, F(2), "longer"),
                                                        (2.5, 5, 2.1, .5, F(5, 2), "right"), (2.5, 4, 2.1, .5, F(5, 2), "wrong"), (2.5, 2.5, 2.0, 1.0, F(5, 2), "wrong"),
                                                        (2.5, 5, 0.0, .5, F(2), "longer"), (2.5, 5, 2.6, .5, F(3), "wrong")):
            self.assertEqual(on_pace(Group(time, cycles), [PLAIN, PLAIN], least, cycle, known)[0], said, (time, cycles, least, cycle))
        self.assertEqual(on_pace(Group(2.5, 5, 9), [PLAIN, PLAIN], 0.0, .5, F(5, 2)), ("refused", None))
        for cycles in (17, -1, math.nan, math.inf):
            self.assertEqual(on_pace(Group(2.5, cycles), [PLAIN, PLAIN], 2.5, 0.0, F(5, 2)), ("wrong", None), "a count without a cycle")

    def test_a_joint_that_waits_moves_until_the_arrival(self):
        still, waits = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 1.0, INF), [(.5, 0.0), (.5, 0.0)]

        def said(times, cycles, cycle, least=0.0):
            group = SimpleNamespace(raised=False)
            with patch.object(check_fast, "paced", lambda *_: (0, [(check_fast.joint(still), Ramps(t, 0, 0, t, 0)) for t in times], cycles)):
                return on_pace(group, [still, still], least, cycle, F(2), waits)[0]

        early, late = math.nextafter(1.5, 0), math.nextafter(1.5, 2)
        for cycles, cycle in ((4, .5), (0, 0.0)):
            self.assertEqual(said((1.5, 1.5), cycles, cycle), "right")
            for times in ((early, 1.5), (1.5, early), (late, 1.5)):
                self.assertEqual(said(times, cycles, cycle), "wrong", (times, cycle))
        self.assertEqual(said((1.5, 1.5), 17, 0.0), "wrong")
        self.assertEqual(said((1.5, 1.5), 3, .5), "wrong")

    def test_a_planner_that_is_done_too_early_or_too_late_misses_the_first_time(self):
        for late, more, second, missed in ((0.0, 0, 1.0, False), (-1e-6, 0, 1.0, True), (1e-6, 0, 1.0, True), (0.0, 1, 1.0, True), (0.0, -1, 1.0, True), (0.0, 0, .25, True)):
            def paced(planner, asked, least, cycle, waits=None, late=late, more=more, second=second):
                if waits:
                    count = next(x[3] for x in check_fast.STAYING if x[:3] == (waits[0], least, cycle)) + (late > 0) - (late < 0)
                    times = [check_fast.down(F(up(count * F(cycle))) - sum(map(F, w))) for w in waits]
                    return 0, [(check_fast.joint(x), Ramps(t, 0, 0, t, 0)) for x, t in zip(asked, times)], count
                time = next(x[2] for x in check_fast.ALLOWED if x[:2] == (least, cycle))
                if not time:
                    return check_fast.TOO_LONG, [], 0
                return 0, [(None, Ramps(t, 0, 0, 0, 0)) for t in (time + late, (time + late) * second)], (round(time / cycle) if cycle else 0) + more

            with patch("check_fast.paced", paced), redirect_stdout(StringIO()):
                self.assertEqual(check_fast.allowed_times(SimpleNamespace(raised=False)), missed)

    def test_the_least_time_between_two_states_at_rest_is_not_asked_of_the_planner(self):
        for way, v, a, jerk, time in ((1.0, 2.0, 1.0, INF, 2), (4.0, 2.0, 1.0, INF, 4), (2.0, 2.0, 1.0, 1.0, 4), (-6.0, 2.0, 1.0, 1.0, 6), (.25, 2.0, 1.0, 1.0, 2),
                                      (4.0, 1.0, 4.0, 1.0, 6), (2.0, 1.0, 4.0, 1.0, 4)):
            x = (*PLAIN[:3], way, 0.0, 0.0, v, a, jerk)
            first = check_fast.rest_time([x])
            self.assertTrue(time * (1 - 1e-12) <= first <= time, (x, first))
            self.assertTrue(check_fast.reaches(x, first))
            self.assertFalse(check_fast.reaches(x, math.nextafter(first, 0)))
        # A motion that ends beside the target within the share of the row counts: four of the cycles that end just before 2 s are enough. A little less is not.
        for cycle, count in ((.01, 200), (.5, 4), (math.nextafter(.5, 0), 4), (.49999999999, 5)):
            self.assertEqual(whole(0.0, cycle, check_fast.rest_time([PLAIN, PLAIN]))[1], count)
        early = 2 * F(math.nextafter(.5, 0))
        self.assertTrue(ends((*PLAIN[:3], 1.0, *PLAIN[4:]), [(early, F(1)), (early, F(-1))]))

        def said(cycle, count):
            time = up(count * F(cycle))
            peak = .5 if count == 5 else time / 2
            answer = Ramps(time, peak, peak, time - 2 * peak, peak)
            with patch.object(check_fast, "paced", lambda *_: (0, [(check_fast.joint(PLAIN), answer)] * 2, count)):
                return on_pace(SimpleNamespace(raised=False), [PLAIN, PLAIN], 0.0, cycle, whole(0.0, cycle, check_fast.rest_time([PLAIN, PLAIN]))[0])[0]

        self.assertEqual([said(math.nextafter(.5, 0), count) for count in (4, 5)], ["right", "longer"])
        # A motion may end exactly on half of the row, with the speed limit held and without.
        for way, v, time in ((3 + 2.0 ** -47, 1.0, 4), (1 + 2.0 ** -47, 2.0, 2)):
            x = (*PLAIN[:3], way, 0.0, 0.0, v, 1.0, INF)
            self.assertTrue(check_fast.reaches(x, float(time)))
            self.assertFalse(check_fast.reaches(x, math.nextafter(time, 0)))
            self.assertEqual(whole(0.0, .5, check_fast.rest_time([x, x]))[1], 2 * time)
        for jerk in (True, False, None):
            for pace in check_fast.PACES:
                asked, least, cycle, time, waits = check_fast.resting(random.Random(7), jerk, 3, pace)
                self.assertTrue(all(check_fast.reaches(x, up(time)) for x in asked))
                with patch.object(check_fast, "paced", lambda *_: (9, [], -1.0)):
                    self.assertEqual(on_pace(None, asked, least, cycle, time, waits), ("refused", None))

    def test_the_cycle_in_which_a_joint_just_arrives_counts(self):
        x = (*PLAIN[:3], 1.0, 0.0, 0.0, 2.0, 1.0, INF)
        self.assertEqual(whole(0.0, .5, check_fast.rest_time([x] * 2))[0], 2)
        self.assertEqual(whole(2.25, .5, check_fast.rest_time([x] * 2))[0], F(5, 2))
        for way, v, a, j, time in ((1, 2, 1, INF, 2), (4, 2, 1, INF, 4), (2, 2, 1, 1, 4), (-6, 2, 1, 1, 6), (.25, 2, 1, 1, 2), (4, 1, 4, 1, 6)):
            x = (*PLAIN[:3], float(way), 0.0, 0.0, float(v), float(a), float(j))
            self.assertTrue(check_fast.reaches(x, time), x)
            self.assertFalse(check_fast.reaches(x, F(time) - F(1, 10 ** 9)), x)
        # It counts too where the joint arrives within half of its errors.
        near = (*PLAIN[:3], 1 + 2.0 ** -48, 0.0, 0.0, 2.0, 1.0, INF)
        self.assertTrue(ends(near, [(F(1), F(1)), (F(1), F(-1))]))
        self.assertEqual(whole(0.0, .5, check_fast.rest_time([near] * 2))[0], 2)
        # With a jerk limit a joint from rest to rest has no speeds of its own that errors could be counted from.
        both = (*PLAIN[:3], .25 + 6200 * 2.0 ** -54, 0.0, 0.0, 2.0, 1.0, 1.0)
        e = F(1, 2 ** 45)
        self.assertFalse(ends(both, [(F(1, 2) + e, F(1)), (F(1), F(-1)), (F(1, 2) - e, F(1))]))
        self.assertEqual(whole(0.0, .5, check_fast.rest_time([both] * 2))[0], F(5, 2))
        # Nothing is added to the least time itself, not even the rounding to a float.
        time = 2 - F(1, 2 ** 47) + F(1, 2 ** 95)
        unit = (*PLAIN[:3], 1.0, 0.0, 0.0, 2.0, 1.0, INF)
        self.assertTrue(ends(unit, [(time / 2, F(1)), (time / 2, F(-1))]))
        self.assertLessEqual(check_fast.rest_time([unit] * 2), time)
        self.assertEqual(up(check_fast.rest_time([unit] * 2)), up(time))
        self.assertGreater(F(float.fromhex("0x1.00000000047fdp+1")), check_fast.allowed(check_fast.rest_time([unit] * 2)))
        self.assertLessEqual(check_fast.rest_time([(*PLAIN[:3], 1.0, 0.0, 0.0, 2.0, 1.0, INF)] * 2), 2)
        # And where the hair is many cycles long.
        x = (*PLAIN[:3], 1.0, 0.0, 0.0, 2.0, 1.0, INF)
        self.assertLessEqual(whole(0.0, 2.0 ** -48, check_fast.rest_time([x] * 2))[0], 2)
        self.assertGreater(whole(0.0, 2.0 ** -48, check_fast.rest_time([x] * 2))[0], 2 - F(1, 2 ** 47))

    def test_the_fixed_cases_want_the_end_of_the_cycle(self):
        for time, missed in ((4.5, False), (4.500000000000001, True)):
            with patch.object(check_fast, "ALLOWED", ((4.5, 1.5, 4.5),)), patch.object(check_fast, "STAYING", ()), redirect_stdout(StringIO()), \
                    patch.object(check_fast, "paced", lambda *_: (0, [(None, Ramps(time, 0, 0, 0, 0))] * 2, 3)):
                self.assertEqual(check_fast.allowed_times(SimpleNamespace(raised=False)), missed)

    def test_only_the_code_for_no_answer_counts_as_a_refusal(self):
        x = (*PLAIN[:3], 1.0, 0.0, 0.0, 2.0, 1.0, 1.0)
        for code in (check_fast.NO_ANSWER, 1, 3, 0xffffffff):
            with patch.object(check_fast, "planned", lambda *_: (code, [])), patch.object(check_fast, "paced", lambda *_: (code, [], 0)):
                said = "refused" if code == check_fast.NO_ANSWER else "wrong"
                self.assertEqual(check_fast.judged(None, [x], F(4)), (said, None))
                self.assertEqual(on_pace(None, [x], 0.0, 0.0, F(4)), (said, None))

    def test_no_requests_is_no_pass(self):
        for count in ("0", "-1"):
            with patch.object(sys, "argv", ["", "no library", count]), self.assertRaisesRegex(SystemExit, "REQUESTS"):
                check_fast.main()

    def test_record_identifies_the_block_to_replay(self):
        def each(_, jobs, chunk):
            for name, *_, count in jobs:
                if name.endswith(" 1"):
                    yield {"refused": 1}, [(0, 0, "refused request", 1)]
                else:
                    yield {"right": count}, []

        checks = {name: lambda *_: False for name in ("fixed", "tops", "allowed_times", "timed", "ending")}
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            path = Path(folder) / "counts.json"
            args = ["check_fast.py", "unused", str(check_fast.BLOCK + 1), "331", "--json", str(path)]
            with patch.object(sys, "argv", args), patch.multiple(check_fast, Planner=lambda _: None, each=each, **checks):
                self.assertTrue(check_fast.main())
            text = path.read_text()
            rows = json.loads(text)["results"]
            self.assertEqual(len(text.splitlines()), len(rows) + 2)
            self.assertEqual(rows[0]["right"], check_fast.BLOCK)
            self.assertEqual(rows[0]["exceptions"], [1])

    def test_a_planner_that_never_answers_is_refused(self):
        class Never:
            class library:
                fast_plan = fast_plain = staticmethod(lambda q, r: 9)
                fast_raised_plan = fast_raised_plain = staticmethod(lambda q, r, tries: 9)

            def plan(self, joints, jerk, raised):
                return 9, []

        with patch.dict(check_fast.PLANNERS, {"never": Never()}):
            for kind, n in (("at a tie", 1), ("at a tie", 2), ("restarted", 1), ("restarted", 2)):
                counts, _ = check_fast.block("1", "never", kind, True, n, 5)
                self.assertEqual(counts["right"], 0)
                self.assertEqual(counts["unknown"] + counts["refused"], 5)

    def test_what_a_planner_says_of_raised_limits(self):
        """A joint without a jerk limit from 0 to 1 m at 1 m/s and 1 m/s², under limits as given and under raised ones."""
        x = (0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, INF)

        def answer(code):
            def call(q, r, *_):
                r._obj.time, r._obj.w, r._obj.t1, r._obj.t2, r._obj.t3 = 2.0, 1.0, 1.0, 0.0, 1.0
                return code
            return call

        def raised(tries):
            def call(q, r, word):
                word._obj.value = tries
                return answer(0)(q, r)
            return call
        for code, tries, said in ((0, 0, ("right", False)), (0, 1, ("right", False)), (9, 3, ("right", True)),
                                  (0, 3, ("wrong", False)), (9, 0, ("wrong", False)), (0, 2, ("wrong", False))):
            planner = SimpleNamespace(library=SimpleNamespace(fast_plain=answer(code), fast_raised_plain=raised(tries)))
            with self.subTest(code=code, tries=tries), patch.object(check_fast, "faulty", lambda *_: 0):
                self.assertEqual(check_fast.once_more(planner, x), said)

    def test_rows_next_to_the_longest_time(self):
        for given, row, short in LAST:
            self.assertEqual(spare(given, row) >= 0, short, row)
            self.assertLessEqual(abs(spare(given, row)), LONGEST * F(given[8]) / 2 ** 53)
        rng, seen = random.Random(1), {(draw, side): 0 for draw in (last, last_steep) for side in (-1, 0, 1)}
        for draw in (last, last_steep):
            for _ in range(300):
                given, row, short = draw(rng)
                left = spare(given, row)
                self.assertEqual(left >= 0, short)
                self.assertTrue(all(x >= 0 for x in row[2:]) and row[0] >= given[2] and row[1] >= -given[5])
                self.assertLessEqual(abs(left), LONGEST * F(given[8]) / 2 ** 53)
                (way, speed, acceleration), *_ = follow(given, drawn(given, row, 1))
                self.assertEqual(acceleration, F(given[5]))
                size = max(abs(F(given[4])), F(row[0]) ** 2 / F(given[8]))
                self.assertLess(abs(speed - F(given[4])), size / 2 ** 44)
                self.assertLess(abs(way - F(given[3])), size * LONGEST / 2 ** 44)
                seen[draw, (left > 0) - (left < 0)] += 1
        self.assertGreater(min(seen.values()), 5, "each side of the longest time, and the time itself")

    def test_a_check_that_is_wrong_next_to_the_longest_time_is_found(self):
        right = lambda planner, given, row: 0 if spare(given, row) >= 0 else check_fast.LASTS
        for faults, wrong in ((right, False), (lambda *_: 0, True), (lambda *_: check_fast.LASTS, True)):
            with patch.object(check_fast, "faults", faults), patch("builtins.print"):
                self.assertEqual(check_fast.ending(None, 200, 1), wrong)


if __name__ == "__main__":
    unittest.main()
