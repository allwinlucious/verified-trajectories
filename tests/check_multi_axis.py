"""Cases and an exact checker for rattle/multi_axis (spec/multi-axis-rest.md).

    python tests/check_multi_axis.py cases [N] > build/multi_axis.txt
    python tests/check_multi_axis.py check build/multi_axis.txt build/multi_axis.out

Every number of an answer is read as the binary64 value it prints and compared as an exact fraction. The
one-axis optimum comes from the same exact comparison that checks rattle/position_jerk.
"""
import math
import random
import sys
from collections import Counter
from fractions import Fraction as Q

from common import INVALID, TOO_LONG, U, compare_position_jerk_time, require, rows

MODES = ("together", "straight")
L_LO, L_HI = 1e-6, 1e9
T_HI = Q(7000)
ETA = Q(1, 2**1070)
SPECK = Q(1, 2**1035)
FACTOR = 1 + 20 * U


def cases(n=4000, seed=1):
    """(mode, [(distance, v_max, a_max, j_max), ...]) pairs: ordinary moves, edges and errors."""
    rng = random.Random(seed)
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    out = []

    def axis(kind):
        sign = rng.choice((-1.0, 1.0))
        if kind == "ordinary":
            return (sign * log(-3, 1.5), log(-1, 1.5), log(-1, 2), log(0, 3))
        if kind == "wide":
            return (sign * log(-12, 6), log(-6, 8.9), log(-6, 8.9), log(-6, 8.9))
        if kind == "slow":
            return (sign * log(2, 5), log(-2, 0), log(-2, 0), log(-2, 0))
        require(kind == "still", f"unknown kind {kind}")
        return (rng.choice((0.0, -0.0)), log(-1, 1), log(-1, 1), log(0, 2))

    fixed = [
        [],
        [(0.0, 1.0, 1.0, 1.0)],
        [(0.0, 1.0, 1.0, 1.0)] * 3,
        [(1.0, 1.0, 1.0, 1.0)],
        [(1.0, 1.0, 1.0, 1.0), (-1.0, 1.0, 1.0, 1.0)],
        [(1.0, 1.0, 1.0, 1.0), (5e-324, 1.0, 1.0, 1.0)],
        [(1e-12, 1.0, 1.0, 1.0), (3e-12, 2.0, 2.0, 2.0)],
        [(1e-8, 1.0, 1.0, 1.0)],
        [(6e12, 9.9e8, 9.9e8, 9.9e8), (0.02, 1.0, 1.0, 1.0)],
        [(1.0, L_LO, 1.0, 1.0), (1.0, 1.0, 1.0, 1.0)],
        [(6999.0, 1.0, 1e3, 1e6), (1.0, 1.0, 1.0, 1.0)],
        [(7001.0, 1.0, 1e3, 1e6), (1.0, 1.0, 1.0, 1.0)],
        [(1.0, 1.0, 1.0, L_LO), (1.0, 1.0, 1.0, 1.0)],
        [(1e300, 1e8, 1e8, 1e8)],
        [(1.0, 0.0, 1.0, 1.0)],
        [(1.0, 1.0, L_HI, 1.0)],
        [(1.0, 1.0, 1.0, math.nextafter(L_LO, 0.0))],
        [(math.nan, 1.0, 1.0, 1.0)],
        [(math.inf, 1.0, 1.0, 1.0)],
        [(1e300, 1.0, 1.0, 1.0), (1.0, -1.0, 1.0, 1.0)],
    ]
    for axes in fixed:
        out += [(mode, axes) for mode in MODES]
    for _ in range(n):
        count = rng.choice((1, 2, 2, 3, 6, 7, 29, 30, 32))
        family = rng.choice(("ordinary",) * 6 + ("wide", "slow"))
        axes = [axis("still" if rng.random() < 0.08 else family) for _ in range(count)]
        out.append((rng.choice(MODES), axes))
    return out


def write_cases(items, stream):
    for index, (mode, axes) in enumerate(items):
        numbers = " ".join(repr(value) for axis in axes for value in axis)
        stream.write(f"m{index} {mode} {len(axes)} {numbers}".rstrip() + "\n")


def valid_axis(axis):
    distance, *limits = axis
    return math.isfinite(distance) and all(L_LO <= value < L_HI for value in limits)


def line(axes):
    """The line's distance and exact limits; None if nothing moves."""
    moving = [tuple(map(Q, axis)) for axis in axes if axis[0] != 0]
    if not moving:
        return None
    longest = max(abs(axis[0]) for axis in moving)
    return (longest, *(min(axis[i] * longest / abs(axis[0]) for axis in moving) for i in (1, 2, 3)))


def beyond(t, problem):
    """True if the fastest move of `problem` = (distance, v, a, j) takes longer than t."""
    return compare_position_jerk_time(t, *problem) < 0


def check_error(mode, axes, status):
    """Raises ValueError unless `status` is a legal error, or an answer is allowed here."""
    valid = len(axes) > 0 and all(map(valid_axis, axes))
    require((status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}")
    if not valid:
        return
    if mode == "together":
        late = any(beyond(T_HI, (abs(Q(d)), Q(v), Q(a), Q(j))) for d, v, a, j in axes if d != 0)
        require((status == TOO_LONG) == late, f"{status}: {'too long' if late else 'short enough'}")
        return
    problem = line(axes)
    if status == TOO_LONG:
        require(problem and beyond(T_HI * (1 - 2 * U), problem), "refused a move of 7000 s or less")
    else:
        require(not problem or not beyond(T_HI, problem), "answered a move of more than 7000 s")


def check_answer(mode, axes, profiles):
    """Every guarantee of an answer, exactly."""
    require(len(profiles) == len(axes), "one profile per axis")
    durations = []
    for index, (axis, profile) in enumerate(zip(axes, profiles)):
        d, v, a, j = map(Q, axis)
        require(all(map(math.isfinite, profile)), "nonfinite number")
        r, h, c, k = map(Q, profile)
        where = f"axis {index}: "
        require(r >= 0 and h >= 0 and c >= 0, where + "negative time")
        require(abs(k) <= j, where + "jerk limit")
        require(abs(k) * r <= (1 + 5 * U) * a, where + "acceleration limit")
        require(abs(k) * r * (r + h) <= (1 + 5 * U) * v, where + "velocity limit")
        require(k * d >= 0, where + "jerk against the distance")
        end = k * r * (r + h) * (2 * r + h + c)
        require(abs(end) <= abs(d), where + "passes the target")
        require(abs(end - d) <= 17 * U * abs(d) + SPECK, where + "misses the target")
        duration = 4 * r + 2 * h + c
        require(duration <= T_HI * (1 + 2 * U) + ETA, where + "longer than 7000 s")
        require(duration > 0 or d == 0, where + "stays still")
        durations.append(duration)
    # The contract compares binary64 values, so 0.0 and -0.0 are different here.
    if mode == "straight":
        require(len({tuple(map(float.hex, profile[:3])) for profile in profiles}) == 1, "the times differ")
        problems = [line(axes)] if line(axes) else []
    else:
        # An axis stays still only with the profile (0, 0, 0, 0). Any other one lasts the common duration T <= 7000 s.
        still = [set(map(float.hex, profile)) == {(0.0).hex()} for profile in profiles]
        moving = [t for t, stays in zip(durations, still) if not stays]
        require(not moving or max(moving) <= (1 + 2 * U) * min(moving) + ETA, "no common duration")
        require(not moving or min(moving) <= T_HI, "the common duration is longer than 7000 s")
        problems = [(abs(Q(d)), Q(v), Q(a), Q(j)) for d, v, a, j in axes if d != 0]
    slowest = max(durations)
    best = (slowest - ETA) / FACTOR
    require(best <= 0 or any(not beyond_or_equal(best, problem) for problem in problems), "not time-optimal")


def beyond_or_equal(t, problem):
    """True if the fastest move of `problem` takes less than t."""
    return compare_position_jerk_time(t, *problem) > 0


def check_line(mode, axes, tokens):
    """One result line, after its case ID."""
    status, count, *numbers = tokens
    count = int(count)
    if status != "ok":
        require(status in (INVALID, TOO_LONG) and count == 0 and not numbers, "malformed error")
        check_error(mode, axes, status)
        return status
    check_error(mode, axes, status)
    require(count == len(axes) and len(numbers) == 4 * count, "incomplete answer")
    profiles = [tuple(map(float, numbers[4 * i:4 * i + 4])) for i in range(count)]
    check_answer(mode, axes, profiles)
    return status


def read_cases(path):
    out = {}
    for _, (case_id, mode, count, *numbers) in rows(path, skip_input_comments=True):
        require(mode in MODES and len(numbers) == 4 * int(count) and case_id not in out, "bad case")
        out[case_id] = (mode, [tuple(map(float, numbers[4 * i:4 * i + 4])) for i in range(int(count))])
    require(bool(out), f"{path}: no cases")
    return out


def check(case_path, result_path):
    expected = read_cases(case_path)
    tally, failures, seen = Counter(), [], set()
    for _, (case_id, *tokens) in rows(result_path):
        try:
            require(case_id in expected and case_id not in seen, "unknown or repeated case")
            seen.add(case_id)
            mode, axes = expected[case_id]
            tally[mode, check_line(mode, axes, tokens)] += 1
        except (ValueError, OverflowError) as error:
            failures.append(f"{case_id}: {error}")
    failures += [f"{case_id}: no result" for case_id in expected.keys() - seen]
    for (mode, status), count in sorted(tally.items()):
        print(f"{mode:9} {status:24} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return not failures


if __name__ == "__main__":
    if sys.argv[1:2] == ["cases"]:
        write_cases(cases(*map(int, sys.argv[2:3])), sys.stdout)
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
