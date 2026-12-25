"""The online loop for one joint, and the protective stop, over include/motion_controller.h.

    controller = motion.Controller(cycle=0.001)
    state = (0, 0, 0)
    while True:
        output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
        state = output.state            # command it, and pass it back in the next cycle
        if output.finished:
            break

While the commanded state is passed back and nothing else changes, one motion is followed. Any
change plans again. What is proved: "The controller" in spec/library-and-online-loop.md.
"""
import ctypes
import math
from typing import NamedTuple

from . import InvalidInput, State, Trajectory, _call, _Limits, _limits, _number, _State, _state, _Trajectory, _request

__all__ = ["Controller", "Output", "stop"]


class Output(NamedTuple):
    state: State
    finished: bool
    new_calculation: bool
    time: float


class _Controller(ctypes.Structure):
    _fields_ = [("cycle", ctypes.c_double), ("count", ctypes.c_uint64), ("mode", ctypes.c_uint32),
                ("control", ctypes.c_uint32), ("current", _State), ("target", _State), ("limits", _Limits),
                ("trajectory", _Trajectory)]


_IDLE, _STOPPING = 0, 2  # _Controller.mode before the first motion, and during a protective stop


class _Output(ctypes.Structure):
    _fields_ = [("state", _State), ("time", ctypes.c_double), ("finished", ctypes.c_uint32),
                ("new_calculation", ctypes.c_uint32)]


class Controller:
    """Call `update` once per cycle of `cycle` seconds (1e-6 to 1e3)."""

    def __init__(self, cycle):
        self._raw = _Controller()
        _call("motion_controller_init", ctypes.byref(self._raw), _number("cycle", cycle))

    def update(self, current, target, v_max, a_max, j_max=math.inf, control="position"):
        """The state to command now. On an error the controller is left as it was.

        During a protective stop the arguments are not read: it brakes on whatever they are, None included. A stop
        that begins while they are read, as in a sensor that calls `stop` and then fails, brakes in this cycle too."""
        request = None  # a null pointer, with which only a stop goes on
        if self._raw.mode != _STOPPING:
            try:
                request = ctypes.byref(_request(current, target, v_max, a_max, j_max, control))
            except Exception:
                if self._raw.mode != _STOPPING:
                    raise
        out = _Output()
        _call("motion_controller_update", ctypes.byref(self._raw), request, ctypes.byref(out))
        return Output(State(out.state.p, out.state.v, out.state.a), bool(out.finished),
                      bool(out.new_calculation), out.time)

    def stop(self, v_max, a_max, j_max=math.inf):
        """The protective stop: from the next `update` on, brake to rest whatever its input is.

        On an error, such as a limit out of range, the controller is left as it was, and does not stop."""
        limits = _limits(v_max, a_max, j_max)
        try:
            _call("motion_controller_stop", ctypes.byref(self._raw), ctypes.byref(limits))
        except InvalidInput:
            if self._raw.mode != _IDLE:
                raise
            raise InvalidInput("motion_controller_stop: no state was commanded yet, so there is nothing to stop. "
                               "Call update first") from None

    def release(self):
        """Ends a protective stop: the next `update` plans from its current state."""
        _call("motion_controller_release", ctypes.byref(self._raw))


def stop(current, v_max, a_max, j_max=math.inf):
    """The fastest stop from `current`, a (position, velocity, acceleration), as a Trajectory."""
    raw = _Trajectory()
    _call("motion_stop", ctypes.byref(_state("current", current)), ctypes.byref(_limits(v_max, a_max, j_max)),
          ctypes.byref(raw))
    return Trajectory(raw)
