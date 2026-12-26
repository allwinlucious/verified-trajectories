# Jerk-limited transfer with limits per direction

[`check::fastest`](src/check.rt) solves the [spec](../../spec/position-jerk-directional-1dof.md): the fastest motion of
one joint from any state within the limits to any admissible target state, with a jerk limit `J` and separate limits in
each direction, `v_min ≤ v ≤ v_max` and `a_min ≤ a ≤ a_max`. It is proved for **every** input, with no premise, no
axiom and no unproved module. It is a text program of its own (`position_jerk_directional_cli`, rows
`id pjdirectional D v0 a0 vf af v_min v_max a_min a_max J`), and the motion library calls it for one joint whose limits differ.

## What is proved

The function is total, so it returns on every ten binary64 words. Its main clause is [`Answer`](specs/Lib.antt), whose
parts are in [`Contract.antt`](specs/Contract.antt). `T*` is the least time over all motions.

| Result | What is proved |
|---|---|
| `Ok` | the input is valid (`Inputs`), and the row is `Safe` and `Fastest` |
| `ErrorInvalidInput` | the input is not valid; no valid input is refused this way |
| `ErrorTrajectoryDuration` | the input is valid, a least time `T*` exists, and `T*` is more than 7000 s |

* **`Inputs`.** All ten numbers are finite; `v_max`, `a_max`, `J`, `−v_min` and `−a_min` are in `[1e-6, 1e9)`; both
  states are within the limits; both directional conditions of the spec hold. These are exact comparisons. The
  displacement can be any finite number. There is no other refusal: no pair of limits per direction is refused for
  being too far apart or too lopsided.
* **`Safe`.** The row stands for five or seven phases of jerk `±J` or `0` (`phases`). Driven one after the other from
  the exact start (`Follows`), every phase has a nonnegative length, and at **every instant** the acceleration is
  within `[a_min, a_max]` exactly and the speed within `[v_min − 2⁻⁴¹ S, v_max + 2⁻⁴¹ S]`. At the end the acceleration
  is exactly `af`, the speed is within `2⁻⁴¹ S` of `vf` and the position within `2⁻⁴¹ S (T + 2⁻¹⁰²²/J)` of the target.
  `S` is the **pace** of the row: `|v0| + |vf|` and every change of speed along the row, added up without sign. In
  the words of the row, with `b = sign·a0` and `f = sign·af`, it is
  `|v0| + |vf| + (|p|(p + h) + |z|(z + k) + (f|f| − b|b|)/2 + 2·2⁻¹⁰²²(|p| + |z| + J T + 2⁻¹⁰²²))/J`. No limit
  enters it, and no acceleration that the row only starts from or ends at:
  see [below](#what-the-allowances-are-parts-of).
* **`Fastest`** is `Exact` for the displacement `D`, or `Nearby`. **`Exact`:** `T*` is attained, is at most the time of
  **any** motion with a Lipschitz acceleration within the four limits (`IsLeast`, over the reals), and is at most
  7000 s. The time `T` of the row satisfies `|T − T*| ≤ 2⁻⁵² T* + 2⁻¹⁰⁷⁴/J`, and it is 0 when `T*` is. **`Nearby`:**
  `Exact` holds for a binary64 number `e` next to `D` across a jump of the least time, with the clauses of `Aside`
  ([below](#near-a-jump-of-the-least-time)). The row is `Safe` for `D` either way.
* **`found`**, the second clause: there is a displacement, `D` itself or such an `e`, of which the result is the spec
  function [`solve`](specs/Solve.antt), and a row is a motion to `D` within its tolerances. So the contract admits
  one result for each displacement that a result may stand for: next to a jump two, the one for `D` (a row, or the
  refusal as too long where `D` itself takes more than 7000 s) and the row for `e`, and elsewhere one.

`fastest_between` is the same from a position `p0` to a position `pf`, over their exact difference.

### What differs from what was asked

* **The speed limits are kept up to `2⁻⁴¹ S`, not exactly.** The accelerations are rounded towards zero and keep their
  limits exactly. The speeds are sums of rounded parts, and a state on a speed limit can be passed by a rounding error.
  The allowance contains no limit: see [below](#what-the-allowances-are-parts-of).
* **A row of the spec changed during the proof.** For a side that starts above its peak, where the table's case would
  need a peak below `a0` (modes 3 to 6), the row is the one at the **lower** end of the excluded levels: the start is
  the peak and the switch is `z = −√g`, so the acceleration falls from `a0` to `+√g`, and the trough is never held
  (one branch of `row_ramp` and of `row_sunk`). The row first written there has a peak below `a0` and is no motion.
  The row at the **upper** end, `z = +√g` or a trough held at `a'`, is `row_gap` of mode 7 only, and did not change.
  The spec page says so under *Rows*.

### What the allowances are parts of

The time error is relative to `T*`. The end error and the speed allowance are relative to the pace `S`: the speeds at
the two ends of the row and every change of its speed, added up without sign (the integral of `|a|`), and a part for
underflow. It contains no limit. Reason: a bound relative to a limit admits wrong rows for a small move under large
limits. For `D = 2⁻²⁰` from rest to rest under limits near `1e9`, an end error of `2⁻⁴³ v_max T` is larger than the
move, so a row that stands still would pass. Here that row has the pace `2⁻¹⁰²¹ (h + 2⁻¹⁰²²)/J` and is refused:
[`tests/attacks/position_jerk_directional`](../../tests/attacks/position_jerk_directional/src/lib.rt) proves it, and
proves that `found` admits no second answer on any input.

**The pace contains no acceleration that the row only starts from or ends at.** Until 2026-12-25 it was
`|v0| + |vf| + (a0² + af² + p(p + h) + z(z + k) + 2·2⁻²⁰⁴⁴)/J`, with a constant of `2⁻⁴³`. `a0²/J` is the speed it
would take to remove `a0`, so on a short move between two standing accelerations `Safe` admitted a wrong row, which a
review found: for `9.800002080483096e-13 0 1 1.4000002000345069e-06 1 -9e8 9e8 -9e8 9e8 1` the row
`1 1 -1 1.3999999959314722e-06 0 0` never uses the jerk and misses `vf` by `2.0e-13`, and `2⁻⁴³·4` covered that. Now
its pace is `2.8e-6` and `2⁻⁴¹ S = 1.3e-18`: `Safe` refuses it under any limits, proved as `kept_safe` in the attack
package, whose second wrong solver answers this row.

How it is proved. A row of a side has the accelerations `b → P → −Z → f` in the units of the side.
* Where the exact switch `z` is at or above zero, the bounds of [`proofs/Sound.antt`](proofs/Sound.antt) hold on the
  old scale, and that scale is at most 4 times what the row does (`old_pace` in [`proofs/Pace.antt`](proofs/Pace.antt)):
  `a0²` and `af²` are bounded by the change of speed between `0` and the peak or the trough, which the row passes.
* Where `z` is below zero the acceleration stays above zero and the row passes neither. This is the case of the row
  above. The bounds are done again on what the row does ([`proofs/Raised.antt`](proofs/Raised.antt)): the error of the
  end speed, of the top speed and of the position, each from the rounding of `P`, `Z` and `H`. The reference position
  there is bounded on the same scale by a second form of the drift lemma (`sunk` in [`proofs/Drift.antt`](proofs/Drift.antt),
  `refer_low` in [`proofs/Refer.antt`](proofs/Refer.antt)).
* [`proofs/Whole.antt`](proofs/Whole.antt) turns the side's units, sign and direction into the pace of the contract
  (`on_pace`).

The factor 4 of the first case is why the constant is `2⁻⁴¹`.

**The proved bound contains the two end speeds, also for the velocity.** A row that misses a change of speed below
`2⁻⁴¹` of the end speeds meets `Safe`: from `v0 = 2²⁹` to `vf = 2²⁹ + 2⁻²⁰` over `2²⁰ + 2⁻³⁰` with `J = 1`, a row that
keeps its speed for the least time misses `vf` by 8 steps of binary64 and is admitted. `found` refuses it, and so does
the checker's second bound. Reason: the bounds of `proofs/Sound.antt` are on a scale that contains them.

**The checker has a second, smaller bound, which is not proved.** `R` is the pace without the end speeds. The checker
requires the speeds within `2⁻⁴⁶ R` and the end position within `2⁻⁴⁶ (|v0| + R)(T + 2⁻¹⁰²²/J)`, next to the proved
clauses. Its `selftest` holds both rows above: the first is refused by the proved clause alone, the second only by
this bound. The solver's rows keep it with room: on 20,582 rows the largest misses were `3.3·2⁻⁵² R` and
`2.3·2⁻⁵² (|v0| + R) T`.

### Near a jump of the least time

`T*` jumps where the first root of the closed form appears or disappears, and the exact answer for a target one
binary64 step beyond such a place is a detour. The owner decided on 2026-12-24 that a rounding error of the target must
not cost that. The solver has the rule of `position_jerk_general`, with the same clauses and allowances, at its five
kinds of motion: [`specs/Jump.antt`](specs/Jump.antt) lists the motions of at most two ramps (the direct motion, the
same as a single ramp through zero, the last motion before the gap and the first after it) since 2026-12-25, and the
crests since 2026-12-26. `Fastest` in
[`specs/Contract.antt`](specs/Contract.antt) is `Exact` for the displacement or `Nearby`: `Exact` for a number `e` at
the end of such a motion, with the clauses of `Aside`. The spec states them under
[*Near a jump of the least time*](../../spec/position-jerk-directional-1dof.md#near-a-jump-of-the-least-time).

**Where it is in the program.** [`src/check.rt`](src/check.rt): `solved` solves exactly, asks the guess
`guess::aside` whether a listed motion ends within `2e-15` of the positions' sizes (it computes the ends of the
motions of two ramps and of the crests in floating point), lets `place` find the two
neighbouring words `m` and `x` at that end with the exact test `jumps`, and `nearby` solves for both and takes the row
for `m` only if all clauses pass their exact tests (`saves` and `closes` in [`src/near.rt`](src/near.rt), `rounding` of the crate `ramps`).
`aside` and `place` are unproved and no clause depends on them: a miss leaves the exact answer.

**What is proved.** `taken` in [`proofs/Lib.antt`](proofs/Lib.antt): where the tests of `nearby` pass, the row meets
`Solved` and `WordsAt`, with **Height** and **Gain** from `accepted` in [`proofs/Near.antt`](proofs/Near.antt) (a row
that saves `5·2⁻¹²` of the rounded time of another leaves `2⁻¹⁰` between the least times). `WordsAt` says that the row
is `solve` of `e` and a motion to the target itself within its tolerances. The second part was added after the wrong
programs showed that the first alone, with `Aside`, is all that refuses a row for another displacement.

**What stays a detour.** A single ramp with `a0 af > 0` whose end is no binary64 number, since both neighbours are
detours and **Height** fails. A target further off than `2⁻⁴⁹ (|p0| + |pf|)`, 8 to 16 binary64 numbers for a
displacement. And every target for which the guess misses the end: that is tested, not proved.

**Crests.** Until 2026-12-26 they were a known difference from `position_jerk_general`, which lists them
(`beyond_held`, `beyond_ramp`) and gives the short motion there: for `−3 0 0.5 1` under `|a| ≤ 3` this
solver took 5.32 s to the number at `−29/6` and the general solver 3 s. Now both take 3 s. What was written:

* [`specs/Jump.antt`](specs/Jump.antt): `beyond_held` and `beyond_ramp` for a side with two limits. Of the two limits
  only that of the peak enters a crest, whose trough stays above zero, so `sharp_held`, `sharp_ramp` and `unturned` are
  imports of the general solver's, and the ends are compared with `held_top` and `ramp_top` of
  [`specs/Model.antt`](specs/Model.antt), which were imports already. Reading a side backwards and the other direction
  exchange the limit of the peak with that of the trough (`oriented`, `other`).
* [`src/model.rt`](src/model.rt): the five functions, each proved to compute the spec's by the default tactic.
* [`src/guess.rt`](src/guess.rt): `crest` computes, for each of the four readings (forwards and backwards in time,
  with the signs as given and all changed), the crest with the peak held at its limit and the one without a hold,
  and `three` where it ends, in the double precision of the other ends. The peak is taken from the trough, so that
  the motion ends at the speed asked for: an error of the trough then moves the end only by its square, since the
  end is the furthest one. Without this guess the exact tests are never asked.
* [`tests/attacks/position_jerk_directional`](../../tests/attacks/position_jerk_directional/proofs/TwoEnds.antt):
  `held_down` and `ramp_down`, the two kinds in the proof that `jumps` can only turn from yes to no as `e` moves away
  from the target.
* The checker's port of the two tests, and the stress test, which asks for the short motion beyond a crest and
  has states built around one (`crest`).

The reason first given for leaving crests out, that a crest's end cannot be compared exactly, was wrong. The spec has
the reasons for listing them, under [*Crests*](../../spec/position-jerk-directional-1dof.md#crests).

**`jumps` can hold where the least time does not jump.** The last motion before the gap, read in the other direction,
is listed on the side on which quicker motions get further. `Slower` refuses the row there. The stress test's `rule`
compares only whether the least time jumps.

**Tests.** [`tests/stress_directional_near.py`](../../tests/stress_directional_near.py): `rule` compares `jumps` with
the table of jumps and the exact least time and fails when no jump was among the ends; `cases` and `check` ask for the
short motion wherever the clauses allow it and for the exact answer elsewhere, and the program of the commit before
the rule fails `check` on every target that gets the short motion now. The numbers of the run are in the spec. The
checker's generated cases hold three inputs next to a jump (`near_single_ramp`, `near_exact_too_long`, `near_crest`),
and its own test their rows, right and wrong. The places where `T*` jumps are in the spec, under
[*Where the least time jumps*](../../spec/position-jerk-directional-1dof.md#where-the-least-time-jumps), with the detours
measured by [`tests/stress_directional_jumps.py`](../../tests/stress_directional_jumps.py).

**The time of a plan with the rule is not measured natively.** It adds the guess to every plan, since 2026-12-26 with
the crests of the four readings in it, and two solves where the guess says yes. The times under
[*Number of steps*](#number-of-steps) are from before the rule. Measured on 2026-12-26 for the crests alone, under
x86-64 emulation on an Apple M-series laptop: the text program on ten copies of the 4,076 cases of CI, the least of
seven runs, twice, took 446 and 447 ms with the rule at four kinds and 453 and 457 ms with crests, so 0.2 µs more a
case in 11 µs. The two programs give the same answers but for `near_crest`.

## Method

Guess in floating point, decide with exact integers, as `position_jerk_general` does, with its numbers
([`ramps::nat`](../ramps/src/nat.rt)). The crate depends on `position_jerk_general` and takes from it what does not
depend on which limit is which:

* 55 definitions of the spec: the comparisons of [`specs/Model.antt`](specs/Model.antt) and the words, searches and
  parts of a row of [`specs/Solve.antt`](specs/Solve.antt) are imports of the general solver's;
* 16 proof modules of its [`lemmas/`](../position_jerk_general/lemmas): `Bent`, `Compete`, `Cut`, `First`, `Foot`,
  `Grid`, `Hold`, `Once`, `Phase`, `Radical`, `Ramp`, `Reads`, `Segment`, `Span`, `Steps` and `Turnover`.

Sharing them took about a sixth of the lines of `proofs/` and a quarter of those of `specs/` away, as counted when it
was done. The other proof modules of that time have the general solver's file of the same name as their model, and many lines are still the same, but their
statements differ: a motion has two limits of the speed and two of the acceleration here (`specs/Motion.antt`), and a
side carries `a` and `a'`. To share them, the general solver's lemmas have to be stated for limits per direction and
used there with both limits equal. That is a change of `position_jerk_general`, which is not made here.

1. [`prepared`](specs/Solve.antt) scales to jerk 1 (accelerations times 3, times times `3J`, speeds times `9J`), so
   that the area asked for is a dyadic number.
2. [`decide`](src/model.rt) chooses the direction and the side of the excluded levels by exact comparisons.
3. [`arrive n s t`](src/model.rt) decides whether the least time of that mode is at most `t`, for a rational `t`, by
   comparing integers after squaring away at most two square roots. It follows the four cases of the spec's table;
   the third, a held trough under a peak that is not held, is the one that symmetric limits do not have.
4. [`least_time`](src/solve.rt) searches the binary64 words for the least one that passes.
5. [`row`](src/solve.rt) reads the row off at that time: each word is the last one that passes an exact test of the
   form `β x ≤ α + σ √g`.

There are no enclosures: every test is exact. The general solver decides most tests on intervals of 128-bit integers
first; that step is left out here and can be added without touching the contract.

## Number of steps

One search ([`find`, `find_time`](src/solve.rt)) keeps a bracket `(lo, hi)` of words, at first `(0, word of 2⁴⁴)`,
which is `4805340802404319232` words wide. [`probe`](src/solve.rt) picks the next word:

* the guess, when it lies strictly inside the bracket: one test, after which the guess is an end of the bracket;
* else a step from the end that the guess lies at or beyond, when the step is shorter than the bracket. The steps are
  1, 8, 64, …, `2⁵⁷`, then `2⁶⁰` each time;
* else the midpoint.

A step that passes moves the end and the next step is larger. A step that fails leaves a bracket as wide as that
step, and from then on every probe is a midpoint. The steps `1 + 8 + … + 2⁵⁷` and four steps of `2⁶⁰` fit in the
bracket and a fifth does not, so at most 24 steps are taken; a failed step of `2⁶⁰` is followed by 60 midpoints. So
one search makes **at most 85 exact tests**: 1 for a guess inside, at most 24 steps and at most 60 midpoints. This
holds for every guess, since nothing is assumed of it.

One call of `fastest` makes the input checks, `decide`, one test at 7000 s, one at 0, one search for the time and at
most five searches for the words of the row: **at most 87 tests of a duration (`arrive`) and at most 425 tests of a
word**. Each test is straight-line arithmetic on integers whose sizes are bounded by the proved bounds on the exponents
of the numbers (`nat::D` with at most 10⁸ binary places).

The guess of the least time, [`guess::time`](src/guess.rt), is the exact test written once more in f64: the functions
of [`specs/Model.antt`](specs/Model.antt) with the same names and arguments, each comparison of rationals as the same
comparison of rounded numbers, bisected over the words (at most 62 float tests). The exact search starts at that word
and steps away from it, so it needs about `2 + 1.33 log₂ Δ` exact tests when the guess is `Δ` words off. Nothing is
claimed of the guess: where f64 misjudges a comparison, the search takes more steps, at most the 85 above, and finds
the same word. The words of the row have the guess of the general solver (`position_jerk_general::guess::floor`).

Plan times, measured on 2026-12-25 through the compute service on an AMD EPYC 7763 (x86-64, native), the text
program on the 20,073 generated cases (seed 7), median of 9 runs, less 2.5 µs a row for reading and printing:

| Cases | Guess 0 (before) | f64 guess (after) |
|---|---:|---:|
| all 20,073 (16,503 rows, 3,134 too long, 436 invalid) | 94 µs a case | 17 µs a case |
| the 11,499 with limits of ordinary sizes (moderate, symmetric, lopsided, rest) | 111 µs | 18.5 µs |

Both programs give the same 20,073 answers byte for byte. The number of exact tests was not counted, only the time.
A second run on another backend (Modal, a sandbox with slow system calls) took 220 µs and 145 µs a case. Under x86-64
emulation on an Apple M-series laptop it is 51 µs and 11.5 µs.

## Tests

| What | How | Result on 2026-12-25 |
|---|---|---|
| Every row and refusal | [`tests/check_position_jerk_directional.py`](../../tests/check_position_jerk_directional.py) `check`: the row driven in fractions against `Safe` and against the second bound, a part of its own changes of speed; the duration against a reference of 100 digits that lists the profiles of the closed form in both directions on its own; the refusals by the spec's rules | 20,073 cases (seed 7): 16,503 rows, 436 invalid, 3,134 too long; 0 failures; the largest duration error is 0.991 of `2⁻⁵² T*` |
| Small moves under limits near 1e9, and short moves between standing accelerations | in those cases: `D = ±2⁻¹⁰ … 2⁻⁹⁰⁰` under limits up to `999999999.9999999` (1,586 cases), and 2,334 moves much shorter than `a0/J` under limits up to `9e8` | all pass |
| Symmetric limits against `position_jerk_general` | `agree`: each of the two answers is the exact one, within the float bound of the exact enclosure of `T*`, or the one that the solver's own rule allows next to a jump; a refusal only where the target takes more than 7000 s. When this run was made the rule was not there, and it compared refusals and durations only | 2,372 cases: the same refusals; 2,355 rows of each within the bound, 1,783 the same word for word; 0 failures |
| Ruckig, through its public interface with `min_velocity` and `min_acceleration` | `against`, on the cases with limits in `[1e-2, 1e3]`; it fails on a row that is missing, malformed or not finite, and when fewer than 95 % of the durations agree | 11,645 cases: 11,479 durations within `1e-9` of each other, 163 refused as longer than 7000 s, an error from Ruckig for 3; 0 failures |
| Wrong rows | `selftest`: wrong rows (standing still, the wrong direction, stopping early, each also on a move of `2⁻²⁰` under limits near `1e9`; a row that never uses the jerk on a short move between standing accelerations; a limit passed, slower than the least time, wrong refusals, the short motion further beyond its end than a rounding error, also beyond a crest) and broken result files (empty, a row missing, twice, extra, blank) are refused | passes |
| Wrong rows of Ruckig | [`tests/test_position_jerk_directional_checker.py`](../../tests/test_position_jerk_directional_checker.py): broken comparisons with Ruckig (every row an error, cut to two columns, NaN, a duration of 99 s, a row missing, …) and with the general solver (an answer next to a jump that neither rule allows, a refusal of a move of seconds) fail | passes |
| Wrong programs | [`tests/attacks/position_jerk_directional`](../../tests/attacks/position_jerk_directional/src/lib.rt), proved | builds |

The same on 2026-12-26, with crests in the rule, on the 4,076 cases that CI generates:

| What | Result on 2026-12-26 |
|---|---|
| Every row and refusal (`check`) | 3,319 rows, 3 of them next to a jump of the least time, 107 invalid, 650 too long; 0 failures; the largest duration error is 0.957 of `2⁻⁵² T*` |
| Symmetric limits against `position_jerk_general` (`agree`) | 467 cases: 450 rows compared, 346 the same word for word, 2 answers next to a jump, which both solvers give; 0 failures |
| Ruckig (`against`) | 2,321 cases: 2,293 durations within `1e-9` of each other, 27 refused as longer than 7000 s, Ruckig longer in 1 (`near_single_ramp`); 0 failures |
| The rule near a jump ([`tests/stress_directional_near.py`](../../tests/stress_directional_near.py) `rule`, `cases`, `check`) | `rule`: 150 pairs of states of each of six kinds, 0 differences. `check`: 858 targets beyond an end, 627 answered with the short motion, 316 of them beyond a crest, and 231 with the detour that the clauses ask for; 0 failures. The numbers of each kind are in the [spec](../../spec/position-jerk-directional-1dof.md#near-a-jump-of-the-least-time) |
| Wrong programs, with the two kinds of crest in the refusal proof | proved; its tests pass: the short motion 12 numbers beyond a crest is refused, and one number beyond it is what the solver gives |

The reference of the least time is not exact: it is a 100-digit computation with relative tolerances of `1e-40`. With
symmetric limits the exact enclosure of [`tests/common.py`](../../tests/common.py) is used as well.
