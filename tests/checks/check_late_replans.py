"""Tests how rarely a rounded state on the way of a motion to a target in motion costs a detour, through the shared library.

    MOTION_LIBRARY=build/libmotion.so python tests/checks/check_late_replans.py

The rule is "a start next to a jump" in spec/motion.md. Each move is planned, sampled on the way
and planned again from there.

- One joint: the exact model of stress_library.py checks every answer. In rational arithmetic it finds the least times under the limits as given and
  under raised ones, and so whether a raise saved what it has to.
- The planner may have no answer although a motion exists, and nothing plans behind it. LIMITS says how often: at most one in 10000 for one joint and one
  in 1000 for seven.
- A detour is allowed, since no program finds every short motion. LIMITS says how many of the new plans may be longer than the rest of the motion
  before by more than 2^-10, for one joint and for seven, with a jerk limit and without.
- Targets at the end of the one ramp at a_max, or at j_max, and of the shortest motion of all to the target's speed and acceleration, moved by
  up to 3/4 of what the table allows next to the motion's own size. No answer may take longer than that motion by more than the tolerance on the time.
  Where only the rounding of the positions allows such an end, the short motion need not be the answer, and LIMITS says how often it may be missing.
  With them the targets of beside_ramps.txt, where the exact solvers took a
  detour, one ramp with its target up to 27 of 2^-52 short of its end, and two ramps next to which a motion that turns once ends at the target too.
- One speed limit in four is replaced by one just below 1e9: up to 999999999 the rule holds, and beyond that nothing may be raised.
- One joint in five has no speed limit, no acceleration limit or neither: an infinite limit stays, and the others are raised as ever.
- Targets beside the end of one ramp at j_max without a speed limit, alone and beside another joint: there is an answer, by the short way or by one that turns round.
- A group: it has to arrive when the first motion would have, up to 2^-10 of the rest, and to keep to the limits up to 1e-12 of them.
- The raise of a group: a joint that needs one, with another that moves from rest to rest and can take any longer time. So the common duration is the
  larger of the two least times, and the exact model says whether a raise was due. Both motions carry the same raise. In half of the
  groups a third joint starts too far past its speed limit to take part, which must change nothing for the other two.
- The states of a raised motion, rounded, for one joint and for a group: `plan` accepts them under the limits as given, whatever the raise.
- The targets of stress_direct.py, the ends of the motions at which the least time jumps, up to a rounding error: there too LIMITS says how many may
  need a detour.
- From rest and to rest nothing may be raised: there the answer has to repeat the limits as given.

It fails if the rule was never needed, since then it tested nothing.
"""
import math
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random"))
import check_joint_modes as modes
import common
import stress_direct
import stress_library as model
from check_joint_modes import motion

MOVES, GROUPS, JOBS = 3200, 600, 4
ON_THE_WAY = (.1, .3, .5, .7, .9)
ROOM = 1 + Q(1, 10**12)
DETOUR = 1 + 2.**-10
JERK = 16  # the word of the jerk limit in the motion of a joint of a group, or of the acceleration limit without one


def one_joint(rng, library, count):
    """Problems of one move, planned again on its way."""
    joint = modes.joint(rng, "move", "time")
    if rng.random() < .25:
        joint = joint._replace(v_max=rng.choice((999999998., model.ROOMY, model.ROOMY, 999999999.9998, model.TOP)))
    case = (joint.control, *joint.current, *joint.target, joint.v_max, joint.a_max, joint.j_max)
    code, raw, _ = library.plan(case)
    if code:
        return
    length = library.duration(raw)[1]
    for part in ON_THE_WAY:
        now = (case[0], *library.sample(raw, part*length)[1], *case[4:])
        yield from anew(rng, library, now, joint, count)
        if joint.j_max != math.inf and helps(now):
            yield from raise_of_a_group(rng, library, joint._replace(current=now[1:4]), count)


def anew(rng, library, now, joint, count):
    """Problems of one plan, and of the rounded states of its motion where that is under raised limits."""
    before = model.SEEN["raised"]
    try:
        model.check_case(library, now, rng)
    except ValueError as error:
        yield f"{error}: {now}"
    count["one joint"] += 1
    count["one joint, raised"] += model.SEEN["raised"] - before
    if model.SEEN["raised"] > before:
        count["one joint without a limit, raised"] += math.inf in (joint.v_max, joint.a_max)
        code, raw, _ = library.plan(now)
        yield from accepted(rng, library, now, lambda t: library.sample(raw, t)[1], library.duration(raw)[1], count, "one joint")


def due(rng, library, count):
    """Problems of one plan that needs a raise: its target is short of the end of a single ramp by more than the errors that the limits as given allow."""
    a, v0, vf = rng.uniform(.5, 5), rng.uniform(.1, 1), rng.uniform(1.1, 2)
    d = float((Q(vf)**2 - Q(v0)**2)/(2*Q(a))*(1 - Q(10**rng.uniform(-14, -12.8))))
    joint = motion.Joint((0., v0, 0.), (d, vf, 0.), rng.choice((3., math.inf, 999999998., model.ROOMY)), a, math.inf, control="position", mode="time")
    yield from anew(rng, library, ("position", *joint.current, *joint.target, joint.v_max, joint.a_max, joint.j_max), joint, count)


def due_in_a_group(rng, library, count):
    """The same with a second joint from rest to rest, which has a jerk limit or none. The states of the raised motion are starts under the limits as given."""
    a, v0, vf = rng.uniform(.5, 5), rng.uniform(.1, 1), rng.uniform(1.1, 2)
    d = float((Q(vf)**2 - Q(v0)**2)/(2*Q(a))*(1 - Q(10**rng.uniform(-14, -13))))
    late = motion.Joint((0., v0, 0.), (d, vf, 0.), 3., a, math.inf)
    joints = [late, motion.Joint((0., 0., 0.), (rng.uniform(1e-9, 1e-6), 0., 0.), 20., 20., rng.choice((300., math.inf)))]
    moves = modes.attempt(lambda: motion.plan_joints(joints))
    if isinstance(moves, str):
        yield f"{moves}: {joints}"
        return
    k, took = moves[0]._raw.words[JERK] - word(a), moves[0].duration
    count["groups at a lone ramp"] += 1
    count["groups at a lone ramp, raised"] += k > 0
    count["groups at a lone ramp, detour"] += took > 1.1*(vf - v0)/a
    if not 0 <= k <= model.CAP:
        yield f"a group is raised by {k}: {joints}"
    if k > 0:
        case = ("position", *late.current, *late.target, 3., a, math.inf)
        yield from accepted(rng, library, case, lambda t: tuple(moves[0].sample(t)), took, count, "a group")


def rates(rng, library, count):
    """Counts the detours on the way of usual moves to targets in motion, in position control."""
    for kind in "jerk limit", "no jerk limit":
        for size, moves in (1, 2500), (7, 150):
            for _ in range(moves):
                joints = [usual(rng, kind) for _ in range(size)]
                if size == 1:
                    alone(rng, library, joints[0], kind, count)
                else:
                    together(rng, joints, kind, count)


def usual(rng, kind):
    """A joint in position control with a target in motion and limits that are all finite, but for the jerk limit."""
    while True:
        joint = modes.joint(rng, "move", "time")
        if joint.control == "position" and any(joint.target[1:]) and math.inf not in (joint.v_max, joint.a_max) and (joint.j_max == math.inf) == (kind == "no jerk limit"):
            return joint


def alone(rng, library, joint, kind, count):
    case = ("position", *joint.current, *joint.target, joint.v_max, joint.a_max, joint.j_max)
    code, raw, _ = library.plan(case)
    if code:
        return
    length = library.duration(raw)[1]
    for _ in range(5):
        part = rng.random()
        now = (case[0], *library.sample(raw, part*length)[1], *case[4:])
        code, again, _ = library.plan(now)
        count[f"one joint, {kind}"] += 1
        count[f"one joint, {kind}, no answer"] += bool(code)
        count[f"one joint, {kind}, detour"] += bool(code) or late(library.duration(again)[1], (1 - part)*length)


def together(rng, joints, kind, count):
    first = modes.attempt(lambda: motion.plan_joints(joints))
    if isinstance(first, str):
        return
    length = max(m.duration for m in first)
    for _ in range(5):
        part = rng.random()
        again = modes.attempt(lambda: motion.plan_joints([j._replace(current=tuple(m.sample(part*length))) for j, m in zip(joints, first)]))
        count[f"seven joints, {kind}"] += 1
        count[f"seven joints, {kind}, no answer"] += isinstance(again, str)
        count[f"seven joints, {kind}, detour"] += isinstance(again, str) or late(max(m.duration for m in again), (1 - part)*length)


def late(last, rest):
    """Whether a new plan takes a detour."""
    return last > rest*DETOUR


def helps(case):
    """Whether limits raised as far as they may be save a detour, by the exact model."""
    most = model.raised(case, model.CAP)
    if not model.under_way(case) or not model.contained(most):
        return False
    quick = model.least(most)
    return quick is not None and quick != model.INF and model.least(case) > model.SAVED*quick*model.NEAR


def accepted(rng, library, case, sample, length, count, name):
    """Problems of the rounded states of a raised motion as starts for `plan` under the limits as given. The settled speed that a target asks for
    may be past the limit by far, near the end: then a hair is not what refuses them."""
    for _ in range(4):
        state = sample(rng.random()**3*length)
        count[f"states of a raised motion of {name}"] += 1
        if library.plan((case[0], *state, state[0] + 1, 0., 0., *case[7:]))[0] == 1 and excess(case, state) < Q(1, 10**9):
            yield f"a state of a raised motion is refused: {state} of {case}"


def excess(case, state):
    v, a = map(Q, state[1:])
    left = v if case[9] == math.inf else v + a*abs(a)/(2*Q(case[9]))
    share = lambda x, limit: 0 if limit == math.inf else abs(x)/Q(limit)
    return max(share(a, case[8]), max(share(v, case[7]), share(left, case[7])) if case[0] == "position" else 0) - 1


def past(x, limit):
    """Whether x is more than 1e-12 past the limit."""
    return limit < math.inf and abs(Q(x)) > ROOM*Q(limit)


def word(x):
    return model.struct.unpack("Q", model.struct.pack("d", x))[0]


def raise_of_a_group(rng, library, late, count):
    """Problems of the raise of a group of this joint, which needs one alone, and one that moves from rest to rest."""
    case = lambda joint: (joint.control, *joint.current, *joint.target, joint.v_max, joint.a_max, joint.j_max)
    rest = late._replace(current=(0., 0., 0.), target=(rng.uniform(1e-9, 1e-6), 0., 0.), control="position", v_max=20., j_max=float(rng.randint(100, 500)))
    joints = [late, rest]
    if model.limit(late.j_max*1.001) is False:
        return
    # 5e-13 past its limit, which `plan` accepts. It can take any longer time too, since it can stop on the way.
    far = motion.Joint((0., 1e-6*(1 + 5e-13), 0.), (1e-12, 0., 0.), 1e-6, 20.) if rng.random() < .5 else None
    moves = modes.attempt(lambda: motion.plan_joints(joints + [far]*(far is not None)))
    if isinstance(moves, str):
        yield f"{moves}: {joints}, {far}"
        return
    count["groups with a joint that takes no part"] += far is not None
    count["groups with a raise due"] += 1
    ks = {m._raw.words[JERK] - word(joint.j_max) for m, joint in zip(moves, joints)}
    took = Q(max(m.duration for m in moves))
    time = lambda k: max(model.least(model.raised(case(joint), k)) for joint in joints)
    if len(ks) > 1 or not 0 <= min(ks) <= model.CAP:
        yield f"the joints of a group are raised by {ks}: {joints}"
        return
    k, = ks
    count["groups with a raise due, raised"] += k > 0
    count["groups with a raise due, detour"] += took > model.SAVED*time(model.CAP)*model.NEAR
    if k and model.SAVED*took > time(0)*model.NEAR:
        yield f"a group is raised by {k} without need: {joints}"
    if k:
        yield from accepted(rng, library, case(late), lambda t: tuple(moves[0].sample(t)), float(took), count, "a group")


def at_an_end(rng, library, count):
    """From rest or to rest, with an acceleration at the other end: the words repeat the limits as given."""
    joint = modes.joint(rng, "move", "time")
    if joint.j_max == math.inf:
        return
    p, v, a = joint.current
    pf, vf, af = joint.target
    hard = rng.uniform(-1, 1)*min(joint.a_max, math.sqrt(joint.v_max*joint.j_max))*.7
    case = ((p, 0., 0., pf, vf, hard) if rng.random() < .5 else (p, v, hard, pf, 0., 0.))
    case = ("position", *case, joint.v_max, joint.a_max, joint.j_max)
    code, raw, _ = library.plan(case)
    if not code:
        count["from or to rest"] += 1
        if raw.words[6] != model.struct.unpack("Q", model.struct.pack("d", joint.j_max))[0]:
            yield f"raised from or to rest: {case}"


def group(rng, count):
    """Problems of a group, planned again on its way."""
    joints = [modes.joint(rng, "move", "time") for _ in range(3)]
    if not any(any(j.target[1:]) for j in joints):
        return
    first = modes.attempt(lambda: motion.plan_joints(joints))
    if isinstance(first, str):
        return
    length = max(m.duration for m in first)
    for part in ON_THE_WAY:
        now = [j._replace(current=tuple(m.sample(part*length))) for j, m in zip(joints, first)]
        again = modes.attempt(lambda: motion.plan_joints(now))
        count["groups"] += 1
        if isinstance(again, str):
            yield f"{again}: {now}"
            continue
        last = max(m.duration for m in again)
        for joint, m in zip(now, again):
            wrong = modes.jump_problems(joint, m, last, room=ROOM) if modes.leaps(joint) else modes.motion_problems(joint, m, last)
            count["joints of a group whose speed jumps"] += modes.leaps(joint)
            path = [m.sample(last*k/16) for k in range(1, 16)]
            if abs(joint.current[2]) <= joint.a_max and any(past(s.a, joint.a_max) for s in path):
                wrong.append("passes the acceleration limit by more than 1e-12")
            if joint.control == "position" and settled(joint) and any(past(s.v, joint.v_max) for s in path):
                wrong.append("passes the speed limit by more than 1e-12")
            if wrong:
                yield f"{wrong}: {joint} of {now}"


def settled(joint):
    v, a = Q(joint.current[1]), Q(joint.current[2])
    left = v if joint.j_max == math.inf else v + a*abs(a)/(2*Q(joint.j_max))
    return joint.v_max == math.inf or max(abs(v), abs(left)) <= Q(joint.v_max)


def jumps(seed, library, count):
    """Counts the detours to targets at which the least time jumps, for one joint."""
    for targets in (stress_direct.moves(seed, 300), stress_direct.moves(seed, 300, True), stress_direct.returns(seed, 800)):
        for place, (d, u, b, w, f, v, a, j), least in targets:
            case = "position", 0., u, b, d, w, f, v, a, j
            code, raw, _ = library.plan(case)
            place = {"lone ramp": "at a lone ramp", "near 0": "near displacement 0"}.get(place, "at another jump")
            count[place] += 1
            count[place + ", raised"] += not code and model.raise_of(case, raw) > 0
            count[place + ", detour"] += bool(code) or library.duration(raw)[1] > least*(1 + stress_direct.MORE)


MUST = Q(74, 100)  # up to 3/4 of the errors the short motion is the answer, and between that and the whole of them it may be. A little less, for the rounding here


def reach(own, limit, p, end):
    """How far off its target a motion may end by the table: `limit` at most, and `own` with the rounding of the positions."""
    return min(limit, own + min((abs(Q(p)) + abs(end))/2**49, abs(end - Q(p))/2**10))


def beside_with_jerk(rng, library, count, name, time, case, end):
    """A problem if the answer takes longer than the motion of this time to `end`, for a target beside it within half of what an answer may miss."""
    room = Q(49, 100)*common.may_miss(*case[1:4], float(end), *case[5:], time)[1]
    target = float(end + room*Q(rng.choice((1, -1, rng.uniform(-1, 1)))))
    if abs(Q(target) - end) <= room*Q(101, 100):
        yield from no_longer(library, count, name, time, (*case[:4], target, *case[5:]))


def beside(library, count, name, time, case, miss, own, limit):
    """A problem if the answer takes longer than the motion that ends so far off the target, within 3/4 of the errors of its own size. Where only the
    rounding of the positions allows that end, a longer answer is counted."""
    if miss <= MUST*min(own, limit):
        yield from no_longer(library, count, name, time, case)
    else:
        code, raw, _ = library.plan(case)
        count[name + ", by the positions"] += 1
        count[name + ", by the positions, detour"] += bool(code) or library.duration(raw)[1] > time*DETOUR


def beside_a_ramp(rng, library, count):
    """Problems of targets next to the end of the one ramp from the start's speed to the target's, without a jerk limit and with one."""
    v = rng.choice((10**rng.uniform(-2, 8), 999999998., model.ROOMY, 999999999.5, model.TOP))
    a, u, w = 10**rng.uniform(-1, 2), rng.uniform(-1, 1), rng.uniform(-1, 1)
    top = min(v, 10**rng.uniform(-2, 1))
    u, w, p = u*top, w*top, rng.choice((0., rng.uniform(-1, 1)))
    time = abs(Q(w) - Q(u))/Q(a)
    end, unit = Q(p) + (Q(u) + Q(w))/2*time, max(abs(Q(u)), abs(Q(w)))*time/2**53
    own, limit = 15*unit, 7*Q(v)*time/2**53  # of 16 and 8: the time is rounded, by up to one unit of the way
    far = MUST*rng.choice((min(own, limit), reach(own, limit, p, end)))
    target = float(end + far*Q(rng.uniform(-1, 1)))
    if Q(1, 1000) < time < 6000 and abs(Q(target) - end) <= far:
        yield from beside(library, count, "beside a ramp, no jerk limit", time, ("position", p, u, 0., target, w, 0., v, a, math.inf), abs(Q(target) - end), own, limit)
    a, j, b, f = max(a, 1.), 10**rng.uniform(-1, 2), rng.uniform(-1, 1), rng.uniform(-1, 1)
    time = abs(Q(f) - Q(b))/Q(j)
    w = float(Q(u) + (Q(b) + Q(f))/2*time)
    end = Q(p) + Q(u)*time + (2*Q(b) + Q(f))/6*time**2
    if time > Q(1, 1000) and top + 20 < v:
        yield from beside_with_jerk(rng, library, count, "beside a ramp, jerk limit", time, ("position", p, u, b, 0., w, f, v, a, j), end)


def beside_the_shortest(rng, library, count):
    """`beside_a_ramp` for the end of the shortest motion of all to a speed and an acceleration, with a jerk limit: that of velocity control."""
    a, j, v = max(1., 10**rng.uniform(-1, 2)), 10**rng.uniform(-1, 3), rng.choice((10**rng.uniform(2, 8), 999999998., 999999999.5))
    s, p = 10**rng.uniform(-3, 1), rng.choice((0., rng.uniform(-1, 1)))
    u, b, f = rng.uniform(-1, 1)*s, rng.uniform(-1, 1)*a*10**rng.uniform(-3, 0), rng.uniform(-1, 1)*a*10**rng.uniform(-3, 0)
    w = u + rng.choice((rng.uniform(-1, 1)*s, rng.uniform(-1, 1)*s/1000, (b + f)/2*abs(f - b)/j*rng.uniform(.5, 1.5)))
    code, raw, _ = library.plan(("velocity", p, u, b, 0., w, f, v, a, j))
    if code:
        return
    time = Q(library.duration(raw)[1])
    x, speed, rate, jerk = Q(p), Q(u), Q(b), Q(j)*(-1 if raw.flip else 1)
    fastest = abs(speed)
    rise, hold, fall = (Q(model.struct.unpack("d", model.struct.pack("Q", n))[0]) for n in raw.words[8:11])
    for change, t in ((jerk, rise), (0, hold), (-jerk, fall)):
        x += speed*t + rate*t*t/2 + change*t**3/6
        speed += rate*t + change*t*t/2
        rate += change*t
        fastest = max(fastest, abs(speed))
    # Such a motion may miss the speed by a share of `a`, which can be more than counts here.
    if abs(speed - Q(w)) > common.may_miss(p, u, b, float(x), w, f, v, a, j, time)[0]/100:
        return
    # The speed can pass both ends by b^2/2j or f^2/2j between the phases.
    if Q(1, 1000) < time < 5000 and fastest + Q(max(abs(b), abs(f)))**2/Q(j) < v:
        yield from beside_with_jerk(rng, library, count, "beside the shortest motion", time, ("position", p, u, b, 0., w, f, v, a, j), x)


def known(library, count):
    """The same for the targets where the exact solvers took a detour."""
    for line in (Path(__file__).parent / "beside_ramps.txt").read_text().splitlines():
        case = ("position", *map(float.fromhex, line.split()))
        yield from no_longer(library, count, "a detour of the exact solvers", abs(Q(case[6]) - Q(case[3]))/Q(case[9]), case)
    for side in (1, -1):
        for time, *state in ((1., 1e-70, -1., -0.6666666666666666, -1.5 + 2.**-52, -2.), (2.**-7, 0., -1., -3.059705098470052e-05, -0.007843017578124998, -1.0078125)):
            case = ("position", 0., *(-side*x for x in state), 10., 10., 1.)
            yield from no_longer(library, count, "a ramp beside a longer turn", Q(time), case)
    for n in range(28):
        for side in (1, -1):
            for v in (4., model.ROOMY, 999999999.5):
                case = ("position", 0., side*1., 0., side*(1.5 - n*2.**-52), side*2., 0., v, 1., math.inf)
                yield from beside(library, count, "short of a ramp's end", Q(1), case, Q(n, 2**52), Q(1, 2**48), Q(v)/2**50)


def no_longer(library, count, name, time, case):
    """A problem if the answer takes longer than this motion, but for the errors of the table."""
    code, raw, _ = library.plan(case)
    count[name] += 1
    count[name + ", v_max above 999999999"] += case[7] > model.ROOMY
    if code or model.at_least(Q(library.duration(raw)[1])) > time:
        yield f"{name}: longer than the motion of {float(time)} s: {case}"


NEEDED = ("a detour of the exact solvers", "short of a ramp's end", "beside the shortest motion", "beside a ramp, no jerk limit, v_max above 999999999", "beside a ramp, jerk limit, v_max above 999999999", "one joint, raised", "one joint without a limit, raised", "groups at a lone ramp, raised",
          "states of a raised motion of one joint", "states of a raised motion of a group")

# The largest share of each that may take a detour, about twice what other seeds gave, or get no answer.
LIMITS = {"one joint, jerk limit, detour": .0025, "one joint, no jerk limit, detour": .003,
          "seven joints, jerk limit, detour": .007, "seven joints, no jerk limit, detour": .015,
          "beside a ramp, no jerk limit, by the positions, detour": .3,
          "one joint, jerk limit, no answer": .0001, "one joint, no jerk limit, no answer": .0001,
          "seven joints, jerk limit, no answer": .001, "seven joints, no jerk limit, no answer": .001,
          "a ramp without a speed limit, alone, no answer": 0, "a ramp without a speed limit, in a group, no answer": 0,
          "at a lone ramp, detour": .01, "near displacement 0, detour": .01, "at another jump, detour": .001, "groups with a raise due, detour": .01, "groups at a lone ramp, detour": .01}


def without_a_speed_limit(rng, count):
    """A target beside the end of one ramp at j_max, off by up to 8 times what the end may miss."""
    p, v, a, w = (rng.uniform(-x, x) for x in (3, 3, 1, 1))
    j, most = 10**rng.uniform(-1, 2), rng.choice((3.0, math.inf))
    t, jerk = abs(Q(w) - Q(a))/Q(j), Q(j) if w > a else -Q(j)
    far, off = p + v*t + Q(a)*t*t/2 + jerk*t**3/6, 2.0**-40*rng.uniform(-1, 1)*rng.choice((.5, 2, 8))
    target = (float(far + Q(off)*t), float(Q(v) + Q(a)*t + jerk*t*t/2 + Q(off*rng.uniform(-1, 1))), w)
    joint = motion.Joint((p, v, a), target, math.inf, most, j)
    for name, joints in (("alone", [joint]), ("in a group", [joint, motion.Joint((0, 0, 0), (rng.uniform(0, 1), 0, 0), 1, 1, 10)])):
        count[f"a ramp without a speed limit, {name}"] += 1
        try:
            motion.plan_joints(joints)
        except motion.Error:
            count[f"a ramp without a speed limit, {name}, no answer"] += 1


def part(seed):
    rng, library, count, problems = random.Random(seed), model.Library(os.environ["MOTION_LIBRARY"]), Counter(), []
    for _ in range(MOVES//JOBS):
        problems += one_joint(rng, library, count)
        problems += at_an_end(rng, library, count)
    for _ in range(60):
        problems += due(rng, library, count)
        problems += due_in_a_group(rng, library, count)
    for _ in range(4000):
        problems += beside_a_ramp(rng, library, count)
        problems += beside_the_shortest(rng, library, count)
    for _ in range(600):
        without_a_speed_limit(rng, count)
    jumps(seed, library, count)
    rates(rng, library, count)
    for _ in range(GROUPS//JOBS):
        problems += group(rng, count)
    return count, problems


def main():
    with Pool(JOBS) as pool:
        parts = pool.map(part, range(JOBS))
    count, problems = sum((c for c, _ in parts), Counter()), [p for _, ps in parts for p in ps]
    problems += known(model.Library(os.environ["MOTION_LIBRARY"]), count)
    print("late replans:", ", ".join(f"{n} {name}" for name, n in sorted(count.items())), f"{len(problems)} failures")
    for name, most in LIMITS.items():
        of = count[name.rpartition(", ")[0]]
        print(f"{name}: {count[name]} of {of}, at most {most:.2%}")
        if not of or count[name] > most*of:
            problems.append(f"too many: {name}")
    print("\n".join(problems[:10]))
    sys.exit(bool(problems) or min(count[name] for name in NEEDED) < 10)


if __name__ == "__main__":
    main()
