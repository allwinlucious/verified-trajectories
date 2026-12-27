"""Cases and an exact checker for `movingdirectional`: several joints with limits per direction in the first
duration that all of them can do (rattle/moving_axes_general, spec/motion.md, chapter 9).

    python tests/checks/check_moving_directional.py cases [N [SEED]] > build/moving_directional.txt
    python tests/checks/check_moving_directional.py joints CASES RESULTS > build/moving_directional_joints.txt
    python tests/checks/check_moving_directional.py equal CASES > build/moving_directional_equal.txt
    python tests/checks/check_moving_directional.py check CASES RESULTS JOINT_RESULTS EQUAL_RESULTS

RESULTS is what moving_axes_general_cli says of CASES. `joints` writes one `fixeddirectional` request for each joint
of each case that was answered `ok` or `ErrorUndecided`, at the duration of that answer, and JOINT_RESULTS is what
fixed_duration_general_cli says of them. `equal` writes the cases whose joints all have the same limit in both
directions as `movinggeneral` requests, and EQUAL_RESULTS is what moving_axes_general_cli says of those. The checker
runs no program.

"A joint has an exact motion at T" means that the table in the contract (`exact_side` of rattle/fixed_duration_general/specs/DirectionalTable.antt) has a number other than 0 for
both directions, at exactly this T and exactly the target, with no allowance. `check` requires of each answer:

* `ok n T ...`: T is a binary64 number in [0, 7000]; the text of each joint is, byte for byte, the answer of the
  one-joint program for that joint at T, and that answer is `ok`; and no binary64 number in [0, T) has an exact
  motion of every joint.
* `ErrorTrajectoryDuration 0`: the input is valid, and no binary64 number in [0, 7000] has an exact motion of every
  joint.
* `ErrorUndecided i T`: no binary64 number in [0, T) has an exact motion of every joint; at T every joint has one
  (for a joint with the same limit in both directions the answer `ok` of the one-joint program is enough); and the
  one-joint program has no answer for joint i at T. Its answer there has to be `ErrorUndecided`.
* `ErrorInvalidInput 0`: exactly when there is no joint, or some joint is not valid input for the one-joint program.
* If every joint has the same limit in both directions, the row is the row of the `movinggeneral` request.
* A case whose id ends in `~perm` or `~mirror` is the case of the id before it with the joints in another order, or
  with every joint mirrored. It has to get the same kind of answer and the same T.

Not required: that no earlier duration is answered `ok` by the one-joint program, which has an allowance; and that
a joint with the same limit in both directions has an exact motion at the T of the answer.

Why "no earlier binary64 number" is exact, and not a matter of samples. The table (lean/Trajectories/
DirectionalTable.lean, written again here) decides its number by comparisons of expressions with zero. For the fixed
data of a joint each such expression is a polynomial in T with rational coefficients; a test of `q + s sqrt(g)` is
made of the signs of q, s and q^2 - s^2 g, which are polynomials too. The table is one function here, `choose`,
over a `tests` object that answers the comparisons. `EXACT` answers them for a rational T. `Paths` runs the same
function with S = J T + a0 - af as a polynomial, takes every comparison both ways in turn, and so collects every
polynomial that any branch compares; a comparison that does not depend on T is decided as it is. So on an interval
of T without a root of any collected polynomial the number of the table does not change.

The real roots in [0, T] of every polynomial of every joint are enclosed with Sturm sequences on integers: each root
is a binary64 number or lies between two neighbouring ones. These numbers, with 0 and T, are the marks. The table of
every joint is evaluated with fractions at each mark below T, and between two marks that have binary64 numbers
between them at their midpoint: no root is there, so that one value speaks for all of them. If every joint has a
motion at one of these points, a common duration is earlier than T. Nothing of the program's own search is used.
"""
import math
import random
import struct
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache

import check_fixed_directional as single
import rowcheck
from check_position_jerk_directional import mirror, valid
from common import INVALID, rows

KIND = "movingdirectional"
TOO_LONG = "ErrorTrajectoryDuration"
UNDECIDED = "ErrorUndecided"
T_HI = 7000.0


# --- polynomials in T ------------------------------------------------------------------------------------

class Poly:
    """A polynomial with fractions as coefficients, the constant first."""
    __slots__ = ("c",)

    def __init__(self, coefficients):
        c = list(coefficients)
        while c and not c[-1]:
            c.pop()
        self.c = tuple(c)

    @staticmethod
    def of(x):
        return x if isinstance(x, Poly) else Poly((Q(x),))

    def __neg__(self):
        return Poly(-x for x in self.c)

    def __add__(self, other):
        a, b = self.c, Poly.of(other).c
        if len(a) < len(b):
            a, b = b, a
        return Poly([x + y for x, y in zip(a, b)] + list(a[len(b):]))

    __radd__ = __add__

    def __sub__(self, other):
        return self + -Poly.of(other)

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        a, b = self.c, Poly.of(other).c
        out = [Q(0)] * max(len(a) + len(b) - 1, 0)
        for i, x in enumerate(a):
            for k, y in enumerate(b):
                out[i + k] += x * y
        return Poly(out)

    __rmul__ = __mul__

    def __truediv__(self, number):
        return Poly(x / number for x in self.c)

    def __call__(self, x):
        y = Q(0)
        for c in reversed(self.c):
            y = y * x + c
        return y

    def __eq__(self, other):
        return isinstance(other, Poly) and self.c == other.c

    def __hash__(self):
        return hash(self.c)

    def constant(self):
        return len(self.c) <= 1

    def whole(self):
        """The same roots with whole coefficients that share no factor, the leading one above 0."""
        scale = math.lcm(*(x.denominator for x in self.c))
        c = [int(x * scale) for x in self.c]
        shared = math.gcd(*c) * (1 if c[-1] > 0 else -1)
        return tuple(x // shared for x in c)


def divide(a, b):
    """Quotient and remainder of lists of fractions, the constant first."""
    a, q = list(a), [Q(0)] * max(len(a) - len(b) + 1, 0)
    for i in range(len(a) - len(b), -1, -1):
        q[i] = a[i + len(b) - 1] / b[-1]
        for k, y in enumerate(b):
            a[i + k] -= q[i] * y
    a = a[:len(b) - 1]
    while a and not a[-1]:
        a.pop()
    return q, a


def sturm(p):
    """The Sturm sequence of the part of p without repeated roots, each member scaled to whole coefficients by a
    number above 0. p is a tuple of whole numbers, not all 0."""
    p = [Q(x) for x in p]
    slope = [i * x for i, x in enumerate(p)][1:]
    a, b = p, slope
    while b:
        a, b = b, divide(a, b)[1]
    chain = [divide(p, a)[0]]
    chain.append([i * x for i, x in enumerate(chain[0])][1:])
    while chain[-1]:
        chain.append([-x for x in divide(chain[-2], chain[-1])[1]])
    out = []
    for member in chain[:-1]:
        scale = math.lcm(*(x.denominator for x in member))
        out.append(tuple(int(x * scale) for x in member))
    return out


def sign_at(p, x):
    """The sign of a polynomial with whole coefficients at a binary64 number, exactly."""
    num, den = x.as_integer_ratio()
    y, scale = 0, 1
    for c in reversed(p):
        y = y * num + c * scale
        scale *= den
    return (y > 0) - (y < 0)


def changes(chain, x):
    signs = [s for s in (sign_at(p, x) for p in chain) if s]
    return sum(a != b for a, b in zip(signs, signs[1:]))


def ordinal(x):
    """The place of a binary64 number that is 0 or above among them."""
    return struct.unpack("<q", struct.pack("<d", x + 0.0))[0]


def number(place):
    return struct.unpack("<d", struct.pack("<q", place))[0]


def enclose(p, end):
    """Binary64 numbers around the real roots of p in [0, end]: each root is one of them or lies between two of them
    that are neighbours. p is a tuple of whole numbers, not all 0; end is a binary64 number that is 0 or above."""
    chain, out = sturm(p), set()
    first = chain[0]
    if sign_at(first, 0.0) == 0:
        out.add(0.0)
    todo = [(0.0, end, changes(chain, 0.0), changes(chain, end))]
    while todo:
        a, b, before, after = todo.pop()
        count = before - after                             # the roots in (a, b], by Sturm's theorem
        if count == 0:
            continue
        low, high = sign_at(first, a), sign_at(first, b)
        if count == 1 and high == 0:
            out.add(b)
        elif count == 1 and low:
            # One root, inside, and the sign changes at it: halve by the sign.
            while ordinal(b) - ordinal(a) > 1:
                middle = number((ordinal(a) + ordinal(b)) // 2)
                s = sign_at(first, middle)
                if s == 0:
                    a = b = middle
                elif s == low:
                    a = middle
                else:
                    b = middle
            out.update((a, b))
        elif ordinal(b) - ordinal(a) == 1:
            out.update((a, b))
        else:
            middle = number((ordinal(a) + ordinal(b)) // 2)
            between = changes(chain, middle)
            todo += [(a, middle, before, between), (middle, b, between, after)]
    return out


# --- the table -------------------------------------------------------------------------------------------

class Exact:
    """The comparisons of the table for numbers."""

    @staticmethod
    def ge(x):
        return x >= 0

    @staticmethod
    def gt(x):
        return x > 0

    @staticmethod
    def walked(key):
        return False


EXACT = Exact()


class Paths:
    """The comparisons of the table for polynomials in T: each is written down and answered as `choices` says, with
    yes after the end of `choices`. A comparison of a constant is decided. `found` maps each polynomial that was
    compared to its whole form, and `blocks` each block that was entered to the answers before it."""

    def __init__(self, choices, found, blocks):
        self.choices, self.taken, self.found, self.blocks = choices, [], found, blocks

    def decide(self, x, strict):
        if not isinstance(x, Poly):
            return x > 0 if strict else x >= 0
        if x.constant():
            return x(0) > 0 if strict else x(0) >= 0
        if x not in self.found:
            self.found[x] = x.whole()
        at = len(self.taken)
        self.taken.append(self.choices[at] if at < len(self.choices) else True)
        return self.taken[-1]

    def ge(self, x):
        return self.decide(x, False)

    def gt(self, x):
        return self.decide(x, True)

    def walked(self, key):
        """Whether every path through this block was taken before. The paths are taken in order, the last answer
        changed first, so those that begin with the same answers follow each other: a block that is entered after
        other answers than the first time has been walked through."""
        return self.blocks.setdefault(key, tuple(self.taken)) != tuple(self.taken)


def block(function):
    """A part of the table that compares what its arguments say and nothing else, and whose result is returned by
    the table as it is. For `Paths` it is enough to walk through it once."""
    def walk(tests, *args):
        if tests.walked((function.__name__, args)):
            return 0
        return function(tests, *args)
    return walk


def radical(tests, q, s, g):
    """q + s sqrt(g) >= 0."""
    if tests.ge(q):
        return True if tests.ge(s) else tests.ge(q * q - s * s * g)
    return tests.ge(s * s * g - q * q) if tests.ge(s) else False


def losses(tests, q, s, g, t, h):
    return tests.ge(q) and radical(tests, q * q - s * s * g - t * t * h, -(2 * s * t), g * h)


def flat_loss(a, g):
    return Q(0) if g <= a * a else g * a * a + g * g


def root_loss(a, g):
    return 2 * a * g if g <= a * a else Q(0)


@block
def cruise(tests, Y, l, r, V, P, N, S):
    g, h = V - l, V - r
    q = P * N * (6 * V * S - Y) - 3 * N * flat_loss(P, g) - 3 * P * flat_loss(N, h)
    return 6 if losses(tests, q, 3 * N * root_loss(P, g), g, 3 * P * root_loss(N, h), h) else 0


@block
def rational(tests, code, Y, l, r, b, f, V, P, N, S, d, p, z, h):
    m = l * d * d + p * (p + h)
    if tests.ge(p - b * d) and tests.ge(z + f * d):
        if tests.gt(p) and tests.gt(z) and tests.gt(m - V * d * d):
            return cruise(tests, Y, l, r, V, P, N, S)
        return code if tests.ge(3 * ((m + r * d * d) * S - (r - l) * (2 * p + h) * d) - Y * d * d) else 0
    return 0


@block
def top(tests, Y, l, r, b, f, V, P, N, S):
    e = r - l
    g = P * S - e
    m = l + P * P + P * S
    if tests.ge(P - b) and radical(tests, f - P, Q(1), g):
        if tests.gt(P) and tests.gt(g - P * P) and not radical(tests, V - m, 2 * P, g):
            return cruise(tests, Y, l, r, V, P, N, S)
        return 4 if radical(tests, 3 * ((m + r) * S - e * (2 * P + S)) - Y, -(6 * g), g) else 0
    return 0


@block
def bottom(tests, Y, l, r, b, f, V, P, N, S):
    e = r - l
    g = N * S + e
    m = l + g + N * N
    if radical(tests, -(N + b), Q(1), g) and tests.ge(N + f):
        if tests.gt(g - N * N) and tests.gt(N) and not radical(tests, V - m, 2 * N, g):
            return cruise(tests, Y, l, r, V, P, N, S)
        return 5 if radical(tests, 3 * ((m + r) * S + e * (2 * N)) - Y, -(6 * g), g) else 0
    return 0


def choose(tests, Y, l, r, b, f, V, P, N, S):
    e = r - l
    U = P + N
    x = S * S / 4
    if tests.ge(S) and tests.ge(e + N * S) and tests.ge(P * S - e):
        if tests.ge(-S):
            return rational(tests, 1, Y, l, r, b, f, V, P, N, S, Q(1), b, -b, Q(0))
        if tests.ge(e - (x - N * S)) and tests.ge(P * S - x - e):
            return rational(tests, 2, Y, l, r, b, f, V, P, N, S, S, x + e, x - e, Q(0))
        if tests.ge(e - (U * U - N * S)) and tests.ge(P * S - U * U - e):
            return rational(tests, 3, Y, l, r, b, f, V, P, N, S, U, P * U, N * U, e + N * S - U * U)
        if tests.ge(e - (P - N) * S / 2):
            return top(tests, Y, l, r, b, f, V, P, N, S)
        return bottom(tests, Y, l, r, b, f, V, P, N, S)
    return 0


def side(D, v, b, w, f, V, P, N):
    """What `choose` takes of one direction but S, and the two numbers that S = slope T + shift is made of."""
    l = v - b * b / 2
    r = w - f * f / 2
    return (6 * D + 6 * l * b - 6 * r * f + b * b * b - f * f * f, l, r, b, f, V, P, N), b - f


class Table:
    """The table of one joint, `rows` of the Lean file: the direction low, mirrored, and the direction high."""

    def __init__(self, joint):
        D, v, b, w, f, lo, hi, n, p, j = map(Q, joint)
        x = j * j * D
        self.j = j
        self.sides = (side(-x, -(j * v), -b, -(j * w), -f, -(j * lo), -n, p),
                      side(x, j * v, b, j * w, f, j * hi, p, -n))

    def numbers(self, t):
        """The row numbers (low, high) at the rational duration t."""
        return tuple(choose(EXACT, *data, self.j * t + shift) for data, shift in self.sides)

    def moves(self, t):
        """Whether the joint has an exact motion of the rational duration t."""
        return all(choose(EXACT, *data, self.j * t + shift) for data, shift in self.sides)

    def polynomials(self):
        """Every polynomial in T that some branch of the table compares with 0, for both directions."""
        found = {}
        for data, shift in self.sides:
            S, choices, blocks = Poly((shift, self.j)), [], {}
            while True:
                tests = Paths(choices, found, blocks)
                choose(tests, *data, S)
                choices = tests.taken
                while choices and not choices[-1]:
                    choices.pop()
                if not choices:
                    break
                choices[-1] = False
        return set(found.values())


@lru_cache(maxsize=4096)
def table(joint):
    return Table(joint)


@lru_cache(maxsize=4096)
def polynomials(joint):
    return frozenset(table(joint).polynomials())


def exact_motion(joint, t):
    return table(joint).moves(Q(t))


def marks(joints, end):
    """The binary64 numbers in [0, end] between which no table changes: 0, end, and those around the roots."""
    out = {0.0, end}
    for p in set().union(*(polynomials(joint) for joint in joints)):
        out |= enclose(p, end)
    return sorted(out)


def common(joints, end, closed, seen=None):
    """A binary64 number in [0, end), or in [0, end] if `closed`, at which every joint has an exact motion, or None
    if there is none. `seen` counts the points that were evaluated."""
    seen = Counter() if seen is None else seen
    end += 0.0
    if end == 0 and not closed:
        return None
    tables = [table(joint) for joint in joints]

    def all_move(t):
        for i, one in enumerate(tables):
            if not one.moves(t):
                tables.insert(0, tables.pop(i))            # likely the one that has no motion at the next point too
                return False
        return True

    points = marks(joints, end)
    for x, y in zip(points, points[1:] + [None]):
        if x < end or closed:
            seen["marks"] += 1
            if all_move(Q(x)):
                return x
        if y is not None and ordinal(y) - ordinal(x) > 1:
            seen["gaps"] += 1
            if all_move((Q(x) + Q(y)) / 2):
                return math.nextafter(x, math.inf)
    return None


# --- an answer -------------------------------------------------------------------------------------------

def same_limits(joint):
    return joint[5] == -joint[6] and joint[7] == -joint[8]


def duration(word):
    t = float(word)
    assert math.isfinite(t) and 0 <= t <= T_HI, "the duration is not in [0, 7000]"
    return t


def check_line(joints, words, answers=None, reference=None, seen=None):
    """Checks one row and returns its first word. `answers` holds the words of the one-joint program for each joint
    at the duration of the row, `reference` the words of the `movinggeneral` request if every joint has the same
    limit in both directions. `seen` counts what was met."""
    seen = Counter() if seen is None else seen
    assert words, "an empty answer"
    status = words[0]
    fine = len(joints) > 0 and all(map(valid, joints))
    assert (status == INVALID) == (not fine), f"{status}, and the input is {'valid' if fine else 'not valid'}"
    if all(map(same_limits, joints)):
        assert reference is not None, "no answer of the request for one limit"
        assert words == reference, "equal limits, and the row is not that of the request for one limit"
        seen["equal limits"] += 1
    if status in (INVALID, TOO_LONG):
        assert words[1:] == ["0"], "malformed error"
        if status == TOO_LONG:
            early = common(joints, T_HI, True, seen)
            assert early is None, f"refused, and every joint has an exact motion at {early!r}"
        return status
    if status == UNDECIDED:
        assert len(words) == 3 and words[1].isdecimal() and int(words[1]) < len(joints), "malformed error"
    else:
        assert status == "ok" and len(words) == 3 + 14 * len(joints), "malformed answer"
        assert words[1] == str(len(joints)), "not the number of joints"
    t = duration(words[2])
    assert answers is not None and len(answers) == len(joints), "no answers of the one-joint program"
    if status == "ok":
        for i, answer in enumerate(answers):
            assert answer[0] == "ok", f"joint {i}: the one-joint program says {answer[0]} at this duration"
            assert words[3 + 14 * i:17 + 14 * i] == answer[1:], f"joint {i}: not the answer of the one-joint program"
    else:
        at = int(words[1])
        assert answers[at][0] != "ok", f"joint {at} has an answer of the one-joint program at this duration"
        assert answers[at] == [UNDECIDED], f"joint {at}: the one-joint program says {answers[at][0]}"
        for i, (joint, answer) in enumerate(zip(joints, answers)):
            assert exact_motion(joint, t) or same_limits(joint) and answer[0] == "ok", (
                f"joint {i} has no exact motion at this duration")
    early = common(joints, t, False, seen)
    assert early is None, f"every joint has an exact motion at {early!r}, which is earlier"
    return status


# --- cases -----------------------------------------------------------------------------------------------

GAP = (0., 0., 1., 0., 1., -2., 4., -1., 2., 1.)           # durations: 0 s, and 4 s and more
THIRD = (2 / 27, 0., 1., .5, 2., -1., 10., -1., 2., 3.)    # the example of docs/trust.md with D rounded: no motion at 1/3 s, 5/3 s and more
ALONE = (.5, 1., 0., 2.5, 9., -1., 10., -9., 10., 27.)     # 1/3 s alone, which is no binary64 number, then 0.8816 s and more
SHORT = (.25, 0., 0., 0., 0., -1., 2., -1., 2., 1.)        # from rest to rest, 2 s and more
LEVEL = (1., 0., 0., 0., 0., -1., 1., -1., 1., 1.)         # equal limits, 3.17 s and more
STILL = (0., 0., 0., 0., 0., -1., 2., -3., 1., 1.)
SOLO = (2., 0., 3., 4.5, 6., -3., 30., -3., 6., 3.)        # 1 s alone, then 5 s and more
FAR = (1e13, 0., 0., 0., 0., -2., 1., -1., 2., 1.)         # more than 7000 s


def level_joint(rng):
    """A valid joint with the same limit in both directions."""
    while True:
        v, a, j = (rng.choice((2. ** rng.randint(-3, 3), 2. ** rng.uniform(-3, 3))) for _ in range(3))
        joint = (rng.uniform(-1, 1) * v * rng.choice((.1, 1., 4.)), *(rng.choice((0., rng.uniform(-x, x)))
                                                                    for x in (v, a, v, a)), -v, v, -a, a, j)
        if valid(joint):
            return joint


def plain_joint(rng):
    """A valid joint with limits of moderate size, different in each direction."""
    while True:
        lo, hi, n, p, j = (rng.choice((2. ** rng.randint(-2, 2), rng.uniform(.25, 4))) for _ in range(5))
        joint = (rng.uniform(-lo, hi) * rng.choice((.1, 1., 4.)), rng.choice((0., rng.uniform(-lo, hi))),
                 rng.choice((0., rng.uniform(-n, p))), rng.choice((0., rng.uniform(-lo, hi))),
                 rng.choice((0., rng.uniform(-n, p))), -lo, hi, -n, p, j)
        if valid(joint):
            return joint


def cases(n=600, seed=11):
    """(id, joints). `~perm` and `~mirror` after an id mark the same group in another order and mirrored."""
    rng = random.Random(seed)
    pool = [case[:10] for case in single.cases(max(n // 2, 50), seed) if valid(case[:10])]
    waiting = [(0., 0., 1., 0., 1., -2., 4., -1., 2., 1.), (0., 0., -1., 0., -1., -4., 2., -2., 1., 1.)]
    by_hand = [
        [], [GAP], [THIRD], [SHORT], [LEVEL], [STILL], [FAR],
        [GAP, SHORT], [GAP, LEVEL], [GAP, STILL], [GAP, THIRD], [THIRD, SHORT], [THIRD, LEVEL], [THIRD, STILL],
        [GAP, SHORT, LEVEL, THIRD], [GAP, GAP], waiting, [SHORT, FAR], [LEVEL, LEVEL],
        [LEVEL, (-.5, 0., .5, 0., 0., -2., 2., -1., 1., 2.)], [(0., 0., .5, 0., .5, -1., 1., -1., 1., 1.), LEVEL],
        # Not valid: a NaN, a limit of the wrong sign, a state outside its limits, and each beside a valid joint.
        [(math.nan, *SHORT[1:])], [(*SHORT[:5], 1., 2., -1., 2., 1.)], [(*SHORT[:7], 1., 2., 1.)],
        [(.25, 3., 0., 0., 0., -1., 2., -1., 2., 1.)], [(.25, 0., 0., 0., 2.5, -1., 2., -1., 2., 1.)],
        [SHORT, (.25, 0., 0., 0., 0., -1., 2., -1., 2., math.inf)], [(.25, 0., 0., 0., 0., -1., 2., -1., 2., 0.), LEVEL],
        [LEVEL, (1., 0., 0., 0., 0., -1., 1., -1., 1., 1e9)], [(1., 2., 0., 0., 0., -1., 1., -1., 1., 1.)],
        # A duration that stands alone and is a binary64 number: the answer alone, and passed over beside a joint
        # that needs longer.
        [SOLO], [SOLO, STILL], [SOLO, SHORT], [SOLO, GAP], [SOLO, LEVEL, SHORT],
        # One that is no binary64 number: no request has it, so it is passed over also where the joint is alone.
        [ALONE], [ALONE, STILL], [ALONE, SHORT], [ALONE, GAP], [ALONE, LEVEL], [ALONE, SOLO], [ALONE, THIRD, SHORT],
    ]
    count = 0

    def named(joints, variants):
        nonlocal count
        name = f"d{count}"
        count += 1
        yield name, joints
        if variants and joints:
            yield name + "~mirror", [mirror(joint) for joint in joints]
            if len(joints) > 1:
                yield name + "~perm", joints[1:] + joints[:1]
                if len(joints) > 2:
                    yield name + "~perm~mirror", [mirror(joint) for joint in reversed(joints)]

    for joints in by_hand:
        yield from named(joints, True)
    while count < n:
        size = rng.choice((1, 2, 2, 3, 3, 4))
        kind = rng.random()
        if kind < .15:
            joints = [level_joint(rng) for _ in range(size)]
        elif kind < .3:
            # A joint whose durations have a gap, beside joints of moderate limits.
            joints = [rng.choice((GAP, mirror(GAP), THIRD))] + [rng.choice((plain_joint, level_joint))(rng)
                                                                for _ in range(size - 1)]
            rng.shuffle(joints)
        elif kind < .6:
            joints = [rng.choice((plain_joint, plain_joint, level_joint))(rng) for _ in range(size)]
        else:
            joints = [rng.choice((lambda _: rng.choice(pool), lambda _: rng.choice(pool), plain_joint, level_joint))(rng)
                      for _ in range(size)]
        yield from named(joints, count % 4 == 0)


def text(numbers):
    return " ".join(map(repr, numbers))


def write_cases(*args):
    for name, joints in cases(*map(int, args)):
        print(f"{name} {KIND} {len(joints)} {text(x for joint in joints for x in joint)}".rstrip())


# --- files -----------------------------------------------------------------------------------------------

def read_case(words):
    kind, count, *numbers = words
    values = list(map(float, numbers))
    assert kind == KIND and len(values) == 10 * int(count), "bad case"
    return [tuple(values[i:i + 10]) for i in range(0, len(values), 10)]


def read_cases(path):
    return rowcheck.read_cases(path, read_case)


def read_results(path):
    found = {}
    for lineno, (name, *words) in rows(path):
        assert name not in found, f"{path}:{lineno}: repeated row {name}"
        found[name] = words
    return found


def program_text(t):
    """A duration as the program prints it, `{:.16e}`: it reads back as the same binary64 number."""
    digits, exponent = f"{t:.16e}".split("e")
    return f"{digits}e{int(exponent)}"


def joint_rows(case_path, result_path):
    """A `fixeddirectional` request for each joint of each case that has a duration in its row."""
    results = read_results(result_path)
    for name, joints in read_cases(case_path).items():
        words = results.get(name, [])
        if len(words) < 3 or words[0] not in ("ok", UNDECIDED):
            continue
        try:
            t = duration(words[2])
        except (ValueError, AssertionError):
            continue
        for i, joint in enumerate(joints):
            yield f"{name}:{i} {single.KIND} {text(joint)} {program_text(t)}"


def equal_rows(case_path):
    """The cases whose joints all have the same limit in both directions, as `movinggeneral` requests."""
    for name, joints in read_cases(case_path).items():
        if all(map(same_limits, joints)):
            numbers = text(x for joint in joints for x in (*joint[:5], joint[6], joint[8], joint[9]))
            yield f"{name} movinggeneral {len(joints)} {numbers}".rstrip()


def judge(case_path, result_path, joint_path, equal_path):
    """The first failure as a string, or None, and the counts."""
    cases_, results = read_cases(case_path), read_results(result_path)
    singles, references = read_results(joint_path), read_results(equal_path)
    seen, ends = Counter(), {}
    if not cases_:
        return "no cases", seen
    for name in results:
        if name not in cases_:
            return f"{name}: a row for no case", seen
    for name, joints in cases_.items():
        if name not in results:
            return f"{name}: no result", seen
        words = results[name]
        answers = [singles.get(f"{name}:{i}") for i in range(len(joints))]
        try:
            status = check_line(joints, words, None if None in answers else answers, references.get(name), seen)
        except rowcheck.WRONG as error:
            return f"{name}: {error}", seen
        seen[status] += 1
        ends[name] = status, (float(words[2]) if status in ("ok", UNDECIDED) else None)
        first = name.split("~")[0]
        if first != name:
            if first not in ends:
                return f"{name}: no case {first} before it", seen
            if ends[name] != ends[first]:
                return f"{name}: {ends[name]}, and {first} has {ends[first]}", seen
            seen["variants"] += 1
    return None, seen


def check(case_path, result_path, joint_path, equal_path):
    failure, seen = judge(case_path, result_path, joint_path, equal_path)
    print(f"{seen['ok']} answered, {seen[TOO_LONG]} too long, {seen[UNDECIDED]} undecided, {seen[INVALID]} invalid, "
          f"{seen['equal limits']} with equal limits the same as movinggeneral, {seen['variants']} permuted or "
          f"mirrored with the same duration; {seen['gaps']} gaps and {seen['marks']} marks examined")
    if failure:
        print(f"FAIL {failure}")
    return failure is None


def write(lines):
    for line in lines:
        print(line)


if __name__ == "__main__":
    rowcheck.command(__doc__, {"cases": (write_cases, 0, 2), "joints": (lambda *a: write(joint_rows(*a)), 2, 2),
                               "equal": (lambda *a: write(equal_rows(*a)), 1, 1), "check": (check, 4, 4)})
