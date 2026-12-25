# One joint in exactly the given duration: without a jerk limit, or controlled by velocity

[`solve::fixed`](src/solve.rt) gives a joint a motion of **exactly** the duration `T`, or says that there is none. It is for the three kinds of joint that
[`fixed_duration_general`](../fixed_duration_general/NOTES.md) does not cover: position control without a jerk limit, and velocity control with one or without one.
[spec/fixed-duration-state.md](../../spec/fixed-duration-state.md) says in words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT. Everything is proved: no axioms, no unproved modules. [`any_joints`](../any_joints/NOTES.md) and [`durations`](../durations/NOTES.md) use it for groups of joints.

**The answer** is a direction and a number `δ`: `x`, the speed or the acceleration, goes from `u` to the level `u ± δ` at the full rate, stays there, and goes to `w` at the full rate.
A velocity-controlled joint without a jerk limit keeps the one acceleration `± δ`.

## What is proved

The functions are total, so they return for every joint and every duration.

| Function | What is proved |
|---|---|
| `fixed(joint, T)` | `Fixed`: a motion that lasts exactly `T`, keeps both limits exactly, starts and ends at `u` and `w` exactly, and misses the target by at most `δ⁺ T + ½ (abs u + abs w) (T − T⁻)`, never beyond it. `δ⁺` is the distance from `δ` to the next binary64 number. `Impossible` only if no duration in the step to `T` has a motion that ends exactly on target. `InvalidInput` exactly for an input outside the range |
| `step(joint, T)` | `Stepped`: one move of a search for the first possible duration. The motion at `T`, or the next `T` to ask for, or that there is none up to 7000 s. No possible duration is skipped, and `remaining`, at most 3, falls |

**The number of steps.** 63 for the bisection of `δ`, 63 for the end of a blocked interval, and at most 3 moves for one joint. The arguments `left` with which the program is proved to end start at 63.

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the Rattle compiler and the AnTT checker; and that the contract says what the spec means.

## The proof, in reading order

| File | What it shows |
|---|---|
| [`proofs/Lines`](proofs/Lines.antt) | `H(k)`, how far a motion can go, is the largest `p (k − p)` over the levels `p` up to the limit. So durations at which it falls short are one interval, and no motion goes beyond it |
| [`proofs/Level`](proofs/Level.antt) | the last number whose level fits misses the target by at most the stated error |
| [`proofs/Blocked`](proofs/Blocked.antt) | the same for binary64 words: a way of being blocked holds for one stretch of words, and no motion has a duration in it |
| [`proofs/Answer`](proofs/Answer.antt) | the bisections start right, and what they find is the motion of the contract |
| [`proofs/Steps`](proofs/Steps.antt), [`proofs/Words`](proofs/Words.antt) | the number of moves; the words of durations |
| [`proofs/Lib`](proofs/Lib.antt) | the contract |

## Tests and time

[`tests/check_fixed_duration_state.py`](../../tests/check_fixed_duration_state.py) adds up the end of every answer on fractions and decides every refusal for the whole step to `T`. The proved program answers 120,000 cases
(seeds 2 and 3) with 72,987 motions, 47,001 refusals and 12 invalid inputs, and no failure. [Its tests](../../tests/test_fixed_duration_state_checker.py) show that it refuses wrong programs: one that never moves, also on
moves of `1e-300` under limits of `9e8`, one that moves the wrong way or is off by `1e-14` of the level, one that ignores a limit or the time that the ramps take, and one that refuses.

60,000 cases take 1.0 s together with reading and printing, on an AMD Ryzen 7 9850X3D in Docker with other work on the machine: 16 µs each on average. This is a measured time, not a bound.
