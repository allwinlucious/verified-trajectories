"""Checks durations against the Lean-proved T* of spec/position-1dof.md or spec/jerk-velocity-1dof.md.

    python tests/check_duration.py {position,jerk} CASES RESULTS [--name NAME] [--report FILE] [--strict]

RESULTS: `id result duration peak end` (oracle/ruckig output; result < 0 is an error), where for position
`peak` is the velocity at mid-motion and `end` the final position; for jerk, the acceleration at mid-motion
and the final velocity. The exact T* is computed with 50-digit decimals (the triangle case has a root).
"""
import argparse
import sys
from decimal import Decimal, getcontext

getcontext().prec = 50
P_TOL, ULP, OPT_ULPS, RUCKIG_RANGE = 1e-8, 2.0 ** -52, 4, 7e3
LIMIT_TOL = 1e-12  # Ruckig's README: limits hold "within a numerical error of 1e-12"


def t_star(D, v_max, a_max):
    D, v, a = Decimal(D), Decimal(v_max), Decimal(a_max)
    return 2 * (D / a).sqrt() if D <= v * v / a else D / v + v / a


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("problem", choices=["position", "jerk"])
    p.add_argument("cases")
    p.add_argument("results")
    p.add_argument("--name", default="Implementation")
    p.add_argument("--report")
    p.add_argument("--strict", action="store_true")
    args = p.parse_args()
    cases = {}
    for line in open(args.cases):
        if line.startswith("#") or not line.strip():
            continue
        i, _, x1, x2, x3, x4, _ = line.split()
        if args.problem == "position":  # D, v_max, a_max: amount, limit 1, limit 2, target
            cases[i] = (float(x1), float(x2), float(x3), float(x1))
        else:  # v0, vf, a_max, j_max
            cases[i] = (abs(float(x2) - float(x1)), float(x3), float(x4), float(x2))
    reach, peak = (("covers D within 1e-8", "peak velocity ≤ v_max") if args.problem == "position"
                   else ("reaches vf within 1e-8", "peak |acceleration| ≤ a_max"))
    checks = {k: [0, []] for k in ("returns a profile", reach, peak,
                                    f"|T − T*| ≤ {OPT_ULPS} ulp · T*")}
    worst, skipped, notes = (0.0, None), 0, []

    def check(name, ok, i, detail):
        checks[name][0] += 1
        if not ok:
            checks[name][1].append((i, detail))

    for line in open(args.results):
        i, result, t, v_peak, p_end = line.split()
        D, v_max, a_max, target = cases[i]
        ts = t_star(D, v_max, a_max)
        if ts > Decimal(RUCKIG_RANGE):
            skipped += 1
            continue
        t, v_peak, p_end = float(t), float(v_peak), float(p_end)
        check("returns a profile", int(result) >= 0, i, f"code={result}")
        if int(result) < 0:
            continue
        check(reach, abs(p_end - target) < P_TOL, i, f"error={abs(p_end - target):.3g}")
        over = abs(v_peak) - v_max
        if 4 * ULP * v_max < over <= LIMIT_TOL:
            notes.append((i, f"peak={v_peak!r}, over the limit by {over:.3g}"))
            over = 0.0
        check(peak, over <= 4 * ULP * v_max, i, f"peak={v_peak!r}")
        if ts > 0:
            ulps = float(abs(Decimal(t) - ts) / ts) / ULP
            worst = max(worst, (ulps, i))
            check(f"|T − T*| ≤ {OPT_ULPS} ulp · T*", ulps <= OPT_ULPS, i, f"{ulps:.2f} ulp")
    spec = "position-1dof.md" if args.problem == "position" else "jerk-velocity-1dof.md"
    lines = [f"# {args.name} against spec/{spec}", "", f"{len(cases)} cases, {skipped} outside "
             "Ruckig's documented range (a duration above 7e3 s), not compared.", "",
             "| Guarantee | Checked | Failed |", "|---|---:|---:|"]
    lines += [f"| {k} | {n} | {len(f)} |" for k, (n, f) in checks.items()]
    lines += ["", f"Worst distance from the exact optimal time: {worst[0]:.2f} ulp (case {worst[1]}).", ""]
    for k, (_, f) in checks.items():
        if f:
            lines += [f"## Failed: {k} ({len(f)})", ""] + [f"- `{i}` {d}" for i, d in f[:8]] + [""]
    if notes:
        lines += [f"## Known difference: over the limit, within Ruckig's documented 1e-12 ({len(notes)})", ""]
        lines += [f"- `{i}` {d}" for i, d in notes[:8]] + [""]
    text = "\n".join(lines)
    if args.report:
        open(args.report, "w").write(text + "\n")
    print(text)
    sys.exit(1 if args.strict and any(f for _, f in checks.values()) else 0)


if __name__ == "__main__":
    main()
