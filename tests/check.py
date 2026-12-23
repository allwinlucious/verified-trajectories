"""Checks an implementation's results against spec/velocity-1dof.md, guarantee by guarantee.

    python tests/check.py CASES RESULTS [--ruckig] [--name NAME] [--report FILE] [--strict]

RESULTS has one line per case: `id status t a v_end`, where status is `ok`, `none`, `ErrorInvalidInput`
or `ErrorTrajectoryDuration`. Such a file is held to the spec's range, errors and bounds.
With --ruckig, RESULTS is the output of oracle/ruckig (status is Ruckig's result code), read as follows:
an error code means no profile; for `with_duration`, a duration other than t_f means "no profile of
exactly t_f", since Ruckig treats t_f as a minimum and returns a longer profile instead.
Ruckig has its own range and precision, so this comparison skips durations above the spec's cap and
keeps a fixed 1e-8 velocity and 1e-12 acceleration tolerance.

Real-number quantities (the optimal time, feasibility) are computed exactly with fractions.
Float quantities (`v0 + a·t`) are computed in binary64, as the spec says.
"""
import argparse
import math
import sys
from collections import defaultdict
from fractions import Fraction as Q

L_LO, L_HI, T_LO, T_HI = 1e-6, 1e9, 1e-9, 7e3  # limits are below L_HI, durations at most T_HI
A_TOL = 2.0 ** -50
RUCKIG_V_TOL, RUCKIG_A_TOL = 1e-8, 1e-12
ULP = 2.0 ** -52
ETA = Q(1, 2 ** 1074)  # spec item 7: the smallest positive f64, for underflow
OPT_ULPS = 2  # spec item 7: ε = 2⁻⁵¹


ERRORS = ("ErrorInvalidInput", "ErrorTrajectoryDuration")


def v_tol(v0, vf):
    return max(1e-8, 8 * 2.0 ** -53 * max(abs(v0), abs(vf)))


def expected_error(kind, v0, vf, a_max, a_min, t_f):
    """The error the spec requires for these inputs, or None."""
    fixed = kind == "with_duration"
    if not (all(map(math.isfinite, (v0, vf, a_max, a_min))) and L_LO <= a_max < L_HI and -L_HI < a_min <= -L_LO):
        return "ErrorInvalidInput"
    if fixed and not (math.isfinite(t_f) and t_f >= T_LO):
        return "ErrorInvalidInput"
    if fixed and t_f > T_HI or t_star(v0, vf, a_max, a_min) > Q(T_HI):
        return "ErrorTrajectoryDuration"
    return None


def read_cases(path):
    cases = {}
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        i, kind, *xs = line.split()
        cases[i] = (kind, *map(float, xs))
    return cases


def read_results(path, cases, ruckig):
    out = {}
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        i, status, t, a, v_end = line.split()
        if not ruckig and status not in ("ok", "none", *ERRORS):
            raise ValueError(f"unknown status {status!r} for case {i}")
        t, a, v_end = float(t), float(a), float(v_end)
        if ruckig:
            ok = int(status) >= 0
            kind, *_, t_f = cases[i]
            if ok and kind == "with_duration" and abs(t - t_f) > 1e-12 * t_f:
                ok = False  # Ruckig stretched the profile beyond t_f
            out[i] = (ok, t, a, v_end, int(status))
        else:
            out[i] = (status == "ok", t, a, v_end, None, status)
    return out


def t_star(v0, vf, a_max, a_min):
    d = Q(vf) - Q(v0)
    return d / Q(a_max) if d >= 0 else d / Q(a_min)


class Report:
    def __init__(self):
        self.checked = defaultdict(int)
        self.failed = defaultdict(list)
        self.notes = defaultdict(list)

    def check(self, item, ok, case_id, detail):
        self.checked[item] += 1
        if not ok:
            self.failed[item].append((case_id, detail))

    def note(self, item, case_id, detail):
        self.notes[item].append((case_id, detail))


def check(cases, results):
    r = Report()
    worst_opt = (0.0, None)
    # A matching fastest case can come later and its time can round below T*.
    fastest_t = {case[1:5]: results[i][1] for i, case in cases.items()
                 if case[0] == "fastest" and i in results and results[i][0]}
    for i, (kind, v0, vf, a_max, a_min, t_f) in cases.items():
        if i not in results:
            r.check("missing result", False, i, "")
            continue
        ok, t, a, v_end, code, *status = results[i]
        status = status[0] if status else None
        if code is None:
            want = expected_error(kind, v0, vf, a_max, a_min, t_f)
            if want is not None or status in ERRORS:
                got = status or ("ok" if ok else "none")
                r.check("errors: rejects exactly what the spec rejects", got == want, i,
                        f"expected {want or 'no error'}, got {got}")
                continue
            tol, a_tol = v_tol(v0, vf), A_TOL
        else:
            if max(float(t_star(v0, vf, a_max, a_min)), t_f) > T_HI:
                r.note("Outside the accepted range (a duration above 7e3 s); not compared", i, "")
                continue
            tol, a_tol = RUCKIG_V_TOL, RUCKIG_A_TOL
        reach = abs(v0 + a * t - vf)
        if kind == "fastest":
            ts = t_star(v0, vf, a_max, a_min)
            r.check("fastest 1: returns a profile", ok, i, f"code={code} T*={float(ts):.6g}")
            if not ok:
                continue
            within = a_min <= a <= a_max or t == 0
            r.check("fastest 2: a_min ≤ a ≤ a_max", within, i, f"a={a!r}")
            r.check("fastest 3: 0 ≤ t ≤ T_HI", 0 <= t <= T_HI, i, f"t={t!r}")
            r.check("fastest 4: |v0 + a·t − vf| < V_TOL", reach < tol, i, f"error={reach:.3g}")
            right_way = (vf > v0 and a > 0) or (vf < v0 and a < 0) or (vf == v0 and t == 0)
            if code is not None and not right_way and t == 0 and abs(vf - v0) < tol:
                r.note("Ruckig returns an empty profile when |vf − v0| is below its precision", i,
                       f"vf − v0 = {vf - v0:.3g}")
                continue
            r.check("fastest 5: moves the right way", right_way, i, f"a={a!r} t={t!r}")
            if ts > 0:
                # Spec item 7: |t − T*| ≤ ε·T* + η, with η = 2⁻¹⁰⁷⁴ for underflow.
                rel = max(abs(Q(t) - ts) - ETA, 0) / ts
                ulps = float(rel) / ULP
                if ulps > worst_opt[0]:
                    worst_opt = (ulps, i)
                r.check(f"fastest 7: |t − T*| ≤ {OPT_ULPS} ulp · T* + η", rel <= OPT_ULPS * ULP, i, f"{ulps:.2f} ulp")
            else:
                r.check(f"fastest 7: |t − T*| ≤ {OPT_ULPS} ulp · T* + η", t == 0, i, f"t={t!r} T*=0")
        else:
            need = (Q(vf) - Q(v0)) / Q(t_f)  # the exact real acceleration, from the inputs' exact values
            lo = Q(a_min) - Q(a_tol) * abs(Q(a_min))  # the limits widened by the relative A_TOL (guarantee 3)
            hi = Q(a_max) + Q(a_tol) * abs(Q(a_max))
            feasible = Q(a_min) <= need <= Q(a_max)  # guarantee 5: then it must succeed
            infeasible = need < lo or need > hi  # then no answer can meet guarantees 3 and 4
            if feasible:
                r.check("with_duration 5: succeeds when a profile exists", ok, i, f"code={code} need a={float(need):.6g}")
            elif infeasible:
                if ok:
                    r.check("with_duration 5: fails when no profile exists", False, i, f"a={a!r}")
                elif code is not None and code >= 0:
                    r.note("Ruckig returns a longer profile when t_f is too short (t_f is a minimum)", i,
                           f"t_f={t_f:.6g} returned t={t:.6g}")
                else:
                    r.check("with_duration 5: fails when no profile exists", True, i, "")
            if ok:
                r.check("with_duration 2: t = t_f", t == t_f or code is not None and abs(t - t_f) <= 1e-12 * t_f,
                        i, f"t={t!r} t_f={t_f!r}")
                r.check("with_duration 3: limits within A_TOL (relative)", lo <= Q(a) <= hi, i, f"a={a!r}")
                reach_f = abs(v0 + a * t_f - vf)
                r.check("with_duration 4: |v0 + a·t_f − vf| < V_TOL", reach_f < tol, i, f"error={reach_f:.3g}")
            fastest = fastest_t.get((v0, vf, a_max, a_min))
            if fastest is None:
                fastest = float(t_star(v0, vf, a_max, a_min))
            if t_f >= fastest:
                r.check("with_duration 6: succeeds when t_f ≥ fastest", ok, i, f"code={code}")
    return r, worst_opt


def markdown(name, r, worst_opt, n_cases):
    lines = [f"# {name} against spec/velocity-1dof.md", "", f"{n_cases} cases.", "",
             "| Guarantee | Checked | Failed |", "|---|---:|---:|"]
    for item in sorted(r.checked):
        lines.append(f"| {item} | {r.checked[item]} | {len(r.failed[item])} |")
    lines += ["", f"Worst distance from the exact optimal time: {worst_opt[0]:.2f} ulp (case {worst_opt[1]}).", ""]
    for item, fails in sorted(r.failed.items()):
        if fails:
            lines.append(f"## Failed: {item} ({len(fails)})\n")
            lines += [f"- `{i}` {d}" for i, d in fails[:8]] + [""]
    for item, notes in sorted(r.notes.items()):
        lines.append(f"## Known difference: {item} ({len(notes)})\n")
        lines += [f"- `{i}` {d}" for i, d in notes[:5]] + [""]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cases")
    p.add_argument("results")
    p.add_argument("--ruckig", action="store_true", help="RESULTS is oracle/ruckig output")
    p.add_argument("--name", default="Implementation")
    p.add_argument("--report", help="write the markdown report here")
    p.add_argument("--strict", action="store_true", help="exit 1 if any guarantee fails")
    args = p.parse_args()
    cases = read_cases(args.cases)
    r, worst = check(cases, read_results(args.results, cases, args.ruckig))
    text = markdown(args.name, r, worst, len(cases))
    if args.report:
        open(args.report, "w").write(text + "\n")
    print(text)
    failed = sum(len(f) for f in r.failed.values())
    sys.exit(1 if args.strict and failed else 0)


if __name__ == "__main__":
    main()
