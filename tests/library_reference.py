"""Reference for spec/library-and-online-loop.md (one axis).

Contains:
  * raw input records and the ordered validate_input rules/reasons;
  * trajectories (phases, held exact target), sampling including sample(0) at
    T=0 and t>0 target continuation, extrema, first-time-at-position;
  * per-side effective limits, stored exact state, and the online Controller
    state machine: recalculation comparison, exact k*delta sampling, kept
    rest compared against a fresh plan without t_min (including mid-recovery
    choice), unchanged controller on error.

EXACT JUDGED:
  * validation rules/reasons in field order including af with j=infinity;
  * phase replay, sampling t=0 exactness, extrema and rational Sturm
    first-time-at-position roots;
  * stored exact state, controller recalculation flags, exact k*delta time,
    Discrete rest eligibility by cycle count k <= K, Finished timing;
  * rest-versus-fresh comparison with exact k*delta and exact remaining
    recovery time T_r,rest;
  * the closed-form recovery profiles and their exact endpoints/phase lists
    implemented in limits_reference.py.

NOT JUDGED / NUMERIC or UNJUDGED:
  * general finite-jerk position recovery has no numeric optimiser and raises
    Unjudged instead of producing a recovery plan or accepting an error;
  * velocity-control finite-jerk blocked duration intervals that exact
    evaluation does not decide raise Unjudged;
  * jerk-limited envelope contacts use Decimal root isolation and raise
    Unjudged near unresolved boundaries;
  * unfixed spec proof targets (recovery epsilon_r/eta_r, sampling beta,
    endpoint E, first-time epsilon/eta, general position-jerk duration
    constants, solver limit allowances) are checked only with explicitly
    stated relative tolerances and are reported Unjudged inside the
    binary64 phase-quantization band; this reference raises Unjudged on any
    reference failure or unsupported case, never converting it into an
    expected error result.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from decimal import Decimal, localcontext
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
        for name in ("control", "discrete", *FIELD_ORDER):
            if name in ignored:
                continue
            a, b = self.raw_value(name), other.raw_value(name)
            if name in ("control", "discrete"):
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
        # af must be exactly zero when j_max = +infinity; checked in field
        # order inside the loop so earlier fields (p0..vf) win.
        if name == "af" and not finite_jerk and spec.af != 0.0:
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
    # Direct bounds first, in declared field order (v0/vf before a0/af).
    if position:
        v_min = lr.q(spec.resolved_v_min())
        v_max = lr.q(spec.v_max)
        vq = lr.q(v)
        if not (v_min <= vq <= v_max):
            return v_name
    if finite_jerk:
        aq = lr.q(a)
        if not (a_min <= aq <= a_max):
            return a_name
    # The settled-speed bound is tested after the direct bounds of the rule
    # and names the acceleration field (a0 in rule 2, af in rule 3).
    if position and finite_jerk:
        vq = lr.q(v)
        aq = lr.q(a)
        jq = lr.q(spec.j_max)
        v_min = lr.q(spec.resolved_v_min())
        v_max = lr.q(spec.v_max)
        if target:
            w = vq - aq * abs(aq) / (2 * jq)
        else:
            w = vq + aq * abs(aq) / (2 * jq)
        if not (v_min <= w <= v_max):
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
    # Selected/nominal total duration (for Discrete, k*delta; for a kept rest,
    # T_old-k*delta or (K-k)*delta).  The motion duration itself is always
    # sum(phases), as in the spec; planned_duration is only the reported or
    # rest-comparison nominal value.
    planned_duration: Optional[Q] = None
    # Effective bounds of the calculation that created this trajectory:
    # (v_min, v_max, a_min, a_max); v entries are None for velocity control.
    effective_bounds: Optional[tuple] = None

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

    def actual_scales(self, t=None):
        """Largest |p|, |v|, |a| actually reached on the motion/target query.

        Scales are the quantities reached by this trajectory (positions,
        velocities, accelerations), never a limit times duration squared and
        never a jerk value.
        """
        p_abs = max(abs(self.initial[0]), abs(self.p_end or self.initial[0]))
        if self.target_p is not None:
            p_abs = max(p_abs, abs(self.target_p))
        v_abs = max(abs(self.initial[1]), abs(self.target_v))
        if self.infinite_jerk:
            a_abs = Q(0)
        else:
            a_abs = abs(self.initial[2])
            if self.target_af is not None:
                a_abs = max(a_abs, abs(self.target_af))
        # Positions extreme on the motion.
        try:
            (minv, _), (maxv, _) = self.extrema_dec()
            p_abs = max(p_abs, abs(lr.q(minv)), abs(lr.q(maxv)))
        except Exception:
            pass
        if self.infinite_jerk:
            a = Q(0)
            v = self.initial[1]
            p = self.initial[0]
        else:
            a = self.initial[2]
            v = self.initial[1]
            p = self.initial[0]
        for d, u in self.phases:
            if self.infinite_jerk:
                a_abs = max(a_abs, abs(u))
                v_start = v
                v_next = v + u * d
                v_abs = max(v_abs, abs(v), abs(v_next))
                # p linear/quadratic; endpoints plus stationary point
                p_next = p + v_start * d + u * d * d / 2
                p_abs = max(p_abs, abs(p), abs(p_next))
                if u != 0:
                    r = -v_start / u
                    if 0 < r < d:
                        pr = p + v_start * r + u * r * r / 2
                        p_abs = max(p_abs, abs(pr))
                p = p_next
                v = v_next
            else:
                a_next = a + u * d
                a_abs = max(a_abs, abs(a), abs(a_next))
                cand = [Q(0), d]
                if u != 0:
                    r = -a / u
                    if 0 < r < d:
                        cand.append(r)
                for s in cand:
                    vv = v + a * s + u * s * s / 2
                    v_abs = max(v_abs, abs(vv))
                # position extrema are included via extrema_dec above
                p = p + v * d + a * d * d / 2 + u * d ** 3 / 6
                v = v + a * d + u * d * d / 2
                a = a_next
        if t is not None:
            tq = lr.q(t)
            if tq > 0:
                pc, vc, ac = self.exact_state_at(tq)
                p_abs = max(p_abs, abs(pc))
                v_abs = max(v_abs, abs(vc))
                a_abs = max(a_abs, abs(ac))
        tiny = Q(1, 10**300)
        return max(p_abs, tiny), max(v_abs, tiny), max(a_abs, tiny)

    def sample_error_bounds(self, t):
        """Numeric sample-error tolerances (beta_p, beta_v, beta_a).

        The spec's beta functions are proof targets, not fixed constants; the
        scales here are the actual largest position, velocity and acceleration
        reached (no limits times duration squared, no jerk values).
        """
        p_scale, v_scale, a_scale = self.actual_scales(t)
        factor = 64 * U   # numeric proof-target stand-in; relative to actual values
        beta_a = factor * a_scale + 16 * ETA * max(Q(1), a_scale)
        beta_v = factor * v_scale + 16 * ETA * max(Q(1), v_scale)
        beta_p = factor * p_scale + 16 * ETA * max(Q(1), p_scale)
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
                            r = -c1 / (2 * c2)
                            if 0 < r < d:
                                roots.append(r)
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
            roots = _rational_poly_roots(coeffs, l, h)
            if roots == "all":
                return _root_convert(lo_abs)
            for root in roots:
                # Convert root back to absolute time and keep earliest.
                t_abs = _root_convert(cum) + root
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


def _poly_trim(coeffs):
    tree = [lr.q(c) for c in coeffs]
    while len(tree) > 1 and tree[0] == 0:
        tree.pop(0)
    return tree


def _poly_eval_q(coeffs, x: Q) -> Q:
    y = Q(0)
    for c in coeffs:
        y = y * x + c
    return y


def _poly_deriv_q(coeffs):
    degree = len(coeffs) - 1
    if degree <= 0:
        return [Q(0)]
    return [c * (degree - i) for i, c in enumerate(coeffs[:-1])]


def _poly_divmod_q(a, b):
    a = _poly_trim(a)
    b = _poly_trim(b)
    if len(b) == 1 and b[0] == 0:
        raise ZeroDivisionError("polynomial division by zero")
    if len(a) < len(b) or (len(a) == 1 and a[0] == 0):
        return [Q(0)], a
    quotient = [Q(0)] * (len(a) - len(b) + 1)
    remainder = list(a)
    while len(remainder) >= len(b) and not (len(remainder) == 1 and remainder[0] == 0):
        coeff = remainder[0] / b[0]
        quotient[len(a) - len(remainder)] = coeff
        for i in range(len(b)):
            remainder[i] -= coeff * b[i]
        remainder = _poly_trim(remainder)
    return _poly_trim(quotient), _poly_trim(remainder)


def _poly_gcd_q(a, b):
    a, b = _poly_trim(a), _poly_trim(b)
    while not (len(b) == 1 and b[0] == 0):
        _, r = _poly_divmod_q(a, b)
        a, b = b, r
    if len(a) == 1 and a[0] == 0:
        return [Q(1)]
    lead = a[0]
    return [c / lead for c in a]


def _sturm_sequence(poly):
    p0 = _poly_trim(poly)
    p1 = _poly_trim(_poly_deriv_q(p0))
    seq = [p0]
    if not (len(p1) == 1 and p1[0] == 0):
        seq.append(p1)
    while len(seq) >= 2:
        _, rem = _poly_divmod_q(seq[-2], seq[-1])
        if len(rem) == 1 and rem[0] == 0:
            break
        seq.append([-c for c in rem])
    return seq


def _sturm_variations(seq, x: Q) -> int:
    signs = []
    for poly in seq:
        value = _poly_eval_q(poly, x)
        if value != 0:
            signs.append(1 if value > 0 else -1)
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def _root_convert(qv: Q) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 100
        return Decimal(qv.numerator) / Decimal(qv.denominator)


def _rational_poly_roots(coeffs_q, lo: Q, hi: Q):
    """All distinct real roots in [lo, hi] of a degree <= 3 rational polynomial.

    Exact Fraction Sturm isolation (squarefree part, endpoints handled
    separately, rational bisection), so near-zero values, tangencies and
    repeated roots are decided without any absolute tolerance.  Returns
    Decimal approximations at 100 digits for the final time value.
    """
    coeffs = _poly_trim(coeffs_q)
    if len(coeffs) == 1:
        # Identically zero: every point is a root.
        return "all" if coeffs[0] == 0 else []
    degree = len(coeffs) - 1
    if degree == 1:
        r = -coeffs[1] / coeffs[0]
        return [_root_convert(r)] if lo <= r <= hi else []
    gcd_poly = _poly_gcd_q(coeffs, _poly_deriv_q(coeffs))
    squarefree, _ = _poly_divmod_q(coeffs, gcd_poly)
    squarefree = _poly_trim(squarefree)
    roots_q = []
    # Exact roots at the interval endpoints.
    if _poly_eval_q(squarefree, lo) == 0:
        roots_q.append(lo)
        squarefree, _ = _poly_divmod_q(squarefree, [Q(1), -lo])
        squarefree = _poly_trim(squarefree)
    if hi != lo and _poly_eval_q(squarefree, hi) == 0:
        roots_q.append(hi)
        squarefree, _ = _poly_divmod_q(squarefree, [Q(1), -hi])
        squarefree = _poly_trim(squarefree)
    rel_target = Q(1, 10**60)
    abs_target = Q(1, 10**100)

    def isolate(poly, left, right, out):
        poly = _poly_trim(poly)
        if len(poly) <= 1:
            return
        seq = _sturm_sequence(poly)
        count = _sturm_variations(seq, left) - _sturm_variations(seq, right)
        if count <= 0:
            return
        if count == 1:
            a, b = left, right
            fa = _poly_eval_q(poly, a)
            if fa == 0:
                out.append(a)
                return
            fb = _poly_eval_q(poly, b)
            if fb == 0:
                out.append(b)
                return
            for _ in range(600):
                mid = (a + b) / 2
                scale = max(abs(a), abs(b))
                if b - a <= scale * rel_target + abs_target:
                    break
                fm = _poly_eval_q(poly, mid)
                if fm == 0:
                    a = b = mid
                    break
                if (fa > 0) != (fm > 0):
                    b = mid
                else:
                    a, fa = mid, fm
            out.append((a + b) / 2)
            return
        mid = (left + right) / 2
        fm = _poly_eval_q(poly, mid)
        if fm == 0:
            out.append(mid)
            reduced, _ = _poly_divmod_q(poly, [Q(1), -mid])
            isolate(reduced, left, mid, out)
            isolate(reduced, mid, right, out)
        else:
            isolate(poly, left, mid, out)
            isolate(poly, mid, right, out)

    if lo < hi and len(squarefree) > 1:
        isolate(squarefree, lo, hi, roots_q)
    unique = sorted(set(roots_q))
    return [_root_convert(r) for r in unique]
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
    """Apply the per-side effective-limit rules to planning state x.

    Each bound is treated separately with tolerance tau relative to that
    bound.  x.v and the settled speed w raise a bound only when within tau of
    it; w outside tolerance is neither an error nor a raise.  An
    out-of-tolerance current state recovers under the given limits, so no
    bound is raised in that case.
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
    if out_of_limits:
        # Recovery starts from an out-of-tolerance state under the given limits.
        a_eff_max, a_eff_min = a_max, a_min
        v_eff_max, v_eff_min = problem.v_max, problem.v_min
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

    def _normalize_input(self, input_spec: InputSpec) -> InputSpec:
        """Loop input: input delta is ignored; constructed delta is used."""
        return replace(input_spec, delta=self.delta_float)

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

    @staticmethod
    def _active_target(spec: InputSpec):
        if spec.control == "position":
            return (spec.pf, spec.vf, spec.af)
        return (spec.vf, spec.af)

    @staticmethod
    def _given_limits_not_stricter(old_spec: InputSpec, new_spec: InputSpec) -> bool:
        old_p = old_spec.to_problem()
        new_p = new_spec.to_problem()
        if new_p.a_max < old_p.a_max or new_p.a_min > old_p.a_min:
            return False
        if old_p.position and new_p.position:
            if new_p.v_max < old_p.v_max or new_p.v_min > old_p.v_min:
                return False
        # ignored velocity bounds in velocity control are skipped
        return True

    def _cut_phases(self, trajectory: Trajectory, t0: Q):
        if t0 >= trajectory.duration:
            return []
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
        return new_phases

    def _rest_trajectory(self, old: Trajectory, eff: EffectiveState,
                         t0: Q) -> Trajectory:
        """Tail of the stored trajectory from old k*delta, with rest reports."""
        x = old.exact_state_at(t0, for_sampling=True)
        new_phases = self._cut_phases(old, t0)
        if old.discrete_k is not None:
            old_count = int(old.discrete_k)
            cycle_at = int(self.cycle)
            rest_count = max(0, old_count - cycle_at)
            T_rest = lr.q(rest_count) * self.delta
            rest_k = rest_count
        else:
            T_rest = old.duration - t0
            rest_k = None
        T_r_rest = old.recovery_time - t0
        if T_r_rest < 0:
            T_r_rest = Q(0)
        rest = Trajectory(
            control=old.control,
            j_max=old.j_max,
            initial=x,
            phases=new_phases,
            target_v=old.target_v,
            target_af=old.target_af,
            target_p=old.target_p,
            p_end=old.p_end,
            discrete_k=rest_k,
            recovery_time=T_r_rest,
            kept_rest=True,
            old_duration=old.duration,
            planned_duration=T_rest,
            effective_bounds=old.effective_bounds,
        )
        # independent_min_durations for a kept rest: min(T*, rest time).
        t_star = lr.t_star_dec(eff.problem)
        rest_time = lr.dec(T_rest)
        rest.independent_min_duration = (rest_time if t_star is None
                                         else min(t_star, rest_time))
        return rest

    def _rest_eligible(self, old: Trajectory, old_spec: InputSpec,
                       new_spec: InputSpec, stored: bool,
                       t_min_not_raised: bool) -> bool:
        if not stored or self.last_sample_exact_time is None or old_spec is None:
            return False
        t0 = self.last_sample_exact_time
        if old.control != new_spec.control:
            return False
        if self._active_target(old_spec) != self._active_target(new_spec):
            return False
        old_prob = old_spec.to_problem()
        new_prob = new_spec.to_problem()
        if (old_prob.finite_jerk != new_prob.finite_jerk):
            return False
        if old_prob.finite_jerk and new_prob.j_max is not None:
            if new_prob.j_max < old_prob.j_max:
                return False
        if not self._given_limits_not_stricter(old_spec, new_spec):
            return False
        # Timing settings must not become stricter.
        if not t_min_not_raised:
            return False
        if old_prob.discrete != new_prob.discrete:
            return False
        if new_prob.discrete and old_prob.delta != new_prob.delta:
            return False
        # In Discrete, eligibility is by cycle count k <= K; the phase sum
        # T_old may differ from K*delta by rounding tolerance.
        if old_prob.discrete:
            if old.discrete_k is None or self.cycle > int(old.discrete_k):
                return False
        elif t0 > old.duration:
            return False
        return True

    def _plan_from_state(self, eff: EffectiveState, input_spec: InputSpec,
                         stored: bool, without_t_min: bool):
        problem = eff.problem
        if without_t_min:
            problem = replace(problem, t_min=Q(0))
        return self.planner(problem, state=eff.state,
                            out_of_limits=eff.current_out_of_limits,
                            input_spec=input_spec, stored=stored)

    def _duration_constants(self, problem: lr.Problem):
        """Fixed row duration constants from the library spec, or None.

        Position with finite j_max has constants to be fixed by the general
        solver's proof (None -> decisions needing a tolerance are Unjudged).
        """
        if problem.control == "velocity" and not problem.finite_jerk:
            return (Q(1, 2**51), ETA)
        if problem.control == "velocity" and problem.finite_jerk:
            return (Q(1, 2**52), 3 * ETA)
        if problem.control == "position" and not problem.finite_jerk:
            return (Q(1, 2**52), 3 * ETA)
        return None

    def _choose_rest(self, rest: Trajectory, fresh, eff: EffectiveState):
        """Apply the library rest rule; returns the chosen trajectory.

        fresh may be None or ('error', code) when no fresh plan exists.
        Recovery durations are exact closed-form rationals (or Unjudged, which
        propagates before this point); they are compared exactly, so an exact
        tie needs no tolerance.  Totals are compared with the row's fixed
        duration constants; a general finite-jerk position tie has no fixed
        constants and raises Unjudged when its total exceeds fresh.
        """
        if fresh is None or (isinstance(fresh, tuple) and fresh and fresh[0] == "error"):
            return rest
        T_r_rest = rest.recovery_time
        T_r_fresh = fresh.recovery_time
        # Recoveries are exact closed forms only; compare exact rationals.
        relation = 0 if T_r_rest == T_r_fresh else (-1 if T_r_rest < T_r_fresh else 1)
        if relation < 0:
            return rest
        if relation > 0:
            return fresh
        # Equal time back within limits: compare total durations.
        T_rest = rest.planned_duration if rest.planned_duration is not None else rest.duration
        T_fresh = fresh.planned_duration if fresh.planned_duration is not None else fresh.duration
        constants = self._duration_constants(eff.problem)
        if T_rest <= T_fresh:
            return rest
        if constants is None:
            raise lr.Unjudged("duration tolerance for general jerk-limited "
                              "position is an unfixed proof target; rest tie unjudged")
        eps, eta = constants
        if T_rest <= (1 + eps) * T_fresh + eta:
            return rest
        return fresh

    def update(self, input_spec: InputSpec) -> StepResult:
        snapshot = (self.trajectory, self.cycle, self.last_calculation_input,
                    self.last_returned_state, self.last_sample_exact_time)
        # In the loop any input delta is ignored; the constructed delta is used.
        normalized = self._normalize_input(input_spec)
        expected = self.expected_input()
        recalc = self.trajectory is None or expected is None or \
            not normalized.expected_matches(expected)
        new_calc = recalc
        if recalc:
            reason = validate_input(normalized, False, False)
            if reason is not None:
                return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)
            problem = normalized.to_problem()
            old_spec = self.last_calculation_input
            # Stored state requires exact match to the last returned sample and
            # a previous successful update (last_sample_exact_time is old k*delta).
            if self.trajectory is not None and self._same_state_as_last_sample(normalized):
                x = self._exact_stored_state_at_last_cycle()
                stored = True
            else:
                x = (problem.p0, problem.v0,
                     problem.a0 if problem.a0 is not None else Q(0))
                stored = False
            eff = effective_limits(problem, x)
            target_reason = _validate_target_for_calculation(normalized, problem)
            if target_reason is not None:
                return StepResult(lr.CODE_INVALID, False, self._rounded_time(), None, False)

            control_target_same = (old_spec is not None and
                                   old_spec.control == normalized.control and
                                   self._active_target(old_spec) == self._active_target(normalized))
            if old_spec is not None:
                old_tmin = lr.q(old_spec.t_min)
                new_tmin = lr.q(normalized.t_min)
                t_min_not_raised = new_tmin <= old_tmin
            else:
                t_min_not_raised = True
            # For an unchanged target from the stored state with t_min not
            # raised, t_min is not applied again (kept rest or fresh plan).
            ignore_t_min = stored and control_target_same and t_min_not_raised

            rest_possible = (stored and self.trajectory is not None and
                             self._rest_eligible(self.trajectory, old_spec,
                                                 normalized, stored,
                                                 t_min_not_raised))
            plan_result = None
            if rest_possible:
                assert old_spec is not None
                rest = self._rest_trajectory(self.trajectory, eff,
                                             self.last_sample_exact_time)
                # independent_min_durations for a kept rest: min(T_i*, rest
                # time), with T_i* computed without synchronization, t_min or
                # discretization (including a recovery if one is needed).
                rest_time = rest.planned_duration if rest.planned_duration is not None else rest.duration
                eff_cont = replace(
                    eff,
                    problem=replace(eff.problem, t_min=Q(0), discrete=False,
                                    delta=None),
                )
                ind_plan = self._plan_from_state(eff_cont, normalized, stored,
                                                 without_t_min=True)
                if isinstance(ind_plan, tuple) and ind_plan and ind_plan[0] == "error":
                    rest.independent_min_duration = lr.dec(rest_time)
                elif ind_plan is None:
                    rest.independent_min_duration = lr.dec(rest_time)
                else:
                    ind_dur = (ind_plan.planned_duration
                               if ind_plan.planned_duration is not None
                               else ind_plan.duration)
                    rest.independent_min_duration = min(lr.dec(ind_dur),
                                                        lr.dec(rest_time))
                # P_fresh is always made without t_min.
                fresh = self._plan_from_state(eff, normalized, stored,
                                              without_t_min=True)
                plan_result = self._choose_rest(rest, fresh, eff)
            else:
                plan_result = self._plan_from_state(eff, normalized, stored,
                                                    without_t_min=ignore_t_min)
            if isinstance(plan_result, tuple) and plan_result and plan_result[0] == "error":
                return StepResult(plan_result[1], False, self._rounded_time(), None, False)
            if plan_result is None:
                raise lr.Unjudged("planner returned no result and no error")
            # Commit the calculation.
            self.trajectory = plan_result
            self.cycle = 0
            self.last_calculation_input = normalized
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
            finished = t_exact >= traj.duration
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
        raise lr.Unjudged("no independent_min_durations reference value for trajectory")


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
    if not tp.finite_jerk and tp.af != 0:
        return False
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

    eff_bounds = (problem.v_min, problem.v_max, problem.a_min, problem.a_max)

    # Exact within-limit existence decision.  A numerical failure or ambiguous
    # algebraic contact must surface as Unjudged, never as an expected error.
    recovery = out_of_limits or not lr.motion_exists_within_limits(problem)
    if recovery:
        # Exact closed-form recovery only; other recoveries raise Unjudged.
        T_r_q, p_r, v_r, a_r, rec_phases = lr._recovery_search_dec(problem)
        T_r_q = lr.q(T_r_q)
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
        kind, total_dur, k = lr.select_duration(main_problem, offset=T_r_q)
        if kind == "duration_error":
            return ("error", lr.CODE_DURATION)
        if kind != "ok":
            # A failed main plan after recovery is a reference limitation, not
            # evidence that the input must be ErrorInvalidInput.
            raise lr.Unjudged("main plan after exact recovery could not be decided "
                              "(blocked interval or no-motion distinction not exact)")
        T_r_d = lr.dec(T_r_q)
        main_duration = total_dur - T_r_d
        if main_duration < 0:
            main_duration = Decimal(0)
        try:
            main_phases = build_phases(main_problem, main_duration)
        except Exception as exc:
            raise lr.Unjudged(f"reference phase construction failed after recovery: {exc}") from exc
        phases = [(lr.q(d), lr.q(u)) for d, u in rec_phases] + main_phases
        T_star_main = lr.t_star_dec(main_problem)
        ind = None
        if T_star_main is not None:
            ind = T_r_d + T_star_main
        planned = (lr.q(k) * main_problem.delta if k is not None and main_problem.delta is not None
                   else lr.q(total_dur))
        traj = Trajectory(
            control=problem.control,
            j_max=problem.j_max,
            initial=initial,
            phases=phases,
            target_v=target_v,
            target_af=target_af,
            target_p=target_p,
            discrete_k=k,
            recovery_time=T_r_q,
            independent_min_duration=ind,
            planned_duration=planned,
            effective_bounds=eff_bounds,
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
    except Exception as exc:
        raise lr.Unjudged(f"reference phase construction failed: {exc}") from exc
    tstar = lr.t_star_dec(problem)
    planned = (lr.q(k) * problem.delta if k is not None and problem.delta is not None
               else lr.q(total_dur))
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
        planned_duration=planned,
        effective_bounds=eff_bounds,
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
