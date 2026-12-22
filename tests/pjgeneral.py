"""Jerk-limited position between arbitrary states. See spec/position-jerk-general-1dof.md."""

import argparse
import math
import random
from decimal import Decimal as Dec

import pjstate


EPS = Dec("1e-36")


def roots(coeffs, lo, hi):
    """Split quadratics and higher at derivative zeros to catch tangencies."""
    if len(coeffs) == 2:
        x = -Dec(coeffs[1]) / coeffs[0]
        if lo < x < hi:
            yield x
        return

    def value(x):
        y = coeffs[0]
        for c in coeffs[1:]:
            y = y * x + c
        return y

    derivative = [c * (len(coeffs) - i - 1) for i, c in enumerate(coeffs[:-1])]
    left, f = lo, value(lo)
    if abs(f) <= EPS:
        yield lo
    for right in (*roots(derivative, lo, hi), hi):
        g = value(right)
        if abs(g) <= EPS:
            yield right
        if f * g < 0:
            lower, upper = left, right
            while upper - lower > EPS:
                mid = (lower + upper) / 2
                if mid == lower or mid == upper:
                    break
                if value(mid) * f > 0:
                    lower = mid
                else:
                    upper = mid
            yield upper
        left, f = right, g


def upper_times(d, v0, a0, vf, af, v, a):
    """All upper contacts, in units with jerk 1. p and -z are the switches."""
    left, right = v0 - a0*a0 / 2, vf - af*af / 2
    w = d + left*a0 - right*af + (a0**3 - af**3) / 6
    c = right - left
    aa = a * a

    def candidates():
        # No holds. x = p + z. A single +1 ramp has x = 0.
        if c == 0 and abs(w) <= EPS and af >= a0:
            yield a0, -a0, Dec(0), Dec(0)
        for x in roots([1, 0, 4*(left + right), -4*w, -c*c], Dec(0), 2*a):
            if x:
                yield (x + c/x) / 2, (x - c/x) / 2, Dec(0), Dec(0)
        # One hold. Exchanging the two virtual endpoints exchanges p and z.
        for u, b, swap in ((left, right, False), (right, left, True)):
            k = aa + b - u
            for y in roots([1, 2*a, k + u + b, 4*a*b, (u + b)*k - 2*a*w], -a, a):
                hold = (b + y*y - u - aa) / a
                yield (y, a, Dec(0), hold) if swap else (a, y, hold, Dec(0))
        # Two holds, solve for peak speed.
        constant = aa*(left + right) - left*left - right*right - 2*a*w
        for m in roots([2, 2*aa, constant], -v, v):
            yield a, a, (m - left - aa) / a, (m - right - aa) / a

    tol = Dec("1e-30")
    for p, z, h, k in candidates():
        if min(p - a0, z + af, p + z, a - p, a - z, h, k) < -tol:
            continue
        if p >= 0 and z >= 0 and left + p*p + p*h > v + tol:
            continue
        yield 2*(p + z) + h + k + af - a0

    # A speed-limit plateau splits the negative-jerk segment at acceleration zero.
    def ramp(gap):
        return 2*gap.sqrt() if gap <= aa else a + gap/a

    rise, fall = ramp(v - left), ramp(v - right)
    cruise = (w - ((v + left)*rise + (v + right)*fall) / 2) / v
    if cruise >= -tol:
        yield rise + fall + cruise + af - a0


def t_star(d, v0, a0, vf, af, v, a, j):
    args = tuple(map(Dec, (d, v0, a0, vf, af, v, a, j)))
    if not all(x.is_finite() for x in args) or min(v, a, j) <= 0 or max(abs(a0), abs(af)) > a:
        raise ValueError("invalid limits or acceleration")
    if a0 == af == 0:
        if max(abs(v0), abs(vf)) > v:
            raise ValueError("velocity outside limits")
        return pjstate.t_star(d, v0, vf, v, a, j)
    d, v0, a0, vf, af, v, a, j = args
    d, v0, vf, v = d*j*j, v0*j, vf*j, v*j
    if max(abs(v0), abs(vf), abs(v0+a0*abs(a0)/2), abs(vf-af*abs(af)/2)) > v:
        raise ValueError("insufficient velocity headroom")
    if d == 0 and v0 == vf and a0 == af:
        return Dec(0)
    return min(t for sign in (1, -1) for t in upper_times(
        sign*d, sign*v0, sign*a0, sign*vf, sign*af, v, a)) / j


EXAMPLES = (
    # Jerk -1 for two seconds reaches the speed cap. The extra 1/3 requires cruise.
    ("settle_cruise", (1, 0, 1, 0, -1, 0.5, 1, 1), Dec(8) / 3),
    ("behind", (-1, 0, -1, 0, 1, 0.5, 1, 1), Dec(8) / 3),
    ("overshoot_return", (4, -1, 1, -1, -1, 1.5, 1, 1), Dec(6) + Dec(8) / 9),
    ("same_positive", (0.5, 0, 1, 1, 1, 2, 1, 1), Dec(1)),
    ("same_negative", (-0.5, 0, -1, -1, -1, 2, 1, 1), Dec(1)),
    ("inward_at_limits", (0, -1, 1, 1, 1, 1, 1, 1), Dec(2)),
    ("identical", (0, 0, 1, 0, 1, 1, 1, 1), Dec(0)),
    ("single_jerk", (0, 0, -1, 0.5, 2, 1, 2, 3), Dec(1)),
)


def self_test():
    # Bisection must terminate when a Decimal ulp exceeds the absolute tolerance.
    scale = Dec("1e16")
    large, = roots([1, 0, -2*scale**2], scale, 2*scale)
    assert abs(large / scale - Dec(2).sqrt()) < EPS
    # A sign-change-only search loses tangential contact with an envelope.
    assert list(roots([1, -2, 1], Dec(0), Dec(2))) == [1]
    # The identical-state loop exception must not mask other incorrect results.
    case = ["x pjgeneral 0 0 1 0 1 1 1 1"]
    assert compare(case, ["x 0 4 0 0"], verbose=False) == 0
    for bad in ("x 0 3 0 0", "x 0 4 1 0", "x -1 4 0 0", "x 0 4 0 1", "x 0 nan 0 0"):
        assert compare(case, [bad], verbose=False) == 1, bad

    for tag, args, expected in EXAMPLES:
        actual = t_star(*args)
        assert abs(actual - expected) < Dec("1e-28"), (tag, actual, expected)

    # Exact upper contacts with nonzero endpoint accelerations. Each needs its
    # own polynomial branch, even if the reflected envelope has other roots.
    for tag, args, expected in (
        ("no_hold", (0.25, 0.03125, 0.25, 0.03125, 0.25), 2),
        ("negative_z", (0.875, 0.5, 1, 1.25, 1), 1),
        ("left_hold", (6.625, 0.5, 1, 2.25, 1), 4),
        ("right_hold", (6.625, 2.25, -1, 0.5, -1), 4),
        ("two_holds", (6, 0.5, 1, 0.5, 1), 6),
    ):
        times = upper_times(*map(Dec, (*args, 4, 1)))
        assert any(abs(t - expected) < Dec("1e-28") for t in times), tag
        assert abs(t_star(*args, 4, 1, 1) - expected) < Dec("1e-28"), tag
    # Equal nonzero accelerations can leave a gap right after duration zero.
    assert t_star(0.001, 0, 1, 0, 1, 1, 1, 1) >= 4

    # Regressions at isolated roots and both sides of the jerk-limited moving states direct-ramp jump.
    for tag, args in pjstate.all_cases(0):
        d, v0, vf, v, a, j = args
        assert t_star(d, v0, 0, vf, 0, v, a, j) == pjstate.t_star(*args), tag
    # Exercise the general polynomial equations independently of the jerk-limited moving states fast path.
    for tag, args, _ in pjstate.EXAMPLES:
        d, v0, vf, v, a, j = map(Dec, args)
        t = min(t for s in (j, -j) for t in upper_times(
            s*d*j, s*v0, Dec(0), s*vf, Dec(0), v*j, a)) / j
        assert abs(t - pjstate.t_star(*args)) < Dec("1e-28"), (tag, t)

    # Start headroom is forward, target headroom is backward.
    for args in ((1, 1, 1, 0, 0, 1, 1, 1), (1, 0, 0, 1, -1, 1, 1, 1)):
        try:
            t_star(*args)
        except ValueError:
            continue
        raise AssertionError(args)


def cases():
    for tag, args, _ in EXAMPLES:
        yield tag, args
    for tag, (d, v0, vf, v, a, j), _ in pjstate.EXAMPLES:
        if d:
            yield tag, (d, v0, 0, vf, 0, v, a, j)
    rng = random.Random(6)
    for _ in range(20000):
        v, a, j = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)

        def state():
            u = rng.uniform(-v, v)
            return u, rng.uniform(-min(a, math.sqrt(2*j*(v+u))), min(a, math.sqrt(2*j*(v-u))))

        v0, a0 = state()
        vf, back = state()
        yield "random", (rng.uniform(-12, 12), v0, a0, vf, -back, v, a, j)


def compare(case_lines, results, verbose=True):
    inputs, outputs = pjstate.rows(case_lines), pjstate.rows(results)
    if not inputs or inputs.keys() != outputs.keys():
        raise ValueError("empty cases or mismatched result ids")
    worst = (Dec(0), "")
    known = failures = 0
    for i, (key, (kind, *fields)) in enumerate(inputs.items()):
        if kind != "pjgeneral":
            raise ValueError(f"wrong kind: {key}")
        args = tuple(map(float, fields))
        d, v0, a0, vf, af, v, a, j = args
        t = t_star(*args)
        if i < 150:
            for other in (t_star(-d, -v0, -a0, -vf, -af, v, a, j),
                          t_star(d, vf, -af, v0, -a0, v, a, j)):
                assert abs(t - other) < Dec("1e-27"), (key, t, other)
        code, duration, mid, end = outputs[key]
        actual = Dec(float(duration))
        ok = (int(code) in (0, 1) and actual.is_finite() and actual >= 0
              and abs(float(mid)) <= v*(1+1e-12) and abs(float(end)-d) < 1e-8)
        if t < 0:
            raise ValueError(f"negative reference duration: {key}")
        error = abs(actual - t) / t if t and actual.is_finite() else Dec("Infinity")
        if t:
            worst = max(worst, (error, key))
        if ok and (error <= pjstate.REL_TOL if t else actual == 0):
            continue
        if (ok and args == (0, 0, 1, 0, 1, 1, 1, 1) and t == 0
                and actual == 4 and float(mid) == 0 and float(end) == 0):
            known += 1
            if verbose:
                print(f"Known difference: {key} Ruckig={duration}, T*=0.")
            continue
        failures += 1
        if verbose and failures <= 15:
            print(f"differs: {key} {outputs[key]} T*={t:.17g} inputs={args}")
    if verbose:
        print(f"{len(inputs)} cases, {known} known differences, {failures} unexpected differences.")
        print(f"Worst relative error for T* > 0: {worst[0]:.6g} ({worst[1]}).")
    return failures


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
        print("# id pjgeneral D v0 a0 vf af V A J")
        for i, (tag, row) in enumerate(cases()):
            print(f"pg{i:05d}_{tag} pjgeneral", *row)
        return 0
    self_test()
    if args.command == "check":
        return int(compare(args.cases, args.results) > 0 and args.strict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
