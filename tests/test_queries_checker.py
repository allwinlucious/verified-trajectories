"""The checker of rattle/queries accepts correct answers and refuses wrong ones."""
import contextlib
import io
import math
import random
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path
from unittest import mock

import common
from check_queries import (ENDS, INF, JUMPS, LONG, NAMES, SIGN, TURNS, arrived, at, candidates, cases, check, check_line, compare, direct_end, down,
                           exact, extremes, legs, moment, near, number, sign_of, solver, touches, up, word, write_cases)


def trajectory(row=0, flip=0, **values):
    return {**dict.fromkeys(NAMES, 0), "row": row, "flip": flip, **{name: word(x) for name, x in values.items()}}


# Up to 1/2 at 1 and back to 0 at 2.
HUMP = trajectory(v0=1.0, j=1.0, w0=-1.0, w1=2.0)
# Position t³/3 - t on [0, 3]: least at 1 with -2/3, zero again at √3, greatest at 3 with 6.
CUBIC = trajectory(row=1, v0=-1.0, j=2.0, w0=3.0)
# Rest to rest over 2 in 4 seconds, and the same phases with a target just past their end.
REST = trajectory(row=4, j=1.0, pf=2.0, w0=1.0, w3=1.0)
SHORT = trajectory(row=4, j=1.0, pf=2.0 + 2**-50, w0=1.0, w3=1.0)


def line(tr, extrema, first):
    found = [extrema] if isinstance(extrema, str) else ["ok", *map(word, extrema)]
    answer = [first] if isinstance(first, str) else ["at", word(first)]
    return [str(x) for x in [*(tr[name] for name in NAMES), *found, *answer]]


def run(tr, x, after, extrema, first):
    return check_line(("words", tr, word(x), word(after)), line(tr, extrema, first))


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
                self.assertEqual(run(tr, x, after, extrema, first), ("ok", kind))

    def test_only_the_first_time_of_a_height_reached_twice(self):
        self.assertEqual(run(HUMP, 0.5, 0.0, (0.0, 0.0, 0.5, 1.0), 1.0)[0], "ok")
        with self.assertRaisesRegex(ValueError, "time of the least position"):
            run(HUMP, 0.5, 0.0, (0.0, 2.0, 0.5, 1.0), 1.0)

    def test_an_extremum_that_stays_for_too_long_is_not_refused(self):
        # At rest at 3 for longer than the largest time: the first time is 0.
        lasts = trajectory(p0=3.0, j=1e-300, w1=1e300)
        self.assertEqual(run(lasts, 2.0, 0.0, (3.0, 0.0, 3.0, 0.0), "never")[0], "ok")
        with self.assertRaisesRegex(ValueError, "refused extrema"):
            run(lasts, 2.0, 0.0, "error", "never")
        # Here the greatest position is reached only after the largest time.
        ages = trajectory(v0=1e-300, j=1e-300, w1=1e300)
        self.assertEqual(run(ages, 0.0, 0.0, "error", 0.0)[0], "error")

    def test_refuses_wrong_extrema(self):
        low = math.nextafter
        for wrong, reason in (
            ((-5e-324, 0.0, 0.5, 1.0), "least position"), ((0.0, 1.0, 0.5, 1.0), "time of the least"),
            ((0.0, 0.0, low(0.5, 0.0), 1.0), "greatest position"), ((0.0, 0.0, low(0.5, 1.0), 1.0), "greatest position"),
            ((0.0, 0.0, 0.5, low(1.0, 2.0)), "time of the greatest"), ((-0.0, 0.0, 0.5, 1.0), "least position"),
            ("error", "refused extrema"),
        ):
            with self.subTest(wrong), self.assertRaisesRegex(ValueError, reason):
                run(HUMP, 0.5, 0.0, wrong, 1.0)

        # Rounded inward, the pair does not enclose the motion.
        with self.assertRaisesRegex(ValueError, "least position"):
            run(CUBIC, 0.0, 0.0, (math.nextafter(self.cubic[0], 0.0), 1.0, 6.0, 3.0), 0.0)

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
            self.assertEqual(run(tr, 0.0, 0.0, right, 0.0), ("ok", "at"))
            for index in range(4):
                for other in (number(found[index] ^ 1), 1.0, 0.5):
                    if other != right[index]:
                        with self.subTest(length=length, index=index, other=other), self.assertRaises(ValueError):
                            run(tr, 0.0, 0.0, right[:index] + (other,) + right[index + 1:], 0.0)

    def test_the_target_counts_only_near_the_end(self):
        # Takes no time, or a small move under a large limit: the target is elsewhere.
        away = trajectory(row=2, j=1.0, p0=1.0, pf=2.0, lim=1e9)
        creeps = trajectory(row=2, j=1.0, pf=1.0, lim=1e9, w0=1e-9, w2=1e-9)
        far = trajectory(row=4, j=1.0, pf=2.0 + 2**-40, w0=1.0, w3=1.0)
        for tr in (away, creeps, far):
            extrema, end = tuple(map(number, extremes(legs(tr)))), number(moment(exact(legs(tr)[-1][1])))
            self.assertFalse(near(tr, legs(tr)))
            self.assertEqual(run(tr, number(tr["pf"]), 0.0, extrema, "never"), ("ok", "never"))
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

    def test_words_that_are_not_a_motion_or_a_question(self):
        for change in ({"row": 7}, {"row": -1}, {"flip": 2}, {"flip": -1}, {"j": word(0.0)}, {"w3": INF}, {"w0": word(-1.0)}):
            broken = {**REST, **change}
            if min(broken["row"], broken["flip"]) < 0:  # no word at all
                self.assertIsNone(legs(broken))
                continue
            self.assertEqual(run(broken, 1.0, 0.0, "error", "error"), ("no motion", "no motion"))
            with self.assertRaisesRegex(ValueError, "not a motion"):
                run(broken, 1.0, 0.0, self.rest, "error")
        for x, after in ((math.nan, 0.0), (math.inf, 0.0), (0.0, -1.0), (0.0, math.inf)):
            self.assertEqual(run(HUMP, x, after, self.hump, "error"), ("ok", "bad question"))
            with self.assertRaisesRegex(ValueError, "not a number"):
                run(HUMP, x, after, self.hump, "never")

    def test_words_out_of_range_are_wrong_and_do_not_crash(self):
        for place, value in ((-1, -1), (-1, 2 * SIGN), (-1, INF), (15 + 1, -1), (15 + 2, 2 * SIGN), (0, -1), (2, 2 * SIGN)):
            tokens = line(HUMP, self.hump, 1.0)
            tokens[place] = str(value)
            with self.subTest(place=place, value=value), self.assertRaises(ValueError):
                check_line(("words", HUMP, word(0.5), 0), tokens)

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

    def test_extremes_agree_with_samples(self):
        for kind, tr, _, _ in cases(120)[-120:]:
            motion = legs(tr) if kind == "words" else None
            if motion is None:
                continue
            least, _, greatest, _ = extremes(motion)
            low, high = (-math.inf if w == INF | SIGN else math.inf if w == INF else Q(number(w)) for w in (least, greatest))
            for start, end, c in motion:
                for i in range(9):
                    p = at(c, (end - start) * i / 8)
                    self.assertTrue(low <= p <= high)

    def test_program(self):
        case = " ".join(map(str, ["a", "words", *(HUMP[name] for name in NAMES), word(0.5), 0])) + "\n"
        right = "a " + " ".join(line(HUMP, self.hump, 1.0)) + "\n"
        wrong = "a " + " ".join(line(HUMP, self.hump, "never")) + "\n"
        script = Path(__file__).with_name("check_queries.py")
        for given, result, code in ((case, right, 0), (case, wrong, 1), (case, "", 1), ("", "", 1), (case, right * 2, 1)):
            for options in ((), ("-O",)):
                with tempfile.TemporaryDirectory() as folder, self.subTest(result=result, options=options):
                    files = Path(folder, "cases"), Path(folder, "results")
                    for file, text in zip(files, (given, result)):
                        file.write_text(text)
                    ran = subprocess.run([sys.executable, *options, script, "check", *files], capture_output=True)
                    self.assertEqual(ran.returncode, code)

    # ---- Planned motions.

    def planned(self, given, tr):
        """The checker's verdict of the words `tr` for the input, with the right answers about them."""
        motion = legs(tr)
        extrema = tuple(map(number, extremes(motion)))
        p0 = given[1]
        return check_line(("plan", given, word(p0), word(0.0)), line(tr, extrema, 0.0))

    def test_accepts_planned_words(self):
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        self.assertEqual(self.planned(rest, REST), ("ok", "at"))
        self.assertEqual(solver(rest), (4, None))

    def test_a_move_below_the_cutoff_takes_position_state(self):
        # 2^-76 < 2^-74: `plan` uses position_state (row 2), not position (row 5); phases are w0 = w2 = 2^-38.
        given = ("position", 0.0, 0.0, 0.0, 2.0**-76, 0.0, 0.0, 1.0, 1.0, math.inf)
        self.assertEqual(solver(given), (2, None))
        below = trajectory(row=2, j=1.0, lim=1.0, pf=2.0**-76, w0=2.0**-38, w2=2.0**-38)
        self.assertEqual(self.planned(given, below), ("ok", "at"))
        trapezoid = trajectory(row=5, j=1.0, pf=2.0**-76, w0=2.0**-38, w1=2.0**-37, w2=1.0)
        with self.assertRaisesRegex(ValueError, "planned with row"):
            self.planned(given, trapezoid)

    def test_row_three_with_zero_accelerations_uses_the_general_error(self):
        # 2^-60 - 1 is not one binary64 number, so `plan` uses row 3 even though both accelerations are zero.
        given = ("position", 1.0, 0.0, 0.0, 2.0**-60, 0.0, 0.0, 1.0, 1.0, 1.0)
        self.assertEqual(solver(given), (3, None))
        with mock.patch.object(common, "position_jerk_state_error", side_effect=AssertionError("row 3 error")), \
                mock.patch.object(common, "position_jerk_general_error", return_value=None):
            self.assertEqual(solver(given), (3, None))
        tw = 0.7937005259840998
        tr = trajectory(row=3, flip=1, p0=1.0, pf=2.0**-60, j=1.0, w0=tw, w1=tw)
        self.assertEqual(self.planned(given, tr), ("ok", "at"))

    def test_a_planned_motion_from_rest_to_rest_is_at_its_target(self):
        # A long cruise ends 10 ulps of 1023 past its end: within motion's 12·2^-53 · D, so its end counts, although speed times
        # duration is hardly more than the distance.
        pf = 1023.0 + 10 * 2.0**-43
        given = ("position", 0.0, 0.0, 0.0, pf, 0.0, 0.0, 1.0, 1.0, math.inf)
        cruise = trajectory(row=5, j=1.0, pf=pf, w0=1.0, w1=1024.0, w2=1.0)
        motion = legs(cruise)
        self.assertTrue(near(cruise, motion))
        extrema = tuple(map(number, extremes(motion)))
        end = number(moment(exact(motion[-1][1])))
        self.assertEqual(check_line(("plan", given, word(pf), word(0.0)), line(cruise, extrema, end))[0], "ok")
        with self.assertRaisesRegex(ValueError, "first time"):
            check_line(("plan", given, word(pf), word(0.0)), line(cruise, extrema, "never"))
        # Between moving states the bound is the motion's own speed times its duration.
        self.assertFalse(near(trajectory(row=2, j=1.0, pf=pf + 1.0, w0=1.0, w1=1024.0, w2=1.0), motion))

    # The direct motions of JUMPS in words, and the next words a little before the end at which they pass the target.
    direct = (trajectory(row=2, p0=1000.0, v0=1.0, vf=0.5, j=1.0, lim=0.5, w2=1.0),
              trajectory(row=3, p0=4000.0, v0=1.0, vf=0.75, j=1.0, w1=0.5),
              trajectory(row=3, flip=1, p0=2.0**20, v0=JUMPS[2][0][2], a0=1.5, vf=-13.0, j=0.5, w0=1.5))

    def beside(self, index, first, after=0.0, given=None, **words):
        """The verdict on the direct motion of a case of JUMPS, or on other words, for the first time at the target."""
        given = given or JUMPS[index][0]
        tr = {**self.direct[index], "p0": word(given[1]), "pf": word(given[4])}
        tr.update((name, word(x)) for name, x in words.items())
        extrema = tuple(map(number, extremes(legs(tr))))
        return check_line(("plan", given, word(given[4]), word(after)), line(tr, extrema, first))

    def passing(self, index):
        """The time at which the direct motion passes the target, rounded down, by bisection near its end."""
        given = JUMPS[index][0]
        motion = legs({**self.direct[index], "pf": word(given[4])})
        start, end, c = motion[-1] if index == 0 else next(leg for leg in reversed(motion) if leg[1] > leg[0])
        way, low, high = (1 if given[4] > given[1] else -1), word(float(end) * 0.99), word(float(end))
        while high - low > 1:
            middle = (low + high) // 2
            short = way * (at(c, Q(number(middle)) - start) - Q(given[4])) <= 0
            low, high = (middle, high) if short else (low, middle)
        return number(low)

    def test_next_to_a_jump_the_motion_passes_its_target(self):
        for index, (given, late) in enumerate(JUMPS):
            with self.subTest(given=given):
                first = self.passing(index)
                self.assertEqual(self.beside(index, first), ("ok", "at, jump"))
                self.assertLess(first, late)
                # From then on it is past the target, also at its end, and further off than the target rule allows.
                self.assertEqual(self.beside(index, "never", late), ("ok", "never, jump"))
                for wrong in ("never", late, float(legs(self.direct[index])[-1][1]), math.nextafter(first, 0.0)):
                    with self.assertRaisesRegex(ValueError, "first time|missed a time"):
                        self.beside(index, wrong)

    def test_next_to_a_jump_the_motion_may_turn_back_short_of_its_target(self):
        words = {"w0": 4583275363473309887, "w1": 4590238561010803145, "w3": 4350477240039899136}
        tr = {**trajectory(row=3, flip=1, **dict(zip(("p0", "v0", "a0", "pf", "vf", "af"), TURNS[1:7])), j=1.0), **words}
        motion = legs(tr)
        least, _, greatest, _ = extrema = tuple(map(number, extremes(motion)))
        self.assertLess(greatest, TURNS[4])
        self.assertLess(direct_end(TURNS, 3), Q(greatest) - Q(TURNS[1]))
        case = "plan", TURNS, word(TURNS[4]), word(0.0)
        self.assertEqual(check_line(case, line(tr, extrema, "never")), ("ok", "never, jump"))
        with self.assertRaisesRegex(ValueError, "first time"):
            check_line(case, line(tr, extrema, number(moment(exact(motion[-1][1])))))

    def test_next_to_a_jump_the_motion_may_end_short_of_its_target(self):
        words = {"w0": 4601157266846875995, "w1": 4610566887281635082, "w3": 4368491638549381120}  # as `plan` gives them
        tr = {**trajectory(row=3, flip=1, **dict(zip(("p0", "v0", "a0", "pf", "vf", "af"), ENDS[1:7])), j=ENDS[9]), **words}
        motion = legs(tr)
        least, _, greatest, last = extrema = tuple(map(number, extremes(motion)))
        end = number(moment(exact(motion[-1][1])))
        self.assertEqual(last, end)  # its end is its farthest point, and it still moves toward the target
        self.assertLess(greatest, ENDS[4])
        self.assertGreater(ENDS[5], 0)
        case = "plan", ENDS, word(ENDS[4]), word(0.0)
        self.assertEqual(check_line(case, line(tr, extrema, "never")), ("ok", "never, jump"))
        with self.assertRaisesRegex(ValueError, "first time"):
            check_line(case, line(tr, extrema, end))

    def test_a_target_that_takes_too_long_gets_only_the_direct_motion(self):
        # From 2^20 only the direct motion ends within its tolerance of the end that counts. From 1000 both motions end within
        # the tolerance of both places.
        near_by = (*LONG[:1], 1000.0, *LONG[2:4], 2050.075, *LONG[5:])
        a = LONG[8]
        for given in (LONG, near_by):
            self.assertEqual(solver(given), (2, common.TOO_LONG))
            place = dict(p0=given[1], v0=1.0, pf=given[4], vf=0.5, j=1.0, lim=a)
            direct = trajectory(row=2, **place, w2=0.5 / a)
            # It slows down to -back, about -1/2, and comes to 1/2 again: (1 + 1/4 - 2 back²) / 2a is the way.
            move = Q(given[4]) - Q(given[1])
            back = math.sqrt((Q(5, 4) - 2 * Q(a) * move) / 2)
            detour = trajectory(row=2, flip=1, **place, w0=(1.0 + back) / a, w2=(0.5 + back) / a)
            ask = lambda tr: check_line(("plan", given, word(0.0), word(0.0)),
                                        line(tr, tuple(map(number, extremes(legs(tr)))), "never"))
            with self.subTest(given=given):
                self.assertEqual(ask(direct), ("ok", "never"))
                self.assertTrue(arrived(given, detour, legs(detour), move))  # it does arrive, in 7000.5 s
                with self.assertRaisesRegex(ValueError, "asks for ErrorTrajectoryDuration"):
                    ask(detour)
        self.assertTrue(arrived(near_by, detour, legs(detour), direct_end(near_by, 2)))
        # Without a jump nothing may answer.
        rest = ("position", 0.0, 0.0, 0.0, 6999.5, 0.0, 0.0, 1.0, 1.0, math.inf)
        cruise = trajectory(row=5, j=1.0, pf=6999.5, w0=1.0, w1=7000.5, w2=1.0)
        with self.assertRaisesRegex(ValueError, "asks for ErrorTrajectoryDuration"):
            check_line(("plan", rest, word(0.0), word(0.0)), line(cruise, (0.0, 0.0, 6999.5, 7000.5), 0.0))

    def test_the_fixed_inputs_must_be_answered_next_to_a_jump(self):
        given, tr = JUMPS[0][0], {**self.direct[0], "pf": word(JUMPS[0][0][4])}
        for kinds, right in ((("ok", "at, jump"), True), (("ok", "at"), False)):
            with self.subTest(right=right), tempfile.TemporaryDirectory() as folder, \
                    mock.patch("check_queries.check_line", return_value=kinds), contextlib.redirect_stdout(io.StringIO()):
                asked, answered = Path(folder, "cases"), Path(folder, "answers")
                with asked.open("w") as stream:
                    write_cases([("plan", given, given[4], 0.0)], stream)
                answered.write_text("q0 " + " ".join(line(tr, (0.0,) * 4, 1.0)) + "\n")
                self.assertEqual(check(asked, answered), right)

    def test_only_the_direct_motion_may_stand_in(self):
        def moved(index, **fields):
            names = ("control", "p0", "v0", "a0", "pf", "vf", "af", "v", "a", "j")
            return tuple({**dict(zip(names, JUMPS[index][0])), **fields}.values())

        ulp = 2.0**-43  # of 1000
        for index, given, words in (
            (0, moved(0, pf=1000.75 + ulp), {}),                 # on the near side: a longer cruise, no jump
            (0, moved(0, pf=1000.75 - 64 * ulp), {}),            # further than a rounding error of the two ends
            (1, moved(1, pf=4000.875 + 4 * ulp), {}),
            (1, moved(1, pf=4000.875 - 256 * ulp), {}),
            (2, moved(2, pf=2.0**20 - 92.25 - 2.0**-33), {}),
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
                self.beside(index, "never", 1e3, given, **words)
        # A small move under limits near 1e9: a rounding error of the two ends is more than a thousandth of it.
        big, step = 2.0**29, 2.0**-22
        given = ("position", 2.0**30, 1.0, 0.0, 2.0**30 + step, 1.0, 0.0, big, big, math.inf)
        for words in ({}, {"w1": 2 * step}, {"w1": step / 2}):
            tr = {**trajectory(row=2, p0=given[1], v0=1.0, pf=given[4], vf=1.0, j=1.0, lim=big),
                  **{name: word(x) for name, x in words.items()}}
            extrema = tuple(map(number, extremes(legs(tr))))
            with self.subTest(words=words), self.assertRaisesRegex(ValueError, "do not end at the target position"):
                check_line(("plan", given, word(0.0), word(0.0)), line(tr, extrema, "never"))

    def test_the_cases_ask_next_to_a_jump(self):
        jumps = {solver(given)[0] for kind, given, position, _ in cases(300) if kind == "plan"
                 and given[0] == "position" and position == given[4] and all(map(math.isfinite, given[1:9]))
                 and solver(given)[1] is None and direct_end(given, solver(given)[0]) is not None}
        self.assertEqual(jumps, {2, 3})

    def test_refuses_wrong_programs(self):
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        # A small move under limits near 1e9: bang-bang over 1e-6 in 2 √(1e-6 / 1e9) seconds, about 2^-24.
        a, half = 2.0**29, 2.0**-25
        d = a * half * half
        small = ("position", 1.0, 0.0, 0.0, 1.0 + d, 0.0, 0.0, 2.0**29, a, math.inf)
        right = trajectory(row=5, p0=1.0, pf=1.0 + d, j=1.0, w0=a * half, w1=2 * a * half, w2=a)
        # The row of plain ramps holds lengths in seconds, since its j is 1.
        right = {**right, "w0": word(half), "w1": word(2 * half)}
        self.assertEqual(self.planned(small, right), ("ok", "at"))
        nothing = dict.fromkeys(("w0", "w1", "w2", "w3", "w4"), 0)
        for name, given, tr in (
            ("stands still", rest, {**REST, **nothing}), ("stands still", small, {**right, **nothing}),
            ("wrong direction", rest, {**REST, "flip": 1}), ("wrong direction", small, {**right, "flip": 1}),
            ("stops early", rest, {**REST, "w3": word(0.5)}), ("stops early", rest, {**REST, "w3": word(1 - 2.0**-40)}),
            ("stops early", small, {**right, "w1": word(1.5 * half), "w0": word(0.75 * half)}),
            ("stops early", small, {**right, "w0": word(half * (1 - 2.0**-40)), "w1": word(2 * half * (1 - 2.0**-40))}),
            ("another start", rest, {**REST, "p0": word(1.0), "pf": word(3.0)}),
            ("another target", rest, SHORT), ("another limit", rest, {**REST, "j": word(2.0), "w0": word(0.5)}),
            ("another row", rest, {**REST, "row": 3}),
        ):
            with self.subTest(name, small=given is small), self.assertRaises(ValueError):
                self.planned(given, tr)

    def test_planned_extrema_are_never_refused(self):
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        with self.assertRaisesRegex(ValueError, "refused"):
            check_line(("plan", rest, word(0.0), 0), line(REST, "error", 0.0))

    def test_unplanned_only_by_the_rules_of_plan(self):
        rest = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
        with self.assertRaisesRegex(ValueError, "its rules accept"):
            check_line(("plan", rest, 0, 0), ["unplanned"])
        for changed in ({7: 0.0}, {8: 1e9}, {9: math.nan}, {4: math.inf}, {4: 1e6}, {5: 5.5}, {2: 6.0, 5: 5.5}, {2: math.nan}):
            given = tuple(changed.get(i, x) for i, x in enumerate(rest))
            with self.subTest(changed):
                self.assertEqual(check_line(("plan", given, 0, 0), ["unplanned"]), ("unplanned", "unplanned"))
        # A state past its limit by at most 10⁻¹² of it is planned.
        self.assertIsNone(solver((*rest[:2], 5.0 * (1 + 5e-13), *rest[3:]))[1])
        self.assertIsNotNone(solver((*rest[:2], 5.0 * (1 + 2e-12), *rest[3:]))[1])
        with self.assertRaisesRegex(ValueError, "not planned"):
            check_line(("words", REST, 0, 0), ["unplanned"])

    def test_a_start_outside_the_limits(self):
        # From speed 1 with acceleration 1 under limits of 1: back after 1 s at speed 1.5, and more, so `plan` has a way back.
        given = ("position", 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0)
        words = (3, 1, 4613187218303178069, 4607182418800017408, 13830554455654793216, 4607182418800017408, 0, 0, 4607182418800017408, 0,
                 4607182418800017408, 4607182418800017408, 4609434218613702656, 0, 4596674019669486272)
        tr = dict(zip(NAMES, words))
        case = ("plan", given, word(0.0), word(0.0))
        self.assertEqual(check_line(case, line(tr, "error", "error")), ("way back", "way back"))
        right = tuple(map(number, extremes(legs(tr))))
        for reason, tokens in (("has a way back", ["unplanned"]), ("answered a question", line(tr, right, "error")),
                               ("answered a question", line(tr, "error", "never")), ("answered a question", line(tr, "error", 0.0)),
                               ("outside the limits", line({**tr, "v0": word(1.5)}, "error", "error")),
                               ("is not a motion", line({**tr, "a0": word(-1.5)}, "error", "error")),
                               ("pf is", line({**tr, "pf": word(2.0)}, "error", "error")),
                               ("do not end", line({**tr, "w4": 0}, "error", "error"))):
            with self.subTest(reason), self.assertRaisesRegex(ValueError, reason):
                check_line(case, tokens)
        for changed in ({2: 6.0}, {2: 5.0, 3: 1.0}, {3: -2.0}):
            start = ("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 5.0, 1.0, 1.0)
            with self.subTest(changed), self.assertRaisesRegex(ValueError, "has a way back"):
                check_line(("plan", tuple(changed.get(i, x) for i, x in enumerate(start)), 0, 0), ["unplanned"])

    def test_cases_reach_every_solver_and_every_scale(self):
        items = cases(600)
        rows = {solver(given)[0] for kind, given, _, _ in items if kind == "plan"}
        self.assertEqual(rows, set(range(7)))
        cubic = [abs(c[3]) for kind, tr, _, _ in items if kind == "words" for _, _, c in legs(tr) or () if c[3]]
        self.assertLess(min(cubic), Q(1, 2**300))
        self.assertGreater(max(cubic), 2**300)

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(cases(50)), repr(cases(50)))


if __name__ == "__main__":
    unittest.main()
