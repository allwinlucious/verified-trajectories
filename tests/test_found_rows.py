"""Inputs on which a program, or the pinned Ruckig, once surprised: each row asked again.

The programs are those in build/bins, where CI's Rattle job copies them, and Ruckig's harness is
build/stress/ruckig-harness. Without them the tests are skipped.
"""
import math
import os
import subprocess
import sys
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import stress  # noqa: E402
from common import INVALID, TOO_LONG, compare_ramp_time, down, numbers, pjgeneral_bounds, pjgeneral_phases, up  # noqa: E402
from phases import integrate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BINARY = os.environ.get("POSITION_JERK_GENERAL", str(ROOT / "build" / "bins" / "position_jerk_general"))
RUCKIG = str(ROOT / "build" / "stress" / "ruckig-harness")
BINS = ROOT / "build" / "bins"
CLOSED_FORM = ("velocity", "position", "scurve", "position_jerk", "brake")
needs_binary = unittest.skipUnless(os.access(BINARY, os.X_OK), "no binary in build/bins")
needs_ruckig = unittest.skipUnless(os.access(RUCKIG, os.X_OK), "no Ruckig harness in build/stress")


def words(text):
    return tuple(map(float, text.split()))


def solve(*cases):
    """The rows that position_jerk_general answers, as tokens."""
    lines = "".join(f"{i} pjgeneral {' '.join(map(repr, case))}\n" for i, case in enumerate(cases))
    run = subprocess.run([BINARY], input=lines, text=True, capture_output=True, timeout=60, check=True)
    rows = {row.split()[0]: row.split()[1:] for row in run.stdout.splitlines()}
    return [rows[str(i)] for i in range(len(cases))]


def exact_time(case, tokens):
    """Of the binary64 words that the row stands for, not of its 17 digits."""
    return sum(t for t, _ in pjgeneral_phases(case, map(float, tokens[1:])))


def state_at(case, tokens, t):
    """Exact (displacement, speed, acceleration) of an answer t seconds after it starts."""
    spent = []
    for length, jerk in pjgeneral_phases(case, map(float, tokens[1:])):
        spent.append((min(t, length), jerk))
        t -= spent[-1][0]
    *_, (_, _, x, speed, acc, _) = integrate(spent, Q(0), Q(case[1]), Q(case[2]))
    return x, speed, acc


def checked(case):
    """The exact duration of an answer that the strict checker accepts."""
    tokens = solve(case)[0]
    check.position_jerk_general_result(case, tokens[0], numbers(tokens[1:]))
    return exact_time(case, tokens)


# Exact ties at switches that are square roots.
ROOT_TIES = ("14.25 -1.75 3 1.25 0 3.75 4 1",  # speed limit reached, cruise of length 0
             "-0.25 -0.625 0 -0.375 0 1 1 1",  # acceleration limit reached, hold of length 0
             "-0.40625 -0.046875 0 -0.453125 0 1.265625 0.5 0.5",
             "0.31805419921875 -7.5 384 -16.96875 -480 16.96875 768 16384")
RUCKIG_CRASHES = ("2.25 -1.5 6 3.75 0 4 6 8",
                  "0 0 0.29392494472798963 0 0.29392494472798963 1000 0.29392494472798963 0.00494")


@needs_binary
class Solver(unittest.TestCase):
    def test_square_root_ties(self):
        import second_method as second

        for text in ROOT_TIES:
            case = words(text)
            status, *fields = solve(case)[0]
            self.assertEqual(status, "ok")
            with localcontext() as ctx:
                ctx.prec = 80
                time, best = second.dec(exact_time(case, [status, *fields])), +second.level_search(case)[0]
                self.assertLessEqual(abs(time - best), best/2**52, text)

    def test_seven_thousand_seconds_to_1e_300(self):
        rows = solve(*(words(f"6998 {u} 0 {u} 0 1 2 1") for u in ("1e-300", "0", "-1e-300")))
        self.assertEqual([row[0] for row in rows], ["ok", "ok", TOO_LONG])
        # Over 7000 s by 2^-3185: the subnormal start acceleration cancels to first and second order.
        case = "68.3560791015625 0.009765625 -1.5e-323 0.0086669921875 0 0.009765625 0.004150390625 0.0001220703125"
        rows = solve(words(case), words(case.replace("-1.5e-323", "0")))
        self.assertEqual([row[0] for row in rows], [TOO_LONG, "ok"])

    def test_past_a_jump_by_a_rounding(self):
        """The last ramp ends at the speed limit. Past the jump the target needs a detour of 16.7 s, but within a
        rounding error of the move, 2.8e-13, the short motion is an answer too."""
        near = words("-92.25 -10.75 1.5 -13 0 13 1.5 0.5")
        for case, time in ((near, 9), ((near[0], up(near[1]), *near[2:]), 9),
                           ((near[0], near[1] + 1e-9, *near[2:]), 77/3)):
            self.assertAlmostEqual(float(checked(case)), time, 7)

    def test_replanning_is_refused_for_a_rounding(self):
        """Rest to rest over 2 m with V = A = J = 1, replanned every 1 ms. From 1 s to 2 s the exact motion settles at
        exactly the speed limit, so rounding its state puts about half of those steps past it, by less than a unit."""
        move = words("2 0 0 0 0 1 1 1")
        plan = solve(move)[0]
        states = []
        for k in range(1, 4000):
            x, speed, acc = state_at(move, plan, Q(k, 1000))
            states.append((2 - float(x), float(speed), float(acc), 0., 0., 1., 1., 1.))
        refused = [x for x, row in zip(states, solve(*states)) if row[0] != "ok"]
        self.assertIn(words("1.8328328335 0.5009995 0.999 0 0 1 1 1"), refused)
        self.assertGreater(len(refused), 100)
        for case in refused:
            # Within every limit, but the speed at which it settles is past the limit by at most one unit.
            u, b = map(Q, case[1:3])
            self.assertTrue(abs(u) <= 1 and abs(b) <= 1, case)
            self.assertTrue(0 < abs(u + b*abs(b)/2) - 1 <= Q(math.ulp(1.0)), case)

    def test_replanning_towards_a_moving_target(self):
        """1 m from rest to 0.5 m/s with V = A = J = 1, after 0.813 s: 1.6116 s are left. The rounded state just misses
        the target on the way, and the least time for it is 4.648 s."""
        case = words("0.9104387005847749 0.3304840985859192 0.8117328550504266 0.5 0 1 1 1")
        self.assertAlmostEqual(float(checked(case)), 1.611580872038848, 6)
        self.assertAlmostEqual(float(pjgeneral_bounds(tuple(map(Q, case)))[0]), 4.648060833182306, 12)

    def test_a_state_on_a_motion_can_be_outside_the_accepted_inputs(self):
        """0.1875 s before the end of a motion to v = a = 1. The spec asks for room for every displacement, so this is
        ErrorInvalidInput although the rest of the motion is within the limits."""
        case = words("0.1710205078125 0.830078125 0.8125 1 1 1 1 1")
        self.assertEqual(solve(case)[0][0], INVALID)
        t, (d, u, b) = Q(3, 16), map(Q, case[:3])
        self.assertEqual((u*t + b*t*t/2 + t**3/6, u + b*t + t*t/2, b + t), (d, 1, 1))

    def test_answers_where_ruckig_crashes(self):
        for text in RUCKIG_CRASHES:
            checked(words(text))
            self.assertEqual(solve(words(text))[0][0], "ok")


def ruckig(case):
    """(duration, (p, v, a) at its end, (v, a) at its middle) as the harness gives them, or None where it crashes."""
    d, u, b, w, f, v, a, j = case
    line = f"0 modes 1 position Time 1 0 {u!r} {b!r} {d!r} {w!r} {f!r} {v!r} {a!r} {j!r}\n"
    run = subprocess.run([RUCKIG], input=line, text=True, capture_output=True, timeout=5)
    if run.returncode:
        return None
    _, _, duration, _, *answer = run.stdout.split()
    return float(duration), tuple(map(float, answer[:3])), tuple(map(float, answer[-2:]))


@needs_binary
@needs_ruckig
class Ruckig(unittest.TestCase):
    """The pinned Ruckig through its public API. A failure here means that Ruckig changed."""

    def test_crashes(self):
        for text in RUCKIG_CRASHES:
            self.assertIsNone(ruckig(words(text)))

    def test_slower(self):
        for text, least_time, found in (
                ("0 120 0 120 0 136 1 1", 0, 482),  # the start is the target
                ("0 0 0 0 -5e-05 1 1 1", 0.00021951563445247937, 0.00023862712813894335),
                ("-264952 30752 -8448 -40768 1536 65600 10239.999999999996 1024", 13.75, 19.252295441430125)):
            case = words(text)
            self.assertAlmostEqual(float(exact_time(case, solve(case)[0])), least_time, 12)
            self.assertAlmostEqual(ruckig(case)[0], found, 12)

    def test_replanning_past_the_limit_by_a_rounding(self):
        """After 1 s of 2 m from rest with V = A = 1 and J = 10. 2.1 s are left; the binary refuses this state and
        Ruckig takes 3 s."""
        case = words("1.5483333333333333 0.9500000000000001 0.9999999999999998 0 0 1 1 10")
        self.assertEqual(solve(case)[0][0], INVALID)
        self.assertAlmostEqual(ruckig(case)[0], 3.0, 9)

    def test_quicker_by_missing_the_target(self):
        case = words("0 0.0006 0 -0.0006 1 1 1 20000000")
        duration, end, middle = ruckig(case)
        self.assertLess(duration, exact_time(case, solve(case)[0]))
        # Only the position is off by more than the program's proved bounds; speed, acceleration and limits hold.
        d, _, _, w, f, v, a, _ = map(Q, case)
        x, speed, acc = map(Q, end)
        self.assertGreater(abs(x - d), v*Q(duration)/2**43)
        self.assertLessEqual(abs(speed - w), v/2**43)
        self.assertLessEqual(abs(acc - f), a/2**43)
        self.assertLessEqual(abs(middle[0]), v*(1 + Q(1, 2**43)))
        self.assertLessEqual(abs(middle[1]), a*(1 + Q(1, 2**43)))


@unittest.skipUnless(all((BINS / name).exists() for name in CLOSED_FORM), "no binaries in build/bins")
class ClosedForm(unittest.TestCase):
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
        """Below 2^-74 `position` returns the optimal duration with r = k = 0: the spec's tolerance of the target is
        2^-74 there."""
        row = self.ask("position", "position", down(2.0**-74), 1, 1, 0, 0)
        self.assertGreater(float(row[1]), 0)
        self.assertEqual(list(map(float, row[2:5])), [0, 0, 0])
        self.assertGreater(float(self.ask("position", "position", up(2.0**-74), 1, 1, 0, 0)[4]), 0)


if __name__ == "__main__":
    unittest.main()
