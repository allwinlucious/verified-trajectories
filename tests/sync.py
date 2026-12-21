"""Time-synchronized motion of many axes. See spec/sync-ndof.md.

    python tests/sync.py              # reference checks
    python tests/sync.py cases > build/cases_sync.txt
    docker compose run --rm -T ruckig < build/cases_sync.txt > build/ruckig_sync.txt
    python tests/sync.py check build/cases_sync.txt build/ruckig_sync.txt --strict

The reference mirrors Trajectories.SyncGeneral: an axis's feasible durations
are those with a motion of exactly that duration (PositionJerkGeneral1D's
exists_motion_iff: the velocity-endpoint lower bound holds and the
displacement lies between the attained envelopes L(T) and U(T)), and T_sync
is the least duration feasible for every axis at once (SyncGeneral.tSync,
shown to be a minimum by sync_isLeast). Per axis T* is pjgeneral.t_star.
"""

import argparse
import math
import random
from decimal import Decimal as Dec

import pjgeneral
import pjstate


KNOWN_AXIS = (0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0)  # D v0 a0 vf af V A J
BLOCKED_AXIS = KNOWN_AXIS
REST_AXIS = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)


def axis_t_star(axis):
    return pjgeneral.t_star(*axis)


def _upper_scaled(t, v0, a0, vf, af, v, a):
    """Greatest displacement in jerk-1 units, or None if no velocity profile.

    Follows spec/position-jerk-general-1dof.md, "Evaluating the envelopes":
    the falling line's intercept b is chosen so the extended peak velocities
    from both ends agree (m = l + p^2 + ph = r + z^2 + zk); if that peak is a
    physical one above the speed cap, both ramps are shortened to peak at
    the cap and the leftover time is cruise.
    """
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


def displacement_bounds(t, axis):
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


def feasible(t, axis):
    bounds = displacement_bounds(t, axis)
    if bounds is None:
        return False
    tol = 1e-9 * (1 + abs(axis[0]) + axis[5] * t)
    return bounds[0] - tol <= axis[0] <= bounds[1] + tol


def contact_times(axis):
    """All envelope-contact times of an axis, in seconds (both envelopes)."""
    d, v0, a0, vf, af, v, a, j = map(Dec, axis)
    times = set()
    for sign in (1, -1):
        for t in pjgeneral.upper_times(
                sign * d * j * j, sign * v0 * j, sign * a0,
                sign * vf * j, sign * af, v * j, a):
            if t >= 0:
                times.add(float(t / j))
    return sorted(times)


def t_sync(axes):
    """(T_sync, max_i T*_i): the least duration feasible for every axis.

    The least common duration at or above max_i T*_i is either that maximum
    itself or the end of a blocked interval of some axis, and a blocked
    interval ends where an envelope meets the displacement -- a contact
    time. Scanning those candidates in order and testing each with the
    envelope test therefore finds the least common duration.
    """
    stars = [float(axis_t_star(axis)) for axis in axes]
    t_max = max(stars)
    candidates = {t_max, *stars}
    for axis in axes:
        candidates.update(t for t in contact_times(axis)
                          if t >= t_max - 1e-9 * max(1.0, t_max))
    for t in sorted(candidates):
        if all(feasible(t, axis) for axis in axes):
            return t, t_max
    raise ValueError("no common feasible duration found among contact times")


def _rest_axis(rng):
    return (rng.uniform(-12, 12), 0.0, 0.0, 0.0, 0.0,
            rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20))


def _general_axis(rng):
    v, a, j = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)

    def state():
        u = rng.uniform(-v, v)
        return u, rng.uniform(-min(a, math.sqrt(2 * j * (v + u))),
                              min(a, math.sqrt(2 * j * (v - u))))

    v0, a0 = state()
    vf, back = state()
    return (rng.uniform(-12, 12), v0, a0, vf, -back, v, a, j)


def all_cases():
    yield "blocked", [BLOCKED_AXIS, REST_AXIS]
    yield "blocked_swapped", [REST_AXIS, BLOCKED_AXIS]
    yield "blocked_extra_rest", [BLOCKED_AXIS, REST_AXIS,
                                 (0.25, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)]
    yield "identical", [KNOWN_AXIS]
    yield "identical_rest", [KNOWN_AXIS, (0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)]
    yield "identical_copies", [KNOWN_AXIS, KNOWN_AXIS]
    rng = random.Random(7)
    for _ in range(3000):
        yield "rest", [_rest_axis(rng) for _ in range(rng.randint(2, 6))]
    for _ in range(4000):
        yield "random", [_general_axis(rng) for _ in range(rng.randint(2, 6))]
    for _ in range(2000):
        yield "mixed", [_rest_axis(rng) if rng.random() < 0.5 else _general_axis(rng)
                        for _ in range(rng.randint(2, 6))]
    for _ in range(994):
        # A rest axis whose T* lands inside the blocked axis's gap (0, 4)
        # pushes T_sync to the end of the gap.
        yield "blocked_biased", [BLOCKED_AXIS,
                                 (rng.uniform(0.25, 1.75), 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
                                 _rest_axis(rng)]


def case_lines():
    yield "# id sync n (D v0 a0 vf af V A J) per axis"
    for i, (tag, axes) in enumerate(all_cases()):
        flat = " ".join(repr(x) for axis in axes for x in axis)
        yield f"sy{i:05d}_{tag} sync {len(axes)} {flat}"


def _parse_cases(lines):
    cases = {}
    for key, fields in pjstate.rows(lines).items():
        if len(fields) < 2 or fields[0] != "sync":
            raise ValueError(f"wrong kind: {key}")
        n = int(fields[1])
        values = tuple(map(float, fields[2:]))
        if n < 1 or len(values) != 8 * n:
            raise ValueError(f"bad axis count: {key}")
        cases[key] = [values[i:i + 8] for i in range(0, len(values), 8)]
    return cases


def compare(case_lines, result_lines, verbose=True):
    inputs = _parse_cases(case_lines)
    outputs = pjstate.rows(result_lines)
    if not inputs or inputs.keys() != outputs.keys():
        raise ValueError("empty cases or mismatched result ids")
    worst = (Dec(0), "")
    known = failures = beyond = 0
    largest_excess = (0.0, "")
    for key, axes in inputs.items():
        t, t_max = t_sync(axes)
        if t > t_max + 1e-9:
            beyond += 1
            largest_excess = max(largest_excess, (t - t_max, key))
        fields = outputs[key]
        if len(fields) != 2 + 3 * len(axes):
            failures += 1
            if verbose and failures <= 15:
                print(f"differs: {key} malformed result {fields}")
            continue
        code, duration = fields[0], Dec(float(fields[1]))
        ends = tuple(map(float, fields[2:]))
        ok = (int(code) in (0, 1) and duration.is_finite() and duration >= 0 and all(
            abs(p - axis[0]) < 1e-8 and abs(v - axis[3]) < 1e-8 and abs(a - axis[4]) < 1e-8
            for (p, v, a), axis in zip(zip(ends[::3], ends[1::3], ends[2::3]), axes)))
        error = (abs(duration - Dec(str(t))) / Dec(str(t))
                 if t and duration.is_finite() else Dec("Infinity"))
        if t:
            worst = max(worst, (error, key))
        if ok and (error <= pjstate.REL_TOL if t else duration == 0):
            continue
        if (ok and t == 0 and duration == 4
                and any(axis == KNOWN_AXIS for axis in axes)
                and all(axis[0] == 0 and axis[1] == axis[3] and axis[2] == axis[4]
                        for axis in axes)):
            known += 1
            if verbose:
                print(f"Known difference: {key} Ruckig={fields[1]}, T_sync=0.")
            continue
        failures += 1
        if verbose and failures <= 15:
            print(f"differs: {key} {outputs[key]} T_sync={t:.17g} max T*={t_max:.17g} axes={axes}")
    if verbose:
        print(f"{len(inputs)} cases, {known} known differences, {failures} unexpected differences.")
        print(f"{beyond} cases with T_sync > max T* "
              f"(largest excess {largest_excess[0]:.6g} s, {largest_excess[1]}).")
        print(f"Worst relative error for T_sync > 0: {worst[0]:.6g} ({worst[1]}).")
    return failures


def self_test():
    # The identical-state axis is feasible at 0 and 4 but nowhere in between.
    assert feasible(0, BLOCKED_AXIS) and feasible(4, BLOCKED_AXIS)
    assert not any(feasible(t, BLOCKED_AXIS) for t in (1, 2, 3))
    # Rest to rest, T_sync is the slowest axis's T* (SyncGeneral's rest case).
    t, t_max = t_sync([REST_AXIS, (0.25, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)])
    assert t == t_max == float(axis_t_star(REST_AXIS)), (t, t_max)
    # The spec's worked example: the blocked interval pushes T_sync to 4.
    t, t_max = t_sync([BLOCKED_AXIS, REST_AXIS])
    assert t_max < 3.2 and abs(t - 4) < 1e-12, (t, t_max)
    # Axis order cannot matter.
    axes = [REST_AXIS, (1, 0.5, 0.5, -0.5, 0.25, 3, 2, 4)]
    assert t_sync(axes) == t_sync(axes[::-1])
    # The identical-state known difference is accepted only in its exact form.
    case = ["x sync 1 0 0 1 0 1 1 1 1"]
    assert compare(case, ["x 0 4 0 0 1"], verbose=False) == 0
    for bad in ("x 0 3 0 0 1", "x 0 4 1 0 1", "x -1 4 0 0 1", "x 0 nan 0 0 1"):
        assert compare(case, [bad], verbose=False) == 1, bad


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("cases")
    check = commands.add_parser("check")
    check.add_argument("cases", type=argparse.FileType())
    check.add_argument("results", type=argparse.FileType())
    check.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.command == "cases":
        for line in case_lines():
            print(line)
        return 0
    self_test()
    if args.command == "check":
        return int(compare(args.cases, args.results) > 0 and args.strict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
