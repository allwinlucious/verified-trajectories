# Jerk-limited transfer between arbitrary states

[`check::fastest`](src/check.rt) solves [the general case](../../docs/math.md#the-least-time): the fastest motion from any
`(p0, v0, a0)` to any `(pf, vf, af)` under limits on speed, acceleration and jerk. It is proved correct, within the limits
and time-optimal within the spec's bound, for **every** input, with no premise, no fallback, no axioms and no unproved
modules.

## What is proved

The function is total, so it returns on every eight binary64 words. Its main clause is [`Answer`](specs/Lib.antt), whose parts are
in [`Contract.antt`](specs/Contract.antt). With `V, A, J` the limits and `T*` the least time over all motions:

| Result | What is proved |
|---|---|
| `Ok` | the input is valid (`Inputs`), and the row is `Safe` and `Fastest` |
| `ErrorInvalidInput` | the input is not valid; no valid input is refused this way |
| `ErrorTrajectoryDuration` | the input is valid, a least time `T*` exists, and `T*` is more than 7000 s |

* **`Inputs`.** All eight numbers are finite, `V, A, J` are in `[1e-6, 1e9)`, the end speeds and accelerations are within
  the limits, and both directional conditions of the spec hold. These are exact comparisons. The displacement can be any
  finite number.
* **`Safe`.** The row stands for a list of five or seven phases of constant jerk `±J` or `0` (`phases`). Driven one after the
  other from the exact start (`Follows`), every phase has a nonnegative length and at **every instant** the acceleration is
  within `A` and the speed within `(1 + 2⁻⁴³) V`. At the end the acceleration is exactly `af`, the speed is within `2⁻⁴³ V`
  of `vf`, and the position within `2⁻⁴³ V (T + 2⁻¹⁰²²/J)` of the target.
* **`Fastest`** is `Exact` or `Nearby`.
* **`Exact`.** `T*` is attained, is at most the time of **any** motion with a Lipschitz acceleration within the limits
  (`IsLeast`, over the reals), and is at most 7000 s. The time `T` of the row satisfies `|T − T*| ≤ 2⁻⁵² T* + 2⁻¹⁰⁷⁴/J`, and it
  is 0 when `T*` is, so for a state that is already the target. `T` itself can pass 7000 s by this rounding, about
  1.6e-12 s.
* **`Nearby`.** The row is `Exact` for the end `e` of a motion that gets further than all that take a little longer, rounded to a binary64 number, and not for the displacement asked for, `d`.
  [`Aside`](specs/Contract.antt) allows that only where all of this holds:
  - such a motion ends between the two, with `d` strictly beyond that end and `e` not
    ([`jumps`](specs/Jump.antt), decided by the solver's own exact tests);
  - it ends between `e` and the next binary64 number `x` on the side of `d` too, so `e` is that end and nothing else, and every motion for `x`
    takes at least `(1 + 2⁻¹⁰) T`: `T*` really jumps there, by that height;
  - `|e − d| ≤ 2⁻⁴⁹ P` and `|e − d| ≤ 2⁻¹⁰ |d|`, a rounding error. `P` is `|d|` for `fastest` and `|p0| + |pf|`
    for `fastest_between`. No limit and no duration is in it;
  - `|e − d|` is within the end tolerance `2⁻⁴³ V (T + 2⁻¹⁰²²/J)` too;
  - every motion for `d` takes at least `(1 + 2⁻¹⁰) T`.

  From rest to rest `T*` has no such jump, so there `e` is `d`. `Safe` still speaks of `d`. When the least time for `d` is 0, so is the row's (`Near.at_rest`). See [below](#next-to-a-jump).

`Safe` alone is relative to the limit `V`, so for a move that is small next to `V` it admits a row that stands still
([why](../../docs/math.md#an-error-is-a-share-of-the-motion), and the wrong program in
[`tests/attacks`](../../tests/attacks/position_jerk_general/src/lib.rt)). One more clause, **`found`** ([`Finds`](specs/Lib.antt)),
rules that out. It holds for one displacement `e`: the exact one asked for or, [next to a jump](#next-to-a-jump), the `e`
in `Nearby`. A refusal is what `solve` gives for the one asked for. For a row it says:

* **`Exact`**, above, for `e`.
* **`Solves`.** The row is exactly what `solve` in [`Solve.antt`](specs/Solve.antt) gives for `e`.
* **`Precise`** ([`Paced`](specs/Contract.antt)). The promise of `Safe` with the row's own `pace` in place of `V`: a sum of
  the end speeds and of the speeds that the row gains and loses. So the errors at the end are relative to the motion.

`found` admits one answer for each `e` ([`Only.antt`](../../tests/attacks/position_jerk_general/proofs/Only.antt)). `Precise` alone does
not: the pace counts `a0²/J` and `af²/J`, also when the motion is too short to gain such speeds. From `a0 = 1` back to
`af = 1` in 2⁻²¹ s with `J = 1`, a row with the two jerks swapped meets `optimal` and `Precise` and misses the distance and the
speed by 2⁻²² of them ([`Swapped.antt`](../../tests/attacks/position_jerk_general/proofs/Swapped.antt)). The program's own rows are
not that loose. In 353,794 answered random moves, most of them brief next to `A/J`, the largest errors were `4.4 · 2⁻⁵³` of the speed
gained and lost along the way and `2.0 · 2⁻⁵³` of the way driven plus that speed times the duration (measured, not proved).

There is no fallback result and no hypothesis such as the earlier `Cover`: `Answer` holds of whatever the function returns.

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the
Rattle compiler and the AnTT checker; and that `Inputs`, `Safe` and `Fastest` say what the spec means.

## Output

Read `id pjgeneral D v0 a0 vf af V A J`, with positions relative to the start. A row is `id ok sign p z h k c`. After
multiplying the end accelerations by `sign`, the phases are

    jerk +J for (p − a0)/J,  0 for h/J,  −J for (p + z)/J,  0 for k/J,  +J for (z + af)/J

with `sign` times these jerks; when `c > 0` the phase `−J` is split at acceleration zero by a cruise of `c/J`. The switch
accelerations are `p` and `−z`, and `h`, `k`, `c` are J times a length. An error is printed as `id ErrorInvalidInput` or
`id ErrorTrajectoryDuration`, followed by six zeros. A field that is not a number counts as invalid input.

## How it works

Take accelerations three times and times `3J` times as large, so that the jerk limit is 1 and what is asked of the area
under the acceleration is a dyadic number. Remove the end accelerations by extending the motion to zero acceleration at both ends.

1. **A level for a time.** For each time there is one profile that goes furthest: rise, hold, fall, given by its lower
   switch (`Level.farthest`). So the least time is the time of the first level that goes far enough and is allowed for the
   end accelerations. Some levels between are not allowed, which is where the gaps in the feasible times come from.
2. **Which direction.** [`Model.decide`](specs/Model.antt) finds, by a few exact comparisons, whether the least time
   comes from a jerk that starts up or down, and from which side of the excluded levels (`Choose.decided`).
3. **Is t enough?** [`Model.arrive`](specs/Model.antt) decides exactly whether the least time is at most `t`, for a rational
   `t`. Every comparison is between integers after squaring at most two roots. No polynomial root is isolated.
4. **Search.** Find the least binary64 word whose time is enough (`Solve.least_time`). If 7000 s is not enough,
   return `ErrorTrajectoryDuration`. The search tries a floating-point guess and its neighbour first ([below](#guesses)).
5. **Read the row off** at that time (`Solve.row`): the switches rounded down, and one hold or the cruise takes the time
   that is left, so the sum of the phases stays within a spacing of the least time.

### Next to a jump

`T*` belongs to the first level whose area reaches the target, so it can only jump past a level whose area is the greatest for a
while. A target just beyond the end of that motion needs a detour, and rounding the inputs can put a target on either side.
The spec allows the short motion for a target beyond its end by a rounding error ([the conditions](../../spec/motion.md#promise-a-target-next-to-a-jump)). With
the area's rate of change `(p + y)(2m + p y)/p` in the level `y`, where `m = r + y²` and the peak `p` is `a` when it is
held and else `sqrt(r − l + y²)`, the levels are, each by its name in [`Jump.antt`](specs/Jump.antt):

* `beyond_last`: the first level, `-f`, where the area falls after it, so `2(r + f²) < p f`. This is the direct motion.
* `beyond_ramp_alone`: the direct motion as a single ramp through 0, with `l = r`. All levels from `-f` to 0 are this motion, and the area falls after 0 if `r < 0`.
* `beyond_pause`: `-sqrt(hollow)`. The levels strictly between `±sqrt(hollow)` would have a peak below `b`, so no motion takes a little longer, whatever the area does.
* `beyond_first`: `sqrt(hollow)`, the first level after the pause, where `2m + b sqrt(hollow) < 0`.
* `beyond_held` and `beyond_ramp`: the level where the area turns from rising to falling, with the peak held and not. Which of them reaches the target was
  decided exactly before (`held_top`, `ramp_top`). `sharp_held` and `sharp_ramp` say that the turn is at the first level or later, and
  that the area falls strictly for a while after it.

`Input.jump_right` proves what `jumps` means: an end `c` with the target strictly beyond it, a motion to `c` of the time `T`, and a `δ > 0` so that no motion beyond `c`
takes a time from `T` up to `T + δ`. An earlier motion can still get beyond `c`; `Slower` in the contract rules that out for every answer.
[`Dips.antt`](lemmas/Dips.antt), [`HeldTurn.antt`](lemmas/HeldTurn.antt) and [`RampTurn.antt`](lemmas/RampTurn.antt) prove that the area falls right after each level, and [`Jumps.antt`](lemmas/Jumps.antt)
that no motion a little longer goes beyond.

[`check.rt`](src/check.rt) first solves the exact problem. `guess::aside` then estimates in floating point whether the target lies
just beyond the end of such a motion, and how far. Only if it does, the exact solver runs again, for the
end `e` of that motion, rounded to the near side, and for the next binary64 number `x` beyond it. The row for `e` counts if exact tests pass: `jumps` between `e` and
the target and between `e` and `x`, the size of `e − d` (`rounding` in [`ramps::jump`](../ramps/src/jump.rt)), its
end within the tolerance of the target (`near::closes`), and its time plus 5·2⁻¹² of it below the times of the answers for the target and for `x`, or
below 7000 s where there is none (`near::saves`). Otherwise the first answer stays. `Near.accepted` proves that these tests are
enough.

Some targets get the exact answer, though a shorter motion ends a rounding error away:

* The estimate is not proved, so it can miss a jump.
* A single ramp whose acceleration keeps its sign is the only motion for a while. If it ends at no binary64 number, every number near it
  needs the detour, up to 281 times the time ([a lone ramp](../../docs/math.md#a-rounding-error-must-not-cost-a-detour)).
* A target at or near displacement 0 may be missed only by a share of itself, which is less than a rounding error of the move. Of 10,428 such targets 246 take a detour, up to 95 times the time.
  In both cases `plan` of the library raises the limits by a hair instead.
* `near::saves` asks for a gain of 5·2⁻¹², where the contract allows 2⁻¹⁰.
* Without a first answer the direct motion has to take less than about 6986 s, because only `T* > 7000 s` is known then.

### Enclosures first

The solver is there twice. [`near_model.rt`](src/near_model.rt) and [`near_solve.rt`](src/near_solve.rt) are [`model.rt`](src/model.rt) and
[`solve.rt`](src/solve.rt) over the [enclosures of `ramps`](../ramps/NOTES.md#enclosures): 128-bit integers with an error bound. Each function
computes the same one of `specs/` as its exact twin, or answers `None` as soon as a comparison is not known. [`check.rt`](src/check.rt) asks them first (`quick`)
and takes the exact solver (`slow`) after a `None`. The input checks do the same.

**Nothing in the contracts depends on it.** `quick` promises `Known`: no answer, or the one that `specs.solve` defines. So `Answer` is proved as
before, and the output cannot depend on which of the two answered.

### Guesses

[`guess.rt`](src/guess.rt) solves the regime's closed form in floating point with about twice double precision. The
searches `find` and `find_time` in [`solve.rt`](src/solve.rt) probe that word, then step outward, then bisect. **Nothing
is claimed or assumed about the guess:** a wrong one costs probes, not accuracy.

* **What a search promises** is what it finds, `Last` in [`Solve.antt`](specs/Solve.antt): the word passes the test and the
  next one fails it. The probes do not appear in it.
* **That is one word only.** Both tests fail from some word on (`Once`), so there is a single last one, the one that the
  midpoint search `bisect` finds too (`Once.found`). So `specs.solve` still defines the answer by `bisect`, the program is proved
  to give the same words, and the theorems about `specs.solve` did not change.
* For the row, `Once` holds because the divisor is not negative (`fits_once`). For the least time it holds because a
  time after an allowed least time is enough too (`Whole.settles`, for every valid input).

## The proof

[`Whole.right`](lemmas/Whole.antt) is the main theorem, about the functions of [`Solve.antt`](specs/Solve.antt) and every valid
input. [`Lib.antt`](proofs/Lib.antt) proves that the program computes those functions, by exact arithmetic on dyadic
numbers of any size ([`ramps`](../ramps/NOTES.md#arithmetic)) and, first, by enclosures of them.

| Module | Theorem |
|---|---|
| `Level` | `farthest`: no motion goes further than the profile of the same duration, in every regime at once |
| `Level` | `tangent`: for z ≥ 0 the reached area lies above its tangents as a function of the duration |
| `Place` | `placed`: every motion has the duration of a profile that is allowed for its end accelerations |
| `Attain` | `crossing`, `dipping`: that profile is a motion within all the limits |
| `Cut`, `First` | the first point where a continuous function reaches a level, from a decidable question about rationals |
| `Choose`, `Orient`, `Rescale` | `answered`, `least_of`, `to_unit`: the choice of direction and search always gives the least time over **every** motion, for the problem as given |
| `Verdict`, `Judge`, `Cruising`, `Arrive` | `arrive_yes`, `arrive_no`: the exact comparisons of [`Model.arrive`](specs/Model.antt) answer whether that least time is at most t, for every rational t |
| `Once` | `found`: a test that fails from some word on has one last word, so a search that finds it agrees with the bisection, whatever it probes |
| `Steps`, `Grid` | a bisection over words with such a test ends at the last word that fails it; the words of the row are the last ones at most the lengths they stand for, within 2⁻⁵² of them |
| `Drift` | how much the area moves between two levels, against the time between them |
| `Rounding`, `Sound` | rounding an exact profile to words, with the hold or the cruise taking up the time that is lost, moves its speeds by at most 230·2⁻⁵² V and what it covers by at most 342·2⁻⁵² V T |
| `Pace` | the same row is also sound on the scale of its own speeds: the exact profile bounds its own errors, and its scale is at most the pace of the rounded row |
| `Drive` | such a row, driven phase by phase from the start, is within the limits at every instant |
| `Strict` | a level that takes no more time than another one that takes some is not above it |
| `Cells`, `Refer`, `Rows` | `row_fine`: for any time t from the least one up to 2⁻⁵² t past it, the row that [`Solve.row`](specs/Solve.antt) gives is one that `Sound` applies to, in every mode and regime |
| `Timed` | `least_close`: the word that the bisection finds is the least time of its level rounded up, by at most 2⁻⁵² of it and one unit; the exact test never answers no when the time is enough, not even at the least time itself |
| `Turned` | a row that `Sound` applies to is a list of five or seven phases within the limits, driven from its start or read backwards from its end, and ends close to the state asked for |
| `Units`, `Sides`, `Named` | phases in other units and with the opposite signs, which problem each side and direction stands for, and the input accelerations as words |
| `Home`, `Whole` | `Whole.right`: for every valid input, the answer of [`Solve.solve`](specs/Solve.antt) is right in the sense of [`Contract.antt`](specs/Contract.antt): a row is `Safe` and `Exact`, and no row means `TooLong` |
| `Near` | `accepted`: a row for `e` that passes the exact tests is `Safe` for the displacement asked for, and `Nearby` |
| `Input` | the same for the input test as the program makes it, and `once_right`: the search for the least time has one answer |

### The rounding argument

`ε = 2⁻⁵²`. The bisected time `t` satisfies `T* ≤ t ≤ T* + ε(T* + tiny)`, with `tiny = 2⁻¹⁰²²` in the units of the words.
Taking the exact profile of a time up to `t`, each switch and hold is rounded down, and the last hold or the cruise takes up
what is left of `t`, rounded down. That moves the top speed by at most `230 ε V`, the speed at the end by at most `161 ε V`,
and the position by at most `342 ε V T` (`Rounding`, `Rows`). A row read backwards starts at the exact start instead of ending at
the exact end, which costs at most another `161 ε V T` (`Turned`). All are below `512 ε = 2⁻⁴³`.
None of these bounds uses that `V` is the limit, only that it is at least the speeds of the exact profile. So they hold with a
sum of those speeds in place of `V` too (`Pace`), which gives `Precise`. These are proved bounds, not
measured ones; the largest errors seen are below `16 · 2⁻⁵³`.

### What the row does not say

The row is exact, but a controller that computes phase lengths from it in floating point adds its own rounding.

## Tests

The proof does not rest on these. The compiled binary is replayed exactly (rational polynomials, interior extrema)
against the proved bounds, and its times are compared with rational enclosures of `T*` that come from the polynomial
roots instead of from this search (`pjgeneral_replay` and `pjgeneral_bounds` in [`tests/common.py`](../../tests/common.py)):

| Cases, seeds 1 to 4 | Count | Failures |
|---|---:|---:|
| targets one constant-jerk interval ahead, one step off | 46,260 | 0 |
| generated states, limits up to `1e6` | 80,076 | 0 |
| gaps, speed saturation, small moves | 20,000 | 0 |
| near the changes of regime, a third of them over the whole range | 30,000 | 0 |
| least times of about 7000 s | 10,000 | 0 |
| the whole accepted range and its ends | 30,000 | 0 |
| invalid input | 252 | 0 |

The first row and the invalid inputs are the same for every seed. Another 66 edge cases, among them both jumps in the
regressions, and 9 malformed rows pass too. The largest speed and end errors are below 2% of the proved bounds,
but a [nearby answer](#next-to-a-jump) also misses the position by `e − d`, which can reach the bound when the positions are large;
the duration error reaches its bound. On the 20,019 generated cases the durations are within 1.88 ulp of `T*`.

```sh
docker compose run --rm -T py python tests/range_test.py edges position_jerk_general build/bin/position_jerk_general
docker compose run --rm -T py python tests/range_test.py range position_jerk_general build/bin/position_jerk_general --seed 1
```

## Running time

Mean per call, printing included, first 300 cases of each class, on two native x86-64 machines: a Xeon Gold 5218 (2.3 GHz) and a cloud machine about twice as fast (Modal, CPU not
reported). Before `ramps` means before the shared [numbers](../ramps/NOTES.md#arithmetic), and `ramps` before the [enclosures](#enclosures-first). The Xeon was not available for the final
binary, so its last column is the version whose input checks were still exact:

| Cases | Xeon, before `ramps` | Xeon, `ramps` | Xeon, enclosures | Cloud, `ramps` | Cloud, final |
|---|---:|---:|---:|---:|---:|
| generated states | 105 µs | 26 µs | 15 µs | 13.5 µs | **7.0 µs** |
| one constant-jerk interval ahead | 167 µs | 26 µs | 14 µs | 13.3 µs | **5.3 µs** |
| near the changes of regime | 94 µs | 27 µs | 15 µs | 13.6 µs | **6.1 µs** |
| the same over the whole range | 292 µs | 24 µs | 14 µs | 12.7 µs | **5.8 µs** |
| the whole accepted range | 244 µs | 23 µs | 13 µs | 11.1 µs | **4.9 µs** |
| ends of the range | 233 µs | 22 µs | 12 µs | 10.7 µs | **4.4 µs** |

The output is byte-identical throughout. Before it left out tests that nothing reads and probed [guesses](#guesses) first, the binary took 1.2 to 5.1 ms on the Xeon.

**Nothing bounds the time of a call.** With subnormal accelerations the enclosures often don't tell and the exact solver starts over: known slow inputs take up to
0.6 ms on the cloud machine, as before the enclosures. [Why, and what was done](../../docs/speed.md#how-the-solvers-became-faster).
