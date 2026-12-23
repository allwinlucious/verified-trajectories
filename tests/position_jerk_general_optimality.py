"""Exercise the compiled P6 solver or compare exact duration sums with the reference."""
import math
import random
import subprocess
import sys
import tempfile
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

import pjgeneral
from check_profiles import ETA, check, general_replay, numbers, read_cases, rows
from pjgeneral_bounds import bounds


def invalid_inputs(binary):
    bad = ["nan 0 0 0 0 1 1 1", "inf 0 0 0 0 1 1 1", "1e300 0 0 0 0 1 1 1",
           "1 0 0 0 0 -1 1 1", "0 0 0 0 0 0 0 0", "0 9 0 9 0 1 1 1",
           "1 9 0 0 0 1 1 1", "0 1 1 0 0 1 1 1", "0 0 0 1 -1 1 1 1",
           "1 0 0", "x 0 0 0 0 1 1 1", "0 0 0 0 0 1 1 1 1"]
    data = "".join(f"{i} pjgeneral {case}\n" for i, case in enumerate(bad))
    data += "last pjgeneral 0 0 0 0 0 1 1 1\n"
    output = subprocess.check_output([binary], input=data, text=True).splitlines()
    if output[:-1] != [f"{i} invalid" for i in range(len(bad))] or not output[-1].startswith("last ok "):
        raise ValueError(f"unexpected response to invalid rows: {output}")
    print(len(bad), "invalid inputs rejected")


def edges(binary):
    tiny = math.ulp(0.)
    cases = [args for _, args, _ in pjgeneral.EXAMPLES]
    cases += [(*args, 4, 1, 1) for args in (
        (0.25, 0.03125, 0.25, 0.03125, 0.25),
        (0.875, 0.5, 1, 1.25, 1),
        (6.625, 0.5, 1, 2.25, 1),
        (6.625, 2.25, -1, 0.5, -1),
        (6, 0.5, 1, 0.5, 1))]
    cases += [(tiny, 1, 0, 1, 0, 2, 1, 1), (-tiny, 1, 0, 1, 0, 2, 1, 1),
              (tiny, 0, 0, 0, 0, 1, 1, 1),
              (tiny, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6),
              (0, tiny, 0, 0, 0, 1, 1, 1),
              (0, tiny, tiny, 0, 0, 1e6, 1e6, 1e6),
              (0, 0, tiny, 0, 0, 1, 1, 1),
              (tiny, 0, 1, 0, 1, 1, 1, 1),
              (math.nextafter(3., 0.), 1, 0, 2, 0, 3, 1, 1),
              (math.nextafter(3., 4.), 1, 0, 2, 0, 3, 1, 1),
              (-10000, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e-6),
              (10000, 0, 0, 0, 0, 1e-6, 1e-6, 1e-6),
              (-10000, 0, 0, 0, 0, 1e6, 1e6, 1e6),
              (-0.0004401230895697249, -4.401230947212526, 0, -4.401230792666694,
               0.0030909166386831046, 4.401230947212526, 4.540316968200775, 30.909166386831046),
              (-0.0002317177441827061, -2.3171780608159396, 0, -2.317176203849303,
               0.037139332727961244, 2.3171780608159396, 2.761051489175535, 371.39332727961244)]
    # A negative cruise, even below one ulp, can precede a gap in feasible times.
    jump = (-0.0019933333333333335, -0.1, 0, -0.099, 0.1, 0.1, 1, 5)
    cases += [jump, (*(-x for x in jump[:5]), *jump[5:]),
              (math.nextafter(jump[0], -math.inf), *jump[1:]),
              (math.nextafter(jump[0], math.inf), *jump[1:]),
              (-0.0004895833333333333, -0.1, 0, -0.09375, 2.5, 0.1, 10, 500),
              (-0.002377807281587995, -1.1890107625821256, 0, -1.1886893972177415,
               0.3213653643840813, 1.1890107625821256, 11.866290150963785, 160.68268219204066),
              (-0.0028628417546078914, -2.8629935258528825, 0, -2.8625382121179093,
               0.9106274699460213, 2.8629935258528825, 1.3466589754458342, 910.6274699460213)]
    # A full-jerk ramp through zero has exactly one admissible displacement
    # at its minimum duration. A one-bit miss must go through the search.
    cases += [(s*d, s*0.25, -s*0.5, s*0.625, s, 1, 1, 1)
              for s in (1, -1) for d in (0.375, math.nextafter(0.375, 1.))]
    # Independent switch rounding loses the short time when p and z nearly cancel.
    cases += [(-8.109624285376666e-05, -0.8101984623894128, -15.2793229650753, -0.8117263946859203,
               -15.2793229650753, 1.2888616402170534, 15.2793229650753, 527.2017430447977),
              (0.00011577644135042592, 1.1575025527815406, 5.261492431062086, 1.1580250603281432,
               5.188658500990983, 3.1422352891524463, 12.339594684797591, 806.4932549727596)]
    # A double root at p+z = 1/4 disappears one distance step above the tangent.
    cases += [(x, -0.2421875, 0.875, 0.1953125, 0.875, 1, 1.5, 1)
              for x in (-1/128, math.nextafter(-1/128, 0.), math.nextafter(-1/128, -1.))]
    # Scaled times above 2^52 and a subnormal in just one coordinate.
    cases += [(0, -1e6, 1e-6, 1e6, 1e-6, 1e6, 1e-6, 1e6),
              (10000, 1e6, 0, -1e6, 0, 1e6, 1e-6, 1e6),
              (tiny, 1, 0, 1, 0, 1, 1, 1),
              (tiny, 1, tiny, 1, tiny, 2, 1, 1),
              (0, 1, tiny, 1, 0, 2, 1, 1),
              (-1, 0, tiny, 0, 0, 1, 1, 1),
              (tiny, 0, 0, tiny, 0, 1, 1, 1),
              (tiny, 1, 0, 1, 0, 1, 1e6, 1e6),
              (-0., -0., -0., 0, 0, 1, 1, 1)]
    # Rounding both the total and the cruise down can lose two spacings.
    cases.append((7.944630754938178, 0.12370009290386419, -0.0026209585306311567,
                  0.4126231274086418, -0.757161306300012, 0.5445889542970745,
                  2.658772157400625, 17.95125036388621))
    # Reflection must preserve zero acceleration. A one-word speed deficit
    # or travel against the velocity must leave the cruise branch.
    cases += [(-7, -3, -0., -3, 0, 3, 2, 5),
              (10000, 1e-6, 0, 1e-6, 0, 1e-6, 1, 1e6),
              (2, math.nextafter(1., 0.), 0, 1, 0, 1, 1, 1),
              (-1, 1, 0, 1, 0, 1, 1, 1)]
    # Identical moving states, and a rising line and a cruise in the mirrored direction.
    cases += [(0, 0.5, -0.25, 0.5, -0.25, 1, 1, 1), (-0.375, -0.25, 0.5, -0.625, -1, 1, 1, 1),
              (-7, -3, 0, -3, 0, 3, 2, 5), (0, 0, 0, 0, 0, 1, 1, 1)]
    # At the speed cap the exact optimum is D/V. Halving either allowance fails.
    cases += [(math.nextafter(3., 4.), 3, 0, 3, 0, 3, 1, 1),
              (tiny, 1.25, 0, 1.25, 0, 1.25, 1, 1)]
    data = "".join(f"{i} pjgeneral " + " ".join(map(str, case)) + "\n"
                   for i, case in enumerate(cases))
    with tempfile.TemporaryDirectory() as work:
        source, output = Path(work)/"cases", Path(work)/"results"
        source.write_text(data)
        output.write_text(subprocess.check_output([binary], input=data, text=True))
        print(check("position_jerk_general", source, output), "edge cases passed")
        for (_, (i, status, *fields)), eps, eta in zip(
                list(rows(output))[-2:], (Q(1, 2**53), Q(1, 2**52)), (ETA, ETA/2)):
            case = tuple(map(Q, cases[int(i)]))
            time = general_replay(case, status, numbers(fields))
            best = case[0]/case[5]
            if abs(time-best) <= eps*best + eta:
                raise ValueError(f"{i} no longer witnesses tightness")


def ticks():
    """Round targets a single constant-jerk control interval ahead to binary64."""
    rng = random.Random(20261221)
    for i in range(15000):
        v, a, j = rng.uniform(.1, 5), rng.uniform(1, 20), rng.uniform(1, 1000)
        t = rng.choice((.0001, .0005, .001, .002, .005, .01))
        sign = rng.choice((-1, 1))
        u, b = rng.uniform(-v, v), rng.uniform(-a, a)
        slope = sign*j
        if i % 5 == 0:
            u, b = -sign*v, 0
        elif i % 5 == 1:
            b, slope = sign*a, 0
        elif i % 5 == 2:
            slope = rng.uniform(-j, j)
        d = u*t + b*t*t/2 + slope*t*t*t/6
        w, f = u + b*t + slope*t*t/2, b + slope*t
        if abs(w) > v or abs(f) > a:
            continue
        if max(abs(Q(u) + Q(b)*abs(Q(b))/(2*Q(j))),
               abs(Q(w) - Q(f)*abs(Q(f))/(2*Q(j)))) <= v:
            print(f"tick{i}", "pjgeneral", d, u, b, w, f, v, a, j)


def report_ticks(source, profiles):
    cases = read_cases(source, "position_jerk_general")
    total = len(cases)
    fallback = below = far = above = 0
    worst = Q(0)
    for _, (i, status, *fields) in rows(profiles):
        case = cases.pop(i)
        time = general_replay(case, status, numbers(fields))
        if status == "fallback":
            fallback += 1
            continue
        lo, hi = bounds(case)
        eta = ETA/case[-1]
        below += hi-time > hi/2**52 + eta
        far += 2*time < lo
        above += time-lo > lo/2**52 + eta
        worst = max(worst, (time-lo)/lo)
    if cases:
        raise ValueError("incomplete tick results")
    print(f"{total-fallback} ok, {fallback} fallback, {below+above} misses ({below} below, {far} below half, "
          f"{above} above), worst relative excess {float(worst):.6g}")
    if fallback or below or above:
        raise ValueError("one-tick replans failed the time bound")


def compare(source, profiles, oracle):
    cases = read_cases(source, "position_jerk_general")
    opt = {i: bounds(case) for i, case in cases.items()}
    for name, path in (("position_jerk_general", profiles), ("Ruckig", oracle)):
        errors = {}
        for _, (i, status, *fields) in rows(path):
            if i in errors or (status != "ok" if name != "Ruckig" else int(status) < 0):
                raise ValueError(f"{name} duplicate or unsuccessful result {i}")
            if name == "Ruckig":
                time = Q(float(fields[0]))
            else:
                sign, p, z, h, k, c = map(Q, map(float, fields))
                _, _, b, _, f, _, _, j = cases[i]
                time = (2*(p+z) + h+k+c + sign*(f-b))/j
            lo, hi = opt[i]
            spacing = math.ulp(float(lo))
            if spacing != math.ulp(float(hi)):
                raise ValueError(f"{i} unresolved binade")
            error = max(abs(time-lo), abs(time-hi))/Q(spacing)
            errors[i] = Decimal(error.numerator)/error.denominator
            if not hi:
                print(f"{name} {i} T* = 0, T = {time}, {errors[i]:.9g} ulp")
        if errors.keys() != opt.keys():
            raise ValueError(f"{name} incomplete results")
        worst = max((i for i in opt if opt[i][1]), key=errors.get)
        print(f"{name} worst upper bound for T* > 0: {errors[worst]:.9g} ulp at {worst}")


if __name__ == "__main__":
    if sys.argv[1:] == ["ticks"]:
        ticks()
    elif sys.argv[1] == "ticks":
        report_ticks(*sys.argv[2:])
    elif len(sys.argv) == 2:
        edges(sys.argv[1])
        invalid_inputs(sys.argv[1])
    else:
        compare(*sys.argv[1:])
