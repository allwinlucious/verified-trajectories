"""How close the stops of `brake` are to the least time and to rest, by exact replay of its answers.

    python tests/random/range_test.py corpus brake ci > cases.txt      (or wide, edges)
    brake < cases.txt > results.txt
    python tests/checks/stop_accuracy.py cases.txt results.txt [--expect]

The contract allows 8 units of 2^-52 T*, and an end off rest by a few units in the last place of the limits, so the
proof doesn't notice when `stop` becomes less accurate within that. --expect fails on random cases (ci, wide) if the
typical stop is no longer rounded to nearest, or on any stop past a limit: the jerk, acceleration and velocity limits
at every moment of the stop, phase times below zero, and both bounds on the duration.

With or without --expect, every case needs exactly one row, in order, and the refusal that the spec asks for or none.
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from decimal import localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import brake_closed_form_dec, brake_error, numbers, require, rows  # noqa: E402

MISS = 1e-8  # m/s and m/s^2


def replay(job):
    """(error of the duration in units of 2^-52 T*, distance from rest, whether every limit holds)"""
    (v0, a0, a_max, j, v_max), fields = job
    v, a, t = Q(v0), Q(a0), Q(0)
    a_top, j_top, v_top = Q(a_max), Q(j), Q(v_max)
    kept = True
    for d, jerk in zip(fields[:8:2], fields[1:8:2]):
        d, jerk = Q(d), Q(jerk)
        kept = kept and d >= 0 and abs(jerk) <= j_top
        # Inside a phase, the velocity is extreme where the acceleration crosses zero.
        if jerk != 0 and 0 < -a / jerk < d:
            kept = kept and abs(v - a * a / (2 * jerk)) <= v_top
        v += a * d + jerk * d * d / 2
        a += jerk * d
        t += d
        kept = kept and abs(a) <= a_top and abs(v) <= v_top
    kept = kept and t <= 7000 and t <= v_top / a_top + 2 * a_top / j_top
    with localcontext() as context:
        context.prec = 100
        least = Q(brake_closed_form_dec(v0, a0, a_max, j))
    # Next to rest, underflow rather than rounding decides the relative error.
    error = float(abs(t - least) / least * 2**52) if least > Q(1, 10**290) else None
    return error, float(max(abs(v), abs(a))), kept


def answers(cases, results):
    """The (state, fields) of every stop, once each case is known to have its row and the right status."""
    asked = [(words[0], tuple(map(float, words[2:]))) for _, words in rows(cases, skip_input_comments=True)]
    given = [words for _, words in rows(results)]
    require(len(asked) == len(given), f"{len(asked)} cases, but {len(given)} result rows")
    answered = []
    for (case, state), words in zip(asked, given):
        require(words[0] == case, f"expected the row of {case}, got {words[0]}")
        require(len(words) == 12, f"{case}: expected 12 columns, got {len(words)}")
        expected = brake_error(state) or "ok"
        require(words[1] == expected, f"{case}: expected {expected}, got {words[1]}")
        if expected == "ok":
            answered.append((state, numbers(words[2:])))
    require(bool(answered), "no stop to measure")
    return answered


def measure(cases, results):
    with ProcessPoolExecutor() as pool:
        found = list(pool.map(replay, answers(cases, results), chunksize=300))
    errors = sorted(e for e, _, _ in found if e is not None)
    require(bool(errors), "no stop long enough to measure")
    return {
        "stops": len(found),
        "median error": errors[len(errors) // 2],
        "99th percentile": errors[99 * len(errors) // 100],
        "largest error": errors[-1],
        "end misses": sum(miss > MISS for _, miss, _ in found),
        "worst end": max(miss for _, miss, _ in found),
        "past a limit": sum(not kept for _, _, kept in found),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases")
    parser.add_argument("results")
    parser.add_argument("--expect", action="store_true")
    args = parser.parse_args()
    try:
        found = measure(args.cases, args.results)
    except ValueError as error:
        sys.exit(str(error))
    print(", ".join(f"{name} {value:.4g}" for name, value in found.items()))
    bad = args.expect and (found["median error"] > 0.5 or found["99th percentile"] > 2 or found["past a limit"])
    if bad:
        sys.exit("less accurate than recorded in docs/performance.md, or past a limit")


if __name__ == "__main__":
    main()
