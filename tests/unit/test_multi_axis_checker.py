"""The checker of rattle/multi_axis accepts a correct answer and refuses a wrong one."""
import math
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_multi_axis import INVALID, TOO_LONG, U, cases, check_line

UNIT = (1.0, 1.0, 1.0, 1.0)


def answer(*profiles):
    return ["ok", str(len(profiles))] + [repr(x) for profile in profiles for x in profile]


def reached(profile):
    """The least binary64 distance that the profile does not pass."""
    r, h, c, k = map(Q, profile)
    end = k * r * (r + h) * (2 * r + h + c)
    d = float(end)
    return d if d >= end else math.nextafter(d, math.inf)


class Checker(unittest.TestCase):
    # The fastest move over 2 with all limits 1 has r = 1, h = 0, c = 0, k = 1.
    two = (2.0, 1.0, 1.0, 1.0)
    fastest = (1.0, 0.0, 0.0, 1.0)

    def test_accepts_the_fastest_move(self):
        for mode in ("together", "straight"):
            self.assertEqual(check_line(mode, [self.two, self.two], answer(self.fastest, self.fastest)), "ok")

    def test_refuses(self):
        r, h, c, k = self.fastest
        wrong = {
            "jerk limit": (r, h, c, 1.0000001),
            "against the distance": (r, h, c, -1.0),
            "misses the target": (r, h, c, 0.999999),
            "passes the target": (r, h, 0.000001, k),
            "not time-optimal": (1.0, 0.0, 1.0, 2.0 / 3.0),
        }
        for reason, profile in wrong.items():
            with self.subTest(reason), self.assertRaisesRegex(ValueError, reason):
                check_line("straight", [self.two], answer(profile))

    def test_refuses_an_axis_that_stands_still(self):
        short = (1e-8, 1.0, 1.0, 1.0)
        for mode in ("together", "straight"):
            with self.assertRaisesRegex(ValueError, "misses the target"):
                check_line(mode, [self.two, short], answer(self.fastest, (1.0, 0.0, 0.0, 0.0)))
            with self.assertRaisesRegex(ValueError, "misses the target"):
                check_line(mode, [short], answer((0.0, 0.0, 0.0, 0.0)))

    def test_refuses_different_times_and_durations(self):
        slower = (1.0, 0.0, 1.0, 2.0 / 3.0)
        with self.assertRaisesRegex(ValueError, "the times differ"):
            check_line("straight", [self.two, self.two], answer(self.fastest, slower))
        with self.assertRaisesRegex(ValueError, "no common duration"):
            check_line("together", [self.two, self.two], answer(self.fastest, slower))
        with self.assertRaisesRegex(ValueError, "incomplete answer"):
            check_line("together", [self.two, self.two], ["ok", "2"] + answer(self.fastest)[2:])

    def test_refuses_wrong_errors(self):
        for status in (INVALID, TOO_LONG):
            with self.assertRaises(ValueError):
                check_line("together", [UNIT], [status, "0"])
        with self.assertRaises(ValueError):
            check_line("together", [], ["ok", "0"])
        with self.assertRaises(ValueError):
            check_line("together", [(1.0, 0.0, 1.0, 1.0)], answer((0.0, 0.0, 0.0, 0.0)))

    def test_refuses_a_still_axis_that_is_not_at_rest(self):
        # The contract's rest is exactly (0, 0, 0, 0), all four with a plus sign.
        near = (0.0, 1.0, 1.0, 1.0)
        rest = (0.0, 0.0, 0.0, 0.0)
        self.assertEqual(check_line("together", [self.two, near], answer(self.fastest, rest)), "ok")
        for profile in ((0.0, 0.0, 0.0, 1.0), (0.0, -0.0, 0.0, 0.0)):
            with self.subTest(profile), self.assertRaisesRegex(ValueError, "no common duration"):
                check_line("together", [self.two, near], answer(self.fastest, profile))
        with self.assertRaisesRegex(ValueError, "misses the target"):
            check_line("together", [self.two, self.two], answer(self.fastest, rest))

    def test_refuses_times_that_differ_in_the_sign_of_zero(self):
        with self.assertRaisesRegex(ValueError, "the times differ"):
            check_line("straight", [self.two, self.two], answer(self.fastest, (1.0, -0.0, 0.0, 1.0)))

    def test_refuses_a_common_duration_over_7000(self):
        # Within the 7000 (1 + 2u) allowed to one axis, but the common duration T must be at most 7000 s.
        r, over = 0.001, 6999.996000000001
        self.assertTrue(7000 < 4 * Q(r) + Q(over) <= 7000 * (1 + 2 * U))
        profile = (r, 0.0, over, 999999.9999999997)
        axis = (reached(profile), 1.0, 1000.0, 1e6)
        self.assertEqual(check_line("straight", [axis], answer(profile)), "ok")
        with self.assertRaisesRegex(ValueError, "the common duration is longer than 7000 s"):
            check_line("together", [axis], answer(profile))

    def test_the_edge_of_each_tolerance(self):
        u = 2.0 ** -53
        edges = [
            ("acceleration limit", (reached((1 + 4 * u, 0.0, 0.0, 1.0)), 2.0, 1.0, 1.0), (1 + 4 * u, 0.0, 0.0, 1.0),
             (1 + 6 * u, 0.0, 0.0, 1.0)),
            ("velocity limit", (reached((1 + 2 * u, 0.0, 0.0, 1.0)), 1.0, 2.0, 1.0), (1 + 2 * u, 0.0, 0.0, 1.0),
             (1 + 4 * u, 0.0, 0.0, 1.0)),
            ("misses the target", self.two, (1.0, 0.0, 0.0, 1 - 16 * u), (1.0, 0.0, 0.0, 1 - 18 * u)),
            ("not time-optimal", self.two, (1.0, 0.0, 80 * u, 1 - 48 * u),
             (1.0, 0.0, 80 * u * (1 + 2 * u), 1 - 48 * u)),
        ]
        for reason, axis, good, bad in edges:
            for mode in ("together", "straight"):
                with self.subTest(reason, mode=mode):
                    self.assertEqual(check_line(mode, [axis], answer(good)), "ok")
                    with self.assertRaisesRegex(ValueError, reason):
                        check_line(mode, [axis], answer(bad))

    def test_refuses_wrong_duration_errors_on_a_line(self):
        late, near = (7001.0, 1.0, 1e3, 1e6), (6999.0, 1.0, 1e3, 1e6)
        self.assertEqual(check_line("straight", [late], [TOO_LONG, "0"]), TOO_LONG)
        for axes in ([near], [(0.0, 1.0, 1.0, 1.0)]):
            with self.assertRaisesRegex(ValueError, "refused a move"):
                check_line("straight", axes, [TOO_LONG, "0"])
        with self.assertRaisesRegex(ValueError, "answered a move"):
            check_line("straight", [late], answer(self.fastest))

    def test_the_closed_forms_are_the_seven_phases(self):
        # check_answer uses the end, the peaks and the duration in closed form; here they come from the phases.
        rng = random.Random(1)
        for _ in range(200):
            r, h, c, k = (Q(rng.randint(0, 9), rng.randint(1, 9)) for _ in range(4))
            x = v = a = total = top_a = top_v = Q(0)
            for t, jerk in ((r, k), (h, 0), (r, -k), (c, 0), (r, -k), (h, 0), (r, k)):
                x, v, a = x + v*t + a*t**2/2 + jerk*t**3/6, v + a*t + jerk*t**2/2, a + jerk*t
                total, top_a, top_v = total + t, max(top_a, abs(a)), max(top_v, v)
                self.assertGreaterEqual(v, 0)  # a and v are monotone in every phase: the ends are the extremes
            self.assertEqual((x, v, a), (k*r*(r+h)*(2*r+h+c), 0, 0))
            self.assertEqual((total, top_a, top_v), (4*r + 2*h + c, k*r, k*r*(r+h)))

    def run_check(self, case_text, result_text, *options):
        """The exit status of the program, run with these options of Python."""
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder, "cases"), Path(folder, "results")
            for file, text in zip(files, (case_text, result_text)):
                file.write_text(text)
            script = Path(__file__).resolve().parents[1] / "checks" / "check_multi_axis.py"
            return subprocess.run([sys.executable, *options, script, "check", *files], capture_output=True).returncode

    def test_program_refuses_a_bogus_answer_also_without_asserts(self):
        case = "a together 1 2.0 1.0 1.0 1.0\n"
        for options in ((), ("-O",)):
            with self.subTest(options):
                self.assertEqual(self.run_check(case, "a ok 1 1.0 0.0 0.0 1.0\n", *options), 0)
                self.assertEqual(self.run_check(case, "a ok 1 -999 -999 -999 1e300\n", *options), 1)

    def test_program_refuses_empty_input(self):
        self.assertEqual(self.run_check("", ""), 1)
        self.assertEqual(self.run_check("# only a comment\n", ""), 1)
        self.assertEqual(self.run_check("a together 1 2.0 1.0 1.0 1.0\n", ""), 1)

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(cases(50)), repr(cases(50)))


if __name__ == "__main__":
    unittest.main()
