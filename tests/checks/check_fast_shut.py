"""Asks the fast planner whether a joint is shut between two times, and compares with the way of the furthest motion, phase by phase.

    check_fast_shut.py LIBRARY [STEPS] [SEED]

Half of the steps are short ones after the time at which the hold of a peak ends, where the way turns from concave to convex. At the start
of each step the furthest motion ends just before the target, and falls back or gains a little.
Then come very short motions between almost equal accelerations, each known exactly: at its time the joint is not shut.
"""
import ctypes
import random
import sys
from fractions import Fraction as F


class State(ctypes.Structure):
    _fields_ = [(x, ctypes.c_double) for x in "pva"]


class Limits(ctypes.Structure):
    _fields_ = [(x, ctypes.c_double) for x in ("v_max", "a_max", "j_max", "v_min", "a_min")]


class Request(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits)]


CLEAR = 1e-10


def furthest(time, change, b, f, cap):
    """How far a motion from rest gets, jerk 1, whose speed changes by this: up to a peak, down to the other one, and to f. None: no such."""
    def parts(low):
        # The lower peak -low, held if it is the limit and time is left; the upper one takes what remains.
        up = (time - 2 * low + b - f) / 2
        return (min(up, cap), max(0, 2 * (up - cap)))

    def gained(high, hold, low, still):
        return (high * high - b * b) / 2 + high * hold + (high * high - low * low) / 2 - low * still + (f * f - low * low) / 2

    lowest = -f
    rows = lambda low: (*parts(low), low, 0)
    if gained(*rows(cap)) > change:
        # Both are held: the sum of the holds is known.
        still = time - 4 * cap + b - f
        if still < 0:
            return None
        x, y = 0, still
        for _ in range(200):
            m = (x + y) / 2
            x, y = (m, y) if gained(cap, still - m, cap, m) > change else (x, m)
        row = (cap, still - x, cap, x)
    else:
        x, y = lowest, cap
        if gained(*rows(x)) < change:
            return None
        for _ in range(200):
            m = (x + y) / 2
            x, y = (m, y) if gained(*rows(m)) > change else (x, m)
        row = rows(x)
    high, hold, low, still = row
    if high < max(b, f) or high + low < 0:
        return None
    p = v = 0
    a = b
    for long, jerk in ((high - b, 1), (hold, 0), (high + low, -1), (still, 0), (low + f, 1)):
        p, v, a = p + long * (v + long * (a / 2 + long * jerk / 6)), v + long * (a + long * jerk / 2), a + long * jerk
    return p


def between(start, stop):
    return [start + (stop - start) * i / 24 for i in range(25)]


def step(draw):
    """A request with jerk 1 and a step of time, and the way past the target as a function of the time."""
    cap = draw.uniform(.5, 2)
    aimed = draw.random() < .5
    # The speed that the peaks gain, with the acceleration counted from 0 at both ends.
    e = (draw.uniform(.925, .94) if aimed else draw.uniform(.05, 3)) * cap * cap
    # Where the hold of the upper peak ends the lower one is at this level, still above 0.
    low = max(cap * cap - e, 0) ** .5
    b, f = draw.uniform(-.5, .9) * cap, draw.uniform(low, cap) if aimed else draw.uniform(-.9, .9) * cap
    change = e - (b * b - f * f) / 2 if aimed else e
    end = 2 * (cap - low) - b + f
    start = end + draw.uniform(-.004, .02) * cap if aimed else abs(end) * draw.uniform(.8, 3)
    stop = start + cap * 10 ** (draw.uniform(-3, -1.7) if aimed else draw.uniform(-3, .5))
    at = lambda t: furthest(t, change, b, f, cap)
    tiny = 1e-6
    if start <= 0:
        return None
    ways = [at(t) for t in (start, start + tiny, *between(start, stop))]
    if None in ways:
        return None
    rate = (ways[1] - ways[0]) / tiny
    grows = draw.choice((-1, 1)) * 10 ** draw.uniform(-9, -2)
    below = 10 ** draw.uniform(-9, -3)
    speed = grows - rate
    goal = ways[0] + speed * start + below
    past = lambda t: at(t) + speed * t - goal
    if max(abs(speed), abs(speed + change)) > 15:
        return None
    return Request(0, State(0, speed, b), State(goal, speed + change, f), Limits(20, cap, 1, 0, 0)), start, stop, past


def check(shut, steps, seed):
    """How many steps are shut, how many of them are not found so, and the wrong ones."""
    draw = random.Random(seed)
    closed = missed = done = 0
    wrong = []
    while done < steps:
        found = step(draw)
        if not found:
            continue
        q, start, stop, past = found
        done += 1
        most = max(map(past, between(start, stop)))
        yes = shut(q, start, stop)
        if yes and most > CLEAR:
            wrong.append((most, start, stop, [q.current.v, q.current.a, q.target.p, q.target.v, q.target.a, q.limits.a_max]))
        if most < -CLEAR:
            closed += 1
            missed += not yes
    return closed, missed, wrong


def brief(draw):
    """A request, jerk 1, and the time of a motion for it: the acceleration goes up, down and up again."""
    long = 10 ** draw.uniform(-16, -6)
    b = draw.uniform(-.95, .95)
    f = b if draw.random() < .5 else b + draw.uniform(-1, 1) * long
    up, again = (F(draw.choice((0, 1, 1e-3, 1e-6)) * draw.uniform(0, long)) for _ in range(2))
    down = up + again - (F(f) - F(b))
    if down < 0:
        up, down = up - down, F(0)
    def end(start):
        p, v, a = F(0), F(start), F(b)
        for time, jerk in ((up, 1), (down, -1), (again, 1)):
            p, v, a = p + time * (v + time * (a / 2 + time * jerk / 6)), v + time * (a + time * jerk / 2), a + time * jerk
        return float(p), float(v)

    # Not much faster than the speed changes: else rounding the target speed alone moves it out of reach.
    start = draw.choice((0, draw.uniform(-1, 1))) * end(0)[1]
    p, v = end(start)
    return Request(0, State(0, start, b), State(p, v, f), Limits(20, 1, 1, 0, 0)), float(up + down + again)


def check_brief(shut, motions, seed):
    """The motions whose time is called shut, for any reason."""
    draw = random.Random(seed)
    wrong = []
    for _ in range(motions):
        q, time = brief(draw)
        said = [(sign, speed) for sign in (1, -1) for speed in (0, 1) if time and shut(q, sign, speed, time, time * (1 + 1e-12))]
        if said:
            wrong.append((time, said, [q.current.v, q.current.a, q.target.p, q.target.v, q.target.a]))
    return wrong


def main(args):
    library = ctypes.CDLL(args[0])
    steps, seed = (int(x) for x in (args[1:] + ["20000", "1"][len(args) - 1:]))
    if steps < 1:
        sys.exit("STEPS has to be at least 1")
    ask = library.fast_shut
    ask.argtypes = [ctypes.POINTER(Request), ctypes.c_double, ctypes.c_uint32, ctypes.c_double, ctypes.c_double]
    closed, missed, wrong = check(lambda q, start, stop: ask(q, 1, 0, start, stop) == 0, steps, seed)
    print(f"{steps} steps, {closed} shut, {missed} of them not found so, {len(wrong)} wrong")
    for x in sorted(wrong, reverse=True)[:5]:
        print("WRONG: past the target by %.2g between %.17g and %.17g: v a, p v a, a_max %s" % x)
    late = check_brief(lambda q, *x: ask(q, *x) == 0, steps, seed)
    print(f"{steps} very short motions, {len(late)} at a time that is called shut")
    for x in late[:5]:
        print("WRONG: a motion of %.17g s, shut for the direction and the speed %s: v a, p v a %s" % x)
    return 1 if wrong or late or not closed or missed > closed / 100 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
