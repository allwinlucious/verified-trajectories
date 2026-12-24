# Report: attacks on the published contracts

State on 2026-12-24. An attack is a wrong program with the published `ensures` clauses that Rattle
accepts. The packages are in [`tests/attacks/`](tests/attacks/); `BAZEL=... tests/attacks/run.sh` builds them.

## Baseline

All nine crates proved natively on x86-64 at f71432f, before any change.

## Found and fixed

| Crate | Wrong program that met the contract | Clause added |
|---|---|---|
| velocity | `with_duration` answers "accelerate at 0" for 0 to 1e-9 m/s in 1 s, limits 1: never moves | `even`, `steady` |
| velocity | `fastest` holds half the limit for the least time, 0 to 1e-9 m/s: stops half way | `full`, `steady` |
| position_jerk | jerk 0 for `0 < d < 9.9e-9`: never moves (d = 9e-9, v = a = 1, j = 1e-6: a "motion" of 0.66 s) | `arrives` |
| position_jerk | 0.99 of the jerk for `0 < d < 9e-7`: stops 1 % short (d = 8e-7, v = a = j = 1) | `arrives` |
| velocity_state | 0 to 1e-14 m/s, a_max 5e8, j_max 1: jerks swapped, so it ends at -1e-14; or stands still for 2e-7 s | `exact`, `pinned` |
| position_state | the same with D = 1e-14, v_max 5e8, a_max 1, for `fastest`; swapped also for `between` | `exact`, `pinned` |
| multi_axis | a joint is given jerk 0 and stands still: (distance, v, a, j) = (1e-8, 1, 1, 1) alone, or (0.02, 1, 1, 1) next to (6e12, 9.9e8, 9.9e8, 9.9e8); both modes | `arrives` |
| multi_axis | `loop {}` or `panic!()` on every input: `straight` and `together` were not `#[total]` | `#[total]` on both |
| brake | every jerk 0: keeps 1e-7 m/s for the optimal 6.3e-4 s (v0 1e-7, a0 0, v_max 999999999, a_max 1, j 1) | `stops`, `full_jerk` |
| position_jerk_state | stands still for 2 s (d 4.76837158203125e-7, v 536870912, a 1, j 1.9073486328125e-6, rest to rest) | `arrives`, `rounded` |
| position_jerk_state | refuses a move of exactly 7000 s (d 7000, v0 = vf = v = 1) | `rounded` |
| position_jerk_general | stands still for 2⁻⁵ s (D 2⁻²⁰, V = A = 2²⁹, J 1, rest to rest), for `fastest` and `fastest_between` | `found`, `precise` |
| motion `plan_axes`, ffi `motion_plan_axes` (#76) | a joint with a short move stands still: 0 to 1e-8 alone, or 0 to 0.02 next to one that moves 6e12; both modes | `Arrived` in `Planned` |
| motion `plan` | "do not move at all, for 0 s" for every move from 0 to less than 9.9e-9, rest to rest under a jerk limit | `Arrives` in `RestSolved`, `RestKeeps` without its 1e-8 |
| fixed_duration, moving_axes | stands still for 0.05 in 7000 s (v 9e8, a = j = 1, rest to rest), alone or as one of several joints | `Measured` (first `Sharp`) |
| moving_axes | answers 0.0704 s for a move of 1e-6 that takes 3.17 s (v 999999999, a = j = 1e-6, rest to rest); the program itself did this | `Measured`, after a change of the program |
| position | stands still for the least time of the move, D = 2⁻⁶⁵, for `run_case` with any limits | `Reaches` in `checked` without its floor of 2⁻⁶⁴ |
| scurve (second round) | stands still for a change below 2⁻⁹⁰⁰ m/s: 0 to 2⁻⁹⁰¹ with a = j = 1, for `fastest` and for `with_duration` in 1 s | `full`, `paced`, `measured` |

velocity: the end velocity may miss by 1e-8 m/s for any change. The new clauses fix the acceleration and bound the end
error by `3·2⁻⁵³·|vf − v0| + 2⁻¹⁰⁰`. The real program meets them, and both wrong answers are proved to break them.
position_jerk: the end error was allowed 1e-8 and the jerk anything from 0 up. `arrives` says the end error is at most
`8·2⁻⁵³·d` and the jerk is the limit, also near 7000 s.
velocity_state and position_state: end errors are relative to the limits. `exact` says a fastest motion that reaches the
target exactly stands behind the answer, and each returned word is its phase time rounded down. `pinned` fixes the direction.
multi_axis: the end error was relative to the longest distance of all joints, plus 1.1e-8. `arrives` says each joint ends
within `17·2⁻⁵³·|d| + 2⁻¹⁰³⁵` of its own target. The last term is real: over 6900 s a move of 1e-315 needs a jerk below
the least binary64 number, and the program returns 0. After this, every published function is `#[total]`.
brake, position_jerk_state and position_jerk_general: end errors were relative to the limits. They are now also bounded by
the speeds of the move itself, and `rounded` and `found` fix the answer word by word.
In every case the wrong answers are proved to break the new clauses. No solver algorithm changed.
As a control for velocity, `idle` with the clause `even` in its own contract no longer builds.

## Second round: the contracts as strengthened

Attacked again at HEAD, with proofs instead of reading. One more hole was found, in scurve, where the first round had found
none; it is far below what a machine can notice. Every other wrong answer tried is refused.

| Crate | Proved in AnTT |
|---|---|
| velocity | `fastest` admits only the program's own answer; `with_duration` too when the exact acceleration is within the limits |
| scurve, brake | no answer slower than (1 + 2⁻⁴⁹) T plus an underflow term |
| velocity, scurve, brake | no refusal when the least duration is at most 7000 s; `ErrorInvalidInput` exactly for invalid input (velocity and scurve: in `run_case`) |
| brake | reversed jerks (twice the speed at the end) meet every clause of f71432f and `full_jerk`; only `stops` refuses them |
| position_jerk | false refusals, slower motions, limits, wrong direction, ramp swapped with hold or cruise |
| multi_axis | false refusals, slower motions, a joint over its limit, and joints missing, extra or swapped; `together` has no slack at 7000 s, `straight` only the 1.6e-12 s of the spec |
| velocity_state, position_state, position_jerk_general | exactly one result per input meets the contract |
| position_jerk_state | one result per input and sign, word for word (since the merge with #72); a direct ramp can be written with either sign |

What is still open or loose. In the first two, every limit and target holds:

- position_jerk: phase times can be traded where the duration is flat (one example: a ramp 1.46 % shorter). Not proved.
- multi_axis `together`: a faster joint may start harder than the program does (example: 2.89 instead of 0.1 m/s², limit 100).
- position_jerk_general: `optimal` and `precise` alone admit a row with swapped jerks that misses by 2⁻²² of the move; proved,
  and `found` refuses it.
- scurve: the spec now asks for one profile for a requested duration (longest ramps, lowest jerk), where it allowed several.
  For tiny changes over long durations the needed jerk rounds to 0 and the program uses 1e-300, so it overshoots by up to
  1.2e-293 m/s. That is in the spec now.

## Third round: motion's `RestKeeps`, fixed_duration and moving_axes (branch `pc/contract-attack-2`)

- motion: `plan` handed on position_jerk's `Answer` without `Arrives`, and `RestKeeps` let a motion end 1e-8 off. The wrong
  program `stands_still` meets both old clauses. `RestSolved` now has `Arrives`, `RestKeeps` ends within `8·2⁻⁵³ |pf − p0|`,
  and the looser branch for moving states no longer takes inputs at rest. Its old bound stays beside the new one, so no
  statement got weaker.
- fixed_duration and moving_axes: the end error was a share of `V T` only, also for a `V` that the joint cannot reach. `Sharp`
  says that if some motion ends exactly on target after exactly `T`, the row meets its bounds with every lower speed limit
  that the joint cannot pass in `T`. The proof holds for the program as it was.
- Proved in `tests/attacks/fixed_duration/proofs/Stopped.antt`: both contracts already refused false refusals, answers to
  invalid input, a duration later than one that all joints can make, and a row too few or too many. A row over a limit is
  refused by `Row`; that was read, not proved separately.
- No program changed: the shared library and the programs fixed_duration, moving_axes, multi_axis and position_jerk are
  byte-identical to those of `pc/contract-attack`.
- Both attack packages have run tests, which show that the wrong answers are really given. After the merge of the review fixes:
  `//...`, all 12 attack packages with their six run tests, `rattle_proofs.sh check`, the statements, all unit tests, the strict
  checks of the nine one-joint programs, fixed_duration, moving_axes, `check_axes.py`, `check_library.py` and
  `check_library_words.py` pass, and all 12 programs and the shared library are byte-identical to `pc/contract-attack`.
  Range, edge and stop tests were not repeated, since the programs are the same.

### Then: fixed_duration and moving_axes answered too early

- The program changed. `upward` compares the end with `2⁻⁴⁶ · m · (T + 2⁻¹⁰²²)`, where `m` is the largest of `|v0|`, `|vf|`, the peak of
  the row it found and `2⁻⁹⁶⁰` (`pace`), instead of the speed limit. The contract has `Measured` in place of `Sharp`: the row
  is also one for the limit `4 w`, for every `w` that is at least `|v0|`, `|vf|` and `|D| / (T + 2⁻¹⁰²²)`. So the end error is at
  most `2⁻⁴⁴ · max(|v0| T, |vf| T, |D|)`, always, not only where an exact motion exists.
- **One promise got narrower, and has to:** a refusal said that no motion ends within `2⁻⁴⁷ V (T + 2⁻¹⁰²²)` of `D`. It now says so
  for `2⁻⁴⁷ |v0| (T + 2⁻¹⁰²²)`, `2⁻⁴⁷ |vf| (T + 2⁻¹⁰²²)` and `2⁻⁴⁸ |D|`. In the example a joint at rest is within the old margin at 0.0704 s, so
  with the old margin neither a row nor a refusal would be right. That no exact motion exists is said as before.
- A first version measured the error by the row's own top speed. That still admits a row that waits and then hops 2e-27
  for a move of 9e-26 (J = 1e9, T = 7000 s), so `Measured` takes the size of the move instead. `lemmas/Measure.antt` proves that
  the program's rows are never faster than `4 w`.
- Attack: `answers_early` in `tests/attacks/fixed_duration` meets the contract published on main and answers 0.0704 s; its run
  test shows that `moving` now takes more than 3 s. `Rejected.antt` proves that `Measured` refuses it and the row that stands
  still, for all limits.
- Tests: the checker measures by the move, with a new unit test. 6000 and 1500 cases pass, and the comparison with Ruckig: the
  same duration to 1e-9 in 1312 of 1496 valid moves, shorter here in 3, and Ruckig shorter in 1, where it misses a target by more
  than the tolerance. Against the program before: 1 duration changed from 0.0704 to 3.1748 s, all others by at most 3e-9 of
  their value; the time a call takes did not change measurably.
- Checked after this step, on this branch with pc/contract-attack (654c44df) merged: `//...`, all attack packages with their
  eight run tests, `rattle_proofs.sh check`, the statements, 216 unit tests, and all program checks. The shared library and the
  other programs are byte-identical to pc/contract-attack. Not run: CI on GitHub, the Lean proofs, `tools/release.py`.
- Not in this step: a joint that starts or ends at a speed may still miss by `2⁻⁴⁴` of that speed times `T` when `D` is much smaller.

### Then: the other routes of `plan`

- Attack: `stands_still` in `tests/attacks/routes` is the library's `plan`, except that it does not begin the motion for five inputs, each
  on another route. It is proved to meet both clauses as they were at 30373982, and its run test shows the wrong answers.

| Route | Input | Wrong answer |
|---|---|---|
| velocity_state | speed 0 to 1e-14, a_max 5e8, j_max 1 | waits 2e-7 s |
| position_state | 0 to 1e-14, v_max 5e8, a_max 1 | waits 2e-7 s |
| position_jerk_general | 0 to 2⁻²⁰, v_max = a_max = 2²⁹, j_max 1 | waits 2⁻⁵ s |
| position_jerk_state | speed 2⁻³⁰ at both ends, over 2⁻²¹ + 2⁻²⁹, v_max 2²⁹, a_max 1, j_max 2⁻¹⁹ | goes on at 2⁻³⁰ for 2 s: 2⁻²⁹ of the way |
| scurve | speed 0 to 2⁻⁹⁰¹, limits 1 | waits for as long as the change takes |

- `planned` now hands on `Exact`, `Pinned`, `FindsBetween`, `Precise`, `Arrived`, `Rounded` and `Measured` of the solvers. `safe` also bounds
  each end by the motion's own size (`Slow`, `Gentle`, `own-pace` in `rattle/motion/specs/Lib.antt`). For scurve the `2⁻⁹⁰⁰` is gone;
  the other older bounds stay beside the new ones, so no statement got weaker.
- Both clauses are proved to refuse all five answers (`Refused.antt` for `safe`, `Unplanned.antt` for `planned`). That is for these five
  answers; it is not a proof that every wrong `plan` is refused.
- No program changed: only specs and proofs of `rattle/motion`.

## Then: the fixed end error of `position` (branch `pc/contract-attack-2`)

- `Reaches` allowed an error of `max(2⁻⁶⁴, 12u D)`. The wrong program of [`tests/attacks/position`](tests/attacks/position/src/lib.rt)
  stands still for D = 2⁻⁶⁵ and met it; as a sixth route of [`tests/attacks/routes`](tests/attacks/routes/src/lib.rt) it also made a wrong
  `plan` of the library that never begins that move. Now the error is below `12u D` for `D ≥ 2⁻⁷⁴`, and below `2⁻⁷⁴` for a smaller `D`.
  The program `position` is not changed: it met this already, and that is proved.
- **`plan` is changed for one kind of input:** a move from rest to rest without a jerk limit, with `0 < |pf − p0| < 2⁻⁷⁴`. It went to
  `position`, which does not move, and now goes to `position_state`, which does. `TrapezoidKeeps` promises an end within `12u |pf − p0|`,
  or exactly on the target when there is no distance to go; the `2⁻⁶⁴` is gone. `planned` says that `position` answered only for the
  distance 0 or one of at least `2⁻⁷⁴`.
- `tests/check.py` had the same floor and now has the new bound, with a unit test at 2⁻⁶⁵ and 2⁻⁷⁴.

## Merge with main (810052d, with #69 and #70)

- The program sources are main's, plus the added `ensures` clauses and `#[total]`. All four moving-state solvers prove every
  clause again on the faster numbers and enclosures: `exact` and `pinned` (velocity_state, position_state), `arrives` and
  `rounded` (position_jerk_state), `found` and `precise` (position_jerk_general, `fastest` and `fastest_between`). Main's enclosure
  code proves the same `Finds`, so no lemma of these clauses had to change.
- Their programs print the same bytes as before the merge on the 8,727 cases of `tests/cases.py NAME -n 2000`.
- `statements/` is regenerated with the stricter tool. Against main, the lines that went away are the import lines that gained
  names and the two headers of multi_axis that gained `#[total]`.
- `tests/check_multi_axis.py` keeps main's `require` (no `assert`) and the stricter bounds of this branch.

## Merge with main (64913fc, with #72)

Both sides had strengthened the same contracts. The stronger statement was kept each time, and no clause of either side is gone:
against main, `statements/` loses only import lines that gained names; against this branch, only the looser forms that #72
replaced.

| Contract | From #72 | From this branch | Result |
|---|---|---|---|
| multi_axis | an axis with no distance stays still, so no distance lasts 0 s | `arrives`: an axis that takes no time has no distance; end error relative to its own move | both; `#[total]` was the same on both sides |
| position_jerk_state, `optimal` | a duration refusal names the phases (`SolvedAny … none`); each hold is fixed exactly (`RampPicked`, `Settled`) | `rounded`, `arrives` | both |
| velocity_state, position_state, position_jerk_general | an infinite or NaN word is never `Within` a bound | `exact`, `pinned`, `found`, `precise` | both |
| motion, ffi, position, ramps | main's changes | none | main's |

- New from the two together: two answers of position_jerk_state with the same sign are the same words
  (`tests/attacks/position_jerk_state/proofs/Only.antt`). Before, a hold could differ by up to 2⁻⁵⁰ of its rise.
- The attack `refusing` (a move of exactly 7000 s) no longer meets `optimal`. It is now proved against the earlier promise,
  kept in `tests/attacks/position_jerk_state/specs/`, and proved to break both `optimal` and `rounded`.
- The two sleeping programs of multi_axis still meet `answer` with the changes of #72. Only `arrives` refuses them.
- All 12 programs print the same bytes as before this merge on the test cases below.

## Merge with main (a0bfd03f, with #73 and #74)

- brake now rounds its phase times to nearest (#73) and tests them before it returns them. `stops` and `full_jerk` are proved for
  these answers too, unchanged: the new proof is `rattle/brake/proofs/Close.antt`. With `e = p − j d3`, `j` times the end
  velocity is the error of the area minus `e²/2`, about `9·2⁻⁵³` of the stop's own size, where the clause allows `75·2⁻⁵³`. The
  older path, which #73 keeps for states near the smallest floats, keeps its proof.
- velocity's early return for quotients of at most 6999 (#73) meets `full`, `even` and `steady` without a new proof.
- #74 changes only Lean and documents. `lean/` is the same as in main.
- The program sources are main's plus `ensures` clauses and `#[total]`. Against main, `statements/` loses only import lines
  that gained names. Against this branch, it loses nothing but one such line of brake.
- brake prints other phase times than before, as #73 intends. The other 11 programs print the same bytes on the test cases below.

## Merge with main (d06ee4c6, with #75 and #76)

- multi_axis is main's faster code plus `arrives`; `#[total]` was on both sides. `arrives` needed no new proof: the new searches
  meet the same contracts as the bisections did, and the slowest axis, which now keeps its times without a search, is proved `Slowed`
  as before.
- `plan_axes` did need the clause. `Planned` handed on multi_axis's `answer` without its `arrives`, and its own end error was
  `1.2e-8 + 2⁻⁴⁷ D` for the longest distance D. `tests/attacks/axes` holds a copy of `plan_axes` over the wrong `together` and
  `straight` of `tests/attacks/multi_axis`; it is proved to meet the contract of d06ee4c6. `Planned` now ends with `Arrived`: each
  profile meets `Arrives`, and each trajectory ends under `24·2⁻⁵³ |d| + 2⁻¹⁰³⁴` from its own target. The wrong answer is
  proved to break it (`proofs/Refused.antt`), for a joint that has at least `2⁻¹⁰³⁴` to go.
- `motion_plan_axes` needs no clause of its own: `AxesCall` is stated through `Planned`, so it has the new one with it.
- The two wrong programs of multi_axis are `#[total]` now, because `plan_axes` is.
- No program source of main changed, except for `ensures` clauses and `#[total]`. Against main, `statements/` loses only
  import lines that gained names. `docs/library.md` said that a joint may stay still for a move of up to 1.1e-8; corrected.
- #75 (`translated/`, a trial in its own workspace) was not built here.

## Fixes after the review of this branch (review-1)

- The Python checkers left out clauses added here, so CI did not test them. `tests/check.py` now checks `stops` and `full_jerk`
  (brake), `precise` (position_jerk_general), and `full` and `even` (velocity; not asked of Ruckig). New unit tests show that
  it refuses the wrong answers of the attacks.
- `stops_short` of position_jerk was proved with the help of the new clause `arrives`. The program now tests its own guard, and
  the proof uses the old clause alone.
- `tests/attacks/run.sh` also runs the packages' tests. position_jerk and position_jerk_state have new ones, which show that
  `stands_still`, `stops_short`, `standing` and `refusing` give their wrong answers.
- CI runs the attacks as a step of `rattle.yml`. Cold, with 4 CPUs and no cache but a built `rattle/`, the ten packages took 37 s
  on this PC, without the run tests. With them and all the crates and libraries they need built anew, it was 394 s. brake and
  position_jerk_state were proved twice there; since review-2 no longer.
- `Only.antt` of position_jerk_state (416 lines) is no longer part of the shipped crate.
- Corrected wording: velocity spec items 5 and 8 and their order, the holds in the position_jerk_state spec, the joints that
  stay still in the multi_axis spec and notes.
- `PC-BRIEF.md` is deleted. `tests/attacks/README.md` has what readers need of this report.

## Merge with main (eafd7b1c, with #77, #78 and #79) and fixes after review-2

- **brake is a library now** (#79), with the program `brake_cli` over it. `stops` and `full_jerk` are proved in the library.
- **The stop of the library and of the controller** (`rattle/motion/specs/Stop.antt`) promised an end at rest only relative to the
  limits. It now also has the end errors by the stop's own size and the full jerk: `|a| ≤ 12u (|a0| + |a1|) + 4η j_max`, with `a1` the
  acceleration after the first phase, and `|v| ≤ 75u (|v0| + a0²/2j) + 4η`. This holds from a state within the limits.
  `rattle/controller` and the C functions state theirs through `Stops` and `Halts`, so they have it too, with no change of their
  own; they are proved again. From another state the stop is a `plan` in velocity control, whose clause is not changed.
- **No attack package copies or links a crate any more.** The three `solver/` folders are gone:
  - `axes`: the wrong program calls the shipped `plan_axes` and takes the phases of each joint with at most 2⁻²⁷ to go away.
    It is proved from the published contracts of motion and multi_axis alone. Before, it was a copy over the wrong `multi_axis`.
  - `brake`: `accelerates` calls the shipped `stop` and turns its jerks around. Its new test shows that it doubles the speed.
  - `position_jerk_state`: `Only.antt` is proved from the published contract and the lemmas that fixed_duration publishes. Publishing the
    solver's own lemmas instead was tried and dropped: it put about 3,300 lines of proof into each of six files of `statements/`.
- **`tests/check_axes.py`** now measures each joint's end by its own distance, tries short moves (down to 1e-12 at random, and 16 fixed
  ones such as 0.02 next to 6e12), and no longer skips joints that take 0 s. `tests/test_axes_checker.py` shows that it refuses the
  answers of the attack.
- **`tests/attacks/run.sh`** stops on an error, finds a stale link, and asks Bazel for unproved modules, axioms and skipped proofs before
  it builds. Tried with `unproved`, `proves_on_build = False` and `proved = False`, and with a stale link: refused each time. An
  `axioms` attribute was not tried.
- **Text:** the library's spec said that no joint with a distance to go takes 0 s; that holds for the profile of multi_axis, but the
  trajectory of a joint with at most 2⁻¹⁰³³ to go may take 0 s. `docs/verified-code.md` (#77) described the ends as they were
  before this branch and now has both bounds for each solver.
- Against main, `statements/` loses only import lines that gained names. The program sources are main's plus `ensures` clauses and
  `#[total]`.

## Merge with main (e9c7535b, with #80, #81, #82 and #83; branch `pc/contract-attack-2`)

- No program, contract or proof was in conflict, only `docs/progress.md`, `docs/status.toml` and the pictures made from it. Both
  sides' entries are kept, and the pictures are made anew.
- The wider stop of #80 keeps `stops` and `full_jerk`; both wrong brakes are still refused. `position_cli` and the other eleven
  older programs are byte-identical to those of 30373982, except `brake_cli`, which is main's. The shared library differs: main's
  stop, and the route of moves below 2⁻⁷⁴.
- `docs/progress.md` on main has a line that begins with `>>>>|`, left from an earlier merge, which breaks a table row. Fixed here.
- The new crate `recovery` (#83) was not attacked on that branch (it is on `pc/joint-modes`, next section). #81 is Lean only.

## The recovery crate, attacked (branch `pc/joint-modes`)

- **Found:** a version of `recover` that answers a phase of 0 s as `−0.0 s` (word 2⁶³) met `fastest`, which reads the words only as numbers.
  It is a wrong answer for a caller that orders the words, as `motion` does. The spec also promised two zeros and the flag for falling for a
  state within the limits, and the contract did not. Both are now the clause `plain`; the program already met it.
- **Tried and refused, with proofs for every program** (`tests/attacks/recovery/proofs/Refused.antt`): standing still, stopping early,
  a slower recovery, and any error where a recovery exists.
- **Not proved:** that the exact recovery of the ramp-and-hold form is unique, as the crate's notes already say.

## The joint modes (branch `pc/joint-modes`)

- **What is there.** The new crate `rattle/joint_modes` has `plan_joints`: a list of joints, each with the input of `plan` and one of the modes
  `Time`, `IfNecessary`, `Line`, `Independent` and `Off`, position or velocity control for each. In C it is `motion_plan_joints`, in Python
  `motion.plan_joints`. It is a layer over `plan` and `plan_axes`. The spec came first: *The first version* in `spec/many-axes-modes.md`.
- **What needs the other session.** A group of two or more joints with one that moves, is controlled by velocity or has no jerk limit gets the
  named error `CommonDuration`. So does `Line` next to `Time`. The spec names the two functions that would replace the error: the least common duration, and a
  motion of exactly this duration. Nothing of that is built here.
- **A line is never left silently.** From rest to rest it always exists. For moving joints the library does not look for one and says `CommonDuration`,
  also where their states are collinear.
- **Proved.** Which answer and which error each call may get; the state of a joint that is off at every time; and the speed limit of
  every joint in position control until the last joint ends. That last one needed a new error, `SpeedLimit`: a joint that ends with an acceleration
  goes on accelerating while the others still move. Total, no axioms, no unproved modules. The C function is proved to give this answer.
- **Attacked.** No wrong program that meets the contract was found. `tests/attacks/joint_modes` proves for every program that eight kinds of wrong answers are refused.
- **Against Ruckig**, public interface only, with a setting per joint (new kind `joints` of the harness): 1,351 calls; 1,142 durations and 33,132
  positions agree, the largest difference is 8e-13. Not compared: 99 calls in which Ruckig leaves a line between points at rest, 110 in which it lets a joint pass its
  speed limit after its end, the group in 152 calls where an independent joint takes longer and Ruckig stretches the group, and 143 joints
  that are off and at 0 in its answer.
- **Regression test** for `motion/src/plan.rt:377`, as asked: `small_move` in `tests/check_library_words.py` checks moves of 2⁻⁷⁵, just below 2⁻⁷⁴, 2⁻⁷⁴ and
  2⁻¹⁰⁰, both directions, for half the way at half time. 719 checks pass; the library from before the change gives 18 failures.
- **Errors name the joint** (asked for with the merge of #85): `Fault` has the error and the place of a joint that caused it. Proved: it is a cause, and
  an error without a joint is about the list or the group as a whole. Tested: it is the first for all errors but `CommonDuration`. In C a third argument, which may be null, in
  Python the attribute `joint` and the text. The field at fault is not named.
- **Not done:** the common duration is not returned (it is the largest `duration`); the joints of a group
  are planned alone too, so 7 joints take 26 µs a call instead of the 11 µs of `plan_axes`; no example program for C++ or Rust; no plot; the controller takes one joint only.

## Merge with main (b33c35ec, with #84 and #85; branch `pc/joint-modes`)

Conflicts were the lists of crates in `rattle_proofs.sh` and `test_statements.py` (both sides kept), the status pictures (drawn again) and this report, which
main drops and this branch keeps. No program or proof of either side changed. `check_repeat.py` of #84 is to call every C function, so it now calls `motion_plan_joints` too; the
new pages on steps mention `plan_joints`.

## Fixes after review-joint-modes (branch `pc/joint-modes`)

All six findings were right; none is disputed.

1. **Fixed: `stands` looked at the current acceleration without a jerk limit.** It now ignores it when the jerk limit is infinite, in program, contract (`still`) and spec, as `plan` does. The interface
   of `plan_joints` is unchanged, and so are `quiet` and `resting`. Six new fixed cases fail with the old library and pass now. `tests/attacks/joint_modes` proves that such a joint is not in the group (`free-stands`).
2. **Fixed: "the first" was not tested for `SpeedLimit`.** The checker refuses a later joint if an earlier one passes its limit for certain, with a unit test and a fixed case with two such joints.
3. **Fixed in the spec: "the first joint".** The C function looks for unknown modes and controls in all joints first, and Python for wrong types; the spec now says so. The behaviour is unchanged, and a test of the wrapper pins it.
4. **Fixed: "not read" for a joint that is off.** The header and the spec say "not used", and that the fields have to be initialized in C. Python accepts any target and limits there, as its text said.
5. **Fixed: the comments of `motion.h`** about null, about outputs that overlap, about who fills in a trajectory, and the place of `MOTION_NO_JOINT`.
6. **Fixed: the gaps of `check_joint_modes.py`.** An error after a permutation is judged by itself, `against` checks the reason of `SpeedLimit`, and there are cases for a line that takes too long only together,
   for several errors at once and for two joints over their limits.

## Merge with main (6724f117, with #86 to #89; branch `pc/joint-modes`)

- `motion`'s contract has one clause fewer on the route `position_state`, so one pattern in `joint_modes/proofs/Speed.antt` is shorter. No program or contract of `joint_modes` changed.
- `statements/` is in main's new form, written again by `tools/statements.py update`. The table of the attacks has the row of `recovery` last, so that main's "first nine rows" stay right.
- Main had added a second `_number` and `_state` to `python/motion/__init__.py` above the ones that are used. They had no effect and are not kept; its new messages are covered by those of this branch.

## Tests

On `pc/joint-modes` after the review and the merge with 6724f117, natively in Docker, all without a failure:

- `bazel build //...` with every proof; `statements.py check` (19 crates); all 16 attack packages and their 12 run tests; `rattle_proofs.sh check` and its own test.
- All 418 unit tests. One of them had expected the target of a joint that is off to be passed on to C; that changed on purpose (finding 4), and so did the test.
- `check_joint_modes.py`: 3,027 calls; against Ruckig 1,142 durations and 33,132 states, the worst relative difference 7.8e-13.
- The nine one-joint programs (`check.py --strict`, the range tests, the edge tests of the seven that have edges), multi_axis, fixed_duration, moving_axes and `recovery` with the
  comparison to Ruckig, the library against Ruckig, its words, `check_axes.py`, `check_controller.py`, malformed rows and stop accuracy.
- `stress_library.py` of #86, 50 s: 10,079 cases. `check_repeat.py`: 333 jobs. The library examples in C, C++, Python and Rust.

Not run: the CI workflow on GitHub, `tools/release.py`, the Lean proofs, `tests/pattern_refused.sh` and the other stress scripts of #86.

On `pc/joint-modes` after the merge with b33c35ec and with errors that name the joint, natively in Docker:

- `bazel build //...` with every proof; `statements.py check` (19 crates); the 16 attack packages; `rattle_proofs.sh check` and its own test.
- 294 unit tests. Two of them failed at first, because their table of job kinds did not have the new kind `joints` of `check_repeat.py`; the table now has it, and
  `one_sided` is tested for that kind too. `test_statements.py` has to run while no attack package is linked into `rattle/`.
- `check_joint_modes.py`: 3,016 calls, 0 failures, now with the joint of every error. It first found a sentence of the spec that said more than the program does (which of two causes of
  `CommonDuration` is named); the spec now says that either may be named.
- Against Ruckig: 1,142 durations and 33,132 states, 0 failures, the worst relative difference 7.8e-13.
- `check_repeat.py`: 322 jobs, 0 failures. The library examples in C, C++ and Python run.
- 37 checkers of the programs pass; `position` and `scurve` have no edge cases to check.

Before the merge with b33c35ec (#84, #85), on `pc/joint-modes`, natively in Docker: `bazel build //...` and all 16 attack packages with their run tests; `rattle_proofs.sh check` and
`.github/test_rattle_proofs.sh`; the statements of 18 crates; all 251 unit tests; `check.py --strict`, the range tests and the edge tests on the nine one-joint programs;
multi_axis, fixed_duration, and moving_axes and `recovery` with the comparison to Ruckig; `check_library.py` against Ruckig, `check_library_words.py`,
`check_axes.py`, `check_controller.py`, the new `check_joint_modes.py` with its comparison, malformed rows and stop accuracy; the library examples in C, C++, Python and Rust,
with the C test of the header. No failures at the end. On the way three tests of the statement lock failed, because their list of crates that rest on `velocity`'s spec did not have
`joint_modes`; it was added. On this PC Ruckig answers 7,247 of the 7,628 runs of the recovery comparison, and the notes of that crate say 7,253, measured on another machine.
Not run: the CI workflow on GitHub (it has a new step for the joint modes), `tools/release.py` and the Lean proofs.

On `pc/contract-attack-2`:


After the merge with e9c7535b, natively in Docker, all without a failure: `bazel build //...`; the 14 attack packages and their ten run
tests; `rattle_proofs.sh check` and `.github/test_rattle_proofs.sh`; all 241 unit tests; the statements of 17 crates; `check.py --strict`
and the range tests on the nine one-joint programs, and the edge tests of the seven that have edges; multi_axis (4,040 cases),
fixed_duration (6,000), and moving_axes and `recovery` with the comparison to Ruckig; `check_library.py` against Ruckig,
`check_library_words.py`, `check_axes.py`, `check_controller.py`, malformed rows and stop accuracy; the library examples in C, C++,
Python and Rust. Two failures on the way were not in the programs: a line link in `docs/lean-to-antt.md` had moved with
`position`'s spec (fixed), and the Ruckig image on this PC was older than main's harness (built anew).
By hand: `plan` from 0 to 2⁻⁷⁵, 2⁻¹⁰⁰ and 2⁻⁵⁰⁰ with limits 1 and no jerk limit stood still until its end before, and now is
half way at half time.
Not run: the CI workflow on GitHub, `tools/release.py` and the Lean proofs (#81 included).

Earlier tests, before that merge:

After the merge with eafd7b1c and the fixes above, natively in Docker, all without a failure: `bazel build //...`; the ten attack packages
and their six run tests; `rattle_proofs.sh check` and `.github/test_rattle_proofs.sh`; all 215 unit tests, with the statements;
`check.py --strict` and the range tests on the nine one-joint programs, and the edge tests of the seven that have edges; multi_axis,
fixed_duration, and moving_axes with the comparison to Ruckig; `check_library.py` against Ruckig, `check_library_words.py`,
`check_axes.py`, `check_controller.py`, malformed rows and stop accuracy; the library examples in C, C++, Python and Rust.
Not run: the CI workflow on GitHub (its attack step has new options, `BUILD_OPTIONS`), `tools/release.py` and the Lean proofs.

Earlier, after the fixes of review-1, natively in Docker: `bazel build //...`; the ten attack packages with the options of the CI step, and their
four run tests; `rattle_proofs.sh check`; the statements; all 209 unit tests; `check.py --strict` on the nine one-joint programs;
the range tests of eight and the edge tests of seven; multi_axis, fixed_duration and moving_axes with the comparison to Ruckig;
`check_axes.py`, `check_library.py`, `check_library_words.py`, malformed rows and stop accuracy. No failures. The 12 programs
and the shared library are byte-identical to those of 32ee3e70. The library examples were therefore not run again. The CI
workflow itself has not run: its step was only run by hand here.

Earlier, full check of the code merged with d06ee4c6, natively in Docker:

- `bazel build //...` (15 crates and their programs), all attack packages (ten there, twelve on `pc/contract-attack-2`), and `.github/rattle_proofs.sh check`, which finds
  no unproved module, axiom or proof-skipping target: exit 0.
- `tests/check.py --strict` on the nine one-joint programs (2,000 to 9,079 cases each) and `tests/range_test.py` on eight of them
  (all but position): no failures. The edge cases of `range_test.py`
  pass for the seven programs that have them.
- `tests/check_axes.py` of #76 (400 joint moves and 26 refusals): no failures.
- multi_axis 4,040 cases, fixed_duration 6,000 cases, moving_axes with the comparison to Ruckig: no failures.
- The shared library against Ruckig's durations (`tests/check_library.py`), the Python, C++ and Rust examples, and the check for
  malformed rows: no failures.
- The forged words of #72 (`tests/check_library_words.py`, 711 checks): no failures.
- `tests/stop_accuracy.py --expect` of #73 on its 20,000 ordinary and 16,151 whole-range stops: passes, with no stop past a limit,
  and the figures of main's table.
- All unit tests pass.
- Not run here: main's release packaging (`tools/release.py`), the CI script's own test and the Lean proofs.

The checkers had the same loose tolerances as the contracts for position_jerk, multi_axis, brake, scurve and the
moving-state solvers; they now also check against the move itself.

## Known gaps

- position_jerk_state still refuses some valid moves just under 7000 s: 547 of 2,614 generated near the cap, the farthest
  6.9e-13 s below it (`2437862780.7531767 0 0 677184.1057647713 201.1836321345132 5.91716565101509`). It is now documented and
  `rounded` limits it; the program is unchanged.
- position_jerk_general: for a very short move with large end accelerations, the error `precise` allows can be large next to
  the move. Only `found`, which is as complex as the program, fixes the answer there.
- position answers `0 < D < 2⁻⁷⁴` with a profile that does not move, and its contract permits that below `2⁻⁷⁴` only.

## Not done

- Hold swapped with cruise in position_jerk was checked by reading only.
- position was attacked only with standing still (its floor of `2⁻⁶⁴`); #72 holds the other session's fixes to it.
- What the `main.rt` files parse and print, such as the end state that brake reports, is outside the proofs, as before.
