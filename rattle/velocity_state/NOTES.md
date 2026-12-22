# Velocity control from any state

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `|v0|, |vf| ≤ 2000`, `|a0|, |af| ≤ a_max`, `|a| ≤ (1 + 1e-12) a_max`, final acceleration error
> `< 1e-8`, final velocity error `< max(1e-8, 3e-15 a_max²/j_max)`, `T ≤ 1e13`, and duration bound
> `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴`. The linked spec now states the target range and relative/ulp bounds; this binary
> does not yet implement them.

The binary implements the earlier range and bounds of [the one-axis spec](../../spec/velocity-state-1dof.md) (see the note above).
It reads `id vstate v0 a0 vf af a_max j_max` and prints
`id ok d1 d2 d3 k v_end a_end`. The jerks are `k, 0, -k`.
The last two fields let the checker reproduce the CLI's binary64 replay.

## What the proof covers

[`fastest`](src/check.rt) is total. It takes six binary64 words and returns
three duration words and a bit selecting the sign of the jerk limit.
For every `Inputs` tuple it proves both `Safe` and `Fastest`. Parsing,
printing and the diagnostic replay are outside this contract.

* `Safe` gives finite fields, nonnegative phases, the time cap and zero time
  for equal states. It bounds acceleration at the endpoints of every linear
  phase and both final state errors. The proof uses the exact trapezoidal
  areas of the rounded phases. Multiplying the velocity change by jerk
  turns each ramp contribution into a difference of squares. This gives
  the scaled velocity allowance on large reversals described in the spec.
* `Fastest` compares the exact duration sum T with the attained real
  minimum T*. In [Motion.antt](proofs/Motion.antt), `least` integrates
  affine acceleration bounds to compare a three-phase witness with
  every admissible competitor. [Bridge.antt](proofs/Bridge.antt) constructs
  the witness times and reflects both the witness and competitors when
  the first jerk is negative. The spec explains the correspondence with
  Lean's `VelocityState1D.fastest_isLeast`.

## Arithmetic

[nat.rt](src/nat.rt) decodes each input as a dyadic rational
`(positive − negative)/2^e` with two big-endian vectors of 32-bit words.
The proofs track the exponent to exclude overflow and use decreasing
lengths for recursive operations. The exact comparison of q with the
larger endpoint squared preserves the direct-ramp branch even when
cancellation leaves only a subnormal residual.

[motion.rt](src/motion.rt) searches nonnegative binary64 words from zero
to the encoding of 2⁴⁴. Each comparison places the phase time on one side
of a probe. For triangular ramps it compares the squared acceleration with
q after checking its sign. For the direct ramp, saturated ramps and hold
it uses linear comparisons. Each recursive call shrinks the interval.
The algorithm pays for up to 63 exact comparisons per phase.

The proof brackets the ideal duration between the returned word and its
successor. `spacing` bounds their difference, including at a change of
exponent and in the subnormal range. For each phase the returned duration
t is at most the ideal duration and short by at most
`2⁻⁵² t + 2⁻¹⁰⁷⁴`. Adding the three inequalities gives the specified bound
`|T − T*| ≤ 2⁻⁵² T* + 3 · 2⁻¹⁰⁷⁴`. The solver has no tolerance test.

## Verification

Run the following from the project root in the indicated Docker services.
The Rattle service needs the Rattle sources at `build/rattle-src`.

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //velocity_state/...)
python3 tests/velocity_state_optimality.py rattle/bazel-bin/velocity_state/velocity_state
# py
python tests/vstate.py cases > build/cases_vstate.txt
# rattle
rattle/bazel-bin/velocity_state/velocity_state < build/cases_vstate.txt > build/results_vstate.txt
# py
python tests/check_profiles.py velocity_state build/cases_vstate.txt build/results_vstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases_vstate.txt > build/ruckig_vstate.txt
# py
python tests/vstate.py check build/cases_vstate.txt build/ruckig_vstate.txt --strict
python tests/velocity_state_optimality.py build/cases_vstate.txt build/results_vstate.txt build/ruckig_vstate.txt
```

Changing the relative allowance in `specs/Motion.antt` from 2⁻⁵²
to 2⁻⁵³ with the absolute term unchanged makes the theorem fail at
`Bridge.accurate`. Case `vs10004_rand` gives a concrete counterexample.
Its saturated optimum is rational, and its exact relative error is about
1.5461 · 2⁻⁵³. Lowering the absolute term from 3 · 2⁻¹⁰⁷⁴ to 2 · 2⁻¹⁰⁷⁴
also makes the theorem fail at `Bridge.accurate`. Restoring the specified
allowance gives a passing build with no axioms or exempt modules.

All 20,310 profiles for velocity from any state passed the strict rational checks, as did the 18
additional edge cases. For the comparison, `velocity_state_optimality.py`
evaluates T* at 100 decimal digits after an exact branch decision. It divides
the absolute error by the binary64 spacing at T*, including discontinuities
and collapsed durations. The largest errors were 1.5377461 ulp for this
binary (`vs10004_rand`) and 8.1129638 × 10¹⁵ ulp for Ruckig
(`vs00162_zero_collapse`, returning zero for approximately 10⁻¹⁶ s).
The scaled error reported separately by `vstate.py` uses a different
denominator that includes the endpoint accelerations.
