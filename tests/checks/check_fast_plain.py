"""Checks the fast planner without a jerk limit, one joint and groups, against its contract in exact numbers.

    python3 tests/checks/check_fast_plain.py build/fast_any_shared [REQUESTS] [SEED]

The proof says that no answer is wrong; `clauses` reads the same contract (rattle/fast/specs/Parabola.antt) in fractions. An answer is a time and the speed between two ramps
at the full acceleration. It ends at exactly the target's speed and misses its place by `w + k T + r` at most, and no motion that misses by half of that is shorter. `first` finds the
least time of these: in one direction the joints get further than the target except in one stretch of time at most, so a group has few times to look at.
No proof says that there is an answer: at most `MOST_REFUSED` of the requests of each kind may go without one, but for those that take more than 7000 s.
Answers that earlier planners gave and that the contract still refuses are in fast_plain_wrong.txt with the clause that they break.
"""
import ctypes
import math
import random
import sys
from collections import Counter
from decimal import Decimal, getcontext
from fractions import Fraction as F
from pathlib import Path

getcontext().prec = 80
UNIT = F(1, 2**53)
MOST_REFUSED = 0.001
BITS = {"lasts": 1, "lands": 4, "keeps": 8}
LONGEST = 7000
# A ramp of 2000 s ends beside the target, and the fastest motion to the target itself takes 10000 s. Then targets one number or two behind the
# joint, at the speed that it has.
ANSWERED = (
    (0.0, 2000.0, 6000000.0 - 10 * 2.0**-30, 4000.0, 6000.0, 1.0),
    (1e-22, 1 / 3, 9.999999999999999e-23, 1 / 3, 1.0, 1.0),
    (-1.2067128158354301e-12, 1 / 3, -1.2067128158354306e-12, 1 / 3, 1.0, 1.0),
    # This one asks for a speed that is a quarter of a unit below the limit, between ends just below it.
    (0.0, 1.3814887864912146, 0.00011311094642991467, 1.3818475766942515, 1.3824095054038119, 18.115350345064538),
)
CASES = Path(__file__).with_name("fast_plain_wrong.txt")
FEWEST = 42


class State(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("p", "v", "a")]


class Limits(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("v_max", "a_max", "j_max", "v_min", "a_min", "tolerance")]


class Near(ctypes.Structure):
    """How far from its place a joint may end: a distance, and one for each second, of which 0 asks for the least."""
    _fields_ = [(n, ctypes.c_double) for n in ("apart", "rate")]


class Joint(ctypes.Structure):
    _fields_ = [("mode", ctypes.c_uint32), ("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits), ("near", Near)]


class Ramps(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("time", "w", "t1", "t2", "t3")]


def missed(p0, v0, pf, vf):
    """What the library asks for: room for the rounding of both places, and nothing between two rests."""
    return Near((abs(p0) + abs(pf)) * 2.0**-49 if v0 or vf else 0.0, 0.0)


def request(p0, v0, pf, vf, v, a, down=0.0, *, tolerance=0.0):
    """The speed limit down defaults to that up. The tolerance is in position units."""
    return Joint(0, 0, State(p0, v0, 0.0), State(pf, vf, 0.0), Limits(v, a, math.inf, -down, -a if down else 0.0, tolerance), missed(p0, v0, pf, vf))


def asked(q):
    """The way, the speeds at its ends, the greatest speeds up and down that count for its start, the acceleration, and what the end may miss: for each second and beside that."""
    u, w, limits = F(q.current.v), F(q.target.v), q.limits
    up, down = max(F(limits.v_max), u), max(F(-limits.v_min or limits.v_max), -u)
    if not limits.v_min:
        up = down = max(up, down)
    return F(q.target.p) - F(q.current.p), u, w, up, down, F(limits.a_max), max(up, down) / 2**48, F(limits.tolerance) + F(q.near.apart)


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def shut(d, u, w, v, a, k, r):
    """The stretches of time, one at most, in which no motion gets as far up as the target, but for half of what it may miss. The furthest one of the time t has the
    peak (u + w + a t) / 2 or the hold at v. How far it gets is convex in t."""
    first, level = abs(w - u) / a, (2 * v - u - w) / a
    e = (u + w + k) / 2, (u + w) ** 2 / (4 * a) - (u * u + w * w) / (2 * a) + r / 2 - d
    ahead = lambda t: a / 4 * t * t + e[0] * t + e[1]
    square = e[0] ** 2 - a * e[1]
    roots = [(-decimal(e[0]) + sign * decimal(square).sqrt()) / decimal(a / 2) for sign in (-1, 1)] if square >= 0 else []
    roots = [t for t in roots if decimal(first) <= t <= decimal(level)]
    late = (((v - u) ** 2 + (v - w) ** 2) / (2 * a) + d - r / 2) / (v + k / 2)
    if late > level or not roots and ahead(first) < 0:
        roots.append(decimal(max(late, level)))
    if ahead(first) < 0:
        return [(Decimal(-1), roots[0])]
    return [(roots[0], roots[-1])] if len(roots) > 1 else []


def first(joints, least=0):
    """The least time from `least` on in which each of these joints has a motion that counts."""
    gaps, time = [], decimal(F(least))
    for q in joints:
        d, u, w, up, down, a, k, r = asked(q)
        time = max(time, decimal(abs(w - u) / a))
        gaps += shut(d, u, w, up, a, k, r) + shut(-d, -u, -w, down, a, k, r)
    while late := [end for start, end in gaps if start < time < end]:
        time = max(late)
    return time


def clauses(q, r):
    """The clauses of the contract that the answer r to the request q breaks by itself, but for how long it takes."""
    if not all(math.isfinite(getattr(r, n)) for n, _ in Ramps._fields_):
        return {"keeps"}
    time, w, t1, t2, t3 = [F(getattr(r, n)) for n, _ in Ramps._fields_]
    d, u, vf, up, down, a, k, apart = asked(q)
    ramps = abs(w - u) / a, abs(vf - w) / a
    broken, hold = set(), time - sum(ramps)
    if min(hold, t1, t2, t3) < 0 or time > LONGEST or not -down <= w <= up:
        broken.add("keeps")
    if abs((u + w) / 2 * ramps[0] + w * hold + (w + vf) / 2 * ramps[1] - d) > k * (1 + F(1, 2**40)) * time + apart:
        broken.add("lands")
    # The lengths as they are written.
    if abs(t1 + t2 + t3 - time) > 2 * UNIT * time + F(1, 2**900) or any(abs(x - y) > 2 * UNIT * y + F(1, 2**900) for x, y in zip((t1, t3), ramps)):
        broken.add("lasts")
    return broken


def later(joints):
    """The latest time that an answer may take: for one joint a 2^-39th and the time in which the speed changes by half of what it may miss more than the least one."""
    time = first(joints)
    if len(joints) > 1:
        return time * (1 + decimal(F(1, 2**38))) + decimal(F(1, 2**40))
    *_, a, k, _ = asked(joints[0])
    return (time + decimal(k / (2 * a))) / (1 - decimal(F(1, 2**39)))


def judged(joints, answers):
    """All clauses that these answers break, of joints that arrive together."""
    broken = set().union(*map(clauses, joints, answers))
    times = {r.time for r in answers}
    if len(times) != 1 or "keeps" not in broken and decimal(F(*times)) > later(joints):
        broken.add("lasts")
    return broken


def lift(x):
    """The 1024th number after a limit, or the largest one below 1e9."""
    return x if x == math.inf else min(math.nextafter(x, math.inf, steps=1024), math.nextafter(1e9, 0))


def lifted(q):
    """The joint under raised limits. It keeps its own if it starts outside of the raised ones, if its speed limit has no room or if its limits differ by direction."""
    v, a, j = [lift(getattr(q.limits, n)) for n in ("v_max", "a_max", "j_max")]
    b, c = F(q.current.v), F(q.current.a) if j < math.inf else F(0)
    settled = b + c * abs(c) / (2 * F(j)) if c else b
    if q.limits.v_min not in (0, -q.limits.v_max) or q.limits.v_max > 999999999 or max(abs(b), abs(settled)) > v or abs(c) > a:
        return q
    return Joint(q.mode, q.control, q.current, q.target, Limits(v, a, j, 0.0, 0.0, q.limits.tolerance), q.near)


def plan(library, joints):
    """The code, the joints with the limits that the answer has, and the answer. One joint is asked for by itself."""
    n, tries = len(joints), ctypes.c_uint32()
    asked_for, answers = (Joint * n)(*joints), (Ramps * n)()
    if n == 1:
        code = library.fast_raised_plain(asked_for, answers, ctypes.byref(tries))
    else:
        code = library.fast_raised_plain_group(asked_for, ctypes.c_size_t(n), answers, ctypes.c_size_t(n), ctypes.byref(tries))
    return code, [lifted(q) for q in joints] if tries.value in (2, 3) else joints, list(answers)


def fresh(rng, kind):
    v, a = rng.uniform(.5, 3), rng.uniform(1, 10)
    if kind == "wide limits":
        v, a = 10 ** rng.uniform(-2, 3), 10 ** rng.uniform(-2, 3)
    p0, pf, v0, vf = rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-.8, .8) * v, rng.uniform(-.8, .8) * v
    if kind == "from rest to rest":
        v0 = vf = 0.0
    if kind == "to rest":
        vf = 0.0
    if kind == "short":
        pf = p0 + rng.uniform(-.1, .1)
    if kind == "tiny way":
        pf = p0 + rng.choice((-1, 1)) * 10 ** rng.uniform(-12, -1)
    if kind == "next to a tie":
        # Next to the end of a ramp, by a few times the errors, with speeds and accelerations far apart.
        v, a = 10 ** rng.uniform(-3, 3), 10 ** rng.uniform(-3, 3)
        v0, vf = rng.uniform(-1, 1) * v, rng.uniform(-1, 1) * v
        if rng.random() < .5:
            vf = max(-v, min(v, v0 + rng.choice((-1, 1)) * v * 10 ** rng.uniform(-16, -1)))
        ramp, row = abs(F(vf) - F(v0)) / F(a), F(v) / 2**48
        p0, pf = 0.0, float(ramp * ((F(v0) + F(vf)) / 2 + F(rng.uniform(-3, 3)) * F(row)))
    if kind == "beside the target":
        # A few numbers from it, at the same speed or one a few numbers off.
        p0, v0 = rng.choice((-1, 1)) * 10 ** rng.uniform(-25, 2), rng.choice((-1, 1)) * 10 ** rng.uniform(-3, 3)
        v, a = abs(v0) * rng.uniform(1.01, 4), 10 ** rng.uniform(-1, 3)
        pf, vf = p0 + rng.randint(-5, 5) * math.ulp(p0), v0 + rng.choice((0, rng.randint(-5, 5))) * math.ulp(v0)
    if kind == "at the limits":
        v0, vf = rng.choice(((v, vf), (-v, vf), (v0, v), (v0, -v), (v, v)))
    if kind == "up to the limit":
        # The speed between the ramps is the limit, but for a few units.
        side = rng.choice((-1, 1))
        v0, vf = (side * v * (1 - 10 ** rng.uniform(-6, 0)) for _ in range(2))
        square = F(v) ** 2 * (1 + F(rng.uniform(-3, 3)) * UNIT)
        p0, pf = 0.0, side * float((square - (F(v0) ** 2 + F(vf) ** 2) / 2) / F(a))
    return p0, v0, pf, vf, v, a


def sided(rng, given):
    """The same request with a limit of its own for the speed down: a little or far from that up."""
    p0, v0, pf, vf, v, a = given
    down = v * 10 ** rng.uniform(-1, 1) ** 3
    return p0, max(v0, -down), pf, max(vf, -down), v, a, down


def restarted(given, r, t):
    """The request from the state at the time t of its answer."""
    p0, v0, pf, vf, v, a = given[:6]
    down = given[6] if len(given) > 6 else v
    up, back = (a if r.w >= v0 else -a), (a if vf >= r.w else -a)
    x = min(t, r.t1)
    p, u = p0 + v0 * x + up * x * x / 2, v0 + up * x
    x = min(max(t - r.t1, 0.0), r.t2)
    p += u * x
    x = max(t - r.t1 - r.t2, 0.0)
    return p + u * x + back * x * x / 2, max(-down, min(v, u + back * x)), *given[2:]


KINDS = ("through", "to rest", "from rest to rest", "short", "tiny way", "at the limits", "wide limits", "next to a tie", "beside the target", "restarted", "up to the limit")


def read_cases():
    for line in CASES.read_text().splitlines():
        if line and not line.startswith("#"):
            clause, *numbers = line.split()
            numbers = [float(x) for x in numbers]
            yield clause, numbers[:6], numbers[6:]


def kept():
    """All kept wrong answers: none may be lost, and they break these two clauses."""
    cases = list(read_cases())
    if len(cases) < FEWEST or {clause for clause, *_ in cases} != {"keeps", "lasts"}:
        sys.exit(f"{CASES.name} has {len(cases)} cases, but at least {FEWEST} belong there, for keeps and for lasts")
    return cases


def main():
    library = ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
    count, seed = [int(x) for x in sys.argv[2:4]] + [20000, 1][len(sys.argv) - 2:]
    if count < 1:
        sys.exit("REQUESTS has to be at least 1")
    rng = random.Random(seed)
    failed = False

    for given in (*ANSWERED, *(given for _, given, _ in kept())):
        code, joints, answers = plan(library, [request(*given)])
        if code or judged(joints, answers):
            failed = True
            print("no right answer to", given, code)
    q = request(0.0, 0.0, 1.0, 0.0, 2.0, 1.0)
    q.control = 1
    if plan(library, [q])[0] == 0:
        failed = True
        print("an answer to a request in velocity control")

    for p, d, w in ((2.**50, 2., 1e-20), (2.**77, 2.**29, 1e9), (2.**78, 2.**29, 1e9)):
        joint = request(p, 1., p + d, 1., 1e6, 1e6, tolerance=w)
        for group in ([joint], [joint, joint]):
            code, under, answers = plan(library, group)
            if code or judged(under, answers) or any(row.time != 0 for row in answers):
                failed = True
                print("wrong answer with rounding and a distance", p, d, w, len(group), code)

    for sign in (-1, 1):
        joint = request(0., .2, sign * 2., .1, 1., 2., .7, tolerance=.1)
        waiting = request(.5, 0., -.5, 0., .9, 1., .8, tolerance=1.)
        for group in ([joint], [waiting], [joint, waiting]):
            code, under, answers = plan(library, group)
            if code or judged(under, answers) or waiting in group and answers[-1].w != 0:
                failed = True
                print("wrong answer with a distance and limits per direction", sign, len(group), code)

    for n, apart in ((1, False), (1, True), (2, False), (7, False), (3, True)):
        for kind in KINDS:
            most = max(count // (1 if n == 1 else 2 * n), 1)
            long, refused, wrong = 0, Counter(), Counter()
            for _ in range(most):
                drawn = [fresh(rng, "through" if kind == "restarted" else kind) for _ in range(n)]
                if apart:
                    drawn = [sided(rng, given) if rng.random() < .7 or n == 1 else given for given in drawn]
                if kind == "restarted":
                    code, _, answers = plan(library, [request(*given) for given in drawn])
                    if code:
                        refused["start"] += 1
                        continue
                    at = rng.uniform(0, answers[0].time) if rng.random() < .5 else answers[0].time * (1 - 10 ** rng.uniform(-16, 0))
                    drawn = [restarted(given, r, at) for given, r in zip(drawn, answers)]
                joints = [request(*given) for given in drawn]
                code, under, answers = plan(library, joints)
                if code:
                    if first(joints) > LONGEST - 1:
                        long += 1
                    else:
                        refused[code] += 1
                    continue
                for clause in judged(under, answers):
                    wrong[clause] += 1
            share = sum(refused.values()) / max(most - long, 1)
            bad = sum(refused.values()) > 1 + MOST_REFUSED * most or bool(wrong) or 2 * (most - long) <= most
            failed |= bad
            name = f"{kind}{', limits per direction' if apart else ''}, {n} joint{'s' if n > 1 else ''}"
            print(f"{'FAIL' if bad else 'ok':5}{name:60}{most - long} requests of {LONGEST} s or less, {100 * share:.3f} % without an answer {dict(refused)}, wrong: {dict(wrong)}", flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(main())
