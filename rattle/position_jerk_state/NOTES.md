# Position control between moving states

The binary implements [the one-axis spec](../../spec/position-jerk-state-1dof.md).
It reads `id pjstate D v0 vf v_max a_max j_max` and prints
`id ok r1 h1 c r2 h2 k p_end v_end a_end`. The jerks are
`k, 0, -k, 0, -k, 0, k`. The last three fields let the checker reproduce the
CLI's binary64 replay. The position guarantee applies to exact integration
of the returned phases. The diagnostic `p_end` uses binary64 trapezoidal sums.

On long reversals, the scaled position allowance can permit travel in the
opposite direction. For `pjstate 1 -1000000 -1000000 1000000 1e-6 1e-6` the
CLI prints `p_end = 1`, while exact integration gives about −180.00755269654547.
The allowance is about 4,000,000 for this input.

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

[nat.rt](src/nat.rt) decodes each input as a dyadic rational, as in
`velocity_state`. [motion.rt](src/motion.rt) compares the input displacement with
the direct ramp's exactly, including its square roots, then bisects over the
binary64 words for every duration: the rise and hold of each ramp, and the
cruise. The hold uses the rounded rise, so a zero hold in the real optimum
can become positive. Each probe is decided exactly, so the solver has no tolerance test.
The peak velocity is never rounded to a float first; the spec says why.

The price is speed. The 20,046 case run took 209 s including container startup,
about 10 ms a case.

## Verification

Run the following from the project root in the indicated Docker services.
The Rattle service needs the Rattle sources at `build/rattle-src`.

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_jerk_state/...)
python3 tests/position_jerk_state_optimality.py rattle/bazel-bin/position_jerk_state/position_jerk_state
# py
python tests/pjstate.py cases > build/cases_pjstate.txt
# rattle
rattle/bazel-bin/position_jerk_state/position_jerk_state < build/cases_pjstate.txt > build/results_pjstate.txt
# py
python tests/check_profiles.py position_jerk_state build/cases_pjstate.txt build/results_pjstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases_pjstate.txt > build/ruckig_pjstate.txt
# py
python tests/pjstate.py check build/cases_pjstate.txt build/ruckig_pjstate.txt --strict
python tests/position_jerk_state_optimality.py build/cases_pjstate.txt build/results_pjstate.txt build/ruckig_pjstate.txt
```

The bound is `|T − T*| ≤ 2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴`, stated in
[specs/Motion.antt](specs/Motion.antt). Changing 2⁻⁵² to 2⁻⁵³, or 4 to 3,
makes the theorem fail in `Bridge.antt`'s `finish`, at `accurate`. Neither
statement is merely unproved: `D = 3 + 2⁻⁵¹, v0 = vf = v_max = 3,
a_max = j_max = 1` exceeds the first, and `D = 2⁻¹⁰⁷⁴, v0 = vf = 0.2501,
v_max = a_max = j_max = 1` the second. The edge script checks both. The crate
has no axioms or exempt modules.

All 20,046 P6c profiles passed the strict rational checks, as did 424 edge
cases. The checker compares rational time probes with T* exactly by evaluating
the displacement envelope at each probe. For the ulp report,
`position_jerk_state_optimality.py` evaluates T* at 80 decimal digits
after an exact branch decision and divides the absolute error by the binary64
spacing at T*. The largest error of this binary was 1.725251 ulp
(`pj18363_random`). Ruckig's largest, outside the four known differences in the
spec, was 50.720733 ulp (`pj17296_random`). Among the four is a zero T* where
Ruckig returns a loop, which makes its error in ulps about 10³²⁴.
