"""tests/check.py --oracle fails on missing, repeated and non-finite results, on no cases; it and range_test.py refuse python -O."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check

# One case for each program, with Ruckig's answer.
GOOD = {
    "velocity": ("fastest 0 1 1 -1 0", "0 1 1 1"),
    "position": ("position 1 1 1 0 0", "0 2 1 1"),
    "scurve": ("jerk 0 1 1 1 0", "0 2 1 1"),
    "position_jerk": ("position 2 1 1 1 0", "0 4 1 2"),
    "brake": ("brake 0 1 1 1 1", "0 2.4142135623730951 0 0"),
    "velocity_state": ("vstate 0 0 1 0 1 1", "0 2 0 1"),
    "position_state": ("pstate 1 0 0 1 1", "0 2 0 1"),
    "position_state_feasible": ("pstate 1 0 0 1 1 3", "0 3 0 1"),
    "position_jerk_state": ("pjstate 2 0 0 1 1 1", "0 4 1 2"),
    "position_jerk_general": ("pjgeneral 2 0 0 0 0 1 1 1", "0 4 1 2"),
    "sync": ("sync 1 2 0 0 0 0 1 1 1", "0 4 2 0 0"),
}


class Oracle(unittest.TestCase):
    def status(self, program, cases, results):
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder, "cases"), Path(folder, "results")
            for file, text in zip(files, (cases, results)):
                file.write_text(text)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return check.main([program, *map(str, files), "--oracle", "--strict"])

    def test_every_program_is_here(self):
        self.assertEqual(set(GOOD), set(check.ORACLE_PROGRAMS))

    def test_incomplete_or_nonfinite_results(self):
        for program, (case, answer) in GOOD.items():
            case, good = f"x {case}\n", f"x {answer}\n"
            nan = " ".join(["x 0"] + ["nan"] * (len(answer.split()) - 1)) + "\n"
            trials = {"good": (case, good, 0), "no cases": ("", "", 1), "only a comment": ("# x\n", "", 1),
                      "no results": (case, "", 1), "missing row": (case + case.replace("x", "y", 1), good, 1),
                      "repeated row": (case, good + good, 1), "unknown row": (case, good + "y" + good[1:], 1),
                      "NaN": (case, nan, 1)}
            for name, (cases, results, expected) in trials.items():
                with self.subTest(program=program, trial=name):
                    self.assertEqual(self.status(program, cases, results), expected)

    def test_refuses_to_run_without_asserts(self):
        folder = Path(check.__file__).parent
        for command in (("check.py", "selftest", "sync"), ("range_test.py", "corpus", "velocity", "edges")):
            for options, expected in (((), 0), (("-O",), 2)):
                with self.subTest(command=command, options=options):
                    run = subprocess.run([sys.executable, *options, folder / command[0], *command[1:]], capture_output=True)
                    self.assertEqual(run.returncode, expected, run.stderr)


if __name__ == "__main__":
    unittest.main()
