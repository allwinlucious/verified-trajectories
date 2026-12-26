"""Planning again in every cycle from the rounded sample: why it may never arrive, and what does.

    python tests/stress_replan.py cycle  LIBRARY                       loops that repeat exactly, and that no plan may leave
    python tests/stress_replan.py why    LIBRARY [--moves 200]         where the remaining time grows, and by what
    python tests/stress_replan.py arrive LIBRARY [--moves 200] [--ruckig LOOP]    how many moves arrive, by kind of loop
    python tests/stress_replan.py change LIBRARY [--moves 200]         loops with motion_replan whose cycle time changes
    python tests/stress_replan.py check  LIBRARY [--moves 200]         every answer of motion_replan, in loops and out of them

A fresh loop plans in every cycle from the sample one cycle into the last plan. `cycle` starts it on the last ramp
of a motion and follows it until a state comes back bit for bit. For every state of the round it then decides exactly
that the contract of position_state allows one answer only: that the times of all displacements within the end
tolerance are too long for a nearby answer. `sample` is one function of the trajectory. So no program that keeps the two
contracts can leave the round, whatever it computes. The exit code is 1 if there is no such round.

`why` stops at the first plan that takes over a cycle longer than the rest of the last one. It looks for the
least change of the target position with which the time doesn't grow, and compares it with the end tolerance.

`arrive` compares the fresh loop, the same loop with motion_replan and, with oracle/ruckig/loop.cpp built, both loops
of Ruckig. A move that takes more than 5 times its first duration doesn't arrive.

`change` counts the moves that take a detour or never arrive when the cycle time passed to motion_replan changes once, or in every
cycle as a measured one would.

`check` follows loops with motion_replan and decides every answer again in exact fractions: the rest is kept exactly if no
plan is strictly shorter, the time left goes down by a cycle at least, and after ceil(T / cycle) cycles the motion has ended,
on its target. No command may jump: from one to the next the joint moves as its speed and a_max allow. Then it changes one
thing at a time (a state by one unit in the last place, the target, a limit,
the control, the words held, the cycle time) and asks for the answer of motion_plan or the refusal.
"""
import argparse
import math
import random
import struct
import subprocess
import sys
import time
from collections import Counter
from fractions import Fraction as Q
from multiprocessing import Pool

import stress_library as model
from common import ETA, cmp, compare_position_state_time, position_state_tolerances

INF, KEPT = math.inf, model.motion._KEPT
NAMES = ("velocity", "velocity_state", "position_state", "position_jerk_general", "position_jerk_state", "position", "scurve")
SAVED = 1 + Q(1, 2**10)  # a nearby answer has to be quicker by this


def follow(library, case, cycle, most):
    """The states of the fresh loop, each with the trajectory planned from it, until it ends."""
    for _ in range(most):
        code, raw, _ = library.plan(case)
        yield case, None if code else raw
        if code or library.duration(raw)[1] <= cycle:
            return
        case = (case[0], *library.sample(raw, cycle)[1], *case[4:])


def least_time(d, b, c, cap, a):
    """Rational bounds on T*(d), 2^-200 apart."""
    lo, hi = Q(0), Q(1)
    while compare_position_state_time(hi, d, b, c, cap, a) < 0:
        hi *= 2
    while hi - lo > Q(1, 2**200):
        mid = (lo + hi)/2
        lo, hi = (mid, hi) if compare_position_state_time(mid, d, b, c, cap, a) < 0 else (lo, mid)
    return lo, hi


def allowed(library, case, raw, cycle):
    """The next states of every loop that keeps the contracts of position_state and sample, whatever it computes, or a
    text that says why they are not all known or that it may arrive.

    An answer is the one for the displacement d itself, or for another e within the end tolerance of d if it takes a time t with
    t (1 + 2^-10) <= T*(d). T* is monotone in e on both sides of the direct ramp, where it jumps. So nearby answers are
    excluded on d's own side if T* is too long at d - room and just before the ramp. Past the ramp all of them
    start with the direct ramp, so their next sample is the same one until that ramp ends."""
    if raw.row != 2:
        return "another solver"
    _, p0, v0, _, pf, vf, _, v, a, _ = case
    d, b, c, a, cap, step = Q(pf) - Q(p0), Q(v0), Q(vf), Q(a), max(Q(v), abs(Q(v0))), Q(cycle)

    def compare(t, e):
        return compare_position_state_time(t, e, b, c, cap, a)

    def after(acc):
        p, v, acc = Q(p0) + step*(b + step*acc/2), b + step*acc, Q(acc)
        return (case[0], *map(model.toward_zero, (p, v, acc)), *case[4:])
    T = model.verdict(case, 0, raw)[3]
    longest = least_time(d, b, c, cap, a)[1]
    top = longest/SAVED + 4*ETA
    direct, ramp = abs(c - b)/a, (b + c)*abs(c - b)/(2*a)
    exact = compare((T + 3*ETA)/(1 - Q(1, 2**52)), d) >= 0
    following = []
    if top >= direct:  # else no motion at all is quick enough to be a nearby answer
        room = position_state_tolerances(top, cap)[1]
        if not (c > b and d < ramp):
            return "a nearby answer on another side"
        if compare(top, d - room) >= 0 or compare(top, min(d + room, ramp - Q(1, 2**1100))) >= 0:
            return "a nearby answer on the same side"
        late = direct*(1 + Q(1, 10**6)) + Q(1, 10**6)
        if ramp <= d + room and compare(late, d + room) < 0:
            return "a nearby answer far past the ramp"
        if ramp - d <= position_state_tolerances(late/(1 - Q(1, 2**51)), cap)[1]:
            if direct <= step:
                return "may arrive"
            following.append(after(a))
    if exact:
        if T <= step:
            return "may arrive"
        following.append((case[0], *library.sample(raw, cycle)[1], *case[4:]))
    else:  # the detour that the library did not take: braking first, for (T* - direct)/2
        if (longest - direct)/2 - Q(1, 10**9) <= step:
            return "a detour that turns within the cycle"
        following.append(after(-a))
    return following


def closure(library, case, cycle, most=4000):
    """All states that loops within the contracts may reach from this one, each with its followers, or why not."""
    reached, todo = {}, [case]
    while todo:
        state = todo.pop()
        if state in reached:
            continue
        code, raw, _ = library.plan(state)
        following = "refused" if code else allowed(library, state, raw, cycle)
        if isinstance(following, str):
            return f"{following} at {state[1:4]}"
        reached[state] = following
        todo += following
        if len(reached) > most:
            return "too many states"
    return reached


def rounds(library, seconds=40):
    """Loops that come back to a state: (length, start, cycle, states). They start on the last ramp, a few units in the
    last place too close to the target, at a speed from which braking and speeding up again takes whole cycles."""
    until, found = time.time() + seconds, []
    for cycle in ("0.2", "0.1", "0.02", "0.01", "0.002", "0.001"):
        for vf in ("1", "0.5"):
            for k in (1, 2, 3, 5):
                v, near = Q(cycle)*k/2, None
                if v >= Q(vf):
                    continue
                for _ in range(24):
                    near = -float((Q(vf)**2 - v*v)/2) if near is None else math.nextafter(near, 0)
                    if time.time() > until:
                        break
                    start = ("position", near, float(v), 0.0, 0.0, float(vf), 0.0, 1.0, 1.0, INF)
                    seen, states = {}, []
                    for case, raw in follow(library, start, float(cycle), 400):
                        if raw is None or case in seen:
                            break
                        seen[case] = len(states)
                        states.append((case, raw))
                    else:
                        continue
                    if raw is not None and case in seen:
                        found.append((len(states) - seen[case], start, float(cycle), states[seen[case]:]))
    return sorted(found, key=lambda x: (x[0], len(repr(x[1]))))


def cycle_mode(library, args):
    good = 0
    for length, start, cycle, states in rounds(library):
        kept = all(forced(library, case, raw) for case, raw in states)
        good += kept
        if kept or args.all:
            print(f"{length} states, {'the only answers allowed' if kept else 'with a choice'}, from {start[1:]} every {cycle} s")
        if kept and good == 1:
            for case, raw in states:
                print(f"    p {case[1]!r:24} v {case[2]!r:24} plan of {library.duration(raw)[1]!r} s")
    print(f"{good} rounds that no plan and sample within the contracts can leave")
    return 0 if good else 1


def grown(library, case, cycle):
    """The first state of the fresh loop whose plan takes over a cycle more than the rest of the last one."""
    left = last = None
    first = library.duration(library.plan(case)[1])[1]
    for state, raw in follow(library, case, cycle, int(3*first/cycle) + 100):
        if raw is None:
            return state, last, left, None
        t = library.duration(raw)[1]
        if left is not None and t > left + cycle:
            return state, last, left, t
        last, left = (state, raw), t - cycle
    return None


def shortfall(library, case, left, cycle):
    """The least shift of the target, to either side, with which the plan is no longer than the rest: (shift, side)."""
    def fits(x):
        moved = (*case[:4], float(Q(case[4]) + x), *case[5:])
        code, raw, _ = library.plan(moved)
        return not code and library.duration(raw)[1] <= left + cycle
    best = None
    for side in (1, -1):
        hi = next((x for x in (Q(10)**k for k in range(-19, 1)) if fits(side*x)), None)
        if hi is not None and (best is None or hi < best[0]):
            best = hi, side
    return best


def why_one(job):
    path, seed, moves, cycle = job
    library, rng, tally = model.Library(path), random.Random(seed), Counter()
    for _ in range(moves):
        case = model.ordinary(rng)
        kind = "jerk" if case[-1] != INF else "no jerk"
        moving = (case[5], case[6]) != (0, 0) if case[0] == "position" else case[6] != 0
        kind += f" limit, {case[0]}, to {'a moving target' if moving else 'rest'}"
        tally[kind, "moves"] += 1
        if (found := grown(library, case, cycle)) is None:
            continue
        state, (old, plan), left, t = found
        if t is None:
            tally[kind, "refused first"] += 1
            continue
        tally[kind, "grows by more than a cycle"] += 1
        ends = [n for n, (length, _, _) in enumerate(model.phases(old, plan, NAMES[plan.row])) if length > 0]
        total, into = Q(0), None
        for n, (length, _, _) in enumerate(model.phases(old, plan, NAMES[plan.row])):
            total += length
            if into is None and Q(cycle) < total:
                into = n
        tally[kind, "  in the last phase" if into == ends[-1] else "  in the last phase but one" if into in ends[-2:-1]
              else "  earlier"] += 1
        if case[0] == "position" and (gap := shortfall(library, state, left, cycle)):
            room = Q(left) * Q(case[7]) * (Q(4, 2**52) if case[-1] == INF else Q(1, 2**43))
            tally[kind, f"  target out of reach by about 1e{round(math.log10(gap[0]))} m"] += 1
            tally[kind, f"  over the tolerance {'more' if gap[0] > 10*room else 'less'} than ten times"] += 1
    return tally


def why_mode(library, args):
    total = Counter()
    with Pool(args.jobs) as pool:
        each = args.moves // args.jobs + 1
        for tally in pool.imap_unordered(why_one, [(args.library, f"{args.seed}/{k}", each, args.cycle) for k in range(args.jobs)]):
            total += tally
    for (kind, what), n in sorted(total.items()):
        print(f"{n:7}  {kind}: {what}")
    return 0


def arrives(library, case, cycle, most):
    """The end of the fresh loop, refusals followed for a cycle as in oracle/ruckig/loop.cpp."""
    code, raw, _ = library.plan(case)
    if code:
        return "refused"
    first, ahead, state = library.duration(raw)[1], 1, case
    for _ in range(int(most*first/cycle) + 100):
        if library.duration(raw)[1] <= ahead*cycle:
            return "arrives"
        state = (case[0], *library.sample(raw, ahead*cycle)[1], *case[4:])
        code, new, _ = library.plan(state)
        raw, ahead = (raw, ahead + 1) if code else (new, 1)
    return "never"


def seconds(case, raw):
    return sum((t for t, _, _ in model.phases(case, raw, NAMES[raw.row])), Q(0))


def words(raw):
    return None if raw is None else (raw.row, raw.flip, *raw.words)


def moves_on(case, old, new, step, room=0):
    """No jump: from one commanded state to the next, `step` seconds later, the velocity changes by a_max * step at most, and the
    position by the mean of the two velocities, give or take what that acceleration does in between. `room` is what a motion
    may miss its target by, which it makes up for at its end."""
    (p, v, a0), (q, w, _) = ([Q(x) for x in state] for state in (old, new))
    most = max(Q(case[8]), abs(a0) if case[9] != INF else 0) * (1 + Q(1, 10**9))
    slack = room + Q(1, 2**50)*(abs(p) + abs(q) + step*(abs(v) + abs(w))) + Q(1, 2**1000)
    model.require(abs(w - v) <= most*step + room + Q(1, 2**50)*(abs(v) + abs(w)) + Q(1, 2**1000), f"the velocity jumps from {old} to {new}")
    model.require(abs(q - p - step*(v + w)/2) <= most*step*step/4 + slack, f"the position jumps from {old} to {new}")


def end_room(case, T):
    """More than any route's stated end error, in velocity and in position: spec/library-and-online-loop.md."""
    speed = max(abs(Q(case[2])), abs(Q(case[5])), Q(case[7]) if case[0] == "position" else 0)
    return Q(1, 2**40)*(speed + Q(case[8]))*(1 + T)


def held_on(case, T, t):
    """The target, moved on from the end of a motion of T seconds to the time t, each value rounded toward zero."""
    pf, vf, af = (Q(x) for x in case[4:7])
    on = t - T
    return tuple(map(model.toward_zero, (pf + on*(vf + on*af/2), vf + on*af, af)))


def replanned(library, case, cycle, checked=True):
    """Follows a loop with motion_replan to its end: (cycles, first duration, fresh plans taken, plans that failed)."""
    code, raw, _ = library.plan(case)
    if code:
        return None
    step, first = Q(cycle), seconds(case, raw)
    held, planned_for, count, left, n, taken, failed = raw, case, 0, first, 0, 0, 0
    last, room = case[1:4], end_room(case, first)
    while True:
        count, n, left = count + 1, n + 1, left - step
        status, state, _ = library.sample(held, count*cycle)
        model.require(status == 0, "no sample")
        model.require(left <= first - n*step, "less progress than a cycle")
        if checked:
            moves_on(case, last, state, step, room)
        last = state
        if left <= 0:
            break
        now = (case[0], *state, *case[4:])
        code, out = library.replan(planned_for, held, count, cycle, now)
        if checked:
            error, fresh, _ = library.plan(now)
            better = not error and seconds(now, fresh) < left
            model.require(code == (0 if better else KEPT), f"answered {code}, a fresh plan is {'' if better else 'not '}shorter")
            model.require(words(out) == (words(fresh) if better else None), "another trajectory than motion_plan's")
            failed += bool(error)
        else:
            model.require(code in (0, KEPT) and (out is None) == (code == KEPT), f"code {code}")
        if code == 0:
            held, planned_for, count, left, taken = out, now, 0, seconds(now, out), taken + 1
    model.require(n == max(1, math.ceil(first/step)) or taken, "ended at another cycle")
    model.require(n <= max(1, math.ceil(first/step)), "ended late")
    # The motion that ended is one for its own start, by the exact model: its limits, its end and its time.
    model.verdict(planned_for, 0, held)
    # From the end on: the target, held or moved on. In velocity control there is no target position. The time that is sampled
    # is count * cycle, rounded. If that is just before the end, the next one is past it.
    T, skip = seconds(planned_for, held), case[0] == "velocity"
    for k in (count, count + 1):
        if k == count and Q(k*cycle) < T:
            continue
        model.require(Q(k*cycle) >= T, "still before the end a cycle later")
        _, state, _ = library.sample(held, k*cycle)
        wanted = held_on(case, T, Q(k*cycle))
        model.require(state[skip:] == wanted[skip:], f"ended at {state}, not at {wanted}")
    return n, first, taken, failed


def near(rng, x):
    return math.nextafter(x, rng.choice((-INF, INF)))


def bits_of(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def asks_the_same(x, y):
    """The same control, target and limits, as numbers and in the fields that are read."""
    skip = (4, 7) if x[0] == "velocity" else ()
    return x[0] == y[0] and all(x[k] == y[k] for k in range(4, 10) if k not in skip)


def may_keep(library, told, held, count, cycle, asked, state):
    """Whether the motion held may be kept, where `told` is the input held with it: `asked` asks for the same, the words go to that
    target, and the state is on the motion at the time count * cycle. From 2^53 cycles on no count is exact as a float."""
    code, there, _ = library.sample(held, count*cycle)
    aims = tuple(held.words[k] for k in (3, 4, 5)) == tuple(map(bits_of, told[4:7])) if told[0] == "position" else \
        tuple(held.words[k] for k in (4, 5)) == tuple(map(bits_of, told[5:7]))
    return asks_the_same(told, asked) and aims and count <= 2**53 and not code and there[:2] == state[:2] and \
        (told[9] == INF or there[2] == state[2])


def mistaken(library, told, held, count, cycle, asked, state, planned_for=None):
    """One call from `state` with the count, the cycle time, the limits or the motion that the caller got wrong. `told` is the input
    held with the words, and `planned_for` the one that they were planned for, if another. The rest may be kept only if it was
    asked for and the state is on the motion held. Else the answer is motion_plan's, from the state that is given, so that the
    next command follows it."""
    planned_for, now = planned_for or told, (asked[0], *state, *asked[4:])
    code, out = library.replan(told, held, count, cycle, now)
    error, fresh, _ = library.plan(now)
    on = may_keep(library, told, held, count, cycle, asked, state)
    left = seconds(planned_for, held) - count*Q(cycle)
    if on and (error or seconds(now, fresh) >= left):
        model.require(code == KEPT and out is None, "a rest that may be kept is not")
    else:
        model.require(code != KEPT, "a motion is kept that the state is not on or that was not asked for")
        model.require(code == error and words(out) == (None if error else words(fresh)), "another answer than motion_plan's")
    if not error:
        status, after, _ = library.sample(held if code == KEPT else out, (count + 1)*cycle if code == KEPT else cycle)
        model.require(status == 0, "no sample")
        # The steps of a kept motion are count * cycle and (count + 1) * cycle, rounded.
        step = Q((count + 1)*cycle) - Q(count*cycle) if code == KEPT else Q(cycle)
        moves_on(now, state, after, step, end_room(now, max(left, 0) if code == KEPT else seconds(now, fresh)))
    return code


def mistakes(library, case, cycle, rng):
    """Calls with another count, another valid cycle time, the words of another motion and other limits, after some cycles."""
    code, raw, _ = library.plan(case)
    if code:
        return
    T = seconds(case, raw)
    count = rng.randrange(1, int(T/Q(cycle)) + 2)
    state = library.sample(raw, count*cycle)[1]
    for other in (count + 1, count - 1, 2*count, rng.randrange(0, 2*count + 2), 2**53, 2**53 + 1, 2**64 - 1):
        mistaken(library, case, raw, other, cycle, case, state)
        yield "count"
    for other in (2*cycle, cycle/2, math.nextafter(cycle, INF), math.nextafter(cycle, 0), rng.uniform(1e-6, 1), 1e3, 1e-6):
        mistaken(library, case, raw, count, other, case, state)
        yield "valid cycle time"
    for k in (7, 8, 9):  # limits changed while the motion is followed, mostly lowered
        other = list(case)
        other[k] = case[k]*rng.choice((.3, .6, .9, 1.5)) if case[k] != INF else 10**rng.uniform(-1, 4)
        mistaken(library, case, raw, count, cycle, tuple(other), state)
        yield "limits, changed on the way"
    # Another motion: to another target, or to the same one from elsewhere. Held with its own input, or with that of the first
    # one, which only words that were put together by hand can be. Then its own states with the request for the first one.
    k = rng.choice((4, 5)) if case[0] == "position" else 5
    aside = list(case)
    aside[k] = rng.choice((near(rng, case[k]), -case[k], case[k]/2))
    away = (case[0], *(x/2 for x in case[1:4]), *case[4:])
    for source in (tuple(aside), away):
        code, held, _ = library.plan(source)
        if code:
            continue
        for told in (case, source):
            mistaken(library, told, held, count, cycle, case, state, source)
            yield "words of another motion"
            mistaken(library, told, held, count, cycle, case, library.sample(held, count*cycle)[1], source)
            yield "motion to another target, from its own state"


REVIEW = ("position", 0., 0., 0., 1., 0., 0., 1., 1., INF)  # 2 s; at 1 s it is at 0.5 m with 1 m/s


def review_mistakes(library):
    """The examples of the two reviews. 1000 cycles of 1 ms were commanded, and 2 ms, 1500 cycles or another motion are passed; or
    v_max is lowered from 1 to 0.6 m/s after 500 cycles, to 0.3, below the speed, or to a value that motion_plan refuses."""
    _, raw, _ = library.plan(REVIEW)
    state = library.sample(raw, 1000*.001)[1]
    model.require(state[:2] == (.5, 1.), f"the example is at {state}")
    model.require(mistaken(library, REVIEW, raw, 1000, .001, REVIEW, state) == KEPT, "the right call is not kept")
    model.require(mistaken(library, REVIEW, raw, 1000, .002, REVIEW, state) == 0, "kept with another cycle time")
    model.require(mistaken(library, REVIEW, raw, 1500, .001, REVIEW, state) == 0, "kept with another count")
    short = (*REVIEW[:4], .6, *REVIEW[5:])
    _, other, _ = library.plan(short)
    model.require(mistaken(library, short, other, 2000, .001, REVIEW, state) == 0, "kept another motion")
    model.require(mistaken(library, REVIEW, other, 2000, .001, REVIEW, state, short) == 0, "kept another motion")
    state = library.sample(raw, 500*.001)[1]
    for v_max, code in ((.6, 0), (.3, 0), (-1., 1)):
        slower = (*REVIEW[:7], v_max, *REVIEW[8:])
        model.require(mistaken(library, REVIEW, raw, 500, .001, slower, state) == code, f"v_max {v_max} is ignored")


def one_change(library, case, cycle, rng):
    """Answers of one call where one thing differs from a loop's own: the name of the change."""
    code, raw, _ = library.plan(case)
    if code:
        return None
    count = rng.randrange(1, int(seconds(case, raw)/Q(cycle)) + 2)
    now = [case[0], *library.sample(raw, count*cycle)[1], *case[4:]]
    asked, held, length, k = list(now), raw, cycle, rng.randrange(9)
    names = ("position", "velocity", "acceleration", "target position", "target velocity", "limit", "control", "words", "cycle")
    kept = False
    if k in (0, 1, 2):
        asked[1 + k] = near(rng, asked[1 + k])
        kept = k == 2 and case[9] == INF
    elif k == 3:
        asked[4] = near(rng, asked[4])
        kept = case[0] == "velocity"
    elif k == 4:
        asked[5] = near(rng, asked[5])
    elif k == 5:
        which = rng.choice((7, 8, 9))
        asked[which] = near(rng, asked[which]) if asked[which] != INF else 1e6
        kept = which == 7 and case[0] == "velocity"
    elif k == 6:
        asked[0] = "velocity" if case[0] == "position" else "position"
    elif k == 7:
        held = type(raw).from_buffer_copy(raw)
        held.words[6] = rng.choice((0, 0x7FF0000000000000, 0x7FF8000000000000, 0xBFF0000000000000))  # the jerk
    else:
        length = rng.choice((0.0, -cycle, math.nan, INF, math.nextafter(1e-6, 0), math.nextafter(1e3, INF)))
    code, out = library.replan(case, held, count, length, tuple(asked))
    error, fresh, _ = library.plan(tuple(asked))
    if k == 8:
        model.require(code == 1 and out is None, "a cycle time out of range is answered")
    elif kept and (error or seconds(tuple(asked), fresh) >= seconds(case, raw) - count*Q(cycle)):
        model.require(code == KEPT and out is None, "a change of an ignored field ends the motion")
    else:
        model.require(code == error and words(out) == (None if error else words(fresh)), "another answer than motion_plan's")
    return names[k]


def check_one(job):
    path, seed, moves, cycle = job
    library, rng, tally = model.Library(path), random.Random(seed), Counter()
    for _ in range(moves):
        case = model.ordinary(rng)
        try:
            if found := replanned(library, case, cycle):
                tally["loops"] += 1
                tally["cycles"] += found[0]
                tally["fresh plans taken"] += found[2]
                tally["cycles where motion_plan refuses"] += found[3]
            for _ in range(20):
                if name := one_change(library, model.ordinary(rng), 10**rng.uniform(-3, -1), rng):
                    tally[f"changed {name}"] += 1
            for _ in range(5):
                for name in mistakes(library, model.ordinary(rng), 10**rng.uniform(-3, -1), rng):
                    tally[f"wrong {name}"] += 1
        except ValueError as error:
            tally[f"FAIL {error}: {case}"] += 1
    return tally


def check_mode(library, args):
    review_mistakes(library)
    total = Counter()
    with Pool(args.jobs) as pool:
        each = args.moves // args.jobs + 1
        for tally in pool.imap_unordered(check_one, [(args.library, f"{args.seed}/{k}", each, args.cycle) for k in range(args.jobs)]):
            total += tally
    for what, n in sorted(total.items()):
        print(f"{n:9}  {what}")
    fails = sum(n for what, n in total.items() if what.startswith("FAIL"))
    print(f"replan seed {args.seed}: {fails} failures")
    return 1 if fails or not total["loops"] else 0


def changed(library, case, cycle, rng, every):
    """A loop whose cycle time changes: once, after a random cycle, or in every cycle, as a measured one does (by about 1e-3 of
    itself). (how it ends, new motions that take over a cycle longer than the rest they replace, the worst of those: how many
    times the rest, all time used over the first duration)."""
    code, held, _ = library.plan(case)
    if code or not (first := library.duration(held)[1]):
        return None
    at, used, most = rng.randrange(1, int(first/cycle) + 2), 0., 5*first + 100*cycle
    planned_for, count, period, detours, worst, n = case, 0, cycle, 0, 1., 0
    while used < most:
        n, count, used = n + 1, count + 1, used + period
        state = (case[0], *library.sample(held, count*period)[1], *case[4:])
        left = library.duration(held)[1] - count*period
        if left <= 0:
            return "arrives", detours, worst, used/first
        if every:
            period = cycle*(1 + rng.gauss(0, 1e-3))
        elif n == at:
            period = cycle*rng.choice((.5, .9, .999, 1.001, 1.1, 2))
        code, out = library.replan(planned_for, held, count, period, state)
        if code == 0:
            fresh = library.duration(out)[1]
            if fresh > left + period:
                detours, worst = detours + 1, max(worst, fresh/left)
            planned_for, held, count = state, out, 0
        elif code != KEPT:
            return "refused", detours, worst, used/first
    return "never", detours, worst, used/first


def change_one(job):
    path, seed, moves, cycle = job
    library, rng, rows = model.Library(path), random.Random(seed), []
    for _ in range(moves):
        case = model.ordinary(rng)
        moving = (case[5], case[6]) != (0, 0) if case[0] == "position" else case[6] != 0
        for how in ("once", "in every cycle"):
            if found := changed(library, case, cycle, rng, how != "once"):
                rows.append(((case[0], "a moving target" if moving else "rest", how), found))
    return rows


def change_mode(library, args):
    groups = {}
    with Pool(args.jobs) as pool:
        each = args.moves // args.jobs + 1
        for rows in pool.imap_unordered(change_one, [(args.library, f"{args.seed}/{k}", each, args.cycle) for k in range(args.jobs)]):
            for key, found in rows:
                groups.setdefault(key, []).append(found)
    for (control, end, how), found in sorted(groups.items()):
        print(f"{control}, to {end}, the cycle time changes {how}: {len(found)} moves, {sum(x[0] == 'arrives' for x in found)} arrive, "
              f"{sum(x[0] == 'refused' for x in found)} refused, "
              f"{sum(x[1] > 0 for x in found)} with a detour, the worst {max(x[2] for x in found):.3g} times the rest, "
              f"the longest move {max(x[3] for x in found):.3g} times its first duration")
    return 0


def arrive_one(job):
    path, seed, moves, cycle = job
    library, rng = model.Library(path), random.Random(seed)
    cases = [model.ordinary(rng) for _ in range(moves)]
    rows = []
    for case in cases:
        kept = replanned(library, case, cycle, checked=False) if hasattr(library.lib, "motion_replan") else None
        rows.append((case, arrives(library, case, cycle, 5), "arrives" if kept else "refused"))
    return rows


def arrive_mode(library, args):
    rows = []
    with Pool(args.jobs) as pool:
        each = args.moves // args.jobs + 1
        for some in pool.imap_unordered(arrive_one, [(args.library, f"{args.seed}/{k}", each, args.cycle) for k in range(args.jobs)]):
            rows += some
    ends = {"fresh": [end for _, end, _ in rows], "motion_replan": [end for _, _, end in rows]}
    if args.ruckig:
        lines = "".join(f"{c[0]} {' '.join(map(repr, c[1:]))}\n" for c, _, _ in rows)
        for how in ("calculate", "update"):
            out = subprocess.run([args.ruckig, how, repr(args.cycle), "5"], input=lines, capture_output=True, text=True, check=True)
            ends[f"Ruckig {how}"] = [line.split()[0] for line in out.stdout.splitlines()]
    tally = Counter()
    for i, (case, _, _) in enumerate(rows):
        moving = (case[5], case[6]) != (0, 0) if case[0] == "position" else case[6] != 0
        for how, end in ends.items():
            tally[f"{case[0]}, to {'a moving target' if moving else 'rest'}", how, end[i]] += 1
    for key, n in sorted(tally.items()):
        print(f"{n:7}  {' | '.join(key)}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("cycle", "why", "arrive", "change", "check"))
    parser.add_argument("library")
    parser.add_argument("--moves", type=int, default=200)
    parser.add_argument("--cycle", type=float, default=1e-3)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--ruckig")
    parser.add_argument("--all", action="store_true", help="cycle: rounds with a choice too")
    args = parser.parse_args()
    mode = {"cycle": cycle_mode, "why": why_mode, "arrive": arrive_mode, "change": change_mode, "check": check_mode}[args.mode]
    sys.exit(mode(model.Library(args.library), args))


if __name__ == "__main__":
    main()
