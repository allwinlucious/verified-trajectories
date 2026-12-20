# Spec: position control of one axis, rest to rest, under velocity and acceleration limits

Like [velocity-1dof.md](velocity-1dof.md), this file is the only input for writing an implementation. It says
what any correct answer must satisfy, not how to compute it.

## The problem

One axis must move a distance `D ≥ 0`, starting and ending at rest. Its velocity must stay within
`[−v_max, v_max]` and its acceleration within `[−a_max, a_max]`, with `v_max > 0` and `a_max > 0`.

A motion is its velocity `v(t)` on `[0, T]`, with `v(0) = v(T) = 0`. The acceleration limit is stated without
derivatives, as `|v(s) − v(r)| ≤ a_max · |s − r|`, which for a velocity is the same thing. The distance
covered is `∫₀ᵀ v`.

This first version is symmetric (the same limit for speeding up and braking) and rest to rest. Later versions
add a start and target velocity, and separate braking limits.

## The fastest motion

With `τ = v_max / a_max`, the time to reach `v_max`:

- If `D ≤ v_max² / a_max`, the axis never reaches `v_max`. The fastest motion is a **triangle**: full
  acceleration for `√(D / a_max)`, then full braking for as long. `T* = 2 √(D / a_max)`.
- Otherwise it is a **trapezoid**: full acceleration for `τ`, cruise at `v_max`, full braking for `τ`.
  `T* = D / v_max + v_max / a_max`.

Both are the profile `v(t) = min(v_max, a_max · t, a_max · (T* − t))`.

## Guarantees

`fastest(D, v_max, a_max) -> Profile`, for `D ≥ 0`, `v_max > 0`, `a_max > 0`:

1. **Within limits:** the profile's velocity stays in `[0, v_max]`, and its acceleration in `[−a_max, a_max]`.
2. **Rest to rest:** it starts and ends at velocity 0.
3. **Covers the distance:** it covers exactly `D` over the reals, and within `P_TOL` in `f64`.
4. **Time-optimal:** no motion within the limits covers `D` in less than `T*`.

Items 1 to 4 over the reals are proved in Lean: [`Trajectories.Position1D.fastest_isLeast`](../lean/Trajectories/Position1D.lean).
For floats, the computed `T*` must be within a few ulps of the real one (a later Rattle proof).

| Constant | Value |
|---|---|
| `P_TOL` | `1e-8` |

## Checked by tests

The tests compare `T*` with Ruckig's duration, through its public API: position interface, one DoF,
`max_jerk` at its default (infinity), current and target velocity and acceleration 0.
