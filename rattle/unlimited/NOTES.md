# Limits that are infinite, large or zero

One joint whose user left out the speed or the acceleration limit, or set a limit to zero. The crate has no solver of its own: it calls
[`position_state`](../position_state/NOTES.md) or [`position_jerk_general`](../position_jerk_general/NOTES.md) once, with a limit that they take in place of the one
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
nothing of it.

| Result | What is proved |
|---|---|
| a motion with the limits `v'`, `a'` | `v'` is `v` below 1e9 and the largest binary64 number below 1e9 otherwise, and so for `a'`; the motion has the whole contract of its solver under `v'`, `a'`; the least time over all motions exists, is at most 7000 s, and the duration is within the solver's rounding of it |
| nothing (`None`) | the state is the target, and 0 s is a motion |
| `NoMotion` | no motion of any duration exists |
| `TrajectoryDuration` | motions exist, and all take more than 7000 s |
| `LimitRange` | a positive limit below 1e-6; a jerk limit from 1e9 on, or such an acceleration limit without a jerk limit; a state past `v'` or `a'`; or the check that `v'` and `a'` are enough fails for the solver's answer, which the contract names |
| `NeedsSolver` | a zero limit, and the states lie on the one line that the joint can follow |
| `Unbounded` | neither the acceleration nor the jerk is limited, and the state is not the target. That there is no fastest motion is argued in the spec, not proved |
| `InvalidInput` | the input is not valid. Which valid inputs there are is in the spec |

The errors at the end of a motion are the solver's, and those that count for a small move are relative to the motion itself. The number `v'` is in none of them.

## How the proof goes

- [`Stand.antt`](proofs/Stand.antt): in a time `t`, a motion from the acceleration `b` to `f` stays within `(|b| + |f| + j t)/2`, and its speed likewise. So, if the check
  holds for `t`, every motion up to `t` is one under the stand-ins. The converse always holds.
- [`Answer.antt`](proofs/Answer.antt): so the solver's least time is the least one under the real limits. The check uses the returned duration enlarged by `2⁻²⁰` of it and
  `2⁻²⁰ s`, which covers the solver's rounding.
- [`Reach.antt`](proofs/Reach.antt), [`Still.antt`](proofs/Still.antt): with a zero limit the rate or the acceleration is constant, or the speed is 0. Then the
  distance and the speeds at the ends decide whether there is a motion, without rounding.

## Attacks

[`tests/attacks/unlimited`](../../tests/attacks/unlimited/src/lib.rt) has four wrong programs: refuse everything for its range, call every move impossible, say that every joint is
there already, plan with a speed limit of 1 where there is none. Each meets the contract without one clause and is proved to be refused by the whole.

## Tests

`unlimited_cli` reads `id anyposition p0 pf v0 a0 vf af v a j` and `id anyvelocity v0 a0 vf af a j`, with `inf` for a limit that is not there; the head of
[`main.rt`](src/main.rt) has the answers.

[`tests/check_unlimited.py`](../../tests/check_unlimited.py) computes the least time from the inputs alone, on fractions, with limits so large that no motion of up to 7000 s can
reach them in place of missing ones. It does not use the program's argument. On 18,000 cases (seeds 1 to 3) it finds no wrong answer: 7,748 motions, 498 joints that are there already, 3,407 `NoMotion`, 2,666 above 7000 s, 734
`LimitRange`, 326 `NeedsSolver`, 54 `Unbounded`, 195 `WithoutJerk` and 2,372 invalid inputs.
[`tests/test_unlimited_checker.py`](../../tests/test_unlimited_checker.py) shows that it refuses wrong ones.

Three broken copies of the program do not prove: `ample` and `enough` made too weak, and a stand-in used only from 2e9 on.

Ruckig on the same cases, through its public interface, with `inf` and 0 as limits (only cases that are not invalid here in themselves):

| Answer here | Ruckig | Cases |
|---|---|---|
| a motion | the same duration to 1e-9 | 7,257 |
| a motion | misses the target | 565 |
| a motion | an error | 413 |
| a motion | longer | 11 |
| `NoMotion` | an error | 3,392 |
| `NoMotion` | a duration that misses the target by more than 1e-9 of the motion, or by less (3) | 15 |
| above 7000 s | a duration, always above 7002 s; or an error | 1,085; 1,580; misses 1 |
| `LimitRange` | a duration; misses; an error | 437; 27; 270 |
| `NeedsSolver` | a duration; misses; an error | 267; 3; 56 |
| `Unbounded` | `\|pf − p0\| / v`, with a speed that jumps; an error | 42; 12 |
| `InvalidInput` for a settled speed past the limit, or a state past a limit | a duration; an error | 30; 344 |

"Misses" means that the state it reports at the end is off by more than 1e-9 of the motion, mostly small moves far from 0 or next to large limits. In no case does a motion of Ruckig
that reaches the target take less time than the answer here by more than 1e-9. Whether Ruckig keeps the limits on the way was not measured.

## Not covered

- `NeedsSolver`: a joint that cruises with `a = 0`, or keeps its acceleration with `j = 0`. Its motion is the formula `T = d/u` or `T = (w − u)/b`; a small solver
  with a contract for its rounding is missing.
- Moves with a jerk limit and no speed limit whose peak speed is between about 1/8 of 1e9 and 1e9: the check is not sharp there.
- Several joints, limits per direction, a given duration, states outside the limits. The library, C and Python do not call the crate yet.
