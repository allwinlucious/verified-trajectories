"""Times the packaged C library next to Ruckig, and alone with its Python wrapper, on native x86-64 Linux with nothing else running.

    docker compose run --rm rattle python3 packaging/release.py
    docker compose run --rm rattle python3 tools/library_speed.py --json docs/data/library-speed.json

It times the library in the archive that packaging/release.py left in build/release, with the commit that it recorded for
exactly that archive, and refuses one built from a tree with changes.
Next to Ruckig (at the commit of tests/ruckig/Dockerfile, through its C++ interface) are the seeded moves of
tools/library_speed.cpp. A run in which other work took more than 2% of the measured core, and more than 0.03 s, is repeated,
and all are recorded; after five such runs nothing is written.
The motions of the library alone are those of tests/checks/check_library.py and tests/random/range_test.py. Reported there: the
median over the runs with min and max, of the mean time per call.
"""
import argparse
import hashlib
import io
import itertools
import json
import os
import re
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = f"motion-{(ROOT / 'VERSION').read_text().strip()}-linux-x86_64"
ARCHIVE = ROOT / f"build/release/{PACKAGE}.tar.gz"
UNPACKED = tempfile.TemporaryDirectory()  # goes away with the program
LIBRARY = Path(UNPACKED.name) / "libmotion.so"
PACKED = ARCHIVE.read_bytes()
with tarfile.open(fileobj=io.BytesIO(PACKED)) as package:
    LIBRARY.write_bytes(package.extractfile(f"{PACKAGE}/lib/libmotion.so").read())
os.environ["MOTION_LIBRARY"] = str(LIBRARY)
sys.path[:0] = [str(ROOT / "tests" / d) for d in ("checks", "random")] + [str(ROOT / "python")]
import check_library  # noqa: E402
import motion  # noqa: E402
import range_test  # noqa: E402


def source():
    """The commit that release.py recorded for the archive that was read."""
    built = json.loads((ROOT / "build/release-source.json").read_text())
    if built["sha256"][ARCHIVE.name] != hashlib.sha256(PACKED).hexdigest():
        sys.exit(f"{ARCHIVE} is not the archive that build/release-source.json is about")
    if not built["commit"]:
        sys.exit("the archive was built from a tree with changes, or where git could not tell the commit")
    return built["commit"]


def spread(values):
    return {"median": statistics.median(values), "min": min(values), "max": max(values)}


def corpora():
    """Moves with a jerk limit, also over the whole accepted range and at its edges, where the slow ones are."""
    for name, program in (("ci", "position_jerk_general"), ("wide", "position_jerk_state"), ("edges", "position_jerk_state")):
        for line in range_test.corpus(program, name, 3000, 1):
            d, v0, a0, vf, af, *limits = map(float, line.split()[2:])
            yield name, f"any_state_{name}", dict(control="position", current=(0, v0, a0), target=(d, vf, af),
                                                  **dict(zip(("v_max", "a_max", "j_max"), limits)))


def slow_inputs():
    """The inputs that earlier random searches found to be slow, each a kind of its own."""
    known = json.loads((ROOT / "docs/data/general-solver-native.json").read_text())["enclosures_same_slow_inputs_us"]["inputs"]
    for i, row in enumerate(known, 1):
        d, v0, a0, vf, af, v_max, a_max, j_max = map(float, row["input"].split())
        yield i, f"slow_input_{i}", dict(control="position", current=(0, v0, a0), target=(d, vf, af), v_max=v_max, a_max=a_max,
                                         j_max=j_max)


def answered():
    """The test's motions, the corpora and the slow inputs that the library plans, as (kind, arguments)."""
    for _, kind, c in itertools.chain(check_library.cases(), corpora(), slow_inputs()):
        try:
            motion.plan(**c)
        except motion.Error:
            continue
        yield kind, c


def build(work):
    """library_speed.cpp with the library as it is and Ruckig at -O3, and which Ruckig and compiler that was."""
    commit = re.search(r"^ARG RUCKIG_COMMIT=(\w+)", (ROOT / "tests/ruckig/Dockerfile").read_text(), re.M)[1]
    source = work / "ruckig"
    subprocess.run(["git", "clone", "-q", "https://github.com/pantor/ruckig", str(source)], check=True)
    subprocess.run(["git", "-C", str(source), "checkout", "-q", commit], check=True)
    (work / "libmotion.so").write_bytes(LIBRARY.read_bytes())
    flags = ["-std=c++17", "-O3", "-DNDEBUG"]
    include = ["-isystem", str(source / "include")]

    def ruckig(file):  # -w: a warning would print lines of Ruckig's source
        subprocess.run(["g++", *flags, "-w", *include, "-c", str(file), "-o", str(work / f"{file.stem}.o")], check=True,
                       stderr=subprocess.DEVNULL)
        return str(work / f"{file.stem}.o")

    with ThreadPoolExecutor(3) as pool:
        objects = list(pool.map(ruckig, (f for f in sorted((source / "src/ruckig").glob("*.cpp")) if "cloud_client" not in f.name)))
    subprocess.run(["g++", *flags, "-Wall", "-Werror", *include, f"-I{ROOT}/include", str(ROOT / "tools/library_speed.cpp"),
                    *objects, f"-L{work}", "-lmotion", "-o", str(work / "library_speed")], check=True)
    version = subprocess.run(["g++", "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    return {"ruckig_commit": commit, "compiler": version, "flags": " ".join(flags)}


def busy(core):
    """Seconds of work since the start of the machine on the other thread of the measured core, those of this program and its
    ended children, and the time. What the core did for others is the time that this program did not get."""
    threads = Path(f"/sys/devices/system/cpu/cpu{core}/topology/thread_siblings_list").read_text().strip()
    other = {f"cpu{n}" for n in threads.replace("-", ",").split(",")} - {f"cpu{core}"}
    ticks = sum(sum(map(int, f[1:4] + f[6:9])) for f in map(str.split, open("/proc/stat")) if f and f[0] in other)
    return ticks / os.sysconf("SC_CLK_TCK"), sum(os.times()[:4]), time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


def quietly(core, name, run):
    """The attempts at a run that gives a dict, up to the first in which nothing else disturbed the core."""
    attempts = []
    while not attempts or attempts[-1]["disturbed"]:
        if len(attempts) == 5:
            sys.exit(f"{name}: other work on the core in five runs, so nothing is written")
        load, before = os.getloadavg()[0], busy(core)
        row = run()
        sibling, own, seconds = (after - b for after, b in zip(busy(core), before))
        others = sibling + max(0, seconds - own)
        attempts.append({**row, "attempt": len(attempts) + 1, "seconds": round(seconds, 2), "load_before": round(load, 2),
                         "load_after": round(os.getloadavg()[0], 2), "other_work_on_core": round(others / seconds, 4),
                         "disturbed": others > max(0.02 * seconds, 0.03)})
        print(name, f"{seconds:.1f} s, others {others / seconds:.1%}", file=sys.stderr, flush=True)
    return attempts


def next_to_ruckig(work, rounds, seed, core):
    kinds = [("plan", joints, start, limits, 20000 if joints == 1 else 2000) for joints in (1, 3, 6, 7)
             for start in ("rest", "moving", "through") for limits in ("jerk", "nojerk")]
    kinds += [("sample", joints, "moving", "jerk", 20000 if joints == 1 else 2000) for joints in (1, 7)]
    kinds += [("loop", joints, "rest", "jerk", 1500 if joints == 1 else 300) for joints in (1, 3, 6, 7)]

    def compare(kind):
        return json.loads(subprocess.run(
            [str(work / "library_speed"), "compare", *map(str, kind[:4]), str(rounds), str(kind[4]), str(seed)],
            capture_output=True, text=True, check=True, env={**os.environ, "LD_LIBRARY_PATH": str(work)}).stdout)

    return [row for kind in kinds for row in quietly(core, " ".join(map(str, kind[:4])), lambda: compare(kind))]


def c_library(cases, runs, reps, work):
    program = work / "library_speed"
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
            start = time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW)
            for _ in range(calls):
                call()
            result[key].append((time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW) - start) / calls)
    return {key: spread(values) for key, values in result.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--runs", type=int, default=7)
    p.add_argument("--reps", type=int, default=20)
    p.add_argument("--rounds", type=int, default=7, help="alternating rounds next to Ruckig")
    p.add_argument("--core", type=int, default=4, help="the processor that everything is measured on")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--json", type=Path)
    args = p.parse_args()
    commit = source()
    cpu = next(l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    with tempfile.TemporaryDirectory() as work:
        built = build(Path(work))
        os.sched_setaffinity(0, {args.core})
        time.sleep(20)
        compared = next_to_ruckig(Path(work), args.rounds, args.seed, args.core)
        cases = list(answered())
        timed = (Path(work) / "libmotion.so").read_bytes()
        library = quietly(args.core, "library alone", lambda: {"kinds": c_library(cases, args.runs, args.reps, Path(work))})
    python = quietly(args.core, "python", lambda: python_wrapper(args.runs))
    packed = ((ARCHIVE.name, PACKED), (LIBRARY.name, timed))
    results = {"measured": time.strftime("%Y-%m-%d"), "machine": f"native x86-64, {cpu}", "runs": args.runs, "core": args.core,
               "reps": args.reps, "commit": commit, **built,
               "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in packed},
               "next_to_ruckig": compared, "c_library": library, "python": python}
    text = json.dumps(results, indent=1) + "\n"
    if args.json:
        args.json.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
