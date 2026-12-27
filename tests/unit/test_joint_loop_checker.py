"""tests/checks/check_joint_loop.py accepts a loop that keeps to the spec and refuses wrong ones. No shared library is needed: the motions are
straight lines here, and the loops are the model itself with one mistake each."""
import math
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_joint_loop as checker
import check_joint_modes as modes
import motion
from motion import Joint, State


class Line:
    """From p to `end` at the speed v, or in the given time, and then the state (end, last, 0)."""
    recovery = 0.0  # it starts within its limits

    def __init__(self, p, v, end, last=0.0, duration=None):
        self.p, self.end, self.last = p, end, last
        self.duration = duration or (abs(end - p) / abs(v) if v else 0.0)
        self.v = (end - p) / duration if duration else v

    def sample(self, t):
        return State(self.p + self.v * t, self.v, 0.0) if t < self.duration else State(self.end, self.last, 0.0)

    def jerk(self, t):
        """Any number that tells a moving joint from one that has ended: the checker compares, it does not derive."""
        return self.v if t < self.duration else 0.0


def refuse(name, joint=None):
    error = getattr(motion, name)(name)
    error.joint = joint
    raise error


def plan_joints(joints, min_duration=None, cycle=None):
    for i, joint in enumerate(joints):
        if joint.mode != "off" and not all(map(math.isfinite, (*joint.current, *joint.target, joint.v_max, joint.a_max))) or joint.a_max < 0:
            refuse("InvalidInput", i)
    if not joints:
        refuse("InvalidInput")
    out = []
    for joint in joints:
        p, end = joint.current[0], joint.target[0]
        line = Line(p, 0.0, p) if joint.mode == "off" else Line(p, math.copysign(joint.v_max / 2, end - p), end)
        if (min_duration or cycle) and line.duration and modes.grouped(joint):
            lasts = max(line.duration, min_duration or 0.0)
            line = Line(p, 0.0, end, duration=math.ceil(lasts / cycle) * cycle if cycle else lasts)
        out.append(line)
    return out


def stop(current, v_max, a_max, j_max):
    return refuse("InvalidInput") if v_max <= 0 else Line(current[0], 0.0, current[0])


class Loop(checker.Model):
    """The model as a controller: it raises its errors."""

    def update(self, joints, min_duration=None, whole_cycles=False):
        if self.mode == "stopping":
            return self.answer(super().update(joints))
        if whole_cycles not in (True, False) or not 0 <= (min_duration or 0.0) < math.inf:
            refuse("InvalidInput")
        return self.answer(super().update(joints, (min_duration or 0.0, whole_cycles)))

    def set_cycle(self, cycle):
        if not 1e-6 <= cycle <= 1e3:
            refuse("InvalidInput")
        self.cycle = cycle

    def stop(self, limits):
        return self.answer(super().stop(limits))

    def answer(self, found):
        if isinstance(found, str):
            refuse(str(found), found.joint)
        if isinstance(found, motion.JointsOutput):
            ends = [one.trajectory.duration <= one.time for one in self.held]
            joints = [one._replace(finished=end) for one, end in zip(found.joints, ends)]
            return found._replace(joints=joints, finished=all(ends))
        return found


class PlansAll(Loop):
    def keeps(self, joints, timing):
        kept = super().keeps(joints, timing)
        return kept if all(kept) else [False] * len(kept)


class KeepsChanged(Loop):
    def keeps(self, joints, timing):
        kept = super().keeps(joints, timing)
        return [True] + kept[1:] if any(kept) else kept


class BreaksGroup(Loop):
    def keeps(self, joints, timing):
        if self.mode != "following" or len(joints) != len(self.held):
            return super().keeps(joints, timing)
        return [checker.unchanged(held.joint, joint) for held, joint in zip(self.held, joints)]


class ForgetsOnError(Loop):
    def update(self, joints, **timing):
        try:
            return super().update(joints, **timing)
        except motion.Error:
            self.held = self.held[:-1]
            raise


class NamesShortList(Loop):
    def next(self, joints, timing):
        held, fresh = super().next(joints, timing)
        if isinstance(held, str) and held.joint and any(self.keeps(joints, timing)):
            return modes.Refusal(str(held), held.joint - 1), fresh
        return held, fresh


class SkipsOne(Loop):
    def stop(self, limits):
        old = self.held
        super().stop(limits)
        self.held = self.held[:-1] + old[-1:]


class RefusesGroupStop(Loop):
    def stop(self, limits):
        if self.mode == "following" and sum(modes.grouped(held.joint) for held in self.held) > 1 and limits[-1][0] > 0:
            refuse("NoLine")
        super().stop(limits)


class ReadsInputInStop(Loop):
    def update(self, joints, **timing):
        if self.mode == "stopping" and joints is None:
            refuse("InvalidInput")
        return super().update(joints, **timing)


class SaysDoneEarly(Loop):
    def answer(self, found):
        found = super().answer(found)
        return found._replace(finished=found.joints[0].finished) if isinstance(found, motion.JointsOutput) else found


class WrongZero(Loop):
    def answer(self, found):
        found = super().answer(found)
        if not isinstance(found, motion.JointsOutput):
            return found
        flipped = [one._replace(state=State(*(-0.0 if x == 0 else x for x in one.state))) for one in found.joints]
        return found._replace(joints=flipped)


class JerkOfCycleBefore(Loop):
    def answer(self, found):
        found = super().answer(found)
        if not isinstance(found, motion.JointsOutput):
            return found
        late = [one._replace(jerk=held.trajectory.jerk((held.count - 1) * self.cycle)) for one, held in zip(found.joints, self.held)]
        return found._replace(joints=late)


class SilentSpeed(Loop):
    def too_fast(self, held):
        return None


class DeafToTiming(Loop):
    def plan(self, joints, timing):
        return super().plan(joints, (0.0, False))


class TimesTheGroupAlone(Loop):
    def plan(self, joints, timing):
        least, whole = timing
        return modes.attempt(lambda: motion.plan_joints(joints, min_duration=least or None, cycle=self.cycle if whole else None))


class MissesANewTiming(Loop):
    def keeps(self, joints, timing):
        return super().keeps(joints, self.timing)


class PlansWithEveryMinimum(Loop):
    def keeps(self, joints, timing):
        return [False] * len(joints) if timing[0] else super().keeps(joints, timing)


class KeepsTheTimingOfAnError(Loop):
    def update(self, joints, min_duration=None, whole_cycles=False):
        try:
            return super().update(joints, min_duration, whole_cycles)
        except motion.Error:
            self.timing = min_duration or 0.0, whole_cycles
            raise


class JumpsWithTheCycle(Loop):
    def set_cycle(self, cycle):
        super().set_cycle(cycle)
        self.held = [one._replace(time=one.count * Fraction(cycle)) for one in self.held]


class BeginsAgainWithTheCycle(Loop):
    def set_cycle(self, cycle):
        super().set_cycle(cycle)
        self.held = [one._replace(count=0, time=Fraction(0)) for one in self.held]


class PlansWithTheCycle(Loop):
    def set_cycle(self, cycle):
        super().set_cycle(cycle)
        self.mode = "released" if self.mode == "following" else self.mode


class TakesEveryCycle(Loop):
    def set_cycle(self, cycle):
        self.cycle = cycle if math.isfinite(cycle) and cycle > 0 else self.cycle


class Sessions(unittest.TestCase):
    def setUp(self):
        for target, name, new in ((motion, "plan_joints", plan_joints), (motion, "stop", stop),
                                  (checker, "memory", lambda c: (c.mode, tuple(c.held), c.timing, c.cycle))):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def run_all(self, loop):
        seen = Counter()
        for n in range(150):
            checker.session(random.Random(n), loop, seen)
        return seen

    def test_the_model_passes(self):
        seen = self.run_all(Loop)
        for name in ("cycles", "stops", "refused stops", "releases", "kept beside a new plan", "InvalidInput", "group planned in motion", "SpeedLimit",
                     "cycle times", "cycle times in a stop", "new timing", "cycles with a timing"):
            self.assertGreater(seen[name], 0, name)

    def test_wrong_loops_are_refused(self):
        for loop in (PlansAll, KeepsChanged, BreaksGroup, ForgetsOnError, NamesShortList, SkipsOne, RefusesGroupStop, ReadsInputInStop,
                     SaysDoneEarly, WrongZero, JerkOfCycleBefore, SilentSpeed, DeafToTiming, TimesTheGroupAlone, MissesANewTiming, PlansWithEveryMinimum,
                     KeepsTheTimingOfAnError, JumpsWithTheCycle, BeginsAgainWithTheCycle, PlansWithTheCycle, TakesEveryCycle):
            with self.subTest(loop=loop.__name__), self.assertRaises(checker.Failure):
                self.run_all(loop)


class Unchanged(unittest.TestCase):
    JOINT = Joint((0.0, 0.5, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 8.0)

    def test_the_fields_that_are_read(self):
        same = checker.unchanged
        self.assertTrue(same(self.JOINT, self.JOINT._replace(target=(1.0, -0.0, 0.0))))
        for change in (dict(current=(0.1, 0.5, 0.0)), dict(target=(1.1, 0.0, 0.0)), dict(v_max=2.0), dict(a_max=2.0), dict(j_max=9.0),
                       dict(control="velocity"), dict(mode="line")):
            self.assertFalse(same(self.JOINT, self.JOINT._replace(**change)), change)
        speed = self.JOINT._replace(control="velocity")
        self.assertTrue(same(speed, speed._replace(target=(9.0, 0.0, 0.0), v_max=math.nan)))
        free = self.JOINT._replace(j_max=math.inf)
        self.assertTrue(same(free, free._replace(current=(0.0, 0.5, 3.0))))
        off = self.JOINT._replace(mode="off")
        self.assertTrue(same(off, off._replace(target=(math.nan,) * 3, v_max=-1.0, control="velocity")))
        self.assertFalse(same(off, off._replace(current=(0.0, 0.5, 1.0))))


if __name__ == "__main__":
    unittest.main()
