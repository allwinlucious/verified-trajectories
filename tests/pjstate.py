"""Jerk-limited position control between moving states (spec/position-jerk-state-1dof.md).

    python tests/pjstate.py              # reference checks + oracle when available
    python tests/pjstate.py cases > build/cases_pjstate.txt
    docker compose run --rm -T ruckig < build/cases_pjstate.txt > build/ruckig_pjstate.txt
    python tests/pjstate.py check build/cases_pjstate.txt build/ruckig_pjstate.txt --strict
"""

import argparse
import math
import random
import shutil
import subprocess
from decimal import Decimal, getcontext
from fractions import Fraction
from pathlib import Path

from pjerk import ULP, t_r, t_star as rest_t_star

getcontext().prec = 50
REL_TOL = Decimal(1000 * ULP)


def direct_side(d, lo, hi, a, j):
    """Compare D and D₀ exactly: rounding here can choose the far side of a jump."""
    d, lo, hi, a, j = map(Fraction, (d, lo, hi, a, j))
    mean, gap = (lo + hi) / 2, hi - lo
    if gap > a * a / j:
        diff = d - mean * (gap / a + a / j)
    elif gap == 0 or mean == 0:
        diff = d
    elif d * mean <= 0:
        diff = d - mean
    else:
        # With matching signs, square both sides of D = 2 mean sqrt(gap / j).
        diff = (d * d - 4 * mean * mean * gap / j) * (1 if mean > 0 else -1)
    return (diff > 0) - (diff < 0)


def two_ramps(x, lo, hi, a, j):
    """Time and displacement with peak hi + x and no cruise."""
    rise = t_r((hi - lo) + x, a, j)
    fall = t_r(x, a, j)
    return rise + fall, ((lo + hi + x) * rise + (2 * hi + x) * fall) / 2


def crossing(cap, value, target):
    """Bisect a below-to-above crossing; value need not be increasing below target."""
    lo, hi = Decimal(0), cap
    while hi - lo > hi * Decimal("1e-36"):
        mid = (lo + hi) / 2
        y = value(mid)
        if y == target:
            return mid
        if y < target:
            lo = mid
        else:
            hi = mid
    return hi


def t_star(d, v0, vf, v, a, j):
    lo, hi = sorted((v0, vf))
    side = direct_side(d, lo, hi, a, j)
    d, lo, hi, v, a, j = map(Decimal, (d, lo, hi, v, a, j))
    if side == 0:
        return t_r(hi - lo, a, j)
    if side < 0:
        d, lo, hi = d.copy_negate(), hi.copy_negate(), lo.copy_negate()
    cap = v - hi
    t_cap, d_cap = two_ramps(cap, lo, hi, a, j)
    if d >= d_cap:
        return t_cap + (d - d_cap) / v
    x = crossing(cap, lambda x: two_ramps(x, lo, hi, a, j)[1], d)
    return two_ramps(x, lo, hi, a, j)[0]


def displacement_bounds(t, v0, vf, v, a, j):
    t, lo, hi, v, a, j = map(Decimal, (t, *sorted((v0, vf)), v, a, j))
    if t < t_r(hi - lo, a, j):
        return None

    def upper(lo, hi):
        cap = v - hi
        t_cap, d_cap = two_ramps(cap, lo, hi, a, j)
        if t >= t_cap:
            return d_cap + v * (t - t_cap)
        if t == t_r(hi - lo, a, j):
            return two_ramps(Decimal(0), lo, hi, a, j)[1]
        x = crossing(cap, lambda x: two_ramps(x, lo, hi, a, j)[0], t)
        return two_ramps(x, lo, hi, a, j)[1]

    return -upper(hi.copy_negate(), lo.copy_negate()), upper(lo, hi)


# These distances and times come from integrating explicit ramps and cruises.
EXAMPLES = (
    ("both_triangular", (2.578125, 1, 0.6875, 3, 1, 1), Decimal("2.5")),
    ("both_saturated", (12, 0, 1, 4, 1, 1), Decimal(7)),
    ("moving_away", (0.875, -1, 0.75, 3, 1, 1), Decimal(4)),
    ("overshoot_return", (0.875, 0.75, -1, 3, 1, 1), Decimal(4)),
    ("cruise_at_limit", (7.125, 2, 0.5, 2, 1, 1), Decimal("4.5")),
    ("cruise_at_negative_limit", (-7.125, -2, -0.5, 2, 1, 1), Decimal("4.5")),
    ("just_reaches_limit", (3.125, 2, 0.5, 2, 1, 1), Decimal("2.5")),
    ("direct_ramp", (3, 1, 2, 3, 1, 1), Decimal(2)),
    ("zero_same_state", (0, 1, 1, 1, 2, 1), Decimal(0)),
    ("zero_rest", (0, 0, 0, 1, 2, 1), Decimal(0)),
    ("zero_displacement_loop", (0, 1, 0, 2, 1, 2), (3 + Decimal(13).sqrt()) / 2),
    ("duration_gap", (1.75, 1, 1, 2, 2, 1), None),
    ("acceleration_boundary", (1.875, 0, 0.75, 2, 1, 1), Decimal(3)),
    ("away_at_limit", (0.875, -1, 0.75, 1, 1, 1), Decimal(4)),
    ("opposite_limits", (0, 1, -1, 1, 1, 1), Decimal(3)),
    ("zero_same_negative", (0, -1, -1, 1, 2, 1), Decimal(0)),
    ("zero_same_interior", (0, 0.5, 0.5, 1, 2, 1), Decimal(0)),
)


def all_cases(n=20000):
    yield from ((tag, args) for tag, args, _ in EXAMPLES)
    for tag, d in (("direct_below", math.nextafter(3.0, 0)), ("direct_above", math.nextafter(3.0, math.inf))):
        yield tag, (d, 1, 2, 3, 1, 1)
    yield "rounded_direct", (2 / 3, 0.5, 1.5, 3, 3, 9)
    for v, a, j in ((1, 1, 1), (2, 10, 4), (5, 0.5, 10)):
        for d in (-100, -1, -0.01, 0.01, 1, 100):
            yield "rest", (d, 0, 0, v, a, j)
    for j in (10, 100, 1000, 10000):
        yield "jerk_limit", (1, 0.5, -0.5, 4, 1, j)
        yield "isolated_limit", (1.5, 1, 2, 3, 1, j)
    rng = random.Random(1)

    def log_uniform(lo, hi):
        return math.exp(rng.uniform(math.log(lo), math.log(hi)))

    for _ in range(n):
        v, a, j = log_uniform(0.1, 10), log_uniform(0.1, 100), log_uniform(1, 1e4)
        d = log_uniform(1e-4, 1e2) * rng.choice((-1, 1))
        yield "random", (d, rng.uniform(-v, v), rng.uniform(-v, v), v, a, j)


def case_lines():
    yield "# id pjstate D v0 vf v_max a_max j_max"
    for i, (tag, args) in enumerate(all_cases()):
        yield f"pj{i:05d}_{tag} pjstate " + " ".join(map(repr, args))


def rows(lines):
    out = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        key, *fields = line.split()
        if key in out:
            raise ValueError(f"duplicate id: {key}")
        out[key] = fields
    return out


# Exact input → (duration, midpoint velocity) for the loops and rounded direct ramp in the spec.
KNOWN = {
    (0, 1, 1, 1, 2, 1): (4 * math.sqrt(2), -1),
    (0, -1, -1, 1, 2, 1): (4 * math.sqrt(2), 1),
    (0, 0.5, 0.5, 1, 2, 1): (4, -0.5),
    (2 / 3, 0.5, 1.5, 3, 3, 9): (2 / 3, 1),
}


def compare(case_lines, result_lines, verbose=True):
    cases = rows(case_lines)
    results = rows(result_lines) if result_lines is not None else None
    if not cases:
        raise ValueError("empty case file")
    if results is not None and cases.keys() != results.keys():
        raise ValueError(f"missing or unknown result ids: {sorted(cases.keys() ^ results.keys())[:10]}")

    fails = known = 0
    worst = worst_other = (Decimal(0), "")
    for i, (key, (kind, *values)) in enumerate(cases.items()):
        args = tuple(map(float, values))
        d, v0, vf, v, a, j = args
        if (kind != "pjstate" or not all(map(math.isfinite, args)) or min(v, a, j) <= 0
                or max(abs(v0), abs(vf)) > v):
            raise ValueError(f"invalid pjstate case: {key}")
        t = verify_reference(key, args, i < 160)
        if results is None:
            continue

        code, duration, v_mid, p_end = results[key]
        actual = Decimal(float(duration))
        ok = (int(code) in (0, 1) and actual.is_finite() and actual >= 0
              and abs(float(v_mid)) <= v * (1 + 1e-12) and abs(float(p_end) - d) < 1e-8)
        relative = abs(actual - t) / t if t and actual.is_finite() else Decimal("Infinity")
        if t:
            worst = max(worst, (relative, key))
        if ok and args in KNOWN:
            time, mid = KNOWN[args]
            if math.isclose(float(actual), time, rel_tol=1e-14) and math.isclose(float(v_mid), mid, rel_tol=1e-14):
                known += 1
                if verbose:
                    print(f"Known difference: {key} Ruckig={duration}, T*={t:.17g}.")
                continue
        if t:
            worst_other = max(worst_other, (relative, key))
        if ok and (relative <= REL_TOL if t else actual == 0):
            continue

        fails += 1
        if verbose and fails <= 15:
            print(f"differs: {key} {results[key]} T*={t:.17g} inputs={args}")
    if verbose:
        print(f"{len(cases)} pjstate cases passed the Decimal reference checks.")
        if results is not None:
            print(f"Ruckig: {known} known differences, {fails} unexpected failures.")
            if worst[1]:
                print(f"Worst relative error for T* > 0: {worst[0]:.6g} ({worst[1]}).")
            if worst_other[1] and worst_other != worst:
                print(f"Excluding known differences: {worst_other[0]:.6g} ({worst_other[1]}).")
    return fails


def test_checker():
    """Don't let bad harness output pass, even on a known-difference input."""
    case = "x pjstate 0 1 1 1 2 1"
    good = "x 0 0 1 0"
    assert compare([case], [good], verbose=False) == 0
    for bad in ("x 0 1e-13 1 0", "x -1 0 1 0", "x 0 nan 1 0", "x 0 0 2 0", "x 0 0 1 1",
                "x 0 5.65685424949238 1 0", "x -1 5.65685424949238 -1 0"):
        assert compare([case], [bad], verbose=False) == 1, bad
    # The same relative tolerance as pjerk, even for a positive duration below 1 s.
    assert compare(["x pjstate 0.5 1 1 1 2 1"], ["x 0 0.500000000001 1 0.5"], verbose=False) == 1
    for cases, results in (([], []), ([case], []), ([case, case], [good]),
                           ([case], [good, good]), ([case], [good, "y 0 0 0 0"])):
        try:
            compare(cases, results, verbose=False)
        except ValueError:
            continue
        raise AssertionError((cases, results))


def self_test():
    test_checker()
    # Catches using a rest-to-rest ramp, incorrect phase distances, and clamping a reversal.
    for tag, args, expected in EXAMPLES:
        if expected is not None:
            actual = t_star(*args)
            assert abs(actual - expected) < Decimal("1e-30"), (tag, actual, expected)

    # Catches assuming all durations above the first feasible time are feasible.
    args = (1, 1, 2, 2, 1)
    d = Decimal("1.75")
    assert t_star(d, *args) < 2
    for duration, feasible in ((1, False), (2, True), (4, False), (6, True)):
        lower, upper = displacement_bounds(duration, *args)
        tol = Decimal("1e-30")
        assert (lower - tol <= d <= upper + tol) == feasible, (duration, lower, upper)

    # Catches rounding the direct-ramp branch down to the short solution on its jump side.
    assert t_star(math.nextafter(3.0, 0), 1, 2, 3, 1, 1) > 5
    assert Decimal(2) <= t_star(math.nextafter(3.0, math.inf), 1, 2, 3, 1, 1) < Decimal("2.001")
    # Same jump with an exact non-dyadic direct-ramp displacement (D₀ = 2/3).
    assert t_star(2 / 3, 0.5, 1.5, 3, 3, 9) > Decimal("0.8")
    assert t_star(Decimal("0.66666666666666666666666666666666666666666666666666666666"),
                  0.5, 1.5, 3, 3, 9) > Decimal("0.8")

    # Acceleration-only peak sqrt(1 + (0.5**2 + (-0.5)**2)/2) gives T = sqrt(5).
    limit = Decimal(5).sqrt()
    durations = [t_star(1, 0.5, -0.5, 4, 1, j) for j in (10, 100, 1000, 10000)]
    assert all(x > y for x, y in zip(durations, durations[1:] + [limit]))
    assert durations[-1] - limit < Decimal("0.001")
    # The acceleration-only direct ramp takes 1 s here, but is isolated.
    durations = [t_star(1.5, 1, 2, 3, 1, j) for j in (10, 100, 1000, 10000)]
    assert all(x > y for x, y in zip(durations, durations[1:] + [Decimal(5)]))
    assert durations[-1] - 5 < Decimal("0.001")


def verify_reference(tag, args, check_bounds):
    d, v0, vf, v, a, j = args
    t = t_star(*args)
    assert t == t_star(-d, -v0, -vf, v, a, j), (tag, args, "mirror")
    # Reverse time and reflect position about the midpoint, so velocities only swap.
    assert t == t_star(d, vf, v0, v, a, j), (tag, args, "time reversal")
    if v0 == vf == 0:
        expected, _ = rest_t_star(abs(d), v, a, j)
        assert abs(t - expected) < Decimal("1e-30"), (tag, args, t, expected)
    if check_bounds:
        lower, upper = displacement_bounds(t, v0, vf, v, a, j)
        assert min(abs(Decimal(d) - lower), abs(Decimal(d) - upper)) < Decimal("1e-30")
        for factor in (Decimal("0.5"), Decimal("0.999999")):
            shorter = displacement_bounds(t * factor, v0, vf, v, a, j)
            assert t == 0 or shorter is None or not shorter[0] <= Decimal(d) <= shorter[1], (tag, args)
    return t


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("cases")
    check = commands.add_parser("check")
    check.add_argument("cases", type=Path)
    check.add_argument("results", type=Path)
    check.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.command == "cases":
        for line in case_lines():
            print(line)
        return 0

    self_test()
    if args.command == "check":
        with args.cases.open() as cases, args.results.open() as results:
            fails = compare(cases, results)
        return int(args.strict and fails > 0)

    saved = Path("build/ruckig_pjstate.txt")
    if harness := shutil.which("ruckig-harness"):
        output = subprocess.check_output([harness], input="\n".join(case_lines()) + "\n", text=True)
        return int(compare(case_lines(), output.splitlines()) > 0)
    if saved.exists():
        print(f"Checking saved Ruckig results from {saved}.")
        with saved.open() as results:
            return int(compare(case_lines(), results) > 0)
    print("Reference only: run the cases → ruckig → check --strict pipeline for the oracle.")
    return compare(case_lines(), None)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        raise SystemExit(str(exc))
