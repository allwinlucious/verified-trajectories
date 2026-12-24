"""python/motion refuses arguments of the wrong shape or type itself, before it needs the shared library."""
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


if __name__ == "__main__":
    unittest.main()
