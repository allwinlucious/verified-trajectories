"""python/motion refuses arguments of the wrong shape or type itself, before it needs the shared library."""
import itertools
import math
import copy
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402

OK = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=1, j_max=1)


def head_of(raw):
    """The head of a controller for one joint or for several."""
    return getattr(raw, "head", raw)


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.library = mock.Mock()
        self.library.motion_plan_joints.return_value = 0
        loaded = mock.patch.object(motion, "_library", self.library)
        loaded.start()
        self.addCleanup(loaded.stop)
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
            arguments[-1].rule, arguments[-1].joint, arguments[-1].value, arguments[-1].text = 4, 1, -2.5, b"too slow"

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

    def test_a_refused_stop_or_cycle_says_the_reason_and_not_only_that_it_starts_outside(self):
        def library(name, request, *arguments):
            if name != "motion_check":
                raise motion.InvalidInput(name)
            # As the library: a limit out of range comes first, then the acceleration to brake from, which is past the limit.
            if not request.limits.v_max > 0:
                arguments[0].rule, arguments[0].value, arguments[0].text = 4, request.limits.v_max, b"limit"
            elif request.current.a > request.limits.a_max:
                arguments[0].rule, arguments[0].value, arguments[0].text = 18, request.current.a, b"past"

        with mock.patch.object(motion.controller, "_call") as call:
            controller = motion.Controller(0.001)
            call.side_effect = self.call.side_effect = library
            controller._raw.place[0].now.joint.current = motion._State(1, 2, 3)
            controller._raw.head.mode = 1  # it follows a motion
            for name, call_it in (("motion_controller_stop", lambda v_max: controller.stop(v_max, 2, 9)),
                                  ("motion_controller_update", lambda v_max: controller.update((1, 2, 3), (4, 0, 0), v_max, 2, 9)),
                                  ("motion_stop", lambda v_max: motion.stop((1, 2, 3), v_max, 2, 9))):
                with self.subTest(name=name):
                    with self.assertRaisesRegex(motion.InvalidInput, "^limit: -1.0$") as raised:
                        call_it(-1)
                    self.assertEqual(raised.exception.reason, motion.Reason(4, 0, -1.0, "limit"))
                    # Each recovers from that acceleration, so that it is past the limit is not why it refuses: it is too far past, or the
                    # rest of the way is. The error says so, and has no reason of `check`.
                    with self.assertRaisesRegex(motion.InvalidInput, "^the current state is outside the limits, and too far for a way back") as raised:
                        call_it(9)
                    self.assertIsNone(raised.exception.reason)
            # Without a reason the error stays as it is.
            with self.assertRaisesRegex(motion.InvalidInput, "^motion_controller_stop$") as raised:
                controller.stop(9, 4, 9)
            self.assertIsNone(raised.exception.reason)

    def test_joints_of_wrong_shapes_and_types(self):
        good = dict(start=[0, 1], target=[1, 2], v_max=[1, 1], a_max=[1, 1], j_max=[1, 1])
        for name in good:
            for values in ([], [1], [1, 2, 3], None, 5, [None, 1], ["1", 1]):
                with self.subTest(name=name, values=values), self.assertRaises(motion.InvalidInput):
                    motion.plan_axes(**{**good, name: values})
        with self.assertRaises(motion.InvalidInput):
            motion.plan_axes(**{name: [] for name in good})
        for endless in (["start"], ["j_max"], ["target", "v_max", "a_max", "j_max"]):
            for start in ([0, 1], iter([0, 1])):
                with self.subTest(endless=endless), self.assertRaises(motion.InvalidInput):
                    motion.plan_axes(**{**good, "start": start, "target": iter([1, 2]), **{name: itertools.count() for name in endless}})
        self.call.assert_not_called()
        motion.plan_axes(**{name: iter(values) for name, values in good.items()})
        self.assertEqual(self.call.call_args.args[2], 2)
        self.call.reset_mock()
        for call, more in ((motion.plan_axes, {}), (motion.plan_axes, dict(line=True)), (motion.check_axes, {}), (motion.shortest_times, {})):
            for twice in (("start", "target"), ("v_max", "j_max")):
                shared = iter([1, 2, 3, 4])
                with self.subTest(call=call, twice=twice), self.assertRaisesRegex(motion.InvalidInput, f"^{twice[1]} is the same iterator"):
                    call(**{**good, **dict.fromkeys(twice, shared)}, **more)

            class Counted:  # an iterator with a length
                def __init__(self):
                    self.left = [1, 2]

                def __len__(self):
                    return len(self.left)

                def __iter__(self):
                    return self

                def __next__(self):
                    if not self.left:
                        raise StopIteration
                    return self.left.pop(0)

            for shared in (Counted(), iter([1, 2])):
                with self.subTest(call=call, shared=shared), self.assertRaisesRegex(motion.InvalidInput, "^target is the same iterator"):
                    call(**{**good, "start": shared, "target": shared}, **more)

            def broken():
                yield 0
                raise TypeError("no number here")

            class Sized:
                def __len__(self):
                    return 2

                def __iter__(self):
                    return broken()

            for values in (broken(), Sized()):
                with self.subTest(call=call, values=values), self.assertRaisesRegex(motion.InvalidInput, "^target .*no number here"):
                    call(**{**good, "target": values}, **more)
        self.call.assert_not_called()
        again = range(1, 3)  # not an iterator: it can be read twice
        motion.plan_axes(**dict.fromkeys(good, again))
        self.call.assert_called_once()
        self.call.reset_mock()
        for line in (0, 1, 2, None, "False", [], math.nan):
            with self.subTest(line=line), self.assertRaises(motion.InvalidInput):
                motion.plan_axes(**good, line=line)
        self.call.assert_not_called()

    def test_good_joints_reach_the_library(self):
        planned = motion.plan_axes(start=iter((1, 2)), target=(3, 4), v_max=[5, 6], a_max=[7, 8], j_max=[9, 10], line=True)
        name, axes, count, line, _, places = self.call.call_args.args
        self.assertEqual((name, count, line, places, len(planned)), ("motion_plan_axes", 2, 1, 2, 2))
        self.assertEqual([(a.start, a.target, a.limits.v_max, a.limits.a_max, a.limits.j_max) for a in axes],
                         [(1, 3, 5, 7, 9), (2, 4, 6, 8, 10)])

    def test_joints_that_move_reach_plan_joints(self):
        good = dict(start=[(1, 2, 3), 4], target=[5, (6, 7, 8)], v_max=[1, 2], a_max=[3, 4], j_max=[5, math.inf])
        for line, mode in ((False, 0), (True, 2)):
            self.assertEqual(len(motion.plan_axes(**good, line=line)), 2)
            request = self.library.motion_plan_joints.call_args.args[0]
            self.assertEqual([(j.mode, j.control, j.current.p, j.current.v, j.current.a, j.target.p, j.target.v, j.target.a,
                               j.limits.v_max, j.limits.a_max, j.limits.j_max) for j in request],
                             [(mode, 0, 1, 2, 3, 5, 0, 0, 1, 3, 5), (mode, 0, 4, 0, 0, 6, 7, 8, 2, 4, math.inf)])
        self.library.motion_plan_joints.reset_mock()
        for wrong in (dict(start=[(1, 2, 3)]), dict(start=[(1, 2), 4]), dict(target=[None, (6, 7, 8)]), dict(v_max=[1]),
                      dict(v_max=[1, (1, 2, 3)]), dict(line=1), dict(start=[(1, 2, 3)] * 3), dict(j_max=5)):
            with self.subTest(wrong=wrong), self.assertRaises(motion.InvalidInput):
                motion.plan_axes(**{**good, **wrong})
        self.library.motion_plan_joints.assert_not_called()

    def test_joints_with_modes_of_wrong_shapes_and_types(self):
        good = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        for joints in ([], None, 5, [None], [good, ((0, 0, 0), (1, 0, 0), 1, 1)]):
            with self.subTest(joints=joints), self.assertRaises(motion.InvalidInput):
                motion.plan_joints(joints)
        for wrong in (dict(mode="phase"), dict(mode=0), dict(mode=None), dict(mode=[]), dict(control="speed"),
                      dict(control=1), dict(current=(0, 0)), dict(target=None), dict(v_max="1")):
            with self.subTest(wrong=wrong), self.assertRaises(motion.InvalidInput) as caught:
                motion.plan_joints([good, good._replace(**wrong)])
            self.assertEqual(caught.exception.joint, 1)
            self.assertIn("joint 1", str(caught.exception))
        self.library.motion_plan_joints.assert_not_called()

    def test_good_joints_with_modes_reach_the_library(self):
        modes = ("time", "time_if_necessary", "line", "independent", "off")
        joints = [motion.Joint((i, 1, 2), (3, 4, 5), 6, 7, 8, ("position", "velocity")[i % 2], mode)
                  for i, mode in enumerate(modes)]
        self.assertEqual(len(motion.plan_joints(iter(joints))), 5)
        request, count, settings, _, places, _, _ = self.library.motion_plan_joints.call_args.args
        self.assertEqual((count, places, settings.min_duration, settings.cycle), (5, 5, 0, 0))
        self.assertEqual([(j.mode, j.control, j.current.p, j.target.a, j.limits.j_max) for j in request],
                         [(i, i % 2, i, 5, 8) for i in range(4)] + [(4, 0, 4, 0, 0)])  # the last is off

    def test_an_error_of_joints_names_the_joint(self):
        def library(code, joint):
            def plan(request, count, settings, out, places, cycles, place):
                place.value = joint
                return code
            return plan

        for code, error in ((1, motion.InvalidInput), (2, motion.TrajectoryDuration), (3, motion.NoLine),
                            (4, motion.SpeedLimit)):
            for place, joint in ((0, 0), (31, 31), (2**32 - 1, None)):
                self.library.motion_plan_joints.side_effect = library(code, place)
                with self.subTest(code=code, place=place), self.assertRaises(error) as caught:
                    motion.plan_joints([motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)] * 32)
                self.assertEqual(caught.exception.joint, joint)
                self.assertEqual(f"joint {joint}: " in str(caught.exception), joint is not None)

    def test_a_refused_joint_says_the_reason(self):
        def plan(request, count, settings, out, places, cycles, place):
            place.value = 1
            return 1

        def check(name, request, raw):
            self.assertEqual((name, request.control, request.current.p, request.target.v, request.limits.a_max),
                             ("motion_check", 1, 4, 5, -2.5))
            raw.rule, raw.value, raw.text = 5, -2.5, b"too hard"

        self.library.motion_plan_joints.side_effect = plan
        self.call.side_effect = check
        good, bad = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1), motion.Joint((4, 0, 0), (0, 5, 0), 1, -2.5, 1, "velocity")
        with self.assertRaises(motion.InvalidInput) as raised:
            motion.plan_joints([good, bad])
        error = raised.exception
        self.assertEqual((str(error), error.joint, error.reason),
                         ("joint 1: too hard: -2.5", 1, motion.Reason(5, 1, -2.5, "too hard")))
        # A joint that is off is not planned: `check` would complain about limits that nobody reads.
        self.call.reset_mock()
        with self.assertRaisesRegex(motion.InvalidInput, "^motion_plan_joints: joint 1: ") as raised:
            motion.plan_joints([good, bad._replace(mode="off")])
        self.assertIsNone(raised.exception.reason)
        self.call.assert_not_called()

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
            controller._raw.head.mode = 2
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

    def test_a_timing_reaches_the_library(self):
        with mock.patch.object(motion.controller, "_call") as call:
            controller = motion.Controller(0.001)
            for pace, name in (({}, "motion_controller_update"), (dict(min_duration=0), "motion_controller_update"),
                               (dict(min_duration=2), "motion_controller_update_timed"), (dict(whole_cycles=True), "motion_controller_update_timed")):
                controller.update(**OK, **pace)
                self.assertEqual(call.call_args.args[0], name)
            timing = call.call_args.args[3]._obj
            self.assertEqual((timing.min_duration, timing.whole_cycles), (0, 1))
            controller.set_cycle(0.002)
            self.assertEqual((call.call_args.args[0], call.call_args.args[2]), ("motion_controller_set_cycle", 0.002))
            call.reset_mock()
            for wrong in (dict(min_duration="1"), dict(min_duration=-1), dict(min_duration=math.nan), dict(min_duration=math.inf),
                          dict(whole_cycles=1), dict(whole_cycles=None)):
                with self.subTest(wrong=wrong), self.assertRaises(motion.InvalidInput):
                    controller.update(**OK, **wrong)
            with self.assertRaises(motion.InvalidInput):
                controller.set_cycle("fast")
            call.assert_not_called()
            controller._raw.head.mode = 2  # a stop reads no timing
            controller.update(**OK, min_duration="1", whole_cycles=None)
            self.assertEqual(call.call_args.args[0], "motion_controller_update")

    def test_a_timing_of_several_joints_reaches_the_library(self):
        update, change = self.library.motion_joints_controller_update, self.library.motion_joints_controller_set_cycle
        for function in (self.library.motion_joints_controller_init, update, change):
            function.return_value = 0
        controller, joint = motion.JointController(0.001), motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        controller._raw.cycle = 0.004
        for pace, words in (({}, (0, 0)), (dict(min_duration=2), (2, 0)), (dict(min_duration=2, whole_cycles=True), (2, 0.004))):
            controller.update([joint._replace(mode="all_if_moving")], **pace)
            request, settings = update.call_args.args[3], update.call_args.args[5]._obj
            self.assertEqual((settings.min_duration, settings.cycle, request[0].mode), (*words, 5))
        controller.set_cycle(0.002)
        change.assert_called_once()
        update.reset_mock()
        for wrong in (dict(min_duration=-1), dict(min_duration="1"), dict(whole_cycles=1)):
            with self.subTest(wrong=wrong), self.assertRaises(motion.InvalidInput) as caught:
                controller.update([joint], **wrong)
            self.assertIsNone(caught.exception.joint)
        update.assert_not_called()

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
                controller._obj.head.mode = 2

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

    def one_and_several(self):
        """(a controller that follows, its update, its stop, the names of the C functions) for one joint and for several."""
        for name in ("motion_controller_init_0_2", "motion_joints_controller_init"):
            getattr(self.library, name).return_value = 0
        one, several = motion.Controller(0.001), motion.JointController(0.001)
        head_of(one._raw).mode = head_of(several._raw).mode = 1
        joint = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        yield one, lambda: one.update(**OK), lambda: one.stop(1, 1, 1), "motion_controller_"
        yield several, lambda: several.update([joint]), lambda: several.stop([(1, 1, 1)]), "motion_joints_controller_"

    def test_a_stop_from_another_thread_during_an_update_is_not_lost(self):
        for controller, update, stop, name in self.one_and_several():
            with self.subTest(name=name):
                inside, asked = threading.Event(), threading.Event()

                def slow(raw, *_):  # as the C function does: it reads the whole controller, and writes it back at the end
                    old = type(raw._obj).from_buffer_copy(raw._obj)
                    inside.set()
                    asked.wait(5)
                    stopping.join(0.2)  # time enough for a stop that does not wait
                    head_of(raw._obj).mode = head_of(old).mode
                    return 0

                def brake(raw, *_):
                    head_of(raw._obj).mode = 2
                    return 0

                def request():
                    inside.wait(5)
                    asked.set()
                    stop()
                getattr(self.library, name + "update").side_effect = slow
                getattr(self.library, name + "stop").side_effect = brake
                stopping = threading.Thread(target=request)
                stopping.start()
                update()
                stopping.join(5)
                self.assertFalse(stopping.is_alive())
                self.assertEqual(head_of(controller._raw).mode, 2)

    def test_a_release_from_another_thread_before_the_call_makes_the_input_count(self):
        for controller, update, stop, name in self.one_and_several():
            with self.subTest(name=name):
                head_of(controller._raw).mode = 2

                class Lock:
                    def __enter__(self):  # the other thread was faster
                        head_of(controller._raw).mode = 3

                    def __exit__(self, *_):
                        pass
                controller._lock = Lock()
                function = getattr(self.library, name + "update")
                function.return_value = 0
                update()
                function.assert_called_once()
                self.assertIsNotNone(function.call_args.args[1])

    def test_a_controller_can_be_copied(self):
        for controller, update, stop, name in self.one_and_several():
            for other in (copy.copy(controller), copy.deepcopy(controller)):
                with self.subTest(name=name):
                    self.assertEqual(bytes(other._raw), bytes(controller._raw))
                    head_of(other._raw).mode = 2
                    self.assertEqual(head_of(controller._raw).mode, 1)
                    self.assertIsNot(other._lock, controller._lock)

    def test_a_loop_for_several_joints(self):
        update = self.library.motion_joints_controller_update
        for name in ("init", "update", "stop", "release"):
            getattr(self.library, f"motion_joints_controller_{name}").return_value = 0
        controller = motion.JointController(0.001)
        good = motion.Joint((1, 2, 3), (4, 5, 6), 7, 8, 9, "velocity", "independent")
        for joints in ([], None, 5, [None]):
            with self.subTest(joints=joints), self.assertRaises(motion.InvalidInput):
                controller.update(joints)
        with self.assertRaises(motion.InvalidInput) as caught:
            controller.update([good, good._replace(v_max="1")])
        self.assertEqual(caught.exception.joint, 1)
        update.assert_not_called()

        def answer(raw, places, place_count, request, count, settings, out, out_count, flags, place):
            self.assertEqual((place_count, count, out_count), (2, 2, 2))
            raw._obj.size = count
            out[1].state.p, out[1].finished = 2.5, 1
            place._obj.value = 2**32 - 1
            return 0
        update.side_effect = answer
        output = controller.update(iter([good, good._replace(mode="off")]))
        self.assertEqual((len(output.joints), output.joints[1].state.p, output.joints[1].finished, output.finished), (2, 2.5, True, False))
        request = update.call_args.args[3]
        self.assertEqual([(j.mode, j.control, j.current.v, j.target.p, j.limits.j_max) for j in request],
                         [(3, 1, 2, 4, 9), (4, 1, 2, 0, 0)])  # the second is off

        def error(*arguments):
            arguments[-1]._obj.value = 1
            return 4
        update.side_effect = error
        with self.assertRaises(motion.SpeedLimit) as caught:
            controller.update([good, good])
        self.assertEqual(caught.exception.joint, 1)

    def test_the_stop_of_several_joints(self):
        for name in ("init", "update", "stop"):
            getattr(self.library, f"motion_joints_controller_{name}").return_value = 0
        stop, update = self.library.motion_joints_controller_stop, self.library.motion_joints_controller_update
        controller = motion.JointController(0.001)
        for limits, joint in (([], None), (None, None), ([(1, 1, 1), (1, 1)], 1), ([(1, 1, 1), 5], 1),
                              ([("1", 1, 1)], 0)):
            with self.subTest(limits=limits), self.assertRaises(motion.InvalidInput) as caught:
                controller.stop(limits)
            self.assertEqual(caught.exception.joint, joint)
        stop.assert_not_called()

        def refuse(*arguments):
            arguments[-1]._obj.value = 2**32 - 1
            return 1
        stop.side_effect = refuse
        for mode, reason in ((0, "no state was commanded yet"), (1, "outside the accepted range")):
            controller._raw.mode = mode
            with self.subTest(mode=mode), self.assertRaisesRegex(motion.InvalidInput, reason):
                controller.stop([(1, 1, 1)])
        controller._raw.mode = 0

        def brake(raw, places, place_count, limits, count, place):
            raw._obj.mode, place._obj.value = 2, 2**32 - 1
            return 0
        stop.side_effect = brake

        class Sensor:
            def __iter__(self):
                controller.stop([(1, 2, 3)])
                raise RuntimeError("a sensor went away")
        controller.update([motion.Joint(Sensor(), (0, 0, 0), 1, 1, 1)])  # it begins while the joints are read
        self.assertEqual(update.call_args.args[3:6], (None, 0, None))
        self.assertEqual((stop.call_args.args[4], stop.call_args.args[3][0].j_max), (1, 3))
        controller.update(None)
        self.assertEqual(update.call_args.args[3:6], (None, 0, None))

    def test_a_refused_stop_says_why(self):
        self.library.motion_controller_init_0_2.return_value = 0
        controller = motion.Controller(0.001)
        self.library.motion_controller_stop.return_value = 1
        for mode, reason in ((0, "no state was commanded yet"), (1, "outside the accepted range")):
            controller._raw.head.mode = mode
            with self.subTest(mode=mode), self.assertRaisesRegex(motion.InvalidInput, reason):
                controller.stop(1, 1, 1)

    def test_a_joint_that_is_off_may_have_any_target_and_limits(self):
        function = self.library.motion_plan_joints
        function.return_value = 0
        off = motion.Joint((1, 2, 3), mode="off")
        for change in (dict(target=None), dict(target="abc"), dict(v_max=None, a_max="1", j_max=[]), dict(target=(1, None, 2), v_max=-1)):
            with self.subTest(change=change):
                motion.plan_joints([off._replace(**change)])
                sent = function.call_args.args[0][0]
                self.assertEqual((sent.mode, sent.current.p, sent.current.v, sent.current.a), (4, 1, 2, 3))
        for change in (dict(current=None), dict(control="torque")):  # these still count
            with self.subTest(change=change), self.assertRaises(motion.InvalidInput):
                motion.plan_joints([off._replace(**change)])

    def test_a_joint_that_cannot_be_read_is_named_before_any_other(self):
        good = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        with self.assertRaises(motion.InvalidInput) as caught:
            motion.plan_joints([good._replace(v_max=-1), good._replace(mode="fast")])
        self.assertEqual(caught.exception.joint, 1)
        self.library.motion_plan_joints.assert_not_called()


if __name__ == "__main__":
    unittest.main()
