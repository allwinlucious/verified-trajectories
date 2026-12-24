"""Cases and an exact checker for rattle/fixed_duration and rattle/moving_axes (spec/fixed-duration.md).

    python tests/check_fixed_duration.py cases [N] > build/fixed_duration.txt          one joint
    python tests/check_fixed_duration.py cases-moving [N] > build/moving_axes.txt      several joints
    python tests/check_fixed_duration.py check CASES RESULTS
    python tests/check_fixed_duration.py sync CASES > build/moving_axes_sync.txt       the moves, for oracle/ruckig
    python tests/check_fixed_duration.py against CASES RESULTS RUCKIG                  the durations and Ruckig's

Every number of an answer is read as the binary64 value it prints, and everything is decided exactly, on fractions
and signs of p + q sqrt(a) + r sqrt(b). There is no tolerance but the ones that the spec states.
"""
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from common import INVALID, TOO_LONG, rows

IMPOSSIBLE = "ErrorImpossible"
L_LO, L_HI = 1e-6, 1e9
T_HI = 7000.0
DIGITS = 60                                     # of the numbers that cases are made from; no check uses them
HALVINGS = 1200                                 # see common_duration


def scale(v, t):
    return Q(v) * (Q(t) + Q(1, 2**1022))


# --- which durations are possible ---------------------------------------------------------------------

def sign(p, q=0, a=0, r=0, b=0):
    """The sign of p + q sqrt(a) + r sqrt(b), exactly."""
    if r and b:
        left, right = sign(p, q, a), sign(r)
        return left * sign(p * p + q * q * a - r * r * b, 2 * p * q, a) if left * right < 0 else left or right
    if q and a:
        left, right = sign(p), sign(q)
        return left * sign(p * p - q * q * a) if left * right < 0 else left or right
    return (p > 0) - (p < 0)


def ramp_time(w, a, j):
    """(p, q, x): the least time p + q sqrt(x) of the speed change w >= 0."""
    return (Q(0), 2, w / j) if j * w <= a * a else (w / a + a / j, 0, Q(0))


def short(joint, t):
    """Whether t is less than the least time of the speed change."""
    _, v0, vf, _, a, j = joint
    p, q, x = ramp_time(abs(vf - v0), a, j)
    return sign(t - p, -q, x) < 0


def furthest(joint, t):
    """(p, q, x, r, y): the furthest end p + q sqrt(x) + r sqrt(y) of a motion of the duration t that is not short."""
    _, v0, vf, v, a, j = joint
    top, gap, full = max(v0, vf), abs(vf - v0), a * a / j       # the last speed change without a hold is `full`
    (p1, q1, x1), (p2, q2, x2) = ramp_time(v - v0, a, j), ramp_time(v - vf, a, j)
    if sign(t - p1 - p2, -q1, x1, -q2, x2) >= 0:                # time for both ramps through the speed limit
        return v * t - ((v - v0) * p1 + (v - vf) * p2) / 2, -(v - v0) * q1 / 2, x1, -(v - vf) * q2 / 2, x2
    # Otherwise the peak is top + y, whose two ramps (over y and over y + gap) take exactly t.
    if t >= 3 * a / j + (full + gap) / a:                       # both hold
        y = (a * (t - 2 * a / j) - gap) / 2
        return (top + y) * t - sum(w * (w / a + a / j) for w in (y, y + gap)) / 2, 0, 0, 0, 0
    if gap >= full or sign(t - 2 * a / j, -2, (full - gap) / j) > 0:
        # Only the longer one holds. The other rises for (z - 1) a / j, with z = sqrt(zz).
        zz = j / a * (t - gap / a)
        y, yz = full * (zz + 1), -2 * full                      # y + yz z, and so on
        w = y + gap
        work, work_z = (w * w + yz * yz * zz) / a + w * a / j, 2 * w * yz / a + yz * a / j
        fall, fall_z = full * a / j * (-3 * zz - 1), full * a / j * (zz + 3)
        return (top + y) * t - work / 2 - fall, yz * t - work_z / 2 - fall_z, zz, 0, 0
    if not t:
        return Q(0), 0, 0, 0, 0
    long = t / 4 + gap / (t * j)                                # neither does: the two rises are rational
    brief = t / 2 - long
    return (top + j * brief * brief) * t - j * (long ** 3 + brief ** 3), 0, 0, 0, 0


def mirror(joint):
    d, v0, vf, *limits = joint
    return (-d, -v0, -vf, *limits)


def beyond(joint, t, margin=0):
    """Whether every motion of the duration t, which is not short, ends more than `margin` before the target."""
    p, q, x, r, y = furthest(joint, t)
    return sign(joint[0] - margin - p, -q, x, -r, y) > 0


def reason(joint, t, margin=0):
    """Why no motion of the duration t ends within `margin` of the target, or None if one does."""
    joint, t = tuple(map(Q, joint)), Q(t)
    if short(joint, t):
        return "short"
    return "far" if beyond(joint, t, margin) else "near" if beyond(mirror(joint), t, margin) else None


def blocked_sets(joint):
    """Tests for three sets of durations that together are the impossible ones. Each set is open and has no gaps.

    That is why the durations that are too short count as `far` or `near` if the least possible one is that."""
    joint = tuple(map(Q, joint))
    d, v0, vf, _, a, j = joint
    p, q, x = ramp_time(abs(vf - v0), a, j)
    first = sign(d - (v0 + vf) / 2 * p, -(v0 + vf) / 2 * q, x)  # the one end of the least time, against the target
    return (lambda t: first == 0 and short(joint, t),
            lambda t: first > 0 if short(joint, t) else beyond(joint, t),
            lambda t: first < 0 if short(joint, t) else beyond(mirror(joint), t))


def common_duration(joints, end=T_HI):
    """None if no real number in [0, end] is a duration that every joint can make, else about where one is.

    None is a proof. It takes fractions 0 = t0 < t1 < ... < end, each with its neighbour in one of the blocked
    sets, which have no gaps. If there is no common duration then such fractions exist, because the sets are open.
    They are looked for by bisection, down to end / 2**HALVINGS. Sets that overlap by less than that would give an
    answer other than None by mistake, so the error is on the side of refusing."""
    sets = [test for joint in joints for test in blocked_sets(joint)]
    t, end = Q(0), Q(end)
    while True:
        here = [test for test in sets if test(t)]
        if not here:
            return t
        if any(test(end) for test in here):
            return None
        others = [test for test in sets if test not in here]
        low, high = t, end                       # blocked by one of `here`, and by none of them
        for step in range(1, HALVINGS + 1):
            mid = (low + high) / 2
            low, high = (mid, high) if any(test(mid) for test in here) else (low, mid)
            if step % 60 == 0:
                if any(test(low) for test in others):
                    break
                if not any(test(high) for test in others):
                    return high
        else:
            return high
        t = low


# --- cases ----------------------------------------------------------------------------------------------

def to_float(p, *roots):
    number = lambda x: Decimal(Q(x).numerator) / Decimal(Q(x).denominator)
    return float(sum((number(q) * number(x).sqrt() for q, x in zip(roots[::2], roots[1::2])), number(p)))


def joint_case(rng, family):
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    limits = {
        "ordinary": lambda: (log(-1, 1), log(-1, 1.5), log(0, 2.5)),
        "wide": lambda: (log(-6, 8.9), log(-6, 8.9), log(-6, 8.9)),
        "round": lambda: (rng.choice((0.5, 1.0, 2.0)), rng.choice((0.5, 1.0, 2.0)), rng.choice((1.0, 2.0, 4.0))),
    }[family]()
    v = limits[0]

    def speed():
        kind = rng.random()
        if kind < 0.15:
            return 0.0
        if kind < 0.25:
            return rng.choice((v, -v))
        if kind < 0.3:
            return rng.choice((1, -1)) * v * log(-14, -6)
        return v * rng.uniform(-1, 1)

    v0 = speed()
    return v0, v0 if rng.random() < 0.15 else speed(), *limits


def fixed_cases(n=6000, seed=1):
    """(D, v0, vf, V, A, J, T) with targets inside, near and outside what T reaches."""
    rng = random.Random(seed)
    nan, inf = math.nan, math.inf
    up, down = math.nextafter, lambda x: math.nextafter(x, 0.0)
    ones = (1.0, 1.0, 1.0)
    out = [
        (1.0, 1.0, 1.0, *ones, 1.0), (1.0, 1.0, 1.0, *ones, 3.0), (1.0, 1.0, 1.0, *ones, 8.0),
        (0.0, 0.0, 0.0, *ones, 0.0), (0.0, 0.0, 0.0, *ones, 5e-324), (0.0, 0.0, 0.0, *ones, 1.0),
        (0.0, 0.0, 0.0, *ones, 7000.0), (0.0, 0.0, 0.0, *ones, up(7000.0, inf)), (0.0, 0.0, 0.0, *ones, -5e-324),
        (0.0, 0.0, 0.0, *ones, -0.0), (1.0, 0.0, 0.0, *ones, 1.0), (5e-324, 0.0, 0.0, *ones, 1.0),
        (1e300, 0.0, 0.0, *ones, 7000.0), (-1e300, 0.0, 0.0, *ones, 7000.0),
        (1.0, 0.0, 1.0, *ones, 2.0), (1.0, 0.0, 1.0, *ones, down(2.0)), (1.0, 0.0, 1.0, *ones, up(2.0, inf)),
        (-1.0, 0.0, -1.0, *ones, 2.0), (-1.0, -1.0, 0.0, *ones, 2.0), (0.0, 1.0, -1.0, *ones, 3.0),
        (0.0, -1.0, 1.0, *ones, 3.0), (0.0, 0.0, 0.0, L_LO, L_LO, L_LO, 7000.0),
        (0.0, 0.0, 0.0, down(L_HI), down(L_HI), down(L_HI), 1.0), (1.0, 0.0, 0.0, down(L_LO), 1.0, 1.0, 1.0),
        (1.0, 0.0, 0.0, L_HI, 1.0, 1.0, 1.0), (1.0, up(1.0, 2.0), 0.0, *ones, 9.0), (1.0, 0.0, -1.5, *ones, 9.0),
        (nan, 0.0, 0.0, *ones, 1.0), (inf, 0.0, 0.0, *ones, 1.0), (0.0, nan, 0.0, *ones, 1.0),
        (0.0, 0.0, 0.0, 1.0, nan, 1.0, 1.0), (0.0, 0.0, 0.0, 1.0, 1.0, -1.0, 1.0), (0.0, 0.0, 0.0, *ones, nan),
        (0.0, 0.0, 0.0, *ones, inf), (0.05, 0.0, 0.0, 9e8, 1.0, 1.0, 7000.0),       # a speed limit out of reach
        (1e-6, 0.0, 0.0, 999999999.0, L_LO, L_LO, 0.0704), (1e-6, 0.0, 0.0, 999999999.0, L_LO, L_LO, 3.2),
    ]
    with localcontext() as context:
        context.prec = DIGITS
        while len(out) < n:
            v0, vf, v, a, j = joint_case(rng, rng.choice(("ordinary",) * 6 + ("wide", "round")))
            least = to_float(*ramp_time(abs(Q(vf) - Q(v0)), Q(a), Q(j)))
            whole = v / a + a / j
            t = rng.choice((least, least * (1 + 10.0 ** rng.uniform(-15, 0)), least + whole * 10.0 ** rng.uniform(-3, 1),
                            whole * 10.0 ** rng.uniform(-3, 1)))
            if not 0 <= t <= T_HI:
                continue
            joint = tuple(map(Q, (0.0, v0, vf, v, a, j)))
            if short(joint, Q(t)):
                d = v * t * rng.uniform(-1, 1)
            else:
                near, far = 0.0 - to_float(*furthest(mirror(joint), Q(t))), to_float(*furthest(joint, Q(t)))
                d = rng.choice((near, far, near + (far - near) * rng.random(), near + (far - near) * rng.random(),
                                near + (far - near) * rng.random(), v * t * rng.uniform(-1, 1)))
                d += rng.choice((0.0, 0.0, 1.0, -1.0)) * v * t * 10.0 ** rng.uniform(-17, -10)
            out.append((d, v0, vf, v, a, j, t))
    return out


def moving_cases(n=1500, seed=2):
    """Joint lists: ordinary moves, joints that pass a target at speed, and errors."""
    rng = random.Random(seed)
    ones = (1.0, 1.0, 1.0)
    straight = (1.0, 1.0, 1.0, *ones)             # possible at 1 s, then not until much later
    out = [
        [], [straight], [straight, (1.5, 1.0, 1.0, *ones)], [straight, (3.0, 0.0, 0.0, *ones)],
        [straight, (math.nextafter(1.0, 2.0), 1.0, 1.0, *ones)], [(0.0, 0.0, 0.0, *ones)] * 3,
        [(7000.0, 1.0, 1.0, *ones)], [(math.nextafter(7000.0, 9e9), 1.0, 1.0, *ones)], [(7001.0, 1.0, 1.0, *ones)],
        [(1.0, 0.0, 0.0, *ones), (1.0, 2.0, 0.0, *ones)], [(math.nan, 0.0, 0.0, *ones)],
        [(1.0, 0.0, 0.0, 1.0, 1.0, 0.0), straight], [(1e300, 0.0, 0.0, *ones), straight],
        [(0.0, 1.0, 1.0, *ones), (0.0, -1.0, -1.0, *ones)], [(0.0, 1e-3, 1e-3, 1.0, L_LO, L_LO)],
        [(1e-6, 0.0, 0.0, 999999999.0, L_LO, L_LO)], [(0.05, 0.0, 0.0, 9e8, *ones[1:]), (6500.0, 0.0, 0.0, *ones)],
    ]
    while len(out) < n:
        joints = []
        family = rng.choice(("ordinary",) * 6 + ("wide", "round"))
        for _ in range(rng.choice((1, 2, 2, 3, 3, 6, 7, 12))):
            v0, vf, v, a, j = joint_case(rng, family)
            whole = v / a + a / j
            if rng.random() < 0.4:                 # what an unhurried pass covers, so that waiting is hard
                d = (v0 + vf) / 2 * whole * rng.uniform(0.2, 2)
            else:
                d = v * whole * rng.choice((1, -1)) * 10.0 ** rng.uniform(-2, 1)
            joints.append((d, v0, vf, v, a, j))
        out.append(joints)
    return out


def write_cases(items, stream):
    for index, item in enumerate(items):
        if isinstance(item, tuple):
            stream.write(f"f{index} fixed {' '.join(map(repr, item))}\n")
        else:
            numbers = " ".join(repr(x) for joint in item for x in joint)
            stream.write(f"m{index} moving {len(item)} {numbers}".rstrip() + "\n")


# --- the check ------------------------------------------------------------------------------------------

def valid_joint(joint):
    d, v0, vf, *limits = joint
    return (all(map(math.isfinite, joint)) and all(L_LO <= x < L_HI for x in limits)
            and abs(v0) <= limits[0] and abs(vf) <= limits[0])


def valid_duration(t):
    return math.isfinite(t) and 0 <= t <= T_HI


def check_row(joint, t, row):
    """Every guarantee of a row, exactly. The tolerances are shares of the move, not of the limit."""
    d, v0, vf, v, a, j = map(Q, joint)
    assert all(map(math.isfinite, row)), "nonfinite number"
    assert not short(tuple(map(Q, joint)), Q(t)), "the duration is too short for the speed change"
    e, r, h, q, g, k = map(Q, row)
    c = Q(t) - e - (2 * r + h) - (2 * q + g)
    assert min(e, r, h, q, g) >= 0, "negative time"
    assert c >= 0, "the phases take longer than the duration"
    assert abs(k) == j, "jerk"
    assert j * r <= a and j * q <= a, "acceleration limit"
    peak = v0 + k * r * (r + h)
    end = peak - k * q * (q + g)
    # The speed is monotone in each ramp, so its extremes are where the ramps begin and end.
    assert max(abs(v0), abs(peak), abs(end)) <= v, "speed limit"
    x = v0 * e + (v0 + peak) / 2 * (2 * r + h) + peak * c + (peak + end) / 2 * (2 * q + g)
    own = 4 * max(abs(v0), abs(vf), abs(d) / scale(1, t), Q(1, 2**960))
    assert abs(peak) <= own, "faster than four times what the move asks for"
    assert abs(end - vf) <= own / 2**47, "end speed"
    assert abs(x - d) <= scale(own, t) / 2**46, "misses the target"


def refusal_margin(joint, t):
    """How near to the target no motion of a refused duration ends."""
    d, v0, vf = map(Q, joint[:3])
    return max(scale(max(abs(v0), abs(vf)), t) / 2**47, abs(d) / 2**48)


def check_fixed(numbers, tokens):
    *joint, t = numbers
    status, *row = tokens
    assert len(row) == 6 and (status == "ok" or row == ["0"] * 6), "malformed answer"
    valid = valid_joint(joint) and valid_duration(t)
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if not valid:
        return status
    if status == IMPOSSIBLE:
        assert reason(joint, t, refusal_margin(joint, t)), "refused a duration that is possible"
    else:
        assert status == "ok", "unknown status"
        check_row(joint, t, list(map(float, row)))
    return status


def check_moving(joints, tokens):
    status, count, *numbers = tokens
    valid = len(joints) > 0 and all(map(valid_joint, joints))
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if status != "ok":
        assert status in (INVALID, TOO_LONG) and int(count) == 0 and not numbers, "malformed error"
        if status == TOO_LONG:
            assert common_duration(joints) is None, "refused, but there is a common duration"
        return status
    assert int(count) == len(joints) and len(numbers) == 1 + 6 * len(joints), "incomplete answer"
    t, *values = map(float, numbers)
    assert valid_duration(t), "duration out of range"
    for index, joint in enumerate(joints):
        try:
            check_row(joint, t, values[6 * index:6 * index + 6])
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    assert t == 0 or common_duration(joints, math.nextafter(t, 0.0)) is None, "a common duration is earlier"
    return status


def read_cases(path):
    out = {}
    for _, (case_id, kind, *numbers) in rows(path, skip_input_comments=True):
        assert kind in ("fixed", "moving") and case_id not in out, "bad case"
        if kind == "fixed":
            out[case_id] = kind, tuple(map(float, numbers))
        else:
            values = list(map(float, numbers[1:]))
            assert len(values) == 6 * int(numbers[0]), "bad case"
            out[case_id] = kind, [tuple(values[i:i + 6]) for i in range(0, len(values), 6)]
    return out


def check_line(kind, case, tokens):
    return check_fixed(case, tokens) if kind == "fixed" else check_moving(case, tokens)


def verdict(job):
    """(kind and status, None) for a right answer, (None, why) for a wrong one."""
    case_id, case, tokens = job
    try:
        assert case is not None, "unknown or repeated case"
        return (case[0], check_line(*case, tokens)), None
    except (AssertionError, ValueError) as error:
        return None, f"{case_id}: {error}"


def check(case_path, result_path):
    expected = read_cases(case_path)
    left, jobs = dict(expected), []
    for _, (case_id, *tokens) in rows(result_path):
        jobs.append((case_id, left.pop(case_id, None), tokens))
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(verdict, jobs, chunksize=8)
    failures = [why for _, why in verdicts if why] + [f"{case_id}: no result" for case_id in left]
    for (kind, status), count in sorted(Counter(good for good, _ in verdicts if good).items()):
        print(f"{kind:9} {status:24} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(expected) and not failures


def valid_moves(case_path):
    return {case_id: joints for case_id, (_, joints) in read_cases(case_path).items()
            if joints and all(map(valid_joint, joints))}


def write_sync(case_path, stream):
    for case_id, joints in valid_moves(case_path).items():
        axes = (f"{d!r} {v0!r} 0.0 {vf!r} 0.0 {v!r} {a!r} {j!r}" for d, v0, vf, v, a, j in joints)
        stream.write(f"{case_id} sync {len(joints)} {' '.join(axes)}\n")


def versus(joints, answer, code, duration, *ends):
    """(what the comparison with one result of Ruckig says, whether that is a failure)."""
    status, _, *numbers = answer
    if int(code) < 0:
        return f"Ruckig has an error, the answer here: {status}", False
    theirs, reached = float(duration), list(map(float, ends[::3]))
    if not (0 <= theirs < math.inf and len(ends) == 3 * len(joints) and all(map(math.isfinite, reached))):
        return "Ruckig's result is malformed", True
    if status == TOO_LONG:
        return ("refused here, and Ruckig takes more than 7000 s", False) if theirs > T_HI else (
            "refused here, but Ruckig does not take more than 7000 s", True)
    if status != "ok":
        return f"{status} for a valid move", True
    if abs(float(numbers[0]) - theirs) <= 1e-9 * theirs:
        return "the same duration to 1e-9", False
    if float(numbers[0]) < theirs:
        return "shorter here", False
    # A motion that ends at the target has a top speed of at least each of these.
    slowest = lambda d, v0, vf: max(abs(Q(v0)) * Q(theirs), abs(Q(vf)) * Q(theirs), abs(Q(d)))
    missed = any(abs(Q(p) - Q(joint[0])) > slowest(*joint[:3]) / 2**44 for joint, p in zip(joints, reached))
    return ("Ruckig is shorter and misses a target", False) if missed else ("Ruckig is shorter", True)


def against(case_path, result_path, ruckig_path):
    """Every valid move needs both results. A shorter duration of Ruckig, or any for a move that is refused here,
    must come with a missed target or more than 7000 s."""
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
        sys.exit("check_fixed_duration.py decides with assert: run it without -O")
    generators = {"cases": fixed_cases, "cases-moving": moving_cases}
    if sys.argv[1:2] and sys.argv[1] in generators:
        write_cases(generators[sys.argv[1]](*map(int, sys.argv[2:3])), sys.stdout)
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    elif len(sys.argv) == 3 and sys.argv[1] == "sync":
        write_sync(sys.argv[2], sys.stdout)
    elif len(sys.argv) == 5 and sys.argv[1] == "against":
        sys.exit(0 if against(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
