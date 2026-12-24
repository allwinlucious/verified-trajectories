"""Tests planning several joints with the shared library of rattle/ffi, through python/motion.

    MOTION_LIBRARY=build/libmotion.so python tests/check_axes.py

The profiles are those of rattle/multi_axis, which tests/check_multi_axis.py checks exactly. This looks at what the
library adds: each joint starts at its start, ends at rest on its target, keeps its limits in between, and all of them
take one time, on one line if asked.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

MOVES = 400
SAMPLES = 60


def between(rng, low, high):
    return math.exp(rng.uniform(math.log(low), math.log(high)))


def move(rng):
    """The arguments of motion.plan_axes for a random joint move."""
    joints = rng.choice((1, 2, 3, 6, 7, 32))
    start = [rng.uniform(-3, 3) for _ in range(joints)]
    # About one joint in eight does not move.
    target = [p if rng.random() < 0.125 else p + rng.choice((-1, 1)) * between(rng, 1e-3, 30) for p in start]
    return dict(start=start, target=target, line=rng.random() < 0.5,
                v_max=[between(rng, 0.1, 20) for _ in start], a_max=[between(rng, 0.1, 50) for _ in start],
                j_max=[between(rng, 1, 500) for _ in start])


def problems(m, planned):
    wrong = []
    longest = max(abs(q - p) for p, q in zip(m["start"], m["target"]))
    reach = 1.2e-8 + longest * 2.0**-47 + 1e-12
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
        if (first.p, first.v, first.a) != (p0, 0.0, 0.0):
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
        near = trajectory.sample(math.nextafter(trajectory.duration, 0.0))
        if abs(near.p - pf) > reach + v * 1e-12:
            wrong.append(f"joint {i} arrives at {near.p}, not {pf}")
        last = trajectory.sample(whole * (1 + 1e-9) + 1e-9)
        if (last.p, last.v, last.a) != (pf, 0.0, 0.0):
            wrong.append(f"joint {i} rests at {last}, not at {pf}")
    return wrong


def refusals():
    ok = dict(start=[0.0, 1.0], target=[1.0, 1.0], v_max=[1.0] * 2, a_max=[1.0] * 2, j_max=[1.0] * 2)
    bad = motion.InvalidInput
    yield dict(ok, v_max=[1.0, 0.0]), bad
    yield dict(ok, j_max=[1.0, math.inf]), bad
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
    yield {name: [1.0] * 33 for name in ok}, bad
    yield dict(ok, target=[1e6, 1.0], v_max=[1e-3, 1.0]), motion.TrajectoryDuration


def main():
    rng = random.Random(20261224)
    failures = 0
    for number in range(MOVES):
        m = move(rng)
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
    print(f"{MOVES} joint moves and {count} refusals, {failures} failures")
    return failures > 0


if __name__ == "__main__":
    sys.exit(main())
