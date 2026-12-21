"""Check binary64 brake optimality edges against the built brake binary."""
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from check_profiles import check


def main(binary):
    smallest = math.ulp(0.0)
    a_cancel = math.nextafter(1.0, 2.0)
    cases = [
        # Zero state at low and high limits
        (0.0, 0.0, 1e-6, 1e-6, 1e-6),
        (0.0, 0.0, 1e6, 1e6, 1e6),
        # Subnormal T* and scaling of near-rest states
        (0.0, smallest, 1.0, 1.0, 1.0),
        (0.0, -smallest, 1.0, 1.0, 1.0),
        (0.0, smallest, 1e-6, 1e6, 1e-6),
        (smallest, 0.0, 1e-6, 1e6, 1e-6),
        (-smallest, 0.0, 1e-6, 1e6, 1e-6),
        (smallest, smallest, 1e-6, 1e6, 1e-6),
        (-smallest, smallest, 1e-6, 1e6, 1e-6),
        # Limit range corners (1e-6 and 1e6)
        (1e6, 0.0, 1e-6, 1e6, 1e6),
        (-1e6, 0.0, 1e-6, 1e6, 1e6),
        (1e6, 0.0, 1e6, 1e-6, 1e6),
        (1e-6, 0.0, 1e-6, 1e-6, 1e-6),
        (1e-6, 0.0, 1e6, 1e6, 1e-6),
        (0.0, 1e-6, 1e-6, 1e-6, 1e6),
        # A one-ulp hold disappears when the rounded root equals the cap.
        (-math.nextafter(1.0, 2.0), 0.0, 1.0, 1.0, 2.0),
        # Envelope switch (w = 0 and adjacent floats) and FMA cancellation
        (-0.5, 1.0, 1.0, 1.0, 1.0),
        (0.5, -1.0, 1.0, 1.0, 1.0),
        (math.nextafter(-0.5, -math.inf), 1.0, 1.0, 1.0, 2.0),
        (math.nextafter(-0.5, 0.0), 1.0, 1.0, 1.0, 2.0),
        (-(a_cancel * a_cancel / 2.0), a_cancel, 2.0, 1.0, 2.0),
        (a_cancel * a_cancel / 2.0, -a_cancel, 2.0, 1.0, 2.0),
        # Tight headroom (a0^2 = 2 * j * (v_max - |v0|))
        (0.5, 1.0, 2.0, 1.0, 1.0),
        (-0.5, -1.0, 2.0, 1.0, 1.0),
    ]
    text = "".join(f"{i} brake {v0!r} {a0!r} {am!r} {j!r} {vm!r}\n"
                   for i, (v0, a0, am, j, vm) in enumerate(cases))
    result = subprocess.run([binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        cases_path = Path(work) / "cases"
        results_path = Path(work) / "results"
        cases_path.write_text(text)
        results_path.write_text(result.stdout)
        count = check("brake", cases_path, results_path)
    print(f"{count} brake optimality edge cases passed")


if __name__ == "__main__":
    main(sys.argv[1])
