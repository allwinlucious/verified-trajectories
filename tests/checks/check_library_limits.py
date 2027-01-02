"""Infinite and zero limits, and limits that differ by direction, through the shared library and python/motion:
spec/motion.md, "a missing limit is no limit", "a zero limit holds still" and "the library takes limits per direction".

    docker compose run --rm rattle python3 tests/checks/check_library_limits.py
    docker compose run --rm rattle python3 tests/checks/check_library_limits.py edges SEED
    docker compose run --rm rattle python3 tests/checks/check_library_limits.py times      how long groups with limits per direction take to plan

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. Five parts:

- plans: every case of tests/checks/check_unlimited.py and more, as an input of `motion_plan`. The kind of the answer, the least time and
  the end are decided in exact fractions from the input alone (`open_verdict` in stress_library.py); samples are compared with
  the exact state; `check` has a reason exactly for InvalidInput and for a start outside the limits, which `plan` recovers from.
- loops: replan and the controller follow such motions to their targets, and a changed limit gives a new motion or an error.
- stops: the protective stop, with each limit infinite or zero; and from the edges of what can stop within the limits, where each stop has the words of its
  formula, worked out again in exact fractions, and those break no promise.
- joints: joints with such limits next to others.
- directions: limits that differ by direction. Which rule an input breaks and which limits apply to it is worked out a second time here, in exact
  fractions. The words of every motion and of every stop go through the exact checks of the two solvers: each limit by itself, the target and the
  least time. A loop follows changing targets and stops. Joints that arrive together with such limits, on a line too, with a minimum duration and
  whole cycles: no shorter duration is possible by the exact tables of check_durations.py, and each keeps each limit.
"""
import bisect
import copy
import math
import multiprocessing
import os
import random
import struct
import sys
import time
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random"))
import check_durations as durations  # noqa: E402
import check_fast  # noqa: E402
import check_fast_sided as judge  # noqa: E402
import check_group_queries as questions  # noqa: E402
import check_position_jerk_directional as position  # noqa: E402
import check_reasons as rules  # noqa: E402
import check_recovery as recovery  # noqa: E402
import check_unlimited as layer  # noqa: E402
import check_velocity_directional as velocity  # noqa: E402
import common  # noqa: E402
import motion  # noqa: E402
import stress_library as model  # noqa: E402
from motion import Joint  # noqa: E402

INF, NAN = math.inf, math.nan
ERRORS = {"ErrorInvalidInput": motion.InvalidInput, "ErrorTrajectoryDuration": motion.TrajectoryDuration, layer.STUCK: motion.NoMotion,
          layer.OPEN: motion.Unbounded, layer.RANGE: motion.LimitRange}
PATH = os.environ.get("MOTION_LIBRARY") or str(Path(__file__).resolve().parents[2] / "build" / "libmotion.so")


def require(claim, *what):
    if not claim:
        raise ValueError(f"{what}")


def as_long(stop, plan):
    """Whether a plan to rest is as long as the stop, which is exact: longer by the tolerance on the time at most. It may be a little shorter, since it
    may end within the errors of the table."""
    return plan <= stop*(1 + 2.**-38) + 2.**-40 and stop <= plan*(1 + 1e-6) + 2.**-40


def arguments(case):
    control, p0, v0, a0, pf, vf, af, v, a, j = case
    return dict(current=(p0, v0, a0), target=(pf, vf, af), v_max=v, a_max=a, j_max=j, control=control)


def attempt(call):
    try:
        return call()
    except motion.Error as error:
        return error


def answer(got):
    """An answer to compare: the bits of a motion, or the error and its reason."""
    return bytes(got._raw) if isinstance(got, motion.Trajectory) else (type(got), repr(getattr(got, "reason", None)))


def both_ways(call, given, got):
    """The same limits written out for both directions change no bit of an answer, and no reason of a refusal, but where an upper
    limit is negative: a positive lower one always differs."""
    other = attempt(lambda: call(**given, v_min=-given["v_max"], a_min=-given["a_max"]))
    require(type(other) is type(got), "-v_max and -a_max", given, got, other)
    if isinstance(got, motion.Trajectory):
        require(bytes(other._raw) == bytes(got._raw), "other bits with -v_max and -a_max", given)
    elif getattr(got, "reason", None) and not (given["a_max"] < 0 or given.get("control") != "velocity" and given["v_max"] < 0):
        require(repr(other.reason) == repr(got.reason), "another reason with -v_max and -a_max", given, got, other)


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
        both_ways(motion.plan, arguments(case), got)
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
    state = motion.State(*[getattr(controller._raw.place[0].now.joint.current, x) for x in "pva"])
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
        both_ways(motion.stop, dict(current=state, v_max=v, a_max=a, j_max=j), own)
        code, raw, _ = library.plan(case)
        if model.extended(case):
            status, _, _, T = model.verdict(case, code, raw)
            require(type(own) is (motion.Trajectory if status in ("ok", "recovered") else ERRORS[status]), "a stop", case, own)
            if status == "ok":
                require(as_long(own.duration, library.duration(raw)[1]), "a stop that is not as long as the plan to rest", case)
        else:                                              # only the speed limit is infinite or zero, and a stop may pass it
            require(code == 0 and isinstance(own, motion.Trajectory), "a stop", case, own)
            require(abs(own.duration - library.duration(raw)[1]) <= 1e-9*own.duration, "not the fastest stop", case)
            status = "ok, the speed limit alone"
        controller = motion.Controller(0.01)
        commanded(controller, motion._State(*state))
        before = bytes(controller._raw)
        through = attempt(lambda: controller.stop(*limits))
        require(isinstance(through, motion.Error) == isinstance(own, motion.Error), "the controller's stop", case, through)
        require(not isinstance(through, motion.Error) or type(through) is type(own) and bytes(controller._raw) == before, case, through)
        seen[status] += 1
    require(all(seen[x] for x in ("ok", "ok, the speed limit alone", layer.STUCK, layer.OPEN)), "a kind of stop was not met", seen)
    return seen


def commanded(controller, state):
    """As if this state were the last one commanded."""
    head, place = controller._raw.head, controller._raw.place[0]
    head.mode, head.size, place.now.joint.current = 1, 1, state


def largest(holds):
    """The largest finite binary64 number from 0 on for which it holds; it holds for 0."""
    low, high = 0, 0x7FF0000000000000
    while high - low > 1:
        half = (low + high)//2
        low, high = (half, high) if holds(Q(struct.unpack("<d", struct.pack("<Q", half))[0])) else (low, half)
    return Q(struct.unpack("<d", struct.pack("<Q", low))[0])


def least_stop(v, a, up, down, j):
    """The stop by its formula, for a joint that is pushed up: x is half the square of the peak that the least stop has without a limit."""
    x = a*a/2 - j*v
    peak = min(up, largest(lambda p: p*p <= x)) if up*up > x else up
    ramp = largest(lambda t: j*t <= peak - a)
    top = a + j*ramp
    return ramp, largest(lambda t: up*j*t <= x - up*up) if peak == up else Q(0), largest(lambda t: j*t <= max(top, 0))


def longer_than(v, a, up, j, whole):
    """Whether the least stop of such a joint takes less than the time `whole`."""
    x = a*a/2 - j*v
    return j*whole*up > x + up*up - a*up if up*up <= x else j*whole + a > 0 and (j*whole + a)**2 > 4*x


def judged_stop(v, a, up, down, low, high, j, words):
    """What such a stop breaks: a limit at any time, the end at rest, or the least time. All in exact fractions. A speed that is not limited is None.
    Where nothing limits the acceleration, the end is held against the accelerations of the stop itself."""
    t0, t1, t2 = words
    top, last = a + j*t0, a + j*t0 - j*t2
    one = v + (top*top - a*a)/(2*j)
    two = one + top*t1
    end = two + (top*top - last*last)/(2*j)
    turns = [one - top*abs(top)/(2*j) if top < 0 else one, end + last*abs(last)/(2*j)] + ([v - a*a/(2*j)] if a < 0 < top else [])
    size = abs(a) + abs(top) + Q(1, 2**20) if up == down == MOST else max(up, down)
    whole, trace = t0 + t1 + t2, size/2**1000
    if not all(-down <= x <= up for x in (top, last)):
        yield "the acceleration"
    if low is not None and not all(-low <= x <= high for x in (one, two, end, *turns)):
        yield "the speed"
    if abs(last) > 4*size/2**53 + trace or abs(end) > 8*size*whole/2**53 + trace:
        yield "the end"
    own = max(abs(a), abs(top))
    if abs(last) > 4*own/2**53 + Q(1, 2**1040) or abs(end) > 16*own*whole/2**53 + (own + whole + 1)/2**500:
        yield "the end, next to its own size"
    if longer_than(v, a, up, j, whole):
        yield "the time"


def eased(x, limit, other):
    """The limit for a start of the size x, which may be past it by 10^-12 of the larger of the two."""
    return x if limit < x and x*10**12 <= limit*10**12 + max(limit, other) else limit


VAST = math.nextafter(1e9, 0)     # the largest limit
MOST = Q(10**9)                   # stands in for a limit that is not there


def toward(x):
    """x rounded toward 0."""
    y = float(x)
    return math.nextafter(y, 0.0) if abs(Q(y)) > abs(x) else y


def shed(v, a, limit, j):
    """The time in which an acceleration past its limit is back at it, and the speed and the acceleration then. The way back takes this time rounded toward 0,
    and its end is rounded toward 0 as well, so there is one state."""
    v, a, limit, j, sign = Q(v), Q(a), Q(limit), Q(j), 1 if a > 0 else -1
    lead = (abs(a) - limit)/j
    t = Q(toward(lead))
    return lead, (toward(v + a*t - sign*j*t*t/2), sign*min(toward(abs(a) - j*t), float(limit)))


def too_long(v, a, limit, j):
    """Whether the least stop from this end of a way back takes more than 7000 s."""
    v, a, limit, j = Q(v), Q(a), Q(limit), Q(j)
    v, a = (-v, -a) if 2*j*v + a*abs(a) > 0 else (v, a)
    return not longer_than(v, a, limit, j, Q(7000)) and sum(least_stop(v, a, limit, limit, j)) > 7000


def led(got, v, a, limit, j, lead, then, case):
    """The motion begins with that way back, and all of it takes both parts."""
    words = struct.unpack("<5d", struct.pack("<5Q", *(tuple(got._raw.words)[i] for i in (1, 2, 8, 9, 10))))
    u, size = Q(1, 2**53), abs(Q(a)) + Q(limit)
    require(got.sample(0.0) == (0.0, v, a), "another start", case)
    require(lead <= Q(got.recovery) + 4*u*lead and Q(got.recovery) <= lead*(1 + 8*u) + Q(1, 2**1070), "the way back takes another time", case, got.recovery, float(lead))
    least = lead + sum(map(Q, words[2:]))
    require(abs(Q(got.duration) - least) <= 8*u*least, "the parts do not add up", case, got.duration, float(least))
    require(words[:2] == then, "the stop starts from another state", case, words, then)
    for k in (1, 2, 3):
        t = got.recovery*k/4
        require(abs(Q(got.sample(t).a) - Q(a) + Q(j)*Q(t)*(1 if a > 0 else -1)) <= 8*u*size, "the way back is not at the full jerk", case, t)


def exact_stops(rng, count):
    """Stops from the edges of what can stop within the limits, equal or per direction and up to 10^15 times apart, from an acceleration that is past
    them by a rounding, and without a limit of the acceleration: each is answered, with the words of the formula, which breaks nothing. From one that
    is farther past, that is the stop after the way back."""
    seen, changes = Counter(), 0
    limit = lambda: rng.choice((1e-6, 1e-3, 1.0, 3.0, 1e3, VAST, 10**rng.uniform(-6, 8.99), 10**rng.uniform(-1, 2)))
    # Below: the least stop of the first takes just 7000 s, and the rounding of its first ramp must not make it longer.
    # The peak of the next three is the last number below 10^9, the one before it, and 10^9 itself, and the last four have a way back of about one second, two of them with a stop of 7000 s after it and one with a stop of the number before that.
    given = [("within", (-6999.0, -2.0, 1e4, 1e4, 2.0, 1.0, 5.0)), ("free", (-VAST, 0.0, 1e9 - 1, 1e9 - 1, INF, INF, VAST)),
             ("free", (-math.nextafter(VAST, 0), 0.0, 1e9 - 1, 1e9 - 1, INF, INF, math.nextafter(VAST, 0))), ("free", (-2e9, 0.0, 1.0, 1.0, INF, INF, 5e8)),
             ("far", (1.0, 2.0, 10.0, 10.0, 1.0, 1.0, 1.0)), ("far", (6996.0, 2.0, 1e4, 1e4, 1.0, 1.0, 1.0)),
             ("far", (6996.0, 1.9999999999999998, 1e4, 1e4, 1.0, 1.0, 1.0)), ("far", (6996.0, 2.0000000000000004, 1e4, 1e4, 1.0, 1.0, 1.0))]
    while seen.total() < count:
        kind, case = given.pop() if given else (rng.choice(("within", "within", "within", "past", "far", "free")), None)
        if case is None:
            v_hi, hi, j = limit(), limit(), limit()
            v_lo, lo = (v_hi, hi) if rng.random() < 0.5 else (limit(), limit())
            if kind == "free":
                hi = lo = INF
                a = rng.choice((-1, 1))*min(10**rng.uniform(-6, 10), VAST)*rng.choice((1, 1, 0))
            else:
                a = rng.choice((0.0, hi, -lo, rng.uniform(-lo, hi), rng.uniform(-lo, hi)*10**-rng.uniform(0, 20), 5e-324, -1e-310))
            if kind == "past":
                part = max(lo, hi)*rng.uniform(0, 9e-13)
                a = rng.choice((hi + part, -lo - part))
                if abs(a) >= 1e9:
                    continue  # no limit can be raised to that
            if kind == "far":
                lo = hi
                a = rng.choice((-1, 1))*hi*(1 + 10**rng.uniform(-11, 3))
        else:
            v, a, v_lo, v_hi, lo, hi, j = case
        gained = Q(a)*abs(Q(a))/(2*Q(j))
        if kind == "within" and case is None:
            low, high = max(-Q(v_lo), -Q(v_lo) - gained), min(Q(v_hi), Q(v_hi) - gained)
            if low > high:
                continue
            v = float(rng.choice((low, high, -gained + (high - low)*Q(rng.choice((0, 1e-30, 1e-16, -1e-16, 1e-8, -1e-12))), low + (high - low)*Q(rng.random()))))
            if not velocity.valid_stop((v, a, -v_lo, v_hi, -lo, hi, j)):
                continue
        elif case is None:
            v = rng.choice((-1, 1))*10**rng.uniform(-6, 12)
        below = {} if (v_lo, lo) == (v_hi, hi) else dict(v_min=-v_lo, a_min=-lo)
        # Half of them are changes to another speed, by `plan`. The start moves with the end, so what is left of the gap has its rounding.
        end = 0.0
        if kind != "far" and given == [] and rng.random() < 0.5:
            end = rng.choice((-1, 1))*rng.choice((abs(v), 10**rng.uniform(-6, 9), 10**rng.uniform(-300, 0)))
            if rng.random() < 0.2:
                v = -a*abs(a)/(2*j)     # there taking the acceleration away leads next to the target
            v += end
        case = (kind, v, a, end, v_lo, v_hi, lo, hi, j)
        if end:
            changes += 1
            got = attempt(lambda: motion.plan((0.0, v, a), (0.0, end, 0.0), v_hi, hi, j, control="velocity", **below))
            require(not isinstance(got, motion.Trajectory) or got.sample(got.duration + 1.0)[1:] == (end, 0.0), "another end", case)
        else:
            got = attempt(lambda: motion.stop((0.0, v, a), v_hi, hi, j, **below))
        if kind == "far":
            lead, then = shed(v, a, hi, j)
            if not isinstance(got, motion.Trajectory):
                require(type(got) is motion.TrajectoryDuration, case, got)
                require(lead > 7000 or too_long(*then, Q(hi), Q(j)), "a stop after a way back is refused, but one takes at most 7000 s", case)
                seen["too long"] += 1
                continue
            # The words of the stop start where the way back has ended.
            led(got, v, a, hi, j, lead, then, case)
            v, a = struct.unpack("<2d", struct.pack("<2Q", *tuple(got._raw.words)[1:3]))
            require(abs(a) <= hi, "a stop starts past its limit", case, a)
        most, least = (MOST, MOST) if kind == "free" else (eased(Q(a), Q(hi), Q(lo)), eased(-Q(a), Q(lo), Q(hi)))
        gap = Q(v) - Q(end)
        turned = 2*Q(j)*gap + Q(a)*abs(Q(a)) > 0
        start = (-gap, -Q(a), Q(least), Q(most)) if turned else (gap, Q(a), Q(most), Q(least))
        words = least_stop(*start, Q(j))
        if kind == "free" and start[1]**2/2 - Q(j)*start[0] >= MOST**2:
            require(type(got) is motion.LimitRange, "a stop that needs more than any number for a limit", case, got)
            seen["too much"] += 1
            continue
        if sum(words) > 7000:
            require(type(got) is motion.TrajectoryDuration, "a stop of more than 7000 s", case, got)
            require(not longer_than(*start[:3], Q(j), Q(7000)), "a stop of at most 7000 s is refused", case)
            seen["too long"] += 1
            continue
        require(isinstance(got, motion.Trajectory), "a stop is refused", case, got)
        found = tuple(struct.unpack("<3d", struct.pack("<3Q", *tuple(got._raw.words)[8:11])))
        require(tuple(map(Q, found)) == words, "not the stop of the formula", case, found)
        if end:
            # One that ends beside the target, within the errors next to its own size, is not shorter by more than a share of 10^-7, and 2*10^-15
            # for each time that one limit of the acceleration is the other.
            whole, own = sum(words), max(abs(start[1]), abs(start[1] + Q(j)*words[0]))
            share = Q(1, 10**7) + Q(2, 10**15)*max(start[2:])/min(start[2:])
            for miss in (-1, 1):
                beside = start[0] + miss*16*own*whole/2**53
                least = least_stop(beside, *start[1:], Q(j)) if 2*Q(j)*beside + start[1]*abs(start[1]) <= 0 else least_stop(-beside, -start[1], start[3], start[2], Q(j))
                require(whole*(1 - share) <= sum(least) + Q(1, 2**40), "a motion beside the target is much shorter", case, float(whole), float(sum(least)))
        speeds = (None, None) if kind != "within" or end else (v_hi, v_lo) if turned else (v_lo, v_hi)
        broken = list(judged_stop(*start, *speeds, Q(j), words))
        require(not broken, "a stop breaks", broken, case)
        seen[{"within": "limits per direction" if below else "equal limits", "past": "past a limit by a rounding", "far": "after a way back", "free": "no limit of the acceleration"}[kind]] += 1
    require(len(seen) == 7 and changes > count/4, "a kind of stop was not met", seen, changes)
    # The judge sees a stop that is an ulp too long, too short to come to rest, and pushed past the limit.
    start, wide = (Q(-1), Q(0), Q(2), Q(2)), (Q(4), Q(4), Q(10))
    good = least_stop(*start, Q(10))
    for wrong, name in (((good[0], good[1] + Q(1, 2**50), good[2]), "the time"), ((good[0], good[1]/2, good[2]), "the end"), ((2*good[0], good[1], 2*good[2]), "the acceleration")):
        require(name in judged_stop(*start, *wide, wrong) and not list(judged_stop(*start, *wide, good)), "the judge misses", name)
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
                require(got[0].duration == got[1].duration and max(times)*(1 - 1e-14) <= got[0].duration <= max(times)*(1 + 2**-38) + 2**-40, limits, got)
    for column, value, rule in ((2, -1.0, 4), (3, NAN, 5), (1, NAN, 10)):  # a wrong value beside an infinite limit
        call = [[0, 0], [1, 1], [INF, 1], [1, 1], [1, 1]]
        call[column][1] = value
        reason, error = motion.check_axes(*call), attempt(lambda: motion.plan_axes(*call))
        require((reason.rule, reason.joint) == (rule, 1) and type(error) is motion.InvalidInput and error.reason.rule == rule and error.joint == 1, call, reason, error)


# ---- Limits that differ by direction

HAIR = Q(1, 10**12)


def sizes(c):
    """The limits as (upper, lower) sizes in exact numbers, for the speed and for the acceleration. No lower limit means the upper one."""
    pair = lambda x: tuple(map(Q, (c[f"{x}_max"], -c[f"{x}_min"] if c[f"{x}_min"] else c[f"{x}_max"])))  # noqa: E731
    return pair("v") if c["control"] == "position" else (Q(1), Q(1)), pair("a")    # velocity control reads no speed limit


def read_sizes(c):
    """The names of the pairs of limits that are read, each with whether its two differ."""
    return {x: bool(c[f"{x}_min"]) and c[f"{x}_min"] != -c[f"{x}_max"] for x in ("va" if c["control"] == "position" else "a")}


def raised(x, pair, given):
    """The limits `pair` with the one on the side of x raised to it, if x is past the given one by at most a part of the larger one."""
    room = HAIR * max(given)
    return tuple(size if not size < y <= own + room else y for size, own, y in zip(pair, given, (Q(x), -Q(x))))


def applying(c):
    """The limits that apply to the current state."""
    fast, hard = sizes(c)
    _, v0, a0 = c["current"]
    pair = raised(v0, fast, fast)
    settled = Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(c["j_max"]))
    room, sides = HAIR * max(fast), []
    for size, own, y in zip(pair, fast, (settled, -settled)):
        sides.append(Q(rules.rounded_up(y)) if size < y <= own + room else size)
    return tuple(sides), raised(a0, hard, hard)


def broken(c):
    """The first rule that an input with such limits breaks, and the limit or the number that it is about, or None."""
    placed, j = c["control"] == "position", c["j_max"]
    (p0, v0, a0), (pf, vf, af) = c["current"], c["target"]
    for x, rule in (("v", rules.SPEED), ("a", rules.ACCELERATION)):
        hi, lo = c[f"{x}_max"], c[f"{x}_min"]
        if (placed or x == "a") and not (rules.is_limit(hi) and (not lo or rules.is_limit(-lo))):
            return rule, lo if rules.is_limit(hi) else hi
    if not rules.is_limit(j):
        return rules.JERK, j
    for rule, x, read in ((rules.P0, p0, True), (rules.V0, v0, True), (rules.A0, a0, True), (rules.PF, pf, placed), (rules.VF, vf, True), (rules.AF, af, True)):
        if read and not math.isfinite(x):
            return rule, x
    within = lambda x, pair: -pair[1] <= Q(x) <= pair[0]  # noqa: E731
    given = sizes(c)
    if placed and not within(vf, given[0]):
        return rules.VF_PAST, vf
    if not within(af, given[1]):
        return rules.AF_PAST, af
    fast, hard = applying(c)
    top = lambda pair: max(pair) < 10**9  # noqa: E731
    if placed and not (top(raised(v0, given[0], given[0])) and within(v0, raised(v0, given[0], given[0]))):
        return rules.V0_PAST, v0
    if not (top(hard) and within(a0, hard)):
        return rules.A0_PAST, a0
    for rule, v, a in ((rules.STOP, v0, a0), (rules.REACH, vf, -af)):
        if placed and not (top(fast) and within(Q(v) + Q(a)*abs(Q(a))/(2*Q(j)), fast)):
            return rule, v
    return None


def sided_inputs(count, seed):
    rng = random.Random(seed)
    for _, (d, u, b, w, f, lo, hi, n, p, j) in position.cases(count, seed):
        if not lo or not n:                                # Python refuses a lower limit of 0
            continue
        p0 = rng.choice((0.0, 0.0, rng.uniform(-10, 10)))
        yield dict(current=(p0, u, b), target=(p0 + d, w, f), v_max=hi, a_max=p, j_max=j, control="position", v_min=lo, a_min=n)
    for _, (v0, a0, vf, af, lo, hi, j) in velocity.cases(count//2, seed):
        if not lo:
            continue
        yield dict(current=(rng.uniform(-3, 3), v0, a0), target=(NAN, vf, af), v_max=NAN, a_max=hi, j_max=j, control="velocity", v_min=NAN, a_min=lo)
    # Next to the limits: the state, and the speed that is left without the acceleration.
    for _ in range(count):
        hi, lo, p, n, j = (10**rng.uniform(-1, 1.5) for _ in range(5))
        past = 1 + rng.choice((0, 5e-13, 9.9e-13, 1.1e-12, 1e-9)) * rng.choice((1, max(hi, lo)/min(hi, lo)))
        side = rng.choice((1, -1))
        a0 = rng.choice((0.0, side*(p if side > 0 else n)*rng.uniform(0, 1), side*(p if side > 0 else n)*past))
        v0 = side*(hi if side > 0 else lo)*past - rng.choice((0, 1))*a0*abs(a0)/(2*j)
        yield dict(current=(0.0, v0, a0), target=(rng.uniform(-9, 9), rng.uniform(-lo, hi)/4, 0.0), v_max=hi, a_max=p, j_max=j,
                   control=rng.choice(("position", "position", "velocity")), v_min=-lo, a_min=rng.choice((-n, None, -p)))
    # From 6999.5 s to 7000 s, and just above.
    for way in (6997.5, 6997.999, 6997.9999999, 6998.0 - 2.0**-37, 6998.0, 6998.0000001, 6998.5):
        for side in (1, -1):
            yield dict(current=(0.0, 0.0, 0.0), target=(side*way, 0.0, 0.0), v_max=1.0 if side > 0 else 0.5, a_max=1.0, j_max=1.0, control="position",
                       v_min=-0.5 if side > 0 else -1.0, a_min=-1.0)
    good = dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.0, 0.0), v_max=2.0, a_max=3.0, j_max=30.0, control="position", v_min=-1.0, a_min=-5.0)
    for name in ("v_max", "a_max", "j_max", "v_min", "a_min"):
        for x in (0.0, INF, -INF, NAN, 1.0, -1.0, 9e-7, -9e-7, 1e-6, -1e-6, 1e9, -1e9):
            if x or not name.endswith("min"):
                yield {**good, name: x}
                yield {**good, name: x, "control": "velocity"}
    for place in range(3):
        for x in (INF, NAN, 1e300, -1e300):
            for which in ("current", "target"):
                yield {**good, which: tuple(x if i == place else y for i, y in enumerate(good[which]))}


def one_input(job):
    """(status, None) if the library answers this input rightly, else (None, why)."""
    try:
        return directed(job), None
    except (ValueError, ArithmeticError) as error:
        return None, f"{job}: {error}"


def directed(c):
    if not any(read_sizes(c).values()):
        alone = {name: x for name, x in c.items() if name not in ("v_min", "a_min")}
        got = attempt(lambda: motion.plan(**alone))
        both_ways(motion.plan, alone, got)
        if c["control"] == "velocity":                     # its speed limits may differ, and are not read
            require(answer(attempt(lambda: motion.plan(**c))) == answer(got), "a speed limit that is not read", c, got)
        return "the same limits in both directions"
    placed = c["control"] == "position"
    expected, reason, got = broken(c), motion.check(**c), attempt(lambda: motion.plan(**c))
    named = reason and (reason.rule, reason.value)
    require(rules.same(named and named[1], expected and expected[1]) if named and expected and named[0] == expected[0] else named == expected,
            "the reason", expected, reason)
    if expected and expected[0] in (rules.V0_PAST, rules.A0_PAST, rules.STOP):
        if placed:
            check_position_return(c, got)
        else:
            check_return(c["current"], c, got)
        return f"rule {expected[0]}"
    if expected:
        require(type(got) is motion.InvalidInput and got.reason.rule == expected[0], "a wrong input", got)
        return f"rule {expected[0]}"
    require(isinstance(got, (motion.Trajectory, motion.TrajectoryDuration)), got)
    fast, hard = applying(c)
    (p0, v0, a0), (pf, vf, af), j = c["current"], c["target"], c["j_max"]
    lo, hi, n, p = map(float, (-fast[1], fast[0], -hard[1], hard[0]))
    asks = ("sided", (Q(pf) - Q(p0), v0, a0, vf, af, lo, hi, n, p, j)) if placed else ("band", (v0, vf, a0, af, n, p, j))
    if isinstance(got, motion.TrajectoryDuration) and placed and a0 == af == 0 and 0 < max(abs(v0), abs(vf)) <= 2.0**-43*max(hi, -lo):
        return "refused between two speeds that count as 0"
    quickest(asks, got)
    if not isinstance(got, motion.Trajectory):
        return f"{c['control']} too long"
    samples(c, got)
    replayed(c, got, lo, hi, n, p)
    return c["control"]


def numbers(got):
    """The words of the main part, as numbers."""
    return struct.unpack("<13d", bytes(got._raw)[8:112])


def replayed(c, got, lo, hi, n, p, speed=None):
    """Raises ValueError unless the phases that the motion holds, followed in fractions, keep the limits at every instant and end at the target within
    the rows of the table for limits per direction. `speed` is a pair of limits that hold exactly."""
    (p0, v0, a0), (pf, vf, af), j, raw = c["current"], c["target"], c["j_max"], got._raw
    words, placed = numbers(got), c["control"] == "position"
    require(raw.row == (3 if placed else 1) and raw.flip <= 1 and raw.lead == 0, "not the row of its kind", c, raw.row)
    require(words[1:3] == (v0, a0) and (not placed or words[0] == p0), "another start", c, words)
    require(words[6] == j, "another jerk than the limit", c, words)
    q = judge.Request(0 if placed else 1, judge.State(p0, v0, a0), judge.State(pf if placed else p0, vf, af), judge.Limits(hi if placed else 1.0, p, j, lo if placed else -1.0, n))
    if placed:
        r = judge.Motion()
        r.flip, r.words[:] = raw.flip, words
        parts, broken = judge.phases(q, r), judge.fault(q, r)
        require(broken is None, "the phases break", broken, c, words)
    else:
        parts = [(Q(words[8 + i]), rate*Q(j)*(-1 if raw.flip else 1)) for i, rate in enumerate((1, 0, -1))]
        found = judge.follow(q, parts)
        require(found is not None, "a phase below 0", c, words)
        (_, v, a), (slowest, fastest), (least, most) = found
        whole, u, size = sum(t for t, _ in parts), Q(1, 2**53), Q(max(p, -n))
        room = 0 if af == 0 else 4*u*size
        require(Q(n) - room <= least and most <= Q(p) + room, "the phases pass an acceleration limit", c, words)
        missed = 0 if af == 0 else size*whole/2**48 + (abs(Q(v0)) + abs(Q(vf)))/2**49
        require(abs(a - Q(af)) <= 4*u*size and abs(v - Q(vf)) <= 8*u*size*whole + missed, "the phases do not end at the target", c, words)
        require(speed is None or speed[0] <= slowest and fastest <= speed[1], "the phases pass a speed limit", c, words)
    whole = sum(t for t, _ in parts)
    require(whole <= 7000 and abs(Q(got.duration) - whole) <= whole/2**52, "another duration than that of the phases", c, got.duration, float(whole))


def quickest(asks, got, share=Q(0)):
    """Raises ValueError if a motion is possible that is shorter by more than the tolerance and the share, or one where there is no answer."""
    if isinstance(got, motion.TrajectoryDuration):
        require(durations.possible_from([asks], Q(0), Q(7000)) is None, "refused, but a motion takes at most 7000 s", asks)
    else:
        require(durations.possible_from([asks], Q(0), sooner(got.duration)/(1 + share)) is None, "a shorter motion is possible", asks, got.duration)


def misled():
    """The replay sees a phase that is a 2^-30th longer, half of the jerk, a motion the other way round and a peak past its limit."""
    limits = dict(v_max=2.0, a_max=3.0, j_max=30.0, v_min=-1.0, a_min=-5.0)
    for control, places in (("position", (8, 9, 10, 11)), ("velocity", (8, 9, 10))):
        c = dict(current=(0.0, 0.0, 0.0), target=(1.0 if control == "position" else NAN, 0.0 if control == "position" else 1.5, 0.0), control=control, **limits)
        got = motion.plan(**c)
        replayed(c, got, -1.0, 2.0, -5.0, 3.0)
        for place, factor in [*((place, 1 + 2.0**-30) for place in places), (6, 0.5), (None, 1), (8, 1.5)]:
            raw = type(got._raw).from_buffer_copy(got._raw)
            if place is None:
                raw.flip ^= 1
            elif not numbers(got)[place]:
                continue
            else:
                raw.words[place] = struct.unpack("<Q", struct.pack("<d", numbers(got)[place]*factor))[0]
            try:
                replayed(c, motion.Trajectory(raw), -1.0, 2.0, -5.0, 3.0)
            except ValueError:
                continue
            raise ValueError(f"the replay misses a wrong word: {control}, {place}")

    # Reverse the ramp, shorten its hold or move the join by one word.
    c = dict(current=(0., 3., 0.), target=(0., 0., 0.), control="position", v_max=2., v_min=-1., a_max=2., a_min=-1., j_max=2.)
    got = motion.plan(**c)
    check_position_return(c, got)
    for field in ("down", "hold", "speed", "acceleration"):
        raw = type(got._raw).from_buffer_copy(got._raw)
        if field == "down":
            raw.down ^= 1
        elif field == "hold":
            raw.way[5] = 0
        else:
            raw.words[1 if field == "speed" else 2] -= 1
        try:
            check_position_return(c, motion.Trajectory(raw))
        except ValueError:
            continue
        raise ValueError(f"the replay accepts the wrong {field}")


def beside_its_own_size():
    """A joint that goes on at 1 m/s under a limit of 4096 m/s may miss its target by 2^-43 of that limit in a second, and not by more."""
    for miss, may in ((2.0**-31, True), (2.0**-30, False)):
        ask = asked(Joint((0.0, 1.0, 0.0), (1.0 + miss, 1.0, 0.0), 1.0, 2.0, 1.0, "position", "free", -4096.0, -1.0))
        require(possible_beside(ask, Q(1)) is may, "the room of a joint beside others", miss)


def samples(c, trajectory):
    """Each limit by itself, with the room that the spec gives it, in samples all over the motion."""
    for t in moments(trajectory):
        within(c, trajectory.sample(t), c["control"] == "position")
    pf, vf, af = c["target"]
    state = trajectory.sample(2*trajectory.duration + 1)       # the target is held from the end on
    require(state.a == af and (af != 0 or state.v == vf and (vf != 0 or c["control"] == "velocity" or state.p == pf)), "not at the target", state)


def within(c, state, speed=True):
    fast, hard = sizes(c)
    if speed:
        room = 2*Q(1, 10**11)*max(fast)
        require(-fast[1] - room <= Q(state.v) <= fast[0] + room, "past a speed limit", state)
    room = 2*HAIR*max(hard)
    require(-hard[1] - room <= Q(state.a) <= hard[0] + room, "past an acceleration limit", state)


def wide_enough(c):
    (hi, lo), hard = sizes(c)
    return recovery.wide(-lo, hi, -hard[1], hard[0], Q(c["j_max"]))


def check_position_return(c, got):
    """Replay the ramp and hold exactly, then round the join on the side of each limit."""
    (hi, lo), (up, down) = sizes(c)
    p, v, a, j = map(Q, (*c["current"], c["j_max"]))
    room = 2*j*(hi + lo)
    peak = max(up, down)
    cap = largest(lambda z: z*z <= room) if peak*peak > room else peak
    low, high = min(down, cap), min(up, cap)
    state = v, a, -lo, hi, -low, high, j
    status, rising, phases = recovery.reference(state)
    long = isinstance(got, motion.TrajectoryDuration)
    if status == recovery.TOO_LONG:
        require(long, "the way back alone takes more than 7000 s", c, got)
        return
    require(status == "ok", "no way back under the cap", state)
    if long:
        # Find the join even on refusal, so the main part has to account for the duration.
        r, x, hold = phases
        d = largest(lambda t: recovery.sign(r - t, 1, x) >= 0)
        h = Q(toward(hold))
    else:
        require(isinstance(got, motion.Trajectory) and got._raw.lead == 1, "missing way back", c, got)
        *initial, d, h = map(Q, struct.unpack("<6d", bytes(got._raw.way)))
        require(initial == [p, v, a, j] and min(d, h) >= 0, "wrong ramp", c, got)
        require(got._raw.down == int(not rising), "wrong direction", c, got)
    recovery.check_profile(state, rising, phases, d, h)
    jerk = j if rising else -j
    p += v*d + a*d*d/2 + jerk*d**3/6
    v += a*d + jerk*d*d/2
    a += jerk*d
    p += v*h + a*h*h/2
    v += a*h
    w = min(hi, max(-lo, Q(toward(v))))
    b = min(high, max(-low, Q(toward(a))))
    settled = w + b*abs(b)/(2*j)
    if settled > hi:
        w = -rules.rounded_up(b*b/(2*j) - hi)
    elif settled < -lo:
        w = rules.rounded_up(b*b/(2*j) - lo)
    if long:
        pf, vf, af = c["target"]
        quickest(("sided", (Q(pf) - Q(toward(p)), w, b, vf, af, -lo, hi, -down, up, j)), got)
        return
    start = numbers(got)[:3]
    require(start == (toward(p), w, b), "wrong join", c, start, (toward(p), w, b))
    require(-lo <= w <= hi and -lo <= Q(w) + b*abs(b)/(2*j) <= hi, "no room to stop", c, start)
    require(got.recovery == rules.rounded_up(d+h), "wrong recovery", c, got.recovery)
    main = type(got._raw)(got._raw.row, got._raw.flip, got._raw.words)
    replayed(dict(c, current=start), motion.Trajectory(main), *map(float, (-lo, hi, -down, up)))
    for k in range(13):
        within(c, got.sample(got.recovery + (got.duration - got.recovery)*k/12))


def check_return(current, limits, got):
    _, v, a = current
    bound = limits["a_max"] if a > 0 else -limits["a_min"]
    time, then = shed(v, a, bound, limits["j_max"])
    if time > 7000:
        require(type(got) is motion.TrajectoryDuration, "a long ramp", current, limits, got)
        return
    require(isinstance(got, motion.Trajectory), "a missing ramp", current, limits, got)
    require(got.recovery == toward(time), "wrong ramp time", current, limits, got.recovery)
    require(got.sample(got.recovery)[1:] == then, "wrong landing", current, limits, then)
    for k in range(13):
        t = got.recovery + (got.duration - got.recovery)*k/12
        within(dict(limits, control="velocity"), got.sample(t), False)


def another_start(current, limits, got):
    """The stop from an acceleration past a limit. Where only the speed limits differ, it is the plan to rest, which has a way back."""
    lo, hi = limits["a_min"], limits["a_max"]
    if lo == -hi:
        plan = attempt(lambda: motion.plan(current, (0, 0, 0), INF, hi, limits["j_max"], control="velocity"))
        require(type(got) is type(plan), "a stop where only the speed limits differ", current, limits, got)
        if isinstance(got, motion.Error):
            return "the acceleration limits are the same, too long"
        require(as_long(got.duration, plan.duration), "not as long as the plan to rest", current, limits)
        for k in range(13):
            t = got.recovery + (got.duration - got.recovery)*k/12
            if t > got.recovery:
                within(dict(control="velocity", **limits), got.sample(t), False)
        require(got.sample(2*got.duration + 1)[1:] == (0, 0), "not at rest", current, limits)
        return "the acceleration limits are the same"
    room = HAIR*max(hi, -lo)
    if not lo - room <= Q(current[2]) <= hi + room:
        check_return(current, limits, got)
        if isinstance(got, motion.Trajectory):
            require(got.sample(got.duration)[1:] == (0, 0), "not at rest", current, limits)
        return "past an acceleration limit"
    require(isinstance(got, (motion.Trajectory, motion.TrajectoryDuration)), "a stop from a rounding past a limit", current, limits, got)
    if isinstance(got, motion.Trajectory):
        for k in range(13):
            within(dict(control="velocity", **limits), got.sample(got.duration*k/12), False)
        require(got.sample(2*got.duration + 1)[1:] == (0, 0), "not at rest", current, limits)
    return "a rounding past an acceleration limit"


def starts_past(count, seed):
    """Stops from an acceleration past one of its limits, with acceleration limits that differ, and with only the speed limits different."""
    rng = random.Random(seed)
    yield "", (0.0, 5.0, -1.0, 1.0, -1.0, 2.0, 10.0)
    for _ in range(count):
        v_lo, v_hi, lo, hi = (10**rng.uniform(-1, 1) for _ in range(4))
        side = rng.choice((-1, 1))
        if rng.random() < 0.5:
            lo = hi
        past = 1 + rng.choice((1e-9, 1e-3, rng.uniform(0, 3)))
        yield "", (rng.uniform(-v_lo, v_hi), side*(hi if side > 0 else lo)*past, -v_lo, v_hi, -lo, hi, 10**rng.uniform(0, 2))


def directed_stops(count, seed):
    """The stop, that none is shorter by more than the tolerance, and that the controller's is the same."""
    seen = Counter()
    for _, (v0, a0, v_lo, v_hi, lo, hi, j) in [*velocity.stop_cases(count, seed), *starts_past(count//5, seed)]:
        limits = dict(v_max=v_hi, a_max=hi, j_max=j, v_min=v_lo, a_min=lo)
        if not v_lo or not lo:                             # Python refuses a lower limit of 0
            continue
        if v_lo == -v_hi and lo == -hi:
            alone = dict(current=(1.0, v0, a0), v_max=v_hi, a_max=hi, j_max=j)
            both_ways(motion.stop, alone, attempt(lambda: motion.stop(**alone)))
            seen["the same limits in both directions"] += 1
            continue
        case, move = (v0, a0, v_lo, v_hi, lo, hi, j), (v0, a0, 0.0, 0.0, lo, hi, j)
        got = attempt(lambda: motion.stop((1.0, v0, a0), **limits))
        inside = velocity.valid_stop(case)
        ranged = all(rules.is_limit(x) for x in (-v_lo, v_hi, -lo, hi, j))
        if inside or (ranged and lo != -hi and velocity.valid(move)):
            require(isinstance(got, (motion.Trajectory, motion.TrajectoryDuration)), case, got)
            settled = Q(v0) + Q(a0)*abs(Q(a0))/(2*Q(j))
            quickest(("band", (v0, 0.0, a0, 0.0, lo, hi, j)), got, abs(Q(a0))/abs(Q(lo if settled > 0 else hi))/2**50)
            if isinstance(got, motion.Trajectory):
                c = dict(limits, current=(1.0, v0, a0), target=(NAN, 0.0, 0.0), control="velocity")
                replayed(c, got, None, None, lo, hi, (Q(v_lo), Q(v_hi)) if inside else None)
                for t in moments(got):
                    within(dict(c, control="position" if inside else "velocity"), got.sample(t), inside)
            status = "a stop within the limits" if inside else "a change to rest"
        elif not ranged or not (math.isfinite(v0) and math.isfinite(a0)):
            require(type(got) is motion.InvalidInput, case, got)
            status = "a wrong stop"
        else:                                              # past an acceleration limit, or one limit only differs
            status = another_start((1.0, v0, a0), limits, got)
        controller = motion.Controller(0.01)
        commanded(controller, motion._State(1.0, v0, a0))
        through = attempt(lambda: controller.stop(**limits))
        require(type(through) is type(got) if isinstance(got, motion.Error) else through is None, "the controller's stop", case, through)
        seen[status] += 1
    require(all(seen[x] for x in ("a stop within the limits", "a change to rest", "a wrong stop", "past an acceleration limit",
                                "a rounding past an acceleration limit", "the acceleration limits are the same", "the same limits in both directions")), "a kind of stop was not met", seen)
    return seen


def directed_loops(rng, count):
    """A controller under such limits, with targets that change on the way, then a stop that keeps to every limit exactly."""
    cycles = rested = kept = 0
    for _ in range(count):
        fast = [10**rng.uniform(-1, 1) for _ in range(2)]
        if rng.random() < 0.3:
            fast[rng.randrange(2)] *= 10**rng.uniform(-4, 3)
        hard, j = [10**rng.uniform(-0.5, 1.5) for _ in range(2)], 10**rng.uniform(1, 3)
        limits = dict(v_max=fast[0], a_max=hard[0], j_max=j, v_min=-fast[1], a_min=-hard[1])
        control = rng.choice(("position", "position", "velocity"))
        controller, state, target = motion.Controller(0.005), motion.State(0, 0, 0), (1.0, 0.0, 0.0)
        for _ in range(300):
            if rng.random() < 0.05:
                target = (rng.uniform(-1, 1), rng.choice((0.0, rng.uniform(-fast[1], fast[0])*0.9)), 0.0)
            c = dict(current=state, target=target, control=control, **limits)
            out = attempt(lambda: controller.update(**c))
            if type(out) is motion.TrajectoryDuration:     # a speed limit is so low that the way takes hours
                target = (state.p, 0.0, 0.0)
                continue
            require(not isinstance(out, motion.Error), "the loop is refused on its way", c, out)
            joined(Joint(state, target, limits["v_max"], limits["a_max"], j), state, out.state, 0.005, 1e-9)
            state, cycles = out.state, cycles + 1
            within(c, state, control == "position")
        if control == "velocity" and not -fast[1] < state.v < fast[0]:
            continue
        inside = velocity.valid_stop((state.v, state.a, -fast[1], fast[0], -hard[1], hard[0], j))
        error = attempt(lambda: controller.stop(**limits))
        require(error is None or type(error) is motion.TrajectoryDuration or not inside, "a stop on the way", state, limits, error)
        while error is None:
            out = controller.update(state, target, **limits, control=control)
            joined(Joint(state, target, limits["v_max"], limits["a_max"], j), state, out.state, 0.005, 1e-9)
            state = out.state
            require(not inside or -fast[1] <= state.v <= fast[0], "a stop past a speed limit", state, limits)
            within(c, state, False)
            if out.finished:
                require(state.v == state.a == 0, "not at rest", state)
                rested, kept = rested + 1, kept + inside
                break
    require(2*rested > count and kept > 0, "hardly a stop came to rest", rested, kept)
    return cycles, rested


def written_out(rng, count):
    """Two loops side by side, one with -v_max and -a_max written out: every answer has the same bits, after a stop too."""
    bits = lambda out: (*(struct.pack("d", x) for x in (*out.state, out.time, out.jerk)), out.finished, out.new_calculation)  # noqa: E731
    cycles = 0
    for _ in range(count):
        v, a, j = 10**rng.uniform(-1, 1), 10**rng.uniform(-0.5, 1.5), 10**rng.uniform(1, 3)
        limits, control = dict(v_max=v, a_max=a, j_max=j), rng.choice(("position", "velocity"))
        pair = [(motion.Controller(0.005), given) for given in (limits, dict(limits, v_min=-v, a_min=-a))]
        state, target, stop = motion.State(0, 0, 0), (1.0, 0.5*v, 0.0), rng.randrange(1, 60)
        for cycle in range(200):
            if cycle == stop:
                for controller, given in pair:
                    controller.stop(**given)
            elif rng.random() < 0.1:
                target = (rng.uniform(-1, 1), rng.uniform(-0.9, 0.9)*v, 0.0)
            one, other = (controller.update(state, target, **given, control=control) for controller, given in pair)
            require(bits(one) == bits(other), "a loop with -v_max and -a_max", limits, control, cycle, one, other)
            state, cycles = one.state, cycles + 1
    return cycles


def lone_joints():
    """A joint with such limits that waits for nobody has the motion of `plan`, also next to others, and the same limits written out change no bit of a group."""
    free = Joint((0, 0, 0), (1, 0, 0), 1, 2, 10)
    for differs in (dict(v_min=-0.5), dict(a_min=-1.0), dict(v_min=-2.0, a_min=-3.0)):
        for start in ((0, 0, 0), (0, 0.2, 0)):
            one = free._replace(current=start, **differs)
            alone = motion.plan(*one[:6], v_min=one.v_min, a_min=one.a_min)
            for group, place in (([one, free._replace(mode="independent")], 0), ([free, one._replace(mode="independent"), free], 1), ([one], 0)):
                move = motion.plan_joints(group)[place]
                require(move.duration == alone.duration and all(move.sample(k/8) == alone.sample(k/8) for k in range(20)), "not the motion of `plan`", group)
    rng = random.Random(8)
    for _ in range(300):
        group = [one._replace(v_min=None, a_min=None) for one in directed_group(rng)[0]]
        written = [one._replace(v_min=-one.v_max, a_min=-one.a_max) for one in group]
        got, other = (attempt(lambda: motion.plan_joints(joints)) for joints in (group, written))  # noqa: B023
        require(type(got) is type(other) and (isinstance(got, motion.Error) or [bytes(x._raw) for x in got] == [bytes(x._raw) for x in other]),
                "other bits with -v_max and -a_max", group)


def directed_group(rng):
    """(joints, their ratio on a line or None): up to four joints of one group, of which at least one has limits that differ, in states within them."""
    size = lambda low=-0.7, high=0.7: 10**rng.uniform(low, high)  # noqa: E731
    count = rng.choice((1, 2, 2, 3, 4))
    if count > 1 and rng.random() < 0.4:
        return directed_line(rng, count)
    joints = []
    for i in range(count):
        hi, lo, p, n, j = size(), size(), size(), size(), size(0, 1.5)
        if i and rng.random() < 0.3:
            lo, n = hi, p
        state = lambda: (rng.choice((0.0, rng.uniform(-lo, hi)/3)), rng.choice((0.0, 0.0, rng.uniform(-min(n, p), min(n, p))*0.2)))  # noqa: B023, E731
        control = rng.choice(("position", "position", "velocity"))
        (v0, a0), (vf, af) = state(), state()
        room = lambda v, a: -lo < v + a*abs(a)/(2*j) < hi  # noqa: B023, E731
        if control == "position" and not (room(v0, a0) and room(vf, -af)):
            a0 = af = 0.0
        joints.append(Joint((rng.choice((0.0, 1.25)), v0, a0), (rng.uniform(-6, 6), vf, af), hi, p, j, control, "time", -lo, -n))
    return joints, None


def directed_line(rng, count):
    """Joints whose states are the powers of two in `ratios` times those of the first, some with the other sign, under limits of their own."""
    ratios = [1.0] + [rng.choice((1, -1)) * 2.0**rng.randint(-3, 0) for _ in range(count - 1)]
    size = lambda low=-0.3, high=0.7: 10**rng.uniform(low, high)  # noqa: E731
    moving = rng.random() < 0.5
    v0, vf, way, control = rng.uniform(-0.1, 0.1)*moving, rng.uniform(-0.1, 0.1)*moving, rng.uniform(-6, 6), rng.choice(("position", "position", "velocity"))
    if control == "velocity":
        vf = rng.uniform(-3, 3)
    joints = []
    for r in ratios:
        hi, lo, p, n, j = size(), size(), size(), size(), size(0, 1.5)
        if rng.random() < 0.4 and joints:
            lo, n = hi, p
        joints.append(Joint((0.0, r*v0, 0.0), (r*way, r*vf, 0.0), hi, p, j, control, "line", -lo, -n))
    return joints, ratios


def tightest(joints, ratios):
    """The limits that a line leaves its first joint: (up, down) of the speed and of the acceleration, and the jerk, exactly."""
    sides = lambda one, r: [(Q(x), -Q(y)) if r > 0 else (-Q(y), Q(x)) for x, y in ((one.v_max, one.v_min), (one.a_max, one.a_min))]  # noqa: E731
    own = [[[x/abs(Q(r)) for x in pair] for pair in sides(one, r)] for one, r in zip(joints, ratios)]
    return [tuple(min(joint[kind][side] for joint in own) for side in (0, 1)) for kind in (0, 1)], min(Q(one.j_max)/abs(Q(r)) for one, r in zip(joints, ratios))


def asked(one):
    """What a joint asks of the solvers, as a joint of tests/checks/check_durations.py. Its state is within its limits, so none of them is raised."""
    (p0, v0, a0), (pf, vf, af), hi, p, j, control, _, lo, n, tolerance = one
    if control == "position" and tolerance != 0:
        raise ValueError("this duration check requires the default position tolerance")
    if control == "velocity":
        return "band", (v0, vf, a0, af, n, p, j)
    return "sided", (pf - p0, v0, a0, vf, af, lo, hi, n, p, j)


def sooner(duration):
    """The latest duration that is shorter by the tolerance on the time."""
    return (Q(duration) - Q(2)**-40)/(1 + Q(2)**-38)


def missable(q, T, positions=0):
    """How far the end may be off the target's speed and place, by the larger one of the two speed limits; `positions`: the sizes of both, added."""
    d, u, b, w, f, lo, hi, n, p, j = q
    return common.may_miss(positions, u, b, 0, w, f, max(hi, -lo), p, j, T)


def possible_beside(ask, T):
    """Whether a joint of a group has a motion of just this time to the target, or to one that is off by the errors of the table."""
    kind, q = ask
    if kind == "sided":
        speed, place = missable(q, T)
        near = [(Q(q[0]) + x*place, *q[1:3], Q(q[3]) + y*speed, *q[4:]) for x in (0, 1, -1) for y in (0, 1, -1)]
    else:
        size = max(map(abs, map(Q, q[4:6])))
        near = [(q[0], Q(q[1]) + y*size*T/2**50, *q[2:]) for y in (0, 1, -1)]
    return any(durations.possible_from([(kind, one)], T, T) is not None for one in near)


def differs(one):
    """Whether a limit of the joint differs by direction."""
    return one.v_min != -one.v_max or one.a_min != -one.a_max


def own_end(one, got, T):
    """The motion that the joint was given is on its target at T, by the row of the table for a joint of a group and nothing more: its words are followed in
    fractions. Its phases are those of the words, and its last sample before the end is the state that they have there, rounded."""
    legs, T, kind, q = questions.legs_of(got), Q(T), *asked(one)
    questions.check_phases(got.phases(), legs)
    require((legs[0][2][0], legs[0][2][1], 2*legs[0][2][2]) == tuple(map(Q, one.current)), "its own motion begins elsewhere", one, legs[0])
    whole, p, v, a = questions.one.ending(legs)
    require(whole == T and a == Q(one.target[2]), "its own motion ends at another time or acceleration", one, T, float(whole), float(a))
    if kind == "sided":
        speed, place = missable(q, T, abs(Q(one.current[0])) + abs(Q(one.target[0])))
        # The way that a joint has to go is the difference of the positions, rounded once.
        require(abs(p - Q(one.current[0]) - Q(q[0])) <= place, "its own motion ends beside the target", one, T, float(p), float(place))
        room = speed
    else:
        room = max(abs(2*c[2] + 6*c[3]*t) for start, end, c in legs for t in (0, end - start))*T/2**50
        if one.j_max != math.inf:
            room += max(map(abs, map(Q, q[4:6])))*T/2**48 + (abs(Q(one.current[1])) + abs(Q(one.target[1])))/2**49
    require(abs(v - Q(one.target[1])) <= room, "its own motion ends at another speed", one, T, float(v), float(room))
    last = math.nextafter(float(T), 0)
    start, _, c = next(leg for leg in legs if last <= leg[1])
    t, state = Q(last) - start, got.sample(last)
    exact = c[0] + t*(c[1] + t*(c[2] + t*c[3])), c[1] + t*(2*c[2] + 3*t*c[3])
    require(state[:2] == tuple(map(questions.toward_zero, exact)), "its last sample is not on its own motion", one, state, T)


def beside_its_own_end():
    """A joint that goes on as it is and jumps to a target beside its end is refused from just past the row of the table on, though a motion within the eased limits
    gets there: beside another joint, with one limit that differs by direction, two or none, and also if its last sample is the target already."""
    ask, misses = motion.plan_joints, ((0, True), (1, True), (1.125, False), (-1.125, False))
    rows = [((0.0, 1.0, 0.0), (1.0, 1.0, 0.0), 1.0, ((-0.5, -2.0), (-0.5, -1.0))), ((0.0, 1.0, 0.0), (1.0, 1.0, 0.0), 2.0, ((-2.0, -2.0),)),
            ((0.0, 0.0, 1.0), (0.5, 1.0, 1.0), 1.5, ((-0.5, -1.0),))]
    for start, end, fast, lows in rows:
        for low in lows:
            limits, unit = (fast, 2.0, 1.0, "position", "time", *low), fast/common.MISSED
            other = Joint((0.0, 0.0, 0.0), (1/32, 0.0, 0.0), fast, 2.0, 1.0, "position", "time", -0.5, -1.0)
            for miss, may in misses:
                one = Joint(start, (end[0] + miss*unit, *end[1:]), *limits)
                straight, still = ask([Joint(start, end, *limits), other], 1.0)
                raw = type(straight._raw).from_buffer_copy(straight._raw)
                raw.words[15 + questions.FIELDS.index("pf")] = struct.unpack("<Q", struct.pack("<d", one.target[0]))[0]
                for hidden in (False, True):
                    bent = copy.copy(straight)
                    bent._raw = raw
                    if hidden and miss:
                        bent.sample = lambda t, read=bent.sample: motion.State(*one.target) if t == math.nextafter(1.0, 0) else read(t)  # noqa: B023
                    motion.plan_joints = lambda *_: [bent, still]  # noqa: B023
                    try:
                        arrive(random.Random(1), [one, other], None, 1.0, None)
                    except ValueError as error:
                        require(("its own motion ends beside" if not may else "sample") in str(error) and not (may and not (hidden and miss)),
                                "a joint within the table is refused", low, miss, str(error))
                    else:
                        require(may and not (hidden and miss), "a joint past the table is taken", low, miss, hidden)
                    finally:
                        motion.plan_joints = ask


def beside_missing(rng, count):
    """Joints whose limits differ next to one without a limit: they keep theirs, and nothing shorter is possible. How many groups arrive."""
    most, seen = lambda x: 1e5 if x == INF else x, 0  # noqa: E731
    for _ in range(count):
        joints, ratios = directed_group(rng)
        if ratios:
            continue
        free = Joint((0, rng.uniform(-1, 1), 0), (rng.uniform(-30, 30), 0, 0), *rng.choice(((INF, 2, 10), (INF, INF, 10), (1, INF, 10))))
        group = [*joints, free]
        rng.shuffle(group)
        plan = motion.plan_joints(group)
        for one, got in zip(group, plan):
            if one is not free and got.duration:
                c = dict(zip(Joint._fields, one))
                for t in moments(got):
                    within(c, got.sample(t), one.control == "position")
        finite = [one._replace(v_max=most(one.v_max), a_max=most(one.a_max), v_min=-most(one.v_max), a_min=-most(one.a_max)) if one is free else one for one in group]
        T = max(one.duration for one in plan)
        early = durations.possible_from([asked(one) for one in finite if not stands(one)], Q(0), sooner(T))
        require(early is None, "a shorter duration is possible beside a missing limit", group, T, early and float(early))
        seen += 1
    return seen


def moments(trajectory):
    """Times all over a motion: evenly, where its phases meet, and where the speed has a peak between them."""
    whole = trajectory.duration
    yield from (whole * k / 16 for k in range(17))
    for phase in trajectory.phases():
        yield phase.start
        if phase.jerk and 0 < -phase.a/phase.jerk < phase.length:
            yield phase.start - phase.a/phase.jerk


def follows(one, state, phase, u, late):
    """The state is the one that the phase has after u seconds. `late` seconds are for rounded times."""
    (p, v, a), jerk, hair = state, phase.jerk, 1e-12
    w, b = phase.v + phase.a*u + jerk*u*u/2, phase.a + jerk*u
    require(abs(a - b) <= one.j_max*late + hair*(abs(a) + abs(phase.a)), "another acceleration than the phase has", one, state, phase, u)
    require(abs(v - w) <= (abs(a) + one.j_max*late)*late + hair*(abs(v) + abs(phase.v)), "another speed than the phase has", one, state, phase, u)
    q = phase.p + phase.v*u + phase.a*u*u/2 + jerk*u**3/6
    require(abs(p - q) <= (abs(v) + abs(phase.v) + abs(a)*late)*late + hair*(abs(p) + abs(phase.p)), "another position than the phase has", one, state, phase, u)


def joined(one, before, after, h, late=1e-12):
    """Between two states h seconds apart the acceleration changes no faster than the jerk limit allows, and the speed and the position by what
    the trapezoid rule gives for the acceleration and the speed, up to its largest error under that limit. `late` seconds are for rounded times."""
    j, hair = one.j_max*(1 + 1e-12), 1e-12
    (p, v, a), (q, w, b) = before, after
    require(abs(b - a) <= j*(h + late) + hair*(abs(a) + abs(b)), "the jerk is past its limit", one, before, after, h)
    require(abs(w - v - (a + b)/2*h) <= j*h*h/4 + hair*(abs(v) + abs(w)) + (abs(a) + abs(b) + j*h)*late, "the speed does not follow", one, before, after, h)
    require(abs(q - p - (v + w)/2*h) <= j*h**3/12 + hair*(abs(p) + abs(q)) + (abs(v) + abs(w) + (abs(a) + abs(b) + j*h)*h)*late,
            "the position does not follow", one, before, after, h)


def stands(one):
    """At rest now and at the target, and in position control already there (spec/motion.md, "A joint that stands")."""
    return not any((*one.current[1:], *one.target[1:])) and (one.control == "velocity" or one.current[0] == one.target[0])


def one_group(seed, edges=False):
    """(what was met, None) if a group with such limits arrives together, in time, within the limits of each and on its line, else (None, why)."""
    rng = random.Random(seed)
    if edges:
        x, _ = check_fast.edge(rng)
        v, a, j = x[6:]
        line = rng.choice((True, False))
        up, lo = ((v, a), (-2., -2.)) if x[3] > 0 else ((2., 2.), (-v, -a))
        one = Joint(x[:3], x[3:6], *up, j, "position", "line" if line else "time", *lo)
        other = one if line else one._replace(target=(math.nextafter(x[3], 0.), *x[4:6]))
        return arrive(rng, [one, other], [1., 1.] if line else None, unit=rng.choice((None, .125))), None
    joints, ratios = directed_group(rng)
    try:
        return arrive(rng, joints, ratios, *rng.choice(((None, None), (rng.uniform(0, 12), None), (None, 0.004), (rng.uniform(0, 12), 0.25)))), None
    except (ValueError, ArithmeticError) as error:
        return None, f"group {seed}: {joints}: {type(error).__name__} {error}"


def arrive(rng, joints, ratios, least=None, unit=None):
    """What was met, if the group with these settings has the motions of the spec."""
    plan = motion.plan_joints(joints, least, unit)
    require(len(plan) == len(joints), "not one motion for each joint", len(plan))
    moved = [one for one in plan if one.duration]
    for one, got in zip(joints, plan):
        if not got.duration:
            there = one.current[1:] == one.target[1:] and (one.control == "velocity" or one.current[0] == one.target[0])
            require(stands(one) or there and not moved and not least, "no motion for a joint that has to move", one)
            require(got.sample(0.0) == one.current, "another start", one)
        else:
            require(not stands(one), "a motion of a joint that stands", one)
    if not moved:
        return "at rest at the target" if all(map(stands, joints)) else "in motion at the target"
    alone = len(moved) == 1 and least is unit is None      # the others stand at their targets
    T = moved[0].duration
    if alone:
        one = next(one for one, got in zip(joints, plan) if got.duration)
        own = motion.plan(*one[:6], v_min=one.v_min, a_min=one.a_min)
        require(own.duration == T and all(own.sample(T*k/16) == moved[0].sample(T*k/16) for k in range(17)), "not the motion of `plan`", one)
    else:
        require(all(one.duration == T for one in moved), "not together", [one.duration for one in plan])
        # Nothing shorter is possible by more than the tolerance on the time, by the exact tables. Where a limit is the same in both directions it may have been raised by a hair.
        if ratios:
            (fast, hard), j = tightest(joints, ratios)
            first = joints[0]
            down = lambda x: float(x) if Q(float(x)) <= x else math.nextafter(float(x), 0)  # noqa: E731
            wants = [asked(first._replace(v_max=down(fast[0]), v_min=-down(fast[1]), a_max=down(hard[0]), a_min=-down(hard[1]), j_max=down(j)))]
        else:
            wants = [asked(one) for one, got in zip(joints, plan) if got.duration]
        start = Q(least or 0)
        if unit:
            require(least is None or plan.cycles*Q(unit) >= start, "before the minimum", T)
            require(T == durations.round_up(plan.cycles*Q(unit)), "not a whole number of cycles", T, plan.cycles)
            early = durations.possible_from(wants, math.ceil(start/Q(unit)), min(plan.cycles - 1, sooner(T)//Q(unit)), Q(unit))
        else:
            require(T >= start, "before the minimum", T)
            early = durations.possible_from(wants, start, sooner(T))
        require(early is None, "a shorter duration is possible", T, early and float(early))
        if all(map(differs, joints)):
            low = Q(plan.cycles - 1)*Q(unit) if unit else Q(math.nextafter(T, 0))
            eased = [(kind, tuple(x if i < len(q) - (5 if kind == "sided" else 3) else float(x)*(1 + 1e-12) for i, x in enumerate(q))) for kind, q in wants]
            # Exactly on the targets, or for each joint by itself at this very time to a target that is off by the errors of the table.
            require(durations.possible_from(eased, max(low, start), Q(T)) is not None or all(possible_beside(one, Q(T)) for one in eased), "not possible", T)
    for i, (one, got) in enumerate(zip(joints, plan)):
        c = dict(zip(("current", "target", "v_max", "a_max", "j_max", "control", "mode", "v_min", "a_min"), one))
        if not got.duration:
            continue
        end, before = got.sample(T), got.sample(math.nextafter(T, 0))
        phases, sided = got.phases(), differs(one)
        ends = [0.0] + [phase.start + phase.length for phase in phases]
        require(all(abs(x - y) <= 1e-12*T for x, y in zip(ends, [phase.start for phase in phases] + [T])), "phases that leave a gap", one, phases)
        # Limits that differ by direction are not raised, and so is no jerk limit beside them.
        most = one.j_max if sided else questions.jerk_limit(joints, i)
        require(all(abs(phase.jerk) <= most for phase in phases), "a phase past the jerk limit", one, phases)
        # Each phase begins where the one before it ends. The samples are those of the phases, also at times that nobody can know before.
        late = 1e-12*(1 + T)
        for last, phase in zip(phases, phases[1:]):
            follows(one, (phase.p, phase.v, phase.a), last, last.length, late)
        starts = [phase.start for phase in phases]
        for t in {*moments(got), *(rng.uniform(0, T) for _ in range(100)), math.nextafter(T, 0)} - {T}:
            state, phase = got.sample(t), phases[max(0, bisect.bisect_right(starts, t) - 1)]
            within(c, state, one.control == "position")
            follows(one, state, phase, t - phase.start, late)
        within(c, end, one.control == "position")
        size, target = 1 + abs(one.target[0]) + abs(one.current[0]), motion.State(end.p if one.control == "velocity" else one.target[0], *one.target[1:])
        close = lambda x, y: abs(x.p - y.p) < 1e-9*size and abs(x.v - y.v) < 1e-9 and abs(x.a - y.a) < 1e-9*one.j_max  # noqa: B023, E731
        # The duration of a motion that `plan` gives is rounded toward zero, that of a group is exact.
        require(close(end, target) if alone else end == target, "not at the target", one, end)
        require(close(before, end), "jumps to the target", one, before, end)
        if not alone and not ratios:
            own_end(one, got, T)
        require(got.sample(0.0) == one.current, "another start", one)
    if ratios:
        for k in range(1, 16):
            lead = plan[0].sample(T*k/16)
            for one, r, got in zip(joints, ratios, plan):
                at = got.sample(T*k/16)
                require(all(abs(x - r*y) <= 1e-15*(abs(x) + abs(r*y) + abs(r)) for x, y in zip(at, lead)), "off the line", one, at, lead)
    if alone:
        return "alone"
    kinds = "line" if ratios else "time"
    return f"{kinds} {'both controls' if len({one.control for one in joints}) > 1 else joints[0].control}"


def directed_groups_followed(rng, count):
    """Both loops with such joints, whose targets change on the way: every command is within each limit, all finish, and a stop comes to rest."""
    cycles = stopped = 0
    for _ in range(count):
        joints, ratios = directed_group(rng)
        joints = [one._replace(target=(one.target[0], one.target[1]*(one.control == "velocity"), 0.0)) for one in joints]
        timing = rng.choice((dict(), dict(whole_cycles=True), dict(min_duration=rng.uniform(0, 6)), dict(min_duration=2.0, whole_cycles=True)))
        if len(joints) == 1:
            single = motion.Controller(0.02)
            update = lambda now: (lambda out: ([out.state], out.finished))(  # noqa: E731
                single.update(*now[0][:6], v_min=now[0].v_min, a_min=now[0].a_min, **timing))  # noqa: B023
            stop = lambda: single.stop(joints[0].v_max, joints[0].a_max, joints[0].j_max, joints[0].v_min, joints[0].a_min)  # noqa: B023, E731
        else:
            several = motion.JointController(0.02)
            update = lambda now: (lambda out: ([one.state for one in out.joints], out.finished))(several.update(now, **timing))  # noqa: B023, E731
            stop = lambda: several.stop([(one.v_max, one.a_max, one.j_max, one.v_min, one.a_min) for one in joints])  # noqa: B023, E731
        states, ends, change, finished = [one.current for one in joints], None, rng.randrange(5, 80), False
        for cycle in range(1, 5000):
            if cycle == change and rng.random() < 0.6:
                if rng.random() < 0.4:
                    stop()
                    ends = [(0.0, 0.0)]*len(joints)
                    stopped += 1
                elif not ratios:
                    joints = [one._replace(target=(one.target[0] + rng.uniform(-1, 1), *one.target[1:])) for one in joints]
            before = states
            states, finished = update([one._replace(current=state) for one, state in zip(joints, states)])
            cycles += 1
            for one, early, state in zip(joints, before, states):
                joined(one, early, state, 0.02, 1e-9)
                c = dict(zip(("current", "target", "v_max", "a_max", "j_max", "control", "mode", "v_min", "a_min"), one))
                within(c, state, one.control == "position")
            if finished:
                break
        require(finished, "does not arrive", joints, timing)
        for i, (one, state) in enumerate(zip(joints, states)):
            require((state.v, state.a) == (ends[i] if ends else one.target[1:]) and (ends or one.control == "velocity" or state.p == one.target[0]), "ends elsewhere", one, state)
    require(stopped > count/10, "too few stops", stopped)
    return cycles, stopped


def refused_together():
    """What stays refused in a group, by its place, and nothing else."""
    free, one = Joint((0, 0, 0), (1, 0, 0), 1, 2, 10), Joint((0, 0, 0), (1, 0, 0), 1, 2, 10, v_min=-0.5, a_min=-1.0)
    slope = one._replace(target=(0.5, 0, 0), mode="line")
    for group, place in (([one._replace(current=(0, -0.6, 0), j_max=1), free], 0),
                         ([free, one._replace(current=(0, 0, -1.1), j_max=1)], 1)):
        plan = motion.plan_joints(group)
        request = group[place]._asdict()
        del request["mode"]
        path = motion.plan(**request)
        check_position_return(request, path)
        require(plan[place].recovery == path.recovery > 0 == plan[1-place].recovery, "wrong return", group)
        require(plan[0].duration == plan[1].duration, "different durations", group)
        step = motion.JointController(0.01).update(group)
        require([out.state for out in step.joints] == [m.sample(0.01) for m in plan], "wrong first cycle", group)
    far = one._replace(current=(0, 0, 3500), v_min=-2e-6, v_max=1e-6, a_min=-1e4, a_max=1e4, j_max=1e6)
    for group, kind, place in (([free, one._replace(j_max=INF)], motion.InvalidInput, 1), ([one._replace(v_max=INF), free], motion.InvalidInput, 0),
                               ([one, one._replace(a_min=-INF)], motion.InvalidInput, 1), ([far, free], motion.InvalidInput, 0),
                               ([free, far], motion.InvalidInput, 1), ([one._replace(target=(1, -0.6, 0)), free], motion.InvalidInput, 0),
                               ([one._replace(mode="line"), slope._replace(target=(0.5, 0.1, 0))], motion.NoLine, 0),
                               # The second joint limits the first in one direction to less than 1e9, and in the other to more.
                               ([free._replace(v_max=INF, target=(1e3, 0, 0), mode="line"), slope._replace(target=(1e-6, 0, 0), v_max=1e5, v_min=-0.5)], motion.LimitRange, None)):
        for call in (lambda: motion.plan_joints(group), lambda: motion.JointController(0.01).update(group)):  # noqa: B023
            error = attempt(call)
            require(type(error) is kind and error.joint == place, group, error)
    # A joint with equal limits gets back within them, and one with others waits for it.
    out = free._replace(current=(0, 1.5, 0))
    plan = motion.plan_joints([out, one])
    require(plan[0].recovery > 0 == plan[1].recovery and plan[0].duration == plan[1].duration, "a way back beside such limits", plan)
    # A line with such a joint has none: on it that joint would pass its limits, whether it starts within them (its speed would reach 3.5) or not. The last one
    # is outside only as a line, whose speed limit is that of the one joint and whose jerk limit that of the other.
    lined = lambda current, target, *rest, **lower: Joint(current, target, *rest, mode="line", **lower)  # noqa: E731
    slow, quick, end = (1, 1, 1), (2, 3, 100), (10, 0, 0)
    for group, place in (([lined((0, 1.5, 2), end, *slow), lined((0, 1.5, 2), end, *quick, v_min=-10, a_min=-10)], 0),
                         ([lined((0, 1.5, 2), end, *quick, v_min=-10, a_min=-10), lined((0, 1.5, 2), end, *slow)], 1),
                         ([lined((0, 3.5, 0), end, *slow), lined((0, 3.5, 0), end, *quick, v_min=-10, a_min=-10)], 0),
                         ([lined((0, 1.5, 0), (2, 0, 0), 1, 2, 10), lined((0, 0.75, 0), (1, 0, 0), 1, 2, 10, v_min=-0.3, a_min=-1.0)], 0),
                         ([lined((0, 0.9, 1), end, 1, 10, 100, v_min=-0.5), lined((0, 0.9, 1), end, 10, 10, 1)], 0)):
        for call in (lambda: motion.plan_joints(group), lambda: motion.JointController(0.01).update(group)):  # noqa: B023
            error = attempt(call)
            require(type(error) is motion.NoLine and error.joint == place, "a way back along a line of such limits", group, error)
        plan = motion.plan_joints([one._replace(v_min=None, a_min=None) for one in group])
        require(plan[0].recovery > 0, "with equal limits there is one", group)
    # Only the joint whose limits differ starts outside.
    group = [lined((0, 3.5, 0), end, 4, 3, 100), lined((0, 3.5, 0), end, *quick, v_min=-10, a_min=-10)]
    for call in (lambda: motion.plan_joints(group), lambda: motion.JointController(0.01).update(group)):
        error = attempt(call)
        require(type(error) is motion.NoLine and error.joint == 1, "a start on a line outside limits that differ", error)
    # In no ratio, the joint that is named is not in one with the first eligible joint outside.
    for group, kind, place in (([lined((0, 1.5, 0), end, *slow), lined((0, 0, 0), end, *quick, v_min=-10, a_min=-10)], motion.NoLine, 1),
                               ([lined((0, 1.5, 0), end, *slow, v_min=-2), lined((0, 2, 0), end, *slow)], motion.NoLine, 1),
                               # The joint outside has no jerk limit, so the other one leads.
                               ([lined((0, 1.5, 0), end, 1, 1, INF), lined((0, 0, 0), end, *slow, v_min=-2)], motion.NoLine, 0),
                               # The reference is the joint with the largest speed, the first of two.
                               ([lined((0, 0, 0), end, *slow, v_min=-2), lined((0, 0.5, 0), end, *slow), lined((0, 0.5, 0), end, *slow)], motion.NoLine, 0),
                               ([lined((0, 0, 0), end, 4, 3, 100), lined((0, 3.5, 0), end, *quick, v_min=-10, a_min=-10)], motion.NoLine, 0)):
        error = attempt(lambda: motion.plan_joints(group))  # noqa: B023
        require(type(error) is kind and error.joint == place, "a start outside on no line", group, error)
    # Neither direction of the acceleration has a limit below 1e9 on this line, and they differ.
    group = [lined((0, 0, 0), (1e3, 0, 0), INF, INF, 10), lined((0, 0, 0), (1e-7, 0, 0), 1, 1e-3, 10, a_min=-5e-4)]
    error = attempt(lambda: motion.plan_joints(group))
    require(type(error) is motion.LimitRange and error.joint is None, "a line without a speed limit", error)
    # The line is outside its tightest limits, 1 and a jerk of 2, and one of them is out of range: that comes first.
    r = 2.0**-20
    group = [lined((0, 0.875, 1), (16, 0, 0), 1, INF, 100), lined((0, 0.875*r, r), (16*r, 0, 0), 1, 1024, 2*r, a_min=-128)]
    error = attempt(lambda: motion.plan_joints(group))
    require(type(error) is motion.LimitRange and error.joint is None, "a line outside limits that are out of range", error)
    # A tightest limit below the range is not that case: 1 over the ratio of 2^21, for the acceleration.
    group = [lined((0, 0, 1), (1, 0, 0), 1, 2, 100, v_min=-2), lined((0, 0, 0), (2.0**21, 0, 0), INF, 1, INF)]
    error = attempt(lambda: motion.plan_joints(group))
    require(type(error) is motion.NoLine and error.joint == 0, "a line with a limit below the range", error)
    # LimitRange does not come before a joint outside its own limits, or one that is in no ratio.
    group = [lined((0, 0.875, 1), (16, 0, 0), 1, INF, 100), lined((0, 0.875*r, r), (16*r, 0, 0), 1, 1024, 2*r, a_min=-128)]
    slower = group[1]._replace(current=(0, 0.5*r, r))
    for joints, place in (([group[0]._replace(current=(0, 1.5, 0)), group[1]._replace(current=(0, 1.5*r, 0))], 0), ([group[0], slower], 1)):
        error = attempt(lambda: motion.plan_joints(joints))  # noqa: B023
        require(type(error) is motion.NoLine and error.joint == place, "a line with a joint at fault and limits out of range", joints, error)


def off_the_line(group, outside):
    """The joints that are not in one ratio with the reference, whose targets are at rest: spec/motion.md, "moving on one line", and chapter 4 if some are outside."""
    leading = [n for n, one in enumerate(group) if one.j_max < INF] or list(range(len(group)))
    numbers = [(one.current[1], one.current[2] if one.j_max < INF else 0, one.target[0]) for one in group]
    first = next(i for i in range(3) if any(numbers[n][i] for n in leading))
    if outside:
        lead = next((n for n in leading if n in outside), leading[0])
    else:
        lead = max(leading, key=lambda n: abs(numbers[n][first]))
    compared = [(0, 1, 2) if one.j_max < INF else (0, 2) for one in group]
    return [n for n, own in enumerate(numbers) if any(own[i]*numbers[lead][j] != own[j]*numbers[lead][i] for i in compared[n] for j in compared[n])]


def named_on_lines(rng, count):
    """Groups on a line with limits per direction, where both kinds of joints, one or none start outside: the error, and that the joint it names is at fault."""
    starts = ((0, 0, 0), (0, 0.5, 0), (0, 1.5, 0), (0, 2, 0), (0, 3.5, 0), (0, 0.9, 1), (0, -1.5, 0), (0, 0, 4), (0, 1.5, 2))
    limits = ((1, 1, 1), (2, 3, 100), (4, 3, 100), (1, 10, 100), (10, 10, 1))
    lower = ({}, {"v_min": -10, "a_min": -10}, {"v_min": -0.5}, {"a_min": -2})
    seen = Counter()
    for _ in range(count):
        start = rng.choice(starts)  # often the same for all, so that they are in one ratio
        group = []
        for _ in range(rng.choice((2, 3))):
            current, target, (v, a, j) = rng.choice((start, start, rng.choice(starts))), (rng.choice((10, 10, 5, -10)), 0, 0), rng.choice(limits)
            own = rng.choice(lower) if rng.random() < 0.6 else {}
            group.append(Joint(current, target, v, a, j if own or rng.random() < 0.7 else INF, mode="line", **own))
        differs = [one.v_min not in (None, -one.v_max) or one.a_min not in (None, -one.a_max) for one in group]
        if not any(differs):
            continue
        beyond = [n for n, one in enumerate(group) if motion.check(*one[:5], one.control, v_min=one.v_min, a_min=one.a_min)]
        out, past = [n for n in beyond if not differs[n]], [n for n in beyond if differs[n]]
        for n, one in enumerate(group):
            alone = attempt(lambda: motion.plan_joints([one]))  # noqa: B023
            require(not isinstance(alone, motion.Error) and (alone[0].recovery > 0) == (n in beyond),
                    "a joint of a line alone", one, alone)
        odd = off_the_line(group, beyond)
        error = attempt(lambda: motion.plan_joints(group))  # noqa: B023
        if odd:
            good, kind = type(error) is motion.NoLine and error.joint in odd, "no ratio"
        elif beyond:
            good, kind = type(error) is motion.NoLine and error.joint == beyond[0], "outside"
        else:
            good, kind = not isinstance(error, motion.Error) or type(error) is motion.NoLine, "none outside"
        require(good, "the error of a line", kind, group, odd, error)
        seen[kind + (", both kinds" if past and out else ", directional" if past else ", equal" if out else "")] += 1
    require(len(seen) == 8 and min(seen.values()) >= 10, "every kind of start on a line", seen)
    return seen


def directions(pool):
    jobs = list(sided_inputs(1500, 5))
    verdicts = pool.map(one_input, jobs, chunksize=16)
    seen, wrong = Counter(good for good, _ in verdicts if good), [why for _, why in verdicts if why]
    needed = ["position", "velocity", "position too long", "velocity too long"] + [f"rule {n}" for n in range(rules.SPEED, rules.REACH + 1)
                                                                                 if n not in (rules.DISTANCE, rules.NOT_HELD)]
    wrong += [f"no input with differing limits is {kind}" for kind in needed if not seen[kind]]
    if seen["refused between two speeds that count as 0"] > 4:
        wrong.append(f"refused between two speeds that count as 0: {seen['refused between two speeds that count as 0']}")
    rng = random.Random(6)
    stopped, (cycles, rested) = directed_stops(1000, 7), directed_loops(rng, 40)
    same = written_out(random.Random(9), 20)
    lone_joints()
    refused_together()
    misled()
    beside_its_own_size()
    beside_its_own_end()
    print(f"limits per direction on lines: {dict(sorted(named_on_lines(random.Random(8), 6000).items()))}")
    met = pool.map(one_group, range(600), chunksize=8)
    groups, wrong = Counter(good for good, _ in met if good), wrong + [why for _, why in met if why]
    wrong += [f"no group of the kind {kind}" for kind in ("time position", "time velocity", "time both controls", "line position", "line velocity") if groups[kind] < 10]
    followed_, braked = directed_groups_followed(rng, 60)
    print(f"limits per direction beside a missing limit: {beside_missing(random.Random(10), 400)} groups")
    print(f"limits per direction in groups: {dict(sorted(groups.items()))}, {followed_} cycles followed, {braked} stops on the way")
    print(f"limits per direction: {len(jobs)} inputs {dict(sorted(seen.items()))}, stops {dict(stopped)}, {cycles} cycles, {rested} loops stopped to rest, {same} cycles with the lower limits written out")
    return wrong


def times():
    """How long `plan_joints` takes for groups with such limits, and for the same ones with equal limits: the least of 3 calls each, in us."""
    rng, taken = random.Random(4), {}
    for _ in range(1500):
        joints, ratios = directed_group(rng)
        if len(joints) < 2:
            continue
        for name, group in (("different", joints), ("equal", [one._replace(v_min=None, a_min=None) for one in joints])):
            if isinstance(attempt(lambda: motion.plan_joints(group)), motion.Error):  # noqa: B023
                continue
            spent = []
            for _ in range(3):
                start = time.perf_counter()
                motion.plan_joints(group)
                spent.append(1e6*(time.perf_counter() - start))
            taken.setdefault(f"{name} limits, {'on a line' if ratios else 'off a line'}", []).append(min(spent))
    for name, spent in sorted(taken.items()):
        spent.sort()
        print(f"{name:32} {len(spent):5} groups, median {spent[len(spent)//2]:6.0f}, 99 % {spent[len(spent)*99//100]:6.0f}, most {spent[-1]:6.0f}")
    return 0


def main():
    jobs = list(enumerate(dict.fromkeys(map(repr, plans()))))
    jobs = [(n, eval(text, {"inf": INF, "nan": NAN})) for n, text in jobs]  # NaN is not equal to itself
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(one_plan, jobs, chunksize=16)
        sideways = directions(pool)
    wrong = [why for _, why in verdicts if why] + sideways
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
    braked = stops(rng, 1500) + exact_stops(random.Random(11), 4000)
    joints()
    print(f"{len(jobs)} plans, {tried} motions followed {dict(seen)}, stops {dict(braked)}, joints; {len(wrong)} failures")
    return 1 if wrong or not jobs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["edges"]:
        if len(sys.argv) != 3:
            sys.exit("edges SEED")
        print(one_group(f"edges {sys.argv[2]}", edges=True)[0])
        sys.exit(0)
    sys.exit(times() if sys.argv[1:] == ["times"] else main())
