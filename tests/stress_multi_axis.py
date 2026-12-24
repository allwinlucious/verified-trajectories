"""Stress rattle/multi_axis: boundary cases of several joints, each answer checked exactly, against Ruckig.

    python tests/stress_multi_axis.py run BINARY [--position-jerk BINARY] [--ruckig HARNESS] [--seconds 50] [--jobs 2]
                                          [--seed 1] [--only GENERATOR,...] [--out FILE]
    python tests/stress_multi_axis.py speed BINARY [--ruckig HARNESS]
    python tests/stress_multi_axis.py slowest BINARY [--seconds 50] [--seed 1]

`run` draws batches from the generators below. Beyond tests/check_multi_axis.py it asks that
  - the axes in another order give the same rows in that order, and equal axes give equal rows,
  - an axis as slow as the slowest one of `together` keeps the times of the one-axis program, bit for bit,
  - `straight` with one moving axis has the one-axis program's times and errors.
The spec promises none of the three; the program is deterministic and symmetric, so a difference is worth a look.
`speed` times the solver by the number of axes. `slowest` climbs to the inputs that take longest per axis.
"""
import argparse
import json
import math
import random
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q

import check_multi_axis as multi
import range_test as rt
from common import T_HI, down, require, up
from stress import answers, mutate

LO, TOP = 1e-6, down(1e9)
KEEP = 6


def nudge(rng, x, n=4):
    for _ in range(rng.randint(0, n)):
        x = rng.choice((up, down))(x)
    return x


def limit(x):
    return min(max(x, LO), TOP)


def signed(rng, d):
    return -d if rng.random() < .5 else d


def ordinary(rng):
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    return log(-3, 1.5), log(-1, 1.5), log(-1, 2), log(0, 3)


def wide(rng):
    v, a, j = rt.position_jerk_limits_of(rng)
    return rt.position_jerk_longest_estimate(v, a, j) * 10.0 ** rng.uniform(-18, 0), v, a, j


def any_axis(rng):
    return (ordinary if rng.random() < .7 else wide)(rng)


def size(rng, big=64):
    return rng.choice((1, 2, 2, 2, 3, 3, 4, 6, 7, 8)) if rng.random() < .97 else rng.randint(9, big)


# ---------------------------------------------------------------------------
# Generators: rng -> (mode or None for either, axes)
# ---------------------------------------------------------------------------

def ulps_slower(rng):
    """Copies of one axis, each some units in the last place off in one or more numbers."""
    base = any_axis(rng)
    return None, [(signed(rng, nudge(rng, base[0])), *(limit(nudge(rng, x, 2)) for x in base[1:]))
                  for _ in range(max(2, size(rng)))]


def equal(rng):
    """Equal axes, up to the sign of the distance."""
    base = any_axis(rng)
    return None, [(signed(rng, base[0]), *base[1:])] * max(2, size(rng))


def regime(rng):
    """Every axis near a change of its fastest profile's shape."""
    axes = []
    for _ in range(size(rng, 16)):
        _, v, a, j = any_axis(rng)
        if rng.random() < .3:
            v = limit(nudge(rng, a * a / j))
        d = rng.choice(rt.position_jerk_thresholds(v, a, j))
        axes.append((signed(rng, abs(nudge(rng, d))), v, a, j))
    return None, axes


def ratios(rng):
    """Distances from the least float to the largest one that is allowed."""
    axes = [any_axis(rng) for _ in range(max(2, size(rng, 16)))]
    low = rng.choice((-323, -300, -200, -30, -12))
    return None, [axes[0]] + [(signed(rng, 10.0 ** rng.uniform(low, 0) * x[0]), *x[1:]) for x in axes[1:]]


def denormal(rng):
    """One tiny distance with ordinary others."""
    axes = [any_axis(rng) for _ in range(max(2, size(rng, 16)))]
    axes[0] = (signed(rng, rng.randint(1, 40) * 5e-324 * 2.0 ** rng.choice((0, 0, 10, 40, 60))), *axes[0][1:])
    rng.shuffle(axes)
    return None, axes


def corners(rng):
    """Limits at the two ends of the range."""
    ends = (LO, up(LO), TOP, down(TOP), 1.0)
    axes = []
    for _ in range(size(rng, 16)):
        v, a, j = (rng.choice(ends) for _ in range(3))
        d = rng.choice((rt.position_jerk_longest_estimate(v, a, j) * 10.0 ** rng.uniform(-20, .01),
                        nudge(rng, rng.choice(rt.position_jerk_thresholds(v, a, j)))))
        axes.append((signed(rng, abs(d)), v, a, j))
    return None, axes


def cap_together(rng):
    """The slowest axis takes 7000 s, or a unit in the last place of its distance more or less."""
    axes = [(signed(rng, d), v, a, j) for d, v, a, j in rt.position_jerk_cases_near_cap(rng, rng.choice((1, 1, 2, 3)))]
    axes += [any_axis(rng) for _ in range(size(rng, 16) - 1)]
    rng.shuffle(axes)
    return "together", axes


def cap_line(rng):
    """The line's own fastest motion takes 7000 s, or some units in the last place more or less."""
    d, v, a, j = rt.position_jerk_cases_near_cap(rng, 1)[0]
    axes = [(signed(rng, d), v, a, j)]
    tight = rng.random() < .5
    for _ in range(size(rng, 16) - 1):
        s = rng.choice((1.0, rng.random(), 10.0 ** rng.uniform(-6, 0)))
        slack = [1.0 if tight or rng.random() < .3 else 10.0 ** rng.uniform(0, 2) for _ in range(3)]
        axes.append((signed(rng, d * s), *(limit(x * s * k) for x, k in zip((v, a, j), slack))))
    if not tight and len(axes) > 1:
        axes[0] = (axes[0][0], *(limit(x * rng.choice((1.0, 10.0))) for x in axes[0][1:]))
    rng.shuffle(axes)
    return "straight", axes


def still(rng):
    """Every axis, or all but one or two, at a signed zero."""
    axes = [(rng.choice((0.0, -0.0)), *any_axis(rng)[1:]) for _ in range(size(rng))]
    for _ in range(rng.choice((0, 0, 1, 2))):
        axes[rng.randrange(len(axes))] = any_axis(rng)
    return None, axes


def proportional(rng):
    """Every axis binds the line at once, up to rounding."""
    d, v, a, j = any_axis(rng)
    axes = []
    for _ in range(max(2, size(rng, 16))):
        s = rng.choice((1.0, 2.0 ** -rng.randint(0, 30), rng.random(), 1 / 3))
        axes.append((signed(rng, d * s), *(limit(x * s) for x in (v, a, j))))
    return None, axes


def single(rng):
    return None, [(signed(rng, x[0]), *x[1:]) for x in [any_axis(rng)]]


def ordinary_axes(rng):
    return None, [(signed(rng, x[0]), *x[1:]) for x in (ordinary(rng) for _ in range(size(rng)))]


def short_decimals(rng):
    """What a person types: two digits at most, and distances down to a nanometer."""
    pick = lambda lo, hi: float(f"{10.0 ** rng.uniform(lo, hi):.1g}")
    return "together", [(signed(rng, pick(-9, 1)), pick(-1, 1), pick(-1, 2), pick(0, 3))
                        for _ in range(rng.choice((1, 2, 2, 3)))]


def mutated(rng):
    mode, axes = rng.choice(PLAIN)(rng)
    axes = list(axes)
    for _ in range(rng.randint(1, 3)):
        k = rng.randrange(len(axes))
        changed = tuple(mutate(rng, axes[k]))
        if multi.valid_axis(changed) or rng.random() < .1:
            axes[k] = changed
    return mode, axes


def thousand(rng):
    source = rng.choice((ordinary, any_axis))
    return None, [(signed(rng, x[0]), *x[1:]) for x in (source(rng) for _ in range(rng.choice((200, 1000))))]


PLAIN = (ulps_slower, equal, regime, ratios, denormal, corners, cap_together, cap_line, still, proportional, single,
         ordinary_axes, short_decimals)
GENERATORS = {f.__name__: f for f in (*PLAIN, mutated, thousand)}


def draw(name, rng):
    mode, axes = GENERATORS[name](rng)
    return mode or rng.choice(multi.MODES), axes


# ---------------------------------------------------------------------------
# Running, checking, comparing
# ---------------------------------------------------------------------------

def line(i, case):
    mode, axes = case
    return f"{i} {mode} {len(axes)} " + " ".join(repr(x) for axis in axes for x in axis)


def ruckig_line(i, axes):
    return f"{i} sync {len(axes)} " + " ".join(f"{d!r} 0 0 0 0 {v!r} {a!r} {j!r}" for d, v, a, j in axes)


def split(tokens):
    return [tokens[k:k + 4] for k in range(2, len(tokens), 4)]


def lasts(row):
    r, h, c = (Q(float(x)) for x in row[:3])  # the binary64 value, not the decimal
    return 4*r + 2*h + c


def against_one(case, tokens, one):
    """The one-axis program's rows `one` against a row of several axes."""
    mode, axes = case
    if tokens[0] == multi.INVALID:
        return
    if mode == "straight":
        require(tokens[0] == one[0][0], "status differs from the one-axis program")
        require(tokens[0] != "ok" or split(tokens)[0][:3] == one[0][1:4], "times differ from the one-axis program")
        return
    errors = [row[0] for row in one if row[0] != "ok"]
    require(tokens[0] == (errors[0] if errors else "ok"), "status differs from the one-axis program")
    if errors:
        return
    own = [lasts(row[1:4]) for row in one]
    for mine, row, t in zip(split(tokens), one, own):
        require(t != max(own) or mine[:3] == row[1:4], "the slowest axis does not keep its own times")


def compare(axes, tokens, theirs):
    """(class, detail) of Ruckig's row against the program's."""
    code, t = int(theirs[0]), float(theirs[1])
    good = code >= 0 and math.isfinite(t)
    if tokens[0] != "ok":
        return (f"both refuse ({tokens[0]}, {code})" if not good else
                f"only Ruckig answers ({tokens[0]}), over 7000 s" if t > T_HI else
                f"only Ruckig answers ({tokens[0]}), within 7000 s"), 0.0
    if not good:
        return f"Ruckig: no answer ({code})", 0.0
    mine = max(map(lasts, split(tokens)))
    gap = float((Q(t) - mine) / mine) if mine else 0.0 if t == 0 else math.inf
    ends = [float(x) for x in theirs[2::3]]
    miss = max(abs(Q(x) - Q(axis[0])) if math.isfinite(x) else math.inf for x, axis in zip(ends, axes))
    if gap < -1e-9 and any(x == 0 and axis[0] != 0 for x, axis in zip(ends, axes)):
        return "Ruckig is quicker: it leaves an axis at its start", gap
    if abs(gap) > 1e-9:
        return f"Ruckig is {'quicker' if gap < 0 else 'slower'} by more than 1e-9 of the time", gap
    size = max(abs(axis[0]) for axis in axes)
    if miss > max(1e-8, 1e-12 * size):
        return "the same time, Ruckig misses a target", float(miss)
    return "the same time" + (f", Ruckig {'less' if gap < 0 else 'more'} by rounding" if gap else ""), gap


def work(job):
    args, seed, until = job
    rng = random.Random(seed)
    tally, found, times = Counter(), {}, defaultdict(lambda: [0, 0, 0.0])

    def note(name, case, detail=""):
        tally[name] += 1
        rows = found.setdefault(name, [])
        rows.append((sum(len(repr(x)) for axis in case[1] for x in axis), case, detail))
        rows.sort(key=lambda row: row[0])
        del rows[KEEP:]

    names = args.only.split(",") if args.only else [n for n in GENERATORS for _ in range(1 if n == "thousand" else 8)]
    while time.time() < until:
        name = rng.choice(names)
        batch = [draw(name, rng) for _ in range(2 if name == "thousand" else 300)]
        rows, lost, spent = answers(args.binary, [line(i, case) for i, case in enumerate(batch)], 120)
        entry = times[name]
        entry[0] += len(batch)
        entry[1] += sum(len(axes) for _, axes in batch)
        entry[2] += spent
        for i, why in lost.items():
            note(f"FAIL {why}", batch[int(i)], why)
        orders = [rng.sample(range(len(axes)), len(axes)) for _, axes in batch]
        turned = answers(args.binary, [line(i, (mode, [axes[k] for k in order]))
                                       for i, ((mode, axes), order) in enumerate(zip(batch, orders))], 120)[0]
        ones = defaultdict(list)
        if args.position_jerk:
            asked = [f"{i}:{k} position {abs(x[0])!r} {x[1]!r} {x[2]!r} {x[3]!r} 0" for i, (mode, axes) in enumerate(batch)
                     if mode == "together" or len(axes) == 1 for k, x in enumerate(axes)]
            if asked:
                got = answers(args.position_jerk, asked, 120)[0]
                for text in asked:
                    key = text.split()[0]
                    ones[int(key.split(":")[0])].append(got[key])
        for i, case in enumerate(batch):
            mode, axes = case
            tokens = rows.get(str(i))
            tally["cases"] += 1
            tally[f"cases: {name}"] += 1
            if tokens is None:
                if str(i) not in lost:
                    note("FAIL no row", case)
                continue
            tally[f"{mode} {tokens[0]}"] += 1
            try:
                multi.check_line(mode, axes, tokens)
                other = turned.get(str(i))
                require(other and other[:2] == tokens[:2], "another order changes the status")
                if tokens[0] == "ok":
                    mine = split(tokens)
                    require([mine[k] for k in orders[i]] == split(other), "another order changes the answer")
                if i in ones:
                    against_one(case, tokens, ones[i])
            except (AssertionError, ValueError, OverflowError, ZeroDivisionError) as error:
                note(f"FAIL {error}"[:90], case, " ".join(tokens)[:400])
        if not args.ruckig:
            continue
        asked = [(i, axes) for i, (mode, axes) in enumerate(batch) if mode == "together" and axes]
        theirs, gone, _ = answers(args.ruckig, [ruckig_line(i, axes) for i, axes in asked], 20)
        for i, axes in asked:
            if str(i) in gone or str(i) not in theirs:
                note(f"Ruckig: {gone.get(str(i), 'no row')}", batch[i])
            elif str(i) in rows:
                kind, gap = compare(axes, rows[str(i)], theirs[str(i)])
                tally["Ruckig compared"] += 1
                tally[f"R {name}: {kind}"] += 1
                note(kind, batch[i], f"{gap:.3g} | {' '.join(rows[str(i)])[:200]} | {' '.join(theirs[str(i)])[:200]}")
    return tally, found, {name: list(entry) for name, entry in times.items()}


def run(args):
    until = time.time() + args.seconds
    tally, found, times = Counter(), {}, defaultdict(lambda: [0, 0, 0.0])
    with ProcessPoolExecutor(args.jobs) as pool:
        for t, f, s in pool.map(work, [(args, f"multi_axis/{args.seed}/{k}", until) for k in range(args.jobs)]):
            tally += t
            for name, rows in f.items():
                found[name] = sorted(found.get(name, []) + rows, key=lambda row: row[0])[:KEEP]
            for name, entry in s.items():
                times[name] = [x + y for x, y in zip(times[name], entry)]
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"multi_axis seed {args.seed}: {tally['cases']} cases, {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for _, case, detail in found.get(name, [])[:2]:
            print(f"             {case} -> {detail}"[:460])
    for name, (n, axes, spent) in sorted(times.items()):
        print(f"  {name:14} {1e6 * spent / n:9.1f} us a case, {1e6 * spent / axes:7.1f} us an axis")
    if args.out:
        with open(args.out, "w") as stream:
            json.dump({"seed": args.seed, "tally": tally, "found": found, "times": times}, stream, indent=1)
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Speed
# ---------------------------------------------------------------------------

def solver_us(binary, cases, floor=.02):
    """The solver's own time, in us a case: the best of five runs."""
    text = "".join(line(i, case) + "\n" for i, case in enumerate(cases))

    def once(repeat):
        out = subprocess.run([binary, "--time-solver", str(repeat)], input=text, text=True, capture_output=True,
                             check=True).stdout
        return float(out.split("seconds=")[1].split()[0])

    repeat = max(1, math.ceil(floor / max(once(1), 1e-7)))
    return 1e6 * min(once(repeat) for _ in range(5)) / repeat / len(cases)


def ruckig_us(harness, cases):
    """us a case of the harness, less a run that reads the same numbers and stops at a broken last one.

    The difference still holds Ruckig's set-up, one sample at the end and the printing, so it is an upper bound.
    """
    copies = max(1, 20000 // sum(len(axes) for _, axes in cases))
    lines = [ruckig_line(i, axes) for i, (_, axes) in enumerate(cases)] * copies
    broken = [text.rsplit(" ", 1)[0] + " x" for text in lines]

    def once(rows):
        start = time.perf_counter()
        subprocess.run([harness], input="\n".join(rows) + "\n", text=True, capture_output=True, check=True)
        return time.perf_counter() - start

    return 1e6 * (min(once(lines) for _ in range(7)) - min(once(broken) for _ in range(7))) / len(lines)


def speed(args):
    print("ordinary moves, us a case")
    print(f"{'axes':>5} {'together':>9} {'straight':>9} {'Ruckig':>8}")
    for n in (1, 2, 3, 6, 7, 14, 30, 64, 256, 1000):
        rng = random.Random(400 + n)
        cases = [("together", [(signed(rng, x[0]), *x[1:]) for x in (ordinary(rng) for _ in range(n))])
                 for _ in range(max(2, min(60, 600 // n)))]
        lines = [("straight", axes) for _, axes in cases]
        # Refusals are quick, so only the answered lines are timed.
        ok = answers(args.binary, [line(i, case) for i, case in enumerate(lines)], 120)[0]
        lines = [case for i, case in enumerate(lines) if ok[str(i)][0] == "ok"]
        theirs = f"{ruckig_us(args.ruckig, cases):8.2f}" if args.ruckig else ""
        straight = f"{solver_us(args.binary, lines):9.0f}" if lines else f"{'-':>9}"
        print(f"{n:5} {solver_us(args.binary, cases):9.0f} {straight} {theirs}", flush=True)
    print("seven axes by kind of input, us a case")
    for name in ("ordinary_axes", "equal", "ulps_slower", "regime", "corners", "ratios", "denormal", "cap_together",
                 "cap_line", "still"):
        row = f"{name:14}"
        for mode in multi.MODES:
            rng, cases = random.Random(7), []
            while len(cases) < 40:
                want, axes = GENERATORS[name](rng)
                axes = (axes * 7)[:7]
                if want in (None, mode) and answers(args.binary, [line(0, (mode, axes))], 60)[0]["0"][0] == "ok":
                    cases.append((mode, axes))
                elif want not in (None, mode):
                    break
            row += f" {mode} {solver_us(args.binary, cases):6.0f}" if cases else f" {mode}      -"
        print(row, flush=True)
    return 0


def slowest(args):
    """Climb from random cases of one or two axes to the slowest ones, in us an axis."""
    rng = random.Random(f"slowest/{args.seed}")
    until, best = time.time() + args.seconds, {}

    def cost(case):
        return solver_us(args.binary, [case], .002) / len(case[1])

    while time.time() < until:
        for mode in multi.MODES:
            pool = []
            for _ in range(30):
                axes = draw(rng.choice([f.__name__ for f in PLAIN]), rng)[1][:rng.choice((1, 2, 2))]
                pool.append((cost((mode, axes)), axes))
            spent, axes = max(pool)
            for _ in range(60):
                changed = list(axes)
                k = rng.randrange(len(axes))
                changed[k] = tuple(mutate(rng, axes[k]))
                if multi.valid_axis(changed[k]):
                    t = cost((mode, changed))
                    if t > spent * 1.02:
                        spent, axes = t, changed
            best.setdefault(mode, []).append((spent, axes))
    for mode, rows in best.items():
        for spent, axes in sorted(rows, reverse=True)[:5]:
            print(f"{mode:9} {cost((mode, axes)):8.0f} us an axis  {axes}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("run", "speed", "slowest"))
    parser.add_argument("binary")
    parser.add_argument("--position-jerk")
    parser.add_argument("--ruckig")
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--only")
    parser.add_argument("--out")
    args = parser.parse_args()
    return {"run": run, "speed": speed, "slowest": slowest}[args.what](args)


if __name__ == "__main__":
    sys.exit(main())
