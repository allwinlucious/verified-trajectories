# Velocity control from any state, and position control without a jerk limit

The crate meets [the spec](../../spec/velocity-state-1dof.md) over its whole range: any finite velocities, limits in
`[1e-6, 1e9)`, end accelerations within the limit, moves of at most `7e3 s`, and everything else rejected with
`ErrorInvalidInput` or `ErrorTrajectoryDuration`.

The binary reads `id vstate v0 a0 vf af a_max j_max` and prints `id ok d1 d2 d3 k v_end a_end`, or the error name
followed by six zeros. The jerks are `k, 0, -k`. The last two fields let the checker reproduce the CLI's binary64
replay. Three more kinds of row are for [limits per direction](#limits-per-direction), [the stop](#the-protective-stop-with-limits-per-direction) and
[position control](#position-control-without-a-jerk-limit).

## What the proof covers

[`fastest`](src/check.rt) is total on any six binary64 words; it has no precondition. Its contract,
`specs.Answer`, says which answer each input gets:

* `ErrorInvalidInput` exactly when the words are not valid inputs (`specs.Inputs`).
* `ErrorTrajectoryDuration` for a valid input only when the least duration T* over all real motions is above
  7000 s.
* A profile only for a valid input, with `Safe` and `Fastest`, and then T* is at most 7000 s.

Together the last two make the refusal exact in both directions. Parsing, printing and the diagnostic replay are
outside the contract.

* `Safe` gives finite fields, nonnegative phases, a total T of at most 7000 s and zero time for equal states. It
  bounds the acceleration at the endpoints of every linear phase by `(1 + 2⁻⁵¹) a_max`, the final acceleration
  error by `2⁻⁵¹·a_max` and the final velocity error by `4·2⁻⁵²·a_max·T + 8·2⁻¹⁰⁷⁴·max(1, a_max)`. All are exact
  real quantities of the returned fields.
* `Fastest` compares the exact duration sum T with the attained real minimum T*. In [Motion.antt](lemmas/Motion.antt),
  `least` integrates affine acceleration bounds to compare a three-phase witness with every admissible competitor.
  [Bridge.antt](proofs/Bridge.antt) constructs the witness times and reflects both the witness and competitors when
  the first jerk is negative. The spec explains the correspondence with Lean's `VelocityState1D.fastest_isLeast`.

One more clause, `exact`, says which profile it is, since `Safe` and `Fastest` alone also admit wrong ones: for a small move
under a large limit, standing still for the optimal duration or moving backwards.
[`tests/attacks/velocity_state`](../../tests/attacks/velocity_state/src/lib.rt) proves that such programs meet `Answer`, and that the new
clause refuses them.

It holds for one velocity change `e`: the one asked for or, across a jump of T*, one a rounding error of
the move away, when every motion for the one asked for takes at least `(1 + 2⁻¹⁰) T` (`specs.Aside`). For this one `e` it says:

* `LeastAt`: `e` has a least time, at most 7000 s, and T is that time up to rounding.
* `ExactAt`: real phase times that reach the target exactly and sum to T*, and each returned word is
  its phase time rounded down, so the next word is already above it. `under` in
  [Bridge.antt](proofs/Bridge.antt) proves that strict part from the search's `Bracket`.
* `PinnedAt`: the direction flag, and `Picked` from `ramps`, which leaves one word for each phase.

## Limits per direction

`fastest_directional(v0, a0, vf, af, a_min, a_max, j_max)` keeps the acceleration within `a_min ≤ a ≤ a_max`, with
`a_min` negative ([the spec](../../spec/velocity-state-1dof.md#limits-per-direction)). The binary reads it as
`id vdir v0 a0 vf af a_min a_max j_max` and prints the same row as for `vstate`.

It is the same program. `sides_counted` takes the two limits as positive words, `low` for `|a_min|` and `a` for
`a_max`, and differs from the solver for one limit in four places: the first ramp upwards is solved with `a` and
the one downwards with `low` (`ideal`), the last ramp is shortened where it would end past the limit of the other
direction (`exactly`, below), the end accelerations are tested against `[-low, a]` (`inside`), and the
allowances near a jump take the larger of the two (`nearby`). `fastest` calls it with `low = a`, where every
comparison has the operands it had and no ramp is shortened, so its answers are the same words as before;
`fastest_directional` refuses an `a_min` without the sign bit and calls it with that bit taken off.

The contract is written once, for two limits (`AnswerIn`, `ExactOf`, `KeptIn` in [specs/Lib.antt](specs/Lib.antt);
`ChangesIn` in [specs/Motion.antt](specs/Motion.antt) for the motions). The names for one limit are kept, and
[proofs/Same.antt](proofs/Same.antt) proves the contract of `fastest` from the contract for two limits with both
the same. The lower bound and the attained motion are proved once, for a first ramp upwards within `[-n, a]`
([lemmas/Motion.antt](lemmas/Motion.antt)); a first ramp downwards is the mirror image within `[-a, n]`
(`reflectIn`), which is where the limits change places.

A third clause, `limits`, says that the acceleration after the first ramp is not past the limit of its direction,
with no allowance. `Safe` cannot say it: its allowances are relative to the larger limit, because one ramp can
cross the whole range.

**The last ramp is shortened where it would end past the other limit.** The two ramps are rounded down separately,
each by up to `2⁻⁵²` of its own change of acceleration, so with both as the exact times rounded down the final
acceleration can lie below a target `af = a_min` (or above `af = a_max`) by `2⁻⁵¹` of the larger limit. With
`a_min = -1e-6` and `a_max` near `1e9` that was 22 % of `a_min` (found by a review). Each limit now keeps `2⁻⁵¹` of
itself:

* `ideal` is the solve as it was: three words, the third one `q`.
* `fall` is how far the last ramp may lower the acceleration, seen in the direction of the first ramp: from the peak
  that the returned first word gives, to the other limit and `2⁻⁵¹` of that limit further. It is an exact number.
* `exactly` keeps `q` if `j · q ≤ fall`. Otherwise `longest` halves the words below `q` for the greatest one with
  `j · word ≤ fall`: at most 63 probes, counted in `tried`.

The contract names the result word for word. `ShortIn` (in the clause `exact`): there is a word `q` with which the
row is the exact motion rounded down (`ExactIn`, `PinnedIn`, as before), and the third word is `q` if that keeps
`fall`, else the greatest word below `q` that does (`Shortened`). The clause `limits` (`KeptIn`) now has the end of
the last ramp too, and `LeastIn` gives the duration `2⁻⁵¹` in place of `2⁻⁵²`, only where the limit at the end of
the last ramp is the smaller one. `Safe` holds with the constants it had.

It is proved, not assumed, that a ramp is shortened only where the limit at its end is the smaller one (`Shortens`,
from [Bridge.antt](proofs/Bridge.antt): the rounding of the first ramp is at most `2⁻⁵²` of the two limits together).
So with one limit `Shortened` leaves `q` ([Same.antt](proofs/Same.antt), `whole`), the contract of `fastest` follows
as before, and the clause `plain` gives it the probe count it had, 837; `plain_work` and `plain_single` do that for the steps, which `motion`'s stop relies on.

[`sides.rt`](../../tests/attacks/velocity_state/src/sides.rt) has a program with `a_max` in both directions, one
with the smaller limit in both, one that never shortens the last ramp and one that shortens it by a word too much,
and [`Sides.antt`](../../tests/attacks/velocity_state/proofs/Sides.antt) proves that the
contract refuses their answers. Each of these changes to `src/check.rt` makes the build fail: `a` for `low` in the
ramp downwards; `low` for `a` in the ramp upwards; testing `a0` against `[-a, a]`; testing the range of `a` twice
and that of `low` never.

[`tests/check_velocity_directional.py`](../../tests/check_velocity_directional.py) checks the rows in fractions: the
limit of each direction with its own allowance, every word against the exact comparisons of the contract (the third
one as the exact time rounded down, found by halving the words, or as its shortening), the duration against the closed
form, and that a brute-force search over shorter durations finds no motion, decided from the possible changes of
velocity in a given time alone. Its command `check` fails unless rows of every kind were checked, those next to a jump
of the least time and those with a shortened last ramp too; its cases have limits up to 15 orders apart with the target
at the smaller one. Two comparisons are about one limit. `unchanged`: the answers to 532 rows for one limit, made
from literals alone, have the sha256 recorded from the program of commit dc4c45de, which had one limit. `same`: with
`a_min = -a_max` the rows of `vdir` are the same text as this program's rows of `vstate`; both go through the same
solver, so this tests the entry and not the solver. The program before the change was also run once on all 20,310
cases of `tests/cases.py` and on 9,112 cases with `a_min = -a_max`, with the same bytes; that run is not repeated in
CI. The durations are compared with Ruckig's, which takes a minimum acceleration: a difference beyond 1e-9 either
way fails, except the direct ramp next to a jump where Ruckig's detour is the least time for the target as written.

## The protective stop with limits per direction

`stop_directional(v0, a0, v_min, v_max, a_min, a_max, j_max)` is the fastest stop within `v_min ≤ v ≤ v_max` and
`a_min ≤ a ≤ a_max` ([the spec](../../spec/velocity-state-1dof.md#the-protective-stop-under-limits-per-direction), with
the reason for this choice). The binary reads it as `id sdir v0 a0 v_min v_max a_min a_max j_max`. It is
`sides_counted` with the target `(0, 0)` behind a test of the start. [`brake`](../brake) is unchanged and stays the
stop for one limit in both directions.

The test (`settles`) is one exact comparison for each side: the velocity that is left once the acceleration is gone at
full jerk, times `2 j_max`, against the limits. The clauses:

* `optimal` and `exact`: the solver's, for the change `−v0` itself. The rule near a jump of the least time never applies,
  because a jump needs two end accelerations of one sign (`own` in [Stop.antt](proofs/Stop.antt)).
* `limits`: the acceleration, as for `fastest_directional`.
* `speed`: at every real time of each phase the velocity is in `[v_min, v_max]`, with no allowance (`Along`).
* `refused`: `InvalidInput` for finite numbers and limits in their ranges means that no real motion from the start to rest
  keeps the limits (`NoStop`). So a program that refuses too much does not meet the contract.

[Stop.antt](proofs/Stop.antt) proves `speed` over the reals for a first ramp upwards, and the other direction as its
mirror image. Only one case needs numbers: where the rounding of the first ramp is at least half the exact peak, that
peak is below some `2⁻⁵¹ |a0|`, the word of the hold is 0, and what is left of the velocity is far below the least size
of a limit (`third-tiny`).

[`stops.rt`](../../tests/attacks/velocity_state/src/stops.rt) has four wrong programs, which
[`Stops.antt`](../../tests/attacks/velocity_state/proofs/Stops.antt) proves to be refused: the solver without the test
of the start, `v_max` for both directions, a program that refuses every start with an acceleration, and one that stops
with the smaller acceleration limit.

[`tests/check_velocity_directional.py`](../../tests/check_velocity_directional.py) (`stops`, `checkstops`) checks the
rows in fractions: everything it checks for a change of velocity, the extremes of the velocity in every phase, and that
exactly the right starts are refused. `samestops` compares equal limits with `brake`: the same starts refused, and the
same least time within the proved roundings of both.

Not done: the library, its C and Python interfaces and the control loops do not offer this stop yet.

## Position control without a jerk limit

A move with limits on the speed and the acceleration is the same problem one derivative lower ([spec](../../spec/position-state-1dof.md#who-answers-it)):
the displacement is the change, the speeds at the ends are `a0` and `af`, `v_max` is the limit `a` and `a_max` the rate `j`. Until 2026-12-26 a second
crate, `position_state`, held a copy of this code and proof for it.

`between(d, from, to, a0, af, a, j)` answers for an exact change `d`, which no binary64 number need hold: `plan` gives it `pf − p0` without rounding.
Its inputs are already checked (`Bounds`). `between_counted` has the two counters too: at most 837 words and 4,241,172 steps, for a `d` of at most 18
limbs. Both are `between_sides`, the solver for two limits, with the limit `a` for both directions, and [Same.antt](proofs/Same.antt) proves their contract
from the one for two limits (`between_same`, `words_same`). The contract is `Between`, which is `Safe` and `Fastest` for the exact change, and `WordsAt`, the clause
`exact` for it. [`only.rt`](../../tests/attacks/velocity_state/src/only.rt) proves that one result alone meets it for each displacement that an answer may stand for.

The binary reads `id pstate D v0 vf v_max a_max` and prints `id ok d1 d2 d3 k p_end v_end`: `fastest` for a change from 0 to `D`, replayed from `(p, v) = (0, v0)`.

There is no function for a given duration: the last acceleration of a row is fixed to `−k`, which not every feasible duration fits (the spec has the details);
[`fixed_duration_state`](../fixed_duration_state/NOTES.md) answers that.

Compared with the crate before, the rows `pstate` are the same text on 118,208 cases (20,352 generated, 60,000 over the whole range, 37,856 at its edges),
and so are 115,670 rows `vstate`. 480,000 calls of `motion_plan` on this route, half of them next to a jump of the least time and a quarter between ends far from 0,
gave the same words, although the guess is now made from the two ends instead of their rounded difference. A call next to a jump takes as long as before; another
one takes 0.3 to 0.4 µs more (2.2 to 2.5 µs, and 2.5 to 2.9 µs for everyday limits, measured from Python on a busy machine): it counts its steps and
compares the last ramp with the limit there.

`tests/range_test.py position_state` checks the rows in fractions: 47,891 cases at the edges of the range and across it, 22,932 of them refused for their
duration and 35 as invalid, no failures. The largest shares of the bounds used were 0.80 of the velocity allowance over the limit, 0.96 of the final
velocity error and 0.65 of the position error. The worst duration error was `0.985·2⁻⁵²·T*`. Each of these changes makes the build fail: the two speeds
exchanged, in `between_counted` or in `plan`; the rate given as the limit downwards; one end given for both; the answer for another displacement; a refusal where
there is an answer.

## Arithmetic

The exact arithmetic and the search are in [`ramps`](../ramps/NOTES.md), which this crate shares with
`position_jerk_state`, `position_jerk_general` and others. Inputs are dyadic rationals over 64-bit limbs. The exact comparison of q with the larger endpoint
squared preserves the direct-ramp branch even when cancellation leaves only a subnormal residual.

`solve_counted` in [motion.rt](../ramps/src/motion.rt) first decides exactly whether T* is above 7000 s. With `b`, `c` the end
accelerations (negated when the first jerk is negative), `q` the squared peak and `s = 7000 j`:

| Shape | Longer than 7000 s when |
|---|---|
| direct ramp, `q ≤ max(b, c)²` | `2 max(b, c) − b − c > s` |
| two ramps, `q ≤ a²` | `w = s + b + c` is negative, or `w² < 4q` |
| ramp, hold, ramp | `a² − a (b + c) + q > s a` |

It then searches nonnegative binary64 words from zero to the encoding of 2⁴⁴ for each phase time. Each probe is one
exact comparison: for triangular ramps it compares the squared acceleration with q after checking its sign, and for
the direct ramp, saturated ramps and hold it is linear. A floating-point [guess](../ramps/src/guess.rt), about which
nothing is claimed, chooses where to probe, so a phase usually takes two comparisons. The solver has no tolerance
test.

`fastest_counted` is `fastest` with two counters: the words that its searches tried, at most 837, and the steps of all its exact numbers, those of the checks of the limits included, **at most 4,241,982**
([what a step is](../../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). That is three solves and the checks next to a jump of the least time.
With a target acceleration of 0, as in every stop, there is no such jump: one solve, at most 279 words and **1,395,792** steps (`single`).
An answer has tried two words or more, and each word costs a step or more. The proofs are in [Steps.antt](proofs/Steps.antt).
`fastest_directional_counted` has the same counters and the same clauses with higher limits, because a last ramp may have to be shortened: at most 1,026 words and **4,527,183** steps, and with a target
acceleration of 0 at most 342 words and 1,490,859 steps. Both programs are `sides_counted`, whose clauses `plain`, `plain_work` and `plain_single` give the lower limits where the two acceleration limits are the same.

## Errors

Each phase duration is the largest word not above its ideal time, so the returned total never exceeds T* (and so
never exceeds 7000 s). `spacing` bounds the gap to the next word by `2⁻⁵²` times the word, or by the subnormal
spacing `2⁻¹⁰⁷⁴`; one of the two, not their sum.

* **Duration.** `|T − T*| ≤ 2⁻⁵² T* + 3 · 2⁻¹⁰⁷⁴`.
* **Acceleration.** `j` times a ramp's rounding is at most `2⁻⁵¹ a` (`miss`): `j t ≤ 2a`, and in the subnormal case
  `j · 2⁻¹⁰⁷⁴` is far below `2⁻⁵¹ · 10⁻⁶`. The peak is not exceeded before the last ramp, and the end can pass the
  limit by at most one ramp's rounding.
* **Velocity.** `defect` writes the error as the three roundings times accelerations that are at most `a`, plus
  `j` times the first rounding times the later phases. The proof's sum is at most `3·2⁻⁵²·a·T + 3·2⁻¹⁰⁷⁴·a`, inside
  the spec's bound.

## Running time

With the present numbers of [`ramps`](../ramps/NOTES.md#arithmetic), on a native x86-64 machine (Xeon Gold 5218, 2.3 GHz), a call takes 6.3 µs on
average on 300 generated cases (10.3 µs with the former ones) and 5.1 µs on 300 cases of the whole range (15.9 µs). The output
is byte-identical on 63,670 cases. The rest of this section was measured before that.

End to end, including reading and writing text, on the 20,310 generated cases:

| Where measured | Before | Now | Ruckig harness |
|---|---:|---:|---:|
| x86-64 cloud machine (Modal, gVisor, CPU not reported) | 228 µs | 7.6 µs | 8.0 µs |
| AMD Ryzen 7 9850X3D, native ([benchmark](../../docs/benchmark.md)), startup included | 112 µs | 2.9 µs | 3.0 µs |
| Apple Silicon Mac, x86-64 emulated in Docker | 163 µs | 3.2 µs | not measured |

Medians of 9 runs on the cloud machine and 7 on the Mac, less the run on empty input, and of 5 on the Ryzen. The output is byte-identical
to the previous binary's, here and on 311,194 edge and extreme inputs, where the average call takes 4.7 µs
under emulation. The slowest inputs found take about 70 µs (previous binary: 1.3 ms): changes of `5e-324`
beside end values near `1e-140`, whose guess underflows. Nothing here bounds the time of a call.

A call runs about 14,000 instructions (the previous binary about 1.7 million). Roughly two fifths are limb
arithmetic, a third allocating and freeing its vectors and a tenth reading and writing text, so going much lower
would take fixed-size numbers or a proved floating-point filter in place of exact probes.

## Verification

`bazel build //velocity_state/...`, which also proves `ramps`, passes on x86-64 Linux (under emulation on an arm64 Mac, in Docker)
with the pinned Rattle commit, compiler and Bazel of `.github/workflows/rattle.yml`, run directly rather than on a CI runner.
The query for unproved modules, axioms and proof-skipping targets is empty. Each of these changes makes the build
fail: a cap of 7001 s in the code; checking `a0` twice and `af` never; `2⁻⁵²` for `2⁻⁵¹` in the final acceleration
allowance; `2⁻⁵²` for `4·2⁻⁵²` in the velocity allowance; `2⁻⁵³` for `2⁻⁵²` in the duration bound.

```sh
# rattle service, with the Rattle sources at build/rattle-src
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //velocity_state/...)
python3 tests/range_test.py velocity_state rattle/bazel-bin/velocity_state/velocity_state_cli
python3 tests/range_test.py position_state rattle/bazel-bin/velocity_state/velocity_state_cli  # its rows `pstate`
python3 tests/range_test.py edges velocity_state rattle/bazel-bin/velocity_state/velocity_state_cli
# py service
python tests/cases.py velocity_state > build/cases_vstate.txt
# rattle service
rattle/bazel-bin/velocity_state/velocity_state_cli < build/cases_vstate.txt > build/results_vstate.txt
# py service
python tests/check.py velocity_state build/cases_vstate.txt build/results_vstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose run --rm -T ruckig < build/cases_vstate.txt > build/ruckig_vstate.txt
# py service
python tests/check.py velocity_state build/cases_vstate.txt build/ruckig_vstate.txt --oracle --strict
# rattle service
python3 tests/range_test.py compare velocity_state build/cases_vstate.txt build/results_vstate.txt build/ruckig_vstate.txt
```

Results on the built binary, using exact fractions:

- `range_test.py velocity_state`: 70,398 cases at the edges of the range and across it, 37,059 of them refused for their
  duration and 38 as invalid, no failures. The largest shares of the bounds used were 0.73 of the acceleration
  allowance, 0.97 of the final acceleration error and 0.60 of the velocity error. The worst duration error was
  `1.00·2⁻⁵²·T*`, among durations above 1e-290 s.
- `tests/check.py`: all 20,310 profiles of the corpus pass, and they are byte-identical to the previous binary's.
  The 18 edge cases of `tests/range_test.py` (`edges velocity_state`) pass.
- Changing the duration allowance to `2⁻⁵³` is false, not only unproved: case `vs10004_rand` has a saturated,
  rational optimum and an exact relative error of about `1.5461 · 2⁻⁵³`.

The comparison with Ruckig over the current range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md). The figures below are
from the earlier corpus and its narrower range. On it, T* evaluated at 100 decimal digits after an exact branch decision, divided by the binary64 spacing
at T*, the largest errors were 1.54 ulp for this binary (`vs10004_rand`) and 8.1 × 10¹⁵ ulp for Ruckig
(`vs00162_zero_collapse`, returning zero for approximately `10⁻¹⁶ s`).

## Near a jump of `T*`

Where the two accelerations have the same sign, `T*` jumps just past the direct ramp. The spec's "Near a jump of `T*`" allows the answer
for a velocity change `e` a rounding error away there, on the near side of the jump. `exactly` is the solver without that rule and keeps
its contract. `ramps::guess::aside` estimates in floating point whether the velocity change lies just past the jump, and nothing is
claimed about it: a wrong estimate only keeps the exact answer. `nearby` then solves for `e`, the velocity change of the direct ramp rounded to the
next word away from 0 (`ramps::jump::ramp_word_counted`, unproved; the tests below check it), and takes that answer only if these exact tests pass:

* `ramps::jump::closes_counted`: the direct ramp lies between the asked velocity change and `e` (`Jump`, compared as `2 j d` against
  `(b + c)|c - b|`), the two are at most `2⁻⁴⁹` of the two ends and `2⁻¹⁰` of the asked velocity change apart (`Rounding`), and the phases and `e` lie within
  the end tolerance of it.
* The ramp also lies between `e` and the next word on the side of the asked velocity change, so `e` is the ramp's own velocity change, rounded.
* `ramps::jump::saves_counted`, twice: the phases are shorter than the exact answer (or 7000 s) by more than 2⁻⁹ of their time, and shorter than the answer for
  that next word. So the least time jumps there by that much.

The proof is in `proofs/Near.antt`. The rule is of 2026-12-24 and the third one: the spec tells what the two before it let through. The wrong programs are in
[`elsewhere.rt`](../../tests/attacks/velocity_state/src/elsewhere.rt) and [`two_ends.rt`](../../tests/attacks/velocity_state/src/two_ends.rt).
For a position, `e` is the displacement of the direct ramp, and the rule is the same.
