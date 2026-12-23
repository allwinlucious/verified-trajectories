# Position control between moving states

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `|D| ≤ 2000`, `|v0|, |vf| ≤ v_max`, `|a| ≤ (1 + 1e-12) a_max`,
> `|v| ≤ (1 + 1e-12) v_max`, `T ≤ 1e13`, final velocity error `≤ 2e-9`, final position error
> `≤ 1e-9 + 1e-14·v_max·T`, and duration bound `2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴`. The linked spec now states the target
> range and relative/ulp bounds; this binary does not yet implement them.

The binary implements the earlier range and bounds of [the one-axis spec](../../spec/position-jerk-state-1dof.md) (see the note above).
It reads `id pjstate D v0 vf v_max a_max j_max` and prints
`id ok r1 h1 c r2 h2 k p_end v_end a_end`. The jerks are
`k, 0, -k, 0, -k, 0, k`. The last three fields let the checker reproduce the
CLI's binary64 replay. The diagnostic `p_end` uses binary64 trapezoidal sums.
Exact integration of the returned phases gives `|v(T) − vf| ≤ 2e-9` and
`|p(T) − D| ≤ 1e-9 + 1e-14 · v_max · T`.

For `pjstate 0.5 0 0.015625 1 1e6 0.0000152587890625`, the solver takes
64 seconds and reaches both targets exactly. A 64-second wait at rest
would fail both bounds despite having the optimal duration.

**Open limitation.** On long reversals, the position allowance can permit
travel in the opposite direction. For `pjstate 1 -1000000 -1000000 1000000 1e-6 1e-6` the
CLI prints `p_end = 1`, while exact integration gives about −180.00755269654547.
The allowance is about 40,000 for this input.

## What the proof covers

[`fastest`](src/check.rt) is total. It takes six binary64 words and returns
five duration words and a bit selecting the sign of the jerk limit.
Following [velocity_state](../velocity_state/src/check.rt), `Inputs` is the
antecedent of `ensures`. Totality holds for all words. Callers need an
`Inputs` proof to use `Safe` and `Fastest`, with no proof obligation at the
call site. Parsing, printing and the diagnostic replay are outside this contract.

* `Safe` gives finite fields, nonnegative phases, the time cap, zero time for
  identical states, the acceleration limit, the velocity limit at the peak and
  at the end, and both final state errors. Its [`safe_motion` corollary](proofs/Bridge.antt)
  applies the seven-phase proof to the returned durations and computed endpoints.
  This establishes the tolerated limits throughout and zero final acceleration.
* `Fastest` compares the exact duration sum T with the attained real
  minimum T*. [Envelope.antt](proofs/Envelope.antt) integrates the bounds on
  an arbitrary competitor, [Optimum.antt](proofs/Optimum.antt) attains the
  bound with a seven-phase motion and shows that nothing is faster, and
  [Bridge.antt](proofs/Bridge.antt) places the solver's words next to it,
  including the mirrored orientation. The spec explains the correspondence
  with Lean's `PositionJerkState1D.fastest_isLeast`.

## Arithmetic and search

[nat.rt](src/nat.rt) decodes each input as a dyadic rational over 64-bit limbs. A sum aligns both numerators to the
larger denominator exponent `r`, and the operations create no leading zero limbs. The `size` clauses still state the
sum of the operands' sizes; the type invariant `r ≤ e` ties the stored exponent to that bound, which is what rules out
overflow.

[motion.rt](src/motion.rt) compares the input displacement with the direct ramp's exactly, including its square roots,
then searches the binary64 words for every duration: the rise and hold of each ramp, and the cruise. The hold uses the
rounded rise, so a zero hold in the real optimum can become positive. Each probe is decided exactly, so the solver has
no tolerance test. The peak velocity is never rounded to a float first; the spec says why.

[guess.rt](src/guess.rt) estimates the words in floating point, and `pick` probes the estimate first, then takes
growing steps away from it, then bisects. The searches' contracts hold for any probe strictly inside the bracket, so
nothing is claimed about the estimates, and a wrong one costs only time. The estimates work in gap coordinates and
double-double next to the direct-ramp jump, and on a scaled copy of the problem for motions that would underflow.

On a native x86-64 cloud machine the 20,046 generated cases take about 90 µs each on average (9.6 ms before this
search and arithmetic), and the slowest of 2,024 edge and extreme inputs takes a few ms. These are measurements, not
proved bounds.

![Time per case by input class, before and after](../../docs/media/pjstate-speed-light.png)

## Verification

Run the following from the project root in the indicated Docker services.
The Rattle service needs the Rattle sources at `build/rattle-src`.

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_jerk_state/...)
python3 tests/range_test.py edges position_jerk_state rattle/bazel-bin/position_jerk_state/position_jerk_state
# py
python tests/cases.py position_jerk_state > build/cases_pjstate.txt
# rattle
rattle/bazel-bin/position_jerk_state/position_jerk_state < build/cases_pjstate.txt > build/results_pjstate.txt
# py
python tests/check.py position_jerk_state build/cases_pjstate.txt build/results_pjstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases_pjstate.txt > build/ruckig_pjstate.txt
# py
python tests/check.py position_jerk_state build/cases_pjstate.txt build/ruckig_pjstate.txt --oracle --strict
python tests/range_test.py compare position_jerk_state build/cases_pjstate.txt build/results_pjstate.txt build/ruckig_pjstate.txt
```

The bound is `|T − T*| ≤ 2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴`, stated in
[specs/Motion.antt](specs/Motion.antt). Changing 2⁻⁵² to 2⁻⁵³, or 4 to 3,
makes the theorem fail in `Bridge.antt`'s `finish`, at `accurate`. Neither
statement is merely unproved: `D = 3 + 2⁻⁵¹, v0 = vf = v_max = 3,
a_max = j_max = 1` exceeds the first, and `D = 2⁻¹⁰⁷⁴, v0 = vf = 0.2501,
v_max = a_max = j_max = 1` the second. The edge script checks both. The crate
has no axioms or exempt modules.

All 20,046 profiles for jerk-limited moving states passed the strict rational checks, as did 424 edge
cases. The checker compares rational time probes with T* exactly by evaluating
the displacement envelope at each probe. For the ulp report,
`range_test.py compare position_jerk_state` evaluates T* with 80-digit Decimal arithmetic
after an exact branch decision. For both binaries the report uses the spacing
at T* rounded to binary64. Just below a power of two, rounding up
can double the spacing. The largest error of this binary was 1.725251 ulp
(`pj18363_random`). Ruckig's largest, outside the four known differences in the
spec, was 50.720733 ulp (`pj17296_random`). Among the four is a zero T* where
Ruckig returns a loop, which makes its error in ulps about 10³²⁴.
