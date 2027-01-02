"""tests/checks/check_library_limits.py refuses wrong motions of groups with limits per direction, and wrong commands of the loops."""
import random
import struct
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_library_limits as checker  # noqa: E402
from motion import Joint, State  # noqa: E402
from motion.queries import Phase  # noqa: E402


class Motion:
    """From `start` on, a list of (length, jerk). From its end on it stays at `end`, by default where the phases lead."""

    def __init__(self, start, pieces, end=None):
        self.start, self.pieces, self.duration = State(*start), pieces, float(sum(length for length, _ in pieces))
        self.end = State(*end) if end else self.at(self.duration)

    def at(self, t):
        """The exact state, each number rounded toward zero as the library does."""
        t, (p, v, a) = Q(t), map(Q, self.start)
        for length, jerk in self.pieces:
            u, j = min(t, Q(length)), Q(jerk)
            p, v, a, t = p + v*u + a*u*u/2 + j*u**3/6, v + a*u + j*u*u/2, a + j*u, t - u
        return State(*map(checker.questions.toward_zero, (p, v, a)))

    def sample(self, t):
        return self.at(t) if t < self.duration else self.end

    def phases(self):
        out, start = [], 0.0
        for length, jerk in self.pieces:
            out.append(Phase(start, length, jerk, *self.at(start)))
            start += length
        return out

    def legs(self):
        """What the words of a motion of the library say, in fractions: (start, end, the cubic of the position)."""
        out, start, (p, v, a) = [], Q(0), map(Q, self.start)
        for t, j in ((Q(length), Q(jerk)) for length, jerk in self.pieces):
            out.append((start, start + t, (p, v, a/2, j/6)))
            p, v, a, start = p + v*t + a*t*t/2 + j*t**3/6, v + a*t + j*t*t/2, a + j*t, start + t
        return out


class Plan(list):
    cycles = None


SPEED = Joint((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), 2.0, 1.0, 1.0, "velocity", "time", -2.0, -0.5)
RIGHT = [(1.0, 1.0), (1.0, -1.0)]                                    # up to the speed 1 in 2 s, the least time
STILL = SPEED._replace(target=(0.0, 0.0, 0.0))


class Returns(unittest.TestCase):
    def test_uncapped_ramp_crosses_the_opposite_speed_limit(self):
        # A two-second ramp and a 1.25 s hold reach (-0.5, 2). Taking away the acceleration reaches 1.5.
        for sign in (1, -1):
            hi, lo, up, down = (1.4999999999999998, -0.5, 2., -1.) if sign == 1 else (0.5, -1.4999999999999998, 1., -2.)
            c = Joint((0., -5.*sign, 0.), (0., 0., 0.), hi, up, 1., v_min=lo, a_min=down)._asdict()
            raw = checker.motion._Trajectory(lead=1, down=int(sign < 0))
            raw.way[:] = struct.unpack("<6Q", struct.pack("<6d", *c["current"], 1., 2., 1.25))
            with self.assertRaisesRegex(ValueError, "acceleration bound"):
                checker.check_position_return(c, checker.motion.Trajectory(raw))


class Groups(unittest.TestCase):
    def arrive(self, joints, motions, least=None, own=None):
        with patch.object(checker.motion, "plan_joints", lambda *_: Plan(motions)), patch.object(checker.motion, "plan", lambda *_, **__: own), \
             patch.object(checker.questions, "legs_of", Motion.legs):
            return checker.arrive(random.Random(1), joints, None, least)

    def refused(self, why):
        return self.assertRaisesRegex(ValueError, why)

    def test_the_right_motions(self):
        right = Motion(SPEED.current, RIGHT)
        for least in (None, 2.0):
            self.assertEqual(self.arrive([SPEED, SPEED], [right, right], least), "time velocity")
        self.assertEqual(self.arrive([SPEED, STILL], [right, Motion(STILL.current, [])], own=right), "alone")
        self.assertEqual(self.arrive([STILL, STILL], [Motion(STILL.current, [])]*2), "at rest at the target")

    def test_no_motion_only_at_the_target(self):
        joints, _ = checker.directed_group(random.Random(0))
        with patch.object(checker.motion, "plan_joints", lambda *_: Plan(Motion(one.current, []) for one in joints)):
            good, why = checker.one_group(0)
        self.assertIsNone(good)
        self.assertIn("no motion for a joint that has to move", why)
        right, none = Motion(SPEED.current, RIGHT), Motion(SPEED.current, [])
        steady = SPEED._replace(current=(0.0, 1.0, 0.0))
        self.assertEqual(self.arrive([steady, steady], [Motion(steady.current, [])]*2), "in motion at the target")
        self.assertEqual(self.arrive([STILL, steady], [Motion(one.current, []) for one in (STILL, steady)]), "in motion at the target")
        for joints, motions, least in (([SPEED, SPEED], [right, none], None), ([steady, steady], [Motion(steady.current, [])]*2, 1.0),
                                       ([SPEED, steady], [right, Motion(steady.current, [])], None)):
            with self.refused("no motion for a joint that has to move"):
                self.arrive(joints, motions, least)
        with self.refused("a motion of a joint that stands"):
            self.arrive([SPEED, STILL], [right, Motion(STILL.current, [(2.0, 0.0)])])
        with self.refused("not one motion for each joint"):
            self.arrive([SPEED, SPEED], [right])
        with self.refused("another start"):
            self.arrive([STILL, STILL], [Motion((0.0, 0.5, 0.0), [])]*2)

    def test_the_jerk_keeps_its_limit(self):
        fast = Motion(SPEED.current, [(0.5, 2.0), (0.5, -2.0)]*2)    # keeps every other limit, and ends on target
        with self.refused("a phase past the jerk limit"):
            self.arrive([SPEED, SPEED], [fast, fast], 2.0)
        short = Motion(SPEED.current, RIGHT)
        whole = short.phases()
        short.phases = lambda: whole[:1]
        with self.refused("phases that leave a gap"):
            self.arrive([SPEED, SPEED], [short, short])
        jump = Motion(SPEED.current, RIGHT)
        first, second = whole
        for name, why in (("a", "acceleration"), ("v", "speed"), ("p", "position")):
            jump.phases = lambda name=name: [first, second._replace(**{name: getattr(second, name) + 1e-6})]
            with self.refused(f"another {why} than the phase has"):
                self.arrive([SPEED, SPEED], [jump, jump])

    def test_the_samples_are_those_of_the_phases(self):
        told = Motion(SPEED.current, [(1.0, 0.0), *RIGHT])
        self.assertEqual(self.arrive([SPEED, SPEED], [told, told], 3.0), "time velocity")
        # Eight short phases of twice the jerk limit come back to the state that the phases have, before 3/16 s.
        pulse = Motion(SPEED.current, [(1/32, 0.0), *((1/64, jerk) for jerk in (2.0, -2.0, -2.0, 2.0, -2.0, 2.0, 2.0, -2.0)), (27/32, 0.0), *RIGHT])
        for k in range(17):
            for x, y in zip(pulse.at(k*3/16), told.at(k*3/16)):
                self.assertAlmostEqual(x, y, 15)
        # Outside them the samples are exactly those of the phases, so only a time between 1/32 s and 5/32 s shows the pulse.
        pulse.phases, pulse.sample = told.phases, lambda t: pulse.at(t) if 1/32 < t < 5/32 else told.sample(t)
        with self.refused("another acceleration than the phase has"):
            self.arrive([SPEED, SPEED], [pulse, pulse], 3.0)
        fast = Motion(SPEED.current, [(0.5, 2.0), (0.5, -2.0)]*2)
        fast.phases = Motion(SPEED.current, RIGHT).phases
        with self.refused("than the phase has"):
            self.arrive([SPEED, SPEED], [fast, fast], 2.0)

    def test_a_joint_that_moves_alone(self):
        right, none = Motion(SPEED.current, RIGHT), Motion(STILL.current, [])
        with self.refused("not the motion of `plan`"):
            self.arrive([SPEED, STILL], [Motion(SPEED.current, [(1.0, 1.0), (0.5, 0.0), (1.0, -1.0)]), none], own=right)
        fast = Motion(SPEED.current, [(0.5, 2.0), (0.5, -2.0)]*2)
        with self.refused("a phase past the jerk limit"):
            self.arrive([SPEED, STILL], [fast, none], own=fast)


class States(unittest.TestCase):
    def test_states_that_belong_together(self):
        """The bounds are those of the largest error of the trapezoid rule, which a jerk that changes its sign half way attains."""
        one = SPEED._replace(j_max=3.0)
        for pieces in ([(0.25, 3.0)], [(0.125, 3.0), (0.125, -3.0)], [(0.125, -3.0), (0.125, 3.0)], [(0.25, 0.0)]):
            way = Motion((1.0, -2.0, 0.5), pieces)
            checker.joined(one, way.start, way.end, 0.25)
        before, (p, v, a) = way.start, way.end
        for after, why in (((p, v, a + 0.7501), "jerk"), ((p, v + 0.047, a), "speed"), ((p + 0.004, v, a), "position")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                checker.joined(one, before, State(*after), 0.25)

    def test_the_loops_check_every_command(self):
        class Controller:
            def __init__(self, cycle):
                self.cycle = cycle

            def update(self, current, target, v_max, a_max, j_max, *_, **__):
                state = Motion(current, [(self.cycle, 1.01*j_max)]).end
                return SimpleNamespace(state=state, finished=False)

        with patch.object(checker.motion, "Controller", Controller), patch.object(checker, "directed_group", lambda _: ([SPEED], None)):
            for loop in (checker.directed_loops, checker.directed_groups_followed):
                with self.subTest(loop.__name__), self.assertRaisesRegex(ValueError, "the jerk is past its limit"):
                    loop(random.Random(1), 1)

    def test_a_loop_that_reads_a_written_out_limit(self):
        class Controller:
            off = {}

            def __init__(self, cycle):
                pass

            def update(self, *_, v_min=None, **__):
                fields = dict(state=State(0.0, 0.0, 0.0), finished=False, new_calculation=False, time=0.0, jerk=1.0)
                return SimpleNamespace(**(fields if v_min is None else {**fields, **self.off}))

            def stop(self, **_):
                pass

        with patch.object(checker.motion, "Controller", Controller):
            self.assertEqual(checker.written_out(random.Random(1), 2), 400)
            for off in (dict(state=State(0.0, 0.0, 5e-324)), dict(finished=True), dict(new_calculation=True), dict(time=-0.0), dict(jerk=0.0)):
                Controller.off = off
                with self.subTest(off), self.assertRaisesRegex(ValueError, "a loop with -v_max and -a_max"):
                    checker.written_out(random.Random(1), 2)

    def test_limits_that_must_change_nothing(self):
        def refuses(when):
            def call(*_, v_max, v_min=None, **__):
                raise checker.motion.TrajectoryDuration() if when(v_max, v_min) else checker.motion.NoMotion()
            return call

        given = dict(current=(0.0, 0.0, 0.0), target=(0.0, 1.0, 0.0), v_max=1.0, a_max=1.0, j_max=1.0, control="velocity", v_min=-0.5, a_min=-1.0)
        with patch.object(checker.motion, "plan", refuses(lambda hi, lo: False)):
            self.assertEqual(checker.directed(given), "the same limits in both directions")
        with patch.object(checker.motion, "plan", refuses(lambda hi, lo: lo not in (None, -hi))), self.assertRaisesRegex(ValueError, "a speed limit that is not read"):
            checker.directed(given)
        for name, call in (("plan", lambda: checker.directed(given)), ("stop", lambda: checker.directed_stops(60, 7))):
            with self.subTest(name), patch.object(checker.motion, name, refuses(lambda hi, lo: lo == -hi)), self.assertRaisesRegex(ValueError, "-v_max and -a_max"):
                with patch.object(checker.velocity, "stop_cases", lambda *_: [("", (0.0, 0.0, -1.0, 1.0, -2.0, 2.0, 4.0))]):
                    call()


if __name__ == "__main__":
    unittest.main()
