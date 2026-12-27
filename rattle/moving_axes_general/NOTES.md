# Several joints in any state of motion, arriving together

[`solve::moving`](src/solve.rt) brings several joints from `(0, v0, a0)` to `(D, vf, af)` in **one common duration `T`, the earliest one but for
rounding**, each under its own limits on speed, acceleration and jerk. Every joint may already be moving and accelerating, and may have to arrive so.
[The specification](../../spec/motion.md#promise-no-shorter-common-duration) says in words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT.
Everything is proved: no axioms, no unproved modules.

## What is proved

The function is total, so it returns for every list of joints. `Moving` in [`specs/Lib.antt`](specs/Lib.antt) says of the result:

| Result | What is proved |
|---|---|
| `Ok(T, answers)` | the input is valid; every joint has an answer for exactly this `T`, with all that [`fixed_duration_general`](../fixed_duration_general/NOTES.md#what-is-proved) proves of one; and every common duration, any real number, is larger than the binary64 number just below `T`. `motion_of_exactly_this_duration` below refuses none of the joints at this `T` |
| `ErrorTrajectoryDuration` | the input is valid, and every common duration is more than 7000 s |
| `ErrorInvalidInput` | no joint, or a number outside the range; no valid input is refused this way |

A *common duration* is one in which every joint has a motion within its limits that ends exactly on target. The errors are those of one joint,
so they are shares of each joint's own motion and never of a limit alone. `T` can be earlier than the optimum when every joint arrives within its
tolerance without an exact common duration. At a jump of the least duration it can be much earlier
([an example](../../spec/motion.md#promise-no-shorter-common-duration)).

**For other crates** there are three more functions, with their contracts in [`specs/Lib.antt`](specs/Lib.antt):

| Function | What is proved |
|---|---|
| `least_common_duration(joints)` | a `T`, or the error of `moving` (`Least`): the solver answers every joint at `T`, and every common duration is larger than the binary64 number just below `T`. It comes from the same search as the `T` of `moving`, but the contracts do not say that the two are equal |
| `motion_of_exactly_this_duration(joint, T)` | the answer of [`fixed_duration_general`](../fixed_duration_general/NOTES.md#what-is-proved) for that joint and duration (`Exactly`). It is a mix of two rows, not one row. At the `T` of the function above and at that of `moving` it refuses none of the joints ([`proofs/Agree`](proofs/Agree.antt)) |
| `step(joints, T)` | one move of the search, for a search that starts elsewhere or asks only for some durations (`Stepped`): the motions at `T`, or the next `T` to ask for. No common duration is skipped, and `remaining`, at most `16 n`, falls |

**The number of steps**, for `n` joints:

| Search | At most | Where it is proved |
|---|---|---|
| `common`, which moves `T` on | `16 n` moves | `remaining` in [`specs/Lib.antt`](specs/Lib.antt) falls with each move (`nearer`), and is at most `16 n` (`steps`, both in [`proofs/Steps.antt`](proofs/Steps.antt)) |
| `narrow` and `release`, the search for the end of one move | 12 tests from a guess and then 63 steps, without a call of the solver | the arguments `tries` and `left` fall from 12 and 63 |
| calls of the solver on the way | `n (16 n + 1)` | `rows` asks each joint once for each `T` |
| calls of the solver at the end, for the limits `P` | `431 n` | [`tighten`](../fixed_duration_general/NOTES.md) |

The first two are the measures with which the program is proved to end. The two counts of calls follow from them by reading the program, and are not theorems.

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the Rattle
compiler and the AnTT checker; and that the contract says what the spec means.

## How it works

Start at `T = 0` and ask every joint. If one refuses `T`, it is *blocked in one way*: a direction, the furthest or the least
motion, and the class of `T` in it, one of 8. The durations at which a joint is blocked in one way are an interval. So a bisection over the binary64 numbers
finds the last of them, and `T` moves to the next number. No later `T` is blocked in that way, so each way is left once.
The search starts from a guess in binary64: the least time of the motion whose modes belong to the class, which is where the blocked interval should end (`leaving`). It asks at the guess and then in steps
that grow by 8 (`narrow`). Nothing is claimed about the guess. Every test either way narrows the same bracket, and after 12 tests the bisection takes what is left, so a poor guess costs time and never changes the answer.

That needs an exact test. The rounded solver can change its answer back and forth next to the target, and a search that asks it has no bound on its steps.
`stands` in [`src/classes.rt`](src/classes.rt) compares the distance of the furthest motion of exactly `T` with the target. That distance is `q + s √w` for exact numbers, or in a
cruise a number less two such roots, so its comparison needs no rounding. The test is made with [enclosures](../ramps/NOTES.md#enclosures) first
([`near_classes.rt`](src/near_classes.rt)): each function there gives the value of the same function of [`specs/Classes.antt`](specs/Classes.antt) or `None`, and only then the exact numbers are taken.

## The proof, in reading order

| File | What it shows |
|---|---|
| [`proofs/Dips`](proofs/Dips.antt) | the area of the levels below 0 on one side of its turn: if it is less than `W` at two of them, it is so between them |
| [`proofs/Areas`](proofs/Areas.antt) | the exact tests say whether a level, or the ramps to the speed limit with a cruise, cover what is asked |
| [`proofs/Between`](proofs/Between.antt) | the class of a duration and the test say what is true of every motion of that duration; blocked durations of one class have no other between them |
| [`proofs/Skipped`](proofs/Skipped.antt) | the same for a joint in binary64 words, and that a move of `T` skips no duration of the joint |
| [`proofs/Steps`](proofs/Steps.antt) | the number of moves |
| [`proofs/Agree`](proofs/Agree.antt) | the two functions for other crates agree on which durations have an answer |
| [`proofs/Lib`](proofs/Lib.antt) | the contract |

## Tests and time

[`tests/check_moving_axes_general.py`](../../tests/check_moving_axes_general.py) checks each joint's motion as for
[one joint](../fixed_duration_general/NOTES.md#tests-and-time), and on fractions that no common duration is earlier: it cuts the durations before `T` into
intervals on each of which one joint provably has no motion. It uses neither samples nor the classes of the program. Three in ten cases are small moves under limits near `1e9`, one in fourteen has only long cruises under such limits, and one in nine has large end accelerations, also beside a slow joint that sets the duration. The proved
program answers 24,000 of them (seed 78) with 22,154 motions, 1,841 refusals for the duration and 5 invalid inputs, and no failure.

No contract says how often the enclosures tell, and a program in which they never do would only be slow. So `moving_axes_general_cli --exact` counts it (`told` and `stands_seen` in [`solve.rt`](src/solve.rt)): for each joint what the solver and the 16 tests of the
classes are asked, at the answer, at the number before it and at half of it. The checker fails if more than 2 % of the questions need the exact numbers. On its 1,500 cases, which hold many motions next to a boundary, it is 0.8 %, and with three other seeds 0.9 to 1.1 %.

The check that the solver finds nothing at `P/2`, and no middle beside a *whole* motion, is newer: it ran on 4,500 cases (seeds 1 and 92), with no failure.

[Its tests](../../tests/test_moving_axes_general_checker.py) show that it refuses wrong programs: one that never moves, one that is late, one that refuses, and
one that names a limit that is not needed, also on small moves under limits of `9e8` and with an end acceleration that is gone within a millisecond.

**Ruckig**, asked through its public interface for the same moves. Of the 19,975 valid ones of the seeds 41 to 45:

| Cases | |
|---:|---|
| 14,577 | the same duration to `10⁻⁹` of it |
| 571 | the duration here is shorter |
| 667 | Ruckig's is shorter, and its trajectory misses a target, an end speed or an end acceleration by more than an answer here may |
| 2 | Ruckig's is shorter by about `10⁻⁹` and `10⁻⁸` of it. Its trajectory misses the target by less than that, and it is shown on fractions that no motion that ends exactly on target is so short |
| 2,564 | Ruckig has an error, and there is an answer here |
| 1,138 | Ruckig has an error, and here the duration is refused as more than 7000 s |
| 456 | refused here, and Ruckig takes more than 7000 s |

No case is left that these don't explain. The cases are chosen to be hard, so the shares say nothing of ordinary moves.

1,500 of these cases (seed 42), each timed alone on an AMD Ryzen 7 9850X3D in Docker with much other work on the machine: 0.63 ms a call in the median, 7.8 ms at the 99th
percentile, 15.3 ms at most, before the search [asked enclosures first](../fixed_duration_general/NOTES.md#enclosures-first). These are measured times, not bounds. What is bounded is the number of steps.
