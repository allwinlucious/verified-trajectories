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

    python3 tools/library_speed.py guard MAIN HERE [--slower-on-purpose]

compares two versions of the library without Ruckig, for the job slower of .github/workflows/rattle.yml: each folder has libmotion.so and
its include/. It prints a table and fails if HERE needs noticeably more instructions than MAIN, or far more time, or for a plan of one joint
more than MOST. Needs valgrind.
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
FLAGS = ["-std=c++17", "-O3", "-DNDEBUG"]
PACKAGE = f"motion-{(ROOT / 'VERSION').read_text().strip()}-linux-x86_64"
ARCHIVE = ROOT / f"build/release/{PACKAGE}.tar.gz"
UNPACKED = tempfile.TemporaryDirectory()  # goes away with the program
LIBRARY = Path(UNPACKED.name) / "libmotion.so"


def unpack():
    """Reads the archive, and loads the Python wrapper and the tests' motions with its library."""
    global PACKED, check_library, motion, range_test
    PACKED = ARCHIVE.read_bytes()
    with tarfile.open(fileobj=io.BytesIO(PACKED)) as package:
        LIBRARY.write_bytes(package.extractfile(f"{PACKAGE}/lib/libmotion.so").read())
    os.environ["MOTION_LIBRARY"] = str(LIBRARY)
    sys.path[:0] = [str(ROOT / "tests" / d) for d in ("checks", "random")] + [str(ROOT / "python")]
    import check_library
    import motion
    import range_test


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
    known = json.loads((ROOT / "docs/data/general-solver-native.json").read_text())
    for i, row in enumerate(known, 1):
        d, v0, a0, vf, af, v_max, a_max, j_max = map(float, row.split())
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
    include = ["-isystem", str(source / "include")]

    def ruckig(file):  # -w: a warning would print lines of Ruckig's source
        subprocess.run(["g++", *FLAGS, "-w", *include, "-c", str(file), "-o", str(work / f"{file.stem}.o")], check=True,
                       stderr=subprocess.DEVNULL)
        return str(work / f"{file.stem}.o")

    with ThreadPoolExecutor(3) as pool:
        objects = list(pool.map(ruckig, (f for f in sorted((source / "src/ruckig").glob("*.cpp")) if "cloud_client" not in f.name)))
    objects.append(ruckig(ROOT / "tools/trajectory_queries.cpp"))
    subprocess.run(["g++", *FLAGS, "-Wall", "-Werror", *include, f"-I{ROOT}/include", str(ROOT / "tools/library_speed.cpp"),
                    *objects, f"-L{work}", "-lmotion", "-o", str(work / "library_speed")], check=True)
    version = subprocess.run(["g++", "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    return {"ruckig_commit": commit, "compiler": version, "flags": " ".join(FLAGS)}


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


def comparisons():
    for limits in ("jerk", "nojerk"):
        for n in (1, 2, 3, 6, 7, 16):
            cases = 20000 if n == 1 else 2000
            for what in (("plan", "sided") if limits == "jerk" else ("plan",)):
                for start in ("rest", "moving", "through"):
                    yield what, n, start, limits, cases
            yield "sample", n, "moving", limits, cases
            if n > 1:
                yield "batch", n, "moving", limits, cases
            yield "loop", n, "rest", limits, 1500 if n == 1 else 300
            if n in (1, 7):
                if limits == "jerk":
                    yield "returning", n, "moving", limits, 2000
                    yield "returncycle", n, "moving", limits, 300
                yield "outside", n, "moving", limits, 2000
                yield "changed", n, "rest", limits, 300
                yield "back", n, "moving", limits, 300
            if n == 7:
                yield "simpleloop", n, "rest", limits, 300
                for digits in ("", "simple"):
                    for call in ("sample", "batch"):
                        for start in ("rest", "moving", "own", "outside"):
                            for window in ("", "first"):
                                what = digits + window + call
                                if (what, start) not in (("sample", "moving"), ("batch", "moving")):
                                    yield what, n, start, limits, cases
            if n == 1:
                for what in ("stop", "extrema", "position", "speed", "planextrema", "planposition", "planspeed"):
                    yield what, n, "moving", limits, cases
        for n in (32, 43, 128):
            yield "many", n, "rest", limits, 300


def next_to_ruckig(work, rounds, seed, core):
    def compare(kind):
        return json.loads(subprocess.run(
            [str(work / "library_speed"), "compare", *map(str, kind[:4]), str(rounds), str(kind[4]), str(seed)],
            capture_output=True, text=True, check=True, env={**os.environ, "LD_LIBRARY_PATH": str(work)}).stdout)

    return [row for kind in comparisons() for row in quietly(core, " ".join(map(str, kind[:4])), lambda: compare(kind))]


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


# What main may be exceeded by. The same library gives the same count to the last instruction, and docs/performance.md has the times.
MORE_INSTRUCTIONS, MORE_TIME = 0.02, 0.25
LABEL = "slower-on-purpose"
TITLE = "### The library next to main's"
# Instructions per plan of one joint in motion, whatever main needs. The planner in floating point answers nearly all of these moves, in 4,030 to 4,590
# with a jerk limit and 1,080 without. With an exact solve beside each answer, also one whose result is thrown away, it is 59,000 and 9,000.
MOST = {("plan", 1, start, limits): most for start in ("moving", "through") for limits, most in (("jerk", 5500), ("nojerk", 1500))}
# And those per change of the speed of one joint, a little above what they need: one quotient, or two, from plain floats, and in motion with a jerk limit from pairs of them.
MOST |= {("speed", 1, *kind): most for kind, most in ((("rest", "nojerk"), 450), (("rest", "jerk"), 540), (("moving", "nojerk"), 700), (("moving", "jerk"), 3000))}


STARTS = {"rest": "rest", "moving": "in motion", "through": "in motion, target too", "own": "in motion, each by itself", "short": "rest, first ms, cycle of 0.05 ms",
          "short-moving": "in motion, first ms, cycle of 0.05 ms"}


def guarded():
    """The kinds of calls that are compared, with the number of moves."""
    for joints in (1, 4, 7):
        for what, cases, starts in (("plan", (500, 12), ("rest", "moving", "through")), ("speed", (500, 0), ("rest", "moving")), ("sample", (500, 20), ("rest", "moving")),
                                    ("samples", (0, 20), ("rest", "moving", "own")),
                                    ("follow", (20, 2), ("rest", "short", "short-moving", "moving")), ("replan", (40, 3), ("rest", "moving"))):
            for start in starts:
                if joints == 4 and not start.startswith("short") or joints == 1 and what == "samples" or joints > 1 and what == "speed":
                    continue
                for limits in ("jerk", "nojerk"):
                    yield (what, joints, start, limits), cases[joints > 1] * (5 if what in ("follow", "replan") and start != "moving" else 1)


def judge(main, here, most=None):
    """What is wrong with a kind of call, from what guard() has measured of both, or None.
    A slower time counts only if every round of it is slower than every round of main, so one disturbed round is not enough."""
    if not all(side["instructions"] > 0 and side["ns"] and side["answers"] and not side["all_refused"] for side in (main, here)):
        return "not compared"
    if most and here["instructions"] > most:
        return "over the limit"
    if here["instructions"] > (1 + MORE_INSTRUCTIONS) * main["instructions"]:
        return "more instructions"
    if min(here["ns"]) > max((1 + MORE_TIME) * min(main["ns"]), max(main["ns"])):
        return "more time"
    return None


def verdict(faults, allowed):
    """The exit code, and the sentence above the table."""
    if "not compared" in faults:
        return 1, "**Not compared:** a kind of call has no count, no time or no answer."
    if not faults:
        return 1, "**Not compared:** no kinds of calls."
    if "over the limit" in faults:
        return 1, "**Over the limit:** a plan of one joint needs more instructions than `MOST` in `tools/library_speed.py` allows, with or without the label."
    slower = sum(f is not None for f in faults)
    if not slower:
        return 0, "**Not slower than main.**"
    if allowed:
        return 0, f"**Slower than main in {slower} of {len(faults)} kinds of calls, on purpose:** the pull request has the label `{LABEL}`."
    return 1, (f"**Slower than main in {slower} of {len(faults)} kinds of calls.** If that is on purpose, give the pull request the label "
               f"`{LABEL}` and run this job again.")


def other_interface(allowed):
    """The same where the calls of this program do not build with main's headers."""
    text = "**Not compared: the interface differs.** `tools/library_speed.cpp` builds with the headers of the pull request and not with main's"
    if allowed:
        return 0, f"{text}. The pull request has the label `{LABEL}`, so this passes without a comparison."
    return 1, f"{text}. Measure it by hand, then give the pull request the label `{LABEL}` and run this job again."


def guard(folders, allowed, rounds, seed):
    kinds, sides = list(guarded()), ("main", "here")
    libraries = {side: folder.resolve() for side, folder in zip(sides, folders)}
    results = {(kind, side): {"ns": []} for kind, _ in kinds for side in sides}
    with tempfile.TemporaryDirectory() as work:
        programs = {}
        for side, folder in reversed(libraries.items()):  # here first: what builds here and not for main shows another interface
            programs[side] = Path(work) / side
            built = subprocess.run(["g++", *FLAGS, "-DWITHOUT_RUCKIG", *["-DOF_MAIN"] * (side == "main"), "-Wall", "-Werror", f"-I{folder}/include",
                                    str(ROOT / "tools/library_speed.cpp"), str(folder / "libmotion.so"), "-o", str(programs[side])],
                                   capture_output=True, text=True)
            if built.returncode:
                print(built.stderr, file=sys.stderr)
                if side == "here":
                    sys.exit("tools/library_speed.cpp does not build with the headers and the library next to it")
                code, sentence = other_interface(allowed)
                print(f"{TITLE}\n\n{sentence}")
                return code

        def run(kind, cases, side, rounds, *before):
            done = subprocess.run([*before, str(programs[side]), *map(str, kind), str(rounds), str(cases), str(seed)], capture_output=True,
                                  text=True, env={"PATH": os.environ["PATH"], "LD_BIND_NOW": "1",
                                                  "LD_LIBRARY_PATH": str(libraries[side])})
            if done.returncode:
                sys.exit(f"{side}, {' '.join(map(str, kind))}: exit code {done.returncode}\n{done.stderr}")
            return json.loads(done.stdout), done.stderr

        def count(job):
            (kind, cases), side = job
            out, report = run(kind, cases, side, 0, "valgrind", "--tool=callgrind", "--collect-atstart=no", "--callgrind-out-file=/dev/null")
            results[kind, side].update(
                instructions=int(re.search(r"Collected : (\d+)", report)[1]) / out["calls"], answers=out["answers"],
                refused=out["refused"], all_refused=out["refused"] == out["calls"])

        for number in range(rounds):  # before the counting, while nothing else runs here
            for kind, cases in kinds:
                for side in sides[::1 if number % 2 else -1]:
                    out, _ = run(kind, cases, side, 2)
                    results[kind, side]["ns"].append(min(out["ns"]))
                    if results[kind, side].setdefault("native", out["answers"]) != out["answers"]:
                        sys.exit(f"{side}, {kind}: another answer to the same moves")
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            list(pool.map(count, itertools.product(sorted(kinds, key=lambda k: -k[0][1]), sides)))
    rows, faults, uneven = [], [], 0
    for kind, _ in kinds:
        main, here = (results[kind, side] for side in sides)
        for side, result in zip(sides, (main, here)):
            if result["answers"] != result["native"]:
                sys.exit(f"{side}, {kind}: another answer under valgrind than without it, so its count means nothing")
        faults.append(judge(main, here, MOST.get(kind)))
        other = sum(a != b for a, b in itertools.zip_longest(main["answers"], here["answers"]))
        bits = f"{other} of {len(main['answers'])}" if other else "same"
        if main["refused"] != here["refused"]:
            uneven += 1
            bits += f"; **refused calls: {main['refused']} on main, {here['refused']} here**"
        fast, now = min(main["ns"]), min(here["ns"])
        what, joints, start, limits = kind
        name = {"plan": "plan", "speed": "plan by velocity", "sample": "sample", "samples": "sample of all joints in one call", "follow": "cycle that follows", "replan": "cycle that plans"}[what]
        rows.append(f"| {name} | {joints} | {STARTS[start]} | "
                    f"{'yes' if limits == 'jerk' else 'no'} | {main['instructions']:,.0f} | {here['instructions']:,.0f} | "
                    f"{here['instructions'] / main['instructions'] - 1:+.2%} | {fast / 1e3:.3f} | {now / 1e3:.3f} | {now / fast - 1:+.1%} | "
                    f"{bits} | {f'**{faults[-1]}**' if faults[-1] else ''} |")
    code, sentence = verdict(faults, allowed)
    if uneven:
        sentence += f" In {uneven} kinds of calls the two libraries refuse different numbers of calls, and a refused call is cheap."
    sums = [hashlib.sha256((folder / "libmotion.so").read_bytes()).hexdigest()[:12] for folder in folders]
    print(f"{TITLE}\n\n{sentence}\n\n"
          f"Per call: instructions, and the time of the fastest of {rounds} rounds. More than {MORE_INSTRUCTIONS:.0%} more instructions fail, and "
          f"{MORE_TIME:.0%} more time if every round was slower than all of main's. Only the label `{LABEL}` lets either pass. "
          f"`libmotion.so` of main: `{sums[0]}`, here: `{sums[1]}`.\n\n"
          "| Call | Joints | Start | Jerk limit | Instructions, main | here | change | Time, main [µs] | here | change | Other bits in the answers | |\n"
          "|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|\n" + "\n".join(rows))
    return code


def record(results):
    """One line per measurement. Keep the rounds and load with the call they describe."""
    def compact(value):
        return json.dumps(value, separators=(",", ":"), allow_nan=False)

    def row(value):
        if isinstance(value, dict) and "kinds" in value:
            fields = (f"{compact(k)}:{record(v).rstrip() if k == 'kinds' else compact(v)}" for k, v in value.items())
            return "{" + ",\n".join(fields) + "}"
        return compact(value)

    def table(value):
        if isinstance(value, list) and value:
            return "[\n" + ",\n".join(map(row, value)) + "\n]"
        return compact(value)

    return "{\n" + ",\n".join(f"{compact(k)}: {table(v)}" for k, v in results.items()) + "\n}\n"


def main():
    if sys.argv[1:2] == ["guard"]:
        p = argparse.ArgumentParser(prog="library_speed.py guard")
        p.add_argument("folders", type=Path, nargs=2, metavar=("MAIN", "HERE"))
        p.add_argument(f"--{LABEL}", dest="allowed", action="store_true", help="report a slower library, but pass")
        p.add_argument("--rounds", type=int, default=10)
        p.add_argument("--seed", type=int, default=1)
        args = p.parse_args(sys.argv[2:])
        sys.exit(guard(args.folders, args.allowed, args.rounds, args.seed))
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--runs", type=int, default=7)
    p.add_argument("--reps", type=int, default=20)
    p.add_argument("--rounds", type=int, default=7, help="alternating rounds next to Ruckig")
    p.add_argument("--core", type=int, default=4, help="the processor that everything is measured on")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--json", type=Path)
    args = p.parse_args()
    unpack()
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
    text = record(results)
    if args.json:
        args.json.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
