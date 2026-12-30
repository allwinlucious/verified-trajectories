"""Cases at the edges of the accepted range: boundaries, caps, random ones and binary64 edges of the least time. `corpus` gives them as rows,
for the measurements of tools/library_speed.py and tools/benchmark.py.
"""
import math
import random
import struct
import sys
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import cases
import check
from common import (L_LO, PJGENERAL_EXAMPLES, T_HI, T_LO, WIDE_L_HI, down, general_case, jerk_t_r, log_uniform, pjgeneral_phases,
                    position_jerk_general_error, up, velocity_error)

INF, NAN = math.inf, math.nan
MAX, TINY = sys.float_info.max, 5e-324
LO, HI = float(L_LO), float(WIDE_L_HI)
CAP = 7000


# ---------------------------------------------------------------------------
# Velocity control (docs/math.md, chapter 2)
# ---------------------------------------------------------------------------

def velocity_finite_times(t):
    near = [t, down(t), up(t), t * 0.5, t * 1.5]
    return sorted({min(max(x, float(T_LO)), float(T_HI)) for x in near} | {float(T_LO), float(T_HI)})


def velocity_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, down(HI)]
    velocities = [0.0, TINY, -TINY, 1.0, -1.0, 7000.0, 1e6, -1e9, 1e15, -1e30, up(1e30), 1e300, MAX, -MAX]
    for v0 in velocities:
        for vf in {*velocities, v0, up(v0), down(v0)}:
            if not math.isfinite(vf):
                continue
            for a_max in limits:
                a_min = -a_max
                out.append(("fastest", v0, vf, a_max, a_min, 0.0))
                if velocity_error("fastest", v0, vf, a_max, a_min, 0.0) is None:
                    t = float(check.velocity_t_star(v0, vf, a_max, -a_max))
                    out += [("with_duration", v0, vf, a_max, a_min, t_f)
                            for t_f in velocity_finite_times(t)]
                else:
                    out.append(("with_duration", v0, vf, a_max, a_min, 1.0))
    good = [0.0, 1.0, 1.0, -1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN],
        1: [INF, -INF, NAN],
        2: [down(LO), HI, 0.0, -1.0, INF, NAN],
        3: [-down(LO), -HI, 0.0, 1.0, -INF, NAN],
        4: [down(float(T_LO)), 0.0, -1.0, up(float(T_HI)), MAX, INF, -INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(("with_duration", *row))
            if k < 4:
                out.append(("fastest", *row[:4], 0.0))
    return out


def velocity_near_cap(rng, n):
    out = []
    for _ in range(n):
        a = math.exp(rng.uniform(math.log(LO), math.log(down(float(WIDE_L_HI)))))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + Q(T_HI) * Q(a) * rng.choice([1, -1]))
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append(("fastest", v0, vf, a, -a, 0.0))
        out.append(("with_duration", v0, vf, a, -a, float(T_HI)))
    return out


def velocity_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    def velocity():
        return rng.uniform(-1, 1) * 10.0 ** rng.choice([0, 3, 6, 9, 12, 16, 30, 40])

    out = []
    for k in range(n):
        v0, a_max, a_min = velocity(), limit(), -limit()
        if k % 2:
            vf = velocity()
        else:
            vf = v0 + rng.choice([a_max, a_min]) * math.exp(rng.uniform(math.log(float(T_LO)), math.log(2 * float(T_HI))))
        out.append(("fastest", v0, vf, a_max, a_min, 0.0))
        t = float(check.velocity_t_star(v0, vf, a_max, a_min))
        for factor in (rng.uniform(0.2, 0.999), 1.0, rng.uniform(1.001, 5.0)):
            out.append(("with_duration", v0, vf, a_max, a_min,
                        min(max(t * factor, float(T_LO)), float(T_HI))))
    return out


# ---------------------------------------------------------------------------
# S-curve velocity control and position control
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Velocity control from any state
# ---------------------------------------------------------------------------

def velocity_state_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    velocities = [0.0, TINY, 1.0, -7000.0, 1e9, 1e300, MAX, -MAX]
    for a_max in limits:
        for j in limits:
            accels = [-a_max, -a_max / 2, 0.0, TINY, up(-a_max), a_max]
            for a0 in accels:
                for af in accels:
                    for v0 in velocities:
                        near = {v0, up(v0), down(v0), 0.0, -v0}
                        for vf in sorted(x for x in near if math.isfinite(x)):
                            out.append((v0, a0, vf, af, a_max, j))
    return out


def velocity_state_cap_cases(rng, n):
    out = []
    for k in (-19, -3, 0, 7, 29):
        a = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * a
            for vf in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((0.0, 0.0, vf, 0.0, a, a))
    T = T_HI
    while len(out) < n:
        a = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a)]) for _ in range(2))
        side = rng.choice([1, -1])
        b, c, A, J = Q(side * a0), Q(side * af), Q(a), Q(j)
        peak = (J * T + b + c) / 2
        if peak > A:
            change = A * (T - ((A - b)**2 + (A - c)**2) / (2 * J * A))
        else:
            change = (peak**2 - (b * b + c * c) / 2) / J
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + side * change)
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append((v0, a0, vf, af, a, j))
    return out


def velocity_state_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    out = []
    for k in range(n):
        a, j = limit(), limit()
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a), rng.uniform(-a, a)]) for _ in range(2))
        v0 = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        if k % 4 == 0:
            vf = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:
            v0 = 0.0
            vf = float((Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j)))
            vf = rng.choice([vf, up(vf), down(vf)])
        else:
            v0 = rng.choice([0.0, rng.uniform(-10, 10), v0])
            vf = v0 + rng.choice([a, -a]) * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((v0, a0, vf, af, a, j))
    return out


# ---------------------------------------------------------------------------
# Position control from any state
# ---------------------------------------------------------------------------

def position_state_rounded(x):
    try:
        return float(x)
    except OverflowError:
        return MAX if x > 0 else -MAX


def position_state_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    for v_max in limits:
        for a_max in limits:
            velocities = [-v_max, up(-v_max), -v_max / 2, 0.0, TINY, v_max]
            for v0 in velocities:
                for vf in velocities:
                    V0, VF, V, A = map(Q, (v0, vf, v_max, a_max))
                    ramp = (V0 + VF) * abs(VF - V0) / (2 * A)
                    saturated = (2 * V * V - V0 * V0 - VF * VF) / (2 * A)
                    near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, 1e300, MAX, -MAX}
                    for mark in (ramp, saturated, -saturated, (V0 * V0 + VF * VF) / (2 * A)):
                        x = position_state_rounded(mark)
                        near |= {x, up(x), down(x), -x}
                    for d in sorted(x for x in near if math.isfinite(x)):
                        out.append((d, v0, vf, v_max, a_max))
    return out


def position_state_cap_cases(rng, n):
    out = []
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v))
    T = Q(T_HI)
    while len(out) < n:
        def limit():
            return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

        v, a = limit(), limit()
        shape = rng.choice(["direct", "two ramps", "hold"])
        side = rng.choice([1, -1])
        if shape == "direct":
            a = 2.0**rng.randrange(-19, 14)
            v = min(rng.uniform(1, 100) * 3500 * a, down(HI))
            if 3500 * a > v:
                continue
            v0, vf = side * -3500 * a, side * 3500 * a
            shift = rng.choice([0.0, rng.randrange(-4, 5) * a])
            v0, vf = v0 + shift, vf + shift
            if max(abs(v0), abs(vf)) > v:
                continue
            d = float((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
        else:
            v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v)]) for _ in range(2))
            V0, VF, V, A = map(Q, (v0, vf, v, a))
            peak = (A * T + side * (V0 + VF)) / 2
            if shape == "two ramps":
                if peak > V or peak < max(side * V0, side * VF, 0):
                    continue
                q = peak * peak
            else:
                if peak <= V:
                    continue
                q = V * (A * T + side * (V0 + VF)) - V * V
            d = float(side * (q - (V0 * V0 + VF * VF) / 2) / A)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a))
    return out


def position_state_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    out = []
    for k in range(n):
        v, a = limit(), limit()
        v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)]) for _ in range(2))
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:
            d = position_state_rounded((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
            d = rng.choice([d, up(d), down(d)])
        else:
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((d, v0, vf, v, a))
    return out


# ---------------------------------------------------------------------------
# Rest-to-rest jerk-limited position
# ---------------------------------------------------------------------------

def position_jerk_up(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, INF)
    return x


def position_jerk_down(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, -INF)
    return x


def position_jerk_float_at(ordinal):
    return struct.unpack("<d", struct.pack("<q", ordinal))[0]


def position_jerk_longest(v, a, j):
    low, high = 0, struct.unpack("<q", struct.pack("<d", 1e14))[0]
    while high - low > 1:
        mid = (low + high) // 2
        if check.compare_position_jerk_time(Q(CAP), Q(position_jerk_float_at(mid)), Q(v), Q(a), Q(j)) >= 0:
            low = mid
        else:
            high = mid
    return position_jerk_float_at(low)


def position_jerk_thresholds(v, a, j):
    av, aa, aj = map(Decimal, (v, a, j))
    return float(av * jerk_t_r(av, aa, aj)), float(2 * aa ** 3 / aj ** 2)


def position_jerk_around(x):
    return [position_jerk_down(x, 2), position_jerk_down(x), x,
            position_jerk_up(x), position_jerk_up(x, 2)]


def position_jerk_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 1e3, 1e6, down(HI)]
    for v, a, j in ((v, a, j) for v in limits for a in limits for j in limits):
        cap = position_jerk_longest(v, a, j)
        distances = [0.0, -0.0, TINY, 1e-300, 1e-8, 1.0, 2e3, cap * (1 - 1e-12), cap * (1 + 1e-12),
                     cap * 2, 7e12, up(7e12), 1e300, MAX, *position_jerk_around(cap)]
        for x in position_jerk_thresholds(v, a, j):
            distances += position_jerk_around(x)
        out += [(d, v, a, j) for d in distances]
    good = (1.0, 1.0, 1.0, 1.0)
    bad = [[-TINY, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN]]
    for k, values in enumerate(bad):
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def position_jerk_limits_of(rng):
    return tuple(log_uniform(rng, LO, down(HI)) for _ in range(3))


def position_jerk_cases_near_cap(rng, n):
    out = []
    for _ in range(n):
        v, a, j = position_jerk_limits_of(rng)
        cap = position_jerk_longest(v, a, j)
        steps = rng.randrange(9) - 4
        out.append((position_jerk_up(cap, steps) if steps >= 0 else position_jerk_down(cap, -steps), v, a, j))
    return out


def position_jerk_longest_estimate(v, a, j):
    rise = float(jerk_t_r(Decimal(v), Decimal(a), Decimal(j)))
    if rise <= CAP / 2:
        return v * (CAP - rise)
    peak = min(j * (CAP / 4) ** 2, a * max(CAP / 2 - a / j, 0.0))
    return peak * CAP / 2


def position_jerk_random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = position_jerk_limits_of(rng)
        if k % 4 == 0:
            d = rng.choice(position_jerk_thresholds(v, a, j)) * (1 + rng.uniform(-1e-9, 1e-9))
        elif k % 4 == 1:
            d = 10.0 ** rng.uniform(-323, 14)
        else:
            d = position_jerk_longest_estimate(v, a, j) * 10.0 ** rng.uniform(-15, 0.1)
        out.append((d, v, a, j))
    return out


# ---------------------------------------------------------------------------
# Braking
# ---------------------------------------------------------------------------

def brake_headroom_edge(v0, v_max, a_max, j):
    # An acceleration that speeds the axis up may be up to the first edge, one that slows it down up to the second.
    edges = [math.sqrt(max(0.0, 2*j*(v_max + side*abs(v0)))) for side in (-1, 1)]

    def around3(x, count=3):
        out = [x]
        low = high = x
        for _ in range(count):
            low, high = down(low), up(high)
            out += [low, high]
        return out

    return [a for edge in edges for x in around3(min(edge, a_max)) for a in (x, -x)]


def brake_boundary_cases():
    limits = [LO, up(LO), 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j in limits:
                for v0 in (-v_max, -TINY, 0.0, TINY, v_max / 2, down(v_max), v_max):
                    for a0 in {-a_max, -TINY, 0.0, TINY, a_max, *brake_headroom_edge(v0, v_max, a_max, j)}:
                        yield v0, a0, a_max, j, v_max
    good = [0.25, 0.5, 1.0, 1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN, up(2.0), -up(2.0), MAX],
        1: [INF, -INF, NAN, up(1.0), -up(1.0), MAX],
        2: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        3: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        4: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            yield tuple(row)


def brake_near_cap_cases(rng, n):
    made = 0
    while made < n:
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a_max = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        b = rng.choice([0.0, rng.uniform(-1, 1)]) * min(a_max, 3000 * j)
        jq, aq, bq = Q(j), Q(a_max), Q(b)
        peak = (7000*jq + bq) / 2
        q = peak**2 if peak <= aq else 7000*jq*aq - aq*aq + bq*aq
        v0 = float((bq*bq/2 - q) / jq)
        v_max = float(abs(Q(v0)) + bq*bq/(2*jq)) * rng.choice([1.0000001, 1.5, 4.0])
        if not (LO <= v_max < HI and abs(b) <= a_max):
            continue
        made += 1
        sign = rng.choice([1, -1])
        out = [v0]
        low = high = v0
        for _ in range(2):
            low, high = down(low), up(high)
            out += [low, high]
        for x in out:
            yield sign*x, sign*b, a_max, j, v_max


def brake_random_cases(rng, n):
    for _ in range(n):
        v_max, a_max, j = (math.exp(rng.uniform(math.log(LO), math.log(down(HI)))) for _ in range(3))
        v0 = rng.choice([0.0, rng.uniform(-1, 1) * v_max])
        yield v0, cases.brake_acceleration(rng, v0, v_max, a_max, j), a_max, j, v_max


# ---------------------------------------------------------------------------
# Jerk-limited position between moving states: cases for position_jerk_general, which answers them (`general_case`)
# ---------------------------------------------------------------------------


# Rounded phase by phase, this move would end 7 units in the last place below -v_max: vf = -v_max and a first ramp
# whose rounded rise and hold together fall short.
PJSTATE_FLOOR = (1.0, -0.9999999999999999, -1.0, 1.0, 10.0, 1.9999999999999991)


def pjstate_around(x):
    return {x, up(x), down(x), -x}


def pjstate_finite(x):
    """The binary64 value nearest x, clamped to the finite ones."""
    x = float(x)
    return x if math.isfinite(x) else math.copysign(MAX, x)


def pjstate_ramp_time(w, a, j):
    """r(w) of the spec, in the current Decimal context."""
    w = max(w, Decimal(0))  # rounding to the context's precision can leave a speed one digit over the limit
    return 2 * (w / j).sqrt() if w * j <= a * a else w / a + a / j


def pjstate_two_ramps(m, v0, vf, a, j):
    """R(m) and B(m) of the spec."""
    r1, r2 = pjstate_ramp_time(m - v0, a, j), pjstate_ramp_time(m - vf, a, j)
    return r1 + r2, ((m + v0) * r1 + (m + vf) * r2) / 2


def pjstate_marks(v0, vf, v, a, j):
    """The displacements where the profile's shape changes: the direct ramp, the cruise, each saturation."""
    with localcontext() as ctx:
        ctx.prec = 60
        v0, vf, v, a, j = map(Decimal, (v0, vf, v, a, j))
        out = []
        for sign in (1, -1):
            x, y = sign * v0, sign * vf
            top = max(x, y)
            peaks = [top, v] + [m for m in (x + a * a / j, y + a * a / j) if top < m < v]
            out += [sign * pjstate_two_ramps(m, x, y, a, j)[1] for m in peaks]
        return [pjstate_finite(d) for d in out]


def pjstate_boundary_cases():
    out = [PJSTATE_FLOOR, (-PJSTATE_FLOOR[0], -PJSTATE_FLOOR[1], -PJSTATE_FLOOR[2], *PJSTATE_FLOOR[3:])]
    limits = [LO, 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j_max in limits:
                velocities = [-v_max, -v_max / 2, 0.0, TINY, v_max]
                for v0 in velocities:
                    for vf in velocities:
                        near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, MAX, -MAX}
                        for mark in pjstate_marks(v0, vf, v_max, a_max, j_max):
                            near |= pjstate_around(mark)
                        out += [(d, v0, vf, v_max, a_max, j_max) for d in sorted(near)]
    return out


def pjstate_limit(rng):
    return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))


def pjstate_velocity(rng, v):
    return rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)])


def pjstate_cap_cases(rng, n):
    """Moves whose exact fastest duration is within a few ulps of 7000 s, on both sides."""
    out = []
    # Exact ties for power-of-two limits v = a = j: rest to rest, T* = D / v + 2 = 7000, in both directions.
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6998 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v, v))
    while len(out) < n:
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        v0, vf = pjstate_velocity(rng, v), pjstate_velocity(rng, v)
        side = rng.choice([1, -1])
        cruise = rng.random() < 0.5
        with localcontext() as ctx:
            ctx.prec = 60
            x, y, V, A, J = (Decimal(z) for z in (side * v0, side * vf, v, a, j))
            top = max(x, y)
            if cruise:  # T* = R(V) + (D - B(V)) / V = 7000
                time, disp = pjstate_two_ramps(V, x, y, A, J)
                if time > 7000:
                    continue
                d = disp + V * (7000 - time)
            else:  # T* = R(m) = 7000 for a peak m below V
                if (pjstate_two_ramps(top, x, y, A, J)[0] > 7000
                        or pjstate_two_ramps(V, x, y, A, J)[0] < 7000):
                    continue
                lo, hi = top, V
                for _ in range(200):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if pjstate_two_ramps(mid, x, y, A, J)[0] < 7000 else (lo, mid)
                d = pjstate_two_ramps(lo, x, y, A, J)[1]
            d = pjstate_finite(side * d)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a, j))
    return out


def pjstate_shortcut_cases(rng, n):
    """Moves next to the bound (4jv + 2a^2) / (aj) + |D| / v <= 6999 s below which the duration is not tested."""
    out = []
    while len(out) < n:
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        V, A, J = map(Q, (v, a, j))
        room = (6999 - (4 * J * V + 2 * A * A) / (A * J)) * V
        if room < 0:
            continue
        d = rng.choice([1, -1]) * float(room)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, pjstate_velocity(rng, v), pjstate_velocity(rng, v), v, a, j))
    return out


def pjstate_floor_cases(rng, n):
    """Ends at or next to the velocity limit, where rounding the ramps could cross it."""
    out = []
    for _ in range(n):
        v, a, j = (1.0, pjstate_limit(rng), pjstate_limit(rng)) if rng.random() < 0.3 else (
            pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng))
        side = rng.choice([1.0, -1.0])
        v0, vf = -v, -v
        for _ in range(rng.randrange(1, 5)):
            v0 = up(v0)
        for _ in range(rng.randrange(3)):
            vf = up(vf)
        d = rng.choice([abs(v0), v, v * rng.uniform(0, 3),
                        v * math.exp(rng.uniform(math.log(1e-12), math.log(10)))])
        out.append((side * d, side * v0, side * vf, v, a, j))
    return out


def pjstate_random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        v0, vf = pjstate_velocity(rng, v), pjstate_velocity(rng, v)
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:  # next to a change of shape
            d = rng.choice(pjstate_marks(v0, vf, v, a, j))
            d = rng.choice([d, up(d), down(d)])
        else:  # a displacement that usually fits under the duration cap
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((pjstate_finite(d), v0, vf, v, a, j))
    return out


# ---------------------------------------------------------------------------
# Jerk-limited position between arbitrary states (docs/math.md, chapter 3)
# ---------------------------------------------------------------------------

PJGENERAL_JUMP = (-0.0019933333333333335, -0.1, 0, -0.099, 0.1, 0.1, 1, 5)
PJGENERAL_EDGES = [
    *(args for _, args, _ in PJGENERAL_EXAMPLES),
    *((*args, 4, 1, 1) for args in (
        (0.25, 0.03125, 0.25, 0.03125, 0.25), (0.875, 0.5, 1, 1.25, 1), (6.625, 0.5, 1, 2.25, 1),
        (6.625, 2.25, -1, 0.5, -1), (6, 0.5, 1, 0.5, 1))),
    (TINY, 1, 0, 1, 0, 2, 1, 1), (-TINY, 1, 0, 1, 0, 2, 1, 1), (TINY, 0, 0, 0, 0, 1, 1, 1),
    (TINY, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6), (0, TINY, 0, 0, 0, 1, 1, 1),
    (0, TINY, TINY, 0, 0, 1e6, 1e6, 1e6), (0, 0, TINY, 0, 0, 1, 1, 1), (TINY, 0, 1, 0, 1, 1, 1, 1),
    (down(3.), 1, 0, 2, 0, 3, 1, 1), (up(3.), 1, 0, 2, 0, 3, 1, 1),
    (-10000, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e-6), (10000, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6),
    (-10000, 0, 0, 0, 0, 1e6, 1e6, 1e6),
    (-0.0004401230895697249, -4.401230947212526, 0, -4.401230792666694,
     0.0030909166386831046, 4.401230947212526, 4.540316968200775, 30.909166386831046),
    (-0.0002317177441827061, -2.3171780608159396, 0, -2.317176203849303,
     0.037139332727961244, 2.3171780608159396, 2.761051489175535, 371.39332727961244),
    # A negative cruise, even below one ulp, can precede a gap in feasible times.
    PJGENERAL_JUMP, (*(-x for x in PJGENERAL_JUMP[:5]), *PJGENERAL_JUMP[5:]),
    (down(PJGENERAL_JUMP[0]), *PJGENERAL_JUMP[1:]), (up(PJGENERAL_JUMP[0]), *PJGENERAL_JUMP[1:]),
    (-0.0004895833333333333, -0.1, 0, -0.09375, 2.5, 0.1, 10, 500),
    (-0.002377807281587995, -1.1890107625821256, 0, -1.1886893972177415,
     0.3213653643840813, 1.1890107625821256, 11.866290150963785, 160.68268219204066),
    (-0.0028628417546078914, -2.8629935258528825, 0, -2.8625382121179093,
     0.9106274699460213, 2.8629935258528825, 1.3466589754458342, 910.6274699460213),
    # A full-jerk ramp through zero has exactly one admissible displacement at its minimum duration.
    *((s*d, s*0.25, -s*0.5, s*0.625, s, 1, 1, 1) for s in (1, -1) for d in (0.375, up(0.375))),
    # Independent switch rounding loses the short time when p and z nearly cancel.
    (-8.109624285376666e-05, -0.8101984623894128, -15.2793229650753, -0.8117263946859203,
     -15.2793229650753, 1.2888616402170534, 15.2793229650753, 527.2017430447977),
    (0.00011577644135042592, 1.1575025527815406, 5.261492431062086, 1.1580250603281432,
     5.188658500990983, 3.1422352891524463, 12.339594684797591, 806.4932549727596),
    # A double root at p+z = 1/4 disappears one distance step above the tangent.
    *((x, -0.2421875, 0.875, 0.1953125, 0.875, 1, 1.5, 1) for x in (-1/128, up(-1/128), down(-1/128))),
    # Scaled times above 2^52 and a subnormal in just one coordinate.
    (0, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e6), (10000, 1e6, 0, -1e6, 0, 1e6, 1e-6, 1e6),
    (TINY, 1, 0, 1, 0, 1, 1, 1), (TINY, 1, TINY, 1, TINY, 2, 1, 1), (0, 1, TINY, 1, 0, 2, 1, 1),
    (-1, 0, TINY, 0, 0, 1, 1, 1), (TINY, 0, 0, TINY, 0, 1, 1, 1), (TINY, 1, 0, 1, 0, 1, 1e6, 1e6),
    (-0., -0., -0., 0, 0, 1, 1, 1),
    # Rounding both the total and the cruise down can lose two spacings.
    (7.944630754938178, 0.12370009290386419, -0.0026209585306311567, 0.4126231274086418,
     -0.757161306300012, 0.5445889542970745, 2.658772157400625, 17.95125036388621),
    # Reflection must preserve zero acceleration. A one-word speed deficit or travel against the velocity
    # must leave the cruise branch.
    (-7, -3, -0., -3, 0, 3, 2, 5), (10000, 1e-6, 0, 1e-6, 0, 1e-6, 1, 1e6),
    (2, down(1.), 0, 1, 0, 1, 1, 1), (-1, 1, 0, 1, 0, 1, 1, 1),
    # Identical moving states, and a rising line and a cruise in the mirrored direction.
    (0, 0.5, -0.25, 0.5, -0.25, 1, 1, 1), (-0.375, -0.25, 0.5, -0.625, -1, 1, 1, 1),
    (-7, -3, 0, -3, 0, 3, 2, 5), (0, 0, 0, 0, 0, 1, 1, 1),
    # Travel at the speed limit for a time just above a word, and for less than one unit.
    (up(3.), 3, 0, 3, 0, 3, 1, 1), (TINY, 1.25, 0, 1.25, 0, 1.25, 1, 1),
]


def pjgeneral_valid(case):
    return position_jerk_general_error(case) is None


def pjgeneral_random_cases(rng, n):
    """Random states: same-sign accelerations with a small speed change (gaps in the feasible times), speed
    saturation, and negative speeds with small displacements."""
    out = []
    while len(out) < n:
        kind = len(out) % 4
        v, a, j = rng.uniform(.2, 3), rng.uniform(.3, 4), rng.choice((1.0, rng.uniform(.3, 10)))
        u, w = rng.uniform(-v, v), rng.uniform(-v, v)
        b, f = rng.uniform(-a, a), rng.uniform(-a, a)
        d = rng.uniform(-3, 3)
        if kind == 1:
            sign = rng.choice((-1, 1))
            b, f = sign*rng.uniform(a/2, a), sign*rng.uniform(a/2, a)
            w = max(-v, min(v, u + rng.uniform(-.1, .1)))
        elif kind == 2:
            v = rng.uniform(.05, .5)
            u, w, d = rng.uniform(-v, v), rng.uniform(-v, v), rng.uniform(-20, 20)
        elif kind == 3:
            u, w, d = -abs(u), -abs(w), rng.uniform(-.3, .3)
        case = (d, u, b, w, f, v, a, j)
        if pjgeneral_valid(case):
            out.append(case)
    return out


def pjgeneral_wide_state(rng, corners=False):
    """Limits over the whole accepted range (or at its ends) and end states within them, some at the headroom."""
    pick = (lambda: rng.choice((LO, up(LO), 1.0, down(HI)))) if corners else (lambda: pjstate_limit(rng))
    v, a, j = pick(), pick(), pick()
    if not corners and rng.random() < .3:
        a = min(max(math.sqrt(v*j)*10**rng.uniform(-1, 1), LO), down(HI))
    top = min(a, 2*math.sqrt(v*j))

    def value(m):
        return rng.choice((0., m, -m, rng.uniform(-m, m), rng.uniform(-m, m),
                           rng.uniform(-m, m)*10**rng.uniform(-9, 0)))

    u, b, w, f = value(v), value(top), value(v), value(top)
    if rng.random() < .3:  # next to the most acceleration that this speed leaves room for
        side = rng.choice((-1, 1))
        b = side*min(a, math.sqrt(2*j*max(0., v - side*u)))
        b = max(-a, min(a, rng.choice((b, up(b), down(b)))))
    return u, b, w, f, v, a, j


def pjgeneral_wide_cases(rng, n, corners=False):
    """Some of these are invalid by a unit in the last place."""
    out = []
    while len(out) < n:
        u, b, w, f, v, a, j = pjgeneral_wide_state(rng, corners)
        t = 10**rng.uniform(-6, 4.2)
        d = rng.choice((0., TINY, u*t, rng.uniform(-1, 1)*v*t, rng.uniform(-1, 1)*v*(a/j + v/a),
                        rng.uniform(-1, 1)*10.0**rng.choice((0, 9, 30, 300))))
        case = (d, u, b, w, f, v, a, j)
        if pjgeneral_valid(case) or rng.random() < .02:
            out.append(case)
    return out


def pjgeneral_at_level(l, r, b, f, v, a, y):
    """(duration, displacement) of the furthest profile with the lower switch and hold y = z + k, for jerk 1 and
    l <= r. None where there is none. From v on the answer is the shortest one with a cruise."""
    z = min(y, a)
    m = min(r + (y*y if y <= a else a*y), v) if y >= 0 else r + y*y
    if m < l:
        return None

    def ramp(g):
        return 2*g.sqrt() if g <= a*a else a + g/a

    rise, fall = ramp(m - l), ramp(m - r) if y >= 0 else 2*z
    return (rise + fall + f - b,
            ((m + l)*rise + (m + r)*fall)/2 - l*b + r*f - (b**3 - f**3)/6)


def pjgeneral_level_cases(rng, n, wide=False, cap=False):
    """Targets on the envelope of the furthest profiles, a few units in the last place off: where the regime
    changes, where the envelope turns (which starts and ends the gaps), or with a least time of 7000 s."""
    out = []
    while len(out) < n:
        if wide or cap:
            u, b, w, f, v, a, j = pjgeneral_wide_state(rng)
        else:
            v, a, j = rng.uniform(.2, 3), rng.uniform(.3, 4), rng.choice((1.0, rng.uniform(.3, 10)))
            u, b, w, f = rng.uniform(-v, v), rng.uniform(-a, a), rng.uniform(-v, v), rng.uniform(-a, a)
            if rng.random() < .3:  # the area turns next to its lowest level, at a quarter of a
                a, j, v = rng.uniform(.5, 2), 1.0, rng.uniform(2, 4)
                c = a*rng.uniform(.24, .28)
                r = -c*c + a*c/2 + a*a*rng.uniform(-.002, .002)
                f, b = rng.uniform(c, a), rng.uniform(-a, a*.5)
                u, w = r - (a*a - c*c) + b*b/2, r + f*f/2
        if not pjgeneral_valid((0., u, b, w, f, v, a, j)):
            continue
        with localcontext() as ctx:
            ctx.prec = 60
            U, B, W, F, V, A, J = map(Decimal, (u, b, w, f, v, a, j))
            U, W, V = U*J, W*J, V*J
            if W - F*F/2 < U - B*B/2:  # read it backwards
                U, B, W, F = W, -F, U, -B
            l, r = U - B*B/2, W - F*F/2
            if cap:
                time, reach = pjgeneral_at_level(l, r, B, F, V, A, (V - r).sqrt() + (V - r)/A)
                goal = 7000*J
                if time <= goal:
                    reach += V*(goal - time)
                else:
                    lo, hi = Decimal(0), (V - r).sqrt() + (V - r)/A
                    for _ in range(190):
                        mid = (lo + hi)/2
                        time, reach = pjgeneral_at_level(l, r, B, F, V, A, mid)
                        lo, hi = (mid, hi) if time < goal else (lo, mid)
            else:
                squares = [A*A - (r - l), B*B - (r - l), V - r, A*A/16 - r]
                levels = [Decimal(0), A, -F, -A/4, (V - r)/A]
                levels += [s*x.sqrt() for x in squares[:3] if x >= 0 for s in (1, -1)]
                if squares[3] >= 0:
                    levels += [-A/4 + s*squares[3].sqrt() for s in (1, -1)]
                turn = 4*(l + r)**2 - 3*(r - l)**2
                if turn >= 0:
                    for s in (1, -1):
                        x = (-2*(l + r) + s*turn.sqrt())/3
                        if x > 0:
                            levels.append((x.sqrt() - (r - l)/x.sqrt())/2)
                levels = [y for y in levels if y >= -F] or [Decimal(0)]
                y = rng.choice(levels) if rng.random() < .8 else Decimal(rng.uniform(float(-F), float(2*A)))
                found = pjgeneral_at_level(l, r, B, F, V, A, y)
                if found is None:
                    continue
                reach = found[1]
            d = float(reach/(J*J))
        for _ in range(rng.randrange(3)):
            d = rng.choice((up, down))(d)
        if not cap and rng.random() < .15:
            d += rng.uniform(-1e-4, 1e-4)*abs(d)
        sign = rng.choice((1, -1))
        out.append((sign*d, sign*u, sign*b, sign*w, sign*f, v, a, j))
    return out


# ---------------------------------------------------------------------------
# Comparison with Ruckig over the range both accept
# ---------------------------------------------------------------------------

KIND = {"velocity": "fastest", "position": "position", "scurve": "jerk", "position_jerk": "position",
        "brake": "brake", "velocity_state": "vstate", "position_state": "pstate",
        "position_jerk_state": "pjgeneral"}


def scurve_wide_cases(rng, n):
    """Limits log-uniform over the whole range; the velocity change takes between 1 ms and 6,900 s."""
    for _ in range(n):
        a, j = log_uniform(rng, LO, down(HI)), log_uniform(rng, LO, down(HI))
        t = Q(log_uniform(rng, 1e-3, 6900.0))
        ramp = min(t / 2, Q(a) / Q(j))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e6, 1e6)])
        yield v0, float(Q(v0) + rng.choice([-1, 1]) * Q(j) * ramp * (t - ramp)), a, j, 0.0


EDGES = {
    "position_jerk": [(*row, 0.0) for row in [
        (0.0, 1e-6, 1e-6, 1e-6), (0.0, 1e6, 1e6, 1e6), (TINY, 1e-6, 1e-6, 1e6),
        (TINY, 1e-6, 1e-6, 1e-6), (TINY, 1e6, 1e6, 1e6), (2000.0, 1e-6, 1e6, 1e6),
        (2000.0, 1e6, 1e-6, 1e6), (2000.0, 1e-6, 1e-6, 1e-6), (2000.0, 1e6, 1e6, 1e6),
        (2.0, 10.0, 1.0, 1.0), (2.0, 1.0, 10.0, 1.0), (6.0, 2.0, 1.0, 1.0),
    ]],
    "velocity_state": [
        (1., 1., 1., 1., 1., 1.), (0., 2., -5., 1., 2., 4.), (0., 2., -5., -1., 2., 4.),
        (0., 2., 1.5, 1., 10., 1.), (TINY, 2., 1.5, 1., 10., 1.), (-TINY, 2., 1.5, 1., 10., 1.),
        (0., .5, 1/3, 1.5, 2., 3.), (0., 1., 1e-16, 1., 2., 1.), (0., 1., TINY, 1., 2., 1.),
        (0., 1., -TINY, 1., 2., 1.), (0., 0., up(1.), 0., 1., 1.),
        (TINY, 0., 2*TINY, 0., 1e-6, 1e-6), (0., TINY, 0., -TINY, 1e6, 1e-6),
        (0., 2*TINY, 0., TINY, 1e6, 1e-6), (0., TINY, TINY, -TINY, 1e-6, 1e6),
        (-2000., 1e-6, 2000., -1e-6, 1e-6, 1e6), (2000., 1e6, -2000., 1e6, 1e6, 1e-6),
        (0., 1e-6, TINY, 1e-6, 1e-6, 1e6),
    ],
    "position_state": [
        (1., 1., 1., 1., 1.), (0., 1., 1., 1., 1.), (0., 1., -1., 2., 1.), (1., 2., 0., 5., 1.),
        (-1., -2., 0., 5., 1.), (0., 2., 1.5, 10., 1.), (TINY, 3., 3., 3., 2.), (-TINY, 3., 3., 3., 2.),
        (TINY, -3., -3., 3., 2.), (-TINY, -3., -3., 3., 2.), (0., 0., up(1.), 2., 1.),
        (TINY, 0., 2*TINY, 1e-6, 1e-6), (0., TINY, -TINY, 1e6, 1e-6), (0., 2*TINY, TINY, 1e6, 1e-6),
        (0., TINY, -TINY, 1e-6, 1e6), (-10000., -1e-6, 1e-6, 1e-6, 1e6), (10000., 1e-6, -1e-6, 1e-6, 1e6),
        (2., 0., 0., 1., 1.), (-2., 0., 0., 1., 1.), (0.5, 1., 1., 1., 1.), (-0.5, -1., -1., 1., 1.),
        (5., 2., -2., 2., 1.), (-5., -2., 2., 2., 1.), (0., -2., 2., 2., 3.),
    ],
    "brake": [
        (0.0, 0.0, 1e-6, 1e-6, 1e-6), (0.0, 0.0, 1e6, 1e6, 1e6),
        (0.0, TINY, 1.0, 1.0, 1.0), (0.0, -TINY, 1.0, 1.0, 1.0),
        (0.0, TINY, 1e-6, 1e6, 1e-6), (TINY, 0.0, 1e-6, 1e6, 1e-6),
        (-TINY, 0.0, 1e-6, 1e6, 1e-6), (TINY, TINY, 1e-6, 1e6, 1e-6),
        (-TINY, TINY, 1e-6, 1e6, 1e-6), (1e6, 0.0, 1e-6, 1e6, 1e6),
        (-1e6, 0.0, 1e-6, 1e6, 1e6), (1e6, 0.0, 1e6, 1e-6, 1e6),
        (1e-6, 0.0, 1e-6, 1e-6, 1e-6), (1e-6, 0.0, 1e6, 1e6, 1e-6),
        (0.0, 1e-6, 1e-6, 1e-6, 1e6), (-up(1.0), 0.0, 1.0, 1.0, 2.0),
        (-0.5, 1.0, 1.0, 1.0, 1.0), (0.5, -1.0, 1.0, 1.0, 1.0),
        (down(-0.5), 1.0, 1.0, 1.0, 2.0),
        (up(-0.5), 1.0, 1.0, 1.0, 2.0),
        (-(up(1.0) * up(1.0) / 2.0), up(1.0), 2.0, 1.0, 2.0),
        (up(1.0) * up(1.0) / 2.0, -up(1.0), 2.0, 1.0, 2.0),
        (0.5, 1.0, 2.0, 1.0, 1.0), (-0.5, -1.0, 2.0, 1.0, 1.0),
        # At the speed limit and slowing down already, up to the most acceleration that can still be removed in time.
        (1.0, -10.0, 10.0, 1000.0, 1.0), (-1.0, 10.0, 10.0, 1000.0, 1.0),
        (1.0, -TINY, 1.0, 1.0, 1.0), (1.0, TINY, 1.0, 1.0, 1.0),
        (1.0, -2.0, 3.0, 1.0, 1.0), (-1.0, 2.0, 3.0, 1.0, 1.0),
        (1.0, -up(2.0), 3.0, 1.0, 1.0), (-1.0, up(2.0), 3.0, 1.0, 1.0),
    ],
}


def corpus(program, name, n, seed):
    """The case lines of one corpus: ci (what CI feeds Ruckig), wide (random, whole range) or edges."""
    if name == "ci":
        emitted = "position_jerk_moving" if program == "position_jerk_state" else program
        return [line for line in cases.emit(emitted, n, seed, False) if not line.startswith("#")]
    rng = random.Random(seed)
    if name == "wide":
        rows = {
            "velocity": lambda: velocity_random_cases(rng, n),
            "position": lambda: cases.random_position_cases(rng, n),
            "scurve": lambda: scurve_wide_cases(rng, n),
            "position_jerk": lambda: position_jerk_random_cases(rng, n),
            "brake": lambda: brake_random_cases(rng, n),
            "velocity_state": lambda: velocity_state_random_cases(rng, n),
            "position_state": lambda: position_state_random_cases(rng, n),
            "position_jerk_state": lambda: pjstate_random_cases(rng, n),
        }[program]()
    else:
        rows = {
            "velocity": lambda: velocity_boundary_cases() + velocity_near_cap(rng, n // 4),
            "position": cases.position_profile_cases,
            "scurve": cases.jerk_profile_cases,
            "position_jerk": lambda: position_jerk_boundary_cases() + position_jerk_cases_near_cap(rng, n // 4),
            "brake": lambda: [*brake_boundary_cases(), *brake_near_cap_cases(rng, n // 20)],
            "velocity_state": lambda: velocity_state_boundary_cases() + velocity_state_cap_cases(rng, n // 4),
            "position_state": lambda: position_state_boundary_cases() + position_state_cap_cases(rng, n // 4),
            "position_jerk_state": lambda: (pjstate_boundary_cases() + pjstate_cap_cases(rng, n // 4)
                                            + pjstate_shortcut_cases(rng, n // 8) + pjstate_floor_cases(rng, n // 4)),
        }[program]()
    out = []
    for i, row in enumerate(rows):
        kind, values = (row[0], row[1:]) if program == "velocity" else (KIND[program], row)
        if program == "position_jerk":
            values = (*values, 0.0)
        if program == "position_jerk_state":
            values = general_case(values)
        out.append(f"{name}{i:06d} {kind} " + " ".join(repr(float(x)) for x in values))
    return out


def binary_answer(program, x, f):
    """(duration, {name: (end of the returned motion, target)}), replayed in exact arithmetic."""
    q = [Q(v) for v in x]
    g = [Q(v) for v in f]
    if program == "velocity":
        return g[0], {"velocity": (q[0] + g[1] * g[0], q[1])}
    if program == "position":
        return g[0], {"position": (g[2] * g[1] * (g[0] - g[1]), q[0])}
    if program == "scurve":
        return g[0], {"velocity": (q[0] + g[2] * g[1] * (g[0] - g[1]), q[1])}
    if program == "position_jerk":
        r, h, c, k = g[:4]
        return 4 * r + 2 * h + c, {"position": (k * r * (r + h) * (2 * r + h + c), q[0])}
    if program == "brake":
        phases, p, v, a, target = list(zip(g[:8:2], g[1:8:2])), Q(0), q[0], q[1], {}
    elif program == "velocity_state":
        d1, d2, d3, k = g[:4]
        phases, p, v, a = [(d1, k), (d2, 0), (d3, -k)], Q(0), q[0], q[1]
    elif program == "position_state":
        d1, d2, d3, k = g[:4]
        # Acceleration-limited: the returned k is an acceleration held over d1, 0 over d2 and -k over d3.
        t, p, v = d1 + d2 + d3, Q(0), q[1]
        for d, acc in ((d1, k), (d2, 0), (d3, -k)):
            p, v = p + v * d + acc * d * d / 2, v + acc * d
        return t, {"position": (p, q[0]), "velocity": (v, q[2])}
    else:
        phases, p, v, a = pjgeneral_phases(x, f), Q(0), q[1], Q(0)
    t = Q(0)
    for d, j in phases:
        p, v, a, t = (p + v * d + a * d * d / 2 + j * d**3 / 6, v + a * d + j * d * d / 2, a + j * d, t + d)
    if program == "brake":
        return t, {"velocity": (v, Q(0)), "acceleration": (a, Q(0))}
    if program == "velocity_state":
        return t, {"velocity": (v, q[2]), "acceleration": (a, q[3])}
    return t, {"position": (p, q[0]), "velocity": (v, q[3])}


def misses(ends):
    """(absolute miss, whether it is over 1e-8 and over 1e-8 of the target) per end quantity."""
    out = {}
    for name, (end, target) in ends.items():
        if isinstance(end, float) and not math.isfinite(end):
            out[name] = (INF, True)
            continue
        error = abs(Q(end) - Q(target))
        big = error > Q(1, 10**8) * max(1, abs(Q(target)))
        out[name] = (float(error) if error < Q(MAX) else INF, big)
    return out


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------
