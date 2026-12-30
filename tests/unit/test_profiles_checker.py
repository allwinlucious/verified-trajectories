"""Regression tests for the shared exact checker and its problem checks."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction, Fraction as Q
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import cases
import check as sync
from check import (brake_motion, brake_result, check, check_optimal,
                   compare_position_jerk_time, compare_position_state_time,
                   compare_ramp_time, compare_velocity_state_time,
                   check_velocity_file, position_jerk_result, position_result)
from common import EPS, ETA, SYNC_BLOCKED_AXIS as BLOCKED, SYNC_REST_AXIS as REST, capacity, up
from phases import integrate
import check as check_profiles


VALID = {
    "position": ("0 position 0 1 1 0 0", "0 ok 0 0 0 0 0"),
    "scurve": ("0 jerk 0 0 1 1 0", "0 ok 0 0 0 0 0"),
    "position_jerk": ("0 position 0 1 1 1 0", "0 ok 0 0 0 0 0 0 0"),
    "brake": ("0 brake 0 0 1 1 1", "0 ok 0 0 0 0 0 0 0 0 0 0"),
    "velocity_state": ("0 vstate 0 0 0 0 1 1", "0 ok 0 0 0 0 0 0"),
    "position_state": ("0 pstate 0 0 0 1 1", "0 ok 0 0 0 0 0 0"),
    "position_jerk_general": ("0 pjgeneral 0 0 0 0 0 1 1 1", "0 ok 1 0 0 0 0 0"),
}


class Phases(unittest.TestCase):
    def test_whole_numbers_stay_exact(self):
        (_, _, x, v, _, _), = integrate([(1, 1)], 0, 0, 0)
        self.assertEqual((x, v), (Q(1, 6), Q(1, 2)))
        (*_, turn), = integrate([(1, -3)], 0, 0, 1)
        self.assertEqual(turn, Q(1, 6))


class ProtocolChecker(unittest.TestCase):
    def test_valid_fixtures_and_malformed_result_rows(self):
        for program, (case, result) in VALID.items():
            with self.subTest(program=program), tempfile.TemporaryDirectory() as work:
                cases, results = Path(work) / "cases", Path(work) / "results"
                cases.write_text(case + "\n")
                results.write_text(result + "\n")
                self.assertEqual(check(program, cases, results), 1)
                fields = result.split()
                mutations = [
                    (result + "\n" + result, "duplicate result ID"),
                    ("", "missing 1 result"),
                    ("unasked " + result.split(maxsplit=1)[1], "unexpected result ID"),
                    (result + " 0", "incorrect output width"),
                    (" ".join([*fields[:-1], "nan"]), "nonfinite number"),
                ]
                for output, error in mutations:
                    results.write_text(output + ("\n" if output else ""))
                    with self.assertRaisesRegex(ValueError, error):
                        check(program, cases, results)


class VelocityChecker(unittest.TestCase):
    def test_rejects_three_ulps_and_errors_rounded_to_two(self):
        for v0, t in [(0., 1 + 3 * 2**-52), (2**-106, 1 + 2**-51)]:
            with self.subTest(v0=v0):
                report, _ = check({"f": ("fastest", v0, 1., 1., -1., 0.)},
                                  {"f": (True, t, 1., 1., None)})
                # An error this large in the time is also one in the change of velocity.
                self.assertEqual(sorted(item.split(":")[0] for item in report.failed), ["fastest 7", "fastest 8"])

    def test_rejects_none_at_rounded_down_fastest_even_when_listed_first(self):
        inputs = (-2**-54, 1., 3., -1.)
        t = 1 / 3
        cases = {"w": ("with_duration", *inputs, t), "f": ("fastest", *inputs, 0.)}
        results = {"w": (False, 0., 0., 0., None), "f": (True, t, 3., 1., None)}
        report, _ = check(cases, results)
        self.assertEqual([item.split(":")[0] for item in report.failed], ["with_duration 6"])

    def test_holds_our_results_to_the_range_and_errors(self):
        cases = {"long": ("fastest", 0., 7001., 1., -1., 0.), "wide": ("fastest", 0., 1., 1e9, -1., 0.)}
        results = {"long": (True, 7000., 1., 7000., None, "ok"),
                   "wide": (False, 0., 0., 0., None, "ErrorTrajectoryDuration")}
        report, _ = check(cases, results)
        self.assertEqual(len(report.failed["errors: rejects exactly what the spec rejects"]), 2)


class VelocityFiles(unittest.TestCase):
    """The velocity checker on files, as CI runs it."""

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
    def test_the_position_cases_reach_past_the_margin_where_the_answer_is_none(self):
        """The contract of a requested duration: `none` must hold when D > (1 + 8 u) C. Without rows just above that, a program that
        accepts up to (1 + 2^-30) C passes."""
        past = []
        for d, v, a, _, t in cases.position_profile_cases():
            if 1e-9 <= t <= 7e3 and all(1e-6 <= x < 1e9 for x in (v, a)) and math.isfinite(d):
                room = capacity(Fraction(t), Fraction(v), Fraction(a))
                if room * (1 + Fraction(8, 2**53)) < d < room * (1 + Fraction(1, 2**30)):
                    past.append((d, v, a, t))
        self.assertGreaterEqual(len(past), 18)
        for d, v, a, t in past:
            position_result((d, v, a, t), "none", (0.,) * 5)
            with self.assertRaises(ValueError):
                position_result((d, v, a, t), "ok", (t, 0., 0., 0., 0.))

    def test_a_distance_just_over_the_capacity_is_refused(self):
        # C(2) = 1 for unit limits, so one unit above it there is no profile; the general margin allowed eight.
        position_result((1., 1., 1., 2.), "ok", (2., 1., 1., 1., 0.))
        position_result((up(1.), 1., 1., 2.), "none", (0.,) * 5)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            position_result((up(1.), 1., 1., 2.), "ok", (2., 1., 1., 1., 0.))


class VelocityStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx vstate {case}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("velocity_state", cases, results)
            else:
                self.assertEqual(check("velocity_state", cases, results), 1)

    def test_nonzero_acceleration_stationary_must_take_zero_time(self):
        self.verify("2 -1 2 -1 1 1", "0 0 0 0 2 -1")
        self.verify("2 -1 2 -1 1 1", "0 5e-324 0 0 2 -1", "stationary")

    def test_direct_ramp_loses_to_reversal_after_subnormal_translation(self):
        self.verify("0 2 1.5 1 2 1", "1 0 0 -1 1.5 1")
        case = "5e-324 2 1.5 1 2 1"
        self.verify(case, "3 0 2 -1 1.5 1")
        # The ramp ends within the tolerance at a jump of T*; not where it misses by more than that.
        self.verify(case, "1 0 0 -1 1.5 1")
        self.verify("1e-14 2 1.5 1 2 1", "1 0 0 -1 1.5 1", "misses its target")
        self.verify("-5e-324 -2 -1.5 -1 2 1", "3 0 2 1 -1.5 -1")

    def test_exact_time_sum_preserves_underflow_allowance(self):
        for n in (3, 4):
            self.verify("0 1 0.5 0 1 1",
                        f"{1 + math.ulp(1.)} {n*math.ulp(0.)} 0 -1 0.5 {-math.ulp(1.)}",
                        "optimality" if n > 3 else None)

    def test_irrational_triangle_boundary_cannot_round_to_one(self):
        for n in (0, 1):
            d = 1 + n*math.ulp(1.)
            self.verify("0 0 0.9999999999999999 0 2 1", f"{d} 0 {d} 1 {d*d} 0",
                        "optimality" if n == 1 else None)

    def test_plateau_and_diagnostics(self):
        case = "0 0 2 0 1 1"
        self.verify(case, "1 1 1 1 2 0")
        for fields, reason in [
            ("1 1 1 1 2 1", "reported"), ("1 -1 1 1 0 0", "negative"),
            ("1 1 1 2 4 0", "jerk"), ("2 0 2 1 4 0", "acceleration"),
            ("1 0 1 1 1 0", "target"), ("1 1 0 1 1.5 1", "target"),
            ("nan 1 1 1 2 0", "nonfinite"), ("1 1 1 1 2", "width"),
            ("1 1 1 1 2 0\nx ok 1 1 1 1 2 0", "duplicate"),
        ]:
            with self.subTest(fields=fields):
                self.verify(case, fields, reason)

    def test_long_hold_velocity_error_grows_with_the_duration(self):
        case = "0 0 6999 0 1 1"
        # 4 * 2^-52 * a_max * T is about 7 ulps of 6999.
        self.verify(case, "1 6998 1 1 6999 0")
        short = 6998 - 16 * math.ulp(6998.)
        self.verify(case, f"1 {short!r} 1 1 {6999 - 16 * math.ulp(6999.)!r} 0", "target")

    def test_end_acceleration_may_pass_the_limit_by_a_rounding_only(self):
        # The direct ramp 0 -> a_max, its time rounded up: the excess may be 2^-51 a_max, not more.
        for ulps, error in ((1, None), (4, "acceleration")):
            r = 1 + ulps * math.ulp(1.)
            self.verify("0 0 0.5 1 1 1", f"{r!r} 0 0 1 {r * r / 2!r} {r!r}", error)

    def test_refuse_a_move_longer_than_7000_seconds(self):
        refusal = ("0 0 0 0 0 0", None, "ErrorTrajectoryDuration")
        # T* = 6999 + 1 = 7000 is accepted, one ulp more is not.
        self.verify("0 0 6999 0 1 1", "1 6998 1 1 6999 0")
        self.verify(f"0 0 {math.nextafter(6999., 1e9)!r} 0 1 1", *refusal)
        self.verify("-1e308 0 1e308 0 1 1", *refusal)
        self.verify("0 0 6999 0 1 1", refusal[0], "status", refusal[2])

    def test_total_time_cap_includes_all_three_phases(self):
        self.verify("0 0 1 0 1 1", "1 7000 1 0 0 0", "duration over limit")

    def test_negative_twice_peak_is_below_the_positive_root(self):
        self.assertEqual(compare_velocity_state_time(1, 0, -2, 1, -2, 10, 1), -1)

    def test_reject_out_of_range_input(self):
        for case in ("0 0 0 2 1 1", "0 -2 0 0 1 1", "0 0 0 0 1 0", "0 0 0 0 1e9 1",
                     "0 0 0 0 1 9e-7", "nan 0 0 0 1 1", "0 0 inf 0 1 1"):
            with self.subTest(case=case):
                self.verify(case, "0 0 0 0 0 0", status="ErrorInvalidInput")
                self.verify(case, "0 0 0 0 0 0", "Invalid|invalid|expected")


class PositionChecker(unittest.TestCase):
    def verify(self, distance, limit, slope, t, r, k, error=None, requested=0, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"p position {distance} {limit} {slope} 0 {requested}\n")
            fields = f"{t} {r} {k} {(k*r)*(t-r)} 0" if status == "ok" else "0 0 0 0 0"
            results.write_text(f"p {status} {fields}\n")
            checked = subprocess.run([sys.executable, "tests/checks/check.py", "position",
                                      cases, results, "--strict"], text=True, capture_output=True)
            self.assertEqual(checked.returncode, int(error is not None), checked.stderr)
            if error:
                self.assertIn(error, checked.stderr)

    def test_both_regimes_accept_the_relative_limit_and_reject_one_more_unit(self):
        for d, v, optimum in [(0.25, 1, 1), (0.75, 0.5, 2)]:
            for n in (-9, -8, 8, 9):
                with self.subTest(d=d, n=n):
                    t = optimum * (1 + n * 2**-52)
                    self.optimal(t, d, v, abs(n) <= 8)
                    if n > 0:  # a shorter one also misses its target, and a longer one is gentler
                        r = min(t/2, 0.5)
                        self.verify(d, v, 1, t, r, d / (r * (t - r)),
                                    "float optimality bound" if n > 8 else "not at the full acceleration")

    def test_rejects_short_time_hidden_by_rounding_the_square_root(self):
        # T* is just above 1 but rounds to 1.
        t = 1 - 8 * 2**-52
        self.optimal(t, math.nextafter(0.25, 1), 1, False)

    def optimal(self, t, d, v, within):
        def compare(probe):
            return compare_ramp_time(probe, Q(d), Q(v), Q(1))

        if within:
            check_optimal(Q(t), compare)
        else:
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_optimal(Q(t), compare)

    def test_a_small_move_must_move(self):
        # A fixed allowance of 1e-8 would pass all of these, and a floor of 2^-64 the last two.
        for d in (9e-9, 1e-12, 2**-63, 2**-65, 2**-74):
            with self.subTest(d=d):
                self.verify(d, 1, 1, 1, 0, 0, "profile misses its target", 1)

    def test_zero_distance_requires_zero_time_even_with_eta(self):
        self.verify(0, 1, 1, 0, 0, 0)
        self.verify(0, 1, 1, math.ulp(0.), 0, 0, "stationary profile")

    def test_subnormal_distance_and_slow_cruise_at_range_limits(self):
        self.verify(math.ulp(0.), 1e6, 2**18, 2**-545, 2**-546, 2**18)
        self.verify(math.ulp(0.), 1e6, 2**18, 2**-545, 0, 0, "profile misses its target")
        self.verify(0.006, 1e-6, 1e6, 6000 + 1e-12, 1e-12, 1e6)
        self.verify(0.006, 1e-6, 1e6, 7001.0, 1e-12, 1e6, "invalid phase durations")

    def rejected(self, distance, limit, slope, status, requested=0, error=None):
        self.verify(distance, limit, slope, 0, 0, 0, error, requested, status)

    def test_inputs_outside_the_range_must_be_rejected_with_the_stated_error(self):
        invalid, too_long = "ErrorInvalidInput", "ErrorTrajectoryDuration"
        for d, v, a in [(-1, 1, 1), ("inf", 1, 1), ("nan", 1, 1), (1, 1e9, 1), (1, 1, 9.99e-7), (1, "nan", 1)]:
            with self.subTest(d=d, v=v, a=a):
                self.rejected(d, v, a, invalid)
                self.rejected(d, v, a, too_long, error="expected ErrorInvalidInput")
        for requested in (-1, 9.99e-10, "inf", "nan"):
            self.rejected(1, 1, 1, invalid, requested)
        self.rejected(1, 1, 1, too_long, 7000.000000001)
        self.rejected(6999.000000000001, 1, 1, too_long)
        self.rejected(6999.000000000001, 1, 1, too_long, 100)
        self.rejected(6999.000000000001, 1, 1, "none", 100, "expected ErrorTrajectoryDuration")
        self.rejected(1, 1, 1, "none", 1)
        self.rejected(1, 1, 1, "none", 2, "rejected a feasible duration")

    def test_distance_and_peak_tolerances_are_relative(self):
        v = 999999999.0
        d = v * 6000
        t = d/v + 1
        self.verify(d, v, v, t, 1, v)
        self.verify(d, v, v, t, 1, math.nextafter(v, 0), "not at the full acceleration")
        self.verify(d, v, v, t, 1, v * (1 - 2**-48), "profile misses its target")
        self.verify(d, v, 999999999.5, t, 1, v * (1 + 2**-49), "peak over limit")
        # The peak may pass the limit by 8 roundings, not by 10.
        self.verify(3 + 2**-50 + 2**-51, 1, 1, 4, 1 + 8 * 2**-53, 1)
        self.verify(3 + 2**-50 + 2**-51, 1, 1, 4, 1 + 10 * 2**-53, 1, "peak over limit")

    def test_underflow_allowance_is_one_smallest_float(self):
        # A nonzero binary64 distance cannot give subnormal T*, so use a rational distance.
        eta = Q(1, 2**1074)

        def compare(t):
            return compare_ramp_time(t, eta**2, Q(1), Q(1))  # T* = 2η

        for n in (1, 3):
            check_optimal(n * eta, compare)
        for n in (0, 4):
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_optimal(n * eta, compare)


class PositionStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx pstate {case}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_state", cases, results)
            else:
                self.assertEqual(check("position_state", cases, results), 1)

    def test_nonzero_velocity_stationary_must_take_zero_time(self):
        # Bug caught: returning a return loop when already at (pf, vf).
        self.verify("0 1 1 1 1", "0 0 0 0 0 1")
        self.verify("0 1 1 1 1", "5e-324 0 0 0 0 1", "stationary")

    def test_subnormal_below_ramp_jumps_to_return_loop(self):
        # A displacement below D_ramp with velocities of the same sign takes a
        # return loop. Standing still is off by the whole move, although within
        # the end tolerance.
        self.verify("-5e-324 3 3 3 2", "3 0 3 -2 0 3")
        self.verify("-5e-324 3 3 3 2", "0 0 0 0 0 3", "further from the target than a rounding error")
        self.verify("-1e-320 3 3 3 2", "0 0 0 0 0 3", "misses its target")
        self.verify("5e-324 -3 -3 3 2", "3 0 3 2 0 -3")

    def test_plateau_and_diagnostics(self):
        case = "2 0 0 1 1"
        self.verify(case, "1 1 1 1 2 0")
        for fields, reason in [
            ("1 1 1 1 2 1", "reported"), ("1 -1 1 1 0 0", "negative"),
            ("1 1 1 2 4 0", "jerk"), ("2 0 2 1 4 0", "over limit"),
            ("1 0 1 1 1 0", "target"), ("1 1 0 1 1.5 1", "target"),
            ("nan 1 1 1 2 0", "nonfinite"), ("1 1 1 1 2", "width"),
            ("1 1 1 1 2 0\nx ok 1 1 1 1 2 0", "duplicate"),
        ]:
            with self.subTest(fields=fields):
                self.verify(case, fields, reason)

    def test_branch_boundaries(self):
        self.verify("0.5 0 1 1 1", "1 0 0 1 0.5 1")
        self.verify("1.5 0 0 1 1", "1 0.5 1 1 1.5 0")

    def test_reversal_reaches_target_behind(self):
        # Bug caught: refusing or mis-signing a move whose target velocity
        # and displacement require braking through zero velocity.
        self.verify("1 2 0 5 1", "3 0 1 -1 1 0")

    def test_position_error_allowance_grows_with_the_duration(self):
        case = "6998 0 0 1 1"
        self.verify(case, "1 6997 1 1 6998 0")
        # 4 * 2^-52 * v_max * T is about 7 ulps of 6998.
        short = 6997 - 16 * math.ulp(6997.)
        self.verify(case, f"1 {short!r} 1 1 {6998 - 16 * math.ulp(6998.)!r} 0", "target")

    def test_end_velocity_may_pass_the_limit_by_a_rounding_only(self):
        # The direct ramp 0 -> v_max, its time rounded up: the excess may be 2^-51 v_max, not more.
        for ulps, error in ((1, None), (4, "over limit")):
            r = 1 + ulps * math.ulp(1.)
            self.verify("0.5 0 1 1 1", f"{r!r} 0 0 1 {r * r / 2!r} {r!r}", error)

    def test_refuse_a_move_longer_than_7000_seconds(self):
        refusal = ("0 0 0 0 0 0", None, "ErrorTrajectoryDuration")
        # T* = 6999 + 1 = 7000 is accepted, one ulp more is not.
        self.verify("6999 0 0 1 1", "1 6998 1 1 6999 0")
        self.verify(f"{math.nextafter(6999., 1e9)!r} 0 0 1 1", *refusal)
        self.verify("-1e308 0 0 1 1", *refusal)
        self.verify("6999 0 0 1 1", refusal[0], "status", refusal[2])

    def test_total_time_cap_includes_all_three_phases(self):
        self.verify("1 0 0 1 1", "1 7000 1 0 0 0", "duration over limit")

    def test_negative_twice_peak_is_below_the_positive_root(self):
        self.assertEqual(compare_position_state_time(1, 0, -2, -1, 10, 1), -1)

    def test_reject_out_of_range_input(self):
        for case in ("0 2 0 1 1", "0 0 -2 1 1", "0 0 0 0 1", "0 0 0 1 0", "0 0 0 1e9 1",
                     "0 0 0 1 9e-7", "nan 0 0 1 1", "0 0 inf 1 1", "inf 0 0 1 1"):
            with self.subTest(case=case):
                self.verify(case, "0 0 0 0 0 0", status="ErrorInvalidInput")
                self.verify(case, "0 0 0 0 0 0", "Invalid|invalid|expected")


class ScurveChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        self.verify_row(f"{case} 0", f"ok {result} 0", error)

    def verify_row(self, case, row, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"move jerk {case}\n")
            results.write_text(f"move {row}\n")
            run = subprocess.run([sys.executable, check_profiles.__file__, "scurve", cases, results,
                                  "--strict"], text=True, capture_output=True)
            self.assertEqual(run.returncode, int(error is not None), run.stderr)
            if error:
                self.assertIn(error, run.stderr)

    def test_rounding_the_change_hides_a_violation_on_either_side(self):
        for sign in (-1, 1):
            # For Δv = 1, T* = 2, and t is at the edge of the bound. Shift T* away by less than an ulp of Δv.
            t = 2 + sign * Fraction(1, 2**48)

            def compare(change):
                return lambda probe: check_profiles.compare_ramp_time(probe, change, 1, 1)

            check_profiles.check_optimal(t, compare(Fraction(1)))
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_profiles.check_optimal(t, compare(1 - sign * Fraction(1, 2**100)))

    def test_errors_the_range_requires(self):
        zeros = "0 0 0 0 0"
        for case, error in (("0 1 1e9 1 0", "ErrorInvalidInput"), ("nan 1 1 1 0", "ErrorInvalidInput"),
                            ("0 1e9 1 1 0", "ErrorTrajectoryDuration")):
            self.verify_row(case, f"{error} {zeros}")
            self.verify_row(case, f"none {zeros}", f"expected {error}")
        self.verify_row("0 1 1 1 0", f"ErrorInvalidInput {zeros}", "invalid result status")
        self.verify_row("0 1 1 1 0", f"none {zeros}", "invalid result status")
        self.verify_row("0 1 1 1 3", f"none {zeros}", "expected zero duration placeholder")

    def test_bounds_are_relative(self):
        # Δv = 2⁻⁴⁰ needs r = 2⁻²⁰: missing it by one part in 2⁴⁰ is far below any fixed tolerance.
        change, r = 2.0**-40, 2.0**-20
        self.verify(f"0 {change} 1 1", f"{2*r} {r} 1 {change}")
        missed = change * (1 + 2.0**-40)
        self.verify(f"0 {missed} 1 1", f"{2*r} {r} 1 {change}", "profile misses")
        self.verify("0 1 1 1", f"{2 + 2.0**-47} {1 + 2.0**-48} 1 {(1 + 2.0**-48)**2}", "peak over limit")

    def test_zero_change_requires_exact_zero_even_with_underflow_allowance(self):
        case = "-2000 -2000 1e6 1e-6"
        self.verify("1e300 1e300 1 1", "0 0 0 1e300")
        self.verify(case, "0 0 0 -2000")
        self.verify(case, "5e-324 0 0 -2000", "stationary profile")

    def test_subnormal_change_cannot_be_dropped_before_taking_the_root(self):
        case = "0 -5e-324 1e-6 1e6"
        r = math.sqrt(math.ulp(0.0)) / 1000
        self.verify(case, f"{2*r} {r} -1e6 -5e-324")
        self.verify(case, "0 0 -1e6 0", "profile misses its target")

    def test_a_change_below_the_old_absolute_tolerance_has_to_happen(self):
        change = 2.0**-901
        r = math.sqrt(2) * 2.0**-451
        self.verify(f"0 {change} 1 1", f"{2*r} {r} 1 {r*r}")
        self.verify(f"0 {change} 1 1", f"{2*r} 0 1 0", "profile misses its target")

    def test_underflow_allows_one_subnormal_step_but_not_two(self):
        # A nonzero binary64 Δv gives a normal T*. Use rational Δv for T* = 2η.
        eta = Fraction(math.ulp(0.0))

        def compare(t):
            return check_profiles.compare_ramp_time(t, eta**2, 1, 1)

        for sign in (-1, 1):
            check_profiles.check_optimal((2 + sign) * eta, compare)
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_profiles.check_optimal((2 + 2*sign) * eta, compare)


def jerk_fields(r, h, c, k):
    x_end = ((k * r) * (r + h)) * ((2.0 * r + h) + c)
    return (r, h, c, k, x_end, 0.0, 0.0)


def floats(case):
    """A case as the checker reads it: binary64 inputs."""
    return tuple(map(float, case))


class PositionJerkChecker(unittest.TestCase):
    def test_enforces_exact_eight_ulp_bound_in_all_four_regimes(self):
        # Each case has exact dyadic T* = 4*r + 2*h + c in one of the four regimes:
        # 1. Triangular, no cruise: D = 2, v = 2, a = 2, j = 1 -> r=1, h=0, c=0, T*=4
        # 2. Triangular, cruise:    D = 4, v = 1, a = 2, j = 1 -> r=1, h=0, c=2, T*=6
        # 3. Trapezoidal, no cruise: D = 6, v = 4, a = 1, j = 1 -> r=1, h=1, c=0, T*=6
        # 4. Trapezoidal, cruise:   D = 8, v = 2, a = 1, j = 1 -> r=1, h=1, c=1, T*=7
        regimes = [
            ("triangular_no_cruise", (Q(2), Q(2), Q(2), Q(1), Q(0)), 1.0, 0.0, 0.0, 1.0, 4),
            ("triangular_cruise", (Q(4), Q(1), Q(2), Q(1), Q(0)), 1.0, 0.0, 2.0, 1.0, 6),
            ("trapezoidal_no_cruise", (Q(6), Q(4), Q(1), Q(1), Q(0)), 1.0, 1.0, 0.0, 1.0, 6),
            ("trapezoidal_cruise", (Q(8), Q(2), Q(1), Q(1), Q(0)), 1.0, 1.0, 1.0, 1.0, 7),
        ]
        for name, case, r, h, c, k, t_star in regimes:
            with self.subTest(regime=name):
                # Exact optimum passes.
                position_jerk_result(floats(case), "ok", jerk_fields(r, h, c, k))
                # +8 * 2^-52 * T* (via c, adjusting k to hit D) passes:
                # For triangular_no_cruise, bump r by +2 * 2^-52 * (T*/4) so T = T* * (1 + 8*2^-52).
                delta_ok = t_star * 8 * 2**-52
                delta_bad = t_star * 9 * 2**-52
                if name == "triangular_no_cruise":
                    # T = 4*r: +8 ulp on T is +2 ulp on r; scale k = 2/(2*r^3) stays <= 1.
                    r_ok = r + delta_ok / 4
                    k_ok = 2.0 / (2.0 * r_ok**3)
                    position_jerk_result(floats(case), "ok", jerk_fields(r_ok, 0.0, 0.0, k_ok))
                    r_bad = r + delta_bad / 4
                    k_bad = 2.0 / (2.0 * r_bad**3)
                    with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
                        position_jerk_result(floats(case), "ok", jerk_fields(r_bad, 0.0, 0.0, k_bad))
                else:
                    # T = 4*r + 2*h + c: adjust c (keeping k <= j) to test +8 vs +9 ulp directly.
                    c_ok = c + delta_ok
                    # Exact k to cover D with the slightly longer duration stays <= j = 1.
                    k_ok = float(case[0]) / (r * (r + h) * (2.0 * r + h + c_ok))
                    position_jerk_result(floats(case), "ok", jerk_fields(r, h, c_ok, k_ok))
                    c_bad = c + delta_bad
                    k_bad = float(case[0]) / (r * (r + h) * (2.0 * r + h + c_bad))
                    with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
                        position_jerk_result(floats(case), "ok", jerk_fields(r, h, c_bad, k_bad))

    def test_cli_enforces_eta_boundary_at_exact_optimum(self):
        # Exact T* = 4 for D=2, v=2, a=2, j=1 (r=1, h=c=0, k=1).
        # r = 1 + 8*2^-52 puts 4*r at T* + EPS*T*, so c adds exactly the eta term:
        # c = eta is on the bound, c = 2*eta is outside it.
        r = 1.0 + 8 * 2**-52
        k = 1.0 / r**3
        script = Path(__file__).resolve().parents[1] / "checks" / "check.py"
        with tempfile.TemporaryDirectory() as work:
            cases = Path(work) / "bound.case"
            results = Path(work) / "bound.out"
            cases.write_text("0 position 2.0 2.0 2.0 1.0 0.0\n")
            for multiple, accepted in ((1, True), (2, False)):
                fields = jerk_fields(r, 0.0, math.ulp(0.0) * multiple, k)
                results.write_text("0 ok " + " ".join(map(repr, fields)) + "\n")
                checked = subprocess.run(
                    [sys.executable, str(script), "position_jerk", str(cases), str(results)],
                    capture_output=True, text=True)
                if accepted:
                    self.assertEqual(checked.returncode, 0, checked.stderr)
                else:
                    self.assertEqual(checked.returncode, 1, checked.stdout)
                    self.assertIn("duration outside the float optimality bound", checked.stderr)

    def test_rejects_just_beyond_eight_ulp_both_sides_on_irrational_optimum(self):
        # D = 1, v = 10, a = 10, j = 1 -> T* = 4 * (1/2)^(1/3) (irrational).
        case = (Q(1), Q(10), Q(10), Q(1), Q(0))
        probe = lambda t: compare_position_jerk_time(t, *case[:4])
        t_approx = Q(4 * (0.5 ** (1 / 3)))
        # Strictly above (1 + 8*2^-52)*T* + eta fails.
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(t_approx * (1 + EPS + Q(1, 2**52)), probe)
        # Strictly below (1 - 8*2^-52)*T* - eta fails.
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(t_approx * (1 - EPS - Q(1, 2**52)), probe)
        # Within 7*2^-52 passes.
        check_optimal(t_approx * (1 + Q(7, 2**52)), probe)
        check_optimal(t_approx * (1 - Q(7, 2**52)), probe)

    def test_zero_distance_and_underflow_eta_term(self):
        # D = 0 accepts all zeros and rejects any nonzero duration (even <= eta).
        zero_case = (Q(0), Q(1), Q(1), Q(1), Q(0))
        position_jerk_result(floats(zero_case), "ok", jerk_fields(0.0, 0.0, 0.0, 0.0))
        with self.assertRaisesRegex(ValueError, "invalid stationary profile"):
            position_jerk_result(floats(zero_case), "ok", jerk_fields(0.0, 0.0, float(ETA), 0.0))

        # Subnormal T* = eta/2: check_optimal accepts 0 and eta, rejects 2*eta.
        tiny_opt = ETA / 2
        cmp_tiny = lambda t: int(t > tiny_opt) - int(t < tiny_opt)
        check_optimal(Q(0), cmp_tiny)
        check_optimal(ETA, cmp_tiny)
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(2 * ETA, cmp_tiny)

    def test_subnormal_distance_and_range_corners(self):
        # Smallest positive subnormal D = 2^-1074 with j = 1e6 (triangular no-cruise).
        d_sub = math.ulp(0.0)
        j = 1e6
        r = math.cbrt(d_sub * 2.0**600 / (2.0 * j)) * 2.0**-200
        position_jerk_result((d_sub, 1e-6, 1e-6, j, 0.0), "ok", jerk_fields(r, 0.0, 0.0, j))
        # Naive pow(x, 1/3) loses accuracy on scaled subnormals and is rejected.
        r_pow = (d_sub * 2.0**600 / (2.0 * j)) ** (1.0 / 3.0) * 2.0**-200
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            position_jerk_result((d_sub, 1e-6, 1e-6, j, 0.0), "ok", jerk_fields(r_pow, 0.0, 0.0, j))
        # Just under the 7000 s cap: D = 6999, v = 1, a = 1e6, j = 1e6.
        r_c = math.sqrt(1.0 / j)
        c_c = 6999.0 - 2.0 * r_c
        position_jerk_result((6999.0, 1.0, 1e6, j, 0.0), "ok", jerk_fields(r_c, 0.0, c_c, j))

    def test_rejects_a_short_move_that_stands_still(self):
        # The right times for D = 9e-9, once at the full jerk and once at jerk 0: 9e-9 short is all of the move.
        case, r = (9e-9, 1.0, 1.0, 1e-6, 0.0), 0.16509636244473133
        position_jerk_result(case, "ok", jerk_fields(r, 0.0, 0.0, 1e-6))
        with self.assertRaisesRegex(ValueError, "profile misses its target"):
            position_jerk_result(case, "ok", jerk_fields(r, 0.0, 0.0, 0.0))

    def test_requires_the_stated_error_outside_the_range(self):
        zeros = (0.0,) * 7
        inputs = [
            ((-1.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((math.inf, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1e9, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, math.nextafter(1e-6, 0.0), 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, 1.0, math.nan), "ErrorInvalidInput"),
            # T* = D/v + 2 for a = j = v = 1: just above 7000 s, and far above.
            ((math.nextafter(6998.0, math.inf), 1.0, 1.0, 1.0), "ErrorTrajectoryDuration"),
            ((1e300, 1e8, 1e8, 1e8), "ErrorTrajectoryDuration"),
        ]
        for values, error in inputs:
            with self.subTest(inputs=values):
                case = (*values, 0.0)
                position_jerk_result(case, error, zeros)
                with self.assertRaisesRegex(ValueError, "expected " + error):
                    position_jerk_result(case, "ok", zeros)
        # T* = 7000 s exactly is still accepted.
        position_jerk_result((6998.0, 1.0, 1.0, 1.0, 0.0), "ok", jerk_fields(1.0, 0.0, 6996.0, 1.0))


def brake_fields(v, a, phases):
    """Replay the CLI's unfused endpoint calculation for a candidate profile."""
    fields = []
    for d, j in phases + [(0.0, 0.0)] * (4 - len(phases)):
        fields.extend((d, j))
        next_a = a + j * d
        v = v + (a + next_a) * (d * 0.5)
        a = next_a
    return (*fields, v, a)


class BrakeChecker(unittest.TestCase):
    def verify(self, case, phases, error=None, judge=brake_motion):
        """brake_motion judges the least time also for phases that are not at full jerk, which reach its exact edge."""
        fields = brake_fields(*case[:2], phases)
        inputs = tuple(map(Q, case))
        if error:
            with self.assertRaisesRegex(ValueError, error):
                judge(inputs, "ok", fields)
        else:
            judge(inputs, "ok", fields)

    def test_wrong_brakes_of_the_attacks_are_refused(self):
        # tests/attacks/brake: both are within every bound that is relative to the limits.
        v0 = 2.0**-24
        case, ramp = (v0, 0, 1, 1, 999999999), 2.0**-12
        self.verify(case, [(ramp, -1.0), (0.0, 0.0), (ramp, 1.0)], judge=brake_result)
        for name, phases in (("coasts", [(ramp, 0.0), (0.0, 0.0), (ramp, 0.0)]),
                             ("accelerates", [(ramp, 1.0), (0.0, 0.0), (ramp, -1.0)])):
            with self.subTest(name):
                self.verify(case, phases)
                self.verify(case, phases, "misses rest for its size", judge=brake_result)

    def test_a_stop_is_a_ramp_a_hold_and_a_ramp_at_full_jerk(self):
        case = (-1, 0, 2, 1, 2)
        self.verify(case, [(1.0, 1.0), (0.0, 0.0), (1.0, -1.0)], judge=brake_result)
        self.verify(case, [(1.0, 1.0), (1.0, -1.0)], "not at full jerk", judge=brake_result)

    def test_all_regimes_accept_the_relative_limit_and_reject_one_more_unit(self):
        for sign in (-1.0, 1.0):
            for case, phases, optimum in [
                ((-0.5*sign, sign, 1, 1, 1), [(1.0, -sign)], 1.0),
                ((-sign, 0, 2, 1, 2), [(1.0, sign), (1.0, -sign)], 2.0),
                ((-1.5*sign, 0, 1, 1, 2), [(1.0, sign), (0.5, 0.0), (1.0, -sign)], 2.5),
            ]:
                for n in (-9, -8, 0, 8, 9):
                    with self.subTest(case=case, n=n):
                        delta = n * 2**-52 * optimum
                        if delta < 0 and len(phases) == 3:
                            # Shorten the hold: the acceleration still ends at zero.
                            candidate = [phases[0], (phases[1][0] + delta, 0.0), phases[2]]
                        elif delta < 0:
                            candidate = [(1.0 + delta, phases[0][1])] + phases[1:]
                        else:
                            candidate = phases + [(delta, 0.0)]
                        self.verify(case, candidate, "float optimality bound" if abs(n) > 8 else None)

    def test_strict_cli_accepts_exact_four_eta_boundary_and_rejects_five(self):
        # T* = 1. A separate phase preserves the additive term in the real sum.
        d1 = 1.0 + 8 * 2**-52
        script = Path(__file__).resolve().parents[1] / "checks" / "check.py"
        with tempfile.TemporaryDirectory() as work:
            cases = Path(work) / "bound.case"
            results = Path(work) / "bound.out"
            cases.write_text("0 brake -0.5 1.0 1.0 1.0 1.0\n")
            for n in (4, 5):
                fields = brake_fields(-0.5, 1.0, [(d1, -1.0), (n * math.ulp(0.0), 0.0)])
                results.write_text("0 ok " + " ".join(map(repr, fields)) + "\n")
                checked = subprocess.run(
                    [sys.executable, script, "brake", cases, results, "--strict"],
                    capture_output=True, text=True)
                # The fourth phase breaks the clauses `stops` and `full_jerk`, which are judged after the time.
                self.assertEqual(checked.returncode, 1, checked.stderr)
                self.assertIn("float optimality bound" if n > 4 else "for its size", checked.stderr)
                self.verify((-0.5, 1, 1, 1, 1), [(d1, -1.0), (n * math.ulp(0.0), 0.0)],
                            "float optimality bound" if n > 4 else None)

    def test_rejects_short_and_long_times_hidden_by_rounding_the_square_root(self):
        # T* = 2 sqrt(|v0|). Rounding sqrt first can move the acceptance boundary.
        for sign in (-1, 1):
            v0 = math.nextafter(1.0, 1.0 - sign)
            ramp = 1.0 + sign * 8 * 2**-52
            self.verify((-v0, 0, 2, 1, 2), [(ramp, 1.0), (ramp, -1.0)], "float optimality bound")
            ramp = 1.0 + sign * 7 * 2**-52
            self.verify((-v0, 0, 2, 1, 2), [(ramp, 1.0), (ramp, -1.0)])

    def test_stationary_profile_requires_zero_time_even_with_underflow_allowance(self):
        self.verify((0, 0, 1, 1, 1), [])
        self.verify((0, 0, 1, 1, 1), [(math.ulp(0.0), 0.0)], "invalid stationary profile")

    def test_rounded_root_at_cap_must_not_hide_a_one_ulp_hold(self):
        # sqrt(1 + e) rounds to 1, but the exact plateau gives T* = 2 + e.
        e = math.ulp(1.0)
        case = (-(1 + e), 0, 1, 1, 2)
        ramps = [(1.0, 1.0), (1.0, -1.0)]
        # (1 + 8e) T* = 2 + 17e + 8e². Keep the low terms in separate phases.
        for n in (8, 9):
            self.verify(case, ramps + [(17*e, 0.0), (n*e*e, 0.0)],
                        "float optimality bound" if n > 8 else None)

    def test_subnormal_optimum_allows_four_eta_on_both_sides(self):
        # At v0 = 0 and j = 1, T* = (1 + sqrt(2)) |a0|.
        eta = math.ulp(0.0)
        self.verify((0, eta, 1, 1, 1), [])
        for n in (5, 6, 13, 14):
            with self.subTest(n=n):
                # T* ≈ 9.657 eta, so integer multiples 6 through 13 are allowed.
                self.verify((0, 4*eta, 1, 1, 1), [(n*eta, 0.0)],
                            "float optimality bound" if n in (5, 14) else None)

    def test_range_corners_and_tight_headroom(self):
        v_max, a_max, j = 2**28, 2**16, 2**26  # exact ramp: the limit allows no rounding
        ramp = a_max / j
        hold = v_max / a_max - ramp
        self.verify((-v_max, 0, a_max, j, v_max), [(ramp, j), (hold, 0.0), (ramp, -j)])
        self.verify((0.5, 1.0, 2, 1, 1), [(2.0, -1.0), (1.0, 1.0)])

    def test_states_at_the_speed_limit_that_slow_down_already_can_stop(self):
        for sign in (1, -1):
            self.verify((sign, -sign, 1, 1, 1), [(0.5, 0.0), (1.0, sign)])
            # -2 is the most: the velocity just reaches the other limit when the acceleration is gone.
            self.verify((sign, -2*sign, 3, 1, 1), [(3.0, sign), (1.0, -sign)])

    def test_rejections_name_the_error(self):
        empty = (0.0,) * 10
        for case, error in [
            ((-1e6, 0.0, 1e-6, 1e6, 1e6), "ErrorTrajectoryDuration"),
            ((-7000.0, 0.0, 1.0, 1e8, 1e4), "ErrorTrajectoryDuration"),
            ((0.0, 0.0, 1e9, 1.0, 1.0), "ErrorInvalidInput"),
            ((0.0, 0.0, 1.0, 1.0, 5e-7), "ErrorInvalidInput"),
            ((2.0, 0.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, math.ulp(0.0), 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, -math.nextafter(2.0, 3.0), 3.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((-1.0, math.nextafter(2.0, 3.0), 3.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((math.inf, 0.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
        ]:
            with self.subTest(case=case):
                brake_result(case, error, empty)
                with self.assertRaisesRegex(ValueError, "expected " + error):
                    brake_result(case, "ok", empty)


class SyncReference(unittest.TestCase):
    def test_rest_to_rest_is_max_of_fastest(self):
        # Catches taking e.g. the sum, or the first axis, instead of the slowest axis.
        axes = [REST, (0.25, 0, 0, 0, 0, 1, 1, 1), (2, 0, 0, 0, 0, 2, 1, 1)]
        t_sync, t_max = sync.t_sync(axes)
        self.assertAlmostEqual(t_sync, t_max, places=12)
        self.assertAlmostEqual(
            t_sync, max(float(sync.axis_t_star(axis)) for axis in axes), places=12)

    def test_blocked_interval_pushes_beyond_max(self):
        # A blocked duration: axis 1 blocks (0, 4), axis 2 has T* ~= 3.17,
        # so T_sync = 4 > max T*. Catches assuming feasible sets are upward closed.
        t_sync, t_max = sync.t_sync([BLOCKED, REST])
        self.assertLess(t_max, 3.2)
        self.assertAlmostEqual(t_sync, 4.0, places=9)

    def test_feasibility_matches_spec_gap(self):
        # Catches an envelope test that admits the (0, 4) velocity-endpoint gap.
        self.assertTrue(sync.sync_feasible(0, BLOCKED))
        for t in (1, 2, 3):
            self.assertFalse(sync.sync_feasible(t, BLOCKED), t)
        self.assertTrue(sync.sync_feasible(4, BLOCKED))

    def test_identical_states_have_zero_sync(self):
        t_sync, t_max = sync.t_sync([BLOCKED, BLOCKED])
        self.assertEqual((t_sync, t_max), (0.0, 0.0))


class SyncChecker(unittest.TestCase):
    CASE = "x sync 2 0 0 1 0 1 1 1 1 1 0 0 0 0 1 1 1"
    GOOD = "x 0 4 0 0 1 1 0 0"  # duration, then (p, v, a) per axis

    def differs(self, case, result):
        return sync.against_ruckig("sync", [case], [result], show=0)

    def test_accepts_matching_duration_and_endpoints(self):
        self.assertEqual(self.differs(self.CASE, self.GOOD), 0)

    def test_rejects_wrong_duration_and_endpoints(self):
        # Each bad line names a bug it catches: wrong sync time, or an axis
        # not finishing on its target position / velocity / acceleration.
        for bad in ("x 0 3.17 0 0 1 1 0 0",
                    "x 0 4 0.5 0 1 1 0 0",
                    "x 0 4 0 0.5 1 1 0 0",
                    "x 0 4 0 0 0 1 0 0",
                    "x -1 4 0 0 1 1 0 0"):
            self.assertEqual(self.differs(self.CASE, bad), 1, bad)

    def test_known_identical_state_difference_is_narrow(self):
        case = "x sync 1 0 0 1 0 1 1 1 1"
        self.assertEqual(self.differs(case, "x 0 4 0 0 1"), 0)
        # The same 4 s from a non-identical case, or a different duration, must fail.
        self.assertEqual(self.differs(case, "x 0 5 0 0 1"), 1)
        self.assertEqual(self.differs(self.CASE, "x 0 4 0 0 1 1 0 0"), 0)

    def test_mismatched_ids_and_numbers_that_are_none_fail(self):
        with self.assertRaises(ValueError):
            self.differs(self.CASE, "x 0 nan 0 0 1 1 0 0")
        with self.assertRaises(ValueError):
            self.differs(self.CASE, "y 0 4 0 0 1 1 0 0")
        with self.assertRaises(ValueError):
            sync.against_ruckig("sync", [], [])


class OtherOracles(unittest.TestCase):
    """The duration, the end and the code of Ruckig's answer, each wrong once, and the known differences only as they are."""

    def differs(self, program, case, result):
        return sync.against_ruckig(program, [f"x {case}"], [f"x {result}"], show=0)

    def test_wrong_answers_differ(self):
        for program, case, good, bad in (
                ("position", "position 1 1 1 0 0", "0 2 1 1", ("0 2.1 1 1", "0 2 1.1 1", "0 2 1 1.1", "-1 2 1 1")),
                ("position", "position 0 1 1 0 0", "0 0 0 0", ("0 1e-9 0 0",)),
                ("scurve", "jerk 0 1 1 1 0", "0 2 1 1", ("0 2.1 1 1", "0 2 1.1 1", "0 2 1 1.1", "-1 2 1 1")),
                ("position_jerk", "position 2 2 1 1 0", "0 4 1 2", ("0 4.1 1 2", "0 4 2.1 2", "0 4 1 2.1", "-1 4 1 2")),
                ("brake", "brake 0 1 1 1 1", "0 2.414213562373095 0 0", ("0 2.5 0 0", "-1 2.414213562373095 0 0")),
                ("velocity_state", "vstate 0 -2 -1.5 -1 10 1", "0 1 -1 -1.5",
                 ("0 1.1 -1 -1.5", "0 1 -1.1 -1.5", "0 1 -1 -1.4", "-1 1 -1 -1.5")),
                ("position_state", "pstate 1 0 0 1 1", "0 2 0 1", ("0 2.1 0 1", "0 2 0.1 1", "0 2 0 1.1", "-110 2 0 1")),
                ("position_state_feasible", "pstate 1 0 0 1 1 3", "0 3 0 1", ("0 2 0 1", "0 3 0.1 1", "0 3 0 1.1", "-1 3 0 1")),
                ("position_jerk_state", "pjstate 0 1 1 1 2 1", "0 0 1 0",
                 ("0 1e-13 1 0", "-1 0 1 0", "0 0 2 0", "0 0 1 1", "0 5.65685424949238 1 0", "-1 5.65685424949238 -1 0")),
                ("position_jerk_state", "pjstate 0 1 1 1 2 1", "0 5.6568542494923797 -0.99999999999999967 0",
                 ("-1 5.6568542494923797 -0.99999999999999967 0",)),
                ("position_jerk_state", "pjstate 0.5 1 1 1 2 1", "0 0.5 1 0.5", ("0 0.500000000001 1 0.5",)),
                ("position_jerk_general", "pjgeneral 0 0 1 0 1 1 1 1", "0 4 0 0",
                 ("0 3 0 0", "0 4 1 0", "-1 4 0 0", "0 4 0 1"))):
            with self.subTest(program=program, case=case):
                self.assertEqual(self.differs(program, case, good), 0)
                for answer in bad:
                    self.assertEqual(self.differs(program, case, answer), 1, answer)

    def test_what_is_no_case_and_no_least_time_is_refused(self):
        for case in ("pjstate 1 0 0 1 inf 1", "pjstate inf 0 0 1 1 1", "pjstate 1 2 0 1 1 1", "pjstate 1 0 0 1 1 0", "pstate 1 0 0 1 1 1"):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.differs("position_jerk_state", case, "0 4 0 1")
        with mock.patch.object(sync, "pjgeneral_t_star", return_value=sync.Decimal(-1)), self.assertRaisesRegex(ValueError, "negative"):
            self.differs("position_jerk_general", "pjgeneral 0 0 1 0 1 1 1 1", "0 4 0 0")


if __name__ == "__main__":
    unittest.main()
