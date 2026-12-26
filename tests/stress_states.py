"""Stress the three moving-state solvers where their optimum switches or jumps, against exact arithmetic and Ruckig.

    python tests/stress_states.py aimed PROGRAM BINARY [--seconds 50] [--jobs 2] [--seed 200] [--ruckig HARNESS]
    python tests/stress_states.py jump PROGRAM BINARY --ruckig HARNESS [...]
    python tests/stress_states.py cap position_jerk_state BINARY [...]

`aimed` puts the target within a few units in the last place, or a relative 1e-15 to 1e-6, of every change of shape,
and checks each answer exactly (tests/check.py). It also asks for the same motion in another form and compares the
durations: mirrored, reversed in time, scaled by powers of two, and through the solver of the simpler problem.
`jump` asks how often a target computed in floats lies just past the jump of T*, as a replanning controller gives.
`cap` looks for the widest refusal of position_jerk_state below 7000 s.

Notation: velocity_state and position_state are one problem in different units. A state s (acceleration or velocity)
goes from s0 to s1 with |s| <= L and a rate of at most R, and its integral must be x.
"""
import argparse
import json
import math
import os
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal, localcontext
from fractions import Fraction as Q

import range_test as rt
from common import (EPS_STATE, ETA, INVALID, KINDS, PROGRAM, T_HI, TOO_LONG, cmp, compare_position_jerk_state_time,
                    compare_position_state_time, compare_velocity_state_time, direct_side, down, jerk_t_r, nearby_room,
                    position_jerk_state_displacement_bounds, position_jerk_state_t_star_dec, position_state_t_star,
                    require, up, velocity_state_t_star)
from stress import answers, check_row, duration, error_of, line, ruckig_line

PROGRAMS = ("velocity_state", "position_state", "position_jerk_state")
BATCH, KEEP = 200, 400
LO, HI = 1e-6, down(1e9)
TINY = 5e-324
SLACK = 9 * EPS_STATE  # the two solvers' relative duration bounds together: at most 8 and 1 units
# The solvers of the same problem between states at rest.
SIMPLER = {"velocity_state": ("scurve", "brake"), "position_state": ("position",),
           "position_jerk_state": ("position_jerk",)}


# ---------------------------------------------------------------------------
# Exact facts about one case
# ---------------------------------------------------------------------------

def core(program, x):
    """(integral, s0, s1, L, R) of a case, exactly; only for the two solvers without a second rate."""
    q = list(map(Q, x))
    return (q[2] - q[0], q[1], q[3], q[4], q[5]) if program == "velocity_state" else tuple(q)


def direct_change(s0, s1, rate):
    return (s0 + s1) * abs(s1 - s0) / (2 * rate)


def most(t, s0, s1, limit, rate):
    """The largest integral of a motion of duration t >= |s1 - s0| / rate."""
    if (s0 + s1 + rate * t) / 2 <= limit:
        return rate * t * t / 4 + (s0 + s1) * t / 2 - (s1 - s0)**2 / (4 * rate)
    return limit * t - ((limit - s0)**2 + (limit - s1)**2) / (2 * rate)


def compare_time(program, t, x):
    f = {"velocity_state": compare_velocity_state_time, "position_state": compare_position_state_time,
         "position_jerk_state": compare_position_jerk_state_time}[program]
    return f(Q(t), *map(Q, x))


def optimum(program, x):
    f = {"velocity_state": velocity_state_t_star, "position_state": position_state_t_star,
         "position_jerk_state": position_jerk_state_t_star_dec}[program]
    with localcontext() as ctx:
        ctx.prec = 100
        return +f(*x)


def direct_time(program, x):
    """The duration of the direct ramp between the end states, whatever integral it has."""
    if program == "position_jerk_state":
        with localcontext() as ctx:
            ctx.prec = 100
            return jerk_t_r(abs(Decimal(x[2]) - Decimal(x[1])), Decimal(x[4]), Decimal(x[5]))
    _, s0, s1, _, rate = core(program, x)
    with localcontext() as ctx:
        ctx.prec = 100
        t = abs(s1 - s0) / rate
        return Decimal(t.numerator) / Decimal(t.denominator)


def side(program, x):
    """The side of the direct ramp's integral on which the target lies: -1, 0 or 1."""
    if program == "position_jerk_state":
        return direct_side(x[0], *sorted((x[1], x[2])), x[4], x[5])
    change, s0, s1, _, rate = core(program, x)
    return cmp(change, direct_change(s0, s1, rate))


def ends(program, x):
    return (x[1], x[3]) if program == "velocity_state" else (x[1], x[2])


def past_jump(program, x):
    """Whether both end states have one strict sign and the direct ramp overshoots the target: T* has jumped."""
    s0, s1 = ends(program, x)
    return (s0 > 0 and s1 > 0 and side(program, x) < 0) or (s0 < 0 and s1 < 0 and side(program, x) > 0)


def least_miss(program, x, t):
    """How far every motion of duration t within the limits stays from the target integral, or None if t is shorter
    than the direct ramp. Zero means that t is feasible."""
    if program == "position_jerk_state":
        with localcontext() as ctx:
            ctx.prec = 60
            bounds = position_jerk_state_displacement_bounds(Decimal(t), *x[1:])
            d = Decimal(x[0])
            return None if bounds is None else float(max(bounds[0] - d, d - bounds[1], Decimal(0)))
    change, s0, s1, limit, rate = core(program, x)
    t = Q(t)
    if t < abs(s1 - s0) / rate:
        return None
    return float(max(change - most(t, s0, s1, limit, rate), -most(t, -s0, -s1, limit, rate) - change, 0))


# ---------------------------------------------------------------------------
# Generators: each returns one case, as the program's columns
# ---------------------------------------------------------------------------

def finite(q):
    try:
        return float(q)
    except OverflowError:
        return sys.float_info.max if q > 0 else -sys.float_info.max


def near(rng, q):
    """The binary64 value nearest q, moved by 0 to 5 units in the last place or by a relative 1e-15 to 1e-6."""
    x = finite(q)
    if rng.random() < .65:
        step = rng.choice((up, down))
        for _ in range(rng.randrange(6)):
            x = step(x)
        return x if math.isfinite(x) else finite(q)
    return finite(Q(x) * (1 + rng.choice((-1, 1)) * Q(10.0**rng.uniform(-15, -6))))


def ordinary(rng):
    x = 10**rng.uniform(-3, 4)
    return float(f"{x:.{rng.randrange(4)}e}") if rng.random() < .3 else x


def a_limit(rng):
    how = rng.randrange(10)
    if how < 4:
        return ordinary(rng)
    if how < 7:
        return rt.pjstate_limit(rng)
    if how < 8:
        return 2.0**rng.randint(-19, 29)
    return rng.choice((LO, up(LO), HI, down(HI), 1.0))


def a_state(rng, limit):
    how = rng.randrange(12)
    if how < 5:
        return rng.uniform(-limit, limit)
    if how < 7:
        return rng.choice((-limit, limit))
    if how < 8:
        return rng.choice((-1, 1)) * down(limit)
    if how < 9:
        return 0.0
    if how < 10:
        return rng.choice((-1, 1)) * limit * 10**rng.uniform(-15, 0)
    if how < 11:
        return rng.choice((-1, 1)) * TINY * rng.choice((1, 2, 3, 1000, 2**40))
    return rng.choice((-1, 1)) * min(limit, 10**rng.uniform(-165, -150))  # its square is subnormal


def two_states(rng, limit):
    s0, how = a_state(rng, limit), rng.randrange(8)
    s1 = {0: s0, 1: -s0, 2: up(s0), 3: -down(s0)}.get(how)
    if s1 is None:
        s1 = a_state(rng, limit)
    if how >= 6:
        s1 = math.copysign(s1, s0)  # one sign: the case with a jump
    s1 = max(-limit, min(limit, s1))
    return (s0, s1) if rng.random() < .5 else (s1, s0)


def with_integral(program, rng, q, s0, s1, limit, rate):
    """The case of the two-column problem whose integral is near q."""
    if program == "position_state":
        return near(rng, q), s0, s1, limit, rate
    v0 = rng.choice((0.0, 0.0, 0.0, TINY, ordinary(rng), -ordinary(rng), 1e300 * rng.uniform(-1, 1)))
    return v0, s0, near(rng, Q(v0) + q), s1, limit, rate


def shape(program, rng):
    """At the direct ramp, at the first touch of the limit, or at the end of the blocked interval."""
    limits = [a_limit(rng) for _ in range(3)]
    s0, s1 = two_states(rng, limits[0])
    if program == "position_jerk_state":
        marks = rt.pjstate_marks(s0, s1, *limits)
        direct = marks[0], marks[len(marks) // 2]
        return near(rng, rng.choice(direct if rng.random() < .3 else marks)), s0, s1, *limits
    limit, rate = map(Q, limits[:2])
    a, b = Q(s0), Q(s1)
    touch = (2 * limit * limit - a * a - b * b) / (2 * rate)
    stop = (a * a + b * b) / (2 * rate)
    q = rng.choice((direct_change(a, b, rate),) * 3 + (touch, -touch, stop, -stop, Q(0)))
    return with_integral(program, rng, q, s0, s1, *limits[:2])


def dyadic(program, rng):
    """A motion with short binary phase durations, so that its target and the limits it touches are exact."""
    unit, clock = Q(2)**rng.randint(-8, 8), Q(2)**rng.randint(-6, 3)

    def length(zero=.3):
        return Q(0) if rng.random() < zero else rng.randint(1, 40) * clock

    sign = rng.choice((-1, 1))
    if program == "position_jerk_state":
        r, h, c, u, w = length(.1), length(.5), length(.5), length(.1), length(.5)
        s0 = rng.randint(-30, 30) * unit * clock * clock
        phases = ((r, unit), (h, 0), (r, -unit), (c, 0), (u, -unit), (w, 0), (u, unit))
        p, v, a, top, peak = Q(0), s0, Q(0), abs(s0), Q(0)
        for d, j in phases:
            p, v, a = p + v*d + a*d*d/2 + j*d**3/6, v + a*d + j*d*d/2, a + j*d
            top, peak = max(top, abs(v)), max(peak, abs(a))
        if peak == 0:
            peak = unit
        spare = [rng.choice((1, 1, 2)) for _ in range(2)]
        row = [sign * p, sign * s0, sign * v, max(top, unit * clock) * spare[0], peak * spare[1], unit]
        x = [finite(q) for q in row]
        return near(rng, row[0]), *x[1:]
    d1, d2, d3 = length(), length(.5), length()
    s0 = rng.randint(-60, 60) * unit * clock
    top = s0 + unit * d1
    s1 = top - unit * d3
    x = (s0 + top) * d1 / 2 + top * d2 + (top + s1) * d3 / 2
    limit = max(abs(s0), abs(s1), abs(top), unit * clock) * rng.choice((1, 1, 2))
    return with_integral(program, rng, sign * x, finite(sign * s0), finite(sign * s1), finite(limit), finite(unit))


def past_ramp(program, rng):
    """A target about as far past the direct ramp as the tolerance there reaches, where T* jumps."""
    limits = [a_limit(rng) for _ in range(3)]
    way = rng.choice((-1, 1))
    s0, s1 = (way*limits[0]*10**rng.uniform(-6, 0) for _ in range(2))
    if program == "position_jerk_state":
        gap, a, j = abs(Q(s1) - Q(s0)), Q(limits[1]), Q(limits[2])
        t = gap/a + a/j if gap*j > a*a else Q(2*math.sqrt(gap/j))
    else:
        t = abs(Q(s1) - Q(s0))/Q(limits[1])
    q = (Q(s0) + Q(s1))/2*t
    v0 = ordinary(rng)*rng.choice((-1, 0, 1)) if program == "velocity_state" else 0.0
    size = abs(Q(v0)) + abs(Q(v0) + q) if program == "velocity_state" else abs(q)
    x = q - way*nearby_room(q, size)*Q(4**rng.uniform(-3, 1))
    if program == "velocity_state":
        return v0, s0, finite(Q(v0) + x), s1, *limits[:2]
    return (finite(x), s0, s1, *limits[:2 if program == "position_state" else 3])


def at_cap(program, rng):
    """T* within a few units in the last place of 7000 s, or a direct ramp of about 7000 s."""
    if program == "position_jerk_state":
        x = rng.choice(rt.pjstate_cap_cases(rng, 12))
        return near(rng, x[0]), *x[1:]
    while True:
        limit, rate = a_limit(rng), a_limit(rng)
        s0, s1 = two_states(rng, limit)
        t = T_HI
        if rng.random() < .3:  # the end states 7000 s apart
            rate = finite(abs(Q(s1) - Q(s0)) / T_HI)
            if not LO <= rate <= HI:
                continue
            q = direct_change(Q(s0), Q(s1), Q(rate))
        elif t < abs(Q(s1) - Q(s0)) / Q(rate):
            continue
        else:
            q = most(t, Q(s0), Q(s1), Q(limit), Q(rate))
            if rng.random() < .5:
                q, s0, s1 = -q, -s0, -s1
        return with_integral(program, rng, q, s0, s1, limit, rate)


def tiny(program, rng):
    """States and targets among or next to the subnormal numbers."""
    limits = [a_limit(rng) for _ in range(3)]

    def small():
        return rng.choice((-1, 0, 1, 1)) * rng.choice((TINY * rng.randint(1, 9), 10**rng.uniform(-323, -300),
                                                      10**rng.uniform(-165, -150), 10**rng.uniform(-20, -6)))

    s0, s1, x = (small() for _ in range(3))
    if rng.random() < .3:
        s0 = s1 = rng.choice((s0, limits[0], -limits[0], limits[0] / 3))
    s0, s1 = (max(-limits[0], min(limits[0], s)) for s in (s0, s1))
    if program == "velocity_state":
        v0 = rng.choice((0.0, small()))
        return v0, s0, v0 + x, s1, *limits[:2]
    return (x, s0, s1, *limits[:2 if program == "position_state" else 3])


def extreme(program, rng):
    """Limits at both ends of the range and targets up to the largest binary64 numbers."""
    ends_ = (LO, up(LO), 2e-6, 1.0, HI, down(HI), 5e8)
    limits = [rng.choice(ends_) for _ in range(3)]
    s0, s1 = two_states(rng, limits[0])
    t = 7000 * 10**rng.uniform(-14, .3) if rng.random() < .8 else 1e300
    x = finite(Q(rng.choice((-1, 1)) * limits[0]) * Q(t))
    if program == "velocity_state":
        v0 = rng.choice((0.0, 1e300, -1e18, 7e12, -x / 2))
        return v0, s0, finite(Q(v0) + Q(x)), s1, *limits[:2]
    return (x, s0, s1, *limits[:2 if program == "position_state" else 3])


def outside(program, rng):
    """One state or limit a unit in the last place outside its range, or exactly on its edge."""
    x = list(shape(program, rng))
    n = 2 if program != "position_jerk_state" else 3
    k = rng.randrange(n + 1)
    if k == n:
        column = rng.choice((1, 3) if program == "velocity_state" else (1, 2))
        x[column] = math.copysign(rng.choice((up, float))(x[-n]), rng.uniform(-1, 1))
    else:
        x[-n + k] = rng.choice((down(LO), LO, 1e9, HI))
    return tuple(x)


GENERATORS = {"shape": (shape, 9), "past the ramp": (past_ramp, 3), "dyadic": (dyadic, 4), "cap": (at_cap, 2), "tiny": (tiny, 2),
              "extreme": (extreme, 2), "outside": (outside, 1)}


# ---------------------------------------------------------------------------
# The same motion in another form
# ---------------------------------------------------------------------------

def mirrored(program, x):
    n = 4 if program == "velocity_state" else 3
    return tuple(-y for y in x[:n]) + tuple(x[n:])


def reversed_in_time(program, x):
    if program == "velocity_state":
        return (-x[2], x[3], -x[0], x[1], *x[4:])
    return (x[0], x[2], x[1], *x[3:])


def scaled(program, x, length, clock):
    """Lengths times 2^length and times times 2^clock, or None where a column would leave the range or round."""
    powers = {"velocity_state": (1, 2, 1, 2, 2, 3), "position_state": (0, 1, 1, 1, 2),
              "position_jerk_state": (0, 1, 1, 1, 2, 3)}[program]
    out = []
    for y, k in zip(x, powers):
        try:
            z = math.ldexp(y, length - k * clock)
        except OverflowError:
            return None
        if math.ldexp(z, k * clock - length) != y:
            return None
        out.append(z)
    if not all(LO <= y <= HI for y in out[-(3 if program == "position_jerk_state" else 2):]):
        return None
    return tuple(out)


def simpler(program, x):
    """(the case brought to rest, simpler program, its columns)."""
    if program == "velocity_state":
        v0, a0, vf, _, a, j = x
        if a0 == 0 or not abs(v0) < 1e8:
            x = (v0, 0.0, vf, 0.0, a, j)
            return x, "scurve", (v0, vf, a, j, 0.0)
        room = up(up(finite(abs(Q(v0)) + Q(a0)**2 / (2 * Q(j)))))
        if room >= HI:
            return None
        return (v0, a0, 0.0, 0.0, a, j), "brake", (v0, a0, a, j, max(room, LO))
    rest = (x[0], 0.0, 0.0, *x[3:])
    return rest, SIMPLER[program][0], (abs(x[0]), *x[3:], *((0.0, 0.0) if program == "position_state" else (0.0,)))


# ---------------------------------------------------------------------------
# Why Ruckig's answer differs
# ---------------------------------------------------------------------------

def quicker(program, x, t):
    """The cause of a Ruckig duration t below T*."""
    best, direct, t = optimum(program, x), direct_time(program, x), Decimal(t)
    if past_jump(program, x) and abs(t - direct) < abs(t - best):
        return "jump: Ruckig takes the direct ramp"
    if t == 0:
        return "zero: Ruckig does not move"
    if abs(t - direct) < abs(best - direct) / 2:
        return "edge: Ruckig takes the direct ramp, T* leaves it like a root"
    return "digits lost to rounding, " + ("below" if best - t < best / 10**6 else "above") + " 1e-6 of T*"


def only_ruckig(program, x, status):
    if status == INVALID:
        n = 2 if program != "position_jerk_state" else 3
        if not all(L >= LO for L in x[-n:]):
            return "a limit below 1e-6"
        if not all(L <= HI for L in x[-n:]):
            return "a limit of 1e9 or more"
        return "a start or end state above its limit"
    if compare_time(program, T_HI, x) >= 0:
        return "T* <= 7000 s: needless"
    if optimum(program, x) < Decimal("7000.000000001"):
        return "T* > 7000 s by less than 1e-9 s"
    if direct_time(program, x) > Decimal("7000.000000001"):
        return "T* > 7000 s, other"
    return "T* > 7000 s, " + ("past the jump" if past_jump(program, x) else "leaving the direct ramp like a root")


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------

def total(program, x, tokens):
    return duration(program, (KINDS[program], x), tokens)


def expect_same(program, x, tokens, other, y, others, factor=1):
    """Both answers are the same motion: equal durations up to the solvers' bounds, or refused together."""
    if tokens[0] == "ok" and others[0] == "ok":
        s, t = total(program, x, tokens) * factor, total(other, y, others)
        if abs(s - t) > SLACK * max(s, t) + 8 * ETA * max(1, factor):
            return f"{float(s)!r} against {float(t)!r}"
        return None
    if tokens[0] == others[0]:
        return None
    if {tokens[0], others[0]} == {"ok", TOO_LONG}:
        # The time of the answer, in the seconds of the refused input. Past the jump a refusal gives way to the short motion
        # only if that saves 2^-9 of 7000 s, which no scaling keeps.
        if tokens[0] == "ok":
            long, refused = total(program, x, tokens) * factor, (other, y)
        else:
            long, refused = total(other, y, others) / factor, (program, x)
        if long >= T_HI * (1 - (Q(1, 256) if past_jump(*refused) else SLACK)):
            return None
    return f"{tokens[0]} against {others[0]}"


def aimed(job):
    program, binary, ruckig, seed, until = job
    rng, kind = random.Random(seed), KINDS[program]
    tally, found, slow = Counter(), {}, {}

    def note(name, case, detail):
        tally[name] += 1
        if len(found.setdefault(name, [])) < KEEP:
            found[name].append({"case": case, "detail": detail})

    def ask(name, path, rows):
        """Run and check rows; the tokens of each."""
        k = KINDS[name]
        got, lost, spent = answers(path, [line(name, i, (k, x)) for i, x in enumerate(rows)], 60)
        for i, why in lost.items():
            note(f"FAIL {why}", (k, rows[int(i)]), why)
        for i, x in enumerate(rows):
            tally[f"cases {name}"] += 1
            tokens = got.get(str(i))
            if tokens is None:
                if str(i) not in lost:
                    note("FAIL no row", (k, x), "")
                continue
            try:
                if check_row(name, (k, x), tokens) == "nearby":
                    tally["nearby answers"] += 1
            except (ValueError, OverflowError, ZeroDivisionError) as error:
                note(f"FAIL {name}: {error}"[:90], (k, x), " ".join(tokens))
        return [got.get(str(i)) for i in range(len(rows))], spent

    names = [name for name, (_, weight) in GENERATORS.items() for _ in range(weight)]
    while time.time() < until:
        name = rng.choice(names)
        batch = [GENERATORS[name][0](program, rng) for _ in range(BATCH)]
        batch = [x for x in batch if error_of(program, kind, x) != INVALID or name == "outside"]
        rows, spent = ask(program, binary, batch)
        slow[name] = max(slow.get(name, (0, None)), (spent / len(batch), batch[0]))
        for x, tokens in zip(batch, rows):
            if tokens:
                tally[f"{name}: {tokens[0]}"] += 1
                if tokens[0] != INVALID:
                    tally[f"target {('before', 'exactly at', 'past')[1 + side(program, x)]} the direct ramp"] += 1
        same = []  # (how, x, tokens, other program, y, factor)
        for x, tokens in zip(batch, rows):
            if not tokens or tokens[0] == INVALID or rng.random() < .5:
                continue
            how = rng.randrange(4)
            if how == 0:
                same.append(("mirrored", x, tokens, mirrored(program, x), 1))
            elif how == 1:
                same.append(("reversed", x, tokens, reversed_in_time(program, x), 1))
            else:
                length, clock = rng.randint(-20, 20), 0 if how == 2 else rng.randint(-6, 6)
                y = scaled(program, x, length, clock)
                if y:
                    same.append(("scaled", x, tokens, y, Q(2)**clock))
        got, _ = ask(program, binary, [s[3] for s in same])
        for (how, x, tokens, y, factor), others in zip(same, got):
            if not others:
                continue
            if why := expect_same(program, x, tokens, program, y, others, factor):
                note(f"FAIL {how}: durations differ", (kind, x), f"{y}: {why}")
            elif tokens[0] == others[0] == "ok":
                equal = total(program, x, tokens) * factor == total(program, y, others)
                tally[f"{how}: {'identical' if equal else 'within the bounds'}"] += 1
            else:
                tally[f"{how}: refused"] += 1
        # The simpler problem, brought to rest.
        pairs = [s for x in batch[::3] if error_of(program, kind, x) != INVALID and (s := simpler(program, x))]
        mine, _ = ask(program, binary, [s[0] for s in pairs])
        for other in SIMPLER[program]:
            chosen = [(x, tokens, y) for (x, o, y), tokens in zip(pairs, mine) if o == other and tokens]
            if not chosen:
                continue
            theirs, _ = ask(other, os.path.join(os.path.dirname(binary), PROGRAM.get(other, other)), [y for _, _, y in chosen])
            for (x, tokens, y), others in zip(chosen, theirs):
                if not others:
                    continue
                if why := expect_same(program, x, tokens, other, y, others):
                    note(f"FAIL {other}: durations differ", (kind, x), f"{y}: {why}")
                else:
                    tally[f"{other}: agrees"] += 1
        if ruckig:
            compare_ruckig(program, ruckig, batch, rows, note, tally)
    return tally, found, slow


def end_state(program, i, x):
    """The harness's `modes` row for a case: it returns the whole end state."""
    if program == "velocity_state":
        v0, a0, vf, af, a, j = x
        return f"{i} modes 1 velocity Time - 0 {v0!r} {a0!r} 0 {vf!r} {af!r} 1e300 {a!r} {j!r}"
    d, v0, vf, v, a, *j = x
    return f"{i} modes 1 position Time - 0 {v0!r} 0 {d!r} {vf!r} 0 {v!r} {a!r} {j[0] if j else 'inf'}"


def compare_ruckig(program, ruckig, batch, rows, note, tally):
    kind = KINDS[program]
    theirs, gone, _ = answers(ruckig, [ruckig_line(program, i, (kind, x)) for i, x in enumerate(batch)], 3)
    for i, why in gone.items():
        note(f"Ruckig: {why}", (kind, batch[int(i)]), why)
    for i, tokens in theirs.items():
        x, mine, t = batch[int(i)], rows[int(i)], float(tokens[1])
        if mine is None:
            continue
        if int(tokens[0]) < 0 or not math.isfinite(t):
            tally["Ruckig: no answer" + (", solved here" if mine[0] == "ok" else "")] += 1
            continue
        tally["Ruckig answers"] += 1
        if mine[0] != "ok":
            if t <= T_HI:
                note(f"only Ruckig answers: {only_ruckig(program, x, mine[0])}", (kind, x), " ".join(tokens))
            continue
        best = total(program, x, mine)
        if Q(t) < best * (1 - Q(1, 10**9)) - Q(1, 10**12):
            if compare_time(program, t, x) >= 0:
                note("FAIL Ruckig's shorter duration is not below T*", (kind, x), " ".join(tokens))
            miss = least_miss(program, x, t)
            if miss == 0:
                note("FAIL Ruckig's shorter duration is feasible", (kind, x), " ".join(tokens))
            note(f"quicker, {quicker(program, x, t)}", (kind, x),
                 {"here": float(best), "ruckig": t, "least miss": miss, "end": tokens[2:]})
        elif Q(t) > best * (1 + Q(1, 10**9)) + Q(1, 10**12):
            tally["Ruckig is slower"] += 1


# ---------------------------------------------------------------------------
# How often a target computed in floats lies past the jump
# ---------------------------------------------------------------------------

def float_target(program, rng, s0, s1, limits):
    """The integral of the direct ramp from s0 to s1, as a controller computes it in binary64."""
    if program == "position_jerk_state":
        gap, a, j = abs(s1 - s0), *limits[1:]
        t = 2 * math.sqrt(gap / j) if gap * j <= a * a else gap / a + a / j
        return (s0 + s1) / 2 * t
    rate = limits[1]
    t = abs(s1 - s0) / rate
    how = rng.randrange(3)
    if how == 0:
        return (s0 + s1) / 2 * t
    if how == 1:
        return abs(s1 * s1 - s0 * s0) / (2 * rate) * math.copysign(1, s0)
    return s0 * t + math.copysign(.5 * rate, s1 - s0) * t * t


def as_case(program, x, s0, s1, limits, start=0.0):
    if program == "velocity_state":
        return start, s0, start + x, s1, *limits[:2]
    return (start + x) - start, s0, s1, *limits[:2 if program == "position_state" else 3]


def jump(job):
    """Targets from the direct ramp in floats, then from a point on the last ramp of a returned motion, then at a
    known distance past the jump."""
    program, binary, ruckig, seed, until = job
    rng, kind = random.Random(seed), KINDS[program]
    tally, samples = Counter(), []

    def limits_():
        limits = [ordinary(rng) for _ in range(3)]
        return limits, *(limits[0] * rng.random() for _ in range(2))

    def record(label, batch):
        """batch: rows of (case, extra label). Count where both answer and Ruckig is much quicker."""
        cases_ = [x for x, _ in batch]
        got, lost, _ = answers(binary, [line(program, i, (kind, x)) for i, x in enumerate(cases_)], 60)
        theirs, _, _ = answers(ruckig, [end_state(program, i, x) for i, x in enumerate(cases_)], 3)
        require(not lost and all(str(i) in got for i in range(len(cases_))), f"{len(lost)} crashes or hangs, or missing rows")
        for i, (x, extra) in enumerate(batch):
            mine, his = got[str(i)], theirs.get(str(i))
            key = f"{label}{extra}"
            tally[f"{key}: cases"] += 1
            if mine[0] == INVALID:
                tally[f"{key}: invalid"] += 1
                continue
            check_row(program, (kind, x), mine)
            past = past_jump(program, x)
            tally[f"{key}: past the jump"] += past
            if mine[0] != "ok":
                tally[f"{key}: too long"] += 1
                continue
            if his is None or int(his[0]) < 0 or not math.isfinite(float(his[1])):
                tally[f"{key}: Ruckig no answer"] += 1
                continue
            t, best = float(his[1]), total(program, x, mine)
            if Q(t) < best * (1 - Q(1, 10**9)) - Q(1, 10**12):
                tally[f"{key}: Ruckig quicker"] += 1
                tally[f"{key}: Ruckig quicker by the jump"] += past
                if compare_time(program, t, x) >= 0:
                    tally["FAIL not below T*"] += 1
                miss = least_miss(program, x, t)
                tally["FAIL feasible"] += miss == 0
                p, v, a = map(float, his[3:6])
                end = (v, a) if program == "velocity_state" else (p, v)
                goal = (x[2], x[3]) if program == "velocity_state" else (x[0], x[2])
                samples.append({"label": key, "case": x, "here": float(best), "ruckig": t, "least miss": miss,
                                "miss": [float(abs(Q(e) - Q(g))) for e, g in zip(end, goal)], "end": end,
                                "past": past})
            elif Q(t) > best * (1 + Q(1, 10**9)) + Q(1, 10**12):
                tally[f"{key}: Ruckig slower"] += 1

    while time.time() < until:
        batch = []
        for _ in range(BATCH):
            limits, s0, s1 = limits_()
            start = rng.choice((0.0, ordinary(rng)))
            x = float_target(program, rng, s0, s1, limits)
            batch.append((as_case(program, x, s0, s1, limits, start), " from 0" if start == 0 else " from elsewhere"))
        record("direct ramp in floats", batch)
        batch = []
        for _ in range(BATCH):  # short decimals, as a person types them
            limits = [rng.randint(1, 20) / rng.choice((1, 10)) for _ in range(3)]
            s0, s1 = rng.sample(range(1, 21), 2)
            s0, s1, limits[0] = s0 / 10, s1 / 10, max(limits[0], s0 / 10, s1 / 10)
            batch.append((as_case(program, round(float_target(program, rng, s0, s1, limits), 6), s0, s1, limits), ""))
        record("short decimals", batch)
        batch = []
        for _ in range(BATCH):
            limits, s0, s1 = limits_()
            x = float_target(program, rng, s0, s1, limits)
            decade = rng.randint(-17, -5)
            x -= x * 10.0**(decade + rng.random())
            batch.append((as_case(program, x, s0, s1, limits), f" 1e{decade:+03d}"))
        record("relative distance past the jump", batch)
        replan(program, binary, rng, limits_, record)
    return tally, samples, {}


def replan(program, binary, rng, limits_, record):
    """From rest to a moving target; then plan again to it from a state on the last ramp, sampled in floats."""
    kind, first = KINDS[program], []
    for _ in range(BATCH):
        limits, _, s1 = limits_()
        x = limits[0] * 10**rng.uniform(-2, 2)
        first.append(as_case(program, x, 0.0, s1, limits))
    got, _, _ = answers(binary, [line(program, i, (kind, x)) for i, x in enumerate(first)], 60)
    batch = []
    for i, x in enumerate(first):
        tokens = got[str(i)]
        if tokens[0] != "ok":
            continue
        f = list(map(float, tokens[1:]))
        if program == "position_jerk_state":
            r1, h1, c, r2, h2, k = f[:6]
            p, v, a = 0.0, x[1], 0.0
            for d, u in ((r1, k), (h1, 0.0), (r1, -k), (c, 0.0)):
                p, v, a = p + d * (v + d * (a / 2 + d * u / 6)), v + d * (a + d * u / 2), a + d * u
            y = (x[0] - p, v, *x[2:])  # where the last ramp starts: the acceleration is zero nowhere else on it
        else:
            d1, d2, d3, k = f[:4]
            q, s = x[0] if program == "velocity_state" else 0.0, x[1]
            for d, u in ((d1, k), (d2, 0.0), (d3 * rng.random(), -k)):
                q, s = q + d * (s + d * u / 2), s + d * u
            y = (q, s, *x[2:]) if program == "velocity_state" else (x[0] - q, s, *x[2:])
        batch.append((y, ""))
    record("replan on the last ramp", batch)


# ---------------------------------------------------------------------------
# The widest refusal below 7000 s
# ---------------------------------------------------------------------------

def cap(job):
    """Refused inputs of position_jerk_state whose T* fits in 7000 s, the widest first.

    A hold makes up for a rise that was rounded down. Where a_max / j_max is just below r + ulp(r), with r a power of
    two, and nearly all of the time is hold, the phases sum to almost (1 + 2^-52) T*."""
    program, binary, _, seed, until = job
    rng, kind = random.Random(seed), KINDS[program]
    tally, best = Counter(), []

    def built():
        while True:
            power = rng.randint(-48, -8)
            r = Q(2)**power
            j = 2.0**rng.randint(-19, 29) * (1 + rng.randint(1, 10**6) * 2.0**-rng.choice((51, 40, 30)))
            a = finite(Q(j) * r * (1 + EPS_STATE))
            if not (LO <= a <= HI and LO <= j <= HI and r < Q(a) / Q(j) <= r * (1 + EPS_STATE)):
                continue
            hold = Q(finite(3500 - 2 * r))
            while 4 * r + 2 * hold <= T_HI:
                hold = Q(up(finite(hold)))
            peak = Q(j) * r * (r + hold)  # the least peak whose two ramps sum to more than 7000 s
            d = finite(peak * (peak / Q(a) + Q(a) / Q(j)))
            if peak < HI:
                return rng.choice((d, up(d))), 0.0, 0.0, max(LO, up(finite(peak)), rng.choice((LO, HI))), a, j

    while time.time() < until:
        batch = [built() for _ in range(BATCH)] + rt.pjstate_cap_cases(rng, BATCH)
        got, _, _ = answers(binary, [line(program, i, (kind, x)) for i, x in enumerate(batch)], 60)
        for i, x in enumerate(batch):
            tally["cases"] += 1
            check_row(program, (kind, x), got[str(i)])
            if got[str(i)][0] == TOO_LONG and compare_time(program, T_HI, x) >= 0:
                tally["refused with T* <= 7000 s"] += 1
                best.append((float(7000 - optimum(program, x)), x))
        best = sorted(set(best), reverse=True)[:20]
    return tally, [{"label": "refused", "case": x, "below": w} for w, x in best], {}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("aimed", "jump", "cap"))
    parser.add_argument("program", choices=PROGRAMS)
    parser.add_argument("binary")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--seed", type=int, default=200)
    parser.add_argument("--ruckig")
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.mode == "jump" and not args.ruckig:
        parser.error("jump needs --ruckig")
    until, run = time.time() + args.seconds, {"aimed": aimed, "jump": jump, "cap": cap}[args.mode]
    jobs = [(args.program, args.binary, args.ruckig, f"{args.mode}/{args.program}/{args.seed}/{k}", until)
            for k in range(args.jobs)]
    tally, found, samples, slow = Counter(), {}, [], {}
    with ProcessPoolExecutor(args.jobs) as pool:
        for t, f, s in pool.map(run, jobs):
            tally.update(t)
            for name, spent in s.items():
                slow[name] = max(slow.get(name, (0, None)), spent)
            if isinstance(f, list):
                samples += f
            else:
                for name, rows in f.items():
                    found.setdefault(name, []).extend(rows)
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"{args.mode} {args.program} seed {args.seed}: {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for row in found.get(name, [])[:2]:
            print(f"             {row['case']} -> {row['detail']}"[:400])
    for name, (spent, _) in sorted(slow.items()):
        print(f"  slowest batch of {name}: {1e6 * spent:.1f} us a case")
    if args.mode == "cap":
        for row in sorted(samples, key=lambda row: row["below"], reverse=True)[:5]:
            print(f"  refused {row['below']:.4g} s below 7000 s: {' '.join(map(repr, row['case']))}")
    if args.out:
        with open(args.out, "w") as stream:
            json.dump({"tally": tally, "found": found, "samples": samples, "slow": slow}, stream, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
