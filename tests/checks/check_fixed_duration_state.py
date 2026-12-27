"""Cases and an exact checker for rattle/fixed_duration_state (spec/motion.md, "one joint in a given duration").

    python tests/checks/check_fixed_duration_state.py cases [N [SEED]] > build/fixed_state.txt
    python tests/checks/check_fixed_duration_state.py check CASES RESULTS

Everything is decided on fractions. The end of an answer is the integral of its three pieces, added up here. A refusal is
checked on the whole step to the duration: the furthest and the least motion are convex and concave in the duration, so the
step is cut until each piece is blocked at both of its ends in one direction.

A case is `id level P Q u w M R T`, a quantity from u to w within M that changes at most at the rate R and takes its
integral from P to Q in the time T, or `id ramp P Q R T`, one constant rate. The answer is `id ok 1|-1 delta`: the level
u + delta or u - delta, or the rate; or `id ErrorInvalidInput` or `id ErrorImpossible`.
"""
import math
import random
from fractions import Fraction as Q

import rowcheck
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


# --- cases ----------------------------------------------------------------------------------------------

def number(rng, low=-6, high=9):
    return min(max(10.0 ** rng.uniform(low, high), LOW), math.nextafter(HIGH, 0))


def level_case(rng):
    m, r = rng.choice(((1.0, 1.0), (number(rng), number(rng)), (number(rng, -1, 1), number(rng, -1, 1)), (number(rng, 8, 9), number(rng, 8, 9))))
    state = lambda: rng.choice((0.0, m, -m, m * rng.uniform(-1, 1), m * rng.choice((1, -1)) * 10.0 ** rng.uniform(-12, 0)))
    u, w = state(), state()
    w = u if rng.random() < 0.15 else w
    t = min(7000.0, rng.choice((abs(w - u) / r, m / r)) * rng.choice((1.0, 10.0 ** rng.uniform(-1, 4), rng.uniform(1, 4))))
    if rng.random() < 0.1:
        t = rng.choice((0.0, 7000.0, 10.0 ** rng.uniform(-300, 3.8)))
    U, W, M, R, T = map(Q, (u, w, m, r, t))
    if R * T >= abs(W - U):
        up, low = furthest(U, W, M, R, T), -furthest(-U, -W, M, R, T)
        d = rng.choice((up, low, low + (up - low) * Q(rng.random()), up * Q(1 + rng.choice((1, -1)) * 10.0 ** rng.uniform(-17, -1)), (U + W) / 2 * T,
                        (U + W) / 2 * T + Q(m * t * rng.choice((1, -1)) * 10.0 ** rng.uniform(-18, 0))))
    else:
        d = Q((u + w) / 2 * t)
    p = rng.choice((0.0, 0.0, rng.uniform(-10, 10), m))
    return "level", (p, float(Q(p) + d), u, w, m, r, t)


def ramp_case(rng):
    r = rng.choice((1.0, number(rng), number(rng, 8, 9)))
    t = min(7000.0, 10.0 ** rng.uniform(-9, 3.9))
    p = rng.choice((0.0, r * t * rng.uniform(-2, 2)))
    d = r * t * rng.choice((1, -1)) * rng.choice((1.0, rng.uniform(0, 1.1), 10.0 ** rng.uniform(-20, 0), 1 + 10.0 ** rng.uniform(-17, -10), 0.0))
    return "ramp", (p, p + d, r, t)


def cases(n=3000, seed=1):
    rng = random.Random(seed)
    big = (9e8, 9e8)
    out = [
        ("level", (0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 2.0)), ("level", (0.0, 1.0, 0.0, 0.0, 1.0, 1.0, math.nextafter(2.0, 0))),
        ("level", (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)), ("level", (0.0, 5e-324, 0.0, 0.0, 1.0, 1.0, 0.0)), ("level", (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, -0.0)),
        ("level", (2.0, 2.0, 1.0, 1.0, 1.0, 1.0, -0.0)), ("level", (0.0, 5e-324, -1.0, -1.0, 1.0, 1.0, -0.0)), ("ramp", (1.0, 1.0, 1.0, -0.0)),
        ("level", (0.0, 3.0, 1.0, 1.0, 1.0, 1.0, 3.0)), ("level", (0.0, 0.5, 1.0, 2.0, 5.0, 3.0, 1 / 3)), ("level", (0.0, 0.5, 1.0, 2.0, 5.0, 3.0, math.nextafter(1 / 3, 1))),
        ("level", (-1.0, 2.0 ** -53, 1.0, 1.0, 2.0, 1.0, 1.0)), ("level", (0.0, 0.1, 0.3, 0.3, 0.3, 1.0, 0.1 / 0.3)), ("level", (0.0, 0.1, 0.3, 0.3, 0.3, 1.0, math.nextafter(0.1 / 0.3, 1))),
        ("level", (0.0, 5e-324, 0.0, 0.0, *big, 7000.0)), ("level", (0.0, 1e-5, 0.0, 0.0, *big, 7000.0)), ("level", (0.0, 1e300, 0.0, 0.0, *big, 7000.0)),
        ("level", (-1e308, 1e308, 0.0, 0.0, *big, 1.0)), ("level", (0.0, 1.0, 2.0, 0.0, 1.0, 1.0, 9.0)), ("level", (0.0, 1.0, 0.0, 0.0, 1.0, 1e9, 9.0)),
        ("level", (0.0, math.nan, 0.0, 0.0, 1.0, 1.0, 9.0)), ("level", (0.0, 1.0, 0.0, 0.0, 1.0, 1.0, math.nextafter(7000.0, 9e9))),
        ("ramp", (0.0, 1.0, 1.0, 1.0)), ("ramp", (0.0, 1.0, 1.0, math.nextafter(1.0, 0))), ("ramp", (0.0, 0.0, 1.0, 0.0)), ("ramp", (0.0, -5e-324, 1.0, 0.0)),
        ("ramp", (0.0, -5e-324, 1.0, 7000.0)), ("ramp", (0.0, 1.0, 0.0, 1.0)), ("ramp", (0.0, 1.0, 1.0, -1.0)), ("ramp", (1.0, 1.0, 9e8, 7000.0)),
    ]
    while len(out) < n:
        out.append(ramp_case(rng) if rng.random() < 0.2 else level_case(rng))
    return out


# --- files ----------------------------------------------------------------------------------------------

def read_case(words):
    kind, *numbers = words
    assert len(numbers) == {"level": 7, "ramp": 4}[kind], "bad case"
    return kind, tuple(map(float, numbers))


def check_row(case, tokens):
    return f"{case[0]} {check_line(*case, tokens)}"


def check(case_path, result_path):
    return rowcheck.check(rowcheck.read_cases(case_path, read_case), result_path, check_row)


def write_cases(*args):
    for index, (kind, x) in enumerate(cases(*map(int, args))):
        print(f"s{index} {kind} {' '.join(map(repr, x))}")


if __name__ == "__main__":
    rowcheck.command(__doc__, {"cases": (write_cases, 0, 2), "check": (check, 2, 2)})
