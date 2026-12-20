# Spec: position control of one axis from any state, under velocity and acceleration limits

Like [position-1dof.md](position-1dof.md), this file is the contract for the mathematical problem and its
solution. It covers the real-number specification only; binary64 encodings, tolerances and rounding bounds
belong to a later implementation stage.

## The problem

One axis starts at position `p0` with velocity `v0` and must reach target position `pf` with velocity `vf`,
under symmetric velocity and acceleration limits `|v| ≤ v_max` and `|a| ≤ a_max` (no jerk limit), where
`v_max > 0`, `a_max > 0`, `|v0| ≤ v_max` and `|vf| ≤ v_max`.

Write `D = pf − p0` for the signed displacement. A motion of duration `T ≥ 0` is a velocity function `v(t)` on
`[0, T]` satisfying:

- **Endpoints:** `v(0) = v0` and `v(T) = vf`.
- **Velocity limit:** `|v(s)| ≤ v_max` for every `s ∈ [0, T]`.
- **Acceleration limit:** `|v(s) − v(r)| ≤ a_max · |s − r|` for all `r, s ∈ [0, T]` (Lipschitz continuity
  with constant `a_max`, which is `|a| ≤ a_max` almost everywhere without assuming a derivative exists).
- **Displacement:** `p(t) = p0 + ∫₀ᵗ v(s) ds` starts at `p(0) = p0` and reaches `p(T) = pf`, equivalently
  `∫₀ᵀ v(s) ds = D`.

## Velocity envelopes

For any motion of duration `T`, the acceleration limit at the endpoints forces

    T ≥ T_min := |vf − v0| / a_max,

and at every instant `s ∈ [0, T]` the velocity lies between the lower and upper envelopes

    H_T(s) = max(−v_max, v0 − a_max · s, vf − a_max · (T − s))
    G_T(s) = min( v_max, v0 + a_max · s, vf + a_max · (T − s))

so `H_T(s) ≤ v(s) ≤ G_T(s)`. Whenever `T ≥ T_min`, both `H_T` and `G_T` satisfy the endpoint, velocity and
acceleration constraints themselves. Their displacements are

    D_max(T) = ∫₀ᵀ G_T(s) ds =
      a_max · T² / 4 + (v0 + vf) · T / 2 − (vf − v0)² / (4 a_max)      if T ≤ T_sat⁺,
      v_max · T − ((v_max − v0)² + (v_max − vf)²) / (2 a_max)           if T ≥ T_sat⁺,

    D_min(T) = ∫₀ᵀ H_T(s) ds = −D_max(T; −v0, −vf),

where `T_sat⁺ = (2 v_max − v0 − vf) / a_max` and `T_sat⁻ = (2 v_max + v0 + vf) / a_max` are the durations at
which `G_T` first reaches `+v_max` and `H_T` first reaches `−v_max`.

At `T = T_min`, `H_{T_min} = G_{T_min}` is the single full-acceleration ramp from `v0` to `vf`, covering

    D_ramp = (v0 + vf) · |vf − v0| / (2 a_max).

The saturation displacements at `T_sat⁺` and `T_sat⁻` are

    D_sat⁺ = (2 v_max² − v0² − vf²) / (2 a_max),
    D_sat⁻ = (v0² + vf² − 2 v_max²) / (2 a_max),

with `D_sat⁻ ≤ D_ramp ≤ D_sat⁺` for every state within `|v0|, |vf| ≤ v_max`.

## The fastest motion

Comparing `D` with `D_ramp`, `D_sat⁺` and `D_sat⁻` partitions all states into five shape cases:

1. **Single ramp (`D = D_ramp`):** full acceleration of constant sign from `v0` to `vf` (zero duration if
   `v0 = vf`, including `D = 0, v0 = vf ≠ 0`, where the axis is already at `(pf, vf)`).

       T* = T_min = |vf − v0| / a_max.

2. **UP–DOWN triangle (`D_ramp < D ≤ D_sat⁺`):** accelerate at `+a_max` to peak velocity
   `v_peak = √(a_max · D + (v0² + vf²) / 2) ∈ (|max(v0, vf)|, v_max]`, then decelerate at `−a_max` to `vf`.
   Attained by `G_{T*}`.

       T* = (2 √(a_max · D + (v0² + vf²) / 2) − v0 − vf) / a_max.

3. **UP–HOLD–DOWN trapezoid (`D > D_sat⁺`):** accelerate at `+a_max` to `+v_max`, cruise at `+v_max`, then
   decelerate at `−a_max` to `vf`. Attained by `G_{T*}`.

       T* = D / v_max + ((v_max − v0)² + (v_max − vf)²) / (2 a_max · v_max).

4. **DOWN–UP triangle (`D_sat⁻ ≤ D < D_ramp`):** decelerate at `−a_max` to trough velocity
   `v_trough = −√((v0² + vf²) / 2 − a_max · D) ∈ [−v_max, −|min(v0, vf)|)`, then accelerate at `+a_max` to `vf`.
   Attained by `H_{T*}`.

       T* = (2 √((v0² + vf²) / 2 − a_max · D) + v0 + vf) / a_max.

5. **DOWN–HOLD–UP trapezoid (`D < D_sat⁻`):** decelerate at `−a_max` to `−v_max`, cruise at `−v_max`, then
   accelerate at `+a_max` to `vf`. Attained by `H_{T*}`.

       T* = −D / v_max + ((v_max + v0)² + (v_max + vf)²) / (2 a_max · v_max).

Overshoot-and-return moves are not separate formulas: they fall directly into cases 2–5. For example, when
`v0 > 0` and `D < D_ramp` (the axis is moving too fast to brake to `vf` within `D`, including `D = 0, v0 > 0,
vf = 0`), the optimal motion is case 4 or 5 (`H_{T*}`): it brakes past `pf`, reverses to negative velocity
`v_trough < 0` (or `−v_max`), and accelerates back to `(pf, vf)`. Likewise, moving initially away from the
target (`v0 < 0` with `D > D_ramp`) is case 2 or 3 (`G_{T*}`).

**Symmetries and special cases:**

- **Rest to rest (`v0 = vf = 0`, `D ≥ 0`):** `D_ramp = 0` and `D_sat⁺ = v_max² / a_max`, so `T*` reduces to
  [position-1dof.md](position-1dof.md): `2 √(D / a_max)` for `D ≤ v_max² / a_max` and `D / v_max + v_max / a_max`
  otherwise.
- **Mirror symmetry:** negating `(D, v0, vf)` leaves `T*` unchanged and swaps the upper and lower envelopes.
- **Time reversal:** swapping `(v0, vf)` leaves `T*` unchanged (`v(t) ↦ v(T − t)`).
- **Discontinuity at `D = D_ramp` for same-sign velocities:** when `v0 > 0` and `vf > 0`, `T*` equals `T_min`
  at `D = D_ramp`, but as `D → D_ramp⁻` it approaches `(v0 + vf + 2 min(v0, vf)) / a_max > T_min` (the axis
  must brake through zero, reverse and return). Symmetrically, when `v0 < 0` and `vf < 0`, `T*` jumps up as
  `D` rises past `D_ramp`.

## Feasible durations

Unlike rest-to-rest moves, **not every duration `T ≥ T*` is feasible.** Because the set of velocity profiles
satisfying the endpoint and kinematic limits on `[0, T]` is convex and contains `H_T` and `G_T`, a motion of
duration `T` exists **if and only if**

    T ≥ T_min   and   D_min(T) ≤ D ≤ D_max(T).

Equivalently, the set of all feasible durations is either `[T*, ∞)` or the union of two closed intervals
`[T*, T_1] ∪ [T_2, ∞)` separated by a single open **blocked interval** `(T_1, T_2)`:

- When `v0 > 0`, `vf > 0` and `D_ramp ≤ D < (v0² + vf²) / (2 a_max)`, the blocked interval is `(T_1, T_2)` with

      T_1 = (v0 + vf − 2 √((v0² + vf²) / 2 − a_max · D)) / a_max,
      T_2 = (v0 + vf + 2 √((v0² + vf²) / 2 − a_max · D)) / a_max,

  where `T* ≤ T_1 < T_2` (with `T* = T_1 = T_min` when `D = D_ramp`; in particular, for `D = 0` and
  `v0 = vf > 0`, `T* = 0` is isolated and the feasible durations are `{0} ∪ [4 v0 / a_max, ∞)` — any positive
  duration requires leaving and coming back).
- Symmetrically, when `v0 < 0`, `vf < 0` and `−(v0² + vf²) / (2 a_max) < D ≤ D_ramp`, the blocked interval is
  `(T_1, T_2)` with

      T_1 = (−(v0 + vf) − 2 √((v0² + vf²) / 2 + a_max · D)) / a_max,
      T_2 = (−(v0 + vf) + 2 √((v0² + vf²) / 2 + a_max · D)) / a_max.

- In all other cases (including whenever `v0 · vf ≤ 0`), every `T ≥ T*` is feasible.

Intuitively, a blocked interval occurs when both `v0` and `vf` have the same sign and `D` is smaller than the
natural stopping-plus-restarting displacement `(v0² + vf²) / (2 a_max)`: for intermediate durations `T ∈ (T_1, T_2)`,
even full braking down and full acceleration back up cannot dip low enough to avoid covering more than `D`,
until `T ≥ T_2` leaves enough time to cross zero and backtrack.

## Guarantees

For every `D, v0, vf ∈ ℝ`, `v_max > 0`, `a_max > 0` with `|v0| ≤ v_max` and `|vf| ≤ v_max`:

1. **Attained within limits:** there exists a motion of duration `T*` satisfying the endpoints, velocity limit
   `|v| ≤ v_max`, Lipschitz acceleration limit `|v(s) − v(r)| ≤ a_max · |s − r|`, and displacement `∫₀^{T*} v = D`
   (attained by `G_{T*}` when `D ≥ D_ramp` and `H_{T*}` when `D < D_ramp`).
2. **Time-optimal:** no motion within the limits covers `D` in less than `T*`.
3. **Exact duration feasibility:** a motion of duration `T` exists if and only if `T ≥ T_min` and
   `D_min(T) ≤ D ≤ D_max(T)`, equivalently `T ≥ T*` and `T` is not in the blocked interval `(T_1, T_2)` above.
4. **Symmetries and rest-to-rest reduction:** `T*` is invariant under `(D, v0, vf) ↦ (−D, −v0, −vf)` and under
   `(v0, vf) ↦ (vf, v0)`, and agrees with `Position1D.tStar` when `v0 = vf = 0` and `D ≥ 0`.

All four guarantees over the reals are proved in Lean in
[`Trajectories.PositionState1D`](../lean/Trajectories/PositionState1D.lean):
`exists_motion`, `fastest_isLeast`, `exists_motion_iff_envelopes`, `exists_motion_iff`, `tStar_neg`,
`tStar_swap`, and `tStar_rest`.

## Checked by tests

[`tests/pstate.py`](../tests/pstate.py) checks `T*` and the blocked-interval formula against Ruckig's public
position-control API (`oracle/ruckig/harness.cpp`, kind `pstate D v0 vf v_max a_max`, `max_jerk` left at
infinity, current and target accelerations 0) on 20,000 random states plus 352 edge cases covering all five
shapes, rest-to-rest moves, `D = 0`, moving away from the target, overshoot-and-return, exact `±v_max`
endpoints, regime boundaries, mirror symmetry and time reversal, plus 1,513 prescribed-duration cases probing
the blocked interval:

- **Main agreement:** on all 19,800 cases outside the `D ≈ D_ramp` boundary (and on all 1,513 prescribed-duration
  cases around the blocked interval), Ruckig agrees with the spec with **0 unexpected disagreements**; the worst
  relative difference on `T*` is **133 ulp** (82.8 ulp strictly away from `D ≈ D_ramp`, from binary64
  cancellation in `2 √(…) − v0 − vf`), and on the blocked-interval `minimum_duration` check the worst relative
  difference is `8.72e-16`.
- **Known differences with Ruckig at `D ≈ D_ramp`** (552 cases, all with `|D − D_ramp| ≤ 1e-12 · max(1, |D_ramp|)`):
  1. **Discontinuity tolerance for same-sign velocities (`v0 · vf > 0`, 532 cases):** when `D` lies within
     binary64 rounding of `D_ramp` on the overshoot side (including subnormal `D = ±5e-324` when `v0 = vf`),
     the exact real `T*` jumps discontinuously from `T_min` to `(±(v0 + vf) + 2 min(|v0|, |vf|)) / a_max`,
     whereas Ruckig returns the single-ramp duration `T_min` with final position `D_ramp` (within its internal
     position tolerance of `D`).
  2. **Square-root singularity tolerance (`v0 = 0` or `vf = 0`, 5 cases):** at `D = nextafter(D_ramp)` on the
     overshoot side, `T* − T_min` scales as `√|D − D_ramp| ~ 1e-8`, whereas Ruckig returns `T_min` with final
     position `D_ramp` (1 ulp from `D`).
  3. **Ruckig calculation failure at exact `D = float(D_ramp)` for opposite-sign velocities (`v0 · vf < 0`, 15 cases):**
     when `D` is the binary64 rounding of `D_ramp` with `v0 · vf < 0`, Ruckig returns error code `-110`
     (`ErrorExecutionTimeCalculation`), even though the single-ramp motion of duration `T_min` is valid and `T*`
     is smooth there.
