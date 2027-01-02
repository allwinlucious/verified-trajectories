"""Tests of the shared library's C interface (include/motion.h) and of the Python wrapper (python/motion).

They run where the library is: MOTION_LIBRARY, build/libmotion.so or build/bins/libmotion.so. The ones that compile C
need gcc and g++ too, as in the image of `docker compose run --rm rattle`."""
import copy
import ctypes
import math
import os
import pickle
import random
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
FOUND = next((path for path in (os.environ.get("MOTION_LIBRARY"), ROOT/"build"/"libmotion.so",
                                ROOT/"build"/"bins"/"libmotion.so") if path and Path(path).exists()), None)
if FOUND is None:
    raise unittest.SkipTest("the shared library is not built")
os.environ["MOTION_LIBRARY"] = str(FOUND)

import motion  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random"))
import stress_library as model
import common  # noqa: E402
import stress_replan as loops  # noqa: E402
from test_stress_library import RULES  # noqa: E402

INF, NAN = math.inf, math.nan
MOVE = ("position", .5, .3, .4, -3., .1, .2, 1., 3., 7.)
KINDS = [("velocity", .5, 1., 0., 0., -2., 0., 1., 3., INF), ("velocity", .5, 1., 0., 0., -2., 0., 1., 3., 7.),
         ("velocity", .5, 1., .3, 0., -2., .7, 1., 3., 7.), ("position", .5, 0., 0., -3., 0., 0., 1., 3., INF),
         ("position", .5, .3, 0., -3., .1, 0., 1., 3., INF), ("position", .5, 0., 0., -3., 0., 0., 1., 3., 7.),
         ("position", .5, .3, 0., -3., .1, 0., 1., 3., 7.), MOVE]
LAYOUT = """
#ifdef OTHER_COMPILER   /* a C89 compiler without __restrict; the system's headers need __GNUC__ */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#undef __GNUC__
#define __restrict not_known
#endif
#include "motion.h"
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"
#include <stddef.h>
#include <stdio.h>
#define N(x) (unsigned long)(x)
int main(void) {
LAYOUTS
    return MOTION_POSITION != 0 || MOTION_VELOCITY != 1 || MOTION_OK != 0 || MOTION_INVALID_INPUT != 1
        || MOTION_TRAJECTORY_DURATION != 2 || MOTION_KEPT != 5
        || MOTION_NO_MOTION != 6 || MOTION_UNBOUNDED != 7 || MOTION_LIMIT_RANGE != 8
        || MOTION_FLOAT_SETTINGS != 9;
}
"""
SMALL_STACK = """
#include "motion.h"
#include <limits.h>
#include <pthread.h>
#include <stdio.h>
static motion_input input;
static void *body(void *unused) {
    motion_trajectory plan;
    motion_state state;
    double seconds;
    int i;
    for (i = 0; i < 1000; i++)
        if (motion_plan(&input, &plan) || motion_sample(&plan, 0.5, &state) || motion_duration(&plan, &seconds))
            return &input;
    return unused;
}
int main(void) {
    pthread_attr_t small;
    pthread_t thread;
    void *failed;
    int i;
    input.target.p = 1; input.target.v = 0.1; input.target.a = 0.1; input.current.a = 0.2;
    input.limits.v_max = input.limits.a_max = input.limits.j_max = 1;
    pthread_attr_init(&small);
    if (pthread_attr_setstacksize(&small, PTHREAD_STACK_MIN)) return 2;
    for (i = 0; i < 50; i++)
        if (pthread_create(&thread, &small, body, 0) || pthread_join(thread, &failed) || failed) return 1;
    return 0;
}
"""


def head_of(raw):
    """The head of a controller for one joint or for several."""
    return getattr(raw, "head", raw)


def number(word):
    return struct.unpack("d", struct.pack("Q", word))[0]


def python(code, **environment):
    return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'python')!r})\n{code}"],
                          env={**os.environ, **environment}, capture_output=True, text=True, timeout=60)


class CInterface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = model.Library(str(FOUND))

    def answer(self, case=MOVE):
        code, raw, _ = self.library.plan(case)
        self.assertEqual(code, 0)
        return raw

    def test_rules_of_the_spec(self):
        rng = random.Random(1)
        for case, status, row in RULES:
            with self.subTest(case):
                found = model.check_case(self.library, case, rng, 10)[:2]
                # The planner may refuse a motion of the last seconds before 7000 s.
                self.assertIn(found, [(status, row)] + [(model.TOO_LONG, row)]*(status == "ok" and model.least(case) > model.T_HI - model.edge(case)))

    def test_a_speed_just_past_the_tolerance(self):
        """v0 is over (1 + 1e-12) v_max, so the joint recovers first, although the settled speed is within it and rounds up to
        v0 itself."""
        case = ("position", 0., 1.000000000001, -2e-8, 5., 0., 0., 1., 1., 1.)
        self.assertEqual(model.problem(case)[0], "ErrorInvalidInput")
        self.assertEqual(model.check_case(self.library, case, random.Random(1))[0], model.RECOVERED)

    def test_null_pointers(self):
        lib, raw, state, seconds = self.library.lib, self.answer(), motion._State(1, 2, 3), ctypes.c_double(4)
        before = bytes(raw)
        request = motion._Input(0, motion._State(), motion._State(1), motion._Limits(1, 1, 1))
        for code in (lib.motion_plan(None, None), lib.motion_plan(request, None), lib.motion_plan(None, raw),
                     lib.motion_sample(None, 0, None), lib.motion_sample(raw, 0, None),
                     lib.motion_sample(None, 0, state), lib.motion_duration(None, None),
                     lib.motion_duration(raw, None), lib.motion_duration(None, seconds)):
            self.assertEqual(code, 1)
        self.assertEqual((bytes(raw), state.p, state.v, state.a, seconds.value), (before, 1, 2, 3, 4))

    def test_null_pointers_and_errors_of_the_queries(self):
        from motion.queries import _Instant, _Range
        lib, raw = self.library.lib, self.answer()
        lib.motion_first_time_at.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double, ctypes.c_void_p]
        span, moment, wrong = _Range(1, 2, 3, 4), _Instant(5, 6), motion._Trajectory()
        kept = bytes(span), bytes(moment)
        ref = ctypes.byref
        for code in (lib.motion_extrema(None, None), lib.motion_extrema(None, ref(span)), lib.motion_extrema(ref(raw), None),
                     lib.motion_extrema(ref(wrong), ref(span)), lib.motion_first_time_at(None, 0, 0, None),
                     lib.motion_first_time_at(None, 0, 0, ref(moment)), lib.motion_first_time_at(ref(raw), 0, 0, None),
                     lib.motion_first_time_at(ref(wrong), 0, 0, ref(moment)),
                     lib.motion_first_time_at(ref(raw), NAN, 0, ref(moment)),
                     lib.motion_first_time_at(ref(raw), 0, -1, ref(moment)),
                     lib.motion_first_time_at(ref(raw), 0, INF, ref(moment))):
            self.assertEqual(code, 1)
        self.assertEqual((bytes(span), bytes(moment)), kept)
        # Never there is an answer: no error, no NaN.
        self.assertEqual(lib.motion_first_time_at(ref(raw), 1e9, 0, ref(moment)), 0)
        self.assertEqual((moment.found, moment.time), (0, 0))

    def test_null_pointers_and_errors_of_the_queries_about_a_speed_and_a_joint_among_several(self):
        from motion.queries import _Instant, _Range
        lib, ref = self.library.lib, ctypes.byref
        joints = [motion.Joint((0, 0.1, 0), (1, 0, 0), 1, 1, 1), motion.Joint((0, 0, 0), (0.1, 0, 0), 1, 1, 1)]
        moves = [trajectory._raw for trajectory in motion.plan_joints(joints)]
        # The zeros after the last joint are an own trajectory of row 0 without a scale, and no motion.
        wrong = motion._Move(), motion._Move(2), motion._Move(1)
        span, moment = _Range(1, 2, 3, 4), _Instant(5, 6)
        kept = bytes(span), bytes(moment)
        times = lib.motion_move_first_time_at, lib.motion_move_first_time_at_speed
        for call in (*times, lib.motion_first_time_at_speed):
            call.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double, ctypes.c_void_p]
        for move in (None, *wrong):
            pointer = None if move is None else ref(move)
            self.assertEqual(lib.motion_move_extrema(pointer, ref(span)), 1)
            for call in times:
                self.assertEqual(call(pointer, 0, 0, ref(moment)), 1)
        self.assertEqual(lib.motion_first_time_at_speed(None, 0, 0, ref(moment)), 1)
        self.assertEqual(lib.motion_first_time_at_speed(ref(motion._Trajectory()), 0, 0, ref(moment)), 1)
        asked = [(lib.motion_first_time_at_speed, ref(self.answer())), *((call, ref(move)) for move in moves for call in times)]
        for call, pointer in asked:
            self.assertEqual(call(pointer, 0, 0, None), 1)
            for value, after in ((NAN, 0), (INF, 0), (0, -1), (0, INF), (0, NAN)):
                self.assertEqual(call(pointer, value, after, ref(moment)), 1)
        for move in moves:
            self.assertEqual(lib.motion_move_extrema(ref(move), None), 1)
        self.assertEqual((bytes(span), bytes(moment)), kept)
        for call, pointer in asked:
            moment = _Instant(5, 6)
            self.assertEqual(call(pointer, 1e9, 0, ref(moment)), 0)
            self.assertEqual((moment.found, moment.time), (0, 0))

    def test_null_pointers_and_errors_of_the_phases(self):
        from motion.queries import _Phase, _Phases
        lib, ref = self.library.lib, ctypes.byref
        joints = [motion.Joint((0, 0.1, 0), (1, 0, 0), 1, 1, 1), motion.Joint((0, 0, 0), (0.1, 0, 0), 1, 1, 1)]
        moves = [trajectory._raw for trajectory in motion.plan_joints(joints)]
        # motion_phase_list: a count and 18 phases of six numbers.
        self.assertEqual((ctypes.sizeof(_Phases), _Phases.count.offset, _Phases.phases.offset), (872, 0, 8))
        self.assertEqual([(name, getattr(_Phase, name).offset) for name, _ in _Phase._fields_],
                         [("start", 0), ("length", 8), ("jerk", 16), ("p", 24), ("v", 32), ("a", 40)])
        for call, good, wrong in (
            (lib.motion_phases, [self.answer()], [motion._Trajectory()]),
            (lib.motion_move_phases, moves, [motion._Move(), motion._Move(2), motion._Move(1)]),
        ):
            call.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            out = _Phases(7)
            kept = bytes(out)
            self.assertEqual(call(None, None), 1)
            for raw in good:
                self.assertEqual(call(ref(raw), None), 1)
            for raw in (None, *map(ref, wrong)):
                self.assertEqual(call(raw, ref(out)), 1)
            self.assertEqual(bytes(out), kept)
            for raw in good:
                ctypes.memset(ref(out), 255, ctypes.sizeof(out))
                self.assertEqual(call(ref(raw), ref(out)), 0)
                self.assertTrue(1 <= out.count <= 18)
                self.assertFalse(any(bytes(out)[8 + 48 * out.count:]))

    def test_other_controls(self):
        for control in (2, 3, 255, 256, 65536, 2**31, 2**32 - 1):
            raw = self.answer()
            before = bytes(raw)
            request = motion._Input(control, motion._State(), motion._State(1), motion._Limits(1, 1, 1))
            self.assertEqual(self.library.lib.motion_plan(request, raw), 1)
            self.assertEqual(bytes(raw), before)

    def test_times_that_are_refused(self):
        raw = self.answer()
        for t in (-5e-324, -1.0, NAN, -NAN, number(0x7ff0000000000001), INF, -INF):
            state = motion._State(1, 2, 3)
            self.assertEqual(self.library.lib.motion_sample(raw, t, state), 1)
            self.assertEqual((state.p, state.v, state.a), (1, 2, 3))
        for t in (0.0, -0.0):
            self.assertEqual(self.library.sample(raw, t)[:2], (0, (.5, .3, .4)))

    def test_any_bits(self):
        """No crash, no other code, nothing written on an error, no number that is not finite, no slow call."""
        rng = random.Random(501)
        lib, slowest = self.library.lib, 0.0
        for _ in range(20000):
            request = motion._Input.from_buffer_copy(rng.randbytes(ctypes.sizeof(motion._Input)))
            if rng.random() < .9:
                request.control = rng.randrange(2)
            raw = motion._Trajectory.from_buffer_copy(rng.randbytes(168))
            if rng.random() < .5:
                raw.lead = 0
            if rng.random() < .9:
                raw.row, raw.flip = rng.randrange(8), rng.randrange(3)
                raw.words[6] %= 2**63
            before = bytes(raw)
            code = lib.motion_plan(request, raw)
            self.assertIn(code, (0, 1, 2, 6, 7, 8))
            if code:
                self.assertEqual(bytes(raw), before)
            t = abs(model.bits(rng)) if rng.random() < .5 else 10**rng.uniform(-300, 300)
            state, seconds = motion._State(1, 2, 3), ctypes.c_double(4)
            start = time.perf_counter()
            code = lib.motion_sample(raw, t, state)
            slowest = max(slowest, time.perf_counter() - start)
            got = state.p, state.v, state.a
            self.assertTrue(code == 1 and got == (1, 2, 3) or code == 0 and all(map(math.isfinite, got)))
            code = lib.motion_duration(raw, seconds)
            self.assertTrue(code == 1 and seconds.value == 4 or code == 0 and math.isfinite(seconds.value))
        self.assertLess(slowest, .1)

    def test_slowest_words_found(self):
        """Any words may be sampled. These are slow ones."""
        words = (0xda9d76e55163f309, 0xa82002229ebfafcf, 0xfdffffffbf7fff6f, 0xc9d24babff3987d3, 0x404280f80bbb3869,
                 0x001b07ffd92cdad3, 0x06fed600055ee53b, 0x415022750083e611, 0xe0ca6008d7d92a77, 0x82b1fb466c47f286,
                 0x7ca0204400000000, 0x3dbc790bd8e73bdf, 0x3ff0000000400000)
        raw = motion._Trajectory(4, 0x57167e20, (ctypes.c_uint64 * 13)(*words))
        self.assertLess(min(self.library.sample(raw, float.fromhex("0x1.e08d0041dad27p-9"))[2] for _ in range(20)), .05)

    def test_input_and_output_may_overlap(self):
        lib = self.library.lib
        for case in KINDS:
            raw = self.answer(case)
            _, state, _ = self.library.sample(raw, .3)
            _, seconds = self.library.duration(raw)
            control, p0, v0, a0, pf, vf, af, v, a, j = case
            request = motion._Input(int(control == "velocity"), motion._State(p0, v0, a0), motion._State(pf, vf, af),
                                    motion._Limits(v, a, j))
            for at in range(0, 168, 8):
                memory = (ctypes.c_double * 48)()
                ctypes.memmove(ctypes.byref(memory, 48), ctypes.byref(request), ctypes.sizeof(request))
                out = motion._Trajectory.from_buffer(memory, at)
                self.assertEqual(lib.motion_plan(motion._Input.from_buffer(memory, 48), out), 0)
                self.assertEqual(bytes(out), bytes(raw))
                ctypes.memmove(memory, ctypes.byref(raw), 168)
                out = motion._State.from_buffer(memory, at)
                self.assertEqual(lib.motion_sample(motion._Trajectory.from_buffer(memory), .3, out), 0)
                self.assertEqual((out.p, out.v, out.a), state)
                ctypes.memmove(memory, ctypes.byref(raw), 168)
                out = ctypes.c_double.from_buffer(memory, at)
                self.assertEqual(lib.motion_duration(motion._Trajectory.from_buffer(memory), out), 0)
                self.assertEqual(out.value, seconds)

    def test_threads(self):
        rng = random.Random(502)
        cases = model.draw(rng, 400)
        expected = [(code, bytes(raw)) for code, raw, _ in map(self.library.plan, cases)]
        wrong = []

        def run(k):
            for i in range(4*len(cases)):
                i = (i*7 + k*31) % len(cases)
                code, raw, _ = self.library.plan(cases[i])
                if (code, bytes(raw)) != expected[i]:
                    wrong.append(cases[i])

        threads = [threading.Thread(target=run, args=(k,)) for k in range(16)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(wrong, [])

    def test_a_loop_for_joints_says_the_reason(self):
        good, bad = motion.Joint((0, 0, 0), (1, 0, 0), 1, 2, 10), motion.Joint((0, 0, 0), (1, 0, 0), 1, -1, 10)
        braking = motion.Joint((0, 0, 1.5), (1, 0, 0), 1, 2, 10, mode="independent")
        controller = motion.JointController(0.001)
        controller.update([good, braking])
        for refused, place, value in ((lambda: motion.JointController(0.001).update([good, bad]), 1, -1),
                                      (lambda: controller.stop([(1, -1, 10), (1, 2, 10)]), 0, -1),
                                      (lambda: controller.stop([(1, 2, 10), (1, 2, -1)]), 1, -1)):
            with self.subTest(place=place, value=value), self.assertRaises(motion.InvalidInput) as raised:
                refused()
            error = raised.exception
            self.assertEqual((error.joint, error.reason.joint), (place, place))
            self.assertTrue(str(error).startswith(f"joint {place}: {error.reason.text}: "), error)
            if value is not None:
                self.assertEqual(error.reason.value, value)
        controller.stop([(1, 2, 10), (1, 1, 10)])  # it accelerates with 1.5 now, and stops all the same
        off = motion.Joint((0, 1, 0), mode="off")
        moving = motion.JointController(0.001).update([off])
        self.assertEqual((moving.finished, moving.joints[0].state.v), (True, 1))  # it counts as finished while it moves

    def test_a_stop_from_another_thread_is_never_lost(self):
        joint = motion.Joint((0, 0, 0), (1, 0, 0), 1, 2, 10)
        one, several = motion.Controller(0.001), motion.JointController(0.001)
        for controller, update, stop in ((one, lambda: one.update((0, 0, 0), (1, 0, 0), 1, 2, 10), lambda: one.stop(1, 2, 10)),
                                         (several, lambda: several.update([joint] * 8), lambda: several.stop([(1, 2, 10)] * 8))):
            update()
            ended = threading.Event()

            def loop():
                while not ended.is_set():
                    update()
            thread = threading.Thread(target=loop)
            thread.start()
            lost = 0
            try:
                for _ in range(500):
                    stop()
                    time.sleep(0.0002)  # some updates later
                    lost += head_of(controller._raw).mode != 2
                    controller.release()
                    time.sleep(0.0002)
            finally:
                ended.set()
                thread.join()
            self.assertEqual(lost, 0, type(controller).__name__)

    @unittest.skipUnless(Path("/proc/self/statm").exists(), "needs /proc")
    def test_memory_does_not_grow(self):
        def resident():
            return int(Path("/proc/self/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")

        def calls(n):
            for i in range(n):
                raw = self.library.plan(KINDS[i % len(KINDS)])[1]
                self.library.sample(raw, .3)

        def threads(n):
            for _ in range(n):
                thread = threading.Thread(target=calls, args=(8,))
                thread.start()
                thread.join()

        calls(2000)
        threads(20)
        before = resident()
        calls(50000)
        threads(500)
        self.assertLess(resident() - before, 2**20)

    def test_distance_in_position_units(self):
        rest = (0., 0., 0.)
        for p, speed, low, w in ((8e-9, 1e-4, None, 1.), (1e-20, 1., -2., 1.), (5e8, 1., None, 1e9),
                                 (.5, 0., None, 1.), (.5, 1., None, 1.)):
            with self.subTest(p=p, speed=speed):
                args = rest, (p, 0., 0.), speed, 1., 1.
                move = motion.plan(*args, v_min=low, tolerance=w)
                self.assertEqual(move.duration, 0.)
                self.assertEqual(move.sample(1.), rest)
                joint = motion.Joint(*args, v_min=low, tolerance=w)
                group = motion.plan_joints([joint, joint], cycle=1.)
                self.assertEqual(group.cycles, 0)
                for other in group:
                    self.assertEqual(other.sample(1.), rest)

    def test_largest_position_tolerance(self):
        for state in ((0., 0., 0.), (2., .3, .1)):
            for extra in (0., .5):
                args = state, (state[0] + extra, *state[1:]), 1., 1., 1.
                for low in (None, -.5):
                    with self.subTest(state=state, extra=extra, v_min=low):
                        self.assertEqual(motion.plan(*args, v_min=low, tolerance=1e9).duration, 0.)
                        joint = motion.Joint(*args, v_min=low, tolerance=1e9)
                        self.assertEqual(motion.plan_joints([joint])[0].duration, 0.)
                        self.assertEqual(motion.plan_joints([joint], cycle=.001)[0].duration, 0.)
                        self.assertEqual(motion.plan_joints([joint, joint], cycle=.001)[0].duration, 0.)
                        self.assertEqual(motion.plan_joints([joint, joint])[0].duration, 0.)
                        for whole in (False, True):
                            step = motion.Controller(.001).update(*args, v_min=low, tolerance=1e9, whole_cycles=whole)
                            self.assertTrue(step.finished)
        line = motion.Joint((0., 0., 0.), (1., 0., 0.), 1., 1., 1., mode="line", tolerance=1e9)
        self.assertEqual(motion.plan_joints([line, line._replace(target=(2., 0., 0.))])[0].duration, 0.)

    def test_zero_limit_continues_from_the_last_phase(self):
        args = (0., 3., 0.), (10., 3., 0.), 10., 0., 10.
        move = motion.plan(*args, tolerance=1.)
        self.assertEqual(move.sample(move.duration).p, model.toward_zero(3 * Fraction(move.duration)))
        self.assertLess(move.sample(move.duration).p, 10.)
        joint = motion.Joint((0., 0., 1.), (.5, 1., 1.), 10., 10., 0., tolerance=1.)
        for m in motion.plan_joints([joint, joint]):
            self.assertEqual(m.sample(2.), (2., 2., 1.))

    def test_group_coasts_from_each_joints_own_endpoint(self):
        # A third of a second rounds up for the group. The last phase passes zero by a small, measurable distance.
        joint = motion.Joint((-.5, 0., 9.), (0., 3., 9.), 10., 10., 0.)
        for mode in ("time", "line"):
            for tolerances in ((1., 0.), (0., 1.)):
                with self.subTest(mode=mode, tolerances=tolerances):
                    group = motion.plan_joints([joint._replace(mode=mode, tolerance=w) for w in tolerances])
                    end = model.upward(Fraction(1, 3))
                    reached = (9 * Fraction(end)**2 - 1) / 2
                    for move, w in zip(group, tolerances):
                        self.assertEqual(move.duration, end)
                        origin = reached if w else 0
                        for t in (end, math.nextafter(end, INF)):
                            elapsed = Fraction(t) - Fraction(end)
                            expected = origin + 3 * elapsed + 9 * elapsed**2 / 2
                            self.assertEqual(move.sample(t).p, model.toward_zero(expected))

    def test_short_row_leaves_room_for_an_earlier_arrival(self):
        # The moving joint falls short of 3.4 at 5 s but is within its tolerance.
        # The other needs 5 s to reach 3 exactly and can shorten its cruise.
        moving = motion.Joint((0., .25, 0.), (3.4, 0., 0.), 1., 1., 1., tolerance=.2)
        resting = motion.Joint((0., 0., 0.), (3., 0., 0.), 1., 1., 1., tolerance=2.5e-11)
        for joints in ((moving, resting), (resting, moving)):
            group = motion.plan_joints(joints)
            self.assertLess(group[0].duration, 5.)
            self.assertEqual(group[0].duration, group[1].duration)
            for joint, move in zip(joints, group):
                self.assertLessEqual(abs(move.sample(move.duration).p - joint.target[0]), joint.tolerance)

    def test_group_cruise_at_the_speed_limit(self):
        # Settling the acceleration brings the speed just below 1. Rounding the
        # remaining change of speed gives a peak slightly below the acceleration.
        resting = motion.Joint((0., 0., 0.), (3., 0., 0.), 1., 1., 1.)
        v = .9999999983333333
        for start, end in (((0., v, 1e-4), (2., 0., 0.)), ((0., 0., 0.), (2., v, -1e-4))):
            for low in (None, -1.25):
                with self.subTest(start=start, end=end, low=low):
                    moving = motion.Joint(start, end, 1., 10., 3., v_min=low)
                    first, second = motion.plan_joints([moving, resting])
                    self.assertAlmostEqual(first.duration, 5., delta=5 * 2**-38 + 2**-40)
                    self.assertEqual(first.duration, second.duration)
                    self.assertEqual(first.sample(first.duration), end)

    def test_group_hold_after_clamping_a_peak(self):
        # A replan starts just inside the acceleration limit. Fitting the first peak
        # to that acceleration leaves less time for the hold at the other peak.
        resting = motion.Joint((0., 0., 0.), (.1, 0., 0.), 1., 1., 1.)
        for sign in (1, -1):
            start = (sign * 1.488764175052311, sign * .9375996635189344, -sign * .3516645764941157)
            end = (sign * 2.7387554567228136, 0., -sign * .18669734836588298)
            moving = motion.Joint(start, end, 18.508538273069817, .3516645764946233, 2.3421719609080505)
            # A minimum duration puts this joint through the group search even on its own.
            only, = motion.plan_joints([moving], min_duration=1.)
            expected = 2.6826963284101715
            self.assertAlmostEqual(only.duration, expected, delta=expected * 2**-38 + 2**-40)
            self.assertEqual(only.sample(only.duration), end)
            first, second = motion.plan_joints([moving, resting])
            self.assertEqual(first.duration, second.duration)
            self.assertEqual(first.sample(first.duration), end)
            self.assertEqual(second.sample(second.duration), resting.target)

    def test_tiny_way_beside_a_longer_motion(self):
        tiny = motion.Joint((0., 0., 0.), (1e-61, 0., 0.), 1., 1., 1.)
        self.assertEqual(motion.plan_joints([tiny], cycle=.001).cycles, 1)
        self.assertEqual(motion.plan_joints([tiny], min_duration=1.)[0].duration, 1.)
        moving = motion.Joint((0., .5, 0.), (1., 0., 0.), 1., 1., 1.)
        for w in (0., .1):
            first, second = motion.plan_joints([tiny, moving._replace(tolerance=w)])
            self.assertEqual(first.duration, second.duration)
            self.assertGreater(first.duration, 0.)
            self.assertEqual(first.sample(first.duration).p, 1e-61)

    def test_tiny_way_outside_the_tolerance(self):
        args = (0., 0., 0.), (1e-61, 0., 0.), 1., 1., 1.
        for low in (None, -.5):
            move = motion.plan(*args, v_min=low, tolerance=1e-200)
            self.assertGreater(move.duration, 0.)
            self.assertAlmostEqual(move.sample(move.duration).p / 1e-61, 1.)
        joint = motion.Joint(*args, mode="time")
        for w in (1., 1e9):
            exact, other = motion.plan_joints([joint, joint._replace(tolerance=w)])
            self.assertGreater(exact.duration, 0.)
            self.assertEqual(exact.duration, other.duration)
            self.assertEqual(exact.sample(exact.duration).p, 1e-61)

    def test_each_joint_has_its_own_distance(self):
        joint = motion.Joint((0., 0., 0.), (1., 0., 0.), 1., 1., 1., tolerance=.1, mode="line")
        far = joint._replace(target=(2., 0., 0.), tolerance=.05)
        first, second = motion.plan_joints([joint, far])
        p, q = (m.sample(m.duration + 1).p for m in (first, second))
        self.assertAlmostEqual(2 * p, q)
        self.assertGreaterEqual(q, 1.95)
        self.assertLess(q, 2.)
        first, second = motion.plan_joints([joint, far._replace(tolerance=0.)])
        self.assertEqual(second.sample(second.duration + 1).p, 2.)
        held = joint._replace(mode="time", v_max=0., tolerance=1.)
        first, second = motion.plan_joints([held, joint._replace(mode="time", tolerance=0.)], min_duration=4.)
        self.assertEqual(first.duration, second.duration)
        self.assertEqual(first.sample(5.).p, 0.)
        self.assertEqual(second.sample(5.).p, 1.)

    def test_velocity_line_ignores_position_tolerance(self):
        joint = motion.Joint((0., 0., 0.), (0., 1., 0.), 10., 2., 10., control="velocity", mode="line")
        expected = motion.plan_joints([joint, joint])
        for w in (-1., math.nan):
            pair = [joint._replace(tolerance=w)] * 2
            for move, baseline in zip(motion.plan_joints(pair), expected):
                self.assertEqual(move.duration, baseline.duration)
                self.assertEqual(move.sample(move.duration), baseline.sample(baseline.duration))

    def test_distance_without_a_jerk_limit(self):
        rest, goal = (0., 0., 0.), (1., 0., 0.)
        for top in (1., INF):
            args = rest, goal, top, 1., INF
            move = motion.plan(*args, tolerance=.1)
            self.assertLess(move.duration, motion.plan(*args).duration)
            end = move.sample(move.duration)
            self.assertGreaterEqual(end.p, .9)
            self.assertLessEqual(end.p, .95)
            self.assertEqual(move.sample(move.duration + 1), end)
            self.assertIsNone(move.first_time_at(1.))
            self.assertAlmostEqual(move.extrema().greatest, end.p)
            self.assertEqual(motion.plan(*args, tolerance=1.).duration, 0.)
            self.assertEqual(motion.plan(*args, tolerance=1e9).sample(1.), rest)
            self.assertGreater(motion.plan(*args, tolerance=math.nextafter(1., 0.)).duration, 0.)
        # Both subtractions round to 1. Only one exact displacement fits.
        for p, covered in ((2.**-55, True), (-2.**-55, False)):
            move = motion.plan((p, 0., 0.), goal, 1., 1., tolerance=1.)
            self.assertEqual(move.duration == 0., covered)
        move = motion.plan(rest, goal, 1., 1., v_min=-1., a_min=-1., tolerance=.1)
        self.assertAlmostEqual(move.sample(3.).p, .9265)

    def test_short_wait_in_seconds(self):
        for top in (1e-6, INF):
            args = (0., 0., 0.), (1e-15, 0., 0.), top, 6e8, INF
            self.assertEqual(motion.plan(*args, tolerance=1.).duration, 0.)
            joint = motion.Joint(*args, tolerance=1.)
            for move in motion.plan_joints([joint, joint]):
                self.assertEqual(move.duration, 0.)

    def test_rounding_and_distance_together(self):
        # The rounding can dominate a small distance or take the sum past 1e9.
        for p, d, v, w in ((2.**50, 2., 1., 1e-20),
                           (2.**77, 2.**29, 1e6, 1e9),
                           (2.**78, 2.**29, 1e6, 1e9)):
            args = (p, 1., 0.), (p + d, 1., 0.), v, v, INF
            joint = motion.Joint(*args, tolerance=w)
            for move in (motion.plan(*args, tolerance=w), *motion.plan_joints([joint, joint])):
                self.assertEqual(move.duration, 0.)
                self.assertEqual(move.sample(0.).p, p)

    def test_tolerant_ramps_in_a_group(self):
        rest = (0., 0., 0.)
        joint = motion.Joint(rest, (1., 0., 0.), 1., 1., INF, tolerance=.1, mode="line")
        far = joint._replace(target=(-2., 0., 0.), tolerance=.05)
        for cycle in (None, .001):
            first, second = motion.plan_joints([joint, far], cycle=cycle)
            p, q = (m.sample(m.duration + 1).p for m in (first, second))
            self.assertAlmostEqual(-2 * p, q)
            self.assertLessEqual(q, -1.95)
            self.assertGreater(q, -2.)
            exact = motion.plan_joints([joint, far._replace(tolerance=0.)], cycle=cycle)
            self.assertEqual(exact[1].sample(exact[1].duration + 1).p, -2.)
        slow = far._replace(mode="time")
        for jerk in (2., INF):
            still = joint._replace(mode="time", tolerance=1.)
            first, second = motion.plan_joints([still, slow._replace(j_max=jerk)], cycle=.001)
            self.assertEqual(first.duration, second.duration)
            self.assertEqual(first.sample(first.duration / 2), rest)
            self.assertEqual(first.sample(first.duration + 1), rest)
            self.assertGreater(second.sample(second.duration + 1).p, -2.)
        tiny = slow._replace(target=(1e-61, 0., 0.), tolerance=1e9)
        self.assertEqual(motion.plan_joints([tiny, tiny])[0].duration, 0.)

    def test_wait_with_a_speed_limit_alone(self):
        rest, goal = (0., 0., 0.), (1., 0., 0.)
        for a in (0., 1., INF):
            args = rest, goal, 1., a, INF
            self.assertEqual(motion.plan(*args, tolerance=1.).duration, 0.)
            waiting = motion.Joint(*args, tolerance=1.)
            other = motion.Joint(rest, goal, 1., 1., INF)
            held, _ = motion.plan_joints([waiting, other], cycle=.01)
            self.assertEqual(held.sample(1.), rest)
            self.assertEqual(held.sample(3.), rest)
        self.assertEqual(motion.plan(rest, goal, 1., INF, tolerance=.9).duration, 1.)

    def test_tolerance_on_every_cycle_without_jerk(self):
        start, goal = (0., .3, 0.), (1., .5, 0.)
        args = start, goal, 1., 1., INF
        move = motion.plan(*args, tolerance=.1)
        end = move.sample(move.duration)
        self.assertGreaterEqual(end.p, .9)
        self.assertLess(end.p, 1.)
        self.assertAlmostEqual(move.sample(move.duration + 1).p, end.p + .5)
        self.assertEqual(motion.replan(move, 0, .01, *args).duration, motion.plan(*args).duration)
        for whole in (False, True):
            state = start
            loop = motion.Controller(.01)
            for n in range(200):
                out = loop.update(state, goal, 1., 1., tolerance=.1, whole_cycles=whole)
                self.assertEqual(out.new_calculation, n == 0)
                state = out.state
                if out.finished:
                    break
            self.assertTrue(out.finished)
            self.assertLess(n, 140)
            self.assertEqual(state.v, .5)
            self.assertGreaterEqual(state.p, .9)
            self.assertLess(state.p, 1.)
            self.assertTrue(loop.update(state, goal, 1., 1., whole_cycles=whole).new_calculation)

    def test_position_tolerance_errors(self):
        rest = (0., 0., 0.)
        for w, jerk, rule in ((-1., 1., 21), (math.nan, 1., 21), (INF, 1., 21), (math.nextafter(1e9, INF), INF, 21),
                              (math.nextafter(1e9, INF), 1., 21), (1e41, 1., 21), (1e42, INF, 21), (2.**192, 1., 21),
                              (1e60, 1., 21), (1e300, 1., 21)):
            with self.subTest(w=w):
                args = (0., 1e10, 0.), rest, 1., 1., jerk
                self.assertEqual(motion.check(*args, tolerance=w).rule, rule)
                if jerk != INF:
                    self.assertEqual(motion.check(rest, rest, 1., 1., jerk, v_min=-.5, tolerance=w).rule, rule)
                message = "tolerance.*1e9"
                with self.assertRaisesRegex(motion.InvalidInput, message) as problem:
                    motion.plan(*args, tolerance=w)
                self.assertEqual(problem.exception.reason.rule, rule)
                with self.assertRaisesRegex(motion.InvalidInput, message) as problem:
                    motion.Controller(.001).update(rest, rest, 1., 1., jerk, tolerance=w, whole_cycles=True)
                self.assertEqual(problem.exception.reason.rule, rule)
                held = motion.Joint(rest, rest, 0., 1., jerk, tolerance=w)
                with self.assertRaisesRegex(motion.InvalidInput, "tolerance") as problem:
                    motion.plan_joints([held, held])
                self.assertEqual(problem.exception.reason.rule, rule)

    def test_sample_and_change_tolerance(self):
        args = (0., 0., 0.), (1., 0., 0.), 1., 1., 1.
        exact = motion.plan(*args)
        move = motion.plan(*args, tolerance=.1)
        self.assertLess(move.duration, exact.duration)
        end = move.sample(move.duration)
        self.assertGreaterEqual(end.p, .9)
        self.assertLessEqual(end.p, .95)
        self.assertEqual(move.sample(move.duration + 1), end)
        self.assertIsNone(move.first_time_at(1.))
        self.assertEqual(motion.replan(move, 0, .001, *args).duration, exact.duration)
        loop = motion.Controller(.001)
        self.assertTrue(loop.update(*args, tolerance=1.).finished)
        self.assertTrue(loop.update(*args).new_calculation)

    def test_the_least_time_jumps(self):
        """A little less to go, and the fastest motion turns back first: 6 s, not 2 s. Within the end tolerance of the
        jump the answer is still the short one, and where limits a hair higher reach the target."""
        rng = random.Random(1)
        for pf, seconds in ((4., 2), (math.nextafter(4., 0.), 2), (4 - 1e-13, 2), (4 - 1e-10, 6)):
            case = ("position", 0., 1., 0., pf, 3., 0., 10., 1., INF)
            code, found = self.library.duration(self.answer(case))
            self.assertEqual(code, 0)
            self.assertAlmostEqual(found, seconds, delta=1e-9)
            model.check_case(self.library, case, rng, 10)

    def test_an_ordinary_request_keeps_the_limits_as_given(self):
        """Limits may be raised by a hair where none was found under those given (chapter 3). Far from a jump that must not happen: the jerk of an answer
        is then past the one that was given."""
        rng = random.Random(11)
        cases = [((0, 1, 0), (10, 1, 0), 2, 2, 2)]
        for _ in range(1000):
            v, a, j = rng.uniform(.5, 3), rng.uniform(.5, 5), rng.uniform(1, 50)
            cases.append(((0, rng.uniform(-.9, .9) * v, 0), (rng.choice((-1, 1)) * rng.uniform(5, 50), rng.uniform(-.9, .9) * v, 0), v, a, j))
        for current, target, v, a, j in cases:
            joint = motion.Joint(current, target, v, a, j)
            with self.subTest(joint=joint):
                for found in (motion.plan(current, target, v, a, j), *motion.plan_joints([joint, joint])):
                    self.assertLessEqual(max(abs(found.jerk(k * found.duration / 16)) for k in range(16)), j)

    def late(self, **limits):
        """A state sampled 0.42 s before the end of a motion. Under the limits as given the target takes 1.45 s from there."""
        word = lambda x: struct.unpack("d", struct.pack("Q", x))[0]
        return motion.Joint(tuple(map(word, (0xbff70408b58a3889, 0xbfee3c8563736623, 0x4000abaa320fb800))),
                            tuple(map(word, (0xbffb667a022d5eb5, 0xbfe04287b3e2384a, 0))),
                            **{"v_max": word(0x4010ef0d5f71941c), "a_max": word(0x40217b04433d229b), "j_max": word(0x4013e246c4765243), **limits})

    def test_a_raise_next_to_the_largest_limit(self):
        """Next to the largest limit too, alone and in a group, the target is reached without a detour."""
        largest = math.nextafter(1e9, 0)
        for limits in {}, {"v_max": 999999999.}, {"a_max": largest}, {"v_max": 999999999.0000001}, {"v_max": largest}:
            late = self.late(**limits)
            alone = motion.plan(**{k: v for k, v in late._asdict().items() if k != "mode"})
            self.assertAlmostEqual(alone.duration, .4192, delta=1e-4)
            self.assertAlmostEqual(motion.plan_joints([late])[0].duration, .4192, delta=1e-4)
            other = motion.Joint((0., 0., 0.), (.001, 0., 0.), late.v_max, 9., 5.)
            self.assertAlmostEqual(motion.plan_joints([late, other])[0].duration, .4192, delta=1e-4)
            self.assertAlmostEqual(motion.plan_joints([self.late(), other])[0].duration, .4192, delta=1e-4)

    def test_a_raise_next_to_infinite_and_zero_limits(self):
        """An infinite limit stays, and the others are raised. With a zero limit nothing is raised: a start past it has no motion."""
        for name in ("v_max", "a_max"):
            late = self.late(**{name: math.inf})
            values = {k: v for k, v in late._asdict().items() if k != "mode"}
            seconds = motion.plan(**values).duration
            self.assertLess(seconds, .4193)
            self.assertAlmostEqual(motion.plan_joints([late])[0].duration, seconds, delta=1e-4)
        self.assertAlmostEqual(motion.plan(**{k: v for k, v in self.late(v_max=math.inf)._asdict().items() if k != "mode"}).duration, .4192, delta=1e-4)
        self.assertEqual(motion.plan((0., 1., 0.), (5., 1., 0.), v_max=1., a_max=0.).duration, 5.)
        with self.assertRaises(motion.NoMotion):
            motion.plan((0., math.nextafter(1., 2.), 0.), (5., 1., 0.), v_max=1., a_max=0.)

    def test_a_group_takes_a_joint_that_is_almost_there(self) -> None:
        for size in (10.**-n for n in range(9, 17)):
            for jerks in ((math.inf,)*3, (math.inf, 50., math.inf)):
                joints = [motion.Joint((0., 0., 0.), (way, 0., 0.), 1., 5., jerk) for way, jerk in zip((1., .5, size), jerks)]
                for pace in ({}, {"min_duration": 7.3}):
                    with self.subTest(size=size, jerks=jerks, pace=pace):
                        slight = motion.plan_joints(joints, **pace)[2]
                        self.assertAlmostEqual(slight.sample(slight.duration)[0], size, delta=1e-3*size)

    def test_a_joint_whose_speed_jumps_arrives_in_the_first_cycle_that_is_enough(self):
        """The end of the cycles is rounded up, and that is when the joint has to be there: three cycles of 100.1 s are a
        digit less than 300.3 s, and end at 300.3 s."""
        rng = random.Random(7)
        cases = [(300.3, 100.1), (7.0, 0.7)] + [(rng.randrange(1, 9000) * cycle, cycle) for cycle in [.001, .002, .7, rng.random()] * 50]
        for way, cycle in cases:
            count = 0
            while model.upward(Fraction(cycle) * count) < way:
                count = max(count + 1, int(way / cycle) - 2)
            for joint in (motion.Joint((0, 0, 0), (way, 0, 0), 1, math.inf, math.inf),
                          motion.Joint((0, 0, 0), (0, way, 0), math.inf, 1, math.inf, control="velocity")):
                with self.subTest(way=way, cycle=cycle, control=joint.control):
                    plan = motion.plan_joints([joint], cycle=cycle)
                    self.assertEqual(count, plan.cycles)
                    slow = motion.Joint((0, 0, 0), (1e-3, 0, 0), 1, 1000, 1e6)
                    self.assertEqual(max(count, motion.plan_joints([slow], cycle=cycle).cycles), motion.plan_joints([slow, joint], cycle=cycle).cycles)

    def test_a_group_so_slight_that_its_two_limits_become_one(self):
        """In the units of so short a time the limits of both directions are the same number, and are written out twice: that is no wrong request."""
        speed = motion.Joint((0., 0., 0.), (0., 1e-21, 0.), 10., 100., 1., a_min=-50., control="velocity")
        place = motion.Joint((0., 0., 0.), (1e-21, 0., 0.), 10., 1., 1., v_min=-5., a_min=-1.)
        for name, joint, seconds in (("speed", speed, 2*1e-21**.5), ("place", place, 32e-21**(1/3))):
            for pace, least in (({}, seconds), ({"min_duration": .25}, .25)):
                with self.subTest(control=name, pace=pace):
                    for one in motion.plan_joints([joint, joint], **pace):
                        self.assertAlmostEqual(one.duration/least, 1, delta=1e-9)

    def test_every_state_next_to_the_largest_limit_is_a_start(self):
        """Raised, the first motion had states whose speed without the acceleration is over 1e9, so that `plan` refused any new target. The second is
        the short motion to a target next to a jump, under the largest speed limit that allows a raise."""
        case = lambda end, v_max: ("position", 0., 1e8, 1e7, end, v_max, 0., v_max, 9e8, 1e8)
        near, far = 3289449450., 3289449452.  # the way round, and the short one
        while math.nextafter(near, far) < far:
            middle = (near + far)/2
            near, far = (near, middle) if self.library.duration(self.answer(case(middle, model.ROOMY)))[1] < 6 else (middle, far)
        for end, v_max, seconds in ((3289449456.1115785, 999999999.99999, 5.9), (far, model.ROOMY, 5.9)):
            asked = case(end, v_max)
            raw = self.answer(asked)
            length = self.library.duration(raw)[1]
            self.assertAlmostEqual(length, seconds, delta=.01)
            for part in range(1, 200):
                state = self.library.sample(raw, length*part/200)[1]
                self.answer(("position", *state, state[0] + 1, 0., 0., *asked[7:]))

    def test_a_start_too_far_past_a_limit(self):
        """Up to 1e-12 past a limit a start is accepted, but only up to 2.3e-13 the limits can be raised for it. The shortest motion of all needs no
        raise. In a group the others are raised without such a joint."""
        late = self.late(v_max=0.9448878233330763)
        self.assertAlmostEqual(motion.plan(late.current, late.target, late.v_max, late.a_max, late.j_max).duration, .4192, delta=1e-4)
        past = motion.Joint((0., 1., 0.), (.35, .5, 0.), 1/(1 + 5e-13), 5., 50.)
        self.assertLess(motion.plan(past.current, past.target, past.v_max, past.a_max, past.j_max).duration, .4192)
        self.assertAlmostEqual(motion.plan_joints([self.late(), past])[0].duration, .4192, delta=1e-4)

    def test_every_state_of_a_raised_motion_is_a_start(self):
        """A start at which the raise of the speed limit and that of the jerk limit add up in the speed that is left without the acceleration. It once took
        a raise of 1900 units, and then `plan` refused the states of its own motion. For one joint, a group, the controller and the loop."""
        limits = {"v_max": 1., "a_max": 3., "j_max": 1.}
        start, seen = (0., -1., 1.9999), 0
        for units in (3, 40, 300, 700, 1000, 1023, 1500, 1900):
            # The end of the motion that keeps to limits raised by so many units, just beyond that under the limits as given.
            target = self.furthest(start, units)
            for plan in (lambda: motion.plan(start, target, **limits), lambda: motion.plan_joints([motion.Joint(start, target, **limits)])[0]):
                try:
                    found = plan()
                except motion.TrajectoryDuration:
                    self.assertGreater(units, 1024)
                    continue
                seen += 1
                for t in (1e-4, 1e-3, 1e-2, .1, .5, 1., 1.9999, 2.5, 100., 6000.):
                    now = tuple(found.sample(t))
                    motion.plan(now, (now[0] + 1, 0., 0.), **limits)
                    motion.plan_joints([motion.Joint(now, (now[0] + 1, 0., 0.), **limits)])
            if units > 1024:
                continue
            controller, loop = motion.Controller(1e-3), motion.JointController(1e-3)
            for turn in range(40):
                goal = target if turn < 20 else (5., 0., 0.)
                controller.update(target=goal, current=start, **limits)
                loop.update([motion.Joint(start, goal, **limits)])
        self.assertGreater(seen, 8)

    @staticmethod
    def furthest(start, units):
        """The end, at the speed 1/2, of a motion of nearly 6990 s that holds the speed limit raised by `units` / 2^52 and its jerk limit too."""
        most, jerk = 1 + Fraction(units, 2**52), 1 + Fraction(units, 2**52)
        root = lambda x: Fraction((Decimal(x.numerator)/Decimal(x.denominator)).sqrt())
        with localcontext() as context:
            context.prec = 60
            v, b = Fraction(start[1]), Fraction(start[2])
            peak = root(jerk*(most - v) + b*b/2)
            low = root(jerk*(most - Fraction(1, 2)))
            place, speed, acceleration, spent = Fraction(0), v, b, Fraction(0)
            for change, time in ((jerk, (peak - b)/jerk), (-jerk, peak/jerk), (0, None), (-jerk, low/jerk), (jerk, low/jerk)):
                if time is None:
                    time = 6990 - Fraction(1, 2**32) - spent - 2*low/jerk
                place += speed*time + acceleration*time**2/2 + change*time**3/6
                speed, acceleration, spent = speed + acceleration*time + change*time**2/2, acceleration + change*time, spent + time
        return float(place), .5, 0.

    def test_planning_again_from_every_sample(self):
        """Each cycle of 1 ms plans from the rounded sample of the plan before. The move arrives on time, also at a moving target next to the jump
        above."""
        def loop(case):
            raw = self.answer(case)
            _, first = self.library.duration(raw)
            for steps in range(1, 6000):
                case = (case[0], *self.library.sample(raw, 1e-3)[1], *case[4:])
                raw = self.answer(case)
                if self.library.duration(raw)[1] <= 1e-3:
                    return steps*1e-3 - first
            return INF

        moving = ("position", 0., 0., 0., 0., 1., 0., 1., 1., INF)
        for case in *(("position", 0., 0., 0., 1., 0., 0., 1., 1., j) for j in (INF, 1.)), moving:
            self.assertLess(abs(loop(case)), 2e-3)
        self.assertEqual(self.library.sample(self.answer(moving), 3.)[1][1], 1)

    def test_a_loop_with_replan_arrives(self):
        """The same loops, with motion_replan: they arrive in the cycle in which the first plan ends, or before."""
        for j in (INF, 1.):
            for target in ((1., 0., 0.), (0., 1., 0.)):
                for cycle in (1e-3, .2, .01):
                    case = ("position", 0., 0., 0., *target, 1., 1., j)
                    with self.subTest(case, cycle=cycle):
                        cycles, first, _, _ = loops.replanned(self.library, case, cycle)
                        self.assertLessEqual(cycles, math.ceil(first/model.Q(cycle)))

    def held(self, case=MOVE):
        return motion._Held(self.library.request(case), self.answer(case))

    def test_replan_refuses(self):
        """Null pointers, other controls and cycle times out of range leave the motion held as it was."""
        lib, request = self.library.lib, self.library.request(MOVE)
        held, before = self.held(), bytes(self.held())
        self.assertEqual(lib.motion_replan(None, 1, 1e-3, request), 1)
        self.assertEqual(lib.motion_replan(held, 1, 1e-3, None), 1)
        other = self.library.request(MOVE)
        other.control = 2
        for now, cycle in ((other, 1e-3), (request, NAN), (request, 0.), (request, 1001.), (request, INF)):
            self.assertEqual(lib.motion_replan(held, 1, cycle, now), 1)
        self.assertEqual(bytes(held), before)
        held.input.control = 2
        before = bytes(held)
        self.assertEqual(lib.motion_replan(held, 1, 1e-3, request), 1)
        self.assertEqual(bytes(held), before)

    def test_replan_starts_from_nothing(self):
        """A zeroed struct, as the header starts with, or any words that are no trajectory: the answer is motion_plan's."""
        lib, request = self.library.lib, self.library.request(MOVE)
        for held in (motion._Held(), motion._Held(request)):
            self.assertEqual(lib.motion_replan(held, 0, 1e-3, request), 0)
            self.assertEqual(bytes(held), bytes(self.held()))

    def test_after_a_fork(self):
        expected = bytes(self.answer())
        child = os.fork()
        if not child:
            os._exit(bytes(self.library.plan(MOVE)[1]) != expected)
        self.assertEqual(os.waitpid(child, 0)[1], 0)

    @unittest.skipUnless(sys.platform == "linux", "needs glibc's fesetround")
    def test_other_rounding_modes(self):
        """The proofs take round to nearest. Under another mode every input is refused for that, also one that is wrong itself, and
        nothing is written. Afterwards it gets its usual answer."""
        c = ctypes.CDLL(None)
        # The checks have numbers of their own, so that the requests do not depend on the answers.
        rng, checks = random.Random(505), random.Random(506)
        before = model.SEEN["rescued"]
        written = bytes(motion._Trajectory(model.MARK, model.MARK, (ctypes.c_uint64 * 13)(*[model.MARK]*13), model.MARK, model.MARK))
        for mode in (0x400, 0x800, 0xc00):
            for case in model.draw(rng, 200):
                with self.subTest(case, mode=mode):
                    c.fesetround(mode)
                    try:
                        code, raw, _ = self.library.plan(case)
                    finally:
                        c.fesetround(0)
                    self.assertEqual((code, bytes(raw)), (9, written))
                    model.check_case(self.library, case, checks)
        model.few_rescued(model.SEEN["rescued"] - before, 600)

    @unittest.expectedFailure
    def test_a_call_that_gets_no_memory_returns(self):
        """A thread's first call maps a stack of 8 MiB. Where that is refused, the process dies of SIGTRAP: the
        header has no code for it."""
        run = python("""import motion, resource
motion._refuse_other_controller = lambda library: 0  # it would be the first call
motion._library = motion._load()
size = int(open('/proc/self/statm').read().split()[0])*4096 + 2**20
resource.setrlimit(resource.RLIMIT_AS, (size, size))
try:
    motion.plan((0, 0, 0), (1, 0, 0), 1, 1)
except motion.Error:
    pass
""")
        self.assertEqual(run.returncode, 0)


@unittest.skipUnless(shutil.which("gcc") and shutil.which("g++"), "needs gcc and g++")
class Header(unittest.TestCase):
    def build(self, work, source, *options):
        path = Path(work)/"program.c"
        path.write_text(source)
        subprocess.run([*options, "-Wall", "-Wextra", "-pedantic", "-Werror", f"-I{ROOT/'include'}", str(path),
                        "-o", f"{work}/program", str(FOUND), f"-Wl,-rpath,{Path(FOUND).resolve().parent}"], check=True)
        return subprocess.run([f"{work}/program"], capture_output=True, text=True, timeout=60)

    def test_every_standard_and_the_layout(self):
        # Every ctypes copy of a struct, and every struct of the headers has one. motion_input is _Input, and these have other names:
        names = {"JointsHead": "controller._Head", "JointHeld": "controller._Held", "JointPlace": "controller._Place",
                 "JointsFlags": "joints_controller._Flags", "JointsSettings": "_Settings", "PhaseList": "queries._Phases"}
        names = {f"motion.{python}": c for c, python in names.items()}
        kinds = {}
        for module in (motion, motion.controller, motion.joints_controller, motion.queries):
            for kind in vars(module).values():
                if isinstance(kind, type) and issubclass(kind, ctypes.Structure) and kind.__module__ == module.__name__ and kind is not motion._Main:
                    name = names.get(f"{kind.__module__}.{kind.__name__}", kind.__name__.strip("_"))
                    kinds["motion" + re.sub("([A-Z])", r"_\1", name).lower()] = kind
        headers = "".join(path.read_text() for path in (ROOT/"include").glob("*.h"))
        self.assertEqual(sorted(kinds), sorted(re.findall(r"^\} (\w+);", headers, re.M)))
        # The fields too: padding can hide one that is left out.
        for body, c in re.findall(r"struct \{([^{}]*)\} (\w+);", re.sub(r"/\*.*?\*/", "", headers, flags=re.S)):
            self.assertEqual([name for name, _ in kinds[c]._fields_], re.findall(r"(\w+)\s*(?:\[[^\]]*\])?\s*[,;]", body), c)
        want, lines = [], []
        for c, kind in kinds.items():
            want += [ctypes.sizeof(kind), *(getattr(kind, name).offset for name, _ in kind._fields_)]
            lines += [f"N(sizeof({c}))", *(f"N(offsetof({c}, {name}))" for name, _ in kind._fields_)]
        layout = LAYOUT.replace("LAYOUTS", "\n".join(f'    printf("%lu ", {line});' for line in lines))
        for command in (*(("gcc", f"-std={s}") for s in ("c89", "gnu89", "iso9899:199409", "c99", "c11", "c17")),
                        ("gcc", "-std=c89", "-DOTHER_COMPILER"),
                        *(("g++", f"-std={s}", "-x", "c++") for s in ("c++98", "c++11", "c++17", "c++20"))):
            with self.subTest(command), tempfile.TemporaryDirectory() as work:
                path = Path(work)/"layout.c"
                path.write_text(layout)
                subprocess.run([*command, "-Wall", "-Wextra", "-pedantic", "-Werror", f"-I{ROOT/'include'}", str(path),
                                "-o", f"{work}/layout"], check=True)
                run = subprocess.run([f"{work}/layout"], capture_output=True, text=True)
                self.assertEqual((run.returncode, [*map(int, run.stdout.split())]), (0, want))

    def test_a_thread_with_the_smallest_stack(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(self.build(work, SMALL_STACK, "gcc", "-D_GNU_SOURCE", "-pthread").returncode, 0)


class FloatSettings(unittest.TestCase):
    """The library under another rounding mode. tests/interfaces/float_settings.c has every function under every setting."""

    def test_the_c_test_has_every_function(self):
        tested = re.findall(r"^    T\((motion_\w+),", (ROOT/"tests"/"interfaces"/"float_settings.c").read_text(), re.M)
        headers = "".join(path.read_text() for path in sorted((ROOT/"include").glob("*.h")))
        self.assertEqual(sorted(tested), sorted(re.findall(r"^uint32_t (motion_\w+)\(", headers, re.M)))
        self.assertGreater(len(tested), 30)

    def refused(self, calls, mode):
        """Each call raises FloatSettings under the rounding mode, names no joint and leaves the mode as it is."""
        libm = ctypes.CDLL("libm.so.6")
        for i, call in enumerate(calls):
            with self.subTest(mode=hex(mode), call=i, line=call.__code__.co_firstlineno):
                error = None
                self.assertEqual(libm.fesetround(mode), 0)
                try:
                    call()
                except motion.Error as caught:
                    error = caught
                finally:
                    kept = libm.fegetround()
                    libm.fesetround(0)
                self.assertEqual((type(error), error and error.joint, kept), (motion.FloatSettings, None, mode))

    MODES = 0x400, 0x800, 0xc00  # FE_DOWNWARD, FE_UPWARD, FE_TOWARDZERO on x86-64
    ok = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=1, j_max=1)
    rest = dict(start=[0, 0], target=[1, 2], v_max=[1, 1], a_max=[1, 1], j_max=[1, 1])

    @staticmethod
    def questions(move):
        """Everything that a trajectory can be asked."""
        return [lambda: move.duration, lambda: move.recovery, lambda: move.sample(.1), lambda: move.jerk(.1), lambda: move.extrema(),
                lambda: move.first_time_at(.5), lambda: move.first_time_at_speed(.5), lambda: move.phases()]

    def test_every_call_from_python_says_so(self):
        ok, rest = self.ok, self.rest
        joints = [motion.Joint(**ok), motion.Joint(**{**ok, "target": (.5, 0, 0)})]
        moving = [motion.Joint(**{**ok, "current": (0, .5, 0)}), motion.Joint(**{**ok, "target": (.5, .1, 0)})]
        move, plan, group = motion.plan(**ok), motion.plan_joints(joints), motion.plan_joints(moving)
        self.assertIsInstance(group[0], motion.GroupTrajectory)
        one, several, braking, all_braking = motion.Controller(.001), motion.JointController(.001), motion.Controller(.001), motion.JointController(.001)
        for controller in (one, braking):
            controller.update(**ok)
        for controller in (several, all_braking):
            controller.update(joints)
        braking.stop(1, 1, 1)
        all_braking.stop([(1, 1, 1)] * 2)
        special = {**rest, "v_max": [math.inf, 1]}, {**rest, "a_max": [1, 0], "target": [1, 0]}
        calls = [*self.questions(move), *self.questions(plan[0]), *self.questions(group[0]),
                 lambda: motion.plan(**ok), lambda: motion.check(**ok), lambda: motion.stop((0, .5, 0), 1, 1, 1),
                 lambda: motion.replan(move, 0, .001, **ok),
                 lambda: motion.plan_axes(**rest), lambda: motion.check_axes(**rest), lambda: motion.shortest_times(**rest),
                 *(call for case in special for call in (lambda case=case: motion.plan_axes(**case), lambda case=case: motion.check_axes(**case),
                                                         lambda case=case: motion.shortest_times(**case))),
                 lambda: motion.plan_axes(**{**rest, "start": [(0, .1, 0), 0]}),
                 lambda: motion.plan_joints(joints), lambda: motion.plan_joints(moving, min_duration=3, cycle=.001),
                 lambda: motion.span(plan), lambda: motion.span([move]),
                 lambda: motion.Controller(.001), lambda: one.update(**ok), lambda: one.update(min_duration=9, **ok), lambda: one.stop(1, 1, 1),
                 lambda: one.set_cycle(.002), lambda: braking.update(None, None, None, None), lambda: braking.release(),
                 lambda: motion.JointController(.001), lambda: several.update(joints), lambda: several.stop([(1, 1, 1)] * 2),
                 lambda: several.set_cycle(.002), lambda: all_braking.update(None), lambda: all_braking.release()]
        controllers = one, several, braking, all_braking
        before = [bytes(controller._raw) for controller in controllers]
        for mode in self.MODES:
            self.refused(calls, mode)
        self.assertEqual([bytes(controller._raw) for controller in controllers], before)
        for call in calls:
            call()
        self.assertNotIn(2, (braking._raw.head.mode, all_braking._raw.mode))  # released, so the refused releases had something to do

    def test_the_settings_come_before_wrong_arguments(self):
        """Also before those that the wrapper refuses without the library, and a motion with a way back, which the questions refuse."""
        ok, rest = self.ok, self.rest
        joints, move = [motion.Joint(**ok)], motion.plan(**ok)
        back = motion.plan((0, 2, 0), (1, 0, 0), 1, 1, 1)
        group = motion.plan_joints([motion.Joint((0, 2, 0), (1, 0, 0), 1, 1, 1), motion.Joint((0, 0, 0), (.5, .1, 0), 1, 1, 1)])[0]
        self.assertIsInstance(group, motion.GroupTrajectory)
        self.assertGreater(min(back.recovery, group.recovery), 0)
        one, several = motion.Controller(.001), motion.JointController(.001)
        one.update(**ok)
        several.update(joints)
        calls = [*self.questions(back)[4:], *self.questions(group)[4:], lambda: move.sample(-1), lambda: move.sample("1"),
                 lambda: move.first_time_at(math.nan), lambda: move.first_time_at(None),
                 lambda: motion.plan(**{**ok, "v_max": -1}), lambda: motion.plan(**{**ok, "current": (1, 2)}), lambda: motion.plan(control="speed", **ok),
                 lambda: motion.check(**{**ok, "a_max": None}), lambda: motion.stop((0, .5, 0), 1, "1", 1),
                 lambda: motion.replan(None, 0, .001, **ok), lambda: motion.replan(move, -1, .001, **ok),
                 lambda: motion.plan_axes([], [], [], [], []), lambda: motion.plan_axes(**{**rest, "start": [0]}), lambda: motion.plan_axes(line=1, **rest),
                 lambda: motion.check_axes(**{**rest, "v_max": 1}), lambda: motion.shortest_times(**{**rest, "start": [0, "0"]}),
                 lambda: motion.plan_joints([]), lambda: motion.plan_joints(None), lambda: motion.plan_joints(5),
                 lambda: motion.plan_joints(joints, min_duration=-1), lambda: motion.plan_joints(joints, cycle=0), lambda: motion.plan_joints([1]),
                 lambda: motion.plan_joints([joints[0]._replace(mode="none")]), lambda: motion.plan_joints([joints[0]._replace(current=1)]),
                 lambda: motion.span([]), lambda: motion.span(None), lambda: motion.span([1]),
                 lambda: motion.Controller(-1), lambda: motion.Controller("1"), lambda: one.update(min_duration=-1, **ok), lambda: one.update(whole_cycles=1, **ok),
                 lambda: one.stop(1, None, 1), lambda: one.set_cycle(None),
                 lambda: motion.JointController(None), lambda: several.update([]), lambda: several.update(joints, min_duration=-1),
                 lambda: several.stop([]), lambda: several.stop([1]), lambda: several.stop([(1, None, 1)]), lambda: several.set_cycle(-1)]
        for mode in self.MODES:
            self.refused(calls, mode)
        for i, call in enumerate(calls):  # under the default settings each is refused as before
            with self.subTest(call=i, line=call.__code__.co_firstlineno), self.assertRaises(motion.InvalidInput):
                call()


class WhichErrorOfAList(unittest.TestCase):
    """The order of the errors that chapters 5 and 6 of spec/motion.md give, in the C calls for several joints."""
    INVALID, NOWHERE = 1, 2**32 - 1

    def answers(self, modes, least, cycle, speeds=(0, 0)):
        """The status and the place from the loop, and from the plan, whose `cycle` can be any."""
        module, call = motion.joints_controller, motion._function
        joints = motion._requests([motion.Joint((0, v, 0), (10, 0, 0), 1, 2, 10, mode="line") for v in speeds])
        for joint, mode in zip(joints, modes):
            joint.mode = joint.mode if mode is None else mode
        settings, place, answers = motion._Settings(least, cycle), ctypes.c_uint32(), []
        head, places = module._controller(2, .001)
        code = call("motion_joints_controller_update")(ctypes.byref(head), places, 2, joints, 2, ctypes.byref(settings), (module._Output * 2)(), 2,
                                                       ctypes.byref(module._Flags()), ctypes.byref(place))
        answers.append((code, place.value))
        code = call("motion_plan_joints")(joints, 2, ctypes.byref(settings), (motion._Move * 2)(), 2, None, ctypes.byref(place))
        return *answers, (code, place.value)

    def test_a_mode_that_does_not_exist_comes_before_the_minimum(self):
        for least in 0, -1, math.nan, math.inf:
            for modes, first in ((9, None), 0), ((None, 9), 1), ((9, 8), 0):
                with self.subTest(least=least, modes=modes):
                    self.assertEqual(self.answers(modes, least, 0), ((self.INVALID, first),) * 2)

    def test_the_cycle_of_the_loop_comes_before_the_mode(self):
        loop, plan = self.answers((9, None), 0, .002)
        self.assertEqual((loop, plan), ((self.INVALID, self.NOWHERE), (self.INVALID, 0)))

    def test_the_minimum_comes_before_what_the_planner_says(self):
        """These joints cannot go together on a line, and with a minimum that is none nobody asks."""
        self.assertEqual(self.answers((None, None), 0, 0, (1, 0))[0], (self.no_line(), 1))
        for least in -1, math.nan, math.inf:
            with self.subTest(least=least):
                self.assertEqual(self.answers((None, None), least, 0, (1, 0))[0], (self.INVALID, self.NOWHERE))

    def no_line(self):
        return int(re.search(r"#define MOTION_NO_LINE (\d+)", (ROOT/"include"/"motion.h").read_text()).group(1))


class StopDuringAnUpdate(unittest.TestCase):
    """A stop that succeeds while an `update` runs: that update and every later one brake, whatever the list of joints is."""
    LIMITS = 1, 2, 10

    def moving(self):
        """A controller with two joints on the way to 10 m at 1 m/s, and a copy that was stopped there without a race."""
        controller = motion.JointController(.001)
        joints = [motion.Joint((0, 0, 0), (10, 0, 0), *self.LIMITS)] * 2
        for _ in range(1500):
            joints = [joint._replace(current=one.state) for joint, one in zip(joints, controller.update(joints).joints)]
        self.assertGreater(joints[0].current.v, .99)
        stopped = copy.copy(controller)
        self.stop(stopped)
        return controller, joints, stopped

    def stop(self, controller):
        controller.stop([self.LIMITS] * 2)

    def from_a_thread(self, controller):
        thread = threading.Thread(target=self.stop, args=(controller,))
        thread.start()
        thread.join(10)
        self.assertFalse(thread.is_alive())

    def lists(self, joints):
        """The next list with as many joints as before, with one more and with one less."""
        return joints, joints + joints[:1], joints[:1]

    def brakes(self, controller, stopped, joints, first):
        """`first` is what the update with the stop in it gave: from there on all is as after a stop without a race."""
        same = [stopped.update(None) for _ in range(1000)]
        for i, wanted in enumerate(same):
            self.assertEqual(controller.update(joints) if i else first, wanted, f"cycle {i}")
        self.assertTrue(same[-1].finished)
        self.assertEqual([one.state.v for one in same[-1].joints], [0, 0])

    def test_while_the_joints_are_read(self):
        for stop in self.stop, self.from_a_thread:
            for i in range(3):
                controller, joints, stopped = self.moving()
                joints = self.lists(joints)[i]

                def sensor():
                    yield from joints
                    stop(controller)
                with self.subTest(stop=stop.__name__, joints=len(joints)):
                    self.brakes(controller, stopped, joints, controller.update(sensor()))

    def test_between_the_last_look_and_the_lock(self):
        for i in range(3):
            controller, joints, stopped = self.moving()
            joints, lock, stop = self.lists(joints)[i], controller._lock, self.from_a_thread

            class Late:  # the other thread gets the lock first
                def __enter__(self):
                    controller._lock = lock
                    stop(controller)
                    lock.acquire()

                def __exit__(self, *_):
                    lock.release()
            controller._lock = Late()
            with self.subTest(joints=len(joints)):
                self.brakes(controller, stopped, joints, controller.update(joints))

    def test_from_a_signal_handler_while_a_larger_controller_is_made(self):
        """The handler runs in the thread of the update, which its own lock lets in."""
        controller, joints, stopped = self.moving()
        joints, make, module = joints + joints[:1], motion.joints_controller._controller, motion.joints_controller

        def interrupted(*arguments):
            made = make(*arguments)
            signal.raise_signal(signal.SIGUSR1)
            return made
        before = signal.signal(signal.SIGUSR1, lambda *_: self.stop(controller))
        self.addCleanup(signal.signal, signal.SIGUSR1, before)
        with mock.patch.object(module, "_controller", interrupted):
            first = controller.update(joints)
        self.brakes(controller, stopped, joints, first)

    def test_from_a_signal_handler_before_any_instruction(self):
        """A trace gives the signal before each instruction of `update` in turn. Whatever the moment, a stop that succeeds is kept."""
        moving, joints, _ = self.moving()
        code = motion.JointController.update.__code__
        sys._getframe().f_trace_opcodes = True  # Python 3.12 gives no such event unless a frame asks before `settrace`
        for next_joints in *self.lists(joints), self.off_the_line():
            place, kept = 0, 0
            while True:
                controller, seen, succeeded = copy.copy(moving), 0, []

                def handler(*_):
                    try:
                        self.stop(controller)
                    except motion.InvalidInput:
                        return  # told: the longer or shorter list is in use by now
                    succeeded.append(True)

                def trace(frame, event, _):
                    nonlocal seen
                    if frame.f_code is not code:
                        return None
                    frame.f_trace_opcodes = True
                    if event == "opcode":
                        if seen == place:
                            signal.raise_signal(signal.SIGUSR1)
                        seen += 1
                    return trace
                before, outer = signal.signal(signal.SIGUSR1, handler), sys.gettrace()
                try:
                    sys.settrace(trace)
                    controller.update(next_joints)
                except motion.NoLine:
                    self.assertEqual(len(next_joints), 3)
                finally:
                    sys.settrace(outer)
                    signal.signal(signal.SIGUSR1, before)
                if seen <= place:  # every instruction has had its turn
                    break
                with self.subTest(joints=len(next_joints), instruction=place):
                    if succeeded:
                        kept += 1
                        self.assertEqual(head_of(controller._raw).mode, 2)
                        states = [controller.update(None).joints[0].state for _ in range(3)]
                        self.assertLess(states[2].v, states[0].v)
                place += 1
            self.assertGreater(kept, 50)

    def off_the_line(self):
        """One joint more, and a request that the library refuses with NoLine."""
        return [motion.Joint((0, speed, 0), (10, 0, 0), *self.LIMITS, mode="line") for speed in (1, 0, 0)]

    def test_from_a_signal_handler_just_before_the_library_is_called(self):
        """Then this update brakes, also if the library refuses what it was asked before."""
        module, named = motion.joints_controller, motion.joints_controller._named
        for i in range(4):
            controller, joints, stopped = self.moving()
            joints, calls = (*self.lists(joints), self.off_the_line())[i], []

            def interrupted(name, *arguments):
                if name == "motion_joints_controller_update" and not calls:
                    calls.append(name)
                    signal.raise_signal(signal.SIGUSR1)
                return named(name, *arguments)
            before = signal.signal(signal.SIGUSR1, lambda *_: self.stop(controller))
            self.addCleanup(signal.signal, signal.SIGUSR1, before)
            with self.subTest(joints=i):
                with mock.patch.object(module, "_named", interrupted):
                    first = controller.update(joints)
                self.brakes(controller, stopped, joints, first)
        with self.assertRaises(motion.NoLine):
            self.moving()[0].update(self.off_the_line())

    def test_an_exception_while_the_joints_are_read(self):
        for error in RuntimeError, KeyboardInterrupt:
            for i in range(3):
                controller, joints, stopped = self.moving()
                joints = self.lists(joints)[i]

                def sensor():
                    yield from joints
                    self.stop(controller)
                    raise error
                with self.subTest(error=error.__name__, joints=len(joints)):
                    if error is RuntimeError:
                        first = controller.update(sensor())
                    else:  # what ends the program is not held back, and the next update brakes
                        with self.assertRaises(error):
                            controller.update(sensor())
                        first = controller.update(joints)
                    self.brakes(controller, stopped, joints, first)

    def test_a_cycle_time_that_is_slow_to_read_holds_up_no_stop(self):
        test = self

        class Slow:
            def __init__(self, stop):
                self.stop = stop

            def __float__(self):
                thread = threading.Thread(target=self.stop)
                thread.start()
                thread.join(2)
                self.held_up = thread.is_alive()
                return .002
        one = motion.Controller(.001)
        one.update((0, 0, 0), (1, 0, 0), *self.LIMITS)
        several = self.moving()[0]
        for controller, stop in (one, lambda: one.stop(*test.LIMITS)), (several, lambda: test.stop(several)):
            with self.subTest(controller=type(controller).__name__):
                slow = Slow(stop)
                controller.set_cycle(slow)
                self.assertFalse(slow.held_up)
                self.assertEqual((head_of(controller._raw).mode, head_of(controller._raw).cycle), (2, .002))

    def test_a_cycle_time_whose_reading_adds_a_joint_counts_for_the_larger_controller(self):
        controller, joints, _ = self.moving()

        class Adds:
            def __float__(self):
                controller.update(joints + joints[:1])
                return .002
        controller.set_cycle(Adds())
        self.assertEqual((controller._raw.size, controller._raw.cycle), (3, .002))


def integrate_jerk(move, x, v, a):
    """The end before the continuation. A sample at the end already holds the target."""
    for phase in move.phases():
        t, j = Fraction(phase.length), Fraction(phase.jerk)
        x += v*t + a*t*t/2 + j*t**3/6
        v += a*t + j*t*t/2
        a += j*t
    return x, v, a


class Wrapper(unittest.TestCase):
    ok = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=1, j_max=1)

    def plan(self, **changes):
        return motion.plan(**{**self.ok, **changes})

    def test_a_state_has_three_values(self):
        """A short tuple is refused, not filled with zeros."""
        for name in ("current", "target"):
            for state in ((), (1,), (1, 0), [1, 0], (1, 0, 0, 0)):
                with self.subTest(name, state=state), self.assertRaisesRegex(motion.InvalidInput, f"^{name} is"):
                    self.plan(**{name: state})
        for state in ([1, 0, 0], motion.State(1, 0, 0), iter((1, 0, 0)), (Decimal(1), False, 0.0)):
            self.assertEqual(self.plan(target=state).duration, self.plan().duration)

    def test_limits_for_each_direction(self):
        even = self.plan()
        for same in (dict(v_min=-1), dict(a_min=-1), dict(v_min=-1.0, a_min=-1.0), dict(v_min=None)):
            self.assertEqual(bytes(self.plan(**same)._raw), bytes(even._raw))
        sided = self.plan(a_min=-0.5)
        self.assertGreater(sided.duration, even.duration)
        goal = {name: value for name, value in self.ok.items() if name != "current"}
        kept = [motion.replan(sided, k, 0.01, sided.sample(k * 0.01), **goal, a_min=-0.5) is sided for k in range(1, 100)]
        self.assertIn(True, kept)                                 # not always: a rounding error can make a new plan shorter
        self.assertIsNot(motion.replan(sided, 1, 0.01, sided.sample(0.01), **goal), sided)
        for changes, why in ((dict(v_min=0), "v_min is a negative number"), (dict(a_min=0), "a_min is a negative number"), (dict(v_min="x"), "v_min is"),
                             (dict(v_min=0.5), r"v_min not in \(-1e9, -1e-6\]: 0\.5$"), (dict(a_min=-1e10), "a_min not in"), (dict(a_min=-0.5, j_max=INF), "jerk limit"),
                             (dict(v_min=-0.5, target=(1, -0.6, 0)), "target velocity is past")):
            with self.subTest(changes), self.assertRaisesRegex(motion.InvalidInput, why):
                self.plan(**changes)
        self.assertEqual(motion.check(**self.ok, a_min=2).value, 2)
        one, other = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1, a_min=-0.5), motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        for mode in ("time", "line"):
            group = motion.plan_joints([other._replace(mode=mode), one._replace(mode=mode)])
            self.assertEqual(group[0].duration, group[1].duration)
            self.assertGreaterEqual(min(group[1].sample(group[1].duration * k / 99).a for k in range(100)), -0.5 * (1 + 4e-12))
            self.assertEqual(motion.plan_joints([other._replace(mode=mode), one._replace(mode=mode)], min_duration=9)[1].duration, 9)
        returning = one._replace(current=(0, 0, -0.6))
        self.assertEqual(motion.plan_joints([other, returning])[1].recovery, 0.6 - 0.5)
        with self.assertRaises(motion.InvalidInput) as caught:    # the setting is wrong, and no joint
            motion.JointController(0.01).update([other, one], min_duration=-1)
        self.assertIsNone(caught.exception.joint)
        controller = motion.Controller(0.01)
        controller.update(**self.ok, a_min=-0.5, whole_cycles=True, min_duration=3)
        state = controller.update(**self.ok, a_min=-0.5).state
        controller.stop(1, 1, 1, a_min=-0.5)
        while not controller.update(state, None, None, None).finished:
            pass
        self.assertEqual(motion.stop((0, 0.5, 0), 1, 1, 1, v_min=-1, a_min=-0.5).sample(100)[1:], (0, 0))
        with self.assertRaisesRegex(motion.InvalidInput, "no state was commanded yet"):
            motion.Controller(0.01).stop(1, 1, 1, a_min=-0.5)
        with self.assertRaisesRegex(motion.InvalidInput, "no state was commanded yet"):
            motion.JointController(0.01).stop([(1, 1, 1, None, -0.5)])
        self.assertEqual(motion.stop((0, 0, -0.6), 1, 1, 1, a_min=-0.5).recovery, 0.6 - 0.5)
        for zero in (0, 0.0, -0.0):
            still = dict(current=(0, 0, 0), target=(0, 0, 0), v_max=0, a_max=1, j_max=1)
            self.assertEqual(bytes(motion.plan(**still, v_min=zero)._raw), bytes(motion.plan(**still)._raw))

    def test_position_returns_between_signed_limits(self):
        limits = dict(v_max=2, v_min=-1, a_max=2, a_min=-1, j_max=2)
        joints = []
        for v, a, seconds, end in ((3, 0, 1.25, (2, -1)), (-2, 0, 1, (-1, 2)), (1.5, 2, 1.75, (2, -1)),
                                   (0, -3, 2.625, (-1, 2)), (0, 3, 2, (2, -1)), (-1, -1, 1, (-1, 1))):
            ask = dict(current=(0, v, a), target=(0, 0, 0), **limits)
            joints.append(motion.Joint(**ask))
            self.assertIsNotNone(motion.check(**ask))
            m = motion.plan(**ask)
            self.assertEqual(m.recovery, seconds)
            self.assertEqual(m.sample(seconds)[1:], end)
            self.assertEqual(m.sample(m.duration), (0, 0, 0))
            loop = motion.Controller(0.125)
            for k in range(1, int(seconds * 8) + 2):
                out = loop.update(**ask)
                self.assertEqual(out.state, m.sample(k / 8))
                ask["current"] = out.state
        group = motion.plan_joints(joints[:2], cycle=0.125)
        self.assertEqual([(m.recovery, m.duration) for m in group], [(1.25, 9.75), (1, 9.75)])
        loop = motion.JointController(0.125)
        now = joints[:2]
        for k in range(1, 79):
            outputs = loop.update(now, whole_cycles=True).joints
            self.assertEqual([o.state for o in outputs], [m.sample(k / 8) for m in group])
            now = [one._replace(current=o.state) for one, o in zip(now, outputs)]
        self.assertTrue(all(o.finished for o in outputs))
        line = joints[0]._replace(mode="line")
        self.assertEqual(motion.plan_joints([line])[0].recovery, 1.25)
        with self.assertRaises(motion.NoLine) as refused:
            motion.plan_joints([line] * 2)
        self.assertEqual(refused.exception.joint, 0)

    def test_new_lower_speed_limit_starts_a_return(self):
        ask = dict(current=(0, -2, 0), target=(-10, 0, 0), v_min=-2, v_max=2, a_min=-1, a_max=2, j_max=2)
        held = motion.plan(**ask)
        cycle = 0.125
        now = held.sample(cycle)
        changed = dict(ask, current=now, v_min=-1)
        fresh = motion.replan(held, 1, cycle, **changed)
        self.assertEqual(fresh.recovery, 1)
        self.assertEqual(fresh.sample(1)[1:], (-1, 2))
        self.assertEqual(bytes(fresh._raw), bytes(motion.plan(**changed)._raw))
        # A controller that ignores v_min keeps cruising at the forbidden speed.
        self.assertEqual(held.sample(2 * cycle)[1:], (-2, 0))
        wanted = fresh.sample(cycle)
        self.assertEqual(wanted[1:], (-1.984375, 0.25))
        single, pair = motion.Controller(cycle), motion.JointController(cycle)
        self.assertEqual(single.update(**ask).state, now)
        self.assertEqual([o.state for o in pair.update([motion.Joint(**ask)] * 2).joints], [now, now])
        for out in [single.update(**changed), *pair.update([motion.Joint(**changed)] * 2).joints]:
            self.assertTrue(out.new_calculation)
            self.assertEqual(out.state, wanted)

    def test_rounding_against_each_speed_limit(self):
        for sign, hi, lo in ((1, 1e-6, -9), (-1, 9, -1e-6)):
            limits = dict(target=(0, 0, 0), v_max=hi, v_min=lo, a_max=1, j_max=1e6)
            self.assertEqual(motion.plan((0, 0, sign * 100), **limits).recovery, 0.0050995)
            with self.assertRaisesRegex(motion.InvalidInput, "too far for a way back") as refused:
                motion.plan((0, 0, sign * 2600), **limits)
            self.assertNotIn("speed range", str(refused.exception))

    def test_why_a_directional_return_was_refused(self):
        with self.assertRaises(motion.InvalidInput) as refused:
            motion.plan((0, 3, 0), (0, -0.5, 2), 2, 2, 2, v_min=-1, a_min=-1)
        self.assertEqual(refused.exception.reason.rule, 20)
        self.assertNotIn("speed range", str(refused.exception))
        with self.assertRaisesRegex(motion.InvalidInput, "too far for a way back"):
            motion.stop((0, 0, 10000), 2, 1e-6, 1e6, a_min=-1)

    def test_speed_range_of_the_joint_that_needs_a_return(self):
        velocity = dict(current=(0, 0, 3), target=(0, 0, 0), v_max=1, a_max=2, j_max=1, a_min=-1, control="velocity")
        position = dict(velocity, control="position", current=(0, 2, 0), v_min=-0.5)
        held = motion.plan(**velocity)
        planned = motion.plan(**position)
        self.assertEqual(planned.recovery, 1.5)
        self.assertEqual(bytes(motion.replan(held, 1, 0.125, **position)._raw), bytes(planned._raw))
        group = motion.plan_joints([motion.Joint(**velocity), motion.Joint(**position)])
        self.assertEqual([m.recovery for m in group], [1, 1.5])
        self.assertEqual(group[0].duration, group[1].duration)

        far = dict(position, current=(0, 0, 3500), v_min=-2e-6, v_max=1e-6, a_min=-1e4, a_max=1e4, j_max=1e6)
        with self.assertRaisesRegex(motion.InvalidInput, "too far for a way back") as refused:
            motion.replan(held, 1, 0.125, **far)
        self.assertIsNone(refused.exception.reason)
        self.assertEqual(motion.check(**far).rule, 19)
        with self.assertRaisesRegex(motion.InvalidInput, "^joint 1: .*too far for a way back") as refused:
            motion.plan_joints([motion.Joint(**velocity), motion.Joint(**far)])
        self.assertEqual(refused.exception.joint, 1)
        bad = dict(position, target=(0, 3, 0))
        with self.assertRaises(motion.InvalidInput) as refused:
            motion.plan_joints([motion.Joint(**velocity), motion.Joint(**bad)])
        self.assertEqual(refused.exception.reason, motion.check(**bad)._replace(joint=1))

    def test_signed_ramp_cap_and_stop(self):
        for sign in (-1, 1):
            limits = dict(v_min=-0.5, v_max=1.5, a_min=-7, a_max=5, j_max=1)
            speed = limits["v_max" if sign == 1 else "v_min"]
            ask = dict(current=(0, speed + sign * 4, 0), target=(0, 0, 0), **limits)
            path = motion.plan(**ask)
            self.assertEqual(path.recovery, 3)
            held = motion.plan(**dict(ask, current=(0, 0, 0)))
            self.assertEqual(bytes(motion.replan(held, 1, 0.125, **ask)._raw), bytes(path._raw))
            self.assertEqual(path.sample(3)[1:], (speed, -2 * sign))
            self.assertEqual(path.sample(2)[1:], (speed + 2 * sign, -2 * sign))
            joint = motion.Joint(**ask)
            group = motion.plan_joints([joint, joint], cycle=0.125)
            self.assertEqual([m.recovery for m in group], [3, 3])
            loop, pair = motion.Controller(0.125), motion.JointController(0.125)
            for k in range(1, 26):
                now = loop.update(**ask).state
                self.assertEqual(now, path.sample(k / 8))
                outputs = pair.update([joint, joint], whole_cycles=True).joints
                self.assertEqual([o.state for o in outputs], [m.sample(k / 8) for m in group])
                ask["current"] = now
                joint = joint._replace(current=outputs[0].state)
            # A stop takes away just the acceleration excess under the given limits.
            state = (0, 0, 6 if sign == 1 else -8)
            self.assertEqual(motion.stop(state, **limits).recovery, 1)
            self.assertEqual(motion.plan(state, (0, 0, 0), control="velocity", **limits).recovery, 1)

    def test_omitted_speed_limit_gives_the_full_range(self):
        ask = dict(current=(0, 2, 0), target=(0, 0, 0), v_max=1, a_max=1, a_min=-2, j_max=1)
        implicit = motion.plan(**ask)
        self.assertGreater(implicit.recovery, 0)
        self.assertEqual(bytes(implicit._raw), bytes(motion.plan(**ask, v_min=-1)._raw))

    def test_width_at_the_last_bit(self):
        limits = dict(v_max=1.5, v_min=-0.5, a_max=2, a_min=-1, j_max=1)
        ask = dict(current=(0, 2.5, 0), target=(0, 0, 0), **limits)
        m = motion.plan(**ask)
        self.assertEqual(m.recovery, 1.5)
        self.assertEqual(m.sample(1.5)[1:], (1.5, -1))
        for change in (dict(v_max=1.4999999999999998), dict(v_min=-0.49999999999999994), dict(a_min=-2.0000000000000004)):
            case = {**ask, **change}
            self.assertEqual(motion.check(**case).rule, 17)
            path = motion.plan(**case)
            self.assertEqual(path.sample(path.duration), (0, 0, 0))
            low = motion.plan(**dict(case, current=(0, -5, 0)))
            self.assertEqual(low.sample(low.recovery).a, 2 if "a_min" in change else math.nextafter(2, 0))
            if "a_min" in change:
                high = motion.plan(**dict(case, current=(0, 6, 0)))
                self.assertEqual(high.sample(high.recovery).a, -2)
            self.assertEqual(motion.plan(**{**ask, **change, "current": (0, 0, 0)}).recovery, 0)
        for start in ((0, 3, 0), (0, -2, 0), (0, 0, -3)):
            equal = dict(current=start, target=(0, 0, 0), v_max=0.5, a_max=2, j_max=1)
            self.assertEqual(bytes(motion.plan(**equal)._raw), bytes(motion.plan(**equal, v_min=-0.5, a_min=-2)._raw))

    def test_velocity_returns_to_the_limit_it_passed(self):
        limits = dict(v_max=5, a_max=2, a_min=-1, j_max=2)
        joints = []
        for start, end, seconds in ((-3, -1, 1), (3, 2, 0.5)):
            current = (0, 0, start)
            ask = dict(current=current, target=(0, 0, 0), control="velocity", **limits)
            joints.append(motion.Joint(**ask))
            self.assertIsNotNone(motion.check(**ask))
            planned = motion.plan(**ask)
            for path in (planned, motion.stop(current, **limits)):
                self.assertEqual(path.recovery, seconds)
                self.assertEqual(path.sample(seconds / 2).a, (start + end) / 2)
                self.assertEqual(path.sample(seconds).a, end)
                self.assertEqual(path.sample(path.duration)[1:], (0, 0))
            loop = motion.Controller(0.125)
            first = loop.update(**ask)
            self.assertEqual(first.state, planned.sample(0.125))
            loop.stop(**limits)
            self.assertEqual(loop.update(None, None, None, None).state, motion.stop(first.state, **limits).sample(0.125))
        group = motion.plan_joints(joints, cycle=0.125)
        self.assertEqual([path.recovery for path in group], [1, 0.5])
        self.assertEqual([path.duration for path in group], [4.25, 4.25])
        loop = motion.JointController(0.125)
        first = loop.update(joints, whole_cycles=True)
        self.assertEqual([o.state for o in first.joints], [m.sample(0.125) for m in group])
        loop.stop([(5, 2, 2, None, -1)] * 2)
        stops = [motion.stop(o.state, **limits) for o in first.joints]
        self.assertEqual([m.recovery for m in stops], [0.875, 0.375])
        self.assertEqual([o.state for o in loop.update(joints).joints], [m.sample(0.125) for m in stops])

    def test_return_to_the_larger_negative_limit(self):
        limits = dict(v_max=5, a_max=1, a_min=-2, j_max=2)
        current = (0, 0, -3)
        for m in (motion.plan(current, (0, 0, 0), control="velocity", **limits), motion.stop(current, **limits)):
            self.assertEqual(m.recovery, 0.5)
            self.assertEqual(m.sample(m.recovery).a, -2)
            self.assertEqual(m.sample(m.recovery).a, current[2] + limits["j_max"] * m.recovery)

    def test_a_limit_takes_nothing_of_the_other_direction(self):
        """A joint at rest keeps 1e-6 next to -9e8 also where another one starts past its limit, and a start past such a limit gets what it needs."""
        slow = motion.Joint((0., 0., 0.), (1e-4, 0., 0.), 1e-6, 1., 1., v_min=-9e8, a_min=-1.)
        for v, a in ((1 + 1e-7, 0.), (0.875 + 1e-8, 0.5)):
            past = motion.Joint((0., v, a), (50., 0., 0.), 1., 1., 1., v_min=-1e6, a_min=-1.)
            with self.subTest(v=v):
                kept = motion.plan_joints([slow, past])[0]
                self.assertLessEqual(max(kept.sample(kept.duration * i / 1000).v for i in range(1001)), 1e-6 * (1 + 1e-12))
        for v in (1.0005e-6, 1e-5, 8e-4):
            with self.subTest(v=v):
                past = motion.plan((0., v, 0.), (1e-3, 0., 0.), 1e-6, 1., 1., v_min=-9e8, a_min=-1.)
                self.assertLessEqual(max(past.sample(past.duration * i / 1000).v for i in range(1001)), v * (1 + 1e-12))

    def test_errors_say_what_is_wrong(self):
        with self.assertRaisesRegex(motion.InvalidInput, r"^v_max is not in .*: -1\.0$"):
            self.plan(v_max=-1)
        for error, why, changes in ((motion.NoMotion, "a limit is zero", dict(v_max=0)), (motion.Unbounded, "no shortest", dict(v_max=INF, a_max=INF, j_max=INF)),
                                    (motion.LimitRange, "1e9", dict(target=(1e15, 0, 0), v_max=INF, a_max=9e8, j_max=9e8))):
            with self.subTest(error), self.assertRaisesRegex(error, why):
                self.plan(**changes)
        with self.assertRaisesRegex(motion.TrajectoryDuration, "7000 s"):
            self.plan(v_max=1e-6)
        for control in ("Position", "velocty", "", 0, None):
            with self.subTest(control), self.assertRaisesRegex(motion.InvalidInput, "control is"):
                self.plan(control=control)
        with self.assertRaisesRegex(motion.InvalidInput, "^t is a finite time >= 0, not -1$"):
            self.plan().sample(-1)

    def test_joints_in_a_group_whose_limits_are_infinite_or_zero(self):
        """Inputs on which a refusal of a joint that can go on as it is, or another reason than the one, would be wrong."""
        one, state = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1), (0, 1, 0)
        seconds = motion.plan(*one[:5]).duration
        # Nothing limits how this speed changes, and it does not have to.
        moves = motion.plan_joints([motion.Joint(state, state, INF, INF, INF, "velocity"), one])
        self.assertEqual([m.sample(m.duration / 2).v for m in moves][0], 1)
        self.assertAlmostEqual(moves[0].duration, seconds, delta=1e-14)
        with self.assertRaises(motion.Unbounded) as refused:
            motion.plan_joints([motion.Joint(state, state, INF, INF, INF), one])
        self.assertEqual(refused.exception.joint, 0)
        # One takes 5 s and no other time, the other one can take them.
        cruise = motion.Joint((0, .25, 0), (1.25, .25, 0), 1, 0, 1)
        moves = motion.plan_joints([cruise, motion.Joint((0, 0, 0), (1, 0, 0), INF, 9e8, INF)])
        self.assertEqual([m.duration for m in moves], [5, 5])
        # What the docstring of plan_joints says: neither limit, and a limit of 0.
        moves = motion.plan_joints([one, motion.Joint((0, 0, 0), (1, 0, 0), 1, INF, INF)])
        self.assertEqual(moves[0].duration, moves[1].duration)
        self.assertAlmostEqual(moves[0].duration, seconds, delta=1e-14)
        # Alone it is there already; in a group its acceleration is too small. No rule of `plan` is broken.
        slow = motion.Joint((0, 0, 1e-7), (0, 0, 1e-7), 1, 1, 0)
        self.assertEqual(motion.plan(*slow[:5]).duration, 0)
        with self.assertRaises(motion.InvalidInput) as refused:
            motion.plan_joints([slow, one])
        self.assertEqual((refused.exception.joint, refused.exception.reason), (0, None))

    def test_a_target_in_motion_breaks_no_rule(self):
        self.assertIsNone(motion.check((0, 0, 0), (1, 1.5, 0), 2, 5, 10))

    def test_a_joint_that_needs_too_long_to_come_back_is_named(self):
        """Coming back to 1 m/s takes 10,000 s. That is the error, not the start outside the limits that `check` names."""
        slow = motion.Joint((0, 2, 0), (1, 0, 0), 1, .0001)
        self.assertIsNotNone(motion.check(*slow[:5]))
        with self.assertRaisesRegex(motion.TrajectoryDuration, "7000 s") as refused:
            motion.plan_joints([motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1), slow])
        self.assertEqual(refused.exception.joint, 1)

    def test_a_zero_limit_next_to_a_new_target(self):
        """Planned again from its rounded state, a joint with a zero limit can have no motion, and all go on with those that they have."""
        rise = motion.Joint((0, .25, .125), (2.8125, .875, .125), 1, 1, 0)
        other = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        moves = motion.plan_joints([rise, other])
        self.assertEqual([m.duration for m in moves], [5, 5])
        lost = 0
        for k in range(1, 500):
            here = [j._replace(current=tuple(m.sample(k*.01))) for j, m in zip((rise, other), moves)]
            try:
                motion.plan_joints([here[0], here[1]._replace(target=(1.1, 0, 0))])
            except (motion.NoMotion, motion.TrajectoryDuration) as error:
                lost += error.joint == 0
        self.assertGreater(lost, 400)
        # Two cruises of 5 s: from their rounded states their times are different binary64 numbers, so no one joint is named.
        slow, fast = motion.Joint((0, .25, 0), (1.25, .25, 0), 1, 0, 1), motion.Joint((0, .75, 0), (3.75, .75, 0), 1, 0, 1)
        moves = motion.plan_joints([slow, fast, other])
        self.assertEqual([m.duration for m in moves], [5]*3)
        apart = 0
        for k in range(1, 500):
            here = [j._replace(current=tuple(m.sample(k*.01))) for j, m in zip((slow, fast, other), moves)]
            try:
                motion.plan_joints([*here[:2], here[2]._replace(target=(1.1, 0, 0))])
            except motion.TrajectoryDuration as error:
                self.assertIsNone(error.joint)
                apart += 1
        self.assertGreater(apart, 100)

    def test_integers_beyond_binary64(self):
        """They used to raise OverflowError from `plan` and ctypes.ArgumentError from `sample`."""
        for changes in (dict(target=(10**400, 0, 0)), dict(current=(0, -10**400, 0)), dict(v_max=10**400)):
            with self.subTest(changes), self.assertRaises(motion.InvalidInput):
                self.plan(**changes)
        with self.assertRaises(motion.InvalidInput):
            self.plan().sample(10**400)
        # A number is rounded to binary64 as Python rounds it.
        self.assertEqual(self.plan(current=(2**53 + 1, 0, 0), target=(2**53, 0, 0)).duration, 0)

    def test_values_that_are_no_numbers(self):
        """They are invalid input, as the wrapper documents, for `plan` and for `sample`."""
        for x in (None, "1", 1j, (1, 2)):
            for changes in (dict(j_max=x), dict(v_max=x), dict(target=(1, x, 0))):
                with self.subTest(changes), self.assertRaises(motion.InvalidInput):
                    self.plan(**changes)
            with self.subTest(sample=x), self.assertRaises(motion.InvalidInput):
                self.plan().sample(x)

    def test_queries(self):
        moved = motion.plan((0, 0, 0), (1, 0, 0), 1, 4, 30)
        span = moved.extrema()
        self.assertEqual((span.least, span.least_at), (0, 0))
        self.assertAlmostEqual(span.greatest, 1)
        self.assertEqual(moved.first_time_at(0), 0)
        self.assertIsNone(moved.first_time_at(0, after=0.5))
        self.assertIsNone(moved.first_time_at(2))
        half = moved.first_time_at(0.5)
        self.assertAlmostEqual(moved.sample(half).p, 0.5)
        for wrong in (dict(position=NAN), dict(position=INF), dict(position=0, after=-1), dict(position=0, after=INF),
                      dict(position="far"), dict(position=0, after=None)):
            with self.subTest(wrong), self.assertRaises(motion.InvalidInput):
                moved.first_time_at(**wrong)

    def test_queries_about_a_speed(self):
        # Thrown up at 1 and pulled back to -1: it turns at 1 s.
        thrown = motion.plan((0, 1, 0), (0, -1, 0), 2, 1, control="velocity")
        self.assertEqual([thrown.first_time_at_speed(v) for v in (1, 0.5, 0, -1, 1.5)], [0, 0.5, 1, 2, None])
        self.assertIsNone(thrown.first_time_at_speed(1, after=0.5))
        with self.assertRaises(motion.InvalidInput):
            thrown.first_time_at_speed(NAN)

    def test_queries_about_a_joint_of_a_group(self):
        joints = [motion.Joint((0, 0.1, 0), (1, 0, 0), 1, 1, 1), motion.Joint((0, 0, 0), (0.1, 0, 0), 1, 1, 1)]
        plan = motion.plan_joints(joints)
        self.assertTrue(all(isinstance(moved, motion.GroupTrajectory) for moved in plan))
        for joint, moved in zip(joints, plan):
            span, target = moved.extrema(), joint.target[0]
            # The phases may end a rounding error off the target.
            self.assertEqual((span.least, span.least_at), (0, 0))
            self.assertAlmostEqual(span.greatest, target)
            self.assertIsNotNone(moved.first_time_at(target))
            self.assertAlmostEqual(moved.sample(moved.first_time_at(target / 2)).p, target / 2)
            self.assertAlmostEqual(moved.sample(moved.first_time_at_speed(0.05)).v, 0.05)
            self.assertIsNotNone(moved.first_time_at_speed(0, after=0.1))
            self.assertIsNone(moved.first_time_at(2))
            for wrong in (dict(position=NAN), dict(position=0, after=-1)):
                with self.subTest(wrong), self.assertRaises(motion.InvalidInput):
                    moved.first_time_at(**wrong)

    def test_the_acceleration_at_a_switch(self):
        # To 1 under an acceleration limit of 1 and no jerk limit: speeds up for 1 s, then brakes for 1 s.
        joint = motion.Joint((0, 0, 0), (1, 0, 0), 10, 1, math.inf)
        for moved in (motion.plan((0, 0, 0), (1, 0, 0), 10, 1, math.inf), *motion.plan_joints([joint, joint])):
            times = (0, 1 - 1e-12, 1 + 1e-12, 2 - 1e-12, 2 + 1e-12)
            self.assertEqual([moved.sample(t).a for t in times], [1, 1, -1, -1, 0])

    def test_a_peak_a_few_roundings_past_the_way(self):
        # In 2 s the joint gets to 1 at most. The target is past that by less than an answer may miss.
        joint = motion.Joint((0, 0, 0), (1.0000000000000093, 0, 0), 2, 1, math.inf)
        for cycle in (1e-3, 1.0):
            self.assertAlmostEqual(motion.plan_joints([joint], cycle=cycle)[0].duration, 2, delta=1e-12)

    def test_the_acceleration_at_a_switch_of_a_velocity(self):
        # To the speed 1 under an acceleration limit of 1 and no jerk limit: speeds up for 1 s.
        joint = motion.Joint((0, 0, 0), (0, 1, 0), 10, 1, math.inf, control="velocity")
        for moved in (motion.plan((0, 0, 0), (0, 1, 0), 10, 1, math.inf, "velocity"), *motion.plan_joints([joint, joint])):
            self.assertEqual([moved.sample(t).a for t in (0, math.nextafter(1, 0), 1)], [1, 1, 0])

    def test_the_acceleration_at_the_start_of_a_follower(self):
        # On a line with a joint that has a jerk limit, a joint without one has the acceleration of the line from the start.
        jerky = motion.Joint((0, 0, 1), (.1, 0, 0), 1, 2, 10, mode="line")
        jerkless = motion.Joint((0, 0, 5), (.2, 0, 0), 1, 2, math.inf, mode="line")
        moved = motion.plan_joints([jerkless, jerky])
        self.assertAlmostEqual(moved[0].sample(0).a, 2)
        self.assertAlmostEqual(moved[0].sample(0).a, moved[0].sample(math.ulp(0)).a)
        self.assertEqual(moved[1].sample(0).a, 1)
        # A follower with a jerk limit keeps its own, also 0 next to a reference that does not start with 0.
        for own in (0.0, -0.0, 1e-12):
            pair = [motion.Joint((0, 1, a), (1, 0, 0), 10, 10, 1e8, mode="line") for a in (1e-5, own)]
            self.assertEqual(motion.plan_joints(pair)[1].sample(0).a, own)

    def test_the_acceleration_at_the_start_of_a_follower_of_a_joint_without_a_jerk_limit(self):
        # The line then jumps in its acceleration for all, and a follower with a jerk limit still keeps its own.
        for control, ends, owns in (("velocity", ((0, 1.01, 1e-5),) * 3, (1e-5, 0, 1e-5)),
                                    ("position", ((1.5, 2, 1),) * 3, (1, 1.00001, 1))):
            joints = [motion.Joint((0, 1, own), end, 10, 10, jerk, control=control, mode="line")
                      for own, end, jerk in zip(owns, ends, (1e8, 1e8, 0))]
            moved = motion.plan_joints(joints)
            self.assertEqual([moved[0].sample(0).a, moved[1].sample(0).a], list(owns[:2]))

    def test_cap_with_a_directional_return(self):
        def joint(speed):
            return motion.Joint((0, 0, 2), (0, speed, 0), 10000, 1, 1, a_min=-0.5, control="velocity")

        for speed in (7000, 7001):
            request = joint(speed)
            move = motion.plan(request.current, request.target, 10000, 1, 1, a_min=-0.5, control="velocity")
            self.assertEqual(move.sample(1)[1:], (1.5, 1))
            self.assertEqual((move.recovery, move.duration), (1, speed))
            stop = motion.stop((0, -speed, 2), 10000, 1, 1, a_min=-0.5)
            self.assertEqual((stop.recovery, stop.duration), (1, speed))
        self.assertEqual(motion.plan_joints([joint(7000)], cycle=1)[0].duration, 7000)
        with self.assertRaises(motion.TrajectoryDuration):
            motion.plan_joints([joint(7001)], cycle=1)
        with self.assertRaises(motion.TrajectoryDuration):
            motion.plan_joints([joint(7001)] * 2)
        with self.assertRaises(motion.TrajectoryDuration):
            motion.stop((0, -7001.125, 2), 10000, 1, 1, a_min=-0.5)

    def test_short_move_before_the_target_is_held(self):
        # Even a wait would fit the ordinary position allowance of twice the way.
        for sign in (-1, 1):
            d = sign * 2**-20
            move = motion.plan((0, 0, 0), (d, 0, 0), 2**29, 1, 1)
            self.assertEqual(move.duration, 2**-5)
            self.assertEqual([(p.length, p.jerk) for p in move.phases()],
                             [(2**-7, sign), (2**-6, -sign), (2**-7, sign)])
            self.assertEqual(move.sample(2**-6), (d / 2, sign * 2**-14, 0))
            axes = motion.plan_axes([0, 0], [d, 1], [2**29, 1], [1, 1], [1, 1])
            self.assertAlmostEqual(axes[0].sample(axes[0].duration / 2).p / d, 0.5, delta=2**-47)
            ramps = motion.plan((0, 0, 0), (d, 0, 0), 1, 1)
            self.assertAlmostEqual(ramps.sample(ramps.duration / 2).p / d, 0.5, delta=2**-38)

    def test_rest_formula_at_the_smallest_distance(self):
        d = 2**-1074
        move = motion.plan((0, 0, 0), (d, 0, 0), 2**29, 1, 1)
        x, v, a = integrate_jerk(move, 0, 0, 0)
        self.assertGreater(x, 0)
        self.assertLessEqual(abs(x - Fraction(d)), Fraction(d) / 2**46)
        self.assertEqual((v, a), (0, 0))

    def test_short_answer_across_a_jump_in_the_exact_time(self):
        goal = 2500.625 - 2**-36
        move = motion.plan((0, 2000, 0), (goal, 2001, 0), 3000, 1, 4)
        self.assertEqual(move.duration, 1.25)
        self.assertEqual([(p.length, p.jerk) for p in move.phases()], [(0.25, 4), (0.75, 0), (0.25, -4)])
        x, v, a = integrate_jerk(move, 0, 2000, 0)
        self.assertEqual((x - Fraction(goal), v, a), (2**-36, 2001, 0))
        self.assertLess(x - Fraction(goal), 2**-43 * 3000 * move.duration)
        self.assertEqual(move.sample(move.duration), (goal, 2001, 0))

    def test_the_target_of_a_long_cruise_is_reached(self):
        # The phases end 4.001 2^-53 of the distance short of the target.
        joints = [motion.Joint((1.946, 0, 0), (668.258, 0, 0), 4.28, 79501, 15788), motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)]
        for pace in ({}, {"min_duration": 200}):
            moved = motion.plan_joints(joints, **pace)[0]
            # The end may miss by 2^-43 of the speed limit and the duration, and the last phase, with the jerk 15788, passes the target by no more.
            late = (6 * 4.28 * moved.duration / 2 ** 43 / 15788) ** (1 / 3)
            self.assertLessEqual(moved.duration - moved.first_time_at(668.258), late)

    def test_phases(self):
        # Thrown up at 1 and pulled back to -1.
        thrown = motion.plan((0, 1, 0), (0, -1, 0), 2, 1, control="velocity")
        self.assertEqual(thrown.phases(), [motion.queries.Phase(start=0, length=2, jerk=0, p=0, v=1, a=-1)])
        moved = motion.plan((0, 0, 0), (1, 0, 0), 1, 4, 30)
        joints = [motion.Joint((0, 0.1, 0), (1, 0, 0), 1, 1, 1), motion.Joint((0, 0, 0), (0.1, 0, 0), 1, 1, 1)]
        for trajectory in (moved, *motion.plan_joints(joints)):
            phases = trajectory.phases()
            self.assertEqual(phases[0].start, 0)
            self.assertAlmostEqual(phases[-1].start + phases[-1].length, trajectory.duration)
            for one, next_one in zip(phases, phases[1:]):
                u = one.length
                self.assertGreater(u, 0)
                self.assertAlmostEqual(one.start + u, next_one.start)
                self.assertAlmostEqual(one.p + one.v * u + one.a * u * u / 2 + one.jerk * u**3 / 6, next_one.p)
                self.assertAlmostEqual(trajectory.sample(next_one.start).v, next_one.v)
        self.assertEqual(motion.plan((1, 0, 0), (1, 0, 0), 1, 4, 30).phases(), [])

    def test_numpy(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("needs numpy")
        same = self.plan(current=numpy.zeros(3), target=numpy.array([1, 0, 0]), v_max=numpy.float32(1),
                         a_max=numpy.int64(1), j_max=numpy.float64(1))
        self.assertEqual(same.duration, self.plan().duration)
        self.assertEqual(same.sample(numpy.float64(1)), self.plan().sample(1))

    def test_a_loop_that_plans_in_every_cycle(self):
        """The loop of the docstring of replan, to a target that moves."""
        request = dict(target=(0, 1, 0), v_max=1, a_max=1)
        state, cycle, count, cycles = (0, 0, 0), .2, 0, 0
        followed = motion.plan(state, **request)
        first = followed.duration
        while count*cycle < followed.duration:
            count, cycles = count + 1, cycles + 1
            state = followed.sample(count*cycle)
            new = motion.replan(followed, count, cycle, state, **request)
            if new is not followed:
                followed, count = new, 0
        self.assertEqual(state.v, 1)
        self.assertLessEqual(cycles, math.ceil(first/cycle))

    def test_replan_wants_a_trajectory_and_a_count(self):
        plan = self.plan()
        for held, count, cycle in ((None, 1, .1), (plan, -1, .1), (plan, 2**64, .1), (plan, 1., .1), (plan, 1, "x"), (plan, 1, 0)):
            with self.subTest(count=count, cycle=cycle), self.assertRaises(motion.InvalidInput):
                motion.replan(held, count, cycle, **self.ok)
        # A count, a cycle time or a trajectory that the state is not on gives a new motion from the state.
        request = dict(target=(1, 0, 0), v_max=1, a_max=1)
        followed = motion.plan((0, 0, 0), **request)
        state = followed.sample(1000*.001)
        self.assertIs(motion.replan(followed, 1000, .001, state, **request), followed)
        for held, count, cycle in ((followed, 1000, .002), (followed, 1500, .001), (motion.plan((0, 0, 0), **{**request, "target": (.6, 0, 0)}), 2000, .001)):
            with self.subTest(count=count, cycle=cycle):
                new = motion.replan(held, count, cycle, state, **request)
                self.assertIsNot(new, held)
                self.assertEqual(new.sample(0)[:2], state[:2])
        # So does a lower limit, or it is an error: the motion held is not followed through it.
        state = followed.sample(500*.001)
        slower = motion.replan(followed, 500, .001, state, **{**request, "v_max": .6})
        self.assertIsNot(slower, followed)
        self.assertLessEqual(max(slower.sample(k*.01).v for k in range(200)), .6)
        lowered = motion.replan(followed, 500, .001, state, **{**request, "v_max": .3})  # below the speed: it recovers
        self.assertAlmostEqual(lowered.recovery, .2)
        self.assertLessEqual(max(lowered.sample(.2 + k*.01).v for k in range(1, 200)), .3)
        moved = motion.replan(plan, 1, .1, **{**self.ok, "target": (2, 0, 0)})
        self.assertEqual(moved.duration, self.plan(target=(2, 0, 0)).duration)

    def test_trajectories_can_be_copied_and_pickled(self):
        plan = self.plan()
        for other in (copy.copy(plan), copy.deepcopy(plan), pickle.loads(pickle.dumps(plan))):
            self.assertEqual((other.duration, other.sample(1)), (plan.duration, plan.sample(1)))

    def test_a_missing_library(self):
        """The error names the file, and a later call tries again."""
        run = python("""import motion, os
found = os.environ.pop('GOOD')
try:
    motion.plan((0, 0, 0), (1, 0, 0), 1, 1)
except OSError as error:
    print('/nowhere/libmotion.so' in str(error))
os.environ['MOTION_LIBRARY'] = found
print(motion.plan((0, 0, 0), (1, 0, 0), 1, 1).duration)
""", MOTION_LIBRARY="/nowhere/libmotion.so", GOOD=str(FOUND))
        self.assertEqual(run.stdout.split(), ["True", "2.0"], run.stderr)

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc")
    def test_a_library_with_another_controller(self):
        """A library that has every function, but a controller of another size, is refused before it can write past the end of one."""
        names = {name for header in (ROOT/"include").glob("*.h") for name in re.findall(r"^uint32_t (motion_\w+)\(", header.read_text(), re.M)}
        for size in (536, ctypes.sizeof(motion.controller._Controller) + 8):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as work:
                source = Path(work)/"other.c"
                source.write_text("#include <string.h>\n" + "".join(f"unsigned {name}(void) {{ return 0; }}\n" for name in sorted(names - {"motion_controller_init"}))
                                  + f"unsigned motion_controller_init(void *c, double cycle) {{ memset(c, 0, {size}); return cycle > 0 ? 0 : 1; }}\n")
                subprocess.run(["gcc", "-shared", "-fPIC", str(source), "-o", f"{work}/libmotion.so"], check=True)
                run = python("""import motion
try:
    motion.Controller(0.001)
except ImportError as error:
    print(error)
""", MOTION_LIBRARY=f"{work}/libmotion.so")
                self.assertIn(f"its controller has {size} bytes", run.stdout, run.stderr)

if __name__ == "__main__":
    unittest.main()
