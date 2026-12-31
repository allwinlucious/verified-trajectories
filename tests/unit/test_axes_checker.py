"""tests/checks/check_axes.py accepts a joint that arrives and refuses the answers of tests/attacks/axes, which leave one out."""
import math
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_axes
import motion


class Ramp:
    """From rest at `start` over the distance `d`: jerk j, -j, j for r, 2r and r. `share` of the way is really gone."""

    def __init__(self, start, target, share=1.0, duration=None):
        self.start, self.target = start, target
        self.way = (target - start) * share
        self.duration = 4.0 if duration is None else duration
        self.phases(1.0 if self.duration else 0.0, abs(self.way) / 2)

    def phases(self, r, jerk):
        self._raw = SimpleNamespace(words=[0] * 6 + [struct.unpack("Q", struct.pack("d", x))[0] for x in (jerk, 0.0, r, 0.0, 0.0, r, 0.0)])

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


class Slow(Ramp):
    """The same way in `factor` times the time, so with less of each limit."""

    def __init__(self, start, target, factor):
        super().__init__(start, target)
        self.factor, self.duration = factor, 4.0 * factor
        self.phases(factor, abs(self.way) / 2 / factor**3)

    def sample(self, t):
        x = Ramp(self.start, self.target).sample(t / self.factor)
        return motion.State(x.p, x.v / self.factor, x.a / self.factor**2)


def move(*ways, line=False):
    """Limits under which each joint needs the 4 s of a `Ramp`."""
    most = [abs(d) / 2 or 1.0 for d in ways]
    return dict(start=[0.0] * len(ways), target=list(ways), line=line, v_max=most, a_max=most, j_max=most)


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

    def test_refuses_phases_past_a_limit_by_a_digit_that_no_sample_shows(self):
        limits = move(2.0, 2.0)
        for r, jerk, name in ((1.0, math.nextafter(1.0, 2), "jerk"), (1 + 2.0**-49, 1 - 2.0**-50, "acceleration"), (1 + 2.0**-50, 1 - 2.0**-50, "speed")):
            for line in (False, True):
                bad = Ramp(0.0, 2.0)
                bad.phases(r, jerk)
                self.assertEqual(check_axes.problems(dict(limits, line=line), [Ramp(0.0, 2.0), bad]), [f"joint 1 passes its {name} limit"])

    def test_refuses_a_time_that_is_not_the_least(self):
        """Each plan keeps every limit and arrives."""
        for line in (False, True):
            for ways in ((2.0,), (2.0, 2.0), (0.02, 6e12), (1.0, 0.0)):
                for factor in (2.0, 1 + 2.0**-36):
                    planned = [Slow(0.0, d, factor) if d else Ramp(0.0, d, duration=0.0) for d in ways]
                    self.assertEqual(check_axes.problems(move(*ways, line=line), planned), [f"{4 * factor} s is longer than the least time"])
        one = dict(move(2.0, 2.0), v_max=[2.0, 0.5])  # the second needs longer, and nothing but its speed limit would tell
        self.assertIn("4.0 s is shorter than the least time", check_axes.problems(one, [Ramp(0.0, 2.0)] * 2))

    def test_a_distance_below_the_least_jerk_may_be_left_out(self):
        d = 2.0**-1040
        self.assertFalse(check_axes.missed(Ramp(0.0, d, duration=0.0), 0.0, d, 1.0))

    def test_tries_the_moves_of_the_attacks(self):
        tried = [m["target"] for m in check_axes.short_moves()]
        self.assertIn([1e-8], tried)
        self.assertIn([0.02, 6e12], tried)


if __name__ == "__main__":
    unittest.main()
