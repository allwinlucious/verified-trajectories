"""The checker of the moving-state specs' tolerance at a jump of T* ("Near a jump of T*"), against made-up rows."""
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402


def row(case, *phases):
    """The checker's verdict on phases (d1, d2, d3, k) of position_state, with the reported end recomputed."""
    d, v0, vf, v_max, a_max = case
    d1, d2, d3, k = phases
    *_, reported = check.replay(0, Q(v0), Q(v_max), Q(a_max), ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
    return check.position_state_result(case, "ok", (*phases, *reported))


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
        with self.assertRaisesRegex(ValueError, "optimality|no least"):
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


if __name__ == "__main__":
    unittest.main()
