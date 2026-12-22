"""Check velocity from any state edges, or measure both binaries on the same vstate case file."""
import math
import subprocess
import sys
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

from check_profiles import check, read_cases, rows
from vstate import t_star_dec


def edges(binary):
    tiny = math.ulp(0.)
    cases = [
        (1., 1., 1., 1., 1., 1.),
        (0., 2., -5., 1., 2., 4.),
        (0., 2., -5., -1., 2., 4.),
        (0., 2., 1.5, 1., 10., 1.),
        (tiny, 2., 1.5, 1., 10., 1.),
        (-tiny, 2., 1.5, 1., 10., 1.),
        (0., .5, 1/3, 1.5, 2., 3.),
        (0., 1., 1e-16, 1., 2., 1.),
        (0., 1., tiny, 1., 2., 1.),
        (0., 1., -tiny, 1., 2., 1.),
        (0., 0., math.nextafter(1., 2.), 0., 1., 1.),
        (tiny, 0., 2*tiny, 0., 1e-6, 1e-6),
        (0., tiny, 0., -tiny, 1e6, 1e-6),
        (0., 2*tiny, 0., tiny, 1e6, 1e-6),
        (0., tiny, tiny, -tiny, 1e-6, 1e6),
        (-2000., 1e-6, 2000., -1e-6, 1e-6, 1e6),
        (2000., 1e6, -2000., 1e6, 1e6, 1e-6),
        (0., 1e-6, tiny, 1e-6, 1e-6, 1e6),
    ]
    text = "".join(f"{i} vstate " + " ".join(map(repr, case)) + "\n"
                   for i, case in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        source, output = Path(work)/"cases", Path(work)/"results"
        source.write_text(text)
        output.write_text(result.stdout)
        count = check("velocity_state", source, output)
    print(f"{count} velocity_state optimality edge cases passed")


def compare(source, profiles, oracle):
    cases = read_cases(source, "velocity_state")
    with localcontext() as ctx:
        ctx.prec = 100
        opt = {i: t_star_dec(*map(float, case)) for i, case in cases.items()}
        for name, path in (("velocity_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                if i in errors or (status != "ok" if name == "velocity_state" else int(status) < 0):
                    raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                durations = fields[:3] if name == "velocity_state" else fields[:1]
                time = sum(Decimal(float(x)) for x in durations)
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i])))
            if errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        edges(sys.argv[1])
    else:
        compare(*sys.argv[1:])
