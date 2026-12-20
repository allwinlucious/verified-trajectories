"""Integration tests for the four strict checker modes and their test fixture."""

import subprocess
import sys
import tempfile
from pathlib import Path

PROGRAMS = {
    "position": (
        "move position 1 1 1 0 0\nlong position 1 1 1 0 2\nshort position 1 1 1 0 1\n",
        "move ok 2.5 0.5 1 1 0", "move ok 2 1 0.5 0.5 0",
        ("long", "long none 0 0 0 0 0", "rejected a feasible duration"),
        ("tests/cases_duration.py", "position", "--profiles"),
    ),
    "scurve": (
        "move jerk 0 1 1 1 0\nlong jerk 0 -1 1 1 2\nshort jerk 0 1 1 1 1\n",
        "move ok 2.5 0.5 1 1 0", "move ok 2 1 0.5 0.5 0",
        ("long", "long none 0 0 0 0 0", "rejected a feasible duration"),
        ("tests/cases_duration.py", "jerk", "--profiles"),
    ),
    "position_jerk": (
        "move position 2 1 1 1 0\n",
        "move ok 1 0 2 0.5 2 0 0", "move ok 1 0 0 0.5 1 0 0",
        ("move", "move ok 1 0 0 2 4 0 0", "jerk over limit"),
        ("tests/pjerk.py", "cases", "--profiles"),
    ),
    "brake": (
        "move brake 1 0 1 1 1\ntight brake 0.5 1 1 1 1\n",
        "move ok 1 -0.5 1 0 1 0.5 0 0 0 0",
        "move ok 1 -0.25 0 0 1 0.25 0 0 0.75 0",
        ("tight", "tight ok 2 -0.9 0 0 0 0 0 0 0.7 -0.8", "velocity over limit inside phase"),
        ("tests/brake.py", "cases", "--profiles"),
    ),
}


def run(script, *args, data=None):
    return subprocess.run([sys.executable, script, *args], input=data, text=True,
                          capture_output=True, check=False)


def test_program(program, test, case_path, result_path):
    small, slow, wrong_target, extra, generator = test

    def fixture(cases):
        case_path.write_text(cases)
        generated = run("tests/reference/profiles.py", program, data=cases)
        generated.check_returncode()
        return generated.stdout

    def verify(output, error=None):
        result_path.write_text(output)
        checked = run("tests/check_profiles.py", program, str(case_path), str(result_path))
        if error is None:
            if checked.returncode:
                raise RuntimeError(checked.stderr)
            print(checked.stdout.strip())
        elif checked.returncode != 1 or error not in checked.stderr:
            raise RuntimeError(f"{program}: expected rejection for {error!r}, got {checked}")

    good = fixture(small)
    verify(good)
    first, *others = good.splitlines()

    def replace(line):
        return "\n".join([line, *others]) + "\n"

    verify(replace(slow), "duration outside the float optimality bound")
    verify(replace(wrong_target), "profile misses")
    fields = first.split()
    fields[-1] = "1"
    verify(replace(" ".join(fields)), "incorrect reported endpoint")
    fields[-1] = "nan"
    verify(replace(" ".join(fields)), "nonfinite number")
    fields[-1] = "inf"
    verify(replace(" ".join(fields)), "nonfinite number")
    verify(good + first + "\n", "duplicate result ID")
    verify("\n".join(others), "missing 1 result")
    verify(good + "unasked " + first.split(maxsplit=1)[1] + "\n", "unexpected result ID")
    verify(replace(first + " 0"), "incorrect output width")
    case_id, bad, error = extra
    verify("\n".join(bad if row.split()[0] == case_id else row for row in good.splitlines()), error)
    print(f"{program}: rejected 10 intentionally broken outputs")

    generated = run(*generator)
    generated.check_returncode()
    verify(fixture(generated.stdout))


def main():
    with tempfile.TemporaryDirectory() as work:
        case_path = Path(work) / "cases"
        result_path = Path(work) / "results"
        for program, test in PROGRAMS.items():
            test_program(program, test, case_path, result_path)


if __name__ == "__main__":
    main()
