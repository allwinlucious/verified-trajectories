"""Checks the formulas of bang.hpp against the definition of the problem, in numbers of 60 digits.

The speeds that a joint can have at one instant of a motion of the duration T form an interval, so the ways that it can go do too:
from the way under the lowest curve of the speed to that under the highest. T is possible if d lies between. That uses neither m nor z,
no case of the direction and no gap, so it is a second way to the same answer.
"""
import random, sys
from decimal import Decimal, getcontext
getcontext().prec = 60


def sqrt(x):
    return x.sqrt()


def highest(T, v0, vf, V, A):
    """The way under min(V, v0 + A t, vf + A (T - t))."""
    w = (v0 + vf + A * T) / 2
    if w <= V:
        return (2 * w * w - v0 * v0 - vf * vf) / (2 * A)
    return V * T - ((V - v0) ** 2 + (V - vf) ** 2) / (2 * A)


def possible(T, d, v0, vf, V, A):
    return T * A >= abs(vf - v0) and -highest(T, -v0, -vf, V, A) <= d <= highest(T, v0, vf, V, A)


def formulas(d, v0, vf, V, A):
    """(the least time, its blocked times or None)"""
    hi, lo = max(v0, vf), min(v0, vf)
    dv = hi - lo
    m = A * d - (hi + lo) * dv / 2
    up = hi if m >= 0 else -lo
    n = abs(m)
    if m == 0:
        T = dv / A
    elif up * up + n <= V * V:
        T = (dv + 2 * (sqrt(up * up + n) - up)) / A
    else:
        T = (dv + 2 * (V - up)) / A + (n - (V * V - up * up)) / (A * V)
    slow, k = (lo, m) if lo > 0 else (-hi, -m) if hi < 0 else (Decimal(0), m)
    if slow > 0 and 0 <= k < slow * slow:
        r = sqrt(slow * slow - k)
        return T, ((dv + 2 * slow - 2 * r) / A, (dv + 2 * slow + 2 * r) / A)
    return T, None


def share(rng):
    return Decimal(rng.random())


def main(count):
    rng = random.Random(1)
    gaps = 0
    hair = Decimal(10) ** -25
    for k in range(count):
        V, A = Decimal(rng.uniform(.1, 3)), Decimal(rng.uniform(.1, 5))
        v0, vf = V * Decimal(rng.choice([0, 1, -1, rng.uniform(-1, 1)])), V * Decimal(rng.choice([0, 1, -1, rng.uniform(-1, 1)]))
        ramp = (v0 + vf) * abs(vf - v0) / (2 * A)
        d = rng.choice([Decimal(rng.uniform(-3, 3)), ramp, ramp + Decimal(rng.uniform(-.3, .3)), Decimal(0), (v0 + vf) * share(rng)])
        T, blocked = formulas(d, v0, vf, V, A)
        ask = lambda t: possible(t, d, v0, vf, V, A)
        at_once = blocked and blocked[0] < T + 2 * hair  # nothing between the least time and the blocked ones
        assert ask(T + hair) or at_once, (k, "least time not possible", d, v0, vf, V, A)
        edges = [(Decimal(0), T)] + ([blocked] if blocked else [])
        for low, high in edges:
            for j in range(12):
                t = low + (high - low) * share(rng)
                assert not (low + hair < t < high - hair and ask(t)), (k, "possible and denied", t, d, v0, vf, V, A)
        if blocked:
            gaps += 1
            assert at_once or ask(blocked[0] - hair), k
            assert ask(blocked[1] + hair), k
        for j in range(40):
            t = T + hair + (blocked[1] - T if blocked and j % 2 else 10 * T + 1) * share(rng)
            inside = blocked and blocked[0] + hair < t < blocked[1] - hair
            assert ask(t) != bool(inside), (k, "wrong about", t, d, v0, vf, V, A)
    print(f"{count} requests, {gaps} with blocked times: the formulas agree with the definition")


main(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
