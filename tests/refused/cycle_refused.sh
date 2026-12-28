#!/bin/bash
# The contracts of a following cycle in rattle/motion, and of the test in its raise.rt, against wrong programs: tests/refused/cycle_refused.sh
# At the end, the same for the searches and the check of a limit of rattle/ramps, the clocks of rattle/joint_modes and rattle/outside_joints, two answers of
# rattle/velocity and the searches of rattle/fixed_duration_state.
#
# Each "refused" trial changes the body of one function, or one bound, to something for which a named clause is
# false, and expects the proofs of the package to fail at that clause. A proof that fails is not by itself a proof
# that none exists: the reason why the clause is false is given with each trial.
# Each "accepted" trial is a body that the contracts ACCEPT: kept to show what they do not say.
#
# The changes are made in a copy of rattle/ in build/refused/cycle (tests/refused/on_a_copy.sh), never in the sources that are checked out.
# BAZEL is the command to use, "bazel" if unset; OPTIONS holds the options for all its commands and
# BUILD_OPTIONS those that only a build takes. Needs python3.
set -uo pipefail
. "$(dirname "$0")/on_a_copy.sh"
work_on_a_copy cycle motion
failures=0 trials=0

trial_run() {
  $bazel run ${OPTIONS:-} ${BUILD_OPTIONS:-} "//$package:$package.dev" > "$keep/log" 2>&1 9>&-
}

# change FILE OLD NEW: replaces OLD, which must occur exactly once.
change() {
  python3 - "$package/$1" "$2" "$3" <<'PY'
import sys
path, old, new = sys.argv[1:]
text = open(path).read()
if text.count(old) != 1:
    sys.exit(f"{path}: the text to change occurs {text.count(old)} times, not once: {old!r}")
open(path, "w").write(text.replace(old, new))
PY
}

# without FILE NAME...: takes the answers of these goals out of a file of proofs.
without() {
  python3 - "$package/$1" "${@:2}" <<'PY'
import re, sys
path, names = sys.argv[1], sys.argv[2:]
text = open(path).read()
for name in names:
    text, found = re.subn(rf"(?ms)^pub {re.escape(name)} .*?(?=^\S(?!{re.escape(name[1:])} )|\Z)", "", text)
    if found != 1:
        sys.exit(f"{path}: {found} answers of {name}, not one")
open(path, "w").write(text)
PY
}

# The goals that the last run failed at, from its errors alone: those that an error lists as not proved, and those whose answer in proofs/ an
# error is in. None if any error is of another kind than a wrong program causes: a parse error, for one, takes all answers of its file away, and
# then their goals are listed as not proved. An answer that names a fact which the changed program no longer has counts as failed.
failed_goals() {
  python3 - "$keep/log" <<'PY'
import re, sys
KINDS = re.compile(r"""error:\ (?:
    `[\w-]+`\ has\ goals\ that\ its\ tactic\ doesn't\ prove\n
  | (?:computed\ as\ far\ as\ they\ go|as\ printed),\ the\ two\ types\ (?:differ\ only|first\ differ)\ where\b
  | expected\ type\ `[^\n]*`,\ but\ this\ has\ type\ `
  | [^\n]*`omega`:\ the\ goal\ does\ not\ follow\ from\ what\ it\ read
  | [^\n]*`grind_qf`\ finds\ no\ proof
  | record\ `Rattle\.\w+\.crate\.needs\.[\w-]+-known-\d+`\ has\ no\ field\ `
  | `record\ \{[^\n]*\n(?:[^\n]*\n)*\ +has\ no\ field\ `
  | module\ `Rattle\.\w+\.crate\.needs`\ has\ no\ `[\w-]+-goal`
)""", re.X)
names = set()
for part in re.split(r"(?m)^(?=(?:error|warning): |found \d+ error)", open(sys.argv[1]).read()):
    if not part.startswith("error: "):
        continue
    if not KINDS.match(part):
        sys.exit("not an error of a wrong program: " + part.split("\n")[0])
    open_goals = re.match(r"error: `([\w-]+)` has goals that its tactic doesn't prove\n", part)
    if open_goals:
        names.update(f"{open_goals[1]}-{goal}" for goal in re.findall(r"(?m)^    goal ([\w-]+), line \d+ : ", part))
        continue
    place = re.search(r"(?m)^ *--> (\S+?):(\d+):", part)  # the first is where the error is, others are where it points to
    if place and re.fullmatch(r"\w+/proofs/\w+\.antt", place[1]):
        above = open(place[1]).read().split("\n")[:int(place[2])]
        starts = [row for row in above if re.match(r"\S", row) and not row.startswith("unfolding ")]
        answer = re.match(r"(?:pub )?([a-z]\w*-[\w-]+) ", starts[-1]) if starts else None
        if answer:
            names.add(answer[1])
print(" ".join(sorted(names)))
PY
}

# refused NAME CLAUSE FILE OLD NEW: the changed package must fail at a goal whose name contains CLAUSE.
refused() {
  trials=$((trials + 1))
  if ! change "$3" "$4" "$5"; then failures=$((failures + 1)); restore; return; fi
  if trial_run; then
    echo "FAIL $1: accepted"; failures=$((failures + 1))
  else
    goals=$(failed_goals)
    if ! grep -q "found [0-9]* error" "$keep/log"; then
      echo "FAIL $1: the run failed without an answer of the prover:"; tail -n 15 "$keep/log"; failures=$((failures + 1))
    elif [[ "$goals" != *"$2"* ]]; then
      echo "FAIL $1: failed at [$goals], not at $2:"; tail -n 15 "$keep/log"; failures=$((failures + 1))
    else
      echo "refused: $1"; echo "    at $goals"
    fi
  fi
  restore
}

# next_package NAME: the trials from here on change this package.
next_package() {
  package=$1
  rm -rf "$keep/src" "$keep/proofs"
  cp -R "$package/src" "$package/proofs" "$keep"
  accepted "$package as it is"
}

# accepted NAME: the package as changed before the call must pass.
accepted() {
  trials=$((trials + 1))
  if trial_run; then echo "accepted, as the spec says: $1"
  else echo "FAIL $1: refused:"; tail -n 15 "$keep/log"; failures=$((failures + 1)); fi
  restore
}

accepted "the package as it is"

# ---- The counts of the searches. `count` gives the number that a search returns as specs.probes of the word returned.
refused "an exact search that does not add one per word" "sample-search-returns-clause-count" src/sample.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
refused "an exact search that adds two per word" "sample-search-returns-clause-count" src/sample.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1 + 2)"
refused "a search on enclosures that does not add one per word" "near-below-returns-clause-count" src/near.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
refused "a search of plan on the numbers of the heap that does not add one per word" "plan-search-returns-clause-count" src/plan.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
# Where a comparison is not known the search ends on a word that it tried. `stopped` gives the count as specs.stops of
# some word, which is never 0. See the accepted trial at the end for what it does not say.
refused "a search on enclosures that does not count the word that it could not place" \
  "near-below-returns-in-None-clause-stopped" src/near.rt \
  "        None => return (None, 1)," "        None => return (None, 0),"
# 88 words occur for the bracket up to the word of +∞ (tests/checks/search_probes.py), so 87 is false.
refused "a bound of 87 words for every bracket" "sample-search-returns-clause-most" src/sample.rt \
  "    ensures most { result.1 ≤ 100 }
    ensures steps { work.new ≤ work.old + (result.1 * (38 * (y.now.2 + y.now.3) + (m.now.2 + m.now.3) + 174) + 1) }
    ensures least { specs.counted work.old result.1 ≤ work.new }
{
    *work = work.saturating_add(1);
    if hi == lo + 1 {
        return (lo, 0);" "    ensures most { result.1 ≤ 87 }
    ensures steps { work.new ≤ work.old + (result.1 * (38 * (y.now.2 + y.now.3) + (m.now.2 + m.now.3) + 174) + 1) }
    ensures least { specs.counted work.old result.1 ≤ work.new }
{
    *work = work.saturating_add(1);
    if hi == lo + 1 {
        return (lo, 0);"
# `exact` gives both results of `probe` as the rule of ramps/specs/Search.antt.
refused "a step that grows fourfold" "sample-probe-returns" src/sample.rt \
  "{ step * 8 } else { step }" "{ step * 4 } else { step }"

# ---- The answers of a cycle on enclosures. No clause has an allowance: the time is the exact product.
# The rounded product is another time than count · cycle for most counts.
refused "a cycle at the rounded time" "near-state_at-returns" src/near.rt \
  "    given(tr, &moment(count, bits))" \
  "    given(tr, &decode(((count as f64) * cycle).to_bits()))"
# At count 0 the time is 0 whatever the sign of the cycle time, and SampledCycle allows no state for a
# negative one.
refused "a cycle that takes a negative cycle time" "near-state_at-returns" src/near.rt \
  "    match at_most(&zero(), &decode(bits)) {
        Some(true) => {}
        _ => return (None, 0),
    }
    given(tr, &moment(count, bits))" "    given(tr, &moment(count, bits))"
# A motion whose last phase is not empty has not ended when the first six are over.
refused "an end that leaves out the last phase" "near-ended-returns" src/near.rt \
  "    at_most(&t6, &left)
}" "    at_most(&t5, &left)
}"
# Where the enclosures do not tell, the motion may still be underway.
refused "an end that says yes where the enclosures do not tell" "cycles-ended_counted-returns" src/cycles.rt \
  "    at_most(&total, &left, work)
}" "    let _ = at_most(&total, &left, work);
    true
}"
# The state at the start is not the state at count · cycle: a cycle that stands still.
refused "an exact cycle that stands still at the start" "cycles-read" src/cycles.rt \
  "    moment(&mut time, count, bits, &mut s1, &mut s2, work);" "    moment(&mut time, 0, bits, &mut s1, &mut s2, work);"
# The exact numbers are written into numbers that the caller lends. The scale of the position, 6 j², written
# into the number that the search then takes as its scratch space, leaves the scale of the acceleration, 1,
# where the search reads it.
refused "an exact cycle that writes the scale of the position into the wrong number" "cycles-" src/cycles.rt \
  "    set_times(&mut y, s2, s1, work);" "    set_times(&mut m, s2, s1, work);"

# ---- The duration, on enclosures first. Its published clause `exact` (specs.Lasts) has no allowance either.
# A motion whose last phase is not empty lasts longer than its first six phases.
refused "a duration on enclosures that leaves out the last phase" "near-spanned-returns" src/near.rt \
  "    Some((j, t6))" "    Some((j, t5))"
# The float guess is the quotient of the leading bits, not the quotient rounded toward zero.
refused "a duration that is the guess, without the search" "near-lasts-returns" src/near.rt \
  "    let found = toward(sum, &j, 0);
    match found.0 {" \
  "    let found = (Some(crate::guess::quotient(lead(&sum), lead(&j))), 0);
    match found.0 {"
# Lasts allows no duration for a scale that is not positive: those words are no trajectory.
refused "a duration for a scale that is not positive" "near-spanned-returns" src/near.rt \
  "    let j = decode(tr.j);
    if at_most(&j, &zero())? {
        return None;
    }
    let t0 = phase(tr, &j, 0)?.0;" "    let j = decode(tr.j);
    let t0 = phase(tr, &j, 0)?.0;"
# Where the enclosures do not tell, the motion still lasts as long as it lasts.
refused "an exact duration of zero where the enclosures do not tell" "sample-lasting-returns" src/sample.rt \
  "        Some(x) => (Ok(f64::from_bits(x)), before + found.1)," \
  "        Some(_) => (Ok(0.0), before + found.1),"
refused "an exact sum of phase lengths that takes the sixth phase twice and leaves out the last" "sample-summed-returns" src/sample.rt \
  "    phase(&mut len, &mut acc, tr, 6, &mut s0, &mut s1, &mut s2, &mut s3, work);" \
  "    phase(&mut len, &mut acc, tr, 5, &mut s0, &mut s1, &mut s2, &mut s3, work);"

# ---- The counts of a cycle from below. `passes` asks for a step for each word reported and for each of the seven phases.
refused "a counted cycle that reports 0 for everything" "cycles-sample_cycle_counted-returns-clause-passes" src/cycles.rt \
  "    (state, tried, longest, work)" "    (state, 0, 0, 0)"

# ---- What is no trajectory. `sample` refuses words with a phase of negative length (specs.Proper).
refused "a sample that takes words with a phase of negative length" "sample-wellformed-returns" src/sample.rt \
  "    tr.j == 0 || tr.j >= SIGN || forward(tr)" "    let _ = forward(tr);
    true"

# ---- What the bounds of the counted cycle do not say. `most` and `limbs` say "at most": they bind the numbers
# from above only, and `passes` binds the steps from below only as far as the words reported. That the numbers are the work is
# read from the bodies (docs/determinism-and-running-time.md).
change src/cycles.rt "    (state, tried, longest, work)" "    (state, 0, 0, 7)" || failures=$((failures + 1))
accepted "a counted cycle that reports 0 words, a length of 0 and 7 steps"
change src/cycles.rt "    let tried = before + got_a.1 + got_v.1 + got_p.1;" \
  "    let tried = before + got_v.1 + got_p.1;" || failures=$((failures + 1))
accepted "an exact cycle that leaves out the words of one search"

# `stopped` names no word: the comparison claims nothing where it does not tell. A search that gave up after 20 words
# may report the way to its first word, 1.
change src/near.rt "    (rest.0, rest.1 + 1)" "    match rest.0 {
        Some(r) => (Some(r), rest.1 + 1),
        None => (None, 1),
    }" || failures=$((failures + 1))
without proofs/Counting.antt near-below-returns-clause-probes near-below-returns-clause-count \
  near-below-returns-clause-stopped || failures=$((failures + 1))
without proofs/EnclosedGoals.antt near-below-returns || failures=$((failures + 1))
cp "$root/tests/refused/Undercount.antt" "$package/proofs/Undercount.antt"
sed -i 's/^pub mod Counting$/pub mod Undercount\npub mod Counting/' "$package/proofs/Lib.antt"
sed -i 's/^from Rattle.ramps.specs.Search use Fits, left, probe, probes, stops, stride$/from Rattle.motion.crate.proofs.Undercount use near-below-returns-clause-probes\n&/' \
  "$package/proofs/Counting.antt"
accepted "a search on enclosures that reports 1 wherever it stops without a word"

# ---- The way into the planner in floating point (src/checked.rt). Its contract says what the words that it gives are, so that `plan` may hand them on.
refused "an answer of the fast planner with the direction turned round" "checked-try_jerk-returns" src/checked.rt \
  "    *near = q.near;
    let flip: u32 = if q.down { 1 } else { 0 };
    let tr = Trajectory {
        row: 3" "    *near = q.near;
    let flip: u32 = if q.down { 0 } else { 1 };
    let tr = Trajectory {
        row: 3"
refused "an answer of the fast planner with its two peaks exchanged" "checked-try_jerk-returns" src/checked.rt \
  "w0: q.words.p.to_bits(), w1: q.words.z.to_bits()" "w0: q.words.z.to_bits(), w1: q.words.p.to_bits()"
refused "the fast planner asked for the start as the target" "checked-try_plain-returns" src/checked.rt \
  "    let Some(q) = way::plain(&start, &target, &limits)" "    let Some(q) = way::plain(&start, &start, &limits)"
# A limit above 999999999 can count as 1e9 or more for a start just past it, which no clause of `plan` admits.
refused "the fast planner asked without a look at the largest limits" "checked-try_jerk-returns" src/checked.rt \
  "    if !clear_jerk(input) {" "    if !clear_plain(input) {"

# ---- The short motion next to a jump (src/checked.rt, src/shortest.rt): `short` asks every answer for it.
next_package motion
refused "no jerk limit: a planner that leaves the detour to the exact solver" "checked-plain-returns" src/checked.rt \
  "if let Some(tr) = shortest::plain(input) {" "if let (Some(tr), true) = (shortest::plain(input), false) {"
refused "with a jerk limit: a planner that leaves the detour to the exact solver" "checked-jerk-returns" src/checked.rt \
  "if let Some((tr, lone)) = shortest::jerk(input) {" "if let (Some((tr, lone)), true) = (shortest::jerk(input), false) {"
refused "no jerk limit: a planner that keeps a detour of the planner in floating point" "checked-try_plain-returns-clause-short" src/checked.rt \
  "w2: q.words.t3.to_bits(), w3: 0, w4: 0,
    };
    Some((tr, q.short))" "w2: q.words.t3.to_bits(), w3: 0, w4: 0,
    };
    Some((tr, true))"
refused "with a jerk limit: a planner that keeps a detour of the planner in floating point" "checked-try_jerk-returns-clause-short" src/checked.rt \
  "w4: q.words.c.to_bits(),
    };
    Some((tr, q.short))" "w4: q.words.c.to_bits(),
    };
    Some((tr, true))"
refused "the exact step without the allowance for a target next to a jump" "shortest-ends_near-returns" src/shortest.rt \
  "at_most(&off, &plus(own, &times(&constant(1, 49), &times(k, o))))" "at_most(&off, own)"
refused "a motion that turns once before the single ramp downwards" "shortest-found-returns" src/shortest.rt \
  "    if single_at(input, speed, acc, true) {
        return Some((true, (opposite(af), af, 0), true));
    }
    if let Some((p, h)) = turn_at(input, speed, acc, false) {
        return Some((false, (p, opposite(af), h), false));
    }
" "    if let Some((p, h)) = turn_at(input, speed, acc, false) {
        return Some((false, (p, opposite(af), h), false));
    }
    if single_at(input, speed, acc, true) {
        return Some((true, (opposite(af), af, 0), true));
    }
"

# ---- The test that lets `plan` leave out the solve under raised limits (src/raise.rt).
next_package motion
# The share of the time that is asked for stands in the program and in the proof, and is changed in both. So these trials fail or pass at
# the arithmetic of `too-late`, and not because the two differ.
share() {
  change proofs/Early.antt "share = 1151796703139985410 //" "share = $1 //" || failures=$((failures + 1))
}
# A motion of a third of the time saves enough, but does not arrive in a quarter of it.
share 288230376151711744
refused "a raise given up because nothing arrives in a quarter of the time" "too-late" src/raise.rt \
  "const SHARE: u64 = 1151796703139985410;" "const SHARE: u64 = 288230376151711744;"
# The solver's row can be shorter than the least time by its rounding, so the bare 1024 / 1025 is not enough.
share 1151796703138937857
refused "a raise given up at the bare share of the time" "too-late" src/raise.rt \
  "const SHARE: u64 = 1151796703139985410;" "const SHARE: u64 = 1151796703138937857;"
# A larger share gives up less often.
share 1151796703139985411
change src/raise.rt "const SHARE: u64 = 1151796703139985410;" "const SHARE: u64 = 1151796703139985411;" || failures=$((failures + 1))
accepted "a raise given up at a share that is larger by 2^-60"
# Next to a sampled state whose limits miss it by a rounding a raise saves most of the time (tests/attacks/late), and both of these give it up.
refused "a raise given up because some motion arrives early enough" "raise-hopeless-returns" src/raise.rt \
  "        Some(late) => late," "        Some(late) => !late,"
refused "a raise given up where the enclosures do not tell" "raise-hopeless-returns" src/raise.rt \
  "        Some(late) => late,
        None => false," "        Some(late) => late,
        None => true,"
# The mirrored row starts and ends at the negated accelerations, so its length would be too small where the acceleration falls.
refused "a length of the held motion that forgets the mirror" "raise-hopeless-returns" src/raise.rt \
  "&if down { near::minus(ends) } else { ends }" "&ends"

# ---- The motion of a joint in a group, in rattle/shared_motion.
next_package shared_motion

# Without a jerk limit the acceleration is that of the phase that begins (specs.coded), as for a joint on its own.
refused "a sample with the acceleration of the phase that ends at a switch" "sample-sped-returns" src/sample.rt \
  "    after(&mut x0, &mut x1, &mut x2, &ps, n, s, &mut u, &mut from, &mut o, ns, nx, nw, nq, k, ll, c, t0, t1, t2, work);
    let code = turning(&ps, n, s, t0, t1, work);" \
  "    let code = after(&mut x0, &mut x1, &mut x2, &ps, n, s, &mut u, &mut from, &mut o, ns, nx, nw, nq, k, ll, c, t0, t1, t2, work);"
refused "a sample with the acceleration from before the motion at time 0" "sample-exact-returns" src/sample.rt \
  "                going(ox, &mut w, &mut q, m, j, t, ns, nx, nw, nq, k, ll, c, t0, t1, t2, work);
" ""
refused "a group motion whose rows are not looked at" "sample-formed_counted-returns" src/sample.rt \
  " && runs(m, work)" ""
refused "a row with a phase of negative length" "sample-fills-returns" src/sample.rt \
  "    if !at_most(zero, &p.0, work) {
        return false;
    }
" ""

# On enclosures a comparison can have no answer, and then the walk has none.
refused "a phase that ends where nobody knows whether it does" "near-pass-returns" src/near.rt \
  "            Some(stops) => stops,
            None => return false," "            Some(stops) => stops,
            None => false,"
# At a switch the rate is that of the phase that begins (specs.coded), while the state stops in the one that ends.
refused "a rate on enclosures of the phase that ends at a switch" "near-pass-returns" src/near.rt \
  "        let goes = match at_most(&zero(), &rest) {
            Some(goes) => goes," "        let goes = match at_most(&rest, &zero()) {
            Some(stops) => !stops,"
refused "a state on enclosures of a walk that has not arrived" "near-levelled-returns" src/near.rt \
  "    if x.done { Some((x.a, x.w, x.d)) } else { None }" "    Some((x.a, x.w, x.d))"
refused "a jerk on enclosures after the end" "near-jolted-returns" src/near.rt \
  "    if at_most(&decode(m.t), t)? || m.kind > 1 {" "    if m.kind > 1 {"
refused "a motion on enclosures whose rows are not looked at" "near-formed-returns" src/near.rt \
  "    if let Some(_) = runs(m, &j) { true } else { false }" "    true"

# ---- The counted search of rattle/ramps: its number is specs.probes of the word returned, and at most 93.
next_package ramps

refused "a search of ramps that does not add one per probe" "motion-search-returns-clause-count" src/motion.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
refused "a search of ramps that reports 0 probes" "motion-search-returns-clause-count" src/motion.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, 0)"
# A bracket of one word takes no probe.
refused "a search of ramps that reports a probe where it made none" "motion-search-returns" src/motion.rt \
  "if hi == lo + 1 { return (lo, 0); }" "if hi == lo + 1 { return (lo, 1); }"
# 85 probes occur (tests/checks/search_probes.py), so 84 is false.
refused "a bound of 84 probes for every bracket" "motion-search-returns-clause-most" src/motion.rt \
  "    ensures most { result.1 ≤ 93 }" "    ensures most { result.1 ≤ 84 }"
refused "a step of ramps that grows fourfold" "motion-pick-returns" src/motion.rt \
  "{ step * 8 } else { step }" "{ step * 4 } else { step }"
refused "a probe next to the lower end in place of the midpoint" "motion-pick-returns" src/motion.rt \
  "if step < hi - lo { (lo + step, wider) } else { ((lo + hi) / 2, step) }" \
  "if step < hi - lo { (lo + step, wider) } else { (lo + 1, step) }"
# Where a comparison of enclosures does not tell, the word can be too low as well as too high.
refused "a search on enclosures that takes a word that they cannot tell for too high" "near_motion-search-returns" src/near_motion.rt \
  "        None => (None, 0),
    };
    (rest.0, rest.1 + 1)" "        None => search(x, y, q, root, lo, mid, guess, next.1),
    };
    (rest.0, rest.1 + 1)"
# The first constant is the least word of a limit. The word below it is none.
refused "a limit just below 1e-6" "input-limit_counted-returns" src/input.rt \
  "4517329193108106637 <= x" "4517329193108106636 <= x"

# ---- The clock of rattle/joint_modes. The last of a whole number of cycles is at the end of a motion, whose duration is rounded up.
next_package joint_modes

refused "a last cycle on enclosures at its own time" "clock-near_place-returns" src/clock.rt \
  "    if near::at_most(&at, &end)? { Some(end) } else { Some(at) }" "    Some(at)"

# ---- The same after a way back. A time next to the end may have to move to it, and before its start the main part has no state.
next_package outside_joints

refused "a time next to the end on enclosures that is not moved" "clock-clear-returns" src/clock.rt \
  "(near::at_most(&end, &low), near::at_most(at, &low)) { true } else { false }" "(near::at_most(&end, &low), near::at_most(at, &low)) { true } else { true }"
refused "a time before the end on enclosures taken for the end" "clock-clear-returns" src/clock.rt \
  "(near::at_most(at, &end), near::at_most(&end, at))" "(near::at_most(at, &end), near::at_most(at, &end))"
refused "a time on enclosures before the main part" "motion-past-returns" src/motion.rt \
  "    if let Some(true) = near::at_most(&near::constant(0, 0), &out) { Some(out) } else { None }" "    Some(out)"

# ---- rattle/velocity. From 0 to 7001 at acceleration 1 takes too long, so false is wrong; inputs that are accepted
# are not InvalidInput.
next_package velocity

refused "too_long that always answers false" "motion-too_long-returns" src/motion.rt \
  "    let h = 7000.0 * a;" "    if 0.0 < 1.0 { return false; }
    let h = 7000.0 * a;"
refused "plan that answers InvalidInput" "motion-plan-returns" src/motion.rt \
  "    let delta = vf - v0;
    let quotient = delta / a;
    // A quotient clearly below 7000" "    if 0.0 < 1.0 { return Err(Error::InvalidInput); }
    let delta = vf - v0;
    let quotient = delta / a;
    // A quotient clearly below 7000"

# ---- The searches of rattle/fixed_duration_state: at most `left` tests, each with the exact answer.
next_package fixed_duration_state

# A guess at one end of the bracket can leave nearly all words on the other side.
refused "a search that tries the guess wherever it lies" "solve-pick-returns-clause-halves" src/solve.rt \
  "    if next.0 - lo > half {" "    if 0.0 < 1.0 {
        next
    } else if next.0 - lo > half {"
refused "a test that says no where the enclosures do not tell" "solve-holds-returns" src/solve.rt \
  "Some(x) => x, None => stands_exact(q, k, t) }" "Some(x) => x, None => false }"
# The joint has to be blocked at the word before t too, or a real duration between the two is skipped.
refused "a test on enclosures that leaves out the word before" "near-holds-returns" src/near.rt \
  "&times(&z.r, &decode(before)))?)" "&times(&z.r, &decode(t)))?)"
refused "a level on enclosures that may pass the limit" "near-fits-returns" src/near.rt \
  "    if !at_most(&level, &z.m)? { return Some(false); }
" ""
refused "an acceleration on enclosures that may pass the limit" "near-gentle-returns" src/near.rt \
  "    at_most(&x, &z.r)" "    Some(true)"

echo "$trials trials, $failures failures"
[ "$failures" -eq 0 ] && [ "$trials" -eq 76 ]
