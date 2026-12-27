# Position control, one axis

The crate implements and proves [the fastest move without a jerk limit](../../docs/math.md#the-ramp-problem): finite `D ≥ 0` with no upper cap,
`v_max, a_max ∈ [1e-6, 1e9)`, `t_f ∈ [1e-9, 7e3]`, and every other input rejected with `ErrorInvalidInput` or
`ErrorTrajectoryDuration`.

## The algorithm

**Does the distance fit?** `fits(t, D, v_max, a_max)` decides `D ≤ C` exactly, where `R = min(t/2, v_max/a_max)` and
`C = a_max R (t − R)` is the largest distance a motion of duration `t` covers. It computes `C` in binary64; if `D`
is more than `2⁻⁴⁷` (relative) below or above it, that settles the question. Otherwise it compares the exact values:
binary64 numbers are dyadic rationals, so `src/nat.rt` (the big-integer arithmetic the any-state crates use)
evaluates `D ≤ a_max t²/4` when `a_max t/2 ≤ v_max`, and `a_max D + v_max² ≤ a_max v_max t` otherwise. A fixed
padding of the floating-point capacity cannot do this: whatever the padding, some distance lies on the wrong side.

**`fastest(from, to, v_max, a_max)`** takes both ends, so that it also answers an S-curve of the velocity between two velocities
(its jerk limit is `a_max` here, its acceleration limit `v_max`). `D = |to − from|` is rounded once; `fits` gets the ends as well,
and its exact comparison subtracts them without rounding. It first rejects `D` with `ErrorTrajectoryDuration` when the rounded
difference is above `1e13` or not `fits(7e3, …)`; this is exactly `T* ≤ 7e3`.
It then picks the triangle or the trapezoid by comparing the rounded travel and ramp times. The rounded duration can
exceed `7e3` by a few ulps when `T*` is at the cap, so the triangle's ramp is clipped at `3500` and the trapezoid's
duration at `7000`. For distances below `2⁻⁷⁴` it computes the ramp as `sqrt(D) / sqrt(a_max)`, which
keeps its accuracy for subnormal distances; `D < v_max²/a_max` there for every accepted limit. Until 2026-12-25 the profile
of such a distance stood still for that duration.

**`between`** is `fastest` for any arguments: it refuses an end that is not finite and a limit outside its range.

**`with_duration`** returns `None` unless `fits(t_f, …)`, so it accepts exactly when `D ≤ C` and does not use the
`8·2⁻⁵³` margin that the contract allows. It takes the ramp `r = min(t_f/2, v_max/a_max)` in binary64 (the half is exact) and the
acceleration `min(D / (r (t_f − r)), a_max)`.

**`run_case`** is the verified entry point: it classifies the inputs, returns the error the spec states, and
otherwise calls one of the two. The duration error takes precedence over `None`. `src/main.rt` only parses text and
prints results.

## Safety proof contracts

The contracts interpret finite binary64 fields as exact rationals. For these polynomial and order conditions the
rational statements agree with the corresponding real statements. `u = 2⁻⁵³`.

| Contract | Guarantee |
| --- | --- |
| `Inputs`, `Duration`, `Ends` | Inputs are in the binary64 ranges of the spec. |
| `Checked` (on `run_case`) | `ErrorInvalidInput` only for inputs outside the ranges; `ErrorTrajectoryDuration` only for accepted inputs with `C(7e3) < D` or `t_f > 7e3`; `None` only if `C(t_f) < D ≤ C(7e3)`; a profile only for accepted inputs, with the guarantees below. |
| `Least` (on `run_case`) | What `Checked` leaves out, so that the entry point states all of it: the fastest profile takes the least time (`Optimal`) and `t = 0` when `D = 0`; a profile of a requested duration only where `D ≤ (1 + 8u) C(t_f)` (`Feasibility`), with a proof that a real motion of that duration exists exactly when `D ≤ C(t_f)` (`RealFeasibility`), so inside the `8u` margin a profile does not show that one exists; `None` only if `C(t_f) < D` over the reals; a refusal of the fastest motion only if `C(7e3) < D`. With `Checked` alone a profile of any duration up to `7e3 s` was an answer. |
| `exact` (on `fits`, `fastest`, `between`, `with_duration` and `run_case`) | The result as a function of the inputs, word for word (`fits_in`, `quickest`, `joined`, `timed`, `answered`). The other clauses leave the ramp of a requested duration open: with them alone, a version that starts at the full acceleration, or one that stands still for a requested duration and a distance below `2⁻⁷⁴`, was right as well ([`tests/attacks/position`](../../tests/attacks/position/src/lib.rt)). The proof is in [`proofs/One.antt`](proofs/One.antt). |
| `Found` (on `fastest`), `Between` (on `between`) | For `D = \|to − from\|` over the reals: a profile when `D ≤ C(7e3)`, within `Limits` and `Timing`, with `\|k r (t − r) − D\| ≤ 10u D`, `k = a_max` for `D > 0`, all fields 0 for `D = 0`, and the least time (`Optimal`); `ErrorTrajectoryDuration` when `C(7e3) < D`, with the proof that no real motion takes `7e3 s` or less. `Between` adds `ErrorInvalidInput`, only for inputs outside the ranges. |
| `steps` (on `fits`, `fastest` and `between`) | The recursions of [`src/nat.rt`](src/nat.rt) count their steps in the parameter `work`: at most 67,994 in a call, proved in [`proofs/Work.antt`](proofs/Work.antt) ([what a step is](../../docs/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). `run_case` and `with_duration` give no number. |
| `Fits` | `fits` returns `true` only if `D ≤ C`, and `false` only if `C < D`. |
| `#[total]`, `Finite` | The functions terminate without panicking. All returned fields are finite. |
| `Limits` | `0 ≤ k ≤ a_max` and `k r ≤ (1 + 8u) v_max`. |
| `Timing`, `Accepted` | `0 ≤ t ≤ 7e3` and `0 ≤ 2r ≤ t`. On `Some`, `t` equals the requested time exactly. |
| `ZeroDistance` | For `D = 0`, `r = k = 0` and `fastest` also returns `t = 0`. |
| `Reaches` | `abs(k r (t − r) − D) < P_TOL(D)`, which is `12u D` for `D ≥ 2⁻⁷⁴`, and `2⁻⁷⁴` below. `fastest` keeps `10u D` everywhere (`Covers`). Until 2026-12-24 every `D` had a floor, `1e-8` and then `2⁻⁶⁴`, and a profile that never moves met this clause for every `D` below it ([`tests/attacks/position`](../../tests/attacks/position/src/lib.rt)). The phase definition starts at rest, and the two ramps cancel exactly at the endpoint. |
| `Feasibility` | `D ≤ C` implies `Some`, and `D > (1 + 8u) C` implies `None`. |

The proofs bound the errors in arithmetic and square root, then propagate them through the returned profiles.

## Optimality proof contracts

`Optimal` in the `found` clause of `fastest` gives a real time satisfying `Motion.Exact`, `Motion.IsLeast` and the error bound
`Accurate` for the returned field `t`. The `real_feasibility` clause of `with_duration` proves that this minimum
is at most the requested duration exactly when `D ≤ Capacity`; `fastest` states the same at `7e3`
with each refusal, so its duration error means that the real minimum exceeds `7e3 s`. Both functions use logic level
1 to quantify over real paths.

`Motion.fastest_isLeast` cuts any motion into two outer intervals of length `s` and the middle. Rest at both ends
and the speed limit give `D ≤ a s² + v (T − 2s)`. Use `s = T/2` for the triangle bound and `s = v/a` when the speed
cap is reached. For attainment, `schedule` subtracts two shifted ramps, each clipped at the same height, and
constructs their displacements. Delaying the start covers any longer time. `Motion.exists_moves_iff` applies the
bound at the capacity ramp and proves the converse by showing that every cut allows at least that area. See
[From Lean to AnTT](../../docs/lean-to-antt.md#position) for the correspondence with Lean's integral.

`Optimum.optimum` constructs the real minimum and its rational square. For `x = D/v` and `y = v/a`, the two squared
times are `4xy` and `(x+y)²`. Their difference is `(x−y)²`, so `Times.near` also covers a rounded comparison that
selects the other formula. `Estimates` bounds all four return paths, including the clipped ones (clipping only moves
the duration towards `T* ≤ 7e3`). A positive binary64 distance is at least `2⁻¹⁰⁷⁴`, so even on the tiny branch
the square roots and their quotient are normal. The relative error bound on squared times
`|t² − T*²| ≤ 30u T*²` gives `|t − T*| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴` by comparison of nonnegative squares.

## Verification

The Docker build of `//position/...` checks the safety and optimality proofs and builds the binary, without proof
exemptions or added axioms.

`tests/cases.py position --profiles` writes random cases over the whole range, the range corners, both
regime boundaries, the `7e3 s` cap and the feasibility boundary one float each way, subnormal distances and every
kind of rejected input. `tests/check.py position CASES RESULTS --strict` checks the binary's answers with
exact rational arithmetic, including which error each rejected case gets.

All 79,859 cases passed (2026-12-23): 49,982 profiles, 16,290 `none`, 13,562 `ErrorTrajectoryDuration` and 25
`ErrorInvalidInput`. Over the 33,473 fastest cases with `D > 0`, the worst duration error was **1.18 ulp**
(`0.94·2⁻⁵²` relative), against the proved `8·2⁻⁵²`. This diagnostic used a rational regime test, a 100-digit
decimal optimum and the ulp of its nearest binary64 value. On the same cases Ruckig's public API answers 33,181
(the other 292 return its error `-110`); leaving out three subnormal distances, for which it returns `0`, its worst
error is 2.13 ulp.
