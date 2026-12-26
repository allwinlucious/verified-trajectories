# Limits that are infinite, large or zero

One joint whose user left out the speed or the acceleration limit, or set a limit to zero. The crate has no solver of its own: it calls
[`velocity_state`](../velocity_state/NOTES.md#position-control-without-a-jerk-limit) or [`position_jerk_general`](../position_jerk_general/NOTES.md) once, with a limit that they take in place of the one
that is not there, and then checks that this changed nothing. [spec/unlimited-and-zero-limits.md](../../spec/unlimited-and-zero-limits.md) says in words what
[`specs/Lib.antt`](specs/Lib.antt) says in AnTT. Everything is proved: no axioms, no unproved modules.

| Function of [`plan`](src/plan.rt) | For |
|---|---|
| `position` | position control with a finite jerk limit |
| `trapezoid` | position control without a jerk limit |
| `velocity` | velocity control with a finite jerk limit |
| `rate` | what the last two share: a rate that goes from one value to another and adds up to a given sum |

## What is proved

All functions are total on any binary64 words, so they never panic and always return. A *motion* is any motion under the limits as given; an infinite limit asks
nothing of it. The spec has two ordered tables that give every input exactly one kind (`PositionKind`, `RateKind`), and each answer names the kind that it is for.

| Result | Kind | What is proved |
|---|---|---|
| `Moving`: a motion with the limits `v'`, `a'` | for a solver | `v'` is `v` below 1e9 and the largest binary64 number below 1e9 otherwise, and so for `a'`; the motion has the whole contract of its solver under `v'`, `a'`; the least time over all motions exists, is at most 7000 s, and the duration is within the solver's rounding of it. Next to a jump of the least time this holds for the displacement `e` that the solver answers, and every motion for the one asked for takes longer by `2⁻¹⁰` of the time |
| `Steady`: a time | steady | there is a motion, no motion takes any other time, and the returned time is within the solver's rounding of it. The exact time is the one in which the constant speed or acceleration leads to the target |
| `Still` | at the target | 0 s is a motion |
| `NoMotion` | no motion | no motion of any duration exists |
| `TrajectoryDuration` | steady, for a solver | motions exist, and all take more than 7000 s |
| `LimitRange` | out of range, for a solver | the limits, the states or the constant rate are out of the solvers' range; or the check that `v'` and `a'` are enough fails for the solver's answer, which the contract names |
| `Unbounded` | unbounded | the kind. That no motion with a continuous speed is the fastest is argued in the spec, not proved. `leap` gives the fastest one whose speed may jump, and `plan` answers with it if there is a speed limit |
| `InvalidInput`, `WithoutJerk` | invalid, no jerk limit | the kind |

The errors at the end of a motion are the solver's, and those that count for a small move are relative to the motion itself. The number `v'` is in none of them.

## How the proof goes

- [`Kinds.antt`](lemmas/Kinds.antt): no input has two kinds, and what each kind says. The attacks use it too.
- [`Reach.antt`](lemmas/Reach.antt), [`Stand.antt`](lemmas/Stand.antt): in a time `t`, a motion from the acceleration `b` to `f` stays within `(|b| + |f| + j t)/2`, and its
  speed likewise. With the speed limit `v` its acceleration `g` also has `g² ≤ 2 v j + (b² + f²)/2`, because it has to build up and to be taken off within the speeds
  from `−v` to `v`. So, if the check holds for `t`, every motion up to `t` is one under the stand-ins. The converse always holds.
- [`Answer.antt`](proofs/Answer.antt), [`Pass.antt`](proofs/Pass.antt): so the solver's least time is the least one under the real limits. The check uses the returned
  duration enlarged by `2⁻⁹` of it and `2⁻²⁰ s`, which covers the solver's rounding and its tolerance of `2⁻¹⁰` at a jump.
- [`Still.antt`](proofs/Still.antt): with a zero limit the rate or the acceleration is constant, or the speed is 0. Then the distance and the speeds at the ends decide,
  without rounding, whether there is a motion, and there is only one time for it. `velocity_state` returns that time: with the constant rate as its limit, the ramps of
  its answer take no time.

## Attacks

[`tests/attacks/unlimited`](../../tests/attacks/unlimited/src/lib.rt) has twelve wrong programs, six for `position` and six for `rate`: refuse everything for its range, call every
move impossible, call every input invalid, say that every joint is there already, plan with a limit of 1 where there is none, take a limit that is not a number for a
missing one. Each meets the contract without one clause and is proved to be refused by the whole. For all four calls and every input, only the answers of the input's
kind are allowed. Seven inputs of the review that found the first contract too weak are worked out one by one.

## Tests

`unlimited_cli` reads `id anyposition p0 pf v0 a0 vf af v a j` and `id anyvelocity v0 a0 vf af a j`, with `inf` for a limit that is not there; the head of
[`main.rt`](src/main.rt) has the answers.

[`tests/check_unlimited.py`](../../tests/check_unlimited.py) computes the least time from the inputs alone, on fractions, with limits so large that no motion of up to 7000 s can
reach them in place of missing ones. So the least time does not rest on the program's argument; only a refusal for a missing limit is held against the check that the spec
states. On 18,000 cases (seeds 1 to 3) it finds no wrong answer: 8,008 motions, 716 steady ones, 498 joints that are there already, 2,786 `NoMotion`, 2,539 above 7000 s,
776 `LimitRange` (127 of them for a missing limit), 54 `Unbounded`, 150 `WithoutJerk` and 2,473 invalid inputs.
[`tests/test_unlimited_checker.py`](../../tests/test_unlimited_checker.py) shows that it refuses wrong ones.

Five broken copies of the program do not prove: the new bound by the speed limit twice too wide, `WithoutJerk` before `InvalidInput`, the settled speed not checked, the wrong
phase of a steady motion, and the wrong constant rate.

Ruckig on the same cases, through its public interface, with `inf` and 0 as limits (only cases that are not invalid here in themselves):

| Answer here | Ruckig | Cases |
|---|---|---|
| a motion, steady or of 0 s too | the same duration to 1e-9 | 8,137 |
| | misses the target | 522 |
| | an error | 546 |
| | longer | 17 |
| `NoMotion` | an error; misses; a duration to an end next to the target | 2,774; 9; 3 |
| above 7000 s | a duration, also above 7000 s; an error | 1,100; 1,439 |
| `LimitRange` | a duration; misses; an error | 484; 30; 262 |
| `Unbounded` | a duration, `\|pf − p0\| / v` with a speed that jumps; an error | 42; 12 |
| `InvalidInput` for a settled speed past the limit, or a state past a limit | a duration; an error | 36; 394 |

"Misses" means that the state it reports at the end, with the acceleration where there is a jerk limit, is off by more than 1e-9 of the motion, mostly small moves far from
0 or next to large limits. In no case does a motion of Ruckig that reaches the target take less time than the answer here by more than 1e-9. Whether Ruckig keeps the
limits on the way was not measured.

The three durations next to a `NoMotion` are one input that every seed contains: a constant acceleration of 1 from the speed 1 to 2, with the target one rounding step beyond
1.5. The exact line ends at 1.5 and so does Ruckig's motion; the target itself cannot be reached.

The comparison fails, also in CI, if a result of Ruckig that reaches the target is shorter, contradicts `NoMotion`, or takes at most 7000 s where the answer is
`TrajectoryDuration`, and if Ruckig reaches the target in fewer than half of the answered cases (it does in 88 %). It proves nothing about `LimitRange`, `Unbounded` and
`InvalidInput`, because those do not say that Ruckig's motion is impossible, or only because of limits that are not looked at.

## Not covered

- Steady motions with a speed or acceleration below 1e-6 or from 1e9 on: `velocity_state` takes no such limit, so they are `LimitRange`.
- Some moves with a jerk limit and no speed limit, with or without an acceleration limit, whose peak speed is between about 1/4 of 1e9 and 1e9: the check is not sharp
  there. With an acceleration limit this needs one above about 2.8e5. With a speed limit only moves with `v·j` above about 5e17 can be refused.
- Several joints (see [`group_motion`](../group_motion/NOTES.md)), limits per direction, a given duration, states outside the limits. `plan` of the library calls the crate for one joint and refuses finite limits from 1e9 on ([spec](../../spec/unlimited-and-zero-limits.md#in-the-library)).
