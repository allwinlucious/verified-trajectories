"""Stress the built solver binaries: random boundary cases, each row checked exactly, against Ruckig.

    python tests/random/stress.py PROGRAM BINARY [--seconds 50] [--jobs 4] [--seed 1] [--ruckig HARNESS] [--out FILE]

Workers draw batches until the time is up. A batch mixes the generators of tests/random/range_test.py with mutations of
their cases: steps of a unit in the last place, powers of two, zeros, subnormals, the ends of the range, one field
copied to another. Every row goes through the strict checker of tests/checks/check.py. A batch that crashes or hangs is
halved until the case is alone. With --ruckig the same cases go to tests/ruckig's harness.

The report counts, with the first cases of each kind:
  failures             wrong rows, crashes, hangs (the exit code is 1)
  only Ruckig answers  the binary refuses, Ruckig returns a motion of at most 7000 s
  Ruckig is quicker    Ruckig's duration is shorter by more than 1e-9 of it and 1e-12 s
  slowest batches      the binary's mean time a case in its slowest batches, with the slowest case of each
"""
import argparse
import functools
import json
import math
import random
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import cases
import check
import check_multi_axis as multi
import range_test as rt
from common import (INVALID, KINDS, T_HI, WIDTHS, brake_error, down, general_case, numbers, pjgeneral_phases, position_error,
                    position_jerk_error, position_jerk_general_error, position_jerk_state_error,
                    position_state_error, require, scurve_error, up, velocity_error, velocity_state_error)

BATCH, KEEP = 400, 12
cases.jerk_profile_cases = functools.cache(cases.jerk_profile_cases)  # the same list for every batch
PROGRAMS = ("velocity", *KINDS, "multi_axis")
ERROR = {"position": position_error, "scurve": scurve_error, "position_jerk": position_jerk_error,
         "brake": brake_error, "velocity_state": velocity_state_error, "position_state": position_state_error,
         "position_jerk_state": position_jerk_state_error,
         "position_jerk_general": position_jerk_general_error}
RESULT = {"position": check.position_result, "scurve": check.scurve_result,
          "position_jerk": check.position_jerk_result, "brake": check.brake_result,
          "velocity_state": check.velocity_state_result, "position_state": check.position_state_result,
          "position_jerk_state": lambda x, *answer: check.position_jerk_general_result(general_case(x), *answer),
          "position_jerk_general": check.position_jerk_general_result}


# ---------------------------------------------------------------------------
# Cases. A case is (kind, values), as the program reads it.
# ---------------------------------------------------------------------------

def seeds(program, rng, n):
    """Cases of the existing generators, in the program's own column order."""
    sub = rng.randrange(2**32)
    if program == "velocity":
        rows = rt.velocity_random_cases(rng, n // 4) + rt.velocity_near_cap(rng, n // 8)
        return [(kind, x) for kind, *x in rows]
    if program in ("position", "scurve"):
        rows = cases.ramp_duration_cases(program, n // 2, sub, True)
        if program == "scurve":
            rows = list(rows) + list(rt.scurve_wide_cases(rng, n // 2))
        else:
            rows = list(rows) + [wide_position(rng) for _ in range(n // 2)]
    elif program == "position_jerk":
        rows = rt.position_jerk_random_cases(rng, n // 2) + rt.position_jerk_cases_near_cap(rng, n // 4)
        rows = [(*row, 0.0) for row in rows]
    elif program == "brake":
        rows = [*rt.brake_random_cases(rng, n // 2), *rt.brake_near_cap_cases(rng, n // 16)]
    elif program == "velocity_state":
        rows = rt.velocity_state_random_cases(rng, n // 2) + rt.velocity_state_cap_cases(rng, n // 4)
    elif program == "position_state":
        rows = rt.position_state_random_cases(rng, n // 2) + rt.position_state_cap_cases(rng, n // 4)
    elif program == "position_jerk_state":
        rows = (list(rt.pjstate_random_cases(rng, n // 3)) + list(rt.pjstate_cap_cases(rng, n // 8))
                + list(rt.pjstate_shortcut_cases(rng, n // 8)) + list(rt.pjstate_floor_cases(rng, n // 8)))
    else:
        rows = (rt.pjgeneral_random_cases(rng, n // 4) + rt.pjgeneral_level_cases(rng, n // 8)
                + rt.pjgeneral_level_cases(rng, n // 8, wide=True) + rt.pjgeneral_level_cases(rng, n // 16, cap=True)
                + rt.pjgeneral_wide_cases(rng, n // 4) + rt.pjgeneral_wide_cases(rng, n // 8, corners=True))
    return [(KINDS[program], list(row)) for row in rows]


def wide_position(rng):
    """Rest to rest without a jerk limit, limits over the whole range, near the switch or the cap or anywhere."""
    v, a = (math.exp(rng.uniform(math.log(rt.LO), math.log(down(rt.HI)))) for _ in range(2))
    d = rng.choice((v*v/a, v*7000 - v*v/a, v*10**rng.uniform(-9, 4), 10**rng.uniform(-320, 13)))
    t = rng.choice((0.0, 0.0, 7000.0, 10**rng.uniform(-9, math.log10(7000))))
    return max(d, 0.0), v, a, 0.0, t


SPECIAL = (0.0, -0.0, 5e-324, -5e-324, 2.2250738585072014e-308, 1e-300, 1e-160, 1e-20, 1e-9, 1e-6, up(1e-6), 1.0,
           1 + 2**-52, 7000.0, up(7000.0), down(7000.0), 1e9, down(1e9), 1e15, 2.0**53, 1e30, 1e154, 1e300,
           1.7976931348623157e308)


def mutate(rng, values):
    x = list(values)
    for _ in range(rng.choice((1, 1, 2, 3))):
        i, how = rng.randrange(len(x)), rng.randrange(8)
        if how <= 1:
            for _ in range(rng.randint(1, 3)):
                x[i] = (up if how else down)(x[i])
        elif how == 2:
            x[i] *= 2.0**rng.choice((-40, -10, -2, -1, 1, 2, 10, 40))
        elif how == 3:
            x[i] = rng.choice(SPECIAL)
        elif how == 4:
            x[i] = -x[i]
        elif how == 5:
            x[i] = math.copysign(x[rng.randrange(len(x))], x[i])
        elif how == 6:
            x[i] = float(f"{x[i]:.{rng.randint(0, 3)}e}")
        else:
            x[i] *= 1 + rng.choice((-1, 1)) * 2.0**-rng.randint(20, 51)
    return x


def fixed(program, x):
    """The columns that a program wants to be zero."""
    if program == "position":
        x[3] = 0.0
    if program in ("position_jerk", "scurve"):
        x[4] = 0.0
    return x


def error_of(program, kind, x):
    if program == "velocity":
        return velocity_error(kind, *x)
    if program == "position":
        return position_error((x[0], x[1], x[2], x[4]))
    return ERROR[program](tuple(x))


def draw(program, rng, n=BATCH):
    if program == "multi_axis":
        out = []
        for mode, axes in multi.cases(n, rng.randrange(2**32))[-n:]:
            if axes and rng.random() < .6:
                axes = list(axes)
                for _ in range(rng.randint(1, 3)):
                    k = rng.randrange(len(axes))
                    changed = tuple(mutate(rng, axes[k]))
                    if multi.valid_axis(changed) or rng.random() < .05:
                        axes[k] = changed
            out.append((mode, axes))
        return out
    start = seeds(program, rng, n)
    out = rng.sample(start, min(len(start), n // 3))
    while len(out) < n:
        kind, x = rng.choice(start)
        x = fixed(program, mutate(rng, x))
        if error_of(program, kind, x) is None or rng.random() < .1:
            out.append((kind, x))
    return out


def line(program, i, case):
    kind, x = case
    if program == "multi_axis":
        return f"{i} {kind} {len(x)} " + " ".join(repr(v) for axis in x for v in axis)
    if program == "position_jerk_state":
        kind, x = "pjgeneral", general_case(x)
    return f"{i} {kind} " + " ".join(map(repr, x))


# ---------------------------------------------------------------------------
# Running and checking
# ---------------------------------------------------------------------------

def answers(command, lines, limit):
    """({id: tokens}, {id: "crash", "hang" or "malformed"}, seconds): what cannot be answered is halved until it is alone.
    The program has to answer each line once, in any order, and nothing else."""
    start, why = time.perf_counter(), "crash"
    try:
        run = subprocess.run([command], input="\n".join(lines) + "\n", text=True, capture_output=True, timeout=limit)
        spent = time.perf_counter() - start
        rows = [row.split() for row in run.stdout.splitlines()]
        if run.returncode == 0:
            if all(rows) and sorted(row[0] for row in rows) == sorted(line.split()[0] for line in lines):
                return {row[0]: row[1:] for row in rows}, {}, spent
            why = "malformed"
    except subprocess.TimeoutExpired:
        why = "hang"
    if len(lines) == 1:
        return {}, {lines[0].split()[0]: why}, time.perf_counter() - start
    half = len(lines) // 2
    a, b = (answers(command, part, limit) for part in (lines[:half], lines[half:]))
    return {**a[0], **b[0]}, {**a[1], **b[1]}, time.perf_counter() - start


def velocity_row(kind, x, tokens):
    status, *rest = tokens
    require(len(rest) == 3, "incorrect output width")
    t, a, v_end = numbers(rest)
    report, _ = check.check_velocity_results({"0": (kind, *x)}, {"0": (status == "ok", t, a, v_end, None, status)})
    require(not any(report.failed.values()), str({k: v for k, v in report.failed.items() if v}))
    if status != "ok":
        require(status in ("none", INVALID, "ErrorTrajectoryDuration") and not any((t, a, v_end)), "invalid error row")
        return
    v0, vf = Q(x[0]), Q(x[1])
    miss = abs(v0 + Q(a)*Q(t) - vf)
    require(miss <= max(Q("1e-8"), Q(8, 2**53) * max(abs(v0), abs(vf))), "profile misses its target")


def check_row(program, case, tokens):
    """Raises ValueError for a wrong row. Returns what the strict checker of the program says of a right one."""
    kind, x = case
    if program == "multi_axis":
        try:
            multi.check_line(kind, x, tokens)
        except AssertionError as error:
            raise ValueError(str(error)) from error
        return
    if program == "velocity":
        velocity_row(kind, x, tokens)
        return
    require(len(tokens) == 1 + WIDTHS[program], "incorrect output width")
    args = (x[0], x[1], x[2], x[4]) if program == "position" else tuple(x)
    return RESULT[program](args, tokens[0], numbers(tokens[1:]))


def duration(program, case, tokens):
    """The exact duration of an answer."""
    f = list(map(Q, tokens[1:])) if program != "multi_axis" else []
    if program in ("velocity", "position", "scurve"):
        return f[0]
    if program == "position_jerk":
        return 4*f[0] + 2*f[1] + f[2]
    if program == "brake":
        return sum(f[:8:2])
    if program in ("velocity_state", "position_state"):
        return sum(f[:3])
    if program == "position_jerk_state":
        return sum(t for t, _ in pjgeneral_phases(general_case(case[1]), f))
    if program == "position_jerk_general":
        return sum(t for t, _ in pjgeneral_phases(tuple(case[1]), f))
    g = [Q(x) for x in tokens[2:]]
    return max((4*g[i] + 2*g[i+1] + g[i+2] for i in range(0, len(g), 4)), default=Q(0))


def ruckig_line(program, i, case):
    """The case for tests/ruckig, or None where Ruckig has no such call."""
    kind, x = case
    if program == "multi_axis":
        if kind != "together" or not x:
            return None
        return f"{i} sync {len(x)} " + " ".join(f"{d!r} 0 0 0 0 {v!r} {a!r} {j!r}" for d, v, a, j in x)
    if kind == "with_duration" or program in ("position", "scurve") and x[4] != 0:
        return None
    return f"{i} {kind} " + " ".join(map(repr, x))


def work(job):
    program, binary, ruckig, seed, until = job
    rng = random.Random(seed)
    tally, found, slow = Counter(), {}, []

    def note(name, case, detail):
        tally[name] += 1
        if len(found.setdefault(name, [])) < KEEP:
            found[name].append({"case": case, "detail": detail})

    while time.time() < until:
        batch = draw(program, rng)
        lines = [line(program, i, case) for i, case in enumerate(batch)]
        rows, lost, spent = answers(binary, lines, 60)
        slow = sorted([*slow, (spent / len(batch), lines)], key=lambda x: x[0], reverse=True)[:2]
        for i, why in lost.items():
            note(f"FAIL {why}", batch[int(i)], why)
        for i, case in enumerate(batch):
            tokens = rows.get(str(i))
            tally["cases"] += 1
            if tokens is None:
                if str(i) not in lost:
                    note("FAIL no row", case, "")
                continue
            tally[tokens[0]] += 1
            try:
                check_row(program, case, tokens)
            except (ValueError, OverflowError, ZeroDivisionError) as error:
                note(f"FAIL {error}"[:90], case, " ".join(tokens))
        if not ruckig:
            continue
        asked = [text for i, case in enumerate(batch) if (text := ruckig_line(program, i, case))]
        theirs, gone, _ = answers(ruckig, asked, 3)
        for i, why in gone.items():
            note(f"Ruckig: {why}", batch[int(i)], why)
        for i, tokens in theirs.items():
            case, mine = batch[int(i)], rows.get(i)
            if mine is None:
                continue
            t = float(tokens[1])
            solved = int(tokens[0]) >= 0 and math.isfinite(t)
            tally["Ruckig answers" if solved else "Ruckig: no answer"] += 1
            if not solved:
                continue
            if mine[0] != "ok":
                if t <= T_HI:
                    note(f"only Ruckig answers ({mine[0]})", case, " ".join(tokens))
                continue
            best = duration(program, case, mine)
            if Q(t) < best * (1 - Q(1, 10**9)) - Q(1, 10**12):
                note("Ruckig is quicker", case, f"{float(best)!r} against {' '.join(tokens)}")
            elif Q(t) > best * (1 + Q(1, 10**9)) + Q(1, 10**12):
                tally["Ruckig is slower"] += 1
    worst = []
    for mean, lines in slow:
        each = max(((min(answers(binary, [row], 60)[2] for _ in range(3)), row) for row in lines[::4]))
        worst.append({"mean": mean, "one": each[0], "case": each[1]})
    return tally, found, worst


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", choices=PROGRAMS)
    parser.add_argument("binary")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--ruckig")
    parser.add_argument("--out")
    args = parser.parse_args()
    until = time.time() + args.seconds
    tally, found, slow = Counter(), {}, []
    with ProcessPoolExecutor(args.jobs) as pool:
        jobs = [(args.program, args.binary, args.ruckig, f"{args.program}/{args.seed}/{k}", until)
                for k in range(args.jobs)]
        for t, f, s in pool.map(work, jobs):
            tally += t
            slow += s
            for name, rows in f.items():
                found[name] = (found.get(name, []) + rows)[:KEEP]
    slow.sort(key=lambda x: x["mean"], reverse=True)
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"{args.program} seed {args.seed}: {tally['cases']} cases, {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for row in found.get(name, [])[:2]:
            print(f"             {row['case']} -> {row['detail']}"[:400])
    print("  slowest batch: {:.1f} us a case".format(1e6 * slow[0]["mean"]))
    if args.out:
        with open(args.out, "w") as stream:
            json.dump({"program": args.program, "seed": args.seed, "tally": tally, "found": found, "slow": slow[:4]},
                      stream, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
