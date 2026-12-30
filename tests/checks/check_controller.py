"""Tests the controller and the protective stop of the shared library, through python/motion.

    docker compose run --rm rattle python3 tests/checks/check_controller.py

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. The rules are those of
spec/motion.md, chapters 6 and 7. Times that are compared
exactly use a cycle time that is a power of two, so that k * cycle is a binary64 number.
"""
import ctypes
import math
import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_library  # noqa: E402  (it adds python/ to the path)
import motion  # noqa: E402

ROOM = 1 + 2e-12
PER_KIND = 25  # loops for each kind of check_library's cases


def one_of(controller):
    """What the controller holds of its joint."""
    return controller._raw.place[0].now


def memory(controller):
    """The head and what is held. The rest of the memory is room for the cycle that is being computed."""
    return bytes(controller._raw.head) + bytes(one_of(controller))


def own(controller):
    """The words of a motion that `plan` gives, in the memory of a controller."""
    return motion._Trajectory.from_buffer(one_of(controller).motion, motion._Move.words.offset)


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def refused(call, error=motion.InvalidInput):
    try:
        call()
    except error:
        return True
    return False


def cycle_for(duration, steps):
    """A power of two that fits about `steps` cycles in the duration."""
    return 2.0 ** max(-19, min(9, math.floor(math.log2(max(duration, 1e-5) / steps))))


def inside(c, state):
    """Whether brake takes the state, decided exactly: the speed is within its limit also once the acceleration is gone."""
    if math.isinf(c["j_max"]):
        return False
    v_max, a_max, j, v, a = map(Fraction, (c["v_max"], c["a_max"], c["j_max"], state.v, state.a))
    return abs(v) <= v_max and abs(a) <= a_max and abs(2 * j * v + a * abs(a)) <= 2 * j * v_max


def limits_of(c):
    return dict(v_max=c["v_max"], a_max=c["a_max"], j_max=c["j_max"])


def follow(name, c):
    """The loop with the commanded state passed back: one plan, whose samples it returns."""
    trajectory = motion.plan(**c)
    T = trajectory.duration
    cycle = cycle_for(T, 40)
    controller = motion.Controller(cycle)
    state, k, finished = c["current"], 0, False
    while not finished or k < 3:
        k += 1
        output = controller.update(**dict(c, current=state))
        state, finished = output.state, output.finished
        expect(output.new_calculation == (k == 1), f"{name}: planned in cycle {k}")
        expect(output.time == k * cycle, f"{name}: time {output.time} in cycle {k}")
        expect(state == trajectory.sample(k * cycle), f"{name}: cycle {k} is not the sample at {k * cycle}")
        expect(output.jerk == trajectory.jerk(k * cycle), f"{name}: jerk {output.jerk} in cycle {k}")
        expect(not finished or output.jerk == 0, f"{name}: a jerk after the end")
        expect(finished == (k * cycle > T) or k * cycle == T, f"{name}: finished is {finished} at {k * cycle} of {T}")
        expect(abs(state.a) <= c["a_max"] * ROOM, f"{name}: acceleration {state.a}")
        if c["control"] == "position" and (not finished or c["target"][2] == 0):
            expect(abs(state.v) <= c["v_max"] * ROOM, f"{name}: speed {state.v}")
        expect(k < 500, f"{name}: does not finish")
    target = c["target"]
    expect(state.a == target[2], f"{name}: ends at acceleration {state.a}")
    if target[2] == 0:
        expect(state.v == target[1], f"{name}: ends at velocity {state.v}")
        if target[1] == 0 and c["control"] == "position":
            expect(state.p == target[0], f"{name}: ends at position {state.p}")


def one_timing(name, c, rng):
    """With a timing the loop follows the motion that `plan_joints` gives a group of this one joint, also across changes of the cycle
    time. With whole cycles it has ended in its last cycle, and not before."""
    asked = [motion.Joint(**dict(c, mode="time"))]
    stood = c["current"][1:] == (0.0, 0.0) and c["target"][1:] == (0.0, 0.0) and (c["control"] == "velocity" or c["current"][0] == c["target"][0])
    T = motion.plan(**c).duration
    cycle, whole = cycle_for(T, 40), rng.random() < 0.6
    if whole:
        cycle *= rng.uniform(0.6, 1.0)
        cycle = max(cycle, 1e-6)
    least = rng.choice((0.0, rng.uniform(0, 3) * T)) if whole else rng.uniform(0.1, 3) * T
    controller = motion.Controller(cycle)
    pace = dict(min_duration=least, whole_cycles=whole)
    try:
        moves = motion.plan_joints(asked, min_duration=least or None, cycle=cycle if whole else None)
    except motion.Error as error:
        before = memory(controller)
        expect(refused(lambda: controller.update(**c, **pace), type(error)), f"{name}: a timing is accepted, where plan_joints has {error}")
        expect(memory(controller) == before, f"{name}: a refused timing changes the memory")
        return "refused"
    moved, state, k, time, finished = moves[0], c["current"], 0, Fraction(0), False
    changes = 0
    while not finished:
        if not whole and k and rng.random() < 0.1:
            cycle = max(2.0 ** -19, cycle * rng.choice((0.5, 2.0))) if changes < 5 else cycle
            controller.set_cycle(cycle)
            changes += 1
        k += 1
        time += Fraction(cycle)
        output = controller.update(**dict(c, current=state), **pace)
        state, finished = output.state, output.finished
        expect(output.new_calculation == (k == 1), f"{name}: planned in cycle {k} with {pace}")
        if whole:
            expect(finished == (k >= moves.cycles) or stood, f"{name}: finished is {finished} in cycle {k} of {moves.cycles}")
            if finished:
                expect(state == moved.sample(moved.duration), f"{name}: not at the end in the last cycle")
                expect(output.jerk == 0, f"{name}: a jerk in the last cycle")
        else:
            expect(output.time == time and state == moved.sample(float(time)), f"{name}: cycle {k} is not the sample at {float(time)}")
            expect(output.jerk == moved.jerk(float(time)), f"{name}: jerk {output.jerk} in cycle {k}, at {float(time)}")
            expect(not finished or stood or time >= least, f"{name}: ends after {float(time)} s, before {least}")
            expect(finished == (time > moved.duration) or time == moved.duration, f"{name}: finished is {finished} at {float(time)}")
        expect(k < 5000, f"{name}: does not finish")
    return "whole cycles" if whole else "a minimum"


def another_cycle():
    """A change of the cycle time goes on along the same motion, exactly, however often; one that is refused changes nothing."""
    c = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=2.0, j_max=10.0)
    trajectory = motion.plan(**c)
    controller, rng = motion.Controller(0.01), random.Random(3)
    time, state, finished = Fraction(0), c["current"], False
    while not finished:
        cycle = rng.uniform(0.0005, 0.003)
        controller.set_cycle(cycle)
        time += Fraction(cycle)
        output = controller.update(**dict(c, current=state))
        expect(output.time == float(time), f"the time is {output.time}, not {float(time)}")
        rounded = float(time) if Fraction(float(time)) <= time else math.nextafter(float(time), 0)
        expect(output.new_calculation == (state == c["current"]), "another cycle time plans again")
        # The sample at the exact time lies between those at the two numbers next to it.
        around = [trajectory.sample(t).p for t in (rounded, math.nextafter(rounded, 9))]
        expect(min(around) <= output.state.p <= max(around), f"the state at {rounded} is off")
        expect(output.finished == (time >= Fraction(trajectory.duration)) or abs(time - Fraction(trajectory.duration)) < 1e-15, "the end is off")
        state, finished = output.state, output.finished
    expect(state == motion.State(1.0, 0.0, 0.0), "the motion misses its target")
    for wrong in (0.0, -0.01, math.nan, math.inf, 9e-7, 1000.1):
        before = memory(controller)
        expect(refused(lambda: controller.set_cycle(wrong)), f"a cycle time of {wrong} is accepted")
        expect(memory(controller) == before, "a refused cycle time changes the memory")
    same = motion.Controller(0.01)
    same.update(**c)
    before = memory(same)
    same.set_cycle(0.01)
    expect(memory(same) == before, "the cycle time that is set changes something")
    # During a stop too.
    state = same.update(**dict(c, current=same_state(same), target=(5.0, 0.0, 0.0))).state
    for _ in range(40):
        state = same.update(**dict(c, current=state, target=(5.0, 0.0, 0.0))).state
    same.stop(1.0, 2.0, 10.0)
    stop = motion.stop(state, 1.0, 2.0, 10.0)
    same.update(None, None, None, None)
    same.set_cycle(0.02)
    time = Fraction(0.01) + Fraction(0.02)
    output = same.update(None, None, None, None)
    expect(abs(output.state.p - stop.sample(float(time)).p) < 1e-15 and not output.new_calculation, "a stop with another cycle time is another stop")


def long_ago():
    """The time after very many cycles, which the memory is set to: across a change of the cycle time it never goes back, the count of cycles
    goes on to 2^53, and 2^56 s are the end."""
    c = dict(current=(1.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=2.0, j_max=10.0)
    rng = random.Random(4)

    def after(count, cycle):
        controller = motion.Controller(cycle)
        controller.update(**c)
        one_of(controller).count = count
        return controller

    for k in range(3000):
        cycle = 999.9 if k == 0 else rng.uniform(1e-6, 1e-2) if k % 2 else rng.uniform(1, 1000)
        count = 17181587 if k == 0 else rng.randrange(1, 2 ** rng.randrange(1, 46))
        controller, time = after(count, cycle), count * Fraction(cycle)
        before = controller._raw.head.cycle * count
        for _ in range(4):
            output = controller.update(**c)
            time += Fraction(cycle)
            count += 1
            expect(output.time == float(time) >= before, f"after {count} cycles the time is {output.time}, not {float(time)}, and was {before}")
            before = output.time
            cycle = 1e-6 if k == 0 else max(1e-6, cycle * rng.uniform(0.001, 1))
            controller.set_cycle(cycle)
            expect(one_of(controller).count == count, "another cycle time counts the cycles anew")
    controller = after(2 ** 53 - 1, 1.0)
    controller.set_cycle(0.5)
    expect(controller.update(**c).time == 2.0 ** 53, "the last cycle has another time")  # 2^53 - 1/2, a tie
    before = memory(controller)
    expect(refused(lambda: controller.update(**c)), "2^53 + 1 cycles are accepted after a change of the cycle time")
    controller.set_cycle(0.25)
    before = memory(controller)
    expect(refused(lambda: controller.update(**c)) and memory(controller) == before, "a change of the cycle time gives new cycles")
    # 1000 k < 2^56 <= 1000 (k + 1)
    last = 2 ** 56 // 1000
    controller = after(last + 1, 1000.0)
    before = memory(controller)
    expect(refused(lambda: controller.set_cycle(1.0)) and memory(controller) == before, "a cycle time is changed after 2^56 s")
    expect(controller.update(**c).time == 1000.0 * (last + 2), "without a change the loop ends at 2^56 s")
    controller = after(last, 1000.0)
    controller.set_cycle(999.0)
    before = memory(controller)
    expect(refused(lambda: controller.update(**c)) and memory(controller) == before, "a cycle past 2^56 s is accepted")


def same_state(controller):
    state = one_of(controller).joint.current
    return (state.p, state.v, state.a)


def timing_limits():
    """With a timing the limits are those of a group of one, in both loops: infinite ones, and 0, which can leave one duration only."""
    inf, late = math.inf, motion.TrajectoryDuration
    go, still = (0.0, 1.0, 0.0), (0.0, 0.0, 0.0)
    table = (  # current, target, limits, control, and the cycles of 0.25 s or the error for a minimum of 5 s, and of 6 s
        (still, (1.0, 0.0, 0.0), (1.0, inf, inf), "position", 20, 24),
        (still, (1.0, 0.0, 0.0), (1.0, inf, 30.0), "position", 20, 24),
        (still, (1.0, 0.0, 0.0), (inf, 4.0, 30.0), "position", 20, 24),
        (still, (1.0, 0.0, 0.0), (inf, inf, inf), "position", motion.Unbounded, motion.Unbounded),
        (go, (5.0, 1.0, 0.0), (1.0, 0.0, inf), "position", 20, late),
        (go, (5.0, 1.0, 0.0), (1.0, 1.0, 0.0), "position", 20, late),
        (still, (1.0, 0.0, 0.0), (1.0, 0.0, inf), "position", motion.NoMotion, motion.NoMotion),
        (still, go, (1.0, inf, inf), "velocity", motion.Unbounded, motion.Unbounded),
        (still, go, (1.0, 0.0, inf), "velocity", motion.NoMotion, motion.NoMotion),
        (go, go, (1.0, inf, inf), "velocity", 20, 24),
        (go, go, (1.0, 0.0, inf), "velocity", 20, 24),
        ((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0), "position", 1, 1))

    def cycles(update, state):
        for k in range(1, 30):
            output = update(state)
            state = tuple(output.state)
            if output.finished:
                return k
        return None

    for current, target, limits, control, *wanted in table:
        for least, answer in zip((5.0, 6.0), wanted):
            for whole in (False, True):
                pace = dict(min_duration=least, whole_cycles=whole)
                one, several = motion.Controller(0.25), motion.JointController(0.25)
                ways = (lambda state: one.update(state, target, *limits, control=control, **pace),
                        lambda state: several.update([motion.Joint(state, target, *limits, control=control, mode="independent")], **pace).joints[0])
                for way in ways:
                    found = f"{current} to {target} under {limits} with {pace}"
                    if isinstance(answer, int):
                        expect(cycles(way, current) == answer, f"{found}: not {answer} cycles")
                    else:
                        expect(refused(lambda: way(current), answer), f"{found}: not {answer.__name__}")


def timing_rules():
    """When a timing plans, and which ones are refused."""
    c = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=2.0, j_max=10.0)

    def planned(first, then):
        controller = motion.Controller(0.01)
        state = controller.update(**c, **first).state
        return controller.update(**dict(c, current=state), **then).new_calculation
    long, longer = dict(min_duration=3.0), dict(min_duration=3.5)
    whole = dict(min_duration=3.0, whole_cycles=True)
    for first, then, want in ((long, long, False), (long, longer, True), (longer, long, True), (long, {}, True), ({}, long, True),
                              (long, whole, True), (whole, whole, False), ({}, dict(min_duration=0.0), False),
                              (dict(min_duration=-0.0), {}, False)):
        expect(planned(first, then) == want, f"{then} after {first}: planned is {not want}")
    # A refused timing, and then the old one: the motion goes on. A new target and a release count the minimum anew.
    controller = motion.Controller(0.01)
    state = controller.update(**c, **long).state
    before = memory(controller)
    for wrong in (dict(min_duration=-1.0), dict(min_duration=math.nan), dict(min_duration=math.inf), dict(min_duration="soon"),
                  dict(whole_cycles=2), dict(whole_cycles="no")):
        expect(refused(lambda: controller.update(**dict(c, current=state), **wrong)), f"{wrong} is accepted")
    expect(refused(lambda: controller.update(**dict(c, current=state), min_duration=7000.5), motion.TrajectoryDuration), "7000.5 s are accepted")
    expect(memory(controller) == before, "a refused timing changes the memory")
    expect(not controller.update(**dict(c, current=state), **long).new_calculation, "the motion is lost after a refused timing")

    def cycles_left(request):
        for k in range(1, 1000):
            output = controller.update(**request, **long)
            request = dict(request, current=output.state)
            if output.finished:
                return k
    for _ in range(100):
        state = controller.update(**dict(c, current=same_state(controller)), **long).state
    expect(cycles_left(dict(c, current=state, target=(1.2, 0.0, 0.0))) in (300, 301), "a new target does not count the minimum anew")
    controller.update(**dict(c, current=same_state(controller), target=(0.0, 0.0, 0.0)), **long)
    controller.stop(1.0, 2.0, 10.0)
    while not controller.update(None, None, None, None, min_duration="soon", whole_cycles=None).finished:
        pass
    controller.release()
    expect(cycles_left(dict(c, current=same_state(controller), target=(0.0, 0.0, 0.0))) in (300, 301), "after a stop the minimum does not count anew")
    # The same for the words of C.
    out = motion.controller._Output()
    for least, word in ((-1.0, 0), (math.nan, 0), (math.inf, 1), (0.0, 2), (0.0, 2 ** 64 - 1)):
        fresh = motion.Controller(0.01)
        request = motion._request((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 1.0, 2.0, 10.0, "position")
        timing = motion.controller._Timing(least, word)
        before = memory(fresh)
        expect(refused(lambda: motion._call("motion_controller_update_timed", ctypes.byref(fresh._raw), ctypes.byref(request),
                                            ctypes.byref(timing), ctypes.byref(out))), f"the timing {least}, {word} is accepted")
        expect(memory(fresh) == before, "a refused timing changes the memory")


def replan(name, c, rng):
    """A change plans once, from the state given; an error leaves the memory as it was."""
    T = motion.plan(**c).duration
    cycle = cycle_for(T, 20)
    controller = motion.Controller(cycle)
    state = c["current"]
    for _ in range(rng.randrange(1, 15)):
        state = controller.update(**dict(c, current=state)).state
    before = memory(controller)
    for wrong in (dict(a_max=-1.0), dict(target=(0.0, math.nan, 0.0)), dict(current=(math.inf, 0.0, 0.0))):
        expect(refused(lambda: controller.update(**dict(c, current=state, **wrong) if "current" not in wrong
                                                 else dict(c, **wrong))), f"{name}: {wrong} is accepted")
        expect(memory(controller) == before, f"{name}: {wrong} changes the memory")
    p, v, a = c["target"]
    changed = dict(c, current=state, target=(p + 0.5, v, a) if c["control"] == "position" else (p, v * 0.5 if v else 1e-3 * c["a_max"], a))
    try:
        fresh = motion.plan(**changed)
    except motion.Error as error:
        # The solvers refuse some late states: the controller must do the same, and go on.
        expect(refused(lambda: controller.update(**changed), type(error)), f"{name}: the refusals differ")
        expect(memory(controller) == before, f"{name}: a refused target changes the memory")
        output = controller.update(**dict(c, current=state))
        expect(not output.new_calculation, f"{name}: the old motion is lost")
        return "refused"
    for k in range(1, 4):
        output = controller.update(**changed)
        expect(output.new_calculation == (k == 1), f"{name}: new_calculation in cycle {k} after a change")
        expect(output.state == fresh.sample(k * cycle), f"{name}: cycle {k} after a change")
        changed["current"] = output.state
    return "replanned"


def brake(name, c, rng):
    """A protective stop in the middle of the motion, whatever the inputs that follow."""
    T = motion.plan(**c).duration
    controller = motion.Controller(cycle_for(T, 20))
    state = c["current"]
    for _ in range(rng.randrange(1, 19)):
        output = controller.update(**dict(c, current=state))
        state = output.state
    limits = limits_of(c)
    within = inside(c, state)
    cycle = 2.0 ** -10
    controller._raw.head.cycle = cycle
    controller.stop(**limits)
    stop = motion.stop(state, **limits)
    expect((stop.recovery > 0) <= (abs(state.a) > c["a_max"]), f"{name}: a way back of {stop.recovery} s without need")
    v, a, j = c["v_max"], c["a_max"], c["j_max"]
    if within:
        expect(stop.duration <= (v / a + 2 * a / j) * (1 + 1e-15), f"{name}: a stop of {stop.duration} s")
    steps = 40
    cycle = controller._raw.head.cycle = cycle_for(stop.duration, steps)
    k, finished = 0, False
    while not finished:
        k += 1
        # Whatever is asked for: other targets, values that `update` refuses elsewhere, and no input at all.
        noise = rng.choice((
            dict(current=(rng.uniform(-9, 9), 0.0, 0.0), target=(rng.choice((1.0, math.nan)), 0.0, 0.0),
                 v_max=rng.choice((1.0, -1.0)), a_max=1.0),
            dict(current=None, target=None, v_max=None, a_max=None),
            dict(current=iter(int, 1), target=iter(int, 1), v_max=1.0, a_max=1.0),  # without an end
            dict(current=(0.0,), target="", v_max="fast", a_max=[], control=rng.choice(("bad", 2, None)))))
        output = controller.update(**noise)
        state, finished = output.state, output.finished
        expect(not output.new_calculation, f"{name}: the stop is planned again")
        expect(state == stop.sample(k * cycle), f"{name}: stop cycle {k}")
        expect(k * cycle < stop.recovery or abs(state.a) <= (a if within else a * ROOM), f"{name}: acceleration {state.a} in a stop")
        expect(not within or abs(state.v) <= v, f"{name}: speed {state.v} in a stop")
        expect(k < 500, f"{name}: does not stop")
    expect((state.v, state.a) == (0.0, 0.0), f"{name}: stops at {state}")
    rest = controller.update(**noise).state
    expect(rest == state, f"{name}: moves on after the stop, to {rest}")
    # Released, it plans from what it is given, also when that is what it expected.
    controller.release()
    after = controller.update(**dict(c, current=(state.p, 0.0, 0.0)))
    expect(after.new_calculation, f"{name}: no plan after release")
    return "within the limits" if within else "elsewhere"


def stopping():
    """A controller in a stop, and another with the same memory."""
    controller, twin = motion.Controller(0.01), motion.Controller(0.01)
    controller.update((0.0, 0.5, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 8.0)
    controller.stop(1.0, 1.0, 8.0)
    ctypes.memmove(ctypes.byref(twin._raw), bytes(controller._raw), ctypes.sizeof(twin._raw))
    return controller, twin


def untouched():
    """During a stop the C function goes on in the same way whatever its input holds, and without one."""
    for word in (0, 1, 2 ** 64 - 1, 0x7FF0 << 48, 0x7FF8 << 48, 0x3FF0 << 48):
        controller, twin = stopping()
        size = ctypes.sizeof(motion._Input)
        given = (ctypes.c_uint64 * (size // 8))(*[word] * (size // 8))
        out = motion.controller._Output()
        motion._call("motion_controller_update", ctypes.byref(controller._raw), ctypes.byref(given), ctypes.byref(out))
        expect((out.state.p, out.state.v, out.state.a) == tuple(twin.update(None, None, None, None).state),
               "a stop depends on its input")
        expect(memory(controller) == memory(twin), "a stop keeps something of its input")


def failing_sensor():
    """A sensor that stops the axis and then fails: that cycle brakes already."""
    class Sensor:
        def __iter__(self):
            controller.stop(1.0, 1.0, 8.0)
            raise RuntimeError("a sensor went away")

    controller, twin = motion.Controller(0.01), motion.Controller(0.01)
    for each in (controller, twin):
        each.update((0.0, 0.5, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 8.0)
    output = controller.update(Sensor(), (1.0, 0.0, 0.0), 1.0, 1.0, 8.0)
    twin.stop(1.0, 1.0, 8.0)
    expect(output == twin.update(None, None, None, None), "the cycle in which a sensor fails does not brake")
    expect(memory(controller) == memory(twin), "a sensor that fails leaves another stop")


def slowing():
    """At the speed limit and slowing down already: the fastest stop, exactly within the limits."""
    for sign in (1.0, -1.0):
        c = dict(v_max=1.0, a_max=10.0, j_max=1000.0)
        state = motion.State(0.0, sign, -10.0 * sign)
        expect(inside(c, state), "a state that can stop is not inside")
        found = motion.stop(state, **c)
        expect(abs(found.duration - 0.105) < 1e-15, f"a stop of {found.duration} s instead of 0.105 s")
        for k in range(200):
            expect(abs(found.sample(k / 1000).v) <= 1.0, "a stop passes the speed limit")


def ignored():
    """What counts as a change of the input."""
    c = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=1.0, j_max=8.0, control="position")

    def second(base, **change):
        controller = motion.Controller(0.125)
        state = controller.update(**base).state
        return controller.update(**{**base, "current": state, **change}).new_calculation, state

    planned, state = second(c)
    expect(not planned, "an unchanged input plans again")
    expect(not second(c, target=(1.0, -0.0, 0.0))[0], "-0.0 counts as a change from 0.0")
    for name, change in dict(
            position=dict(current=(math.nextafter(state.p, 1), state.v, state.a)),
            velocity=dict(current=(state.p, math.nextafter(state.v, 0), state.a)),
            acceleration=dict(current=(state.p, state.v, math.nextafter(state.a, 0))),
            target=dict(target=(math.nextafter(1, 2), 0.0, 0.0)), v_max=dict(v_max=2.0), a_max=dict(a_max=2.0),
            j_max=dict(j_max=9.0)).items():
        expect(second(c, **change)[0], f"a change of {name} does not plan")
    velocity = dict(c, control="velocity", target=(0.0, 1.0, 0.0))
    expect(not second(velocity, target=(5.0, 1.0, 0.0), v_max=math.nan)[0],
           "velocity control does not ignore the target position and v_max")
    free = dict(c, j_max=math.inf)
    planned, state = second(free)
    expect(not planned, "an unchanged input without a jerk limit plans again")
    expect(not second(free, current=(state.p, state.v, math.nan))[0], "without a jerk limit, a0 is not ignored")


def refusals():
    c = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=1.0, j_max=8.0, control="position")
    for cycle in (0.0, -1.0, 9e-7, 1000.0001, math.nan, math.inf):
        expect(refused(lambda: motion.Controller(cycle)), f"a cycle time of {cycle} is accepted")
    for cycle in (1e-6, 1e3):
        motion.Controller(cycle)
    controller = motion.Controller(0.01)
    before = memory(controller)
    expect(refused(lambda: controller.stop(1.0, 1.0, 1.0)), "a stop before the first state is accepted")
    try:
        controller.stop(1.0, 1.0, 1.0)
    except motion.InvalidInput as error:
        expect("no state was commanded yet" in str(error), f"a stop before the first state is refused for: {error}")
    expect(refused(lambda: controller.update(**dict(c, v_max=-1.0))), "v_max = -1 is accepted")
    expect(refused(lambda: controller.update(**dict(c, v_max=0.0)), motion.NoMotion), "moves with v_max = 0")
    expect(refused(lambda: controller.update(**dict(c, target=(1e6, 0.0, 0.0))), motion.TrajectoryDuration),
           "a motion of 1e6 s is accepted")
    expect(memory(controller) == before, "a refused call changes the memory")
    controller.update(**c)
    before = memory(controller)
    state = one_of(controller).joint.current
    for place in range(3):
        for wrong in (math.nan, -math.inf, -1.0, 5e-324, math.nextafter(1e-6, 0), 1e9):
            limits = [1.0, 1.0, 1.0]
            limits[place] = wrong
            expect(refused(lambda: controller.stop(*limits)), f"a stop under {limits} is accepted")
            expect(refused(lambda: motion.stop((state.p, state.v, state.a), *limits)), f"stop accepts {limits}")
            expect(memory(controller) == before, "a refused stop changes the memory")
    # A limit of 0 is not invalid, but a moving joint cannot stop with one on the acceleration or the jerk.
    for limits in ((1.0, 0.0, 1.0), (1.0, 1.0, -0.0)):
        expect(refused(lambda: controller.stop(*limits), motion.NoMotion), f"stops under {limits}")
        expect(memory(controller) == before, "a refused stop changes the memory")
    # Without a stop, an update without a meaningful input is an error that says what is wrong, and changes nothing.
    for wrong in (dict(control="bad"), dict(current=None), dict(target=(1.0,)), dict(v_max="fast")):
        expect(refused(lambda: controller.update(**dict(c, **wrong))), f"an update with {wrong} is accepted")
        expect(memory(controller) == before, "a refused update changes the memory")
    controller.release()
    expect(memory(controller) == before, "release changes a controller that is not stopping")
    # The count ends at 2^53, long before it could wrap.
    state = one_of(controller).joint.current
    one_of(controller).count = 2 ** 53 - 1
    controller.update(**dict(c, current=(state.p, state.v, state.a)))
    before = memory(controller)
    expect(refused(lambda: controller.update(**dict(c, current=(state.p, state.v, state.a)))),
           "2^53 + 1 cycles are accepted")
    expect(memory(controller) == before, "a refused cycle changes the memory")

    # A held motion whose words are not a trajectory is refused, also by a stop that is under way.
    controller.stop(1.0, 1.0, 1.0)
    whole = memory(controller)
    for place, word in ((9, 0x7FF0 << 48), (0, 0x7FF8 << 48), (6, 0), ("row", 7), ("flip", 2)):
        trajectory = own(controller)
        if isinstance(place, int):
            trajectory.words[place] = word
        else:
            setattr(trajectory, place, word)
        before = memory(controller)
        expect(refused(lambda: controller.update(**c)), f"a trajectory with {place} = {word:#x} is sampled")
        expect(memory(controller) == before, "a refused update changes the memory")
        ctypes.memmove(ctypes.byref(controller._raw), whole, len(whole))
    controller.update(**c)


def long_stops():
    """A stop from past v_max that takes nearly 7000 s: with the acceleration already there it still fits."""
    limits = dict(v_max=1.0, a_max=1.0, j_max=1.0)
    stop = motion.stop((0.0, 6999.2, -1.0), **limits)
    expect(abs(stop.duration - 6999.7) < 1e-9, f"a stop of {stop.duration} s, not 6999.7")
    expect(refused(lambda: motion.stop((0.0, 6999.2, 0.0), **limits), motion.TrajectoryDuration),
           "a stop of 7000.2 s is accepted")


def bits(rng, count):
    """Memory that no call wrote: every answer is an answer or an error, and an error changes nothing."""
    seen = Counter()
    controller = motion.Controller(0.01)
    size = ctypes.sizeof(controller._raw)
    special = [0.0, -0.0, 1.0, 1e-3, 5e-324, 1e308, math.inf, math.nan]
    for _ in range(count):
        ctypes.memmove(ctypes.byref(controller._raw), rng.randbytes(size), size)
        head, one = controller._raw.head, one_of(controller)
        head.mode, head.size, one.joint.mode, one.joint.control = rng.randrange(5), rng.choice((1, 1, 1, 0, 2)), rng.choice((0, 0, 0, 5)), rng.randrange(3)
        own(controller).row = rng.randrange(8)
        if rng.random() < 0.7:  # a motion of its own, whose other words are zeros
            one.motion.shared, one.motion.spare = 0, 0
            for n in range(14, len(one.motion.words)):
                one.motion.words[n] = 0
        head.whole = rng.randrange(3)
        one.passed_low, one.passed_high = rng.choice(((0, 0), (0, 0), (5, 2 ** 64 - 1), (rng.getrandbits(64), 0)))
        one.count = rng.choice((0, 5, 2 ** 53 - 1, 2 ** 64 - 1))
        head.cycle = rng.choice((*special, 0.01))
        before = memory(controller)

        def value():
            return rng.choice(special) if rng.random() < 0.5 else rng.uniform(-2, 2)
        call = rng.choice((
            lambda: controller.update((value(), value(), value()), (value(), value(), value()), value(), value(), value()),
            lambda: controller.stop(value(), value(), value()), controller.release))
        try:
            call()
            seen["answered"] += 1
        except motion.Error:
            seen["refused"] += 1
            expect(memory(controller) == before, "an error changes the memory")
    return seen


ONE = 0x3FF0 << 48
QUARTER = 0x3FD0 << 48
# From 2 back at the speed 1 with the jerk 1, 0 and 1: 2 s, to the place 1 exactly.
SETTLED = [1, 0x4000 << 48, 0xBFF0 << 48, 0, 0, 0, 0, ONE, 0, ONE, 0, ONE, 0, 0] + [0] * 27
# A joint of a group with a jerk limit in velocity control, for 1 s: to the acceleration 1/4 and back, with 0.5 s between, less 2^-100 s for the
# acceleration -2^-100 that its reference begins with. The numbers of a joint of a group come after the 14 of a motion of its own.
HOLD = [0] * 14 + [1, ONE, ONE, *[0] * 7, QUARTER, *[0] * 11, 0xB9B0 << 48, 0, 0, ONE, ONE]


def moved(words, spare=0):
    """The motion of these words, as C holds it."""
    move = motion._Move(shared=not any(words[:14]), spare=spare)
    move.words[:] = words
    return move


def held(words, cycle, count, state, spare=0):
    """A controller that has followed the motion of these words for so many cycles, and the call that asks it for the next one."""
    controller = motion.Controller(cycle)
    given = dict(target=(1.0, 0.0, 0.0), v_max=1.0, a_max=1.0, j_max=1.0)
    controller.update(state, **given)
    one_of(controller).motion = moved(words, spare)
    one_of(controller).count = count
    one_of(controller).joint.current = motion._State(*state)
    return controller, lambda: controller.update(state, **given)


def spare_words():
    """A cycle takes or refuses the words of a motion as a sample does, whichever word is damaged, on the way and after the end, with the same bits.
    It also refuses a word in the half that the motion does not use."""
    seen = Counter()
    for words in (SETTLED, HOLD):
        for place in range(-1, 2 * len(words)):
            for change in (1, 0x7FF80000, 0x80000000):
                bad = list(words)
                if place >= 0:
                    bad[place // 2] ^= change << 32 * (place % 2)
                move = moved(words)
                move.words[:] = bad
                for cycle, count in ((0.25, 1), (0.25, 7), (1.0, 2)):
                    t = (count + 1) * cycle
                    state = motion._State()
                    code = motion._function("motion_move_sample")(ctypes.byref(move), t, ctypes.byref(state))
                    controller, call = held(words, cycle, count, (0.5, 0.0, 0.0))
                    one_of(controller).motion = move
                    before = memory(controller)
                    if code or any(bad[14:] if any(words[:14]) else bad[:14]):
                        expect(refused(call), f"damaged word {place // 2}: a cycle answers")
                        expect(memory(controller) == before, "a refused cycle changes the memory")
                        seen["refused"] += 1
                        continue
                    output, turn = call(), ctypes.c_double()
                    expect(not output.new_calculation, "a cycle that should follow plans")
                    expect(bytes(one_of(controller).joint.current) == bytes(state), f"damaged word {place // 2}: a cycle is not the sample")
                    code = motion._function("motion_move_jerk")(ctypes.byref(move), t, ctypes.byref(turn))
                    expect(code == 0, f"damaged word {place // 2}: a cycle has a jerk and the motion has none")
                    expect(bytes(turn) == bytes(ctypes.c_double(output.jerk)), f"damaged word {place // 2}: another jerk")
                    seen["answered"] += 1
    expect(min(seen["refused"], seen["answered"]) > 100, f"too few damaged motions: {seen}")
    for words in (SETTLED, HOLD):
        for cycle, count in ((0.25, 0), (0.25, 1), (0.25, 9), (1.0, 2), (1.0, 3)):
            held(words, cycle, count, (0.5, 0.0, 0.0))[1]()
            controller, call = held(words, cycle, count, (0.5, 0.0, 0.0), spare=1)
            before = memory(controller)
            expect(refused(call), "a word set in motion.spare is accepted")
            expect(memory(controller) == before, "a refused cycle changes the memory")


def at_rest():
    """After the end of a motion whose place is exact only in the sum, every cycle gives it again."""
    for count in (2, 3, 4):
        output = held(SETTLED, 1.0, count, (1.0, 0.0, 0.0))[1]()
        expect(output == motion.Output(motion.State(1.0, 0.0, 0.0), True, False, count + 1.0, 0.0), f"{output} at {count + 1} s")


def main():
    rng = random.Random(20261224)
    seen, numbers = Counter(), Counter()
    for name, kind, c in check_library.cases():
        numbers[kind] += 1
        if numbers[kind] > PER_KIND:
            continue
        try:
            motion.plan(**c)
        except motion.Error:
            seen["refused by plan"] += 1
            continue
        follow(name, c)
        seen["loops"] += 1
        seen["with a timing: " + one_timing(name, c, rng)] += 1
        seen["target changed: " + replan(name, c, rng)] += 1
        seen["stops, " + brake(name, c, rng)] += 1
    untouched()
    spare_words()
    at_rest()
    failing_sensor()
    slowing()
    ignored()
    refusals()
    long_stops()
    another_cycle()
    timing_limits()
    long_ago()
    timing_rules()
    seen.update({f"random memory {key}": n for key, n in bits(rng, 3000).items()})
    print("controller:", ", ".join(f"{n} {key}" for key, n in sorted(seen.items())))
    expect(seen["loops"] >= 150 and seen["stops, within the limits"] >= 40, "too few cases ran")


if __name__ == "__main__":
    main()
