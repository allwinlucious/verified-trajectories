"""tests/check_joint_modes.py accepts the right answers for joints with modes and refuses wrong ones."""
import math
import unittest
from fractions import Fraction
from unittest import mock

import check_joint_modes as checker
import motion
from motion import Joint


class Glide:
    """A joint with a constant acceleration from the state (p, v, a); `name` tells one motion from another."""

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
        self.refused(joints, "CommonDuration", want)
        self.refused(joints, "SpeedLimit", want)
        self.assertEqual(checker.problems(joints, "CommonDuration", {"CommonDuration"}), [])
        self.refused(joints, want, {"CommonDuration"})
        self.refused(joints, "InvalidInput", {"CommonDuration"})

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
    """The joint that an error names. `alone` is replaced, so that no library is needed."""

    def right(self, name, at, joints, own=None):
        answers = iter(own or [object()] * len(joints))
        with mock.patch.object(checker, "alone", lambda joint: next(answers)):
            return checker.named_problems(joints, checker.Refusal(name, at)) == []

    def test_an_error_of_one_joint(self):
        joints, own = [REST] * 3, [object(), checker.Refusal("InvalidInput"), checker.Refusal("TrajectoryDuration")]
        for at in (0, 1, 2, None):
            self.assertEqual(self.right("InvalidInput", at, joints, own), at == 1)
        self.assertFalse(self.right("TrajectoryDuration", 2, joints, own))
        self.assertTrue(self.right("InvalidInput", 1, [REST, OFF._replace(current=(0, math.nan, 0))], [object()]))

    def test_a_group_as_a_whole(self):
        self.assertTrue(self.right("TrajectoryDuration", None, [REST, REST]))
        self.assertFalse(self.right("TrajectoryDuration", 0, [REST, REST]))
        self.assertFalse(self.right("TrajectoryDuration", None, [REST]))

    def test_a_common_duration(self):
        moving, line = REST._replace(current=(0, 0.1, 0)), REST._replace(mode="line")
        there = REST._replace(target=(0, 0, 0), mode="line")
        for joints, named in (([REST, moving, REST], {1}), ([REST, line], {0, 1}), ([line, moving, REST], {0, 1, 2}), ([REST, moving, there, REST], {1}),
                              ([REST, moving._replace(mode="independent"), line], {0, 2})):
            for at in (None, 0, 1, 2, 3):
                with self.subTest(joints=joints, at=at):
                    self.assertEqual(self.right("CommonDuration", at, joints), at in named)

    def test_a_speed_limit_names_the_first_joint_that_passes_it(self):
        ends = REST._replace(target=(0.5, 0.0, 0.5), mode="independent")
        joints = [REST, ends, ends, REST._replace(mode="independent")]
        planned = [Glide(duration=1.0), Glide(duration=1.0), Glide(duration=1.0), Glide(duration=9.0)]
        with mock.patch.object(checker, "expected", lambda joints: planned):
            for at in (None, 0, 1, 2, 3):
                with self.subTest(at=at):
                    self.assertEqual(self.right("SpeedLimit", at, joints), at == 1)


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
