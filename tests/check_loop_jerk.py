"""An exact checker for the jerk that the two control loops return (spec/library-and-online-loop.md, "The jerk in the loops").

    python tests/check_loop_jerk.py [N] [SEED]

It runs N sessions of each loop through the shared library MOTION_LIBRARY, on cycle times such as 1 ms whose multiples are not
binary64 numbers, and compares the jerk of every cycle with that of the motion the loop holds at the exact time, the sum of the cycle
times, bit for bit. In a part of the sessions the cycle time changes on the way, and in a part the motions have a minimum duration or
end in whole cycles; there the time of the last cycle is moved to the end ("The last cycle of a motion in whole cycles" in
spec/loop-durations.md). check_group_queries.py says what the jerk of a motion is.
"""
import math
import random
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

import check_queries as one
from check_group_queries import jerk_at, shared_legs, shared_words, single, special
from check_joint_modes import calls
from common import require

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

CYCLES = (0.001, 0.004, 0.01, 0.1 / 3, 1 / 8)


def held_legs(move):
    """The legs of a motion among several, of either kind, with its way back."""
    back, seam = lead_legs(move), Q(0)
    if back:
        seam = back[-1][1]
    if move.shared:
        main = shared_legs(shared_words(move))
    else:
        first, *words = move.words[:14]
        main = one.legs(dict(zip(one.NAMES, (first & 0xFFFFFFFF, first >> 32, *words))))
    return back + [(start + seam, end + seam, cubic) for start, end, cubic in main]


def lead_legs(move):
    """The legs of the way back into the limits, or none (spec/start-outside.md): a ramp at the rate and a hold, or with `lead` 2 a hold at the rate."""
    if not move.lead:
        return []
    p, v, a, rate, ramp, hold = (Q(one.number(word)) for word in move.way)
    s = -1 if move.down else 1
    if move.lead == 2:
        return [(Q(0), hold, (p, v, s * rate / 2, Q(0)))]
    k = s * rate
    after = p + v * ramp + a * ramp**2 / 2 + k * ramp**3 / 6, v + a * ramp + k * ramp**2 / 2, (a + k * ramp) / 2, Q(0)
    return [(Q(0), ramp, (p, v, a / 2, k / 6)), (ramp, ramp + hold, after)]


def check_cycle(move, t, whole, output, tally):
    legs = held_legs(move)
    end = legs[-1][1]
    if whole and move.shared and Q(math.nextafter(float(end), 0)) < t <= end:
        t = end
        tally["moved to the end"] += 1
    wanted = jerk_at(legs, t)
    require(one.word(output.jerk) == one.word(wanted), f"jerk {output.jerk} at {float(t)!r}, not {wanted}")
    require(not output.finished or output.jerk == 0, f"a jerk after the end at {float(t)!r}")
    tally["after the end" if output.finished else "none" if wanted == 0 else "up" if wanted > 0 else "down"] += 1


def steps(end, cycle):
    """How often to call for a motion of this length: some cycles past the end, if it is not too long."""
    return min(150, int(end / cycle) + 3)


def a_timing(rng, end, cycle):
    """The timing of a session: mostly none."""
    if rng.random() < 0.6 or not 0 < end < 1000:
        return {}
    return dict(min_duration=rng.choice((0.0, rng.uniform(0, 1.5) * end)), whole_cycles=rng.random() < 0.7)


def another_cycle(rng, controller, cycle, changes, tally):
    """The cycle time of the next call, which is a new one now and then."""
    if changes and rng.random() < 0.2:
        cycle *= rng.uniform(0.5, 1.5)
        controller.set_cycle(cycle)
        tally["another cycle time"] += 1
    return cycle


def one_joint(rng, tally):
    given = single(rng)
    control, state, target, limits = given[0], given[1:4], given[4:7], given[7:]
    try:
        end = motion.plan(state, target, *limits, control=control).duration
    except motion.Error:
        return
    cycle = max(rng.choice(CYCLES), end / 100)
    controller, time, changes, timing = motion.Controller(cycle), Q(0), rng.random() < 0.5, a_timing(rng, end, cycle)
    for _ in range(steps(end, cycle)):
        try:
            output = controller.update(state, target, *limits, control=control, **timing)
        except motion.Error:
            require(time == 0 and timing, "a motion is refused on the way")
            return
        time += Q(cycle)
        state = output.state
        check_cycle(controller._raw.motion, time, timing.get("whole_cycles"), output, tally)
        cycle = another_cycle(rng, controller, cycle, changes, tally)


def several_joints(rng, joints, tally):
    try:
        end = max((plan.duration for plan in motion.plan_joints(joints)), default=0)
    except motion.Error:
        return
    cycle = max(rng.choice(CYCLES), end / 60)
    controller = motion.JointController(cycle)
    time, changes, timing = Q(0), rng.random() < 0.5, a_timing(rng, end, cycle)
    for _ in range(steps(end, cycle)):
        try:
            output = controller.update(joints, **timing)
        except motion.Error:
            require(time == 0 and timing, "a group is refused on the way")
            return
        time += Q(cycle)
        for answer, held in zip(output.joints, controller._raw.held):
            check_cycle(held.motion, time, timing.get("whole_cycles"), answer, tally)
            tally["in a group"] += held.motion.shared
        cycle = another_cycle(rng, controller, cycle, changes, tally)
        joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, output.joints)]


def exact_time(tally):
    """The time of a cycle is not rounded, also after a change of the cycle time: 3 * 0.1 is less than the next binary64 number, and so is
    the sum of 2 * 0.1 and another cycle time, where the phase ends."""
    second = next(c for c in (0.05 + n * 1e-9 for n in range(100)) if 2 * Q(0.1) + Q(c) < Q(float(2 * Q(0.1) + Q(c))))
    for last in (0.1, second):
        time = 2 * Q(0.1) + Q(last)
        switch = float(time)
        require(time < Q(switch), "the time is not rounded up")
        for length, wanted in ((switch, 1.0), (math.nextafter(switch, 0), 0.0)):
            controller = motion.Controller(0.1)
            given = dict(target=(0, 5, 0), v_max=9, a_max=2, j_max=1, control="velocity")
            state = controller.update((0, 0, 0), **given).state
            controller._raw.motion.words[9] = one.word(length)  # of the first ramp
            controller._raw.count = 2
            controller.set_cycle(last)
            output = controller.update(state, **given)
            require(output.jerk == wanted, f"jerk {output.jerk} at 2 * 0.1 + {last} with a switch at {length!r}")
            check_cycle(controller._raw.motion, time, False, output, tally)


def main(count, seed):
    rng, tally, failures = random.Random(seed), Counter(), []
    sessions = [lambda: exact_time(tally)] + [lambda: one_joint(rng, tally)] * count
    sessions += [lambda joints=joints: several_joints(rng, joints, tally) for joints in calls(rng, count)]
    sessions += [lambda joints=joints: several_joints(rng, joints, tally) for joints in (special(rng) for _ in range(count // 4))]
    for n, session in enumerate(sessions):
        try:
            session()
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"session {n}: {type(error).__name__}: {error}")
    print(dict(tally))
    failures += [f"nothing of the kind {kind!r}" for kind in ("up", "down", "none", "after the end", "in a group", "another cycle time") if tally[kind] < count]
    print(f"{len(failures)} failures", *failures[:20], sep="\n")
    return not failures


if __name__ == "__main__":
    if len(sys.argv) > 3:
        sys.exit(__doc__)
    sys.exit(0 if main(*map(int, sys.argv[1:] + ["40", "1"][len(sys.argv) - 1:])) else 1)
