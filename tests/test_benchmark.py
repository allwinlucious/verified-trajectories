"""Tests for tools/benchmark.py: shared case files, alternating order, row checks, and plotting."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "benchmark.py"
ALL_PHASES = ("velocity", "position", "scurve", "position_jerk", "brake")


def write_exec(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class BenchmarkTests(unittest.TestCase):
    def _make_echo_solver(self, directory: Path, name: str, log_path: Path, drop_last: bool = False,
                          extra_row: bool = False, fail: bool = False) -> Path:
        # Logs "<name> <sha256-of-stdin>" so tests verify both execution order and identical case inputs.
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
    print(f"{{cid}} ok 1 0 0")
if {extra_row!r}:
    print("extra ok 1 0 0")
"""
        return write_exec(directory / name, py_body)

    def test_all_phases_measured_on_same_case_file_and_alternating(self):
        """Catches skipped phases, mismatched inputs between programs, or non-alternating run order."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "invocations.log"
            ruckig = self._make_echo_solver(td, "ruckig", log)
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
            self.assertEqual([p["phase"] for p in data["phases"]], list(ALL_PHASES))
            for entry in data["phases"]:
                self.assertGreater(entry["cases"], 0)
                self.assertEqual(len(entry["rattle"]["runs_s"]), 5)
                self.assertEqual(len(entry["ruckig"]["runs_s"]), 5)
                self.assertEqual(len(entry["passthrough"]["runs_s"]), 5)
                self.assertGreaterEqual(entry["rattle"]["spread_us"], 0.0)
                self.assertGreaterEqual(entry["rattle_est_us"], 0.0)
                self.assertGreaterEqual(entry["ruckig_est_us"], 0.0)

            # Verify PNG output was generated.
            self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

            # Verify alternating order and identical input bytes per phase.
            events = [line.split() for line in log.read_text().splitlines()]
            for phase in ALL_PHASES:
                phase_events = []
                # Collect events for this phase by matching the phase name and the ruckig calls paired with it.
                phase_digests = {digest for name, digest in events if name == phase}
                self.assertEqual(len(phase_digests), 1, f"{phase} should see one fixed case file")
                digest = next(iter(phase_digests))
                phase_events = [name for name, d in events if d == digest]
                self.assertGreaterEqual(len(phase_events), 10)  # at least 5 pairs
                self.assertEqual(phase_events.count(phase), phase_events.count("ruckig"))
                for a, b in zip(phase_events, phase_events[1:]):
                    self.assertNotEqual(a, b, f"runs for {phase} did not alternate: {phase_events}")

    def test_fails_when_verified_binary_drops_a_row(self):
        """Catches silently benchmarking a verified binary that drops cases."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            log = td / "log.txt"
            ruckig = self._make_echo_solver(td, "ruckig", log)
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
            bad_ruckig = self._make_echo_solver(td, "ruckig", log, extra_row=True)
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
            ruckig = self._make_echo_solver(td, "ruckig", log)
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
            ruckig = self._make_echo_solver(td, "ruckig", log)
            bad_vel = self._make_echo_solver(td, "velocity", log, fail=True)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--ruckig", str(ruckig), "--velocity", str(bad_vel),
                 "-n", "10", "--runs", "2"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("simulated solver failure", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
