"""The checker of the moving-state specs' tolerance at a jump of T* ("Near a jump of T*"), against made-up rows."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import general_case, pjgeneral_bounds  # noqa: E402


def row(case, *phases):
    """The checker's verdict on phases (d1, d2, d3, k) of position_state, with the reported end recomputed."""
    d, v0, vf, v_max, a_max = case
    d1, d2, d3, k = phases
    *_, reported = check.replay(0, Q(v0), Q(v_max), Q(a_max), ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
    return check.position_state_result(case, "ok", (*phases, *reported))


def velocity_row(case, *phases):
    """The same for velocity_state."""
    v0, a0, _, _, a_max, j_max = case
    d1, d2, d3, k = phases
    *_, reported = check.replay(Q(v0), Q(a0), Q(a_max), Q(j_max), ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
    return check.velocity_state_result(case, "ok", (*phases, *reported))


def jerk_row(case, sign, p, z, h, k, c):
    """The same for position_jerk_general, for a move without an acceleration at the ends."""
    case = general_case(case)
    _, *bounds = check.position_jerk_general_result(case, "ok", (sign, p, z, h, k, c))
    return "exact" if tuple(bounds) == pjgeneral_bounds(tuple(map(Q, case))) else "nearby"


class Jump(unittest.TestCase):
    past = 0.015, 0.1, 0.2, 1., 1.   # just short of the direct ramp's 0.015000000000000001

    def test_the_direct_ramp_and_the_detour_are_both_answers(self):
        self.assertEqual(row(self.past, 0.1, 0., 0., 1.), "nearby")
        self.assertEqual(row(self.past, 0.2, 0., 0.3, -1.), "exact")

    def test_a_ramp_that_misses_by_more_is_refused(self):
        with self.assertRaisesRegex(ValueError, "misses its target"):
            row((0.0149999999, *self.past[1:]), 0.1, 0., 0., 1.)

    def test_times_between_are_no_answers(self):
        with self.assertRaises(ValueError):
            row(self.past, 0.2, 1e-9, 0.3, -1.)
        # Off by less than the end tolerance, but longer than any least motion within it.
        with self.assertRaisesRegex(ValueError, "optimality|without a jump"):
            row((0.5, 0., 0., 1., 1.), 0.7071067811865475 * (1 + 1e-15), 0., 0.7071067811865475 * (1 + 1e-15), 1.)

    def test_a_steep_least_time_is_no_jump(self):
        # From rest T* leaves the ramp like a square root, without a jump: no tolerance.
        with self.assertRaises(ValueError):
            row((0.49999999999999994, 0., 1., 1., 1.), 1., 0., 0., 1.)

    def test_too_long_or_invalid(self):
        far = 210., 1., 1.1, 2., 0.0005
        self.assertIsNone(check.position_state_result(far, check.TOO_LONG, (0.,) * 6))
        self.assertEqual(row(far, 200.00000000000017, 0., 0., 0.0005), "nearby")
        with self.assertRaises(ValueError):
            check.position_state_result((*far[:3], 1., 0.0005), "ok", (200., 0., 0., 0.0005, 210., 1.1))

    def test_every_solver_and_both_directions(self):
        short = math.nextafter(1.5, 0)
        for s in (1., -1.):
            self.assertEqual(row((s*0.015, s*0.1, s*0.2, 1., 1.), 0.1, 0., 0., s), "nearby")
            self.assertEqual(velocity_row((0., s*0.1, s*0.015, s*0.2, 1., 1.), 0.1, 0., 0., s), "nearby")
            self.assertEqual(jerk_row((s*short, s, s*2., 4., 8., 4.), s, 2., 0., 0., 0., 0.), "nearby")
            self.assertEqual(jerk_row((s*1.5, s, s*2., 4., 8., 4.), s, 2., 0., 0., 0., 0.), "exact")

    def test_limits_are_not_part_of_the_tolerance(self):
        # A miss of 1e-15 of a move of 0.015: within the end tolerance of so high a limit, but no rounding error.
        for v_max in (1., 5e8):
            with self.assertRaises(ValueError):
                row((0.015 - 1e-15, 0.1, 0.2, v_max, 1.), 0.1, 0., 0., 1.)
        with self.assertRaises(ValueError):
            velocity_row((0., 0.1, 0.015 - 1e-15, 0.2, 5e8, 1.), 0.1, 0., 0., 1.)
        with self.assertRaises(ValueError):
            jerk_row((1.5 - 1e-13, 1., 2., 5e8, 8., 4.), 1., 2., 0., 0., 0., 0.)

    def test_ends_that_move_opposite_ways_or_rest_have_no_jump(self):
        with self.assertRaisesRegex(ValueError, "without a jump"):
            row((1e-14, 0., 0., 5e8, 1.), math.sqrt(1e-15), 0., math.sqrt(1e-15), 1.)
        with self.assertRaises(ValueError):
            row((math.nextafter(0.015, 0), -0.1, 0.2, 1., 1.), 0.3, 0., 0., 1.)

    def test_two_ends_far_from_0(self):
        # The ramp covers 0.015. Near 1 the numbers are 2.2e-16 apart and 1 + 0.015 is rounded down by 9.8e-17, so the change
        # that is asked for lies short of the ramp, by 29 times the rounding error 2^-52 of a change of 0.015.
        v0, vf = 1., 1.015
        miss = Q(15, 1000) - (Q(vf) - Q(v0))
        self.assertGreater(miss, 29*Q(15, 1000)/2**52)
        self.assertEqual(velocity_row((v0, 0.1, vf, 0.2, 100., 1.), 0.1, 0., 0., 1.), "nearby")
        with self.assertRaises(ValueError):  # the same change on its own
            velocity_row((0., 0.1, float(Q(vf) - Q(v0)), 0.2, 100., 1.), 0.1, 0., 0., 1.)
        # A change of only a few steps of the ends stands for itself: another could lead the wrong way.
        a, b = 1e-6, 2e-6  # the ramp covers 1.5e-6, 2^-19 or so
        for steps in range(-3, 4):
            x = 2.**31 + steps*2.**-22
            if steps*2.**-22 != 1.5e-6:
                with self.assertRaises(ValueError):
                    velocity_row((2.**31, a, x, b, 9.99e8, 1e-6), 1., 0., 0., 1e-6)

    def far(self, call, case, *phases):
        """Refused because the answer is for a target that is no rounding error away."""
        with self.assertRaisesRegex(ValueError, "further from the target than a rounding error"):
            call(case, *phases)

    def test_wrong_answers_of_the_second_review(self):
        down, tiny, far, slope = math.nextafter(2.**31, 0), 1e-100, 9.99e8, 1e-6
        r = math.sqrt(2.**-23/slope)
        self.far(velocity_row, (2.**31, tiny, down, tiny, far, slope), r, 0., r, slope)
        self.far(velocity_row, (2.**30, 1e-6, math.nextafter(2.**30, far*9), tiny, far, slope), 1., 0., 0., -slope)
        r = (2.**-23/(2*2.**-19))**(1/3)*2.**-19
        self.far(jerk_row, (-2.**-22, tiny, tiny, 2.**29, 1., 2.**-19), 1., r, r, 0., 0., 0.)
        for call, case in ((row, (-2.**-1048, 5e-324, 5e-324, far, slope)),
                           (velocity_row, (2.**-995, 5e-324, math.nextafter(2.**-995, 0), 5e-324, far, slope))):
            self.far(call, case, 0., 0., 0., slope)
        self.far(jerk_row, (-2.**-1048, 5e-324, 5e-324, far, 1., slope), 1., 0., 0., 0., 0., 0.)

    def test_the_jump_has_to_be_high(self):
        # From 1e-4 to 1 the detour takes only 4e-4 longer than the ramp's 0.9999, and from 1e-3 it takes 4e-3 longer.
        for v0, high in ((1e-3, True), (1e-4, False)):
            ramp = (Q(v0) + 1)*(1 - Q(v0))/2
            d = float(ramp)
            while Q(d) >= ramp:
                d = math.nextafter(d, 0)
            t = 1 - v0
            if high:
                self.assertEqual(row((d, v0, 1., 2., 1.), t, 0., 0., 1.), "nearby")
            else:
                with self.assertRaises(ValueError):
                    row((d, v0, 1., 2., 1.), t, 0., 0., 1.)

    def refused(self, call, case, *phases):
        """Refused because T* has no jump there, and not for another flaw of the made-up row."""
        with self.assertRaisesRegex(ValueError, "without a jump"):
            call(case, *phases)

    def test_wrong_ways_and_halves_of_position_state(self):
        r = math.sqrt(1e-15)
        for s in (1., -1.):  # e = 1e-15 and -1e-15 for d = 1e-14
            self.refused(row, (1e-14, 0., 0., 5e8, 1.), r, 0., r, s)
        self.refused(row, (6e-6, 0., 0., 9.99e8, 1e-6), math.sqrt(3), 0., math.sqrt(3), 1e-6)
        self.refused(row, (2.**-1042, 0., 0., 9.99e8, 1.), 0., 0., 0., 1.)

    def test_wrong_ways_of_velocity_state(self):
        r = math.sqrt(1e-15)
        for s in (1., -1.):
            self.refused(velocity_row, (0., 0., 1e-14, 0., 5e8, 1.), r, 0., r, s)
        self.refused(velocity_row, (0., 0., 2.**-1042, 0., 9.99e8, 1.), 0., 0., 0., 1.)

    def test_wrong_ways_and_standing_still_under_a_jerk_limit(self):
        case, j = (2.**-21, 0., 0., 2.**29, 1., 2.**-19), 2.**-19
        self.refused(jerk_row, case, 1., 0.25*j, 0.25*j, 0., 0., 0.)  # e = d/8
        r = (2.**-22/(2*j))**(1/3)*j
        self.refused(jerk_row, case, -1., r, r, 0., 0., 0.)  # e = -d/2
        self.refused(jerk_row, case, 1., 0., 0., 0., 0., j)
        self.refused(jerk_row, (2.**-1042, 0., 0., 9.99e8, 1., 1.), 1., 0., 0., 0., 0., 0.)

    def test_the_row_arrives_at_the_same_e(self):
        # The duration of the ramp, but the row holds a speed first. It ends 1e-11 off, within the end tolerance of so
        # high a limit.
        case = 0.015, 0.1, 0.2, 9e8, 1.
        self.assertEqual(row(case, 0.1, 0., 0., 1.), "nearby")
        with self.assertRaisesRegex(ValueError, "for its size"):
            row(case, 0.1 + 1e-10, 0., 1e-10, 1.)
        with self.assertRaisesRegex(ValueError, "for its size"):
            row(case, 0., 1e-9, 0.1, -1.)

    def test_the_other_least_time_is_within_the_cap(self):
        # The direct ramp takes 7000 (1 + 3.2e-17) s, so its time rounded down to 7000 s is no answer for anything.
        v0, vf, a = 0.5, 0.5 + 7000*2.**-12, 2.**-12
        d = math.nextafter(7000*(v0 + vf)/2, 0)
        self.assertEqual(row((d, v0, vf, 4., a), 7000., 0., 0., a), "nearby")
        with self.assertRaisesRegex(ValueError, "optimality bound of the direct ramp"):
            row((d, math.nextafter(v0, 0), vf, 4., a), 7000., 0., 0., a)


if __name__ == "__main__":
    unittest.main()
