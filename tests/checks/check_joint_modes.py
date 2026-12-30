"""Tests the joint modes of the shared library, through python/motion, and compares them with Ruckig.

    MOTION_LIBRARY=build/libmotion.so python tests/checks/check_joint_modes.py
    ... check_joint_modes.py cases > cases.txt; (Ruckig's harness) < cases.txt > ruckig.txt
    MOTION_LIBRARY=... python tests/checks/check_joint_modes.py against cases.txt ruckig.txt

The checker decides from chapter 5 of spec/motion.md
alone who answers for each joint and which joint an error names, asks `plan` or `plan_axes` for that answer (check_library.py and check_axes.py check
those), and expects the same words. The motion of a joint that is off, and the speed of every joint until the last one
has ended, it computes itself, in exact arithmetic.

A group that starts or arrives moving has to get the motions that it gets without the other joints, and those are checked by themselves: one
duration for all, the states at both ends, the limits, that position, speed and acceleration belong together, and on fractions
(check_durations.py) that no shorter duration is possible, or no smaller number of cycles.
A joint that starts outside its limits gets back within them first (spec/motion.md, chapter 4): by the way back that `plan` gives it alone, which
check_outside.py checks. From the states at the ends of the ways back the rest of the group is checked in the same way.
Of several joints on a line the checker finds the reference and its limits by the spec, and compares every other one with it.

Ruckig is used through its public interface, with one synchronization and one control for each joint. The fastest
motion of a joint by itself, and that of joints on a line, is only one, so its states are compared at several times. Of a group that is
only to arrive together, the duration is compared.

Three things that Ruckig does otherwise are told apart by its own answer, counted, and not compared (docs/performance.md,
"The modes of several joints"): it leaves the line between two points at rest, it stretches a group to the end of a longer joint
outside it, and it gives some joints that are off the position 0.
"""
import itertools
import math
import random
import struct
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402
from check_durations import possible_from  # noqa: E402
from check_outside import least  # noqa: E402
from motion import Joint  # noqa: E402

CALLS = 3000
MOST_REORDERED = 0.002  # the most of the answers that another order of the joints may give in other digits: 0 to 2 of 2,600 were seen
MODES = ("time", "time_if_necessary", "line", "independent", "off")
CLOSE = 1e-12  # how near the speed test may be to its limit before the rounded durations cannot decide it
TIMES = 6  # as many as the harness samples
ENDLESS = 1e30  # a limit that is not there, for the exact test of a duration: nothing that is tested comes near it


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
    limits = joint.v_max, joint.a_max, joint.j_max  # plan_axes takes none that is infinite or zero
    return joint.control == "position" and at_rest(joint.current) and at_rest(joint.target) and not {0, math.inf} & set(limits)


def words(trajectory):
    raw = trajectory._raw
    if isinstance(trajectory, motion.GroupTrajectory):
        return ("group", raw.shared, raw.spare, *raw.words, *way_back(raw))
    return (raw.row, raw.flip, *raw.words, *way_back(raw))


def way_back(raw):
    return (raw.lead, raw.down, *raw.way) if hasattr(raw, "lead") else ()


SPECIAL = "NoMotion", "Unbounded", "LimitRange"  # errors of a joint alone with an infinite or a zero limit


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


def within(planned, *asked):
    """`planned(*asked)`, for one joint, but refused from a start outside the limits, as joints on a line are."""
    if motion.check(*asked):
        raise motion.InvalidInput("the start is outside the limits, or the input is invalid")
    return planned(*asked)


def alone(joint):
    return attempt(lambda: motion.plan(joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control))


def alone_within(joint):
    return attempt(lambda: within(motion.plan, joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control))


def strays(joint):
    """Whether the joint is planned and starts outside its limits, which are the rules 17 to 19 of include/motion.h."""
    reason = None if joint.mode == "off" else motion.check(joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control)
    return reason is not None and reason.rule in (17, 18, 19)


def way_fault(joint):
    """Whether it is certain, and the error of the way back of a joint that starts outside, or None. The error with the start itself
    as the target, at rest, is that of the way back, except that the main part can take more than 7000 s: then the least time back says it."""
    answer = alone(joint._replace(target=(joint.current[0], 0, 0)))
    if answer != "TrajectoryDuration":
        return True, str(answer) if isinstance(answer, str) else None
    top = math.nextafter(1e9, 0)
    v_max, a_max, control = joint.v_max, min(joint.a_max, top), joint.control
    if v_max == math.inf:  # only the acceleration gets back
        control = "velocity"
    back = least((control, joint.current, joint.target, v_max, a_max, joint.j_max))[0]
    return abs(back - 7000) > 1e-3, "TrajectoryDuration" if back > 7000 else None


def seam(joint):
    """The joint from the state in which its way back ends, and when that is, exactly."""
    if not strays(joint):
        return joint, 0
    raw = alone(joint)._raw
    state = struct.unpack("<3d", struct.pack("<3Q", *raw.words[:3]))
    times = struct.unpack("<2d", struct.pack("<2Q", *raw.way[4:6]))
    return joint._replace(current=state), sum(map(Fraction, times))


def leaps(joint):
    """Whether neither the acceleration nor the jerk of a position has a limit: the speed of its motion jumps, except on a line."""
    return joint.control == "position" and joint.a_max == joint.j_max == math.inf


def coasts(joint):
    """Whether the joint keeps its acceleration: a limit that is read is zero, or there is neither an acceleration nor a jerk limit and it has its speed."""
    if joint.control == "velocity" and joint.a_max == joint.j_max == math.inf:
        return joint.current[1] == joint.target[1]
    return 0 in ((joint.v_max, joint.a_max, joint.j_max) if joint.control == "position" else (joint.a_max, joint.j_max))


def boundless(joint):
    """Whether a position has no limit at all."""
    return joint.control == "position" and joint.v_max == joint.a_max == joint.j_max == math.inf


def only_time(joint):
    """The one duration of a joint that coasts and has a motion alone, up to the next binary64 number, or None if it can take any."""
    (p, v, a), (pf, vf, _) = (tuple(map(Fraction, state)) if joint.control == "position" else (0, *map(Fraction, state[1:])) for state in
                              (joint.current if joint.j_max != math.inf else (*joint.current[:2], 0), joint.target))
    a = a if joint.j_max != math.inf else Fraction(0)
    if a == 0 and (v == 0 or joint.control == "velocity"):
        return None
    exact = (vf - v) / a if a else (pf - p) / v
    t = float(exact)
    return t if Fraction(t) >= exact else math.nextafter(t, math.inf)


def endless(joint):
    """Whether the joint might be faster with 1e9 or more: no speed limit that is read, or no acceleration limit but a jerk limit."""
    if coasts(joint):
        return False
    return joint.control == "position" and joint.v_max == math.inf or joint.a_max == math.inf and not leaps(joint)


def as_before(joints, group, pace):
    """Whether plan_axes answers for the group: its shortest duration, from rest to rest, all on the line or none."""
    return not pace and all(rest_to_rest(joints[i]) for i in group) and len({joints[i].mode == "line" for i in group}) == 1


def parts(joint):
    """The numbers of a joint that are proportional on a line, in the order in which the reference is chosen."""
    placed = joint.control == "position"
    return (joint.current[1], joint.target[1], joint.target[2], 0.0 if joint.j_max == math.inf else joint.current[2],
            joint.target[0] - joint.current[0] if placed else 0.0)


def way_tells(reference):
    """Whether the rounding of the positions is a small part of the way of the reference, and the way more than its acceleration at the start moves in about 10⁻⁶ s."""
    way = abs(Fraction(parts(reference)[4]))
    return reference.control == "position" and way * 2**20 > max(abs(reference.current[0]), abs(reference.target[0])) and way * 2**40 > abs(parts(reference)[3])


def ratio(joint, reference, c):
    """How many times as far as the reference this joint moves, told by the number c of `parts`. If that is the acceleration at the start and the joint has
    no jerk limit, the way tells it or, where that is no more than rounding, the acceleration that is given. 1 if the reference has none."""
    mine, its = parts(joint)[c], parts(reference)[c]
    if c == 3 and joint.j_max == math.inf:
        if way_tells(reference):
            mine, its = parts(joint)[4], parts(reference)[4]
        else:
            mine, its = joint.current[2] if math.isfinite(joint.current[2]) else 0.0, reference.current[2]
    return Fraction(mine) / Fraction(its) if its != 0 else Fraction(1)


MOMENT = Fraction(1, 10**12)  # a start may be off the line by what the reference does in this time, in seconds: "moving on one line" in the spec


def on_line(joint, reference, c):
    """Whether the joint is on the line with the reference if the number c tells their ratio."""
    if joint.control != reference.control:
        return False
    r, jerky = ratio(joint, reference, c), joint.j_max != math.inf
    changes = parts(reference)[3], 0, 0, reference.j_max if jerky else 0
    for x, y, change in zip(parts(joint)[:4 if jerky else 3], parts(reference), changes):
        if abs(Fraction(x) - r * Fraction(y)) > abs(Fraction(x)) / 10**12 + abs(r * Fraction(change)) * MOMENT:
            return False
    if joint.control == "velocity":
        return True
    (p, pf), (q, qf) = ((Fraction(j.current[0]), Fraction(j.target[0])) for j in (joint, reference))
    way = Fraction(parts(joint)[4])
    if abs(way - (pf - p)) > abs(way) / 2**51:
        return False
    return (abs(pf - p - r * (qf - q))
            <= abs(way) / 10**10 + (abs(p) + abs(pf) + abs(r) * (abs(q) + abs(qf))) / 2**50 + abs(r * Fraction(reference.current[1])) * MOMENT)


def told(line, leader):
    """The first number that tells a ratio of its reference, `leader(c)`, and puts all of `line` on the line, or the ways; and the places in `line` of
    those that are not on it: none of them if there is such a number, or those by the first one that tells one."""
    first = None
    for c in range(5):
        one = leader(c)
        if c < 4 and (parts(one)[c] == 0 or c == 0 and abs(Fraction(parts(one)[0])) * 2**20 <= abs(parts(one)[3])):  # a speed can be all rounding
            continue
        off = [k for k, joint in enumerate(line) if not on_line(joint, one, c)]
        if not off:
            return c, []
        first = first or off
    return None, first


def line_of(members):
    """For several joints on a line: the reference with the limits that hold for all, the joints that could be it, the one that is first, and the
    number that tells the ratios; or None and the joints that are not on the line."""
    line = [i for i, joint in enumerate(members) if joint.mode == "line"]
    able = [i for i in line if members[i].j_max != math.inf] or line
    size = lambda i, c: abs(parts(members[i])[c])
    leaders = lambda c: [i for i in able if size(i, c) == max(size(k, c) for k in able)]
    c, off = told([members[i] for i in line], lambda c: members[leaders(c)[0]])
    if off:
        return None, [line[k] for k in off]
    one = members[leaders(c)[0]]
    return held_for_all([(members[i], ratio(members[i], one, c)) for i in line], one), leaders(c), c


def held_for_all(line, one):
    """The reference `one` under the limits that hold for all joints of the line, which are given with their ratios to it."""
    def least(limit):
        found = [toward_zero(Fraction(limit(joint)) / abs(r)) for joint, r in line if r != 0 and limit(joint) != math.inf]
        # From 1e9 on it is as good as none.
        return min((x for x in found if x < 1e9), default=math.inf)
    return one._replace(current=(one.current[0], one.current[1], parts(one)[3]), j_max=least(lambda j: j.j_max), a_max=least(lambda j: j.a_max),
                        v_max=least(lambda j: j.v_max) if one.control == "position" else one.v_max)


class Unseen(Exception):
    """No target that is tried shows the way back of a joint alone, so the call is left out."""


def line_back(members):
    """The way back of several joints on a line, by spec/motion.md, chapter 4: for each its state after it, when that is, and the words of
    its way; or the error and the joint that it names; or None if they need none."""
    line = [i for i, joint in enumerate(members) if joint.mode == "line"]
    if len(line) < 2:
        return None
    out = [i for i in line if strays(members[i])]
    able = [i for i in line if members[i].j_max != math.inf] or line
    n = next((i for i in able if i in out), able[0])
    one = members[n]
    c, off = told([members[i] for i in line], lambda c: one)
    if off:
        return ("NoLine", line[off[0]]) if out else None
    share = lambda joint: ratio(joint, one, c)
    asked = held_for_all([(members[i], share(members[i])) for i in line], one)
    if not strays(asked) or leaps(asked):  # without an acceleration or a jerk limit no motion on a line is known at all
        return ("NoLine", out[0]) if out else None
    _, fault = way_fault(asked)
    if fault:
        return fault, n
    # The way back does not depend on the target. One near its end leaves time for the main part: a ramp to the acceleration 0 and a hold.
    (p, v, pull), a = asked.current, min(asked.a_max, 1e9)
    t = abs(pull) / asked.j_max
    q, w = (p + v * t + pull * t * t / 3, v + pull * t / 2) if t else (p, v)
    found = (alone(asked._replace(target=(x, 0, 0))) for share in (0, .5, 1, 2) for x in (p + share * v * abs(v) / a, q + share * w * abs(w) / a))
    raw = next((one for one in found if not isinstance(one, str)), None)
    if raw is None:
        raise Unseen(asked)
    raw = raw._raw
    _, *landed = struct.unpack("<3d", struct.pack("<3Q", *raw.words[:3]))
    a0, rate, *times = struct.unpack("<4d", struct.pack("<4Q", *raw.way[2:6]))
    made = {}
    for i in line:
        joint, r = members[i], share(members[i])
        pull = 0.0 if raw.lead == 2 else joint.current[2] if joint.j_max != math.inf else toward_zero(r * Fraction(a0))
        (p, v, a), k = map(Fraction, (*joint.current[:2], pull)), toward_zero(abs(r) * Fraction(rate))
        d1, d2 = map(Fraction, times)
        falls = raw.down if r >= 0 else 1 - raw.down
        jerk = (-1 if falls else 1) * Fraction(k or 5e-324)
        if raw.lead == 2:
            a, jerk = jerk, 0
        end = p + v * d1 + a * d1**2 / 2 + jerk * d1**3 / 6 + (v + a * d1 + jerk * d1**2 / 2) * d2 + (a + jerk * d1) * d2**2 / 2
        state = toward_zero(end), *(toward_zero(r * Fraction(x)) for x in landed)
        words = struct.unpack("<6Q", struct.pack("<6d", *joint.current[:2], pull, k or 5e-324, *times))
        made[i] = joint._replace(current=state), d1 + d2, (raw.lead, falls, *words)
    return made


def seams(members):
    """The joints of a group from the states in which their ways back end, when that is, exactly, and the words of the ways; or the error."""
    aligned = line_back(members)
    if isinstance(aligned, tuple):
        return aligned
    made = [aligned[i] if aligned and i in aligned else (*seam(joint), way_back(alone(joint)._raw) if strays(joint) else (0,) * 8) for i, joint in enumerate(members)]
    return [list(x) for x in zip(*made)] if made else [[], [], []]


def line_fault(members):
    """The joints of which one is named, if the joints on a line have no motion there."""
    if sum(joint.mode == "line" for joint in members) < 2:
        return []
    reference, named, *_ = line_of(members)
    return named[:1] if reference is None or alone_within(reference) == "InvalidInput" else []


def questions_of(members):
    """What the group is asked: several joints on a line are asked together, as their reference."""
    if sum(joint.mode == "line" for joint in members) < 2:
        return members
    return [line_of(members)[0], *(joint for joint in members if joint.mode != "line")]


def expected(joints, pace={}):
    """The trajectory of each joint, None for one that is off, or the possible errors. `pace` has the settings of the call."""
    own = [None if joint.mode == "off" else alone(joint) for joint in joints]
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    aligned = line_back([joints[i] for i in group])
    if isinstance(aligned, dict):  # each goes on from where the way back along the line takes it
        for i, (joint, _, _) in aligned.items():
            own[group[i]] = alone(joint)
    errors = {answer for answer in own if isinstance(answer, str)}
    if isinstance(aligned, tuple):
        errors.add(aligned[0])
    if any(joint.mode == "off" and not all(map(math.isfinite, joint.current)) for joint in joints):
        errors.add("InvalidInput")
    if errors:
        return errors
    if len(group) > 1 or group and pace:
        members = [joints[i] for i in group]
        if as_before(joints, group, pace):
            moved = attempt(lambda: motion.plan_axes(
                [m.current[0] for m in members], [m.target[0] for m in members], [m.v_max for m in members],
                [m.a_max for m in members], [m.j_max for m in members], line=members[0].mode == "line"))
        elif line_fault(seams(members)[0]):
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
    jumps = leaps(joint)
    joint = joint._replace(v_max=min(joint.v_max, ENDLESS), a_max=min(joint.a_max, ENDLESS))
    if jumps:
        return "ramp", (p, pf, joint.v_max)
    if joint.control == "position":
        if joint.j_max != math.inf:
            return (pf - p, v, a, vf, af, joint.v_max, joint.a_max, joint.j_max)
        return "level", (p, pf, v, vf, joint.v_max, joint.a_max)
    if joint.j_max != math.inf:
        return "level", (v, vf, a, af, joint.a_max, joint.j_max)
    return "ramp", (v, vf, joint.a_max)


def shorter(members, pace, before=None, cycles=None, begins=None):
    """Whether a duration below `before`, or fewer than `cycles`, is possible; without them, any up to 7000 s. The joints begin at `begins`, or
    after their ways back if that is not given."""
    if begins is None:
        members, begins = zip(*map(seam, members)) if members else ((), ())
    asked, begins = list(map(question, members)), begins if any(begins) else None
    least = Fraction(pace.get("min_duration", 0))
    if "cycle" in pace:
        unit = Fraction(pace["cycle"])
        most = math.floor(7000 / unit) if cycles is None else cycles - 1
        return possible_from(asked, math.ceil(least / unit), most, unit, begins) is not None
    # After ways back the least time is one of the binary64 numbers, and what it leaves each joint is rounded down.
    most = Fraction(7000) if before is None else Fraction(math.nextafter(before, 0.0)) - (Fraction(before) / 2**50 if begins else 0)
    return before != 0 and possible_from(asked, least, most, None, begins) is not None


def sure(asked, last):
    """The time before which no motion may end, for a group that lasts `last`: that one, or where the planner in floating point answers, less by its
    tolerance of 2⁻³⁸ of the time and 2⁻⁴⁰ s."""
    still = lambda j: 0 in ((j.a_max, j.v_max) if j.j_max == math.inf else (j.a_max, j.v_max, j.j_max))
    quick = any(not still(j) and (j.j_max < math.inf or j.control == "position" and j.a_max < math.inf) for j in asked)
    return max(float((Fraction(last) - Fraction(1, 2**40)) / (1 + Fraction(1, 2**38))), 0.0) if quick else last


def paced(t, pace):
    """Whether a pace allows the duration t: at most 7000 s, not below the least, and a whole number of cycles rounded up."""
    if not pace.get("min_duration", 0) <= t <= 7000:
        return False
    if "cycle" not in pace:
        return True
    end = math.floor(Fraction(t) / Fraction(pace["cycle"])) * Fraction(pace["cycle"])
    return end >= Fraction(pace.get("min_duration", 0)) and (t == 0 or Fraction(math.nextafter(t, 0.0)) < end)


def group_problems(members, pace):
    """What is wrong with the motions of a group that plan_axes does not answer for."""
    given = members
    members, begins, ways = seams(given)
    asked = every = questions_of(members)
    if asked is not members:  # all on the line begin at the same time
        begins = [next(b for m, b in zip(members, begins) if m.mode == "line"), *(b for m, b in zip(members, begins) if m.mode != "line")]
    answer = attempt(lambda: motion.plan_joints(given, **pace))
    set_times = {only_time(joint) for joint in asked if coasts(joint)} - {None}
    asked, begins = zip(*(both for both in zip(asked, begins) if not coasts(both[0]))) if not all(map(coasts, asked)) else ((), ())
    if set_times:
        # A joint with one duration sets that of the group, and everything else fits to it or there is no motion.
        t = min(set_times)
        fits = len(set_times) == 1 and paced(t, pace) and possible_from(list(map(question, asked)), Fraction(t), Fraction(t), None, begins) is not None
        if answer == "TrajectoryDuration" and answer.joint is None:
            return [f"refused, but all can take {t}"] if fits else []
        if not isinstance(answer, str) and (not fits or {one.duration for one in answer} != {t}):
            return [f"lasts {answer[0].duration}, and a joint only {sorted(set_times)}"]
    if answer == "TrajectoryDuration" and answer.joint is None:
        return ["refused as too long, but a duration is possible"] if shorter(asked, pace, begins=begins) else []
    if isinstance(answer, str):
        return [f"a group is refused with {answer}, joint {answer.joint}"]
    ends = {trajectory.duration for trajectory in answer}
    if len(ends) != 1 or not all(isinstance(trajectory, motion.GroupTrajectory) for trajectory in answer):
        return [f"a group ends at {sorted(ends)}"]
    last, wrong = max(ends), []
    if "cycle" in pace:
        exact = answer.cycles * Fraction(pace["cycle"])
        if not exact <= Fraction(last) or last and Fraction(math.nextafter(last, 0.0)) >= exact:
            wrong.append(f"{last} is not the end of {answer.cycles} cycles")
    elif answer.cycles is not None:
        wrong.append("cycles without a cycle")
    if last < pace.get("min_duration", 0):
        wrong.append(f"{last} is before the least duration")
    if not set_times and shorter(asked, pace, sure(every, last), answer.cycles, begins):
        wrong.append(f"lasts {last}, and less is possible")
    for i, (joint, trajectory) in enumerate(zip(given, answer)):
        if way_back(trajectory._raw) != ways[i]:
            wrong.append(f"joint {i} of the group has another way back than the one expected")
        if ways[i][0] and struct.pack("<3Q", *trajectory._raw.words[17:20]) != struct.pack("<3d", *members[i].current) and joint.j_max != math.inf:
            wrong.append(f"joint {i} of the group goes on from another state than {members[i].current}")
        if leaps(joint) and (joint.mode != "line" or every is members):
            shape = jump_problems(members[i], trajectory, trajectory.duration, back=trajectory.recovery)
        else:
            shape = motion_problems(joint, trajectory, trajectory.duration)
        wrong += [f"joint {i} of the group {what}" for what in shape]
    if every is not members:
        wrong += line_problems(members, answer, last, given=given)
        if leaps(every[0]):
            wrong.append("has a motion on a line without an acceleration or a jerk limit")
    return wrong


def line_problems(members, answer, last, steps=23, given=None):
    """Whether the joints on a line are at the same share of their motions at every time. `given` are they as they start, if that is not from `members`
    but outside the limits: then `members` start where the ways back end."""
    given = given or members
    line = [(start, joint, trajectory) for start, joint, trajectory in zip(given, members, answer) if joint.mode == "line"]
    _, (named, *_), c = line_of(members)
    start, reference, its = given[named], members[named], answer[named]
    back = its.recovery
    # On the way back a start that is off the ratio by its rounding, or by what the test for the line allows, stays off by it.
    slack = 4e-12 if back else 1e-14
    fast, hard = (max(abs(x[i]) for x in (start.current, reference.current)) for i in (1, 2))
    for k in range(1, steps):
        t = last * k / steps if k % 2 or not back else back * k / steps
        there = its.sample(t)
        for begun, joint, trajectory in line:
            here, r = trajectory.sample(t), float(ratio(joint, reference, c))
            far, way = here.p - begun.current[0], r * (there.p - start.current[0])
            rounding = 1e-15 * (abs(here.p) + abs(begun.current[0]) + abs(r) * (abs(there.p) + abs(start.current[0])))
            room = slack * abs(r) * (fast + (hard if start.j_max != math.inf else 0) * back) * (t if back else 0)
            if (abs(far - way) > max(1e-12, slack) * abs(way) + rounding + room
                    or abs(here.v - r * there.v) > slack * max(abs(here.v), abs(r) * (fast + hard * back) if back else 0)
                    or joint.j_max != math.inf and abs(here.a - r * there.a) > slack * max(abs(here.a), abs(r) * hard if back else 0)):
                return [f"the line is left at {t}: {tuple(here)}, and {r} times {tuple(there)}"]
    return []


def jump_problems(joint, trajectory, last, steps=8, room=1, back=0):
    """A motion whose speed jumps: one constant speed within the limit (times `room`, for a group whose limits may be raised), from t = 0 on, or from the
    end `back` of the way back, and the target from the end on."""
    p, pf = joint.current[0], joint.target[0]
    if back:  # `back` and `last` are rounded up, so what is between them is known up to two steps
        end = trajectory.sample(math.nextafter(last, math.inf))
        close = 1e-12 * (abs(p) + abs(pf) + joint.v_max * last)
        wrong = [] if abs(trajectory.sample(back).p - p) <= close and abs(end.p - pf) <= close and end.v == joint.target[1] else ["misses an end"]
        speed = (Fraction(pf) - Fraction(p)) / (Fraction(last) - Fraction(back))
        for k in range(1, steps):
            here = trajectory.sample(back + (last - back) * k / steps)
            if here.a != 0 or abs(here.v) > joint.v_max * (1 + 1e-12) or abs(here.v - float(speed)) > 1e-9 * abs(float(speed)):
                wrong.append(f"is at {tuple(here)} after a way back, with a jump at each end")
        return wrong[:3]
    wrong = [] if last == 0 or trajectory.sample(0.0).p == p and tuple(trajectory.sample(last)) == tuple(joint.target) else ["misses an end"]
    speed = (Fraction(pf) - Fraction(p)) / Fraction(last) if last else 0
    over = lambda v: joint.v_max < math.inf and abs(Fraction(v)) > room * Fraction(joint.v_max)
    for t in (*(last * k / steps for k in range(steps)), math.nextafter(last, 0.0)) if last else ():
        here = trajectory.sample(t)
        if (here.a != 0 or over(here.v) or abs(Fraction(here.v) - speed) > abs(speed) / 10**14
                or abs(Fraction(here.p) - Fraction(p) - speed * Fraction(t)) > abs(speed * Fraction(last)) / 10**14 + Fraction(abs(p) + abs(pf)) / 10**15):
            wrong.append(f"is at {tuple(here)} at {t}, with a jump at each end")
    return wrong[:3]


def motion_problems(joint, trajectory, last, steps=40):
    """The states of a motion of the duration `last`: its ends, the limits, and that they belong together."""
    wrong = []
    placed, jerky = joint.control == "position", joint.j_max != math.inf
    first = trajectory.sample(0.0)
    if tuple(first)[:2] != tuple(joint.current)[:2] or jerky and first.a != joint.current[2]:
        wrong.append(f"starts at {tuple(first)}")
    back = trajectory.recovery
    held = trajectory.sample(math.nextafter(last, math.inf) if back else last)
    if back:  # the exact end is up to a rounding away from `last`, and the joint moves on in it
        slip = 4 * math.ulp(last)
        ends = (held.a == joint.target[2] and abs(held.v - joint.target[1]) <= abs(held.a) * slip + math.ulp(held.v)
                and (not placed or abs(held.p - joint.target[0]) <= max(abs(held.v), abs(joint.target[1])) * slip + math.ulp(held.p)))
    else:
        ends = (last == 0 or (held.v, held.a) == tuple(joint.target)[1:]) and (not placed or held.p == joint.target[0])
    if not ends:
        wrong.append(f"holds {tuple(held)}")
    if last == 0:
        return wrong
    # Without a jerk limit the acceleration may jump at the start: the one at 0 is already that of the motion.
    if not jerky and last > math.ulp(0.0) and abs(first.a - trajectory.sample(math.ulp(0.0)).a) > 1e-9 * (1 + abs(first.a)):
        wrong.append(f"starts with the acceleration {first.a}")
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
    if any(abs(s.a) > joint.a_max * room or placed and abs(s.v) > joint.v_max * room
           for k, s in enumerate(path) if last * k / steps >= back):
        wrong.append(f"reaches the speed {fast} and the acceleration {hard}")
    lead = struct.unpack("<d", struct.pack("<Q", trajectory._raw.way[2]))[0] if back else 0.0  # of a joint without a jerk limit that follows on a line
    most = max(joint.a_max, abs(a), abs(lead))  # on the way back
    if hard > most * room:
        wrong.append(f"reaches the acceleration {hard} on the way back")
    for one, two in zip(path, path[1:]):
        if jerky and abs(two.a - one.a) > joint.j_max * h * room + 1e-14 * hard:
            wrong.append("changes its acceleration faster than its jerk limit")
        if abs(two.v - one.v) > most * h * room + 1e-14 * fast:
            wrong.append("changes its speed faster than its acceleration limit")
        # The trapezoid rule is off by at most a_max h^2 / 4, and by j_max h^3 / 12 with a jerk limit.
        off = abs(two.p - one.p - (one.v + two.v) / 2 * h)
        if off > (most * h * h / 4) * room + 1e-14 * (far + abs(p) + abs(end.p)):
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
    members = [joints[i] for i in group]
    aligned = line_back(members)
    if isinstance(aligned, tuple):  # the way back along the line comes before every other one
        return [] if (str(answer), at) == (aligned[0], group[aligned[1]]) else [f"{answer} names joint {at}, not {group[aligned[1]]} with {aligned[0]}"]
    whole = joints  # with the way back, which counts for how long the others move
    if aligned:
        joints = list(joints)
        for i, (joint, _, _) in aligned.items():
            joints[group[i]] = joint
        members = [joints[i] for i in group]
        found = [None if joint.mode == "off" else alone(joint) for joint in joints]
        first = next(((str(x), i) for i, x in enumerate(found) if isinstance(x, str)), None)
        own = found
    if not first and answer == "LimitRange":
        # The joint might need 1e9 or more to be faster; several on a line are not told apart.
        lines = sum(joints[i].mode == "line" for i in group) > 1
        right = at is None and any(endless(joints[i]) or leaps(joints[i]) for i in group) if lines else at in group and endless(joints[at]) and not needless([joints[i] for i in group], pace)
    elif not first and answer == "Unbounded":
        right = at in group and boundless(joints[at]) and (len(group) > 1 or bool(pace))
    elif answer in ("InvalidInput", "TrajectoryDuration") + SPECIAL:
        if any(map(strays, joints)) and at is not None:  # the ways back come first, and then the others
            faults = [way_fault(joint) if strays(joint) else (True, None) for joint in joints]
            sure = next((i for i, (certain, fault) in enumerate(faults) if certain and fault), None)
            if sure is not None:  # the first way back that fails, or one before it that is too close to 7000 s to tell
                right = at == sure and faults[at][1] == str(answer) or at < sure and not faults[at][0] and own[at] == str(answer)
            elif not faults[at][0]:
                right = own[at] == str(answer)
            else:  # from the states in which the ways back end, the first with an error alone
                right = (str(answer), at) == first or any(not certain for certain, _ in faults) and own[at] == str(answer)
        else:
            right = (str(answer), at) == first if first else at is None and (len(group) > 1 or bool(group and pace))
    elif at not in range(len(joints)):
        right = False
    elif answer == "NoLine":
        right = not as_before(joints, group, pace) and at in [group[i] for i in line_fault(seams(members)[0])]
    else:
        planned = expected(whole, pace)
        right = overruns(whole, planned, only=at) != "no" and all(overruns(whole, planned, only=i) != "yes" for i in range(at))
    return [] if right else [f"{answer} names joint {at}"]


def needless(group, pace):
    """Whether the joints that have their limits need the time by themselves that the group needs with almost 1e9 for each limit that is not there."""
    most = math.nextafter(1e9, 0)
    held = [joint for joint in group if not endless(joint)]
    if not held:
        return False
    capped = [joint._replace(v_max=min(joint.v_max, most), a_max=min(joint.a_max, most) if joint.j_max != math.inf else joint.a_max) for joint in group]
    both, rest = (attempt(lambda: motion.plan_joints(some, **pace)) for some in (capped, held))
    if isinstance(both, str) or isinstance(rest, str):
        return both == rest == "TrajectoryDuration"
    return abs(both[0].duration - rest[0].duration) <= 1e-12 * both[0].duration


def overruns(joints, trajectories, only=None):
    """Whether some joint, or joint `only`, passes its speed limit before the last one ends: "yes", "no", or "close"."""
    ends = [Fraction(0) if t is None else Fraction(t.duration) for t in trajectories]
    last = max(ends)
    answer = "no"
    for i, (joint, end) in enumerate(zip(joints, ends)):
        if only not in (None, i) or joint.mode == "off" or joint.control != "position" or joint.target[2] == 0:
            continue
        if joint.v_max == math.inf:
            continue
        speed = abs(Fraction(joint.target[1]) + Fraction(joint.target[2]) * (last - end))
        if joint.v_max == 0:
            if speed:
                return "yes"
            continue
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
    """The speed of a planned joint in position control, until all have ended, once it is back within its limits."""
    if joint.v_max == math.inf:
        return []
    bound = Fraction(joint.v_max) * (1 + Fraction(2, 10**12))
    return [f"moves at {trajectory.sample(t).v} at {t}, over {joint.v_max}"
            for t in (last * k / 16 for k in range(1, 17))
            if t >= trajectory.recovery and abs(Fraction(trajectory.sample(t).v)) > bound]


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
    elif control == "position" and rng.random() < 0.06:  # the speed jumps
        a = j = math.inf
        target = (*target[:2], 0.0)
    elif rng.random() < 0.2:  # no speed limit, no acceleration limit, or neither
        which = rng.choice("vab") if j != math.inf else "v"
        v, a = math.inf if which in "vb" else v, math.inf if which in "ab" else a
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
    if rng.random() < 0.3:  # some have no speed limit or no acceleration limit
        for i in rng.sample(range(size), rng.randint(1, size)):
            made[i] = made[i]._replace(**{"v_max": math.inf} if made[i].j_max == math.inf or rng.random() < 0.5 else {"a_max": math.inf})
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


def sent_out(rng, joints):
    """The joints, some of them started outside their limits."""
    made = list(joints)
    for i in rng.sample(range(len(made)), rng.choice((1, 1, 2, len(made))) if len(made) > 1 else 1):
        one = made[i]
        # The other limit may be infinite, but not zero: then there is no way back.
        placed, hard = (0 < x < 1e9 for x in (one.v_max, one.a_max))
        if one.mode == "off" or not (placed and one.control == "position" or hard) or 0 in (one.v_max, one.a_max, one.j_max):
            continue
        v, a = one.current[1:]
        if hard and (one.control == "velocity" or not placed or one.j_max != math.inf and rng.random() < 0.5):
            a = rng.choice((-1, 1)) * between(rng, 1.001, 4) * one.a_max
        else:
            v = rng.choice((-1, 1)) * between(rng, 1.001, 3) * one.v_max
        if not math.isnan(a) and not (one.control == "velocity" and one.j_max == math.inf):
            made[i] = one._replace(current=(one.current[0], v, a))
    return made


def sent_along(rng, joints):
    """The joints, those on a line started outside their limits by the same factor, so that they are still on it, or with lower limits for one of them."""
    made, line = list(joints), [i for i, joint in enumerate(joints) if joint.mode == "line"]
    finite = lambda x: x if 0 < x < 1e9 else math.inf
    if len(line) < 2 or any(0 in joints[i][2:5] or joints[i].control == "position" and joints[i].v_max == joints[i].a_max == math.inf for i in line):
        return made
    fast = max(abs(joints[i].current[1]) / finite(joints[i].v_max) if joints[i].control == "position" else 0 for i in line)
    hard = max(abs(joints[i].current[2]) / finite(joints[i].a_max) if joints[i].j_max < math.inf else 0 for i in line)
    grow = [rng.uniform(1, 4) / x if x > 1e-3 and rng.random() < 0.7 else 1.0 for x in (fast, hard)]
    if hard > 1e-3 and rng.random() < 0.2:  # no speed, so another number tells the ratios
        grow = [0.0, rng.uniform(1.1, 4) / hard]
    for i in line:
        p, v, a = joints[i].current
        made[i] = joints[i]._replace(current=(p, v * grow[0], a * grow[1]))
    return made


REST = Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
# Each takes less than 7000 s alone, and more on the line: one is held back by its speed, the other by its acceleration.
LONG_LINE = [Joint((0, 0, 0), (6000, 0, 0), 1, 100, 1000, mode="line"), Joint((0, 0, 0), (12, 0, 0), 100, 1e-6, 1000, mode="line")]
FIXED = [
    # Broken values: in one joint, and in a joint that is off, where only the state counts.
    [REST, REST._replace(v_max=-1)], [REST, REST._replace(current=(math.nan, 0, 0), mode="off")],
    [REST._replace(current=(0, 0, math.inf), mode="off")], [REST._replace(target=(1e9, 0, 0), mode="independent"), REST],
    [REST, REST._replace(target=(1e9, 0, 0))],
    # A blocked duration: both joints move, and the least common duration, 4 s, is not one of theirs.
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
    # A limit that is infinite or zero: in a group, outside it, at the target, and with each of its errors.
    [REST, REST._replace(v_max=math.inf)], [REST, REST._replace(a_max=math.inf, mode="independent")], [REST._replace(v_max=math.inf)],
    [REST._replace(target=(0, 0, 0), v_max=0), REST], [REST, REST._replace(v_max=0)], [REST._replace(a_max=math.inf, j_max=math.inf), REST],
    [REST, REST._replace(v_max=math.inf, a_max=math.inf, j_max=math.inf)], [REST._replace(a_max=math.inf, j_max=math.inf, mode="line")] * 2,
    [REST, REST._replace(target=(1e15, 0, 0), v_max=math.inf, a_max=9e8, j_max=9e8)], [REST._replace(v_max=-1), REST._replace(a_max=0)],
    [REST._replace(j_max=0), REST._replace(v_max=-1)], [Joint((0, 0.5, 0), (1, 0.5, 0), 1, 0, 1, mode="independent"), REST],
    # Without a speed or acceleration limit in a group and on a line, and moves that might need 1e9 of what is not limited.
    [REST, REST._replace(a_max=math.inf)], [REST, REST._replace(v_max=math.inf, a_max=math.inf)], [REST, REST._replace(v_max=math.inf, j_max=math.inf)],
    [REST._replace(mode="line"), REST._replace(v_max=math.inf, mode="line")], [REST._replace(v_max=math.inf, mode="line")] * 2,
    [REST._replace(target=(1e10, 0, 0), v_max=math.inf, a_max=1e8, j_max=1e8), REST._replace(target=(6000, 0, 0))],
    [REST._replace(target=(1e10, 0, 0), v_max=math.inf, a_max=1e8, j_max=1e8, mode="line"), REST._replace(target=(6000, 0, 0), mode="line")],
    [REST, REST._replace(v_max=0, target=(1, 0, 0))], [REST, Joint((0, 0.1, 0), (1, 0.1, 0), 1, 0, 1)],
    # Each can remove its acceleration within its speed limit, but not at the least speed limit and the least jerk limit of both.
    [Joint((0, 0.9, 1), (1, 0, 0), 1, 2, 100, mode="line"), Joint((0, 0.9, 1), (1, 0, 0), 5, 2, 1, mode="line")],
    # Nothing moves but the acceleration at the start, which the first joint does not have.
    [Joint((0, 0, 5), (0.2, 0, 0), 1, 2, math.inf, mode="line"), Joint((0, 0, 1), (0.1, 0, 0), 1, 2, 10, mode="line")],
    # Starts outside without a speed, beside a joint without a jerk limit: the speeds or the accelerations of the targets tell the ratio.
    [Joint((0, 0, 3), (0, 1, 0), 1, 2, 10, "velocity", "line"), Joint((0, 0, 0), (0, 2, 0), 1, 4, math.inf, "velocity", "line")],
    [Joint((0, 0, 3), (0, 0, 1), 1, 2, 10, "velocity", "line"), Joint((0, 0, 0), (0, 0, -.5), 1, 4, math.inf, "velocity", "line")],
    # The first speed is what a rounding left of 0, and tells no ratio. The same with one joint that is on no line with it, and with every joint outside.
    [Joint((0, 1e-17, 1), (1, 0, 0), 1, 2, 10, mode="line"), Joint((0, -3e-17, 2), (2, 0, 0), 2, 4, 20, mode="line")],
    [Joint((0, 1e-17, 1), (1, 0, 0), 1, 2, 10, mode="line"), Joint((0, -3e-17, 2), (3, 0, 0), 2, 4, 20, mode="line")],
    [Joint((0, 1e-17, 3), (1, 0, 0), 1, 2, 10, mode="line"), Joint((0, -3e-17, 6), (2, 0, 0), 2, 4, 20, mode="line")],
    # 0 and -0 are one place and one speed.
    [REST._replace(target=(-0.0, -0.0, 0.0)), REST],
]


def near(one, two):
    """Whether two trajectories are the same up to rounding."""
    if abs(one.duration - two.duration) > 1e-12 * one.duration:
        return False
    times = [one.duration * k / 7 for k in range(1, 7)]
    return all(abs(x - y) <= 1e-9 * (1 + abs(x)) for t in times for x, y in zip(one.sample(t), two.sample(t)))


def open_pairs(rng, count):
    """Pairs that each have a motion alone and a joint without a limit: together some of them might need 1e9 or more of it."""
    for n in range(count):
        size = 10 ** rng.uniform(-1, 1)
        kind = n % 4
        if kind == 0:  # The first has no motion of a middle duration, so it does not need the time by itself.
            v = between(rng, 0.3, 3)
            pair = [Joint((0, v, 0), (0, v, 0), v, between(rng, 0.3, 3), 1), Joint((0, 0, 0), (size, 0, 0), math.inf, math.inf, 9e8)]
        elif kind == 1:  # It needs the time by itself.
            pair = [Joint((0, 0, 0), (70 * size, 0, 0), size, 1, 1), Joint((0, 0, 0), (size, 0, 0), math.inf, math.inf, between(rng, 1e6, 9e8))]
        elif kind == 2:  # On a line: with the least jerk limit the first cannot get rid of its acceleration below 1e9.
            share = 10 ** rng.uniform(-4, -2)
            a = between(rng, 1e7, 2.9e7)
            pair = [Joint((0, 0, a), (size, 0, 0), math.inf, math.inf, 9e8, mode="line"),
                    Joint((0, 0, a * share), (size * share, 0, 0), math.inf, math.inf, between(rng, 5e4, 9e5) * share, mode="line")]
        else:  # On a line, and no limit is in the way.
            share = 10 ** rng.uniform(-2, 0)
            pair = [Joint((0, 0, 0), (size, 0, 0), math.inf, math.inf, between(rng, 1, 1e3), mode="line"),
                    Joint((0, 0, 0), (size * share, 0, 0), math.inf, between(rng, 1, 1e3), 1e3, mode="line")]
        yield pair if rng.random() < 0.5 else pair[::-1]


def set_pairs(rng, count):
    """Groups with a joint that a zero limit leaves one duration or any, next to joints that can take it, cannot, or have one too."""
    for n in range(count):
        t, v, a = between(rng, 0.3, 30), between(rng, 0.2, 2) * rng.choice((-1, 1)), between(rng, 0.01, 0.2)
        p = rng.uniform(-1, 1)
        cruise = Joint((p, v, 0), (p + v * t, v, 0), 3, 0, rng.choice((1, math.inf)))
        rise = Joint((0, 0.25, 0.125), (0.25 * (k := rng.randint(1, 40)) / 4 + (k / 4)**2 / 16, 0.25 + k / 32, 0.125), 5, 1, 0)
        same = Joint((p, v, 0), (0, v, 0), 0, 0, 1, "velocity")
        kept, free = (Joint((p, v, 0), (p, v, 0), math.inf, math.inf, math.inf, control) for control in ("velocity", "position"))
        turn = Joint((0, 0.5, a), (0, 0.5 + a * t, a), 1, 1, 0, "velocity")
        first = (cruise, rise, same, turn)[n % 4]
        slow = REST._replace(target=(rng.uniform(-4, 4), 0, 0))
        others = [slow, slow._replace(a_max=math.inf, j_max=math.inf), slow._replace(j_max=math.inf), Joint((0, 0.3, 0), (0, 0.3, 0), 1, 1, 1),
                  slow._replace(v_max=math.inf), Joint((0, 0, 0), (0, 0.7, 0), 1, 1, 5, "velocity"), first, same,
                  kept, kept._replace(v_max=0), slow._replace(v_max=math.inf, a_max=9e8, j_max=math.inf), free]
        group = [first, *rng.sample(others, rng.choice((1, 1, 2)))]
        if n % 5 == 0:  # on a line
            r = rng.choice((0.5, 2.0, -0.25))
            if first.control == "position":
                scaled = [tuple(r * x for x in state) for state in (cruise.current, cruise.target)]
                group = [cruise._replace(mode="line"), Joint(*scaled, 9, rng.choice((0, 1)), cruise.j_max, mode="line")] + others[:n % 2]
            else:
                group = [slow._replace(a_max=math.inf, j_max=math.inf, mode="line"),
                         slow._replace(target=(r * slow.target[0], 0, 0), a_max=rng.choice((1, math.inf)), j_max=math.inf, mode="line")]
        rng.shuffle(group)
        yield group, {} if n % 3 else {"min_duration": rng.choice((0.1, 5.0))} if n % 2 else {"cycle": rng.choice((0.25, 0.001))}


def set_problems(rng, count=1000):
    """The groups of set_pairs: what is wrong, and how many have a motion."""
    wrong, seen, kept = [], {}, 0
    for group, pace in set_pairs(rng, count):
        if any(isinstance(alone(joint), str) for joint in group):
            continue
        answer = attempt(lambda: motion.plan_joints(group, **pace))
        name = str(answer) if isinstance(answer, str) else "planned with a jump" if any(map(leaps, group)) else "planned"
        seen[name] = seen.get(name, 0) + 1
        found = named_problems(group, answer, pace) if isinstance(answer, str) else []
        if any(map(boundless, group)) != (answer == "Unbounded"):
            found.append(f"{name}, and only a position without any limit is Unbounded")
        kept += any(joint.control == "velocity" and joint.a_max == math.inf and joint.v_max == math.inf for joint in group) and name.startswith("planned")
        if answer not in ("LimitRange", "Unbounded"):
            found += group_problems(group, pace)
        wrong += [f"{what}: {group} {pace}" for what in found]
    print(f"{sum(seen.values())} groups with a zero limit or a jump: {dict(sorted(seen.items()))}, {kept} planned with a speed that nothing limits")
    if min(seen.get(name, 0) for name in ("planned", "planned with a jump", "TrajectoryDuration", "LimitRange", "Unbounded")) < count / 50 or kept < count / 50:
        wrong.append("an answer to these groups is rare")
    return wrong


def pair_problems(rng, count=200):
    """The pairs of open_pairs: what is wrong, and how many of them get LimitRange, in time and on a line."""
    wrong, refused, planned = [], {"time": 0, "line": 0}, {"time": 0, "line": 0}
    for pair in open_pairs(rng, count):
        if any(isinstance(alone(joint), str) for joint in pair):
            wrong.append(f"no motion alone for one of {pair}")
            continue
        answer = attempt(lambda: motion.plan_joints(pair))
        mode = pair[0].mode
        if answer == "LimitRange":
            refused[mode] += 1
            wrong += [f"{what}: {pair}" for what in named_problems(pair, answer)]
        elif isinstance(answer, str):
            wrong.append(f"{answer} for {pair}")
        else:
            planned[mode] += 1
            wrong += [f"{what}: {pair}" for what in problems(pair, answer) + ([] if as_before(pair, [0, 1], {}) else group_problems(pair, {}))]
    for mode in refused:
        if min(refused[mode], planned[mode]) < count / 8:
            wrong.append(f"{refused[mode]} pairs with {mode!r} got LimitRange, and {planned[mode]} a motion")
    print(f"{count} pairs that have a motion alone and lack limits: {refused['time']} in time and {refused['line']} on a line got LimitRange")
    return wrong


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


def moving_problems(rng, count=600):
    """`all_if_moving` is `time` for all that have it if a joint of the list arrives moving, and else `independent`; `moving_together`
    is `time_if_necessary`. Spec: spec/motion.md, "all together as soon as one arrives moving"."""
    def key(answer):
        return (str(answer), answer.joint) if isinstance(answer, str) else [words(one) for one in answer]

    wrong, seen = [], {True: 0, False: 0}
    for n in range(count):
        kinds = ("rest", "stands") if n % 3 == 0 else ("rest", "move", "velocity", "stands")
        joints = [joint(rng, rng.choice(kinds), rng.choice(("all_if_moving",) * 4 + ("moving_together", *MODES))) for _ in range(rng.randint(1, 6))]
        moving = any(j.mode not in ("independent", "off") and tuple(j.target[1:]) != (0, 0) for j in joints)
        names = {"all_if_moving": "time" if moving else "independent", "moving_together": "time_if_necessary"}
        plain = [j._replace(mode=names.get(j.mode, j.mode)) for j in joints]
        pace = settings(rng)
        here, there = (attempt(lambda: motion.plan_joints(which, **pace)) for which in (joints, plain))
        seen[moving] += not isinstance(there, str)
        if key(here) != key(there):
            wrong.append(f"all_if_moving is not {names['all_if_moving']}: {joints} {pace}")
    return wrong if min(seen.values()) > count / 10 else wrong + [f"too few calls planned, {seen}"]


def check(seed=11, count=CALLS):
    rng = random.Random(seed)
    counts, failures, groups, lines, open_ones, reordered = {}, 0, 0, 0, 0, 0
    outside = random.Random(seed + 1)
    back = Counter()
    for joints in itertools.chain(FIXED, calls(rng, count)):
        pace = settings(rng)
        if outside.random() < 0.3:
            joints = (sent_along if outside.random() < 0.7 else sent_out)(outside, joints) if sum(j.mode == "line" for j in joints) > 1 else sent_out(outside, joints)
        answer = attempt(lambda: motion.plan_joints(joints, **pace))
        try:
            wrong = problems(joints, answer, pace=pace)
        except Unseen:
            back["left out"] += 1
            continue
        if isinstance(answer, str) and not wrong:
            wrong = named_problems(joints, answer, pace)
        members = [joint for joint in joints if grouped(joint)]
        too_long = answer == "TrajectoryDuration" and answer.joint is None
        if ((not isinstance(answer, str) or too_long) and (len(members) > 1 or members and pace)
                and not as_before(members, range(len(members)), pace)):
            wrong += group_problems(members, pace)
            groups += 1
            lines += questions_of(members) is not members
            open_ones += any(map(endless, members))
            if not too_long and any(isinstance(got, motion.GroupTrajectory) != grouped(joint) for joint, got in zip(joints, answer)):
                wrong.append("a joint outside the group has a motion of the group, or the other way round")
        # The order of the joints changes the order of the answers, and hardly ever more.
        order = list(range(len(joints)))
        rng.shuffle(order)
        again = attempt(lambda: motion.plan_joints([joints[i] for i in order], **pace))
        if isinstance(answer, str) or isinstance(again, str):
            # Of several joints at fault another one can come first, so the second error is judged like the first.
            moved = [joints[i] for i in order]
            same = isinstance(answer, str) and isinstance(again, str) and not problems(moved, again, pace=pace) + named_problems(moved, again, pace)
        else:
            same = [words(answer[i]) for i in order] == [words(t) for t in again]
            if not same and (isinstance(line_back(members), dict) or questions_of(members) is not members and len(line_of(members)[1]) > 1):
                # Joints that could each be the reference: the first one is, so the last digits may differ.
                same = all(near(answer[i], t) for i, t in zip(order, again))
            if not same and all(abs(answer[i].duration - t.duration) <= 2**-38*t.duration + 2**-40 for i, t in zip(order, again)):
                # The planner tries the joints in their order, so it can end at another place within its tolerance. That answer is judged like the first.
                same = not problems([joints[i] for i in order], again, pace=pace)
                reordered += 1
        if not same:
            wrong.append("another order of the joints gets another answer")
        name = answer if isinstance(answer, str) else "planned"
        if any(map(strays, joints)) or isinstance(line_back(members), dict):
            back[name] += 1
            back["groups"] += not isinstance(answer, str) and len(members) > 1 and any(map(strays, members))
            back["on a line"] += not isinstance(answer, str) and isinstance(line_back(members), dict)
            back["a line outside, and no joint of it"] += isinstance(line_back(members), dict) and not any(strays(joint) for joint in members if joint.mode == "line")
            back["without a limit"] += not isinstance(answer, str) and any(map(strays, members)) and any(map(endless, members))
            back["groups with a setting"] += not isinstance(answer, str) and bool(pace) and any(map(strays, members))
        counts[name] = counts.get(name, 0) + 1
        for what in wrong[:3]:
            failures += 1
            print(f"{what}\n    {joints} {pace}")
    print(f"{sum(counts.values())} calls ({', '.join(f'{n} {name}' for name, n in sorted(counts.items()))}), "
          f"{failures} failures. {groups} groups that move or have a setting were checked by themselves, {lines} with joints on a line, "
          f"{open_ones} with a joint without a speed or acceleration limit")
    print(f"{reordered} calls with other digits for another order of the joints")
    if reordered > MOST_REORDERED*counts.get("planned", 0):
        failures += 1
        print("another order of the joints gives other digits too often")
    print("with a start outside the limits:", ", ".join(f"{n} {name}" for name, n in sorted(back.items())))
    # A cycle out of range is an error of the group as a whole, and nothing without a group.
    for joints, right in (([REST, REST], ("InvalidInput", None)), ([REST._replace(mode="independent")], None)):
        got = attempt(lambda: motion.plan_joints(joints, cycle=1e-9))
        if (str(got), got.joint) != right if isinstance(got, str) else right is not None:
            failures += 1
            print(f"a cycle of 1e-9 s: {got!r}")
    # The slower joint takes 3.84952017214216913... and 3.84952017214216883... s. In the second group pf - p0 is no binary64 number, and rounded to one
    # it is the way of the first.
    for start, target, right in ((0, 4.1730776842211199, 3.8495201721421695), (0.1503771616124675, 4.323454845833587, 3.849520172142169)):
        joints = [Joint((0, -0.096821697521854655, 0), (-2.899565233917615, 0, 0), 0.86992656317316053, 2.1305282683054245),
                  Joint((start, 0.45718002202117658, 0), (target, 0, 0), 1.117757832963042, 6.495947242980959)]
        got = attempt(lambda: motion.plan_joints(joints))
        for what in [f"{got!r} instead of {right} s"] if isinstance(got, str) or got[0].duration != right else group_problems(joints, {}):
            failures += 1
            print(f"a group whose slower joint sets the time: {what}")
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
    for what in moving_problems(rng):
        failures += 1
        print(what)
    for what in axes_problems(rng) + pair_problems(rng) + set_problems(rng):
        failures += 1
        print(what)
    needed = {"planned", "InvalidInput", "TrajectoryDuration", "NoLine", "SpeedLimit", *SPECIAL}
    if back["left out"] > max(3, count / 100):  # nothing is known of these but that they were asked
        print(f"{back['left out']} calls were left out")
        return 1
    if min(back[name] for name in ("groups", "groups with a setting", "NoLine", "on a line", "without a limit", "planned")) < 20:
        print("too few starts outside the limits")
        return 1
    if needed - counts.keys() or groups < 300 or lines < 200 or open_ones < 150:
        print(f"no call got {needed - counts.keys()}, and {groups} groups moved, {lines} on a line")
        return 1
    return 1 if failures else 0


# ---- Ruckig

def compared(rng, count):
    """Calls that both can answer: no nonsense in a joint that is off, and one direction of a group."""
    for joints in calls(rng, count):
        joints = [j._replace(v_max=20.0 if j.v_max == math.inf else j.v_max, a_max=50.0 if j.a_max == math.inf else j.a_max) for j in joints]
        clean = [j if math.isfinite(j.v_max) and j.v_max > 0 and j.a_max > 0 and j.j_max > 0 else
                 j._replace(target=(0.0, 0.0, 0.0), v_max=1.0, a_max=1.0, j_max=1.0) for j in joints]
        # Ruckig has its own way back from a start outside: check_outside.py compares those of one joint.
        if not any(map(strays, clean)) and not isinstance(expected(clean), set):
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
    _, (first, *_), c = line_of([joints[i] for i in line])
    one = line[first]
    for k in range(TIMES - 1):  # after the end, joints in velocity control go on, and the others may
        gone = position(k, one) - joints[one].current[0]
        for i in line:
            r = float(ratio(joints[i], joints[one], c))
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
