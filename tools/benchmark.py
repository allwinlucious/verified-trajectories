"""Speed benchmark of verified Rattle binaries against the Ruckig C++ harness.

Runs each phase with a provided verified binary on the exact same generated case file as Ruckig,
alternating the two programs across repeated runs, and also times a plain pass-through (`cat`) of
the same file to report an estimate with I/O subtracted.

Quick run on local binaries (from the repository root):
    docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \\
        > build/ruckig-harness && chmod +x build/ruckig-harness
    docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \\
        --ruckig build/ruckig-harness --bin-dir build -n 2000
"""
import argparse
import contextlib
import io
import json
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
    total_rows = 0
    case_rows = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if not stripped:
            continue
        total_rows += 1
        if not stripped.startswith("#"):
            case_rows += 1
    if case_rows == 0:
        raise RuntimeError(f"generator for {phase} produced zero cases")
    return case_rows, total_rows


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


def summarize(runs_s: list[float], n_cases: int) -> dict:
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


def benchmark_phase(phase: str, short_label: str, table_label: str, binary: Path, ruckig: Path,
                    n: int, seed: int, runs: int, tmpdir: Path) -> dict:
    cases_path = tmpdir / f"cases_{phase}.txt"
    out_rattle = tmpdir / f"out_{phase}_rattle.txt"
    out_ruckig = tmpdir / f"out_{phase}_ruckig.txt"
    out_cat = tmpdir / f"out_{phase}_cat.txt"
    n_cases, n_total = generate_cases(phase, n, seed, cases_path)

    rattle_cmd = [str(binary)]
    ruckig_cmd = [str(ruckig)]
    cat_cmd = ["cat"]

    # Warm up page cache and binary translation once, alternating the two solvers.
    run_and_check(rattle_cmd, cases_path, out_rattle, n_cases, f"{phase} (rattle warmup)")
    run_and_check(ruckig_cmd, cases_path, out_ruckig, n_cases, f"{phase} (ruckig warmup)")
    run_and_check(cat_cmd, cases_path, out_cat, n_total, f"{phase} (cat warmup)")

    rattle_s, ruckig_s, cat_s = [], [], []
    for _ in range(runs):
        rattle_s.append(run_and_check(rattle_cmd, cases_path, out_rattle, n_cases, f"{phase} (rattle)"))
        ruckig_s.append(run_and_check(ruckig_cmd, cases_path, out_ruckig, n_cases, f"{phase} (ruckig)"))
        cat_s.append(run_and_check(cat_cmd, cases_path, out_cat, n_total, f"{phase} (cat)"))

    rattle = summarize(rattle_s, n_cases)
    ruckig_stats = summarize(ruckig_s, n_cases)
    passthrough = summarize(cat_s, n_cases)
    return {
        "phase": phase,
        "short_label": short_label,
        "label": table_label,
        "cases": n_cases,
        "binary": str(binary),
        "rattle": rattle,
        "ruckig": ruckig_stats,
        "passthrough": passthrough,
        "rattle_est_us": max(0.0, rattle["median_us"] - passthrough["median_us"]),
        "ruckig_est_us": max(0.0, ruckig_stats["median_us"] - passthrough["median_us"]),
    }


def resolve_binaries(args) -> list[tuple[str, str, str, Path]]:
    selected = []
    bin_dir = Path(args.bin_dir) if args.bin_dir else None
    for phase, short_label, table_label in PHASES:
        explicit = getattr(args, phase)
        path = None
        if explicit:
            path = Path(explicit)
            if not path.is_file():
                raise FileNotFoundError(f"binary for {phase} not found: {path}")
        elif bin_dir is not None:
            for candidate in (bin_dir / f"{phase}-bin", bin_dir / phase):
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    path = candidate
                    break
        if path is not None:
            selected.append((phase, short_label, table_label, path))
    if not selected:
        raise SystemExit("No verified binaries specified. Pass --bin-dir DIR or --velocity/--position/...")
    return selected


def print_report(results: dict) -> None:
    mode_desc = (
        f"native ({results['machine']})" if results["native"]
        else f"x86-64 emulated on {results['machine']} (Ruckig native)"
    )
    print(f"Mode: {mode_desc} | {results['runs']} alternating runs per phase | seed={results['seed']} | -n {results['n_arg']}")
    print()
    print("| Phase | Cases | Rattle median [µs/case] (min–max) | Ruckig median [µs/case] (min–max) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (Rattle / Ruckig) |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for p in results["phases"]:
        ra, ru, pa = p["rattle"], p["ruckig"], p["passthrough"]
        ratio = ra["median_us"] / ru["median_us"] if ru["median_us"] > 0 else float("nan")
        print(
            f"| {p['label']} | {p['cases']:,} | "
            f"{ra['median_us']:.2f} ({ra['min_us']:.2f}–{ra['max_us']:.2f}) | "
            f"{ru['median_us']:.2f} ({ru['min_us']:.2f}–{ru['max_us']:.2f}) | "
            f"{pa['median_us']:.3f} | "
            f"{p['rattle_est_us']:.2f} / {p['ruckig_est_us']:.2f} | "
            f"{ratio:.2f}× |"
        )


def plot_results(results: dict, out_path: Path) -> None:
    import numpy as np
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from animate import GRID, SERIES, SURFACE, TEXT, TEXT2, plt

    phases = results["phases"]
    x = np.arange(len(phases), dtype=float)
    width = 0.34

    ra_med = [p["rattle"]["median_us"] for p in phases]
    ra_err = [[p["rattle"]["median_us"] - p["rattle"]["min_us"] for p in phases],
              [p["rattle"]["max_us"] - p["rattle"]["median_us"] for p in phases]]
    ru_med = [p["ruckig"]["median_us"] for p in phases]
    ru_err = [[p["ruckig"]["median_us"] - p["ruckig"]["min_us"] for p in phases],
              [p["ruckig"]["max_us"] - p["ruckig"]["median_us"] for p in phases]]
    cat_med = [p["passthrough"]["median_us"] for p in phases]

    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=140)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.73, bottom=0.18)

    title = "Speed: verified Rattle binaries vs. Ruckig"
    if results["native"]:
        subtitle = (f"Median end-to-end time per case over {results['runs']} alternating runs "
                    f"(native {results['machine']}); whiskers show min–max spread.")
    else:
        subtitle = (f"Median end-to-end time per case over {results['runs']} alternating runs "
                    f"(Rattle under x86-64 emulation on {results['machine']}; whiskers show min–max).")
    fig.text(0.09, 0.925, title, color=TEXT, fontsize=18)
    fig.text(0.09, 0.865, subtitle, color=TEXT2, fontsize=10)

    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=3, width=0.7)

    rattle_label = "Verified binary (Rattle, native x86-64)" if results["native"] else "Verified binary (Rattle, x86-64 emulated)"
    ruckig_label = "Ruckig C++ harness"

    b1 = ax.bar(x - width / 2, ra_med, width, color=SERIES[0], label=rattle_label, zorder=3)
    b2 = ax.bar(x + width / 2, ru_med, width, color=SERIES[1], label=ruckig_label, zorder=3)
    err_kw = dict(fmt="none", ecolor=TEXT, elinewidth=1.1, capsize=3, capthick=1.1, zorder=4)
    ax.errorbar(x - width / 2, ra_med, yerr=ra_err, **err_kw)
    ax.errorbar(x + width / 2, ru_med, yerr=ru_err, **err_kw)

    # Mark the pass-through (cat) baseline across each phase's bar pair.
    for i, c in enumerate(cat_med):
        ax.hlines(c, x[i] - width, x[i] + width, colors=TEXT2, linestyles="--", linewidth=1.2,
                  label="Pass-through (cat)" if i == 0 else None, zorder=5)

    ymax = max(max(p["rattle"]["max_us"], p["ruckig"]["max_us"]) for p in phases)
    ax.set_ylim(0, ymax * 1.16 if ymax > 0 else 1.0)
    pad = ax.get_ylim()[1] * 0.025
    for bar, hi in zip(b1, [p["rattle"]["max_us"] for p in phases]):
        ax.text(bar.get_x() + bar.get_width() / 2, hi + pad, f"{bar.get_height():.2f}",
                ha="center", va="bottom", color=TEXT, fontsize=9)
    for bar, hi in zip(b2, [p["ruckig"]["max_us"] for p in phases]):
        ax.text(bar.get_x() + bar.get_width() / 2, hi + pad, f"{bar.get_height():.2f}",
                ha="center", va="bottom", color=TEXT, fontsize=9)

    ax.set_xticks(x, [f"{p['short_label']}\n(n = {p['cases']:,})" for p in phases])
    ax.set_ylabel("Median time per case [µs]")
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(-0.01, 1.02), ncol=3, fontsize=9.5)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=SURFACE)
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
    p.add_argument("--native", action="store_true",
                   help="mark results as native x86-64 (default: local emulated run)")
    p.add_argument("--json", dest="json_out", help="write structured results to a JSON file")
    p.add_argument("--plot", dest="plot_out", help="save comparison figure (PNG) to this path")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.runs < 1:
        raise SystemExit("--runs must be at least 1")
    ruckig = Path(args.ruckig)
    if not ruckig.is_file():
        raise SystemExit(f"Ruckig harness binary not found: {ruckig}")
    selected = resolve_binaries(args)

    phase_results = []
    with tempfile.TemporaryDirectory(prefix="vt-bench-") as td:
        tmpdir = Path(td)
        for phase, short_label, table_label, binary in selected:
            phase_results.append(
                benchmark_phase(phase, short_label, table_label, binary, ruckig,
                                args.cases, args.seed, args.runs, tmpdir)
            )

    results = {
        "mode": "native" if args.native else "emulated",
        "native": bool(args.native),
        "machine": platform.machine(),
        "runs": args.runs,
        "seed": args.seed,
        "n_arg": args.cases,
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
