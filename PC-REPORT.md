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

The cause: the end velocity may miss by 1e-8 m/s for any change. The new clauses fix the acceleration and bound the end
error by `3·2⁻⁵³·|vf − v0| + 2⁻¹⁰⁰`. The real program meets them, and both wrong answers are proved to break them.
As a control, `idle` with the clause `even` in its own contract no longer builds.

## No hole found

scurve: proved to be refused as published, on one input each: standing still, a jerk that does nothing, twice the jerk
limit, `None` or a refusal where there is an answer, a valid input called invalid. The slower motion was checked by
reading only: `Optimal` bounds the duration on both sides.

## Not done yet

brake, velocity_state, position_state, position_jerk, multi_axis, position_jerk_state and position_jerk_general are
being attacked. motion and position are left to the other agent.
