"""Tests planning several joints with the shared library of rattle/ffi, through python/motion.

    MOTION_LIBRARY=build/libmotion.so python tests/checks/check_axes.py

Each joint starts at its start, ends at rest on its target, keeps its limits in between, and all of them
take one time, on one line if asked: the least time of the slowest joint, or of the line, which is compared with
its formula in fractions. The end error is measured by the joint's own distance, however short that is, as
`Arrived` in rattle/motion/specs/Axes.antt says: a joint may not be left standing because another one goes far.
"""
import math
import random
import struct
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402
from check_multi_axis import line as line_of  # noqa: E402
from common import compare_position_jerk_time  # noqa: E402

MOVES = 400
SAMPLES = 60


def between(rng, low, high):
    return math.exp(rng.uniform(math.log(low), math.log(high)))


def move(rng):
    """The arguments of motion.plan_axes for a random joint move."""
    joints = rng.choice((1, 2, 3, 6, 7, 43))
    start = [rng.uniform(-3, 3) for _ in range(joints)]
    # About one joint in eight does not move, and one in four has a short way.
    target = []
    for p in start:
        kind = rng.random()
        d = 0.0 if kind < 0.125 else between(rng, 1e-12, 1e-3) if kind < 0.375 else between(rng, 1e-3, 30)
        target.append(p + rng.choice((-1, 1)) * d)
    return dict(start=start, target=target, line=rng.random() < 0.5,
                v_max=[between(rng, 0.1, 20) for _ in start], a_max=[between(rng, 0.1, 50) for _ in start],
                j_max=[between(rng, 1, 500) for _ in start])


def short_moves():
    """Moves that the wrong programs of tests/attacks/axes leave out, and shorter ones."""
    one = dict(v_max=1.0, a_max=1.0, j_max=1.0)
    fast = dict(v_max=9.9e8, a_max=9.9e8, j_max=9.9e8)
    for joints in ([(1e-8, one)], [(-1e-8, one)], [(0.02, one), (6e12, fast)], [(6e12, fast), (-0.02, one)],
                   [(5e-9, one), (1.0, one)], [(1e-100, one)], [(1e-300, one), (1e-8, one)], [(1e-12, one), (6e12, fast)]):
        for line in (False, True):
            yield dict(start=[0.0] * len(joints), target=[d for d, _ in joints], line=line,
                       **{name: [limits[name] for _, limits in joints] for name in one})


def missed(trajectory, p0, pf, j):
    """Whether the phases of one joint end further from its target than `Arrived` allows for its own distance."""
    p0, pf = Fraction(p0), Fraction(pf)
    reach = 24 * abs(pf - p0) / 2**53 + Fraction(1, 2**1034)
    if trajectory.duration == 0:
        return abs(pf - p0) > reach
    # The last binary64 time before the end. What is left to go is under j dt^3, and a sample is rounded toward zero.
    t = math.nextafter(trajectory.duration, 0.0)
    rest = Fraction(j) * (2 * Fraction(math.ulp(t))) ** 3
    grain = Fraction(math.ulp(max(abs(float(p0)), abs(float(pf)))))
    return abs(Fraction(trajectory.sample(t).p) - pf) > reach + rest + grain


def row(trajectory):
    """The numbers of the phases r h r c r h r, whose jerks are k 0 -k 0 -k 0 k: (r, h, c, k), and whether both halves are the same."""
    k, _, r, h, c, *half = (Fraction(struct.unpack("d", struct.pack("Q", word))[0]) for word in trajectory._raw.words[6:13])
    return (r, h, c, k), half == [r, h]


def past_a_limit(trajectory, v, a, j):
    """What the phases themselves pass, in fractions, or None: the jerk limit may not be passed at all, the other two by 5 roundings (chapter 11)."""
    (r, h, c, k), even = row(trajectory)
    room = 1 + Fraction(5, 2**53)
    if min(r, h, c, k) < 0 or not even:
        return "has phases that are none"
    if k > Fraction(j):
        return "passes its jerk limit"
    if k * r > room * Fraction(a):
        return "passes its acceleration limit"
    if k * r * (r + h) > room * Fraction(v):
        return "passes its speed limit"
    return None


def off_the_least(m, whole):
    """What is wrong with the time `whole` that all joints take, or None. The least one is that of the slowest joint alone, or of the
    longest way under the limits of the line (chapter 5 of spec/motion.md). It may be longer by the `duration` of the table in chapter 11 and by
    the 2^-40th of a joint that does not lead, and shorter only as far as the errors allow, here a 2^-45th."""
    ways = [(q - p, v, a, j) for p, q, v, a, j in zip(m["start"], m["target"], m["v_max"], m["a_max"], m["j_max"]) if abs(q - p) > 2.0**-1034]
    if m["line"]:
        problems = [line_of(ways)] if ways else []
    else:
        problems = [(abs(Fraction(d)), Fraction(v), Fraction(a), Fraction(j)) for d, v, a, j in ways]
    whole = Fraction(whole)
    late = (whole / (1 + Fraction(1, 2**40)) - Fraction(1, 2**40)) / (1 + Fraction(1, 2**38))
    if whole and all(compare_position_jerk_time(late, *problem) > 0 for problem in problems):
        return f"{float(whole)} s is longer than the least time"
    if any(compare_position_jerk_time(whole * (1 + Fraction(1, 2**45)), *problem) < 0 for problem in problems):
        return f"{float(whole)} s is shorter than the least time"
    return None


def problems(m, planned):
    wrong = []
    longest = max(abs(q - p) for p, q in zip(m["start"], m["target"]))
    whole = max(t.duration for t in planned)
    lead = max(range(len(planned)), key=lambda i: abs(m["target"][i] - m["start"][i]))
    if len(planned) != len(m["start"]):
        wrong.append(f"{len(planned)} trajectories for {len(m['start'])} joints")
    off = off_the_least(m, whole)
    if off:
        wrong.append(off)
    for i, trajectory in enumerate(planned):
        p0, pf = m["start"][i], m["target"][i]
        v, a, j = m["v_max"][i], m["a_max"][i], m["j_max"][i]
        if trajectory.duration and abs(trajectory.duration - whole) > 1e-12 * whole:
            wrong.append(f"joint {i} takes {trajectory.duration}, not {whole}")
        passed = past_a_limit(trajectory, v, a, j)
        if passed:
            wrong.append(f"joint {i} {passed}")
        first = trajectory.sample(0.0)
        # A joint without phases is at its target from the start; `missed` says whether it may be.
        if trajectory.duration and (first.p, first.v, first.a) != (p0, 0.0, 0.0):
            wrong.append(f"joint {i} starts at {first}, not at {p0}")
        previous = first
        for k in range(1, SAMPLES + 1):
            s = trajectory.sample(whole * k / SAMPLES)
            if abs(s.v) > v * (1 + 1e-12) or abs(s.a) > a * (1 + 1e-12):
                wrong.append(f"joint {i} passes a limit: {s}")
            if abs(s.a - previous.a) > j * whole / SAMPLES * (1 + 1e-9) + 1e-9 * a:
                wrong.append(f"joint {i} passes its jerk limit at {k}")
            previous = s
            if m["line"] and longest:
                share = (planned[lead].sample(whole * k / SAMPLES).p - m["start"][lead]) / (
                    m["target"][lead] - m["start"][lead])
                if abs(s.p - p0 - share * (pf - p0)) > 1e-7 * max(1.0, longest):
                    wrong.append(f"joint {i} leaves the line at {k}")
        # Just before the end the exact motion is on the target up to the proved tolerance; after it, exactly there.
        if missed(trajectory, p0, pf, j):
            wrong.append(f"joint {i} does not arrive at {pf} by itself")
        last = trajectory.sample(whole * (1 + 1e-9) + 1e-9)
        if (last.p, last.v, last.a) != (pf, 0.0, 0.0):
            wrong.append(f"joint {i} rests at {last}, not at {pf}")
    return wrong


def refusals():
    ok = dict(start=[0.0, 1.0], target=[1.0, 1.0], v_max=[1.0] * 2, a_max=[1.0] * 2, j_max=[1.0] * 2)
    bad = motion.InvalidInput
    yield dict(ok, v_max=[1.0, -1.0]), bad
    yield dict(ok, j_max=[1.0, 1e9]), bad
    yield dict(ok, v_max=[0.0, 1.0]), motion.NoMotion
    yield dict(ok, v_max=[math.inf, 1.0], a_max=[math.inf, 1.0], j_max=[math.inf, 1.0]), motion.Unbounded
    yield dict(ok, a_max=[1.0, math.nan]), bad
    yield dict(ok, start=[0.0, math.nan]), bad
    yield dict(ok, target=[math.inf, 1.0]), bad
    yield dict(ok, start=[-1.7e308, 0.0], target=[1.7e308, 0.0]), bad
    # The exact difference is below 2^1024, but it rounds to infinity.
    yield dict(ok, start=[-(2.0**1023 - 2.0**970), 0.0], target=[2.0**1023, 0.0]), bad
    yield dict(ok, target=[1.0]), bad
    yield dict(ok, a_max=1.0), bad
    yield dict(ok, start=["a", 0.0]), bad
    yield dict(start=[], target=[], v_max=[], a_max=[], j_max=[]), bad
    yield dict(ok, target=[1e6, 1.0], v_max=[1e-3, 1.0]), motion.TrajectoryDuration


def main():
    rng = random.Random(20261224)
    failures = 0
    moves = [move(rng) for _ in range(MOVES)] + list(short_moves())
    for number, m in enumerate(moves):
        for problem in problems(m, motion.plan_axes(**m))[:3]:
            failures += 1
            print(f"move {number}: {problem}")
    count = 0
    for arguments, expected in refusals():
        for line in (False, True):
            count += 1
            try:
                motion.plan_axes(**arguments, line=line)
            except expected:
                continue
            except motion.Error as other:
                print(f"{arguments}: {type(other).__name__}, not {expected.__name__}")
            else:
                print(f"{arguments}: planned, not {expected.__name__}")
            failures += 1
    print(f"{len(moves)} joint moves and {count} refusals, {failures} failures")
    return failures > 0


if __name__ == "__main__":
    sys.exit(main())
