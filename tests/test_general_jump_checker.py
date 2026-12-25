"""The checker of the general solver's tolerance at a jump of T* ("Near a jump of T*"), against made-up rows."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import TOO_LONG, pjgeneral_bounds, pjgeneral_edges, pjgeneral_jumps, pjgeneral_last, pjgeneral_nearby  # noqa: E402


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
    short = -1, 1.5, 0, 5.921189464667501e-16, 0, 1.1842378929335002e-15  # sign p z h k c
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
            with self.assertRaisesRegex(ValueError, "optimality bound of the short motion"):
                pjgeneral_nearby(case, time, fields)
        # Not 2^-10 quicker than every motion for the target, whatever e says.
        with self.assertRaisesRegex(ValueError, "optimality"):
            pjgeneral_nearby(case, Q(77, 3)*(1 - Q(1, 2**11)), fields)

    def test_the_second_nearest_end_counts_too(self):
        # A single ramp ends between two neighbouring numbers, so it is the last motion from either side. The row ends at
        # one of them, past which the least time jumps from 0.06 s to 3.04 s. Past the other it does not.
        p0, pf = Q(-2.756522059108763), Q(-2.7441918342284906)
        case = pf - p0, *map(Q, (0.20722710834848745, -0.1607292111016861, 0.19930788851944053, -0.09997719561618307,
                                 0.26842578981264364, 0.33475922897110444, 1.0))
        fields = (1, -0.09997719561618307, 0.09997719561618307, 0.0, 2.0816681711721685e-17, 0.0)
        size, time = abs(p0) + abs(pf), check.pjgeneral_replay(case, tuple(map(Q, fields)))[0]
        self.assertLess(pjgeneral_nearby(case, time, fields, size)[1], 0.07)
        for other in (time*(1 + Q(1, 2**20)), time*(1 - Q(1, 2**20)), Q(3)):
            with self.assertRaises(ValueError):
                pjgeneral_nearby(case, other, fields, size)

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

    def test_wrong_answers_of_the_second_review(self):
        # From p0 = 2^35 to the number below it, at the speed 1e-100 both times: the answer for a step forwards.
        case = tuple(map(Q, (-2.**-18, 1e-100, 0., 1e-100, 0., 2.**29, 1., 2.**-19)))
        switch = (2.**-21/2*2.**-38)**(1/3)
        for case, time, fields, size in (
                (case, Q(2), (1, switch, switch, 0, 0, 0), Q(2.**36)),
                (tuple(map(Q, (-2.**-1018, 2.**-1022, 0., 2.**-1022, 0., 9.99e8, 1., 1e-6))), Q(0), (1, 0, 0, 0, 0, 0), Q(2.**-964))):
            with self.assertRaisesRegex(ValueError, "than a rounding error"):
                pjgeneral_nearby(case, time, fields, size)

    def test_the_tolerance_is_a_rounding_error_of_the_move(self):
        case, fields = ramp(100, -1)
        self.assertEqual(row(case, *fields)[0], 100)
        for v in (16., 5e8):  # however high the limit
            with self.assertRaisesRegex(ValueError, "than a rounding error"):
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

    def test_the_motion_that_ends_a_pause(self):
        """Read from this side the levels start later than the direct motion: one more motion with one ramp each way ends a
        pause in the feasible durations. T* jumps there too, from 0.53 s to 1.61 s."""
        case = 21.26953125, 59.875, -120., 32., 0., 61.875, 128., 256.
        rest, short = case[1:], (1, 8., 0, 0, 0, 0)
        exact = tuple(map(Q, case))
        self.assertGreater(pjgeneral_bounds((exact[0] - Q(1, 2**60), *exact[1:]))[0], 1.6)
        self.assertLess(pjgeneral_bounds((exact[0] + Q(1, 2**60), *exact[1:]))[1], 0.54)
        self.assertEqual([way for way, e in pjgeneral_jumps(exact) if e == exact[0]], [-1])
        steps = [case[0] - n*2.**-48 for n in range(11)]  # 2^-49 of the target is 10.6 of its steps
        for d in steps:
            self.assertEqual(row((d, *rest), *short)[0], Q(17, 32))
        detour = -1, 128., 103.97668527469696, 68.462117818073352, 0, 0
        self.assertGreater(row((steps[10], *rest), *detour)[0], 1.6)  # right too, though `plan` never gives it
        for d in (case[0] - 11*2.**-48, case[0]*(1 - 2.**-48), case[0] - 1e-12):
            with self.assertRaisesRegex(ValueError, "than a rounding error"):
                row((d, *rest), *short)

    def test_the_last_motion_before_a_pause(self):
        """The third motion with one ramp each way: down from a0 to a level above 0 and up to af. It is found from the other
        side as the last one before a pause: 1 s, and 24.86 s for the next number."""
        case = 10.375, 10., 1., 10.75, 1., 100., 2., 1.
        exact = tuple(map(Q, case))
        self.assertIn((1, exact[0]), list(pjgeneral_jumps(exact)))
        self.assertEqual(pjgeneral_last(exact, 1, "paused"), (0, True))
        for d in (case[0], math.nextafter(case[0], 11), case[0]*(1 + 2.**-50)):
            self.assertEqual(row((d, *case[1:]), 1, 1., -.5, 0, 0, 0)[0], 1)
        self.assertGreater(pjgeneral_bounds((exact[0] + Q(1, 2**60), *exact[1:]))[0], 24.8)
        with self.assertRaisesRegex(ValueError, "than a rounding error"):
            row((case[0]*(1 + 2.**-47), *case[1:]), 1, 1., -.5, 0, 0, 0)

    def test_the_furthest_motion_of_a_duration(self):
        """Here T* jumps from 0.5 s to 3.04 s at a motion that keeps both of its ramps: the greatest displacement of a
        duration rises until then and falls after it."""
        case = -1/128, -31/128, 7/8, 25/128, 7/8, 1., 1.5, 1.
        fields = 1, 1., -.75, 0, 0, 0
        exact = tuple(map(Q, case))
        self.assertIn((1, exact[0]), [(way, round(e, 300)) for way, e in pjgeneral_jumps(exact)])
        for d in (case[0], math.nextafter(case[0], 1)):
            self.assertEqual(row((d, *case[1:]), *fields)[0], Q(1, 2))
        past = (math.nextafter(case[0], 1), *case[1:])
        self.assertGreater(pjgeneral_bounds(tuple(map(Q, past)))[0], 3)

    def test_the_turn_at_the_edge_of_the_levels(self):
        """The furthest motion of a duration can be the direct one itself, or the one after which the peak is no longer held.
        The area does not fall there yet, in the first order, and T* jumps all the same."""
        for state, short, long in (((-16., 0., 2., 2., 40., 4., 1.), 7, 11.8), ((-12., 0., 4.5, 3., 40., 4., 1.), 7, 11.6),
                                   ((-17.5, 0., 3., 3., 40., 8., 1.), 7, 15.4)):
            exact = Q(0), *map(Q, state)
            found = [(way, e) for way, e in pjgeneral_jumps(exact)
                     if short*.999 < pjgeneral_bounds((e - way*Q(1, 2**80), *exact[1:]))[1] < short*1.001
                     and pjgeneral_bounds((e + way*Q(1, 2**80), *exact[1:]))[0] > long]
            with self.subTest(state):
                self.assertEqual(len(found), 1)

    def test_the_edges_are_displacements_of_real_motions(self):
        self.assertLess(min(abs(e - Q(self.at[0])) for e in pjgeneral_edges(tuple(map(Q, self.at)))), Q(1, 2**1000))


if __name__ == "__main__":
    unittest.main()
