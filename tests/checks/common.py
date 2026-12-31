"""Shared parsing, bounds, error rules and exact reference arithmetic for the tests."""

import math
import re
import struct
from contextlib import contextmanager
from decimal import Decimal, localcontext, getcontext
from fractions import Fraction as Q
from math import isqrt, lcm

from phases import integrate

# Accepted ranges: limits in [L_LO, WIDE_L_HI), durations in [T_LO, T_HI].
L_LO, WIDE_L_HI = Q(1e-6), Q(1e9)
T_LO, T_HI = Q(1e-9), Q(7e3)
LIMIT_TOL, END_TOL = Q("1e-12"), Q("1e-8")
A_TOL = 2.0 ** -50
RUCKIG_V_TOL, RUCKIG_A_TOL = 1e-8, 1e-12
RUCKIG_RANGE = 7e3
ULP = 2.0 ** -52
OPT_ULPS = 2
U = Q(1, 2**53)
EPS = Q(8, 2**52)
ETA = Q(1, 2**1074)
POSITION_PEAK, PJERK_PEAK = 1 + 8*U, 1 + 5*U
POSITION_STILL = Q(1) / 2**74  # below this, a distance may be missed by as much if a duration is requested
INVALID, TOO_LONG = "ErrorInvalidInput", "ErrorTrajectoryDuration"
ERRORS = (INVALID, TOO_LONG)
REL_TOL = Decimal(1000 * ULP)
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
KINDS = {"position": "position", "scurve": "jerk", "position_jerk": "position",
         "brake": "brake", "velocity_state": "vstate", "position_jerk_state": "pjstate",
         "position_state": "pstate", "position_jerk_general": "pjgeneral"}
# S-curves of the velocity are the rows `jerk` of position's text program, moves without a jerk limit the rows `pstate` of velocity_state's, and
# jerk-limited moves without an acceleration at the ends are rows `pjgeneral` with two zeros (`general_case`).
PROGRAM = {"scurve": "position", "position_state": "velocity_state", "position_jerk_state": "position_jerk_general"}
WIDTHS = {"position": 5, "scurve": 5, "position_jerk": 7, "brake": 10,
          "velocity_state": 6, "position_jerk_state": 6, "position_state": 6, "position_jerk_general": 6}
getcontext().prec = 50


def sign(p, q=0, a=0, r=0, b=0):
    """The sign of p + q sqrt(a) + r sqrt(b), exactly."""
    if r and b:
        left, right = sign(p, q, a), sign(r)
        return left * sign(p * p + q * q * a - r * r * b, 2 * p * q, a) if left * right < 0 else left or right
    if q and a:
        left, right = sign(p), sign(q)
        return left * sign(p * p - q * q * a) if left * right < 0 else left or right
    return (p > 0) - (p < 0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def numbers(tokens):
    values = tuple(map(float, tokens))
    require(all(map(math.isfinite, values)), "nonfinite number")
    require(all(DECIMAL.fullmatch(token) for token in tokens), "expected decimal binary64 tokens")
    return values


def rows(path, skip_input_comments=False):
    with open(path) as stream:
        for lineno, line in enumerate(stream, 1):
            line = line.strip()
            if skip_input_comments and (not line or line.startswith("#")):
                continue
            require(bool(line), f"{path}:{lineno}: blank result row")
            yield lineno, line.split()


def cmp(left, right):
    return int(left > right) - int(left < right)


def capacity(t, limit, slope):
    ramp = min(t / 2, limit / slope)
    return slope * ramp * (t - ramp)


def check_optimal(t, compare_to_optimum, underflow=ETA, eps=EPS):
    # Rearrange |t - T*| <= eps*T* + underflow to bound T*. The
    # comparator decides both inequalities without rounding an irrational root.
    require(compare_to_optimum((t - underflow) / (1 + eps)) <= 0
            and compare_to_optimum((t + underflow) / (1 - eps)) >= 0,
            "duration outside the float optimality bound")


# An end may miss this part of the speed limit, with a jerk limit.
MISSED = 2**43


def speed_counted(v0, a0, vf, af, v, a, j, time):
    """The speed limit that the errors of an answer with a jerk limit are a share of. For a limit that is missing a number stands in, which is little more than
    what motions of 8 times the time reach, or than 32 times what turning round needs: this is the largest that it may be (`Speed-near` in rattle/motion/specs/Seen.antt)."""
    if v < math.inf:
        return Q(v)
    more, ends = 1 + Q(3, 10**6), (abs(Q(a0)), abs(Q(af)))
    rate = more*(sum(ends) + 8*Q(j)*time)/2
    rate = rate if a == math.inf else min(rate, Q(a))
    speeds = abs(Q(v0)), abs(Q(vf))
    return max(Q(1, 10**6), more*(sum(speeds) + 8*rate*time)/2, 32*more*(max(speeds) + max(ends)**2/(2*Q(j))))


def may_miss(p0, v0, a0, pf, vf, af, v, a, j, time):
    """How far the end of an answer with a jerk limit may be off the target's speed and place: 2^-43 of the speed limit, for the place in each second, and
    2^-49 of the positions, but nothing for them between two states at rest."""
    share = speed_counted(v0, a0, vf, af, v, a, j, time)/MISSED
    return share, share*time + ((abs(Q(p0)) + abs(Q(pf)))/2**49 if v0 or a0 or vf or af else 0)


def nearby_room(target, size):
    """How far the end of the direct motion may lie from the target: a rounding error of the two ends, whose sizes add up
    to `size` (|D| if only D is given), and a small part of the target itself. Never one of the limits or the time."""
    return min(size/2**49, abs(target)/2**10)


def beside_direct(target, way, beyond):
    """The two neighbouring binary64 numbers (e, x) between which the direct motion ends, `e` at its end or before it and `x`
    strictly beyond in the direction `way`; beyond(x) decides that. None if they do not lie within 2^-9 of the target."""
    def number(n):
        return Q(math.copysign(struct.unpack("<d", struct.pack("<q", abs(n)))[0], n))

    def place(x):
        n = struct.unpack("<q", struct.pack("<d", abs(x)))[0]
        return n if x >= 0 else -n

    far = place(float(target))
    near = place(float(target*(1 - way*cmp(target, 0)*Q(1, 2**9))))
    if way*(far - near) <= 0:
        near = far - way
    if not beyond(number(far)):
        far += way
    if beyond(number(near)) or not beyond(number(far)):
        return None
    while abs(far - near) > 1:
        middle = (far + near)//2
        near, far = (near, middle) if beyond(number(middle)) else (middle, far)
    return number(near), number(far)


def check_least(t, target, old, size, ends, arrived, compare, side, underflow, eps):
    """The duration rule for moving states ("a target next to a jump" in spec/motion.md). Returns "exact" where t is accurate to
    T*(target) and the profile arrives there, or "nearby" where both hold for the end e of the direct ramp, rounded away
    from 0, across the jump of T* there: both ends move the same way, the target lies strictly short of the ramp, within
    `nearby_room` and the end tolerance `old` of e, T*(e) is within the cap, and every motion for the target, and for the
    number next to e short of the ramp, takes at least (1 + 2^-10) t.

    arrived is the interval of the displacements at which the profile arrives by its own speeds, compare(probe, e)
    compares a time with T*(e) and side(e) places e against the direct ramp."""
    low, high = (t - underflow) / (1 + eps), (t + underflow) / (1 - eps)
    if compare(low, target) <= 0 <= compare(high, target) and compare(T_HI, target) >= 0:
        require(arrived[0] <= target <= arrived[1], "profile misses its target for its size")
        return "exact"
    longer = t * (1 + Q(1, 2**10))
    require(compare(longer, target) <= 0, "duration outside the float optimality bound")
    way = cmp(ends[0], 0)
    require(way and way == cmp(ends[1], 0) and side(target) == -way, "duration for another target without a jump of T*")
    pair = beside_direct(target, -way, lambda e: side(e) == -way)
    require(pair and abs(pair[0] - target) <= min(old, nearby_room(target, size)),
            "the direct ramp ends further from the target than a rounding error")
    e, short = pair
    require(compare(longer, short) <= 0, "the least time hardly jumps at the direct ramp")
    require(arrived[0] <= e <= arrived[1], "profile misses the end of the direct ramp for its size")
    require(compare(low, e) <= 0 <= compare(high, e) and compare(T_HI, e) >= 0,
            "duration outside the float optimality bound of the direct ramp's end")
    return "nearby"


def rounded_down_tolerances(first, rate, durations, more=0):
    """End errors of a ramp, hold and ramp back whose exact times were each rounded down to binary64.

    `first` is the initial acceleration and `rate` the jerk (or velocity and acceleration, one order lower). `more` is
    what the last time may lie below its rounding in addition.
    """
    lost = [Q(d)/2**52 + ETA for d in durations]
    lost[2] += more
    small = abs(rate)*(lost[0] + lost[2])
    peak = max(abs(first), abs(first + rate*Q(durations[0]))) + small
    after = abs(first + rate*(Q(durations[0]) - Q(durations[2])))
    time = sum(map(Q, durations)) + sum(lost)
    return small, max(peak, after + small)*sum(lost) + abs(rate)*lost[0]*time


def ramp_side(e, b, c, slope):
    """On which side of the direct ramp from b to c the change e of its integral lies."""
    return cmp(2*slope*e, (b + c)*abs(c - b))


def up(x):
    return math.nextafter(x, math.inf)


def down(x):
    return math.nextafter(x, -math.inf)


def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def around(x, n=3):
    out = [x]
    low = high = x
    for _ in range(n):
        low, high = down(low), up(high)
        out += [low, high]
    return out


# Velocity control (docs/math.md, chapter 2).

def velocity_t_star(v0, vf, a_max, a_min):
    d = Q(vf) - Q(v0)
    return d / Q(a_max) if d >= 0 else d / Q(a_min)


def velocity_tolerance(v0, vf):
    return max(1e-8, 8 * 2.0 ** -53 * max(abs(v0), abs(vf)))


def velocity_error(kind, v0, vf, a_max, a_min, t_f):
    """The error the velocity spec requires for these inputs, or None."""
    fixed = kind == "with_duration"
    if not (all(map(math.isfinite, (v0, vf, a_max, a_min)))
            and L_LO <= Q(a_max) < WIDE_L_HI and -WIDE_L_HI < Q(a_min) <= -L_LO):
        return INVALID
    if fixed and not (math.isfinite(t_f) and Q(t_f) >= T_LO):
        return INVALID
    if fixed and Q(t_f) > T_HI or velocity_t_star(v0, vf, a_max, a_min) > T_HI:
        return TOO_LONG
    return None


# S-curve velocity control and position control without a jerk limit (docs/math.md, chapter 2).

def ramp_t_star(D, v_max, a_max):
    D, v, a = Decimal(D), Decimal(v_max), Decimal(a_max)
    return 2 * (D / a).sqrt() if D <= v * v / a else D / v + v / a


def scurve_error(case):
    """The error the jerk-limited velocity spec requires, or None."""
    v0, vf, a_max, j_max, _ = case
    if not (all(map(math.isfinite, (v0, vf, a_max, j_max)))
            and all(L_LO <= Q(x) < WIDE_L_HI for x in (a_max, j_max))):
        return INVALID
    return TOO_LONG if abs(Q(vf) - Q(v0)) > capacity(T_HI, Q(a_max), Q(j_max)) else None


def position_error(case):
    """The error the position spec asks for, or None."""
    d, v_max, a_max, requested = case
    if not (math.isfinite(d) and d >= 0
            and all(math.isfinite(x) and L_LO <= Q(x) < WIDE_L_HI for x in (v_max, a_max))):
        return INVALID
    if requested != 0 and not (math.isfinite(requested) and Q(requested) >= T_LO):
        return INVALID
    if Q(requested) > T_HI or Q(d) > capacity(T_HI, Q(v_max), Q(a_max)):
        return TOO_LONG
    return None


# Rest-to-rest jerk-limited position control (docs/math.md, chapter 3).

def jerk_t_r(w, a, j):
    return 2 * (w / j).sqrt() if w <= a * a / j else w / a + a / j


def jerk_t_star(D, v, a, j):
    D, v, a, j = map(Decimal, (D, v, a, j))
    if v * jerk_t_r(v, a, j) <= D:
        return jerk_t_r(v, a, j) + D / v, v
    vp = (D * j.sqrt() / 2) ** (Decimal(2) / 3)
    if vp > a * a / j:
        b = a * a / j
        vp = (-b + (b * b + 4 * a * D).sqrt()) / 2
    return 2 * jerk_t_r(vp, a, j), vp


def compare_ramp_time(t, amount, limit, slope):
    """Compare t with the optimum via the maximum area at t."""
    if t < 0 or amount == 0:
        return cmp(t, 0)
    return cmp(capacity(t, limit, slope), amount)


def compare_position_jerk_time(t, distance, v_max, a_max, j_max):
    """Compare t with T* using the strictly increasing distance formula in each regime."""
    if t < 0 or distance == 0:
        return cmp(t, 0)
    cruise_time_and_rise = distance / v_max
    if compare_ramp_time(cruise_time_and_rise, v_max, a_max, j_max) >= 0:
        return compare_ramp_time(t - cruise_time_and_rise, v_max, a_max, j_max)
    if distance <= 2 * a_max**3 / j_max**2:
        return cmp(2 * j_max * (t / 4)**3, distance)
    rise = t / 2
    return cmp(a_max * (rise - a_max / j_max) * rise, distance) if rise >= 2*a_max/j_max else -1


def position_jerk_error(case):
    """The error the jerk-limited position spec asks for, or None."""
    d, v_max, a_max, j_max, _ = case
    if not (math.isfinite(d) and d >= 0
            and all(math.isfinite(x) and L_LO <= Q(x) < WIDE_L_HI for x in (v_max, a_max, j_max))):
        return INVALID
    if compare_position_jerk_time(T_HI, Q(d), Q(v_max), Q(a_max), Q(j_max)) < 0:
        return TOO_LONG
    return None


# Braking (docs/math.md, chapter 5).

def brake_t_star(dv, a_max, j):
    return 2 * math.sqrt(dv / j) if dv <= a_max ** 2 / j else dv / a_max + a_max / j


def brake_construction(v0, a0, a_max, j):
    v1 = v0 + a0 * abs(a0) / (2 * j)
    return abs(a0) / j + brake_t_star(abs(v1), a_max, j)


def upper_envelope_area(t, a0, limit, jerk):
    """Integrate Brake.G exactly as three trapezoids with rational widths."""
    peak = min(limit, (a0 + jerk*t) / 2)
    up_time = (peak - a0) / jerk
    down_time = peak / jerk
    return up_time * (a0 + peak) / 2 + (t - up_time - down_time) * peak + down_time * peak / 2


def compare_brake_time(t, v0, a0, limit, jerk):
    minimum_ramp = abs(a0) / jerk
    if t < minimum_ramp:
        return -1
    room = min(upper_envelope_area(t, a0, limit, jerk) + v0,
               upper_envelope_area(t, -a0, limit, jerk) - v0)
    return cmp(room, 0)


def brake_error(case):
    """The error the brake spec asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    v0, a0, limit, jerk, v_max = map(Q, case)
    if not (all(L_LO <= x < WIDE_L_HI for x in (limit, jerk, v_max))
            and abs(v0) <= v_max and abs(a0) <= limit
            and abs(2*jerk*v0 + a0*abs(a0)) <= 2*jerk*v_max):
        return INVALID
    if compare_brake_time(T_HI, v0, a0, limit, jerk) < 0:
        return TOO_LONG
    return None


def brake_residual(k, limit):
    return k*U*limit + 4*ETA*max(1, limit)


# Velocity control from any state (docs/math.md, chapter 2).

def direct_branch(v0, a0, vf, af, j):
    """Exact rational sign of (vf - v0) - dv_direct(a0, af, j): -1, 0, or +1."""
    v0q, a0q, vfq, afq, jq = map(Q, (v0, a0, vf, af, j))
    lhs = 2 * jq * (vfq - v0q)
    rhs = (a0q + afq) * abs(afq - a0q)
    return 0 if lhs == rhs else (1 if lhs > rhs else -1)


def dv_residual_q(v0, a0, vf, af, j):
    """Exact rational (vf - v0) - dv_direct(a0, af, j)."""
    v0q, a0q, vfq, afq, jq = map(Q, (v0, a0, vf, af, j))
    return (vfq - v0q) - (a0q + afq) * abs(afq - a0q) / (2 * jq)


def t_star_pos(dv, a0, af, a_max, j):
    q = j * dv + (a0 * a0 + af * af) / 2
    if q <= a_max * a_max:
        return (2 * q.sqrt() - a0 - af) / j
    return dv / a_max + ((a_max - a0) ** 2 + (a_max - af) ** 2) / (2 * j * a_max)


def velocity_state_t_star(v0, a0, vf, af, a_max, j):
    branch = direct_branch(v0, a0, vf, af, j)
    v0, a0, vf, af, a_max, j = map(Decimal, (v0, a0, vf, af, a_max, j))
    dv = vf - v0
    if branch == 0:
        return abs(af - a0) / j
    if branch > 0:
        return t_star_pos(dv, a0, af, a_max, j)
    return t_star_pos(-dv, -a0, -af, a_max, j)


def integral_G_dec(a0, af, a_max, j, T):
    """Exact integral min(a_max, a0 + j*s, af + j*(T - s)) over [0, T] for T >= |af - a0|/j."""
    ap = (a0 + af + j * T) / 2
    if ap <= a_max:
        return (2 * ap * ap - a0 * a0 - af * af) / (2 * j)
    return a_max * T - ((a_max - a0) ** 2 + (a_max - af) ** 2) / (2 * j)


def integral_H_dec(a0, af, a_max, j, T):
    """Exact integral max(-a_max, a0 - j*s, af - j*(T - s)) over [0, T]."""
    return -integral_G_dec(-a0, -af, a_max, j, T)


def profile_phases_dec(v0, a0, vf, af, a_max, j):
    """List of (duration, jerk) phases achieving T* over 50-digit Decimals."""
    branch = direct_branch(v0, a0, vf, af, j)
    v0, a0, vf, af, a_max, j = map(Decimal, (v0, a0, vf, af, a_max, j))
    dv = vf - v0
    if branch == 0:
        if af == a0:
            return []
        sgn = Decimal(1) if af > a0 else Decimal(-1)
        return [(abs(af - a0) / j, sgn * j)]
    sigma = Decimal(1) if branch > 0 else Decimal(-1)
    b0, bf, sdv = sigma * a0, sigma * af, sigma * dv
    q = j * sdv + (b0 * b0 + bf * bf) / 2
    if q <= a_max * a_max:
        p = q.sqrt()
        return [((p - b0) / j, sigma * j), ((p - bf) / j, -sigma * j)]
    t1 = (a_max - b0) / j
    t2 = (q - a_max * a_max) / (j * a_max)
    t3 = (a_max - bf) / j
    return [(t1, sigma * j), (t2, Decimal(0)), (t3, -sigma * j)]


def brake_closed_form_dec(v0, a0, a_max, j):
    """Exact optimal stop time (docs/math.md, chapter 5), for cross-checking vf = af = 0."""
    v0, a0, a_max, j = map(Decimal, (v0, a0, a_max, j))
    w = v0 + a0 * abs(a0) / (2 * j)
    if w == 0:
        return abs(a0) / j
    sigma = Decimal(-1) if w > 0 else Decimal(1)
    b = sigma * a0
    q = -sigma * j * v0 + b * b / 2
    p = min(a_max, q.sqrt())
    hold = (q - a_max * a_max) / (j * a_max) if q > a_max * a_max else Decimal(0)
    return (p - b) / j + hold + p / j


def scurve_t_star_dec(dv, a_max, j):
    """Exact Jerk1D.tStar for |dv|."""
    dv, a_max, j = abs(Decimal(dv)), Decimal(a_max), Decimal(j)
    if dv <= a_max * a_max / j:
        return 2 * (dv / j).sqrt()
    return dv / a_max + a_max / j


def compare_velocity_state_time(t, v0, a0, vf, af, limit, jerk):
    dv = vf - v0
    side = cmp(2*jerk*dv, (a0 + af)*abs(af - a0))
    if not side:
        return cmp(jerk*t, abs(af - a0))
    q = side*jerk*dv + (a0*a0 + af*af)/2
    twice_peak = jerk*t + side*(a0 + af)
    if q > limit*limit:
        return cmp(limit*twice_peak, q + limit*limit)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def velocity_state_error(case):
    """The error that the contract asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    v0, a0, vf, af, limit, jerk = map(Q, case)
    if not (all(L_LO <= x < WIDE_L_HI for x in (limit, jerk))
            and max(abs(a0), abs(af)) <= limit):
        return INVALID
    if compare_velocity_state_time(T_HI, v0, a0, vf, af, limit, jerk) < 0:
        return TOO_LONG
    return None


def velocity_state_tolerances(t, limit):
    """The allowed final acceleration and velocity errors of a profile of exact duration t."""
    return limit / 2**51, 4 * limit * t / 2**52 + 8 * ETA * max(1, limit)


# Position control from any state (docs/math.md, chapter 2).

def _D(x):
    return x if isinstance(x, Decimal) else Decimal(x)


@contextmanager
def _pstate_context():
    """The position-state reference keeps at least 80 digits, more in a higher-precision caller."""
    outer = getcontext().prec
    with localcontext() as ctx:
        ctx.prec = max(80, outer)
        yield


def d_ramp(v0, vf, a_max):
    with _pstate_context():
        v0, vf, a_max = map(_D, (v0, vf, a_max))
        return (v0 + vf) * abs(vf - v0) / (2 * a_max)


def d_max(v0, vf, v_max, a_max, T):
    """Exact integral of the upper velocity envelope G_T over [0, T] (valid for T >= |vf - v0| / a_max)."""
    with _pstate_context():
        v0, vf, v_max, a_max, T = map(_D, (v0, vf, v_max, a_max, T))
        t_sat = (2 * v_max - v0 - vf) / a_max
        if T <= t_sat:
            return a_max * T * T / 4 + (v0 + vf) * T / 2 - (vf - v0) ** 2 / (4 * a_max)
        return v_max * T - ((v_max - v0) ** 2 + (v_max - vf) ** 2) / (2 * a_max)


def d_min(v0, vf, v_max, a_max, T):
    """Exact integral of the lower velocity envelope H_T over [0, T] (valid for T >= |vf - v0| / a_max)."""
    return -d_max(-_D(v0), -_D(vf), _D(v_max), _D(a_max), _D(T))


def position_state_t_star_with_shape(D, v0, vf, v_max, a_max):
    """Spec closed-form optimal duration T* and shape tag."""
    with _pstate_context():
        D, v0, vf, v_max, a_max = map(_D, (D, v0, vf, v_max, a_max))
        dr = d_ramp(v0, vf, a_max)
        if D == dr:
            return abs(vf - v0) / a_max, "ramp"
        if D > dr:
            d_sat_pos = (2 * v_max * v_max - v0 * v0 - vf * vf) / (2 * a_max)
            if D <= d_sat_pos:
                v_peak = (a_max * D + (v0 * v0 + vf * vf) / 2).sqrt()
                if v0 + vf > 0:
                    return (4 * a_max * D + (vf - v0) ** 2) / (a_max * (2 * v_peak + v0 + vf)), "up_down"
                return (2 * v_peak - v0 - vf) / a_max, "up_down"
            return D / v_max + ((v_max - v0) ** 2 + (v_max - vf) ** 2) / (2 * a_max * v_max), "up_hold_down"
        d_sat_neg = (v0 * v0 + vf * vf - 2 * v_max * v_max) / (2 * a_max)
        if D >= d_sat_neg:
            v_trough_abs = ((v0 * v0 + vf * vf) / 2 - a_max * D).sqrt()
            if v0 + vf < 0:
                return ((vf - v0) ** 2 - 4 * a_max * D) / (a_max * (2 * v_trough_abs - v0 - vf)), "down_up"
            return (2 * v_trough_abs + v0 + vf) / a_max, "down_up"
        return -D / v_max + ((v_max + v0) ** 2 + (v_max + vf) ** 2) / (2 * a_max * v_max), "down_hold_up"


def position_state_t_star(D, v0, vf, v_max, a_max):
    return position_state_t_star_with_shape(D, v0, vf, v_max, a_max)[0]


def blocked_interval(D, v0, vf, v_max, a_max):
    """Returns (T1, T2) if the open interval (T1, T2) of durations > T* is infeasible, else None."""
    with _pstate_context():
        D, v0, vf, v_max, a_max = map(_D, (D, v0, vf, v_max, a_max))
        dr = d_ramp(v0, vf, a_max)
        half_sq = (v0 * v0 + vf * vf) / 2
        if v0 > 0 and vf > 0 and dr <= D < half_sq / a_max:
            rad = (half_sq - a_max * D).sqrt()
            denom = v0 + vf + 2 * rad
            t1 = (4 * a_max * D - (vf - v0) ** 2) / (a_max * denom)
            t2 = denom / a_max
            return (t1, t2)
        if v0 < 0 and vf < 0 and -half_sq / a_max < D <= dr:
            rad = (half_sq + a_max * D).sqrt()
            denom = -(v0 + vf) + 2 * rad
            t1 = (-4 * a_max * D - (vf - v0) ** 2) / (a_max * denom)
            t2 = denom / a_max
            return (t1, t2)
        return None


def is_feasible(D, v0, vf, v_max, a_max, T):
    with _pstate_context():
        D, v0, vf, v_max, a_max, T = map(_D, (D, v0, vf, v_max, a_max, T))
        if T < abs(vf - v0) / a_max:
            return False
        return d_min(v0, vf, v_max, a_max, T) <= D <= d_max(v0, vf, v_max, a_max, T)


def compare_position_state_time(t, disp, v0, vf, v_max, a_max):
    side = cmp(2*a_max*disp, (v0 + vf)*abs(vf - v0))
    if not side:
        return cmp(a_max*t, abs(vf - v0))
    q = side*a_max*disp + (v0*v0 + vf*vf)/2
    twice_peak = a_max*t + side*(v0 + vf)
    if q > v_max*v_max:
        return cmp(v_max*twice_peak, q + v_max*v_max)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def position_state_error(case):
    """The error that the contract of position control without a jerk limit asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    disp, v0, vf, v_max, a_max = map(Q, case)
    if not (all(L_LO <= x < WIDE_L_HI for x in (v_max, a_max))
            and max(abs(v0), abs(vf)) <= v_max):
        return INVALID
    if compare_position_state_time(T_HI, disp, v0, vf, v_max, a_max) < 0:
        return TOO_LONG
    return None


def position_state_tolerances(t, v_max):
    """The allowed final velocity and position errors of a profile of exact duration t."""
    underflow = 8 * ETA * max(1, v_max)
    return v_max / 2**51 + underflow, 4 * v_max * t / 2**52 + underflow


# Jerk-limited position between moving states (docs/math.md, chapter 3).

def direct_side(d, lo, hi, a, j):
    """Compare D and D0 exactly: rounding here can choose the far side of a jump."""
    d, lo, hi, a, j = map(Q, (d, lo, hi, a, j))
    mean, gap = (lo + hi) / 2, hi - lo
    if gap > a * a / j:
        diff = d - mean * (gap / a + a / j)
    elif gap == 0 or mean == 0:
        diff = d
    elif d * mean <= 0:
        diff = d - mean
    else:
        diff = (d * d - 4 * mean * mean * gap / j) * (1 if mean > 0 else -1)
    return (diff > 0) - (diff < 0)


def two_ramps(x, lo, hi, a, j):
    """Time and displacement with peak hi + x and no cruise."""
    rise = jerk_t_r((hi - lo) + x, a, j)
    fall = jerk_t_r(x, a, j)
    return rise + fall, ((lo + hi + x) * rise + (2 * hi + x) * fall) / 2


def crossing(cap, value, target):
    """Bisect a below-to-above crossing; value need not be increasing below target."""
    lo, hi = Decimal(0), cap
    while hi - lo > hi * Decimal("1e-36"):
        mid = (lo + hi) / 2
        y = value(mid)
        if y == target:
            return mid
        if y < target:
            lo = mid
        else:
            hi = mid
    return hi


def position_jerk_state_t_star(d, v0, vf, v, a, j):
    lo, hi = sorted((v0, vf))
    side = direct_side(d, lo, hi, a, j)
    d, lo, hi, v, a, j = map(Decimal, (d, lo, hi, v, a, j))
    if side == 0:
        return jerk_t_r(hi - lo, a, j)
    if side < 0:
        d, lo, hi = d.copy_negate(), hi.copy_negate(), lo.copy_negate()
    cap = v - hi
    t_cap, d_cap = two_ramps(cap, lo, hi, a, j)
    if d >= d_cap:
        return t_cap + (d - d_cap) / v
    x = crossing(cap, lambda x: two_ramps(x, lo, hi, a, j)[1], d)
    return two_ramps(x, lo, hi, a, j)[0]


def position_jerk_state_displacement_bounds(t, v0, vf, v, a, j):
    t, lo, hi, v, a, j = map(Decimal, (t, *sorted((v0, vf)), v, a, j))
    if t < jerk_t_r(hi - lo, a, j):
        return None

    def upper(lo, hi):
        cap = v - hi
        t_cap, d_cap = two_ramps(cap, lo, hi, a, j)
        if t >= t_cap:
            return d_cap + v * (t - t_cap)
        if t == jerk_t_r(hi - lo, a, j):
            return two_ramps(Decimal(0), lo, hi, a, j)[1]
        x = crossing(cap, lambda x: two_ramps(x, lo, hi, a, j)[0], t)
        return two_ramps(x, lo, hi, a, j)[1]

    return -upper(hi.copy_negate(), lo.copy_negate()), upper(lo, hi)


PJSTATE_EXAMPLES = (
    ("both_triangular", (2.578125, 1, 0.6875, 3, 1, 1), Decimal("2.5")),
    ("both_saturated", (12, 0, 1, 4, 1, 1), Decimal(7)),
    ("moving_away", (0.875, -1, 0.75, 3, 1, 1), Decimal(4)),
    ("overshoot_return", (0.875, 0.75, -1, 3, 1, 1), Decimal(4)),
    ("cruise_at_limit", (7.125, 2, 0.5, 2, 1, 1), Decimal("4.5")),
    ("cruise_at_negative_limit", (-7.125, -2, -0.5, 2, 1, 1), Decimal("4.5")),
    ("just_reaches_limit", (3.125, 2, 0.5, 2, 1, 1), Decimal("2.5")),
    ("direct_ramp", (3, 1, 2, 3, 1, 1), Decimal(2)),
    ("zero_same_state", (0, 1, 1, 1, 2, 1), Decimal(0)),
    ("zero_rest", (0, 0, 0, 1, 2, 1), Decimal(0)),
    ("zero_displacement_loop", (0, 1, 0, 2, 1, 2), (3 + Decimal(13).sqrt()) / 2),
    ("duration_gap", (1.75, 1, 1, 2, 2, 1), None),
    ("acceleration_boundary", (1.875, 0, 0.75, 2, 1, 1), Decimal(3)),
    ("away_at_limit", (0.875, -1, 0.75, 1, 1, 1), Decimal(4)),
    ("opposite_limits", (0, 1, -1, 1, 1, 1), Decimal(3)),
    ("zero_same_negative", (0, -1, -1, 1, 2, 1), Decimal(0)),
    ("zero_same_interior", (0, 0.5, 0.5, 1, 2, 1), Decimal(0)),
)
PJSTATE_KNOWN = {
    (0, 1, 1, 1, 2, 1): (4 * math.sqrt(2), -1),
    (0, -1, -1, 1, 2, 1): (4 * math.sqrt(2), 1),
    (0, 0.5, 0.5, 1, 2, 1): (4, -0.5),
    (2 / 3, 0.5, 1.5, 3, 3, 9): (2 / 3, 1),
}


def position_jerk_state_t_star_dec(d, v0, vf, v, a, j):
    """The spec optimum in Decimal arithmetic: 80 digits, or more in a higher-precision caller."""
    outer = getcontext().prec
    with localcontext() as ctx:
        ctx.prec = max(80, outer)

        def t_r(w):
            return 2 * (w / j).sqrt() if w <= a * a / j else w / a + a / j

        def two_ramps_dec(x, lo, hi):
            rise, fall = t_r((hi - lo) + x), t_r(x)
            return rise + fall, ((lo + hi + x) * rise + (2 * hi + x) * fall) / 2

        lo_f, hi_f = sorted((float(v0), float(vf)))
        side = direct_side(float(d), lo_f, hi_f, float(a), float(j))
        d, lo, hi, v, a, j = (Decimal(float(x)) for x in (d, lo_f, hi_f, v, a, j))
        if side == 0:
            return +t_r(hi - lo)
        if side < 0:
            d, lo, hi = -d, -hi, -lo
        cap = v - hi
        t_cap, d_cap = two_ramps_dec(cap, lo, hi)
        if d >= d_cap:
            return +(t_cap + (d - d_cap) / v)
        lower, upper = Decimal(0), cap
        direct, tol = t_r(hi - lo), Decimal(10) ** (10 - ctx.prec)
        while upper - lower > upper * tol:
            mid = (lower + upper) / 2
            time, disp = two_ramps_dec(mid, lo, hi)
            if disp == d:
                return time
            if disp < d:
                lower = mid
            else:
                if lower == 0 and time - direct <= time * tol:
                    return time
                upper = mid
        return two_ramps_dec(upper, lo, hi)[0]


_t_star_dec = position_jerk_state_t_star_dec


def _compare_root_sum(x, y, z):
    """Compare x with sqrt(y) + sqrt(z), checking signs before each squaring."""
    if x < 0:
        return -1
    rest = x*x - y - z
    return cmp(rest*rest, 4*y*z) if rest >= 0 else -1


def compare_position_jerk_state_time(t, d, v0, vf, v_max, a_max, j_max):
    """Compare a rational probe with T* via the spec's upper envelope U(t)."""
    t, d, v0, vf, v, a, j = map(Q, (t, d, v0, vf, v_max, a_max, j_max))
    if v0 == vf == 0:
        return compare_position_jerk_time(t, abs(d), v, a, j)
    lo, hi = sorted((v0, vf))
    gap = hi - lo
    side = direct_side(d, lo, hi, a, j)
    direct = compare_ramp_time(t, gap, a, j)
    if not side:
        return direct
    if direct <= 0:
        return -1
    if side < 0:
        d, lo, hi = -d, -hi, -lo

    def ramp_squared(w):
        return 4*w/j if w*j <= a*a else (w/a + a/j)**2

    x, y = v - lo, v - hi
    rx, ry = ramp_squared(x), ramp_squared(y)
    if _compare_root_sum(t, rx, ry) >= 0:
        return _compare_root_sum(2*(v*t - d), x*x*rx, y*y*ry)
    s = t/2 - 2*gap/(j*t)
    if t - s <= 2*a/j:
        m = hi + j*s*s/4
    elif (t - gap/a)/2 >= 2*a/j:
        s = (t - gap/a)/2
        m = hi + a*(s - a/j)
    else:
        q = a*t - gap
        left = (2*lo + a*(t - a/j))*t - 2*d + 2*q*a/j
        return cmp(left*left, 4*q**3/j) if left >= 0 else -1
    return cmp((m + lo)*t + gap*s, 2*d)


def general_case(case):
    """The same move for position_jerk_general, which answers it: (D, v0, a0, vf, af, v_max, a_max, j_max)."""
    d, v0, vf, *limits = case
    return (d, v0, 0.0, vf, 0.0, *limits)


def position_jerk_state_error(case):
    """The error that position_jerk_general gives a move between two speeds, or None. Next to a jump of T* it may answer
    although the least time is over 7000 s."""
    if error := position_jerk_general_error(general_case(case)):
        return error
    return TOO_LONG if compare_position_jerk_state_time(T_HI, *case) < 0 else None


# Jerk-limited position between arbitrary states (docs/math.md, chapter 3).

PJGENERAL_EPS = Decimal("1e-36")
PJGENERAL_EXAMPLES = (
    ("settle_cruise", (1, 0, 1, 0, -1, 0.5, 1, 1), Decimal(8) / 3),
    ("behind", (-1, 0, -1, 0, 1, 0.5, 1, 1), Decimal(8) / 3),
    ("overshoot_return", (4, -1, 1, -1, -1, 1.5, 1, 1), Decimal(6) + Decimal(8) / 9),
    ("same_positive", (0.5, 0, 1, 1, 1, 2, 1, 1), Decimal(1)),
    ("same_negative", (-0.5, 0, -1, -1, -1, 2, 1, 1), Decimal(1)),
    ("inward_at_limits", (0, -1, 1, 1, 1, 1, 1, 1), Decimal(2)),
    ("identical", (0, 0, 1, 0, 1, 1, 1, 1), Decimal(0)),
    ("single_jerk", (0, 0, -1, 0.5, 2, 1, 2, 3), Decimal(1)),
)


def roots(coeffs, lo, hi):
    """Split quadratics and higher at derivative zeros to catch tangencies."""
    if len(coeffs) == 2:
        x = -Decimal(coeffs[1]) / coeffs[0]
        if lo < x < hi:
            yield x
        return

    def value(x):
        y = coeffs[0]
        for c in coeffs[1:]:
            y = y * x + c
        return y

    derivative = [c * (len(coeffs) - i - 1) for i, c in enumerate(coeffs[:-1])]
    left, f = lo, value(lo)
    if abs(f) <= PJGENERAL_EPS:
        yield lo
    for right in (*roots(derivative, lo, hi), hi):
        g = value(right)
        if abs(g) <= PJGENERAL_EPS:
            yield right
        if f * g < 0:
            lower, upper = left, right
            while upper - lower > PJGENERAL_EPS:
                mid = (lower + upper) / 2
                if mid == lower or mid == upper:
                    break
                if value(mid) * f > 0:
                    lower = mid
                else:
                    upper = mid
            yield upper
        left, f = right, g


def upper_times(d, v0, a0, vf, af, v, a):
    """All upper contacts, in units with jerk 1. p and -z are the switches."""
    Dec, E = Decimal, PJGENERAL_EPS
    left, right = v0 - a0*a0 / 2, vf - af*af / 2
    w = d + left*a0 - right*af + (a0**3 - af**3) / 6
    c = right - left
    aa = a * a

    def candidates():
        # No holds. x = p + z. A single +1 ramp has x = 0.
        if c == 0 and abs(w) <= E and af >= a0:
            yield a0, -a0, Dec(0), Dec(0)
        for x in roots([1, 0, 4*(left + right), -4*w, -c*c], Dec(0), 2*a):
            if x:
                yield (x + c/x) / 2, (x - c/x) / 2, Dec(0), Dec(0)
        # One hold. Exchanging the two virtual endpoints exchanges p and z.
        for u, b, swap in ((left, right, False), (right, left, True)):
            k = aa + b - u
            for y in roots([1, 2*a, k + u + b, 4*a*b, (u + b)*k - 2*a*w], -a, a):
                hold = (b + y*y - u - aa) / a
                yield (y, a, Dec(0), hold) if swap else (a, y, hold, Dec(0))
        # Two holds, solve for peak speed.
        constant = aa*(left + right) - left*left - right*right - 2*a*w
        for m in roots([2, 2*aa, constant], -v, v):
            yield a, a, (m - left - aa) / a, (m - right - aa) / a

    tol = Dec("1e-30")
    for p, z, h, k in candidates():
        if min(p - a0, z + af, p + z, a - p, a - z, h, k) < -tol:
            continue
        if p >= 0 and z >= 0 and left + p*p + p*h > v + tol:
            continue
        yield 2*(p + z) + h + k + af - a0

    # A speed-limit plateau splits the negative-jerk segment at acceleration zero.
    def ramp(gap):
        return 2*gap.sqrt() if gap <= aa else a + gap/a

    rise, fall = ramp(v - left), ramp(v - right)
    cruise = (w - ((v + left)*rise + (v + right)*fall) / 2) / v
    if cruise >= -tol:
        yield rise + fall + cruise + af - a0


def pjgeneral_t_star(d, v0, a0, vf, af, v, a, j):
    args = tuple(map(Decimal, (d, v0, a0, vf, af, v, a, j)))
    if not all(x.is_finite() for x in args) or min(v, a, j) <= 0 or max(abs(a0), abs(af)) > a:
        raise ValueError("invalid limits or acceleration")
    if a0 == af == 0:
        if max(abs(v0), abs(vf)) > v:
            raise ValueError("velocity outside limits")
        return position_jerk_state_t_star(d, v0, vf, v, a, j)
    d, v0, a0, vf, af, v, a, j = args
    d, v0, vf, v = d*j*j, v0*j, vf*j, v*j
    if max(abs(v0), abs(vf), abs(v0+a0*abs(a0)/2), abs(vf-af*abs(af)/2)) > v:
        raise ValueError("insufficient velocity headroom")
    if d == 0 and v0 == vf and a0 == af:
        return Decimal(0)
    return min(t for sign in (1, -1) for t in upper_times(
        sign*d, sign*v0, sign*a0, sign*vf, sign*af, v, a)) / j


# Its binary: exact enclosures of T* from integer polynomial signs, independent of the solver's search.

PJGENERAL_SLACK = Q(1, 2**43)


def position_jerk_general_error(case):
    """ErrorInvalidInput where the contract asks for it, or None.

    ErrorTrajectoryDuration depends on T*, see `pjgeneral_bounds`."""
    if not all(map(math.isfinite, case)):
        return INVALID
    _, u, b, w, f, v, a, j = map(Q, case)
    if not (all(L_LO <= x < WIDE_L_HI for x in (v, a, j)) and max(abs(u), abs(w)) <= v and max(abs(b), abs(f)) <= a
            and max(abs(u + b*abs(b)/(2*j)), abs(w - f*abs(f)/(2*j))) <= v):
        return INVALID
    return None


def pjgeneral_phases(case, fields):
    """The phases of a row, as (seconds, jerk)."""
    _, _, b, _, f, _, _, j = map(Q, case)
    sign, p, z, h, k, c = map(Q, fields)
    require(abs(sign) == 1, "invalid jerk sign")
    require(c >= 0, "negative phase duration")
    middle = [(p, -1), (c, 0), (z, -1)] if c else [(p+z, -1)]
    return [(t/j, sign*j*s) for t, s in
            [(p-sign*b, 1), (h, 0), *middle, (k, 0), (z+sign*f, 1)]]


def pjgeneral_pace(case, fields, time):
    """The pace S of a row, its own speeds added up, and how far off its target it may end by them (the clause
    `Precise` of the spec)."""
    _, u, b, w, f, _, _, j = map(Q, case)
    _, p, z, h, k, _ = map(Q, fields)
    pace = abs(u) + abs(w) + (b*b + f*f + p*(p+h) + z*(z+k) + Q(2, 2**2044))/j
    return pace, PJGENERAL_SLACK*pace*(time + Q(1, 2**1022)/j)


def pjgeneral_end(case, fields):
    """Where the row ends, exactly."""
    *_, (_, _, x, _, _, _) = integrate(pjgeneral_phases(case, fields), Q(0), Q(case[1]), Q(case[2]))
    return x


def pjgeneral_replay(case, fields):
    """Drives a row in exact arithmetic within the proved bounds. Returns the duration, the speed over the
    limit, and the errors of the final speed and position."""
    d, u, b, w, f, v, a, j = map(Q, case)
    speed = v * (1 + PJGENERAL_SLACK)
    x, vel, acc, time, fastest = Q(0), u, b, Q(0), abs(u)
    for t, slope, x, vel, acc, turn in integrate(pjgeneral_phases(case, fields), x, vel, acc):
        require(t >= 0, "negative phase duration")
        require(abs(slope) <= j, "jerk over limit")
        if turn is not None:
            require(abs(turn) <= speed, "velocity over limit inside phase")
            fastest = max(fastest, abs(turn))
        time += t
        require(abs(acc) <= a, "acceleration over limit")
        require(abs(vel) <= speed, "velocity over limit")
        fastest = max(fastest, abs(vel))
    require(d or u != w or b != f or time == 0, "invalid stationary profile")
    require(acc == f and abs(vel-w) <= PJGENERAL_SLACK*v
            and abs(x-d) <= PJGENERAL_SLACK*v*(time + Q(1, 2**1022)/j), "profile misses its target")
    pace, _ = pjgeneral_pace(case, fields, time)
    require(abs(vel-w) <= PJGENERAL_SLACK*pace, "profile misses its target speed for its size")
    require(fastest <= (1 + PJGENERAL_SLACK)*pace, "speed over the pace of the profile")
    return time, max(fastest-v, Q(0)), abs(vel-w), abs(x-d)


def isolate_roots(poly, low, high):
    """Cover the roots by integer points and adjacent pairs, flagging proven existence."""
    degree = len(poly) - 1
    if degree == 1:
        x, r = divmod(-poly[1], poly[0])
        if low <= x and x + bool(r) <= high:
            yield x, x + bool(r), True
        return

    def value(x):
        y = poly[0]
        for c in poly[1:]:
            y = y*x + c
        return y

    derivative = [x*(degree-i) for i, x in enumerate(poly[:-1])]
    left = low
    f = value(left)
    if not f:
        yield left, left, True
    cuts = sorted({(x, y) for x, y, _ in isolate_roots(derivative, low, high)})
    for right, end in (*cuts, (high, high)):
        if right < left:
            continue
        g = value(right)
        if not g:
            yield right, right, True
        if f*g < 0:
            # Any point strictly inside keeps the bracket. The secant's point (Illinois' rule) takes a tenth of
            # the steps of halving; every fourth step halves, so that the end is never far.
            a, b, y0, y1, steps, side = left, right, abs(f), abs(g), 0, 0
            while b-a > 1:
                steps += 1
                m = (a+b)//2 if steps % 4 == 0 else min(max(a + (b-a)*y0//(y0+y1), a+1), b-1)
                y = value(m)
                if not y:
                    a = b = m
                elif y*f > 0:
                    a, y0 = m, abs(y)
                    y1, side = (y1//2 + 1 if side == 1 else y1), 1
                else:
                    b, y1 = m, abs(y)
                    y0, side = (y0//2 + 1 if side == 2 else y0), 2
            yield a, b, True
        left, f = end, value(end)
        if right < end:
            # Even roots may hide inside a derivative box. Bound the total
            # variation across its unit width by a bound on |P'|.
            slope = 0
            for c in derivative:
                slope = slope*max(abs(right), abs(end)) + abs(c)
            if not f:
                yield end, end, True
            if abs(g) <= slope:
                yield right, end, f*g < 0


def root_boxes(coeffs, low, high, scale):
    den = lcm(*(x.denominator for x in coeffs))
    poly = [int(x*den)*scale**i for i, x in enumerate(coeffs)]
    for x, y, sure in isolate_roots(poly, int(low*scale), int(high*scale)):
        yield Q(x, scale), Q(y, scale), sure


def pjgeneral_contacts(d, u, b, w, f, v, a, scale):
    l, r = u-b*b/2, w-f*f/2
    target = d + l*b - r*f + (b**3-f**3)/6
    delta, aa = r-l, a*a

    def ramps():
        if delta == target == 0 and f >= b:
            yield f-b, f-b, True
        poly = [1, 0, 4*(l+r), -4*target, -delta**2]
        for x, y, sure in root_boxes(poly, 0, 2*a, scale):
            # Even a box containing zero must allow |delta| = |p-z| (p+z).
            if not y or abs(delta) > 2*a*y:
                continue
            if not x and delta:
                yield max(Q(0), f-b), 2*y+f-b, False
                continue
            dl, dh = sorted((delta/x, delta/y)) if delta else (0, 0)
            p, P = (x+dl)/2, (y+dh)/2
            z, Z = (x-dh)/2, (y-dl)/2
            if P < b or Z < -f or p > a or z > a or (min(p, z) > 0 and l+p*p > v):
                continue
            feasible = p >= b and z >= -f and max(P, Z) <= a and (min(P, Z) <= 0 or l+P*P <= v)
            yield 2*x+f-b, 2*y+f-b, sure and feasible
        for start, stop, lower in ((l, r, -f), (r, l, b)):
            k = aa+stop-start
            poly = [1, 2*a, k+l+r, 4*a*stop, (l+r)*k-2*a*target]
            for x, y, sure in root_boxes(poly, -a, a, scale):
                # The grid contains zero so the square is monotone in this box.
                m, M = sorted((stop+x*x, stop+y*y))
                h, H = (m-start-aa)/a, (M-start-aa)/a
                if H < 0 or y < lower or (x > 0 and m > v):
                    continue
                feasible = h >= 0 and x >= lower and (y <= 0 or M <= v)
                yield 2*(a+x)+h+f-b, 2*(a+y)+H+f-b, sure and feasible
        poly = [2, 2*aa, aa*(l+r)-l*l-r*r-2*a*target]
        for x, y, sure in root_boxes(poly, -v, v, scale):
            if y >= max(l, r)+aa:
                t = 2*a+f-b
                yield t+(2*x-l-r)/a, t+(2*y-l-r)/a, sure and x >= max(l, r)+aa

    yield from ramps()

    def root(g):
        n = isqrt(g*scale*scale // 1)
        return Q(n, scale), Q(n + (n*n != g*scale*scale), scale)

    def edge(l, r, b, z):
        """Contacts whose lower switch is exactly z with no hold there: the last ramp has length 0 (z = -f), or the
        switch just reaches the limit (z = a). No box around such a root shows on which side of the edge it lies,
        so decide 2 target = (m+l)(2p+h) + (m+r) 2z exactly, where p may be a square root."""
        m = r + z*z
        g, rest, side = m-l, target - (m+r)*z, m+l
        if g < 0 or (z > 0 and m > v):
            return
        if g > aa:
            h = (g-aa)/a
            if 2*rest == side*(2*a+h):
                yield (2*(a+z)+h,)*2
            return
        for s in (1, -1):  # p = s sqrt(g)
            falls = z >= 0 or g >= z*z if s > 0 else z >= 0 and z*z >= g  # p + z >= 0
            rises = b <= 0 or g >= b*b if s > 0 else b <= 0 and g <= b*b  # p >= b
            if falls and rises and s*rest*side >= 0 and rest*rest == side*side*g:
                n, N = sorted(s*x for x in root(g))
                yield 2*(n+z), 2*(N+z)

    for ends in ((l, r, b, -f), (r, l, -f, b), (l, r, b, a), (r, l, -f, a)):
        for x, y in edge(*ends):
            yield max(Q(0), x+f-b), y+f-b, True

    def ramp(g):
        if g > aa:
            return a+g/a, a+g/a
        x, y = root(g)
        return 2*x, 2*y

    def no_cruise():
        """Whether the ramps to the speed limit and back cover the target exactly: 2 target = (v+l) x + (v+r) y,
        where x and y may be square roots. Then the cruise has length 0, which no enclosure of them can show."""
        rest, roots = 2*target, []
        for g, side in ((v-l, v+l), (v-r, v+r)):
            if g > aa:
                rest -= side*(a+g/a)
            else:
                roots.append((cmp(side, 0), 4*side*side*g))  # a sign and the square of side * 2 sqrt(g)
        # Is rest = s1 sqrt(q1) + s2 sqrt(q2)? Compare the signs, the squares, and the squares of what is left.
        roots += [(0, Q(0))] * (2-len(roots))
        (s1, q1), (s2, q2) = sorted(roots, key=lambda x: x[1], reverse=True)
        cross = rest*rest - q1 - q2
        sign = 0 if s1 == -s2 and q1 == q2 else s1 if q1 else 0
        return cmp(rest, 0) == sign and cmp(cross, 0) == (s1*s2 if q2 else 0) and cross*cross == 4*q1*q2

    x, X = ramp(v-l)
    y, Y = ramp(v-r)
    m, M = sorted(((v+l)*x, (v+l)*X))
    n, N = sorted(((v+r)*y, (v+r)*Y))
    c, C = (2*target-M-N)/(2*v), (2*target-m-n)/(2*v)
    if C >= 0:
        yield x+y+c+f-b, X+Y+C+f-b, c >= 0 or no_cruise()


def pjgeneral_within(case, time, bounds):
    """Whether |time - T*| <= T*/2^52 + eta/j. A time on the edge of the bound needs a narrower enclosure of T*
    than the first one: only there is it computed."""
    eta = ETA/case[-1]
    for width in (None, 200, 2000):
        lo, hi = bounds if width is None else pjgeneral_bounds(case, width)
        if time-lo <= lo/2**52 + eta and hi-time <= hi/2**52 + eta:
            return True
        if time-hi > hi/2**52 + eta or lo-time > lo/2**52 + eta:
            return False
    raise ValueError("duration too close to the optimality bound to decide")


def pjgeneral_side(case, way):
    """The end states read in the direction `way`, as (twice the area asked for, l, r, b, f) with l <= r."""
    d, u, b, w, f, _, _, j = case

    def oriented(l, r, b, f):
        return (r, l, -f, -b) if r < l or r == l and b < 0 else (l, r, b, f)

    l, r = u*j - b*b/2, w*j - f*f/2
    asked = way*2*(d*j*j + l*b - r*f + (b**3 - f**3)/6)
    if way < 0:
        asked += 2*(b*(2*l + b*b) - f*(2*r + f*f))
    l, r, b, f = oriented(l, r, b, f)
    if way < 0:
        l, r, b, f = oriented(-l - b*b, -r - f*f, -b, -f)
    return asked, l, r, b, f


def against_root(x, y, g):
    """The sign of x - y sqrt(g)."""
    left, right = cmp(x, 0), cmp(y, 0) if g else 0
    return left*cmp(x*x, y*y*g) if left == right else cmp(left, right)


PJGENERAL_LAST = "first", "alone", "resumed", "paused", "held", "free"  # see `pjgeneral_last`


def pjgeneral_last(case, way, kind):
    """The motion of this kind between the end states, read in the direction `way`: (what is asked of it compared with its
    displacement, whether no motion that takes a little longer gets further), or None where there is no such motion.

    A level y gives the motion up to the peak p = min(a, sqrt(r - l + y^2)), down to -y and from there to f, with -y at least
    -a. The time grows with y.
        first    the lowest level, -f: the direct motion, unless the levels start later
        alone    the direct motion where it is one ramp through 0: the levels from -f to 0 are all this motion
        paused   the last level before a pause in the feasible durations, where p = b: -sqrt(hollow)
        resumed  the first one after it: sqrt(hollow)
        held     the level where the greatest displacement of a duration turns, with p = a
        free     the same with p <= a
    """
    a = case[6]
    asked, l, r, b, f = pjgeneral_side(case, way)
    hollow = b*b - (r - l) if b > 0 else Q(-1)
    if kind in ("resumed", "paused"):
        if hollow <= 0 or (f < 0 and f*f > hollow if kind == "resumed" else f < 0 or f*f < hollow):
            return None
        side = 1 if kind == "resumed" else -1
        m = r + hollow
        return against_root(asked - 2*b*(m + l), side*2*(m + r), hollow), side < 0 or against_root(-2*m, b, hollow) > 0
    if hollow > max(Q(0), f*f):
        return None
    if kind == "alone":
        return (cmp(asked, 0), r < 0) if l == r and f >= 0 and hollow <= 0 else None
    m, g = r + f*f, r - l + f*f
    if kind == "first":
        rest = asked + 2*f*(m + r)
        if g > a*a:
            return cmp(rest, (m + l)*(a + g/a)), 2*m < f*a
        return against_root(rest, 2*(m + l), g), against_root(2*m, f, g) < 0
    if f <= 0:
        return None
    # The levels from -f up to -sqrt(end), or to 0.
    end = max(hollow, Q(0))
    if kind == "held":
        # y^2 + a y/2 + r falls through 0 at y = -a/4 - n, for n^2 as follows.
        n = a*a/16 - r
        if g <= a*a or n <= 0 or against_root(f - a/4, 1, n) < 0:
            return None
        end = max(end, a*a - (r - l))
        # y < -sqrt(end), or y <= -sqrt(end) where that is the end of the hold and the area goes on falling
        if cmp_roots(a/4, 1, n, end) <= 0:
            return None
        # 2 area = (y^2 + r + l)(a + (r-l+y^2)/a) + 2 y (y^2 + 2r) with y^2 = -a y/2 - r, and y = -a/4 - sqrt(n)
        k, c = -a/2, r - l
        # each as p + q y: (l + k y)(a + (c - r + k y)/a) + 2 y (r + k y), and y^2 = k y - r
        p, q = l*(a - l/a), l*k/a + k*(a - l/a) + 2*r
        s = k*k/a + 2*k
        p, q = p - s*r, q + s*k
        return against_root(asked - p + q*a/4, -q, n), True
    # The square X of p + y solves 3 X^2 + 4 (l + r) X + (r - l)^2 = 0, and is the lesser root.
    c, s = r - l, r + l
    n = 4*s*s - 3*c*c
    if c <= 0 or s >= 0 or n <= 0:
        return None
    # y = (sqrt(X) - c/sqrt(X))/2 is less than -sqrt(end) and at least -f, where also p <= a.
    low = min(f*f, a*a - c) if g > a*a else f*f
    if a*a <= c:
        return None
    # 4 y^2 = X - 2 c + c^2/X, and c^2/X is 3 times the greater root: 4 y^2 + 2 c = (-8 s + 2 sqrt(n))/3
    level = lambda yy: against_root(3*(4*yy + 2*c) + 8*s, 2, n)
    if level(low) < 0 or level(end) >= 0:
        return None
    # area = sqrt(X) (X + 2 s) = sqrt(X) (4 s - sqrt(n))/3 < 0
    if asked >= 0:
        return 1, True
    # asked^2/4 against X (X + 2 s)^2 = -(2 s + sqrt(n)) (4 s - sqrt(n))^2/27
    p, q = -(2*s*(16*s*s + n) - 8*s*n), -(16*s*s + n - 16*s*s)
    return -against_root(27*asked*asked/4 - p, q, n), True


def cmp_roots(x, y, n, m):
    """The sign of x + y sqrt(n) - sqrt(m), for x, y > 0."""
    return against_root(m - x*x - y*y*n, 2*x*y, n)*-1


def pjgeneral_edges(case):
    """Displacements, up to 2^-1200, of the motions of `pjgeneral_last` and of others without a first or a last ramp. Between
    two of them there can be a strip of displacements with a short motion that is far narrower than the end tolerance."""
    _, u, b, w, f, _, a, j = case

    def root(g):
        return Q(isqrt(g*4**1200 // 1), 2**1200)

    def ramp(g):  # twice the switch plus the hold, for the speed change g
        return (a + g/a,) if g > a*a else (2*root(g), -2*root(g))

    for s in (1, -1):
        l, r, x, y = s*u*j - b*b/2, s*w*j - f*f/2, s*b, s*f
        last, first = r + y*y - l, l + x*x - r
        for m, p, z in ([(r + y*y, p, -2*y) for p in (ramp(last) if last >= 0 else ())]
                        + [(l + x*x, 2*x, z) for z in (ramp(first) if first >= 0 else ())]):
            yield s*(((m+l)*p + (m+r)*z)/2 - l*x + r*y - (x**3 - y**3)/6) / j**2
    for way in (1, -1):
        asked, l, r, _, _ = pjgeneral_side(case, way)
        levels, n, k = [], a*a/16 - r, 4*(l + r)**2 - 3*(r - l)**2
        if n >= 0:
            y = -a/4 - root(n)
            levels.append((y, a + (r - l + y*y)/a))
        if k >= 0 and l + r < 0 and r > l:
            x = root((-2*(l + r) - root(k))/3)
            if x:
                levels.append(((x - (r - l)/x)/2, x + (r - l)/x))
        for y, rise in levels:
            yield case[0] + way*((r + y*y + l)*rise + 2*y*(y*y + 2*r) - asked)/2/j**2


def pjgeneral_jumps(case):
    """(way, R) where T* can jump, at a motion of `pjgeneral_last`: it covers R, up to 2^-1100, and just past R in the direction
    `way` the motions that take a little longer do not get."""
    state, tiny, seen = case[1:], Q(1, 2**1000), []
    for kind in PJGENERAL_LAST:
        for way in (1, -1):
            for e in pjgeneral_edges(case):
                if (pjgeneral_last((e + way*tiny, *state), way, kind) == (1, True)
                        and pjgeneral_last((e - way*tiny, *state), way, kind)[0] <= 0):
                    if not any(way == other and abs(e - x) <= 2*tiny for other, x in seen):
                        seen.append((way, e))
                        yield way, e
                    break


def pjgeneral_beside(case, room):
    """The pairs (e, x) of `beside_direct` for each such motion that the target of the case lies past, by at most `room`."""
    d, *state = case
    for kind in PJGENERAL_LAST:
        for way in (1, -1):
            if pjgeneral_last(case, way, kind) == (1, True):
                pair = beside_direct(d, way, lambda e: pjgeneral_last((e, *state), way, kind)[0] > 0)
                if pair and abs(pair[0] - d) <= room:
                    yield pair


def pjgeneral_nearby(case, time, fields, size=None):
    """Bounds on T*(e) for the rounded end e of a motion of `pjgeneral_last`, with which this row, which `pjgeneral_replay` accepts, is the spec's nearby answer ("a target next to a jump"). `size` is |p0| + |pf|, and |D|
    without it.

    T* jumps at such a motion where no motion that takes a little longer gets further. Then d must lie
    strictly past that displacement and within the tolerances of e, the row must arrive at e by its own speeds, and T* must
    be longer by 2^-10 for d and for the number next to e on its side."""
    d, *state = case
    probe = (1 + Q(1, 2**10)) * time

    def longer(e):
        for width in (80, 200, 2000):
            lo, hi = pjgeneral_bounds((e, *state), width)
            if lo >= probe or hi < probe:
                return lo >= probe

    require(longer(d), "duration outside the float optimality bound")
    require(any(pjgeneral_last(case, s, kind) == (1, True) for s in (1, -1) for kind in PJGENERAL_LAST),
            "duration for another target without a jump of T*")
    old = PJGENERAL_SLACK*state[4]*(time + Q(1, 2**1022)/state[6])
    pairs = list(pjgeneral_beside(case, min(old, nearby_room(d, abs(d) if size is None else size))))
    require(pairs, "each such motion ends further from the target than a rounding error")
    # Two such motions can end within a few numbers of each other: one of them has to fit.
    problems = []
    for e, short in sorted(set(pairs), key=lambda pair: abs(pjgeneral_end(case, fields) - pair[0])):
        try:
            require(longer(short), "the least time hardly jumps at the short motion")
            require(abs(pjgeneral_end(case, fields) - e) <= pjgeneral_pace(case, fields, time)[1],
                    "profile misses the end of the short motion for its size")
            bounds = pjgeneral_bounds((e, *state))
            require(bounds[0] <= T_HI and pjgeneral_within((e, *state), time, bounds),
                    "duration outside the float optimality bound of the short motion's end")
            return bounds
        except ValueError as problem:
            problems.append(problem)
    raise problems[0]


def pjgeneral_bounds(case, width=80):
    """Rational bounds on T*, at most T*/2^width + 2^-max(1100, width) apart, from the least real contact of either envelope."""
    d, u, b, w, f, v, a, j = case
    if d == 0 and u == w and b == f:
        return Q(0), Q(0)
    # Make the polynomial search endpoints exact grid points.
    for bits in (100, 240, 1200, 2400, 4800):
        scale = max(1 << bits, (v*j).denominator, a.denominator)
        candidates = [row for s in (1, -1) for row in pjgeneral_contacts(
            s*d*j*j, s*u*j, s*b, s*w*j, s*f, v*j, a, scale)]
        lo = max(Q(0), min(x for x, _, _ in candidates))
        hi = min((y for _, y, sure in candidates if sure), default=None)
        if hi is not None and 0 <= hi-lo <= hi / 2**width + Q(1, 2**max(1100, width)):
            return lo/j, hi/j
    raise ValueError("unresolved contact at the root isolation precision limit")


# Time-synchronized many axes (docs/math.md, chapter 6).

SYNC_KNOWN_AXIS = (0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0)  # D v0 a0 vf af V A J
SYNC_BLOCKED_AXIS = SYNC_KNOWN_AXIS
SYNC_REST_AXIS = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)


def axis_t_star(axis):
    return pjgeneral_t_star(*axis)


def _upper_scaled(t, v0, a0, vf, af, v, a):
    """Greatest displacement in jerk-1 units, or None if no velocity profile."""
    if t < abs(af - a0):
        return None
    left, right = v0 - a0 * a0 / 2, vf - af * af / 2

    def phases(b):
        p = min(a, (a0 + b) / 2)
        z = min(a, (t - b - af) / 2)
        return p, z, b + a0 - 2 * p, t - b - af - 2 * z

    def gap(b):
        p, z, h, k = phases(b)
        return (left + p * p + p * h) - (right + z * z + z * k)

    lo, hi = a0, t + af
    tol = 1e-9 * (1 + abs(left) + abs(right))
    if gap(lo) > tol or gap(hi) < -tol:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
    p, z, h, k = phases((lo + hi) / 2)
    m = left + p * p + p * h
    cruise = 0.0
    if not (p <= 0 or z <= 0 or m <= v):
        def shortened(base, peak):
            d = v - base
            if d <= peak * peak:
                return math.sqrt(max(d, 0.0)), 0.0
            return a, (d - a * a) / a

        p, h = shortened(left, p)
        z, k = shortened(right, z)
        cruise = t - (2 * (p + z) + h + k + af - a0)
        if cruise < -1e-7 * (1 + t):
            return None
        cruise, m = max(cruise, 0.0), v
    offset = lambda base, acc: base * acc + acc ** 3 / 6  # noqa: E731
    return ((m + left) * (2 * p + h) + (m + right) * (2 * z + k)) / 2 \
        + m * cruise - offset(left, a0) + offset(right, af)


def sync_displacement_bounds(t, axis):
    """(L(T), U(T)) of PositionJerkGeneral1D's exists_motion_iff, or None."""
    d, v0, a0, vf, af, v, a, j = axis
    ts = t * j
    upper = _upper_scaled(ts, v0 * j, a0, vf * j, af, v * j, a)
    if upper is None:
        return None
    reflected = _upper_scaled(ts, -v0 * j, -a0, -vf * j, -af, v * j, a)
    if reflected is None:
        return None
    return -reflected / (j * j), upper / (j * j)


def sync_feasible(t, axis):
    bounds = sync_displacement_bounds(t, axis)
    if bounds is None:
        return False
    tol = 1e-9 * (1 + abs(axis[0]) + axis[5] * t)
    return bounds[0] - tol <= axis[0] <= bounds[1] + tol


def contact_times(axis):
    """All envelope-contact times of an axis, in seconds (both envelopes)."""
    d, v0, a0, vf, af, v, a, j = map(Decimal, axis)
    times = set()
    for sign in (1, -1):
        for t in upper_times(sign * d * j * j, sign * v0 * j, sign * a0,
                             sign * vf * j, sign * af, v * j, a):
            if t >= 0:
                times.add(float(t / j))
    return sorted(times)


def t_sync(axes):
    """(T_sync, max_i T*_i): the least duration feasible for every axis."""
    stars = [float(axis_t_star(axis)) for axis in axes]
    t_max = max(stars)
    candidates = {t_max, *stars}
    for axis in axes:
        candidates.update(t for t in contact_times(axis)
                          if t >= t_max - 1e-9 * max(1.0, t_max))
    for t in sorted(candidates):
        if all(sync_feasible(t, axis) for axis in axes):
            return t, t_max
    raise ValueError("no common feasible duration found among contact times")


# Braking envelope optimum (docs/math.md, chapter 5) and stop-time check.

def stop_optimum(v0, a0, a_max, jerk):
    """Evaluate the optimal acceleration envelope directly, at Decimal precision."""
    v, a, limit, j = map(Decimal, (v0, a0, a_max, jerk))
    if -v > a * abs(a) / (2 * j):
        v, a = -v, -a
    area = v + a * a / (2 * j)
    if area >= limit * limit / j:
        return (a + 2 * limit) / j + (area - limit * limit / j) / limit
    peak = (j * area).sqrt()
    return (a + 2 * peak) / j


def integral_pl(lines, T, op):
    """Exact integral of op(l_i(s)) for lines l_i(s) = p + q s, op = min or max."""
    pts = {0.0, T}
    for i in range(len(lines)):
        for k in range(i + 1, len(lines)):
            (p1, q1), (p2, q2) = lines[i], lines[k]
            if q1 != q2:
                s = (p2 - p1) / (q1 - q2)
                if 0 < s < T:
                    pts.add(s)
    pts = sorted(pts)
    f = lambda s: op(p + q * s for p, q in lines)  # noqa: E731
    return sum((b - a) * (f(a) + f(b)) / 2 for a, b in zip(pts, pts[1:]))


def stop_feasible(T, v0, a0, A, j):
    if T < abs(a0) / j:
        return False
    G = integral_pl([(A, 0.0), (a0, j), (j * T, -j)], T, min)
    H = integral_pl([(-A, 0.0), (a0, -j), (-j * T, j)], T, max)
    tol = 1e-12 * (abs(v0) + abs(a0) * T + A * T)
    return H - tol <= -v0 <= G + tol


def stop_t_opt(v0, a0, A, j, T_hi):
    lo = abs(a0) / j
    if stop_feasible(lo, v0, a0, A, j):
        return lo
    grid = [lo + (T_hi * 1.000001 - lo) * k / 4000 for k in range(4001)]
    prev = lo
    for T in grid[1:]:
        if stop_feasible(T, v0, a0, A, j):
            hi = T
            break
        prev = T
    else:
        return None
    lo = prev
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        lo, hi = (lo, mid) if stop_feasible(mid, v0, a0, A, j) else (mid, hi)
    return hi
