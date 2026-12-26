"""Regressions from tests/stress_states.py for the moving-state solvers. The parts that run a solver need build/bins."""
import random
import unittest
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

import stress_states as st
from common import INVALID, KINDS, PROGRAM, T_HI, TOO_LONG
from stress import answers, check_row, error_of, line

BINS = Path(__file__).resolve().parent.parent / "build" / "bins"

# (program, input, T* past the jump, the duration of the direct ramp, which Ruckig returns, the least miss of any
# motion that short; None where that duration is itself below the direct ramp by rounding).
PAST_THE_JUMP = (
    ("position_state", (0.015, 0.1, 0.2, 1.0, 1.0), 0.5, 0.1, 2.3e-18),
    ("position_state", (-9.39746743502736e-06, -0.00026120511167668383, -0.00012188222767973772,
                        0.0003630657874363625, 0.002839745565008071), 0.22074223917807767, 0.04906174895163544,
     1.4e-21),
    ("velocity_state", (0.0, 0.1, 0.015, 0.2, 1.0, 1.0), 0.5, 0.1, 2.3e-18),
    ("velocity_state", (5e-324, 5120.0, 219648.0, 11776.0, 11776.0, 256.0), 106.0, 26.0, 5e-324),
    ("position_jerk_state", (0.3, 0.1, 0.2, 1.0, 0.1, 0.1), 6.23606797749979, 2.0, 2.8e-17),
    ("position_jerk_state", (1300014803.3388999, 2182062.723002692, 4153116.445395728, 4153116.445395728,
                             10678001.716457067, 46.8079552473616), 1202.5195957264375, 410.41137710002704, None),
)
# (program, input, T*, Ruckig's shorter duration): the other causes.
RUCKIG_SHORTER = (
    ("position_state", (0.7050781249999999, 0.0, 1.1875, 2.0, 1.0), 1.187500021073424, 1.1875),  # like a root
    ("position_jerk_state", (1e-18, 0.0, 0.0, 1.0, 1.0, 1.0), 3.174802103936399e-06, 0.0),  # Ruckig does not move
    ("position_state", (-8.68e-06, -1.0, -1.0, 1.0, 2e-06), 8.68e-06, 8.679945651124399e-06),  # lost digits
)
# Just below 7000 s, and by how much. The solver that these moves had until 2026-12-26 refused them.
BELOW_THE_CAP = (
    ((23.365020751959076, 0.0, 0.0, 1.0, 1.9073486328129866e-06, 536870912.0001369), 1.540e-12),
)


def solve(program, *inputs):
    """The binary's rows, each checked exactly."""
    path = BINS / PROGRAM.get(program, program)
    if not path.exists():
        raise unittest.SkipTest(f"{path} is not built")
    rows, lost, _ = answers(str(path), [line(program, i, (KINDS[program], x)) for i, x in enumerate(inputs)], 60)
    assert not lost, lost
    out = [rows[str(i)] for i in range(len(inputs))]
    for x, tokens in zip(inputs, out):
        check_row(program, (KINDS[program], x), tokens)
    return out


class Jump(unittest.TestCase):
    def test_no_motion_is_as_short_as_the_direct_ramp(self):
        for program, x, best, short, miss in PAST_THE_JUMP:
            with self.subTest(program=program, x=x):
                self.assertTrue(st.past_jump(program, x))
                self.assertAlmostEqual(float(st.optimum(program, x)), best, delta=1e-15 * best)
                self.assertAlmostEqual(float(st.direct_time(program, x)), short, delta=1e-15 * short)
                self.assertLess(st.compare_time(program, short, x), 0)
                found = st.least_miss(program, x, short)
                if miss is None:
                    self.assertIsNone(found)
                else:
                    self.assertTrue(0 < found <= miss, found)

    def test_solvers_answer_within_the_tolerance(self):
        """The specs' "Near a jump of T*": the time of the direct ramp, not that of the detour. solve() checks the end."""
        for program, x, _, short, _ in PAST_THE_JUMP:
            with self.subTest(program=program, x=x):
                tokens, = solve(program, x)
                self.assertAlmostEqual(float(st.total(program, x, tokens)), short, delta=1e-14 * short)

    def test_far_past_the_jump_the_detour_stays(self):
        for program, x, *_ in PAST_THE_JUMP[:3:2]:
            y = list(x)
            y[0 if program == "position_state" else 2] -= 1e-15
            tokens, = solve(program, tuple(y))
            self.assertAlmostEqual(float(st.total(program, tuple(y), tokens)), 0.5, delta=1e-6)

    def test_past_the_jump_is_not_too_long(self):
        # The direct ramp takes 200 s and ends 2e-13 beyond the target; T* is over 7000 s.
        for program, x in (("position_state", (210.0, 1.0, 1.1, 2.0, 0.0005)),
                           ("velocity_state", (0.0, 1.0, 210.0, 1.1, 2.0, 0.0005))):
            with self.subTest(program=program):
                self.assertTrue(st.past_jump(program, x))
                self.assertAlmostEqual(float(st.direct_time(program, x)), 200, delta=1e-12)
                self.assertLess(st.compare_time(program, T_HI, x), 0)
                tokens, = solve(program, x)
                self.assertEqual(tokens[0], "ok")
                self.assertAlmostEqual(float(st.total(program, x, tokens)), 200, delta=1e-10)

    def test_two_steps_back_is_quick(self):
        for program, x, _, short, miss in PAST_THE_JUMP[:3:2]:
            y = list(x)
            y[0 if program == "position_state" else 2] = st.up(st.up(0.015))
            tokens, = solve(program, tuple(y))
            self.assertLess(float(st.total(program, tuple(y), tokens)), short * (1 + 1e-12))

    def test_other_shorter_answers_of_ruckig_are_not_motions(self):
        for program, x, best, short in RUCKIG_SHORTER:
            with self.subTest(program=program, x=x):
                self.assertFalse(st.past_jump(program, x))
                self.assertAlmostEqual(float(st.optimum(program, x)), best, delta=1e-15 * best)
                self.assertLess(st.compare_time(program, short, x), 0)
                self.assertNotEqual(st.least_miss(program, x, short), 0)
                solve(program, x)


class Refusals(unittest.TestCase):
    def test_a_least_time_just_below_the_cap_is_answered(self):
        for x, below in BELOW_THE_CAP:
            with self.subTest(x=x):
                self.assertIsNone(error_of("position_jerk_state", "pjstate", x))
                self.assertGreaterEqual(st.compare_time("position_jerk_state", T_HI, x), 0)
                gap = 7000 - st.optimum("position_jerk_state", x)
                self.assertAlmostEqual(float(gap), below, delta=1e-15)
                self.assertLess(gap, 7000 * Decimal(2)**-52)
                tokens, = solve("position_jerk_state", x)
                self.assertEqual(tokens[0], "ok")

    def test_a_least_time_over_the_cap_is_refused(self):
        x = (7001.0, 0.5, 0.5, 1.0, 1.0, 1.0)
        self.assertEqual(error_of("position_jerk_state", "pjstate", x), TOO_LONG)
        tokens, = solve("position_jerk_state", x)
        self.assertEqual(tokens[0], TOO_LONG)

    def test_one_step_over_a_limit_is_refused(self):
        over = st.up(1.0)
        for program, x in (("position_state", (1.0, over, 0.0, 1.0, 1.0)),
                           ("velocity_state", (0.0, over, 1.0, 0.0, 1.0, 1.0)),
                           ("position_jerk_state", (1.0, over, 0.0, 1.0, 1.0, 1.0))):
            with self.subTest(program=program):
                self.assertEqual(error_of(program, KINDS[program], x), INVALID)
                self.assertEqual(solve(program, x)[0][0], INVALID)


class OneProblemInOtherForms(unittest.TestCase):
    """The transformations of the stress run keep T*, by the exact comparators alone."""

    def test_references(self):
        rng = random.Random(1)
        for program in st.PROGRAMS:
            for _ in range(60):
                x = st.shape(program, rng)
                if error_of(program, KINDS[program], x):
                    continue
                probe = Q(float(st.optimum(program, x)))
                want = st.compare_time(program, probe, x)
                self.assertEqual(st.compare_time(program, probe, st.mirrored(program, x)), want, x)
                self.assertEqual(st.compare_time(program, probe, st.reversed_in_time(program, x)), want, x)
                if y := st.scaled(program, x, 3, 2):
                    self.assertEqual(st.compare_time(program, probe * 4, y), want, x)

    def test_solvers(self):
        for program, x, *_ in PAST_THE_JUMP + RUCKIG_SHORTER:
            forms = [(x, 1), (st.mirrored(program, x), 1), (st.reversed_in_time(program, x), 1)]
            if y := st.scaled(program, x, 0, 1):
                forms.append((y, 2))
            rows = solve(program, *(y for y, _ in forms))
            for (y, factor), tokens in zip(forms, rows):
                self.assertIsNone(st.expect_same(program, x, rows[0], program, y, tokens, factor), (program, y))

    def test_a_difference_is_seen(self):
        x = (0.015, 0.1, 0.2, 1.0, 1.0)
        a = ["ok", "0.25", "0", "0.25", "1.0", "0", "0"]
        b = ["ok", "0.25", "0", "0.250000000000003", "1.0", "0", "0"]
        self.assertIsNone(st.expect_same("position_state", x, a, "position_state", x, a))
        self.assertIsNotNone(st.expect_same("position_state", x, a, "position_state", x, b))
        self.assertIsNotNone(st.expect_same("position_state", x, a, "position_state", x, [TOO_LONG]))


if __name__ == "__main__":
    unittest.main()
