"""How often the library's check, as it is, takes the motions of the trial, written in the library's words: accept.py TRIAL.so COUNT SEED KIND JOINTS ...

Each is asked at the library's own time, so only the motions are judged. For one joint the row of the one direction is asked, for several the mix of both."""
import collections, ctypes, random, sys
sys.path[:0] = ["tests/checks", "trial/judge"]
argv, sys.argv = sys.argv, sys.argv[:1]
import check_fast as c
import check_fast_group as g
import known
from fractions import Fraction as F

WEIGHT = lambda m: m.share  # of the direction up
LITTLE = 3.552713678800501e-15  # of rattle/fast/src/group_answer.rt
NAMES = {1: "lasts", 2: "joins", 4: "lands", 8: "keeps"}
planner, trial = c.Planner("build/t/f_u4.so"), ctypes.CDLL(argv[1]).trial_plan
trial.restype = ctypes.c_double
trial.argtypes = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_void_p


def settled(row, all, whole, b, f):
    """The row with a hair of the time left for a hold, as the check wants it, and with lengths that add up to the time."""
    p, z, h, k, c = row
    least = .375 * LITTLE * whole
    plain = h <= 0 and k <= 0 and p >= 0 and z >= 0
    spare = lambda: float(all - 2 * F(p) - 2 * F(z) - F(h) - F(k) - F(c))
    if (c + spare() if c > 0 or plain else max(h, k) + spare()) >= least:
        if c > 0 or plain:
            c += spare()
        elif h >= k:
            h += spare()
        else:
            k += spare()
        return p, z, h, k, c
    c, first = 0., p - b >= z + f
    hold = float(all - 2 * F(p) - 2 * F(z) - F(k if first else h))
    by = max(.5 * (least - hold) + .0625 * LITTLE * whole, 0.)
    if first:
        p, h = p - by, 0.
        h = spare()
    else:
        z, k = z - by, 0.
        k = spare()
    return p, z, h, k, c


def words(x, m, side, time):
    phases = known.ramps(x, m, side, F(time))
    if phases is None:
        return None
    s, J, kind = -1 if side else 1, F(x[8]), int(m.kind[side])
    lengths = [length * J for length, _ in phases]
    b, f = s * x[2], s * x[5]
    p, z = F(b) + lengths[0], lengths[-1] - F(f)
    row = [float(y) for y in (p, z, lengths[1], lengths[-2], lengths[3] if kind & 4 else 0)]
    return settled(row, F(time) * J + b - f, float(F(time) * J) + abs(b) + abs(f), b, f)


def still(x, time):
    return g.Move(time, 0, 0, g.Row(0, 0, 0, 0, time * x[8]), g.Row(0, 0, 0, 0, 0), 2) if x[0] == x[3] and not (x[1] or x[2] or x[4] or x[5]) else None


def forms(x, m, time):
    """The motion in each form that the check knows: both directions and their mix, one direction, and one ramp."""
    rows = [words(x, m, side, time) for side in (0, 1)]
    if None in rows:
        return
    up, down = [g.Row(*row) for row in rows]
    b, f, cap = x[2], x[5], max(*m.A, *m.B)
    yield still(x, time) or g.Move(time, cap, WEIGHT(m), down, up, 0)
    yield g.Move(time, cap, WEIGHT(m) >= .5, down, up, 2)
    if b >= f:
        yield g.Move(time, cap, 1, g.Row(b, -f, 0, 0, 0), g.Row(b, -f, 0, 0, 0), 2)
    else:
        yield g.Move(time, cap, 0, g.Row(-b, f, 0, 0, 0), g.Row(-b, f, 0, 0, 0), 2)


def one(x, move):
    q, side = c.Motion(), int(move.mix < .5)
    row = move.low if side else move.high
    q.flip, q.words[8:13] = side, [row.p, row.z, row.h, row.k, row.c]
    whole = F(move.time) * F(x[8]) + (-1 if side else 1) * (F(x[2]) - F(x[5]))
    high = float(whole)
    return planner.library.fast_faults(ctypes.byref(g.joint(x)), ctypes.byref(q), ctypes.c_double(high), ctypes.c_double(float(whole - F(high))))


def verdict(asked, answers, out, time):
    """The clauses that the best form of each joint breaks. Of several joints each is asked alone, and that it could be there sooner does not count."""
    said = 0
    for i, (x, m) in enumerate(zip(asked, out)):
        codes = []
        for move in forms(x, m, time):
            if len(asked) == 1:
                codes.append(one(x, move))
            else:
                code = planner.judge((g.Joint * 1)(answers[i][0]), (g.Move * 1)(move), True)
                codes.append(code & ~(512 | 1) if code & 15 == 1 else code & ~512)  # alone it might be there sooner: that is no fault of its motion
            if codes[-1] == 0:
                break
        if not codes:
            return "no motion in this time"
        said |= min(codes, key=lambda k: bin(k).count("1"))
    return "taken" if said == 0 else "+".join(n for b, n in NAMES.items() if said & b) or str(said)


count, seed = int(argv[2]), argv[3]
for kind, n in zip(argv[4::2], map(int, argv[5::2])):
    rng, found = random.Random(f"{seed} {kind} {n}"), collections.Counter()
    for _ in range(count):
        asked, _ = c.restarted(planner, rng, True, n, "far" in kind) if kind.startswith("restarted") else c.around(rng, kind, True, n)
        code, answers = c.planned(planner, asked)
        if code:
            found["library: none"] += 1
            continue
        least = max(float(q.time) if n > 1 else float(c.lasts(q, c.steps(x, j, q))) for x, (j, q) in zip(asked, answers))
        out = (known.Answer * len(asked))()
        time = trial((known.Given * len(asked))(*[known.Given(*x, x[6], x[7]) for x in asked]), len(asked), least, 0, out)
        if any(m.t1 or m.t2 for m in out):
            found["way back"] += 1
        elif time > least * (1 + 2 ** -40):
            found["not in this time"] += 1
        else:
            found[verdict(asked, answers, out, time)] += 1
    print(f"{kind:32} {n}", " | ".join(f"{k} {v / count:.2%}" for k, v in found.most_common()), flush=True)
