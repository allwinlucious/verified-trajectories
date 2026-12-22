"""Reference for spec/limits-and-durations.md and one-axis library spec.

EXACT: binary64 inputs are read as exact rationals (Fraction(float));
validation ranges, phase replay, finite sums of durations, sample overflow
thresholds, rational feasibility (velocity control and acceleration-limited
position control) and exact within-limit existence for those rows use exact
arithmetic.

NUMERIC (explicitly not exact spec constants):
  * jerk-limited position envelope contacts are algebraic roots located by
    Decimal root isolation; near an unresolved existence/boundary comparison
    motion_exists_within_limits raises Unjudged instead of guessing;
  * the fastest-recovery optimum is solved numerically by CasADi multiple
    shooting plus Decimal active-set polishing with the explicit tolerance
    RECOVERY_NUMERIC_REL_TOL (the spec's recovery constants are unfixed proof
    targets);
  * duration/endpoint/limit/sample error bounds are proof targets not fixed
    numerically by the specs; checkers use explicitly stated numeric
    tolerances for those, while exact geometry is replayed with Fractions.

A reference solver failure or unsupported case raises Unjudged; it is never
converted into an expected error result.  No code from Ruckig is used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction, Fraction as Q
from typing import Iterable, Optional

getcontext().prec = 100

# Library / limits constants.
L_LO = Q(Fraction(1e-6))
L_HI = Q(Fraction(1e9))
T_HI = Q(7000)
TAU = Q(Fraction(1e-12))
DELTA_LO = Q(Fraction(1e-6))
DELTA_HI = Q(Fraction(1e3))
ULP = Q(1, 2**52)
ETA = Q(1, 2**1074)
DEC_PREC = 100
DEC_TOL = Decimal("1e-24")
ROOT_TOL = Decimal("1e-55")
# The recovery reference is numeric (CasADi shooting + Decimal active-set
# polish); the spec's recovery constants epsilon_r, eta_r are unfixed proof
# targets.  This explicitly stated numeric tolerance is for the reference's
# recovery optimum comparisons, not a claim about the spec's exact bound.
RECOVERY_NUMERIC_REL_TOL = Q(1, 10**8)

CODE_WORKING = 0
CODE_FINISHED = 1
CODE_INVALID = -100
CODE_DURATION = -101

RESULT_CODES = {
    "Working": CODE_WORKING,
    "Finished": CODE_FINISHED,
    "ErrorInvalidInput": CODE_INVALID,
    "ErrorTrajectoryDuration": CODE_DURATION,
}


class Unjudged(RuntimeError):
    """The reference cannot decide or does not support this case.

    A checker must never convert its own failure, numeric ambiguity or an
    unsupported case into an expected result.  Callers treat this as a
    visible failure/unjudged outcome.
    """


def q(value) -> Q:
    """Exact rational value of a binary64 input (or Fraction/Decimal/integer)."""
    if isinstance(value, Q):
        return value
    if isinstance(value, Decimal):
        return Q(value)
    return Fraction(value)


def dec(value, prec: int = DEC_PREC) -> Decimal:
    """Exact-ish Decimal conversion under the module's precision."""
    if isinstance(value, Decimal):
        return +value
    value = q(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def with_prec(prec: int):
    class _Ctx:
        def __enter__(self_inner):
            self_inner.ctx = localcontext()
            self_inner.cm = self_inner.ctx.__enter__()
            self_inner.ctx.prec = prec
            return self_inner.ctx

        def __exit__(self_inner, *exc):
            return self_inner.cm.__exit__(*exc)

    return _Ctx()


def finite_binary64(value: Q) -> bool:
    """True when the exact rational rounds to a finite binary64 number.

    IEEE 754 round-to-nearest overflows to an infinity at the midpoint
    between the largest finite value and 2**1024.
    """
    if not isinstance(value, Q):
        value = q(value)
    limit = Q(2) ** 1024 - Q(2) ** 970  # midpoint, ties round to even (infinity)
    return abs(value) < limit


@dataclass(frozen=True)
class Problem:
    """One-axis input in exact rational form.

    j_max is None for +infinity.  Ignored fields may be None.  v_min and
    a_min are already resolved (defaults -v_max, -a_max).
    """

    control: str
    p0: Q
    v0: Q
    a0: Optional[Q]
    pf: Optional[Q]
    vf: Q
    af: Optional[Q]
    v_max: Optional[Q]
    a_max: Q
    j_max: Optional[Q]
    v_min: Optional[Q]
    a_min: Q
    t_min: Q = Q(0)
    discrete: bool = False
    delta: Optional[Q] = None

    @property
    def position(self) -> bool:
        return self.control == "position"

    @property
    def finite_jerk(self) -> bool:
        return self.j_max is not None

    @property
    def amax_abs_lower(self) -> Q:
        """Magnitude of the negative acceleration limit."""
        return -self.a_min


def problem_from_floats(
    control: str,
    p0: float,
    v0: float,
    a0: float,
    pf: float,
    vf: float,
    af: float,
    v_max: float,
    a_max: float,
    j_max: float,
    v_min: Optional[float] = None,
    a_min: Optional[float] = None,
    t_min: float = 0.0,
    discrete: bool = False,
    delta: Optional[float] = None,
) -> Problem:
    """Construct a Problem from binary64 values, handling ignored fields."""
    position = control == "position"
    finite_jerk = math.isfinite(j_max)
    vmax_q = q(v_max) if position else None
    vmin_q = (q(v_min) if v_min is not None else -vmax_q) if position else None
    amax_q = q(a_max)
    amin_q = q(a_min) if a_min is not None else -amax_q
    return Problem(
        control=control,
        p0=q(p0),
        v0=q(v0),
        a0=q(a0) if finite_jerk else None,
        pf=q(pf) if position else None,
        vf=q(vf),
        af=q(af),
        v_max=vmax_q,
        a_max=amax_q,
        j_max=q(j_max) if finite_jerk else None,
        v_min=vmin_q,
        a_min=amin_q,
        t_min=q(t_min),
        discrete=discrete,
        delta=q(delta) if delta is not None else None,
    )


# ---------------------------------------------------------------------------
# Exact integrals of piecewise-linear envelopes (no-jerk and velocity control)


def integrate_envelope(lines: Iterable[tuple[Q, Q]], duration: Q, take_min: bool) -> Q:
    """Exact integral on [0, duration] of the min/max of affine lines m*s + c."""
    lines = list(lines)
    points = {Q(0), duration}
    for i in range(len(lines)):
        m1, c1 = lines[i]
        for j in range(i + 1, len(lines)):
            m2, c2 = lines[j]
            if m1 != m2:
                s = (c2 - c1) / (m1 - m2)
                if 0 < s < duration:
                    points.add(s)
    ordered = sorted(points)
    total = Q(0)
    for left, right in zip(ordered, ordered[1:]):
        mid = (left + right) / 2
        values = [m * mid + c for m, c in lines]
        chosen = min(range(len(lines)), key=values.__getitem__) if take_min else \
            max(range(len(lines)), key=values.__getitem__)
        m, c = lines[chosen]
        total += m * (right * right - left * left) / 2 + c * (right - left)
    return total


def velocity_integral_bounds(problem: Problem, duration: Q):
    """(∫H, ∫G) of the acceleration envelopes, or None below |af-a0|/j."""
    if duration < 0:
        return None
    if not problem.finite_jerk:
        return None
    j = problem.j_max
    a0, af = problem.a0, problem.af
    if duration * j < abs(af - a0):
        return None
    T = duration
    lower_lines = [
        (Q(0), problem.a_min),
        (-j, a0),
        (j, af - j * T),
    ]
    upper_lines = [
        (Q(0), problem.a_max),
        (j, a0),
        (-j, af + j * T),
    ]
    return (integrate_envelope(lower_lines, T, False),
            integrate_envelope(upper_lines, T, True))


def velocity_control_feasible(problem: Problem, duration: Q) -> bool:
    """Exact feasibility of velocity control at an exact duration."""
    if duration < 0:
        return False
    dv = problem.vf - problem.v0
    if not problem.finite_jerk:
        # Constant acceleration in [a_min, a_max] exists.
        return problem.a_min * duration <= dv <= problem.a_max * duration
    bounds = velocity_integral_bounds(problem, duration)
    if bounds is None:
        return False
    return bounds[0] <= dv <= bounds[1]


# ---------------------------------------------------------------------------
# Acceleration-limited position control (j_max = infinity)


def position_no_jerk_endpoint_time(problem: Problem, v0: Q, vf: Q) -> Optional[Q]:
    """Least time to move velocity v0 -> vf under the acceleration bounds."""
    if vf >= v0:
        return (vf - v0) / problem.a_max
    return (v0 - vf) / (-problem.a_min)


def upper_displacement_no_jerk(duration: Q, v0: Q, vf: Q, v_cap: Q,
                               a_up: Q, a_down: Q) -> Optional[Q]:
    """Greatest displacement of duration T with v <= v_cap.

    a_up is the positive acceleration limit and a_down the magnitude of the
    negative one.  No lower velocity bound is imposed (the lower envelope is
    the mirror of this function).
    """
    if duration < 0 or v0 > v_cap or vf > v_cap:
        return None
    if vf >= v0:
        t_min = (vf - v0) / a_up
    else:
        t_min = (v0 - vf) / a_down
    if duration < t_min:
        return None
    T = duration
    if T == 0:
        return Q(0) if v0 == vf else None
    r1 = (v_cap - v0) / a_up
    r2 = (v_cap - vf) / a_down
    t_sat = r1 + r2
    if T >= t_sat:
        return v_cap * T - (v_cap - v0) ** 2 / (2 * a_up) - (v_cap - vf) ** 2 / (2 * a_down)
    denom = a_up + a_down
    dv = vf - v0
    s = (dv + a_down * T) / denom
    u = T - s
    return v0 * s + a_up * s * s / 2 + vf * u + a_down * u * u / 2


def position_no_jerk_bounds(problem: Problem, duration: Q):
    """Exact (L(T), U(T)) displacement bounds, or None if no motion."""
    if duration < 0:
        return None
    v0, vf = problem.v0, problem.vf
    vmax, vmin = problem.v_max, problem.v_min
    if v0 > vmax or v0 < vmin or vf > vmax or vf < vmin:
        return None
    upper = upper_displacement_no_jerk(
        duration, v0, vf, vmax, problem.a_max, -problem.a_min)
    if upper is None:
        return None
    mirrored = upper_displacement_no_jerk(
        duration, -v0, -vf, -vmin, -problem.a_min, problem.a_max)
    if mirrored is None:
        return None
    return (-mirrored, upper)


def position_no_jerk_feasible(problem: Problem, duration: Q) -> bool:
    if duration < 0:
        return False
    bounds = position_no_jerk_bounds(problem, duration)
    if bounds is None:
        return False
    D = problem.pf - problem.p0
    return bounds[0] <= D <= bounds[1]


# ---------------------------------------------------------------------------
# Jerk-limited position control: envelope contacts and feasibility


def _upper_displacement_scaled_dec(ts: Decimal, v0s: Decimal, a0: Decimal,
                                   vfs: Decimal, af: Decimal, V: Decimal,
                                   P: Decimal, N: Decimal) -> Optional[Decimal]:
    """Greatest displacement in jerk-1 scaled units (time * j, velocity * j).

    P is a_max, N = |a_min|, V = j * velocity upper cap.  Returns None when
    no motion of this duration stays under the velocity cap.
    """
    if ts < abs(af - a0) or a0 < -N or a0 > P or af < -N or af > P:
        return None
    left = v0s - a0 * a0 / 2
    right = vfs - af * af / 2

    def profile(b):
        p = min(P, (a0 + b) / 2)
        z = min(N, (ts - b - af) / 2)
        h = b + a0 - 2 * p
        k = ts - b - af - 2 * z
        return p, z, h, k

    def gap(b):
        p, z, h, k = profile(b)
        return (left + p * p + p * h) - (right + z * z + z * k)

    lo, hi = a0, ts + af
    g_lo, g_hi = gap(lo), gap(hi)
    scale = Decimal(1) + abs(left) + abs(right) + abs(a0) + abs(af) + abs(ts)
    tol = DEC_TOL * scale
    root_tol = ROOT_TOL * scale
    if g_lo > tol or g_hi < -tol:
        return None
    # gap is nondecreasing in b.
    for _ in range(400):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= root_tol:
            break
    b = (lo + hi) / 2
    p, z, h, k = profile(b)
    if min(p - a0, z + af, p + z, h, k) < -tol:
        return None
    m = left + p * p + p * h
    if p > tol and z > tol and m > V + tol:
        # Velocity cap binds: shorten both ramps to reach V and cruise.
        g1 = V - left
        g2 = V - right
        if g1 < -tol or g2 < -tol:
            return None
        if g1 <= P * P:
            if g1 < 0:
                return None
            p1, h1 = g1.sqrt(), Decimal(0)
        else:
            p1, h1 = P, (g1 - P * P) / P
        if g2 <= N * N:
            if g2 < 0:
                return None
            z1, k1 = g2.sqrt(), Decimal(0)
        else:
            z1, k1 = N, (g2 - N * N) / N
        if p1 - a0 < -tol or z1 + af < -tol or p1 + z1 < -tol:
            return None
        cruise = ts - ((2 * (p1 + z1) + h1 + k1 + af - a0))
        if cruise < -tol:
            return None
        cruise = max(cruise, Decimal(0))
        p, z, h, k, m = p1, z1, h1, k1, V
        cruise_term = V * cruise
    else:
        cruise_term = Decimal(0)
    offset = lambda base, acc: base * acc + acc ** 3 / 6  # noqa: E731
    return ((m + left) * (2 * p + h) + (m + right) * (2 * z + k)) / 2 \
        + cruise_term - offset(left, a0) + offset(right, af)


def position_jerk_bounds_dec(problem: Problem, duration: Decimal):
    """(L, U) displacement bounds of jerk-limited position at a Decimal time."""
    if duration < 0:
        return None
    j = dec(problem.j_max)
    ts = duration * j
    v0s, vfs = dec(problem.v0) * j, dec(problem.vf) * j
    a0, af = dec(problem.a0), dec(problem.af)
    P, N = dec(problem.a_max), dec(-problem.a_min)
    if a0 < -N or a0 > P or af < -N or af > P:
        return None
    if problem.v0 < problem.v_min or problem.v0 > problem.v_max or \
       problem.vf < problem.v_min or problem.vf > problem.v_max:
        return None
    Vup = j * dec(problem.v_max)
    upper_s = _upper_displacement_scaled_dec(ts, v0s, a0, vfs, af, Vup, P, N)
    if upper_s is None:
        return None
    Vlow = j * dec(-problem.v_min)
    lower_s = _upper_displacement_scaled_dec(
        ts, -v0s, -a0, -vfs, -af, Vlow, N, P)
    if lower_s is None:
        return None
    denom = j * j
    return (-lower_s / denom, upper_s / denom)


def position_jerk_feasible_number(problem: Problem, duration) -> bool:
    """Feasibility of jerk-limited position control at Fraction/Decimal time."""
    if isinstance(duration, Q):
        if duration < 0:
            return False
        d = dec(duration)
    else:
        if duration < 0:
            return False
        d = duration
    bounds = position_jerk_bounds_dec(problem, d)
    if bounds is None:
        return False
    D = dec(problem.pf - problem.p0)
    tol = DEC_TOL * (Decimal(1) + abs(D) + abs(bounds[0]) + abs(bounds[1]))
    return bounds[0] - tol <= D <= bounds[1] + tol


# ---------------------------------------------------------------------------
# Polynomial roots in Decimal (for asymmetric envelope contacts)


def _poly_value(coeffs, x):
    y = Decimal(0)
    for c in coeffs:
        y = y * x + c
    return y


def decimal_roots(coeffs, lo, hi):
    """All real roots in [lo, hi] of a polynomial (high-order coefficient first)."""
    coeffs = [c if isinstance(c, Decimal) else dec(c) for c in coeffs]
    scale = max(abs(c) for c in coeffs) or Decimal(1)
    coeffs = [c / scale for c in coeffs]
    span = max(Decimal(1), abs(lo), abs(hi))
    eps = ROOT_TOL * span
    if len(coeffs) == 2:
        x = -coeffs[1] / coeffs[0]
        if lo <= x <= hi:
            yield x
        return
    derivative = [c * (len(coeffs) - i - 1) for i, c in enumerate(coeffs[:-1])]
    left = lo
    f = _poly_value(coeffs, left)
    if abs(f) <= DEC_TOL:
        yield lo
    crit = sorted(set(decimal_roots(derivative, lo, hi))) if len(coeffs) > 2 else []
    points = [p for p in crit if lo < p < hi] + [hi]
    for right in points:
        g = _poly_value(coeffs, right)
        if abs(g) <= DEC_TOL:
            yield right
        if f * g < 0:
            lower, upper = left, right
            fl = f
            for _ in range(400):
                mid = (lower + upper) / 2
                if mid == lower or mid == upper:
                    break
                fm = _poly_value(coeffs, mid)
                if fm == 0:
                    lower = upper = mid
                    break
                if (fm > 0) == (fl > 0):
                    lower, fl = mid, fm
                else:
                    upper = mid
                if upper - lower <= eps:
                    break
            yield (lower + upper) / 2
        left, f = right, g


def _upper_contact_times_scaled(ds, v0s, a0, vfs, af, V, P, N):
    """All admissible upper-envelope contact durations in jerk-1 units."""
    left = v0s - a0 * a0 / 2
    right = vfs - af * af / 2
    W = ds + left * a0 - right * af + (a0 ** 3 - af ** 3) / 6
    c = right - left
    tol = DEC_TOL * (Decimal(1) + abs(left) + abs(right) + abs(W)
                     + abs(P) + abs(N) + abs(V))
    times = []

    def valid(p, z, h, k):
        return (min(p - a0, z + af, p + z, h, k) >= -tol
                and p <= P + tol and p >= a0 - tol
                and z <= N + tol and z >= -af - tol
                and p >= -N - tol and z >= -P - tol)

    def cap_allows(p, z, h):
        m = left + p * p + p * h
        return not (p > tol and z > tol and m > V + tol)

    def add(p, z, h, k):
        if not valid(p, z, h, k) or not cap_allows(p, z, h):
            return
        t = 2 * (p + z) + h + k + af - a0
        if t >= -tol:
            times.append(max(t, Decimal(0)))

    # Single full-jerk ramp.
    if c == 0 and abs(W) <= tol and af >= a0:
        times.append(max(af - a0, Decimal(0)))

    # No holds: x = p + z in (0, P + N].
    for x in decimal_roots([Decimal(1), Decimal(0), 4 * (left + right),
                            -4 * W, -c * c], Decimal(0), P + N):
        if x > tol:
            p = (x + c / x) / 2
            z = (x - c / x) / 2
            add(p, z, Decimal(0), Decimal(0))

    # Top hold: p = P, y = z.
    top_poly = [Decimal(1), 2 * P, P * P + c + left + right, 4 * P * right,
                (left + right) * (P * P + c) - 2 * P * W]
    for y in decimal_roots(top_poly, -N, N):
        h = (c + y * y - P * P) / P
        add(P, y, h, Decimal(0))

    # Bottom hold: z = N, y = p (l <-> r).
    bottom_poly = [Decimal(1), 2 * N, N * N - c + left + right, 4 * N * left,
                   (left + right) * (N * N - c) - 2 * N * W]
    for y in decimal_roots(bottom_poly, -N, P):
        k = (y * y - c - N * N) / N
        add(y, N, Decimal(0), k)

    # Both holds: p = P, z = N, solve for peak m.
    quad = [P + N, P * N * (P + N),
            P * N * (P * left + N * right) - N * left * left
            - P * right * right - 2 * P * N * W]
    for m in decimal_roots(quad, -V, V):
        h = (m - left - P * P) / P
        k = (m - right - N * N) / N
        add(P, N, h, k)

    # Cruise at the velocity cap.
    if V > 0:
        def ramp(g, cap):
            if g < 0:
                return None
            if g <= cap * cap:
                return 2 * g.sqrt()
            return cap + g / cap

        rise = ramp(V - left, P)
        fall = ramp(V - right, N)
        if rise is not None and fall is not None:
            cruise = (W - ((V + left) * rise + (V + right) * fall) / 2) / V
            if cruise >= -tol:
                t = rise + fall + cruise + af - a0
                if t >= -tol:
                    times.append(max(t, Decimal(0)))
    # De-duplicate close contacts.
    times.sort()
    out = []
    for t in times:
        if not out or abs(t - out[-1]) > tol * 100:
            out.append(t)
    return out


def upper_contact_times(problem: Problem):
    """Upper- and lower-envelope contact durations (in seconds, Decimal)."""
    if not problem.finite_jerk:
        return []
    j = dec(problem.j_max)
    ds = dec(problem.pf - problem.p0) * j * j
    v0s, vfs = dec(problem.v0) * j, dec(problem.vf) * j
    a0, af = dec(problem.a0), dec(problem.af)
    P, N = dec(problem.a_max), dec(-problem.a_min)
    Vup = dec(problem.v_max) * j
    Vlow = dec(-problem.v_min) * j
    times = []
    scaled = _upper_contact_times_scaled(ds, v0s, a0, vfs, af, Vup, P, N)
    times.extend(t / j for t in scaled)
    # Lower envelope is the mirror with both acceleration limits swapped.
    scaled = _upper_contact_times_scaled(-ds, -v0s, -a0, -vfs, -af, Vlow, N, P)
    times.extend(t / j for t in scaled)
    times.sort()
    out = []
    for t in times:
        if t >= 0 and (not out or abs(t - out[-1]) > DEC_TOL * (Decimal(1) + abs(t)) * 100):
            out.append(t)
    return out


def position_jerk_feasible(problem: Problem, duration) -> bool:
    return position_jerk_feasible_number(problem, duration)


# ---------------------------------------------------------------------------
# Reference optimal duration T*


def t_star_dec(problem: Problem) -> Optional[Decimal]:
    """Exact least feasible duration T* (Decimal), or None if no motion exists.

    An identical current/target state with zero displacement gives 0.
    """
    if problem.control == "velocity":
        if not problem.finite_jerk:
            dv = problem.vf - problem.v0
            if dv == 0:
                return Decimal(0)
            return dec(dv / problem.a_max if dv > 0 else dv / problem.a_min)
        return _velocity_t_star_dec(problem)
    if not problem.finite_jerk:
        return _position_no_jerk_t_star_dec(problem)
    return _position_jerk_t_star_dec(problem)


def _velocity_t_star_dec(problem: Problem) -> Optional[Decimal]:
    j = problem.j_max
    a0, af = problem.a0, problem.af
    if a0 < problem.a_min or a0 > problem.a_max or af < problem.a_min or af > problem.a_max:
        return None
    dv = problem.vf - problem.v0
    jq = problem.j_max
    direct_lhs = 2 * jq * dv
    direct_rhs = (a0 + af) * abs(af - a0)
    if direct_lhs == direct_rhs:
        return dec(abs(af - a0) / jq)
    if direct_lhs > direct_rhs:
        sigma = Decimal(1)
        a0d, afd, dvd = dec(a0), dec(af), dec(dv)
        P = dec(problem.a_max)
    else:
        sigma = Decimal(-1)
        a0d, afd, dvd = -dec(a0), -dec(af), -dec(dv)
        P = dec(-problem.a_min)
    jd = dec(jq)
    # In the chosen orientation the upper acceleration limit is P.
    qv = jd * dvd + (a0d * a0d + afd * afd) / 2
    if qv <= P * P:
        if qv < 0:
            return None
        root = qv.sqrt()
        return (2 * root - a0d - afd) / jd
    return dvd / P + ((P - a0d) ** 2 + (P - afd) ** 2) / (2 * jd * P)


def _position_no_jerk_upper_root(problem: Problem, v0: Q, vf: Q, v_cap: Q,
                                 a_up: Q, a_down: Q, target: Q):
    """All durations T>=0 where the upper displacement equals target."""
    roots = []
    if v_cap <= 0 or v0 > v_cap or vf > v_cap:
        return roots
    if vf >= v0:
        t_min_q = (vf - v0) / a_up
    else:
        t_min_q = (v0 - vf) / a_down
    Tmin = t_min_q
    t_sat = (v_cap - v0) / a_up + (v_cap - vf) / a_down
    # Saturated branch: linear in T.
    A = dec(a_up)
    N = dec(a_down)
    V = dec(v_cap)
    v0d, vfd, targetd = dec(v0), dec(vf), dec(target)
    Tsat = dec(t_sat)
    if V > 0:
        offset = (V - v0d) ** 2 / (2 * A) + (V - vfd) ** 2 / (2 * N)
        t_sat_root = (targetd + offset) / V
        if t_sat_root >= Tsat - DEC_TOL * (Decimal(1) + abs(Tsat)):
            roots.append(max(t_sat_root, Tsat))
    # Unsaturated quadratic.
    dv = vfd - v0d
    denom = A + N
    s0, s1 = dv / denom, N / denom
    u0, u1 = -dv / denom, A / denom
    c2 = A * s1 * s1 / 2 + N * u1 * u1 / 2
    c1 = v0d * s1 + vfd * u1 + A * s0 * s1 + N * u0 * u1
    c0 = v0d * s0 + vfd * u0 + A * s0 * s0 / 2 + N * u0 * u0 / 2
    roots.extend(t for t in _quadratic_roots(c2, c1, c0 - targetd)
                 if t >= dec(Tmin) - DEC_TOL * (Decimal(1) + abs(dec(Tmin)))
                 and t <= Tsat + DEC_TOL * (Decimal(1) + abs(Tsat)))
    return sorted(max(t, Decimal(0)) for t in roots)


def _quadratic_roots(a2: Decimal, a1: Decimal, a0: Decimal):
    if a2 == 0:
        return [-a0 / a1] if a1 != 0 else []
    disc = a1 * a1 - 4 * a2 * a0
    if disc < 0:
        return []
    scale = Decimal(1) + abs(a1 * a1) + abs(4 * a2 * a0)
    if abs(disc) <= DEC_TOL * scale:
        return [-a1 / (2 * a2)]
    root = disc.sqrt()
    return [(-a1 - root) / (2 * a2), (-a1 + root) / (2 * a2)]


def _position_no_jerk_critical_dec(problem: Problem):
    targets = [(problem.v0, problem.vf, problem.v_max, problem.a_max, -problem.a_min,
                problem.pf - problem.p0)]
    # Lower envelope is the mirror: -D = U_mirror.
    targets.append((-problem.v0, -problem.vf, -problem.v_min,
                    -problem.a_min, problem.a_max, -(problem.pf - problem.p0)))
    times = []
    for v0, vf, vcap, aup, adown, target in targets:
        times.extend(_position_no_jerk_upper_root(problem, v0, vf, vcap, aup, adown, target))
    # Endpoint minimum time.
    if problem.pf >= problem.p0 or True:
        v0, vf = problem.v0, problem.vf
        tmin = (vf - v0) / problem.a_max if vf >= v0 else (v0 - vf) / (-problem.a_min)
        times.append(dec(max(tmin, Q(0))))
    return sorted(t for t in set(times) if t >= 0 and abs(t) > 0 or t == 0)


def _position_no_jerk_t_star_dec(problem: Problem) -> Optional[Decimal]:
    # No motion if endpoints are outside the velocity limits.
    if problem.v0 < problem.v_min or problem.v0 > problem.v_max or \
       problem.vf < problem.v_min or problem.vf > problem.v_max:
        return None
    D = problem.pf - problem.p0
    if D == 0 and problem.v0 == problem.vf:
        return Decimal(0)
    candidates = []
    for t in _position_no_jerk_critical_dec(problem):
        if _feasible_dec(problem, t, slack=True):
            candidates.append(t)
    if not candidates:
        # Direct ramp boundary might not be a root; include Tmin.
        tmin = (problem.vf - problem.v0) / problem.a_max if problem.vf >= problem.v0 \
            else (problem.v0 - problem.vf) / (-problem.a_min)
        if _feasible_dec(problem, dec(tmin), slack=True):
            candidates.append(dec(tmin))
    return min(candidates) if candidates else None


def _position_jerk_t_star_dec(problem: Problem) -> Optional[Decimal]:
    a0, af = problem.a0, problem.af
    if a0 < problem.a_min or a0 > problem.a_max or af < problem.a_min or af > problem.a_max:
        return None
    if problem.v0 < problem.v_min or problem.v0 > problem.v_max or \
       problem.vf < problem.v_min or problem.vf > problem.v_max:
        return None
    D = problem.pf - problem.p0
    if D == 0 and problem.v0 == problem.vf and a0 == af:
        return Decimal(0)
    times = upper_contact_times(problem)
    if not times:
        return None
    # Pick the least contact time that is actually feasible (within tolerance).
    for t in times:
        if _feasible_dec(problem, t, slack=True):
            return t
    # If none passes due to exact boundary rounding, return the least time.
    return times[0] if _feasible_dec(problem, times[0], slack=True) else None


def _feasible_dec(problem: Problem, t: Decimal, slack: bool = False) -> bool:
    if t < 0:
        return False
    if problem.control == "velocity":
        if not problem.finite_jerk:
            dv = dec(problem.vf - problem.v0)
            return dec(problem.a_min) * t <= dv <= dec(problem.a_max) * t
        # Exact rational when t is rational; otherwise Decimal envelopes.
        bounds = _velocity_integral_bounds_dec(problem, t)
        if bounds is None:
            return False
        dv = dec(problem.vf - problem.v0)
        tol = DEC_TOL * (Decimal(1) + abs(dv)) if slack else Decimal(0)
        return bounds[0] - tol <= dv <= bounds[1] + tol
    if not problem.finite_jerk:
        bounds = _position_no_jerk_bounds_dec(problem, t)
        if bounds is None:
            return False
        D = dec(problem.pf - problem.p0)
        tol = DEC_TOL * (Decimal(1) + abs(D) + abs(bounds[0]) + abs(bounds[1])) \
            if slack else Decimal(0)
        return bounds[0] - tol <= D <= bounds[1] + tol
    bounds = position_jerk_bounds_dec(problem, t)
    if bounds is None:
        return False
    D = dec(problem.pf - problem.p0)
    tol = DEC_TOL * (Decimal(1) + abs(D) + abs(bounds[0]) + abs(bounds[1]))
    return bounds[0] - tol <= D <= bounds[1] + tol


def _velocity_integral_bounds_dec(problem: Problem, t: Decimal):
    j = dec(problem.j_max)
    a0, af = dec(problem.a0), dec(problem.af)
    if t * j < abs(af - a0) - DEC_TOL * (Decimal(1) + abs(af) + abs(a0)):
        if t * j < abs(af - a0) - Decimal("1e-80"):
            return None
    amin, amax = dec(problem.a_min), dec(problem.a_max)
    T = t
    lower_lines = [(Decimal(0), amin), (-j, a0), (j, af - j * T)]
    upper_lines = [(Decimal(0), amax), (j, a0), (-j, af + j * T)]
    return (_integrate_envelope_dec(lower_lines, T, False),
            _integrate_envelope_dec(upper_lines, T, True))


def _integrate_envelope_dec(lines, duration: Decimal, take_min: bool) -> Decimal:
    points = {Decimal(0), duration}
    for i in range(len(lines)):
        m1, c1 = lines[i]
        for k in range(i + 1, len(lines)):
            m2, c2 = lines[k]
            if m1 != m2:
                s = (c2 - c1) / (m1 - m2)
                if 0 < s < duration:
                    points.add(s)
    ordered = sorted(points)
    total = Decimal(0)
    for left, right in zip(ordered, ordered[1:]):
        mid = (left + right) / 2
        values = [m * mid + c for m, c in lines]
        idx = min(range(len(lines)), key=values.__getitem__) if take_min else \
            max(range(len(lines)), key=values.__getitem__)
        m, c = lines[idx]
        total += m * (right * right - left * left) / 2 + c * (right - left)
    return total


def _position_no_jerk_bounds_dec(problem: Problem, t: Decimal):
    def upper(v0, vf, cap, aup, adown):
        if t < 0 or v0 > cap or vf > cap:
            return None
        if vf >= v0:
            tmin = (vf - v0) / aup
        else:
            tmin = (v0 - vf) / adown
        if t < tmin - DEC_TOL * (Decimal(1) + abs(tmin)):
            return None
        Tsat = (cap - v0) / aup + (cap - vf) / adown
        if t >= Tsat:
            return cap * t - (cap - v0) ** 2 / (2 * aup) - (cap - vf) ** 2 / (2 * adown)
        denom = aup + adown
        dv = vf - v0
        s = (dv + adown * t) / denom
        u = t - s
        return v0 * s + aup * s * s / 2 + vf * u + adown * u * u / 2

    v0, vf = dec(problem.v0), dec(problem.vf)
    vmax, vmin = dec(problem.v_max), dec(problem.v_min)
    if v0 > vmax or v0 < vmin or vf > vmax or vf < vmin:
        return None
    up = upper(v0, vf, vmax, dec(problem.a_max), dec(-problem.a_min))
    low = upper(-v0, -vf, -vmin, dec(-problem.a_min), dec(problem.a_max))
    if up is None or low is None:
        return None
    return (-low, up)


def feasible_duration(problem: Problem, duration) -> bool:
    """Feasibility at a Fraction (exact paths) or Decimal time."""
    if isinstance(duration, Q):
        if duration < 0:
            return False
        if problem.control == "velocity":
            return velocity_control_feasible(problem, duration)
        if not problem.finite_jerk:
            return position_no_jerk_feasible(problem, duration)
        return position_jerk_feasible(problem, duration)
    if duration < 0:
        return False
    if problem.control == "velocity" and not problem.finite_jerk:
        dv = dec(problem.vf - problem.v0)
        return dec(problem.a_min) * duration <= dv <= dec(problem.a_max) * duration
    if problem.control == "velocity":
        bounds = _velocity_integral_bounds_dec(problem, duration)
        if bounds is None:
            return False
        dv = dec(problem.vf - problem.v0)
        return bounds[0] <= dv <= bounds[1]
    if not problem.finite_jerk:
        bounds = _position_no_jerk_bounds_dec(problem, duration)
        if bounds is None:
            return False
        D = dec(problem.pf - problem.p0)
        tol = DEC_TOL * (Decimal(1) + abs(D))
        return bounds[0] - tol <= D <= bounds[1] + tol
    return _feasible_dec(problem, duration)


def critical_times_dec(problem: Problem):
    """Times where feasibility can change, as Decimals (includes T*)."""
    if problem.control == "velocity":
        if not problem.finite_jerk:
            dv = problem.vf - problem.v0
            t = Decimal(0) if dv == 0 else dec(dv / problem.a_max if dv > 0 else dv / problem.a_min)
            return sorted({Decimal(0), max(t, Decimal(0))})
        t = _velocity_t_star_dec(problem)
        return sorted({Decimal(0), t}) if t is not None else [Decimal(0)]
    if not problem.finite_jerk:
        times = _position_no_jerk_critical_dec(problem)
        return sorted(set(times) | {Decimal(0)})
    times = upper_contact_times(problem)
    return sorted(set(times) | {Decimal(0)})


def motion_exists_within_limits(problem: Problem) -> bool:
    """Whether any duration admits a motion within the given limits.

    The decision is exact for the rational cases (velocity control and
    acceleration-limited position control).  For jerk-limited position control
    the candidate boundaries are algebraic envelope contacts; Decimal root
    isolation is used and an unresolved near-boundary evaluation raises
    Unjudged instead of guessing.
    """
    if problem.control == "velocity":
        if not problem.finite_jerk:
            # af must be 0 with j_max = infinity (target validity is checked
            # separately); acceleration can jump freely and any dv is possible.
            return problem.af == 0
        a0, af = problem.a0, problem.af
        return problem.a_min <= a0 <= problem.a_max and \
            problem.a_min <= af <= problem.a_max
    if not problem.finite_jerk:
        return problem.v_min <= problem.v0 <= problem.v_max and \
            problem.v_min <= problem.vf <= problem.v_max
    a0, af = problem.a0, problem.af
    if not (problem.a_min <= a0 <= problem.a_max and
            problem.a_min <= af <= problem.a_max):
        return False
    if not (problem.v_min <= problem.v0 <= problem.v_max and
            problem.v_min <= problem.vf <= problem.v_max):
        return False
    D = problem.pf - problem.p0
    if D == 0 and problem.v0 == problem.vf and a0 == af:
        return True
    # At the minimum velocity-profile duration T_min = |af-a0|/j the feasible
    # set can be a single point; include it and all envelope contacts (T=0 is
    # included above only when the states coincide).
    t_min = abs(af - a0) / problem.j_max
    candidates = [dec(t_min)] + list(upper_contact_times(problem))
    # Remove duplicates, keeping order.
    uniq = []
    for t in sorted(candidates):
        if t < 0:
            continue
        if not uniq or abs(t - uniq[-1]) > DEC_TOL * (Decimal(1) + abs(t)):
            uniq.append(t)
    for t in uniq:
        try:
            bounds = position_jerk_bounds_dec(problem, t)
        except Exception as exc:  # numerical failure is not a negative answer
            raise Unjudged(f"within-limit existence evaluation failed at {t}: {exc}") from exc
        if bounds is None:
            continue
        L, U = bounds
        Dd = dec(D)
        scale = Decimal(1) + abs(Dd) + abs(L) + abs(U)
        # The contact roots are algebraic and resolved numerically.  A contact
        # candidate whose residual is within the Decimal root-resolution band
        # is taken as the exact envelope equality; an intermediate residual is
        # ambiguous and reported as Unjudged; a binary64-scale difference is
        # clearly outside.
        margin = max(L - Dd, Dd - U)
        eq_band = Decimal("1e-35") * scale
        ambiguous_band = Decimal("1e-20") * scale
        if margin <= eq_band:
            return True
        if margin <= ambiguous_band:
            raise Unjudged("within-limit existence is numerically ambiguous "
                           f"at candidate duration {t}")
        # Otherwise clearly infeasible at this candidate.
    return False


def select_duration(problem: Problem, offset=Decimal(0), offset_q: Optional[Q] = None):
    """Least duration (Decimal) and optional discrete count k meeting t_min/timing.

    offset is a fixed recovery duration T_r added before the main motion.
    Returns (kind, duration, k) where kind is 'ok', 'duration_error', 'invalid'.
    """
    t_min_q = problem.t_min
    if t_min_q > T_HI:
        return ("duration_error", None, None)
    delta_q = problem.delta
    t_min_dec = dec(t_min_q)
    offset_d = dec(offset_q) if offset_q is not None else dec(offset)

    if not problem.discrete:
        lower_total = max(t_min_dec, offset_d)
        main_lower = max(Decimal(0), lower_total - offset_d)
        if feasible_duration(problem, main_lower):
            total = offset_d + main_lower
            if total > dec(T_HI):
                return ("duration_error", None, None)
            return ("ok", total, None)
        # Find the next feasible boundary point or interval start above
        # main_lower.  A critical boundary itself can be an isolated feasible
        # point (for example T* immediately before a blocked interval).
        crit = sorted(set(critical_times_dec(problem)) |
                      {Decimal(0), main_lower})
        candidates = []
        for t in crit:
            if t >= main_lower and feasible_duration(problem, t):
                candidates.append(t)
        for a, b in zip(crit, crit[1:]):
            if b <= main_lower:
                continue
            mid = (a + b) / 2
            if feasible_duration(problem, mid):
                candidates.append(max(a, main_lower))
        tail_start = crit[-1]
        if feasible_duration(problem, tail_start * 2 + 1):
            candidates.append(max(tail_start, main_lower))
        if candidates:
            candidate = min(candidates)
            # Ensure an approximate algebraic root is accepted at its boundary.
            if not feasible_duration(problem, candidate):
                for shift in (Decimal("1e-70"), Decimal("-1e-70"),
                              Decimal("1e-50")):
                    probe = candidate + shift
                    if probe >= main_lower and feasible_duration(problem, probe):
                        candidate = probe
                        break
            total = offset_d + candidate
            if total > dec(T_HI):
                return ("duration_error", None, None)
            return ("ok", total, None)
        # No feasible duration at or above lower.
        return ("invalid", None, None)

    # Discrete durations: total = k * delta.
    if delta_q is None:
        return ("invalid", None, None)
    if delta_q <= 0:
        return ("invalid", None, None)
    lower_k = max(0, _ceil_q(t_min_q / delta_q))
    candidates = {lower_k}
    crit = critical_times_dec(problem)
    for t in crit:
        # Consider k near t (including with recovery offset: k*delta ~ offset + t).
        for base in (t, t + offset_d):
            for shift in range(-3, 4):
                val = base / dec(delta_q) + Decimal(shift)
                for n in (math.floor(val), math.ceil(val), math.floor(val) + 1):
                    if n >= lower_k:
                        candidates.add(n)
    # Also consider the lower bound with offset.
    for t in (Decimal(0), t_min_dec):
        base = t + offset_d
        val = base / dec(delta_q)
        for n in (math.floor(val), math.ceil(val), math.floor(val) + 1):
            if n >= lower_k:
                candidates.add(n)
    for k in sorted(candidates):
        if k < 0:
            continue
        if k > 2**53:
            return ("duration_error", None, None)
        total = dec(delta_q) * k
        if total > dec(T_HI):
            return ("duration_error", None, None)
        main = total - offset_d
        if main < -DEC_TOL:
            continue
        if main < 0:
            main = Decimal(0)
        if feasible_duration(problem, main):
            return ("ok", total, k)
    # No candidate multiple works.  Distinguish duration cap from invalid.
    # If some feasible duration exists but its least grid point exceeds the cap:
    # candidate construction included the boundaries, so report invalid unless
    # a feasible main duration above 7e3 s exists.
    if feasible_duration(problem, Decimal(7000) + Decimal(1)):
        return ("duration_error", None, None)
    return ("invalid", None, None)


def _ceil_q(value: Q) -> int:
    return -((-value.numerator) // value.denominator)


# ---------------------------------------------------------------------------
# Recovery from out-of-limit states


@dataclass(frozen=True)
class RecoverySolution:
    t_r: Decimal
    end_state: tuple[Decimal, Decimal, Decimal]  # (p, v, a)
    phases: list[tuple[Decimal, Decimal]]         # (duration, jerk)
    discrete_k: Optional[int] = None
    total: Optional[Decimal] = None
    main_problem: Optional[Problem] = None
    main_trajectory: object = None


def _forced_recovery_prefix(problem: Problem, v0: Decimal, a0: Decimal,
                            p0: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal, list]:
    """Forced full-jerk ramp from an acceleration outside the limits."""
    j = dec(problem.j_max)
    P, N = dec(problem.a_max), dec(-problem.a_min)
    if a0 > P:
        tf = (a0 - P) / j
        jerk = -j
    elif a0 < -N:
        tf = (-N - a0) / j  # time for a0 to rise to -N at jerk +j
        jerk = j
    else:
        return Decimal(0), p0, v0, a0, []
    # a(t) = a0 + jerk*t; integrate position and velocity exactly.
    p1 = p0 + v0 * tf + a0 * tf * tf / 2 + jerk * tf ** 3 / 6
    v1 = v0 + a0 * tf + jerk * tf * tf / 2
    a1 = a0 + jerk * tf
    return tf, p1, v1, a1, [(tf, jerk)]


def _recovery_search_dec(problem: Problem):
    """Fastest recovery to the within-limits state set.

    Returns (T_r, p_end, v_end, a_end, phases) with Decimal values and phases
    (duration, jerk) in Decimal.  For position control with finite jerk the
    post-prefix problem is a time-optimal control of (v, a) with jerk bound
    and box/terminal constraints, solved by direct multiple shooting in
    CasADi; the active control sequence is snapped to the bang-bang/boundary
    arcs {-j, 0, +j} and re-solved with tight tolerances.
    """
    p0d, v0d = dec(problem.p0), dec(problem.v0)
    a0d = dec(problem.a0) if problem.a0 is not None else Decimal(0)
    if problem.control == "velocity":
        # Velocity control has no velocity limit or recovery velocity bounds.
        if not problem.finite_jerk:
            # With j_max = infinity acceleration is not state and af = 0.
            return Decimal(0), p0d, v0d, Decimal(0), []
        j = dec(problem.j_max)
        P, N = dec(problem.a_max), dec(-problem.a_min)
        if a0d > P:
            tf = (a0d - P) / j
            jerk = -j
        elif a0d < -N:
            tf = (a0d + N) / j
            jerk = j
        else:
            return Decimal(0), p0d, v0d, a0d, []
        p1, v1 = p0d, v0d
        phases = [(tf, jerk)]
        p1 = p0d + v0d * tf + a0d * tf * tf / 2 + jerk * tf ** 3 / 6
        v1 = v0d + a0d * tf + jerk * tf * tf / 2
        a1 = a0d + jerk * tf
        return tf, p1, v1, a1, phases

    if not problem.finite_jerk:
        # Only velocity can be outside.  Jump acceleration to the limit.
        vmax, vmin = dec(problem.v_max), dec(problem.v_min)
        if v0d > vmax:
            a = dec(problem.a_min)
            T = (v0d - vmax) / (-a)
        elif v0d < vmin:
            a = dec(problem.a_max)
            T = (vmin - v0d) / a
        else:
            return Decimal(0), p0d, v0d, Decimal(0), []
        p_end = p0d + v0d * T + a * T * T / 2
        v_end = v0d + a * T
        return T, p_end, v_end, Decimal(0), [(T, a)]

    j = dec(problem.j_max)
    P, N = dec(problem.a_max), dec(-problem.a_min)
    vmin, vmax = dec(problem.v_min), dec(problem.v_max)
    tf, ps, vs, as_, prefix = _forced_recovery_prefix(problem, v0d, a0d, p0d)
    Vlo = min(vmin, v0d - max(-a0d, Decimal(0)) ** 2 / (2 * j))
    Vhi = max(vmax, v0d + max(a0d, Decimal(0)) ** 2 / (2 * j))

    def inside(v, a):
        if not (-N <= a <= P and vmin <= v <= vmax):
            return False
        w = v + (a * abs(a)) / (2 * j)
        return vmin - DEC_TOL <= w <= vmax + DEC_TOL

    if inside(vs, as_):
        # The forced full-jerk prefix (possibly empty) already ends inside.
        return tf, ps, vs, as_, prefix

    modes, durations = _solve_recovery_modes(problem, float(vs), float(as_),
                                             float(Vlo), float(Vhi))
    # Build exact phases in Decimal from the refined modes/durations.
    phases = list(prefix)
    T_total = tf
    p_d, v_d, a_d = ps, vs, as_
    for dur, mode in zip(durations, modes):
        dd = dec(float(dur))
        uu = dec(mode)
        if dd <= Decimal("1e-18"):
            continue
        # integrate one constant-jerk phase exactly in Decimal
        p_d = p_d + v_d * dd + a_d * dd * dd / 2 + uu * dd ** 3 / 6
        v_d = v_d + a_d * dd + uu * dd * dd / 2
        a_d = a_d + uu * dd
        T_total += dd
        phases.append((dd, uu))
    return T_total, p_d, v_d, a_d, phases


def _eval_modes(v0, a0, modes, durations):
    v, a = v0, a0
    for u, d in zip(modes, durations):
        v = v + a * d + u * d * d / 2
        a = a + u * d
    return v, a


def _solve_recovery_modes(problem: Problem, vs: float, as_: float,
                          Vlo: float, Vhi: float):
    """Return (modes, durations) of a fastest recovery from (vs, as_)."""
    import casadi as ca
    j = float(dec(problem.j_max))
    P, N = float(dec(problem.a_max)), float(dec(-problem.a_min))
    vmin, vmax = float(dec(problem.v_min)), float(dec(problem.v_max))

    def run_free(M, u0, Tguess, tol):
        opti = ca.Opti()
        d = opti.variable(M)
        u = opti.variable(M)
        opti.subject_to(d >= 0)
        opti.subject_to(opti.bounded(-j, u, j))
        opti.set_initial(d, Tguess / M)
        opti.set_initial(u, u0)
        v, a = vs, as_
        for k in range(M):
            h, uk = d[k], u[k]
            a_next = a + uk * h
            v_next = v + a * h + uk * h * h / 2
            opti.subject_to(opti.bounded(-N, a_next, P))
            opti.subject_to(opti.bounded(Vlo, v_next, Vhi))
            v, a = v_next, a_next
        opti.subject_to(opti.bounded(vmin, v, vmax))
        opti.subject_to(opti.bounded(-N, a, P))
        w = v + a * ca.fabs(a) / (2 * j)
        opti.subject_to(opti.bounded(vmin, w, vmax))
        opti.minimize(ca.sum1(d))
        opti.solver("ipopt", {
            "ipopt.print_level": 0, "print_time": False, "ipopt.sb": "yes",
            "ipopt.tol": tol, "ipopt.acceptable_tol": max(tol * 100, 1e-10),
            "ipopt.max_iter": 1000, "ipopt.bound_relax_factor": 0,
            "ipopt.constr_viol_tol": tol,
        })
        sol = opti.solve()
        ds = [float(sol.value(d[k])) for k in range(M)]
        us = [float(sol.value(u[k])) for k in range(M)]
        return ds, us

    def run_fixed(modes, d0, tol=1e-14):
        M = len(modes)
        opti = ca.Opti()
        d = opti.variable(M)
        opti.subject_to(d >= 0)
        opti.set_initial(d, d0)
        v, a = vs, as_
        for k in range(M):
            h, uk = d[k], modes[k]
            a_next = a + uk * h
            v_next = v + a * h + uk * h * h / 2
            opti.subject_to(opti.bounded(-N, a_next, P))
            opti.subject_to(opti.bounded(Vlo, v_next, Vhi))
            v, a = v_next, a_next
        opti.subject_to(opti.bounded(vmin, v, vmax))
        opti.subject_to(opti.bounded(-N, a, P))
        w = v + a * ca.fabs(a) / (2 * j)
        opti.subject_to(opti.bounded(vmin, w, vmax))
        opti.minimize(ca.sum1(d))
        opti.solver("ipopt", {
            "ipopt.print_level": 0, "print_time": False, "ipopt.sb": "yes",
            "ipopt.tol": tol, "ipopt.acceptable_tol": max(tol * 100, 1e-12),
            "ipopt.max_iter": 1000, "ipopt.bound_relax_factor": 0,
            "ipopt.constr_viol_tol": tol,
        })
        sol = opti.solve()
        return [float(sol.value(d[k])) for k in range(M)]

    # Candidate mode sequences from free-control solves.  Try a few
    # initial guesses; the convex shooting problem is small.
    best = None
    guesses = []
    # A reasonable duration scale from the state and limits.
    dv = abs(vs - max(vmin, min(vmax, vs))) if vs < vmin or vs > vmax else 0.0
    accel = abs(as_ - max(-N, min(P, as_)))
    jj = max(j, 1e-30)
    base = max(1e-6, dv / max(P, N, 1e-12) + accel / jj + 1.0)
    for M in (2, 3, 4):
        for u0 in (-j, j, 0.0):
            for scale in (1.0, 0.5, 2.0):
                guesses.append((M, u0, max(1e-6, base * scale)))
    for M, u0, Tguess in guesses:
        try:
            ds, us = run_free(M, u0, Tguess, 1e-10)
        except Exception:
            continue
        # Extract significant arcs, snapping controls to {-j, 0, j}.
        total = sum(ds)
        modes = []
        durations = []
        for d, u in zip(ds, us):
            if d <= max(1e-7 * total, 1e-10):
                continue
            snapped = min((-j, 0.0, j), key=lambda val: abs(val - u))
            if abs(snapped - u) > 0.05 * j and j > 0:
                # Keep an interior control only if it is substantial; it is
                # usually a numerical artifact near a switch.
                if d < 0.05 * total:
                    continue
            # Merge adjacent equal modes.
            if modes and abs(modes[-1] - snapped) <= 1e-12 * max(1.0, j):
                durations[-1] += d
            else:
                modes.append(snapped)
                durations.append(d)
        if not modes:
            continue
        # Refine fixed modes at tight tolerance.
        try:
            refined = run_fixed(modes, durations, 1e-14)
        except Exception:
            refined = durations
        try:
            polished = _polish_fixed_modes(vs, as_, modes, refined, Vlo, Vhi,
                                           P, N, j, vmin, vmax)
            if abs(sum(polished) - sum(refined)) < 1e-5 * max(1.0, sum(refined)):
                refined = polished
        except Exception:
            pass
        v_end, a_end = _eval_modes(vs, as_, modes, refined)
        T_ref = sum(refined)
        # Validity check with a small tolerance.
        scale = max(1.0, abs(vmin), abs(vmax), P, N, j)
        tol = 1e-6 * scale
        if not (-N - tol <= a_end <= P + tol and vmin - tol <= v_end <= vmax + tol):
            continue
        w_end = v_end + a_end * abs(a_end) / (2 * j)
        if not (vmin - tol <= w_end <= vmax + tol):
            continue
        if best is None or T_ref < best[0] - 1e-9 * max(1.0, T_ref):
            best = (T_ref, modes, refined)
    if best is None:
        raise Unjudged("numeric recovery solver could not find a fastest recovery")
    return best[1], best[2]


# ---------------------------------------------------------------------------
# Reference phase construction at a chosen duration


def _line_points(lines, duration: Q):
    pts = {Q(0), duration}
    for i in range(len(lines)):
        m1, c1 = lines[i]
        for j in range(i + 1, len(lines)):
            m2, c2 = lines[j]
            if m1 != m2:
                s = (c2 - c1) / (m1 - m2)
                if 0 < s < duration:
                    pts.add(s)
    return sorted(pts)


def _envelope_value(lines, s: Q, take_min: bool) -> Q:
    vals = [m * s + c for m, c in lines]
    return min(vals) if take_min else max(vals)


def velocity_control_phases_exact(problem: Problem, duration: Q):
    """Jerk phases for velocity control at a feasible exact duration."""
    if not problem.finite_jerk:
        if duration == 0:
            return []
        a = (problem.vf - problem.v0) / duration
        if not (problem.a_min <= a <= problem.a_max):
            raise ValueError("infeasible velocity motion")
        return [(duration, a)]
    j = problem.j_max
    T = duration
    dv = problem.vf - problem.v0
    lower_lines = [(Q(0), problem.a_min), (-j, problem.a0), (j, problem.af - j * T)]
    upper_lines = [(Q(0), problem.a_max), (j, problem.a0), (-j, problem.af + j * T)]
    L = integrate_envelope(lower_lines, T, False)
    U = integrate_envelope(upper_lines, T, True)
    tol = Q(1, 10**30) * (Q(1) + abs(dv) + abs(L) + abs(U))
    if dv < L - tol or dv > U + tol:
        raise ValueError("infeasible velocity motion")
    pts = sorted(set(_line_points(lower_lines, T)) |
                 set(_line_points(upper_lines, T)) | {Q(0), T})
    if U == L:
        weight = Q(1) if dv >= U - tol else Q(0)
    else:
        weight = min(Q(1), max(Q(0), (dv - L) / (U - L)))
    vals = []
    for s in pts:
        lo = _envelope_value(lower_lines, s, False)
        hi = _envelope_value(upper_lines, s, True)
        vals.append(lo + weight * (hi - lo))
    phases = []
    for i in range(len(pts) - 1):
        dt = pts[i + 1] - pts[i]
        if dt > 0:
            jerk = (vals[i + 1] - vals[i]) / dt
            if abs(jerk) > j:
                # allow only tiny Decimal-independent rounding; exact rationals should obey
                if abs(jerk) > j * (1 + Q(1, 10**30)):
                    raise ValueError("jerk over limit in reference profile")
            if phases and phases[-1][1] == jerk:
                phases[-1] = (phases[-1][0] + dt, jerk)
            else:
                phases.append((dt, jerk))
    return phases


def position_no_jerk_phases_exact(problem: Problem, duration: Q):
    """Constant-acceleration phases for acceleration-limited position control."""
    if duration == 0:
        return []
    T = duration
    D = problem.pf - problem.p0
    v0, vf = problem.v0, problem.vf
    vmax, vmin = problem.v_max, problem.v_min
    a_up, a_down = problem.a_max, -problem.a_min
    lower_lines = [(Q(0), vmin), (problem.a_min, v0), (problem.a_max, vf - problem.a_max * T)]
    upper_lines = [(Q(0), vmax), (problem.a_max, v0), (problem.a_min, vf - problem.a_min * T)]
    L = integrate_envelope(lower_lines, T, False)
    U = integrate_envelope(upper_lines, T, True)
    tol = Q(1, 10**30) * (Q(1) + abs(D) + abs(L) + abs(U))
    if D < L - tol or D > U + tol:
        raise ValueError("infeasible position motion")
    pts = sorted(set(_line_points(lower_lines, T)) |
                 set(_line_points(upper_lines, T)) | {Q(0), T})
    if U == L:
        weight = Q(1) if D >= U - tol else Q(0)
    else:
        weight = min(Q(1), max(Q(0), (D - L) / (U - L)))
    vels = []
    for s in pts:
        lo = _envelope_value(lower_lines, s, False)
        hi = _envelope_value(upper_lines, s, True)
        vels.append(lo + weight * (hi - lo))
    phases = []
    for i in range(len(pts) - 1):
        dt = pts[i + 1] - pts[i]
        if dt > 0:
            u = (vels[i + 1] - vels[i]) / dt
            if not (problem.a_min <= u <= problem.a_max):
                if not (problem.a_min * (1 - Q(1, 10**30)) <= u <= problem.a_max * (1 + Q(1, 10**30))):
                    raise ValueError("acceleration over limit in reference profile")
            if phases and phases[-1][1] == u:
                phases[-1] = (phases[-1][0] + dt, u)
            else:
                phases.append((dt, u))
    return phases


def _upper_profile_jerk_dec(problem: Problem, duration: Decimal):
    """Upper extremal acceleration profile for jerk-limited position control.

    Returns (phases_duration_jerk_decimal, displacement_decimal) in original
    units, or None if no motion of this duration respects the upper velocity
    bound.  The profile achieves the greatest displacement U(T).
    """
    if not problem.finite_jerk or duration < 0:
        return None
    jd = dec(problem.j_max)
    ts = duration * jd
    v0s, vfs = dec(problem.v0) * jd, dec(problem.vf) * jd
    a0, af = dec(problem.a0), dec(problem.af)
    P, N = dec(problem.a_max), dec(-problem.a_min)
    V = dec(problem.v_max) * jd
    if ts < abs(af - a0) or a0 < -N or a0 > P or af < -N or af > P:
        return None
    if dec(problem.v0) > dec(problem.v_max) or dec(problem.vf) > dec(problem.v_max):
        return None
    left = v0s - a0 * a0 / 2
    right = vfs - af * af / 2

    def make_profile(b):
        p = min(P, (a0 + b) / 2)
        z = min(N, (ts - b - af) / 2)
        h = b + a0 - 2 * p
        k = ts - b - af - 2 * z
        return p, z, h, k

    def gap(b):
        p, z, h, k = make_profile(b)
        return (left + p * p + p * h) - (right + z * z + z * k)

    lo, hi = a0, ts + af
    scale = Decimal(1) + abs(left) + abs(right) + abs(a0) + abs(af) + abs(ts)
    tol = DEC_TOL * scale
    root_tol = ROOT_TOL * scale
    if gap(lo) > tol or gap(hi) < -tol:
        return None
    for _ in range(400):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= root_tol:
            break
    b = (lo + hi) / 2
    p, z, h, k = make_profile(b)
    if min(p - a0, z + af, p + z, h, k) < -tol:
        return None
    m = left + p * p + p * h
    phases_scaled = []
    if p > tol and z > tol and m > V + tol:
        g1, g2 = V - left, V - right
        if g1 < -tol or g2 < -tol:
            return None
        if g1 <= P * P:
            p1, h1 = (g1.sqrt() if g1 >= 0 else Decimal(0)), Decimal(0)
        else:
            p1, h1 = P, (g1 - P * P) / P
        if g2 <= N * N:
            z1, k1 = (g2.sqrt() if g2 >= 0 else Decimal(0)), Decimal(0)
        else:
            z1, k1 = N, (g2 - N * N) / N
        if p1 - a0 < -tol or z1 + af < -tol or p1 + z1 < -tol:
            return None
        cruise = ts - ((2 * (p1 + z1) + h1 + k1 + af - a0))
        if cruise < -tol:
            return None
        cruise = max(cruise, Decimal(0))
        phases_scaled = [
            (p1 - a0, Decimal(1)), (h1, Decimal(0)), (p1, Decimal(-1)),
            (cruise, Decimal(0)), (z1, Decimal(-1)), (k1, Decimal(0)),
            (z1 + af, Decimal(1)),
        ]
        m = V
        # displacement formula includes cruise
        offset = lambda base, acc: base * acc + acc ** 3 / 6  # noqa: E731
        disp_scaled = ((V + left) * (2 * p1 + h1) + (V + right) * (2 * z1 + k1)) / 2 \
            + V * cruise - offset(left, a0) + offset(right, af)
    else:
        phases_scaled = [
            (p - a0, Decimal(1)), (h, Decimal(0)), (p + z, Decimal(-1)),
            (k, Decimal(0)), (z + af, Decimal(1)),
        ]
        offset = lambda base, acc: base * acc + acc ** 3 / 6  # noqa: E731
        disp_scaled = ((m + left) * (2 * p + h) + (m + right) * (2 * z + k)) / 2 \
            - offset(left, a0) + offset(right, af)
    # Convert scaled time to seconds (divide by j) and jerk to original units
    # (multiply slope da/dtau by j).  Omit zero-length phases.
    phases = []
    for dur_s, slope in phases_scaled:
        if dur_s > root_tol * 100:
            phases.append((dur_s / jd, slope * jd))
    disp = disp_scaled / (jd * jd)
    return phases, disp


def _profile_accel_at(phases, t: Decimal, a_start: Decimal) -> Decimal:
    """Evaluate acceleration of a jerk-phase profile at time t (0<=t<=T)."""
    a = a_start
    rem = t
    for d, u in phases:
        if rem <= 0:
            break
        step = d if rem >= d else rem
        a = a + u * step
        rem -= step
    return a


def position_jerk_phases_dec(problem: Problem, duration: Decimal):
    """Phases (duration, jerk) in Decimal for jerk-limited position control."""
    if duration == 0:
        return []
    upper = _upper_profile_jerk_dec(problem, duration)
    if upper is None:
        raise ValueError("infeasible position motion (upper)")
    # Lower profile is the negation of the upper profile of the mirror.
    mirrored = replace(
        problem,
        p0=problem.p0,
        v0=-problem.v0,
        a0=-problem.a0,
        vf=-problem.vf,
        af=-problem.af,
        v_max=-problem.v_min,
        v_min=-problem.v_max,
        a_max=-problem.a_min,
        a_min=-problem.a_max,
    )
    # _upper_profile_jerk_dec uses v_max and (a_max, a_min); mirrored is valid.
    lower = _upper_profile_jerk_dec(mirrored, duration)
    if lower is None:
        raise ValueError("infeasible position motion (lower)")
    upper_phases, U = upper
    lower_phases_m, U_m = lower
    lower_phases = [(d, -u) for d, u in lower_phases_m]
    L = -U_m
    D = dec(problem.pf - problem.p0)
    tol = DEC_TOL * (Decimal(1) + abs(D) + abs(U) + abs(L))
    if D < L - tol or D > U + tol:
        raise ValueError("infeasible position motion")
    if U - L <= tol:
        weight = Decimal(1) if abs(D - U) <= tol else Decimal(0)
    else:
        weight = (D - L) / (U - L)
    weight = min(Decimal(1), max(Decimal(0), weight))
    # Breakpoints from both phase lists.
    def cumulative(phases):
        out = [Decimal(0)]
        for d, _ in phases:
            out.append(out[-1] + d)
        return out

    cu = cumulative(upper_phases)
    cl = cumulative(lower_phases)
    times = sorted({Decimal(0), duration} | set(cu) | set(cl))
    # Merge times closer than a small tolerance.
    merged = []
    for t in times:
        if not merged or t - merged[-1] > DEC_TOL * max(Decimal(1), duration):
            merged.append(t)
    if merged[-1] != duration:
        merged.append(duration)
    a0 = dec(problem.a0)
    acc_vals = []
    for t in merged:
        au = _profile_accel_at(upper_phases, min(t, duration), a0)
        al = _profile_accel_at(lower_phases, min(t, duration), a0)
        acc_vals.append(al + weight * (au - al))
    phases = []
    tiny = DEC_TOL * max(Decimal(1), duration)
    for i in range(len(merged) - 1):
        dt = merged[i + 1] - merged[i]
        if dt <= tiny:
            continue
        jerk = (acc_vals[i + 1] - acc_vals[i]) / dt
        if phases and abs(phases[-1][1] - jerk) <= DEC_TOL * max(Decimal(1), abs(jerk)):
            phases[-1] = (phases[-1][0] + dt, phases[-1][1])
        else:
            phases.append((dt, jerk))
    return phases


def _state_after_modes_float(v0, a0, modes, durations):
    v, a = v0, a0
    nodes = [(v, a)]
    for u, d in zip(modes, durations):
        v = v + a * d + u * d * d / 2
        a = a + u * d
        nodes.append((v, a))
    return nodes


def _polish_fixed_modes(vs, as_, modes, durations, Vlo, Vhi, P, N, j, vmin, vmax):
    """Refine durations by solving active constraints in high-precision Decimal.

    Float evaluation of v(d) loses the sign near a limit (Sterbenz rounding);
    residuals and feasibility here use exact Decimal dynamics from the exact
    binary64 values of the inputs, while scipy's root adjusts the float
    durations.
    """
    from itertools import combinations
    from scipy.optimize import root

    M = len(modes)
    if M == 0:
        return durations
    Dvs, Das = Decimal(vs), Decimal(as_)
    Dj = Decimal(j)
    DVlo, DVhi = Decimal(Vlo), Decimal(Vhi)
    DP, DN = Decimal(P), Decimal(N)
    Dvmin, Dvmax = Decimal(vmin), Decimal(vmax)
    Dmodes = [Decimal(m) for m in modes]

    def nodes_dec(durs):
        v, a = Dvs, Das
        nodes = [(v, a)]
        for u, d in zip(Dmodes, durs):
            dd = d if isinstance(d, Decimal) else Decimal(d)
            v = v + a * dd + u * dd * dd / 2
            a = a + u * dd
            nodes.append((v, a))
        return nodes

    def make_constraints(durs):
        nodes = nodes_dec(durs)
        vals = []
        for k in range(1, len(nodes)):
            v, a = nodes[k]
            vals.append((f"node{k}_a_upper", DP - a,
                         lambda d, k=k: DP - nodes_dec(d)[k][1]))
            vals.append((f"node{k}_a_lower", a + DN,
                         lambda d, k=k: nodes_dec(d)[k][1] + DN))
            vals.append((f"node{k}_v_upper", DVhi - v,
                         lambda d, k=k: DVhi - nodes_dec(d)[k][0]))
            vals.append((f"node{k}_v_lower", v - DVlo,
                         lambda d, k=k: nodes_dec(d)[k][0] - DVlo))
        v, a = nodes[-1]
        w = v + a * abs(a) / (2 * Dj)
        vals.append(("end_v_upper", Dvmax - v,
                     lambda d: Dvmax - nodes_dec(d)[-1][0]))
        vals.append(("end_v_lower", v - Dvmin,
                     lambda d: nodes_dec(d)[-1][0] - Dvmin))
        vals.append(("end_w_upper", Dvmax - w,
                     lambda d: Dvmax - (nodes_dec(d)[-1][0] +
                                        nodes_dec(d)[-1][1] *
                                        abs(nodes_dec(d)[-1][1]) / (2 * Dj))))
        vals.append(("end_w_lower", w - Dvmin,
                     lambda d: (nodes_dec(d)[-1][0] +
                                nodes_dec(d)[-1][1] *
                                abs(nodes_dec(d)[-1][1]) / (2 * Dj)) - Dvmin))
        for k in range(M):
            vals.append((f"d{k}_zero",
                         durs[k] if isinstance(durs[k], Decimal) else Decimal(durs[k]),
                         lambda d, k=k: d[k] if isinstance(d[k], Decimal) else Decimal(d[k])))
        return vals

    def solve_linear(matrix, rhs):
        n = len(rhs)
        aug = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
        for col in range(n):
            pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
            if aug[pivot][col] == 0:
                return None
            aug[col], aug[pivot] = aug[pivot], aug[col]
            pv = aug[col][col]
            for r in range(col + 1, n):
                factor = aug[r][col] / pv
                if factor:
                    for c in range(col, n + 1):
                        aug[r][c] -= factor * aug[col][c]
        out = [Decimal(0)] * n
        for r in range(n - 1, -1, -1):
            total = aug[r][n] - sum(aug[r][c] * out[c] for c in range(r + 1, n))
            out[r] = total / aug[r][r]
        return out

    approx = [float(x) for x in durations]
    T_approx = sum(approx)
    Dscale = max(Decimal(1), abs(Dvs), abs(Das), abs(DVlo), abs(DVhi), DP, DN, Dj)
    scale = float(Dscale)
    active = [(name, fn, val) for name, val, fn in make_constraints(approx)
              if abs(val) <= Decimal("1e-5") * Dscale and name != "d0_zero"]
    active.sort(key=lambda item: abs(item[2]))
    best = list(approx)
    best_T = T_approx
    pool = active[:min(len(active), M + 4)]
    found_polish = False
    for subset in combinations(pool, M):
        names = [item[0] for item in subset]
        if names and all(n.endswith("_zero") and not n.startswith("d0")
                         for n in names):
            continue
        fns = [item[1] for item in subset]

        def residual(d):
            return [float(fn(d)) for fn in fns]

        try:
            sol = root(residual, approx, method="hybr", tol=1e-14)
        except Exception:
            continue
        if not sol.success:
            continue
        dd = [Decimal(float(x)) for x in sol.x]
        # Decimal Newton refinement of the selected equations.
        refined_ok = False
        for _ in range(30):
            r = [fn(dd) for fn in fns]
            if max(abs(x) for x in r) <= Decimal("1e-70") * Dscale:
                refined_ok = True
                break
            jac = [[Decimal(0)] * M for _ in range(M)]
            for col in range(M):
                h = Decimal("1e-40") * max(Decimal(1), abs(dd[col]))
                dp = list(dd); dp[col] += h
                dm = list(dd); dm[col] -= h
                rp = [fn(dp) for fn in fns]
                rm = [fn(dm) for fn in fns]
                for row in range(M):
                    jac[row][col] = (rp[row] - rm[row]) / (2 * h)
            delta = solve_linear(jac, [-x for x in r])
            if delta is None:
                break
            dd = [max(Decimal(0), dd[i] + delta[i]) for i in range(M)]
        durs = [float(x) for x in dd]
        if any(d < -1e-12 * scale for d in durs):
            continue
        durs = [max(0.0, d) for d in durs]
        # Check all constraints in Decimal with the float-representable durations.
        tol_feas = Decimal("1e-11") * Dscale
        vals = make_constraints([Decimal(d) for d in durs])
        ok = True
        for _, val, fn in vals:
            if val < -tol_feas:
                ok = False
                break
        if not ok:
            continue
        T_new = sum(durs)
        if T_new > T_approx + 1e-5 * scale:
            continue
        if not found_polish or T_new < best_T - 1e-14 * max(1.0, T_new):
            best = durs
            best_T = T_new
            found_polish = True
    return best


# Cache the expensive recovery optimum for identical exact Problems.
try:
    from functools import lru_cache as _lru_cache
    _recovery_search_uncached = _recovery_search_dec

    @_lru_cache(maxsize=256)
    def _recovery_search_dec(problem: Problem):
        return _recovery_search_uncached(problem)
except Exception:  # pragma: no cover
    pass
