"""Tests that the shared library refuses words that are not a trajectory.

    MOTION_LIBRARY=rattle/bazel-bin/ffi/motion_shared python3 tests/checks/check_library_words.py

`sample` and `duration` take any words. A word of infinity or NaN, a row that is not one of the
eight, or a flip other than 0 or 1 is not a trajectory, and both must answer InvalidInput for it (`specs.Wellformed` in
rattle/motion/specs/Lib.antt). The exact arithmetic reads such a word as a number of size 2^1024
or more, so without the refusal it would return made-up finite values. Trajectories that `plan` made must still be
sampled.

The same holds of the way back into the limits before a motion: words that a plan does not write are refused by every function,
at every time, and so is a main part that is no motion at a time on the way back.

A motion next to a jump of the least time has to end at its target by its own words, also where the limit that it is under was raised.

It also checks the smallest moves without a jerk limit, relative to their own size. check_library.py allows 1e-6 and cannot see
a motion that stands still.
"""
import ctypes
import math
import random
import struct
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402

WORDS = ("p0", "v0", "a0", "pf", "vf", "af", "j", "lim", "w0", "w1", "w2", "w3", "w4")
INF = 0x7FF0000000000000
NAN = 0x7FF8000000000000
SIGN = 0x8000000000000000
# Infinity and NaNs of either sign, quiet and signalling, and the last NaN.
BAD = {"+inf": INF, "-inf": INF | SIGN, "nan": NAN, "-nan": NAN | SIGN, "snan": INF | 1,
       "last-nan": 0x7FFFFFFFFFFFFFFF, "-last-nan": 0xFFFFFFFFFFFFFFFF}


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def forged(row=0, flip=0, **words):
    raw = motion._Trajectory()
    raw.row, raw.flip = row, flip
    for name, value in words.items():
        raw.words[WORDS.index(name)] = value
    return motion.Trajectory(raw)


def copy(trajectory):
    raw = motion._Trajectory()
    ctypes.memmove(ctypes.byref(raw), ctypes.byref(trajectory._raw), ctypes.sizeof(raw))
    return motion.Trajectory(raw)


def answer(call):
    """The value, or the name of the error."""
    try:
        return call()
    except motion.Error as error:
        return type(error).__name__


def refused(trajectory):
    """Both functions refuse the words."""
    return [f"{name} answered {got!r}"
            for name, got in (("duration", answer(lambda: trajectory.duration)),
                              ("sample(0)", answer(lambda: trajectory.sample(0.0))),
                              ("sample(1)", answer(lambda: trajectory.sample(1.0))))
            if got != "InvalidInput"]


def planned():
    """One motion of every row that is planned. Row 4 is that of `plan_axes`."""
    inf = math.inf
    return {
        0: motion.plan((0, 0, 0), (0, 1, 0), 1, 1, inf, "velocity"),
        1: motion.plan((0, 0, 0.25), (0, 1, 0), 1, 1, 1, "velocity"),
        2: motion.plan((0, 0.5, 0), (1, 0, 0), 1, 1, inf),
        3: motion.plan((0, 0, 0.25), (1, 0, 0), 1, 1, 1),
        4: motion.plan_axes([0], [1], [1], [1], [1])[0],
        7: motion.plan((0, 0, 0.25), (1, 0, 0), 1, 1, 1, tolerance=.1),
        8: motion.plan((0, 0.5, 0), (1, 0, 0), 1, 1, inf, tolerance=.1),
    }


def readers(trajectory):
    """Every function that reads a motion: in a time before the end of the way back, at its end and later."""
    calls = {"duration": lambda: trajectory.duration, "recovery": lambda: trajectory.recovery, "phases": lambda: trajectory.phases(),
             "extrema": lambda: trajectory.extrema(), "first_time_at": lambda: trajectory.first_time_at(0.5),
             "first_time_at_speed": lambda: trajectory.first_time_at_speed(0.5)}
    for t in (0.0, 0.5, 1.0, 3.0):
        calls[f"sample({t})"] = lambda t=t: trajectory.sample(t)
        calls[f"jerk({t})"] = lambda t=t: trajectory.jerk(t)
    return {name: answer(call) for name, call in calls.items()}


def ways(expect):
    """Words of a way back, with one joint and among several."""
    def broken(raw, **values):
        changed = type(raw)()
        ctypes.memmove(ctypes.byref(changed), ctypes.byref(raw), ctypes.sizeof(raw))
        for name, value in values.items():
            if name == "main":
                ctypes.memset(ctypes.byref(changed), 0, type(raw).lead.offset)
                if isinstance(changed, motion._Move):
                    changed.shared = raw.shared
            elif name in ("lead", "down"):
                setattr(changed, name, value)
            else:
                changed.way[("p0", "v0", "a0", "rate", "d1", "d2").index(name)] = value
        return changed

    def every(name, held, **values):
        got = readers(type(held)(broken(held._raw, **values)))
        expect(f"{name}, {values}", [f"{call} answered {found!r}" for call, found in got.items() if found != "InvalidInput"])

    inside, ramp = ((0, 0, 0), (1, 0, 0), 1, 1, 1), ((0, 0, 2), (3, 0, 0), 2, 1, 1)
    hold = ((0, 2, 0), (5, 0, 0), 1, 1, math.inf)
    partner = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
    # With a target in motion, so that also a group without a way back shares the motion.
    moving = motion.Joint((0, 0, 0), (1, 0.5, 0), 1, 1, 1)
    for name, case in (("no way back", inside), ("a ramp", ramp), ("a hold", hold)):
        single = motion.plan(*case)
        for kind, held in (("alone", single), ("own", motion.plan_joints([motion.Joint(*case, mode="independent")])[0]),
                           ("in a group", motion.plan_joints([motion.Joint(*case), partner])[0]),
                          ("in a group in motion", motion.plan_joints([motion.Joint(*case), moving])[0])):
            label = f"{name}, {kind}"
            if kind == "in a group in motion":
                expect(f"{label}: shares the motion", [] if held._raw.shared == 1 else [f"shared is {held._raw.shared}"])
            answers = readers(held)
            refused_calls = {call for call, found in answers.items() if found == "InvalidInput"}
            asked = {"phases", "extrema", "first_time_at", "first_time_at_speed"} if name != "no way back" else set()
            expect(label, [] if refused_calls == asked and (held.recovery > 0) == (name != "no way back") else [f"answered {answers}"])
            every(label, held, main=0)
            if name == "no way back":
                for word in ("down", "p0", "v0", "a0", "rate", "d1", "d2"):
                    every(label, held, **{word: 1})
                    if word != "down":
                        every(label, held, **{word: NAN})
            else:
                for word in ("p0", "v0", "a0", "rate", "d1", "d2"):
                    for bad in BAD.values():
                        every(label, held, **{word: bad})
                every(label, held, lead=0)
                every(label, held, lead=3)
                every(label, held, down=2)
                every(label, held, rate=0)
                every(label, held, d2=bits(-1.0))
                if name == "a hold":
                    every(label, held, a0=bits(1.0))
                    every(label, held, d1=bits(1.0))


def small_move(d):
    """What is wrong with the move from 0 to d without a jerk limit, |d| <= 1: it takes 2 sqrt(|d|), and at half that
    time it is half way."""
    trajectory = motion.plan((0, 0, 0), (d, 0, 0), 1, 1)
    lasts = 2 * math.sqrt(abs(d))
    half = trajectory.sample(lasts / 2)
    wrong = []
    if trajectory._raw.row != 2:
        wrong.append(f"plan used row {trajectory._raw.row}, not 2")
    if not math.isclose(trajectory.duration, lasts, rel_tol=1e-12):
        wrong.append(f"it takes {trajectory.duration!r}, not {lasts!r}")
    if not math.isclose(half.p, d / 2, rel_tol=1e-12):
        wrong.append(f"at half time it is at {half.p!r}, not {d / 2!r}")
    if not math.isclose(trajectory.sample(trajectory.duration * (1 - 2**-20)).p, d, rel_tol=1e-9):
        wrong.append("it does not arrive")
    return wrong


def beside_ramp(rng, least, most):
    """What is wrong with a plan next to the jump at a single ramp, under an acceleration limit from `least` to `most`: its words, in exact numbers, end
    within the row "by position, no jerk limit" of the target. Whether the words have another rate than the limit given."""
    a, size = rng.uniform(least, most), 10**rng.uniform(1, 6)
    v0, vf = rng.uniform(0.1, 1)*size, rng.uniform(0.1, 1)*size
    ramp = (Fraction(vf)**2 - Fraction(v0)**2) / (2*Fraction(a))
    d = float(ramp*(1 + Fraction(10**rng.uniform(-14.2, -12.7))*(1 if vf < v0 else -1)))
    raw = motion.plan((0, v0, 0), (d, vf, 0), 3*size, a, math.inf)._raw
    if raw.row != 2:
        return [f"row {raw.row}"], False
    rate, t1, t2, t3 = (Fraction(struct.unpack("<d", struct.pack("<Q", raw.words[WORDS.index(name)]))[0]) for name in ("lim", "w0", "w1", "w2"))
    pull = -rate if raw.flip else rate
    peak = Fraction(v0) + pull*t1
    end = peak - pull*t3
    way = (Fraction(v0) + peak)*t1/2 + peak*t2 + (peak + end)*t3/2
    row = (Fraction(3*size)/2**48 + Fraction(8, 2**53)*max(abs(Fraction(v0)), abs(Fraction(vf)), abs(peak)))*(t1 + t2 + t3) + abs(Fraction(d))/2**49
    far = abs(way - Fraction(d))
    return ([] if far <= row else [f"{v0, vf, d, a} ends {float(far/row)} times the row off the target"]), rate != Fraction(a)


def off_pace(joints, plans, pace):
    """What is wrong with the duration of a group under this pace, exactly. A joint at rest at its target is not part of the group."""
    times = {plan.duration for joint, plan in zip(joints, plans) if joint.current != joint.target or any(joint.current[1:])}
    if len(times) != 1:
        return [f"{pace}: lasts {times}, {joints}"] if times else []
    lasts, least = Fraction(times.pop()), Fraction(pace.get("min_duration", 0))
    if lasts < least or lasts > 7000:
        return [f"{pace}: lasts {float(lasts)!r}, {joints}"]
    if "cycle" in pace:
        end = plans.cycles * Fraction(pace["cycle"])
        if end < least or not (end <= lasts and (lasts == 0 or Fraction(math.nextafter(float(lasts), 0.0)) < end)):
            return [f"{pace}: {plans.cycles} cycles in {float(lasts)!r}"]
    return []


def faint_group(rng, pace):
    """None if no motion was found. Else what is wrong with a group under a jerk limit whose accelerations are far below 1e-60, or whose whole motion is that small: it begins and ends
    with those that were asked for, and can be sampled all along."""
    small = lambda least, most: rng.choice((-1, 0, 1))*10**rng.uniform(least, most)
    whole = rng.random() < 0.5
    there, v = rng.random() < 0.3, rng.choice((0, 1, rng.random()))
    joints = [motion.Joint((0, 0, small(-307.9, -290)), (0, 0, small(-307.9, -290)), 1, 1, 10**rng.uniform(0, 8.9)) if whole else
              motion.Joint((0, v, small(-300, -61)), (0 if there else rng.uniform(1, 2), v, small(-300, -61)), 2, 1, 10**rng.uniform(0, 2)) for _ in range(rng.randint(1, 3))]
    try:
        plans = motion.plan_joints(joints, **pace)
    except motion.TrajectoryDuration:
        return None
    except motion.Error as error:
        return [f"{joints}: {type(error).__name__}"]
    wrong = off_pace(joints, plans, pace)
    for joint, plan in zip(joints, plans):
        lasts = answer(lambda: plan.duration)
        if isinstance(lasts, str):
            wrong.append(f"{joints}: the duration is {lasts}")
            continue
        got = [answer(lambda: plan.sample(t)) for t in (0.0, lasts/3, lasts*0.7, lasts, 2*lasts)]
        if any(isinstance(state, str) for state in got):
            wrong.append(f"{joints}: sampled as {got}")
        elif len(joints) > 1 and (got[0].a, got[4].a) != (joint.current[2], joint.target[2]):
            wrong.append(f"{joints}: accelerations {got[0].a}, {got[4].a}")
    return wrong


def check():
    failures = []
    checked = 0

    def expect(name, problems):
        nonlocal checked
        checked += 1
        failures.extend(f"{name}: {problem}" for problem in problems)

    # Forged words.
    expect("row 0, j = inf, w1 = inf", refused(forged(j=INF, w1=INF)))
    expect("row 0, j = 4, w1 = inf", refused(forged(j=bits(4.0), w1=INF)))
    expect("row 0, j = 4, w1 = nan", refused(forged(j=bits(4.0), w1=NAN)))
    expect("row 0, j = nan", refused(forged(j=NAN)))

    plans = planned()
    for row, trajectory in plans.items():
        if trajectory._raw.row != row:
            expect(f"planned row {row}", [f"plan used row {trajectory._raw.row}"])
        # What plan made is sampled, before and after the end.
        answers = [answer(lambda: (trajectory.duration,))]
        answers += [answer(lambda: trajectory.sample(t)) for t in (0.0, 0.5, 1e3)]
        expect(f"planned row {row}",
               [f"answered {got!r}" for got in answers
                if isinstance(got, str) or not all(map(math.isfinite, got))])
        # One word of it changed to infinity or NaN is refused, whichever word.
        for index, name in enumerate(WORDS):
            for kind, word in BAD.items():
                broken = copy(trajectory)
                broken._raw.words[index] = word
                expect(f"row {row}, {name} = {kind}", refused(broken))
        # So is a row that does not exist.
        for other in (9, 10, 99, 2**31, 2**32 - 1):
            broken = copy(trajectory)
            broken._raw.row = other
            expect(f"row {row} relabelled {other}", refused(broken))
        # And a flip that is neither 0 nor 1.
        for flip in (2, 3, 2**31, 2**32 - 1):
            broken = copy(trajectory)
            broken._raw.flip = flip
            expect(f"row {row}, flip = {flip}", refused(broken))

    # A phase of negative length is none, in every function. These words are lengths of phases in the row they are of.
    lengths = {0: ("w1",), 1: ("w0", "w1", "w2"), 2: ("w0", "w1", "w2"), 3: ("w2", "w3"), 4: ("w0", "w1", "w2", "w3", "w4")}
    lengths[7], lengths[8] = lengths[3], lengths[2]
    for row, trajectory in plans.items():
        for name in lengths[row]:
            broken = copy(trajectory)
            broken._raw.words[WORDS.index(name)] = bits(-1.0)
            got = readers(broken)
            expect(f"planned row {row}, {name} negative",
                   [f"{call} answered {found!r}" for call, found in got.items() if found != "InvalidInput"])

    # The same of the motion that a joint shares with its group. Its words follow the 14 of a joint's own motion: kind and
    # direction, then t, j, six of the states, the weight, l0 to l4 and h0 to h4.
    l0, l1, h1 = 14 + 10, 14 + 11, 14 + 16
    for kind, control, start, target, jerk, words in ((0, "position", (0, 0, 0), (1, 0.5, 0), 1, (l1, h1)),
                                                      (1, "velocity", (0, 0, 0), (0, 1, 0), 1, (l0,)),
                                                      (2, "position", (0, 0, 0), (1, 0.5, 0), math.inf, (l0,))):
        joint = motion.Joint(start, target, 2, 1, jerk, control=control)
        held = motion.plan_joints([joint, joint])[0]
        expect(f"a group of the kind {kind}", [] if held._raw.shared == 1 and held._raw.words[14] % 2**32 == kind
               else [f"shared {held._raw.shared}, kind {held._raw.words[14] % 2**32}"])
        for index in words:
            raw = type(held._raw)()
            ctypes.memmove(ctypes.byref(raw), ctypes.byref(held._raw), ctypes.sizeof(raw))
            raw.words[index] = bits(-1.0)
            got = readers(type(held)(raw))
            expect(f"a group of the kind {kind}, word {index} negative",
                   [f"{call} answered {found!r}" for call, found in got.items() if found != "InvalidInput"])

    ways(expect)

    for size in (2.0**-74, 2.0**-100, 2.0**-190):
        for d in (size, -size):
            expect(f"a move of {d!r}", small_move(d))

    # Next to a jump the answer may be under limits raised by a hair, but by none from 1e9 on.
    rng = random.Random(5)
    for least, most in ((1e-6, 1e8), (999999999.0, 999999999.9998), (999999999.9998, 999999999.9999998)):
        raised = 0
        for _ in range(1500):
            wrong, other = beside_ramp(rng, least, most)
            raised += other
            expect("a plan next to a jump", wrong)
        expect(f"plans next to a jump from {least} to {most}", [] if raised > 100 else [f"only {raised} are under raised limits"])

    groups = [faint_group(rng, {}) for _ in range(1500)]
    for wrong in groups:
        expect("faint accelerations", wrong or [])
    expect("faint accelerations", [] if groups.count(None) <= 15 else [f"{groups.count(None)} of 1500 groups have no answer"])
    # The same at a pace, which holds exactly. Also with a joint that is at its target, and where the least duration is as small as the motions.
    paced = []
    for _ in range(1500):
        least = rng.choice((0, 10**rng.uniform(-300, -1), rng.uniform(1, 6)))
        cycle = rng.choice((1e-6, 1e-3, 0.01, 10**rng.uniform(-6, 1)))
        paced.append(faint_group(rng, {"min_duration": max(least, 5e-324)} if rng.random() < 0.4 else {"min_duration": max(least, 5e-324), "cycle": cycle}))
    for wrong in paced:
        expect("faint accelerations at a pace", wrong or [])
    expect("faint accelerations at a pace", [] if paced.count(None) <= 15 else [f"{paced.count(None)} of 1500 groups have no answer"])
    # However small a move is, it takes a cycle. A least duration of 7000 s and one of a float less are possible.
    for size, cycles in ((0.0, 0), (5e-324, 1), (2.0**-1000, 1), (2.0**-210, 1), (2.0**-70, 1), (1e-9, 4)):
        for jerk in (1.0, math.inf):
            for least in (None, 5e-324, 0.0025):
                pace = {"cycle": 0.001} | ({} if least is None else {"min_duration": least})
                joints = [motion.Joint((0, 0, 0), (size, 0, 0), 1, 1, jerk)]*2
                plans = answer(lambda: motion.plan_joints(joints, **pace))
                count = None if size == 0 else max(3 if least == 0.0025 else 1, 1 if jerk == math.inf else cycles)
                expect(f"a move of {size} with a jerk limit of {jerk} at the pace {pace}",
                       [f"{plans}"] if isinstance(plans, str) else [f"{plans.cycles} cycles, not {count}"] if plans.cycles != count else off_pace(joints, plans, pace))
    for least in (6999.0, math.nextafter(7000, 0), 7000.0):
        for jerk in (1.0, math.inf):
            for cycle in ({}, {"cycle": 0.5}, {"cycle": 1000.0}):
                pace = {"min_duration": least} | cycle
                joints = [motion.Joint((0, 0, 0), (d, 0, 0), 1, 1, jerk) for d in (1, 2)]
                plans = answer(lambda: motion.plan_joints(joints, **pace))
                expect(f"the pace {pace} with a jerk limit of {jerk}", [plans] if isinstance(plans, str) else off_pace(joints, plans, pace))
    # A joint without a jerk limit goes on to its very target if that takes hardly longer, but not past the end of a cycle, nor past the only time
    # at which another joint has a motion.
    for way in (0.25, 0.25 + 1e-16, 0.250000000000001):
        for count in (1, 2):
            joints = [motion.Joint((0, 0, 0), (way, 0, 0), 1, 1)]*count
            plans = answer(lambda: motion.plan_joints(joints, cycle=0.001))
            expect(f"{count} joints over {way} in cycles", [plans] if isinstance(plans, str) else off_pace(joints, plans, {"cycle": 0.001}))
    for jerk in (0.5, 1, 10, 1000):
        joints = [motion.Joint((0, 0, 1), (0.5, 1, 1), 2, 1, jerk), motion.Joint((0, 0, 0), (0.250000000000001, 0, 0), 1, 1)]
        plans = answer(lambda: motion.plan_joints(joints))
        expect(f"a joint that can only take 1 s, with a jerk limit of {jerk}",
               [] if not isinstance(plans, str) and abs(plans[0].duration - 1) < 1e-11 else [f"{plans}"])
    # What was left out takes no longer than it has to beside an ordinary acceleration.
    for b, f in ((1e-65, 3.0), (-1e-65, 3.0), (0.0, 3.0)):
        plan = answer(lambda: motion.plan_joints([motion.Joint((0, 0, b), (0.5, 1.5, f), 4, 3, 3)]*2)[0])
        lasts = plan if isinstance(plan, str) else plan.duration
        expect(f"a ramp from {b}", [] if not isinstance(lasts, str) and abs(lasts - 1) < 1e-11 else [f"{lasts}"])
    # What is too small for the planner to see still counts for the rules: 2 j v + a^2 is past 2 j v_max.
    for v, a in ((1e-65, -1.0), (-1e-65, 1.0)):
        joint = motion.Joint((0, 0, 0), (1, v, a), 1, 1, 0.5)
        for name, call in (("plan", lambda: motion.plan(*joint[:5])), ("plan_joints", lambda: motion.plan_joints([joint]*2))):
            got = answer(call)
            expect(f"{name} to a speed {v}", [] if got == "InvalidInput" else [f"{got!r}"])

    for failure in failures:
        print(failure)
    print(f"{checked} checks, {len(failures)} failures")
    return 1 if failures or not checked else 0


if __name__ == "__main__":
    sys.exit(check())
