"""Test cases for the duration-only problems, random and at the corners.

    python tests/cases_duration.py position   # id position D v_max a_max 0 t_f
    python tests/cases_duration.py jerk       # id jerk v0 vf a_max j_max t_f

Both have the same shape: an amount (distance, or velocity change) under a limit on its first derivative
and on its second, with a triangle/trapezoid boundary at amount = limit1² / limit2.
Add --profiles for the full input-range corners and prescribed-duration cases.
"""
import argparse
import math
import random
import sys
from fractions import Fraction as Q
from itertools import product


def range_cases():
    """The whole range of spec/jerk-velocity-1dof.md: its edges, its errors and its feasibility window."""
    low, high = 1e-6, math.nextafter(1e9, 0)
    top = sys.float_info.max
    good = (0.0, 1.0, 1.0, 1.0, 3.0)
    bad = {0: (math.inf, -math.inf, math.nan), 1: (math.inf, -math.inf, math.nan),
           2: (math.nextafter(low, 0), 1e9, 0.0, -1.0, math.inf, math.nan),
           3: (math.nextafter(low, 0), 1e9, 0.0, -1.0, math.inf, math.nan),
           4: (math.nextafter(1e-9, 0), -1.0, math.inf, -math.inf, math.nan, math.nextafter(7e3, math.inf), top)}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            yield tuple(row)
            if k < 4:
                yield (*row[:4], 0.0)
    for v0, vf in ((-top, top), (top, top), (-top, -top), (top, math.nextafter(top, 0)),
                   (1e30, math.nextafter(1e30, math.inf)), (math.nextafter(1e30, math.inf),) * 2,
                   (1e300, -1e300), (1e15, math.nextafter(1e15, math.inf)), (0.0, 7e12)):
        for limit, slope, duration in product((low, high), (low, high), (0.0, 1e-9, 7e3)):
            yield (v0, vf, limit, slope, duration)
    rng = random.Random(7)

    def limit():
        return rng.choice([low, high, math.exp(rng.uniform(math.log(low), math.log(high)))])

    for _ in range(3000):
        a, j = limit(), limit()
        t = rng.choice([1e-9, 7e3, math.exp(rng.uniform(math.log(1e-9), math.log(7e3))),
                        min(max(2 * a / j, 1e-9), 7e3)])
        ramp = min(Q(t) / 2, Q(a) / Q(j))
        reach = float(Q(j) * ramp * (Q(t) - ramp))  # the largest change that fits in t
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1, 1) * reach])
        change = reach * rng.choice([1.0, 1.0, 1 - 2**-40, 1 + 2**-40, rng.uniform(0, 1), rng.uniform(1, 2)])
        vf = v0 + rng.choice([-1, 1]) * change
        for _ in range(rng.randrange(4)):
            vf = math.nextafter(vf, rng.choice([-math.inf, math.inf]))
        yield (v0, vf, a, j, t)
        yield (v0, vf, a, j, 0.0)


def position_profile_cases():
    """Corners of the position spec's range, and every kind of rejected input."""
    low, high = 1e-6, math.nextafter(1e9, 0)
    t_low, t_high = 1e-9, 7e3
    tiny = math.ulp(0.0)
    huge = sys.float_info.max
    distances = (0.0, tiny, 1e-22, 1.0, 2e3, 12e6, 1e9, 6.999e12, huge)
    for d, v, a, t in product(distances, (low, 1.0, high), (low, 1.0, high), (0.0, t_low, 1.0, t_high)):
        yield (d, v, a, 0.0, t)
    # Both regime boundaries, the longest duration and the feasibility of a request, one float each way.
    near = lambda x: (math.nextafter(x, 0), x, math.nextafter(x, math.inf))
    for v, a in ((low, high), (high, low), (1.0, 1.0), (1.0, 4.0), (high, high), (low, low), (3.0, 7.0)):
        boundary = v*v/a
        longest = v*(t_high - v/a) if t_high >= 2*v/a else a*(t_high/2)**2
        for centre in (boundary, longest):
            for d in near(centre):
                optimum = 2*math.sqrt(d/a) if d <= boundary else d/v + v/a
                for t in (0.0, *near(optimum), 0.5*optimum, t_high):
                    if t and not t_low <= t <= t_high:
                        continue
                    yield (d, v, a, 0.0, t)
    # Rejected: each input outside its range.
    for d in (-tiny, -1.0, math.inf, -math.inf, math.nan):
        yield (d, 1.0, 1.0, 0.0, 0.0)
    for limit in (0.0, -1.0, math.nextafter(low, 0), 1e9, huge, math.inf, math.nan):
        yield (1.0, limit, 1.0, 0.0, 0.0)
        yield (1.0, 1.0, limit, 0.0, 0.0)
    for t in (tiny, math.nextafter(t_low, 0), -1.0, math.nextafter(t_high, math.inf), 1e13, huge,
              math.inf, -math.inf, math.nan):
        yield (1.0, 1.0, 1.0, 0.0, t)


def random_position_cases(rng, count):
    """Log-uniform over the whole accepted range, fastest and prescribed durations."""
    def log_uniform(lo, hi):
        return math.exp(rng.uniform(math.log(lo), math.log(hi)))
    for _ in range(count):
        v, a = log_uniform(1e-6, 1e9), log_uniform(1e-6, 1e9)
        boundary = v*v/a
        d = log_uniform(1e-12, 7e12) if rng.random() < 0.5 else boundary * log_uniform(1e-3, 1e3)
        optimum = 2*math.sqrt(d/a) if d <= boundary else d/v + v/a
        yield (d, v, a, 0.0, 0.0)
        duration = optimum * rng.uniform(0.5, 1.5)
        if duration >= 1e-9:
            yield (d, v, a, 0.0, duration)


def jerk_profile_cases():
    """Extra cases for the verified scurve binary. Zero requested duration means fastest."""
    low, high = 1e-6, math.nextafter(1e9, 0)
    t_low, t_high = 1e-9, 7e3
    yield from range_cases()
    tiny = math.ulp(0.0)
    states = list(product((-2000.0, 0.0, 2000.0), repeat=2))
    states += [(0.0, tiny), (tiny, 0.0), (-tiny, tiny), (2000.0, math.nextafter(2000.0, 0))]
    for state, limit, slope, duration in product(states, (low, high), (low, high), (0.0, t_low, t_high)):
        yield (*state, limit, slope, duration)
    # Exact trapezoid and triangle boundaries, and nearest floats on both sides.
    for limit, slope in ((low, high), (high, low), (1.0, 1.0), (1.0, 4.0)):
        boundary = limit**2/slope
        for amount in (math.nextafter(boundary, 0), boundary, math.nextafter(boundary, math.inf)):
            optimum = 2*math.sqrt(amount/slope) if amount <= boundary else amount/limit + limit/slope
            durations = (0.0, math.nextafter(optimum, 0), optimum, math.nextafter(optimum, math.inf))
            for duration in durations:
                if duration and not t_low <= duration <= t_high:
                    continue
                yield (0.0, amount, limit, slope, duration)
                yield (0.0, -amount, limit, slope, duration)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("problem", choices=["position", "jerk"])
    p.add_argument("-n", type=int, default=20000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--profiles", action="store_true")
    args = p.parse_args()
    rng = random.Random(args.seed)
    out = []
    for l1 in (0.1, 1.0, 10.0):
        for l2 in (0.1, 1.0, 100.0):
            boundary = l1 ** 2 / l2  # between triangle and trapezoid
            for amount in (0.0, 1e-9, boundary, math.nextafter(boundary, 0), math.nextafter(boundary, math.inf),
                           1.0, 100.0):
                out.append((amount, l1, l2))
    corner_count = len(out)
    for _ in range(args.n):
        l1 = math.exp(rng.uniform(math.log(0.1), math.log(10)))
        l2 = math.exp(rng.uniform(math.log(0.1), math.log(100)))
        amount = math.exp(rng.uniform(math.log(1e-4), math.log(1e3)))
        out.append((amount, l1, l2))
    if args.problem == "position":
        print("# id position D v_max a_max 0 t_f")
        lines = [(d, v, a, 0.0, 0.0) for d, v, a in out]
        prefix = "p"
    else:
        print("# id jerk v0 vf a_max j_max t_f")
        lines = []
        prefix = "j"
        for dv, a_max, j_max in out:
            v0 = rng.uniform(-5, 5)
            vf = v0 + dv if rng.random() < 0.5 else v0 - dv  # both directions
            lines.append((v0, vf, a_max, j_max, 0.0))
    if args.profiles:
        for values in lines[corner_count:]:
            x, y, a, j, _ = values
            amount, limit, slope = (x, y, a) if args.problem == "position" else (abs(y-x), a, j)
            optimum = 2*math.sqrt(amount/slope) if amount <= limit**2/slope else amount/limit + limit/slope
            duration = optimum * rng.uniform(0.5, 1.5)
            lines.append((*values[:4], duration))
        if args.problem == "position":
            lines.extend(random_position_cases(rng, args.n))
            lines.extend(position_profile_cases())
        else:
            lines.extend(jerk_profile_cases())
    for k, values in enumerate(lines):
        print(f"{prefix}{k:05d} {args.problem}", *values)


if __name__ == "__main__":
    main()
