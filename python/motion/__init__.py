"""Motion planning over the proved solvers: `plan` one joint, or `plan_axes` several, then `sample`.

    import motion
    trajectory = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
    trajectory.duration          # seconds
    trajectory.sample(0.5)       # State(p, v, a)
    trajectory.jerk(0.5)         # the jerk from then on

`check` says why `plan` refuses an input, and an InvalidInput says the same. `shortest_times` gives the time that each
joint would need alone.

Online, once per control cycle: `motion.Controller` (see controller.py).

It is proved that the sampled states of an answered motion stay within the limits and end on the
target, within stated bounds; the speed limit in position control only. What is proved and what is not: "The first version" in
spec/library-and-online-loop.md.

A thin ctypes layer over include/motion.h. The wheel of tools/release.py carries the shared
library (docs/install.md). In this repository it is built by `bazel build //ffi:motion_shared`
in rattle/ (x86-64 Linux); copy it to build/libmotion.so. MOTION_LIBRARY names another one.
"""
import ctypes
import itertools
import math
import os
from pathlib import Path
from typing import NamedTuple

__version__ = "0.1.0"

__all__ = ["Error", "InvalidInput", "TrajectoryDuration", "Reason", "State", "Trajectory", "plan", "plan_axes",
           "check", "check_axes", "shortest_times", "Controller", "Output", "stop"]


class Error(ValueError):
    """There is no motion to return."""


class InvalidInput(Error):
    """A value is outside what the library accepts. `reason` is the Reason of the library, or None."""

    reason = None


class TrajectoryDuration(Error):
    """The fastest motion takes more than 7000 s, under the limits that the solver was given.

    Those are the caller's, or for a current state past one, that limit raised by about a relative
    1e-12. Under a jerk limit, with no acceleration at either end and a speed at one of them, also
    a motion that takes 7000 s to within rounding (a relative 2**-52).
    """


class Reason(NamedTuple):
    """The first rule that an input breaks, by its number MOTION_RULE_... in include/motion.h."""
    rule: int
    joint: int  # counted from 0; 0 for one joint
    value: float  # the value that the rule is about
    text: str


class State(NamedTuple):
    p: float
    v: float
    a: float


class _State(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("p", "v", "a")]


class _Limits(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("v_max", "a_max", "j_max")]


class _Input(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", _State), ("target", _State), ("limits", _Limits)]


class _Trajectory(ctypes.Structure):
    _fields_ = [("row", ctypes.c_uint32), ("flip", ctypes.c_uint32), ("words", ctypes.c_uint64 * 13)]


MAX_AXES = 32


class _Axis(ctypes.Structure):
    _fields_ = [("start", ctypes.c_double), ("target", ctypes.c_double), ("limits", _Limits)]


class _Axes(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint32), ("line", ctypes.c_uint32), ("axes", _Axis * MAX_AXES)]


class _Trajectories(ctypes.Structure):
    _fields_ = [("axes", _Trajectory * MAX_AXES)]


class _Reason(ctypes.Structure):
    _fields_ = [("rule", ctypes.c_uint32), ("joint", ctypes.c_uint32), ("value", ctypes.c_double),
                ("text", ctypes.c_char * 96)]


class _Times(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_double * MAX_AXES)]


def _load():
    here = Path(__file__).resolve().parent
    default = here / "libmotion.so"  # in the wheel
    if not default.exists():
        default = here.parents[1] / "build" / "libmotion.so"
    library = ctypes.CDLL(os.environ.get("MOTION_LIBRARY") or str(default))
    signatures = {
        "motion_plan": [ctypes.POINTER(_Input), ctypes.POINTER(_Trajectory)],
        "motion_sample": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.POINTER(_State)],
        "motion_duration": [ctypes.POINTER(_Trajectory), ctypes.POINTER(ctypes.c_double)],
        "motion_plan_axes": [ctypes.POINTER(_Axes), ctypes.POINTER(_Trajectories)],
        "motion_jerk": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.POINTER(ctypes.c_double)],
        "motion_check": [ctypes.POINTER(_Input), ctypes.POINTER(_Reason)],
        "motion_check_axes": [ctypes.POINTER(_Axes), ctypes.POINTER(_Reason)],
        "motion_shortest_times": [ctypes.POINTER(_Axes), ctypes.POINTER(_Times)],
        # include/motion_controller.h: controller.py passes these structs by reference.
        "motion_controller_init": [ctypes.c_void_p, ctypes.c_double],
        "motion_controller_update": [ctypes.c_void_p] * 3,
        "motion_controller_stop": [ctypes.c_void_p] * 2,
        "motion_controller_release": [ctypes.c_void_p],
        "motion_stop": [ctypes.c_void_p] * 3,
    }
    for name, arguments in signatures.items():
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = ctypes.c_uint32
    return library


_library = None


def _call(name, *arguments):
    global _library
    if _library is None:
        _library = _load()
    code = getattr(_library, name)(*arguments)
    if code == 1:
        raise InvalidInput(f"{name}: a value is outside what the library accepts")
    if code == 2:
        raise TrajectoryDuration(f"{name}: the fastest motion takes more than 7000 s")
    if code != 0:
        raise Error(f"{name} returned {code}")


def _reason(name, request):
    """The library's reason against a request, or None."""
    raw = _Reason()
    _call(name, request, raw)
    return Reason(raw.rule, raw.joint, raw.value, raw.text.decode()) if raw.rule else None


def _explained(error, *requests):
    """The error, saying the first reason against one of the requests; as it was if there is none."""
    for request in requests:
        axes = isinstance(request, _Axes)
        reason = _reason("motion_check_axes" if axes else "motion_check", request)
        if reason:
            joint = f"joint {reason.joint}: " if axes else ""
            error = InvalidInput(f"{joint}{reason.text}: {reason.value!r}")
            error.reason = reason
            break
    return error


class Trajectory:
    """A planned motion."""

    def __init__(self, raw):
        self._raw = raw

    @property
    def duration(self):
        """The duration in seconds, rounded toward zero."""
        seconds = ctypes.c_double()
        _call("motion_duration", self._raw, seconds)
        return seconds.value

    def sample(self, t):
        """The state at the time t >= 0, each value rounded toward zero."""
        state = _State()
        self._read("motion_sample", t, state)
        return State(state.p, state.v, state.a)

    def jerk(self, t):
        """The jerk from the time t >= 0 on, exactly.

        At a switch it is that of the phase which begins there, and from the end of the motion on it is 0. Without
        a jerk limit the acceleration jumps at the switches, and the jerk is 0 at every time.
        """
        jerk = ctypes.c_double()
        self._read("motion_jerk", t, jerk)
        return jerk.value

    def _read(self, name, t, out):
        time = _number("t", t)
        try:
            _call(name, self._raw, time, out)
        except InvalidInput:
            if 0 <= time < math.inf:
                raise
            raise InvalidInput(f"t is a finite time >= 0, not {t!r}") from None


def _number(name, x):
    try:
        return ctypes.c_double(x).value
    except (TypeError, OverflowError):
        raise InvalidInput(f"{name} is a number, not {x!r}") from None


def _state(name, state):
    try:
        values = tuple(state)
    except TypeError:
        values = ()
    if len(values) != 3:
        raise InvalidInput(f"{name} is (position, velocity, acceleration), not {state!r}")
    return _State(*(_number(f"{name}.{field}", x) for field, x in zip(State._fields, values)))


def _limits(v_max, a_max, j_max):
    return _Limits(_number("v_max", v_max), _number("a_max", a_max), _number("j_max", j_max))


def _request(current, target, v_max, a_max, j_max, control):
    controls = {"position": 0, "velocity": 1}
    if not isinstance(control, str) or control not in controls:
        raise InvalidInput(f"control is 'position' or 'velocity', not {control!r}")
    return _Input(controls[control], _state("current", current), _state("target", target),
                  _limits(v_max, a_max, j_max))


def plan(current, target, v_max, a_max, j_max=math.inf, control="position"):
    """The fastest motion from `current` to `target`, each a (position, velocity, acceleration).

    control="velocity" reaches only the target's velocity and acceleration. Without j_max, or
    with j_max=math.inf, there is no jerk limit. An argument of the wrong shape or type raises
    InvalidInput, as a value outside the accepted range does. That error says which rule is broken and by what.
    """
    request = _request(current, target, v_max, a_max, j_max, control)
    raw = _Trajectory()
    try:
        _call("motion_plan", request, raw)
    except InvalidInput as error:
        raise _explained(error, request) from None
    return Trajectory(raw)


def check(current, target, v_max, a_max, j_max=math.inf, control="position"):
    """Why `plan` refuses these values: a Reason with the first rule that they break, or None if it does not.

    A motion longer than 7000 s has no Reason: it is not invalid. An argument of the wrong shape or type raises
    InvalidInput, as in `plan`.
    """
    return _reason("motion_check", _request(current, target, v_max, a_max, j_max, control))


def _numbers(name, values):
    try:
        # One more than fits, so that a longer argument is refused, even one that never ends.
        values = list(itertools.islice(values, MAX_AXES + 1))
    except TypeError:
        raise InvalidInput(f"{name} has one number for each joint, not {values!r}") from None
    return [_number(f"{name}[{i}]", x) for i, x in enumerate(values)]


def _joints(start, target, v_max, a_max, j_max, line=False):
    if not isinstance(line, bool):
        raise InvalidInput(f"line is True or False, not {line!r}")
    columns = [_numbers(name, values) for name, values in
               (("start", start), ("target", target), ("v_max", v_max), ("a_max", a_max), ("j_max", j_max))]
    count = len(columns[0])
    if not 1 <= count <= MAX_AXES or any(len(column) != count for column in columns):
        raise InvalidInput(f"every argument has the same 1 to {MAX_AXES} joints, not {[len(c) for c in columns]}")
    request = _Axes(count, line)
    for i, (p0, pf, v, a, j) in enumerate(zip(*columns)):
        request.axes[i] = _Axis(p0, pf, _Limits(v, a, j))
    return request


def plan_axes(start, target, v_max, a_max, j_max, line=False):
    """The fastest joint move from rest at `start` to rest at `target`: one Trajectory for each joint.

    Every argument has one number for each joint, at most 32 of them. The joints take the same time up to
    rounding; one that has almost nothing to move may stay still. With `line` they keep to the straight line
    between start and target. An argument of the wrong shape or type raises InvalidInput.
    """
    request = _joints(start, target, v_max, a_max, j_max, line)
    raw = _Trajectories()
    try:
        _call("motion_plan_axes", request, raw)
    except InvalidInput as error:
        raise _explained(error, request) from None
    return [Trajectory(_Trajectory.from_buffer_copy(raw.axes[i])) for i in range(request.count)]


def check_axes(start, target, v_max, a_max, j_max):
    """Why `plan_axes` refuses these joints: a Reason with the first joint that breaks a rule, or None."""
    return _reason("motion_check_axes", _joints(start, target, v_max, a_max, j_max))


def shortest_times(start, target, v_max, a_max, j_max):
    """The time in seconds that each joint would need alone, under its own limits.

    Without `line`, the largest is the common duration of `plan_axes`, up to rounding. TrajectoryDuration if some
    joint alone needs more than 7000 s.
    """
    request = _joints(start, target, v_max, a_max, j_max)
    raw = _Times()
    try:
        _call("motion_shortest_times", request, raw)
    except InvalidInput as error:
        raise _explained(error, request) from None
    return raw.seconds[:request.count]


from .controller import Controller, Output, stop  # noqa: E402  (it needs the names above)
