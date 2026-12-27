"""The checker of rattle/recovery accepts right answers and refuses wrong ones."""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_recovery import (INVALID, RANGE, TOO_LONG, against, cases, check, check_line, falling, fastest, gap, least,
                            mirror, moderate, oracle_rows, past_bounds, physical, pinned, read_cases, read_oracle, reason,
                            reference, replay, settled, sign, within)

ONES = (-1.0, 1.0, -1.0, 1.0, 1.0)
FAST = (2.0, 0.0, *ONES)                       # too fast: 1 s down to a_min, 0.5 s there
HARD = (0.0, 2.0, *ONES)                       # accelerating too hard: 3 s down to a_min, 0.5 s there
STEEP = (-3.0, 2.0, *ONES)                     # 1 s down to a_max, 0.5 s there until the velocity is v_min
ONLY = (-1.0, 2.0, *ONES)                      # 1 s down to a_max and it is inside
ROOT = (1.25, 0.5, *ONES)                      # w = 0.75: one ramp of 0.5 + sqrt(0.75) s


def row(case, d1, d2, k, status="ok"):
    return [status, *map(repr, (d1, d2, k, *replay(case, d1, d2, k)))]


def down(x):
    return math.nextafter(x, -math.inf)


def up(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, math.inf)
    return x


def former(state, d1, d2):
    """Whether the allowances of the first contract hold: they were relative to the largest acceleration of the
    input, max(|a0|, a_max, |a_min|), which are wide enough for the wrong answers below."""
    v0, a0, lo, hi, n, p, j = state
    r, h = Q(d1), Q(d2)
    a1 = a0 - j * r
    v1 = v0 + (a0 + a1) * r / 2
    v2 = v1 + a1 * h
    big = max(abs(a0), p, -n)
    tol = Q(8, 2**52) * big * (r + h) + Q(16, 2**1074) * max(1, big)
    return (min(n, a0 + j * r) <= a1 <= max(p, a0 - j * r)
            and min(2 * j * lo, 2 * j * v0 - max(-a0, 0) ** 2) <= 2 * j * v1 <= max(2 * j * hi, 2 * j * v0 + max(a0, 0) ** 2)
            and n <= a1 <= p + big * Q(1, 2**51) and lo - tol <= v2 <= hi + tol
            and 2 * j * (lo - tol) <= settled(v2, a1, j) <= 2 * j * (hi + tol))


# Planted faults: (what the program does, case, ramp, rising). The hold is
# the rest of the least duration, so the total is right. Each met the first contract.
WIDE = (-9e8, 9e8, -9e8, 9e8, 5e8)
FAULTS = [
    ("ramps the wrong way, by 40 % of the acceleration", (9e8, 1e-7, *WIDE), 8e-17, True),
    ("holds an acceleration that had to fall to zero", (9e8, 1e-7, *WIDE), 0.0, False),
    ("never ramps, and ends 39 % above a_max", (0.0, 1.39e-6, -9e8, 9e8, -9e8, 1e-6, 5e8), 0.0, False),
    ("never ramps, with symmetric limits", (0.0, up(1e8, 2), -1e8, 1e8, -1e8, 1e8, 1e8), 0.0, False),
    ("never moves, and says rising", (up(1e-6, 2), 0.0, -9e8, 1e-6, -9e8, 9e8, 5e8), 0.0, True),
    ("never moves", (up(1e-6, 2), 0.0, -9e8, 1e-6, -9e8, 9e8, 5e8), 0.0, False),
    ("stops the ramp at zero and leaves the velocity 1e-6 too high", (9e7 + 1e-6, 9e8, *WIDE), 1.8, False),
]


class Reference(unittest.TestCase):
    def test_sign_of_a_root(self):
        self.assertEqual(sign(Q(1), -1, Q(2)), -1)
        self.assertEqual(sign(Q(3), -2, Q(2)), 1)
        self.assertEqual(sign(Q(-3), 2, Q(9, 4)), 0)
        self.assertEqual(sign(Q(0), 1, Q(0)), 0)
        self.assertEqual(sign(Q(-1), 5, Q(0)), -1)

    def test_the_cases_of_the_spec(self):
        self.assertEqual(reference(FAST), ("ok", False, (Q(1), Q(0), Q(1, 2))))
        self.assertEqual(reference(HARD), ("ok", False, (Q(3), Q(0), Q(1, 2))))
        self.assertEqual(reference(STEEP), ("ok", False, (Q(1), Q(0), Q(1, 2))))
        self.assertEqual(reference(ONLY), ("ok", False, (Q(1), Q(0), Q(0))))
        self.assertEqual(reference(ROOT), ("ok", False, (Q(1, 2), Q(3, 4), Q(0))))

    def test_the_mirror_image_takes_as_long(self):
        for case in (FAST, HARD, STEEP, ONLY, ROOT, (3.0, 0.5, -1.0, 2.0, -4.0, 0.5, 3.0)):
            status, rising, phases = reference(case)
            self.assertEqual(reference(mirror(*case)), (status, not rising, phases))

    def test_a_state_within_the_limits_stays(self):
        for state in ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0), (-0.5, -1.0), (1.0, -1.0), (-1.0, 1.0)):
            self.assertTrue(within(*map(Q, (*state, *ONES))))
            self.assertEqual(reference((*state, *ONES)), ("ok", False, (0, 0, 0)))
        for state in ((0.5, math.nextafter(1.0, 2.0)), (math.nextafter(0.5, 1.0), 1.0), (1.0, 5e-324)):
            self.assertFalse(within(*map(Q, (*state, *ONES))))
            self.assertIsNone(falling(*mirror(*map(Q, (*state, *ONES)))))

    def test_errors(self):
        self.assertEqual(reference((math.nan, 0.0, *ONES))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, 0.0, 1.0, -1.0, 1.0, 1.0))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, -1.0, 1e9, -1.0, 1.0, 1.0))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, -0.25, 0.25, -1.0, 1.0, 1.0))[0], "ok")       # 2j (hi - lo) = a²
        self.assertEqual(reference((0.0, 0.0, -0.25, down(0.25), -1.0, 1.0, 1.0))[0], RANGE)
        self.assertEqual(reference((7000.5, 0.0, *ONES))[0], "ok")                         # exactly 7000 s
        self.assertEqual(reference((math.nextafter(7000.5, 8e3), 0.0, *ONES))[0], TOO_LONG)

    def test_the_ideal_phases_end_within_the_limits(self):
        seen = set()
        for case in cases(3000):
            status, rising, phases = reference(case)
            if status != "ok" or phases[1]:
                continue
            v0, a0, lo, hi, n, p, j = mirror(*map(Q, case)) if rising else map(Q, case)
            r, _, h = phases
            a1 = a0 - j * r
            v2 = v0 + (a0 + a1) * r / 2 + a1 * h
            self.assertTrue(within(v2, a1, lo, hi, n, p, j), case)
            seen.add((rising, r > 0, h > 0))
        self.assertGreaterEqual(len(seen), 5)

    def test_cases_cover_every_answer(self):
        statuses = {reference(case)[0] for case in cases(2000)}
        self.assertEqual(statuses, {"ok", INVALID, RANGE, TOO_LONG})
        self.assertGreater(sum(moderate(case) for case in cases(2000)), 100)


class Checker(unittest.TestCase):
    def test_accepts_right_answers(self):
        self.assertEqual(check_line(FAST, row(FAST, 1.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(HARD, row(HARD, 3.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(STEEP, row(STEEP, 1.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(ONLY, row(ONLY, 1.0, 0.0, -1.0)), "ok")
        self.assertEqual(check_line(ROOT, row(ROOT, down(0.5 + math.sqrt(0.75)), 0.0, -1.0)), "ok")
        self.assertEqual(check_line(mirror(*FAST), row(mirror(*FAST), 1.0, 0.5, 1.0)), "ok")
        self.assertEqual(check_line((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 0.0, 0.0, -1.0)), "ok")
        self.assertEqual(check_line((math.nan, 0.0, *ONES), [INVALID, *"00000"]), INVALID)
        self.assertEqual(check_line((0.0, 0.0, -0.1, 0.1, -1.0, 1.0, 1.0), [RANGE, *"00000"]), RANGE)
        self.assertEqual(check_line((1e300, 0.0, *ONES), [TOO_LONG, *"00000"]), TOO_LONG)

    def test_refuses_wrong_programs(self):
        wrong = {
            "never moves": row(FAST, 0.0, 0.0, -1.0),
            "stops the ramp early": row(FAST, 0.5, 0.5, -1.0),
            "no hold": row(FAST, 1.0, 0.0, -1.0),
            "holds too long": row(FAST, 1.0, 0.75, -1.0),
            "a slower recovery": row(FAST, 2.0, 0.0, -1.0),
            "the wrong sign": row(FAST, 1.0, 0.5, 1.0),
            "half the jerk": row(FAST, 2.0, 0.0, -0.5),
            "negative time": row(FAST, 2.0, -0.5, -1.0),
            "refuses": [INVALID, *"00000"],
            "says too long": [TOO_LONG, *"00000"],
            "another end state": ["ok", "1.0", "0.5", "-1.0", "1.0", "-0.5"],
            "nan": ["ok", "nan", "0.5", "-1.0", "1.0", "-1.0"],
            "too few fields": ["ok", "1.0", "0.5", "-1.0"],
        }
        for name, words in wrong.items():
            self.assertIsNotNone(reason(FAST, words), name)
        self.assertIsNotNone(reason((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 1.0, 0.0, -1.0)), "moves a state inside")
        self.assertIsNotNone(reason((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 0.0, 0.0, 1.0)), "rising flag inside")
        self.assertIsNotNone(reason((1e300, 0.0, *ONES), row(FAST, 1.0, 0.5, -1.0)), "accepts a recovery of 1e300 s")
        self.assertIsNotNone(reason((0.0, 0.0, -0.1, 0.1, -1.0, 1.0, 1.0), [INVALID, *"00000"]), "the wrong error")
        self.assertIsNotNone(reason(HARD, row(HARD, 1.0, 0.0, -1.0)), "stops at a_max with the speed still settling past v_max")
        self.assertIsNotNone(reason(STEEP, row(STEEP, 1.0, 0.0, -1.0)), "leaves the velocity below v_min")

    def test_each_phase_is_one_rounding_from_the_ideal_one(self):
        # A ramp one step short is its ideal time rounded down; two steps short is not.
        self.assertIsNone(reason(ONLY, row(ONLY, down(1.0), 0.0, -1.0)))
        self.assertIsNotNone(reason(ONLY, row(ONLY, down(down(1.0)), 0.0, -1.0)))
        self.assertIsNotNone(reason(ONLY, row(ONLY, up(1.0), 0.0, -1.0)))
        self.assertIsNone(reason(FAST, row(FAST, 1.0, down(0.5), -1.0)))
        self.assertIsNotNone(reason(FAST, row(FAST, 1.0, down(down(0.5)), -1.0)))
        self.assertIsNotNone(reason(FAST, row(FAST, 1.0, up(0.5), -1.0)))
        self.assertEqual(gap(Q(0)), Q(1, 2**1074))

    def test_time_cannot_move_between_the_ramp_and_the_hold(self):
        # The same total, with a part of the ramp held instead: from one binary64 step to a tenth of it.
        root = down(0.5 + math.sqrt(0.75))
        for case, ramp, hold in ((ROOT, root, 0.0), (FAST, 1.0, 0.5), (HARD, 3.0, 0.5), (STEEP, 1.0, 0.5)):
            self.assertIsNone(reason(case, row(case, ramp, hold, -1.0)))
            for moved in (2.0 ** -50, 1e-12, 1e-8, 1e-4, 0.1):
                words = row(case, ramp - moved, hold + moved, -1.0)
                self.assertIsNotNone(reason(case, words), (case, moved))
                with self.assertRaises(ValueError):
                    pinned(reference(case)[2], ramp - moved, hold + moved)
        # Moving 1e-8 s of the ramp through zero into a hold changes the end velocity by 5e-17, which is inside any
        # allowance on the end state; only the clause on each phase refuses it.
        physical(tuple(map(Q, ROOT)), root - 1e-8, 1e-8)

    def test_the_wrong_answers_of_the_review_are_refused(self):
        for what, case, ramp, rising in FAULTS:
            status, way, phases = reference(case)
            self.assertEqual(status, "ok", what)
            hold = least(tuple(map(Q, case))) - ramp
            self.assertGreater(hold, 0.0, what)
            fastest(phases, ramp, hold)                                 # the total is right
            state = tuple(map(Q, case))
            turned = mirror(*state) if rising else state
            self.assertTrue(former(turned, ramp, hold), what)           # and the first contract was met
            with self.assertRaises(ValueError, msg=what):               # the end state, with no closed form used
                physical(turned, ramp, hold)
            with self.assertRaises(ValueError, msg=what):               # each phase against the fastest recovery
                pinned(phases, ramp, hold)
            self.assertIsNotNone(reason(case, row(case, ramp, hold, case[6] if rising else -case[6])), what)
            # The right answer for the same case passes: the phases of the table, each rounded down.
            r, x, h = phases
            ideal = float(r) + math.sqrt(x)
            ideal = next(t for t in (ideal, down(ideal), down(down(ideal))) if sign(Q(t) - r, -1, x) <= 0)
            self.assertIsNone(reason(case, row(case, ideal, float(h), case[6] if way else -case[6])), what)

    def test_the_checker_has_the_allowances_of_the_contract(self):
        # `physical` and `pinned` are written again from rattle/recovery/specs/Checks.antt: if these lines change
        # there, the checker has to change with them.
        text = Path(__file__).resolve().parents[2].joinpath("rattle/recovery/specs/Checks.antt").read_text()
        for line in ("gap x = rat (1 // (2 ^ 52)) * x + rat (1 // (2 ^ 1074))",
                     "let slip = j * gap r in",
                     "let tol = (abs a1 + slip) * (gap r + gap r + gap h) + slip * h in",
                     "× (n ≤ a1) × (a1 ≤ p + slip)",
                     "× (lo - tol ≤ v2) × (v2 ≤ hi + tol)",
                     "× ((j + j) * (lo - tol) ≤ settled j v2 a1) × (settled j v2 a1 ≤ (j + j) * (hi + tol))",
                     "× (x ≤ r) × (r ≤ x + gap x) × (y ≤ h) × (h ≤ y + gap y)"):
            self.assertIn(line, text)

    def test_the_allowances_follow_the_profile_not_the_input(self):
        # With a large limit elsewhere in the input, an acceleration one part in 1e9 above a small limit is refused.
        case = (0.0, 2e-6, -9e8, 9e8, -9e8, 1e-6, 5e8)
        ramp = (2e-6 - 1e-6) / 5e8
        self.assertIsNone(reason(case, row(case, ramp, 0.0, -5e8)))
        self.assertIsNotNone(reason(case, row(case, ramp * (1 - 1e-9), 0.0, -5e8)))
        with self.assertRaises(ValueError):
            physical(tuple(map(Q, case)), ramp * (1 - 1e-9), 0.0)
        self.assertTrue(former(tuple(map(Q, case)), ramp * (1 - 1e-9), 0.0))

    def test_check_reads_files(self):
        with tempfile.TemporaryDirectory() as folder:
            given, answers = Path(folder, "cases"), Path(folder, "answers")
            given.write_text("# two cases\na recovery 2.0 0.0 -1.0 1.0 -1.0 1.0 1.0\nb recovery nan 0 -1 1 -1 1 1\n")
            answers.write_text(f"a {' '.join(row(FAST, 1.0, 0.5, -1.0))}\nb {INVALID} 0 0 0 0 0\n")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertTrue(check(given, answers))
            self.assertIn("2 cases, 0 wrong", out.getvalue())
            answers.write_text(f"a {' '.join(row(FAST, 0.0, 0.0, -1.0))}\nb {INVALID} 0 0 0 0 0\n")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertFalse(check(given, answers))
            self.assertIn("WRONG a", out.getvalue())
            answers.write_text(f"a {' '.join(row(FAST, 1.0, 0.5, -1.0))}\n")
            with self.assertRaises(ValueError):
                check(given, answers)

    def test_check_refuses_empty_and_repeated_input(self):
        with tempfile.TemporaryDirectory() as folder:
            given, answers = Path(folder, "cases"), Path(folder, "answers")
            good = f"a {' '.join(row(FAST, 1.0, 0.5, -1.0))}\n"
            for cases_text, answers_text in (("", ""), ("# nothing\n", good), ("a recovery 2 0 -1 1 -1 1 1\n", ""),
                                             ("a recovery 2 0 -1 1 -1 1 1\na recovery 2 0 -1 1 -1 1 1\n", good),
                                             ("a recovery 2 0 -1 1 -1 1 1\n", good + good),
                                             ("a recovery 2 0 -1 1 -1 1\n", good), ("a other 2 0 -1 1 -1 1 1\n", good)):
                given.write_text(cases_text)
                answers.write_text(answers_text)
                with self.assertRaises(ValueError, msg=(cases_text, answers_text)):
                    with contextlib.redirect_stdout(io.StringIO()):
                        check(given, answers)
            with self.assertRaises(ValueError):
                read_cases(given)


class Comparison(unittest.TestCase):
    """`against` reads what the oracle harness prints: id, result, duration, t_limits, t_within, a_out, v_out, j_out."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.given, self.answers, self.oracle = (Path(self.folder.name, name) for name in ("cases", "answers", "oracle"))
        self.cases = {f"m{i}": case for i, case in enumerate(c for c in cases(600) if moderate(c)) if i < 10}
        self.assertEqual(len(self.cases), 10)
        self.times = {}
        lines, answers = [], []
        for name, case in self.cases.items():
            _, rising, (r, x, h) = reference(case)
            ramp, hold = float(r) + math.sqrt(x), float(h)
            self.times[name] = ramp + hold
            lines.append(f"{name} recovery {' '.join(map(repr, case))}")
            answers.append(f"{name} {' '.join(row(case, ramp, hold, case[6] if rising else -case[6]))}")
        lines.append("far recovery 1e300 0 -1 1 -1 1 1")                 # not compared: no profile
        answers.append(f"far {TOO_LONG} 0 0 0 0 0")
        self.given.write_text("\n".join(lines) + "\n")
        self.answers.write_text("\n".join(answers) + "\n")

    def rows(self, change=lambda run, words: words):
        """The harness rows of trajectories that recover exactly at T_r, each passed through `change`."""
        lines = []
        for name in self.cases:
            for target in "+-":
                t = self.times[name]
                words = change(name + target, [name + target, "0", repr(1000.0 + t), repr(t), repr(t), "0", "0", "0"])
                if words:
                    lines.append(" ".join(words))
        return "\n".join(lines) + "\n" if lines else ""

    def run_against(self, text):
        self.oracle.write_text(text)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            ok = against(self.given, self.answers, self.oracle)
        return ok, out.getvalue()

    def test_accepts_trajectories_that_recover_at_the_least_time(self):
        ok, out = self.run_against(self.rows())
        self.assertTrue(ok, out)
        self.assertIn("20 runs, 20 trajectories, 0 errors of Ruckig", out)
        self.assertNotIn("WRONG", out)

    def test_a_few_errors_of_ruckig_are_reported_and_many_fail(self):
        ok, out = self.run_against(self.rows(lambda run, w: [run, "-110", *"000000"] if run == "m3+" else w))
        self.assertTrue(ok, out)
        self.assertIn("19 trajectories, 1 errors of Ruckig", out)
        ok, out = self.run_against(self.rows(lambda run, w: [run, "-110", *"000000"] if run < "m3" else w))
        self.assertFalse(ok, out)
        ok, out = self.run_against(self.rows(lambda run, w: [run, "-110", *"000000"]))
        self.assertFalse(ok, out)
        self.assertIn("too few to compare", out)

    def test_refuses_missing_repeated_and_malformed_rows(self):
        bad = {
            "an empty file": "",
            "only a comment": "# nothing\n",
            "a missing run": self.rows(lambda run, w: None if run == "m4-" else w),
            "a repeated run": self.rows() + self.rows(lambda run, w: w if run == "m0+" else None),
            "an unknown id": self.rows() + "zz+ 0 1 1 1 0 0 0\n",
            "a case that has no profile": self.rows() + "far+ 0 1 1 1 0 0 0\n",
            "a field too few": self.rows(lambda run, w: w[:-1] if run == "m1+" else w),
            "an infinite excess": self.rows(lambda run, w: [*w[:5], "inf", *w[6:]] if run == "m1+" else w),
            "a nan": self.rows(lambda run, w: [*w[:4], "nan", *w[5:]] if run == "m1+" else w),
            "a negative time": self.rows(lambda run, w: [*w[:3], "-1.0", *w[4:]] if run == "m1+" else w),
            "inside after the end": self.rows(lambda run, w: [*w[:4], "1e9", *w[5:]] if run == "m1+" else w),
            "a result that is no number": self.rows(lambda run, w: [run, "ok", *w[2:]] if run == "m1+" else w),
        }
        for what, text in bad.items():
            with self.assertRaises(ValueError, msg=what):
                self.run_against(text)

    def test_refuses_answers_without_a_profile(self):
        self.answers.write_text(self.answers.read_text().replace("m2 ok", f"m2 {TOO_LONG}"))
        with self.assertRaises(ValueError):
            self.run_against(self.rows())

    def test_a_trajectory_inside_before_the_least_time_fails_unless_it_breaks_a_condition(self):
        # A case that is clearly outside: its acceleration is past a limit by more than a hundredth.
        name = next(n for n, c in self.cases.items() if c[1] > 1.01 * c[5] or c[1] < 1.01 * c[4])
        run = name + "+"
        early = lambda r, w: [*w[:3], repr(float(w[3]) / 2), repr(float(w[4]) / 2), *w[5:]] if r == run else w
        ok, out = self.run_against(self.rows(early))
        self.assertFalse(ok, out)
        self.assertIn("WRONG: within the limits before the least recovery time", out)
        self.assertIn(run, out)
        for column in (5, 6, 7):                                        # past the bound of the acceleration, of the speed, the jerk limit
            def cheats(r, w, column=column):
                w = early(r, w)
                return [*w[:column], "1e3", *w[column + 1:]] if r == run else w
            ok, out = self.run_against(self.rows(cheats))
            self.assertTrue(ok, out)
            self.assertIn("past a recovery condition 1", out)
        later = lambda r, w: [*w[:4], repr(float(w[4]) * 2), *w[5:]] if r == run else w
        ok, out = self.run_against(self.rows(later))
        self.assertTrue(ok, out)
        self.assertIn("later 1", out)

    def test_each_excess_is_measured_on_its_own_scale(self):
        fast = (1000.0, 0.0, *ONES)                                     # a large velocity does not hide an acceleration
        hard = (0.0, 1000.0, *ONES)                                     # nor a large acceleration a velocity
        self.assertEqual(past_bounds(fast, 0.0, 0.0, 0.0), [])
        self.assertEqual(len(past_bounds(fast, 1e-7, 0.0, 0.0)), 1)
        self.assertEqual(len(past_bounds(fast, 0.0, 0.0, 1e-7)), 1)
        self.assertEqual(past_bounds(fast, 0.0, 1e-7, 0.0), [])
        self.assertEqual(len(past_bounds(hard, 0.0, 1e-7, 0.0)), 1)
        self.assertEqual(past_bounds(hard, 1e-7, 0.0, 1e-7), [])
        self.assertEqual(len(past_bounds(hard, 1e-5, 1e-5, 1e-5)), 3)

    def test_the_rows_for_the_oracle(self):
        ahead, behind = oracle_rows(FAST)
        self.assertEqual(ahead.split(), ["2.0", "0.0", "-1.0", "1.0", "-1.0", "1.0", "1.0", "1000.0", "1.5"])
        self.assertEqual(behind.split()[-2:], ["-1000.0", "1.5"])
        expected = {"a+", "a-"}
        self.oracle.write_text("a+ 0 1001.5 1.0 1.5 0 0 0\na- -110 0 0 0 0 0 0\n")
        self.assertEqual(read_oracle(self.oracle, expected), {"a+": (1001.5, 1.0, 1.5, 0.0, 0.0, 0.0), "a-": None})


if __name__ == "__main__":
    unittest.main()
