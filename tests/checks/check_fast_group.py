"""Checks joints of the fast planner that arrive together, with and without a jerk limit.

    python3 tests/checks/check_fast_group.py build/fast_any_shared [REQUESTS] [SEED]

The proof says that no answer is wrong, but not of the lengths of the phases that the C interface writes: each answer is also followed to its end.
No proof says that there is an answer: a planner that never has one keeps the contract. So at most
`most_refused` of the requests of each kind may go without, and far fewer where no short motion ends near the target. Every wrong answer that
was ever given is in fast_group_wrong.txt with its fault, and has to be refused by the clause for that fault; the planner's own answer to the
same request has to pass.
"""
import ctypes
import math
import random
import sys
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path

from common import MISSED

INF = float("inf")
LASTS, JOINS, LANDS, KEEPS = 1, 2, 4, 8
CLAUSE = {"NOT-THE-LEAST-TIME": LASTS, "END-SPEED": JOINS, "END-POSITION": LANDS, "NEGATIVE-PHASE": KEEPS, "OVER-LIMIT": KEEPS}
CASES = Path(__file__).with_name("fast_group_wrong.txt")
FEWEST = 154  # kept wrong answers
# How far before a jump of the least time from 1 s to 5 s: twice within the errors of one ramp, and then within the raise of the limits.
JUMPS = (2.0 ** -52, 2.0 ** -51, 2.0 ** -50, 2.0 ** -44, 2.0 ** -43)
# Joints with a jerk limit that took detours or had no answer, and the time in s in which they can arrive:
# p v a of the start, p v a of the target, v_max a_max j_max.
DETOURS = (
    ("two alike, whose second peak is just above an end", 0.0121930582927678,
     [(0.0, 0.0091970937032781475, 0.6868322801454998, 0.00016520547337884321, 0.018074565162825237, 0.77074551034831584, 5.0, 2.0, 7.0)] * 2),
    ("one that reaches its target again after a time in which it cannot", 0.48125118290308944,
     [(-1.1040252665244163, 0.29156612350174599, 1.6185581350001077, -0.86292134220534855, 1.3196501636947842, 0.0, 2.2144344967930669, 7.4870340426635291,
       55.339314904757025),
      (-2.6984013603902031, 0.062963201808866318, 0.75674260477838218, -2.9040441925000406, -0.40356772172081135, 0.0, 1.7914378409358052, 8.8804109337288715,
       78.995796081469109)]),
    ("a cruise at the speed limit to a target one number slower", 1.2169378787801077,
     [(0.9283931315569847, 1.8200597318864984, 0.0, 3.143292760932032, 1.8200597318864982, 0.0, 1.8200597318864984, 3.414691411307271, 93.05199664306913)] * 2),
    ("one that only the look at the slowest joint settles, not the search", 4.295532586074555,
     [(-0.23480008592017917, 2.2610535052240555, 1.169978004866719, 2.013289391295876, -1.9153573582079615, 0.0, 2.478045164058436, 1.169978004866719,
       20.192212431455978),
      (2.0245633329182104, 0.04517646058667288, 0.0, 2.1432398629512077, -0.051100088805121874, 0.0, 2.4230138200998255, 4.408193509447189,
       77.10674663190227)]),
    ("a stiff joint with its target just ahead", 63.99999999185522,
     [(0.0, 1.0, 0.0, 1e-8, 1.0, 0.0, 3.0, .0625, 7e7), (1.5, -1.0, 0.0, 1.51, -1.0, 0.0, 2.0, .2, 4e4)]),
    ("a stiff joint with its target just behind", 64.00000000285522,
     [(0.0, 1.0, 0.0, -1e-9, 1.0, 0.0, 3.0, .0625, 7e7), (1.5, -1.0, 0.0, 1.51, -1.0, 0.0, 2.0, .2, 4e4)]),
)
KINDS = ("through", "to rest", "from rest to rest", "target accelerates", "short beside long", "restarted", "stiff", "almost there", "almost there, far")
# Joints asked again when little is left of their motion, near 0 and at positions of up to 10^6, whose rounding is then most of what the end may miss.
LATE = KINDS[-2:]
# The share without an answer in 30000 requests each: (jerk limit, restarted, joints). The motions that are asked
# again shortly before their end are counted with the restarted ones.
MEASURED = {(True, False, 2): .0001, (True, False, 7): .0001, (True, True, 2): .0001, (True, True, 7): .0001,
            (False, False, 2): .0001, (False, False, 7): .0001, (False, True, 2): .0001, (False, True, 7): .0001}
# The same share where no joint's short motion ends within twice the table's row.
ALONE = {(True, 2): .0001, (True, 7): .0001, (False, 2): .0001, (False, 7): .0001}
# Only a motion that ends within half of what an answer may miss counts against one. A motion that has used up more may be turned back shortly before
# its end, which takes longer than what was left of it. The share where this happens: (kind, joints).
TURNED = {(LATE[0], 2): .023, (LATE[0], 7): .123, (LATE[1], 2): .0001, (LATE[1], 7): .0002}
# The share that has an answer only under limits raised by a hair.
RESCUED = .0001


def most_refused(measured, count):
    """How many of `count` may go without an answer: the measured share, and what chance adds to it in less than one run of 10000."""
    return measured * count + 4 * math.sqrt(measured * count) + 1


class State(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("p", "v", "a")]


class Limits(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("v_max", "a_max", "j_max", "v_min", "a_min", "tolerance")]


class Joint(ctypes.Structure):
    _fields_ = [("mode", ctypes.c_uint32), ("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits)]


class Request(ctypes.Structure):
    _fields_ = [("control", ctypes.c_uint32), ("current", State), ("target", State), ("limits", Limits)]


class Row(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("p", "z", "h", "k", "c")]


class Move(ctypes.Structure):
    _fields_ = [("time", ctypes.c_double), ("cap", ctypes.c_double), ("mix", ctypes.c_double), ("low", Row), ("high", Row),
                ("kinds", ctypes.c_uint32)]


class Ramps(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("time", "w", "t1", "t2", "t3")]


def joint(x):
    return Joint(0, 0, State(*x[:3]), State(*x[3:6]), Limits(*x[6:9], 0.0, 0.0))


def move(x):
    return Move(*x[:3], Row(*x[4:9]), Row(*x[9:14]), int(x[3]))


class Planner:
    def __init__(self, path):
        self.library = ctypes.CDLL(str(Path(path).resolve()))

    def call(self, name, joints, answers, *more):
        return getattr(self.library, name)(joints, ctypes.c_size_t(len(joints)), answers, ctypes.c_size_t(len(answers)), *more)

    def plan(self, joints, jerk, raised=True):
        """The answer. `raised`: also under limits raised by a hair; then `self.raised` says whether it is one under these, and `self.only_raised`
        whether none was found under the limits as given."""
        answers = ((Move if jerk else Ramps) * len(joints))()
        if not raised:
            return self.call("fast_group" if jerk else "fast_plain_group", joints, answers), answers
        tries = ctypes.c_uint32()
        code = self.call("fast_raised_group" if jerk else "fast_raised_plain_group", joints, answers, ctypes.byref(tries))
        self.raised, self.only_raised = tries.value in (2, 3), tries.value == 3
        return code, answers

    def judge(self, joints, answers, jerk):
        """The clauses that the answers break, 256 if the request is none, and 512 if the planner has no answer: then the times are not compared."""
        return self.call("fast_judge_group" if jerk else "fast_judge_plain_group", joints, answers)

    def unbeaten(self, q, time):
        """Whether surely no motion of this joint with a jerk limit is shorter than the time by more than the contract allows."""
        return self.library.fast_unbeaten(ctypes.byref(Request(q.control, q.current, q.target, q.limits)), ctypes.c_double(time)) == 0


def read_cases():
    for line in CASES.read_text().splitlines():
        if line and not line.startswith("#"):
            head, *parts = [part.split() for part in line.split(" | ")]
            jerk = head[0] == "GROUP"
            found = {"request": [], "wrong": []}
            for word, *numbers in parts:
                found[word].append([float(x) for x in numbers])
            joints, wrong = [found[word] for word in ("request", "wrong")]
            answers = (Move * len(wrong))(*map(move, wrong)) if jerk else (Ramps * len(wrong))(*(Ramps(*x) for x in wrong))
            yield head[2], jerk, (Joint * len(joints))(*map(joint, joints)), answers


def kept():
    """All kept wrong answers: none may be lost, so there is one for each fault."""
    cases = list(read_cases())
    if len(cases) < FEWEST or {fault for fault, *_ in cases} != set(CLAUSE):
        sys.exit(f"{CASES.name} has {len(cases)} cases, but at least {FEWEST} and each fault of {', '.join(CLAUSE)} belong there")
    return cases


def ride(state, phases, t):
    """The state at the time t, which moves by the jerk or, without a jerk limit, by the acceleration of each phase."""
    p, v, a = state
    for length, jerk, held in phases:
        x = min(t, length)
        a = a if held is None else held
        p, v, a = p + v * x + a * x * x / 2 + jerk * x ** 3 / 6, v + a * x + jerk * x * x / 2, a + jerk * x
        t -= x
        if t <= 0:
            break
    return p, v, a


def phases_of(q, m, row, down):
    """The phases of one of the two motions of m. What the others leave of the time goes to the cruise or to the longer hold."""
    s, j = (-1 if down else 1), F(q.limits.j_max)
    b, f = F(q.current.a), F(q.target.a)
    p, z, h, k, c = [F(getattr(row, n)) for n, _ in Row._fields_]
    inner = (s * b, s * f)
    left = F(m.time) * j - (2 * p - inner[0] + 2 * z + inner[1] + h + k + c)
    if c > 0 or (h <= 0 and k <= 0 and p >= 0 and z >= 0):
        c += left
    elif h >= k:
        h += left
    else:
        k += left
    fall = [(p, -s), (c, 0), (z, -s)] if c else [(p + z, -s)]
    found = [(p - inner[0], s), (h, 0), *fall, (k, 0), (z + inner[1], s)]
    return [(length / j, sign * j, None) for length, sign in found]


def along(q, r, t):
    """The state at the time t of the answer r, rounded once."""
    t, start = F(t), (F(q.current.p), F(q.current.v), F(q.current.a))
    if isinstance(r, Move):
        mix = F(r.mix)
        ends = [ride(start, phases_of(q, r, row, down), t) if share else (0, 0, 0) for row, down, share in ((r.low, True, 1 - mix), (r.high, False, mix))]
        return [float((1 - mix) * x + mix * y) for x, y in zip(*ends)]
    w, a = F(r.w), F(q.limits.a_max)
    turns = [(F(r.t1), a if w > start[1] else -a), (F(r.t2), F(0)), (F(r.t3), a if F(q.target.v) > w else -a)]
    p, v, _ = ride(start, [(length, F(0), rate) for length, rate in turns], t)
    return [float(p), max(-q.limits.v_max, min(q.limits.v_max, float(v))), 0.0]


def blurred(q):
    """What the rounding of the positions adds to what the end may miss: nothing between two states at rest."""
    moves = any((q.current.v, q.current.a, q.target.v, q.target.a))
    return (abs(F(q.current.p)) + abs(F(q.target.p))) / 2 ** 49 if moves else F(0)


def nearest(q):
    """How many times the errors that count (chapter 3 of the spec) this joint's single ramp or its shortest motion of all misses the target, whichever ends nearer."""
    with localcontext() as context:
        context.prec = 60
        u, b, w, f, v, a, j = [D(x) for x in (q.current.v, q.current.a, q.target.v, q.target.a, q.limits.v_max, q.limits.a_max, q.limits.j_max)]
        if j == INF:
            way, time = D(q.target.p) - D(q.current.p), abs(w - u) / a
            return float(abs((u + w) / 2 * time - way) / (8 * max(abs(u), abs(w)) * time / 2 ** 53 + D("1e-300")))
        way = D(q.target.p - q.current.p)
        ramp, turns = [(abs(f - b) / j, j if f > b else -j, None)], []
        for s in (1, -1):
            gain, most = s * j * (w - u) + (b * b + f * f) / 2, max(s * b, s * f)
            if gain >= most * most:
                peak = min(gain.sqrt(), a)
                hold = max(gain / a - a, D(0)) / j
                turns.append([((peak - s * b) / j, s * j, None), (hold, D(0), None), ((peak - s * f) / j, -s * j, None)])
        lasts = [sum(length for length, _, _ in phases) for phases in turns]
        found = []
        for phases, time in [(ramp, ramp[0][0]), *((x, time) for x, time in zip(turns, lasts) if time == min(lasts))]:
            x, speed, _ = ride((D(0), u, b), phases, time)
            rows = (v / MISSED, D(float(blurred(q))) + v * time / MISSED)
            found.append(max(miss / (row + D("1e-300")) for miss, row in zip((abs(speed - w), abs(x - way)), rows)))
        return float(min(found))


def lift(x):
    """The 1024th number after a limit, or the largest one below 1e9."""
    return x if x == INF else min(math.nextafter(x, INF, steps=1024), math.nextafter(1e9, 0))


def lifted(q):
    """The joint under raised limits. It keeps its own if it starts outside of the raised ones or if its speed limit has no room."""
    v, a, j = [lift(getattr(q.limits, n)) for n in ("v_max", "a_max", "j_max")]
    b, c = F(q.current.v), F(q.current.a) if j < INF else F(0)
    settled = b + c * abs(c) / (2 * F(j)) if c else b
    if q.limits.v_max > 999999999 or max(abs(b), abs(settled)) > v or abs(c) > a:
        return q
    return Joint(q.mode, q.control, q.current, q.target, Limits(v, a, j, 0.0, 0.0))


def off(q, r):
    """Whether the answer as it is written has a phase that is too short, or misses its duration, the target or the acceleration limit. With a jerk
    limit the end may miss what the table's rows for one joint say. Without one the
    end counts for ramps of the exact lengths, as in the contract. A ramp as it is written is off by at most a 2^-52th of itself, and the
    written lengths may miss the end by what these roundings add."""
    time, v, a = F(r.time), max(F(q.limits.v_max), abs(F(q.current.v))), F(q.limits.a_max)
    start, unit = (F(q.current.p), F(q.current.v), F(q.current.a)), F(1, 2 ** 52)
    if not isinstance(r, Move):
        lengths, w, u = [F(x) for x in (r.t1, r.t2, r.t3)], F(r.w), F(q.target.v)
        first, last = w - start[1], u - w
        up, down = abs(first) / a, abs(last) / a
        way = (start[1] + w) / 2 * up + w * (time - up - down) + (w + u) / 2 * down
        row = 8 * max(abs(start[1]), abs(w), abs(u))
        rates = (a if first > 0 else -a, F(0), a if last > 0 else -a)
        x, end, _ = ride(start, [(length, F(0), rate) for length, rate in zip(lengths, rates)], sum(lengths))
        turned = abs(first) + abs(last)
        return (min(lengths) < 0 or abs(sum(lengths) - time) > unit * time or up + down > time
                or any(abs(long - exact) > unit * exact for exact, long in ((up, lengths[0]), (down, lengths[2])))
                or abs(start[0] + way - F(q.target.p)) > unit / 2 * row * time or abs(end - u) > unit * turned
                or abs(x - F(q.target.p)) > unit * (row / 2 + row / 8 + turned / 2) * time)
    x = u = F(0)
    for share, row, down in ((1 - F(r.mix), r.low, True), (F(r.mix), r.high, False)):
        if share:
            phases = phases_of(q, r, row, down)
            if min(length for length, _, _ in phases) < 0:
                return True
            end = ride(start, phases, time)
            x, u = x + share * end[0], u + share * end[1]
    return abs(x - F(q.target.p)) > blurred(q) + v * time / MISSED + unit * abs(F(q.target.p)) / 8 or abs(u - F(q.target.v)) > v / MISSED


def bad_answer(planner, joints, answers, jerk):
    """Whether an answer of `plan` is wrong, under the limits that it was found with. The check itself is asked too. It looks for the least time by the
    search alone, which may have no answer where `plan` has one, or an earlier one whose motions may be an answer but do not count against one: then
    one of the joints has to need all of the time by itself."""
    if planner.raised:
        joints = (Joint * len(joints))(*map(lifted, joints))
    if len({r.time for r in answers}) != 1 or any(map(off, joints, answers)):
        return True
    said = planner.judge(joints, answers, jerk)
    return said != 0 and not (said in (512, LASTS) and any(planner.unbeaten(q, answers[0].time) for q in joints))


def far_off(rng):
    """A place far from 0."""
    return rng.choice((-1, 1)) * 10 ** rng.uniform(3, 6)


def fresh(rng, kind, jerk, first):
    while True:
        v, a, j = rng.uniform(.5, 3), rng.uniform(1, 10), rng.uniform(10, 100) if jerk else INF
        x = [rng.uniform(-3, 3), 0.0, 0.0, rng.uniform(-3, 3), 0.0, 0.0, v, a, j]
        if kind != "from rest to rest":
            x[1], x[2] = rng.uniform(-.8, .8) * v, rng.uniform(-.8, .8) * a if jerk else 0.0
            if kind != "to rest":
                x[4] = rng.uniform(-.8, .8) * v
        if kind == "target accelerates" and jerk:
            x[5] = rng.uniform(-.8, .8) * a
        if kind == "short beside long" and not first:
            x[3] = x[0] + rng.uniform(-.3, .3)
        if kind == "stiff":  # the acceleration changes in next to no time, and the target is a little before or behind a joint in motion
            a = 10 ** rng.uniform(-2, 1.5)
            x[1:] = [x[1], 0.0, x[0] + rng.uniform(-1, 1) * 10 ** rng.uniform(-14, 0) * v * v / a, x[1], 0.0, v, a, min(a * 10 ** rng.uniform(4, 9), 1e8)]
        if max(abs(x[1] + x[2] * abs(x[2]) / (2 * j)), abs(x[4] - x[5] * abs(x[5]) / (2 * j))) <= .99 * v:
            return x


def mixed(planner, joints):
    """The code of the planner for joints of both kinds, all its answers, and whether they are under raised limits."""
    n = len(joints)
    moves, ramps, waits, cycles, tries = (Move * n)(), (Ramps * n)(), (ctypes.c_double * (2 * n))(), ctypes.c_double(), ctypes.c_uint32()
    code = planner.call("fast_mixed_group", joints, moves, ramps, ctypes.c_size_t(n), waits, ctypes.c_size_t(2 * n), ctypes.c_double(0), ctypes.c_double(0),
                        ctypes.byref(cycles), ctypes.byref(tries))
    return code, moves, ramps, tries.value in (2, 3)


def written_twice(planner, rng, count):
    """How often limits that are written out for both directions, and equal, change an answer; and what is wrong where the group gets raised limits
    beside a joint that keeps its own, since these differ by direction."""
    wrong, raised = 0, 0
    jump = [0, 1, 0, .37499999999996, .5, 0, 1, 1, INF]
    for i in range(count):
        kind, many = rng.choice(KINDS[:3]), rng.choice((1, 2, 3))
        joints = (Joint * many)(*[joint(jump if i == 0 else fresh(rng, kind, rng.random() < .5, False)) for _ in range(many)])
        twice = (Joint * many)(*joints)
        for q in twice:
            q.limits.v_min, q.limits.a_min = -q.limits.v_max, -q.limits.a_max
        a, b = mixed(planner, joints), mixed(planner, twice)
        wrong += a[0] != b[0] or bytes(a[1]) + bytes(a[2]) != bytes(b[1]) + bytes(b[2]) or (i == 0 and (a[0] != 0 or not a[3]))
        raised += a[3]
    for fall in (0.0, -1.0):
        own = joint([0, 0, 0, .05, 0, 0, 10, 1, INF])
        own.limits.v_min, own.limits.a_min = -5.0, fall
        code, _, ramps, over = mixed(planner, (Joint * 2)(joint(jump), own))
        r = ramps[1]
        speed, t1, t2, t3 = F(r.w), F(r.t1), F(r.t2), F(r.t3)
        far = abs(speed * (t1 + t3) / 2 + speed * t2 - F(.05)) > 8 * abs(speed) * F(r.time) / 2 ** 53
        wrong += code != 0 or not over or far or max(abs(t1 - abs(speed)), abs(t3 - abs(speed))) > abs(speed) / 2 ** 51
    return wrong, raised


def main():
    count, seed = [int(x) for x in sys.argv[2:4]] + [20000, 1][len(sys.argv) - 2:]
    if count < 1:
        sys.exit("REQUESTS has to be at least 1")
    planner = Planner(sys.argv[1])
    rng = random.Random(seed)
    failed = False

    cases = 0
    for fault, jerk, joints, wrong in kept():
        cases += 1
        said = planner.judge(joints, wrong, jerk)
        if said & 256 or not said & CLAUSE[fault]:
            failed = True
            print("a kept wrong answer is not refused for", fault, said, "case", cases)
        code, right = planner.plan(joints, jerk, raised=False)
        if code or planner.judge(joints, right, jerk):
            failed = True
            print("no right answer to case", cases, "but", code)
    print(cases, "kept wrong answers")

    # Where the ramp ends within the table's row, the contract refuses the detour of 5 s. Beside it the raise that avoids the detour is a "may":
    # that it is not taken there is tested.
    for short in JUMPS:
        joints = (Joint * 2)(*[joint([0, 1, 0, 1.5 - short, 2, 0, 3, 1, INF])] * 2)
        code, answers = planner.plan(joints, False)
        if code or not answers[0].time < 1.001 or bad_answer(planner, joints, answers, False):
            failed = True
            print("a detour or a wrong answer where the target is", short, "before the end of a ramp of 1 s")

    for what, time, asked in DETOURS:
        joints = (Joint * len(asked))(*map(joint, asked))
        code, answers = planner.plan(joints, True)
        if code or not answers[0].time <= time * (1 + 2.0 ** -38) + 2.0 ** -40 or bad_answer(planner, joints, answers, True):
            failed = True
            print("a detour or no right answer for", what)

    wrong, raised = written_twice(planner, rng, count)
    failed |= wrong > 0
    print("limits for both directions,", wrong, "wrong of", count + 2, "groups,", raised, "under raised limits")

    others = random.Random(f"{seed} stiff")  # numbers of its own for this kind, so that the other kinds keep their requests
    for jerk in (True, False):
        for kind in KINDS:
            numbers = others if kind in ("stiff", *LATE) else rng
            if kind in ("target accelerates", "stiff", *LATE) and not jerk:
                continue
            for n in (2, 7):
                asked = refused = alone = wrong = unstarted = rescued = turned = 0
                while asked < count:
                    joints = (Joint * n)(*(joint(fresh(numbers, "through" if kind in ("restarted", *LATE) else kind, jerk, i == 0)) for i in range(n)))
                    if kind == LATE[1]:
                        for q in joints:
                            far = far_off(numbers)
                            q.current.p, q.target.p = q.current.p + far, q.target.p + far
                    if kind in ("restarted", *LATE):
                        code, answers = planner.plan(joints, jerk)
                        if code:
                            unstarted += 1
                            if unstarted > 10 * count + 10:
                                break
                            continue
                        left = F(rng.random() * answers[0].time if kind == "restarted" else 10 ** numbers.uniform(-9, -1) * answers[0].time)
                        at = F(answers[0].time) - left
                        for q, r in zip(joints, answers):
                            q.current = State(*along(q, r, at))
                    asked += 1
                    code, answers = planner.plan(joints, jerk)
                    refused += code != 0
                    rescued += code == 0 and planner.only_raised
                    turned += code == 0 and kind in LATE and answers[0].time > left * F(1001, 1000) + F(1, 10 ** 6)
                    alone += code != 0 and min(map(nearest, joints)) > 2
                    wrong += code == 0 and bad_answer(planner, joints, answers, jerk)
                most = most_refused(MEASURED[jerk, kind in ("restarted", *LATE), n], count)
                late = most_refused(TURNED[kind, n], count) if kind in LATE else 0
                few = most_refused(ALONE[jerk, n], count)
                # Limits are raised to save a detour. That they are the only ones with an answer has to stay an exception.
                bad = refused > most or alone > few or wrong > 0 or asked < count or rescued > most_refused(RESCUED, count) or turned > late
                failed |= bad
                print(f"{'FAIL' if bad else 'ok':5}{'jerk limit' if jerk else 'no jerk limit':14}{kind:20}{n} joints, {refused} of {count} without an answer, at most {int(most)}, {alone} of these with no short motion near, at most {int(few)}, {rescued} only under raised limits, at most {int(most_refused(RESCUED, count))}, {wrong} wrong{f", {turned} that turn back, at most {int(late)}" if kind in LATE else ""}{', no motion to restart from' if asked < count else ''}", flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(main())
