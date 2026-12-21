"""Check binary64 position_jerk optimality edges against the built position_jerk binary."""
import math
import subprocess
import sys
from fractions import Fraction as Q

from check_profiles import ETA, position_jerk_result


def run(binary, cases):
    text = "".join(f"{i} position {d!r} {v!r} {a!r} {j!r} 0.0\n"
                   for i, (_, (d, v, a, j)) in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    rows = [line.split() for line in result.stdout.splitlines()]
    assert [row[0] for row in rows] == list(map(str, range(len(cases)))), rows
    return rows


def main(binary):
    smallest = math.ulp(0.0)
    assert Q(smallest) == ETA
    cases = [
        ("zero distance, low limits", (0.0, 1e-6, 1e-6, 1e-6)),
        ("zero distance, high limits", (0.0, 1e6, 1e6, 1e6)),
        ("subnormal D, high j", (smallest, 1e-6, 1e-6, 1e6)),
        ("subnormal D, low j", (smallest, 1e-6, 1e-6, 1e-6)),
        ("subnormal D, high all", (smallest, 1e6, 1e6, 1e6)),
        ("max D, min v, max a/j", (2000.0, 1e-6, 1e6, 1e6)),
        ("max D, max v, min a, max j", (2000.0, 1e6, 1e-6, 1e6)),
        ("max D, min limits", (2000.0, 1e-6, 1e-6, 1e-6)),
        ("max D, max limits", (2000.0, 1e6, 1e6, 1e6)),
        ("triangular/trapezoidal boundary", (2.0, 10.0, 1.0, 1.0)),
        ("no-cruise/cruise boundary (tri)", (2.0, 1.0, 10.0, 1.0)),
        ("no-cruise/cruise boundary (trap)", (6.0, 2.0, 1.0, 1.0)),
    ]
    rows = run(binary, cases)
    for (name, (d, v, a, j)), row in zip(cases, rows):
        _, status, *tokens = row
        assert status == "ok", name
        fields = tuple(map(float, tokens))
        if d == 0.0:
            assert fields == (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), (name, fields)
        position_jerk_result((Q(d), Q(v), Q(a), Q(j), Q(0)), fields)
    print(f"{len(cases)} position_jerk optimality edge cases passed")


if __name__ == "__main__":
    main(sys.argv[1])
