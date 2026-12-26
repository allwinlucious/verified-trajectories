"""Aimed stress of the closed-form solvers: inputs placed on their switching points in exact arithmetic.

    python tests/stress_closed_form.py PROGRAM BINARY [--seconds 50] [--jobs 2] [--seed 100] [--ruckig HARNESS]
                                       [--ordinary] [--out FILE]

PROGRAM is velocity, position, scurve (the rows `jerk` of the binary `position`), position_jerk or brake. Each family below solves one equality of the spec
(a tie of two regimes, T* = 7000 s, a requested duration at the feasibility margin, the brake headroom) with
fractions or 60-digit decimals, rounds the answer to binary64 and steps a few units in the last place to both sides.
The limits are drawn at the ends of the range, as powers of two (where the ties are exact), as short decimals and
log-uniform. Every row goes through the strict checker of tests/check.py. The durations that `fastest` returns come
back as requested durations, one unit to both sides as well.

With --ruckig every case that Ruckig answers more quickly, or alone, is put under a named cause, with the smallest
example found: more quickly means by over 1e-9 of the duration and 1e-12 s. --ordinary draws only cases whose
numbers are 0 or between 1e-3 and 1e4 in magnitude, and counts from 1e-12 of the duration and 1e-15 s.
"""
import argparse
import json
import math
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from common import (INVALID, T_HI, capacity, compare_brake_time, compare_position_jerk_time, compare_ramp_time, down,
                    jerk_t_r, up, upper_envelope_area)
from stress import answers, check_row, duration, line, ruckig_line

PROGRAMS = ("velocity", "position", "scurve", "position_jerk", "brake")
BATCH, KEEP = 600, 12
LO, HI = 1e-6, 1e9
FMAX = sys.float_info.max


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

def to_float(x):
    """The binary64 value nearest an exact number, or the largest finite one."""
    try:
        y = float(x)
    except OverflowError:
        y = math.inf if x > 0 else -math.inf
    return max(-FMAX, min(FMAX, y))


def near(rng, x, n=3):
    """The binary64 value nearest x, up to n units in the last place off."""
    y = to_float(x)
    for _ in range(abs(k := rng.randint(-n, n))):
        y = (up if k > 0 else down)(y)
    return max(-FMAX, min(FMAX, y))


def inside(x):
    return max(LO, min(down(HI), x))


class Draw:
    def __init__(self, seed, ordinary=False):
        self.rng, self.ordinary = random.Random(seed), ordinary

    def limit(self):
        rng, how = self.rng, self.rng.random()
        if self.ordinary:
            return float(f"{10**rng.uniform(-2, 3.5):.{rng.randint(0, 3)}e}") if how < .7 else 2.0**rng.randint(-8, 12)
        if how < .15:
            return rng.choice((LO, up(LO), up(up(LO)), 2e-6))
        if how < .3:
            return rng.choice((down(HI), down(down(HI)), 999999999.0, 5e8))
        if how < .5:
            return 2.0**rng.randint(-19, 29)
        if how < .75:
            return float(f"{10**rng.uniform(-3, 4):.{rng.randint(0, 2)}e}")
        return inside(math.exp(rng.uniform(math.log(LO), math.log(HI))))

    def time(self):
        """A duration to aim at: the cap, the 6999 s where the code changes to exact arithmetic, or anything."""
        how = self.rng.random()
        if self.ordinary:
            return Q(self.rng.choice((1, 2, 0.5, 0.1, 10, 100))) if how < .5 else Q(10**self.rng.uniform(-2, 3))
        if how < .5:
            return T_HI
        if how < .6:
            return Q(6999)
        return Q(10**self.rng.uniform(-9, 3.845))

    def requested(self, *marks):
        """A duration to ask for: an end of the range, one of the marks, or anything."""
        how = self.rng.random()
        if self.ordinary:
            return float(f"{10**self.rng.uniform(-2, 3):.{self.rng.randint(0, 3)}e}")
        if how < .15:
            return self.rng.choice((1e-9, up(1e-9), 2e-9, 7000.0, down(7000.0)))
        if how < .5 and marks:
            return max(1e-9, min(7000.0, near(self.rng, self.rng.choice(marks))))
        return 10**self.rng.uniform(-9, 3.845)

    def margin(self):
        """A factor within 20 units of 2^-53 of one: the feasibility margins are 4 to 8 units wide."""
        return 1 + Q(self.rng.randint(-20, 20), 2**53)

    def tiny(self):
        return self.rng.choice((5e-324 * self.rng.randint(1, 9), 10**self.rng.uniform(-323, -290),
                                2.2250738585072014e-308, 10**self.rng.uniform(-60, -15), 5.293955920339377e-23))

    def change(self, amount):
        """(v0, vf) with |vf - v0| next to `amount`, at rest, across zero or on top of a large velocity."""
        rng, how = self.rng, self.rng.random()
        if how < .35 or self.ordinary and how < .6:
            v0 = 0.0
        elif how < .55:
            v0 = -to_float(amount / 2)
        elif how < .7:
            v0 = to_float(amount * Q(rng.uniform(-3, 3)))
        elif self.ordinary:
            v0 = float(rng.randint(-20, 20))
        elif how < .95:
            v0 = 10**rng.uniform(-30, 16)
        else:
            v0 = rng.choice((1e30, up(1e30), 1e300, FMAX, 5e-324, 2.0**53))
        vf = near(rng, Q(v0) + amount)
        if rng.random() < .5:
            v0, vf = -v0, -vf
        return (vf, v0) if rng.random() < .3 else (v0, vf)


def ramp_amount(d, limit, slope, tiny=True):
    """An amount on a switch of the two-ramp problem (position without jerk, velocity with it), and a t_f."""
    rng, (v, a) = d.rng, (Q(limit), Q(slope))
    how = rng.random()
    if how < .25:                                        # triangle against trapezoid
        x = v*v/a
        return x, d.requested(2*v/a) if rng.random() < .3 else 0.0
    if how < .5:                                         # T* at the cap or at a time of the code
        return capacity(d.time(), v, a), rng.choice((0.0, 0.0, 7000.0))
    if how < .85:                                        # a requested duration at its feasibility margin
        t = d.requested(2*v/a)
        return capacity(Q(t), v, a) * d.margin(), t
    if how < .95 and tiny and not d.ordinary:
        return Q(d.tiny()), d.requested() if rng.random() < .3 else 0.0
    return Q(10**rng.uniform(-3, 3)), 0.0


def velocity_case(d):
    rng = d.rng
    up_, down_ = d.limit(), -d.limit()
    if rng.random() < .3:
        down_ = -up_
    how = rng.random()
    a = Q(up_ if rng.random() < .5 else -down_)
    if how < .35:
        kind, t, amount = "fastest", 0.0, a * d.time()
    elif how < .85:
        kind, t = "with_duration", d.requested()
        amount = a * Q(t) * d.margin()
    elif how < .93 and not d.ordinary:
        kind, amount = rng.choice(("fastest", "with_duration")), Q(d.tiny())
        t = d.requested()
    else:                                                # one unit in the last place of the velocity
        kind, amount, t = rng.choice(("fastest", "with_duration")), Q(0), d.requested()
    v0, vf = d.change(amount)
    return kind, [v0, vf, up_, down_, t if kind == "with_duration" else 0.0]


def position_case(d):
    v, a = d.limit(), d.limit()
    amount, t = ramp_amount(d, v, a)
    x = near(d.rng, amount)
    if d.rng.random() < .15 and not d.ordinary:          # the same tie, solved for a limit
        a = inside(near(d.rng, Q(v)**2 / Q(x))) if x > 0 else a
    return "position", [max(x, 0.0), v, a, 0.0, t]


def scurve_case(d):
    a, j = d.limit(), d.limit()
    amount, _ = ramp_amount(d, a, j)
    return "jerk", [*d.change(amount), a, j, 0.0]


def jerk_longest(v, a, j, t):
    """The distance with T* = t."""
    rise = jerk_t_r(v, a, j)
    if 2*rise <= t:
        return v*(t - rise)
    if t/4 <= a/j:
        return 2*j*(t/4)**3
    return a*(t/2 - a/j)*(t/2)


def position_jerk_case(d):
    rng = d.rng
    v, a, j = d.limit(), d.limit(), d.limit()
    if rng.random() < .3:                                # the peak velocity where the hold begins
        v = inside(near(rng, Q(a)**2 / Q(j)))
    with localcontext() as context:
        context.prec = 60
        w, b, k = map(Decimal, (v, a, j))
        how = rng.random()
        if how < .3:
            x = w * jerk_t_r(w, b, k)
        elif how < .5:
            x = 2*b**3 / k**2
        elif how < .85:
            t = d.time()
            x = jerk_longest(w, b, k, Decimal(t.numerator) / t.denominator)
        elif how < .95 and not d.ordinary:
            x = Decimal(d.tiny())
        else:
            x = Decimal(10**rng.uniform(-3, 3))
        x = near(rng, x)
    return "position", [max(x, 0.0), v, a, j, 0.0]


def brake_case(d):
    rng = d.rng
    limit, jerk = d.limit(), d.limit()
    a, j = Q(limit), Q(jerk)
    how = rng.random()
    if how < .25:
        a0 = limit
    elif how < .7:
        a0 = limit * rng.random()
    elif how < .8:
        a0 = 0.0
    elif how < .9 and not d.ordinary:
        a0 = d.tiny() if rng.random() < .7 else near(rng, Q("1e-120"))
    else:
        a0 = near(rng, a / 2**rng.randint(1, 20))
    a0 = min(a0, limit)
    b, how = Q(a0), rng.random()
    if how < .2:
        v0 = -b*b / (2*j)                                # the ramp to zero acceleration already stops
    elif how < .4:
        v0 = (a*a - b*b/2) / j                           # the peak just reaches the limit
        if rng.random() < .5:
            v0 = -v0
    elif how < .75:
        t = d.time()
        q = a*a + j*a*(t - (2*a - b)/j)                  # T* = t with a hold, starting with the acceleration on its way
        v0 = -(q - b*b/2) / j if q > a*a else -b*Q(rng.random())
    elif how < .9:
        v0 = Q(d.limit()) * Q(rng.choice((-1, 1)) * rng.random())
    else:
        v0 = Q(0) if d.ordinary else Q(rng.choice((-1, 1)) * rng.choice((d.tiny(), 1e-240, 0.0)))
    v0 = near(rng, v0)
    room = abs(Q(v0)) + b*b/(2*j)
    v_max = near(rng, room) if rng.random() < .6 else to_float(room * Q(1 + 10**rng.uniform(-12, 3)))
    if v_max < LO:
        v_max = LO
    if rng.random() < .15 and v_max >= LO:               # the headroom solved for the velocity instead
        v0 = near(rng, (Q(v_max) - b*b/(2*j)) * rng.choice((-1, 1)))
    if rng.random() < .5:
        v0, a0 = -v0, -a0
    return "brake", [v0, a0, limit, jerk, v_max]


CASE = {"velocity": velocity_case, "position": position_case, "scurve": scurve_case,
        "position_jerk": position_jerk_case, "brake": brake_case}


def is_ordinary(values):
    return all(x == 0 or 1e-3 <= abs(x) <= 1e4 for x in values)


def draw(program, d, n):
    out = []
    while len(out) < n:
        kind, x = CASE[program](d)
        if not d.ordinary or is_ordinary(x):
            out.append((kind, x))
    return out


def asked_again(program, case, tokens):
    """The duration that `fastest` returned, as a requested one, and its neighbours."""
    kind, x = case
    if tokens[0] != "ok" or program not in ("velocity", "position") or x[4] != 0 or kind == "with_duration":
        return []
    t = float(tokens[1])
    return [("with_duration" if program == "velocity" else kind, [*x[:4], y])
            for y in (down(t), t, up(t)) if 1e-9 <= y <= 7000]


# ---------------------------------------------------------------------------
# Why Ruckig is quicker, or answers alone
# ---------------------------------------------------------------------------

def furthest(program, case, t):
    """The largest change (velocity, or distance) that the exact limits allow in the time t, as a float."""
    kind, x = case
    t = Q(t)
    if program == "velocity":
        return to_float(t * abs(Q(x[2] if x[1] >= x[0] else x[3])))
    if program == "position":
        return to_float(capacity(t, Q(x[1]), Q(x[2])))
    if program == "scurve":
        return to_float(capacity(t, Q(x[2]), Q(x[3])))
    if program == "position_jerk":
        with localcontext() as context:
            context.prec = 60
            return to_float(jerk_longest(*map(Decimal, x[1:4]), Decimal(t.numerator) / t.denominator))
    raise ValueError(program)


def quicker_cause(program, case, t):
    """No motion within the limits takes less than T*, so a quicker one misses the target or passes a limit."""
    x = case[1]
    if program == "brake":
        v0, a0, limit, jerk = map(Q, x[:4])
        if Q(t) < abs(a0) / jerk:                        # not even the acceleration can get back to zero
            return "ends with an acceleration over 1e-12" if abs(a0) - jerk*Q(t) > Q("1e-12") else (
                "ends with an acceleration within 1e-12")
        left = -min(upper_envelope_area(Q(t), a0, limit, jerk) + v0, upper_envelope_area(Q(t), -a0, limit, jerk) - v0)
        return f"ends with a velocity of {'less than 1e-8' if left < Q('1e-8') else '1e-8 or more'}"
    wanted = abs(Q(x[1]) - Q(x[0])) if program in ("velocity", "scurve") else Q(x[0])
    short = wanted - Q(furthest(program, case, t))
    size = "less than 1e-8" if short < Q("1e-8") else "1e-8 or more"
    return f"{'stays at the start' if t == 0 else 'moves'}, {size} short of the target"


def refused_cause(program, case, status, t):
    kind, x = case
    if status != INVALID:
        over = exact_excess(program, case)
        return f"T* passes 7000 s by {over}"
    names = {"velocity": "v0 vf a_max a_min t_f", "position": "D v_max a_max j t_f", "scurve": "v0 vf a_max j_max 0",
             "position_jerk": "D v_max a_max j_max 0", "brake": "v0 a0 a_max j_max v_max"}[program].split()
    limits = {n: abs(v) for n, v in zip(names, x) if "_m" in n}
    signs = {n: (-v if n == "a_min" else v) for n, v in zip(names, x) if "_m" in n}
    if any(v <= 0 for v in signs.values()):
        return "a limit is zero or has the wrong sign"
    if any(v < LO for v in limits.values()):
        return "a limit is below 1e-6"
    if any(v >= HI for v in limits.values()):
        return "a limit is 1e9 or more"
    if program in ("position", "position_jerk") and x[0] < 0:
        return "the distance is negative"
    if program == "brake":
        v0, a0, limit, jerk, v_max = map(Q, x)
        over = max(abs(v0) / v_max - 1, abs(a0) / limit - 1, (abs(v0) + a0*a0/(2*jerk)) / v_max - 1)
        return f"the state is outside the limits by {'at most' if over <= Q('1e-12') else 'more than'} 1e-12 of them"
    return "other"


def exact_excess(program, case):
    """By how much the exact optimum passes the cap, as a class."""
    _, x = case
    far = T_HI * (1 + Q(1, 2**50))
    if program == "velocity":
        limit = x[2] if x[1] >= x[0] else x[3]
        beyond = (Q(x[1]) - Q(x[0])) / Q(limit) > far
    elif program == "position":
        beyond = compare_ramp_time(far, Q(x[0]), Q(x[1]), Q(x[2])) < 0
    elif program == "scurve":
        beyond = compare_ramp_time(far, abs(Q(x[1]) - Q(x[0])), Q(x[2]), Q(x[3])) < 0
    elif program == "position_jerk":
        beyond = compare_position_jerk_time(far, *map(Q, x[:4])) < 0
    else:
        beyond = compare_brake_time(far, *map(Q, x[:4])) < 0
    return "more than 8 units of 2^-53" if beyond else "at most 8 units of 2^-53"


def length(case):
    return sum(len(repr(x)) for x in case[1])


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------

def work(job):
    program, binary, ruckig, seed, until, ordinary = job
    d = Draw(seed, ordinary)
    share, least = (Q(1, 10**12), Q(1, 10**15)) if ordinary else (Q(1, 10**9), Q(1, 10**12))
    tally, found = Counter(), {}

    def note(name, case, detail):
        tally[name] += 1
        rows = found.setdefault(name, [])
        rows.append({"case": case, "detail": detail})
        rows.sort(key=lambda row: length(row["case"]))
        del rows[KEEP:]

    def judge(batch):
        rows, lost, _ = answers(binary, [line(program, i, case) for i, case in enumerate(batch)], 60)
        for i, case in enumerate(batch):
            tally["cases"] += 1
            tokens = rows.get(str(i))
            if tokens is None:
                note(f"FAIL {lost.get(str(i), 'no row')}", case, "")
                continue
            tally[tokens[0]] += 1
            try:
                check_row(program, case, tokens)
            except (ValueError, OverflowError, ZeroDivisionError) as error:
                note(f"FAIL {error}"[:90], case, " ".join(tokens))
        return rows

    while time.time() < until:
        batch = draw(program, d, BATCH)
        rows = judge(batch)
        again = [(case, place) for i, first in enumerate(batch) if str(i) in rows
                 for case, place in zip(asked_again(program, first, rows[str(i)]), ("below", "at", "above"))]
        again = d.rng.sample(again, min(len(again), BATCH // 2))
        if again:
            second = judge([case for case, _ in again])
            for i, (case, place) in enumerate(again):
                if second.get(str(i), [""])[0] == "none":
                    note(f"none {place} the duration of `fastest`", case, "")
                    if place == "at" and program == "velocity":
                        note("FAIL with_duration 6: refuses the duration of `fastest`", case, "")
        if not ruckig:
            continue
        asked = [text for i, case in enumerate(batch) if (text := ruckig_line(program, i, case))]
        theirs, gone, _ = answers(ruckig, asked, 3)
        for i, why in gone.items():
            note(f"Ruckig: {why}", batch[int(i)], why)
        for i, tokens in theirs.items():
            case, mine, t = batch[int(i)], rows.get(i), float(tokens[1])
            if mine is None:
                continue
            solved = int(tokens[0]) >= 0 and math.isfinite(t)
            tally["Ruckig answers" if solved else "Ruckig: no answer"] += 1
            detail = " ".join(tokens)
            if not solved:
                if mine[0] == "ok":
                    note(f"only the binary answers (Ruckig {tokens[0]})", case, detail)
                continue
            if mine[0] != "ok":
                if t <= T_HI:
                    note(f"only Ruckig answers, {mine[0]}: {refused_cause(program, case, mine[0], t)}", case, detail)
                continue
            best = duration(program, case, mine)
            if Q(t) < best * (1 - share) - least:
                note(f"Ruckig is quicker: {quicker_cause(program, case, t)}", case, f"{float(best)!r} against {detail}")
            elif Q(t) > best * (1 + share) + least:
                note("Ruckig is slower", case, f"{float(best)!r} against {detail}")
    return tally, found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", choices=PROGRAMS)
    parser.add_argument("binary")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--seed", type=int, default=100)
    parser.add_argument("--ruckig")
    parser.add_argument("--ordinary", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()
    until = time.time() + args.seconds
    tally, found = Counter(), {}
    with ProcessPoolExecutor(args.jobs) as pool:
        jobs = [(args.program, args.binary, args.ruckig, f"{args.program}/{args.seed}/{k}", until, args.ordinary)
                for k in range(args.jobs)]
        for t, f in pool.map(work, jobs):
            tally += t
            for name, rows in f.items():
                found[name] = sorted(found.get(name, []) + rows, key=lambda row: length(row["case"]))[:KEEP]
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"{args.program} seed {args.seed}: {tally['cases']} cases, {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for row in found.get(name, [])[:2]:
            print(f"             {row['case']} -> {row['detail']}"[:400])
    if args.out:
        with open(args.out, "w") as stream:
            json.dump({"program": args.program, "seed": args.seed, "tally": tally, "found": found}, stream, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
