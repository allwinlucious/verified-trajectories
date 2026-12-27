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
again. What is proved: chapters 6 and 7 of spec/motion.md.
"""
import ctypes
from typing import NamedTuple

from . import (Error, InvalidInput, State, _explained_joint, _explained_stop, _function, _items, _Joint, _limits, _Limits, _Move, _NO_JOINT,
               _number, _raise, _requests, _Settings, _wrong)
from .controller import _IDLE, _Locked, _STOPPING, Output, _Output, _timing

__all__ = ["JointController", "JointsOutput"]


class JointsOutput(NamedTuple):
    joints: list  # an Output for each joint, in order
    finished: bool  # whether every joint has finished
    new_calculation: bool  # whether this call planned any joint


class _Held(ctypes.Structure):
    _fields_ = [("joint", _Joint), ("motion", _Move), ("count", ctypes.c_uint64),
                ("passed_low", ctypes.c_uint64), ("passed_high", ctypes.c_uint64)]


class _Head(ctypes.Structure):
    _fields_ = [("cycle", ctypes.c_double), ("mode", ctypes.c_uint64), ("size", ctypes.c_uint64),
                ("least", ctypes.c_double), ("whole", ctypes.c_uint64)]


class _Place(ctypes.Structure):
    _fields_ = [("now", _Held), ("next", _Held), ("answer", _Output)]


class _Flags(ctypes.Structure):
    _fields_ = [("finished", ctypes.c_uint32), ("new_calculation", ctypes.c_uint32)]


def _controller(count, cycle):
    """A head and places for `count` joints."""
    head, places = _Head(), (_Place * count)()
    _raise("motion_joints_controller_init", _function("motion_joints_controller_init")(ctypes.byref(head), places, count, cycle))
    return head, places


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
        head, self._places = _controller(1, _number("cycle", cycle))
        super().__init__(head)
        self._larger = {}  # the head and places that an `update` with more joints is about to put in: a stop empties it

    def __getstate__(self):
        with self._lock:
            return super().__getstate__(), type(self._places).from_buffer_copy(self._places)

    def __setstate__(self, state):
        head, self._places = state
        super().__setstate__(head)
        self._larger = {}

    def update(self, joints, min_duration=None, whole_cycles=False):
        """The states to command now, for a list of `motion.Joint`, one or more. The list is read to its end first, so an iterator has
        to end. On an error the controller is left as it was, and the error's `joint` is the place of a joint that caused it, or None. A joint that is off counts as finished from the first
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
        flags = _Flags()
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
                if self._raw.mode == _STOPPING:
                    request = timing = None  # also if the stop has begun since the joints were read
                elif request is None:
                    continue  # another thread has released it since: now the input counts
                head, places = self._raw, self._places
                if request is None:
                    count, settings = 0, None
                    out = (_Output * min(head.size, len(places)))()
                else:
                    count = len(request)
                    if count > len(places):  # every joint is planned again then, as by a new controller
                        head, places = _controller(count, head.cycle)
                    # under the lock, so that it is the cycle time of this update
                    settings = ctypes.byref(_Settings(timing.min_duration, head.cycle if timing.whole_cycles else 0.0))
                    out = (_Output * count)()
                try:
                    _named("motion_joints_controller_update", ctypes.byref(head), places, len(places), request, count, settings,
                           out, len(out), ctypes.byref(flags))
                except Error as error:
                    if request is None:
                        raise
                    if self._raw.mode == _STOPPING:
                        continue  # a signal handler has begun a stop, see below: it brakes, whatever is wrong with the joints
                    if isinstance(error, InvalidInput):
                        raise _explained_joint(error, request) from None
                    raise
                if head is not self._raw:
                    # The lock lets in a signal handler of this thread, before any instruction. A stop there is not replaced: before the
                    # next line the mode shows it, and after that it empties `_larger`. The other `update` is one call of C, so nothing
                    # comes between the look at `_larger` and the change.
                    self._larger.update(_raw=head, _places=places)
                    if self._raw.mode == _STOPPING:
                        continue
                    self.__dict__.update(self._larger)
                    if head is not self._raw:
                        continue
            break
        return JointsOutput([Output(State(one.state.p, one.state.v, one.state.a), bool(one.finished),
                                    bool(one.new_calculation), one.time, one.jerk) for one in out],
                            bool(flags.finished), bool(flags.new_calculation))

    def set_cycle(self, cycle):
        """Another cycle time from the next `update` on, which goes on along the same motions. Nothing is planned again.

        The times add up exactly, and the `time` of an output never goes down. After 2**53 cycles of one motion `update` raises
        InvalidInput. So does this call after 2**56 s on one motion, and an `update` that would get there after a change."""
        cycle = _number("cycle", cycle)  # before the lock: this can run code of the caller
        with self._lock:
            _raise("motion_joints_controller_set_cycle",
                   _function("motion_joints_controller_set_cycle")(ctypes.byref(self._raw), self._places, len(self._places), cycle))

    def stop(self, limits):
        """The protective stop: from the next `update` on, every joint brakes to rest whatever the input is.

        `limits` has (v_max, a_max, j_max), or (v_max, a_max, j_max, v_min, a_min), for each joint, in order, also for those that are off, and has to end. On an error, such as a limit out of
        range, the controller is left as it was, and no joint stops; `joint` of an error about a joint names the first that cannot stop."""
        limits = _items("limits", limits)
        request = (_Limits * len(limits))()
        for i, one in enumerate(limits):
            try:
                v_max, a_max, j_max, *lower = one
                v_min, a_min = lower or (None, None)
            except (TypeError, ValueError):
                error = _wrong(f"joint {i}: limits are (v_max, a_max, j_max), or these and (v_min, a_min), not {one!r}")
                error.joint = i if isinstance(error, InvalidInput) else None
                raise error from None
            try:
                request[i] = _limits(v_max, a_max, j_max, v_min, a_min)
            except InvalidInput as wrong:
                error = InvalidInput(f"joint {i}: {wrong}")
                error.joint = i
                raise error from None
        with self._lock:
            try:
                _named("motion_joints_controller_stop", ctypes.byref(self._raw), self._places, len(self._places), request, len(request))
            except InvalidInput as error:
                if error.joint is not None:
                    i = error.joint
                    raise _explained_stop(error, self._places[i].now.joint.current, request[i]) from None
                if self._raw.mode != _IDLE:
                    raise
                raise InvalidInput("motion_joints_controller_stop: no state was commanded yet, so there is nothing to stop. "
                                   "Call update first") from None
            self._larger.clear()

    def release(self):
        """Ends a protective stop: the next `update` plans every joint from its current state."""
        with self._lock:
            _raise("motion_joints_controller_release", _function("motion_joints_controller_release")(ctypes.byref(self._raw)))
