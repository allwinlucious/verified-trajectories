"""Stress the shared library through python/motion's C interface: every answer checked in exact arithmetic.

    python tests/stress_library.py LIBRARY [--seconds 50] [--jobs 4] [--seed 1] [--ruckig HARNESS] [--out FILE]

The model here is written from "The first version" of spec/library-and-online-loop.md. For each input it says which
error is due, reads the phases off the trajectory's words, and checks in rational arithmetic: the limits at every
time, the end state against the table of the row that answered, the duration against the least time under the
effective limits, and that `sample` and `duration` return the exact values rounded toward zero, at the ends of the
phases, a unit in the last place around them, at random times and past the end.

A crash or a call of more than 30 s kills the worker, and the report names the input it was on.
"""
import argparse
import ctypes
import json
import math
import mmap
import multiprocessing
import random
import signal
import sys
import tempfile
import time
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

import stress  # noqa: E402
from common import (EPS, ETA, EPS_STATE, ETA_STATE, L_LO, T_HI, WIDE_L_HI, check_optimal,  # noqa: E402
                    compare_position_jerk_state_time, compare_position_jerk_time, compare_position_state_time,
                    compare_ramp_time, compare_velocity_state_time, down, pjgeneral_bounds, pjgeneral_within, require, up)

INF, NAN = math.inf, math.nan
TAU = Q(1, 10**12)
ROOM = 1 + 2*TAU
MAX = Q(sys.float_info.max)
NAMES = {0: "ok", 1: "ErrorInvalidInput", 2: "ErrorTrajectoryDuration"}
KEEP = 12


def limit(x):
    return math.isfinite(x) and L_LO <= Q(x) < WIDE_L_HI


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
        row = "position" if v0 == vf == 0 and exact_float(d) else "position_state"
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


def phases(case, raw, row):
    """The motion's phases as (seconds, acceleration it starts at or None to go on, jerk)."""
    w = [Q(f) for f in ctypes.cast(ctypes.byref(raw.words, 8*8), ctypes.POINTER(ctypes.c_double * 5)).contents]
    jerk, lim = (Q(f) for f in ctypes.cast(ctypes.byref(raw.words, 6*8),
                                           ctypes.POINTER(ctypes.c_double * 2)).contents)
    s = -1 if raw.flip else 1
    want = {"velocity": 0, "velocity_state": 1, "position_state": 2, "position_jerk_general": 3,
            "position_jerk": 4, "position_jerk_state": 4, "position": 5, "scurve": 6}[row]
    require(raw.row == want, f"row {raw.row} answered, not {want} ({row})")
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
        return Q(0), 8*e*abs(Q(vf) - Q(v0)) + Q(1, 2**900), None
    if row == "velocity_state":
        return 2*e*top, 4*e*top*T + 8*ETA*max(1, top), None
    d = abs(Q(pf) - Q(p0))
    if row == "position":
        return None, Q(0), max(Q(1, 10**8), 6*e*d)
    if row == "position_state":
        return None, 2*e*cap, 4*e*cap*T + 8*ETA*max(1, cap)
    if row == "position_jerk":
        return Q(0), Q(0), max(Q(1, 10**8), 4*e*d)
    if row == "position_jerk_state":
        return Q(0), 8*e*cap + 10**7*ETA*max(1, cap), 8*e*cap*T + 8*ETA*max(1, cap)
    return Q(0), 512*e*cap, 512*e*cap*(T + Q(1, 2**1022)/Q(j))


def check_time(row, case, T, cap, top):
    """Against the least time under the effective limits, within the bound of the solver that answered."""
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    dv, d = abs(Q(vf) - Q(v0)), Q(pf) - Q(p0) if control == "position" else None
    if row == "velocity":
        require(abs(T*Q(a) - dv) <= 2*dv/2**52 + ETA*Q(a), "duration outside the optimality bound")
    elif row == "scurve":
        check_optimal(T, lambda t: compare_ramp_time(t, dv, top, Q(j)))
    elif row == "velocity_state":
        check_optimal(T, lambda t: compare_velocity_state_time(t, *map(Q, (v0, a0, vf, af)), top, Q(j)),
                      3*ETA, Q(1, 2**52))
    elif row == "position":
        check_optimal(T, lambda t: compare_ramp_time(t, abs(d), cap, Q(a)))
    elif row == "position_state":
        check_optimal(T, lambda t: compare_position_state_time(t, d, Q(v0), Q(vf), cap, Q(a)), 3*ETA, Q(1, 2**52))
    elif row == "position_jerk":
        check_optimal(T, lambda t: compare_position_jerk_time(t, abs(d), cap, top, Q(j)))
    elif row == "position_jerk_state":
        check_optimal(T, lambda t: compare_position_jerk_state_time(t, d, Q(v0), Q(vf), cap, top, Q(j)),
                      ETA_STATE, EPS_STATE)
    else:
        exact = (d, *map(Q, (v0, a0, vf, af)), cap, top, Q(j))
        require(pjgeneral_within(exact, T, pjgeneral_bounds(exact)), "duration outside the optimality bound")


class Library:
    def __init__(self, path):
        self.lib = ctypes.CDLL(path)
        self.lib.motion_plan.argtypes = [ctypes.POINTER(motion._Input), ctypes.POINTER(motion._Trajectory)]
        self.lib.motion_sample.argtypes = [ctypes.POINTER(motion._Trajectory), ctypes.c_double,
                                           ctypes.POINTER(motion._State)]
        self.lib.motion_duration.argtypes = [ctypes.POINTER(motion._Trajectory), ctypes.POINTER(ctypes.c_double)]

    def plan(self, case):
        control, p0, v0, a0, pf, vf, af, v, a, j = case
        request = motion._Input(int(control == "velocity"), motion._State(p0, v0, a0), motion._State(pf, vf, af),
                                motion._Limits(v, a, j))
        raw = motion._Trajectory()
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


def check_case(library, case, rng, times=6):
    """Raises ValueError where the library breaks its spec. Returns (status, row, seconds, plan time, sample time)."""
    code, raw, spent = library.plan(case)
    status = NAMES.get(code, f"code {code}")
    error, row, cap, top = problem(case)
    if error == "ask":
        lo, hi = pjgeneral_bounds((Q(case[4]) - Q(case[1]), *map(Q, (case[2], case[3], case[5], case[6])),
                                   cap, top, Q(case[9])))
        error = stress.check.TOO_LONG if lo > T_HI else None
    if row == "position_jerk_state" and error is None and code == 2:
        # Rounded phases may add up to more than the cap, within the bound of T*.
        probe = (T_HI - ETA_STATE)/(1 + EPS_STATE)
        d = Q(case[4]) - Q(case[1])
        require(compare_position_jerk_state_time(probe, d, Q(case[2]), Q(case[5]), cap, top, Q(case[9])) < 0,
                "duration wrongly refused")
        return status, row, None, spent, 0.0
    require(status == (error or "ok"), f"{status}, expected {error or 'ok'}")
    if code:
        require(not any(raw.words), "an error wrote to the output")
        return status, row, None, spent, 0.0
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    plan = phases(case, raw, row)
    require(all(t >= 0 for t, _, _ in plan), "negative phase")
    T = sum(t for t, _, _ in plan)
    # The general solver's cap is on T*, so its rounded duration may pass 7000 s within its bound of T*.
    past = T_HI/2**52 + ETA/Q(j) if row == "position_jerk_general" else 0
    require(T <= T_HI + past, "duration over 7000 s")
    state = Q(p0), Q(v0), Q(0) if j == INF else Q(a0)
    for length, start, jerk in plan:
        begin = state if start is None else (state[0], state[1], start)
        state = advance(state, length, start, jerk)
        if not length:
            continue
        require(max(abs(begin[2]), abs(state[2])) <= ROOM*Q(a), "acceleration over limit")
        require(j == INF or abs(jerk) <= Q(j), "jerk over limit")
        if control == "position":
            speeds = [begin[1], state[1]]
            if jerk and 0 < -begin[2]/jerk < length:
                speeds.append(begin[1] - begin[2]**2/(2*jerk))
            require(max(map(abs, speeds)) <= ROOM*Q(v), "speed over limit")
    names = zip("avp", (state[2] - Q(af), state[1] - Q(vf), state[0] - Q(pf) if control == "position" else Q(0)),
                end_room(row, case, T, cap, top))
    for name, miss, room in names:
        require(room is None or abs(miss) <= room, f"ends off the target {name}")
    check_time(row, case, T, cap, top)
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
    slowest = 0.0
    for t in rng.sample(probes, min(times, len(probes))):
        code, got, used = library.sample(raw, t)
        slowest = max(slowest, used)
        p, speed, acc = exact_state(case, plan, row, Q(t))
        expected = tuple(map(toward_zero, (p, speed, acc)))
        if None in expected:
            require(code == 1, f"sample({t!r}) overflows and returns {code}")
            continue
        require(code == 0 and got == expected, f"sample({t!r}) = {got}, code {code}, not {expected}")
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
        p0 = rng.choice((rng.uniform(-10, 10), float(rng.randrange(-100, 100)), rng.uniform(-1, 1)*10.0**rng.randint(2, 18),
                         d, -d, rng.choice(stress.SPECIAL)))
    return ("position", p0, v0, a0, p0 + d, vf, af, v, a, j)


def draw(rng, n):
    names = ("velocity", "scurve", "velocity_state", "position", "position_jerk", "position_state",
             "position_jerk_state", "position_jerk_general", "position_jerk_general")
    out = []
    while len(out) < n:
        program = rng.choice(names)
        for kind, x in rng.sample(rows := stress.seeds(program, rng, 64), min(32, len(rows))):
            case = as_library(rng, program, kind, x)
            how = rng.random()
            if how < .35:
                case = (case[0], *stress.mutate(rng, case[1:]))
            elif how < .5:  # a state on or just past a limit, as a replanning loop gives it
                control, p0, v0, a0, pf, vf, af, v, a, j = case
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


def work(path, ruckig, seed, until, mark, results):
    rng, library = random.Random(seed), Library(path)
    tally, found, slow = Counter(), {}, {}

    def note(name, case, detail):
        tally[name] += 1
        if len(found.setdefault(name, [])) < KEEP:
            found[name].append({"case": case, "detail": detail})

    while time.time() < until:
        batch, seen = draw(rng, 100), {}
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
            if i not in seen:
                continue
            (status, T), case, t = seen[i], batch[int(i)], float(tokens[1])
            if int(tokens[0]) < 0 or not math.isfinite(t):
                tally["Ruckig: no answer"] += 1
            elif status != "ok":
                if t <= T_HI:
                    note(f"only Ruckig answers ({status})", case, " ".join(tokens[:6]))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("library")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--ruckig")
    parser.add_argument("--out")
    args = parser.parse_args()
    tally, found, slow, lost = Counter(), {}, {}, []
    results, until = multiprocessing.Queue(), time.time() + args.seconds
    with tempfile.TemporaryFile() as stream:
        stream.truncate(4096*args.jobs)
        marks = [mmap.mmap(stream.fileno(), 4096, offset=4096*k) for k in range(args.jobs)]
        workers = [multiprocessing.Process(target=work, args=(args.library, args.ruckig, f"library/{args.seed}/{k}",
                                                              until, marks[k], results)) for k in range(args.jobs)]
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
    print(f"library seed {args.seed}: {tally['cases']} cases, {failed} failures")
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
