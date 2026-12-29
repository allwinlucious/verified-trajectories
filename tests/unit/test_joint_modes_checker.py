"""tests/checks/check_joint_modes.py accepts the right answers for joints with modes and refuses wrong ones."""
import math
import os
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_joint_modes as checker
import motion
from motion import Joint

# Whether a joint starts outside its limits, and why, is asked of the library. The CI job that builds it runs these tests too.
needs_library = unittest.skipUnless(os.environ.get("MOTION_LIBRARY") or (Path(__file__).resolve().parents[2]/"build"/"libmotion.so").exists(),
                                    "the shared library is not built")


class Glide:
    """A joint with a constant acceleration from the state (p, v, a); `name` tells one motion from another."""
    recovery = 0.0  # it starts within its limits

    class Raw:
        def __init__(self, name):
            self.row, self.flip, self.words = 0, 0, (name,)

    def __init__(self, state=(0.0, 0.0, 0.0), duration=0.0, name="own"):
        self.state, self.duration, self._raw = state, duration, self.Raw(name)

    def sample(self, t):
        p, v, a = map(Fraction, self.state)
        t = Fraction(t)
        return motion.State(*map(checker.toward_zero, (p + v * t + a * t * t / 2, v + a * t, a)))


REST = Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
OFF = Joint((1, 2, 0.5), mode="off")


class Problems(unittest.TestCase):
    def refused(self, *arguments):
        self.assertNotEqual(checker.problems(*arguments), [])

    def test_a_joint_that_is_off(self):
        want = [None]
        self.assertEqual(checker.problems([OFF], [Glide(OFF.current)], want), [])
        self.refused([OFF], [Glide((1, 0, 0))], want)  # it stands still
        self.refused([OFF], [Glide((1, 2, 0))], want)  # its acceleration is gone
        self.refused([OFF], [Glide(OFF.current, duration=1.0)], want)

    def test_another_motion_a_missing_one_and_a_wrong_error(self):
        joints, want = [REST, REST], [Glide(duration=2.0), Glide(duration=2.0, name="other")]
        self.assertEqual(checker.problems(joints, want, want), [])
        self.refused(joints, want[::-1], want)
        self.refused(joints, want[:1], want)
        self.refused(joints, "NoLine", want)
        self.refused(joints, "SpeedLimit", want)
        self.assertEqual(checker.problems(joints, "NoLine", {"NoLine"}), [])
        self.refused(joints, want, {"NoLine"})
        self.refused(joints, "InvalidInput", {"NoLine"})

    def test_a_joint_that_passes_its_speed_limit_after_its_end(self):
        ends = REST._replace(target=(0.5, 0.0, 0.5), mode="independent")
        late = [Glide(duration=1.0), Glide(duration=9.0)]
        self.refused([ends, REST], late, late)  # without an error
        self.assertEqual(checker.problems([ends, REST], "SpeedLimit", late), [])
        early = [Glide(duration=1.0), Glide(duration=2.0)]
        self.assertEqual(checker.problems([ends, REST], early, early), [])
        self.refused([ends, REST], "SpeedLimit", early)
        # In velocity control there is no speed limit.
        self.assertEqual(checker.problems([ends._replace(control="velocity"), REST], late, late), [])

    def test_a_speed_over_the_limit(self):
        fast = [Glide((0, 1.001, 0), duration=1.0)]
        self.refused([REST], fast, fast)


class Named(unittest.TestCase):
    """The joint that an error names. `alone` is replaced, so that the answers are known."""

    def right(self, name, at, joints, own=None):
        answers = iter(own or [object()] * len(joints))
        with mock.patch.object(checker, "alone", lambda joint: next(answers, object())):
            return checker.named_problems(joints, checker.Refusal(name, at)) == []

    @needs_library
    def test_an_error_of_one_joint(self):
        joints, own = [REST] * 3, [object(), checker.Refusal("InvalidInput"), checker.Refusal("TrajectoryDuration")]
        for at in (0, 1, 2, None):
            self.assertEqual(self.right("InvalidInput", at, joints, own), at == 1)
        self.assertFalse(self.right("TrajectoryDuration", 2, joints, own))
        self.assertTrue(self.right("InvalidInput", 1, [REST, OFF._replace(current=(0, math.nan, 0))], [object()]))

    @needs_library
    def test_a_group_as_a_whole(self):
        self.assertTrue(self.right("TrajectoryDuration", None, [REST, REST]))
        self.assertFalse(self.right("TrajectoryDuration", 0, [REST, REST]))
        self.assertFalse(self.right("TrajectoryDuration", None, [REST]))

    @needs_library
    def test_a_line(self):
        moving, line = REST._replace(current=(0, 0.1, 0)), REST._replace(mode="line")
        along = moving._replace(mode="line")
        there = REST._replace(target=(0, 0, 0), mode="line")
        x = along.target[0] - along.current[0]
        twice = along._replace(current=(1, -0.05, 0), target=(1 - x / 2, 0, 0))  # half as fast, in the other direction
        back = twice._replace(target=(1 + x / 2, 0, 0))
        for joints, named in (([REST, moving, REST], ()), ([REST, line], ()), ([line, line], ()), ([line, along, REST], {0}),
                              ([line, REST, line, there], ()), ([along, there, REST], ()),
                              ([along, along, REST], ()), ([along, REST, twice], ()), ([along, REST, back], {2})):
            for at in (None, 0, 1, 2, 3):
                with self.subTest(joints=joints, at=at):
                    self.assertEqual(self.right("NoLine", at, joints), at in named)

    def test_the_reference_without_a_motion(self):
        along = REST._replace(current=(0, 0.1, 0), mode="line")
        for answer, names in ((checker.Refusal("InvalidInput"), [0]), (object(), [])):
            with mock.patch.object(checker, "alone_within", lambda joint: answer):
                self.assertEqual(checker.line_fault([along, along]), names)

    def test_the_share_of_the_way(self):
        joints = [REST._replace(current=(0, 0.1, 0), mode="line")] * 2

        class Off(Glide):
            def sample(self, t):
                state = super().sample(t)
                return state._replace(p=state.p * (1 + 1e-9))
        same = Glide((0, 0.1, 0), duration=1.0)
        self.assertEqual(checker.line_problems(joints, [same, same], 1.0), [])
        self.assertNotEqual(checker.line_problems(joints, [same, Off((0, 0.1, 0), duration=1.0)], 1.0), [])

    def test_a_speed_limit_names_the_first_joint_that_passes_it(self):
        ends = REST._replace(target=(0.5, 0.0, 0.5), mode="independent")
        joints = [REST, ends, ends, REST._replace(mode="independent")]
        planned = [Glide(duration=1.0), Glide(duration=1.0), Glide(duration=1.0), Glide(duration=9.0)]
        with mock.patch.object(checker, "expected", lambda joints, pace: planned):
            for at in (None, 0, 1, 2, 3):
                with self.subTest(at=at):
                    self.assertEqual(self.right("SpeedLimit", at, joints), at == 1)


class States(unittest.TestCase):
    """The states of one motion of a group."""

    def wrong(self, joint, state, duration=1.0, held=None):
        class Move(Glide):
            def sample(self, t):
                return super().sample(t) if t < duration else motion.State(*(held or joint.target))
        return checker.motion_problems(joint, Move(state, duration), duration)

    def test_right_and_wrong_motions(self):
        joint = Joint((0, 0.5, 1), (1, 1.5, 1), 2, 2, 5)
        self.assertEqual(self.wrong(joint, joint.current), [])
        self.assertTrue(self.wrong(joint, (0, 0.5, 0)))  # starts with another acceleration, and does not arrive
        self.assertTrue(self.wrong(joint, joint.current, held=(1, 1.5, 0)))
        self.assertTrue(self.wrong(joint._replace(v_max=1.4), joint.current))
        self.assertTrue(self.wrong(joint._replace(a_max=0.9), joint.current))
        self.assertTrue(self.wrong(joint._replace(target=(1.001, 1.5, 1)), joint.current))

    def test_a_motion_that_waits_and_jumps(self):
        joint = Joint((0, 0, 0), (1, 0, 0), 2, 9, 99)
        class Still(Glide):
            def sample(self, t):
                return motion.State(0.0 if t < 1 else 1.0, 0.0, 0.0)
        self.assertTrue(checker.motion_problems(joint, Still(duration=1.0), 1.0))

    def test_the_time_that_a_group_may_lose(self):
        joints = [Joint((0, 1, 0), (0, 1, 0), 1, 1, 1)] * 2
        self.assertTrue(4*(1 - 2**-38) - 2**-39 < checker.sure(joints, {}, 4.0) < 4*(1 - 2**-38))
        self.assertEqual(checker.sure(joints, {}, 0.0), 0.0)
        # The exact solvers answer the others: a wished duration, cycles, more than 16 joints, both kinds, limits per direction, by velocity.
        for others, pace in ((joints, {"min_duration": 1.0}), (joints, {"cycle": 0.5}), (joints * 9, {}), ([joints[0], joints[0]._replace(j_max=math.inf)], {}),
                             ([joints[0], joints[0]._replace(v_min=-2.0)], {}), ([joints[0], joints[0]._replace(control="velocity")], {})):
            self.assertEqual(checker.sure(others, pace, 4.0), 4.0)
        for others in (dict(v_max=0), dict(a_max=0), dict(j_max=0), dict(a_max=math.inf, j_max=math.inf)):
            self.assertEqual(checker.sure([joints[0]._replace(**others)] * 2, {}, 4.0), 4.0)
        # Lower limits that say the same as the upper ones change nothing.
        self.assertLess(checker.sure([joints[0]._replace(v_min=-1, a_min=-1)] * 2, {}, 4.0), 4.0)

    @needs_library
    def test_a_shorter_duration(self):
        blocked = [Joint((0, 1, 0), (0, 1, 0), 1, 1), Joint((0, 0, 0), (1, 0, 0), 1, 1)]
        self.assertFalse(checker.shorter(blocked, {}, 4.0))
        self.assertTrue(checker.shorter(blocked, {}, 4.1))
        self.assertFalse(checker.shorter(blocked, {"cycle": 0.5}, 4.0, 8))
        self.assertTrue(checker.shorter(blocked, {"cycle": 0.5}, 4.5, 9))
        self.assertFalse(checker.shorter(blocked, {"min_duration": 5.0}, 5.0))
        self.assertTrue(checker.shorter(blocked, {}))
        # To the last binary64 number: the exact least time is 3.84952017214216913... s.
        slow = [Joint((0, -0.096821697521854655, 0), (-2.899565233917615, 0, 0), 0.86992656317316053, 2.1305282683054245),
                Joint((0, 0.45718002202117658, 0), (4.1730776842211199, 0, 0), 1.117757832963042, 6.495947242980959)]
        self.assertFalse(checker.shorter(slow, {}, 3.8495201721421695))
        self.assertTrue(checker.shorter(slow, {}, 3.8495201721421699))
        self.assertEqual(checker.group_problems(slow, {}), [])
        late = motion.plan_joints(slow, min_duration=3.8495201721421699)
        with mock.patch.object(motion, "plan_joints", lambda joints, **pace: late):
            self.assertEqual(checker.group_problems(slow, {"min_duration": 1.0}), ["lasts 3.84952017214217, and less is possible"])
            self.assertEqual(checker.group_problems(slow, {}), [])
        # A joint that has nothing to do still sends its group to the exact solvers if one of its limits is zero.
        pair = [Joint((0, 0, 0), (0, 0, 0), 0, 1), Joint((0, 1, 0), (1, 1, 0), 1, 1)]
        late = motion.plan_joints([pair[1]] * 2, min_duration=1 + 2**-39)
        with mock.patch.object(motion, "plan_joints", lambda joints: late):
            self.assertIn(f"lasts {1 + 2**-39}, and less is possible", checker.group_problems(pair, {}))
        # As soon as possible, the tolerance of the planner in floating point and no more: 1.5e-11 s here.
        late = motion.plan_joints(slow, min_duration=3.849520172158)
        with mock.patch.object(motion, "plan_joints", lambda joints: late):
            self.assertEqual(checker.group_problems(slow, {}), ["lasts 3.849520172158, and less is possible"])


class Groups(unittest.TestCase):
    def test_who_is_in_the_group(self):
        moving = REST._replace(target=(1, 0.5, 0))
        there = REST._replace(target=(0, 0, 0))
        for joint, inside in ((REST, True), (there, False), (there._replace(mode="line"), False),
                              (REST._replace(mode="time_if_necessary"), False),
                              (moving._replace(mode="time_if_necessary"), True),
                              (moving._replace(mode="independent"), False), (moving._replace(mode="off"), False),
                              (REST._replace(control="velocity"), False),
                              (there._replace(current=(0, 0, 0.5)), True),
                              (there._replace(current=(0, 0, 0.5), j_max=math.inf), False),
                              (there._replace(current=(0, 0, math.nan), j_max=math.inf), False)):
            with self.subTest(joint=joint):
                self.assertEqual(checker.grouped(joint), inside)

    def test_what_plan_axes_takes(self):
        self.assertTrue(checker.rest_to_rest(REST))
        for wrong in (dict(j_max=math.inf), dict(control="velocity"), dict(current=(0, 0.1, 0)), dict(target=(1, 0, 0.1))):
            self.assertFalse(checker.rest_to_rest(REST._replace(**wrong)))

    def test_ruckig_off_the_line(self):
        joints = [REST._replace(mode="line"), REST._replace(target=(2, 0, 0), mode="line")]
        self.assertFalse(checker.off_the_line(joints, lambda k, i: (i + 1) * k / 5))
        self.assertTrue(checker.off_the_line(joints, lambda k, i: (i + 1) * (k / 5) ** (1 + 0.01 * i)))


if __name__ == "__main__":
    unittest.main()
