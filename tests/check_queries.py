"""Cases and an exact checker for rattle/queries (spec/library-and-online-loop.md, "Questions about a planned motion").

    python tests/check_queries.py cases [N] > build/queries.txt
    python tests/check_queries.py check build/queries.txt build/queries.out

The checker takes the fifteen words of a trajectory, spells the seven phases itself as exact fractions, and
compares every answer with the exact motion: the least and the greatest position with the heights of the ends
and of the roots of the velocity (square roots are enclosed to 2^-600 of the discriminant's size, or exact), and
the first time with a count of the roots of position - x (Sturm). Every answer is a word, rounded toward zero.
"""
import math
import random
import struct
import sys
from collections import Counter
from fractions import Fraction as Q

from common import require, rows

NAMES = ("row", "flip", "p0", "v0", "a0", "pf", "vf", "af", "j", "lim", "w0", "w1", "w2", "w3", "w4")
INF = 0x7FF0000000000000
SIGN = 1 << 63
LARGEST = Q(sys.float_info.max)
OVERFLOW = LARGEST + Q(2) ** 970
ERROR, NEVER = "error", "never"


def word(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def number(w):
    return struct.unpack("<d", struct.pack("<Q", w))[0]


def finite(w):
    return w % SIGN < INF


def toward_zero(x):
    """The word of the exact number x rounded toward zero, or None if it rounds to infinity. Never -0."""
    size = abs(x)
    if size >= OVERFLOW:
        return None
    f = sys.float_info.max if size >= LARGEST else float(size)
    if Q(f) > size:
        f = math.nextafter(f, 0.0)
    return word(-f if x < 0 and f else f)


# ---- The motion.

def phases(tr):
    """The phases (length in j·t, the acceleration it sets or None, the sign of its jerk)."""
    x = {name: Q(number(tr[name])) for name in NAMES[2:]}
    down = tr["flip"] == 1
    s = -1 if down else 1
    j, w0, w1, w2, w3, w4 = (x[name] for name in ("j", "w0", "w1", "w2", "w3", "w4"))
    row = tr["row"]
    if row == 0:
        return [(w1, w0, 0)]
    if row == 1:
        return [(j * w0, None, s), (j * w1, None, 0), (j * w2, None, -s)]
    if row == 2:
        return [(w0, s * x["lim"], 0), (w1, Q(0), 0), (w2, -s * x["lim"], 0)]
    if row == 3:
        begin = [(w0 - s * x["a0"], None, s), (w2, None, 0)]
        final = (w1 + s * x["af"], None, s)
        if w4 <= 0:
            return begin + [(w0 + w1, None, -s), (w3, None, 0), final]
        return begin + [(w0, None, -s), (w4, None, 0), (w1, None, -s), (w3, None, 0), final]
    if row == 4:
        return [(j * w0, None, s), (j * w1, None, 0), (j * w0, None, -s), (j * w2, None, 0),
                (j * w3, None, -s), (j * w4, None, 0), (j * w3, None, s)]
    if row == 5:
        return [(w0, s * w2, 0), (w1 - 2 * w0, Q(0), 0), (w0, -s * w2, 0)]
    sign = (w2 > 0) - (w2 < 0)
    return [(j * w0, None, sign), (j * (w1 - 2 * w0), None, 0), (j * w0, None, -sign)]


def wellformed(tr):
    return tr["row"] <= 6 and tr["flip"] <= 1 and all(finite(tr[name]) for name in NAMES[2:])


def legs(tr):
    """The legs (start, end, (c0, c1, c2, c3)) in seconds, with position = c0 + c1 u + c2 u² + c3 u³ at start + u.
    None for words that are not a motion."""
    if not wellformed(tr):
        return None
    j = Q(number(tr["j"]))
    if j <= 0:
        return None
    p, v, a = (Q(number(tr[name])) for name in ("p0", "v0", "a0"))
    out, start = [], Q(0)
    for length, sets, sign in phases(tr):
        if length < 0:
            return None
        if sets is not None:
            a = sets
        u, k = length / j, sign * j
        out.append((start, start + u, (p, v, a / 2, k / 6)))
        p, v, a = p + v * u + a * u * u / 2 + k * u**3 / 6, v + a * u + k * u * u / 2, a + k * u
        start += u
    return out


def at(c, u):
    return c[0] + u * (c[1] + u * (c[2] + u * c[3]))


# ---- The least and the greatest position.

def root(d):
    """Bounds of √d: equal if it is rational."""
    n, m = d.numerator, d.denominator
    x, y = math.isqrt(n), math.isqrt(m)
    if x * x == n and y * y == m:
        return Q(x, y), Q(x, y)
    # √(n/m) = √(n m) / m, with 600 bits more than the integers have
    big = (n * m) << 1200
    r = math.isqrt(big)
    return Q(r, m << 600), Q(r + 1, m << 600)


def cubic_bounds(c, lo, hi):
    """Bounds of the cubic on the narrow interval [lo, hi], from its middle and a bound of its slope."""
    if lo == hi:
        return at(c, lo), at(c, lo)
    middle, half = (lo + hi) / 2, (hi - lo) / 2
    far = max(abs(lo), abs(hi))
    slope = abs(c[1]) + 2 * abs(c[2]) * far + 3 * abs(c[3]) * far * far
    return at(c, middle) - slope * half, at(c, middle) + slope * half


def candidates(motion):
    """Bounds of the height and of the time of every point where the motion can be lowest or highest."""
    for start, end, c in motion:
        length = end - start
        for u in (Q(0), length):
            yield (at(c, u), at(c, u)), (start + u, start + u)
        # The roots of the velocity c1 + 2 c2 u + 3 c3 u².
        if c[3] != 0:
            d = 4 * c[2] * c[2] - 12 * c[3] * c[1]
            if d < 0:
                continue
            low, high = root(d)
            pairs = [((-2 * c[2] + low) / (6 * c[3]), (-2 * c[2] + high) / (6 * c[3])),
                     ((-2 * c[2] - low) / (6 * c[3]), (-2 * c[2] - high) / (6 * c[3]))]
        elif c[2] != 0:
            pairs = [(-c[1] / (2 * c[2]),) * 2]
        else:
            continue
        for pair in pairs:
            lo, hi = min(pair), max(pair)
            if hi < 0 or lo > length:
                continue
            require(0 <= lo and hi <= length or lo == hi, "the bounds of a root are too wide")
            yield cubic_bounds(c, lo, hi), (start + lo, start + hi)


def rounded(bounds):
    """The word of a number within narrow bounds, rounded toward zero."""
    words = {toward_zero(x) for x in bounds}
    require(len(words) == 1, "the bounds are too wide to round")
    return words.pop()


def extremes(motion):
    """The words of the least and the greatest position, each with the words of the times it may have."""
    out = []
    points = list(candidates(motion))
    for sign in (1, -1):
        signed = [((sign * h[0], sign * h[1]) if sign > 0 else (-h[1], -h[0]), t) for h, t in points]
        top = min(high for (_, high), _ in signed)
        lowest = [(h, t) for h, t in signed if h[0] <= top]
        heights = {rounded(tuple(sign * x for x in h)) for h, _ in lowest}
        require(len(heights) == 1, "the bounds of the heights are too wide")
        out.append((heights.pop(), {rounded(t) for _, t in lowest}))
    return out


# ---- The first time at a position.

def trim(p):
    while p and p[-1] == 0:
        p = p[:-1]
    return p


def remainder(p, q):
    p = list(p)
    while len(p) >= len(q):
        f = p[-1] / q[-1]
        shift = len(p) - len(q)
        for i, x in enumerate(q):
            p[shift + i] -= f * x
        p = trim(p[:-1])
    return p


def changes(chain, u):
    signs = []
    for p in chain:
        value = Q(0)
        for x in reversed(p):
            value = value * u + x
        if value != 0:
            signs.append(value > 0)
    return sum(a != b for a, b in zip(signs, signs[1:]))


def touches(c, x, lo, hi):
    """Whether the cubic is at x somewhere on [lo, hi], by Sturm's count."""
    if lo > hi:
        return False
    p = trim([c[0] - x, *c[1:]])
    if not p or at(c, lo) == x or at(c, hi) == x:
        return True
    chain = [p, trim([i * y for i, y in enumerate(p)][1:])]
    while chain[-1]:
        chain.append([-y for y in remainder(chain[-2], chain[-1])])
    chain.pop()
    return changes(chain, lo) != changes(chain, hi)


def meets(motion, x, lo, hi):
    """Whether the motion is at x at some time in [lo, hi]."""
    return any(touches(c, x, max(lo, start) - start, min(hi, end) - start) for start, end, c in motion)


def check_first(tr, motion, x, after, answer):
    end = motion[-1][1]
    if not meets(motion, x, after, end):
        target = tr["row"] in (2, 3, 4, 5) and x == Q(number(tr["pf"])) and after <= end
        wanted = (("at", toward_zero(end)) if toward_zero(end) is not None else (ERROR,)) if target else (NEVER,)
        require(answer == wanted, f"first time: {answer}, not {wanted}")
        return "the end" if target else NEVER
    if answer == (ERROR,):
        require(not before(motion, x, after, OVERFLOW), "refused a time that can be rounded")
        return ERROR
    require(answer[0] == "at", "missed a time")
    w = answer[1]
    require(w < INF, "not a finite time")
    t = Q(number(w))
    following = Q(number(w + 1)) if w + 1 < INF else OVERFLOW
    # The first time s has t <= s < following: none before t, one from t on, and not only at `following`.
    low = max(after, t)
    require(low < following, "a time before `after`")
    require(first_in(motion, x, after, low, following), "not the first time, rounded toward zero")
    return "at"


def first_in(motion, x, after, low, high):
    """Whether the first time s >= after at x has low <= s < high (after <= low)."""
    if after < low and before(motion, x, after, low):
        return False
    return before(motion, x, low, high)


def before(motion, x, lo, hi):
    """Whether the motion is at x at some time in [lo, hi)."""
    for start, end, c in motion:
        a, b = max(lo, start), min(hi, end)
        if a > b or a >= hi:
            continue
        if b < hi:
            if touches(c, x, a - start, b - start):
                return True
            continue
        # b = hi is left out: divide the root there away.
        u = b - start
        p = trim([c[0] - x, *c[1:]])
        if not p:
            return True
        while p and sum(y * u**i for i, y in enumerate(p)) == 0:
            q = [Q(0)] * (len(p) - 1)
            carry = Q(0)
            for i in range(len(p) - 1, 0, -1):
                carry = p[i] + carry * u
                q[i - 1] = carry
            p = trim(q)
        cubic = tuple(p) + (Q(0),) * (4 - len(p))
        if p and touches(cubic, Q(0), a - start, u):
            return True
    return False


# ---- Lines.

def check_line(case, tokens):
    """One result line, after its case ID. Returns what kinds of answers it had."""
    kind, given, position, after = case
    if tokens == ["unplanned"]:
        require(kind == "plan", "words are not planned")
        return ("unplanned", "unplanned")
    require(len(tokens) >= 17, "incomplete answer")
    tr = dict(zip(NAMES, map(int, tokens[:15])))
    require(kind == "plan" or tr == given, "the words of another trajectory")
    rest = tokens[15:]
    if rest[0] == "ok":
        found, rest = tuple(map(int, rest[1:5])), rest[5:]
        require(len(found) == 4, "incomplete extrema")
    else:
        require(rest[0] == ERROR, "malformed extrema")
        found, rest = None, rest[1:]
    require(rest and rest[0] in ("at", NEVER, ERROR) and len(rest) == (2 if rest[0] == "at" else 1), "malformed first time")
    first = ("at", int(rest[1])) if rest[0] == "at" else (rest[0],)

    motion = legs(tr)
    if motion is None:
        require(kind != "plan", "a planned trajectory is not a motion")
        require(found is None and first == (ERROR,), "answered for words that are not a motion")
        return ("no motion", "no motion")
    (least, least_at), (greatest, greatest_at) = extremes(motion)
    if found is None:
        require(None in {least, greatest} | least_at | greatest_at, "refused extrema that can be rounded")
        extrema = ERROR
    else:
        require(found[0] == least, f"least position {number(found[0])!r}, not {least and number(least)!r}")
        require(found[1] in least_at, f"the least position is not at {number(found[1])!r}")
        require(found[2] == greatest, f"greatest position {number(found[2])!r}, not {greatest and number(greatest)!r}")
        require(found[3] in greatest_at, f"the greatest position is not at {number(found[3])!r}")
        extrema = "ok"
    if not finite(position) or not finite(after) or number(after) < 0:
        require(first == (ERROR,), "answered a position or a time that is not a number")
        return (extrema, "bad question")
    return (extrema, check_first(tr, motion, Q(number(position)), Q(number(after)), first))


# ---- Cases.

def forged(rng):
    """Words of small round numbers, so that heights and times are often exact and often meet."""
    row = rng.randrange(7)
    small = lambda lo, hi: rng.randrange(lo * 8, hi * 8 + 1) / 8
    x = dict(zip(NAMES, (row, rng.randrange(2))))
    for name in ("p0", "v0", "a0", "pf", "vf", "af", "lim"):
        x[name] = small(-3, 3)
    x["j"] = rng.choice((1.0, 0.5, 2.0, 6.0, 0.1)) if row in (1, 3, 4, 6) else 1.0
    for name in ("w0", "w1", "w2", "w3", "w4"):
        x[name] = rng.choice((0.0, 1.0, small(0, 3), small(0, 3), rng.uniform(0, 3)))
    if row == 0:
        x["w0"] = small(-3, 3)
    if row in (5, 6):
        x["w1"] = 2 * x["w0"] + small(0, 2)
        x["w2"] = small(-3, 3)
    if row == 3:
        s = -1 if x["flip"] else 1
        x["w0"] = max(x["w0"], s * x["a0"])
        x["w1"] = max(x["w1"], -s * x["af"])
    return {name: value if name in ("row", "flip") else word(value) for name, value in x.items()}


def question(rng, tr):
    """A position and a time: a height the motion has at an end or a turn, near it, or any; from the start or later."""
    motion = legs(tr)
    if motion is None:
        return 0.0, 0.0
    points = list(candidates(motion))
    heights = [number(toward_zero(h[0]) or 0) for h, _ in points]
    moments = [number(toward_zero(t[0]) or 0) for _, t in points]
    x = rng.choice(heights)
    x = rng.choice((x, x, x, math.nextafter(x, math.inf), math.nextafter(x, -math.inf), number(tr["pf"]),
                    rng.uniform(min(heights), max(heights)), max(heights) + 1.0, 0.0))
    t = rng.choice(moments)
    after = rng.choice((0.0, 0.0, 0.0, t, t, math.nextafter(t, math.inf), math.nextafter(t, 0.0),
                        rng.uniform(0, max(moments)), max(moments) + 1.0))
    return x, after


def cases(n=3000, seed=1):
    """(kind, words or plan arguments, position, after) for fixed edges, planned motions and forged words."""
    rng = random.Random(seed)
    zero = dict.fromkeys(NAMES, 0)

    def make(**values):
        return {**zero, **{k: v if k in ("row", "flip") else word(v) for k, v in values.items()}}

    hump = make(row=0, v0=1.0, j=1.0, w0=-1.0, w1=2.0)            # up to 1/2 at 1 and back to 0 at 2
    dive = make(row=1, a0=-1.0, v0=0.5, p0=0.0, j=1.0, w0=3.0)    # a double root of the velocity at 1
    cubic = make(row=1, v0=-1.0, j=2.0, w0=3.0)                   # an irrational time and height
    rest = make(row=4, j=1.0, pf=2.0, w0=1.0, w3=1.0)             # rest to rest over 2, exactly
    short = make(row=4, j=1.0, pf=2.0 + 2**-40, w0=1.0, w3=1.0)   # ends just before its target
    still = make(row=0, p0=3.0, j=1.0)                            # takes no time
    waits = make(row=0, p0=3.0, j=1.0, w1=5.0)                    # stays where it is
    flies = make(row=0, p0=1.7e308, v0=1e308, j=1.0, w1=1.0)      # past the largest number
    ages = make(row=0, v0=1e-300, j=1e-300, w1=1e300)             # ends after the largest time
    fixed = [
        (hump, 0.5, 0.0), (hump, 0.5, 1.0), (hump, 0.5, math.nextafter(1.0, 2.0)), (hump, 0.0, 0.0),
        (hump, 0.0, 5e-324), (hump, 0.0, 2.0), (hump, 0.0, math.nextafter(2.0, 3.0)), (hump, 0.375, 0.0),
        (hump, 0.375, 1.0), (hump, math.nextafter(0.5, 1.0), 0.0), (hump, math.nextafter(0.5, 0.0), 0.0),
        (hump, -5e-324, 0.0), (hump, -0.0, -0.0), (hump, 0.0, -1.0), (hump, math.nan, 0.0), (hump, math.inf, 0.0),
        (hump, 0.0, math.inf), (hump, 0.0, math.nan),
        (dive, number(toward_zero(Q(1, 6))), 0.0), (dive, 0.25, 0.0), (dive, 0.0, 0.0),
        (cubic, 0.0, 0.0), (cubic, 0.0, 1e-9), (cubic, -2 / 3, 0.0), (cubic, -0.7, 0.0),
        (rest, 2.0, 0.0), (rest, 2.0, 4.0), (rest, 2.0, math.nextafter(4.0, 5.0)), (rest, 1.0, 0.0), (rest, 0.0, 0.0),
        (short, 2.0 + 2**-40, 0.0), (short, 2.0 + 2**-40, 4.0), (short, 2.0 + 2**-40, 4.5), (short, 2.0, 0.0),
        (still, 3.0, 0.0), (still, 3.0, 5e-324), (still, 2.0, 0.0), (still, 0.0, 0.0),
        (waits, 3.0, 0.0), (waits, 3.0, 2.5), (waits, 3.0, 5.0), (waits, 3.0, 6.0),
        (flies, 1.75e308, 0.0), (flies, 1.7e308, 0.0), (ages, 0.0, 0.0), (ages, 1.0, 0.0),
    ]
    out = [("words", tr, word(x), word(t)) for tr, x, t in fixed]
    for name in NAMES[2:]:
        for bad in (INF, INF | SIGN, INF | 1, 2 * SIGN - 1):
            out.append(("words", {**rest, name: bad}, word(1.0), word(0.0)))
    for changed in ({"row": 7}, {"row": 2**32 - 1}, {"flip": 2}, {"j": word(0.0)}, {"j": word(-1.0)}, {"w0": word(-1.0)},
                    {"w4": word(-5e-324)}, {"w4": word(-0.0)}):
        out.append(("words", {**rest, **changed}, word(1.0), word(0.0)))
    for index in range(n):
        if index % 3 == 0:
            v, a, j = (10.0 ** rng.uniform(-1, hi) for hi in (1.3, 1.7, 2.7))
            control = rng.choice(("position", "position", "velocity"))
            p0, d = rng.uniform(-5, 5), rng.choice((-1, 1)) * 10.0 ** rng.uniform(-3, 2)
            v0, vf = rng.uniform(-v, v) * 0.8, rng.uniform(-v, v) * 0.8
            style = rng.randrange(4)
            a0 = af = 0.0
            if style == 0:
                v0 = vf = 0.0
            elif style == 1:
                j = math.inf
            elif style == 2:
                a0, af = rng.uniform(-a, a) * 0.3, rng.uniform(-a, a) * 0.3
            position = p0 + d * rng.choice((0.0, 0.5, 1.0, 1.0, 1.0, 1.01, -0.01, rng.uniform(-0.5, 1.5)))
            after = rng.choice((0.0, 0.0, 0.0, rng.uniform(0, 1), abs(d) / v))
            out.append(("plan", (control, p0, v0, a0, p0 + d, vf, af, v, a, j), position, after))
        else:
            tr = forged(rng)
            x, after = question(rng, tr)
            out.append(("words", tr, word(x), word(after)))
    return out


def write_cases(items, stream):
    for index, (kind, given, position, after) in enumerate(items):
        if kind == "words":
            fields = [given[name] for name in NAMES] + [position, after]
        else:
            fields = [given[0], *map(repr, given[1:]), repr(position), repr(after)]
        stream.write(" ".join(map(str, [f"q{index}", kind, *fields])) + "\n")


def read_cases(path):
    out = {}
    for _, (case_id, kind, *fields) in rows(path, skip_input_comments=True):
        require(case_id not in out, "repeated case")
        if kind == "words":
            require(len(fields) == 17, "bad case")
            values = list(map(int, fields))
            out[case_id] = (kind, dict(zip(NAMES, values)), values[15], values[16])
        else:
            require(kind == "plan" and len(fields) == 12, "bad case")
            values = list(map(float, fields[1:]))
            out[case_id] = (kind, (fields[0], *values[:9]), word(values[9]), word(values[10]))
    require(bool(out), f"{path}: no cases")
    return out


def check(case_path, result_path):
    expected = read_cases(case_path)
    tally, failures, seen = Counter(), [], set()
    for _, (case_id, *tokens) in rows(result_path):
        try:
            require(case_id in expected and case_id not in seen, "unknown or repeated case")
            seen.add(case_id)
            for name, kind in zip(("extrema", "first time"), check_line(expected[case_id], tokens)):
                tally[name, kind] += 1
        except (ValueError, OverflowError) as error:
            failures.append(f"{case_id}: {error}")
    failures += [f"{case_id}: no result" for case_id in expected.keys() - seen]
    for (name, kind), count in sorted(tally.items()):
        print(f"{name:11} {kind:13} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return not failures


if __name__ == "__main__":
    if sys.argv[1:2] == ["cases"]:
        write_cases(cases(*map(int, sys.argv[2:3])), sys.stdout)
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
