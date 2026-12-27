# Handover: the frame of the proofs for the fast planner (pc/fast, stopped on 2026-12-27 because the PC is needed)
## Done
- clause.md. The owner has said yes to it word for word: second solve with k = 1024, "may", not "must". Allowed errors and bounds of the raise stay as strict as today and are proved. How often a detour is left is a CI test with a fixed limit: one joint and groups, with and without a jerk limit, not above the rates in clause.md by more than their spread.
- pc/fast has main ee47cd44, #277 at 348dfbba (now abb4b55b, not merged: its specs say more about the added parts of the bounds) and #276 at 3a6ab709.
- No run-time check is left (disassembly of fast.so: no ud2 in any function of the crate). Loops over joints are plain Rattle (`plain_group.rt`, `group_all.rt`); the float modules stay in the Rust dialect, as in pairs. The arithmetic comes from `rattle/pairs`; `twice.rt` has only the forms that it lacks.
- Speed on pairs, mean ns, short runs: one joint 133 to 160 with, 44 without a jerk limit; seven joints 1202 to 1317 and 347.
- Holes in the check that the work on the contracts found, repaired: the turn behind a held peak (up to 1.83 times too long, 12 cases in wrong-answers.txt); ties decided by rounded differences; the settled speed limit was not rounded up to a double; the target was compared with the raised limit; the time share could pass 2^-52; the edge of the gap had no error bound (`blur`, `unsure`).
- After these repairs: wrong-answers.txt "missed 0, refused by another clause 0, right answer not accepted 0"; comparisons with today for one joint with a jerk limit and groups with one: 0 broken, longer only in sampled restarts. Exact path there: 0.04 % one joint, 0.52 / 0.28 % for 2 / 7 joints. Not repeated after the last change (`blur`): the cases without a jerk limit and `crest`.
## Half done
- `specs/Clause.antt` (top clause `Answers`), `specs/One.antt` (what the steps promise each other), `ensures` on `accept`, `stretch`, `least`, `ends`, `faults`, `check` in `one_check.rt`. They pass the type check. No proof is written: `proofs/Lib.antt` only names the default tactic, and `check` from its steps is NOT proved yet.
- `//fast:fast` has the contracts (tag `manual`), `//fast:fast.unproved` is the same program for measurements. `bazel run //fast:fast.dev -- --only one_check-check` takes 5 s and lists the open goals of `check` and all it calls: 26 functions.
## Open question, found last and not tested: maybe a hole
Lean's `Reads` asks at l = r also for 0 ≤ f or f < a. `level::view` reads backwards only for e < 0, so at l = r with a ≤ f < 0 (target speed on the ramp from the start, target elsewhere) it takes the reading that has no level for the rising line, and may miss a faster motion. Test: a0 < af < 0, vf = v0 + (af² - a0²)/(2j) exactly, any distance, also mirrored, against today. `crest.cpp` is the pattern.
## Next
1. That test; if it is a hole: repair, and add the cases to wrong-answers.txt.
2. Prove `check` from the five steps. `turned` needs `result ≡ specs.back-row back q.now`. Errors: words 125/128 of 2^-52, time 2^-58, together below 2^-52.
3. `requires` for every function that calls pairs (`Within`, `Upto`, `HasProduct`): the request is held (`Sound`, `Holds`), the view seen (`Sees`). `faults` takes any floats as words, so it needs a guard first: each word at most 1e60 in size, else refuse. That also covers NaN.
4. Contracts for `view`, `exact`, `peak`, `way`, `past`, `past_exact`, `gap`, `crest`, `waiting`, `onward`, `ramp`, `ramp_exact`, `at_*`, `near`, and for `twice.rt`; then `stretch` and `least` from them.
5. The same for `plain_check`, `group_check`, both group loops and the raise. None of it is begun. Without a jerk limit there is no function `check` yet.
6. A clause or CI limits for "must say yes", the silly programs, one file per goal, goals.md with at most six packages. goals.md does not exist.
## Decisions about the contracts
- `Right` = `Safe` and (`Fastest` or `First`). `Fastest` is today's `Exact` and `Paced`. `First`: no motion to the target's speed and acceleration, wherever it ends, is shorter (`Soonest`), and it lands within the table, a target next to a jump included. This covers the first motion and the single ramp.
- `Between` (for `stretch`): each level from y0 on that ends at the target is the least time. So `least` only has to certify a root. y0 and y1 are exact numbers, `from` and `to` lie inside them.
- `check` takes the row in the order of the answer and turns it itself. The limits that count are those of motion's `Effective`, written again in Clause.antt because fast lies below motion.
- One joint: exact difference of positions. Groups with a jerk limit: rounded once (`way .. true`).
- Groups (planned): today's "no common duration is before T" (`Passed`), each joint lands within the table of groups.
- Open mathematics is stated as a type in its own file, and proofs take it as a hypothesis: never an axiom.
## Missing in the two pull requests (their authors have not been told)
- #277: a pair with a plain float (`plus`, `times`, `over`), `neg`, `scale` by a power of two, `sqr`; for plain floats a quotient, a root and a fused multiply-add; an exact comparison of two pairs.
- #276: `root_least` for a row with a cruise (now only by `onward` and `least_of_row`); a reading chosen by a rounded e, so r slightly below l; `first_le` and the gap with an edge known only up to an error; one theorem of the shape of `Between`.
## To know
- The tools (`rt.sh`, `rt1.sh`, `rtg.sh`, `cases.sh`, `speed2.sh`, `dev.sh`, `crest.cpp`, `clause.cpp`, today.so) are in design/build/d, which git ignores: copy that folder, and ~/pc-sessions/speed/{wrong-answers.txt,check-rules.md,clause-decision.md,contracts.prompt.md}. `speed2.sh` takes its build turn itself; inside a second one it waits for ever.
- From the task: nothing goes to main before it is proved, commit on pc/fast, push nothing.
