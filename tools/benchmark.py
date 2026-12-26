"""Speed benchmark and all figure generation for the documentation.

Benchmark modes (see docs/benchmark.md and jobs/bench_job.sh):
    python tools/benchmark.py --native --ruckig ... --bin-dir ... --json FILE --plot FILE
    python tools/benchmark.py --ruckig build/ruckig-harness --bin-dir build -n 2000

Figure modes (run in the py service from the repository root):
    python tools/benchmark.py animate                 docs/media/{optimal,sync,trapezoid}-{light,dark}.gif
    python tools/benchmark.py ruckig                  docs/media/ruckig-range-{light,dark}.png
    python tools/benchmark.py status                  docs/media/status-{light,dark}.png and status-history GIFs
    python tools/benchmark.py state-speed             docs/media/state-speed-{light,dark}.png
    python tools/benchmark.py sample-speed            docs/media/sample-speed-{light,dark}.png
    python tools/benchmark.py general-speed           docs/media/general-solver-native-{light,dark}.png
    python tools/benchmark.py cycle-speed             docs/media/cycle-speed-{light,dark}.png
    python tools/benchmark.py readme cases|measure|plot  the README moves and accuracy figures
"""
import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import textwrap
import time
import tomllib
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal, getcontext
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
BUILD, MEDIA = ROOT / "build", ROOT / "docs" / "media"
WORK, DATA = BUILD / "readme", ROOT / "docs" / "readme-figures.json"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))
import check  # noqa: E402
import common  # noqa: E402

PHASES = (
    ("velocity", "Velocity\n(acc-limited)", "Velocity (acc-limited)"),
    ("position", "Position\n(acc-limited)", "Position (acc-limited)"),
    ("scurve", "Velocity\n(jerk-limited)", "Velocity (jerk-limited)"),
    ("position_jerk", "Position\n(7-phase)", "Position (7-phase)"),
    ("brake", "Braking\n(optimal stop)", "Braking (optimal stop)"),
)
# These binaries have no --time-solver mode, so only end-to-end time is measured, for them and for Ruckig.
STATE_PHASES = (
    ("velocity_state", "Velocity from any state"),
    ("position_state", "Position from any state"),
    ("position_jerk_general", "Position, jerk limit, any states"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_cases(phase: str, n: int, seed: int, dest: Path) -> tuple[int, int]:
    """Generate a phase's corpus using the shared case generator; return (case_rows, total_rows)."""
    if phase not in ("velocity", "position", "scurve", "position_jerk", "brake"):
        raise ValueError(f"unknown phase: {phase}")
    res = subprocess.run(
        [sys.executable, str(TESTS / "cases.py"), phase, "-n", str(n), "--seed", str(seed)],
        capture_output=True, text=True, check=True,
    )
    dest.write_text(res.stdout)
    return count_case_lines(dest)


def count_case_lines(path: Path) -> tuple[int, int]:
    total_rows = 0
    case_rows = 0
    with path.open("r") as f:
        for line in f:
            stripped = line.lstrip()
            if not stripped:
                continue
            total_rows += 1
            if not stripped.startswith("#"):
                case_rows += 1
    if case_rows == 0:
        raise RuntimeError(f"case file has zero cases: {path}")
    return case_rows, total_rows


def filter_cases(src: Path, keep_ids: set[str], dest: Path) -> tuple[int, int]:
    with src.open("r") as fin, dest.open("w") as fout:
        for line in fin:
            stripped = line.lstrip()
            if not stripped or stripped.startswith("#"):
                fout.write(line)
            elif stripped.split(None, 1)[0] in keep_ids:
                fout.write(line)
    return count_case_lines(dest)


def run_and_check(cmd: list[str], input_path: Path, output_path: Path, expected_rows: int, label: str) -> float:
    """Run cmd with stdin/stdout files, verify exit status and output row count, return elapsed seconds."""
    with input_path.open("rb") as fin, output_path.open("wb") as fout:
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, stdin=fin, stdout=fout, stderr=subprocess.PIPE)
        elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        err = proc.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"{label} failed (exit {proc.returncode}): {err}")
    with output_path.open("rb") as fout:
        rows = sum(1 for line in fout if line.strip())
    if rows != expected_rows:
        raise RuntimeError(f"{label} row count mismatch: got {rows}, expected {expected_rows}")
    return elapsed


def run_solver_time(cmd: list[str], reps: int, input_path: Path, expected_cases: int, label: str) -> float:
    """Run cmd --time-solver REPS on input_path, validate cases and calls, return in-process seconds."""
    with input_path.open("rb") as fin:
        proc = subprocess.run([*cmd, "--time-solver", str(reps)], stdin=fin, capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"{label} failed (exit {proc.returncode}): {err}")
    lines = [line.strip() for line in proc.stdout.decode(errors="replace").splitlines() if line.strip()]
    if len(lines) != 1 or not lines[0].startswith("solver_time "):
        preview = lines[:3]
        raise RuntimeError(f"{label}: expected single 'solver_time ...' line, got {len(lines)} lines ({preview!r})")
    kv = {}
    for token in lines[0].split()[1:]:
        if "=" not in token:
            raise RuntimeError(f"{label}: malformed token {token!r}")
        k, v = token.split("=", 1)
        kv[k] = v
    try:
        cases = int(kv["cases"])
        calls = int(kv["calls"])
        seconds = float(kv["seconds"])
        checksum = float(kv["checksum"])
    except (KeyError, ValueError) as exc:
        raise RuntimeError(f"{label}: malformed solver_time output {lines[0]!r}") from exc
    if cases != expected_cases:
        raise RuntimeError(f"{label} cases mismatch: got {cases}, expected {expected_cases}")
    expected_calls = expected_cases * reps
    if calls != expected_calls:
        raise RuntimeError(f"{label} calls mismatch: got {calls}, expected {expected_calls}")
    if not (math.isfinite(seconds) and seconds >= 0.0 and math.isfinite(checksum)):
        raise RuntimeError(f"{label}: non-finite timing or checksum in {lines[0]!r}")
    return seconds


def parse_statuses(output_path: Path, is_ruckig: bool, label: str) -> dict[str, bool]:
    statuses: dict[str, bool] = {}
    with output_path.open("r") as f:
        for lineno, line in enumerate(f, 1):
            parts = line.split()
            if not parts:
                continue
            if len(parts) < 2:
                raise RuntimeError(f"{label}:{lineno}: malformed output row")
            cid, tok = parts[0], parts[1]
            if cid in statuses:
                raise RuntimeError(f"{label}:{lineno}: duplicate case id {cid}")
            if is_ruckig:
                try:
                    ok = int(tok) >= 0
                except ValueError as exc:
                    raise RuntimeError(f"{label}:{lineno}: expected integer Ruckig status, got {tok!r}") from exc
            else:
                if tok == "ok":
                    ok = True
                elif tok in ("none", "ErrorInvalidInput", "ErrorTrajectoryDuration"):
                    ok = False
                else:
                    raise RuntimeError(f"{label}:{lineno}: expected 'ok', 'none' or an error, got {tok!r}")
            statuses[cid] = ok
    return statuses


def summarize_us(runs_s: list[float], n_cases: int) -> dict:
    per_case_us = [dt * 1e6 / n_cases for dt in runs_s]
    med = statistics.median(per_case_us)
    lo, hi = min(per_case_us), max(per_case_us)
    return {
        "runs_s": runs_s,
        "median_us": med,
        "min_us": lo,
        "max_us": hi,
        "spread_us": hi - lo,
    }


def summarize_ns(runs_s: list[float], calls: int, reps: int) -> dict:
    per_call_ns = [dt * 1e9 / calls for dt in runs_s]
    med = statistics.median(per_call_ns)
    lo, hi = min(per_call_ns), max(per_call_ns)
    return {
        "runs_s": runs_s,
        "calls": calls,
        "reps": reps,
        "median_ns": med,
        "min_ns": lo,
        "max_ns": hi,
        "spread_ns": hi - lo,
    }


def summarize_ms(runs_s: list[float]) -> dict:
    ms = [dt * 1e3 for dt in runs_s]
    med = statistics.median(ms)
    lo, hi = min(ms), max(ms)
    return {
        "runs_s": runs_s,
        "median_ms": med,
        "min_ms": lo,
        "max_ms": hi,
        "spread_ms": hi - lo,
    }


def minus_startup_us(stats: dict, startup: dict, n_cases: int) -> float:
    return max(0.0, stats["median_us"] - startup["median_ms"] * 1e3 / n_cases)


def format_ratio(num: float, den: float) -> str:
    if num > 0 and den > 0 and math.isfinite(num) and math.isfinite(den):
        return f"{num / den:.2f}×"
    return "n/a"


def time_startup(rattle_cmd: list[str], ruckig_cmd: list[str], empty_path: Path,
                 out_rattle: Path, out_ruckig: Path, runs: int, phase: str) -> tuple[dict, dict]:
    run_and_check(rattle_cmd, empty_path, out_rattle, 0, f"{phase} (rattle startup warmup)")
    run_and_check(ruckig_cmd, empty_path, out_ruckig, 0, f"{phase} (ruckig startup warmup)")
    rattle_s, ruckig_s = [], []
    for _ in range(runs):
        rattle_s.append(run_and_check(rattle_cmd, empty_path, out_rattle, 0, f"{phase} (rattle startup)"))
        ruckig_s.append(run_and_check(ruckig_cmd, empty_path, out_ruckig, 0, f"{phase} (ruckig startup)"))
    return summarize_ms(rattle_s), summarize_ms(ruckig_s)


def time_corpus(rattle_cmd: list[str], ruckig_cmd: list[str], cases_path: Path, n_cases: int, n_total: int,
                out_rattle: Path, out_ruckig: Path, out_cat: Path, runs: int, label: str) -> tuple[dict, dict, dict]:
    cat_cmd = ["cat"]
    run_and_check(rattle_cmd, cases_path, out_rattle, n_cases, f"{label} (rattle warmup)")
    run_and_check(ruckig_cmd, cases_path, out_ruckig, n_cases, f"{label} (ruckig warmup)")
    run_and_check(cat_cmd, cases_path, out_cat, n_total, f"{label} (cat warmup)")

    rattle_s, ruckig_s, cat_s = [], [], []
    for _ in range(runs):
        rattle_s.append(run_and_check(rattle_cmd, cases_path, out_rattle, n_cases, f"{label} (rattle)"))
        ruckig_s.append(run_and_check(ruckig_cmd, cases_path, out_ruckig, n_cases, f"{label} (ruckig)"))
        cat_s.append(run_and_check(cat_cmd, cases_path, out_cat, n_total, f"{label} (cat)"))
    return summarize_us(rattle_s, n_cases), summarize_us(ruckig_s, n_cases), summarize_us(cat_s, n_cases)


def time_solver_only(rattle_cmd: list[str], ruckig_cmd: list[str], cases_path: Path,
                     n_cases: int, reps: int, runs: int, label: str) -> tuple[dict, dict]:
    run_solver_time(rattle_cmd, reps, cases_path, n_cases, f"{label} (rattle solver warmup)")
    run_solver_time(ruckig_cmd, reps, cases_path, n_cases, f"{label} (ruckig solver warmup)")
    rattle_s, ruckig_s = [], []
    for _ in range(runs):
        rattle_s.append(run_solver_time(rattle_cmd, reps, cases_path, n_cases, f"{label} (rattle solver)"))
        ruckig_s.append(run_solver_time(ruckig_cmd, reps, cases_path, n_cases, f"{label} (ruckig solver)"))
    calls = n_cases * reps
    return summarize_ns(rattle_s, calls, reps), summarize_ns(ruckig_s, calls, reps)


def benchmark_phase(phase: str, short_label: str, table_label: str, binary: Path, ruckig: Path,
                    n: int, seed: int, runs: int, reps: int, tmpdir: Path) -> dict:
    cases_path = tmpdir / f"cases_{phase}.txt"
    empty_path = tmpdir / "empty.txt"
    empty_path.write_bytes(b"")
    out_rattle = tmpdir / f"out_{phase}_rattle.txt"
    out_ruckig = tmpdir / f"out_{phase}_ruckig.txt"
    out_cat = tmpdir / f"out_{phase}_cat.txt"
    n_cases, n_total = generate_cases(phase, n, seed, cases_path)

    rattle_cmd = [str(binary)]
    ruckig_cmd = [str(ruckig)]

    rattle_solver, ruckig_solver = time_solver_only(
        rattle_cmd, ruckig_cmd, cases_path, n_cases, reps, runs, phase
    )
    rattle_startup, ruckig_startup = time_startup(
        rattle_cmd, ruckig_cmd, empty_path, out_rattle, out_ruckig, runs, phase
    )
    rattle, ruckig_stats, passthrough = time_corpus(
        rattle_cmd, ruckig_cmd, cases_path, n_cases, n_total, out_rattle, out_ruckig, out_cat, runs, phase
    )

    rattle_statuses = parse_statuses(out_rattle, is_ruckig=False, label=f"{phase} (rattle)")
    ruckig_statuses = parse_statuses(out_ruckig, is_ruckig=True, label=f"{phase} (ruckig)")
    if rattle_statuses.keys() != ruckig_statuses.keys():
        raise RuntimeError(f"{phase}: case IDs differ between Rattle and Ruckig outputs")
    rattle_ok = sum(rattle_statuses.values())
    ruckig_ok = sum(ruckig_statuses.values())
    both_ok_ids = {cid for cid, ok in rattle_statuses.items() if ok and ruckig_statuses[cid]}
    if rattle_ok == 0:
        raise RuntimeError(f"{phase}: Rattle solved 0 of {n_cases} cases")
    if ruckig_ok == 0:
        raise RuntimeError(f"{phase}: Ruckig solved 0 of {n_cases} cases")
    if not both_ok_ids:
        raise RuntimeError(f"{phase}: Rattle and Ruckig solved 0 cases in common")

    both_solved = None
    if len(both_ok_ids) < n_cases:
        both_path = tmpdir / f"cases_{phase}_both.txt"
        b_cases, b_total = filter_cases(cases_path, both_ok_ids, both_path)
        b_ra_sol, b_ru_sol = time_solver_only(
            rattle_cmd, ruckig_cmd, both_path, b_cases, reps, runs, f"{phase} (both solved)"
        )
        b_ra, b_ru, b_cat = time_corpus(
            rattle_cmd, ruckig_cmd, both_path, b_cases, b_total,
            out_rattle, out_ruckig, out_cat, runs, f"{phase} (both solved)",
        )
        b_ra_st = parse_statuses(out_rattle, is_ruckig=False, label=f"{phase} both-solved (rattle)")
        b_ru_st = parse_statuses(out_ruckig, is_ruckig=True, label=f"{phase} both-solved (ruckig)")
        if not all(b_ra_st.values()) or not all(b_ru_st.values()):
            raise RuntimeError(f"{phase}: rejected case appeared inside both-solved subset")
        both_solved = {
            "cases": b_cases,
            "rattle_solver": b_ra_sol,
            "ruckig_solver": b_ru_sol,
            "rattle": b_ra,
            "ruckig": b_ru,
            "passthrough": b_cat,
            "rattle_minus_startup_us": minus_startup_us(b_ra, rattle_startup, b_cases),
            "ruckig_minus_startup_us": minus_startup_us(b_ru, ruckig_startup, b_cases),
            "rattle_est_us": max(0.0, b_ra["median_us"] - b_cat["median_us"]),
            "ruckig_est_us": max(0.0, b_ru["median_us"] - b_cat["median_us"]),
        }

    return {
        "phase": phase,
        "short_label": short_label,
        "label": table_label,
        "cases": n_cases,
        "binary": str(binary),
        "binary_sha256": sha256_file(binary),
        "counts": {
            "rattle_ok": rattle_ok,
            "rattle_rejected": n_cases - rattle_ok,
            "ruckig_ok": ruckig_ok,
            "ruckig_rejected": n_cases - ruckig_ok,
            "both_ok": len(both_ok_ids),
        },
        "rattle_solver": rattle_solver,
        "ruckig_solver": ruckig_solver,
        "rattle_startup": rattle_startup,
        "ruckig_startup": ruckig_startup,
        "rattle": rattle,
        "ruckig": ruckig_stats,
        "passthrough": passthrough,
        "rattle_minus_startup_us": minus_startup_us(rattle, rattle_startup, n_cases),
        "ruckig_minus_startup_us": minus_startup_us(ruckig_stats, ruckig_startup, n_cases),
        "rattle_est_us": max(0.0, rattle["median_us"] - passthrough["median_us"]),
        "ruckig_est_us": max(0.0, ruckig_stats["median_us"] - passthrough["median_us"]),
        "both_solved": both_solved,
    }


def state_phase(phase: str, label: str, binary: Path, ruckig: Path, n: int, seed: int, runs: int,
                tmpdir: Path) -> dict:
    """End-to-end CLI time (text I/O included) of a moving-state binary and of Ruckig on the same cases."""
    cases_path, empty_path = tmpdir / f"cases_{phase}.txt", tmpdir / "empty.txt"
    empty_path.write_bytes(b"")
    out_rattle, out_ruckig, out_cat = (tmpdir / f"out_{phase}_{who}.txt" for who in ("rattle", "ruckig", "cat"))
    res = subprocess.run([sys.executable, str(TESTS / "cases.py"), phase, "-n", str(n), "--seed", str(seed)],
                         capture_output=True, text=True, check=True)
    cases_path.write_text(res.stdout)
    n_cases, n_total = count_case_lines(cases_path)
    commands = [str(binary)], [str(ruckig)]
    rattle_startup, ruckig_startup = time_startup(*commands, empty_path, out_rattle, out_ruckig, runs, phase)
    rattle, ruckig_stats, _ = time_corpus(*commands, cases_path, n_cases, n_total, out_rattle, out_ruckig,
                                          out_cat, runs, phase)
    ours = parse_statuses(out_rattle, is_ruckig=False, label=f"{phase} (rattle)")
    theirs = parse_statuses(out_ruckig, is_ruckig=True, label=f"{phase} (ruckig)")
    return {"phase": phase, "label": label, "cases": n_cases, "binary_sha256": sha256_file(binary),
            "rattle": rattle, "ruckig": ruckig_stats,
            "rattle_startup": rattle_startup, "ruckig_startup": ruckig_startup,
            "rattle_ok": sum(ours.values()), "ruckig_ok": sum(theirs.values())}


def resolve_binaries(args) -> list[tuple[str, str, str, Path]]:
    selected = []
    skipped = []
    bin_dir = Path(args.bin_dir).resolve() if args.bin_dir else None
    for phase, short_label, table_label in PHASES:
        explicit = getattr(args, phase)
        path = None
        if explicit:
            path = Path(explicit).resolve()
            if not path.is_file():
                raise FileNotFoundError(f"binary for {phase} not found: {path}")
        elif bin_dir is not None:
            for candidate in (bin_dir / f"{phase}-bin", bin_dir / phase):
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    path = candidate.resolve()
                    break
            if path is None:
                skipped.append(phase)
        if path is not None:
            selected.append((phase, short_label, table_label, path))
    if skipped:
        print(f"Skipped phases (no executable binary in {bin_dir}): {', '.join(skipped)}", file=sys.stderr)
    if not selected:
        raise SystemExit("No verified binaries specified. Pass --bin-dir DIR or --velocity/--position/...")
    return selected


def _solver_row(label: str, cases: int, ra: dict, ru: dict) -> str:
    return (
        f"| {label} | {cases:,} | {ra['calls']:,} | "
        f"{ra['median_ns']:.1f} ({ra['min_ns']:.1f}–{ra['max_ns']:.1f}) | "
        f"{ru['median_ns']:.1f} ({ru['min_ns']:.1f}–{ru['max_ns']:.1f}) | "
        f"{format_ratio(ra['median_ns'], ru['median_ns'])} |"
    )


def _timing_row(label: str, cases: int, ra: dict, ru: dict, pa: dict,
                ra_net: float, ru_net: float, ra_est: float, ru_est: float) -> str:
    return (
        f"| {label} | {cases:,} | "
        f"{ra['median_us']:.2f} ({ra['min_us']:.2f}–{ra['max_us']:.2f}) | "
        f"{ru['median_us']:.2f} ({ru['min_us']:.2f}–{ru['max_us']:.2f}) | "
        f"{ra_net:.2f} / {ru_net:.2f} | "
        f"{pa['median_us']:.3f} | "
        f"{ra_est:.2f} / {ru_est:.2f} | "
        f"{format_ratio(ra['median_us'], ru['median_us'])} / {format_ratio(ra_net, ru_net)} |"
    )


def print_report(results: dict) -> None:
    mode_desc = (
        f"native ({results['machine']})" if results["native"]
        else f"x86-64 emulated on {results['machine']} (Ruckig native)"
    )
    print(
        f"Mode: {mode_desc} | {results['runs']} alternating runs per phase | "
        f"--reps {results['reps']} | seed={results['seed']} | -n {results['n_arg']}"
    )
    print()
    print("### Solver-only (in-process, no I/O)")
    print()
    print("| Phase | Cases | Calls/run | Rattle solver [ns/call] (min–max) | Ruckig solver [ns/call] (min–max) | Ratio (Rattle / Ruckig) |")
    print("|---|---:|---:|---:|---:|---:|")
    for p in results["phases"]:
        print(_solver_row(p["label"], p["cases"], p["rattle_solver"], p["ruckig_solver"]))
        if p["both_solved"] is not None:
            b = p["both_solved"]
            print(_solver_row(f"{p['label']} (both solved)", b["cases"], b["rattle_solver"], b["ruckig_solver"]))

    print()
    print("### End-to-end CLI (text-I/O dominated)")
    print()
    print("| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for p in results["phases"]:
        print(_timing_row(
            p["label"], p["cases"], p["rattle"], p["ruckig"], p["passthrough"],
            p["rattle_minus_startup_us"], p["ruckig_minus_startup_us"],
            p["rattle_est_us"], p["ruckig_est_us"],
        ))
        if p["both_solved"] is not None:
            b = p["both_solved"]
            print(_timing_row(
                f"{p['label']} (both solved)", b["cases"], b["rattle"], b["ruckig"], b["passthrough"],
                b["rattle_minus_startup_us"], b["ruckig_minus_startup_us"],
                b["rattle_est_us"], b["ruckig_est_us"],
            ))

    print()
    print("### Startup on empty input and ok / rejected counts")
    print()
    print("| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |")
    print("|---|---:|---:|---:|---:|---:|")
    for p in results["phases"]:
        rs, us, c = p["rattle_startup"], p["ruckig_startup"], p["counts"]
        print(
            f"| {p['label']} | "
            f"{rs['median_ms']:.2f} ({rs['min_ms']:.2f}–{rs['max_ms']:.2f}) | "
            f"{us['median_ms']:.2f} ({us['min_ms']:.2f}–{us['max_ms']:.2f}) | "
            f"{c['rattle_ok']:,} / {c['rattle_rejected']:,} | "
            f"{c['ruckig_ok']:,} / {c['ruckig_rejected']:,} | "
            f"{c['both_ok']:,} |"
        )


def print_state_report(phases: list[dict]) -> None:
    print()
    print("### Moving-state binaries, end to end (text I/O included)")
    print()
    print("| Phase | Cases | Rattle [µs/case] (min–max) | Ruckig [µs/case] (min–max) | Ratio (Rattle / Ruckig) | Rattle / Ruckig solved |")
    print("|---|---:|---:|---:|---:|---:|")
    for p in phases:
        ra, ru = p["rattle"], p["ruckig"]
        print(f"| {p['label']} | {p['cases']:,} | {ra['median_us']:.2f} ({ra['min_us']:.2f}–{ra['max_us']:.2f}) | "
              f"{ru['median_us']:.2f} ({ru['min_us']:.2f}–{ru['max_us']:.2f}) | "
              f"{format_ratio(ra['median_us'], ru['median_us'])} | {p['rattle_ok']:,} / {p['ruckig_ok']:,} |")


def plot_results(results: dict, out_path: Path) -> None:
    entries = []
    for p in results["phases"]:
        # One group per program. Where either side rejects a case, only the cases both solve are drawn: equal work.
        t = p["both_solved"] or p
        entries.append((
            f"{p['short_label']}\n(n = {t['cases']:,})",
            t["rattle_solver"], t["ruckig_solver"],
            t["rattle"], t["ruckig"], t["passthrough"],
            t["rattle_minus_startup_us"], t["ruckig_minus_startup_us"],
        ))
    state = results.get("moving_state") or []

    x = np.arange(len(entries), dtype=float)
    width = 0.34

    title = "Speed: verified Rattle binaries vs. Ruckig"
    if results["native"]:
        subtitle = (f"Median over {results['runs']} alternating runs (native {results['machine']}; "
                    f"solver-only: {results['reps']}× repeats in-process). Whiskers show min–max.")
    else:
        subtitle = (f"Median over {results['runs']} alternating runs (Rattle x86-64 emulated on {results['machine']}; "
                    f"solver-only: {results['reps']}× repeats in-process). Whiskers show min–max.")

    rattle_label = "Verified binary (Rattle, native x86-64)" if results["native"] else "Verified binary (Rattle, x86-64 emulated)"
    ruckig_label = "Ruckig C++ harness"

    ra_sol_med = [e[1]["median_ns"] for e in entries]
    ra_sol_err = [[e[1]["median_ns"] - e[1]["min_ns"] for e in entries],
                  [e[1]["max_ns"] - e[1]["median_ns"] for e in entries]]
    ru_sol_med = [e[2]["median_ns"] for e in entries]
    ru_sol_err = [[e[2]["median_ns"] - e[2]["min_ns"] for e in entries],
                  [e[2]["max_ns"] - e[2]["median_ns"] for e in entries]]

    ra_med = [e[3]["median_us"] for e in entries]
    ra_net = [e[6] for e in entries]
    ra_start = [max(0.0, m - n) for m, n in zip(ra_med, ra_net)]
    ra_err = [[e[3]["median_us"] - e[3]["min_us"] for e in entries],
              [e[3]["max_us"] - e[3]["median_us"] for e in entries]]

    ru_med = [e[4]["median_us"] for e in entries]
    ru_net = [e[7] for e in entries]
    ru_start = [max(0.0, m - n) for m, n in zip(ru_med, ru_net)]
    ru_err = [[e[4]["median_us"] - e[4]["min_us"] for e in entries],
              [e[4]["max_us"] - e[4]["median_us"] for e in entries]]
    cat_med = [e[5]["median_us"] for e in entries]

    out_path = Path(out_path)
    suffix = out_path.suffix or ".png"
    if out_path.stem.endswith(("-light", "-dark")):
        base = out_path.with_name(out_path.stem[:-6])
        targets = {theme: base.with_name(f"{base.name}-{theme}{suffix}") for theme in THEMES}
        extra_light = None
    else:
        base = out_path.with_name(out_path.stem)
        targets = {theme: base.with_name(f"{base.name}-{theme}{suffix}") for theme in THEMES}
        extra_light = out_path
    targets["light"].parent.mkdir(parents=True, exist_ok=True)

    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        surface, text, text2, grid, series = (theme["surface"], theme["text"], theme["text2"],
                                              theme["grid"], theme["series"])
        height, rows = (11.6, 3) if state else (8.2, 2)
        fig, axes = plt.subplots(rows, 1, figsize=(10.5, height), dpi=140)
        ax_sol, ax_e2e = axes[0], axes[1]
        top = 1 - 1.56 / height
        fig.subplots_adjust(left=0.09, right=0.975, top=top, bottom=0.8 / height, hspace=0.45)

        fig.text(0.09, 1 - 0.45 / height, title, color=text, fontsize=18)
        fig.text(0.09, 1 - 0.8 / height, subtitle, color=text2, fontsize=9.8)

        err_kw = dict(fmt="none", ecolor=text, elinewidth=1.1, capsize=3, capthick=1.1, zorder=4)

        # Top panel: headline solver-only (in-process, no I/O) in ns/call.
        ax_sol.grid(axis="y", color=grid, linewidth=0.8)
        ax_sol.set_axisbelow(True)
        ax_sol.tick_params(length=3, width=0.7)
        ax_sol.set_title("Solver only (in-process, no I/O)", loc="left", color=text, fontsize=11.5, pad=8)

        ax_sol.bar(x - width / 2, ra_sol_med, width, color=series[0], label=rattle_label, zorder=3)
        ax_sol.bar(x + width / 2, ru_sol_med, width, color=series[1], label=ruckig_label, zorder=3)
        ax_sol.errorbar(x - width / 2, ra_sol_med, yerr=ra_sol_err, **err_kw)
        ax_sol.errorbar(x + width / 2, ru_sol_med, yerr=ru_sol_err, **err_kw)

        sol_ymax = max(max(e[1]["max_ns"], e[2]["max_ns"]) for e in entries)
        ax_sol.set_ylim(0, sol_ymax * 1.20 if sol_ymax > 0 else 1.0)
        sol_pad = ax_sol.get_ylim()[1] * 0.028
        for i, e in enumerate(entries):
            ax_sol.text(x[i] - width / 2, e[1]["max_ns"] + sol_pad, f"{e[1]['median_ns']:.1f}",
                        ha="center", va="bottom", color=text, fontsize=9)
            ax_sol.text(x[i] + width / 2, e[2]["max_ns"] + sol_pad, f"{e[2]['median_ns']:.1f}",
                        ha="center", va="bottom", color=text, fontsize=9)
        ax_sol.set_ylabel("Median time per call [ns]")

        # Bottom panel: secondary end-to-end CLI (text-I/O dominated) in us/case.
        ax_e2e.grid(axis="y", color=grid, linewidth=0.8)
        ax_e2e.set_axisbelow(True)
        ax_e2e.tick_params(length=3, width=0.7)
        ax_e2e.set_title("End-to-end CLI (text-I/O dominated; solid = minus startup, pale top = startup)",
                         loc="left", color=text, fontsize=11.5, pad=8)

        ax_e2e.bar(x - width / 2, ra_net, width, color=series[0], zorder=3)
        ax_e2e.bar(x - width / 2, ra_start, width, bottom=ra_net, color=series[0], alpha=0.30, zorder=3)
        ax_e2e.bar(x + width / 2, ru_net, width, color=series[1], zorder=3)
        ax_e2e.bar(x + width / 2, ru_start, width, bottom=ru_net, color=series[1], alpha=0.30, zorder=3)
        ax_e2e.errorbar(x - width / 2, ra_med, yerr=ra_err, **err_kw)
        ax_e2e.errorbar(x + width / 2, ru_med, yerr=ru_err, **err_kw)

        for i, c in enumerate(cat_med):
            ax_e2e.hlines(c, x[i] - width, x[i] + width, colors=text2, linestyles="--", linewidth=1.2,
                          label="Pass-through (cat)" if i == 0 else None, zorder=5)

        e2e_ymax = max(max(e[3]["max_us"], e[4]["max_us"]) for e in entries)
        ax_e2e.set_ylim(0, e2e_ymax * 1.20 if e2e_ymax > 0 else 1.0)
        e2e_pad = ax_e2e.get_ylim()[1] * 0.028
        for i, e in enumerate(entries):
            ax_e2e.text(x[i] - width / 2, e[3]["max_us"] + e2e_pad, f"{e[3]['median_us']:.2f}",
                        ha="center", va="bottom", color=text, fontsize=9)
            ax_e2e.text(x[i] + width / 2, e[4]["max_us"] + e2e_pad, f"{e[4]['median_us']:.2f}",
                        ha="center", va="bottom", color=text, fontsize=9)
        ax_sol.set_xticks(x, [e[0] for e in entries])
        ax_e2e.set_xticks(x, [e[0] for e in entries])
        ax_e2e.set_ylabel("Median time per case [µs]")

        h1, l1 = ax_sol.get_legend_handles_labels()
        h2, l2 = ax_e2e.get_legend_handles_labels()
        fig.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left", bbox_to_anchor=(0.083, 1 - 0.92 / height),
                   ncol=3, fontsize=9.5, labelcolor=text)

        if state:
            ax = axes[2]
            xs = np.arange(len(state), dtype=float)
            ax.grid(axis="y", color=grid, linewidth=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(length=3, width=0.7)
            ax.set_title("Moving-state binaries, end to end, text I/O included (no solver-only timer)",
                         loc="left", color=text, fontsize=11.5, pad=8)
            for offset, who, colour in ((-width / 2, "rattle", series[0]), (width / 2, "ruckig", series[1])):
                values = [p[who]["median_us"] for p in state]
                ax.bar(xs + offset, values, width, color=colour, zorder=3)
                ax.errorbar(xs + offset, values, yerr=[[p[who]["median_us"] - p[who]["min_us"] for p in state],
                                                       [p[who]["max_us"] - p[who]["median_us"] for p in state]],
                            **err_kw)
                for i, p in enumerate(state):
                    ax.text(xs[i] + offset, p[who]["max_us"], f"{values[i]:.3g}", ha="center", va="bottom",
                            color=text, fontsize=9)
            ax.set_ylim(0, max(p["rattle"]["max_us"] for p in state) * 1.18)
            ax.set_xlim(-0.6, len(state) - 0.4)
            ax.set_xticks(xs, [f"{textwrap.fill(p['label'], 24)}\n(n = {p['cases']:,})" for p in state])
            ax.set_ylabel("Median time per case [µs]")

        fig.savefig(targets[theme_name], facecolor=surface)
        if theme_name == "light" and extra_light is not None:
            fig.savefig(extra_light, facecolor=surface)
        plt.close(fig)




# ---------------------------------------------------------------------------
# Colours shared by every figure
# ---------------------------------------------------------------------------

THEMES = {
    "light": {
        "surface": "#ffffff",
        "text": "#1f2328",
        "text2": "#59636e",
        "grid": "#e4e7eb",
        "faint": "#c9ced4",
        "limit": "#59636e",
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"],
        "cone": "#cce3fd",
        "fill": "#e8f8f4",
        "states": {
            "done": ("#d9f4ec", "#00805f"),
            "partial": ("#fde9dc", "#b64a12"),
            "next": ("#dceafb", "#1b66bd"),
            "planned": ("#f3f3f3", "#8a8a8a"),
            "na": ("#ffffff", "#8a8a8a"),
        },
    },
    "dark": {
        "surface": "#0d1117",
        "text": "#f0f6fc",
        "text2": "#9198a1",
        "grid": "#2a313c",
        "faint": "#4b5563",
        "limit": "#f0883e",
        "series": ["#5aa2f7", "#f0883e", "#2dcc9f", "#e3b341", "#f778ba", "#3fb950", "#a371f7"],
        "cone": "#1b3550",
        "fill": "#12261f",
        "states": {
            "done": ("#103a2d", "#3fb950"),
            "partial": ("#3d2317", "#f0883e"),
            "next": ("#122a44", "#5aa2f7"),
            "planned": ("#21262d", "#9198a1"),
            "na": ("#0d1117", "#9198a1"),
        },
    },
}


def apply_theme(plt, theme, font_size=11):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": font_size, "axes.edgecolor": theme["grid"],
        "axes.labelcolor": theme["text2"], "xtick.color": theme["text2"], "ytick.color": theme["text2"],
        "text.color": theme["text"], "axes.spines.top": False, "axes.spines.right": False,
        "figure.facecolor": theme["surface"], "axes.facecolor": theme["surface"],
    })


# ---------------------------------------------------------------------------
# README figures (moves and accuracy)
# ---------------------------------------------------------------------------

PROGRAMS = {
    "velocity": ("Velocity", ["velocity"], 2, 1),
    "position": ("Position, rest to rest", ["position", "--profiles"], 8, 1),
    "scurve": ("Velocity, jerk limit", ["scurve", "--profiles"], 8, 1),
    "position_jerk": ("Position, jerk limit, rest to rest", ["position_jerk", "--profiles"], 8, 1),
    "brake": ("Guaranteed stop", ["brake", "--profiles"], 8, 4),
    "velocity_state": ("Velocity, any state", ["velocity_state"], 1, 3),
    "position_state": ("Position, any state", ["position_state"], 1, 3),
    "position_jerk_state": ("Position, jerk limit, moving states", ["position_jerk_moving"], 1, 1),  # answered by position_jerk_general
}
# The moves in the first figure: (program, title, input row after the id, start (v, a), limits (v, a, j)).
MOVES = [
    ("position_jerk", "Rest to rest, 1 m", "position 1 1 3 20 0", (0, 0), (1, 3, 20)),
    ("position_jerk_state", "Moving start, target behind", "pjgeneral -0.3 0.8 0 -0.4 0 1 3 20", (.8, 0), (1, 3, 20)),
    ("brake", "Emergency stop, still speeding up", "brake 0.7 2 3 20 1", (.7, 2), (1, 3, 20)),
]


def phases(program, f, x=None):
    """The returned profile as (duration, jerk) pairs; the last value of the format is in each crate's spec."""
    if program == "brake":
        return list(zip(f[:8:2], f[1:8:2]))
    if program == "position_jerk_state":
        return [(float(t), float(j)) for t, j in common.pjgeneral_phases(x, f)]
    r1, h1, c, r2, h2, k = f[0], f[1], f[2], f[0], f[1], f[3]
    return list(zip((r1, h1, r1, c, r2, h2, r2), (k, 0., -k, 0., -k, 0., k)))


def readme_write_cases():
    import range_test  # the whole-range and boundary corpora
    WORK.mkdir(parents=True, exist_ok=True)
    for program, (_, command, *_) in PROGRAMS.items():
        text = subprocess.run([sys.executable, "tests/cases.py", *command], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout
        for name in ("wide", "edges"):
            text += "".join(f"{line}\n" for line in range_test.corpus(program, name, 20000, 1))
        moves = [f"readme_move {row}\n" for p, _, row, *_ in MOVES if p == program]
        (WORK / f"{program}.txt").write_text(text + "".join(moves))


def optimum(program, x):
    """T* from the spec's closed form, in high precision, by the shared reference."""
    if program == "velocity":
        t = common.velocity_t_star(*x[:4])
        return Decimal(t.numerator) / Decimal(t.denominator)
    if program == "position":
        return common.ramp_t_star(*x[:3])
    if program == "scurve":
        return common.ramp_t_star(abs(Decimal(x[1]) - Decimal(x[0])), x[2], x[3])
    if program == "position_jerk":
        return common.jerk_t_star(*x[:4])[0]
    if program == "brake":
        return common.stop_optimum(*x[:4])
    if program == "velocity_state":
        return common.velocity_state_t_star(*x)
    if program == "position_state":
        return common.position_state_t_star(*x)
    d, v0, _, vf, _, *limits = x
    return common.position_jerk_state_t_star_dec(d, v0, vf, *limits)


def duration(program, f, x):
    if program == "position_jerk_state":
        t = sum(t for t, _ in common.pjgeneral_phases(x, f))
        return Decimal(t.numerator) / Decimal(t.denominator)
    f = [Decimal(v) for v in f]
    if program in ("velocity", "position", "scurve"):
        return f[0]
    if program == "position_jerk":
        return 4 * f[0] + 2 * f[1] + f[2]
    if program == "brake":
        return f[0] + f[2] + f[4] + f[6]
    return f[0] + f[1] + f[2]


def measure_chunk(job):
    import range_test  # the whole-range and boundary corpora, and their reference optimum
    program, pairs, a, b = job
    getcontext().prec = 100
    eps, eta = Decimal(a) / 2 ** 52, Decimal(b) * Decimal(2) ** -1074
    shares = []
    for x, f in pairs:
        t = duration(program, f, x)
        best = range_test.settled(lambda: optimum(program, x), t)
        least = eta / Decimal(x[7]) if program == "position_jerk_state" else eta
        share = abs(t - best) / (eps * best + least)
        if share > 1 and program == "position_jerk_state":
            # Next to a jump of the least time the answer may be the fastest motion to a target within the rounding
            # (spec/position-jerk-general-1dof.md). The checker finds out that it is one, and its least time counts.
            _, low, high = check.position_jerk_general_result(tuple(x), "ok", f)
            middle = (low + high) / 2
            best = Decimal(middle.numerator) / Decimal(middle.denominator)
            share = abs(t - best) / (eps * best + least)
        shares.append(float(share))
    return shares


def measure_program(program, pool):
    name, _, a, b = PROGRAMS[program]
    cases, results = {}, {}
    for line in (WORK / f"{program}.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            i, kind, *x = line.split()
            cases[i] = (kind, [float(v) for v in x])
    for line in (WORK / f"{program}.out").read_text().splitlines():
        i, status, *f = line.split()
        results[i] = (status, [float(v) for v in f])
    assert cases.keys() == results.keys(), program
    # A prescribed duration has no optimum to compare with: only the fastest motions are measured.
    timed = [i for i, (kind, x) in cases.items() if results[i][0] == "ok" and i != "readme_move"
             and not (program == "velocity" and kind != "fastest")
             and not (program in ("position", "scurve") and x[4] != 0)]
    pairs = [(cases[i][1], results[i][1]) for i in timed]
    jobs = [(program, pairs[k:k + 1000], a, b) for k in range(0, len(pairs), 1000)]
    shares = sorted(s for chunk in pool.map(measure_chunk, jobs) for s in chunk)
    assert shares[-1] <= 1, f"{program}: outside its proved bound"
    row = {"name": name, "cases": len(cases) - ("readme_move" in cases), "timed": len(shares),
           "bound": [a, b], "median": shares[len(shares) // 2], "p99": shares[int(.99 * len(shares))],
           "worst": shares[-1]}
    return row, results.get("readme_move")


def strict(program):
    checked = "position_jerk_general" if program == "position_jerk_state" else program
    run = subprocess.run([sys.executable, "tests/check.py", checked, f"build/readme/{program}.txt",
                          f"build/readme/{program}.out", "--strict"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"{program} failed its strict check:\n{run.stdout[-2000:]}{run.stderr[-2000:]}")


def readme_measure():
    sha = dict(line.split() for line in (WORK / "sha256").read_text().splitlines())
    data = {"programs": {}, "moves": []}
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(strict, PROGRAMS))
        for program in PROGRAMS:
            row, move = measure_program(program, pool)
            data["programs"][program] = {**row, "binary": common.PROGRAM.get(program, program), "sha256": sha[program]}
            print(f"{program:20} {row['cases']:6} cases passed, worst {100 * row['worst']:.0f} % of the proved bound")
            for p, title, case, start, limits in MOVES:
                if p == program:
                    data["moves"].append({"program": p, "title": title, "input": case, "start": start,
                                          "limits": limits, "phases": phases(p, move[1], [float(v) for v in case.split()[1:]])})
    data["moves"].sort(key=lambda m: [t for _, t, *_ in MOVES].index(m["title"]))
    DATA.write_text(json.dumps(data, indent=1) + "\n")


README_THEMES = {  # surface, text, secondary text, grid, line, limit
    "light": ("#ffffff", "#1f2328", "#59636e", "#e4e7eb", "#1f6fd1", "#c2410c"),
    "dark": ("#0d1117", "#f0f6fc", "#9198a1", "#2a313c", "#5aa2f7", "#f0883e"),
}


def replay(move, n=200):
    """Velocity, acceleration and jerk along the returned phases, integrated exactly (constant jerk per phase)."""
    t0, (v, a), out = 0., move["start"], []
    for d, j in move["phases"]:
        if d > 0:
            s = np.linspace(0, d, n)
            out.append((t0 + s, v + a * s + j * s * s / 2, a + j * s, np.full(n, j)))
            t0, v, a = t0 + d, v + a * d + j * d * d / 2, a + j * d
    return [np.concatenate(c) for c in zip(*out)]


def readme_plot():
    data = json.loads(DATA.read_text())
    for theme, (surface, text, text2, grid, blue, orange) in README_THEMES.items():
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 12, "figure.facecolor": surface, "axes.facecolor": surface,
            "axes.edgecolor": grid, "axes.labelcolor": text2, "xtick.color": text2, "ytick.color": text2,
            "text.color": text, "axes.spines.top": False, "axes.spines.right": False})

        fig, axes = plt.subplots(3, 3, figsize=(12, 6.6), dpi=150, sharex="col", sharey="row")
        fig.subplots_adjust(left=.085, right=.985, top=.9, bottom=.09, wspace=.08, hspace=.14)
        for col, move in enumerate(data["moves"]):
            t, *curves = replay(move)
            axes[0, col].set_title(move["title"], loc="left", fontsize=13, color=text, pad=10)
            for row, (y, limit) in enumerate(zip(curves, move["limits"])):
                ax = axes[row, col]
                ax.grid(color=grid, linewidth=.8)
                ax.set_axisbelow(True)
                ax.tick_params(length=0)
                for side in (-limit, limit):
                    ax.axhline(side, color=orange, linewidth=1.4, linestyle=(0, (5, 3)))
                ax.plot(t, y, color=blue, linewidth=2.6, solid_joinstyle="round")
                ax.set_ylim(-1.25 * limit, 1.25 * limit)
                ax.set_yticks([-limit, 0, limit])
                ax.set_xlim(0, t[-1])
            axes[2, col].set_xlabel(f"time [s], done at {t[-1]:.3f} s")
        for ax, label in zip(axes[:, 0], ("velocity\n[m/s]", "acceleration\n[m/s²]", "jerk\n[m/s³]")):
            ax.set_ylabel(label)
        axes[0, 0].text(.02, 1.06, "limit", color=orange, fontsize=11, va="bottom")
        fig.savefig(MEDIA / f"moves-{theme}.png")
        plt.close(fig)

        rows = list(data["programs"].values())
        fig, ax = plt.subplots(figsize=(12, 4.6), dpi=150)
        fig.subplots_adjust(left=.29, right=.965, top=.87, bottom=.13)
        ax.set_xlim(0, 104)
        ax.set_ylim(len(rows) - .5, -.6)
        ax.grid(axis="x", color=grid, linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
        ax.axvline(100, color=orange, linewidth=2)
        ax.text(100, -.75, "proved bound", color=orange, ha="right", va="bottom")
        for y, r in enumerate(rows):
            ax.plot([0, 100 * r["worst"]], [y, y], color=blue, linewidth=2.5, alpha=.45, solid_capstyle="butt")
            ax.plot(100 * r["median"], y, "|", color=blue, markersize=15, markeredgewidth=3)
            ax.plot(100 * r["worst"], y, "o", color=blue, markersize=10)
        ax.text(0, -.75, "bar: middle case     dot: worst case", color=text2, va="bottom")
        ax.set_yticks(range(len(rows)), [r["name"] for r in rows])
        ax.tick_params(axis="y", labelcolor=text, labelsize=12)
        ax.set_xticks(range(0, 101, 20), [f"{x} %" for x in range(0, 101, 20)])
        ax.set_xlabel("error in the duration, as a share of the largest error the proof allows")
        fig.savefig(MEDIA / f"accuracy-{theme}.png")
        plt.close(fig)




# ---------------------------------------------------------------------------
# Ruckig comparison figure
# ---------------------------------------------------------------------------

def save(fig, filename, theme):
    fig.savefig(MEDIA / filename, facecolor=theme["surface"])
    plt.close(fig)


def state_speed_main():
    """Time per case of the two faster any-state binaries before and after, from docs/state-speed.json."""
    data = json.loads((ROOT / "docs" / "state-speed.json").read_text())
    rows = [("Velocity from any state", "velocity_state"), ("Position from any state", "position_state")]
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(9, 3.8), dpi=140)
        fig.subplots_adjust(left=.25, right=.97, top=.68, bottom=.15)
        fig.text(.02, .92, "Time per case, before and after", fontsize=16)
        fig.text(.02, .84, "End to end on an x86-64 cloud machine. Shorter is faster.", color=theme["text2"], fontsize=10)
        for offset, key, label, colour in ((-.26, "before", "before", theme["faint"]),
                                           (0, "now", "now", theme["series"][0]),
                                           (.26, "ruckig", "Ruckig harness", theme["series"][1])):
            values = [data["us_per_case"][program][key] for _, program in rows]
            bars = ax.barh([i + offset for i in range(len(rows))], values, height=.24, color=colour, label=label)
            ax.bar_label(bars, [f"{v:.3g} \u00b5s" for v in values], padding=4, fontsize=9)
        ax.set_xlim(0, 300)
        ax.set_xlabel("\u00b5s per case")
        ax.set_yticks(range(len(rows)), [label for label, _ in rows])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.invert_yaxis()
        fig.legend(loc="upper left", bbox_to_anchor=(.01, .81), ncol=3, frameon=False, fontsize=10)
        save(fig, f"state-speed-{name}.png", theme)


def sample_speed_main():
    """Time per call of the library's sample before and after, from docs/sample-speed.json."""
    rows = json.loads((ROOT / "docs" / "sample-speed.json").read_text())["motions"]
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(9, 5.2), dpi=140)
        fig.subplots_adjust(left=.33, right=.96, top=.77, bottom=.1)
        fig.text(.02, .93, "Time per sample, before and after", fontsize=16)
        fig.text(.02, .88, "Same output, bit for bit. Mean per call, native x86-64 cloud machine. Shorter is faster.",
                 color=theme["text2"], fontsize=10)
        for offset, key, label, colour in ((-.2, "before", "exact numbers, halving the range", theme["faint"]),
                                           (.2, "now", "enclosures and a guess first", theme["series"][0])):
            values = [row["sample_ns"][key]["median"] / 1000 for row in rows]
            bars = ax.barh([i + offset for i in range(len(rows))], values, height=.36, color=colour, label=label)
            ax.bar_label(bars, [f"{v:.1f} \u00b5s" if v >= 1 else f"{v:.2f} \u00b5s" for v in values], padding=4, fontsize=9)
        ax.set_xlim(0, 11.5)
        ax.set_xlabel("\u00b5s per call")
        ax.set_yticks(range(len(rows)), [row["label"] for row in rows])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.invert_yaxis()
        fig.legend(loc="upper left", bbox_to_anchor=(.01, .87), ncol=2, frameon=False, fontsize=10)
        save(fig, f"sample-speed-{name}.png", theme)


def cycle_speed_main():
    """The usual and the slowest call of a control cycle in three libraries, from docs/cycle-speed.json."""
    data = json.loads((ROOT / "docs" / "cycle-speed.json").read_text())
    rows = [(part["label"], which, part[which]) for part in data["parts"] for which in ("usual", "slowest")]
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(9, 9.4), dpi=140)
        fig.subplots_adjust(left=.36, right=.93, top=.84, bottom=.07)
        fig.text(.02, .96, "A call of the control cycle: the usual one and the slowest", fontsize=16)
        fig.text(.02, .93, "Same output, bit for bit. Each call at its fastest of five passes, native x86-64 cloud machine."
                 " Measured, not a bound.", color=theme["text2"], fontsize=10)
        series = ((-.27, "before", "before: exact numbers from the heap in every cycle", theme["faint"]),
                  (0, "value", "enclosures first, exact numbers in arrays returned by value", theme["series"][1]),
                  (.27, "now", "now: enclosures first, exact numbers written into lent numbers", theme["series"][0]))
        for offset, key, label, colour in series:
            values = [row[2][key] / 1000 for row in rows]
            bars = ax.barh([i + offset for i in range(len(rows))], values, height=.25, color=colour, label=label)
            ax.bar_label(bars, [f"{v:.0f} \u00b5s" if v >= 10 else f"{v:.1f} \u00b5s" if v >= 1 else f"{v:.2f} \u00b5s"
                               for v in values], padding=4, fontsize=8.5)
        ax.set_xscale("log")
        ax.set_xlim(.2, 400)
        ax.set_xlabel("\u00b5s per call (logarithmic)")
        ax.set_yticks(range(len(rows)), [f"{label}, {which}" for label, which, _ in rows])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.invert_yaxis()
        fig.legend(loc="upper left", bbox_to_anchor=(.01, .925), ncol=1, frameon=False, fontsize=10)
        save(fig, f"cycle-speed-{name}.png", theme)


def ruckig_main():
    """Median and 99th-percentile duration error of both, from docs/ruckig-range.json (tools/ruckig_range.sh)."""
    results = json.loads((ROOT / "docs" / "ruckig-range.json").read_text())["results"]
    rows = [(PROGRAMS[p][0], results[p]["wide"]["groups"]["fastest"]) for p in PROGRAMS]
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(10, 6.2), dpi=140)
        fig.subplots_adjust(left=.30, right=.97, top=.76, bottom=.12)
        fig.text(.02, .94, "Duration error on random inputs across the whole range", fontsize=16)
        fig.text(.02, .885, "Distance from the proved optimum T*, in units of 2\u207b\u2075\u00b2\u00b7T*. "
                 "Farther left is closer to the optimum.", color=theme["text2"], fontsize=10)
        low = 0.05
        for i, (_, group) in enumerate(rows):
            for offset, key, colour in ((-.18, "ours_error", theme["series"][0]),
                                        (.18, "theirs_error", theme["series"][1])):
                median, p99 = group[key]["median"], group[key]["p99"]
                ax.plot([max(median, low), max(p99, low)], [i + offset] * 2, color=colour, linewidth=2)
                ax.plot(max(median, low), i + offset, "o", color=colour, markersize=8)
                ax.plot(max(p99, low), i + offset, "o", color=colour, markersize=8,
                        markerfacecolor=theme["surface"], markeredgewidth=2)
        ax.set_xscale("log")
        ax.set_xlim(low, 3e16)
        ax.set_xticks([.1, 1, 10, 1e4, 1e8, 1e12, 4.5e15],
                      ["0.1", "1", "10", "10\u2074", "10\u2078", "10\u00b9\u00b2", "100 %\nof T*"])
        ax.minorticks_off()
        ax.set_ylim(len(rows) - .5, -.5)
        ax.set_yticks(range(len(rows)), [label for label, _ in rows])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.grid(axis="x", color=theme["grid"])
        ax.set_axisbelow(True)
        handles = [plt.Line2D([], [], color=theme["series"][0], marker="o", linewidth=2, label="verified binary"),
                   plt.Line2D([], [], color=theme["series"][1], marker="o", linewidth=2, label="Ruckig"),
                   plt.Line2D([], [], color=theme["text2"], marker="o", linewidth=0, label="median"),
                   plt.Line2D([], [], color=theme["text2"], marker="o", linewidth=0, markeredgewidth=2,
                              markerfacecolor=theme["surface"], label="99th percentile")]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.01, .855), ncol=4, frameon=False,
                   fontsize=10, labelcolor=theme["text"])
        save(fig, f"ruckig-range-{name}.png", theme)




def front_page_main():
    """The speed figure of docs/benchmark.md, from docs/benchmark-native.json: the closed-form solvers, as they were that day.

    `velocity` and `brake` have changed since (docs/benchmark.md, "The stop and velocity, since").

    The four state solvers (`moving_state` in the file) have changed since and were not timed next to Ruckig again."""
    results = json.loads((ROOT / "docs" / "benchmark-native.json").read_text())
    names = {"velocity": "Change of speed", "position": "Move, rest to rest", "scurve": "Change of speed, jerk limit",
             "position_jerk": "Move, rest to rest, jerk limit", "brake": "Emergency stop, jerk limit"}
    rows = [(names[p["phase"]], *((p["both_solved"] or p)[k]["median_ns"] for k in ("rattle_solver", "ruckig_solver")))
            for p in results["phases"]]
    top = max(max(row[1:]) for row in rows)
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(10, 4.3), dpi=140)
        fig.subplots_adjust(left=.235, right=.965, top=.74, bottom=.03)
        colours = theme["series"][:2]
        for i, (_, *values) in enumerate(rows):
            for offset, value, colour in zip((-.19, .19), values, colours):
                ax.barh(i + offset, value, height=.34, color=colour)
                ax.text(value + .01 * top, i + offset, f"{value:.{0 if value >= 9.95 else 1}f} ns", va="center", fontsize=10)
        ax.set_xlim(0, 1.08 * top)
        ax.set_ylim(len(rows) - .5, -.5)
        ax.set_yticks(range(len(rows)), [row[0] for row in rows])
        ax.set_xticks([])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.spines["bottom"].set_visible(False)
        ax.text(0, 1.115, "Closed-form solvers", transform=ax.transAxes, fontsize=13, fontweight="bold")
        ax.text(0, 1.035, "the solver alone, nanoseconds a call", transform=ax.transAxes, fontsize=10, color=theme["text2"])
        handles = [plt.Rectangle((0, 0), 1, 1, color=c, label=n) for c, n in zip(colours, ("proved binary", "Ruckig"))]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.225, 1.0), ncol=2, frameon=False, fontsize=11)
        save(fig, f"speed-{name}.png", theme)


# ---------------------------------------------------------------------------
# Spec animations
# ---------------------------------------------------------------------------

FPS = 20


def fastest(v0, vf, a_max, a_min):
    """spec: fastest. Full acceleration up, or full braking down."""
    a = a_max if vf >= v0 else a_min
    return a, (vf - v0) / a


def with_duration(t_f, v0, vf, a_max, a_min):
    """spec: with_duration. One constant acceleration that arrives at exactly t_f."""
    a = (vf - v0) / t_f
    return (a, t_f) if a_min <= a <= a_max else None


def frame_axes(fig, ax, title, caption, theme):
    ax.grid(True, color=theme["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    fig.text(0.09, 0.945, title, color=theme["text"], fontsize=13, va="center")
    fig.text(0.09, 0.895, caption, color=theme["text2"], fontsize=10, va="center")


def optimal_gif(theme_name, theme):
    v0, vf, a_max, a_min = -0.5, 2.0, 1.0, -1.5
    a_star, t_star = fastest(v0, vf, a_max, a_min)
    horizon = 2.2 * t_star
    t = np.linspace(0, horizon, 400)

    # Random accelerations within the limits, held at vf once they get there (u = 0 is allowed).
    rng = np.random.default_rng(7)
    others = []
    for _ in range(6):
        knots = rng.uniform(0.25, 0.95, 12) * a_max  # always within [a_min, a_max]
        u = np.repeat(knots, len(t) // 12 + 1)[: len(t)]
        v = v0 + np.concatenate([[0], np.cumsum(u[:-1] * np.diff(t))])
        hit = np.argmax(v >= vf) if (v >= vf).any() else len(v)
        v[hit:] = vf
        others.append((v, t[hit] if hit < len(t) else None))

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "No acceleration within the limits reaches the target sooner",
               "shaded: every velocity the limits can reach by then     grey: other profiles within the limits", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(-3.5, 3.2)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(vf, color=theme["text2"], linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, vf + 0.12, "target velocity", color=theme["text2"], ha="right", fontsize=10)
    ax.axvline(t_star, color=theme["grid"], linewidth=1)
    ax.text(t_star + 0.04, -3.3, "T*", color=theme["text2"], fontsize=11)

    cone = [None]
    lines = [ax.plot([], [], color=theme["text2"], linewidth=1.2, alpha=0.55)[0] for _ in others]
    (best,) = ax.plot([], [], color=theme["series"][0], linewidth=2.5, solid_capstyle="round")
    (dot,) = ax.plot([], [], "o", color=theme["series"][0], markersize=9,
                     markeredgecolor=theme["surface"], markeredgewidth=2)
    label = ax.text(0, 0, "", color=theme["text"], fontsize=10)
    arrivals = [ax.plot([], [], "o", color=theme["text2"], markersize=6)[0] for _ in others]
    v_best = np.where(t <= t_star, v0 + a_star * t, vf)

    n = int(FPS * 4.5)
    hold = int(FPS * 2)

    def draw(k):
        i = min(len(t) - 1, int(len(t) * min(k, n) / n))
        if cone[0] is not None:
            cone[0].remove()
        cone[0] = ax.fill_between(t[: i + 1], v0 + a_min * t[: i + 1], v0 + a_max * t[: i + 1],
                                  color=theme["cone"], alpha=0.6, linewidth=0)
        for line, arrival, (v, t_hit) in zip(lines, arrivals, others):
            line.set_data(t[: i + 1], v[: i + 1])
            if t_hit is not None and t[i] >= t_hit:
                arrival.set_data([t_hit], [vf])
        best.set_data(t[: i + 1], v_best[: i + 1])
        dot.set_data([t[i]], [v_best[i]])
        if t[i] >= t_star:
            label.set_position((t_star - 0.08, vf + 0.3))
            label.set_ha("right")
            label.set_text(f"fastest: full acceleration, T* = {t_star:.2f} s")
        return []

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(
        MEDIA / f"optimal-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def sync_gif(theme_name, theme):
    axes = [  # (name, v0, vf, a_max, a_min)
        ("joint 1", 0.0, 1.5, 2.0, -2.0),
        ("joint 2", 1.0, -0.8, 1.5, -1.0),
        ("joint 3", -0.4, 0.6, 0.6, -0.6),
    ]
    fast = [fastest(*ax_[1:]) for ax_ in axes]
    t_sync = max(t for _, t in fast)
    sync = [with_duration(t_sync, *ax_[1:]) for ax_ in axes]
    horizon = 1.25 * t_sync
    t = np.linspace(0, horizon, 300)

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.86, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "Three axes, synchronized to finish together",
               "dashed: each axis alone, as fast as possible     solid: synchronized with with_duration", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(-1.3, 2.0)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axvline(t_sync, color=theme["grid"], linewidth=1)
    ax.text(t_sync + 0.03, -1.22, "all done", color=theme["text2"], fontsize=10)

    profiles = []
    for (name, v0, vf, *_), (a_f, t_f), (a_s, _), color in zip(axes, fast, sync, theme["series"]):
        vfast = np.where(t <= t_f, v0 + a_f * t, vf)
        vsync = np.where(t <= t_sync, v0 + a_s * t, vf)
        (lf,) = ax.plot([], [], color=color, linewidth=1.5, linestyle=(0, (3, 3)), alpha=0.7)
        (ls,) = ax.plot([], [], color=color, linewidth=2.5, solid_capstyle="round")
        (dot,) = ax.plot([], [], "o", color=color, markersize=8,
                         markeredgecolor=theme["surface"], markeredgewidth=2)
        ax.text(horizon * 1.01, vf, name, color=theme["text"], va="center", fontsize=10, clip_on=False)
        profiles.append((vfast, vsync, lf, ls, dot))

    n = int(FPS * 4)
    hold = int(FPS * 2)

    def draw(k):
        i = min(len(t) - 1, int(len(t) * min(k, n) / n))
        for vfast, vsync, lf, ls, dot in profiles:
            lf.set_data(t[: i + 1], vfast[: i + 1])
            ls.set_data(t[: i + 1], vsync[: i + 1])
            dot.set_data([t[i]], [vsync[i]])
        return []

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(
        MEDIA / f"sync-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def position_t_star(D, v_max, a_max):
    """spec/position-1dof.md: a triangle if v_max is never reached, else a trapezoid."""
    return 2 * np.sqrt(D / a_max) if D <= v_max ** 2 / a_max else D / v_max + v_max / a_max


def trapezoid_gif(theme_name, theme):
    v_max, a_max = 1.0, 1.0
    distances = np.concatenate([np.linspace(0.05, 4.0, int(FPS * 4)), np.full(FPS * 2, 4.0)])
    horizon = position_t_star(4.0, v_max, a_max) * 1.05

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "The fastest move: a triangle, then a trapezoid",
               "shaded area: the distance covered     proved time-optimal in Lean", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(0, 1.45)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(v_max, color=theme["text2"], linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, v_max + 0.04, "velocity limit", color=theme["text2"], ha="right", fontsize=10)
    fill = [None]
    (line,) = ax.plot([], [], color=theme["series"][0], linewidth=2.5, solid_joinstyle="round")
    label = ax.text(0, 0, "", color=theme["text"], fontsize=10)

    def draw(k):
        D = distances[k]
        T = position_t_star(D, v_max, a_max)
        t = np.linspace(0, T, 300)
        v = np.minimum(v_max, np.minimum(a_max * t, a_max * (T - t)))
        if fill[0] is not None:
            fill[0].remove()
        fill[0] = ax.fill_between(t, 0, v, color=theme["cone"], alpha=0.8, linewidth=0)
        line.set_data(t, v)
        shape = "triangle" if D <= v_max ** 2 / a_max else "trapezoid"
        label.set_position((0.12, 1.22))
        label.set_text(f"{shape}\nD = {D:.2f} m, T* = {T:.2f} s")
        return []

    FuncAnimation(fig, draw, frames=len(distances), interval=1000 / FPS).save(
        MEDIA / f"trapezoid-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def animate_main():
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        optimal_gif(theme_name, theme)
        sync_gif(theme_name, theme)
        trapezoid_gif(theme_name, theme)


# ---------------------------------------------------------------------------
# Progress matrix
# ---------------------------------------------------------------------------

STATES = {  # glyph, legend label
    "done": ("✓", "done"),
    "partial": ("◐", "partly"),
    "next": ("→", "next"),
    "planned": ("○", "planned"),
    "na": ("–", "not applicable"),
}


def load_status_config(path=ROOT / "docs" / "status.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


def snapshots(cfg):
    """The matrix after each milestone: (milestone, {cell: (state, note)}, changed cells)."""
    cells, out = {}, []
    for m in cfg["milestone"]:
        m = dict(m, commit="this commit" if m["commit"] == "next" else m["commit"])
        changed = set()
        for key, val in m["set"].items():
            state, _, note = (x.strip() for x in val.partition("|"))
            assert state in STATES, f"{m['commit']}: unknown state {state!r}"
            cells[key] = (state, note)
            changed.add(key)
        out.append((m, dict(cells), changed))
    return out


def draw_status_matrix(ax, cfg, cells, changed, title, subtitle, theme):
    ax.clear()
    ax.set_axis_off()
    cols, phases = cfg["columns"], [p for p in cfg["phase"] if any(f"{p['id']}.{c}" in cells for c in cfg["columns"])]
    W, row_h = 21.0, 0.95
    H = 1.25 + row_h * len(cfg["phase"]) + 0.9
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.text(0.1, H - 0.28, title, fontsize=15, color=theme["text"], va="center")
    ax.text(0.1, H - 0.68, subtitle, fontsize=10.5, color=theme["text2"], va="center")
    x0, cw, top = 4.4, (W - 4.5) / len(cols), H - 1.25
    for j, t in enumerate(cfg["column_titles"]):
        ax.text(x0 + j * cw + cw / 2, top, t, fontsize=11, color=theme["text2"], ha="center", va="center")
    for i, p in enumerate(phases):
        y = top - row_h * (i + 1)
        ax.text(0.1, y, p["name"], fontsize=10.5, color=theme["text"], va="center")
        for j, c in enumerate(cols):
            state, note = cells.get(f"{p['id']}.{c}", ("planned", ""))
            fill, ink = theme["states"][state]
            glyph, _ = STATES[state]
            key = f"{p['id']}.{c}"
            ax.add_patch(FancyBboxPatch((x0 + j * cw + 0.06, y - 0.38), cw - 0.12, 0.76,
                                        boxstyle="round,pad=0,rounding_size=0.08", facecolor=fill,
                                        edgecolor=theme["text"] if key in changed else (theme["grid"] if state == "na" else fill),
                                        linewidth=2.2 if key in changed else 1))
            ax.text(x0 + j * cw + 0.22, y, glyph, fontsize=13, color=ink, va="center", fontweight="bold")
            ax.text(x0 + j * cw + 0.5, y, textwrap.fill(note, width=40),
                    fontsize=8.5, color=theme["text"], va="center", linespacing=1.15)
    lx = x0
    for state in ("done", "partial", "next", "planned"):
        fill, ink = theme["states"][state]
        glyph, label = STATES[state]
        ax.text(lx, 0.3, glyph, fontsize=12, color=ink, va="center", fontweight="bold")
        ax.text(lx + 0.3, 0.3, label, fontsize=10, color=theme["text2"], va="center")
        lx += 1.6
    ax.text(W - 0.1, 0.3, "outlined: changed by this commit", fontsize=10, color=theme["text2"], va="center",
            ha="right")


def general_speed_main():
    """Mean time per call of the general jerk-limited solver after each step, from docs/general-solver-native.json."""
    data = json.loads((ROOT / "docs" / "general-solver-native.json").read_text())
    rows = data["classes"]
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(9, 5), dpi=140)
        fig.subplots_adjust(left=.35, right=.96, top=.76, bottom=.1)
        fig.text(.02, .93, "General jerk-limited solver: mean time per call", fontsize=16)
        fig.text(.02, .88, "Same output at each step. Xeon Gold 5218, log scale. Enclosures: timed before the input checks used them too.", color=theme["text2"], fontsize=10)
        series = [("before", "before", theme["faint"], "s"), ("tests", "unused tests left out", theme["series"][1], "D"),
                  ("guesses", "and guesses probed first", theme["series"][0], "o"), ("numbers", "and shared faster numbers", theme["series"][2], "^"),
                  ("enclosures", "and enclosures first", theme["series"][3], "v")]
        for i, row in enumerate(rows):
            ax.plot([min(row["mean_us"].values()), row["mean_us"]["before"]], [i, i], color=theme["grid"], linewidth=2, zorder=1)
        for key, label, colour, marker in series:
            ax.scatter([row["mean_us"].get(key, np.nan) for row in rows], range(len(rows)), s=64, color=colour, marker=marker, label=label,
                       edgecolor=theme["surface"], linewidth=1.5, zorder=3)
        for i, row in enumerate(rows):
            for key, side, align in (("before", 9, "left"), (min(row["mean_us"], key=row["mean_us"].get), -9, "right")):
                value = row["mean_us"][key]
                ax.annotate(f"{value/1000:.1f} ms" if value >= 1000 else f"{value:.0f} \u00b5s", (value, i), (side, 0),
                            textcoords="offset points", ha=align, va="center", fontsize=9)
        ax.set_xscale("log")
        ax.set_xlim(4.5, 14000)
        ax.set_xticks([10, 100, 1000, 10000], ["10 \u00b5s", "100 \u00b5s", "1 ms", "10 ms"])
        ax.grid(axis="x", color=theme["grid"], linewidth=.6)
        ax.set_axisbelow(True)
        ax.set_yticks(range(len(rows)), [row["label"] for row in rows])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.invert_yaxis()
        fig.text(.02, .02, "Edge cases: the last two steps were timed on a larger set of them, so they are not drawn here.", color=theme["text2"], fontsize=9)
        fig.legend(loc="upper left", bbox_to_anchor=(.01, .86), ncol=5, frameon=False, fontsize=9, columnspacing=1.2, handletextpad=.3)
        save(fig, f"general-solver-native-{name}.png", theme)


def status_main():
    cfg = load_status_config()
    snaps = snapshots(cfg)
    W, H = 21.0, 1.25 + 0.95 * len(cfg["phase"]) + 0.9
    frames = [k for k in range(len(snaps)) for _ in range(3)] + [len(snaps) - 1] * 9
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig = plt.figure(figsize=(W, H), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
        last, cells, changed = snaps[-1]
        draw_status_matrix(ax, cfg, cells, changed, "Progress: spec → Lean → verified binary → test evidence",
             f"latest: {last['commit']} · {last['label']}", theme)
        fig.savefig(MEDIA / f"status-{theme_name}.png", facecolor=theme["surface"])

        def frame(k):
            m, cells, changed = snaps[k]
            draw_status_matrix(ax, cfg, cells, changed, f"Commit {k + 1} of {len(snaps)}: {m['commit']}", m["label"], theme)

        FuncAnimation(fig, frame, frames=frames).save(MEDIA / f"status-history-{theme_name}.gif",
                                                       writer=PillowWriter(fps=2))
        plt.close(fig)




def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--ruckig", default="build/ruckig-harness",
                   help="path to the ruckig-harness binary (default: build/ruckig-harness)")
    p.add_argument("--bin-dir", help="directory to auto-discover {phase}-bin or {phase} binaries")
    p.add_argument("--velocity", help="path to the verified velocity binary")
    p.add_argument("--position", help="path to the verified position binary")
    p.add_argument("--scurve", help="path to the verified position binary, which answers the S-curves of the velocity")
    p.add_argument("--position-jerk", dest="position_jerk", help="path to the verified position_jerk binary")
    p.add_argument("--brake", help="path to the verified brake binary")
    p.add_argument("-n", "--cases", type=int, default=20000,
                   help="random corpus size passed to each generator (default: 20000)")
    p.add_argument("--seed", type=int, default=1, help="RNG seed for case generators (default: 1)")
    p.add_argument("--runs", type=int, default=5, help="timed alternating runs per program (default: 5)")
    p.add_argument("--reps", type=int, default=50,
                   help="in-process solver repetitions per case for --time-solver (default: 50)")
    p.add_argument("--native", action="store_true",
                   help="require an x86-64 host (refused on non-x86-64; otherwise derived from host architecture)")
    p.add_argument("--json", dest="json_out", help="write structured results to a JSON file")
    p.add_argument("--plot", dest="plot_out",
                   help="save the light and dark comparison figures (PNG); a -light or -dark suffix names the pair, "
                        "otherwise the path is the light version and its sibling gets -dark")
    return p.parse_args(argv)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("animate", "ruckig", "status", "state-speed", "sample-speed", "general-speed",
                            "cycle-speed", "front-page"):
        if len(argv) != 1:
            raise SystemExit(f"usage: {argv[0]}")
        {"animate": animate_main, "ruckig": ruckig_main, "status": status_main,
         "state-speed": state_speed_main, "sample-speed": sample_speed_main,
         "general-speed": general_speed_main, "cycle-speed": cycle_speed_main,
         "front-page": front_page_main}[argv[0]]()
        return
    if argv and argv[0] == "readme":
        commands = {"cases": readme_write_cases, "measure": readme_measure, "plot": readme_plot}
        if len(argv) != 2 or argv[1] not in commands:
            raise SystemExit("usage: readme cases|measure|plot")
        commands[argv[1]]()
        return
    args = parse_args(argv)
    if args.runs < 1:
        raise SystemExit("--runs must be at least 1")
    if args.reps < 1:
        raise SystemExit("--reps must be at least 1")
    machine = platform.machine()
    is_x86 = machine in ("x86_64", "AMD64")
    if args.native and not is_x86:
        raise SystemExit(f"--native requires an x86_64 host (got {machine})")
    ruckig = Path(args.ruckig).resolve()
    if not ruckig.is_file():
        raise SystemExit(f"Ruckig harness binary not found: {ruckig}")
    selected = resolve_binaries(args)

    phase_results, state_results = [], []
    with tempfile.TemporaryDirectory(prefix="vt-bench-") as td:
        tmpdir = Path(td)
        for phase, short_label, table_label, binary in selected:
            phase_results.append(
                benchmark_phase(phase, short_label, table_label, binary, ruckig,
                                args.cases, args.seed, args.runs, args.reps, tmpdir)
            )
        for phase, label in STATE_PHASES if args.bin_dir else ():
            for binary in (Path(args.bin_dir).resolve() / f"{phase}-bin", Path(args.bin_dir).resolve() / phase):
                if binary.is_file() and os.access(binary, os.X_OK):
                    state_results.append(state_phase(phase, label, binary, ruckig, args.cases, args.seed,
                                                     args.runs, tmpdir))
                    break

    results = {
        "mode": "native" if is_x86 else "emulated",
        "native": is_x86,
        "machine": machine,
        "runs": args.runs,
        "reps": args.reps,
        "seed": args.seed,
        "n_arg": args.cases,
        "ruckig": str(ruckig),
        "ruckig_sha256": sha256_file(ruckig),
        "phases": phase_results,
        "moving_state": state_results,
    }
    print_report(results)
    if state_results:
        print_state_report(state_results)
    if args.json_out:
        out_json = Path(args.json_out)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(results, indent=2) + "\n")
    if args.plot_out:
        plot_results(results, Path(args.plot_out))


if __name__ == "__main__":
    main()
