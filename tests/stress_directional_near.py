"""The rule next to a jump of the least time, for rattle/position_jerk_directional (spec/position-jerk-directional-1dof.md,
*Near a jump of the least time*).

    python tests/stress_directional_near.py rule SEED N [wide|slow|tight|edge|huge]
        no program: is the contract's test `jumps` (ported in the checker) true at every listed place of the table
        where the least time jumps, on the side of the jump, and does the least time jump wherever both say so.
        Fails too if no such jump was among the ends
    python tests/stress_directional_near.py cases SEED N [KIND] > CASES
        targets 1 to 20 binary64 numbers beyond the end of a listed motion (ids n...) or beyond a crest (ids c...),
        and that end itself
    python tests/stress_directional_near.py check CASES RESULTS
        every row is what the spec allows, and wherever the spec allows the short motion for a target beyond the end,
        the row is that motion. A program without the rule answers these targets with the detour and fails here.
        Beyond a crest the row is the detour.

`huge` has moves that take 1e-4 s to 1 s under limits of 999999999 for the speed and both accelerations, with a jerk
limit of 1: the kind of input on which an allowance relative to a limit lets wrong rows pass. The other kinds are those
of stress_directional_jumps.py. The end of a motion is located in fractions with the contract's own test: the number e
and its neighbour x with `jumps x e`. Exit code 1 on any difference."""
import math
import random
import struct
import sys
from fractions import Fraction as Q

import check_position_jerk_directional as checker
import stress_directional_jumps as table
from rowcheck import read_answers

BIG = 999999999.0
STEPS = (1, 2, 3, 6, 12, 20)
GAIN = 1 + 2.0**-10


def random_case(rng, kind):
    """A case, and the motions and crests of the table for it. For `huge` the table is read on states of ordinary size
    and scaled by a power of two, which is exact: times s, accelerations s, speeds s^2, distances s^3."""
    if kind != "huge":
        case = table.random_case(rng, kind)
        return case, table.ramp_motions(case), table.crests(case)
    while True:
        _, u, b, w, f, *_ = table.random_case(rng, rng.choice(("slow", "edge")))
        base = (0.0, u, b, w, f, -BIG, BIG, -BIG, BIG, 1.0)
        s = 2.0 ** -rng.randrange(1, 14)
        case = (0.0, u*s*s, b*s, w*s*s, f*s, -BIG, BIG, -BIG, BIG, 1.0)
        if checker.valid(base) and checker.valid(case):
            break
    motions, tops = table.ramp_motions(base), table.crests(base)
    for r in motions + tops:
        r["T"], r["D"] = r["T"] * s, r["D"] * s**3
    return case, motions, tops


def least(case, d):
    return float(checker.least_time((Q(d),) + tuple(map(Q, case[1:]))))


def word(x):
    """The place of a binary64 number in their order."""
    bits = struct.unpack("<q", struct.pack("<d", x))[0]
    return bits if bits >= 0 else -(bits & (2**63 - 1))


def number(k):
    return struct.unpack("<d", struct.pack("<q", k if k >= 0 else -k | -2**63))[0]


def end_word(case, near, way):
    """(e, x, kind): the binary64 number e within 64 numbers of `near` and its neighbour x in the direction `way`, +1 or
    -1, for which a listed motion ends between the two with x strictly beyond it, or None."""
    state = tuple(map(Q, case[1:]))
    e = near
    for _ in range(64):
        e = math.nextafter(e, -way * math.inf)
    for _ in range(129):
        x = math.nextafter(e, way * math.inf)
        kind = checker.spec_jumps(Q(x), Q(e), state)
        if kind:
            return e, x, kind
        e = x
    return None


def jump_word(case, near, far, time):
    """(e, x): two neighbouring binary64 numbers between `near` and `far` with a least time of at most `time` for e and
    one longer by 2^-10 for x, found by bisection. `near` takes at most `time`, `far` longer."""
    a, b = word(near), word(far)
    while abs(b - a) > 1:
        mid = (a + b) // 2
        if least(case, number(mid)) <= time:
            a = mid
        else:
            b = mid
    return number(a), number(b)


def ends(rng, count, kind):
    """Every end of a two-ramp motion of the table, both ways: (case, motion, way, whether a crest ends there on that
    side, what was found, the least times there). Found is (e, x, the kind that `jumps x e` names or None): by `jumps`
    within 64 numbers of the end as the table computes it, or else by the least time, where that jumps within 1e-9 of
    the end; None where neither finds anything."""
    for _ in range(count):
        case, motions, tops = random_case(rng, kind)
        state = tuple(map(Q, case[1:]))
        for r in motions:
            if r["T"] <= 0:
                continue
            crest = [t["side"] for t in tops if abs(t["D"] - r["D"]) < 1e-9 * max(1e-12, abs(r["D"]))]
            for way, name in ((1, "up"), (-1, "down")):
                found = end_word(case, r["D"], way)
                if not found:
                    step = 1e-9 * max(abs(r["D"]), 1e-3 * r["T"]**3)
                    near, far = r["D"] - way * step, r["D"] + way * step
                    if least(case, near) <= r["T"] * (1 + 1e-6) and least(case, far) >= GAIN * r["T"]:
                        e, x = jump_word(case, near, far, r["T"] * (1 + 1e-6))
                        found = e, x, checker.spec_jumps(Q(x), Q(e), state)
                yield case, r, name, name in crest, found, (least(case, found[0]), least(case, found[1])) if found else None


def rule(seed, count, kind):
    rng = random.Random(seed)
    counts, wrong = {}, 0
    for case, r, way, crest, found, times in ends(rng, count, kind):
        said = way in r["sides"]
        if not found:
            good, key = True, ("not listed", "no jump within 1e-9", "table: " + ("a jump" if said else "none"))
            good = not said or r["sides"] == "updown" or crest
            # A single ramp of one sign ends at a displacement that is seldom a binary64 number: every number next
            # to it takes the detour, and there is nothing to list.
        else:
            # `jumps` only names the motion: the same motion, read in the other direction, can be listed on the side
            # where quicker motions get further, and there the least time does not jump (the contract asks for the
            # jump separately, `Slower`). Where the least time does jump, the motion must be listed, unless it is a
            # crest, and the table must say so too.
            hidden = times[0] < r["T"] * (1 - 1e-6)
            beside = times[0] > r["T"] * (1 + 1e-6)     # the end lies strictly between e and x, and e is a detour too
            jump = times[1] >= GAIN * times[0]
            good = hidden or beside or crest or (jump == said and (found[2] is not None or not jump))
            key = (found[2] or "not listed", "hidden" if hidden else "both neighbours are detours" if beside else "a jump" if jump else "no jump",
                   "table: " + ("a jump" if said else "none") + (", and a crest" if crest else ""))
        wrong += not good
        counts[key] = counts.get(key, 0) + 1
        if not good:
            print("DIFFERENCE", key, way, case, r, found, times, flush=True)
    for key in sorted(counts):
        print(counts[key], *key, sep=" | ")
    # The ends at which all three say that the least time jumps: without one, nothing was compared.
    tested = sum(n for key, n in counts.items() if key[0] != "not listed" and key[1] == "a jump" and key[2].startswith("table: a jump"))
    print(f"{count} pairs of states ({kind}), {wrong} differences between `jumps`, the table and the least time"
          + ("" if tested else "; NO JUMP WAS TESTED"))
    return wrong or not tested


def cases(seed, count, kind):
    rng = random.Random(seed)
    print("# id pjdirectional D v0 a0 vf af v_min v_max a_min a_max J")
    index = 0
    for case, r, way, crest, found, times in ends(rng, count, kind):
        if not found or times[1] < GAIN * times[0] or found[0] == 0.0:
            continue
        index += 1
        e, x, listed = found
        tag = "n" if listed else "c"        # c: a crest, which the rule does not list
        print(f"{tag}{index:05d}_e {checker.KIND} {checker.to_text((e,) + case[1:])}")
        d = e
        for k in range(1, max(STEPS) + 1):
            d = math.nextafter(d, math.inf if way == "up" else -math.inf)
            if k in STEPS:
                print(f"{tag}{index:05d}_d{k} {checker.KIND} {checker.to_text((d,) + case[1:])}")
    return 0


def check(case_path, result_path):
    inputs = checker.read_cases(case_path)
    results = read_answers(result_path, inputs, 8)
    failures, short, detour, by_step, reasons, crests = 0, 0, 0, {}, {}, [0, 0]
    for name, case in inputs.items():
        try:
            checker.check_line(case, results[name])
        except (ValueError, ArithmeticError) as error:
            failures += 1
            print(f"FAIL {name}: {error}\n     {checker.to_text(case)}\n     {' '.join(results[name])}", flush=True)
            continue
        base, _, step = name.partition("_")
        if step == "e":
            continue
        at_end = results[base + "_e"]
        if at_end[0] != "ok":
            continue
        exact = tuple(map(Q, case))
        row = tuple(map(Q, map(float, at_end[1:])))
        try:
            time = checker.replay(exact, row, tested=False)
            checker.nearby(exact, row, time, checker.least_time(exact))
            allowed = True
        except ValueError as error:
            allowed = False
            reasons[str(error)] = reasons.get(str(error), 0) + 1
        same = results[name] == at_end
        if name.startswith("c"):
            crests[0 if same else 1] += 1
            if allowed or same:
                failures += 1
                print(f"FAIL {name}: the short motion at a crest, which the rule does not list\n     {checker.to_text(case)}", flush=True)
            continue
        seen = by_step.setdefault(step, [0, 0, 0])
        seen[0 if same else 1 if allowed else 2] += 1
        if allowed and not same:
            failures += 1
            print(f"FAIL {name}: the spec allows the short motion, and the answer is another\n     {checker.to_text(case)}\n"
                  f"     {' '.join(results[name])}\n     {' '.join(at_end)}", flush=True)
        short += same
        detour += not same
    for step in sorted(by_step, key=lambda s: int(s[1:])):
        a, b, c = by_step[step]
        print(f"{step[1:]:>3} numbers beyond the end: {a} the short motion, {c} the detour where the spec allows no other, {b} the detour where it allows the short motion")
    print(f"beyond a crest, which the rule does not list: {crests[1]} targets answered with the detour, {crests[0]} with the short motion")
    for reason in sorted(reasons, key=reasons.get, reverse=True):
        print(f"  not allowed, {reasons[reason]} times: {reason[:150]}")
    require_some = short > 0
    print(f"{len(inputs)} cases: {short} targets answered with the short motion, {detour} with the detour; {failures} failures"
          + ("" if require_some else "; NO TARGET WAS ANSWERED WITH THE SHORT MOTION"))
    return failures + (not require_some)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        sys.exit(1 if check(sys.argv[2], sys.argv[3]) else 0)
    seed, count = int(sys.argv[2]), int(sys.argv[3])
    kind = sys.argv[4] if len(sys.argv) > 4 else "wide"
    sys.exit(1 if {"rule": rule, "cases": cases}[sys.argv[1]](seed, count, kind) else 0)
