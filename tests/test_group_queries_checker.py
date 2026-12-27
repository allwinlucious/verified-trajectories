"""The checker of the questions about a joint of a group accepts the motion of the spec and refuses wrong answers."""
import contextlib
import io
import math
import random
import unittest
from collections import Counter
from fractions import Fraction as Q
from types import SimpleNamespace
from unittest.mock import patch

import check_group_queries as checker
import check_queries as one
from check_group_queries import ANSWERS, FIELDS, KINDS, LIMITS, OUTSIDE, check_jerk_limit, check_motion, cut, missing, motion, outside, owes, shared_legs, speeds_of


def shared(**changes):
    """Up to the speed 1/2, along, and back to rest in 4 s, at an acceleration of 1."""
    x = dict.fromkeys("down p0 v0 a0 pf vf af weight l0 l1 l2 l3 l4 h0 h1 h2 h3 h4 rp rv ra rvf raf".split(), Q(0))
    return {**x, "kind": 2, "t": Q(4), "j": Q(1), "num": Q(1), "den": Q(1), "pf": Q(1), "l0": Q(1, 2), **changes}


class Legs(unittest.TestCase):
    def test_to_a_level_and_back(self):
        legs = shared_legs(shared())
        self.assertEqual([(start, end) for start, end, _ in legs], [(0, Q(1, 2)), (Q(1, 2), Q(7, 2)), (Q(7, 2), 4)])
        self.assertEqual(one.at(legs[-1][2], Q(1, 2)), Q(1, 8) + Q(3, 2) + Q(1, 8))
        self.assertEqual(one.extremes(speeds_of(legs))[2], one.up((Q(1, 2), Q(0), Q(0))))

    def test_the_scale_of_a_line(self):
        whole, half = shared_legs(shared()), shared_legs(shared(den=Q(2)))
        self.assertEqual([[2 * c for c in leg[2]] for leg in half], [list(leg[2]) for leg in whole])

    def test_the_speed_jumps(self):
        legs = shared_legs(shared(kind=4, down=1, l0=Q(1, 4), v0=Q(3), rv=Q(3), pf=Q(-1)))
        self.assertEqual(legs, [(0, 4, (0, Q(-1, 4), 0, 0))])
        self.assertEqual(one.check_time(speeds_of(legs), Q(3), Q(0), (one.NEVER,), lambda: False), "never")

    def test_no_duration(self):
        for kind, v in ((4, Q(1)), (2, Q(-1))):
            legs = shared_legs(shared(kind=kind, t=Q(0), l0=Q(0), v0=Q(-1), vf=Q(1), pf=Q(0)))
            self.assertEqual({leg[2][1] for leg in legs}, {v})
            self.assertEqual(one.check_time(speeds_of(legs), Q(0), Q(0), (one.NEVER,), lambda: False), "never")

    def test_one_acceleration_to_the_end(self):
        self.assertEqual(len(shared_legs(shared(l0=Q(5), j=Q(2), pf=Q(16), rvf=Q(6)))), 3)  # 4 s would do for a gain of 8
        self.assertEqual(shared_legs(shared(l0=Q(2) ** 1000)), [(0, 4, (0, 0, Q(1, 2), 0))])

    def test_the_mix_has_the_switches_of_both(self):
        low, high = [(Q(-1), Q(1)), (Q(1), Q(2))], [(Q(1), Q(2)), (Q(-1), Q(1))]
        self.assertEqual(cut(low, high, Q(1, 4)), [(Q(-1, 2), 1), (Q(1), 1), (Q(1, 2), 1)])
        with self.assertRaises(ValueError):
            cut(low, [(Q(1), Q(1))], Q(0))


class Jerks(unittest.TestCase):
    """A motion from the acceleration 0 to 2 in 1 s, twice as far as its reference: that of tests/attacks/joint_modes/proofs/Jerks.antt."""

    def ramp(self):
        x = shared(kind=1, t=Q(1), l0=Q(1), raf=Q(1), num=Q(2))
        words = [x["kind"] | int(x["down"]) << 32, *(one.word(float(x[name])) for name in FIELDS)]
        trajectory = motion.GroupTrajectory.__new__(motion.GroupTrajectory)
        trajectory._raw = SimpleNamespace(row=0, flip=0, lead=0, words=[0] * 14 + words)
        return trajectory

    def check(self, j, others=(), v=5.0, start=(0.0, 1.0, 0.0), target=(3.0, 2.0, 2.0)):
        check_jerk_limit(self.ramp(), [motion.Joint(start, target, v, 4.0, j), *others], 0, Counter())

    def test_the_limit_is_exact(self):
        self.check(2.0)
        self.check(math.inf)
        rest = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        below = math.nextafter(2.0, 0)
        for j, how in ((1.0, {}), (below, {"start": (0.0, 0.0, 0.0)}), (below, {"target": (3.0, 0.0, 0.0)}), (below, {"others": [rest], "target": (3.0, 0.0, 0.0)}),
                       (2.0 - 1e-12, {"v": 1e9}), (below, {"v": 999999999.5}), (below, {"v": 0.5}), (below, {"start": (0.0, 1.0, 4.1)}), (below, {"start": (0.0, 4.0, 3.0)})):
            with self.subTest(j=j, how=how), self.assertRaisesRegex(ValueError, "past its limit"):
                self.check(j, **how)

    def test_the_start_and_the_target_in_motion_can_be_of_two_joints_of_the_group(self):
        ends = {"start": (0.0, 1.0, 0.0), "target": (3.0, 0.0, 0.0)}
        other = lambda mode: motion.Joint((0, 0, 0), (1, 1, 0), 3, 3, 3, mode=mode)
        self.check(math.nextafter(2.0, 0), [other("time")], **ends)
        with self.assertRaisesRegex(ValueError, "past its limit"):
            self.check(math.nextafter(2.0, 0), [other("independent")], **ends)

    def own(self):
        """An ordinary trajectory from rest to rest, whose jerk is 2."""
        tr = dict.fromkeys(one.NAMES, 0) | {"row": 4, "j": one.word(2.0), "w0": one.word(0.5)}
        return SimpleNamespace(_raw=SimpleNamespace(row=4, flip=0, lead=0, words=[tr[name] for name in one.NAMES[2:]]))

    def test_a_motion_of_its_own(self):
        joint = lambda j: motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, j)
        check_jerk_limit(self.own(), [joint(2.0)], 0, Counter())
        with self.assertRaisesRegex(ValueError, "past its limit"):
            check_jerk_limit(self.own(), [joint(1.0)], 0, Counter())

    def test_every_planned_motion_is_checked(self):
        # Each call of the library gives one motion, whose jerk is past every limit below 2, and nothing else is looked at.
        joints = [motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)] * 2
        given = ("position", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0)
        for kind in (self.ramp, self.own):
            with (self.subTest(kind.__name__),
                  patch.multiple(checker, FIXED=[joints], CRUISES=[], OUTSIDE=[given], check_motion=lambda *_: None, calls=lambda rng, n: [], special=lambda rng: joints,
                                 at_once=lambda rng: joints, single=lambda rng: given, open_single=lambda rng: given),
                  patch.object(motion, "plan", lambda *_, **__: kind()), patch.object(motion, "plan_joints", lambda group, **_: [kind() for _ in group])):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertFalse(checker.check(3, 1))
                for place in ("call 0, joint 0", "call 0, joint 1", "single joint 0", "single joint 1", "start outside"):
                    self.assertRegex(out.getvalue(), f"{place}: ValueError: the jerk 2.0 past its limit")

    def test_a_raise_is_1024_numbers(self):
        self.check(one.number(one.word(2.0) - 1024))
        self.check(math.nextafter(2.0, 0), v=math.inf)
        with self.assertRaisesRegex(ValueError, "past its limit"):
            self.check(one.number(one.word(2.0) - 1025))


class Times(unittest.TestCase):
    def test_wrong_times_are_refused(self):
        paces = speeds_of(shared_legs(shared()))
        check = lambda v, after, answer, held=False: one.check_time(paces, Q(v), Q(after), answer, lambda: held)
        at = lambda t: ("at", one.word(t))
        self.assertEqual(check(0.5, 0, at(0.5)), "at")
        self.assertEqual(check(1, 0, (one.NEVER,)), "never")
        self.assertEqual(check(1, 0, at(4.0), True), "the end")
        for v, after, answer, held in ((0.5, 0, at(3.0), False), (0.5, 0, (one.NEVER,), False), (1, 0, at(4.0), False),
                                       (1, 0, (one.NEVER,), True), (0.5, 0, (one.ERROR,), False)):
            with self.subTest(v=v, answer=answer), self.assertRaises(ValueError):
                check(v, after, answer, held)


class Asked:
    """A planned motion that answers as the library does: at rest, with or without a way back of 1 s to rest."""

    def __init__(self, lead, answers=None):
        word = lambda *numbers: [one.word(float(x)) for x in numbers]
        self._raw = SimpleNamespace(row=2, flip=0, words=[one.word(1.0) if name == "j" else 0 for name in one.NAMES[2:]], lead=2 * lead, down=1, way=word(0, 2, 0, 1, 0, 1))
        self.duration = self.recovery = float(lead)
        self.answers = answers

    def sample(self, t):
        return SimpleNamespace(p=0.0, v=0.0, a=0.0)

    def jerk(self, t):
        return 0.0

    def ask(self, name):
        if name != self.answers:
            raise motion.InvalidInput(name)
        return None

    extrema = lambda self: self.ask("extrema")
    phases = lambda self: self.ask("phases")
    first_time_at = lambda self, p, after=0.0: self.ask("position")
    first_time_at_speed = lambda self, v, after=0.0: self.ask("speed")


class WayBack(unittest.TestCase):
    OUT = ("position", 0.0, 2.0, 0.0, 1.5, 1.0, 0.0, 1.0, 1.0, math.inf)

    def test_the_questions_have_to_be_refused(self):
        check_way = lambda *how: check_motion(random.Random(1), Asked(*how), self.OUT, Counter())
        check_way(True)
        for answered in ("extrema", "phases", "position", "speed"):
            with self.subTest(answered), self.assertRaisesRegex(ValueError, "answered"):
                check_way(True, answered)

    def test_a_way_back_exactly_from_outside(self):
        within = *self.OUT[:2], 1.0, *self.OUT[3:]
        for lead, given in ((True, within), (False, self.OUT)):
            with self.subTest(lead=lead), self.assertRaisesRegex(ValueError, "way back from a start"):
                check_motion(random.Random(1), Asked(lead), given, Counter())
        with self.assertRaisesRegex(ValueError, "way back from a start"):  # a joint that is off stays where it is
            check_motion(random.Random(1), Asked(True), self.OUT, Counter(), True)

    def test_the_rule_for_a_start_outside(self):
        for given in OUTSIDE:
            self.assertTrue(outside(given), given)
        inf = math.inf
        for given in (("position", 0, 1.0 + 1e-13, 0, 1, 0, 0, 1.0, 1, 1), ("velocity", 0, 9.0, 1.0, 0, 0, 0, 1, 1.0, 1),
                      ("position", 0, 9.0, 1.0, 1, 0, 0, inf, 1.0, 1.0), ("position", 0, 0.5, 9.0, 1, 0, 0, inf, inf, 1.0),
                      ("position", 0, 2.0, 0, 1, 0, 0, 1.0, 0.0, 1.0)):
            self.assertFalse(outside(given), given)


class Runs(unittest.TestCase):
    def test_a_run_that_checked_nothing_fails(self):
        self.assertTrue(missing({("refused", ""): 900}, 100))
        full = {(kind, answer): 100 for kind in KINDS for answer in ANSWERS} | {(limit, "motions"): 1 for limit in LIMITS}
        self.assertEqual(missing(full, 100), [])
        for gone in (KINDS[3], ANSWERS[4], LIMITS[2]):
            self.assertEqual(len(missing({key: n for key, n in full.items() if gone not in key}, 100)), 1)

    def test_never_is_wrong_at_the_target_of_a_planned_motion(self):
        # Row 2, from 1 on to 3/2 at the speed 1, which ends a quarter short of its target: only a jump would explain it.
        tr = dict.fromkeys(one.NAMES, 0) | {"row": 2, "j": one.word(1.0), "w1": one.word(0.25)}
        tr |= {"p0": one.word(1.0), "pf": one.word(1.5), "v0": one.word(1.0), "vf": one.word(1.0)}
        self.assertFalse(one.near(tr, one.legs(tr)))
        self.assertTrue(owes(("position", 1.0, 1.0, 0.0, 1.5, 1.0, 0.0, 1.0, 1.0, float("inf")), tr, one.legs(tr)))


if __name__ == "__main__":
    unittest.main()
