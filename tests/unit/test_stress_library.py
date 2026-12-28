"""Tests of the checker in tests/random/stress_library.py: it knows the spec's rules and rejects small errors.

It needs no library: the trajectories below were recorded from one, and the samples of `Recorded` are computed here."""
import ctypes
import math
import queue
import random
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / folder) for folder in ("checks", "random")]
import stress_library as model
from common import down, up
from stress_library import INF, MARK, NAN, Q, motion

P, V = "position", "velocity"
INVALID, LATE, RECOVERED = "ErrorInvalidInput", "ErrorTrajectoryDuration", "recovered"

# One answered case or more for each row: (case, row, flip, words).
RECORDED = [
    ((V, .5, 1., 0., 0., -2., 0., 1., 3., INF), 0, 0,
     (0x3fe0000000000000, 0x3ff0000000000000, 0, 0, 0xc000000000000000, 0, 0x3ff0000000000000, 0,
      0xc008000000000000, 0x3ff0000000000000, 0, 0, 0)),
    ((V, .5, 1., 0., 0., -2., 0., 1., 3., 7.), 6, 0,
     (0x3fe0000000000000, 0x3ff0000000000000, 0, 0, 0xc000000000000000, 0, 0x401c000000000000, 0,
      0x3fdb6db6db6db6db, 0x3ff6db6db6db6db7, 0xc01c000000000000, 0, 0)),
    ((V, .5, 1., .3, 0., -2., .7, 1., 3., 7.), 1, 1,
     (0x3fe0000000000000, 0x3ff0000000000000, 0x3fd3333333333333, 0, 0xc000000000000000, 0x3fe6666666666666,
      0x401c000000000000, 0, 0x3fde2be2be2be2be, 0x3fe2ba453ded7871, 0x3fe0ea0ea0ea0ea0, 0, 0)),
    ((P, .5, 0., 0., -3., 0., 0., 1., 3., INF), 5, 1,
     (0x3fe0000000000000, 0, 0, 0xc008000000000000, 0, 0, 0x3ff0000000000000, 0,
      0x3fd5555555555555, 0x400eaaaaaaaaaaab, 0x4008000000000000, 0, 0)),
    ((P, .5, .3, 0., -3., .1, 0., 1., 3., INF), 2, 1,
     (0x3fe0000000000000, 0x3fd3333333333333, 0, 0xc008000000000000, 0x3fb999999999999a, 0, 0x3ff0000000000000,
      0x4008000000000000, 0x3fdbbbbbbbbbbbbb, 0x4009777777777777, 0x3fd7777777777777, 0, 0)),
    ((P, .5, 0., 0., -3., 0., 0., 1., 3., 7.), 4, 1,
     (0x3fe0000000000000, 0, 0, 0xc008000000000000, 0, 0, 0x401c000000000000, 0,
      0x3fd83091e6a7f7e6, 0, 0x4005f3db86560206, 0x3fd83091e6a7f7e6, 0)),
    ((P, .5, .3, 0., -3., .1, 0., 1., 3., 7.), 3, 1,
     (0x3fe0000000000000, 0x3fd3333333333333, 0, 0xc008000000000000, 0x3fb999999999999a, 0, 0x401c000000000000, 0,
      0x4008000000000000, 0x400632f82848c788, 0x3fa111111111110d, 0, 0x4033e4144bae6cf7)),
    ((P, .5, .3, .4, -3., .1, .2, 1., 3., 7.), 3, 1,
     (0x3fe0000000000000, 0x3fd3333333333333, 0x3fd999999999999a, 0xc008000000000000, 0x3fb999999999999a,
      0x3fc999999999999a, 0x401c000000000000, 0, 0x4008000000000000, 0x40063a5855b9eafa, 0x3faeb851eb851eb5, 0,
      0x4034060a3f4694e7)),
    ((P, .1, 0., 0., 3., 0., 0., 1., 3., 7.), 3, 0,
     (0x3fb999999999999a, 0, 0, 0x4008000000000000, 0, 0, 0x401c000000000000, 0,
      0x40052a7fa9d2f8e9, 0x40052a7fa9d2f8e9, 0, 0, 0x402e0459c4b01d27)),
]

B = 2.0**-20
# The spec, rule by rule: (case, what `plan` returns, the row that answers).
RULES = [
    # Which solver answers.
    ((V, 0., 1., 9., 5., 2., 0., 1., 1., INF), "ok", "velocity"),
    ((V, 0., 1., 0., 5., 2., -0., 1., 1., 1.), "ok", "scurve"),
    ((V, 0., 1., .5, 5., 2., 0., 1., 1., 1.), "ok", "velocity_state"),
    ((V, 0., 1., 0., 5., 2., .5, 1., 1., 1.), "ok", "velocity_state"),
    ((P, 0., -0., .5, 1., 0., -0., 1., 1., INF), "ok", "position"),
    ((P, .1, 0., 0., 3., 0., 0., 1., 1., INF), "ok", "position_state"),
    ((P, 0., .5, 0., 1., 0., 0., 1., 1., INF), "ok", "position_state"),
    ((P, 0., 0., 0., 1., 0., 0., 1., 1., 1.), "ok", "position_jerk"),
    ((P, 0., .5, 0., 1., 0., 0., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, 0., 0., 0., 1., .5, -0., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, .1, 0., 0., 3., 0., 0., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, 0., 0., .5, 1., 0., 0., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, 0., 0., 0., 1., 0., .5, 1., 1., 1.), "ok", "position_jerk_general"),
    # Ignored fields are not looked at.
    ((V, 0., 1., NAN, NAN, 2., 0., NAN, 1., INF), "ok", "velocity"),
    ((V, 0., 1., 0., INF, 2., 0., -1., 1., 1.), "ok", "scurve"),
    ((P, 0., 0., NAN, 1., 0., 0., 1., 1., INF), "ok", "position"),
    ((P, 0., .5, INF, 1., 0., 0., 1., 1., INF), "ok", "position_state"),
    # Values that are not finite, and limits outside [1e-6, 1e9).
    ((V, NAN, 1., 0., 0., 2., 0., 1., 1., 1.), INVALID, None),
    ((V, 0., 1., NAN, 0., 2., 0., 1., 1., 1.), INVALID, None),
    ((P, 0., 0., 0., INF, 0., 0., 1., 1., 1.), INVALID, None),
    ((P, 0., 0., 0., 1., 0., 0., 1., 1., -INF), INVALID, None),
    ((P, 0., 0., 0., 1., 0., 0., 1., 1., NAN), INVALID, None),
    ((P, 0., 0., 0., 1., 0., 0., 1e-6, 1e-6, 1e-6), LATE, "position_jerk"),
    ((P, 0., 0., 0., 0., 0., 0., 1e-6, 1e-6, 1e-6), "ok", "position_jerk"),
    ((P, 0., 0., 0., 0., 0., 0., down(1e-6), 1., 1.), INVALID, None),
    ((P, 0., 0., 0., 0., 0., 0., 1., down(1e-6), INF), INVALID, None),
    ((P, 0., 0., 0., 1., 0., 0., 1., 1., 1e9), INVALID, None),
    ((P, 0., 0., 0., 1., 0., 0., down(1e9), down(1e9), down(1e9)), "ok", "position_jerk"),
    # The target gets no tolerance. Without a jerk limit its acceleration is 0.
    ((P, 0., 0., 0., 9., up(1.), 0., 1., 1., 1.), INVALID, None),
    ((V, 0., 0., 0., 0., 9., up(1.), 1., 1., 1.), INVALID, None),
    ((V, 0., 0., 0., 0., 9., 5e-324, 1., 1., INF), INVALID, None),
    ((P, 0., 0., 0., 9., .5, -1., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, 0., 0., 0., 9., up(.5), -1., 1., 1., 1.), INVALID, None),
    # The state may be past a limit by 1e-12 of it, that amount included, and raises the limit. Past that it recovers first.
    ((P, 0., (10**12 + 1)*B, 0., 2e6, 0., 0., 10**12*B, 1e6, INF), "ok", "position_state"),
    ((P, 0., up((10**12 + 1)*B), 0., 2e6, 0., 0., 10**12*B, 1e6, INF), RECOVERED, None),
    ((V, 0., 0., -(10**12 + 1)*B, 0., 9., 0., 1., 10**12*B, 1e6), "ok", "velocity_state"),
    ((V, 0., 0., down(-(10**12 + 1)*B), 0., 9., 0., 1., 10**12*B, 1e6), RECOVERED, None),
    ((P, 0., .5 + 2.0**-40, 1., 9., 0., 0., 1., 2., 1.), "ok", "position_jerk_general"),
    ((P, 0., .5 + 2.0**-39, 1., 9., 0., 0., 1., 2., 1.), RECOVERED, None),
    ((P, 0., 1 + 2.0**-40, 0., 9., .5 + 2.0**-41, -1., 1., 1., 1.), "ok", "position_jerk_general"),
    # A raised limit has to stay below 1e9, or the state recovers first.
    ((P, 0., 1000000000.0005, 0., 9e9, 0., 0., down(1e9), 1e8, 1e8), RECOVERED, None),
    ((V, 0., 0., 1e9, 0., 9., 0., 1., down(1e9), 1e8), RECOVERED, None),
    # 7000 s, that time included.
    ((V, 0., 0., 0., 0., 7000., 0., 1., 1., INF), "ok", "velocity"),
    ((V, 0., 0., 0., 0., up(7000.), 0., 1., 1., INF), LATE, "velocity"),
    ((V, 0., 0., 0., 0., 6999., 0., 1., 1., 1.), "ok", "scurve"),
    ((V, 0., 0., 0., 0., up(6999.), 0., 1., 1., 1.), LATE, "scurve"),
    ((P, 0., 0., 0., -6999., 0., 0., 1., 1., INF), "ok", "position"),
    ((P, 0., 0., 0., down(-6999.), 0., 0., 1., 1., INF), LATE, "position"),
    ((P, 0., 0., 0., 6998., 0., 0., 1., 1., 1.), "ok", "position_jerk"),
    ((P, 0., 0., 0., up(6998.), 0., 0., 1., 1., 1.), LATE, "position_jerk"),
    ((P, 0., 1., 0., 7000., 1., 0., 1., 1., 1.), "ok", "position_jerk_general"),
    ((P, 0., 0., .5, 1e5, 0., 0., 1., 1., 1.), LATE, "position_jerk_general"),
]


class Recorded:
    """A library that gives a recorded answer, and samples it exactly unless it is told to err."""

    def __init__(self, case, row, flip, words, code=0):
        self.case, self.code, self.off = case, code, (0, 0, 0, 0)
        self.raw = motion._Trajectory(row, flip, (ctypes.c_uint64 * 13)(*words))
        if code == 0:
            self.row = model.problem(case)[1]
            self.plan_ = model.phases(case, self.raw, self.row)

    def plan(self, case):
        return self.code, motion._Trajectory.from_buffer_copy(self.raw), 0.0

    def duration(self, raw):
        return 0, self.move(model.toward_zero(sum(t for t, _, _ in self.plan_)), self.off[3])

    def sample(self, raw, t):
        state = map(model.toward_zero, model.exact_state(self.case, self.plan_, self.row, Q(t)))
        return 0, tuple(map(self.move, state, self.off)), 0.0

    @staticmethod
    def move(x, steps):
        return up(x) if steps > 0 else down(x) if steps < 0 else x


class StressLibrary(unittest.TestCase):
    def check(self, library, times=10):
        return model.check_case(library, library.case, random.Random(1), times)

    def rejects(self, library, message=""):
        with self.assertRaisesRegex(ValueError, message):
            self.check(library)

    def test_accepts_what_was_recorded(self):
        for record in RECORDED:
            with self.subTest(record[0]):
                library = Recorded(*record)
                self.assertEqual(self.check(library)[:2], ("ok", library.row))
                _, _, plan, T = model.verdict(library.case, 0, library.raw)
                model.check_grid(library, library.case, plan, library.row, library.raw, T, 100)

    def test_wrong_answers_of_the_second_review(self):
        """Between two ends far from 0 or next to rest: the wrong way, twice as far and not at all, by each solver for moving
        states. tests/attacks/motion proves that the contract of `plan` refuses them."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        tiny, least, big, slope, step = 1e-100, 5e-324, 9.99e8, 1e-6, 2.0**-23
        there = (2.0**31, down(2.0**31)), (2.0**30, up(2.0**30)), (2.0**-995, down(2.0**-995))
        turn, bend = math.sqrt(step/slope), (step*2.0**18)**(1/3)
        two = ((there[0], tiny, tiny, (turn, 0., turn)), (there[1], 1e-6, tiny, (0., 0., 1.)), (there[2], least, least, (0.,)*3))
        wrong = []
        for (p, q), b, c, words in two:
            wrong += [(V, 0., p, b, 0., q, c, 1., big, slope), 1, (0., p, b, 0., q, c, slope, 0., *words)],
            wrong += [(P, p, b, 0., q, c, 0., big, slope, INF), 2, (p, b, 0., q, c, 0., 1., slope, *words)],
        for (p, q), b, v, j, words in ((there[0], tiny, 2.0**29, 2.0**-19, (bend*2.0**-19,)*2), (there[2], least, big, slope, ())):
            wrong += [(P, p, b, 0., q, b, 0., v, 1., j), 3, (p, b, 0., q, b, 0., j, 0., *words)],
        rise = (2.0**-22*2.0**-38)**(1/3)
        for p, b, v, j, words in ((2.0**35, tiny, 2.0**29, 2.0**-19, (rise, rise)), (2.0**-965, 2.0**-1022, big, slope, ())):
            raw = motion._Trajectory(3, 0, (ctypes.c_uint64 * 13)(*map(bits, (p, b, 0., down(p), b, 0., j, 0., *words))))
            case = (P, p, b, 0., down(p), b, 0., v, 1., j)
            with self.subTest(case), self.assertRaisesRegex(ValueError, "than a rounding error"):
                model.check_duration("position_jerk_general", case, 2*Q(rise)/Q(j) if words else Q(0), Q(v), Q(1), raw, None, None,
                                     None)
        self.assertEqual(len(wrong), 8)
        for case, row, words in wrong:
            with self.subTest(case):
                self.rejects(Recorded(case, row, 0, [*map(bits, words), *[0]*(13 - len(words))]), "than a rounding error")

    def test_a_raise_of_an_s_curve_is_read_up_to_1024_numbers(self):
        """None of them saves 0.1 % of 7000 s."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        change = up(6999.)  # a hair over 7000 s under the limits as given
        case = (V, 0., 1., 0., 0., 1. + change, 0., 1., 1., 1.)
        for k in (1, 2, 100, 1000, 1024, 1025):
            j = 1 + k*2.0**-52
            words = [*map(bits, (0., 1., 0., 0., case[5], 0., j, 0., 1., float((Q(case[5]) - 1)/Q(j) + 1), j)), 0, 0]
            raw = Recorded(case, 6, 0, words).raw
            with self.subTest(k=k):
                self.assertEqual(model.raise_of(case, raw), k)
                with self.assertRaisesRegex(ValueError, "limits raised without need" if k <= 1024 else "limits raised past the cap"):
                    model.verdict(case, 0, raw)

    def test_a_raise_that_makes_a_change_fit_7000_s_is_found_past_the_largest_jerk(self):
        """The jerk limit is the largest after one step, so the words do not show the raise. Below 100 the change takes too long."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        case = (V, 0., 1., 0., 0., 7000.999999999155, 0., 1., 1., 999999999.9999998)
        a, j = 1 + 100*2.0**-52, model.TOP
        r = a/j
        words = [*map(bits, (0., 1., 0., 0., case[5], 0., j, 0., r, min(float((Q(case[5]) - 1)/Q(a) + Q(r)), 7000.), j)), 0, 0]
        raw = Recorded(case, 6, 0, words).raw
        self.assertEqual(model.raise_of(case, raw), 100)
        with self.assertRaisesRegex(ValueError, "limits raised without need"):
            model.verdict(case, 0, raw)

    def test_a_raise_that_ends_barely_before_7000_s_saves_too_little(self):
        """The change takes longer than that under the limits as given, but the raise doesn't save 0.1 %."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        for change in (7000*(1 + 100*2.0**-52), 6990.):
            case, a = (V, 0., 1., 0., 0., 1. + change, 0., 1., 1., INF), 1 + 1024*2.0**-52
            words = [*map(bits, (0., 1., 0., 0., case[5], 0., 1., 0., a, float((Q(case[5]) - 1)/Q(a)))), 0, 0, 0]
            raw = Recorded(model.raised(case, 1024), 0, 0, words).raw
            with self.subTest(change), self.assertRaisesRegex(ValueError, "limits raised without need"):
                model.verdict(case, 0, raw)

    def test_the_tally_counts_each_nearby_answer_once(self):
        cases = [RECORDED[0][0]]*150

        def check(*_):
            model.SEEN.update(("nearby", "detour"))
            return "ok", 0, Q(1), 0., 0.
        results, clock = queue.Queue(), iter([0]*2 + [2]*100)
        with mock.patch.multiple(model, Library=mock.Mock(), draw=lambda *_: list(cases), check_case=check, replanned=lambda *_: None), \
                mock.patch.object(model.time, "time", lambda: next(clock)):
            model.Library.return_value.plan.return_value = (0, None, 0.)
            model.work("", None, 1, 1, bytearray(512), results)
        tally = results.get()[0]
        self.assertEqual((tally["cases"], tally["nearby answers"], tally["detours that a raise would save"]), (300, 300, 300))

    def test_a_raise_that_the_largest_acceleration_limit_does_not_show(self):
        """Up to 643 numbers further every motion takes more than 7000 s."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        case = (P, 0., 1., 0., 7000.000000001, 1., 0., 1., model.TOP, INF)
        for k in (644, 1000):
            v = 1 + k*2.0**-52
            r = (v - 1)/model.TOP
            words = [*map(bits, (0., 1., 0., case[4], 1., 0., 1., model.TOP, r, float(Q(case[4])/Q(v)), r)), 0, 0]
            raw = Recorded(model.raised(case, k), 2, 0, words).raw
            with self.subTest(k=k):
                if k == 644:
                    self.assertEqual(model.raise_of(case, raw), 644)
                    with self.assertRaisesRegex(ValueError, "limits raised without need"):
                        model.verdict(case, 0, raw)
                else:
                    with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
                        model.verdict(case, 0, raw)

    def test_the_short_motion_next_to_a_jump_also_without_a_speed_limit(self):
        """Braking from 3 to 2 ends less than one rounding step past the target. On it only a detour of more than 7000 s is possible. With a speed
        limit it may also end that far before the target, as the shortest motion of all."""
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        for pf, message in ((2499.9999999999995, None), (2499.99999, "than a rounding error|ends off the target"), (up(2500.), "optimality bound")):
            words = [*map(bits, (0., 3., 0., pf, 2., 0., 1., .001, 999.9999999999999)), 0, 0, 0, 0]
            raw = motion._Trajectory(2, 1, (ctypes.c_uint64 * 13)(*words))
            for v in (INF, 1e6):
                case = (P, 0., 3., 0., pf, 2., 0., v, .001, INF)
                with self.subTest(pf=pf, v=v):
                    if message is None or v == 1e6 and pf == up(2500.):
                        self.assertEqual(model.verdict(case, 0, raw)[0], "ok")
                    else:
                        with self.assertRaisesRegex(ValueError, message):
                            model.verdict(case, 0, raw)

    def test_the_speed_may_jump_after_a_way_back_only_without_acceleration_and_jerk_limits(self):
        """From 1.000000000001 under v_max = 1 to a target behind: the way back ends near 1 and the move goes at -1."""
        case = (P, 1., 1.000000000001, 0., 0., 0., 0., 1., INF, INF)
        end = Q(1)
        self.assertTrue(model.speeds_meet(case, -1.0, end, Q(0)))
        for a, j in ((1., INF), (INF, 7.), (1., 7.)):
            with self.subTest(a=a, j=j):
                held = (*case[:8], a, j)
                self.assertTrue(model.speeds_meet(held, 1.0, end, Q(0)))
                self.assertFalse(model.speeds_meet(held, -1.0, end, Q(0)))
                self.assertFalse(model.speeds_meet(held, up(1.0 + 2.0**-52), end, Q(0)))

    def test_without_a_jerk_limit_the_start_acceleration_may_be_anything(self):
        """It is not read. With no speed limit either, the checker raised the acceleration limit to an infinite a0 and ended with an error."""
        for a0 in (-INF, INF, NAN, -2.0):
            case = (P, 0., 0., a0, 1., .5, 0., INF, 1., INF)
            with self.subTest(a0=a0):
                self.assertFalse(model.refused(case))
                self.assertFalse(model.starts_outside(case))
                self.assertEqual(model.open_problem(case)[1][-2], 1.)

    def test_a_move_from_rest_keeps_the_bounds_of_position(self):
        bits = lambda x: ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x)).value
        far, small = 3 + 2.0**-50 + 2.0**-51, 2.0**-65
        still = 2*math.sqrt(small)
        for d, r, t, k, message in ((far, 1 + 8*2.0**-53, 4., 1., None), (far, 1 + 10*2.0**-53, 4., 1., "speed over limit"),
                                    (small, still/2, still, 1., None), (small, 0., still, 0., "the word w2"),
                                    (small, 0., still, 1., "ends off the target p")):
            case = (P, 0., 0., 0., d, 0., 0., 1., 1., INF)
            raw = Recorded(case, 5, 0, [*map(bits, (0., 0., 0., d, 0., 0., 1., 0., r, t, k)), 0, 0]).raw
            with self.subTest(d=d, r=r, k=k):
                if message is None:
                    self.assertEqual(model.verdict(case, 0, raw)[0], "ok")
                else:
                    with self.assertRaisesRegex(ValueError, message):
                        model.verdict(case, 0, raw)

    def test_rejects_an_output_that_is_one_unit_off(self):
        for record in RECORDED:
            for i in range(4):
                for step in (-1, 1):
                    with self.subTest(record[0], output="p v a duration".split()[i], step=step):
                        library = Recorded(*record)
                        library.off = tuple(step*(k == i) for k in range(4))
                        self.rejects(library, "sample" if i < 3 else "duration")

    def test_rejects_every_changed_word_that_repeats_the_input(self):
        for case, row, flip, words in RECORDED:
            chosen = row == 4  # it may hold a jerk below the limit
            unused = {0: 2, 1: 3, 2: 3, 5: 3, 6: 3}.get(row, 5)
            for i in [*range(8), *range(8 + unused, 13)]:
                if i == 6 and chosen and model.problem(case)[1] == "position_jerk":
                    continue
                for bit in (0, 63):
                    with self.subTest(case, word=i, bit=bit):
                        library = Recorded(case, row, flip, words)
                        library.raw.words[i] ^= 1 << bit
                        self.rejects(library)

    def test_rejects_other_phases(self):
        """The samples follow the changed words here, so only the bounds of the spec can tell. They allow a rest to
        rest without a jerk limit to miss by 1e-8."""
        for case, row, flip, words in RECORDED:
            for i in range(8, 13):
                x = ctypes.c_double.from_buffer_copy(ctypes.c_uint64(words[i])).value
                if x == 0:
                    continue
                for factor in (1 - 2.0**-20, 1 + 2.0**-20, -1):
                    with self.subTest(case, word=i, factor=factor):
                        changed = list(words)
                        changed[i] = ctypes.c_uint64.from_buffer_copy(ctypes.c_double(x*factor)).value
                        self.rejects(Recorded(case, row, flip, changed))

    def test_sees_one_unit_in_a_phase_word(self):
        """The word is changed and the samples are not: rejected, unless the change is too small to show."""
        seen = hidden = 0
        for case, row, flip, words in RECORDED:
            for i in range(8, 13):
                for step in (-1, 1) if words[i] else ():
                    library = Recorded(case, row, flip, words)
                    library.raw.words[i] += step
                    with self.subTest(case, word=i, step=step):
                        try:
                            _, name, plan, T = model.verdict(case, 0, library.raw)
                        except ValueError:
                            seen += 1
                            continue
                        same = library.duration(library.raw)[1] == model.toward_zero(T) and all(
                            library.sample(None, float(T*k/200))[1] == tuple(map(
                                model.toward_zero, model.exact_state(case, plan, name, Q(float(T*k/200)))))
                            for k in range(200))
                        if same:
                            hidden += 1
                            continue
                        seen += 1
                        with self.assertRaises(ValueError):
                            self.check(library)
                            model.check_grid(library, case, plan, name, library.raw, T, 200)
        self.assertGreater(seen, 3*hidden)

    def test_rejects_another_row_flip_or_status(self):
        for case, row, flip, words in RECORDED:
            with self.subTest(case):
                for other in {*range(8), MARK} - {row}:
                    library = Recorded(case, row, flip, words)
                    library.raw.row = other
                    self.rejects(library, "row")
                for other in (1 - flip, 2) if row not in (0, 6) else (2,):
                    library = Recorded(case, row, flip, words)
                    library.raw.flip = other
                    self.rejects(library)
                for code in (1, 2, 3, -1):
                    self.rejects(Recorded(case, MARK, MARK, [MARK]*13, code), "expected ok|wrongly refused")
                    self.rejects(Recorded(case, row, flip, words, code), "wrote to the output")

    def test_rejects_an_answer_where_an_error_is_due(self):
        answer = RECORDED[0][1:]
        for case, status, _ in RULES:
            if status == "ok":
                continue
            with self.subTest(case):
                blank = MARK, MARK, [MARK]*13
                if status == RECOVERED:
                    self.rejects(Recorded(case, *blank, 1), "refused as invalid")
                    self.rejects(Recorded(case, *blank, 2), "refused for its duration")
                    library = Recorded(RECORDED[0][0], *answer)
                    library.case = case
                    self.rejects(library, "no way back")
                    continue
                right = {INVALID: 1, LATE: 2}[status]
                self.assertEqual(self.check(Recorded(case, *blank, right))[0], status)
                self.rejects(Recorded(case, *blank, 3 - right), "expected")
                library = Recorded(RECORDED[0][0], *answer)
                library.case = case
                # An answer is due past 7000 s next to a jump, so there the row or the time is what is wrong.
                self.rejects(library, "expected" if right == 1 else "expected|row 0 answered")

    def test_the_general_row_has_no_exact_answer_past_the_longest_duration(self):
        # At the speed limit all the way: the least time is 7000 s and 1e-20 s more, or 1e-20 s less.
        for p0 in (-1e-20, 1e-20):
            case = P, p0, 1., 0., 7000., 1., 0., 1., 1., 1.
            words = p0, 1., 0., 7000., 1., 0., 1., 0., 0., 0., 0., 0., 7000.
            library = Recorded(case, 3, 0, struct.unpack("13Q", struct.pack("13d", *words)))
            if p0 < 0:
                self.rejects(library, "optimality")
            else:
                self.assertEqual(model.verdict(case, 0, library.raw)[:2], ("ok", "position_jerk_general"))

    def test_a_least_time_that_a_denormal_moves_off_7000_seconds(self):
        case = P, -6998., 1., -5e-324, 1., 0., 0., 1., 1., 1.
        self.assertEqual(self.check(Recorded(case, MARK, MARK, [MARK]*13, 2))[0], LATE)
        lo, _ = model.pjgeneral_bounds((Q(6999), *map(Q, (1, -5e-324, 0, 0, 1, 1, 1))), 4000)
        self.assertGreater(lo, 7000)
        self.assertLess(lo, 7000 + Q(1, 2**2000))

    def test_rules_of_the_spec(self):
        for case, status, row in RULES:
            with self.subTest(case):
                error, found, cap, top = model.problem(case)
                if error == "ask":
                    states = map(Q, (*case[2:4], *case[5:7]))
                    lo, _ = model.pjgeneral_bounds((Q(case[4]) - Q(case[1]), *states, cap, top, Q(case[9])))
                    error = LATE if lo > 7000 else None
                self.assertEqual((error or "ok", found), (INVALID if status == RECOVERED else status, row))
                self.assertEqual(model.starts_outside(case), status == RECOVERED)

    def test_a_start_too_far_outside(self):
        """The share of what the spec allows, on both sides of 1: about 2^32 for the hold alone, and half of that with the ramp's rounding."""
        for case, far in (((V, 0., 0., 2.**31, 0., 0., 0., 1., 1., 1e6), False), ((V, 0., 0., 2.**33, 0., 0., 0., 1., 1., 1e7), True),
                          ((P, 0., 2.**31, 0., 0., 0., 0., 1., 1e8, INF), False), ((P, 0., 2.**33, 0., 0., 0., 0., 1., 1e8, INF), True),
                          ((P, 0., 2.**30, 0., 0., 0., 0., 1., 1e8, 1e9), False), ((P, 0., 2.**32, 0., 0., 0., 0., 1., 1e8, 1e9), True)):
            with self.subTest(case):
                self.assertEqual(model.left_over(case) > 1, far)

    def test_causes_of_a_refusal(self):
        for case, why in (
                ((P, NAN, 0., 0., 1., 0., 0., 1., 1., 1.), "not finite"),
                ((P, 0., 0., 0., 1., 0., 0., 1., 1., 1e9), "a limit outside"),
                ((V, 0., 0., 0., 0., 1., 1., 1., 1., INF), "af without"),
                ((P, 0., 0., 0., 1., 2., 0., 1., 1., 1.), "target past"),
                ((P, 0., 2., 0., 1., 0., 0., 1., 1., 1.), "state past"),
                ((P, 0., 1e9, 0., 9e9, 0., 0., down(1e9), 1e8, 1e8), "raised limit"),
                ((P, 0., .6, 1., 1., 0., 0., 1., 1., 1.), "settled speed of the state"),
                ((P, 0., 0., 0., 1., .6, -1., 1., 1., 1.), "settled speed of the target")):
            with self.subTest(case):
                self.assertEqual(model.problem(case)[0], INVALID)
                self.assertRegex(model.cause(case), why)

    def test_the_grid_sees_a_jump_and_a_way_back(self):
        """Samples that agree with the model of the phases, where the phases break the rules."""
        case, row, flip, words = RECORDED[5]
        for plan, message in (([(Q(1), Q(-1), Q(0)), (Q(1), Q(1), Q(0))], "acceleration jumps"),
                              ([(Q(1), None, Q(1)), (Q(1), None, Q(-1))], "goes back")):
            library = Recorded(case, row, flip, words)
            library.plan_ = plan
            with self.assertRaisesRegex(ValueError, message):
                model.check_grid(library, case, plan, library.row, library.raw, Q(2))

    def test_shortest(self):
        case = (P, .1234567, 0., 0., 7.654321, 0., 0., 1.5, 2.25, 3.125)
        short = model.shortest(case, lambda x: x[4] - x[1] > 7)
        self.assertEqual(short, (P, 0., 0., 0., 8., 0., 0., 0., 0., 0.))


if __name__ == "__main__":
    unittest.main()
