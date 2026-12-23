"""Check jerk-limited moving states edges, or measure both binaries on the same pjstate case file.

    python tests/position_jerk_state_optimality.py BINARY
    python tests/position_jerk_state_optimality.py CASES PROFILES RUCKIG
"""
import math
import random
import subprocess
import sys
import tempfile
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from check_profiles import _t_star_dec, check, compare_position_jerk_state_time, read_cases, rows
from pjstate import KNOWN

TINY = math.ulp(0.)
EPS, ETA = Fraction(1, 2**52), Fraction(4, 2**1074)

# (D, v0, vf, v_max, a_max, j_max)
EDGES = [
    (0., 0., 0., 1., 1., 1.),                      # nothing to do
    (0., 1., 1., 1., 2., 1.),                      # nothing to do, moving at the limit
    (0., 1., -1., 1., 1., 1.),                     # overshoot and return
    (-3., 1., 1., 2., 1., 1.),                     # target behind
    (7.125, 2., .5, 2., 1., 1.),                   # cruise at the limit
    (3.125, 2., .5, 2., 1., 1.),                   # cruise of length zero
    (3., 1., 2., 3., 1., 1.),                      # direct ramp
    (math.nextafter(3., 0.), 1., 2., 3., 1., 1.),  # one ulp past the jump
    (math.nextafter(3., 4.), 1., 2., 3., 1., 1.),
    (2/3, .5, 1.5, 3., 3., 9.),                    # just below a non-dyadic jump
    (TINY, 0., 0., 1., 1., 1.),
    (-TINY, 0., 0., 1e-6, 1e6, 1e6),
    (TINY, 1., 1., 2., 1., 1.),
    (0., 0., TINY, 1., 1., 1.),
    (TINY, 0., 2*TINY, 1e-6, 1e-6, 1e-6),
    (0., TINY, -TINY, 1e6, 1e-6, 1e6),
    (0., 1., math.nextafter(1., 2.), 2., 1., 1.),
    (2000., 1e-6, -1e-6, 1e-6, 1e-6, 1e-6),        # refused: over 7000 s
    (-2000., 1e6, 1e6, 1e6, 1e6, 1e6),
    (2000., -1e6, -1e6, 1e6, 1e-6, 1e-6),          # refused: over 7000 s
    (0., 1e6, -1e6, 1e6, 1e6, 1e6),
    (1e-300, -1., -1., 2., 1e-6, 1e6),
]

# Where the stated bound has no room: the error exceeds the bound next to it.
TIGHT = [
    ("half the relative term", (3 + 2**-51, 3., 3., 3., 1., 1.), EPS/2, ETA),
    ("one unit less of the absolute term", (TINY, .2501, .2501, 1., 1., 1.), EPS, ETA - Fraction(1, 2**1074)),
]


def extremes(n):
    """Seeded cases over the whole input range, including subnormal differences."""
    rng = random.Random(2)

    def log_uniform(lo, hi):
        return math.exp(rng.uniform(math.log(lo), math.log(hi)))

    top = math.nextafter(1e9, 0.)
    for _ in range(n):
        v, a, j = (log_uniform(1e-6, top) for _ in range(3))
        v = max(1e-6, min(v, top))
        v0, vf = (rng.choice((rng.uniform(-v, v), v, -v, 0.)) for _ in range(2))
        if rng.random() < .25:
            vf = max(-v, min(v0 + rng.randint(-3, 3) * math.ulp(v0), v))
        d = rng.choice((log_uniform(1e-12, 2000), log_uniform(TINY, 1e-290), 0.)) * rng.choice((-1, 1))
        yield d, v0, vf, v, a, j


def run(binary, cases):
    text = "".join(f"{i} pjstate " + " ".join(map(repr, case)) + "\n"
                   for i, case in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        source, output = Path(work)/"cases", Path(work)/"results"
        source.write_text(text)
        output.write_text(result.stdout)
        count = check("position_jerk_state", source, output)
    times = []
    for line in result.stdout.splitlines():
        r1, h1, c, r2, h2 = (Fraction(float(x)) for x in line.split()[2:7])
        times.append(2*r1 + h1 + c + 2*r2 + h2)
    return count, times


def edges(binary):
    cases = EDGES + [case for _, case, _, _ in TIGHT] + list(extremes(400))
    count, times = run(binary, cases)
    print(f"{count} position_jerk_state edge cases passed")
    for (name, case, eps, eta), t in zip(TIGHT, times[len(EDGES):]):
        # Both witnesses are too short under the tighter bound.
        if compare_position_jerk_state_time((t + eta)/(1 - eps), *case) >= 0:
            raise ValueError(f"not tight: {name}")
        print(f"tight: {name} fails on {case}")


def compare(source, profiles, oracle):
    """Measure errors in ulps at the reference optimum rounded to binary64."""
    cases = read_cases(source, "position_jerk_state")
    with localcontext() as ctx:
        ctx.prec = 80
        opt = {i: _t_star_dec(*map(float, case)) for i, case in cases.items()}
        for name, path in (("position_jerk_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                ours = name == "position_jerk_state"
                if i in errors or (status != "ok" if ours else int(status) < 0):
                    raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                if ours:
                    r1, h1, c, r2, h2 = (Decimal(float(x)) for x in fields[:5])
                    time = 2*r1 + h1 + c + 2*r2 + h2
                else:
                    time = Decimal(float(fields[0]))
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i])))
            if errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")
            rest = [i for i, case in cases.items() if tuple(map(float, case)) not in KNOWN]
            if not rest:
                continue
            worst = max(rest, key=errors.get)
            print(f"{name} worst outside the {len(errors) - len(rest)} known differences:"
                  f" {errors[worst]:.8g} ulp at {worst}")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        edges(sys.argv[1])
    else:
        compare(*sys.argv[1:])
