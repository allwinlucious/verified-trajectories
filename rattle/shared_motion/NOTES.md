# The motion of a joint in a group

A motion of exactly a given duration is not a `Trajectory`: it can be a mix of two motions, each can have nine phases, and one phase is what the others leave of the duration.
This crate holds such a motion as plain numbers (`Shared`) and gives its state at a time. [spec/group-motion.md](../../spec/group-motion.md) says in words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT.

## What is proved

The functions are total. Everything is proved: no axioms, no unproved modules.

| Function | What is proved |
|---|---|
| `sample(motion, t)` | `Sampled`: the exact state at `t`, each number rounded toward zero, or a named refusal |
| `sample_cycle(motion, k, δ)` | the same at the exact product `k δ` |
| `formed(motion)` | true exactly if the numbers are such a motion |
| `blend(p, pf, T, joint, answer)` | `Blended`, `Keeps`, `Formed`: from an answer of [`moving_axes_general`](../moving_axes_general/NOTES.md) for `T`, a motion within the limits at every instant that ends at the target at `T` |
| `velocity_jerk`, `position_plain`, `velocity_plain` | `Levelled`, `Keeps…`, `Formed`: the same for the other three kinds, from an answer of [`fixed_duration_state`](../fixed_duration_state/NOTES.md) |


## How it is proved

The program walks in `σ = j t`, with the state `(a, j v, 6 j² p)`, over fractions with a power of two below. The solver states its motion over the real numbers in seconds.

| File | What it shows |
|---|---|
| [`Walk`](proofs/Walk.antt), [`Goals`](proofs/Goals.antt) | the program computes the walk of the spec, with numbers of bounded size |
| [`Transfer`](proofs/Transfer.antt) | a walk over phases in `σ` is the motion over the same phases in seconds |
| [`Rows`](proofs/Rows.antt) | the phases of a row are those that the solver states |
| [`Kept`](proofs/Kept.antt) | so the limits and the end that the solver promises hold for the walk |
| [`Bounds`](proofs/Bounds.antt) | no phase is longer than the motion, so every word of a row is finite |
| [`Blend`](proofs/Blend.antt) | these together, for each answer of the solver |
| [`Level`](proofs/Level.antt), [`Settled`](proofs/Settled.antt) | a motion to one level: where it stays and where it ends, for the other three kinds |

## Steps

`walk` calls itself once for each phase, at most 9 times. Each of the three numbers is rounded with `toward` of `motion`, a search of at most 88 probes
([table of loops](../../docs/determinism-and-running-time.md#every-loop-and-recursion)). So a state takes at most 18 steps of the walk and 264 probes. Nothing else repeats.

## Not done

No program, checker, comparison or measurement of time.
