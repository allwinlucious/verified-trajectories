"""The checker of the general solver's tolerance at a jump of T* ("Near a jump of T*"), against made-up rows."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import TOO_LONG, pjgeneral_bounds, pjgeneral_edges, pjgeneral_jumps, pjgeneral_nearby  # noqa: E402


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

    def test_a_slightly_other_motion_away_from_a_jump_is_refused(self):
        r, big = 2.**-8, 2.**29
        for case, fields in (((2.**-20, 0., 0., 0., 0., big, big, 1.), (1, r, r, 0, 0, 0)),    # e = d/8
                             ((2.**-21, 0., 0., 0., 0., big, big, 1.), (-1, r, r, 0, 0, 0)),   # e = -d/4
                             ((2.**-21, 0., 0., 0., 0., big, big, 1.), (1, 0, 0, 0, 0, 4*r)),  # stands still
                             ((2.**-1017, 0., 0., 0., 0., big, 1., 1e-6), (1, 0, 0, 0, 0, 0))):
            with self.assertRaisesRegex(ValueError, "without a jump"):
                row(case, *fields)

    def test_the_tolerance_is_a_rounding_error_of_the_move(self):
        case, fields = ramp(100, -1)
        self.assertEqual(row(case, *fields)[0], 100)
        for v in (16., 5e8):  # however high the limit
            with self.assertRaisesRegex(ValueError, "within the tolerance"):
                row((case[0]*(1 - 1e-13), *case[1:5], v, *case[6:]), *fields)

    def test_the_row_arrives_at_the_same_e(self):
        case, fields = ramp(100, -1)
        case = *case[:5], 5e8, *case[6:]
        self.assertEqual(row(case, *fields)[0], 100)
        # The same time and end state by a bend of the acceleration, 3e-9 off.
        sign, p, z, h, k, c = fields
        with self.assertRaises(ValueError):
            row(case, sign, p - 2.**-24, z + 2.**-24, h, k, c)

    def test_the_level_must_fall(self):
        # From rest the least time is only steep at the direct motion.
        self.assertFalse(list(pjgeneral_jumps(tuple(map(Q, (1., 0., 0., 1., 0., 4., 4., 4.))))))
        self.assertEqual([way for way, _ in pjgeneral_jumps(tuple(map(Q, self.past)))], [1])

    def test_a_jump_at_a_later_level_does_not_count(self):
        """Read from this side the levels start later than the direct motion. T* jumps there too, from 0.53 s to 1.61 s,
        but the spec's tolerance is only for the first level."""
        case = 21.269531249999993, 59.875, -120., 32., 0., 61.875, 128., 256.
        exact = tuple(map(Q, case))
        self.assertGreater(pjgeneral_bounds(exact)[0], 1.6)
        self.assertLess(pjgeneral_bounds((Q(21.26953125) + Q(1, 2**60), *exact[1:]))[1], 0.54)
        self.assertEqual([way for way, e in pjgeneral_jumps(exact) if abs(e - exact[0]) < 1e-9], [])
        with self.assertRaisesRegex(ValueError, "without a jump"):
            row(case, 1, 8., 2.4158453015843038e-13, 7.3711162983851343e-27, 0, 0)

    def test_the_edges_are_displacements_of_real_motions(self):
        self.assertLess(min(abs(e - Q(self.at[0])) for e in pjgeneral_edges(tuple(map(Q, self.at)))), Q(1, 2**1000))


if __name__ == "__main__":
    unittest.main()
