# Velocity crate

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, velocities `|v0|, |vf| ≤ 1e6`, `t_f ∈ [1e-9, 1e13]`, `0 ≤ t ≤ 1e13`, `|v0 + a·t − vf| < 1e-8`,
> relative acceleration allowance `1e-12` (padding `1.0000000000005`), and duration bound
> `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴`. The linked spec now states the target range (limits `[1e-6, 1e9)`, duration at most `7e3 s`,
> errors otherwise) and relative/ulp bounds; this binary does not yet implement them.

`fastest` selects the acceleration limit by direction and divides the rounded
velocity change by that limit. `with_duration` divides by the requested time
and compares the candidate acceleration with binary64 limits scaled by
`1.0000000000005`. This padding covers rounding near the exact feasibility
boundary. The allowed input bounds are the binary64 encodings of the spec's
decimal literals.

Both functions are `#[total]`. The `fastest` contract proves finite outputs,
exact acceleration limits, a duration in `[0, T_HI]`, the stipulated
binary64 endpoint error bound, and the directional and zero-change
guarantees. The `with_duration` contract proves finite outputs, exact
duration, the relative acceleration limits, and the same endpoint error
bound on success. It also proves success whenever the rational quotient of
the exact input values is inside the acceleration limits. The real
acceleration tolerance is exactly `1 / 1000000000000`.

`Arithmetic.antt` bounds IEEE 754 rounding, including underflow.
`Kinematics.antt` uses those bounds for the profile contracts, and
`Obligations.antt` connects the lemmas to Rattle's generated goals.
`velocity` reads and writes the specified text protocol.

## Optimality

The `optimal` clause of `fastest` pairs a real minimum with an error bound on
the returned time. Its logic level is at least 1 because the minimum
quantifies over paths on the Dedekind reals. `specs/Motion.antt` bounds
velocity increments on every subinterval. In `proofs/Motion.antt`,
`fastest_isLeast` uses the whole interval for the lower bound and
`reaches_aStar` supplies an affine path attaining it. `least-time` lifts
the exact rational identity `T* · a* = vf − v0` into that theorem.

`Arithmetic.accurate` uses the generated input format facts: both velocities
are multiples of `2⁻¹⁰⁷⁴`, so their difference rounds with relative error
alone, even for cancellation into the subnormal range. Division can
underflow. `fast-optimal` bounds the total error by `2⁻⁵¹ · T* + 2⁻¹⁰⁷⁴`.

The `agrees` clause uses the same `fast_time` that `optimal` equates to
the result. `requested-agrees` uses `t_f ≥ T_LO` to absorb the absolute
rounding error and show `T* ≤ (1 + 10⁻¹⁴) · t_f`. The resulting acceleration
fits inside the padding even after rounding (`requested-admitted`).

## Verification

For the optimality proof, `bazel build //velocity/...` checked the theorem and verdict
in Docker. All 81,079 results matched the safety-proof binary byte for byte
and passed `tests/check.py --strict` (worst 0.92 ulp). All 20,297 fastest
times also met the tighter bound above using exact fractions. Run
`python3 tests/velocity_optimality.py rattle/bazel-bin/velocity/velocity`
from the project root in the Rattle container for the seven edge cases.

### Safety proof

`bazel build //...` passed on Modal in job `rattle-prove-20261220-053050`,
including the `velocity` theorem and verdict. The built sources match the
local crate. The build declares no axioms or modules exempt from proof.
Four prove jobs were used in total, one earlier RWTH attempt and three Modal
jobs. The successful log is in `build/out-4/out/prove.log`.

A fresh Docker generation matched all 81,079 staged cases. A separate
arithmetic check of the formulas on those cases passed the safety-proof bounds
with a maximum endpoint error of `3.4924596548080444e-10`.

The strict check then passed. `jobs/prove_job.sh` now collects the binary from
Bazel's `up-to-date` lines, because the macro's rule is not of kind
`rattle_binary`. Job `rattle-prove-20261220-054316` on Modal proved and built the
crate again, then ran all 81,079 cases. `tests/check.py --strict` passed every
guarantee, including the then-unproved optimality-proof items. The worst case was 0.92 ulp from
the exact optimal time. Six cases first failed guarantee 7: their `T*` is below
the smallest `f64`, so the spec gained an underflow term. Binary sha256:
`c0d8e7424e263c238a6b5f3ea1a315f9fd537f812801bf23700dfe980304dd16`.
