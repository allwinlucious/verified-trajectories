"""The lock on the proved promises (tools/statements.py) fails on a weaker promise, and only on a change of tokens."""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import statements  # noqa: E402

MOTION = "rattle/velocity/src/motion.rt"
LIB = "rattle/velocity/specs/Lib.antt"
CHECK = "rattle/velocity_state/src/check.rt"


# The libraries over the solvers: their promises are stated with the solvers' specs, so these lock them too.
OVER = ("motion", "ffi")


class Lock(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("rattle", "statements", ".github"):
            shutil.copytree(ROOT / folder, self.root / folder, ignore=shutil.ignore_patterns("bazel-*"))

    def edit(self, file, old, new):
        path = self.root / file
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def failing(self):
        """The crates whose statement no longer matches, and what the check prints."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            status = statements.main("check", self.root)
        names = {line.split("/")[1].split(".")[0] for line in out.getvalue().splitlines() if line.startswith("+++ ")}
        self.assertEqual(status, bool(names))
        return names, out.getvalue()

    def assert_fails(self, file, old, new, *crates):
        self.edit(file, old, new)
        self.assertEqual(self.failing()[0], set(crates))

    def test_records_are_current(self):
        self.assertEqual(statements.differences(ROOT), [])

    def test_every_binary_and_library_is_recorded(self):
        built = {p.parent.parent.name for p in ROOT.glob("rattle/*/src/main.rt")} | set(statements.LIBRARIES)
        self.assertEqual({p.stem for p in (ROOT / "statements").glob("*.txt")}, built)

    def test_weakened_bound(self):
        self.edit(LIB, "1 // (2 ^ 51) * best", "1 // (2 ^ 41) * best")
        names, report = self.failing()
        self.assertEqual(names, {"velocity", *OVER})
        self.assertIn("-  abs (val t - best) ≤ 1 // (2 ^ 51) * best", report)
        self.assertIn("+  abs (val t - best) ≤ 1 // (2 ^ 41) * best", report)

    def test_added_precondition(self):
        self.assert_fails(CHECK, "    ensures optimal {", "    requires { specs.Finite v0 }\n    ensures optimal {",
                          "velocity_state")

    def test_added_precondition_on_a_public_function(self):
        self.assert_fails(MOTION, "requires { specs.Duration t_f }",
                          "requires { specs.Duration t_f }\n    requires { specs.Velocity t_f }", "velocity")

    def test_dropped_claim(self):
        self.assert_fails(MOTION, "    ensures optimal { specs.OptimalResult v0 vf a_max a_min result }\n", "",
                          "velocity")

    def test_dropped_library_claim(self):
        self.assert_fails("rattle/motion/src/plan.rt", "    ensures planned { specs.Planned input.now result }\n", "",
                          "motion")

    def test_edited_spec_definition(self):
        self.assert_fails(LIB, "horizon = nat 7000", "horizon = nat 700", "velocity", *OVER)

    def test_edited_shared_spec(self):
        self.assert_fails("rattle/ramps/specs/Lib.antt", "abbrev pub scaled", "abbrev pub scales",
                          "position_state", "velocity_state", "position_jerk_state", "position_jerk_general",
                          "fixed_duration", "moving_axes", *OVER)

    def test_edited_model(self):
        self.assert_fails(MOTION, "(a, t) };", "(t, a) };", "velocity")

    def test_other_function_called(self):
        self.assert_fails("rattle/velocity/src/main.rt", "match run_case(", "match motion::plan(", "velocity")

    def test_unproved_module(self):
        self.assert_fails("rattle/velocity/BUILD.bazel", 'name = "velocity",',
                          'name = "velocity",\n    unproved = ["motion"],', "velocity")

    def test_update_accepts_a_change(self):
        self.edit(LIB, "horizon = nat 7000", "horizon = nat 700")
        self.assertEqual(statements.main("update", self.root), 0)
        self.assertEqual(self.failing()[0], set())

    def test_comments_layout_and_bodies_are_ignored(self):
        self.edit(LIB, "-- Canonical", "{- a {- nested -} comment -}\n-- Another\n-- Canonical")
        self.edit(LIB, "Between lo hi x = T (le lo x) × T (le x hi)",
                  "Between lo hi x =\n      T (le lo x)   -- lower\n      × T (le  x hi)")
        self.edit(MOTION, "requires { specs.Duration t_f }",
                  "// Rust comment {\n    requires {\n        specs.Duration t_f -- AnTT comment }\n    }")
        self.edit(MOTION, "let delta = vf - v0;", "/* { */ let delta = vf - v0; prove! { 1 // 2 ≡ 1 // 2 };")
        self.edit(CHECK, "return Err(Error::InvalidInput);", "{ return Err(Error::InvalidInput); }")
        self.assertEqual(self.failing()[0], set())

    def test_double_slash_is_division_in_a_clause(self):
        clause = statements.rust_tokens("ensures x { r ≡ n // 2 } // gone")
        self.assertEqual(clause, ["ensures", "x", "r ≡ n // 2"])


if __name__ == "__main__":
    unittest.main()
