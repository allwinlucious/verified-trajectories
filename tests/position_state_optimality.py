"""Check position from any state edges, or measure both binaries on the same pstate case file."""
import math
import subprocess
import sys
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

from check_profiles import check, read_cases, rows
from pstate import t_star


def edges(binary):
    tiny = math.ulp(0.)
    cases = [
        (1., 1., 1., 1., 1.),
        (0., 1., 1., 1., 1.),
        (0., 1., -1., 2., 1.),
        (1., 2., 0., 5., 1.),
        (-1., -2., 0., 5., 1.),
        (0., 2., 1.5, 10., 1.),
        (tiny, 3., 3., 3., 2.),
        (-tiny, 3., 3., 3., 2.),
        (tiny, -3., -3., 3., 2.),
        (-tiny, -3., -3., 3., 2.),
        (0., 0., math.nextafter(1., 2.), 2., 1.),
        (tiny, 0., 2*tiny, 1e-6, 1e-6),
        (0., tiny, -tiny, 1e6, 1e-6),
        (0., 2*tiny, tiny, 1e6, 1e-6),
        (0., tiny, -tiny, 1e-6, 1e6),
        (-10000., -1e-6, 1e-6, 1e-6, 1e6),
        (10000., 1e-6, -1e-6, 1e-6, 1e6),
        (2., 0., 0., 1., 1.),
        (-2., 0., 0., 1., 1.),
        (0.5, 1., 1., 1., 1.),
        (-0.5, -1., -1., 1., 1.),
        (5., 2., -2., 2., 1.),
        (-5., -2., 2., 2., 1.),
        (0., -2., 2., 2., 3.),
    ]
    text = "".join(f"{i} pstate " + " ".join(map(repr, case)) + "\n"
                   for i, case in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        source, output = Path(work)/"cases", Path(work)/"results"
        source.write_text(text)
        output.write_text(result.stdout)
        count = check("position_state", source, output)
    print(f"{count} position_state optimality edge cases passed")


def compare(source, profiles, oracle):
    cases = read_cases(source, "position_state")
    with localcontext() as ctx:
        ctx.prec = 100
        opt = {i: t_star(*map(float, case)) for i, case in cases.items()}
        for name, path in (("position_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                if i in errors or (status != "ok" if name == "position_state" else int(status) < 0):
                    if name == "position_state":
                        raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                    continue
                durations = fields[:3] if name == "position_state" else fields[:1]
                time = sum(Decimal(float(x)) for x in durations)
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i]))) if opt[i] else abs(time - opt[i])
            if name == "position_state" and errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        edges(sys.argv[1])
    else:
        compare(*sys.argv[1:])
