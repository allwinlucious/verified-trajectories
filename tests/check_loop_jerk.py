"""An exact checker for the jerk that the two control loops return (spec/library-and-online-loop.md, "The jerk in the loops").

    python tests/check_loop_jerk.py [N] [SEED]

It runs N sessions of each loop through the shared library MOTION_LIBRARY, on cycle times such as 1 ms whose multiples are not
binary64 numbers, and compares the jerk of every cycle with that of the motion the loop holds at the exact time count * cycle, bit
for bit. check_group_queries.py says what the jerk of a motion is.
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


def own_legs(raw):
    return one.legs(dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words))))


def held_legs(move):
    """The legs of a motion among several, of either kind."""
    if move.shared:
        return shared_legs(shared_words(move))
    first, *words = move.words[:14]
    return one.legs(dict(zip(one.NAMES, (first & 0xFFFFFFFF, first >> 32, *words))))


def check_cycle(legs, count, cycle, output, tally):
    t = count * Q(cycle)
    wanted = jerk_at(legs, t)
    require(one.word(output.jerk) == one.word(wanted), f"jerk {output.jerk} in cycle {count} of {cycle}, not {wanted}")
    require(not output.finished or output.jerk == 0, f"a jerk after the end in cycle {count}")
    tally["after the end" if output.finished else "none" if wanted == 0 else "up" if wanted > 0 else "down"] += 1


def steps(end, cycle):
    """How often to call for a motion of this length: some cycles past the end, if it is not too long."""
    return min(150, int(end / cycle) + 3)


def one_joint(rng, tally):
    given = single(rng)
    control, state, target, limits = given[0], given[1:4], given[4:7], given[7:]
    try:
        end = motion.plan(state, target, *limits, control=control).duration
    except motion.Error:
        return
    cycle = max(rng.choice(CYCLES), end / 100)
    controller = motion.Controller(cycle)
    for _ in range(steps(end, cycle)):
        output = controller.update(state, target, *limits, control=control)
        state = output.state
        check_cycle(own_legs(controller._raw.trajectory), controller._raw.count, cycle, output, tally)


def several_joints(rng, joints, tally):
    try:
        end = max((plan.duration for plan in motion.plan_joints(joints)), default=0)
    except motion.Error:
        return
    cycle = max(rng.choice(CYCLES), end / 60)
    controller = motion.JointController(cycle)
    for _ in range(steps(end, cycle)):
        output = controller.update(joints)
        for joint, answer, held in zip(joints, output.joints, controller._raw.held):
            check_cycle(held_legs(held.motion), held.count, cycle, answer, tally)
            tally["in a group"] += held.motion.shared
        joints = [joint._replace(current=tuple(answer.state)) for joint, answer in zip(joints, output.joints)]


def exact_product(tally):
    """The time of a cycle is count * cycle, not its rounding: 3 * 0.1 is less than the next binary64 number, where the phase ends."""
    switch = 3 * 0.1
    require(3 * Q(0.1) < Q(switch), "the product is rounded up")
    for time, wanted in ((switch, 1.0), (math.nextafter(switch, 0), 0.0)):
        controller = motion.Controller(0.1)
        given = dict(target=(0, 5, 0), v_max=9, a_max=2, j_max=1, control="velocity")
        state = controller.update((0, 0, 0), **given).state
        controller._raw.trajectory.words[8] = one.word(time)  # the length of the first ramp
        controller._raw.count = 2
        output = controller.update(state, **given)
        require(output.jerk == wanted, f"jerk {output.jerk} at 3 * 0.1 with a switch at {time!r}")
        check_cycle(own_legs(controller._raw.trajectory), 3, 0.1, output, tally)


def main(count, seed):
    rng, tally, failures = random.Random(seed), Counter(), []
    sessions = [lambda: exact_product(tally)] + [lambda: one_joint(rng, tally)] * count
    sessions += [lambda joints=joints: several_joints(rng, joints, tally) for joints in calls(rng, count)]
    sessions += [lambda joints=joints: several_joints(rng, joints, tally) for joints in (special(rng) for _ in range(count // 4))]
    for n, session in enumerate(sessions):
        try:
            session()
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"session {n}: {type(error).__name__}: {error}")
    print(dict(tally))
    failures += [f"nothing of the kind {kind!r}" for kind in ("up", "down", "none", "after the end", "in a group") if tally[kind] < count]
    print(f"{len(failures)} failures", *failures[:20], sep="\n")
    return not failures


if __name__ == "__main__":
    if len(sys.argv) > 3:
        sys.exit(__doc__)
    sys.exit(0 if main(*map(int, sys.argv[1:] + ["40", "1"][len(sys.argv) - 1:])) else 1)
