"""An exact judge of the first duration that a group can do from a minimum on, or after whole cycles (spec/motion.md, "not before the
minimum duration" and "whole cycles"). check_joint_modes.py and check_library_limits.py ask it.

A joint is eight numbers (position control with a jerk limit), or `level` and six, or `ramp` and three, as in
check_fixed_duration_state.py, without the duration. With a limit for each direction it is `sided` and ten (position control, as in
check_moving_directional.py) or `band` and seven (`level` with the two limits in the place of one). For `sided` a duration is possible if the exact
table of that file has a motion for it, rounded up to binary64. The motions of an answer are checked by that file and by
check_fixed_duration_general.py. That nothing shorter is possible is shown on
fractions, by check_moving_axes_general.py's bound of how far a joint gets on a whole interval of durations. Neither samples
nor the argument of the program (which durations can't be skipped) are part of the check. The only tolerances are
those of each joint's own motion: the comparisons with the minimum duration and with a number of cycles are exact.
"""
import bisect
import math
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache

import check_fixed_directional as directed
import check_fixed_duration_general as one
import check_fixed_duration_state as plain
import check_moving_directional as moving
from check_moving_axes_general import DEEP, TOO_LONG, Direction
from common import INVALID

C_LO, C_HI = 1e-6, 1e3
SIZES = {"level": 6, "ramp": 3, "band": 7}


def is_plain(joint):
    """Whether the joint is ("level", (p, q, u, w, m, r)), ("band", (p, q, u, w, lo, hi, r)) or ("ramp", (p, q, r))."""
    return joint[0] in SIZES


def is_sided(joint):
    """Whether the joint is ("sided", (d, u, b, w, f, lo, hi, n, p, j))."""
    return joint[0] == "sided"


def valid_joint(joint):
    if is_sided(joint):
        return moving.valid(joint[1])
    return plain.valid(joint[0], (*joint[1], 0.0)) if is_plain(joint) else one.valid_joint(joint)


class PlainDirection:
    """`blocked` as of `Direction`, for a joint of check_fixed_duration_state.py. How far a motion can go is convex in the
    duration, so it falls short on a whole interval if it does at both ends."""

    def __init__(self, joint, down):
        self.kind, x = joint[0], list(map(Q, joint[1]))
        self.way, self.rate = x[1] - x[0], x[-1]
        if self.kind != "ramp":
            self.u, self.w = x[2:4]
            self.m = x[-2] if self.kind == "level" or not down else -x[4]
            self.change = abs(self.w - self.u)
            if down:
                self.way, self.u, self.w = -self.way, -self.u, -self.w
        else:
            self.change = abs(self.way)

    def blocked(self, low, high):
        if self.rate * high < self.change:
            return True
        return self.kind != "ramp" and all(plain.furthest(self.u, self.w, self.m, self.rate, t) < self.way for t in (low, high))


class SidedTest:
    """`blocked` for a joint of check_moving_directional.py, both directions at once. Between two of its marks the table does not change."""

    def __init__(self, joint):
        self.table = moving.table(joint)
        self.marks = moving.marks([joint], one.T_HI)

    @lru_cache(maxsize=None)
    def moves(self, place, gap):
        return self.table.moves((Q(self.marks[place]) + Q(self.marks[place + 1])) / 2 if gap else Q(self.marks[place]))

    def blocked(self, low, high):
        low, high = round_up(low), round_up(high)
        first = max(0, bisect.bisect_right(self.marks, low) - 1)
        for place in range(first, bisect.bisect_right(self.marks, high)):
            mark = self.marks[place]
            if low <= mark and self.moves(place, False):
                return False
            # A binary64 number of the interval between this mark and the next one.
            after = max(low, math.nextafter(mark, math.inf))
            if place + 1 < len(self.marks) and after <= high and after < self.marks[place + 1] and self.moves(place, True):
                return False
        return True


def tests_of(joint):
    if is_sided(joint):
        return [SidedTest(joint[1])]
    return [(PlainDirection if is_plain(joint) else Direction)(joint, down) for down in (False, True)]


def valid(kind, setting, joints):
    if not joints or not all(map(valid_joint, joints)):
        return False
    if not (math.isfinite(setting[0]) and setting[0] >= 0):
        return False
    return kind == "minimum" or math.isfinite(setting[1]) and C_LO <= setting[1] <= C_HI


def round_up(x):
    """The least binary64 number that is at least the fraction x."""
    t = float(x)
    return t if Q(t) >= x else math.nextafter(t, math.inf)


class Later:
    """The test of a joint that begins at the time `begin`, for the time at which it ends."""

    def __init__(self, test, begin):
        self.test, self.begin = test, begin

    def blocked(self, low, high):
        return high < self.begin or self.test.blocked(max(Q(0), low - self.begin), high - self.begin)


def possible_from(joints, low, high, unit=None, begins=None):
    """A duration in [low, high] at which it stays open whether all joints have a motion, or None if none has. With a
    unit, only its multiples from low to high count, and low and high are numbers of units. `begins` has the exact time at which
    each joint begins, if that is not 0 for all; then the answer is the common time at which they end."""
    if low > high:
        return None
    begins = begins or [0] * len(joints)
    tests = [Later(test, Q(begin)) if begin else test for joint, begin in zip(joints, begins) for test in tests_of(joint)]
    todo = [(low, high, 0)]
    while todo:
        low, high, depth = todo.pop()
        ends = (low, high) if unit is None else (low * unit, high * unit)
        found = next((i for i, test in enumerate(tests) if test.blocked(*ends)), None)
        if found is not None:
            tests.insert(0, tests.pop(found))              # likely the one for the next interval too
        elif depth == DEEP or low == high:
            return low
        elif unit is None:
            mid = (low + high) / 2
            todo += [(mid, high, depth + 1), (low, mid, depth + 1)]
        else:
            mid = (low + high) // 2
            todo += [(mid + 1, high, depth + 1), (low, mid, depth + 1)]
    return None


def sided_answer(case, found):
    """The rows of a joint with a limit for each direction, or those of its narrowed limits, which the solver may give where it finds none."""
    if not directed.directional(case):
        assert one.check_line((*case[:5], case[6], *case[8:]), ["ok", *found]) == "ok"
        return
    try:
        directed.check_rows(case, found, Counter())
    except (AssertionError, ValueError):
        narrow = directed.narrowed(case)
        if not one.valid_joint(narrow[:-1]):
            raise
        assert one.check_line(narrow, ["ok", *found]) == "ok"


def check_line(kind, setting, joints, tokens):
    status, count, *numbers = tokens
    fine = valid(kind, setting, joints)
    assert (status == INVALID) == (not fine), f"{status}: the input is {'valid' if fine else 'invalid'}"
    if not fine:
        assert int(count) == 0 and not numbers, "malformed error"
        return status
    least = Q(setting[0])
    unit = Q(setting[1]) if kind == "cycles" else None
    if unit:
        start, stop = math.ceil(least / unit), math.floor(Q(one.T_HI) / unit)
    if status != "ok":
        assert status == TOO_LONG and int(count) == 0 and not numbers, "malformed error"
        left = possible_from(joints, start, stop, unit) if unit else possible_from(joints, least, Q(one.T_HI))
        assert left is None, "refused, but a duration is possible"
        return status
    assert int(count) == len(joints) and len(numbers) == 3 + sum(3 if is_plain(q) else 14 for q in joints), "incomplete answer"
    rounds, k, t, rest = int(numbers[0]), int(numbers[1]), float(numbers[2]), numbers[3:]
    assert rounds >= 1 and (any(map(is_sided, joints)) or rounds <= 16 * len(joints) + 1), "too many rounds"
    assert one.valid_duration(t), "duration out of range"
    if unit:
        assert least <= k * unit <= Q(one.T_HI), "the number of cycles is out of range"
        assert t == round_up(k * unit), "not the duration of these cycles"
    else:
        assert least <= Q(t), "shorter than the minimum duration"
    for index, joint in enumerate(joints):
        try:
            if is_plain(joint):
                (name, *found), rest = rest[:3], rest[3:]
                assert name == "level", "malformed motion"
                assert plain.check_line(joint[0], (*joint[1], t), ["ok", *found]) == "ok"
            elif is_sided(joint):
                found, rest = rest[:14], rest[14:]
                sided_answer((*joint[1], t), found)
            else:
                found, rest = rest[:14], rest[14:]
                one.check_answer(joint, t, found)
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    left = possible_from(joints, start, k - 1, unit) if unit else (
        possible_from(joints, least, Q(math.nextafter(t, 0.0))) if t > 0 else None)
    assert left is None, f"a shorter duration is possible, near {float(left * (unit or 1))!r}"
    return status
