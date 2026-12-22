"""Bulk randomised property tests for the many-axis modes reference checker."""

import math
import random
import unittest
from fractions import Fraction

import modes as m


INF = float("inf")


def tight_mid(T):
    lo, hi = m._tight_interval(T, m.REL_TOL / 16)
    return (lo + hi) / 2


def status(case):
    try:
        e = m.expected(case)
    except Exception as ex:  # a crash is a test failure, not a skip
        return ("exc", type(ex).__name__, str(ex))
    if isinstance(e, m.ExpectedError):
        return ("err", e.code)
    if isinstance(e, m.ExpectedUnjudged):
        return ("unj", e.reason)
    return ("ok", e)


def logu(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def gen_axis(rng, fam=None):
    if fam is None:
        fam = rng.choice(["rest_pos", "moving_pos", "tiny_j",
                          "general_pj", "pstate", "vstate", "vaccel"])
    lim = rng.choice([1e-3, 1.0, 1e3, 1e7, 1e8])

    def limval():
        return logu(rng, max(1e-6, lim * 1e-3), min(9e8, lim * 1e3))

    if fam == "rest_pos":
        V, A, J = limval(), limval(), rng.choice([INF, limval()])
        D = rng.choice((-1, 1)) * 10 ** rng.uniform(-28, 2)
        return dict(D=D, v0=0, a0=0, vf=0, af=0, V=V, A=A, J=J)
    if fam == "moving_pos":
        V, A, J = limval(), limval(), rng.choice([INF, limval()])
        v = rng.uniform(-V, V)
        D = rng.choice((-1, 1)) * 10 ** rng.uniform(-28, 2)
        return dict(D=D, v0=v, vf=v, a0=0, af=0, V=V, A=A, J=J)
    if fam == "tiny_j":
        V, A = limval(), limval()
        D = rng.choice((-1, 1)) * 10 ** rng.uniform(-30, -1)
        v = rng.choice((-1, 1)) * V * 10 ** rng.uniform(-3, 0)
        return dict(D=D, v0=v, vf=v, a0=0, af=0, V=V, A=A, J=INF)
    if fam == "general_pj":
        V, A, J = limval(), limval(), limval()

        def state():
            u = rng.uniform(-V, V)
            return (u, rng.uniform(
                -min(A, math.sqrt(2 * J * (V + u))),
                min(A, math.sqrt(2 * J * (V - u)))))

        v0, a0 = state()
        vf, back = state()
        D = rng.choice((-1, 1)) * 10 ** rng.uniform(-10, 2)
        return dict(D=D, v0=v0, a0=a0, vf=vf, af=-back, V=V, A=A, J=J)
    if fam == "pstate":
        V, A = limval(), limval()
        v0, vf = rng.uniform(-V, V), rng.uniform(-V, V)
        D = rng.choice((-1, 1)) * 10 ** rng.uniform(-15, 5)
        return dict(D=D, v0=v0, vf=vf, V=V, A=A, J=INF)
    if fam == "vstate":
        A, J = limval(), limval()
        scale = A * min(50.0, math.sqrt(A / J) + 1)
        v0, vf = rng.uniform(-scale, scale), rng.uniform(-scale, scale)
        return dict(D=0, v0=v0, a0=rng.uniform(-A, A),
                    vf=vf, af=rng.uniform(-A, A), V=1, A=A, J=J,
                    control="velocity")
    if fam == "vaccel":
        A = limval()
        scale = A * 20
        v0, vf = rng.uniform(-scale, scale), rng.uniform(-scale, scale)
        return dict(D=0, v0=v0, a0=0, vf=vf, af=0, V=1, A=A, J=INF,
                    control="velocity")
    raise AssertionError(fam)


def control_of(fam):
    return "velocity" if fam in ("vstate", "vaccel") else "position"


class ManyAxisProperties(unittest.TestCase):
    def test_duplicating_an_axis_does_not_change_duration(self):
        rng = random.Random(11)
        checked = 0
        for _ in range(160):
            fam = rng.choice(["rest_pos", "moving_pos", "tiny_j",
                              "general_pj", "pstate", "vstate", "vaccel"])
            ax = m.sp(**gen_axis(rng, fam))
            ctrl = control_of(fam)
            one = m.make_case("one", [ax], ctrl, "Time")
            two = m.make_case("two", [ax, ax], ctrl, "Time")
            s1, s2 = status(one), status(two)
            self.assertNotEqual(s1[0], "unj", (fam, s1, ax.fields))
            self.assertNotEqual(s2[0], "unj", (fam, s2, ax.fields))
            self.assertNotEqual(s1[0], "exc", (fam, s1, ax.fields))
            self.assertNotEqual(s2[0], "exc", (fam, s2, ax.fields))
            if s1[0] == "err" or s2[0] == "err":
                self.assertEqual(s1[0], s2[0], (fam, s1, s2, ax.fields))
                if s1[0] == "err":
                    self.assertEqual(s1[1], s2[1], (fam, s1, s2, ax.fields))
                continue
            t1, t2 = tight_mid(s1[1].T), tight_mid(s2[1].T)
            self.assertLessEqual(abs(t2 - t1), m.REL_TOL * max(t1, t2) + m.ETA,
                                 (fam, float(t1), float(t2), ax.fields))
            line = m.format_case_line("two", two)[0]
            good = m.good_result_line(two, s2[1])
            self.assertEqual(m.compare([line], [good], verbose=False), 0,
                             (fam, ax.fields))
            checked += 1
        self.assertGreater(checked, 80)

    def test_group_time_is_at_least_each_axis_alone(self):
        rng = random.Random(12)
        checked = 0
        for _ in range(50):
            fam = rng.choice(["rest_pos", "moving_pos", "general_pj",
                              "pstate", "vstate", "vaccel"])
            specs = [m.sp(**gen_axis(rng, fam))
                     for _ in range(rng.randint(1, 4))]
            ctrl = control_of(fam)
            grp = m.make_case("grp", specs, ctrl, "Time")
            sg = status(grp)
            self.assertNotIn(sg[0], ("exc", "unj"), (fam, sg, specs))
            if sg[0] != "ok":
                continue
            tg = tight_mid(sg[1].T)
            for ax in specs:
                ss = status(m.make_case("one", [ax], ctrl, "Time"))
                self.assertNotIn(ss[0], ("exc", "unj"), (fam, ss))
                if ss[0] == "ok":
                    ts = tight_mid(ss[1].T)
                    self.assertGreaterEqual(
                        tg + m.REL_TOL * max(tg, ts) + m.ETA, ts,
                        (fam, float(tg), float(ts), ax.fields))
            checked += 1
        self.assertGreater(checked, 20)

    def test_permuting_axes_permutes_result(self):
        rng = random.Random(13)
        checked = 0
        for _ in range(50):
            fam = rng.choice(["rest_pos", "moving_pos", "general_pj",
                              "pstate", "vstate", "vaccel"])
            n = rng.randint(2, 4)
            specs = [m.sp(**gen_axis(rng, fam)) for _ in range(n)]
            ctrl = control_of(fam)
            sync = rng.choice(["Time", "None"])
            orig = m.make_case("orig", specs, ctrl, sync)
            e = m.expected(orig)
            perm = list(range(n))
            rng.shuffle(perm)
            permuted = m.make_case("perm", [specs[j] for j in perm], ctrl, sync)
            e2 = m.expected(permuted)
            if isinstance(e, m.ExpectedError):
                self.assertIsInstance(e2, m.ExpectedError)
                self.assertEqual((e.code, e.reported), (e2.code, e2.reported))
                continue
            self.assertIsInstance(e, m.Plan, (fam, specs))
            self.assertIsInstance(e2, m.Plan)
            t1, t2 = tight_mid(e.T), tight_mid(e2.T)
            self.assertLessEqual(abs(t1 - t2), m.REL_TOL * max(t1, t2) + m.ETA)
            self.assertEqual(e.reported, e2.reported)
            good = m.good_result_line(orig, e).split()
            new = list(good[:4])
            new[0] = "perm"

            def perm_states(st):
                out = []
                for j in perm:
                    out += st[3 * j:3 * j + 3]
                return out

            new += perm_states(good[4:4 + 3 * n])
            rest = good[4 + 3 * n:]
            extra_n = int(rest[1])
            tail = ["extra", str(extra_n)]
            rpos = 2
            for _ in range(extra_n):
                t = rest[rpos]
                rpos += 1
                st = rest[rpos:rpos + 3 * n]
                rpos += 3 * n
                tail += [t] + perm_states(st)
            line = m.format_case_line("perm", permuted)[0]
            self.assertEqual(
                m.compare([line], [" ".join(new + tail)], verbose=False), 0,
                (fam, ctrl, sync, perm, specs))
            checked += 1
        self.assertGreater(checked, 20)

    def test_scaling_units_scales_duration(self):
        rng = random.Random(14)
        checked = 0
        for _ in range(50):
            fam = rng.choice(["rest_pos", "moving_pos", "general_pj",
                              "pstate", "vstate", "vaccel"])
            ax0 = m.sp(**gen_axis(rng, fam))
            ctrl = control_of(fam)
            base = m.make_case("base", [ax0], ctrl, "Time")
            e = m.expected(base)
            if not isinstance(e, m.Plan):
                # Over-cap random cases are valid inputs with the duration
                # error; the scaling property is about successful answers.
                self.assertIsInstance(e, m.ExpectedError, (fam, ax0.fields))
                continue
            T = tight_mid(e.T)
            if not (Fraction(1, 10 ** 6) < T < Fraction(3000)):
                continue
            L_exp = rng.randint(-10, 10)
            S_exp = rng.randint(-10, 10)
            S = 2 ** S_exp
            T_scaled = T * Fraction(S)
            if not (Fraction(1, 10 ** 200) < T_scaled < Fraction(6000)):
                continue

            def sc(v, power):
                if not math.isfinite(v):
                    return v
                return v * (2 ** power)

            f = ax0.fields
            new = dict(
                p0=sc(f["p0"], L_exp), pf=sc(f["pf"], L_exp),
                v0=sc(f["v0"], L_exp - S_exp), vf=sc(f["vf"], L_exp - S_exp),
                a0=sc(f["a0"], L_exp - 2 * S_exp),
                af=sc(f["af"], L_exp - 2 * S_exp),
                vmax=sc(f["vmax"], L_exp - S_exp),
                amax=sc(f["amax"], L_exp - 2 * S_exp),
                jmax=sc(f["jmax"], L_exp - 3 * S_exp),
            )
            nums = [new[k] for k in ("p0", "pf", "v0", "vf", "a0", "af",
                                     "vmax", "amax")]
            if not all(math.isfinite(float(x)) for x in nums):
                continue
            if new["jmax"] != INF and not math.isfinite(float(new["jmax"])):
                continue
            # Limits must remain in the accepted range, and ignored limits of
            # velocity control are irrelevant.
            ok_lim = True
            for k, lim in (("amax", "amax"), ("jmax", "jmax"),
                           ("vmax", "vmax")):
                if k == "vmax" and ctrl == "velocity":
                    continue
                val = new[k]
                if val != INF and not (1e-6 <= val < 1e9):
                    ok_lim = False
            if not ok_lim:
                continue
            ax1 = m.InputAxis(new["p0"], new["v0"], new["a0"], new["pf"],
                              new["vf"], new["af"], new["vmax"], new["amax"],
                              new["jmax"], control=ax0.control,
                              sync=ax0.sync, enabled=ax0.enabled)
            scaled = m.make_case("scaled", [ax1], ctrl, "Time")
            e1 = m.expected(scaled)
            self.assertIsInstance(e1, m.Plan, (fam, L_exp, S_exp, ax0.fields, new))
            T1 = tight_mid(e1.T)
            expected = T * Fraction(S)
            self.assertLessEqual(
                abs(T1 - expected), m.REL_TOL * expected * 100 + m.ETA,
                (fam, L_exp, S_exp, float(T), float(T1), float(expected)))
            checked += 1
        self.assertGreater(checked, 15)


if __name__ == "__main__":
    unittest.main()
