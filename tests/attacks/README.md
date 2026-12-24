# Attacks on the published contracts

A proof only shows that a program meets its contract. It says nothing if the contract also admits a wrong program. So each
folder here holds deliberately wrong programs, and Rattle accepts them: they are proved to meet the clauses that a crate
published before. Beside them are proofs that the clauses added since refuse their answers.

If a contract changes, these packages show whether it still refuses the wrong programs. Nothing here is shipped: the
packages are linked into `rattle/` only while they build.

```sh
tests/attacks/run.sh                  # all of them
tests/attacks/run.sh axes multi_axis  # some; axes needs multi_axis beside it
```

This builds and proves the packages and runs the tests that six of them have, which show that the wrong answer is really
given. `BAZEL` names the command to use, `OPTIONS` the options of all its
commands and `BUILD_OPTIONS` those of the build alone. CI runs it after the other checks
([`rattle.yml`](../../.github/workflows/rattle.yml)).

## What was found

The first comment of each `src/lib.rt` (`src/attack.rt` for velocity and scurve) has the exact inputs.

| Folder | Wrong program that met the contract | Clause that refuses it |
|---|---|---|
| [velocity](velocity/src/attack.rt) | `with_duration` answers "accelerate at 0" for 0 to 1e-9 m/s in 1 s; `fastest` holds half the limit and stops half way | `even`, `full`, `steady` |
| [position_jerk](position_jerk/src/lib.rt) | jerk 0 for moves below 1e-8; 0.99 of the jerk for a move of 8e-7, so it stops 1 % short | `arrives` |
| [scurve](scurve/src/attack.rt) | stands still for a change below 2⁻⁹⁰⁰ m/s | `full`, `paced`, `measured` |
| [velocity_state](velocity_state/src/lib.rt), [position_state](position_state/src/lib.rt) | for a change of 1e-14 next to a limit of 5e8, drives the wrong way or stands still | `exact`, `pinned` |
| [brake](brake/src/lib.rt) | never brakes at 1e-7 m/s with a speed limit of 1e9 − 1; or speeds up instead | `stops` (and `full_jerk` for the first) |
| [position_jerk_state](position_jerk_state/src/lib.rt) | stands still for 2 s; refuses a move of exactly 7000 s | `arrives`, `rounded` |
| [position_jerk_general](position_jerk_general/src/lib.rt) | stands still for 2⁻⁵ s instead of moving 2⁻²⁰; swaps two jerks | `precise`, `found`; only `found` for the swap |
| [multi_axis](multi_axis/src/lib.rt) | a joint with a short move stands still; never returns; panics | `arrives`; `#[total]` |
| [axes](axes/src/lib.rt) | the library's `plan_axes`, and through it the C function `motion_plan_axes`, leaves out a joint that has at most 2⁻²⁷ to go | `Arrived` in `Planned` |
| [motion](motion/src/lib.rt) | the library's `plan` answers "do not move, for 0 s" to moves of at most 2⁻²⁷ from rest to rest | `RestKeeps`, `Arrives` in `RestSolved` |
| [fixed_duration](fixed_duration/src/lib.rt) | `fixed` and `moving` of moving_axes let a joint stand still for a move of 0.05 in 7000 s, with a speed limit of 9e8 that it cannot reach | `Sharp` |

They have one cause in common: an end error was allowed relative to the limits, to the longest joint or as a fixed length, so
a small move could be left out. The new clauses measure it by the move itself, or fix the answer word by word.

## What is proved to be refused

| Crate | Under the present contract |
|---|---|
| velocity_state, position_state, position_jerk_general | one result per input is admitted, and no other |
| position_jerk_state | one result per input and sign ([`Only.antt`](position_jerk_state/proofs/Only.antt)); a move that is exactly the direct ramp can be written with either sign |
| velocity | `fastest` admits only the program's own answer; `with_duration` too when the exact acceleration is within the limits |
| velocity, scurve, brake, position_jerk, multi_axis | no refusal of a move that takes at most 7000 s (`straight` of multi_axis: up to 1.6e-12 s of slack), and no motion slower than the stated error |
| position_jerk | no limit ignored, no wrong direction, no ramp swapped with hold or cruise |
| multi_axis | no joint over its limits, missing, extra or swapped |
| fixed_duration, moving_axes | no refusal of a duration that can be met, no answer to invalid input, no duration later than one that all joints can make, no row too few or too many |

## What is still open

- position_jerk: phase times can be traded where the duration is flat (one example: a ramp 1.46 % shorter). The move still
  arrives within its limits. That a hold cannot change places with a cruise was checked by reading, not proved.
- multi_axis `together`: a joint that is not the slowest may start harder than the program lets it, within its limits.
- position_jerk_general: for a very short move with large end accelerations the error that `precise` allows can be large next
  to the move. Only `found` fixes the answer there, and it is as long as the program.
- position_jerk_state refuses some valid moves within about 1e-12 s below 7000 s, as its spec says.
- fixed_duration and moving_axes: if no motion ends exactly on target after exactly `T`, a joint may still miss by `2⁻⁴⁶ V T`, also
  for a `V` that it cannot reach. So `moving_axes` may answer 0.0704 s for a move of 1e-6 with `V = 999999999`, where an exact
  motion takes 3.17 s. Closing this needs a change of the program ([spec](../../spec/fixed-duration.md)).
- `plan` of `rattle/motion` does not pass on what velocity_state, position_state and the moving-state solvers promise since the
  attacks. Its own bounds for these routes (`VelocityJerkKeeps`, `PlainKeeps`, `MovingKeeps`) are relative to the limits, as
  those of the solvers were, so a wrong `plan` that leaves out a small move is likely to meet them. No attack was written.
- position keeps an absolute end error of 2⁻⁶⁴ (`TrapezoidKeeps` in the library), because it answers moves below 2⁻⁷⁴ with a
  profile that does not move. It was not attacked.
- What the `main.rt` programs parse and print is outside the proofs.

## How the folders are built

Each package depends on the shipped libraries and holds no copy of a crate and no link to its sources. A wrong program calls
the real function where it needs one, and its proof uses only that function's published contract. So a change inside a crate
cannot break a package here; a change to a contract can, and then the package says whether the wrong answers are still refused.

- `axes` uses the wrong joints of `multi_axis`, and `motion` the resting row of `axes`, so they need those folders beside them.
- position_jerk_state also depends on fixed_duration, which publishes its lemmas about ramps (`specs.Lemmas`). `Only.antt`
  is built on them and on the published contract alone.
- `run.sh` first asks Bazel for targets with unproved modules, axioms or skipped proofs, and stops if there are any.
