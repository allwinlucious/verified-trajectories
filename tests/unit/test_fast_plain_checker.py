"""The checker of the fast planner without a jerk limit refuses wrong answers, and those that were kept."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fast_plain
from check_fast_plain import Ramps, first, judged, kept, read_cases, request


class FastPlainChecker(unittest.TestCase):
    rest = request(0.0, 0.0, 1.0, 0.0, 2.0, 1.0)

    def test_right_answers(self):
        # One joint uses up what it may miss: 2^-47 m for each second at 2 m/s.
        half, less = 1 - 2.0**-47, 2.0**-46
        self.assertEqual(judged([self.rest], [Ramps(2 * half, half, half, 0.0, half)]), set())
        self.assertEqual(judged([request(1.0, 0.0, 0.0, 0.0, 2.0, 1.0)], [Ramps(2 * half, -half, half, 0.0, half)]), set())
        self.assertEqual(judged([request(0.0, 0.0, 8.0, 0.0, 2.0, 1.0)], [Ramps(6.0 - less, 2.0, 2.0, 2.0 - less, 2.0)]), set())
        # The motion to the target itself is no more than a 2^-39th longer. One that is 2^-37 longer is too long.
        self.assertEqual(judged([self.rest], [Ramps(2.0, 1.0, 1.0, 0.0, 1.0)]), set())
        slow = 1 + 2.0**-37 - 2.0**-18
        self.assertEqual(judged([self.rest], [Ramps(2.0 + 2.0**-36, slow, slow, 2.0**-17, slow)]), {"lasts"})
        self.assertEqual(judged([self.rest] * 2, [Ramps(2.0, 1.0, 1.0, 0.0, 1.0)] * 2), set())
        little = 1 - 2.0**-46
        self.assertIn("lands", judged([self.rest], [Ramps(2 * little, little, little, 0.0, little)]))

    def test_no_requests_is_no_pass(self):
        for count in ("0", "-1"):
            with patch.object(sys, "argv", ["", "no library", count]), patch("ctypes.CDLL"), self.assertRaisesRegex(SystemExit, "REQUESTS"):
                check_fast_plain.main()

    def test_silly_answers(self):
        self.assertEqual(judged([self.rest], [Ramps(0.0, 0.0, 0.0, 0.0, 0.0)]), {"lands"})
        self.assertEqual(judged([request(0.0, 0.0, 2.0, 0.0, 2.0, 1.0)], [Ramps(2.0, 1.0, 1.0, 0.0, 1.0)]), {"lands"})
        self.assertEqual(judged([request(0.0, 0.0, 1.0, 1.0, 2.0, 1.0)], [Ramps(1.0, 1.0, 1.0, 0.0, 0.0)]), {"lands"})
        self.assertEqual(judged([self.rest], [Ramps(2.5, 0.5, 0.5, 1.5, 0.5)]), {"lasts"})
        self.assertEqual(judged([self.rest], [Ramps(2 - 2**-52, 1.0, 1.0, 2**-51, 1.0)]), {"keeps", "lasts"})
        self.assertEqual(judged([self.rest], [Ramps(float("nan"), 1.0, 1.0, 0.0, 1.0)]), {"keeps"})
        self.assertIn("keeps", judged([self.rest], [Ramps(2.0, 1.0, 1.5, -1.0, 1.5)]))

    def test_first(self):
        time = lambda *joints: float(first(joints))
        near = lambda q, t: self.assertAlmostEqual(time(q), t)
        near(self.rest, 2)
        near(request(0.0, 0.0, -1.0, 0.0, 2.0, 1.0), 2)
        near(request(0.0, 0.0, 8.0, 0.0, 2.0, 1.0), 6)
        near(request(0.0, 0.0, -1.0, 0.0, 2.0, 1.0, .5), 2.5)
        near(request(0.0, 0.0, 1.0, 0.0, 2.0, 1.0, .5), 2)
        self.assertEqual(time(request(0.0, 1.0, 1.5, 2.0, 3.0, 1.0)), 1)
        # 2^-48 m and more short of the ramp from 1 to 2: that far beside the target it counts, a little further only a dip below 0 does.
        room = 1.5 * 2.0**-48 + .75 * 2.0**-49
        near(request(0.0, 1.0, 1.5 - room / 1.1, 2.0, 3.0, 1.0), 1)
        near(request(0.0, 1.0, 1.5 - room * 1.1, 2.0, 3.0, 1.0), 5)
        # Beside it a joint that needs 3 s: the first one can take that time neither, since until the dip it gets too far.
        slow = request(0.0, 0.0, 2.25, 0.0, 2.0, 1.0)
        near(slow, 3)
        self.assertAlmostEqual(time(slow, request(0.0, 1.0, 1.5 - 1e-6, 2.0, 3.0, 1.0)), 5, 5)
        self.assertAlmostEqual(time(slow, request(0.0, 1.0, 1.5, 2.0, 3.0, 1.0)), 5)
        self.assertAlmostEqual(float(first([self.rest], 2.5)), 2.5)

    def test_joints_that_arrive_together(self):
        far = request(0.0, 0.0, 2.25, 0.0, 2.0, 1.0)
        right = Ramps(3.0, 1.5, 1.5, 0.0, 1.5)
        peak = 1.5 - 1.25**.5
        self.assertEqual(judged([far, far], [right, right]), set())
        self.assertIn("lasts", judged([far, self.rest], [right, Ramps(2.0, 1.0, 1.0, 0.0, 1.0)]))
        self.assertEqual(judged([far, self.rest], [right, Ramps(3.0, peak, peak, 3 - 2 * peak, peak)]), set())
        self.assertIn("lasts", judged([self.rest], [Ramps(3.0, peak, peak, 3 - 2 * peak, peak)]))

    def test_kept_wrong_answers(self):
        cases = kept()
        self.assertEqual(len(cases), len(list(read_cases())))
        for clause, given, answer in cases:
            self.assertIn(clause, judged([request(*given)], [Ramps(*answer)]))

    def test_lost_wrong_answers_are_no_pass(self):
        lines = check_fast_plain.CASES.read_text().splitlines()
        for left in (["# none"], [x for x in lines if not x.startswith("keeps")] + ["lasts" + " 0" * 11] * 60, lines[:-1]):
            with patch.object(check_fast_plain, "CASES", SimpleNamespace(read_text=lambda: "\n".join(left), name="cases")), self.assertRaisesRegex(SystemExit, "belong there"):
                kept()


if __name__ == "__main__":
    unittest.main()
