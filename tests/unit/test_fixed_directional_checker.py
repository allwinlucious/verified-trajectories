"""The checker of `fixeddirectional` accepts right answers and refuses wrong ones, and the table in AnTT is the
one that tools/directional_table.py makes of the Lean file. The answers here are the program's own text."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import math
import os
import random
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fixed_directional as checker
import parallel
from check_fixed_directional import IMPOSSIBLE, KIND, PUSHED, UNDECIDED, check_line, numbers, root, solution
from check_fixed_duration_general import phases
from common import INVALID
from tools import directional_table

GAP = (0., 0., 1., 0., 1., -2., 4., -1., 2., 1.)       # equal states at the acceleration 1: 0 s, or 4 s and more
REST = (0., 0., 0., 0., -2., 1., -3., 2., 1.)          # from rest to rest, v in [-2, 1], a in [-3, 2], J = 1
WEAK = (2., 0., 0., 0., 0., -2., 2., -.5, 2., 1., 4.)  # needs a = -1 to stop, and a_min is -1/2
NO = [IMPOSSIBLE]

# Answers of the program. `P` is the cap on the acceleration limits that the move needs: the pair is
# [max(a_min, -P), min(a_max, P)].
GAP0 = "ok 1.0 1.0 -1 0 -1.0 1.0 0.0 0.0 1 0 1.0 -1.0 0.0 0.0".split()
GAP4 = "ok 1.0 1.0 -1 1 1.0 1.0 0.0 0.0 1 1 1.0 1.0 0.0 0.0".split()
GAP5 = "ok 1.0 0.5 -1 1 1.0 1.0 0.5 0.5 1 1 1.0 1.0 0.5 0.5".split()
# From rest at the acceleration 1 to the speed 1/2 at the acceleration 1, back at the start: two rows that differ.
TURN = (0., 0., 1., .5, 1., -2., 4., -1., 2., 1., 5.)
TURN5 = "ok 1.0 1.2962962962962962e-1 -1 1 1.0 1.0 0.25 0.75 1 1 1.0 1.0 0.75 0.25".split()
REST2 = "ok 1.5 1.0 -1 1 1.0 1.0 0.0 0.0 1 1 1.0 1.0 0.0 0.0".split()
REST6 = "ok 1.5 1.0 -1 1 1.4142135623730949 1.4142135623730949 0.0 0.0 1 1 1.0 1.0 0.0 0.0".split()
REST1 = ("ok 9.3750000000000000e-2 8.4133333333333327e-1 -1 1 9.3750000000000000e-2 9.3750000000000000e-2 3.8125 "
         "3.8125 1 1 9.3750000000000000e-2 9.3750000000000000e-2 3.8125 3.8125").split()
WEAK5 = "ok 0.5 8.9999999999999991e-1 -1 1 0.5 0.5 1.5 1.5 1 1 0.5 0.5 1.5 1.5".split()
HELD = ("ok 3.8725919148493183e-121 0.5 -1 1 3.8725919148493183e-121 3.8725919148493183e-121 4.9999999999999991 "
        "4.9999999999999991 1 1 3.8725919148493183e-121 3.8725919148493183e-121 4.9999999999999991 "
        "4.9999999999999991").split()
# The end speed on a speed limit of 1e-6, a start whose acceleration, taken to zero, reaches that limit, and the
# duration at an end of the possible ones: the program's answer, with the second hold for what is left in the row
# of the furthest motion, and the same with a cruise for what is left.
BRINK = (-0.07477678460344865, -0.24214519129022632, 102.08223187781448, 1e-06, 368.76174588289837,
         -47.93067505020708, 1e-06, -460.02663875802693, 460.24755951184517, 21517.542790227017, 0.04611826962525673)
BRINK_ROWS = ("ok 4.6024755951184517e2 1.0000000000000000e0 -1 0 2.6075393115598786e2 3.6876174588289837e2 0.0 0.0 "
              "1 2 1.0208223187781448e2 2.6075393115598786e2 0.0 0.0").split()
BRINK_CRUISE = [*BRINK_ROWS[:9], "1", "1", *BRINK_ROWS[11:]]
# From rest to rest in 7000 s under limits near 1e9: the allowance of the given limits is larger than a move of 1.
LARGE = (0., 0., 0., 0., -9e8, 8e8, -9e8, 8e8, 9e8, 7000.)
ONE = ("ok 9.9920072216264089e-8 9.0848976211977284e-1 -1 1 9.9920072216264089e-8 9.9920072216264089e-8 "
       "3.1499999999999995e12 3.1499999999999995e12 1 1 9.9920072216264089e-8 9.9920072216264089e-8 "
       "3.1499999999999995e12 3.1499999999999995e12").split()
SMALL = ("ok 1.2197274440461925e-11 8.3463481312851795e-1 -1 1 1.2197274440461925e-11 1.2197274440461925e-11 "
         "3.1499999999999995e12 3.1499999999999995e12 1 1 1.2197274440461925e-11 1.2197274440461925e-11 "
         "3.1499999999999995e12 3.1499999999999995e12").split()
# What the program gave for the move of 1e-4 before it lowered the limits, and an answer that does not move.
GIVEN = ("ok 9.0e8 5.2940750363267597e-1 -1 1 9.0e8 8.0e8 0 2.125e8 "
         "1 1 8.0e8 8.4852813742385697e8 1.0e8 0").split()
STILL = "ok 9.0e8 0.0 -1 1 0.0 0.0 0.0 0.0 1 1 0.0 0.0 0.0 0.0".split()
# Acceleration limits 8e14 apart, and the program's answers: for 0.01, for 1, for a move between two speeds, and for
# 24.4, next to the furthest motion, 24.5.
FAR = (.01, 0., 0., 0., 0., -9e8, 8e8, -1e-6, 8e8, 9e8, 7000.)
FAR_SMALL = ("ok 1.3877787807814457e-9 7.9411262872623645e-1 -1 1 1.3877787807814457e-9 1.3877787807814457e-9 "
             "3.1499999999999995e12 3.1499999999999995e12 1 1 1.3877787807814457e-9 1.3877787807814457e-9 "
             "3.1499999999999995e12 3.1499999999999995e12").split()
FAR_ONE = ("ok 8.8817841970012523e-8 9.5955098238474446e-1 -1 1 8.8817841970012523e-8 8.8817841970012523e-8 "
           "3.1499999999999995e12 3.1499999999999995e12 1 1 8.8817841970012523e-8 8.8817841970012523e-8 "
           "3.1499999999999995e12 3.1499999999999995e12").split()
BACK = (0.004934798162537523, -1e-06, 0., -1e-06, 0., -1e-06, 999999999.9999999, -999999999.9999999, 1e-06,
        999999999.9999999, 173.25399241754633)
BACK_ROWS = ("ok 8.8817841970012513e-7 7.6638782196581889e-1 -1 1 0.0 0.0 0.0 0.0 "
             "1 1 8.8817841970012513e-7 8.8817841970012513e-7 8.6626996208773148e10 8.6626996208773148e10").split()
FAR_EDGE = ("ok 3.6379788070917130e-4 9.9932796345498631e-1 -1 1 1e-06 3.6379788070917130e-4 "
            "6.2827301628294746e12 1.7269837170524658e10 1 1 3.6379788070917130e-4 1e-06 1.7269837170524658e10 "
            "6.2827301628294736e12").split()
# What the program gave for these while both limits were halved together, with the allowance of the larger one: rows
# that end 98 % and 23 % short of the target, and on the wrong side of the start.
FORMER_SMALL = ("ok 6.1035156250000000e3 1.0 -1 1 7.6293945312499997e-12 6.9329059958122325e0 "
                "6.2999999999861338e12 0.0 1 1 6.9329059958122325e0 7.6293945312499997e-12 0.0 "
                "6.2999999999861328e12").split()
FORMER_ONE = ("ok 2.5000000000000000e7 1.0 -1 1 3.1249999999999999e-8 4.4370598370122116e2 6.2999999991125879e12 "
              "0.0 1 1 4.4370598370122116e2 3.1249999999999999e-8 0.0 6.2999999991125869e12").split()
FORMER_BACK = ("ok 3.9062499999999995e6 1.0 -1 1 0.0 0.0 0.0 0.0 "
               "1 1 3.9062499999999998e-9 2.6014868972912375e1 1.7325399236551654e11 0.0").split()
# A target more than half the allowance beyond the furthest motion, which the narrowed limits answer.
OUTSIDE = (11.581957778877875, 1.4477467223597364, 0.0, 1.4477467223597364, 0.0, -512.0, 1.4477467223597364,
           -7054357.733007894, 256.0, 1e-06, 8.0)
INNER = ("ok 3.8146972656250000e-6 0.0 -1 3 1.9999999999999999e-6 1.9999999999999999e-6 0.0 0.0 "
         "1 4 0.0 0.0 0.0 0.0").split()

PUSHED_ROWS = ("ok 1.3107200000000000e5 5.4707778720774092e-1 -1 1 1.3107200000000000e5 1.3107200000000000e5 "
               "1.8790478643200000e12 1.8790478643200000e12 1 1 1.3107200000000000e5 1.3107200000000000e5 "
               "1.0995116277760000e12 1.0995114967040000e12").split()


def meet(mine, other):
    """Ends only if the call that makes the file `other` runs while this one does."""
    open(mine, "w").close()
    until = time.monotonic() + 30
    while not os.path.exists(other):
        assert time.monotonic() < until, "the requests run one after another"
        time.sleep(.01)


def written(lines):
    handle, path = tempfile.mkstemp(text=True)
    with os.fdopen(handle, "w") as stream:
        stream.write("".join(line + "\n" for line in lines))
    return path


def changed(words, at, value):
    return [*words[:at], value, *words[at + 1:]]


class Directional(unittest.TestCase):
    def test_table(self):
        self.assertEqual(directional_table.generate(), directional_table.OUTPUT.read_text())

    def test_dependent_radicals(self):
        self.assertEqual(root(Q(8)), 2*root(Q(2)))
        self.assertEqual(root(Q(3))*root(Q(6)), 3*root(Q(2)))
        self.assertLess(root(Q(2)), root(Q(2)+Q(1, 2**1074)))
        self.assertLess(root(Q(2))+root(Q(3)), root(Q(10)))
        self.assertGreater(root(Q(2))+root(Q(3)), root(Q(9)))

    def test_gap(self):
        for t, words in ((0., GAP0), (5e-324, NO), (1., NO), (math.nextafter(4., 0.), NO), (4., GAP4), (5., GAP5)):
            check_line((*GAP, t), words, narrow=NO)
        # A motion inside the gap, the closed end refused, no answer where the rule refuses.
        for t, words in ((1., GAP4), (4., NO), (1., [UNDECIDED])):
            with self.assertRaises(AssertionError):
                check_line((*GAP, t), words, narrow=NO)

    def test_a_row_is_driven(self):
        # The two rows exchanged, another weight, a switch one number off, a hold given twice, a row of a middle.
        check_line((*TURN,), TURN5, narrow=NO)
        exchanged = [*TURN5[:3], "-1", *TURN5[10:], "1", *TURN5[4:9]]
        for wrong, why in ((exchanged, "end speed"), (changed(TURN5, 2, "0.25"), "misses the target"),
                           (changed(TURN5, 6, "1.0000000000000002"), "not the duration|negative time|end speed|limit"),
                           (changed(TURN5, 4, "0"), "a hold is given twice|negative time|limit|not the duration"),
                           (changed(TURN5, 4, "4"), "not rows of a whole motion")):
            with self.assertRaisesRegex(AssertionError, why):
                check_line((*TURN,), wrong, narrow=NO)

    def test_p_is_the_cap_that_the_move_needs(self):
        # The cap on a in [-1, 2] is halved once, to a in [-1, 1]: the end accelerations are 1, and a cap of 1/2 does
        # not hold them.
        check_line((*GAP, 5.), GAP5, narrow=NO)
        for p, why in (("2.0", "the cap can be halved again"), ("0.5", "an end acceleration is outside"),
                       ("4.0", "P is not a limit of the request, halved"), ("1.5", "a whole number of times")):
            with self.assertRaisesRegex(AssertionError, why):
                check_line((*GAP, 5.), changed(GAP5, 1, p), narrow=NO)
        # 53 halvings for a move of 1 and 66 for a move of 1e-4: the rule refuses the pair under half of these.
        check_line((1., *LARGE), ONE, narrow=NO)
        check_line((1e-4, *LARGE), SMALL, narrow=NO)
        for case, words in (((1., *LARGE), changed(ONE, 1, "4.9960036108132044e-8")),
                            ((1e-4, *LARGE), changed(SMALL, 1, "6.0986372202309624e-12"))):
            with self.assertRaisesRegex(AssertionError, "the rule refuses with the lowered limits"):
                check_line(case, words, narrow=NO)

    def test_the_cap_is_on_both_limits(self):
        # Each limit as given where its size is at most the cap, and the cap in its place where it is larger.
        self.assertEqual(checker.under(FAR, 2.5e7)[7:9], (-1e-6, 2.5e7))
        self.assertEqual(checker.under(FAR, 2.**-30)[7:9], (-2.**-30, 2.**-30))
        self.assertEqual(checker.under((*GAP, 5.), 1.)[7:9], (-1., 1.))
        self.assertEqual(checker.lowered(FAR, 8e8 / 2**59), (checker.under(FAR, 8e8 / 2**59), 59))

    def test_the_allowance_is_a_share_of_the_move(self):
        # Standing still for a move of 1 is within twice the allowance of the given limits, 1.43, and so is an end
        # 8.1e-5 before a target of 1e-4. Both name a cap that can be halved.
        for case, words in (((1., *LARGE), STILL), ((1e-4, *LARGE), GIVEN), ((1., *LARGE), changed(GIVEN, 2, ONE[2]))):
            self.assertLess(abs(case[0]), 2 * checker.allowance(case)[0])
            with self.assertRaisesRegex(AssertionError, "the cap can be halved again"):
                check_line(case, words, narrow=NO)
        # With the cap that the move needs, standing still misses the target.
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            check_line((1., *LARGE), [*ONE[:2], *STILL[2:]], narrow=NO)
        with self.assertRaisesRegex(AssertionError, "misses the target|limit"):
            check_line((1e-4, *LARGE), [*SMALL[:2], *GIVEN[2:]], narrow=NO)

    def test_limits_far_apart_have_an_allowance_that_is_a_share_of_the_move(self):
        # a in [-1e-6, 8e8]: the move needs the smaller limit. The cap comes down to it and below, the rows end on
        # the target to 2^-52 of the move, and twice the allowance is 1.6e-12 of it or less.
        for case, words in ((FAR, FAR_SMALL), ((1., *FAR[1:]), FAR_ONE), (BACK, BACK_ROWS)):
            seen = Counter()
            check_line(case, words, seen, narrow=NO)
            p, m, (low, high) = checker.read_rows(words[1:])
            lowered = checker.lowered(case, p)[0]
            self.assertEqual(lowered[7:9], (-p, p))
            reach, late = checker.allowance(lowered)
            self.assertLess(2 * reach, abs(Q(case[0])) / 2**39)
            ends = [checker.follow(lowered, phases((*lowered[:5], 0., 0., lowered[9]), lowered[-1], row), late)
                    for row in (low, high)]
            self.assertLessEqual(abs((1 - Q(m)) * ends[0] + Q(m) * ends[1] - Q(case[0])), abs(Q(case[0])) / 2**52)
            if not any(case[1:5]):
                self.assertEqual((seen["from rest to rest"], seen["from rest to rest, within 2^-34 of the move"]), (1, 1))
            # Standing still: with the cap that the move needs it misses the target; with the given limits, or with a
            # cap between the two, the cap can be halved.
            with self.assertRaisesRegex(AssertionError, "misses the target|end speed"):
                check_line(case, [*words[:2], *STILL[2:]], narrow=NO)
            for cap in (max(case[8], -case[7]), max(case[8], -case[7]) / 2**5):
                with self.assertRaisesRegex(AssertionError, "the cap can be halved again"):
                    check_line(case, ["ok", repr(cap), *STILL[2:]], narrow=NO)
        # The rows that ended short of these targets while both limits were halved together are refused: their cap
        # can be halved.
        for case, words in ((FAR, FORMER_SMALL), ((1., *FAR[1:]), FORMER_ONE), (BACK, FORMER_BACK)):
            with self.assertRaisesRegex(AssertionError, "the cap can be halved again"):
                check_line(case, words, narrow=NO)

    def test_a_large_start_acceleration_has_an_allowance_longer_than_the_way(self):
        # The program ends 7.1e-5 from the target. Two rows that remove the acceleration and stand still pass too: docs/trust.md.
        reach, late = checker.allowance(checker.lowered(PUSHED, PUSHED[2])[0])
        self.assertGreater(2 * reach, abs(Q(PUSHED[0])))
        misses = []
        for words in (PUSHED_ROWS, "ok 131072.0 0.0 -1 1 0.0 0.0 0.0 0.0 1 1 131072.0 0.0 0.0 0.0".split()):
            check_line(PUSHED, words, narrow=NO)
            p, m, rows = checker.read_rows(words[1:])
            lowered = checker.lowered(PUSHED, p)[0]
            low, high = (checker.follow(lowered, phases((*lowered[:5], 0., 0., lowered[9]), lowered[-1], row), late) for row in rows)
            misses.append(abs((1 - Q(m)) * low + Q(m) * high - Q(PUSHED[0])))
        self.assertLess(misses[0], 7.2e-5)
        self.assertGreater(misses[1], 0.85)

    def test_near_the_furthest_motion_the_share_is_larger(self):
        # No motion of 7000 s under a in [-1e-6, 8e8] gets further than 24.5. A target of 24.4 needs a cap 364 times
        # the smaller limit, so twice the allowance is 1.7e-10 of the move.
        case, seen = (24.4, *FAR[1:]), Counter()
        check_line(case, FAR_EDGE, seen, narrow=NO)
        p = float(FAR_EDGE[1])
        self.assertEqual(checker.lowered(case, p)[0][7:9], (-1e-6, p))
        self.assertEqual(seen["from rest to rest, a larger share: near the furthest motion"], 1)
        self.assertEqual(f"{float(2 * checker.allowance(checker.lowered(case, p)[0])[0]) / 24.4:.2g}", "1.7e-10")
        # The move is longer than what a rise to the smaller limit and back reaches, 1e-6 T^2 / 8, and the share is
        # 2^-42 P T^2 over that.
        least, share = checker.rest_bound(case, p)
        self.assertEqual(least, Q(1e-6) * 7000**2 / 8)
        self.assertEqual(f"{float(share):.6g}", f"{float(Q(p) * 7000**2 / 2**42 / least):.6g}")
        self.assertEqual(f"{float(share):.2g}", "6.6e-10")
        # A cap of at most the smaller limit: 2^-42 P T^2 over P T^2 / 16. A cruise at the speed limit of the
        # direction for more than half the duration: 2^-42 P T^2 over v T / 2. Nothing is said below 2^-399.
        self.assertEqual(f"{float(checker.rest_bound((1., *FAR[1:]), 1e-6)[1] * 2**38):.9g}", "1")
        slow = (.0035, 0., 0., 0., 0., -8e8, 1e-6, -8e8, 8e8, 9e8, 7000.)
        least, share = checker.rest_bound(slow, 2.**-10)
        self.assertEqual((least, f"{float(share):.6g}"), (Q(1e-6) * 3500, f"{7000 / 2**52 / 1e-6 * 2:.6g}"))
        self.assertEqual(checker.rest_bound((-.0035, *slow[1:]), 2.**-10)[0], Q(2.**-11) * 7000**2 / 8)
        self.assertIsNone(checker.rest_bound((1., *FAR[1:]), 2.**-400))
        # An answer that stands still for a move below that length is refused before its rows are read.
        with self.assertRaisesRegex(AssertionError, "the cap can be halved again|misses the target"):
            check_line(case, ["ok", repr(p * 2), *STILL[2:]], narrow=NO)

    def test_narrowed_limits_where_the_rule_does_not_refuse_are_counted(self):
        # A move of 1 from rest to rest in 8 s: the narrowed limits have an answer, a middle, and the rule does not
        # refuse. `check` fails on this count.
        case = (1., *REST, 8.)
        words = "ok 0.125 7.5806451612903225e-1 -1 3 0.125 0.125 0.0 3.75 1 3 0.125 0.125 0.0 3.75".split()
        seen = Counter()
        check_line(case, words, seen, narrow=words)
        self.assertEqual(seen["narrowed where the rule does not refuse"], 1)
        with tempfile.TemporaryDirectory() as folder:
            paths = [os.path.join(folder, name) for name in ("in", "out", "narrow")]
            for path, line in zip(paths, ("fixeddirectional " + " ".join(map(repr, case)), " ".join(words), " ".join(words))):
                with open(path, "w") as stream:
                    stream.write(f"0 {line}\n")
            with self.assertRaisesRegex(AssertionError, "^0: the answer of narrowed limits where the rule does not refuse"):
                checker.check(*paths)

    def test_rows_can_be_the_answer_of_the_narrowed_limits(self):
        # Under a cap below both limits and with speed limits of one size the pair is one of equal limits. Rows that
        # are, byte for byte, the answer of the narrowed limits pass as rows, where the rule does not refuse.
        case, seen = (*GAP, 0.), Counter()
        check_line(case, GAP0, seen, narrow=GAP0)
        self.assertEqual((seen["rows"], seen["rows that are also the answer of the narrowed limits"],
                          seen["narrowed where the rule does not refuse"]), (1, 1, 0))

    def test_the_speed_limit_has_an_allowance_of_its_own_size(self):
        # REST6 cruises at v_max = 1 after a rise to the acceleration 1. A hold of 1e-9 at that acceleration passes the
        # speed limit by 1e-9, and the allowance is 1e-13.
        check_line((6., *REST, 8.), REST6, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "speed limit"):
            check_line((6., *REST, 8.), changed(REST6, 13, "1e-9"), narrow=NO)
        # The lower limit is 2, and its allowance twice as large: the low row may not pass 1 downwards either.
        with self.assertRaisesRegex(AssertionError, "speed limit"):
            check_line((6., *REST, 8.), changed(REST6, 5, "1.4142135633730949"), narrow=NO)

    def test_the_rule_has_an_allowance(self):
        # The furthest motion ends at 2. One binary64 number beyond is within half the allowance, 1e-11 beyond is not.
        check_line((2., *REST, 4.), REST2, narrow=NO)
        beyond = (math.nextafter(2., math.inf), *REST, 4.)
        check_line(beyond, REST2, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "the rule does not refuse"):
            check_line(beyond, NO, narrow=NO)
        check_line((2.00000000001, *REST, 4.), NO, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "not the one of the narrowed limits"):
            check_line((2.00000000001, *REST, 4.), REST2, narrow=NO)
        for wrong in ([INVALID], [], REST2 + ['0'], ["exact", "2", "2"]):
            with self.assertRaises(AssertionError):
                check_line((2., *REST, 4.), wrong, narrow=NO)

    def test_no_answer_is_only_for_a_target_within_the_rule(self):
        self.assertEqual(check_line((1., *REST, 8.), [UNDECIDED], narrow=NO), UNDECIDED)
        with self.assertRaises(AssertionError):
            check_line((1., *REST, 8.), [UNDECIDED], narrow=REST1)
        check_line((1., *REST, 8.), REST1, narrow=NO)

    def test_narrowed_limits(self):
        # The answer is the one for the narrowed limits, byte for byte, and it is checked as that.
        self.assertTrue(checker.refused(OUTSIDE)[0])
        check_line(OUTSIDE, INNER, narrow=INNER)
        with self.assertRaisesRegex(AssertionError, "not the one of the narrowed limits"):
            check_line(OUTSIDE, INNER, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "the narrowed limits have a motion"):
            check_line(OUTSIDE, NO, narrow=INNER)
        with self.assertRaises(AssertionError):
            check_line(OUTSIDE, INNER, narrow=changed(INNER, 2, "1.0"))
        self.assertEqual(checker.narrowed(OUTSIDE), (*OUTSIDE[:5], 1.4477467223597364, 256.0, 1e-06, 8.0))

    def test_both_held(self):
        check_line((0., 0., 0., 0., 0., -20., 20., -1., 2., 1., 10.), HELD, narrow=NO)

    def test_a_hold_keeps_an_end_speed_on_the_limit_that_a_cruise_cannot(self):
        self.assertEqual(numbers(BRINK)[0], (2, 6))
        check_line(BRINK, BRINK_ROWS, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "speed limit"):
            check_line(BRINK, BRINK_CRUISE, narrow=NO)
        with self.assertRaisesRegex(AssertionError, "negative time"):
            check_line(BRINK, [*BRINK_CRUISE[:12], "2.6075393115598792e2", *BRINK_CRUISE[13:]], narrow=NO)
        self.assertIn(BRINK, list(checker.cases(0)))

    def test_requests_with_a_start_that_reaches_the_speed_limit(self):
        made = list(checker.brink_cases(30, random.Random(5)))
        self.assertEqual(len(made), 30)
        for case in made:
            _, v, b, w, f, lo, hi, _, _, j, _ = case
            self.assertTrue(checker.directional(case))
            self.assertIn(1e-6, (hi, -lo))
            self.assertEqual(w, hi if f > 0 else lo)
            self.assertGreaterEqual(b * f, 0)
            self.assertNotEqual(numbers((0., *case[1:]))[1], None)

    def test_lower_limit_counts(self):
        # With a_max in both directions the move takes 4 s. The lower limit is half of what that needs.
        check_line(WEAK, NO, narrow=NO)
        with self.assertRaises(AssertionError):
            check_line(WEAK, GAP4, narrow=NO)
        self.assertEqual(numbers(WEAK)[0], (4, 0))
        check_line((*WEAK[:-1], 5.), WEAK5, narrow=NO)

    def test_single_ramp(self):
        # At J=2 a single rise for three seconds ends at a=6, v=9 and x=9.
        single = (9., 0., 0., 9., 6., -1., 12., -2., 6., 2., 3.)
        low, high, _, _ = solution(single)
        self.assertEqual(low[2], -9)
        self.assertEqual(high[2], 9)
        self.assertEqual(high[0], 1)

    def test_removal(self):
        check_line((0., 1., 1., 0., 0., -2., 1., -3., 2., 1., 8.), [INVALID])
        check_line((0., 0., 0., -2., 1., -2., 1., -3., 2., 1., 8.), [INVALID])

    def test_equal_limits_are_the_other_solver(self):
        case = (1., 0., 0., 0., 0., -2., 2., -1., 1., 1., 6.)
        with self.assertRaises(AssertionError):
            check_line(case, HELD)

    def test_below_the_least_time(self):
        # The reference of the least-time checker, which does not use the table: 2 in less than 4 s is too far.
        self.assertTrue(checker.below_least((2., *REST, 3.9)))
        self.assertFalse(checker.below_least((2., *REST, 4.)))
        self.assertFalse(checker.below_least((*GAP, 1.)))      # inside the gap, and after the least time 0
        # A motion at constant speed for the shortest duration there is. The reference of the least time has only a
        # detour for it once the speed is not on its limit; below SHORTEST it is not asked.
        short = (-5.06e-321, -1024., 0., -1024., 0., -1024.0000000000002, .7279941347572465, -256., 16.,
                 999999999.9999999, 5e-324)
        self.assertEqual(numbers(short)[0], (2, 2))
        self.assertGreater(checker.least_time(short[:-1]), 40000)
        self.assertFalse(checker.below_least(short))
        self.assertTrue(checker.below_least((2., *REST, checker.SHORTEST)))

    def test_check_asks_for_every_kind(self):
        cases = written(f"{i} {KIND} {' '.join(map(repr, (*GAP, t)))}" for i, t in enumerate((0., 1., 4.)))
        narrow = written(f"{i} {IMPOSSIBLE}" for i in range(3))
        results = written(["0 " + " ".join(GAP0), f"1 {IMPOSSIBLE}", "2 " + " ".join(GAP4)])
        with self.assertRaisesRegex(AssertionError, "no case of"):
            checker.check(cases, results, narrow)
        wrong = written(["0 " + " ".join(GAP0), "1 " + " ".join(GAP4), "2 " + " ".join(GAP4)])
        with self.assertRaisesRegex(ValueError, "^1 an answer where the rule refuses"):
            checker.check(cases, wrong, narrow)
        with self.assertRaisesRegex(ValueError, "^0 no answer for the narrowed limits"):
            checker.check(cases, results, written(f"{i} {IMPOSSIBLE}" for i in (1, 2)))

    def test_a_failure_in_any_part_names_its_request(self):
        cases = written(f"{i} {KIND} {' '.join(map(repr, (*GAP, 0.)))}" for i in range(40))
        narrow = written(f"{i} {IMPOSSIBLE}" for i in range(40))
        right = [f"{i} " + " ".join(GAP0) for i in range(40)]
        with self.assertRaisesRegex(ValueError, "^37 negative time$"):
            checker.check(cases, written([*right[:37], "37 " + " ".join(GAP4), *right[38:]]), narrow)
        # An error that is no finding of the checker keeps its kind and says for which request it was raised.
        with self.assertRaises(IndexError) as raised:
            list(parallel.each(str.__getitem__, [("ab", 0)] * 20 + [("cd", 2)]))
        self.assertEqual(raised.exception.__notes__, ["request cd"])

    @unittest.skipIf(len(os.sched_getaffinity(0)) < 2, "one processor")
    def test_requests_run_side_by_side(self):
        with tempfile.TemporaryDirectory() as folder:
            here, there = os.path.join(folder, "0"), os.path.join(folder, "1")
            list(parallel.each(meet, [(here, there), (there, here)], chunk=1))

    def test_no_answer_fails_the_check(self):
        kept = checker.REQUIRED
        checker.REQUIRED = []
        try:
            cases = written([f"0 {KIND} {' '.join(map(repr, (1., *REST, 8.)))}"])
            narrow = written([f"0 {IMPOSSIBLE}"])
            checker.check(cases, written(["0 " + " ".join(REST1)]), narrow)
            with self.assertRaisesRegex(AssertionError, "^0: a request without an answer"):
                checker.check(cases, written([f"0 {UNDECIDED}"]), narrow)
        finally:
            checker.REQUIRED = kept

    def test_widened(self):
        # Equal limits with a motion: no widened request may be refused. From different limits the same, unless the
        # answer was one of narrowed limits to a target that the rule refuses. Every answer is checked in full.
        equal = (2., 0., 0., 0., 0., -2., 2., -1., 1., 1., 4.)
        cases = written([f"0 {KIND} {' '.join(map(repr, equal))}", f"1 {KIND} {' '.join(map(repr, OUTSIDE))}"])
        middle = "ok 1.0 1.0 -1 3 1.0 1.0 0.0 0.0 1 3 1.0 1.0 0.0 0.0"
        results = written(["0 " + middle, "1 " + " ".join(INNER)])
        wide = written(checker.wide_rows(cases, results))
        with open(wide) as stream:
            rows = [line.split() for line in stream]
        keys = [row[0] for row in rows]
        self.assertEqual(keys, ["0.0", "0.1", "0.2", "0.3", "1.0", "1.1", "1.2", "1.3"])
        self.assertEqual(float(rows[0][7]), math.nextafter(-2., -math.inf))
        # The program's answers: rows of its own from equal limits, the narrowed limits from OUTSIDE.
        whole = "ok {} 1.0 -1 1 1.0 1.0 0.0 0.0 1 1 1.0 1.0 0.0 0.0"
        inner = " ".join(INNER)
        moved = inner.replace("1 4 0.0 0.0", "1 4 1.4901161193847653e-11 1.4901161193847653e-11")
        lifted = inner.replace("ok 3.8146972656250000e-6", "ok 3.8146972656250008e-6")
        answers = [whole.format("1.0"), whole.format("1.0"), whole.format("1.0000000000000002"),
                   whole.format("1.0000000000000002"), inner, moved, inner, lifted]
        narrow = written([f"{key} {middle}" for key in keys[:4]] + [f"{key} {text}" for key, text in zip(keys[4:], answers[4:])])

        def answered(change=None):
            return written(f"{key} {(change or {}).get(key, text)}" for key, text in zip(keys, answers))
        checker.widened(cases, results, wide, answered(), narrow, least=8)
        # A refusal after a widening from equal limits: the narrowed limits are the old ones and have a motion.
        with self.assertRaisesRegex(AssertionError, "^0.2: no answer, and the narrowed limits have a motion"):
            checker.widened(cases, results, wide, answered({"0.2": IMPOSSIBLE}), narrow, least=1)
        with self.assertRaisesRegex(AssertionError, "too few"):
            checker.widened(cases, results, wide, answered(), narrow, least=9)
        # `ok` is not taken on its word: no rows, rows that miss the target, a row that breaks a limit.
        for wrong in ("ok", whole.format("1.0").replace("ok 1.0 1.0", "ok 1.0 0.5"),
                      whole.format("1.0").replace("1 1 1.0 1.0 0.0 0.0", "1 1 1.5 0.5 0.0 0.0")):
            with self.assertRaisesRegex(AssertionError, "^0.1: "):
                checker.widened(cases, results, wide, answered({"0.1": wrong}), narrow, least=1)
        # A refusal where the narrowed limits have a motion, and an answer that is not theirs.
        with self.assertRaisesRegex(AssertionError, "^1.0: "):
            checker.widened(cases, results, wide, answered({"1.0": IMPOSSIBLE}), narrow, least=1)
        with self.assertRaisesRegex(AssertionError, "^1.1: "):
            checker.widened(cases, results, wide, answered({"1.1": inner}), narrow, least=1)

    def test_rationals_and_table(self):
        cases = written(f"{i} {KIND} {' '.join(map(repr, case))}" for i, case in enumerate(
            [(*GAP, 5.), (*GAP, 1.), (*GAP, math.nan), (1., 0., 0., 0., 0., -2., 2., -1., 1., 1., 6.)]))
        lines = list(checker.rationals(cases))
        self.assertEqual([line.split()[0] for line in lines], ["0", "0+", "0-", "1", "1+", "1-"])
        self.assertEqual(lines[0].split()[1:7], ["0", "1", "0", "1", "1", "1"])
        # The targets of the rule: half the allowance before and after D = 0. The allowance is a little above
        # 2^-43 V T with V = 4 and T = 5.
        before, after = (Q(int(line.split()[1]), int(line.split()[2])) for line in lines[1:3])
        self.assertEqual(before, -after)
        self.assertTrue(Q(10, 2**43) < after < Q(10, 2**43) * (1 + Q(1, 2**1000)))
        right = ["0 4 5", "0+ 4 5", "0- 4 5", "1 0 0", "1+ 0 0", "1- 0 0"]
        with self.assertRaisesRegex(AssertionError, "no case of"):
            checker.table(cases, written(right))
        with self.assertRaisesRegex(AssertionError, "0: Lean has"):
            checker.table(cases, written(["0 5 4", *right[1:]]))
        # Lean's table refuses the target of the rule where the checker has a motion that near, and the reverse.
        with self.assertRaisesRegex(AssertionError, "0[+]: Lean has 0 for the direction high"):
            checker.table(cases, written([right[0], "0+ 4 0", *right[2:]]))
        with self.assertRaisesRegex(AssertionError, "1-: Lean has 5 for the direction low"):
            checker.table(cases, written([*right[:5], "1- 5 0"]))
        with self.assertRaisesRegex(AssertionError, "missing"):
            checker.table(cases, written(right[:3]))

    def test_against(self):
        feasible, refused = (1., *REST, 8.), (2., *REST, 3.)
        cases = written(f"{i} {KIND} {' '.join(map(repr, case))}" for i, case in enumerate([feasible, refused]))
        results = written(["0 " + " ".join(REST1), f"1 {IMPOSSIBLE}"])
        tail = "1 0 0 0 0 0 0"
        self.assertEqual(len(list(checker.oracle_rows(cases))), 2)
        checker.against(cases, results, written([f"0 1 8.0 {tail}", f"1 1 4.0 {tail}"]), least=1)
        # Ruckig keeps a duration that is refused here, or takes less than its minimum.
        for theirs in ([f"0 1 8.0 {tail}", f"1 1 3.0 {tail}"], [f"0 1 7.0 {tail}", f"1 1 4.0 {tail}"]):
            with self.assertRaisesRegex(AssertionError, "Ruckig disagrees"):
                checker.against(cases, results, written(theirs), least=1)
        # Ruckig gives an error where the program refuses: that says nothing, and it is all there is.
        with self.assertRaisesRegex(AssertionError, "errors where the program refuses"):
            checker.against(cases, results, written([f"0 1 8.0 {tail}", f"1 -110 0 {tail}"]), least=1)
        # Ruckig misses the only motion compared.
        with self.assertRaisesRegex(AssertionError, "too few|misses"):
            checker.against(cases, results, written([f"0 1 9.0 {tail}", f"1 1 4.0 {tail}"]), least=1)
        with self.assertRaisesRegex(AssertionError, "missing"):
            checker.against(cases, results, written([f"0 1 8.0 {tail}"]), least=1)

    def test_next_to_an_end_is_not_compared(self):
        self.assertFalse(checker.clear((2., *REST, 4.)))       # the target is the end of the furthest motion
        self.assertTrue(checker.clear((1., *REST, 8.)))
        self.assertTrue(checker.clear((2., *REST, 3.)))
        self.assertFalse(checker.clear((*GAP, 4.)))            # the first duration after the gap
        # A duration that stands alone: all speeds are below zero, the least time is 3e-14 s more than the duration
        # and no motion takes a little longer. Each of the four probes at the corners is refused too.
        alone = (-.9584846508429231, -1.0355505659486595, .015625, -1.2378498675743024, -.2421579267633373,
                 -1.2378498675743024, 1.8041329837034297, -.2421579267633373, .015625, 16., .8439778557898069)
        self.assertIsNone(checker.solution(alone))
        self.assertFalse(checker.clear(alone))
        self.assertTrue(checker.clear((*alone[:-1], .7)))
        # A displacement of zero that is the end of the least motion: zero is moved too.
        edge = (0., 0., -1., 1.5, 2., -2., 4., -1., 2., 1., 3.)
        self.assertEqual(numbers(edge)[0], (2, 1))
        self.assertIsNone(solution((-5e-324, *edge[1:])))
        self.assertFalse(checker.clear(edge))

    def test_clear_does_not_hide_a_broken_row(self):
        def broken(joint, time):
            raise AssertionError("a limit is not kept")
        kept = checker.extreme
        checker.extreme = broken
        try:
            with self.assertRaisesRegex(AssertionError, "a limit is not kept"):
                checker.clear((1., *REST, 8.))
        finally:
            checker.extreme = kept
