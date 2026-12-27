"""The checker of position_jerk_directional accepts right rows and refuses wrong ones and broken result files."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

sys.path.insert(0, str(Path(__file__).resolve().parent / "checks"))
import check_position_jerk_directional as checker  # noqa: E402
import stress_directional_near as near_jumps  # noqa: E402


class DirectionalChecker(unittest.TestCase):
    def test_wrong_rows_are_refused(self):
        self.assertEqual(checker.selftest(), 0)

    def test_reference_is_the_same_in_the_mirror(self):
        """The least time of a move and of its mirror image, with the limits exchanged, are the same number."""
        for name, case in checker.edge_cases():
            case = tuple(float(x) for x in case)
            if checker.valid(case):
                self.assertTrue(checker.valid(checker.mirror(case)), name)
                exact = tuple(map(Q, case))
                self.assertEqual(checker.least_time(exact), checker.least_time(checker.mirror(exact)), name)
            else:
                self.assertFalse(checker.valid(checker.mirror(case)), name)

    def test_a_row_that_never_uses_the_jerk_is_refused_by_the_proved_clause(self):
        """A short move between two standing accelerations. The pace is what the row does, 2.8e-6, and not the 4 of
        a0^2 + af^2, so the proved clause alone refuses a row that holds the start acceleration, under any limits."""
        for limit in (9e8, 2.0):
            case = (9.800002080483096e-13, 0.0, 1.0, 1.4000002000345069e-06, 1.0, -limit, limit, -limit, limit, 1.0)
            exact = tuple(map(Q, case))
            row = tuple(map(Q, (1.0, 1.0, -1.0, 1.3999999959314722e-06, 0.0, 0.0)))
            self.assertLess(checker.changes(exact, row), Q(15, 10**7))
            self.assertLess(checker.pace(exact, row), Q(3, 10**6))
            self.assertEqual(checker.pace(exact, row) - exact[3] - checker.changes(exact, row),
                             2 * checker.TINY * (2 + row[3]))
            with self.assertRaisesRegex(ValueError, "2\\^-41 of the pace"):
                checker.replay(exact, row, tested=False)
            with self.assertRaisesRegex(ValueError, "2\\^-41 of the pace"):
                checker.replay(exact, row)
            own = "ok 1 1.0000004957878810e0 -9.9999979578788323e-1 4.4312888624611305e-16 0 0"
            self.assertIsNotNone(checker.check_line(case, own.split()))

    def test_the_pace_is_the_end_speeds_and_the_changes_of_speed(self):
        """On the rows of the solver's kinds the contract's formula is |v0| + |vf| + the integral of |a|, up to the
        part for underflow: with either sign, a trough above zero, holds, a cruise and accelerations at the ends."""
        rows_of = [
            ((1.0, 0.25, 0.5, -0.5, -0.25, -3, 3, -2, 2, 2), (1.0, 1.5, 1.0, 0.25, 0.5, 2.0)),
            ((1.0, 0.25, 0.5, -0.5, -0.25, -3, 3, -2, 2, 2), (-1.0, 1.5, 1.0, 0.25, 0.5, 0.0)),
            ((1.0, 0.25, 0.5, 0.5, 1.5, -3, 3, -2, 2, 1), (1.0, 1.75, -0.5, 0.125, 0.25, 0.0)),
            ((1.0, 0.25, -0.5, 0.5, -1.5, -3, 3, -2, 2, 1), (-1.0, 1.75, -0.5, 0.125, 0.25, 0.0)),
            ((1.0, 0.0, 0.0, 0.0, 0.0, -3, 3, -2, 2, 4), (1.0, 0.0, 0.0, 0.0, 0.0, 0.0)),
        ]
        for case, row in rows_of:
            exact, fields = tuple(map(Q, case)), tuple(map(Q, row))
            sign, p, z, h, k, c = fields
            whole = sum(t for t, _ in checker.phases(exact, fields)) * exact[9]
            underflow = 2 * checker.TINY * (abs(p) + abs(z) + whole + checker.TINY) - 2 * checker.TINY**2
            self.assertEqual(checker.pace(exact, fields),
                             abs(exact[1]) + abs(exact[3]) + checker.changes(exact, fields) + underflow / exact[9], row)

    def test_generated_cases_are_reproducible_and_named_once(self):
        first, again = list(checker.cases(300)), list(checker.cases(300))
        self.assertEqual(first, again)
        self.assertEqual(len({name for name, _ in first}), len(first))


class NearAJump(unittest.TestCase):
    """The contract's test of a jump, as the checker ports it, on the inputs of docs/math.md, chapter 4, and others."""

    def listed(self, state, limits, end, step=Q(1, 10**12)):
        """What `jumps` names for a target just above and just below `end`, with `end` itself as the other number."""
        state = tuple(map(Q, state)) + tuple(map(Q, (-10, 10) + limits + (1,)))
        return checker.spec_jumps(end + step, end, state), checker.spec_jumps(end - step, end, state)

    def test_the_inputs_of_the_spec(self):
        direct, alone = "the direct motion", "a single ramp through zero"
        # rest to rest: no jump
        self.assertEqual(self.listed((0, 0, 0, 0), (-3, 3), Q(0)), (None, None))
        # a single ramp from zero, and one through zero: only below
        self.assertEqual(self.listed((1, 0, 1.5, 1), (-3, 3), Q(7, 6)), (None, direct))
        self.assertIn(self.listed((5, -1, 5, 1), (-3, 3), Q(28, 3)), ((None, alone), (None, direct)))
        self.assertEqual(self.listed((5, 1, 5, -1), (-3, 3), Q(32, 3)), (None, direct))
        # a waiting speed of zero that is a crest: the least time jumps above, 3 s to 5.32 s, and the rule lists the crest
        self.assertEqual(self.listed((-3, 0, 0.5, 1), (-3, 3), Q(-29, 6)), ("a crest", None))
        # under an upper acceleration limit of 1.5, below that crest's peak of 2: the peak is held for 0.875 s, the
        # trough is 0.75, and the crest ends at -3823/768 after 3.375 s. Nothing is listed at -29/6 then
        self.assertEqual(self.listed((-3, 0, 0.5, 1), (-3, 1.5), Q(-3823, 768)), ("a crest with the peak held", None))
        self.assertEqual(self.listed((-3, 0, 0.5, 1), (-3, 1.5), Q(-29, 6)), (None, None))
        # the mirror of both, where the limit of the peak is the lower one: listed below
        self.assertEqual(self.listed((3, 0, -0.5, -1), (-3, 3), Q(29, 6)), (None, "a crest"))
        self.assertEqual(self.listed((3, 0, -0.5, -1), (-1.5, 3), Q(3823, 768)), (None, "a crest with the peak held"))
        self.assertEqual(self.listed((3, 0, -0.5, -1), (-3, 1.5), Q(3823, 768)), (None, None))
        # equal states that accelerate: both sides, the direct motion read in the one direction and in the other
        above, below = self.listed((0.5, 1, 0.5, 1), (-1, 1), Q(0))
        self.assertIsNotNone(above)
        self.assertIsNotNone(below)

    def test_the_target_lies_strictly_beyond(self):
        """The end itself, and a target on the near side, have no jump to name."""
        state = tuple(map(Q, (1, 0, 1.5, 1, -10, 10, -3, 3, 1)))
        end = Q(7, 6)
        self.assertIsNone(checker.spec_jumps(end, end, state))
        self.assertIsNone(checker.spec_jumps(end, end + Q(1, 100), state))
        self.assertIsNone(checker.spec_jumps(end - Q(1, 100), end - Q(1, 1000), state))
        self.assertIsNotNone(checker.spec_jumps(end - Q(1, 100), end + Q(1, 1000), state))


class NearJumps(unittest.TestCase):
    """The stress test of the kind `crest` fails where it saw no jump, or no short answer, beyond a crest."""

    def test_the_rule_asks_for_a_jump_at_a_crest(self):
        found = (1.0, 2.0, "the direct motion")
        for told_crest, kind, fails in ((False, "crest", True), (True, "crest", False), (False, "wide", False)):
            end = (None, dict(T=1.0, sides="up"), "up", told_crest, found, (1.0, 2.0))
            with mock.patch.object(near_jumps, "ends", lambda *_: iter([end])), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(bool(near_jumps.rule(1, 1, kind)), fails, out.getvalue())

    def test_a_file_of_crests_asks_for_a_short_answer_beyond_one(self):
        # A target next to a jump that is not at a crest, answered with the short motion.
        case = (2.051486564357454, 0.6335971808359617, -0.2600896669038415, 1.4512339812066113, 0.0, -60, 60, -1, 1, 1)
        row = "ok 1 9.2274596600891468e-1 1.9060145579726853e-16 6.2886298255525565e-17 0 0"
        with tempfile.TemporaryDirectory() as folder:
            cases, results = Path(folder, "cases"), Path(folder, "results")
            results.write_text("".join(f"{name} {row}\n" for name in ("n00001_e", "n00001_d1")))
            lines = "".join(f"{name} {checker.KIND} {checker.to_text(case)}\n" for name in ("n00001_e", "n00001_d1"))
            for header, fails in (("", False), (near_jumps.CRESTS + "\n", True)):
                cases.write_text(header + lines)
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(bool(near_jumps.check(str(cases), str(results))), fails, out.getvalue())


class AgainstRuckig(unittest.TestCase):
    """The comparison with Ruckig fails when nothing was compared."""

    CASES = {"rest": (1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 1.0, -1.0, 1.0, 1.0),
             "slow_brake": (10.0, 0.0, 0.0, 0.0, 0.0, -1.0, 1.0, -0.5, 2.0, 1.0)}
    ROWS = {"rest": "ok 1 7.9370052598409979e-1 7.9370052598409979e-1 0 0 0", "slow_brake": "ok 1 1 0.5 0 1.5 7.75"}
    TIMES = {"rest": 4 * 0.5 ** (1 / 3), "slow_brake": 12.25}

    def run_against(self, ruckig, rows=None):
        """The number of failures, or one when the files are refused, for Ruckig's rows as a dict of texts, and
        the solver's rows where they are not the right ones."""
        rows = self.ROWS if rows is None else rows
        with tempfile.TemporaryDirectory() as folder:
            paths = [os.path.join(folder, name) for name in ("cases", "rows", "ruckig")]
            texts = ["".join(f"{n} {checker.KIND} {checker.to_text(c)}\n" for n, c in self.CASES.items()),
                     "".join(f"{n} {row}\n" for n, row in rows.items()),
                     "".join(f"{n} {row}\n" for n, row in ruckig.items())]
            for path, text in zip(paths, texts):
                with open(path, "w") as stream:
                    stream.write(text)
            try:
                with contextlib.redirect_stdout(io.StringIO()):     # the report of the failures it must find
                    return checker.against(*paths)
            except ValueError:
                return 1

    def good(self, name, duration=None):
        d, _, _, w, f, lo, hi, n, p, _ = self.CASES[name]
        return f"0 {self.TIMES[name] if duration is None else duration!r} {d} {w} {f} {lo} {hi} {n} {p}"

    def test_agreeing_rows_pass(self):
        self.assertEqual(self.run_against({name: self.good(name) for name in self.CASES}), 0)

    def test_rows_that_compare_nothing_fail(self):
        whole = {name: self.good(name) for name in self.CASES}
        broken = {
            "every row an error": {name: "-1 0 0 0 0 0 0 0 0" for name in self.CASES},
            "one row an error of two": {**whole, "rest": "-1 0 0 0 0 0 0 0 0"},
            "cut to two columns": {name: " ".join(row.split()[:2]) for name, row in whole.items()},
            "one row cut": {**whole, "rest": "0 3.17"},
            "not a number": {name: "0 " + " ".join(["nan"] * 8) for name in self.CASES},
            "one duration infinite": {**whole, "rest": self.good("rest", float("inf"))},
            "words": {**whole, "rest": "0 soon 1 0 0 -1 1 -1 1"},
            "a duration of 99 s everywhere": {name: self.good(name, 99.0) for name in self.CASES},
            "a negative duration": {**whole, "rest": self.good("rest", -1.0)},
            "a row missing": {"rest": whole["rest"]},
            "a row for no case": {**whole, "other": whole["rest"]},
            "no rows": {},
            "shorter within the limits and at the target": {**whole, "slow_brake": self.good("slow_brake", 12.0)},
        }
        for name, ruckig in broken.items():
            self.assertGreater(self.run_against(ruckig), 0, name)

    def test_a_solver_that_refuses_valid_moves_fails(self):
        """Ruckig's rows are right and the solver refuses: as too long, where Ruckig takes seconds, or as invalid.
        Every row that is not `ok` stays in the comparison, so a file of refusals does not pass."""
        whole = {name: self.good(name) for name in self.CASES}
        refusal, invalid = f"{checker.TOO_LONG} 0 0 0 0 0 0", f"{checker.INVALID} 0 0 0 0 0 0"
        for name, rows in (("every row too long", {name: refusal for name in self.CASES}),
                           ("one row too long of two", {**self.ROWS, "rest": refusal}),
                           ("every row invalid", {name: invalid for name in self.CASES}),
                           ("one row invalid of two", {**self.ROWS, "slow_brake": invalid}),
                           ("an unknown status", {**self.ROWS, "rest": "fine 0 0 0 0 0 0"})):
            self.assertGreater(self.run_against(whole, rows), 0, name)

    def test_a_refusal_stays_out_where_ruckig_has_no_shorter_answer(self):
        """A refusal as too long beside an error of Ruckig's, or beside 7000 s and more, is not compared."""
        refusal = f"{checker.TOO_LONG} 0 0 0 0 0 0"
        rows = {**self.ROWS, "rest": refusal}
        self.assertEqual(self.run_against({"rest": "-1 0 0 0 0 0 0 0 0", "slow_brake": self.good("slow_brake")}, rows), 0)
        self.assertEqual(self.run_against({"rest": self.good("rest", 7000.5), "slow_brake": self.good("slow_brake")}, rows), 0)


class NextToAJumpAgainstOthers(unittest.TestCase):
    """Next to a jump of the least time the solvers may differ, each by its own rule, and the comparisons say which
    differences are allowed. `ramp`: a single ramp ends at 7/6 after 1 s and the target is the number below, 4.60 s
    exactly. `crest`: a crest ends at -29/6 after 3 s and the target is the number at it, 5.32 s exactly; both solvers
    list crests."""

    REST = (1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 1.0, -1.0, 1.0, 1.0)
    RAMP = (1.1666666666666665, 1.0, 0.0, 1.5, 1.0, -10.0, 10.0, -3.0, 3.0, 1.0)
    CREST = (-4.833333333333333, -3.0, 0.0, 0.5, 1.0, -10.0, 10.0, -3.0, 3.0, 1.0)
    RESTS = [f"rest{i}" for i in range(40)]      # so that two answers that differ are less than 5 % of the rows
    CASES = {**dict.fromkeys(RESTS, REST), "ramp": RAMP, "crest": CREST}
    SHORT_RAMP = "ok 1 5.5511151231257827e-17 5.5511151231257827e-17 0 0 0"
    LONG_RAMP = "ok -1 1.2216774175165128e0 1.5787639825096771e0 0 4.4408920985006262e-16 0"
    SHORT_CREST = "ok -1 2.2204460492503128e-16 2.0000000000000000e0 0 4.9303806576313238e-32 0"
    LONG_CREST = "ok 1 1.7748517734455862e0 3.8742588672279360e-1 3.3306690738754696e-16 0 0"
    ROWS = {**dict.fromkeys(RESTS, AgainstRuckig.ROWS["rest"]), "ramp": SHORT_RAMP, "crest": LONG_CREST}
    TIMES = {**dict.fromkeys(RESTS, AgainstRuckig.TIMES["rest"]), "ramp": 4.6008828000523803, "crest": 3.0000000000000009}
    run_against, good = AgainstRuckig.run_against, AgainstRuckig.good

    def run_agree(self, rows, general):
        with tempfile.TemporaryDirectory() as folder:
            paths = [os.path.join(folder, name) for name in ("cases", "rows", "general")]
            texts = ["".join(f"{n} {checker.KIND} {checker.to_text(c)}\n" for n, c in self.CASES.items()),
                     "".join(f"{n} {row}\n" for n, row in rows.items()),
                     "".join(f"{n} {row}\n" for n, row in general.items())]
            for path, text in zip(paths, texts):
                with open(path, "w") as stream:
                    stream.write(text)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    return checker.agree(*paths)
            except ValueError:
                return 1

    def test_ruckig_at_the_other_number_is_no_failure(self):
        """Ruckig takes the detour at the ramp, which is longer and no failure, and the short motion at the crest, beside
        the exact answer of this solver and beside its short motion."""
        self.assertEqual(self.run_against({name: self.good(name) for name in self.CASES}), 0)
        self.assertEqual(self.run_against({name: self.good(name) for name in self.CASES}, {**self.ROWS, "crest": self.SHORT_CREST}), 0)

    def test_ruckig_shorter_elsewhere_fails(self):
        whole = {name: self.good(name) for name in self.CASES}
        # shorter than the row at the crest, but the least time of no number next to the target
        self.assertGreater(self.run_against({**whole, "crest": self.good("crest", 4.0)}), 0)
        # at the ramp this solver's row is not the least time of the target itself, so nothing excuses a shorter Ruckig
        self.assertGreater(self.run_against({**whole, "ramp": self.good("ramp", 0.5)}), 0)

    def test_each_solver_may_answer_by_its_own_rule(self):
        for name, rows, general in (
                ("both short at the ramp, the general solver short at the crest", self.ROWS, {**self.ROWS, "crest": self.SHORT_CREST}),
                ("both short at the ramp, this solver short at the crest", {**self.ROWS, "crest": self.SHORT_CREST}, self.ROWS),
                ("both short at both", {**self.ROWS, "crest": self.SHORT_CREST}, {**self.ROWS, "crest": self.SHORT_CREST}),
                ("this solver short at the ramp, the general solver exact", self.ROWS, {**self.ROWS, "ramp": self.LONG_RAMP}),
                ("this solver exact at the ramp, the general solver short", {**self.ROWS, "ramp": self.LONG_RAMP}, self.ROWS),
                ("both exact", {**self.ROWS, "ramp": self.LONG_RAMP}, {**self.ROWS, "ramp": self.LONG_RAMP})):
            self.assertEqual(self.run_agree(rows, general), 0, name)

    def test_answers_that_no_rule_allows_fail(self):
        refusal = f"{checker.TOO_LONG} 0 0 0 0 0 0"
        for name, rows, general in (
                ("this solver with the ramp's row at the crest", {**self.ROWS, "crest": self.SHORT_RAMP}, self.ROWS),
                ("the general solver with the ramp's row at the crest", self.ROWS, {**self.ROWS, "crest": self.SHORT_RAMP}),
                ("this solver refuses a move of seconds", {**self.ROWS, "ramp": refusal}, self.ROWS),
                ("the general solver refuses a move of seconds", self.ROWS, {**self.ROWS, "ramp": refusal}),
                ("a row missing", {name: row for name, row in self.ROWS.items() if name != "ramp"}, self.ROWS)):
            self.assertGreater(self.run_agree(rows, general), 0, name)


if __name__ == "__main__":
    unittest.main()
