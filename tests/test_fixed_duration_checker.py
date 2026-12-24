"""The checker of rattle/fixed_duration and rattle/moving_axes accepts right answers and refuses wrong ones."""
import contextlib
import io
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path
from unittest import mock

from check_fixed_duration import (IMPOSSIBLE, INVALID, TOO_LONG, against, check_line, common_duration, fixed_cases,
                                  furthest, moving_cases, reason, short, sign, to_float, valid_duration, valid_joint)

ONES = (1.0, 1.0, 1.0)
MOVE = (2.0, 0.0, 0.0, *ONES)                      # from rest to rest over 2: 4 s, at the speed limit
RAMPS = (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
PASS = (1.0, 1.0, 1.0, *ONES)                      # straight through at speed 1: 1 s, then not until much later
STILL = (0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
LAST = (7000.0, 1.0, 1.0, *ONES)                   # straight through in exactly 7000 s
ONCE = (49152.0, 8.0, 16.0, 16.0, 2.0**-8, 2.0**-19)       # possible at 4096 s, the time of its ramp, then not again
TINY = (0.0, 0.0, 7e-6, 999999999.0, 1e-6, 1e-6)   # a speed change below the tolerance of the end speed


def words(status, *numbers):
    return [status, *map(repr, numbers)]


class Checker(unittest.TestCase):
    def fixed(self, joint, t, *row, status="ok"):
        return check_line("fixed", (*joint, t), words(status, *(row or (0,) * 6)))

    def moving(self, joints, t, *rows):
        return check_line("moving", joints, words("ok", len(rows), t, *(x for row in rows for x in row)))

    def test_accepts_right_answers(self):
        self.assertEqual(self.fixed(MOVE, 4.0, *RAMPS), "ok")
        self.assertEqual(self.fixed(PASS, 1.0, *STILL), "ok")
        self.assertEqual(self.fixed(MOVE, 3.9, status=IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(self.fixed(PASS, 3.0, status=IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(self.fixed(MOVE, -1.0, status=INVALID), INVALID)
        self.assertEqual(self.moving([MOVE, MOVE], 4.0, RAMPS, RAMPS), "ok")
        self.assertEqual(self.moving([PASS], 1.0, STILL), "ok")
        self.assertEqual(self.moving([LAST], 7000.0, STILL), "ok")
        self.assertEqual(self.moving([ONCE], 4096.0, (0.0, 2048.0, 0.0, 0.0, 0.0, 2.0**-19)), "ok")
        late = (math.nextafter(7000.0, 9e9), *LAST[1:])
        self.assertEqual(check_line("moving", [late], words(TOO_LONG, 0)), TOO_LONG)

    def test_refuses_wrong_rows(self):
        wrong = {
            "jerk": (0.0, 1.0, 0.0, 1.0, 0.0, 0.999),
            "acceleration limit": (0.0, 1.0000001, 0.0, 0.9, 0.0, 1.0),
            "speed limit": (0.0, 0.9, 0.3, 0.9, 0.0, 1.0),
            "negative time": (-0.1, 1.0, 0.0, 1.0, 0.0, 1.0),
            "longer than the duration": (0.1, 1.0, 0.0, 1.0, 0.0, 1.0),
            "end speed": (0.0, 1.0, 0.0, 0.999, 0.0, 1.0),
            "misses the target": (0.0, 0.999, 0.0, 0.999, 0.0, 1.0),
            "nonfinite number": (math.nan, 1.0, 0.0, 1.0, 0.0, 1.0),
        }
        for why, row in wrong.items():
            with self.subTest(why), self.assertRaisesRegex(AssertionError, why):
                self.fixed(MOVE, 4.0, *row)

    def test_refuses_wrong_statuses(self):
        for joint, t in ((MOVE, 4.0), (MOVE, 5.0), (PASS, 1.0), (PASS, 9.0)):
            with self.subTest(joint=joint, t=t), self.assertRaisesRegex(AssertionError, "refused a duration"):
                self.fixed(joint, t, status=IMPOSSIBLE)
            with self.assertRaisesRegex(AssertionError, "the input is valid"):
                self.fixed(joint, t, status=INVALID)
        with self.assertRaisesRegex(AssertionError, "the input is invalid"):
            self.fixed(MOVE, 7001.0, *RAMPS)
        for joint, t, status in ((MOVE, 3.0, IMPOSSIBLE), (MOVE, -1.0, INVALID)):
            with self.subTest(status), self.assertRaisesRegex(AssertionError, "malformed"):
                self.fixed(joint, t, 0, 0, 0, 0, 0, 1, status=status)

    def test_refuses_standing_still_when_the_ramp_does_not_fit(self):
        # The end speed 0 is within the tolerance of 7e-6, but no motion changes the speed by 7e-6 so quickly.
        still = (0.0, 0.0, 0.0, 0.0, 0.0, 1e-6)
        self.assertLess(7e-6, 999999999.0 / 2**47)
        for t in (0.0, 1e-3, 5.0):
            with self.subTest(t=t):
                with self.assertRaisesRegex(AssertionError, "too short for the speed change"):
                    self.fixed(TINY, t, *still)
                with self.assertRaisesRegex(AssertionError, "too short for the speed change"):
                    self.moving([TINY], t, still)
                self.assertEqual(self.fixed(TINY, t, status=IMPOSSIBLE), IMPOSSIBLE)

    def test_the_tolerance_is_a_share_of_the_move(self):
        # The limit of the speed is far beyond reach, and 2^-46 of it for the time t is more than the whole move.
        still, t = (0.0, 0.0, 0.0, 0.0, 0.0, 1e-6), 0.0704
        move = (1e-6, 0.0, 0.0, 999999999.0, 1e-6, 1e-6)
        self.assertLess(1e-6, 999999999.0 * t / 2**46)
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            self.fixed(move, t, *still)
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            self.moving([move], t, still)
        self.assertEqual(self.fixed(move, t, status=IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(self.fixed(move, 3.17, status=IMPOSSIBLE), IMPOSSIBLE)
        with self.assertRaisesRegex(AssertionError, "refused a duration"):
            self.fixed(move, 3.18, status=IMPOSSIBLE)
        # A hop of 2e-27 at the last moment: 2^-46 of its own speed for the time t is more than the whole move of 9e-26.
        hop = (6999.0, 1e-12, 0.0, 1e-12, 0.0, 999999999.0)
        self.assertLess(9e-26, 1e-15 * 7000 / 2**46)
        with self.assertRaisesRegex(AssertionError, "faster than four times|misses the target"):
            self.fixed((9e-26, 0.0, 0.0, 1.0, 1.0, 999999999.0), 7000.0, *hop)
        # An end speed that is missed by a share of the limit.
        slow = (0.0, 0.0, 7e-6, 999999999.0, 1.0, 1.0)
        with self.assertRaisesRegex(AssertionError, "end speed"):
            self.fixed(slow, 1.0, *still[:5], 1.0)

    def test_accepts_a_refusal_just_below_the_shortest_ramp(self):
        t, j = 1 + 2.0**-51, 1 - 2.0**-52           # the ramp takes 2e-47 more than t
        vf = (1 + 3 * 2.0**-52) / 4
        self.assertEqual(4 * Q(vf) - Q(t)**2 * Q(j), Q(1, 2**154))
        self.assertEqual(self.fixed((vf / 2 * t, 0.0, vf, 2.0, 1.0, j), t, status=IMPOSSIBLE), IMPOSSIBLE)

    def test_refuses_wrong_common_durations(self):
        waits = (0.5, 1.0, 0.0, 1.0, 0.0, 1.0)
        with self.assertRaisesRegex(AssertionError, "a common duration is earlier"):
            self.moving([MOVE], 4.5, waits)
        with self.assertRaisesRegex(AssertionError, "joint 1: "):
            self.moving([MOVE, PASS], 4.0, RAMPS, STILL)
        with self.assertRaisesRegex(AssertionError, "incomplete answer"):
            self.moving([MOVE, MOVE], 4.0, RAMPS)
        with self.assertRaisesRegex(AssertionError, "there is a common duration"):
            check_line("moving", [MOVE], words(TOO_LONG, 0))
        with self.assertRaisesRegex(AssertionError, "the input is invalid"):
            self.moving([], 0.0)

    def test_refuses_an_answer_one_number_late(self):
        t = math.nextafter(4.0, math.inf)
        with self.assertRaisesRegex(AssertionError, "a common duration is earlier"):
            self.moving([MOVE], t, (t - 4.0, *RAMPS[1:]))

    def test_refuses_too_long_for_a_single_possible_duration(self):
        for joint in (LAST, ONCE):                   # at 7000 s, and at 4096 s
            with self.subTest(joint=joint), self.assertRaisesRegex(AssertionError, "there is a common duration"):
                check_line("moving", [joint], words(TOO_LONG, 0))

    def test_finds_single_common_durations(self):
        long, near = (1.75, 1.0, 1.0, *ONES), (0.25, 0.0, 0.0, *ONES)     # up to 2 s, then a gap; and from 2 s on
        for joints, t in (([ONCE], 4096), ([(0.75, 0.5, 1.0, 1.0, 1.0, 2.0)], 1), ([long, near], 2), ([LAST], 7000)):
            with self.subTest(joints=joints):
                self.assertEqual([reason(joint, t) for joint in joints], [None] * len(joints))
                self.assertLess(abs(common_duration(joints) - t), Q(1, 10**12))
                self.assertIsNone(common_duration(joints, math.nextafter(t, 0.0)))
                self.assertIsNotNone(common_duration(joints, t))

    def test_an_irrational_duration_is_never_taken_for_a_gap(self):
        turn = (0.0, -0.5, 0.5, 1.0, 2.0, 2.0)      # possible from sqrt 2 on
        self.assertIsNone(common_duration([turn], math.nextafter(math.sqrt(2), 0.0)))
        self.assertIsNotNone(common_duration([turn], math.nextafter(math.sqrt(2), 2.0)))
        # Everything but sqrt 2 is blocked: no fraction is a common duration, and there is no proof that none exists.
        with mock.patch("check_fixed_duration.blocked_sets", lambda _: (lambda t: t * t < 2, lambda t: t * t > 2)):
            self.assertLess(abs(common_duration([turn])**2 - 2), Q(1, 10**99))

    def test_blocked_durations(self):
        self.assertEqual([reason(PASS, t) for t in (0.5, 1, 3, 8)], ["far", None, "near", None])
        both = common_duration([PASS, MOVE])
        self.assertTrue(both > 4 and reason(PASS, both) is None and reason(PASS, both * Q(999, 1000)) == "near")
        self.assertIsNone(common_duration([PASS, MOVE], 3))

    def test_signs_are_exact(self):
        self.assertEqual(sign(0, 1, 8, -2, 2), 0)                              # sqrt 8 = 2 sqrt 2
        self.assertEqual(sign(-5, 1, 4, 1, 9), 0)
        self.assertEqual(sign(Q(-1, 10**99), 1, 8, -2, 2), -1)
        self.assertEqual(sign(Q(1, 10**99), -1, 8, 2, 2), 1)
        for p in range(-4, 5):
            for q in (-2, 0, 1):
                for r in (-1, 0, 3):
                    about = p + q * math.sqrt(2) + r * math.sqrt(3)
                    self.assertEqual(sign(p, q, 2, r, 3), (about > 0) - (about < 0), (p, q, r))

    def test_the_furthest_end_is_that_of_the_highest_peak(self):
        def ramp(w, a, j):
            return 2 * math.sqrt(w / j) if j * w <= a * a else w / a + a / j

        compared = 0
        for _, v0, vf, v, a, j, t in fixed_cases(900):
            joint = (0.0, v0, vf, v, a, j)
            if not (valid_joint(joint) and valid_duration(t)) or short(tuple(map(Q, joint)), Q(t)):
                continue
            low, high = max(v0, vf), v
            for _ in range(100):
                mid = (low + high) / 2
                low, high = (mid, high) if ramp(mid - v0, a, j) + ramp(mid - vf, a, j) <= t else (low, mid)
            end = low * t - ((low - v0) * ramp(low - v0, a, j) + (low - vf) * ramp(low - vf, a, j)) / 2
            self.assertLessEqual(abs(to_float(*furthest(tuple(map(Q, joint)), Q(t))) - end), 1e-7 * v * t)
            compared += 1
        self.assertGreater(compared, 500)

    def test_the_comparison_with_ruckig_needs_every_result(self):
        def compare(answers, ruckig, cases="m0 moving 1 8000.0 1.0 1.0 1.0 1.0 1.0\n"):
            with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
                paths = [Path(folder) / name for name in ("cases", "answers", "ruckig")]
                for path, text in zip(paths, (cases, answers, ruckig)):
                    path.write_text(text)
                return against(*paths)

        self.assertTrue(compare("m0 ErrorTrajectoryDuration 0\n", "m0 0 8000 8000 1 0\n"))
        self.assertTrue(compare("m0 ErrorTrajectoryDuration 0\n", "m0 -1 nan nan nan nan\n"))
        wrong = {
            "no duration": ("m0 ErrorTrajectoryDuration 0\n", "m0 0 nan 8000 1 0\n"),
            "no end": ("m0 ErrorTrajectoryDuration 0\n", "m0 0 8000 nan 1 0\n"),
            "no result of Ruckig": ("m0 ErrorTrajectoryDuration 0\n", ""),
            "no answer": ("", "m0 0 8000 8000 1 0\n"),
            "another case": ("m0 ErrorTrajectoryDuration 0\n", "m0 0 8000 8000 1 0\nm1 0 8000 8000 1 0\n"),
            "invalid": ("m0 ErrorInvalidInput 0\n", "m0 0 8000 8000 1 0\n"),
            "possible": ("m0 ErrorTrajectoryDuration 0\n", "m0 0 7000 8000 1 0\n"),
        }
        for why, (answers, ruckig) in wrong.items():
            with self.subTest(why):
                self.assertFalse(compare(answers, ruckig))

    def test_a_wrong_answer_fails_under_every_option_of_python(self):
        script = Path(__file__).with_name("check_fixed_duration.py")
        with tempfile.TemporaryDirectory() as folder:
            cases, results = Path(folder) / "cases", Path(folder) / "results"
            cases.write_text("f0 fixed 2.0 0.0 0.0 1.0 1.0 1.0 4.0\n")
            for answer, options, expected in (("0 1 0 1 0 1", (), 0), ("0 1 0 1 0 2", (), 1),
                                              ("0 1 0 1 0 1", ("-O",), 1), ("0 1 0 1 0 2", ("-O",), 1)):
                results.write_text(f"f0 ok {answer}\n")
                with self.subTest(answer=answer, options=options):
                    run = subprocess.run([sys.executable, *options, script, "check", cases, results], capture_output=True)
                    self.assertEqual(run.returncode, expected, run.stdout)

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(fixed_cases(200)), repr(fixed_cases(200)))
        self.assertEqual(repr(moving_cases(50)), repr(moving_cases(50)))


if __name__ == "__main__":
    unittest.main()
