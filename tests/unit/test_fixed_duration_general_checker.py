"""The checker of rattle/fixed_duration_general accepts right answers and refuses wrong ones."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_fixed_duration_general import IMPOSSIBLE, INVALID, check_line, fixed_cases
from common import sign

ONES = (1.0, 1.0, 1.0)
MOVE = (1.75, 0.0, 0.0, 0.0, 0.0, *ONES)                   # from rest to rest; half the acceleration goes 1.5 in 4 s
LEAST, MOST = (-1, 3, 1.0, 1.0, 0.0, 0.0), (1, 3, 1.0, 1.0, 0.0, 0.0)   # in 4 s these end at -2 and at 2
RAMP = (1 / 6, 0.0, 0.0, 0.5, 1.0, *ONES)                  # one ramp of the jerk 1, in 1 s: the only motion that short
RAMP_LEAST, RAMP_MOST = (-1, 0, 0.0, 1.0, 0.0, 0.0), (1, 0, 1.0, -1.0, 0.0, 0.0)   # 1 / 6 is rounded, so there is no middle
EXACT = (4.5, 0.0, 0.0, 4.5, 3.0, 9.0, 9.0, 1.0)           # the same in 3 s, with numbers that are exact
NONE = (-1, 3, 0.0, 0.0, 0.0, 0.0), (1, 3, 0.0, 0.0, 0.0, 0.0)            # a middle that takes no time
HOLD = (1 / 16, 0.0, 0.5, 0.25, 0.5, *ONES)                # the acceleration 1/2 for 1/2 s: too short to remove it first
HOLD_LEAST, HOLD_MOST = (-1, 0, -0.5, 0.5, 0.0, 0.0), (1, 0, 0.5, -0.5, 0.0, 0.0)
BIG = (9e8, 9e8, 9e8)
SMALL = {
    "never moves": (1e-5, 0.0, 0.0, 0.0, 0.0, *BIG),
    "never moves, a tiny distance": (1e-12, 0.0, 0.0, 0.0, 0.0, *BIG),
    "moves the wrong way": (-1e-5, 0.0, 0.0, 0.0, 0.0, *BIG),
    "ignores a change of speed": (5e-6, 0.0, 0.0, 1e-5, 0.0, *BIG),
    "ignores a change of speed while moving": (1.0, 1.0, 0.0, 1.00001, 0.0, *BIG),
    "ignores the distance while moving": (1.00001, 1.0, 0.0, 1.0, 0.0, *BIG),
}
HUGE = 536870912.0
RAMPS = {                                                  # the end accelerations are gone within a few milliseconds
    "0.85 m": ((0.85, -16.0, 131072.0, 5e-5, 0.0, HUGE, HUGE, HUGE), 7000.0),
    "0.36 m": ((0.36, -1.0, 32768.0, 2.5e-5, 0.0, HUGE, HUGE, HUGE), 7000.0),
    "50 nm in 10 s": ((5e-8, -0.0625, 8192.0, 0.0, 0.0, HUGE, HUGE, HUGE), 10.0),
    "the acceleration at the end": ((-0.85, 0.0, 0.0, 16.0, 131072.0, HUGE, HUGE, HUGE), 7000.0),
}
GAP = (0.0, 0.0, 0.5, 0.0, 0.5, *ONES)                     # back to the same state: at once, or not until much later


def answer(joint, t, m, low, high, p=None):
    return check_line((*joint, t), ["ok", *map(repr, (joint[6] if p is None else p, m, *low, *high))])


def error(joint, t, status):
    return check_line((*joint, t), [status])


class Checker(unittest.TestCase):
    def refuses(self, why, call, *args):
        with self.assertRaisesRegex(AssertionError, why):
            call(*args)

    def test_signs_are_exact(self):
        self.assertEqual(sign(0, 1, 8, -2, 2), 0)                              # sqrt 8 = 2 sqrt 2
        self.assertEqual(sign(-5, 1, 4, 1, 9), 0)
        self.assertEqual(sign(Q(-1, 10**99), 1, 8, -2, 2), -1)
        self.assertEqual(sign(Q(1, 10**99), -1, 8, 2, 2), 1)
        for p in range(-4, 5):
            for q in (-2, 0, 1):
                for r in (-1, 0, 3):
                    about = p + q * math.sqrt(2) + r * math.sqrt(3)
                    self.assertEqual(sign(p, q, 2, r, 3), (about > 0) - (about < 0), (p, q, r))

    def test_refuses_wrong_programs_on_small_moves_under_large_limits(self):
        """The allowed errors are shares of the motion. As shares of the limits they let all of these pass."""
        still = (-1, 4, 0.0, 0.0, 0.0, 0.0), (1, 4, 0.0, 0.0, 0.0, 0.0)
        for name, joint in SMALL.items():
            for p in (9e8, 1.0, 1e-3, *(joint[0] * k for k in (32.0, 8.0, 1.0) if joint[0] > 0), 1e-20, 1e-100):
                with self.subTest(name, p=p):
                    self.refuses("end speed|misses the target|half the limit would do|no middle takes this long", answer, joint, 1.0, 0.0, *still, p)
            with self.subTest(name, answer="refuses"):
                self.refuses("refused a duration", error, joint, 1.0, IMPOSSIBLE)

    def test_refuses_wrong_programs_on_long_cruises_under_a_large_jerk_limit(self):
        """Shares of P T and P T² alone are larger than the whole motion here, and let the first two of these pass."""
        still = (-1, 4, 0.0, 0.0, 0.0, 0.0), (1, 4, 0.0, 0.0, 0.0, 0.0)
        limits, t = (1.0, 9.9e8, 9.9e8), 7000.0
        far, reached = (8400.0, 0.0, 0.0, 0.0, 0.0, *limits), (6999.9, 0.0, 0.0, 0.0, 0.0, *limits)
        for p in (9.9e8, 3e7, 3e4, 1.0, 1e-3):
            with self.subTest(p=p):
                self.refuses("misses the target", answer, far, t, 1.0, *still, p)
                self.refuses("misses the target", answer, reached, t, 1.0, *still, p)
        full = math.sqrt(9.9e8)                            # the switches of a cruise at about the speed limit
        cruise = (-1, 4, full, full, 0.0, 0.0), (1, 4, full, full, 0.0, 0.0)
        self.refuses("misses the target|speed limit", answer, (7280.0, *far[1:]), t, 1.0, *cruise, 3.09375e7)
        self.assertEqual(error(far, t, IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(error((7000.0, *far[1:]), t, IMPOSSIBLE), IMPOSSIBLE)
        self.refuses("refused a duration", error, reached, t, IMPOSSIBLE)

    def test_the_acceleration_of_an_answer_is_needed(self):
        joint = (1.0, 0.0, 0.0, 0.0, 0.0, 9.0, 9.0, 1.0)   # in 4 s an acceleration of 1/3 is enough
        self.refuses("half the limit would do", answer, joint, 4.0, 0.75, LEAST, MOST, 1.0)
        self.refuses("more than the jerk limit", answer, joint, 4.0, 0.75, LEAST, MOST, 8.5)
        self.refuses("acceleration limit", answer, joint, 4.0, 0.75, LEAST, MOST, 0.5)
        self.refuses("not a limit", answer, joint, 4.0, 0.75, LEAST, MOST, 9.5)
        self.refuses("not a limit", answer, joint, 4.0, 0.75, LEAST, MOST, 0.0)
        self.refuses("not a limit", answer, joint, 4.0, 0.75, LEAST, MOST, math.nan)

    def test_accepts_right_answers(self):
        self.assertEqual(answer(MOVE, 4.0, 0.9375, LEAST, MOST), "ok")
        self.assertEqual(answer((2.0, *MOVE[1:]), 4.0, 1.0, LEAST, MOST), "ok")
        self.assertEqual(answer(RAMP, 1.0, 1.0, RAMP_LEAST, RAMP_MOST), "ok")
        self.assertEqual(answer(RAMP, 1.0, 0.0, RAMP_LEAST, RAMP_MOST), "ok")
        self.assertEqual(answer(EXACT, 3.0, 0.0, *NONE, 2.0**-400), "ok")
        self.refuses("misses the target", answer, RAMP, 1.0, 0.0, *NONE, 2.0**-400)
        self.assertEqual(error((3.0, *MOVE[1:]), 4.0, IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(error(RAMP, 0.99, IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(error(GAP, 1.0, IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(error(MOVE, -1.0, INVALID), INVALID)

    def test_refuses_wrong_motions(self):
        change = lambda row, place, x: (*row[:place], x, *row[place + 1:])
        wrong = {
            "weight": (1.5, LEAST, MOST),
            "misses the target": (0.9374999, LEAST, MOST),
            "malformed row": (0.9375, MOST, MOST),
            "acceleration limit": (0.9375, LEAST, change(MOST, 2, 1.0000001)),
            "end speed": (0.9375, LEAST, change(MOST, 2, 0.9999)),
            "negative time": (0.9375, LEAST, change(MOST, 5, 0.1)),
            "a hold is given twice": (0.9375, LEAST, change(MOST, 4, 0.1)),
        }
        for why, parts in wrong.items():
            with self.subTest(why):
                self.refuses(why, answer, MOVE, 4.0, *parts)
        self.refuses("malformed row", answer, MOVE, 4.0, 0.9375, LEAST, change(MOST, 3, math.nan))
        self.refuses("misses the target", answer, (0.0, *MOVE[1:]), 4.0, 0.9375, LEAST, MOST)    # another target
        self.refuses("speed limit", answer, (1.0, 0.0, 0.0, 0.0, 0.0, 0.9, 1.0, 1.0), 4.0, 0.75, LEAST, MOST)
        self.refuses("malformed answer", check_line, (*MOVE, 4.0), ["ok", "0.75"])

    def test_refuses_a_program_that_never_moves(self):
        self.refuses("misses the target", answer, MOVE, 4.0, 0.5, *NONE)

    def test_refuses_a_program_that_only_removes_the_end_accelerations(self):
        """Then it stands still. An error that is a share of P T² with P at least |a0| let these pass, 0.85 m off."""
        for name, (joint, t) in RAMPS.items():
            whole = [(s, 1, *(max(0.0, s * x) for x in (joint[2], -joint[4])), 0.0, 0.0) for s in (-1, 1)]
            for p in (HUGE, 2 * max(joint[2], joint[4]), max(joint[2], joint[4]), 1.0, 1e-3, 1e-6, 1e-9, 1e-15, 1e-100):
                with self.subTest(name, p=p, form="apart"):
                    self.refuses("misses the target|end speed|half the limit would do|no middle takes this long", answer, joint, t, 0.0,
                                 (-1, 4, 0.0, 0.0, 0.0, 0.0), (1, 4, 0.0, 0.0, 0.0, 0.0), p)
                if p >= max(joint[2], joint[4]):
                    with self.subTest(name, p=p, form="whole"):
                        self.refuses("there is a middle|half the limit would do|misses the target", answer, joint, t, 0.0, *whole, p)
            with self.subTest(name, answer="refuses"):
                self.refuses("refused a duration", error, joint, t, IMPOSSIBLE)

    def test_refuses_a_limit_that_the_solver_halves_again(self):
        """The target is just beyond reach, so no motion ends exactly there, and the change of the speed is within the error for a large P."""
        past, one = 2.0**-44, (-1, 4, 0.0, 0.0, 0.0, 0.0)
        joint = (1 + past, 1.0, 0.0, 1 - past, 0.0, *ONES)
        self.refuses("half the limit would do", answer, joint, 1.0, 0.0, one, (1, *one[1:]), 1.0)
        self.refuses("there is a middle|half the limit would do", answer, joint, 1.0, 0.0, (-1, 1, *one[2:]), (1, 1, *one[2:]), 1.0)

    def test_refuses_a_whole_motion_where_the_solver_has_a_middle(self):
        """The target is just beyond the reach of a middle. This removes a0 and then keeps the speed 1."""
        joint = (8.47916666666715, 0.875, 0.5, 1 - 2.0**-43, 0.0, *ONES)
        self.refuses("there is a middle", answer, joint, 8.5, 0.0, (-1, 1, 0.0, 0.0, 0.0, 0.0), (1, 1, 0.5, 0.0, 0.0, 0.0), 0.5)
        # Further off a middle misses the target and a whole motion does not: what the spec leaves open.
        band = (8.47916666666849, *joint[1:])
        self.assertEqual(answer(band, 8.5, 0.0, (-1, 1, 0.0, 0.0, 0.0, 0.0), (1, 1, 0.5, 0.0, 0.0, 0.0), 0.5), "ok")
        # That can be far off: a middle gets to about 8.06, and a whole motion can keep a0 for a while. Both rows end at the speed 1.
        far = (8.15, 0.5, 0.5, 1 - 2.0**-43, 0.0, *ONES)
        rows = (-1, 1, 0.0, 0.5, 0.0, 0.25), (1, 1, 0.5, 0.0, 0.75, 0.0)
        self.assertEqual(answer(far, 8.5, 0.9651340996168584, *rows, 0.5), "ok")

    def test_the_form_of_an_answer(self):
        whole = (-1, 0, *LEAST[2:]), (1, 0, *MOST[2:])
        self.refuses("there is a middle", answer, MOVE, 4.0, 0.9375, *whole)
        self.refuses("two forms", answer, MOVE, 4.0, 0.9375, LEAST, whole[1])
        self.refuses("malformed row", answer, MOVE, 4.0, 0.9375, (-1, 6, *LEAST[2:]), (1, 6, *MOST[2:]))
        self.assertEqual(answer(HOLD, 0.5, 0.5, HOLD_LEAST, HOLD_MOST, 0.5), "ok")
        self.refuses("half the limit would do", answer, HOLD, 0.5, 0.5, HOLD_LEAST, HOLD_MOST)
        self.refuses("no time for a middle", answer, HOLD, 0.5, 0.5, (-1, 3, *HOLD_LEAST[2:]), (1, 3, *HOLD_MOST[2:]))

    def test_an_edge_next_to_the_beginning_of_the_step(self):
        # Durations are possible up to 2 - 2 sqrt(1 - 2**-400), which is after 2**-400 by only 2**-802. Their motions go 2**-801.
        joint, t = (2.0**-801, 0.0, 1.0, 2.0**-400, 1.0, 2.0, 2.0, 1.0), math.nextafter(2.0**-400, 1.0)
        self.refuses("refused a duration", error, joint, t, IMPOSSIBLE)
        self.assertEqual(error((0.0, *joint[1:]), t, IMPOSSIBLE), IMPOSSIBLE)

    def test_refuses_wrong_refusals(self):
        self.refuses("refused a duration", error, MOVE, 4.0, IMPOSSIBLE)
        self.refuses("refused a duration", error, (2.0, *MOVE[1:]), 4.0, IMPOSSIBLE)
        self.refuses("refused a duration", error, RAMP, 1.0, IMPOSSIBLE)
        self.refuses("refused a duration", error, GAP, 0.0, IMPOSSIBLE)
        self.refuses("the input is valid", error, MOVE, 4.0, INVALID)
        self.refuses("the input is invalid", error, MOVE, math.nan, IMPOSSIBLE)
        self.refuses("the input is invalid", answer, MOVE, math.nextafter(7000.0, 8000.0), 0.75, LEAST, MOST)
        self.refuses("malformed error", error, MOVE, 4.0, "ErrorOther")

    def test_a_duration_inside_the_step_counts(self):
        # From rest to the speed 1/2 takes at least sqrt(2), which is no binary64 number: the next one must answer.
        after = 1.4142135623730951
        joint = (after / 4, 0.0, 0.0, 0.5, 0.0, *ONES)
        self.refuses("refused a duration", error, joint, after, IMPOSSIBLE)
        self.assertEqual(error(joint, math.nextafter(after, 0), IMPOSSIBLE), IMPOSSIBLE)

    def test_cases_repeat(self):
        self.assertEqual(repr(fixed_cases(200, 3)), repr(fixed_cases(200, 3)))


if __name__ == "__main__":
    unittest.main()
