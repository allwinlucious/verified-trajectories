"""What a cycle of the library costs: no call of the allocator, a bounded number of words tried, bounded lengths.

    docker compose run --rm py python tests/checks/check_cycle_cost.py cases > build/cycle_cases.txt
    docker compose run --rm rattle tests/programs/build.sh
    docker compose run --rm -T rattle build/cycle_cost_cli < build/cycle_cases.txt > build/cycle_rows.txt
    docker compose run --rm py python tests/checks/check_cycle_cost.py check build/cycle_cases.txt build/cycle_rows.txt
    docker compose run --rm py python tests/checks/check_cycle_cost.py exact build/cycle_cases.txt build/cycle_rows.txt

`exact` prints the cases in which a counted cycle reported an exact number: tools/cycle_speed.cpp on those alone
times the exact numbers while their code is in the cache.

The program (tests/programs/cycle_cost) links the crates `motion`, `controller` and `joint_loop` with an allocator that
counts every request for memory, and prints for each case what its calls cost. This file writes the cases and checks
the rows:

- **No allocation** in `update` that follows a motion (before and after a protective stop), `sample`, `jerk`,
  `sample_cycle`, `ended` and `duration`, and in a cycle of the loop for several joints that follows (`joints`:
  three joints with the request of the case, each on its own motion; `group`: three that are to arrive together,
  on motions that they share where they move at an end; `joints-timed` and `group-timed`: the same with a minimum
  duration in whole cycles and, halfway, another cycle time; `timed` and `recycled`: one joint so, before and after that change; `own-recycled`: one on its own motion after such a change; `share`: one sample of such a motion of arbitrary words, and `share_jerk` its jerk):
  on every case, in every call; `sample`, `jerk` and `duration` also at times in seconds on motions with a way back (`back-…` for one joint,
  `group-back-…` for three that are to arrive together). `jerk` of a joint's own motion has no enclosures: every call computes on exact numbers.
- **Counts within the proved bounds**: a counted cycle reports at most 600 words tried for its state (not those of the jerk) and exact numbers of at
  most 259 limbs, a sample of a shared motion at most 300 and 336, and each gives the same bits as its counted form.
  A cycle takes at most 1,168,340 steps (1,110,000 for `sample_cycle`, 28,193 for `ended`), or 2,675,235 for a motion with a timing, both 93,000 more with a way back, and a stop within usual limits at most 3,186,081 and 279 words.
  A program that builds has these limits proved, so a failure here means a wrong reading of the rows, not a wrong count.
- **Exact steps** (`PINNED`): some cases, which reach the exact numbers, report exactly the number of steps written down here. A step that is
  lost, or counted twice, makes the number another one, which no limit shows. A change of the numbers' code can change them for a good reason.
- **The exact numbers were reached**: in `update` that follows, in `update` after a protective stop, in
  `sample_cycle` and in the shared motions, at least one counted cycle reports an exact number. Without this the rows could all come from
  the enclosures, which never ask for memory, and a vector in the exact path would pass.
- `stop` and `plan` are measured and reported, not required to be free of allocation: they still compute on
  numbers from the heap on some inputs (docs/determinism-and-running-time.md).

A counted cycle reports the longest of its three exact results, in limbs. That is 0 where the enclosures
answered, and also where exact numbers decided and all three results are 0, so the column of cycles on exact
numbers counts those that certainly were, and may miss some. `sample` and `duration` have no counted
form, and `ended` reports its steps only: whether one of their calls was on exact numbers is not reported, and not required here.

The test can fail: the case `vector` asks for memory once and must be counted, so a counter that is stuck at
zero is a failure; so is a case without its rows, a row that no case asked for, a row twice, a kind of case
none of whose calls succeeded, a part that must reach the exact numbers and did not, and a file with no rows at
all.

The cases: every case of tests/checks/check_library.py as a run of the controller, every third with a protective stop
after the run; the same motions sampled and read by cycles from the start to twice the duration; small moves under
limits near 1e9 and changes down to 5e-324; loops from starts outside the limits, stopped within their first cycles; trajectories of arbitrary finite words that `plan` never made, where the
enclosures often cannot tell; stops from many states; and every motion stopped within its first cycles, at a
cycle time of 0.25 s. After the 150 cycles of the other runs most motions have ended, and the stop of an axis at
rest never needs an exact number. The times `count · 0.25` are short binary numbers, where a state can be exactly a binary64 number that an
enclosure which is not a point cannot tell.

The times in the rows are of this program, under the counting allocator, on the machine that ran it. They are
measurements of one run, not bounds.
"""
import math
import random
import statistics
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_library  # noqa: E402
import check_outside  # noqa: E402

STEPS = 150
SAMPLES = 60
REPEATS = 5
FORGED = 400
MOST_TRIED = 600
MOST_LIMBS = 259
MOST_TRIED_SHARED = 300
MOST_LIMBS_SHARED = 336
# The proved limits on the steps of a call: `sample_cycle_counted`, `follow_counted` and `stop_counted`.
MOST_STEPS = {"cycle": 1_110_000, "follow": 1_168_340, "after": 1_168_340, "own-recycled": 1_168_340, "timed": 2_675_235, "recycled": 2_675_235,
              "group": 2_433_036, "group-timed": 2_433_036, "share": 2_432_867,
              "stop": 3_186_081, "ended": 28_193}
# What a way back adds to a cycle, for a start outside the limits.
WAY_BACK = 93_000
# No case stops with an infinite or a zero acceleration limit or a zero jerk limit: those may try 837 words.
MOST_TRIED_STOP = 279
# The most steps of a call in these rows, exactly.
PINNED = {
    ("forged-195", "cycle"): 823,
    ("forged-8", "cycle"): 4770,
    ("forged-11", "cycle"): 6449,
    ("loop-small-speed-2.2250738585072014e-308_under_999999999.0_999999999.0_inf", "follow"): 2091,
    ("loop-small-moving-1e-300_under_999999999.0_1e-06_999999999.0", "timed"): 4306,
    ("midway-small-moving-1e-300_under_999999999.0_999999999.0_inf", "recycled"): 2889,
    ("loop-small-speed-2.2250738585072014e-308_under_999999999.0_999999999.0_inf", "own-recycled"): 2133,
    ("share-145", "share"): 3263,
    ("share-481", "share"): 3085,
    ("share-737", "share"): 3152,
}
# One joint and a group with a way back, which have to be answered.
LED = "way-back-fixed"
FIELDS = ("calls", "allocations", "most", "tried", "limbs", "exact", "steps", "usual", "worst")
# One joint with a minimum duration in whole cycles, before and after a change of its cycle time.
TIMED = ("timed", "recycled")
# Motions with a way back, read at times in seconds.
BACK = ("back-duration", "back-sample", "back-jerk", "group-back-duration", "group-back-sample", "group-back-jerk")
# The parts that a request can be refused in, before a cycle follows or a motion is read.
MAY_REFUSE = {*TIMED, "own-recycled", "joints", "group", "joints-timed", "group-timed", *BACK}
# The parts that each kind of case must print, in order. A case stops at the first part that is refused.
PARTS = {
    "follow": ("follow", "own-recycled", *TIMED, "joints", "group", "joints-timed", "group-timed"),
    "brake": ("follow", "own-recycled", *TIMED, "joints", "group", "joints-timed", "group-timed", "stop", "after"),
    "sample": ("duration", "sample", "jerk", "cycle", "ended"),
    "back": BACK,
    "words": ("sample", "jerk", "cycle", "ended", "duration"),
    "share": ("share", "share_jerk"),
    "stop": ("stop",),
    "plan": ("plan",),
    "vector": ("vector",),
}
# What a kind prints when its first call (the plan, or the start of the controller) is refused.
REFUSED_AS = {"follow": "follow", "brake": "follow", "sample": "sample"}
# Parts in which no call may ask for memory, and those that report a counted cycle.
FREE = {"follow", "after", "sample", "jerk", "cycle", "ended", "duration", "share", "share_jerk", *MAY_REFUSE}
COUNTED = {"follow", "after", "own-recycled", "cycle", "group", "group-timed", "share", *TIMED}
# The parts whose cycles sample a shared motion: three exact searches, and the bound on the length of its numbers.
SHARED = {"group", "group-timed", "share"}
# The cycles before a stop within a motion: few, so that the motion is still under way.
EARLY = (1, 2, 3, 5, 8, 13, 21)
# Shared motions of arbitrary words.
SHARES = 1000
# The same at count 0, the start, where `exact` of shared_motion takes a branch of its own. Their names begin with STARTED.
STARTS = 40
STARTED = "share-start-"
# The `share` case with the most steps that is known: a kind, `down`, 26 words, a count, a cycle and the repetitions.
COSTLIEST = (
    "1 0 4614609282426933601 4732583917914259963 13665047741516297698 4442798810888038945 4776949548402945838 "
    "13705297405915722988 4578496240251961029 13787584889757160342 4601458189367757116 4686971365532912981 "
    "9224085102420425185 0 10440039480489589326 4677253130168704492 4 4495777034480001569 13824341572712795013 "
    "13730286008913102854 6737930747146456455 4527218976541070340 4512516250243927787 9223485153889936677 774617184433321 "
    "13917995943713611310 4744307069216983501 4507793204945988730 8755 4558351176455326235 5"
)
# Loops from a start outside the limits, whose first cycles are on the way back: each needs a cycle on exact numbers somewhere.
OUTSIDE = 300
CODES = {"ok", "InvalidInput", "TrajectoryDuration", "Line", "SpeedLimit", "NoMotion", "Unbounded", "LimitRange"}


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def request(c):
    """The ten words of an input: control, current state, target, limits."""
    control = 1 if c.get("control", "position") == "velocity" else 0
    numbers = (*c["current"], *c["target"], c["v_max"], c["a_max"], c.get("j_max", math.inf))
    return " ".join([str(control)] + [str(bits(x)) for x in numbers])


def finite(rng):
    """A finite binary64 number of any size, as a word: mostly ordinary, some tiny, huge, zero or subnormal."""
    kind = rng.randrange(10)
    if kind == 0:
        return 0
    if kind == 1:
        return rng.getrandbits(52) | (rng.getrandbits(1) << 63)  # subnormal
    exponent = rng.randrange(1, 2047) if kind == 2 else 1023 + rng.randrange(-40, 41)
    return (rng.getrandbits(1) << 63) | (exponent << 52) | rng.getrandbits(52)


def share(rng, i):
    """A shared motion of arbitrary finite words, as kind, direction and 26 words, and a count and a cycle time."""
    words = [finite(rng) for _ in range(26)]
    kind = i % 4
    duration = rng.uniform(0.01, 20.0)
    words[0], words[1] = bits(duration), words[1] % 2**63 or bits(1.0)  # the duration, and a rate above 0
    words[9], words[14] = rng.randrange(6) if kind == 0 else words[9], rng.randrange(6)  # the rows
    words[8] = bits(rng.random())  # the weight
    words[25] = words[25] % 2**63 or bits(1.0)  # a denominator above 0
    if i % 16 >= 4:
        fill(rng, kind, words, duration)  # the other quarter keeps phases that are mostly refused
    count = rng.randrange(1, 10000)
    late = 1.5 if rng.randrange(4) == 0 else rng.random()
    return f"{kind} {rng.randrange(2)} {' '.join(map(str, words))} {count} {bits(late * duration / count)}"


def fill(rng, kind, words, duration):
    """Makes the phases of a shared motion not negative and not longer than the duration times the rate."""
    rate = struct.unpack("<d", struct.pack("<Q", words[1]))[0]
    whole = min(rate * duration, 1e300)

    def part(most):
        """Up to `most` of the whole, now and then far less."""
        return whole * most * rng.random() * (2.0 ** -rng.randrange(60) if rng.randrange(4) == 0 else 1.0)

    def signed(x):
        return bits(x) | (rng.getrandbits(1) << 63)

    if kind == 0:
        b, f = part(.05), part(.05)
        words[21], words[23] = signed(b), signed(f)  # ra and raf
        for first in (9, 14):  # p, z, h, k of both rows
            words[first + 1] = bits(max(b, f) + part(.05))
            words[first + 2] = bits(max(b, f) + part(.05))
            words[first + 3], words[first + 4] = bits(part(.1)), bits(part(.1))
    elif kind in (1, 2):
        start, end = (21, 23) if kind == 1 else (20, 22)  # ra and raf, or rv and rvf
        words[start], words[end] = signed(part(.1)), signed(part(.1))
        words[9] = bits(part(.3))


def unreversed(row, words):
    """Makes the phases of the row not negative: the 13 words of a trajectory, p0 to w4."""
    number = lambda word: struct.unpack("<d", struct.pack("<Q", word))[0]
    size = lambda word: min(abs(number(word)), 1e300)
    a0, af = size(words[2]), size(words[5])
    w = [size(word) for word in words[8:13]]
    if row == 3:
        w[0], w[1] = a0 + w[0], af + w[1]
    if row in (5, 6):
        w[1] = 2 * w[0] + w[1]
    # A row with a velocity phase or a swept one also has words that are no length and keep their sign.
    lengths = {0: (1,), 1: (0, 1, 2), 2: (0, 1, 2), 3: (0, 1, 2, 3, 4), 4: (0, 1, 2, 3, 4), 5: (0, 1), 6: (0, 1)}[row]
    for i in lengths:
        words[8 + i] = bits(w[i])


def small_moves():
    """(name, case): small moves under limits near the top of the range, as tests/checks/check_repeat.py has them."""
    huge = 999999999.0
    for d in (5e-324, 2.2250738585072014e-308, 1e-300, 1e-30, 1e-9, 1e-6):
        for limits in ((huge, huge, huge), (huge, huge, math.inf), (1e-6, huge, 1e-6), (huge, 1e-6, huge)):
            v, a, j = limits
            tag = f"{d}_under_{v}_{a}_{j}"
            slow = min(d, v)
            yield f"small-rest-{tag}", dict(current=(0.0, 0.0, 0.0), target=(d, 0.0, 0.0), v_max=v, a_max=a, j_max=j)
            yield f"small-moving-{tag}", dict(current=(1e9, slow, 0.0), target=(1e9 + d, -slow, 0.0),
                                               v_max=v, a_max=a, j_max=j)
            yield f"small-speed-{tag}", dict(current=(0.0, 0.0, 0.0), target=(0.0, slow, 0.0),
                                              v_max=v, a_max=a, j_max=j, control="velocity")


def cases():
    """The lines for the program: an id, a kind, and its numbers."""
    rng = random.Random(20261226)
    out = ["memory vector 64"]
    motions = [(name, c) for name, _, c in check_library.cases()] + list(small_moves())
    for i, (name, c) in enumerate(motions):
        cycle = rng.choice((1e-3, 4e-3, 0.02, 0.25, 3.0))
        if i % 3 == 0:
            limits = " ".join(str(bits(x)) for x in (c["v_max"], 2 * c["a_max"], c.get("j_max", math.inf)))
            out.append(f"loop-{name} brake {bits(cycle)} {request(c)} {STEPS} {limits}")
        else:
            out.append(f"loop-{name} follow {bits(cycle)} {request(c)} {STEPS}")
        out.append(f"read-{name} sample {request(c)} {SAMPLES}")
        if i % 5 == 0:
            out.append(f"plan-{name} plan {request(c)} {REPEATS}")
        if i % 2 == 0:
            v, a = c["v_max"], c["a_max"]
            state = (rng.uniform(-3, 3), rng.uniform(-1, 1) * v, rng.uniform(-1, 1) * a * (i % 4 == 0))
            numbers = (*state, v, a, c.get("j_max", math.inf))
            out.append(f"halt-{name} stop {' '.join(str(bits(x)) for x in numbers)} {REPEATS}")
    for i in range(FORGED):
        words = [finite(rng) for _ in range(13)]
        words[6] &= ~(1 << 63)  # the jerk: positive, except where it is zero
        time = finite(rng) & ~(1 << 63)
        count = rng.choice((0, 1, 2, rng.randrange(1000), rng.randrange(2 ** 53 - 8)))
        cycle = bits(math.exp(rng.uniform(math.log(1e-6), math.log(1e3))))
        row, flip = rng.randrange(7), rng.randrange(2)
        if i % 8 >= 2:
            unreversed(row, words)  # the other quarter keeps phases that are mostly refused
        out.append(f"forged-{i} words {row} {flip} {' '.join(map(str, words))} "
                   f"{time} {count} {cycle} {REPEATS}")
    # A generator of their own, so that the cases above stay as they were.
    early = random.Random(20261227)
    for name, c in motions:
        limits = " ".join(str(bits(x)) for x in (c["v_max"], 2 * c["a_max"], c.get("j_max", math.inf)))
        out.append(f"midway-{name} brake {bits(0.25)} {request(c)} {early.choice(EARLY)} {limits}")
    away = random.Random(20261229)
    for i, (control, start, target, v, a, j) in enumerate(check_outside.cases(OUTSIDE)):
        c = dict(control=control, current=start, target=target, v_max=v, a_max=a, j_max=j)
        # A stop under half the acceleration limit begins outside once more.
        limits = " ".join(str(bits(x)) for x in (v, a / 2, j))
        out.append(f"outside-{i} brake {bits(away.choice((0.004, 0.02, 0.25)))} {request(c)} {away.choice(EARLY)} {limits}")
        out.append(f"way-back-{i} back {request(c)} {SAMPLES}")
    c = dict(control="position", current=(0.0, 1.5, 0.0), target=(1.0, 0.0, 0.0), v_max=1.0, a_max=2.0, j_max=10.0)
    out.append(f"{LED} back {request(c)} {SAMPLES}")
    shares = random.Random(20261228)
    for i in range(SHARES):
        out.append(f"share-{i} share {share(shares, i)} {REPEATS}")
    out.append(f"share-costliest share {COSTLIEST}")
    for i in range(STARTS):
        *motion, _, cycle = share(shares, i).split()
        out.append(f"{STARTED}{i} share {' '.join(motion)} 0 {cycle} {REPEATS}")
    # The kind with a constant speed that jumps, which needs neither an acceleration nor a jerk limit.
    jumps = random.Random(20261229)
    for i in range(STARTS):
        out.append(f"share-jump-{i} share 4 {share(jumps, 1).split(maxsplit=1)[1]} {REPEATS}")
    return out


def read_cases(text):
    """{id: kind} of the lines that `cases` wrote, {id: samples} of those with a way back, and failures."""
    kinds, samples, failures = {}, {}, []
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        if len(fields) < 2 or fields[1] not in PARTS:
            failures.append(f"case {fields[0]}: no kind of case")
        elif fields[0] in kinds:
            failures.append(f"case {fields[0]}: there twice")
        elif fields[1] == "back" and not (len(fields) == 13 and fields[12].isdecimal() and int(fields[12]) > 0):
            failures.append(f"case {fields[0]}: no number of samples: {line[:80]}")
        else:
            kinds[fields[0]] = fields[1]
            if fields[1] == "back":
                samples[fields[0]] = int(fields[12])
    if not kinds:
        failures.append("no cases")
    return kinds, samples, failures


def read_rows(text):
    """{(id, part): (code, {field: number})} of what the program printed, and failures."""
    rows, failures = {}, []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        if not fields:
            continue
        if len(fields) != 3 + len(FIELDS) or not all(f.isdigit() for f in fields[3:]):
            failures.append(f"row {number}: not a row of the program: {line[:80]}")
            continue
        key = (fields[0], fields[1])
        if key in rows:
            failures.append(f"{fields[0]} {fields[1]}: its row is there twice")
        rows[key] = (fields[2], dict(zip(FIELDS, map(int, fields[3:]))))
    if not rows:
        failures.append("no rows")
    return rows, failures


def check(case_text, row_text, pinned=PINNED):
    """(failures, {part: its rows that ran}) for the cases and the rows of one run."""
    kinds, samples, failures = read_cases(case_text)
    rows, more = read_rows(row_text)
    failures += more
    expected = set()
    ran = {}
    for name, kind in kinds.items():
        first = REFUSED_AS.get(kind)
        refusal = rows.get((name, first)) if first else None
        if refusal and refusal[1]["calls"] == 0 and refusal[0] in CODES - {"ok"}:
            expected.add((name, first))  # the plan or the controller was refused: nothing to measure
            continue
        for part in PARTS[kind]:
            expected.add((name, part))
            if (name, part) not in rows:
                # A part after one that failed is not run: duration before sample, the stop before what follows it.
                before = [rows.get((name, p)) for p in PARTS[kind][:PARTS[kind].index(part)]]
                stopped = any(r and r[0] != "ok" for r in before) and kind in ("brake", "sample")
                if stopped:
                    expected.discard((name, part))
                    continue
                failures.append(f"{name} {part}: no row")
                continue
            code, n = rows[(name, part)]
            ran.setdefault(part, []).append((name, code, n))
            if code not in CODES:
                failures.append(f"{name} {part}: {code}")
            if n["calls"] == 0 and part in MAY_REFUSE and code != "ok":
                continue  # the loop refused the request before a cycle followed
            if n["calls"] == 0:
                failures.append(f"{name} {part}: no call was made")
            if part in BACK:
                calls = (3 if part.startswith("group-") else 1)*(1 if part.endswith("duration") else samples[name])
                if n["calls"] != calls:
                    failures.append(f"{name} {part}: {n['calls']} calls, not {calls}")
            if part in FREE and (n["allocations"] or n["most"]):
                failures.append(f"{name} {part}: {n['allocations']} requests for memory in {n['calls']} calls, "
                                f"{n['most']} in one")
            most_tried, most_limbs = (MOST_TRIED_SHARED, MOST_LIMBS_SHARED) if part in SHARED else (MOST_TRIED, MOST_LIMBS_SHARED if part in TIMED else MOST_LIMBS)
            if part in COUNTED and n["tried"] > most_tried:
                failures.append(f"{name} {part}: {n['tried']} words tried in one cycle, over {most_tried}")
            if part in COUNTED and n["limbs"] > most_limbs:
                failures.append(f"{name} {part}: an exact number of {n['limbs']} limbs, over {most_limbs}")
            most_steps = MOST_STEPS.get(part, 0) + (WAY_BACK if name.startswith("outside-") and part != "stop" else 0)
            if part in MOST_STEPS and n["steps"] > most_steps:
                failures.append(f"{name} {part}: {n['steps']} steps in one call, over {most_steps}")
            if part == "stop" and n["tried"] > MOST_TRIED_STOP:
                failures.append(f"{name} {part}: {n['tried']} words tried in one stop, over {MOST_TRIED_STOP}")
            if part == "vector" and n["allocations"] < 1:
                failures.append(f"{name} {part}: a request for memory was not counted")
            if n["worst"] < n["usual"]:
                failures.append(f"{name} {part}: the worst time is under the usual one")
    for (name, part), steps in pinned.items():
        code, n = rows.get((name, part), ("", {"calls": 0}))
        if n["calls"] == 0:
            failures.append(f"{name} {part}: this fixed case did not run, so its exact steps were not tested")
        elif code != "ok":
            failures.append(f"{name} {part}: {code}, but this fixed case has an answer")
        elif n["steps"] != steps:
            failures.append(f"{name} {part}: {n['steps']} steps in one call, not {steps}: a count was lost or added")
    failures += [f"{name} {part}: this fixed case was not answered" for name, part in ((LED, part) for part in BACK) if rows.get((name, part), ("",))[0] != "ok"]
    failures += [f"{name} {part}: a row that no case asked for" for name, part in rows if (name, part) not in expected]
    for part in sorted({p for parts in PARTS.values() for p in parts}):
        if not any(code == "ok" for _, code, _ in ran.get(part, [])):
            failures.append(f"{part}: no case in which every call succeeded")
    for part in ("follow", "stop"):
        if not any(n["tried"] for _, _, n in ran.get(part, [])):
            failures.append(f"{part}: no call reported a word tried, so the counts were not tested")
    for part in sorted(MOST_STEPS):
        if not any(n["steps"] for _, _, n in ran.get(part, [])):
            failures.append(f"{part}: no call reported a step, so the steps were not tested")
    for part in sorted(COUNTED):
        if not any(n["exact"] for _, _, n in ran.get(part, [])):
            failures.append(f"{part}: no counted cycle reported an exact number, so the exact numbers were not tested")
    accepted = {name for part in ("sample", "share") for name, code, _ in ran.get(part, []) if code == "ok"}
    kinds_of = {}
    for line in case_text.splitlines():
        fields = line.split()
        if len(fields) > 2 and fields[1] in ("words", "share"):
            kinds_of.setdefault((fields[1], fields[2]), set()).add(fields[0])
    for (kind, which), names in sorted(kinds_of.items()):
        if not names & accepted:
            failures.append(f"{kind} of kind {which}: no case was answered")
    if not any(n["exact"] for name, _, n in ran.get("share", []) if name.startswith(STARTED)):
        failures.append("share: no shared motion was sampled at its start on exact numbers")
    return failures, ran


def summary(ran):
    """A table of the rows by part: what was run, what it asked of the allocator, the counts and the times."""
    lines = ["| Part | Cases | Calls | Requests for memory | Most in one call | Most words tried in a cycle | "
             "Longest exact number, limbs | Counted cycles on exact numbers | Most steps in a call | Usual time, ns | Worst time, ns |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for part in ("follow", "after", *TIMED, "joints", "group", "joints-timed", "group-timed", "share", "share_jerk", "cycle", "ended", "sample", "jerk", "duration", *BACK, "stop", "plan", "vector"):
        found = [n for _, _, n in ran.get(part, [])]
        if not found:
            continue
        counted = part in COUNTED
        lines.append(
            f"| `{part}` | {len(found)} | {sum(n['calls'] for n in found)} | {sum(n['allocations'] for n in found)} "
            f"| {max(n['most'] for n in found)} | {max(n['tried'] for n in found) if counted or part == 'stop' else ''} "
            f"| {max(n['limbs'] for n in found) if counted else ''} "
            f"| {sum(n['exact'] for n in found) if counted else ''} "
            f"| {max(n['steps'] for n in found) if part in MOST_STEPS else ''} "
            f"| {statistics.median(n['usual'] for n in found):.0f} | {max(n['worst'] for n in found)} |")
    return "\n".join(lines)


def main(argv):
    if len(argv) == 2 and argv[1] == "cases":
        print("\n".join(cases()))
        return 0
    if len(argv) == 4 and argv[1] == "check":
        failures, ran = check(Path(argv[2]).read_text(), Path(argv[3]).read_text())
        for failure in failures[:40]:
            print("FAIL", failure)
        print(summary(ran))
        slowest = sorted(((n["worst"], name, part) for part, found in ran.items() if part in FREE
                          for name, _, n in found), reverse=True)[:5]
        for worst, name, part in slowest:
            print(f"slowest: {worst} ns, {part} of {name}")
        print(f"{len(failures)} failures")
        return 1 if failures else 0
    if len(argv) == 4 and argv[1] == "exact":
        rows, failures = read_rows(Path(argv[3]).read_text())
        reached = {name for (name, part), (_, n) in rows.items() if part in COUNTED and n["exact"]}
        lines = [line for line in Path(argv[2]).read_text().splitlines() if line.split() and line.split()[0] in reached]
        print("\n".join(lines))
        return 1 if failures or not lines else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
