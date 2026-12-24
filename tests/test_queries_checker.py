"""The checker of rattle/queries accepts correct answers and refuses wrong ones."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from check_queries import INF, NAMES, cases, check_line, extremes, legs, number, toward_zero, touches, word


def trajectory(row=0, flip=0, **values):
    return {**dict.fromkeys(NAMES, 0), "row": row, "flip": flip, **{name: word(x) for name, x in values.items()}}


# Up to 1/2 at 1 and back to 0 at 2.
HUMP = trajectory(v0=1.0, j=1.0, w0=-1.0, w1=2.0)
# Position t³/3 - t on [0, 3]: least at 1 with -2/3, zero again at √3, greatest at 3 with 6.
CUBIC = trajectory(row=1, v0=-1.0, j=2.0, w0=3.0)
# Rest to rest over 2 in 4 seconds, and the same phases with a target just past their end.
REST = trajectory(row=4, j=1.0, pf=2.0, w0=1.0, w3=1.0)
SHORT = trajectory(row=4, j=1.0, pf=2.0 + 2**-40, w0=1.0, w3=1.0)


def line(tr, extrema, first):
    found = [extrema] if isinstance(extrema, str) else ["ok", *map(word, extrema)]
    answer = [first] if isinstance(first, str) else ["at", word(first)]
    return [str(x) for x in [*(tr[name] for name in NAMES), *found, *answer]]


def run(tr, x, after, extrema, first):
    return check_line(("words", tr, word(x), word(after)), line(tr, extrema, first))


class Checker(unittest.TestCase):
    hump = (0.0, 0.0, 0.5, 1.0)
    cubic = (number(toward_zero(Q(-2, 3))), 1.0, 6.0, 3.0)
    rest = (0.0, 0.0, 2.0, 4.0)

    def test_accepts(self):
        after_one = math.nextafter(1.0, 2.0)
        for tr, x, after, extrema, first, kind in (
            (HUMP, 0.5, 0.0, self.hump, 1.0, "at"), (HUMP, 0.5, 1.0, self.hump, 1.0, "at"),
            (HUMP, 0.5, after_one, self.hump, "never", "never"), (HUMP, 0.0, 0.0, self.hump, 0.0, "at"),
            (HUMP, 0.0, 5e-324, self.hump, 2.0, "at"), (HUMP, 0.375, 1.0, self.hump, 1.5, "at"),
            (HUMP, math.nextafter(0.5, 1.0), 0.0, self.hump, "never", "never"),
            (CUBIC, 0.0, 0.0, self.cubic, 0.0, "at"), (CUBIC, 0.0, 0.5, self.cubic, math.sqrt(3), "at"),
            (REST, 2.0, 0.0, self.rest, 4.0, "at"), (SHORT, 2.0 + 2**-40, 0.0, self.rest, 4.0, "the end"),
            (SHORT, 2.0 + 2**-40, 4.5, self.rest, "never", "never"),
        ):
            with self.subTest(x=x, after=after):
                if first == math.sqrt(3):
                    first = first if Q(first) ** 2 <= 3 else math.nextafter(first, 0.0)
                self.assertEqual(run(tr, x, after, extrema, first), ("ok", kind))

    def test_accepts_either_time_of_a_height_reached_twice(self):
        for moment in (0.0, 2.0):
            self.assertEqual(run(HUMP, 0.5, 0.0, (0.0, moment, 0.5, 1.0), 1.0)[0], "ok")

    def test_refuses_wrong_extrema(self):
        low = math.nextafter
        for wrong, reason in (
            ((-5e-324, 0.0, 0.5, 1.0), "least position"), ((0.0, 1.0, 0.5, 1.0), "least position is not at"),
            ((0.0, 0.0, low(0.5, 0.0), 1.0), "greatest position"), ((0.0, 0.0, low(0.5, 1.0), 1.0), "greatest position"),
            ((0.0, 0.0, 0.5, low(1.0, 2.0)), "greatest position is not at"), ((-0.0, 0.0, 0.5, 1.0), "least position"),
            ("error", "refused extrema"),
        ):
            with self.subTest(wrong), self.assertRaisesRegex(ValueError, reason):
                run(HUMP, 0.5, 0.0, wrong, 1.0)

    def test_refuses_wrong_times(self):
        for tr, extrema, x, after, first, reason in (
            (HUMP, self.hump, 0.375, 0.0, 1.5, "not the first time"),
            (HUMP, self.hump, 0.375, 0.0, math.nextafter(0.5, 0.0), "not the first time"),
            (HUMP, self.hump, 0.375, 0.0, math.nextafter(0.5, 1.0), "not the first time"),
            (HUMP, self.hump, 0.375, 1.0, 0.5, "before"),
            (HUMP, self.hump, 0.5, 0.0, "never", "missed a time"), (HUMP, self.hump, 0.5, 0.0, "error", "refused a time"),
            (HUMP, self.hump, 0.6, 0.0, 1.0, "first time"), (HUMP, self.hump, 0.6, 0.0, "error", "first time"),
            (SHORT, self.rest, 2.0 + 2**-40, 0.0, "never", "first time"),
            (SHORT, self.rest, 2.0 + 2**-39, 0.0, 4.0, "first time"),
        ):
            with self.subTest(x=x, first=first), self.assertRaisesRegex(ValueError, reason):
                run(tr, x, after, extrema, first)

    def test_words_that_are_not_a_motion_or_a_question(self):
        for change in ({"row": 7}, {"flip": 2}, {"j": word(0.0)}, {"w3": INF}, {"w0": word(-1.0)}):
            broken = {**REST, **change}
            self.assertEqual(run(broken, 1.0, 0.0, "error", "error"), ("no motion", "no motion"))
            with self.assertRaisesRegex(ValueError, "not a motion"):
                run(broken, 1.0, 0.0, self.rest, "error")
        for x, after in ((math.nan, 0.0), (math.inf, 0.0), (0.0, -1.0), (0.0, math.inf)):
            self.assertEqual(run(HUMP, x, after, self.hump, "error"), ("ok", "bad question"))
            with self.assertRaisesRegex(ValueError, "not a number"):
                run(HUMP, x, after, self.hump, "never")

    def test_rounding_toward_zero(self):
        self.assertEqual(toward_zero(Q(0)), 0)
        self.assertEqual(toward_zero(Q(-1, 2**1080)), 0)
        self.assertEqual(number(toward_zero(Q(-1, 3))), -number(toward_zero(Q(1, 3))))
        self.assertLess(Q(number(toward_zero(Q(1, 10)))), Q(1, 10))
        largest = Q(sys.float_info.max)
        self.assertEqual(number(toward_zero(largest + Q(2) ** 969)), sys.float_info.max)
        self.assertIsNone(toward_zero(largest + Q(2) ** 970))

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
            (least, _), (greatest, _) = extremes(motion)
            tiny = Q(1, 10**9)
            for start, end, c in motion:
                for i in range(9):
                    u = (end - start) * i / 8
                    p = c[0] + u * (c[1] + u * (c[2] + u * c[3]))
                    self.assertTrue(Q(number(least)) - tiny <= p <= Q(number(greatest)) + tiny)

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

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(cases(50)), repr(cases(50)))


if __name__ == "__main__":
    unittest.main()
