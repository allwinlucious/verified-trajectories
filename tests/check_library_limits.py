"""Infinite and zero limits through the shared library and python/motion: spec/unlimited-and-zero-limits.md, "In the library".

    docker compose run --rm rattle python3 tests/check_library_limits.py

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. Four parts:

- plans: every case of tests/check_unlimited.py and more, as an input of `motion_plan`. The kind of the answer, the least time and
  the end are decided in exact fractions from the input alone (`open_verdict` in stress_library.py); samples are compared with
  the exact state; `check` has a reason exactly for InvalidInput and for a start outside the limits, which `plan` recovers from.
- loops: replan and the controller follow such motions to their targets, and a changed limit gives a new motion or an error.
- stops: the protective stop, with each limit infinite or zero.
- joints: joints with such limits next to others.
"""
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import check_unlimited as layer  # noqa: E402
import motion  # noqa: E402
import stress_library as model  # noqa: E402
from motion import Joint  # noqa: E402

INF, NAN = math.inf, math.nan
ERRORS = {"ErrorInvalidInput": motion.InvalidInput, "ErrorTrajectoryDuration": motion.TrajectoryDuration, layer.STUCK: motion.NoMotion,
          layer.OPEN: motion.Unbounded, layer.RANGE: motion.LimitRange}
PATH = os.environ.get("MOTION_LIBRARY") or str(Path(__file__).resolve().parents[1] / "build" / "libmotion.so")


def require(claim, *what):
    if not claim:
        raise ValueError(f"{what}")


def arguments(case):
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    return dict(current=(p0, v0, a0), target=(pf, vf, af), v_max=v, a_max=a, j_max=j, control=control)


def attempt(call):
    try:
        return call()
    except motion.Error as error:
        return error


# ---- Plans

def plans(count=4000, seed=1):
    """Inputs of the library with an infinite or a zero limit, and some with a limit that stays refused."""
    rng = random.Random(seed)
    for kind, x in layer.cases(count, seed):
        if kind == "anyposition":
            p0, pf, u, b, w, f, v, a, j = x
            yield "position", p0, u, b, pf, w, f, v, a, j
        else:
            u, b, w, f, a, j = x
            # Velocity control reads neither the speed limit nor the target position.
            yield "velocity", rng.choice((0.0, 2.5)), u, b, rng.choice((0.0, NAN)), w, f, rng.choice((1.0, 0.0, INF, NAN)), a, j
    up = math.nextafter
    for past in (5e-13, 9.99e-13, 1.1e-12, 1e-9):          # a current state a little past a limit that is there
        x = 1.0 + past
        for y in (x, -x):
            yield "position", 0.0, y, 0.0, 3.0, 0.0, 0.0, 1.0, INF, 5.0
            yield "position", 0.0, 0.0, y, 3.0, 0.0, 0.0, INF, 1.0, 5.0
            yield "position", 0.0, y, 0.0, 3.0*y, y, 0.0, 1.0, 0.0, 5.0
            yield "position", 0.0, y, 0.0, 3.0*y, y, 0.0, 1.0, 0.0, INF
            yield "velocity", 0.0, 0.0, y, 0.0, 3.0*y, y, 0.0, 1.0, 0.0
            yield "position", 0.0, 1.0 - 1e-3, math.copysign(math.sqrt(1e-2 * (1 + 1e3*past)), 1), 3.0, 0.0, 0.0, 1.0, INF, 5.0
    for a in (0.0, -0.0, INF):                             # the velocity never changes, or jumps
        for u, w, f in ((1.0, 1.0, 0.0), (0.0, -0.0, -0.0), (1.0, up(1.0, 2), 0.0), (1.0, 1.0, 5e-324), (NAN, 1.0, 0.0), (1.0, INF, 0.0)):
            for p0 in (0.0, INF):
                yield "velocity", p0, u, NAN, NAN, w, f, NAN, a, INF
    for wrong in (NAN, -1.0, -INF, 5e-324, up(1e-6, 0), 1e9, 1e300):  # one limit that is not served spoils the others
        for limits in ((wrong, INF, 1.0), (INF, wrong, 1.0), (INF, 0.0, wrong), (0.0, wrong, INF), (wrong, 0.0, 0.0)):
            yield "position", 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, *limits


def one_plan(job):
    """(kind of the answer, None) or (None, what is wrong)."""
    number, case = job
    rng = random.Random(number)
    library = model.Library(PATH)
    try:
        status = model.check_case(library, case, rng, 4)[0]
        # Without the exact work: the wrapper has the same answer, and a reason exactly for an invalid input.
        reason = motion.check(**arguments(case))
        strays = reason is not None and reason.rule in (17, 18, 19)
        require(strays or (reason is not None) == (status == "ErrorInvalidInput"), "the reason", reason, status)
        require(status != "recovered" or strays, "a way back for a start within the limits", reason)
        got = attempt(lambda: motion.plan(**arguments(case)))
        require(type(got) is (motion.Trajectory if status in ("ok", "recovered") else ERRORS[status]), status, got)
        require(status in ("ErrorInvalidInput", "ErrorTrajectoryDuration", "ok", "recovered") or model.extended(case), "an error of other limits", status)
        return f"{case[0]} {status}{'' if model.extended(case) else ' (ordinary limits)'}", None
    except (AssertionError, ValueError, OverflowError, ZeroDivisionError) as error:
        return None, f"{case}: {error}"


# ---- Loops

def followed(case, steps, replan=motion.replan, loop=motion.Controller):
    """Follows a motion with replan and with the controller, in about `steps` cycles. Returns how often replan planned again."""
    given = arguments(case)
    state = given.pop("current")
    plan = motion.plan(state, **given)
    require(plan.duration > 0, "nothing to follow")
    cycle = max(1e-6, plan.duration/steps)
    most = math.ceil(plan.duration/cycle) + 2
    target = tuple(given["target"])

    def at_target(state, late):
        """Whether this is the target, held for `late` seconds at most. In velocity control the position is free."""
        if state.a != target[2] or target[2] == 0 and state.v != target[1]:
            return False
        if given["control"] == "velocity" or target[1] == target[2] == 0:
            return given["control"] == "velocity" or state.p == target[0]
        on = (abs(target[1]) + abs(target[2])*late)*late          # a target that moves goes on
        size = abs(case[1]) + abs(target[0]) + abs(target[1])*plan.duration
        return abs(state.p - target[0]) <= on + 1e-9*size

    def inside(state):
        a_ok = model.within(Q(state.a), given["a_max"])
        return a_ok and (given["control"] == "velocity" or model.within(Q(state.v), given["v_max"]))
    held, count, cycles, new, now = plan, 0, 0, 0, state
    while count*cycle < held.duration:
        count, cycles = count + 1, cycles + 1
        now = held.sample(count*cycle)
        require(count*cycle > held.duration or inside(now), "past a limit", now)
        again = replan(held, count, cycle, now, **given)
        require(cycles <= most, "replan does not arrive", cycles, most)
        if again is not held:
            held, count, new = again, 0, new + 1
    late = held.duration*1e-9 + 1e-9
    require(at_target(held.sample(held.duration + late), 2*late), "replan ends elsewhere", now)
    controller, now = loop(cycle), state
    for cycles in range(1, most + 1):
        out = controller.update(now, **given)
        require(out.new_calculation == (cycles == 1), "the controller plans again", cycles)
        now = out.state
        require(out.finished or inside(now), "past a limit", now)
        if out.finished:
            break
    require(out.finished and at_target(now, cycle), "the controller does not arrive", now)
    # An error, here for a limit that is not served, leaves both as they were.
    before = bytes(controller._raw)
    error = attempt(lambda: controller.update(now, **given | dict(a_max=1e9)))
    require(isinstance(error, motion.InvalidInput) and error.reason and bytes(controller._raw) == before, "a large limit", error)
    return new


def loops(rng, count):
    seen, tried = Counter(), 0
    library = model.Library(PATH)
    pool = [case for case in plans(3000, 7) if model.extended(case)]
    rng.shuffle(pool)
    for case in pool:
        code, raw, _ = library.plan(case)
        if code or not 1e-3 < library.duration(raw)[1] < 5000 or max(map(abs, case[1:4])) > 1e6:
            continue
        kind = ("steady" if 0 in case[8:] or case[7] == 0 and case[0] == "position" else "solved") + " " + case[0]
        if seen[kind] >= count:
            continue
        try:
            seen["replanned on the way"] += followed(case, rng.choice((7, 40)))
        except (ValueError, motion.Error) as error:
            raise SystemExit(f"loops: {case}: {type(error).__name__}: {error}")
        seen[kind] += 1
        tried += 1
    require(min(seen["steady position"], seen["solved position"], seen["solved velocity"]) >= count/2, "too few loops", seen)
    return tried, seen


def halfway(start, target):
    return ((start[0] + target[0])/2, *target[1:])


def blind():
    """The loops above notice a replan, and a controller, that end half way."""
    for case in (("position", 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, INF, 1.0, 1.0),      # to rest, without a speed limit
                 ("position", 0.0, 0.0, 0.0, 2.0, 0.5, 0.0, INF, 1.0, 1.0),      # to a target that moves
                 ("position", 0.0, 0.5, 0.0, 2.0, 0.5, 0.0, 1.0, 0.0, INF)):     # at a steady speed
        half = halfway(case[1:4], case[4:7])

        def short(held, count, cycle, state, **given):
            return motion.replan(held, count, cycle, state, **given | dict(target=half))

        class Short(motion.Controller):
            def update(self, state, **given):
                return super().update(state, **given | dict(target=half))
        followed(case, 40)
        for wrong, what in ((dict(replan=short), "replan ends elsewhere"), (dict(loop=Short), "the controller does not arrive")):
            try:
                followed(case, 40, **wrong)
            except ValueError as error:
                require(what in str(error), "refused for another reason", case, error)
            else:
                raise ValueError(f"a loop that ends half way passes: {what}, {case}")


def changes():
    """A limit that changes on the way gives another motion at once, or an error that changes nothing."""
    given = dict(target=(10, 0, 0), v_max=INF, a_max=2, j_max=10)
    controller, state = motion.Controller(0.01), (0, 0, 0)
    for _ in range(100):
        state = controller.update(state, **given).state
    require(state.v > 1.5, state)
    held = bytes(controller._raw)
    for change, kind in ((dict(v_max=0), motion.NoMotion), (dict(a_max=0), motion.NoMotion),
                         (dict(j_max=0), motion.NoMotion), (dict(v_max=INF, a_max=INF, j_max=INF), motion.Unbounded), (dict(v_max=1e9), motion.InvalidInput)):
        error = attempt(lambda: controller.update(state, **given | change))
        require(type(error) is kind and bytes(controller._raw) == held, change, error)
    require(not controller.update(state, **given).new_calculation, "an error made it forget")
    state = motion.State(*[getattr(controller._raw.current, x) for x in "pva"])
    out = controller.update(state, **given | dict(v_max=4))
    require(out.new_calculation, "a lower limit is ignored")
    top = 0
    while not out.finished:
        out = controller.update(out.state, **given | dict(v_max=4))
        top = max(top, out.state.v)
    require(3.9 < top <= 4 and out.state == (10, 0, 0), top, out)
    # Below the present speed: the way back is as fast as the limits let it be, and then the new limit holds.
    controller, state, given = motion.Controller(0.01), (0, 1.9, 0), given | dict(v_max=1)
    back, over = motion.plan(state, **given).recovery, 0
    require(motion.check(state, **given).rule == 17 and abs(back - 0.55) < 1e-12, "the way back", back)  # 0.2 s until it brakes at 2, by 0.2, and 0.7 / 2 s
    for cycle in range(1, 2000):
        out = controller.update(state, **given)
        state = out.state
        require(state.v <= 1 or cycle * 0.01 <= back, "past the new limit after the way back", cycle, state)
        over += state.v > 1
        if out.finished:
            break
    require(over == 54 and state == (10, 0, 0), "the loop from outside", over, state)
    # A joint that keeps its speed, and one that keeps its acceleration, for a zero limit. Rounded states of the second are off
    # the one motion that is left, so plan has none from them, and replan goes on with the motion held.
    for start, given, off in (((0.1, 0.3, 0), dict(target=(1, 0.3, 0), v_max=1, a_max=0, j_max=INF), False),
                              ((0, 0, 0.5), dict(target=(1, 1, 0.5), v_max=1, a_max=1, j_max=0), True)):
        held, count, lost, cycles = motion.plan(start, **given), 0, 0, 0
        whole = held.duration
        while count*0.01 < held.duration:
            count, cycles = count + 1, cycles + 1
            state = held.sample(count*0.01)
            if count*0.01 < held.duration:
                lost += isinstance(attempt(lambda: motion.plan(state, **given)), motion.NoMotion)
            again = motion.replan(held, count, 0.01, state, **given)
            if again is not held:
                left = held.duration - count*0.01
                require(left - 1e-12 < again.duration <= left + 1e-15, "not the rest of the motion", again.duration, left)
                held, count = again, 0
        end = held.sample(held.duration + 1e-9)
        require(cycles == round(whole*100) and (off or end.v == start[1]) and end.a == start[2], "does not arrive", cycles, end)
        require((lost > 10) == off, "how often a rounded state has no motion", given, lost)


# ---- Stops

def stops(rng, count):
    seen = Counter()
    for i in range(count):
        limits = [10**rng.uniform(-1, 2) for _ in range(3)]
        for place in rng.sample(range(3), rng.choice((1, 1, 2, 3))):
            limits[place] = rng.choice((0.0, INF))
        v, a, j = limits
        moving = rng.random() < 0.8
        top = 10 if a in (0, INF) else a
        state = (rng.uniform(-1, 1), rng.uniform(-9, 9)*moving, rng.uniform(-1, 1)*top*moving)
        case = ("velocity", *state, 0.0, 0.0, 0.0, v, a, j)
        library = model.Library(PATH)
        own = attempt(lambda: motion.stop(state, *limits))
        code, raw, _ = library.plan(case)
        if model.extended(case):
            status, _, _, T = model.verdict(case, code, raw)
            require(type(own) is (motion.Trajectory if status in ("ok", "recovered") else ERRORS[status]), "a stop", case, own)
            if status == "ok":
                require(bytes(own._raw) == bytes(raw), "a stop that is not the plan to rest", case)
        else:                                              # only the speed limit is infinite or zero, and a stop may pass it
            require(code == 0 and isinstance(own, motion.Trajectory), "a stop", case, own)
            require(abs(own.duration - library.duration(raw)[1]) <= 1e-9*own.duration, "not the fastest stop", case)
            status = "ok, the speed limit alone"
        controller = motion.Controller(0.01)
        controller._raw.mode, controller._raw.current = 1, motion._State(*state)
        before = bytes(controller._raw)
        through = attempt(lambda: controller.stop(*limits))
        require(isinstance(through, motion.Error) == isinstance(own, motion.Error), "the controller's stop", case, through)
        require(not isinstance(through, motion.Error) or type(through) is type(own) and bytes(controller._raw) == before, case, through)
        seen[status] += 1
    require(all(seen[x] for x in ("ok", "ok, the speed limit alone", layer.STUCK, layer.OPEN)), "a kind of stop was not met", seen)
    return seen


# ---- Joints

def joints():
    rest = Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
    free, stiff = rest._replace(v_max=INF), rest._replace(target=(0, 0, 0), v_max=0)
    alone = [t.duration for t in motion.plan_joints([free._replace(mode="independent"), rest])]
    require(alone == [motion.plan(*free[:6]).duration, motion.plan(*rest[:6]).duration], alone)
    require([t.duration for t in motion.plan_joints([rest, stiff, rest])][1] == 0, "a joint that must not move and does not")
    require(motion.plan_joints([free])[0].duration == alone[0], "a group of one")
    # In a group: a limit that is not there is no limit, and the slowest joint alone sets the duration of these.
    for group in ([rest, free], [free, rest], [rest, rest._replace(a_max=INF, mode="line")], [rest, rest._replace(v_max=INF, a_max=INF)],
                  [rest._replace(mode="line"), rest._replace(v_max=INF, a_max=INF, mode="line")]):
        together = motion.plan_joints(group)
        slowest = max(motion.plan(*one[:6]).duration for one in group)
        require(together[0].duration == together[1].duration and abs(together[0].duration / slowest - 1) < 1e-14, group, together)
        controller, states = motion.JointController(0.01), [one.current for one in group]
        for cycle in range(1, 1000):
            out = controller.update([one._replace(current=state) for one, state in zip(group, states)])
            states = [one.state for one in out.joints]
            if out.finished:
                break
        require(out.finished and cycle == math.ceil(together[0].duration / 0.01) and states[0] == states[1] == (1, 0, 0), group, cycle)
    # A jump of the speed, and a joint that keeps its speed for one duration. In the loop the first cycle asks from the joint's own state.
    leap, cruise = rest._replace(a_max=INF, j_max=INF), Joint((0, 0.25, 0), (1.25, 0.25, 0), 1, 0, 1)
    for group, last in (([leap, rest], motion.plan(*rest[:6]).duration), ([leap, leap._replace(target=(3, 0.5, 0))], 3), ([cruise, rest], 5), ([rest, cruise, leap], 5)):
        together = motion.plan_joints(group)
        require(all(abs(one.duration / last - 1) < 1e-14 for one in together), group, together)
        controller, states = motion.JointController(0.01), [one.current for one in group]
        for cycle in range(1, 1000):
            out = controller.update([one._replace(current=state) for one, state in zip(group, states)])
            states = [one.state for one in out.joints]
            for joint, state in zip(group, states):
                if joint.a_max == INF and not out.finished:
                    require(abs(state.v * last / joint.target[0] - 1) < 1e-13 and state.a == 0, "not the speed after the jump", state)
            if out.finished:
                break
        require(out.finished and cycle == math.ceil(last / 0.01) and states == [one.target for one in group], group, cycle, states)
    require(attempt(lambda: motion.plan_joints([cruise, rest._replace(target=(9, 0, 0))])).joint is None, "a joint that cannot take 5 s")
    long = rest._replace(target=(1e10, 0, 0), v_max=INF, a_max=1e8, j_max=1e8)
    slow = rest._replace(target=(6000, 0, 0))
    fails = (([slow, long], motion.LimitRange, 1), ([long, slow], motion.LimitRange, 0),
             ([rest, stiff._replace(target=(1, 0, 0))], motion.NoMotion, 1), ([rest, rest, rest._replace(v_max=INF, a_max=INF, j_max=INF)], motion.Unbounded, 2),
             ([rest, rest._replace(target=(1e15, 0, 0), v_max=INF, a_max=9e8, j_max=9e8)], motion.LimitRange, 1),
             ([rest, rest._replace(v_max=1e9)], motion.InvalidInput, 1))
    for group, kind, place in fails:
        for call in (lambda: motion.plan_joints(group), lambda: motion.JointController(0.01).update(group)):
            error = attempt(call)
            require(type(error) is kind and error.joint == place, group, error)
    # Each has a motion alone, and the group answers. In time: the first joint has no motion of a middle duration, so it does not need the time by itself.
    # On a line: with the least jerk limit the first cannot get rid of its acceleration below 1e9.
    turn = Joint((0, 1, 0), (0, 1, 0), 1, 1, 1)
    quick = Joint((0, 0, 0), (1, 0, 0), INF, INF, 9e8)
    lined = [Joint((0, 0, 2.1e7), (1, 0, 0), INF, INF, 9e8, mode="line"), Joint((0, 0, 2.1e4), (1e-3, 0, 0), INF, INF, 210, mode="line")]
    for group, place in (([turn, quick], 1), ([quick, turn], 0), (lined, None), (lined[::-1], None)):
        for one in group:
            motion.plan(*one[:6])
        for call in (lambda: motion.plan_joints(group), lambda: motion.JointController(0.01).update(group)):
            error = attempt(call)
            require(type(error) is motion.LimitRange and error.joint == place, group, error)
    # The slow joint needs its 72 s whatever the other one could do.
    slowest = rest._replace(target=(70, 0, 0))
    for other in (quick._replace(j_max=1e6), quick, quick._replace(a_max=1e8, j_max=1e8)):
        for group in ([slowest, other], [other, slowest]):
            both = motion.plan_joints(group)
            require(both[0].duration == both[1].duration and abs(both[0].duration / 72 - 1) < 1e-14, group, both)
    # Held past its own end, a target that accelerates passes a zero speed limit but never an infinite one.
    push = Joint((0, 0, 0), (0.5, 0, 1), INF, 1, 1, mode="independent")
    far = rest._replace(target=(10, 0, 0), mode="independent")
    require(len(motion.plan_joints([push, far])) == 2, "no limit is passed")
    error = attempt(lambda: motion.plan_joints([Joint((0, 0, 1), (0, 0, 1), 0, 1, 1, mode="independent"), far]))
    require(type(error) is motion.SpeedLimit and error.joint == 0, error)
    # The loop: one joint without a speed limit, one that keeps its speed, one that must not move.
    group = [free._replace(target=(3, 0, 0), mode="independent"), Joint((0, 0.5, 0), (1, 0.5, 0), 1, 0, INF, mode="independent"), stiff]
    controller, states = motion.JointController(0.01), [g.current for g in group]
    for cycle in range(1, 1000):
        out = controller.update([g._replace(current=s) for g, s in zip(group, states)])
        states = [one.state for one in out.joints]
        require(states[2] == (0, 0, 0) and states[1].v == 0.5, cycle, states)
        if out.finished:
            break
    require(out.finished and states[0] == (3, 0, 0), cycle, out)
    error = attempt(lambda: controller.stop([(1, 1, 1), (1, 0, INF), (0, 1, 1)]))
    require(type(error) is motion.NoMotion and error.joint == 1, "a joint that cannot stop", error)
    controller.stop([(INF, 1, 1), (INF, INF, 1), (0, 1, 1)])
    axes()


def axes():
    """From rest to rest with such limits: the answers of plan_joints in Python, and in C still an invalid input, with the reason."""
    for place in range(3):
        for special in (0.0, INF):
            limits = [[1, 1], [1, 1], [1, 1]]
            limits[place][1] = special
            raw, request = (motion._Trajectory * 2)(), motion._joints([0, 0], [1, 1], *limits)
            require(motion._function("motion_plan_axes")(*request, raw, 2) == 1, "C takes", limits)
            reason = motion._reason("motion_check_axes", *request)
            require((reason.rule, reason.joint) == (4 + place, 1), limits, reason)
            require(motion.check_axes([0, 0], [1, 1], *limits) is None, "a reason against", limits)
            for line in (False, True):
                got, times = attempt(lambda: motion.plan_axes([0, 0], [1, 1], *limits, line=line)), attempt(lambda: motion.shortest_times([0, 0], [1, 1], *limits))
                if special == 0:
                    require(type(got) is type(times) is motion.NoMotion and got.joint == times.joint == 1, limits, got, times)
                    there = motion.plan_axes([0, 1], [1, 1], *limits, line=line)
                    require([one.duration > 0 for one in there] == [True, False], "a joint that must not move and does not", limits)
                    require(motion.shortest_times([0, 1], [1, 1], *limits)[1] == 0, limits)
                    continue
                require(times == [motion.plan((0, 0, 0), (1, 0, 0), *one).duration for one in zip(*limits)], limits, times)
                require(got[0].duration == got[1].duration and abs(got[0].duration / max(times) - 1) < 1e-14, limits, got)
    for column, value, rule in ((2, -1.0, 4), (3, NAN, 5), (1, NAN, 10)):  # a wrong value beside an infinite limit
        call = [[0, 0], [1, 1], [INF, 1], [1, 1], [1, 1]]
        call[column][1] = value
        reason, error = motion.check_axes(*call), attempt(lambda: motion.plan_axes(*call))
        require((reason.rule, reason.joint) == (rule, 1) and type(error) is motion.InvalidInput and error.reason.rule == rule and error.joint == 1, call, reason, error)


def main():
    jobs = list(enumerate(dict.fromkeys(map(repr, plans()))))
    jobs = [(n, eval(text, {"inf": INF, "nan": NAN})) for n, text in jobs]  # NaN is not equal to itself
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(one_plan, jobs, chunksize=16)
    wrong = [why for _, why in verdicts if why]
    tally = Counter(good for good, _ in verdicts if good)
    for status, count in sorted(tally.items()):
        print(f"{status:60} {count}")
    for why in wrong[:20]:
        print("FAIL", why)
    for status in ("ok", *ERRORS):
        for control in ("position", "velocity"):
            if not tally[f"{control} {status}"]:
                wrong.append(f"no {control} case with {status}")
                print("FAIL", wrong[-1])
    rng = random.Random(3)
    tried, seen = loops(rng, 40)
    blind()
    changes()
    braked = stops(rng, 1500)
    joints()
    print(f"{len(jobs)} plans, {tried} motions followed {dict(seen)}, stops {dict(braked)}, joints; {len(wrong)} failures")
    return 1 if wrong or not jobs else 0


if __name__ == "__main__":
    sys.exit(main())
