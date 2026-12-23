"""Speed benchmark of verified Rattle binaries against the Ruckig C++ harness.

For each phase with a verified binary, generates its corpus with the existing generator, then
measures:
1. Solver-only speed (in-process, no I/O) via `--time-solver REPS` over alternating runs.
2. End-to-end CLI throughput (text-I/O dominated) plus empty-input startup and `cat` pass-through.

Checks exit codes, row counts, call counts, and ok/rejected statuses on every run; when either
program rejects any cases, also times a second run (both solver-only and end-to-end) on only the
cases both programs solve.

Quick run on local binaries in Docker (from the repository root):
    mkdir -p build && docker compose -p verified-trajectories build ruckig py
    docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \\
        > build/ruckig-harness && chmod +x build/ruckig-harness
    docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \\
        --ruckig build/ruckig-harness --bin-dir build -n 2000

Native x86-64 run without Docker (using absolute or relative paths):
    python tools/benchmark.py --native --ruckig /abs/path/to/ruckig-harness \\
        --bin-dir /abs/path/to/bins -n 20000 --json benchmark-native.json --plot benchmark-light.png
"""
import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

PHASES = (
    ("velocity", "Velocity\n(acc-limited)", "Velocity (acc-limited)"),
    ("position", "Position\n(acc-limited)", "Position (acc-limited)"),
    ("scurve", "Velocity\n(jerk-limited)", "Velocity (jerk-limited)"),
    ("position_jerk", "Position\n(7-phase)", "Position (7-phase)"),
    ("brake", "Braking\n(optimal stop)", "Braking (optimal stop)"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_cases(phase: str, n: int, seed: int, dest: Path) -> tuple[int, int]:
    """Generate a phase's corpus using its existing generator; return (case_rows, total_rows)."""
    if phase == "velocity":
        res = subprocess.run(
            [sys.executable, str(TESTS / "cases.py"), "-n", str(n), "--seed", str(seed)],
            capture_output=True, text=True, check=True,
        )
        text = res.stdout
    elif phase in ("position", "scurve"):
        problem = "position" if phase == "position" else "jerk"
        res = subprocess.run(
            [sys.executable, str(TESTS / "cases_duration.py"), problem, "-n", str(n), "--seed", str(seed)],
            capture_output=True, text=True, check=True,
        )
        text = res.stdout
    elif phase in ("position_jerk", "brake"):
        if str(TESTS) not in sys.path:
            sys.path.insert(0, str(TESTS))
        mod = __import__("pjerk" if phase == "position_jerk" else "brake")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.cases(n=n, seed=seed)
        text = buf.getvalue()
    else:
        raise ValueError(f"unknown phase: {phase}")

    dest.write_text(text)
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


def plot_results(results: dict, out_path: Path) -> None:
    import numpy as np
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from animate import plt
    from theme import THEMES, apply_theme

    entries = []
    for p in results["phases"]:
        entries.append((
            f"{p['short_label']}\n(n = {p['cases']:,})",
            p["rattle_solver"], p["ruckig_solver"],
            p["rattle"], p["ruckig"], p["passthrough"],
            p["rattle_minus_startup_us"], p["ruckig_minus_startup_us"],
        ))
        if p["both_solved"] is not None:
            b = p["both_solved"]
            base_first = p["short_label"].splitlines()[0]
            entries.append((
                f"{base_first}\n(both solved)\n(n = {b['cases']:,})",
                b["rattle_solver"], b["ruckig_solver"],
                b["rattle"], b["ruckig"], b["passthrough"],
                b["rattle_minus_startup_us"], b["ruckig_minus_startup_us"],
            ))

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
        fig, (ax_sol, ax_e2e) = plt.subplots(2, 1, figsize=(10.5, 8.2), dpi=140, sharex=True)
        fig.subplots_adjust(left=0.09, right=0.975, top=0.81, bottom=0.12, hspace=0.30)

        fig.text(0.09, 0.945, title, color=text, fontsize=18)
        fig.text(0.09, 0.903, subtitle, color=text2, fontsize=9.8)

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
        ax_e2e.set_xticks(x, [e[0] for e in entries])
        ax_e2e.set_ylabel("Median time per case [µs]")

        h1, l1 = ax_sol.get_legend_handles_labels()
        h2, l2 = ax_e2e.get_legend_handles_labels()
        fig.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left", bbox_to_anchor=(0.083, 0.892),
                   ncol=3, fontsize=9.5, labelcolor=text)

        fig.savefig(targets[theme_name], facecolor=surface)
        if theme_name == "light" and extra_light is not None:
            fig.savefig(extra_light, facecolor=surface)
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
    p.add_argument("--scurve", help="path to the verified scurve binary")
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

    phase_results = []
    with tempfile.TemporaryDirectory(prefix="vt-bench-") as td:
        tmpdir = Path(td)
        for phase, short_label, table_label, binary in selected:
            phase_results.append(
                benchmark_phase(phase, short_label, table_label, binary, ruckig,
                                args.cases, args.seed, args.runs, args.reps, tmpdir)
            )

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
    }
    print_report(results)
    if args.json_out:
        out_json = Path(args.json_out)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(results, indent=2) + "\n")
    if args.plot_out:
        plot_results(results, Path(args.plot_out))


if __name__ == "__main__":
    main()
