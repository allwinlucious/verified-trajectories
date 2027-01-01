#!/bin/bash
# The contracts of a following cycle in rattle/motion against wrong programs: tests/refused/cycle_refused.sh
# At the end, the same for the search of rattle/recovery, the check of a limit of rattle/ramps, the clocks of rattle/joint_modes and rattle/outside_joints, the mix of two rows
# of rattle/shared_motion, the start of the main part in rattle/outside, the first ramp in rattle/switches, a place without a motion in
# rattle/joint_loop and motions that go on there, and the states of all joints and such a motion in rattle/ffi.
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
  $bazel run ${OPTIONS:-} ${BUILD_OPTIONS:-} "//$package:${package/#ffi/motion_ffi}.dev" > "$keep/log" 2>&1 9>&-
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
refused "a search of plan on the numbers of the heap that does not add one per word" "plan-search-returns-clause-count" src/plan.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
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

# ---- The answers at an exact time. No clause has an allowance. A walk that no phase stops has reached the end.
refused "an exact walk that never reaches the end" "sample-read-stopped-requires" src/sample.rt \
  "stopped(tr, state, stop)" "stopped(tr, state, Some(stop.unwrap_or(0)))"
# The exact numbers are written into numbers that the caller lends. The scale of the position, 6 j², written
# into the number that the search then takes as its scratch space, leaves the scale of the acceleration, 1,
# where the search reads it.
refused "an exact cycle that writes the scale of the position into the wrong number" "sample-read" src/sample.rt \
  "    set_times(&mut y, &s2, &s1, work);" "    set_times(&mut m, &s2, &s1, work);"

# ---- The duration on exact numbers. Its published clause `exact` (specs.Lasts) has no allowance either.
# The float guess is the quotient of the leading bits, not the quotient rounded toward zero.
refused "a duration that is the guess, without the search" "sample-lasting-returns" src/sample.rt \
  "    let found = toward(&total, &j, &mut m, &mut s0, &mut s1, &mut s2, &mut work);" \
  "    let found = (Some(crate::guess::quotient(lead(&total), lead(&j))), 0);"
# Lasts allows no duration for a scale that is not positive: those words are no trajectory.
refused "a duration for a scale that is not positive" "sample-lasting" src/sample.rt \
  "    if at_most(&j, &s0, &mut work) {
        return (Err(Error::InvalidInput), 0);
    }
    let mut total = blank();" "    let mut total = blank();"
refused "a duration of zero where floats do not tell" "sample-lasting-returns" src/sample.rt \
  "        Some(x) => (Ok(f64::from_bits(x)), found.1)," \
  "        Some(_) => (Ok(0.0), found.1),"
refused "an exact sum of phase lengths that takes the sixth phase twice and leaves out the last" "sample-summed-returns" src/sample.rt \
  "    phase(&mut len, &mut acc, tr, 6, &mut s0, &mut s1, &mut s2, &mut s3, work);" \
  "    phase(&mut len, &mut acc, tr, 5, &mut s0, &mut s1, &mut s2, &mut s3, work);"

# ---- A speed that is held, as a sum of products. The second ramp adds half of w0 (w0 + 2 w1), not as much as the hold.
refused "a speed held without what the middle phase adds" "curve-cruising-returns" src/curve.rt \
  "summed(with(with(with(with(alone(v0), k.high, w0), k.low, w0), k.high, w1), k.low, w1))" \
  "summed(with(with(with(alone(v0), k.high, w0), k.low, w0), k.high, w1))"
refused "a held speed that goes the wrong way" "curve-cruising-returns" src/curve.rt \
  "let twice = if down { negated(doubled(w0)) } else { doubled(w0) };" \
  "let twice = if down { doubled(w0) } else { negated(doubled(w0)) };"

# ---- What is no trajectory. `sample` refuses words with a phase of negative length (specs.Proper).
refused "a sample that takes words with a phase of negative length" "sample-wellformed-returns" src/sample.rt \
  "    tr.j == 0 || tr.j >= SIGN || forward(tr)" "    let _ = forward(tr);
    true"

# ---- What the bounds of the counted cycle do not say. `most` and `limbs` say "at most": they bind the numbers
# from above only, and `passes` binds the steps from below only as far as the words reported. That the numbers are the work is
# read from the bodies (docs/determinism-and-running-time.md).
change src/sample.rt "    let tried = got_a.1 + got_v.1 + got_p.1;" "    let tried = got_v.1 + got_p.1;" || failures=$((failures + 1))
accepted "an exact cycle that leaves out the words of one search"

# ---- The motion of a joint in a group, in rattle/shared_motion.
next_package shared_motion

# Without a jerk limit the acceleration is that of the phase that begins (specs.coded), as for a joint on its own.
refused "a sample with the acceleration of the phase that ends at a switch" "sample-sped-returns" src/sample.rt \
  "    after(&mut x0, &mut x1, &mut x2, &ps, n, s, &mut u, &mut from, &mut o, ns, nx, nw, nq, k, ll, c, t0, t1, t2, work);
    let code = turning(&ps, n, s, t0, t1, work);" \
  "    let code = after(&mut x0, &mut x1, &mut x2, &ps, n, s, &mut u, &mut from, &mut o, ns, nx, nw, nq, k, ll, c, t0, t1, t2, work);"
refused "a sample with the acceleration from before the motion at time 0" "sample-exact-returns" src/sample.rt \
  "                going(ox, &mut w, &mut q, m, j, t, ns, nx, nw, nq, k, ll, c, t0, t1, t2, false, work);
" ""
refused "a group motion whose rows are not looked at" "sample-formed_counted-returns" src/sample.rt \
  " && runs(m, work)" ""
refused "a row with a phase of negative length" "sample-fills-returns" src/sample.rt \
  "    if !at_most(zero, &p.0, work) {
        return false;
    }
" ""

# ---- Counted from the end. The words are rounded, so a row does not end with just the speed that was asked for, and the walk back
# passes the last ramp first, with the other sign.
refused "the speed of the target taken for the speed that a row ends with" "quick-late-returns" src/quick.rt \
  "before(closing_speed(true, m.l0, word(m.l1), word(m.l2), word(m.l3), word(m.l4), b, f, until, v0, j), x.twice, push, long)" \
  "before((two_prod(doubled(j), word(m.vf)), closing_speed(true, m.l0, word(m.l1), word(m.l2), word(m.l3), word(m.l4), b, f, until, v0, j).1), x.twice, push, long)"
refused "a row that ends with a speed without the hold that is left over" "quick-closing_speed-returns" src/quick.rt \
  "    if n == 1 {
        return told(x);" "    if n <= 1 {
        return told(x);"
refused "a row that ends with a speed without the acceleration at its end" "quick-squares-returns" src/quick.rt \
  "with(with(with(with(with(with(with(alone(0.0), doubled(j), v), pp, p), pp, h), zz, z), zz, l), aimed(down, f), f), aimed(!down, b), b)" \
  "with(with(with(with(with(with(alone(0.0), doubled(j), v), pp, p), pp, h), zz, z), zz, l), aimed(!down, b), b)"
refused "a walk from the end with the signs of the way there" "quick-turned-returns" src/quick.rt \
  "code: if p.code == 1 { 2 } else { if p.code == 2 { 1 } else { 0 } }" "code: p.code"
refused "a walk from the end that begins at the start" "quick-along-walk-requires-clause-legs" src/quick.rt \
  "if ends { [turned(p6)," "if false { [turned(p6),"
refused "the acceleration near the start taken for the speed" "quick-steps-returns" src/quick.rt \
  "            if v.is_none() {
                v = speed_word(y.v, y.fast);" "            if v.is_none() {
                v = speed_word(y.a, y.push);"

# ---- The counted search of rattle/recovery: its number is specs.probes of the word returned, and at most 93.
next_package recovery

refused "a search of recovery that does not add one per probe" "solve-search-returns-clause-count" src/solve.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, rest.1)"
refused "a search of recovery that reports 0 probes" "solve-search-returns-clause-count" src/solve.rt \
  "    (rest.0, rest.1 + 1)" "    (rest.0, 0)"
# A bracket of one word takes no probe.
refused "a search of recovery that reports a probe where it made none" "solve-search-returns" src/solve.rt \
  "if hi == lo + 1 { return (lo, 0); }" "if hi == lo + 1 { return (lo, 1); }"
# 85 probes occur (tests/checks/search_probes.py), so 84 is false.
refused "a bound of 84 probes for every bracket" "solve-search-returns-clause-most" src/solve.rt \
  "    ensures most { result.1 ≤ 93 }" "    ensures most { result.1 ≤ 84 }"
refused "a step of recovery that grows fourfold" "solve-pick-returns" src/solve.rt \
  "{ step * 8 } else { step }" "{ step * 4 } else { step }"
refused "a probe next to the lower end in place of the midpoint" "solve-pick-returns" src/solve.rt \
  "if step < hi - lo { (lo + step, wider) } else { ((lo + hi) / 2, step) }" \
  "if step < hi - lo { (lo + step, wider) } else { (lo + 1, step) }"
next_package ramps
# The first constant is the least word of a limit. The word below it is none.
refused "a limit just below 1e-6" "input-limit_counted-returns" src/input.rt \
  "4517329193108106637 <= x" "4517329193108106636 <= x"

# ---- The clock of rattle/joint_modes. The last of a whole number of cycles is at the end of a motion, whose duration is rounded up.
next_package joint_modes

refused "a last cycle at its own time" "clock-snap-returns" src/clock.rt \
  "        set_decode(at, m.t, work);
    }
}" "        set_decode(at, before, work);
    }
}"

# The rounded product is another time than count · cycle for most counts.
refused "a cycle at the rounded time" "clock-time-returns" src/clock.rt \
  "        set_times(out, s0, s1, work);" "        set_decode(out, ((clock.count as f64) * cycle).to_bits(), work);"
# The state at the start is not the state at count · cycle: a cycle that stands still.
refused "an exact cycle that stands still at the start" "clock-time-returns" src/clock.rt \
  "        set_constant(s0, clock.count, 0, work);" "        set_constant(s0, 0, 0, work);"
# `least` asks for a step for each word reported and for fifteen more.
refused "a counted cycle that reports 0 for everything" "clock-read-returns-clause-least" src/clock.rt \
  "    (got.0, got.1, got.2, work)" "    (got.0, 0, 0, 0)"
change src/clock.rt "    (got.0, got.1, got.2, work)" "    (got.0, 0, 0, 15)" || failures=$((failures + 1))
accepted "a counted cycle that reports 0 words, a length of 0 and 15 steps"
# The exact numbers are read at the instant of the last cycle.
refused "an exact rest of a cycle at the time that is not moved to the end" "clock-read-returns" src/clock.rt \
  "place(&mut at, m, clock, cycle, whole, &mut work);" "place(&mut at, m, clock, cycle, false, &mut work);"
# Three cycles are not two.
refused "a sample one cycle early" "clock-reading-returns" src/clock.rt \
  "reading_at(m, paired(clock, cycle)?, whole)" "reading_at(m, paired(&Clock { count: if clock.count == 3 { 2 } else { clock.count }, passed: clock.passed }, cycle)?, whole)"

# ---- The mix of two rows by the weight, where it needs no rounding.
next_package shared_motion

refused "the row of the weight 0 for the weight 1" "quick-mixed-returns" src/quick.rt \
  "    if c == 1.0 {
        return y;" "    if c == 1.0 {
        return x;"

# ---- The time since the main part began, after a way back.
next_package outside

refused "a time of the whole taken for one of the main part" "parts-passed-returns" src/parts.rt \
  "    since(exactly(t), paired(lead)?)" "    let from = paired(lead)?;
    Some(exactly(t))"

# ---- The same after a way back. A time next to the end may have to move to it, and before its start the main part has no state.
next_package outside_joints

refused "an exact time next to the end that is not moved" "clock-place" src/clock.rt \
  "            if slides(at, from, x, work) {
                set_decode(past, x.t, work);
                return true;
            }" "            let _ = slides(at, from, x, work);"
refused "a time on pairs of floats before the main part" "motion-sample-start_at-found-requires" src/motion.rt \
  "        if below(time, 0.0) {
            return sample::sample(&led(&m.lead), t);
        }
        let found" "        let found"

# ---- rattle/switches. After its first switch the place of a motion is not that of its first ramp, and only
# a row that does not count may be past its own.
next_package switches

refused "the place of the first ramp after that ramp" "speed-pace-returns" src/speed.rt \
  "fresh: unless(either(front.gone, end.gone))" "fresh: unless(end.gone)"
refused "a row that counts, after its first ramp" "shared-computed-returns" src/shared.rt \
  "either(down.fresh, equal(c, all(1.0)))" "either(down.fresh, equal(c, all(0.0)))"
refused "the sort of the other row" "shared-computed-returns" src/shared.rt \
  "sorted(words(m1.h0, m2.h0, m3.h0, m4.h0))" "sorted(words(m1.l0, m2.l0, m3.l0, m4.l0))"

# ---- rattle/joint_loop. The comparison of the requests does not see that a place keeps no motion, and `Refused` names no joint for one.
# Motions that go on get their states and their clocks in place.
next_package joint_loop

refused "a place without a motion that names a joint" "several-serve-returns-then-not-legible" src/several.rt \
  "            if !legible(places, n) {
                return Err(UNNAMED);" "            if !legible(places, n) {
                return Err(Fault { error: Error::InvalidInput, joint: Some(0) });"
refused "joints whose clocks stand still" "several-follow-loop-i-preserved" src/several.rt \
  "places[i].next.go(&answer.state, &clock)" "places[i].next.go(&answer.state, &one.clock)"
refused "one joint whose clock stands still" "several-go_on-returns" src/several.rt \
  "places[0].now.go(&answer.state, &clock)" "places[0].now.go(&answer.state, &one.clock)"

# ---- A motion that goes on in the memory of C, and the states of all joints of a plan in rattle/ffi: each place has the state of its own joint, a joint with an error ends the call, and an output
# of another length is refused.
next_package ffi

refused "a clock whose upper half stays" "joints_online-impl-Keep-for-Cell-go-returns" src/joints_online.rt \
  "self.passed_high = high(clock.passed);" "self.passed_high = self.passed_high;"
refused "the states of two joints exchanged" "samples-four-returns" src/samples.rt \
  "moment::quicks(&m1.group, &m2.group," "moment::quicks(&m2.group, &m1.group,"
refused "a joint with an error passed over" "samples-motion_moves_sample-loop-i-preserved" src/samples.rt \
  "                if status != OK {" "                if status != OK && i == n {"
refused "an output of another length that is no error" "samples-motion_moves_sample-returns" src/samples.rt \
  "    if n == 0 || out.len() != n {
        return INVALID_INPUT;" "    if n == 0 || out.len() != n {
        return OK;"

echo "$trials trials, $failures failures"
[ "$failures" -eq 0 ] && [ "$trials" -eq 64 ]
