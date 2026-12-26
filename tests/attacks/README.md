# Attacks on the published contracts

A proof only shows that a program meets its contract. It says nothing if the contract also admits a wrong program. So each
folder here but two holds deliberately wrong programs, and Rattle accepts them: they are proved to meet the clauses that a crate
published before. Beside them are proofs that the clauses added since refuse their answers. `joint_modes` and `joint_loop`
have only proofs of what the contract refuses: no wrong program was found for the first, and those for the second are in `new_joint_loop` and `last_joint`.

If a contract changes, these packages show whether it still refuses the wrong programs. Nothing here is shipped: the
packages are linked into `rattle/` only while they build.

```sh
tests/attacks/run.sh                  # all of them
tests/attacks/run.sh axes multi_axis  # some
```

This builds and proves the packages and runs the tests of those that have some (a `rattle_test` named `run`), which show that
the wrong answer is really given. `BAZEL` names the command to use, `OPTIONS` the options of all its
commands and `BUILD_OPTIONS` those of the build alone. CI runs it beside the other checks, once the crates are proved
([`rattle.yml`](../../.github/workflows/rattle.yml)).

## What was found

The first comment of each `src/lib.rt` (`src/attack.rt` for velocity and recovery) has the exact inputs.

| Folder | Wrong program that met the contract | Clause that refuses it |
|---|---|---|
| [velocity](velocity/src/attack.rt) | `with_duration` answers "accelerate at 0" for 0 to 1e-9 m/s in 1 s; `fastest` holds half the limit and stops half way | `even`, `full`, `steady` |
| [velocity](velocity/src/attack.rt), `shy` | no wrong motion, other bits: `None` where `with_duration` returns a profile, one rounding above the limit | `exact` |
| [position_jerk](position_jerk/src/lib.rt) | jerk 0 for moves below 1e-8; 0.99 of the jerk for a move of 8e-7, so it stops 1 % short | `arrives` |
| [position_jerk](position_jerk/src/lib.rt), `signed_zero` | no wrong motion, other bits: a jerk of -0.0 for a move of 0 m | `exact` |
| [recovery](recovery/src/attack.rt) | no wrong motion, other bits: "rising" for an axis at rest within symmetric limits, where `recover` says "falling" | `exact` |
| [velocity_state](velocity_state/src/lib.rt) | for a change of 1e-14 next to a limit of 5e8, of the velocity or of the position, drives the wrong way or stands still | `exact`, `pinned` |
| [velocity_state](velocity_state/src/sides.rt), `upper_both` and `smaller_both` | none: written with the contract for limits per direction, which they never met. With `a_min = −1`, `a_max = 2`: `a_max` in both directions drives the acceleration down to −2; the smaller limit in both takes 5.25 s for a change that takes 3 s. Each keeps the contract for one limit, for the limit it took (its clause `one_limit`, proved) | `limits` for the first, `exact` for both; `exact` also refuses the change of 1e-14 driven the wrong way or not at all under `a_max = 5e8`, whatever `a_min` is ([`Sides.antt`](velocity_state/proofs/Sides.antt)) |
| [velocity_state](velocity_state/src/sides.rt), `never_shortened` and `shortened_too_far` | none: written with the rule for the last ramp under limits per direction, which they never met. With `a_min = −1e-6` and `a_max` near `1e9`, to a target at `a_min`: the last ramp with the exact time rounded down, as the program had it before the rule, ends 11 % past `a_min`; or it is one word shorter than the limit asks | `limits` and `exact` for the first, `exact` for the second ([`Sides.antt`](velocity_state/proofs/Sides.antt)) |
| [velocity_state](velocity_state/src/stops.rt), the protective stop | none: written with its contract, which they never met. `no_test` is the solver to rest without a test of the start, and passes `v_max`; `one_limit` takes `v_max` for both directions, and passes `v_min`; `cautious` refuses every start with an acceleration; `gentle` stops with the smaller acceleration limit, 5.25 s instead of 3 s | `speed` for the first two, `optimal` for `cautious`, `exact` for `gentle` ([`Stops.antt`](velocity_state/proofs/Stops.antt)) |
| [brake](brake/src/lib.rt) | never brakes at 1e-7 m/s with a speed limit of 1e9 − 1; or speeds up instead | `stops` (and `full_jerk` for the first) |
| [brake](brake/src/wrong.rt), `signed_zero` | no wrong motion, other bits: a hold time of -0.0 where `stop` says 0.0 | `exact` |
| [position_jerk_general](position_jerk_general/src/lib.rt) | stands still for 2⁻⁵ s instead of moving 2⁻²⁰; swaps two jerks | `precise`, `found`; only `found` for the swap |
| [position_jerk_directional](position_jerk_directional/src/lib.rt) | none: its contract was written after the others. Planted: a row that stands still for the least time on a move of 2⁻²⁰ under limits of ±2²⁹ | `optimal` (the end may miss a part of the row's own pace, not of a limit), `found` |
| [position_jerk_directional](position_jerk_directional/src/wrong.rt), `keeps_the_acceleration` | found by a review of the contract, not in the program: on a move of 9.8e-13 between two accelerations of 1, a row that keeps the acceleration and never uses the jerk misses the target speed by 2.0e-13. The first `optimal` admitted it, because its pace contained `a0²/J` | `optimal`, whose pace is now the row's end speeds and changes of speed; `found` |
| [multi_axis](multi_axis/src/lib.rt) | a joint with a short move stands still; never returns; panics | `arrives`; `#[total]` |
| [multi_axis](multi_axis/src/lib.rt), `signed_zero` | no wrong motion, other bits: a hold time of -0.0 for a single joint | `exact` |
| [multi_axis](multi_axis/src/wrong.rt), `silent_first` | no wrong word: a search that tries every word in turn, up to 4.7e18 of them, and reports 0 probes | `count` |
| [controller](controller/src/lib.rt) | no wrong motion, other bits: a new controller whose unused stored motion has the row 1 | `Built`, which names every field |
| [new_joint_loop](new_joint_loop/src/lib.rt) | no wrong motion, other bits: a new controller for several joints with the count 1 in an unused place | `Built`, which names every field |
| [group_motion](group_motion/src/lib.rt), `late` | no wrong motion, but a wrong error: `sample` of a group's motion says for the time NaN that the group takes too long (`TrajectoryDuration`) | `Sampled` and `SampledCycle` of shared_motion, which name the error |
| [group_motion](group_motion/src/lib.rt), `last_named` | no wrong motion: `together` names the last joint without a question, where the spec promises the first | `First-unasked` in `Refused` |
| [group_motion](group_motion/src/lib.rt), `noisy` | no wrong motion, other bits: a motion without a jerk limit with a weight in its unused words | `Unused` in `Levelled` of shared_motion |
| [stop](stop/src/lib.rt), `signed_zero` | no wrong motion, other bits: the library's `stop` with a hold time of -0.0 | `Stops`, which names brake's profile ([`signed-zero-refused`](stop/proofs/Lib.antt)), and `only` |
| [stop](stop/src/lib.rt), `ramp` | no wrong motion, other bits: from a state outside the limits without acceleration, velocity_state's stop where `stop` returns position's | `Takes` in `Stops`, which names position's answer ([`ramp-refused`](stop/proofs/Lib.antt)), and `only` |
| [stop](stop/src/other.rt), `uncounted` | no wrong motion: the counters of words and steps stay as they were | `tries`: an answer that needed a search has tried two words or more |
| [last_joint](last_joint/src/wrong.rt), `last_refused` | no wrong motion, another error: of several joints that cannot stop, the last is named and not the first | `Stopped`, in which every joint before the one named has a stop ([`later-joint-refused`](joint_loop/proofs/Refused.antt)), and `only` |
| [axes](axes/src/lib.rt) | the library's `plan_axes`, and through it the C function `motion_plan_axes`, leaves out a joint that has at most 2⁻²⁷ to go | `Arrived` in `Planned` |
| [motion](motion/src/wrong.rt) | the library's `plan` answers "do not move, for 0 s" to moves of at most 2⁻²⁷ from rest to rest | `RestKeeps`, `Arrives` in `RestSolved` |
| [unlimited](unlimited/src/lib.rt) | with infinite or zero limits: refuses everything for its range, calls every move impossible or every input invalid, says that every joint is there already, plans with a limit of 1 where there is none, or takes a limit that is not a number for a missing one. For many inputs the first contract allowed these answers, except the limit of 1 | the kind of the input in every clause; the named check of `LimitRange`; `stand` and `Quickest` for the limit of 1 |
| [limits](limits/src/wrong.rt) | the library with infinite or zero limits: answers `InvalidInput` to all of them, as `plan` did before; plans with the largest number below 1e9 where there is no limit, so a motion with jumps of the speed speeds up instead and is not the shortest; answers `Unbounded` to an input with neither an acceleration nor a jerk limit but a speed limit, as `plan` did before; gives that motion the joint's own speed; says that a joint that must not move is at its target already; plans anew in every cycle of a loop, which ends halfway in `NoMotion`. The first two meet the clause `safe`, the second also `planned` for the limits it put in | `Leapt` for the motion with jumps; the kind of the input in `Opened`, a part of `planned`; `Holdable` for the last |
| [group_limits](group_limits/src/wrong.rt) | for joints that arrive together, of which one has no speed or acceleration limit: refuses it as an invalid input; plans with the largest number below 1e9 and does not test whether that was in the way, so it calls a slower motion the shortest, or says that all take more than 7000 s; answers `LimitRange` whenever a limit is missing, or although the other joints need the time that was found by themselves; answers `Line` for joints on a line of which only that number is in the way. For a joint with a zero limit, which has one duration: gives the group the least time of the others, or refuses it as too long although all can take that time. For a speed that jumps: lets it jump where an acceleration or a jerk limit forbids it, or keeps the speed 0 of the start | `Asked` through `stood`; `Soonest` and `Never`, under the real limits; `Tight` for `LimitRange`, with `Spare` in it; `Barred` for `Line`; `On-time` and `Never` for a zero limit; `Smooth`, which is proved of every answer, and `KeepsPositionJumps` for a jump |
| [position](position/src/lib.rt) | stands still for the least time for a move of 2⁻⁶⁵ | the distance error in `checked`, now a share of the move from 2⁻⁷⁴ on |
| [position](position/src/wrong.rt), for a requested duration | starts at the full acceleration where 2/3 of it does; does not move for a distance of 2⁻⁸⁰ | `exact`, which names one result per input |
| [position](position/proofs/Ends.antt), between two velocities | stands still for a change of any size, takes longer than a real motion, refuses a change that a real motion makes in 7000 s, or calls a valid input invalid | `answer` of `between` |
| [routes](routes/src/lib.rt) | the library's `plan` does not begin a small move, on each of the routes velocity_state (for a velocity and for a position), position_jerk_general and position | the solvers' newer clauses in `planned`; the motion's own size in `safe` |
| [replan](replan/src/wrong.rt) | the library's `replan` keeps a motion that the state is not on: with a cycle time of 2 ms after 1000 cycles of 1 ms, the next command jumps by 0.5 m | `On-way` in `Holdable`: the state is the sample at `count * cycle` |
| [replan](replan/src/wrong.rt), `goes_on` with new limits | a caller with one input struct lowers `v_max` from 1 to 0.6 m/s on the way, and the motion held goes on to 1 m/s | the input that a motion was planned for is held with it: `same held.input now` in `Holdable`, and `Always now` of a kept rest |
| [outside](outside/src/wrong.rt), `today` | every start outside the limits is refused, as before [spec/start-outside.md](../../spec/start-outside.md) | `¬ (Out i)` beside a refusal of motion's plan in `Planned`; `refusal-has-a-reason`: a refusal has to be that of the way back or of the main part |
| [outside](outside/src/wrong.rt), `drops` | the way back is planned and left out, so the first sample jumps from 2 to 1 m/s | `m.lead ≡ none` and the row of motion's plan from the input's own state, or a `Way`: `jump_refused` |
| [outside](outside/src/wrong.rt), `waits` | the joint stays outside for one binary64 step longer than needed | `Shed`: one length only (`one-way-back`) |
| [outside](outside/src/wrong.rt), `follows` | the way back goes on after `v_max` has changed | `same held.input now` in `Holdable`: `faster` |
| [outside_joints](outside_joints/src/wrong.rt), `today` | a list with a joint outside its limits is refused, as before | `refusal-has-a-reason`: a refusal has to be one of the ways back, of the main parts, or of a speed after a joint's end |
| [outside_joints](outside_joints/src/wrong.rt), `jumps` | the way back of a joint is planned and left out, so it jumps to its limit | `way-back-is-there` |
| [outside_joints](outside_joints/src/wrong.rt), `patient` | the group arrives later than it could | `no-later`: no answer after a time at which every joint has an exact motion |
| [outside_joints](outside_joints/src/wrong.rt), `scatters` | each joint on a line gets back by its own fastest way, so the line is left | `Starts`, with one pair of times for all on the line: `one-time` |
| [outside_joints](outside_joints/src/wrong.rt), `lets_go` | a joint on the line follows the one that leads although it is outside its own limits after the way back | `Along` in `Follows`: `lands-within` |
| [outside_joints](outside_joints/src/wrong.rt), `gives_up` | a group that waits for a way back is refused because a joint has no speed or acceleration limit, or a zero one, as before | `Refused`: a motion of the joint that is named might pass the number that stands for its limit (`needs-a-doubt`) |
| [outside_joints](outside_joints/src/wrong.rt), `hasty` | a line is refused because the speeds at the start tell no ratio, though the accelerations or the targets do | `Untold`: no joint is named while some number puts all on the line (`some-number-tells`). `Tells`: speeds that are only rounding give no ratio (`rounding-tells-nothing`) |
| [late](late/src/wrong.rt) | with raised limits against a detour: raises without need, takes the largest raise although one unit less is enough, raises above the cap, or keeps the detour, for one joint and for a group. Written with the contract, they never met it | `Kept`, `Raised`, `Least` and `Useless` in `Planned` and `Arranged` of the two `Raise.antt`. The motion of the first joint shows the raise |
| [fixed_duration_state](fixed_duration_state/src/lib.rt) | `fixed` leaves a joint that has to go 1 m, or to gain 1 m/s, where it is, and another one says of every duration that it is impossible | the bound on the end of the motion, `Never` for a refusal |
| [fixed_duration_general](fixed_duration_general/src/lib.rt) | `fixed`, and `moving` of moving_axes_general, remove an acceleration of 131072 in a quarter of a millisecond and then stand still for 7000 s, 0.85 m short of the target | `NoMiddle`; the clauses for a middle refuse the same rows in the other form |
| [fixed_duration_general](fixed_duration_general/src/gaps.rt) | `early`: `moving` answers one joint with 1026 s, a duration that the solver for one joint refuses | `Answered` |
| [fixed_duration_general](fixed_duration_general/src/gaps.rt) | `keeps`: `fixed` keeps the speed 1 where `1 − 2⁻⁴⁴` is asked for at the end, for a target `2⁻⁴⁴` beyond reach, and names a `P` four times that of the program | `last`: the solver finds nothing at `P / 2`. For a target within reach the older clauses refuse it already |
| [fixed_duration_general](fixed_duration_general/src/gaps.rt) | `drifts`: `fixed` removes the acceleration at the start and then keeps the speed 1 where `1 − 2⁻⁴³` is asked for, and calls it a whole motion, for a target just beyond the reach of a middle. It met `last` as it was first | `Alone` in `last`: the solver has no middle |
| [durations](durations/src/lib.rt) | with a minimum duration or whole cycles: always takes 7000 s, ignores the minimum, takes too many cycles, or refuses everything. These met only the contract without one clause, never the published one | `Shortest`, `value m ≼ value t`, `Fewest`, and `Shortest` of a refusal |
| [durations](durations/src/carried.rt) | `loose` and `loose_cycles`: `minimum` and `cycles` with the motions of `keeps` and `drifts`; `sooner`: `minimum` with the duration of `early` | `Lasts` and `Answered` |
| [velocity_state](velocity_state/src/elsewhere.rt), [position_jerk_general](position_jerk_general/src/elsewhere.rt) | the first [tolerance at a jump of `T*`](../../spec/position-state-1dof.md#near-a-jump-of-t), between ends at rest: the wrong way, half-way, or not at all | `Jump` in `Aside` |
| [position_jerk_directional](position_jerk_directional/src/two_ends.rt), `two_ends` | the same tolerance with limits per direction, at its five listed motions: the wrong way and not at all under limits near 1e9, the short motion for a target 12 and 18 numbers beyond its end, and 12 numbers beyond the end of a crest | `jumps` and `Rounding` in `Aside`, and `Exact` for the displacement itself: for every input, where `jumps` fails at two numbers that enclose the allowance ([`TwoEnds.antt`](position_jerk_directional/proofs/TwoEnds.antt)) |
| `two_ends.rt` in the same two, and [motion](motion/src/two_ends.rt) for the library's `plan` | the second one, between two ends far from 0 or next to rest: the wrong way, twice as far, or not at all | `Beside` and `Slower` (only the direct motion, across a jump of 2⁻¹⁰) and `Rounding` in `Aside` |
| [position_jerk_general](position_jerk_general/src/two_ends.rt), `past_the_tolerance_after_a_pause` | the motion after a pause, 0.53 s instead of 1.61 s, for a target 12 steps short of its end where a rounding error is 10.6 | `Rounding` in `Aside` |
| [recovery](recovery/src/lib.rt) | answers each phase of 0 s as −0.0 s; a caller that orders the words takes that for the longest time | `plain` |
| [queries](queries/src/jerk.rt), `src/jerk.rt` | answers about the jerk of a joint of a group that its first contract refuses already: the jerk without the joint's scale, that of one of the two rows, and that of the phase that ends at the time | `Jerked` of shared_motion; [`one_jerk.rt`](queries/src/one_jerk.rt) proves that it admits one answer |
| [queries](queries/src/spans.rt), `src/spans.rt` | answers about the duration of a whole plan that its first contract refuses already: the duration of the first joint for that of all, and the right one without a word of a joint that arrives before the others | `First-of` and `Last-of` in `Spans` of outside_joints; [`Span.antt`](outside_joints/proofs/Span.antt) proves that it admits one answer |
| [queries](queries/src/wrong.rt) | answers that the first contract refuses already, no program that met it: the extrema at the two ends of a motion that turns between them, the greatest position rounded down, the last time at a place for the first, "never", or a NaN for a time, a speed without its sign, for a joint of a group the motion without its scale or of one of its two rows, the speed of the state before a motion whose speed jumps, and phases that take no time | `Extremes`, `Answered`, `SpeedAnswered` and `Phased`, and the same four for a group; [`only.rt`](queries/src/only.rt) proves that each admits one answer, word for word |

On `plan_joints` no such program was found: [joint_modes](joint_modes/src/lib.rt) holds only proofs of what its contract refuses.

Two folders were written with their contracts, not after them. [late](late/src/lib.rt) is in the table. [reasons](reasons/src/lib.rt) holds wrong answers to the questions
why an input is refused, what the jerk is at a time and how long each joint needs alone. They never met a published
contract, and it is proved that none of them can meet the present ones where it differs from the library.

The rows have one cause in common, but for the first of `durations`, `sooner` there, that of `fixed_duration_state`, `early` of fixed_duration_general, the two about a jump of `T*` (`elsewhere.rt` and `two_ends.rt`), `plain` of recovery, the fourteen that say "no wrong motion"
and the one that says "no wrong word": an end error was allowed relative to the limits, to the longest joint, to an acceleration that hardly lasts or as a fixed length, so
a small move could be left out. The new clauses measure it by the move itself, or fix the answer word by word.

## What is proved to be refused

| Crate | Under the present contract |
|---|---|
| velocity, position_jerk, multi_axis, brake, recovery, and `controller` of the crate controller | one result per input is admitted, and no other |
| `stop`, `protective_stop`, and `protective_stop` of the loop for several joints | one result for every state that is not outside the limits given, and for all limits, is admitted, and no other |
| outside | no way back that is faster than its start, the speed limit with 2⁻¹⁸ of room, and what the acceleration of the start still adds ([`no-faster`](outside/proofs/Lib.antt)). `flung` is a start so far outside that rounding broke this: it is refused |
| outside_joints | every joint of a group has the same duration, the same word ([`one-duration`](outside_joints/proofs/Lib.antt)), and any motion has one, with its way back ([`Span.antt`](outside_joints/proofs/Span.antt)) |
| velocity_state (`fastest` and `between`), position_jerk_general | one result per input is admitted, and no other, except next to a jump of `T*`: there also the one for the end of the direct motion, for position_jerk_general of any motion for which `jumps` holds |
| position_jerk_directional | one displacement that the result stands for, the one asked for or one next to it across a jump of the least time, and one result for that displacement, and no other ([`Only.antt`](position_jerk_directional/proofs/Only.antt)). For any input: no answer that saves `5·2⁻¹²` of the time where no listed motion ends within `2⁻¹⁰` of the move, or none within `2⁻⁴⁹` of the sizes of the two positions |
| velocity_state | for any input: no answer that saves 2⁻¹⁰ of the time, when the direct motion ends further from the target than 2⁻¹⁰ of the move |
| position_jerk_general | for any input: no answer that saves 2⁻¹⁰ of the time, when `jumps` holds for no displacement within 2⁻¹⁰ of the move from the target, or for none within a rounding error of the two ends. Where the direct motion ends does not decide it: another of the [five motions](../../spec/position-jerk-general-1dof.md#near-a-jump-of-t) can end at the target |
| `plan`, on the routes of those two solvers | the same as for the solver of the route, but only where it hands the limits on unchanged: the state at the start is within them, and on the jerk-limited position route `a0` is the word 0 (`-0.0` is not). Nothing is proved here for a limit that `plan` raised, or for another `a0` on that route. The refusals are about one solve, which every answer of `plan` is, under the limits as given or raised. |
| unlimited | for every input and all four calls, only the answers of its kind ([`Kinds.antt`](unlimited/lemmas/Kinds.antt)): only `InvalidInput` for a number that is NaN or infinite, only 0 s at the target, and so on. No `LimitRange` for usual limits, nor without an acceleration limit if the speed limit keeps the acceleration small; no `NoMotion` or `TrajectoryDuration` if there is a motion or one of at most 7000 s; no other stand-in than the largest number below 1e9; no duration longer than the least under the real limits beyond rounding |
| `plan`, with an infinite or a zero limit | for position control, and for velocity control with a jerk limit: only the answers of the input's kind ([`Kinds.antt`](limits/proofs/Kinds.antt)). `NoMotion` only if there is no motion and always then, `Unbounded` exactly for an input with neither the acceleration nor the jerk limited that is not at its target and has no speed limit either (that such an input has no shortest duration is not proved); with a speed limit the constant speed at that limit for `\|pf − p0\| / v`, and no other, 0 s only at the target |
| velocity, position between two ends, brake, position_jerk, multi_axis | no refusal of a move that takes at most 7000 s (`straight` of multi_axis: up to 1.6e-12 s of slack), and no motion slower than the stated error |
| recovery | no error where there is a recovery, no standing still and no other duration than the least, up to rounding ([`Refused.antt`](recovery/proofs/Refused.antt)) |
| position_jerk | no limit ignored, no wrong direction, no ramp swapped with hold or cruise |
| joint_modes | no error `Line` for a group from rest to rest, for one with fewer than two joints on the line, or with the name of another joint, no unnamed refusal without a group, no group off its line, also if it moves: all joints on it at one share of their ways and speeds at every instant ([`Lines.antt`](joint_modes/proofs/Lines.antt)), no error `Line` for a joint with the numbers of the reference or while some number puts all on the line, no other motion for a joint outside the group, no joint that is off and changes its acceleration, no unreported speed over the limit and no false `SpeedLimit`, one motion for each joint, no joint of a group with less than its request asks for or with another end acceleration, no motion shared with a group that ends off its own joint's target ([`Refused.antt`](joint_modes/proofs/Refused.antt)). All motions that a group in motion shares have one duration, which keeps to the minimum or belongs to the number of cycles ([`Together.antt`](joint_modes/proofs/Together.antt)). `sample`, `sample_cycle` and `duration`: one answer is admitted, and no other ([`Samples.antt`](joint_modes/proofs/Samples.antt)). The mode `all_if_moving`: as `Time` for every joint that has it if one of the list arrives moving, and else as `Independent`, and no other joint changed ([`Settled.antt`](joint_modes/proofs/Settled.antt)) |
| joint_loop | no error that changes the controller, no unchanged joint planned again or losing a cycle because of another, no changed joint that goes on with its old motion, nor any joint after another timing, no joint planned without the timing, no jump and no new plan with another cycle time, no stop that skips a joint, reads the input or is refused with `Line` or `SpeedLimit`, no joint over its speed limit without an error when some joint is planned, no other error than `InvalidInput` while nothing is planned, no "all finished" while a joint moves, no state that is not the sample of the joint's motion, its own or one shared with a group, no joint that has finished off its target ([`Refused.antt`](joint_loop/proofs/Refused.antt)). In C: no error that changes the head, a motion held, the output or the flags, and no request that a stop reads ([`Calls.antt`](joint_loop/proofs/Calls.antt)) |
| multi_axis | no joint over its limits, missing, extra or swapped |
| durations | no motion of a joint with a jerk limit that its solver would improve, in the two examples and in both settings ([`Carried.antt`](durations/proofs/Carried.antt)); no duration later, and no more cycles, than one in which all joints have an exact motion, and no refusal if there is one |
| group_limits | for joints without a speed or acceleration limit: no refusal as an invalid input, no duration later than a motion under the real limits, no refusal as too long if there is one up to 7000 s, no `LimitRange` if the test passes or the other joints need the time by themselves, and no `Line` if the joints are on one and their reference breaks no rule without the limit that it lacks. No duration that a joint with a zero limit does not take, and no jump of the speed under an acceleration or a jerk limit ([`Refused.antt`](group_limits/proofs/Refused.antt)) |
| fixed_duration_state | no joint that stays where it is, in either direction, alone or in a list of `any_joints` |
| fixed_duration_general | no motion that removes the end acceleration and stands still, in either form, for every limit `P` and every weight. No answer from rest to rest that misses the target by more than `2⁻³⁴` of the distance, or ends faster than `2⁻³⁶` of the mean speed ([`Rest.antt`](fixed_duration_general/proofs/Rest.antt)), but for a `P` of at most `2⁻³⁹⁹` and a `T` below `2⁻¹⁰²² (1 + 1/J)`. For any states at the ends no answer that misses by more than `2⁻²⁷ (abs D + (abs v0 + abs vf) T + (abs a0 + abs af) T²)`, and a much smaller bound away from the speed limit ([`Ends.antt`](fixed_duration_general/proofs/Ends.antt), in words in the [spec](../../spec/fixed-duration-general.md)) |
| motion's `check`, `check_axes`, `jerk` | one answer per input is admitted, and no other |
| motion's `shortest_times` | two admitted times differ by at most a relative 17·2⁻⁵² and 2⁻¹⁰⁷² s, before the rounding |
| position | any result but one per input, for the fastest motion and for a requested duration: its clause `exact` names it |
| controller | an error that changes the controller; a new plan, or a lost cycle, while the input is the expected one; an answer from the old motion after the input or the timing changed; a motion that the timing does not allow, or an answer to a timing that is none; an instant moved without whole cycles; after a way back, an end of whole cycles in the last cycle of the main part alone, or a stop refused because the state is outside; with another cycle time a jump, a new plan or a cycle time out of range; `finished` too early or too late; a stop that reads its input; from a state within the limits, a stop refused though it takes at most 7000 s, or an accepted stop that leaves the limits or does not end at rest up to the stated error ([`Refused.antt`](controller/proofs/Refused.antt)). No wrong program was found. What a new controller holds was open, without effect on any answer or error (`idle-forgets`, `idle-refuses`); `Built` names it now |

## What is still open

- position_jerk_general: for a very short move with large end accelerations the error that `precise` allows can be large next
  to the move. Only `found` fixes the answer there, and it is as long as the program.
- position_jerk_general: next to a jump of `T*` the contract allows the short motion and the detour to the exact target. A program that always
  takes the detour is not refused; [`stress_direct.py`](../stress_direct.py) fails on it. Next to a single ramp whose acceleration keeps its sign and that ends at no binary64 number,
  and for some targets at or near displacement 0, the contract allows only the detour.
- position_jerk_directional: under `optimal` alone two rows are proved to be refused, the one that stands still and the
  one that keeps its acceleration on a short move between two accelerations. A row the wrong way or one that stops
  early is refused by `found` on every input, and by the exact checker
  (`tests/check_position_jerk_directional.py selftest`) on examples.
  **`optimal` admits a row that misses a change of speed below `2⁻⁴¹` of the two end speeds**, since its pace contains
  them: from `2²⁹` to `2²⁹ + 2⁻²⁰` over `2²⁰ + 2⁻³⁰` with `J = 1`, a row that keeps its speed for the least time misses the
  target speed by 8 steps of binary64. `found` refuses it, and the checker by a smaller bound from the row's changes
  of speed alone, which is tested and not proved. The row is in the checker's `selftest`.
- fixed_duration_general and moving_axes_general: a joint that starts or ends at a speed may miss by `2⁻⁵⁰` of the speeds times `T`, also when its
  distance is much smaller. With every joint within its tolerance, a common duration may be earlier than an exact one. Their spec gives the reasons.
- fixed_duration_general, moving_axes_general and durations: for every target that a whole motion reaches and no middle does, a joint with an acceleration at an end may ignore a change
  of the end speed up to `2⁻⁴³ min(P T, V)` ([spec](../../spec/fixed-duration-general.md#errors-relative-to-the-motion), *Why 9 is there*).
- The library's `plan` promises of position's answers only `Checked` and `Least`, not `exact`. For a fastest move that never cruises these
  leave the ramp open by a little, because the distance hardly changes with the ramp there: for `d = 1`, `v = 10`, `a = 1` the profile
  `t = 2`, `r = 1 − 3·10⁻⁸`, `k = 1` misses by `9·10⁻¹⁶`, which is allowed. position's own `exact` refuses it.
- What the `main.rt` programs parse and print is outside the proofs.
- stop: a `stop_counted` that reports 2 words and 2 steps for every stop with a search meets every clause ([`undercounted`](stop/src/other.rt)); the package's tests tell it from
  the library.
- joint_loop: if several joints cause an error in an `update`, the contract lets any of them be named; the program names the first. For a stop the contract
  names the first.

## How the folders are built

Each package depends on the shipped libraries and holds no copy of a crate and no link to its sources. A wrong program calls
the real function where it needs one, and its proof uses only that function's published contract. So a change inside a crate
cannot break a package here; a change to a contract can, and then the package says whether the wrong answers are still refused.

- `replan` uses the lemmas of `routes` on the order of words (`specs.Lemmas.Words`).
- `durations` uses the wrong programs of `fixed_duration_general`.
- `axes` uses the wrong joints of `multi_axis`. `motion` uses the resting row of `axes` and the wrong answers of the three solvers
  for moving states, and `routes` those answers too. `position` holds what the library promised of position's answers, for
  `motion` and `routes`. So `run.sh` links all folders.
- `run.sh` first asks Bazel for targets with unproved modules, axioms or skipped proofs, and stops if there are any.
