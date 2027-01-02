"""Checks that no answer of the fast planner takes much longer than a motion that ends within the errors of the table.

    python3 tests/checks/check_fast.py build/fast_any_shared [short | REQUESTS] [SEED] [--json FILE]
    python3 tests/checks/check_fast.py build/fast_any_shared edges [SEED]

The optional record gives each draw's counts and the block numbers to replay for exceptions.
Use the same revision and library. Block i starts with random.Random(f"{seed} {kind} {jerk} {n} {i}").
Convert a two-part kind back to a tuple before formatting it.

Each request is drawn around a motion that is known, mostly next to a tie: where the shortest motion just misses the target, the fastest one that
hits it can be a long detour. `ends` follows the known motion in fractions: it has to keep the limits as given, and to end within half of the table.
Then the answer may last its time s, 2⁻³⁸ of it and 2⁻⁴⁰ s more, and nothing beyond. In some requests the joints may arrive only from a time on, after whole
cycles, or both: s is then a time that this allows, and answers under limits raised by a hair count too. One joint is
asked once more with these limits, and how often only they have an answer is bounded for each kind but groups that may arrive at any time, which
check_fast_group.py asks. So that a short wrong answer does not count as
a right one, `faulty` follows each answer in fractions too. The program is only asked for its answers, never whether they are right. The requests of `FIXED` are always asked.
Of one joint with a jerk limit a few requests may go without an answer, at most `most_refused` of the share in `UNANSWERED`. Beside the kinds next to ties it is asked
the ones of `DRAWN`, whose motions have round phases: there two motions meet, a joint starts with the speed 0 at the acceleration limit or ends like that, or the greatest speed is the limit itself.
Before that the plans of seven joints are timed, the best of five calls each, and the largest of these has to stay below `SLOWEST`.
Its check of an answer is asked only about rows next to `LONGEST`: it has to say yes up to exactly this time, and no to every later one.
"""
import argparse
import ctypes
import json
import math
import random
import sys
import time as clock
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

import check_fast_plain as one
from check_fast_group import INF, KINDS as ORDINARY, RESCUED, Joint, Move, Planner, Ramps, Request, fresh, joint, lifted, most_refused, phases_of, ride
from common import MISSED
from parallel import each

# How much of its row a known motion may miss.
HALF = F(1, 2)
KINDS = ("at a tie", "at the speed limit", "restarted", "tiny move", "restarted far away")
# Kinds of one joint with a jerk limit, most in small round numbers.
MEETING, LIMIT, ENDING, ROUND = "next to a jump", "at the acceleration limit", "ending at the acceleration limit", "in round phases"
# The share of the requests of one joint with a jerk limit that may go without an answer, measured on 200000 of a kind. Of a kind that is not here each has to have one.
UNANSWERED = {LIMIT: .000005, ROUND: .00012, "at a tie": .00017, "tiny move": .00001}
JOINTS = (1, 2, 3, 7)
BLOCK = 25
# Fewer requests of a kind than this share with a known motion, and the kind counts as not checked.
LEAST_KNOWN = .2
# No answer may take more, in s.
LONGEST = 7000
# The best of five calls for each of 400 groups of seven joints with a jerk limit may take so long at most, in s: about five times what was measured
# (docs/progress.md), for slower and busy machines. A single slow call is only printed.
SLOWEST = {"ordinary": .0005, "at a tie": .006, "restarted": .01}
# The code for a request that no answer was found for (`CHECK` of rattle/fast/src/why.rt). Any other one is wrong for a request with a known motion.
NO_ANSWER = 9
# For each joint p0 v0 a0 pf vf af v a j, and the known motion: a row p z h k c with its direction, or without a jerk limit the levels of the speed.
FIXED = (
    ("a speed lower by a tenth of the table ends at the target",
     (((0.0, 1.0, 0.0, 0.2009999999997693, 1.01, 0.0, 10.0, 10.0, 1.0), 1, (0.09999999999988636, 0.0, 0.0, 0.0, 0.0)),)),
    ("a motion ends at the very target",
     (((0.0, -1.8287103807828358, 0.0, -0.030472724676217238, -1.828687906245833, -0.026100751644788412,
        1.9304967721873096, 0.7545719185757138, 4.0604888509887145),
       -1, (4.090249271430824e-15, 0.020781776274956476, 0.0, 3.926816796927943e-18, 0.0)),)),
    ("a joint that is at its target already, with an acceleration that needs all of the speed limit",
     (((0.0, 0.0, 3.0, 0.0, 0.0, 3.0, 0.9, 3.0, 5.0), 1, (3.0, -3.0, 0.0, 0.0, 0.0)),)),
    ("the same for one that slows down",
     (((0.0, 0.0, -1.0, 0.0, 0.0, -1.0, 0.5, 1.0, 1.0), 1, (-1.0, 1.0, 0.0, 0.0, 0.0)),)),
    ("two joints whose ramps end beside the targets, no jerk limit",
     tuple(((0.0, .5 * s, 0.0, (1.25 - 2.0 ** -51) * s, 2.0 * s, 0.0, 3.0, 1.5, INF), s, (2.0,)) for s in (1, -1))),
    ("a joint that slows down to just before its target beside one that gets just past it, no jerk limit",
     (((7 * 2.0 ** -56, 2.0, 0.0, 1.5 + 3 * 2.0 ** -52, 1.0, 0.0, 3.0, 1.0, INF), 1, (-1.0, 1.0)),
      ((14 * 2.0 ** -55, 1.0, 0.0, 1.5, 2.0, 0.0, 3.0, 1.0, INF), 1, (-1.0, 2.0)))),
    ("two joints whose ramps end beside the targets, jerk limit",
     tuple(((0.0, 1.0 * s, 0.0, (1.5 - 2.0 ** -52) * s, 2.5 * s, 3.0 * s, 4.0, 3.0, 3.0), s, (3.0, -3.0, 0.0, 0.0, 0.0)) for s in (1, -1))),
    ("a joint whose start and target lie next to a jump, where two motions meet",
     (((0.0, 2.3046875, 1.375, 9.1787109375, -0.96875, -1.25, 100.0, 2.0, 1.0), -1, (2.0, -0.75, 0.0, 0.0, 0.0)),)),
    ("the same where a hold begins", (((0.0, 2.234375, -2.0, -68.81022135416667, -8.8046875, 2.625, 100.0, 4.0, 1.0), 1, (-1.875, 4.0, 0.0, 0.0, 0.0)),)),
    ("a start with the speed 0 at the acceleration limit", (((0.0, 0.0, 3.0, 1.0078125, 2.0625, 1.5, 100.0, 3.0, 2.0), 1, (3.0, -1.5, 0.25, 0.0, 0.0)),)),
    ("the same without a change of the acceleration, a jerk limit of 1e-6", (((0.0, 0.0, 1.0, 2.0, 2.0, 1.0, 1e6, 1.0, 1e-6), 1, (1.0, -1.0, 2e-6, 0.0, 0.0)),)),
    ("a start whose speed becomes the speed limit itself once its acceleration is gone",
     (((0.0, 0.5484375, 1.875, 0.6535546875, 0.0, -3.0, 0.9, 3.0, 5.0), 1, (1.875, 3.0, 0.0, 0.0, 0.0)),)),
    ("the same after a start at rest at the acceleration limit, whose square is no double",
     (((0.0, 0.0, 3 + 3 * 2.0 ** -27, 8 + 8 * 2.0 ** -27, 0.0, -3 - 3 * 2.0 ** -27, 3 + 3 * 2.0 ** -27, 3 + 3 * 2.0 ** -27, 1.5 + 1.5 * 2.0 ** -27),
       1, (3 + 3 * 2.0 ** -27, 3 + 3 * 2.0 ** -27, 0.0, 0.0, 0.0)),)),
    ("a joint back at its start after 2^-22 s at a large acceleration",
     (((0.0, -2.0 ** -21, 4.0, 0.0, 2.0 ** -21, 4.0, 8.0, 8.0, 1.0), 1, (4.0, -4.0, 2.0 ** -22, 0.0, 0.0)),)),
    ("a move of less than 2^-29 s from the speed 0, far below the speed limit",
     (((0.0, 0.0, 5 * 2.0 ** -31, -4.0389678347315804e-27, -8.673617379884035e-18, -25 * 2.0 ** -31, 1.0, 4.0, 8.0),
       -1, (8.849334215613826e-09, -8.600808529998303e-09, 0.0, 0.0, 0.0)),)),
    ("a joint that ends beside its target 2^-36 s after its own ramp, and at the target itself only after 7000 s",
     (((0.0, 0.0, 0.0, 1022 + 2.0 ** -36, 0.0, 0.0, 1.0, 1.0, 1.0), 1, (1.0, 1.0, 0.0, 0.0, 1020 + 2.0 ** -36)),
      ((0.0, 16.0, 0.0, 16725 + 1 / 3, 17.0, 2.0 ** -9, 64.0, 2.0 ** -9, 2.0 ** -19), 1, (0.0, 0.0, 0.0, 0.0, 2.0 ** -55)))),
    ("the same within 2^-32 s of 7000 s",
     (((0.0, 0.0, 0.0, 6998.0, 0.0, 0.0, 1.0, 1.0, 1.0), 1, (1.0, 1.0, 0.0, 0.0, 6996.0)),
      ((0.0, 256.0, 0.0, 1901036.7635090423, 302.7300415039032, (7000 - 2.0 ** -32) / 2 ** 19, 1024.0, (7000 - 2.0 ** -32) / 2 ** 19, 2.0 ** -19),
       1, (0.0, 0.0, 0.0, 0.0, 2.0 ** -51)))),
    ("a motion of exactly 7000 s", (((0.0, 0.0, 0.0, 6998.0, 0.0, 0.0, 1.0, 1.0, 1.0), 1, (1.0, 1.0, 0.0, 0.0, 6996.0)),)),
    ("two joints from a rounding below the acceleration limit, which the speed limit lets arrive only after a gap",
     tuple(((-17.10497416157964 * s, 0.4923465435292089 * s, 0.003277318463194941 * s, -1.6940333496827469 * s, -0.3833939592092752 * s, 0.0,
             0.5859861875132154, 0.003277318463194942, 62.75003646168306), s,
            (0.003277318463194942, 0.003277318463194942, 54.27501002113334, 16821.86831062241, 0.0)) for s in (1, -1))),
)

# Requests of one joint, rows p z h k c for them, and whether these take at most `LONGEST`: a joint that passes at 1 m/s through 7000 m, one whose
# time has no double, and one that starts a rounding above the largest acceleration limit.
PASSING = (0.0, 1.0, 0.0, 7000.0, 1.0, 0.0, 2.0, 1.0, 1.0)
STEEP = 1e9 + 2.0 ** -10
LAST = (
    (PASSING, (0.0, 0.0, 7000 - 2.0 ** -40, 2.0 ** -41, 2.0 ** -41), True),
    (PASSING, (0.0, 0.0, 7000 - 2.0 ** -40, 2.0 ** -41, 2.0 ** -41 + 2.0 ** -90), False),
    (PASSING, (0.0, 0.0, 7000.0, 0.0, 0.0), True),
    (PASSING, (0.0, 0.0, 7000.0, 0.0, 5e-324), False),
    ((0.0, 1.0, 0.0, 7000.0, 1.0, 513 * 2.0 ** -49, 2.0, 1.0, 5270498306774205 * 2.0 ** -52), (0.0, 0.0, 8192 + 39 * 2.0 ** -39, 511 * 2.0 ** -48, 0.0), True),
    ((0.0, 0.0, STEEP, 3888683127579.6113, STEEP ** 2 / 1.8e9, 0.0, 9e8, 1e9 - 2.0 ** -23, 9e8), (STEEP, 0.0, 0.0, 0.0, 6.3e12 - STEEP), True),
)
LASTS = 1


class Motion(ctypes.Structure):
    _fields_ = [("row", ctypes.c_uint32), ("flip", ctypes.c_uint32), ("words", ctypes.c_double * 13), ("lead", ctypes.c_uint32),
                ("down", ctypes.c_uint32), ("way", ctypes.c_double * 6)]


# ---- Motions in fractions: phases of a length at a jerk or, without a jerk limit, at an acceleration

def follow(given, phases):
    """The way, the speed and the acceleration at the end, and the greatest speed, acceleration and rate, or None if a phase is negative."""
    jerk = given[8] < INF
    state = F(0), F(given[1]), F(given[2]) if jerk else F(0)
    speed, acceleration, most = abs(state[1]), abs(state[2]), F(0)
    for length, rate in phases:
        if length < 0:
            return None
        if jerk and rate and 0 < -state[2] / rate < length:
            speed = max(speed, abs(state[1] - state[2] ** 2 / (2 * rate)))
        state = ride(state, [(length, rate, None) if jerk else (length, F(0), rate)], length)
        speed, acceleration = max(speed, abs(state[1])), max(acceleration, abs(state[2]))
        most = max(most, abs(rate))
    return state, speed, acceleration, most


def share(given):
    """How much of its table a known motion may miss. With a jerk limit only a motion to the target itself counts between two states at rest."""
    return HALF if given[8] == INF or moving(given) else F(0)


def table(given, time):
    """What the end of a motion may miss of the speed and of the way after the time."""
    v = F(given[6])
    if given[8] == INF:
        return F(0), v * time / 2 ** 48 + rounded(given)
    return v / MISSED, v * time / MISSED + rounded(given)


def moving(given):
    """Whether the joint starts or ends in motion."""
    return any((given[1], given[2], given[4], given[5]))


def rounded(given):
    """What an answer with a jerk limit may miss of the way beside that, for the rounding of the positions."""
    return (abs(F(given[0])) + abs(F(given[3]))) / 2 ** 49 if moving(given) else F(0)


def ends(given, phases):
    """Whether the motion keeps the limits as given and ends near enough to the target to count against an answer: within its share of the table, and with a
    jerk limit the way and what the speed misses in the time together."""
    found = follow(given, phases)
    if found is None:
        return False
    (way, speed, acceleration), fastest, hardest, rate = found
    v, a, j = given[6:]
    keeps = fastest <= v and hardest <= a and (rate <= j and acceleration == F(given[5]) if j < INF else rate <= a)
    time = sum(length for length, _ in phases)
    rooms, off_way, off_speed = table(given, time), abs(way - F(given[3]) + F(given[0])), abs(speed - F(given[4]))
    if j < INF:
        keeps = keeps and abs(2 * F(j) * speed - acceleration * abs(acceleration)) <= 2 * F(j) * F(v)
        off_way += off_speed * time
    return keeps and off_speed <= share(given) * rooms[0] and off_way <= share(given) * rooms[1]


def may_ask(given):
    """Whether the start and the target are states that the limits allow, and no limit is below 10⁻⁶, the least that the spec allows."""
    _, u, b, _, w, f, v, a, j = map(F, (*given[:8], given[8] if given[8] < INF else 0))
    settled = max(abs(u + b * abs(b) / (2 * j)), abs(w - f * abs(f) / (2 * j))) if j else 0
    return min(given[6:]) >= 1e-6 and max(abs(u), abs(w), settled) <= v and max(abs(b), abs(f)) <= a


def blend(low, high, share):
    """Two motions of the same time, mixed: high with the share."""
    found, low, high = [], [list(x) for x in low if x[0]], [list(x) for x in high if x[0]]
    while low and high:
        length = min(low[0][0], high[0][0])
        found.append((length, (1 - share) * low[0][1] + share * high[0][1]))
        for phases in (low, high):
            phases[0][0] -= length
            if not phases[0][0]:
                phases.pop(0)
    return found


def through(start, levels, rate):
    """The phases from the start to each level at the full rate, held there for the length beside it."""
    phases = []
    for level, hold in levels:
        phases += [(abs(level - start) / rate, rate if level > start else -rate), (hold, F(0))]
        start = level
    return phases


def drawn(given, row, s):
    """The phases of a row in the direction s."""
    b, f, j = s * F(given[2]), s * F(given[5]), F(given[8])
    p, z, h, k, c = map(F, row)
    fall = [(p, -s), (c, 0), (z, -s)] if c else [(p + z, -s)]
    return [(length / j, sign * j) for length, sign in ((p - b, s), (h, 0), *fall, (k, 0), (z + f, s))]


# ---- The answers

def request(x):
    return Request(0, one.State(*x[:3]), one.State(*x[3:6]), one.Limits(*x[6:9], 0.0, 0.0))


def planned(planner, asked):
    """The code of the planner, and its answer: the time, and for each joint the phases, or None if its times or words are no motion."""
    jerk = asked[0][8] < INF
    if len(asked) > 1:
        joints = (Joint * len(asked))(*map(joint, asked))
        code, answers = planner.plan(joints, jerk, raised=not jerk)
        return code, list(zip(joints if jerk or code or not planner.raised else map(lifted, joints), answers))
    x, = asked
    if not jerk:
        q, r = joint(x), Ramps()
        return planner.library.fast_plain(ctypes.byref(q), ctypes.byref(r)), [(q, r)]
    q, r = request(x), Motion()
    return planner.library.fast_plan(ctypes.byref(q), ctypes.byref(r)), [(q, r)]


def once_more(planner, x):
    """What one joint gets that is also asked under limits raised by a hair: a word, and whether none was found under the limits as given."""
    jerk = x[8] < INF
    q = request(x) if jerk else joint(x)
    r, tries = Motion() if jerk else Ramps(), ctypes.c_uint32()
    code = (planner.library.fast_raised_plan if jerk else planner.library.fast_raised_plain)(ctypes.byref(q), ctypes.byref(r), ctypes.byref(tries))
    if code:
        return "refused" if code == NO_ANSWER else "wrong", False
    first, ((_, own),) = planned(planner, [x])
    if tries.value in (2, 3):
        q = lifted(joint(x))
        y = (*x[:6], q.limits.v_max, q.limits.a_max, q.limits.j_max)
    else:
        q, y = joint(x), x
    if (tries.value == 3) != (first != 0) or faulty(y, q, r, False):
        return "wrong", False
    if tries.value == 2 and lasts(r, steps(y, q, r)) * (1 + F(1, 2 ** 11)) > lasts(own, steps(x, joint(x), own)):
        return "wrong", False
    return "right", tries.value == 3


def finite(r):
    return all(finite(x) if isinstance(x, ctypes.Structure) else all(map(math.isfinite, x if isinstance(x, ctypes.Array) else (x,)))
               for x in (getattr(r, name) for name, _ in r._fields_))


def steps(given, q, r):
    """The phases of a finite answer."""
    if isinstance(r, Motion):
        return drawn(given, r.words[8:], -1 if r.flip else 1)
    if isinstance(r, Move):
        low, high = [[(length, rate) for length, rate, _ in phases_of(q, r, row, down)] for row, down in ((r.low, True), (r.high, False))]
        return high if r.mix == 1 else low if r.mix == 0 else blend(low, high, F(r.mix))
    a = F(given[7])
    first, last = F(r.w) - F(given[1]), F(given[4]) - F(r.w)
    return [(F(r.t1), a if first > 0 else -a), (F(r.t2), F(0)), (F(r.t3), a if last > 0 else -a)]


def lasts(r, phases):
    return F(r.time) if isinstance(r, Move) else sum(length for length, _ in phases) if isinstance(r, Motion) else max(F(r.time), sum(length for length, _ in phases))


def packed(given, r):
    """Whether a motion of one joint is written as the library reads it: the row of phases, the request, and no way back before it."""
    return (r.row, r.lead, r.down) == (3, 0, 0) and r.flip <= 1 and tuple(r.words[:8]) == (*given[:6], given[8], 0.0) and not any(bytes(r.way))


def faulty(given, q, r, group, tolerance=0):
    """Whether the answer breaks a limit or misses the target by more than the table allows, and with a jerk limit the tolerance."""
    if not finite(r) or isinstance(r, Motion) and not packed(given, r):
        return True
    if isinstance(r, Ramps):
        return bool(one.clauses(q, r))
    p0, u, b, pf, w, f, v, a, j = map(F, given)
    over = v + v / 2 ** 43
    if group:
        if not 0 <= r.mix <= 1:
            return True
        for row, down in ((r.low, True),) * (r.mix < 1) + ((r.high, False),) * (r.mix > 0):
            found = follow(given, [(length, rate) for length, rate, _ in phases_of(q, r, row, down)])
            if found is None or found[0][2] != f or found[1] > over or found[2] > a:
                return True
    phases = steps(given, q, r)
    found = follow(given, phases)
    if found is None:
        return True
    (way, speed, acceleration), fastest, hardest, _ = found
    time, d = lasts(r, phases), pf - p0
    rooms = v / MISSED, v * time / MISSED + rounded(given) + F(tolerance)
    return fastest > over or hardest > a or acceleration != f or abs(speed - w) > rooms[0] or abs(way - d) > rooms[1]


def allowed(time):
    return time + time / 2 ** 38 + F(1, 2 ** 40)


def judged(planner, asked, time):
    """What is wrong with the answer to a request whose joints all have a motion of the time: a word, and the time of the answer."""
    code, answers = planned(planner, asked)
    if code:
        return ("refused" if code == NO_ANSWER else "wrong"), None
    if len(asked) > 1 and len({r.time.hex() for _, r in answers}) > 1 or any(faulty(x, q, r, len(asked) > 1) for x, (q, r) in zip(asked, answers)):
        return "wrong", None
    longest = max(lasts(r, steps(x, q, r)) for x, (q, r) in zip(asked, answers))
    if longest > LONGEST:
        return "wrong", longest
    return ("longer" if longest > allowed(time) else "right"), longest


# ---- Requests around a motion

def spread(rng, low, high):
    return 10 ** rng.uniform(low, high)


def missed(rng):
    """The share of the table by which the known motion misses the target."""
    most = rng.choice((2.0 ** -10, .1, .49, .74))
    return F(rng.uniform(-most, most))


def up(x):
    """The first float that is not below x."""
    y = float(x)
    return y if F(y) >= x else math.nextafter(y, INF)


def steps_away(p, way):
    """The number next to p + way, but not p itself."""
    q = float(F(p) + F(way))
    return q if q != p else math.nextafter(p, INF if way > 0 else -INF)


def place(rng, kind):
    if kind == "tiny move":
        return rng.choice((-1, 1)) * spread(rng, 0, 6)
    return rng.choice((0.0, rng.uniform(-3, 3)))


def bends(rng, shape, b, f, a, whole):
    """Levels of the acceleration from b to f, with holds, that take whole / j. A turn has one peak and is the shortest motion to its end; a wave has two."""
    s = rng.choice((-1, 1))
    b, f = s * b, s * f
    if shape == "turn":
        peak = (b + f + whole) / 2
        levels = [(min(peak, a), 2 * max(peak - a, 0))]
    else:
        cruise = whole - abs(f - b) if rng.random() < .3 else F(0)
        cruise *= F(rng.random())
        apart = (whole - cruise + b - f) / 2
        first = b + F(rng.random()) * (whole - cruise + f - b) / 2
        last = first - apart
        if cruise and not first >= 0 >= last:
            return None
        levels = [(min(first, a), 2 * max(first - a, 0)), *([(F(0), cruise)] if cruise else []), (max(last, -a), 2 * max(-a - last, 0))]
    return [(s * level, hold) for level, hold in (*levels, (f, F(0)))]


def with_jerk(rng, kind, time):
    """A joint with a jerk limit and the phases of a motion of the time, or None if the draw does not fit. The first joint of a request chooses the time."""
    first = time is None
    v, a, j = spread(rng, -.3, 1), spread(rng, -.3, 1.3), spread(rng, 0, 2)
    p0, u = place(rng, kind), rng.choice((0.0, *[rng.uniform(-.9, .9) * v] * 5))
    ahead = u
    if kind == "tiny move":
        ahead = u or .5 * v
        way = math.ulp(p0) * spread(rng, 0, 3)
        time = time or F(way / abs(ahead))
    time = time or F(spread(rng, -6, .7))
    whole = time * F(j)
    b, near = rng.uniform(-a, a), float(whole) * rng.uniform(-1, 1)
    b, f = rng.choice(((0.0, 0.0), (0.0, near), (near, 0.0), (b, b + near), (b, b + near)))
    if kind == "at the speed limit":
        b, f = rng.choice(((0.0, 0.0), (0.0, near), (near, 0.0)))
    b, f = max(-a, min(a, b)), max(-a, min(a, f))
    shape = "turn" if first else rng.choice(("turn", "turn", "wave"))
    if first and f != b and rng.random() < .3:
        whole = abs(F(f) - F(b))
        time = whole / F(j)
    if abs(F(f) - F(b)) > whole or not time:
        return None
    levels = bends(rng, shape, F(b), F(f), F(a), whole)
    if levels is None:
        return None
    phases = through(F(b), [(level, hold / F(j)) for level, hold in levels], F(j))
    # The way is that of a start at rest and the speed times the time: so the speed at the start carries the end to its place.
    (way, gain, _), *_ = follow((0.0, 0.0, b, 0.0, 0.0, f, v, a, j), phases)
    pf = steps_away(p0, F(ahead) * time + way)
    rooms = table((p0, u, b, pf, float(F(u) + gain), f, v, a, j), time)
    if u or p0:
        u = float((F(pf) - F(p0) + missed(rng) * rooms[1] - way) / time)
    w = F(u) + gain
    if kind == "at the speed limit":
        fastest = follow((0.0, u, b, 0.0, 0.0, f, v, a, j), phases)[1]
        v = up(max(fastest, *(abs(x + s * F(c) * abs(F(c)) / (2 * F(j))) for x, c, s in ((F(u), b, 1), (w, f, -1)))))
        if max(abs(u), abs(float(w))) < v * (1 - 2.0 ** -50) or not 1e-5 < v < 1e8:
            return None
    w = max(-v, min(v, float(w + missed(rng) * rooms[0])))
    return (p0, u, b, pf, w, f, v, a, j), phases


def reach(u, w, v, a, time):
    """The two motions of the time between two speeds, without a jerk limit, that get least far and furthest. All that lies between is a mix of them."""
    found = []
    for s in (-1, 1):
        peak = s * min((s * (u + w) + a * time) / 2, v)
        hold = time - (abs(peak - u) + abs(w - peak)) / a
        found.append(through(u, [(peak, hold), (w, F(0))], a))
    return found


def mix_to(given, speed, time):
    """The phases of a motion of the time that ends at the speed, as near to the target as it can, or None."""
    p0, u, _, pf, _, _, v, a = map(F, given[:8])
    if abs(speed - u) > a * time or abs(speed) > v:
        return None
    low, high = reach(u, speed, v, a, time)
    least, most = [follow(given, phases)[0][0] for phases in (low, high)]
    d = pf - p0
    return low if d <= least else high if d >= most else blend(low, high, (d - least) / (most - least))


def without_jerk(rng, kind, time):
    """The same without a jerk limit, where a tie is a single ramp."""
    first = time is None
    v, a = spread(rng, -.3, 1), spread(rng, -.3, 1.3)
    p0, u = place(rng, kind), rng.choice((0.0, *[rng.uniform(-.9, .9) * v] * 5))
    if first:
        time = F(spread(rng, -6, .7))
        if kind == "tiny move":
            u = u or .5 * v
            time = F(math.ulp(p0) * spread(rng, 0, 3) / abs(u))
    part = rng.choice((-1, 1)) if first else rng.uniform(-1, 1)
    w = float(F(u) + F(part) * F(a) * time)
    if first:
        time = abs(F(w) - F(u)) / F(a) * rng.choice((1, 1, 1 + F(spread(rng, -14, 0))))
    if not time or abs(F(w) - F(u)) > F(a) * time:
        return None
    if kind == "at the speed limit":
        v = max(abs(u), abs(w))
    if not 1e-5 < v < 1e8 or max(abs(u), abs(w)) > v:
        return None
    given = (p0, u, 0.0, 0.0, w, 0.0, v, a, INF)
    ways = [follow(given, phases)[0][0] for phases in reach(F(u), F(w), F(v), F(a), time)]
    way = rng.choice((*ways, *ways, ways[0] + F(rng.random()) * (ways[1] - ways[0])))
    pf = float(F(p0) + way + missed(rng) * table((*given[:3], float(F(p0) + way), *given[4:]), time)[1]) if way else p0
    if p0:
        pf = steps_away(p0, way) if way else p0
        faster = float((F(pf) - F(p0) - way) / time)
        u, w = u + faster, w + faster
        if kind == "at the speed limit":
            v = max(abs(u), abs(w))
    given = (p0, u, 0.0, pf, w, 0.0, v, a, INF)
    phases = mix_to(given, F(w), time)
    return phases and (given, phases)


def eighths(rng, most):
    return F(rng.randint(-8 * most, 8 * most), 8)


def meeting(rng):
    """A start speed, a start acceleration, levels and limits at which two motions meet: the furthest motion of its duration is the direct one too, or its
    hold begins there, or a single ramp joins the ends."""
    a, j, y = F(rng.choice((1, 2, 4))), F(rng.choice((F(1, 2), 1, 2))), F(0)
    b, how = max(-a, min(a, eighths(rng, 4))), rng.randrange(4)
    if how == 3:
        f = eighths(rng, 1) * a
        return eighths(rng, 4), b, [(f, F(0))], a, j
    # The levels are the first peak, y, at which the way turns, and the target's acceleration.
    f = y = F(rng.randint(1, int(8 * a)), 8)
    p = F(rng.randint(1, int(8 * a)), 8) if how == 2 else a
    hold = F(rng.randint(1, 200), 8) / a if how == 0 else F(0)
    if how == 1:
        f = y + F(rng.randint(1, 16), 8)
    if b > p or f > a:
        return None
    # The speed at the level y is p y / 2, and the first peak with its hold gains p (p + hold).
    u = (p * y / 2 - p * (p + hold) + b * b / 2) / j
    return u, b, [(p, hold / j), (y, F(0)), (f, F(0))], a, j


def at_limit(rng):
    """The same for a joint that starts with the speed 0 at the acceleration limit."""
    exact = rng.random() < .5
    a = F(rng.choice((1, 2, 3))) if exact else F(rng.uniform(.5, 5))
    j = F(rng.choice((1, 2, 5))) if exact else F(rng.uniform(1, 20))
    any_of = lambda most: F(rng.randint(-8, 8), 8) * most if exact else F(rng.uniform(-1, 1)) * most
    hold = lambda: rng.choice((F(0), abs(any_of(1))))
    low = any_of(a)
    return F(0), a, [(a, hold()), (low, hold() if low in (0, -a) else F(0)), (rng.choice((a, any_of(a))), F(0))], a, j


def in_round(rng):
    """The same for any joint with levels in eighths, whose speed limit is often the greatest speed itself."""
    a, j = F(rng.choice((1, 2, 4))), F(rng.choice((1, 2, 4)))
    b, f = (F(rng.randint(-8, 8), 8) * a for _ in range(2))
    high, low = F(rng.randint(0, 8), 8) * a, F(rng.randint(-8, 0), 8) * a
    hold = lambda level, there: rng.choice((F(0), F(rng.randint(0, 16), 8))) if there else F(0)
    levels = [(max(b, high), hold(high, max(b, high) == a))] + rng.choice(([], [(F(0), hold(F(0), True))])) + [(min(f, low), hold(low, min(f, low) == -a)), (f, F(0))]
    return eighths(rng, 4), b, levels, a, j


DRAWN = {MEETING: meeting, LIMIT: at_limit, ENDING: at_limit, ROUND: in_round}


def in_numbers(rng, kind):
    """A request of these kinds and the phases of its motion, or None if the draw does not fit."""
    found = DRAWN[kind](rng)
    if not found:
        return None
    u, b, levels, a, j = found
    phases = through(b, levels, j)
    # Read the other way round the way stays, and the accelerations change their signs. And the other direction changes all signs.
    (way, w, f), *_ = follow((0.0, u, b, 0.0, 0.0, 0.0, 1.0, a, j), phases)
    if rng.random() < .5 if kind in (MEETING, ROUND) else kind == ENDING:
        u, b, w, f, phases = w, -f, u, -b, phases[::-1]
    if rng.random() < .5:
        u, b, w, f, way, phases = -u, -b, -w, -f, -way, [(length, -rate) for length, rate in phases]
    fastest = follow((0.0, u, b, 0.0, 0.0, 0.0, 1.0, a, j), phases)[1]
    settled = (abs(x + s * c * abs(c) / (2 * j)) for x, c, s in ((u, b, 1), (w, f, -1)))
    v = 100.0 if kind == MEETING else rng.choice((100.0, up(max(fastest, *settled, F(1, 8)))))
    pf = float(way)
    for _ in range(rng.randrange(3) if pf else 0):
        pf = math.nextafter(pf, rng.choice((-INF, INF)))
    return (0.0, *map(float, (u, b)), pf, *map(float, (w, f)), v, float(a), float(j)), phases


def edge(rng, jerk=True):
    """Shed acceleration, brake from unit speed to rest, or reverse. Either limit may have up to 100 steps to spare."""
    sign = rng.choice((-1, 1))
    a = rng.choice((0., 1., 2.**-rng.randint(4, 26))) if jerk else 0.
    v = 1 - a*a/2
    d = sign * (1 + a - a**3/6 if jerk else .5)
    moving, rest = (sign*v, sign*a), (0., 0.)
    start, end = (moving, rest) if rng.choice((True, False)) else (rest, (sign*v, -sign*a))
    limit = lambda: math.nextafter(1., INF, steps=rng.choice((0, rng.randint(1, 100))))
    return (0., *start, d, *end, limit(), limit(), 1. if jerk else INF), F(2 + a if jerk else 1)


def gathered(rng, kind, jerk, n):
    """Joints with a motion of each that all take the same time. The first joint is next to a tie. Without a `jerk` that says it, some have a jerk limit."""
    if kind in DRAWN:
        while True:
            found = in_numbers(rng, kind)
            if found and may_ask(found[0]) and sum(length for length, _ in found[1]) and ends(*found):
                return [found]
    pick = lambda: (with_jerk if jerk or jerk is None and rng.random() < .5 else without_jerk)
    while True:
        found = pick()(rng, kind, None)
        if not found:
            continue
        given, phases = found
        time = sum(length for length, _ in phases)
        if not time or not may_ask(given) or not ends(given, phases):
            continue
        asked = [found]
        for _ in range(100 * n):
            if len(asked) == n:
                rng.shuffle(asked)
                return asked
            if not jerk and given[8] == INF and rng.random() < .2:
                # The same joint in another unit of length: the only other one whose single ramp takes exactly as long.
                scale = rng.choice((-1, 1)) * 2.0 ** (rng.choice((-1, 1)) * (len(asked) if n < 8 else rng.randint(1, 7)))
                other = (*[x * scale for x in given[:6]], *[x * abs(scale) for x in given[6:8]], INF)
                if may_ask(other):
                    asked.append((other, [(length, rate * F(scale)) for length, rate in phases]))
                continue
            found = pick()(rng, kind, time)
            if found and may_ask(found[0]) and ends(*found):
                asked.append(found)


def around(rng, kind, jerk, n):
    """A request whose joints all have a motion of the same time, and that time."""
    found = gathered(rng, kind, jerk, n)
    return [given for given, _ in found], sum(length for length, _ in found[0][1])


def repaired(given, phases, longer):
    """The phases changed so that they end at the acceleration of the target and take longer by so much, or None."""
    j = F(given[8])
    phases = [(F(0), rate) for rate in (j, F(0), -j)] + phases + [(F(0), rate) for rate in (j, F(0), -j)]
    gap = F(given[5]) - F(given[2]) - sum(length * rate for length, rate in phases)
    order = sorted(range(len(phases)), key=lambda i: -phases[i][0])
    for i in order:
        for k in order:
            if phases[i][1] <= phases[k][1]:
                continue
            more = (gap - longer * phases[k][1]) / (phases[i][1] - phases[k][1])
            found = list(phases)
            found[i], found[k] = (phases[i][0] + more, phases[i][1]), (phases[k][0] + longer - more, phases[k][1])
            if ends(given, found):
                return found
    return None


def restarted(planner, rng, jerk, n, far=False):
    """The request from a state on the way of an answer, rounded, and a time in which each joint has a motion, or None if none is known: near the end what is
    left misses the target by more than the table, since the positions are rounded."""
    kind = rng.choice(ORDINARY[:-1])
    asked = [tuple(fresh(rng, kind, jerk, i == 0)) for i in range(n)]
    if far:
        shift = rng.choice((-1, 1)) * spread(rng, 1, 5)
        asked = [(x[0] + shift, *x[1:3], x[3] + shift, *x[4:]) for x in asked]
    code, answers = planned(planner, asked)
    if code or not all(finite(r) for _, r in answers):
        return asked, None
    ways = [steps(x, q, r) for x, (q, r) in zip(asked, answers)]
    whole = max(lasts(r, way) for (_, r), way in zip(answers, ways))
    left = whole * F(spread(rng, -4, 0))
    now, rest = [], []
    for x, way in zip(asked, ways):
        at, before, after = whole - left, [], []
        for length, rate in way:
            part = min(length, max(at, 0))
            before.append((part, rate))
            after.append((length - part, rate))
            at -= length
        found = follow(x, before)
        if found is None:
            return asked, None
        p, u, b = found[0]
        v, a = x[6:8]
        now.append((float(F(x[0]) + p), max(-v, min(v, float(u))), max(-a, min(a, float(b))) if jerk else 0.0, *x[3:]))
        rest.append(after)
    if not all(map(may_ask, now)):
        return now, None
    longer = max(left / 2 ** 44 + F(x[7] / x[8] if jerk else x[6] / x[7]) / 2 ** 50 for x in now)
    time = left + longer
    for x, way in zip(now, rest):
        if jerk:
            found = repaired(x, way, time - sum(length for length, _ in way))
        else:
            found = mix_to(x, F(x[4]), time)
        if found is None or not ends(x, found):
            return now, None
    return now, time


# ---- Joints that may arrive only from a time on, or after whole cycles

PACES = ("a duration", "cycles", "both")
WAITING = "waits at rest"
LATER = "after waits"
ONE_WAIT = "one joint waits"
NAMES = {True: "jerk limit", False: "no jerk limit", None: "both kinds"}
MANY = 16  # more joints than this need memory of the caller


def whole(least, cycle, end=0.0):
    """The first time from `least` on after a whole number of cycles that is not before the number `end` when it is rounded up, and the number of cycles;
    without a cycle the later of the two."""
    if not cycle:
        return max(F(least), F(end)), 0
    count = max(math.ceil(F(least) / F(cycle)), math.floor(F(end) / F(cycle)))
    count += F(up(count * F(cycle))) < end
    return count * F(cycle), count


def paced(planner, asked, least, cycle, waits=None):
    """The code, the answers as in `planned`, and the number of cycles; `planner.raised` says whether the answers are under raised limits,
    and `planner.only_raised` whether none was found under those as given."""
    n, cycles, tries = len(asked), ctypes.c_double(-1), ctypes.c_uint32()
    joints = (Joint * n)(*map(joint, asked))
    more = ctypes.c_double(least), ctypes.c_double(cycle), ctypes.byref(cycles), ctypes.byref(tries)
    kinds = {x[8] < INF for x in asked}
    if len(kinds) > 1 or n > MANY or waits:
        moves, turns, before = (Move * n)(), (Ramps * n)(), (ctypes.c_double * (2 * n))(*(x for w in waits or [(0.0, 0.0)] * n for x in w))
        code = planner.call("fast_mixed_group", joints, moves, turns, ctypes.c_size_t(n), before, ctypes.c_size_t(2 * n), *more)
        planner.raised, planner.only_raised = tries.value in (2, 3), tries.value == 3
        return code, [(q, m if x[8] < INF else r) for x, q, m, r in zip(asked, joints, moves, turns)], cycles.value
    answers = ((Move if kinds == {True} else Ramps) * n)()
    code = planner.call("fast_paced_group" if kinds == {True} else "fast_paced_plain_group", joints, answers, *more)
    planner.raised, planner.only_raised = tries.value in (2, 3), tries.value == 3
    return code, list(zip(joints, answers)), cycles.value


def longer(given, phases, time):
    """A motion of this joint for the time, a little longer than that of the phases, or None."""
    late = time - sum(length for length, _ in phases)
    if not late:
        return phases
    found = repaired(given, phases, late) if given[8] < INF else mix_to(given, F(given[4]), time)
    return found if found and ends(given, found) else None


def parts_of(x):
    """The number as two floats, as near as they get."""
    high = float(x)
    return high, float(x - F(high))


def paces(rng, pace, time):
    """A cycle that ends at about the time, or 0, the time of the arrival after whole cycles of it, and a least duration."""
    cycle = up(time / rng.choice((1, 2, 3, rng.randint(1, 3000)))) if pace != PACES[0] else 0.0
    time = F(up(whole(0.0, cycle, up(time))[0])) if cycle else time
    return cycle, time, 0.0 if pace == PACES[1] else math.nextafter(float(time * F(rng.choice((1, .5, rng.random())))), 0)


def down(x):
    """The last float that is not above x."""
    y = float(x)
    return y if F(y) <= x else math.nextafter(y, -INF)


def late(rng, jerk, time):
    """A joint that waits and then has a motion to its target until the arrival, and for how long it waits. The motion lasts a float."""
    while True:
        (given, phases), = gathered(rng, KINDS[0], jerk, 1)
        own = sum(length for length, _ in phases)
        wait = parts_of(time - own - own / 2 ** 50)
        if own < time and longer(given, phases, F(down(time - sum(map(F, wait))))):
            return given, wait


def allowing(rng, kind, jerk, n, pace):
    """A request, a least duration and a cycle, a time that both allow in which each joint has a motion, and how long each waits before it, or None."""
    if kind == LATER:
        cycle, time, least = paces(rng, pace, F(spread(rng, -2, .9)))  # a float, as each arrival is
        asked, waits = zip(*(late(rng, jerk, time) for _ in range(n)))
        return list(asked), least, cycle, time, list(waits)
    while True:
        found = gathered(rng, "at a tie", jerk, n - 1) if kind == ONE_WAIT else gathered(rng, kind, jerk, n)
        cycle, time, least = paces(rng, pace, sum(length for length, _ in found[0][1]))
        if kind == ONE_WAIT:
            time = F(up(time))
            if time < F(.01):
                continue
        if (not cycle or cycle >= 1e-9) and all(longer(given, phases, time) for given, phases in found):
            if kind == ONE_WAIT:
                given, wait = late(rng, jerk, time)
                at = rng.randrange(n)
                asked = [x for x, _ in found]
                asked.insert(at, given)
                waits = [(0.0, 0.0)] * n
                waits[at] = wait
                return asked, least, cycle, time, waits
            return [given for given, _ in found], least, cycle, time, None


def reaches(x, time):
    """Whether a joint that starts at rest has a motion of the time that ends within the share of the row around a target at rest, in 60 digits: whether the
    furthest one that ends as fast as the row allows gets there."""
    with localcontext() as context:
        context.prec = 60
        def number(y):
            return Decimal(F(y).numerator) / F(y).denominator

        def ramp(w):  # from rest to the speed w
            return w / a if x[8] == INF else w / a + a / j if w * j > a * a else 2 * (w / j).sqrt()

        way, v, a, t = abs(number(x[3]) - number(x[0])), number(x[6]), number(x[7]), number(time)
        j = number(x[8]) if x[8] < INF else None
        left = number(share(x) * table(x, F(time))[0])
        low, high = left, v
        if ramp(left) > t:
            return False
        slack = 1 + Decimal("1e-50")  # what 60 digits lose: a motion may take the time or end on the row exactly
        for peak in (high, *[None] * 180):
            peak = (low + high) / 2 if peak is None else peak
            low, high = (peak, high) if ramp(peak) + ramp(peak - left) <= t * slack else (low, peak)
            if high - low <= high * Decimal("1e-52"):
                break
        first, last = ramp(low), ramp(low - left)
        far = low * first / 2 + (low + left) * last / 2 + low * (t - first - last)
        return (far + number(share(x) * table(x, F(time))[1])) * slack >= way


def rest_time(asked):
    """The first time in which each of these joints, all from rest to rest, has a motion that ends within the share of its row. It is no float: rounded up it
    would be later, and an answer could be later by as much."""
    def about(x):
        way, v, a, j = abs(x[3] - x[0]), *x[6:9]
        ramp = lambda w: w / a + a / j if w * j > a * a else 2 * math.sqrt(w / j)
        if way >= v * ramp(v):
            return way / v + ramp(v)
        return 4 * (way / (2 * j)) ** (1 / 3) if j < INF and way <= 2 * a ** 3 / j ** 2 else a / j + math.sqrt((a / j) ** 2 + 4 * way / a)
    times = [about(x) for x in asked]
    slow = [x for x, time in zip(asked, times) if time >= max(times) * (1 - 1e-9)]
    low, high = max(times) * (1 - 1e-10), max(times) * (1 + 1e-10)
    while math.nextafter(low, INF) < high:
        middle = low + (high - low) / 2
        low, high = (low, middle) if all(reaches(x, middle) for x in slow) else (middle, high)
    low, high = F(low), F(high)
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (low, middle) if all(reaches(x, middle) for x in slow) else (middle, high)
    return high


def resting(rng, jerk, n, pace):
    """The same between states at rest, where each time from the least one on is possible: the first that is allowed there is known."""
    while True:
        kinds = [jerk if jerk is not None else rng.random() < .5 for _ in range(n)]
        asked = [tuple(fresh(rng, "from rest to rest", x, i == 0)) for i, x in enumerate(kinds)]
        fastest = rest_time(asked)
        least = 0.0 if pace == PACES[1] else float(fastest) * rng.choice((rng.random(), 1 + rng.random(), spread(rng, 0, 2)))
        cycle = rng.choice((1e-3, 5e-4, .01, .5, rng.random(), up(fastest / 3))) if pace != PACES[0] else 0.0
        time, _ = whole(least, cycle, fastest)
        if time < LONGEST:
            return asked, least, cycle, time, None


# A duration and a cycle for two joints that take 4 s, and the time of their arrival, or None if the code has to be that for more than 7000 s.
TOO_LONG = 8
ALLOWED = ((0.0, 0.0, 4.0), (5.0, 0.0, 5.0), (LONGEST, 0.0, LONGEST), (0.0, 7000.0, LONGEST), (4.5, 1.5, 4.5), (4.6, 1.5, 6.0), (math.nextafter(LONGEST, INF), 0.0, None),
           (0.0, 7000.1, None), (6999.9999, 0.3, None), (1e20, 0.0, None), (1e20, 0.7, None), (1e300, 1e-12, None), (0.0, 1e300, None))


# Waits, a least duration and a cycle for two joints that stay where they are, and the number of cycles until they arrive. Three cycles of 0.1 s end
# after 0.30000000000000004 s only if they are rounded up, as an arrival is; the least duration counts without rounding.
STAYING = (((0.30000000000000004, 0.0), 0.0, 0.1, 3), ((0.0, 0.0), 0.30000000000000004, 0.1, 4), ((0.30000000000000004, 2.0 ** -55), 0.0, 0.1, 4), ((0.5, 0.0), 2.0, 0.5, 4))


def allowed_times(planner):
    """Whether an arrival is not the first one that is allowed, for `ALLOWED`, `STAYING` and each kind of joints."""
    failed = 0
    for jerks in ((1.0, 1.0), (INF, INF), (1.0, INF)):
        asked = [(0.0, 0.0, 0.0, 2.0 if j < INF else 4.0, 0.0, 0.0, 2.0, 1.0, j) for j in jerks]
        for least, cycle, time in ALLOWED:
            code, answers, cycles = paced(planner, asked, least, cycle)
            right = not code and allowed(F(time)) >= F(answers[0][1].time) >= max(2 * F(time) - allowed(F(time)), F(least)) if time else code == TOO_LONG
            if time:
                count = whole(least, cycle, 4.0)[1]
                right = right and cycles == count and all(r.time == (up(count * F(cycle)) if cycle else answers[0][1].time) for _, r in answers)
            if not right:
                failed += 1
                print(f"FAIL from {least} s on in cycles of {cycle} s: {code or answers[0][1].time}, not {time or TOO_LONG}")
        for wait, least, cycle, count in STAYING:
            still = [(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 1.0, j) for j in jerks]
            waits = [wait, (0.0, 0.0)]
            code, _, cycles = paced(planner, still, least, cycle, waits)
            if code or cycles != count or on_pace(planner, still, least, cycle, F(up(count * F(cycle))), waits)[0] != "right":
                failed += 1
                print(f"FAIL after a wait of {wait}, from {least} s on in cycles of {cycle} s: {code or cycles}, not {count} cycles")
    print(f"{'FAIL' if failed else 'ok':5}the first times that are allowed: {failed} of {3 * len(ALLOWED + STAYING)} missed", flush=True)
    return bool(failed)


def on_pace(planner, asked, least, cycle, time, waits=None):
    """As `judged`, for a group that may arrive only when that is allowed."""
    code, answers, cycles = paced(planner, asked, least, cycle, waits)
    if code:
        return ("refused" if code == NO_ANSWER else "wrong"), None
    if planner.raised:
        answers = [(lifted(q), r) for q, r in answers]
        asked = [(*x[:6], q.limits.v_max, q.limits.a_max, q.limits.j_max) for x, (q, _) in zip(asked, answers)]
    if any(faulty(x, q, r, True) for x, (q, r) in zip(asked, answers)):
        return "wrong", None
    if not math.isfinite(cycles) or not cycle and cycles:
        return "wrong", None
    exact = F(cycles) * F(cycle)
    if waits:
        # Each motion lasts the last float that its wait leaves until the arrival, so the end of any of them, rounded up, is the arrival.
        before = [sum(map(F, w)) for w in waits]
        longest = F(up(exact)) if cycle else F(up(max(w + F(r.time) for w, (_, r) in zip(before, answers))))
        if any(longest < w or r.time != down(longest - w) for w, (_, r) in zip(before, answers)):
            return "wrong", None
    else:
        longest = F(answers[0][1].time)
        if len({r.time.hex() for _, r in answers}) > 1:
            return "wrong", None
    if (longest != up(exact) or cycles != int(cycles) or exact < least or exact > LONGEST) if cycle else longest < least or longest > LONGEST:
        return "wrong", longest
    return ("longer" if longest > allowed(time) else "right"), longest


# ---- The check

PLANNERS = {}


def block(name, path, kind, jerk, n, count):
    """The counts of some requests, and the longest answers: how many times the time of the known motion, how much longer, and the request."""
    planner = PLANNERS.setdefault(path, Planner(path)) if path not in PLANNERS else PLANNERS[path]
    rng = random.Random(name)
    counts, worst = Counter(), []
    for _ in range(count if isinstance(kind, tuple) else 0):
        what, pace = kind
        asked, least, cycle, time, waits = resting(rng, jerk, n, pace) if what == WAITING else allowing(rng, what, jerk, n, pace)
        said, longest = on_pace(planner, asked, least, cycle, time, waits)
        counts[said] += 1
        counts["only raised"] += said != "refused" and planner.only_raised
        if said != "right":
            late = said == "longer"
            worst.append((float(longest / time) if late else 0.0, float(longest - time) if late else 0.0, (least, cycle, waits, asked), float(time)))
    for _ in range(0 if isinstance(kind, tuple) else count):
        asked, time = restarted(planner, rng, jerk, n, kind != "restarted") if kind.startswith("restarted") else around(rng, kind, jerk, n)
        if time is None:
            counts["unknown"] += 1
            continue
        said, longest = judged(planner, asked, time)
        if n == 1:
            also, only = once_more(planner, asked[0])
            counts["only raised"] += only
            said = "wrong" if also == "wrong" else said
        counts[said] += 1
        if said == "longer":
            worst.append((float(longest / time), float(longest - time), asked, float(time)))
        elif said != "right":
            worst.append((0.0, 0.0, asked, float(time)))
    return counts, worst


def fixed(planner):
    """Whether one of the fixed requests has no right answer."""
    failed = False
    for what, joints in FIXED:
        asked, times = [x for x, _, _ in joints], set()
        for given, s, row in joints:
            phases = through(F(given[1]), [(s * F(level), F(0)) for level in row], F(given[7])) if given[8] == INF else drawn(given, row, s)
            if not may_ask(given) or not ends(given, phases):
                sys.exit(f"the known motion of a fixed request does not end within the table: {what}")
            times.add(sum(length for length, _ in phases))
        time, = times
        said, longest = judged(planner, asked, time)
        failed |= said != "right"
        print(f"{'ok' if said == 'right' else 'FAIL':5}{what}: {said}, {'no time' if longest is None else f'{float(longest):.6g} s'} where {float(time):.6g} s is enough")
    # One ramp ends at 1. The other joint goes steadily for just the last 2^-30 s.
    h = 2**-30
    ramp = (0, 0, 0, .5, 1, 0, 2, 1, INF)
    steady = (0, 1, 0, h, 1, 0, 2, 1, INF)
    waited = on_pace(planner, [ramp, steady], .5, 0, F(1), [(0, 0), (1 - h, 0)])
    if waited != ("right", 1):
        print("FAIL the first shared time after a wait", waited)
        failed = True

    # The second joint ends at the speed limit with positive acceleration. Both joints must arrive without raising it.
    pair = [(0.6787927257352804, 0.5205940723058127, 0., 0.6787933690388631, 0.5205940723414146, 0.,
             0.520594072341428, 0.6911800672094686, 93.29589822816386),
            (0., 3.319527809829119, 0., 4.101975511802959e-06, 3.319527809829174, 5.547379787152308e-07,
             3.319527809829174, 1.9128745077673868, 1.5294787438985646)]
    # The acceleration holds last nearly 10 s each. Each ramp takes only 10^-14 s.
    wide = (0., 0., 0., .0001, 0., 0., .001, 1e-6, 1e8)
    for asked, time in [(pair, 1.235710542823892e-6), ([wide, wide], 20.00000000000002)]:
        said, _ = judged(planner, asked, F(time))
        if said != "right":
            print("FAIL shared arrival", said, asked)
            failed = True
    return failed


def faults(planner, given, row):
    """The clauses that the check says the row breaks, if it is asked with the time `LONGEST`."""
    ask = planner.library.fast_faults
    ask.argtypes = ctypes.POINTER(Request), ctypes.POINTER(Motion), ctypes.c_double, ctypes.c_double
    q = request(given)
    time = LONGEST * F(given[8]) + F(given[2]) - F(given[5])
    return ask(ctypes.byref(q), ctypes.byref(Motion(3, 0, (*[0.0] * 8, *row))), float(time), float(time - F(float(time))))


# From rest or to rest at the speed limit 1 or next to it: what is asked, the row, its time, and whether the check has to say yes. The two halves of a row
# give the speed between the peaks twice. The motion is run from its start, so the start's half has the speed that it really gets to, however the
# check reads it: in the first two cases backwards in time.
TOPS = [
    ("the start's half past the limit, read backwards", (0, .5, 0, 10, 0, 0, 1, 1, 1),
     (0.7071054129280907, 1.0, 2.7365197380945664e-06, 2.7284841053187846e-14, 7.939339828217326), F(11.353553390593273), False),
    ("neither half past it, read backwards", (0, .5, 0, 10, 0, 0, 1, 1, 1), (0.7071067811865476, 1.0, 0, 0, 7.939339828220179), F(11.353553390593273), True),
    ("only the target's half past it", (0, 0, 0, 10, .5, 0, 1, 1, 1),
     (1.0, 0.7071054129280907, 2.7284841053187846e-14, 2.7365197380945664e-06, 7.939339828217326), F(11.353553390593273), True),
    ("only the target's half past it, without a hold", (0, 0, 0, 2 + 3 * 2.0 ** -45, 0, 0, 1, 2, 1), (1.0, 1 + 2.0 ** -45, 0, 0, 0), 4 + F(1, 2 ** 44), True),
]


def tops(planner):
    """Whether the check lets a motion pass its speed limit by more than the table has, or refuses one that does not."""
    ask, failed = planner.library.fast_faults, False
    ask.argtypes = ctypes.POINTER(Request), ctypes.POINTER(Motion), ctypes.c_double, ctypes.c_double
    for what, given, row, time, right in TOPS:
        p, h = F(row[0]), F(row[2])
        # The table has 2^-43, and the check a quarter of it.
        if (F(given[1]) + p * (p + h) <= F(given[6]) * (1 + F(1, 2 ** 45))) != right:
            sys.exit(f"the known speed is another one: {what}")
        q = request(given)
        said = ask(ctypes.byref(q), ctypes.byref(Motion(3, 0, (*[0.0] * 8, *row))), float(time), float(time - F(float(time))))
        # Two halves that are too far from each other also miss the speed of the target: only the limit is asked about here.
        good = bool(said & 8) != right
        failed |= not good
        print(f"{'ok' if good else 'FAIL':5}{what}: {f'refused, {said}' if said & 8 else 'taken'}")
    return failed


def spare(given, row):
    """What the row leaves of `LONGEST`, times the jerk limit."""
    p, z, h, k, c = map(F, row)
    return LONGEST * F(given[8]) - (2 * p + 2 * z + h + k + c - F(given[2]) + F(given[5]))


def last(rng):
    """A joint that passes at 1 m/s, and a row of about `LONGEST` with parts of every size, often of exactly this time; also whether it takes no more."""
    j = rng.choice((1.0, 2.0 ** rng.randint(-8, 8), spread(rng, -2, 2)))
    whole = LONGEST * F(j)
    tiny = lambda: rng.choice((0.0, *[float(whole) * 2.0 ** -rng.randint(46, 110) * rng.choice((1, rng.random()))] * 3))
    p, z, h, k, c = [tiny() for _ in range(5)]
    # The long phase is the hold at a peak of 0 or the cruise: at any other acceleration the speed would change.
    held = rng.random() < .5
    if held:
        p = 0.0
    b, f = rng.choice((0.0, p, -tiny())), rng.choice((0.0, -z, tiny()))
    given = (0.0, 1.0, b, 7000.0, 1.0, f, 2.0, 1.0, j)
    left = lambda: spare(given, (p, z, h, k, c))
    long = float(left() + F(h if held else c) - whole / 2 ** rng.randint(50, 60))
    h, c = (long, c) if held else (h, long)
    k = max(float(F(k) + left()), 0.0)
    if rng.random() < .5:
        k = max(k + rng.choice((-1, 1)) * float(whole) * 2.0 ** -rng.randint(55, 110), 0.0)
    return given, (p, z, h, k, c), left() >= 0


def last_steep(rng):
    """The same for a joint that starts at a large acceleration, now and then a rounding above the limit, and brakes at any one."""
    while True:
        a = rng.choice((spread(rng, -3, 9), 1e9 - 2.0 ** -23))
        b = a * rng.choice((1, 1 + 2.0 ** -40, rng.random(), -rng.random()))
        p, z = max(b, 0.0), a * rng.choice((0, rng.random()))
        f = -z * rng.choice((0, 1, rng.random()))
        j = min(9e8, max(1e-3, a * a / spread(rng, 0, 8.7)))
        request = lambda way, w: (0.0, 0.0, b, way, w, f, 9e8, a, j)
        c = float(spare(request(0.0, 0.0), (p, z, 0.0, 0.0, 0.0)) - LONGEST * F(j) / 2 ** rng.randint(50, 60))
        if c < 0:
            continue
        k = max(float(spare(request(0.0, 0.0), (p, z, 0.0, 0.0, c))), 0.0) if z == 0 else 0.0
        if z == 0 and rng.random() < .5:
            k = max(k + rng.choice((-1, 1)) * LONGEST * j * 2.0 ** -rng.randint(55, 70), 0.0)
        row = p, z, 0.0, k, c
        (way, w, _), fastest, *_ = follow(request(0.0, 0.0), drawn(request(0.0, 0.0), row, 1))
        given = request(float(way), float(w))
        # A row whose time differs from the one it is asked with by more than its roundings is refused for that.
        if fastest < 8e8 and abs(spare(given, row)) <= LONGEST * F(j) / 2 ** 53 and may_ask((*given[:2], max(-a, min(a, b)), *given[3:])):
            return given, row, spare(given, row) >= 0


def ending(planner, count, seed):
    """Whether the check is wrong about a row next to `LONGEST`."""
    rng = random.Random(f"{seed} last")
    rows = [*LAST, *(rng.choice((last, last_steep))(rng) for _ in range(count))]
    wrong = [(given, row, short, said) for given, row, short in rows if (said := faults(planner, given, row)) != (0 if short else LASTS)]
    print(f"{'FAIL' if wrong else 'ok':5}rows next to {LONGEST} s: {sum(short for *_, short in rows)} that take no more, {sum(not short for *_, short in rows)} later, "
          f"{len(wrong)} judged wrongly" + (f", the first {wrong[0]}" if wrong else ""), flush=True)
    return bool(wrong)


def timed(planner, count=400, n=7):
    """Whether a plan of a group takes longer than it may."""
    failed = False
    for kind, most in SLOWEST.items():
        rng, found, slowest = random.Random(f"times {kind}"), [], 0
        for _ in range(count):
            if kind == "ordinary":
                asked = [tuple(fresh(rng, rng.choice(ORDINARY[:-1]), True, i == 0)) for i in range(n)]
            else:
                asked = (restarted(planner, rng, True, n) if kind == "restarted" else around(rng, kind, True, n))[0]
            joints, least = (Joint * n)(*map(joint, asked)), INF
            for _ in range(5):
                start = clock.perf_counter()
                planner.plan(joints, True)
                took = clock.perf_counter() - start
                least, slowest = min(least, took), max(slowest, took)
            found.append(least)
        found.sort()
        failed |= found[-1] > most
        print(f"{'FAIL' if found[-1] > most else 'ok':5}{count} plans of {n} joints, {kind}, the best of 5 calls each: {sum(found) / count * 1e6:.0f} µs on average, 99 % within {found[count * 99 // 100 - 1] * 1e6:.0f}, "
              f"the largest {found[-1] * 1e6:.0f}, at most {most * 1e6:.0f}; the slowest call {slowest * 1e6:.0f}", flush=True)
    return failed


def most_unanswered(kind, jerk, n, count):
    """How many of the requests may go without an answer."""
    return int(most_refused(UNANSWERED[kind], count)) if jerk and n == 1 and kind in UNANSWERED else 0


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library")
    parser.add_argument("count", nargs="?", default="4000")
    parser.add_argument("seed", nargs="?", default="1")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    count = args.count
    if count == "edges":
        if args.json:
            parser.error("edges has no table to record")
        planner = Planner(args.library)
        rng = random.Random("edges " + args.seed)
        for jerk in (True, False):
            for _ in range(400):
                x, time = edge(rng, jerk)
                for asked in ([x], [x, x]):
                    word, _ = judged(planner, asked, time)
                    if word != "right":
                        sys.exit(f"{word}: {asked}")
        return 0
    count, seed = 800 if count == "short" else int(count), int(args.seed)
    if count < 1:
        sys.exit("REQUESTS has to be at least 1")
    failed = fixed(Planner(args.library))
    failed |= tops(Planner(args.library))
    failed |= allowed_times(Planner(args.library))
    failed |= timed(Planner(args.library))
    failed |= ending(Planner(args.library), 20 * count, seed)
    # Without a jerk limit the table has no room for rounded positions.
    rows = [(kind, jerk, n) for jerk in (True, False) for kind in KINDS for n in JOINTS if kind != KINDS[-1] or jerk]
    rows += [(kind, True, 1) for kind in DRAWN]
    # Fewer of the kinds with a pace, which are many or slow to draw. A tiny move takes less than any cycle.
    rows += [((kind, pace), jerk, n) for jerk in (True, False, None) for kind in (*KINDS[:2], "tiny move", WAITING, LATER, ONE_WAIT) for pace in PACES[:1 if kind == "tiny move" else 3]
             for n in ((2, 7) if jerk is not None else (2, 7, MANY + 8))]
    counted = [max(count // (16 if kind[0] in (LATER, ONE_WAIT) else 4), 1) if isinstance(kind, tuple) else count for kind, _, _ in rows]
    parts = [[min(BLOCK, most - at) for at in range(0, most, BLOCK)] for most in counted]
    found = each(block, [(f"{seed} {kind} {jerk} {n} {i}", args.library, kind, jerk, n, part) for (kind, jerk, n), of in zip(rows, parts) for i, part in enumerate(of)], 1)
    record = []
    for (kind, jerk, n), of, count in zip(rows, parts, counted):
        counts, worst, exceptions = Counter(), [], []
        for i in range(len(of)):
            more, longest = next(found)
            if longest:
                exceptions.append(i)
            counts += more
            worst += longest
        known = count - counts["unknown"]
        most = most_unanswered(kind, jerk, n, known)
        # That only raised limits have an answer has to stay an exception.
        rescued = int(most_refused(RESCUED, known))
        bad = counts["right"] + min(counts["refused"], most) < known or known < LEAST_KNOWN * count or counts["only raised"] > rescued
        failed |= bad
        if args.json:
            record.append(dict(kind=kind, jerk=jerk, joints=n, drawn=count, **counts, exceptions=exceptions))
        longer = [x for x in worst if x[0]]
        print(f"{'FAIL' if bad else 'ok':5}{NAMES[jerk]:14}{', '.join(kind) if isinstance(kind, tuple) else kind:32}{n:2} joint{'s' if n > 1 else ' '} {known} of {count} with a known motion, "
              f"{counts['longer']} answers longer" + (f", up to {max(x[0] for x in longer):.3g} times and {max(x[1] for x in longer):.3g} s" if longer else "")
              + f", {counts['refused']} without an answer{f', at most {most}' if most else ''}, {counts['wrong']} wrong, "
              f"{counts['only raised']} only under raised limits, at most {rescued}", flush=True)
        if worst:
            times, _, asked, time = max(worst, key=lambda x: x[0])
            print(f"       {'the longest' if times else 'one without a right answer'}, where {time!r} s is enough: {asked}")
    if args.json:
        rows = ",\n".join(json.dumps(row, separators=(",", ":")) for row in record)
        args.json.write_text(f'{{"seed":{seed},"block_size":{BLOCK},"results":[\n{rows}\n]}}\n')
    return failed


if __name__ == "__main__":
    sys.exit(main())
