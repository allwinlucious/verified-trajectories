"""Stress the shared library through python/motion's C interface: every answer checked in exact arithmetic.

    python tests/stress_library.py LIBRARY [--seconds 50] [--jobs 4] [--seed 1] [--ruckig HARNESS] [--out FILE]

The model here is written from "The first version" of spec/library-and-online-loop.md. For each input it says which
error is due, reads the phases off the trajectory's words, and checks in rational arithmetic: the limits at every
time, the end state against the table of the row that answered, the duration against the least time under the
effective limits, that the words repeat the input, and that `sample` and `duration` return the exact values rounded
toward zero, at the ends of the phases, a unit in the last place around them, at random times and past the end. One
case in 16 is sampled over a grid of times too, and there the samples are also held against each other. One answered
case in four is planned again from one of its own samples.

With --two-ends the cases attack the tolerance at a jump of T*: small differences of two large ends, from a few steps of
the ends to well past the tolerance, at the end of the direct motion or near 0, with end speeds down to the least
subnormal number and limits up to 1e9.

With --loop it plays a control loop instead: ordinary moves, each planned again every millisecond from the rounded
sample of the plan before, to count refusals and moves whose remaining time grows.

A crash or a call of more than 30 s kills the worker, and the report names the input it was on.
"""
import argparse
import bisect
import ctypes
import json
import math
import mmap
import multiprocessing
import random
import signal
import struct
import sys
import tempfile
import time
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

import check_recovery  # noqa: E402
import check_unlimited as open_limits  # noqa: E402
import stress  # noqa: E402
from common import (EPS, EPS_STATE, ETA, ETA_STATE, L_LO, POSITION_STILL, T_HI, WIDE_L_HI, check_least,
                    check_optimal, cmp, compare_position_jerk_state_time, compare_position_jerk_time,
                    compare_position_state_time, compare_ramp_time, compare_velocity_state_time, direct_side, down,
                    pjgeneral_bounds, pjgeneral_jumps, pjgeneral_nearby, pjgeneral_pace, pjgeneral_replay,
                    pjgeneral_within, position_jerk_state_tolerances, position_state_tolerances, ramp_side, require,
                    rounded_down_tolerances, up, velocity_state_tolerances)

INF, NAN = math.inf, math.nan
TAU = Q(1, 10**12)
ROOM = 1 + 2*TAU
MAX = Q(sys.float_info.max)
NAMES = {0: "ok", 1: "ErrorInvalidInput", 2: "ErrorTrajectoryDuration", 6: open_limits.STUCK, 7: open_limits.OPEN, 8: open_limits.RANGE}
KEEP = 12
MARK = 0x5a5a5a5a  # what the output holds before a call, to see an error write to it


def limit(x):
    return math.isfinite(x) and L_LO <= Q(x) < WIDE_L_HI


def within(x, limit_):
    """Whether x keeps to a limit up to what the library allows; an infinite one asks nothing, and zero has no room."""
    return limit_ == INF or abs(x) <= ROOM*Q(limit_)


def extended(case):
    """Whether a limit that is read is infinite or zero, and all of them are served. An infinite jerk limit alone is not meant."""
    read = case[7:] if case[0] == "position" else case[8:]
    return all(x == 0 or x == INF or limit(x) for x in read) and (0 in read or INF in read[:-1])


def exact_float(x):
    """Whether the rational x is a binary64 number."""
    try:
        return Q(float(x)) == x
    except OverflowError:
        return False


def problem(case):
    """(error, row, effective speed limit, effective acceleration limit) that the spec asks for."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    bad = (stress.INVALID, None, None, None)
    # A limit that the tolerance raises has to stay in the range that the solvers accept.
    if control == "velocity":
        if not (math.isfinite(p0) and limit(a) and math.isfinite(v0) and math.isfinite(vf)):
            return bad
        if j == INF:
            if af != 0:
                return bad
            late = abs(Q(vf) - Q(v0)) > T_HI * Q(a)
            return (stress.check.TOO_LONG if late else None), "velocity", None, Q(a)
        if not (limit(j) and math.isfinite(a0) and math.isfinite(af) and abs(af) <= a
                and abs(Q(a0)) <= (1 + TAU)*Q(a)):
            return bad
        top = max(Q(a), abs(Q(a0)))
        if top >= WIDE_L_HI:
            return bad
        if a0 == af == 0:
            late = compare_ramp_time(T_HI, abs(Q(vf) - Q(v0)), top, Q(j)) < 0
            return (stress.check.TOO_LONG if late else None), "scurve", None, top
        late = compare_velocity_state_time(T_HI, Q(v0), Q(a0), Q(vf), Q(af), top, Q(j)) < 0
        return (stress.check.TOO_LONG if late else None), "velocity_state", None, top
    if not (all(map(math.isfinite, (p0, pf, v0, vf, af))) and limit(v) and limit(a) and abs(vf) <= v
            and abs(Q(v0)) <= (1 + TAU)*Q(v)):
        return bad
    d, cap = Q(pf) - Q(p0), max(Q(v), abs(Q(v0)))
    if cap >= WIDE_L_HI:
        return bad
    if j == INF:
        if af != 0:
            return bad
        late = compare_position_state_time(T_HI, d, Q(v0), Q(vf), cap, Q(a)) < 0
        moves = d == 0 or abs(d) >= POSITION_STILL  # position_state answers those below, whose time is nearer to the least one
        row = "position" if v0 == vf == 0 and exact_float(d) and moves else "position_state"
        return (stress.check.TOO_LONG if late else None), row, cap, Q(a)
    if not (limit(j) and math.isfinite(a0) and abs(af) <= a and abs(Q(a0)) <= (1 + TAU)*Q(a)):
        return bad
    top = max(Q(a), abs(Q(a0)))
    w = abs(Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(j)))
    if cap < w <= (1 + TAU)*Q(v):
        r = float(w)
        cap = Q(r if Q(r) >= w else up(r))
    if w > cap or abs(Q(vf) - Q(af)*abs(Q(af))/(2*Q(j))) > cap or not (cap < WIDE_L_HI and top < WIDE_L_HI):
        return bad
    if a0 == af == 0:
        row = "position_jerk_state"
        if v0 == vf == 0:
            row = "position_jerk"
        if not exact_float(d):
            row = "position_jerk_general"
        late = compare_position_jerk_state_time(T_HI, d, Q(v0), Q(vf), cap, top, Q(j)) < 0
        return (stress.check.TOO_LONG if late else None), row, cap, top
    return "ask", "position_jerk_general", cap, top


def cause(case):
    """Why the spec refuses a case that `problem` calls ErrorInvalidInput: the first broken rule."""
    if extended(case):
        return "a state that is not finite or past a limit, next to an infinite or a zero limit"
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    position, jerk = control == "position", j != INF
    if not all(map(math.isfinite, [p0, v0, vf, af] + [pf]*position + [a0]*jerk)):
        return "not finite"
    if not all(map(limit, [a] + [v]*position + [j]*jerk)):
        return "a limit outside [1e-6, 1e9)"
    if not jerk and af:
        return "af without a jerk limit"
    if jerk and abs(af) > a or position and abs(vf) > v:
        return "target past its limit"
    if jerk and abs(Q(a0)) > (1 + TAU)*Q(a) or position and abs(Q(v0)) > (1 + TAU)*Q(v):
        return "state past its limit"
    if jerk and abs(a0) >= WIDE_L_HI or position and abs(v0) >= WIDE_L_HI:
        return "raised limit reaches 1e9"
    w, wf = settled(case)
    if abs(w) > (1 + TAU)*Q(v):
        return "settled speed of the state past the limit"
    if abs(wf) > max(Q(v), abs(Q(v0)), abs(w)):
        return "settled speed of the target past the limit"
    return "raised limit reaches 1e9"


def settled(case):
    """The speeds at which the acceleration of the state and of the target passes 0, under full jerk."""
    _, _, v0, a0, _, vf, af, _, _, j = case
    return Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(j)), Q(vf) - Q(af)*abs(Q(af))/(2*Q(j))


def exists(library, case):
    """Whether a motion within the limits exists for a case refused for a settled speed: "no", "yes" or "unknown".

    A settled speed past the limit is reached whenever the acceleration passes 0. So the acceleration has to keep
    its sign, and then the speed stays between v0 and vf. A motion like that is looked for under a higher limit."""
    if case[3]*case[6] <= 0:
        return "no"
    top = float(max(map(abs, settled(case))))*(1 + 1e-9)
    wide = (*case[:7], top, *case[8:])
    code, raw, _ = library.plan(wide)
    error, row, _, _ = problem(wide)
    if code or error not in (None, "ask"):
        return "unknown"
    acc = Q(case[3])
    for length, _, jerk in phases(wide, raw, row):
        acc += length*jerk
        if acc*Q(case[3]) < 0:
            return "unknown"
    return "yes"


def phases(case, raw, row):
    """The motion's phases as (seconds, acceleration it starts at or None to go on, jerk)."""
    w = [Q(f) for f in ctypes.cast(ctypes.byref(raw.words, 8*8), ctypes.POINTER(ctypes.c_double * 5)).contents]
    jerk, lim = (Q(f) for f in ctypes.cast(ctypes.byref(raw.words, 6*8),
                                           ctypes.POINTER(ctypes.c_double * 2)).contents)
    s = -1 if raw.flip else 1
    want = {"velocity": 0, "velocity_state": 1, "position_state": 2, "position_jerk_general": 3,
            "position_jerk": 4, "position_jerk_state": 4, "position": 5, "scurve": 6}[row]
    require(raw.row == want, f"row {raw.row} answered, not {want} ({row})")
    require(raw.flip in (0, 1), f"flip is {raw.flip}")
    if raw.row == 0:
        return [(w[1], w[0], Q(0))]
    if raw.row == 1:
        return [(w[0], None, s*jerk), (w[1], None, Q(0)), (w[2], None, -s*jerk)]
    if raw.row == 2:
        return [(w[0], s*lim, Q(0)), (w[1], Q(0), Q(0)), (w[2], -s*lim, Q(0))]
    if raw.row == 3:
        a0, af = Q(case[3]), Q(case[6])
        middle = [(w[0], -1), (w[4], 0), (w[1], -1)] if w[4] > 0 else [(w[0] + w[1], -1)]
        return [(t/jerk, None, s*k*jerk) for t, k in
                [(w[0] - s*a0, 1), (w[2], 0), *middle, (w[3], 0), (w[1] + s*af, 1)]]
    if raw.row == 4:
        return [(w[0], None, s*jerk), (w[1], None, Q(0)), (w[0], None, -s*jerk), (w[2], None, Q(0)),
                (w[3], None, -s*jerk), (w[4], None, Q(0)), (w[3], None, s*jerk)]
    if raw.row == 5:
        return [(w[0], s*w[2], Q(0)), (w[1] - 2*w[0], Q(0), Q(0)), (w[0], -s*w[2], Q(0))]
    k = (w[2] > 0) - (w[2] < 0)
    return [(w[0], None, k*jerk), (w[1] - 2*w[0], None, Q(0)), (w[0], None, -k*jerk)]


def check_words(case, raw, row):
    """The words that repeat the input, bit for bit, and those that the row does not use."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    plain, position = j == INF, control == "position"
    names = "p0 v0 a0 pf vf af j lim w0 w1 w2 w3 w4".split()
    words = dict(zip(names, raw.words))
    want = {"p0": p0, "v0": v0, "a0": 0.0 if plain or row == "scurve" else a0, "pf": pf if position else 0.0,
            "vf": vf, "af": af, "lim": a if row == "position_state" else 0.0}
    if plain:
        want["j"] = 1.0
    elif row != "position_jerk":  # which chooses its own jerk
        want["j"] = j
    if row == "scurve":  # at the full jerk, towards the target
        want["w2"] = (vf > v0)*j - (vf < v0)*j
    if row == "position":  # at the full acceleration
        want["w2"] = a*(pf != p0)
    unused = {"velocity": 2, "velocity_state": 3, "position_state": 3, "position": 3, "scurve": 3}.get(row, 5)
    want.update(dict.fromkeys(names[8 + unused:], 0.0))
    for name, x in want.items():
        require(words[name] == struct.unpack("Q", struct.pack("d", x))[0], f"the word {name} is not that of the input")


def upward(x):
    """x >= 0 rounded up to binary64."""
    f = float(x)
    return f if Q(f) >= x else math.nextafter(f, INF)


def toward_zero(x):
    """x rounded toward zero to binary64, or None where the library reports an error."""
    if abs(x) >= MAX + 2**970:
        return None
    if abs(x) > MAX:
        return math.copysign(sys.float_info.max, x)
    f = float(x)
    if abs(Q(f)) > abs(x):
        f = math.nextafter(f, 0.0)
    return f


def advance(state, t, start, jerk):
    p, v, a = state
    if start is not None:
        a = start
    return p + t*(v + t*(a/2 + t*jerk/6)), v + t*(a + t*jerk/2), a + jerk*t


def exact_state(case, plan, row, t):
    """The state that `sample` rounds, at the time t >= 0."""
    control, p0, v0, a0, pf, vf, af, *_ = case
    plain = case[-1] == INF
    state = Q(p0), Q(v0), Q(0) if plain else Q(a0)
    left = t
    for length, start, jerk in plan:
        if left < length:
            return advance(state, left, start, jerk)
        state, left = advance(state, length, start, jerk), left - length
    if t == 0:
        return Q(p0), Q(v0), Q(0) if plain else Q(a0)
    held = (state[0] if control == "velocity" else Q(pf)), Q(vf), Q(af)
    return advance(held, left, None, Q(0))


def end_room(row, case, T, cap, top):
    """The table's bounds on how far the end is off the target: (a, v, p), None for no bound."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    e = Q(1, 2**52)
    if row == "velocity":
        return None, 2*e*abs(Q(vf) - Q(v0)) + ETA*Q(a), None
    if row == "scurve":
        return Q(0), 5*e*abs(Q(vf) - Q(v0)), None
    if row == "velocity_state":
        return 2*e*top, 4*e*top*T + 8*ETA*max(1, top), None
    d = abs(Q(pf) - Q(p0))
    if row == "position":
        return None, Q(0), 5*e*d
    if row == "position_state":
        return None, 2*e*cap, 4*e*cap*T + 8*ETA*max(1, cap)
    if row == "position_jerk":
        return Q(0), Q(0), max(Q(1, 10**8), 4*e*d)
    if row == "position_jerk_state":
        return Q(0), 8*e*cap + 10**7*ETA*max(1, cap), 8*e*cap*T + 8*ETA*max(1, cap)
    return Q(0), 512*e*cap, 512*e*cap*(T + Q(1, 2**1022)/Q(j))


def allowances(row, case, cap, top):
    """The spec's bounds on |a| and |v| in the row: under the given limits or the ones that the solver got."""
    e, v, a = Q(1, 2**53), Q(case[7]) if case[0] == "position" else 0, Q(case[8])
    cap = cap or 0
    return {"velocity": (a, 0), "scurve": (a*(1 + 8*e), 0), "velocity_state": (top*(1 + 4*e), 0),
            "position": (a, v*(1 + 8*e)), "position_state": (a, cap*(1 + 4*e)),
            "position_jerk": (a*(1 + 5*e), v*(1 + 5*e)), "position_jerk_state": (top*(1 + 4*e), cap*(1 + 4*e)),
            "position_jerk_general": (top, cap*(1 + Q(1, 2**43)))}[row]


SEEN = Counter()  # the answers that stand for another target, next to a jump of T*


def check_forward(case, T, end, cap, top):
    """What must hold of an answer for the end of the direct motion, whatever the rule for it says in detail: it covers what
    was asked for up to 1/512 of that, so it goes the right way, and it takes the time that this needs."""
    control, p0, v0, _, pf, vf, *_ = case
    asked, done = (Q(pf) - Q(p0), end[0] - Q(p0)) if control == "position" else (Q(vf) - Q(v0), end[1] - Q(v0))
    require(asked and abs(done - asked) <= abs(asked)/512, "goes elsewhere")
    require(T*(cap if control == "position" else top)*Q(1025, 1024) >= abs(done), "takes less time than its way needs")


def check_time(row, case, T, cap, top, raw, bounds, plan, end):
    seen = SEEN["nearby"]
    check_duration(row, case, T, cap, top, raw, bounds, plan, end)
    if SEEN["nearby"] > seen:
        check_forward(case, T, end, cap, top)


def check_duration(row, case, T, cap, top, raw, bounds, plan, end):
    """Against the least time under the effective limits, within the bound of the solver that answered, and that the
    plan, which ends in the state `end`, arrives by its own speeds. Near a jump of T* both are for one target e."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    dv, d = abs(Q(vf) - Q(v0)), Q(pf) - Q(p0) if control == "position" else None
    size = abs(Q(p0)) + abs(Q(pf)) if control == "position" else abs(Q(v0)) + abs(Q(vf))
    if row == "velocity":
        require(abs(T*Q(a) - dv) <= 2*dv/2**52 + ETA*Q(a), "duration outside the optimality bound")
    elif row == "scurve":
        check_optimal(T, lambda t: compare_ramp_time(t, dv, top, Q(j)))
    elif row == "velocity_state":
        b, c, slope = Q(a0), Q(af), Q(j)
        small, miss = rounded_down_tolerances(b, plan[0][2], [t for t, _, _ in plan])
        require(abs(end[2] - c) <= small, "misses the target acceleration for its size")
        reached = end[1] - Q(v0)
        SEEN[check_least(T, Q(vf) - Q(v0), velocity_state_tolerances(T, top)[1], size, (b, c), (reached - miss, reached + miss),
                    lambda t, e: compare_velocity_state_time(t, 0, b, e, c, top, slope),
                    lambda e: ramp_side(e, b, c, slope), 3*ETA, Q(1, 2**52))] += 1
    elif row == "position":
        check_optimal(T, lambda t: compare_ramp_time(t, abs(d), cap, Q(a)))
    elif row == "position_state":
        b, c, slope = Q(v0), Q(vf), Q(a)
        small, miss = rounded_down_tolerances(b, plan[0][1], [t for t, _, _ in plan])
        require(abs(end[1] - c) <= small, "misses the target velocity for its size")
        reached = end[0] - Q(p0)
        SEEN[check_least(T, d, position_state_tolerances(T, cap)[1], size, (b, c), (reached - miss, reached + miss),
                    lambda t, e: compare_position_state_time(t, e, b, c, cap, slope),
                    lambda e: ramp_side(e, b, c, slope), 3*ETA, Q(1, 2**52))] += 1
    elif row == "position_jerk":
        check_optimal(T, lambda t: compare_position_jerk_time(t, abs(d), cap, top, Q(j)))
    elif row == "position_jerk_state":
        lo, hi = sorted((Q(v0), Q(vf)))
        speed = max(abs(Q(v0)), abs(Q(vf)), abs(Q(v0) + plan[0][2]*plan[0][0]*(plan[0][0] + plan[1][0])))
        miss, reached = Q(8, 2**52)*speed*T + Q(1, 2**1000), end[0] - Q(p0)
        require(abs(end[1] - Q(vf)) <= Q(8, 2**52)*speed + Q(1, 2**1000), "misses the target velocity for its size")
        SEEN[check_least(T, d, position_jerk_state_tolerances(T, cap)[1], size, (Q(v0), Q(vf)), (reached - miss, reached + miss),
                    lambda t, e: compare_position_jerk_state_time(t, e, lo, hi, cap, top, Q(j)),
                    lambda e: direct_side(e, lo, hi, top, Q(j)),
                    ETA_STATE, EPS_STATE)] += 1
    else:
        exact = (d, *map(Q, (v0, a0, vf, af)), cap, top, Q(j))
        bounds = bounds or pjgeneral_bounds(exact)
        p, z, h, k, c = ctypes.cast(ctypes.byref(raw.words, 8*8), ctypes.POINTER(ctypes.c_double * 5)).contents
        fields = (-1 if raw.flip else 1, p, z, h, k, c)
        *_, miss = pjgeneral_replay(exact, fields)
        if bounds[0] > T_HI or not pjgeneral_within(exact, T, bounds):
            pjgeneral_nearby(exact, T, fields, size)
            SEEN["nearby"] += 1
        else:
            require(miss <= pjgeneral_pace(exact, fields, T)[1], "misses its target for its size")


class Library:
    def __init__(self, path):
        self.lib = ctypes.CDLL(path)
        self.lib.motion_plan.argtypes = [ctypes.POINTER(motion._Input), ctypes.POINTER(motion._Trajectory)]
        self.lib.motion_sample.argtypes = [ctypes.POINTER(motion._Trajectory), ctypes.c_double,
                                           ctypes.POINTER(motion._State)]
        self.lib.motion_duration.argtypes = [ctypes.POINTER(motion._Trajectory), ctypes.POINTER(ctypes.c_double)]
        if hasattr(self.lib, "motion_replan"):  # older builds have none
            self.lib.motion_replan.argtypes = [
                ctypes.POINTER(motion._Held), ctypes.c_uint64, ctypes.c_double, ctypes.POINTER(motion._Input)]

    @staticmethod
    def request(case):
        control, p0, v0, a0, pf, vf, af, v, a, j = case
        return motion._Input(int(control == "velocity"), motion._State(p0, v0, a0), motion._State(pf, vf, af),
                             motion._Limits(v, a, j))

    def replan(self, planned_for, raw, count, cycle, case):
        """The code, and the new trajectory held, or None: then the struct held has to be as it was."""
        held, request = motion._Held(self.request(planned_for), raw), self.request(case)
        before = bytes(held)
        code = self.lib.motion_replan(held, count, cycle, request)
        if code:
            require(bytes(held) == before, "the motion held is changed without a new one")
            return code, None
        require(bytes(held.input) == bytes(request), "a new motion is held with another input")
        return code, held.trajectory

    def plan(self, case):
        request = self.request(case)
        raw = motion._Trajectory(MARK, MARK, (ctypes.c_uint64 * 13)(*[MARK]*13), MARK, MARK)
        start = time.perf_counter()
        code = self.lib.motion_plan(request, raw)
        return code, raw, time.perf_counter() - start

    def sample(self, raw, t):
        state = motion._State(NAN, NAN, NAN)
        start = time.perf_counter()
        code = self.lib.motion_sample(raw, t, state)
        return code, (state.p, state.v, state.a), time.perf_counter() - start

    def duration(self, raw):
        out = ctypes.c_double(NAN)
        return self.lib.motion_duration(raw, out), out.value


# ---- A start that misses a limit by its rounding: the section of that name in spec/library-and-online-loop.md.

CAP = 1024  # the largest raise, in binary64 numbers
TOP = math.nextafter(1e9, 0)  # the largest limit


def raised(case, k):
    """The case under limits raised by k binary64 numbers each, but to none from 1e9 on. A speed limit counts in position control only."""
    def bump(x):
        return min(TOP, struct.unpack("d", struct.pack("Q", struct.unpack("Q", struct.pack("d", x))[0] + k))[0]) if limit(x) else x
    v, a, j = case[7:]
    return (*case[:7], bump(v) if case[0] == "position" else v, bump(a), bump(j))


ROOMY = 999999999.  # the largest speed limit under which every state of a raised motion is surely one that `plan` accepts


def under_way(case):
    """Whether the joint starts in motion and has a target in motion, no limit is zero, and its speeds stay clear of 1e9 under a raise."""
    return 0 not in (case[7:] if case[0] == "position" else case[8:]) and any(case[2:4]) and any(case[5:7]) and (case[0] == "velocity" or case[7] == INF or case[7] <= ROOMY)


def contained(case):
    """Whether the start is within the limits, and in position control also the speed that is left without its acceleration."""
    control, _, v0, a0, *_, v, a, j = case
    if j != INF and abs(a0) > a:
        return False
    return control == "velocity" or v == INF or max(abs(Q(v0)), 0 if j == INF else abs(Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(j)))) <= Q(v)


def raise_of(case, raw):
    """How far the limits of an answer are raised, by the limit that its words repeat, or if that is the largest limit by the motion. 0 where that cannot be a raise."""
    if not under_way(case):
        return 0
    word, given = {0: (raw.words[8] % 2**63, case[8]), 2: (raw.words[7], case[8])}.get(raw.row, (raw.words[6], case[9]))
    k = word - struct.unpack("Q", struct.pack("d", given))[0]
    if extended(case) and not any(raw.words[8:]):
        if case[0] == "position" and case[8] == case[9] == INF and limit(case[7]):  # a constant speed shows itself as the limit
            k = raw.words[1] % 2**63 - struct.unpack("Q", struct.pack("d", case[7]))[0]
        return k if 0 < k <= CAP else 0  # it is there, and the words may show no limit
    if limit(given) and word == struct.unpack("Q", struct.pack("d", TOP))[0]:
        return shown(case, raw, k)  # this limit went no further, so it doesn't show how far the others did
    return k if 0 < k < 2**20 and limit(given) else 0


def shown(case, raw, first):
    """The least raise from `first` on, with which the limit that the words repeat reaches the largest one, under which the motion keeps to its limits, 0 for none. It is at most the one that was used, so
    the checks of the limits are as strict or stricter. A raise further than it takes is seen only as far as the motion shows it."""
    def keeps(k):
        try:
            one_verdict(raised(case, k), 0, raw, case)
        except ValueError as e:
            return str(e) not in ("acceleration over limit", "speed over limit", "ok, expected ErrorTrajectoryDuration")
        return True
    return first + min(bisect.bisect_left(range(first, CAP + 1), True, key=keeps), max(CAP - first, 0))


def least(case):
    """The least time under these limits, from below and to a relative 1e-20: None for an invalid input, INF past 7000 s."""
    if extended(case):
        return open_least(case)
    error, row, cap, top = problem(case)
    if error == stress.INVALID:
        return None
    if error == stress.check.TOO_LONG:
        return INF
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    d, dv = Q(pf) - Q(p0) if control == "position" else None, Q(vf) - Q(v0)
    if error == "ask":
        lo = pjgeneral_bounds((d, *map(Q, (v0, a0, vf, af)), cap, top, Q(j)))[0]
        return INF if lo > T_HI else lo
    compare = {"velocity": lambda t: cmp(t*Q(a), abs(dv)),
               "scurve": lambda t: compare_ramp_time(t, abs(dv), top, Q(j)),
               "velocity_state": lambda t: compare_velocity_state_time(t, Q(v0), Q(a0), Q(vf), Q(af), top, Q(j)),
               "position_state": lambda t: compare_position_state_time(t, d, Q(v0), Q(vf), cap, Q(a)),
               }.get(row, lambda t: compare_position_jerk_state_time(t, d, Q(v0), Q(vf), cap, top, Q(j)))
    return least_by(compare)


def least_by(compare):
    lo, hi = Q(0), T_HI
    while hi - lo > hi/2**70 + ETA:
        mid = (lo + hi)/2
        lo, hi = (mid, hi) if compare(mid) < 0 else (lo, mid)
    return lo


def open_least(case):
    """The same with an infinite limit and none of zero."""
    asked = open_problem(case)
    if isinstance(asked, str):
        return 0 if asked == open_limits.STILL else None
    motion = open_limits.problem(*asked)
    right = motion.expected()
    if right == open_limits.OPEN and case[0] == "position" and limit(asked[1][6]):  # a jump to the speed limit; a raise saves a detour of none
        T = abs(Q(case[4]) - Q(case[1]))/Q(asked[1][6])
        return INF if T > T_HI else T
    if right != "ok":
        return {stress.check.TOO_LONG: INF, open_limits.STILL: 0}.get(right)
    if isinstance(motion, open_limits.Jerk):
        return pjgeneral_bounds(motion.real())[0]
    return least_by(lambda t: motion.compare(t, motion.real_limit()))


def rounds_over(case):
    """Whether these limits may be refused as too long although the least time is at most 7000 s: the row
    `position_jerk_state` does so for a least time within a relative 2**-52 below, where its rounded phases add up to more
    (spec/library-and-online-loop.md, "The `7000 s` bound is not sharp on one row"). Such a refusal is a duration of
    infinity for the rule that raises limits."""
    if extended(case):
        return False
    error, row, cap, top = problem(case)
    if error is not None or row != "position_jerk_state":
        return False
    probe = (T_HI - ETA_STATE)/(1 + EPS_STATE)
    return compare_position_jerk_state_time(probe, Q(case[4]) - Q(case[1]), Q(case[2]), Q(case[5]), cap, top, Q(case[9])) < 0


SAVED = 1 + Q(1, 2**10)
NEAR, TINY = 1 + Q(1, 10**9), Q(1, 10**300)  # room for the errors of the solvers, underflow too, where two durations are compared


def verdict(case, code, raw):
    """Checks the status and the words of a trajectory, and that the limits are raised where a raise saves a detour, by no more
    than it takes. Returns (status, row, phases or None, duration or None)."""
    k = 0 if code else raise_of(case, raw)
    if not k:
        out = one_verdict(case, code, raw)
        if out[0] in ("ok", stress.check.TOO_LONG) and under_way(case):
            most = raised(case, CAP)
            quick, slow = least(most), INF if out[3] is None else out[3]
            require(quick is not None or not contained(most), "limits raised out of their range")
            require(quick == INF or not contained(most) or slow != INF and slow <= SAVED*quick*NEAR + TINY
                    or out[0] == stress.check.TOO_LONG and rounds_over(most), "a detour that a raise saves")
        return out
    require(k <= CAP, "limits raised past the cap")
    require(contained(raised(case, k)), "limits raised for a start that is not within them")
    out = one_verdict(raised(case, k), code, raw, case)
    fewer = raised(case, k - 1)
    slow, before = least(case), least(fewer) if contained(fewer) else INF
    require(slow is not None, "expected ErrorInvalidInput")
    require(slow == INF or SAVED*out[3] <= slow*NEAR + TINY or rounds_over(case), "limits raised without need")
    require(k == 1 or before == INF or slow != INF and SAVED*before*NEAR + TINY >= slow or contained(fewer) and rounds_over(fewer),
            "limits raised by more than it takes")
    SEEN["raised"] += 1
    return out


def applied(x, limit_):
    """The limit that applies to a current state x: raised to it where x is past it by no more than the tolerance."""
    return abs(x) if limit_ < abs(x) and abs(Q(x)) <= (1 + TAU)*Q(limit_) else limit_


def open_problem(case):
    """What spec/unlimited-and-zero-limits.md asks for: an error or "still", or (kind, numbers) for its own checker."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    if control == "velocity" and j == INF:
        if not all(map(math.isfinite, (p0, v0, vf))) or af != 0:
            return stress.INVALID
        return open_limits.STILL if v0 == vf else open_limits.STUCK if a == 0 else open_limits.OPEN
    ends = (p0, v0, vf, af) + ((a0,) if j < INF else ()) + ((pf,) if control == "position" else ())
    if not all(map(math.isfinite, ends)):
        return stress.INVALID
    if 0 not in (case[7:] if control == "position" else case[8:]):
        # With a zero limit a state past a limit has no motion, which the checker of the layer decides.
        speeds = [(vf, v0, v)] if control == "position" else []
        for target, current, top in speeds + ([(af, a0, a)] if j < INF else []):
            if top < INF and not (abs(target) <= top and abs(Q(current)) <= (1 + TAU)*Q(top)):
                return stress.INVALID
    top = applied(a0, a) if a < INF and j < INF else a  # without a jerk limit a0 is not read, and may be anything
    if control == "velocity":
        return "anyvelocity", (v0, a0, vf, af, top, j)
    cap = applied(v0, v) if v < INF else v
    if v < INF and limit(j):
        settled_ = abs(Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(j)))
        if Q(cap) < settled_ <= (1 + TAU)*Q(v):
            cap = float(settled_) if Q(float(settled_)) >= settled_ else up(float(settled_))
    return "anyposition", (p0, pf, v0, a0, vf, af, cap, a if j == INF else top, j)


def leap_verdict(case, status, raw, cap, fast):
    """Neither acceleration nor jerk limited, and the speed limit cap: the constant speed cap towards the target, reached and left by a jump."""
    _, p0, _, _, pf, vf, af, *_ = case
    way = Q(pf) - Q(p0)
    right = open_limits.RANGE if not limit(cap) else stress.check.TOO_LONG if abs(way) > T_HI*Q(cap) else "ok"
    require(status == right, f"{status}, expected {right}")
    if status != "ok":
        return status, None, None, None
    speed = vf if way == 0 else math.copysign(cap, way)
    T = Q(struct.unpack("d", struct.pack("Q", raw.words[9]))[0])
    want = (p0, speed, 0.0, pf, vf, af, 1.0, 0.0, 0.0, float(T), 0.0, 0.0, 0.0)
    require(within(Q(speed), fast), "speed over limit")
    require(raw.row == 2 and raw.flip == 0, "not the row of a constant speed")
    require(tuple(raw.words) == tuple(struct.unpack("Q", struct.pack("d", x))[0] for x in want), f"a word that is not that of the input: {list(raw.words)}, {want}")
    least = abs(way)/Q(cap)
    require(abs(T - least) <= least/2**52 + 3*ETA, f"{float(T)!r} is not the least time {float(least)!r}")
    return status, "leap", phases(case, raw, "position_state"), T


def followed(case, row, raw):
    """The case to sample the motion by: one with jumps of the speed begins with its own speed, not with that of the joint."""
    return (*case[:2], struct.unpack("d", struct.pack("Q", raw.words[1]))[0], *case[3:]) if row == "leap" else case


def open_verdict(case, code, raw, given=None):
    """`one_verdict` for a case with an infinite or a zero limit. The least time, and whether there is a motion at all, are decided
    by check_unlimited from the inputs alone."""
    status = NAMES.get(code, f"code {code}")
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    if code:
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
    asked = open_problem(case)
    motion = asked if isinstance(asked, str) else open_limits.problem(*asked)
    right = motion if isinstance(motion, str) else motion.expected()
    if right == open_limits.OPEN and control == "position" and v < INF:
        return leap_verdict(case, status, raw, asked[1][6], (given or case)[7])
    if code and isinstance(asked, tuple):
        open_limits.check_line(*asked, [status])
        return status, None, None, None
    if code or right not in ("ok", open_limits.STILL, open_limits.STEADY):
        require(status == right, f"{status}, expected {right}")
        return status, None, None, None
    w = [f for f in ctypes.cast(ctypes.byref(raw.words, 8*8), ctypes.POINTER(ctypes.c_double * 5)).contents]
    solved = right == "ok"
    row = {("velocity", True): "velocity", ("velocity", False): "velocity_state", ("position", True): "position_state",
           ("position", False): "position_jerk_general" if solved else "position_jerk_state"}[control, j == INF]
    names = "p0 v0 a0 pf vf af j lim".split()
    want = (p0, v0, 0.0 if j == INF else a0, pf if control == "position" else 0.0, vf, af, j if solved and j < INF else 1.0,
            a if solved and row == "position_state" else 0.0)
    for name, word, x in zip(names, raw.words, want):
        require(word == struct.unpack("Q", struct.pack("d", x))[0], f"the word {name} is not that of the input")
    fast, hard = (given or case)[7:9]
    if not solved:
        require(raw.flip == 0 and w[0] == w[2] == w[3] == w[4] == 0 and (w[1] == 0 or right == open_limits.STEADY), "phases where none belong")
        if isinstance(asked, tuple):
            open_limits.check_line(*asked, ["ok", right] + [repr(w[1])]*(right == open_limits.STEADY))
    elif row == "position_jerk_general":
        stands = (repr(open_limits.stand_in(x)) for x in asked[1][6:8])
        open_limits.check_line(*asked, ["ok", "jerk", "-1" if raw.flip else "1", *map(repr, w), *stands])
    else:
        require(w[3] == w[4] == 0, "phases that the row does not have")
        top = asked[1][-2 if control == "velocity" else -3]
        open_limits.check_line(*asked, ["ok", "rate", str(raw.flip), *map(repr, w[:3]), repr(open_limits.stand_in(top))])
    plan = phases(case, raw, row)
    T = sum(t for t, _, _ in plan)
    state = Q(p0), Q(v0), Q(0) if j == INF else Q(a0)
    for length, start, jerk in plan:
        require(length >= 0, "negative phase")
        begin = state if start is None else (state[0], state[1], start)
        state = advance(state, length, start, jerk)
        if not length:
            continue
        require(within(begin[2], hard) and within(state[2], hard), "acceleration over limit")
        require(j == INF or abs(jerk) <= Q(j), "jerk over limit")
        if control == "position":
            speeds = [begin[1], state[1]]
            if jerk and 0 < -begin[2]/jerk < length:
                speeds.append(begin[1] - begin[2]**2/(2*jerk))
            require(all(within(x, fast) for x in speeds), "speed over limit")
    if not solved:
        sizes = abs(Q(v0)) + abs(Q(vf))
        rooms = (0, abs(Q(vf) - Q(v0))/2**52 + 3*ETA*abs(Q(af)), sizes*T/2**50 + (sizes + 1)/2**1000) if T else (0, 0, 0)
        misses = state[2] - Q(af), state[1] - Q(vf), state[0] - Q(pf) if control == "position" else 0
        require(all(abs(miss) <= room for miss, room in zip(misses, rooms)), "ends off the target")
    return status, row, plan, T


def one_verdict(case, code, raw, given=None):
    """The checks of `verdict` for the answer of one solve under the limits of the case. The motion keeps to those of `given`."""
    if extended(case):
        return open_verdict(case, code, raw, given)
    status = NAMES.get(code, f"code {code}")
    error, row, cap, top = problem(case)
    bounds = None
    if error == "ask":
        exact = Q(case[4]) - Q(case[1]), *map(Q, (case[2], case[3], case[5], case[6])), cap, top, Q(case[9])
        bounds = pjgeneral_bounds(exact)
        if bounds[0] <= T_HI < bounds[1]:
            bounds = pjgeneral_bounds(exact, 4000)  # the square of the least number is 2^-2148
        require(not bounds[0] <= T_HI < bounds[1], "duration too close to 7000 s to decide")
        error = stress.check.TOO_LONG if bounds[0] > T_HI else None
    if code:
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
    if row == "position_jerk_state" and error is None and code == 2:
        # Rounded phases may add up to more than the cap, within the bound of T*.
        probe = (T_HI - ETA_STATE)/(1 + EPS_STATE)
        d = Q(case[4]) - Q(case[1])
        require(compare_position_jerk_state_time(probe, d, Q(case[2]), Q(case[5]), cap, top, Q(case[9])) < 0,
                "duration wrongly refused")
        return status, row, None, None
    # Past a jump of the least time a shorter motion may be answered for (check_time decides).
    near = error == stress.check.TOO_LONG and row in ("velocity_state", "position_state", "position_jerk_state",
                                                       "position_jerk_general")
    require(status == (error or "ok") or near and status == "ok", f"{status}, expected {error or 'ok'}")
    if code:
        return status, row, None, None
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    plan = phases(case, raw, row)
    check_words(case, raw, row)
    require(all(t >= 0 for t, _, _ in plan), "negative phase")
    T = sum(t for t, _, _ in plan)
    # The general solver's cap is on T*, so its rounded duration may pass 7000 s within its bound of T*.
    past = T_HI/2**52 + ETA/Q(j) if row == "position_jerk_general" else 0
    require(T <= T_HI + past, "duration over 7000 s")
    state = Q(p0), Q(v0), Q(0) if j == INF else Q(a0)
    most_a, most_v = allowances(row, case, cap, top)
    hard, fast = (given or case)[8], (given or case)[7]
    most_a = min(most_a, ROOM*Q(hard))
    for length, start, jerk in plan:
        begin = state if start is None else (state[0], state[1], start)
        state = advance(state, length, start, jerk)
        if not length:
            continue
        require(max(abs(begin[2]), abs(state[2])) <= most_a, "acceleration over limit")
        require(j == INF or abs(jerk) <= Q(j), "jerk over limit")  # and j is at most 2^-42 past the one given
        if control == "position":
            speeds = [begin[1], state[1]]
            if jerk and 0 < -begin[2]/jerk < length:
                speeds.append(begin[1] - begin[2]**2/(2*jerk))
            require(max(map(abs, speeds)) <= min(most_v, ROOM*Q(fast)), "speed over limit")
    names = zip("avp", (state[2] - Q(af), state[1] - Q(vf), state[0] - Q(pf) if control == "position" else Q(0)),
                end_room(row, case, T, cap, top))
    for name, miss, room in names:
        # The two rest-to-rest rows keep the position strictly under their bound.
        under = name == "p" and row == "position_jerk"
        require(room is None or abs(miss) < room + (0 if under else ETA*ETA), f"ends off the target {name}")
    check_time(row, case, T, cap, top, raw, bounds, plan, state)
    return status, row, plan, T


def check_sample(library, case, plan, row, raw, T, t):
    """One sample against the exact state and, apart from the model of the phases, against the limits."""
    code, got, used = library.sample(raw, t)
    if used > 1e-4:  # a page fault or another process, unless it stays that slow
        used = min(library.sample(raw, t)[2] for _ in range(5))
    expected = tuple(map(toward_zero, exact_state(case, plan, row, Q(t))))
    if None in expected:
        require(code == 1, f"sample({t!r}) overflows and returns {code}")
        return None, used
    require(code == 0 and got == expected, f"sample({t!r}) = {got}, code {code}, not {expected}")
    control, *_, af, v, a, _ = case
    require(within(Q(got[2]), a), f"sample({t!r}) is over the acceleration limit")
    if control == "position" and (t <= T or af == 0):
        require(within(Q(got[1]), v), f"sample({t!r}) is over the speed limit")
    return got, used


def check_grid(library, case, plan, row, raw, T, n=24):
    """Samples over the whole motion, held against each other: they move only as fast as the limits allow, also
    from phase to phase, and never back in a motion that has one direction."""
    control, p0, v0, _, pf, vf, _, _, a, j = case
    times, reached = {float(T*k/n) for k in range(n)}, Q(0)
    for length, _, _ in plan:
        reached += length
        end = float(reached)
        times |= {end, up(end), down(end) if end else 0.0}
    ahead = {"position": (0, pf, p0), "position_jerk": (0, pf, p0), "velocity": (1, vf, v0), "scurve": (1, vf, v0)}
    before, last = None, None
    for t in sorted(t for t in times if t < T):
        got, _ = check_sample(library, case, plan, row, raw, T, t)
        if got and last:
            dt, now = Q(t) - Q(before), tuple(map(Q, got))
            dp, dv, da = (y - x for x, y in zip(last, now))
            ep, ev, ea = (Q(math.ulp(float(x)) + math.ulp(float(y))) for x, y in zip(last, now))
            require(j == INF or abs(da) <= (1 + TAU)*Q(j)*dt + ea, f"the acceleration jumps before {t!r}")
            require(a == INF or abs(dv) <= ROOM*Q(a)*dt + ev, f"the velocity jumps before {t!r}")
            require(a == INF or abs(dp - last[1]*dt) <= ROOM*Q(a)*dt*dt/2 + ev*dt + ep, f"the position jumps before {t!r}")
            if row in ahead:
                k, goal, start = ahead[row]
                step = (dp, dv)[k]
                require(step*(goal - start) >= 0 if goal != start else step == 0, f"goes back before {t!r}")
        before, last = t, got and tuple(map(Q, got))


# ---- A start outside the limits (spec/start-outside.md)

def number(word):
    return struct.unpack("d", struct.pack("Q", word))[0]


RECOVERED = "recovered"
TOO_FAR = "a start too far outside"


def starts_outside(case):
    """Whether the start is the reason why `problem` refuses the case: everything else that is asked of the numbers holds. A target that
    cannot be reached from any state is refused by both."""
    control, p0, v0, a0, *rest = case
    return (refused(case) and math.isfinite(v0) and (case[-1] == INF or math.isfinite(a0))
            and not refused((control, p0, 0.0, 0.0, *rest)))


def refused(case):
    """Whether the case is an invalid input for a motion within the limits. With a zero limit a state past a limit is none: it has no motion."""
    if not extended(case):
        return problem(case)[0] == stress.INVALID
    asked = open_problem(case)
    motion = asked if isinstance(asked, str) else open_limits.problem(*asked)
    return (motion if isinstance(motion, str) else motion.expected()) == stress.INVALID


def stood(case):
    """What the way back is asked for (point 11 of spec/start-outside.md): without a speed limit only the acceleration comes back, and
    without an acceleration limit it takes the largest number below 1e9."""
    control, *middle, v, a, j = case
    return ("velocity" if v == INF else control, *middle, v, min(a, open_limits.INSTEAD), j)


def times_back(case):
    """The ramp and the hold of the fastest way back within the limits, to a relative 1e-9, or None in a narrow speed range, where another
    one is answered."""
    control, _, v0, a0, _, _, _, v, a, j = case
    if control == "velocity":
        return (abs(Q(a0)) - Q(a))/Q(j), Q(0)
    if j == INF:
        return Q(0), (abs(Q(v0)) - Q(v))/Q(a)
    state = tuple(map(Q, (v0, a0, -v, v, -a, a, j)))
    if not check_recovery.wide(*state[2:]):
        return None
    r, x, h = check_recovery.falling(*state) or check_recovery.falling(*check_recovery.mirror(*state))
    scale = 2**(max(0, 400 - (x.numerator.bit_length() - x.denominator.bit_length())) + 400) if x else 1
    return r + Q(math.isqrt(x.numerator*scale*scale//x.denominator), scale), h


def narrower(case):
    """The case with the most acceleration that is of use in its speed range, which is what the way back is planned with there."""
    *rest, v, a, j = case
    return (*rest, v, min(a, 2*math.sqrt(j)*math.sqrt(v)*(1 - 1e-12)), j)


def seconds_back(case):
    """The least time back within the limits, or None as above."""
    times = times_back(case)
    return None if times is None else sum(times)


def left_over(case):
    """What the rounding of the times of the way back can leave at its end, as a share of what the spec allows (`Fine`, point 5 of
    spec/start-outside.md): a start for which it is above 1 is refused."""
    control, *_, v, a, j = case
    times = times_back(case)
    if times is None:
        case = narrower(case)
        a, times = case[8], times_back(case)
    (d1, d2), gap, part = times, check_recovery.gap, Q(1, 2**20)
    if control == "velocity":
        return Q(j)*gap(d1)/(Q(a)*part)
    if j == INF:
        return Q(a)*gap(d2)/(Q(v)*part)
    slip = Q(j)*gap(d1)
    return max(slip/(Q(a)*part), ((Q(a) + 2*slip)*(2*gap(d1) + gap(d2)) + slip*d2)/(Q(v)*part))


def long_back(case):
    """Whether the way back alone takes more than 7000 s, which is said before anything about the target."""
    if not all(map(math.isfinite, case[4:5]*(case[0] == "position"))):
        return False
    case = stood(case)
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    position, jerk = control == "position", j != INF
    if not (all(map(math.isfinite, [p0, v0, vf, af] + [pf]*position + [a0]*jerk)) and all(map(limit, [a] + [v]*position + [j]*jerk))):
        return False
    back = seconds_back(case) if cause(case) and outside(case) else 0
    if back is None:
        back = seconds_back(narrower(case))
    return back > T_HI


def outside(case):
    """Whether the state itself is past a limit, whatever the target is."""
    control, p0, v0, a0, *rest = case
    return refused((control, p0, v0, a0, p0, 0.0, 0.0, *rest[3:]))


class Onward:
    """The library, for a main part that is there already."""

    def __init__(self, library, raw):
        self.raw, self.sample, self.duration = raw, library.sample, library.duration

    def plan(self, case):
        return 0, self.raw, 0.0


def landed(case):
    """About the case from the state in which its way back ends, or None in a narrow speed range."""
    control, p0, v0, a0, *_, v, a, j = asked = stood(case)
    times = times_back(asked)
    if times is None:
        return None
    d1, d2 = times
    if control == "position" and j == INF:
        s = -1 if v0 > 0 else 1
        return (case[0], float(Q(p0) + Q(v0)*d2 + s*Q(a)*d2*d2/2), math.copysign(v, v0), 0.0, *case[4:])
    s = -1 if control == "velocity" and a0 > 0 or control == "position" and check_recovery.falling(*map(Q, (v0, a0, -v, v, -a, a, j))) else 1
    a1, v1 = Q(a0) + s*Q(j)*d1, Q(v0) + Q(a0)*d1 + s*Q(j)*d1*d1/2
    p1 = Q(p0) + Q(v0)*d1 + Q(a0)*d1*d1/2 + s*Q(j)*d1**3/6 + v1*d2 + a1*d2*d2/2
    a1, v1 = max(-Q(a), min(Q(a), a1)), v1 + a1*d2
    return (case[0], float(p1), float(max(-Q(v), min(Q(v), v1)) if control == "position" else v1), float(a1), *case[4:])


def speeds_meet(given, onward, end, over):
    """Whether the main part may move with the speed `onward` after a way back that ends at the speed `end`. Without an
    acceleration and a jerk limit the speed changes at once, and the words of the main part hold the speed that it moves
    with."""
    if given[8] == INF and given[9] == INF:
        return True
    return abs(Q(onward) - end) <= over + abs(end)/2**52 + Q(1, 10**300)


def check_outside(library, case, code, raw, rng):
    """Checks both parts of a motion that starts outside the limits, and the step between them."""
    given, case = case, stood(case)
    if code == 8 or code == 2 and extended(given) and not long_back(given):
        # The main part is refused, as it is alone.
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
        onward = landed(given)
        if onward is not None and not starts_outside(onward):
            require(check_case(library, onward, rng)[0] == NAMES[code], "a start outside is refused, and its main part is not")
        return NAMES[code], None, None
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    back = seconds_back(case)
    near = Q(1, 10**9)
    share = left_over(case)
    if code == 1:
        require(share > 1 - near, "a start outside is refused as invalid")
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
        return TOO_FAR, None, None
    require(code == 2 or share < 1 + near, "a start too far outside is planned")
    if code:
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
        if back is not None and back <= T_HI*(1 - near):
            # Then the main part is too long: at the speed limit, or by the change of speed that velocity control asks for.
            # The position between the parts is rounded, which is far where the positions are huge.
            speeds, way = abs(Q(vf)) + abs(Q(v0)) + 2*Q(v), abs(Q(pf) - Q(p0)) + 2*Q(math.ulp(p0))
            if control == "velocity":
                speeds += (abs(Q(a0)) + Q(a))*(back + 1)
                least = speeds/Q(a) + 4*Q(a)/Q(j)
            else:
                peak = speeds + (0 if j == INF else (abs(Q(a0)) + Q(a))**2/Q(j))
                ramps = peak/Q(a) + (0 if j == INF else 2*Q(a)/Q(j) + 2*peak/min(Q(a), Q(4) * Q(v) * Q(j) / Q(a)))
                least = (way + peak*(back + 2*ramps))/Q(v) + 4*ramps
            require(least >= T_HI/4, "a start outside is refused for its duration")
        return stress.check.TOO_LONG, None, None
    require(raw.lead == (2 if control == "position" and j == INF else 1), "no way back")
    way = [number(w) for w in raw.way]
    start_a = 0.0 if j == INF else a0
    require(way[:2] == [p0, v0] and way[2] == start_a, "the way back starts elsewhere")
    require(way[3] == (a if raw.lead == 2 else j), "the rate of the way back")
    d1, d2 = map(Q, way[4:])
    seam = d1 + d2
    require(d1 >= 0 and d2 >= 0 and seam <= T_HI, "the length of the way back")
    if back is not None:
        require(abs(seam - back) <= near*near*back + Q(2, 10**300) + back/2**51, "not the least time back")
    sign = -1 if raw.down else 1

    def on_way(t):
        if raw.lead == 2:
            return Q(p0) + Q(v0)*t + sign*Q(a)*t*t/2, Q(v0) + sign*Q(a)*t, sign*Q(a)
        ramp, hold = min(t, d1), max(t - d1, Q(0))
        jerk = sign*Q(j)
        a1, v1 = Q(a0) + jerk*ramp, Q(v0) + Q(a0)*ramp + jerk*ramp**2/2
        p1 = Q(p0) + Q(v0)*ramp + Q(a0)*ramp**2/2 + jerk*ramp**3/6
        return p1 + v1*hold + a1*hold**2/2, v1 + a1*hold, a1

    # The step between the parts.
    end, onward = on_way(seam), tuple(map(number, raw.words[:3]))
    slow, over = min(Q(a), Q(narrower(case)[8])) if back is None else Q(a), Q(0)
    e = Q(1, 2**50)
    if raw.lead == 2:
        slip, over = Q(0), Q(a)*check_recovery.gap(d2)
    else:  # `slip` and the most that `tol` can be, of spec/recovery-1dof.md
        slip = Q(j)*check_recovery.gap(d1)
        over = (slow + 2*slip)*(2*check_recovery.gap(d1) + check_recovery.gap(d2)) + slip*d2 if control == "position" else 0
    fast = abs(Q(v0)) + (Q(v) if control == "position" else 0) + (0 if j == INF else (abs(Q(a0)) + Q(a))**2/Q(j))
    require(abs(Q(onward[0]) - end[0]) <= e*(abs(end[0]) + fast*seam) + Q(1, 10**300), "the position jumps")
    require(speeds_meet(given, onward[1], end[1], over), "the speed jumps")
    require(j == INF or abs(Q(onward[2]) - end[2]) <= slip + abs(end[2])/2**52 + Q(1, 10**300), "the acceleration jumps")

    # The main part is the answer for its own start, which is within the limits.
    main = motion._Trajectory(raw.row, raw.flip, raw.words)
    rest = (given[0], *onward, *given[4:])
    require(abs(onward[1]) <= v or control == "velocity", "the main part starts past the speed limit")
    require(j == INF or abs(onward[2]) <= a, "the main part starts past the acceleration limit")
    status, row, T, _, _ = check_case(Onward(library, main), rest, rng)
    require(status == "ok", f"the main part is {status}")
    plan, rest = phases(rest, main, "position_state" if row == "leap" else row), followed(rest, row, main)
    code, seconds = library.duration(raw)
    require(code == 0 and seconds == upward(seam + T), "the duration of both parts, rounded up")
    require(upward(seam) <= seconds, "the way back is longer than both parts")
    total = toward_zero(seam)
    for t in (0.0, total, up(total), total*rng.random(), total*rng.random(), seconds*rng.random(), seconds, seconds + 1):
        at = Q(t)
        exact = on_way(at) if at < seam else exact_state(rest, plan, row, at - seam)
        code, got, _ = library.sample(raw, t)
        require(code == 0 and got == tuple(map(toward_zero, exact)), f"the sample at {t!r}")
    return RECOVERED, seam + T, seam


def check_case(library, case, rng, times=6):
    """Raises ValueError where the library breaks its spec. Returns (status, row, seconds, plan time, sample time)."""
    code, raw, spent = library.plan(case)
    if starts_outside(case):
        status, T, _ = check_outside(library, case, code, raw, rng)
        return status, None, T, spent, 0.0
    if code == 2 and refused(case) and long_back(case):
        require(all(word == MARK for word in (raw.row, raw.flip, *raw.words)), "an error wrote to the output")
        return stress.check.TOO_LONG, None, None, spent, 0.0
    require(code or not (raw.lead or raw.down or any(raw.way)), "a way back from a start within the limits")
    status, row, plan, T = verdict(case, code, raw)
    if plan is None:
        return status, row, None, spent, 0.0
    case = followed(case, row, raw)
    code, seconds = library.duration(raw)
    require(code == 0 and seconds == toward_zero(T), f"duration {seconds!r}, not {float(T)!r} rounded toward zero")
    ends, reached = [], Q(0)
    for length, _, _ in plan:
        reached += length
        ends.append(float(reached))
    probes = [0.0, seconds, up(seconds), seconds*rng.random(), seconds*rng.random(), 5e-324,
              seconds + 10**rng.uniform(-9, 9), rng.choice(ends)]
    near = rng.choice(ends)
    probes += [up(near), down(near) if near else 0.0]
    slowest = max(check_sample(library, case, plan, row, raw, T, t)[1]
                  for t in rng.sample(probes, min(times, len(probes))))
    if rng.random() < 1/16:
        check_grid(library, case, plan, row, raw, T)
    return status, row, T, spent, slowest


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def as_library(rng, program, kind, x):
    """A solver's case as a library input, often moved away from the origin."""
    p0 = 0.0
    if program == "velocity":
        return ("velocity", p0, x[0], 0.0, 0.0, x[1], 0.0, 1.0, x[2], INF)
    if program == "scurve":
        return ("velocity", p0, x[0], 0.0, 0.0, x[1], 0.0, 1.0, x[2], x[3])
    if program == "velocity_state":
        return ("velocity", p0, x[0], x[1], 0.0, x[2], x[3], 1.0, x[4], x[5])
    if program == "position":
        d, v0, a0, vf, af, v, a, j = x[0]*rng.choice((-1, 1)), 0.0, 0.0, 0.0, 0.0, x[1], x[2], INF
    elif program == "position_jerk":
        d, v0, a0, vf, af, v, a, j = x[0]*rng.choice((-1, 1)), 0.0, 0.0, 0.0, 0.0, x[1], x[2], x[3]
    elif program == "position_state":
        d, v0, vf, v, a = x
        a0 = af = 0.0
        j = INF
    elif program == "position_jerk_state":
        d, v0, vf, v, a, j = x
        a0 = af = 0.0
    else:
        d, v0, a0, vf, af, v, a, j = x
    if rng.random() < .5:
        p0 = rng.choice((rng.uniform(-10, 10), float(rng.randrange(-100, 100)),
                         rng.uniform(-1, 1)*10.0**rng.randint(2, 18), d, -d, rng.choice(stress.SPECIAL)))
    if rng.random() < .1:  # far smaller than d, so that pf - p0 is no binary64 number
        p0 = d*rng.uniform(-1, 1)*2.0**-rng.randint(1, 40)
    return ("position", p0, v0, a0, p0 + d, vf, af, v, a, j)


def past_ramp(rng, case):
    """The case with its target where a caller computes the direct motion to end, a few units in the last place off:
    next to a jump of T* where the ends move the same way."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    if not all(map(math.isfinite, case[1:9])) or not a > 0 or not j > 0:
        return case
    if control == "velocity":
        a0, af = (math.copysign(x or a/3, a0 or 1.0) for x in (a0, af))
        vf = v0 + (a0 + af)/2*(abs(af - a0)/j)
    elif j == INF or a0 == af == 0:
        v0, vf = (math.copysign(x or v/3, v0 or 1.0) for x in (v0, vf))
        gap = abs(vf - v0)
        pf = p0 + (v0 + vf)/2*(gap/a if j == INF else 2*math.sqrt(gap/j) if gap*j <= a*a else gap/a + a/j)
    else:
        exact = tuple(map(Q, (0.0, v0, a0, vf, af, v, a, j)))
        found = list(pjgeneral_jumps(exact)) if stress.error_of("position_jerk_general", "pjgeneral", tuple(map(float, exact))) is None else []
        if found:
            pf = float(Q(p0) + rng.choice(found)[1])
    for _ in range(rng.randrange(4)):
        if control == "velocity":
            vf = rng.choice((up, down))(vf)
        else:
            pf = rng.choice((up, down))(pf)
    return control, p0, v0, a0, pf, vf, af, v, a, j


def two_ends(rng):
    """A small difference of two ends that may be large, next to the direct motion or to 0, for each moving-state solver."""
    def limit_():
        return rng.choice((9.99e8, down(1e9), 1e-6, 2.0**29, 2.0**-19, 1.0, 10**rng.uniform(-6, 9)))

    def speed(top):
        return rng.choice((5e-324, 5e-324*rng.randrange(1, 99), 2.0**-1022, 1e-100, 1e-12*top, 1e-3*top, top/4,
                           top*10**rng.uniform(-320, 0), top*10**rng.uniform(-9, 0)))

    way = rng.choice((-1, 1))
    v, a, j = limit_(), limit_(), limit_()
    program = rng.choice(("velocity_state", "position_state", "position_jerk_state", "position_jerk_general"))
    top, slope, bend = (a, j, None) if program == "velocity_state" else (v, a, j)
    b = speed(top)
    # The least jump that counts: the ratio of the ends is about 2^12.
    c = rng.choice((b, up(b), b*2, b*rng.uniform(1, 10), b*2.0**rng.uniform(11, 13), b*10**rng.uniform(0, 6), speed(top)))
    b, c = (way*min(x, top) for x in rng.sample((b, c), 2))
    if program in ("velocity_state", "position_state"):
        ramp = (Q(b) + Q(c))/2*abs(Q(c) - Q(b))/Q(slope)
    else:
        gap = abs(Q(c) - Q(b))
        t = gap/Q(slope) + Q(slope)/Q(bend) if gap*Q(bend) > Q(slope)**2 else Q(2*math.sqrt(gap/Q(bend)))
        ramp = (Q(b) + Q(c))/2*t
    a0 = af = 0.0
    if program == "position_jerk_general" and rng.random() < .7:  # small accelerations at the ends too
        a0, af = (rng.choice((-1, 0, 1))*min(a, math.sqrt(abs(x)*bend))*rng.choice((1, 1e-3, rng.random())) for x in (b, c))
        found = [e for _, e in pjgeneral_jumps(tuple(map(Q, (0.0, b, a0, c, af, v, a, j))))]
        ramp = rng.choice(found) if found else ramp
    size = abs(float(ramp))
    start = rng.choice((0.0, size, size*2.0**rng.uniform(0, 60), 2.0**rng.randint(-1074, 60), 10**rng.uniform(-320, 18)))
    start = min(start, 2.0**60)*rng.choice((-1, 1))
    end = float(Q(start) + rng.choice((ramp, ramp, ramp, 0, -ramp)))
    if rng.random() < .5:  # as far off as the tolerance reaches, or a few times that
        end = float(Q(end) - way*(abs(Q(start)) + abs(Q(end)))/2**49*Q(4**rng.uniform(-4, 1)))
    else:
        for _ in range(rng.choice((0, 1, 1, 2, 3, 9))):
            end = rng.choice((up, down))(end)
    if program == "velocity_state":
        return "velocity", 0.0, start, b, 0.0, end, c, 1.0, a, j
    return "position", start, b, a0, end, c, af, v, a, INF if program == "position_state" else j


def bits(rng):
    """Any binary64 number, NaN with a payload, infinities and subnormals too."""
    return struct.unpack("d", struct.pack("Q", rng.choice((
        rng.getrandbits(64), rng.getrandbits(52), 0x7ff << 52 | rng.getrandbits(52), 0x7ff << 52, 0xfff << 52,
        1 << 63, 1 << 63 | rng.getrandbits(52)))))[0]


def replanned(library, case, rng):
    """The case that a caller gives next: from a sample of the plan to the same target, or None."""
    code, raw, _ = library.plan(case)
    if code:
        return None
    T = library.duration(raw)[1]
    t = rng.choice((1e-3, T*rng.random(), T*(1 - 10**rng.uniform(-12, -1)), down(T) if T else 0.0, T))
    code, state, _ = library.sample(raw, t)
    if code:
        return None
    return (case[0], *state, *case[4:])


def draw(rng, n, ends=False):
    if ends:
        return [two_ends(rng) for _ in range(n)]
    names = ("velocity", "scurve", "velocity_state", "position", "position_jerk", "position_state",
             "position_jerk_state", "position_jerk_general", "position_jerk_general")
    out = []
    while len(out) < n:
        program = rng.choice(names)
        for kind, x in rng.sample(rows := stress.seeds(program, rng, 64), min(32, len(rows))):
            case = as_library(rng, program, kind, x)
            how = rng.random()
            if how < .03:
                case = list(case)
                for _ in range(rng.choice((1, 1, 2))):
                    case[rng.randrange(1, 10)] = bits(rng)
                case = tuple(case)
            elif how < .35:
                case = (case[0], *stress.mutate(rng, case[1:]))
            elif how < .45:
                case = past_ramp(rng, case)
            elif how < .55:  # a state on or just past a limit, as a replanning loop gives it
                control, p0, v0, a0, pf, vf, af, v, a, j = case
                if rng.random() < .05:  # a limit at the top of the range
                    v = 1e9*(1 - 10**rng.uniform(-16, -11))
                past = 1 + rng.choice((0.0, 2.0**-52, 5e-13, 1e-12, 1.0001e-12, 1e-11))
                side = rng.choice((-1, 1))
                if rng.random() < .5 or j == INF:
                    v0, a0 = side*v*past, rng.choice((0.0, a0 if v0*a0 < 0 else -a0))
                else:
                    a0 = side*a*past
                    room = v - a0*a0/(2*j)
                    v0 = side*room*rng.choice((1.0, past, rng.uniform(-1, 1)))
                case = (control, p0, v0, a0, pf, vf, af, v, a, j)
            out.append(case)
    return out[:n]


def ruckig_line(i, case):
    control, *x = case
    return f"{i} modes 1 {control} Time - " + " ".join(map(repr, x))


def work(path, ruckig, seed, until, mark, results, ends=False):
    rng, library = random.Random(seed), Library(path)
    tally, found, slow = Counter(), {}, {}

    def note(name, case, detail):
        tally[name] += 1
        if len(found.setdefault(name, [])) < KEEP:
            found[name].append({"case": case, "detail": detail})

    while time.time() < until:
        batch, seen = draw(rng, 100, ends), {}
        for i, case in enumerate(batch):
            text = repr(case).encode()[:500]
            mark[:512] = text.ljust(512)
            signal.alarm(30)
            tally["cases"] += 1
            try:
                status, row, T, planned, sampled = check_case(library, case, rng)
            except (ValueError, OverflowError, ZeroDivisionError) as error:
                note(f"FAIL {error}"[:70], case, str(error))
                continue
            finally:
                signal.alarm(0)
            seen[str(i)] = status, T
            tally["nearby answers"] = SEEN["nearby"]
            if i < 100 and status == "ok" and rng.random() < .25 and (later := replanned(library, case, rng)):
                batch.append(later)
            if case[0] == "position" and status == "ok" and not exact_float(Q(case[4]) - Q(case[1])):
                tally["ok, pf - p0 not exact"] += 1
            tally[f"{status} {row or ''}".strip()] += 1
            for name, spent in ((f"plan {row}", planned), ("sample", sampled)):
                kept = slow.setdefault(name, [])
                if len(kept) < 5 or spent > kept[-1][0]:
                    kept.append((spent, case))
                    kept.sort(key=lambda x: x[0], reverse=True)
                    del kept[5:]
        if not ruckig:
            continue
        theirs, gone, _ = stress.answers(ruckig, [ruckig_line(i, c) for i, c in enumerate(batch)
                                                  if all(map(math.isfinite, c[1:9]))], 3)
        for i, why in gone.items():
            note(f"Ruckig: {why}", batch[int(i)], why)
        for i, tokens in theirs.items():
            if i not in seen or extended(batch[int(i)]):  # check_unlimited.py compares those, by their ends too
                continue
            (status, T), case, t = seen[i], batch[int(i)], float(tokens[1])
            if int(tokens[0]) < 0 or not math.isfinite(t):
                tally["Ruckig: no answer"] += 1
            elif status == RECOVERED:
                tally["recovered: Ruckig is " + ("quicker" if Q(t) < T*(1 - Q(1, 10**6)) else "not quicker")] += 1
            elif status != "ok":
                if t <= T_HI:
                    if status == stress.check.INVALID:
                        why = cause(case)
                    else:
                        why = "T* is over 7000 s, " + ("Ruckig says 0" if t == 0 else "Ruckig rounds it to 7000"
                                                       if t > 6999.99999 else "Ruckig is under it")
                    if why.startswith("settled"):
                        why += f", a motion exists: {exists(library, case)}"
                    note(f"only Ruckig answers: {why}", case, " ".join(tokens[:6]))
            elif Q(t) < T*(1 - Q(1, 10**9)) - Q(1, 10**12):
                note("Ruckig is quicker", case, f"{float(T)!r} against {' '.join(tokens[:6])}")
            elif Q(t) > T*(1 + Q(1, 10**9)) + Q(1, 10**12):
                tally["Ruckig is slower"] += 1
            else:
                tally["same duration as Ruckig"] += 1
    signal.alarm(0)
    # Time the slowest again, alone: the first time holds page faults and other processes.
    again = {name: [(min(library.plan(case)[2] for _ in range(5)) if name != "sample" else spent, case)
                    for spent, case in kept] for name, kept in slow.items()}
    results.put((tally, found, again))


# ---------------------------------------------------------------------------
# A control loop, as a caller of the library writes it
# ---------------------------------------------------------------------------

CYCLE = 1e-3


def ordinary(rng):
    """A move of a robot joint: decimals of a few digits, states within the limits."""
    v, a = (float(f"{10**rng.uniform(*x):.2g}") for x in ((-1, 1), (0, 2)))
    j = INF if rng.random() < .2 else float(f"{10**rng.uniform(1, 4):.2g}")
    p0, pf = (round(rng.uniform(-3, 3), 3) for _ in range(2))
    control = "velocity" if rng.random() < .1 else "position"
    states = []
    for _ in range(2):
        acc = 0.0 if j == INF or rng.random() < .6 else round(rng.uniform(-a, a), 2)
        room = v - acc*acc/(2*j)
        states.append((0.0, 0.0) if rng.random() < .5 or room <= 0 else (round(room*rng.uniform(-.99, .99), 3), acc))
    case = (control, p0, *states[0], pf, *states[1], v, a, j)
    return case if problem(case)[0] in (None, "ask") else ordinary(rng)


def after(library, case):
    """The case one cycle later and the time that the plan leaves, or None where there is no such cycle."""
    code, raw, _ = library.plan(case)
    if code or (left := library.duration(raw)[1] - CYCLE) <= 0:
        return None
    return (case[0], *library.sample(raw, CYCLE)[1], *case[4:]), left


def growth(library, case):
    """How much longer than the rest of the plan the next plan takes. Infinite where it is refused."""
    if (step := after(library, case)) is None:
        return 0.0
    code, raw, _ = library.plan(step[0])
    return INF if code else library.duration(raw)[1] - step[1]


def shortest(case, holds):
    """The case with as few digits as `holds` allows, field by field."""
    def size(x):
        return {0.0: 0, 1.0: 1}.get(x, len(repr(x)))

    case, changed = tuple(case), True
    while changed:
        changed = False
        for i in range(1, len(case)):
            if not math.isfinite(case[i]):
                continue
            for x in (0.0, 1.0, *(float(f"{case[i]:.{n}g}") for n in range(1, 17))):
                if size(x) < size(case[i]) and holds(new := (*case[:i], x, *case[i+1:])):
                    case, changed = new, True
                    break
    return case


def loop(path, ruckig, seed, until, results):
    rng, library, tally, found = random.Random(seed), Library(path), Counter(), {}
    pending = []

    def note(name, case, detail):
        tally[name] += 1
        kept = found.setdefault(name, [])
        kept.append({"case": case, "detail": detail})
        kept.sort(key=lambda x: len(repr(x["case"])))
        del kept[KEEP:]

    def compare():
        theirs, _, _ = stress.answers(ruckig, [ruckig_line(i, c) for i, (c, _, _) in enumerate(pending)], 30)
        for i, tokens in theirs.items():
            case, mine, left = pending[int(i)]
            solved = int(tokens[0]) >= 0 and math.isfinite(float(tokens[1]))
            t = float(tokens[1])
            also = " where the library refuses" if mine is None else ""
            tally[f"Ruckig {'plans' if solved else 'refuses'}{also}"] += 1
            if not solved:
                note("Ruckig refuses a state", case, tokens[0])
            elif t > left + CYCLE:
                note("Ruckig: remaining time grows by a cycle or more, same state", case, f"{t!r} after {left!r}")
            if solved and mine is not None and t < mine*(1 - 1e-9) - 1e-9:
                note("Ruckig is quicker", case, f"{t!r} against {mine!r}")
        pending.clear()

    while time.time() < until:
        case = ordinary(rng)
        code, raw, _ = library.plan(case)
        require(code == 0, f"an ordinary move is refused: {case}")
        tally["moves"] += 1
        first = left = library.duration(raw)[1]
        ahead, steps = 1, 0
        kind = "rest" if case[5] == case[6] == 0 else "a moving target"
        tally[f"moves to {kind}"] += 1
        while left > CYCLE and time.time() < until:
            state = library.sample(raw, ahead*CYCLE)[1]
            before, case = case, (case[0], *state, *case[4:])
            left -= CYCLE
            code, new, _ = library.plan(case)
            steps += 1
            seconds = None if code else library.duration(new)[1]
            pending.append((case, seconds, left))
            if rng.random() < 1/200:
                tally["steps checked exactly"] += 1
                try:
                    check_case(library, case, rng)
                except (ValueError, OverflowError, ZeroDivisionError) as error:
                    note(f"FAIL {error}"[:70], case, str(error))
            if code:  # keep the old plan, one cycle further on
                note(f"refused: {cause(case) if code == 1 else 'duration'}", case, f"{left!r} s left, from {before}")
                ahead += 1
                continue
            grown = seconds - left
            for size in (1e-9, 1e-6, CYCLE, 1e-1):
                if grown > size:
                    tally[f"to {kind}: remaining time grows by more than {size:g} s"] += 1
            if grown > 1e-6:
                note(f"to {kind}: grows", case, f"{seconds!r} after {left!r}, from {before}")
            raw, left, ahead = new, seconds, 1
            if steps > 3*first/CYCLE + 100:
                note(f"to {kind}: does not arrive", case, f"{steps} cycles, first plan {first!r} s")
                break
        tally["steps"] += steps
        if ruckig and len(pending) > 5000:
            compare()
    results.put((tally, found, {}))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("library")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--ruckig")
    parser.add_argument("--out")
    parser.add_argument("--loop", action="store_true", help="a control loop instead of single cases")
    parser.add_argument("--two-ends", action="store_true", help="attack the tolerance at a jump of the least time")
    args = parser.parse_args()
    tally, found, slow, lost = Counter(), {}, {}, []
    results, until = multiprocessing.Queue(), time.time() + args.seconds
    with tempfile.TemporaryFile() as stream:
        stream.truncate(4096*args.jobs)
        marks = [mmap.mmap(stream.fileno(), 4096, offset=4096*k) for k in range(args.jobs)]
        workers = [multiprocessing.Process(
            target=loop if args.loop else work,
            args=(args.library, args.ruckig, f"library/{args.seed}/{k}", until, *([] if args.loop else [marks[k]]),
                  results, *([args.two_ends] if not args.loop else [])))
            for k in range(args.jobs)]
        for worker in workers:
            worker.start()
        done = 0
        while done < args.jobs - len(lost):
            try:
                t, f, s = results.get(timeout=1)
            except Exception:
                lost = [k for k, worker in enumerate(workers) if worker.exitcode not in (None, 0)]
                continue
            done += 1
            tally += t
            for name, rows in f.items():
                found[name] = (found.get(name, []) + rows)[:KEEP]
            for name, rows in s.items():
                slow[name] = sorted(slow.get(name, []) + rows, key=lambda x: x[0], reverse=True)[:5]
        for worker in workers:
            worker.join()
        for k in lost:
            tally["FAIL worker died"] += 1
            found.setdefault("FAIL worker died", []).append(
                {"case": marks[k][:512].decode().strip(), "detail": f"exit code {workers[k].exitcode}"})
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"library seed {args.seed}: {tally['steps' if args.loop else 'cases']} cases, {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for row in found.get(name, [])[:2]:
            print(f"             {row['case']} -> {row['detail']}"[:500])
    for name, rows in sorted(slow.items()):
        print(f"  slowest {name}: {1e6*rows[0][0]:.1f} us {rows[0][1]}")
    if args.out:
        Path(args.out).write_text(json.dumps({"seed": args.seed, "tally": tally, "found": found, "slow": slow},
                                             indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
