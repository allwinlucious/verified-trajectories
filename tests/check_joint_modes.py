"""Tests the joint modes of the shared library, through python/motion, and compares them with Ruckig.

    MOTION_LIBRARY=build/libmotion.so python tests/check_joint_modes.py
    ... check_joint_modes.py cases > cases.txt; (Ruckig's harness) < cases.txt > ruckig.txt
    MOTION_LIBRARY=... python tests/check_joint_modes.py against cases.txt ruckig.txt

`plan_joints` finds no motion of its own, so the checker decides from "The first version" in spec/many-axes-modes.md
alone who answers for each joint and which joint an error names, asks `plan` or `plan_axes` for that answer (check_library.py and check_axes.py check
those), and expects the same words. The motion of a joint that is off, and the speed of every joint until the last one
has ended, it computes itself, in exact arithmetic.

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


def expected(joints):
    """The trajectory of each joint, None for one that is off, or the possible errors."""
    own = [None if joint.mode == "off" else alone(joint) for joint in joints]
    errors = {answer for answer in own if isinstance(answer, str)}
    if any(joint.mode == "off" and not all(map(math.isfinite, joint.current)) for joint in joints):
        errors.add("InvalidInput")
    if errors:
        return errors
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    if len(group) > 1:
        members = [joints[i] for i in group]
        lines = {joint.mode == "line" for joint in members}
        if len(lines) > 1 or not all(map(rest_to_rest, members)):
            return {"CommonDuration"}
        moved = attempt(lambda: motion.plan_axes(
            [m.current[0] for m in members], [m.target[0] for m in members], [m.v_max for m in members],
            [m.a_max for m in members], [m.j_max for m in members], line=lines.pop()))
        if isinstance(moved, str):
            return {moved}
        for i, trajectory in zip(group, moved):
            own[i] = trajectory
    return own


def named_problems(joints, answer):
    """Whether the joint that an error names caused it, by the table "Which joint" of the spec."""
    own = [None if joint.mode == "off" else alone(joint) for joint in joints]
    for i, joint in enumerate(joints):
        if joint.mode == "off" and not all(map(math.isfinite, joint.current)):
            own[i] = Refusal("InvalidInput")
    first = next(((str(found), i) for i, found in enumerate(own) if isinstance(found, str)), None)
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    at = answer.joint
    if answer in ("InvalidInput", "TrajectoryDuration"):
        right = (str(answer), at) == first if first else at is None and len(group) > 1
    elif at not in range(len(joints)):
        right = False
    elif answer == "CommonDuration":
        lines = {joints[i].mode == "line" for i in group if i != at}
        right = at in group and (not rest_to_rest(joints[at]) or (joints[at].mode != "line") in lines)
    else:
        planned = expected(joints)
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


def problems(joints, answer, want=None):
    """What is wrong with an answer: a list of trajectories, or the name of an error."""
    want = expected(joints) if want is None else want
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


def calls(rng, count):
    for _ in range(count):
        size = rng.choice((1, 2, 3, 6, 7, 32))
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
    # The spec's blocked example: both joints move, and the least common duration is not one of theirs.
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
    # 0 and -0 are one place and one speed.
    [REST._replace(target=(-0.0, -0.0, 0.0)), REST],
]


def check():
    rng = random.Random(11)
    counts, failures = {}, 0
    for joints in itertools.chain(FIXED, calls(rng, CALLS)):
        answer = attempt(lambda: motion.plan_joints(joints))
        wrong = problems(joints, answer)
        if isinstance(answer, str) and not wrong:
            wrong = named_problems(joints, answer)
        # The order of the joints changes nothing but the order of the answers.
        order = list(range(len(joints)))
        rng.shuffle(order)
        again = attempt(lambda: motion.plan_joints([joints[i] for i in order]))
        if isinstance(answer, str) or isinstance(again, str):
            # Of several joints at fault another one can come first, so the second error is judged like the first.
            moved = [joints[i] for i in order]
            same = isinstance(answer, str) and isinstance(again, str) and not problems(moved, again) + named_problems(moved, again)
        else:
            same = [words(answer[i]) for i in order] == [words(t) for t in again]
        if not same:
            wrong.append("another order of the joints gets another answer")
        name = answer if isinstance(answer, str) else "planned"
        counts[name] = counts.get(name, 0) + 1
        for what in wrong[:3]:
            failures += 1
            print(f"{what}\n    {joints}")
    print(f"{sum(counts.values())} calls ({', '.join(f'{n} {name}' for name, n in sorted(counts.items()))}), "
          f"{failures} failures")
    whole = attempt(lambda: motion.plan_joints(LONG_LINE))
    if (str(whole), getattr(whole, "joint", 0)) != ("TrajectoryDuration", None):
        failures += 1
        print(f"a line that takes too long only together: {whole!r}")
    needed = {"planned", "InvalidInput", "TrajectoryDuration", "CommonDuration", "SpeedLimit"}
    if needed - counts.keys():
        print(f"no call got {needed - counts.keys()}")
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
            fields += [repr(float(x)) for x in (*j.current, *j.target, j.v_max, j.a_max, j.j_max)]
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
    ways = [(i, j.current[0], j.target[0] - j.current[0]) for i, j in enumerate(joints) if grouped(j) and j.mode == "line"]
    for k in range(TIMES):
        shares = [(position(k, i) - start) / way for i, start, way in ways]
        if max(shares) - min(shares) > 1e-6 + 1e-9 / min(abs(way) for _, _, way in ways):
            return True
    return False


def against(cases_path, ruckig_path):
    """Durations, and the states of every motion of which there is only one."""
    answers = {line.split()[0]: line.split()[1:] for line in open(ruckig_path) if line.strip()}
    counts = dict.fromkeys(("durations", "states", "speed", "left", "stretched", "zero"), 0)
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
        slack = 1e-6 * max(1.0, seconds)
        if many and joints[group[0]].mode == "line" and off_the_line(joints, position):
            counts["left"] += 1
            continue
        last = max((t.duration for j, t in zip(joints, here) if j.mode != "off"), default=0.0)
        counts["durations"] += 1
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
            if i in group and (stretched or (many and j.mode != "line")):
                continue  # any motion of the group's duration is right
            for k in range(TIMES):
                t = seconds * k / (TIMES - 1) if k < TIMES - 1 else seconds + 0.5
                off = abs(trajectory.sample(t).p - position(k, i)) / max(1.0, abs(position(k, i)))
                counts["states"] += 1
                worst = max(worst, off)
                if off > 1e-5:
                    fail(f"{name}: joint {i} ({j.mode}, {j.control}) at {t}: {trajectory.sample(t).p}, Ruckig {position(k, i)}")
    print(f"{counts['durations']} durations and {counts['states']} states compared with Ruckig, worst difference of a "
          f"state {worst:.2g}, {failures} failures. Not compared: {counts['left']} calls in which Ruckig leaves the line, "
          f"{counts['speed']} that pass a speed limit, the group in {counts['stretched']} calls where Ruckig stretches it, "
          f"{counts['zero']} joints that are off and at 0 for Ruckig")
    return 1 if failures or counts["durations"] < 100 or counts["states"] < 1000 else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["cases"]:
        sys.exit(cases())
    if sys.argv[1:2] == ["against"]:
        sys.exit(against(*sys.argv[2:4]))
    sys.exit(check())
