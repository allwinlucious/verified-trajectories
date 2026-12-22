# Position control, one axis

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `D ∈ [0, 2e3]`, `t_f ∈ [1e-9, 1e13]`, `0 ≤ t ≤ 1e13`, `k r ≤ (1 + 1e-12) v_max`,
> `|k r (t − r) − D| < 1e-8`, feasibility margin `1 + 1e-12`, code padding `1.00000000000005` and duration bound
> `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴`. The linked spec now states the target range and relative/ulp bounds; this binary does not
> yet implement them.

`fastest` selects the triangle or trapezoid by comparing the rounded travel and ramp times. For distances below `1e-20`, it computes the triangular duration as twice `sqrt(D) / sqrt(a_max)` to preserve accuracy on subnormal distances. It returns a stationary profile at that duration. The omitted distance is below `P_TOL` throughout this branch.

`with_duration` uses the smaller of the rounded velocity-limited ramp and an inward-rounded half of the requested time. It chooses the acceleration from the requested distance and the area for that ramp, clamped to `a_max`. The rounded, padded capacity comparison admits every feasible request and uses part of the specified feasibility margin.

## Safety proof contracts

The contracts interpret finite binary64 fields as exact rationals. For these polynomial and order conditions the rational statements agree with the corresponding real statements.

| Contract | Guarantee |
| --- | --- |
| `Inputs`, `Duration` | Inputs are in the inclusive binary64 ranges in the spec. |
| `#[total]`, `Finite` | The functions terminate without panicking. All returned fields are finite. |
| `Limits` | `0 ≤ k ≤ a_max` and `k r ≤ (1 + 1e-12) v_max`. |
| `Timing`, `Accepted` | `0 ≤ t ≤ T_HI` and `0 ≤ 2r ≤ t`. On `Some`, `t` equals the requested time exactly. |
| `ZeroDistance` | For `D = 0`, `r = k = 0` and `fastest` also returns `t = 0`. |
| `Reaches` | `abs(k r (t - r) - D) < 1e-8`. The phase definition starts at rest, and the two ramps cancel exactly at the endpoint. |
| `Feasibility` | For `R = min(t_f/2, v_max/a_max)` and `C = a_max R (t_f - R)`, `D ≤ C` implies `Some`, and `D > (1 + 1e-12) C` implies `None`. |

The proofs bound the errors in arithmetic and square root, then propagate them through the returned profiles and the capacity comparison. The text protocol runs outside the two verified functions.

## Optimality proof contracts

The `optimal` clause of `fastest` gives a real time satisfying `Motion.Exact`,
`Motion.IsLeast` and the error bound `Accurate` for the returned field `t`.
The `real_feasibility` clause of `with_duration` proves that this minimum
is at most the requested duration exactly when `D ≤ Capacity`. Both functions
use logic level 1 to quantify over real paths.

`Motion.fastest_isLeast` cuts any motion into two outer intervals of
length `s` and the middle. Rest at both ends and the speed limit give
`D ≤ a s² + v (T − 2s)`. Use `s = T/2` for the triangle bound and
`s = v/a` when the speed cap is reached. For attainment, `schedule`
subtracts two shifted ramps, each clipped at the same height, and constructs
their displacements. Delaying the start covers any longer time.
`Motion.exists_moves_iff` applies the bound at the capacity ramp and
proves the converse by showing that every cut allows at least that area.
See [the spec](../../spec/position-1dof.md#real-motions-in-antt) for the
correspondence with Lean's integral.

`Optimum.optimum` constructs the real minimum and its rational square.
For `x = D/v` and `y = v/a`, the two squared times are `4xy` and `(x+y)²`.
Their difference is `(x−y)²`, so `Times.near` also covers a rounded
comparison that selects the other formula. `Estimates` bounds all four
return paths. A positive binary64 distance is at least `2⁻¹⁰⁷⁴`, so even
on the tiny branch the square roots and their quotient are normal.
The relative error bound on squared times `|t² − T*²| ≤ 30·2⁻⁵³ T*²` gives
`|t − T*| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴` by comparison of nonnegative squares.
The absolute term is redundant on this input range.

## Verification

The Docker build of `//position/...` checks both phases without proof exemptions or added axioms.
Halving the relative tolerance makes both inequalities in `Times.bounds` fail.

Run `tests/cases_duration.py position --profiles` and feed the cases to the
built binary. `tests/check_profiles.py position CASES RESULTS --strict`
compares the time exactly by evaluating the rational capacity at both
rearranged error thresholds. The checker is strict by default.

All 40,126 rows passed with the rebuilt binary and matched the safety-proof binary byte
for byte. The 20,084 fastest cases had the same worst error of
**1.139451847 ulps** at `p10773`. This diagnostic used a rational regime
test, a 100-digit decimal optimum and the ulp of its nearest binary64 value.
