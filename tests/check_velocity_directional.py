"""Cases and a checker for velocity control with acceleration limits per direction
(spec/velocity-state-1dof.md, "Limits per direction"; `fastest_directional` of rattle/velocity_state).

    python tests/check_velocity_directional.py cases [N [SEED]] > build/vdir.txt
    python tests/check_velocity_directional.py check CASES RESULTS
    python tests/check_velocity_directional.py one CASES > build/vdir_one.txt
                                    the cases with a_min = -a_max, as `vstate` rows with the one limit
    python tests/check_velocity_directional.py same CASES RESULTS ONE_RESULTS
                                    their answers are the same text, field for field
    python tests/check_velocity_directional.py before > build/vdir_before.txt
                                    rows for one limit that no random number and no library function goes into
    python tests/check_velocity_directional.py unchanged CASES RESULTS
                                    their answers are, byte for byte, those of the program before it had two limits
    python tests/check_velocity_directional.py ruckig CASES > build/vdir_moves.txt
                                    the moderate valid cases, for oracle/ruckig
    python tests/check_velocity_directional.py against CASES RESULTS RUCKIG
    python tests/check_velocity_directional.py selftest
                                    wrong rows that `check` must refuse, and right ones that it must accept

The protective stop under limits per direction (the same spec; `stop_directional`):

    python tests/check_velocity_directional.py stops [N [SEED]] > build/sdir.txt
    python tests/check_velocity_directional.py moves CASES > build/sdir_moves.txt
                                    the valid starts as `vdir` rows to rest, for the same program and for `ruckig`
    python tests/check_velocity_directional.py checkstops CASES RESULTS MOVE_RESULTS
    python tests/check_velocity_directional.py brakes CASES > build/sdir_brake.txt
                                    the stops with equal limits as rows of rattle/brake
    python tests/check_velocity_directional.py samestops CASES RESULTS BRAKE_RESULTS
                                    brake accepts the same starts, and takes the same time up to rounding

Every number is read as the binary64 value it prints, and everything is decided in fractions:

- a stop is checked as the change of velocity to rest, and its velocity, whose extremes are taken exactly in every phase,
  keeps `[v_min, v_max]` with no allowance. A start is refused exactly if it is outside the limits, or if the velocity
  that is left once the acceleration is gone at full jerk is;
- the row is driven phase by phase; the limit of the direction of its first ramp is kept with no allowance, and
  the other limit with 2^-51 of itself;
- every word of the answer is the one that the contract names (`PinnedIn`, `Shortened`): the phase times of the
  exact motion, rounded down, each fixed by two exact comparisons, and the last one shortened to the greatest word
  that keeps its limit where the rounded one would not;
- the duration is the least one up to its rounding, by the exact sign of `t - T*` (`compare_time`), or the row is the
  spec's answer next to a jump of the least time (`check_least` of common.py). The rounding is 2^-52 of the
  duration, and 2^-51 for a row with a shortened last ramp only;
- a brute-force search finds no shorter motion: `possible` decides exactly whether a motion of a given duration exists,
  from the areas under the two envelopes and from nothing of the closed form, and is asked at many durations below
  the row's (`search`).
"""
import hashlib
import math
import random
import struct
import sys
from fractions import Fraction as Q

from cases import velocity_state_edge_cases
from common import (ETA, INVALID, TOO_LONG, beside_direct, check_least, cmp, nearby_room, ramp_side, require,
                    rounded_down_tolerances, rows)

KIND = "vdir"
ERRORS = (INVALID, TOO_LONG)
L_LO, L_HI = Q(1e-6), Q(10**9)
T_HI = Q(7000)
EPS = Q(1, 2**52)
TOP = 4805340802404319232       # the word of 2^44, above every phase time
GRID = 64                       # durations below the row's at which `search` looks for a motion
NEARBY = []                     # the ids of the rows that `check_line` took as answers next to a jump
KINDS = ("exact", "shortened", "nearby", INVALID, TOO_LONG)
# sha256 of the answers of velocity_state_cli, built from commit dc4c45de (one limit only), to the rows of `before`.
BEFORE = "427b8f8e57fea7ecbb60723207586a4b21f2b125ecfa1c002e0b756aab538976"


# --- the spec ------------------------------------------------------------------------------------------

def valid(case):
    """Finite numbers, a_min negative, the three limits in their range, both accelerations within [a_min, a_max]."""
    if len(case) != 7 or not all(math.isfinite(x) for x in case):
        return False
    _, a0, _, af, lo, hi, j = map(Q, case)
    if math.copysign(1.0, case[4]) > 0 or not all(L_LO <= x < L_HI for x in (-lo, hi, j)):
        return False
    return lo <= a0 <= hi and lo <= af <= hi


def compare_time(t, dv, a0, af, lo, hi, j):
    """The sign of t - T*, exactly: the closed form of the spec, with the limit of the direction of the first ramp."""
    side = cmp(2*j*dv, (a0 + af)*abs(af - a0))
    if not side:
        return cmp(j*t, abs(af - a0))
    limit = hi if side > 0 else -lo
    q = side*j*dv + (a0*a0 + af*af)/2
    twice_peak = j*t + side*(a0 + af)
    if q > limit*limit:
        return cmp(limit*twice_peak, q + limit*limit)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def most(t, a0, af, hi, j):
    """The area under min(hi, a0 + j s, af + j (t - s)) over [0, t]: the greatest change of velocity in the time t."""
    peak = (a0 + af + j*t)/2
    if peak <= hi:
        return (2*peak*peak - a0*a0 - af*af)/(2*j)
    return hi*t - ((hi - a0)**2 + (hi - af)**2)/(2*j)


def possible(t, dv, a0, af, lo, hi, j):
    """Whether a motion of the duration t exists, exactly: t is long enough for the direct ramp, and dv lies between
    the areas under the lower and the upper envelope (Ramp.model_possible)."""
    if j*t < abs(af - a0):
        return False
    return -most(t, -a0, -af, -lo, j) <= dv <= most(t, a0, af, hi, j)


def exists(low, high, dv, a0, af, lo, hi, j):
    """Whether a motion exists at some duration in [low, high], exactly. Both areas are convex in t (the slope of `most`
    is min(hi, peak), which grows with t), so each of the two conditions fails on one interval only. If neither end has
    a motion, one condition holds at the lower end and the other at the upper one, and halving decides: where both fail
    in the middle, each fails up to its own end; where both hold, there is the motion."""
    low = max(low, abs(af - a0)/j)
    if low > high:
        return False
    above = lambda t: dv <= most(t, a0, af, hi, j)
    below = lambda t: -most(t, -a0, -af, -lo, j) <= dv
    ends = ((above(low), below(low)), (above(high), below(high)))
    if all(ends[0]) or all(ends[1]):
        return True
    if ends[0] == ends[1] or not any(ends[0]) or not any(ends[1]):
        return False
    first = above if ends[0][0] else below      # holds at the lower end, fails at the upper one
    second = below if ends[0][0] else above
    for _ in range(400):
        middle = (low + high)/2
        one, other = first(middle), second(middle)
        if one and other:
            return True
        if not one and not other:
            return False
        low, high = (middle, high) if one else (low, middle)
    raise ValueError("undecided whether a motion of the row's duration exists")


def search(low, high, dv, a0, af, lo, hi, j, grid=GRID):
    """A brute-force search for a motion that is shorter than the row allows. T* is claimed to lie in [low, high]: then
    a motion exists at a duration in it, and none at any duration below it. The durations asked are spread evenly and
    towards both ends of [T_min, low)."""
    at = lambda t: possible(t, dv, a0, af, lo, hi, j)
    require(exists(low, high, dv, a0, af, lo, hi, j), "no motion of the row's duration exists")
    first = abs(af - a0)/j
    if low <= first:
        return
    span = low - first
    asked = [first + span*Q(i, grid) for i in range(grid)]
    asked += [first + span/2**i for i in range(1, grid)] + [low - span/2**i for i in range(1, grid)]
    for t in asked:
        require(not at(t), f"a motion of the shorter duration {float(t)!r} exists")


def word(x):
    return struct.unpack("<q", struct.pack("<d", float(x)))[0]


def number(n):
    return Q(struct.unpack("<d", struct.pack("<q", n))[0])


def bracket(x, y, q, root, r):
    """`Bracket x y q root 0 top` of rattle/ramps/specs for the word of r: x + y t reaches q (its square does, for a
    root) between r and the next binary64 number."""
    def low(v):
        return (v < 0 or v*v <= q) if root else v <= q

    def high(v):
        return (v >= 0 and v*v > q) if root else v > q

    n = word(r)
    require(0 <= n < TOP, "a phase time is no word below 2^44")
    require(n == 0 or low(x + y*number(n)), "a phase time is above the exact one")
    require(n + 1 == TOP or high(x + y*number(n + 1)), "a phase time is not the exact one rounded down")


def rounded_down(x, y, q, root):
    """The greatest word below 2^44 at which x + y t has not passed q (its square has not, for a root), or 0: the
    exact time rounded down. Found by halving the words, with the same comparison as `bracket` and no formula."""
    low, high = 0, TOP
    while high - low > 1:
        middle = (low + high)//2
        v = x + y*number(middle)
        if (v < 0 or v*v <= q) if root else v <= q:
            low = middle
        else:
            high = middle
    return low


def last(c, j, x, root, r, room, smaller):
    """`Shortened` of the contract, for the word of r. Seen in the direction of the first ramp the last one falls by
    j r, and may fall by at most `room`: to the limit of the other direction and 2^-51 of that limit further. The word
    is the exact time rounded down if that keeps this; else the greatest word that does, which can only be where that
    limit is the smaller of the two. Returns whether it is a shortened one."""
    k = word(r)
    require(0 <= k < TOP, "a phase time is no word below 2^44")
    require(j*number(k) <= room, "the last ramp ends past the limit of its side by more than 2^-51 of that limit")
    q = rounded_down(c, j, x, root)
    bracket(c, j, x, root, float(number(q)))
    if k == q:
        return False
    require(k < q, "a phase time is above the exact one")
    require(room < j*number(q), "a phase time is not the exact one rounded down")
    require(smaller, "the last ramp is shortened where the limit at its end is not the smaller one")
    require(room < j*number(k + 1), "the last ramp is shortened by more than its limit asks")
    return True


def picked(b, c, a, j, m, q, p, floor):
    """`Picked` of rattle/ramps/specs: the three words for one direction, with the limit a of that direction, and
    `Shortened` for the third, with the limit `floor` of the other direction. Returns whether it is shortened."""
    s = T_HI*j

    def ramps(x, root):
        bracket(b, j, x, root, p[0])
        return last(c, j, x, root, p[2], b + j*Q(p[0]) + floor + floor/2**51, floor < a)

    if q <= m*m:
        require(m + m - b - c <= s, "longer than 7000 s")
        short = ramps(m, False)
        require(p[1] == 0, "a hold on a direct ramp")
    elif q <= a*a:
        w = s + b + c
        require(w >= 0 and 4*q <= w*w, "longer than 7000 s")
        short = ramps(q, True)
        require(p[1] == 0, "a hold below the limit")
    else:
        require(a*a - a*(b + c) + q <= s*a, "longer than 7000 s")
        short = ramps(a, False)
        bracket(Q(0), j*a, q - a*a, False, p[1])
    return short


def pinned(d, a0, af, lo, hi, j, phases, down):
    """`PinnedIn` and `Shortened`: the direction, and the words for it with the limit of that direction. Returns whether
    the last ramp is a shortened one."""
    m = max(a0, af)
    half, w = (a0*a0 + af*af)/2, j*d
    if m*m <= half + w:
        require(not down, "the first ramp goes the wrong way")
        return picked(a0, af, hi, j, m, half + w, phases, -lo)
    require(down, "the first ramp goes the wrong way")
    return picked(-a0, -af, -lo, j, max(-a0, -af), half - w, phases, hi)


# --- one row -------------------------------------------------------------------------------------------

def replay(case, fields):
    """Drives the three phases in fractions and in binary64 as the text program does. Returns the duration, the end
    velocity and acceleration, and the binary64 end."""
    v0, a0, _, _, lo, hi, j = map(Q, case)
    d1, d2, d3, k = fields[:4]
    t, v, a = Q(0), v0, a0
    float_v, float_a = case[0], case[1]
    for fd, fj in ((d1, k), (d2, 0.0), (d3, -k)):
        d, u = Q(fd), Q(fj)
        require(math.isfinite(fd) and d >= 0, "negative phase duration")
        nxt = a + u*d
        # Each limit with 2^-51 of itself, not of the larger one.
        require(lo + lo/2**51 <= nxt <= hi + hi/2**51, "acceleration over limit")
        v, a, t = v + (a + nxt)*d/2, nxt, t + d
        float_next = float_a + fj*fd
        float_v, float_a = float_v + (float_a + float_next)*(fd*0.5), float_next
    return t, v, a, (float_v, float_a)


def check_line(name, case, words, grid=GRID):
    """Raises ValueError unless the row is what the spec asks for this case. Returns "exact", "shortened" (exact, with a
    shortened last ramp), "nearby" or None."""
    require(len(words) == 7, "expected seven fields")
    status = words[0]
    fields = tuple(map(float, words[1:]))
    if not valid(case):
        require(status == INVALID and not any(fields), f"expected {INVALID}")
        return None
    v0, a0, vf, af, lo, hi, j = map(Q, case)
    dv = vf - v0
    too_long = compare_time(T_HI, dv, a0, af, lo, hi, j) < 0
    if status != "ok":
        require(too_long and status == TOO_LONG and not any(fields), "a valid case of at most 7000 s was refused")
        return None
    d1, d2, d3, k = fields[:4]
    require(abs(Q(k)) == j, "not at full jerk")
    t, v, a, reported = replay(case, fields)
    require(t <= T_HI, "duration over limit")
    require(dv != 0 or a0 != af or t == 0, "invalid stationary profile")
    # The limit of the direction of the first ramp, with no allowance.
    peak = a0 + Q(k)*Q(d1)
    require(peak <= hi if k > 0 else lo <= peak, "the first ramp ends past the limit of its direction")
    wide = max(-lo, hi)
    a_tol, v_tol = wide/2**51, 4*wide*t/2**52 + 8*ETA*max(1, wide)
    require(abs(v - vf) <= v_tol and abs(a - af) <= a_tol, "profile misses its target")
    require(fields[4:] == reported, "incorrect reported endpoint")
    compare = lambda probe, e: compare_time(probe, e, a0, af, lo, hi, j)
    side = lambda e: ramp_side(e, a0, af, j)

    def least(short):
        """The duration rule. A shortened last ramp lies below the exact time by its own rounding and by that of the
        first ramp, so the duration is accurate to 2^-51 of itself."""
        more = Q(d1)/2**52 + ETA if short else 0
        own_a, own_v = rounded_down_tolerances(a0, Q(k), (d1, d2, d3), more)
        require(abs(a - af) <= own_a, "profile misses its target for its size")
        return check_least(t, dv, v_tol, abs(v0) + abs(vf), (a0, af), (v - v0 - own_v, v - v0 + own_v),
                           compare, side, 3*ETA, 2*EPS if short else EPS)

    # Only where the limit at the end of the last ramp is the smaller one can that ramp be a shortened one. Whether it
    # is one is known after the words are checked, and they are checked for the target that the duration rule names.
    may = (-lo < hi) if k > 0 else (hi < -lo)
    what = least(may)
    solved = dv
    if what == "nearby":
        way = cmp(a0, 0)
        solved = beside_direct(dv, -way, lambda e: side(e) == -way)[0]
    short = pinned(solved, a0, af, lo, hi, j, (d1, d2, d3), k < 0)
    if may and not short:
        require(least(False) == what, "the duration is only as accurate as that of a shortened last ramp")
    if what == "nearby":
        NEARBY.append(name)
    eps = 2*EPS if short else EPS
    search((t - 3*ETA)/(1 + eps), (t + 3*ETA)/(1 - eps), solved, a0, af, lo, hi, j, grid)
    return "shortened" if short and what == "exact" else what


# --- cases ---------------------------------------------------------------------------------------------

def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def edge_cases():
    out = []
    add = lambda name, *case: out.append((name, tuple(float(x) for x in case)))
    # One limit in both directions, and the same move with one side lowered.
    for lo, hi in ((-2.0, 2.0), (-0.5, 2.0), (-2.0, 0.5), (-1e-3, 2.0), (-2.0, 1e-3)):
        for dv in (0.0, 0.01, -0.01, 0.3, -0.3, 5.0, -5.0, 400.0, -400.0):
            add("rest", 1.25, 0.0, 1.25 + dv, 0.0, lo, hi, 4.0)
        for a0 in (lo, lo/2, 0.0, hi/2, hi):
            for af in (lo, lo/3, 0.0, hi/3, hi):
                for dv in (-6.0, -0.02, 0.0, 0.02, 6.0):
                    add("ends", 0.5, a0, 0.5 + dv, af, lo, hi, 4.0)
    # Each side at the point where its hold begins: q = limit^2.
    for lo, hi, j in ((-1.0, 3.0, 2.0), (-3.0, 1.0, 2.0), (-0.25, 8.0, 50.0)):
        for a0, af in ((0.0, 0.0), (0.2, -0.1), (-0.2, 0.2), (lo, hi), (hi, lo)):
            half = (a0*a0 + af*af)/2
            for limit, way in ((hi, 1.0), (-lo, -1.0)):
                for scale in (1 - 1e-9, 1.0, 1 + 1e-9):
                    add("hold_begins", 0.0, a0, way*(limit*limit - half)/j*scale, af, lo, hi, j)
    # The whole range in one ramp, and its rounding.
    for lo, hi in ((-1.0, 3.0), (-3e8, 7.0), (-7.0, 3e8), (-9.9e8, 9.9e8)):
        for a0, af in ((lo, hi), (hi, lo)):
            direct = (a0 + af)*abs(af - a0)/2
            for off in (0.0, 1.0, -1.0, 1e-9, -1e-9):
                add("across", 0.0, a0, direct + off, af, lo, hi, 1.0)
    # Next to a jump of the least time: both ends on one side of 0. The detour uses the limit of the other direction.
    for lo, hi in ((-10.0, 10.0), (-0.5, 10.0), (-10.0, 0.5), (-1e-3, 3.0), (-3.0, 1e-3)):
        for a0, af in ((0.4, 0.4), (0.1, 0.2), (0.45, 0.3), (-0.4, -0.4), (-0.1, -0.2), (-0.45, -0.3)):
            if not (lo <= a0 <= hi and lo <= af <= hi):
                continue
            direct = (a0 + af)*abs(af - a0)/2
            for off in (0.0, 1e-3, -1e-3, 1e-9, -1e-9, 5e-17, -5e-17):
                add("jump", 0.0, a0, direct + off, af, lo, hi, 1.0)
            add("jump_rounded", 1.0, a0, 1.0 + direct, af, lo, hi, 1.0)
            add("jump_rounded", -3.0, a0, -3.0 + direct, af, lo, hi, 1.0)
    add("jump_spec", 1.0, 0.1, 1.015, 0.2, -100.0, 100.0, 1.0)
    add("jump_spec", 1.0, 0.1, 1.015, 0.2, -0.25, 100.0, 1.0)
    add("jump_spec", -1.0, -0.1, -1.015, -0.2, -100.0, 0.25, 1.0)
    # Small moves under huge limits, where an allowance relative to a limit is larger than the move.
    for lo, hi in ((-5e8, 5e8), (-1e-6, 5e8), (-5e8, 1e-6), (-9.99e8, 3.0)):
        for dv in (1e-14, -1e-14, 1e-300, -1e-300, 5e-324, -5e-324):
            add("small", 0.0, 0.0, dv, 0.0, lo, hi, 1.0)
            add("small", 2.0**31, 0.0, 2.0**31 + (2.0**-21 if dv > 0 else -2.0**-21), 0.0, lo, hi, 9e8)
        add("small_state", 0.0, 1e-100 if hi > 1e-100 else 0.0, 1e-250, 0.0, lo, hi, 3.0)
    # Too long, on one side only.
    add("too_long", 0.0, 0.0, 7.1, 0.0, -1.0, 1e-3, 1.0)
    add("long_enough", 0.0, 0.0, -7.1, 0.0, -1.0, 1e-3, 1.0)
    add("too_long", 0.0, 0.0, -7.1, 0.0, -1e-3, 1.0, 1.0)
    add("long_enough", 0.0, 0.0, 7.1, 0.0, -1e-3, 1.0, 1.0)
    add("at_the_cap", 0.0, 0.0, 6999.0, 0.0, -1.0, 1.0, 1.0)
    add("too_long", 0.0, 0.0, 1e300, 0.0, -1.0, 1.0, 1.0)
    # Invalid: the sign and the range of a_min, and an end outside the limits.
    for lo in (0.0, -0.0, 1.0, -9.9e-7, -1e9, -1.1e9, float("-inf"), float("nan"), -5e-324):
        add("bad_lower", 0.0, 0.0, 1.0, 0.0, lo, 2.0, 1.0)
    for hi in (0.0, -1.0, 9.9e-7, 1e9, float("inf"), float("nan")):
        add("bad_upper", 0.0, 0.0, 1.0, 0.0, -2.0, hi, 1.0)
    for j in (0.0, -1.0, 9.9e-7, 1e9, float("inf"), float("nan")):
        add("bad_jerk", 0.0, 0.0, 1.0, 0.0, -2.0, 2.0, j)
    add("lowest_limits", 0.0, 0.0, 1e-9, 0.0, -1e-6, 1e-6, 1e-6)
    add("highest_limits", 0.0, 0.0, 1e3, 0.0, -math.nextafter(1e9, 0), math.nextafter(1e9, 0), math.nextafter(1e9, 0))
    for a0, af in ((-0.6, 0.0), (0.0, -0.6), (2.1, 0.0), (0.0, 2.1), (math.nextafter(2.0, 3), 0.0),
                   (math.nextafter(-0.5, -1), 0.0), (float("nan"), 0.0), (0.0, float("inf"))):
        add("end_outside", 0.0, a0, 1.0, af, -0.5, 2.0, 1.0)
    for v0, vf in ((float("nan"), 0.0), (0.0, float("-inf"))):
        add("bad_velocity", v0, 0.0, vf, 0.0, -0.5, 2.0, 1.0)
    # The target at the smaller limit, 15 orders below the other. Rounded down, the last ramp would end 11 % and 22 % past
    # a_min, by the rounding of the first ramp: it is shortened (the spec: "The last ramp is shortened").
    add("end_at_the_smaller_limit", 0.0, 1e-10, 2e9, -1e-6, -1e-6, 999999999.0, 999999998.0)
    add("end_at_the_smaller_limit", 0.0, 1.1142280254006211e-7, 2000013101.171638, -1e-6, -1e-6, 999999999.9999999, 999986899.0)
    # The same the other way round, with a hold, from the larger limit, and to the next numbers inside the smaller one.
    add("end_at_the_smaller_limit", 0.0, -1e-10, -2e9, 1e-6, -999999999.0, 1e-6, 999999998.0)
    add("end_at_the_smaller_limit", 3.0, 0.0, 3.0 + 3e9, -1e-6, -1e-6, 999999999.0, 999999998.0)
    add("end_at_the_smaller_limit", 0.0, 999999999.0, 1.1e9, -1e-6, -1e-6, 999999999.0, 999999998.0)
    add("end_at_the_smaller_limit", 0.0, 0.0, 70.0, -1e-3, -1e-3, 700.0, 7000.0)
    add("end_at_the_smaller_limit", 0.0, 0.3, 1e5, -0.001953125, -0.001953125, 1e5, 123456.7)
    for steps in (1, 2, 3, 1000):
        af = -1e-6
        for _ in range(steps):
            af = math.nextafter(af, 0.0)
        add("end_near_the_smaller_limit", 0.0, 1e-10, 2e9, af, -1e-6, 999999999.0, 999999998.0)
    return [(f"{name}_{i}", case) for i, (name, case) in enumerate(out)]


def random_case(rng):
    kind = rng.choice(("moderate", "moderate", "one_limit", "wide", "lopsided"))
    if kind == "wide":
        lo, hi, j = (-log_uniform(rng, 1e-6, 9e8), log_uniform(rng, 1e-6, 9e8), log_uniform(rng, 1e-6, 9e8))
    elif kind == "lopsided":
        hi = log_uniform(rng, 0.1, 100.0)
        lo = -hi*log_uniform(rng, 1e-4, 1.0)
        if rng.random() < 0.5:
            lo, hi = -hi, -lo
        j = log_uniform(rng, 1.0, 1e4)
    else:
        lo, hi, j = -log_uniform(rng, 0.1, 100.0), log_uniform(rng, 0.1, 100.0), log_uniform(rng, 1.0, 1e4)
    if kind == "one_limit":
        lo = -hi
    pick = lambda: rng.choice((lo, hi, 0.0, rng.uniform(lo, hi), rng.uniform(lo, hi), rng.uniform(lo, hi)))
    a0, af = pick(), pick()
    # The change that brings the acceleration to a limit, as the scale of the move.
    scale = max(-lo, hi)**2/j
    dv = rng.choice((rng.uniform(-50.0, 50.0), rng.uniform(-3, 3)*scale, rng.uniform(-3, 3)*min(-lo, hi)**2/j))
    v0 = rng.choice((0.0, rng.uniform(-50.0, 50.0)))
    return kind, (v0, a0, v0 + dv, af, lo, hi, j)


def far_apart_case(rng):
    """Limits many orders apart with the target at the smaller one, or next to it, after a ramp towards the larger one:
    where the last ramp, rounded down, would end past the smaller limit by more than 2^-51 of it."""
    small, large = log_uniform(rng, 1e-6, 1e-2), log_uniform(rng, 1e2, 9e8)
    j = min(9e8, max(1e-6, large/log_uniform(rng, 1e-2, 1e2)))
    way = rng.choice((1.0, -1.0))                   # the direction of the first ramp
    lo, hi = (-small, large) if way > 0 else (-large, small)
    near = -way*small
    af = rng.choice((near, near, near, math.nextafter(near, 0.0), near*(1 - rng.random()*1e-12), near/2))
    a0 = rng.choice((0.0, near, way*large, way*large*rng.random(), way*small*rng.random(), -way*small*rng.random()))
    peak = way*large*rng.choice((1.0, 1.0, rng.random(), rng.random()**4))
    reach = (2*peak*peak - a0*a0 - af*af)/(2*j) if abs(peak) >= abs(a0) else (a0 + af)*abs(af - a0)/(2*j)
    dv = reach + way*rng.choice((0.0, 0.0, rng.random()*abs(reach), large*rng.random()*5.0))
    v0 = rng.choice((0.0, rng.uniform(-50.0, 50.0)))
    return v0, a0, v0 + dv, af, lo, hi, j


def cases(count=4000, seed=20261225):
    """The edge cases, `count` random cases, and an eighth as many with the limits far apart. Those come from a stream
    of their own, so the cases before them do not depend on them."""
    rng = random.Random(seed)
    out = edge_cases()
    for i in range(count):
        kind, case = random_case(rng)
        out.append((f"{kind}_{i}", case))
    rng = random.Random(seed + 1)
    for i in range(count//8):
        out.append((f"far_apart_{i}", far_apart_case(rng)))
    return out


def to_text(case):
    return " ".join(repr(float(x)) for x in case)


def read_cases(path, kind=KIND):
    out = {}
    for _, words in rows(path, skip_input_comments=True):
        require(len(words) == 9 and words[1] == kind, f"not a {kind} case: {' '.join(words)}")
        require(words[0] not in out, f"duplicate case {words[0]}")
        out[words[0]] = tuple(map(float, words[2:]))
    require(out, f"no cases in {path}")
    return out


def read_results(path, expected, width=None):
    out = {}
    for _, words in rows(path):
        require(words[0] in expected, f"unknown result {words[0]}")
        require(words[0] not in out, f"duplicate result {words[0]}")
        require(width is None or len(words) == width, f"expected {width} fields: {' '.join(words)}")
        out[words[0]] = words[1:]
    missing = [name for name in expected if name not in out]
    require(not missing, f"{len(missing)} cases without a result, first {missing[:3]}")
    return out


def check(case_path, result_path, grid=GRID, kinds=()):
    """Checks every row. Fails also if a kind of `kinds` has no row: a file meant to cover the answers next to a jump
    must have some, or a solver that never gives them would pass."""
    try:
        todo = read_cases(case_path)
        results = read_results(result_path, todo)
    except ValueError as error:
        print(f"FAIL {error}")
        return 1
    del NEARBY[:]
    failures, count = 0, {"exact": 0, "shortened": 0, "nearby": 0, INVALID: 0, TOO_LONG: 0}
    for name, case in todo.items():
        try:
            what = check_line(name, case, results[name], grid)
            count[what or results[name][0]] += 1
        except ValueError as error:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name} {to_text(case)}: {error}")
    for kind in kinds:
        if not count[kind]:
            failures += 1
            print(f"FAIL no row of the kind '{kind}' was checked")
    print(f"{len(todo)} cases: {count['exact']} rows exact, {count['shortened']} more with a shortened last ramp, "
          f"{count['nearby']} next to a jump, {count[INVALID]} invalid, {count[TOO_LONG]} too long, {failures} failures")
    return 1 if failures else 0


# --- the same answers with one limit ---------------------------------------------------------------------

def one_limit(case):
    return case[4] == -case[5]


def one_rows(case_path):
    """The cases with a_min = -a_max as rows of the program for one limit."""
    out = []
    for name, case in read_cases(case_path).items():
        if one_limit(case):
            v0, a0, vf, af, _, hi, j = case
            out.append(f"{name} vstate {to_text((v0, a0, vf, af, hi, j))}")
    return out


def same(case_path, result_path, one_path):
    """With a_min = -a_max the answer is that for the one limit, as text: every field has the same digits."""
    try:
        todo = {name: case for name, case in read_cases(case_path).items() if one_limit(case)}
        require(todo, "no case with a_min = -a_max")
        results = read_results(result_path, read_cases(case_path))
        ones = read_results(one_path, todo)
    except ValueError as error:
        print(f"FAIL {error}")
        return 1
    failures = answers = 0
    for name in todo:
        answers += ones[name][0] == "ok"
        if results[name] != ones[name]:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name}: {' '.join(results[name])} here, {' '.join(ones[name])} with one limit")
    print(f"{len(todo)} cases with a_min = -a_max, {answers} with a profile: {failures} differences from the answers for one limit")
    return 1 if failures else 0


# --- the same answers as before the change -----------------------------------------------------------------

def before_rows():
    """Rows for one limit whose numbers come from literals and binary64 arithmetic alone, so that they are the same
    text wherever they are made: the edge cases here with a_min = -a_max, and those of tests/cases.py."""
    out = []
    for name, case in edge_cases():
        if one_limit(case):
            v0, a0, vf, af, _, hi, j = case
            out.append((v0, a0, vf, af, hi, j))
    out += [tuple(float(x) for x in case[1:]) for case in velocity_state_edge_cases()]
    return [f"before_{i} vstate {to_text(case)}" for i, case in enumerate(out)]


def unchanged(case_path, result_path, digest=None):
    """The answers to the rows of `before` are byte for byte those recorded from the program of commit dc4c45de."""
    digest = BEFORE if digest is None else digest
    try:
        with open(case_path) as stream:
            require(stream.read().split("\n") == before_rows() + [""], "the cases are not the rows of `before`")
        with open(result_path, "rb") as stream:
            answers = stream.read()
        lines = answers.decode().split("\n")
        require(len(lines) == len(before_rows()) + 1 and lines[-1] == "", "not one answer for each row")
        for line, row in zip(lines, before_rows()):
            require(line.split()[:1] == row.split()[:1], f"no answer for {row.split()[0]} in its place")
        found = hashlib.sha256(answers).hexdigest()
        require(found == digest, f"the answers differ from those before the change (sha256 {found})")
    except (ValueError, UnicodeDecodeError) as error:
        print(f"FAIL {error}")
        return 1
    print(f"{len(before_rows())} rows for one limit: the answers are those of the program before the change, byte for byte")
    return 0


# --- Ruckig, as a program to compare with ----------------------------------------------------------------

def moderate(case):
    """Valid cases in the range where both programs are expected to be accurate."""
    if not valid(case):
        return False
    v0, a0, vf, af, lo, hi, j = case
    return (all(1e-2 <= x <= 1e3 for x in (-lo, hi)) and 1e-1 <= j <= 1e4 and max(abs(v0), abs(vf)) <= 1e3
            and compare_time(Q(100), Q(vf) - Q(v0), *map(Q, (a0, af, lo, hi, j))) >= 0)


def oracle_rows(case_path):
    return [f"{name} {KIND} {to_text(case)}" for name, case in read_cases(case_path).items() if moderate(case)]


def least_within(duration, scale, tolerance, dv, a0, af, lo, hi, j):
    """Whether a duration is the least one within the tolerance, by the exact sign of t - T* at both ends."""
    margin = Q(tolerance)*Q(scale)
    return (compare_time(Q(duration) - margin, dv, a0, af, lo, hi, j) <= 0
            <= compare_time(Q(duration) + margin, dv, a0, af, lo, hi, j))


def against(case_path, result_path, ruckig_path, tolerance=1e-9):
    """Compares the durations with Ruckig's. A difference beyond the tolerance, in either direction, is a failure with
    one exception, the spec's answer next to a jump of the least time: the solver's row is the direct ramp, the target
    lies a rounding error of the two velocities (`nearby_room`) from the ramp's end with both accelerations strictly on
    one side of 0, and Ruckig's duration is the least one for the target as written, by exact arithmetic."""
    try:
        todo = {name: case for name, case in read_cases(case_path).items() if moderate(case)}
        require(todo, "no moderate case")
        results = read_results(result_path, read_cases(case_path))
        theirs = read_results(ruckig_path, todo, 5)
    except ValueError as error:
        print(f"FAIL {error}")
        return 1
    failures = close = at_jump = 0
    worst = 0.0
    for name, case in todo.items():
        v0, a0, vf, af, lo, hi, j = case
        mine = results[name]
        code, duration, a_end, v_end = int(theirs[name][0]), *map(float, theirs[name][1:])
        try:
            require(mine[0] == "ok", f"refused: {mine[0]}")
            require(code >= 0, f"Ruckig's result is {code}")
            require(math.isfinite(duration) and duration >= 0, "Ruckig's duration is no time")
            require(abs(v_end - vf) <= 1e-8*(1 + abs(vf)) and abs(a_end - af) <= 1e-8*(1 + abs(af)),
                    "Ruckig misses the target")
            t = sum(map(float, mine[1:4]))
            scale = t + (abs(a0) + abs(af))/j + 1e-12
            if abs(duration - t) <= tolerance*scale:
                close += 1
                worst = max(worst, abs(duration - t)/scale)
                continue
            exact = tuple(map(Q, (a0, af, lo, hi, j)))
            dv = Q(vf) - Q(v0)
            direct = (Q(a0) + Q(af))*abs(Q(af) - Q(a0))/(2*Q(j))
            require(a0*af > 0 and abs(t - abs(af - a0)/j) <= tolerance*scale
                    and abs(dv - direct) <= nearby_room(dv, abs(Q(v0)) + abs(Q(vf)))
                    and least_within(duration, duration + scale, tolerance, dv, *exact),
                    f"Ruckig takes {duration!r} s and the solver {t!r} s")
            at_jump += 1
        except ValueError as error:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name} {to_text(case)}: {error}")
    print(f"{len(todo)} moderate cases: {close} durations within {tolerance:g} of Ruckig's, {at_jump} direct ramps next to "
          f"a jump of the least time where Ruckig takes the detour, greatest difference {worst:.3g}, {failures} failures")
    return 1 if failures else 0


# --- the protective stop -------------------------------------------------------------------------------------

def valid_stop(case):
    """Finite numbers, limits in their ranges with their signs, the start within them, and the velocity that is left
    once the acceleration is gone within them too: no motion gets rid of the acceleration for less."""
    if not all(math.isfinite(x) for x in case):
        return False
    v0, a0, v_lo, v_hi, lo, hi, j = map(Q, case)
    if not valid((case[0], case[1], 0.0, 0.0, *case[4:])) or not all(L_LO <= x < L_HI for x in (-v_lo, v_hi)):
        return False
    return v_lo <= v0 <= v_hi and v_lo <= v0 + a0*abs(a0)/(2*j) <= v_hi


def stop_as_move(case):
    return (case[0], case[1], 0.0, 0.0, *case[4:])


def velocity_range(case, fields):
    """The least and the greatest velocity of the three phases, exactly: at their ends, and where the acceleration
    passes 0 within one."""
    v, a = Q(case[0]), Q(case[1])
    seen = [v]
    k = Q(fields[3])
    for d, u in ((Q(fields[0]), k), (Q(fields[1]), Q(0)), (Q(fields[2]), -k)):
        at = lambda t: v + a*t + u*t*t/2
        if u and 0 < -a/u < d:
            seen.append(at(-a/u))
        v, a = at(d), a + u*d
        seen.append(v)
    return min(seen), max(seen)


def check_stop(name, case, words, grid=GRID):
    """Raises ValueError unless the row is the stop that the spec asks for. Returns what `check_line` returns."""
    if not valid_stop(case):
        require(words[0] == INVALID and not any(map(float, words[1:])), f"expected {INVALID}")
        return None
    what = check_line(name, stop_as_move(case), words, grid)
    require(what != "nearby", "a stop with the answer next to a jump")
    if words[0] == "ok":
        least, greatest = velocity_range(case, tuple(map(float, words[1:])))
        require(Q(case[2]) <= least and greatest <= Q(case[3]), "the velocity leaves its limits")
    return what


def nearly_there(case):
    """Whether hardly more than a rounding error of the start is left once the acceleration is gone. The least time grows
    like the square root of what is left, so there one rounding inside a program that computes in floating point shows
    as 1e-9 of the time or more. `stops` names these starts nearly_there: they are checked exactly like all others, and
    CI leaves them out of the comparison with Ruckig."""
    if not all(map(math.isfinite, case)) or not case[6]:
        return False
    v0, a0, j = Q(case[0]), Q(case[1]), Q(case[6])
    spent = a0*abs(a0)/(2*j)
    return a0 != 0 and abs(v0 + spent) <= (abs(v0) + abs(spent))/2**40


def stop_cases(count=3000, seed=20261226):
    out = []
    add = lambda name, *case: out.append((name, tuple(float(x) for x in case)))
    limits = ((-1.0, 1.0, -2.0, 2.0, 4.0), (-0.25, 2.0, -1.0, 2.0, 4.0), (-2.0, 0.25, -2.0, 0.5, 4.0),
              (-1e-6, 5e8, -1e-6, 5e8, 1.0), (-5e8, 1e-6, -3.0, 1e-6, 9e8), (-1e-6, 1e-6, -1e-6, 1e-6, 1e-6))
    for v_lo, v_hi, lo, hi, j in limits:
        speeds = (v_lo, v_lo/2, -5e-324, 0.0, 1e-300, v_hi/3, v_hi)
        for v0 in speeds + (math.nextafter(v_lo, -math.inf), math.nextafter(v_hi, math.inf)):
            for a0 in (lo, lo/4, -1e-200, 0.0, 5e-324, hi/4, hi, math.nextafter(hi, math.inf)):
                add("start", v0, a0, v_lo, v_hi, lo, hi, j)
    # The velocity that is left is exactly the limit, and the next number to either side of it.
    for way in (1, -1):
        for a0 in (0.5, 1.0, 1.5):
            left = a0*a0/8
            for v0 in (math.nextafter(1 - left, 0), 1 - left, math.nextafter(1 - left, 2)):
                add("on_the_limit", *((v0, a0, -3.0, 1.0, -1.0, 2.0, 4.0) if way > 0 else (-v0, -a0, -1.0, 3.0, -2.0, 1.0, 4.0)))
    # Nearly nothing is left once the acceleration is gone: the rounding of the first ramp is as large as the peak.
    for a0, j in ((1.0, 3.0), (1e-3, 7.0), (0.7, 1e-3), (9e8, 9e8), (30.0, 1e-6)):
        v0 = a0*a0/(2*j)
        for way in (1, -1):
            for off in (0.0, 5e-324, v0*2**-52, -v0*2**-52, v0*2**-40, -v0*2**-40):
                if v0 < 9e8:
                    add("nearly_there", way*(v0 + off), -way*a0, -999999999.0, 999999999.0, -9.5e8, 9.5e8, j)
                    add("nearly_there", way*(v0 + off), -way*a0, *((-1e-6, 999999999.0) if way > 0 else (-999999999.0, 1e-6)), -9.5e8, 9.5e8, j)
    add("too_long", -7.1, 0.0, -10.0, 10.0, -1.0, 1e-3, 1.0)
    add("long_enough", 7.1 - 0.2, 0.0, -10.0, 10.0, -1e-3, 1.0, 1.0)
    # The sign and the range of a limit, and what is no number.
    good = (0.25, 0.0, -1.0, 1.0, -2.0, 2.0, 4.0)
    for place, bad in ((2, (0.0, -0.0, 1.0, -9.9e-7, -1e9)), (3, (0.0, -1.0, 9.9e-7, 1e9)), (4, (0.0, -0.0, 2.0, -9.9e-7, -1e9)),
                       (5, (0.0, -2.0, 9.9e-7, 1e9)), (6, (0.0, -4.0, 9.9e-7, 1e9))):
        for x in bad:
            add("bad_limit", *good[:place], x, *good[place + 1:])
    for place in range(7):
        for x in (math.nan, math.inf, -math.inf):
            add("no_number", *good[:place], x, *good[place + 1:])
    rng = random.Random(seed)
    for _ in range(count):
        wide = rng.random() < 0.3
        size = (lambda: log_uniform(rng, 1e-6, 9e8)) if wide else (lambda: log_uniform(rng, 0.1, 50.0))
        lo, hi, v_lo, v_hi, j = -size(), size(), -size(), size(), size()*(1 if wide else 20)
        if rng.random() < 0.3:
            lo, v_lo = -hi, -v_hi
        a0 = rng.choice((0.0, lo, hi, rng.uniform(lo, hi), rng.uniform(lo, hi)))
        spent = a0*abs(a0)/(2*j)
        low, high = max(v_lo, v_lo - spent), min(v_hi, v_hi - spent)
        # Mostly a start with a stop, some on the edge, some past it.
        if low < high and rng.random() < 0.9:
            v0 = rng.choice((low, high, -spent, rng.uniform(low, high), rng.uniform(low, high), rng.uniform(low, high)))
        else:
            v0 = rng.uniform(v_lo, v_hi)
        add("wide" if wide else "random", v0, a0, v_lo, v_hi, lo, hi, j)
    return [(f"{'nearly_there' if nearly_there(case) else name}_{i}", case) for i, (name, case) in enumerate(out)]


def check_stops(case_path, result_path, move_path, grid=16):
    """Checks every stop, and that it is the same text as the change of velocity to rest."""
    try:
        todo = read_cases(case_path, "sdir")
        results = read_results(result_path, todo)
        moves = read_results(move_path, {name for name, case in todo.items() if valid_stop(case)})
    except ValueError as error:
        print(f"FAIL {error}")
        return 1
    failures, count = 0, {"ok": 0, INVALID: 0, TOO_LONG: 0}
    for name, case in todo.items():
        try:
            check_stop(name, case, results[name], grid)
            require(name not in moves or moves[name] == results[name], "not the row of the change of velocity to rest")
            count[results[name][0]] += 1
        except ValueError as error:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name} {to_text(case)}: {error}")
    for kind, seen in count.items():
        if not seen:
            failures += 1
            print(f"FAIL no row of the kind '{kind}' was checked")
    print(f"{len(todo)} starts: {count['ok']} stops, {count[INVALID]} invalid, {count[TOO_LONG]} too long, {failures} failures")
    return 1 if failures else 0


def equal_limits(case):
    return case[2] == -case[3] and case[4] == -case[5]


def same_stops(case_path, result_path, brake_path):
    """With equal limits brake accepts the same starts, and its duration is the same up to the roundings of both."""
    try:
        todo = {name: case for name, case in read_cases(case_path, "sdir").items() if equal_limits(case)}
        require(todo, "no case with equal limits")
        results = read_results(result_path, read_cases(case_path, "sdir"))
        brakes = read_results(brake_path, todo)
    except ValueError as error:
        print(f"FAIL {error}")
        return 1
    failures = stops = 0
    for name, case in todo.items():
        mine, other = results[name], brakes[name]
        try:
            require(mine[0] == other[0], f"{mine[0]} here, {other[0]} from brake")
            if mine[0] == "ok":
                stops += 1
                t, u = sum(map(Q, map(float, mine[1:4]))), sum(map(Q, map(float, other[1:9:2])))
                # A row of brake has a time and a jerk for each of four phases. The proved error of each program: 2^-52 T* + 3 eta here, 8 * 2^-52 T* + 4 eta for brake.
                require(abs(t - u) <= 10*max(t, u)/2**52 + 8*ETA, f"{float(t)!r} s here, {float(u)!r} s from brake")
        except ValueError as error:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name} {to_text(case)}: {error}")
    print(f"{len(todo)} cases with equal limits, {stops} stops, the same least time from brake: {failures} failures")
    return 1 if failures else 0


# --- the checker checked -----------------------------------------------------------------------------------

# Rows of the program (2026-12-25) for the cases beside them, and wrong rows for the same cases.
# `at_a_jump` is the spec's example with a lower limit of -0.25: the target is one rounding short of the direct ramp's
# end, and the row is the ramp. `past_a_jump` lies 1e-13 short of it, which is no rounding error: the detour.
RIGHT = (
    ("at_a_jump", (1.0, 0.1, 1.015, 0.2, -0.25, 100.0, 1.0), "ok 1.0000000000000001e-1 0.0000000000000000e0 3.1225022567582521e-18 1.0000000000000000e0 1.0149999999999999e0 2.0000000000000001e-1"),
    ("at_a_jump_from_zero", (0.0, 0.45, 0.05624999999999996, 0.3, -10.0, 10.0, 1.0), "ok 0.0000000000000000e0 0.0000000000000000e0 1.5000000000000002e-1 1.0000000000000000e0 5.6250000000000008e-2 2.9999999999999999e-1"),
    ("past_a_jump", (1.0, 0.1, 1.0149999999999, 0.2, -0.25, 100.0, 1.0), "ok 2.0000000000050008e-1 0.0000000000000000e0 3.0000000000050009e-1 -1.0000000000000000e0 1.0149999999999000e0 2.0000000000000001e-1"),
    ("up", (0, 0, 5, 0, -1, 2, 4), "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0"),
    ("down", (0, 0, -5, 0, -1, 2, 4), "ok 2.5000000000000000e-1 4.7500000000000000e0 2.5000000000000000e-1 -4.0000000000000000e0 -5.0000000000000000e0 0.0000000000000000e0"),
    ("from_above", (0, 1.5, 5, 0, -1, 2, 4), "ok 1.2500000000000000e-1 2.1406250000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0"),
    ("to_below", (0, 2, -5, -1, -1, 2, 4), "ok 7.5000000000000000e-1 5.3750000000000000e0 0.0000000000000000e0 -4.0000000000000000e0 -5.0000000000000000e0 -1.0000000000000000e0"),
    ("no_sign", (0, 0, 5, 0, 2, 2, 4), "ErrorInvalidInput 0 0 0 0 0 0"),
    ("zero_lower", (0, 0, 5, 0, -0.0, 2, 4), "ErrorInvalidInput 0 0 0 0 0 0"),
    ("start_below", (0, -1.5, 5, 0, -1, 2, 4), "ErrorInvalidInput 0 0 0 0 0 0"),
    ("too_long", (0, 0, 7.1, 0, -1, 1e-3, 1), "ErrorTrajectoryDuration 0 0 0 0 0 0"),
    # Limits 15 orders apart with the target at the smaller one: the last ramp is shortened by one word
    # and ends 11 % and 0.1 % inside the smaller limit. The inputs are those of a review; `far_down` is `far` mirrored.
    ("far", (0, 1e-10, 2e9, -1e-6, -1e-6, 999999999, 999999998), "ok 1.0000000009999999e0 1.0000000009999999e0 1.0000000010000007e0 9.9999999800000000e8 1.9999999999999995e9 -8.3446502685546875e-7"),
    ("far_2", (0, 1.1142280254006211e-7, 2000013101.171638, -1e-6, -1e-6, 999999999.9999999, 999986899), "ok 1.0000131011716380e0 9.9999999999999989e-1 1.0000131011716391e0 9.9998689900000000e8 2.0000131011716371e9 -1.0728836059570312e-6"),
    ("far_down", (0, -1e-10, -2e9, 1e-6, -999999999, 1e-6, 999999998), "ok 1.0000000009999999e0 1.0000000009999999e0 1.0000000010000007e0 -9.9999999800000000e8 -1.9999999999999995e9 8.3446502685546875e-7"),
    # The same limits with no first ramp: nothing is lost before the last one, and it is the exact time rounded down.
    ("far_whole", (0, 999999999, 1.1e9, -1e-6, -1e-6, 999999999, 999999998), "ok 0.0000000000000000e0 6.0000000059999992e-1 1.0000000010000010e0 9.9999999800000000e8 1.1000000000000000e9 -9.5367431640625000e-7"),
)
KIND_OF = {"at_a_jump": "nearby", "at_a_jump_from_zero": "nearby", "no_sign": None, "zero_lower": None,
           "start_below": None, "too_long": None, "far": "shortened", "far_2": "shortened",
           "far_down": "shortened"}                   # every other right row is "exact"
WRONG = (
    ("past_a_jump", "ok 1.0000000000000001e-1 0.0000000000000000e0 3.1225022567582521e-18 1.0000000000000000e0 1.0149999999999999e0 2.0000000000000001e-1",
     "the direct ramp for a target that is no rounding error from its end"),
    ("at_a_jump", "ok 1.0000000000000001e-1 0.0000000000000000e0 0.0000000000000000e0 1.0000000000000000e0 1.0149999999999999e0 2.0000000000000001e-1",
     "the direct ramp next to a jump without its last word"),
    ("at_a_jump", "ok 9.9999999999999992e-2 0.0000000000000000e0 0.0000000000000000e0 1.0000000000000000e0 1.0149999999999999e0 2.0000000000000001e-1",
     "the direct ramp next to a jump, one step short"),
    ("at_a_jump_from_zero", "ok 1.5000000000000002e-1 0.0000000000000000e0 0.0000000000000000e0 -1.0000000000000000e0 -5.6250000000000008e-2 2.9999999999999999e-1",
     "next to a jump, the ramp the wrong way"),
    # The limit of the other direction: down to -2 where the lower limit is -1, and up to 1 where the upper is 2.
    ("down", "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 -4.0000000000000000e0 -5.0000000000000000e0 0.0000000000000000e0",
     "the upper limit used downwards"),
    ("up", "ok 2.5000000000000000e-1 4.7500000000000000e0 2.5000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0",
     "the lower limit used upwards"),
    ("up", "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 -4.0000000000000000e0 -5.0000000000000000e0 0.0000000000000000e0",
     "the wrong way"),
    ("up", "ok 0.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0 4.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0",
     "standing still"),
    ("up", "ok 5.0000000000000000e-1 1.9999999999999998e0 5.0000000000000000e-1 4.0000000000000000e0 4.9999999999999991e0 0.0000000000000000e0",
     "a hold one step short"),
    ("up", "ok 4.9999999999999994e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 4.9999999999999991e0 4.4408920985006262e-16",
     "a first ramp one step short"),
    ("up", "ok 5.0000000000000011e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000009e0 4.4408920985006262e-16",
     "a first ramp past the limit"),
    ("up", "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 2.0000000000000000e0 2.2500000000000000e0 0.0000000000000000e0",
     "half the jerk"),
    ("up", "ErrorInvalidInput 0 0 0 0 0 0", "a valid case refused"),
    ("up", "ErrorTrajectoryDuration 0 0 0 0 0 0", "a short case refused as too long"),
    ("no_sign", "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0",
     "a lower limit without a sign taken as its negative"),
    ("start_below", "ok 6.2500000000000000e-1 2.1406250000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0",
     "a start below the lower limit"),
    ("too_long", "ok 1.0000000000000000e-3 7.0999990000000000e3 1.0000000000000000e-3 1.0000000000000000e0 7.1000000000000000e0 0.0000000000000000e0",
     "a profile of more than 7000 s"),
    ("too_long", "ok 1.0000000000000000e0 6.0999999999999996e0 1.0000000000000000e0 1.0000000000000000e0 7.0999999999999996e0 0.0000000000000000e0",
     "the lower limit used upwards, where the right answer is a refusal"),
    # The last ramp against the smaller of two limits that are far apart.
    ("far", "ok 1.0000000009999999e0 1.0000000009999999e0 1.0000000010000010e0 9.9999999800000000e8 1.9999999999999995e9 -1.0728836059570312e-6",
     "the last ramp not shortened: it ends 11 % past the smaller limit"),
    ("far_2", "ok 1.0000131011716380e0 9.9999999999999989e-1 1.0000131011716393e0 9.9998689900000000e8 2.0000131011716371e9 -1.1920928955078125e-6",
     "the last ramp not shortened: it ends 22 % past the smaller limit"),
    ("far_down", "ok 1.0000000009999999e0 1.0000000009999999e0 1.0000000010000010e0 -9.9999999800000000e8 -1.9999999999999995e9 1.0728836059570312e-6",
     "the last ramp not shortened, downwards"),
    ("far", "ok 1.0000000009999999e0 1.0000000009999999e0 1.0000000010000005e0 9.9999999800000000e8 1.9999999999999995e9 -5.9604644775390625e-7",
     "the last ramp shortened by one word more than its limit asks"),
    ("far", "ok 1.0000000009999996e0 1.0000000009999999e0 1.0000000010000007e0 9.9999999800000000e8 1.9999999999999986e9 -1.0728836059570312e-6",
     "the first ramp shortened in place of the last one"),
    ("far", "ok 1.0000000009999999e0 1.0000000009999999e0 0.0000000000000000e0 9.9999999800000000e8 1.4999999999999995e9 9.9999999899999988e8",
     "no last ramp at all"),
    ("far_whole", "ok 0.0000000000000000e0 6.0000000059999992e-1 1.0000000010000007e0 9.9999999800000000e8 1.1000000000000000e9 -7.1525573730468750e-7",
     "the last ramp shortened where the exact time keeps the limit"),
)


def selftest():
    cases_of = {name: tuple(map(float, case)) for name, case, _ in RIGHT}
    failures = 0
    for name, _, row in RIGHT:
        try:
            what = check_line(name, cases_of[name], row.split())
            if what != KIND_OF.get(name, "exact"):
                failures += 1
                print(f"FAIL a right row is taken as {what}: {name}")
        except ValueError as error:
            failures += 1
            print(f"FAIL a right row is refused: {name}: {error}")
    for name, row, why in WRONG:
        try:
            check_line(name, cases_of[name], row.split())
            failures += 1
            print(f"FAIL a wrong row is accepted: {why}")
        except ValueError:
            pass
    # The brute-force search by itself: it finds the motion that is shorter than a wrong claim.
    up = tuple(map(Q, (5, 0, 0, -1, 2, 4)))
    try:
        search(Q(3), Q(3), *up)
    except ValueError:
        failures += 1
        print("FAIL the search refuses the least duration")
    for claim, why in ((Q(4), "a duration above the least one"), (Q(2), "a duration below the least one")):
        try:
            search(claim, claim, *up)
            failures += 1
            print(f"FAIL the search accepts {why}")
        except ValueError:
            pass
    print(f"selftest: {len(RIGHT)} right rows, {len(WRONG)} wrong rows, 3 claims for the search, {failures} failures")
    return 1 if failures else 0


def main(argv):
    command = argv[1] if len(argv) > 1 else ""
    if command == "cases":
        count = int(argv[2]) if len(argv) > 2 else 4000
        seed = int(argv[3]) if len(argv) > 3 else 20261225
        for name, case in cases(count, seed):
            print(f"{name} {KIND} {to_text(case)}")
        return 0
    if command == "check" and len(argv) == 4:
        return check(argv[2], argv[3], kinds=KINDS)
    if command == "before" and len(argv) == 2:
        print("\n".join(before_rows()))
        return 0
    if command == "unchanged" and len(argv) == 4:
        return unchanged(argv[2], argv[3])
    if command == "one" and len(argv) == 3:
        print("\n".join(one_rows(argv[2])))
        return 0
    if command == "same" and len(argv) == 5:
        return same(argv[2], argv[3], argv[4])
    if command == "ruckig" and len(argv) == 3:
        print("\n".join(oracle_rows(argv[2])))
        return 0
    if command == "against" and len(argv) == 5:
        return against(argv[2], argv[3], argv[4])
    if command == "stops":
        for name, case in stop_cases(*map(int, argv[2:4])):
            print(f"{name} sdir {to_text(case)}")
        return 0
    if command == "moves" and len(argv) == 3:
        for name, case in read_cases(argv[2], "sdir").items():
            if valid_stop(case):
                print(f"{name} {KIND} {to_text(stop_as_move(case))}")
        return 0
    if command == "checkstops" and len(argv) == 5:
        return check_stops(argv[2], argv[3], argv[4])
    if command == "brakes" and len(argv) == 3:
        for name, case in read_cases(argv[2], "sdir").items():
            if equal_limits(case):
                print(f"{name} brake {to_text((case[0], case[1], case[5], case[6], case[3]))}")
        return 0
    if command == "samestops" and len(argv) == 5:
        return same_stops(argv[2], argv[3], argv[4])
    if command == "selftest":
        return selftest()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
