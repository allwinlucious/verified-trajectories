# A minimum duration, and durations in whole control cycles

[`plan::minimum`](src/plan.rt) finds the shortest common duration of several joints that is at least a given one. [`plan::cycles`](src/plan.rt) finds
the least whole number of control cycles in which they can all arrive. The joints may be controlled by position or by velocity, with a jerk limit or without, at rest or already moving.
The durations that are possible can have gaps, so neither is a plain rounding up. [spec/duration-settings.md](../../spec/duration-settings.md) says in
words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT. Everything is proved: no axioms, no unproved modules.

## What is proved

Both functions are total, so they return for every list of joints. *Possible* means that every joint has a motion of that real duration, within its limits,
that ends exactly on target.

| Result of `minimum` | What is proved (`Minimum`) |
|---|---|
| `Ok(k, T, motions, rounds)` | the input is valid; `t_min ≤ T ≤ 7000`, compared exactly; every joint has a motion of exactly `T`, with all that [`fixed_duration_general`](../fixed_duration_general/NOTES.md#what-is-proved) or, for the other three kinds, [`fixed_duration_state`](../fixed_duration_state/NOTES.md#what-is-proved) proves of one, the clause `last` included (`Lasts`); the solver of every joint has an answer at `T` (`Answered`); every possible duration from `t_min` on is larger than the binary64 number just below `T`; `rounds ≤ 16 n + 1` |
| `ErrorTrajectoryDuration` | the input is valid, and no duration from `t_min` to 7000 s is possible |
| `ErrorInvalidInput` | no joint, a joint outside the range, or a `t_min` that is negative or not finite; no valid input is refused this way |

| Result of `cycles` | What is proved (`Cycles`) |
|---|---|
| `Ok(k, T, motions, rounds)` | the input is valid; `t_min ≤ k δ ≤ 7000` for the exact product; `T` is the least binary64 number that is at least `k δ`; the motions and the solvers' answers as above; no smaller number of cycles that lasts at least `t_min` is possible; `rounds ≤ 16 n + 1` |
| `ErrorTrajectoryDuration` | the input is valid, and no number of cycles from `t_min` to 7000 s is possible |
| `ErrorInvalidInput` | as above, or a `δ` outside `[1e-6, 1e3]` |

No tolerance is added here. The errors at the end of a motion are those of one joint in [`fixed_duration_general`](../fixed_duration_general/NOTES.md) or [`fixed_duration_state`](../fixed_duration_state/NOTES.md), always shares
of the joint's own motion, so a joint that stands still does not count as arriving. `T` or `k` can be smaller than the
exact optimum when every joint arrives within these errors.

## The number of steps

| Search | At most | Where it is proved |
|---|---|---|
| `search`, the durations asked | `16 n + 1` | the clause `Rounds` on the number that the program returns; the measure `remaining` with which it is proved to end falls in every round |
| the end of the durations refused in one way, once for each round | 63, and before them 12 from a guess if the joint has a jerk limit | `narrow` and `release` in [`moving_axes_general`](../moving_axes_general/NOTES.md) and in `fixed_duration_state` |
| `over`, the first or next number of cycles, once for each round | 33 | its argument `left` falls from 33 |
| calls of the solver for one joint, on the way | `n (16 n + 1)` | not a theorem: read from the program, one for each joint and round |
| calls of the solver at the end, for the limits `P` | `431 n`: 429 halvings, the first call for the middle and one at a guessed limit, for each joint | `tighten` in `fixed_duration_general` |

The clause bounds the returned number. That this number is the count of rounds is read from the program: it is 1 for the last round and grows by 1 for each other.

## How it works

The durations that a setting allows are numbered ([`src/grid.rt`](src/grid.rt)): each binary64 number by its word, or `k δ` by `k`. Start at the first one
that is at least `t_min`. If a joint is refused it, `step` of [`any_joints`](../any_joints/NOTES.md) gives the next duration at which that joint is no longer blocked in the
same way, and the search goes on with the first allowed number from there. No way to be blocked comes back, also if the search
goes on later than `step` said, so there are at most 16 for each joint.

`k δ` is seldom a binary64 number. The solver's refusal at `T` speaks of every real duration from the number before `T` up to `T`, and `k δ` is one of them.

## The proof, in reading order

| File | What it shows |
|---|---|
| [`proofs/Counting`](proofs/Counting.antt) | rounding up to a binary64 number; multiples of a cycle; what a step rules out, in numbers |
| [`proofs/Lib`](proofs/Lib.antt) | the program's searches, and the contract |
| [`../any_joints/proofs/Lib`](../any_joints/proofs/Lib.antt) (`stepped`) | one step of joints of all kinds, from the step of one |

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the Rattle compiler and the AnTT
checker; and that the contract says what the spec means.

## Attacks

[`tests/attacks/durations`](../../tests/attacks/durations/src/lib.rt) holds four wrong planners that meet the contract without one clause: always 7000 s, no regard for the
minimum, too many cycles, and a refusal of everything. Its proofs show that the whole contract refuses their answers, for any joints.

[Three more](../../tests/attacks/durations/src/carried.rt) met the first published contract. It did not carry over all that is proved of one joint: `loose` and `loose_cycles` ignore a small change of the end speed next to
a target out of reach, and `sooner` answers a duration that the solver for one joint refuses. `Lasts` and `Answered` refuse them ([`Carried`](../../tests/attacks/durations/proofs/Carried.antt)).

Broken copies of the program are refused as well, each at the claim that it breaks: a start at 0 in place of `t_min`, a next cycle that skips durations, a cut at
6999 s in place of 7000 s, and a wrong count of rounds.

## Tests and time

[`tests/check_durations.py`](../../tests/check_durations.py) checks every motion with exact arithmetic, and shows on fractions that nothing shorter is possible: it cuts
the durations before the answer into intervals, on each of which one joint provably has no motion. It uses neither samples nor the ways of the program. **12,000 random cases** (seeds 5
and 6), **0 failures**: 10,505 motions, 1,431 refusals above 7000 s and 64 invalid inputs. In about four of ten cases there is a joint without a jerk limit or controlled by velocity, alone or beside others. The check that the solver finds nothing at `P/2`, and no middle beside a *whole* motion, is newer: it ran on 3,000 other cases (seed 93), without a failure.

[Its tests](../../tests/test_durations_checker.py) show that it refuses wrong answers: shorter than the minimum by one rounding step, longer than needed, inside a gap, one cycle more or
less, another duration's motion, too many rounds, a joint of either kind that never moves, one that ignores a small change of its speed, and one that goes on at its speed away from the target.

One call takes 0.39 ms on average over the cases of seed 5 (one run on a shared PC with other work on it, so only a rough number).

## Compared with Ruckig

Ruckig's `minimum_duration` and `DurationDiscretization::Discrete`, through its public interface, on the same cases. A joint without a jerk limit is given to it with an infinite one, and a
velocity-controlled joint with a jerk limit as the position problem of the same shape. A velocity-controlled joint without a jerk limit has no such form, so cases with one are left out, and 9,384
remain. The cases lean to hard inputs (gaps, small moves, limits from `1e-6` to `9.9e8`), so the shares say nothing about everyday moves. An end counts as missed if it is off by more
than `1e-9` of what the motion itself covers.

| Ruckig next to the answer here | minimum | cycles |
|---|---:|---:|
| gives an error, and here too: more than 7000 s | 372 | 443 |
| gives an error, and here there is a checked motion | 555 | 556 |
| its duration is not a whole number of cycles | 0 | 17 |
| misses an end | 407 | 425 |
| gives a duration, refused here because it is above 7000 s | 72 | 62 |
| the same duration to `1e-9` | 3,266 | 3,079 |
| longer than the answer here | 40 | 45 |
| shorter, by rounding: `k δ` is just below `t_min` | 0 | 27 |
| shorter, by rounding: its duration is not possible, but one within `1e-12` of it is | 0 | 6 |
| shorter, by rounding: its duration is only possible to the ends that it reaches, with limits larger by `1e-12` of themselves | 11 | 1 |
| shorter, and its duration is possible | 0 | 0 |

At the edge of a gap the shortest duration is very sensitive: raising the limits by `1e-12` of themselves can shorten it by a percent. So those 12 cases are compared through the limits and not through the duration.
