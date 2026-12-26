"""The online loop for several joints, and the protective stop of all of them, over include/motion_joints_controller.h.

    controller = motion.JointController(cycle=0.001)
    joints = [motion.Joint((0, 0, 0), (1, 0, 0), v_max=1, a_max=2, j_max=10),
              motion.Joint((0, 0, 0), (0.2, 0, 0), v_max=1, a_max=2, j_max=10)]
    while True:
        output = controller.update(joints)
        # command output.joints[i].state, and pass each one back in the next cycle:
        joints = [joint._replace(current=one.state) for joint, one in zip(joints, output.joints)]
        if output.finished:
            break

A joint whose commanded state is passed back and that does not change otherwise keeps its motion, also while others are
planned again. The joints that arrive together, as the two above, are the exception: if one of them changes, all of them are planned
again, also while they move, to arrive together at the new targets. On a line that raises `NoLine` if no straight line leads
there from the state they are in. With another number of joints than before, every joint is planned
again. What is proved: "What is proved" in spec/many-axes-loop.md.
"""
import ctypes
import itertools
from typing import NamedTuple

from . import (MAX_AXES, InvalidInput, State, _explained_joint, _explained_start, _function, _Joint, _joint, _Joints, _limits, _Limits,
               _Move, _NO_JOINT, _number, _raise, _wrong)
from .controller import _IDLE, _Locked, _STOPPING, _stop_requests, Output, _Output, _timing

__all__ = ["JointController", "JointsOutput"]


class JointsOutput(NamedTuple):
    joints: list  # an Output for each joint, in order
    finished: bool  # whether every joint has finished
    new_calculation: bool  # whether this call planned any joint


class _Held(ctypes.Structure):
    _fields_ = [("joint", _Joint), ("motion", _Move), ("count", ctypes.c_uint64),
                ("passed_low", ctypes.c_uint64), ("passed_high", ctypes.c_uint64)]


class _Controller(ctypes.Structure):
    _fields_ = [("cycle", ctypes.c_double), ("mode", ctypes.c_uint64), ("size", ctypes.c_uint64),
                ("least", ctypes.c_double), ("whole", ctypes.c_uint64),
                ("held", _Held * MAX_AXES)]


class _Outputs(ctypes.Structure):
    _fields_ = [("joints", _Output * MAX_AXES), ("finished", ctypes.c_uint32), ("new_calculation", ctypes.c_uint32)]


class _Bounds(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint32), ("limits", _Limits * MAX_AXES)]


def _items(name, values):
    try:
        values = list(itertools.islice(values, MAX_AXES + 1))
    except TypeError:
        raise _wrong(f"{name} is a list, not {values!r}") from None
    if not 1 <= len(values) <= MAX_AXES:
        raise _wrong(f"there are 1 to {MAX_AXES} joints")
    return values


def _requests(joints):
    joints = _items("joints", joints)
    request = _Joints(len(joints))
    for i, joint in enumerate(joints):
        request.joints[i] = _joint(i, joint)
    return request


def _named(name, *arguments):
    """Calls the function with a place for the joint of an error, and raises the error if there is one."""
    place = ctypes.c_uint32()
    code = _function(name)(*arguments, ctypes.byref(place))
    _raise(name, code, None if place.value == _NO_JOINT else place.value)


class JointController(_Locked):
    """Call `update` once per cycle of `cycle` seconds (1e-6 to 1e3).

    Any thread may call `stop`, `release` and `set_cycle` while another calls `update`. A stop that begins during an `update` brakes from the
    next one on."""

    def __init__(self, cycle):
        super().__init__(_Controller())
        _raise("motion_joints_controller_init",
               _function("motion_joints_controller_init")(ctypes.byref(self._raw), _number("cycle", cycle)))

    def update(self, joints, min_duration=None, whole_cycles=False):
        """The states to command now, for 1 to 32 `motion.Joint`. On an error the controller is left as it was, and the
        error's `joint` is the place of a joint that caused it, or None. A joint that is off counts as finished from the first
        cycle on, also while it moves, so a loop that ends when the output is `finished` leaves it moving.

        The group arrives at the first possible time that is not before `min_duration` seconds and, with `whole_cycles`, at the end of a
        control cycle. Each joint that waits for no other keeps to both by itself. They count from the cycle in which a joint is
        planned. Another value of the two plans every joint again. A joint that is at rest at its target has arrived, whatever the two are.
        One that waits for no other has the limits of a group of one in `plan_joints`. A negative `min_duration` is refused also if no
        joint would use it.

        A call that plans a group in motion takes longer than one that follows: 0.1 to 0.4 ms for 6 joints and 0.6 to 1.5 ms for 32 in one
        measurement, and several times that where a detour is saved. On the way to a target in motion, change a joint only when it has a new target, see docs/library.md.

        During a protective stop the argument is not read: it brakes on whatever it is, None included. A stop
        that begins while it is read, as in a sensor that calls `stop` and then fails, brakes in this cycle too."""
        out = _Outputs()
        while True:
            request = timing = None  # a null pointer, with which only a stop goes on
            if self._raw.mode != _STOPPING:
                try:
                    request = _requests(joints)
                    timing = _timing(min_duration, whole_cycles)
                except Exception:
                    if self._raw.mode != _STOPPING:
                        raise
                    request = timing = None
            with self._lock:
                if request is None and self._raw.mode != _STOPPING:
                    continue  # another thread has released it since: now the input counts
                if request is not None:  # under the lock, so that it is the cycle time of this update
                    request.min_duration = timing.min_duration
                    request.cycle = self._raw.cycle if timing.whole_cycles else 0.0
                try:
                    _named("motion_joints_controller_update", ctypes.byref(self._raw), None if request is None else ctypes.byref(request),
                           ctypes.byref(out))
                except InvalidInput as error:
                    if request is None:
                        raise
                    raise _explained_joint(error, request) from None
                size = self._raw.size
            break
        return JointsOutput([Output(State(one.state.p, one.state.v, one.state.a), bool(one.finished),
                                    bool(one.new_calculation), one.time, one.jerk) for one in out.joints[:size]],
                            bool(out.finished), bool(out.new_calculation))

    def set_cycle(self, cycle):
        """Another cycle time from the next `update` on, which goes on along the same motions. Nothing is planned again.

        The times add up exactly, and the `time` of an output never goes down. After 2**53 cycles of one motion `update` raises
        InvalidInput. So does this call after 2**56 s on one motion, and an `update` that would get there after a change."""
        with self._lock:
            _raise("motion_joints_controller_set_cycle",
                   _function("motion_joints_controller_set_cycle")(ctypes.byref(self._raw), _number("cycle", cycle)))

    def stop(self, limits):
        """The protective stop: from the next `update` on, every joint brakes to rest whatever the input is.

        `limits` has (v_max, a_max, j_max) for each joint, in order, also for those that are off. On an error, such as a limit out of
        range, the controller is left as it was, and no joint stops."""
        limits = _items("limits", limits)
        request = _Bounds(len(limits))
        for i, one in enumerate(limits):
            try:
                v_max, a_max, j_max = one
            except (TypeError, ValueError):
                error = _wrong(f"joint {i}: limits are (v_max, a_max, j_max), not {one!r}")
                error.joint = i if isinstance(error, InvalidInput) else None
                raise error from None
            try:
                request.limits[i] = _limits(v_max, a_max, j_max)
            except InvalidInput as wrong:
                error = InvalidInput(f"joint {i}: {wrong}")
                error.joint = i
                raise error from None
        with self._lock:
            try:
                _named("motion_joints_controller_stop", ctypes.byref(self._raw), ctypes.byref(request))
            except InvalidInput as error:
                if error.joint is not None:
                    i = error.joint
                    raise _explained_start(error, *_stop_requests(self._raw.held[i].joint.current, request.limits[i])) from None
                if self._raw.mode != _IDLE:
                    raise
                raise InvalidInput("motion_joints_controller_stop: no state was commanded yet, so there is nothing to stop. "
                                   "Call update first") from None

    def release(self):
        """Ends a protective stop: the next `update` plans every joint from its current state."""
        with self._lock:
            _raise("motion_joints_controller_release", _function("motion_joints_controller_release")(ctypes.byref(self._raw)))
