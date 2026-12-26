"""Cases and an exact checker for rattle/durations (spec/duration-settings.md).

    python tests/check_durations.py cases [N [SEED]] > build/durations.txt
    python tests/check_durations.py check CASES RESULTS
    python tests/check_durations.py ruckig CASES > build/durations_for_ruckig.txt
    python tests/check_durations.py against CASES RESULTS RUCKIG      RUCKIG: the output of oracle/ruckig on that

A joint is eight numbers (position control with a jerk limit), or `level` and six, or `ramp` and three, as in
check_fixed_duration_state.py, without the duration. The motions of an answer are checked by that file and by
check_fixed_duration_general.py. That nothing shorter is possible is shown on
fractions, by check_moving_axes_general.py's bound of how far a joint gets on a whole interval of durations. Neither samples
nor the argument of the program (which durations can't be skipped) are part of the check. The only tolerances are
those of each joint's own motion: the comparisons with the minimum duration and with a number of cycles are exact.
"""
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q

import check_fixed_duration_general as one
import check_fixed_duration_state as plain
from check_moving_axes_general import DEEP, TOO_LONG, Direction
from check_moving_axes_general import cases as moving_cases
from common import INVALID, rows

C_LO, C_HI = 1e-6, 1e3
KINDS = ("minimum", "cycles")
SIZES = {"level": 6, "ramp": 3}


def is_plain(joint):
    """Whether the joint is ("level", (p, q, u, w, m, r)) or ("ramp", (p, q, r))."""
    return joint[0] in SIZES


def valid_joint(joint):
    return plain.valid(joint[0], (*joint[1], 0.0)) if is_plain(joint) else one.valid_joint(joint)


class PlainDirection:
    """`blocked` as of `Direction`, for a joint of check_fixed_duration_state.py. How far a motion can go is convex in the
    duration, so it falls short on a whole interval if it does at both ends."""

    def __init__(self, joint, down):
        self.kind, x = joint[0], list(map(Q, joint[1]))
        self.way, self.rate = x[1] - x[0], x[-1]
        if self.kind == "level":
            self.u, self.w, self.m = x[2:5]
            self.change = abs(self.w - self.u)
            if down:
                self.way, self.u, self.w = -self.way, -self.u, -self.w
        else:
            self.change = abs(self.way)

    def blocked(self, low, high):
        if self.rate * high < self.change:
            return True
        return self.kind == "level" and all(plain.furthest(self.u, self.w, self.m, self.rate, t) < self.way for t in (low, high))


def direction(joint, down):
    return (PlainDirection if is_plain(joint) else Direction)(joint, down)


def valid(kind, setting, joints):
    if not joints or not all(map(valid_joint, joints)):
        return False
    if not (math.isfinite(setting[0]) and setting[0] >= 0):
        return False
    return kind == "minimum" or math.isfinite(setting[1]) and C_LO <= setting[1] <= C_HI


def round_up(x):
    """The least binary64 number that is at least the fraction x."""
    t = float(x)
    return t if Q(t) >= x else math.nextafter(t, math.inf)


class Later:
    """The test of a joint that begins at the time `begin`, for the time at which it ends."""

    def __init__(self, test, begin):
        self.test, self.begin = test, begin

    def blocked(self, low, high):
        return high < self.begin or self.test.blocked(max(Q(0), low - self.begin), high - self.begin)


def possible_from(joints, low, high, unit=None, begins=None):
    """A duration in [low, high] at which it stays open whether all joints have a motion, or None if none has. With a
    unit, only its multiples from low to high count, and low and high are numbers of units. `begins` has the exact time at which
    each joint begins, if that is not 0 for all; then the answer is the common time at which they end."""
    if low > high:
        return None
    begins = begins or [0] * len(joints)
    tests = [Later(direction(joint, down), Q(begin)) if begin else direction(joint, down)
             for joint, begin in zip(joints, begins) for down in (False, True)]
    todo = [(low, high, 0)]
    while todo:
        low, high, depth = todo.pop()
        ends = (low, high) if unit is None else (low * unit, high * unit)
        found = next((i for i, test in enumerate(tests) if test.blocked(*ends)), None)
        if found is not None:
            tests.insert(0, tests.pop(found))              # likely the one for the next interval too
        elif depth == DEEP or low == high:
            return low
        elif unit is None:
            mid = (low + high) / 2
            todo += [(mid, high, depth + 1), (low, mid, depth + 1)]
        else:
            mid = (low + high) // 2
            todo += [(mid + 1, high, depth + 1), (low, mid, depth + 1)]
    return None


def check_line(kind, setting, joints, tokens):
    status, count, *numbers = tokens
    fine = valid(kind, setting, joints)
    assert (status == INVALID) == (not fine), f"{status}: the input is {'valid' if fine else 'invalid'}"
    if not fine:
        assert int(count) == 0 and not numbers, "malformed error"
        return status
    least = Q(setting[0])
    unit = Q(setting[1]) if kind == "cycles" else None
    if unit:
        start, stop = math.ceil(least / unit), math.floor(Q(one.T_HI) / unit)
    if status != "ok":
        assert status == TOO_LONG and int(count) == 0 and not numbers, "malformed error"
        left = possible_from(joints, start, stop, unit) if unit else possible_from(joints, least, Q(one.T_HI))
        assert left is None, "refused, but a duration is possible"
        return status
    assert int(count) == len(joints) and len(numbers) == 3 + sum(3 if is_plain(q) else 14 for q in joints), "incomplete answer"
    rounds, k, t, rest = int(numbers[0]), int(numbers[1]), float(numbers[2]), numbers[3:]
    assert 1 <= rounds <= 16 * len(joints) + 1, "too many rounds"
    assert one.valid_duration(t), "duration out of range"
    if unit:
        assert least <= k * unit <= Q(one.T_HI), "the number of cycles is out of range"
        assert t == round_up(k * unit), "not the duration of these cycles"
    else:
        assert least <= Q(t), "shorter than the minimum duration"
    for index, joint in enumerate(joints):
        try:
            if is_plain(joint):
                (name, *found), rest = rest[:3], rest[3:]
                assert name == "level", "malformed motion"
                assert plain.check_line(joint[0], (*joint[1], t), ["ok", *found]) == "ok"
            else:
                found, rest = rest[:14], rest[14:]
                one.check_answer(joint, t, found)
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    left = possible_from(joints, start, k - 1, unit) if unit else (
        possible_from(joints, least, Q(math.nextafter(t, 0.0))) if t > 0 else None)
    assert left is None, f"a shorter duration is possible, near {float(left * (unit or 1))!r}"
    return status


# --- cases ----------------------------------------------------------------------------------------------

def rest_time(joint):
    """About the least time of a move between rests."""
    d, v, a, j = abs(joint[0]), *joint[5:]
    ramp = lambda s: 2 * math.sqrt(s / j) if s * j <= a * a else s / a + a / j
    if v * ramp(v) <= d:
        return d / v + ramp(v)
    low, high = 0.0, v
    for _ in range(80):
        mid = (low + high) / 2
        low, high = (mid, high) if mid * ramp(mid) <= d else (low, mid)
    return 2 * ramp(low)


def span(joint):
    """A time in which about the joint could stop, move and start again."""
    d, u, b, w, f, v, a, j = joint
    return rest_time((d, 0.0, 0.0, 0.0, 0.0, v, a, j)) + (abs(u) + abs(w)) / a + (abs(b) + abs(f)) / j


def move(rng, family):
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    v, a, j = {
        "ordinary": lambda: (log(-1, 1), log(-1, 1.5), log(0, 2.5)),
        "wide": lambda: (log(-6, 8.9), log(-6, 8.9), log(-6, 8.9)),
        "round": lambda: (rng.choice((0.5, 1.0, 2.0)), rng.choice((0.5, 1.0, 2.0)), rng.choice((1.0, 2.0, 4.0))),
        "small": lambda: tuple(rng.choice((9e8, 9.9e8, log(7, 8.99))) for _ in range(3)),
    }[family]()
    size = log(-12, 2) if family == "small" else v * (v / a + a / j) * log(-3, 1)
    if family == "round":
        size = rng.choice((0.0, 0.25, 0.5, 1.0, 2.0, 3.0))
    return (rng.choice((1, -1)) * size, 0.0, 0.0, 0.0, 0.0, v, a, j)


def plain_joint(rng):
    """(a joint of one of the other kinds, a duration near which it is possible or not)."""
    kind, x = plain.ramp_case(rng) if rng.random() < 0.25 else plain.level_case(rng)
    return (kind, x[:-1]), x[-1]


def cases(n=1500, seed=1):
    """(kind, setting, joints): joints of all kinds. Moves between rests and joints in any state of motion, small moves under limits near 1e9 too,
    with a minimum before, at, between and after the durations that are possible, cycles that divide them or not, and errors."""
    rng = random.Random(seed)
    ones, nan, inf = (1.0, 1.0, 1.0), math.nan, math.inf
    rest = lambda d, limits=ones: (d, 0.0, 0.0, 0.0, 0.0, *limits)
    big = 9e8, 9e8, 9e8
    two = [rest(2.0)]                                      # 4 s
    out = [("minimum", (m,), q) for m, q in (
        (0.0, []), (0.0, two), (-0.0, two), (4.0, two), (math.nextafter(4.0, 0), two), (math.nextafter(4.0, 9), two), (5.0, two), (7000.0, two),
        (math.nextafter(7000.0, inf), two), (1e300, two), (inf, two), (nan, two), (-5e-324, two), (5e-324, two), (0.0, [rest(0.0)]),
        (1.0, [rest(0.0)] * 3), (0.0, [rest(1e300)]), (0.0, [rest(5e-324)]), (0.0, [rest(1e-5, big)]), (1.0, [rest(1e-5, big)]),
        (7000.0, [rest(1e-5, big)]), (0.0, [rest(1e-12, big), rest(1.0, big)]), (0.0, [(1.0, 0.5, 0.0, 0.0, 0.0, *ones)]),
        (0.0, [(1.0, -0.0, -0.0, -0.0, -0.0, *ones)]), (0.0, [rest(nan)]), (0.0, [rest(1.0, (1.0, 1.0, 0.0))]))]
    out += [("cycles", s, q) for s, q in (
        ((0.0, 1.0), two), ((0.0, 0.001), two), ((4.0, 4.0), two), ((0.0, 3.0), two), ((5.0, 0.75), two), ((0.0, 1e3), two), ((0.0, 1e-6), two),
        ((0.0, math.nextafter(1e-6, 0)), two), ((0.0, math.nextafter(1e3, inf)), two), ((0.0, nan), two), ((0.0, -1.0), two), ((nan, 1.0), two),
        ((7000.0, 1.0), two), ((6999.5, 3.0), two), ((7000.0, 1e-6), two), ((7001.0, 1.0), two), ((0.0, 0.001), [rest(0.0)]),
        ((0.0005, 0.001), [rest(0.0)]), ((0.0, 0.001), [rest(1e-5, big)]), ((1.0, 1e-6), [rest(1e-9, big)]), ((0.0, 0.01), []),
        ((0.0, 0.01), [rest(1e300)]))]
    # Possible at once, and then not before two turns.
    again, turn = (0.0, 1.0, 0.0, 1.0, 0.0, *ones), (0.0, 0.0, -0.5, 0.0, 0.5, *ones)
    for joints in ([again], [turn], [again, turn], [again, rest(2.0)], [(1e-5, 1.0, 0.0, 1.0, 0.0, *big)]):
        out += [("minimum", (m,), joints) for m in (0.0, 5e-324, 0.5, 1.0, math.nextafter(1.0, 9), 3.0, 6.0, 50.0)]
        out += [("cycles", s, joints) for s in ((0.0, 0.75), (0.1, 0.75), (0.0, 1.0), (0.5, 1e-6), (1.5, 0.001), (0.1, 900.0))]
    level = lambda *x: ("level", x)
    for joints in ([level(0.0, 0.0, 1.0, 1.0, 1.0, 1.0)], [level(0.0, 0.0, 1.0, 1.0, 1.0, 1.0), rest(2.0)], [("ramp", (0.0, 1.0, 1.0))], [("ramp", (1.0, 1.0, 1.0)), again],
                   [level(0.0, 1e-5, 0.0, 0.0, 9e8, 9e8), rest(2.0)], [level(0.0, 1.0, 2.0, 0.0, 1.0, 1.0)], [rest(2.0), ("ramp", (0.0, 1.0, 0.0))]):
        out += [("minimum", (m,), joints) for m in (0.0, 5e-324, 1.0, math.nextafter(1.0, 9), 4.0, 50.0)]
        out += [("cycles", s, joints) for s in ((0.0, 0.75), (0.1, 0.75), (0.5, 1e-6), (1.5, 0.001))]
    pool = [q for q in moving_cases(n, seed) if q and all(map(one.valid_joint, q))]
    while len(out) < n:
        if rng.random() < 0.6:
            joints = rng.choice(pool)
            if rng.random() < 0.4:
                joints = [rng.choice(joints)]
            whole = max(map(span, joints))
        else:
            family = rng.choice(("ordinary", "ordinary", "ordinary", "wide", "round", "small"))
            joints = [move(rng, family) for _ in range(rng.choice((1, 1, 2, 3, 6, 7)))]
            whole = max(map(rest_time, joints))
        if rng.random() < 0.4:
            others = [plain_joint(rng) for _ in range(rng.choice((1, 1, 2, 4)))]
            alone = rng.random() < 0.4
            joints = ([] if alone else list(joints)) + [q for q, _ in others]
            whole = max(t for _, t in others) if alone else max(whole, *(t for _, t in others))
            rng.shuffle(joints)
        m = rng.choice((0.0, 0.0, whole, math.nextafter(whole, 0), math.nextafter(whole, inf), whole * 10.0 ** rng.uniform(-3, 1),
                        whole * (1 + rng.choice((1, -1)) * 10.0 ** rng.uniform(-16, -1))))
        if not m <= 7100 and rng.random() < 0.9:
            m = rng.uniform(0, 7000)
        if rng.random() < 0.5:
            out.append(("minimum", (m,), joints))
        else:
            c = rng.choice((0.001, 0.002, 0.01, 1 / 1024, 1e-6, whole / rng.randint(1, 1000), whole * rng.uniform(0.1, 3)))
            out.append(("cycles", (m, min(max(c, C_LO), C_HI)), joints))
    return out


# --- files ----------------------------------------------------------------------------------------------

def read_joint(tokens):
    """The first joint of a list of tokens, and the rest."""
    if tokens[0] in SIZES:
        size = 1 + SIZES[tokens[0]]
        assert len(tokens) >= size, "bad case"
        return (tokens[0], tuple(map(float, tokens[1:size]))), tokens[size:]
    assert len(tokens) >= 8, "bad case"
    return tuple(map(float, tokens[:8])), tokens[8:]


def written(joint):
    return f"{joint[0]} {' '.join(map(repr, joint[1]))}" if is_plain(joint) else " ".join(map(repr, joint))


def for_ruckig(joint):
    """The joint as Ruckig takes it, or None. x of a `level` is a speed, and the integral a position, without a jerk limit."""
    if not is_plain(joint):
        return joint
    if joint[0] == "ramp":
        return None
    p, q, u, w, m, r = joint[1]
    d = q - p
    return (d, u, 0.0, w, 0.0, m, r, math.inf) if math.isfinite(d) and Q(d) == Q(q) - Q(p) else None


def read_cases(path):
    out = {}
    for _, (case_id, kind, count, *numbers) in rows(path, skip_input_comments=True):
        size = 1 + (kind == "cycles")
        assert kind in KINDS and case_id not in out and len(numbers) >= size, "bad case"
        joints, tokens = [], numbers[size:]
        for _ in range(int(count)):
            assert tokens, "bad case"
            joint, tokens = read_joint(tokens)
            joints.append(joint)
        assert not tokens, "bad case"
        out[case_id] = kind, tuple(map(float, numbers[:size])), joints
    return out


def verdict(job):
    """(status, None) for a right answer, (None, why) for a wrong one."""
    case_id, case, tokens = job
    try:
        assert case is not None, "unknown or repeated case"
        return f"{case[0]} {check_line(*case, tokens)}", None
    except (AssertionError, ValueError) as error:
        return None, f"{case_id}: {error}"


def check(case_path, result_path):
    expected = read_cases(case_path)
    left, jobs = dict(expected), []
    for _, (case_id, *tokens) in rows(result_path):
        jobs.append((case_id, left.pop(case_id, None), tokens))
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(verdict, jobs, chunksize=4)
    failures = [why for _, why in verdicts if why] + [f"{case_id}: no result" for case_id in left]
    for status, count in sorted(Counter(good for good, _ in verdicts if good).items()):
        print(f"{status:32} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(expected) and not failures


# --- against Ruckig ---------------------------------------------------------------------------------------

def misses(joint, duration, position, speed, acceleration):
    """Whether an end is off by more than 1e-9 of what the motion itself covers, its speeds and its accelerations."""
    d, u, b, w, f = joint[:5]
    faster = max(abs(u), abs(w), (abs(b) + abs(f)) * duration, abs(d) / duration if duration else 0.0)
    harder = max(abs(b), abs(f), faster / duration if duration else 0.0)
    return (abs(position - d) > 1e-9 * max(abs(d), faster * duration) or abs(speed - w) > 1e-9 * faster
            or abs(acceleration - f) > 1e-9 * harder)


def nearly(joint, exact, end=None):
    """Whether the joint has a motion of exactly this duration to `end` (the position, speed and acceleration that Ruckig reaches) under limits that
    are larger by 1e-12 of themselves. That is a matter of rounding,
    but next to a gap in the possible durations it changes the shortest one much more."""
    more = 1 + Q(1, 10 ** 12)
    if end and is_plain(joint):
        joint = joint[0], (0.0, end[0], joint[1][2], end[1], *joint[1][4:])
    elif end:
        joint = (end[0], *joint[1:3], end[1], end[2], *joint[5:])
    if is_plain(joint):
        size = {"level": 2, "ramp": 1}[joint[0]]           # the last numbers are the limits
        eased = joint[0], (*joint[1][:-size], *(more * Q(x) for x in joint[1][-size:]))
    else:
        eased = (*joint[:5], *(more * Q(x) for x in joint[5:]))
    return possible_from([eased], exact, exact) is not None


def versus(kind, setting, joints, answer, code, duration, *ends):
    """(what one result of Ruckig is next to the answer here, whether that needs a look). Durations are compared up to
    1e-12 of them, ends as in `misses`. A shorter duration of Ruckig is tested exactly."""
    status, _, *numbers = answer
    if int(code) < 0:
        return f"Ruckig gives the error {code}, here: {status}", False
    theirs, reached = float(duration), list(map(float, ends))
    if not (math.isfinite(theirs) and len(reached) == 3 * len(joints) and all(map(math.isfinite, reached))):
        return "Ruckig's result is not finite", False
    near = 1e-12 * theirs
    if theirs < setting[0] - near:
        return "Ruckig is shorter than the minimum duration", False
    exact = Q(theirs)
    if kind == "cycles":
        count = round(theirs / setting[1])
        if abs(theirs - count * setting[1]) > near:
            return "Ruckig's duration is no whole number of cycles", False
        exact = count * Q(setting[1])
    if any(misses(for_ruckig(q), theirs, *reached[3 * i:3 * i + 3]) for i, q in enumerate(joints)):
        return "Ruckig misses an end by more than 1e-9 of the motion", False
    if status == TOO_LONG:
        return "refused here above 7000 s", theirs <= one.T_HI * (1 - 1e-12)
    here = float(numbers[2])
    if abs(here - theirs) <= 1e-9 * theirs:
        return "the same duration to 1e-9", False
    if here < theirs:
        return "shorter here", False
    if exact < Q(setting[0]):
        return "Ruckig is shorter: below the minimum duration by rounding", False
    if possible_from(joints, exact, exact) is not None:
        return "Ruckig is shorter, and its duration is possible", True
    close = possible_from(joints, exact, exact * (1 + Q(1, 10 ** 12))) is not None
    if not close and all(nearly(q, exact) or nearly(q, exact, reached[3 * i:3 * i + 3]) for i, q in enumerate(joints)):
        return "Ruckig is shorter: not possible exactly, but to the ends that Ruckig reaches, with limits larger by 1e-12 of themselves", False
    return f"Ruckig is shorter: not possible exactly, but {'within' if close else 'NOT within'} 1e-12 of it", not close


def against(case_path, result_path, ruckig_path):
    answers = {case_id: tokens for _, (case_id, *tokens) in rows(result_path)}
    ruckig = {case_id: tokens for _, (case_id, *tokens) in rows(ruckig_path)}
    tally, look = Counter(), []
    for case_id, (kind, setting, joints) in read_cases(case_path).items():
        if not valid(kind, setting, joints) or None in map(for_ruckig, joints):
            continue
        assert case_id in answers and case_id in ruckig, f"{case_id}: a result is missing"
        what, odd = versus(kind, setting, joints, answers[case_id], *ruckig[case_id])
        tally[kind, what] += 1
        if odd:
            look.append(f"{case_id}: {what}: {' '.join(answers[case_id][:5])} against {' '.join(ruckig[case_id][:2])}")
    for (kind, what), count in sorted(tally.items()):
        print(f"{kind:8} {count:6} {what}")
    print("\n".join(look[:20]))
    return bool(tally) and not look


if __name__ == "__main__":
    if not __debug__:
        sys.exit("check_durations.py decides with assert: run it without -O")
    if sys.argv[1:2] == ["cases"]:
        for index, (kind, setting, joints) in enumerate(cases(*map(int, sys.argv[2:4]))):
            print(f"d{index} {kind} {len(joints)} {' '.join((*map(repr, setting), *map(written, joints)))}")
    elif len(sys.argv) == 3 and sys.argv[1] == "ruckig":
        for case_id, (kind, setting, joints) in read_cases(sys.argv[2]).items():
            taken = list(map(for_ruckig, joints))
            if valid(kind, setting, joints) and None not in taken:
                print(f"{case_id} {kind} {len(taken)} {' '.join(map(repr, (*setting, *(x for q in taken for x in q))))}")
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    elif len(sys.argv) == 5 and sys.argv[1] == "against":
        sys.exit(0 if against(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
