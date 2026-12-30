"""Tests planning several joints with the shared library of rattle/ffi, through python/motion.

    MOTION_LIBRARY=build/libmotion.so python tests/checks/check_axes.py

Each joint starts at its start, ends at rest on its target, keeps its limits in between, and all of them
take one time, on one line if asked. The end error is measured by the joint's own distance, however short that is, as
`Arrived` in rattle/motion/specs/Axes.antt says: a joint may not be left standing because another one goes far. The time is compared
with the exact least one, which common.py works out from the way and the limits alone.
"""
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402
from check_multi_axis import line  # noqa: E402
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


def late(m, planned):
    """Whether the motions take longer than the exact least time by more than 2^-38 of it and 2^-40 s, chapter 5 of spec/motion.md, and the 2^-40 that
    the phases of one joint may be longer than the common time."""
    time = Fraction(max(t.duration for t in planned)) * (1 - Fraction(1, 2**52)) / (1 + Fraction(1, 2**40))
    time = (time - Fraction(1, 2**40)) / (1 + Fraction(1, 2**38))
    ways = [(q - p, v, a, j) for p, q, v, a, j in zip(m["start"], m["target"], m["v_max"], m["a_max"], m["j_max"])]
    alone = [line(ways)] if m["line"] else [line([way]) for way in ways]
    return time > 0 and not any(problem and not_shorter(time, problem) for problem in alone)


def not_shorter(time, problem):
    """Whether the least time of `problem` is `time` or more."""
    return compare_position_jerk_time(time, *problem) <= 0


def problems(m, planned):
    wrong = []
    longest = max(abs(q - p) for p, q in zip(m["start"], m["target"]))
    whole = max(t.duration for t in planned)
    lead = max(range(len(planned)), key=lambda i: abs(m["target"][i] - m["start"][i]))
    if len(planned) != len(m["start"]):
        wrong.append(f"{len(planned)} trajectories for {len(m['start'])} joints")
    for i, trajectory in enumerate(planned):
        p0, pf = m["start"][i], m["target"][i]
        v, a, j = m["v_max"][i], m["a_max"][i], m["j_max"][i]
        if trajectory.duration and abs(trajectory.duration - whole) > 1e-12 * whole:
            wrong.append(f"joint {i} takes {trajectory.duration}, not {whole}")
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
        planned = motion.plan_axes(**m)
        for problem in problems(m, planned)[:3] + ["takes longer than it has to"] * late(m, planned):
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
