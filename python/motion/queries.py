"""Questions about a planned motion, from include/motion_queries.h: its least and greatest position, and when it is first at
a position or has a speed, and its phases. The methods of `Trajectory` and `GroupTrajectory` call them."""
import ctypes
import math
from typing import NamedTuple

from . import InvalidInput, _call, _number


class Extrema(NamedTuple):
    """The least and the greatest position of a motion, each with the first time there."""
    least: float
    least_at: float
    greatest: float
    greatest_at: float


class Phase(NamedTuple):
    """A piece of a motion on which the jerk is constant: its start and length in seconds, its jerk, and the state at its start."""
    start: float
    length: float
    jerk: float
    p: float
    v: float
    a: float


class _Range(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in Extrema._fields]


class _Instant(ctypes.Structure):
    _fields_ = [("found", ctypes.c_uint32), ("time", ctypes.c_double)]


class _Phase(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in Phase._fields]


class _Phases(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint64), ("phases", _Phase * 18)]


def _ask(name, raw, *rest):
    """The call, which refuses a motion that begins with a way back into its limits."""
    try:
        _call(name, raw, *rest)
    except InvalidInput:
        if not raw.lead:
            raise
        raise InvalidInput(f"{name}: the motion starts outside its limits, and this is answered only for one that starts within them") from None


def phases(name, raw):
    out = _Phases()
    _ask(name, raw, ctypes.byref(out))
    return [Phase(*(getattr(phase, field) for field in Phase._fields)) for phase in out.phases[:out.count]]


def extrema(name, raw):
    out = _Range()
    _ask(name, raw, ctypes.byref(out))
    return Extrema(*(getattr(out, field) for field in Extrema._fields))


def first_time(name, raw, what, value, after):
    """The answer of the function `name` for `value`, which an error calls `what`."""
    value, start, out = _number(what, value), _number("after", after), _Instant()
    try:
        _ask(name, raw, value, start, ctypes.byref(out))
    except InvalidInput:
        if not math.isfinite(value):
            raise InvalidInput(f"{what} is a finite number, not {value!r}") from None
        if not 0 <= start < math.inf:
            raise InvalidInput(f"after is a finite time >= 0, not {after!r}") from None
        raise
    return out.time if out.found else None
