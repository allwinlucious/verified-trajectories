"""Search for slow inputs of the library, one solver row at a time, and measure the times of ordinary cases.

    python tests/slow_search.py [LIBRARY] [--rows sample velocity ...] [--seconds 25] [--seed 1] [--jobs 2] [--range both]
    python tests/slow_search.py [LIBRARY] --spread 20000 [--ruckig HARNESS]
    python tests/slow_search.py [LIBRARY] --replay FILE...        the slow inputs of earlier --out files, timed again

The search is hill climbing: mutate one of the slowest inputs found, keep it when the least of several timings is
larger. A case that leaves the row or is refused does not count. `ordinary` holds every value at 0 or a magnitude in
[1e-3, 1e4]; `whole` lets it go anywhere that the library accepts. The slowest input is then shrunk to short decimals
that keep four fifths of its time. No answer is checked here; tests/stress_library.py does that.

--spread draws ordinary cases only and gives the median, p99, p99.9 and worst of the least of three timings, with the
time that Ruckig's `calculate` takes on the same cases (one process a case, five calls each, the least of three).
"""
import argparse
import heapq
import json
import math
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from stress_library import INF, Library

ROWS = ("velocity", "scurve", "velocity_state", "position", "position_state", "position_jerk", "position_jerk_state",
        "position_jerk_general")
CLASSES = (*ROWS, "sample")
CODES = {0: "velocity", 1: "velocity_state", 2: "position_state", 3: "position_jerk_general", 4: "position_jerk_state",
         5: "position", 6: "scurve"}
LOW, HIGH = 1e-3, 1e4
FIELDS = ("p0", "v0", "a0", "pf", "vf", "af", "v", "a", "j")


# ---------------------------------------------------------------------------
# Cases: (control, p0, v0, a0, pf, vf, af, v, a, j) as in tests/stress_library.py, and for `sample` a time as well
# ---------------------------------------------------------------------------

def free_fields(row):
    """The indices of a case that the row lets vary."""
    if row == "velocity":
        return [2, 5, 8]
    if row == "scurve":
        return [2, 5, 8, 9]
    if row == "velocity_state":
        return [2, 3, 5, 6, 8, 9]
    if row == "position":
        return [4, 7, 8]
    if row == "position_state":
        return [2, 4, 5, 7, 8]
    if row == "position_jerk":
        return [4, 7, 8, 9]
    if row == "position_jerk_state":
        return [2, 4, 5, 7, 8, 9]
    return [2, 3, 4, 5, 6, 7, 8, 9]


def magnitude(rng, wide):
    if not wide:
        return math.exp(rng.uniform(math.log(LOW), math.log(HIGH)))
    how = rng.random()
    if how < .5:
        return 10**rng.uniform(-6, 9)
    if how < .75:
        return 10**rng.uniform(-323, 300)
    return rng.choice((5e-324, 1e-323, 2.0**-1022, 1e-300, 1e-160, 1e-20, 1e-6, 1.0, 999999999.9999999))


def fresh(row, rng, wide):
    if row == "sample":
        case = fresh(rng.choice(ROWS), rng, wide)
        return (*case, magnitude(rng, wide))
    x = ["velocity" if row in ("velocity", "scurve", "velocity_state") else "position",
         0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, INF if row in ("velocity", "position", "position_state") else 1.0]
    free = free_fields(row)
    for i in free:
        if i > 6:
            x[i] = magnitude(rng, False) if not wide else min(max(magnitude(rng, True), 1.1e-6), 999999999.0)
    for i in free:
        if i == 4 or i in (2, 5) and x[0] == "velocity":
            x[i] = magnitude(rng, wide) * rng.choice((-1, 1))
        elif i in (2, 5):
            x[i] = x[7] * rng.uniform(-1, 1)
        elif i in (3, 6):
            x[i] = x[8] * rng.uniform(-1, 1)
    if wide and rng.random() < .5:
        x[rng.choice(free)] = magnitude(rng, True) * rng.choice((-1, 1))
    return tuple(x)


def inside(case, wide):
    return wide or all(x == 0 or LOW <= abs(x) <= HIGH or x == INF for x in case[1:])


def mutate(row, rng, case, wide):
    x = list(case)
    free = [*range(1, 10), 10] if row == "sample" else free_fields(row)
    for _ in range(rng.choice((1, 1, 1, 2, 3))):
        i, how = rng.choice(free), rng.random()
        if x[i] == INF:
            continue
        if how < .2:
            x[i] *= math.exp(rng.gauss(0, 1))
        elif how < .3:
            x[i] = float(f"{x[i]:.{rng.randint(0, 3)}e}")
        elif how < .4:
            x[i] = math.copysign(x[rng.choice(free)], x[i])
            if x[i] in (INF, -INF):
                return case
        elif how < .5:
            x[i] = -x[i]
        elif how < .6:
            x[i] = 0.0
        elif how < .7:
            x[i] = magnitude(rng, wide) * rng.choice((-1, 1))
        elif how < .85:
            x[i] *= 1 + rng.choice((-1, 1)) * 2.0**-rng.randint(1, 52)
        else:
            a, b = (abs(x[k]) for k in rng.choices(range(7, 10), k=2))
            x[i] = math.copysign(rng.choice((a*b, a/b if b else a, b*b/a if a else b, math.sqrt(a*b))), x[i])
            if not math.isfinite(x[i]):
                return case
    if row == "sample" and rng.random() < .2:
        x[10] = abs(x[10])
    return tuple(x)


# ---------------------------------------------------------------------------
# Timing
# ---------------------------------------------------------------------------

def rests(case):
    return case[2] == case[3] == case[5] == case[6] == 0


class Timer:
    def __init__(self, path):
        self.library = Library(str(path))

    def plan(self, case, tries):
        code, raw, spent = self.library.plan(case)
        for _ in range(tries - 1):
            spent = min(spent, self.library.plan(case)[2])
        return code, raw, spent

    def seconds(self, row, case, tries):
        """The least of `tries` timings, or None when the case is refused or another row answers it."""
        if row == "sample":
            code, raw, _ = self.library.plan(case[:10])
            if code or not (0 <= case[10] < INF):
                return None
            return min(self.library.sample(raw, case[10])[2] for _ in range(tries))
        code, raw, spent = self.library.plan(case)
        if code:
            return None
        name = CODES[raw.row]
        if name == "position_jerk_state" and rests(case):
            name = "position_jerk"
        if name != row:
            return None
        return min(spent, self.plan(case, tries - 1)[2]) if tries > 1 else spent


def shrink(timer, row, case, wide):
    """Short decimals that keep four fifths of the time."""
    best = timer.seconds(row, case, 15)
    floor = .8 * best
    x = list(case)
    for i in range(1, len(x)):
        for text in ["0", "1", *(f"{x[i]:.{k}e}" for k in range(16))]:
            y = [*x[:i], float(text), *x[i+1:]]
            if y == x:
                break
            if not inside(y, wide):
                continue
            t = timer.seconds(row, tuple(y), 7)
            if t is not None and t >= floor:
                x = y
                break
    return tuple(x), timer.seconds(row, tuple(x), 15)


def search(job):
    path, row, wide, seconds, seed = job
    rng, timer = random.Random(f"{row}/{wide}/{seed}"), Timer(path)
    until, tried, best = time.time() + seconds, 0, []   # a heap of (seconds, case)
    while time.time() < until:
        # A third of the time goes to new starting points, so that one hill does not take everything.
        case = fresh(row, rng, wide) if len(best) < 8 or rng.random() < .3 else \
            mutate(row, rng, rng.choice(best)[1], wide)
        if not inside(case, wide):
            continue
        try:
            t = timer.seconds(row, case, 1)
        except OverflowError:
            continue
        tried += 1
        if t is None or len(best) == 8 and t <= best[0][0]:
            continue
        t = timer.seconds(row, case, 5)
        if any(case == c for _, c in best) or len(best) == 8 and t <= best[0][0]:
            continue
        heapq.heappush(best, (t, case))
        if len(best) > 8:
            heapq.heappop(best)
    # The times of a busy machine: measure the kept ones again.
    best = sorted(((timer.seconds(row, c, 25), c) for _, c in best), reverse=True)
    short, t = shrink(timer, row, best[0][1], wide) if best else (None, 0.0)
    return {"row": row, "range": "whole" if wide else "ordinary", "tried": tried, "slowest": best, "short": short,
            "short_seconds": t}


# ---------------------------------------------------------------------------
# The times of ordinary cases
# ---------------------------------------------------------------------------

def ordinary(timer, row, n, seed):
    rng, out = random.Random(f"spread/{row}/{seed}"), []
    while len(out) < n:
        case = fresh(row, rng, False)
        if inside(case, False) and timer.seconds(row, case, 1) is not None:
            out.append(case)
    return out


def ruckig_line(row, case):
    _, p0, v0, a0, pf, vf, af, v, a, j = case[:10]
    x = {"velocity": ("fastest", v0, vf, a, -a, 0), "scurve": ("jerk", v0, vf, a, j, 0),
         "velocity_state": ("vstate", v0, a0, vf, af, a, j), "position": ("pstate", pf, 0, 0, v, a),
         "position_state": ("pstate", pf, v0, vf, v, a), "position_jerk": ("position", pf, v, a, j, 0),
         "position_jerk_state": ("pjstate", pf, v0, vf, v, a, j),
         "position_jerk_general": ("pjgeneral", pf, v0, a0, vf, af, v, a, j)}[row]
    return "0 " + " ".join(x if isinstance(x, str) else repr(x) for x in x) + "\n"


def ruckig_seconds(harness, row, case):
    least = INF
    for _ in range(3):
        try:
            run = subprocess.run([harness, "--time-solver", "5"], input=ruckig_line(row, case), text=True,
                                 capture_output=True, timeout=5)
        except subprocess.TimeoutExpired:
            return 5.0
        least = min(least, float(run.stdout.split("seconds=")[1].split()[0]) / 5)
    return least


def quantiles(times):
    x = sorted(times)
    return [1e6 * x[min(len(x) - 1, int(q * len(x)))] for q in (.5, .99, .999, 1)]


def spread(job):
    path, row, n, seed, harness, ruckig_cases = job
    timer = Timer(path)
    cases = ordinary(timer, row, n, seed)
    times = [timer.seconds(row, case, 3) for case in cases]
    # A time far out may be the machine's: look again.
    edge = sorted(times)[int(.99 * n)]
    times = [t if t < edge else min(t, timer.seconds(row, c, 9)) for t, c in zip(times, cases)]
    worst = max(range(n), key=times.__getitem__)
    out = {"row": row, "cases": n, "us": quantiles(times), "mean": 1e6 * sum(times) / n, "worst": cases[worst]}
    if harness and row != "sample":
        theirs = [ruckig_seconds(harness, row, case) for case in cases[:ruckig_cases]]
        out |= {"ruckig_cases": len(theirs), "ruckig_us": quantiles(theirs), "ruckig_mean": 1e6*sum(theirs)/len(theirs)}
    return out


def describe(case):
    if case is None:
        return "nothing found"
    names = dict(zip((*FIELDS, "t"), case[1:]))
    return case[0] + " " + " ".join(f"{k}={v!r}" for k, v in names.items() if v or k in "pfvaj")


def replay(path, files, tries=25):
    timer = Timer(path)
    for file in files:
        for found in json.loads(Path(file).read_text()):
            for old, case in [(found["short_seconds"], found["short"]), *found.get("slowest", [])[:3]]:
                if case is None:
                    continue
                t = timer.seconds(found["row"], tuple(case), tries)
                now = "refused" if t is None else f"{1e6*t:9.1f} us"
                print(f"{found['row']:22} {found['range']:9} {1e6*old:9.1f} us then, {now} now  {describe(case)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("library", nargs="?", default="build/bins/libmotion.so")
    parser.add_argument("--rows", nargs="+", choices=CLASSES, default=CLASSES)
    parser.add_argument("--range", choices=("ordinary", "whole", "both"), default="both")
    parser.add_argument("--seconds", type=float, default=25)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--spread", type=int, metavar="N")
    parser.add_argument("--ruckig")
    parser.add_argument("--ruckig-cases", type=int, default=2000)
    parser.add_argument("--replay", nargs="+", metavar="FILE")
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.replay:
        return replay(args.library, args.replay)
    found = []
    with ProcessPoolExecutor(args.jobs) as pool:
        if args.spread:
            jobs = [(args.library, row, args.spread, args.seed, args.ruckig, args.ruckig_cases) for row in args.rows]
            print(f"{'us':22} {'median':>9} {'p99':>9} {'p99.9':>9} {'worst':>9} {'mean':>9}")
            for x in pool.map(spread, jobs):
                found.append(x)
                print(f"{x['row']:22} " + " ".join(f"{t:9.2f}" for t in (*x["us"], x["mean"])), describe(x["worst"]))
                if "ruckig_us" in x:
                    print(f"{'  Ruckig, first ' + str(x['ruckig_cases']):22} "
                          + " ".join(f"{t:9.2f}" for t in (*x["ruckig_us"], x["ruckig_mean"])), flush=True)
        else:
            ranges = {"ordinary": [False], "whole": [True], "both": [False, True]}[args.range]
            jobs = [(args.library, row, wide, args.seconds, args.seed) for row in args.rows for wide in ranges]
            for x in pool.map(search, jobs):
                found.append(x)
                if not x["slowest"]:
                    print(f"{x['row']:22} {x['range']:9} nothing found in {x['tried']}")
                    continue
                t, case = x["slowest"][0]
                print(f"{x['row']:22} {x['range']:9} {1e6*t:9.1f} us of {x['tried']}  {describe(case)}")
                print(f"{'':22} short     {1e6*x['short_seconds']:9.1f} us  {describe(x['short'])}", flush=True)
    if args.out:
        Path(args.out).write_text(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
