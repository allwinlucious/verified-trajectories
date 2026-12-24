"""The checker of the general solver's tolerance at a jump of T* ("Near a jump of T*"), against made-up rows."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import TOO_LONG, pjgeneral_bounds, pjgeneral_edges, pjgeneral_nearby  # noqa: E402


def row(case, *fields):
    """The checker's verdict on a row (sign, p, z, h, k, c): (T, lo, hi)."""
    return check.position_jerk_general_result(case, "ok", tuple(map(float, fields)))


def ramp(seconds, words=0):
    """A state that keeps its greatest acceleration all the way, and its row; the displacement is `words` words off."""
    a, j = 2.0**-10, 2.0**-19
    w, d = 1 + seconds*a, seconds*(1 + (1 + seconds*a))/2
    for _ in range(abs(words)):
        d = math.nextafter(d, math.copysign(math.inf, words))
    return (d, 1., a, w, a, 16., a, j), (1, a, -a, seconds*j, 0, 0)


class Jump(unittest.TestCase):
    at = -92.25, -10.75, 1.5, -13., 0., 13., 1.5, 0.5
    past = (at[0], math.nextafter(at[1], 0), *at[2:])  # a word further the least time is 77/3 s and not 9 s
    short = -1, 1.5, 0, 5.921189464667501e-16, 0, 8.289665250534501e-15  # sign p z h k c
    detour = 1, 1.5, 1.5, 4.166666666666665, 4.166666666666667, 0

    def test_the_short_motion_and_the_detour_are_both_answers(self):
        time, lo, hi = row(self.past, *self.short)
        self.assertAlmostEqual(float(time), 9, 12)
        self.assertLess(max(abs(time - lo), abs(time - hi)), Q(9, 2**51))
        time, lo, _ = row(self.past, *self.detour)
        self.assertAlmostEqual(float(time), 77/3, 12)
        self.assertGreater(pjgeneral_bounds(tuple(map(Q, self.past)))[0], 25)

    def test_the_target_itself_counts_not_only_e(self):
        with self.assertRaisesRegex(ValueError, "misses its target"):
            row((self.past[0] - 1e-9, *self.past[1:]), *self.short)
        with self.assertRaisesRegex(ValueError, "misses its target"):
            row((self.past[0], self.past[1] + 1e-9, *self.past[2:]), *self.short)

    def test_times_between_are_no_answers(self):
        case = tuple(map(Q, self.past))
        fields = -1, 1.5, 0, 0, 0, 0
        for time in (Q(8), 9 - Q(1, 10**6), Q(12), Q(20)):
            with self.assertRaisesRegex(ValueError, "no least motion"):
                pjgeneral_nearby(case, time, fields)
        # Not 2^-10 quicker than every motion for the target, whatever e says.
        with self.assertRaisesRegex(ValueError, "optimality"):
            pjgeneral_nearby(case, Q(77, 3)*(1 - Q(1, 2**11)), fields)

    def test_a_slower_or_quicker_motion_within_the_end_tolerance_is_refused(self):
        rest = 2., 0., 0., 0., 0., 1., 1., 1.
        row(rest, 1, 1, 1, 0, 0, 0)
        for x in (1 + 1e-14, 1 - 1e-14):  # the least motion for a displacement 4e-14 further or shorter
            with self.assertRaisesRegex(ValueError, "optimality|over limit"):
                row(rest, 1, min(x, 1), min(x, 1), 0, 0, max(0, x - 1))

    def test_past_the_longest_duration(self):
        case, fields = ramp(6900)
        self.assertEqual(row(case, *fields)[0], 6900)
        case, fields = ramp(6900, -1)
        self.assertGreater(pjgeneral_bounds(tuple(map(Q, case)))[0], 7000)
        self.assertEqual(row(case, *fields)[0], 6900)
        self.assertIsNone(check.position_jerk_general_result(case, TOO_LONG, (0.,)*6))
        for words in (0, -1):  # T*(e) over 7000 s is no answer either
            case, fields = ramp(7001, words)
            with self.assertRaises(ValueError):
                row(case, *fields)

    def test_a_short_motion_is_no_reason_to_refuse(self):
        with self.assertRaisesRegex(ValueError, "wrongly refused"):
            check.position_jerk_general_result(self.past, TOO_LONG, (0.,)*6)

    def test_no_time_only_from_the_target_itself(self):
        still = 0., .5, .5, .5, .5, 1., 1., 1.
        nothing = 1, .5, -.5, 0, 0, 0
        self.assertEqual(row(still, *nothing), (0, 0, 0))
        with self.assertRaisesRegex(ValueError, "misses its target"):
            row((1e-300, *still[1:]), *nothing)

    def test_the_edges_are_displacements_of_real_motions(self):
        self.assertLess(min(abs(e - Q(self.at[0])) for e in pjgeneral_edges(tuple(map(Q, self.at)))), Q(1, 2**1000))


if __name__ == "__main__":
    unittest.main()
