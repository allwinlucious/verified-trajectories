"""Times builds of the closed-form solvers in turn on the same cases, solver only, and records which build it was.

    python tools/solver_timing.py --out times.json --cases ci=ci.txt:200 --cases wide=wide.txt:4 old=OLD new=NEW

Each LABEL=PROGRAM has to know --time-solver (velocity and brake do). NAME=FILE:REPS are its cases, from
tests/random/range_test.py corpus, and how often each is solved in one run. Runs of all programs alternate, so that a slow
moment of the machine meets all of them. The record holds every run, and the SHA-256 of each program and case file.
Needs only Python, on x86-64 Linux.
"""
import argparse
import hashlib
import json
import re
import statistics
import subprocess
import time
from pathlib import Path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(program, cases, reps):
    """ns per call of one run, by the raw clock: WSL adjusts the one that the programs read by some percent"""
    raw, adjusted = time.clock_gettime(time.CLOCK_MONOTONIC_RAW), time.monotonic()
    with open(cases) as stream:
        out = subprocess.run([program, "--time-solver", str(reps)], stdin=stream, capture_output=True, text=True, check=True)
    raw, adjusted = time.clock_gettime(time.CLOCK_MONOTONIC_RAW) - raw, time.monotonic() - adjusted
    fields = dict(field.split("=", 1) for field in out.stdout.split() if "=" in field)
    return float(fields["seconds"]) / int(fields["calls"]) * 1e9 * raw / adjusted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("programs", nargs="+", metavar="LABEL=PROGRAM")
    parser.add_argument("--cases", action="append", required=True, metavar="NAME=FILE:REPS")
    parser.add_argument("--runs", type=int, default=9)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    programs = {label: str(Path(path).resolve()) for label, path in (p.split("=", 1) for p in args.programs)}
    cpu = dict(re.findall(r"^(model name|cpu family|model)\s*: (.*)$", Path("/proc/cpuinfo").read_text(), re.M))
    record = {"cpu": cpu, "runs": args.runs, "programs": {label: sha256(p) for label, p in programs.items()}, "cases": {}}
    for spec in args.cases:
        name, rest = spec.split("=", 1)
        path, reps = rest.rsplit(":", 1)
        times = {label: [] for label in programs}
        for _ in range(args.runs):
            for label, program in programs.items():
                times[label].append(round(run(program, path, int(reps)), 3))
        record["cases"][name] = {"sha256": sha256(path), "reps": int(reps), "ns_per_call": {
            label: {"median": statistics.median(t), "min": min(t), "max": max(t), "runs": t} for label, t in times.items()}}
    Path(args.out).write_text(json.dumps(record, indent=1) + "\n")
    for name, found in record["cases"].items():
        for label, t in found["ns_per_call"].items():
            print(f"{name} {label}: {t['median']:.4g} ({t['min']:.4g}-{t['max']:.4g}) ns")


if __name__ == "__main__":
    main()
