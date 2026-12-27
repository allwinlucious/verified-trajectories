"""The checker of rattle/durations accepts right answers and refuses wrong ones."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_durations import INVALID, TOO_LONG, cases, check_line, for_ruckig, is_plain, nearly, possible_from, read_joint, round_up, versus, written  # noqa: E402

ONES = (1.0, 1.0, 1.0)
REST = (2.0, 0.0, 0.0, 0.0, 0.0, *ONES)                    # 4 s: up to the speed limit and down again
PASS = (0.0, 1.0, 0.0, 1.0, 0.0, *ONES)                    # possible at 0 s, and again after two turns
HOME = (0.0, 0.0, 0.0, 0.0, 0.0, *ONES)                    # already there
# In the form that sets the end ramps apart: P, the weight, the row of the least motion and that of the furthest one.
FOUR = (1.0, 1.0, -1, 4, 1.0, 1.0, 0.0, 0.0, 1, 4, 1.0, 1.0, 0.0, 0.0)
FIVE = (0.5, 0.9, -1, 5, 0.5, 0.5, 1.5, 0.0, 1, 5, 0.5, 0.5, 1.5, 0.0)


def minimum(least, joints, k, t, *found, rounds=1):
    return check_line("minimum", (least,), joints, ["ok", str(len(found)), str(rounds), str(k), repr(t), *(str(x) for p in found for x in p)])


def cycles(least, unit, joints, k, t, *found, rounds=1):
    return check_line("cycles", (least, unit), joints, ["ok", str(len(found)), str(rounds), str(k), repr(t), *(str(x) for p in found for x in p)])


class Checker(unittest.TestCase):
    def wrong(self, why):
        return self.assertRaisesRegex(AssertionError, why)

    def test_right_answers(self):
        self.assertEqual(minimum(0.0, [REST], 0, 4.0, FOUR), "ok")
        self.assertEqual(minimum(4.0, [REST, REST], 0, 4.0, FOUR, FOUR), "ok")
        self.assertEqual(minimum(5.0, [REST], 0, 5.0, FIVE), "ok")
        self.assertEqual(cycles(0.0, 1.0, [REST], 4, 4.0, FOUR), "ok")
        self.assertEqual(cycles(4.5, 1.0, [REST], 5, 5.0, FIVE), "ok")
        self.assertEqual(cycles(0.0, 5.0, [REST], 1, 5.0, FIVE), "ok")
        self.assertEqual(check_line("minimum", (7001.0,), [REST], [TOO_LONG, "0"]), TOO_LONG)
        self.assertEqual(check_line("cycles", (6999.5, 3.0), [REST], [TOO_LONG, "0"]), TOO_LONG)
        self.assertEqual(check_line("minimum", (-1.0,), [REST], [INVALID, "0"]), INVALID)

    def test_wrong_minimum(self):
        with self.wrong("shorter than the minimum"):
            minimum(5.0, [REST], 0, 4.0, FOUR)
        with self.wrong("shorter than the minimum"):       # by one rounding step
            minimum(math.nextafter(4.0, 9), [REST], 0, 4.0, FOUR)
        with self.wrong("a shorter duration is possible"):
            minimum(4.0, [REST], 0, 5.0, FIVE)
        with self.wrong("a shorter duration is possible"):
            minimum(math.nextafter(5.0, 0), [REST], 0, 5.0, FIVE)
        with self.wrong("joint 0"):                        # the motion of another duration
            minimum(5.0, [REST], 0, 5.0, FOUR)
        with self.wrong("a duration is possible"):
            check_line("minimum", (7000.0,), [REST], [TOO_LONG, "0"])
        with self.wrong("too many rounds"):
            minimum(4.0, [REST], 0, 4.0, FOUR, rounds=18)

    def test_wrong_cycles(self):
        with self.wrong("not the duration of these cycles"):
            cycles(0.0, 1.0, [REST], 5, 4.0, FOUR)
        with self.wrong("a shorter duration is possible"):
            cycles(0.0, 1.0, [REST], 5, 5.0, FIVE)
        with self.wrong("number of cycles is out of range"):
            cycles(4.5, 1.0, [REST], 4, 4.0, FOUR)
        with self.wrong("a duration is possible"):         # the one multiple in range
            check_line("cycles", (6998.0, 3.0), [REST], [TOO_LONG, "0"])
        with self.wrong("the input is valid"):
            check_line("cycles", (0.0, 1e-6), [REST], [INVALID, "0"])
        for unit in (math.nextafter(1e-6, 0), math.nextafter(1e3, math.inf), 0.0, math.nan):
            with self.wrong("the input is invalid"):
                check_line("cycles", (0.0, unit), [REST], [TOO_LONG, "0"])

    def test_gaps_are_seen(self):
        self.assertEqual(possible_from([PASS], Q(0), Q(5)), 0)
        self.assertIsNone(possible_from([PASS], Q(1, 10), Q(4)))
        self.assertIsNotNone(possible_from([PASS], Q(1, 10), Q(6)))
        self.assertIsNone(possible_from([PASS], 1, 4, Q(1)))

    def test_answers_in_a_gap(self):
        """Rounding up to the minimum or to a cycle is refused where the joint has no motion, and so is staying at 0."""
        still = (1.0, 0.0, -1, 1, 0.0, 0.0, 0.0, 0.0, 1, 1, 0.0, 0.0, 0.0, 0.0)
        with self.wrong("shorter than the minimum"):
            minimum(1.0, [PASS], 0, 0.0, still)
        for t in (1.0, 3.0):
            with self.wrong("joint 0"):
                minimum(1.0, [PASS], 0, t, still)
            with self.wrong("joint 0"):
                cycles(0.5, 1.0, [PASS], int(t), t, still)
        with self.wrong("a duration is possible"):
            check_line("minimum", (1.0,), [PASS], [TOO_LONG, "0"])

    def test_small_moves_under_large_limits(self):
        """A joint that never moves, or is said to be possible at once, is refused however large the limits are."""
        big = (1e-5, 0.0, 0.0, 0.0, 0.0, 9e8, 9e8, 9e8)
        still = (9e8, 0.5, -1, 1, 0.0, 0.0, 0.0, 0.0, 1, 1, 0.0, 0.0, 0.0, 0.0)
        with self.assertRaises(AssertionError):
            minimum(1.0, [big], 0, 1.0, still)
        with self.assertRaises(AssertionError):
            minimum(0.0, [big], 0, 0.0, still)

    def test_a_change_of_speed_just_beyond_reach(self):
        """Every joint has the clause `Last` of the solver for one joint, in both settings."""
        past = 2.0**-44
        joint = (1 + past, 1.0, 0.0, 1 - past, 0.0, *ONES)
        keeps = (1.0, 0.0, -1, 4, 0.0, 0.0, 0.0, 0.0, 1, 4, 0.0, 0.0, 0.0, 0.0)
        for call in (lambda: minimum(1.0, [joint], 0, 1.0, keeps), lambda: cycles(1.0, 1.0, [joint], 1, 1.0, keeps)):
            with self.wrong("joint 0: half the limit would do"):
                call()
        drift = (0.5, 0.0, -1, 1, 0.0, 0.0, 0.0, 0.0, 1, 1, 0.5, 0.0, 0.0, 0.0)
        with self.wrong("joint 0: there is a middle"):
            minimum(8.5, [(8.47916666666715, 0.875, 0.5, 1 - 2.0**-43, 0.0, *ONES)], 0, 8.5, drift)

    def test_joints_of_other_kinds(self):
        """A joint without a jerk limit beside one with it. TURN is possible at 0 s, and then not before 4 s."""
        there, turn, ramp = ("level", (0.0, 2.0, 0.0, 0.0, 1.0, 1.0)), ("level", (0.0, 0.0, 1.0, 1.0, 1.0, 1.0)), ("ramp", (0.0, 4.0, 1.0))
        up, back, slow = ("level", 1, 1.0), ("level", -1, 2.0), ("level", 1, 1.0)
        self.assertEqual(minimum(0.0, [there], 0, 3.0, up), "ok")
        self.assertEqual(minimum(0.0, [REST, ramp], 0, 4.0, FOUR, slow), "ok")
        self.assertEqual(minimum(1.0, [ramp, turn, REST], 0, 4.0, slow, back, FOUR), "ok")
        self.assertEqual(cycles(0.5, 1.0, [turn], 4, 4.0, back), "ok")
        with self.wrong("joint 1"):                        # never moves
            minimum(0.0, [REST, ramp], 0, 4.0, FOUR, ("level", 1, 0.0))
        with self.wrong("joint 0"):                        # goes on at its speed, away from the target
            minimum(1.0, [turn], 0, 1.0, ("level", 1, 0.0))
        with self.wrong("joint 0"):                        # the wrong way
            minimum(0.0, [there], 0, 3.0, ("level", -1, 1.0))
        with self.wrong("shorter than the minimum"):
            minimum(1.0, [turn], 0, 0.0, ("level", 1, 0.0))
        with self.wrong("a shorter duration is possible"):
            minimum(0.0, [("ramp", (0.0, 1.0, 1.0))], 0, 2.0, ("level", 1, 0.5))
        with self.wrong("a duration is possible"):
            check_line("minimum", (1.0,), [turn], [TOO_LONG, "0"])
        with self.wrong("the input is invalid"):
            check_line("minimum", (1.0,), [REST, ("ramp", (0.0, 1.0, 0.0))], [TOO_LONG, "0"])

    def test_limits_for_each_direction(self):
        """Position control, and velocity control as `band`. GAP is possible at 0 s, and then not before 4 s."""
        gap = ("sided", (0.0, 0.0, 1.0, 0.0, 1.0, -2.0, 4.0, -1.0, 2.0, 1.0))
        turn = (1.0, 1.0, -1, 1, 1.0, 1.0, 0.0, 0.0, 1, 1, 1.0, 1.0, 0.0, 0.0)
        up, down = (("band", (0.0, way, 0.0, 0.0, -1.0, 2.0, 1.0)) for way in (4.0, -4.0))
        self.assertEqual(minimum(3.0, [gap], 0, 4.0, turn, rounds=99), "ok")
        self.assertEqual(cycles(0.5, 1.0, [gap, up], 4, 4.0, turn, ("level", 1, 2.0)), "ok")
        self.assertEqual(minimum(0.0, [down], 0, 5.0, ("level", -1, 1.0)), "ok")
        with self.wrong("joint 0"):                        # the furthest motion misses the target
            minimum(3.0, [gap], 0, 4.0, (*turn[:10], 1.5, 1.5, 0.0, 0.0))
        with self.wrong("a shorter duration is possible"):
            minimum(4.0, [up], 0, 5.0, ("level", 1, 1.0))
        with self.wrong("joint 0: above the limit"):       # that of the other direction
            minimum(0.0, [down], 0, 4.0, ("level", -1, 2.0))
        with self.wrong("a duration is possible"):
            check_line("minimum", (3.0,), [gap], [TOO_LONG, "0"])
        with self.wrong("the input is invalid"):           # starts below its lower limit
            check_line("minimum", (0.0,), [("band", (0.0, 4.0, -1.5, 0.0, -1.0, 2.0, 1.0))], [TOO_LONG, "0"])
        for t, open_ in ((0.0, True), (1.0, False), (3.99, False), (4.0, True)):
            self.assertEqual(possible_from([gap], Q(t), Q(t)) is not None, open_)
        # 1/3 s is no binary64 number, and the next one is too long.
        self.assertIsNone(possible_from([("sided", (0.5, 1.0, 0.0, 2.5, 9.0, -1.0, 10.0, -9.0, 10.0, 27.0))], 1, 1, Q(1, 3)))

    def test_a_joint_that_begins_later(self):
        self.assertIsNone(possible_from([REST], Q(0), 5 - Q(1, 10**14), None, [Q(1)]))
        self.assertIsNotNone(possible_from([REST], Q(5), Q(5), None, [Q(1)]))

    def test_a_shorter_duration_of_ruckig_that_is_possible_needs_a_look(self):
        """4 s are the least for REST. PASS is possible at 0 s, and again only after two turns."""
        def look(kind, setting, joint, here, theirs, *ends, status="ok"):
            return versus(kind, setting, [joint], [status, "1", "1", "0", repr(here)], "0", repr(theirs), *map(repr, ends))[1]
        self.assertFalse(look("minimum", (0.0,), REST, 4.0, 4.0, 2.0, 0.0, 0.0))
        self.assertTrue(look("minimum", (0.0,), REST, 5.0, 4.0, 2.0, 0.0, 0.0))
        self.assertTrue(look("cycles", (0.0, 0.5), REST, 4.5, 4.0, 2.0, 0.0, 0.0))
        self.assertTrue(look("minimum", (0.0,), REST, 0.0, 4.0, 2.0, 0.0, 0.0, status="ErrorTrajectoryDuration"))
        self.assertFalse(look("minimum", (4.5,), REST, 5.0, 4.0, 2.0, 0.0, 0.0))        # shorter than the minimum
        self.assertFalse(look("minimum", (0.0,), REST, 5.0, 4.0, 1.9, 0.0, 0.0))        # beside the target
        self.assertTrue(look("minimum", (1.0,), PASS, 6.0, 2.0, 0.0, 1.0, 0.0))         # not possible, and no rounding explains it

    def test_joints_in_files(self):
        for joint in (("sided", (1.0,) * 10), ("band", (0.0, 4.0, 0.0, 0.0, -1.0, 2.0, 1.0)), REST, ("level", (0.1, 2.0, 0.0, -1.0, 1.0, 1.0)), ("ramp", (0.0, 4.0, 1.0))):
            self.assertEqual(read_joint(written(joint).split() + ["7"]), (joint, ["7"]))
        self.assertEqual(for_ruckig(("level", (1.0, 3.0, 0.5, -0.5, 1.0, 2.0))), (2.0, 0.5, 0.0, -0.5, 0.0, 1.0, 2.0, math.inf))
        for joint in (("ramp", (0.0, 4.0, 1.0)), ("sided", (1.0,) * 10)):
            self.assertIsNone(for_ruckig(joint))

    def test_limits_that_are_larger_by_rounding(self):
        """They explain a duration at the edge of a gap, and no other."""
        level = lambda *x: ("level", x)
        for joint, t in ((REST, Q(3)), (PASS, Q(2)), (level(0.0, 2.0, 0.0, 0.0, 1.0, 1.0), Q(299, 100)), (level(0.0, 1.0 + 1e-8, 1.0, 1.0, 1.0, 1.0), Q(1)),
                         (("ramp", (0.0, 1.0, 1.0)), 1 - Q(1, 10 ** 8))):
            self.assertFalse(nearly(joint, t))
        for joint, t in ((REST, 4 - Q(1, 10 ** 14)), (level(0.0, 1.0 + 1e-15, 1.0, 1.0, 1.0, 1.0), Q(1)), (("ramp", (0.0, 1.0, 1.0)), 1 - Q(1, 10 ** 14)),
                         (level(0.0, 72211742.12264515, 149912948.6615498, 0.0, 690329845.5721723, 155611064.87522888), 348 * Q(0.002768339999342254))):
            self.assertIsNone(possible_from([joint], t, t))
            self.assertTrue(nearly(joint, t))

    def test_rounding_up(self):
        self.assertEqual(round_up(Q(4)), 4.0)
        self.assertEqual(round_up(Q(4) + Q(1, 2 ** 200)), math.nextafter(4.0, 9))
        for k in (1, 3, 7, 4001):
            t = round_up(k * Q(0.001))
            self.assertTrue(Q(math.nextafter(t, 0)) < k * Q(0.001) <= Q(t))

    def test_cases_reach_both_settings(self):
        made = cases(400, 2)
        kinds = [kind for kind, *_ in made]
        self.assertGreater(sum(any(not is_plain(q) and any(q[1:5]) for q in joints) for *_, joints in made), 100)
        self.assertGreater(sum(any(map(is_plain, joints)) and not all(map(is_plain, joints)) for *_, joints in made), 50)
        self.assertGreater(min(kinds.count("minimum"), kinds.count("cycles")), 100)


if __name__ == "__main__":
    unittest.main()
