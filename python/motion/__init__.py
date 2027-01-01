"""Motion planning over a proved planner: `plan` one joint, or `plan_axes` several, then `sample`.

    import motion
    trajectory = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
    trajectory.duration          # seconds
    trajectory.sample(0.5)       # State(p, v, a)
    trajectory.jerk(0.5)         # the jerk from then on

`check` says why `plan` refuses an input, and an InvalidInput says the same. `shortest_times` gives the time that each
joint would need alone.

A loop that plans in every cycle calls `replan`: with `plan` it may never reach a target that moves.
Online, once per control cycle: `motion.Controller` for one joint (see controller.py) and `motion.JointController` for
several (see joints_controller.py).

It is proved that the sampled states of an answered motion stay within the limits and end on the
target, within stated bounds; the speed limit in position control only. What is proved and what is not:
spec/motion.md.

A thin ctypes layer over include/motion.h. The wheel of packaging/release.py carries the shared
library (docs/install.md). In this repository it is built by `bazel build //ffi:motion_shared`
in rattle/ (x86-64 Linux); copy it to build/libmotion.so. MOTION_LIBRARY names another one.
"""
import ctypes
import itertools
import math
import os
from collections.abc import Sized
from pathlib import Path
from typing import NamedTuple

__version__ = "0.1.0"

__all__ = ["Error", "InvalidInput", "TrajectoryDuration", "Reason", "State", "Trajectory", "GroupTrajectory",
           "Extrema", "Plan", "plan", "replan", "plan_axes",
           "check", "check_axes", "shortest_times", "NoLine", "SpeedLimit", "NoMotion",
           "Unbounded", "LimitRange", "FloatSettings", "Joint", "plan_joints", "Span", "span",
           "Controller", "Output", "stop", "JointController", "JointsOutput"]


class Error(ValueError):
    """There is no motion to return.

    `joint` is the place of a joint that caused it, from 0 on, or None if the error is not about one of several joints.
    """
    joint = None


class InvalidInput(Error):
    """A value is outside what the library accepts. `reason` is the Reason of the library, or None."""

    reason = None


class TrajectoryDuration(Error):
    """The library found no answer within the 7000 s cap. The request keeps the input rules apart from a start that permits recovery.

    For an untimed joint on its own or a stop the cap applies separately to recovery and the main motion.
    A group waiting for recovery or a joint with a timing has 7000 s for both parts together.

    The library can miss a motion. It can also find a short motion within the allowed error even when reaching the exact
    target would take longer than 7000 s.

    For a stop or a change of speed as defined in spec/motion.md, this error means every such motion takes longer than
    7000 s for the part that failed. A stop from an acceleration within finite limits is never missed.

    For one joint moving from rest to rest in position control with zero tolerance, this error means every motion takes
    at least 7000 * (1 - 2**-43) s if the positions are distinct and at most 2**996 in magnitude and all three limits
    are given and equal in both directions.
    """


class NoLine(Error):
    """Several joints have to stay on a line, and one is not on it, or no motion there is within the limits of all."""


class SpeedLimit(Error):
    """A joint that has ended would pass its speed limit before the last joint ends."""


class NoMotion(Error):
    """A limit is zero, and no motion of any duration keeps to the limits."""


class Unbounded(Error):
    """Neither the acceleration nor the jerk is limited, and no speed limit gives a shortest time: v_max is infinite too, or
    control is "velocity", which reads none. There are shorter and shorter motions, and no shortest one."""


class LimitRange(Error):
    """The request keeps every rule, and no motion was found that needs only numbers below 1e9 where a limit is math.inf.

    Or a limit is zero, and the speed or acceleration that it keeps as it is is not from 1e-6 to below 1e9 in size.
    """


class FloatSettings(Error):
    """This thread rounds other than to nearest, or flushes subnormal numbers to zero, so the stated bounds would not hold.

    Importing a module that was built with -ffast-math can do that. Every call raises it, whatever its arguments, and changes nothing.
    The library never changes the settings: restore them where they were changed, and call again.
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
    _fields_ = [(name, ctypes.c_double) for name in ("v_max", "a_max", "j_max", "v_min", "a_min")]


class _Input(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", _State), ("target", _State), ("limits", _Limits),
                ("tolerance", ctypes.c_double)]


class _Main(ctypes.Structure):  # a motion that starts within the limits
    _fields_ = [("row", ctypes.c_uint32), ("flip", ctypes.c_uint32), ("words", ctypes.c_uint64 * 13)]


class _Trajectory(ctypes.Structure):  # the same, and the way back into the limits before it
    _fields_ = [*_Main._fields_, ("lead", ctypes.c_uint32), ("down", ctypes.c_uint32), ("way", ctypes.c_uint64 * 6)]


class _Axis(ctypes.Structure):
    _fields_ = [("start", ctypes.c_double), ("target", ctypes.c_double), ("limits", _Limits)]


class _Axes(NamedTuple):  # the first arguments of the functions for joints from rest to rest
    axes: ctypes.Array
    count: int
    line: int


class _Held(ctypes.Structure):
    _fields_ = [("input", _Input), ("trajectory", _Trajectory)]


class _Reason(ctypes.Structure):
    _fields_ = [("rule", ctypes.c_uint32), ("joint", ctypes.c_uint32), ("value", ctypes.c_double),
                ("text", ctypes.c_char * 96)]


class _Joint(ctypes.Structure):
    _fields_ = [("mode", ctypes.c_uint32), ("control", ctypes.c_uint32), ("current", _State), ("target", _State),
                ("limits", _Limits), ("tolerance", ctypes.c_double)]


class _Settings(ctypes.Structure):
    _fields_ = [("min_duration", ctypes.c_double), ("cycle", ctypes.c_double)]


class _Move(ctypes.Structure):
    _fields_ = [("shared", ctypes.c_uint32), ("spare", ctypes.c_uint32), ("words", ctypes.c_uint64 * 41),
                ("lead", ctypes.c_uint32), ("down", ctypes.c_uint32), ("way", ctypes.c_uint64 * 6)]


class _Span(ctypes.Structure):
    _fields_ = [("first", ctypes.c_double), ("last", ctypes.c_double), ("first_joint", ctypes.c_uint64),
                ("last_joint", ctypes.c_uint64)]


def _load():
    here = Path(__file__).resolve().parent
    default = here / "libmotion.so"  # in the wheel
    if not default.exists():
        default = here.parents[1] / "build" / "libmotion.so"
    library = ctypes.CDLL(os.environ.get("MOTION_LIBRARY") or str(default))
    signatures = {
        "motion_plan": [ctypes.POINTER(_Input), ctypes.POINTER(_Trajectory)],
        "motion_replan": [ctypes.POINTER(_Held), ctypes.c_uint64, ctypes.c_double, ctypes.POINTER(_Input)],
        "motion_sample": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.POINTER(_State)],
        "motion_duration": [ctypes.POINTER(_Trajectory), ctypes.POINTER(ctypes.c_double)],
        "motion_recovery": [ctypes.POINTER(_Trajectory), ctypes.POINTER(ctypes.c_double)],
        "motion_plan_axes": [ctypes.POINTER(_Axis), ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(_Trajectory), ctypes.c_size_t],
        "motion_jerk": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.POINTER(ctypes.c_double)],
        "motion_check": [ctypes.POINTER(_Input), ctypes.POINTER(_Reason)],
        "motion_check_axes": [ctypes.POINTER(_Axis), ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(_Reason)],
        "motion_shortest_times": [ctypes.POINTER(_Axis), ctypes.c_size_t, ctypes.POINTER(ctypes.c_double), ctypes.c_size_t],
        "motion_plan_joints": [ctypes.POINTER(_Joint), ctypes.c_size_t, ctypes.POINTER(_Settings), ctypes.POINTER(_Move), ctypes.c_size_t,
                               ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint32)],
        "motion_move_sample": [ctypes.POINTER(_Move), ctypes.c_double, ctypes.POINTER(_State)],
        "motion_move_duration": [ctypes.POINTER(_Move), ctypes.POINTER(ctypes.c_double)],
        "motion_move_recovery": [ctypes.POINTER(_Move), ctypes.POINTER(ctypes.c_double)],
        "motion_moves_sample": [ctypes.POINTER(_Move), ctypes.c_size_t, ctypes.c_double, ctypes.POINTER(_State), ctypes.c_size_t],
        "motion_moves_duration": [ctypes.POINTER(_Move), ctypes.c_size_t, ctypes.POINTER(_Span)],
        "motion_move_jerk": [ctypes.POINTER(_Move), ctypes.c_double, ctypes.POINTER(ctypes.c_double)],
        # include/motion_queries.h: queries.py passes these structs by reference.
        "motion_extrema": [ctypes.POINTER(_Trajectory), ctypes.c_void_p],
        "motion_first_time_at": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.c_double, ctypes.c_void_p],
        "motion_first_time_at_speed": [ctypes.POINTER(_Trajectory), ctypes.c_double, ctypes.c_double, ctypes.c_void_p],
        "motion_phases": [ctypes.POINTER(_Trajectory), ctypes.c_void_p],
        "motion_move_phases": [ctypes.POINTER(_Move), ctypes.c_void_p],
        "motion_move_extrema": [ctypes.POINTER(_Move), ctypes.c_void_p],
        "motion_move_first_time_at": [ctypes.POINTER(_Move), ctypes.c_double, ctypes.c_double, ctypes.c_void_p],
        "motion_move_first_time_at_speed": [ctypes.POINTER(_Move), ctypes.c_double, ctypes.c_double, ctypes.c_void_p],
        # include/motion_controller.h: controller.py passes these structs by reference.
        "motion_controller_init": [ctypes.c_void_p, ctypes.c_double],
        "motion_controller_update": [ctypes.c_void_p] * 3,
        "motion_controller_update_timed": [ctypes.c_void_p] * 4,
        "motion_controller_set_cycle": [ctypes.c_void_p, ctypes.c_double],
        "motion_controller_stop": [ctypes.c_void_p] * 2,
        "motion_controller_release": [ctypes.c_void_p],
        "motion_stop": [ctypes.c_void_p] * 3,
        # include/motion_joints_controller.h, in the same way: joints_controller.py.
        "motion_joints_controller_init": [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double],
        "motion_joints_controller_update": [ctypes.c_void_p, *[ctypes.c_void_p, ctypes.c_size_t] * 2, ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p],
        "motion_joints_controller_set_cycle": [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double],
        "motion_joints_controller_stop": [ctypes.c_void_p, *[ctypes.c_void_p, ctypes.c_size_t] * 2, ctypes.c_void_p],
        "motion_joints_controller_release": [ctypes.c_void_p],
    }
    for name, arguments in signatures.items():
        function = getattr(library, name, None)
        if function is None:
            raise ImportError(f"{library._name} is not the library of this package: it has no {name}. Both have to come from the same build")
        function.argtypes = arguments
        function.restype = ctypes.c_uint32
    _raise("motion_controller_init", _refuse_other_controller(library))
    return library


def _refuse_other_controller(library):
    """Raises ImportError if the controller of the library has another size than the one here, and else returns what the call that shows it answers.
    The library writes a whole controller, which ends in a number that is 0, so the last byte that changes is the last one of it."""
    from .controller import _Controller
    room = (ctypes.c_ubyte * (16 * ctypes.sizeof(_Controller)))(*[255] * (16 * ctypes.sizeof(_Controller)))
    code = library.motion_controller_init(ctypes.byref(room), 1.0)
    size = len(bytes(room).rstrip(b"\xff"))
    if code == 0 and size != ctypes.sizeof(_Controller):
        raise ImportError(f"{library._name} is not the library of this package: its controller has {size} bytes, and here it has "
                          f"{ctypes.sizeof(_Controller)}. Both have to come from the same build")
    return code


_library = None


def _function(name):
    global _library
    if _library is None:
        _library = _load()
    return getattr(_library, name)


def _call(name, *arguments):
    _raise(name, _function(name)(*arguments))


_ERRORS = {
    1: (InvalidInput, "a value is not finite or outside the accepted range"),
    2: (TrajectoryDuration, "no motion of at most 7000 s was found"),
    3: (NoLine, "its speeds, accelerations and way are not in one ratio to those of the other joints on the line, or no motion on "
        "the line is within the limits of all"),
    4: (SpeedLimit, "after its own end it would pass v_max before the last joint ends"),
    6: (NoMotion, "a limit is zero, and no motion of any duration keeps to the limits"),
    7: (Unbounded, "neither the acceleration nor the jerk is limited, and no speed limit applies, so there is no shortest motion"),
    8: (LimitRange, "no motion was found that needs only numbers below 1e9 where there is no limit, or a zero limit keeps a speed or an "
        "acceleration that is not from 1e-6 to below 1e9"),
    9: (FloatSettings, "this thread does not round to nearest, or flushes subnormal numbers to zero, as after loading code built "
        "with -ffast-math"),
}


_FLOAT_SETTINGS = 9  # MOTION_FLOAT_SETTINGS
_NO_JOINT = 2 ** 32 - 1  # MOTION_NO_JOINT
_KEPT = 5  # MOTION_KEPT
_STARTS_OUTSIDE = (17, 18, 19)  # the MOTION_RULE_... about a start outside the limits


def _raise(name, code, joint=None):
    """Raises the error of a result code, if it is one. `joint` is the place of the joint that caused it."""
    if code == 0:
        return
    kind, why = _ERRORS.get(code, (Error, f"returned {code}"))
    error = kind(f"{name}: {'' if joint is None else f'joint {joint}: '}{why}")
    error.joint = joint
    raise error


def _wrong(message):
    """The error for an argument that is refused here, before the library sees it. As in C the settings of the thread come first: under
    changed ones it is FloatSettings. With null pointers every C function answers with nothing but the check of the settings."""
    if _function("motion_check")(None, None) == _FLOAT_SETTINGS:
        return FloatSettings(f"motion: {_ERRORS[_FLOAT_SETTINGS][1]}")
    return InvalidInput(message)


def _reason(name, *request):
    """The library's reason against a request, or None."""
    raw = _Reason()
    _call(name, *request, raw)
    return Reason(raw.rule, raw.joint, raw.value, raw.text.decode()) if raw.rule else None


def _explained(error, *requests):
    """The error, saying the first reason against one of the requests; as it was if there is none."""
    for request in requests:
        axes = isinstance(request, _Axes)
        reason = _reason("motion_check_axes", *request) if axes else _reason("motion_check", request)
        if reason:
            place = reason.joint if axes else error.joint
            where = "" if place is None else f"joint {place}: "
            explained = InvalidInput(f"{where}{reason.text}: {reason.value!r}")
            explained.joint = place
            explained.reason = reason if place is None else reason._replace(joint=place)
            return explained
    return error


def _refused(request):
    """What to ask `motion_check` after a planner that recovers from a start outside the limits refused the request: a start outside
    is then not the reason, so the same request from a start at rest."""
    reason = _reason("motion_check", request)
    if reason is None or reason.rule not in _STARTS_OUTSIDE:
        return request
    return _Input(request.control, _State(request.current.p, 0, 0), request.target, request.limits, request.tolerance)


def _differ(request):
    """Whether a limit that is read differs by direction."""
    limits = request.limits
    return limits.a_min not in (0, -limits.a_max) or (request.control == 0 and limits.v_min not in (0, -limits.v_max))


def _too_narrow(limits):
    """Compare the speed range exactly, since even the subtraction can round a smaller range up to equality."""
    from fractions import Fraction

    width = Fraction(limits.v_max) - Fraction(limits.v_min or -limits.v_max)
    peak = Fraction(max(limits.a_max, -limits.a_min))
    return 2 * Fraction(limits.j_max) * width < peak**2


def _explained_stop(error, state, limits):
    """The error of a stop, saying why it was refused: for limits that `plan` does not take, v_max too, or a state that cannot come to rest under them."""
    requests = _Input(0, _State(), _State(), limits), _Input(1, state, _State(), limits)
    return _explained_start(error, *requests)


def _explained_start(error, *requests):
    """The error of a planner that recovers from a start outside the limits, saying why it refused one of these requests."""
    outside = False
    for request in requests:
        checked = _refused(request)
        if checked is not request:
            outside = True
            if request.control == 0 and _differ(request) and _too_narrow(request.limits):
                explained = _explained(error, request)
                explained.args = (f"{explained} (a return requires enough speed range to remove either limiting acceleration at full jerk)",)
                return explained
        explained = _explained(error, checked)
        if explained is not error:
            return explained
    if outside:
        where = "" if error.joint is None else f"joint {error.joint}: "
        explained = InvalidInput(f"{where}the current state is outside the limits, and too far for a way back in numbers of binary64, or no "
                                 "motion within the limits leads from the end of the way back to the target")
        explained.joint = error.joint
        return explained
    return error


class Trajectory:
    """A planned motion."""

    def __init__(self, raw, request=None):
        self._raw = raw
        self._request = request

    @property
    def duration(self):
        """The duration in seconds, rounded toward zero, or up for a start outside the limits: then `recovery` never exceeds it."""
        seconds = ctypes.c_double()
        _call("motion_duration", self._raw, seconds)
        return seconds.value

    @property
    def recovery(self):
        """The time until which a limit may be exceeded, for a start outside the limits; 0.0 for one within them. It is rounded up, so a
        sample at it is within the limits."""
        seconds = ctypes.c_double()
        _call("motion_recovery", self._raw, seconds)
        return seconds.value

    def sample(self, t):
        """The state at the time t >= 0, each value rounded toward zero. Without a jerk limit the acceleration jumps: at a
        switch it is that of the phase which begins there, and at t = 0 that of the first one."""
        state = _State()
        self._read("motion_sample", t, state)
        return State(state.p, state.v, state.a)

    def jerk(self, t):
        """The jerk from the time t >= 0 on, exactly.

        At a switch it is that of the phase which begins there, and from the end of the motion on it is 0. Without
        a jerk limit the acceleration jumps at the switches, and the jerk is 0 at every time. Where the acceleration or
        the speed jumps the jerk would be infinite: this is the jerk right after the jump. Before `recovery` it is j_max with its sign,
        or 0 while the joint only waits for its speed to come down.
        """
        jerk = ctypes.c_double()
        self._read("motion_jerk", t, jerk)
        return jerk.value

    def extrema(self):
        """The least and the greatest position from the start to the end, each with the first time there. A motion that starts outside its
        limits (`recovery` is not 0) raises InvalidInput here, in `first_time_at`, `first_time_at_speed` and `phases`.

        `least` is rounded down and `greatest` up, so the motion is between the two at every instant. The times are rounded
        down.
        """
        return queries.extrema("motion_extrema", self._raw)

    def first_time_at(self, position, after=0.0):
        """The first time from `after` on at which the motion is at `position`, rounded down, or None if there is none.

        At that time the motion may not be there yet, but it is before the next float. The end of a motion that its solver
        brought near the target counts as being at the target with tolerance 0. With a positive tolerance it may never get there.
        """
        return queries.first_time("motion_first_time_at", self._raw, "position", position, after)

    def first_time_at_speed(self, speed, after=0.0):
        """The first time from `after` on at which the motion has the speed `speed`, with its sign, rounded down, or None.

        The speed 0 asks where the motion stands or turns back. The speeds that a jump passes over are never found. The end of the motion counts as having the target speed.
        """
        return queries.first_time("motion_first_time_at_speed", self._raw, "speed", speed, after)

    def phases(self):
        """The pieces of constant jerk that take time, in their order: a list of `queries.Phase(start, length, jerk, p, v, a)`.

        On each the motion is p + v u + a u²/2 + jerk u³/6 at the time start + u, up to the rounding of these numbers toward zero;
        `sample` has no such error. A motion that takes no time has no phases.
        """
        return queries.phases("motion_phases", self._raw)

    def _read(self, name, t, out):
        time = _number("t", t)
        try:
            _call(name, self._raw, time, out)
        except InvalidInput:
            if 0 <= time < math.inf:
                raise
            raise InvalidInput(f"t is a finite time >= 0, not {t!r}") from None


class GroupTrajectory(Trajectory):
    """The motion of one joint of a group that `plan_joints` planned in motion."""

    @property
    def duration(self):
        """The duration in seconds, the same number for every joint of the group."""
        seconds = ctypes.c_double()
        _call("motion_move_duration", self._raw, seconds)
        return seconds.value

    @property
    def recovery(self):
        """The time until which this joint may exceed a limit, if it starts outside its limits; 0.0 for a start within them. It is
        rounded up, so a sample at it is within the limits."""
        seconds = ctypes.c_double()
        _call("motion_move_recovery", self._raw, seconds)
        return seconds.value

    def sample(self, t):
        """The state at the time t >= 0, each value rounded toward zero. Without a jerk limit the acceleration jumps: at a
        switch it is that of the phase which begins there, and at t = 0 that of the first one."""
        state = _State()
        self._read("motion_move_sample", t, state)
        return State(state.p, state.v, state.a)

    def jerk(self, t):
        """The jerk from the time t >= 0 on, as for one joint, but rounded toward zero.

        It is a mix of the jerks of two motions, scaled on a line, and changes where either of them switches.
        """
        jerk = ctypes.c_double()
        self._read("motion_move_jerk", t, jerk)
        return jerk.value

    def extrema(self):
        """The least and the greatest position from the start to the end, each with the first time there: as for one joint."""
        return queries.extrema("motion_move_extrema", self._raw)

    def first_time_at(self, position, after=0.0):
        """The first time from `after` on at which the joint is at `position`, rounded down, or None if there is none.

        In position control with tolerance 0 the end counts as being at the target.
        """
        return queries.first_time("motion_move_first_time_at", self._raw, "position", position, after)

    def first_time_at_speed(self, speed, after=0.0):
        """The first time from `after` on at which the joint has the speed `speed`: as for one joint.

        A joint that follows another one on a line starts with the speed of that one times its ratio. `sample(0)` still gives its own start
        speed, which can differ by a hair. So for that speed the answer can be later than 0, or None."""
        return queries.first_time("motion_move_first_time_at_speed", self._raw, "speed", speed, after)

    def phases(self):
        """The pieces of constant jerk that take time: as for one joint. Two neighbors can have the same jerk."""
        return queries.phases("motion_move_phases", self._raw)


class Plan(list):
    """What `plan_joints` returns: a list with one motion for each joint.

    `cycles` is the number of control cycles in which the group arrives, or None without `cycle` or a group. The duration is
    `cycles * cycle` rounded up, so it can be one rounding step more than that product: count the cycles, and read the last state at
    the duration.
    """

    cycles = None


def _number(name, x):
    try:
        return ctypes.c_double(x).value
    except (TypeError, OverflowError):
        raise _wrong(f"{name} is a number, not {x!r}") from None


def _state(name, state):
    try:
        values = tuple(state)
    except TypeError:
        values = ()
    if len(values) != 3:
        raise _wrong(f"{name} is (position, velocity, acceleration), not {state!r}")
    return _State(*(_number(f"{name}.{field}", x) for field, x in zip(State._fields, values)))


def _lower(name, x, upper):
    """The limit in the other direction as the library has it, where 0 means the same as the upper one. Next to an upper one that is not 0, nobody
    who writes 0 here means that."""
    if x is None:
        return 0.0
    limit = _number(name, x)
    if limit == 0 and upper != 0:
        raise _wrong(f"{name} is a negative number, or None for the same limit in both directions, not {x!r}")
    return limit


def _limits(v_max, a_max, j_max, v_min=None, a_min=None):
    v, a, j = _number("v_max", v_max), _number("a_max", a_max), _number("j_max", j_max)
    return _Limits(v, a, j, _lower("v_min", v_min, v), _lower("a_min", a_min, a))


def _request(current, target, v_max, a_max, j_max, control, v_min=None, a_min=None, tolerance=0.0):
    controls = {"position": 0, "velocity": 1}
    if not isinstance(control, str) or control not in controls:
        raise _wrong(f"control is 'position' or 'velocity', not {control!r}")
    return _Input(controls[control], _state("current", current), _state("target", target),
                  _limits(v_max, a_max, j_max, v_min, a_min), _number("tolerance", tolerance))


def plan(current, target, v_max, a_max, j_max=math.inf, control="position", v_min=None, a_min=None, tolerance=0.0):
    """The fastest motion from `current` to `target`, each a (position, velocity, acceleration).

    In position control, tolerance is the extra distance allowed at the end of each move. It must be between
    0 and 1e9 inclusive. The joint continues from the position reached.
    control="velocity" reaches only the target's velocity and acceleration. Without j_max, or
    with j_max=math.inf, there is no jerk limit. v_max and a_max may be math.inf too, for no limit, and each limit
    may be 0, for what must never change; NoMotion, Unbounded and LimitRange belong to such limits.
    With finite v_max and both a_max and j_max infinite, a joint at rest within tolerance of a target at rest stays there.
    Otherwise the speed jumps and the motion goes at v_max to the target.
    A sample at a jump gives the speed after it.
    From a state outside the limits the joint first gets back within them. Until `recovery`, a limit may be exceeded.
    In general the way back is not the shortest of all: it is compared with ways that take the excess of the acceleration away at the full jerk.
    "Promise: the way back is the shortest of its kind" in spec/motion.md has the exact condition. `check` says whether a
    start is outside. One that is so far outside that a rounding step of binary64 is large against the limits is refused, and with a
    limit of 0 one outside raises NoMotion. An argument of the wrong shape or type raises
    InvalidInput, as a value outside the accepted range does. That error says which rule is broken and by what.

    If `current` and `target` are both in motion, a rounding error of `current` can need a long detour. Where that saves one, the
    limits may be raised by a hair, and speed, acceleration and jerk pass them by at most a relative 1e-12 in all. Nothing is
    raised for a `current` more than about 2.3e-13 (relative) past a limit, with a limit of 0, or in position control with a finite v_max above 999999999: give math.inf if no speed limit is meant. In every cycle use
    `replan` or a controller: each plan on the way uses up some of that room.

    `v_min` and `a_min` are the limits in the negative direction, as negative numbers. Without them, and with -v_max and -a_max, both directions have the
    same limits. Where one that is read differs, all limits have to be finite and not 0, j_max too, and no limit is raised as above.
    For differing limits in position control a return requires 2*j_max*(v_max - v_min) >= max(a_max**2, a_min**2), else InvalidInput.
    In this test use -v_max for an omitted v_min and -a_max for an omitted a_min.
    After any recovery the acceleration passes them by at most 2e-12 of the larger
    one, and in position control, until the motion ends, the speed by 2e-11.
    """
    request = _request(current, target, v_max, a_max, j_max, control, v_min, a_min, tolerance)
    raw = _Trajectory()
    try:
        _call("motion_plan", request, raw)
    except InvalidInput as error:
        raise _explained_start(error, request) from None
    return Trajectory(raw, request)


def replan(trajectory, count, cycle, current, target, v_max, a_max, j_max=math.inf, control="position", v_min=None, a_min=None, tolerance=0.0):
    """What a loop that plans in every cycle follows next: `trajectory` itself, or a new Trajectory.

    `trajectory` is one that `plan` or `replan` returned; it knows the request it was planned for. `count` is the number of its
    cycles that were commanded, each `cycle` seconds long, from 1e-6 to 1e3. `cycle` is the nominal period, the same in every
    call, and not a measured one: each change of it gives a new motion, which near a moving target
    can be a detour, so the loop can fail to arrive. Each joint needs
    its own trajectory and count. The other arguments are those of `plan`, with the last commanded state as `current`.

    The rest of the trajectory is kept if it was planned for the same control, target, tolerance and limits, `current` is
    `trajectory.sample(count * cycle)`, and no plan is strictly shorter. Else there is a new motion from `current`, or the error
    of `plan`: a changed limit is never ignored, and a wrong count is not a jump. After an error `trajectory` is still the
    motion to follow, under the limits it was planned for: count one cycle more and sample it, or follow
    `motion.stop` from the last commanded state. The sample at the old count again would be a dead stop.

        followed = motion.plan(state, **request)
        count = 0
        while count * cycle < followed.duration:
            count += 1
            state = followed.sample(count * cycle)
            new = motion.replan(followed, count, cycle, state, **request)
            if new is not followed:
                followed, count = new, 0

    It is proved that the time left goes down by at least `cycle` in every cycle of such a loop.
    """
    if not isinstance(trajectory, Trajectory) or trajectory._request is None:
        raise _wrong(f"trajectory is one that plan or replan returned, not {trajectory!r}")
    if not isinstance(count, int) or not 0 <= count < 2**64:
        raise _wrong(f"count is a number of cycles, not {count!r}")
    request = _request(current, target, v_max, a_max, j_max, control, v_min, a_min, tolerance)
    held = _Held(trajectory._request, trajectory._raw)
    code = _function("motion_replan")(held, count, _number("cycle", cycle), request)
    if code == _KEPT:
        return trajectory
    try:
        _raise("motion_replan", code)
    except InvalidInput as error:
        raise _explained_start(error, request) from None
    return Trajectory(held.trajectory, request)


def check(current, target, v_max, a_max, j_max=math.inf, control="position", v_min=None, a_min=None, tolerance=0.0):
    """The first rule that these values break, as a Reason, or None if they break none.

    The rules 17 to 19 say that the current state is outside the limits. Then `plan` recovers first where the width and rounding tests permit it. It refuses
    every other one.
    Duration alone gives no Reason. NoMotion, Unbounded and LimitRange also describe valid inputs.
    An argument of the wrong shape or type raises InvalidInput, as in `plan`.
    """
    return _reason("motion_check", _request(current, target, v_max, a_max, j_max, control, v_min, a_min, tolerance))


def _read(name, iterator):
    try:
        return list(iterator)
    except TypeError as error:
        raise _wrong(f"{name} cannot be read: {error}") from error


def _columns(**arguments):
    """Each argument as a list. Those without a length are read side by side, to one number past the shortest one, so that one
    that never ends is refused beside one that does. An iterator given for two arguments is refused: they would share its numbers."""
    columns, unread, seen = {}, {}, []
    for name, values in arguments.items():
        if type(values) is list:
            columns[name] = values
            continue
        try:
            iterator = iter(values)
        except TypeError:
            raise _wrong(f"{name} has one number for each joint, not {values!r}") from None
        if any(iterator is other for other in seen):
            raise _wrong(f"{name} is the same iterator as another argument, so the two would share its numbers")
        seen.append(iterator)
        if isinstance(values, Sized):
            columns[name] = _read(name, iterator)
        else:
            columns[name], unread[name] = [], iterator
    count = 0
    while unread and all(len(column) >= count for column in columns.values()):
        for name, iterator in unread.items():
            columns[name].extend(_read(name, itertools.islice(iterator, 1)))
        count += 1
    return list(columns.values())


def _numbers(name, values):
    return [_number(f"{name}[{i}]", x) for i, x in enumerate(values)]


def _same_joints(line, columns):
    if not isinstance(line, bool):
        raise _wrong(f"line is True or False, not {line!r}")
    count = len(columns[0])
    if count == 0 or any(len(column) != count for column in columns):
        raise _wrong(f"every argument has the same joints, at least one, not {[len(c) for c in columns]}")


def _joints(start, target, v_max, a_max, j_max, line=False):
    columns = _columns(start=start, target=target, v_max=v_max, a_max=a_max, j_max=j_max)
    columns = [_numbers(name, values) for name, values in zip(("start", "target", "v_max", "a_max", "j_max"), columns)]
    _same_joints(line, columns)
    count = len(columns[0])
    return _Axes((_Axis * count)(*(_Axis(p0, pf, _Limits(v, a, j)) for p0, pf, v, a, j in zip(*columns))), count, line)


def _special(request):
    """Whether some limit of these joints is infinite or zero. The C functions for joints from rest to rest take none, those for any joint do."""
    return any(limit in (0.0, math.inf) for axis in request.axes for limit in (axis.limits.v_max, axis.limits.a_max, axis.limits.j_max))


def _apart(request):
    """The arguments of `plan` for each of these joints."""
    return [((axis.start, 0.0, 0.0), (axis.target, 0.0, 0.0), axis.limits.v_max, axis.limits.a_max, axis.limits.j_max) for axis in request.axes]


def plan_axes(start, target, v_max, a_max, j_max, line=False):
    """The fastest joint move from `start` to `target`: one Trajectory for each joint.

    Every argument has one number for each joint. The joints take the same time up to
    rounding; one that has almost nothing to move may stay still. With `line` they keep to the straight line
    between start and target. An argument of the wrong shape or type raises InvalidInput. At least one argument has to end,
    and no iterator may be given twice.

    A number in `start` or `target` is a position at rest. A joint that starts or arrives moving has a state there,
    (position, velocity, acceleration). With one or more states, the answer and the errors are those of `plan_joints`
    for these joints, all with the mode "time", or all with "line". So they are if a limit is math.inf or 0, which mean what they do for `plan`.
    """
    start, target, v_max, a_max, j_max = _columns(start=start, target=target, v_max=v_max, a_max=a_max, j_max=j_max)
    try:
        request = _joints(start, target, v_max, a_max, j_max, line)
    except InvalidInput:  # a state is no number, so a move between two points at rest does not pay for this question
        if not any(isinstance(x, (tuple, list)) for x in (*start, *target)):
            raise
        request = None
    if request is None or _special(request):
        return _plan_moving(start, target, v_max, a_max, j_max, line)
    raw = (_Trajectory * request.count)()
    try:
        _call("motion_plan_axes", *request, raw, request.count)
    except InvalidInput as error:
        raise _explained(error, request) from None
    return [Trajectory(_Trajectory.from_buffer_copy(one)) for one in raw]


def _plan_moving(start, target, v_max, a_max, j_max, line):
    limits = [_numbers(name, values) for name, values in (("v_max", v_max), ("a_max", a_max), ("j_max", j_max))]
    _same_joints(line, (start, target, *limits))
    states = [[x if isinstance(x, (tuple, list)) else (_number(f"{name}[{i}]", x), 0.0, 0.0) for i, x in enumerate(values)]
              for name, values in (("start", start), ("target", target))]
    mode = "line" if line else "time"
    return plan_joints([Joint(*joint, mode=mode) for joint in zip(*states, *limits)])


def check_axes(start, target, v_max, a_max, j_max):
    """Why `plan_axes` refuses these joints: a Reason with the first joint that breaks a rule, or None.

    Every argument has one number for each joint, and at least one argument has to end.
    If a limit is math.inf or 0, it is the first joint that `check` has a Reason for."""
    request = _joints(start, target, v_max, a_max, j_max)
    if _special(request):
        reasons = (_reason("motion_check", _request(*joint, "position")) for joint in _apart(request))
        return next((reason._replace(joint=i) for i, reason in enumerate(reasons) if reason), None)
    return _reason("motion_check_axes", *request)


def _alone(i, joint):
    try:
        return plan(*joint).duration
    except FloatSettings:  # of the thread, and of no joint
        raise
    except Error as error:
        error.joint = i
        raise


def shortest_times(start, target, v_max, a_max, j_max):
    """The time in seconds that each joint would need alone, under its own limits.

    Every argument has one number for each joint, and at least one argument has to end.

    Without `line`, the largest is the common duration of `plan_axes`, up to rounding. TrajectoryDuration if the library
    found no answer within 7000 s for some joint alone. If a limit is math.inf or 0, these are the durations and the errors of `plan`.
    """
    request = _joints(start, target, v_max, a_max, j_max)
    if _special(request):
        return [_alone(i, joint) for i, joint in enumerate(_apart(request))]
    seconds = (ctypes.c_double * request.count)()
    try:
        _call("motion_shortest_times", request.axes, request.count, seconds, request.count)
    except InvalidInput as error:
        raise _explained(error, request) from None
    return list(seconds)


class Joint(NamedTuple):
    """One joint of `plan_joints`: what `plan` takes, and its mode.

    mode="time": arrives together with the other joints of its group, in the least time in which all can.
    mode="time_if_necessary": waits at a target at rest; the same as "time" if it has to arrive moving.
    mode="line": the group stays on the straight line between start and target, or NoLine is raised.
    mode="independent": its own fastest motion.
    mode="moving_together": another name for "time_if_necessary": only the joints that arrive moving arrive together.
    mode="all_if_moving": as "time" if some joint of the list arrives moving, and else as "independent". On every joint it says:
        all arrive together as soon as one of them arrives moving.
    mode="off": not planned. It goes on at its current acceleration; target and limits are not used and may be anything.

    `tolerance`, `v_min` and `a_min` are those of `plan`, in every mode. Where one that is read differs from the other direction, all limits read have to be finite and nonzero. On a line, a joint without v_max or a_max next to such a one can raise LimitRange.
    A line shared with such a joint has no way back. NoLine if any joint on it or the line itself starts outside its limits.
    """
    current: tuple
    target: tuple = (0.0, 0.0, 0.0)
    v_max: float = math.nan
    a_max: float = math.nan
    j_max: float = math.inf
    control: str = "position"
    mode: str = "time"
    v_min: float = None
    a_min: float = None
    tolerance: float = 0.0


_MODES = {"time": 0, "time_if_necessary": 1, "line": 2, "independent": 3, "off": 4, "moving_together": 1, "all_if_moving": 5}


def _joint(i, joint):
    """The C joint number i. A wrong shape or type is that joint's error."""
    try:
        if not isinstance(joint, Joint):
            raise _wrong(f"joint {i} is a Joint, not {joint!r}")
        if not isinstance(joint.mode, str) or joint.mode not in _MODES:
            raise _wrong(f"joint {i}: mode is one of {', '.join(_MODES)}, not {joint.mode!r}")
        try:
            if joint.mode == "off":  # target and limits are not used, so they may be anything
                joint = joint._replace(target=(0.0, 0.0, 0.0), v_max=0.0, a_max=0.0, j_max=0.0, v_min=None, a_min=None, tolerance=0.0)
            one = _request(joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control, joint.v_min, joint.a_min, joint.tolerance)
        except InvalidInput as error:
            raise _wrong(f"joint {i}: {error}") from None
    except InvalidInput as error:
        error.joint = i
        raise
    return _Joint(_MODES[joint.mode], one.control, one.current, one.target, one.limits, one.tolerance)


def _items(name, values):
    try:
        values = list(values)
    except TypeError:
        raise _wrong(f"{name} is a list, not {values!r}") from None
    if not values:
        raise _wrong(f"{name} is empty")
    return values


def _requests(joints):
    """The C joints of a list of them."""
    joints = _items("joints", joints)
    return (_Joint * len(joints))(*map(_joint, range(len(joints)), joints))


def _explained_joint(error, joints):
    """The error of a list of joints, saying why `plan` refuses the named one.

    One that is off is not planned, and its limits are not read."""
    joint = None if error.joint is None else joints[error.joint]
    if joint is None or joint.mode == _MODES["off"]:
        return error
    return _explained_start(error, _Input(joint.control, joint.current, joint.target, joint.limits, joint.tolerance))


def plan_joints(joints, min_duration=None, cycle=None):
    """Several joints, each a `Joint` with its own control and mode: one motion for each, from the same instant on.

    `joints` is read to its end first, so an iterator has to end.

    Every joint can start and arrive moving. The joints with "time" or "line", and those with "time_if_necessary" that have
    to arrive moving, are one group; a joint at rest at its target already is not part of it. The group arrives together in the
    least time in which it can, up to a relative 2^-38 and 2^-40 s: for 4 s that is 15.5 ps. A longer time is found instead where a shorter one is
    missed, which is rare (chapter 12 of spec/motion.md). One joint alone takes its own fastest motion. Several joints with "line" that
    start or arrive moving need states on one line: the same control, and speeds, accelerations and ways in one ratio, up to rounding.
    Otherwise NoLine is raised. Limits may be math.inf or 0 in a group too. A limit of 0 can leave a joint one duration only: the group takes it, or raises
    TrajectoryDuration without a joint if another one cannot. The speed of a joint with neither a_max nor j_max jumps, as in `plan`, but not
    on a line. Position control without any limit raises Unbounded in a group, also in the target state. InvalidInput without a `reason`
    is for a joint that a limit of 0 keeps at an acceleration that is not 0 and below 1e-6 in size, or at a speed or acceleration of 1e9 or more: `plan` takes
    it alone. LimitRange is also for a group that might be faster with 1e9 or more where there is no limit, and whose other joints do not
    need the time by themselves. Joints on a line get it, without the name of a joint, also if they might need that much to have a motion there.

    Where a joint starts in motion and a target is in motion, the limits of the whole group may be raised by a hair to save a detour, as those of one
    joint in `plan`. That includes a joint of the group that itself starts or arrives at rest. Only a joint that starts more than about 2.3e-13 past a limit
    or, in position control, has a finite v_max above 999999999 keeps its limits, and the others are raised all the same. A limit of 0 stays 0, and
    the other limits of its joint are raised. Speed and acceleration then pass the limits by at most a relative 1e-12 in all, or 2e-12 for a joint with "line",
    for one that starts more than about 2.3e-13 past a limit, and for one that goes on as it is because a limit is 0 or, with control "velocity", a_max and
    j_max are math.inf. Between the start and the end of the motion, both left out, the acceleration of a joint of such a
    group changes no faster than j_max allows, or within a relative 1e-12 of that if the limits were raised.

    A joint that starts outside its limits first gets back within them by itself, until the `recovery` of its motion. Then the group
    arrives together. Joints with "line" get back together and stay on their line, unless such a limit of any of them differs (`Joint` says which error that is), all with the same
    `recovery`, under the limits that hold for all. Until then a joint without a j_max has the acceleration of the joint that leads times its ratio, which can pass
    its own a_max, also if it starts within its limits. Pass such a joint with the acceleration that it has: where the speeds are near 0 and neither the
    targets nor the ways tell its ratio, that does, and without it NoLine can be raised or the ratio be off. If it is exactly at its target, at rest, it stands and does not count. If their states are not on one line, that is NoLine. A joint with v_max or a_max math.inf raises LimitRange, as in every group, only if it
    might need 1e9 or more to be faster. `min_duration` and `cycle` are about the whole motion, the way back included.

    `min_duration` and `cycle`, both in seconds, are about the group: it arrives at the first possible time that is not
    before min_duration and, with a cycle, after a whole number of control cycles, `cycles` of the answer.

    Do not call this in every cycle from the states of the last plan: joints whose targets are in motion may then never arrive. Keep the plan and
    sample it, or use `JointController`.

    No joint gets a motion on an error, and the error's `joint` is the place of one that caused it. InvalidInput has a
    `reason` if `plan` refuses that joint. What each mode promises: chapter 5 of spec/motion.md.
    """
    settings = [0.0 if x is None else _number(name, x) for name, x in (("min_duration", min_duration), ("cycle", cycle))]
    for name, x, given in zip(("min_duration", "cycle"), settings, (min_duration, cycle)):
        if given is not None and not 0 < x < math.inf:
            raise _wrong(f"{name} is a finite time > 0, not {given!r}")
    request = _requests(joints)
    count = len(request)
    raw, cycles, place = (_Move * count)(), ctypes.c_uint64(), ctypes.c_uint32()
    code = _function("motion_plan_joints")(request, count, _Settings(*settings), raw, count, cycles, place)
    try:
        _raise("motion_plan_joints", code, None if place.value == _NO_JOINT else place.value)
    except InvalidInput as error:
        raise _explained_joint(error, request) from None
    answer = Plan(map(_motion, raw))
    # 0 cycles is an answer too: a group that is at its targets at once. C has the same 0 for no group.
    answer.cycles = cycles.value if cycle is not None and any(one.shared for one in raw) else None
    return answer


class Span(NamedTuple):
    """When the first of several motions ends and when the last one does, in seconds, and the places of these two."""
    first: float
    last: float
    first_joint: int
    last_joint: int


def span(motions):
    """The duration of a whole plan, `last`, and when its first joint ends, `first`: a Span.

    `motions` is what `plan_joints` or `plan_axes` returned, or any other list of trajectories, at least one, that start together.
    It is read to its end first, so an iterator has to end.
    `first` is less than `last` where joints arrive separately: with "independent" or "time_if_necessary", and for a joint that
    is off or at its target already, which ends at 0. The joints of a group of `plan_joints` have the same duration, as the same number.
    Those of `plan_axes` arrive together too, but their durations can differ by rounding: do not ask
    first == last to learn whether joints arrived together. The motions are compared exactly.
    """
    motions = _items("motions", motions)
    raw, out = (_Move * len(motions))(), _Span()
    for i, one in enumerate(motions):
        if not isinstance(one, Trajectory):
            raise _wrong(f"motions[{i}] is a trajectory, not {one!r}")
        if isinstance(one, GroupTrajectory):
            raw[i] = one._raw
        else:
            move, own = raw[i], one._raw
            ctypes.memmove(ctypes.byref(move, _Move.words.offset), ctypes.byref(own), ctypes.sizeof(_Main))
            move.lead, move.down, move.way = own.lead, own.down, own.way
    _call("motion_moves_duration", raw, len(motions), out)
    return Span(out.first, out.last, out.first_joint, out.last_joint)


def _motion(move):
    if move.shared:
        return GroupTrajectory(_Move.from_buffer_copy(move))
    raw = _Trajectory()
    ctypes.memmove(ctypes.byref(raw), ctypes.byref(move, _Move.words.offset), ctypes.sizeof(_Main))
    raw.lead, raw.down, raw.way = move.lead, move.down, move.way
    return Trajectory(raw)


from . import queries  # noqa: E402  (it needs the names above)
from .queries import Extrema  # noqa: E402
from .controller import Controller, Output, stop  # noqa: E402  (it needs the names above)
from .joints_controller import JointController, JointsOutput  # noqa: E402
