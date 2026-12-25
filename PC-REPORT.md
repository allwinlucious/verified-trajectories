# Report: joints together in the library (branch `pc/joints-together`), in progress

State on 2026-12-25. The report of the branch it starts from, `pc/moving-joints`, follows below unchanged.

**Done**

- `pc/durations` and `pc/joint-modes` are merged, and `pc/moving-joints` up to 1c553a4.
- `main` is merged up to b7350557. All crates build with proofs, all 22 attack packages pass, the 506 unit tests pass (42 of them skip themselves), and 9,000 new random cases have no failure.
- `fixed_duration_state` is proved: a motion of exactly a given duration for a joint controlled by velocity, or without a jerk limit, or the answer that there is none. 120,000 cases on the proved program, no
  failure. Two wrong programs, one that never moves and one that always refuses, are kept in `tests/attacks/fixed_duration_state` and proved to be refused.
- `any_joints` is new and proved: one step of the search for a list of joints of all four kinds.
- `durations` takes such lists, proved: a minimum duration, and whole cycles. 12,000 cases, no failure. Compared with Ruckig on 9,384 of them (table in [the notes](rattle/durations/NOTES.md#compared-with-ruckig)): the
  same duration in 6,345, and none of Ruckig's shorter durations is possible exactly.

**Not done**

- `plan_joints` still answers `CommonDuration`, and `plan_axes` still takes only moves from rest to rest. Nothing in the library calls the new crates yet.
- The minimum duration and whole cycles as options there, the line for moving joints, the C and Python interface, and the comparison of speed.
- `fixed_duration` and `moving_axes` are still there, with all their users.
- The table of loops in `docs/determinism-and-running-time.md` differs from the sources in 27 places: it has no rows yet for `durations`, `joint_modes`, `queries`, `recovery`, and for the newer files of `ffi`, `motion`, `position_jerk_state` and `ramps`.

**Merged from contract-attack:** `pc/contract-attack-4` at 772a7f7a. The two general crates, `any_joints` and `durations` build with proofs after it, the attack packages `fixed_duration_general` and `durations`
and the 54 statement tests pass. The other attack packages and the whole unit run are from the commit before, bd8fe54.

**Design for the next step (nothing of it is written yet)**

- `Trajectory` keeps its seven phases and its proofs. A motion of a given duration needs up to nine, because a row of the form *apart* has a ramp before and after its seven. So the motion of a group gets
  its own type in a new crate: the two rows, their weight, the duration, the states at the ends, and a scale for the line. It is sampled exactly, with `advance` and `toward` of `motion`.
- `plan_joints` returns for each joint either a `Trajectory`, as now, or such a motion. A single joint and a group from rest to rest keep the present path, and so their speed.
- The line: one reference joint is planned under the smallest scaled limits, and each other joint is its motion times the ratio of the two distances, kept as two numbers and not rounded. It needs states at both ends
  that are proportional up to rounding. Otherwise there is a clear error.

**For the session contract-attack:** `plan_joints(&[Joint])` is to keep its shape: a list in, one motion for each joint or a `Fault` out. The
type of a motion will probably change, because a motion of a given duration is a mix of two. `CommonDuration` will go.

---

# Report: several moving joints that arrive together

Goal: the fastest common arrival of several joints that are all already moving, with any velocity and acceleration at
both ends and jerk limits. Spec: [`spec/fixed-duration-general.md`](spec/fixed-duration-general.md). It is done, on `main` as of #85; newer commits of `main` are not merged.

| Crate | What it does |
|---|---|
| [`fixed_duration_general`](rattle/fixed_duration_general/NOTES.md) | one joint in exactly a given duration, or the answer that there is no motion |
| [`moving_axes_general`](rattle/moving_axes_general/NOTES.md) | the common duration of several joints, and the motion of each |

## Proved

Both contracts, for every input and down to binary64, with no axioms and no unproved modules. They are not proved against the Lean theorems.

- **One joint:** the motion takes exactly `T`, keeps the limits at every instant and ends on target within the tolerances. A refusal is given only if no motion of a duration
  in the step to `T` ends within a quarter of them.
- **Several joints:** all of that for one `T`, and every exact common duration is larger than the binary64 number just below `T`.
- **Every search ends after a stated number of steps.** For `n` joints `T` moves at most `16 n` times, each time after a bisection of at most 63 steps without a call of the
  solver. The solver is called at most `n (16 n + 1)` times on the way and `430 n` times at the end. The moves, the bisection and the halvings are proved.
  The two counts of calls follow from them by reading the program.

## The review of a8c4d67

**The high finding is true, on the real binary.** With `a0 = 10⁶`, limits of `9·10⁸`, `T = 7000` and `D = 10⁻⁴`, the program missed the target by 0.33 mm from rest, and by 0.63 mm at `v0 = −555.55`. In 2,000
such moves 145 missed by more than the whole distance. The reason is the one the review gives: the limit `P` could not be below the end acceleration, so one step of the weight was
worth a millimetre.

**The program has a finer answer now, not only a stricter contract.** The joint removes `a0` at the full jerk, drives a middle without acceleration at its ends, and builds up `af`. `P`, the weight and the rows are
those of the middle, so every allowed error is a share of it. The older form is only given when no middle arrives, and that is proved with each such answer. The same moves now end within `2.4·10⁻¹¹` m. The
errors were repaired twice before this: shares of `V T` alone, then of `P T²` alone, let a joint stand still.

**The other findings:**

- The contract says that `Ok` is given exactly when the program's own test `answers` holds. With it `proofs/Agree.antt` proves that `motion_of_exactly_this_duration` refuses none of the joints at the `T` of
  `least_common_duration`.
- The checkers were repaired at the edge `2⁻⁴⁰⁰`, for very small speeds, and for Ruckig's end acceleration. One example of the review is a right refusal: at `D = 0` the motions go `2⁻⁸⁰¹` m, which is
  outside the tolerance. The defect of the checker shows at `D = 2⁻⁸⁰¹`, and both are tests now.
- The wrong programs of the review are tests of the checkers that must be refused. The one that stands still is also a package, `tests/attacks/fixed_duration_general`: it is proved to meet the contract from before, for
  one joint and for several, and the new contract is proved to refuse its rows in both forms, for every `P` and every weight.

## Two gaps in the contracts, found by the attack session

No answer of the program was wrong. Both examples were run again here on the real binary and the checker.

- **`moving` did not promise that its `T` can be asked again.** It does now, proved: the solver for one joint answers every joint at `T`, so `motion_of_exactly_this_duration` refuses none of them. `moving` and
  `least_common_duration` use the same search, but their contracts admit different `T` where the least duration jumps. The spec said that they are the same; it now says this, with the example (1.25 s and 5.27 s).
- **A change of the end speed below `2⁻⁴³ V` can be ignored** at the speed limit, for a target that is beyond reach but within the tolerance. The spec left out this exception and now states it. The program ends at
  the right speed in the example. The contract is not stricter there.

## For the other sessions

- **Durations.** The change is taken over as it is: `step`, with `Stepped` and `Jumps`, and `all_valid` and `needed` public. The tolerances changed after the state that `pc/durations`
  has merged, and again after the review: a row can have the numbers 3 to 5. So its proofs and its checker have to be built again on this branch.
- **Joint modes.** `moving_axes_general::solve` has the two functions, proved:
  - `least_common_duration(joints)` gives the least `T` at which every joint has a motion, at most one binary64 number late, or `TrajectoryDuration` if it is above 7000 s;
  - `motion_of_exactly_this_duration(joint, T)` gives a motion of one joint that takes exactly `T`.

  **Not covered:** the spec asks for a trajectory that `sample` accepts. The motion here is a mix of two rows, `1 − m` of one and `m` of the other. Together they have up to
  13 phases, so a conversion to the library's trajectory with its rounding is still to be written and proved. Both functions need a finite jerk limit and control by position.

## Tested

All after the last change of the contract.

- **Exact checkers**, on fractions: 60,000 cases of one joint (42,268 motions, 17,721 refusals, 11 invalid) and 24,000 of several (22,154 motions, 1,841 over 7000 s,
  5 invalid), with 0 failures. Large end accelerations that hardly last are new among them.
- **Ruckig**, through its public interface, on 19,975 valid moves:

| Moves | |
|---:|---|
| 14,577 | the same duration to `10⁻⁹` of it |
| 571 | shorter here |
| 667 | Ruckig's is shorter, and misses a target or an end state by more than an answer here may |
| 2 | Ruckig's is shorter by about `10⁻⁹` and `10⁻⁸` of it, off the target by less than that |
| 2,564 | Ruckig has an error, and there is an answer here |
| 1,138 | Ruckig has an error, and here the move takes more than 7000 s |
| 456 | refused here, and Ruckig takes more than 7000 s |

  The comparison first flagged the two near ties, and got a rule for them afterwards: within `10⁻⁷`, and only if it is shown on fractions that no motion that ends exactly on target is so short.
- **Builds:** both crates with their proofs, and all 15 attack packages. `rattle_proofs.sh check` finds no unproved module, axiom or skipped proof in any crate.
- **Unit tests:** all 302 of `tests/`.
- **Time**, with much other work on the machine: 0.38 ms on average for one joint. For several, 0.63 ms in the median and 15.3 ms at most in 1,500 cases. Before the review it was 0.29, 0.34 and 10.6 ms.
  How much of that is the other work was not measured.

## What only the old crates can do

`fixed_duration` and `moving_axes` accept the same limits and durations. In the comparison they alone answered two cases, and
both have no exact solution within the limits and 7000 s. So nothing was found that only they can do. Both old programs, as they are on `main` now, were compared with the new ones on their own cases:

- **Several joints,** 1,500 cases: one differs in kind. The old program answers `T = 6999.99…` where the true optimum is `7000.000000000001` s, and the new one refuses it as too long. The durations of the
  others differ by at most `1.1·10⁻¹³` of `T`.
- **One joint,** 6,000 cases: 110 are answered only by the new program and 1 only by the old one. That target is out of reach by `8·10⁻¹⁵` of `V T`.

Two things differ and matter before they are removed:

- **The form of the answer.** An old answer is one motion of at most 8 phases for each joint. A new one is a mix of two rows.
- **Their users.** `examples/shared/planner.py`, `examples/gantry` with its recorded answers, `jobs/bench_job.sh`, and now `tests/attacks/fixed_duration`. The new checkers import `sign` from
  `tests/check_fixed_duration.py`.

## Attack on the contracts (pc/contract-attack-4)

- **Proved:** from rest to rest, every answer that meets the contract ends within `2⁻³⁴` of the distance, and nearly at rest (`tests/attacks/fixed_duration_general/proofs/Rest.antt`).
- **Measured:** in 5946 random moves from rest to rest the program itself missed by at most `2⁻⁵¹` of the distance.
- **Proved for any states at the ends:** an answer misses `D` by at most `2⁻²⁷ S`, with `S = |D| + (|v0| + |vf|) T + (|a0| + |af|) T²`, and `vf` by at most `2⁻²⁸ S / T`. Away from the speed limit
  the bounds are shares of what the joint changes, `2⁻³¹` and `2⁻³³`, and `2⁻⁴⁹ (|v0| + |vf|) T` for the position (`proofs/Ends.antt`; the spec has the exact conditions).
- **Found:** `moving` did not promise that its `T` can be asked again, and a change of the end speed below `2⁻⁴³ V` could be ignored for a target just beyond reach.
- **Closed:** both, the second only in part at first (see the next section). For each there is a wrong program that is proved to meet the clauses before, and refused by a newer one (`src/gaps.rt`): `early` by `Answered`, `keeps` by the new clause `last`. It says
  that the solver finds nothing at `P/2`. `fixed`, `moving` and `motion_of_exactly_this_duration` have it. Only contracts changed: both programs are the same to the byte.
- **Searched, not proved:** about 50,000 answers from a search that climbs to large errors. The error that the contract allows was at most 5.2e-11 of the greatest distance from the start and 3.2e-12 of the greatest speed.
- **Not done:** the bounds for moving ends were not compared with the program's own errors. How much earlier than the optimum `T` may be was shown on one example only.

## The second review of 2a4e252 (pc/together-4)

It found the programs right everywhere, and two gaps in the contracts beside the clause `last`. Both are closed, and each wrong program of the review is an attack that is proved to be refused.

- **`durations` did not carry `last`, nor say that `T` can be asked again.** `Minimum` and `Cycles` promise both now, for joints of all four kinds (`Lasts` and `Answered` of `any_joints`). `loose`, `loose_cycles` and
  `sooner` in `tests/attacks/durations` met the contract before.
- **For the form *whole*, `last` stopped at the end accelerations.** So a joint could remove `a0`, ignore the change of its speed and call that a whole motion, if the target was just beyond the reach of a middle. `last` now also says that the
  solver finds no middle (`Alone`, guarantee 9 of the spec). `drifts` in `tests/attacks/fixed_duration_general` met it before.
- **Open, and in the spec:** a band of targets, at most `2⁻⁴² V (b + f)` wide on a long cruise with `b` and `f` the times of the end ramps, that are too far for a middle and not for a whole motion. There a change of the end speed
  below `2⁻⁴³ min(P T, V)` may still be ignored.
- **The Python checkers test 8 and 9 now,** in the cases of all three programs. They refuse a `P` twice as large in 3,280 of the 3,283 answers of 6,000 cases where it can be doubled. They leave the last eighth of the
  tolerance to the rounding of the solver, so an answer that breaks 8 or 9 only there passes.
- **The four minor points** (counts of solver calls and of cases, the text on what the checkers test, the rows for `durations` in the table of loops) are corrected.

Only contracts and proofs changed, no program.

**Checked on this branch after the last change of a contract:** all 96 targets build with proofs; the 27 published statements match; all attack packages are proved and their 18 test targets pass; the 13 trials of
`tests/pattern_refused.sh`; all checkers of the programs, with Ruckig; 528 unit tests; the library example in Python, C++ and Rust. 18,000 more or repeated cases of one joint, 4,500 of several and 4,500 of durations have no failure
under the stricter checkers. The release was not packaged: the sources of the library are the same as on `main`.

## Not done

- CI has not run: nothing is pushed. Both crates are in `.github/rattle_proofs.sh` and in the workflow, with their checkers and the Ruckig comparison.
- The library's `plan_axes`, C and Python do not use the new crates yet.
- The comparison with the old programs in the section above was not repeated after the review.
- A joint that passes at a speed may still miss by `2⁻⁵⁰` of that speed times `T`, and `T` may be earlier than the optimum when every joint is within its tolerance. The spec gives the reasons.
- Speed is measured, not proved. Counted steps are not a bound on the time.
