# queries: questions about a planned motion

**Status:** proved down to the binary64 words it returns, with no axiom and no unproved module. Not yet part of the C and Python
libraries (*Wiring it in*).

Two questions about the trajectory words that [`motion::plan`](../motion/src/plan.rt) returns, as
[library-and-online-loop.md](../../spec/library-and-online-loop.md) asks for them:

    extrema(&trajectory) -> Result<Extrema, Error>                          // least, least_at, greatest, greatest_at
    first_time_at(&trajectory, position, after) -> Result<Option<f64>, Error>

| File | What it holds |
|---|---|
| [src/extrema.rt](src/extrema.rt) | `extrema`, and `open`: the words as seven legs, or not a motion |
| [src/first.rt](src/first.rt) | `first_time_at` |
| [src/seek.rt](src/seek.rt) | the search for the first time on one leg and over the legs |
| [src/leg.rt](src/leg.rt) | a leg: a phase with the state it starts in; its height, its local minimum, its lowest point, its greatest speed |
| [src/number.rt](src/number.rt) | numbers `(n ± √r) / m`, compared and rounded exactly |
| [specs/Lib.antt](specs/Lib.antt) | what the two functions promise about the motion over the reals: start with `Extremes` and `Answered` |
| [specs/Rounding.antt](specs/Rounding.antt) | rounding a real number to a binary64 word, down and up |
| [specs/Model.antt](specs/Model.antt) | what the code computes, as functions over the rationals |
| [proofs/](proofs/) | that those functions give the truth about the real motion (`Cubic`, `Dips`, `Points`, `First`, `Search`, `Round`), and that the code computes them, and so keeps the contracts ([Answers.antt](proofs/Answers.antt), [Public.antt](proofs/Public.antt)) |

The seven phases of a trajectory come from `motion::sample` (`initial`, `phase`, `advance`, `velocity_row`, `wellformed`),
which computes them in buffers of fixed size. `legs` walks them there and hands each leg out in numbers of the heap, in a
list: a question asks for memory.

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
  `position = pf`, `after` is not past the end, the motion is not at `pf` in between **and the phases end within
  `c · u · T` of `pf`** (`Near`: `u` is the greatest speed of the motion itself, `T` its duration, `c` the solver's own
  factor), the answer is the end time. The contract states this case apart (`Targeted`). A target further away is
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

Not proved: that every planned motion ends within `c · u · T` of its target. What `motion` promises
next to the motion's own speeds is close to it, but has an underflow term, `8·2⁻⁵²` for row 2, for row 3 a sum of
speeds instead of the greatest one, and on rows 4 and 5 from rest to rest the halved factor assumes `u · T` is twice
the distance, while on a long cruise `u · T` approaches the distance and the rule is up to twice tighter than the
published distance bound. All planned test cases do.

## How it works

In the scale `σ = j·t` the state on a leg is `(a, w, q) = (a, j v, 6 j² p)`. After the length `l` the last of them, `6 j²` times
the position, is `q + 6 w l + 3 a l² + k l³` with `k = 0, 1, −1`.

* **Extrema.** Written in the acceleration `A`, a leg under a jerk `k = ±1` is `c − 3 d A + A³` with `d = a² − 2 k w`: it has one
  local minimum, at `A = √d`, of the height `c − 2 √(d³)`. So the least position on a leg is at an end or there. All these
  numbers are `(n − √r)/m`, and two of them are compared by squaring twice. No root is ever computed. The greatest
  position is the least one of the motion upside down.
* **First time.** Turned so that the leg starts above the position `x`, it stays above `x` before `b` exactly if it is above at `b` and its
  local minimum is not a dip to `x` before `b` (`clear`). That is decided exactly for a rational `b`, so bisecting the
  words of `t` gives the last word not past the first time.
* **Exact arithmetic** on the dyadic rationals of `ramps`. A call takes up to 63 exact tests of `clear`.

The proof that `clear` is right needs the first time as a real number: it is the supremum of the `b` that are clear
([First.antt](proofs/First.antt)), and continuity of the cubic puts it at the height `x`.

## Tests

[`tests/check_queries.py`](../../tests/check_queries.py) spells the phases itself in exact fractions and finds the answers another way:
the turning points as numbers `A + B √d`, compared exactly, and the first time by counting roots (Sturm). For inputs to
`motion::plan` it also checks that the words belong to the input and end at its target, and it counts a refusal as a
failure unless `plan`'s own rules ask for it. The program `queries_cli` agrees with it on all 3,439 generated cases (run on 2026-12-25):
2,125 of trajectory words, forged ones included, in units of time and length from `2⁻²⁴⁰` to `2²⁴⁰`, and 1,314 inputs to `motion::plan`,
200 of them small moves under limits up to 10⁹ and 309 with a target next to the end of a direct motion. `plan` answers 1,282 of these and refuses 32,
each by its rules. 101 are answered with the direct motion next to a jump: 96 times `first_time_at` gives the time at which it passes the target, and 5 times
"never": three asked from after that time, one that turns back short of the target and one that ends short of it.
[`tests/test_queries_checker.py`](../../tests/test_queries_checker.py) shows that the checker rejects wrong answers and wrong
programs: ones that stand still, move the wrong way or stop early, also on a small move under large limits.

Cost in CI, measured on 2026-12-24 on an x86-64 machine with 4 cores and 16 GB, with the flags of CI and everything below the
crate built before: 47 s to build and prove it with its program, and 7 s for the check of the 3,128 cases of that day.

## Wiring it in

Nothing in `motion`, `ffi`, `include/` or `python/` knows this crate yet.

1. **`rattle/ffi`**: add `//queries` to the deps, and two functions in the manner of `motion_sample`:
   `motion_extrema(trajectory, out: *mut Extrema) -> u32` and
   `motion_first_time_at(trajectory, position, after, found: *mut u32, out: *mut f64) -> u32`. `Extrema` is `#[repr(C)]`: four
   doubles. "No such time" needs its own flag (`found = 0`) or its own code, never a NaN and never an error code: it is an answer.
   Null pointers are refused as in the other functions. Their contracts hand on `specs.Extremes` and `specs.Answered`.
2. **`include/motion.h`**: the struct, the two prototypes, and that `least` and the times are rounded down, `greatest` is rounded up, and
   the motion may not be at the position yet at a returned time.
3. **`python/motion`**: `Trajectory.extrema()` and `Trajectory.first_time_at(position, after=0.0)`, which returns `None`
   for no such time.
4. **Tests**: `tests/check_queries.py` checks words, so the same cases can go through the shared library.
5. The spec's *Questions about a planned motion* and the README then say "part of the library".
