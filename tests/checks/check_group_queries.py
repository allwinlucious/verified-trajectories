"""An exact checker for the questions about a joint among several, and about a speed (spec/motion.md,
chapter 8).

    python tests/checks/check_group_queries.py [N [SEED [QUERIES_CLI]]]

It plans N calls of `plan_joints`, N / 3 more with infinite limits, N / 3 with a joint whose speed jumps or that a zero limit lets only
go on and N / 3 whose motions take no time, 2 N single joints and N more under infinite, zero and raised limits, through the shared library MOTION_LIBRARY, asks every motion for its extrema, its phases, its jerk
at some times and first times, and decides each answer exactly.
Each motion has to be the one that was asked for: its start, its target and its limits. 3 N motions of forged words, and fixed ones at the edges of
binary64, are asked for their extrema and a first time. The text program QUERIES_CLI has to print the same
answers for these and for the single joints. A motion with a way back into
the limits has to refuse all of these but the jerk (spec/motion.md, chapter 8). The motion of a joint in a group is spelled here from the words of the plan, by
rattle/shared_motion/specs/Lib.antt: the two rows as check_fixed_duration_general.py has them, cut at the switch times of both. That this is the
motion that is sampled is checked at some times too. What is decided about the cubics is in check_queries.py.
"""
import math
import random
import subprocess
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

import check_queries as one
import common
from check_fixed_duration_general import phases as row_phases
from check_joint_modes import FIXED, Unseen, calls, grouped, line_back
from check_outside import ROOM
from common import T_HI, require

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import motion  # noqa: E402

FIELDS = ("t j p0 v0 a0 pf vf af weight l0 l1 l2 l3 l4 h0 h1 h2 h3 h4 rp rv ra rvf raf num den").split()


def shared_words(raw):
    """The words of `motion_move.group` as numbers; the row numbers l0 and h0 of kind 0 as integers."""
    first, *words = raw.words[14:]
    x = dict(zip(FIELDS, words), kind=first & 0xFFFFFFFF, down=first >> 32)
    integers = ("kind", "down") + (("l0", "h0") if x["kind"] == 0 else ())
    return {name: w if name in integers else Q(one.number(w)) for name, w in x.items()}


def blended_row(x, s, n, words):
    """[(jerk, length)] of a row that is numbered as in rattle/shared_motion/specs/Lib.antt (`row`)."""
    return row_phases((0, 0, x["ra"], 0, x["raf"], 0, 0, x["j"]), x["t"], (s, n, *words))


def level(x, start, end):
    """[(rate, length)] from `start` to a level, along it, and to `end`."""
    s = -1 if x["down"] else 1
    top = start + s * x["l0"]
    up, back = x["l0"] / x["j"], abs(top - end) / x["j"]
    return [(s * x["j"], up), (0, x["t"] - up - back), (x["j"] if end > top else -x["j"], back)]


def cut(low, high, weight):
    """The mix of two lists of rates, on the pieces between the switch times of both."""
    low, high, out = list(low), list(high), []
    while low and high:
        (a, l), (b, h) = low[0], high[0]
        step = min(l, h)
        out.append(((1 - weight) * a + weight * b, step))
        low[0], high[0] = (a, l - step), (b, h - step)
        low, high = low[l == step:], high[h == step:]
    require(all(length == 0 for _, length in low + high), "the rows do not last equally long")
    return out


def shared_legs(x):
    """The legs (start, end, cubic) of the joint, as check_queries.legs gives them for one joint."""
    if x["kind"] == 0:
        low = blended_row(x, -1, x["l0"], [x[f"l{i}"] for i in range(1, 5)])
        high = blended_row(x, 1, x["h0"], [x[f"h{i}"] for i in range(1, 5)])
        rates = [(None, rate, length) for rate, length in cut(low, high, x["weight"])]
        require(all(length >= 0 for _, length in low + high), "a phase of negative length")
    elif x["kind"] == 1:
        rates = [(None, rate, length) for rate, length in level(x, x["ra"], x["raf"])]
    elif x["kind"] == 2 and x["t"] * x["j"] <= x["l0"]:  # one acceleration to the end: the level is never reached
        rates = [(Q(-1 if x["down"] else 1) * x["j"], 0, x["t"])]
    elif x["kind"] == 2:
        rates = [(Q(rate), 0, length) for rate, length in level(x, x["rv"], x["rvf"])]
    elif x["kind"] == 3:
        rates = [((-1 if x["down"] else 1) * x["l0"], 0, x["t"])]
    else:  # the speed jumps: that of the motion, whatever the one before it was
        rates = [(Q(0), 0, x["t"])]
        x = {**x, "rv": (-1 if x["down"] else 1) * x["l0"]}
    scale = x["num"] / x["den"]
    p, v, a = x["p0"], scale * x["rv"], scale * x["ra"]
    if x["t"] == 0:  # only the instant 0, with the speed that `sample` gives there and not that of the reference
        v = x["vf"] if x["kind"] == 4 else x["v0"]
    legs, start = [], Q(0)
    for sets, rate, u in rates:
        require(u >= 0, "a phase of negative length")
        a, k = a if sets is None else scale * sets, scale * rate
        legs.append((start, start + u, (p, v, a / 2, k / 6)))
        p, v, a = p + v * u + a * u * u / 2 + k * u**3 / 6, v + a * u + k * u * u / 2, a + k * u
        start += u
    require(start == x["t"], "the phases do not take the duration")
    return legs


def lead_legs(move):
    """The legs of the way back into the limits, or none (spec/motion.md, chapter 4): a ramp at the rate and a hold, or with `lead` 2 a hold at the rate."""
    if not move.lead:
        return []
    p, v, a, rate, ramp, hold = (Q(one.number(word)) for word in move.way)
    s = -1 if move.down else 1
    if move.lead == 2:
        return [(Q(0), hold, (p, v, s * rate / 2, Q(0)))]
    k = s * rate
    after = p + v * ramp + a * ramp**2 / 2 + k * ramp**3 / 6, v + a * ramp + k * ramp**2 / 2, (a + k * ramp) / 2, Q(0)
    return [(Q(0), ramp, (p, v, a / 2, k / 6)), (ramp, ramp + hold, after)]


def with_way_back(move, main):
    """The legs of a whole motion: those of the way back, if there is one, and then the main part."""
    back = lead_legs(move)
    seam = back[-1][1] if back else Q(0)
    return back + [(start + seam, end + seam, cubic) for start, end, cubic in main]


def outside(given):
    """Whether the start is outside its limits, by the exact rule of spec/motion.md, chapter 4. An infinite limit asks nothing, and
    with a limit of zero that is read there is no way back: velocity control does not read `v_max`."""
    control, _, v, a, *_, v_max, a_max, j = given
    if 0 in ((a_max, j) if control == "velocity" else (v_max, a_max, j)):
        return False
    over = lambda x, limit: limit < math.inf and abs(Q(x)) > Q(limit) * Q(ROOM)
    if control == "velocity":
        return j < math.inf and over(a, a_max)
    return over(v, v_max) or j < math.inf and (over(a, a_max) or over(Q(v) + Q(a) * abs(Q(a)) / (2 * Q(j)), v_max))


def check_way_back(rng, trajectory, given, tally):
    """A motion with a way back: its start is outside the limits, the jerk counts the way back, and the other questions are
    refused (spec/motion.md, chapter 8). The way back itself is checked by tests/checks/check_outside.py."""
    raw = trajectory._raw
    legs = with_way_back(raw, legs_of(trajectory))
    if not isinstance(trajectory, motion.GroupTrajectory):
        landed = tuple(map(one.number, raw.words[:3]))
        require(not outside((given[0], *landed, *given[4:])), "the way back ends outside the limits")
        check_own((given[0], *landed, *given[4:]), raw)
    middle = trajectory.sample(trajectory.duration / 2)
    for name, ask in (("extrema", trajectory.extrema), ("phases", trajectory.phases),
                      ("position", lambda: trajectory.first_time_at(middle.p)), ("position", lambda: trajectory.first_time_at(given[4], trajectory.recovery)),
                      ("speed", lambda: trajectory.first_time_at_speed(middle.v)), ("speed", lambda: trajectory.first_time_at_speed(given[5], trajectory.recovery))):
        try:
            answer = ask()
        except motion.InvalidInput:
            tally["a way back", f"{name}: refused"] += 1
        else:
            require(False, f"answered {answer} to a question about a motion with a way back ({name})")
    tally["a way back", "jerk"] += check_jerk(rng, trajectory, legs)


def speeds_of(legs):
    return [(start, end, (c[1], 2 * c[2], 3 * c[3], Q(0))) for start, end, c in legs]


def toward_zero(x):
    return one.number(one.floor((x, Q(0), Q(0)))) if x >= 0 else -toward_zero(-x)


def check_samples(rng, trajectory, legs):
    """The legs are at the position and have the speed that `sample` rounds."""
    end = legs[-1][1]
    if end == 0:
        require(Q(trajectory.sample(0.0).v) == legs[0][2][1], "not the speed that is sampled at 0")
    for part in (rng.random(), rng.random()):
        t = float(end) * part
        if not 0 < t < end:
            continue
        start, _, c = next(leg for leg in legs if t <= leg[1])
        state, u = trajectory.sample(t), Q(t) - start
        exact = one.at(c, u), c[1] + u * (2 * c[2] + 3 * u * c[3])
        require((state.p, state.v) == tuple(map(toward_zero, exact)), f"not the motion that is sampled at {t!r}")


def legs_of(trajectory):
    """The legs of a motion of either kind."""
    raw = trajectory._raw
    if isinstance(trajectory, motion.GroupTrajectory):
        return shared_legs(shared_words(raw))
    return one.legs(dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words))))


def jerk_at(legs, t):
    """The jerk from the exact time t on, rounded toward zero: at a switch that of the leg that begins, and 0 from the end on."""
    return next((toward_zero(6 * c[3]) for start, end, c in legs if start <= t < end), 0.0)


def check_jerk(rng, trajectory, legs):
    """The jerk at the ends, between, and next to the switches. How many times it asked."""
    end = float(legs[-1][1])
    near = [float(start) for start, stop, _ in legs if start < stop] + [end]
    near += [math.nextafter(t, math.inf) for t in near] + [math.nextafter(t, 0) for t in near]
    times = {0.0, 1e300, *near, *(end * rng.random() for _ in range(3))}
    for t in times:
        found, wanted = trajectory.jerk(t), jerk_at(legs, Q(t))
        require(one.word(found) == one.word(wanted), f"the jerk {found} at {t!r}, not {wanted}")
    return len(times)


def asked(call):
    """The answer of the library as check_queries.check_time takes it."""
    try:
        t = call()
    except motion.InvalidInput:
        return (one.ERROR,)
    return (one.NEVER,) if t is None else ("at", one.word(t))


def owes(given, tr, legs):
    """Whether "never" is wrong for the target of this planned motion, asked about from 0 on: always from rest to rest, and between
    moving states unless the least time jumps there, where `plan` may answer with a motion to a place beside it."""
    if one.resting(tr) or one.near(tr, legs) or 0 in given[7:]:  # with a zero limit there is one motion at most, and no jump
        return True
    given = one.widened(given, tr)
    return one.direct_end(finite_limits(given), tr["row"]) is None and not one.lands(finite_limits(given), tr["row"], legs)


def beside(given, tr, legs):
    """Whether the phases end where the direct motion does, next to a jump of the least time."""
    given = finite_limits(one.widened(given, tr))
    e = one.direct_end(given, tr["row"], tr, legs)
    return e is not None and one.arrived(given, tr, legs, e)


def answers(trajectory, position, after):
    """The words of the extrema, or None, and the first time at a position, as the library gives them."""
    try:
        found = tuple(map(one.word, trajectory.extrema()))
    except motion.InvalidInput:
        found = None
    return found, asked(lambda: trajectory.first_time_at(position, after))


def printed(trajectory, position, after):
    """What queries_cli has to print of the motion after the name of its row."""
    if trajectory is None:
        return "unplanned"
    raw, (found, answer) = trajectory._raw, answers(trajectory, position, after)
    return " ".join(map(str, (raw.row, raw.flip, *raw.words, *(("ok", *found) if found else ("error",)), *answer)))


def check_program(program, asked_rows):
    """The text program prints the answers of the library: [(row without its name, what it has to print)]. How many differ, as failures."""
    text = "".join(f"q{n} {row}\n" for n, (row, _) in enumerate(asked_rows))
    lines = subprocess.run([program], input=text, text=True, capture_output=True, check=True).stdout.splitlines()
    require(len(lines) == len(asked_rows) > 0, f"{program}: {len(lines)} answers to {len(asked_rows)} rows")
    return [f"{program}: {line!r} to {row!r}, and the library {wanted!r}"
            for n, (line, (row, wanted)) in enumerate(zip(lines, asked_rows)) if line != f"q{n} {wanted}"]


def of_words(tr):
    return motion.Trajectory(motion._Trajectory(tr["row"], tr["flip"], tuple(tr[name] for name in one.NAMES[2:])))


def check_words(tr, position, after):
    """What the library answers for any words, also for those that are no motion or no question."""
    legs, (found, answer) = one.legs(tr), answers(of_words(tr), position, after)
    if legs is None:
        require(found is None and answer == (one.ERROR,), "answered for words that are not a motion")
        return "no motion"
    wanted = one.extremes(legs)
    require(found == (None if None in wanted else wanted), f"extrema {found}, not {wanted}")
    if not math.isfinite(position) or not 0 <= after < math.inf:
        require(answer == (one.ERROR,), "answered a position or a time that is not a number")
        return "no question"
    there = lambda: tr["row"] in (2, 3, 4, 5) and position == one.number(tr["pf"]) and one.near(tr, legs)
    return one.check_time(legs, Q(position), Q(after), answer, there)


def check_at_once(trajectory, given):
    """A joint of a group with a motion that takes no time answers as it does alone."""
    alone = motion.plan(given[1:4], given[4:7], *given[7:], control=given[0])
    require(alone.duration == 0, "alone it takes time")
    v, w = given[2], given[5]
    answers = lambda one_motion: (
        one_motion.extrema(), one_motion.phases(), one_motion.jerk(0.0), one_motion.sample(0.0).v,
        [one_motion.first_time_at(q, after) for q in (given[1], given[4], given[1] + 1.0) for after in (0.0, 1.0)],
        [one_motion.first_time_at_speed(q, after) for q in (0.0, v, w, (v + w) / 2, -w, w + 1.0) for after in (0.0, 1.0)])
    found, wanted = answers(trajectory), answers(alone)
    require(found == wanted, f"{found} in a group, {wanted} alone")


def get_back(joints):
    """The joints that get back along a line, also those that are within their own limits: spec/motion.md, chapter 4."""
    group = [i for i, joint in enumerate(joints) if grouped(joint)]
    aligned = line_back([joints[i] for i in group])
    return {group[i] for i in aligned} if isinstance(aligned, dict) else set()


def check_request(given, words, legs, arrives, line=False, spare=0):
    """The planned motion is the one that was asked for: its words have the start and the target of the input, and its phases begin
    there, end at the target in time and keep the limits. `arrives` says whether they end at the target position. On a line the
    speed at the start may be off by what the acceleration does in 10⁻¹² s, and the acceleration by what the jerk limit does
    (spec/motion.md, "moving on one line"). `spare`: what the speed at the end may be off besides a share of what the motion changes."""
    control, p0, v0, a0, pf, vf, af, v, a, j = given
    thrown = a == j == math.inf  # the speed jumps at the start and at the end
    wanted = {"p0": p0, "vf": vf, "af": af} | ({} if thrown else {"v0": v0}) | ({"a0": a0} if j < math.inf else {}) | (
        {"pf": pf} if control == "position" else {})
    for name, x in wanted.items():
        require(words[name] == x, f"{name} is {float(words[name])!r}, not {x!r}")
    taken = [leg for leg in legs if leg[0] < leg[1]]
    if not taken:
        return require(control == "velocity" or p0 == pf, "no motion to a target elsewhere")
    first, close = taken[0][2], Q(1, 2**40)
    end, _, speed, push = one.ending(taken)
    turned = sum(abs(2 * c[2] * u) + abs(3 * c[3] * u * u) for start, stop, c in taken for u in [stop - start])
    bent = sum(abs(6 * c[3]) * (stop - start) for start, stop, c in taken)
    pace, pushes = one.peak(taken), [abs(2 * c[2] + 6 * c[3] * u) for start, stop, c in taken for u in (0, stop - start)]
    near = lambda found, x, rate: abs(found - Q(x)) <= (Q(1, 10**12) * (abs(Q(x)) + abs(Q(rate))) if line else 0)
    require(first[0] == Q(p0) and (thrown or near(first[1], v0, a0 if j < math.inf else 0)), "the phases do not begin at the start")
    require(j == math.inf or near(2 * first[2], a0, j), "the phases do not begin with the acceleration of the start")
    require(end <= Q(T_HI) * (1 + close), f"a motion of {float(end)!r} s")
    require(control == "velocity" or arrives(), "the phases do not end at the target position")
    require(thrown or abs(speed - Q(vf)) <= close * min(turned, pace) + spare, "the phases do not end at the target velocity")
    if j < math.inf:
        require(abs(push - Q(af)) <= close * min(bent, max(pushes)), "the phases do not end at the target acceleration")
    for name, reached, limit in (("speed", pace, v if control == "position" else math.inf), ("acceleration", max(pushes), a),
                                 ("jerk", max(abs(6 * c[3]) for _, _, c in taken), j)):
        require(limit == math.inf or reached <= Q(limit) * (1 + close), f"the {name} {float(reached)!r} is above its limit")


def finite_limits(given):
    """The input with the numbers that stand in for an infinite limit of the speed or the acceleration."""
    return *given[:7], *(min(x, 999999999.0) for x in given[7:9]), given[9]


def check_own(given, raw, off=False):
    """The words and the legs of a motion of one joint, which has to be the one that was asked for."""
    tr = dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words)))
    legs = one.legs(tr)
    require(legs is not None, "a planned motion is not one")
    wide = one.widened((given[0], *given[1:4], *given[1:4], 0, 0, 0) if off else given, tr)  # a joint that is off stays as it is
    check_request(wide, {name: Q(one.number(tr[name])) for name in one.NAMES[2:]}, legs,
                  lambda: one.near(tr, legs) or beside(given, tr, legs) or one.lands(finite_limits(given), tr["row"], legs),
                  spare=one.of_the_ends(finite_limits(wide) if wide[0] == "position" else wide, tr["row"], one.ending(legs)[0]))
    return tr, legs


def check_routed(given, raw):
    """`plan` answers this input, and with the words that its solver has to give. After a way back the input is that of the main part."""
    if raw.lead:
        given = (given[0], *map(one.number, raw.words[:3]), *given[4:])
        control, _, v0, a0, *_, v, a, _ = given
        require((control == "velocity" or abs(v0) <= v) and abs(a0) <= a, "the way back ends outside the limits")
    tr = dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words)))
    one.check_planned(given, tr, one.legs(tr))


def ordinary(given):
    """Whether no limit is zero, and none but that of the jerk infinite: one.solver knows what `plan` does with these."""
    return 0 not in given[7:] and math.inf not in given[7:9]


def planned(given):
    """The motion of the library for one joint, or None if it refuses one that the specs of the solvers refuse."""
    try:
        trajectory = motion.plan(given[1:4], given[4:7], *given[7:], control=given[0])
        if ordinary(given):
            check_routed(given, trajectory._raw)
        return trajectory
    except motion.Error:
        require(not ordinary(given) or one.solver(given)[1] is not None and not one.strays(given), "refused an input that can be planned")
        return None


def lifted(limit):
    """A limit after the largest raise, 1024 binary64 numbers further and below 1e9. An infinite or a zero one stays."""
    return one.number(min(one.word(limit) + 1024, one.word(1e9) - 1)) if 1e-6 <= limit < 1e9 else limit


def able(joint):
    """Whether the joint takes part in a raise: its speeds stay clear of 1e9, and the largest raise has room for its start."""
    (_, u, b), placed = map(Q, joint.current), joint.control == "position"
    v, a, j = map(lifted, (joint.v_max, joint.a_max, joint.j_max))
    if placed and 999999999 < joint.v_max < math.inf or j < math.inf and a < math.inf and abs(b) > a:
        return False
    left = u + b * abs(b) / (2 * Q(j)) if 0 < j < math.inf else u
    return not placed or v == math.inf or max(abs(u), abs(left)) <= v


def jerk_limit(joints, i):
    """What the jerk of joint i may reach: its limit, raised only if it has room and some joint of the group starts and some target is in motion.
    A joint outside the group is planned by itself."""
    group = [joint for joint in joints if grouped(joint)] if grouped(joints[i]) else [joints[i]]
    starts = [joint.current[1] or joint.j_max != math.inf and joint.current[2] for joint in group]  # without a jerk limit a0 does not count
    moves = any(starts) and any(any(joint.target[1:]) for joint in group)
    return lifted(joints[i].j_max) if moves and able(joints[i]) else joints[i].j_max


def check_jerk_limit(trajectory, joints, i, tally):
    """The jerk of a motion without a way back keeps the limit that was asked for, exactly."""
    if trajectory._raw.lead or joints[i].mode == "off" or joints[i].j_max == math.inf:
        return
    most = max((abs(6 * c[3]) for start, end, c in legs_of(trajectory) if start < end), default=0)
    require(most <= Q(jerk_limit(joints, i)), f"the jerk {float(most)} past its limit")
    tally["the jerk limit", "kept" if most <= joints[i].j_max else "raised"] += 1


def limit_on_line(plan, joints, i):
    """The speed limit that the errors of joint i count by: its own, but on a line, where it has none, that of the line times its ratio."""
    own = joints[i].v_max
    if own < math.inf or joints[i].mode != "line" or not isinstance(plan[i], motion.GroupTrajectory) or plan[i]._raw.lead:
        return own
    ratio = lambda k: Q(shared_words(plan[k]._raw)["num"]) / Q(shared_words(plan[k]._raw)["den"])
    on_line = [(joint, ratio(k)) for k, joint in enumerate(joints) if joint.mode == "line" and ratio(k)]
    # A joint that goes against the line has its lower limit along it.
    ways = [(joint.v_max, -joint.v_min if joint.v_min else joint.v_max, q) for joint, q in on_line]
    tops = [min((Q(x) / abs(q) for up, low, q in ways for x in [up if (q > 0) == along else low] if x < math.inf), default=None) for along in (True, False)]
    return own if None in tops else abs(ratio(i)) * max(tops)


def check_motion(rng, trajectory, given, tally, off=False, along=False, top=None):
    raw = trajectory._raw
    require(bool(raw.lead) == (along or outside(given) and not off), "a way back from a start within the limits" if raw.lead else "no way back from a start outside the limits")
    if raw.lead:
        return check_way_back(rng, trajectory, given, tally)
    if isinstance(trajectory, motion.GroupTrajectory):
        x = shared_words(raw)
        legs, name = shared_legs(x), f"kind {x['kind']}" + (", scaled" if x["num"] != x["den"] else "")
        if x["kind"] == 2 and x["t"] * x["j"] <= x["l0"]:
            name = "one acceleration"
        target, final, before = (x["pf"] if x["kind"] in (0, 2, 4) else None), x["vf"], x["v0"]
        held, owed = lambda: True, True
        speed, place = common.may_miss(*given[1:7], given[7] if top is None else top, *given[8:], x["t"]) if given[0] == "position" and given[9] < math.inf else (0, 0)
        check_request(given, x, legs, lambda: abs(one.ending(legs)[1] - x["pf"]) <= max(place, Q(1, 2**40) * one.peak(legs) * x["t"]),
                      x["num"] != x["den"], spare=speed)
        check_samples(rng, trajectory, legs)
        if x["t"] == 0:
            check_at_once(trajectory, given)
            tally["no duration", "jumps" if before != final else "motions"] += 1
    else:
        tr, legs = check_own(given, raw, off)
        name = f"own, row {tr['row']}"
        position = tr["row"] in (2, 3, 4, 5)
        target, final = (Q(one.number(tr["pf"])) if position else None), Q(one.number(tr["vf"]))
        before = Q(given[2])
        held = lambda: one.near(tr, legs)
        owed = position and owes(given, tr, legs)
    end, found = legs[-1][1], trajectory.extrema()
    wanted = one.extremes(legs)
    require(tuple(map(one.word, found)) == wanted, f"extrema {found}, not {tuple(map(one.number, wanted))}")
    tally[name, "extrema"] += 1
    phases = trajectory.phases()
    check_phases(phases, legs)
    tally[name, "phases"] += len(phases)
    tally[name, "jerk"] += check_jerk(rng, trajectory, legs)

    paces = speeds_of(legs)
    somewhere = lambda curve: float(rng.choice([one.at(c, (to - at) * Q(rng.random())) for at, to, c in curve]))
    span = one.extremes(paces)
    places = [found.least, found.greatest, one.number(raw_start(legs)), somewhere(legs), found.greatest + 1.0]
    rates = [0.0, float(final), one.number(span[0]), one.number(span[2]), somewhere(paces), one.number(span[2]) + 1.0]
    first = legs[0][2][1]
    if before != first:  # the speed jumps at the start: neither the speed before it nor one between is a speed of the motion
        rates += [float(before), float((before + first) / 2)]
        tally["a speed jump", "motions"] += 1
    questions = [("position", q, legs, trajectory.first_time_at, lambda q: q == target and held()) for q in places]
    questions += [("position", float(target), legs, trajectory.first_time_at, lambda q: held())] if target is not None else []
    questions += [("speed", q, paces, trajectory.first_time_at_speed, lambda q: q == final) for q in rates]
    for what, q, curve, call, there in questions:
        for after in {0.0, rng.choice((float(end) * rng.random(), float(end), math.nextafter(float(end), math.inf), 1e300))}:
            answer = asked(lambda: call(q, after))
            kind = one.check_time(curve, Q(q), Q(after), answer, lambda: there(Q(q)))
            require(kind != one.NEVER or after > 0 or not owed or what == "speed" or q != target, "never at the target of a planned motion")
            tally[name, f"{what}: {kind}"] += 1


def check_phases(found, legs):
    """The phases are those of the legs that take time, and each number is the exact one rounded toward zero."""
    wanted = [tuple(map(toward_zero, (start, end - start, 6 * c[3], c[0], c[1], 2 * c[2]))) for start, end, c in legs if start < end]
    require([tuple(phase) for phase in found] == wanted, f"phases {found}, not {wanted}")


def raw_start(legs):
    return one.down((legs[0][2][0], Q(0), Q(0)))


def single(rng):
    """One joint that moves, of any row: `calls` has those without a jerk limit, or from no acceleration to none, only at rest."""
    size = 10 ** rng.uniform(-3, 3)
    v, a, j = (size * 10 ** rng.uniform(-1, 1) for _ in range(3))
    j = rng.choice((j, math.inf))
    speed = lambda: rng.choice((0.0, rng.uniform(-v, v)))
    push = lambda: rng.choice((0.0, 0.0, rng.uniform(-a, a) / 4)) if j < math.inf else 0.0
    current, target = ((rng.uniform(-size, size), speed(), push()) for _ in range(2))
    return rng.choice(("position", "velocity")), *current, *target, v, a, j


def raised(given):
    """Whether `plan` raises a limit of this input."""
    try:
        raw = motion.plan(given[1:4], given[4:7], *given[7:], control=given[0])._raw
    except motion.Error:
        return False
    return one.widened(given, dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words)))) != given


def open_single(rng):
    """One joint with an infinite or a zero limit, or one whose limits `plan` raises by a hair."""
    control, *current, _, vf, af, v, a, j = single(rng)
    p, u, b = current
    way = rng.choice((-1, 1))
    style = rng.choice(("infinite", "infinite", "jump", "steady speed", "steady acceleration", "stand", "raise", "raise"))
    if style == "infinite":
        v, a = rng.choice(((math.inf, a), (math.inf, a), (v, math.inf), (math.inf, math.inf))) if j < math.inf else (math.inf, a)
        if rng.random() < 0.2:
            u, vf, b, af = 0.0, 0.0, 0.0, 0.0
    elif style == "jump":  # neither an acceleration nor a jerk limit
        return "position", p, u, 0.0, rng.uniform(-10, 10) * abs(p), min(max(vf, -v), v), 0.0, v, math.inf, math.inf
    elif style == "steady speed":  # goes on as it is; the time is rounded
        u = vf = way * v / 3
        b, af, a, j = 0.0, 0.0, *rng.choice(((0.0, math.inf), (0.0, j), (a, 0.0)))
        return "position", p, u, b, p + way * v * rng.uniform(0.01, 100), vf, af, v, a, j
    elif style == "steady acceleration":  # w² = u² + 2 b d, in small binary fractions
        u, b, t = rng.randrange(-64, 65) / 8, way * rng.randrange(1, 65) / 8, rng.choice((rng.randrange(1, 257) / 16, rng.randrange(1, 65) * 0.75))
        w = u + b * t
        if rng.random() < 0.3:
            return "velocity", p, u, b, 0.0, way * 100.0 / 3 + u, b, v, 100.0, 0.0
        return "position", 0.0, u, b, u * t + b * t * t / 2, w, b, math.inf, 100.0, 0.0
    elif style == "stand":
        return "position", p, 0.0, 0.0, p, 0.0, 0.0, *rng.choice(((0.0, a, j), (v, 0.0, j), (0.0, 0.0, 0.0)))
    else:  # on the way of another motion: the state that `sample` rounds can miss a limit, which costs a detour unless `plan` raises it
        while True:
            given = single(rng)
            if given[0] == "position" and given[5] and (given[2] or given[3]):
                try:
                    first = motion.plan(given[1:4], given[4:7], *given[7:])
                except motion.Error:
                    continue
                state = first.sample(first.duration * rng.random())
                given = "position", state.p, state.v, state.a, *given[4:]
                if raised(given) or rng.random() < 0.01:  # few of them are
                    return given
    return control, p, u, b, rng.uniform(-10, 10) * abs(p), vf, af, v, a, j


def opened(rng, joints):
    """The same joints, some of them without a limit on the speed or the acceleration."""
    return [joint._replace(**rng.choice(({}, {"v_max": math.inf}, {"a_max": math.inf}))) if joint.j_max < math.inf else joint for joint in joints]


def special(rng):
    """A group with a joint whose speed jumps, or with one that a zero limit lets only go on, which sets the duration of all."""
    way, size = rng.choice((-1, 1)), 10 ** rng.uniform(-2, 2)
    others = [motion.Joint((rng.uniform(-1, 1), 0, 0), (rng.uniform(-1, 1), 0, 0), 1e3, 1e4, rng.choice((1e6, math.inf))) for _ in range(rng.randint(1, 3))]
    u, t = rng.randrange(-16, 17) / 8, rng.randrange(8, 65) / 8
    b = way * rng.randrange(1, 17) / 8
    style = rng.choice(("jump", "jump", "speed", "acceleration", "acceleration", "velocity"))
    if style == "jump":
        v = size * rng.uniform(0.1, 1)
        ends = [(size * rng.uniform(-3, 3), rng.choice((0.0, rng.uniform(-v, v))), 0.0) for _ in range(2)]
        one_joint = motion.Joint(*ends, v, math.inf, math.inf)
    elif style == "speed":
        u = way * size
        one_joint = motion.Joint((0.0, u, 0.0), (u * t * rng.uniform(0.5, 1), u, 0.0), 2 * size, *rng.choice(((0.0, 1.0), (1.0, 0.0), (0.0, math.inf))))
    elif style == "acceleration":  # with small binary fractions the target is exactly where it goes
        one_joint = motion.Joint((0.0, u, b), (u * t + b * t * t / 2, u + b * t, b), 1e3, 100.0, 0.0)
    else:
        one_joint = motion.Joint((0.0, u, b), (0.0, u + b * t, b), 1.0, 100.0, 0.0, control="velocity")
    group = [one_joint, *others]
    rng.shuffle(group)
    return group


def at_once(rng):
    """A group whose motions take no time: each joint is thrown from one speed to another, or is at its target already."""
    group = []
    for _ in range(rng.randint(2, 4)):
        p, v = rng.choice((0.0, rng.uniform(-10, 10))), 10 ** rng.uniform(-2, 2)
        u, w = (rng.choice((-v, v, 0.0, rng.uniform(-v, v))) for _ in range(2))
        style = rng.choice(("jump", "jump", "there", "velocity"))
        if style == "jump":
            joint = motion.Joint((p, u, 0.0), (p, w, 0.0), v, math.inf, math.inf)
        elif style == "there":
            joint = motion.Joint((p, w, 0.0), (p, w, 0.0), v, *rng.choice(((math.inf, math.inf), (1.0, math.inf), (1.0, 1.0))))
        else:
            joint = motion.Joint((p, w, 0.0), (0.0, w, 0.0), v, 1.0, rng.choice((1.0, math.inf)), control="velocity")
        group.append(joint)
    return group


def arguments(joint):
    """The input of a joint as `single` gives it."""
    return joint.control, *joint.current, *joint.target, joint.v_max, joint.a_max, joint.j_max


def as_joint(given):
    """The joint of such an input."""
    return motion.Joint(given[1:4], given[4:7], *given[7:], control=given[0])


# From rest to rest on long cruises: the phases of the first joints end up to 4.001 2^-53 of the distance short of the target, so only
# a bound by the distance counts their end.
CRUISES = [
    [motion.Joint((1.946, 0, 0), (668.258, 0, 0), 4.28, 79501, 15788), motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)],
    [motion.Joint((-4.676, 0, 0), (1378.862, 0, 0), 2.46, 24783, 19289), motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)],
]
# Starts outside the limits, which `single` draws once in about 200 inputs: past the speed limit once the acceleration is taken away,
# past the speed, past the acceleration for a speed, and past the speed without a jerk limit.
OUTSIDE = [
    ("position", 0.0023945214075087595, -0.00031280171475913656, -0.0013728181957664669, -0.0030090617667142437, 0.00032681296593623123, 0.0,
     0.00033077279054477326, 0.03180322827446158, 0.014881082566381312),
    ("position", 0.0, 1.5, 0.0, 1.0, 0.0, 0.0, 1.0, 2.0, 10.0),
    ("velocity", 0.0, 0.0, 3.0, 0.0, 1.0, 0.0, 1.0, 2.0, 10.0),
    ("velocity", 0.0, 0.0, 3.0, 0.0, 1.0, 0.0, 0.0, 2.0, 10.0),
    ("position", 0.0, -1.5, 0.0, 1.0, 0.25, 0.0, 1.0, 2.0, math.inf),
]
# Refused: a speed limit below zero, and a duration above 7000 s with and without a jerk limit.
UNPLANNED = [
    ("position", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 1.0, 1.0),
    ("position", 0.0, 0.0, 0.0, 1e6, 0.0, 0.0, 1.0, 1.0, 1.0),
    ("position", 0.0, 0.0, 0.0, 1e6, 0.0, 0.0, 1.0, 1.0, math.inf),
]
# Never refused: small moves, down to the smallest number, whose way or speeds are far below what the planner computes with, and motions of exactly 7000 s.
PLANNED = [
    ("position", 0.0, 0.0, 0.0, 2.0**-76, 0.0, 0.0, 1.0, 1.0, math.inf),
    ("position", 1.0, 0.0, 0.0, 2.0**-60, 0.0, 0.0, 1.0, 1.0, 1.0),
    ("position", 0.0, 0.0, 0.0, 2.0**-200, 0.0, 0.0, 1.0, 1.0, math.inf),
    ("position", 0.0, 0.0, 0.0, -(2.0**-200), 0.0, 0.0, 1.0, 1.0, 1.0),
    ("position", 0.0, 2.0**-210, 0.0, 2.0**-400, -(2.0**-211), 0.0, 1.0, 2.0, math.inf),
    ("position", 0.0, -(2.0**-210), 2.0**-100, 0.0, 2.0**-212, 2.0**-104, math.inf, 1.0, 1.0),
    ("position", 0.0, 0.0, 0.0, 5e-324, 0.0, 0.0, 1.0, 1.0, math.inf),
    ("position", 0.0, 0.0, 0.0, 5e-324, 0.0, 0.0, 1.0, 1.0, 1e8),
    ("position", 0.0, 0.0, 0.0, 5.950648287586313e-13, 0.0, 0.0, 1.26, 6.966515870255883e-05, 104843718.6),
    ("velocity", 0.0, 0.0, 0.0, 0.0, 2.0**-210, 0.0, 1.0, 1.0, 1.0),
    ("velocity", 0.0, 0.0, 2.0**-220, 0.0, 2.0**-210, 0.0, 1.0, 1.0, 1.0),
    ("position", 0.0, 1.0, 0.0, 7000.0, 1.0, 0.0, 1.0, 1.0, math.inf),
    ("position", 0.0, 0.0, 0.0, 12250000.0, 0.0, 0.0, 1e8, 1.0, math.inf),
]
# What N = 100 calls and single joints always have of each kind of motion and answer, at least.
KINDS = ("kind 0", "kind 1", "kind 2", "kind 3", "kind 4", "one acceleration", "own, row 0", "own, row 1", "own, row 2", "own, row 3", "own, row 4")
LIMITS = "a zero limit", "an infinite limit", "a raised limit", "a speed jump", "no duration", "a way back"
ANSWERS = ("extrema", "phases", "jerk", "position: at", "position: never", "position: the end", "speed: at", "speed: never", "speed: the end")


def missing(tally, count):
    """What the run did not see: a kind of motion or an answer without a check, or more refusals than answers."""
    seen = lambda test: sum(amount for key, amount in tally.items() if test(*key))
    out = [f"no {kind}" for kind in KINDS if not seen(lambda name, what: name.startswith(kind) and what == "extrema")]
    out += [f"no {answer!r}" for answer in ANSWERS if not seen(lambda name, what: what == answer)]
    out += [f"no motion under {limit}" for limit in LIMITS if not seen(lambda name, what: name == limit)]
    planned = seen(lambda name, what: what == "extrema")
    left = tally.get(("left out", ""), 0)
    out += [f"{left} calls were left out"] if left > max(3, count / 100) else []
    return out + ([f"only {planned} motions"] if planned < 2 * count else [])


def check(count, seed, program=None):
    if count < 1:
        sys.exit("the count has to be at least 1")
    # The checks have numbers of their own, so that the requests do not depend on the answers.
    rng, checks, tally, failures, rows = random.Random(seed), random.Random(seed), Counter(), [], []

    def alone(given, *questions):
        """Plans for one joint, checks the first time at the target and the answers to these questions (position, after), and notes the
        rows that ask the program for the same."""
        trajectory = planned(given)
        questions = [(given[4], 0.0), *questions]
        if trajectory and not trajectory._raw.lead:
            tr = dict(zip(one.NAMES, (trajectory._raw.row, trajectory._raw.flip, *trajectory._raw.words)))
            questions.append(one.question(checks, tr))
            for question in questions:
                check_words(tr, *question)
        for position, after in questions:
            rows.append((" ".join(("plan", given[0], *map(repr, map(float, (*given[1:], position, after))))), printed(trajectory, position, after)))
        return trajectory

    for n, joints in enumerate([*FIXED, *CRUISES, *calls(rng, count), *(opened(rng, joints) for joints in calls(rng, count // 3)),
                                *(special(rng) for _ in range(count // 3)), *(at_once(rng) for _ in range(count // 3))]):
        # Now and then a longer duration than the least, so that every kind of row is there.
        pace = {} if joints in CRUISES or n >= len(FIXED) + len(CRUISES) + count + 2 * (count // 3) or any(0 in joint[2:5] for joint in joints) else rng.choice(({}, {}, {"min_duration": rng.choice((3.0, 20.0))}, {"cycle": 0.001}))
        try:
            plan = motion.plan_joints(joints, **pace)
            aligned = get_back(joints)
        except motion.Error:
            tally["refused", ""] += 1
            continue
        except Unseen:
            tally["left out", ""] += 1
            continue
        for i, trajectory in enumerate(plan):
            try:
                check_motion(checks, trajectory, arguments(joints[i]), tally, joints[i].mode == "off", i in aligned, limit_on_line(plan, joints, i))
                check_jerk_limit(trajectory, joints, i, tally)
            except (ValueError, OverflowError, AssertionError, motion.Error) as error:
                failures.append(f"call {n}, joint {i}: {type(error).__name__}: {error}: {joints[i]} {pace}")
    singles = [(given,) for given in PLANNED] + [(single(rng) if n % 2 else open_single(rng),) for n in range(2 * count)]
    singles += [(given, question) for given, *question in one.planned_cases(rng, count)]
    for n, (given, *questions) in enumerate(singles):
        try:
            trajectory = alone(given, *questions)
        except ValueError as error:
            failures.append(f"single joint {n}: {error}: {given}")
            continue
        if trajectory is None:
            tally["refused", ""] += 1
            if given in PLANNED:
                failures.append(f"refused: {given}")
            continue
        raw = trajectory._raw
        kind = ("a zero limit" if 0 in given[7:] else "an infinite limit" if math.inf in given[7:9] else
                "a raised limit" if one.widened(given, dict(zip(one.NAMES, (raw.row, raw.flip, *raw.words)))) != given else None)
        if kind:
            tally[kind, "motions"] += 1
        try:
            check_motion(checks, trajectory, given, tally)
            check_jerk_limit(trajectory, [as_joint(given)], 0, tally)
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"single joint {n}: {type(error).__name__}: {error}: {trajectory._raw.row} {list(trajectory._raw.words)}")
    for given in OUTSIDE:
        joint = as_joint(given)
        rest = motion.Joint((0, 0, 0), (1, 0, 0), 1, 1, 1)
        try:
            check_motion(checks, motion.plan(given[1:4], given[4:7], *given[7:], control=given[0]), given, tally)
            for i, trajectory in enumerate(motion.plan_joints([joint, rest])):
                check_motion(checks, trajectory, arguments((joint, rest)[i]), tally)
                check_jerk_limit(trajectory, [joint, rest], i, tally)
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"start outside: {type(error).__name__}: {error}: {given}")
    for n in range(count // 3):
        given = one.beside_jump(rng)
        try:
            trajectory = alone(given)
            if trajectory is None:
                tally["refused", ""] += 1
            else:
                check_motion(checks, trajectory, given, tally)
                check_jerk_limit(trajectory, [as_joint(given)], 0, tally)
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"beside a jump: {type(error).__name__}: {error}: {given}")
    for given, late in (*one.JUMPS, (one.TURNS, 0.0), (one.ENDS, 0.0), (one.LONG, 7000.0)):
        try:
            trajectory = alone(given, (given[4], late))
            if trajectory is None and given is one.LONG:  # only the rounding of its positions lets the direct motion count, which need not be used
                continue
            check_motion(checks, trajectory, given, tally)
            check_jerk_limit(trajectory, [as_joint(given)], 0, tally)
            there = trajectory.first_time_at(given[4], late)
            if given[9] == math.inf:
                short = trajectory.duration <= abs(given[5] - given[2]) / given[8] * (1 + 1e-9)
            else:
                short = trajectory.duration - there < 1e-6 if given in (one.TURNS, one.ENDS) else there is None
            require(short, "a fixed input next to a jump got the detour")
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"next to a jump: {type(error).__name__}: {error}: {given}")
    for given in UNPLANNED:
        try:
            require(alone(given) is None, "planned")
        except ValueError as error:
            failures.append(f"what `plan` refuses: {error}: {given}")
    for tr, position, after in one.forged_cases(rng, 3 * count):
        rows.append((" ".join(map(str, ("words", *(tr[name] for name in one.NAMES), one.word(position), one.word(after)))), printed(of_words(tr), position, after)))
        try:
            tally["forged words", check_words(tr, position, after)] += 1
        except (ValueError, OverflowError, AssertionError, motion.Error) as error:
            failures.append(f"forged words: {type(error).__name__}: {error}: {tr} at {position!r} from {after!r} on")
    for (name, kind), amount in sorted(tally.items()):
        print(f"{name:18} {kind:24} {amount}")
    if count >= 100:
        failures += missing(tally, count)
    if program:
        failures += check_program(program, rows)
        print(f"{len(rows)} rows asked of {program}")
    print(f"{len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return not failures


if __name__ == "__main__":
    if len(sys.argv) > 4:
        sys.exit(__doc__)
    sys.exit(0 if check(int(sys.argv[1]) if len(sys.argv) > 1 else 300, int(sys.argv[2]) if len(sys.argv) > 2 else 1, *sys.argv[3:]) else 1)
