#!/usr/bin/env python3
"""Tests for lean_to_antt.sh: input handling, and the run with stand-in tools.

Each test names the bug it catches: accepting an empty or malformed theorem
list would start an hours-long Lean/AnTT build and only then fail, and a
step that reuses old output could print PASSED for sources that no longer
hold.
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

    def test_missing_antt_source_is_rejected_before_any_build(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("Trajectories.Velocity1D.fastest_isLeast\n")
            name = f.name
        r = run(name, "/tmp/work-unused", env={"ANTT_SRC": "/nonexistent/antt"})
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("ANTT_SRC", r.stderr)


# Stand-ins for lean, lake, cargo and the translator: each logs its call, and a
# file named after a step in the temporary folder makes that step fail.
FAKES = {
    "bin/lean": """
case $1 in
  --version) echo "Lean (version 4.35.0, fake)" ;;
  --print-prefix) echo "$T/sysroot" ;;
esac""",
    "bin/lake": """
echo "lake $*" >> "$T/log"
[ ! -e "$T/fail-lake" ]""",
    "bin/cargo": """
echo "cargo $*" >> "$T/log"
case "$*" in
  *antt-core*) [ ! -e "$T/fail-cargo" ] || exit 101; bins="antt antt-core" ;;
  *) bins=tr ;;
esac
while [ "$1" != --target-dir ]; do shift; done
mkdir -p "$2/release"
for x in $bins; do
  printf '#!/bin/sh\\n' > "$2/release/$x"; chmod +x "$2/release/$x"
done""",
    "sysroot/bin/lean": 'exec "$T/bin/lean" "$@"',
    "sysroot/bin/leanc": """
while [ "$1" != -o ]; do shift; done
cp "$T/dump" "$2"; chmod +x "$2\"""",
    "dump": """
echo "dump $*" >> "$T/log"
[ ! -e "$T/fail-dump" ] || exit 1
: > "$1\"""",
}
CHECK_PY = """
import os, sys
work, names = sys.argv[1], sys.argv[3:]
with open(os.environ["T"] + "/log", "a") as log:
    print("check", *names, file=log)
os.makedirs(work + "/statements", exist_ok=True)
print("PASSED: fake")
"""


class Run(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = t = Path(tmp.name)
        for path, body in FAKES.items():
            self.write(path, "#!/bin/sh\n" + body + "\n")
            (t / path).chmod(0o755)
        for path in ("antt/Cargo.toml", "antt/lib/x", "antt/mathlib/tools/translate/base/TrOv.lean",
                     "antt/mathlib/tools/translate/lean/Dump.lean", "lean/lakefile.toml"):
            self.write(path, "")
        self.write("antt/mathlib/tools/check.py", CHECK_PY)
        self.write("lean/Trajectories.lean",
                   "import Trajectories.BlendAstra\nimport Trajectories.BlendAstraRate\n")
        (t / "lean/.lake/packages/mathlib").mkdir(parents=True)
        # Left over from an earlier build of every module.
        for m in ("BlendAstra", "BlendAstraRate"):
            self.write(f"lean/.lake/build/lib/lean/Trajectories/{m}.olean", "")

    def write(self, path, text):
        (self.t / path).parent.mkdir(parents=True, exist_ok=True)
        (self.t / path).write_text(text)

    def run_script(self, *names, **env):
        self.write("theorems.txt", "\n".join(names or ["Trajectories.BlendAstra.rate_isLeast"]))
        self.write("log", "")
        t = self.t
        return run(str(t / "theorems.txt"), str(t / "work"), env={
            "T": str(t), "PATH": f"{t}/bin:{os.environ['PATH']}", "ANTT_SRC": str(t / "antt"),
            "LEAN_DIR": str(t / "lean"), "JOBS": "1", **env})

    def log(self, step):
        return [c for c in (self.t / "log").read_text().splitlines() if c.startswith(step + " ")]

    def assert_no_verdict(self, r):
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("PASSED", r.stdout)

    def test_source_that_no_longer_builds_is_not_passed_from_old_oleans(self):
        self.assertEqual(self.run_script().returncode, 0)
        (self.t / "fail-lake").touch()
        self.assert_no_verdict(self.run_script())

    def test_antt_that_no_longer_builds_does_not_leave_old_kernels_to_judge(self):
        self.assertEqual(self.run_script().returncode, 0)
        (self.t / "fail-cargo").touch()
        self.assert_no_verdict(self.run_script())

    def test_failed_rerun_leaves_no_earlier_verdict(self):
        self.assertEqual(self.run_script().returncode, 0)
        (self.t / "fail-dump").touch()
        self.assert_no_verdict(self.run_script())
        for old in ("check.log", "statements", "lean.dump"):
            self.assertFalse((self.t / "work" / old).exists(), old)

    def test_interrupted_draft_cleanup_leaves_no_earlier_verdict(self):
        self.assertEqual(self.run_script("A.one").returncode, 0)
        self.write("work/out/draft", "A.one")
        self.write("bin/rm", """#!/bin/sh
for path in "$@"; do
  if [ "$path" = "$T/work/out" ]; then
    /bin/rm "$path/draft"
    kill -KILL "$$"
  fi
done
exec /bin/rm "$@"
""")
        (self.t / "bin/rm").chmod(0o755)
        r = self.run_script("B.two")
        self.assertEqual(r.returncode, 137, r.stdout + r.stderr)
        self.assertFalse((self.t / "work/check.log").exists())

    def test_rerun_rejected_at_the_inputs_leaves_no_earlier_verdict(self):
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(self.run_script(JOBS="0").returncode, 2)
        self.assertFalse((self.t / "work/check.log").exists())

    def test_overlapping_run_cannot_replace_the_active_runs_verdict(self):
        self.write("second.txt", "B.two")
        self.write("antt/mathlib/tools/check.py", f"""
import os, subprocess, sys
from pathlib import Path
work, name = Path(sys.argv[1]), sys.argv[3]
if name == "A.one":
    t = Path(os.environ["T"])
    (work / "out/draft").write_text(name)
    second = subprocess.run(["sh", {str(SCRIPT)!r}, t / "second.txt", work], timeout=5)
    (t / "second.status").write_text(str(second.returncode))
    sys.exit(1)
print("PASSED:", name)
""")
        first = self.run_script("A.one")
        self.assert_no_verdict(first)
        self.assertEqual((self.t / "second.status").read_text(), "2")
        self.assertEqual((self.t / "work/out/draft").read_text(), "A.one")

    def test_nul_cannot_turn_into_a_valid_name(self):
        r = self.run_script("Trajectories.Velocity1D.fastest_is\x00Least")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("NUL", r.stderr)
        self.assertEqual(self.log("check"), [])

    def test_theorem_declared_outside_its_namespace_file_is_found(self):
        r = self.run_script()  # rate_isLeast lives in BlendAstraRate.lean
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.log("lake"), [
            "lake build Trajectories.BlendAstra", "lake build Trajectories.BlendAstraRate",
            "lake build Trajectories"])
        self.assertIn(" -i Mathlib -i Trajectories -r Trajectories.BlendAstra.rate_isLeast",
                      self.log("dump")[-1])

    def test_repeated_name_reaches_the_checker_once(self):
        r = self.run_script("Trajectories.B.b", "Trajectories.A.a", "Trajectories.B.b")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.log("check"), ["check Trajectories.B.b Trajectories.A.a"])

    def test_zero_jobs_is_rejected_before_any_build(self):
        r = self.run_script(JOBS="0")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("JOBS", r.stderr)
        self.assertEqual(self.log("cargo") + self.log("lake"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
