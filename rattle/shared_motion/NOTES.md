# The motion of a joint in a group

A motion of exactly a given duration is not a `Trajectory`: it can be a mix of two motions, each can have nine phases, and one phase is what the others leave of the duration.
This crate holds such a motion as plain numbers (`Shared`) and gives its state at a time. [The specification](../../spec/motion.md#promise-arriving-together) says in words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT.

## What is proved

The functions are total. Everything is proved: no axioms, no unproved modules.

| Function | What is proved |
|---|---|
| `sample(motion, t)` | `Sampled`: the exact state at `t`, each number rounded toward zero, or the refusal `InvalidInput` |
| `sample_cycle(motion, k, δ)` | the same at the exact product `k δ` |
| `sample_cycle_counted(motion, k, δ)` | the same, at most 300 words tried in its three searches, and at most 336 limbs in its longest exact result |
| `jerk(motion, t)`, `jerk_at(motion, t)` | `Jerked`, `JerkAt`: the rate at which the exact acceleration changes right after `t`, rounded toward zero, or the refusal `InvalidInput`. That it is within the jerk limit is not stated. `jerk_at` takes an exact time, as the control loop has it |
| `formed(motion)` | true exactly if the numbers are such a motion |
| `blend(p, pf, T, joint, answer)` | `Blended`, `Keeps`, `Formed`, `Spanned`: from an answer of [`moving_axes_general`](../moving_axes_general/NOTES.md) for `T`, a motion within the limits at every instant that ends at the target at `T` |
| `velocity_jerk`, `position_plain`, `velocity_plain` | `Levelled`, `Keeps…`, `Formed`, `Spanned`: the same for the other three kinds, from an answer of [`fixed_duration_state`](../fixed_duration_state/NOTES.md). The words that these kinds do not use are 0 (`Unused`) |
| `position_jumps` | `Levelled`, `KeepsPositionJumps`, `Formed`, `Spanned`: one constant speed within the limit from `t = 0` on, where the speed may jump |
| `coast` | `Ends`, `Constant`, `Formed`, `Spanned`: the motion at one constant acceleration, exactly, for a joint with a zero limit |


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
| [`Level`](proofs/Level.antt), [`Settled`](proofs/Settled.antt), [`Coast`](proofs/Coast.antt) | a motion to one level: where it stays and where it ends, for the other kinds |

## Steps

`walk` calls itself once for each phase, at most 9 times, and the loop `turning` of the jerk runs as often for each row. Each of the three numbers is rounded with `toward` of `motion`, a search of at most 88 probes
([table of loops](../../docs/determinism-and-running-time.md#every-loop-and-recursion)). So a state takes at most 18 steps of the walk and 264 probes, which `sample_cycle_counted` counts. The jerk takes one such search, of at most 88 probes, whose words nothing counts. Nothing else repeats.
The work on the exact numbers has a proved limit: at most 2,432,867 steps for the state (`steps` of `sample_cycle_counted`) and 241,244 for the jerk, its search included (`steps` of `jerk_at`), with the
proofs in [`Steps`](proofs/Steps.antt) ([what a step is](../../docs/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)).

## Memory and time

The exact numbers are in the buffers of [`ramps::fixed`](../ramps/NOTES.md#numbers-without-the-heap), and the phases of a row in an array of nine that the caller lends, so a sample
asks for no memory. That is tested ([`tests/check_cycle_cost.py`](../../tests/check_cycle_cost.py)), not proved. The clauses `reach` follow each number through the walk: at most
103 limbs below the point and 159 above it after nine phases, 120 and 178 after the weight of two rows, 137 and 199 for the state times the denominator that is rounded.
Every sample is on exact numbers. Trying enclosures first, as `motion` does, is not done.

Natively (Intel Xeon 2.20 GHz, 2026-12-25) the usual sample takes 6.3 µs and the slowest seen 28 µs; on numbers of the heap it was 3.6 and 20 µs, with the same bits
([the measurement](../../docs/determinism-and-running-time.md#a-cycle-before-and-after-the-numbers-left-the-heap)). Making a number copies its 2,760 bytes, so ten
scratch numbers are made once, in `read`, and lent to every function below. A function that needs more makes its own: 25 in `blended`, for the lengths, the states and the phases of two rows.

`above` and `from_zero`, which test a sign, made their two numbers again although they were lent them, 8 in a `sample_cycle`. Since they use the lent ones the usual
sample of a planned group takes 1.67 µs instead of 1.78 µs, and one of arbitrary words 2.05 µs instead of 2.18 µs, faster in each of five rounds; the slowest seen, 8 to 9 µs and 20 to 21 µs,
did not change (AMD Ryzen 7 9850X3D in use by others, 2026-12-25; medians, each call at its fastest of 5 passes, `tools/cycle_speed.cpp`).

## Not done

No program and no checker of its own. The library's tests read shared motions through `motion_plan_joints` and the loop for several joints.
