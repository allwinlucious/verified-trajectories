"""One shared range and optimality-edge test for the built binaries.

    python tests/range_test.py range PROGRAM BINARY [-n N] [--seed S]
    python tests/range_test.py edges PROGRAM BINARY
    python tests/range_test.py compare PROGRAM CASES PROFILES ORACLE
    python tests/range_test.py corpus PROGRAM {ci,wide,edges} [-n N] [--seed S]
    python tests/range_test.py oracle PROGRAM CASES BINARY_OUT RUCKIG_OUT --json FILE

The range mode runs boundary, cap and random cases at the edges of the spec's
accepted range and checks every row exactly. The edges mode runs the binary64
optimality edge cases. The compare mode prints the worst duration error in
ulps of the profiles and of Ruckig against the exact optimum. The corpus mode
writes cases for a binary and for oracle/ruckig; the oracle mode strict-checks
the binary on them and compares both programs on every case the binary solves,
in both directions (tools/ruckig_range.sh runs the whole comparison).
"""
import argparse
import json
import math
import random
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction as Q
from pathlib import Path

import cases
import check
from common import (L_LO, PJGENERAL_EXAMPLES, PJGENERAL_SLACK, T_HI, T_LO, WIDE_L_HI, _t_star_dec,
                    brake_error, down, jerk_t_r, jerk_t_star, log_uniform, numbers, pjgeneral_replay,
                    position_jerk_general_error, position_jerk_state_t_star_dec,
                    position_jerk_state_tolerances, position_state_t_star,
                    position_state_tolerances, ramp_t_star, stop_optimum, velocity_error,
                    velocity_state_t_star, velocity_state_tolerances, up)

INF, NAN = math.inf, math.nan
MAX, TINY = sys.float_info.max, 5e-324
LO, HI = float(L_LO), float(WIDE_L_HI)
CAP = 7000


def invoke(binary, text):
    run = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    return run.stdout


def check_text(program, case_text, result_text):
    with tempfile.TemporaryDirectory() as work:
        case_path, result_path = Path(work) / "cases", Path(work) / "results"
        case_path.write_text(case_text)
        result_path.write_text(result_text)
        return check.check(program, case_path, result_path)


# ---------------------------------------------------------------------------
# Velocity control (spec/velocity-1dof.md)
# ---------------------------------------------------------------------------

def velocity_finite_times(t):
    near = [t, down(t), up(t), t * 0.5, t * 1.5]
    return sorted({min(max(x, float(T_LO)), float(T_HI)) for x in near} | {float(T_LO), float(T_HI)})


def velocity_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, down(HI)]
    velocities = [0.0, TINY, -TINY, 1.0, -1.0, 7000.0, 1e6, -1e9, 1e15, -1e30, up(1e30), 1e300, MAX, -MAX]
    for v0 in velocities:
        for vf in {*velocities, v0, up(v0), down(v0)}:
            if not math.isfinite(vf):
                continue
            for a_max in limits:
                a_min = -a_max
                out.append(("fastest", v0, vf, a_max, a_min, 0.0))
                if velocity_error("fastest", v0, vf, a_max, a_min, 0.0) is None:
                    t = float(check.velocity_t_star(v0, vf, a_max, -a_max))
                    out += [("with_duration", v0, vf, a_max, a_min, t_f)
                            for t_f in velocity_finite_times(t)]
                else:
                    out.append(("with_duration", v0, vf, a_max, a_min, 1.0))
    good = [0.0, 1.0, 1.0, -1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN],
        1: [INF, -INF, NAN],
        2: [down(LO), HI, 0.0, -1.0, INF, NAN],
        3: [-down(LO), -HI, 0.0, 1.0, -INF, NAN],
        4: [down(float(T_LO)), 0.0, -1.0, up(float(T_HI)), MAX, INF, -INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(("with_duration", *row))
            if k < 4:
                out.append(("fastest", *row[:4], 0.0))
    return out


def velocity_near_cap(rng, n):
    out = []
    for _ in range(n):
        a = math.exp(rng.uniform(math.log(LO), math.log(down(float(WIDE_L_HI)))))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + Q(T_HI) * Q(a) * rng.choice([1, -1]))
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append(("fastest", v0, vf, a, -a, 0.0))
        out.append(("with_duration", v0, vf, a, -a, float(T_HI)))
    return out


def velocity_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    def velocity():
        return rng.uniform(-1, 1) * 10.0 ** rng.choice([0, 3, 6, 9, 12, 16, 30, 40])

    out = []
    for k in range(n):
        v0, a_max, a_min = velocity(), limit(), -limit()
        if k % 2:
            vf = velocity()
        else:
            vf = v0 + rng.choice([a_max, a_min]) * math.exp(rng.uniform(math.log(float(T_LO)), math.log(2 * float(T_HI))))
        out.append(("fastest", v0, vf, a_max, a_min, 0.0))
        t = float(check.velocity_t_star(v0, vf, a_max, a_min))
        for factor in (rng.uniform(0.2, 0.999), 1.0, rng.uniform(1.001, 5.0)):
            out.append(("with_duration", v0, vf, a_max, a_min,
                        min(max(t * factor, float(T_LO)), float(T_HI))))
    return out


def range_velocity(binary, n, seed):
    rng = random.Random(seed)
    rows = velocity_boundary_cases() + velocity_near_cap(rng, n // 4) + velocity_random_cases(rng, n)
    text = "".join(f"{i} {kind} {' '.join(map(repr, x))}\n" for i, (kind, *x) in enumerate(rows))
    run = invoke(binary, text)
    parsed = {}
    for line in run.splitlines():
        i, status, t, a, v_end = line.split()
        assert status in ("ok", "none", "ErrorInvalidInput", "ErrorTrajectoryDuration"), line
        parsed[i] = (status == "ok", float(t), float(a), float(v_end), None, status)
    assert parsed.keys() == {str(i) for i in range(len(rows))}
    cases_map = {str(i): row for i, row in enumerate(rows)}
    report, worst = check.check_velocity_results(cases_map, parsed)
    print(check.velocity_markdown("velocity binary, whole range", report, worst, len(cases_map)))
    statuses = [r[5] for r in parsed.values()]
    print({s: statuses.count(s) for s in sorted(set(statuses))})
    return 1 if any(report.failed.values()) else 0


def edges_velocity(binary):
    smallest = float(Q(1, 2**1074))
    cases_list = [
        ("zero change", (1.0, 1.0, 1e-6, -1e6)),
        ("positive underflow", (0.0, smallest, 1e6, -1e-6)),
        ("negative underflow", (smallest, 0.0, 1e-6, -1e6)),
        ("tiny driving limit", (-2.0**-8, 2.0**-8, 2.0**-19, -1e6)),
        ("tiny braking limit", (2.0**-8, -2.0**-8, 1e6, -2.0**-19)),
        ("rounded-down driving time", (-2.0**-54, 1.0, 3.0, -1e-6)),
        ("rounded-down braking time", (2.0**-54, -1.0, 1e-6, -3.0)),
    ]

    def run(kind, request_rows):
        text = "".join(f"{i} {kind} {' '.join(map(str, row))}\n" for i, row in enumerate(request_rows))
        result = invoke(binary, text)
        rows_out = [line.split() for line in result.splitlines()]
        assert [row[0] for row in rows_out] == list(map(str, range(len(request_rows)))), rows_out
        return rows_out

    fastest = run("fastest", [(*inputs, 0.0) for _, inputs in cases_list])
    fixed = []
    for (name, inputs), (_, status, time, _, _) in zip(cases_list, fastest):
        assert status == "ok", name
        time = float(time)
        ideal = check.velocity_t_star(*inputs)
        if name == "zero change":
            assert time == ideal == 0, name
        elif "underflow" in name:
            assert time == 0 < ideal <= Q(1, 2**1074), name
        elif "rounded-down" in name:
            assert time < float(ideal), name
        assert abs(Q(time) - ideal) <= Q(1, 2**51) * ideal + Q(1, 2**1074), name
        fixed.append((*inputs, max(time, 1e-9)))
    for (name, _), (_, status, time, _, _), request in zip(
        cases_list, run("with_duration", fixed), fixed
    ):
        assert status == "ok" and float(time) == request[-1], name
    for row in run("fastest", [(-1e6, 1e6, 1e-6, -1e6, 0.0), (1e6, -1e6, 1e6, -1e-6, 0.0)]):
        assert row[1] == "ErrorTrajectoryDuration", row
    print(f"{len(cases_list)} velocity optimality edge cases passed")
    return 0


# ---------------------------------------------------------------------------
# S-curve velocity control and position control
# ---------------------------------------------------------------------------

def range_ramp(program, binary, n, seed):
    kind = "position" if program == "position" else "jerk"
    rows = cases.ramp_duration_cases(program, n, seed, True)
    text = "".join(f"r{i:05d} {kind} " + " ".join(map(str, row)) + "\n" for i, row in enumerate(rows))
    try:
        count = check_text(program, text, invoke(binary, text))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{program} binary, whole range: {count} cases passed all profile checks")
    return 0


def edges_position_jerk(binary):
    smallest = math.ulp(0.0)
    cases_list = [
        (0.0, 1e-6, 1e-6, 1e-6), (0.0, 1e6, 1e6, 1e6), (smallest, 1e-6, 1e-6, 1e6),
        (smallest, 1e-6, 1e-6, 1e-6), (smallest, 1e6, 1e6, 1e6), (2000.0, 1e-6, 1e6, 1e6),
        (2000.0, 1e6, 1e-6, 1e6), (2000.0, 1e-6, 1e-6, 1e-6), (2000.0, 1e6, 1e6, 1e6),
        (2.0, 10.0, 1.0, 1.0), (2.0, 1.0, 10.0, 1.0), (6.0, 2.0, 1.0, 1.0),
    ]
    text = "".join(f"{i} position {d!r} {v!r} {a!r} {j!r} 0.0\n"
                   for i, (d, v, a, j) in enumerate(cases_list))
    try:
        count = check_text("position_jerk", text, invoke(binary, text))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{count} position_jerk optimality edge cases passed")
    return 0


# ---------------------------------------------------------------------------
# Velocity control from any state
# ---------------------------------------------------------------------------

def velocity_state_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    velocities = [0.0, TINY, 1.0, -7000.0, 1e9, 1e300, MAX, -MAX]
    for a_max in limits:
        for j in limits:
            accels = [-a_max, -a_max / 2, 0.0, TINY, up(-a_max), a_max]
            for a0 in accels:
                for af in accels:
                    for v0 in velocities:
                        near = {v0, up(v0), down(v0), 0.0, -v0}
                        for vf in sorted(x for x in near if math.isfinite(x)):
                            out.append((v0, a0, vf, af, a_max, j))
    return out


def velocity_state_cap_cases(rng, n):
    out = []
    for k in (-19, -3, 0, 7, 29):
        a = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * a
            for vf in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((0.0, 0.0, vf, 0.0, a, a))
    T = T_HI
    while len(out) < n:
        a = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a)]) for _ in range(2))
        side = rng.choice([1, -1])
        b, c, A, J = Q(side * a0), Q(side * af), Q(a), Q(j)
        peak = (J * T + b + c) / 2
        if peak > A:
            change = A * (T - ((A - b)**2 + (A - c)**2) / (2 * J * A))
        else:
            change = (peak**2 - (b * b + c * c) / 2) / J
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + side * change)
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append((v0, a0, vf, af, a, j))
    return out


def velocity_state_bad_cases():
    out = []
    good = [0.0, 0.0, 1.0, 0.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: [up(1.0), -up(1.0), MAX, INF, -INF, NAN], 2: [INF, -INF, NAN],
           3: [up(1.0), -up(1.0), MAX, INF, -INF, NAN], 4: outside, 5: outside}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def velocity_state_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    out = []
    for k in range(n):
        a, j = limit(), limit()
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a), rng.uniform(-a, a)]) for _ in range(2))
        v0 = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        if k % 4 == 0:
            vf = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:
            v0 = 0.0
            vf = float((Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j)))
            vf = rng.choice([vf, up(vf), down(vf)])
        else:
            v0 = rng.choice([0.0, rng.uniform(-10, 10), v0])
            vf = v0 + rng.choice([a, -a]) * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((v0, a0, vf, af, a, j))
    return out


def range_velocity_state(binary, n, seed):
    rng = random.Random(seed)
    cases_list = (velocity_state_boundary_cases() + velocity_state_cap_cases(rng, n // 4)
                  + velocity_state_bad_cases() + velocity_state_random_cases(rng, n))
    text = "".join(f"{i} vstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases_list))
    lines = invoke(binary, text).splitlines()
    assert len(lines) == len(cases_list), f"{len(lines)} results for {len(cases_list)} cases"
    statuses, failures = Counter(), []
    used = {"acceleration limit excess": Q(0), "final acceleration error": Q(0), "final velocity error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases_list, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 6, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            verdict = check.velocity_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        v0, a0, vf, af, a_max, j = map(Q, case)
        d1, d2, d3, k = fields[:4]
        t, v, a, _ = check.replay(v0, a0, a_max, j, ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
        a_tol, v_tol = velocity_state_tolerances(t, a_max)
        peak = max(abs(a0 + Q(k) * Q(d1)), abs(a))
        for key, share in (("acceleration limit excess", (peak - a_max) / a_tol),
                           ("final acceleration error", abs(a - af) / a_tol),
                           ("final velocity error", abs(v - vf) / v_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            ctx.prec = 1000
            best = velocity_state_t_star(*case)
            if verdict == "exact" and best > Decimal("1e-290"):
                total = sum(Decimal(x) for x in (d1, d2, d3))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"velocity_state binary, whole range: {len(cases_list)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    return 1 if failures else 0


def edges_velocity_state(binary):
    tiny = math.ulp(0.)
    cases_list = [
        (1., 1., 1., 1., 1., 1.), (0., 2., -5., 1., 2., 4.), (0., 2., -5., -1., 2., 4.),
        (0., 2., 1.5, 1., 10., 1.), (tiny, 2., 1.5, 1., 10., 1.), (-tiny, 2., 1.5, 1., 10., 1.),
        (0., .5, 1/3, 1.5, 2., 3.), (0., 1., 1e-16, 1., 2., 1.), (0., 1., tiny, 1., 2., 1.),
        (0., 1., -tiny, 1., 2., 1.), (0., 0., math.nextafter(1., 2.), 0., 1., 1.),
        (tiny, 0., 2*tiny, 0., 1e-6, 1e-6), (0., tiny, 0., -tiny, 1e6, 1e-6),
        (0., 2*tiny, 0., tiny, 1e6, 1e-6), (0., tiny, tiny, -tiny, 1e-6, 1e6),
        (-2000., 1e-6, 2000., -1e-6, 1e-6, 1e6), (2000., 1e6, -2000., 1e6, 1e6, 1e-6),
        (0., 1e-6, tiny, 1e-6, 1e-6, 1e6),
    ]
    text = "".join(f"{i} vstate " + " ".join(map(repr, case)) + "\n" for i, case in enumerate(cases_list))
    try:
        count = check_text("velocity_state", text, invoke(binary, text))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{count} velocity_state optimality edge cases passed")
    return 0


# ---------------------------------------------------------------------------
# Position control from any state
# ---------------------------------------------------------------------------

def position_state_rounded(x):
    try:
        return float(x)
    except OverflowError:
        return MAX if x > 0 else -MAX


def position_state_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    for v_max in limits:
        for a_max in limits:
            velocities = [-v_max, up(-v_max), -v_max / 2, 0.0, TINY, v_max]
            for v0 in velocities:
                for vf in velocities:
                    V0, VF, V, A = map(Q, (v0, vf, v_max, a_max))
                    ramp = (V0 + VF) * abs(VF - V0) / (2 * A)
                    saturated = (2 * V * V - V0 * V0 - VF * VF) / (2 * A)
                    near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, 1e300, MAX, -MAX}
                    for mark in (ramp, saturated, -saturated, (V0 * V0 + VF * VF) / (2 * A)):
                        x = position_state_rounded(mark)
                        near |= {x, up(x), down(x), -x}
                    for d in sorted(x for x in near if math.isfinite(x)):
                        out.append((d, v0, vf, v_max, a_max))
    return out


def position_state_cap_cases(rng, n):
    out = []
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v))
    T = Q(T_HI)
    while len(out) < n:
        def limit():
            return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

        v, a = limit(), limit()
        shape = rng.choice(["direct", "two ramps", "hold"])
        side = rng.choice([1, -1])
        if shape == "direct":
            a = 2.0**rng.randrange(-19, 14)
            v = min(rng.uniform(1, 100) * 3500 * a, down(HI))
            if 3500 * a > v:
                continue
            v0, vf = side * -3500 * a, side * 3500 * a
            shift = rng.choice([0.0, rng.randrange(-4, 5) * a])
            v0, vf = v0 + shift, vf + shift
            if max(abs(v0), abs(vf)) > v:
                continue
            d = float((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
        else:
            v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v)]) for _ in range(2))
            V0, VF, V, A = map(Q, (v0, vf, v, a))
            peak = (A * T + side * (V0 + VF)) / 2
            if shape == "two ramps":
                if peak > V or peak < max(side * V0, side * VF, 0):
                    continue
                q = peak * peak
            else:
                if peak <= V:
                    continue
                q = V * (A * T + side * (V0 + VF)) - V * V
            d = float(side * (q - (V0 * V0 + VF * VF) / 2) / A)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a))
    return out


def position_state_bad_cases():
    out = []
    good = [1.0, 0.0, 0.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    velocity = [up(1.0), -up(1.0), MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: velocity, 2: velocity, 3: outside, 4: outside}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def position_state_random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    out = []
    for k in range(n):
        v, a = limit(), limit()
        v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)]) for _ in range(2))
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:
            d = position_state_rounded((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
            d = rng.choice([d, up(d), down(d)])
        else:
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((d, v0, vf, v, a))
    return out


def range_position_state(binary, n, seed):
    rng = random.Random(seed)
    cases_list = (position_state_boundary_cases() + position_state_cap_cases(rng, n // 4)
                  + position_state_bad_cases() + position_state_random_cases(rng, n))
    text = "".join(f"{i} pstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases_list))
    lines = invoke(binary, text).splitlines()
    assert len(lines) == len(cases_list), f"{len(lines)} results for {len(cases_list)} cases"
    statuses, failures = Counter(), []
    used = {"velocity limit excess": Q(0), "final velocity error": Q(0), "final position error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases_list, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 6, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            verdict = check.position_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        d, v0, vf, v_max, a_max = map(Q, case)
        d1, d2, d3, k = fields[:4]
        t, pos, vel, _ = check.replay(0, v0, v_max, a_max, ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
        v_tol, p_tol = position_state_tolerances(t, v_max)
        peak = max(abs(v0 + Q(k) * Q(d1)), abs(vel))
        for key, share in (("velocity limit excess", (peak - v_max) / (v_max / 2**51)),
                           ("final velocity error", abs(vel - vf) / v_tol),
                           ("final position error", abs(pos - d) / p_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            ctx.prec = 1000
            best = position_state_t_star(*case)
            if verdict == "exact" and best > Decimal("1e-290"):
                total = sum(Decimal(x) for x in (d1, d2, d3))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"position_state binary, whole range: {len(cases_list)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    return 1 if failures else 0


def edges_position_state(binary):
    tiny = math.ulp(0.)
    cases_list = [
        (1., 1., 1., 1., 1.), (0., 1., 1., 1., 1.), (0., 1., -1., 2., 1.), (1., 2., 0., 5., 1.),
        (-1., -2., 0., 5., 1.), (0., 2., 1.5, 10., 1.), (tiny, 3., 3., 3., 2.), (-tiny, 3., 3., 3., 2.),
        (tiny, -3., -3., 3., 2.), (-tiny, -3., -3., 3., 2.), (0., 0., math.nextafter(1., 2.), 2., 1.),
        (tiny, 0., 2*tiny, 1e-6, 1e-6), (0., tiny, -tiny, 1e6, 1e-6), (0., 2*tiny, tiny, 1e6, 1e-6),
        (0., tiny, -tiny, 1e-6, 1e6), (-10000., -1e-6, 1e-6, 1e-6, 1e6), (10000., 1e-6, -1e-6, 1e-6, 1e6),
        (2., 0., 0., 1., 1.), (-2., 0., 0., 1., 1.), (0.5, 1., 1., 1., 1.), (-0.5, -1., -1., 1., 1.),
        (5., 2., -2., 2., 1.), (-5., -2., 2., 2., 1.), (0., -2., 2., 2., 3.),
    ]
    text = "".join(f"{i} pstate " + " ".join(map(repr, case)) + "\n" for i, case in enumerate(cases_list))
    try:
        count = check_text("position_state", text, invoke(binary, text))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{count} position_state optimality edge cases passed")
    return 0


# ---------------------------------------------------------------------------
# Rest-to-rest jerk-limited position
# ---------------------------------------------------------------------------

def position_jerk_up(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, INF)
    return x


def position_jerk_down(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, -INF)
    return x


def position_jerk_float_at(ordinal):
    return struct.unpack("<d", struct.pack("<q", ordinal))[0]


def position_jerk_longest(v, a, j):
    low, high = 0, struct.unpack("<q", struct.pack("<d", 1e14))[0]
    while high - low > 1:
        mid = (low + high) // 2
        if check.compare_position_jerk_time(Q(CAP), Q(position_jerk_float_at(mid)), Q(v), Q(a), Q(j)) >= 0:
            low = mid
        else:
            high = mid
    return position_jerk_float_at(low)


def position_jerk_thresholds(v, a, j):
    av, aa, aj = map(Decimal, (v, a, j))
    return float(av * jerk_t_r(av, aa, aj)), float(2 * aa ** 3 / aj ** 2)


def position_jerk_around(x):
    return [position_jerk_down(x, 2), position_jerk_down(x), x,
            position_jerk_up(x), position_jerk_up(x, 2)]


def position_jerk_boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 1e3, 1e6, down(HI)]
    for v, a, j in ((v, a, j) for v in limits for a in limits for j in limits):
        cap = position_jerk_longest(v, a, j)
        distances = [0.0, -0.0, TINY, 1e-300, 1e-8, 1.0, 2e3, cap * (1 - 1e-12), cap * (1 + 1e-12),
                     cap * 2, 7e12, up(7e12), 1e300, MAX, *position_jerk_around(cap)]
        for x in position_jerk_thresholds(v, a, j):
            distances += position_jerk_around(x)
        out += [(d, v, a, j) for d in distances]
    good = (1.0, 1.0, 1.0, 1.0)
    bad = [[-TINY, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN],
           [position_jerk_down(LO), HI, 0.0, -1.0, INF, -INF, NAN]]
    for k, values in enumerate(bad):
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def position_jerk_limits_of(rng):
    return tuple(log_uniform(rng, LO, down(HI)) for _ in range(3))


def position_jerk_cases_near_cap(rng, n):
    out = []
    for _ in range(n):
        v, a, j = position_jerk_limits_of(rng)
        cap = position_jerk_longest(v, a, j)
        steps = rng.randrange(9) - 4
        out.append((position_jerk_up(cap, steps) if steps >= 0 else position_jerk_down(cap, -steps), v, a, j))
    return out


def position_jerk_longest_estimate(v, a, j):
    rise = float(jerk_t_r(Decimal(v), Decimal(a), Decimal(j)))
    if rise <= CAP / 2:
        return v * (CAP - rise)
    peak = min(j * (CAP / 4) ** 2, a * max(CAP / 2 - a / j, 0.0))
    return peak * CAP / 2


def position_jerk_random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = position_jerk_limits_of(rng)
        if k % 4 == 0:
            d = rng.choice(position_jerk_thresholds(v, a, j)) * (1 + rng.uniform(-1e-9, 1e-9))
        elif k % 4 == 1:
            d = 10.0 ** rng.uniform(-323, 14)
        else:
            d = position_jerk_longest_estimate(v, a, j) * 10.0 ** rng.uniform(-15, 0.1)
        out.append((d, v, a, j))
    return out


def range_position_jerk(binary, n, seed):
    rng = random.Random(seed)
    rows = (position_jerk_boundary_cases() + position_jerk_cases_near_cap(rng, n // 4)
            + position_jerk_random_cases(rng, n))
    text = "".join(f"{i} position {d!r} {v!r} {a!r} {j!r} 0.0\n" for i, (d, v, a, j) in enumerate(rows))
    results = {}
    for line in invoke(binary, text).splitlines():
        i, status, *fields = line.split()
        results[int(i)] = (status, tuple(map(float, fields)))
    assert sorted(results) == list(range(len(rows))), "a case has no result"
    statuses, failures, worst = {}, [], (0.0, None)
    for i, row in enumerate(rows):
        status, fields = results[i]
        statuses[status] = statuses.get(status, 0) + 1
        try:
            check.position_jerk_result((*row, 0.0), status, fields)
        except ValueError as error:
            failures.append((row, status, fields, str(error)))
            continue
        if status == "ok" and row[0] > 0:
            r, h, c = map(Decimal, fields[:3])
            best = jerk_t_star(*row)[0]
            ulps = float(abs(4 * r + 2 * h + c - best) / best) * 2.0 ** 52
            if ulps > worst[0]:
                worst = (ulps, row)
    print(f"{len(rows)} cases, {statuses}, {len(failures)} failed")
    print(f"worst duration error: {worst[0]:.3g} * 2^-52 of T*, at D v a j = {worst[1]}")
    for row, status, fields, error in failures[:10]:
        print("failed:", error, "| D v a j =", row, "|", status, fields)
    return 1 if failures else 0


# ---------------------------------------------------------------------------
# Braking
# ---------------------------------------------------------------------------

def brake_headroom_edge(v0, v_max, a_max, j):
    # An acceleration that speeds the axis up may be up to the first edge, one that slows it down up to the second.
    edges = [math.sqrt(max(0.0, 2*j*(v_max + side*abs(v0)))) for side in (-1, 1)]

    def around3(x, count=3):
        out = [x]
        low = high = x
        for _ in range(count):
            low, high = down(low), up(high)
            out += [low, high]
        return out

    return [a for edge in edges for x in around3(min(edge, a_max)) for a in (x, -x)]


def brake_boundary_cases():
    limits = [LO, up(LO), 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j in limits:
                for v0 in (-v_max, -TINY, 0.0, TINY, v_max / 2, down(v_max), v_max):
                    for a0 in {-a_max, -TINY, 0.0, TINY, a_max, *brake_headroom_edge(v0, v_max, a_max, j)}:
                        yield v0, a0, a_max, j, v_max
    good = [0.25, 0.5, 1.0, 1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN, up(2.0), -up(2.0), MAX],
        1: [INF, -INF, NAN, up(1.0), -up(1.0), MAX],
        2: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        3: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        4: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            yield tuple(row)


def brake_near_cap_cases(rng, n):
    made = 0
    while made < n:
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a_max = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        b = rng.choice([0.0, rng.uniform(-1, 1)]) * min(a_max, 3000 * j)
        jq, aq, bq = Q(j), Q(a_max), Q(b)
        peak = (7000*jq + bq) / 2
        q = peak**2 if peak <= aq else 7000*jq*aq - aq*aq + bq*aq
        v0 = float((bq*bq/2 - q) / jq)
        v_max = float(abs(Q(v0)) + bq*bq/(2*jq)) * rng.choice([1.0000001, 1.5, 4.0])
        if not (LO <= v_max < HI and abs(b) <= a_max):
            continue
        made += 1
        sign = rng.choice([1, -1])
        out = [v0]
        low = high = v0
        for _ in range(2):
            low, high = down(low), up(high)
            out += [low, high]
        for x in out:
            yield sign*x, sign*b, a_max, j, v_max


def brake_random_cases(rng, n):
    for _ in range(n):
        v_max, a_max, j = (math.exp(rng.uniform(math.log(LO), math.log(down(HI)))) for _ in range(3))
        v0 = rng.choice([0.0, rng.uniform(-1, 1) * v_max])
        yield v0, cases.brake_acceleration(rng, v0, v_max, a_max, j), a_max, j, v_max


def range_brake(binary, n, seed):
    rng = random.Random(seed)
    rows = [*brake_boundary_cases(), *brake_near_cap_cases(rng, n // 20), *brake_random_cases(rng, n),
            *cases.brake_slowing_cases(rng, n // 4, LO, down(HI))]
    text = "".join(f"{i} brake {' '.join(map(repr, row))}\n" for i, row in enumerate(rows))
    try:
        output = invoke(binary, text)
        count = check_text("brake", text, output)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    errors = [brake_error(row) for row in rows]
    print(f"brake binary, whole range: {count} cases passed all profile checks")
    print({name or "ok": errors.count(name) for name in sorted(set(errors), key=str)})
    return 0


def edges_brake(binary):
    smallest = math.ulp(0.0)
    a_cancel = math.nextafter(1.0, 2.0)
    cases_list = [
        (0.0, 0.0, 1e-6, 1e-6, 1e-6), (0.0, 0.0, 1e6, 1e6, 1e6),
        (0.0, smallest, 1.0, 1.0, 1.0), (0.0, -smallest, 1.0, 1.0, 1.0),
        (0.0, smallest, 1e-6, 1e6, 1e-6), (smallest, 0.0, 1e-6, 1e6, 1e-6),
        (-smallest, 0.0, 1e-6, 1e6, 1e-6), (smallest, smallest, 1e-6, 1e6, 1e-6),
        (-smallest, smallest, 1e-6, 1e6, 1e-6), (1e6, 0.0, 1e-6, 1e6, 1e6),
        (-1e6, 0.0, 1e-6, 1e6, 1e6), (1e6, 0.0, 1e6, 1e-6, 1e6),
        (1e-6, 0.0, 1e-6, 1e-6, 1e-6), (1e-6, 0.0, 1e6, 1e6, 1e-6),
        (0.0, 1e-6, 1e-6, 1e-6, 1e6), (-math.nextafter(1.0, 2.0), 0.0, 1.0, 1.0, 2.0),
        (-0.5, 1.0, 1.0, 1.0, 1.0), (0.5, -1.0, 1.0, 1.0, 1.0),
        (math.nextafter(-0.5, -math.inf), 1.0, 1.0, 1.0, 2.0),
        (math.nextafter(-0.5, 0.0), 1.0, 1.0, 1.0, 2.0),
        (-(a_cancel * a_cancel / 2.0), a_cancel, 2.0, 1.0, 2.0),
        (a_cancel * a_cancel / 2.0, -a_cancel, 2.0, 1.0, 2.0),
        (0.5, 1.0, 2.0, 1.0, 1.0), (-0.5, -1.0, 2.0, 1.0, 1.0),
        # At the speed limit and slowing down already, up to the most acceleration that can still be removed in time.
        (1.0, -10.0, 10.0, 1000.0, 1.0), (-1.0, 10.0, 10.0, 1000.0, 1.0),
        (1.0, -smallest, 1.0, 1.0, 1.0), (1.0, smallest, 1.0, 1.0, 1.0),
        (1.0, -2.0, 3.0, 1.0, 1.0), (-1.0, 2.0, 3.0, 1.0, 1.0),
        (1.0, -math.nextafter(2.0, 3.0), 3.0, 1.0, 1.0), (-1.0, math.nextafter(2.0, 3.0), 3.0, 1.0, 1.0),
    ]
    text = "".join(f"{i} brake {v0!r} {a0!r} {am!r} {j!r} {vm!r}\n"
                   for i, (v0, a0, am, j, vm) in enumerate(cases_list))
    try:
        output = invoke(binary, text)
        count = check_text("brake", text, output)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{count} brake optimality edge cases passed")
    return 0


# ---------------------------------------------------------------------------
# Jerk-limited position between moving states
# ---------------------------------------------------------------------------

PJSTATE_EDGES = [
    (0., 0., 0., 1., 1., 1.), (0., 1., 1., 1., 2., 1.), (0., 1., -1., 1., 1., 1.),
    (-3., 1., 1., 2., 1., 1.), (7.125, 2., .5, 2., 1., 1.), (3.125, 2., .5, 2., 1., 1.),
    (3., 1., 2., 3., 1., 1.), (math.nextafter(3., 0.), 1., 2., 3., 1., 1.),
    (math.nextafter(3., 4.), 1., 2., 3., 1., 1.), (2/3, .5, 1.5, 3., 3., 9.),
    (TINY, 0., 0., 1., 1., 1.), (-TINY, 0., 0., 1e-6, 1e6, 1e6),
    (TINY, 1., 1., 2., 1., 1.), (0., 0., TINY, 1., 1., 1.),
    (TINY, 0., 2*TINY, 1e-6, 1e-6, 1e-6), (0., TINY, -TINY, 1e6, 1e-6, 1e6),
    (0., 1., math.nextafter(1., 2.), 2., 1., 1.), (2000., 1e-6, -1e-6, 1e-6, 1e-6, 1e-6),
    (-2000., 1e6, 1e6, 1e6, 1e6, 1e6), (2000., -1e6, -1e6, 1e6, 1e-6, 1e-6),
    (0., 1e6, -1e6, 1e6, 1e6, 1e6), (1e-300, -1., -1., 2., 1e-6, 1e6),
]
PJSTATE_TIGHT = [
    ("half the relative term", (3 + 2**-51, 3., 3., 3., 1., 1.), check.EPS_STATE/2, check.ETA_STATE),
    ("one unit less of the absolute term", (TINY, .2501, .2501, 1., 1., 1.),
     check.EPS_STATE, check.ETA_STATE - Q(1, 2**1074)),
]


def pjstate_extremes(n):
    rng = random.Random(2)
    top = math.nextafter(1e9, 0.)
    for _ in range(n):
        v, a, j = (log_uniform(rng, 1e-6, top) for _ in range(3))
        v = max(1e-6, min(v, top))
        v0, vf = (rng.choice((rng.uniform(-v, v), v, -v, 0.)) for _ in range(2))
        if rng.random() < .25:
            vf = max(-v, min(v0 + rng.randint(-3, 3) * math.ulp(v0), v))
        d = rng.choice((log_uniform(rng, 1e-12, 2000), log_uniform(rng, TINY, 1e-290), 0.)) * rng.choice((-1, 1))
        yield d, v0, vf, v, a, j


def pjstate_run(binary, cases_list):
    text = "".join(f"{i} pjstate " + " ".join(map(repr, case)) + "\n"
                   for i, case in enumerate(cases_list))
    output = invoke(binary, text)
    count = check_text("position_jerk_state", text, output)
    times = []
    for line in output.splitlines():
        r1, h1, c, r2, h2 = (Q(float(x)) for x in line.split()[2:7])
        times.append(2*r1 + h1 + c + 2*r2 + h2)
    return count, times


def edges_position_jerk_state(binary):
    cases_list = PJSTATE_EDGES + [case for _, case, _, _ in PJSTATE_TIGHT] + list(pjstate_extremes(400))
    count, times = pjstate_run(binary, cases_list)
    print(f"{count} position_jerk_state edge cases passed")
    for (name, case, eps, eta), t in zip(PJSTATE_TIGHT, times[len(PJSTATE_EDGES):]):
        if check.compare_position_jerk_state_time((t + eta)/(1 - eps), *case) >= 0:
            raise ValueError(f"not tight: {name}")
        print(f"tight: {name} fails on {case}")
    return 0


# The old arithmetic ended this move 7 units in the last place below -v_max: vf = -v_max and a first ramp
# whose rounded rise and hold together fall short.
PJSTATE_FLOOR = (1.0, -0.9999999999999999, -1.0, 1.0, 10.0, 1.9999999999999991)


def pjstate_around(x):
    return {x, up(x), down(x), -x}


def pjstate_finite(x):
    """The binary64 value nearest x, clamped to the finite ones."""
    x = float(x)
    return x if math.isfinite(x) else math.copysign(MAX, x)


def pjstate_ramp_time(w, a, j):
    """r(w) of the spec, in the current Decimal context."""
    w = max(w, Decimal(0))  # rounding to the context's precision can leave a speed one digit over the limit
    return 2 * (w / j).sqrt() if w * j <= a * a else w / a + a / j


def pjstate_two_ramps(m, v0, vf, a, j):
    """R(m) and B(m) of the spec."""
    r1, r2 = pjstate_ramp_time(m - v0, a, j), pjstate_ramp_time(m - vf, a, j)
    return r1 + r2, ((m + v0) * r1 + (m + vf) * r2) / 2


def pjstate_marks(v0, vf, v, a, j):
    """The displacements where the profile's shape changes: the direct ramp, the cruise, each saturation."""
    with localcontext() as ctx:
        ctx.prec = 60
        v0, vf, v, a, j = map(Decimal, (v0, vf, v, a, j))
        out = []
        for sign in (1, -1):
            x, y = sign * v0, sign * vf
            top = max(x, y)
            peaks = [top, v] + [m for m in (x + a * a / j, y + a * a / j) if top < m < v]
            out += [sign * pjstate_two_ramps(m, x, y, a, j)[1] for m in peaks]
        return [pjstate_finite(d) for d in out]


def pjstate_boundary_cases():
    out = [PJSTATE_FLOOR, (-PJSTATE_FLOOR[0], -PJSTATE_FLOOR[1], -PJSTATE_FLOOR[2], *PJSTATE_FLOOR[3:])]
    limits = [LO, 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j_max in limits:
                velocities = [-v_max, -v_max / 2, 0.0, TINY, v_max]
                for v0 in velocities:
                    for vf in velocities:
                        near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, MAX, -MAX}
                        for mark in pjstate_marks(v0, vf, v_max, a_max, j_max):
                            near |= pjstate_around(mark)
                        out += [(d, v0, vf, v_max, a_max, j_max) for d in sorted(near)]
    return out


def pjstate_limit(rng):
    return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))


def pjstate_velocity(rng, v):
    return rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)])


def pjstate_cap_cases(rng, n):
    """Moves whose exact fastest duration is within a few ulps of 7000 s, on both sides."""
    out = []
    # Exact ties for power-of-two limits v = a = j: rest to rest, T* = D / v + 2 = 7000, in both directions.
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6998 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v, v))
    while len(out) < n:
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        v0, vf = pjstate_velocity(rng, v), pjstate_velocity(rng, v)
        side = rng.choice([1, -1])
        cruise = rng.random() < 0.5
        with localcontext() as ctx:
            ctx.prec = 60
            x, y, V, A, J = (Decimal(z) for z in (side * v0, side * vf, v, a, j))
            top = max(x, y)
            if cruise:  # T* = R(V) + (D - B(V)) / V = 7000
                time, disp = pjstate_two_ramps(V, x, y, A, J)
                if time > 7000:
                    continue
                d = disp + V * (7000 - time)
            else:  # T* = R(m) = 7000 for a peak m below V
                if (pjstate_two_ramps(top, x, y, A, J)[0] > 7000
                        or pjstate_two_ramps(V, x, y, A, J)[0] < 7000):
                    continue
                lo, hi = top, V
                for _ in range(200):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if pjstate_two_ramps(mid, x, y, A, J)[0] < 7000 else (lo, mid)
                d = pjstate_two_ramps(lo, x, y, A, J)[1]
            d = pjstate_finite(side * d)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a, j))
    return out


def pjstate_shortcut_cases(rng, n):
    """Moves next to the bound (4jv + 2a^2) / (aj) + |D| / v <= 6999 s below which the duration is not tested."""
    out = []
    while len(out) < n:
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        V, A, J = map(Q, (v, a, j))
        room = (6999 - (4 * J * V + 2 * A * A) / (A * J)) * V
        if room < 0:
            continue
        d = rng.choice([1, -1]) * float(room)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, pjstate_velocity(rng, v), pjstate_velocity(rng, v), v, a, j))
    return out


def pjstate_floor_cases(rng, n):
    """Ends at or next to the velocity limit, where rounding the ramps could cross it."""
    out = []
    for _ in range(n):
        v, a, j = (1.0, pjstate_limit(rng), pjstate_limit(rng)) if rng.random() < 0.3 else (
            pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng))
        side = rng.choice([1.0, -1.0])
        v0, vf = -v, -v
        for _ in range(rng.randrange(1, 5)):
            v0 = up(v0)
        for _ in range(rng.randrange(3)):
            vf = up(vf)
        d = rng.choice([abs(v0), v, v * rng.uniform(0, 3),
                        v * math.exp(rng.uniform(math.log(1e-12), math.log(10)))])
        out.append((side * d, side * v0, side * vf, v, a, j))
    return out


def pjstate_bad_cases():
    out = []
    good = [1.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    end = [up(1.0), -up(1.0), MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: end, 2: end, 3: outside, 4: outside, 5: outside}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def pjstate_random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = pjstate_limit(rng), pjstate_limit(rng), pjstate_limit(rng)
        v0, vf = pjstate_velocity(rng, v), pjstate_velocity(rng, v)
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:  # next to a change of shape
            d = rng.choice(pjstate_marks(v0, vf, v, a, j))
            d = rng.choice([d, up(d), down(d)])
        else:  # a displacement that usually fits under the duration cap
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * float(T_HI))))
        out.append((pjstate_finite(d), v0, vf, v, a, j))
    return out


def range_position_jerk_state(binary, n, seed):
    rng = random.Random(seed)
    cases_list = (pjstate_boundary_cases() + pjstate_cap_cases(rng, n // 4)
                  + pjstate_shortcut_cases(rng, n // 8) + pjstate_floor_cases(rng, n // 4)
                  + pjstate_bad_cases() + pjstate_random_cases(rng, n))
    text = "".join(f"{i} pjstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases_list))
    lines = invoke(binary, text).splitlines()
    assert len(lines) == len(cases_list), f"{len(lines)} results for {len(cases_list)} cases"
    statuses, failures = Counter(), []
    used = {"velocity limit excess": Q(0), "acceleration limit excess": Q(0),
            "final velocity error": Q(0), "final position error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases_list, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 9, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            verdict = check.position_jerk_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        d, v0, vf, v_max, a_max, j_max = map(Q, case)
        r1, h1, c, r2, h2, k = map(Q, fields[:6])
        pos, vel, acc, t, speed, push = Q(0), v0, Q(0), Q(0), abs(v0), Q(0)
        for dur, u in zip((r1, h1, r1, c, r2, h2, r2), (k, 0, -k, 0, -k, 0, k)):
            pos += vel * dur + acc * dur * dur / 2 + u * dur**3 / 6
            vel += acc * dur + u * dur * dur / 2
            acc += u * dur
            t += dur
            speed, push = max(speed, abs(vel)), max(push, abs(acc))
        v_tol, p_tol = position_jerk_state_tolerances(t, v_max)
        for key, share in (("velocity limit excess", (speed - v_max) / (v_max / 2**51)),
                           ("acceleration limit excess", (push - a_max) / (a_max / 2**51)),
                           ("final velocity error", abs(vel - vf) / v_tol),
                           ("final position error", abs(pos - d) / p_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            ctx.prec = 80
            best = _t_star_dec(*case)
            if verdict == "exact" and best > Decimal("1e-290"):
                total = sum(Decimal(x) * n for x, n in zip(fields[:5], (2, 1, 1, 2, 1)))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"position_jerk_state binary, whole range: {len(cases_list)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    return 1 if failures else 0


# ---------------------------------------------------------------------------
# Jerk-limited position between arbitrary states (spec/position-jerk-general-1dof.md)
# ---------------------------------------------------------------------------

PJGENERAL_JUMP = (-0.0019933333333333335, -0.1, 0, -0.099, 0.1, 0.1, 1, 5)
PJGENERAL_EDGES = [
    *(args for _, args, _ in PJGENERAL_EXAMPLES),
    *((*args, 4, 1, 1) for args in (
        (0.25, 0.03125, 0.25, 0.03125, 0.25), (0.875, 0.5, 1, 1.25, 1), (6.625, 0.5, 1, 2.25, 1),
        (6.625, 2.25, -1, 0.5, -1), (6, 0.5, 1, 0.5, 1))),
    (TINY, 1, 0, 1, 0, 2, 1, 1), (-TINY, 1, 0, 1, 0, 2, 1, 1), (TINY, 0, 0, 0, 0, 1, 1, 1),
    (TINY, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6), (0, TINY, 0, 0, 0, 1, 1, 1),
    (0, TINY, TINY, 0, 0, 1e6, 1e6, 1e6), (0, 0, TINY, 0, 0, 1, 1, 1), (TINY, 0, 1, 0, 1, 1, 1, 1),
    (down(3.), 1, 0, 2, 0, 3, 1, 1), (up(3.), 1, 0, 2, 0, 3, 1, 1),
    (-10000, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e-6), (10000, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6),
    (-10000, 0, 0, 0, 0, 1e6, 1e6, 1e6),
    (-0.0004401230895697249, -4.401230947212526, 0, -4.401230792666694,
     0.0030909166386831046, 4.401230947212526, 4.540316968200775, 30.909166386831046),
    (-0.0002317177441827061, -2.3171780608159396, 0, -2.317176203849303,
     0.037139332727961244, 2.3171780608159396, 2.761051489175535, 371.39332727961244),
    # A negative cruise, even below one ulp, can precede a gap in feasible times.
    PJGENERAL_JUMP, (*(-x for x in PJGENERAL_JUMP[:5]), *PJGENERAL_JUMP[5:]),
    (down(PJGENERAL_JUMP[0]), *PJGENERAL_JUMP[1:]), (up(PJGENERAL_JUMP[0]), *PJGENERAL_JUMP[1:]),
    (-0.0004895833333333333, -0.1, 0, -0.09375, 2.5, 0.1, 10, 500),
    (-0.002377807281587995, -1.1890107625821256, 0, -1.1886893972177415,
     0.3213653643840813, 1.1890107625821256, 11.866290150963785, 160.68268219204066),
    (-0.0028628417546078914, -2.8629935258528825, 0, -2.8625382121179093,
     0.9106274699460213, 2.8629935258528825, 1.3466589754458342, 910.6274699460213),
    # A full-jerk ramp through zero has exactly one admissible displacement at its minimum duration.
    *((s*d, s*0.25, -s*0.5, s*0.625, s, 1, 1, 1) for s in (1, -1) for d in (0.375, up(0.375))),
    # Independent switch rounding loses the short time when p and z nearly cancel.
    (-8.109624285376666e-05, -0.8101984623894128, -15.2793229650753, -0.8117263946859203,
     -15.2793229650753, 1.2888616402170534, 15.2793229650753, 527.2017430447977),
    (0.00011577644135042592, 1.1575025527815406, 5.261492431062086, 1.1580250603281432,
     5.188658500990983, 3.1422352891524463, 12.339594684797591, 806.4932549727596),
    # A double root at p+z = 1/4 disappears one distance step above the tangent.
    *((x, -0.2421875, 0.875, 0.1953125, 0.875, 1, 1.5, 1) for x in (-1/128, up(-1/128), down(-1/128))),
    # Scaled times above 2^52 and a subnormal in just one coordinate.
    (0, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e6), (10000, 1e6, 0, -1e6, 0, 1e6, 1e-6, 1e6),
    (TINY, 1, 0, 1, 0, 1, 1, 1), (TINY, 1, TINY, 1, TINY, 2, 1, 1), (0, 1, TINY, 1, 0, 2, 1, 1),
    (-1, 0, TINY, 0, 0, 1, 1, 1), (TINY, 0, 0, TINY, 0, 1, 1, 1), (TINY, 1, 0, 1, 0, 1, 1e6, 1e6),
    (-0., -0., -0., 0, 0, 1, 1, 1),
    # Rounding both the total and the cruise down can lose two spacings.
    (7.944630754938178, 0.12370009290386419, -0.0026209585306311567, 0.4126231274086418,
     -0.757161306300012, 0.5445889542970745, 2.658772157400625, 17.95125036388621),
    # Reflection must preserve zero acceleration. A one-word speed deficit or travel against the velocity
    # must leave the cruise branch.
    (-7, -3, -0., -3, 0, 3, 2, 5), (10000, 1e-6, 0, 1e-6, 0, 1e-6, 1, 1e6),
    (2, down(1.), 0, 1, 0, 1, 1, 1), (-1, 1, 0, 1, 0, 1, 1, 1),
    # Identical moving states, and a rising line and a cruise in the mirrored direction.
    (0, 0.5, -0.25, 0.5, -0.25, 1, 1, 1), (-0.375, -0.25, 0.5, -0.625, -1, 1, 1, 1),
    (-7, -3, 0, -3, 0, 3, 2, 5), (0, 0, 0, 0, 0, 1, 1, 1),
    # Travel at the speed limit for a time just above a word, and for less than one unit.
    (up(3.), 3, 0, 3, 0, 3, 1, 1), (TINY, 1.25, 0, 1.25, 0, 1.25, 1, 1),
]
# At the speed cap the exact optimum is D/V. Halving either allowance fails.
PJGENERAL_TIGHT = [
    ("half the relative term", (up(up(1.99)), 1.99, 0, 1.99, 0, 1.99, 1, 1), Q(1, 2**53), Q(1, 2**1074)),
    ("half the absolute term", (TINY, .9, 0, .9, 0, .9, 1, 1), Q(1, 2**52), Q(1, 2**1075)),
]


def pjgeneral_valid(case):
    return position_jerk_general_error(case) is None


def pjgeneral_tick_cases(n=15000):
    """Targets a single constant-jerk control interval ahead, rounded to binary64."""
    rng = random.Random(20261221)
    out = []
    for i in range(n):
        v, a, j = rng.uniform(.1, 5), rng.uniform(1, 20), rng.uniform(1, 1000)
        t = rng.choice((.0001, .0005, .001, .002, .005, .01))
        sign = rng.choice((-1, 1))
        u, b = rng.uniform(-v, v), rng.uniform(-a, a)
        slope = sign*j
        if i % 5 == 0:
            u, b = -sign*v, 0
        elif i % 5 == 1:
            b, slope = sign*a, 0
        elif i % 5 == 2:
            slope = rng.uniform(-j, j)
        d = u*t + b*t*t/2 + slope*t*t*t/6
        w, f = u + b*t + slope*t*t/2, b + slope*t
        case = (d, u, b, w, f, v, a, j)
        if abs(w) <= v and abs(f) <= a and pjgeneral_valid(case):
            out.append(case)
    return out


def pjgeneral_random_cases(rng, n):
    """Random states: same-sign accelerations with a small speed change (gaps in the feasible times), speed
    saturation, and negative speeds with small displacements."""
    out = []
    while len(out) < n:
        kind = len(out) % 4
        v, a, j = rng.uniform(.2, 3), rng.uniform(.3, 4), rng.choice((1.0, rng.uniform(.3, 10)))
        u, w = rng.uniform(-v, v), rng.uniform(-v, v)
        b, f = rng.uniform(-a, a), rng.uniform(-a, a)
        d = rng.uniform(-3, 3)
        if kind == 1:
            sign = rng.choice((-1, 1))
            b, f = sign*rng.uniform(a/2, a), sign*rng.uniform(a/2, a)
            w = max(-v, min(v, u + rng.uniform(-.1, .1)))
        elif kind == 2:
            v = rng.uniform(.05, .5)
            u, w, d = rng.uniform(-v, v), rng.uniform(-v, v), rng.uniform(-20, 20)
        elif kind == 3:
            u, w, d = -abs(u), -abs(w), rng.uniform(-.3, .3)
        case = (d, u, b, w, f, v, a, j)
        if pjgeneral_valid(case):
            out.append(case)
    return out


def pjgeneral_wide_state(rng, corners=False):
    """Limits over the whole accepted range (or at its ends) and end states within them, some at the headroom."""
    pick = (lambda: rng.choice((LO, up(LO), 1.0, down(HI)))) if corners else (lambda: pjstate_limit(rng))
    v, a, j = pick(), pick(), pick()
    if not corners and rng.random() < .3:
        a = min(max(math.sqrt(v*j)*10**rng.uniform(-1, 1), LO), down(HI))
    top = min(a, 2*math.sqrt(v*j))

    def value(m):
        return rng.choice((0., m, -m, rng.uniform(-m, m), rng.uniform(-m, m),
                           rng.uniform(-m, m)*10**rng.uniform(-9, 0)))

    u, b, w, f = value(v), value(top), value(v), value(top)
    if rng.random() < .3:  # next to the most acceleration that this speed leaves room for
        side = rng.choice((-1, 1))
        b = side*min(a, math.sqrt(2*j*max(0., v - side*u)))
        b = max(-a, min(a, rng.choice((b, up(b), down(b)))))
    return u, b, w, f, v, a, j


def pjgeneral_wide_cases(rng, n, corners=False):
    """Some of these are invalid by a unit in the last place."""
    out = []
    while len(out) < n:
        u, b, w, f, v, a, j = pjgeneral_wide_state(rng, corners)
        t = 10**rng.uniform(-6, 4.2)
        d = rng.choice((0., TINY, u*t, rng.uniform(-1, 1)*v*t, rng.uniform(-1, 1)*v*(a/j + v/a),
                        rng.uniform(-1, 1)*10.0**rng.choice((0, 9, 30, 300))))
        case = (d, u, b, w, f, v, a, j)
        if pjgeneral_valid(case) or rng.random() < .02:
            out.append(case)
    return out


def pjgeneral_at_level(l, r, b, f, v, a, y):
    """(duration, displacement) of the furthest profile with the lower switch and hold y = z + k, for jerk 1 and
    l <= r. None where there is none. From v on the answer is the shortest one with a cruise."""
    z = min(y, a)
    m = min(r + (y*y if y <= a else a*y), v) if y >= 0 else r + y*y
    if m < l:
        return None

    def ramp(g):
        return 2*g.sqrt() if g <= a*a else a + g/a

    rise, fall = ramp(m - l), ramp(m - r) if y >= 0 else 2*z
    return (rise + fall + f - b,
            ((m + l)*rise + (m + r)*fall)/2 - l*b + r*f - (b**3 - f**3)/6)


def pjgeneral_level_cases(rng, n, wide=False, cap=False):
    """Targets on the envelope of the furthest profiles, a few units in the last place off: where the regime
    changes, where the envelope turns (which starts and ends the gaps), or with a least time of 7000 s."""
    out = []
    while len(out) < n:
        if wide or cap:
            u, b, w, f, v, a, j = pjgeneral_wide_state(rng)
        else:
            v, a, j = rng.uniform(.2, 3), rng.uniform(.3, 4), rng.choice((1.0, rng.uniform(.3, 10)))
            u, b, w, f = rng.uniform(-v, v), rng.uniform(-a, a), rng.uniform(-v, v), rng.uniform(-a, a)
            if rng.random() < .3:  # the area turns next to its lowest level, at a quarter of a
                a, j, v = rng.uniform(.5, 2), 1.0, rng.uniform(2, 4)
                c = a*rng.uniform(.24, .28)
                r = -c*c + a*c/2 + a*a*rng.uniform(-.002, .002)
                f, b = rng.uniform(c, a), rng.uniform(-a, a*.5)
                u, w = r - (a*a - c*c) + b*b/2, r + f*f/2
        if not pjgeneral_valid((0., u, b, w, f, v, a, j)):
            continue
        with localcontext() as ctx:
            ctx.prec = 60
            U, B, W, F, V, A, J = map(Decimal, (u, b, w, f, v, a, j))
            U, W, V = U*J, W*J, V*J
            if W - F*F/2 < U - B*B/2:  # read it backwards
                U, B, W, F = W, -F, U, -B
            l, r = U - B*B/2, W - F*F/2
            if cap:
                time, reach = pjgeneral_at_level(l, r, B, F, V, A, (V - r).sqrt() + (V - r)/A)
                goal = 7000*J
                if time <= goal:
                    reach += V*(goal - time)
                else:
                    lo, hi = Decimal(0), (V - r).sqrt() + (V - r)/A
                    for _ in range(190):
                        mid = (lo + hi)/2
                        time, reach = pjgeneral_at_level(l, r, B, F, V, A, mid)
                        lo, hi = (mid, hi) if time < goal else (lo, mid)
            else:
                squares = [A*A - (r - l), B*B - (r - l), V - r, A*A/16 - r]
                levels = [Decimal(0), A, -F, -A/4, (V - r)/A]
                levels += [s*x.sqrt() for x in squares[:3] if x >= 0 for s in (1, -1)]
                if squares[3] >= 0:
                    levels += [-A/4 + s*squares[3].sqrt() for s in (1, -1)]
                turn = 4*(l + r)**2 - 3*(r - l)**2
                if turn >= 0:
                    for s in (1, -1):
                        x = (-2*(l + r) + s*turn.sqrt())/3
                        if x > 0:
                            levels.append((x.sqrt() - (r - l)/x.sqrt())/2)
                levels = [y for y in levels if y >= -F] or [Decimal(0)]
                y = rng.choice(levels) if rng.random() < .8 else Decimal(rng.uniform(float(-F), float(2*A)))
                found = pjgeneral_at_level(l, r, B, F, V, A, y)
                if found is None:
                    continue
                reach = found[1]
            d = float(reach/(J*J))
        for _ in range(rng.randrange(3)):
            d = rng.choice((up, down))(d)
        if not cap and rng.random() < .15:
            d += rng.uniform(-1e-4, 1e-4)*abs(d)
        sign = rng.choice((1, -1))
        out.append((sign*d, sign*u, sign*b, sign*w, sign*f, v, a, j))
    return out


def pjgeneral_bad_cases():
    good = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    end = [up(1.0), -up(1.0), MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], **{k: end for k in (1, 2, 3, 4)}, **{k: outside for k in (5, 6, 7)}}
    out = [(*good[:k], x, *good[k+1:]) for k, values in bad.items() for x in values]
    # No room to take the acceleration away.
    out += [(1., 9., 0., 0., 0., 1., 1., 1.), (0., 9., 0., 9., 0., 1., 1., 1.), (0., 1., 1., 0., 0., 1., 1., 1.),
            (0., 0., 0., 1., -1., 1., 1., 1.), (0., 1., TINY, 0., 0., 1., 1., 1.), (0., 0., 0., -1., TINY, 1., 1., 1.)]
    return out


def pjgeneral_chunk(job):
    """The binary's answers on some cases: statuses, failures and the largest shares of the bounds."""
    binary, cases_list = job
    text = "".join(f"{i} pjgeneral {' '.join(map(repr, case))}\n" for i, case in enumerate(cases_list))
    lines = invoke(binary, text).splitlines()
    assert len(lines) == len(cases_list), f"{len(lines)} results for {len(cases_list)} cases"
    statuses, failures, used = Counter(), [], [Q(0)]*4
    for i, (case, line) in enumerate(zip(cases_list, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 6, line
        statuses[status] += 1
        try:
            fields = numbers(tokens)
            found = check.position_jerk_general_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if found is None:
            continue
        time, lo, hi = found
        _, over, speed, place = pjgeneral_replay(case, fields)
        v, j = Q(case[5]), Q(case[7])
        shares = (over/(PJGENERAL_SLACK*v), speed/(PJGENERAL_SLACK*v),
                  place/(PJGENERAL_SLACK*v*(time + Q(1, 2**1022)/j)),
                  max(time-lo, hi-time)/(lo/2**52 + Q(1, 2**1074)/j))
        used = list(map(max, used, shares))
    return statuses, failures, used


def pjgeneral_run(binary, cases_list, title):
    # Spread the slow cases, which come in runs, over the parts.
    parts = max(1, min(len(cases_list)//50, 256))
    with ProcessPoolExecutor() as pool:
        found = list(pool.map(pjgeneral_chunk, [(binary, cases_list[i::parts]) for i in range(parts)]))
    statuses = sum((s for s, _, _ in found), Counter())
    failures = [x for _, bad, _ in found for x in bad]
    used = [max(shares) for shares in zip(*(u for _, _, u in found))]
    names = ("speed limit", "final speed", "final position", "duration")
    print(f"{title}: {len(cases_list)} cases, {len(failures)} failures, {dict(sorted(statuses.items()))}; largest share "
          "of the bounds: " + ", ".join(f"{name} {float(x):.4f}" for name, x in zip(names, used)), flush=True)
    for failure in failures[:10]:
        print(failure)
    return len(failures)


def range_position_jerk_general(binary, n, seed):
    rng = random.Random(seed)
    failures = 0
    for title, cases_list in (
            ("one control interval ahead", pjgeneral_tick_cases()),
            ("generated states", [args for _, args in cases.position_jerk_general_cases(n, seed)]),
            ("gaps, speed saturation, small moves", pjgeneral_random_cases(rng, n // 4)),
            ("changes of regime", pjgeneral_level_cases(rng, n // 4)),
            ("changes of regime, whole range", pjgeneral_level_cases(rng, n // 8, wide=True)),
            ("least time of about 7000 s", pjgeneral_level_cases(rng, n // 8, cap=True)),
            ("whole range", pjgeneral_wide_cases(rng, n // 4)),
            ("ends of the range", pjgeneral_wide_cases(rng, n // 8, corners=True)),
            ("invalid input", pjgeneral_bad_cases())):
        failures += pjgeneral_run(binary, cases_list, title)
    print(f"position_jerk_general binary: {failures} failures")
    return 1 if failures else 0


def pjgeneral_malformed_rows(binary):
    """Rows that cannot be read are refused, and the next row is still answered."""
    bad = ["nan 0 0 0 0 1 1 1", "inf 0 0 0 0 1 1 1", "1 0 0 0 0 -1 1 1", "0 0 0 0 0 0 0 0", "1 0 0",
           "x 0 0 0 0 1 1 1", "0 0 0 0 0 1 1 1 1", ""]
    text = "# a comment\n\n" + "".join(f"{i} pjgeneral {row}\n" for i, row in enumerate(bad))
    text += "kind pjstate 0 0 0 0 0 1 1 1\nlong pjgeneral 1e300 0 0 0 0 1 1 1\nlast pjgeneral 0 0 0 0 0 1 1 1\n"
    output = invoke(binary, text).splitlines()
    zeros = " 0"*6
    if (output[:-2] != [f"{i} ErrorInvalidInput{zeros}" for i in (*range(len(bad)), "kind")]
            or output[-2] != f"long ErrorTrajectoryDuration{zeros}" or not output[-1].startswith("last ok ")):
        raise ValueError(f"unexpected response to malformed rows: {output}")
    print(len(bad) + 1, "malformed or invalid rows refused")


def edges_position_jerk_general(binary):
    failures = pjgeneral_run(binary, PJGENERAL_EDGES + [case for _, case, _, _ in PJGENERAL_TIGHT],
                             "position_jerk_general edges")
    pjgeneral_malformed_rows(binary)
    text = "".join(f"{i} pjgeneral {' '.join(map(repr, case))}\n" for i, (_, case, _, _) in enumerate(PJGENERAL_TIGHT))
    for (name, case, eps, eta), line in zip(PJGENERAL_TIGHT, invoke(binary, text).splitlines()):
        time, best = pjgeneral_replay(case, numbers(line.split()[2:]))[0], Q(case[0])/Q(case[5])
        if abs(time - best) <= eps*best + eta:
            raise ValueError(f"not tight: {name}")
        print(f"tight: {name} fails on {case}")
    return 1 if failures else 0


# ---------------------------------------------------------------------------
# Comparison with Ruckig over the range both accept
# ---------------------------------------------------------------------------

KIND = {"velocity": "fastest", "position": "position", "scurve": "jerk", "position_jerk": "position",
        "brake": "brake", "velocity_state": "vstate", "position_state": "pstate",
        "position_jerk_state": "pjstate"}


def scurve_wide_cases(rng, n):
    """Limits log-uniform over the whole range; the velocity change takes between 1 ms and 6,900 s."""
    for _ in range(n):
        a, j = log_uniform(rng, LO, down(HI)), log_uniform(rng, LO, down(HI))
        t = Q(log_uniform(rng, 1e-3, 6900.0))
        ramp = min(t / 2, Q(a) / Q(j))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e6, 1e6)])
        yield v0, float(Q(v0) + rng.choice([-1, 1]) * Q(j) * ramp * (t - ramp)), a, j, 0.0


def corpus(program, name, n, seed):
    """The case lines of one corpus: ci (what CI feeds Ruckig), wide (random, whole range) or edges."""
    if name == "ci":
        return [line for line in cases.emit(program, n, seed, False) if not line.startswith("#")]
    rng = random.Random(seed)
    if name == "wide":
        rows = {
            "velocity": lambda: velocity_random_cases(rng, n),
            "position": lambda: cases.random_position_cases(rng, n),
            "scurve": lambda: scurve_wide_cases(rng, n),
            "position_jerk": lambda: position_jerk_random_cases(rng, n),
            "brake": lambda: brake_random_cases(rng, n),
            "velocity_state": lambda: velocity_state_random_cases(rng, n),
            "position_state": lambda: position_state_random_cases(rng, n),
            "position_jerk_state": lambda: pjstate_random_cases(rng, n),
        }[program]()
    else:
        rows = {
            "velocity": lambda: velocity_boundary_cases() + velocity_near_cap(rng, n // 4),
            "position": cases.position_profile_cases,
            "scurve": cases.jerk_profile_cases,
            "position_jerk": lambda: position_jerk_boundary_cases() + position_jerk_cases_near_cap(rng, n // 4),
            "brake": lambda: [*brake_boundary_cases(), *brake_near_cap_cases(rng, n // 20)],
            "velocity_state": lambda: velocity_state_boundary_cases() + velocity_state_cap_cases(rng, n // 4),
            "position_state": lambda: position_state_boundary_cases() + position_state_cap_cases(rng, n // 4),
            "position_jerk_state": lambda: (pjstate_boundary_cases() + pjstate_cap_cases(rng, n // 4)
                                            + pjstate_shortcut_cases(rng, n // 8) + pjstate_floor_cases(rng, n // 4)),
        }[program]()
    out = []
    for i, row in enumerate(rows):
        kind, values = (row[0], row[1:]) if program == "velocity" else (KIND[program], row)
        if program == "position_jerk":
            values = (*values, 0.0)
        out.append(f"{name}{i:06d} {kind} " + " ".join(repr(float(x)) for x in values))
    return out


def exact_optimum(program, kind, x):
    """T* of the spec; for a prescribed duration, the duration asked for."""
    if program == "velocity":
        if kind == "with_duration":
            return Decimal(x[4])
        t = check.velocity_t_star(*x[:4])
        return Decimal(t.numerator) / Decimal(t.denominator)
    if program == "position":
        return ramp_t_star(*x[:3])
    if program == "scurve":
        return ramp_t_star(abs(Decimal(x[1]) - Decimal(x[0])), x[2], x[3])
    if program == "position_jerk":
        return jerk_t_star(*x[:4])[0]
    if program == "brake":
        return stop_optimum(*x[:4])
    if program == "velocity_state":
        return velocity_state_t_star(*x)
    if program == "position_state":
        return position_state_t_star(*x)
    return position_jerk_state_t_star_dec(*x)


def settled(optimum, t):
    """`optimum()`, computed again with 1000 digits where it is far from the answer `t`.

    At the edges of the range the closed forms cancel some 320 digits (a subnormal velocity next to an ordinary
    one), so a reference computed with 100 can be wrong in every digit."""
    best = optimum()
    if abs(t - best) > abs(best) / 2**49 + 4 * Decimal(2) ** -1074:
        with localcontext() as ctx:
            ctx.prec = 1000
            best = optimum()
    return best


def binary_answer(program, x, f):
    """(duration, {name: (end of the returned motion, target)}), replayed in exact arithmetic."""
    q = [Q(v) for v in x]
    g = [Q(v) for v in f]
    if program == "velocity":
        return g[0], {"velocity": (q[0] + g[1] * g[0], q[1])}
    if program == "position":
        return g[0], {"position": (g[2] * g[1] * (g[0] - g[1]), q[0])}
    if program == "scurve":
        return g[0], {"velocity": (q[0] + g[2] * g[1] * (g[0] - g[1]), q[1])}
    if program == "position_jerk":
        r, h, c, k = g[:4]
        return 4 * r + 2 * h + c, {"position": (k * r * (r + h) * (2 * r + h + c), q[0])}
    if program == "brake":
        phases, p, v, a, target = list(zip(g[:8:2], g[1:8:2])), Q(0), q[0], q[1], {}
    elif program == "velocity_state":
        d1, d2, d3, k = g[:4]
        phases, p, v, a = [(d1, k), (d2, 0), (d3, -k)], Q(0), q[0], q[1]
    elif program == "position_state":
        d1, d2, d3, k = g[:4]
        # Acceleration-limited: the returned k is an acceleration held over d1, 0 over d2 and -k over d3.
        t, p, v = d1 + d2 + d3, Q(0), q[1]
        for d, acc in ((d1, k), (d2, 0), (d3, -k)):
            p, v = p + v * d + acc * d * d / 2, v + acc * d
        return t, {"position": (p, q[0]), "velocity": (v, q[2])}
    else:
        r1, h1, c, r2, h2, k = g[:6]
        phases = [(r1, k), (h1, 0), (r1, -k), (c, 0), (r2, -k), (h2, 0), (r2, k)]
        p, v, a = Q(0), q[1], Q(0)
    t = Q(0)
    for d, j in phases:
        p, v, a, t = (p + v * d + a * d * d / 2 + j * d**3 / 6, v + a * d + j * d * d / 2, a + j * d, t + d)
    if program == "brake":
        return t, {"velocity": (v, Q(0)), "acceleration": (a, Q(0))}
    if program == "velocity_state":
        return t, {"velocity": (v, q[2]), "acceleration": (a, q[3])}
    return t, {"position": (p, q[0]), "velocity": (v, q[2])}


def ruckig_answer(program, x, a, b):
    """{name: (end Ruckig reports, target)} from the harness's two state columns."""
    if program == "velocity":
        return {"velocity": (b, x[1])}
    if program in ("position", "position_jerk"):
        return {"position": (b, x[0])}
    if program == "scurve":
        return {"velocity": (b, x[1])}
    if program == "brake":
        return {"velocity": (b, 0.0), "acceleration": (a, 0.0)}
    if program == "velocity_state":
        return {"velocity": (b, x[2]), "acceleration": (a, x[3])}
    if program == "position_state":
        return {"position": (b, x[0]), "velocity": (a, x[2])}
    return {"position": (b, x[0])}


def misses(ends):
    """(absolute miss, whether it is over 1e-8 and over 1e-8 of the target) per end quantity."""
    out = {}
    for name, (end, target) in ends.items():
        if isinstance(end, float) and not math.isfinite(end):
            out[name] = (INF, True)
            continue
        error = abs(Q(end) - Q(target))
        big = error > Q(1, 10**8) * max(1, abs(Q(target)))
        out[name] = (float(error) if error < Q(MAX) else INF, big)
    return out


def compare_chunk(job):
    program, rows = job
    getcontext().prec = 100
    out = []
    for case_id, kind, x, fields, ruckig in rows:
        t, ends = binary_answer(program, x, fields)
        t = Decimal(t.numerator) / Decimal(t.denominator)
        best = settled(lambda: exact_optimum(program, kind, x), t)
        row = {"id": case_id, "kind": kind, "x": x, "best": float(best), "ours": float(t), "ours_miss": misses(ends)}
        # A relative error says nothing next to underflow.
        row["ours_error"] = float(abs(t - best) / best) * 2.0**52 if best > Decimal("1e-290") else None
        if ruckig is None:
            row["status"] = "unread"
        else:
            status, duration, a, b = ruckig
            row["status"] = status
            if status >= 0:
                if not math.isfinite(duration):
                    row["status"] = "not finite"
                else:
                    r = Decimal(duration)
                    row["theirs"] = duration
                    row["theirs_error"] = (float(abs(r - best) / best) * 2.0**52
                                           if best > Decimal("1e-290") else None)
                    far = abs(r - best) > Decimal("1e-8") * max(1, best)
                    row["far"] = ("longer" if r > best else "shorter") if far else None
                    row["theirs_miss"] = misses(ruckig_answer(program, x, a, b))
        out.append(row)
    return out


def quantiles(values):
    values = sorted(values)
    if not values:
        return None
    return {"median": values[len(values) // 2], "p99": values[int(.99 * len(values))], "worst": values[-1]}


def example(row, *extra):
    return {key: row.get(key) for key in ("id", "x", "best", "ours", "theirs", *extra)}


def summarize(rows):
    solved = [r for r in rows if "theirs" in r]
    both = [r for r in solved if r["ours_error"] is not None]
    out = {
        "compared": len(rows),
        "ruckig_errors": dict(sorted(Counter(str(r["status"]) for r in rows if "theirs" not in r).items())),
        # The first case of each: a code of Ruckig, -998 (crash), -999 (no answer in 10 s), "unread", "not finite".
        "ruckig_error_examples": {str(r["status"]): {"id": r["id"], "x": r["x"], "best": r["best"]}
                                  for r in reversed(rows) if "theirs" not in r},
        "ruckig_solved": len(solved),
        "ours_error": quantiles([r["ours_error"] for r in rows if r["ours_error"] is not None]),
        "theirs_error": quantiles([r["theirs_error"] for r in both]),
        "ours_worse_by_over_1": sum(r["ours_error"] > r["theirs_error"] + 1 for r in both),
        "theirs_worse_by_over_1": sum(r["theirs_error"] > r["ours_error"] + 1 for r in both),
        "theirs_longer": sum(r["far"] == "longer" for r in solved),
        "theirs_shorter": sum(r["far"] == "shorter" for r in solved),
        "examples": {},
    }
    for who in ("ours", "theirs"):
        table = rows if who == "ours" else solved
        names = table[0][f"{who}_miss"] if table else {}
        out[f"{who}_miss"] = {name: {"cases": sum(r[f"{who}_miss"][name][1] for r in table),
                                     "worst": max(r[f"{who}_miss"][name][0] for r in table)} for name in names}
        out[f"{who}_any_miss"] = sum(any(big for _, big in r[f"{who}_miss"].values()) for r in table)
    worse = [r for r in solved if any(r["ours_miss"][n][1] and r["ours_miss"][n][0] > 10 * r["theirs_miss"][n][0]
                                      for n in r["theirs_miss"])]
    out["ours_misses_where_ruckig_is_closer"] = len(worse)
    if worse:
        top = max(worse, key=lambda r: max(m for m, _ in r["ours_miss"].values()))
        out["examples"]["our_miss"] = example(top, "ours_miss", "theirs_miss")
    for direction in ("longer", "shorter"):
        found = [r for r in solved if r["far"] == direction]
        if found:
            top = max(found, key=lambda r: abs(r["theirs"] - r["best"]))
            out["examples"][f"theirs_{direction}"] = example(top, "theirs_miss")
    behind = [r for r in both if r["ours_error"] > r["theirs_error"] + 1]
    if behind:
        out["examples"]["our_duration"] = example(max(behind, key=lambda r: r["ours_error"] - r["theirs_error"]),
                                                  "ours_error", "theirs_error")
    return out


def read_fields(path):
    out = {}
    with open(path) as lines:
        for line in lines:
            if line.strip() and not line.startswith("#"):
                case_id, *rest = line.split()
                out[case_id] = rest
    return out


def oracle(program, case_path, ours_path, ruckig_path, json_path):
    given = read_fields(case_path)
    ours, theirs = read_fields(ours_path), read_fields(ruckig_path)
    assert ours.keys() == given.keys(), "the binary did not answer every case"
    # The strict checker: every row, the refusals included. It raises on the first failure.
    if program == "velocity":
        report = check.check_velocity_file(case_path, ours_path, ruckig=False)[0]
        assert not any(report.failed.values()), dict(report.failed)
    else:
        check.check_profiles(program, case_path, ours_path)
    rows, statuses = [], Counter()
    for case_id, (kind, *tokens) in given.items():
        x = [float(v) for v in tokens]
        status, *fields = ours[case_id]
        statuses[status] += 1
        # Ruckig's harness takes a prescribed duration only as a minimum for velocity control.
        if status != "ok" or (program in ("position", "scurve") and x[4] != 0):
            continue
        answer = theirs.get(case_id)
        if answer is not None:
            answer = (int(answer[0]), float(answer[1]), float(answer[2]), float(answer[3]))
        rows.append((case_id, kind, x, [float(v) for v in fields], answer))
    with ProcessPoolExecutor() as pool:
        jobs = [(program, rows[k:k + 500]) for k in range(0, len(rows), 500)]
        done = [row for chunk in pool.map(compare_chunk, jobs) for row in chunk]
    groups = {"fastest": [r for r in done if r["kind"] != "with_duration"],
              "with_duration": [r for r in done if r["kind"] == "with_duration"]}
    out = {"program": program, "cases": len(given), "answers": dict(sorted(statuses.items())),
           "groups": {name: summarize(found) for name, found in groups.items() if found}}
    Path(json_path).write_text(json.dumps(out, indent=1) + "\n")
    for name, g in out["groups"].items():
        print(f"{program} {Path(case_path).stem} {name}: {g['compared']} compared, errors {g['ruckig_errors']}, "
              f"ours worst {g['ours_error'] and g['ours_error']['worst']:.3g}, theirs worst "
              f"{g['theirs_error'] and g['theirs_error']['worst']:.3g}, longer {g['theirs_longer']}, "
              f"shorter {g['theirs_shorter']}, misses ours {g['ours_any_miss']} theirs {g['theirs_any_miss']}")
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

PROGRAMS = {
    "velocity": (range_velocity, edges_velocity),
    "position": (None, None),
    "scurve": (None, None),
    "velocity_state": (range_velocity_state, edges_velocity_state),
    "position_state": (range_position_state, edges_position_state),
    "position_jerk": (range_position_jerk, edges_position_jerk),
    "position_jerk_state": (range_position_jerk_state, edges_position_jerk_state),
    "position_jerk_general": (range_position_jerk_general, edges_position_jerk_general),
    "brake": (range_brake, edges_brake),
}
COMPARE = {
    "velocity_state": check.compare_velocity_state_optimality,
    "position_state": check.compare_position_state_optimality,
    "position_jerk_state": check.compare_position_jerk_state_optimality,
    "position_jerk_general": check.compare_position_jerk_general_optimality,
}


def main(argv=None):
    if not __debug__:
        print("range_test.py decides with assert: run it without -O", file=sys.stderr)
        return 2
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("range", "edges", "compare", "corpus", "oracle"):
        argv = ["range", *argv]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("range", "edges"):
        command = commands.add_parser(name)
        command.add_argument("program", choices=sorted(PROGRAMS))
        command.add_argument("binary")
        if name == "range":
            command.add_argument("-n", type=int, default=20000)
            command.add_argument("--seed", type=int, default=1)
    compare_command = commands.add_parser("compare")
    compare_command.add_argument("program", choices=sorted(COMPARE))
    compare_command.add_argument("cases")
    compare_command.add_argument("profiles")
    compare_command.add_argument("oracle")
    corpus_command = commands.add_parser("corpus")
    corpus_command.add_argument("program", choices=sorted(KIND))
    corpus_command.add_argument("name", choices=("ci", "wide", "edges"))
    corpus_command.add_argument("-n", type=int, default=20000)
    corpus_command.add_argument("--seed", type=int, default=1)
    oracle_command = commands.add_parser("oracle")
    oracle_command.add_argument("program", choices=sorted(KIND))
    oracle_command.add_argument("cases")
    oracle_command.add_argument("binary_out")
    oracle_command.add_argument("ruckig_out")
    oracle_command.add_argument("--json", required=True)
    args = parser.parse_args(argv)
    if args.command == "corpus":
        print("\n".join(corpus(args.program, args.name, args.n, args.seed)))
        return 0
    if args.command == "oracle":
        return oracle(args.program, args.cases, args.binary_out, args.ruckig_out, args.json)
    if args.command == "compare":
        COMPARE[args.program](args.cases, args.profiles, args.oracle)
        return 0
    if args.command == "edges":
        result = PROGRAMS[args.program][1]
        if result is None:
            print(f"{args.program}: no optimality edges", file=sys.stderr)
            return 2
        return result(args.binary)
    if args.program in ("position", "scurve"):
        return range_ramp(args.program, args.binary, args.n, args.seed)
    result = PROGRAMS[args.program][0]
    if result is None:
        print(f"{args.program}: no range test", file=sys.stderr)
        return 2
    return result(args.binary, args.n, args.seed)


if __name__ == "__main__":
    sys.exit(main())
