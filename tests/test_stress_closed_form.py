"""The generators of tests/stress_closed_form.py hit their switching points; the checker rejects wrong rows."""
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

import stress
import stress_closed_form as aimed
from check import check_velocity_file, position_result
from common import (T_HI, capacity, compare_brake_time, compare_position_jerk_time, compare_ramp_time, down, up)

BINS = Path(__file__).resolve().parents[1] / "build" / "bins"


class VelocityRows(unittest.TestCase):
    """What the velocity checker did not look at before."""

    def failed(self, cases, rows):
        with tempfile.TemporaryDirectory() as work:
            case_file, result_file = Path(work) / "cases", Path(work) / "results"
            case_file.write_text(cases + "\n")
            result_file.write_text(rows + "\n")
            report, *_ = check_velocity_file(case_file, result_file, False)
        return sorted(item.split(":")[0] for item, fails in report.failed.items() if fails)

    def test_the_reported_end_velocity_is_recomputed(self):
        case = "x fastest 0.1 0.3 1 -1 0"
        t = 0.3 - 0.1
        self.assertEqual(self.failed(case, f"x ok {t!r} 1 {0.1 + t!r}"), [])
        for end in (up(0.1 + t), 0):
            with self.assertRaisesRegex(ValueError, "incorrect reported endpoint"):
                self.failed(case, f"x ok {t!r} 1 {end!r}")

    def test_the_acceleration_of_an_empty_profile_is_within_the_limits(self):
        self.assertEqual(self.failed("x fastest 2 2 1 -3 0", "x ok 0 1 2"), [])
        self.assertEqual(self.failed("x fastest 2 2 1 -3 0", "x ok 0 -3 2"), ["fastest 8"])  # which is for slowing down
        self.assertEqual(self.failed("x fastest 2 2 1 -3 0", "x ok 0 1.5 2"), ["fastest 2", "fastest 8"])

    def test_a_row_without_a_profile_holds_zeros(self):
        for case, status in (("x with_duration 0 2 1 -1 1", "none"), ("x fastest 0 2 0 -1 0", "ErrorInvalidInput"),
                             ("x fastest 0 7001 1 -1 0", "ErrorTrajectoryDuration")):
            self.assertEqual(self.failed(case, f"x {status} 0 0 0"), [])
            with self.assertRaisesRegex(ValueError, "nonzero number in a refusal"):
                self.failed(case, f"x {status} 0 0 1")

    def test_malformed_files(self):
        case, row = "x fastest 0 1 1 -1 0", "x ok 1 1 1"
        for cases, rows, error in ((case, f"{row}\n{row}", "duplicate result"),
                                   (f"{case}\n{case}", row, "duplicate case"),
                                   (case, f"{row}\ny ok 1 1 1", "unexpected result"), (case, f"{row} 1", "width"),
                                   (case, "x ok 1 1 nan", "nonfinite"), (case, "x ok 1 1 0x1p0", "could not convert")):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, error):
                self.failed(cases, rows)


class PositionMargin(unittest.TestCase):
    def test_a_distance_just_over_the_capacity_is_refused(self):
        # C(2) = 1 for unit limits, so one unit above it there is no profile; the general margin allowed eight.
        position_result((1., 1., 1., 2.), "ok", (2., 1., 1., 1., 0.))
        position_result((up(1.), 1., 1., 2.), "none", (0.,) * 5)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            position_result((up(1.), 1., 1., 2.), "ok", (2., 1., 1., 1., 0.))


class Generators(unittest.TestCase):
    def cases(self, program, n=3000):
        return aimed.draw(program, aimed.Draw(f"test/{program}"), n)

    def assert_both_sides(self, signs, least):
        for side in (-1, 1):
            self.assertGreater(signs.count(side), least)

    def test_the_cap_and_the_margins_are_hit_on_both_sides(self):
        """Within 2^-45 of the switch, there are cases above and below it."""
        def sides(pairs):
            return [1 if x > y else -1 if x < y else 0 for x, y in pairs if abs(x - y) <= y / 2**45]

        rows = self.cases("velocity")
        need = [(abs(Q(x[1]) - Q(x[0])), Q(x[2] if x[1] >= x[0] else -x[3]) * Q(x[4])) for kind, x in rows
                if kind == "with_duration"]
        self.assert_both_sides(sides(need), 100)
        for program in ("position", "scurve"):
            rows = self.cases(program)
            triples = [((Q(x[0]), Q(x[1]), Q(x[2])) if program == "position"
                        else (abs(Q(x[1]) - Q(x[0])), Q(x[2]), Q(x[3])), Q(x[4])) for _, x in rows]
            self.assert_both_sides(sides((d, v*v/a) for (d, v, a), _ in triples), 100)
            self.assert_both_sides(sides((d, capacity(T_HI, v, a)) for (d, v, a), _ in triples), 100)
            self.assert_both_sides(sides((d, capacity(t, v, a)) for (d, v, a), t in triples if t), 100)

    def test_jerk_and_brake_cases_straddle_7000_seconds(self):
        low, high = T_HI * (1 - Q(1, 2**45)), T_HI * (1 + Q(1, 2**45))
        for program, compare in (("position_jerk", compare_position_jerk_time), ("brake", compare_brake_time)):
            signs = []
            for _, x in self.cases(program):
                values = tuple(map(Q, x[:4]))
                if compare(low, *values) < 0 < compare(high, *values):
                    signs.append(compare(T_HI, *values))
            with self.subTest(program=program):
                self.assert_both_sides(signs, 30)

    def test_brake_cases_straddle_the_headroom(self):
        room = [Q(x[4]) - abs(Q(x[0])) - Q(x[1])**2 / (2*Q(x[3])) for _, x in self.cases("brake")]
        close = [(r > 0) - (r < 0) for r, (_, x) in zip(room, self.cases("brake")) if abs(r) <= Q(x[4]) / 2**45]
        self.assert_both_sides(close, 300)

    def test_ordinary_cases_are_ordinary(self):
        for program in aimed.PROGRAMS:
            for _, x in aimed.draw(program, aimed.Draw(5, True), 200):
                self.assertTrue(all(y == 0 or 1e-3 <= abs(y) <= 1e4 for y in x), x)


class Causes(unittest.TestCase):
    def test_a_quicker_answer_is_measured_against_the_exact_limits(self):
        jerk = ("position", [2e-18, 1e-6, 1e-6, 1.0, 0.0])
        self.assertEqual(aimed.quicker_cause("position_jerk", jerk, 0.0),
                         "stays at the start, less than 1e-8 short of the target")
        brake = ("brake", [1.35, -0.9, 0.9, 0.3, 3.0])
        self.assertEqual(aimed.quicker_cause("brake", brake, 3.0000000001), "ends with a velocity of less than 1e-8")

    def test_refusals_are_named(self):
        for program, x, status, cause in (
                ("position", [20970.0, 3.0, 0.3, 0.0, 0.0], "ErrorTrajectoryDuration",
                 "T* passes 7000 s by at most 8 units of 2^-53"),
                ("position", [1.0, 1.0, 9e-7, 0.0, 0.0], "ErrorInvalidInput", "a limit is below 1e-6"),
                ("brake", [-0.25, 0.1, 0.1, 0.02, 0.5], "ErrorInvalidInput",
                 "the state is outside the limits by at most 1e-12 of them")):
            self.assertEqual(aimed.refused_cause(program, ("", x), status, 1.0), cause)


@unittest.skipUnless(all((BINS / name).exists() for name in aimed.PROGRAMS), "no binaries in build/bins")
class Binaries(unittest.TestCase):
    """The smallest cases of the kinds that Ruckig, or `fastest` itself, answers and a program refuses or takes longer
    over. In each the decimals are on a switch and their binary64 values are just past it, so the spec asks for this.
    """

    def ask(self, program, kind, *x):
        case = (kind, [float(v) for v in x])
        rows, lost, _ = stress.answers(BINS / program, [stress.line(program, 0, case)], 60)
        self.assertFalse(lost)
        stress.check_row(program, case, rows["0"])
        return rows["0"]

    def test_the_duration_of_fastest_may_be_refused_as_a_requested_one(self):
        for program, kind, x in (("position", "position", (0.81, 0.9, 1, 0)), ("scurve", "jerk", (0, 0.245, 0.7, 2))):
            t = float(self.ask(program, kind, *x, 0)[1])
            self.assertEqual(self.ask(program, kind, *x, t)[0], "none")
            limits = (x[1], x[2]) if program == "position" else (x[2], x[3])
            amount = x[0] if program == "position" else x[1]
            self.assertLess(compare_ramp_time(Q(t), Q(amount), *map(Q, limits)), 0)
        # The velocity spec (item 6) promises a profile there, and gets one.
        t = float(self.ask("velocity", "fastest", 0, 0.7, 0.3, -1, 0)[1])
        self.assertEqual(self.ask("velocity", "with_duration", 0, 0.7, 0.3, -1, t)[0], "ok")

    def test_a_state_on_the_headroom_in_decimals_is_outside_in_binary64(self):
        self.assertEqual(self.ask("brake", "brake", 0.25, 0.1, 0.1, 0.02, 0.5)[0], "ErrorInvalidInput")
        self.assertEqual(self.ask("brake", "brake", 0.25, 0.1, 0.1, 0.02, up(0.5))[0], "ok")
        # The other way the acceleration slows the axis down, and the speed limit is far.
        self.assertEqual(self.ask("brake", "brake", -0.25, 0.1, 0.1, 0.02, 0.5)[0], "ok")

    def test_a_ramp_that_stops_in_decimals_needs_a_second_one_in_binary64(self):
        row = self.ask("brake", "brake", 1.35, -0.9, 0.9, 0.3, 3)
        self.assertTrue(3 < sum(map(float, row[1:8:2])) < 3 + 2e-8)

    def test_durations_that_pass_the_cap_by_the_rounding_of_a_decimal(self):
        for program, kind, x in (("velocity", "fastest", (0, 4200, 0.6, -0.6, 0)),
                                 ("position", "position", (20970, 3, 0.3, 0, 0)),
                                 ("scurve", "jerk", (22.5, 0, 0.005, 2e-6, 0)),
                                 ("position_jerk", "position", (5000, 1, 4, 1e-6, 0)),
                                 ("brake", "brake", (0.013998, -2e-6, 2e-6, 1e-6, 0.014))):
            with self.subTest(program=program):
                self.assertEqual(self.ask(program, kind, *x)[0], "ErrorTrajectoryDuration")

    def test_a_tiny_distance_is_answered_with_a_profile_that_does_not_move(self):
        """Below 2^-74 `position` returns the optimal duration with r = k = 0: the target tolerance is 1e-8."""
        row = self.ask("position", "position", down(2.0**-74), 1, 1, 0, 0)
        self.assertGreater(float(row[1]), 0)
        self.assertEqual(list(map(float, row[2:5])), [0, 0, 0])
        self.assertGreater(float(self.ask("position", "position", up(2.0**-74), 1, 1, 0, 0)[4]), 0)


if __name__ == "__main__":
    unittest.main()
