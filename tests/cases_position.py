"""Test cases for spec/position-1dof.md: rest-to-rest moves, random and at the corners.

Prints one case per line: id position D v_max a_max 0 0
"""
import argparse
import math
import random


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-n", type=int, default=20000)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    out = []
    for v_max in (0.1, 1.0, 10.0):
        for a_max in (0.1, 1.0, 100.0):
            boundary = v_max ** 2 / a_max  # between triangle and trapezoid
            for D in (0.0, 1e-9, boundary, math.nextafter(boundary, 0), math.nextafter(boundary, math.inf),
                      1.0, 100.0):
                out.append((D, v_max, a_max))
    for _ in range(args.n):
        v_max = math.exp(rng.uniform(math.log(0.1), math.log(10)))
        a_max = math.exp(rng.uniform(math.log(0.1), math.log(100)))
        D = math.exp(rng.uniform(math.log(1e-4), math.log(1e3)))
        out.append((D, v_max, a_max))
    print("# id position D v_max a_max 0 0")
    for k, (D, v_max, a_max) in enumerate(out):
        print(f"p{k:05d} position {D!r} {v_max!r} {a_max!r} 0.0 0.0")


if __name__ == "__main__":
    main()
