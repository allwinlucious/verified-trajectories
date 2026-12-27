"""The checker of tests/random/stress_replan.py must refuse wrong versions of motion_replan. Needs the library."""
import math
import os
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random"))
import stress_library as model
import stress_replan as loops

ROOT = Path(__file__).resolve().parents[2]
FOUND = next((path for path in (os.environ.get("MOTION_LIBRARY"), ROOT/"build"/"libmotion.so",
                                ROOT/"build"/"bins"/"libmotion.so") if path and Path(path).exists()), None)
MOVING = ("position", 0., 0., 0., 0., 1., 0., 1., 1., math.inf)


class AlwaysFresh(model.Library):
    def replan(self, told, held, count, cycle, case):
        code, raw, _ = self.plan(case)
        return code, None if code else raw


class NeverFresh(model.Library):
    def replan(self, told, held, count, cycle, case):
        return loops.KEPT, None


class WritesWhenKept(model.Library):
    def replan(self, told, held, count, cycle, case):
        code, raw = super().replan(told, held, count, cycle, case)
        return code, held if code == loops.KEPT else raw


class ComparesTheInputsOnly(model.Library):
    """A rule for a caller that passes one input as the expected and as the new one: nothing is compared."""
    def may(self, told, held, count, cycle, case):
        return True

    def replan(self, told, held, count, cycle, case):
        code, fresh, _ = self.plan(case)
        if self.may(told, held, count, cycle, case):
            left = self.duration(held)[1] - count*cycle
            if code or self.duration(fresh)[1] >= left:
                return loops.KEPT, None
        return code, None if code else fresh


class ForgetsTheTarget(ComparesTheInputsOnly):
    """Compares the state with the motion held, but not where that motion goes."""
    def may(self, told, held, count, cycle, case):
        code, state, _ = self.sample(held, count*cycle)
        return not code and state[:2] == case[1:3]


class ForgetsTheLimits(ComparesTheInputsOnly):
    """Another rule for such a caller: the state is on the motion held, which goes to the target asked for."""
    def may(self, told, held, count, cycle, case):
        code, state, _ = self.sample(held, count*cycle)
        return not code and state[:2] == case[1:3] and (case[9] == math.inf or state[2] == case[3]) and told[4:7] == case[4:7]


class SteersElsewhere(model.Library):
    """Keeps and plans as it should, but the motion ends a little next to the target."""
    def plan(self, case):
        return super().plan((*case[:4], case[4] + 1e-6, *case[5:]))

    def replan(self, told, held, count, cycle, case):
        code, raw = super().replan((*told[:4], told[4] + 1e-6, *told[5:]), held, count, cycle,
                                   (*case[:4], case[4] + 1e-6, *case[5:]))
        return code, raw


@unittest.skipUnless(FOUND, "no library")
class Refused(unittest.TestCase):
    def test_the_library_passes(self):
        cycles, first, _, _ = loops.replanned(model.Library(str(FOUND)), MOVING, .01)
        self.assertLessEqual(cycles, math.ceil(first/model.Q(.01)))

    def test_a_loop_that_always_takes_the_fresh_plan(self):
        for checked in (True, False):
            with self.assertRaises(ValueError):
                loops.replanned(AlwaysFresh(str(FOUND)), MOVING, .001, checked)

    def test_a_loop_that_never_takes_a_shorter_plan(self):
        with self.assertRaisesRegex(ValueError, "a fresh plan is shorter"):
            loops.replanned(NeverFresh(str(FOUND)), MOVING, .001)

    def test_the_library_passes_with_mistakes(self):
        library = model.Library(str(FOUND))
        loops.review_mistakes(library)
        for seed in range(20):
            self.assertTrue(list(loops.mistakes(library, MOVING, .01, random.Random(seed))))

    def test_a_rule_that_ignores_the_motion_held(self):
        """The jump of 0.5 m: another cycle time, another count, another motion."""
        library = ComparesTheInputsOnly(str(FOUND))
        with self.assertRaisesRegex(ValueError, "the state is not on"):
            loops.review_mistakes(library)
        self.assertTrue(self.refused(library, "count") and self.refused(library, "valid cycle time"))

    def test_a_rule_that_ignores_where_the_motion_goes(self):
        self.assertTrue(self.refused(ForgetsTheTarget(str(FOUND)), "motion to another target, from its own state"))

    def test_a_rule_that_ignores_changed_limits(self):
        library = ForgetsTheLimits(str(FOUND))
        with self.assertRaisesRegex(ValueError, "was not asked for"):
            loops.review_mistakes(library)
        self.assertTrue(self.refused(library, "limits, changed on the way"))
        self.assertFalse(self.refused(library, "count"))

    def refused(self, library, kind):
        """Whether calls with this mistake alone are found."""
        def alone(library, *call):
            calls.append(call)
        calls, true = [], loops.mistaken
        for seed in range(20):
            loops.mistaken = alone
            try:
                kinds = list(loops.mistakes(library, MOVING, .01, random.Random(seed)))
            finally:
                loops.mistaken = true
            for call, found in zip(calls, kinds, strict=True):
                if found == kind:
                    try:
                        loops.mistaken(library, *call)
                    except ValueError:
                        return True
            calls.clear()
        return False

    def test_jumps_are_seen(self):
        case, step = loops.REVIEW, model.Q(.002)
        loops.moves_on(case, (.5, 1., 0.), (.501998, .998, -1.), step)
        for state in ((1., 0., 0.), (.5021, .998, -1.), (.501998, .99, -1.)):
            with self.assertRaisesRegex(ValueError, "jumps"):
                loops.moves_on(case, (.5, 1., 0.), state, step)

    def test_a_moving_target_that_is_missed(self):
        """The position is compared too when the target moves on."""
        with self.assertRaises(ValueError):
            loops.replanned(SteersElsewhere(str(FOUND)), MOVING, .01, checked=False)

    def test_an_output_written_without_a_plan(self):
        with self.assertRaisesRegex(ValueError, "another trajectory"):
            loops.replanned(WritesWhenKept(str(FOUND)), MOVING, .01)


if __name__ == "__main__":
    unittest.main()
