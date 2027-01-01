"""The online loop for one joint, and the protective stop, over include/motion_controller.h.

    controller = motion.Controller(cycle=0.001)
    state = (0, 0, 0)
    while True:
        output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
        state = output.state            # command it, and pass it back in the next cycle
        if output.finished:
            break

While the commanded state is passed back and nothing else changes, one motion is followed. Any
change plans again, also from a state outside the limits (`motion.plan` says how). What is proved: chapters 6 and 7 of spec/motion.md.
"""
import ctypes
import math
import threading
from typing import NamedTuple

from . import (InvalidInput, State, Trajectory, _call, _explained_start, _explained_stop, _Input, _Joint, _Limits, _limits, _Move, _number, _State, _state,
               _Trajectory, _request, _wrong)

__all__ = ["Controller", "Output", "stop"]


class Output(NamedTuple):
    state: State
    finished: bool
    new_calculation: bool
    time: float
    jerk: float  # of the motion from the time of this state on


class _Timing(ctypes.Structure):
    _fields_ = [("min_duration", ctypes.c_double), ("whole_cycles", ctypes.c_uint64)]


_IDLE, _STOPPING = 0, 2  # _Head.mode before the first motion, and during a protective stop


class _Output(ctypes.Structure):
    _fields_ = [("state", _State), ("time", ctypes.c_double), ("finished", ctypes.c_uint32),
                ("new_calculation", ctypes.c_uint32), ("jerk", ctypes.c_double)]


class _Held(ctypes.Structure):
    _fields_ = [("joint", _Joint), ("motion", _Move), ("count", ctypes.c_uint64),
                ("passed_low", ctypes.c_uint64), ("passed_high", ctypes.c_uint64)]


class _Head(ctypes.Structure):
    _fields_ = [("cycle", ctypes.c_double), ("mode", ctypes.c_uint64), ("size", ctypes.c_uint64),
                ("least", ctypes.c_double), ("whole", ctypes.c_uint64)]


class _Place(ctypes.Structure):
    _fields_ = [("now", _Held), ("next", _Held), ("answer", _Output)]


class _Controller(ctypes.Structure):
    _fields_ = [("head", _Head), ("place", _Place * 1)]


def _timing(min_duration, whole_cycles):
    """The timing asked for, with an error that says what is wrong with it."""
    least = 0.0 if min_duration is None else _number("min_duration", min_duration)
    if not 0 <= least < math.inf:
        raise _wrong(f"min_duration is a finite number of seconds, 0 or more, not {min_duration!r}")
    if not isinstance(whole_cycles, bool):
        raise _wrong(f"whole_cycles is True or False, not {whole_cycles!r}")
    return _Timing(least, whole_cycles)


class _Locked:
    """The memory of a controller, `_raw`, and a lock for the calls on it. `update` reads the memory, computes and writes it back,
    so a stop from another thread in between would be lost. The lock is held for a call alone, not while arguments are read: a
    sensor that hangs can't hold up a stop."""

    def __init__(self, raw):
        self._raw = raw
        self._lock = threading.RLock()

    def __getstate__(self):  # for copy and pickle, which can't take a lock
        with self._lock:
            return type(self._raw).from_buffer_copy(self._raw)

    def __setstate__(self, raw):
        _Locked.__init__(self, raw)


class Controller(_Locked):
    """Call `update` once per cycle of `cycle` seconds (1e-6 to 1e3).

    Any thread may call `stop`, `release` and `set_cycle` while another calls `update`. A stop that begins during an `update` brakes from the
    next one on."""

    def __init__(self, cycle):
        super().__init__(_Controller())
        _call("motion_controller_init", ctypes.byref(self._raw), _number("cycle", cycle))

    def update(self, current, target, v_max, a_max, j_max=math.inf, control="position", min_duration=None,
               whole_cycles=False, v_min=None, a_min=None, tolerance=0.0):
        """The state to command now. On an error the controller is left as it was.

        The motion lasts at least `min_duration` seconds, and with `whole_cycles` a whole number of control cycles. Both are part of
        the request: they count from the cycle in which it is new, and while it stays the same the motion is kept. If a value changes,
        `min_duration` counts from there again. A joint at rest at its target has arrived in the first cycle, whatever the two are. Any other
        joint has the limits of a group of one in `plan_joints`: a limit of 0 can leave one duration only, and if the two do not allow that
        one, the error is TrajectoryDuration. A joint that starts outside its limits gets back within them first, and that way counts too. With
        a limit of 0 that is NoMotion. A joint left at rest on its target by recovery alone can finish early.
        Velocity control does not read v_max. `tolerance`, `v_min` and `a_min` are those of `motion.plan`.

        During a protective stop the arguments are not read: it brakes on whatever they are, None included. A stop
        that begins while they are read, as in a sensor that calls `stop` and then fails, brakes in this cycle too."""
        out = _Output()
        while True:
            request = timing = None  # a null pointer, with which only a stop goes on
            if self._raw.head.mode != _STOPPING:
                try:
                    request = _request(current, target, v_max, a_max, j_max, control, v_min, a_min, tolerance)
                    timing = _timing(min_duration, whole_cycles)
                except Exception:
                    if self._raw.head.mode != _STOPPING:
                        raise
                    request = timing = None
            with self._lock:
                if request is None and self._raw.head.mode != _STOPPING:
                    continue  # another thread has released it since: now the input counts
                try:
                    if timing is None or not (timing.min_duration or timing.whole_cycles):
                        _call("motion_controller_update", ctypes.byref(self._raw), None if request is None else ctypes.byref(request),
                              ctypes.byref(out))
                    else:
                        _call("motion_controller_update_timed", ctypes.byref(self._raw), ctypes.byref(request), ctypes.byref(timing),
                              ctypes.byref(out))
                except InvalidInput as error:
                    if request is None:
                        raise
                    raise _explained_start(error, request) from None
            break
        return Output(State(out.state.p, out.state.v, out.state.a), bool(out.finished),
                      bool(out.new_calculation), out.time, out.jerk)

    def set_cycle(self, cycle):
        """Another cycle time from the next `update` on, which goes on along the same motion. Nothing is planned again.

        The times add up exactly, and the `time` of the output never goes down. After 2**53 cycles of one motion `update` raises
        InvalidInput. So does this call after 2**56 s on one motion, and an `update` that would get there after a change."""
        cycle = _number("cycle", cycle)  # before the lock: this can run code of the caller
        with self._lock:
            _call("motion_controller_set_cycle", ctypes.byref(self._raw), cycle)

    def stop(self, v_max, a_max, j_max=math.inf, v_min=None, a_min=None):
        """The protective stop: from the next `update` on, brake to rest whatever its input is.

        On an error the controller is left as it was, and does not stop. The errors are InvalidInput (a limit out of range, with a j_max an acceleration so far
        past a_max that `plan` refuses it, or no state commanded yet), TrajectoryDuration, and for limits that are infinite or 0 NoMotion (a joint that moves, with
        a_max=0 or j_max=0), Unbounded (neither a_max nor j_max) and LimitRange. An acceleration past either limit returns to that limit first."""
        limits = _limits(v_max, a_max, j_max, v_min, a_min)
        with self._lock:
            try:
                _call("motion_controller_stop", ctypes.byref(self._raw), ctypes.byref(limits))
            except InvalidInput as error:
                explained = _explained_stop(error, self._raw.place[0].now.joint.current, limits)
                if explained is error and self._raw.head.mode == _IDLE:  # nothing is wrong with the limits
                    raise InvalidInput("motion_controller_stop: no state was commanded yet, so there is nothing to stop. "
                                       "Call update first") from None
                raise explained from None

    def release(self):
        """Ends a protective stop: the next `update` plans from its current state."""
        with self._lock:
            _call("motion_controller_release", ctypes.byref(self._raw))


def stop(current, v_max, a_max, j_max=math.inf, v_min=None, a_min=None):
    """A stop from `current`, a (position, velocity, acceleration), as a Trajectory.

    The stop after any recovery is shortest as specified in chapter 7 of spec/motion.md. The limits are those of `plan`."""
    state, limits = _state("current", current), _limits(v_max, a_max, j_max, v_min, a_min)
    raw = _Trajectory()
    try:
        _call("motion_stop", ctypes.byref(state), ctypes.byref(limits), ctypes.byref(raw))
    except InvalidInput as error:
        raise _explained_stop(error, state, limits) from None
    return Trajectory(raw)
