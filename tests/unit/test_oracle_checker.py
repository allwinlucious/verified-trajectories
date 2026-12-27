"""tests/checks/check.py --oracle fails on missing, repeated and non-finite results, on no cases; it and range_test.py refuse python -O."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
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

    def test_a_run_that_compares_nothing_fails(self):
        """The least time is beyond 7000 s, where Ruckig's answers are not compared."""
        for program, beyond, answer in (("position", "position 100000 1 1 0 0", "-999 nan nan nan"),
                                        ("velocity", "fastest 0 100000 1 -1 0", "0 100000 1 100000")):
            case, good = GOOD[program]
            with self.subTest(program=program):
                self.assertEqual(self.status(program, f"x {beyond}\n", f"x {answer}\n"), 1)
                self.assertEqual(self.status(program, f"x {beyond}\ny {case}\n", f"x {answer}\ny {good}\n"), 0)

    def test_refuses_to_run_without_asserts(self):
        folder = Path(check.__file__).parents[1]
        for command in (("checks/check.py", "selftest", "sync"), ("random/range_test.py", "corpus", "velocity", "edges")):
            for options, expected in (((), 0), (("-O",), 2)):
                with self.subTest(command=command, options=options):
                    run = subprocess.run([sys.executable, *options, folder / command[0], *command[1:]], capture_output=True)
                    self.assertEqual(run.returncode, expected, run.stderr)


class Velocity(unittest.TestCase):
    """The strict check of the velocity binary's rows, without --oracle."""

    def status(self, cases, results):
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder, "cases"), Path(folder, "results")
            for file, text in zip(files, (cases, results)):
                file.write_text(text)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return check.main(["velocity", *map(str, files), "--strict"])

    def test_every_row_is_checked(self):
        case, good = "x fastest 0 1 1 -1 0\n", "x ok 1e0 1e0 1e0\n"
        refused, zeros = "y fastest nan 1 1 -1 0\n", "y ErrorInvalidInput 0 0 0\n"
        self.assertEqual(self.status(case + refused, good + zeros), 0)
        trials = {"duplicate case": (case + case, good), "duplicate result": (case, good + good),
                  "unknown result": (case, good + "z ok 1e0 1e0 1e0\n"), "missing result": (case + refused, good),
                  "short row": (case, "x ok 1 1\n"), "blank row": (case, good + "\n"),
                  "NaN endpoint": (case, "x ok 1 1 nan\n"), "wrong endpoint": (case, "x ok 1 1 1e300\n"),
                  "number in a refusal": (case + refused, good + "y ErrorInvalidInput 0 0 1\n"),
                  "NaN in a refusal": (case + refused, good + "y ErrorInvalidInput nan 0 0\n")}
        for name, (cases, results) in trials.items():
            with self.subTest(name):
                self.assertEqual(self.status(cases, results), 1)


if __name__ == "__main__":
    unittest.main()
