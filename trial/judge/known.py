"""The trial beside the fast planner of the library, both followed in fractions by the functions of tests/checks/check_fast.py.

    python3 trial/judge/known.py PLANNER TRIAL COUNT SEED [KIND JOINTS]...

KIND: a kind of check_fast.py, whose requests are drawn around a motion that is known, or a file of requests."""
import collections
import ctypes
import os
import random
import re
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "tests" / "checks"))
import check_fast as c


class Given(ctypes.Structure):
    _fields_ = [(x, ctypes.c_double) for x in "p0 v0 a0 pf vf af V A J low down".split()]


class Answer(ctypes.Structure):
    _fields_ = [("t1", ctypes.c_double), ("t2", ctypes.c_double), ("pos", ctypes.c_double), ("v", ctypes.c_double), ("a", ctypes.c_double),
                ("p", ctypes.c_double * 2), ("z", ctypes.c_double * 2), ("w", ctypes.c_double * 2), ("share", ctypes.c_double), ("form", ctypes.c_double),
                *[(name, ctypes.c_double * 2) for name in "x y h k kind A B".split()]]


def phases(x, m, side, time):
    """The furthest motion in a direction from its two peaks, as the trial means it, or None if a phase is negative by more than a rounding."""
    s = -1 if side else 1
    _, u, b, _, w, f, V, A, J = map(F, x)
    u, b, w, f = s * u, s * b, s * w, s * f
    p, z = max(F(m.p[side]), b), max(F(m.z[side]), -f)
    hold = time - (2 * p + 2 * z - b + f) / J
    gain = w - u - (p * p - z * z + (f * f - b * b) / 2) / J
    if m.w[side] >= x[6] * (1 - 1e-15) and p >= 0 and z >= 0:
        h = (V - u - (p * p - b * b / 2) / J) / p if p >= A else F(0)
        k = (V - w - (z * z - f * f / 2) / J) / z if z >= A else F(0)
    elif p < A and z < A:
        h = k = F(0)
    else:
        h = F(0) if p < A else hold if z < A else (hold * A + gain) / (2 * A)
        k = F(0) if z < A else hold - h
    cruise = hold - h - k if m.w[side] >= x[6] * (1 - 1e-15) and p >= 0 and z >= 0 else F(0)
    row = [((p - b) / J, s * J), (h, F(0)), (p / J, -s * J), (cruise, F(0)), (z / J, -s * J), (k, F(0)), ((z + f) / J, s * J)]
    if p < 0 or z < 0:
        row[2:5] = [((p + z) / J, -s * J)]
    if min(length for length, _ in row) < -time / 2 ** 40:
        return None
    return [(max(length, F(0)), rate) for length, rate in row]


def ramps(x, m, side, time):
    """The same where the ramps themselves are written: the shorter one tells the other if nothing is held, and the time tells one hold."""
    s = -1 if side else 1
    b, f, J = s * F(x[2]), s * F(x[5]), F(x[8])
    kind, first, last, h, k, cruise = int(m.kind[side]), F(m.x[side]), F(m.y[side]), F(m.h[side]), F(m.k[side]), F(0)
    if kind & 1:
        first = F(m.A[side]) - b
    if kind & 2:
        last = F(m.B[side]) + f
    if not kind:
        whole = (time * J + f - b) / 2
        first, last = (first, whole - first) if first <= last else (whole - last, last)
    hold = time - (2 * first + 2 * last + b - f) / J
    if kind & 4:
        h, k = h if kind & 1 else F(0), k if kind & 2 else F(0)
        cruise = hold - h - k
    else:
        h, k = {0: (F(0), F(0)), 1: (hold, F(0)), 2: (F(0), hold), 3: (h, hold - h) if h <= k else (hold - k, k)}[kind]
    p, z = b + first, last - f
    row = [(first / J, s * J), (h, F(0)), *([(p / J, -s * J), (cruise, F(0)), (z / J, -s * J)] if kind & 4 else [((p + z) / J, -s * J)]), (k, F(0)), (last / J, s * J)]
    if min(length for length, _ in row) < -time / 2 ** 40:
        return None
    return [(max(length, F(0)), rate) for length, rate in row]


POSITIONS = os.environ.get("ROW") == "positions"


def misses(x, m, time, group):
    """By how many times its rows the joint misses the target, and None if it is no motion within the limits."""
    if m.t1 or m.t2:
        return None
    ways = [(ramps if m.form else phases)(x, m, side, time) for side in (0, 1)]
    share = F(m.share)
    if share == 1:
        ways[1] = ways[0]
    if share == 0:
        ways[0] = ways[1]
    if None in ways:
        return None
    (way, speed, _), fastest, hardest, _ = c.follow(x, c.blend(ways[1], ways[0], share) if 0 < share < 1 else ways[0])
    if fastest > F(x[6]) * (1 + F(1, 2 ** 40)) or hardest > F(x[7]) * (1 + F(1, 2 ** 40)):
        return None
    given = list(map(F, x))
    _, u, b, _, w, f, v, a, j = given
    miss = abs(way - given[3] + given[0]), abs(speed - w)
    if group:
        rows = c.row_of_group(u, b, w, f, v, a, j, given[3] - given[0], time)
    else:
        peak = max((F(q) ** 2 / j for q in (*m.p, *m.z)), default=F(0))
        size = min(v, c.own(u, b, w, f, j) + 2 * peak)
        rows = size / 2 ** 43, min(size * time + 2 ** 43 * c.rounded(x), v * time) / 2 ** 43
    if POSITIONS:  # the row with the rounding of the positions added
        rows = rows[0], rows[1] + c.rounded(x)
    return max((m_ / r if r else F(0 if not m_ else 10 ** 30)) for m_, r in zip(reversed(miss), rows)), float(miss[0])


def requests(path, joints):
    """The requests of a file: nine numbers a joint, or the words of fast_group_wrong.txt."""
    number = lambda w: float.fromhex(w) if "0x" in w else float(w)
    for line in Path(path).read_text().splitlines():
        if line.startswith("#"):
            continue
        if "request" in line:
            found = [tuple(map(number, part.split()[1:10])) for part in line.split("|") if part.strip().startswith("request")]
        else:
            found = [tuple(map(number, re.findall(r"-?0x[0-9a-f.]+p[+-]\d+", line)[-9:]))]
        if found and all(len(x) == 9 and x[8] < c.INF for x in found) and (len(found) > 1) == (joints > 1):
            yield found


def main():
    planner, trial, count, seed = c.Planner(sys.argv[1]), ctypes.CDLL(sys.argv[2]).trial_plan, int(sys.argv[3]), sys.argv[4]
    trial.restype = ctypes.c_double
    trial.argtypes = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_void_p
    for kind, n in zip(sys.argv[5::2], map(int, sys.argv[6::2])):
        rng, found, worst = random.Random(f"{seed} {kind} {n}"), collections.Counter(), {}
        source = requests(kind, n) if "/" in kind else None
        for i in range(count):
            known = None
            if source:
                asked = next(source, None)
                if asked is None:
                    break
            elif kind.startswith("restarted"):
                asked, known = c.restarted(planner, rng, True, n, "far" in kind)
            else:
                asked, known = c.around(rng, kind, True, n)
            n = len(asked)
            found["asked"] += 1
            code, answers = c.planned(planner, asked)
            least = None if code else max(c.lasts(r, c.steps(x, q, r)) for x, (q, r) in zip(asked, answers))
            found["library: none"] += code != 0
            joints, out = (Given * n)(*[Given(*x, x[6], x[7]) for x in asked]), (Answer * n)()
            time = trial(joints, n, 0, 0, out)

            def note(what, size):
                found[what] += 1
                if size > worst.get(what, (-1,))[0]:
                    worst[what] = size, asked, time

            if not time >= 0:
                note("trial: none", 0)
                continue
            time = F(time)
            if known and time > c.allowed(known):
                note("longer than the known motion", float(time - known))
            if known and least and least > c.allowed(known):
                note("LIBRARY longer than the known motion", float(least - known))
            if least and time > c.allowed(least):
                note("longer than the library", float(time - least))
            if least and least > c.allowed(time):
                note("shorter than the library", float(least - time))
            parts = [misses(x, m, time, n > 1) for x, m in zip(asked, out)]
            if None in parts:
                note("no motion, or back into the limits", 0)
            elif max(p[0] for p in parts) > 1:
                note("END misses the row", float(max(p[0] for p in parts)))
        print(f"{Path(kind).name:24} {n if not source else ''}", " | ".join(f"{k} {v}" + (f" ({worst[k][0]:.2g})" if k in worst and worst[k][0] else "") for k, v in sorted(found.items()) if v), flush=True)
        for k, (size, asked, time) in worst.items():
            if "longer than the known" in k or "END" in k or "none" in k:
                print("   #", k, f"{size:.3g}", float(time), [tuple(y.hex() for y in x) for x in asked[:2]] if len(asked) < 3 else "group", file=sys.stderr)


if __name__ == "__main__":
    main()
