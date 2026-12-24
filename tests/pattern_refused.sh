#!/bin/bash
# The contracts of rattle/determinism_and_steps against wrong programs: tests/pattern_refused.sh
#
# Each "refused" trial changes the body of one function, or one bound, to something for which a named clause is
# false, and expects the package's proofs to fail at that clause. A proof that fails is not by itself a proof
# that none exists: the reason why the clause is false is given with each trial.
# Each "accepted" trial is a body, with its proof, that the contracts ACCEPT: kept to show what they do not say.
#
# The sources are changed in place and put back at the end, so run one at a time and not during another build of
# the package. BAZEL is the command to use, "bazel" if unset; OPTIONS holds the options for all its commands and
# BUILD_OPTIONS those that only a build takes, as in tests/attacks/run.sh. Needs python3.
set -uo pipefail
cd "$(dirname "$0")/../rattle"
package=determinism_and_steps
keep=$(mktemp -d)
cp -R "$package/src" "$keep/src" && cp -R "$package/proofs" "$keep/proofs" || exit 2
restore() {
  rm -rf "$package/src" "$package/proofs"
  cp -R "$keep/src" "$package/src" && cp -R "$keep/proofs" "$package/proofs"
}
trap 'restore; rm -rf "$keep"' EXIT
failures=0 trials=0

trial_run() {
  ${BAZEL:-bazel} run ${OPTIONS:-} ${BUILD_OPTIONS:-} "//$package:$package.dev" > "$keep/log" 2>&1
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

# The goals that the last run failed at: those it names, and those whose answer in proofs/ has an error.
failed_goals() {
  python3 - "$keep/log" "$package" <<'PY'
import re, sys
log, package = open(sys.argv[1]).read(), sys.argv[2]
names = set(re.findall(r"\b(?:counted|repeat)-[a-z_]+-returns[\w-]*-clause-\w+", log))
for file, line in re.findall(r"(proofs/\w+\.antt):(\d+)", log):
    above = open(f"{package}/{file}").read().split("\n")[:int(line)]
    answers = [m.group(1) for m in (re.match(r"(?:pub )?([a-z][\w-]*-[\w-]+) ", row) for row in above) if m]
    if answers:
        names.add(answers[-1])
print(" ".join(sorted(name.removesuffix("-goal") for name in names)))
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

# accepted NAME: the package as changed before the call must pass.
accepted() {
  trials=$((trials + 1))
  if trial_run; then echo "accepted, as the notes say: $1"
  else echo "FAIL $1: refused:"; tail -n 15 "$keep/log"; failures=$((failures + 1)); fi
  restore
}

accepted "the package as it is"

# counted.rt. `count` gives the number as specs.probes of the word returned, so any other number is refused.
refused "a search that does not add one per probe" "search-returns-clause-count" src/counted.rt \
  "(rest.0, rest.1 + 1)" "(rest.0, rest.1)"
refused "a search that reports 0 probes" "search-returns-clause-count" src/counted.rt \
  "(rest.0, rest.1 + 1)" "(rest.0, 0)"
refused "a search that reports a probe where it made none" "search-returns-then-hi-lo-clause-count" src/counted.rt \
  "if hi == lo + 1 { return (lo, 0); }" "if hi == lo + 1 { return (lo, 1); }"
# 85 probes occur (tests/search_probes.py), so 84 is false.
refused "a bound of 84 probes for every bracket" "search-returns-clause-most" src/counted.rt \
  "    ensures most { result.1 ≤ 93 }
    ensures probes" "    ensures most { result.1 ≤ 84 }
    ensures probes"
# `exact` gives both results of `pick` as specs.probe and specs.stride.
refused "a step that grows fourfold" "pick-returns" src/counted.rt \
  "{ step * 8 } else { step }" "{ step * 4 } else { step }"
refused "a probe next to the lower end in place of the midpoint" "pick-returns" src/counted.rt \
  "if step < hi - lo { (lo + step, wider) } else { ((lo + hi) / 2, step) }" \
  "if step < hi - lo { (lo + step, wider) } else { (lo + 1, step) }"

# repeat.rt. The answer to the exchanged speeds is another one, so `same` is false.
refused "a second call of plan with the two speeds exchanged" "plan_twice-returns-clause-same" src/repeat.rt \
  "let second = plan(v0, vf, a_max, a_min);" "let second = plan(vf, v0, a_max, a_min);"
# `each`: an answer has to meet the clause of the callee. InvalidInput does not for inputs that plan accepts,
# and `false` does not for a change that takes longer than 7000 s.
refused "plan_twice that answers InvalidInput twice" "plan_twice-returns-clause-each" src/repeat.rt \
  "    (first, second)
}

// The same" "    (Err(Error::InvalidInput), Err(Error::InvalidInput))
}

// The same"
refused "too_long_twice that answers false twice" "too_long_twice-returns-clause-each" src/repeat.rt \
  "    let second = too_long(v0, vf, a);
    (first, second)" "    let second = too_long(v0, vf, a);
    (false, false)"
refused "too_long_twice that negates both answers" "too_long_twice-returns-clause-each" src/repeat.rt \
  "    let second = too_long(v0, vf, a);
    (first, second)" "    let second = too_long(v0, vf, a);
    (!first, !second)"

# What the contracts cannot see: how often the body calls. One call, returned twice, meets every clause.
change src/repeat.rt "    let second = plan(v0, vf, a_max, a_min);
    (first, second)" "    (first, first)" \
&& change proofs/Lib.antt "repeat-plan_twice-returns-clause-same known =
    planned-unique known.args.v0 known.args.vf known.args.a_max known.args.a_min
      known.plan-first.result known.plan-second.result
      known.plan-first.ensures.planned known.plan-second.ensures.planned" \
  "repeat-plan_twice-returns-clause-same known = refl" \
&& change proofs/Lib.antt "from std.Path use ap, sym" "from std.Path use ap, refl, sym" || failures=$((failures + 1))
accepted "plan_twice that calls plan once and returns the answer twice"
change src/repeat.rt "    let second = too_long(v0, vf, a);
    (first, second)" "    (first, first)" \
&& change proofs/Lib.antt "repeat-too_long_twice-returns-clause-same known =
    decided-unique known.args.v0 known.args.vf known.args.a
      known.too_long-first.result known.too_long-second.result
      (known.too_long-first.ensures.long, known.too_long-first.ensures.short)
      (known.too_long-second.ensures.long, known.too_long-second.ensures.short)" \
  "repeat-too_long_twice-returns-clause-same known = refl" \
&& change proofs/Lib.antt "from std.Path use ap, sym" "from std.Path use ap, refl, sym" || failures=$((failures + 1))
accepted "too_long_twice that calls too_long once"

echo "$trials trials, $failures failures"
[ "$failures" -eq 0 ] && [ "$trials" -eq 13 ]
