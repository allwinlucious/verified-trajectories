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

This builds and proves the packages and runs the tests that seven of them have, which show that the wrong answer is really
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

One folder was written with its contracts, not after them: [reasons](reasons/src/lib.rt) holds wrong answers to the questions
why an input is refused, what the jerk is at a time and how long each joint needs alone. They never met a published
contract, and it is proved that none of them can meet the present ones where it differs from the library.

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
| motion's `check`, `check_axes`, `jerk` | one answer per input is admitted, and no other (a motion that takes no time has any jerk at the time 0) |
| motion's `shortest_times` | two admitted times differ by at most a relative 17·2⁻⁵² and 2⁻¹⁰⁷² s, before the rounding |

## What is still open

- position_jerk: phase times can be traded where the duration is flat (one example: a ramp 1.46 % shorter). The move still
  arrives within its limits. That a hold cannot change places with a cruise was checked by reading, not proved.
- multi_axis `together`: a joint that is not the slowest may start harder than the program lets it, within its limits.
- position_jerk_general: for a very short move with large end accelerations the error that `precise` allows can be large next
  to the move. Only `found` fixes the answer there, and it is as long as the program.
- position_jerk_state refuses some valid moves within about 1e-12 s below 7000 s, as its spec says.
- `plan` of `rattle/motion` keeps an end error of 1e-8 for moves from rest to rest (`RestKeeps`).
- Not attacked: position, fixed_duration, moving_axes and the rest of `rattle/motion`.
- What the `main.rt` programs parse and print is outside the proofs.

## How the folders are built

Each package depends on the shipped libraries and holds no copy of a crate and no link to its sources. A wrong program calls
the real function where it needs one, and its proof uses only that function's published contract. So a change inside a crate
cannot break a package here; a change to a contract can, and then the package says whether the wrong answers are still refused.

- `axes` uses the wrong joints of `multi_axis`, so it needs that folder beside it.
- position_jerk_state also depends on fixed_duration, which publishes its lemmas about ramps (`specs.Lemmas`). `Only.antt`
  is built on them and on the published contract alone.
- `run.sh` first asks Bazel for targets with unproved modules, axioms or skipped proofs, and stops if there are any.
