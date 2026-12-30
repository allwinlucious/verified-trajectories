"""An exact judge of one joint with a single rate limit in a given duration (spec/motion.md, "one joint in a given duration").

Everything is decided on fractions. The end of an answer is the integral of its three pieces, added up here. A refusal is
checked on the whole step to the duration: the furthest and the least motion are convex and concave in the duration, so the
step is cut until each piece is blocked at both of its ends in one direction.

A case is `id level P Q u w M R T`, a quantity from u to w within M that changes at most at the rate R and takes its
integral from P to Q in the time T, or `id ramp P Q R T`, one constant rate. The answer is `id ok 1|-1 delta`: the level
u + delta or u - delta, or the rate; or `id ErrorInvalidInput` or `id ErrorImpossible`.
"""
import math
from fractions import Fraction as Q

from common import INVALID

IMPOSSIBLE = "ErrorImpossible"
LOW, HIGH = 1e-6, 1e9
DEEP = 300                                                 # halvings of a step before the check gives up


def before(t):
    """The binary64 number before t, or 0 at 0 and -0."""
    return math.nextafter(t, 0.0)


def gap(x):
    return Q(math.nextafter(x, math.inf)) - Q(x)


def valid(kind, x):
    if not all(map(math.isfinite, x)) or not 0 <= x[-1] <= 7000:
        return False
    if kind == "ramp":
        return LOW <= x[2] < HIGH
    if kind == "band":
        _, _, u, w, lo, hi, r, _ = x
        return all(LOW <= y < HIGH for y in (-lo, hi, r)) and lo <= u <= hi and lo <= w <= hi
    _, _, u, w, m, r, _ = x
    return LOW <= m < HIGH and LOW <= r < HIGH and abs(u) <= m and abs(w) <= m


def furthest(u, w, m, r, t):
    """The largest integral in the time t: up to the best level and back, both at the rate r. The change u to w fits."""
    level = min(m, (r * t + u + w) / 2)
    rise, fall = (level - u) / r, (level - w) / r
    return (u + level) / 2 * rise + level * (t - rise - fall) + (level + w) / 2 * fall


def possible_in(kind, x, low, high):
    """Whether a motion of some duration in [low, high] ends on target, or None if that stays open."""
    x = list(map(Q, x))
    d = x[1] - x[0]
    if kind == "ramp":
        return abs(d) <= x[2] * high
    _, _, u, w, m, r, _ = x
    low = max(low, abs(w - u) / r)
    if low > high:
        return False
    todo = [(low, high, 0)]
    while todo:
        a, b, depth = todo.pop()
        up = [furthest(u, w, m, r, t) >= d for t in (a, b)]
        down = [-furthest(-u, -w, m, r, t) <= d for t in (a, b)]
        if up[0] and down[0] or up[1] and down[1]:
            return True
        if not any(up) or not any(down):
            continue
        if depth == DEEP:
            return None
        mid = (a + b) / 2
        todo += [(a, mid, depth + 1), (mid, b, depth + 1)]
    return False


def check_line(kind, x, tokens):
    """`band` is `level` with the limits lo and hi in the place of m."""
    status, *numbers = tokens
    assert (status == INVALID) == (not valid(kind, x)), f"{status}: the input is {'valid' if valid(kind, x) else 'invalid'}"
    if status == INVALID:
        assert not numbers, "malformed error"
        return status
    t = x[-1]
    if status == IMPOSSIBLE:
        assert not numbers, "malformed error"
        # The step to t is open below: its lower end is blocked, or it does not count.
        low, high = Q(before(t)), Q(t)
        if possible_in(kind, x, low, high):
            inside = low + (high - low) / 2 ** 60
            assert t > 0 and possible_in(kind, x, low, low) and possible_in(kind, x, inside, high) is False, "refused, but it is possible"
        return status
    assert status == "ok" and len(numbers) == 2 and numbers[0] in ("1", "-1"), "malformed answer"
    sign, size = int(numbers[0]), float(numbers[1])
    assert math.isfinite(size) and math.copysign(1.0, size) > 0, "malformed size"
    p, q, *_ = map(Q, x)
    if kind == "ramp":
        assert Q(size) <= Q(x[2]), "above the acceleration limit"
        short = (q - p) * sign - Q(size) * Q(t)
        assert 0 <= short <= gap(size) * Q(t), f"the speed is off by {float(short)!r}"
        larger = Q(size) + gap(size)
        assert size == 0 if p == q else larger > Q(x[2]) or larger * Q(t) > (q - p) * sign, "a larger acceleration fits"
        return status
    if kind == "band":
        _, _, u, w, lo, hi, r, end = map(Q, x)
    else:
        _, _, u, w, hi, r, end = map(Q, x)
        lo = -hi
    level = u + sign * Q(size)
    assert lo <= level <= hi, "above the limit"
    first, last = abs(level - u) / r, abs(level - w) / r
    assert first + last <= end, "the ramps take longer than the duration"
    way = (u + level) / 2 * first + level * (end - first - last) + (level + w) / 2 * last
    short = (q - p - way) * sign
    most = gap(size) * end + (abs(u) + abs(w)) / 2 * (end - Q(before(t)))
    assert 0 <= short <= most, f"the end is off by {float(short)!r}, allowed {float(most)!r}"
    level = u + sign * (Q(size) + gap(size))                # with the next number
    first, last = abs(level - u) / r, abs(level - w) / r
    way = (u + level) / 2 * first + level * (end - first - last) + (level + w) / 2 * last
    assert not lo <= level <= hi or first + last > end or (q - p - way) * sign < 0, "a larger number fits"
    return status
