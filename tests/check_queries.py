"""Cases and an exact checker for rattle/queries (spec/library-and-online-loop.md, "Questions about a planned motion").

    python tests/check_queries.py cases [N] > build/queries.txt
    python tests/check_queries.py library build/queries.txt > build/queries_library.out
    python tests/check_queries.py check build/queries.txt build/queries.out

`library` answers the cases through python/motion, that is, through the shared library MOTION_LIBRARY, in the format of
queries_cli.

The checker takes the fifteen words of a trajectory and spells the seven phases itself as exact fractions. Where
the motion turns, its time and height are numbers A + B √d with fractions A, B and d, and every comparison of two
of them is decided exactly from squares, so nothing here is an approximation. The least position has to be the
exact one rounded down, the greatest rounded up, and each time the first one, rounded down. The first time at a
position is found with a count of the roots of position - x (Sturm). Words that `plan` made have to belong to the
input, and `plan` may refuse an input only where its own rules say so.

`plan` is the library's: a start outside the limits first gets back within them (spec/start-outside.md). The fifteen words are
then those of the main part, which has to be a planned motion from a state within the limits as given, and both questions have to
answer `error`. The way back itself is checked by tests/check_outside.py.
"""
import math
import random
import struct
import sys
from fractions import Fraction as Q
from pathlib import Path

import common
import rowcheck
from common import require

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


# ---- Exact numbers A + B √d, as (A, B, d) with d >= 0.

def sign(x):
    return (x > 0) - (x < 0)


def exact(x):
    return Q(x), Q(0), Q(0)


def sign_of(z):
    """The sign of A + B √d."""
    a, b = sign(z[0]), sign(z[1]) * sign(z[2])
    return a or b if a * b >= 0 else a * sign(z[0] ** 2 - z[1] ** 2 * z[2])


def compare(y, z):
    """The sign of y - z."""
    # S = (A - A') + B √d against B' √d'
    left, right = (y[0] - z[0], y[1], y[2]), sign(z[1]) * sign(z[2])
    s = sign_of(left)
    if s != right or s == 0:
        return s if s else -right
    # Of one sign: the squares decide. S² is in Q(√d) too.
    a, b, d = left
    return s * sign_of((a * a + b * b * d - z[1] ** 2 * z[2], 2 * a * b, d))


def negated(z):
    return -z[0], -z[1], z[2]


def guess(z):
    """The word of a binary64 number near z >= 0, usually the last one below it."""
    a, b, d = z
    if b:
        # √d with 200 bits
        shift = max(0, 200 - (d.numerator.bit_length() - d.denominator.bit_length())) // 2
        a += b * Q(math.isqrt((d.numerator << 2 * shift) // d.denominator), 1 << shift)
    if a <= 0:
        return 0
    return word(sys.float_info.max if a >= LARGEST else float(a))


def floor(z):
    """The last finite word whose number is at most z >= 0."""
    fits = lambda w: w < INF and sign_of((z[0] - Q(number(w)), z[1], z[2])) >= 0
    near = guess(z)
    for w in (near, near - 1, near + 1):
        if w >= 0 and fits(w) and not fits(w + 1):
            return w
    low, high = 0, INF
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def opposite(w):
    return w and w ^ SIGN


def down(z):
    """The word of z rounded down: -∞ below the finite numbers, the largest one above them. Never -0."""
    if sign_of(z) >= 0:
        return floor(z)
    size = negated(z)
    w = floor(size)
    return SIGN + (w if compare(size, exact(Q(number(w)))) == 0 else w + 1)


def up(z):
    return opposite(down(negated(z)))


def moment(z):
    """The word of the time z >= 0 rounded down, or None if it is too large."""
    return None if compare(z, exact(OVERFLOW)) >= 0 else floor(z)


# ---- The motion.

def phases(tr):
    """The phases (length in j·t, the acceleration it sets or None, the sign of its jerk)."""
    x = {name: Q(number(tr[name])) for name in NAMES[2:]}
    s = -1 if tr["flip"] == 1 else 1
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
    s = sign(w2)
    return [(j * w0, None, s), (j * (w1 - 2 * w0), None, 0), (j * w0, None, -s)]


def wellformed(tr):
    return tr["row"] in range(7) and tr["flip"] in (0, 1) and all(finite(tr[name]) for name in NAMES[2:])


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
    for length, sets, jerk in phases(tr):
        if length < 0:
            return None
        if sets is not None:
            a = sets
        u, k = length / j, jerk * j
        out.append((start, start + u, (p, v, a / 2, k / 6)))
        p, v, a = p + v * u + a * u * u / 2 + k * u**3 / 6, v + a * u + k * u * u / 2, a + k * u
        start += u
    return out


def at(c, u):
    return c[0] + u * (c[1] + u * (c[2] + u * c[3]))


# ---- The least and the greatest position.

def candidates(motion):
    """The height and the time of every point where the motion can be lowest or highest."""
    for start, end, (c0, c1, c2, c3) in motion:
        length = end - start
        for u in (Q(0), length):
            yield exact(at((c0, c1, c2, c3), u)), exact(start + u)
        # The roots of the velocity c1 + 2 c2 u + 3 c3 u².
        if c3 != 0:
            d = c2 * c2 - 3 * c3 * c1
            if d <= 0:
                continue  # it does not change its sign
            # There the height is c0 - c1 c2 / (9 c3) - 2 d u / (9 c3).
            slope = -2 * d / (9 * c3)
            for s in (1, -1):
                u = -c2 / (3 * c3), Q(s) / (3 * c3), d
                if sign_of(u) >= 0 and compare(u, exact(length)) <= 0:
                    yield (c0 - c1 * c2 / (9 * c3) + slope * u[0], slope * u[1], d), (start + u[0], u[1], d)
        elif c2 != 0 and 0 <= -c1 / (2 * c2) <= length:
            u = -c1 / (2 * c2)
            yield exact(at((c0, c1, c2, c3), u)), exact(start + u)


def lowest(points):
    """The lowest of the points, and of several the first."""
    best = None
    for h, t in points:
        order = -1 if best is None else compare(h, best[0]) or compare(t, best[1])
        if order < 0:
            best = h, t
    return best


def extremes(motion):
    """The words of the least position, of the first time there, of the greatest and of the first time there."""
    points = list(candidates(motion))
    least, soon = lowest(points)
    greatest, late = lowest([(negated(h), t) for h, t in points])
    return down(least), moment(soon), up(negated(greatest)), moment(late)


# ---- The target.

def peak(motion):
    """The greatest speed: at an end of a leg, or where its acceleration is zero."""
    speeds = [Q(0)]
    for start, end, (_, c1, c2, c3) in motion:
        places = [Q(0), end - start]
        if c3 != 0 and 0 <= -c2 / (3 * c3) <= end - start:
            places.append(-c2 / (3 * c3))
        speeds += [abs(c1 + u * (2 * c2 + u * 3 * c3)) for u in places]
    return max(speeds)


def ending(motion):
    """The time, the position, the velocity and the acceleration at the end."""
    start, end, c = motion[-1]
    u = end - start
    return end, at(c, u), c[1] + u * (2 * c[2] + u * 3 * c[3]), 2 * c[2] + 6 * c[3] * u


def resting(tr):
    """Whether the row is one of position control from rest to rest."""
    return tr["row"] == 5 or tr["row"] == 4 and all(tr[name] % SIGN == 0 for name in ("v0", "a0", "vf", "af"))


def gliding(tr):
    """Whether the motion has one speed from its start to its end: the speed jumps, or a zero limit lets the joint only go on."""
    return tr["row"] == 2 and tr["j"] == word(1.0) and tr["lim"] % SIGN == 0


def near(tr, motion):
    """Whether the phases end as near to the target position as their solver promises: from rest to rest by the distance, at one
    speed by the rounding of the time, and otherwise by the motion's own speed."""
    end, p, _, _ = ending(motion)
    pf = Q(number(tr["pf"]))
    if resting(tr):
        return abs(p - pf) <= Q(25, 2**53) * abs(pf - Q(number(tr["p0"]))) + (Q(1, 2**1034) if end > 0 else 0)
    if gliding(tr):
        return abs(p - pf) <= abs(Q(number(tr["v0"]))) * (end / 2**50 + Q(1, 2**1000))
    return abs(p - pf) <= {2: Q(4, 2**52), 3: Q(1, 2**43), 4: Q(8, 2**52)}[tr["row"]] * peak(motion) * end


def arrived(given, tr, motion, move):
    """Whether the phases end within the bound that `motion::plan` publishes for the row, from the start plus the
    displacement `move` that counts."""
    control, p0, v0, a0, pf, vf, af, v, a, j = given
    end, p, _, _ = ending(motion)
    miss = abs(p - Q(p0) - move)
    row = tr["row"]
    if row == 5:
        return miss == 0 or miss < Q(12, 2**53) * abs(Q(pf) - Q(p0))
    if row == 4 and tr["v0"] % SIGN == 0 == tr["vf"] % SIGN:
        return miss <= Q(8, 2**53) * abs(Q(pf) - Q(p0))
    if row == 4:
        slow = max(peak(motion), abs(Q(vf)))
        return miss <= Q(8, 2**52) * slow * end + Q(1, 2**1000)
    if row == 2:
        slow = max(peak(motion), abs(Q(vf)))
        return miss <= Q(8, 2**52) * slow * end + Q(8, 2**1074) * (slow + Q(a) * (end + 1))
    # row 3
    u = Q(1) / Q(j)
    w0, w1, w2, w3 = (Q(number(tr[name])) for name in ("w0", "w1", "w2", "w3"))
    pace = abs(Q(v0)) + abs(Q(vf)) + u * (
        Q(a0) ** 2 + Q(af) ** 2 + w0 * (w0 + w2) + w1 * (w1 + w3) + 2 * Q(1, 2**1022) ** 2)
    return miss <= Q(1, 2**43) * pace * (end + Q(1, 2**1022) * u)


def direct_end(given, row, tr=None, motion=None):
    """The displacement of the direct motion, or in row 3 of the one that ends a pause, a binary64 number, where the least time jumps and it may count instead of the
    one asked for (`Counts` in rattle/motion/specs/Lib.antt), or None. The target lies past the direct motion's end in the
    direction `way`, a rounding error of the two ends and a small part of the move away at most. In row 3 several such motions can end there:
    the one that this trajectory arrives at, if one is given."""
    _, p0, v0, a0, pf, vf, af, v, a, j = given
    move, b, c = Q(pf) - Q(p0), Q(v0), Q(vf)
    if move == 0:
        return None
    if row == 3:
        state = b, Q(a0), c, Q(af), Q(v), max(Q(a), abs(Q(a0))), Q(j)
        room = common.nearby_room(move, abs(Q(p0)) + abs(Q(pf)))
        ends = [e for e, _ in common.pjgeneral_beside((move, *state), room)]
        return next((e for e in ends if tr is None or arrived(given, tr, motion, e)), None)
    elif row in (2, 4):
        side = ((lambda e: common.ramp_side(e, b, c, Q(a))) if row == 2 else
                (lambda e: common.direct_side(e, min(b, c), max(b, c), a, j)))
        way = -sign(b) if sign(b) == sign(c) == -side(move) else 0
        beyond = lambda e: side(e) == way
    else:
        return None
    found = common.beside_direct(move, way, beyond) if way else None
    size = abs(Q(p0)) + abs(Q(pf))
    return found[0] if found and abs(found[0] - move) <= common.nearby_room(move, size) else None


# ---- What `plan` may refuse, and which words it answers with.

def ceiling(x):
    """The first binary64 number that is at least x >= 0."""
    return number(opposite(down(exact(-x))))


def is_number(x):
    """Whether the fraction x is a binary64 number."""
    try:
        return Q(float(x)) == x
    except OverflowError:
        return False


def solver(given):
    """The row that `plan` uses for the input, and the error that the spec of its solver asks for, or None."""
    control, p0, v0, a0, pf, vf, af, v, a, j = given
    unlimited = j == math.inf
    limits = ((v,) if control == "position" else ()) + (a,) + (() if unlimited else (j,))
    read = (p0, v0, vf, af) + ((pf,) if control == "position" else ()) + (() if unlimited else (a0,))
    if control == "velocity":
        row = 0 if unlimited else 1 if a0 or af else 6
    else:
        # The solvers for special states take the move as one binary64 number.
        single = all(map(math.isfinite, (p0, pf))) and is_number(Q(pf) - Q(p0))
        if unlimited:
            # `plan` sends a rest-to-rest move below 2^-74 to position_state, whose time is nearer to the least one.
            moving = single and (Q(pf) == Q(p0) or abs(Q(pf) - Q(p0)) >= Q(1, 2**74))
            row = 5 if v0 == vf == af == 0 and moving else 2
        else:
            row = 4 if a0 == af == 0 and single else 3
    if not all(map(math.isfinite, read)) or not all(
            math.isfinite(x) and common.L_LO <= Q(x) < common.WIDE_L_HI for x in limits):
        return row, common.INVALID
    if unlimited and af != 0:
        return row, common.INVALID
    # A state past a limit by at most 10⁻¹² of it raises the limit.
    raised = lambda x, limit: abs(x) if limit < abs(x) and Q(abs(x)) <= Q(limit) * (1 + common.LIMIT_TOL) else limit
    acceleration, speed = raised(a0, a), raised(v0, v)
    if control == "velocity":
        if row == 0:
            return row, common.velocity_error("fastest", v0, vf, a, -a, 0.0)
        if row == 6:
            return row, common.scurve_error((v0, vf, a, j, 0.0))
        return row, common.INVALID if abs(af) > a else common.velocity_state_error((v0, a0, vf, af, acceleration, j))
    if abs(vf) > v:
        return row, common.INVALID
    d = Q(pf) - Q(p0)
    if unlimited:
        return row, common.position_state_error((d, v0, vf, speed, a))
    if abs(af) > a:
        return row, common.INVALID
    if row == 4:
        case = d, v0, vf, speed, a, j
        over = (v0 or vf) and common.position_jerk_state_may_round_over(case)
        return row, common.position_jerk_state_error(case) or (common.TOO_LONG if over else None)
    settled = abs(Q(v0) + Q(a0) * abs(Q(a0)) / (2 * Q(j)))
    if Q(speed) < settled <= Q(v) * (1 + common.LIMIT_TOL):
        speed = ceiling(settled)
    case = d, v0, a0, vf, af, speed, acceleration, j
    error = common.position_jerk_general_error(case)
    if error is None and common.pjgeneral_bounds(tuple(map(Q, case)))[1] > 7000 - Q(1, 10**20):
        error = common.TOO_LONG
    return row, error


def strays(given):
    """Whether only the start is refused, because it is outside the limits: the same input from rest is not invalid."""
    control, p0, v0, a0, *rest = given
    return solver(given)[1] == common.INVALID and all(map(math.isfinite, (v0, a0))) and solver(
        (control, p0, 0.0, 0.0, *rest))[1] != common.INVALID


def widened(given, tr):
    """The input under the limits that the words show: between a start and a target in motion `plan` may raise each by up to 1024 binary64 numbers.
    tests/stress_library.py checks that it does so only where that saves time."""
    control, p0, v0, a0, pf, vf, af, v, a, j = given
    shown, limit = (tr["lim"], a) if tr["row"] == 2 else (tr["j"], j)
    k = shown - word(limit)
    if not (v0 or a0) or not (vf or af) or limit == math.inf or not 0 < k <= 1024:
        return given
    v, a, j = (x if x == math.inf else number(word(x) + k) for x in (v, a, j))
    return control, p0, v0, a0, pf, vf, af, v, a, j


def check_planned(given, tr, motion):
    """The words belong to the input: its states and limits, and phases that arrive at its target. Returns whether they
    arrive only at the end of the direct motion instead, next to a jump of the least time."""
    given = widened(given, tr)
    control, p0, v0, a0, pf, vf, af, v, a, j = given
    row, error = solver(given)
    # Where the exact target takes more than 7000 s, only the direct motion next to a jump may answer. Both may end within
    # the tolerance of both places, so the time tells them apart: the detour to the target is no answer at any length.
    if error == common.TOO_LONG and control == "position":
        end, e = motion[-1][1], direct_end(given, row, tr, motion)
        require(e is not None and end < 7000 * (1 - Q(1, 2**40)) and arrived(given, tr, motion, e),
                f"planned an input that asks for {error}")
    else:
        require(error is None, f"planned an input that asks for {error}")
    require(tr["row"] == row, f"planned with row {tr['row']}, not {row}")
    wanted = {"p0": p0, "v0": v0, "a0": a0 if j != math.inf and row != 6 else 0.0, "vf": vf, "af": af,
              "pf": pf if control == "position" else 0.0, "lim": a if row == 2 else 0.0}
    if j == math.inf:
        wanted["j"] = 1.0
    elif not (row == 6 or row == 4 and v0 == 0 == vf):
        wanted["j"] = j
    else:  # from rest to rest the solver chooses the jerk, up to the rounding of the limit
        require(Q(number(tr["j"])) <= Q(j) * (1 + Q(1, 2**50)), "a jerk above the limit")
    for name, x in wanted.items():
        require(number(tr[name]) == x, f"{name} is {number(tr[name])!r}, not {x!r}")
    if row in (0, 6):
        require(tr["flip"] == 0, "a flip where the row has none")
    end, _, speed, acceleration = ending(motion)
    require(end <= 7001, "a motion longer than 7001 s")
    aside = control == "position" and not arrived(given, tr, motion, Q(pf) - Q(p0))
    if aside:
        e = direct_end(given, row, tr, motion)
        require(e is not None and arrived(given, tr, motion, e), "the phases do not end at the target position")
        # A target between the start and that end is passed. The motion may stay short of one beyond it: it turns back
        # before it, or ends before it.
        require(abs(Q(pf) - Q(p0)) > abs(e) or meets(motion, Q(pf), Q(0), end), "the direct motion does not pass the target")
    # Relative to how much the motion itself changes its velocity and its acceleration.
    turned = sum(abs(2 * c[2] * u) + abs(3 * c[3] * u * u) for start, stop, c in motion for u in [stop - start])
    require(abs(speed - Q(vf)) <= turned * Q(1, 2**40), "the phases do not end at the target velocity")
    if j != math.inf:
        bent = sum(abs(6 * c[3]) * (stop - start) for start, stop, c in motion)
        require(abs(acceleration - Q(af)) <= bent * Q(1, 2**40), "the phases do not end at the target acceleration")
    return aside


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
    # In position control the target counts as reached at the end, if the phases really end near it.
    return check_time(motion, x, after, answer,
                      lambda: tr["row"] in (2, 3, 4, 5) and x == Q(number(tr["pf"])) and near(tr, motion))


def check_time(motion, x, after, answer, held):
    """The answer is the first time from `after` on at which the cubics are at x. `held` says whether the end counts as being
    there."""
    end = motion[-1][1]
    if not meets(motion, x, after, end):
        target = after <= end and held()
        w = moment(exact(end))
        wanted = NEVER if not target else ERROR if w is None else ("at", w)
        require(answer == (wanted if isinstance(wanted, tuple) else (wanted,)), f"first time: {answer}, not {wanted}")
        return "the end" if target else NEVER
    if answer == (ERROR,):
        require(not before(motion, x, after, OVERFLOW), "refused a time that can be rounded")
        return ERROR
    require(answer[0] == "at", "missed a time")
    w = answer[1]
    require(0 <= w < INF, "not a finite time from 0 on")
    t = Q(number(w))
    following = Q(number(w + 1)) if w + 1 < INF else OVERFLOW
    # The first time s has t <= s < following: none before t, one from t on, and not only at `following`.
    low = max(after, t)
    require(low < following, "a time before `after`")
    require(first_in(motion, x, after, low, following), "not the first time, rounded down")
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
        require(solver(given)[1] is not None, "`plan` refused an input that its rules accept")
        # No case has a way back that takes too long or a start too far outside, the two reasons to refuse one.
        require(not strays(given), "`plan` refused a start outside the limits, from which it has a way back")
        return ("unplanned", "unplanned")
    require(len(tokens) >= 17, "incomplete answer")
    tr = dict(zip(NAMES, map(int, tokens[:15])))
    require(all(0 <= tr[name] < 2 * SIGN for name in NAMES), "not a word")
    require(kind == "plan" or tr == given, "the words of another trajectory")
    rest = tokens[15:]
    if rest[0] == "ok":
        found, rest = tuple(map(int, rest[1:5])), rest[5:]
        require(len(found) == 4 and all(0 <= w < 2 * SIGN for w in found), "malformed extrema")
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
    if kind == "plan" and strays(given):
        control, _, _, _, pf, vf, af, v, a, j = given
        p0, v0, a0 = (number(tr[name]) for name in ("p0", "v0", "a0"))
        require((control == "velocity" or abs(v0) <= v) and abs(a0) <= a, "the way back ends outside the limits")
        check_planned((control, p0, v0, a0, pf, vf, af, v, a, j), tr, motion)
        require(found is None and first == (ERROR,), "answered a question about a motion with a way back")
        return ("way back", "way back")
    aside = kind == "plan" and check_planned(given, tr, motion)
    wanted = extremes(motion)
    if found is None:
        require(None in wanted, "refused extrema whose times can be rounded")
        require(kind != "plan", "refused a planned trajectory")
        extrema = ERROR
    else:
        for name, w, right in zip(("least position", "time of the least position", "greatest position",
                                   "time of the greatest position"), found, wanted):
            shown = "too large" if right is None else repr(number(right))
            require(w == right, f"{name}: {number(w)!r}, not {shown}")
        extrema = "ok"
    if not finite(position) or not finite(after) or number(after) < 0:
        require(first == (ERROR,), "answered a position or a time that is not a number")
        return (extrema, "bad question")
    answered = check_first(tr, motion, Q(number(position)), Q(number(after)), first)
    # Counted apart: the target of a motion that ends past it, next to a jump of the least time.
    return (extrema, f"{answered}, jump" if aside and number(position) == given[4] else answered)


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


def stretched(rng, tr):
    """The same motion in other units of time and length, far from 1. Powers of two keep every number exact."""
    time, length = rng.randrange(-240, 241), rng.randrange(-240, 241)
    power = {"p0": length, "pf": length, "v0": length - time, "vf": length - time, "j": length - 3 * time}
    phase = time if tr["row"] in (1, 4, 6) else length - 2 * time
    return {name: x if name in ("row", "flip") else word(math.ldexp(
        number(x), power.get(name, phase if name[0] == "w" else length - 2 * time))) for name, x in tr.items()}


def question(rng, tr):
    """A position and a time: a height the motion has at an end or a turn, near it, or any; from the start or later."""
    motion = legs(tr)
    if motion is None:
        return 0.0, 0.0
    points = list(candidates(motion))
    heights = [number(rng.choice((down, up))(h)) for h, _ in points]
    moments = [number(floor(t)) for _, t in points]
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
    short = make(row=4, j=1.0, pf=2.0 + 2**-50, w0=1.0, w3=1.0)   # ends just before its target
    far = make(row=4, j=1.0, pf=2.0 + 2**-40, w0=1.0, w3=1.0)     # ends too far before it to count as there
    still = make(row=0, p0=3.0, j=1.0)                            # takes no time
    waits = make(row=0, p0=3.0, j=1.0, w1=5.0)                    # stays where it is
    flies = make(row=0, p0=1.7e308, v0=1e308, j=1.0, w1=1.0)      # past the largest number
    ages = make(row=0, v0=1e-300, j=1e-300, w1=1e300)             # ends after the largest time
    lasts = make(row=0, p0=3.0, j=1e-300, w1=1e300)               # stays for longer than the largest time
    sinks = make(row=0, p0=-1.7e308, v0=-1e308, j=1.0, w1=1.0)    # past the least number
    away = make(row=2, j=1.0, p0=1.0, pf=2.0, lim=1e9)            # takes no time, but its target is elsewhere
    creeps = make(row=2, j=1.0, pf=1.0, lim=1e9, w0=1e-9, w2=1e-9)  # a small move under a large limit, far from its target
    # Turns of about 2^-600 beside a second one near 2^600, and the same with little time left.
    steep = make(row=1, a0=2.0**600, v0=-1.0, j=1.0, w0=1.0)
    brief = make(row=1, a0=2.0**600, v0=-1.0, j=1.0, w0=2.0**-601)
    flat = make(row=1, a0=2.0**-300, v0=-(2.0**-900), j=2.0**400, w0=2.0**-650)
    fixed = [
        (hump, 0.5, 0.0), (hump, 0.5, 1.0), (hump, 0.5, math.nextafter(1.0, 2.0)), (hump, 0.0, 0.0),
        (hump, 0.0, 5e-324), (hump, 0.0, 2.0), (hump, 0.0, math.nextafter(2.0, 3.0)), (hump, 0.375, 0.0),
        (hump, 0.375, 1.0), (hump, math.nextafter(0.5, 1.0), 0.0), (hump, math.nextafter(0.5, 0.0), 0.0),
        (hump, -5e-324, 0.0), (hump, -0.0, -0.0), (hump, 0.0, -1.0), (hump, math.nan, 0.0), (hump, math.inf, 0.0),
        (hump, 0.0, math.inf), (hump, 0.0, math.nan),
        (dive, number(down(exact(Q(1, 6)))), 0.0), (dive, 0.25, 0.0), (dive, 0.0, 0.0),
        (cubic, 0.0, 0.0), (cubic, 0.0, 1e-9), (cubic, -2 / 3, 0.0), (cubic, -0.7, 0.0),
        (rest, 2.0, 0.0), (rest, 2.0, 4.0), (rest, 2.0, math.nextafter(4.0, 5.0)), (rest, 1.0, 0.0), (rest, 0.0, 0.0),
        (short, 2.0 + 2**-50, 0.0), (short, 2.0 + 2**-50, 4.0), (short, 2.0 + 2**-50, 4.5), (short, 2.0, 0.0), (short, 2.0 + 2**-51, 0.0),
        (far, 2.0 + 2**-40, 0.0),
        (still, 3.0, 0.0), (still, 3.0, 5e-324), (still, 2.0, 0.0), (still, 0.0, 0.0),
        (waits, 3.0, 0.0), (waits, 3.0, 2.5), (waits, 3.0, 5.0), (waits, 3.0, 6.0),
        (flies, 1.75e308, 0.0), (flies, 1.7e308, 0.0), (ages, 0.0, 0.0), (ages, 1.0, 0.0),
        (lasts, 3.0, 0.0), (lasts, 3.0, 1e300), (lasts, 2.0, 0.0), (sinks, -1.75e308, 0.0), (sinks, 0.0, 0.0),
        (away, 2.0, 0.0), (away, 1.0, 0.0), (creeps, 1.0, 0.0), (creeps, 0.0, 0.0),
        (steep, 0.0, 0.0), (steep, 0.0, 5e-324), (steep, -5e-324, 0.0), (brief, 0.0, 0.0), (brief, 0.0, 5e-324),
        (brief, -(2.0**-602), 0.0), (flat, 0.0, 0.0), (flat, 0.0, 5e-324),
    ]
    out = [("words", tr, word(x), word(t)) for tr, x, t in fixed]
    for name in NAMES[2:]:
        for bad in (INF, INF | SIGN, INF | 1, 2 * SIGN - 1):
            out.append(("words", {**rest, name: bad}, word(1.0), word(0.0)))
    for changed in ({"row": 7}, {"row": 2**32 - 1}, {"flip": 2}, {"j": word(0.0)}, {"j": word(-1.0)}, {"w0": word(-1.0)},
                    {"w4": word(-5e-324)}, {"w4": word(-0.0)}):
        out.append(("words", {**rest, **changed}, word(1.0), word(0.0)))
    # Refused by the rules of `plan`: no speed limit, a duration above 7000 s, a state that has to pass its limit.
    for given in (("position", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0),
                  ("position", 0.0, 0.0, 0.0, 1e6, 0.0, 0.0, 1.0, 1.0, 1.0),
                  ("position", 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0)):
        out.append(("plan", given, 0.0, 0.0))
    # Fixed planned moves: 2^-76 is below position's 2^-74 cutoff, so `plan` uses position_state (row 2); 2^-60 - 1 is
    # not one binary64 number, so a rest-to-rest move under a jerk limit uses position_jerk_general (row 3).
    for given in (("position", 0.0, 0.0, 0.0, 2.0**-76, 0.0, 0.0, 1.0, 1.0, math.inf),
                  ("position", 1.0, 0.0, 0.0, 2.0**-60, 0.0, 0.0, 1.0, 1.0, 1.0)):
        out.append(("plan", given, given[4], 0.0))
    # Next to a jump of the least time: the motion passes its target, and at its end it is past it.
    for given, late in JUMPS:
        out += [("plan", given, given[4], after) for after in (0.0, late)]
    out += [("plan", given, given[4], 0.0) for given in (TURNS, ENDS, LONG)]
    for index in range(n):
        if index % 3 == 0:
            v, a, j = (10.0 ** rng.uniform(-1, hi) for hi in (1.3, 1.7, 2.7))
            control = rng.choice(("position", "position", "velocity"))
            p0, d = rng.uniform(-5, 5), rng.choice((-1, 1)) * 10.0 ** rng.uniform(-3, 2)
            v0, vf = rng.uniform(-v, v) * 0.8, rng.uniform(-v, v) * 0.8
            if index % 5 == 0:  # a small move under limits near the largest
                v, a, j = (10.0 ** rng.uniform(6, 8.99) for _ in range(3))
                d = rng.choice((-1, 1)) * 10.0 ** rng.uniform(-12, -2)
                p0 = rng.choice((0.0, d))
                v0, vf = (rng.uniform(-1, 1) * abs(d) for _ in range(2))
            style = rng.randrange(4)
            a0 = af = 0.0
            if style == 0:
                v0 = vf = 0.0
                if index % 2:
                    j = math.inf
            elif style == 1:
                j = math.inf
            elif style == 2:
                a0, af = rng.uniform(-a, a) * 0.3, rng.uniform(-a, a) * 0.3
            position = p0 + d * rng.choice((0.0, 0.5, 1.0, 1.0, 1.0, 1.01, -0.01, rng.uniform(-0.5, 1.5)))
            after = rng.choice((0.0, 0.0, 0.0, rng.uniform(0, 1), abs(d) / v))
            out.append(("plan", (control, p0, v0, a0, p0 + d, vf, af, v, a, j), position, after))
        else:
            tr = forged(rng)
            if index % 4 == 0:
                tr = stretched(rng, tr)
            x, after = question(rng, tr)
            out.append(("words", tr, word(x), word(after)))
    for _ in range(n // 10):
        given = beside_jump(rng)
        out.append(("plan", given, given[4], 0.0))
    return out


JUMPS = (
    # One of each solver for moving states, with a time between passing the target and the end at 1 s, 1 s and 9 s. The
    # target is a word short of the end of the direct motion. The speed limits are high, so that the solvers' end tolerance
    # is more than that word: else they answer with the detour.
    (("position", 1000.0, 1.0, 0.0, math.nextafter(1000.75, 0.0), 0.5, 0.0, 512.0, 0.5, math.inf), 1 - 2.0**-44),
    (("position", 1000.0, 1.0, 0.0, math.nextafter(1000.875, 0.0), 0.75, 0.0, 512.0, 1.0, 1.0), 1 - 2.0**-44),
    (("position", 2.0**20, math.nextafter(-10.75, 0.0), 1.5, math.nextafter(2.0**20 - 92.25, math.inf), -13.0, 0.0,
      512.0, 1.5, 0.5),
     9 - 2.0**-40),
)


# The direct motion turns back before its end, and the target is a little beyond its farthest point: it is never there.
TURNS = ("position", -94042.911931114, -0.00012498323390618127, -0.02023111315498133, -94042.91191632465,
         0.0023731141074318316, 0.07735673695550029, 4632.756418910761, 0.11744608439042135, 1.0)
# The direct motion ends at its farthest point, still moving toward the target, which is one word further: never there either.
ENDS = ("position", 3000.0, -0.011829713949701, -0.1344957494176655, 3000.0209465827966, 0.29601953215787374,
        1.751502966882017, 1e4, 2.191035590753235, 4.451058414266639)
# The direct motion takes 1400 s, and the detour to the exact target 7000.5 s, which `plan` refuses.
LONG = ("position", 2.0**20, 1.0, 0.0, 1049626.075, 0.5, 0.0, 512.0, 2.5 / 7000.5, math.inf)


def beside_jump(rng):
    """An input whose target is where a caller computes the direct motion to end, a few words off, far from 0."""
    a, j = 10.0 ** rng.uniform(-1, 1), 10.0 ** rng.uniform(-1, 2)
    row, way = rng.choice((2, 3, 4)), rng.choice((-1, 1))
    v0, vf = (way * 10.0 ** rng.uniform(-2, 2) for _ in range(2))
    # The solvers' end tolerance grows with the limit, and must be more than the target is off.
    v = 10.0 ** rng.uniform(3, 8)
    a0 = af = 0.0
    gap = abs(vf - v0)
    if row == 2:
        j, time = math.inf, gap / a
    else:
        time = 2 * math.sqrt(gap / j) if gap * j <= a * a else gap / a + a / j
    move = (v0 + vf) / 2 * time
    if row == 3:
        a0, af = (rng.uniform(-a, a) for _ in range(2))
        state = tuple(map(Q, (0.0, v0, a0, vf, af, v, a, j)))
        # Without a jump the case stays, as one without.
        move = float(next((e for _, e in common.pjgeneral_jumps(state)), Q(move)))
    p0 = rng.choice((-1, 1)) * abs(move) * 2.0 ** rng.uniform(4, 30)
    pf = p0 + move
    for _ in range(rng.randrange(3)):
        pf = math.nextafter(pf, rng.choice((-math.inf, math.inf)))
    return "position", p0, v0, a0, pf, vf, af, v, a, j


def write_cases(items, stream):
    for index, (kind, given, position, after) in enumerate(items):
        if kind == "words":
            fields = [given[name] for name in NAMES] + [position, after]
        else:
            fields = [given[0], *map(repr, given[1:]), repr(position), repr(after)]
        stream.write(" ".join(map(str, [f"q{index}", kind, *fields])) + "\n")


def read_case(words):
    kind, *fields = words
    if kind == "words":
        require(len(fields) == 17, "bad case")
        values = list(map(int, fields))
        return kind, dict(zip(NAMES, values)), values[15], values[16]
    require(kind == "plan" and len(fields) == 12, "bad case")
    values = list(map(float, fields[1:]))
    return kind, (fields[0], *values[:9]), word(values[9]), word(values[10])


def read_cases(path):
    out = rowcheck.read_cases(path, read_case)
    require(bool(out), f"{path}: no cases")
    return out


def check_row(case, tokens):
    kinds = check_line(case, tokens)
    # The detour would be right too, but then nothing here is asked next to a jump.
    fixed = case[1] in [TURNS, ENDS, LONG, *(given for given, _ in JUMPS)]
    require(not fixed or kinds[1].endswith(", jump"), "a fixed input next to a jump got the detour")
    return tuple(f"{name:11} {kind:13}" for name, kind in zip(("extrema", "first time"), kinds))


def check(case_path, result_path):
    return rowcheck.check(read_cases(case_path), result_path, check_row, width=25)


def through_library(case_path, stream):
    """The answers of the shared library, in the lines that queries_cli writes."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
    import motion

    def asked(call, shown):
        try:
            return shown(call())
        except motion.InvalidInput:
            return ERROR

    for case_id, (kind, given, position, after) in read_cases(case_path).items():
        if kind == "words":
            raw = motion._Trajectory(given["row"], given["flip"], tuple(given[name] for name in NAMES[2:]))
            planned = motion.Trajectory(raw)
        else:
            control, p0, v0, a0, pf, vf, af, v, a, j = given
            try:
                planned = motion.plan((p0, v0, a0), (pf, vf, af), v, a, j, control)
            except motion.Error:
                stream.write(f"{case_id} unplanned\n")
                continue
        raw = planned._raw
        extrema = asked(planned.extrema, lambda e: " ".join(map(str, ["ok", *map(word, e)])))
        first = asked(lambda: planned.first_time_at(number(position), number(after)),
                      lambda t: NEVER if t is None else f"at {word(t)}")
        stream.write(" ".join(map(str, [case_id, raw.row, raw.flip, *raw.words, extrema, first])) + "\n")


if __name__ == "__main__":
    rowcheck.command(__doc__, {"cases": (lambda *n: write_cases(cases(*map(int, n)), sys.stdout), 0, 1),
                               "library": (lambda path: through_library(path, sys.stdout), 1, 1),
                               "check": (check, 2, 2)}, asserts=False)
