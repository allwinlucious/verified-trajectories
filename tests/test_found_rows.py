"""Inputs on which a program, or the pinned Ruckig, once surprised: each row asked again.

The programs are those in build/bins, where CI's Rattle job copies them, and Ruckig's harness is
build/stress/ruckig-harness. Without them the tests are skipped.
"""
import math
import os
import random
import subprocess
import sys
import unittest
from decimal import localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "checks"))
import cases  # noqa: E402
import check  # noqa: E402
import common  # noqa: E402
import range_test  # noqa: E402
import stress  # noqa: E402
from common import INVALID, KINDS, PROGRAM, TOO_LONG, compare_ramp_time, down, numbers, pjgeneral_bounds, pjgeneral_phases, up  # noqa: E402
from phases import integrate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BINARY = os.environ.get("POSITION_JERK_GENERAL", str(ROOT / "build" / "bins" / "position_jerk_general"))
RUCKIG = str(ROOT / "build" / "stress" / "ruckig-harness")
BINS = ROOT / "build" / "bins"
CLOSED_FORM = ("velocity", "position", "position_jerk", "brake")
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
        rows, lost, _ = stress.answers(BINS / PROGRAM.get(program, program), [stress.line(program, 0, case)], 60)
        self.assertFalse(lost)
        stress.check_row(program, case, rows["0"])
        return rows["0"]

    def test_the_duration_of_fastest_may_be_refused_as_a_requested_one(self):
        x = (0.81, 0.9, 1, 0)
        t = float(self.ask("position", "position", *x, 0)[1])
        self.assertEqual(self.ask("position", "position", *x, t)[0], "none")
        self.assertLess(compare_ramp_time(Q(t), *map(Q, x[:3])), 0)
        # The contract of rattle/velocity promises a profile there, and gets one.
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

    def test_a_tiny_distance_is_answered_with_a_profile_that_moves(self):
        """Below 2^-74 the optimal duration with r = k = 0 is no answer: `position` has to move."""
        for d in (down(2.0**-74), up(2.0**-74), 1e-300, 5e-324):
            self.assertGreater(float(self.ask("position", "position", d, 1, 1, 0, 0)[4]), 0)
            self.assertLess(float(self.ask("scurve", "jerk", 0, -d, 1, 1, 0)[4]), 0)


SIGNED = {"position_state": 3, "velocity_state": 4, "position_jerk_state": 3}  # the columns that a mirror image negates
# (program, input, the duration of the direct ramp, the least time). The target is past the ramp by a rounding.
PAST_THE_JUMP = (
    ("position_state", (0.015, 0.1, 0.2, 1.0, 1.0), 0.1, 0.5),
    ("position_state", (-9.39746743502736e-06, -0.00026120511167668383, -0.00012188222767973772,
                        0.0003630657874363625, 0.002839745565008071), 0.04906174895163544, 0.22074223917807767),
    ("velocity_state", (0.0, 0.1, 0.015, 0.2, 1.0, 1.0), 0.1, 0.5),
    ("velocity_state", (5e-324, 5120.0, 219648.0, 11776.0, 11776.0, 256.0), 26.0, 106.0),
    ("position_jerk_state", (0.3, 0.1, 0.2, 1.0, 0.1, 0.1), 2.0, 6.23606797749979),
    ("position_jerk_state", (1300014803.3388999, 2182062.723002692, 4153116.445395728, 4153116.445395728,
                             10678001.716457067, 46.8079552473616), 410.41137710002704, 1202.5195957264375),
    ("position_state", (210.0, 1.0, 1.1, 2.0, 0.0005), 200, None),  # over 7000 s
    ("velocity_state", (0.0, 1.0, 210.0, 1.1, 2.0, 0.0005), 200, None),
)
# (program, input, the duration of Ruckig, the least time)
RUCKIG_SHORTER = (
    ("position_state", (0.7050781249999999, 0.0, 1.1875, 2.0, 1.0), 1.1875, 1.187500021073424),  # the least time leaves the direct ramp like a root
    ("position_jerk_state", (1e-18, 0.0, 0.0, 1.0, 1.0, 1.0), 0.0, 3.174802103936399e-06),  # Ruckig does not move
    ("position_state", (-8.68e-06, -1.0, -1.0, 1.0, 2e-06), 8.679945651124399e-06, 8.68e-06),  # lost digits
)
BELOW_THE_CAP = (23.365020751959076, 0.0, 0.0, 1.0, 1.9073486328129866e-06, 536870912.0001369)  # 7000 s but for 1.54e-12
MOVING = ("velocity_state", "position_jerk_general")
CLOCK = {"velocity_state": (1, 2, 1, 2, 2, 3), "position_state": (0, 1, 1, 1, 2), "position_jerk_state": (0, 1, 1, 1, 2, 3)}


def mirrored(program, x):
    return tuple(-v if i < SIGNED[program] else v for i, v in enumerate(x))


def backwards(program, x):
    """The same motion from its end to its start, which takes as long."""
    if program == "velocity_state":
        return -x[2], x[3], -x[0], x[1], *x[4:]
    return x[0], x[2], x[1], *x[3:]


def in_other_units(program, x, length, clock):
    """The case with every length times 2^length and every time times 2^clock, or None where that rounds a number or takes a limit
    out of its range."""
    y = tuple(math.ldexp(v, length - k * clock) for v, k in zip(x, CLOCK[program]))
    exact = all(math.ldexp(w, k * clock - length) == v for v, w, k in zip(x, y, CLOCK[program]))
    limits = y[-(3 if program == "position_jerk_state" else 2):]
    return y if exact and all(1e-6 <= limit < 1e9 for limit in limits) else None


class LeastTimes(unittest.TestCase):
    """The references that the strict checker decides with."""
    COMPARE = {"velocity_state": common.compare_velocity_state_time, "position_state": common.compare_position_state_time,
               "position_jerk_state": common.compare_position_jerk_state_time}
    LEAST = {"velocity_state": common.velocity_state_t_star, "position_state": common.position_state_t_star,
             "position_jerk_state": common.position_jerk_state_t_star_dec}

    def test_known_ones(self):
        for program, x, shorter, best in PAST_THE_JUMP + RUCKIG_SHORTER:
            with self.subTest(program=program, x=x):
                self.assertLess(self.COMPARE[program](Q(shorter), *map(Q, x)), 0)
                if best is None:
                    self.assertLess(self.COMPARE[program](common.T_HI, *map(Q, x)), 0)
                else:
                    self.assertAlmostEqual(float(self.LEAST[program](*x)), best, delta=1e-15 * best)
        self.assertGreaterEqual(common.compare_position_jerk_state_time(common.T_HI, *map(Q, BELOW_THE_CAP)), 0)
        self.assertAlmostEqual(float(7000 - common.position_jerk_state_t_star(*BELOW_THE_CAP)), 1.540e-12, delta=1e-15)

    def test_every_form_takes_as_long(self):
        rng = random.Random(1)
        known = {program: [x for name, x, *_ in PAST_THE_JUMP + RUCKIG_SHORTER if name == program] for program in SIGNED}
        drawn = {"velocity_state": range_test.velocity_state_random_cases(rng, 60), "position_state": range_test.position_state_random_cases(rng, 60),
                 "position_jerk_state": [args for _, args in cases.position_jerk_state_cases(60)][-60:]}
        for program, compare in self.COMPARE.items():
            seen = 0
            for x in known[program] + drawn[program]:
                if stress.error_of(program, KINDS[program], x):
                    continue
                probe = Q(float(self.LEAST[program](*x)))
                want = compare(probe, *map(Q, x))
                forms = [(mirrored(program, x), 1), (backwards(program, x), 1), (in_other_units(program, x, 3, 2), 4)]
                for y, factor in forms:
                    if y:
                        seen += 1
                        self.assertEqual(compare(probe * factor, *map(Q, y)), want, (program, x, y))
            self.assertGreater(seen, 100, program)


@unittest.skipUnless(all((BINS / name).exists() for name in MOVING), "no binaries in build/bins")
class MovingStates(unittest.TestCase):
    """Targets next to a jump of the least time, and least times next to the cap, for the moving-state solvers."""

    def ask(self, program, *x):
        """(status, duration) of an answer that the strict checker accepts, also mirrored, from its end to its start and in other
        units of length and time."""
        x = tuple(map(float, x))
        forms = [("as it is", x, 1), ("mirrored", mirrored(program, x), 1), ("backwards", backwards(program, x), 1)]
        forms += [(f"length 2^{length}, time 2^{clock}", in_other_units(program, x, length, clock), Q(2)**clock)
                  for length in range(-20, 21) for clock in range(-6, 7) if length or clock]
        forms = [form for form in forms if form[1]]
        found = self.answers(program, [y for _, y, _ in forms])
        status, time = found[0]
        self.assertEqual(found[1], found[0])
        for (how, y, factor), (again, seconds) in zip(forms, found):
            # Another clock takes a duration, or the least time that is refused, across 7000 s.
            if factor != 1 and not (status == "ok" and time * max(factor, 1) < 6000):
                continue
            with self.subTest(program=program, x=x, how=how):
                self.assertEqual(again, status)
                if status == "ok":
                    least = 8 * max(factor, 1) + (factor / Q(x[-1]) + 1 / Q(y[-1]) if program == "position_jerk_state" else 0)
                    self.assertLessEqual(abs(seconds - time * factor), 9 * Q(1, 2**52) * max(seconds, time * factor) + least * common.ETA)
        return status, time

    def answers(self, program, inputs):
        """(status, duration) of answers that the strict checker accepts."""
        cases = [(KINDS[program], x) for x in inputs]
        rows, lost, _ = stress.answers(BINS / PROGRAM.get(program, program), [stress.line(program, i, case) for i, case in enumerate(cases)], 60)
        self.assertFalse(lost)
        found = []
        for i, case in enumerate(cases):
            row = rows[str(i)]
            stress.check_row(program, case, row)
            found.append((row[0], stress.duration(program, case, row) if row[0] == "ok" else None))
        return found

    def test_an_ordinary_motion_in_every_form(self):
        self.assertEqual(self.ask("velocity_state", 0, 0, 1, 0, 1, 1), ("ok", 2.0))
        self.assertEqual(self.answers("velocity_state", [(0, 0, 0.5, 0, 0.25, 0.125)]), [("ok", 4.0)])
        self.assertEqual(in_other_units("velocity_state", (0.0, 0.0, 1.0, 0.0, 1.0, 1.0), 0, 1), (0, 0, 0.5, 0, 0.25, 0.125))
        self.assertAlmostEqual(self.ask("position_state", 1, 0.5, -0.25, 1, 1)[1], 1.90625, 12)
        self.assertGreater(self.ask("position_jerk_state", 1, 0.5, -0.25, 1, 1, 1)[1], 2)

    def test_past_a_jump_by_a_rounding_the_direct_ramp_is_the_answer(self):
        for program, x, short, _ in PAST_THE_JUMP:
            with self.subTest(program=program, x=x):
                status, time = self.ask(program, *x)
                self.assertEqual(status, "ok")
                self.assertAlmostEqual(time, short, delta=1e-10 if short == 200 else 1e-14 * short)

    def test_two_steps_back_and_far_past_the_jump(self):
        near = up(up(0.015))
        for program, x in (("position_state", (None, 0.1, 0.2, 1, 1)), ("velocity_state", (0, 0.1, None, 0.2, 1, 1))):
            with self.subTest(program=program):
                back, past = (self.ask(program, *(d if v is None else v for v in x))[1] for d in (near, 0.015 - 1e-15))
                self.assertLess(back, 0.1 * (1 + 1e-12))
                self.assertAlmostEqual(past, 0.5, delta=1e-6)

    def test_where_ruckig_is_shorter_for_another_reason(self):
        for program, x, *_ in RUCKIG_SHORTER:
            with self.subTest(program=program, x=x):
                self.assertEqual(self.ask(program, *x)[0], "ok")

    def test_the_cap_and_the_limits(self):
        for program, x, status in (
                ("position_jerk_state", BELOW_THE_CAP, "ok"),
                ("position_jerk_state", (7001, 0.5, 0.5, 1, 1, 1), TOO_LONG),
                ("position_state", (1, up(1.0), 0, 1, 1), INVALID),
                ("velocity_state", (0, up(1.0), 1, 0, 1, 1), INVALID),
                ("position_jerk_state", (1, up(1.0), 0, 1, 1, 1), INVALID)):
            with self.subTest(program=program, x=x):
                self.assertEqual(self.ask(program, *x)[0], status)


if __name__ == "__main__":
    unittest.main()
