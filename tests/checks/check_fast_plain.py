"""Checks one joint without a jerk limit of the fast planner, against its contract in exact numbers.

    python3 tests/checks/check_fast_plain.py bazel-bin/fast/fast_shared [REQUESTS] [SEED]

The proof says that the check admits no wrong answer; `clauses` below reads the same contract
(rattle/fast/specs/PlainClause.antt) in fractions. No proof says that it admits the right ones: a check that always says no
keeps the contract. So at most `MOST_REFUSED` of the requests of each kind may go without an answer, but for those whose least time is over 7000 s,
and the check itself has to say yes to every answer. Every wrong answer that
was ever given is in fast_plain_wrong.txt with the clause that it breaks, and has to be refused by that clause.
"""
import ctypes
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
CASES = Path(__file__).with_name("fast_plain_wrong.txt")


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


def least_times(d, u, w, v, a):
    """The time of the one ramp, which no motion to the speed w beats, and that of the fastest motion to the target."""
    ramp = abs(w - u) / a
    end = abs(w - u) * (w + u) / (2 * a)
    if d == end:
        return decimal(ramp), decimal(ramp)
    s = 1 if d > end else -1
    square = (u * u + w * w) / 2 + s * a * d
    peaks = decimal(square / v + v) if square >= v * v else 2 * decimal(square).sqrt()
    return decimal(ramp), (peaks - decimal(s * (u + w))) / decimal(a)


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
    near = [all(abs(decimal(t) - least) <= decimal(2 * UNIT) * least for t in (total, time))
            for least in least_times(d, u, vf, v, a)]
    if abs(total - time) > 2 * UNIT * time or not any(near):
        broken.add("lasts")
    return broken


def too_long(q):
    """Whether no motion to the target takes 7000 s or less."""
    u, vf = F(q.current.v), F(q.target.v)
    d, v = F(q.target.p) - F(q.current.p), max(F(q.limits.v_max), abs(u))
    return least_times(d, u, vf, v, F(q.limits.a_max))[1] > 7000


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


KINDS = ("through", "to rest", "from rest to rest", "short", "tiny way", "at the limits", "wide limits", "restarted")


def read_cases():
    for line in CASES.read_text().splitlines():
        if line and not line.startswith("#"):
            clause, *numbers = line.split()
            numbers = [float(x) for x in numbers]
            yield clause, numbers[:6], numbers[6:]


def main():
    library = ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
    count, seed = [int(x) for x in sys.argv[2:4]] + [20000, 1][len(sys.argv) - 2:]
    rng = random.Random(seed)
    failed = False

    for clause, given, answer in read_cases():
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
