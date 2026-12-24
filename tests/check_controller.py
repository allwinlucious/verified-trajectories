"""Tests the controller and the protective stop of the shared library, through python/motion.

    docker compose run --rm rattle python3 tests/check_controller.py

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. The rules are those of "The
online loop" and "The controller" in spec/library-and-online-loop.md. Times that are compared
exactly use a cycle time that is a power of two, so that k * cycle is a binary64 number.
"""
import ctypes
import math
import mmap
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_library  # noqa: E402  (it adds python/ to the path)
import motion  # noqa: E402

ROOM = 1 + 2e-12
PER_KIND = 25  # loops for each kind of check_library's cases


def memory(controller):
    return ctypes.string_at(ctypes.byref(controller._raw), ctypes.sizeof(controller._raw))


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
    """Whether brake takes the state: its limits hold, and the acceleration can end in time."""
    v, a, j = c["v_max"], c["a_max"], c["j_max"]
    return (not math.isinf(j) and abs(state.v) <= v and abs(state.a) <= a
            and state.a ** 2 <= 2 * j * (v - abs(state.v)) * (1 - 1e-12))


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
    if abs(state.a) > c["a_max"] and not math.isinf(c["j_max"]):
        return "past a_max"
    cycle = 2.0 ** -10
    controller._raw.cycle = cycle
    controller.stop(**limits)
    stop = motion.stop(state, **limits)
    v, a, j = c["v_max"], c["a_max"], c["j_max"]
    if within:
        expect(stop.duration <= (v / a + 2 * a / j) * (1 + 1e-15), f"{name}: a stop of {stop.duration} s")
    steps = 40
    cycle = controller._raw.cycle = cycle_for(stop.duration, steps)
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
        expect(abs(state.a) <= (a if within else a * ROOM), f"{name}: acceleration {state.a} in a stop")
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


def untouched():
    """During a stop the C function does not read its input either: here that would end this process."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.restype = ctypes.c_void_p
    libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t] + [ctypes.c_int] * 3 + [ctypes.c_long]
    page = libc.mmap(None, mmap.PAGESIZE, 0, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS, -1, 0)  # 0: no access
    expect(page not in (None, ctypes.c_void_p(-1).value), "no page without access")
    controller = motion.Controller(0.01)
    controller.update((0.0, 0.5, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 8.0)
    controller.stop(1.0, 1.0, 8.0)
    twin = motion.Controller(0.01)
    ctypes.memmove(ctypes.byref(twin._raw), memory(controller), ctypes.sizeof(twin._raw))
    out = motion.controller._Output()
    motion._call("motion_controller_update", ctypes.byref(controller._raw), ctypes.c_void_p(page), ctypes.byref(out))
    expect((out.state.p, out.state.v, out.state.a) == tuple(twin.update(None, None, None, None).state),
           "a stop depends on its input")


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
    expect(refused(lambda: controller.update(**dict(c, v_max=0.0))), "v_max = 0 is accepted")
    expect(refused(lambda: controller.update(**dict(c, target=(1e6, 0.0, 0.0))), motion.TrajectoryDuration),
           "a motion of 1e6 s is accepted")
    expect(memory(controller) == before, "a refused call changes the memory")
    controller.update(**c)
    before = memory(controller)
    state = controller._raw.current
    for place in range(3):
        for wrong in (math.nan, math.inf, -math.inf, -1.0, 0.0, -0.0, 5e-324, math.nextafter(1e-6, 0), 1e9):
            limits = [1.0, 1.0, 1.0]
            limits[place] = wrong
            if place == 2 and wrong == math.inf:
                continue  # no jerk limit
            expect(refused(lambda: controller.stop(*limits)), f"a stop under {limits} is accepted")
            expect(refused(lambda: motion.stop((state.p, state.v, state.a), *limits)), f"stop accepts {limits}")
            expect(memory(controller) == before, "a refused stop changes the memory")
    # Without a stop, an update without a meaningful input is an error that says what is wrong, and changes nothing.
    for wrong in (dict(control="bad"), dict(current=None), dict(target=(1.0,)), dict(v_max="fast")):
        expect(refused(lambda: controller.update(**dict(c, **wrong))), f"an update with {wrong} is accepted")
        expect(memory(controller) == before, "a refused update changes the memory")
    controller.release()
    expect(memory(controller) == before, "release changes a controller that is not stopping")
    # The count ends at 2^53, long before it could wrap.
    state = controller._raw.current
    controller._raw.count = 2 ** 53 - 1
    controller.update(**dict(c, current=(state.p, state.v, state.a)))
    before = memory(controller)
    expect(refused(lambda: controller.update(**dict(c, current=(state.p, state.v, state.a)))),
           "2^53 + 1 cycles are accepted")
    expect(memory(controller) == before, "a refused cycle changes the memory")

    # A held motion whose words are not a trajectory is refused, also by a stop that is under way.
    controller.stop(1.0, 1.0, 1.0)
    whole = memory(controller)
    for place, word in ((9, 0x7FF0 << 48), (0, 0x7FF8 << 48), (6, 0), ("row", 7), ("flip", 2)):
        trajectory = controller._raw.trajectory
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
        controller._raw.mode, controller._raw.control = rng.randrange(5), rng.randrange(3)
        controller._raw.trajectory.row = rng.randrange(8)
        controller._raw.count = rng.choice((0, 5, 2 ** 53 - 1, 2 ** 64 - 1))
        controller._raw.cycle = rng.choice((*special, 0.01))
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
        seen["target changed: " + replan(name, c, rng)] += 1
        seen["stops, " + brake(name, c, rng)] += 1
    untouched()
    ignored()
    refusals()
    long_stops()
    seen.update({f"random memory {key}": n for key, n in bits(rng, 3000).items()})
    print("controller:", ", ".join(f"{n} {key}" for key, n in sorted(seen.items())))
    expect(seen["loops"] >= 150 and seen["stops, within the limits"] >= 40, "too few cases ran")


if __name__ == "__main__":
    main()
