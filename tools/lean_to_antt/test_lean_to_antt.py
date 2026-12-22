#!/usr/bin/env python3
"""Tests for lean_to_antt.sh input handling.

Each test names the bug it catches: accepting an empty or malformed theorem
list would start an hours-long Lean/AnTT build and only then fail, and a
wrong module derivation would dump the wrong Lean module.
Run: python3 tools/lean_to_antt/test_lean_to_antt.py
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "lean_to_antt.sh"


def run(*args, env=None):
    return subprocess.run(
        ["sh", str(SCRIPT), *args], capture_output=True, text=True,
        env={**os.environ, **(env or {})},
    )


class InputHandling(unittest.TestCase):
    def test_missing_theorems_file_is_rejected(self):
        r = run("/nonexistent/theorems.txt", "/tmp/work-unused")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("theorems file", r.stderr)

    def test_empty_theorems_file_is_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# only a comment\n\n")
            name = f.name
        r = run(name, "/tmp/work-unused")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no theorems", r.stderr)

    def test_name_without_module_is_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("fastest_isLeast\n")
            name = f.name
        r = run(name, "/tmp/work-unused")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("fully qualified", r.stderr)

    def test_print_modules_derives_module_from_name(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# trial\nTrajectories.Velocity1D.fastest_isLeast\n")
            f.write("Trajectories.Position1D.fastest_isLeast\n")
            name = f.name
        r = run("--print-modules", name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # Sorted unique modules: order is irrelevant to the dump.
        self.assertEqual(
            r.stdout.split(),
            ["Trajectories.Position1D", "Trajectories.Velocity1D"],
        )

    def test_missing_antt_source_is_rejected_before_any_build(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("Trajectories.Velocity1D.fastest_isLeast\n")
            name = f.name
        r = run(name, "/tmp/work-unused", env={"ANTT_SRC": "/nonexistent/antt"})
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("ANTT_SRC", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
