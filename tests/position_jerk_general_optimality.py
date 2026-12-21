"""Exercise the compiled P6 solver or compare exact duration sums with the reference."""
import math
import subprocess
import sys
import tempfile
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

import pjgeneral
from check_profiles import check, read_cases, rows
from pjgeneral_bounds import bounds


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
              (-10000, 0, 0, 0, 0, 1e6, 1e6, 1e6)]
    data = "".join(f"{i} pjgeneral " + " ".join(map(str, case)) + "\n"
                   for i, case in enumerate(cases))
    result = subprocess.run([binary], input=data, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        source, output = Path(work)/"cases", Path(work)/"results"
        source.write_text(data)
        output.write_text(result.stdout)
        print(check("position_jerk_general", source, output), "edge cases passed")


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
    if len(sys.argv) == 2:
        edges(sys.argv[1])
    else:
        compare(*sys.argv[1:])
