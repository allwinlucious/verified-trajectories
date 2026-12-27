"""Times the C library, its Python wrapper and multi_axis, on native x86-64 Linux with the crates built.

    docker compose run --rm rattle python3 tools/library_speed.py --json docs/data/library-speed.json

The motions are those of tests/checks/check_library.py; multi_axis plans one seeded move of 7 and one of 30 axes.
Reported: the median over the runs with min and max, of the mean time per call.
"""
import argparse
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = Path(os.environ.setdefault("MOTION_LIBRARY", str(ROOT / "rattle/bazel-bin/ffi/motion_shared")))
MULTI_AXIS = ROOT / "rattle/bazel-bin/multi_axis/multi_axis_cli"
sys.path[:0] = [str(ROOT / "tests" / "checks"), str(ROOT / "python")]
import check_library  # noqa: E402
import motion  # noqa: E402


def spread(values):
    return {"median": statistics.median(values), "min": min(values), "max": max(values)}


def answered():
    """The test's motions that the library plans, as (kind, arguments)."""
    for _, kind, c in check_library.cases():
        try:
            motion.plan(**c)
        except motion.Error:
            continue
        yield kind, c


def c_library(cases, runs, reps, work):
    program = work / "library_speed"
    (work / "libmotion.so").write_bytes(LIBRARY.read_bytes())
    subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Werror", f"-I{ROOT}/include",
                    str(ROOT / "tools/library_speed.cpp"), f"-L{work}", "-lmotion", "-o", str(program)], check=True)
    rows = "".join(" ".join([kind, "1" if c["control"] == "velocity" else "0"] + [
        repr(float(x)) for x in (*c["current"], *c["target"], c["v_max"], c["a_max"], c["j_max"])]) + "\n"
        for kind, c in cases)
    out = subprocess.run([str(program), str(runs), str(reps)], input=rows, capture_output=True, text=True, check=True,
                         env={**os.environ, "LD_LIBRARY_PATH": str(work)}).stdout
    result = {}
    for line in out.splitlines():
        kind, *values = line.split()
        entry = result.setdefault(kind, {"plan": [], "sample": []})
        if values[0] == "slowest":
            entry["slowest_plan_ns"] = float(values[1])
        else:
            entry["cases"] = int(values[0])
            entry["plan"].append(float(values[1]))
            entry["sample"].append(float(values[2]))
    assert all(len(e["plan"]) == runs for e in result.values())
    return {kind: {"cases": e["cases"], "plan_ns": spread(e["plan"]), "sample_ns": spread(e["sample"]),
                   "slowest_plan_ns": e["slowest_plan_ns"]} for kind, e in result.items()}


def python_wrapper(runs, calls=20000):
    """A rest-to-rest move. It is cheap to plan, so the plan time is mostly the wrapper's; sampling is mostly the library's."""
    move = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=4, j_max=30)
    trajectory = motion.plan(**move)
    result = {"plan_ns": [], "sample_ns": []}
    for _ in range(runs):
        for key, call in (("plan_ns", lambda: motion.plan(**move)), ("sample_ns", lambda: trajectory.sample(0.5))):
            start = time.perf_counter_ns()
            for _ in range(calls):
                call()
            result[key].append((time.perf_counter_ns() - start) / calls)
    return {key: spread(values) for key, values in result.items()}


def multi_axis(runs, reps):
    rng, result = random.Random(1), {}
    for axes in (7, 30):
        joints = " ".join(repr(x) for _ in range(axes) for x in (
            rng.uniform(-3, 3), rng.uniform(0.5, 3), rng.uniform(1, 10), rng.uniform(10, 100)))
        for mode in ("together", "straight"):
            row = f"m {mode} {axes} {joints}\n"
            answer = subprocess.run([MULTI_AXIS], input=row, capture_output=True, text=True, check=True).stdout
            assert answer.split()[1] == "ok", answer
            times = []
            for _ in range(runs):
                out = subprocess.run([MULTI_AXIS, "--time-solver", str(reps)], input=row, capture_output=True,
                                     text=True, check=True).stdout
                values = dict(field.split("=") for field in out.split()[1:])
                times.append(float(values["seconds"]) / int(values["calls"]) * 1e6)
            result[f"{mode} {axes}"] = spread(times)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--runs", type=int, default=7)
    p.add_argument("--reps", type=int, default=20)
    p.add_argument("--json", type=Path)
    args = p.parse_args()
    cpu = next(l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    with tempfile.TemporaryDirectory() as work:
        library = c_library(list(answered()), args.runs, args.reps, Path(work))
    results = {"measured": time.strftime("%Y-%m-%d"), "machine": f"native x86-64, {cpu}", "runs": args.runs,
               "reps": args.reps,
               "sha256": {b.name: hashlib.sha256(b.read_bytes()).hexdigest() for b in (LIBRARY, MULTI_AXIS)},
               "c_library": library, "python": python_wrapper(args.runs),
               "multi_axis_us": multi_axis(args.runs, args.reps)}
    text = json.dumps(results, indent=1) + "\n"
    if args.json:
        args.json.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
