"""Tests for tools/benchmark.py and jobs/bench_job.sh."""
import json
import os
import platform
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
        bad_solver_calls: bool = False,
    ) -> Path:
        # Logs "<name> <mode> <sha256-of-stdin>" so tests verify alternating order, startup, and shared case files.
        ok_tok = "0" if is_ruckig else "ok"
        rej_tok = "-101" if is_ruckig else "none"
        py_body = f"""import hashlib, sys, time
data = sys.stdin.buffer.read()
digest = hashlib.sha256(data).hexdigest()
mode = "solver" if len(sys.argv) == 3 and sys.argv[1] == "--time-solver" else "cli"
with open({str(log_path)!r}, "a") as log:
    log.write(f"{name} {{mode}} {{digest}}\\n")
if {fail!r}:
    sys.stderr.write("simulated solver failure\\n")
    sys.exit(2)
rows = [line.split()[0] for line in data.decode().splitlines() if line.strip() and not line.lstrip().startswith("#")]
if mode == "solver":
    reps = int(sys.argv[2])
    t0 = time.perf_counter()
    acc = 0.0
    for _ in range(reps):
        for cid in rows:
            acc += 1.0
    dt = max(time.perf_counter() - t0, 1e-6)
    calls = len(rows) * reps + (1 if {bad_solver_calls!r} else 0)
    print(f"solver_time cases={{len(rows)}} calls={{calls}} seconds={{dt:.9f}} checksum={{acc:.6g}}")
    sys.exit(0)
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
        """Catches skipped phases, mismatched inputs, non-alternating order, wrong startup math, or missing solver timing."""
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
                 "-n", "25", "--runs", "5", "--reps", "4", "--json", str(out_json), "--plot", str(out_png)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            data = json.loads(out_json.read_text())
            native = platform.machine() in ("x86_64", "AMD64")
            self.assertEqual(data["mode"], "native" if native else "emulated")
            self.assertEqual(data["native"], native)
            self.assertEqual(data["reps"], 4)
            self.assertEqual(len(data["ruckig_sha256"]), 64)
            self.assertEqual([p["phase"] for p in data["phases"]], list(ALL_PHASES))
            for entry in data["phases"]:
                n_cases = entry["cases"]
                self.assertGreater(n_cases, 0)
                self.assertEqual(len(entry["binary_sha256"]), 64)
                self.assertEqual(len(entry["rattle"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig"]["runs_s"]), 5)
                self.assertEqual(len(entry["passthrough"]["runs_s"]), 5)
                self.assertEqual(len(entry["rattle_startup"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig_startup"]["runs_s"]), 5)
                self.assertEqual(len(entry["rattle_solver"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig_solver"]["runs_s"]), 5)
                self.assertEqual(entry["rattle_solver"]["calls"], n_cases * 4)
                self.assertEqual(entry["ruckig_solver"]["calls"], n_cases * 4)
                self.assertGreater(entry["rattle_solver"]["median_ns"], 0.0)
                self.assertGreater(entry["ruckig_solver"]["median_ns"], 0.0)

                # Assert exact startup-subtraction formula (catches returning plain median).
                exp_ra = max(0.0, entry["rattle"]["median_us"] - entry["rattle_startup"]["median_ms"] * 1e3 / n_cases)
                exp_ru = max(0.0, entry["ruckig"]["median_us"] - entry["ruckig_startup"]["median_ms"] * 1e3 / n_cases)
                self.assertAlmostEqual(entry["rattle_minus_startup_us"], exp_ra, places=9)
                self.assertAlmostEqual(entry["ruckig_minus_startup_us"], exp_ru, places=9)

                self.assertEqual(entry["counts"]["rattle_ok"], n_cases)
                self.assertEqual(entry["counts"]["rattle_rejected"], 0)
                self.assertEqual(entry["counts"]["ruckig_ok"], n_cases)
                self.assertEqual(entry["counts"]["ruckig_rejected"], 0)
                self.assertEqual(entry["counts"]["both_ok"], n_cases)

            self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

            empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            events = [line.split() for line in log.read_text().splitlines()]
            for phase in ALL_PHASES:
                non_empty_digests = {d for name, _, d in events if name == phase and d != empty_sha}
                self.assertEqual(len(non_empty_digests), 1, f"{phase} should see one fixed case file")
                digest = next(iter(non_empty_digests))
                for mode in ("cli", "solver"):
                    mode_events = [name for name, m, d in events if m == mode and d == digest]
                    self.assertGreaterEqual(len(mode_events), 10)
                    self.assertEqual(mode_events.count(phase), mode_events.count("ruckig"))
                    for a, b in zip(mode_events, mode_events[1:]):
                        self.assertNotEqual(a, b, f"{mode} runs for {phase} did not alternate: {mode_events}")
                startup_calls = [name for name, m, d in events if name == phase and m == "cli" and d == empty_sha]
                self.assertGreaterEqual(len(startup_calls), 5)

    def test_unequal_work_reports_counts_and_times_both_solved_subset(self):
        """Catches hiding rejected cases or skipping the both-solved subset for both solver-only and CLI runs."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "invocations.log"
            vel = self._make_echo_solver(td, "velocity", log, reject_every=4, reject_offset=0)
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True, reject_every=5, reject_offset=1)
            out_json = td / "subset.json"
            out_png = td / "subset.png"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(vel),
                 "-n", "20", "--runs", "3", "--reps", "4", "--json", str(out_json), "--plot", str(out_png)],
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
            self.assertEqual(len(both["rattle_solver"]["runs_s"]), 3)
            self.assertEqual(len(both["ruckig_solver"]["runs_s"]), 3)
            self.assertEqual(both["rattle_solver"]["calls"], counts["both_ok"] * 4)
            self.assertEqual(both["ruckig_solver"]["calls"], counts["both_ok"] * 4)
            self.assertIn("both solved", proc.stdout.lower())
            self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

            empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            events = [line.split() for line in log.read_text().splitlines()]
            non_empty = {d for name, _, d in events if name == "velocity" and d != empty_sha}
            self.assertEqual(len(non_empty), 2, "expected full corpus and both-solved subset files")

    def test_clamped_minus_startup_ratio_prints_na_not_zero(self):
        """Catches printing '0.00x' when startup exceeds total time and minus_startup_us clamps to 0."""
        sys.path.insert(0, str(ROOT / "tools"))
        import benchmark
        ra = {"median_us": 22.42, "min_us": 22.42, "max_us": 22.42}
        ru = {"median_us": 8.24, "min_us": 8.24, "max_us": 8.24}
        pa = {"median_us": 0.317}
        row = benchmark._timing_row("both solved", 5833, ra, ru, pa, 0.0, 7.91, 22.11, 7.92)
        self.assertIn("2.72× / n/a", row)
        self.assertNotIn("0.00×", row)

    def test_fails_when_solver_time_calls_mismatch(self):
        """Catches accepting a --time-solver output whose call count disagrees with cases * reps."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, bad_solver_calls=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2", "--reps", "3"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("calls", (proc.stdout + proc.stderr).lower())

    def test_fails_when_binary_rejects_every_case(self):
        """Catches timing a broken binary that returns none on every line as a success."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, reject_all=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2", "--reps", "2"],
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
                 "-n", "10", "--runs", "2", "--reps", "2", "--json", str(out_json)],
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
                 "-n", "10", "--runs", "2", "--reps", "2"],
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
                 "-n", "10", "--runs", "2", "--reps", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("row", (proc.stdout + proc.stderr).lower())

    def test_native_flag_refused_on_non_x86_and_bin_dir_reports_skipped_phases(self):
        """Catches accepting --native on non-x86_64 hosts or silently skipping missing phases in --bin-dir."""
        import platform
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            self._make_echo_solver(td, "position-bin", log)
            out_json = td / "out.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--bin-dir", str(td),
                 "-n", "15", "--runs", "2", "--reps", "2", "--json", str(out_json)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out_json.read_text())
            is_x86 = platform.machine() in ("x86_64", "AMD64")
            self.assertEqual(data["native"], is_x86)
            self.assertEqual(data["mode"], "native" if is_x86 else "emulated")
            self.assertEqual([p["phase"] for p in data["phases"]], ["position"])
            self.assertIn("skipped", proc.stderr.lower())
            self.assertIn("velocity", proc.stderr.lower())

            if not is_x86:
                bad = subprocess.run(
                    [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--bin-dir", str(td),
                     "-n", "15", "--runs", "2", "--reps", "2", "--native"],
                    cwd=ROOT, capture_output=True, text=True,
                )
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("x86_64", bad.stdout + bad.stderr)

    def test_fails_when_solver_exits_nonzero(self):
        """Catches silently ignoring a crashing binary."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log, is_ruckig=True)
            bad_vel = self._make_echo_solver(td, "velocity", log, fail=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2", "--reps", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("simulated solver failure", proc.stdout + proc.stderr)

    def _setup_fake_repo_for_bench_job(self, td: Path) -> tuple[Path, Path, dict]:
        repo = td / "repo"
        (repo / "jobs").mkdir(parents=True)
        (repo / "oracle" / "ruckig").mkdir(parents=True)
        shutil.copy2(BENCH_JOB, repo / "jobs" / "bench_job.sh")
        shutil.copy2(ROOT / "oracle" / "ruckig" / "Dockerfile", repo / "oracle" / "ruckig" / "Dockerfile")
        for pkg in ("velocity", "position", "scurve", "position_jerk", "brake"):
            (repo / "rattle" / pkg).mkdir(parents=True)
        stubs = td / "stubs"
        stubs.mkdir()
        docker_log = td / "docker.log"
        write_exec(stubs / "uname", 'if [ "${1:-}" = "-m" ]; then echo x86_64; else echo "Linux x86_64 STUB"; fi\n', "/bin/sh")
        write_exec(stubs / "nproc", "echo 8\n", "/bin/sh")
        write_exec(stubs / "docker", f"""
echo "ARGS: $*" >> "{docker_log}"
if [ "$1" = "build" ]; then
  cat >> "{docker_log}"
  echo "sha256:stubbenchimg"
  exit 0
fi
case "$*" in
  *"/usr/local/bin/ruckig-harness"*) printf '#!/bin/sh\\nif [ "${{1:-}}" = "--time-solver" ]; then echo "solver_time cases=0 calls=0 seconds=0 checksum=0"; fi\\nexit 0\\n' ;;
  *"/RUCKIG_COMMIT"*) echo "deadbeef1234" ;;
  *"benchmark.py"*) echo "| Phase | Cases |" ;;
  *) exit 0 ;;
esac
""", "/bin/sh")
        env = dict(os.environ)
        env["PATH"] = f"{stubs}:{env['PATH']}"
        return repo, stubs, env

    def _make_stub_rattle_bin(self, path: Path, supports_time_solver: bool = True, marker: str = "") -> Path:
        if supports_time_solver:
            body = f'# {marker}\nif [ "${{1:-}}" = "--time-solver" ]; then echo "solver_time cases=0 calls=0 seconds=0 checksum=0"; fi\nexit 0\n'
        else:
            body = f'# {marker}\nexit 0\n'
        return write_exec(path, body, "/bin/sh")

    def test_bench_job_fails_when_any_rattle_phase_binary_missing(self):
        """Catches running a partial benchmark and overwriting benchmark.png when a verified phase binary is absent."""
        with tempfile.TemporaryDirectory() as td:
            repo, _, env = self._setup_fake_repo_for_bench_job(Path(td))
            bins = repo / "onlyvel"
            bins.mkdir()
            self._make_stub_rattle_bin(bins / "velocity-bin")
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("position", proc.stdout + proc.stderr)

    def test_bench_job_fails_when_prebuilt_binary_lacks_time_solver(self):
        """Catches passing stale binaries without --time-solver when Rattle is absent."""
        with tempfile.TemporaryDirectory() as td:
            repo, _, env = self._setup_fake_repo_for_bench_job(Path(td))
            bins = repo / "oldbins"
            bins.mkdir()
            for pkg in ("velocity", "position", "scurve", "position_jerk", "brake"):
                self._make_stub_rattle_bin(bins / f"{pkg}-bin", supports_time_solver=(pkg != "brake"))
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("--time-solver", proc.stdout + proc.stderr)

    def test_bench_job_builds_ruckig_o3_ndebug_and_writes_host_metadata(self):
        """Catches missing -O3 -DNDEBUG Ruckig build or missing host metadata in benchmark-native.md."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo, _, env = self._setup_fake_repo_for_bench_job(td_path)
            bins = repo / "allbins"
            bins.mkdir()
            for pkg in ("velocity", "position", "scurve", "position_jerk", "brake"):
                self._make_stub_rattle_bin(bins / f"{pkg}-bin")
            env["BIN_DIR"] = str(bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            md = (repo / "build" / "benchmark-native.md").read_text()
            self.assertIn("Linux x86_64 STUB", md)
            self.assertIn("4b30fdc917360740092b6a07baa263876d9ba15d", md)
            self.assertIn("| Phase | Cases |", md)
            docker_log = (td_path / "docker.log").read_text()
            self.assertIn("-O3 -DNDEBUG", docker_log)

    def test_bench_job_builds_into_owned_dir_and_never_overwrites_user_bin_dir(self):
        """Catches overwriting a user-supplied BIN_DIR or failing to build inside the rattle container when Rattle is present."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo, stubs, env = self._setup_fake_repo_for_bench_job(td_path)
            rattle_bin = repo / "build" / "rattle-src" / "rattle" / "build" / "rattle"
            rattle_bin.parent.mkdir(parents=True)
            write_exec(rattle_bin, "exit 0\n", "/bin/sh")
            user_bins = repo / "user_prebuilt"
            user_bins.mkdir()
            for pkg in ("velocity", "position", "scurve", "position_jerk"):
                self._make_stub_rattle_bin(user_bins / f"{pkg}-bin", supports_time_solver=False, marker=f"USER_PREBUILT_{pkg}")
            owned_dir = repo / "build" / "bench-bins"
            write_exec(stubs / "docker", f"""
if [ "$1" = "build" ]; then
  cat >/dev/null
  echo "sha256:stubbenchimg"
  exit 0
fi
case "$*" in
  *"/usr/local/bin/ruckig-harness"*) printf '#!/bin/sh\\nif [ "${{1:-}}" = "--time-solver" ]; then echo "solver_time cases=0 calls=0 seconds=0 checksum=0"; fi\\nexit 0\\n' ;;
  *"-v {owned_dir}:/bins"*"rattle"*"install -m 755"*)
    for p in velocity position scurve position_jerk brake; do
      printf '#!/bin/sh\\nif [ "${{1:-}}" = "--time-solver" ]; then echo "solver_time cases=0 calls=0 seconds=0 checksum=0"; fi\\nexit 0\\n' > "{owned_dir}/${{p}}-bin"
      chmod +x "{owned_dir}/${{p}}-bin"
    done
    ;;
  *"-v {owned_dir}:/bins:ro"*"benchmark.py"*) echo "| Phase | Cases |" ;;
  *"benchmark.py"*) echo "ERROR: benchmark.py did not mount owned dir" >&2; exit 9 ;;
  *) exit 0 ;;
esac
""", "/bin/sh")
            env["BIN_DIR"] = str(user_bins)
            proc = subprocess.run(["bash", str(repo / "jobs" / "bench_job.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # User-supplied BIN_DIR must remain completely untouched (no overwrites, no brake-bin created).
            for pkg in ("velocity", "position", "scurve", "position_jerk"):
                self.assertIn(f"USER_PREBUILT_{pkg}", (user_bins / f"{pkg}-bin").read_text())
            self.assertFalse((user_bins / "brake-bin").exists())
            for pkg in ("velocity", "position", "scurve", "position_jerk", "brake"):
                self.assertTrue((owned_dir / f"{pkg}-bin").is_file())


if __name__ == "__main__":
    unittest.main()
