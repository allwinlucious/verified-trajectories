"""Compare envelope.py with the exact enclosures of tests/pjgeneral_bounds.py.

    docker compose run --rm py python tools/pjgeneral_envelope/compare.py pj|edge|tick|adv [N] [SEED]
"""
import math, random, sys, io, contextlib
from decimal import Decimal as D, getcontext
from fractions import Fraction as Q
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
import envelope as env


def reference(args):
    import pjgeneral
    getcontext().prec = 50
    return pjgeneral.t_star(*args)


def enclosure(args):
    from pjgeneral_bounds import bounds
    return bounds(tuple(map(Q, args)))


def one(item):
    name, args, prec, want_ref = item
    env.cfg(prec)
    out = {"name": name, "args": args}
    try:
        stats = {}
        t = env.t_star(*args, stats=stats)
        naive = env.t_star(*args, split=False)
        out["t"] = t
        out["tangent"] = stats.get("tangent", 0)
        lo, hi = enclosure(args)
        T = Q(t)
        slack = max(hi / 10 ** 30, Q(1, 10 ** (prec // 3)))
        out["ok"] = lo - slack <= T <= hi + slack
        out["err"] = float(max(lo - T, T - hi, 0) / hi) if hi else float(abs(T))
        nv = Q(naive)
        out["naive_ok"] = lo - slack <= nv <= hi + slack
        if want_ref:
            ref = reference(args)
            out["ref_err"] = float(abs(ref - t) / ref) if ref else float(abs(t))
    except Exception as e:  # report, do not hide
        out["fail"] = repr(e)
    return out


def valid(c):
    d, u, b, w, f, v, a, j = map(Q, c)
    return (max(abs(u), abs(w)) <= v and max(abs(b), abs(f)) <= a
            and abs(u + b * abs(b) / (2 * j)) <= v and abs(w - f * abs(f) / (2 * j)) <= v
            and abs(d) <= 10000 and all(Q(1e-6) <= x <= 10 ** 6 for x in (v, a, j)))


def adversarial(n, seed):
    rng = random.Random(seed)
    made = 0
    while made < n:
        kind = made % 6
        v, a, j = rng.uniform(.2, 3), rng.uniform(.3, 4), rng.choice((1.0, rng.uniform(.3, 10)))
        u, w = rng.uniform(-v, v), rng.uniform(-v, v)
        b, f = rng.uniform(-a, a), rng.uniform(-a, a)
        d = rng.uniform(-3, 3)
        if kind == 1:            # same-sign accelerations, small speed change: gaps
            sg = rng.choice((-1, 1))
            b, f = sg * rng.uniform(a / 2, a), sg * rng.uniform(a / 2, a)
            w = max(-v, min(v, u + rng.uniform(-.1, .1)))
        elif kind == 2:          # speed saturation
            v = rng.uniform(.05, .5); u, w = rng.uniform(-v, v), rng.uniform(-v, v)
            d = rng.uniform(-20, 20)
        elif kind == 3:          # negative peaks, tiny distances
            u, w = -abs(u), -abs(w); d = rng.uniform(-.3, .3)
        elif kind == 4:          # ripple zone: negative switch near a quarter of A
            a = rng.uniform(.5, 2); j = 1.0; v = rng.uniform(2, 4)
            c = a * rng.uniform(.24, .28)
            r = -c * c + a * c / 2 + a * a * rng.uniform(-.002, .002)
            l = r - (a * a - c * c)
            f = rng.uniform(c, a); b = rng.uniform(-a, a * .5)
            u, w = l + b * b / 2, r + f * f / 2
        # Kind 5, like kind 4, aims the target at a point of the envelope below.
        c = [d, u, b, w, f, v, a, j]
        if not valid(c):
            continue
        if kind in (4, 5):
            env.cfg(60)
            p = env.P(*(D(x) for x in (0, c[1] * j, c[2], c[3] * j, c[4], c[5] * j, c[6])))
            wins = p.windows()
            s, e = wins[rng.randrange(len(wins))]
            crit = [t for t in p.critical() if t > s and (e is None or t < e)]
            if crit and rng.random() < .8:
                t = rng.choice(crit)
            else:
                t = s + D(rng.uniform(0, 4)) if e is None else s + (e - s) * D(rng.random())
            side = p if rng.random() < .5 else p.mirror()
            x = side.U(t)[0]
            if side is not p:
                x = -x
            x = float(x) / (j * j)
            for _ in range(rng.randrange(3)):
                x = math.nextafter(x, rng.choice((-1e9, 1e9)))
            if kind == 4:
                x += rng.choice((0, rng.uniform(-1e-4, 1e-4)))
            c[0] = x
            if not valid(c):
                continue
        made += 1
        yield f"adv{kind}_{made}", tuple(c), 120, False


def pj_cases(limit):
    import pjgeneral
    for i, (tag, row) in enumerate(pjgeneral.cases()):
        if i >= limit:
            break
        yield f"pg{i}_{tag}", tuple(float(x) for x in row), 90, i < 1500


def edge_cases():
    import position_jerk_general_optimality as o
    captured = []

    class Stop(Exception):
        pass

    def fake(cmd, input, text):
        captured.extend(input.splitlines())
        raise Stop

    o.subprocess.check_output = fake
    try:
        o.edges("x")
    except Stop:
        pass
    for line in captured:
        i, _, *row = line.split()
        yield f"edge{i}", tuple(float(x) for x in row), 3000, False


def tick_cases(limit):
    import position_jerk_general_optimality as o
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        o.ticks()
    for line in buf.getvalue().splitlines()[:limit]:
        i, _, *row = line.split()
        yield i, tuple(float(x) for x in row), 120, False


def main(which, n):
    sets = {"pj": lambda: pj_cases(n), "edge": edge_cases, "tick": lambda: tick_cases(n),
            "adv": lambda: adversarial(n, int(sys.argv[3]) if len(sys.argv) > 3 else 1)}
    items = list(sets[which]())
    with Pool() as pool:
        rows = pool.map(one, items, chunksize=4)
    fails = [r for r in rows if "fail" in r]
    bad = [r for r in rows if "fail" not in r and not r["ok"]]
    nbad = [r for r in rows if "fail" not in r and not r["naive_ok"]]
    print(which, len(rows), "cases;", len(bad), "mismatches;", len(fails), "errors;", len(nbad), "naive mismatches;",
          "tangent", sum(r.get("tangent", 0) > 0 for r in rows))
    good = [r for r in rows if "err" in r]
    if good:
        print("  worst rel outside enclosure", max(r["err"] for r in good))
    ref = [r["ref_err"] for r in rows if "ref_err" in r]
    if ref:
        print("  vs Decimal reference:", len(ref), "cases, worst rel", max(ref))
    for r in (bad + fails)[:6]:
        print("  BAD", r["name"], r["args"], r.get("t"), r.get("fail"))
        if "fail" not in r:
            lo, hi = enclosure(r["args"])
            print("      enclosure", float(lo), float(hi), "err", r["err"])
    for r in nbad[:3]:
        lo, hi = enclosure(r["args"])
        env.cfg(120)
        print("  naive-counterexample", r["name"], r["args"], "true", float(hi), "naive",
              float(env.t_star(*r["args"], split=False)))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 9)
