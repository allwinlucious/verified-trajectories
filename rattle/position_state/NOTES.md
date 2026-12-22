# Position control from any state

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `|D| ≤ 10000`, `|v0|, |vf| ≤ v_max`, `|velocity| ≤ (1 + 1e-12) v_max`, final velocity error
> `< 1e-8`, final position error `< max(1e-8, 3e-15 v_max²/a_max)`, `T ≤ 1e13`, and duration bound
> `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴`. The linked spec now states the target range and relative/ulp bounds; this binary
> does not yet implement them.

The binary implements the earlier range and bounds of [the one-axis spec](../../spec/position-state-1dof.md) (see the note above).
It reads `id pstate D v0 vf v_max a_max` and prints
`id ok d1 d2 d3 k p_end v_end`. The accelerations are `k, 0, -k`.
The last two fields let the checker reproduce the CLI's binary64 replay
from `(p, v) = (0, v0)`. There is no `with_duration` solver; the spec
explains why a prescribed feasible duration does not fit this profile
format (its last acceleration is fixed to `−k`).

The proof is `velocity_state`'s, carried over by the substitution
`(v, a, jerk) → (p, v, accel)`: position, velocity and acceleration here
play the roles velocity, acceleration and jerk played there, one
derivative lower, with the displacement given directly instead of as a
velocity change.

## What the proof covers

[`fastest`](src/check.rt) is total. It takes five binary64 words (signed
displacement, both endpoint velocities, velocity limit, acceleration limit)
and returns three duration words and a bit selecting the sign of the
acceleration limit. For every `Inputs` tuple it proves both `Safe` and
`Fastest`. Parsing, printing and the diagnostic replay are outside this
contract.

* `Safe` gives finite fields, nonnegative phases, the time cap and zero time
  for an already-reached target state (`D = 0`, `v0 = vf`). It bounds
  velocity at the endpoints of every linear phase and both final state
  errors. The proof uses the exact trapezoidal areas of the rounded phases.
  Multiplying the displacement error by the acceleration limit turns each
  ramp contribution into a difference of squares of velocities. This gives
  the scaled displacement allowance on large reversals described in the
  spec.
* `Fastest` compares the exact duration sum T with the attained real
  minimum T*. In [Motion.antt](proofs/Motion.antt), `least` integrates
  affine velocity bounds to compare a three-phase witness with every
  admissible competitor. [Bridge.antt](proofs/Bridge.antt) constructs the
  witness times and reflects both the witness and competitors when the
  first acceleration is negative. The spec explains the correspondence
  with Lean's `PositionState1D.fastest_isLeast`.

## Arithmetic

[nat.rt](src/nat.rt) decodes each input as a dyadic rational
`(positive − negative)/2^e` with two big-endian vectors of 32-bit words.
The proofs track the exponent to exclude overflow and use decreasing
lengths for recursive operations. The exact comparison of q with the
larger endpoint velocity squared preserves the single-ramp branch even
when cancellation leaves only a subnormal residual displacement.

[motion.rt](src/motion.rt) searches nonnegative binary64 words from zero
to the encoding of 2⁴⁴. Each comparison places the phase time on one side
of a probe. For triangular ramps it compares the squared peak velocity
with q after checking its sign. For the direct ramp, saturated ramps and
hold it uses linear comparisons. Each recursive call shrinks the interval.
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
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_state/...)
python3 tests/position_state_optimality.py rattle/bazel-bin/position_state/position_state
# py
python tests/pstate.py cases > build/cases_pstate.txt
# rattle
rattle/bazel-bin/position_state/position_state < build/cases_pstate.txt > build/results_pstate.txt
# py
python tests/check_profiles.py position_state build/cases_pstate.txt build/results_pstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases_pstate.txt > build/ruckig_pstate.txt
# py
python tests/pstate.py check build/cases_pstate.txt build/ruckig_pstate.txt --strict
python tests/position_state_optimality.py build/cases_pstate.txt build/results_pstate.txt build/ruckig_pstate.txt
```

Changing the relative allowance in `specs/Motion.antt` from 2⁻⁵²
to 2⁻⁵³ with the absolute term unchanged makes the theorem fail at
`Bridge.accurate`. Lowering the absolute term from 3 · 2⁻¹⁰⁷⁴ to
2 · 2⁻¹⁰⁷⁴ also makes the theorem fail at `Bridge.accurate`. Restoring
the specified allowance gives a passing build with no axioms or exempt
modules.

All 20,352 profiles for position from any state passed the strict rational checks, as did the 24
additional edge cases. For the comparison, `position_state_optimality.py`
evaluates T* at 80 decimal digits after an exact branch decision. It
divides the absolute error by the binary64 spacing at T*, including
discontinuities and collapsed durations. The largest error was
1.5621513 ulp for this binary (`p10971`). Ruckig's worst over the same
cases, excluding the known `D ≈ D_ramp` differences documented in the
spec and counted by `pstate.py`, is 133 ulp (`p06816`, as reported by
`tests/pstate.py check`); including those known differences its largest
raw error is on a case where it returns the direct-ramp duration at the
jump discontinuity.
