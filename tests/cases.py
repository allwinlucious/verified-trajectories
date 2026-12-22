"""Test cases for spec/velocity-1dof.md: random inputs across the allowed ranges, plus every corner.

Prints one case per line: id kind v0 vf a_max a_min t_f  (t_f is 0 for `fastest`).
Deterministic: the same seed gives the same cases, so results can be compared line by line.
"""
import argparse
import math
import random

V, A_LO, A_HI, T_LO, T_HI = 1e6, 1e-6, 1e6, 1e-9, 1e13


def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def velocity(rng):
    """Mostly everyday magnitudes, sometimes the full range."""
    scale = rng.choice([1.0, 10.0, 1e3, V])
    return rng.uniform(-scale, scale)


def t_star(v0, vf, a_max, a_min):
    return (vf - v0) / a_max if vf >= v0 else (vf - v0) / a_min


def cases(n, seed):
    rng = random.Random(seed)
    out = []

    def add(kind, v0, vf, a_max, a_min, t_f=0.0):
        out.append((f"{kind[0]}{len(out):05d}", kind, v0, vf, a_max, a_min, t_f))

    # Corners of the envelope.
    accs = [A_LO, 1.0, A_HI]
    for v0 in [-V, -1.0, 0.0, 1.0, V]:
        for vf in [-V, -1.0, 0.0, 1.0, V, math.nextafter(v0, math.inf), math.nextafter(v0, -math.inf)]:
            if abs(vf) > V:
                continue
            for a_max in accs:
                for a_min in [-a for a in accs]:
                    add("fastest", v0, vf, a_max, a_min)
                    t = t_star(v0, vf, a_max, a_min)
                    for t_f in sorted({T_LO, T_HI, min(max(t, T_LO), T_HI)}):
                        add("with_duration", v0, vf, a_max, a_min, t_f)

    # Rounding edges of with_duration 3 and 5, found by the clean-room implementer (spec/velocity-1dof.md):
    # the exact quotient is within the limits but rounding the subtraction first pushes it past a_max.
    add("with_duration", -5 * 2.0 ** -39, 98304.0, 32768.0, -1.0, 3.0)
    add("with_duration", -17 * 2.0 ** -44, 8192.0, 8192.0, -1.0, 1.0)

    # Random inputs: half across the whole old allowed range, half practical (robot-joint-like magnitudes;
    # the accepted range is limits below 1e9 and durations up to 7e3, the corpus here still uses the old caps).
    for k in range(n):
        if k % 2:
            v0, vf = velocity(rng), velocity(rng)
            a_max, a_min = log_uniform(rng, A_LO, A_HI), -log_uniform(rng, A_LO, A_HI)
        else:
            v0, vf = rng.uniform(-10, 10), rng.uniform(-10, 10)
            a_max, a_min = log_uniform(rng, 0.1, 100), -log_uniform(rng, 0.1, 100)
        if rng.random() < 0.1:
            vf = v0  # no change needed
        add("fastest", v0, vf, a_max, a_min)
        t = t_star(v0, vf, a_max, a_min)
        # Around the fastest time: too short, exactly it, and longer.
        for factor in (rng.uniform(0.2, 0.999), 1.0, rng.uniform(1.001, 5.0)):
            t_f = min(max(t * factor, T_LO), T_HI)
            add("with_duration", v0, vf, a_max, a_min, t_f)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-n", type=int, default=20000, help="random cases (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    print("# id kind v0 vf a_max a_min t_f")
    for c in cases(args.n, args.seed):
        print(c[0], c[1], *(repr(float(x)) for x in c[2:]))


if __name__ == "__main__":
    main()
