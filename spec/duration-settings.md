# Spec: a minimum duration, and durations in whole control cycles

Two settings for planned motions. [limits-and-durations.md](limits-and-durations.md), sections 3 and 4, defines them
over the real numbers. This file says what the program promises in binary64, and how it finds the answer.

* **Minimum duration.** The motion takes at least `t_min`, and no possible duration from `t_min` on is shorter.
* **Whole cycles.** The motion takes `k δ` for a whole number `k`, with `δ` the control cycle, and no smaller `k` with
  `k δ ≥ t_min` is possible.

**Status.** Implemented and proved for joints of all four kinds in any state of motion: [`rattle/durations`](../rattle/durations/NOTES.md). The [table](#state) at the end is kept current.

## Why this is not rounding up

The durations in which a joint can reach its target can have gaps. A joint that passes its target at speed 1 and has to be
there again at speed 1 can do it at once, or it has to turn back twice, which takes time. With `D = 0`,
`v0 = vf = 1`, limits 1 on speed and acceleration, and no jerk limit, the possible durations are `0` and everything from `4` on. So
`t_min = 1` gives `4`, not `1`. With `δ = 0.75` it gives `k = 6`, not `k = 2`.

A joint that starts and ends at rest has no gaps: a slower copy of a motion keeps every limit.

## Input

`n ≥ 1` joints, of any of these kinds and in any order, and `t_min`. For whole cycles also `δ`.

| Joint | Its numbers and guarantees |
|---|---|
| controlled by position, with a jerk limit | `D, v0, a0, vf, af, V, A, J`, as in [fixed-duration-general.md](fixed-duration-general.md) |
| the same with other limits downwards than upwards | `D, v0, a0, vf, af, v_min, v_max, a_min, a_max, J`, as in [the same file](fixed-duration-general.md#one-joint-with-different-limits-in-each-direction) |
| by position without a jerk limit, by velocity with one or without | as in [fixed-duration-state.md](fixed-duration-state.md) |
| by velocity with a jerk limit, with another acceleration limit downwards than upwards | as in [the same file](fixed-duration-state.md#a-limit-for-each-direction) |

The rules below are the same for all: *possible*, the shortest duration and the errors never mix two joints.

| Input | Accepted | Otherwise |
|---|---|---|
| each joint | as in the file of its kind | `ErrorInvalidInput` |
| `t_min` | finite and `≥ 0`; `−0.0` counts as `0` | `ErrorInvalidInput` |
| `δ` | finite, in `[1e-6, 1e3]` | `ErrorInvalidInput` |

`ErrorInvalidInput` is given for exactly these inputs, and comes before every other error. A `t_min` above `7000` is valid input
and gives `ErrorTrajectoryDuration`.

## The answer

For a minimum duration: `T`, and for each joint its motion of exactly the duration `T`. For whole cycles also `k`.
The motions are those of fixed-duration-general.md: a limit `P`, a weight and two rows. `T` is one binary64 number for all joints.

*Possible* means below: each joint has a motion of that duration, a real number, that keeps the limits and ends exactly on target. A joint in position control whose limits differ by direction counts in this way: its duration, rounded up to
binary64, is one at which it has such a motion, and at which what its solver promises leaves no answer without one. Reason: the exact table of such a joint is asked for one
binary64 number at a time, since a duration that it can do may be a single number.

**Minimum duration.**

1. `t_min ≤ T ≤ 7000`.
2. Every joint has all guarantees of the file of its kind for this `T`: exactly `T`, the limits at every instant, the errors at the end, and with a jerk limit also that the limit `P` is not halved
   again and that the motion is *whole* only if the solver finds no middle (8 and 9 of fixed-duration-general.md). A joint whose limits differ by direction has those of its
   own section there.
3. **Shortest:** every possible duration that is at least `t_min` is larger than the binary64 number just before `T`. If
   `T = t_min`, this says nothing more than 1.
4. **`ErrorTrajectoryDuration` is truthful:** no duration in `[t_min, 7000]` is possible.
5. **`T` can be asked again:** the solver of each joint has an answer for it at `T`.

**Whole cycles.** `k δ` is the exact product of the two numbers, which is seldom a binary64 number.

1. `t_min ≤ k δ ≤ 7000`, compared exactly.
2. `T` is the least binary64 number that is at least `k δ`. So the motion ends in the cycle `k` or less than one rounding step after it,
   and the count `k` decides when it is finished. In binary64 the product `k · δ` can be the number before `T`: for `δ = 0.001` this is so for 3,465 of the counts from 1 to
   7000. So a caller counts cycles and does not compare `k · δ` with `T`.
   `T` is not the rounded product itself, because that can be less than `k δ`. A solver that refuses a duration `T` rules out only durations up to `T`, so
   `k δ` could still be possible, and 4 would not hold.
3. Every joint has all guarantees of the file of its kind for this `T`, as above, and its solver has an answer for it at `T`.
4. **Fewest:** for no `m < k` with `m δ ≥ t_min` is the duration `m δ` possible.
5. **`ErrorTrajectoryDuration` is truthful:** for no `m` with `t_min ≤ m δ ≤ 7000` is `m δ` possible.

**One side only.** `T` can be a little earlier than the least possible duration, and `k` smaller than the least possible count, when
each joint arrives at `T` within its errors without an exact motion. These errors are shares of the motion itself (guarantee 3 of
fixed-duration-general.md), and never more than a share of `V T`. No other tolerance is added here: the comparisons with `t_min` and `k δ` are exact.

| Wrong program | Clause that it breaks |
|---|---|
| takes the fastest motion and ignores `t_min` | 1 |
| rounds the fastest duration up to `t_min` or to a cycle without asking whether it is possible | 2 (minimum), 3 (cycles) |
| stands still until `t_min` and then moves, but reports `t_min` | 2 (minimum): the rows take exactly `T` |
| waits longer than needed, or always answers 7000 s | 3 (minimum), 4 (cycles) |
| returns `k` for the fastest duration and a motion of another duration | 2 (cycles) |
| returns `k − 1` or `k + 1` | 2 or 4 (cycles) |
| skips a possible stretch between two gaps | 3 (minimum), 4 (cycles) |
| ignores a small change of the end speed for a target just beyond reach, or removes the acceleration at the start and calls the rest a whole motion | 2 (minimum), 3 (cycles) |
| answers a duration that the solver for one joint refuses | 5 (minimum), 3 (cycles) |
| never moves, for a small move under limits near `1e9` | the guarantees of each joint |
| refuses when a duration is possible | the last clause of each |
| refuses valid input | `ErrorInvalidInput` is exact |

**Why 5 is there, and the end of 2.** The first contract had the motions of each joint without the guarantees 8 and 9, and without 5. So a planner could answer what the solver for one joint would not: for
`D = 1 + 2⁻⁴⁴`, `v0 = 1`, `vf = 1 − 2⁻⁴⁴`, all limits 1 and `t_min = 1` it could keep the speed `1` for 1 s, with one cycle of 1 s too, and with `t_min = 0` it could take 1026 s for a move that its own solver refuses in that time.
The program did neither. The three wrong programs are kept in [`tests/attacks/durations`](../tests/attacks/durations/src/carried.rt).

## How it is found, and in how many steps

One search serves every case: one joint or several, at rest or moving. The durations that the setting allows are numbered: every binary64
number, or the multiples of `δ`.

1. Take the first allowed number whose duration is at least `t_min`.
2. Ask every joint for this duration. If each has a motion, this is the answer.
3. Otherwise some joint is refused it. The refusal has a *way*: one of 8 classes in one of 2 directions
   (fixed-duration-general.md, *How it is found*), or one of 3 ways (fixed-duration-state.md). The durations refused in one way are an interval, so a bisection without a call of the solver finds its end.
4. Go on with the first allowed number after that end. If it is above 7000 s, nothing is left.

For position control with limits that differ by direction, the refusal is a direction with no number in the exact table, and the bisection finds the last duration that lies in the same part of the
table: all between are refused too. Where the table has a number for both directions and the solver still finds no motion, which no test has seen, the search asks for the next binary64
number. So it always ends, and gives a motion or `ErrorTrajectoryDuration`.

A way once left never comes back, so for `n` joints, none of them in position control with limits that differ by direction:

| Search | At most |
|---|---|
| durations asked (*rounds*) | `16 n + 1`, a theorem: the program returns their number and the contract says that it is at least 1 and at most this. Reason for the 1: an answer always asks once, and without it a program that reports 0 met the contract |
| the end of one interval | `63` steps, and before them `12` tests from a guess for a joint with a jerk limit |
| the first number of cycles, and the next one | `33` steps each: `7000 / δ ≤ 7·10⁹ < 2³³` |
| halving the limit `P` at the end | `429` for each joint, and `431` calls of its solver |

The parts of the table are not counted. So with such a joint only the binary64 numbers up to 7000 s bound the rounds, which says no more than that the
search ends.

An earlier design bisected over the durations themselves. That is right only from rest to rest, where a slower copy of a motion is a motion, and
needs up to 65 rounds.

## The interface for several moving joints

The search needs one function that decides how joints are blocked. `step` of `rattle/durations` has it for lists of all kinds, on top of the same function for one kind in
`rattle/moving_axes_general` (`solve`, and `sided` for limits that differ) and `rattle/fixed_duration_state`:

    step(joints, t)  in:   valid joints, and a binary64 number t in [0, 7000]
                     out:  a motion of each joint in the duration t, or the next number s > t to ask, or "none up to 7000"
                     with: no duration that is larger than the number before t and at most the number before s is possible for all joints;
                           a count falls with every step, also if the search goes on later than at s: at most 16 for each joint
                           but one in position control with limits that differ, and there the numbers that are left up to 7000 s

The last clause is what lets a search go on at a whole number of cycles. The common arrival of
[fixed-duration-general.md](fixed-duration-general.md) is the case `t_min = 0` of the minimum duration, with the same guarantees.

## Compared with Ruckig

Through its public interface only (`minimum_duration`, `duration_discretization`), as in
[the comparison](../docs/ruckig-comparison.md). Measured: whether its answer takes at least the minimum duration, whether it
ends on target, whether a shorter one was possible, and whether its discrete duration is a whole number of cycles. Not measured: whether it keeps the limits.

## Not covered

* Joints outside their limits, recovery, and a kept rest of an old trajectory (sections 2 to 4 of limits-and-durations.md).
* Phase synchronization, joints without synchronization.
* Running time in seconds.

## State

| Part | State |
|---|---|
| One joint and several, in any state, both settings (`rattle/durations`) | proved |
| Checker (`tests/check_durations.py`) | done, with tests that wrong answers are refused; 12,000 random cases without a failure, and 3,000 more since it tests the guarantees 8 and 9; 3,300 with joints whose limits differ by direction |
| Attacks on the contract (`tests/attacks/durations`) | four wrong planners that meet the contract without one clause, and three that met the first contract, proved to be refused |
| Comparison with Ruckig | [done](../rattle/durations/NOTES.md#compared-with-ruckig) |
| C interface and Python | done: the settings `min_duration` and `cycle` of `motion_plan_joints` and `plan_joints` ([library](../docs/library.md#several-joints)) |
