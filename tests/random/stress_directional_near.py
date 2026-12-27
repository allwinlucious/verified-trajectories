"""The rule next to a jump of the least time, for rattle/position_jerk_directional (spec/motion.md,
"a target next to a jump").

    python tests/random/stress_directional_near.py rule SEED N [wide|slow|tight|edge|crest|huge]
        no program: is the contract's test `jumps` (ported in the checker) true at every listed place of the table
        where the least time jumps, on the side of the jump, and does the least time jump wherever both say so.
        Fails too if no such jump was among the ends
    python tests/random/stress_directional_near.py cases SEED N [KIND] > CASES
        targets 1 to 20 binary64 numbers beyond the end of a motion with one ramp each way (ids n...) or beyond a
        crest (ids c...), and that end itself
    python tests/random/stress_directional_near.py check CASES RESULTS
        every row is what the spec allows, and wherever the spec allows the short motion for a target beyond the end,
        the row is that motion, beyond a crest as beyond the other motions. A program without the rule answers these
        targets with the detour and fails here, and so does one whose rule does not list crests. Fails too if the
        cases have crests and no target beyond one got the short motion.

`huge` has moves that take 1e-4 s to 1 s under limits of 999999999 for the speed and both accelerations, with a jerk
limit of 1: the kind of input on which an allowance relative to a limit lets wrong rows pass. The other kinds are those
of stress_directional_jumps.py; `crest` has a crest of three ramps between every pair of states. The end of a motion is located in fractions with the contract's own test: the number e
and its neighbour x with `jumps x e`. Exit code 1 on any difference."""
import math
import random
import struct
import sys
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_position_jerk_directional as checker
import parallel
import stress_directional_jumps as table
from rowcheck import read_answers

BIG = 999999999.0
STEPS = (1, 2, 3, 6, 12, 20)
GAIN = 1 + 2.0**-10
CRESTS = "# kind crest"          # in a file of `cases` of that kind: `check` asks it for a short answer beyond a crest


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
    """Every end of a two-ramp motion of the table and of every other crest, both ways: (case, motion, way, whether a
    crest ends there on that side, what was found, the least times there). Found is (e, x, the kind that `jumps x e`
    names or None): by `jumps` within 64 numbers of the end as the table computes it, or else by the least time, where
    that jumps within 1e-9 of the end; None where neither finds anything."""
    pairs = [(f"pair {i} of kind {kind}", *random_case(rng, kind)) for i in range(count)]
    for found in parallel.each(ends_of, pairs, chunk=1):
        yield from found


def ends_of(_, case, motions, tops):
    """`ends` of one pair of states."""
    out = []
    state = tuple(map(Q, case[1:]))
    same = lambda t, r: abs(t["D"] - r["D"]) < 1e-9 * max(1e-12, abs(r["D"]))
    # A crest of three ramps is a motion of its own, with a jump on its one side.
    alone = [dict(T=t["T"], D=t["D"], sides="", place="a crest" + (", held" if t["held"] else ""))
             for t in tops if not any(same(t, r) for r in motions)]
    for r in motions + alone:
        if r["T"] <= 0:
            continue
        crest = [t["side"] for t in tops if same(t, r)]
        for way, name in ((1, "up"), (-1, "down")):
            found = end_word(case, r["D"], way)
            if not found:
                step = 1e-9 * max(abs(r["D"]), 1e-3 * r["T"]**3)
                near, far = r["D"] - way * step, r["D"] + way * step
                if least(case, near) <= r["T"] * (1 + 1e-6) and least(case, far) >= GAIN * r["T"]:
                    e, x = jump_word(case, near, far, r["T"] * (1 + 1e-6))
                    found = e, x, checker.spec_jumps(Q(x), Q(e), state)
            times = (least(case, found[0]), least(case, found[1])) if found else None
            out.append((case, r, name, name in crest, found, times))
    return out


def rule(seed, count, kind):
    rng = random.Random(seed)
    counts, wrong = {}, 0
    for case, r, way, crest, found, times in ends(rng, count, kind):
        # The table says that the least time jumps here: by the row of the two-ramp motion, or by that of a crest.
        said = way in r["sides"] or crest
        told = "table: " + ("a jump" if said else "none") + (", at a crest" if crest else "")
        if not found:
            key = ("not listed", "no jump within 1e-9", told)
            good = not said or r["sides"] == "updown"
            # A single ramp of one sign ends at a displacement that is seldom a binary64 number: every number next
            # to it takes the detour, and there is nothing to list.
        else:
            # `jumps` only names the motion: the same motion, read in the other direction, can be listed on the side
            # where quicker motions get further, and there the least time does not jump (the contract asks for the
            # jump separately, `Slower`). Where the least time does jump, the motion must be listed, a crest too,
            # and the table must say so.
            hidden = times[0] < r["T"] * (1 - 1e-6)
            beside = times[0] > r["T"] * (1 + 1e-6)     # the end lies strictly between e and x, and e is a detour too
            jump = times[1] >= GAIN * times[0]
            good = hidden or beside or (jump == said and (found[2] is not None or not jump))
            key = (found[2] or "not listed", "hidden" if hidden else "both neighbours are detours" if beside else "a jump" if jump else "no jump", told)
        wrong += not good
        counts[key] = counts.get(key, 0) + 1
        if not good:
            print("DIFFERENCE", key, way, case, r, found, times, flush=True)
    for key in sorted(counts):
        print(counts[key], *key, sep=" | ")
    # The ends at which all three say that the least time jumps: without one, nothing was compared. The kind `crest` is
    # there for the jumps beyond crests, so it asks for one of those.
    least_told = "table: a jump, at a crest" if kind == "crest" else "table: a jump"
    tested = sum(n for key, n in counts.items() if key[0] != "not listed" and key[1] == "a jump" and key[2].startswith(least_told))
    print(f"{count} pairs of states ({kind}), {wrong} differences between `jumps`, the table and the least time"
          + ("" if tested else "; NO JUMP WAS TESTED" + (" AT A CREST" if kind == "crest" else "")))
    return wrong or not tested


def cases(seed, count, kind):
    rng = random.Random(seed)
    print("# id pjdirectional D v0 a0 vf af v_min v_max a_min a_max J")
    if kind == "crest":
        print(CRESTS)
    index = 0
    for case, r, way, crest, found, times in ends(rng, count, kind):
        if not found or times[1] < GAIN * times[0] or found[0] == 0.0:
            continue
        index += 1
        e, x, listed = found
        tag = "c" if crest or (listed or "").startswith("a crest") else "n"     # c: a crest ends there
        print(f"{tag}{index:05d}_e {checker.KIND} {checker.to_text((e,) + case[1:])}")
        d = e
        for k in range(1, max(STEPS) + 1):
            d = math.nextafter(d, math.inf if way == "up" else -math.inf)
            if k in STEPS:
                print(f"{tag}{index:05d}_d{k} {checker.KIND} {checker.to_text((d,) + case[1:])}")
    return 0


def judged(name, case, words, at_end):
    """What is wrong with a row or None; and for a target beyond an end, whether the spec allows the row of the end
    `at_end` for it, with the reason where it does not. None for the end itself and where the end has no motion."""
    try:
        checker.check_line(case, words)
    except (ValueError, ArithmeticError) as error:
        return str(error), None, None
    if name.partition("_")[2] == "e" or at_end[0] != "ok":
        return None, None, None
    exact = tuple(map(Q, case))
    row = tuple(map(Q, map(float, at_end[1:])))
    try:
        time = checker.replay(exact, row, tested=False)
        checker.nearby(exact, row, time, checker.least_time(exact))
    except ValueError as error:
        return None, False, str(error)
    return None, True, None


def check(case_path, result_path):
    inputs = checker.read_cases(case_path)
    with open(case_path) as stream:
        crests = CRESTS + "\n" in stream.read()
    results = read_answers(result_path, inputs, 8)
    failures, by_step, reasons = 0, {}, {}
    totals = {"n": [0, 0], "c": [0, 0]}     # the short motion and the detour, beyond the other motions and beyond a crest
    requests = [(name, case, results[name], results.get(name.partition("_")[0] + "_e")) for name, case in inputs.items()]
    for (name, case, words, at_end), (wrong, allowed, refused) in zip(requests, parallel.each(judged, requests)):
        if wrong:
            failures += 1
            print(f"FAIL {name}: {wrong}\n     {checker.to_text(case)}\n     {' '.join(words)}", flush=True)
            continue
        step = name.partition("_")[2]
        if allowed is None:
            continue
        if refused:
            reasons[refused] = reasons.get(refused, 0) + 1
        same = words == at_end
        seen = by_step.setdefault(step, [0, 0, 0])
        seen[0 if same else 1 if allowed else 2] += 1
        if allowed and not same:
            failures += 1
            print(f"FAIL {name}: the spec allows the short motion, and the answer is another\n     {checker.to_text(case)}\n"
                  f"     {' '.join(words)}\n     {' '.join(at_end)}", flush=True)
        totals[name[0]][0 if same else 1] += 1
    for step in sorted(by_step, key=lambda s: int(s[1:])):
        a, b, c = by_step[step]
        print(f"{step[1:]:>3} numbers beyond the end: {a} the short motion, {c} the detour where the spec allows no other, {b} the detour where it allows the short motion")
    print(f"beyond a crest: {totals['c'][0]} targets answered with the short motion, {totals['c'][1]} with the detour")
    for reason in sorted(reasons, key=reasons.get, reverse=True):
        print(f"  not allowed, {reasons[reason]} times: {reason[:150]}")
    short, detour = (totals["n"][i] + totals["c"][i] for i in (0, 1))
    missing = ("" if short else "; NO TARGET WAS ANSWERED WITH THE SHORT MOTION") + (
        "; NO TARGET BEYOND A CREST WAS ANSWERED WITH THE SHORT MOTION" if (crests or sum(totals["c"])) and not totals["c"][0] else "")
    print(f"{len(inputs)} cases: {short} targets answered with the short motion, {detour} with the detour; {failures} failures" + missing)
    return failures + bool(missing)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        sys.exit(1 if check(sys.argv[2], sys.argv[3]) else 0)
    seed, count = int(sys.argv[2]), int(sys.argv[3])
    kind = sys.argv[4] if len(sys.argv) > 4 else "wide"
    sys.exit(1 if {"rule": rule, "cases": cases}[sys.argv[1]](seed, count, kind) else 0)
