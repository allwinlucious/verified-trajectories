"""How close the stops of `brake` are to the least time and to rest, by exact replay of its answers.

    python tests/range_test.py corpus brake ci > cases.txt      (or wide, edges)
    brake < cases.txt > results.txt
    python tests/stop_accuracy.py cases.txt results.txt [--expect]

The contract allows 8 units of 2^-52 T*, and an end off rest by a few units in the last place of the limits, so the
proof doesn't notice when `stop` becomes less accurate within that. --expect fails on random cases (ci, wide) if the
typical stop is no longer rounded to nearest, or on any stop past a limit.
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from decimal import localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import brake_closed_form_dec  # noqa: E402

MISS = 1e-8  # m/s and m/s^2


def replay(job):
    """(error of the duration in units of 2^-52 T*, distance from rest, whether every limit holds)"""
    (v0, a0, a_max, j, v_max), fields = job
    v, a, t = Q(v0), Q(a0), Q(0)
    kept = True
    for d, jerk in zip(fields[:8:2], fields[1:8:2]):
        d, jerk = Q(d), Q(jerk)
        v += a * d + jerk * d * d / 2
        a += jerk * d
        t += d
        kept = kept and abs(a) <= Q(a_max) and abs(v) <= Q(v_max)
    kept = kept and t <= 7000 and t <= Q(v_max) / Q(a_max) + 2 * Q(a_max) / Q(j)
    with localcontext() as context:
        context.prec = 100
        least = Q(brake_closed_form_dec(v0, a0, a_max, j))
    # Next to rest, underflow rather than rounding decides the relative error.
    error = float(abs(t - least) / least * 2**52) if least > Q(1, 10**290) else None
    return error, float(max(abs(v), abs(a))), kept


def measure(cases, results):
    states = {}
    for line in open(cases):
        words = line.split()
        if words and not words[0].startswith("#"):
            states[words[0]] = [float(x) for x in words[2:]]
    answered = []
    for line in open(results):
        words = line.split()
        if words[1] == "ok":
            answered.append((states[words[0]], [float(x) for x in words[2:]]))
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(replay, answered, chunksize=300))
    errors = sorted(e for e, _, _ in rows if e is not None)
    return {
        "stops": len(rows),
        "median error": errors[len(errors) // 2],
        "99th percentile": errors[99 * len(errors) // 100],
        "largest error": errors[-1],
        "end misses": sum(miss > MISS for _, miss, _ in rows),
        "worst end": max(miss for _, miss, _ in rows),
        "past a limit": sum(not kept for _, _, kept in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases")
    parser.add_argument("results")
    parser.add_argument("--expect", action="store_true")
    args = parser.parse_args()
    found = measure(args.cases, args.results)
    print(", ".join(f"{name} {value:.4g}" for name, value in found.items()))
    bad = args.expect and (found["median error"] > 0.5 or found["99th percentile"] > 2 or found["past a limit"])
    if bad:
        sys.exit("less accurate than recorded in docs/ruckig-comparison.md, or past a limit")


if __name__ == "__main__":
    main()
