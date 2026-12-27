"""tests/checks/check_library.py accepts a correct library and fails on refusals, NaN, wrong ends and missing oracle rows."""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_library
import motion

# From rest to speed 2 at acceleration 1, without and with a jerk limit of 1.
PLAIN = dict(current=(0.0, 0.0, 0.0), target=(0.0, 2.0, 0.0), v_max=20.0, a_max=1.0, j_max=math.inf, control="velocity")
JERK = dict(PLAIN, j_max=1.0)
CASES = [("fastest-0", "fastest", PLAIN), ("jerk-0", "jerk", JERK)]
ROWS = {"fastest-0": "0 2 1 2", "jerk-0": "0 3 1 2"}


class Fake:
    """The exact fastest motion of PLAIN or JERK, passed through `change`."""

    def __init__(self, c, change=lambda t, state: state):
        self.jerk, self.change = c["j_max"] == 1.0, change
        self.duration = 3.0 if self.jerk else 2.0
        self.recovery = 0.0

    def sample(self, t):
        return self.change(t, motion.State(*(self.ramped(t) if self.jerk else self.plain(t))))

    @staticmethod
    def plain(t):
        return (t * t / 2, t, 1.0) if t <= 2 else (2 + 2 * (t - 2), 2.0, 0.0)

    @staticmethod
    def ramped(t):
        if t <= 1:
            return t**3 / 6, t * t / 2, t
        if t <= 2:
            s = t - 1
            return 1 / 6 + s / 2 + s * s / 2, 0.5 + s, 1.0
        if t <= 3:
            s = t - 2
            return 7 / 6 + 1.5 * s + s * s / 2 - s**3 / 6, 1.5 + s - s * s / 2, 1 - s
        return 3 + 2 * (t - 3), 2.0, 0.0


class LibraryChecker(unittest.TestCase):
    def failures(self, plan=Fake, rows=ROWS, cases=CASES):
        """What the check prints as failures, and that its exit status says so."""
        with (tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out,
              mock.patch.object(check_library, "cases", lambda: iter(cases)),
              mock.patch.object(check_library, "refusals", lambda: iter(())),
              mock.patch.object(motion, "plan", lambda **c: plan(c))):
            path = Path(folder, "oracle")
            path.write_text("".join(f"{name} {row}\n" for name, row in rows.items()))
            status = check_library.check(path)
        found = [line for line in out.getvalue().splitlines() if line.startswith("FAIL")]
        self.assertEqual(status, bool(found))
        return "\n".join(found)

    def changed(self, change):
        return self.failures(lambda c: Fake(c, change))

    def test_accepts_the_exact_motions(self):
        self.assertEqual(self.failures(), "")

    def test_refusing_a_valid_case_fails(self):
        for error in (motion.InvalidInput, motion.TrajectoryDuration):
            def refuse(c):
                raise error("no")
            self.assertIn(f"refused ({error.__name__}), but the spec asks for a motion", self.failures(refuse))

    def test_an_expected_refusal_passes_and_a_plan_instead_fails(self):
        cases = [("fastest-0", "fastest", dict(PLAIN, a_max=1e9))]
        rows = {"fastest-0": "-100 0 0 0"}

        def refuse(c):
            raise motion.InvalidInput("no")
        self.assertEqual(self.failures(refuse, rows, cases), "")
        self.assertIn("planned, but the spec asks for InvalidInput", self.failures(rows=rows, cases=cases))

    def test_a_recovery_is_only_for_a_start_outside(self):
        def recovers(c):
            fake = Fake(c)
            fake.recovery = 0.5
            return fake
        with mock.patch.object(motion, "check", lambda **c: None):
            self.assertIn("fastest-0: planned, but the spec asks for", self.failures(lambda c: recovers(c), cases=[
                ("fastest-0", "fastest", dict(PLAIN, a_max=1e9))], rows={"fastest-0": "-100 0 0 0"}))
            # A way back for a start within the limits.
            self.assertIn("fastest-0: planned, but the spec asks for no recovery", self.failures(recovers))

    def test_failing_sample_and_duration(self):
        def raises(*_):
            raise motion.InvalidInput("motion_sample")
        self.assertIn("fastest-0: InvalidInput: motion_sample", self.changed(raises))
        for duration in (math.nan, math.inf, -1.0):
            def plan(c):
                fake = Fake(c)
                fake.duration = duration
                return fake
            self.assertIn(f"the duration is {duration}", self.failures(plan))

    def test_nan_and_infinite_samples(self):
        for field in "pva":
            for value in (math.nan, math.inf):
                with self.subTest(field=field, value=value):
                    report = self.changed(lambda t, s: s if t == 0 else s._replace(**{field: value}))
                    self.assertIn("fastest-0: ValueError: the sample at", report)
                    self.assertIn("jerk-0: ValueError: the sample at", report)

    def test_velocity_control_checks_the_end_acceleration_and_the_position(self):
        self.assertIn("jerk-0: ends at acceleration", self.changed(
            lambda t, s: s._replace(a=max(s.a, 0.5)) if t > 1 else s))
        for wrong in (lambda t, s: s._replace(p=1e300 if t else s.p), lambda t, s: s._replace(p=0.0)):
            self.assertIn("position does not follow the velocity", self.changed(wrong))

    def test_end_acceleration_is_checked_at_the_end_and_not_only_after_it(self):
        self.assertIn("jerk-0: ends at acceleration 0.01", self.changed(
            lambda t, s: s._replace(a=s.a + 0.01) if 2 < t <= 3 else s))

    def test_oracle_rows(self):
        first = {"fastest-0": ROWS["fastest-0"]}
        self.assertIn("jerk-0: no row from Ruckig", self.failures(rows=first))
        self.assertIn("fastest-0: no row from Ruckig", self.failures(rows={}))
        self.assertIn("other-0: a repeated or unknown row", self.failures(rows=ROWS | {"other-0": "0 1 1 1"}))
        self.assertIn("jerk-0: Ruckig's duration is nan", self.failures(rows=first | {"jerk-0": "0 nan 1 2"}))
        self.assertIn("jerk-0: Ruckig gave no motion", self.failures(rows=first | {"jerk-0": "-1 0 0 0"}))
        self.assertIn("jerk-0: takes 3.0, Ruckig 2.9", self.failures(rows=first | {"jerk-0": "0 2.9 1 2"}))

    def test_no_cases(self):
        self.assertIn("no cases", self.failures(rows={}, cases=[]))


if __name__ == "__main__":
    unittest.main()
