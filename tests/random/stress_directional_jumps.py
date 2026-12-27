"""Where the least time of position_jerk_directional jumps (docs/math.md,
chapter 4). Nothing here is a proof: the places and their conditions are derived by hand, and this file compares
them with the exact reference of the checker (`least_time`, 100 digits) on random pairs of states.

    python tests/random/stress_directional_jumps.py places SEED N [wide|slow|tight|edge|crest]
        at the end of every motion with one ramp each way, and at every crest that the formula gives: is the jump
        on the side that the table says, and how long is the detour
    python tests/random/stress_directional_jumps.py blind SEED N [wide|slow|tight|edge|crest]
        scan a range of targets, locate every jump by bisection, and match it with a place of the table
    python tests/random/stress_directional_jumps.py examples
        inputs next to jumps and those of docs/math.md, chapter 4, with their least times

`wide` has speed limits of 60, `tight` of at most 3, `slow` speeds below 0.6. `edge` has what random states never
are: single ramps (between accelerations of one sign, through zero, from zero), equal states, rest to rest, and
two-ramp motions with a waiting speed of exactly zero. `crest` has states between which a crest of three ramps lies,
with its peak held at the limit or not, in each of the four readings; random states seldom have one. J is 1. Exit
code 1 on a jump that is not as the table says.

The rows of the table, as this file reads them. `sides` of a two-ramp motion X with the waiting speeds s0, s1:
  the direct motion and the upper end of the excluded levels: above when both are below 0, below when both are above;
  the lower end: the reverse;
  a single ramp between accelerations of one sign, neither zero, and equal states with a0 = af != 0: both sides;
  every other single ramp, and equal states with a0 = af = 0, are direct motions of the first row, with the
  waiting speeds v0 + a0 T/2 and v0 + a0 |a0|/2 (the speed where the acceleration is zero);
  where a crest ends at the end of a two-ramp motion, the crest's row adds its side."""
import math
import random
import statistics
import sys
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_position_jerk_directional as checker


ZERO = 1e-12        # a waiting speed this near to 0 is 0: the edge cases are built in binary64


def least(case, d):
    return float(checker.least_time((Q(d),) + tuple(map(Q, case[1:]))))


def drive(u, b, phases):
    """The duration and the distance of phases (seconds, jerk) from the speed u and the acceleration b."""
    x, v, acc, time = 0.0, u, b, 0.0
    for t, j in phases:
        x += t*(v + t*(acc/2 + t*j/6))
        v += t*(acc + t*j/2)
        acc += j*t
        time += t
    return time, x


def up_first(u, b, w, f, a):
    """The motions b -> p -> f with p >= b, f, held at a where p would pass it: (T, D, s0, s1, p, hold)."""
    out = []
    change = w - u
    g = (b*b + f*f)/2 + change
    if g < 0:
        return out
    for p in (math.sqrt(g), -math.sqrt(g)):
        if p < max(b, f) - 1e-12:
            continue
        hold = 0.0
        if p > a:
            p = a
            hold = (change - (2*a*a - b*b - f*f)/2) / a
            if p < max(b, f) or hold < 0:
                continue
        time, x = drive(u, b, ((p - b, 1.0), (hold, 0.0), (p - f, -1.0)))
        out.append((time, x, u + b*(p - b)/2, w - f*(p - f)/2, p, hold))
        if g == 0:
            break
    return out


def ramp_motions(case):
    """The motions with one ramp each way, by duration, each with its two waiting speeds and its role."""
    _, u, b, w, f, _, _, n, p, _ = case
    found = [dict(T=t, D=x, s0=s0, s1=s1, e=e, hold=h) for t, x, s0, s1, e, h in up_first(u, b, w, f, p)]
    found += [dict(T=t, D=-x, s0=-s0, s1=-s1, e=-e, hold=h) for t, x, s0, s1, e, h in up_first(-u, -b, -w, -f, -n)]
    found.sort(key=lambda r: r["T"])
    motions = []
    for r in found:
        if not (motions and abs(motions[-1]["T"] - r["T"]) < 1e-12 and abs(motions[-1]["D"] - r["D"]) < 1e-12):
            motions.append(r)
    # The fourth row: G- = min(a0^2, af^2) > 0 in the direction in which both accelerations are positive.
    low = (b*b + f*f)/2 - (w - u) * (1 if b > 0 else -1)
    single = b*f > 0 and abs(low - min(b*b, f*f)) <= 1e-12 * (1 + b*b + f*f)
    if single and len(motions) == 3 and abs(motions[0]["D"] - motions[1]["D"]) < 1e-9:
        del motions[1]            # the direct motion and the last before the gap are one motion, apart by rounding
    # Any other single ramp passes or touches zero: the two motions with three ramps next to it wait at v0 + a0 T/2
    # and at the speed where the acceleration is zero.
    ramp = abs((w - u) - (f + b) * abs(f - b) / 2) <= 1e-12 * (1 + abs(u) + abs(w) + b*b + f*f)
    if ramp and not single and motions:
        motions[0]["s0"], motions[0]["s1"] = u + b * abs(f - b) / 2, u + b * abs(b) / 2
        del motions[1:]           # the same ramp again, read with the other extreme
    for i, r in enumerate(motions):
        if single and i == 0:
            r["place"] = "a single ramp of one sign, or equal states that accelerate"
        elif ramp and i == 0:
            r["place"] = "the end of the direct motion, a single ramp through or from zero"
        elif i == 0:
            r["place"] = "the end of the direct motion"
        elif len(motions) == 3 and i == 1:
            r["place"] = "the lower end of the excluded levels"
        else:
            r["place"] = "the upper end of the excluded levels"
        both_lose, both_gain = r["s0"] < -ZERO and r["s1"] < -ZERO, r["s0"] > ZERO and r["s1"] > ZERO
        if single and i == 0:
            r["sides"] = "updown"
        elif r["place"] == "the lower end of the excluded levels":
            r["sides"] = ("up" if both_gain else "") + ("down" if both_lose else "")
        else:
            r["sides"] = ("up" if both_lose else "") + ("down" if both_gain else "")
    return motions


def crests_in(u, b, w, f, a):
    """Motions b up to p, down to q > 0, up to f, with the waiting speed r + q^2 - q p / 2 zero and falling as q
    falls: (T, D), and a third entry where p is held at the limit a."""
    out = []
    if f <= 0:
        return out
    r = w - f*f/2
    c = r - (u - b*b/2)
    disc = (8*r - c)**2 - 48*r*r
    if disc < 0:
        return out
    for s in (1, -1):
        q2 = (c - 8*r + s*math.sqrt(disc)) / 6
        if q2 <= 0 or c + q2 < 0:
            continue
        q, p = math.sqrt(q2), math.sqrt(c + q2)
        if not (q <= f + ZERO and p >= q and p >= b - ZERO and p <= a + ZERO):
            continue
        if abs(r + q2 - q*p/2) > 1e-6 * (abs(r) + q2):      # the squared equation has other roots
            continue
        if 2*q - (q2 + p*p)/(2*p) <= 0:                      # the waiting speed rises as q falls: not the furthest
            continue
        out.append(drive(u, b, ((max(p - b, 0.0), 1.0), (p - q, -1.0), (max(f - q, 0.0), 1.0))))
    # the same with the top held at a: the waiting speed is r + q^2 - q a / 2, and falls as q falls where q > a / 4
    disc = a*a/4 - 4*r
    if a > 0 and disc >= 0:
        q = (a/2 + math.sqrt(disc)) / 2
        hold = (c + q*q - a*a) / a
        if 0 < q <= f + ZERO and a >= b and a > q and q > a/4 and hold > 0:
            out.append(drive(u, b, ((a - b, 1.0), (hold, 0.0), (a - q, -1.0), (max(f - q, 0.0), 1.0))) + ("held",))
    return out


def crests(case):
    _, u, b, w, f, _, _, n, p, _ = case
    out = []
    for frame, sign, limit in (((u, b, w, f), 1, p), ((-u, -b, -w, -f), -1, -n), ((w, -f, u, -b), 1, -n), ((-w, f, -u, b), -1, p)):
        out += [dict(T=m[0], D=sign*m[1], side="up" if sign > 0 else "down", held=len(m) > 2) for m in crests_in(*frame, limit)]
    return out


def edge_case(rng, p, n):
    """States that a random draw never gives: (v0, a0, vf, af). Accelerations are multiples of 1/64 and speeds of
    1/8192, so that every square and sum below is exact in binary64 and a ramp is one ramp, not two a rounding
    error apart."""
    kind = rng.choice(("one sign", "one sign", "through zero", "from zero", "equal", "equal at rest", "rest",
                       "zero at the end", "zero at the end", "zero at the start", "zero at the start"))
    sign = rng.choice((1, -1))
    top, bottom = (p, -n) if sign > 0 else (-n, p)       # the limits of the peak and the trough in that direction

    def level(lo, hi):
        return rng.randint(int(lo * 64), int(hi * 64)) / 64

    u = rng.randint(-3 * 8192, 3 * 8192) / 8192
    if kind in ("one sign", "through zero", "from zero"):
        b, f = level(1/16, top), level(1/16, top)
        if kind == "through zero":
            b = -level(1/16, bottom)
        if kind == "from zero":
            b = 0.0
        if rng.random() < 0.5 and kind != "through zero":
            b, f = f, b
        w = u + (f + b) * abs(f - b) / 2           # one ramp from b to f at the full jerk
        return sign*u, sign*b, sign*w, sign*f
    if kind in ("equal", "equal at rest", "rest"):
        b = 0.0 if kind != "equal" else sign * level(1/16, top)
        u = 0.0 if kind == "rest" else u
        return u, b, u, b
    # A direct motion b up to e down to f with one waiting speed zero: s1 = w - f (e - f)/2 or s0 = u + b (e - b)/2.
    b, f = level(-0.9 * bottom, 0.9 * top), level(-0.9 * bottom, 0.9 * top)
    e = level(max(b, f, 0.0), top)
    gain = (2*e*e - b*b - f*f) / 2
    if kind == "zero at the end":
        w = f * (e - f) / 2
        u = w - gain
    else:
        u = -b * (e - b) / 2
        w = u + gain
    return sign*u, sign*b, sign*w, sign*f


def crest_case(rng, p, n):
    """States between which a crest lies: (v0, a0, vf, af). In one of the four readings the acceleration rises from b
    to the peak, falls to q > 0 and rises to f >= q, with a waiting speed of zero that falls as q falls; the peak is
    held at its limit for a while, or lies below it. Accelerations and the hold are multiples of 1/64, so that every
    number below is exact in binary64."""
    sign, back = rng.choice((1, -1)), rng.random() < 0.5
    # The limit of the peak in that reading, and of the trough: backwards the accelerations change their signs.
    top, bottom = (p, -n) if (sign > 0) != back else (-n, p)

    def level(lo, hi):
        return rng.randint(math.ceil(lo * 64), math.floor(hi * 64)) / 64

    if rng.random() < 0.5:
        peak, hold = top, rng.randint(1, 128) / 64
        q = level(top / 4 + 1/64, top - 1/64)    # the waiting speed falls where q > top / 4
        r = top * q / 2 - q * q
    else:
        peak, hold = level(1/8, top), 0.0
        q = level(0.27 * peak + 1/64, peak)                 # it falls where 4 p q > p^2 + q^2
        r = q * peak / 2 - q * q
    c = peak * peak - q * q + peak * hold
    b, f = level(-bottom, peak), level(q, top)
    u, w = r - c + b * b / 2, r + f * f / 2
    return (sign*w, -sign*f, sign*u, -sign*b) if back else (sign*u, sign*b, sign*w, sign*f)


def random_case(rng, kind):
    while True:
        p, n = rng.choice((0.5, 1, 2, 5)), -rng.choice((0.5, 1, 2, 5))
        if kind == "crest":
            u, b, w, f = crest_case(rng, p, n)
            case = (0.0, u, b, w, f, -60.0, 60.0, n, p, 1.0)
            if checker.valid(case):
                return case
            continue
        if kind == "edge":
            u, b, w, f = edge_case(rng, p, n)
            case = (0.0, u, b, w, f, -60.0, 60.0, n, p, 1.0)
            if checker.valid(case):
                return case
            continue
        hi, lo = (rng.uniform(0.5, 3), -rng.uniform(0.5, 3)) if kind == "tight" else (60.0, -60.0)
        b = rng.uniform(n, p) * rng.choice((0, 1, 1, 1))
        f = rng.uniform(n, p) * rng.choice((0, 1, 1, 1))
        if kind == "slow":
            u = rng.uniform(-0.6, 0.6)
            w = u + rng.uniform(-1, 1) * rng.choice((0.1, 0.5, 1))
        else:
            u = rng.uniform(lo, hi) * (1 if kind == "tight" else 0.05)
            w = u + rng.uniform(-1, 1) * rng.choice((0.1, 1, 3))
            if rng.random() < 0.15:
                w, f = u, b
        case = (0.0, u, b, w, f, lo, hi, n, p, 1.0)
        if checker.valid(case):
            return case


def places(seed, count, kind):
    rng = random.Random(seed)
    counts, detours, wrong = {}, {}, 0

    def note(place, time, far):
        detours.setdefault(place, []).append((far - time, far / time if time > 1e-9 else None))

    for _ in range(count):
        case = random_case(rng, kind)
        motions, tops = ramp_motions(case), crests(case)
        for r in motions:
            for top in tops:        # a crest that ends where this motion ends: that row adds its side
                if abs(top["D"] - r["D"]) < 1e-10 * max(1.0, abs(r["D"])):
                    r["sides"] = "".join(s for s in ("up", "down") if s in r["sides"] or s == top["side"])
                    top["with"] = r
                    if ", and a crest" not in r["place"]:
                        r["place"] += ", and a crest"
            # Between equal states the end is 0 exactly, and T* grows like a cube root next to it: a smaller step.
            step = 1e-11 * max(1.0, abs(r["D"])) if r["T"] > 0 else 1e-18
            time, tol = r["T"], 1e-4 * max(1.0, r["T"])
            alone = r["place"].startswith("a single ramp of one sign")

            def look(step):
                below, above = least(case, Q(r["D"]) - Q(step)), least(case, Q(r["D"]) + Q(step))
                if abs(min(below, above) - time) < tol or (alone and min(below, above) > time):
                    seen = ("up" if above - time > tol else "") + ("down" if below - time > tol else "")
                    if seen and r["place"].startswith("the lower") and max(below, above) < motions[2]["T"] - tol:
                        seen = "a detour shorter than the gap"
                else:       # hidden: reached sooner by another motion
                    seen = "hidden" if max(below, above) < time + tol else "odd"
                return seen, below, above

            seen, below, above = look(step)
            if seen not in ("hidden", r["sides"]) and r["T"] > 0:
                # Where a waiting speed is zero the least time rises like a square root, which a step can take for a
                # jump. A jump is as high at a hundredth of the step.
                seen, below, above = look(step / 100)
                r["place"] += ", at the smaller step"
            if seen in ("up", "down", "updown"):
                note(r["place"], time, min(below, above) if seen == "updown" else max(below, above))
            good = seen in ("hidden", r["sides"])
            wrong += not good
            key = (r["place"] + (", held" if r["hold"] > 0 else ""), "table: " + (r["sides"] or "none"), "seen: " + (seen or "none"))
            counts[key] = counts.get(key, 0) + 1
            if not good:
                print("NOT AS THE TABLE SAYS", key, case, r, below, above, flush=True)
        for r in tops:
            if "with" in r:         # compared above, with the two-ramp motion that ends there
                continue
            step = 1e-9 * max(1.0, abs(r["D"]))
            below, above = least(case, Q(r["D"]) - Q(step)), least(case, Q(r["D"]) + Q(step))
            time, tol = r["T"], 1e-3 * max(1.0, r["T"])
            near, far = (below, above) if r["side"] == "up" else (above, below)
            seen = "odd" if near > time + tol else "hidden" if near < time - tol else r["side"] if far - time > 5*tol else "none"
            good = seen in ("hidden", r["side"], "none")      # none: a jump of less than five thousandths of the time
            wrong += not good
            if seen == r["side"]:
                note("a crest" + (", held" if r["held"] else ""), time, far)
            key = ("a crest" + (", held" if r["held"] else ""), "table: " + r["side"], "seen: " + seen)
            counts[key] = counts.get(key, 0) + 1
            if not good:
                print("NOT AS THE TABLE SAYS", key, case, r, below, above, flush=True)
    for key in sorted(counts):
        print(counts[key], *key, sep=" | ")
    for place, found in sorted(detours.items()):
        ratios = [q for _, q in found if q is not None]
        print(f"detours at {place}: {len(found)}, longest {max(e for e, _ in found):.3g} s more"
              + (f", at most {max(ratios):.4g} times the motion, median {statistics.median(ratios):.3g}" if ratios else ""))
    print(f"{count} pairs of states ({kind}), {wrong} not as the table says")
    return wrong


def blind(seed, count, kind):
    rng = random.Random(seed)
    jumps = unknown = 0
    for _ in range(count):
        case = random_case(rng, kind)
        motions, tops = ramp_motions(case), crests(case)
        ends = [r["D"] for r in motions] or [0.0]
        lo, hi = Q(min(ends) - rng.choice((0.5, 3))), Q(max(ends) + rng.choice((0.5, 3)))
        grid = [lo + (hi - lo) * k / 160 for k in range(161)]
        times = [least(case, d) for d in grid]
        for k in range(160):
            if abs(times[k + 1] - times[k]) < 0.15:
                continue
            a, b, ta, tb = grid[k], grid[k + 1], times[k], times[k + 1]
            for _ in range(46):
                mid = (a + b) / 2
                tm = least(case, mid)
                if abs(tm - ta) >= abs(tb - tm):
                    b, tb = mid, tm
                else:
                    a, ta = mid, tm
            if abs(tb - ta) < 0.01:
                continue
            jumps += 1
            at = float((a + b) / 2)
            if not any(abs(r["D"] - at) < 1e-6 * max(1, abs(at)) for r in motions + tops):
                unknown += 1
                print(f"A JUMP AT NO PLACE OF THE TABLE: D = {at!r}, T* {ta!r} -> {tb!r}", case, flush=True)
    print(f"{count} pairs of states ({kind}): {jumps} jumps, {unknown} at no place of the table"
          + ("" if jumps else "; NO JUMP WAS FOUND, SO NOTHING WAS TESTED"))
    return unknown or not jumps


def examples():
    """Inputs next to jumps, with those of docs/math.md, chapter 4: (v0, a0, vf, af), the limits of the acceleration,
    the end of the motion, the sides of the table and the least times at the end, just below and just above."""
    wrong = 0
    for name, state, (n, p), end, step, sides, times in (
            ("rest to rest: no jump", (0, 0, 0, 0), (-3, 3), Q(0), Q(1, 10**15), "", (0.0, 3.2e-5, 3.2e-5)),
            ("a single ramp from zero: only below", (1, 0, 1.5, 1), (-3, 3), Q(7, 6), Q(1, 10**9), "down", (1.0, 4.60, 1.000000001)),
            ("a single ramp through zero: only below", (5, -1, 5, 1), (-3, 3), Q(28, 3), Q(1, 10**9), "down", (2.0, 8.81, 2.0000000002)),
            ("a waiting speed of zero, and a crest: above", (-3, 0, 0.5, 1), (-3, 3), Q(-29, 6), Q(1, 10**15), "up", (3.0, 3.0, 5.32)),
            ("equal states that accelerate: both sides", (0.5, 1, 0.5, 1), (-1, 1), Q(0), Q(1, 10**16), "updown", (0.0, 6.0, 6.0))):
        case = (0.0,) + tuple(map(float, state)) + (-10.0, 10.0, float(n), float(p), 1.0)
        motions, tops = ramp_motions(case), crests(case)
        here = [r for r in motions if abs(r["D"] - float(end)) < 1e-12]
        said = here[0]["sides"] if here else "no motion ends there"
        said = "".join(s for s in ("up", "down") if s in said or any(t["side"] == s and abs(t["D"] - float(end)) < 1e-10 for t in tops))
        found = tuple(float(checker.least_time((d,) + tuple(map(Q, case[1:])))) for d in (end, end - step, end + step))
        seen = ("up" if found[2] - found[0] > 1e-3 else "") + ("down" if found[1] - found[0] > 1e-3 else "")
        good = said == sides == seen and all(abs(a - b) <= 6e-3 * max(1e-3, b) for a, b in zip(found, times))
        wrong += not good
        print("OK  " if good else "FAIL", name, "| table:", said or "none", "| seen:", seen or "none", "| T* at the end, below, above:", *found)
    print(f"5 examples, {wrong} not as the table says")
    return wrong


if __name__ == "__main__":
    if sys.argv[1] == "examples":
        sys.exit(1 if examples() else 0)
    mode, seed, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    kind = sys.argv[4] if len(sys.argv) > 4 else "wide"
    sys.exit(1 if {"places": places, "blind": blind}[mode](seed, count, kind) else 0)
