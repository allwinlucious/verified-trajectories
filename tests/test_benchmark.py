"""Tests for tools/benchmark.py and jobs/bench_job.sh."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "benchmark.py"
BENCH_JOB = ROOT / "jobs" / "bench_job.sh"
ALL_PHASES = ("velocity", "position", "scurve", "position_jerk", "brake")


def write_exec(path: Path, body: str, shebang: str | None = None) -> Path:
    prefix = f"#!{shebang or sys.executable}\n"
    path.write_text(prefix + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class BenchmarkTests(unittest.TestCase):
    def _make_echo_solver(
        self,
        directory: Path,
        name: str,
        log_path: Path,
        *,
        is_ruckig: bool = False,
        drop_last: bool = False,
        extra_row: bool = False,
        fail: bool = False,
        reject_every: int = 0,
        reject_offset: int = 0,
        reject_all: bool = False,
    ) -> Path:
        # Logs "<name> <sha256-of-stdin>" so tests verify execution order, empty-input startup, and shared case files.
        ok_tok = "0" if is_ruckig else "ok"
        rej_tok = "-101" if is_ruckig else "none"
        py_body = f"""import hashlib, sys
data = sys.stdin.buffer.read()
digest = hashlib.sha256(data).hexdigest()
with open({str(log_path)!r}, "a") as log:
    log.write(f"{name} {{digest}}\\n")
if {fail!r}:
    sys.stderr.write("simulated solver failure\\n")
    sys.exit(2)
rows = [line.split()[0] for line in data.decode().splitlines() if line.strip() and not line.lstrip().startswith("#")]
if {drop_last!r} and rows:
    rows = rows[:-1]
for cid in rows:
    num = int(cid[1:])
    rej = {reject_all!r} or ({reject_every!r} > 0 and (num - {reject_offset!r}) % {reject_every!r} == 0)
    status = {rej_tok!r} if rej else {ok_tok!r}
    print(f"{{cid}} {{status}} 1 0 0")
if {extra_row!r}:
    print("extra {ok_tok} 1 0 0")
"""
        return write_exec(directory / name, py_body)

    def test_all_phases_measured_on_same_case_file_and_alternating(self):
        """Catches skipped phases, mismatched inputs, non-alternating order, missing startup/sha256, or broken plot."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "invocations.log"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bin_args = []
            for phase in ALL_PHASES:
                solver = self._make_echo_solver(td, phase, log)
                bin_args.extend([f"--{phase.replace('_', '-')}", str(solver)])

            out_json = td / "bench.json"
            out_png = td / "bench.png"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), *bin_args,
                 "-n", "25", "--runs", "5", "--json", str(out_json), "--plot", str(out_png)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            data = json.loads(out_json.read_text())
            self.assertEqual(data["mode"], "emulated")
            self.assertFalse(data["native"])
            self.assertEqual(len(data["ruckig_sha256"]), 64)
            self.assertEqual([p["phase"] for p in data["phases"]], list(ALL_PHASES))
            for entry in data["phases"]:
                self.assertGreater(entry["cases"], 0)
                self.assertEqual(len(entry["binary_sha256"]), 64)
                self.assertEqual(len(entry["rattle"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig"]["runs_s"]), 5)
                self.assertEqual(len(entry["passthrough"]["runs_s"]), 5)
                self.assertEqual(len(entry["rattle_startup"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig_startup"]["runs_s"]), 5)
                self.assertGreaterEqual(entry["rattle_startup"]["median_ms"], 0.0)
                self.assertGreaterEqual(entry["ruckig_startup"]["median_ms"], 0.0)
                self.assertGreaterEqual(entry["rattle_minus_startup_us"], 0.0)
                self.assertGreaterEqual(entry["ruckig_minus_startup_us"], 0.0)
                self.assertEqual(entry["counts"]["rattle_ok"], entry["cases"])
                self.assertEqual(entry["counts"]["rattle_rejected"], 0)
                self.assertEqual(entry["counts"]["ruckig_ok"], entry["cases"])
                self.assertEqual(entry["counts"]["ruckig_rejected"], 0)
                self.assertEqual(entry["counts"]["both_ok"], entry["cases"])

            self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

            empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            events = [line.split() for line in log.read_text().splitlines()]
            for phase in ALL_PHASES:
                non_empty_digests = {d for name, d in events if name == phase and d != empty_sha}
                self.assertEqual(len(non_empty_digests), 1, f"{phase} should see one fixed case file")
                digest = next(iter(non_empty_digests))
                phase_events = [name for name, d in events if d == digest]
                self.assertGreaterEqual(len(phase_events), 10)
                self.assertEqual(phase_events.count(phase), phase_events.count("ruckig"))
                for a, b in zip(phase_events, phase_events[1:]):
                    self.assertNotEqual(a, b, f"runs for {phase} did not alternate: {phase_events}")
                # Startup runs on empty input also happened for this phase.
                startup_calls = [name for name, d in events if name == phase and d == empty_sha]
                self.assertGreaterEqual(len(startup_calls), 5)

    def test_unequal_work_reports_counts_and_times_both_solved_subset(self):
        """Catches hiding rejected cases or skipping the second run on the intersection both programs solve."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "invocations.log"
            # Rattle rejects every 4th row (offset 0), Ruckig rejects every 5th row (offset 1).
            vel = self._make_echo_solver(td, "velocity", log, reject_every=4, reject_offset=0)
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True, reject_every=5, reject_offset=1)
            out_json = td / "subset.json"
            out_png = td / "subset.png"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(vel),
                 "-n", "20", "--runs", "3", "--json", str(out_json), "--plot", str(out_png)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out_json.read_text())
            entry = data["phases"][0]
            counts = entry["counts"]
            self.assertGreater(counts["rattle_rejected"], 0)
            self.assertGreater(counts["ruckig_rejected"], 0)
            self.assertEqual(counts["rattle_ok"] + counts["rattle_rejected"], entry["cases"])
            self.assertEqual(counts["ruckig_ok"] + counts["ruckig_rejected"], entry["cases"])
            self.assertLess(counts["both_ok"], entry["cases"])

            both = entry["both_solved"]
            self.assertIsNotNone(both)
            self.assertEqual(both["cases"], counts["both_ok"])
            self.assertEqual(len(both["rattle"]["runs_s"]), 3)
            self.assertEqual(len(both["ruckig"]["runs_s"]), 3)
            self.assertGreaterEqual(both["rattle_minus_startup_us"], 0.0)
            self.assertGreaterEqual(both["ruckig_minus_startup_us"], 0.0)
            self.assertIn("both solved", proc.stdout.lower())
            self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

            # Verify two distinct non-empty case files were run (full corpus + both-solved subset), both alternating.
            empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            events = [line.split() for line in log.read_text().splitlines()]
            non_empty = {d for name, d in events if name == "velocity" and d != empty_sha}
            self.assertEqual(len(non_empty), 2, "expected full corpus and both-solved subset files")

    def test_fails_when_binary_rejects_every_case(self):
        """Catches timing a broken binary that returns none on every line as a success."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, reject_all=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("solved 0", (proc.stdout + proc.stderr).lower())

    def test_bare_relative_binary_paths_resolve_without_path_lookup(self):
        """Catches passing a bare relative filename like --ruckig ruckig-harness failing on PATH lookup."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            self._make_echo_solver(td, "ruckig-harness", log, is_ruckig=True)
            self._make_echo_solver(td, "position-bin", log)
            out_json = td / "rel.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", "ruckig-harness", "--position", "position-bin",
                 "-n", "10", "--runs", "2", "--json", str(out_json)],
                cwd=td, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out_json.read_text())
            self.assertTrue(Path(data["ruckig"]).is_absolute())
            self.assertTrue(Path(data["phases"][0]["binary"]).is_absolute())

    def test_fails_when_verified_binary_drops_a_row(self):
        """Catches silently benchmarking a verified binary that drops cases."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, drop_last=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("row", (proc.stdout + proc.stderr).lower())

    def test_fails_when_ruckig_prints_extra_row(self):
        """Catches silently benchmarking a Ruckig harness whose output row count disagrees with cases."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            bad_ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True, extra_row=True)
            vel = self._make_echo_solver(td, "velocity", log)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(bad_ruckig), "--velocity", str(vel),
                 "-n", "10", "--runs", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("row", (proc.stdout + proc.stderr).lower())

    def test_native_flag_and_bin_dir_discovery(self):
        """Catches broken --native flag or --bin-dir lookup for *-bin binaries."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            self._make_echo_solver(td, "position-bin", log)
            out_json = td / "native.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--bin-dir", str(td),
                 "-n", "15", "--runs", "2", "--native", "--json", str(out_json)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out_json.read_text())
            self.assertTrue(data["native"])
            self.assertEqual(data["mode"], "native")
            self.assertEqual([p["phase"] for p in data["phases"]], ["position"])

    def test_fails_when_solver_exits_nonzero(self):
        """Catches silently ignoring a crashing binary."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, fail=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("simulated solver failure", proc.stdout + proc.stderr)

    def _setup_fake_repo_for_bench_job(self, td: Path) -> tuple[Path, Path, dict]:
        repo = td / "repo"
        (repo / "jobs").mkdir(parents=True)
        shutil.copy2(BENCH_JOB, repo / "jobs" / "bench_job.sh")
        for pkg in ("velocity", "position", "scurve", "position_jerk"):
            (repo / "rattle" / pkg).mkdir(parents=True)
        stubs = td / "stubs"
        stubs.mkdir()
        write_exec(stubs / "uname", 'if [ "${1:-}" = "-m" ]; then echo x86_64; else echo "Linux x86_64 STUB"; fi\n', "/bin/sh")
        write_exec(stubs / "nproc", "echo 8\n", "/bin/sh")
        write_exec(stubs / "docker", """
case "$*" in
  *"/usr/local/bin/ruckig-harness"*) printf '#!/bin/sh\\nexit 0\\n' ;;
  *"/RUCKIG_COMMIT"*) echo "deadbeef1234" ;;
  *"benchmark.py"*) echo "| Phase | Cases |" ;;
  *) exit 0 ;;
esac
""", "/bin/sh")
        env = dict(os.environ)
        env["PATH"] = f"{stubs}:{env['PATH']}"
        return repo, stubs, env

    def test_bench_job_fails_when_any_rattle_phase_binary_missing(self):
        """Catches running a partial benchmark and overwriting benchmark.png when a verified phase binary is absent."""
        with tempfile.TemporaryDirectory() as td:
            repo, _, env = self._setup_fake_repo_for_bench_job(Path(td))
            bins = repo / "onlyvel"
            bins.mkdir()
            write_exec(bins / "velocity-bin", "exit 0\n", "/bin/sh")
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("position", proc.stdout + proc.stderr)

    def test_bench_job_writes_host_metadata_and_commit_into_markdown(self):
        """Catches host metadata and Ruckig commit being printed only to stdout and missing from benchmark-native.md."""
        with tempfile.TemporaryDirectory() as td:
            repo, _, env = self._setup_fake_repo_for_bench_job(Path(td))
            bins = repo / "allbins"
            bins.mkdir()
            for pkg in ("velocity", "position", "scurve", "position_jerk"):
                write_exec(bins / f"{pkg}-bin", "exit 0\n", "/bin/sh")
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            md = (repo / "build" / "benchmark-native.md").read_text()
            self.assertIn("Linux x86_64 STUB", md)
            self.assertIn("deadbeef1234", md)
            self.assertIn("| Phase | Cases |", md)

    def test_bench_job_installs_built_binaries_inside_rattle_container(self):
        """Catches checking host rattle/bazel-bin (a container-volume symlink) instead of installing inside container."""
        with tempfile.TemporaryDirectory() as td:
            repo, stubs, env = self._setup_fake_repo_for_bench_job(Path(td))
            rattle_bin = repo / "build" / "rattle-src" / "rattle" / "build" / "rattle"
            rattle_bin.parent.mkdir(parents=True)
            write_exec(rattle_bin, "exit 0\n", "/bin/sh")
            bins = repo / "outbins"
            bins.mkdir()
            # Stub docker simulates the rattle container mounting $BIN_DIR_ABS:/bins and installing binaries there.
            write_exec(stubs / "docker", f"""
case "$*" in
  *"/usr/local/bin/ruckig-harness"*) printf '#!/bin/sh\\nexit 0\\n' ;;
  *"/RUCKIG_COMMIT"*) echo "deadbeef1234" ;;
  *"-v {bins}:/bins"*"rattle"*"install -m 755"*)
    for p in velocity position scurve position_jerk; do
      printf '#!/bin/sh\\nexit 0\\n' > "{bins}/${{p}}-bin"
      chmod +x "{bins}/${{p}}-bin"
    done
    ;;
  *"benchmark.py"*) echo "| Phase | Cases |" ;;
  *) exit 0 ;;
esac
""", "/bin/sh")
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for pkg in ("velocity", "position", "scurve", "position_jerk"):
                self.assertTrue((bins / f"{pkg}-bin").is_file())


if __name__ == "__main__":
    unittest.main()
