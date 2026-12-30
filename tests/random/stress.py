"""Random boundary cases for stress_library.py: those of range_test.py and mutations of them, by steps of a unit in the last place, powers of
two, zeros, subnormals, the ends of the range and one field copied to another. It also runs a program on rows, and halves a batch that crashes or
hangs until the case is alone.
"""
import functools
import math
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import cases
import range_test as rt
from common import (KINDS, brake_error, down, general_case, position_error, position_jerk_error, position_jerk_general_error, position_jerk_state_error, position_state_error, scurve_error,
                    up, velocity_error, velocity_state_error)

cases.jerk_profile_cases = functools.cache(cases.jerk_profile_cases)  # the same list for every batch
ERROR = {"position": position_error, "scurve": scurve_error, "position_jerk": position_jerk_error,
         "brake": brake_error, "velocity_state": velocity_state_error, "position_state": position_state_error,
         "position_jerk_state": position_jerk_state_error,
         "position_jerk_general": position_jerk_general_error}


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


def error_of(program, kind, x):
    if program == "velocity":
        return velocity_error(kind, *x)
    if program == "position":
        return position_error((x[0], x[1], x[2], x[4]))
    return ERROR[program](tuple(x))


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
