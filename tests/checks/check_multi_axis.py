"""An exact judge of joints that move together from rest to rest (docs/math.md, chapter 6).

Every number of an answer is read as the binary64 value it prints and compared as an exact fraction. The
one-axis optimum comes from the same exact comparison that checks a single joint.

A case is `id together|straight n` and for each axis `distance v_max a_max j_max`. The answer is `id ok n` and for each
axis `r h c k`, the phases r h r c r h r with the jerks k 0 -k 0 -k 0 k, or `id ErrorInvalidInput 0` or
`id ErrorTrajectoryDuration 0`.
"""
import math
from fractions import Fraction as Q

from common import INVALID, TOO_LONG, U, compare_position_jerk_time, require

L_LO, L_HI = 1e-6, 1e9
T_HI = Q(7000)
ETA = Q(1, 2**1070)
SPECK = Q(1, 2**1035)
FACTOR = 1 + 20 * U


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
