"""Check binary64 velocity optimality edges against the built velocity binary."""
import subprocess
import sys
from fractions import Fraction

from check import ETA, t_star


def run(binary, kind, cases):
    text = "".join(f"{i} {kind} {' '.join(map(str, case))}\n"
                   for i, case in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    rows = [line.split() for line in result.stdout.splitlines()]
    assert [row[0] for row in rows] == list(map(str, range(len(cases)))), rows
    return rows


def main(binary):
    smallest = float(ETA)
    cases = [
        ("zero change", (1.0, 1.0, 1e-6, -1e6)),
        ("positive underflow", (0.0, smallest, 1e6, -1e-6)),
        ("negative underflow", (smallest, 0.0, 1e-6, -1e6)),
        ("tiny driving limit", (-2.0**-8, 2.0**-8, 2.0**-19, -1e6)),
        ("tiny braking limit", (2.0**-8, -2.0**-8, 1e6, -2.0**-19)),
        ("rounded-down driving time", (-2.0**-54, 1.0, 3.0, -1e-6)),
        ("rounded-down braking time", (2.0**-54, -1.0, 1e-6, -3.0)),
    ]
    fastest = run(binary, "fastest", [(*inputs, 0.0) for _, inputs in cases])
    fixed = []
    for (name, inputs), (_, status, time, _, _) in zip(cases, fastest):
        assert status == "ok", name
        time = float(time)
        ideal = t_star(*inputs)
        if name == "zero change":
            assert time == ideal == 0, name
        elif "underflow" in name:
            assert time == 0 < ideal <= ETA, name
        elif "rounded-down" in name:
            assert time < float(ideal), name
        assert abs(Fraction(time) - ideal) <= Fraction(1, 2**51) * ideal + ETA, name
        fixed.append((*inputs, max(time, 1e-9)))
    for (name, _), (_, status, time, _, _), request in zip(
        cases, run(binary, "with_duration", fixed), fixed
    ):
        assert status == "ok" and float(time) == request[-1], name
    for row in run(binary, "fastest", [(-1e6, 1e6, 1e-6, -1e6, 0.0), (1e6, -1e6, 1e6, -1e-6, 0.0)]):
        assert row[1] == "ErrorTrajectoryDuration", row
    print(f"{len(cases)} velocity optimality edge cases passed")


if __name__ == "__main__":
    main(sys.argv[1])
