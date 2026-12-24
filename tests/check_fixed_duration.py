"""Cases and an exact checker for rattle/fixed_duration and rattle/moving_axes (spec/fixed-duration.md).

    python tests/check_fixed_duration.py cases [N] > build/fixed_duration.txt          one joint
    python tests/check_fixed_duration.py cases-moving [N] > build/moving_axes.txt      several joints
    python tests/check_fixed_duration.py check CASES RESULTS
    python tests/check_fixed_duration.py sync CASES > build/moving_axes_sync.txt       the moves, for oracle/ruckig
    python tests/check_fixed_duration.py against CASES RESULTS RUCKIG                  our durations and Ruckig's

Every number of an answer is read as the binary64 value it prints, and the motion is checked as exact
fractions. Whether a duration is possible is worked out here on its own, to 60 digits, from the nearest and
the furthest end that a motion of the duration has.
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
DIGITS = 60
FUZZ = Decimal(10) ** -45                       # the error of this file's own arithmetic, relative


def scale(v, t):
    return Q(v) * (Q(t) + Q(1, 2**1022))


# --- which durations are possible ---------------------------------------------------------------------

def ramp_time(w, a, j):
    """The least time of the speed change w >= 0."""
    return 2 * (w / j).sqrt() if j * w <= a * a else w / a + a / j


def furthest(v0, vf, v, a, j, t):
    """The furthest end of a motion of the duration t, or None if t is too short for the speed change."""
    low, high = max(v0, vf), v
    ramps = lambda m: ramp_time(m - v0, a, j) + ramp_time(m - vf, a, j)
    if ramps(low) > t * (1 + FUZZ):
        return None
    if ramps(high) > t:
        # The peak whose two ramps take the whole time.
        for _ in range(190):
            mid = (low + high) / 2
            low, high = (mid, high) if ramps(mid) <= t else (low, mid)
        high = low
    m = high
    return m * t - ((m - v0) * ramp_time(m - v0, a, j) + (m - vf) * ramp_time(m - vf, a, j)) / 2


def reachable(joint, t):
    """(nearest, furthest) end of a motion of the duration t, or None."""
    _, v0, vf, v, a, j = (+Decimal(x) for x in joint)
    t = +Decimal(t)
    far = furthest(v0, vf, v, a, j, t)
    return None if far is None else (-furthest(-v0, -vf, v, a, j, t), far)


def miss(joint, t):
    """How far the target is from what the duration reaches: 0 if possible, None if the time is too short."""
    ends = reachable(joint, t)
    if ends is None:
        return None
    d = Decimal(joint[0])
    return max(ends[0] - d, d - ends[1], Decimal(0))


# --- cases ----------------------------------------------------------------------------------------------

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
        (0.0, 0.0, 0.0, *ones, inf),
    ]
    with localcontext() as context:
        context.prec = DIGITS
        while len(out) < n:
            v0, vf, v, a, j = joint_case(rng, rng.choice(("ordinary",) * 6 + ("wide", "round")))
            least = float(ramp_time(abs(Decimal(vf) - Decimal(v0)), Decimal(a), Decimal(j)))
            whole = v / a + a / j
            t = rng.choice((least, least * (1 + 10.0 ** rng.uniform(-15, 0)), least + whole * 10.0 ** rng.uniform(-3, 1),
                            whole * 10.0 ** rng.uniform(-3, 1)))
            if not 0 <= t <= T_HI:
                continue
            ends = reachable((0.0, v0, vf, v, a, j), t)
            if ends is None:
                d = v * t * rng.uniform(-1, 1)
            else:
                near, far = map(float, ends)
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
    """Every guarantee of a row, exactly."""
    d, v0, vf, v, a, j = map(Q, joint)
    assert all(map(math.isfinite, row)), "nonfinite number"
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
    assert abs(end - vf) <= v / 2**47, "end speed"
    assert abs(x - d) <= scale(v, t) / 2**46, "misses the target"


def check_fixed(numbers, tokens):
    *joint, t = numbers
    status, *row = tokens
    assert len(row) == 6, "malformed answer"
    valid = valid_joint(joint) and valid_duration(t)
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if not valid:
        return status
    gap = miss(joint, t)
    room = to_decimal(scale(joint[3], t))
    if status == IMPOSSIBLE:
        assert gap is None or gap > room / 2**47, "refused a duration that is possible"
    else:
        assert status == "ok", "unknown status"
        check_row(joint, t, list(map(float, row)))
        assert gap is not None and gap <= room / 2**46 * (1 + Decimal(2) ** -20), "this duration is impossible"
    return status


def to_decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def reason(joint, t):
    """Why the joint has no motion of the duration t, or None if it has one."""
    ends = reachable(joint, t)
    if ends is None:
        return "short"
    d = Decimal(joint[0])
    return "far" if d > ends[1] else "near" if d < ends[0] else None


def common_duration(joints, end=Decimal(T_HI)):
    """The first duration up to `end` at which every joint is possible, to about 45 digits, or None.

    The impossible durations of one reason have no gaps. So a joint that is impossible at t and at `end` for
    the same reason is impossible in between, and otherwise bisection finds where it stops to be."""
    at_end = [reason(joint, end) for joint in joints]
    t = Decimal(0)
    while True:
        now = [reason(joint, t) for joint in joints]
        if any(why and why == later for why, later in zip(now, at_end)):
            return None
        if not any(now):
            return t
        joint, why = next((joint, why) for joint, why in zip(joints, now) if why)
        if why == "short":
            _, v0, vf, _, a, j = map(Decimal, joint)
            t = ramp_time(abs(vf - v0), a, j) * (1 + FUZZ)
            continue
        low, high = t, end
        for _ in range(150):
            mid = (low + high) / 2
            low, high = (mid, high) if reason(joint, mid) == why else (low, mid)
        t = high


def check_moving(joints, tokens):
    status, count, *numbers = tokens
    valid = len(joints) > 0 and all(map(valid_joint, joints))
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if status != "ok":
        assert status in (INVALID, TOO_LONG) and int(count) == 0 and not numbers, "malformed error"
        if status == TOO_LONG:
            best = common_duration(joints)
            assert best is None or best > Decimal(T_HI) * (1 - FUZZ), "refused, but there is a common duration"
        return status
    assert int(count) == len(joints) and len(numbers) == 1 + 6 * len(joints), "incomplete answer"
    t, *values = map(float, numbers)
    assert valid_duration(t), "duration out of range"
    for index, joint in enumerate(joints):
        try:
            check_row(joint, t, values[6 * index:6 * index + 6])
        except AssertionError as error:
            raise AssertionError(f"joint {index}: {error}") from None
    before = Decimal(math.nextafter(t, 0.0))
    best = None if t == 0 else common_duration(joints, before)
    assert best is None or best * (1 + FUZZ) > before, "a common duration is earlier"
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
        with localcontext() as context:
            context.prec = DIGITS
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
    return not failures


def write_sync(case_path, stream):
    for case_id, (_, joints) in read_cases(case_path).items():
        if joints and all(map(valid_joint, joints)):
            axes = (f"{d!r} {v0!r} 0.0 {vf!r} 0.0 {v!r} {a!r} {j!r}" for d, v0, vf, v, a, j in joints)
            stream.write(f"{case_id} sync {len(joints)} {' '.join(axes)}\n")


def against(case_path, result_path, ruckig_path):
    """A shorter duration of Ruckig, or one that we refuse, must come with a missed target or more than 7000 s."""
    cases = read_cases(case_path)
    ours = {case_id: tokens for _, (case_id, *tokens) in rows(result_path)}
    tally, failures = Counter(), []
    for _, (case_id, code, duration, *ends) in rows(ruckig_path):
        status, _, *numbers = ours[case_id]
        theirs = float(duration)
        if int(code) < 0:
            tally[f"Ruckig has an error, ours: {status}"] += 1
        elif status != "ok":
            tally["refused here, and Ruckig takes more than 7000 s" if theirs > T_HI else "WRONG"] += 1
            if theirs <= T_HI:
                failures.append(f"{case_id}: {status}, but Ruckig takes {theirs}")
        elif abs(float(numbers[0]) - theirs) <= 1e-9 * theirs:
            tally["the same duration to 1e-9"] += 1
        elif float(numbers[0]) < theirs:
            tally["ours is shorter"] += 1
        else:
            missed = any(abs(Q(float(p)) - Q(joint[0])) > scale(joint[3], theirs) / 2**46
                         for joint, p in zip(cases[case_id][1], ends[::3]))
            tally["Ruckig is shorter and misses a target" if missed else "WRONG"] += 1
            if not missed:
                failures.append(f"{case_id}: ours {numbers[0]}, Ruckig {theirs}")
    for what, count in tally.most_common():
        print(f"{count:6} {what}")
    for failure in failures[:20]:
        print(failure)
    return not failures


if __name__ == "__main__":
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
