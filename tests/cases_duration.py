"""Test cases for the duration-only problems, random and at the corners.

    python tests/cases_duration.py position   # spec/position-1dof.md:  id position D v_max a_max 0 0
    python tests/cases_duration.py jerk       # spec/jerk-velocity-1dof.md:  id jerk v0 vf a_max j_max 0

Both have the same shape: an amount (distance, or velocity change) under a limit on its first derivative
and on its second, with a triangle/trapezoid boundary at amount = limit1² / limit2.
"""
import argparse
import math
import random


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("problem", choices=["position", "jerk"])
    p.add_argument("-n", type=int, default=20000)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    out = []
    for l1 in (0.1, 1.0, 10.0):
        for l2 in (0.1, 1.0, 100.0):
            boundary = l1 ** 2 / l2  # between triangle and trapezoid
            for amount in (0.0, 1e-9, boundary, math.nextafter(boundary, 0), math.nextafter(boundary, math.inf),
                           1.0, 100.0):
                out.append((amount, l1, l2))
    for _ in range(args.n):
        l1 = math.exp(rng.uniform(math.log(0.1), math.log(10)))
        l2 = math.exp(rng.uniform(math.log(0.1), math.log(100)))
        amount = math.exp(rng.uniform(math.log(1e-4), math.log(1e3)))
        out.append((amount, l1, l2))
    if args.problem == "position":
        print("# id position D v_max a_max 0 0")
        for k, (D, v_max, a_max) in enumerate(out):
            print(f"p{k:05d} position {D!r} {v_max!r} {a_max!r} 0.0 0.0")
    else:
        print("# id jerk v0 vf a_max j_max 0")
        for k, (dv, a_max, j_max) in enumerate(out):
            v0 = rng.uniform(-5, 5)
            vf = v0 + dv if rng.random() < 0.5 else v0 - dv  # both directions
            print(f"j{k:05d} jerk {v0!r} {vf!r} {a_max!r} {j_max!r} 0.0")


if __name__ == "__main__":
    main()
