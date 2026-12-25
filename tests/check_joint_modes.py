"""Tests the joint modes of the shared library, through python/motion, and compares them with Ruckig.

    MOTION_LIBRARY=build/libmotion.so python tests/check_joint_modes.py
    ... check_joint_modes.py cases > cases.txt; (Ruckig's harness) < cases.txt > ruckig.txt
    MOTION_LIBRARY=... python tests/check_joint_modes.py against cases.txt ruckig.txt

The checker decides from "The first version" in spec/many-axes-modes.md
alone who answers for each joint and which joint an error names, asks `plan` or `plan_axes` for that answer (check_library.py and check_axes.py check
those), and expects the same words. The motion of a joint that is off, and the speed of every joint until the last one
has ended, it computes itself, in exact arithmetic.

A group that starts or arrives moving has to get the motions that it gets without the other joints, and those are checked by themselves: one
duration for all, the states at both ends, the limits, that position, speed and acceleration belong together, and on fractions
(check_durations.py) that no shorter duration is possible, or no smaller number of cycles.
Of several joints on a line the checker finds the reference and its limits by the spec, and compares every other one with it.

Ruckig is used through its public interface, with one synchronization and one control for each joint. The fastest
motion of a joint by itself, and that of joints on a line, is only one, so its states are compared at several times. Of a group that is
only to arrive together, the duration is compared.

Three things that Ruckig does otherwise are told apart by its own answer, counted, and not compared (*Compared with
Ruckig* in the spec): it leaves the line between two points at rest, it stretches a group to the end of a longer joint
outside it, and it gives some joints that are off the position 0.
"""
import itertools
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402
from check_durations import possible_from  # noqa: E402
from motion import Joint  # noqa: E402

CALLS = 3000
MODES = ("time", "time_if_necessary", "line", "independent", "off")
CLOSE = 1e-12  # how near the speed test may be to its limit before the rounded durations cannot decide it
TIMES = 6  # as many as the harness samples


# ---- What the spec says

def at_rest(state):
    return state[1] == 0 and state[2] == 0


def stands(joint):
    there = joint.control == "velocity" or joint.current[0] == joint.target[0]
    still = joint.current[1] == 0 and (joint.current[2] == 0 or joint.j_max == math.inf)  # without a jerk limit a0 is not used
    return still and at_rest(joint.target) and there


def grouped(joint):
    if joint.mode == "time_if_necessary":
        return not at_rest(joint.target)
    return joint.mode in ("time", "line") and not stands(joint)


def rest_to_rest(joint):
    return joint.control == "position" and at_rest(joint.current) and at_rest(joint.target) and joint.j_max != math.inf


def words(trajectory):
    raw = trajectory._raw
    if isinstance(trajectory, motion.GroupTrajectory):
        return ("group", raw.shared, raw.spare, *raw.words)
    return (raw.row, raw.flip, *raw.words)


class Refusal(str):
    """The name of an error, and the place of the joint that it names."""

    def __new__(cls, name, joint=None):
        made = super().__new__(cls, name)
        made.joint = joint
        return made


def attempt(call):
    """The answer, or the error as a Refusal."""
    try:
        return call()
    except motion.Error as error:
        return Refusal(type(error).__name__, error.joint)


def alone(joint):
    return attempt(lambda: motion.plan(joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control))


def as_before(joints, group, pace):
    """Whether plan_axes answers for the group: its shortest duration, from rest to rest, all on the line or none."""
    return not pace and all(rest_to_rest(joints[i]) for i in group) and len({joints[i].mode == "line" for i in group}) == 1


def parts(joint):
    """The numbers of a joint that are proportional on a line, in the order in which the reference is chosen."""
    placed = joint.control == "position"
    return (joint.current[1], joint.target[1], joint.target[2], 0.0 if joint.j_max == math.inf else joint.current[2],
            joint.target[0] - joint.current[0] if placed else 0.0)


def ratio(joint, reference):
    """How many times as far as the reference this joint moves. The acceleration at the start says nothing of a joint without a jerk limit."""
    for c, (mine, its) in enumerate(zip(parts(joint), parts(reference))):
        if its != 0 and (c != 3 or joint.j_max != math.inf):
            return Fraction(mine) / Fraction(its)
    return Fraction(1)


def on_line(joint, reference):
    r = ratio(joint, reference)
    if joint.control != reference.control:
        return False
    told = 4 if joint.j_max != math.inf else 3
    if any(abs(Fraction(x) - r * Fraction(y)) > abs(Fraction(x)) / 10**12 for x, y in zip(parts(joint)[:told], parts(reference)[:told])):
        return False
    if joint.control == "velocity":
        return True
    (p, pf), (q, qf) = ((Fraction(j.current[0]), Fraction(j.target[0])) for j in (joint, reference))
    way = Fraction(parts(joint)[4])
    if abs(way - (pf - p)) > abs(way) / 2**51:
        return False
    return abs(pf - p - r * (qf - q)) <= abs(way) / 10**10 + (abs(p) + abs(pf) + abs(r) * (abs(q) + abs(qf))) / 2**50


def line_of(members):
    """For several joints on a line: the reference with the limits that hold for all, and the joints that could be it, the one that is first;
    or None and the joints that are not on the line."""
    line = [i for i, joint in enumerate(members) if joint.mode == "line"]
    able = [i for i in line if members[i].j_max != math.inf] or line
    for c in range(5):
        most = max(abs(parts(members[i])[c]) for i in able)
        if most != 0 or c == 4:
            break
    leaders = [i for i in able if abs(parts(members[i])[c]) == most]
    one = members[leaders[0]]
    off = [i for i in line if not on_line(members[i], one)]
    if off:
        return None, off

    def least(limit):
        found = [toward_zero(Fraction(limit(members[i])) / abs(r)) for i in line
                 for r in [ratio(members[i], one)] if r != 0 and limit(members[i]) != math.inf]
        return min(found, default=math.inf)
    return one._replace(current=(one.current[0], one.current[1], parts(one)[3]), j_max=least(lambda j: j.j_max), a_max=least(lambda j: j.a_max),
                        v_max=least(lambda j: j.v_max) if one.control == "position" else one.v_max), leaders


def line_fault(members):
    """The joints of which one is named, if the joints on a line have no motion there."""
    if sum(joint.mode == "line" for joint in members) < 2:
        return []
    reference, named = line_of(members)
    return named[:1] if reference is None or alone(reference) == "InvalidInput" else []


def questions_of(members):
    """What the group is asked: several joints on a line are asked together, as their reference."""
    if sum(joint.mode == "line" for joint in members) < 2:
        return members
    return [line_of(members)[0], *(joint for joint in members if joint.mode != "line")]


def expected(joints, pace={}):
    """The trajectory of each joint, None for one that is off, or the possible errors. `pace` has the settings of the call."""
    own = [None if joint.mode == "off" else alone(joint) for joint in joints]
    errors = {answer for answer in own if isinstance(answer, str)}
    if any(joint.mode == "off" and not all(map(math.isfinite, joint.current)) for joint in joints):
        errors.add("InvalidInput")
    if errors:
        return errors
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    if len(group) > 1 or group and pace:
        members = [joints[i] for i in group]
        if as_before(joints, group, pace):
            moved = attempt(lambda: motion.plan_axes(
                [m.current[0] for m in members], [m.target[0] for m in members], [m.v_max for m in members],
                [m.a_max for m in members], [m.j_max for m in members], line=members[0].mode == "line"))
        elif line_fault(members):
            return {"NoLine"}
        else:
            moved = attempt(lambda: motion.plan_joints(members, **pace))  # group_problems looks at these
        if isinstance(moved, str):
            return {moved}
        for i, trajectory in zip(group, moved):
            own[i] = trajectory
    return own


def question(joint):
    """The joint as check_durations.py writes it."""
    (p, v, a), (pf, vf, af) = joint.current, joint.target
    if joint.control == "position":
        if joint.j_max != math.inf:
            return (pf - p, v, a, vf, af, joint.v_max, joint.a_max, joint.j_max)
        return "level", (p, pf, v, vf, joint.v_max, joint.a_max)
    if joint.j_max != math.inf:
        return "level", (v, vf, a, af, joint.a_max, joint.j_max)
    return "ramp", (v, vf, joint.a_max)


def shorter(members, pace, before=None, cycles=None):
    """Whether a duration below `before`, or fewer than `cycles`, is possible; without them, any up to 7000 s."""
    asked = list(map(question, members))
    least = Fraction(pace.get("min_duration", 0))
    if "cycle" in pace:
        unit = Fraction(pace["cycle"])
        most = math.floor(7000 / unit) if cycles is None else cycles - 1
        return possible_from(asked, math.ceil(least / unit), most, unit) is not None
    most = Fraction(7000) if before is None else Fraction(math.nextafter(before, 0.0))
    return before != 0 and possible_from(asked, least, most) is not None


def group_problems(members, pace):
    """What is wrong with the motions of a group that plan_axes does not answer for."""
    asked = questions_of(members)
    answer = attempt(lambda: motion.plan_joints(members, **pace))
    if answer == "TrajectoryDuration" and answer.joint is None:
        return ["refused as too long, but a duration is possible"] if shorter(asked, pace) else []
    if isinstance(answer, str):
        return [f"a group is refused with {answer}, joint {answer.joint}"]
    ends = {trajectory.duration for trajectory in answer}
    if len(ends) != 1 or not all(isinstance(trajectory, motion.GroupTrajectory) for trajectory in answer):
        return [f"a group ends at {sorted(ends)}"]
    last, wrong = ends.pop(), []
    if "cycle" in pace:
        exact = answer.cycles * Fraction(pace["cycle"])
        if not exact <= Fraction(last) or last and Fraction(math.nextafter(last, 0.0)) >= exact:
            wrong.append(f"{last} is not the end of {answer.cycles} cycles")
    elif answer.cycles is not None:
        wrong.append("cycles without a cycle")
    if last < pace.get("min_duration", 0):
        wrong.append(f"{last} is before the least duration")
    # A group that ends with its slowest joint cannot be faster: that joint's own time is the least.
    if pace or last > max(alone(joint).duration for joint in asked) * (1 + CLOSE):
        if shorter(asked, pace, last, answer.cycles):
            wrong.append(f"lasts {last}, and less is possible")
    for i, (joint, trajectory) in enumerate(zip(members, answer)):
        wrong += [f"joint {i} of the group {what}" for what in motion_problems(joint, trajectory, last)]
    if asked is not members:
        wrong += line_problems(members, answer, last)
    return wrong


def line_problems(members, answer, last, steps=23):
    """Whether the joints on a line are at the same share of their motions at every time."""
    line = [(joint, trajectory) for joint, trajectory in zip(members, answer) if joint.mode == "line"]
    named = line_of(members)[1][0]
    reference, its = members[named], answer[named]
    for k in range(1, steps):
        t = last * k / steps
        there = its.sample(t)
        for joint, trajectory in line:
            here, r = trajectory.sample(t), float(ratio(joint, reference))
            far, way = here.p - joint.current[0], r * (there.p - reference.current[0])
            rounding = 1e-15 * (abs(here.p) + abs(joint.current[0]) + abs(r) * (abs(there.p) + abs(reference.current[0])))
            if (abs(far - way) > 1e-12 * abs(way) + rounding or abs(here.v - r * there.v) > 1e-14 * abs(here.v)
                    or abs(here.a - r * there.a) > 1e-14 * abs(here.a)):
                return [f"the line is left at {t}: {tuple(here)}, and {r} times {tuple(there)}"]
    return []


def motion_problems(joint, trajectory, last, steps=40):
    """The states of a motion of the duration `last`: its ends, the limits, and that they belong together."""
    wrong = []
    placed, jerky = joint.control == "position", joint.j_max != math.inf
    first = trajectory.sample(0.0)
    if tuple(first)[:2] != tuple(joint.current)[:2] or jerky and first.a != joint.current[2]:
        wrong.append(f"starts at {tuple(first)}")
    held = trajectory.sample(last)
    if last > 0 and (held.v, held.a) != tuple(joint.target)[1:] or placed and held.p != joint.target[0]:
        wrong.append(f"holds {tuple(held)}")
    if last == 0:
        return wrong
    # How far the motion itself goes, how fast and how hard: errors are shares of these.
    (p, v, a), (pf, vf, af) = joint.current, joint.target
    a = a if jerky else 0.0
    path = [first._replace(a=a)]
    path += [trajectory.sample(last * k / steps if k < steps else math.nextafter(last, 0.0)) for k in range(1, steps + 1)]
    h = last / steps
    fast, hard = max(abs(s.v) for s in path), max(abs(s.a) for s in path)
    far = max(abs(s.p - p) for s in path) + fast * last
    end = path[-1]
    if placed and abs(end.p - pf) > 1e-9 * far + 1e-15 * abs(p) or abs(end.v - vf) > 1e-9 * (fast + hard * last):
        wrong.append(f"ends at {tuple(end)}")
    if jerky and abs(end.a - af) > 1e-9 * (hard + joint.j_max * last * 1e-3):
        wrong.append(f"ends with the acceleration {end.a}")
    room = 1 + 1e-9
    if hard > joint.a_max * room or placed and fast > joint.v_max * room:
        wrong.append(f"reaches the speed {fast} and the acceleration {hard}")
    for one, two in zip(path, path[1:]):
        if jerky and abs(two.a - one.a) > joint.j_max * h * room + 1e-14 * hard:
            wrong.append("changes its acceleration faster than its jerk limit")
        if abs(two.v - one.v) > joint.a_max * h * room + 1e-14 * fast:
            wrong.append("changes its speed faster than its acceleration limit")
        # The trapezoid rule is off by at most a_max h^2 / 4, and by j_max h^3 / 12 with a jerk limit.
        off = abs(two.p - one.p - (one.v + two.v) / 2 * h)
        if off > (joint.a_max * h * h / 4) * room + 1e-14 * (far + abs(p) + abs(end.p)):
            wrong.append("is not where its speed takes it")
        if jerky and abs(two.v - one.v - (one.a + two.a) / 2 * h) > joint.j_max * h * h / 4 * room + 1e-14 * (fast + hard * h):
            wrong.append("has not the speed that its acceleration gives")
    return wrong[:3]


def named_problems(joints, answer, pace={}):
    """Whether the joint that an error names caused it, by the table "Which joint" of the spec."""
    own = [None if joint.mode == "off" else alone(joint) for joint in joints]
    for i, joint in enumerate(joints):
        if joint.mode == "off" and not all(map(math.isfinite, joint.current)):
            own[i] = Refusal("InvalidInput")
    first = next(((str(found), i) for i, found in enumerate(own) if isinstance(found, str)), None)
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    at = answer.joint
    if answer in ("InvalidInput", "TrajectoryDuration"):
        right = (str(answer), at) == first if first else at is None and (len(group) > 1 or bool(group and pace))
    elif at not in range(len(joints)):
        right = False
    elif answer == "NoLine":
        right = not as_before(joints, group, pace) and at in [group[i] for i in line_fault([joints[i] for i in group])]
    else:
        planned = expected(joints, pace)
        right = overruns(joints, planned, only=at) != "no" and all(overruns(joints, planned, only=i) != "yes" for i in range(at))
    return [] if right else [f"{answer} names joint {at}"]


def overruns(joints, trajectories, only=None):
    """Whether some joint, or joint `only`, passes its speed limit before the last one ends: "yes", "no", or "close"."""
    ends = [Fraction(0) if t is None else Fraction(t.duration) for t in trajectories]
    last = max(ends)
    answer = "no"
    for i, (joint, end) in enumerate(zip(joints, ends)):
        if only not in (None, i) or joint.mode == "off" or joint.control != "position" or joint.target[2] == 0:
            continue
        speed = abs(Fraction(joint.target[1]) + Fraction(joint.target[2]) * (last - end))
        over = float(speed / Fraction(joint.v_max) - 1 - Fraction(1, 10**12))
        room = CLOSE * 1e-3 + 1e-15 * float(last) * abs(joint.target[2]) / joint.v_max
        if abs(over) <= room:
            answer = "close"
        elif over > 0:
            return "yes"
    return answer


# ---- The checks

def toward_zero(x):
    """The exact number x as a sample gives it."""
    y = float(x)
    return math.nextafter(y, 0.0) if abs(Fraction(y)) > abs(x) else y


def drift_problems(joint, trajectory):
    wrong = []
    p, v, a = map(Fraction, joint.current)
    if trajectory.duration != 0:
        wrong.append(f"lasts {trajectory.duration}")
    for t in (0.0, 1e-9, 0.37, 2.0, 1234.5):
        s = Fraction(t)
        want = tuple(map(toward_zero, (p + v * s + a * s * s / 2, v + a * s, a)))
        got = trajectory.sample(t)
        if tuple(got) != want:
            wrong.append(f"at {t} it is at {tuple(got)}, not {want}")
    return wrong


def speed_problems(joint, trajectory, last):
    """The speed of a planned joint in position control, until all have ended."""
    bound = Fraction(joint.v_max) * (1 + Fraction(2, 10**12))
    return [f"moves at {trajectory.sample(t).v} at {t}, over {joint.v_max}"
            for t in (last * k / 16 for k in range(1, 17))
            if t > 0 and abs(Fraction(trajectory.sample(t).v)) > bound]


def problems(joints, answer, want=None, pace={}):
    """What is wrong with an answer: a list of trajectories, or the name of an error."""
    want = expected(joints, pace) if want is None else want
    if isinstance(want, set):
        return [] if isinstance(answer, str) and answer in want else [f"answered {answer!r}, not {want}"]
    after = overruns(joints, want)
    if answer == "SpeedLimit":
        return ["refused for a speed that stays within the limit"] if after == "no" else []
    if isinstance(answer, str):
        return [f"refused with {answer}"]
    if len(answer) != len(joints):
        return [f"{len(answer)} trajectories for {len(joints)} joints"]
    wrong = ["a joint passes its speed limit after its end, without an error"] if after == "yes" else []
    last = max(trajectory.duration for trajectory in answer)
    for i, (joint, got, whose) in enumerate(zip(joints, answer, want)):
        if joint.mode == "off":
            found = drift_problems(joint, got)
        else:
            found = [] if words(got) == words(whose) else ["is another motion than the one expected"]
            if joint.control == "position":
                found += speed_problems(joint, got, last)
        wrong += [f"joint {i} ({joint.mode}) {what}" for what in found]
    return wrong


# ---- Calls

def between(rng, low, high):
    return math.exp(rng.uniform(math.log(low), math.log(high)))


def joint(rng, kind, mode):
    v, a = between(rng, 0.1, 20), between(rng, 0.1, 50)
    j = math.inf if rng.random() < 0.15 else between(rng, 1, 500)
    control = "position"
    p0, pf = rng.uniform(-3, 3), rng.uniform(-3, 3)
    current, target = (p0, 0.0, 0.0), (pf, 0.0, 0.0)
    if kind == "rest":
        j = between(rng, 1, 500)
    elif kind == "stands":
        control = rng.choice(("position", "velocity"))
        target = current if rng.random() < 0.8 else (current[0], -0.0, 0.0)
    elif kind == "velocity":
        control = "velocity"
        af = 0.0 if j == math.inf or rng.random() < 0.5 else rng.uniform(-a, a)
        current, target = (p0, rng.uniform(-v, v), rng.uniform(-a, a)), (pf, rng.uniform(-v, v), af)
    else:
        # Slow enough that the acceleration can be removed within the speed limit.
        room = 0.0 if j == math.inf else min(a, math.sqrt(v * j)) * 0.7
        a0 = rng.choice((0.0, rng.uniform(-room, room)))
        af = 0.0 if rng.random() < 0.6 else rng.uniform(-room, room)
        current = (p0, rng.uniform(-v, v) / 2, a0)
        target = (pf, rng.choice((0.0, rng.uniform(-v, v) / 2)), af)
    if mode == "off" and rng.random() < 0.5:
        # Nothing but the current state is read.
        target, v, a, j = (math.nan, math.inf, -1.0), -1.0, math.nan, 0.0
    return Joint(current, target, v, a, j, control, mode)


def moving_line(rng, size):
    """Joints that start and end in motion on a line, or nearly all of them."""
    kind = rng.choice(("move", "move", "move", "velocity", "rest"))
    one = joint(rng, kind, "line")
    if rng.random() < 0.1 and one.control == "position":
        one = one._replace(target=(one.current[0], *one.target[1:]))
    made = []
    for _ in range(size):
        r = rng.choice((-1, 1)) * (1.0 if rng.random() < 0.1 else between(rng, 0.01, 10))
        p = rng.uniform(-3, 3)
        far = one.target[0] - one.current[0] if one.control == "position" else rng.uniform(-3, 3)
        limits = [abs(r) * limit * between(rng, 1, 4) for limit in one[2:5]]
        made.append(Joint((p, r * one.current[1], r * one.current[2]), (p + r * far, r * one.target[1], r * one.target[2]), *limits, one.control, "line"))
    if one.target[2] == 0 and rng.random() < 0.2:  # one of them without a jerk limit: its acceleration at the start is not looked at
        i = rng.randrange(size)
        made[i] = made[i]._replace(j_max=math.inf, current=(*made[i].current[:2], rng.choice((made[i].current[2], 0.0, math.nan))))
    if rng.random() < 0.15:  # one of them leaves the line, by much or by little
        i, off = rng.randrange(size), 1 + rng.choice((-1, 1)) * between(rng, 1e-9, 1)
        p, v, a = made[i].target
        made[i] = made[i]._replace(target=(p, v * off, a)) if v else made[i]._replace(target=(p + off, v, a))
    if rng.random() < 0.1:  # a limit that one of them cannot keep at the speed of the others
        i = rng.randrange(size)
        made[i] = made[i]._replace(v_max=made[i].v_max * 0.3, a_max=made[i].a_max * 0.3)
    return made


def calls(rng, count):
    for _ in range(count):
        size = rng.choice((1, 2, 3, 6, 7, 32))
        if rng.random() < 0.2:  # joints that move on a line, among others
            line = moving_line(rng, max(2, min(size, 7)))
            rest = [joint(rng, rng.choice(("rest", "move", "velocity")), rng.choice(("time", "independent", "off")))
                    for _ in range(rng.choice((0, 0, 1, 2)))]
            mixed = line + rest
            rng.shuffle(mixed)
            yield mixed
            continue
        style = rng.random()
        if style < 0.35:  # a group that can be planned, among others
            shared = rng.choice(("time", "line"))
            pairs = [("rest", shared) if rng.random() < 0.6 else
                     (rng.choice(("rest", "move", "velocity")), rng.choice(("independent", "off"))) for _ in range(size)]
        elif style < 0.6:  # no group, or one of one joint
            pairs = [(rng.choice(("rest", "move", "velocity", "stands")), rng.choice(("independent", "off")))
                     for _ in range(size)]
            pairs[rng.randrange(size)] = (rng.choice(("move", "velocity")), rng.choice(MODES))
        elif style < 0.8:  # only as much as needed: whoever stops can wait
            pairs = [(rng.choice(("rest", "stands")), rng.choice(("time_if_necessary", "independent"))) for _ in range(size)]
        elif style < 0.95:  # a group that moves, among others
            pairs = [(rng.choice(("rest", "move", "move", "velocity", "stands")),
                      rng.choice(("time", "time", "time_if_necessary", "independent", "off"))) for _ in range(size)]
        else:
            pairs = [(rng.choice(("rest", "move", "velocity", "stands")), rng.choice(MODES)) for _ in range(size)]
        yield [joint(rng, kind, mode) for kind, mode in pairs]


REST = Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
# Each takes less than 7000 s alone, and more on the line: one is held back by its speed, the other by its acceleration.
LONG_LINE = [Joint((0, 0, 0), (6000, 0, 0), 1, 100, 1000, mode="line"), Joint((0, 0, 0), (12, 0, 0), 100, 1e-6, 1000, mode="line")]
FIXED = [
    # Broken values: in one joint, and in a joint that is off, where only the state counts.
    [REST, REST._replace(v_max=-1)], [REST, REST._replace(current=(math.nan, 0, 0), mode="off")],
    [REST._replace(current=(0, 0, math.inf), mode="off")], [REST._replace(target=(1e9, 0, 0), mode="independent"), REST],
    [REST, REST._replace(target=(1e9, 0, 0))],
    # The spec's blocked example: both joints move, and the least common duration, 4 s, is not one of theirs.
    [Joint((0, 1, 0), (0, 1, 0), 1, 1), Joint((0, 0, 0), (1, 0, 0), 1, 1)],
    [Joint((0, 1, 0), (0, 1, 0), 1, 1, 1), REST],
    # Line with a joint that moves already, Line next to Time, and rest to rest without a jerk limit.
    [REST._replace(mode="line"), REST._replace(current=(0, 0.1, 0), mode="line")],
    [REST._replace(mode="line"), REST], [REST._replace(j_max=math.inf), REST._replace(j_max=math.inf)],
    # A joint that stands does not count, whatever its mode is.
    [REST._replace(mode="line"), REST._replace(target=(0, 0, 0))],
    [REST._replace(target=(0, 0, 0)), Joint((0, 0.5, 0), (3, 0.5, 0), 1, 1, 1)],
    # Without a jerk limit the current acceleration is not used, so these stand too, and the others are a group.
    *([REST, Joint((2, 0, a), (2, 0, 0), 1, 1, math.inf, control), REST._replace(target=(2, 0, 0))]
      for a in (0.5, -3.0, math.nan) for control in ("position", "velocity")),
    # Everything off.
    [REST._replace(current=(1, -2, 0.5), mode="off")] * 3,
    # It ends with an acceleration while the other still moves: over the limit, and within it.
    [Joint((0, 0, 0), (0.5, 0, 1), 1, 1, 1, mode="independent"), REST._replace(target=(10, 0, 0), mode="independent")],
    [Joint((0, 0, 0), (0.5, 0, 0.001), 1, 1, 1, mode="independent"), REST._replace(target=(10, 0, 0), mode="independent")],
    # The same in velocity control, which has no speed limit.
    [Joint((0, 0, 0), (0, 0, 1), 1, 1, 1, "velocity", "independent"), REST._replace(target=(10, 0, 0), mode="independent")],
    # Two that pass their speed limits: the first is named.
    [REST._replace(target=(10, 0, 0), mode="independent"), *[Joint((0, 0, 0), (0.5, 0, 1), 1, 1, 1, mode="independent")] * 2],
    # Several errors at once: the first is given, whichever it is.
    [REST, REST._replace(v_max=-1), REST._replace(a_max=-1)], [REST._replace(target=(1e9, 0, 0)), REST._replace(v_max=-1)],
    [REST._replace(v_max=-1), REST._replace(target=(1e9, 0, 0))],
    LONG_LINE,
    # Each can remove its acceleration within its speed limit, but not at the least speed limit and the least jerk limit of both.
    [Joint((0, 0.9, 1), (1, 0, 0), 1, 2, 100, mode="line"), Joint((0, 0.9, 1), (1, 0, 0), 5, 2, 1, mode="line")],
    # Nothing moves but the acceleration at the start, which the first joint does not have.
    [Joint((0, 0, 5), (0.2, 0, 0), 1, 2, math.inf, mode="line"), Joint((0, 0, 1), (0.1, 0, 0), 1, 2, 10, mode="line")],
    # 0 and -0 are one place and one speed.
    [REST._replace(target=(-0.0, -0.0, 0.0)), REST],
]


def near(one, two):
    """Whether two trajectories are the same up to rounding."""
    if abs(one.duration - two.duration) > 1e-12 * one.duration:
        return False
    times = [one.duration * k / 7 for k in range(1, 7)]
    return all(abs(x - y) <= 1e-9 * (1 + abs(x)) for t in times for x, y in zip(one.sample(t), two.sample(t)))


def settings(rng):
    """What a call says of the duration of its group: mostly nothing."""
    pace = {}
    if rng.random() < 0.2:
        pace["min_duration"] = between(rng, 0.01, 60)
    if rng.random() < 0.2:
        pace["cycle"] = rng.choice((0.001, 0.002, 0.004, between(rng, 1e-4, 0.1)))
    return pace


def axes_problems(rng, count=300):
    """Python's plan_axes with states in the place of positions: the words and errors of plan_joints."""
    def key(answer):
        return (str(answer), answer.joint) if isinstance(answer, str) else [words(one) for one in answer]

    wrong, planned = [], 0
    for n in range(count):
        joints = moving_line(rng, rng.randint(1, 8)) if n % 2 else [joint(rng, "move", "time") for _ in range(rng.randint(1, 8))]
        joints = [j._replace(control="position", mode="line" if n % 2 else "time") for j in joints]
        limits = [[getattr(j, name) for j in joints] for name in ("v_max", "a_max", "j_max")]
        here = attempt(lambda: motion.plan_axes([j.current for j in joints], [j.target for j in joints], *limits, line=bool(n % 2)))
        there = attempt(lambda: motion.plan_joints(joints))
        planned += not isinstance(there, str)
        if key(here) != key(there):
            wrong.append(f"plan_axes and plan_joints differ for {joints}")
    return wrong if planned > count / 4 else wrong + [f"only {planned} of {count} moves of plan_axes are planned"]


def check(seed=11, count=CALLS):
    rng = random.Random(seed)
    counts, failures, groups, lines = {}, 0, 0, 0
    for joints in itertools.chain(FIXED, calls(rng, count)):
        pace = settings(rng)
        answer = attempt(lambda: motion.plan_joints(joints, **pace))
        wrong = problems(joints, answer, pace=pace)
        if isinstance(answer, str) and not wrong:
            wrong = named_problems(joints, answer, pace)
        members = [joint for joint in joints if grouped(joint)]
        too_long = answer == "TrajectoryDuration" and answer.joint is None
        if ((not isinstance(answer, str) or too_long) and (len(members) > 1 or members and pace)
                and not as_before(members, range(len(members)), pace)):
            wrong += group_problems(members, pace)
            groups += 1
            lines += questions_of(members) is not members
            if not too_long and any(isinstance(got, motion.GroupTrajectory) != grouped(joint) for joint, got in zip(joints, answer)):
                wrong.append("a joint outside the group has a motion of the group, or the other way round")
        # The order of the joints changes nothing but the order of the answers.
        order = list(range(len(joints)))
        rng.shuffle(order)
        again = attempt(lambda: motion.plan_joints([joints[i] for i in order], **pace))
        if isinstance(answer, str) or isinstance(again, str):
            # Of several joints at fault another one can come first, so the second error is judged like the first.
            moved = [joints[i] for i in order]
            same = isinstance(answer, str) and isinstance(again, str) and not problems(moved, again, pace=pace) + named_problems(moved, again, pace)
        else:
            same = [words(answer[i]) for i in order] == [words(t) for t in again]
            if not same and questions_of(members) is not members and len(line_of(members)[1]) > 1:
                # Joints that could each be the reference: the first one is, so the last digits may differ.
                same = all(near(answer[i], t) for i, t in zip(order, again))
        if not same:
            wrong.append("another order of the joints gets another answer")
        name = answer if isinstance(answer, str) else "planned"
        counts[name] = counts.get(name, 0) + 1
        for what in wrong[:3]:
            failures += 1
            print(f"{what}\n    {joints} {pace}")
    print(f"{sum(counts.values())} calls ({', '.join(f'{n} {name}' for name, n in sorted(counts.items()))}), "
          f"{failures} failures. {groups} groups that move or have a setting were checked by themselves, {lines} with joints on a line")
    # A cycle out of range is an error of the group as a whole, and nothing without a group.
    for joints, right in (([REST, REST], ("InvalidInput", None)), ([REST._replace(mode="independent")], None)):
        got = attempt(lambda: motion.plan_joints(joints, cycle=1e-9))
        if (str(got), got.joint) != right if isinstance(got, str) else right is not None:
            failures += 1
            print(f"a cycle of 1e-9 s: {got!r}")
    # 0 cycles is an answer of a group that is there at once, and None says that there is no group.
    there = [Joint((0, 1, 0), (0, 1, 0), 1, 1)] * 2
    for what in group_problems(there, {"cycle": 0.001}):
        failures += 1
        print(f"a group that is there at once: {what}")
    for joints, right in ((there, 0), ([REST._replace(mode="independent")], None)):
        got = attempt(lambda: motion.plan_joints(joints, cycle=0.001))
        if isinstance(got, str) or got.cycles != right:
            failures += 1
            print(f"{got!r} has not {right} cycles")
    whole = attempt(lambda: motion.plan_joints(LONG_LINE))
    if (str(whole), getattr(whole, "joint", 0)) != ("TrajectoryDuration", None):
        failures += 1
        print(f"a line that takes too long only together: {whole!r}")
    for what in axes_problems(rng):
        failures += 1
        print(what)
    needed = {"planned", "InvalidInput", "TrajectoryDuration", "NoLine", "SpeedLimit"}
    if needed - counts.keys() or groups < 300 or lines < 200:
        print(f"no call got {needed - counts.keys()}, and {groups} groups moved, {lines} on a line")
        return 1
    return 1 if failures else 0


# ---- Ruckig

def compared(rng, count):
    """Calls that both can answer: no nonsense in a joint that is off, and one direction of a group."""
    for joints in calls(rng, count):
        clean = [j if math.isfinite(j.v_max) and j.v_max > 0 and j.a_max > 0 and j.j_max > 0 else
                 j._replace(target=(0.0, 0.0, 0.0), v_max=1.0, a_max=1.0, j_max=1.0) for j in joints]
        if not isinstance(expected(clean), set):
            yield clean


def cases():
    for i, joints in enumerate(compared(random.Random(23), 1500)):
        fields = [str(len(joints))]
        for j in joints:
            fields += [str(MODES.index(j.mode)), "1" if j.control == "velocity" else "0"]
            p, v, a = j.current
            if j.j_max == math.inf and math.isnan(a):
                a = 0.0  # it is not read without a jerk limit, but Ruckig refuses the call
            fields += [repr(float(x)) for x in (p, v, a, *j.target, j.v_max, j.a_max, j.j_max)]
        print(f"c{i} joints", *fields)
    return 0


def read(line):
    fields = line.split()
    joints = []
    for i in range(int(fields[2])):
        part = fields[3 + 11 * i:14 + 11 * i]
        x = [float(word) for word in part[2:]]
        joints.append(Joint(tuple(x[:3]), tuple(x[3:6]), *x[6:], control=("position", "velocity")[int(part[1])],
                            mode=MODES[int(part[0])]))
    return fields[0], joints


def off_the_line(joints, position):
    """Whether Ruckig's joints with "line" are at different shares of their ways at some time."""
    line = [i for i, j in enumerate(joints) if grouped(j) and j.mode == "line"]
    one = line[line_of([joints[i] for i in line])[1][0]]
    for k in range(TIMES - 1):  # after the end, joints in velocity control go on, and the others may
        gone = position(k, one) - joints[one].current[0]
        for i in line:
            r = float(ratio(joints[i], joints[one]))
            if abs(position(k, i) - joints[i].current[0] - r * gone) > 1e-6 * abs(r * gone) + 1e-9:
                return True
    return False


def against(cases_path, ruckig_path):
    """Durations, and the states of every motion of which there is only one."""
    answers = {line.split()[0]: line.split()[1:] for line in open(ruckig_path) if line.strip()}
    counts = dict.fromkeys(("durations", "states", "speed", "left", "stretched", "zero", "moving"), 0)
    failures = 0
    worst = 0.0

    def fail(text):
        nonlocal failures
        failures += 1
        print(text)

    for line in open(cases_path):
        name, joints = read(line)
        here = attempt(lambda: motion.plan_joints(joints))
        result, seconds, *numbers = answers[name]
        seconds, numbers = float(seconds), list(map(float, numbers))
        if here == "SpeedLimit" and int(result) == 0:
            counts["speed"] += 1  # Ruckig plans it
            for what in problems(joints, here) + named_problems(joints, here):
                fail(f"{name}: {what}")
            continue
        if isinstance(here, str) or int(result) != 0:
            fail(f"{name}: here {here if isinstance(here, str) else 'planned'}, Ruckig {result}")
            continue

        def position(k, i):
            return numbers[3 * (k * len(joints) + i)]

        group = [i for i, j in enumerate(joints) if grouped(j)]
        many = len(group) > 1
        on = sum(joints[i].mode == "line" for i in group) > 1
        slack = 1e-6 * max(1.0, seconds)
        if on and off_the_line(joints, position):
            counts["left"] += 1
            continue
        last = max((t.duration for j, t in zip(joints, here) if j.mode != "off"), default=0.0)
        counts["durations"] += 1
        counts["moving"] += any(isinstance(t, motion.GroupTrajectory) for t in here)
        if abs(last - seconds) > slack:
            fail(f"{name}: {last} s, and Ruckig {seconds} s")
            continue
        stretched = any(here[i].duration < last - slack for i in group)
        stretched = stretched and max(here[i].duration for i in group) < last - slack
        counts["stretched"] += stretched
        for i, (j, trajectory) in enumerate(zip(joints, here)):
            if j.mode == "off" and position(0, i) == 0 != j.current[0]:
                counts["zero"] += 1
                continue
            if i in group and (stretched or (many and any(joints[m].mode != "line" for m in group))):
                continue  # any motion of the group's duration is right
            for k in range(TIMES):
                t = seconds * k / (TIMES - 1) if k < TIMES - 1 else seconds + 0.5
                off = abs(trajectory.sample(t).p - position(k, i)) / max(1.0, abs(position(k, i)))
                counts["states"] += 1
                worst = max(worst, off)
                if off > 1e-5:
                    fail(f"{name}: joint {i} ({j.mode}, {j.control}) at {t}: {trajectory.sample(t).p}, Ruckig {position(k, i)}")
    print(f"{counts['durations']} durations ({counts['moving']} with a group that moves) and {counts['states']} states compared with Ruckig, worst difference of a "
          f"state {worst:.2g}, {failures} failures. Not compared: {counts['left']} calls in which Ruckig leaves the line, "
          f"{counts['speed']} that pass a speed limit, the group in {counts['stretched']} calls where Ruckig stretches it, "
          f"{counts['zero']} joints that are off and at 0 for Ruckig")
    return 1 if failures or counts["durations"] < 100 or counts["states"] < 1000 or counts["moving"] < 100 else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["cases"]:
        sys.exit(cases())
    if sys.argv[1:2] == ["against"]:
        sys.exit(against(*sys.argv[2:4]))
    sys.exit(check())
