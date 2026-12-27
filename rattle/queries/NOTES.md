# queries: questions about a planned motion

**Status:** proved down to the binary64 words it returns, with no axiom and no unproved module. Part of the
library: `motion_extrema` and `motion_first_time_at` in C, `Trajectory.extrema` and `Trajectory.first_time_at` in Python
([spec](../../spec/library-and-online-loop.md#the-questions-from-c-and-python)).

Three questions about the trajectory words that [`motion::plan`](../motion/src/plan.rt) returns, as
[library-and-online-loop.md](../../spec/library-and-online-loop.md) asks for them:

    extrema(&trajectory) -> Result<Extrema, Error>                          // least, least_at, greatest, greatest_at
    first_time_at(&trajectory, position, after) -> Result<Option<f64>, Error>
    first_time_at_speed(&trajectory, speed, after) -> Result<Option<f64>, Error>

`shared_extrema`, `shared_first_time_at` and `shared_first_time_at_speed` answer them for a joint of a group that moves together, and
`motion_extrema`, `motion_first_time_at` and `motion_first_time_at_speed` for the `Motion` of [`joint_modes`](../joint_modes/NOTES.md), which is either.

| File | What it holds |
|---|---|
| [src/extrema.rt](src/extrema.rt) | `extrema`, and `open`: the words as seven legs, or not a motion |
| [src/first.rt](src/first.rt) | `first_time_at`, `first_time_at_speed` |
| [src/shared.rt](src/shared.rt) | a joint of a group: its two rows merged into legs, and the three questions |
| [src/phases.rt](src/phases.rt) | `phases`, `shared_phases`, `motion_phases`: the pieces of constant jerk (`Phased`; `Drawn` says what their exact numbers mean) |
| [src/joint.rt](src/joint.rt) | the three questions for either kind of motion |
| [src/seek.rt](src/seek.rt) | the search for the first time on one leg and over the legs |
| [src/leg.rt](src/leg.rt) | a leg: a phase with the state it starts in; its height, its local minimum, its lowest point, whether its greatest speed covers a distance |
| [src/number.rt](src/number.rt) | numbers `(n ± √r) / m`, compared and rounded exactly |
| [specs/Lib.antt](specs/Lib.antt) | what the two functions promise about the motion over the reals: start with `Extremes` and `Answered` |
| [specs/Question.antt](specs/Question.antt) | what an answer means, for any motion of which it is known where it is when |
| [specs/Shared.antt](specs/Shared.antt) | the legs of a joint of a group, that they are the sampled motion (`Same`), and what is promised about it |
| [specs/Slopes.antt](specs/Slopes.antt) | the speed on a leg as a leg |
| [specs/Rounding.antt](specs/Rounding.antt) | rounding a real number to a binary64 word, down and up |
| [specs/Model.antt](specs/Model.antt) | what the code computes, as functions over the rationals |
| [proofs/](proofs/) | that those functions give the truth about the real motion (`Cubic`, `Dips`, `Points`, `First`, `Search`, `Round`), that a group's legs are the sampled motion (`Agree`), that no planned motion is refused (`Joint`), and that the code computes them, and so keeps the contracts ([Answers.antt](proofs/Answers.antt), [Public.antt](proofs/Public.antt)) |

The seven phases of a trajectory come from `motion::sample` (`initial`, `phase`, `advance`, `velocity_row`, `wellformed`),
which computes them in buffers of fixed size. `legs` walks them there and hands each leg out in numbers of the heap, in a
list: a question asks for memory. The rows of a group's joint come from `shared_motion` in the same way (`gathered`), and are copied with their
exact values (`proofs/Gathered.antt`).

## What is promised

The motion is the cubic that each phase spells, at every **real** time from 0 to the end (`Passes tr t p`: at the time
`t` the motion is at `p`). Nothing is said by samples.

* `Extremes`: the exact least position `m` is one that the motion takes, no position it takes is below it, and `s` is the
  **first** time at which it is taken. `least` is `m` rounded **down** and `least_at` is `s` rounded down. For the greatest
  position `greatest` is rounded **up**, its first time down.
* So `least ≤ p(t) ≤ greatest` holds at every real time `t` of the motion: the pair encloses it. `least` itself is in
  general not a position of the motion, but the last binary64 number that is not above `m`. Beyond the finite numbers
  the two are `−∞` and `+∞`.
* `Answered`: `Some(t)` is the first real time `s ≥ after` at which the motion is at `position`, rounded down. `None`
  holds only if there is no such real time, and `position` is not the target below.
* **Rounding.** Each number returned is one exact real number rounded in a fixed direction to a binary64 word, so there is
  one right answer and the error is under one unit in the last place. Zero is always the word 0.
* **Times are rounded down**, so at the returned time the motion **may not be at the position yet**. It gets there before
  the next binary64 number, and `sample` at the returned time can differ from the position.
* **The target.** In position control the phases end within the solver's tolerance of `pf`, not always on it. If
  `position = pf`, `after` is not past the end, the motion is not at `pf` in between **and the phases end near
  `pf`** (`Near`: from rest to rest within `25·2⁻⁵³` of the distance, plus `2⁻¹⁰³⁴`; otherwise within `c · u · T`, where `u` is the greatest speed of the
  motion itself, `T` its duration and `c` the solver's own factor; at one speed `v` within `|v| (2⁻⁵⁰ T + 2⁻¹⁰⁰⁰)`), the answer is the end time. Proved: a motion of `position` or `position_jerk`, the two solvers for moves from rest to rest, always ends so near if it takes time (`Hits`,
  [Target.antt](proofs/Target.antt)), so its target is never "never". The same is proved of a motion that takes time at one speed without a jerk limit: one whose speed jumps, or that of a joint which a zero limit lets only go on ([Glide.antt](proofs/Glide.antt)). `plan_axes` always uses them, `plan` only if the length of the move is exactly a binary64 number, without a jerk limit also 0 or at least `2⁻⁷⁴`, and no limit is infinite or zero
  ([which moves](../../spec/library-and-online-loop.md#questions-about-a-planned-motion-the-first-version)). The contract states this case apart (`Targeted`). A target further away is
  "never" reached, like any other position.
* **Next to a jump of the least time** `plan` may answer with the direct motion, or another that gets further than all that take a little longer, which ends at the displacement that counts, `e`,
  and not at the target (`Counts` in the specs of `motion`). `Near` is still measured from the target. The motion mostly passes the target on its way:
  then `first_time_at(pf, 0)` gives that time, before the end, and "never" if asked from after it. With accelerations at the ends it can, rarely, stay
  short of the target, because it turns back before it or because it ends before it; then the answer is "never" ([why](../../spec/library-and-online-loop.md#questions-about-a-planned-motion-the-first-version)).
* **`extrema` does not know that rule.** It speaks of the phases alone, so for a target missed by a rounding
  `first_time_at(pf)` can answer the end time for a position outside `[least, greatest]`, and "never" for the positions
  strictly between the end of the phases and `pf`.
* **Errors** hold only for words that are not a motion (`Motion`: `motion`'s own rules, and no phase of negative
  length), a position or time that is not a number to ask about (`Asked`), or a **time** from the overflow threshold on
  (`TooLarge`). For `extrema` it is the first time of an extremum, so then all its times are too large.
* **No planned motion is refused** (`Accepts`, `Replies`). `motion` promises for the trajectories of `plan` that no phase
  is negative and that they take at most 7001 s (`Forward` and `Brief` in `specs.Always`); for every such trajectory
  `extrema` answers, and `first_time_at` does for every finite position and time `after ≥ 0`.

* **A speed is a position of another motion.** Six times the speed on a leg is a leg without its cubic term (`speeds`), so the search and its proof are the
  same. The end counts as having the target speed, without a condition on the distance ([why](../../spec/library-and-online-loop.md#the-first-time-at-a-speed)).
* **A joint of a group** (`SharedExtremes`, `SharedAnswered`, `SharedSpeedAnswered`) has legs between the switch times of either of its two rows. `Same` says that at
  every rational time from 0 to `T` they are at the exact position and speed that `shared_motion::sample::sample` rounds, and at no other. In position control the end
  counts as being at `pf`. A motion that takes no time has its speed at `0` from this joint's own words, as `sample` does (`entry`, `paced`), and not from those of the reference: these
  say 0 for a joint that is thrown from one speed to another at once, and so the speed 0 was found there until 2026-12-25.
* **Where the speed jumps** the legs have the speed of the motion, one leg with no acceleration, also for a joint of a group (kind 4). The speed before the motion and those that a jump passes over
  are never found ([why](../../spec/library-and-online-loop.md#the-first-time-at-a-speed)). A joint of a group with a zero jerk limit has one leg at its acceleration: its first phase would be longer than the motion.
* **No motion in a plan of `joint_modes` is refused** (`MotionAccepts`, `MotionReplies`), whatever kind it is. For this [`shared_motion`](../shared_motion/NOTES.md)
  promises of the motions that it writes that no phase is negative and that each row takes the whole duration, 7000 s at most (`Spanned`).

Not proved: that every other planned motion ends within `c · u · T` of its target, also one at one speed under a jerk limit, and from rest to rest where the length of the move is not a binary64 number (`0.1` to `0.7`). What `motion` promises
next to the motion's own speeds is close to it, but has an underflow term, `8·2⁻⁵²` for row 2, and for row 3 a sum of
speeds instead of the greatest one. All planned test cases do.

## How it works

In the scale `σ = j·t` the state on a leg is `(a, w, q) = (a, j v, 6 j² p)`. After the length `l` the last of them, `6 j²` times
the position, is `q + 6 w l + 3 a l² + k l³` with the rate `k` of the leg.

* **Extrema.** Written in the acceleration `A = a + k l`, `k²` times a leg under a rate `k ≠ 0` is `c − 3 d A + A³` with `d = a² − 2 k w`: it has one
  local minimum, at `A = √d`, of the height `(c − 2 √(d³)) / k²`. The rate is `±1` for one joint, and any rational number for a joint of a group. So the least position on a leg is at an end or there. All these
  numbers are `(n − √r)/m`, and two of them are compared by squaring twice. No root is ever computed. The greatest
  position is the least one of the motion upside down.
* **First time.** Turned so that the leg starts above the position `x`, it stays above `x` before `b` exactly if it is above at `b` and its
  local minimum is not a dip to `x` before `b` (`clear`). That is decided exactly for a rational `b`, so bisecting the
  words of `t` gives the last word not past the first time.
* **Exact arithmetic** on the dyadic rationals of `ramps`. A call takes up to 63 exact tests of `clear`.

The proof that `clear` is right needs the first time as a real number: it is the supremum of the `b` that are clear
([First.antt](proofs/First.antt)), and continuity of the cubic puts it at the height `x`.

## Tests

[`tests/attacks/queries`](../../tests/attacks/queries/) proves that the contracts admit one answer to each question, and holds
wrong programs that they refuse.

[`tests/check_queries.py`](../../tests/check_queries.py) spells the phases itself in exact fractions and finds the answers another way:
the turning points as numbers `A + B √d`, compared exactly, and the first time by counting roots (Sturm). For inputs to
`plan` it also checks that the words belong to the input and end at its target, and it counts a refusal as a
failure unless `plan`'s own rules ask for it. [`tests/check_group_queries.py`](../../tests/check_group_queries.py) asks the library and `queries_cli` with it.
The program agrees with it on all 3,439 generated cases of 2026-12-26:
2,125 of trajectory words, forged ones included, in units of time and length from `2⁻²⁴⁰` to `2²⁴⁰`, and 1,314 inputs to `plan`,
200 of them small moves under limits up to 10⁹ and 309 with a target next to the end of a direct motion. `plan` answers 1,289 of these and refuses 25,
each by its rules. The program plans as the library does, with [`outside::plan`](../outside/src/plan.rt), so 7 of the 1,289 start outside the limits and first
get back within them. Both questions about these are refused ([why](../../spec/start-outside.md), point 13), and the checker takes no other answer. 101 are answered with the direct motion next to a jump: 96 times `first_time_at` gives the time at which it passes the target, and 5 times
"never": three asked from after that time, one that turns back short of the target and one that ends short of it.
[`tests/test_queries_checker.py`](../../tests/test_queries_checker.py) shows that the checker rejects wrong answers and wrong
programs: ones that stand still, move the wrong way or stop early, also on a small move under large limits.

Cost in CI, measured on 2026-12-24 on an x86-64 machine with 4 cores and 16 GB, with the flags of CI and everything below the
crate built before: 47 s to build and prove it with its program, and 7 s for the check of the 3,128 cases of that day.
