"""The checker of the questions about a joint of a group accepts the motion of the spec and refuses wrong answers."""
import unittest
from fractions import Fraction as Q

import check_queries as one
from check_group_queries import ANSWERS, KINDS, LIMITS, cut, missing, owes, shared_legs, speeds_of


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
