"""Checks one joint without a jerk limit of the fast planner, against its contract in exact numbers.

    python3 tests/checks/check_fast_plain.py bazel-bin/fast/fast_shared [REQUESTS] [SEED]

The proof says that the check admits no wrong answer; `clauses` below reads the same contract
(rattle/fast/specs/PlainClause.antt) in fractions: the phases add up to the duration that is named up to a 2⁻⁵²th of it, and no motion that ends
within three quarters of the errors is shorter by more than `later` allows, a 2⁻³⁸th of its time and 2⁻⁴⁰ s. No proof says that the check admits the
right answers: one that always says no keeps the contract. So at most `MOST_REFUSED` of the requests of each kind may go without an answer, but for
those where every motion that ends within three quarters of the errors takes more than 7000 s, and the check itself has to say yes to every answer.
The requests of `ANSWERED` have to get one. Every wrong answer that
was ever given is in fast_plain_wrong.txt with the clause that it breaks, and has to be refused by that clause.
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
BITS = {"lasts": 1, "joins": 2, "lands": 4, "keeps": 8}
LONG = 8
# Requests, their answers and whether the check admits these with the first ramp up and down: from rest to rest with and without a time at the limit, down, already
# there, and already there at a speed whose allowed errors are too small to compute with.
RIGHT = (
    ((0.0, 0.0, 1.0, 0.0, 2.0, 1.0), (2.0, 1.0, 1.0, 0.0, 1.0), [True, False]),
    ((0.0, 0.0, 8.0, 0.0, 2.0, 1.0), (6.0, 2.0, 2.0, 2.0, 2.0), [True, False]),
    ((1.0, 0.0, 0.0, 0.0, 2.0, 1.0), (2.0, -1.0, 1.0, 0.0, 1.0), [False, True]),
    ((0.0, 0.0, 0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 0.0, 0.0, 0.0), [True, True]),
    ((0.0, 2.0**-199, 0.0, 2.0**-199, 1.0, 1.0), (0.0, 2.0**-199, 0.0, 0.0, 0.0), [True, True]),
)
# A ramp of 2000 s ends beside the target, and the fastest motion to the target itself takes 10000 s. Then targets one number or two behind the
# joint, at the speed that it has.
ANSWERED = (
    (0.0, 2000.0, 6000000.0 - 10 * 2.0**-30, 4000.0, 6000.0, 1.0),
    (1e-22, 1 / 3, 9.999999999999999e-23, 1 / 3, 1.0, 1.0),
    (-1.2067128158354301e-12, 1 / 3, -1.2067128158354306e-12, 1 / 3, 1.0, 1.0),
)
CASES = Path(__file__).with_name("fast_plain_wrong.txt")
FEWEST = 56  # kept wrong answers, and none broke the clause "keeps"


class State(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("p", "v", "a")]


class Limits(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("v_max", "a_max", "j_max", "v_min", "a_min")]


class Request(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits)]


class Ramps(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("time", "w", "t1", "t2", "t3")]


def request(p0, v0, pf, vf, v, a):
    return Request(0, State(p0, v0, 0.0), State(pf, vf, 0.0), Limits(v, a, float("inf"), 0.0, 0.0))


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def root(a, b, c, sign):
    """A time P with a P^2 + b P = c."""
    square = b * b + 4 * a * c
    return None if square < 0 else (-decimal(b) + sign * decimal(square).sqrt()) / decimal(2 * a)


def soonest(d, u, w, v, a, share):
    """The least time of a motion that ends within the share of the errors: `Plain-Within` with the table. The speed and the way may be off by the
    first and by the second of `rooms` for each second. All times are multiplied by a."""
    most = max(abs(u), abs(w))
    rooms = share * 4 * UNIT * most, share * min(16 * most, 8 * v) * UNIT
    ramp, s = abs(w - u), 1 if w >= u else -1
    # A single ramp comes first. It may end before the target's speed or behind it.
    first, last = max(ramp - rooms[0], F(0)), min(ramp + rooms[0], v - s * u)
    beside = a * d - first * u - s * first**2 / 2
    if abs(beside) <= rooms[1] * first:
        return decimal(first / a)
    up = 1 if beside > 0 else -1
    found = [root(F(s, 2), u + up * rooms[1], a * d, sign) for sign in (1, -1)]
    # Then one over a peak or a dip, to the nearest corner of the errors.
    start, end, way = up * u, min(up * w + rooms[0], v), up * a * d
    square = way + (start**2 + end**2) / 2
    peak = root(F(1, 4), (start + end) / 2 + rooms[1], way + (end - start) ** 2 / 4, 1)
    if peak is not None and peak + decimal(start + end) > decimal(2 * v):
        peak = decimal((square + v * v - v * (start + end)) / (v + rooms[1]))
    ramps = [x for x in found if x is not None and decimal(first) <= x <= decimal(last)]
    return min([*ramps, *([peak] if peak is not None else [])]) / decimal(a)


def later(time):
    """By how much an answer may be later than another motion."""
    return time * (1 + decimal(F(1, 2**38))) + decimal(F(1, 2**40))


def clauses(q, r):
    """The clauses of the contract that the answer r to the request q breaks."""
    numbers = [getattr(r, n) for n, _ in Ramps._fields_]
    if not all(abs(x) < float("inf") for x in numbers):
        return {"keeps"}
    time, w, t1, t2, t3 = map(F, numbers)
    u, vf, a = F(q.current.v), F(q.target.v), F(q.limits.a_max)
    d, v = F(q.target.p) - F(q.current.p), max(F(q.limits.v_max), abs(u))
    s = 1 if w - u >= vf - w else -1
    peak = u + s * a * t1
    end = peak - s * a * t3
    way = (u + peak) / 2 * t1 + peak * t2 + (peak + end) / 2 * t3
    total, most = t1 + t2 + t3, max(abs(u), abs(vf), abs(peak))
    broken = set()
    if min(t1, t2, t3) < 0 or total > 7000 or abs(w) > v or max(abs(peak), abs(end)) > (1 + 4 * UNIT) * v:
        broken.add("keeps")
    if max(abs(w - peak), abs(end - vf)) > 4 * UNIT * most:
        broken.add("joins")
    if abs(way - d) > min(8 * v, 16 * most) * UNIT * total:
        broken.add("lands")
    if abs(total - time) > 2 * UNIT * time or decimal(time) > later(soonest(d, u, vf, v, a, F(3, 4))):
        broken.add("lasts")
    return broken


def too_long(q):
    """Whether no motion that ends within three quarters of the errors takes 7000 s or less."""
    u, vf = F(q.current.v), F(q.target.v)
    d, v = F(q.target.p) - F(q.current.p), max(F(q.limits.v_max), abs(u))
    return soonest(d, u, vf, v, F(q.limits.a_max), F(3, 4)) > 7000


def admits(library, q, r):
    """What the proved check says, for the first ramp up and down."""
    return [library.fast_check_plain(ctypes.byref(q), down, ctypes.byref(r)) == 1 for down in (0, 1)]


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
        ramp, row = abs(F(vf) - F(v0)) / F(a), min(16 * max(abs(v0), abs(vf)), 8 * v) * UNIT
        p0, pf = 0.0, float(ramp * ((F(v0) + F(vf)) / 2 + F(rng.uniform(-3, 3)) * F(row)))
    if kind == "beside the target":
        # A few numbers from it, at the same speed or one a few numbers off.
        p0, v0 = rng.choice((-1, 1)) * 10 ** rng.uniform(-25, 2), rng.choice((-1, 1)) * 10 ** rng.uniform(-3, 3)
        v, a = abs(v0) * rng.uniform(1.01, 4), 10 ** rng.uniform(-1, 3)
        pf, vf = p0 + rng.randint(-5, 5) * math.ulp(p0), v0 + rng.choice((0, rng.randint(-5, 5))) * math.ulp(v0)
    if kind == "at the limits":
        v0, vf = rng.choice(((v, vf), (-v, vf), (v0, v), (v0, -v), (v, v)))
    return p0, v0, pf, vf, v, a


def restarted(given, r, t):
    """The request from the state at the time t of its answer."""
    p0, v0, pf, vf, v, a = given
    s = 1 if r.w - v0 >= vf - r.w else -1
    x = min(t, r.t1)
    p, u = p0 + v0 * x + s * a * x * x / 2, v0 + s * a * x
    x = min(max(t - r.t1, 0.0), r.t2)
    p += u * x
    x = max(t - r.t1 - r.t2, 0.0)
    return p + u * x - s * a * x * x / 2, max(-v, min(v, u - s * a * x)), pf, vf, v, a


KINDS = ("through", "to rest", "from rest to rest", "short", "tiny way", "at the limits", "wide limits", "next to a tie", "beside the target", "restarted")


def read_cases():
    for line in CASES.read_text().splitlines():
        if line and not line.startswith("#"):
            clause, *numbers = line.split()
            numbers = [float(x) for x in numbers]
            yield clause, numbers[:6], numbers[6:]


def kept():
    """All kept wrong answers: none may be lost, so there is one for each clause that was ever broken."""
    cases = list(read_cases())
    if len(cases) < FEWEST or {clause for clause, *_ in cases} != set(BITS) - {"keeps"}:
        sys.exit(f"{CASES.name} has {len(cases)} cases, but at least {FEWEST} belong there, for each clause but keeps")
    return cases


def main():
    library = ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
    count, seed = [int(x) for x in sys.argv[2:4]] + [20000, 1][len(sys.argv) - 2:]
    if count < 1:
        sys.exit("REQUESTS has to be at least 1")
    rng = random.Random(seed)
    failed = False

    for clause, given, answer in kept():
        q, r = request(*given), Ramps(*answer)
        if any(admits(library, q, r)):
            failed = True
            print("the check admits a kept wrong answer", clause, given, answer)
        said = library.fast_judge_plain(ctypes.byref(q), ctypes.byref(r))
        if clause not in clauses(q, r) or said >= 256 or not said & BITS[clause]:
            failed = True
            print("a kept wrong answer is not refused by", clause, given, answer, said)

    for given, answer, admitted in RIGHT:
        q, r = request(*given), Ramps(*answer)
        if clauses(q, r) or admits(library, q, r) != admitted:
            failed = True
            print("the check says", admits(library, q, r), "to a right answer", given, answer)
        q.control = 1
        if any(admits(library, q, r)):
            failed = True
            print("the check admits an answer to a request that the planner refuses for its control", given, answer)

    for given in ANSWERED:
        q, r = request(*given), Ramps()
        code = library.fast_plain(ctypes.byref(q), ctypes.byref(r))
        if code or clauses(q, r):
            failed = True
            print("no right answer to", given, code)

    for kind in KINDS:
        long = 0
        refused, wrong = Counter(), Counter()
        for _ in range(count):
            given = fresh(rng, "through" if kind == "restarted" else kind)
            r = Ramps()
            if kind == "restarted":
                if library.fast_plain(ctypes.byref(request(*given)), ctypes.byref(r)):
                    refused["start"] += 1
                    continue
                given = restarted(given, r, rng.uniform(0, r.time))
            q = request(*given)
            code = library.fast_plain(ctypes.byref(q), ctypes.byref(r))
            if code == LONG and too_long(q):
                long += 1
                continue
            if code:
                refused[code] += 1
                continue
            for clause in clauses(q, r):
                wrong[clause] += 1
            if library.fast_judge_plain(ctypes.byref(q), ctypes.byref(r)):
                wrong["not judged alike"] += 1
            if not admits(library, q, r)[r.w - q.current.v < q.target.v - r.w]:
                wrong["not admitted"] += 1
        asked = count - long
        share = sum(refused.values()) / max(asked, 1)
        bad = share > MOST_REFUSED or bool(wrong) or 2 * asked <= count
        failed |= bad
        print(f"{'FAIL' if bad else 'ok':5}{kind:20}{asked} requests of 7000 s or less, {100 * share:.3f} % without an answer, wrong: {dict(wrong)}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
