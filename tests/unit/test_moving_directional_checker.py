"""The checker of `movingdirectional` accepts right rows and refuses wrong ones, its root enclosures hold the roots,
and its table is the table of the contract. The answers here are the text of the two programs."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fixed_directional as single
import check_moving_directional as checker
from check_moving_directional import (ALONE, FAR, GAP, LEVEL, SHORT, SOLO, STILL, TOO_LONG, UNDECIDED, Poly, Table, check_line,
                                      common, enclose, marks, program_text, sign_at, sturm)
from check_position_jerk_directional import mirror, valid
from common import INVALID

THIRD = (Q(2, 27), 0, 1, Q(1, 2), 2, -1, 10, -1, 2, 3)     # the example of docs/trust.md: 1/3 s alone, then 5/3 s and more

# Answers of fixed_duration_general_cli, without the id.
GAP0 = ("ok 1.0000000000000000e0 1.0000000000000000e0 -1 0 -1.0000000000000000e0 1.0000000000000000e0 "
        "0.0000000000000000e0 0.0000000000000000e0 1 0 1.0000000000000000e0 -1.0000000000000000e0 "
        "0.0000000000000000e0 0.0000000000000000e0").split()
GAP4 = ("ok 1.0000000000000000e0 1.0000000000000000e0 -1 1 1.0000000000000000e0 1.0000000000000000e0 "
        "0.0000000000000000e0 0.0000000000000000e0 1 1 1.0000000000000000e0 1.0000000000000000e0 "
        "0.0000000000000000e0 0.0000000000000000e0").split()
GAP5 = ("ok 1.0000000000000000e0 5.0000000000000000e-1 -1 1 1.0000000000000000e0 1.0000000000000000e0 "
        "5.0000000000000000e-1 5.0000000000000000e-1 1 1 1.0000000000000000e0 1.0000000000000000e0 "
        "5.0000000000000000e-1 5.0000000000000000e-1").split()
SHORT3 = ("ok 1.2500000000000000e-1 9.8484848484848475e-1 -1 1 1.2500000000000000e-1 1.2500000000000000e-1 "
          "1.2500000000000000e0 1.2500000000000000e0 1 1 1.2500000000000000e-1 1.2500000000000000e-1 "
          "1.2500000000000000e0 1.2500000000000000e0").split()
SHORT4 = ("ok 1.2500000000000000e-1 7.6666666666666661e-1 -1 1 1.2500000000000000e-1 1.2500000000000000e-1 "
          "1.7500000000000000e0 1.7500000000000000e0 1 1 1.2500000000000000e-1 1.2500000000000000e-1 "
          "1.7500000000000000e0 1.7500000000000000e0").split()
SHORT5 = ("ok 6.2500000000000000e-2 8.2820512820512815e-1 -1 1 6.2500000000000000e-2 6.2500000000000000e-2 "
          "2.3750000000000000e0 2.3750000000000000e0 1 1 6.2500000000000000e-2 6.2500000000000000e-2 "
          "2.3750000000000000e0 2.3750000000000000e0").split()
LEVEL3 = ("ok 1.0000000000000000e0 9.9999999999999989e-1 -1 3 7.9370052598409979e-1 7.9370052598409979e-1 "
          "0.0000000000000000e0 0.0000000000000000e0 1 3 7.9370052598409979e-1 7.9370052598409979e-1 "
          "0.0000000000000000e0 0.0000000000000000e0").split()
SOLO1 = ("ok 6.0000000000000000e0 1.0000000000000000e0 -1 2 -3.0000000000000000e0 6.0000000000000000e0 "
         "0.0000000000000000e0 0.0000000000000000e0 1 0 3.0000000000000000e0 -3.0000000000000000e0 "
         "0.0000000000000000e0 0.0000000000000000e0").split()
NO = ["ErrorImpossible"]
LEVEL_T = "3.1748021039363992e0"                           # the least time of LEVEL, as both programs print it


def group(t, *answers):
    """The row of moving_axes_general_cli that is made of these answers of the one-joint program."""
    return ["ok", str(len(answers)), t, *(word for answer in answers for word in answer[1:])]


BOTH4 = group("4.0000000000000000e0", GAP4, SHORT4)        # the program's row for [GAP, SHORT]
BOTH5 = group("5.0000000000000000e0", GAP5, SHORT5)        # a later duration, with the answers of the one-joint program
LEVEL_ROW = group(LEVEL_T, LEVEL3)                         # the program's row for [LEVEL], of either kind of request


def written(lines):
    handle, path = tempfile.mkstemp(text=True)
    with os.fdopen(handle, "w") as stream:
        stream.write("".join(line + "\n" for line in lines))
    return path


def changed(words, at, value):
    return [*words[:at], value, *words[at + 1:]]


def case_line(name, joints):
    return f"{name} {checker.KIND} {len(joints)} {checker.text(x for joint in joints for x in joint)}".rstrip()


def line(name, words):
    return " ".join([name, *words])


class Roots(unittest.TestCase):
    def test_known_roots(self):
        # (T - 1)^2 (T - 3): a root that is counted twice is found once, and both are binary64 numbers.
        self.assertEqual(enclose((3, -7, 5, -1), 10.0), {1.0, 3.0})
        self.assertEqual(enclose((3, -7, 5, -1), 2.0), {1.0})
        self.assertEqual(enclose((3, -7, 5, -1), 3.0), {1.0, 3.0})
        self.assertEqual(enclose((0, -2, 1), 5.0), {0.0, 2.0})
        self.assertEqual(enclose((0, 0, 1), 5.0), {0.0})
        self.assertEqual(enclose((1, 0, 1), 7000.0), set())
        self.assertEqual(enclose((-8, 1), 5.0), set())
        self.assertEqual(enclose((8, 1), 5.0), set())
        self.assertEqual(enclose((-2, 0, 1), 5.0), {math.nextafter(math.sqrt(2), 0), math.sqrt(2)})
        self.assertEqual(enclose((-1, 3), 5.0), {1 / 3, math.nextafter(1 / 3, 1)})
        self.assertEqual(enclose((-1, 3), 0.0), set())
        self.assertEqual(enclose((0, 1), 0.0), {0.0})

    def test_roots_closer_than_two_numbers(self):
        # (T - 1)(T - 1 - 2^-60) (T - 2): two roots between 1 and the next binary64 number.
        p = (Poly((Q(-1), Q(1))) * Poly((-1 - Q(1, 2**60), Q(1))) * Poly((Q(-2), Q(1)))).whole()
        self.assertEqual(enclose(p, 7000.0), {1.0, math.nextafter(1.0, 2.0), 2.0})
        # A root below every binary64 number above 0, and one next to 7000.
        tiny = (Poly((-Q(1, 2**1080), Q(1))) * Poly((Q(-7000) + Q(1, 2**45), Q(1)))).whole()
        self.assertEqual(enclose(tiny, 7000.0), {0.0, 5e-324, math.nextafter(7000.0, 0), 7000.0})

    def test_every_root_is_enclosed(self):
        # Products of factors with known rational roots: each root in [0, 9] is a mark or between two neighbours.
        roots = [Q(0), Q(1, 3), Q(1, 3) + Q(1, 2**70), Q(1, 2), Q(5, 3), Q(7), Q(9), Q(-1), Q(12)]
        for first in range(len(roots)):
            for second in range(first, len(roots)):
                p = Poly((Q(1), Q(0), Q(1)))
                for root in (roots[first], roots[second], roots[(first + second) % len(roots)]):
                    p = p * Poly((-root, Q(1)))
                found = sorted(enclose(p.whole(), 9.0))
                for root in {roots[first], roots[second], roots[(first + second) % len(roots)]}:
                    near = [x for x in found if abs(Q(x) - root) <= abs(Q(math.nextafter(x, 99.)) - Q(x))]
                    self.assertEqual(bool(near), 0 <= root <= 9, (root, found))
                    if near:
                        self.assertTrue(any(Q(x) <= root for x in near) and any(Q(x) >= root for x in near))
                self.assertLessEqual(len(found), 6)

    def test_sturm_and_sign(self):
        self.assertEqual(len(sturm((3, -7, 5, -1))), 3)    # of (T - 1)(T - 3)
        self.assertEqual([sign_at((-2, 0, 1), x) for x in (0.0, 1.5, 5e-324, 1e300)], [-1, 1, -1, 1])
        self.assertEqual((Poly((Q(1), Q(2))) * Poly((Q(1, 2), Q(-3))) / 2 - Q(1, 4))(Q(1, 3)), Q(-2, 3))
        self.assertEqual(Poly((Q(1, 2), Q(-3, 4))).whole(), (-2, 3))


class TheTable(unittest.TestCase):
    def test_gap_of_the_spec(self):
        table = Table(GAP)
        self.assertEqual([table.numbers(Q(t)) for t in (0, 4, 5)], [(1, 1), (2, 2), (4, 5)])
        for t in (Q(1, 2**1074), Q(1), Q(2), Q(4) - Q(1, 2**60), Q(-1)):
            self.assertFalse(table.moves(t))
        for t in (Q(0), Q(4), Q(4) + Q(1, 2**60), Q(5), Q(7000)):
            self.assertTrue(table.moves(t))

    def test_single_duration_of_the_spec(self):
        table = Table(THIRD)
        for t in (Q(1, 3), Q(5, 3), Q(2), Q(100)):
            self.assertTrue(table.moves(t), t)
        for t in (Q(0), Q(1 / 3), Q(math.nextafter(1 / 3, 1)), Q(1, 2), Q(1), Q(5, 3) - Q(1, 2**70)):
            self.assertFalse(table.moves(t), t)
        # No binary64 number below 5/3 has the motion, and the first one above it has.
        self.assertGreater(Q(5 / 3), Q(5, 3))
        self.assertEqual(common([THIRD], 2.0, False), 5 / 3)
        self.assertIsNone(common([THIRD], 5 / 3, False))

    def test_single_duration_that_is_no_binary64_number(self):
        table = Table(ALONE)
        third = Q(1, 3)
        below = Q(math.nextafter(1 / 3, 0))
        above = Q(math.nextafter(1 / 3, 1))
        self.assertTrue(below < third < above)
        self.assertTrue(table.moves(third))
        self.assertFalse(table.moves(below))
        self.assertFalse(table.moves(above))
        self.assertEqual(common([ALONE], 1.0, False), 0.8816000679579244)
        self.assertIsNone(common([ALONE], 0.8816000679579244, False))
        self.assertEqual(common([ALONE, SHORT], 3.0, False), 2.0)
        self.assertIsNone(common([ALONE, SHORT], 2.0, False))

    def test_the_table_of_the_one_joint_checker(self):
        # The row numbers of check_fixed_directional.py, which builds the rows with their square roots.
        seen = Counter()
        for case in single.cases(120, 3):
            if single.directional(case):
                mine = Table(case[:10]).numbers(Q(case[10]))
                self.assertEqual(mine, single.numbers(case)[0], case)
                seen.update(mine)
        self.assertEqual(set(seen), set(range(7)))

    def test_no_change_between_marks(self):
        for joint in (GAP, SOLO, SHORT, mirror(SOLO), (.3, .1, -.2, .4, .7, -1., 2., -1.5, 1., 3.)):
            self.assertTrue(valid(joint))
            table, points = Table(joint), marks([joint], 40.0)
            for x, y in zip(points, points[1:]):
                if checker.ordinal(y) - checker.ordinal(x) == 1:
                    continue
                inside = {table.numbers(Q(x) + (Q(y) - Q(x)) * Q(k, 97)) for k in (1, 13, 48, 96)}
                self.assertEqual(len(inside), 1, (joint, x, y))

    def test_blocks_are_walked_once(self):
        class Whole(checker.Paths):
            def walked(self, key):
                return False
        for joint in (GAP, SOLO, LEVEL, FAR, (.3, .1, -.2, .4, .7, -1., 2., -1.5, 1., 3.)):
            short = Table(joint).polynomials()
            kept, checker.Paths = checker.Paths, Whole
            try:
                self.assertEqual(Table(joint).polynomials(), short)
            finally:
                checker.Paths = kept
            self.assertGreater(len(short), 10)

    def test_first_common_duration(self):
        self.assertEqual(common([GAP], 7000.0, True), 0.0)
        self.assertIsNone(common([GAP], 0.0, False))
        self.assertEqual(common([GAP], 0.0, True), 0.0)
        self.assertIsNone(common([GAP, SHORT], 4.0, False))
        self.assertEqual(common([GAP, SHORT], 4.0, True), 4.0)
        self.assertEqual(common([SHORT, GAP], 7000.0, True), 4.0)
        # Inside a gap between two marks, and a duration that stands alone on a binary64 number.
        self.assertEqual(common([SHORT], 3.0, False), 2.0)
        self.assertEqual(common([SOLO], 2.0, False), 1.0)
        self.assertIsNone(common([SOLO], 1.0, False))
        self.assertIsNone(common([SOLO, SHORT], 5.0, False))
        self.assertEqual(common([SOLO, SHORT], 6.0, False), 5.0)
        self.assertIsNone(common([FAR], 7000.0, True))
        seen = Counter()
        common([GAP, SHORT], 4.0, False, seen)
        self.assertGreater(seen["gaps"], 5)
        self.assertGreater(seen["marks"], seen["gaps"])


class Rows(unittest.TestCase):
    def test_right_rows(self):
        self.assertEqual(check_line([GAP], group("0.0000000000000000e0", GAP0), [GAP0]), "ok")
        self.assertEqual(check_line([GAP, SHORT], BOTH4, [GAP4, SHORT4]), "ok")
        self.assertEqual(check_line([SHORT, GAP], group("4.0000000000000000e0", SHORT4, GAP4), [SHORT4, GAP4]), "ok")
        self.assertEqual(check_line([SOLO], group("1.0000000000000000e0", SOLO1), [SOLO1]), "ok")
        self.assertEqual(check_line([LEVEL], LEVEL_ROW, [LEVEL3], LEVEL_ROW), "ok")
        self.assertEqual(check_line([FAR], [TOO_LONG, "0"]), TOO_LONG)
        self.assertEqual(check_line([SHORT, FAR], [TOO_LONG, "0"]), TOO_LONG)
        self.assertEqual(check_line([], [INVALID, "0"], [], [INVALID, "0"]), INVALID)
        self.assertEqual(check_line([(math.nan, *SHORT[1:])], [INVALID, "0"]), INVALID)

    def test_a_later_duration(self):
        with self.assertRaisesRegex(AssertionError, "exact motion at 4.0, which is earlier"):
            check_line([GAP, SHORT], BOTH5, [GAP5, SHORT5])
        with self.assertRaisesRegex(AssertionError, "exact motion at 0.0, which is earlier"):
            check_line([GAP], group("4.0000000000000000e0", GAP4), [GAP4])
        # One binary64 number after the first one.
        late = program_text(math.nextafter(4.0, 5.0))
        with self.assertRaisesRegex(AssertionError, "exact motion at 4.0, which is earlier"):
            check_line([GAP, SHORT], group(late, GAP4, SHORT4), [GAP4, SHORT4])
        # After a duration that stands alone.
        with self.assertRaisesRegex(AssertionError, "exact motion at 1.0, which is earlier"):
            check_line([SOLO], group("5.0000000000000000e0", SOLO1), [SOLO1])

    def test_refused_with_a_common_duration(self):
        with self.assertRaisesRegex(AssertionError, "refused, and every joint has an exact motion at 4.0"):
            check_line([GAP, SHORT], [TOO_LONG, "0"])
        with self.assertRaisesRegex(AssertionError, "refused, and every joint has an exact motion at 1.0"):
            check_line([SOLO], [TOO_LONG, "0"])
        with self.assertRaisesRegex(AssertionError, "malformed error"):
            check_line([FAR], [TOO_LONG, "1"])

    def test_not_the_answer_of_the_one_joint_program(self):
        for at in (3, 4, 5, 6, 7, 10, 17, 30):
            word = BOTH4[at]
            other = word[:-3] + ("1" if word[-3] != "1" else "2") + word[-2:] if "." in word else "7"
            with self.assertRaisesRegex(AssertionError, "not the answer of the one-joint program"):
                check_line([GAP, SHORT], changed(BOTH4, at, other), [GAP4, SHORT4])
        with self.assertRaisesRegex(AssertionError, "joint 1: not the answer"):
            check_line([GAP, SHORT], BOTH4, [GAP4, SHORT5])
        with self.assertRaisesRegex(AssertionError, "joint 0: the one-joint program says ErrorImpossible"):
            check_line([GAP, SHORT], group("3.0000000000000000e0", GAP4, SHORT3), [NO, SHORT3])
        with self.assertRaisesRegex(AssertionError, "no answers of the one-joint program"):
            check_line([GAP, SHORT], BOTH4, None)
        with self.assertRaisesRegex(AssertionError, "no answers of the one-joint program"):
            check_line([GAP, SHORT], BOTH4, [GAP4])

    def test_malformed(self):
        for words, why in ((changed(BOTH4, 1, "3"), "not the number of joints"),
                           (BOTH4[:17], "malformed answer"), (BOTH4 + ["0"], "malformed answer"),
                           (changed(BOTH4, 2, "7000.5"), "not in"), (changed(BOTH4, 2, "-1.0"), "not in"),
                           (changed(BOTH4, 2, "nan"), "not in"), (["ErrorImpossible", "0"], "malformed answer"),
                           ([], "an empty answer")):
            with self.assertRaisesRegex(AssertionError, why):
                check_line([GAP, SHORT], words, [GAP4, SHORT4])
        with self.assertRaises(ValueError):
            check_line([GAP, SHORT], changed(BOTH4, 2, "four"), [GAP4, SHORT4])

    def test_invalid_input(self):
        for joints in ([], [(math.nan, *SHORT[1:])], [SHORT, (*SHORT[:5], 1., 2., -1., 2., 1.)],
                       [(.25, 3., 0., 0., 0., -1., 2., -1., 2., 1.), GAP], [(*SHORT[:9], 1e9)]):
            reference = [INVALID, "0"] if not joints else None
            check_line(joints, [INVALID, "0"], None, reference)
            for words in (BOTH4, [TOO_LONG, "0"], [UNDECIDED, "0", "4.0000000000000000e0"]):
                with self.assertRaisesRegex(AssertionError, "the input is not valid"):
                    check_line(joints, words, [GAP4, SHORT4], reference)
        with self.assertRaisesRegex(AssertionError, "the input is valid"):
            check_line([GAP, SHORT], [INVALID, "0"])
        with self.assertRaisesRegex(AssertionError, "malformed error"):
            check_line([], [INVALID], None, [INVALID])

    def test_equal_limits(self):
        other = changed(LEVEL_ROW, 4, "9.9999999999999978e-1")
        with self.assertRaisesRegex(AssertionError, "not that of the request for one limit"):
            check_line([LEVEL], LEVEL_ROW, [LEVEL3], other)
        with self.assertRaisesRegex(AssertionError, "not that of the request for one limit"):
            check_line([LEVEL], LEVEL_ROW, [LEVEL3], [TOO_LONG, "0"])
        with self.assertRaisesRegex(AssertionError, "no answer of the request for one limit"):
            check_line([LEVEL], LEVEL_ROW, [LEVEL3])
        # A joint with other limits beside it: no reference is asked for.
        seen = Counter()
        check_line([GAP, SHORT], BOTH4, [GAP4, SHORT4], None, seen)
        self.assertEqual(seen["equal limits"], 0)
        check_line([LEVEL], LEVEL_ROW, [LEVEL3], LEVEL_ROW, seen)
        self.assertEqual(seen["equal limits"], 1)

    def test_undecided(self):
        none = [UNDECIDED]
        # What the program may say if the one-joint program finds no rows for a joint at the first duration.
        self.assertEqual(check_line([GAP, SHORT], [UNDECIDED, "1", "4.0000000000000000e0"], [GAP4, none]), UNDECIDED)
        self.assertEqual(check_line([GAP, SHORT], [UNDECIDED, "0", "4.0000000000000000e0"], [none, SHORT4]), UNDECIDED)
        with self.assertRaisesRegex(AssertionError, "joint 0 has no exact motion at this duration"):
            check_line([GAP, SHORT], [UNDECIDED, "1", "3.0000000000000000e0"], [NO, none])
        with self.assertRaisesRegex(AssertionError, "joint 1 has no exact motion at this duration"):
            check_line([SHORT, GAP], [UNDECIDED, "0", "3.0000000000000000e0"], [none, NO])
        with self.assertRaisesRegex(AssertionError, "which is earlier"):
            check_line([GAP, SHORT], [UNDECIDED, "1", "5.0000000000000000e0"], [GAP5, none])
        with self.assertRaisesRegex(AssertionError, "joint 1 has an answer of the one-joint program"):
            check_line([GAP, SHORT], [UNDECIDED, "1", "4.0000000000000000e0"], [GAP4, SHORT4])
        with self.assertRaisesRegex(AssertionError, "joint 0: the one-joint program says ErrorImpossible"):
            check_line([GAP, SHORT], [UNDECIDED, "0", "4.0000000000000000e0"], [NO, SHORT4])
        for words in ([UNDECIDED, "2", "4.0000000000000000e0"], [UNDECIDED, "-1", "4.0000000000000000e0"],
                      [UNDECIDED, "1"], [UNDECIDED, "1", "4.0000000000000000e0", "0"]):
            with self.assertRaisesRegex(AssertionError, "malformed error"):
                check_line([GAP, SHORT], words, [GAP4, none])
        # A joint with equal limits needs no exact motion at the duration if the one-joint program answers it:
        # 3.17... is the least time of LEVEL rounded, and the table has no motion there or has one.
        t = float(LEVEL_T)
        exact = checker.exact_motion(LEVEL, t)
        self.assertEqual(check_line([LEVEL, STILL], [UNDECIDED, "1", LEVEL_T], [LEVEL3, none]), UNDECIDED)
        if not exact:
            with self.assertRaisesRegex(AssertionError, "joint 0 has no exact motion"):
                check_line([LEVEL, STILL], [UNDECIDED, "0", LEVEL_T], [none, GAP0])


class Files(unittest.TestCase):
    CASES = [("a", [GAP]), ("b", [GAP, SHORT]), ("b~perm", [SHORT, GAP]), ("c", [LEVEL]), ("e", [FAR]), ("f", [])]
    RESULTS = [("a", group("0.0000000000000000e0", GAP0)), ("b", BOTH4),
               ("b~perm", group("4.0000000000000000e0", SHORT4, GAP4)), ("c", LEVEL_ROW), ("e", [TOO_LONG, "0"]),
               ("f", [INVALID, "0"])]
    JOINTS = [("a:0", GAP0), ("b:0", GAP4), ("b:1", SHORT4), ("b~perm:0", SHORT4), ("b~perm:1", GAP4), ("c:0", LEVEL3)]
    EQUAL = [("c", LEVEL_ROW), ("f", [INVALID, "0"])]

    def judge(self, cases=None, results=None, joints=None, equal=None):
        paths = [written(case_line(*case) for case in (self.CASES if cases is None else cases))]
        for given, usual in ((results, self.RESULTS), (joints, self.JOINTS), (equal, self.EQUAL)):
            paths.append(written(line(*row) for row in (usual if given is None else given)))
        try:
            return checker.judge(*paths)
        finally:
            for path in paths:
                os.remove(path)

    def test_right_files(self):
        failure, seen = self.judge()
        self.assertIsNone(failure)
        self.assertEqual((seen["ok"], seen[TOO_LONG], seen[INVALID], seen["equal limits"], seen["variants"]),
                         (4, 1, 1, 2, 1))
        self.assertGreater(seen["gaps"], 10)

    def test_requests(self):
        cases, results = written(case_line(*case) for case in self.CASES), written(line(*row) for row in self.RESULTS)
        try:
            asked = list(checker.joint_rows(cases, results))
            equal = list(checker.equal_rows(cases))
        finally:
            os.remove(cases)
            os.remove(results)
        self.assertEqual([row.split()[0] for row in asked], [name for name, _ in self.JOINTS])
        self.assertEqual(asked[2], "b:1 fixeddirectional 0.25 0.0 0.0 0.0 0.0 -1.0 2.0 -1.0 2.0 1.0 4.0000000000000000e0")
        self.assertEqual(equal, ["c movinggeneral 1 1.0 0.0 0.0 0.0 0.0 1.0 1.0 1.0", "f movinggeneral 0"])

    def test_the_first_wrong_row_is_named(self):
        wrong = [row if row[0] != "b" else ("b", BOTH5) for row in self.RESULTS]
        late = [row for row in self.JOINTS if not row[0].startswith("b:")] + [("b:0", GAP5), ("b:1", SHORT5)]
        failure, _ = self.judge(results=wrong, joints=late)
        self.assertRegex(failure, "^b: every joint has an exact motion at 4.0")
        failure, _ = self.judge(joints=[(name, changed(words, 2, "0.5") if name == "b:1" else words)
                                        for name, words in self.JOINTS])
        self.assertRegex(failure, "^b: joint 1: not the answer")
        failure, _ = self.judge(equal=[("c", changed(LEVEL_ROW, 3, "1.0")), self.EQUAL[1]])
        self.assertRegex(failure, "^c: equal limits")
        failure, _ = self.judge(equal=self.EQUAL[1:])
        self.assertRegex(failure, "^c: no answer of the request for one limit")
        failure, _ = self.judge(joints=self.JOINTS[:2] + self.JOINTS[3:])
        self.assertRegex(failure, "^b: no answers of the one-joint program")
        failure, _ = self.judge(results=self.RESULTS[:-1])
        self.assertEqual(failure, "f: no result")
        failure, _ = self.judge(results=self.RESULTS + [("g", [INVALID, "0"])])
        self.assertEqual(failure, "g: a row for no case")
        failure, _ = self.judge(results=[("e", [INVALID, "0"]) if row[0] == "e" else row for row in self.RESULTS])
        self.assertRegex(failure, "^e: ErrorInvalidInput, and the input is valid")
        with self.assertRaises(AssertionError):
            self.judge(results=self.RESULTS + self.RESULTS[:1])

    def test_a_variant_has_the_duration_of_its_case(self):
        # Two right rows, but the second case is not the first in another order.
        cases = [("a", [GAP]), ("a~perm", [GAP, SHORT])]
        results = [self.RESULTS[0], ("a~perm", BOTH4)]
        joints = [("a:0", GAP0), ("a~perm:0", GAP4), ("a~perm:1", SHORT4)]
        failure, _ = self.judge(cases, results, joints, [])
        self.assertRegex(failure, r"^a~perm: \('ok', 4.0\), and a has \('ok', 0.0\)")
        failure, _ = self.judge(cases[1:], results[1:], joints[1:], [])
        self.assertEqual(failure, "a~perm: no case a before it")

    def test_check_fails(self):
        paths = [written([case_line("b", [GAP, SHORT])]), written([line("b", BOTH5)]),
                 written([line("b:0", GAP5), line("b:1", SHORT5)]), written([])]
        try:
            self.assertFalse(checker.check(*paths))
            with open(paths[1], "w") as stream:
                stream.write(line("b", BOTH4) + "\n")
            with open(paths[2], "w") as stream:
                stream.write(line("b:0", GAP4) + "\n" + line("b:1", SHORT4) + "\n")
            self.assertTrue(checker.check(*paths))
        finally:
            for path in paths:
                os.remove(path)


class Cases(unittest.TestCase):
    def test_cases(self):
        made = list(checker.cases(120, 5))
        self.assertEqual(repr(made), repr(list(checker.cases(120, 5))))
        names = [name for name, _ in made]
        self.assertEqual(len(set(names)), len(names))
        groups = dict(made)
        kinds = Counter()
        for name, joints in made:
            self.assertLessEqual(len(joints), 4)
            # The text reads back as the same numbers.
            again = checker.read_case(case_line(name, joints).split()[1:])
            self.assertEqual(list(map(repr, again)), list(map(repr, joints)))
            fine = bool(joints) and all(map(valid, joints))
            kinds["valid" if fine else "not valid"] += 1
            kinds["equal"] += fine and all(map(checker.same_limits, joints))
            kinds["mixed"] += fine and len({checker.same_limits(joint) for joint in joints}) == 2
            first = groups[name.split("~")[0]]
            if name.endswith("~perm"):
                kinds["perm"] += 1
                self.assertEqual(sorted(map(repr, joints)), sorted(map(repr, first)))
            elif name.endswith("~perm~mirror"):
                self.assertEqual(sorted(map(repr, map(mirror, joints))), sorted(map(repr, first)))
            elif name.endswith("~mirror"):
                kinds["mirror"] += 1
                self.assertEqual(repr(list(map(mirror, joints))), repr(first))
        for kind, least in (("valid", 120), ("not valid", 8), ("equal", 10), ("mixed", 20), ("perm", 20), ("mirror", 20)):
            self.assertGreaterEqual(kinds[kind], least, kind)
        for joints in ([], [GAP], [GAP, SHORT], [SOLO, SHORT], [FAR], [LEVEL]):
            self.assertIn(repr(joints), list(map(repr, groups.values())))

    def test_program_text(self):
        for t, words in ((0.0, "0.0000000000000000e0"), (4.0, "4.0000000000000000e0"), (0.5, "5.0000000000000000e-1"),
                         (5 / 3, "1.6666666666666667e0"), (7000.0, "7.0000000000000000e3"), (5e-324, "4.9406564584124654e-324")):
            self.assertEqual(program_text(t), words)
            self.assertEqual(float(words), t)


if __name__ == "__main__":
    unittest.main()
