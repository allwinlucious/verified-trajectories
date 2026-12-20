# Rest-to-rest position with velocity, acceleration, and jerk limits

`fastest` takes the distance and three limits in the inclusive binary64 ranges. It returns the four
fields of the symmetric seven-phase profile. The solver handles triangular
ramps, constant acceleration, and cruise. It scales the cube-root operand by
a power of two for subnormal distances and uses a rationalized quadratic root
when acceleration is capped. [Specification](../../spec/position-jerk-1dof.md)

The solver checks the rounded candidate before returning it. The check uses
tighter thresholds than the public contract and accounts for the rounding of
each arithmetic operation. A conservative profile supplies the same Phase 1
guarantees if the check declines a candidate. The binary validates the input
domain at the protocol boundary and evaluates the reported endpoint in the
operation order required by the specification.

## Contracts and proofs

- `#[total]` on `fastest` requires termination without panicking for every
  input in the contract's domain. `Valid` requires finite fields.
- `Valid` states `0 ≤ k ≤ j_max`, `A = k*r ≤ (1 + 1e-12)*a_max`,
  and `0 ≤ W = A*(r + h) ≤ (1 + 1e-12)*v_max`. The proof in
  `proofs/Phases.antt` derives the acceleration and velocity bounds at every
  real elapsed time of each phase from those profile bounds.
- `Valid` requires nonnegative durations, `4*r + 2*h + c ≤ 1e13`, and four
  zero fields when `D = 0`.
- `Valid` requires the exact rational inequality
  `abs (W * ((2*r + h) + c) - D) < 1 / 100000000`. `ExactMotion` uses exact
  phase integration to prove the endpoint formula, zero final velocity, and
  zero final acceleration. The phase integration starts at `(0, 0, 0)`.

## Validation

The full `bazel build //position_jerk/...` passed in Docker using an isolated
Bazel output directory after the shared server failed during analysis.

The strict profile checker passed all 20,259 generated cases. An independent
Decimal calculation at 120 and 200 digits measured a worst duration error of
1.901837238 ulp at case `q07903`, using one ulp of the binary64 rounding of the
real optimum. The largest exact-profile distance error was 3.84900348e-13.
Every nonzero-distance case used the closed-form candidate.

The formal guarantees cover Phase 1. Phase 2 optimality was checked on the
generated cases.
