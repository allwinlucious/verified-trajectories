"""An exact judge of joints that arrive together as soon as they can (spec/motion.md, "no shorter common duration").

The motions of an answer are checked by check_fixed_duration_general.py. That no common duration is earlier is shown on
fractions: the durations up to the word before the answer are cut into intervals, on each of which one joint has no
motion to its target. For that the reach of the joint is bounded on the whole interval from its ends and its derivative,
so neither samples nor the argument of a planner (which durations can't be skipped) are part of the check.

A case is `id movinggeneral n` and for each joint `D v0 a0 vf af V A J`. The answer is `id ok n T` and for each joint
`P m ROW ROW` as in check_fixed_duration_general.py, or `id ErrorInvalidInput 0` or `id ErrorTrajectoryDuration 0`.
"""
import math
from fractions import Fraction as Q

import check_fixed_duration_general as one
from common import INVALID, sign

TOO_LONG = "ErrorTrajectoryDuration"
BITS = 420                                                 # of the square roots, after the leading one or the point
DEEP = 2600                                                # halvings of an interval before the check gives up


# --- one direction of a joint, blocked on a whole interval -------------------------------------------------

def root(x):
    """Fractions around the square root of x, equal if it is one of the fractions."""
    bits = BITS + max(0, x.denominator.bit_length() - x.numerator.bit_length()) // 2 if x else BITS
    low = Q(math.isqrt((x.numerator << 2 * bits) // x.denominator), 1 << bits)
    return (low, low) if low * low == x else (low, low + Q(1, 1 << bits))


class Direction:
    """How far one direction gets, in the units of `side`."""

    def __init__(self, joint, down):
        self.s = one.side(joint, down)
        self.l, self.r, self.b, self.f, self.v, self.a, self.e = self.s
        self.j = Q(joint[7])
        self.d = (-1 if down else 1) * Q(joint[0]) * self.j ** 2
        self.g = self.r - self.l
        self.edges = one.edges(self.s)
        self.ramps = [self.ramp(self.v - self.l), self.ramp(self.v - self.r)]
        # The level whose top speed is the limit, rounded up.
        room = self.v - self.r
        self.cap = root(room)[1] if room <= self.a ** 2 else room / self.a

    def ramp(self, gain):
        """The least time of a speed gain, rounded down."""
        return 2 * root(gain)[0] if gain <= self.a ** 2 else gain / self.a + self.a

    def levels(self, whole):
        """Fractions around the level of a motion whose ramps take this time together."""
        g, a = self.g, self.a
        if whole == 0:
            return Q(0), Q(0)
        x = whole / 2
        if x * x + g <= 2 * a * x:
            z = (x - g / x) / 2
            return z, z
        q = a * whole - g
        if q <= 4 * a * a:
            low, high = root(q)
            return low - a, high - a
        k = (q / 2 - 2 * a * a) / a
        return a + k, a + k

    def gain(self, y):
        return y * y if y <= self.a else self.a * y

    def impossible(self, low, high):
        """No duration of the interval has a motion with this change of state."""
        if len(self.edges) == 1:
            return not one.reaches(self.edges[0], high)
        first, (p, q, x, _), again = self.edges
        return not one.reaches(first, high) or sign(p - low, q, x) < 0 and not one.reaches(again, high)

    def first(self, w1, w2):
        """At least how far any motion gets whose ramps and cruise take a time in [w1, w2]."""
        y1, y2 = self.levels(w1)[0], self.levels(w2)[1]
        ends = []
        if y2 >= self.cap:                                 # with a cruise: longer is further
            s, t = self.ramps
            ends.append((2 * self.v * w2 - (self.v - self.l) * s - (self.v - self.r) * t) / 2)
        if y1 <= self.cap:
            y2 = min(y2, self.cap)
            most = self.r + max(self.gain(y1), self.gain(y2)) + self.r
            least = min(max(y1, Q(0)), y2)
            ends.append((max(most * w1, most * w2) - self.g * self.ramp(self.g + self.gain(least))) / 2)
        return max(ends) - self.e

    def slopes(self, w1, w2):
        """Bounds of the derivative of the reach: r + y^2 + y p / 2 for a level y up to a and its peak p, r + a^2 / 2 + a y
        above, and v in a cruise."""
        y1, y2, a = self.levels(w1)[0], self.levels(w2)[1], self.a
        out = [self.v] if y2 >= self.cap else []
        low, high = y1, min(y2, a, max(self.cap, y1))
        if low <= high:
            squares = low * low, high * high
            least = Q(0) if low <= 0 <= high else min(squares)
            peaks = [min(a, root(self.g + x)[i]) for i, x in enumerate((least, max(squares)))]
            products = [y * p for y in (low, high) for p in peaks]
            out += [self.r + least + min(products) / 2, self.r + max(squares) + max(products) / 2]
        if y2 > a:
            out += [self.r + a * a / 2 + a * y for y in (max(y1, a), y2)]
        return min(out), max(out)

    def bound(self, low, high):
        """At least how far any motion gets whose duration is in the interval, or None if there is none."""
        least = self.g / self.a                            # what the change of speed takes at the largest acceleration
        w1, w2 = max(low - self.f + self.b, least), high - self.f + self.b
        if w2 < least:
            return None
        bound = self.first(w1, w2)
        if bound < self.d or w1 == w2:
            return bound
        down, up = self.slopes(w1, w2)                     # from one end of the interval, along the steepest slope
        return min(bound, self.first(w1, w1) + (w2 - w1) * max(up, 0), self.first(w2, w2) + (w2 - w1) * max(-down, 0))

    def blocked(self, low, high):
        low, high = low * self.j, high * self.j
        if self.impossible(low, high):
            return True
        bound = self.bound(low, high)
        return bound is None or bound < self.d


def free(joints, end):
    """None if no duration in [0, end] is common to all joints. Otherwise an interval where that stays open."""
    tests = [Direction(joint, down) for joint in joints for down in (False, True)]
    todo = [(Q(0), Q(end), 0)]
    while todo:
        low, high, depth = todo.pop()
        found = next((i for i, test in enumerate(tests) if test.blocked(low, high)), None)
        if found is not None:
            tests.insert(0, tests.pop(found))              # likely the one for the next interval too
        elif depth == DEEP or low == high:
            return low, high
        else:
            mid = (low + high) / 2
            todo += [(mid, high, depth + 1), (low, mid, depth + 1)]
    return None


# --- an answer -------------------------------------------------------------------------------------------

def check_line(joints, tokens):
    status, count, *numbers = tokens
    valid = len(joints) > 0 and all(map(one.valid_joint, joints))
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if status != "ok":
        assert status in (INVALID, TOO_LONG) and int(count) == 0 and not numbers, "malformed error"
        if status == TOO_LONG:
            assert free(joints, one.T_HI) is None, "refused, but there is a common duration"
        return status
    assert int(count) == len(joints) and len(numbers) == 1 + 14 * len(joints), "incomplete answer"
    t, rest = float(numbers[0]), numbers[1:]
    assert one.valid_duration(t), "duration out of range"
    for index, joint in enumerate(joints):
        try:
            one.check_answer(joint, t, rest[14 * index:14 * index + 14])
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    if t > 0:
        left = free(joints, math.nextafter(t, 0.0))
        assert left is None, f"a common duration is earlier, near {float(left[0])!r}"
    return status
