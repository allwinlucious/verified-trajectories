"""The checker of position_jerk_directional accepts right rows and refuses wrong ones."""
import contextlib
import io
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path
from unittest import mock


sys.path[:0] = [str(Path(__file__).resolve().parents[1] / folder) for folder in ("checks", "random")]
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


if __name__ == "__main__":
    unittest.main()
