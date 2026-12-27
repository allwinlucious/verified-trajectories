"""The checker of rattle/unlimited accepts right answers and refuses wrong ones."""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_unlimited import INSTEAD, INVALID, OPEN, RANGE, STUCK, TOO_LONG, WITHOUT, against, cases, check_line, versus  # noqa: E402

INF = math.inf
C = repr(INSTEAD)


def move(d, *limits, u=0.0, b=0.0, w=0.0, f=0.0, start=0.0):
    return "anyposition", (start, start + d, u, b, w, f, *limits)


def turn(u, w, *limits, b=0.0, f=0.0):
    return "anyvelocity", (u, b, w, f, *limits)


def answer(case, text):
    return check_line(*case, text.split())


class Checker(unittest.TestCase):
    def wrong(self, case, text, why):
        with self.assertRaisesRegex((AssertionError, ValueError), why):
            answer(case, text)

    def test_right_answers(self):
        # Up for 1 s and down for 1 s covers 1 m at 1 m/s^2.
        self.assertEqual(answer(move(1.0, INF, 1.0, INF), f"ok rate 0 1.0 0.0 1.0 {C}"), "ok")
        self.assertEqual(answer(move(-1.0, INF, 1.0, INF), f"ok rate 1 1.0 0.0 1.0 {C}"), "ok")
        self.assertEqual(answer(move(2.0, 1.0, 1.0, INF), "ok rate 0 1.0 1.0 1.0 1.0"), "ok")
        self.assertEqual(answer(turn(0.0, 1.0, INF, 1.0), f"ok rate 0 1.0 0.0 1.0 {C}"), "ok")
        # 1 s of each jerk phase covers 2 m at 1 m/s^3; without limits on speed and acceleration.
        self.assertEqual(answer(move(2.0, INF, INF, 1.0), f"ok jerk 1 1.0 1.0 0.0 0.0 0.0 {C} {C}"), "ok")
        self.assertEqual(answer(move(0.0, 0.0, INF, INF), "ok still"), "still")

    def test_wrong_motions(self):
        self.wrong(move(1.0, INF, 1.0, INF), f"ok rate 0 0.5 1.5 0.5 {C}", "float optimality")   # as if there were a speed limit
        self.wrong(move(1.0, INF, 1.0, INF), f"ok rate 0 0.9 0.0 0.9 {C}", "another target")
        self.wrong(move(1.0, INF, 1.0, INF), f"ok rate 0 0.9 0.1 1.0 {C}", "misses its target")
        self.wrong(move(1.0, INF, 1.0, INF), "ok rate 0 1.0 0.0 1.0 1.0", "not the limit that stands")
        self.wrong(move(1.0, INF, 1.0, INF), "ok still", "expected ok")
        self.wrong(move(2.0, INF, INF, 1.0), f"ok jerk 1 1.0 1.0 0.0 0.0 0.0 {C} 1.0", "not the limits that stand")
        self.wrong(move(2.0, INF, INF, 1.0), f"ok jerk 1 0.5 0.5 3.0 3.0 0.0 {C} {C}", "least time|misses")
        self.wrong(move(1e-12, INF, INF, 9e8), f"ok jerk 1 0.0 0.0 0.0 0.0 0.0 {C} {C}", "misses its target|least time")
        self.wrong(move(2.0, INF, INF, 1.0), f"ok rate 0 1.0 0.0 1.0 {C}", "not the row of this kind")

    def test_wrong_errors(self):
        self.wrong(move(1.0, INF, 1.0, INF), RANGE, "refused for its range")                     # refuses what it can do
        self.wrong(move(1.0, INF, INF, 1.0), RANGE, "refused for its range")
        self.wrong(move(1.0, INF, 1.0, INF), STUCK, "expected ok")
        self.wrong(move(1.0, INF, 1.0, INF), OPEN, "expected ok")
        self.wrong(move(1.0, INF, 1.0, INF), TOO_LONG, "expected ok")
        self.wrong(move(1.0, 1.0, 1.0, 1.0), INVALID, "expected ok")
        self.wrong(move(1.0, 0.0, 1.0, 1.0), INVALID, f"expected {STUCK}")
        self.wrong(move(1.0, 1.0, 0.0, 1.0, u=0.5, w=0.5), STUCK, "expected steady")
        self.wrong(move(1.0, 1.0, 0.0, 1.0, u=0.5, w=0.5), "ok steady 2.1", "not the time that the line takes")
        self.wrong(move(-1.0, 1.0, 0.0, 1.0, u=0.5, w=0.5), "ok steady 2.0", f"expected {STUCK}")
        self.wrong(turn(0.0, 1.0, 1.0, INF), "ok still", f"expected {WITHOUT}")

    def test_the_order_of_the_table(self):
        for case, status in (
                (move(math.nan, 1.0, 1.0, INF), INVALID), (turn(math.nan, 0.0, 1.0, INF), INVALID),      # before WithoutJerk
                (move(0.0, 0.0, 1.0, 1.0, u=1.0, w=1.0), STUCK), (move(0.0, 1.0, 0.0, 1.0, b=1.0, f=1.0), STUCK),  # before InvalidInput
                (move(0.0, INF, 1e-7, INF, u=1.0, w=1.0), RANGE), (move(1.0, 1e-7, 0.0, 1.0), STUCK),
                (move(0.0, 1.0, INF, 1.0, b=2e9), INVALID), (move(1.0, 1e9, 1e9, 1.0, b=1e6), INVALID),  # settled past v
                (move(0.0, 1.0, 1.0, 0.0, b=1.0, f=1.0), "ok still"), (move(0.5, 1.0, 1.0, 0.0, b=1.0, w=1.0, f=1.0), "ok steady 1.0"),
                (move(1.0, INF, 0.0, 1.0, u=1e-7, w=1e-7), RANGE), (move(7001.0, INF, 0.0, INF, u=1.0, w=1.0), TOO_LONG)):
            answer(case, status)
            for other in (INVALID, STUCK, OPEN, RANGE, TOO_LONG, WITHOUT, "ok still"):
                if other != status:
                    self.wrong(case, other, "expected|refused for its range")

    def test_a_refusal_has_to_fail_the_check(self):
        self.wrong(move(1e8, INF, 1.0, INF), RANGE, f"the answer is {TOO_LONG}")                  # 7000 m/s at most in 7000 s
        self.wrong(turn(0.0, 1e8, INF, 1.0), RANGE, f"the answer is {TOO_LONG}")
        for case in (move(5.0, 1.0, INF, 5e8), move(250.0, 10.0, INF, 1e8), move(2500.0, 1.0, INF, 1e6)):
            self.wrong(case, RANGE, "the answer is ok")
        self.wrong(move(1e4, 1.0, INF, 1e6), RANGE, f"the answer is {TOO_LONG}")

    def test_right_errors(self):
        for case, status in (
                (move(1.0, INF, INF, INF), OPEN), (move(1.0, 1.0, 1.0, 1e9), RANGE), (move(1.0, 1.0, 1e9, INF), RANGE), (move(1.0, 1e-7, 1.0, 1.0), RANGE),
                (move(1e-300, 0.0, 1.0, 1.0), STUCK), (move(1.0, 1.0, 1.0, 0.0), STUCK), (move(1.0, -1.0, 1.0, 1.0), INVALID),
                (move(1.0, math.nan, 1.0, 1.0), INVALID), (move(1.0, INF, 1.0, INF, f=1.0), INVALID), (move(1e4, 1.0, INF, 1.0), TOO_LONG)):
            self.assertEqual(answer(case, status), status, case)
        # A limit that is not there, and a move whose speed passes 1e9.
        self.assertTrue(answer(move(1e17, INF, 9e8, INF), RANGE).startswith(RANGE))

    def test_cases_cover_the_table(self):
        met = {(kind, tuple("0" if x == 0 else "inf" if x == INF else "x" for x in x[6 if kind == "anyposition" else 4:])) for kind, x in cases()}
        self.assertEqual(len(met), 27 + 9)

    def test_ruckig(self):
        case = move(1e-12, INF, INF, 1.0, start=55.0)
        self.assertIn("misses", versus(*case, "ok jerk 1 1e-4 1e-4 0 0 0 1 1".split(), "0", "0", "54.9", "0", "0")[0])
        case = move(2.0, INF, INF, 1.0)
        row = "ok jerk 1 1.0 1.0 0 0 0 1 1".split()
        self.assertEqual(versus(*case, row, "0", "4.0", "2.0", "0", "0"), ("v=inf a=inf j=usual: the same duration to 1e-9", False))
        self.assertTrue(versus(*case, row, "0", "3.0", "2.0", "0", "0")[1])
        self.assertIn("misses", versus(*case, row, "0", "3.0", "2.0", "0", "0.1")[0])              # another acceleration at the end

    def test_ruckig_contradicts_an_error(self):
        case = move(2.0, INF, INF, 1.0)
        reached = "0", "4.0", "2.0", "0", "0"
        self.assertTrue(versus(*case, [STUCK], *reached)[1])
        self.assertTrue(versus(*case, [TOO_LONG], *reached)[1])
        self.assertFalse(versus(*case, [TOO_LONG], "0", "7000.1", "2.0", "0", "0")[1])
        self.assertFalse(versus(*case, [STUCK], "-100", "0")[1])
        # The target is one rounding step off the line of the constant acceleration; Ruckig ends on the line.
        beside = move(math.nextafter(1.5, 2), INF, INF, 0.0, u=1.0, b=1.0, w=2.0, f=1.0)
        self.assertFalse(versus(*beside, [STUCK], "0", "1.0", "1.5", "2.0", "1.0")[1])
        on_it = move(1.5, INF, INF, 0.0, u=1.0, b=1.0, w=2.0, f=1.0)
        self.assertTrue(versus(*on_it, [STUCK], "0", "1.0", "1.5000000000000002", "2.0", "1.0")[1])

    def test_the_comparison_can_fail(self):
        rows = {"cases": ["x0 anyposition 0 2 0 0 0 0 inf inf 1", "x1 anyposition 0 2 0 0 0 0 inf inf 1"],
                "answers": ["x0 ok jerk 1 1.0 1.0 0 0 0 1 1", "x1 ok jerk 1 1.0 1.0 0 0 0 1 1"]}
        right, error = "0 4.0 2.0 0 0", "-110 0 0 0 0"
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            def passes(*ruckig, answers=rows["answers"]):
                paths = [Path(folder, name) for name in ("cases", "answers", "ruckig")]
                for path, lines in zip(paths, (rows["cases"], answers, [f"x{i} {line}" for i, line in enumerate(ruckig)])):
                    path.write_text("\n".join(lines) + "\n")
                return against(*paths)
            self.assertTrue(passes(right, right))
            self.assertFalse(passes(error, error))                                 # nothing to compare
            self.assertFalse(passes("0 4.0 2.1 0 0", "0 4.0 2.1 0 0"))             # nothing that reaches the target
            self.assertFalse(passes(right, "0 3.0 2.0 0 0"))
            self.assertFalse(passes(right, right, answers=[rows["answers"][0], f"x1 {STUCK}"]))


if __name__ == "__main__":
    unittest.main()
