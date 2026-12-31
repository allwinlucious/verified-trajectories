"""Checks one joint without a jerk limit of the fast planner, against its contract in exact numbers.

    python3 tests/checks/check_fast_plain.py build/fast_any_shared [REQUESTS] [SEED]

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
    # This one asks for a speed that is a quarter of a unit below the limit, between ends just below it.
    (0.0, 1.3814887864912146, 0.00011311094642991467, 1.3818475766942515, 1.3824095054038119, 18.115350345064538),
)
CASES = Path(__file__).with_name("fast_plain_wrong.txt")
FEWEST = 56  # kept wrong answers, and none broke the clause "keeps"


class State(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("p", "v", "a")]


class Limits(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("v_max", "a_max", "j_max", "v_min", "a_min", "tolerance")]


class Request(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits)]


class Ramps(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("time", "w", "t1", "t2", "t3")]


def request(p0, v0, pf, vf, v, a, down=0.0, fall=0.0):
    """The last two are the limits of the speed and the acceleration down, 0 for those up."""
    return Request(0, State(p0, v0, 0.0), State(pf, vf, 0.0), Limits(v, a, float("inf"), -down, -fall))


def asked(q):
    """The way, the speeds at its ends, and the limits that count for its start: of the speed and the acceleration, each up and down."""
    u, w, limits = F(q.current.v), F(q.target.v), q.limits
    speeds = max(F(limits.v_max), u), max(F(-limits.v_min or limits.v_max), -u)
    return F(q.target.p) - F(q.current.p), u, w, speeds, (F(limits.a_max), F(-limits.a_min or limits.a_max))


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def root(a, b, c, sign):
    """A time t with a t^2 + b t = c."""
    square = b * b + 4 * a * c
    return None if square < 0 else (-decimal(b) + sign * decimal(square).sqrt()) / decimal(2 * a)


def soonest(d, u, w, speeds, rates, share):
    """The least time of a motion that ends within the share of the errors: `Plain-Within` with the table. The speed and the way may be off by the
    first and by the second of `rooms` for each second."""
    most = max(abs(u), abs(w))
    rooms = share * 4 * UNIT * most, share * min(16 * most, 8 * max(speeds)) * UNIT
    s = 1 if w >= u else -1
    (top, _), (a, _) = (speeds, rates) if s == 1 else (speeds[::-1], rates[::-1])
    # A single ramp comes first. It may end before the target's speed or behind it.
    first = max(abs(w - u) - rooms[0], F(0)) / a
    beside = d - first * u - s * a * first**2 / 2
    if abs(beside) <= rooms[1] * first:
        return decimal(first)
    up = 1 if beside > 0 else -1
    ramps = []
    for s in {s, up}:
        # Between two speeds that differ by less than the errors it may go either way.
        (top, _), (a, _) = (speeds, rates) if s == 1 else (speeds[::-1], rates[::-1])
        last = min(s * (w - u) + rooms[0], top - s * u) / a
        found = [root(F(s, 2) * a, u + up * rooms[1], d, sign) for sign in (1, -1)]
        ramps += [x for x in found if x is not None and decimal(first) <= x <= decimal(last)]
    # Then one over a peak or a dip, to the nearest corner of the errors.
    (top, _), (a, b) = (speeds, rates) if up == 1 else (speeds[::-1], rates[::-1])
    start, end, way = up * u, min(up * w + rooms[0], top), up * d
    half = (1 / a + 1 / b) / 2
    peak = root(half, 2 * half * rooms[1], way + start**2 / (2 * a) + end**2 / (2 * b) + rooms[1] * (start / a + end / b), 1)
    if peak is not None and peak >= decimal(max(start, end)):
        if peak > decimal(top):
            ramps.append(decimal((way + (top - start) ** 2 / (2 * a) + (top - end) ** 2 / (2 * b)) / (top + rooms[1])))
        else:
            ramps.append((peak - decimal(start)) / decimal(a) + (peak - decimal(end)) / decimal(b))
    return min(ramps)


def later(time):
    """By how much an answer may be later than another motion."""
    return time * (1 + decimal(F(1, 2**38))) + decimal(F(1, 2**40))


def upwards(q, r):
    """1 if the first ramp goes up, else -1: a ramp of no time may be taken for either, so the one that ends nearer to the target's speed."""
    w, u, vf = F(r.w), F(q.current.v), F(q.target.v)
    rise, fall = asked(q)[4]
    if (q.limits.v_min, q.limits.a_min) == (0.0, 0.0):
        return 1 if w - u >= vf - w else -1
    return min((1, -1), key=lambda s: abs(u + s * (F(r.t1) * (rise if s == 1 else fall) - F(r.t3) * (fall if s == 1 else rise)) - vf)
               + abs(u + s * F(r.t1) * (rise if s == 1 else fall) - w))


def clauses(q, r, s=None):
    """The clauses of the contract that the answer r to the request q breaks, with its first ramp up if s is 1 and down if it is -1."""
    numbers = [getattr(r, n) for n, _ in Ramps._fields_]
    if not all(abs(x) < float("inf") for x in numbers):
        return {"keeps"}
    time, w, t1, t2, t3 = map(F, numbers)
    d, u, vf, speeds, rates = asked(q)
    s = s or upwards(q, r)
    a, b = rates if s == 1 else rates[::-1]
    peak = u + s * a * t1
    end = peak - s * b * t3
    way = (u + peak) / 2 * t1 + peak * t2 + (peak + end) / 2 * t3
    total, most = t1 + t2 + t3, max(abs(u), abs(vf), abs(peak))
    broken = set()
    if min(t1, t2, t3) < 0 or total > 7000 or not -speeds[1] <= w <= speeds[0] or any(not -(1 + 4 * UNIT) * speeds[1] <= x <= (1 + 4 * UNIT) * speeds[0] for x in (peak, end)):
        broken.add("keeps")
    if max(abs(w - peak), abs(end - vf)) > 4 * UNIT * most:
        broken.add("joins")
    if abs(way - d) > min(8 * max(speeds), 16 * most) * UNIT * total:
        broken.add("lands")
    if abs(total - time) > 2 * UNIT * time or decimal(time) > later(soonest(d, u, vf, speeds, rates, F(3, 4))):
        broken.add("lasts")
    return broken


def too_long(q):
    """Whether no motion that ends within three quarters of the errors takes 7000 s or less."""
    return soonest(*asked(q), F(3, 4)) > 7000


def admits(library, q, r):
    """What the proved check says, for the first ramp up and down."""
    check = library.fast_check_plain if (q.limits.v_min, q.limits.a_min) == (0.0, 0.0) else library.fast_check_sided
    return [check(ctypes.byref(q), down, ctypes.byref(r)) == 1 for down in (0, 1)]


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
    if kind == "up to the limit":
        # The speed between the ramps is the limit, but for a few units.
        side = rng.choice((-1, 1))
        v0, vf = (side * v * (1 - 10 ** rng.uniform(-6, 0)) for _ in range(2))
        square = F(v) ** 2 * (1 + F(rng.uniform(-3, 3)) * UNIT)
        p0, pf = 0.0, side * float((square - (F(v0) ** 2 + F(vf) ** 2) / 2) / F(a))
    return p0, v0, pf, vf, v, a


def changed(rng, r):
    """The answer with one or two of its numbers off by a little: by some units, or by up to a 2^-36th for a time that is only too long."""
    numbers = {n: getattr(r, n) for n, _ in Ramps._fields_}
    for n in rng.sample(list(numbers), rng.choice((1, 2))):
        numbers[n] *= 1 + rng.choice((-1, 1)) * 2.0 ** rng.uniform(-53, -36)
    if rng.random() < .3:
        numbers["time"] = numbers["t1"] + numbers["t2"] + numbers["t3"]
    return Ramps(**numbers)


def sided(rng, given):
    """The same request with limits of their own down: a little or far from those up, or for one of the two alone."""
    p0, v0, pf, vf, v, a = given
    far = rng.choice((.01, .3, 1.0))
    down, fall = (x * 10 ** rng.uniform(-far, far) if rng.random() < .8 else x for x in (v, a))
    v0, vf = (max(x, -down) if x > -v or rng.random() < .5 else -down for x in (v0, vf))
    if rng.random() < .1:
        # Next to the end of the one ramp, by a few times the errors.
        ramp = abs(F(vf) - F(v0)) / F(a if vf >= v0 else fall)
        row = min(16 * max(abs(v0), abs(vf)), 8 * max(v, down)) * UNIT
        p0, pf = 0.0, float(ramp * ((F(v0) + F(vf)) / 2 + F(rng.uniform(-3, 3)) * F(row)))
    return p0, v0, pf, vf, v, a, down, fall


def restarted(given, r, t):
    """The request from the state at the time t of its answer."""
    p0, v0, pf, vf, v, a = given[:6]
    down, fall = given[6:] or (v, a)
    s = upwards(request(*given), r)
    a, b = (a, fall) if s == 1 else (fall, a)
    x = min(t, r.t1)
    p, u = p0 + v0 * x + s * a * x * x / 2, v0 + s * a * x
    x = min(max(t - r.t1, 0.0), r.t2)
    p += u * x
    x = max(t - r.t1 - r.t2, 0.0)
    return p + u * x - s * b * x * x / 2, max(-down, min(v, u - s * b * x)), *given[2:]


KINDS = ("through", "to rest", "from rest to rest", "short", "tiny way", "at the limits", "wide limits", "next to a tie", "beside the target", "restarted", "up to the limit")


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

    for kind in [*KINDS, *(f"{kind}, sided" for kind in KINDS)]:
        kind, apart = kind.removesuffix(", sided"), kind.endswith(", sided")
        long = 0
        refused, wrong = Counter(), Counter()
        for _ in range(count):
            given = fresh(rng, "through" if kind == "restarted" else kind)
            if apart:
                given = sided(rng, given)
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
            if not apart and library.fast_judge_plain(ctypes.byref(q), ctypes.byref(r)):
                wrong["not judged alike"] += 1
            if not admits(library, q, r)[upwards(q, r) < 0]:
                wrong["not admitted"] += 1
            if apart:
                other = changed(rng, r)
                if any(yes and clauses(q, other, s) for s, yes in zip((1, -1), admits(library, q, other))):
                    wrong["a wrong one admitted"] += 1
            elif len(given) == 6:
                own = Ramps()
                library.fast_plain(ctypes.byref(request(*given, *given[4:])), ctypes.byref(own))
                if bytes(own) != bytes(r):
                    wrong["other bits for equal limits"] += 1
        share = sum(refused.values()) / max(count - long, 1)
        bad = share > MOST_REFUSED or bool(wrong) or 2 * (count - long) <= count
        failed |= bad
        print(f"{'FAIL' if bad else 'ok':5}{kind + (', sided' if apart else ''):27}{count - long} requests of 7000 s or less, {100 * share:.3f} % without an answer, wrong: {dict(wrong)}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
