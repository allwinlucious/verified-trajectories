"""Check binary64 position_jerk optimality edges against the built position_jerk binary."""
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from check_profiles import check


def main(binary):
    smallest = math.ulp(0.0)
    cases = [
        (0.0, 1e-6, 1e-6, 1e-6),        # zero distance, low limits
        (0.0, 1e6, 1e6, 1e6),           # zero distance, high limits
        (smallest, 1e-6, 1e-6, 1e6),    # subnormal D, high j
        (smallest, 1e-6, 1e-6, 1e-6),   # subnormal D, low j
        (smallest, 1e6, 1e6, 1e6),      # subnormal D, high all
        (2000.0, 1e-6, 1e6, 1e6),       # max D, min v, max a/j
        (2000.0, 1e6, 1e-6, 1e6),       # max D, max v, min a, max j
        (2000.0, 1e-6, 1e-6, 1e-6),     # max D, min limits
        (2000.0, 1e6, 1e6, 1e6),        # max D, max limits
        (2.0, 10.0, 1.0, 1.0),          # triangular/trapezoidal boundary
        (2.0, 1.0, 10.0, 1.0),          # no-cruise/cruise boundary (tri)
        (6.0, 2.0, 1.0, 1.0),           # no-cruise/cruise boundary (trap)
    ]
    text = "".join(f"{i} position {d!r} {v!r} {a!r} {j!r} 0.0\n"
                   for i, (d, v, a, j) in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        cases_path = Path(work) / "cases"
        results_path = Path(work) / "results"
        cases_path.write_text(text)
        results_path.write_text(result.stdout)
        count = check("position_jerk", cases_path, results_path)
    print(f"{count} position_jerk optimality edge cases passed")


if __name__ == "__main__":
    main(sys.argv[1])
