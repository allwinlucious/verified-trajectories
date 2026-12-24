"""python/motion refuses arguments of the wrong shape or type itself, before it needs the shared library."""
import itertools
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

OK = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=1, j_max=1)


class Wrapper(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(motion, "_call")
        self.call = patch.start()
        self.addCleanup(patch.stop)

    def test_wrong_shapes_and_types(self):
        for name in ("current", "target"):
            for state in ((), (1.0, 2.0), (1, 2, 3, 4), None, 5, "abc", (0, None, 0), (0, 0, 10**400)):
                with self.subTest(name=name, state=state), self.assertRaises(motion.InvalidInput):
                    motion.plan(**{**OK, name: state})
        for name in ("v_max", "a_max", "j_max"):
            for value in (None, "1", (1,)):
                with self.subTest(name=name, value=value), self.assertRaises(motion.InvalidInput):
                    motion.plan(**{**OK, name: value})
        for control in (["position"], None, 0, "speed"):
            with self.subTest(control=control), self.assertRaises(motion.InvalidInput):
                motion.plan(**OK, control=control)
        with self.assertRaises(motion.InvalidInput):
            motion.Trajectory(motion._Trajectory()).sample(None)
        self.call.assert_not_called()

    def test_good_arguments_reach_the_library(self):
        motion.plan(current=iter((1, 2.5, 3)), target=motion.State(4, 5, 6), v_max=7, a_max=8, control="velocity")
        name, request, _ = self.call.call_args.args
        self.assertEqual((name, request.control), ("motion_plan", 1))
        self.assertEqual([getattr(s, f) for s in (request.current, request.target) for f in "pva"], [1, 2.5, 3, 4, 5, 6])
        self.assertEqual((request.limits.v_max, request.limits.a_max, request.limits.j_max), (7, 8, math.inf))

    def test_joints_of_wrong_shapes_and_types(self):
        good = dict(start=[0, 1], target=[1, 2], v_max=[1, 1], a_max=[1, 1], j_max=[1, 1])
        for name in good:
            for values in ([], [1], [1, 2, 3], None, 5, [None, 1], ["1", 1], [1] * 33):
                with self.subTest(name=name, values=values), self.assertRaises(motion.InvalidInput):
                    motion.plan_axes(**{**good, name: values})
        for count in (0, 33):
            with self.subTest(count=count), self.assertRaises(motion.InvalidInput):
                motion.plan_axes(**{name: [1] * count for name in good})
        for line in (0, 1, 2, None, "False", [], math.nan):
            with self.subTest(line=line), self.assertRaises(motion.InvalidInput):
                motion.plan_axes(**good, line=line)
        with self.assertRaises(motion.InvalidInput):
            motion.plan_axes(**{**good, "start": itertools.count()})  # never ends
        self.call.assert_not_called()

    def test_good_joints_reach_the_library(self):
        planned = motion.plan_axes(start=iter((1, 2)), target=(3, 4), v_max=[5, 6], a_max=[7, 8], j_max=[9, 10], line=True)
        name, request, _ = self.call.call_args.args
        self.assertEqual((name, request.count, request.line, len(planned)), ("motion_plan_axes", 2, 1, 2))
        self.assertEqual([(a.start, a.target, a.limits.v_max, a.limits.a_max, a.limits.j_max) for a in request.axes[:2]],
                         [(1, 3, 5, 7, 9), (2, 4, 6, 8, 10)])


if __name__ == "__main__":
    unittest.main()
