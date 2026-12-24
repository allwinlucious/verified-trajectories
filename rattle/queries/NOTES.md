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
| [src/leg.rt](src/leg.rt) | a leg: a phase with the state it starts in; its height, its local minimum, its lowest point |
| [src/number.rt](src/number.rt) | numbers `(n ± √r) / m`, compared and rounded exactly |
| [src/phases.rt](src/phases.rt) | the phases of the seven rows: **a copy** of private functions of `motion` (see *Wiring it in*) |
| [specs/Lib.antt](specs/Lib.antt) | what the two functions promise about the motion over the reals: start with `Extremes` and `Answered` |
| [specs/Model.antt](specs/Model.antt) | what the code computes, as functions over the rationals |
| [lemmas/](lemmas/) | that those functions give the truth about the real motion |
| [proofs/](proofs/) | that the code computes them, and so keeps the two contracts ([Answers.antt](proofs/Answers.antt), [Public.antt](proofs/Public.antt)) |

## What is promised

The motion is the cubic that each phase spells, at every **real** time from 0 to the end (`Passes tr t p`: at the time
`t` the motion is at `p`). Nothing is said by samples.

* `Extremes`: `least` is a position the motion takes at a time `s`, no position it takes is below it, and `least_at` is
  that `s`; the same upside down for `greatest`.
* `Answered`: `Some(t)` is the first real time `s ≥ after` at which the motion is at `position`. `None` holds only if there
  is no such real time, and `position` is not the target below.
* **Rounding.** Each number returned is the exact real number rounded toward zero to a binary64 word (`Rounds`): the last
  word whose size is not above it. So the error is under one unit in the last place, there is one right answer for each
  exact number, and zero is always the word 0.
* **The target.** In position control the phases end within the solver's tolerance of `pf`. If `position = pf`, `after` is not past the
  end and the motion is not at `pf` in between, the answer is the end time. The contract states this case apart (`Targeted`).
* **Errors** hold only for words that are not a motion (`Motion`: `motion`'s own rules, and no phase of negative
  length), a position or time that is not a number to ask about (`Asked`), or an answer from the overflow threshold on (`TooLarge`):
  for `extrema` a least or greatest position or its time, for `first_time_at` the time.

If an extremum is taken more than once, the contract allows any of the times. The code gives the earliest leg's.

## How it works

In the scale `σ = j·t` the state on a leg is `(a, w, q)` and the position is `q + 6 w l + 3 a l² + k l³` with `k = 0, 1, −1`.

* **Extrema.** Written in the acceleration `A`, a leg under a jerk is `c − 3 d A ± A³` with `d = a² ∓ 2 w`: it has one
  local minimum, at `A = √d`, of the height `c − 2 √(d³)`. So the least position on a leg is at an end or there. All these
  numbers are `(n − √r)/m`, and two of them are compared by squaring twice. No root is ever computed. The greatest
  position is the least one of the motion upside down.
* **First time.** Turned so that the leg starts above the position `x`, it stays above `x` before `b` exactly if it is above at `b` and its
  local minimum is not a dip to `x` before `b` (`clear`). That is decided exactly for a rational `b`, so bisecting the
  words of `t` gives the last word not past the first time.
* **Exact arithmetic** on the dyadic rationals of `ramps`. A call takes up to 63 exact tests of `clear`.

The proof that `clear` is right needs the first time as a real number: it is the supremum of the `b` that are clear
([First.antt](lemmas/First.antt)), and continuity of the cubic puts it at the height `x`.

## Tests

[`tests/check_queries.py`](../../tests/check_queries.py) spells the phases itself in exact fractions and finds the answers another way:
the extrema from enclosed square roots, the first time by counting roots (Sturm). The program `queries_cli` agrees with it on all
3,106 generated cases: 2,106 of trajectory words, forged ones included, and 1,000 inputs to `motion::plan`, which
plans 969 of them.
[`tests/test_queries_checker.py`](../../tests/test_queries_checker.py) shows that the checker rejects wrong answers.

## Wiring it in

Nothing in `motion`, `ffi`, `include/` or `python/` knows this crate yet.

1. **`rattle/motion/src/sample.rt`**: make `phase`, `advance`, `velocity_row` and `wellformed` public (`pub fn`; no contract
   changes). Then delete `src/phases.rt` and the proofs that only it needs, and import the four from `motion::sample`.
   Also state in `specs.Safe` that no phase of a planned trajectory has a negative length. `motion` proves that on every row
   (`Lengths` in its proofs) but its contract does not say it, so nothing proved here excludes that a planned motion is refused.
   The tests check it: `queries` refuses none of the motions that `plan` returns there.
2. **`rattle/ffi`**: add `//queries` to the deps, and two functions in the manner of `motion_sample`:
   `motion_extrema(trajectory, out: *mut Extrema) -> u32` and
   `motion_first_time_at(trajectory, position, after, found: *mut u32, out: *mut f64) -> u32`. `Extrema` is `#[repr(C)]`: four
   doubles. "No such time" needs its own flag (`found = 0`) or its own code, never a NaN and never an error code: it is an answer.
   Null pointers are refused as in the other functions. Their contracts hand on `specs.Extremes` and `specs.Answered`.
3. **`include/motion.h`**: the struct, the two prototypes, and that times and positions are rounded toward zero.
4. **`python/motion`**: `Trajectory.extrema()` and `Trajectory.first_time_at(position, after=0.0)`, which returns `None`
   for no such time.
5. **Tests**: `tests/check_queries.py` checks words, so the same cases can go through the shared library.
6. The spec's *Questions about a planned motion* and the README then say "part of the library".
