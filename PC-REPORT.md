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

## No hole found

scurve: proved to be refused as published, on one input each: standing still, a jerk that does nothing, twice the jerk
limit, `None` or a refusal where there is an answer, a valid input called invalid. The slower motion was checked by
reading only: `Optimal` bounds the duration on both sides.

## Tests

After all merges, natively in Docker: every crate and program (`bazel build //...`), every attack package, and CI's query for
unproved modules, axioms and proof-skipping targets (none). Range checks on the native binaries: brake 17,295 cases and
24 edges, velocity_state and position_state (`-n 1500` and the edges), position_jerk_state and position_jerk_general
(`-n 800`), multi_axis 4,040 cases; no failures. The checkers had the same loose tolerances as the contracts for
position_jerk, multi_axis, brake and the moving-state solvers; they now also check against the move itself.
All unit tests pass but one: `test_benchmark.py` expects "emulated" and this machine is native. That file was not changed.

## Known gaps

- position_jerk_state still refuses some valid moves just under 7000 s: 547 of 2,614 generated near the cap, the farthest
  6.9e-13 s below it (`2437862780.7531767 0 0 677184.1057647713 201.1836321345132 5.91716565101509`). It is now documented and
  `rounded` limits it; the program is unchanged.
- position_jerk_general: for a very short move with large end accelerations, the error `precise` allows can be large next to
  the move. Only `found`, which is as complex as the program, fixes the answer there.
- motion's contract does not pass the new promises on: `RestKeeps` in rattle/motion/specs/Lib.antt keeps the 1e-8 floor.
  No attack was written; motion and position are left to the other agent.

## Not done

- No second round of attacks against the strengthened contracts.
- Outside position_jerk_general, a slower motion and a false refusal were mostly checked by reading only.
- brake with reversed jerks (speeds up to about 2 v0) looks admissible under the old contract; it was not built.
- docs/status.toml has no milestone for this work, and the status pictures were not regenerated.
