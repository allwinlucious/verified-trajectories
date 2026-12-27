"""The last job of rattle.yml and of spec-tests.yml fails unless every other job passed: .github/all_passed.py."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github/all_passed.py"
def run(workflow, last, needs, script=SCRIPT):
    return subprocess.run([sys.executable, str(script), workflow, last], env={**os.environ, "NEEDS": json.dumps(needs)},
                          capture_output=True, text=True)


class AllPassed(unittest.TestCase):
    FILE, LAST = "rattle.yml", "rattle"
    JOBS = ["proofs", "attacks", "patterns", "library", "packages", "moveit", "answers", "answers-limits", "answers-durations",
            "main-library", "slower"]

    def setUp(self):
        self.text = (ROOT / ".github/workflows" / self.FILE).read_text()

    def run_last(self, needs, script=SCRIPT):
        return run(self.FILE, self.LAST, needs, script)

    def results(self, **changed):
        return {name: {"result": changed.get(name.replace("-", "_"), "success"), "outputs": {}} for name in self.JOBS}

    def test_passes_when_every_job_did(self):
        self.assertEqual(self.run_last(self.results()).returncode, 0)

    def test_refuses_any_job_that_did_not_pass(self):
        for name in self.JOBS:
            for result in ("failure", "cancelled", "skipped", ""):
                with self.subTest(job=name, result=result):
                    done = self.run_last(self.results(**{name.replace("-", "_"): result}))
                    self.assertEqual(done.returncode, 1)
                    self.assertIn(f"::error::{name}: {result}", done.stdout)

    def test_refuses_a_job_that_needs_leaves_out(self):
        for name in self.JOBS:
            needs = self.results()
            del needs[name]
            self.assertEqual(self.run_last(needs).returncode, 1, name)
        self.assertEqual(self.run_last({}).returncode, 1)

    def test_refuses_a_new_job_that_nobody_added_to_needs(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "all_passed.py"
            script.write_text(SCRIPT.read_text())
            (Path(folder) / "workflows").mkdir()
            for line, message in (("  more:", "more: not in `needs`"), ('  "more":', "not the plain name"), ("  'more':", "not the plain name"),
                                  ("  more :", "not the plain name"), ("  more: # x", "not the plain name"), ("  ? more", "not the plain name"),
                                  ("  more: {runs-on: ubuntu-latest}", "not the plain name"), (' "more":', "not the plain name")):
                with self.subTest(line=line):
                    (Path(folder) / "workflows" / self.FILE).write_text(f"{self.text}\n{line}\n    runs-on: ubuntu-latest\n")
                    done = self.run_last(self.results(), script)
                    self.assertEqual(done.returncode, 1)
                    self.assertIn(message, done.stdout + done.stderr)

    def test_the_last_job_runs_after_all_of_them_whatever_happened(self):
        last = self.text[self.text.index(f"\n  {self.LAST}:\n"):]
        needs = re.search(r"^    needs: \[(.*)\]$", last, re.M).group(1).split(", ")
        self.assertEqual(needs, self.JOBS)
        self.assertRegex(last, r"(?m)^    if: always\(\)$")
        self.assertIn(f"run: python3 .github/all_passed.py {self.FILE} {self.LAST}\n", last)

    def test_no_job_passes_with_a_step_that_failed(self):
        self.assertNotIn("continue-on-error", self.text)


class AllPassedSpecTests(AllPassed):
    FILE, LAST = "spec-tests.yml", "ruckig"
    JOBS = ["checkers", "statements", "compare", "brake", "sync"]


class OnlyMainLeftProofs(unittest.TestCase):
    """.github/only_main_left_proofs.sh, with a program in place of GitHub's that prints the branches of the caches."""

    def answer(self, *refs, status=0):
        with tempfile.TemporaryDirectory() as folder:
            gh = Path(folder) / "gh"
            gh.write_text("#!/bin/sh\n" + "".join(f"echo {ref}\n" for ref in refs) + f"exit {status}\n")
            gh.chmod(0o755)
            done = subprocess.run([str(ROOT / ".github/only_main_left_proofs.sh")], capture_output=True, text=True,
                                  env={**os.environ, "PATH": f"{folder}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "a/b"})
            self.assertEqual(done.returncode, 0, done.stderr)
            return done.stdout.strip()

    def test_reads_what_main_left(self):
        self.assertEqual(self.answer(), "yes")
        self.assertEqual(self.answer("refs/heads/main", "refs/heads/main"), "yes")

    def test_reads_nothing_once_another_branch_left_some(self):
        for ref in ("refs/pull/7/merge", "refs/heads/main2", "refs/heads/x/refs/heads/main"):
            self.assertEqual(self.answer("refs/heads/main", ref), "no", ref)

    def test_reads_nothing_without_an_answer(self):
        self.assertEqual(self.answer(status=1), "no")
        self.assertEqual(self.answer("refs/heads/main", status=1), "no")


if __name__ == "__main__":
    unittest.main()
