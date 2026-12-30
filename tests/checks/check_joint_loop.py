"""Tests the control loop for several joints of the shared library, through python/motion.

    MOTION_LIBRARY=build/libmotion.so python tests/checks/check_joint_loop.py

`Model` is the loop as chapters 6 and 7 of spec/motion.md describe it, written from these alone: which joints keep
their motions, which are planned and with which timing, what each cycle answers and which joint an error names. It asks `plan_joints` and `stop` for the motions
(check_joint_modes.py and check_controller.py check those). Random sessions of targets that change, errors, stops, releases,
timings and cycle times that change and joints that come and go have to give the same states, flags and errors as the model, bit for bit, and an error may not change a bit of
the memory. Times are compared exactly, so every cycle time is a power of two.
"""
import ctypes
import math
import random
import struct
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_controller as one_joint  # noqa: E402
import check_joint_modes as modes  # noqa: E402  (it adds python/ to the path)
import motion  # noqa: E402
from motion import Joint  # noqa: E402

SESSIONS = 900
STEPS = 30
CLOSE = 1e-9  # how near the speed test may be to its limit before the rounded durations cannot decide it
LAST = 2 ** 53
OWN = 14  # the words of a motion_move that hold a trajectory of its own


class Failure(AssertionError):
    pass


class Undecided(Exception):
    """The rounded durations cannot tell whether a joint passes its speed limit."""


def expect(condition, message):
    if not condition:
        raise Failure(message)


# ---- What the spec says

def fields(joint):
    """What the mode and the control of a joint read, as numbers: 0.0 and -0.0 are one, and a NaN is not even itself."""
    if joint.mode == "off":
        return list(joint.current)
    p, v, a = joint.current
    free = joint.j_max == math.inf
    read = [p, v] + ([] if free else [a]) + list(joint.target[1:]) + [joint.a_max, joint.j_max]
    return read + ([joint.target[0], joint.v_max] if joint.control == "position" else [])


def unchanged(x, y):
    if x.mode != y.mode or (x.mode != "off" and x.control != y.control):
        return False
    a, b = fields(x), fields(y)
    return len(a) == len(b) and all(p == q for p, q in zip(a, b))


class Held(NamedTuple):
    joint: Joint
    trajectory: object
    count: int
    time: Fraction  # since the motion began


def settled(joints):
    """The mode "all_if_moving" is "time" if some joint arrives moving, and else "independent". "moving_together" is another name."""
    moving = any(joint.mode not in ("independent", "off") and not modes.at_rest(joint.target) for joint in joints)
    names = {"all_if_moving": "time" if moving else "independent", "moving_together": "time_if_necessary"}
    return [joint._replace(mode=names.get(joint.mode, joint.mode)) for joint in joints]


class Model:
    """The controller of the spec. `mode` is idle, following, stopping or released."""

    def __init__(self, cycle):
        self.cycle, self.mode, self.held, self.timing = cycle, "idle", [], (0.0, False)

    def keeps(self, joints, timing):
        """For each joint whether it keeps its motion, when something has to be planned."""
        if self.mode != "following" or len(joints) != len(self.held) or timing != self.timing:
            return [False] * len(joints)
        same = [unchanged(held.joint, joint) for held, joint in zip(self.held, joints)]
        group = all(ok for ok, joint in zip(same, joints) if modes.grouped(joint))
        return [ok and (group or not modes.grouped(joint)) for ok, joint in zip(same, joints)]

    def left(self, held):
        return Fraction(held.trajectory.duration) - held.time

    def too_fast(self, held):
        """The place of the first joint that passes its speed limit before another one ends, or None."""
        last = max(map(self.left, held))
        for i, one in enumerate(held):
            joint = one.joint
            if joint.mode == "off" or joint.control != "position" or joint.target[2] == 0 or joint.v_max == math.inf:
                continue
            # A joint that slows down first may be past its limit only at a later end, and at none before: every end counts.
            for end in map(self.left, held):
                if end < self.left(one):
                    continue
                speed = abs(Fraction(joint.target[1]) + Fraction(joint.target[2]) * (end - self.left(one)))
                over = float(speed / Fraction(joint.v_max) - 1 - Fraction(1, 10**12))
                if abs(over) <= CLOSE * (1 + float(abs(last))):
                    raise Undecided
                if over > 0:
                    return i
        return None

    def plan(self, joints, timing):
        """The motions of these joints. With a timing, one that waits for nobody and does not stand has it by itself, as a group of one."""
        least, whole = timing
        if least == 0 and not whole:
            return motion.plan_joints(joints)
        pace = dict(min_duration=least or None, cycle=self.cycle if whole else None)
        answer = modes.attempt(lambda: motion.plan_joints(joints, **pace))
        if isinstance(answer, str) and answer != "SpeedLimit":
            return answer
        together = [joint for joint in joints if modes.grouped(joint)]
        group = iter(motion.plan_joints(together, **pace) if together else [])
        out = []
        for i, joint in enumerate(joints):
            if modes.grouped(joint):
                out.append(next(group))
            elif joint.mode == "off" or modes.stands(joint):
                out.append(motion.plan_joints([joint])[0])
            else:
                one = modes.attempt(lambda: motion.plan_joints([joint._replace(mode="time")], **pace))
                if isinstance(one, str):
                    return modes.Refusal(str(one), i)
                out.append(one[0])
        return out

    def next(self, joints, timing):
        """The motions of the next cycle and whether they were planned, or a Refusal."""
        if self.mode == "stopping":
            return self.held, False
        kept = self.keeps(joints, timing)
        if kept and all(kept):
            return self.held, False
        places = [i for i, keep in enumerate(kept) if not keep]
        answer = modes.attempt(lambda: self.plan([joints[i] for i in places], timing))
        if isinstance(answer, str):
            return modes.Refusal(str(answer), None if answer.joint is None else places[answer.joint]), True
        held = list(self.held) if any(kept) else [None] * len(joints)
        for i, trajectory in zip(places, answer):
            held[i] = Held(joints[i], trajectory, 0, Fraction(0))
        bad = self.too_fast(held)
        return (held if bad is None else modes.Refusal("SpeedLimit", bad)), True

    def update(self, joints, timing=(0.0, False)):
        """The answer, or a Refusal that changes nothing. `finished` is None where the model cannot tell."""
        held, fresh = self.next(joints if self.mode == "stopping" else settled(joints), timing)
        if isinstance(held, str):
            return held
        out, after = [], []
        for one in held:
            k = one.count + 1
            time = one.time + Fraction(self.cycle)
            t = float(time)
            expect(t == time, f"the time {time} is no binary64 number")
            state = one.trajectory.sample(t)
            # The duration is rounded toward zero, so at that very time it does not tell whether the motion has ended.
            end = one.trajectory.duration
            out.append(motion.Output(state, None if end == t != 0 else end < t, fresh and one.count == 0, t, one.trajectory.jerk(t)))
            after.append(Held(one.joint._replace(current=tuple(state)), one.trajectory, k, time))
        self.held = after
        if self.mode != "stopping":
            self.mode, self.timing = "following", timing
        return motion.JointsOutput(out, None, fresh)

    def stop(self, limits):
        if self.mode == "idle" or len(limits) != len(self.held):
            return modes.Refusal("InvalidInput")
        stops = []
        for i, (one, bound) in enumerate(zip(self.held, limits)):
            answer = modes.attempt(lambda: motion.stop(one.joint.current, *bound))
            if isinstance(answer, str):
                return modes.Refusal(str(answer), i)
            stops.append(Held(one.joint, answer, 0, Fraction(0)))
        self.held, self.mode = stops, "stopping"
        return None

    def release(self):
        if self.mode == "stopping":
            self.mode = "released"


# ---- A session

def memory(controller):
    """What an error leaves as it was: the head, and what each place holds."""
    return bytes(controller._raw) + b"".join(bytes(place.now) for place in controller._places)


def same_error(got, want, what):
    expect(isinstance(got, str), f"{what}: answered, not {want} of joint {want.joint}")
    expect((str(got), got.joint) == (str(want), want.joint), f"{what}: {got} of joint {got.joint}, not {want} of joint {want.joint}")


def exact(value):
    """A state or a number by its bits, so that 0.0 and -0.0 differ."""
    return struct.pack("<3d", *value) if isinstance(value, tuple) else struct.pack("<d", value)


def same_answer(got, want, what):
    expect(not isinstance(got, str), f"{what}: refused with {got} of joint {getattr(got, 'joint', None)}")
    expect(len(got.joints) == len(want.joints), f"{what}: {len(got.joints)} answers for {len(want.joints)} joints")
    for i, (a, b) in enumerate(zip(got.joints, want.joints)):
        for name in motion.Output._fields:
            if name == "finished" and b.finished is None:
                continue
            expect(exact(getattr(a, name)) == exact(getattr(b, name)), f"{what}: joint {i} has {name} {getattr(a, name)}, not {getattr(b, name)}")
    flags = all(one.finished for one in got.joints), want.new_calculation
    expect((got.finished, got.new_calculation) == flags, f"{what}: the flags of the call differ")


def on_way(one, held):
    """Whether the joint is still on its way back within its limits, up to rounding."""
    return held.trajectory.recovery > 0 and one.time <= held.trajectory.recovery * (1 + CLOSE)


def bounds(joints, output, moving, held, what):
    """Every commanded state keeps its limits once the joint is back within them: the acceleration always, and the speed until the
    last joint has ended."""
    room = 1 + Fraction(2, 10**12)
    for i, (joint, one) in enumerate(zip(joints, output.joints)):
        if joint.mode == "off" or on_way(one, held[i]):
            continue
        expect(joint.a_max == math.inf or abs(Fraction(one.state.a)) <= Fraction(joint.a_max) * room, f"{what}: joint {i} accelerates with {one.state.a}")
        if joint.control == "position" and joint.v_max != math.inf and (moving or joint.target[2] == 0):
            expect(abs(Fraction(one.state.v)) <= Fraction(joint.v_max) * room, f"{what}: joint {i} moves at {one.state.v}")


def moved_group(joints, output):
    """Whether this call planned a group of several joints of which one was moving."""
    group = [joint for joint, one in zip(joints, output.joints) if one.new_calculation and modes.grouped(joint)]
    return len(group) > 1 and any(joint.current[1] != 0 for joint in group)


def unlimited_group(joints, output):
    """Whether this call planned a group of several joints of which one has no speed or no acceleration limit."""
    group = [joint for joint, one in zip(joints, output.joints) if one.new_calculation and modes.grouped(joint)]
    return len(group) > 1 and any(map(modes.endless, group))


def inside(bound, state):
    """Whether the state is within the limits, also once its acceleration is gone."""
    if math.isinf(bound[2]):
        return False
    v_max, a_max, j, v, a = map(Fraction, (*bound, state[1], state[2]))
    return abs(v) <= v_max and abs(a) <= a_max and abs(2 * j * v + a * abs(a)) <= 2 * j * v_max


def timing_for(rng, duration, cycle):
    """A minimum duration, mostly near what the joints take, and whether to take whole cycles."""
    least = rng.choice((0.0, rng.uniform(0, 2 * duration), rng.randrange(1, 60) * cycle))
    return min(least, 7000.0), rng.random() < 0.5


def usable(joint):
    """Limits that a stop accepts, also for a joint that is off and has none."""
    good = all(1e-6 <= x < 1e9 for x in (joint.v_max, joint.a_max)) and (1e-6 <= joint.j_max < 1e9 or joint.j_max == math.inf)
    return (joint.v_max, 2 * joint.a_max, joint.j_max) if good else (1.0, 2.0, 30.0)


def altered(rng, joints):
    """What a caller may change from one cycle to the next: (what, the new joints)."""
    joints = list(joints)
    i = rng.randrange(len(joints))
    one = joints[i]
    what = rng.choice(("target", "target", "target", "own target", "own target", "mode", "limit", "noise", "zero", "broken", "count", "far"))
    if what == "target":
        joints[i] = one._replace(target=(rng.uniform(-3, 3), *one.target[1:]))
    elif what == "own target":  # of a joint outside the group, if there is one
        others = [n for n, joint in enumerate(joints) if joint.mode in ("independent", "time_if_necessary")] or [i]
        i = rng.choice(others)
        end = rng.choice((0.0, 0.0, 0.05 * joints[i].a_max if math.isfinite(joints[i].a_max) and joints[i].j_max != math.inf else 0.0))
        joints[i] = joints[i]._replace(target=(rng.uniform(-3, 3), 0.0, end))
    elif what == "mode":
        joints[i] = one._replace(mode=rng.choice((*modes.MODES, "all_if_moving", "moving_together")))
    elif what == "limit":
        name = rng.choice(("a_max", "a_max", "v_max"))  # raised, or lowered, also below what the joint has now
        joints[i] = one._replace(**{name: getattr(one, name) * rng.choice((1.5, 0.5, 0.1))})
    elif what == "noise":  # a measured state instead of the commanded one
        p, v, a = one.current
        joints[i] = one._replace(current=(p + 1e-9, v, a))
    elif what == "zero":  # equal as numbers, so nothing changes
        joints[i] = one._replace(target=tuple(-x if x == 0 else x for x in one.target))
    elif what == "broken":
        joints[i] = one._replace(**rng.choice((dict(a_max=-1.0), dict(target=(0.0, math.nan, 0.0)), dict(current=(math.inf, 0.0, 0.0)))))
    elif what == "far":
        joints[i] = one._replace(target=(1e9, 0.0, 0.0), control="position")
    elif rng.random() < 0.5:
        joints.insert(i, Joint((0.0, 0.0, 0.0), (0.5, 0.0, 0.0), 1.0, 2.0, 10.0, mode=rng.choice(("time", "independent"))))
    elif len(joints) > 1:
        del joints[i]
    return what, joints


def senseless(rng):
    return rng.choice((None, [], [None], iter(int, 1), "joints", [Joint((math.nan,) * 3, mode="phase")]))


def start_of(rng):
    """Joints that can start: mostly a group from rest to rest beside others."""
    while True:
        size = rng.choice((1, 2, 3, 3, 4, 6))
        choice = rng.choice(("independent", "all_if_moving"))
        shared = rng.choice(("time", "line", "time_if_necessary", choice))
        joints = [modes.joint(rng, "rest", shared) if rng.random() < 0.55 else
                  modes.joint(rng, rng.choice(("rest", "move", "velocity")), rng.choice(("independent", "independent", "off", choice)))
                  for _ in range(size)]
        answer = modes.attempt(lambda: motion.plan_joints(joints))
        if not isinstance(answer, str):
            return joints, max(trajectory.duration for trajectory in answer)


def session(rng, make, seen, steps=STEPS):
    """One controller from its start on, beside the model."""
    joints, duration = start_of(rng)
    cycle = 2.0 ** max(-19, min(9, math.floor(math.log2(max(duration, 1e-4) / rng.choice((8, 20, 60))))))
    controller, model = make(cycle), Model(cycle)
    timed = rng.random() < 0.6
    timing = timing_for(rng, duration, cycle) if timed else (0.0, False)
    braking = None  # the limits of the stop, and which joints began it within them
    for step in range(steps):
        what = f"cycle {step + 1}"
        event = rng.random()
        if event < 0.06:
            limits = [usable(joint) for joint in joints]
            if rng.random() < 0.3:  # an acceleration limit below the present acceleration
                i = rng.randrange(len(limits))
                limits[i] = (limits[i][0], max(1e-6, limits[i][1] * 0.05), limits[i][2])
            if rng.random() < 0.3:
                i = rng.randrange(len(limits))
                limits = rng.choice((limits[:i] + [(-1.0, 1.0, 1.0)] + limits[i + 1:], limits + [(1.0, 1.0, 1.0)]))
            before, states = memory(controller), [one.joint.current for one in model.held]
            want, got = model.stop(limits), modes.attempt(lambda: controller.stop(limits))
            if want is None:
                expect(got is None, f"{what}: the stop is refused with {got}")
                braking = limits, [inside(*pair) for pair in zip(limits, states)]
                seen["stops"] += 1
                seen["stops from outside"] += any(one.trajectory.recovery > 0 for one in model.held)
            else:
                same_error(got, want, f"{what}, a stop")
                expect(memory(controller) == before, f"{what}: a refused stop changes the memory")
                seen["refused stops"] += 1
        elif event < 0.09 and timed:
            wrong = rng.random() < 0.2
            other = rng.choice((0.0, -1.0, math.nan, math.inf, 2.0 ** 10)) if wrong else cycle * 2.0 ** rng.randrange(-3, 4)
            before = memory(controller)
            answer = modes.attempt(lambda: controller.set_cycle(other))
            if not 1e-6 <= other <= 1e3:
                expect(answer == "InvalidInput", f"{what}: a cycle time of {other} is accepted")
            else:
                expect(answer is None, f"{what}: a cycle time of {other} is refused with {answer}")
                expect(other != model.cycle or memory(controller) == before, f"{what}: the cycle time that is set changes something")
                model.cycle = other
                seen["cycle times"] += 1
                seen["cycle times in a stop"] += model.mode == "stopping"
            expect(answer is None or memory(controller) == before, f"{what}: a refused cycle time changes the memory")
        elif event < 0.12:
            before = memory(controller)
            expect(model.mode == "stopping" or controller.release() is None and memory(controller) == before,
                   f"{what}: release changes a controller that does not stop")
            still = all(tuple(one.joint.current[1:]) == (0.0, 0.0) for one in model.held)
            if model.mode == "stopping" and (still or rng.random() < 0.3):
                model.release()
                controller.release()
                braking = None
                seen["releases" if still else "releases in motion"] += 1
        asked = joints
        if event > 0.6 and model.mode != "stopping":
            kind, asked = altered(rng, joints)
            seen[kind] += 1
        new = timing
        if timed and event > 0.95 and model.mode != "stopping":
            new = rng.choice((timing_for(rng, duration, cycle), (0.0, False), (-0.0, timing[1])))
            seen["new timing"] += new != timing
        stopping = model.mode == "stopping"
        given = senseless(rng) if stopping else asked
        before, old = memory(controller), [one.trajectory for one in model.held]
        moving = None
        try:
            want = model.update(asked, new)
        except Undecided:
            seen["undecided"] += 1
            return
        got = modes.attempt(lambda: controller.update(given, min_duration="soon" if stopping else new[0], whole_cycles=None if stopping else new[1]))
        if isinstance(want, str):
            same_error(got, want, what)
            expect(memory(controller) == before, f"{what}: an error changes the memory")
            seen[str(want)] += 1
            continue
        same_answer(got, want, what)
        timing = model.timing
        seen["cycles with a timing"] += timing != (0.0, False)
        for one, answer in zip(model.held, got.joints):
            if not stopping and one.joint.mode != "off" and not modes.stands(one.joint) and answer.finished and one.trajectory.duration > 0:
                expect(one.time >= timing[0], f"{what}: a joint arrives after {one.time} s, before the minimum of {timing[0]}")
        if stopping:
            for i, (bound, within, one) in enumerate(zip(*braking, got.joints)):
                expect(not within or (abs(one.state.v) <= bound[0] and abs(one.state.a) <= bound[1]),
                       f"{what}: joint {i} leaves its limits in a stop, at {one.state}")
                expect(on_way(one, model.held[i]) or abs(Fraction(one.state.a)) <= Fraction(bound[1]) * (1 + Fraction(2, 10**12)), f"{what}: joint {i} stops with {one.state}, past {bound}")
                expect(not one.finished or (one.state.v, one.state.a) == (0.0, 0.0), f"{what}: joint {i} stops at {one.state}")
        else:
            moving = any(model.left(one) >= 0 for one in model.held)
            bounds(asked, got, moving, model.held, what)
            seen["ways back"] += any(new.new_calculation and one.trajectory.recovery > 0 for new, one in zip(got.joints, model.held))
            seen["ways back of a group"] += moved_group(asked, got) and any(
                one.trajectory.recovery > 0 for one, joint in zip(model.held, asked) if modes.grouped(joint))
            kept = sum(any(one.trajectory is other for other in old) for one in model.held)
            seen["group planned in motion"] += moved_group(asked, got)
            seen["group planned without a limit"] += unlimited_group(asked, got)
            seen["kept beside a new plan"] += got.new_calculation and kept > 0
        seen["cycles"] += 1
        seen["finished"] += got.finished
        joints = [joint._replace(current=tuple(one.state)) for joint, one in zip(asked, got.joints)]


# ---- Cases by hand

LIMITS = dict(v_max=1.0, a_max=4.0, j_max=30.0)
PAIR = [Joint((0.0, 0.0, 0.0), (0.8, 0.0, 0.0), **LIMITS), Joint((0.0, 0.0, 0.0), (-0.3, 0.0, 0.0), **LIMITS)]


def back(joints, output):
    return [joint._replace(current=tuple(one.state)) for joint, one in zip(joints, output.joints)]


def chased():
    """A joint whose target changes in every cycle does not keep the others from arriving, on time and on their targets."""
    cycle = 2.0 ** -10
    controller = motion.JointController(cycle)
    joints = [*PAIR, Joint((0.0, 0.0, 0.0), mode="independent", **LIMITS)]
    end = max(trajectory.duration for trajectory in motion.plan_joints(PAIR))
    for k in range(1, 4000):
        joints[2] = joints[2]._replace(target=(k / 4096, 0.0, 0.0))
        output = controller.update(joints)
        joints = back(joints, output)
        expect(output.joints[0].finished == (k * cycle >= end), f"the group is not on time in cycle {k}")
        if output.joints[0].finished:
            break
    expect([joint.current for joint in joints[:2]] == [(0.8, 0.0, 0.0), (-0.3, 0.0, 0.0)], "the group misses its target")


def late_speed():
    """A new, longer motion of one joint makes another pass its speed limit: the error names that one, though it did not change."""
    controller = motion.JointController(2.0 ** -6)
    joints = [Joint((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 1.0, mode="independent"),
              Joint((0.0, 0.0, 0.0), (0.5, 0.0, 0.5), 1.0, 1.0, 1.0, mode="independent")]
    joints = back(joints, controller.update(joints))
    before = memory(controller)
    found = modes.attempt(lambda: controller.update([joints[0]._replace(target=(20.0, 0.0, 0.0)), joints[1]]))
    same_error(found, modes.Refusal("SpeedLimit", 1), "a longer motion beside a joint that ends with an acceleration")
    expect(memory(controller) == before, "a refused target changes the memory")
    expect(not controller.update(joints).new_calculation, "the old motions are lost")


def grouped_stop():
    """A group in motion gets a new target and still arrives together, and it can be stopped, joints that are off too."""
    controller = motion.JointController(2.0 ** -10)
    joints = [*PAIR, Joint((0.0, 0.5, 0.0), mode="off")]
    for _ in range(300):
        joints = back(joints, controller.update(joints))
    changed = [joints[0]._replace(target=(0.1, 0.0, 0.0)), *joints[1:]]
    want = [one.sample(2.0 ** -10) for one in motion.plan_joints(changed)]
    output = controller.update(changed)
    expect([exact(one.state) for one in output.joints] == list(map(exact, want)), "a new target for a group in motion is not planned")
    expect([one.new_calculation for one in output.joints] == [True, True, False], "a new target for a group plans not just the group")
    for _ in range(100):
        output = controller.update(back(changed, output))
        expect(not output.new_calculation, "a group on its way to a new target is planned again")
    expect(output.joints[0].state.v != 0, "the group has arrived before the stop")
    controller.stop([(1.0, 4.0, 30.0)] * 3)
    for _ in range(3000):
        output = controller.update(None)
        if output.finished:
            break
    expect(output.finished and all(tuple(one.state[1:]) == (0.0, 0.0) for one in output.joints), "not every joint stops")
    controller.release()
    after = controller.update(back(changed, output))
    expect(after.new_calculation and all(one.new_calculation for one in after.joints), "a release does not plan every joint again")


def released_in_motion():
    """The first update after a release before the joints are at rest plans every joint from there, a group too."""
    for mode in ("time", "line", "independent"):
        controller = motion.JointController(2.0 ** -10)
        joints = [joint._replace(mode=mode) for joint in PAIR]
        for _ in range(300):
            joints = back(joints, controller.update(joints))
        controller.stop([(1.0, 4.0, 30.0)] * 2)
        joints = back(joints, controller.update(None))
        expect(all(joint.current[1] != 0 for joint in joints), "the stop ends in one cycle")
        controller.release()
        before = memory(controller)
        plan = modes.attempt(lambda: motion.plan_joints(joints))
        found = modes.attempt(lambda: controller.update(joints))
        if mode == "line":  # each joint braked by itself, so no straight line leads on from there
            expect(plan == "NoLine", f"a line from two joints that left it: {plan}")
            same_error(found, plan, "a line released in motion")
            expect(memory(controller) == before, "a refused release changes the memory")
        else:
            want = [one.sample(2.0 ** -10) for one in plan]
            expect(found.new_calculation and [exact(one.state) for one in found.joints] == list(map(exact, want)), "a release does not plan")
        controller.stop([(1.0, 4.0, 30.0)] * 2)  # and it can be stopped again
        expect(all(one.time == 2.0 ** -10 for one in controller.update(None).joints), "no new stop after a release")


def fixed_answers():
    """What a timing does, against numbers worked out by hand."""
    # With 0.001 s about half of all products k * 0.001 lie below the duration of k cycles. The motion is at its end in cycle k all the same.
    for n in (1190, 1191, 1192, 1200, 1201, 1300, 1433):
        for mode in ("time", "independent", "time_if_necessary", "all_if_moving"):
            controller, joints = motion.JointController(0.001), [joint._replace(mode=mode) for joint in PAIR]
            for k in range(1, n + 3):
                output = controller.update(joints, min_duration=(n - 0.5) * 0.001, whole_cycles=True)
                joints = back(joints, output)
                expect(output.new_calculation == (k == 1), f"a minimum is planned again in cycle {k}")
                expect(output.finished == (k >= n), f"mode {mode}: {n} cycles, finished is {output.finished} in cycle {k}")
                expect(k < n or [joint.current for joint in joints] == [joint.target for joint in joints], f"not at the target in cycle {k}")
    # Another minimum counts from the cycle in which it is new.
    controller, joints, cycle = motion.JointController(2.0 ** -8), PAIR, 2.0 ** -8
    for k in range(100):
        joints = back(joints, controller.update(joints, min_duration=2.0))
    for k in range(1, 700):
        output = controller.update(joints, min_duration=1.5)
        joints = back(joints, output)
        expect(output.new_calculation == (k == 1), "another minimum is not planned once")
        expect(output.finished == (k * cycle >= 1.5), f"another minimum: finished is {output.finished} after {k * cycle} s")
        if output.finished:
            break
    # A joint that stands has arrived, whatever the minimum.
    there = [Joint((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), mode=mode, **LIMITS) for mode in ("independent", "time")]
    expect(motion.JointController(0.01).update(there, min_duration=5.0).finished, "a joint at its target waits for a minimum")


def one_moves():
    """The two meanings of "together only when it is needed", for two joints at rest at their targets and one that arrives moving."""
    joints = [*PAIR, Joint((0.0, 0.0, 0.0), (1.5, 0.4, 0.0), **LIMITS)]
    own = [one.duration for one in motion.plan_joints([joint._replace(mode="independent") for joint in joints])]
    expect(len(set(own)) == 3, "the joints of the example take equally long by themselves")
    for mode, same in (("all_if_moving", 1), ("moving_together", 3), ("time_if_necessary", 3), ("time", 1)):
        got = [one.duration for one in motion.plan_joints([joint._replace(mode=mode) for joint in joints])]
        expect(len(set(got)) == same and max(got) >= max(own), f"{mode}: the joints take {got}")
        controller, now = motion.JointController(2.0 ** -8), [joint._replace(mode=mode) for joint in joints]
        ends = [None] * 3
        for k in range(1, 1500):
            output = controller.update(now)
            now = back(now, output)
            ends = [k if end is None and one.finished else end for end, one in zip(ends, output.joints)]
        expect(ends == [math.ceil(end * 2 ** 8) for end in got], f"{mode}: the loop arrives in the cycles {ends}")
    rest = [joint._replace(mode="all_if_moving") for joint in PAIR]
    got = [one.duration for one in motion.plan_joints(rest)]
    expect(got == own[:2], f"all at rest at their targets take {got}, not {own[:2]}")
    # A target that begins to move changes the choice, so the others are planned again to arrive with it.
    controller = motion.JointController(2.0 ** -8)
    for _ in range(20):
        output = controller.update(rest)
        rest = back(rest, output)
    changed = [rest[0], rest[1]._replace(target=(-0.6, -0.2, 0.0))]
    output = controller.update(changed)
    expect([one.new_calculation for one in output.joints] == [True, True], "a target that begins to move plans not every joint")


def long_ago():
    """After very many cycles, which the memory is set to, a change of the cycle time takes no joint's time back and gives it no new cycles."""
    there = [Joint((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), mode=mode, **LIMITS) for mode in ("independent", "time")]

    def after(cycle, *counts):
        controller = motion.JointController(cycle)
        controller.update(there)
        for place, count in zip(controller._places, counts):
            place.now.count = count
        return controller

    controller = after(999.9, 17181587, 3)
    first = [one.time for one in controller.update(there).joints]
    controller.set_cycle(1e-6)
    second = [one.time for one in controller.update(there).joints]
    for count, one, two in zip((17181588, 4), first, second):
        time = count * Fraction(999.9)
        expect(one == float(time) and two == float(time + Fraction(1e-6)) and one <= two, f"the time goes from {one} to {two}")
    controller = after(1.0, 5, LAST)
    controller.set_cycle(0.5)
    before = memory(controller)
    expect(modes.attempt(lambda: controller.update(there)) == "InvalidInput" and memory(controller) == before, "a change of the cycle time gives new cycles")
    controller = after(1000.0, 5, 2 ** 56 // 1000 + 1)
    before = memory(controller)
    expect(modes.attempt(lambda: controller.set_cycle(1.0)) == "InvalidInput" and memory(controller) == before, "a cycle time is changed after 2^56 s")


def words_of_c():
    """The C function refuses settings that ask for no timing, and leaves everything as it was. A stop does not read them."""
    controller = motion.JointController(0.01)
    controller.update(PAIR)
    out, flags = (motion.joints_controller._Output * 2)(), motion.joints_controller._Flags()
    request = motion._requests(PAIR)

    def call(least, cycle):
        return motion.joints_controller._named("motion_joints_controller_update", ctypes.byref(controller._raw), controller._places, 2, request, 2,
                                               ctypes.byref(motion._Settings(least, cycle)), out, 2, ctypes.byref(flags))
    before = memory(controller)
    for least, cycle in ((-1.0, 0.0), (math.nan, 0.0), (math.inf, 0.01), (0.0, 0.02), (0.0, math.nan), (0.0, -0.01), (1.0, 5e-324)):
        same_error(modes.attempt(lambda: call(least, cycle)), modes.Refusal("InvalidInput"), f"settings {least} and {cycle}")
        expect(memory(controller) == before, "a refused setting changes the memory")
    same_error(modes.attempt(lambda: call(7001.0, 0.0)), modes.Refusal("TrajectoryDuration"), "a minimum over 7000 s")
    for least, cycle in ((-0.0, -0.0), (0.5, 0.01), (0.0, 0.01)):
        expect(modes.attempt(lambda: call(least, cycle)) is None, f"settings {least} and {cycle} are refused")
    controller.stop([(1.0, 4.0, 30.0)] * 2)
    expect(modes.attempt(lambda: call(math.nan, -3.0)) is None, "a stop reads the settings")


def follows_group():
    """A group whose first joint gets a new target every 50 cycles arrives together once the changes end, at the time of its last plan."""
    cycle = 2.0 ** -10
    controller, joints = motion.JointController(cycle), PAIR
    for n in range(8):
        joints = [joints[0]._replace(target=(0.8 - 0.1 * n, 0.0, 0.0)), joints[1]]
        end = [one.duration for one in motion.plan_joints(joints)]
        # From rest to rest a joint may take a share of 2^-40 more or less; in motion all take one time, to the bit.
        expect(max(end) - min(end) <= (0 if n else max(end) / 2 ** 39), f"a group has the durations {end}")
        for k in range(1, 51):
            output = controller.update(joints)
            expect(output.new_calculation == (k == 1), "a new target is not planned once")
            joints = back(joints, output)
    while not output.finished:
        k += 1
        output = controller.update(joints)
        joints = back(joints, output)
        expect(all(one.finished == (k * cycle >= max(end)) for one in output.joints), f"the group is not on time in cycle {k}")
    expect([joint.current for joint in joints] == [joint.target for joint in joints], "the group misses its target")


def many_joints():
    """43 joints, of which every second one is in a group, beside the model: moves, an error of the last one, a kept and a new motion and a stop."""
    last = 42
    cycle = 2.0 ** -7
    controller, model = motion.JointController(cycle), Model(cycle)
    joints = [PAIR[i % 2]._replace(target=(0.5 + 0.01 * i, 0.0, 0.0), mode="time" if i % 2 else "independent") for i in range(last + 1)]

    def step(given, what):
        want, got = model.update(given), modes.attempt(lambda: controller.update(given))
        if isinstance(want, str):
            return same_error(got, want, what)
        return same_answer(got, want, what) or back(given, got)
    for k in range(20):
        joints = step(joints, f"43 joints, cycle {k + 1}")
    before = memory(controller)
    wrong = [*joints[:last], joints[last]._replace(a_max=-1.0)]
    same_error(modes.attempt(lambda: controller.update(wrong)), modes.Refusal("InvalidInput", last), "43 joints with a wrong one")
    step(wrong, "43 joints with a wrong one")
    expect(memory(controller) == before, "an error of the last joint changes the memory")
    joints[0] = joints[0]._replace(target=(0.1, 0.0, 0.0))
    joints = step(joints, "43 joints, one with a new target")
    expect([held.count for held in model.held] == [1] + [21] * last, "not every other joint keeps its motion")
    joints[last - 1] = joints[last - 1]._replace(target=(0.1, 0.0, 0.0))  # the group is in motion, and all of it is planned again
    joints = step(joints, "43 joints, the group with a new target")
    expect([held.count for held in model.held] == [2] + [1, 22] * (last // 2), "not all of the group is planned again, or others are")
    limits = [(1.0, 4.0, 30.0)] * last
    same_error(modes.attempt(lambda: controller.stop(limits + [(-1.0, 4.0, 30.0)])), modes.Refusal("InvalidInput", last), "a stop with 43 joints")
    expect(model.stop(limits + [(1.0, 4.0, 30.0)]) is None, "the model refuses the stop")
    controller.stop(limits + [(1.0, 4.0, 30.0)])
    for k in range(200):
        joints = step(joints, f"a stop of 43 joints, cycle {k + 1}")
    expect(all(tuple(joint.current[1:]) == (0.0, 0.0) for joint in joints), "not every one of 43 joints stops")


def refusals():
    for cycle in (0.0, -1.0, 9e-7, 1000.0001, math.nan, math.inf):
        expect(modes.attempt(lambda: motion.JointController(cycle)) == "InvalidInput", f"a cycle time of {cycle} is accepted")
    controller = motion.JointController(0.01)
    before = memory(controller)
    same_error(modes.attempt(lambda: controller.stop([(1.0, 1.0, 1.0)])), modes.Refusal("InvalidInput"), "a stop before the first state")
    try:
        controller.stop([(1.0, 1.0, 1.0)])
    except motion.InvalidInput as error:
        expect("no state was commanded yet" in str(error), f"a stop before the first state is refused for: {error}")
    expect(memory(controller) == before, "a refused stop changes the memory")
    # The count of one joint ends at 2^53, long before it could wrap.
    joints = back(PAIR, controller.update(PAIR))
    controller._places[1].now.count = LAST - 1
    joints = back(joints, controller.update(joints))
    before = memory(controller)
    same_error(modes.attempt(lambda: controller.update(joints)), modes.Refusal("InvalidInput", 1), "2^53 + 1 cycles")
    expect(memory(controller) == before, "a refused cycle changes the memory")
    # Many joints, then fewer in the same controller, and again as many.
    many = [PAIR[i % 2]._replace(target=(0.01 * i, 0.0, 0.0), mode="independent") for i in range(300)]
    controller = motion.JointController(0.01)
    for count in (300, 5, 300):
        output = controller.update(many[:count])
        expect(len(output.joints) == count and all(one.new_calculation for one in output.joints), f"{count} joints are not planned")
    # An error of the first update with more joints than before leaves the controller that there is.
    controller = motion.JointController(0.01)
    joints = back(PAIR, controller.update(PAIR))
    before = memory(controller)
    same_error(modes.attempt(lambda: controller.update([*joints, joints[0]._replace(a_max=-1.0)])), modes.Refusal("InvalidInput", 2), "a third joint")
    expect(memory(controller) == before, "a refused joint more changes the memory")
    expect(not controller.update(joints).new_calculation, "a refused joint more ends the motions")


def spare_word():
    """Seven joints that follow the motions of check_controller.py: at rest after the end, and refused with a word in the spare one of any joint."""
    for words, state in ((one_joint.SETTLED, (1.0, 0.0, 0.0)), (one_joint.HOLD, None)):
        for count in (2, 3, 4):
            joints = [Joint((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), mode="independent", **LIMITS)] * 7
            controller = motion.JointController(1.0)
            controller.update(joints)
            for place in controller._places:
                place.now.motion, place.now.count = one_joint.moved(words), count
            for place in controller._places:
                place.now.motion.spare = 1
                before = memory(controller)
                expect(isinstance(modes.attempt(lambda: controller.update(joints)), str), "a word set in motion.spare is accepted")
                expect(memory(controller) == before, "a refused cycle changes the memory")
                place.now.motion.spare = 0
            output = controller.update(joints)
            expect(output.finished and not output.new_calculation, f"{output} at {count + 1} s")
            for one in output.joints:
                expect(state is None or one == motion.Output(motion.State(*state), True, False, count + 1.0, 0.0), f"{one} at {count + 1} s")


def bits(rng, count):
    """Memory that no call wrote: every call answers or refuses, and an error changes nothing."""
    seen = Counter()
    controller = motion.JointController(0.01)
    joints = PAIR
    for _ in range(5):
        joints = back(joints, controller.update(joints))
    head, held = bytes(controller._raw), [bytes(place) for place in controller._places]
    for _ in range(count):
        whole = rng.random() < 0.3
        raw, places = controller._raw, controller._places
        for one, good in zip((raw, *places), (head, *held)):
            ctypes.memmove(ctypes.byref(one), rng.randbytes(len(good)) if whole else good, len(good))
        raw.mode, raw.size = rng.choice((0, 1, 1, 2, 2, 3, 4, 2 ** 40)), rng.choice((0, 1, 2, 2, 2, 5, 32, 33, 2 ** 64 - 1))
        raw.cycle = rng.choice((0.01, 0.01, 0.01, math.nan, 0.0, 1e300))
        shared = rng.random() < 0.5
        cells = [place.now for place in places]
        for cell in cells:
            if whole:
                cell.joint.mode, cell.joint.control = rng.randrange(5), rng.randrange(2)
                cell.motion.shared, cell.motion.spare = shared, 0
                for n in range(OWN) if shared else range(OWN, len(cell.motion.words)):  # the half that is not used
                    cell.motion.words[n] = 0
        raw.whole = rng.choice((0, 0, 1, 1, 2))
        raw.least = rng.choice((0.0, 0.0, 0.5, math.nan))
        for cell in cells if rng.random() < 0.5 else ():
            cell.passed_low, cell.passed_high = rng.getrandbits(64), rng.choice((0, 1, 2 ** 64 - 1))
        at = rng.choice(cells)
        rng.choice((lambda: None, lambda: setattr(at.joint, "mode", 5), lambda: setattr(at.joint, "control", 2),
                    lambda: setattr(at, "count", 2 ** 64 - 1), lambda: setattr(at.motion, "shared", 2),
                    lambda: setattr(at.motion, "spare", 1),
                    lambda: at.motion.words.__setitem__(rng.randrange(len(at.motion.words)), rng.getrandbits(64))))()
        before = memory(controller)
        call = rng.choice((lambda: controller.update(joints), lambda: controller.update(joints),
                           lambda: controller.stop([(1.0, 1.0, 1.0)] * rng.choice((1, 2, 2, 3))), controller.release))
        if isinstance(modes.attempt(call), str):
            seen["random memory refused"] += 1
            expect(memory(controller) == before, "an error changes the memory")
        else:
            seen["random memory answered"] += 1
    return seen


def main():
    seen = Counter()
    for call in (chased, late_speed, grouped_stop, released_in_motion, fixed_answers, long_ago, one_moves, words_of_c, follows_group, many_joints, spare_word, refusals):
        call()
    for n in range(SESSIONS):
        try:
            session(random.Random(n), motion.JointController, seen)
        except Failure as failure:
            print(f"session {n}: {failure}")
            return 1
    seen.update(bits(random.Random(7), 3000))
    print("joint loop:", ", ".join(f"{n} {name}" for name, n in sorted(seen.items())))
    needed = ("cycles", "finished", "stops", "refused stops", "releases", "releases in motion", "kept beside a new plan", "InvalidInput", "TrajectoryDuration",
              "SpeedLimit", "NoLine", "ways back", "ways back of a group", "stops from outside", "group planned in motion", "group planned without a limit",
              "random memory refused", "random memory answered", "cycle times", "cycle times in a stop", "new timing", "cycles with a timing")
    missing = [name for name in needed if not seen[name]]
    if missing or seen["undecided"] > SESSIONS // 20:
        print(f"too little ran: none of {missing}, {seen['undecided']} undecided")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
