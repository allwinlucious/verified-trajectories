"""tests/checks/check_queries.py accepts right answers to questions about a motion and refuses wrong ones."""
import math
import random
import sys
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_queries import (INF, JUMPS, LONG, NAMES, TURNS, arrived, at, beside_jump, candidates, check_planned, check_time, compare,
                           direct_end, down, exact, extremes, forged_cases, legs, moment, near, number, planned_cases, sign_of, solver, strays,
                           touches, up, word)
from common import TOO_LONG


def trajectory(row=0, flip=0, **values):
    return {**dict.fromkeys(NAMES, 0), "row": row, "flip": flip, **{name: word(x) for name, x in values.items()}}


# Up to 1/2 at 1 and back to 0 at 2.
HUMP = trajectory(v0=1.0, j=1.0, w0=-1.0, w1=2.0)
# Position t³/3 - t on [0, 3]: least at 1 with -2/3, zero again at √3, greatest at 3 with 6.
CUBIC = trajectory(row=1, v0=-1.0, j=2.0, w0=3.0)
# Rest to rest over 2 in 4 seconds, and the same phases with a target just past their end.
REST = trajectory(row=4, j=1.0, pf=2.0, w0=1.0, w3=1.0)
SHORT = trajectory(row=4, j=1.0, pf=2.0 + 2**-50, w0=1.0, w3=1.0)


def run(tr, x, after, extrema, first):
    """The checker's verdict of a first time, for a motion with these extrema."""
    motion = legs(tr)
    assert tuple(None if w is None else number(w) for w in extremes(motion)) == extrema
    answer = (first,) if isinstance(first, str) else ("at", word(first))
    return check_time(motion, Q(x), Q(after), answer, lambda: x == number(tr["pf"]) and near(tr, motion))


class Checker(unittest.TestCase):
    hump = (0.0, 0.0, 0.5, 1.0)
    cubic = (math.nextafter(-2 / 3, -math.inf) if Q(-2 / 3) > Q(-2, 3) else -2 / 3, 1.0, 6.0, 3.0)
    rest = (0.0, 0.0, 2.0, 4.0)

    def test_accepts(self):
        after_one = math.nextafter(1.0, 2.0)
        for tr, x, after, extrema, first, kind in (
            (HUMP, 0.5, 0.0, self.hump, 1.0, "at"), (HUMP, 0.5, 1.0, self.hump, 1.0, "at"),
            (HUMP, 0.5, after_one, self.hump, "never", "never"), (HUMP, 0.0, 0.0, self.hump, 0.0, "at"),
            (HUMP, 0.0, 5e-324, self.hump, 2.0, "at"), (HUMP, 0.375, 1.0, self.hump, 1.5, "at"),
            (HUMP, math.nextafter(0.5, 1.0), 0.0, self.hump, "never", "never"),
            (CUBIC, 0.0, 0.0, self.cubic, 0.0, "at"), (CUBIC, 0.0, 0.5, self.cubic, math.sqrt(3), "at"),
            (REST, 2.0, 0.0, self.rest, 4.0, "at"), (SHORT, 2.0 + 2**-50, 0.0, self.rest, 4.0, "the end"),
            (SHORT, 2.0 + 2**-50, 4.5, self.rest, "never", "never"),
        ):
            with self.subTest(x=x, after=after):
                if first == math.sqrt(3):
                    first = first if Q(first) ** 2 <= 3 else math.nextafter(first, 0.0)
                self.assertEqual(run(tr, x, after, extrema, first), kind)

    def test_an_extremum_that_stays_for_too_long_is_not_refused(self):
        # At rest at 3 for longer than the largest time: the first time is 0.
        lasts = trajectory(p0=3.0, j=1e-300, w1=1e300)
        self.assertEqual(run(lasts, 2.0, 0.0, (3.0, 0.0, 3.0, 0.0), "never"), "never")
        # Here the greatest position is reached only after the largest time.
        ages = trajectory(v0=1e-300, j=1e-300, w1=1e300)
        self.assertIn(None, extremes(legs(ages)))

    def test_turns_of_very_different_sizes(self):
        # Position -t + 2^599 t² + t³/6: down to about -2^-601 at about 2^-600, exactly rounded.
        for length in (1.0, 2.0**-601):
            tr = trajectory(row=1, a0=2.0**600, v0=-1.0, j=1.0, w0=length)
            (start, end, c), *_ = legs(tr)
            turn = [t for h, t in candidates([(start, end, c)]) if t[1]]
            found = extremes(legs(tr))
            if length == 1.0:
                self.assertEqual(len(turn), 1)
                self.assertEqual(found[1], moment(turn[0]))
                self.assertLessEqual(abs(Q(number(found[1])) * 2**600 - 1), Q(1, 2**50))
                self.assertLessEqual(abs(Q(number(found[0])) * 2**601 + 1), Q(1, 2**50))
            else:  # it ends before it turns
                self.assertEqual(turn, [])
                self.assertEqual(found[1], word(length))
                self.assertEqual(found[0], down(exact(at(c, end))))
            right = tuple(map(number, found))
            self.assertEqual(run(tr, 0.0, 0.0, right, 0.0), "at")

    def test_extremes_agree_with_samples(self):
        for tr, _, _ in list(forged_cases(random.Random(1), 80))[-80:]:
            motion = legs(tr)
            if motion is None:
                continue
            least, _, greatest, _ = extremes(motion)
            low, high = (-math.inf if w == word(-math.inf) else math.inf if w == INF else Q(number(w)) for w in (least, greatest))
            for start, end, c in motion:
                for i in range(9):
                    self.assertTrue(low <= at(c, (end - start) * i / 8) <= high)

    def test_the_target_counts_only_near_the_end(self):
        # Takes no time, or a small move under a large limit: the target is elsewhere.
        away = trajectory(row=2, j=1.0, p0=1.0, pf=2.0, lim=1e9)
        creeps = trajectory(row=2, j=1.0, pf=1.0, lim=1e9, w0=1e-9, w2=1e-9)
        far = trajectory(row=4, j=1.0, pf=2.0 + 2**-40, w0=1.0, w3=1.0)
        for tr in (away, creeps, far):
            extrema, end = tuple(map(number, extremes(legs(tr)))), number(moment(exact(legs(tr)[-1][1])))
            self.assertFalse(near(tr, legs(tr)))
            self.assertEqual(run(tr, number(tr["pf"]), 0.0, extrema, "never"), "never")
            with self.assertRaisesRegex(ValueError, "first time"):
                run(tr, number(tr["pf"]), 0.0, extrema, end)

    def test_refuses_wrong_times(self):
        for tr, extrema, x, after, first, reason in (
            (HUMP, self.hump, 0.375, 0.0, 1.5, "not the first time"),
            (HUMP, self.hump, 0.375, 0.0, math.nextafter(0.5, 0.0), "not the first time"),
            (HUMP, self.hump, 0.375, 0.0, math.nextafter(0.5, 1.0), "not the first time"),
            (HUMP, self.hump, 0.375, 1.0, 0.5, "before"),
            (HUMP, self.hump, 0.5, 0.0, "never", "missed a time"), (HUMP, self.hump, 0.5, 0.0, "error", "refused a time"),
            (HUMP, self.hump, 0.6, 0.0, 1.0, "first time"), (HUMP, self.hump, 0.6, 0.0, "error", "first time"),
            (SHORT, self.rest, 2.0 + 2**-50, 0.0, "never", "first time"),
            (SHORT, self.rest, math.nextafter(2.0, 1.0), 0.0, 5.0, "not the first time"), (SHORT, self.rest, 2.5, 0.0, 4.0, "first time"),
        ):
            with self.subTest(x=x, first=first), self.assertRaisesRegex(ValueError, reason):
                run(tr, x, after, extrema, first)

    def test_words_that_are_not_a_motion(self):
        for change in ({"row": 7}, {"row": -1}, {"flip": 2}, {"flip": -1}, {"j": word(0.0)}, {"w3": INF}, {"w0": word(-1.0)}):
            self.assertIsNone(legs({**REST, **change}))

    def test_rounding(self):
        largest, tiny = Q(sys.float_info.max), Q(1, 2**1080)
        for x, below, above in (
            (Q(0), 0.0, 0.0), (Q(1), 1.0, 1.0), (Q(-1), -1.0, -1.0), (tiny, 0.0, 5e-324), (-tiny, -5e-324, 0.0),
            (largest, sys.float_info.max, sys.float_info.max), (largest + 1, sys.float_info.max, math.inf),
            (-largest - 1, -math.inf, -sys.float_info.max), (2**1030 * Q(1), sys.float_info.max, math.inf),
        ):
            self.assertEqual((down(exact(x)), up(exact(x))), (word(below), word(above)), x)
        for x in (Q(1, 3), Q(-1, 3), Q(1, 10), Q(7, 3) * 2**900, Q(-7, 3) / 2**1060):
            low, high = number(down(exact(x))), number(up(exact(x)))
            self.assertLess(Q(low), x)
            self.assertLess(x, Q(high))
            self.assertEqual(math.nextafter(low, math.inf), high)
        self.assertEqual(moment(exact(largest + Q(2) ** 969)), word(sys.float_info.max))
        self.assertIsNone(moment(exact(largest + Q(2) ** 970)))
        # √2 - 1 is between two neighbours, and 1 - √2 between the same with the other sign.
        low, high = number(down((Q(-1), Q(1), Q(2)))), number(up((Q(-1), Q(1), Q(2))))
        self.assertTrue((1 + Q(low)) ** 2 < 2 < (1 + Q(high)) ** 2)
        self.assertEqual(math.nextafter(low, 1.0), high)
        self.assertEqual((down((Q(1), Q(-1), Q(2))), up((Q(1), Q(-1), Q(2)))), (word(-high), word(-low)))

    def test_comparing_numbers_with_roots(self):
        def value(z):
            with localcontext() as context:
                context.prec = 120
                a, b, d = (Decimal(x.numerator) / x.denominator for x in z)
                return a + b * d.sqrt()
        rng = random.Random(5)
        small = lambda: Q(rng.randrange(-6, 7), rng.randrange(1, 5))
        for _ in range(4000):
            y, z = ((small(), small(), abs(small())) for _ in range(2))
            gap = value(y) - value(z)
            self.assertEqual(compare(y, z), 0 if abs(gap) < Decimal("1e-90") else 1 if gap > 0 else -1, (y, z))
            self.assertEqual(sign_of(y), 0 if abs(value(y)) < Decimal("1e-90") else 1 if value(y) > 0 else -1, y)

    def test_touching_without_crossing_counts(self):
        square = (Q(1), Q(-2), Q(1), Q(0))  # (u - 1)²
        self.assertTrue(touches(square, Q(0), Q(0), Q(2)))
        self.assertFalse(touches(square, Q(-1, 10**30), Q(0), Q(2)))
        self.assertFalse(touches(square, Q(0), Q(0), Q(999, 1000)))

    # ---- Planned motions.

    def test_only_next_to_a_jump_may_the_direct_motion_stand_in(self):
        for given, row in ((JUMPS[0][0], 2), (JUMPS[1][0], 3), (JUMPS[2][0], 3), (TURNS, 3), (LONG, 2)):
            self.assertIsNotNone(direct_end(given, row))
        ulp = 2.0**-43  # of 1000
        for index, pf in ((0, 1000.75 + ulp), (0, 1000.75 - 64 * ulp),  # on the near side, and further than a rounding error
                          (1, 4000.875 + 4 * ulp), (1, 4000.875 - 256 * ulp),
                          (2, 2.0**20 - 92.25 - 2.0**-33), (2, 2.0**20 - 92.25 + 2.0**-26)):
            given = JUMPS[index][0]
            with self.subTest(index=index, pf=pf):
                self.assertIsNone(direct_end((*given[:4], pf, *given[5:]), 3 if index else 2))

    # The direct motions of JUMPS in words.
    direct = (trajectory(row=2, p0=1000.0, v0=1.0, vf=0.5, j=1.0, lim=0.5, w2=1.0),
              trajectory(row=3, p0=4000.0, v0=1.0, vf=0.75, j=1.0, w1=0.5),
              trajectory(row=3, flip=1, p0=2.0**20, v0=JUMPS[2][0][2], a0=1.5, vf=-13.0, j=0.5, w0=1.5))

    def planned(self, given, tr):
        """Whether these words end at the direct motion's end instead, for an input that they have to answer."""
        return check_planned(given, tr, legs(tr))

    def beside(self, index, given=None, **words):
        given = given or JUMPS[index][0]
        return self.planned(given, {**self.direct[index], "p0": word(given[1]), "pf": word(given[4]), **{name: word(x) for name, x in words.items()}})

    def test_only_the_direct_motion_may_stand_in(self):
        def moved(index, **fields):
            names = ("control", "p0", "v0", "a0", "pf", "vf", "af", "v", "a", "j")
            return tuple({**dict(zip(names, JUMPS[index][0])), **fields}.values())

        # With a jerk limit the end is near enough to the target itself.
        for index in range(3):
            self.assertEqual(self.beside(index), index == 0)
        ulp = 2.0**-43  # of 1000
        # On the near side the least time has no jump, but this is the shortest motion of all and ends a rounding error away.
        for index, pf in ((0, 1000.75 + ulp), (1, 4000.875 + 4 * ulp), (2, 2.0**20 - 92.25 - 2.0**-33)):
            with self.subTest(index=index, pf=pf):
                self.beside(index, moved(index, pf=pf))
        for index, given, words in (
            (0, moved(0, pf=1000.75 - 64 * ulp), {}),            # further than a rounding error of the two ends
            (1, moved(1, pf=4000.875 - 1024 * ulp), {}),
            (2, moved(2, pf=2.0**20 - 92.25 + 2.0**-26), {}),
            (0, JUMPS[0][0], {"w2": 0.0}),                       # stands still
            (0, JUMPS[0][0], {"w2": 0.5}),                       # stops early
            (0, JUMPS[0][0], {"lim": -0.5}),                     # changes its speed the wrong way
            (0, JUMPS[0][0], {"w1": 2.0**-30}),                  # a little further than the direct motion
            (1, JUMPS[1][0], {"w1": 0.0}),
            (1, JUMPS[1][0], {"w4": 2.0**-30}),
            (2, JUMPS[2][0], {"w0": 1.25}),
            (2, JUMPS[2][0], {"w2": 2.0**-20}),
            # Between rest and rest nothing jumps, however large the positions are.
            (0, moved(0, v0=0.0, vf=0.0, pf=1000.25), {"v0": 0.0, "vf": 0.0, "w0": 0.5, "w2": 0.5}),
        ):
            with self.subTest(given=given, words=words), self.assertRaises(ValueError):
                self.beside(index, given, **words)
        # A small move under limits near 1e9: a rounding error of the two ends is more than a thousandth of it.
        big, step = 2.0**29, 2.0**-22
        given = ("position", 2.0**30, 1.0, 0.0, 2.0**30 + step, 1.0, 0.0, big, big, math.inf)
        for words in ({}, {"w1": 2 * step}, {"w1": step / 2}):
            tr = {**trajectory(row=2, p0=given[1], v0=1.0, pf=given[4], vf=1.0, j=1.0, lim=big),
                  **{name: word(x) for name, x in words.items()}}
            with self.subTest(words=words), self.assertRaisesRegex(ValueError, "do not end at the target position"):
                check_planned(given, tr, legs(tr))

    def test_a_target_that_takes_too_long_gets_only_the_direct_motion(self):
        # From 2^20 only the direct motion ends within its tolerance of the end that counts. From 1000 both motions end within
        # the tolerance of both places.
        near_by = (*LONG[:1], 1000.0, *LONG[2:4], 2050.075, *LONG[5:])
        a = LONG[8]
        for given in (LONG, near_by):
            self.assertEqual(solver(given), (2, TOO_LONG))
            place = dict(p0=given[1], v0=1.0, pf=given[4], vf=0.5, j=1.0, lim=a)
            direct = trajectory(row=2, **place, w2=0.5 / a)
            # It slows down to -back, about -1/2, and comes to 1/2 again: (1 + 1/4 - 2 back²) / 2a is the way.
            move = Q(given[4]) - Q(given[1])
            back = math.sqrt((Q(5, 4) - 2 * Q(a) * move) / 2)
            detour = trajectory(row=2, flip=1, **place, w0=(1.0 + back) / a, w2=(0.5 + back) / a)
            with self.subTest(given=given):
                self.planned(given, direct)
                self.assertTrue(arrived(given, detour, legs(detour), move))  # it does arrive, in 7000.5 s
                with self.assertRaisesRegex(ValueError, "asks for ErrorTrajectoryDuration"):
                    self.planned(given, detour)
        self.assertTrue(arrived(near_by, detour, legs(detour), direct_end(near_by, 2)))
        # Without a jump nothing may answer.
        rest = ("position", 0.0, 0.0, 0.0, 6999.5, 0.0, 0.0, 1.0, 1.0, math.inf)
        cruise = trajectory(row=2, j=1.0, pf=6999.5, lim=1.0, w0=1.0, w1=6998.5, w2=1.0)
        with self.assertRaisesRegex(ValueError, "asks for ErrorTrajectoryDuration"):
            self.planned(rest, cruise)

    def test_refuses_wrong_programs(self):
        up = trajectory(row=3, j=1.0, pf=2.0, w0=1.0, w1=1.0)
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        # A small move under limits near 1e9: bang-bang over 1e-6 in 2 √(1e-6 / 1e9) seconds, about 2^-24.
        a, half = 2.0**29, 2.0**-25
        d = a * half * half
        small = ("position", 1.0, 0.0, 0.0, 1.0 + d, 0.0, 0.0, 2.0**29, a, math.inf)
        right = trajectory(row=2, p0=1.0, pf=1.0 + d, j=1.0, lim=a, w0=half, w2=half)
        self.planned(rest, up)
        self.planned(small, right)
        nothing = dict.fromkeys(("w0", "w1", "w2", "w3", "w4"), 0)
        for name, given, tr in (
            ("stands still", rest, {**up, **nothing}), ("stands still", small, {**right, **nothing}),
            ("wrong direction", rest, {**up, "flip": 1}), ("wrong direction", small, {**right, "flip": 1}),
            ("stops early", rest, {**up, "w1": word(0.5)}), ("stops early", rest, {**up, "w1": word(1 - 2.0**-38)}),
            ("stops early", small, {**right, "w0": word(0.75 * half), "w2": word(0.75 * half)}),
            ("stops early", small, {**right, "w0": word(half * (1 - 2.0**-40)), "w2": word(half * (1 - 2.0**-40))}),
            ("another start", rest, {**up, "p0": word(1.0), "pf": word(3.0)}),
            ("another target", rest, {**up, "pf": word(2.0 + 2**-50)}), ("another limit", rest, {**up, "j": word(2.0), "w0": word(0.5)}),
            ("another row", rest, REST),
        ):
            with self.subTest(name, small=given is small), self.assertRaises(ValueError):
                self.planned(given, tr)

    def test_every_word_has_its_value(self):
        up = "velocity", 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 1.0, math.inf
        right = trajectory(vf=1.0, j=1.0, w0=1.0, w1=1.0)
        self.planned(up, right)
        for changes, reason in (({"w1": 2.0, "j": 2.0}, "j is 2.0"), ({"pf": 9.0}, "pf is 9.0"), ({"lim": 1.0}, "lim is 1.0"), ({"a0": 1.0}, "a0 is 1.0")):
            with self.subTest(changes), self.assertRaisesRegex(ValueError, reason):
                self.planned(up, {**right, **{name: word(x) for name, x in changes.items()}})
        with self.assertRaisesRegex(ValueError, "a flip"):
            self.planned(up, {**right, "flip": 1})

    def test_the_end_is_judged_by_what_the_motion_changes(self):
        """An acceleration of 1 held for 1 s, and a jerk that changes it by 2^-42."""
        hold = "velocity", 0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 1.0, 2.0, 1.0
        right = trajectory(row=1, a0=1.0, vf=1.0, af=1.0, j=1.0, w1=1.0)
        self.planned(hold, right)
        with self.assertRaisesRegex(ValueError, "do not end at the target"):
            self.planned(hold, {**right, "w0": word(2.0**-42)})

    def test_what_plan_refuses(self):
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        changed = lambda new: tuple(new.get(i, x) for i, x in enumerate(rest))
        self.assertIsNone(solver(rest)[1])
        for new in ({7: 0.0}, {8: 1e9}, {9: math.nan}, {4: math.inf}, {4: 1e6}, {5: 5.5}, {2: 6.0, 5: 5.5}, {2: math.nan}):
            with self.subTest(new):
                self.assertIsNotNone(solver(changed(new))[1])
                self.assertFalse(strays(changed(new)))
        # A state past its limit by at most 10⁻¹² of it is planned, and one further out has a way back.
        self.assertIsNone(solver(changed({2: 5.0 * (1 + 5e-13)}))[1])
        for new in ({2: 5.0 * (1 + 2e-12)}, {2: 6.0}, {2: 5.0, 3: 1.0}, {3: -2.0}):
            self.assertTrue(strays(changed(new)), new)

    def test_the_cases_reach_every_solver_and_every_scale(self):
        self.assertEqual({solver(given)[0] for given, *_ in planned_cases(random.Random(1), 200)}, set(range(4)))
        beside = {solver(given)[0] for given in (beside_jump(rng) for rng in [random.Random(1)] for _ in range(30))
                  if solver(given)[1] is None and direct_end(given, solver(given)[0]) is not None}
        self.assertEqual(beside, {2, 3})
        cubic = [abs(c[3]) for tr, *_ in forged_cases(random.Random(1), 400) for _, _, c in legs(tr) or () if c[3]]
        self.assertLess(min(cubic), Q(1, 2**300))
        self.assertGreater(max(cubic), 2**300)


if __name__ == "__main__":
    unittest.main()
