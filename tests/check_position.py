"""Checks rest-to-rest results against spec/position-1dof.md.

    python tests/check_position.py CASES RESULTS [--name NAME] [--report FILE] [--strict]

RESULTS: `id result duration v_peak p_end` (oracle/ruckig output; result < 0 is an error).
The exact T* is computed with 50-digit decimals, since the triangle case has a square root.
"""
import argparse
import sys
from decimal import Decimal, getcontext

getcontext().prec = 50
P_TOL, ULP, OPT_ULPS, RUCKIG_RANGE = 1e-8, 2.0 ** -52, 4, 7e3


def t_star(D, v_max, a_max):
    D, v, a = Decimal(D), Decimal(v_max), Decimal(a_max)
    return 2 * (D / a).sqrt() if D <= v * v / a else D / v + v / a


def main():
    p = argparse.ArgumentParser(description=__doc__)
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
        i, _, D, v_max, a_max, *_ = line.split()
        cases[i] = (float(D), float(v_max), float(a_max))
    checks = {k: [0, []] for k in ("returns a profile", "covers D within P_TOL", "peak velocity ≤ v_max",
                                    f"|T − T*| ≤ {OPT_ULPS} ulp · T*")}
    worst, skipped = (0.0, None), 0

    def check(name, ok, i, detail):
        checks[name][0] += 1
        if not ok:
            checks[name][1].append((i, detail))

    for line in open(args.results):
        i, result, t, v_peak, p_end = line.split()
        D, v_max, a_max = cases[i]
        ts = t_star(D, v_max, a_max)
        if ts > Decimal(RUCKIG_RANGE):
            skipped += 1
            continue
        t, v_peak, p_end = float(t), float(v_peak), float(p_end)
        check("returns a profile", int(result) >= 0, i, f"code={result}")
        if int(result) < 0:
            continue
        check("covers D within P_TOL", abs(p_end - D) < P_TOL, i, f"error={abs(p_end - D):.3g}")
        check("peak velocity ≤ v_max", v_peak <= v_max * (1 + 4 * ULP), i, f"v={v_peak!r}")
        if ts > 0:
            ulps = float(abs(Decimal(t) - ts) / ts) / ULP
            worst = max(worst, (ulps, i))
            check(f"|T − T*| ≤ {OPT_ULPS} ulp · T*", ulps <= OPT_ULPS, i, f"{ulps:.2f} ulp")
    lines = [f"# {args.name} against spec/position-1dof.md", "", f"{len(cases)} cases, {skipped} outside "
             "Ruckig's documented range (a duration above 7e3 s), not compared.", "",
             "| Guarantee | Checked | Failed |", "|---|---:|---:|"]
    lines += [f"| {k} | {n} | {len(f)} |" for k, (n, f) in checks.items()]
    lines += ["", f"Worst distance from the exact optimal time: {worst[0]:.2f} ulp (case {worst[1]}).", ""]
    for k, (_, f) in checks.items():
        if f:
            lines += [f"## Failed: {k} ({len(f)})", ""] + [f"- `{i}` {d}" for i, d in f[:8]] + [""]
    text = "\n".join(lines)
    if args.report:
        open(args.report, "w").write(text + "\n")
    print(text)
    sys.exit(1 if args.strict and any(f for _, f in checks.values()) else 0)


if __name__ == "__main__":
    main()
