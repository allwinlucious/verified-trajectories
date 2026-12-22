"""Exact reference for spec/library-and-online-loop.md (one axis).

Contains:
  * raw input records and the ordered validate_input rules and reasons;
  * exact trajectories (phases, duration, held exact target), sampling with
    overflow errors, position extrema and first-time-at-position queries;
  * effective limits and the stored exact state used by replanning;
  * the Controller state machine (recalculation, cycle count, exact k*delta
    sampling, kept rests, unchanged controller on error).

Inputs are binary64 values; every real-number decision uses their exact
rational values (Fraction(float)).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction as Q
from typing import Iterable, Optional

import limits_reference as lr

L_LO, L_HI = lr.L_LO, lr.L_HI
T_HI = lr.T_HI
TAU = lr.TAU
DELTA_LO, DELTA_HI = lr.DELTA_LO, lr.DELTA_HI
ULP = Q(1, 2**52)
ETA = Q(1, 2**1074)
U = Q(1, 2**53)

FIELD_ORDER = [
    "p0", "v0", "a0", "pf", "vf", "af", "v_max", "a_max", "j_max",
    "v_min", "a_min", "t_min", "delta",
]


@dataclass(frozen=True)
class InputSpec:
    """One axis input as raw binary64 fields (math.nan/inf preserved)."""
    control: str
    p0: float
    v0: float
    a0: float
    pf: float
    vf: float
    af: float
    v_max: float
    a_max: float
    j_max: float
    v_min: Optional[float] = None
    a_min: Optional[float] = None
    t_min: float = 0.0
    discrete: bool = False
    delta: Optional[float] = None

    def ignored_fields(self):
        ignored = set()
        if self.control == "velocity":
            ignored.update(("pf", "v_max", "v_min"))
        if math.isinf(self.j_max) and self.j_max > 0:
            ignored.add("a0")
        if not self.discrete:
            ignored.add("delta")
        return ignored

    def raw_value(self, name):
        if name == "t_min":
            return self.t_min
        if name == "delta":
            return self.delta
        return getattr(self, name)

    def exact_value(self, name) -> Optional[Q]:
        value = self.raw_value(name)
        if value is None:
            return None
        return lr.q(value)

    def field_names(self):
        return ["p0", "v0", "a0", "pf", "vf", "af", "v_max", "a_max",
                "j_max", "v_min", "a_min"]

    def resolved_v_min(self) -> Optional[float]:
        if self.control != "position":
            return None
        return self.v_min if self.v_min is not None else -self.v_max

    def resolved_a_min(self) -> float:
        return self.a_min if self.a_min is not None else -self.a_max

    def to_problem(self) -> lr.Problem:
        """Resolved exact Problem (assumes the input passed validation)."""
        finite_jerk = not (math.isinf(self.j_max) and self.j_max > 0)
        position = self.control == "position"
        v_max = lr.q(self.v_max) if position else None
        v_min = None
        if position:
            v_min = lr.q(self.v_min) if self.v_min is not None else -v_max
        a_max = lr.q(self.a_max)
        a_min = lr.q(self.a_min) if self.a_min is not None else -a_max
        return lr.Problem(
            control=self.control,
            p0=lr.q(self.p0),
            v0=lr.q(self.v0),
            a0=lr.q(self.a0) if finite_jerk else None,
            pf=lr.q(self.pf) if position else None,
            vf=lr.q(self.vf),
            af=lr.q(self.af),
            v_max=v_max,
            a_max=a_max,
            j_max=lr.q(self.j_max) if finite_jerk else None,
            v_min=v_min,
            a_min=a_min,
            t_min=lr.q(self.t_min),
            discrete=self.discrete,
            delta=lr.q(self.delta) if self.discrete and self.delta is not None else None,
        )

    def expected_matches(self, other: "InputSpec") -> bool:
        """Whether all non-ignored fields compare bitwise-equal (NaN != NaN)."""
        ignored = self.ignored_fields()
        for name in ("control", *FIELD_ORDER):
            if name in ignored:
                continue
            a, b = self.raw_value(name), other.raw_value(name)
            if name == "control":
                if a != b:
                    return False
            else:
                if a is None or b is None:
                    if a is not b:
                        return False
                elif a != b:  # NaN compares unequal; -0.0 == 0.0 as numbers
                    return False
        return True


@dataclass(frozen=True)
class Reason:
    rule: int
    field: str
    axis: Optional[int]

    def __iter__(self):
        yield self.rule
        yield self.field
        yield self.axis


def _finite(x: float) -> bool:
    return isinstance(x, (int, float)) and math.isfinite(x)


def _rule1_axis_fields(spec: InputSpec) -> Optional[str]:
    """Rule 1 per-axis checks in declared field order; returns field broken."""
    ignored = spec.ignored_fields()
    position = spec.control == "position"
    finite_jerk = not (math.isinf(spec.j_max) and spec.j_max > 0)
    for name in spec.field_names():
        if name in ignored:
            continue
        value = spec.raw_value(name)
        if name == "j_max":
            # NaN or -infinity invalid; +infinity allowed; finite in [L_LO, L_HI)
            if not _finite(value):
                if not (math.isinf(value) and value > 0):
                    return name
                continue
            qv = lr.q(value)
            if not (L_LO <= qv < L_HI):
                return name
            continue
        if value is None:
            continue
        if not _finite(value):
            return name
        qv = lr.q(value)
        if name in ("v_max", "a_max"):
            if not (L_LO <= qv < L_HI):
                return name
        elif name in ("v_min", "a_min"):
            # negative, magnitude in [L_LO, L_HI), i.e. -L_HI < x <= -L_LO
            if not (-L_HI < qv <= -L_LO):
                return name
        elif name in ("p0", "pf", "v0", "vf", "a0", "af"):
            # Any finite binary64 is in range.  A finite j_max needs a0/af
            # obeying the limit rules only under the limit rules (2/3).
            pass
    # af must be exactly zero when j_max = +infinity (field af, rule 1).
    if not finite_jerk and "af" not in ignored:
        if spec.af != 0.0:
            return "af"
    return None


def _rule1_global_fields(spec: InputSpec) -> Optional[str]:
    # t_min first, delta after.
    if not _finite(spec.t_min):
        return "t_min"
    if lr.q(spec.t_min) < 0:
        return "t_min"
    if spec.discrete:
        if spec.delta is None or not _finite(spec.delta):
            return "delta"
        dq = lr.q(spec.delta)
        if not (DELTA_LO <= dq <= DELTA_HI):
            return "delta"
    return None


def _state_limits(spec: InputSpec, target: bool) -> Optional[str]:
    """Rules 2 (current) and 3 (target) in field order."""
    position = spec.control == "position"
    finite_jerk = not (math.isinf(spec.j_max) and spec.j_max > 0)
    a_min = lr.q(spec.resolved_a_min())
    a_max = lr.q(spec.a_max)
    suffix = "f" if target else "0"
    a = spec.af if target else spec.a0
    v = spec.vf if target else spec.v0
    v_name = "vf" if target else "v0"
    a_name = "af" if target else "a0"
    # Declared field order: v (v0/vf) before a (a0/af).
    if position:
        v_min = lr.q(spec.resolved_v_min())
        v_max = lr.q(spec.v_max)
        vq = lr.q(v)
        if not (v_min <= vq <= v_max):
            return v_name
        if finite_jerk:
            aq = lr.q(a)
            jq = lr.q(spec.j_max)
            if target:
                w = vq - aq * abs(aq) / (2 * jq)
            else:
                w = vq + aq * abs(aq) / (2 * jq)
            if not (v_min <= w <= v_max):
                return v_name
    if finite_jerk:
        aq = lr.q(a)
        if not (a_min <= aq <= a_max):
            return a_name
    return None


def validate_input(inputs, check_current_state_within_limits: bool = False,
                   check_target_state_within_limits: bool = True) -> Optional[Reason]:
    """Return None on success, else the first broken Reason.

    Rules are checked in order 1, 2, 3.  Within a rule axes are checked lowest
    first and fields in FIELD_ORDER; global fields follow all axes in rule 1.
    """
    specs = [inputs] if isinstance(inputs, InputSpec) else list(inputs)
    for axis, spec in enumerate(specs):
        if spec.control not in ("position", "velocity"):
            return Reason(1, "control", axis)
    # Rule 1, per-axis fields then global fields.
    for axis, spec in enumerate(specs):
        field = _rule1_axis_fields(spec)
        if field is not None:
            return Reason(1, field, axis)
    for axis, spec in enumerate(specs):
        field = _rule1_global_fields(spec)
        if field is not None:
            return Reason(1, field, None)
    # Rule 2.
    if check_current_state_within_limits:
        for axis, spec in enumerate(specs):
            field = _state_limits(spec, target=False)
            if field is not None:
                return Reason(2, field, axis)
    # Rule 3.
    if check_target_state_within_limits:
        for axis, spec in enumerate(specs):
            field = _state_limits(spec, target=True)
            if field is not None:
                return Reason(3, field, axis)
    return None


def validate_ok(inputs, **kwargs) -> bool:
    return validate_input(inputs, **kwargs) is None


# ---------------------------------------------------------------------------
# Trajectories and exact sampling


class SampleOverflow(Exception):
    pass


@dataclass
class Trajectory:
    """A trajectory defined by exact phases.

    phases are (duration, value): jerk for finite j_max, constant acceleration
    for j_max = +infinity.  initial is the exact planning state (p, v, a);
    for j_max = +infinity a may be Q(0) and is ignored.  target is
    (pf, vf, af); in velocity control pf is None and p_end is exact.
    """
    control: str
    j_max: Optional[Q]
    initial: tuple[Q, Q, Q]
    phases: list[tuple[Q, Q]]
    target_v: Q
    target_af: Q
    target_p: Optional[Q] = None
    p_end: Optional[Q] = None
    discrete_k: Optional[int] = None
    recovery_time: Q = Q(0)
    kept_rest: bool = False
    old_duration: Optional[Q] = None
    independent_min_duration: Optional[Decimal] = None

    def __post_init__(self):
        # Ensure exact types.
        self.initial = tuple(lr.q(x) for x in self.initial)
        self.phases = [(lr.q(d), lr.q(u)) for d, u in self.phases]
        self.target_v = lr.q(self.target_v)
        self.target_af = lr.q(self.target_af)
        if self.target_p is not None:
            self.target_p = lr.q(self.target_p)
        if self.p_end is None:
            self.p_end = self.position_at_duration()
        else:
            self.p_end = lr.q(self.p_end)

    @property
    def position(self) -> bool:
        return self.control == "position"

    @property
    def infinite_jerk(self) -> bool:
        return self.j_max is None

    @property
    def duration(self) -> Q:
        return sum((d for d, _ in self.phases), Q(0))

    def position_at_duration(self) -> Q:
        p, _, _ = self.motion_at_raw(self.duration)
        return p

    def motion_at_raw(self, t: Q):
        """Exact motion state at t in [0,T] without the j=max boundary rule."""
        p, v, a = self.initial
        remaining = t
        if self.infinite_jerk:
            a = self.acceleration_at(t)
        for d, u in self.phases:
            if remaining <= 0:
                break
            step = d if remaining >= d else remaining
            if self.infinite_jerk:
                p = p + v * step + u * step * step / 2
                v = v + u * step
            else:
                a_next = a + u * step
                p = p + v * step + a * step * step / 2 + u * step ** 3 / 6
                v = v + a * step + u * step * step / 2
                a = a_next
            remaining -= step
        return p, v, a

    def acceleration_at(self, t: Q) -> Q:
        """Acceleration of the motion for t in [0,T) (later phase at a boundary)."""
        if self.infinite_jerk:
            if t == 0:
                for d, u in self.phases:
                    if d > 0:
                        return u
                return Q(0)
            cum = Q(0)
            for d, u in self.phases:
                if d == 0:
                    continue
                if t < cum + d:
                    return u
                cum += d
            # At T exactly: last phase acceleration (motion limit), but sampling
            # at T uses the held target of zero acceleration.
            if self.phases:
                return self.phases[-1][1]
            return Q(0)
        # Finite jerk: acceleration is continuous; integrate to t.
        a = self.initial[2]
        remaining = t
        for d, u in self.phases:
            if remaining <= 0:
                break
            step = d if remaining >= d else remaining
            a = a + u * step
            remaining -= step
        return a

    def exact_state_at(self, t: Q, for_sampling: bool = True):
        """Exact state at t: motion on [0,T), held target continuation on [T,inf)."""
        if t < 0:
            raise ValueError("negative sample time")
        T = self.duration
        if for_sampling and t == 0:
            # Explicit sample(0) rule: current state as given, with the
            # acceleration of the first positive-length phase (or 0) when
            # j_max = +infinity.
            p, v = self.initial[0], self.initial[1]
            if self.infinite_jerk:
                a = self.acceleration_at(Q(0))
            else:
                a = self.initial[2]
            return p, v, a
        if t >= T:
            s = t - T
            if self.position:
                p = self.target_p + self.target_v * s + self.target_af * s * s / 2
            else:
                p = self.p_end + self.target_v * s + self.target_af * s * s / 2
            v = self.target_v + self.target_af * s
            a = self.target_af
            return p, v, a
        p, v, a = self.motion_at_raw(t)
        if self.infinite_jerk:
            a = self.acceleration_at(t)
        return p, v, a

    def sample_exact(self, t: Q):
        p, v, a = self.exact_state_at(t)
        for value in (p, v, a):
            if not lr.finite_binary64(value):
                raise SampleOverflow()
        return p, v, a

    def sample_float(self, t) -> tuple[float, float, float]:
        tq = lr.q(t)
        p, v, a = self.sample_exact(tq)
        return (float(p), float(v), float(a))

    def sample_error_bounds(self, t):
        """Reference sample error bounds (beta_p, beta_v, beta_a).

        The library spec requires explicit scale-aware functions in the
        contract but does not state their constants; these conservative
        relative/ulp-floored forms follow docs/wide-limit-bounds.md (max
        solver allowance ~8u, plus evaluation rounding of a few phases).
        """
        T = self.duration
        tq = max(Q(0), lr.q(t))
        p, v, a = self.exact_state_at(tq)
        t_eff = max(tq, T)
        if self.infinite_jerk:
            a_scale = max(abs(self.initial[2]) if not self.infinite_jerk else Q(0),
                          abs(self.target_af), Q(1, 10**300))
            # Acceleration is piecewise constant; its error is rounding of the value.
            a_scale = max(abs(x) for _, x in self.phases) if self.phases else Q(0)
        else:
            a_scale = max(abs(self.initial[2]), abs(self.target_af),
                          Q(1, 10**300)) if not self.infinite_jerk else Q(0)
        a_scale = max(a_scale, max((abs(u) for _, u in self.phases), default=Q(0)))
        v_scale = max(abs(self.initial[1]), abs(self.target_v),
                      a_scale * t_eff, Q(1, 10**300))
        p_scale = max(abs(self.initial[0]), abs(self.target_p or self.p_end),
                      abs(self.p_end), v_scale * t_eff, Q(1, 10**300))
        beta_a = 16 * U * a_scale + 16 * ETA * max(Q(1), a_scale)
        beta_v = 16 * U * v_scale + 16 * ETA * max(Q(1), v_scale)
        beta_p = 16 * U * p_scale + 16 * ETA * max(Q(1), p_scale)
        return beta_p, beta_v, beta_a

    # -- position extrema -------------------------------------------------

    def _phase_start_states(self):
        out = []
        p, v, a = self.initial
        if self.infinite_jerk:
            a = self.initial[2]
        cum = Q(0)
        for d, u in self.phases:
            out.append((cum, d, u, p, v, a))
            if self.infinite_jerk:
                p = p + v * d + u * d * d / 2
                v = v + u * d
                a = u
            else:
                a_next = a + u * d
                p = p + v * d + a * d * d / 2 + u * d ** 3 / 6
                v = v + a * d + u * d * d / 2
                a = a_next
            cum += d
        return out

    def extrema_dec(self):
        """Return ((min_value, t_min), (max_value, t_max)) as Decimals."""
        candidates = []
        T = self.duration
        p0 = self.initial[0]
        candidates.append((Decimal(0), lr.dec(p0)))
        p_end = self.p_end
        candidates.append((lr.dec(T), lr.dec(p_end)))
        for cum, d, u, p, v, a in self._phase_start_states():
            if d <= 0:
                continue
            roots = []
            if self.infinite_jerk:
                if u != 0:
                    r = -v / u
                    if 0 < r < d:
                        roots.append(r)
            else:
                c2, c1, c0 = u / 2, a, v
                if c2 == 0:
                    if c1 != 0:
                        r = -c0 / c1
                        if 0 < r < d:
                            roots.append(r)
                else:
                    disc = c1 * c1 - 4 * c2 * c0
                    if disc >= 0:
                        if disc == 0:
                            roots.append(-c1 / (2 * c2))
                        else:
                            root_d = lr.dec(disc).sqrt()
                            denom = 2 * lr.dec(c2)
                            for val in ((-lr.dec(c1) - root_d) / denom,
                                        (-lr.dec(c1) + root_d) / denom):
                                # Keep only roots inside (0, d), with a tolerance.
                                if val > 0 and val < lr.dec(d):
                                    roots.append(val)
            for r in roots:
                # Position at the root of velocity (monotone between stationary points,
                # so the extrema are attained here or at phase ends).
                if isinstance(r, Q):
                    s = r
                    if self.infinite_jerk:
                        pos = p + v * s + u * s * s / 2
                    else:
                        pos = p + v * s + a * s * s / 2 + u * s ** 3 / 6
                    time = cum + s
                else:
                    sd = r if isinstance(r, Decimal) else lr.dec(r)
                    pd, vd, ad = lr.dec(p), lr.dec(v), lr.dec(a)
                    ud = lr.dec(u)
                    if self.infinite_jerk:
                        pos = pd + vd * sd + ud * sd * sd / 2
                    else:
                        pos = pd + vd * sd + ad * sd * sd / 2 + ud * sd ** 3 / 6
                    time = lr.dec(cum) + sd
                candidates.append((time, lr.dec(pos)))
        min_item = min(candidates, key=lambda item: item[1])
        max_item = max(candidates, key=lambda item: item[1])
        # Return (value, time) pairs.
        return ((min_item[1], min_item[0]), (max_item[1], max_item[0]))

    def extrema(self):
        """Public form: ((min_position, time), (max_position, time)) as floats."""
        (minv, mint), (maxv, maxt) = self.extrema_dec()
        return ((float(minv), float(mint)), (float(maxv), float(maxt)))

    # -- first time at a position ----------------------------------------

    def first_time_at_position_dec(self, position: Q, time_after: Q = Q(0)):
        """Earliest t in [time_after, T] with p(t) == position, or None.

        The returned Decimal time is the reference answer.  Exact tangencies
        and repeated positions are found; the special pf-at-T rule is applied.
        """
        if time_after < 0 or position is None:
            raise ValueError("ErrorInvalidInput")
        T = self.duration
        if time_after > T:
            return None
        # A match exactly at time_after.
        p_at, _, _ = self.motion_at_raw(time_after)
        if p_at == position:
            return lr.dec(time_after)
        phase_data = []
        cum = Q(0)
        p, v, a = self.initial
        for d, u in self.phases:
            phase_data.append((cum, d, u, p, v, a))
            if self.infinite_jerk:
                p = p + v * d + u * d * d / 2
                v = v + u * d
                a = u
            else:
                a_next = a + u * d
                p = p + v * d + a * d * d / 2 + u * d ** 3 / 6
                v = v + a * d + u * d * d / 2
                a = a_next
            cum += d

        best = None
        for cum, d, u, p, v, a in phase_data:
            if d <= 0:
                continue
            lo_abs = max(cum, time_after)
            hi_abs = cum + d
            if lo_abs > hi_abs:
                continue
            l = lo_abs - cum
            h = hi_abs - cum
            # Polynomial coefficients in local s, descending powers.
            if self.infinite_jerk:
                coeffs = [u / 2, v, p - position]
            else:
                coeffs = [u / 6, a / 2, v, p - position]
            roots = _poly_roots_decimal(coeffs, lr.dec(l), lr.dec(h))
            for root in roots:
                # Convert root back to absolute time and keep earliest.
                t_abs = lr.dec(cum) + root
                if best is None or t_abs < best:
                    best = t_abs
            if best is not None:
                return best
        if self.position and self.target_p is not None and position == self.target_p:
            return lr.dec(T)
        return None

    def first_time_at_position(self, position: float, time_after: float = 0.0):
        if not isinstance(position, (int, float)) or not math.isfinite(position):
            raise ValueError("ErrorInvalidInput")
        if not isinstance(time_after, (int, float)) or not math.isfinite(time_after) or time_after < 0:
            raise ValueError("ErrorInvalidInput")
        result = self.first_time_at_position_dec(lr.q(position), lr.q(time_after))
        return None if result is None else float(result)


def get_first_time_at_position(trajectory: "Trajectory", axis: int,
                               position: float, time_after: float = 0.0):
    if axis != 0:
        raise ValueError("ErrorInvalidInput")
    return trajectory.first_time_at_position(position, time_after)


def _poly_value(coeffs, x):
    y = Decimal(0)
    for c in coeffs:
        y = y * x + c
    return y


def _poly_roots_decimal(coeffs_q, lo: Decimal, hi: Decimal):
    """All roots in [lo, hi] of a degree <= 3 rational polynomial (Decimal).

    Uses derivative recursion to split into monotone pieces and exact checks
    at rational-domain endpoints, so tangencies are seen as well as sign
    changes.
    """
    coeffs = [lr.dec(c) for c in coeffs_q]
    while len(coeffs) > 1 and coeffs[0] == 0:
        coeffs.pop(0)
    if len(coeffs) == 1:
        return []
    scale = max(abs(c) for c in coeffs) or Decimal(1)
    coeffs_n = [c / scale for c in coeffs]
    tol = lr.DEC_TOL * (Decimal(1) + abs(lo) + abs(hi))
    if len(coeffs_n) == 2:
        x = -coeffs_n[1] / coeffs_n[0]
        return [x] if lo - tol <= x <= hi + tol else []
    derivative = [c * (len(coeffs_n) - i - 1) for i, c in enumerate(coeffs_n[:-1])]
    crit = sorted(set(_poly_roots_decimal(derivative, lo, hi)))
    points = [lo] + [p for p in crit if lo < p < hi] + [hi]
    roots = []
    # Endpoint/critical tangency checks.
    for p in points:
        if abs(_poly_value(coeffs_n, p)) <= tol:
            roots.append(p)
    for left, right in zip(points, points[1:]):
        fl = _poly_value(coeffs_n, left)
        fr = _poly_value(coeffs_n, right)
        if fl == 0 or fr == 0 or (fl > 0) == (fr > 0):
            continue
        lower, upper = left, right
        flow = fl
        root_tol = lr.ROOT_TOL * (Decimal(1) + abs(lo) + abs(hi))
        for _ in range(300):
            mid = (lower + upper) / 2
            if mid == lower or mid == upper:
                break
            fm = _poly_value(coeffs_n, mid)
            if fm == 0:
                lower = upper = mid
                break
            if (fm > 0) == (flow > 0):
                lower, flow = mid, fm
            else:
                upper = mid
            if upper - lower <= root_tol:
                break
        roots.append((lower + upper) / 2)
    # De-duplicate and clamp to interval.
    roots.sort()
    out = []
    for r in roots:
        if lo - tol <= r <= hi + tol:
            r = min(max(r, lo), hi)
            if not out or abs(r - out[-1]) > tol * 100:
                out.append(r)
    return out


# ---------------------------------------------------------------------------
# Effective limits and recovery (library spec + limits-and-durations spec)


@dataclass
class EffectiveState:
    """Planning state x and effective limits after the stored-state rules."""
    state: tuple[Q, Q, Q]           # exact planning (p, v, a), a=0 if j=inf
    stored: bool
    problem: lr.Problem             # with effective limits substituted
    settled_speed: Optional[Q]      # w = v + a|a|/(2j) for finite j
    current_out_of_limits: bool     # beyond (1+tau) bound, error/recovery
    recovery_needed: bool = False


def effective_limits(problem: lr.Problem, x: tuple[Q, Q, Q]) -> EffectiveState:
    """Apply the effective-limit rules to planning state x.

    The rules raise a limit only when the state is within the relative tau
    tolerance of that bound.  Directional limits are handled on their own
    side (the library text states the symmetric absolute-value form).
    """
    p0, v0, a0 = x
    control = problem.control
    position = control == "position"
    j = problem.j_max
    finite_jerk = j is not None
    a_max = problem.a_max
    a_min = problem.a_min
    a_eff_max, a_eff_min = a_max, a_min
    out_of_limits = False
    if finite_jerk:
        # Acceleration bounds: upper and lower separately.
        if a0 > a_max:
            if a0 <= a_max * (1 + TAU):
                a_eff_max = a0
            else:
                out_of_limits = True
        if a0 < a_min:
            # a_min is negative; more negative by more than tau*|a_min| fails.
            if a0 >= a_min * (1 + TAU):
                a_eff_min = a0
            else:
                out_of_limits = True
    w = None
    v_eff_min = problem.v_min
    v_eff_max = problem.v_max
    if position:
        v_max = problem.v_max
        v_min = problem.v_min
        if finite_jerk:
            w = v0 + a0 * abs(a0) / (2 * j)
        else:
            w = v0
        # Upper velocity side.  Only the state velocity x.v can put the
        # current state past a limit (out_of_limits); the settled speed w
        # only raises an effective bound when it is within tau of it.
        if v0 > v_max:
            if v0 <= v_max * (1 + TAU):
                v_eff_max = max(v_eff_max, v0)
            else:
                out_of_limits = True
        if w is not None and w > v_max:
            if w <= v_max * (1 + TAU):
                v_eff_max = max(v_eff_max, w)
        # Lower velocity side.
        if v0 < v_min:
            if v0 >= v_min * (1 + TAU):
                v_eff_min = min(v_eff_min, v0)
            else:
                out_of_limits = True
        if w is not None and w < v_min:
            if w >= v_min * (1 + TAU):
                v_eff_min = min(v_eff_min, w)
    p_eff_problem = replace(
        problem,
        p0=p0,
        v0=v0,
        a0=a0 if finite_jerk else None,
        v_max=v_eff_max if position else None,
        v_min=v_eff_min if position else None,
        a_max=a_eff_max,
        a_min=a_eff_min,
    )
    return EffectiveState(
        state=x,
        stored=False,
        problem=p_eff_problem,
        settled_speed=w,
        current_out_of_limits=out_of_limits,
    )


# ---------------------------------------------------------------------------
# Online controller state machine


@dataclass
class StepResult:
    code: int
    new_calculation: bool
    time: float
    state: Optional[tuple[float, float, float]]
    finished: bool
    independent_min_durations: Optional[list] = None
    trajectory: Optional[Trajectory] = None

    @property
    def status(self):
        for name, value in lr.RESULT_CODES.items():
            if value == self.code:
                return name
        return f"code {self.code}"


class Controller:
    """Reference online loop for one axis.

    planner(problem) -> Trajectory or ('error', code) is injectable.  The
    default reference planner builds motions from the exact envelopes.
    """

    def __init__(self, delta: float, planner=None):
        if not isinstance(delta, (int, float)) or not math.isfinite(delta):
            raise ValueError("ErrorInvalidInput")
        dq = lr.q(delta)
        if not (DELTA_LO <= dq <= DELTA_HI):
            raise ValueError("ErrorInvalidInput")
        self.delta = lr.q(delta)
        self.delta_float = float(delta)
        self.trajectory: Optional[Trajectory] = None
        self.cycle = 0
        self.last_calculation_input: Optional[InputSpec] = None
        self.last_returned_state: Optional[tuple[float, float, float]] = None
        self.last_sample_exact_time: Optional[Q] = None
        self.last_duration_dec: Optional[Decimal] = None
        self.planner = planner or reference_plan

    # -- helpers ---------------------------------------------------------

    def expected_input(self) -> Optional[InputSpec]:
        """Last calculation input with current state replaced by last sample."""
        if self.last_calculation_input is None or self.last_returned_state is None:
            return None
        p, v, a = self.last_returned_state
        return replace(self.last_calculation_input, p0=p, v0=v, a0=a)

    def _same_state_as_last_sample(self, input_spec: InputSpec) -> bool:
        if self.last_returned_state is None:
            return False
        ignored = input_spec.ignored_fields()
        p, v, a = self.last_returned_state
        if input_spec.p0 != p or input_spec.v0 != v:
            return False
        if "a0" not in ignored and input_spec.a0 != a:
            return False
        return True

    def _exact_stored_state_at_last_cycle(self) -> tuple[Q, Q, Q]:
        assert self.trajectory is not None and self.last_sample_exact_time is not None
        return self.trajectory.exact_state_at(self.last_sample_exact_time, for_sampling=True)

    def _restriction(self, trajectory: Trajectory) -> Trajectory:
        """Rest of an old trajectory from the last returned exact time k*delta."""
        assert self.last_sample_exact_time is not None
        t0 = self.last_sample_exact_time
        T_old = trajectory.duration
        x = trajectory.exact_state_at(t0, for_sampling=True)
        if t0 >= T_old:
            new_phases = []
            new_T = Q(0)
        else:
            # Cut the phases at t0.
            remaining = t0
            new_phases = []
            for d, u in trajectory.phases:
                if remaining >= d:
                    remaining -= d
                    continue
                phase_d = d - remaining
                remaining = Q(0)
                if phase_d > 0:
                    new_phases.append((phase_d, u))
            new_T = sum((d for d, _ in new_phases), Q(0))
        total_old = trajectory.duration
        discrete = trajectory.discrete_k is not None and self.trajectory.discrete_k is not None
        if trajectory.discrete_k is not None:
            old_count = int(trajectory.discrete_k)
            cycle_at = int(self.cycle) if self.last_sample_exact_time is not None else 0
            rest_count = max(0, old_count - cycle_at)
            new_T = lr.q(rest_count) * self.delta
        rest = Trajectory(
            control=trajectory.control,
            j_max=trajectory.j_max,
            initial=x,
            phases=new_phases,
            target_v=trajectory.target_v,
            target_af=trajectory.target_af,
            target_p=trajectory.target_p,
            p_end=trajectory.p_end if t0 == 0 else None,
            discrete_k=(max(0, int(trajectory.discrete_k) - int(self.cycle))
                        if trajectory.discrete_k is not None else None),
            recovery_time=trajectory.recovery_time,
            kept_rest=True,
            old_duration=trajectory.duration,
        )
        # For a rest, the motion is the old motion shifted by t0; if discrete,
        # force the exact phase length to the count*delta only if phases are
        # the old phases (the guarantee allows endpoint rounding tolerance).
        if rest.discrete_k is not None:
            rest.duration_override = lr.q(rest.discrete_k) * self.delta
        return rest

    def _rest_applies(self, old: Trajectory, new_problem: lr.Problem,
                      new_input: InputSpec) -> bool:
        """Whether the rest of the old trajectory may be returned."""
        if self.last_sample_exact_time is None:
            return False
        t0 = self.last_sample_exact_time
        if t0 > old.duration:
            return False
        if old.control != new_problem.control:
            return False
        # target unchanged exactly
        if old.target_v != new_problem.vf or old.target_af != new_problem.af:
            return False
        if old.position and old.target_p != new_problem.pf:
            return False
        # j_max both finite or both infinite
        if (old.j_max is None) != (new_problem.j_max is None):
            return False
        if old.j_max is not None and new_problem.j_max is not None:
            if new_problem.j_max < old.j_max:
                return False
        # Compare against old problem limits stored on the last input.
        old_spec = self.last_calculation_input
        if old_spec is None:
            return False
        old_prob = old_spec.to_problem()
        if new_problem.a_max < old_prob.a_max or new_problem.a_min > old_prob.a_min:
            return False
        if new_problem.position:
            if new_problem.v_max < old_prob.v_max or new_problem.v_min > old_prob.v_min:
                return False
        # Timing settings have not become stricter.
        if new_problem.t_min > old_prob.t_min:
            return False
        if new_problem.discrete != old_prob.discrete:
            return False
        if new_problem.discrete:
            if new_problem.delta != old_prob.delta:
                return False
        return True

    def update(self, input_spec: InputSpec) -> StepResult:
        snapshot = (self.trajectory, self.cycle, self.last_calculation_input,
                    self.last_returned_state, self.last_sample_exact_time)
        # Step 1: recalculate when no trajectory or non-ignored fields differ.
        expected = self.expected_input()
        recalc = self.trajectory is None or expected is None or \
            not input_spec.expected_matches(expected)
        new_calc = recalc
        eff = None
        if recalc:
            reason = validate_input(input_spec, False, False)
            if reason is not None:
                return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)
            problem = input_spec.to_problem()
            # Current matches the last returned sample exactly -> stored state.
            if self.trajectory is not None and self._same_state_as_last_sample(input_spec):
                x = self._exact_stored_state_at_last_cycle()
                stored = True
            else:
                x = (problem.p0, problem.v0,
                     problem.a0 if problem.a0 is not None else Q(0))
                stored = False
            eff = effective_limits(problem, x)
            target_reason = _validate_target_for_calculation(input_spec, problem)
            if target_reason is not None:
                return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)
            rest = None
            if stored and self.trajectory is not None and self._rest_applies(
                    self.trajectory, eff.problem, input_spec):
                rest = self._restriction(self.trajectory)
                # independent_min_durations for a kept rest: min(T*, rest time)
                t_star = lr.t_star_dec(eff.problem)
                if rest.discrete_k is not None:
                    rest_time = lr.q(rest.discrete_k) * self.delta
                else:
                    rest_time = self.trajectory.duration - self.last_sample_exact_time
                if t_star is None:
                    ind = lr.dec(rest_time)
                else:
                    ind = min(t_star, lr.dec(rest_time))
                rest.independent_min_duration = ind
            plan_result = None
            if rest is not None:
                plan_result = rest
            else:
                plan_result = self._plan_eff(eff, input_spec, stored)
            if isinstance(plan_result, tuple) and plan_result and plan_result[0] == "error":
                return StepResult(plan_result[1], False, self._rounded_time(), None, False)
            if plan_result is None:
                return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)
            # Commit the calculation.
            self.trajectory = plan_result
            self.cycle = 0
            self.last_calculation_input = input_spec
            self.last_returned_state = None
            self.last_sample_exact_time = None
        # Step 2: k := k+1 and sample at exact k*delta.
        self.cycle += 1
        t_exact = lr.q(self.cycle) * self.delta
        self.last_sample_exact_time = t_exact
        traj = self.trajectory
        assert traj is not None
        try:
            p, v, a = traj.sample_exact(t_exact)
        except SampleOverflow:
            (self.trajectory, self.cycle, self.last_calculation_input,
             self.last_returned_state, self.last_sample_exact_time) = snapshot
            return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)
        sample = (float(p), float(v), float(a))
        self.last_returned_state = sample
        if traj.discrete_k is not None:
            finished = self.cycle >= int(traj.discrete_k)
        else:
            T_eff = getattr(traj, "duration_override", None)
            if T_eff is None:
                T_eff = traj.duration
            finished = t_exact >= T_eff
        code = lr.CODE_FINISHED if finished else lr.CODE_WORKING
        return StepResult(
            code=code,
            new_calculation=new_calc,
            time=float(t_exact),
            state=sample,
            finished=finished,
            independent_min_durations=self._independent_durations(traj),
            trajectory=traj,
        )

    def _rounded_time(self) -> float:
        return float(lr.q(self.cycle) * self.delta)

    def _independent_durations(self, traj):
        val = traj.independent_min_duration
        if val is not None:
            return [float(val)]
        return [float(traj.duration)]

    def _plan_eff(self, eff: EffectiveState, input_spec: InputSpec, stored: bool):
        return self.planner(eff.problem, state=eff.state,
                            out_of_limits=eff.current_out_of_limits,
                            input_spec=input_spec, stored=stored)


def _validate_target_for_calculation(input_spec: InputSpec, problem: lr.Problem) -> Optional[str]:
    # Targets get no tolerance.  Ignore target fields for velocity control
    # (pf/v_max) as specified; velocity vf is checked in position control only.
    finite_jerk = problem.j_max is not None
    if finite_jerk:
        if problem.af < problem.a_min or problem.af > problem.a_max:
            return "af"
    if problem.position:
        if problem.vf < problem.v_min or problem.vf > problem.v_max:
            return "vf"
        if finite_jerk:
            wf = problem.vf - problem.af * abs(problem.af) / (2 * problem.j_max)
            # Target directional condition is not an input validation rejection
            # for recovery; ordinary motion existence handles it.  Keep only
            # the velocity bound here as the error table says.
    return None



# ---------------------------------------------------------------------------
# Reference planning


def build_phases(problem: lr.Problem, duration: Decimal):
    """Return exact phases (Fraction durations/values) at a chosen duration."""
    if problem.control == "velocity":
        if not problem.finite_jerk:
            return lr.velocity_control_phases_exact(problem, lr.q(duration))
        return lr.velocity_control_phases_exact(problem, lr.q(duration))
    if not problem.finite_jerk:
        return lr.position_no_jerk_phases_exact(problem, lr.q(duration))
    phases = lr.position_jerk_phases_dec(problem, duration)
    # Filter numerical zero-length phases.
    out = []
    tol = Decimal("1e-50") * max(Decimal(1), duration)
    for d, u in phases:
        if d > tol:
            out.append((lr.q(d), lr.q(u)))
    return out


def _target_valid(problem: lr.Problem, target_problem: Optional[lr.Problem] = None) -> bool:
    tp = target_problem or problem
    if tp.finite_jerk and not (tp.a_min <= tp.af <= tp.a_max):
        return False
    if tp.position and not (tp.v_min <= tp.vf <= tp.v_max):
        return False
    return True


def reference_plan(problem: lr.Problem, state=None, out_of_limits: bool = False,
                   input_spec: Optional[InputSpec] = None,
                   stored: bool = False, target_problem: Optional[lr.Problem] = None):
    """Plan one axis under spec/library-and-online-loop.md and limits spec.

    problem already has effective limits and p0/v0/a0 set to the planning
    state x.  Returns a Trajectory, or ('error', code).
    """
    if state is not None:
        p0, v0, a0 = state
        problem = replace(problem, p0=p0, v0=v0,
                          a0=a0 if problem.finite_jerk else None)
    else:
        p0, v0, a0 = problem.p0, problem.v0, (problem.a0 if problem.finite_jerk else Q(0))
    if input_spec is not None:
        # Targets are judged against the given (not effective) limits, with no
        # tolerance.
        target_bad = _validate_target_for_calculation(input_spec, input_spec.to_problem())
        if target_bad is not None:
            return ("error", lr.CODE_INVALID)
    else:
        if not _target_valid(problem, target_problem):
            return ("error", lr.CODE_INVALID)

    initial = (p0, v0, a0 if problem.finite_jerk else Q(0))
    target_p = problem.pf if problem.position else None
    target_v = problem.vf
    target_af = problem.af if problem.finite_jerk else Q(0)

    # Recovery needed when no within-(effective)-limits motion exists at all.
    recovery = out_of_limits or not lr.motion_exists_within_limits(problem)
    if recovery:
        try:
            T_r, p_r, v_r, a_r, rec_phases_dec = lr._recovery_search_dec(problem)
        except Exception:
            return ("error", lr.CODE_INVALID)
        # Main problem from the fastest recovery end state.
        main_problem_raw = replace(
            problem,
            p0=lr.q(p_r),
            v0=lr.q(v_r),
            a0=(lr.q(a_r) if problem.finite_jerk else None),
        )
        eff_main = effective_limits(
            main_problem_raw,
            (main_problem_raw.p0, main_problem_raw.v0,
             main_problem_raw.a0 if main_problem_raw.finite_jerk else Q(0)),
        )
        main_problem = eff_main.problem
        kind, total_dur, k = lr.select_duration(main_problem, offset=T_r)
        if kind == "duration_error":
            return ("error", lr.CODE_DURATION)
        if kind != "ok":
            return ("error", lr.CODE_INVALID)
        main_duration = total_dur - T_r
        if main_duration < 0:
            main_duration = Decimal(0)
        try:
            main_phases = build_phases(main_problem, main_duration)
        except Exception:
            return ("error", lr.CODE_INVALID)
        phases = [(lr.q(d), lr.q(u)) for d, u in rec_phases_dec] + main_phases
        # exact main end position computed by Trajectory
        T_star_main = lr.t_star_dec(main_problem)
        ind = None
        if T_star_main is not None:
            ind = T_r + T_star_main
        traj = Trajectory(
            control=problem.control,
            j_max=problem.j_max,
            initial=initial,
            phases=phases,
            target_v=target_v,
            target_af=target_af,
            target_p=target_p,
            discrete_k=k,
            recovery_time=lr.q(T_r),
            independent_min_duration=ind,
        )
        return traj

    # Ordinary motion within effective limits.
    kind, total_dur, k = lr.select_duration(problem)
    if kind == "duration_error":
        return ("error", lr.CODE_DURATION)
    if kind != "ok":
        return ("error", lr.CODE_INVALID)
    if total_dur > Decimal(7000):
        return ("error", lr.CODE_DURATION)
    try:
        phases = build_phases(problem, total_dur)
    except Exception:
        return ("error", lr.CODE_INVALID)
    tstar = lr.t_star_dec(problem)
    traj = Trajectory(
        control=problem.control,
        j_max=problem.j_max,
        initial=initial,
        phases=phases,
        target_v=target_v,
        target_af=target_af,
        target_p=target_p,
        discrete_k=k,
        recovery_time=Q(0),
        independent_min_duration=tstar,
    )
    return traj


def plan_input(input_spec: InputSpec, stored_state=None):
    """Standalone calculation from raw input (no controller)."""
    # Structural validation (calculation rejects NaN/inf and ranges; state
    # limit rules 2/3 are not gates here because out-of-limit current states
    # recover under the limits spec).
    reason = validate_input(input_spec, False, False)
    if reason is not None:
        return ("error", lr.CODE_INVALID)
    problem = input_spec.to_problem()
    x = (problem.p0, problem.v0,
         problem.a0 if problem.a0 is not None else Q(0))
    if stored_state is not None:
        x = tuple(lr.q(value) for value in stored_state)
    eff = effective_limits(problem, x)
    return reference_plan(eff.problem, state=eff.state,
                          out_of_limits=eff.current_out_of_limits,
                          input_spec=input_spec, stored=stored_state is not None)
