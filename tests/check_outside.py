"""Tests plans from a state outside the limits (spec/motion.md, chapter 4) through python/motion, in exact fractions.

    python3 tests/check_outside.py                                      the exact checks
    python3 tests/check_outside.py cases > build/outside.txt            the same starts, for oracle/ruckig
    python3 tests/check_outside.py against build/outside_ruckig.txt     the durations and Ruckig's

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. What is checked for each start:
  - the least time back within the limits, worked out here from the closed form in tests/check_recovery.py;
  - before it: the jerk or the acceleration is at its limit or 0, and the speed keeps to the bounds of
    "the way back gets no worse" there, from the samples;
  - from then on every limit, at many times, up to the relative 1e-12 that the library allows at a start;
  - no jump between the parts: neighbouring samples on both sides of the seam;
  - the start and the target, and what `check` says of the start;
  - the duration is rounded up, so the way back is never longer; the order of two ends that are closer than a rounding step;
  - words that are no way back are refused by every function that reads them;
  - the controller from the same starts: the plan's states, a limit lowered on the way, and a protective stop from outside.
"""
import ctypes
import math
import random
import struct
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from check_recovery import reference, wide  # noqa: E402

INF = math.inf
ROOM = 1 + 1e-12
N, SEED = 6000, 20261225
# Ruckig 0.15 on the same starts, to the digits that it prints: (control, start, target, v_max, a_max, j_max, seconds).
KNOWN = [
    ("position", (0, 1.5, 0), (1, 0, 0), 1, 2, 10, 1.30022),
    ("position", (0, 0, 3), (1, 0, 0), 1, 2, 10, 1.580625),
    ("position", (0, 0.99, 1.9), (1, 0, 0), 1, 2, 10, 1.35879),
    ("velocity", (0, 0, 3), (0, 1, 0), 1, 2, 10, 0.575),
]


def require(claim, *what):
    if not claim:
        raise SystemExit(f"failed: {what}")


def settled(v, a, j):
    return 2 * Q(j) * Q(v) + Q(a) * abs(Q(a))


def outside(c):
    control, (_, v, a), _, v_max, a_max, j = c
    if control == "velocity":
        return j < INF and abs(a) > a_max * ROOM
    if j == INF:
        return abs(v) > v_max * ROOM
    return abs(v) > v_max * ROOM or abs(a) > a_max * ROOM or abs(settled(v, a, j)) > 2 * Q(j) * Q(v_max) * Q(ROOM)


def cases(n=N, seed=SEED):
    rng = random.Random(seed)
    out = [case[:6] for case in KNOWN]
    while len(out) < n:
        v_max, a_max = 10 ** rng.uniform(-1, 1), 10 ** rng.uniform(-1, 1.3)
        j = INF if rng.random() < 0.25 else 10 ** rng.uniform(-0.5, 2.5)
        control = "velocity" if j < INF and rng.random() < 0.25 else "position"
        far = rng.choice((1.01, 1.5, 3, 10))
        p, v = rng.uniform(-3, 3), rng.uniform(-far, far) * v_max
        a = 0.0 if rng.random() < 0.2 else rng.uniform(-far, far) * a_max
        target = (0.0, 0.0, 0.0)
        if rng.random() < 0.4:
            target = (rng.uniform(-2, 2), rng.uniform(-.6, .6) * v_max, 0.0)
        case = (control, (p, v, a), target, v_max, a_max, j)
        # The way that it goes too far, at the speed limit: a motion may take 7000 s.
        far_off = abs(v) * ((abs(v) + v_max) / a_max + (0 if j == INF else (abs(a) + 2 * a_max) / j)) \
            + (0 if j == INF else (abs(a) + a_max) ** 3 / j ** 2)
        if outside(case) and far_off < 1000 * v_max:
            out.append(case)
    return out


def least(c):
    """(the least time back, whether the narrow-range limit is used), as numbers near the exact ones."""
    control, (_, v, a), _, v_max, a_max, j = c
    if control == "velocity":
        return (abs(a) - a_max) / j, False
    if j == INF:
        return (abs(v) - v_max) / a_max, False
    row = (v, a, -v_max, v_max, -a_max, a_max, j)
    narrow = not wide(*map(Q, row[2:]))
    if narrow:
        a_max = 2 * math.sqrt(j * v_max) * (1 - 1e-15)
        row = (v, a, -v_max, v_max, -a_max, a_max, j)
    status, _, phases = reference(row)
    if status == "ErrorTrajectoryDuration":  # more than 7000 s
        return INF, narrow
    require(status == "ok", "reference", c, status)
    return float(phases[0]) + math.sqrt(phases[1]) + float(phases[2]), narrow


def close(x, y, scale):
    return abs(x - y) <= 1e-9 * max(1.0, abs(scale))


def check(motion, c, met):
    control, (p0, v0, a0), target, v_max, a_max, j = c
    ask = dict(current=c[1], target=target, v_max=v_max, a_max=a_max, j_max=j, control=control)
    reason = motion.check(**ask)
    require(reason is not None and reason.rule in (17, 18, 19), "the start is not said to be outside", c, reason)
    met[f"rule {reason.rule}"] += 1
    plan = motion.plan(**ask)
    back, narrow = least(c)
    met["narrow"] += narrow
    met[f"{control}, {'no jerk limit' if j == INF else 'jerk limit'}"] += 1
    total, seam = plan.duration, plan.recovery
    require(abs(seam - back) <= 1e-9 * back + 1e-12, "not the least time back", c, seam, back)
    require(0 < seam <= total, "the way back is not part of the motion", c, seam, total)
    start = plan.sample(0)
    require(start.p == p0 and start.v == v0, "another start", c, start)
    require(j == INF or start.a == a0, "another start", c, start)

    # Before the seam.
    positive = max(0.0, a0) if j < INF else 0.0
    negative = max(0.0, -a0) if j < INF else 0.0
    top = max(v_max, v0 + (positive ** 2 / (2 * j) if j < INF else 0))
    low = min(-v_max, v0 - (negative ** 2 / (2 * j) if j < INF else 0))
    ends = max(abs(a0) if j < INF else 0, a_max)
    for k in range(12):
        t = seam * k / 12
        s = plan.sample(t)
        if control == "position":
            require(low - 1e-9 * abs(low) <= s.v <= top + 1e-9 * abs(top), "the bound of the speed", c, t, s)
        require(abs(s.a) <= ends * (1 + 1e-12), "the acceleration leaves its range", c, t, s)
        require(plan.jerk(t) in ((0.0,) if j == INF else (-j, 0.0, j)), "jerk", c, t, plan.jerk(t))

    # From the seam on.
    rest = total - seam
    for k in range(25):
        t = seam + rest * k / 24  # `recovery` is rounded up, so the limits hold at that number too
        s = plan.sample(t)
        if control == "position":
            require(abs(s.v) <= v_max * (1 + 1e-11), "the speed limit after the way back", c, t, s)
        require(abs(s.a) <= a_max * (1 + 1e-11), "the acceleration limit after the way back", c, t, s)
        require(plan.jerk(t) in ((0.0,) if j == INF else (-j, 0.0, j)), "jerk", c, t, plan.jerk(t))

    # The seam: over a short time a state can change by no more than its limits allow.
    step = max(seam, 1e-3) * 1e-10
    x, y = plan.sample(max(0.0, seam - step)), plan.sample(seam + step)
    width = 2 * step
    fast = max(abs(x.v), abs(y.v), v_max)
    require(abs(x.p - y.p) <= 2 * fast * width + 1e-11 * max(1, abs(x.p)), "the position jumps", c, x, y)
    require(abs(x.v - y.v) <= 2 * ends * width + 1e-11 * fast, "the speed jumps", c, x, y)
    if j < INF:
        require(abs(x.a - y.a) <= 2 * j * width + 1e-11 * ends, "the acceleration jumps", c, x, y)

    end = plan.sample(total * (1 + 1e-15) + 1e-12)
    require(close(end.v, target[1], fast) and close(end.a, target[2], ends), "the target", c, end)
    require(control == "velocity" or close(end.p, target[0], max(fast * total, abs(p0))), "the target", c, end)
    if target[1:] == (0, 0):
        require(plan.sample(total + 5).v == 0, "no rest at the end", c)
    # It is the answer again, and a rest of it that is followed is kept.
    cycle = max(total / 50, 1e-6)
    now = plan.sample(3 * cycle)
    again = motion.replan(plan, 3, cycle, **{**ask, "current": now})
    met["kept" if again is plan else "planned again"] += 1
    if again is not plan:
        require(again.duration <= total - 3 * cycle + 1e-9 * total, "a new motion that is not shorter", c)


def stops(motion, met):
    """The protective stop, from accelerations past the limit as well."""
    rng = random.Random(SEED)
    for _ in range(1000):
        v, a_max, j = rng.uniform(-3, 3), 10 ** rng.uniform(-.5, 1), 10 ** rng.uniform(0, 2)
        a = rng.choice((-1, 1)) * rng.uniform(1.01, 5) * a_max
        stop = motion.stop((0.5, v, a), v_max=1, a_max=a_max, j_max=j)
        require(abs(stop.recovery - (abs(a) - a_max) / j) <= 1e-12, "the stop's way back", v, a, a_max, j)
        end = stop.sample(stop.duration + 1)
        require(end.v == 0 and end.a == 0, "the stop does not end at rest", v, a, a_max, j, end)
        met["stops"] += 1


def lowered(motion):
    """A loop over `replan` whose speed limit is lowered below the speed on the way."""
    limits = dict(v_max=1, a_max=2, j_max=10)
    ask = dict(target=(1, 0, 0), **limits)
    state, count, cycles, cycle = motion.State(0.0, 0.0, 0.0), 0, 0, 0.1
    held = motion.plan(current=state, **ask)
    seam = None
    while count * cycle < held.duration:
        if cycles == 8:
            ask["v_max"] = 0.5
            require(abs(state.v) > 0.5, "the limit is not below the speed")
        new = motion.replan(held, count, cycle, state, **ask)
        if new is not held:
            held, count = new, 0
            seam = cycles + held.recovery / cycle if cycles == 8 else seam
        count += 1
        cycles += 1
        before, state = state, held.sample(count * cycle)
        require(abs(state.a - before.a) <= 10 * cycle * (1 + 1e-9), "the loop jumps", cycles, before, state)
        if seam is not None and cycles >= seam:
            require(abs(state.v) <= 0.5 * (1 + 1e-12), "the lowered limit", cycles, state)
        require(cycles < 100, "the loop does not end")
    require(seam is not None and abs(state.p - 1) < 1e-9 and state.v == 0, "the loop does not arrive", state)
    require(cycles == 21, "Ruckig's loop takes 21 cycles", cycles)


def loop(motion, c, rng, met):
    """The controller from a start outside: it follows the plan, takes a limit lowered on the way, and stops from there."""
    control, start, target, v_max, a_max, j = c
    ask = dict(target=target, v_max=v_max, a_max=a_max, j_max=j, control=control)
    plan = motion.plan(start, **ask)
    cycle = 2.0 ** max(-19, min(9, math.floor(math.log2(plan.duration / 40))))
    controller = motion.Controller(cycle)
    state, k, finished = motion.State(*start), 0, False
    lower_at = rng.randrange(1, 120)
    while not finished:
        k += 1
        out = controller.update(state, **ask)
        state, finished = out.state, out.finished
        require(out.new_calculation == (k == 1) and out.time == k * cycle, "the loop does not follow", c, k, out)
        require(state == plan.sample(k * cycle), "the loop's state is not the plan's", c, k, state)
        require(finished == (k * cycle >= plan.duration), "finished", c, k)
        if k == lower_at:
            break
        require(k < 200, "the loop does not end", c)
    met["loops to the end"] += finished

    # A limit below what the state has now. The loop answers what plan answers from here.
    lower = dict(ask)
    if control == "position" and state.v and abs(state.v) > 1e-5:
        lower["v_max"] = max(1e-6, abs(state.v) * rng.uniform(.3, .9))
        lower["target"] = (target[0], 0.0, 0.0)
    elif j < INF and abs(state.a) > 1e-5:
        lower["a_max"] = max(1e-6, abs(state.a) * rng.uniform(.3, .9))
    raw = bytes(controller._raw)
    try:
        fresh = motion.plan(state, **lower)
    except motion.Error as error:
        try:
            controller.update(state, **lower)
        except type(error):
            require(bytes(controller._raw) == raw, "a refused limit changes the controller", c)
            met["lowered: refused"] += 1
        else:
            require(False, "the loop takes what plan refuses", c, lower)
    else:
        now = state
        for k in range(1, 6):
            out = controller.update(now, **lower)
            now = out.state
            require(out.new_calculation == (lower != ask and k == 1), "a lowered limit", c, k, out)
            if lower == ask:
                break
            require(now == fresh.sample(k * cycle), "the loop after a lowered limit", c, k, now)
        met["lowered: outside"] += lower != ask and fresh.recovery > 0
        state = now

    # The protective stop, under an acceleration limit below the present one where there is one.
    limits = dict(v_max=v_max, a_max=a_max, j_max=j)
    if j < INF and abs(state.a) > 1e-5:
        limits["a_max"] = max(1e-6, abs(state.a) * rng.uniform(.3, .9))
    try:
        stop = motion.stop(state, **limits)
    except motion.TrajectoryDuration:
        met["stops too long"] += 1
        return
    controller.stop(**limits)
    met["stops from outside"] += stop.recovery > 0
    k = 0
    while True:
        k += 1
        out = controller.update(None, None, None, None)
        require(out.state == stop.sample(k * cycle) and not out.new_calculation, "the stop", c, limits, k, out)
        if out.finished or k > 60:
            break
    if out.finished:
        require(out.state.v == 0 and out.state.a == 0, "the stop does not end at rest", c, limits, out)
        met["stops at rest"] += 1


def refusals(motion):
    """Starts outside that are still refused, with a reason that is not the start."""
    ask = dict(current=(0, 3, 0), target=(1, 1, -2), v_max=1, a_max=2, j_max=10)
    for broken, rule in ((dict(), 20), (dict(a_max=-1), 5), (dict(target=(1, 2, 0)), 15), (dict(target=(math.nan, 0, 0)), 10)):
        try:
            motion.plan(**{**ask, **broken})
        except motion.InvalidInput as error:
            require(error.reason.rule == rule, "another reason", broken, error.reason)
        else:
            require(False, "an input that breaks a rule of its own is planned", broken)
    try:
        motion.plan(current=(0, 1e8, 0), target=(1, 0, 0), v_max=1, a_max=2, j_max=10)
    except motion.TrajectoryDuration:
        pass
    else:
        require(False, "a way back of more than 7000 s is planned")
    # One step of the ramp's time in binary64 is worth 2.4 times a_max here. Until 2026-12-25 the answer sped up to 0.86 m/s on the way back.
    far = (0, -1887436800000000.25, 1843200000000.000244140625)
    ask = dict(v_max=1e-6, a_max=1e-4, j_max=9e8)
    target = (-1.2884901887999985e18, 0, 0)
    off, one = motion.JointController(0.001), motion.Joint((1.797e308, 1e305, 10), mode="off")
    off.update([one])
    for name, call in (("plan", lambda: motion.plan(far, target, **ask)), ("stop", lambda: motion.stop(far, **ask)),
                       ("update", lambda: motion.Controller(0.001).update(far, target, **ask)),
                       ("plan_joints", lambda: motion.plan_joints([motion.Joint(far, target, **ask)])),
                       # Its stop is refused too, and the start outside alone is not the reason.
                       ("the stop of a joint", lambda: off.stop([(1, 1, 1)]))):
        try:
            call()
        except motion.InvalidInput as error:
            require("too far for a way back" in str(error) and error.reason is None, "another reason", name, error)
        else:
            require(False, "a start too far outside is planned", name)


def rounding(motion):
    """The way back, rounded up, is part of the duration, and what the two times of `span` are where two ends are that close."""
    limits = dict(v_max=0.001049485464316091, a_max=1.7495482468643614e-05, j_max=793581276.3217624)
    short = motion.plan((-0.9782659983105764, 0.0059440635079074, 0), (4.580635329715386e-17, 0.0010494854643160907, 0), **limits)
    require(short.duration - short.recovery < 1e-9, "the main part is not short", short.duration, short.recovery)
    require(short.recovery <= short.duration, "the way back is longer than the motion", short.recovery, short.duration)
    end = short.sample(short.duration)
    require(abs(end.v) <= limits["v_max"] and abs(end.a) <= limits["a_max"], "outside the limits at the duration", end)
    joints = [motion.Joint((0, 0, 1.820720393400498), (0, 0, 0), 1, 1, 1, mode="time", control="velocity"),
              motion.Joint((0, 0.1, 0.2175043436943722), (0, 4.194834762459356, 0.1), 1, 0.6698089469797166, 1.342460231763627,
                           mode="independent", control="velocity")]
    group = motion.plan_joints(joints, min_duration=6.407735473008375)
    whole = motion.span(group)
    require((whole.first, whole.last) == (group[whole.first_joint].duration, group[whole.last_joint].duration), "span", whole)
    require(whole.first == math.nextafter(whole.last, 9), "the ends are not one step apart", whole)


def malformed(motion):
    """Words that are no motion or no way back, for one joint and for one of several."""
    def word(x):
        return struct.unpack("<Q", struct.pack("<d", x))[0]

    raw = motion.plan((0, 0, 0), (1, 0, 0), 1, 1, 1)._raw
    good = dict(lead=1, rate=1.0, d1=1.0, d2=1.0)
    wrong = [dict(good, d1=-1.0), dict(good, d2=-1.0), dict(good, rate=0.0), dict(good, rate=-1.0), dict(good, d1=math.nan),
             dict(good, lead=3), dict(good, lead=2), dict(good, lead=2, d1=math.nan), dict(good, lead=2, d1=-10.0)]
    seconds, state = ctypes.c_double(7.0), motion._State()

    def codes(words, move):
        name = "motion_move_" if move else "motion_"
        read = [motion._function(name + "duration")(words, seconds), motion._function(name + "recovery")(words, seconds)]
        for t in (-0.5, 0.0, 0.5, 1e9):
            read += [motion._function(name + "sample")(words, ctypes.c_double(t), state),
                     motion._function(name + "jerk")(words, ctypes.c_double(t), seconds)]
        return read

    require(set(codes(motion._Trajectory(), False)) == {1} and set(codes(motion._Move(), True)) == {1}, "a motion of zeros is read")
    move = motion.plan_joints([motion.Joint((0, 0.1 * k, 0), (1, 0, 0), 1, 1, 1, mode="time") for k in (1, 2)])[0]._raw
    for plain, several in ((raw, False), (move, True)):
        for case in [good, dict(good, lead=2, d1=0.0), *wrong]:
            words = type(plain).from_buffer_copy(plain)
            words.lead = case["lead"]
            words.way[3], words.way[4], words.way[5] = word(case["rate"]), word(case["d1"]), word(case["d2"])
            seconds.value = 7.0
            read = codes(words, several)
            if case in wrong:
                require(set(read) == {1} and seconds.value == 7.0, "words that are no way back are read", several, case, read)
            else:
                require(set(read[:2] + read[4:]) == {0}, "a way back is refused", several, case, read)


def line(c):
    control, (p, v, a), (pf, vf, af), v_max, a_max, j = c
    if control == "velocity":
        return f"anyvelocity {v!r} {a!r} {vf!r} {af!r} {a_max!r} {j!r}"
    return f"anyposition {p!r} {pf!r} {v!r} {a!r} {vf!r} {af!r} {v_max!r} {a_max!r} {j!r}"


def against(motion, path):
    """Ruckig brakes a start outside with its own way back, so its total can be longer or shorter than this one."""
    answers = {fields[0]: fields[1:] for fields in map(str.split, open(path)) if fields}
    ratios, failed, longer = [], 0, Counter()
    for i, c in enumerate(cases()):
        code, seconds = answers[str(i)][:2]
        if not (code.isdigit() and int(code) == 0 or code in ("Working", "ok")):
            failed += 1
            continue
        _, start, target, v_max, a_max, j = c
        mine = motion.plan(start, target, v_max, a_max, j, c[0]).duration
        ratios.append((mine / float(seconds), c))
        longer[least(c)[1]] += mine > float(seconds) * (1 + 1e-6)
    ratios.sort(key=lambda x: x[0])
    values = [x[0] for x in ratios]
    equal = sum(abs(x - 1) <= 1e-6 for x in values)
    print(f"{len(values)} compared, {failed} refused by Ruckig; as long: {equal}, shorter here: "
          f"{sum(x < 1 - 1e-6 for x in values)}, longer here: {sum(x > 1 + 1e-6 for x in values)}")
    print(f"this / Ruckig: least {values[0]:.6f}, median {values[len(values) // 2]:.6f}, greatest {values[-1]:.6f}")
    print(f"longer here: {longer[True]} in a narrow speed range, {longer[False]} others")
    wide_ones = [x for x in ratios if not least(x[1])[1]]
    for ratio, c in ratios[:3] + wide_ones[-3:] + ratios[-3:]:
        print(f"  {ratio:.6f}  {c}")
    require(len(values) > 0.9 * N and equal > 0.5 * len(values), "Ruckig's answers are not comparable")
    # A longer motion is known only where the way back has the smaller acceleration limit of a narrow speed range.
    require(longer[False] == 0, "longer than Ruckig's in a speed range that is not narrow", longer[False])


def main():
    if sys.argv[1:] == ["cases"]:
        for i, c in enumerate(cases()):
            print(i, line(c))
        return
    import motion
    if len(sys.argv) == 3 and sys.argv[1] == "against":
        against(motion, sys.argv[2])
        return
    met = Counter()
    for *c, seconds in KNOWN:
        got = motion.plan(c[1], c[2], c[3], c[4], c[5], c[0]).duration
        require(abs(got - seconds) <= 6e-6 * seconds, "a duration that is known", c, got, seconds)
    for c in cases():
        check(motion, c, met)
    rng = random.Random(SEED + 1)
    for c in cases()[:2500]:
        loop(motion, c, rng, met)
    stops(motion, met)
    lowered(motion)
    refusals(motion)
    rounding(motion)
    malformed(motion)
    for kind in ("rule 17", "rule 18", "rule 19", "narrow", "kept", "stops", "position, jerk limit", "position, no jerk limit",
                 "velocity, jerk limit", "loops to the end", "lowered: outside", "stops from outside", "stops at rest"):
        require(met[kind] >= 50, "too few cases of a kind", kind, met)
    print("checked:", ", ".join(f"{kind}: {n}" for kind, n in sorted(met.items())))


if __name__ == "__main__":
    main()
