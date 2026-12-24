"""Cases and an exact checker for rattle/recovery (spec/recovery-1dof.md).

    python tests/check_recovery.py cases [N [SEED]] > build/recovery.txt
    python tests/check_recovery.py check CASES RESULTS
    python tests/check_recovery.py ruckig CASES > build/recovery_moves.txt        the moderate cases, for oracle/ruckig,
                                                                                  each to a target ahead and behind
    python tests/check_recovery.py against CASES RESULTS RUCKIG                   the durations and Ruckig's

Every number of an answer is read as the binary64 value it prints, and everything is decided exactly, on fractions
and signs of p + q sqrt(x). There is no tolerance but the ones that the spec states.
"""
import math
import random
import sys
from collections import Counter
from fractions import Fraction as Q

from common import INVALID, TOO_LONG, rows

RANGE = "ErrorVelocityRange"
ERRORS = (INVALID, RANGE, TOO_LONG)
L_LO, L_HI = Q(1e-6), Q(10**9)
T_HI = Q(7000)
EPS, ETA = Q(1, 2**52), Q(2, 2**1074)           # of the duration: |T - T_r| <= EPS T_r + ETA
GAP_REL, GAP_ABS = Q(1, 2**52), Q(1, 2**1074)   # what rounding a phase down to x can take: GAP_REL x + GAP_ABS


def sign(p, q=0, x=0):
    """The sign of p + q sqrt(x), exactly, for x >= 0."""
    left, right = (p > 0) - (p < 0), ((q > 0) - (q < 0)) * (x > 0)
    if left * right >= 0:
        return left or right
    return left * ((p * p > q * q * x) - (p * p < q * q * x))


# --- the spec ------------------------------------------------------------------------------------------

def valid(case):
    """Finite numbers, positive limits in [1e-6, 1e9) and negative ones with a size in that range."""
    if len(case) != 7 or not all(math.isfinite(x) for x in case):
        return False
    _, _, lo, hi, n, p, j = map(Q, case)
    return all(L_LO <= x < L_HI for x in (-lo, hi, -n, p, j))


def wide(lo, hi, n, p, j):
    """The velocity range holds a ramp from either acceleration limit to zero."""
    return 2 * j * (hi - lo) >= max(p, -n) ** 2


def settled(v, a, j):
    """2j times the speed that the state settles at."""
    return 2 * j * v + a * abs(a)


def within(v, a, lo, hi, n, p, j):
    return n <= a <= p and lo <= v <= hi and 2 * j * lo <= settled(v, a, j) <= 2 * j * hi


def mirror(v, a, lo, hi, n, p, j):
    return -v, -a, -hi, -lo, -p, -n, j


def falling(v, a, lo, hi, n, p, j):
    """The ideal phases (r, x, h) of a recovery that lets the acceleration fall: a ramp for r + sqrt(x), then a
    hold for h. None if the state does not ask for it: the acceleration is not above a_max, and it is below
    a_min or neither the velocity nor the settled speed is above v_max."""
    if a < n or (a <= p and v <= hi and settled(v, a, j) <= 2 * j * hi):
        return None
    excess = 2 * j * (v - hi) + a * a           # 2j (v0 + a0²/(2j) - v_max)
    if a > p:
        low = 2 * j * (v - lo) + a * a - p * p  # 2j (v1 - v_min), v1 the velocity when the acceleration is a_max
        if low <= 0:
            return (a - p) / j, Q(0), -low / (2 * j * p)        # hold a_max until the velocity is v_min
        if excess <= 0:
            return (a - p) / j, Q(0), Q(0)                      # only the acceleration is outside
    if excess <= n * n:
        return a / j, excess / (j * j), Q(0)                    # through zero, ending on v_max
    return (a - n) / j, Q(0), (excess - n * n) / (2 * j * -n)   # to a_min, held until the velocity is v_max


def reference(case):
    """(status, rising, phases) for a row of seven binary64 numbers."""
    if not valid(case):
        return INVALID, False, None
    state = tuple(map(Q, case))
    if not wide(*state[2:]):
        return RANGE, False, None
    if within(*state):
        return "ok", False, (Q(0), Q(0), Q(0))
    down, up = falling(*state), falling(*mirror(*state))
    assert (down is None) != (up is None), case
    r, x, h = down or up
    if sign(r + h - T_HI, 1, x) > 0:
        return TOO_LONG, up is not None, (r, x, h)
    return "ok", up is not None, (r, x, h)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def gap(x):
    """What rounding a duration down to the binary64 number x can have taken from it."""
    return GAP_REL * x + GAP_ABS


def physical(state, d1, d2):
    """`Physical` of rattle/recovery/specs/Checks.antt for a falling ramp of d1 and a hold of d2: the exact motion
    of the returned numbers. Nothing here uses the closed form of the least duration."""
    v0, a0, lo, hi, n, p, j = state
    r, h = Q(d1), Q(d2)
    require(r >= 0 and h >= 0, "negative time")
    t = r + h
    require(t <= T_HI, "longer than 7000 s")
    require(t == 0 or not within(v0, a0, lo, hi, n, p, j), "moves a state that is within the limits")
    a1 = a0 - j * r
    v1 = v0 + (a0 + a1) * r / 2
    v2 = v1 + a1 * h
    # conditions 2 and 3 at the end of the ramp, exactly
    require(min(n, a0 + j * r) <= a1 <= max(p, a0 - j * r), "acceleration bound")
    require(min(2 * j * lo, 2 * j * v0 - max(-a0, 0) ** 2) <= 2 * j * v1
            <= max(2 * j * hi, 2 * j * v0 + max(a0, 0) ** 2), "velocity bound")
    # condition 4, up to what rounding the two phases of this profile can have changed
    slip = j * gap(r)
    tol = (abs(a1) + slip) * (2 * gap(r) + gap(h)) + slip * h
    require(n <= a1, "ends below the acceleration limit")
    require(a1 <= p + slip, "ends above the acceleration limit")
    require(lo - tol <= v2 <= hi + tol, "end velocity")
    require(2 * j * (lo - tol) <= settled(v2, a1, j) <= 2 * j * (hi + tol), "settled speed")


def pinned(phases, d1, d2):
    """`Pinned`: the ramp and the hold are, each on its own, those of the exact fastest recovery rounded down.
    The exact fastest recovery of the ramp and hold form is unique, and is the table of the spec."""
    r, x, h = phases
    ramp, hold = Q(d1), Q(d2)
    require(sign(ramp - r, -1, x) <= 0, "the ramp is longer than the fastest recovery's")
    require(sign(r - ramp - gap(ramp), 1, x) <= 0, "the ramp is shorter than the fastest recovery's, rounded")
    require(hold <= h, "the hold is longer than the fastest recovery's")
    require(h <= hold + gap(hold), "the hold is shorter than the fastest recovery's, rounded")


def fastest(phases, d1, d2):
    """`Fastest`: the total against the least duration."""
    t, best, x = Q(d1) + Q(d2), phases[0] + phases[2], phases[1]
    require(sign(t - best - EPS * best - ETA, -(1 + EPS), x) <= 0, "slower than the least duration allows")
    require(sign((1 - EPS) * best - t - ETA, 1 - EPS, x) <= 0, "faster than any recovery")


def check_profile(state, rising, phases, d1, d2):
    """The guarantees of spec/recovery-1dof.md for the phases d1, d2, with exact arithmetic."""
    physical(mirror(*state) if rising else state, d1, d2)
    pinned(phases, d1, d2)
    fastest(phases, d1, d2)


def replay(case, d1, d2, k):
    """The end state that the text program prints, with its binary64 operations."""
    v, a = case[0], case[1]
    for d, jerk in ((d1, k), (d2, 0.0)):
        after = a + jerk * d
        v, a = v + (a + after) * (d * 0.5), after
    return v, a


def check_line(case, words):
    """The status of a right answer; ValueError for a wrong one."""
    status, rising, phases = reference(case)
    require(len(words) == 6, "expected a status and five numbers")
    got, fields = words[0], [float(word) for word in words[1:]]
    require(got == status, f"expected {status}, got {got}")
    if status != "ok":
        require(all(word == "0" for word in words[1:]), "an error has no profile")
        return status
    require(all(map(math.isfinite, fields)), "nonfinite number")
    d1, d2, k, v_end, a_end = fields
    require(abs(k) == case[6], "the jerk is not the limit")
    require((k > 0) == rising, "wrong direction")
    check_profile(tuple(map(Q, case)), rising, phases, d1, d2)
    require((v_end, a_end) == replay(case, d1, d2, k), "the end state is not the replay of the phases")
    return status


def reason(case, words):
    try:
        check_line(case, words)
    except ValueError as error:
        return str(error)
    return None


# --- cases ---------------------------------------------------------------------------------------------

ONES = (-1.0, 1.0, -1.0, 1.0, 1.0)
UP = math.inf


def edge_cases():
    step = math.nextafter
    wide_v = (-1e8, 1e8, -1.0, 1.0, 1.0)
    yield from [
        # the two cases of spec/limits-and-durations.md: 1.5 s and 3.5 s
        (2.0, 0.0, *ONES), (0.0, 2.0, *ONES), (-2.0, 0.0, *ONES), (0.0, -2.0, *ONES),
        # within the limits, on them, and one step outside
        (0.0, 0.0, *ONES), (1.0, 0.0, *ONES), (0.5, 1.0, *ONES), (-0.5, -1.0, *ONES), (1.0, -1.0, *ONES),
        (step(1.0, UP), 0.0, *ONES), (0.5, step(1.0, UP), *ONES), (step(0.5, UP), 1.0, *ONES),
        (step(-1.0, -UP), 0.0, *ONES), (-0.5, step(-1.0, -UP), *ONES), (1.0, step(0.0, UP), *ONES),
        (1.0, 5e-324, *ONES), (1.0 + 1e-9, 0.0, *ONES), (0.0, 1.0 + 1e-9, *ONES),
        # each shape: steep, only the acceleration, through zero, held; and the edges between them
        (-3.0, 2.0, *ONES), (-2.5, 2.0, *ONES), (-2.0, 2.0, *ONES), (-1.0, 2.0, *ONES), (-0.5, 2.0, *ONES),
        (1.25, 0.5, *ONES), (1.5, 0.0, *ONES), (1.5, -1.0, *ONES), (1.5, -0.5, *ONES), (3.0, -1.0, *ONES),
        (1.0, 1.0, *ONES), (0.5, 1.5, *ONES), (2.0, -2.0, *ONES), (-2.0, 2.0, *ONES), (5.0, 3.0, *ONES),
        # asymmetric limits
        (3.0, 0.5, -1.0, 2.0, -4.0, 0.5, 3.0), (-1.0, -5.0, -1.0, 2.0, -4.0, 0.5, 3.0),
        (0.0, 0.75, -1.0, 2.0, -4.0, 0.5, 3.0), (2.5, -4.5, -8.0, 2.0, -4.0, 0.5, 3.0),
        # exactly 7000 s and one step more, in the three rational shapes
        (0.0, 7001.0, *wide_v), (0.0, step(7001.0, UP), *wide_v), (0.0, -7001.0, *wide_v),
        (7000.5, 0.0, *ONES), (step(7000.5, UP), 0.0, *ONES), (-7000.5, 0.0, *ONES), (step(-7000.5, -UP), 0.0, *ONES),
        (-24500001.5, 7000.0, *ONES), (-24500002.0, 7000.0, *ONES),
        # far outside, and the largest numbers
        (1e300, 0.0, *ONES), (0.0, 1e300, *ONES), (-1.7e308, 1.7e308, *ONES), (1e12, -1e9, -1e8, 1e8, -9e8, 9e8, 9e8),
        (6.9e12, 0.0, -9e8, 9e8, -9.9e8, 9.9e8, 9.9e8), (7.1e12, 0.0, -9e8, 9e8, -9.9e8, 9.9e8, 9.9e8),
        # the smallest limits, and tiny excesses
        (2e-6, 0.0, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6), (0.0, 2e-6, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6),
        (5e-324, 5e-324, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6), (1e-6, 5e-324, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6),
        (1e-6, 1e-200, -1e-6, 1e-6, -1e-6, 1e-6, 999999999.0), (1.0, 1e-9, -1.0, 1.0, -1e-6, 1e-6, 999999999.0),
        (1e-6, 0.0, -1e-6, 1e-6, -1e-6, 1e-6, 999999999.0), (999999999.0, 1e-6, -1.0, 999999999.0, -1e-6, 1e-6, 1e-6),
        # a velocity range too narrow for the proved profiles
        (0.0, 0.0, -0.1, 0.1, -1.0, 1.0, 1.0), (0.0, 0.0, -0.25, 0.25, -1.0, 1.0, 1.0),
        (0.0, 0.0, -0.25, step(0.25, 0.0), -1.0, 1.0, 1.0), (5.0, 0.0, -1.0, 1.0, -3.0, 1.0, 1.0),
        (0.0, 0.0, -1e-6, 1e-6, -1.0, 1.0, 1.0),
        # invalid
        (math.nan, 0.0, *ONES), (0.0, math.inf, *ONES), (0.0, 0.0, 0.0, 1.0, -1.0, 1.0, 1.0),
        (0.0, 0.0, 1.0, 1.0, -1.0, 1.0, 1.0), (0.0, 0.0, -1.0, 1.0, 1.0, 1.0, 1.0), (0.0, 0.0, -1.0, 1.0, -1.0, 1.0, 0.0),
        (0.0, 0.0, -1.0, 1e9, -1.0, 1.0, 1.0), (0.0, 0.0, -1e9, 1.0, -1.0, 1.0, 1.0), (0.0, 0.0, -1.0, 1.0, -1.0, 1.0, 1e9),
        (0.0, 0.0, -1.0, 1.0, -1.0, 9.99e-7, 1.0), (0.0, 0.0, -1.0, 1.0, -9.99e-7, 1.0, 1.0),
        (0.0, 0.0, -1.0, -math.inf, -1.0, 1.0, 1.0), (0.0, 0.0, -1.0, 1.0, math.nan, 1.0, 1.0),
        (0.0, 0.0, -1.0, 1.0, -1.0, 1.0, -1.0), (-0.0, -0.0, *ONES),
    ]


def random_case(rng):
    """Limits over a few or over all decades, and a state inside, near an edge of a shape, or far outside."""
    span = (-6.0, 9.0) if rng.random() < 0.3 else (-2.0, 3.0)
    lo, hi, n, p, j = (math.copysign(min(10.0 ** rng.uniform(*span), 999999999.0), s) for s in (-1, 1, -1, 1, 1))
    if rng.random() < 0.9:                                      # widen the velocity range
        while 2 * j * (hi - lo) < max(p, -n) ** 2 and hi < 1e8:
            hi, lo = hi * 4, lo * 4
    kind = rng.randrange(6)
    if kind == 0:                                               # anywhere near the limits
        a = rng.uniform(1.5 * n, 1.5 * p)
        v = rng.uniform(1.5 * lo, 1.5 * hi)
    elif kind == 1:                                             # far outside
        a = rng.choice((-1, 1)) * 10.0 ** rng.uniform(-3, 2) * max(p, -n)
        v = rng.choice((-1, 1)) * 10.0 ** rng.uniform(-3, 2) * max(hi, -lo)
    elif kind == 2:                                             # the settled speed near a limit
        a = rng.uniform(n, p) * rng.choice((1.0, 1.0, 3.0))
        edge = rng.choice((lo, hi))
        v = (edge - a * abs(a) / (2 * j)) * rng.choice((1.0, 1 + 1e-12, 1 - 1e-12, 1.1, 0.9))
    elif kind == 3:                                             # only the acceleration outside
        a = rng.choice((p, n)) * rng.uniform(1.0, 4.0)
        v = rng.uniform(lo, hi) - a * abs(a) / (2 * j) * rng.uniform(0.0, 1.5)
    elif kind == 4:                                             # the acceleration above, the velocity far below
        a = rng.choice((p, n)) * rng.uniform(1.0, 30.0)
        v = -math.copysign(1.0, a) * (a * a / (2 * j) + max(hi, -lo) * rng.uniform(0.0, 3.0))
    else:                                                       # around 7000 s
        a = rng.uniform(n, p)
        v = rng.choice((hi + rng.uniform(6990.0, 7010.0) * -n, lo - rng.uniform(6990.0, 7010.0) * p))
    return v, a, lo, hi, n, p, j


def cases(count=20000, seed=20261224):
    rng = random.Random(seed)
    yield from edge_cases()
    for _ in range(count):
        yield random_case(rng)


def moderate(case):
    """A case for the comparison with Ruckig: a recovery of 1 ms to 100 s between limits of ordinary size."""
    status, _, phases = reference(case)
    if status != "ok" or not all(1e-2 <= abs(x) <= 1e3 for x in case[2:]):
        return False
    r, x, h = phases
    return 1e-3 <= float(r + h) + math.sqrt(x) <= 100.0


def to_text(case):
    return " ".join(map(repr, case))


def read_cases(path):
    table = {}
    for _, words in rows(path, skip_input_comments=True):
        require(len(words) == 9 and words[1] == "recovery", f"bad case row {words[0]}")
        require(words[0] not in table, f"{path}: repeated id {words[0]}")
        table[words[0]] = tuple(map(float, words[2:]))
    require(table, f"{path}: no cases")
    return table


def check(case_path, result_path):
    table, seen, counts, wrong = read_cases(case_path), set(), Counter(), []
    for lineno, words in rows(result_path):
        name = words[0]
        require(name in table and name not in seen, f"{result_path}:{lineno}: unknown or repeated id {name}")
        seen.add(name)
        why = reason(table[name], words[1:])
        if why:
            wrong.append(f"{name}: {why}: {to_text(table[name])} -> {' '.join(words[1:])}")
        else:
            status, rising, phases = reference(table[name])
            shape = status if status != "ok" else ("still" if not any(phases) else "rising" if rising else "falling")
            counts[shape] += 1
    require(len(seen) == len(table), f"{len(table) - len(seen)} cases have no answer")
    for line in wrong[:20]:
        print("WRONG", line)
    print(f"{len(table)} cases, {len(wrong)} wrong;", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return not wrong


# --- Ruckig, through its public interface ----------------------------------------------------------------

SAMPLING = 1e-9     # oracle/ruckig/harness.cpp takes a state this far outside, relative to the range, as inside
REFUSED = 0.1       # the comparison fails if Ruckig returns an error for more than this share of the runs
TARGETS = "+-"      # each case runs to a target at rest ahead and to one behind


def least(state):
    """The least recovery time of an exact state and wide limits, as a binary64 number."""
    if within(*state):
        return 0.0
    r, x, h = falling(*state) or falling(*mirror(*state))
    return float(r + h) + math.sqrt(x)


def widened(state, slack):
    """The limits moved out by a share of their ranges."""
    v, a, lo, hi, n, p, j = state
    dv, da = Q(slack) * (hi - lo), Q(slack) * (p - n)
    return v, a, lo - dv, hi + dv, n - da, p + da, j


def outside(v, a, lo, hi, n, p, j):
    return ("acceleration" if not n <= a <= p else "velocity" if not lo <= v <= hi else "settled speed") + " outside"


def oracle_rows(case):
    """The two rows of a case for oracle/ruckig: a target 1000 s of travel away at the velocity limit, ahead and
    behind, and the time around which the harness samples most densely."""
    _, _, phases = reference(case)
    window = float(phases[0] + phases[2]) + math.sqrt(phases[1])
    return [f"{to_text(case)} {1000.0 * limit!r} {window!r}" for limit in (case[3], case[2])]


def read_oracle(path, expected):
    """The harness rows by id: None for an error of Ruckig, else (duration, from when the velocity and the
    acceleration stay inside, from when the state stays within the limits, and the largest excess over bound 2,
    over bound 3 and over the jerk limit before that). Every expected id must be there once, and nothing else."""
    table = {}
    for lineno, words in rows(path):
        name = words[0]
        require(name in expected, f"{path}:{lineno}: unknown id {name}")
        require(name not in table, f"{path}:{lineno}: repeated id {name}")
        require(len(words) == 8, f"{path}:{lineno}: expected an id, a result and six numbers")
        result, numbers = int(words[1]), tuple(map(float, words[2:]))
        if result < 0:
            table[name] = None
            continue
        require(all(math.isfinite(x) and x >= 0.0 for x in numbers), f"{path}:{lineno}: a number is not finite or is negative")
        total, inside, kept = numbers[:3]
        require(inside <= kept <= total, f"{path}:{lineno}: the times are not in order")
        table[name] = numbers
    missing = sorted(expected - set(table))
    require(not missing, f"{path}: {len(missing)} runs have no row, the first is {missing[0] if missing else ''}")
    return table


def past_bounds(case, a_out, v_out, j_out):
    """Which of the recovery conditions 1 to 3 the sampled trajectory passes, each on its own scale."""
    v0, a0, lo, hi, n, p, j = case
    accelerations, velocities = max(abs(a0), p, -n), max(abs(v0), hi, -lo)
    notes = []
    if j_out > 1e-9 * accelerations:
        notes.append(f"the jerk limit, by {j_out:.3g} in acceleration")
    if a_out > 1e-9 * accelerations:
        notes.append(f"bound 2 by {a_out:.3g}")
    if v_out > 1e-9 * velocities:
        notes.append(f"bound 3 by {v_out:.3g}")
    return notes


def against(case_path, result_path, ruckig_path):
    """Compares the least duration with the time from which Ruckig's trajectory stays within the limits.

    Fails if a run is missing, if Ruckig returns too few trajectories to compare, or if a trajectory that keeps
    the jerk limit and the recovery bounds 2 and 3 is within the limits before any recovery can be (with the
    limits moved out by the sampling tolerance): that would contradict the proved least duration."""
    table = {name: case for name, case in read_cases(case_path).items() if moderate(case)}
    require(table, f"{case_path}: no case to compare")
    mine = {}
    for lineno, words in rows(result_path):
        require(words[0] not in mine, f"{result_path}:{lineno}: repeated id {words[0]}")
        mine[words[0]] = words[1:]
    oracle = read_oracle(ruckig_path, {name + target for name in table for target in TARGETS})
    counts, worst, listed, impossible = Counter(), {}, [], []
    for run, numbers in oracle.items():
        name = run[:-1]
        case, state = table[name], tuple(map(Q, table[name]))
        require(name in mine and len(mine[name]) == 6 and mine[name][0] == "ok", f"{result_path}: no profile for {name}")
        kind = outside(*state)
        counts[kind, "runs"] += 1
        if numbers is None:
            counts[kind, "Ruckig error"] += 1
            continue
        total, inside, kept, a_out, v_out, j_out = numbers
        t = float(mine[name][1]) + float(mine[name][2])
        loose = widened(state, 2 * SAMPLING)
        floor = least(loose) if wide(*loose[2:]) else 0.0
        slack = 1e-6 * max(t, 1.0)
        past = past_bounds(case, a_out, v_out, j_out)
        if kept > t + slack:
            verdict = "later"
            if kept - t > worst.get(kind, (0.0,))[0]:
                worst[kind] = (kept - t, run, t, kept)
        elif kept >= t - slack:
            verdict = "same time"
        elif kept >= floor - slack:
            verdict = "within the sampling tolerance"
        else:
            verdict = "earlier"
            if not past:
                impossible.append(run)
        counts[kind, verdict] += 1
        if past:
            counts[kind, "past a recovery condition"] += 1
        if (verdict in ("later", "earlier") or past) and len(listed) < 12:
            listed.append(f"  {run}: {to_text(case)}: T_r {t:.9g}, Ruckig within the limits from {kept:.9g} "
                          f"(velocity and acceleration from {inside:.9g}) of {total:.9g} s"
                          + "".join(f"; past {note}" for note in past))
    for kind in sorted({key[0] for key in counts}):
        print(f"{kind}: " + ", ".join(f"{k[1]} {v}" for k, v in sorted(counts.items()) if k[0] == kind))
        if kind in worst:
            print("  largest difference: Ruckig {1} is within the limits {0:.6g} s later (T_r {2:.9g}, {3:.9g})".format(*worst[kind]))
    if listed:
        print("\n".join(listed))
    errors = sum(numbers is None for numbers in oracle.values())
    print(f"{len(oracle)} runs, {len(oracle) - errors} trajectories, {errors} errors of Ruckig")
    ok = True
    if errors > REFUSED * len(oracle):
        print(f"WRONG: Ruckig returned an error for more than {REFUSED:.0%} of the runs: too few to compare")
        ok = False
    if impossible:
        print("WRONG: within the limits before the least recovery time, with the jerk limit and bounds 2 and 3 kept:",
              *impossible[:20])
        ok = False
    return ok


def main(argv):
    if len(argv) >= 2 and argv[1] == "cases":
        for index, case in enumerate(cases(*map(int, argv[2:4]))):
            print(f"c{index} recovery {to_text(case)}")
        return 0
    if len(argv) == 3 and argv[1] == "ruckig":
        for name, case in read_cases(argv[2]).items():
            if moderate(case):
                for target, row in zip(TARGETS, oracle_rows(case)):
                    print(f"{name}{target} recovery {row}")
        return 0
    if len(argv) == 4 and argv[1] == "check":
        return 0 if check(argv[2], argv[3]) else 1
    if len(argv) == 5 and argv[1] == "against":
        return 0 if against(*argv[2:]) else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
