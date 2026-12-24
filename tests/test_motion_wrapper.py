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
        with self.assertRaises(motion.InvalidInput):
            motion.check(**{**OK, "current": None})
        self.call.assert_not_called()

    def test_good_arguments_reach_the_library(self):
        motion.plan(current=iter((1, 2.5, 3)), target=motion.State(4, 5, 6), v_max=7, a_max=8, control="velocity")
        name, request, _ = self.call.call_args.args
        self.assertEqual((name, request.control), ("motion_plan", 1))
        self.assertEqual([getattr(s, f) for s in (request.current, request.target) for f in "pva"], [1, 2.5, 3, 4, 5, 6])
        self.assertEqual((request.limits.v_max, request.limits.a_max, request.limits.j_max), (7, 8, math.inf))

    def test_a_refusal_says_the_reason(self):
        def library(name, *arguments):
            if name not in ("motion_check", "motion_check_axes"):
                raise motion.InvalidInput(name)
            arguments[1].rule, arguments[1].joint, arguments[1].value, arguments[1].text = 4, 1, -2.5, b"too slow"

        self.call.side_effect = library
        good = dict(start=[0, 1], target=[1, 2], v_max=[1, 1], a_max=[1, 1], j_max=[1, 1])
        for call, said in ((lambda: motion.plan(**OK), "too slow: -2.5"),
                           (lambda: motion.plan_axes(**good), "joint 1: too slow: -2.5"),
                           (lambda: motion.shortest_times(**good), "joint 1: too slow: -2.5")):
            with self.subTest(said=said), self.assertRaises(motion.InvalidInput) as raised:
                call()
            self.assertEqual((str(raised.exception), raised.exception.reason), (said, motion.Reason(4, 1, -2.5, "too slow")))
        self.assertEqual(motion.check(**OK), motion.Reason(4, 1, -2.5, "too slow"))
        self.assertEqual(motion.check_axes(**good), motion.Reason(4, 1, -2.5, "too slow"))

    def test_without_a_reason_the_error_stays(self):
        def library(name, *_):
            if name != "motion_check":
                raise motion.InvalidInput(name)

        self.call.side_effect = library
        self.assertIsNone(motion.check(**OK))
        with self.assertRaisesRegex(motion.InvalidInput, "^motion_plan$") as raised:
            motion.plan(**OK)
        self.assertIsNone(raised.exception.reason)
        for t in (-1, math.nan, math.inf):
            with self.subTest(t=t), self.assertRaisesRegex(motion.InvalidInput, "t is a finite time"):
                motion.Trajectory(motion._Trajectory()).jerk(t)

    def test_a_refused_stop_or_cycle_says_the_reason_by_its_own_state(self):
        def library(name, request, *arguments):
            if name != "motion_check":
                raise motion.InvalidInput(name)
            # As the library: the acceleration to brake from is past the limit.
            if request.current.a > request.limits.a_max:
                arguments[0].rule, arguments[0].value, arguments[0].text = 18, request.current.a, b"past"

        with mock.patch.object(motion.controller, "_call") as call:
            controller = motion.Controller(0.001)
            call.side_effect = self.call.side_effect = library
            controller._raw.current = motion._State(1, 2, 3)
            for refused in (lambda: controller.stop(9, 2, 9), lambda: motion.stop((1, 2, 3), 9, 2, 9),
                            lambda: controller.update((1, 2, 3), (4, 0, 0), 9, 2, 9)):
                with self.assertRaisesRegex(motion.InvalidInput, "^past: 3.0$") as raised:
                    refused()
                self.assertEqual(raised.exception.reason, motion.Reason(18, 0, 3.0, "past"))
            # Without a reason the error stays as it is.
            with self.assertRaisesRegex(motion.InvalidInput, "^motion_controller_stop$") as raised:
                controller.stop(9, 4, 9)
            self.assertIsNone(raised.exception.reason)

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

    def test_a_controller_leaves_its_arguments_alone_during_a_stop(self):
        class Broken:
            touched = 0

            def __iter__(self):
                self.touched += 1
                raise RuntimeError("a sensor went away")

        with mock.patch.object(motion.controller, "_call") as call:
            controller = motion.Controller(0.001)
            call.reset_mock()
            # Without a stop the first broken argument is the error, and nothing is called.
            for wrong, error in ((dict(control="bad"), motion.InvalidInput), (dict(current=None), motion.InvalidInput),
                                 (dict(target=Broken()), RuntimeError), (dict(v_max="1"), motion.InvalidInput)):
                with self.subTest(wrong=wrong), self.assertRaises(error):
                    controller.update(**{**OK, **wrong})
            call.assert_not_called()
            controller.update(**OK)
            self.assertIsNotNone(call.call_args.args[2])
            # During one no argument is touched, and an error is the library's own.
            controller._raw.mode = 2
            broken, endless = Broken(), iter(int, 1)
            for given in (dict(current=broken), dict(target=broken),
                          dict(current=broken, target=broken, v_max=broken, a_max=broken, control=broken),
                          dict(current=endless, target=endless), dict(current=None, target=None), {}):
                controller.update(**{**OK, **given})
                self.assertIsNone(call.call_args.args[2])
            self.assertEqual(broken.touched, 0)
            call.side_effect = motion.InvalidInput("motion_controller_update")
            with self.assertRaisesRegex(motion.InvalidInput, "motion_controller_update"):
                controller.update(**{**OK, "current": None})

    def test_a_stop_that_begins_while_the_arguments_are_read_brakes_in_that_cycle(self):
        class Sensor:
            def __init__(self, controller, stops):
                self.controller, self.stops = controller, stops

            def __iter__(self):
                if self.stops:
                    self.controller.stop(1, 1, 1)
                raise RuntimeError("a sensor went away")

        def library(name, controller, *_):
            if name == "motion_controller_stop":
                controller._obj.mode = 2

        with mock.patch.object(motion.controller, "_call", side_effect=library) as call:
            for name in ("current", "target"):
                with self.subTest(name=name):
                    controller = motion.Controller(0.001)
                    with self.assertRaises(RuntimeError):
                        controller.update(**{**OK, name: Sensor(controller, False)})
                    call.reset_mock()
                    controller.update(**{**OK, name: Sensor(controller, True)})
                    self.assertEqual([c.args[0] for c in call.call_args_list],
                                     ["motion_controller_stop", "motion_controller_update"])
                    self.assertIsNone(call.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
