"""Cases and an exact checker for rattle/moving_axes_general (spec/fixed-duration-general.md).

    python tests/check_moving_axes_general.py cases [N [SEED]] > build/moving_general.txt
    python tests/check_moving_axes_general.py check CASES RESULTS [EXACT]       EXACT from moving_axes_general_cli --exact < CASES
    python tests/check_moving_axes_general.py sync CASES > build/moving_general_sync.txt    the moves, for oracle/ruckig
    python tests/check_moving_axes_general.py against CASES RESULTS RUCKIG

The motions of an answer are checked by check_fixed_duration_general.py. That no common duration is earlier is shown on
fractions: the durations up to the word before the answer are cut into intervals, on each of which one joint has no
motion to its target. For that the reach of the joint is bounded on the whole interval from its ends and its derivative,
so neither samples nor the argument of the program (which durations can't be skipped) are part of the check.

EXACT says for each answered case how many questions the enclosures leave to the exact numbers, at the answer and at two durations
before it. No contract limits that: a program whose enclosures never tell would answer the same and only be slow.
"""
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q

import check_fixed_duration_general as one
from common import INVALID, rows, sign

TOO_LONG = "ErrorTrajectoryDuration"
BITS = 420                                                 # of the square roots, after the leading one or the point
DEEP = 2600                                                # halvings of an interval before the check gives up
MOST_EXACT = 0.02                                          # the largest share of questions that may need the exact numbers


# --- one direction of a joint, blocked on a whole interval -------------------------------------------------

def root(x):
    """Fractions around the square root of x, equal if it is one of the fractions."""
    bits = BITS + max(0, x.denominator.bit_length() - x.numerator.bit_length()) // 2 if x else BITS
    low = Q(math.isqrt((x.numerator << 2 * bits) // x.denominator), 1 << bits)
    return (low, low) if low * low == x else (low, low + Q(1, 1 << bits))


class Direction:
    """How far one direction gets, in the units of `side`."""

    def __init__(self, joint, down):
        self.s = one.side(joint, down)
        self.l, self.r, self.b, self.f, self.v, self.a, self.e = self.s
        self.j = Q(joint[7])
        self.d = (-1 if down else 1) * Q(joint[0]) * self.j ** 2
        self.g = self.r - self.l
        self.edges = one.edges(self.s)
        self.ramps = [self.ramp(self.v - self.l), self.ramp(self.v - self.r)]
        # The level whose top speed is the limit, rounded up.
        room = self.v - self.r
        self.cap = root(room)[1] if room <= self.a ** 2 else room / self.a

    def ramp(self, gain):
        """The least time of a speed gain, rounded down."""
        return 2 * root(gain)[0] if gain <= self.a ** 2 else gain / self.a + self.a

    def levels(self, whole):
        """Fractions around the level of a motion whose ramps take this time together."""
        g, a = self.g, self.a
        if whole == 0:
            return Q(0), Q(0)
        x = whole / 2
        if x * x + g <= 2 * a * x:
            z = (x - g / x) / 2
            return z, z
        q = a * whole - g
        if q <= 4 * a * a:
            low, high = root(q)
            return low - a, high - a
        k = (q / 2 - 2 * a * a) / a
        return a + k, a + k

    def gain(self, y):
        return y * y if y <= self.a else self.a * y

    def impossible(self, low, high):
        """No duration of the interval has a motion with this change of state."""
        if len(self.edges) == 1:
            return not one.reaches(self.edges[0], high)
        first, (p, q, x, _), again = self.edges
        return not one.reaches(first, high) or sign(p - low, q, x) < 0 and not one.reaches(again, high)

    def first(self, w1, w2):
        """At least how far any motion gets whose ramps and cruise take a time in [w1, w2]."""
        y1, y2 = self.levels(w1)[0], self.levels(w2)[1]
        ends = []
        if y2 >= self.cap:                                 # with a cruise: longer is further
            s, t = self.ramps
            ends.append((2 * self.v * w2 - (self.v - self.l) * s - (self.v - self.r) * t) / 2)
        if y1 <= self.cap:
            y2 = min(y2, self.cap)
            most = self.r + max(self.gain(y1), self.gain(y2)) + self.r
            least = min(max(y1, Q(0)), y2)
            ends.append((max(most * w1, most * w2) - self.g * self.ramp(self.g + self.gain(least))) / 2)
        return max(ends) - self.e

    def slopes(self, w1, w2):
        """Bounds of the derivative of the reach: r + y^2 + y p / 2 for a level y up to a and its peak p, r + a^2 / 2 + a y
        above, and v in a cruise."""
        y1, y2, a = self.levels(w1)[0], self.levels(w2)[1], self.a
        out = [self.v] if y2 >= self.cap else []
        low, high = y1, min(y2, a, max(self.cap, y1))
        if low <= high:
            squares = low * low, high * high
            least = Q(0) if low <= 0 <= high else min(squares)
            peaks = [min(a, root(self.g + x)[i]) for i, x in enumerate((least, max(squares)))]
            products = [y * p for y in (low, high) for p in peaks]
            out += [self.r + least + min(products) / 2, self.r + max(squares) + max(products) / 2]
        if y2 > a:
            out += [self.r + a * a / 2 + a * y for y in (max(y1, a), y2)]
        return min(out), max(out)

    def bound(self, low, high):
        """At least how far any motion gets whose duration is in the interval, or None if there is none."""
        least = self.g / self.a                            # what the change of speed takes at the largest acceleration
        w1, w2 = max(low - self.f + self.b, least), high - self.f + self.b
        if w2 < least:
            return None
        bound = self.first(w1, w2)
        if bound < self.d or w1 == w2:
            return bound
        down, up = self.slopes(w1, w2)                     # from one end of the interval, along the steepest slope
        return min(bound, self.first(w1, w1) + (w2 - w1) * max(up, 0), self.first(w2, w2) + (w2 - w1) * max(-down, 0))

    def blocked(self, low, high):
        low, high = low * self.j, high * self.j
        if self.impossible(low, high):
            return True
        bound = self.bound(low, high)
        return bound is None or bound < self.d


def free(joints, end):
    """None if no duration in [0, end] is common to all joints. Otherwise an interval where that stays open."""
    tests = [Direction(joint, down) for joint in joints for down in (False, True)]
    todo = [(Q(0), Q(end), 0)]
    while todo:
        low, high, depth = todo.pop()
        found = next((i for i, test in enumerate(tests) if test.blocked(low, high)), None)
        if found is not None:
            tests.insert(0, tests.pop(found))              # likely the one for the next interval too
        elif depth == DEEP or low == high:
            return low, high
        else:
            mid = (low + high) / 2
            todo += [(mid, high, depth + 1), (low, mid, depth + 1)]
    return None


# --- an answer -------------------------------------------------------------------------------------------

def check_line(joints, tokens):
    status, count, *numbers = tokens
    valid = len(joints) > 0 and all(map(one.valid_joint, joints))
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if status != "ok":
        assert status in (INVALID, TOO_LONG) and int(count) == 0 and not numbers, "malformed error"
        if status == TOO_LONG:
            assert free(joints, one.T_HI) is None, "refused, but there is a common duration"
        return status
    assert int(count) == len(joints) and len(numbers) == 1 + 14 * len(joints), "incomplete answer"
    t, rest = float(numbers[0]), numbers[1:]
    assert one.valid_duration(t), "duration out of range"
    for index, joint in enumerate(joints):
        try:
            one.check_answer(joint, t, rest[14 * index:14 * index + 14])
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    if t > 0:
        left = free(joints, math.nextafter(t, 0.0))
        assert left is None, f"a common duration is earlier, near {float(left[0])!r}"
    return status


# --- cases ----------------------------------------------------------------------------------------------

def cases(n=1500, seed=1):
    """Joint lists: ordinary moves, joints that pass a target at speed, slow joints beside them, small moves under limits
    near 1e9, and errors."""
    rng = random.Random(seed)
    ones = (1.0, 1.0, 1.0)
    straight = (1.0, 1.0, 0.0, 1.0, 0.0, *ones)
    turn = (0.0, 0.0, -0.5, 0.0, 0.5, *ones)               # possible at 1 s and again later
    rest = lambda d: (d, 0.0, 0.0, 0.0, 0.0, *ones)
    out = [
        [], [straight], [straight, rest(3.0)], [turn], [turn, turn], [turn, rest(1.0)], [rest(0.0)] * 3,
        [(7000.0, 1.0, 0.0, 1.0, 0.0, *ones)], [(math.nextafter(7000.0, 9e9), 1.0, 0.0, 1.0, 0.0, *ones)], [rest(1e300)],
        [rest(1.0), (1.0, 2.0, 0.0, 0.0, 0.0, *ones)], [rest(math.nan)], [(1.0, 0.9, 0.5, 0.0, 0.0, *ones)],
        [rest(5e-324)], [(0.0, 0.0, 0.5, 0.0, 0.5, *ones)], [(0.0, 0.0, 0.5, 0.0, 0.5, *ones), rest(0.01)],
        [(0.0, 1e-3, 0.0, 1e-3, 0.0, 1.0, one.L_LO, one.L_LO)], [(1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0), straight],
    ]
    big = (9e8, 9e8, 9e8)
    out += [[(d, 0.0, 0.0, 0.0, 0.0, *big)] for d in (1e-5, -1e-5, 1e-12, 1e-300, 5e-324)]
    out += [[(1e-5, 0.0, 0.0, 0.0, 0.0, *big), rest(1.0)], [(1.00001, 1.0, 0.0, 1.0, 0.0, *big), rest(1e-9)]]
    while len(out) < n:
        if rng.random() < 0.3:
            small = [one.small_case(rng)[:8] for _ in range(rng.choice((1, 2, 2, 3, 6)))]
            if len(small) > 1 and rng.random() < 0.4:      # beside a joint of ordinary limits
                q = one.joint_case(rng, "ordinary")
                small[0] = (q[4] * (q[4] / q[5] + q[5] / q[6]) * rng.uniform(-1, 1), *q)
            out.append(small)
            continue
        if rng.random() < 0.15:                            # large end accelerations, also with a slow joint that sets the duration
            joints = [one.ramp_case(rng)[:8] for _ in range(rng.choice((1, 1, 2)))]
            out.append(joints + rng.choice(([], [rest(10.0 ** rng.uniform(-6, 3))], [(6998.0, 0.0, 0.0, 0.0, 0.0, *ones)])))
            continue
        if rng.random() < 0.1:
            out.append([one.long_case(rng)[:8] for _ in range(rng.choice((1, 2, 3)))])
            continue
        joints, family = [], rng.choice(("ordinary",) * 6 + ("wide", "round", "round"))
        for _ in range(rng.choice((1, 1, 2, 2, 3, 3, 6, 7))):
            q = one.joint_case(rng, family)
            v0, a0, vf, af, v, a, j = q
            whole = v / a + a / j
            kind = rng.random()
            if kind < 0.4:                                 # the end of a motion of some duration, so that waiting is hard
                joint = (0.0, *q)
                sides = one.side(joint), one.side(joint, True)
                t = max(0.0, rng.choice([one.number(edge, Q(j)) for s in sides for edge in one.edges(s)]))
                t = t * rng.choice((1.0, 1 + 10.0 ** rng.uniform(-6, 0))) + rng.choice((0.0, whole * 10.0 ** rng.uniform(-4, 0)))
                d = (v0 + vf) / 2 * t
                if all(one.possible(s, Q(t) * Q(j)) for s in sides):
                    far = float(one.furthest(sides[0], Q(t) * Q(j), 300) / Q(j) ** 2)
                    near = -float(one.furthest(sides[1], Q(t) * Q(j), 300) / Q(j) ** 2)
                    d = near + (far - near) * rng.choice((0.0, 1.0, rng.random()))
            elif kind < 0.55:
                d = (v0 + vf) / 2 * whole * rng.uniform(0.2, 2)
            else:
                d = v * whole * rng.choice((1, -1)) * 10.0 ** rng.uniform(-3, 1)
            joints.append((d, *q))
        out.append(joints)
    return out


# --- files ----------------------------------------------------------------------------------------------

def read_cases(path):
    out = {}
    for _, (case_id, kind, count, *numbers) in rows(path, skip_input_comments=True):
        values = list(map(float, numbers))
        assert kind == "movinggeneral" and case_id not in out and len(values) == 8 * int(count), "bad case"
        out[case_id] = [tuple(values[i:i + 8]) for i in range(0, len(values), 8)]
    return out


def verdict(job):
    """(status, None) for a right answer, (None, why) for a wrong one."""
    case_id, joints, tokens = job
    try:
        assert joints is not None, "unknown or repeated case"
        return check_line(joints, tokens), None
    except (AssertionError, ValueError) as error:
        return None, f"{case_id}: {error}"


def check_exact(path, answered):
    """What is wrong with the counts of the questions that needed the exact numbers, or None."""
    counts = {}
    for _, (case_id, kind, asked, left) in rows(path):
        if kind != "exact" or case_id in counts or not 0 <= int(left) <= int(asked) or not int(asked):
            return f"{case_id}: a bad row of counts"
        counts[case_id] = int(asked), int(left)
    if not counts or set(counts) != answered:
        return "the counts are not those of the answered cases"
    asked, left = map(sum, zip(*counts.values()))
    print(f"{left} of {asked} questions needed the exact numbers")
    return None if left <= MOST_EXACT * asked else f"more than {MOST_EXACT:.0%} of the questions needed the exact numbers"


def check(case_path, result_path, exact_path=None):
    expected = read_cases(case_path)
    left, jobs = dict(expected), []
    for _, (case_id, *tokens) in rows(result_path):
        jobs.append((case_id, left.pop(case_id, None), tokens))
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(verdict, jobs, chunksize=4)
    failures = [why for _, why in verdicts if why] + [f"{case_id}: no result" for case_id in left]
    for status, count in sorted(Counter(good for good, _ in verdicts if good).items()):
        print(f"{status:24} {count}")
    if exact_path:
        answered = {case_id for case_id, _, tokens in jobs if tokens[0] == "ok" and float(tokens[2]) > 0}
        failures += filter(None, [check_exact(exact_path, answered)])
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(expected) and not failures


# --- against Ruckig ---------------------------------------------------------------------------------------

def valid_moves(case_path):
    return {case_id: joints for case_id, joints in read_cases(case_path).items() if joints and all(map(one.valid_joint, joints))}


def write_sync(case_path, stream):
    for case_id, joints in valid_moves(case_path).items():
        stream.write(f"{case_id} sync {len(joints)} {' '.join(repr(x) for joint in joints for x in joint)}\n")


def misses(joint, t, end, speed, last):
    """Whether a motion of the duration t that ends there misses the target by more than an answer here may, with the
    largest acceleration that it may need."""
    a = min(Q(joint[6]), one.attained(joint, t))
    return (abs(Q(end) - Q(joint[0])) > 2 * one.reach(joint, a, t)
            or abs(Q(speed) - Q(joint[3])) > one.slip(joint, a, t)
            or abs(Q(last) - Q(joint[4])) > one.SLACK * a)


def versus(joints, answer, code, duration, *ends):
    """(what the comparison with one result of Ruckig says, whether that is a failure)."""
    status, _, *numbers = answer
    if int(code) < 0:
        return f"Ruckig has an error, the answer here: {status}", False
    theirs, reached = float(duration), list(map(float, ends))
    if not (0 <= theirs < math.inf and len(ends) == 3 * len(joints) and all(map(math.isfinite, reached))):
        return "Ruckig's result is malformed", True
    if status == TOO_LONG:
        if theirs > one.T_HI:
            return "refused here, and Ruckig takes more than 7000 s", False
        missed = any(misses(joint, theirs, *ends) for joint, *ends in zip(joints, reached[::3], reached[1::3], reached[2::3]))
        return ("refused here, and Ruckig misses a target or an end state", False) if missed else (
            "refused here, but Ruckig does not take more than 7000 s", True)
    if status != "ok":
        return f"{status} for a valid move", True
    if abs(float(numbers[0]) - theirs) <= 1e-9 * theirs:
        return "the same duration to 1e-9", False
    if float(numbers[0]) < theirs:
        return "shorter here", False
    missed = any(misses(joint, theirs, *ends) for joint, *ends in zip(joints, reached[::3], reached[1::3], reached[2::3]))
    if missed:
        return "Ruckig is shorter and misses a target or an end state", False
    # A near tie: its end is off by less than an answer here may be, and no motion that ends exactly on target is so short.
    # Next to a duration that stands alone, a rounding step of the target moves the duration by about its root, 1e-8.
    # Only for these, so that a clearly shorter motion of Ruckig still counts against this checker as well.
    if float(numbers[0]) - theirs <= 1e-7 * theirs and free(joints, theirs) is None:
        return "Ruckig is shorter by less than 1e-7, and than every exact motion", False
    return "Ruckig is shorter", True


def against(case_path, result_path, ruckig_path):
    """Every valid move needs both results. A shorter duration of Ruckig, or any for a move that is refused here,
    must come with a missed target, end speed or end acceleration, or more than 7000 s. Or it is shorter by less
    than 1e-7, and it is shown on fractions that no motion that ends exactly on target is so short."""
    moves = valid_moves(case_path)
    answers = {case_id: tokens for _, (case_id, *tokens) in rows(result_path)}
    ruckig = {case_id: tokens for _, (case_id, *tokens) in rows(ruckig_path)}
    tally, failures = Counter(), [f"{case_id}: not a valid move" for case_id in ruckig if case_id not in moves]
    for case_id, joints in moves.items():
        if case_id not in answers or case_id not in ruckig:
            failures.append(f"{case_id}: no result {'here' if case_id not in answers else 'of Ruckig'}")
            continue
        what, wrong = versus(joints, answers[case_id], *ruckig[case_id])
        tally[what] += 1
        if wrong:
            failures.append(f"{case_id}: {what}: {' '.join(answers[case_id][:3])} against {' '.join(ruckig[case_id][:2])}")
    for what, count in tally.most_common():
        print(f"{count:6} {what}")
    for failure in failures[:20]:
        print(failure)
    return bool(moves) and not failures


if __name__ == "__main__":
    if not __debug__:
        sys.exit("check_moving_axes_general.py decides with assert: run it without -O")
    if sys.argv[1:2] == ["cases"]:
        for index, item in enumerate(cases(*map(int, sys.argv[2:4]))):
            print(f"m{index} movinggeneral {len(item)} {' '.join(repr(x) for joint in item for x in joint)}".rstrip())
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    elif len(sys.argv) == 3 and sys.argv[1] == "sync":
        write_sync(sys.argv[2], sys.stdout)
    elif len(sys.argv) == 5 and sys.argv[1] == "against":
        sys.exit(0 if against(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
