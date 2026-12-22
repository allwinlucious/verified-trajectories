"""Unit tests for the limits-and-durations reference checker.

Every feature test feeds a correct answer and deliberate wrong variants and
asserts that the checker accepts the former and rejects each of the latter.
"""

import math
import unittest
from dataclasses import replace
from fractions import Fraction as Q

import check_limits_and_durations as ch
import library_reference as lib
import limits_reference as lr


def output_for(problem_or_input):
    """Build a candidate PlanOutput from the reference planner (floats)."""
    if isinstance(problem_or_input, lib.InputSpec):
        inp = problem_or_input
        plan = lib.plan_input(inp)
    else:
        problem = problem_or_input
        if not lib._target_valid(problem):
            return ch.PlanOutput(code=lr.CODE_INVALID)
        x = (problem.p0, problem.v0,
             problem.a0 if problem.finite_jerk else Q(0))
        eff = lib.effective_limits(problem, x)
        plan = lib.reference_plan(eff.problem, state=eff.state,
                                  out_of_limits=eff.current_out_of_limits,
                                  target_problem=problem)
    if isinstance(plan, tuple) and plan and plan[0] == "error":
        return ch.PlanOutput(code=plan[1])
    phases = [(float(d), float(u)) for d, u in plan.phases]
    return ch.PlanOutput(
        code=0,
        phases=phases,
        duration=float(plan.duration),
        k=plan.discrete_k,
        t_r=float(plan.recovery_time) if plan.recovery_time else 0.0,
        independent_min_duration=float(plan.independent_min_duration)
        if plan.independent_min_duration is not None else None,
    )


def problem(control="position", p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0,
            af=0.0, v_max=1.0, a_max=1.0, j_max=float("inf"), v_min=None,
            a_min=None, t_min=0.0, discrete=False, delta=None):
    if j_max == float("inf"):
        j_arg = float("inf")
    else:
        j_arg = float(j_max)
    return lr.problem_from_floats(control, p0, v0, a0, pf, vf, af, v_max,
                                  a_max, j_arg, v_min, a_min, t_min, discrete,
                                  delta)


class AsymmetricLimitsTests(unittest.TestCase):
    def test_specification_examples(self):
        p1 = problem(pf=10.0, a_min=-2.0)
        self.assertEqual(lr.t_star_dec(p1), lr.dec(Q(43, 4)))
        p2 = problem(pf=-10.0, v_min=-0.5, a_min=-2.0)
        self.assertEqual(lr.t_star_dec(p2), lr.dec(Q(163, 8)))

    def test_accepts_asymmetric_and_rejects_wrong_answer(self):
        p = problem(pf=10.0, a_min=-2.0)
        good = output_for(p)
        ch.check_plan(p, good)
        # Wrong duration (the symmetric answer or 1% off).
        bad_duration = replace(good, duration=good.duration * 1.01,
                               phases=[(good.phases[0][0] * 1.01, good.phases[0][1])] + good.phases[1:])
        with self.assertRaisesRegex(ch.CheckError, "duration"):
            ch.check_plan(p, bad_duration)
        # Wrong phase jerk/acceleration or target.
        bad_phases = replace(good, phases=[(d, u * 0.9) for d, u in good.phases])
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, bad_phases)

    def test_mirror_and_time_reversal_preserve_optimal_duration(self):
        rng = __import__("random").Random(11)
        for _ in range(50):
            v_max = rng.uniform(0.5, 2)
            v_min = -rng.uniform(0.5, 2)
            a_max = rng.uniform(0.5, 2)
            a_min = -rng.uniform(0.5, 2)
            j = rng.uniform(0.5, 3)
            v0 = rng.uniform(v_min * 0.5, v_max * 0.5)
            vf = rng.uniform(v_min * 0.5, v_max * 0.5)
            a0 = rng.uniform(a_min * 0.5, a_max * 0.5)
            af = rng.uniform(a_min * 0.5, a_max * 0.5)
            D = rng.uniform(-1, 1)
            p = problem(p0=0.0, v0=v0, a0=a0, pf=D, vf=vf, af=af,
                        v_max=v_max, a_max=a_max, j_max=j, v_min=v_min,
                        a_min=a_min)
            t = lr.t_star_dec(p)
            if t is None:
                continue
            mirrored = problem(p0=0.0, v0=-v0, a0=-a0, pf=-D, vf=-vf, af=-af,
                               v_max=-v_min, a_max=-a_min, j_max=j,
                               v_min=-v_max, a_min=-a_max)
            reversed_t = problem(p0=0.0, v0=vf, a0=-af, pf=D, vf=v0, af=-a0,
                                 v_max=v_max, a_max=-a_min, j_max=j,
                                 v_min=v_min, a_min=-a_max)
            self.assertLess(abs(t - lr.t_star_dec(mirrored)), lr.dec("1e-12"))
            self.assertLess(abs(t - lr.t_star_dec(reversed_t)), lr.dec("1e-12"))

    def test_asymmetric_limits_checked_at_every_instant(self):
        # A motion that satisfies only symmetric bounds is rejected if it
        # exceeds the tighter negative acceleration limit.
        p = problem(v_max=2.0, v_min=-1.0, a_max=2.0, a_min=-0.5)
        good = ch.PlanOutput(code=0, phases=[(1.0, 1.0), (1.0, -1.0)],
                             duration=2.0, t_r=0.0)
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, good)  # also wrong duration/target, but must reject

    def test_asymmetric_jerk_mirror_exactness(self):
        p = problem(p0=0.0, v0=0.5, a0=0.2, pf=-1.3, vf=-0.7, af=0.3,
                    v_max=2.0, a_max=1.5, j_max=1.2, v_min=-1.8,
                    a_min=-1.1)
        good = output_for(p)
        ch.check_plan(p, good)
        # A phase with jerk over the symmetric limit is rejected.
        bad = replace(good, phases=[(good.phases[0][0], 1.3)] +
                      good.phases[1:])
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, bad)


class MinimumAndDiscreteDurationTests(unittest.TestCase):
    def test_minimum_duration_examples(self):
        p = problem(p0=0.0, v0=1.0, pf=0.0, vf=1.0, t_min=1.0)
        self.assertEqual(lr.t_star_dec(p), lr.dec(0))
        kind, total, k = lr.select_duration(p)
        self.assertEqual((kind, total), ("ok", lr.dec(4)))
        good = output_for(p)
        ch.check_plan(p, good)
        # Wrong minimum duration is rejected.
        bad = replace(good, phases=[(4.5 / 2, 0.0), (4.5 / 2, 0.0)],
                      duration=4.5)
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, bad)

    def test_discrete_examples(self):
        base = dict(p0=0.0, v0=1.0, pf=0.0, vf=1.0)
        p0 = problem(**base, t_min=0.0, discrete=True, delta=0.75)
        kind, total, k = lr.select_duration(p0)
        self.assertEqual((kind, total, k), ("ok", lr.dec(0), 0))
        good0 = output_for(p0)
        ch.check_plan(p0, good0)
        bad_k = replace(good0, k=1)
        with self.assertRaisesRegex(ch.CheckError, "discrete|duration"):
            ch.check_plan(p0, bad_k)

        p1 = problem(**base, t_min=1.0, discrete=True, delta=0.75)
        kind, total, k = lr.select_duration(p1)
        self.assertEqual((kind, k), ("ok", 6))
        self.assertLess(abs(total - lr.dec(Q(9, 2))), lr.dec("1e-80"))
        good1 = output_for(p1)
        ch.check_plan(p1, good1)
        bad = replace(good1, k=5)
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p1, bad)

    def test_t_min_inside_and_at_blocked_interval(self):
        # Blocked interval for D=0, v0=vf=1, v_max=a_max=1 is (0, 4).
        p = problem(p0=0.0, v0=1.0, pf=0.0, vf=1.0, t_min=2.0)
        kind, total, _ = lr.select_duration(p)
        self.assertEqual((kind, total), ("ok", lr.dec(4)))
        # Exactly at t_min=4 is feasible at the right end.
        p_end = problem(p0=0.0, v0=1.0, pf=0.0, vf=1.0, t_min=4.0)
        self.assertEqual(lr.select_duration(p_end)[1], lr.dec(4))
        # 1 ulp inside the blocked interval is still rejected to 4.
        t_after = math.nextafter(4.0, 0.0)
        p_in = problem(p0=0.0, v0=1.0, pf=0.0, vf=1.0,
                       t_min=math.nextafter(4.0, 0.0))
        self.assertEqual(lr.select_duration(p_in)[1], lr.dec(4))
        # A t_min before T* just yields T*.
        p_small = problem(p0=0.0, v0=1.0, pf=0.0, vf=1.0, t_min=0.5)
        self.assertEqual(lr.select_duration(p_small)[1], lr.dec(4))
        # t_min in the blocked stretch but below the right end gives the end.
        with self.assertRaises(ch.CheckError):
            bad = output_for(p_end)
            ch.check_plan(p_end, replace(bad, phases=[(d / 2, u) for d, u in bad.phases],
                                         duration=bad.duration / 2))

    def test_discrete_boundary_T_star_multiple(self):
        # Rest to rest D=1, v_max=a_max=1, j=inf: T*=2; delta=0.5 gives k=4.
        p = problem(pf=1.0, discrete=True, delta=0.5)
        kind, total, k = lr.select_duration(p)
        self.assertEqual((kind, k), ("ok", 4))
        good = output_for(p)
        ch.check_plan(p, good)
        # One ulp above a multiple must take the next count when infeasible.
        delta = 0.3
        # Find a simple T* exactly a multiple: D=0.125? use rest D=1 T*=2 and
        # delta=2/3 not exact binary; instead verify that if k*delta is below
        # T*, the checker asks for the next k.
        p2 = problem(pf=1.0, discrete=True, delta=math.nextafter(0.5, 1.0) * 2)
        kind, total, k2 = lr.select_duration(p2)
        grid = lr.q(k2) * p2.delta
        self.assertTrue(lr.feasible_duration(p2, grid))
        self.assertFalse(lr.feasible_duration(p2, lr.q(k2 - 1) * p2.delta))

    def test_errors_for_durations(self):
        p = problem(pf=10.0, v0=1000.0, v_max=1.0, a_max=1.0,
                    j_max=float("inf"))  # recovery + main exceeds 7e3
        self.assertEqual(output_for(p).code, lr.CODE_DURATION)
        good = output_for(p)
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, replace(good, code=lr.CODE_INVALID))
        p_bad_tmin = problem(t_min=7001.0)
        self.assertEqual(output_for(p_bad_tmin).code, lr.CODE_DURATION)
        p_bad_disc = problem(discrete=True, delta=None)
        self.assertEqual(lr.select_duration(p_bad_disc)[0], "invalid")


class RecoveryTests(unittest.TestCase):
    def test_exact_closed_form_recovery_velocity_control_acceleration(self):
        # Velocity control finite j: only acceleration can be outside.
        # a0=2 > a_max=1, j=1 -> T_r = 1, single jerk -1 phase.
        inp = lib.InputSpec(control="velocity", p0=0.0, v0=1.0, a0=2.0,
                            pf=0.0, vf=3.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=1.0)
        plan = lib.plan_input(inp)
        self.assertNotIsInstance(plan, tuple)
        self.assertEqual(plan.recovery_time, Q(1))
        self.assertEqual(plan.phases[:1], [(Q(1), Q(-1))])
        p = inp.to_problem()
        good = output_for(inp)
        ch.check_plan(p, good)
        # Wrong reported T_r is not judged against an unfixed recovery
        # tolerance: it must raise Unjudged (visible failure), never accept.
        with self.assertRaises(lr.Unjudged):
            ch.check_plan(p, replace(good, t_r=1.05))
        # Wrong recovery motion also raises Unjudged (not silently accepted).
        with self.assertRaises(lr.Unjudged):
            ch.check_plan(p, replace(good, phases=[(1.0, 1.0)] + good.phases[1:]))
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, replace(good, code=lr.CODE_INVALID))

    def test_exact_closed_form_recovery_position_no_jerk(self):
        # Position control j=infinity: velocity outside, decelerate at a_min.
        inp = lib.InputSpec(control="position", p0=0.0, v0=2.0, a0=0.0,
                            pf=10.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=float("inf"), a_min=-1.0)
        plan = lib.plan_input(inp)
        self.assertNotIsInstance(plan, tuple)
        self.assertEqual(plan.recovery_time, Q(1))
        self.assertEqual(plan.phases[:1], [(Q(1), Q(-1))])
        p = inp.to_problem()
        good = output_for(inp)
        ch.check_plan(p, good)
        with self.assertRaises(lr.Unjudged):
            ch.check_plan(p, replace(good, t_r=1.25))
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, replace(good, code=lr.CODE_INVALID))

    def test_exact_forced_prefix_recovery(self):
        # Acceleration below a_min: forced full-jerk prefix ends directly in
        # the within-limits end set (T_r=1, jerk +1).
        inp = lib.InputSpec(control="position", p0=0.0, v0=2.0, a0=-2.0,
                            pf=10.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=1.0)
        plan = lib.plan_input(inp)
        self.assertNotIsInstance(plan, tuple)
        self.assertEqual(plan.recovery_time, Q(1))
        self.assertEqual(plan.phases[:1], [(Q(1), Q(1))])
        p = inp.to_problem()
        good = output_for(inp)
        ch.check_plan(p, good)
        with self.assertRaises(lr.Unjudged):
            ch.check_plan(p, replace(good, phases=[(1.0, -1.0)] + good.phases[1:]))

    def test_wide_closed_form_recovery_formulas_exact(self):
        import random
        rng = random.Random(12)
        for _ in range(80):
            # Velocity control finite j acceleration outside, both signs and
            # wide magnitudes; the exact closed form is a rational.
            j = 10 ** rng.uniform(-5, 8)
            a_max = 10 ** rng.uniform(-5, 8)
            delta = 10 ** rng.uniform(-4, 3)
            if rng.random() < 0.5:
                a0 = a_max + delta
                af = rng.uniform(-a_max, a_max)
            else:
                a0 = -(a_max + delta)
                af = rng.uniform(-a_max, a_max)
            p = problem(control="velocity", v0=0.5, a0=a0, vf=1.0, af=af,
                        a_max=a_max, j_max=j)
            # Directly test the exact closed-form profile helper (the planner
            # may hit the duration cap for extreme random magnitudes).
            T_r, p_r, v_r, a_r, phases = lr._recovery_search_dec(p)
            if a0 > a_max:
                self.assertEqual(T_r, (p.a0 - p.a_max) / p.j_max)
                self.assertEqual(phases, [(T_r, -p.j_max)])
                self.assertEqual(a_r, p.a_max)
            else:
                self.assertEqual(T_r, (p.a_min - p.a0) / p.j_max)
                self.assertEqual(phases, [(T_r, p.j_max)])
                self.assertEqual(a_r, p.a_min)
            self.assertIsInstance(T_r, Q)

        for _ in range(40):
            # Position control j=infinity: velocity outside in both directions.
            a_max = 10 ** rng.uniform(-5, 8)
            a_min = -10 ** rng.uniform(-5, 8)
            v_max = 10 ** rng.uniform(-5, 8)
            v_min = -10 ** rng.uniform(-5, 8)
            if rng.random() < 0.5:
                v0 = v_max + 10 ** rng.uniform(-4, 3)
                p = problem(control="position", v0=v0, pf=1.0, vf=0.0,
                            v_max=v_max, a_max=a_max, j_max=float("inf"),
                            v_min=v_min, a_min=a_min)
                T_r, _, v_r, _, phases = lr._recovery_search_dec(p)
                self.assertEqual(T_r, (p.v0 - p.v_max) / (-p.a_min))
                self.assertEqual(phases, [(T_r, p.a_min)])
                self.assertEqual(v_r, p.v_max)
            else:
                v0 = v_min - 10 ** rng.uniform(-4, 3)
                p = problem(control="position", v0=v0, pf=1.0, vf=0.0,
                            v_max=v_max, a_max=a_max, j_max=float("inf"),
                            v_min=v_min, a_min=a_min)
                T_r, _, v_r, _, phases = lr._recovery_search_dec(p)
                self.assertEqual(T_r, (p.v_min - p.v0) / p.a_max)
                self.assertEqual(phases, [(T_r, p.a_max)])
                self.assertEqual(v_r, p.v_min)

    def test_general_finite_jerk_recovery_is_unjudged(self):
        # No numeric recovery optimiser: cases with no proved exact closed
        # form must raise Unjudged, never accept a wrong ErrorInvalidInput.
        for kwargs, j in (
                (dict(v0=2.0, a0=0.0), 1.0),
                (dict(v0=2.0, a0=0.0), 1e3),
                (dict(v0=2.0, a0=0.0), 1e6),
                (dict(v0=0.0, a0=2.0), 1.0),
        ):
            with self.subTest(kwargs=kwargs, j=j):
                inp = lib.InputSpec(control="position", p0=0.0,
                                    pf=5.0, vf=0.0, af=0.0, v_max=1.0,
                                    a_max=1.0, j_max=j, **kwargs)
                with self.assertRaises(lr.Unjudged):
                    lib.plan_input(inp)
                p = inp.to_problem()
                with self.assertRaises(lr.Unjudged):
                    ch.check_plan(p, ch.PlanOutput(code=lr.CODE_INVALID))
        inp = lib.InputSpec(control="position", p0=0.0, v0=1.0, a0=0.0,
                            pf=5.0, vf=0.0, af=0.0, v_max=0.1, v_min=-0.1,
                            a_max=10.0, a_min=-10.0, j_max=1.0)
        with self.assertRaises(lr.Unjudged):
            lib.plan_input(inp)

    def test_recovery_tiny_excess_and_tolerance(self):
        # Position j=infinity exact closed form: inside/1 ulp effective no
        # recovery, 1e-9 relative outside exact tiny T_r.
        base = dict(control="position", p0=0.0, v0=1.0, a0=0.0, pf=10.0,
                    vf=0.0, af=0.0, v_max=1.0, a_max=1.0, j_max=float("inf"),
                    a_min=-1.0)
        for v0, zero in ((1.0, True), (math.nextafter(1.0, 2.0), True),
                         (1.0 + 1e-9, False)):
            inp = lib.InputSpec(**{**base, "v0": v0})
            plan = lib.plan_input(inp)
            self.assertNotIsInstance(plan, tuple)
            if zero:
                self.assertEqual(plan.recovery_time, 0)
            else:
                exact = lr.q(v0) - 1
                self.assertEqual(plan.recovery_time, exact)
                self.assertLess(float(plan.recovery_time), 1e-3)
            good = output_for(inp)
            ch.check_plan(inp.to_problem(), good)

    def test_motion_within_limits_blocks_recovery_for_timing(self):
        # Target exactly on the jerk -1 ramp at the dyadic time 3/64.
        t = Q(3, 64)
        v0, a0 = Q(15, 16), Q(1)
        af = 1 - t
        vf = v0 + a0 * t - t * t / 2
        pf = v0 * t + a0 * t * t / 2 - t ** 3 / 6
        inp = lib.InputSpec(control="position", p0=0.0, v0=float(v0),
                            a0=float(a0), pf=float(pf), vf=float(vf),
                            af=float(af), v_max=1.0, a_max=1.0,
                            j_max=1.0, t_min=2.0)
        self.assertTrue(lr.motion_exists_within_limits(inp.to_problem()))
        # t_min exceeds the directional duration bound |a0|/j, so no
        # within-limit motion meets the timing: ErrorInvalidInput exactly.
        self.assertEqual(lib.plan_input(inp), ("error", lr.CODE_INVALID))

    def test_jerk_unlimited_recovery_duration_error(self):
        inp = lib.InputSpec(control="position", p0=0.0, v0=1000.0, a0=0.0,
                            pf=1.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=float("inf"))
        self.assertEqual(lib.plan_input(inp), ("error", lr.CODE_DURATION))

    def test_target_outside_limits_is_invalid(self):
        p = problem(pf=1.0, vf=2.0)  # vf > v_max
        self.assertEqual(output_for(p).code, lr.CODE_INVALID)
        good = ch.PlanOutput(code=lr.CODE_INVALID)
        ch.check_plan(p, good)
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, ch.PlanOutput(code=0, phases=[(1.0, 0.0)]))
class EffectiveLimitsAndExistenceTests(unittest.TestCase):
    def test_per_side_effective_limits_and_w_tolerance(self):
        # Acceleration just above a_max within tau raises a_max' to x.a.
        inp = lib.InputSpec(control="position", p0=0.0, v0=0.0,
                            a0=math.nextafter(1.0, 2.0), pf=10.0, vf=0.0,
                            af=0.0, v_max=1.0, a_max=1.0, j_max=1.0)
        p = inp.to_problem()
        eff = lib.effective_limits(p, (p.p0, p.v0, p.a0))
        self.assertFalse(eff.current_out_of_limits)
        self.assertEqual(eff.problem.a_max, p.a0)
        plan = lib.plan_input(inp)
        self.assertNotIsInstance(plan, tuple)
        self.assertEqual(float(plan.recovery_time), 0.0)
        # Beyond tau: out of tolerance -> recovery under given limits.
        inp_bad = replace(inp, a0=1.0 + 1e-9)
        p_bad = inp_bad.to_problem()
        eff_bad = lib.effective_limits(p_bad, (p_bad.p0, p_bad.v0, p_bad.a0))
        self.assertTrue(eff_bad.current_out_of_limits)
        self.assertEqual(eff_bad.problem.a_max, p_bad.a_max)
        plan_bad = lib.plan_input(inp_bad)
        self.assertNotIsInstance(plan_bad, tuple)
        self.assertGreater(float(plan_bad.recovery_time), 0.0)

        # w outside tolerance neither raises v_max nor is an error by itself;
        # the exact existence test decides.  A dyadic state/target on the
        # jerk -1 ramp at t=3/64 has w > v_max but a valid short motion.
        t = Q(3, 64)
        v0, a0 = Q(15, 16), Q(1)
        af = 1 - t
        vf = v0 + a0 * t - t * t / 2
        pf = v0 * t + a0 * t * t / 2 - t ** 3 / 6
        ramp = lib.InputSpec(control="position", p0=0.0, v0=float(v0),
                             a0=float(a0), pf=float(pf), vf=float(vf),
                             af=float(af), v_max=1.0, a_max=1.0, j_max=1.0)
        rp = ramp.to_problem()
        self.assertGreater(rp.v0 + rp.a0 * abs(rp.a0) / (2 * rp.j_max),
                           rp.v_max)
        eff_ramp = lib.effective_limits(rp, (rp.p0, rp.v0, rp.a0))
        self.assertFalse(eff_ramp.current_out_of_limits)
        self.assertEqual(eff_ramp.problem.v_max, rp.v_max)  # not raised by w
        self.assertTrue(lr.motion_exists_within_limits(eff_ramp.problem))
        plan_ramp = lib.plan_input(ramp)
        self.assertNotIsInstance(plan_ramp, tuple)
        self.assertEqual(float(plan_ramp.recovery_time), 0.0)

        # An out-of-tolerance state does not get partial effective raises.
        both = replace(inp, v0=math.nextafter(1.0, 2.0), a0=1.0 + 1e-9)
        bp = both.to_problem()
        eff_both = lib.effective_limits(bp, (bp.p0, bp.v0, bp.a0))
        self.assertTrue(eff_both.current_out_of_limits)
        self.assertEqual(eff_both.problem.v_max, bp.v_max)
        self.assertEqual(eff_both.problem.a_max, bp.a_max)

    def test_exact_within_limit_existence_no_duration_tolerance(self):
        # Instantaneous limits hold but directional w > v_max; a long target
        # has no within-limit motion, so recovery is required.
        inp = lib.InputSpec(control="position", p0=0.0, v0=1.0, a0=1.0,
                            pf=10.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=1.0)
        p = inp.to_problem()
        self.assertTrue(p.v_min <= p.v0 <= p.v_max)
        self.assertTrue(p.a_min <= p.a0 <= p.a_max)
        self.assertGreater(p.v0 + p.a0 * abs(p.a0) / (2 * p.j_max),
                           p.v_max)
        self.assertFalse(lr.motion_exists_within_limits(p))
        # General finite-jerk position recovery has no proved exact closed form
        # and must be reported Unjudged, not accepted or called an error.
        with self.assertRaises(lr.Unjudged):
            lib.plan_input(inp)

        # Same failure of the directional condition with a target exactly on
        # the 3/64 ramp has a within-limit motion and never recovers.
        t = Q(3, 64)
        v0, a0 = Q(15, 16), Q(1)
        af = 1 - t
        vf = v0 + a0 * t - t * t / 2
        pf = v0 * t + a0 * t * t / 2 - t ** 3 / 6
        exact_in = lib.InputSpec(control="position", p0=0.0, v0=float(v0),
                                 a0=float(a0), pf=float(pf), vf=float(vf),
                                 af=float(af), v_max=1.0, a_max=1.0,
                                 j_max=1.0)
        ep = exact_in.to_problem()
        self.assertTrue(lr.motion_exists_within_limits(ep))
        self.assertEqual(float(lib.plan_input(exact_in).recovery_time), 0.0)

    def test_reference_failure_is_unjudged_not_an_expected_error(self):
        original = lib.build_phases

        def broken(problem, duration):
            raise ValueError("synthetic reference phase failure")

        lib.build_phases = broken
        try:
            inp = lib.InputSpec(control="position", p0=0.0, v0=0.0, a0=0.0,
                                pf=1.0, vf=0.0, af=0.0, v_max=1.0,
                                a_max=1.0, j_max=float("inf"))
            with self.assertRaises(lr.Unjudged):
                lib.plan_input(inp)
        finally:
            lib.build_phases = original


if __name__ == "__main__":
    unittest.main()


class ReviewRegressionTests(unittest.TestCase):
    def test_recovery_large_jerk_wrong_error_is_unjudged(self):
        # Review ask-user row: v0=1.5, v_max=a_max=1, very large finite j.
        # No numeric recovery optimum is used; ErrorInvalidInput is not
        # accepted as expected and the candidate is not accepted either.
        for j in (1e3, 1e5, 1e6, 1e8):
            with self.subTest(j=j):
                p = problem(v0=1.5, a0=0.0, pf=5.0, v_max=1.0, a_max=1.0,
                            j_max=j)
                with self.assertRaises(lr.Unjudged):
                    lib.plan_input(lib.InputSpec(
                        control="position", p0=0.0, v0=1.5, a0=0.0, pf=5.0,
                        vf=0.0, af=0.0, v_max=1.0, a_max=1.0, j_max=j))
                with self.assertRaises(lr.Unjudged):
                    ch.check_plan(p, ch.PlanOutput(code=lr.CODE_INVALID))

    def test_velocity_finite_blocked_intervals_are_unjudged(self):
        # Review ask-user row: v0=vf=0, a0=af=1, a_max=j=1 has feasible
        # durations {0} union [4, inf), blocked (0,4).  An underived blocked
        # interval must be Unjudged, never accepted as invalid/duration error.
        kw = dict(control="velocity", p0=0.0, v0=0.0, a0=1.0, pf=0.0,
                  vf=0.0, af=1.0, v_max=1.0, a_max=1.0, j_max=1.0)
        for extra in (dict(t_min=0.5),
                      dict(t_min=0.5, discrete=True, delta=0.5)):
            with self.subTest(extra=extra):
                p = problem(**kw, **extra)
                with self.assertRaises(lr.Unjudged):
                    lr.select_duration(p)
                for code in (lr.CODE_INVALID, lr.CODE_DURATION):
                    with self.assertRaises(lr.Unjudged):
                        ch.check_plan(p, ch.PlanOutput(code=code))
                inp = lib.InputSpec(**{**kw, **extra})
                with self.assertRaises(lr.Unjudged):
                    lib.plan_input(inp)
        # t_min=0 with 1500 random within-limit velocity finite inputs must
        # never return invalid/duration_error (the T* rounding bug).
        import random
        rng = random.Random(5)
        for _ in range(1500):
            am = rng.uniform(0.5, 3.0)
            j = rng.uniform(0.5, 5.0)
            p = problem(control="velocity", v0=0.0, a0=rng.uniform(-am, am),
                        vf=rng.uniform(-2.0, 2.0), af=rng.uniform(-am, am),
                        a_max=am, j_max=j, t_min=0.0)
            kind, dur, k = lr.select_duration(p)
            self.assertEqual(kind, "ok", p)
            # The reference's own phases must also check.
            good = output_for(p)
            ch.check_plan(p, good)

    def test_error_scales_use_actual_quantities(self):
        # Huge acceleration limit with slow cruise: 50 m target miss and
        # 40 m sample miss must be rejected (prior guessed scales accepted).
        A = 9e8
        p = problem(pf=6000.0, v_max=1.0, a_max=A)
        ref = lib.reference_plan(p)
        T = ref.duration
        good = [(float(d), float(u)) for d, u in ref.phases]
        ch.check_plan(p, ch.PlanOutput(code=0, phases=good, t_r=0.0))
        v = 1.0 - 50.0 / 6000.0
        r = v / A
        bad = [(r, A), (float(T) - 2 * r, 0.0), (r, -A)]
        with self.assertRaises(ch.CheckError):
            ch.check_plan(p, ch.PlanOutput(code=0, phases=bad, t_r=0.0))
        with self.assertRaises(ch.CheckError):
            ch.check_sample(ref, 3000.0,
                            (float(ref.sample_exact(Q(3000))[0]) + 40.0, 1.0, 0.0))
        # Jerk values must not be mixed into acceleration/position scales.
        pj = problem(pf=100.0, v_max=1.0, a_max=1.0, j_max=9e8)
        refj = lib.reference_plan(pj)
        ex = refj.sample_exact(Q(50))
        with self.assertRaises(ch.CheckError):
            ch.check_sample(refj, 50.0,
                            (float(ex[0]) + 0.004, float(ex[1]) + 4e-5, float(ex[2])))
        beta = refj.sample_error_bounds(Q(50))
        self.assertLess(beta[0], Q(1, 10**9))
        self.assertLess(beta[1], Q(1, 10**9))

    def test_near_zero_relative_tolerances(self):
        # pf=1e-30 at rest: T* ~= 2e-15 (j=inf) or 3.17e-10 (j=1).
        for j in (float("inf"), 1.0):
            with self.subTest(j=j):
                p = problem(pf=1e-30, j_max=j)
                t = lr.t_star_dec(p)
                self.assertGreater(t, lr.dec("1e-30"))
                if j == float("inf"):
                    h = math.sqrt(1e-30)
                    right = [(h, 1.0), (h, -1.0)]
                else:
                    h = (1e-30 / 2) ** (1 / 3)
                    right = [(h, 1.0), (2 * h, -1.0), (h, 1.0)]
                ch.check_plan(p, ch.PlanOutput(code=0, phases=right, t_r=0.0))
        tr = lib.Trajectory("position", None, (Q(0), Q(0), Q(0)),
                            [(1.0, 1.0), (1.0, -1.0)], 0, 0, 1)
        self.assertIsNone(tr.first_time_at_position(-1e-30))
        ch.check_first_time(tr, -1e-30, 0.0, None)
        with self.assertRaises(ch.CheckError):
            ch.check_first_time(tr, -1e-30, 0.0, 0.0)
        co_ok = math.sqrt(2e-30)
        ch.check_first_time(tr, 1e-30, 0.0, co_ok)
        with self.assertRaises(ch.CheckError):
            ch.check_first_time(tr, 1e-30, 0.0, 0.0)

    def test_extrema_double_root_and_time_rounding(self):
        # Double velocity root outside the phase must not be an extremum.
        tr = lib.Trajectory("position", Q(1), (Q(0), Q(1, 2), Q(-1)),
                            [(0.5, 1.0), (1.0, -1.0)], 0, 0, 0)
        (mn, tm), (mx, tx) = tr.extrema_dec()
        self.assertAlmostEqual(float(mx), 0.15951779686442458, places=12)
        ch.check_extrema(tr, tr.extrema())
        # Own extrema output with float(T) rounding above T is accepted.
        tr2 = lib.Trajectory("position", None, (Q(0), Q(0), Q(0)),
                             [(0.1, 1.0), (0.2, 0.5)], 0, 0, 0)
        self.assertGreater(lr.q(float(tr2.duration)), tr2.duration)
        ch.check_extrema(tr2, tr2.extrema())

    def test_validation_field_order_and_reason_object(self):
        # af=1 with j=inf and v_max=NaN names af (field order before v_max).
        sp = lib.InputSpec(control="position", p0=0.0, v0=0.0, a0=0.0,
                           pf=1.0, vf=0.0, af=1.0, v_max=float("nan"),
                           a_max=1.0, j_max=float("inf"))
        reason = lib.validate_input(sp, False, False)
        self.assertEqual(reason, lib.Reason(1, "af", 0))
        # Feeding the reference Reason object back is accepted.
        ch.check_validation(sp, False, False, reason)

    def test_check_plan_applies_rule1_structural_validation(self):
        for p in (problem(a_max=2e9), problem(t_min=-1.0)):
            with self.subTest(p=p):
                ch.check_plan(p, ch.PlanOutput(code=lr.CODE_INVALID))
                with self.assertRaises(ch.CheckError):
                    ch.check_plan(p, ch.PlanOutput(code=0, phases=[(1.0, 0.0)]))

    def test_effective_limit_state_within_tau_checks_against_effective(self):
        # v0=1+5e-13 is within tau of v_max=1; planned under effective limit,
        # checked with eff.problem (not the given v_max=1).
        p = problem(v0=1.0 + 5e-13, vf=1.0, pf=2.0, v_max=1.0)
        eff = lib.effective_limits(p, (p.p0, p.v0, p.a0))
        ref = lib.reference_plan(eff.problem, state=eff.state,
                                 out_of_limits=eff.current_out_of_limits,
                                 target_problem=p)
        phases = [(float(d), float(u)) for d, u in ref.phases]
        ch.check_plan(p, ch.PlanOutput(code=0, phases=phases, t_r=0.0))

    def test_velocity_no_jerk_duration_snapping(self):
        import random
        rng = random.Random(6)
        cases = []
        for _ in range(600):
            am = rng.uniform(0.5, 3.0)
            cases.append(problem(control="velocity", p0=0.0,
                                 v0=rng.uniform(-2.0, 2.0),
                                 pf=0.0, vf=rng.uniform(-2.0, 2.0),
                                 a_max=am, j_max=float("inf")))
        cases.append(problem(control="velocity", p0=0.0, v0=0.0, pf=0.0,
                             vf=1.0, a_max=0.3, j_max=float("inf")))
        for p in cases:
            good = output_for(p)
            ch.check_plan(p, good)

    def test_discrete_rest_eligibility_at_k_equals_K(self):
        # Review note row: pf=0.7, j=3, delta=0.3 where K*delta - phase sum
        # is tiny positive; eligibility in Discrete is k <= K by cycle count.
        inp = lib.InputSpec(control="position", p0=0.0, v0=0.0, a0=0.0,
                            pf=0.7, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=3.0, discrete=True, delta=0.3)
        c = lib.Controller(0.3)
        st = c.update(inp)
        K = st.trajectory.discrete_k
        cur = inp
        while c.cycle < K:
            cur = replace(cur, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(cur)
        self.assertEqual(c.cycle, K)
        cur = replace(cur, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                      a_max=2.0, a_min=-1.0)
        nxt = c.update(cur)
        self.assertTrue(nxt.new_calculation)
        self.assertTrue(nxt.trajectory.kept_rest)
        self.assertEqual(nxt.trajectory.discrete_k, 0)
        self.assertEqual(nxt.trajectory.planned_duration, 0)
        self.assertEqual(nxt.code, lr.CODE_FINISHED)

    def test_wide_long_cruise_float_phases_is_unjudged_not_accepted(self):
        # Review note row: binary64 rounded phases of a wide, long
        # jerk-limited cruise can exceed the tight limit allowance by
        # ~2e-13 relative (here 1.98e-13).  The spec does not settle the
        # phase representation/allowance; checker reports Unjudged visibly.
        kw = {'control': 'position', 'p0': 0.0,
              'v0': -0.025820288919737505, 'a0': -0.03649592185645123,
              'pf': 823.8270785842692, 'vf': -0.0,
              'af': 0.026537397346345915, 'v_max': 0.19800934183720853,
              'a_max': 0.06335526738473155, 'j_max': 0.7427570971756098}
        p = problem(**kw)
        ref = lib.reference_plan(p)
        phases = [(float(d), float(u)) for d, u in ref.phases]
        with self.assertRaises(lr.Unjudged):
            ch.check_plan(p, ch.PlanOutput(code=0, phases=phases, t_r=0.0))
