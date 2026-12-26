# One joint in exactly the given duration, with any end accelerations

[`check::fixed`](src/check.rt) moves one joint from `(0, v0, a0)` to `(D, vf, af)` in exactly the duration `T`, under limits
`V, A, J` on speed, acceleration and jerk, or says that this can't be done.
[spec/fixed-duration-general.md](../../spec/fixed-duration-general.md) says in words what [`specs/Contract.antt`](specs/Contract.antt)
says in AnTT. Everything is proved: no axioms, no unproved modules.

**The answer** is a limit `P` on the acceleration that the motion needs, a weight `m` in `[0, 1]`, and two rows: the motion of
the duration `T` within `P` that goes least far, and the one that goes furthest. The joint drives `1 − m` times the first plus `m`
times the second, at every instant. A row names two switch accelerations and two holds, and which length is what the others leave of `T`.

It has one of two forms. **Apart** (row numbers 3 to 5): the joint removes `a0` at the full jerk, drives a *middle* that starts and ends without
acceleration, and builds up `af` at the full jerk. `P`, `m` and the rows are those of the middle alone, and the two end ramps are exact. **Whole** (0 to 2):
they are those of the whole motion. This form is only given when no middle arrives. With `a0 = af = 0` the middle is the whole motion.

## What is proved

The function is total, so it returns on every nine binary64 words. `Fixed` in [`specs/Lib.antt`](specs/Lib.antt) says of the result:

| Result | What is proved |
|---|---|
| `Ok` | the input is valid, and the answer is `Told`: `Apart`, or `Whole` with `NoMiddle`. In both `P` is `Needed`, and the rows drive within it |
| `ErrorInvalidInput` | the input is not valid; no valid input is refused this way |
| `ErrorImpossible` | the input is valid, and `Unreached`: no motion of a duration in the step to `T` ends within `2⁻⁴⁴ a T⁺² + 2⁻⁵² (abs v0 + abs vf) T⁺` of `D`, with `a` the smaller of `A` and `max(abs a0, abs af) + J T`, or within `2⁻⁴⁴ V T⁺`, whichever is less |

`T⁺` is `T + 2⁻¹⁰²² (1 + 1/J)`. `answers` in [`specs/Solve.antt`](specs/Solve.antt) is the program's own test for `Ok`. For a valid input the contract says that the result is `Ok` exactly when it is true, so
two callers agree on it.

With `T` as a real number, an answer in the form *whole* says:

* **Exactly `T`.** The lengths of each row are nonnegative and their sum is `T`, not up to rounding.
* **Within the limits.** Both rows (`Follows`), and their mix, keep the acceleration within `P` and the speed within `(1 + 2⁻⁴³) V` at
  every instant.
* **On target.** The mix ends at the acceleration `af` exactly, at a speed within `2⁻⁴³ min(P T⁺, V)` of `vf`, and within
  `2⁻⁴² P T⁺² + 2⁻⁵⁰ (abs v0 + abs vf) T⁺` of `D`, and also within `2⁻⁴² V T⁺`.
* **`P` is needed.** `P ≤ A`, and `P/2` is no more than the jerk limit lets an acceleration become in the time `T`. And `P/2` is at most an end
  acceleration, or no motion within `P/2` arrives. `P/2 ≤ 2⁻⁴⁰⁰` is allowed too.
* **`HasRoomIn`.** Some motion takes a duration in the step to `T` between the two end speeds and accelerations. Without it, standing
  still could answer a change of speed below the tolerance.

* **`NoMiddle`.** No motion between the end ramps arrives.
* **`Alone`**, in the clause `last`. The solver finds none either, which is a little more: `NoMiddle` speaks of a quarter of the tolerance.

In the form *apart* the middle has all of these for its own distance, speeds and duration, with the acceleration `0` at both ends. `Joined` says it of the whole motion, end ramps
included: exactly `T`, within `A` and `(1 + 2⁻⁴³) V` at every instant, `af` exactly at the end, the error of the speed that of the middle, and the error of the position that of the middle
and what the error of the speed covers in the last ramp.

The *step to `T`* is `T` and the real numbers between it and the binary64 number before it. **Every error is a share of the motion,**
never of a limit alone: `P T²` and `P T` are the size of a motion that needs the acceleration `P`, and no motion is larger than `V T` and `V`. The smaller size counts. The reasons are in
[the spec](../../spec/fixed-duration-general.md#errors-relative-to-the-motion). The first contract had only shares of `V T`, and a joint that never moves met it on small moves under limits near `1e9`. The second had only
shares of `P T²`, and such a joint met it on long cruises. The third had one `P` for the whole motion, which cannot be below an end acceleration. A program that removed `a0` in a
quarter of a millisecond and then stood still for 7000 s met it, 0.85 m off the target. The program itself missed such targets by up to 0.6 mm. That is why the end ramps are set apart.
[`tests/attacks/fixed_duration_general`](../../tests/attacks/fixed_duration_general/src/lib.rt) proves that this wrong program met the clauses from before, and that these refuse it.

**The number of steps.** `lower`, `halve` and `halve_middle` halve the limit. A halving takes 1 from the exponent of a number below `10⁹`, and none goes below
`2⁻⁴⁰⁰`. So there are at most 429 for one form, and the solver is called at most 432 times: once for the whole motion, once for the middle, once at a guessed limit, and once for each halving of one of
them. The measure of the three recursions is `halvings` in [`proofs/Invariants.antt`](proofs/Invariants.antt). Each word of a row, and
the weight, is rounded by `find` of [`position_jerk_general`](../position_jerk_general/src/solve.rt): from a guess outwards in steps that grow by 8, then by bisection. That is at most 85
tests for a word. This last count is an argument on the code and not a theorem: the measure proved there is only that the bracket shrinks.

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the Rattle
compiler and the AnTT checker; and that the contract says what the spec means.

## How it works

The numbers are scaled as in [`position_jerk_general`](../position_jerk_general/NOTES.md#how-it-works), so that the jerk limit is 1 and
every comparison is one of exact numbers, after squaring at most one root.

1. **Two directions** (`solve`). The furthest motion is asked of the joint, and the least one of its mirror image.
2. **Is there a motion?** (`place`). Each duration has one level. It is open unless the duration is before that of the first
   level, or between those of the levels `−√g` and `√g`.
3. **The row** (`level`). The switches and holds of the level, or the ramps to the speed limit with a cruise, rounded to words. One
   length is left out, and is what the others leave of `T`.
4. **The mix** (`mix`). Where both rows end is computed exactly (`covered`). The weight is the rounded quotient. A target that
   is beyond an end by more than the tolerance is refused.
5. **Is there an answer?** (`attempt`). `A` is halved without asking, down to about `max(abs a0, abs af) + J T`, and the solver is called once.
6. **The middle** (`core` in [`middle.rt`](src/middle.rt), `tighten`). Its distance, speeds and duration are exact numbers in scaled units, and the solver is asked about it. If it finds a motion, the limit is
   halved as long as it still finds one, and the last one is `P`. If it finds none, the same is done for the whole motion.
   The clause `last` says that the solver finds nothing at `P / 2`, and for a whole motion also that it finds no middle (`Alone`).

`attempt` is the first call of the solver, for an input that is known to be valid. It also gives the reason of a refusal, `Never`, `Far` or
`Near`, and [`Refused`](specs/Contract.antt) says what each one proves. [`moving_axes_general`](../moving_axes_general/NOTES.md) asks only `attempt` during its search, and
`tighten` at the end.

### Enclosures first

Every number that decides something is there twice. [`near_rows.rt`](src/near_rows.rt) and [`near_solve.rt`](src/near_solve.rt) are [`rows.rt`](src/rows.rt) and
[`solve.rt`](src/solve.rt) over the [enclosures of `ramps`](../ramps/NOTES.md#enclosures), 128-bit integers with an error bound. Each function either gives the value of the same
function of the specs or `None`, where the enclosures do not tell, and that is its whole contract (`Known`). `within` and `middle` ask them first and take the exact solver only after a `None`,
so the answer is the same word for word, and `answers`, `Last` and the other clauses did not change. The limits (`first`, `keeps`, `first_middle`) and the middle's duration (`timed`) work in the same way.
The enclosures need no memory from the heap. The end of a row (`covered`) is computed there with fewer products and sums than in the specs, and a hold of no time is left out.
[`proofs/Steps.antt`](proofs/Steps.antt) shows that the polynomials are the same.

### The limit of the middle is guessed

`P` is a limit at which the solver finds a middle while it finds none at `P / 2`. [`halvings`](src/guess.rt) computes in binary64 how often `A` can be halved, from how far a middle gets in its time
within a limit. `skip` halves that often without asking, and the solver is asked there (`guessed`). `halve_middle` goes on from the answer, so a right guess takes two calls of the solver. If there is no motion at the
guess, `attempt_middle` starts from the top as before. Nothing is claimed about the guess. What `skip` keeps is proved: every limit on the way is one that may be tried (`Reached`).

## The proof, in reading order

It imports the lemmas of [`position_jerk_general`](../position_jerk_general/lemmas/), which are about any level and any motion.

| File | What it shows |
|---|---|
| [`lemmas/Setup`](lemmas/Setup.antt) | a joint in scaled units, for a limit on the acceleration far below that of an input |
| [`lemmas/Exact`](lemmas/Exact.antt) | rounded phases with one length left out are sound, and take exactly the duration |
| [`lemmas/Timed`](lemmas/Timed.antt) | `level` gives the words of the one level that takes the time |
| [`lemmas/Spot`](lemmas/Spot.antt) | `place` tells exactly whether that level is open, and where the gap is |
| [`lemmas/Move`](lemmas/Move.antt) | the profile of an open level is a motion, with a cruise if it needs one, and no motion of the same duration goes further |
| [`lemmas/Reach`](lemmas/Reach.antt) | no motion of a duration in the step goes further than the profile, but for a little |
| [`lemmas/Served`](lemmas/Served.antt) | so every row of `furthest` is right, and `none` means that no motion takes the duration |
| [`lemmas/Shares`](lemmas/Shares.antt), [`Cruised`](lemmas/Cruised.antt), [`Sharp`](lemmas/Sharp.antt) | the errors of a rounded row are shares of its acceleration and time, and of the speeds at its ends |
| [`lemmas/Slower`](lemmas/Slower.antt) | what a slightly shorter duration costs, in the same shares |
| [`lemmas/Final`](lemmas/Final.antt), [`Phased`](lemmas/Phased.antt), [`Placed`](lemmas/Placed.antt) | the same in the units and the direction of the input |
| [`lemmas/Covered`](lemmas/Covered.antt), [`Weight`](lemmas/Weight.antt) | the ends that the program computes are the true ones, and the weight hits the target |
| [`lemmas/Before`](lemmas/Before.antt) | the step to `T`, in scaled units |
| [`lemmas/Total`](lemmas/Total.antt) | one call of the solver is right |
| [`lemmas/Halved`](lemmas/Halved.antt), [`Lowered`](lemmas/Lowered.antt), [`proofs/Tight`](proofs/Tight.antt) | halving a limit: when it ends, what a lower limit still allows, and that `P` is needed |
| [`lemmas/Middle`](lemmas/Middle.antt), [`proofs/Inner`](proofs/Inner.antt) | the middle is a problem of the solver, with the numbers that the program computes, and its `P` is needed |
| [`lemmas/Joined`](lemmas/Joined.antt) | the end ramps and the rows of a middle are one motion of the duration `T` within the limits, and where it ends |

## Tests and time

[`tests/check_fixed_duration_general.py`](../../tests/check_fixed_duration_general.py) decides every answer on fractions, with no
tolerance but those above, every refusal at the end of the step, just after its beginning and wherever the possible durations start or
stop in it, and that the solver finds nothing at half of `P` and no middle beside a *whole* motion: no such motion ends within 7/8 of the tolerance. The last eighth is
left for the rounding of the solver's rows, so an answer that breaks `last` only there would pass. Its cases put targets at, just inside and just outside the two ends, and durations next to the least one and to
the gap. Three in ten are small moves under limits near `1e9`, one in ten is a long cruise under such limits, and one in eight has large end accelerations that last for a small part of the time. The proved program
answers 60,000 of them (seed 77) with 42,268 motions (33,670 *apart*, 8,598 *whole*), 17,721 refusals and 11 invalid inputs, and no failure. That run tested half of `P` and the middle only up to a quarter of the tolerance. The present check ran on 18,000 cases (seeds 1 and 91), with no failure.
Of the 4,224 answers of seed 1, 3,283 have a `P` that can be doubled; it refuses 3,280 of them then.

[Its tests](../../tests/test_fixed_duration_general_checker.py) show that it refuses wrong programs, each on small moves under limits of
`9e8`: one that never moves, one that moves the wrong way, one that ignores a small change of speed (from rest and at speed) or a small distance at speed, and one that
names a `P` that is not needed, also for a target just beyond reach. With large end accelerations it refuses one that only removes them and stands still, in both forms, and one that gives a *whole* motion although there is a middle, or although the solver has one just beyond its reach. On long cruises it refuses one that never moves, and one that answers a target 4 % beyond reach.

10,000 of these cases (seed 77) take 3.8 s together with reading and printing, on an AMD Ryzen 7 9850X3D in Docker with much other work on the
machine: 0.38 ms each on average, before the enclosures and the guess of `P`, when an answer needed a call of the solver for each halving. These are measured times, not bounds. What is bounded
is the number of steps.
