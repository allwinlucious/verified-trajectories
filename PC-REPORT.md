# Report: stress test of every binary and the library

Host: native x86-64, AMD Ryzen 7 9850X3D, Docker under WSL2. Ruckig is the pinned commit, through its public API.
This file is updated as findings are committed.

## Merged with main up to #85 (2026-12-24)

The third review approved the rule at a jump (`b44e5ee`). This merge adds #85: every route of the library's `plan` is bounded by the motion's own size.

**How both promises hold together.** #85 stated the own-size bounds for the asked target. At a jump that is false: the answer ends where the direct motion ends, a
rounding error of the two positions away, however small its own speeds are. The bounds now speak of the displacement that counts. `Counts` says which one that is: the asked `d`,
or an `e` across a jump, within `2^-49 (|p0| + |pf|)` and `2^-10 |d|` of it. `Planned` hands on each solver's whole clause `WordsAt`, where the words, the least time and the end are all
those for one displacement. The bounds relative to the limits still hold for the asked target itself. The reason is in `spec/library-and-online-loop.md`.

**The attacks of both sides hold.** The wrong versions of #85 (`routes`, `position`, `fixed_duration`, `motion`) and those of the reviews (`two_ends`, `elsewhere`) are all still refused.
`tests/attacks/motion` is one package now. For `routes`, `Counting.antt` shows that no other displacement counts between ends at rest, and that between moving ends it is at least 256/257 of the asked one.

**Found in the merge.** `tests/stress_library.py`, which is only on this branch, did not know #85's cutoff: moves below `2^-74` go to `position_state`. The library was right; the model is corrected.

**The four sentences of the third review** are corrected: the refusal in `spec/velocity-state-1dof.md`, the scope of the attack on `plan` in `tests/attacks/README.md`,
the rule in `docs/ruckig-comparison.md`, and the name in the notes of `position_jerk_general`. The attack on `plan` was not extended: nothing is proved there where `plan` raised a limit, or
where `a0` is not the word 0 on the two jerk-limited routes.

**Cost of the second and third solve** (in `docs/moving-states-speed.md`; the same code with and without the search, us a call, least of nine runs, other work was running on the machine):

| Solver | ordinary cases | at a jump, direct motion taken |
|---|---|---|
| `velocity_state` | 3.0 to 3.3 | 3.1 to 12.0 |
| `position_state` | 2.6 to 3.3 | 2.8 to 9.5 |
| `position_jerk_state` | 18.0 to 18.0 | 22.6 to 58.3 |
| `position_jerk_general` | 11.1 to 11.8 | 8.8 to 49.7 |

No search for slow inputs was made at jumps.

**Proved and tested on this merge.**

| What | Result |
|---|---|
| `.github/rattle_proofs.sh` on an unpacked copy, cache deleted before | no axioms, no unproved modules, built and proved in 479 s, no cached action; the 13 programs and the library are byte-identical to the tested ones |
| `tests/attacks/run.sh` | all packages prove, 11 of 11 run tests pass |
| Python tests | all 29 files pass |
| The checks of `rattle.yml` on the programs and the library, `recovery`, controller, `check_rows.sh`, `pattern_refused.sh` and examples included | pass |
| `tests/stress_library.py --two-ends`, seeds 74 to 76, with Ruckig | 8,990 cases, 0 failures |
| Stress, new seeds 5001 and 5002, all groups | 0 failures; 5003 to 5005 still run and follow in a later commit |

Not run: the release packages (`tools/release.py`, `release_smoke.sh`) and the Lean build.

## The rule at a jump, after the second review (2026-12-24)

For review: the state of `pc/stress` with main up to #84 merged in. The second review was right: between two end points wrong answers
still met the contracts. The claim here that the rule of `488488d` ruled out wrong directions and moves without time was false for every form with two ends.

**The rule now.** An answer is the one for the asked `d`, or for one other number `e`, where all of this holds:

- **Only the direct motion.** `e` is the displacement of the direct motion between the end states, rounded to the next binary64 number on the
  side away from `d`. Nothing else on the near side is allowed.
- **Height.** For the next number on the side of `d`, every motion takes at least `1 + 2^-10` times as long: the least time itself jumps there by that much.
- **Rounding.** `|e - d| <= 2^-49 (|p0| + |pf|)` and `|e - d| <= 2^-10 |d|`. No limit and no duration is in it. (Velocity control: the velocities.)
- As before: within the end tolerance, and every motion for `d` takes at least `1 + 2^-10` times as long.

The programs changed with it: they propose `e` from the direct motion and solve a third time, for the number next to it, to test the height.

**Why `|p0| + |pf|` is still there.** The difference of two large positions is itself rounded. With `v0 = 1`, `vf = 1.015`, `a0 = 0.1`, `af = 0.2`,
`a_max = 100`, `j_max = 1` the ramp changes the velocity by 0.015, and `1 + 0.015` is rounded down by 9.8e-17. That is 29 times
`2^-52 * 0.015`, so a bound relative to the change alone gives a detour. Of the short answers past the ramp at targets computed in binary64, 4,499 of 167,376
need this term with positions up to 10, and 3,889 of 80,167 up to 1000 (`position_state`).

**Why a move of a few ulps is safe.** `|e - d| <= 2^-10 |d|` gives `e` the sign of `d` and nearly its length. No time needs `e = 0`, which that bound allows only
for `d = 0`. A move of fewer than 1024 steps can only be answered for an `e` less than one step away.

**Refused, proved for any input.** If the direct motion ends further from `d` than `2^-10 |d|`, the contract refuses every
answer that saves `2^-10` of the time. This is proved in all four solver crates and, where the limits are handed on unchanged and `a0` is the word 0, for `motion::plan` (`two_ends.rt` in `tests/attacks/`, and the new package `tests/attacks/motion`).
Every counterexample of the review is planted there and run: 3 for each of `velocity_state` and `position_state`, 2 for each of `position_jerk_state` and
`position_jerk_general`, and all ten again through a wrong `plan`. The Python checkers of the programs and of the library refuse them too, each because
of the distance (`test_wrong_answers_of_the_second_review`, three files).

**The other findings.** Duplicate rows, unknown ids and blank lines now fail every stress program (`tests/test_stress_answers.py`). The checker of the general solver no
longer steps outward past the allowed interval: it looks at one `e` only.

**Own attack on the final rule** (`tests/stress_library.py --two-ends`: small differences of two large ends, end speeds down to subnormal, limits near 1e9). It has a check that
does not know the rule: a nearby answer covers `d` up to 1/512 and takes the time that its way needs. 20,328 cases, 1,516 of them nearby answers, 0 failures; two of the seven
seeds were also compared with Ruckig, and three of the seven ran on the merge. As a control, the library of `488488d` fails about 244 of these.

**No short motion was lost** in some 270,000 targets computed in binary64 (24,000 a class): the new rule was never slower than the two older ones, and quicker in 158 to 248 of 24,000 in the classes of
the three simpler solvers that start away from 0. The older `e` lay 7/8 of the bound away and could need a longer motion itself.

**Merged with main (#80 to #84).**

- `brake`, `sample` and the controller are main's. The versions of this branch did the same (`Arrival.antt`, `seek` in `sample.rt`) and are gone.
- `tests/attacks/run.sh` is main's and now links all folders, since `attack_motion` uses the four solver packages.
- `tests/common.py` and `tests/check.py` keep the stricter checks of this branch; main's check at the row's own speeds is in them.
- Two tests expected what main changed since: `brake` accepts a state that slows down, and `velocity` holds the whole limit also when nothing changes.

**Proved and tested on the merge.**

| What | Result |
|---|---|
| `.github/rattle_proofs.sh` on an unpacked copy, cache deleted before | no axioms, no unproved modules, everything built and proved in 410 s without one cached action; the 13 programs and the library are byte-identical to the tested ones |
| `tests/attacks/run.sh` | all 11 packages prove, 8 of 8 run tests pass |
| Python tests | all 29 files pass |
| The checks of `rattle.yml` on the programs and the library, `recovery`, controller, examples and `pattern_refused.sh` included | pass |
| Stress, new seeds 4001 to 4005, all groups | 0 failures |
| of these: closed-form solvers, aimed and mixed | 2.92 M and 1.64 M cases |
| moving-state solvers and `multi_axis`, mixed | 635,200 cases, and the aimed runs |
| library | 29,047 cases and 1,762,525 steps of planning again |

**Not proved, not done.**

- Not proved: that `T*` jumps wherever `jumps` holds, and that the solvers find every allowed answer. The proposal of `e` is a floating-point guess; each accepted answer is
  tested exactly, height included.
- `T*` has other jumps in the general solver, where the exact answer stays a detour (34 of 12,000 targets near a direct motion, counted before this change). That is the open part on `pc/stress-2`.
- Not run here: the release packages (`tools/release.py`, `release_smoke.sh`) and the Lean build. Lean is unchanged from main.
- Earlier versions of this report said "with no build cache" of two builds (`488488d`, `a7db0f9`). They were unpacked at the path of an earlier build, so some
  of their actions may have come from its cache. The build in the table is the first one after deleting it.
- No benchmark was run. A nearby answer now costs a third exact solve; ordinary answers do not.

## Merged with the stronger contracts and main (2026-12-24)

The branch holds `pc/contract-attack` (`eccc07d`, main up to #72; [its report](PC-REPORT-contracts.md)) in `ab3ae72` and main with
#73 and #74 (`a0bfd03`) in `1bc56ef`. All nine packages of `tests/attacks` prove. `.github/rattle_proofs.sh` on a
fresh checkout of `a7db0f9` found no axioms and no unproved modules and built and proved everything in 4 min 43 s;
its 12 programs and the library are byte-identical to the ones tested below.

**Clauses restated with the tolerance at a jump, none dropped.** Next to a jump the answer may be the least motion for a displacement
`e` next to the asked `d` (then: within the end tolerance; now: the rule above), and then every motion for `d` takes at least `1 + 2^-10` times as long. Clauses
that fix the answer for `d` itself are false there. Each now holds for one `e`, which is `d` or such a neighbour; with `e = d` it
says what it said before. Clauses that must hold for the same `e` became one clause.

| Crate | Before | Now |
|---|---|---|
| `position_state`, `velocity_state` | `exact`, `pinned` | `exact`: both, for one `e` |
| `position_jerk_state` | `rounded`, `arrives` | `rounded`: both, for one `e` |
| `position_jerk_general` | `found`, `precise` | `found`: both, for one `e` |

- Stronger than either side: the same clause also says that the time is the least one for that `e`, up to rounding.
- A refusal still speaks of `d` itself.
- The attacks follow: "one answer for each input" is now "one answer for each `e`", and a slower answer is refused against the
  least time for `d`. "An input cannot admit both an answer and a refusal" is false next to a jump. In its place: a refusal is
  impossible when some motion for `d` takes at most 7000 s. The wrong programs are still proved refused, for `e = d` and for a neighbour.
- `brake`: the faster stop of #74 did not yet have the clauses `stops` and `full_jerk`. Both are proved for it, unchanged
  (then in `rattle/brake/proofs/Arrival.antt`; main's `Close.antt` has replaced it).
- `multi_axis` is theirs. The speed-up of finding 14 is **not** in this branch.

**Tested again on the merged binaries, new seeds 1001 to 1006: 0 failures.** Closed-form solvers 6,598,700 cases, moving-state solvers
709,200 mixed cases and the aimed runs, general solver against Ruckig 253,000, `multi_axis` 74,902, library 34,293 plus 2,035,416
steps of planning again, `fixed_duration` 6,000, `moving_axes` 1,500, forged library words 711. The four moving-state solvers
print the same as before the merge on 1,428,000 cases.
The library also took 32.6 M plans of random bits (0 bad answers, 0 crashes) and 240 M plans on 32 and 200 threads (0 differences). All 22 Python test files passed on the merge.

**Speed, same PC, before and after the merge:** `position_jerk_state` 29.1 to 18.3 us a case, `position_jerk_general` 43.8 to
10.8 us. The slowest inputs found now take about 1.0 ms and 0.66 ms; five slow inputs of the first were timed on both and are 2.3 to 2.9
times faster.

The sections below describe the branch before the merge unless they say otherwise.

## Built and proved

All crates build and prove natively: 437 Bazel actions, 10 program verdicts, `//motion`, `//ffi:motion_ffi` and the
joined `//ffi:motion_shared`. After the last code change and a reboot, `ffd7ed3` was built again from nothing (`bazel clean`,
4 min 11 s): exit 0, and all ten programs and the library are byte-identical to those tested with the tolerance below.
The rows above "With the tolerance" are from the builds of their time; later fixes changed the solvers since.

## Tested

| Program | Cases | Wrong answers, crashes, hangs |
|---|---:|---:|
| Nine solver programs, first round (`tests/stress.py`, seed 1) | 1,419,600 | 0 |
| `position_jerk_general` (seeds 1, 2) | 176,000 | 0 (one false alarm of the checker, below) |
| Library (`tests/stress_library.py`, seeds 2 to 4) | 78,600 | 0 (model corrected twice, below) |
| `velocity position scurve position_jerk brake`, aimed at switches and edges (`tests/stress_closed_form.py`) | 7,317,898 | 0 |
| The same five, `tests/stress.py` seed 140, extended checker | 1,096,800 | 0 |
| `velocity_state position_state position_jerk_state`, aimed (`tests/stress_states.py`) | 2,200,529 | 0 |
| The same three, targets around the jump of `T*` | 782,300 | 0 |
| `multi_axis`, aimed (`tests/stress_multi_axis.py`) and mixed | 405,412 | 0 |
| Library, exact model (`tests/stress_library.py`, seeds 510 to 598) | 599,900 | 1 (finding 16) |
| **With the tolerance at a jump (finding 9):** `velocity_state position_state` | about 1.9 M | 0 (one false alarm of the checker) |
| The same, `position_jerk_state` | about 930,000 | 0 |
| The same, `position_jerk_general` | about 290,000 | 0 |
| Library, exact model (seeds 931, 940, 955, 957, 958) | 345,900 | 0 (one case the checker could not decide, finding 25) |
| After a reboot of the PC, new seeds (970, 971): the four moving-state solvers and the library | 568,000 and 35,148 | 0 |
| Library, planning again every millisecond | 2.7 M steps | 0 wrong (finding 17: some never arrive) |
| Library, random bits through the C interface | 717,200 plans, 2.15 M samples | 0 crashes |
| Library, 32 and 200 threads | 5.3 M plans | 0 differences |

## Found

1. **Checker, false alarm.** `pjgeneral 0 1e-300 1 0 1 1 1 999999999.9999999`: the answer is `1 - 4e-300` units of
   `2^-52 T*` from the optimum, and the checker's enclosure of `T*` was too wide to tell. It now narrows the enclosure
   there. Test: `test_duration_on_the_edge_of_the_bound`.
2. **Test wrong on x86-64.** `tests/test_benchmark.py` expected the mode `emulated` on every host. CI does not run it.
3. **Library, needless refusal at the top of the range.** With `v_max = 999999999.9999999` and `v0 = 1000000000.0005`
   (inside the tolerance of `1e-12`), the raised limit reaches `1e9` and `plan` returns `ErrorInvalidInput`. The same for
   `a_max` and `a0`. The spec does not list this.
4. **Library and moving-state solvers, slow outliers.** An end velocity of `1.5e-323` takes `plan` from under 1 us to
   3.2 ms: `position 0 0 0 -> 0.38172492184260476 1.5e-323 0`, limits `0.8338240284432936 2.530982536976622
   9.216657808383825`.

5. **Text programs, fixed.** `scurve` ignored the kind column (`a brake 0 1 1 1 0` was answered); `velocity`,
   `position`, `scurve`, `position_jerk` and `brake` ignored extra columns; an indented comment stopped `velocity`.
   The specs now say what stops a program, the five are built and proved again, and 2,414,000 answers are identical
   before and after. Kept on purpose: one unreadable line ends a program with an error, and the later rows get no
   answer. A closed stdout still loses the output with exit code 0. 4,185,000 decimals were parsed to the nearest
   binary64.
6. **Allowed by the spec, surprising.** `with_duration` can refuse the duration that `fastest` returned:
   `position 0.81 0.9 1 0 0` gives 1.8 and `t_f = 1.8` gives `none`; also `jerk 0 0.245 0.7 2`. `position` answers
   `0 < D < 2^-74` without moving.
7. **Checker blind spots, closed.** `velocity`: the reported end velocity, the limit on empty profiles, rows without a
   profile, ids and widths. `position`: a requested duration is now decided exactly.
8. **Ruckig quicker or alone, closed-form solvers.** No quicker answer is exactly valid: it stays put or ends within
   its tolerance. Ordinary examples, both for `brake`: `1.35 -0.9 0.9 0.3 3` takes 3.0000000192 s against 3 s, and
   `-0.25 0.1 0.1 0.02 0.5`, on the headroom limit in decimals and just outside in binary64, is refused.

9. **Fixed: moving states took long detours just past the jump of `T*`. It was the largest practical gap to Ruckig.** `T*`
   jumps at the displacement of the direct ramp. A target computed in floats often lands a rounding error on the far side,
   and the exact answer is then a detour, while Ruckig returns the short ramp and misses by a rounding error. The owner
   allowed a rounding-level tolerance on the target (2026-12-24):

   | Input | Before | Now | Ruckig |
   |---|---:|---:|---:|
   | `pstate 0.015 0.1 0.2 1 1` | 0.5 s | 0.1 s | 0.1 s |
   | `vstate 0 0.1 0.015 0.2 1 1` | 0.5 s | 0.1 s | 0.1 s |
   | `pjstate 0.3 0.1 0.2 1 0.1 0.1` | 6.236 s | 2 s | 2 s |
   | `pstate 210 1 1.1 2 0.0005` | `ErrorTrajectoryDuration` | 200 s | 200 s |

   *Contract.* As in the first section. This finding was first fixed with the end tolerance alone, which admitted wrong answers.
   The answer is either the exact one or the least motion for a target just across the jump, a rounding error of the move
   away. No answer is slower than the fastest exact motion, beyond the rounding already allowed. The limits, the errors and the accuracy
   are unchanged. Specs: "Near a jump of `T*`". **That the solver finds every such shorter motion is tested, not proved.**

   *What stays.* Targets further off than that, and moves so short that the end tolerance, which grows with the time, is
   almost zero.
   *Cost.* `velocity_state` about 5 % slower, the general solver 2 %, the others the same. States one control tick ahead
   cost the general solver 62 % more (19.8 to 32.1 us), as 37 % of them are solved twice.
10. **`position_jerk_state`, widest needless refusal below 7000 s:** 1.540e-12 s, inside the documented 1.6e-12 s:
    `pjstate 23.365020751959076 0 0 1 1.9073486328129866e-06 536870912.0001369`.
11. **`position_jerk_state`, slowest input:** `pjstate 5e-324 -1 1 2 1 1` takes 17.7 ms, the worst found 30 to 36 ms.
12. **Ruckig fails where these solvers answer:** 40,467 aimed cases, for example `pjstate 0.6245 0.8 0.5 0.8 0.8 1.3`
    (error -110), and it crashes on `pjstate 286.8125069609106 0.234375 10.796875 10.796875 0.40625 0.015625`.

13. **`multi_axis` checker, three gaps closed.** It accepted a still axis with a jerk or a `-0.0`, a common duration up to
    `7000 (1 + 2^-52)`, and times that differ in the sign of zero. The contract rules these out; the binary never did it.
14. **(Replaced in the merge: main's version is used.)** **`multi_axis` was 25 to 450 times slower than Ruckig; now 14 to 26 times faster than it was.** At least 97 % of the
    time was in word-by-word bisections. They now start from estimates (`rattle/multi_axis/src/guess.rt`), and the
    slowest axis skips its search. The crate is proved again with `specs/` and every existing `requires` and `ensures`
    unchanged, no axioms and no unproved modules. Output byte-identical on 142,113 cases, and on 46,500 more in a second
    check; 194,306 cases checked exactly on the new binary, 0 failures. `together`, ordinary moves, busy PC: 1 axis 137
    to 6.4 us, 7 axes 1,197 to 72 us, 30 axes 5,483 to 321 us. Ruckig, timed in another run with setup and printing:
    3.7, 18 and 35 us, so it is still faster. `statements/multi_axis.txt` changed by two lines, the private module.
15. **`multi_axis` against Ruckig, 194,236 comparisons:** the same time in 154,566; Ruckig gives no answer in 5,392
    (`0.006 0.3 0.3 3` is an ordinary one); it is quicker in 2,713, always by leaving an axis at its start. It alone
    answers 12,712, all with a least time above 7000 s or limits outside the range. `straight` refuses some moves inside
    the documented rounding band at 7000 s.

16. **Fixed: the library accepted a speed just past the tolerance.** `position 0 1.000000000001 -2e-8 -> 5 0 0`,
    limits `1 1 1`: `v0` is over `(1 + 1e-12) v_max`, so the spec wants `ErrorInvalidInput`; the settled speed is within
    the tolerance and, rounded up, raised the limit to `v0`. `plan` now tests `v0` first, and the contract says so
    (`Near` in `rattle/motion/specs/Lib.antt`). On inputs aimed at the tolerance the old build gives 382 wrong statuses
    in 93,000 cases, the new one 0 in 95,000. Test: `test_a_speed_just_past_the_tolerance`.
17. **Planning again every millisecond from the sample may never reach a moving target.** `position 0 0 0 -> 0 1 0`,
    limits `1 1 inf`: 2.41 s planned, still going after 7,343 cycles. Of 44 moves to a moving target 31 never arrive
    (26 with Ruckig); of 65 to rest, none fail in either. Under velocity control 3 of 15 never arrive, 0 with Ruckig.
    The cause is the jump of `T*` (finding 9). **The tolerance now allowed there does not cure it:** 34 moves do not
    arrive before and after it (seed 930, 60 and 59 moves to a moving target, 1.08 M steps each). A sampled position is
    rounded by about 1e-16, far more than the end tolerance of a short remaining move, `4·2⁻⁵²·v_max·T`. Ruckig's time
    grows from the same states too. The header and the spec say to keep the plan and sample it.
18. **Python wrapper, fixed.** `target=(1, 0)` planned with a missing acceleration of 0; it is now `InvalidInput`, as are
    numbers too large for binary64. Refusals say what is wrong.
19. **The process dies when a thread's first call finds no memory for its 8 MiB stack** (SIGTRAP; expected-failure
    test), and when a signal handler calls while it interrupts another call (SIGSEGV). Both are in the header now.
20. **For real-time and older machines, not changed:** `mlockall` locks 266 MB, because 256 MiB are reserved for tables.
    The binary holds AVX, AVX2, BMI2 and FMA code without a `cpuid` check (from the disassembly, no older CPU tried).
21. **Slow plans at ordinary magnitudes:** 3.7 ms for `position -7.51371812600425 0 0 -> 131.0035712178919
    0.03823781987361666 0`, limits `6074.993640685772 219.21535165245686 390.01947437767615`.
22. **Needless refusals of the library:** 68 cases past the settled speed of the state and 1 of the target where a motion
    exists (`0 1.375 0.75 ->` the same state, limits `1.5 1 1`), a listed difference; 1,397 more are undecided. 80 more
    are finding 3. In all 8,581 cases where Ruckig is quicker, the library's time passed the exact optimality check.

23. **Slow outliers, mostly fixed (findings 4, 11 and 21).** Bad estimates cost up to 83 exact probes; the estimates are
    now computed in double-double, `sample` starts from an estimated quotient, and the big-number loops work in place
    (proved in `proofs/Limbs.antt`). `specs/` and the published contracts are unchanged; contracts of private helpers
    changed. The full build passes, with no axioms or unproved modules. Second check of old against new binaries:
    812,000 solver cases, 0 differences; 12,552 exact library cases on the new build, 0 failures. Worst found by
    search, before and after: `position_jerk_state` 32.6 to 1.7 ms, `position_jerk_general` 6.3 to 1.2 ms, `sample`
    152 to 32 us. Ordinary medians: 49 to 13 us, 52 to 24 us, 47 to 6.9 us. Two extreme inputs near 1e-300 remain above
    or near 1 ms.

24. **General solver, aimed stress, now finished.** 45,900 cases of `tests/stress_general.py`, 0 failures, and the checker agrees with a
    second method that shares no equation solving with it (seed 959, 0 disagreements). In ordinary cases Ruckig is never
    quicker. One bug of the checker, fixed: it failed where a square root meets a switch exactly.
25. **Library checker, two gaps closed.** It could not decide `position -6998 1 -5e-324 -> 1 0 0`, limits `1 1 1`, whose least
    time is 7000 s plus about the square of a denormal; the library rightly refuses it. And, only while the tolerance was
    being added, it accepted an exact time just above 7000 s on the general row. Tests:
    `test_a_least_time_that_a_denormal_moves_off_7000_seconds`,
    `test_the_general_row_has_no_exact_answer_past_the_longest_duration`.

## Not done

- Planning again every cycle at a moving target (finding 17) can still go on forever; the tolerance does not cure it.
- That the solvers find every allowed nearby answer is not proved (finding 9). Nor is that `T*` jumps wherever the rule says so.
- Finding 17 was studied before this change; its numbers need to be measured again.
- Finding 3 stays and is listed in the spec.
- CI does not run the new test files, except `test_*_checker.py`: they need the built binaries.
- The benchmark tables and the front-page figures were not measured again.
