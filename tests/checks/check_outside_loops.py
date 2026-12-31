"""Starts outside the limits in both control loops with a timing (spec/motion.md, chapters 4 and 6), and next to infinite
and zero limits and to a raise, in exact fractions through python/motion.

    python3 tests/checks/check_outside_loops.py [N] [SEED]

The library is loaded from MOTION_LIBRARY. For N sessions of each loop, with a minimum duration, whole cycles or both:
  - the way back is the one of `plan`, bit for bit, so a timing makes it no longer;
  - the whole lasts at least the minimum from the first cycle of the request on, and no shorter duration, or fewer cycles, is possible;
  - every state and jerk is that of the held words at the exact time, with cycle times such as 1/30 s and one that changes on the way;
  - with whole cycles the joint has finished in cycle n and not before, with its way back;
  - a limit lowered below the speed on the way is planned as a new request, and its timing counts from there.
"""
import math
import random
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

import check_queries as one
from check_group_queries import jerk_at, toward_zero
from check_joint_modes import Refusal, attempt, group_problems, grouped, named_problems, seam, shorter, stands, strays, sure, way_back
from check_loop_jerk import held_legs
from check_outside import cases, least as least_back
from common import require

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402
from motion import Joint  # noqa: E402

INF = math.inf
CYCLES = 0.001, 0.004, 0.01, 0.1 / 3, 1 / 8, 1 / 64


def same(x, y, *what):
    require(one.word(x) == one.word(y), f"{x!r}, not {y!r}: {what}")


def rounded_up(x):
    y = float(x)
    return y if Q(y) >= x else math.nextafter(y, INF)


def state_at(legs, joint, t):
    """The exact state at the time t, rounded toward zero. From the end on the joint goes on from its target."""
    end = legs[-1][1]
    if t >= end:
        (p, v, a), u = map(Q, joint.target), t - end
        p = p if joint.control == "position" else None
    else:
        start, _, (p, v, a, k) = next(leg for leg in legs if leg[0] <= t < leg[1])
        u, a, k = t - start, 2 * a, 6 * k
        return tuple(map(toward_zero, (p + v * u + a * u * u / 2 + k * u**3 / 6, v + a * u + k * u * u / 2, a + k * u)))
    return None if p is None else toward_zero(p + v * u + a * u * u / 2), toward_zero(v + a * u), toward_zero(a)


def pace_of(timing, cycle):
    pace = {"min_duration": timing["min_duration"]} if timing.get("min_duration") else {}
    return {**pace, "cycle": cycle} if timing.get("whole_cycles") else pace


def planned(joints, pace):
    """The motion of each joint with this pace, or an error: the group as `plan_joints` has it, and each other joint as a group of one."""
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    parts = ([group] if group else []) + [[i] for i in range(len(joints)) if i not in group]
    found = {}
    for part in parts:
        ask = [joints[i] if i in group or not pace else joints[i]._replace(mode="time") for i in part]
        alone = len(part) == 1 and stands(joints[part[0]])
        answer = attempt(lambda: motion.plan_joints(ask, **({} if alone else pace)))
        if isinstance(answer, str):
            return answer
        found.update(zip(part, answer))
        if pace and not alone:
            timed(ask, answer, pace)
    return [found[i] for i in range(len(joints))]


def timed(joints, answer, pace):
    """The whole keeps the pace, and no shorter one does."""
    ends = [held_legs(raw_of(trajectory))[-1][1] for trajectory in answer]
    last = {rounded_up(end) for end in ends}
    require(len(last) == 1 or any(not trajectory._raw.shared for trajectory in answer if hasattr(trajectory._raw, "shared")), f"ends {last}")
    for joint, trajectory in zip(joints, answer):
        if strays(joint):
            plan = motion.plan(joint.current, joint.target, joint.v_max, joint.a_max, joint.j_max, joint.control)
            require(way_back(trajectory._raw) == way_back(plan._raw), "another way back with a timing")
        if not isinstance(trajectory, motion.GroupTrajectory):
            require(strays(joint) and stands(seam(joint)[0]), "a joint without the pace")
            return
    last = last.pop()
    require(last >= pace.get("min_duration", 0), f"{last} s with {pace}")
    if "cycle" in pace:
        same(last, rounded_up(answer.cycles * Q(pace["cycle"])), "whole cycles", pace)
    require(not shorter(joints, pace, sure(joints, last), answer.cycles), f"less than {last} is possible with {pace}")


def raw_of(trajectory):
    """The words of a trajectory as a motion among several."""
    raw = trajectory._raw
    if isinstance(raw, motion._Move):
        return raw
    move = motion._Move()
    move.words[0] = raw.row | raw.flip << 32
    move.words[1:14] = list(raw.words)
    move.lead, move.down = raw.lead, raw.down
    move.way[:] = list(raw.way)
    return move


def cycle_of(joint, held, answer, time, whole, met):
    """One answer of a loop against the words that it holds, at the exact time."""
    legs = held_legs(held)
    end = legs[-1][1]
    below = Q(math.nextafter(rounded_up(end), 0.0)) if end else Q(0)
    if whole and held.shared and below < time <= end:
        met["moved to the end"] += time < end
        time = end
    require(answer.finished == (time >= end), f"finished is {answer.finished} at {float(time)!r}, and the end is {float(end)!r}")
    for x, y in zip(answer.state, state_at(legs, joint, time)):
        if y is not None:
            require(x == y, f"{answer.state} at {float(time)!r}, and exact {state_at(legs, joint, time)} of {joint}")
    same(answer.jerk, jerk_at(legs, time), "the jerk at", float(time))
    met["cycles"] += 1
    met["cycles on a way back"] += bool(held.lead) and time < sum(Q(one.number(word)) for word in held.way[4:])


def a_timing(rng, joints, cycle):
    """A minimum before the end of the way back, before the least time, or after it; whole cycles; or both."""
    spans = [(trajectory.recovery, trajectory.duration) for trajectory in map(lambda j: motion.plan(*j.current and (j.current, j.target, j.v_max,
             j.a_max, j.j_max, j.control)), joints)]
    back, end = max(x for x, _ in spans), max(y for _, y in spans)
    least = rng.choice((back * rng.random(), back + (end - back) * rng.random(), end * rng.uniform(1, 2.5), rng.randrange(1, 40) * cycle))
    return rng.choice(({"min_duration": least}, {"whole_cycles": True}, {"min_duration": least, "whole_cycles": True}))


def follow(rng, joints, met, several):
    """One session: the plan that is held is the one expected, and every cycle follows it to the end."""
    end = max(motion.plan(j.current, j.target, j.v_max, j.a_max, j.j_max, j.control).duration for j in joints)
    if end > 1000:
        return
    cycle = max(rng.choice(CYCLES), end / rng.uniform(15, 40))  # not end / 40, where the fewest cycles are a matter of rounding
    timing = a_timing(rng, joints, cycle)
    loop = motion.JointController(cycle) if several else motion.Controller(cycle)
    changes, lower = rng.random() < 0.3, rng.randrange(2, 30) if rng.random() < 0.3 else None
    time, count, held = None, 0, None
    first = cycle
    for step in range(400):
        if step == lower:
            i = rng.randrange(len(joints))
            speed = abs(joints[i].current[1])
            if joints[i].control == "position" and speed > 1e-3 and joints[i].mode != "line":
                joints[i] = joints[i]._replace(v_max=speed * rng.uniform(.4, .9), target=(joints[i].target[0], 0.0, 0.0))
                time = None
        new = time is None
        if new:
            # Joints that are unchanged keep their motions, so the expectation is for those that are planned: all, or one alone.
            if held and several and len(joints) > 1:
                return
            want, first, time, count = planned(joints, pace_of(timing, cycle)), cycle, Q(0), 0
        if several:
            out = attempt(lambda: loop.update(joints, **timing))
        else:
            out = attempt(lambda: loop.update(*joints[0][:5], control=joints[0].control, **timing))
        if isinstance(want, str) or isinstance(out, str):
            require(isinstance(out, str) and isinstance(want, str) and str(out) == str(want), f"{out}, not {want}: {joints}, {timing}")
            met[f"refused: {out}"] += 1
            return
        moves = [place.now.motion for place in loop._places[:len(joints)]] if several else [loop._raw.place[0].now.motion]
        answers = out.joints if several else [out]
        if new:
            for move, trajectory in zip(moves, want):
                require(bytes(move) == bytes(raw_of(trajectory)), f"the loop holds another motion than expected: {joints}, {timing}")
            held = [motion._Move.from_buffer_copy(move) for move in moves]
            met["planned"] += 1
            met["lowered on the way"] += step > 0 and any(move.lead for move in moves)
            met["with a way back"] += any(move.lead for move in moves)
            met["whole cycles"] += "whole_cycles" in timing
            met["a minimum in the way back"] += any(move.lead for move in moves) and 0 < timing.get("min_duration", 0) < max(
                sum(one.number(word) for word in move.way[4:]) for move in moves)
        require(out.new_calculation == new, "new_calculation")
        time, count = time + Q(cycle), count + 1
        for joint, move, answer in zip(joints, held, answers):
            cycle_of(joint, move, answer, time, "whole_cycles" in timing, met)
        joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, answers)]
        done = out.finished
        if done and "whole_cycles" in timing and first == cycle and all(move.shared for move in held):
            same(rounded_up(count * Q(cycle)), rounded_up(held_legs(held[0])[-1][1]) if len(held) == 1 else
                 rounded_up(max(held_legs(move)[-1][1] for move in held)), "the cycle in which it ends")
            met["ended in its cycle"] += 1
        if done:
            met["to the end"] += 1
            return
        if changes and rng.random() < 0.2:
            cycle = min(1e3, max(1e-6, cycle * rng.uniform(.5, 1.5)))  # the range that set_cycle takes
            loop.set_cycle(cycle)
            first = None
            met["cycle time changed"] += 1


def one_joint(rng, met, starts):
    control, start, target, v_max, a_max, j = rng.choice(starts)
    follow(rng, [Joint(start, target, v_max, a_max, j, mode="time", control=control)], met, False)


def several_joints(rng, met, starts):
    joints = []
    for i in range(rng.randint(1, 3)):
        control, start, target, v_max, a_max, j = rng.choice(starts)
        if i and rng.random() < 0.5:
            start = (start[0], 0.0, 0.0)
        joints.append(Joint(start, target, v_max, a_max, j, mode=rng.choice(("time", "time", "independent")), control=control))
    met["groups"] += sum(map(grouped, joints)) > 1
    follow(rng, joints, met, True)


def refused(name, call, joint=None):
    answer = attempt(call)
    require(answer == name and answer.joint == joint, f"{answer} of joint {getattr(answer, 'joint', None)}, not {name} of {joint}")


def open_limits(rng, met):
    """Without a limit, the main part is the plan of the state in which the way back ends. With a zero limit there is no way back."""
    for _ in range(1500):
        control = rng.choice(("position", "position", "velocity"))
        v, a, j = (10 ** rng.uniform(-1, 1) for _ in range(3))
        v, a = rng.choice(((INF, a), (v, INF)))
        j = rng.choice((INF, 10 * j))
        start = (rng.uniform(-2, 2), rng.uniform(-3, 3) * min(v, 3), 0.0 if j == INF else rng.uniform(-3, 3) * min(a, 3))
        target = (rng.uniform(-2, 2), rng.choice((0.0, rng.uniform(-.6, .6) * min(v, 1))), 0.0)
        ask = dict(target=target, v_max=v, a_max=a, j_max=j, control=control)
        reason = motion.check(start, **ask)
        if reason is None or reason.rule not in (17, 18, 19):
            continue
        plan = attempt(lambda: motion.plan(start, **ask))
        joint = Joint(start, mode="time", **ask)
        if isinstance(plan, str):
            met[f"no limit: {plan}"] += 1
            continue
        met["no speed limit" if v == INF else "no acceleration limit"] += 1
        legs = held_legs(raw_of(plan))
        back = sum(Q(one.number(word)) for word in plan._raw.way[4:])
        same(plan.recovery, rounded_up(back), "the way back")
        top = math.nextafter(1e9, 0)
        if v == INF or control == "velocity":  # only the acceleration gets back
            least = (abs(Q(start[2])) - Q(a)) / Q(j)
            require(abs(back - least) <= least / 2**50, f"{float(back)} s back, not {float(least)}")
        elif j == INF:
            least = (abs(Q(start[1])) - Q(v)) / Q(top)
            require(abs(back - least) <= least / 2**50, f"{float(back)} s back, not {float(least)}")
        else:  # the least under the smaller acceleration limit of a narrow speed range
            least, narrow = least_back((control, start, target, v, top, j))
            require(narrow and abs(back - Q(least)) <= 1e-9 * least + 1e-12, f"{float(back)} s back, not {least}")
            met["no acceleration limit, narrow"] += 1
        landed = tuple(one.number(word) for word in plan._raw.words[:3])
        require((v == INF or abs(landed[1]) <= v) and (a == INF or abs(landed[2]) <= a), f"lands past a limit: {landed}")
        main = motion.plan(landed, **ask)
        require(main.recovery == 0 and list(main._raw.words) == list(plan._raw.words), "the main part is not the plan of its start")
        for _ in range(4):
            t = rng.random() * plan.duration
            got, want = plan.sample(t), state_at(legs, joint, Q(t))
            require(all(x == y for x, y in zip(got, want)), f"{got}, not {want}")
        # Next to another joint, and with a timing, it has a motion too, that arrives when the group does and not before it could alone.
        partner = Joint((0, 0, 0), (1, 0, 0), 1, 2, 10, mode="time")
        for group, pace in (([partner, joint], {}), ([joint], {"min_duration": plan.duration + 1}), ([joint], {"cycle": 0.01})):
            both = attempt(lambda: motion.plan_joints(group, **pace))
            if isinstance(both, str):  # a motion could pass the number that stands for the limit: see check_joint_modes.py
                require(both == "LimitRange" and both.joint == len(group) - 1 or both == "TrajectoryDuration", f"{both} of joint {both.joint}: {group}")
                if both == "TrajectoryDuration":  # only where the exact search finds no common time
                    require(group_problems(group, pace) == [], f"{both}: {group} {pace}")
                met[f"no limit, in a group: {both}"] += 1
                continue
            require(way_back(both[-1]._raw) == way_back(plan._raw), "another way back in a group")
            require(both[-1].duration >= max(plan.duration * (1 - 1e-11) - 1e-12, pace.get("min_duration", 0)), "a group that is faster than its joint")
            require(len({x.duration for x in both}) == 1, "a group with two ends")
            met["no limit, in a group"] += 1
        apart = motion.plan_joints([partner, joint._replace(mode="independent")])
        require(bytes(raw_of(apart[1])) == bytes(raw_of(plan)), "an independent joint without a limit")
        out = motion.Controller(0.0625).update(start, **ask)
        require(all(x == y for x, y in zip(out.state, state_at(legs, joint, Q(1, 16))) if y is not None), "the loop without a limit")
    start, ask = (0, 1.5, 3), dict(target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
    for zero in ("v_max", "a_max", "j_max"):
        limits = {**ask, zero: 0}
        refused("NoMotion", lambda: motion.plan(start, **limits))
        refused("NoMotion", lambda: motion.Controller(.01).update(start, **limits))
        refused("NoMotion", lambda: motion.Controller(.01).update(start, min_duration=1, **limits))
        refused("NoMotion", lambda: motion.plan_joints([Joint(start, mode="time", **limits)]), 0)
    # A partner with a zero limit has one time to arrive, and the joint outside gets back and arrives then, or there is no motion. The stop does not read v_max.
    still, late = Joint((0, .5, 0), (2, .5, 0), 1, 0, 10, mode="time"), Joint(start, mode="time", **ask)
    for pace in ({}, {"min_duration": 3.5}, {"cycle": .25}):
        both = motion.plan_joints([late, still], **pace)
        require([x.duration for x in both] == [4, 4] and both[0].recovery > 0 and abs(both[0].sample(4).p - 1) < 1e-12, f"a partner with one time: {pace}")
    for pace in ({"min_duration": 4.5}, {"cycle": .3}):
        refused("TrajectoryDuration", lambda: motion.plan_joints([late, still], **pace))
    refused("TrajectoryDuration", lambda: motion.plan_joints([late._replace(target=(9, 0, 0)), still]))
    stops = {bytes(motion.stop(start, v_max=v, a_max=2, j_max=10)._raw) for v in (0, 1e-6, 1, INF)}
    require(len(stops) == 1, "the stop reads v_max")


def named(met):
    """Which joint an error names: the first whose way back fails, and only then the first with another error."""
    limits = dict(v_max=1, a_max=1, j_max=1, mode="time")
    slow = Joint((0, 1e8, 0), (1, 0, 0), **limits)  # a way back of more than 7000 s
    long = Joint((0, 2, 0), (1e5, 0, 0), **limits)  # a short one, and then more than 7000 s to the target
    far = Joint((0, 0, 2600), (2.862, 0, 0), 1e-6, 1e4, 1e6, mode="time")  # too far outside
    bad, fine = Joint((0, 0, 0), (1, 5, 0), **limits), Joint((0, 2, 0), (1, 0, 0), **limits)
    inside = Joint((0, 0, 0), (1, 0, 0), **limits)
    for joints, error, at in (([slow, slow], "TrajectoryDuration", 0), ([fine, slow, slow], "TrajectoryDuration", 1), ([bad, slow], "TrajectoryDuration", 1),
                              ([long, slow], "TrajectoryDuration", 1), ([long, fine, long], "TrajectoryDuration", 0), ([slow, far], "TrajectoryDuration", 0),
                              ([far, slow], "InvalidInput", 0), ([long, far], "InvalidInput", 1), ([fine, bad, long], "InvalidInput", 1),
                              ([bad, far], "InvalidInput", 1), ([long, inside, long], "TrajectoryDuration", 0), ([fine, bad, bad], "InvalidInput", 1)):
        refused(error, lambda: motion.plan_joints(joints), at)
        for i in (None, *range(len(joints))):  # the check of the other tests says the same, for each place
            require(bool(named_problems(joints, Refusal(error, i))) == (i != at), f"named_problems takes joint {i}, not {at}")
        met["errors with a joint"] += 1


def lines(rng, met, count=400):
    """A group on a line whose limits are lowered below its present speed or acceleration: the loop goes on along the line, within the lower limits
    from the end of the way back on, and holds what `plan_joints` answers from the state commanded last."""
    for _ in range(count):
        size, cycle = rng.randint(33, 50) if rng.random() < .03 else rng.randint(2, 6), rng.choice(CYCLES)
        ratios = [1.0] + [rng.choice((-1, 1)) * rng.uniform(.05, 4) for _ in range(size - 1)]
        jerky = rng.random() < .8
        far, tops = rng.uniform(2, 20), [rng.uniform(1, 3), rng.uniform(1, 9), rng.uniform(5, 99) if jerky else INF]
        starts = [rng.uniform(-5, 5) for _ in ratios]
        limits = [[abs(r) * top * rng.uniform(1, 2) for top in tops] for r in ratios]
        joints = [Joint((p, 0, 0), (p + r * far, 0, 0), *most, mode="line") for p, r, most in zip(starts, ratios, limits)]
        timing = rng.choice(({}, {}, {"min_duration": rng.uniform(0, 20)}, {"whole_cycles": True}))
        loop = motion.JointController(cycle)
        for _ in range(rng.randint(5, 200)):
            out = loop.update(joints, **timing)
            joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, out.joints)]
            if out.finished:
                break
        i, which = rng.randrange(size), rng.choice(("v_max", "a_max") if jerky else ("v_max",))
        now = abs(joints[i].current[1 if which == "v_max" else 2])
        if out.finished or now < 1e-3:
            continue
        joints[i] = joints[i]._replace(**{which: now * rng.uniform(.3, .95)})
        if abs(joints[i].target[0] - joints[i].current[0]) > 6000 * joints[i].v_max:  # near or past the longest motion that is planned
            continue
        group = motion.plan_joints(joints, **pace_of(timing, cycle))
        back, end = group[0].recovery, group[0].duration
        require(len({(x.recovery, x.duration) for x in group}) == 1, "a line with two times")
        if end > 1500 * cycle:
            continue
        met["lowered on a line"] += back > 0
        met["lowered on a line of more than 32"] += back > 0 and size > 32
        count, first = 0, joints
        while True:
            count += 1
            out = loop.update(joints, **timing)
            require(out.new_calculation == (count == 1), "new_calculation on a line")
            t = count * cycle
            for k, (joint, begun, answer, r) in enumerate(zip(joints, first, out.joints, ratios)):
                state, lead = answer.state, out.joints[0].state
                if not timing.get("whole_cycles"):
                    require(all(abs(x - y) <= 1e-11 * (1 + abs(y)) for x, y in zip(state, group[k].sample(min(t, 1e5)))), f"not the plan: joint {k} at {t}")
                if t > back:
                    require(abs(state.v) <= joint.v_max * (1 + 3e-12) and abs(state.a) <= joint.a_max * (1 + 3e-12), f"past a lowered limit: joint {k} at {t}: {state}")
                require(abs(state.p - begun.current[0] - r * (lead.p - first[0].current[0])) <= 1e-10 * (1 + abs(r)) * far, f"off the line: joint {k} at {t}")
                require(abs(state.v - r * lead.v) <= 1e-11 * abs(r) * tops[0] * 2, f"off the ratio: joint {k} at {t}")
            joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, out.joints)]
            if out.finished:
                break
            require(t < end + 2 * cycle, "a line that does not end")
        require(all(tuple(j.current) == tuple(j.target) for j in joints), "a line that misses its targets")
        met["on a line"] += 1


def turns(rng, met, count=240):
    """A request on a line that changes in the middle of the way back. Each joint has a rate of its own there, rounded, so where the acceleration, the speed
    or the way of the line passes 0, what is left of it is no ratio. Every cycle up to the end of the way back is tried, and the loop goes on from one. Some of
    the joints that follow have no jerk limit, so their accelerations contradict no ratio."""
    def on_ratios(joints, sampled, ratios, what):
        """The joints move at their ratios from here on. One that stands, with no jerk limit and exactly at its target, does not count."""
        lead = joints[0]
        for t, states in sampled:
            for joint, r, state in zip(joints, ratios, states):
                size = abs(lead.current[1]) + abs(states[0].v) + (abs(lead.current[2]) + abs(states[0].a or 0)) * t
                if not stands(joint):
                    require(abs(state.v - r * states[0].v) <= 1e-9 * abs(r) * size, f"off the ratio {r} at {t}, {what}: {state}, {states[0]}: {joints}")
                    gone = state.p - joint.current[0] - r * (states[0].p - lead.current[0])
                    require(abs(gone) <= 1e-9 * abs(r) * size * t + 1e-14 * (1 + abs(state.p) + abs(r * states[0].p)), f"off the line at {t}, {what}: {joints}")

    ends = (1, 2, 3, 5, .5, 1.5, .3, .7)
    for n in range(count):
        cycle, control = rng.choice((.001, .01, .0025, 1 / 128, 1 / 1024)), "velocity" if n % 2 else "position"
        a, j = rng.choice(ends) * rng.choice((1, 1, 1, 1, rng.uniform(1, 2))), rng.choice((4, 5, 8, 10, 20, 40))
        ratios = [1.0] + [rng.choice((-1, 1)) * rng.choice((.1, .3, .7, 1.7, 3, rng.uniform(.05, 4))) for _ in range(rng.randint(1, 4))]
        kind, v_max, a_max = rng.choice(("speed", "speed", "speed", "acceleration")), 1, 2 * a
        ramp = a / j  # the time in which the acceleration goes to 0
        v, far = 2.0, 90.0
        if kind == "acceleration" or control == "velocity":  # it passes its limit, and the speed passes 0 on a cycle
            v_max, a_max = 99, a / 2
            k = rng.randint(1, max(1, int(ramp / cycle) // 3)) * cycle
            v = -(a * k - j * k * k / 2) * rng.choice((1, 1, 1 + 10 ** rng.uniform(-14, -3)))  # or nearly on it
            if n % 3 == 0:  # and the way passes 0 there too
                far = v * k + a * k * k / 2 - j * k**3 / 6
        elif n % 3 < 2:  # the way passes 0 on a cycle
            k = rng.randint(1, 9) * cycle
            far = v * k + a * k * k / 2 - j * k**3 / 6
        base = rng.choice((0, 0, 1000)) if control == "position" else 0  # a way that is small beside its positions tells no ratio
        if base:
            far += rng.choice((0, 1)) * 10 ** rng.uniform(-13, -3)
        joints = [Joint((r * base, r * v, r * a), (r * base + r * far, 0, 0) if control == "position" else (0, 0, 0), abs(r) * v_max, abs(r) * a_max, abs(r) * j if k == 0 or rng.random() < .5 else INF, control, "line")
                  for k, r in enumerate(ratios)]
        first = attempt(lambda: motion.plan_joints(joints))
        require(not isinstance(first, str), f"{first}: {joints}")
        cycles = int(first[0].recovery / cycle) + 1
        require(first[0].recovery > 0, "no way back")
        turn, loop = rng.randint(1, min(cycles, 400)), motion.JointController(cycle)
        for k in range(1, min(cycles, 400) + 1):
            out = loop.update(joints)
            joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, out.joints)]
            i, shrink = rng.randrange(len(joints)), rng.uniform(.6, .99)
            changed = {"lower": [joint._replace(v_max=joint.v_max * (shrink if n == i else 1), a_max=joint.a_max * (shrink if n == i else 1)) for n, joint in enumerate(joints)],
                       "moved": [joint._replace(target=(joint.target[0] + r * 1.5, *joint.target[1:])) for joint, r in zip(joints, ratios)]}
            for what, asked in changed.items():
                group = attempt(lambda: motion.plan_joints(asked))
                require(not isinstance(group, str), f"{group} of joint {getattr(group, 'joint', None)}, {what} in cycle {k} of the way back: {asked}")
                moving = [x for joint, x in zip(asked, group) if not stands(joint)]
                require(len({(x.recovery, x.duration) for x in moving}) == 1, "a line with two times")
                on_ratios(asked, [(t, [x.sample(t) for x in group]) for t in (cycle, group[0].recovery, group[0].duration / 2)], ratios, f"{what} in cycle {k}")
                met["changed on the way back"] += 1
                met["changed beside a joint without a jerk limit"] += any(joint.j_max == INF for joint in asked)
            small = [abs(x) < 1e-12 for x in (joints[0].current[1], joints[0].current[2], joints[0].target[0] - joints[0].current[0])]
            for name, there in zip(("speed", "acceleration", "way"), small):
                met[f"changed where the {name} passes 0"] += there and (name != "way" or control == "position")
            if k == turn:
                out = loop.update(changed["lower"])
                group = motion.plan_joints(changed["lower"])
                same = [tuple(x.state) == tuple(y.sample(cycle)) for joint, x, y in zip(changed["lower"], out.joints, group) if not stands(joint)]
                # If the one that changed stands, the group is as it was and keeps its motion.
                require(stands(joints[i]) or out.new_calculation and all(same), f"the loop and the planner differ: {changed['lower']}")
                loop.update([joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, out.joints)])  # and back to the limits before
                break


def raised(rng, met, starts):
    """Targets that a sample on the way has, or that are up to a 2^-42th of the greatest way beside it, which is more than a joint may miss: the main part may need
    limits raised by a hair, and the way back never does."""
    for control, start, target, v_max, a_max, j in rng.sample(starts, 2400) * 4:
        if j == INF:
            continue
        ask = dict(v_max=v_max, a_max=a_max, j_max=j, control=control)
        first = attempt(lambda: motion.plan(start, target, **ask))
        if isinstance(first, str) or not first.recovery:
            continue
        at = (first.duration - first.recovery) * rng.uniform(.0, .3)
        aim = list(first.sample(first.recovery + at))
        most, moved = (a_max, 1) if control == "velocity" else (v_max, 0)
        if rng.random() < .5 and most < INF:
            aim[moved] += rng.uniform(-1, 1) * most * at / 2**42
        plan = attempt(lambda: motion.plan(start, aim, **ask))
        if isinstance(plan, str):
            require(plan in ("InvalidInput", "TrajectoryDuration"), plan)
            continue
        require(way_back(plan._raw) == way_back(first._raw), "the way back depends on the target")
        landed = tuple(one.number(word) for word in plan._raw.words[:3])
        require(abs(landed[2]) <= a_max and (control == "velocity" or abs(landed[1]) <= v_max), "the way back ends past the limits as given")
        require(list(motion.plan(landed, aim, **ask)._raw.words) == list(plan._raw.words), "the main part is not the plan of its start")
        rate = one.number(plan._raw.words[6])
        met["raised after a way back"] += plan._raw.row in (1, 3) and rate > j
        require(rate <= j * (1 + 1e-12) or plan._raw.row not in (1, 3), "raised too far")
        require(one.number(plan._raw.way[3]) == j, "the way back is raised")
        met["targets on the way"] += 1


def questions(met):
    """The questions about a motion refuse one with a way back, also in a group, and answer for the joint beside it."""
    start, ask = (0, 1.5, 3), dict(v_max=1, a_max=2, j_max=10)
    group = motion.plan_joints([Joint(start, (1, 0, 0), mode="time", **ask), Joint((0, 0, 0), (1, 0, 0), mode="time", **ask)])
    alone = motion.plan(start, (1, 0, 0), **ask)
    for trajectory in (alone, group[0]):
        for call in (trajectory.extrema, trajectory.phases, lambda: trajectory.first_time_at(.5), lambda: trajectory.first_time_at_speed(.5)):
            refused("InvalidInput", call)
            met["questions refused"] += 1
    require(abs(group[1].extrema().greatest - 1) < 1e-12 and group[1].phases() and group[1].first_time_at(1) is not None, "the joint beside it")
    span = motion.span(group)
    require(span.last == group[0].duration == group[1].duration, "the duration of the group")


def main(count, seed):
    rng, met = random.Random(seed), Counter()
    starts = [case for case in cases(3000, seed) if 0.02 < abs(case[1][1]) + abs(case[1][2])]
    questions(met)
    named(met)
    open_limits(rng, met)
    raised(rng, met, starts)
    lines(rng, met)
    require(met["lowered on a line of more than 32"] > 0, "no line of more than 32 joints")
    require(met["raised after a way back"] > 0, "no raise after a way back")
    turns(rng, met)
    for _ in range(count):
        one_joint(rng, met, starts)
        several_joints(rng, met, starts)
    print("checked:", ", ".join(f"{kind}: {n}" for kind, n in sorted(met.items())))
    for kind in ("no speed limit", "no acceleration limit", "with a way back", "whole cycles", "ended in its cycle", "moved to the end", "groups",
                 "cycle time changed", "a minimum in the way back", "lowered on the way", "to the end",
                 "no limit, in a group", "on a line", "lowered on a line",
                 "changed on the way back", "changed beside a joint without a jerk limit", "changed where the speed passes 0", "changed where the acceleration passes 0", "changed where the way passes 0"):
        require(met[kind] >= 20, f"too few cases: {kind}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 250, int(sys.argv[2]) if len(sys.argv) > 2 else 20261225)
