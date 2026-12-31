"""The checker of groups in the fast planner follows a motion to its end, and reads the kept wrong answers."""
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fast_group
from check_fast_group import CLAUSE, INF, Joint, Move, Planner, Ramps, along, joint, kept, lifted, main, most_refused, move, nearest, off, read_cases


class FastGroupChecker(unittest.TestCase):
    def test_follows_a_motion_with_a_jerk_limit(self):
        q = joint([0, 0, 0, 2, 0, 0, 9, 9, 1])
        for kinds, mix, end in ((2, 1, 2), (2, 0, -2), (0, 1, 2), (0, 0, -2), (0, .5, 0)):
            r = move([4, 1, mix, kinds, *[1, 1, 0, 0, 0] * 2])
            self.assertEqual(along(q, r, 4), [end, 0, 0])
        self.assertEqual(along(q, move([4, 1, 1, 2, *[1, 1, 0, 0, 0] * 2]), 2), [1, 1, 0])
        self.assertEqual(along(joint([0, 0, 1, 1, 0, 0, 9, 9, 1]), move([3, 1, 1, 2, *[1, 1, 0, 0, 0] * 2]), 1)[1:], [.5, 0])

    def test_follows_a_motion_without_one(self):
        q = joint([0, 0, 0, 1, 0, 0, 2, 1, INF])
        self.assertEqual(along(q, Ramps(2, 1, 1, 0, 1), 1), [.5, 1, 0])
        self.assertEqual(along(q, Ramps(2, 1, 1, 0, 1), 2), [1, 0, 0])

    def test_the_phases_as_written(self):
        q = joint([0, 0, 0, 1, 0, 0, 2, 1, INF])
        self.assertFalse(off(q, Ramps(2, 1, 1, 0, 1)))
        for wrong in ((2, 1, 0, 0, 0), (2, 1, 2, 0, 0), (2, 1, 1, 1, 0), (1, 1, .5, 0, .5), (2, 1, 1.5, -1, 1.5)):
            self.assertTrue(off(q, Ramps(*wrong)), wrong)
        hold = joint([0, 0, 0, 2, 0, 0, 1, 1, INF])
        self.assertFalse(off(hold, Ramps(3, 1, 1, 1, 1)))
        self.assertTrue(off(hold, Ramps(3, 1, 1 + 2 ** -50, 1, 1 + 2 ** -50)))
        late = joint([0, 1, 0, 1.5 - 2 ** -43, 2, 0, 3, 1, INF])
        self.assertTrue(off(lifted(late), Ramps(1 - 2 ** -43, 2, 1, 0, 0)))
        self.assertFalse(off(lifted(late), Ramps(1 - 2 ** -43, 2, 1 - 2 ** -42, 2 ** -43, 0)))
        near = joint([0, 1, 0, 1.5 - 2 ** -52, 2, 0, 3, 1, INF])
        self.assertFalse(off(near, Ramps(1, 2, 1, 2 ** -52, 0)))
        self.assertTrue(off(joint([0, 1, 0, 1.5 - 9 * 2 ** -52, 2, 0, 3, 1, INF]), Ramps(1, 2, 1, 2 ** -52, 0)))
        self.assertTrue(off(hold, Ramps(3, 1, 1 + 3 * 2 ** -52, 1, 1 - 3 * 2 ** -52)))
        self.assertFalse(off(hold, Ramps(3, 1, 1, 1 + 2 ** -52, 1)))
        beside = joint([0, 0, 0, -7 / 16 + 2 ** -51, -.5, 0, 3, 2, INF])
        self.assertTrue(off(beside, Ramps(1, -.5, 1 / 4 + 2 ** -54, 3 / 4 + 2 ** -53, 0)), "only the written lengths miss the target")
        self.assertFalse(off(beside, Ramps(1, -.5, 1 / 4, 3 / 4, 0)))
        back = joint([0, 0, 0, 1, 0, 0, 1, 1, 1])
        self.assertTrue(off(back, move([3, 1, 1, 2, *[1, 1, 0, 0, 0] * 2])))
        hold = lifted(joint([0, 1, 0, 8, 1, 0, 3, 1, 1]))
        self.assertTrue(off(hold, move([5, 1, 1, 2, *[1, 1, -2 ** -42, 0, 1] * 2])))
        jerk = joint([0, 0, 0, -2, 0, 0, 9, 9, 1])
        self.assertFalse(off(jerk, move([4, 1, 0, 2, *[1, 1, 0, 0, 0] * 2])))
        self.assertTrue(off(jerk, move([4, 1, 1, 2, *[1, 1, 0, 0, 0] * 2])))

    def test_how_near_a_short_motion_ends(self):
        self.assertAlmostEqual(nearest(joint([0, 1, 0, 1.5 - 2 ** -52, 2, 0, 3, 1, INF])), .125)
        self.assertEqual(nearest(joint([0, 0, 0, 1, 1, 0, 2, 1, 1])), 0)
        self.assertLess(nearest(joint([0, 1, 1, 1 + 1 / 2 - 1 / 6, 1.5, 0, 9, 9, 1])), 1)
        self.assertGreater(nearest(joint([0, 1, 1, 4, 1, 1, 3, 1, 1])), 100)
        self.assertGreater(nearest(joint([0, 0, 0, 1 + 2 ** -30, 1, 0, 2, 1, 1])), 100)

    def test_raised_limits(self):
        self.assertEqual(lifted(joint([0, 1, 0, 8, 1, 0, 2, 1, 1])).limits.v_max, 2 + 2 ** -41)
        self.assertEqual(lifted(joint([0, 1, 0, 8, 1, 0, 2, 1, INF])).limits.j_max, INF)
        for keeps in ([0, 1.5, 1.1, 8, 1, 0, 2, 1, 1], [0, 1.9, .9, 8, 1, 0, 2, 1, 1], [0, 1, 0, 8, 1, 0, 999999999.5, 1, 1]):
            self.assertEqual(lifted(joint(keeps)).limits.a_max, 1)

    def test_no_requests_is_no_pass(self):
        for count in ("0", "-1"):
            with patch.object(sys, "argv", ["", "no library", count]), self.assertRaisesRegex(SystemExit, "REQUESTS"):
                main()

    def test_a_planner_that_never_answers_is_refused(self):
        self.assertLess(most_refused(.0074, 20000), 200)
        self.assertGreater(20, most_refused(.0001, 20000))

        class Never:
            raised = False

            def call(self, *asked):
                return 9

            def plan(self, joints, jerk, raised=True):
                return 9, []

            def judge(self, joints, answers, jerk):
                return 512

        with patch.object(sys, "argv", ["", "no library", "1"]), patch("check_fast_group.Planner", lambda _: Never()), \
                redirect_stdout(StringIO()) as said:
            self.assertTrue(main())
        self.assertIn("no motion to restart from", said.getvalue())

    def test_a_judge_that_has_no_answer_says_so(self):
        planner = object.__new__(Planner)
        for said in (0, 1, 256, 512, 513):
            planner.library = SimpleNamespace(fast_judge_group=lambda *asked: said, fast_judge_plain_group=lambda *asked: said)
            for jerk in (True, False):
                self.assertEqual(planner.judge([], [], jerk), said)

    def test_an_answer_that_the_judge_cannot_compare_needs_a_joint_that_is_no_sooner(self):
        joints = (Joint * 2)(*[joint([0, 0, 0, 0, 0, 0, 1, 1, 1])] * 2)
        for said, sure, wrong in ((0, False, False), (512, True, False), (512, False, True), (513, True, True), (1, True, False), (1, False, True), (2, True, True)):
            planner = SimpleNamespace(raised=False, judge=lambda *asked: said, unbeaten=lambda q, time: sure)
            with patch.object(check_fast_group, "off", lambda q, r: False):
                self.assertEqual(check_fast_group.bad_answer(planner, joints, (Move * 2)(), True), wrong)

    def test_the_judge_is_told_how_many_answers_there_are(self):
        planner = object.__new__(Planner)
        planner.library = SimpleNamespace(fast_judge_group=lambda joints, n, answers, m: 0 if n.value == m.value else 256)
        joints = (Joint * 1)(joint([0, 0, 0, 0, 0, 0, 1, 1, 1]))
        self.assertEqual(planner.judge(joints, (Move * 0)(), True), 256)
        self.assertEqual(planner.judge(joints, (Move * 1)(), True), 0)

    def test_kept_wrong_answers(self):
        cases = kept()
        self.assertEqual(len(cases), len(list(read_cases())))
        for fault, _, joints, wrong in cases:
            self.assertIn(fault, CLAUSE)
            self.assertEqual(len(joints), len(wrong))

    def test_lost_wrong_answers_are_no_pass(self):
        lines = check_fast_group.CASES.read_text().splitlines()
        for left in (["# none"], [x for x in lines if "OVER-LIMIT" not in x] + lines[-1:], lines[:-1]):
            with patch.object(check_fast_group, "CASES", SimpleNamespace(read_text=lambda: "\n".join(left), name="cases")), self.assertRaisesRegex(SystemExit, "belong there"):
                kept()


if __name__ == "__main__":
    unittest.main()
