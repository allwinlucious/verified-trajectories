"""Minimal inputs found by tests/stress_general.py. The parts that need a binary are skipped without build/bins."""
import os
import random
import sys
import time
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check  # noqa: E402
import stress_general as general  # noqa: E402
from common import INVALID, TOO_LONG, numbers, pjgeneral_bounds  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BINARY = os.environ.get("POSITION_JERK_GENERAL", str(ROOT / general.BINARY))
RUCKIG = str(ROOT / general.RUCKIG)
needs_binary = unittest.skipUnless(os.access(BINARY, os.X_OK), "no binary in build/bins")
needs_ruckig = unittest.skipUnless(os.access(RUCKIG, os.X_OK), "no Ruckig harness in build/stress")


def words(text):
    return tuple(map(float, text.split()))


def solve(*rows):
    out, lost, _ = general.answers(BINARY, general.text(rows), 60)
    assert not lost, lost
    return [out[str(i)] for i in range(len(rows))]


def least(case, digits=80):
    with localcontext() as ctx:
        ctx.prec = digits
        return +general.level_search(case)[0]


# Exact ties at switches that are square roots, with the least time.
ROOT_TIES = {"14.25 -1.75 3 1.25 0 3.75 4 1": "3*sqrt(10)-3",  # speed limit reached, cruise of length 0
             "-0.25 -0.625 0 -0.375 0 1 1 1": "2+sqrt(3)",  # acceleration limit reached, hold of length 0
             "-0.40625 -0.046875 0 -0.453125 0 1.265625 0.5 0.5": "2+sqrt(0.75)",
             "0.31805419921875 -7.5 384 -16.96875 -480 16.96875 768 16384": None}


class SecondMethod(unittest.TestCase):
    """The two parts of the second method on closed forms, then against the checker's enclosures."""

    def test_level_search_on_closed_forms(self):
        for case, time in (("2 0 0 0 0 2 1 1", 4), ("6 0 0 0 0 1 1 1", 8), ("0 0 1 0 1 1 1 1", 0),
                           ("5e-324 0 1 0 1 1 1 1", 4), ("-92.25 -10.75 1.5 -13 0 13 1.5 0.5", 9)):
            self.assertLess(abs(least(words(case), 700) - time), Decimal("1e-38"), case)
        with localcontext() as ctx:
            ctx.prec = 60
            for case, value in (("14.25 -1.75 3 1.25 0 3.75 4 1", 3*Decimal(10).sqrt() - 3),
                                ("-0.25 -0.625 0 -0.375 0 1 1 1", 2 + Decimal(3).sqrt())):
                self.assertLess(abs(least(words(case)) - value), Decimal("1e-38"), case)

    def test_reach(self):
        with localcontext() as ctx:
            ctx.prec = 60
            low, high = general.reach(words("0 0 0 0 0 2 1 1"), 4)
            self.assertTrue(abs(high - 2) < Decimal("1e-50") and abs(low + 2) < Decimal("1e-50"))
            low, high = general.reach(words("0 0 0 0 0 1 1 1"), 8)  # with a cruise
            self.assertTrue(abs(high - 6) < Decimal("1e-50") and abs(low + 6) < Decimal("1e-50"))
            self.assertIsNone(general.reach(words("0 0 1 0 1 1 1 1"), 3.9))  # a gap in the feasible times

    def test_a_program_that_says_nothing_fails(self):
        args = SimpleNamespace(binary="/bin/true", state_binary="/bin/true", ruckig=None)
        for work, name in ((general.switch_work, "FAIL malformed"), (general.loop_work, "FAIL crash or hang")):
            tally, _ = work((args, "silent", time.time() + 1))
            self.assertGreater(tally[name], 0)
        args.binary, args.ruckig = "/bin/false", "/bin/true"
        notes = general.Notes()
        general.causes(args, [(1., 0., 0., 0., 0., 1., 1., 1.)], notes, "group")
        self.assertEqual(notes.tally["FAIL crash"], 1)
        self.assertEqual(notes.tally["FAIL no row"], 0)

    def test_agrees_with_the_enclosures(self):
        rng = random.Random(1)
        for name, case in general.switching(rng, 60) + general.at_cap(rng, 10):
            if general.valid(case) and general.digits_for(case) < 300 and not name.startswith("root"):
                bounds = pjgeneral_bounds(tuple(map(Q, case)))
                self.assertIsNone(general.second_opinion(case, bounds, rng, general.digits_for(case)), case)

    def test_notices_a_wrong_enclosure(self):
        case, rng = words("1 0 0 0.5 0 1 1 1"), random.Random(1)
        lo, hi = pjgeneral_bounds(tuple(map(Q, case)))
        for factor in (1 + Q(1, 2**40), 1 - Q(1, 2**40)):
            self.assertIsNotNone(general.second_opinion(case, (lo*factor, hi*factor), rng, 80))


@needs_binary
class Solver(unittest.TestCase):
    def test_square_root_ties(self):
        for text in ROOT_TIES:
            case = words(text)
            status, *fields = solve(case)[0]
            self.assertEqual(status, "ok")
            with localcontext() as ctx:
                ctx.prec = 80
                time, best = general.dec(general.exact_time(case, [status, *fields])), least(case)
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
        for case, time in ((near, 9), ((near[0], general.nudge(near[1], 1), *near[2:]), 9),
                           ((near[0], near[1] + 1e-9, *near[2:]), 77/3)):
            tokens = solve(case)[0]
            check.position_jerk_general_result(case, tokens[0], numbers(tokens[1:]))
            self.assertAlmostEqual(float(general.exact_time(case, tokens)), time, 7)

    def test_replanning_is_refused_for_a_rounding(self):
        """Rest to rest over 2 m with V = A = J = 1, replanned every 1 ms. From 1 s to 2 s the exact motion settles at
        exactly the speed limit, so rounding its state puts about half of those steps past it, by less than a unit."""
        move = words("2 0 0 0 0 1 1 1")
        plan = solve(move)[0]
        states = []
        for k in range(1, 4000):
            x, speed, acc = general.state_at(move, plan, Q(k, 1000))
            states.append((2 - float(x), float(speed), float(acc), 0., 0., 1., 1., 1.))
        refused = [x for x, row in zip(states, solve(*states)) if row[0] != "ok"]
        self.assertIn(words("1.8328328335 0.5009995 0.999 0 0 1 1 1"), refused)
        self.assertGreater(len(refused), 100)
        for case in refused:
            cause, past = general.refusal(case)
            self.assertEqual(cause, "settled start speed over the limit")
            self.assertLessEqual(past, 1)

    def test_replanning_towards_a_moving_target(self):
        """1 m from rest to 0.5 m/s with V = A = J = 1, after 0.813 s: 1.6116 s are left. The rounded state just misses
        the target on the way, and the least time for it is 4.648 s."""
        case = words("0.9104387005847749 0.3304840985859192 0.8117328550504266 0.5 0 1 1 1")
        tokens = solve(case)[0]
        check.position_jerk_general_result(case, tokens[0], numbers(tokens[1:]))
        self.assertAlmostEqual(float(general.exact_time(case, tokens)), 1.611580872038848, 6)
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
            case = words(text)
            tokens = solve(case)[0]
            check.position_jerk_general_result(case, tokens[0], numbers(tokens[1:]))
            self.assertEqual(tokens[0], "ok")


RUCKIG_CRASHES = ("2.25 -1.5 6 3.75 0 4 6 8",
                  "0 0 0.29392494472798963 0 0.29392494472798963 1000 0.29392494472798963 0.00494")


@needs_binary
@needs_ruckig
class Ruckig(unittest.TestCase):
    """The pinned Ruckig through its public API. A failure here means that Ruckig changed."""

    def test_crashes(self):
        for text in RUCKIG_CRASHES:
            self.assertEqual(general.ask_ruckig(RUCKIG, [words(text)])[1], {0: "crash"})

    def test_slower(self):
        for text, least_time, found in (
                ("0 120 0 120 0 136 1 1", 0, 482),  # the start is the target
                ("0 0 0 0 -5e-05 1 1 1", 0.00021951563445247937, 0.00023862712813894335),
                ("-264952 30752 -8448 -40768 1536 65600 10239.999999999996 1024", 13.75, 19.252295441430125)):
            case = words(text)
            self.assertAlmostEqual(float(general.exact_time(case, solve(case)[0])), least_time, 12)
            self.assertAlmostEqual(general.ask_ruckig(RUCKIG, [case])[0][0][1], found, 12)

    def test_replanning_past_the_limit_by_a_rounding(self):
        """After 1 s of 2 m from rest with V = A = 1 and J = 10. 2.1 s are left; the binary refuses this state and
        Ruckig takes 3 s."""
        case = words("1.5483333333333333 0.9500000000000001 0.9999999999999998 0 0 1 1 10")
        self.assertEqual(solve(case)[0][0], INVALID)
        self.assertAlmostEqual(general.ask_ruckig(RUCKIG, [case])[0][0][1], 3.0, 9)

    def test_quicker_by_missing_the_target(self):
        case = words("0 0.0006 0 -0.0006 1 1 1 20000000")
        found = general.ask_ruckig(RUCKIG, [case])[0][0]
        best = general.exact_time(case, solve(case)[0])
        self.assertLess(found[1], best)
        self.assertEqual([name for name, _ in general.misses(case, found)], ["position"])


if __name__ == "__main__":
    unittest.main()
