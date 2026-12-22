"""Reference checker for many-axis synchronization modes (spec/many-axes-modes.md).

The reference is written from the spec alone.  All arithmetic on inputs is
exact (binary64 inputs become Fractions, the exact reals they encode) and
all interval enclosures below are rational intervals.  Algebraic times (one
axis optima and envelope-contact roots) are represented by rational
polynomials with exact Sturm root isolation, optionally mapped by a rational
function or a square root, and are refined until a comparison is decided.

    python tests/modes.py                    # self-tests
    python tests/modes.py cases > build/cases_modes.txt
    docker compose run --rm -T ruckig < build/cases_modes.txt > build/ruckig_modes.txt
    python tests/modes.py check build/cases_modes.txt build/ruckig_modes.txt --strict

Result lines are

    id code duration reported [3*n end states at T] extra m (t 3*n states)*

where the extra samples are required and must include `t = 0` and, when
`T > 0`, an interior `0 < t < T`.  `reported` is one of `none`, `scalar`,
`fallback`, `axis=k` (lowest invalid axis, zero based), `-`, or `unreported`
(Ruckig has no report field).  A successful code is 0 or 1; errors are -100
(invalid input), -101 (trajectory too long), -111 (synchronization
calculation).  Reference crashes and unsupported cases are reported as
unjudged and make a check fail visibly.
"""

import argparse
import functools
import math
import random
from fractions import Fraction

# ---------------------------------------------------------------------------
# Exact rational arithmetic, rational intervals, square roots, real roots
# ---------------------------------------------------------------------------

ABS_UNDERFLOW = Fraction(1, 2 ** 1074)
FLOOR = Fraction(1, 10 ** 8)
U_EXACT = Fraction(1, 2 ** 53)
REL52 = Fraction(1, 2 ** 52)
ETA = ABS_UNDERFLOW
REL_TOL = 1000 * Fraction(1, 2 ** 52)
ABSOLUTE_END_TOL = FLOOR
TAU = Fraction(1, 10 ** 12)
MAX_TIME = Fraction(7000)
LAST_UNJUDGED = 0


class NoMotion(Exception):
    """No within-limit motion exists for any duration."""


class Undecided(Exception):
    """The reference could not decide (reported as unjudged)."""


def _tight_interval(real, rel=REL_TOL, start_bits=120, max_bits=16384):
    """Interval enclosure refined relative to its value, or Undecided."""
    if isinstance(real, Fraction):
        return real, real
    if getattr(real, "exact", None) is not None:
        return real.exact, real.exact
    bits = start_bits
    while bits <= max_bits:
        lo, hi = real.interval(bits)
        mid = (lo + hi) / 2
        if hi == lo:
            return lo, hi
        if lo == hi == 0:
            return lo, hi
        scale = abs(mid)
        if scale == 0:
            target = Fraction(1, 2 ** 1074)
        else:
            target = max(rel * scale / 128, Fraction(1, 2 ** 1074))
        if hi - lo <= target:
            return lo, hi
        bits *= 2
    raise Undecided("interval refinement did not converge")


class ExpectedUnjudged:
    """The reference cannot judge this case (not an expected result)."""

    def __init__(self, reason):
        self.reason = reason

ERROR_INVALID = -100
ERROR_DURATION = -101
ERROR_SYNC = -111


def frac(x):
    """Exact binary64 value of a number or token (NaN/inf are not Fractions)."""
    if isinstance(x, Fraction):
        return x
    return Fraction(float(x))


def _sqrt_bounds_exact(q, bits=64):
    """Outward rational interval [lo, hi] for sqrt(q), q >= 0."""
    q = Fraction(q)
    if q < 0:
        raise ValueError("sqrt of negative")
    if q == 0:
        return Fraction(0), Fraction(0)
    n, d = q.numerator, q.denominator
    sn, sd = math.isqrt(n), math.isqrt(d)
    if sn * sn == n and sd * sd == d:
        root = Fraction(sn, sd)
        return root, root
    # Approximate exponent of sqrt(q) to choose a relative precision scale.
    e = (n.bit_length() - d.bit_length()) // 2
    k = max(0, bits - e + 2)
    scaled = (n << (2 * k)) // d
    s = math.isqrt(scaled)
    lo = Fraction(s, 1 << k)
    hi = Fraction(s + 1, 1 << k)
    # Guard against the floor division by d losing the last unit.
    while hi * hi < q:
        s += 1
        hi = Fraction(s, 1 << k)
    return lo, hi


_SQRT_CACHE = {}


def sqrt_interval(q, bits=64):
    key = (q, bits)
    got = _SQRT_CACHE.get(key)
    if got is None:
        got = _sqrt_bounds_exact(q, bits)
        _SQRT_CACHE[key] = got
    return got


def iv_add(a, b):
    return a[0] + b[0], a[1] + b[1]


def iv_neg(a):
    return -a[1], -a[0]


def iv_sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def iv_mul(a, b):
    xs = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return min(xs), max(xs)


def iv_div(a, b):
    if b[0] <= 0 <= b[1]:
        raise ZeroDivisionError("interval contains zero")
    inv = (Fraction(1, b[1]), Fraction(1, b[0]))
    return iv_mul(a, inv)


# Polynomials: tuples of Fractions, low degree first: c0 + c1 x + ...
def ptrim(p):
    p = list(map(Fraction, p))
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return tuple(p)


def pval(p, x):
    y = Fraction(0)
    for c in reversed(p):
        y = y * x + c
    return y


def pderiv(p):
    return ptrim([p[i] * i for i in range(1, len(p))] or [Fraction(0)])


def pdivmod(a, b):
    a, b = list(ptrim(a)), ptrim(b)
    if b == (0,):
        raise ZeroDivisionError
    if len(a) < len(b):
        return (Fraction(0),), tuple(a)
    q = [Fraction(0)] * (len(a) - len(b) + 1)
    for k in range(len(a) - len(b), -1, -1):
        c = a[k + len(b) - 1] / b[-1]
        q[k] = c
        for j in range(len(b)):
            a[k + j] -= c * b[j]
    return ptrim(q), ptrim(a)


def pmul(a, b):
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return ptrim(out)


def pgcd(a, b):
    a, b = ptrim(a), ptrim(b)
    while b != (0,):
        _, r = pdivmod(a, b)
        a, b = b, r
    if a == (0,):
        return (Fraction(0),)
    return ptrim([c / a[-1] for c in a])


def psquarefree(p):
    p = ptrim(p)
    if len(p) <= 1:
        return p
    g = pgcd(p, pderiv(p))
    q, _ = pdivmod(p, g)
    return ptrim([c / q[-1] for c in q])


def pdiv_linear(p, root):
    """Divide p by (x - root); root is a root of p."""
    p = list(ptrim(p))
    n = len(p) - 1
    q = [Fraction(0)] * n
    carry = Fraction(0)
    for k in range(n - 1, -1, -1):
        carry = p[k + 1] + carry * root
        q[k] = carry
    assert p[0] + carry * root == 0
    return ptrim(q)


def sturm_sequence(q):
    seq = [ptrim(q), pderiv(q)]
    while seq[-1] != (0,):
        _, r = pdivmod(seq[-2], seq[-1])
        if r == (0,):
            break
        seq.append(ptrim([-c for c in r]))
    return seq


def sturm_variations(seq, x):
    signs = []
    for p in seq:
        v = pval(p, x)
        if v > 0:
            signs.append(1)
        elif v < 0:
            signs.append(-1)
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


class AlgRoot:
    """A real root of a squarefree rational polynomial, in a rational bracket."""

    def __init__(self, poly, lo, hi):
        self.poly = psquarefree(poly)
        self.lo = Fraction(lo)
        self.hi = Fraction(hi)
        self.exact = None
        if self.lo == self.hi:
            self.exact = self.lo
        else:
            fl, fh = pval(self.poly, self.lo), pval(self.poly, self.hi)
            if fl == 0:
                self.exact = self.lo
            elif fh == 0:
                self.exact = self.hi
            elif fl * fh > 0:
                raise ValueError("bracket does not isolate a simple root")

    def refine_to(self, bits):
        if self.exact is not None:
            return self.exact, self.exact
        target = max(Fraction(1), abs(self.lo), abs(self.hi)) / (1 << bits)
        while self.hi - self.lo > target:
            mid = (self.lo + self.hi) / 2
            v = pval(self.poly, mid)
            if v == 0:
                self.exact = self.lo = self.hi = mid
                return mid, mid
            vlo = pval(self.poly, self.lo)
            if (vlo < 0) != (v < 0):
                self.hi = mid
            else:
                self.lo = mid
        return self.lo, self.hi

    def interval(self, bits):
        return self.refine_to(bits)


def isolate_roots(poly, lo, hi):
    """All distinct real roots of poly in closed [lo, hi] as Fraction/AlgRoot."""
    p = psquarefree(ptrim(poly))
    lo, hi = Fraction(lo), Fraction(hi)
    if p == (0,) or len(p) <= 1:
        return []
    if lo == hi:
        return [lo] if pval(p, lo) == 0 else []
    out = []
    # Remove exact rational roots at the interval ends.
    if pval(p, lo) == 0:
        out.append(lo)
        p = pdiv_linear(p, lo)
    if len(p) > 1 and pval(p, hi) == 0:
        out.append(hi)
        p = pdiv_linear(p, hi)
    if len(p) <= 1:
        return out

    def rec(q, a, b):
        if len(q) <= 1:
            return []
        if pval(q, a) == 0 or pval(q, b) == 0:
            raise ValueError("endpoint root leaked into isolation")
        seq = sturm_sequence(q)
        count = sturm_variations(seq, a) - sturm_variations(seq, b)
        if count <= 0:
            return []
        if count == 1:
            return [AlgRoot(q, a, b)]
        mid = (a + b) / 2
        if pval(q, mid) == 0:
            # Exact rational root inside; factor it out and recurse on both sides.
            rest = pdiv_linear(q, mid)
            return ([mid] + rec(rest, a, mid) + rec(rest, mid, b))
        return rec(q, a, mid) + rec(q, mid, b)

    return out + rec(p, lo, hi)


class Real:
    """Base class for an exactly represented real number with rational enclosures."""

    exact = None

    def interval(self, bits=64):
        raise NotImplementedError

    def approx(self, bits=80):
        lo, hi = self.interval(bits)
        return (lo + hi) / 2

    def as_float(self):
        try:
            lo, hi = _tight_interval(self, start_bits=80)
            return float((lo + hi) / 2)
        except Exception:
            return float(self.approx(400))


class Exact(Real):
    def __init__(self, value):
        self.exact = Fraction(value)

    def interval(self, bits=0):
        return self.exact, self.exact

    def __repr__(self):
        return f"Exact({self.exact})"


class SqrtVal(Real):
    """c + k * sqrt(q)."""

    def __init__(self, c, k, q):
        self.c = Fraction(c)
        self.k = Fraction(k)
        self.q = Fraction(q)
        if self.q < 0:
            raise ValueError("negative radicand")
        if self.k == 0 or self.q == 0:
            self.exact = self.c
        else:
            lo, hi = sqrt_interval(self.q, 2)
            if lo == hi:
                self.exact = self.c + self.k * lo

    def interval(self, bits=64):
        if self.exact is not None:
            return self.exact, self.exact
        lo, hi = sqrt_interval(self.q, bits)
        if self.k >= 0:
            return self.c + self.k * lo, self.c + self.k * hi
        return self.c + self.k * hi, self.c + self.k * lo

    def __repr__(self):
        return f"SqrtVal({self.c} + {self.k}*sqrt({self.q}))"


class MapRoot(Real):
    """A rational function num(root)/den(root) of an AlgRoot."""

    def __init__(self, root, num, den=(Fraction(1),)):
        self.root = root
        self.num = ptrim(num)
        self.den = ptrim(den)
        self.exact = None
        if isinstance(root, Fraction):
            self.root_exact = True
            v = pval(self.num, root) / pval(self.den, root)
            self.exact = v
        else:
            self.root_exact = False
            # A linear map of a rational root is rational once the root is found.
            if root.exact is not None:
                self.exact = pval(self.num, root.exact) / pval(self.den, root.exact)

    def interval(self, bits=64):
        if self.exact is not None:
            return self.exact, self.exact
        if self.root_exact:
            raise AssertionError
        xlo, xhi = self.root.interval(bits)
        if self.root.exact is not None:
            self.exact = pval(self.num, self.root.exact) / pval(self.den, self.root.exact)
            return self.exact, self.exact
        # Polynomial interval by Horner with exact rational endpoints.
        def poly_iv(p, x):
            y = (p[-1], p[-1])
            for c in reversed(p[:-1]):
                y = iv_add(iv_mul(y, x), (c, c))
            return y
        n = poly_iv(self.num, (xlo, xhi))
        d = poly_iv(self.den, (xlo, xhi))
        if d[0] <= 0 <= d[1]:
            # Refine the root until the denominator's sign is decided.
            if bits < 512:
                return self.interval(bits + 24)
            raise ZeroDivisionError("denominator interval contains zero")
        return iv_div(n, d)


class RadVal(Real):
    """c + sum(coeff_i * sqrt(q_i)) with nonnegative rational radicands."""

    def __init__(self, c, terms):
        self.c = Fraction(c)
        acc = {}
        for coeff, q in terms:
            coeff, q = Fraction(coeff), Fraction(q)
            if q < 0:
                raise ValueError("negative radicand")
            if coeff == 0 or q == 0:
                continue
            acc[q] = acc.get(q, Fraction(0)) + coeff
        self.terms = tuple((coeff, q) for q, coeff in acc.items() if coeff != 0)
        if not self.terms:
            self.exact = self.c
        else:
            # Combine terms with perfect-square radicands into the rational part.
            rest = []
            c = self.c
            for coeff, q in self.terms:
                lo, hi = sqrt_interval(q, 2)
                if lo == hi:
                    c += coeff * lo
                else:
                    rest.append((coeff, q))
            self.c = c
            self.terms = tuple(rest)
            if not self.terms:
                self.exact = c

    def interval(self, bits=64):
        if self.exact is not None:
            return self.exact, self.exact
        lo = hi = self.c
        for coeff, q in self.terms:
            slo, shi = sqrt_interval(q, bits)
            if coeff >= 0:
                lo += coeff * slo
                hi += coeff * shi
            else:
                lo += coeff * shi
                hi += coeff * slo
        return lo, hi

    def __repr__(self):
        return f"RadVal({self.c}, {self.terms})"


def _sign_fraction(x):
    return (x > 0) - (x < 0)


def _scale_poly(coeffs, c):
    c = Fraction(c)
    return [Fraction(a) * (c ** i) for i, a in enumerate(coeffs)]


def _sign_a_plus_b_sqrt(A, B, q):
    A, B, q = Fraction(A), Fraction(B), Fraction(q)
    if B == 0 or q == 0:
        return _sign_fraction(A)
    if A == 0:
        return _sign_fraction(B)
    if (A > 0) == (B > 0):
        return _sign_fraction(A)
    diff = A * A - B * B * q
    if diff == 0:
        return 0
    return _sign_fraction(A) if diff > 0 else _sign_fraction(B)


def _sign_two_roots(A, B, C, D, q1, q2):
    """Sign of A + B*sqrt(q1) + C*sqrt(q2) + D*sqrt(q1*q2)."""
    X = _sign_a_plus_b_sqrt(A, B, q1)
    Y = _sign_a_plus_b_sqrt(C, D, q1)
    if Y == 0:
        return X
    if X == 0:
        return Y
    if X == Y:
        return X
    diff = _sign_a_plus_b_sqrt(A * A + B * B * q1 - q2 * (C * C + D * D * q1),
                               2 * A * B - 2 * q2 * C * D, q1)
    if diff == 0:
        return 0
    return X if diff > 0 else Y


def _poly_interval_eval(poly, lo, hi):
    y = (poly[-1], poly[-1])
    x = (lo, hi)
    for c in reversed(poly[:-1]):
        y = iv_add(iv_mul(y, x), (c, c))
    return y


def _algroot_sign_poly(root, poly):
    poly = ptrim(poly)
    if poly == (0,):
        return 0
    if len(poly) == 1:
        return _sign_fraction(poly[0])
    if getattr(root, "exact", None) is not None:
        return _sign_fraction(pval(poly, root.exact))
    if isinstance(root, Fraction):
        return _sign_fraction(pval(poly, root))
    g = pgcd(root.poly, poly)
    if len(g) > 1 and isolate_roots(g, root.lo, root.hi):
        return 0
    bits = 64
    while bits <= 8192:
        root.refine_to(bits)
        lo, hi = root.lo, root.hi
        y = _poly_interval_eval(poly, lo, hi)
        if y[0] > 0:
            return 1
        if y[1] < 0:
            return -1
        bits *= 2
    raise Undecided("algebraic root sign did not resolve")


def real_sign_poly(coeffs, val):
    """Exact sign of a rational polynomial at a Real/Fraction value."""
    coeffs = [Fraction(c) for c in coeffs]
    if isinstance(val, Fraction):
        return _sign_fraction(pval(coeffs, val))
    if isinstance(val, ScaleVal):
        return real_sign_poly(_scale_poly(coeffs, val.c), val.value)
    if isinstance(val, Exact) or getattr(val, "exact", None) is not None:
        return _sign_fraction(pval(coeffs, val.exact))
    if isinstance(val, SqrtVal):
        if val.exact is not None:
            return _sign_fraction(pval(coeffs, val.exact))
        A = B = Fraction(0)
        c, k, q = val.c, val.k, val.q
        for coef in reversed(coeffs):
            # multiply (A + B sqrt q) by (c + k sqrt q)
            A, B = A * c + B * k * q + coef, A * k + B * c
        return _sign_a_plus_b_sqrt(A, B, q)
    if isinstance(val, RadVal):
        if val.exact is not None:
            return _sign_fraction(pval(coeffs, val.exact))
        terms = val.terms
        if len(terms) == 1:
            k, q = terms[0]
            A = B = Fraction(0)
            for coef in reversed(coeffs):
                A, B = A * val.c + B * k * q + coef, A * k + B * val.c
            return _sign_a_plus_b_sqrt(A, B, q)
        if len(terms) == 2:
            (k1, q1), (k2, q2) = terms
            A = B = C = D = Fraction(0)
            c = val.c
            for coef in reversed(coeffs):
                nA = A * c + B * k1 * q1 + C * k2 * q2 + coef
                nB = A * k1 + B * c + D * k2 * q2
                nC = A * k2 + C * c + D * k1 * q1
                nD = B * k2 + C * k1 + D * c
                A, B, C, D = nA, nB, nC, nD
            return _sign_two_roots(A, B, C, D, q1, q2)
        raise Undecided("too many square-root terms")
    if isinstance(val, MapRoot):
        if val.exact is not None:
            return _sign_fraction(pval(coeffs, val.exact))
        root = val.root
        num, den = val.num, val.den
        if root.exact is not None:
            x = root.exact
            return _sign_fraction(pval(coeffs, pval(num, x) / pval(den, x)))
        deg = len(coeffs) - 1
        # P(N/D) = sum c_i N^i D^(d-i) / D^d
        n_pows = [ptrim([Fraction(1)])]
        d_pows = [ptrim([Fraction(1)])]
        for _ in range(deg):
            n_pows.append(pmul(n_pows[-1], num))
            d_pows.append(pmul(d_pows[-1], den))
        total = (Fraction(0),)
        for i, c in enumerate(coeffs):
            if c == 0:
                continue
            term = pmul(n_pows[i], d_pows[deg - i])
            term = tuple(x * c for x in term)
            total = ppadd(total, term)
        sn = _algroot_sign_poly(root, ptrim(total))
        sd = _algroot_sign_poly(root, ptrim(den))
        if sd == 0:
            raise ZeroDivisionError("MapRoot denominator is zero")
        if sn == 0:
            return 0
        return sn * (sd if deg % 2 else 1)
    if isinstance(val, AlgRoot):
        return _algroot_sign_poly(val, coeffs)
    raise Undecided(f"cannot sign polynomial at {type(val).__name__}")


def _structural_equal(a, b):
    if isinstance(a, ScaleVal) and isinstance(b, ScaleVal):
        return a.c == b.c and _structural_equal(a.value, b.value)
    if isinstance(a, Exact) or isinstance(b, Exact):
        ea = a.exact if getattr(a, "exact", None) is not None else None
        eb = b.exact if getattr(b, "exact", None) is not None else None
        return ea is not None and eb is not None and ea == eb
    if getattr(a, "exact", None) is not None or getattr(b, "exact", None) is not None:
        return (getattr(a, "exact", None) is not None
                and getattr(b, "exact", None) is not None
                and a.exact == b.exact)
    if isinstance(a, SqrtVal) and isinstance(b, SqrtVal):
        return a.c == b.c and a.k == b.k and a.q == b.q
    if isinstance(a, RadVal) and isinstance(b, RadVal):
        return (a.c == b.c
                and sorted(a.terms) == sorted(b.terms))
    if isinstance(a, MapRoot) and isinstance(b, MapRoot):
        if isinstance(a.root, AlgRoot) and isinstance(b.root, AlgRoot):
            if a.root.poly != b.root.poly:
                return False
            if not (a.root.lo <= b.root.hi and b.root.lo <= a.root.hi):
                return False
            num = ppsub(pmul(a.num, b.den), pmul(b.num, a.den))
            return _algroot_sign_poly(a.root, ptrim(num)) == 0
        return False
    return False


def compare_values_exact(a, b):
    """-1/0/1 comparison of two Reals; Undecided if unresolved."""
    if _structural_equal(a, b):
        return 0
    if getattr(a, "exact", None) is not None and getattr(b, "exact", None) is not None:
        return _sign_fraction(a.exact - b.exact)
    bits = 64
    while bits <= 2048:
        alo, ahi = a.interval(bits)
        blo, bhi = b.interval(bits)
        if ahi < blo:
            return -1
        if bhi < alo:
            return 1
        bits *= 2
    raise Undecided("comparison of two algebraic values did not resolve")


def _rational_between(a, b):
    """A rational strictly between distinct Reals a < b."""
    bits = 64
    while bits <= 2048:
        alo, ahi = a.interval(bits)
        blo, bhi = b.interval(bits)
        if ahi < blo:
            q = (ahi + blo) / 2
            if ahi < q < blo:
                return q
        bits *= 2
    raise Undecided("could not find rational between durations")


def compare_reals(a, b, start_bits=40, max_bits=400):
    """Compare a and b: -1, 0, or 1.  Overlapping intervals count as equal at max."""
    if a.exact is not None and b.exact is not None:
        return (a.exact > b.exact) - (a.exact < b.exact)
    bits = start_bits
    while True:
        alo, ahi = a.interval(bits)
        blo, bhi = b.interval(bits)
        if ahi < blo:
            return -1
        if bhi < alo:
            return 1
        if bits >= max_bits:
            # Both enclosures share points; for our algebraic numbers this means
            # they are equal to the refined precision.
            return 0
        bits = min(bits * 2, max_bits)


def max_real(values):
    if not values:
        return None
    best = values[0]
    for v in values[1:]:
        if compare_reals(v, best) > 0:
            best = v
    return best


# ---------------------------------------------------------------------------
# A few expression helpers over an algebraic root
# ---------------------------------------------------------------------------

def rconst(c):
    return (ptrim([Fraction(c)]), (Fraction(1),))


def rvar():
    return ((Fraction(0), Fraction(1)), (Fraction(1),))


def ppadd(a, b):
    n = max(len(a), len(b))
    out = [Fraction(0)] * n
    for i in range(len(a)):
        out[i] += a[i]
    for i in range(len(b)):
        out[i] += b[i]
    return ptrim(out)


def ppsub(a, b):
    n = max(len(a), len(b))
    out = [Fraction(0)] * n
    for i in range(len(a)):
        out[i] += a[i]
    for i in range(len(b)):
        out[i] -= b[i]
    return ptrim(out)


def r_add(a, b):
    an, ad = a
    bn, bd = b
    return (ppadd(pmul(an, bd), pmul(bn, ad)), pmul(ad, bd))


def r_sub(a, b):
    an, ad = a
    bn, bd = b
    return (ppsub(pmul(an, bd), pmul(bn, ad)), pmul(ad, bd))


def r_mul(a, b):
    return (pmul(a[0], b[0]), pmul(a[1], b[1]))


def r_div(a, b):
    return (pmul(a[0], b[1]), pmul(a[1], b[0]))


def r_scale(a, c):
    return (ptrim([x * Fraction(c) for x in a[0]]), a[1])


def r_eval(root, expr):
    num, den = expr
    if root is None:
        return Exact(num[0] / den[0])
    if isinstance(root, Fraction):
        return Exact(pval(num, root) / pval(den, root))
    return MapRoot(root, num, den)


def expr_ge_zero(val, max_bits=400):
    """Whether an algebraic value is >= 0, refined to max_bits for equality."""
    if isinstance(val, Fraction):
        return val >= 0
    if val.exact is not None:
        return val.exact >= 0
    bits = 40
    while True:
        lo, hi = val.interval(bits)
        if lo >= 0:
            return True
        if hi < 0:
            return False
        if bits >= max_bits:
            # The value is zero up to arbitrary refinement: a closed boundary.
            return hi >= 0
        bits = min(bits * 2, max_bits)


def expr_le_const(val, c):
    """Whether an algebraic value is <= c."""
    bits = 40
    while True:
        lo, hi = val.interval(bits)
        if hi <= c:
            return True
        if lo > c:
            return False
        if bits >= 400:
            return lo <= c
        bits = min(bits * 2, 400)


class ScaleVal(Real):
    """c * value with c > 0."""

    def __init__(self, value, c):
        self.value = value
        self.c = Fraction(c)
        if self.c <= 0:
            raise ValueError("positive scale expected")
        if self.exact is None and value.exact is not None:
            self.exact = value.exact * self.c

    def interval(self, bits=64):
        if self.exact is not None:
            return self.exact, self.exact
        lo, hi = self.value.interval(bits)
        return lo * self.c, hi * self.c


def rad_add(a, b):
    return RadVal(a.c + b.c, list(a.terms) + list(b.terms))


def rad_scale(a, k):
    k = Fraction(k)
    return RadVal(a.c * k, [(coeff * k, q) for coeff, q in a.terms])


# ---------------------------------------------------------------------------
# One-axis feasible-duration problems, one per combination of control/limits
# ---------------------------------------------------------------------------

class PStateProblem:
    """Acceleration-limited position control (j_max = +inf), exact rationals."""

    kind = "pstate"

    def __init__(self, D, v0, vf, V, A):
        self.D, self.v0, self.vf, self.V, self.A = map(Fraction, (D, v0, vf, V, A))
        self._cache = {}
        self.t_star, self.blocked_t2 = self._optimal_and_boundaries()
        self.boundaries = [self.t_star]
        if self.blocked_t2 is not None:
            self.boundaries.append(self.blocked_t2)

    def _d_ramp(self):
        return (self.v0 + self.vf) * abs(self.vf - self.v0) / (2 * self.A)

    def _d_max(self, T, v0=None, vf=None):
        v0 = self.v0 if v0 is None else v0
        vf = self.vf if vf is None else vf
        V, A = self.V, self.A
        t_sat = (2 * V - v0 - vf) / A
        if T <= t_sat:
            return A * T * T / 4 + (v0 + vf) * T / 2 - (vf - v0) ** 2 / (4 * A)
        return V * T - ((V - v0) ** 2 + (V - vf) ** 2) / (2 * A)

    def _optimal_and_boundaries(self):
        D, v0, vf, V, A = self.D, self.v0, self.vf, self.V, self.A
        dr = self._d_ramp()
        t_min = abs(vf - v0) / A
        if D == dr:
            t_star = Exact(t_min)
        elif D > dr:
            d_sat_pos = (2 * V * V - v0 * v0 - vf * vf) / (2 * A)
            if D <= d_sat_pos:
                q = A * D + (v0 * v0 + vf * vf) / 2
                t_star = SqrtVal(-(v0 + vf) / A, Fraction(2) / A, q)
            else:
                t_star = Exact(D / V + ((V - v0) ** 2 + (V - vf) ** 2) / (2 * A * V))
        else:
            d_sat_neg = (v0 * v0 + vf * vf - 2 * V * V) / (2 * A)
            if D >= d_sat_neg:
                q = (v0 * v0 + vf * vf) / 2 - A * D
                t_star = SqrtVal((v0 + vf) / A, Fraction(2) / A, q)
            else:
                t_star = Exact(-D / V + ((V + v0) ** 2 + (V + vf) ** 2) / (2 * A * V))
        t2 = None
        half_sq = (v0 * v0 + vf * vf) / 2
        if v0 > 0 and vf > 0 and dr <= D < half_sq / A:
            t2 = SqrtVal((v0 + vf) / A, Fraction(2) / A, half_sq - A * D)
        elif v0 < 0 and vf < 0 and -half_sq / A < D <= dr:
            t2 = SqrtVal(-(v0 + vf) / A, Fraction(2) / A, half_sq + A * D)
        return t_star, t2

    def feasible_rational(self, T):
        T = Fraction(T)
        if T in self._cache:
            return self._cache[T]
        if T < abs(self.vf - self.v0) / self.A:
            ok = False
        else:
            dmin = -self._d_max(T, -self.v0, -self.vf)
            dmax = self._d_max(T)
            ok = dmin <= self.D <= dmax
        self._cache[T] = ok
        return ok

    def _dmax_poly_at(self, cand, v0, vf):
        V, A = self.V, self.A
        t_sat = (2 * V - v0 - vf) / A
        if real_sign_poly([-t_sat, Fraction(1)], cand) <= 0:
            return ptrim([-(vf - v0) ** 2 / (4 * A), (v0 + vf) / 2, A / 4])
        return ptrim([-((V - v0) ** 2 + (V - vf) ** 2) / (2 * A), V])

    def feasible_candidate_exact(self, cand):
        Tmin = abs(self.vf - self.v0) / self.A
        if real_sign_poly([-Tmin, Fraction(1)], cand) < 0:
            return False
        dmax = self._dmax_poly_at(cand, self.v0, self.vf)
        dmax_ref = self._dmax_poly_at(cand, -self.v0, -self.vf)
        dmax = list(dmax) + [Fraction(0)] * 3
        dmax_ref = list(dmax_ref) + [Fraction(0)] * 3
        dmax[0] -= self.D
        dmax_ref[0] += self.D
        return (real_sign_poly(dmax, cand) >= 0
                and real_sign_poly(dmax_ref, cand) >= 0)


class VStateProblem:
    """Jerk-limited velocity control from (v0, a0) to (vf, af)."""

    kind = "vstate"

    def __init__(self, v0, a0, vf, af, A, j):
        self.v0, self.a0, self.vf, self.af, self.A, self.j = map(
            Fraction, (v0, a0, vf, af, A, j))
        self._cache = {}
        self.t_star = self._t_star()
        self.boundaries = [self.t_star] + self._extra_boundaries()

    def _direct_branch(self):
        v0, a0, vf, af, j = self.v0, self.a0, self.vf, self.af, self.j
        lhs = 2 * j * (vf - v0)
        rhs = (a0 + af) * abs(af - a0)
        return 0 if lhs == rhs else (1 if lhs > rhs else -1)

    def _t_star(self):
        v0, a0, vf, af, A, j = self.v0, self.a0, self.vf, self.af, self.A, self.j
        branch = self._direct_branch()
        if branch == 0:
            return Exact(abs(af - a0) / j)
        if branch < 0:
            v0, a0, vf, af = -v0, -a0, -vf, -af
        dv = vf - v0
        q = j * dv + (a0 * a0 + af * af) / 2
        if q <= A * A:
            return SqrtVal(-(a0 + af) / j, Fraction(2) / j, q)
        return Exact(dv / A + ((A - a0) ** 2 + (A - af) ** 2) / (2 * j * A))

    def _g_roots(self, a0, af, dv):
        """All nonnegative roots of integral_G(T) = dv, as Reals (may be extra)."""
        A, j = self.A, self.j
        out = []
        # Unsaturated piece: peak ap = (a0 + af + j T)/2; ap^2 = j dv + (a0^2+af^2)/2.
        q = j * dv + (a0 * a0 + af * af) / 2
        if q >= 0:
            for sign in (1, -1):
                # T = (-(a0+af) + 2*sign*sqrt(q)) / j
                out.append(SqrtVal(-(a0 + af) / j, Fraction(2 * sign) / j, q))
        # Saturated piece: A T - ((A-a0)^2+(A-af)^2)/(2j) = dv.
        root = (dv + ((A - a0) ** 2 + (A - af) ** 2) / (2 * j)) / A
        out.append(Exact(root))
        # Piece boundary T_sat.
        out.append(Exact((2 * A - a0 - af) / j))
        return out

    def _extra_boundaries(self):
        dv = self.vf - self.v0
        roots = self._g_roots(self.a0, self.af, dv)
        roots += self._g_roots(-self.a0, -self.af, -dv)
        out = []
        for r in roots:
            lo, hi = r.interval(64)
            if hi < 0:
                continue
            # Keep only boundary candidates that this axis itself admits.
            if self.feasible_candidate(r):
                out.append(r)
        return out

    def _integral_g(self, T, a0=None, af=None):
        a0 = self.a0 if a0 is None else a0
        af = self.af if af is None else af
        A, j = self.A, self.j
        ap = (a0 + af + j * T) / 2
        if ap <= A:
            return (2 * ap * ap - a0 * a0 - af * af) / (2 * j)
        return A * T - ((A - a0) ** 2 + (A - af) ** 2) / (2 * j)

    def _g_poly_at(self, cand, a0, af):
        A, j = self.A, self.j
        t_sat = (2 * A - a0 - af) / j
        if real_sign_poly([-t_sat, Fraction(1)], cand) <= 0:
            return ptrim([-(af - a0) ** 2 / (4 * j), (a0 + af) / 2, j / 4])
        return ptrim([-((A - a0) ** 2 + (A - af) ** 2) / (2 * j), A])

    def feasible_rational(self, T):
        T = Fraction(T)
        if T in self._cache:
            return self._cache[T]
        if T < abs(self.af - self.a0) / self.j:
            ok = False
        else:
            dv = self.vf - self.v0
            g = self._integral_g(T)
            h = -self._integral_g(T, -self.a0, -self.af)
            ok = h <= dv <= g
        self._cache[T] = ok
        return ok

    def feasible_candidate_exact(self, cand):
        Tmin = abs(self.af - self.a0) / self.j
        if real_sign_poly([-Tmin, Fraction(1)], cand) < 0:
            return False
        dv = self.vf - self.v0
        g = list(self._g_poly_at(cand, self.a0, self.af))
        g += [Fraction(0)] * (3 - len(g))
        g[0] -= dv
        gref = list(self._g_poly_at(cand, -self.a0, -self.af))
        gref += [Fraction(0)] * (3 - len(gref))
        gref[0] += dv
        return real_sign_poly(g, cand) >= 0 and real_sign_poly(gref, cand) >= 0

    def feasible_candidate(self, cand):
        return problem_feasible_candidate(self, cand)


def problem_feasible_candidate(prob, cand):
    """Exact membership of algebraic cand in prob's closed feasible set."""
    if getattr(cand, "exact", None) is not None:
        r = prob.feasible_rational(cand.exact)
        return True if r is None else r
    if hasattr(prob, "feasible_candidate_exact"):
        return prob.feasible_candidate_exact(cand)
    bits = 48
    while True:
        lo, hi = cand.interval(bits)
        if lo == hi:
            r = prob.feasible_rational(lo)
            return True if r is None else r
        rlo = prob.feasible_rational(lo)
        rhi = prob.feasible_rational(hi)
        if rlo is True and rhi is True:
            return True
        if rlo is False and rhi is False:
            return False
        if bits >= 400:
            raise Undecided("candidate feasibility did not resolve")
        bits *= 2


class VelAccelProblem:
    """Acceleration-limited velocity control (j_max = +inf, af = 0)."""

    kind = "velaccel"

    def __init__(self, v0, vf, A):
        self.v0, self.vf, self.A = map(Fraction, (v0, vf, A))
        self.t_star = Exact(abs(self.vf - self.v0) / self.A)
        self.boundaries = [self.t_star]

    def feasible_rational(self, T):
        return Fraction(T) >= abs(self.vf - self.v0) / self.A

    def feasible_candidate_exact(self, cand):
        Tmin = abs(self.vf - self.v0) / self.A
        return real_sign_poly([-Tmin, Fraction(1)], cand) >= 0


class PJProblem:
    """Jerk-limited position control between arbitrary states."""

    kind = "pjgeneral"

    def __init__(self, D, v0, a0, vf, af, V, A, j):
        self.D, self.v0, self.a0, self.vf, self.af, self.V, self.A, self.j = map(
            Fraction, (D, v0, a0, vf, af, V, A, j))
        self._cache = {}
        # A failing settled-speed condition proves every within-limit motion
        # has duration strictly below the corresponding acceleration removal
        # time (limits-and-durations.md section 2; bounded feasible set).
        w0 = self.v0 + self.a0 * abs(self.a0) / (2 * self.j)
        wf = self.vf - self.af * abs(self.af) / (2 * self.j)
        bounds = []
        if abs(w0) > self.V and self.a0 != 0:
            bounds.append(abs(self.a0) / self.j)
        if abs(wf) > self.V and self.af != 0:
            bounds.append(abs(self.af) / self.j)
        self.directional_bound = min(bounds) if bounds else None
        contacts = []
        seen = []
        for sign in (1, -1):
            scaled_times = upper_times_exact(
                sign * self.D * self.j * self.j, sign * self.v0 * self.j,
                sign * self.a0, sign * self.vf * self.j, sign * self.af,
                self.V * self.j, self.A)
            for t in scaled_times:
                if isinstance(t, Fraction):
                    tval = Exact(t / self.j)
                elif t.exact is not None:
                    tval = Exact(t.exact / self.j)
                else:
                    tval = ScaleVal(t, Fraction(1) / self.j)
                lo, hi = tval.interval(80)
                if hi < 0:
                    continue
                contacts.append(tval)
        if self.directional_bound is not None:
            bound = Exact(self.directional_bound)
            contacts = [c for c in contacts
                        if compare_reals(c, bound, max_bits=240) < 0]
            contacts = [c for c in contacts if problem_feasible_candidate(self, c)]
        self.contacts = contacts
        if not contacts:
            raise NoMotion("no feasible contact times for pjgeneral axis")
        self.t_star = min_real(contacts)
        self._sorted_contacts = sorted(
            contacts, key=functools.cmp_to_key(
                lambda a, b: compare_reals(a, b, max_bits=320)))
        self.boundaries = [self.t_star]
        for c in contacts:
            if compare_reals(c, self.t_star, max_bits=240) >= 0:
                self.boundaries.append(c)

    def _upper_scaled_iv(self, t, v0s, a0, vfs, af, vs, a, bits=70):
        """Rational interval enclosing the scaled upper displacement U(t), or None."""
        j2 = None
        if t < abs(af - a0):
            return None
        l = v0s - a0 * a0 / 2
        r = vfs - af * af / 2

        def phases_at(b):
            p = min(a, (a0 + b) / 2)
            z = min(a, (t - b - af) / 2)
            h = b + a0 - 2 * p
            k = t - b - af - 2 * z
            return p, z, h, k

        def gap_at(b):
            p, z, h, k = phases_at(b)
            return l + p * p + p * h - (r + z * z + z * k)

        lo_b, hi_b = a0, t + af
        glo, ghi = gap_at(lo_b), gap_at(hi_b)
        if glo > 0 or ghi < 0:
            return None
        if glo == 0:
            blo = bhi = lo_b
        elif ghi == 0:
            blo = bhi = hi_b
        else:
            blo, bhi = lo_b, hi_b
            target = max(abs(t), abs(a0), abs(af)) / (1 << bits)
            while bhi - blo > target:
                mid = (blo + bhi) / 2
                if gap_at(mid) >= 0:
                    bhi = mid
                else:
                    blo = mid
        bmid = (blo + bhi) / 2
        p0, z0, h0, k0 = phases_at(bmid)
        m0 = l + p0 * p0 + p0 * h0

        def offset(base, acc):
            return base * acc + acc * acc * acc / 6

        # Cruise branch: a physical peak above the speed cap is shortened to cruise.
        if vs is not None and not (p0 <= 0 or z0 <= 0 or m0 <= vs):
            # Represent p and z as rational intervals; p_sqrt is a sqrt interval.
            p_iv, h_iv = self._shortened_values(l, p0, vs, a, bits + 40)
            z_iv, k_iv = self._shortened_values(r, z0, vs, a, bits + 40)
            if p_iv is None or z_iv is None:
                return None
            cruise = t - (2 * (p_iv[0] + z_iv[0]) + h_iv[0] + k_iv[0] + af - a0)
            # Use interval enclosure of cruise; reject only clearly negative.
            cruise_iv = (t - (2 * (p_iv[1] + z_iv[1]) + h_iv[1] + k_iv[1] + af - a0),
                         t - (2 * (p_iv[0] + z_iv[0]) + h_iv[0] + k_iv[0] + af - a0))
            cruise_tol = max(abs(t), abs(a0), abs(af)) / (1 << 70)
            if cruise_iv[1] < -cruise_tol:
                return None
            if cruise_iv[0] < 0:
                cruise_iv = (Fraction(0), max(cruise_iv[1], Fraction(0)))
            m_iv = (vs, vs)
            res = iv_mul(iv_add((vs, vs), (l, l)), iv_add(iv_scale(p_iv, 2), h_iv))
            res = iv_add(res, iv_mul(iv_add((vs, vs), (r, r)), iv_add(iv_scale(z_iv, 2), k_iv)))
            res = iv_scale(res, Fraction(1, 2))
            res = iv_add(res, iv_mul(m_iv, cruise_iv))
            res = iv_sub(res, (offset(l, a0), offset(l, a0)))
            res = iv_add(res, (offset(r, af), offset(r, af)))
            return res

        # Non-cruise: propagate the b bracket through phases and the U formula.
        b_iv = (blo, bhi)
        p_raw = ((a0 + blo) / 2, (a0 + bhi) / 2)
        p_iv = (min(a, p_raw[0]), min(a, p_raw[1]))
        z_raw = ((t - bhi - af) / 2, (t - blo - af) / 2)
        z_iv = (min(a, z_raw[0]), min(a, z_raw[1]))
        h_iv = iv_sub(iv_add(b_iv, (a0, a0)), iv_scale(p_iv, 2))
        k_iv = iv_sub(iv_sub((t, t), b_iv), iv_add((af, af), iv_scale(z_iv, 2)))
        p2 = iv_mul(p_iv, p_iv)
        m_iv = iv_add((l, l), iv_add(p2, iv_mul(p_iv, h_iv)))
        res = iv_mul(iv_add(m_iv, (l, l)), iv_add(iv_scale(p_iv, 2), h_iv))
        res = iv_add(res, iv_mul(iv_add(m_iv, (r, r)), iv_add(iv_scale(z_iv, 2), k_iv)))
        res = iv_scale(res, Fraction(1, 2))
        res = iv_sub(res, (offset(l, a0), offset(l, a0)))
        res = iv_add(res, (offset(r, af), offset(r, af)))
        return res

    def _shortened_values(self, base, peak, vs, a, bits=64):
        d = vs - base
        if d < 0:
            return None, None
        if d <= a * a:
            slo, shi = sqrt_interval(d, bits)
            return (slo, shi), (Fraction(0), Fraction(0))
        hold = (d - a * a) / a
        return (a, a), (hold, hold)

    def _bounds_scaled_iv(self, t, bits=70):
        # Return (L_iv, U_iv) in scaled displacement units, or None if no profile.
        ts = t * self.j
        v0s = self.v0 * self.j
        vfs = self.vf * self.j
        vs = self.V * self.j
        upper = self._upper_scaled_iv(ts, v0s, self.a0, vfs, self.af, vs, self.A, bits)
        if upper is None:
            return None
        ref = self._upper_scaled_iv(ts, -v0s, -self.a0, -vfs, -self.af, vs, self.A, bits)
        if ref is None:
            return None
        lower = (-ref[1], -ref[0])
        return lower, upper

    def _feasible_bits(self, t, bits):
        D, v0, a0, vf, af, V, A, j = (
            self.D, self.v0, self.a0, self.vf, self.af, self.V, self.A, self.j)
        if t == 0:
            return D == 0 and v0 == vf and a0 == af
        if t < abs(af - a0) / j:
            return False
        Ds = D * j * j
        bounds = self._bounds_scaled_iv(t, bits)
        if bounds is None:
            return False
        lower, upper = bounds
        up = iv_sub(upper, (Ds, Ds))
        lo = iv_sub((Ds, Ds), lower)
        if up[1] < 0 or lo[1] < 0:
            return False
        if up[0] > 0 and lo[0] > 0:
            return True
        return None

    def feasible_candidate_exact(self, cand):
        if self.directional_bound is not None:
            if real_sign_poly([-self.directional_bound, Fraction(1)], cand) >= 0:
                return False
        prev = None
        for c in self._sorted_contacts:
            cmp = compare_values_exact(cand, c)
            if cmp == 0:
                return True
            if cmp < 0:
                if prev is None:
                    return False
                q = _rational_between(prev, cand)
                r = self.feasible_rational(q)
                if r is None:
                    raise Undecided("PJ feasibility at an interval sample")
                return bool(r)
            prev = c
        # cand is above every contact.
        if prev is None:
            return False
        if self.directional_bound is not None:
            if real_sign_poly([-self.directional_bound, Fraction(1)], cand) >= 0:
                return False
        q = _rational_between(prev, cand)
        r = self.feasible_rational(q)
        if r is None:
            raise Undecided("PJ feasibility at an interval sample")
        return bool(r)

    def feasible_rational(self, t):
        t = Fraction(t)
        got = self._cache.get(t, "miss")
        if got != "miss":
            return got
        if self.directional_bound is not None and t >= self.directional_bound:
            self._cache[t] = False
            return False
        res = None
        for bits in (60, 120, 220, 360):
            res = self._feasible_bits(t, bits)
            if res is not None:
                break
        self._cache[t] = res
        return res


def iv_scale(a, k):
    k = Fraction(k)
    if k >= 0:
        return a[0] * k, a[1] * k
    return a[1] * k, a[0] * k


def min_real(values):
    if not values:
        raise ValueError("min of empty set")
    best = values[0]
    for v in values[1:]:
        if compare_reals(v, best) < 0:
            best = v
    return best


def _real_val(root, expr):
    return r_eval(root, expr)


def upper_times_exact(d, v0, a0, vf, af, v, a):
    """Exact counterpart of pjgeneral.upper_times; scaled time (jerk = 1).

    Inputs are exact Fractions; returns Reals (some may be exact rationals or
    mapped algebraic roots) whose intervals are rigorous enclosures.
    """
    d, v0, a0, vf, af, v, a = map(Fraction, (d, v0, a0, vf, af, v, a))
    l = v0 - a0 * a0 / 2
    r = vf - af * af / 2
    W = d + l * a0 - r * af + (a0 ** 3 - af ** 3) / 6
    c = r - l
    aa = a * a
    out = []

    def accept(root, p_e, z_e, h_e, k_e, t_e):
        pv = _real_val(root, p_e)
        zv = _real_val(root, z_e)
        m_e = r_add(rconst(l), r_add(r_mul(p_e, p_e), r_mul(p_e, h_e)))
        mv = _real_val(root, m_e)
        checks = [
            r_sub(p_e, rconst(a0)), r_add(z_e, rconst(af)), r_add(p_e, z_e),
            r_sub(rconst(a), p_e), r_sub(rconst(a), z_e), h_e, k_e,
        ]
        for ex in checks:
            if not expr_ge_zero(_real_val(root, ex)):
                return
        if expr_ge_zero(pv) and expr_ge_zero(zv):
            if not expr_le_const(mv, v):
                return
        out.append(_real_val(root, t_e))

    # 0. Direct single ramp.
    if c == 0 and W == 0 and af >= a0:
        accept(None, rconst(a0), rconst(-a0), rconst(0), rconst(0), rconst(af - a0))

    # 1. No holds: x = p + z solves the quartic.
    X = rvar()
    P = ptrim([-c * c, -4 * W, 4 * (l + r), Fraction(0), Fraction(1)])
    for x in isolate_roots(P, Fraction(0), 2 * a):
        if isinstance(x, Fraction) and x == 0:
            continue
        p_e = r_div(r_add(r_mul(X, X), rconst(c)), r_scale(X, 2))
        z_e = r_div(r_sub(r_mul(X, X), rconst(c)), r_scale(X, 2))
        t_e = r_add(r_scale(X, 2), rconst(af - a0))
        accept(x, p_e, z_e, rconst(0), rconst(0), t_e)

    # 2. One hold.
    for u, b, swap in ((l, r, False), (r, l, True)):
        kcoef = aa + b - u
        P = ptrim([(u + b) * kcoef - 2 * a * W, 4 * a * b,
                   kcoef + u + b, 2 * a, Fraction(1)])
        for y in isolate_roots(P, -a, a):
            Y = rvar()
            hold_e = r_div(r_add(rconst(b - u - aa), r_mul(Y, Y)), rconst(a))
            if not swap:
                p_e, z_e = rconst(a), Y
                h_e, k_e = hold_e, rconst(0)
            else:
                p_e, z_e = Y, rconst(a)
                h_e, k_e = rconst(0), hold_e
            t_e = r_add(
                r_add(r_scale(r_add(p_e, z_e), 2), r_add(h_e, k_e)),
                rconst(af - a0))
            accept(y, p_e, z_e, h_e, k_e, t_e)

    # 3. Two holds.
    constant = aa * (l + r) - l * l - r * r - 2 * a * W
    P = ptrim([constant, 2 * aa, Fraction(2)])
    for m in isolate_roots(P, -v, v):
        M = rvar()
        p_e = z_e = rconst(a)
        h_e = r_div(r_sub(r_sub(M, rconst(l)), rconst(aa)), rconst(a))
        k_e = r_div(r_sub(r_sub(M, rconst(r)), rconst(aa)), rconst(a))
        t_e = r_add(
            r_add(r_scale(r_add(p_e, z_e), 2), r_add(h_e, k_e)),
            rconst(af - a0))
        accept(m, p_e, z_e, h_e, k_e, t_e)

    # 4. Speed-limit plateau.
    def ramp_rad(gap):
        if gap < 0:
            return None
        if gap <= aa:
            return RadVal(0, [(2, gap)])
        return RadVal(a + gap / a, [])

    rise = ramp_rad(v - l)
    fall = ramp_rad(v - r)
    if rise is not None and fall is not None and v > 0:
        # W - ((v+l) rise + (v+r) fall)/2
        combo = rad_add(rad_scale(rise, (v + l) / 2), rad_scale(fall, (v + r) / 2))
        cruise_num = rad_add(RadVal(W, []), rad_scale(combo, -1))
        if expr_ge_zero(cruise_num):
            cruise = rad_scale(cruise_num, Fraction(1) / v)
            t = rad_add(rad_add(rise, fall), rad_add(cruise, RadVal(af - a0, [])))
            out.append(t)
    return out


# ---------------------------------------------------------------------------
# Case model, validation, and expected plans
# ---------------------------------------------------------------------------

class _NoCapEnvelope:
    _shortened_values = PJProblem._shortened_values
    _upper_scaled_iv = PJProblem._upper_scaled_iv


_NO_CAP = _NoCapEnvelope()


def _vstate_profile_phases(v0, a0, vf, af, A, j):
    """Optimal velocity-control phases (duration Real, jerk Fraction)."""
    v0, a0, vf, af, A, j = map(Fraction, (v0, a0, vf, af, A, j))
    dv = vf - v0
    lhs = 2 * j * dv
    rhs = (a0 + af) * abs(af - a0)
    branch = 0 if lhs == rhs else (1 if lhs > rhs else -1)
    if branch == 0:
        if af == a0:
            return []
        sgn = Fraction(1) if af > a0 else Fraction(-1)
        return [(Exact(abs(af - a0) / j), sgn * j)]
    sigma = Fraction(1) if branch > 0 else Fraction(-1)
    b0, bf, sdv = sigma * a0, sigma * af, sigma * dv
    q = j * sdv + (b0 * b0 + bf * bf) / 2
    if q <= A * A:
        return [(SqrtVal(-b0 / j, Fraction(1) / j, q), sigma * j),
                (SqrtVal(-bf / j, Fraction(1) / j, q), -sigma * j)]
    t1 = (A - b0) / j
    t2 = (q - A * A) / (j * A)
    t3 = (A - bf) / j
    return [(Exact(t1), sigma * j), (Exact(t2), Fraction(0)),
            (Exact(t3), -sigma * j)]


def vstate_optimal_displacement(v0, a0, vf, af, A, j, bits=160):
    """Interval enclosure of the displacement of the unique optimal motion."""
    v0, a0, vf, af, A, j = map(Fraction, (v0, a0, vf, af, A, j))
    phases = _vstate_profile_phases(v0, a0, vf, af, A, j)
    p_iv = (Fraction(0), Fraction(0))
    v_iv = (v0, v0)
    a_iv = (a0, a0)
    for d_real, jerk in phases:
        d = d_real.interval(bits)
        d2 = iv_mul(d, d)
        d3 = iv_mul(d2, d)
        p_iv = iv_add(
            p_iv,
            iv_add(iv_mul(v_iv, d),
                   iv_add(iv_mul(a_iv, iv_scale(d2, Fraction(1, 2))),
                          iv_scale(d3, jerk / 6))))
        v_iv = iv_add(v_iv, iv_add(iv_mul(a_iv, d),
                                   iv_scale(d2, jerk / 2)))
        a_iv = iv_add(a_iv, iv_scale(d, jerk))
    return p_iv


def velaccel_optimal_displacement(v0, vf, A):
    v0, vf, A = map(Fraction, (v0, vf, A))
    if v0 == vf:
        return (Fraction(0), Fraction(0))
    T = abs(vf - v0) / A
    disp = (v0 + vf) * T / 2
    return (disp, disp)


def velocity_displacement_bounds_rational(v0, a0, vf, af, A, j, t, bits=70):
    """Exact rational interval bounds for velocity-control displacement."""
    v0, a0, vf, af, A, t = map(Fraction, (v0, a0, vf, af, A, t))
    if t < 0:
        return None
    if t == 0:
        if v0 == vf and (j == float("inf") or a0 == af):
            return ((Fraction(0), Fraction(0)), (Fraction(0), Fraction(0)))
        return None
    if j == float("inf"):
        if t < abs(vf - v0) / A:
            return None
        dmax = (A * t * t / 4 + (v0 + vf) * t / 2
                - (vf - v0) ** 2 / (4 * A))
        dmax_ref = (A * t * t / 4 - (v0 + vf) * t / 2
                    - (vf - v0) ** 2 / (4 * A))
        return ((-dmax_ref, -dmax_ref), (dmax, dmax))
    j = Fraction(j)
    if t < abs(af - a0) / j:
        return None

    def g_int(a0x, afx):
        ap = (a0x + afx + j * t) / 2
        if ap <= A:
            return (2 * ap * ap - a0x * a0x - afx * afx) / (2 * j)
        return A * t - ((A - a0x) ** 2 + (A - afx) ** 2) / (2 * j)

    dv = vf - v0
    if not (-g_int(-a0, -af) <= dv <= g_int(a0, af)):
        return None
    ts = t * j
    v0s, vfs = v0 * j, vf * j
    upper = _NO_CAP._upper_scaled_iv(ts, v0s, a0, vfs, af, None, A, bits)
    if upper is None:
        return None
    ref = _NO_CAP._upper_scaled_iv(ts, -v0s, -a0, -vfs, -af, None, A, bits)
    if ref is None:
        return None
    lower = (-ref[1], -ref[0])
    j2 = j * j
    return ((lower[0] / j2, lower[1] / j2),
            (upper[0] / j2, upper[1] / j2))


def velocity_displacement_bounds_real(v0, a0, vf, af, A, j, Treal):
    """Outer bounds for velocity displacement at algebraic duration Treal."""
    v0, a0, vf, af, A = map(Fraction, (v0, a0, vf, af, A))
    lo, hi = _tight_interval(Treal, REL_TOL)
    width = hi - lo
    for shift in (Fraction(1, 2), Fraction(1, 4), Fraction(3, 4),
                  Fraction(0), Fraction(1)):
        t = lo + width * shift
        if t < 0:
            continue
        got = velocity_displacement_bounds_rational(
            v0, a0, vf, af, A, j, t, bits=80)
        if got is not None:
            max_speed = max(abs(v0), abs(vf)) + A * (t + 1)
            margin = width * max_speed + Fraction(1, 10 ** 30)
            low, high = got
            return (low[0] - margin, high[1] + margin), t
    if lo == hi == 0:
        zero = (Fraction(0), Fraction(0))
        return zero, Fraction(0)
    raise Undecided("velocity displacement bounds undecided")


def _velocity_bounds_at_duration(v0, a0, vf, af, eff, Treal):
    A = eff["A"]
    j = eff["jmax"]
    if j == float("inf"):
        lo, hi = _tight_interval(Treal, REL_TOL)
        t = (lo + hi) / 2
        got = velocity_displacement_bounds_rational(
            v0, a0, vf, af, A, float("inf"), t, bits=80)
        if got is None:
            for alt in (hi, lo):
                got = velocity_displacement_bounds_rational(
                    v0, a0, vf, af, A, float("inf"), alt, bits=80)
                if got is not None:
                    t = alt
                    break
        if got is None:
            raise Undecided("j-inf velocity displacement bounds undecided")
        max_speed = max(abs(Fraction(v0)), abs(Fraction(vf))) + A * (t + 1)
        margin = (hi - lo) * max_speed + Fraction(1, 10 ** 30)
        return (got[0][0] - margin, got[1][1] + margin)
    return velocity_displacement_bounds_real(
        v0, a0, vf, af, A, j, Treal)[0]


class ZeroProblem:
    """The scalar motion when u = 0: nothing moves, every duration is feasible."""
    kind = "zero"

    def __init__(self):
        self.t_star = Exact(0)
        self.boundaries = [self.t_star]

    def feasible_rational(self, T):
        return True

    def feasible_candidate_exact(self, cand):
        return True


class InputAxis:
    def __init__(self, p0, v0, a0, pf, vf, af, vmax, amax, jmax,
                 control="position", sync="Time", enabled=True):
        self.fields = {
            "p0": float(p0), "v0": float(v0), "a0": float(a0),
            "pf": float(pf), "vf": float(vf), "af": float(af),
            "vmax": float(vmax), "amax": float(amax), "jmax": float(jmax),
        }
        self.control = control
        self.sync = sync
        self.enabled = bool(enabled)

    def __getattr__(self, name):
        try:
            return self.fields[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def copy_with(self, **changes):
        fields = dict(self.fields)
        fields.update(changes)
        return InputAxis(**fields, control=self.control, sync=self.sync,
                         enabled=self.enabled)

    def __repr__(self):
        return (f"InputAxis({self.fields!r}, control={self.control!r}, "
                f"sync={self.sync!r}, enabled={self.enabled!r})")


class ModeCase:
    def __init__(self, key, axes, global_control="position", global_sync="Time",
                 line_kind="modes", shape_bad=False):
        self.key = key
        self.axes = list(axes)
        self.global_control = global_control
        self.global_sync = global_sync
        self.line_kind = line_kind
        self.shape_bad = shape_bad

    @property
    def n(self):
        return len(self.axes)

    def resolved(self):
        axes = []
        for a in self.axes:
            c = a.control if a.control not in ("-", "", "default") else self.global_control
            s = a.sync if a.sync not in ("-", "", "default") else self.global_sync
            axes.append(InputAxis(**a.fields, control=c, sync=s, enabled=a.enabled))
        return axes


class ExpectedError:
    def __init__(self, code, reported):
        self.code = code
        self.reported = reported


class AxisPlan:
    def __init__(self, index, axis, effective_mode, problem=None,
                 own_time=None, disabled=False, phase_u=None, eff=None,
                 unique_velocity=False):
        self.index = index
        self.axis = axis
        self.effective_mode = effective_mode
        self.problem = problem
        self.own_time = own_time
        self.disabled = disabled
        self.phase_u = phase_u
        self.eff = eff
        self.unique_velocity = unique_velocity


class Plan:
    def __init__(self, T, reported, axes, scalar=None, phase_axes=(), sync_time=None):
        self.T = T
        self.reported = reported
        self.axes = axes
        self.scalar = scalar            # dict with u, delta, sigma, alpha or None
        self.phase_axes = tuple(phase_axes)
        self.sync_time = sync_time


def _finite(x):
    return math.isfinite(x)


def _positive_limit(x, allow_inf=False):
    if math.isnan(x) or x == float("-inf"):
        return False
    if x == float("inf"):
        return allow_inf
    fx = Fraction(x)
    return Fraction(1e-6) <= fx < Fraction(10 ** 9)


def effective_axis(axis):
    """Validate an enabled axis and return its effective limits (or None).

    Implements the library spec's effective-limit rule: a current state up
    to (1 + tau) past a_max or v_max is accepted and planned with the raised
    effective limit; state beyond that (or an invalid target) is invalid.
    """
    c = axis.control
    if c not in ("position", "velocity"):
        return None
    jinf = axis.jmax == float("inf")
    if math.isnan(axis.jmax) or axis.jmax == float("-inf"):
        return None
    if not jinf and not _positive_limit(axis.jmax):
        return None
    if not _positive_limit(axis.amax):
        return None
    if c == "position" and not _positive_limit(axis.vmax):
        return None
    if not _finite(axis.p0):
        return None
    if c == "position" and not _finite(axis.pf):
        return None
    if not _finite(axis.v0) or not _finite(axis.vf):
        return None
    if jinf:
        if not _finite(axis.af) or Fraction(axis.af) != 0:
            return None
    else:
        if not (_finite(axis.a0) and _finite(axis.af)):
            return None

    A = Fraction(axis.amax)
    if c == "position":
        V = Fraction(axis.vmax)
        v0 = Fraction(axis.v0)
        vf = Fraction(axis.vf)
        if abs(v0) > V * (1 + TAU):
            return None
        if abs(vf) > V:
            return None
        if jinf:
            return {"control": c, "V": max(V, abs(v0)), "A": A,
                    "jmax": float("inf"), "V_given": V, "A_given": A}
        j = Fraction(axis.jmax)
        a0 = Fraction(axis.a0)
        af = Fraction(axis.af)
        if abs(a0) > A * (1 + TAU) or abs(af) > A:
            return None
        A_eff = max(A, abs(a0))
        w = v0 + a0 * abs(a0) / (2 * j)
        V_eff = max(V, abs(v0))
        if abs(w) <= V * (1 + TAU):
            V_eff = max(V_eff, abs(w))
        return {"control": c, "V": V_eff, "A": A_eff, "jmax": j,
                "V_given": V, "A_given": A}
    # velocity control: v_max and pf are ignored; no velocity range bound
    if jinf:
        return {"control": c, "V": None, "A": A,
                "jmax": float("inf"), "V_given": None, "A_given": A}
    j = Fraction(axis.jmax)
    a0 = Fraction(axis.a0)
    af = Fraction(axis.af)
    if abs(a0) > A * (1 + TAU) or abs(af) > A:
        return None
    return {"control": c, "V": None, "A": max(A, abs(a0)),
            "jmax": j, "V_given": None, "A_given": A}


def validate_axis(axis):
    return effective_axis(axis) is not None


def validate_disabled_axis(axis):
    """A disabled axis validates only that its current state is finite."""
    return all(_finite(axis.fields[k]) for k in ("p0", "v0", "a0"))


def is_rest_at_target(axis):
    """Whether an enabled axis is at rest at its target (many-axes spec)."""
    if not axis.enabled:
        return False
    if Fraction(axis.v0) != 0 or Fraction(axis.vf) != 0 or Fraction(axis.af) != 0:
        return False
    if axis.jmax != float("inf") and Fraction(axis.a0) != 0:
        return False
    if axis.control == "position":
        return Fraction(axis.pf) == Fraction(axis.p0)
    return True


def target_fails_directional(axis, eff):
    if eff is None or axis.control != "position" or eff["jmax"] == float("inf"):
        return False
    j = eff["jmax"]
    af = Fraction(axis.af)
    vf = Fraction(axis.vf)
    wf = vf - af * abs(af) / (2 * j)
    return abs(wf) > eff["V"]


def _build_problem(axis):
    eff = effective_axis(axis)
    if eff is None:
        raise RuntimeError("problem built for an invalid axis")
    if axis.control == "position":
        D = Fraction(axis.pf) - Fraction(axis.p0)
        if axis.jmax == float("inf"):
            return PStateProblem(D, axis.v0, axis.vf, eff["V"], eff["A"])
        return PJProblem(D, axis.v0, axis.a0, axis.vf, axis.af,
                         eff["V"], eff["A"], eff["jmax"])
    else:
        if axis.jmax == float("inf"):
            return VelAccelProblem(axis.v0, axis.vf, eff["A"])
        return VStateProblem(axis.v0, axis.a0, axis.vf, axis.af,
                             eff["A"], eff["jmax"])


def _phase_analysis(paxes):
    """Exact collinearity analysis according to the updated Phase definition.

    Common components are (D, v0, vf, af) in position control (or
    (v0, vf, af) in velocity control), plus a0 = u_i * alpha0 for axes with
    finite j_max.  a0 is ignored when j_max = +inf.
    """
    controls = {a.control for a in paxes}
    if len(controls) != 1:
        return None
    control = next(iter(controls))
    commons = []
    for axis in paxes:
        if control == "position":
            commons.append((Fraction(axis.pf) - Fraction(axis.p0),
                            Fraction(axis.v0), Fraction(axis.vf),
                            Fraction(axis.af)))
        else:
            commons.append((Fraction(axis.v0), Fraction(axis.vf),
                            Fraction(axis.af)))
    finite = [i for i, a in enumerate(paxes) if a.jmax != float("inf")]
    ref = next((k for k, t in enumerate(commons) if any(x != 0 for x in t)), None)
    alpha0 = Fraction(0)
    zero = False
    if ref is not None:
        scalar_common = commons[ref]
        j0 = next(j for j, x in enumerate(scalar_common) if x != 0)
        u = []
        for t in commons:
            ui = t[j0] / scalar_common[j0]
            if any(t[k] != ui * scalar_common[k] for k in range(len(t))):
                return None
            u.append(ui)
        if finite:
            fk = next((k for k in finite if u[k] != 0), None)
            if fk is None:
                if any(Fraction(paxes[k].a0) != 0 for k in finite):
                    return None
                alpha0 = Fraction(0)
            else:
                alpha0 = Fraction(paxes[fk].a0) / u[fk]
                for k in finite:
                    if Fraction(paxes[k].a0) != u[k] * alpha0:
                        return None
    else:
        scalar_common = tuple(Fraction(0) for _ in commons[0])
        if finite:
            fk = next((k for k in finite
                       if Fraction(paxes[k].a0) != 0), None)
            if fk is not None:
                alpha0 = Fraction(paxes[fk].a0)
                u = []
                finite_set = set(finite)
                for k, axis in enumerate(paxes):
                    if k in finite_set:
                        u.append(Fraction(axis.a0) / alpha0)
                    else:
                        u.append(Fraction(0))
            else:
                u = [Fraction(0)] * len(paxes)
                zero = True
        else:
            u = [Fraction(0)] * len(paxes)
            zero = True
    if control == "position":
        scalar = (scalar_common[0], scalar_common[1], alpha0,
                  scalar_common[2], scalar_common[3])
    else:
        scalar = (scalar_common[0], alpha0,
                  scalar_common[1], scalar_common[2])
    if all(x == 0 for x in scalar):
        zero = True
    return {"control": control, "u": tuple(u), "scalar": scalar,
            "zero": zero, "alpha0": alpha0}


def _phase_limits(axes, u):
    controls = {a.control for a in axes}
    if len(controls) != 1:
        return None
    control = next(iter(controls))
    A = None
    V = None
    J = None
    any_j_finite = False
    for axis, ui in zip(axes, u):
        if ui == 0:
            continue
        eff = effective_axis(axis)
        if eff is None:
            raise RuntimeError("phase limit for an invalid axis")
        au = abs(ui)
        ai = eff["A"] / au
        A = ai if A is None else min(A, ai)
        if control == "position":
            vi = eff["V"] / au
            V = vi if V is None else min(V, vi)
        if eff["jmax"] != float("inf"):
            any_j_finite = True
            ji = eff["jmax"] / au
            J = ji if J is None else min(J, ji)
    if not any_j_finite:
        J = float("inf")
    return control, V, A, J


def _scalar_problem(control, scalar, V, A, J):
    """Build the scalar feasible-duration problem; None if it has no motion."""
    if control == "position":
        delta, s0, a0, sf, af = scalar
    else:
        s0, a0, sf, af = scalar
        delta = None
    meta = {
        "control": control, "delta": delta, "sigma0": s0, "alpha0": a0,
        "sigmaf": sf, "alphaf": af, "zero": all(x == 0 for x in scalar),
    }
    if meta["zero"]:
        return ZeroProblem(), meta
    if control == "position":
        if J == float("inf"):
            return PStateProblem(delta, s0, sf, V, A), meta
        try:
            return PJProblem(delta, s0, a0, sf, af, V, A, J), meta
        except NoMotion:
            return None, meta
    else:
        if J == float("inf"):
            return VelAccelProblem(s0, sf, A), meta
        return VStateProblem(s0, a0, sf, af, A, J), meta


def _compare_affine_velocity(Treal, Tireal, vf, a_cont, lower, upper):
    """Decision: is vf + a_cont*(T - Ti) outside [lower, upper]? Exact ref binary."""
    bits = 48
    while True:
        Tlo, Thi = Treal.interval(bits)
        tilo, tihi = Tireal.interval(bits)
        slo, shi = Tlo - tihi, Thi - tilo
        if a_cont >= 0:
            vlo, vhi = vf + a_cont * slo, vf + a_cont * shi
        else:
            vlo, vhi = vf + a_cont * shi, vf + a_cont * slo
        if vlo > upper or vhi < lower:
            return True
        if vlo >= lower and vhi <= upper:
            return False
        if bits >= 400:
            return False  # equality at the tolerance boundary is not outside
        bits *= 2


def _sync_duration(problems):
    """Least duration feasible for all problems, as a Real (closed intersection)."""
    if not problems:
        return None, None
    max_t = max_real([p.t_star for p in problems])
    entries = []
    for idx, prob in enumerate(problems):
        vals = list(prob.boundaries)
        if not any(compare_reals(v, prob.t_star, max_bits=240) == 0 for v in vals):
            vals.append(prob.t_star)
        for v in vals:
            entries.append((v, idx))

    def cmp_entry(a, b):
        c = compare_reals(a[0], b[0], max_bits=320)
        if c:
            return c
        return (a[1] > b[1]) - (a[1] < b[1])

    entries.sort(key=functools.cmp_to_key(cmp_entry))
    for cand, owner in entries:
        if compare_reals(cand, max_t, max_bits=300) < 0:
            continue
        ok = True
        for idx, prob in enumerate(problems):
            if idx == owner:
                # The candidate was built from this axis's boundary or optimum.
                continue
            if not problem_feasible_candidate(prob, cand):
                ok = False
                break
        if ok:
            return cand, max_t
    return None, max_t


def _expected(case):
    """Return a Plan or ExpectedError for a ModeCase meaning the spec."""
    if getattr(case, "shape_bad", False):
        return ExpectedError(ERROR_INVALID, "-")
    axes = case.resolved()
    n = len(axes)
    if n == 0:
        return ExpectedError(ERROR_INVALID, "-")
    # 1. Input validation, naming the lowest invalid axis.
    for i, axis in enumerate(axes):
        if not axis.enabled:
            if not validate_disabled_axis(axis):
                return ExpectedError(ERROR_INVALID, f"axis={i}")
            continue
        if not validate_axis(axis):
            return ExpectedError(ERROR_INVALID, f"axis={i}")

    problems = {}
    effs = {}
    for i, axis in enumerate(axes):
        if axis.enabled:
            effs[i] = effective_axis(axis)
            try:
                problems[i] = _build_problem(axis)
            except NoMotion:
                if target_fails_directional(axis, effs[i]):
                    return ExpectedError(ERROR_INVALID, f"axis={i}")
                return ExpectedUnjudged(
                    f"axis {i}: no within-limit motion (recovery required)")

    # 2. Resolve TimeIfNecessary exactly.
    effective = {}
    for i, axis in enumerate(axes):
        if not axis.enabled:
            continue
        m = axis.sync
        if m == "TimeIfNecessary":
            m = "None" if (Fraction(axis.vf) == 0 and Fraction(axis.af) == 0) else "Time"
        effective[i] = m

    time_idx = [i for i in effective if effective[i] == "Time"]
    none_idx = [i for i in effective if effective[i] == "None"]
    phase_idx = [i for i in effective if effective[i] == "Phase"]

    reported = "none"
    phase_info = None
    scalar_problem = None
    scalar_axes = []
    phase_indices = list(phase_idx)
    scalar_candidate = False
    fallback_needed = False
    if phase_indices:
        paxes = [axes[i] for i in phase_indices]
        analysis = _phase_analysis(paxes)
        if analysis is None:
            fallback_needed = True
        else:
            control = analysis["control"]
            u = analysis["u"]
            _, V, A, J = _phase_limits(paxes, u)
            prob, meta = _scalar_problem(control, analysis["scalar"], V, A, J)
            if prob is None:
                fallback_needed = True
            else:
                scalar_problem = prob
                scalar_candidate = True
                phase_info = dict(meta)
                phase_info["u"] = u

    # 3. Synchronized group: Time axes plus the scalar phase problem; the new
    # spec falls back to the full Time group when the scalar set meets no
    # common duration with the Time axes.
    T_S = None
    if not fallback_needed:
        group_problems = [problems[i] for i in time_idx]
        if scalar_candidate:
            group_problems.append(scalar_problem)
        if group_problems:
            T_S_try, _ = _sync_duration(group_problems)
            if T_S_try is None:
                if scalar_candidate:
                    fallback_needed = True
                else:
                    return ExpectedError(ERROR_INVALID, "-")
            else:
                T_S = T_S_try
        if not fallback_needed:
            if scalar_candidate:
                reported = "scalar"
                scalar_axes = phase_indices
                phase_idx = phase_indices
            else:
                reported = "none"
                scalar_axes = []
                phase_idx = []
    if fallback_needed:
        reported = "fallback"
        scalar_problem = None
        phase_info = None
        scalar_axes = []
        for i in phase_indices:
            effective[i] = "Time"
        time_idx.extend(phase_indices)
        phase_idx = []
        group_problems = [problems[i] for i in time_idx]
        if group_problems:
            T_S, _ = _sync_duration(group_problems)
            if T_S is None:
                return ExpectedError(ERROR_INVALID, "-")

    # 4. Own end time for every enabled axis and overall T.
    axis_plans = [None] * n
    own_times = {}
    for i, axis in enumerate(axes):
        if not axis.enabled:
            axis_plans[i] = AxisPlan(i, axis, None, disabled=True)
            continue
        m = effective[i]
        if m == "None":
            ti = problems[i].t_star
        else:  # Time, or Phase scalar / fallback Time
            ti = T_S
        own_times[i] = ti
    overall_parts = []
    if T_S is not None:
        overall_parts.append(T_S)
    for i in none_idx:
        overall_parts.append(problems[i].t_star)
    if overall_parts:
        T = max_real(overall_parts)
    else:
        T = Exact(0)

    for i, axis in enumerate(axes):
        if not axis.enabled:
            continue
        u_val = None
        if phase_info is not None and i in scalar_axes:
            u_val = phase_info["u"][scalar_axes.index(i)]
        enabled_count = sum(1 for a in axes if a.enabled)
        unique_vel = (axis.control == "velocity"
                      and (effective[i] == "None" or enabled_count == 1))
        axis_plans[i] = AxisPlan(
            i, axis, effective[i], problem=problems[i], own_time=own_times[i],
            phase_u=u_val, eff=effs[i], unique_velocity=unique_vel)

    # 5. Continuation velocity-limit test for enabled position-control axes
    #    whose own motion ends before T.
    for ap in axis_plans:
        if ap.disabled or ap.axis.control != "position":
            continue
        Ti = ap.own_time
        if compare_reals(Ti, T, max_bits=300) < 0:
            vf = Fraction(ap.axis.vf)
            af = Fraction(ap.axis.af)
            a_cont = Fraction(0) if af == 0 else af
            V = Fraction(ap.axis.vmax)
            if _compare_affine_velocity(T, Ti, vf, a_cont,
                                        -(V * (1 + TAU)), V * (1 + TAU)):
                return ExpectedError(ERROR_SYNC, "-")

    # 6. Overall duration limit.
    if T.interval(120)[0] > MAX_TIME:
        return ExpectedError(ERROR_DURATION, "-")
    if compare_reals(T, Exact(MAX_TIME), max_bits=300) > 0:
        return ExpectedError(ERROR_DURATION, "-")

    scalar_out = None
    if phase_info is not None:
        scalar_out = dict(phase_info)
        scalar_out["problem"] = scalar_problem
        scalar_out["T_S"] = T_S
    plan = Plan(T, reported, axis_plans, scalar=scalar_out,
                phase_axes=scalar_axes, sync_time=T_S)
    plan.T_S = T_S
    return plan


def expected(case):
    try:
        return _expected(case)
    except Undecided as exc:
        return ExpectedUnjudged(str(exc))


# ---------------------------------------------------------------------------
# Result comparison
# ---------------------------------------------------------------------------

def _parse_axis_values(vals):
    p0, v0, a0, pf, vf, af, vmax, amax, jmax = map(float, vals)
    return InputAxis(p0, v0, a0, pf, vf, af, vmax, amax, jmax)


def parse_case_lines(lines):
    cases = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        tok = line.split()
        key, kind = tok[0], tok[1]
        if key in cases:
            raise ValueError(f"duplicate case id: {key}")
        if kind == "modes":
            n = int(tok[2])
            control, sync, mask = tok[3], tok[4], tok[5]
            vals = list(map(float, tok[6:]))
            if n < 0 or len(vals) != 9 * n:
                cases[key] = ModeCase(key, [], control, sync, shape_bad=True)
                continue
            if mask == "-":
                mask = "1" * n
            if len(mask) != n or set(mask) - {"0", "1"}:
                raise ValueError(f"bad enabled mask: {key}")
            axes = []
            for i in range(n):
                base = _parse_axis_values(vals[9 * i:9 * i + 9])
                axes.append(InputAxis(
                    **base.fields, control=control, sync=sync,
                    enabled=(mask[i] == "1")))
            cases[key] = ModeCase(key, axes, control, sync)
        elif kind == "overrides":
            n = int(tok[2])
            vals = tok[3:]
            if n < 0 or len(vals) != 12 * n:
                cases[key] = ModeCase(key, [], shape_bad=True, line_kind="overrides")
                continue
            axes = []
            for i in range(n):
                chunk = vals[12 * i:12 * i + 12]
                base = _parse_axis_values(chunk[:9])
                control, sync, en = chunk[9], chunk[10], chunk[11]
                if en not in ("0", "1"):
                    raise ValueError(f"bad enabled flag: {key}")
                axes.append(InputAxis(
                    **base.fields, control=control, sync=sync, enabled=(en == "1")))
            cases[key] = ModeCase(key, axes)
        else:
            raise ValueError(f"wrong kind for modes checker: {key}")
    return cases


def parse_result_lines(lines):
    out = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        tok = line.split()
        key = tok[0]
        if key in out:
            raise ValueError(f"duplicate result id: {key}")
        if len(tok) < 4:
            raise ValueError(f"malformed result row: {line.strip()}")
        out[key] = tok[1:]
    return out


def _real_upper(real):
    if isinstance(real, Fraction):
        return real
    return _tight_interval(real, REL_TOL)[1]


def _tol_disabled(axis, comp, t):
    t = Fraction(t)
    v0, a0 = Fraction(axis.v0), Fraction(axis.a0)
    if comp == "p":
        scale = abs(v0) * t + abs(a0) * t * t / 2
        return max(FLOOR, 8 * REL52 * scale
                   + 8 * ETA * max(Fraction(1), abs(v0), abs(a0)))
    if comp == "v":
        scale = abs(v0) + abs(a0) * t
        return max(FLOOR, 8 * REL52 * scale
                   + 8 * ETA * max(Fraction(1), abs(v0), abs(a0)))
    return max(FLOOR, 8 * REL52 * abs(a0)
               + 8 * ETA * max(Fraction(1), abs(a0)))


def _tol_component(exp, ap, comp, time_bound):
    axis = ap.axis
    eff = ap.eff
    if not axis.enabled:
        return _tol_disabled(axis, comp, time_bound)
    T = Fraction(time_bound)
    if is_rest_at_target(axis):
        if comp == "p":
            V = eff["V"] if eff.get("V") is not None else Fraction(0)
            return max(FLOOR, 8 * REL52 * V * T
                       + 8 * ETA * max(Fraction(1), V))
        if comp == "v":
            return _vel_tol(exp, ap, T)
        return _acc_tol(exp, ap)
    if comp == "p":
        if axis.control == "position":
            D = abs(Fraction(axis.pf) - Fraction(axis.p0))
            V = eff["V"]
            dist = max(FLOOR, 12 * U_EXACT * D)
            speed = 8 * REL52 * V * T + 8 * ETA * max(Fraction(1), V)
            return max(dist, speed)
        A = eff["A"]
        v0 = abs(Fraction(axis.v0))
        vf = abs(Fraction(axis.vf))
        scale = (v0 + vf) * T + A * T * T / 2
        return max(FLOOR, 8 * REL52 * scale + 8 * ETA * max(Fraction(1), A))
    if comp == "v":
        return _vel_tol(exp, ap, T)
    return _acc_tol(exp, ap)


def _vel_tol(exp, ap, time_bound):
    axis = ap.axis
    eff = ap.eff
    T = Fraction(time_bound)
    if not axis.enabled:
        return _tol_disabled(axis, "v", T)
    if axis.control == "position":
        V = eff["V"]
        return max(FLOOR, 8 * REL52 * V + 8 * ETA * max(Fraction(1), V))
    A = eff["A"]
    return max(FLOOR, 4 * REL52 * A * T + 8 * ETA * max(Fraction(1), A))


def _acc_tol(exp, ap):
    axis = ap.axis
    eff = ap.eff
    if not axis.enabled:
        return _tol_disabled(axis, "a", Fraction(0))
    A = eff["A"]
    return max(FLOOR, 2 * REL52 * A + 8 * ETA * max(Fraction(1), A))


def _result_close(actual, expected_iv, tol):
    lo, hi = expected_iv
    if lo - tol <= actual <= hi + tol:
        return True
    # A correct binary64 sample may be the nearest rounded value of a
    # non-dyadic exact state; accept that representable value, but not its
    # neighbours or any position-scaled band.
    for x in (lo, (lo + hi) / 2, hi):
        try:
            rounded = Fraction(float(x))
        except OverflowError:
            continue
        if actual == rounded:
            return True
    return False


def _continuation_p_from_base(base_iv, vf, af_cont, s_iv):
    return iv_add(iv_add(base_iv, iv_scale(s_iv, vf)),
                  iv_scale(iv_mul(s_iv, s_iv), af_cont / 2))


def _velocity_axis_p_interval(exp, ap, sample_t=None):
    """Expected position interval for a velocity-controlled axis, or None."""
    axis = ap.axis
    eff = ap.eff
    T = exp.T
    p0 = Fraction(axis.p0)
    v0 = Fraction(axis.v0)
    a0 = Fraction(axis.a0)
    vf = Fraction(axis.vf)
    af = Fraction(axis.af)
    j = eff["jmax"]
    A = eff["A"]
    a_cont = Fraction(0) if j == float("inf") else af
    if sample_t is not None:
        cmp_t = compare_reals(Exact(sample_t), ap.own_time, max_bits=260)
        if cmp_t < 0:
            return None
        if cmp_t > 0:
            tlo, thi = _tight_interval(ap.own_time, REL_TOL)
            s_iv = (sample_t - thi, sample_t - tlo)
        else:
            s_iv = (Fraction(0), Fraction(0))
    else:
        cmp_ti = compare_reals(ap.own_time, T, max_bits=260)
        if cmp_ti < 0:
            s_iv = iv_sub(_tight_interval(T, REL_TOL),
                          _tight_interval(ap.own_time, REL_TOL))
        else:
            s_iv = (Fraction(0), Fraction(0))
    if ap.unique_velocity:
        if j == float("inf"):
            disp = velaccel_optimal_displacement(v0, vf, A)
        else:
            disp = vstate_optimal_displacement(v0, a0, vf, af, A, j)
        base = iv_add((p0, p0), disp)
    else:
        range_iv = _velocity_bounds_at_duration(v0, a0, vf, af, eff,
                                                ap.own_time)
        base = iv_add((p0, p0), range_iv)
    return _continuation_p_from_base(base, vf, a_cont, s_iv)


def _close_expected_state(exp, ap, sample_t=None):
    """Return expected intervals (p, v, a) or None for free components."""
    axis = ap.axis
    T = exp.T
    ti = ap.own_time
    c = axis.control
    if sample_t is not None:
        t_lo, t_hi = sample_t, sample_t
    else:
        t_lo, t_hi = _tight_interval(T, REL_TOL)
    t_iv = (t_lo, t_hi)
    if not axis.enabled:
        p0, v0, a0 = Fraction(axis.p0), Fraction(axis.v0), Fraction(axis.a0)
        p = iv_add(iv_add((p0, p0), iv_scale(t_iv, v0)), iv_scale(iv_mul(t_iv, t_iv), a0 / 2))
        v = iv_add((v0, v0), iv_scale(t_iv, a0))
        return p, v, (a0, a0)
    if is_rest_at_target(axis):
        p0 = Fraction(axis.p0)
        return (p0, p0), (Fraction(0), Fraction(0)), (Fraction(0), Fraction(0))
    # Determine whether the sample is after the axis's own motion ends.
    if sample_t is not None:
        cmp_t = compare_reals(Exact(sample_t), ti, max_bits=260)
        after = cmp_t > 0
        equal_end = cmp_t == 0
    else:
        cmp_ti = compare_reals(ti, T, max_bits=260)
        after = cmp_ti < 0
        equal_end = not after
    if not after:
        # At (or before) own end: only endpoint is predictable exactly at own end/final.
        if sample_t is not None and not equal_end:
            return None, None, None
        af = Fraction(0) if axis.jmax == float("inf") else Fraction(axis.af)
        if c == "position":
            return (Fraction(axis.pf), Fraction(axis.pf)), \
                (Fraction(axis.vf), Fraction(axis.vf)), (af, af)
        p_iv = _velocity_axis_p_interval(exp, ap, sample_t)
        return p_iv, (Fraction(axis.vf), Fraction(axis.vf)), (af, af)
    # Continuation after own end at constant acceleration from exact target.
    ti_iv = _tight_interval(ti, REL_TOL)
    if sample_t is not None:
        s_iv = (sample_t - ti_iv[1], sample_t - ti_iv[0])
    else:
        s_iv = iv_sub(t_iv, ti_iv)
    af = Fraction(axis.af)
    a_cont = Fraction(0) if (af == 0 or axis.jmax == float("inf")) else af
    vf = Fraction(axis.vf)
    v = iv_add((vf, vf), iv_scale(s_iv, a_cont))
    if c == "position":
        pf = Fraction(axis.pf)
        p = _continuation_p_from_base((pf, pf), vf, a_cont, s_iv)
        return p, v, (a_cont, a_cont)
    p_iv = _velocity_axis_p_interval(exp, ap, sample_t)
    return p_iv, v, (a_cont, a_cont)


def _check_phase_line(exp, states, phase_info, sample_t=None):
    """Check straight-line consistency of active Phase axes at one sample."""
    if phase_info is None or not exp.phase_axes:
        return True
    u = phase_info["u"]
    n = len(exp.axes)
    time_bound = _real_upper(exp.T)
    axes_eval = []
    for pos, idx in enumerate(exp.phase_axes):
        axis = exp.axes[idx].axis
        state = tuple(states[idx])
        axes_eval.append((pos, idx, axis, state, u[pos]))
    nonzero = [e for e in axes_eval if e[4] != 0]
    ref_s = ref_v = ref_a = None
    if nonzero:
        def ref_key(e):
            pos, idx, axis, state, ui = e
            ap = exp.axes[idx]
            tol = _tol_component(exp, ap, "p", time_bound)
            try:
                pu = Fraction(math.ulp(float(state[0])))
            except (OverflowError, ValueError):
                pu = Fraction(0)
            return (tol / abs(ui), pu / abs(ui))
        ref_pos = min(nonzero, key=ref_key)[0]
        ref_state = next(e for e in nonzero if e[0] == ref_pos)
        _, ref_idx, _, ref_st, ref_u = ref_state
        p0 = Fraction(exp.axes[ref_idx].axis.p0)
        ref_s = (ref_st[0] - p0) / ref_u
        ref_v = ref_st[1] / ref_u
        ref_a = ref_st[2] / ref_u
    for pos, idx, axis, state, ui in axes_eval:
        p, v, a = state
        ap = exp.axes[idx]
        p0 = Fraction(axis.p0)
        if ui == 0:
            if not _result_close(p, (p0, p0),
                                 _tol_component(exp, ap, "p", time_bound)):
                return False
            if not (_result_close(v, (Fraction(0), Fraction(0)),
                                  _tol_component(exp, ap, "v", time_bound)) and
                    _result_close(a, (Fraction(0), Fraction(0)),
                                  _tol_component(exp, ap, "a", time_bound))):
                return False
        else:
            if pos == ref_pos:
                continue
            if not _result_close(p, (p0 + ui * ref_s, p0 + ui * ref_s),
                                 _tol_component(exp, ap, "p", time_bound)):
                return False
            if not _result_close(v, (ui * ref_v, ui * ref_v),
                                 _tol_component(exp, ap, "v", time_bound)):
                return False
            if not _result_close(a, (ui * ref_a, ui * ref_a),
                                 _tol_component(exp, ap, "a", time_bound)):
                return False
    return True


def _parse_result_states(tokens, n, start):
    need = 3 * n
    if len(tokens) < start + need:
        raise ValueError("truncated result states")
    vals = list(map(float, tokens[start:start + need]))
    if not all(math.isfinite(x) for x in vals):
        raise ValueError("non-finite result state")
    states = [[Fraction(v) for v in vals[3 * i:3 * i + 3]] for i in range(n)]
    return states, start + need


def _check_sample_zero(exp, states):
    """Check sample(0) exactly: current state (plus finite-j acceleration)."""
    for i, ap in enumerate(exp.axes):
        axis = ap.axis
        p, v, a = states[i]
        if not axis.enabled:
            expected = (Fraction(axis.p0), Fraction(axis.v0), Fraction(axis.a0))
        elif is_rest_at_target(axis):
            expected = (Fraction(axis.p0), Fraction(0), Fraction(0))
        else:
            if p != Fraction(axis.p0) or v != Fraction(axis.v0):
                return f"axis {i} sample(0) is not the current state"
            if axis.jmax != float("inf"):
                if a != Fraction(axis.a0):
                    return f"axis {i} sample(0) acceleration is not a0"
            else:
                A = ap.eff["A"]
                if not math.isfinite(float(a)) or abs(a) > A * (1 + TAU):
                    return f"axis {i} sample(0) acceleration out of range"
            continue
        if (p, v, a) != expected:
            return f"axis {i} sample(0) is not the current state"
    return None


def _validate_phase_scalar_velocity(exp, states):
    if exp.scalar is None:
        return None
    sc = exp.scalar
    if sc["control"] != "velocity" or sc["zero"]:
        return None
    tbound = _real_upper(exp.T)
    choices = []
    for pos, idx in enumerate(exp.phase_axes):
        u = sc["u"][pos]
        if u == 0:
            continue
        ap = exp.axes[idx]
        tol = _tol_component(exp, ap, "p", tbound) / abs(u)
        try:
            pu = Fraction(math.ulp(float(states[idx][0]))) / abs(u)
        except (OverflowError, ValueError):
            pu = Fraction(0)
        choices.append((tol, pu, idx, u))
    if not choices:
        return None
    tol_s, _, idx, u = min(choices, key=lambda x: (x[0], x[1]))
    axes = [exp.axes[k].axis for k in exp.phase_axes]
    _, _, A, J = _phase_limits(axes, sc["u"])
    rng = _velocity_bounds_at_duration(
        sc["sigma0"], sc["alpha0"], sc["sigmaf"], sc["alphaf"],
        {"A": A, "jmax": J}, exp.T_S)
    if compare_reals(exp.T_S, exp.T, max_bits=260) < 0:
        over = iv_sub(_tight_interval(exp.T, REL_TOL),
                      _tight_interval(exp.T_S, REL_TOL))
    else:
        over = (Fraction(0), Fraction(0))
    acc = Fraction(0) if J == float("inf") else sc["alphaf"]
    s_iv = _continuation_p_from_base(rng, sc["sigmaf"], acc, over)
    actual_s = (states[idx][0] - Fraction(exp.axes[idx].axis.p0)) / u
    if not _result_close(actual_s, s_iv, tol_s):
        return "phase scalar end position out of range"
    return None


def _validate_success_result(exp, case, toks):
    """Validate states/samples of a successful result; return an error string or None."""
    n = case.n
    states, pos = _parse_result_states(toks, n, 3)
    extras = []
    if pos < len(toks):
        if toks[pos] != "extra":
            raise ValueError(f"unexpected result fields for {case.key}")
        m = int(toks[pos + 1])
        pos += 2
        for _ in range(m):
            t_tok = float(toks[pos])
            if not math.isfinite(t_tok) or t_tok < 0:
                raise ValueError(f"bad sample time for {case.key}")
            t_frac = Fraction(t_tok)
            pos += 1
            st, pos = _parse_result_states(toks, n, pos)
            extras.append((t_frac, st))
    if pos != len(toks):
        raise ValueError(f"trailing result fields for {case.key}")
    if not any(t == 0 for t, _ in extras):
        return "missing sample at t=0"
    T_zero = (exp.T.exact is not None and exp.T.exact == 0)
    if not T_zero:
        if not any(t > 0 and compare_reals(Exact(t), exp.T, max_bits=240) < 0
                   for t, _ in extras):
            return "missing interior sample (0 < t < T)"
    # Endpoint validation at overall T.
    time_bound = _real_upper(exp.T)
    for ap in exp.axes:
        i = ap.index
        p, v, a = states[i]
        pu, vv, aa = _close_expected_state(exp, ap)
        if pu is not None and not _result_close(
                p, pu, _tol_component(exp, ap, "p", time_bound)):
            return f"axis {i} p_end {float(p):.17g} wrong"
        if vv is not None and not _result_close(
                v, vv, _tol_component(exp, ap, "v", time_bound)):
            return f"axis {i} v_end {float(v):.17g} wrong"
        if aa is not None and not _result_close(
                a, aa, _tol_component(exp, ap, "a", time_bound)):
            return f"axis {i} a_end {float(a):.17g} wrong"
    if exp.scalar is not None:
        if not _check_phase_line(exp, states, exp.scalar):
            return "phase straight-line relation violated at T"
        bad_s = _validate_phase_scalar_velocity(exp, states)
        if bad_s is not None:
            return bad_s
    for t_frac, st in extras:
        if exp.scalar is not None:
            if not _check_phase_line(exp, st, exp.scalar, sample_t=t_frac):
                return f"phase straight-line relation violated at t={float(t_frac):g}"
        if t_frac == 0:
            bad0 = _check_sample_zero(exp, st)
            if bad0 is not None:
                return bad0
            continue
        for i in range(n):
            ap = exp.axes[i]
            axis = ap.axis
            p, v, a = st[i]
            if not axis.enabled:
                res = _close_expected_state(exp, ap, sample_t=t_frac)
                for got, want, what in zip((p, v, a), res, ("p", "v", "a")):
                    if not _result_close(
                            got, want,
                            _tol_disabled(axis, what, t_frac)):
                        return f"disabled axis {i} {what} wrong at t={float(t_frac):g}"
                continue
            eff = ap.eff
            A = eff["A"]
            if not math.isfinite(float(a)) or abs(a) > A * (1 + TAU):
                return f"axis {i} acceleration limit at t={float(t_frac):g}"
            if axis.control == "position":
                V = eff["V"]
                if not math.isfinite(float(v)) or abs(v) > V * (1 + TAU):
                    return f"axis {i} velocity limit at t={float(t_frac):g}"
                if not is_rest_at_target(axis) and compare_reals(
                        Exact(t_frac), ap.own_time, max_bits=260) < 0:
                    ti_lo = _tight_interval(ap.own_time, REL_TOL)[0]
                    left = max(Fraction(0), ti_lo - t_frac)
                    reach_s = V * (1 + TAU) * t_frac
                    reach_t = V * (1 + TAU) * left
                    tol_reach = _tol_component(exp, ap, "p", t_frac)
                    p0 = Fraction(axis.p0)
                    pf = Fraction(axis.pf)
                    if not (_result_close(p, (p0 - reach_s, p0 + reach_s), tol_reach)
                            and _result_close(p, (pf - reach_t, pf + reach_t), tol_reach)):
                        return f"axis {i} p unreachable at t={float(t_frac):g}"
            pp, vv, aa = _close_expected_state(exp, ap, sample_t=t_frac)
            tb = max(t_frac, _real_upper(ap.own_time))
            if pp is not None and not _result_close(
                    p, pp, _tol_component(exp, ap, "p", tb)):
                return f"axis {i} p wrong at t={float(t_frac):g}"
            if vv is not None and not _result_close(
                    v, vv, _tol_component(exp, ap, "v", tb)):
                return f"axis {i} v wrong at t={float(t_frac):g}"
            if aa is not None and not _result_close(
                    a, aa, _tol_component(exp, ap, "a", tb)):
                return f"axis {i} a wrong at t={float(t_frac):g}"
    return None


def compare(case_lines, result_lines, verbose=True, allow_unreported=False):
    """Validate result lines against expected many-axis plans.

    Returns the number of unexpected differences plus unjudged cases (0 when
    all pass).  Raises ValueError for empty/malformed files, mismatched ids,
    or bad syntax.
    """
    global LAST_UNJUDGED
    cases = parse_case_lines(case_lines) if isinstance(case_lines, (list, tuple)) else None
    if cases is None:
        cases = parse_case_lines(case_lines)
    results = parse_result_lines(result_lines)
    if not cases:
        raise ValueError("empty case file")
    if cases.keys() != results.keys():
        missing = sorted(cases.keys() - results.keys())[:5]
        extra = sorted(results.keys() - cases.keys())[:5]
        raise ValueError(f"mismatched result ids (missing {missing}, unknown {extra})")
    failures = 0
    unjudged = 0
    for key, case in cases.items():
        try:
            exp = expected(case)
        except Exception as exc:
            unjudged += 1
            if verbose:
                print(f"unjudged: {key} reference error: "
                      f"{type(exc).__name__}: {exc}")
            continue
        if isinstance(exp, ExpectedUnjudged):
            unjudged += 1
            if verbose:
                print(f"unjudged: {key} {exp.reason}")
            continue
        toks = results[key]
        n = case.n
        bad = None
        try:
            code = int(toks[0])
            duration = Fraction(float(toks[1]))
            reported = toks[2]
        except Exception:
            failures += 1
            if verbose:
                print(f"differs: {key} malformed result {toks}")
            continue
        if not allow_unreported and reported == "unreported":
            bad = f"unreported mode (expected {getattr(exp, 'reported', '?')})"
        elif isinstance(exp, ExpectedError):
            if code != exp.code:
                bad = f"code {code} != expected {exp.code}"
            elif reported != exp.reported:
                if not (allow_unreported and reported == "unreported"):
                    bad = f"reported {reported} != expected {exp.reported}"
            if len(toks) > 3 and code < 0:
                # A failed call must not return a trajectory.
                bad = bad or "error result carries state fields"
        else:
            if code not in (0, 1):
                bad = f"code {code} is not success"
            else:
                # Duration.
                T = exp.T
                if T.exact is not None and T.exact == 0:
                    if duration != 0:
                        bad = f"duration {float(duration)} != 0"
                else:
                    lo, hi = _tight_interval(T, REL_TOL / 16)
                    mid = (lo + hi) / 2
                    if not math.isfinite(float(toks[1])) or duration < 0:
                        bad = f"bad duration token {toks[1]}"
                    elif abs(duration - mid) > REL_TOL * mid + ETA:
                        bad = f"duration {float(duration):.17g} != expected {float(mid):.17g}"
                if bad is None and reported != exp.reported:
                    if not (allow_unreported and reported == "unreported"):
                        bad = f"reported {reported} != expected {exp.reported}"
                if bad is None:
                    try:
                        bad = _validate_success_result(exp, case, toks)
                    except (ValueError, IndexError) as exc:
                        bad = str(exc)
        if bad is not None:
            failures += 1
            if verbose and failures <= 15:
                print(f"differs: {key} {toks[:4]} :: {bad}")
    LAST_UNJUDGED = unjudged
    if verbose:
        print(f"{len(cases)} mode cases, {failures} unexpected differences, "
              f"{unjudged} unjudged.")
    return failures + unjudged


# ---------------------------------------------------------------------------
# Case generator and edge cases
# ---------------------------------------------------------------------------

def make_axis(p0, v0, a0, pf, vf, af, V, A, J,
              control="position", sync="Time", enabled=True):
    return InputAxis(p0, v0, a0, pf, vf, af, V, A, J,
                     control=control, sync=sync, enabled=enabled)


def sp(D=0.0, v0=0.0, a0=0.0, vf=0.0, af=0.0, V=1.0, A=1.0, J=1.0,
       p0=0.0, control="position", sync="Time", enabled=True, pf=None):
    if pf is None:
        pf = p0 + D
    return make_axis(p0, v0, a0, pf, vf, af, V, A, J, control, sync, enabled)


def make_case(key, specs, control="position", sync="Time", kind="modes"):
    axes = []
    for s in specs:
        if isinstance(s, InputAxis):
            if kind == "modes":
                axes.append(InputAxis(
                    **s.fields, control=control, sync=sync, enabled=s.enabled))
            else:
                axes.append(s)
            continue
        s = dict(s)
        c = s.pop("control", control)
        sy = s.pop("sync", sync)
        en = s.pop("enabled", True)
        if kind == "modes":
            c, sy = control, sync
        p0 = s.pop("p0", 0.0)
        if "pf" in s:
            pf = s.pop("pf")
        else:
            pf = p0 + s.pop("D", 0.0)
        axes.append(InputAxis(p0=p0, v0=s.pop("v0"), a0=s.pop("a0"),
                              pf=pf, vf=s.pop("vf"), af=s.pop("af"),
                              vmax=s.pop("V"), amax=s.pop("A"), jmax=s.pop("J"),
                              control=c, sync=sy, enabled=en))
    return ModeCase(key, axes, control, sync, line_kind=kind)


def oracle_cases():
    """Cases whose settings fit one Ruckig multi-DoF input (global mode, enabled mask)."""
    cases = []

    def add(key, specs, control="position", sync="Time"):
        cases.append(make_case(key, specs, control, sync, "modes"))

    # Blocked examples (time synchronization).
    add("blocked_accel", [
        sp(D=0, v0=1, vf=1, V=1, A=1, J=float("inf")),
        sp(D=1, v0=0, vf=0, V=1, A=1, J=float("inf"))])
    add("blocked_accel_swapped", [
        sp(D=1, v0=0, vf=0, V=1, A=1, J=float("inf")),
        sp(D=0, v0=1, vf=1, V=1, A=1, J=float("inf"))])
    add("blocked_jerk", [
        sp(D=0, v0=0, a0=1, vf=0, af=1, V=1, A=1, J=1),
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1)])
    add("blocked_jerk_swapped", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(D=0, v0=0, a0=1, vf=0, af=1, V=1, A=1, J=1)])

    # Rest to rest, 2 to 8 axes.
    for n in range(2, 9):
        specs = []
        for k in range(n):
            D = (-1) ** k * (0.5 + 0.37 * k)
            specs.append(sp(D=D, V=0.5 + 0.2 * (k % 3), A=0.4 + 0.25 * (k % 4),
                            J=0.8 + 0.3 * (k % 5)))
        add(f"rest_to_rest_{n}", specs)

    # Phase example in Time and Phase modes.
    example = [sp(D=10, V=1, A=10, J=float("inf")),
               sp(D=10, V=100, A=0.5, J=float("inf"))]
    add("phase_example_time", example, "position", "Time")
    add("phase_example_phase", example, "position", "Phase")

    # Time group arriving at vf = v_max, af = a_max, j_max = 1e4, T ~ 100:
    # shared T_S means no rounded-phase early end and no sync error.
    add("time_group_arriving_at_limits", [
        sp(D=99, v0=0, a0=0, vf=1, af=100, V=1, A=100, J=10000),
        sp(D=100, v0=0, a0=0, vf=1, af=100, V=1, A=100, J=10000),
    ])

    # Collinear with a negative u and one u = 0.
    add("collinear_negative_zero_phase", [
        sp(D=2, p0=1, V=1, A=1, J=float("inf")),
        sp(D=-2, p0=-2, V=5, A=0.5, J=float("inf")),
        sp(D=0, p0=5, V=1, A=1, J=float("inf")),
    ], "position", "Phase")

    # Rest-to-rest displacement-only tuples remain collinear with rescaled u
    # even after one displacement changes by 1 ulp (spec's row is ambiguous).
    d_ulp = math.nextafter(10.0, math.inf)
    add("collinear_rest_one_ulp", [
        sp(D=10, V=1, A=10, J=float("inf")),
        sp(D=d_ulp, V=100, A=0.5, J=float("inf")),
    ], "position", "Phase")

    # Moving collinear input, one velocity component changed by 1 ulp -> fallback.
    v_ulp = math.nextafter(0.5, math.inf)
    add("collinear_one_ulp_fallback", [
        sp(D=1, v0=0.5, a0=0.25, vf=0.5, af=0, V=1, A=1, J=1),
        sp(D=1, v0=v_ulp, a0=0.25, vf=0.5, af=0, V=1, A=1, J=1),
    ], "position", "Phase")

    # Collinear, scalar problem has no motion at any duration -> fallback to Time.
    add("scalar_no_motion_fallback", [
        sp(D=1, v0=0, a0=1, vf=0, af=0, V=1, A=10, J=10),
        sp(D=1, v0=0, a0=1, vf=0, af=0, V=10, A=1, J=0.1),
    ], "position", "Phase")

    # TimeIfNecessary: one rest target, one moving target.
    add("time_if_necessary_mixed", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(D=0.2, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1),
    ], "position", "TimeIfNecessary")

    # None: a faster axis with vf != 0 passes its target; limits hold to T.
    add("none_moving_target", [
        sp(D=1, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1),
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
    ], "position", "None")

    # None: continuation leaves the velocity limit -> ErrorSynchronizationCalculation.
    add("none_sync_error", [
        sp(D=0.5, v0=0, a0=0, vf=0, af=1, V=1, A=1, J=1),
        sp(D=10, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
    ], "position", "None")

    # Disabled axis with nonsense limits and target; plus all disabled.
    add("disabled_nonsense", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=1, D=1000, v0=2, a0=1, vf=-7, af=3, V=-1, A=0, J=-2,
           enabled=False),
    ])
    add("all_disabled", [
        sp(p0=1, D=5, v0=2, a0=1, vf=0, af=0, V=-1, A=-1, J=-1, enabled=False),
        sp(p0=-2, D=3, v0=-1, a0=0.5, vf=0, af=0, V=0, A=0, J=0, enabled=False),
    ])
    add("disabled_with_a0_nonzero_time", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=0, D=0, v0=0.25, a0=1.5, vf=0, af=0, V=-2, A=0, J=0,
           enabled=False),
    ])

    # One axis in every mode and control/limit kind.
    one = sp(D=1, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1)
    for sync in ("Time", "TimeIfNecessary", "Phase", "None"):
        add(f"one_axis_{sync.lower()}", [dict(D=1, v0=0, a0=0, vf=0.5, af=0,
                                              V=1, A=1, J=1, sync=sync)],
            "position", sync)
    add("one_axis_pstate_time", [sp(D=1, v0=0, vf=0, V=1, A=1, J=float("inf"))])
    add("one_axis_vstate_time", [sp(D=0, v0=0.5, a0=0.25, vf=1.0, af=0.0,
                                     V=1, A=1, J=1, control="velocity")],
        "velocity", "Time")
    add("one_axis_vaccel_time", [sp(D=0, v0=0.5, a0=0.25, vf=1.0, af=0.0,
                                     V=1, A=1, J=float("inf"), control="velocity")],
        "velocity", "Time")

    # Permuted axes.
    spec3 = [
        dict(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        dict(D=-0.4, v0=0.2, a0=-0.1, vf=-0.2, af=0.1, V=0.8, A=0.7, J=1.2),
        dict(D=0.7, v0=0.1, a0=0.2, vf=0, af=-0.3, V=1.2, A=0.5, J=2.0),
    ]
    add("permuted_base", spec3)
    add("permuted_reverse", spec3[::-1])
    add("permuted_rotated", [spec3[1], spec3[2], spec3[0]])

    # Error table rows representable globally.
    add("invalid_limit_lowest", [
        sp(D=1, V=1, A=1, J=1),
        sp(D=1, V=-1, A=1, J=1),
        sp(D=1, V=0, A=1, J=1)])
    add("invalid_target_af_inf_jerk", [
        sp(D=1, v0=0, vf=0, af=1, V=1, A=1, J=float("inf"))])
    # Current ranges: limits [1e-6, 1e9), no caps on positions, velocity
    # states or displacement; duration cap 7e3.
    add("limit_2e6_valid", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=2e6, J=1)])
    add("limit_upper_exclusive_invalid", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1e9, J=1)])
    add("position_p0_2e9_valid", [
        sp(D=1, p0=2e9, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=float("inf"))])
    add("disp_2e4_valid", [
        sp(D=20000, v0=0, a0=0, vf=0, af=0, V=10000, A=10000, J=float("inf"))])
    add("T_over_7e3_error", [
        sp(D=10002, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=float("inf"))])
    # Velocity states have no velocity range cap; p0 is any finite value.
    add("velocity_v0_2e6_valid", [
        sp(D=0, p0=0, v0=2_000_000, a0=0, vf=0, af=0, V=1, A=1e4,
           J=float("inf"), control="velocity")],
        "velocity", "Time")
    add("velocity_large_state_accepted", [
        sp(D=0, p0=1e12, v0=5000, a0=0, vf=0, af=0, V=1, A=1,
           J=float("inf"), control="velocity")],
        "velocity", "Time")

    # Random time-synchronized jerk-limited position cases (same shape as sync.py).
    rng = random.Random(11)

    def rest_axis():
        return dict(D=rng.uniform(-12, 12), v0=0, a0=0, vf=0, af=0,
                    V=rng.uniform(0.5, 5), A=rng.uniform(0.3, 5),
                    J=rng.uniform(0.5, 20))

    def general_axis():
        V, A, J = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)

        def state():
            u = rng.uniform(-V, V)
            return u, rng.uniform(-min(A, math.sqrt(2 * J * (V + u))),
                                  min(A, math.sqrt(2 * J * (V - u))))

        v0, a0 = state()
        vf, back = state()
        return dict(D=rng.uniform(-12, 12), v0=v0, a0=a0, vf=vf, af=-back,
                    V=V, A=A, J=J)

    for k in range(60):
        if k % 3 == 0:
            specs = [rest_axis() for _ in range(rng.randint(2, 8))]
            tag = "time_random_rest"
        elif k % 3 == 1:
            specs = [general_axis() for _ in range(rng.randint(2, 8))]
            tag = "time_random_general"
        else:
            specs = [rest_axis() if rng.random() < 0.5 else general_axis()
                     for _ in range(rng.randint(2, 8))]
            tag = "time_random_mixed"
        add(f"{tag}_{k}", specs)

    # Random acceleration-limited position cases.
    for k in range(25):
        specs = []
        for _ in range(rng.randint(2, 5)):
            V = rng.uniform(0.5, 5)
            A = rng.uniform(0.5, 5)
            v0 = rng.uniform(-V, V)
            vf = rng.uniform(-V, V)
            specs.append(sp(D=rng.uniform(-8, 8), v0=v0, vf=vf, V=V, A=A,
                            J=float("inf")))
        add(f"pstate_random_{k}", specs)

    # Random jerk-limited velocity-control cases.
    for k in range(25):
        specs = []
        for _ in range(rng.randint(2, 5)):
            A = rng.uniform(0.5, 5)
            J = rng.uniform(0.5, 20)
            specs.append(sp(D=0, v0=rng.uniform(-10, 10), a0=rng.uniform(-A, A),
                            vf=rng.uniform(-10, 10), af=rng.uniform(-A, A),
                            V=1, A=A, J=J, control="velocity"))
        add(f"vstate_random_{k}", specs, "velocity", "Time")

    # Random acceleration-limited velocity-control cases.
    for k in range(10):
        specs = []
        for _ in range(rng.randint(2, 4)):
            A = rng.uniform(0.5, 5)
            specs.append(sp(D=0, v0=rng.uniform(-20, 20), a0=0,
                            vf=rng.uniform(-20, 20), af=0, V=1, A=A,
                            J=float("inf"), control="velocity"))
        add(f"vaccel_random_{k}", specs, "velocity", "Time")

    # Random collinear phase cases (dyadic values ensure exact collinearity).
    u_sets = [(1, -1), (1, 2), (1, -0.5, 0), (0.5, 0.5), (2, -1, 0.5),
              (0, 1, -1)]
    for k, us in enumerate(u_sets):
        specs = []
        for idx, ui in enumerate(us):
            if ui == 0:
                specs.append(sp(D=0, p0=0.5 + idx, V=1, A=1, J=1))
            else:
                specs.append(sp(D=2 * ui, p0=idx * 0.25, V=abs(ui) * 2 + 1,
                                A=abs(ui) * 1 + 0.5, J=abs(ui) * 2 + 1))
        add(f"phase_collinear_rest_{k}", specs, "position", "Phase")

    # Random collinear phase with moving boundary states (dyadic).
    for k in range(4):
        specs = []
        us = (1, -2, 1) if k % 2 == 0 else (0.5, 1)
        for idx, ui in enumerate(us):
            if ui == 0:
                specs.append(sp(D=0, p0=idx, V=1, A=1, J=1))
            else:
                specs.append(sp(D=ui * 1, v0=ui * 0.25, a0=ui * 0.25,
                                vf=ui * 0.5, af=-ui * 0.25,
                                p0=idx * 0.5,
                                V=abs(ui) * 2, A=abs(ui) * 2, J=abs(ui) * 2))
        add(f"phase_collinear_moving_{k}", specs, "position", "Phase")

    # Phase velocity control with collinear dyadic velocities/accelerations.
    for k in range(3):
        us = (1, -2, 0) if k == 0 else ((0.5, 1) if k == 1 else (1,))
        specs = []
        for idx, ui in enumerate(us):
            p0 = idx * 1.25
            if ui == 0:
                specs.append(sp(D=0, p0=p0, v0=0, a0=0, vf=0, af=0,
                                V=1, A=1, J=1, control="velocity"))
            else:
                specs.append(sp(D=0, p0=p0, v0=ui * 0.5, a0=ui * 0.25,
                                vf=ui * 1.0, af=-ui * 0.25,
                                V=1, A=abs(ui) * 1 + 1, J=abs(ui) * 1 + 1,
                                control="velocity"))
        add(f"phase_velocity_collinear_{k}", specs, "velocity", "Phase")

    # Phase zero vector u = 0.
    add("phase_zero_u", [
        sp(D=0, p0=1, V=1, A=1, J=1),
        sp(D=0, p0=-3, V=2, A=2, J=2),
    ], "position", "Phase")

    # a0 is ignored in Phase collinearity when j_max = +inf.
    add("phase_infinite_jerk_a0_ignored", [
        sp(D=2, v0=0, a0=1, vf=0, af=0, V=1, A=1, J=float("inf")),
        sp(D=2, v0=0, a0=-2, vf=0, af=0, V=1, A=1, J=float("inf")),
    ], "position", "Phase")

    # An axis at rest at its target stays there in a Time group.
    add("rest_at_target_in_time_group", [
        sp(D=0, p0=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
    ])

    # All axes disabled with valid fields (T = 0; state at 0 is the current state).
    add("all_disabled_valid", [
        sp(p0=1, D=5, v0=2, a0=1, vf=0, af=0, V=1, A=1, J=1, enabled=False),
        sp(p0=-2, D=3, v0=-1, a0=0.5, vf=0, af=0, V=1, A=1, J=1, enabled=False),
    ])
    add("disabled_valid_nonsense_target", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=1, D=998, v0=2, a0=1, vf=0, af=0, V=1, A=0, J=0,
           enabled=False),
    ])
    add("disabled_v0_2e6_valid", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=1, D=0, v0=2_000_000, a0=0, vf=0, af=0, V=1, A=1, J=1,
           enabled=False),
    ])
    add("disabled_a0_2e6_valid", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=1, D=0, v0=0, a0=2_000_000, vf=0, af=0, V=1, A=1, J=1,
           enabled=False),
    ])
    add("disabled_position_p0_2e9_valid", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(p0=2e9, D=0, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1,
           enabled=False),
    ])
    # Disabled velocity-control axis: p0 has no range bound beyond finiteness.
    add("disabled_velocity_large_p0", [
        sp(D=0, v0=0, a0=0, vf=1, af=0, V=1, A=1, J=1, control="velocity"),
        sp(p0=1e12, D=0, v0=0.5, a0=0.25, vf=0, af=0, V=1, A=1, J=1,
           control="velocity", enabled=False),
    ], "velocity", "Time")

    # TimeIfNecessary variations: rest axis faster than moving axis, and all rest.
    add("time_if_necessary_rest_faster", [
        sp(D=0.01, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(D=0.2, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1),
    ], "position", "TimeIfNecessary")
    add("time_if_necessary_all_rest", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
        sp(D=0.1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
    ], "position", "TimeIfNecessary")

    # Phase cases where straight-line Phase is slower than Time (cross limits).
    add("phase_cross_limits_a", [
        sp(D=4, V=1, A=5, J=float("inf")),
        sp(D=4, V=10, A=0.25, J=float("inf")),
    ], "position", "Phase")
    add("phase_cross_limits_b", [
        sp(D=10, V=2, A=10, J=float("inf")),
        sp(D=10, V=100, A=0.5, J=float("inf")),
    ], "position", "Phase")

    # No axes at all (n = 0 -> ErrorInvalidInput).
    cases.append(ModeCase("no_axes", [], "position", "Time", "modes"))

    # Phase with a Time axis is in override cases below.
    # Phase fallback mixed control is in override cases below.
    return cases


def override_cases():
    """Cases with per-axis control/synchronization overrides (checker-only)."""
    cases = []

    def add(key, specs):
        cases.append(make_case(key, specs, "position", "Time", "overrides"))

    # Spec error case: a Time axis and a longer None axis.
    add("time_and_none_sync_error", [
        sp(D=0.5, v0=0, a0=0, vf=0, af=1, V=1, A=1, J=1, sync="Time"),
        sp(D=10, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, sync="None"),
    ])

    # Phase scalar group together with a Time axis.
    add("phase_with_time", [
        sp(D=2, V=1, A=1, J=1, sync="Phase"),
        sp(D=-2, V=3, A=0.5, J=2, sync="Phase"),
        sp(D=1, V=1, A=1, J=1, sync="Time"),
    ])
    add("phase_with_time_slower_time", [
        sp(D=2, V=1, A=1, J=1, sync="Phase"),
        sp(D=-2, V=3, A=0.5, J=2, sync="Phase"),
        sp(D=5, V=1, A=1, J=1, sync="Time"),
    ])

    # Mixed control interfaces in a Time group.
    add("mixed_controls_time", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, control="position",
           sync="Time"),
        sp(D=0, v0=0.5, a0=0.25, vf=1.0, af=0, V=1, A=1, J=1,
           control="velocity", sync="Time"),
    ])

    # Mixed control interfaces in a Phase group fall back to Time.
    add("mixed_controls_phase_fallback", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, control="position",
           sync="Phase"),
        sp(D=0, v0=0.5, a0=0.25, vf=1.0, af=0, V=1, A=1, J=1,
           control="velocity", sync="Phase"),
    ])

    # Per-axis Time/None mixing with no error.
    add("per_axis_mix_time_none", [
        sp(D=0.5, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, sync="Time"),
        sp(D=1, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1, sync="None"),
    ])

    # Per-axis TimeIfNecessary overrides with a Time axis.
    add("per_axis_time_if_necessary", [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1,
           sync="TimeIfNecessary"),
        sp(D=0.2, v0=0, a0=0, vf=0.5, af=0, V=1, A=1, J=1, sync="Time"),
    ])

    # Nonempty bounded scalar Phase set sharing no duration with a Time axis
    # falls back to Time (new spec fallback case).
    bounded_phase = [
        sp(D=1 / 32, v0=0, a0=1, vf=0.25, af=1, V=0.25, A=1, J=2,
           sync="Phase"),
        sp(D=1 / 32, v0=0, a0=1, vf=0.25, af=1, V=10, A=1, J=1,
           sync="Phase"),
    ]
    add("phase_bounded_scalar_fallback", bounded_phase + [
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, sync="Time"),
    ])
    add("phase_bounded_scalar_no_time", bounded_phase)

    # Disabled axis with non-finite current state (ErrorInvalidInput, axis 0).
    bad = sp(D=0, p0=float("nan"), v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1,
             enabled=False)
    add("disabled_nonfinite_state", [
        bad,
        sp(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1, sync="Time"),
    ])
    # Invalid ignored fields are accepted (velocity pf/vmax, position j=inf a0).
    add("ignored_fields_accepted", [
        sp(D=0, p0=0, pf=float("nan"), v0=0.5, a0=0.25, vf=1.0, af=0,
           V=-3, A=1, J=1, control="velocity", sync="Time"),
        sp(D=1, p0=0, v0=0, a0=float("nan"), pf=1, vf=0, af=0,
           V=1, A=1, J=float("inf"), control="position", sync="Time"),
    ])
    return cases


def all_cases():
    return oracle_cases() + override_cases()


def format_case_line(key, case):
    lines = []
    if case.line_kind == "modes":
        mask = "".join("1" if a.enabled else "0" for a in case.axes) or "-"
        tok = [key, "modes", str(len(case.axes)), case.global_control,
               case.global_sync, mask]
        for a in case.axes:
            for name in ("p0", "v0", "a0", "pf", "vf", "af", "vmax", "amax", "jmax"):
                tok.append(repr(float(getattr(a, name))))
        lines.append(" ".join(tok))
    else:
        tok = [key, "overrides", str(len(case.axes))]
        for a in case.axes:
            for name in ("p0", "v0", "a0", "pf", "vf", "af", "vmax", "amax", "jmax"):
                tok.append(repr(float(getattr(a, name))))
            tok += [a.control, a.sync, "1" if a.enabled else "0"]
        lines.append(" ".join(tok))
    return lines


def case_lines(which="all"):
    if which == "oracle":
        cases = oracle_cases()
    elif which == "overrides":
        cases = override_cases()
    else:
        cases = all_cases()
    yield "# id kind ... (many-axis modes reference cases)"
    for case in cases:
        yield from format_case_line(case.key, case)


def good_result_line(case, exp=None):
    """Build a valid result line for a Plan (for self-tests and checker tests)."""
    if exp is None:
        exp = expected(case)
    key = case.key
    axes = case.resolved()
    if isinstance(exp, ExpectedError):
        return f"{key} {exp.code} 0 {exp.reported}"
    if isinstance(exp, ExpectedUnjudged):
        raise ValueError(f"cannot build a result line for unjudged case: {exp.reason}")
    n = len(axes)
    T = exp.T
    # Compute expected position intervals for all axes.
    p_intervals = []
    states = []
    for i, ap in enumerate(exp.axes):
        p_iv, v_iv, a_iv = _close_expected_state(exp, ap)
        p_intervals.append(p_iv)
        p = (p_iv[0] + p_iv[1]) / 2 if p_iv is not None else Fraction(ap.axis.p0)
        v = (v_iv[0] + v_iv[1]) / 2 if v_iv is not None else Fraction(0)
        a = (a_iv[0] + a_iv[1]) / 2 if a_iv is not None else Fraction(0)
        states.append([p, v, a])
    # Active Phase axes share one scalar position.
    if exp.scalar is not None and not exp.scalar["zero"]:
        sc = exp.scalar
        if sc["control"] == "position":
            lo, hi = _tight_interval(T, REL_TOL)
            if exp.T_S is not None:
                cmp_t = compare_reals(exp.T_S, T, max_bits=240)
            else:
                cmp_t = 0
            if cmp_t < 0:
                s_iv = iv_sub((lo, hi), _tight_interval(exp.T_S, REL_TOL))
                delta = sc["delta"]
                sf, af = sc["sigmaf"], sc["alphaf"]
                a_cont = Fraction(0) if af == 0 else af
                s_iv = iv_add(iv_add((delta, delta), iv_scale(s_iv, sf)),
                              iv_scale(iv_mul(s_iv, s_iv), a_cont / 2))
                s_ref = (s_iv[0] + s_iv[1]) / 2
            else:
                s_ref = sc["delta"]
            for pos, idx in enumerate(exp.phase_axes):
                u = sc["u"][pos]
                p0 = Fraction(axes[idx].p0)
                states[idx][0] = p0 + u * s_ref
        else:
            phase_axes = [axes[k] for k in exp.phase_axes]
            _, _, A, J = _phase_limits(phase_axes, sc["u"])
            rng = _velocity_bounds_at_duration(
                sc["sigma0"], sc["alpha0"], sc["sigmaf"], sc["alphaf"],
                {"A": A, "jmax": J}, exp.T_S)
            if compare_reals(exp.T_S, T, max_bits=260) < 0:
                over = iv_sub(_tight_interval(T, REL_TOL),
                              _tight_interval(exp.T_S, REL_TOL))
            else:
                over = (Fraction(0), Fraction(0))
            acc = Fraction(0) if J == float("inf") else sc["alphaf"]
            s_iv = _continuation_p_from_base(rng, sc["sigmaf"], acc, over)
            s_ref = (s_iv[0] + s_iv[1]) / 2
            for pos, idx in enumerate(exp.phase_axes):
                u = sc["u"][pos]
                p0 = Fraction(axes[idx].p0)
                states[idx][0] = p0 + u * s_ref
    # Sample at t = 0 is the current state (j=inf acceleration is phase-dep.).
    zero_states = []
    for ap in exp.axes:
        axis = ap.axis
        p0, v0 = Fraction(axis.p0), Fraction(axis.v0)
        if not axis.enabled:
            zero_states.extend([p0, v0, Fraction(axis.a0)])
        elif is_rest_at_target(axis):
            zero_states.extend([p0, Fraction(0), Fraction(0)])
        elif axis.jmax == float("inf"):
            zero_states.extend([p0, v0, Fraction(0)])
        else:
            zero_states.extend([p0, v0, Fraction(axis.a0)])
    toks = [key, "0", repr(float(T.as_float())), exp.reported]
    for st in states:
        toks += [repr(float(x)) for x in st]
    T_zero = (exp.T.exact is not None and exp.T.exact == 0)
    toks += ["extra", "1" if T_zero else "2", "0"]
    toks += [repr(float(x)) for x in zero_states]
    if T_zero:
        return " ".join(toks)
    # One interior sample, chosen before the synchronized group's end when
    # possible, so Phase straight-line checks exercise a time inside (0, T).
    if exp.scalar is not None and exp.T_S is not None:
        t_lo, t_hi = _tight_interval(exp.T_S, REL_TOL)
        t_mid = (t_lo + t_hi) / 4
    else:
        t_lo, t_hi = _tight_interval(T, REL_TOL)
        t_mid = (t_lo + t_hi) / 4
    if t_mid <= 0:
        t_lo, t_hi = _tight_interval(T, REL_TOL)
        t_mid = (t_lo + t_hi) / 4
    mid_states = []
    for ap in exp.axes:
        p_iv, v_iv, a_iv = _close_expected_state(exp, ap, sample_t=t_mid)
        p = (p_iv[0] + p_iv[1]) / 2 if p_iv is not None else Fraction(ap.axis.p0)
        v = (v_iv[0] + v_iv[1]) / 2 if v_iv is not None else Fraction(0)
        a = (a_iv[0] + a_iv[1]) / 2 if a_iv is not None else Fraction(0)
        mid_states.append([p, v, a])
    if exp.scalar is not None and not exp.scalar["zero"]:
        sc = exp.scalar
        # Keep the Phase line consistent at the interior sample.  Before the
        # group end, choose a scalar position reachable from both ends.
        for pos, idx in enumerate(exp.phase_axes):
            u = sc["u"][pos]
            p0 = Fraction(axes[idx].p0)
            mid_states[idx] = [p0, Fraction(0), Fraction(0)]
        if sc["control"] == "position" and compare_reals(
                Exact(t_mid), exp.T_S, max_bits=240) < 0:
            phase_axes = [axes[k] for k in exp.phase_axes]
            _, V, _, _ = _phase_limits(phase_axes, sc["u"])
            left = max(Fraction(0), _tight_interval(exp.T_S, REL_TOL)[0] - t_mid)
            lo = max(-V * t_mid, sc["delta"] - V * left)
            hi = min(V * t_mid, sc["delta"] + V * left)
            s_mid = (lo + hi) / 2
            for pos, idx in enumerate(exp.phase_axes):
                mid_states[idx][0] = Fraction(axes[idx].p0) + sc["u"][pos] * s_mid
    # Keep placeholder positions reachable from both ends before own end.
    for i, ap in enumerate(exp.axes):
        ax = ap.axis
        if (ax.enabled and ax.control == "position"
                and not is_rest_at_target(ax)
                and (exp.scalar is None or i not in exp.phase_axes)
                and compare_reals(Exact(t_mid), ap.own_time, max_bits=240) < 0):
            V = ap.eff["V"]
            left = max(Fraction(0), _tight_interval(ap.own_time, REL_TOL)[0] - t_mid)
            lo = max(Fraction(ax.p0) - V * t_mid,
                     Fraction(ax.pf) - V * left)
            hi = min(Fraction(ax.p0) + V * t_mid,
                     Fraction(ax.pf) + V * left)
            mid_states[i][0] = (lo + hi) / 2
    toks += ["%.17g" % float(t_mid)]
    for st in mid_states:
        toks += [repr(float(x)) for x in st]
    return " ".join(toks)


# ---------------------------------------------------------------------------
# Self-test and command line
# ---------------------------------------------------------------------------

def self_test(verbose=False):
    exp = {}
    for case in all_cases():
        e = expected(case)
        exp[case.key] = e
    # Worked examples from the spec.
    e = exp["blocked_accel"]
    assert not isinstance(e, ExpectedError) and abs(e.T.as_float() - 4.0) < 1e-12
    e = exp["blocked_jerk"]
    assert not isinstance(e, ExpectedError) and abs(e.T.as_float() - 4.0) < 1e-12
    assert abs(exp["phase_example_time"].T.as_float() - 10.1) < 1e-12
    assert abs(exp["phase_example_phase"].T.as_float() - 12.0) < 1e-12
    assert exp["phase_example_phase"].reported == "scalar"
    assert exp["collinear_one_ulp_fallback"].reported == "fallback"
    assert exp["scalar_no_motion_fallback"].reported == "fallback"
    assert exp["all_disabled"].T.exact == 0
    assert isinstance(exp["none_sync_error"], ExpectedError)
    assert exp["none_sync_error"].code == ERROR_SYNC
    assert isinstance(exp["time_and_none_sync_error"], ExpectedError)
    assert exp["time_and_none_sync_error"].code == ERROR_SYNC
    assert exp["mixed_controls_phase_fallback"].reported == "fallback"
    assert exp["phase_collinear_moving_0"].reported == "scalar"
    assert exp["phase_zero_u"].reported == "scalar"
    # Updated text: ignored a0 at infinity, rest-at-target, new ranges,
    # bounded scalar Phase fallback.
    assert exp["phase_infinite_jerk_a0_ignored"].reported == "scalar"
    assert abs(exp["phase_infinite_jerk_a0_ignored"].T.as_float() - 3.0) < 1e-12
    assert abs(exp["rest_at_target_in_time_group"].T.as_float()
               - 3.1748021039363987) < 1e-9
    assert not isinstance(exp["disabled_v0_2e6_valid"], ExpectedError)
    assert not isinstance(exp["disabled_a0_2e6_valid"], ExpectedError)
    assert not isinstance(exp["disabled_position_p0_2e9_valid"], ExpectedError)
    assert not isinstance(exp["velocity_v0_2e6_valid"], ExpectedError)
    assert exp["T_over_7e3_error"].code == ERROR_DURATION
    assert exp["limit_upper_exclusive_invalid"].code == ERROR_INVALID
    assert not isinstance(exp["limit_2e6_valid"], ExpectedError)
    assert not isinstance(exp["position_p0_2e9_valid"], ExpectedError)
    assert not isinstance(exp["disp_2e4_valid"], ExpectedError)
    assert abs(exp["time_group_arriving_at_limits"].T.as_float() - 100.01686886723927) < 1e-9
    assert abs(exp["velocity_large_state_accepted"].T.as_float() - 5000.0) < 1e-9
    assert not isinstance(exp["disabled_velocity_large_p0"], ExpectedError)
    assert exp["phase_bounded_scalar_fallback"].reported == "fallback"
    assert exp["phase_bounded_scalar_no_time"].reported == "scalar"
    assert abs(exp["phase_bounded_scalar_no_time"].T.as_float() - 0.25) < 1e-12
    if verbose:
        print(f"{len(exp)} expected plans computed.")
    return exp


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command")
    cases_cmd = commands.add_parser("cases")
    cases_cmd.add_argument("--which", choices=("all", "oracle", "overrides"),
                           default="oracle")
    check = commands.add_parser("check")
    check.add_argument("cases", type=argparse.FileType())
    check.add_argument("results", type=argparse.FileType())
    check.add_argument("--strict", action="store_true")
    check.add_argument("--allow-unreported", action="store_true")
    args = parser.parse_args()
    if args.command == "cases":
        for line in case_lines(args.which):
            print(line)
        return 0
    self_test()
    if args.command == "check":
        fails = compare(args.cases, args.results, verbose=True,
                        allow_unreported=args.allow_unreported)
        return int(LAST_UNJUDGED > 0 or (args.strict and fails > 0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
