"""Regressions for the moving-state jerk position profile format and bounds."""
import tempfile
import unittest
from pathlib import Path

from check_profiles import check, compare_position_jerk_state_time


class PositionJerkStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx pjstate {case}\n")
            results.write_text(f"x ok {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_jerk_state", cases, results)
            else:
                self.assertEqual(check("position_jerk_state", cases, results), 1)

    def test_symmetric_no_cruise_profile(self):
        # Two triangular ramps through peak velocity 1 cover D=2 in T*=4.
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 1 2 0 0")

    def test_zero_time_for_identical_moving_states(self):
        self.verify("0 1 1 1 2 1", "0 0 0 0 0 0 0 1 0")

    def test_rejects_nonoptimal_and_mistargeted_profiles(self):
        # A shorter second ramp reaches another state, not the target in time.
        self.verify("2 0 0 2 1 1", "1 0 0 0.5 0 1 1.875 0.75 0", "target|optimality")
        # A lower peak with a cruise reaches the target but is not time-optimal.
        self.verify("2 0 0 2 1 1", "0.5 0.5 2.5 0.5 0.5 1 2 0 0", "optimality")

    def test_rejects_limit_violations(self):
        # Peak acceleration 2 exceeds a_max=1 on the first ramp.
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 2 2 0 0", "acceleration|jerk")
        # Peak velocity 1 exceeds v_max=0.5.
        self.verify("2 0 0 0.5 1 1", "1 0 0 1 0 1 2 0 0", "velocity")

    def test_comparator_signs(self):
        args = (2, 0, 0, 2, 1, 1)  # D, v0, vf, v_max, a_max, j_max; T* = 4
        self.assertLess(compare_position_jerk_state_time(3.9, *args), 0)
        self.assertEqual(compare_position_jerk_state_time(4, *args), 0)
        self.assertGreater(compare_position_jerk_state_time(4.1, *args), 0)


if __name__ == "__main__":
    unittest.main()
