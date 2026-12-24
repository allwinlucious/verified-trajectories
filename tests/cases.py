"""One case generator for every problem in the specs.

    python tests/cases.py PROGRAM [-n N] [--seed SEED] [--profiles]

PROGRAM is velocity, position, scurve, position_jerk, brake, velocity_state,
position_state, position_state_feasible, position_jerk_state,
position_jerk_general or sync. The output format of each program is the input
format of its binary and of oracle/ruckig; the default program is velocity.
"""
import argparse
import math
import random
import sys
from decimal import Decimal
from fractions import Fraction as Q
from itertools import product

from common import (PJGENERAL_EXAMPLES, PJSTATE_EXAMPLES, SYNC_BLOCKED_AXIS,
                    SYNC_KNOWN_AXIS, SYNC_REST_AXIS, blocked_interval, brake_error, d_ramp,
                    jerk_t_r, log_uniform, position_state_t_star)


# Velocity control (spec/velocity-1dof.md). The corpus still uses the old caps.

V, A_LO, A_HI, VELOCITY_T_LO, VELOCITY_T_HI = 1e6, 1e-6, 1e6, 1e-9, 1e13


def velocity_case_t_star(v0, vf, a_max, a_min):
    return (vf - v0) / a_max if vf >= v0 else (vf - v0) / a_min


def velocity_random(rng):
    scale = rng.choice([1.0, 10.0, 1e3, V])
    return rng.uniform(-scale, scale)


def velocity_cases(n, seed):
    rng = random.Random(seed)
    out = []

    def add(kind, v0, vf, a_max, a_min, t_f=0.0):
        out.append((f"{kind[0]}{len(out):05d}", kind, v0, vf, a_max, a_min, t_f))

    accs = [A_LO, 1.0, A_HI]
    for v0 in [-V, -1.0, 0.0, 1.0, V]:
        for vf in [-V, -1.0, 0.0, 1.0, V, math.nextafter(v0, math.inf), math.nextafter(v0, -math.inf)]:
            if abs(vf) > V:
                continue
            for a_max in accs:
                for a_min in [-a for a in accs]:
                    add("fastest", v0, vf, a_max, a_min)
                    t = velocity_case_t_star(v0, vf, a_max, a_min)
                    for t_f in sorted({VELOCITY_T_LO, VELOCITY_T_HI, min(max(t, VELOCITY_T_LO), VELOCITY_T_HI)}):
                        add("with_duration", v0, vf, a_max, a_min, t_f)
    add("with_duration", -5 * 2.0 ** -39, 98304.0, 32768.0, -1.0, 3.0)
    add("with_duration", -17 * 2.0 ** -44, 8192.0, 8192.0, -1.0, 1.0)
    for k in range(n):
        if k % 2:
            v0, vf = velocity_random(rng), velocity_random(rng)
            a_max, a_min = log_uniform(rng, A_LO, A_HI), -log_uniform(rng, A_LO, A_HI)
        else:
            v0, vf = rng.uniform(-10, 10), rng.uniform(-10, 10)
            a_max, a_min = log_uniform(rng, 0.1, 100), -log_uniform(rng, 0.1, 100)
        if rng.random() < 0.1:
            vf = v0
        add("fastest", v0, vf, a_max, a_min)
        t = velocity_case_t_star(v0, vf, a_max, a_min)
        for factor in (rng.uniform(0.2, 0.999), 1.0, rng.uniform(1.001, 5.0)):
            t_f = min(max(t * factor, VELOCITY_T_LO), VELOCITY_T_HI)
            add("with_duration", v0, vf, a_max, a_min, t_f)
    return out


# Rest-to-rest position and jerk-limited velocity (spec/position-1dof.md, spec/jerk-velocity-1dof.md).

def scurve_range_cases():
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
        reach = float(Q(j) * ramp * (Q(t) - ramp))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1, 1) * reach])
        change = reach * rng.choice([1.0, 1.0, 1 - 2**-40, 1 + 2**-40, rng.uniform(0, 1), rng.uniform(1, 2)])
        vf = v0 + rng.choice([-1, 1]) * change
        for _ in range(rng.randrange(4)):
            vf = math.nextafter(vf, rng.choice([-math.inf, math.inf]))
        yield (v0, vf, a, j, t)
        yield (v0, vf, a, j, 0.0)


def position_profile_cases():
    low, high = 1e-6, math.nextafter(1e9, 0)
    t_low, t_high = 1e-9, 7e3
    tiny = math.ulp(0.0)
    huge = sys.float_info.max
    distances = (0.0, tiny, 1e-22, 1.0, 2e3, 12e6, 1e9, 6.999e12, huge)
    for d, v, a, t in product(distances, (low, 1.0, high), (low, 1.0, high), (0.0, t_low, 1.0, t_high)):
        yield (d, v, a, 0.0, t)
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
    for d in (-tiny, -1.0, math.inf, -math.inf, math.nan):
        yield (d, 1.0, 1.0, 0.0, 0.0)
    for limit in (0.0, -1.0, math.nextafter(low, 0), 1e9, huge, math.inf, math.nan):
        yield (1.0, limit, 1.0, 0.0, 0.0)
        yield (1.0, 1.0, limit, 0.0, 0.0)
    for t in (tiny, math.nextafter(t_low, 0), -1.0, math.nextafter(t_high, math.inf), 1e13, huge,
              math.inf, -math.inf, math.nan):
        yield (1.0, 1.0, 1.0, 0.0, t)


def random_position_cases(rng, count):
    for _ in range(count):
        v, a = log_uniform(rng, 1e-6, 1e9), log_uniform(rng, 1e-6, 1e9)
        boundary = v*v/a
        d = log_uniform(rng, 1e-12, 7e12) if rng.random() < 0.5 else boundary * log_uniform(rng, 1e-3, 1e3)
        optimum = 2*math.sqrt(d/a) if d <= boundary else d/v + v/a
        yield (d, v, a, 0.0, 0.0)
        duration = optimum * rng.uniform(0.5, 1.5)
        if duration >= 1e-9:
            yield (d, v, a, 0.0, duration)


def jerk_profile_cases():
    low, high = 1e-6, math.nextafter(1e9, 0)
    t_low, t_high = 1e-9, 7e3
    yield from scurve_range_cases()
    tiny = math.ulp(0.0)
    states = list(product((-2000.0, 0.0, 2000.0), repeat=2))
    states += [(0.0, tiny), (tiny, 0.0), (-tiny, tiny), (2000.0, math.nextafter(2000.0, 0))]
    for state, limit, slope, duration in product(states, (low, high), (low, high), (0.0, t_low, t_high)):
        yield (*state, limit, slope, duration)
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


def ramp_duration_cases(problem, n, seed, profiles):
    rng = random.Random(seed)
    out = []
    for l1 in (0.1, 1.0, 10.0):
        for l2 in (0.1, 1.0, 100.0):
            boundary = l1 ** 2 / l2
            for amount in (0.0, 1e-9, boundary, math.nextafter(boundary, 0), math.nextafter(boundary, math.inf),
                           1.0, 100.0):
                out.append((amount, l1, l2))
    corner_count = len(out)
    for _ in range(n):
        l1 = math.exp(rng.uniform(math.log(0.1), math.log(10)))
        l2 = math.exp(rng.uniform(math.log(0.1), math.log(100)))
        amount = math.exp(rng.uniform(math.log(1e-4), math.log(1e3)))
        out.append((amount, l1, l2))
    if problem == "position":
        lines = [(d, v, a, 0.0, 0.0) for d, v, a in out]
    else:
        lines = []
        for dv, a_max, j_max in out:
            v0 = rng.uniform(-5, 5)
            vf = v0 + dv if rng.random() < 0.5 else v0 - dv
            lines.append((v0, vf, a_max, j_max, 0.0))
    if profiles:
        for values in lines[corner_count:]:
            x, y, a, j, _ = values
            amount, limit, slope = (x, y, a) if problem == "position" else (abs(y-x), a, j)
            optimum = 2*math.sqrt(amount/slope) if amount <= limit**2/slope else amount/limit + limit/slope
            duration = optimum * rng.uniform(0.5, 1.5)
            lines.append((*values[:4], duration))
        if problem == "position":
            lines.extend(random_position_cases(rng, n))
            lines.extend(position_profile_cases())
        else:
            lines.extend(jerk_profile_cases())
    return lines


# Rest-to-rest jerk-limited position (spec/position-jerk-1dof.md).

def position_jerk_profile_cases():
    low, high = 1e-6, 1e6
    for v, a, j in product((low, 1.0, high), repeat=3):
        av, aa, aj = map(Decimal, (v, a, j))
        distances = [0.0, math.ulp(0.0), 2e3]
        for threshold in (float(av * jerk_t_r(av, aa, aj)), float(2 * aa**3 / aj**2)):
            distances.extend((math.nextafter(threshold, 0), threshold,
                              math.nextafter(threshold, math.inf)))
        for D in distances:
            if D <= 2e3:
                yield D, v, a, j


def position_jerk_cases(n=20000, seed=1, profiles=False):
    rng = random.Random(seed)
    out = []
    for v in (0.1, 1.0, 10.0):
        for a in (0.1, 1.0, 10.0):
            for j in (1.0, 100.0):
                for D in (1e-6, 0.01, 1.0, 100.0, v * float(jerk_t_r(Decimal(v), Decimal(a), Decimal(j)))):
                    out.append((D, v, a, j))
    for _ in range(n):
        out.append((log_uniform(rng, 1e-4, 1e3), log_uniform(rng, 0.1, 10),
                    log_uniform(rng, 0.1, 100), log_uniform(rng, 1, 1e4)))
    if profiles:
        out.extend(position_jerk_profile_cases())
    return out


# Braking (spec/brake-1dof.md).

def brake_acceleration(rng, v0, v_max, a_max, j):
    """Any acceleration that an axis at v0 can still remove within the speed limit."""
    down, up = (min(a_max, math.sqrt(2 * j * (v_max + side * v0))) for side in (1, -1))
    return rng.uniform(-down, up) * (1 - 1e-12)


def brake_slowing_cases(rng, n, low=None, high=None):
    """States that already slow down, with more acceleration than an axis that speeds up may have.

    They need a0^2 <= 2 j (v_max + |v0|), and have a0^2 > 2 j (v_max - |v0|). One in four is on that edge or a few
    floats from it, on either side, so some of them can't stop (brake_error tells which).
    """
    ranges = ((0.1, 10), (0.1, 100), (1, 1e4)) if low is None else ((low, high),) * 3
    made = 0
    while made < n:
        v_max, a_max, j = (min(max(log_uniform(rng, *r), r[0]), r[1]) for r in ranges)
        v0 = rng.choice([1.0, rng.random()]) * v_max
        least, most = (math.sqrt(2 * j * (v_max + side * v0)) for side in (-1, 1))
        if rng.random() < 0.25 and most <= a_max:
            a0 = most
            for _ in range(rng.randrange(4)):
                a0 = math.nextafter(a0, rng.choice([0.0, math.inf]))
        elif least < a_max:
            a0 = rng.uniform(least, min(a_max, most)) * (1 - 1e-12)
        else:
            continue
        if a0 > a_max or Q(a0)**2 <= 2 * Q(j) * (Q(v_max) - Q(v0)):
            continue
        made += 1
        sign = rng.choice([1, -1])
        yield sign * v0, -sign * a0, a_max, j, v_max


def brake_during_cases(rng, n):
    """States inside the fastest stop from a random speed, as a controller that is asked again holds them.

    They are in its first ramp, its hold at full deceleration and its last ramp in turn.
    """
    made = 0
    while made < n:
        v_max, a_max, j = log_uniform(rng, 0.1, 10), log_uniform(rng, 0.1, 100), log_uniform(rng, 1, 1e4)
        start = rng.uniform(0.05, 1) * v_max
        peak = min(a_max, math.sqrt(j * start))
        ramp = peak / j
        hold = start / peak - ramp
        phase = ("rise", "hold", "fall")[made % 3]
        if phase == "hold" and peak < a_max:
            continue
        part = rng.random()
        if phase == "rise":
            t = part * ramp
            v, a = start - j * t * t / 2, -j * t
        elif phase == "hold":
            v, a = start - peak * (ramp / 2 + part * hold), -peak
        else:
            t = part * ramp
            v, a = j * t * t / 2, -j * t
        made += 1
        sign = rng.choice([1, -1])
        yield phase, (sign * v, sign * a, a_max, j, v_max)


def brake_profile_cases():
    low, high = 1e-6, math.nextafter(1e9, 0)
    tiny = math.ulp(0.0)
    for v_max, a_max, j in product((low, high), repeat=3):
        for v0 in (-v_max, -tiny, 0.0, tiny, v_max):
            ends = []
            for sign in (-1, 1):  # the most acceleration in each direction
                room = 2*Q(j)*(Q(v_max) - sign*Q(v0))
                tight = min(a_max, math.sqrt(float(room)))
                while Q(tight)**2 > room:
                    tight = math.nextafter(tight, 0)
                ends.append(sign*tight)
            for a0 in sorted({ends[0], -tiny, 0.0, tiny, ends[1]}):
                if ends[0] <= a0 <= ends[1]:
                    yield v0, a0, a_max, j, v_max
    for sign in (-1, 1):
        for v0 in (-0.5, 0.5):
            yield sign*v0, float(sign), 1.0, 1.0, 1.0
        for v0 in (math.nextafter(-0.5, -math.inf), -0.5, math.nextafter(-0.5, 0)):
            yield sign*v0, float(sign), 1.0, 1.0, 2.0
        a0 = math.nextafter(1.0, 2.0)
        yield -sign*(a0*a0/2), sign*a0, 2.0, 1.0, 2.0


def brake_cases(n=20000, seed=1, profiles=False):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        v_max = log_uniform(rng, 0.1, 10)
        a_max = log_uniform(rng, 0.1, 100)
        j = log_uniform(rng, 1, 1e4)
        v0 = rng.uniform(-v_max, v_max)
        rows.append((v0, brake_acceleration(rng, v0, v_max, a_max, j), a_max, j, v_max))
    if profiles:
        rows.extend(brake_profile_cases())
        rows.extend(brake_slowing_cases(rng, max(200, n // 10)))
    return rows


# Velocity control from any state (spec/velocity-state-1dof.md).

def velocity_state_edge_cases():
    out = []
    for v in (0.0, 1.5, -3.2):
        out.append(("zero_rest", v, 0.0, v, 0.0, 2.0, 10.0))
    for a_max, j in ((1.0, 1.0), (5.0, 20.0), (10.0, 100.0)):
        for v0 in (-10.0, -0.5, 0.0, 0.5, 10.0):
            for a0 in (-a_max, -0.5 * a_max, 0.0, 0.5 * a_max, a_max):
                out.append(("brake", v0, a0, 0.0, 0.0, a_max, j))
        for a0 in (-a_max, -0.4 * a_max, 0.4 * a_max, a_max):
            v0 = -(a0 * abs(a0)) / (2 * j)
            out.append(("brake_direct", v0, a0, 0.0, 0.0, a_max, j))
    out.append(("scurve", 1.0, 0.0, 0.1, 0.0, 2.0, 10.0))
    for a_max, j in ((1.0, 1.0), (2.0, 10.0), (10.0, 50.0)):
        thresh = a_max * a_max / j
        for dv in (0.0, 0.25 * thresh, thresh, 2.5 * thresh, -0.25 * thresh, -thresh, -2.5 * thresh):
            out.append(("scurve", 1.25, 0.0, 1.25 + dv, 0.0, a_max, j))
    for a0 in (-2.0, 2.0):
        for af in (-2.0, -1.0, 0.0, 1.0, 2.0):
            for dv in (-5.0, -0.1, 0.0, 0.1, 5.0):
                out.append(("reversal", 0.0, a0, dv, af, 2.0, 4.0))
    out.append(("zero_collapse", 0.0, 1.0, 1e-16, 1.0, 2.0, 1.0))
    out.append(("direct_boundary", 2.0 ** -200, 2.0, 1.5, 1.0, 10.0, 1.0))
    for a0, af, a_max, j in (
        (-2.0, -2.0, 10.0, 1.0), (-2.0, -1.0, 10.0, 1.0), (2.0, 1.0, 10.0, 1.0),
        (1.0, -1.0, 2.0, 1.0), (0.5, 1.5, 2.0, 3.0), (-1.5, 0.5, 2.0, 3.0),
    ):
        dv0 = (a0 + af) * abs(af - a0) / (2 * j)
        for delta in (-1e-3, -1e-6, 0.0, 1e-6, 1e-3):
            out.append(("direct_boundary", 0.0, a0, dv0 + delta, af, a_max, j))
        dv_sat_pos = (a_max * a_max - (a0 * a0 + af * af) / 2) / j
        dv_sat_neg = -(a_max * a_max - (a0 * a0 + af * af) / 2) / j
        for dv_b in (dv_sat_pos, dv_sat_neg):
            for scale in (1.0 - 1e-6, 1.0, 1.0 + 1e-6):
                out.append(("sat_boundary", 0.0, a0, dv_b * scale, af, a_max, j))
    for a0 in (-1.0, -0.3, 0.0, 0.3, 1.0):
        for af in (-1.0, -0.3, 0.0, 0.3, 1.0):
            if abs(a0) == 1.0 or abs(af) == 1.0:
                for dv in (-2.0, -0.01, 0.0, 0.01, 2.0):
                    out.append(("limit_accel", 0.0, a0, dv, af, 1.0, 1.0))
    return out


def velocity_state_cases(n=20000, seed=1):
    rng = random.Random(seed)
    out = list(velocity_state_edge_cases())
    for _ in range(n):
        a_max, j_max = log_uniform(rng, 0.1, 100.0), log_uniform(rng, 1.0, 1e4)
        v0, vf = rng.uniform(-50.0, 50.0), rng.uniform(-50.0, 50.0)
        a0, af = rng.uniform(-a_max, a_max), rng.uniform(-a_max, a_max)
        out.append(("rand", v0, a0, vf, af, a_max, j_max))
    return out


# Position control from any state (spec/position-state-1dof.md).

def position_state_edge_cases():
    out = []
    for v_max in (0.5, 1.0, 5.0):
        for a_max in (0.5, 1.0, 4.0):
            d_b = v_max * v_max / a_max
            for D in (0.0, 1e-6, 0.5 * d_b, d_b, 2.0 * d_b, -0.5 * d_b, -d_b, -2.0 * d_b):
                out.append((D, 0.0, 0.0, v_max, a_max))
    for v_max, a_max in ((1.0, 1.0), (2.0, 1.0), (5.0, 3.0)):
        for v0 in (-v_max, -0.5 * v_max, 0.0, 0.5 * v_max, v_max):
            for vf in (-v_max, -0.5 * v_max, 0.0, 0.5 * v_max, v_max):
                out.append((0.0, v0, vf, v_max, a_max))
    for D in (1.0, 10.0, -1.0, -10.0):
        for v0 in (-2.0, -0.5, 0.5, 2.0):
            for vf in (-2.0, -0.5, 0.0, 0.5, 2.0):
                out.append((D, v0, vf, 2.0, 1.5))
    for v0, vf, v_max, a_max in (
        (2.0, 0.0, 5.0, 1.0), (2.0, 0.0, 2.0, 1.0), (2.0, 1.0, 5.0, 1.0),
        (-2.0, -1.0, 5.0, 1.0), (-2.0, 0.0, 2.0, 1.0), (3.0, 3.0, 3.0, 2.0), (-3.0, -3.0, 3.0, 2.0),
    ):
        dr = float(d_ramp(v0, vf, a_max))
        d_sp = float((2 * Decimal(v_max) ** 2 - Decimal(v0) ** 2 - Decimal(vf) ** 2) / (2 * Decimal(a_max)))
        d_sn = float((Decimal(v0) ** 2 + Decimal(vf) ** 2 - 2 * Decimal(v_max) ** 2) / (2 * Decimal(a_max)))
        for base in (dr, d_sp, d_sn):
            for D in (math.nextafter(base, -math.inf), base, math.nextafter(base, math.inf)):
                out.append((D, v0, vf, v_max, a_max))
        for D in (0.1, -0.1, 0.5, -0.5, dr - 0.1, dr + 0.1):
            out.append((D, v0, vf, v_max, a_max))
    for s0 in (-1.0, 1.0):
        for sf in (-1.0, 1.0):
            for D in (-5.0, -0.5, 0.0, 0.5, 5.0):
                out.append((D, s0 * 2.0, sf * 2.0, 2.0, 1.0))
    return out


def position_state_random_cases(rng, n):
    exp = lambda lo, hi: math.exp(rng.uniform(math.log(lo), math.log(hi)))  # noqa: E731
    out = []
    for k in range(n):
        v_max = exp(0.1, 10.0)
        a_max = exp(0.1, 100.0)
        mode = k % 5
        if mode == 0:
            v0, vf = rng.uniform(-v_max, v_max), rng.uniform(-v_max, v_max)
            D = rng.choice((-1.0, 1.0)) * exp(1e-4, 1e3)
        elif mode == 1:
            v0, vf = rng.uniform(-v_max, v_max), rng.uniform(-v_max, v_max)
            dr = float(d_ramp(v0, vf, a_max))
            span = max(v_max * v_max / a_max, 1e-3)
            D = dr + rng.uniform(-0.5 * span, 0.5 * span)
        elif mode == 2:
            s = rng.choice((-1.0, 1.0))
            v0 = s * rng.uniform(0.05 * v_max, v_max)
            vf = s * rng.uniform(0.05 * v_max, v_max)
            D = rng.uniform(-2.0, 2.0) * (v_max * v_max / a_max)
        elif mode == 3:
            v0 = rng.choice((-v_max, v_max, rng.uniform(-v_max, v_max)))
            vf = rng.choice((-v_max, v_max, rng.uniform(-v_max, v_max)))
            D = rng.uniform(-10.0, 10.0) * (v_max * v_max / a_max)
        else:
            v0, vf = rng.uniform(-v_max, v_max), rng.uniform(-v_max, v_max)
            D = float(d_ramp(v0, vf, a_max)) if k % 10 == 4 else rng.uniform(-1.0, 1.0)
        out.append((D, v0, vf, v_max, a_max))
    return out


def position_state_cases(n=20000, seed=1):
    return position_state_edge_cases() + position_state_random_cases(random.Random(seed), n)


def position_state_feasible_cases(n=500, seed=2):
    rng = random.Random(seed)
    rows = []
    for D, v0, vf, v_max, a_max in (
        (0.5, 1.0, 1.0, 1.0, 1.0), (0.5, 1.0, 1.0, 2.0, 1.0), (0.0, 1.0, 1.0, 1.0, 1.0),
        (-0.5, -1.0, -1.0, 1.0, 1.0), (-1.5, -2.0, -1.0, 5.0, 1.0),
    ):
        ts = float(position_state_t_star(D, v0, vf, v_max, a_max))
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        assert blk is not None
        t1, t2 = float(blk[0]), float(blk[1])
        probes = [0.5 * (ts + t1), 0.5 * (t1 + t2), t2 + 0.25] if t1 > ts else [0.5 * (t1 + t2), t2 + 0.25]
        for md in probes:
            if md > 0:
                rows.append((f"f{len(rows):05d}", D, v0, vf, v_max, a_max, md))
    for _ in range(n):
        v_max = log_uniform(rng, 0.5, 5.0)
        a_max = log_uniform(rng, 0.5, 10.0)
        s = rng.choice((-1.0, 1.0))
        v0 = s * rng.uniform(0.1 * v_max, v_max)
        vf = s * rng.uniform(0.1 * v_max, v_max)
        dr = float(d_ramp(v0, vf, a_max))
        lim = s * (v0 * v0 + vf * vf) / (2 * a_max)
        lo, hi = min(dr, lim), max(dr, lim)
        D = rng.uniform(lo + 0.05 * (hi - lo), hi - 0.05 * (hi - lo))
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        if blk is None:
            continue
        ts = float(position_state_t_star(D, v0, vf, v_max, a_max))
        t1, t2 = float(blk[0]), float(blk[1])
        for md in (0.5 * (ts + t1), 0.5 * (t1 + t2), t2 + 0.2 * (t2 - t1)):
            if md > 0 and t2 < 7e3:
                rows.append((f"f{len(rows):05d}", D, v0, vf, v_max, a_max, md))
    return rows


# Jerk-limited position between moving states (spec/position-jerk-state-1dof.md).

def position_jerk_state_cases(n=20000, seed=1):
    for tag, args, _ in PJSTATE_EXAMPLES:
        yield tag, args
    for tag, d in (("direct_below", math.nextafter(3.0, 0)), ("direct_above", math.nextafter(3.0, math.inf))):
        yield tag, (d, 1, 2, 3, 1, 1)
    yield "rounded_direct", (2 / 3, 0.5, 1.5, 3, 3, 9)
    for v, a, j in ((1, 1, 1), (2, 10, 4), (5, 0.5, 10)):
        for d in (-100, -1, -0.01, 0.01, 1, 100):
            yield "rest", (d, 0, 0, v, a, j)
    for j in (10, 100, 1000, 10000):
        yield "jerk_limit", (1, 0.5, -0.5, 4, 1, j)
        yield "isolated_limit", (1.5, 1, 2, 3, 1, j)
    rng = random.Random(seed)
    for _ in range(n):
        v, a, j = log_uniform(rng, 0.1, 10), log_uniform(rng, 0.1, 100), log_uniform(rng, 1, 1e4)
        d = log_uniform(rng, 1e-4, 1e2) * rng.choice((-1, 1))
        yield "random", (d, rng.uniform(-v, v), rng.uniform(-v, v), v, a, j)


# Jerk-limited position between arbitrary states (spec/position-jerk-general-1dof.md).

def position_jerk_general_cases(n=20000, seed=6):
    for tag, args, _ in PJGENERAL_EXAMPLES:
        yield tag, args
    for tag, (d, v0, vf, v, a, j), _ in PJSTATE_EXAMPLES:
        if d:
            yield tag, (d, v0, 0, vf, 0, v, a, j)
    rng = random.Random(seed)
    for _ in range(n):
        v, a, j = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)

        def state():
            u = rng.uniform(-v, v)
            return u, rng.uniform(-min(a, math.sqrt(2*j*(v+u))), min(a, math.sqrt(2*j*(v-u))))

        v0, a0 = state()
        vf, back = state()
        yield "random", (rng.uniform(-12, 12), v0, a0, vf, -back, v, a, j)


# Time-synchronized many-axis motion (spec/sync-ndof.md).

def sync_rest_axis(rng):
    return (rng.uniform(-12, 12), 0.0, 0.0, 0.0, 0.0,
            rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20))


def sync_general_axis(rng):
    v, a, j = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)

    def state():
        u = rng.uniform(-v, v)
        return u, rng.uniform(-min(a, math.sqrt(2 * j * (v + u))),
                              min(a, math.sqrt(2 * j * (v - u))))

    v0, a0 = state()
    vf, back = state()
    return (rng.uniform(-12, 12), v0, a0, vf, -back, v, a, j)


def sync_cases():
    yield "blocked", [SYNC_BLOCKED_AXIS, SYNC_REST_AXIS]
    yield "blocked_swapped", [SYNC_REST_AXIS, SYNC_BLOCKED_AXIS]
    yield "blocked_extra_rest", [SYNC_BLOCKED_AXIS, SYNC_REST_AXIS,
                                 (0.25, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)]
    yield "identical", [SYNC_KNOWN_AXIS]
    yield "identical_rest", [SYNC_KNOWN_AXIS, (0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)]
    yield "identical_copies", [SYNC_KNOWN_AXIS, SYNC_KNOWN_AXIS]
    rng = random.Random(7)
    for _ in range(3000):
        yield "rest", [sync_rest_axis(rng) for _ in range(rng.randint(2, 6))]
    for _ in range(4000):
        yield "random", [sync_general_axis(rng) for _ in range(rng.randint(2, 6))]
    for _ in range(2000):
        yield "mixed", [sync_rest_axis(rng) if rng.random() < 0.5 else sync_general_axis(rng)
                        for _ in range(rng.randint(2, 6))]
    for _ in range(994):
        yield "blocked_biased", [SYNC_BLOCKED_AXIS,
                                 (rng.uniform(0.25, 1.75), 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
                                 sync_rest_axis(rng)]


def emit(program, n, seed, profiles, stoppable=False):
    """Yield the output lines of one program."""
    if program == "velocity":
        yield "# id kind v0 vf a_max a_min t_f"
        for c in velocity_cases(n, seed):
            yield f"{c[0]} {c[1]} " + " ".join(repr(float(x)) for x in c[2:])
    elif program in ("position", "scurve"):
        kind = "position" if program == "position" else "jerk"
        prefix = "p" if program == "position" else "j"
        yield f"# id {kind} " + ("D v_max a_max 0 t_f" if kind == "position" else "v0 vf a_max j_max t_f")
        for k, values in enumerate(ramp_duration_cases(program, n, seed, profiles)):
            yield f"{prefix}{k:05d} {kind} " + " ".join(map(str, values))
    elif program == "position_jerk":
        yield "# id position D v_max a_max j_max 0"
        for k, (D, v, a, j) in enumerate(position_jerk_cases(n, seed, profiles)):
            yield f"q{k:05d} position {D!r} {v!r} {a!r} {j!r} 0.0"
    elif program == "brake":
        yield "# id brake v0 a0 a_max j_max v_max"
        for k, row in enumerate(brake_cases(n, seed, profiles)):
            yield f"b{k:05d} brake " + " ".join(map(repr, row))
    elif program == "brake_slowing":
        yield "# id brake v0 a0 a_max j_max v_max"
        for k, row in enumerate(brake_slowing_cases(random.Random(seed), n)):
            if stoppable and brake_error(row):
                continue
            yield f"bs{k:05d} brake " + " ".join(map(repr, row))
    elif program == "brake_during":
        yield "# id brake v0 a0 a_max j_max v_max"
        for k, (phase, row) in enumerate(brake_during_cases(random.Random(seed), n)):
            yield f"{phase}{k:05d} brake " + " ".join(map(repr, row))
    elif program == "velocity_state":
        yield "# id vstate v0 a0 vf af a_max j_max"
        for k, (tag, *values) in enumerate(velocity_state_cases(n, seed)):
            yield f"vs{k:05d}_{tag} vstate " + " ".join(map(repr, values))
    elif program == "position_state":
        yield "# id pstate D v0 vf v_max a_max"
        for k, row in enumerate(position_state_cases(n, seed)):
            yield f"p{k:05d} pstate " + " ".join(map(repr, row))
    elif program == "position_state_feasible":
        yield "# id pstate D v0 vf v_max a_max min_dur"
        for case_id, *values in position_state_feasible_cases(n, seed):
            yield f"{case_id} pstate " + " ".join(map(repr, values))
    elif program == "position_jerk_state":
        yield "# id pjstate D v0 vf v_max a_max j_max"
        for i, (tag, args) in enumerate(position_jerk_state_cases(n, seed)):
            yield f"pj{i:05d}_{tag} pjstate " + " ".join(map(repr, args))
    elif program == "position_jerk_general":
        yield "# id pjgeneral D v0 a0 vf af V A J"
        for i, (tag, row) in enumerate(position_jerk_general_cases(n, seed)):
            yield f"pg{i:05d}_{tag} pjgeneral " + " ".join(map(str, row))
    elif program == "sync":
        yield "# id sync n (D v0 a0 vf af V A J) per axis"
        for i, (tag, axes) in enumerate(sync_cases()):
            flat = " ".join(repr(x) for axis in axes for x in axis)
            yield f"sy{i:05d}_{tag} sync {len(axes)} {flat}"
    else:
        raise ValueError(f"unknown program: {program}")


PROGRAMS = ("velocity", "position", "scurve", "position_jerk", "brake", "brake_slowing", "brake_during",
            "velocity_state", "position_state", "position_state_feasible", "position_jerk_state",
            "position_jerk_general", "sync")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        argv = ["velocity", *argv]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("program", choices=PROGRAMS)
    p.add_argument("-n", type=int, default=None, help="random cases (default 20000; 500 for feasible cases)")
    p.add_argument("--seed", type=int, default=None, help="RNG seed (default 1; 2 for feasible, 6 for general)")
    p.add_argument("--profiles", action="store_true", help="add range corners and profile cases")
    p.add_argument("--stoppable", action="store_true", help="brake_slowing: only states from which a stop exists")
    args = p.parse_args(argv)
    defaults = {"position_state_feasible": (500, 2), "position_jerk_general": (20000, 6)}
    n0, seed0 = defaults.get(args.program, (20000, 1))
    n = n0 if args.n is None else args.n
    seed = seed0 if args.seed is None else args.seed
    for line in emit(args.program, n, seed, args.profiles, args.stoppable):
        print(line)


if __name__ == "__main__":
    main()
