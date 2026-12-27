"""Tests the reason of a refusal, the jerk at a time and each joint's own time, through python/motion.

    docker compose run --rm rattle python3 tests/checks/check_reasons.py

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. The rules are checked a second time here, in exact
fractions, from the table in "the reason is the first rule broken" of spec/motion.md. Many inputs are at the edge of a rule, and many are
small moves under limits near 1e9. Every rule has to be met, and every part has to have run.
"""
import ctypes
import math
import random
import struct
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402

SPEED, ACCELERATION, JERK, P0, V0, A0, PF, VF, AF, DISTANCE, NOT_HELD, VF_PAST, AF_PAST, V0_PAST, A0_PAST, STOP, REACH = \
    range(4, 21)
ROOM = F(10**12 + 1, 10**12)
INF, NAN = math.inf, math.nan
EDGE = math.nextafter(float(ROOM), 2) if F(float(ROOM)) <= ROOM else float(ROOM)  # the first double past 1 by more


def require(claim, *what):
    if not claim:
        raise SystemExit(f"failed: {what}")


# ---- The rules of the spec, once more.

def is_limit(x):
    return math.isfinite(x) and 1e-6 <= x < 1e9


def served(x):
    return x in (0, INF) or is_limit(x)


def read_limits(c):
    return [c["v_max"]]*(c["control"] == "position") + [c["a_max"], c["j_max"]]


def extended(c):
    """Whether a limit that is read is infinite or zero, and all are served; an infinite jerk limit alone is not meant."""
    read = read_limits(c)
    return all(map(served, read)) and (0 in read or INF in read[:-1])


def relaxed(x, limit):
    return abs(x) if abs(x) > limit and F(abs(x)) <= F(limit) * ROOM else limit


def rounded_up(x):
    y = float(x)
    return y if F(y) >= x else math.nextafter(y, INF)


def applying(c):
    """The speed limit that applies to the current state."""
    _, v0, a0 = c["current"]
    limit = relaxed(v0, c["v_max"])
    if c["j_max"] < INF:
        settled = abs(F(v0) + F(a0) * abs(F(a0)) / (2 * F(c["j_max"])))
        if F(limit) < settled <= F(c["v_max"]) * ROOM:
            limit = rounded_up(settled)
    return limit


def turns(v, a, speed, j):
    turned = 2 * F(j) * F(v)
    top = 2 * F(j) * F(speed)
    return (a < 0 or turned + F(a) ** 2 <= top) and (a > 0 or -top <= turned - F(a) ** 2)


def broken(c):
    """(rule, value) of the first rule that c breaks, or None."""
    (p0, v0, a0), (pf, vf, af) = c["current"], c["target"]
    v, a, j = c["v_max"], c["a_max"], c["j_max"]
    placed, limited = c["control"] == "position", j != INF
    # With a zero limit a state past a limit is not invalid, and nothing is past an infinite one.
    special, frozen = extended(c), extended(c) and 0 in read_limits(c)
    fast, hard = frozen or special and v == INF, frozen or special and a == INF
    top = INF if special else 1e9  # what a current state stays below
    speed = lambda: applying(c)  # noqa: E731
    acceleration = lambda: relaxed(a0, a)  # noqa: E731
    rules = [
        (SPEED, v, not placed or served(v)), (ACCELERATION, a, served(a)), (JERK, j, served(j)),
        (P0, p0, math.isfinite(p0)), (V0, v0, math.isfinite(v0)), (A0, a0, not limited or math.isfinite(a0)),
        (PF, pf, not placed or math.isfinite(pf)), (VF, vf, math.isfinite(vf)), (AF, af, math.isfinite(af)),
        (NOT_HELD, af, limited or af == 0), (VF_PAST, vf, not placed or fast or abs(vf) <= v),
        (AF_PAST, af, not limited or hard or abs(af) <= a),
        # These need numbers and limits, so they are only worked out when all of the above hold.
        (V0_PAST, v0, lambda: not placed or fast or (abs(v0) < top and F(abs(v0)) <= F(v) * ROOM)),
        (A0_PAST, a0, lambda: not limited or hard or (abs(a0) <= acceleration() < top)),
        (STOP, v0, lambda: not placed or not limited or fast or (speed() < top and turns(v0, a0, speed(), j))),
        (REACH, vf, lambda: not placed or not limited or fast or (speed() < top and turns(vf, -af, speed(), j))),
    ]
    for rule, value, holds in rules:
        if not (holds() if callable(holds) else holds):
            return rule, value
    return None


# ---- Reasons.

GOOD = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=4.0, j_max=30.0, control="position")


def same(x, y):
    return x == y or (x != x and y != y)


def agree(c, seen):
    """check, plan and the rules above say the same of c."""
    reason, own = motion.check(**c), broken(c)
    require((reason is None) == (own is None), c, reason, own)
    if reason:
        require(reason.rule == own[0] and same(reason.value, own[1]) and reason.joint == 0 and reason.text, c, reason, own)
    seen[reason.rule if reason else 0] += 1
    stopped = False  # by an error that is not about a rule
    try:
        motion.plan(**c)
        refused = None
    except motion.InvalidInput as error:
        refused = error
    except motion.TrajectoryDuration:
        refused, stopped = None, True
    except (motion.NoMotion, motion.Unbounded, motion.LimitRange) as error:
        require(extended(c), "an error of infinite and zero limits", c, error)
        seen[type(error).__name__] += 1
        refused, stopped = None, True
    if reason and reason.rule in (V0_PAST, A0_PAST, STOP):
        # The joint recovers from such a start. It is refused only for a target that no start would reach.
        again = broken(c | dict(current=(c["current"][0], 0.0, 0.0)))
        require(stopped or (refused is None) == (again is None), c, reason, refused)
        if refused:
            require(refused.reason.rule == again[0] and same(refused.reason.value, again[1]), c, refused)
        return reason
    require((refused is None) == (reason is None), c, reason, refused)
    if refused:
        require(same(refused.reason.value, reason.value) and refused.reason.rule == reason.rule
                and reason.text in str(refused), c, refused)
    return reason


def one_of_each(seen):
    up = math.nextafter
    v0, a0 = F(EDGE), F(math.sqrt(1.5e-16 * 60))
    require(v0 > ROOM >= v0 - a0**2 / 60 and rounded_up(v0 - a0**2 / 60) == EDGE, "not the edge that is meant")
    table = [
        (SPEED, dict(v_max=5e-324)), (SPEED, dict(v_max=1e9)), (SPEED, dict(v_max=NAN, a_max=NAN, current=(NAN, 0, 0))),
        (ACCELERATION, dict(a_max=-1.0, j_max=0.0)), (JERK, dict(j_max=1e9, current=(INF, 0.0, 0.0))),
        (P0, dict(current=(NAN, NAN, 0.0))), (V0, dict(current=(0.0, INF, NAN))), (A0, dict(current=(0.0, 5.0, NAN))),
        (PF, dict(target=(INF, NAN, 0.0))), (VF, dict(target=(0.0, NAN, NAN))), (AF, dict(target=(0.0, 9.0, INF))),
        (NOT_HELD, dict(target=(1.0, 9.0, 1.0), j_max=INF)), (VF_PAST, dict(target=(1.0, up(1.0, 2), 9.0))),
        (AF_PAST, dict(target=(1.0, 0.0, up(4.0, 5)), current=(0.0, 9.0, 0.0))),
        (V0_PAST, dict(current=(0.0, 1.0 + 3e-12, 9.0))), (V0_PAST, dict(current=(0.0, -2.0, 0.0), j_max=INF)),
        (A0_PAST, dict(current=(0.0, 0.0, 4.0 + 1e-11))), (STOP, dict(current=(0.0, 1.0, 1.0), target=(5.0, 1.0, -4.0))),
        (STOP, dict(current=(0.0, -0.9, -4.0))), (REACH, dict(target=(5.0, 1.0, -4.0))),
        (V0_PAST, dict(current=(0.0, 1e9, 0.0), v_max=up(1e9, 0))),
        # One double past the relative 1e-12, though the speed that is left is not and is rounded up to the same double.
        (V0_PAST, dict(current=(0.0, EDGE, -math.sqrt(1.5e-16 * 60)), target=(5.0, 0.0, 0.0))),
        # Allowed: at a limit, and past one by no more than a relative 1e-12.
        (0, dict(current=(0.0, 1.0, 0.0), target=(5.0, -1.0, 0.0))), (0, dict(current=(0.0, 1.0 + 5e-13, 0.0))),
        (0, dict(current=(0.0, 0.0, 4.0 + 1e-12))), (0, dict(current=(0.0, 0.0, NAN), j_max=INF)),
        # Velocity control reads neither v_max nor the target position.
        (0, dict(control="velocity", v_max=NAN, target=(NAN, 5.0, 0.0))),
        (AF_PAST, dict(control="velocity", v_max=NAN, target=(NAN, 5.0, 5.0))),
        # An infinite or a zero limit is accepted, next to others that are; the other rules go on as far as they mean something.
        (0, dict(v_max=0.0)), (0, dict(v_max=INF, a_max=INF)), (0, dict(a_max=INF, j_max=INF)), (JERK, dict(v_max=INF, j_max=-1.0)),
        (SPEED, dict(v_max=-0.5, a_max=0.0)), (P0, dict(j_max=0.0, current=(INF, 0.0, 0.0))), (NOT_HELD, dict(v_max=INF, j_max=INF, target=(1.0, 0.0, 1.0))),
        (0, dict(v_max=0.0, target=(1.0, 9.0, 9.0), current=(0.0, 9.0, 9.0))), (0, dict(v_max=INF, target=(1.0, 9.0, 0.0), current=(0.0, 2e9, 0.0))),
        (VF_PAST, dict(a_max=INF, target=(1.0, 9.0, 9.0))), (AF_PAST, dict(v_max=INF, target=(1.0, 9.0, 9.0))),
        (V0_PAST, dict(a_max=INF, current=(0.0, 2.0, 0.0))), (A0_PAST, dict(v_max=INF, current=(0.0, 2.0, 5.0))),
        (STOP, dict(a_max=INF, current=(0.0, 0.9, 4.0))), (REACH, dict(a_max=INF, target=(1.0, 0.9, -4.0))),
        # Too long is not invalid.
        (0, dict(target=(1e6, 0.0, 0.0), v_max=1e-3)),
    ]
    for rule, change in table:
        reason = agree(GOOD | change, seen)
        require((reason.rule if reason else 0) == rule, rule, change, reason)
    lower, far = motion.check(**GOOD | dict(j_max=-INF)), motion.check_axes([-1.7e308], [1.7e308], [1], [1], [1])
    require(lower.rule == JERK and "0 or +infinity" in lower.text, lower)
    require(far.rule == DISTANCE and far.value == INF and far.text.endswith("is too large"), far)
    return len(table)


def nudged(rng, x):
    """x, or a double close to it: the edges of the rules."""
    kind = rng.randrange(6)
    if kind == 0:
        return x
    if kind == 1:
        return x * (1 + rng.choice((-1, 1)) * rng.choice((2e-16, 5e-13, 9.999e-13, 1.0001e-12, 1e-11)))
    if kind == 2:
        return math.nextafter(x * (1 + 1e-12), rng.choice((-INF, INF)))
    return math.nextafter(x, rng.choice((-INF, INF))) if kind == 3 else x * rng.uniform(0.0, 1.05)


def many(rng, count, seen):
    small = 0
    for i in range(count):
        huge = i % 3 == 0
        v, a, j = (1e9 * rng.uniform(0.9, 1.0) if huge else 10 ** rng.uniform(-2, 3) for _ in range(3))
        if rng.random() < 0.3:
            j = INF
        size = 10 ** rng.uniform(-12, -3) if huge and i % 2 else 1.0
        small += size < 1
        a0 = nudged(rng, a) * rng.choice((-1, 1, 0, 0.5)) * size
        af = nudged(rng, a) * rng.choice((-1, 1, 0, 0.5)) * size if j < INF or rng.random() < 0.1 else 0.0
        v0, vf = (nudged(rng, v) * rng.choice((-1, 1, 0, 0.5)) * size for _ in range(2))
        if j < INF and size == 1 and rng.random() < 0.6:
            # Speeds from which the accelerations lead right to the limit, or just past it.
            v0 = nudged(rng, v) - a0 * abs(a0) / (2 * j)
            vf = nudged(rng, v) + af * abs(af) / (2 * j)
        c = dict(current=(rng.uniform(-1, 1), v0, a0), target=(rng.uniform(-1, 1) * size, vf, af), v_max=v, a_max=a,
                 j_max=j, control=rng.choice(("position", "position", "velocity")))
        if rng.random() < 0.05:
            c[rng.choice(("v_max", "a_max", "j_max"))] = rng.choice((-1.0, NAN, 1e9, 1e-7))
        if rng.random() < 0.2:
            for name in rng.sample(("v_max", "a_max", "j_max"), rng.choice((1, 1, 2, 3))):
                c[name] = rng.choice((0.0, -0.0, INF, INF))
        if rng.random() < 0.05:
            name, k = rng.choice(("current", "target")), rng.randrange(3)
            c[name] = tuple(rng.choice((NAN, INF, -INF)) if i == k else x for i, x in enumerate(c[name]))
        agree(c, seen)
    return small


def joints(rng, count):
    """check_axes against plan_axes, on a line and not. Python passes joints with an infinite or a zero limit on to plan_joints
    (check_library_limits.py), so for those C is asked, which takes none."""
    seen = Counter()
    for _ in range(count):
        n = rng.randint(1, 6)
        c = {name: [rng.uniform(0.1, 5) for _ in range(n)] for name in ("start", "target", "v_max", "a_max", "j_max")}
        wrong = []
        for _ in range(rng.choice((0, 1, 1, 2, 3))):
            name, k = rng.choice(list(c)), rng.randrange(n)
            c[name][k] = rng.choice((NAN, INF, -INF) if name in ("start", "target") else (0.0, 1e9, INF, NAN, -1.0))
            wrong.append(k)
        if rng.random() < 0.1:
            k = rng.randrange(n)
            c["start"][k], c["target"][k] = -1.7e308, 1.7e308
            wrong.append(k)
        special = any(limit in (0.0, INF) for name in ("v_max", "a_max", "j_max") for limit in c[name])
        reason = motion._reason("motion_check_axes", *motion._joints(**c)) if special else motion.check_axes(**c)
        require((reason is None) == (not wrong), c, reason)
        rule = 0
        if reason:
            k, rule = reason.joint, reason.rule
            require(k == min(wrong), c, reason)
            order = [(SPEED, c["v_max"][k], is_limit), (ACCELERATION, c["a_max"][k], is_limit), (JERK, c["j_max"][k], is_limit),
                     (P0, c["start"][k], math.isfinite), (PF, c["target"][k], math.isfinite),
                     (DISTANCE, c["target"][k] - c["start"][k], math.isfinite)]
            first = next((r, x) for r, x, holds in order if not holds(x))
            require(first[0] == rule and same(first[1], reason.value), c, reason, first)
        seen[rule] += 1
        if special:
            seen["special"] += 1
            axes, count, _ = motion._joints(**c)
            for line in (0, 1):
                require(motion._function("motion_plan_axes")(axes, count, line, (motion._Trajectory * count)(), count) == 1, "motion_plan_axes", c)
            require(motion._function("motion_shortest_times")(axes, count, (ctypes.c_double * count)(), count) == 1, "motion_shortest_times", c)
            continue
        for call in (lambda: motion.plan_axes(**c), lambda: motion.plan_axes(**c, line=True),
                     lambda: motion.shortest_times(**c)):
            try:
                call()
                require(reason is None, c, reason)
            except motion.InvalidInput as error:
                require(reason is not None and error.reason.rule == rule and f"joint {reason.joint}: " in str(error), c, error)
    require(all(seen[rule] for rule in (0, "special", SPEED, ACCELERATION, JERK, P0, PF, DISTANCE)), "a rule of joints was not met", seen)


def joint_modes(rng, count):
    """An error of plan_joints says what `check` says of the joint that it names; a joint that is off has no reason. A start outside
    the limits, which `check` tells, is no error."""
    seen = Counter()
    good = motion.Joint((0, 0, 0), (1, 0, 0), 2, 5, 50)
    for _ in range(count):
        joints = [good._replace(mode=rng.choice(("time", "independent"))) for _ in range(rng.randint(1, 5))]
        k = rng.randrange(len(joints))
        change = rng.choice((dict(v_max=-1.0), dict(a_max=1e9), dict(j_max=NAN), dict(current=(0, NAN, 0)),
                             dict(target=(INF, 0, 0)), dict(target=(1, 3, 0)), dict(current=(0, 1.99, 4.9)), dict()))
        off = rng.random() < 0.2
        joints[k] = joints[k]._replace(**change, mode="off" if off else joints[k].mode)
        own = None if off else motion.check(*joints[k][:6])
        refused = math.isnan(joints[k].current[1]) if off else own is not None and own.rule not in (17, 18, 19)
        seen["outside"] += own is not None and not refused
        try:
            moves = motion.plan_joints(joints)
            require(not refused, joints, "accepted")
            require(not off or moves[k].jerk(0) == moves[k].jerk(9) == 0, joints, "a joint that is off has a jerk")
        except motion.InvalidInput as error:
            require(refused and error.joint == k and f"joint {k}: " in str(error), joints, error)
            told = error.reason
            require((told is None) == off, joints, error)
            if told:
                require((told.rule, told.joint, told.text) == (own.rule, k, own.text) and same(told.value, own.value), joints, error)
            seen["off" if off else own.rule] += 1
        else:
            seen[0] += 1
    met = {0, "off", "outside", SPEED, ACCELERATION, JERK, V0, PF, VF_PAST}
    require(met <= set(seen), "a kind of refused joint was not met", met - set(seen))


# ---- The jerk at a time.

def switches():
    """Seven phases of 1 s each: at a switch, the jerk of the phase that begins."""
    signs = [1, 0, -1, 0, -1, 0, 1, 0]
    for way in (1, -1):
        move = motion.plan(current=(0, 0, 0), target=(8 * way, 0, 0), v_max=2, a_max=1, j_max=1)
        require(move.duration == 7, move.duration)
        for k, sign in enumerate(signs):
            require(move.jerk(float(k)) == sign * way, way, k, move.jerk(float(k)))
            if k:
                require(move.jerk(math.nextafter(k, 0)) == signs[k - 1] * way, way, k)
        require(move.jerk(1e300) == 0, "after the end")
    for bad in (-1.0, NAN, INF):
        try:
            move.jerk(bad)
        except motion.InvalidInput as error:
            require("t is a finite time" in str(error), error)
        else:
            require(False, "accepted", bad)


def followed(move, t, step, jerk, room, least):
    """Whether the acceleration changes by the jerk times the time over some time after t.

    A step may cross a switch, or a short phase between two of the same jerk, so it is halved until it agrees. A step
    down to `least` still tells a wrong jerk from the right one."""
    start = F(move.sample(t).a)
    while step >= least:
        later = t + step
        if abs(F(move.sample(later).a) - start - F(jerk) * (F(later) - F(t))) <= room:
            return True
        step /= 2
    return False


def follow_jerk(rng, move, j, what):
    """The jerk of one motion under the jerk limit j, against its sampled accelerations. How many it compared."""
    end = move.duration
    require(end > 0, "takes no time", what)
    step = end * 1e-6
    # In a symmetric motion the middle is a switch: the last of these steps crosses it.
    times = [0.0] + [end * rng.random() for _ in range(30)] + [end / 2 - step / 2]
    top = max(abs(move.sample(t).a) for t in times + [end])
    room = F(top) / 2**50
    least = step / 2**30 if j == INF else float(100 * room / F(j))
    compared, moved = 0, 0
    for t in times:
        jerk = move.jerk(t)
        require(abs(jerk) <= j and (j < INF or jerk == 0), what, j, jerk)
        moved += jerk != 0
        if step >= least:
            require(followed(move, t, step, jerk, room, least), what, t, jerk)
            compared += 1
    require(moved > 0 or j == INF, "no jerk in a motion under a jerk limit", what)
    require(move.jerk(math.nextafter(end, INF) * (1 + 1e-9)) == 0, "after the end", what)
    return compared


# (control, a jerk limit, speeds at the ends, accelerations at the ends): one for each solver behind `plan`.
KINDS = [("velocity", False, True, True), ("velocity", True, True, False), ("velocity", True, True, True),
         ("position", False, False, False), ("position", False, True, False), ("position", True, False, False),
         ("position", True, True, False), ("position", True, True, True)]


def rates(rng, count):
    """The acceleration changes by the jerk times the time, relative to the motion's own acceleration."""
    compared, rows = 0, Counter()
    for i in range(count):
        control, limited, speeds, accelerations = KINDS[i % len(KINDS)]
        huge = i // len(KINDS) % 2
        v, a, j = (1e9 * rng.uniform(0.9, 1.0) if huge else rng.uniform(1, 9) for _ in range(3))
        size = 10 ** rng.uniform(-9, 0)
        j = j if limited else INF
        # States of the size of the move: what it reaches in its own time.
        time = (size / j) ** (1 / 3) if limited else math.sqrt(size / a)
        speed, acceleration = min(size / time, v / 2) * speeds, min(size / time**2, a / 2) * accelerations
        p, (v0, vf) = size * rng.choice((-1, 1)), (speed * rng.uniform(-0.5, 0.5) for _ in range(2))
        a0, af = (acceleration * rng.uniform(-0.5, 0.5) for _ in range(2))
        c = dict(current=(0.0, v0, a0), target=(p, vf, af if limited else 0.0), v_max=v, a_max=a, j_max=j, control=control)
        move = motion.plan(**c)
        rows[move._raw.row] += 1
        compared += follow_jerk(rng, move, j, c)
    require(set(rows) == set(range(7)), "a kind of trajectory was not met", rows)
    require(compared > 25 * count, "too few accelerations compared", compared)


def joint_rates(rng, count):
    """The same for the joints of plan_axes, whose limits are kept to within rounding."""
    compared = 0
    for i in range(count):
        n = rng.randint(1, 3)
        c = dict(start=[0.0] * n, target=[10 ** rng.uniform(-9, 0) * rng.choice((-1, 1)) for _ in range(n)])
        for name in ("v_max", "a_max", "j_max"):
            c[name] = [1e9 * rng.uniform(0.9, 1.0) if i % 2 else rng.uniform(1, 9) for _ in range(n)]
        for k, move in enumerate(motion.plan_axes(**c, line=i % 4 > 1)):
            compared += follow_jerk(rng, move, c["j_max"][k] * (1 + 2**-50), (c, k))
    require(compared > 25 * count, "too few accelerations compared", compared)


def no_time():
    """A motion that takes no time has the jerk 0, also where its acceleration jumps from one state to the other."""
    met = 0
    for control in ("position", "velocity"):
        for j in (9e8, 1.0, INF):
            for a0 in (0.0, 0.5) if (control, j) == ("velocity", INF) else (0.0,):
                move = motion.plan(current=(1, 0.25, a0), target=(1, 0.25, 0), v_max=9e8, a_max=9e8, j_max=j, control=control)
                require(move.duration == 0, control, j, a0, move.duration)
                for t in (0.0, -0.0, 5e-324, 1.0):
                    require(move.jerk(t) == 0, control, j, a0, t, move.jerk(t))
                    met += 1
    # Every kind of trajectory, with all its phases of length 0 and another acceleration at the end. The phases of row 3
    # are the differences of its accelerations, so it can only keep the one it has.
    word = lambda x: int.from_bytes(struct.pack("<d", x), "little")  # noqa: E731
    for row in range(7):
        af = 0.0 if row == 3 else 2.0
        words = [word(x) for x in (1.0, 0.0, 0.0, 1.0, 0.0, af, 3.0, 1.0)] + [0] * 5
        move = motion.Trajectory(motion._Trajectory(row, 0, (ctypes.c_uint64 * 13)(*words)))
        require(move.duration == 0 and move.sample(0).a == 0 and move.sample(1).a == af, "forged", row, move.duration)
        require(move.jerk(0.0) == 0 and move.jerk(-0.0) == 0, "forged", row, move.jerk(0.0))
        met += 1
    require(met == 7 * 4 + 7, "a motion without time was left out", met)


# ---- The reasons of a refused stop and of a refused cycle.

def refusal(call, *arguments, **named):
    try:
        call(*arguments, **named)
    except motion.InvalidInput as error:
        return error
    raise SystemExit(f"failed: not refused: {arguments} {named}")


def online(rng, count):
    """A refused stop and a refused update say why, by the state that is braked from, and leave the controller alone."""
    controller = motion.Controller(0.001)
    unused = refusal(controller.stop, 1, 1, 1)
    require(unused.reason is None, "a stop before the first cycle", unused)
    require(refusal(controller.stop, 1, -2, 1).reason.rule == ACCELERATION, "a stop before the first cycle")
    state, given = (0, 0, 0), dict(target=(1, 0, 0), v_max=10, a_max=4, j_max=30)
    for _ in range(150):
        state = controller.update(state, **given).state
    require(state.a > 3, state)
    before = bytes(controller._raw)
    for limits, rule, value in (((NAN, 4, 30), SPEED, NAN), ((10, 4, -1), JERK, -1.0)):
        for error in (refusal(controller.stop, *limits), refusal(motion.stop, state, *limits)):
            require(error.reason and error.reason.rule == rule and same(error.reason.value, value)
                    and error.reason.text in str(error), limits, error)
    for change, rule, value in ((dict(v_max=-1), SPEED, -1.0), (dict(target=(1, INF, 0)), VF, INF),
                                (dict(a_max=1, v_max=-1), SPEED, -1.0)):  # an acceleration past the limit is no reason
        error = refusal(controller.update, state, **given | change)
        require(error.reason and error.reason.rule == rule and same(error.reason.value, value), change, error)
    require(bytes(controller._raw) == before, "a refusal changed the controller")
    require(not controller.update(state, **given).new_calculation, "planned again after a refusal")
    # An acceleration past the limit is one to recover from, in both.
    recovering = motion.Controller(0.001)
    for _ in range(150):
        state = recovering.update((0, 0, 0) if _ == 0 else state, **given).state
    require(recovering.update(state, **given | dict(a_max=1)).new_calculation, "a lowered acceleration limit is refused")
    recovering.stop(10, 0.5, 30)
    # Any refused stop has a reason.
    refused = 0
    for _ in range(count):
        a, j = 10 ** rng.uniform(-8, 11), 10 ** rng.uniform(-8, 11)
        state = (0.0, rng.uniform(-9, 9), a * rng.uniform(-1.5, 1.5))
        try:
            motion.stop(state, 10.0, a, j)
        except motion.InvalidInput as error:
            require(error.reason is not None, state, a, j)
            refused += 1
        except motion.TrajectoryDuration:
            pass
    motion.stop(state_past := (0.0, 0.0, 3.0), 10.0, 1.0, 30.0)
    require(motion.check(state_past, (0, 0, 0), 10.0, 1.0, 30.0, "velocity").rule == A0_PAST, "a start outside is found by check")
    require(refused > count // 10, "too few refused stops", refused)


# ---- Own times.

def own_times(rng, count):
    small = 0
    for i in range(count):
        n = rng.randint(1, 5)
        huge = i % 2
        columns = dict(start=[0.0] * n, target=[(10 ** rng.uniform(-12, -3) if huge else rng.uniform(0.01, 9))
                                                * rng.choice((-1, 1)) for _ in range(n)])
        for name in ("v_max", "a_max", "j_max"):
            columns[name] = [1e9 * rng.uniform(0.9, 1.0) if huge else rng.uniform(0.1, 9) for _ in range(n)]
        small += huge
        own = motion.shortest_times(**columns)
        require(len(own) == n and all(t > 0 for t in own), columns, own)
        for t, pf, v, a, j in zip(own, *(columns[k] for k in ("target", "v_max", "a_max", "j_max"))):
            alone = motion.plan(current=(0, 0, 0), target=(pf, 0, 0), v_max=v, a_max=a, j_max=j).duration
            require(abs(t - alone) <= 1e-14 * alone, columns, t, alone)
            if huge and 2 * abs(pf) * j**2 < a**3 and pf * pf * j < 4 * v**3:
                # Neither limit is reached: 2 j r^3 = d, and the time is 4 r.
                require(abs(t - 4 * (abs(pf) / (2 * j)) ** (1 / 3)) <= 1e-13 * t, columns, t)
        common = max(move.duration for move in motion.plan_axes(**columns))
        require(abs(max(own) - common) <= 1e-12 * common, columns, own, common)
    require(small > 0, "no small moves under large limits")
    require(motion.shortest_times([0, 0], [0, 1], [1, 1], [1, 1], [1, 1])[0] == 0, "no distance takes no time")
    try:
        motion.shortest_times([0, 0], [1, 1e6], [1, 1e-3], [1, 1], [1, 1])
    except motion.TrajectoryDuration:
        pass
    else:
        require(False, "a joint of 1e9 s was accepted")


def main():
    rng = random.Random(20261224)
    seen = Counter()
    table = one_of_each(seen)
    small = many(rng, 6000, seen)
    require(small > 500, "too few small moves under limits near 1e9", small)
    met = set(range(4, 21)) - {DISTANCE} | {0}
    met |= {"NoMotion", "Unbounded", "LimitRange"}
    require(met <= set(seen), "rules that no input broke", met - set(seen))
    require(seen[0] > 1000 and sum(seen[rule] for rule in range(21)) == table + 6000, "too few accepted inputs", seen)
    joints(rng, 1500)
    joint_modes(rng, 600)
    switches()
    rates(rng, 240)
    joint_rates(rng, 60)
    no_time()
    online(rng, 1000)
    own_times(rng, 200)
    print(f"{table + 6000} inputs of one joint ({seen[0]} accepted, {small} small moves under limits near 1e9), "
          "1500 of several joints, 600 of joints with modes, 300 motions for the jerk, 1000 stops, 200 for the own "
          "times: all agree")


if __name__ == "__main__":
    main()
