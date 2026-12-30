"""tests/checks/check_axes.py accepts a joint that arrives and refuses the answers of tests/attacks/axes, which leave one out."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_axes
import motion


class Ramp:
    """From rest at `start` over the distance `d`: jerk j, -j, j for r, 2r and r. `share` of the way is really gone."""

    def __init__(self, start, target, share=1.0, duration=None):
        self.start, self.target = start, target
        self.way = (target - start) * share
        self.duration = 4.0 if duration is None else duration

    def sample(self, t):
        if t >= self.duration:
            return motion.State(self.target, 0.0, 0.0)
        # Of a distance of 2 with r = 1 and j = 1, mirrored in its middle.
        back = t > 2
        s = 4 - t if back else t
        if s <= 1:
            p, v, a = s**3 / 6, s * s / 2, s
        else:
            p, v, a = 1 / 6 + (s - 1) / 2 + (s - 1) ** 2 / 2 - (s - 1) ** 3 / 6, 1 - (2 - s) ** 2 / 2, 2 - s
        k = self.way / 2
        return motion.State(self.start + (k * (2 - p) if back else k * p), k * v, -k * a if back else k * a)


def move(*ways):
    return dict(start=[0.0] * len(ways), target=list(ways), line=False, v_max=[1e13] * len(ways),
                a_max=[1e13] * len(ways), j_max=[1e13] * len(ways))


class AxesChecker(unittest.TestCase):
    def test_accepts_joints_that_arrive(self):
        for ways in ((1.0,), (1e-8,), (0.02, 6e12), (1.0, 0.0), (-5e-9, 1.0)):
            planned = [Ramp(0.0, d, duration=0.0 if d == 0 else None) for d in ways]
            self.assertEqual(check_axes.problems(move(*ways), planned), [])

    def test_refuses_a_joint_without_phases(self):
        for ways in ((1.0, 5e-9), (6e12, 0.02), (1.0, 1e-300)):
            found = check_axes.problems(move(*ways), [Ramp(0.0, ways[0]), Ramp(0.0, ways[1], duration=0.0)])
            self.assertIn(f"joint 1 does not arrive at {ways[1]} by itself", found)

    def test_refuses_a_joint_that_stands_still_or_stops_short(self):
        for share in (0.0, 0.99, 1 - 1e-12):
            found = check_axes.problems(move(6e12, 0.02), [Ramp(0.0, 6e12), Ramp(0.0, 0.02, share)])
            self.assertEqual(found, ["joint 1 does not arrive at 0.02 by itself"])

    def test_a_distance_below_the_least_jerk_may_be_left_out(self):
        d = 2.0**-1040
        self.assertFalse(check_axes.missed(Ramp(0.0, d, duration=0.0), 0.0, d, 1.0))

    def test_refuses_a_time_that_is_not_the_least(self):
        for line in (False, True):
            two = dict(start=[0.0] * 2, target=[2.0] * 2, line=line, v_max=[1.0] * 2, a_max=[1.0] * 2, j_max=[1.0] * 2)
            for time, late in ((4.0, False), (4.0 * (1 + 2.0**-39), False), (4.0 * (1 + 2.0**-36), True), (8.0, True)):
                with self.subTest(line=line, time=time):
                    self.assertEqual(check_axes.late(two, [Ramp(0.0, 2.0, duration=time)] * 2), late)

    def test_tries_the_moves_of_the_attacks(self):
        tried = [m["target"] for m in check_axes.short_moves()]
        self.assertIn([1e-8], tried)
        self.assertIn([0.02, 6e12], tried)


if __name__ == "__main__":
    unittest.main()
