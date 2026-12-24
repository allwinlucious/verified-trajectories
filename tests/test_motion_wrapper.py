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


    def test_broken_arguments_reach_a_controller_as_no_request(self):
        """A stop goes on without a request; else the library refuses, and the error says what was wrong."""
        with mock.patch.object(motion.controller, "_call") as call:
            controller = motion.Controller(0.001)
            class Broken:
                def __iter__(self):
                    raise RuntimeError("a sensor went away")
            for wrong, error in ((dict(control="bad"), motion.InvalidInput), (dict(current=None), motion.InvalidInput),
                                 (dict(target=Broken()), RuntimeError), (dict(v_max="1"), motion.InvalidInput)):
                call.side_effect = None
                controller.update(**{**OK, **wrong})
                self.assertIsNone(call.call_args.args[2])
                call.side_effect = motion.InvalidInput("motion_controller_update")
                with self.subTest(wrong=wrong), self.assertRaises(error) as caught:
                    controller.update(**{**OK, **wrong})
                self.assertNotEqual(str(caught.exception), "motion_controller_update")
            call.side_effect = None
            controller.update(**OK)
            self.assertIsNotNone(call.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
