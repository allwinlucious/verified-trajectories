# Report: attacks on the published contracts

State on 2026-12-24, in progress. An attack is a wrong program with the published `ensures` clauses that Rattle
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

velocity: the end velocity may miss by 1e-8 m/s for any change. The new clauses fix the acceleration and bound the end
error by `3·2⁻⁵³·|vf − v0| + 2⁻¹⁰⁰`. The real program meets them, and both wrong answers are proved to break them.
position_jerk: the end error was allowed 1e-8 and the jerk anything from 0 up. `arrives` says the end error is at most
`8·2⁻⁵³·d` and the jerk is the limit, also near 7000 s.
velocity_state and position_state: end errors are relative to the limits. `exact` says a fastest motion that reaches the
target exactly stands behind the answer, and each returned word is its phase time rounded down. `pinned` fixes the direction.
multi_axis: the end error was relative to the longest distance of all joints, plus 1.1e-8. `arrives` says each joint ends
within `17·2⁻⁵³·|d| + 2⁻¹⁰³⁵` of its own target. The last term is real: over 6900 s a move of 1e-315 needs a jerk below
the least binary64 number, and the program returns 0. After this, every published function is `#[total]`.
In every case the wrong answers are proved to break the new clauses. No solver algorithm changed.
As a control for velocity, `idle` with the clause `even` in its own contract no longer builds.

## No hole found

scurve: proved to be refused as published, on one input each: standing still, a jerk that does nothing, twice the jerk
limit, `None` or a refusal where there is an answer, a valid input called invalid. The slower motion was checked by
reading only: `Optimal` bounds the duration on both sides.

## Tests

After the merges: the exact checker of multi_axis on the native binary (4,040 cases, both attack inputs among them), and the
unit tests of the checkers, statements and doc links. tests/check.py and tests/check_multi_axis.py had the same absolute
floors as the contracts, so they were blind to these holes; both now check against the move itself.

## Not done yet

No wrong program was built for a slower motion or a false refusal for duration. By reading, the optimality clauses stop both.

motion's contract does not pass the new promises on: `RestKeeps` in rattle/motion/specs/Lib.antt keeps the 1e-8 floor.
No attack was written, and the crate is left to the other agent.

brake, position_jerk_state and position_jerk_general are being attacked. motion and position are left to the other agent.
