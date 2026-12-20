# Position control, one axis

`fastest` selects the triangle or trapezoid by comparing the rounded travel and ramp times. For distances below `1e-20`, it computes the triangular duration as twice `sqrt(D) / sqrt(a_max)` to preserve accuracy on subnormal distances. It returns a stationary profile at that duration. The omitted distance is below `P_TOL` throughout this branch.

`with_duration` uses the smaller of the rounded velocity-limited ramp and an inward-rounded half of the requested time. It chooses the acceleration from the requested distance and the area for that ramp, clamped to `a_max`. The rounded, padded capacity comparison admits every feasible request and uses part of the specified feasibility margin.

## Phase 1 contracts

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

## Verification

The full Docker build of `//position/...` exited 0 with all Phase 1 contracts proved and no proof exemptions or added axioms. The strict `tests/check_profiles.py position` checker passed all 40,126 cases from `tests/cases_duration.py position --profiles`.

The checker reports the pass count. A separate comparison of the 20,084 fastest cases used an exact rational regime test and 100-digit decimal evaluation of the spec's optimum. The worst error was **1.139451847 ulps** in case `p10773`, using the ulp of the nearest binary64 value to the real optimum. Phase 2 optimality was checked on the cases.
