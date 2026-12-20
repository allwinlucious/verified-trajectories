# Spec: velocity control of one axis under acceleration and jerk limits

The axis changes its velocity from `v0` to `vf`, starting and ending at zero acceleration (cruising), with
`|acceleration| ≤ a_max` and `|jerk| ≤ j_max`, where `a_max > 0` and `j_max > 0`. Let `Δv = |vf − v0|`.

A motion is its acceleration `a(t)` on `[0, T]`, with `a(0) = a(T) = 0`, `|a| ≤ a_max`, and the jerk limit
stated without derivatives: `|a(s) − a(r)| ≤ j_max · |s − r|`. The velocity change is `∫₀ᵀ a`.

## The fastest motion: the S-curve

- If `Δv ≤ a_max² / j_max`, the acceleration never reaches `a_max`: jerk up for `√(Δv / j_max)`, then down
  for as long. `T* = 2 √(Δv / j_max)`.
- Otherwise: jerk up to `a_max` in `a_max / j_max`, hold `a_max`, jerk down. `T* = Δv / a_max + a_max / j_max`.

The acceleration is `min(a_max, j_max · t, j_max · (T* − t))` (with the sign of `vf − v0`).

## Guarantees

1. **Within limits:** `|a| ≤ a_max` and `|jerk| ≤ j_max` throughout.
2. **Cruise to cruise:** the acceleration is 0 at the start and the end.
3. **Reaches the target:** the velocity changes by exactly `vf − v0` over the reals, within `1e-8` in `f64`.
4. **Time-optimal:** no motion within the limits does it in less than `T*`.
5. **Every longer duration is possible:** for every `T ≥ T*` a motion within the limits takes exactly `T`.

Items 1 to 5 over the reals are proved in Lean: [`Trajectories.Jerk1D`](../lean/Trajectories/Jerk1D.lean).
It is the position problem of [position-1dof.md](position-1dof.md) one derivative higher (acceleration for
velocity, jerk for acceleration), so the proofs are the same.

## Checked by tests

The tests compare `T*` with Ruckig's duration through its public API: velocity interface, one DoF, current
and target acceleration 0, `max_jerk = j_max`. This is Ruckig's third-order velocity solver.

Known differences: at the boundary `Δv = a_max² / j_max`, Ruckig's peak acceleration exceeds `a_max` by about
`1e-13`, within its documented tolerance of `1e-12`.
