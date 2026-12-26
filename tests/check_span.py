"""An exact checker for the duration of a whole group (spec/library-and-online-loop.md, "The duration of a whole group").

    python tests/check_span.py [N] [SEED]

It plans N lists of joints with every mode, and N / 4 groups with a joint whose speed jumps or that a zero limit lets only go on, through the shared library MOTION_LIBRARY, and N moves of `plan_axes`, takes the exact
duration of each joint from the words of its motion (check_group_queries.py), and decides which joint ends first and last, at which
time, and whether joints arrive separately only where the modes say so.
"""
import ctypes
import random
import sys
from collections import Counter
from pathlib import Path

from check_group_queries import legs_of, special, toward_zero, with_way_back
from check_joint_modes import FIXED, calls
from common import require, up

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402


def upward(x):
    """The least binary64 number that is not below x."""
    low = toward_zero(x)
    return low if low == x else up(low)


def lengths(motions):
    return [legs[-1][1] if legs else 0 for legs in (with_way_back(one._raw, legs_of(one)) for one in motions)]


def check_span(motions, tally):
    exact, found = lengths(motions), motion.span(motions)
    first, last = min(exact), max(exact)
    # The two times are the durations of these joints, each rounded as its own: up with a way back (spec/start-outside.md, point 2).
    rounded = lambda time, joint: upward(time) if motions[joint]._raw.lead else toward_zero(time)
    wanted = (rounded(first, exact.index(first)), rounded(last, exact.index(last)), exact.index(first), exact.index(last))
    require(tuple(found) == wanted, f"{found}, not {wanted}")
    require(found.last == motions[found.last_joint].duration, "not the duration of the last joint")
    if any(one._raw.lead for one in motions):
        tally["with a way back"] += 1
    else:
        require(found.last == max(one.duration for one in motions), "the whole is not as long as its longest motion")
    require(found.first == motions[found.first_joint].duration, "not the duration of the first joint")
    tally["at one time" if first == last else "a rounding apart" if last - first < last * 2**-50 else "separately"] += 1
    if all(isinstance(one, motion.GroupTrajectory) for one in motions):
        require(found.first == found.last, "a moving group has one duration")
        tally["moving groups"] += 1
    if found.first_joint and exact.count(first) > 1 or exact.count(last) > 1:
        tally["the smallest place of several"] += 1


def refusals():
    """What C refuses, with the output left as it was."""
    plan = motion.plan_joints([motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1, mode="independent")] * 2)
    moves, out = (motion._Move * 3)(), motion._Span(5, 6, 7, 8)
    call = motion._function("motion_moves_duration")
    for i, one in enumerate(plan):
        ctypes.memmove(ctypes.byref(moves[i], 8), ctypes.byref(one._raw), ctypes.sizeof(one._raw))
    for given, count in ((moves, 0), (moves, 3), (None, 0)):
        require(call(given, count, out) == 1, f"{count} joints are accepted")
        require((out.first, out.last, out.first_joint, out.last_joint) == (5, 6, 7, 8), "a refusal changes the output")
    require(call(moves, 2, None) == 1, "a null output is accepted")
    require(call(moves, 2, out) == 0 and out.first == out.last == plan[0].duration and out.last_joint == 0, "two equal joints")
    moves[1].shared = 2
    require(call(moves, 2, out) == 1 and call(moves, 1, out) == 0, "a kind of motion that does not exist")
    require(motion.span(plan * 100).last == plan[0].duration, "200 motions")
    for wrong in ([], None, [None]):
        try:
            motion.span(wrong)
        except motion.InvalidInput:
            continue
        raise AssertionError(f"{wrong!r} is accepted")


def main(count, seed):
    rng, tally, failures = random.Random(seed), Counter(), []
    refusals()
    for n, joints in enumerate([*FIXED, *calls(rng, count), *(special(rng) for _ in range(count // 4))]):
        try:
            plan = motion.plan_joints(joints)
        except motion.Error:
            tally["refused"] += 1
            continue
        try:
            check_span(plan, tally)
        except (AssertionError, ValueError, OverflowError) as error:
            failures.append(f"call {n}: {type(error).__name__}: {error}: {joints}")
    for n in range(count):
        size, column = rng.randint(1, 8), lambda low, high: [rng.uniform(low, high) for _ in range(size)]
        try:
            plan = motion.plan_axes(column(-9, 9), column(-9, 9), column(1, 5), column(1, 9), column(1, 99), line=rng.random() < .5)
            check_span(plan, tally)
        except motion.Error:
            tally["refused"] += 1
        except (AssertionError, ValueError, OverflowError) as error:
            failures.append(f"axes {n}: {type(error).__name__}: {error}")
    print(dict(tally))
    needed = ("at one time", "a rounding apart", "separately", "moving groups", "the smallest place of several")
    failures += [f"nothing of the kind {kind!r}" for kind in needed if not tally[kind]]
    print(f"{len(failures)} failures", *failures[:20], sep="\n")
    return not failures


if __name__ == "__main__":
    if len(sys.argv) > 3:
        sys.exit(__doc__)
    sys.exit(0 if main(*map(int, sys.argv[1:] + ["300", "1"][len(sys.argv) - 1:])) else 1)
