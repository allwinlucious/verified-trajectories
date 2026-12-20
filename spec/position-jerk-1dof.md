# Spec: rest-to-rest position control under velocity, acceleration and jerk limits

The axis moves a distance `D ≥ 0`, starting and ending at rest with zero acceleration, under `|v| ≤ v_max`,
`|a| ≤ a_max` and `|jerk| ≤ j_max`. This is Ruckig's central problem, for one axis and symmetric limits.

A motion is its acceleration `a(t)` on `[0, T]`: `a(0) = a(T) = 0`, `|a| ≤ a_max`, `|a(s) − a(r)| ≤ j_max |s − r|`,
velocity `v(t) = ∫₀ᵗ a` with `|v| ≤ v_max` and `v(T) = 0`, and `∫₀ᵀ v = D`.

## The fastest motion

Let `t_r(w)` be the fastest time to change velocity by `w` under the acceleration and jerk limits: the S-curve
time of [jerk-velocity-1dof.md](jerk-velocity-1dof.md), `2√(w/j)` or `w/a + a/j`. The fastest motion:
1. Rises on that S-curve to a peak velocity `vp`.
2. Cruises at `vp`.
3. Falls on the mirror S-curve.

The rise and the fall together cover `vp · t_r(vp)`. So:

- if `v_max · t_r(v_max) ≤ D`: `vp = v_max` and `T* = t_r(v_max) + D / v_max`;
- otherwise there is no cruise, `vp` solves `vp · t_r(vp) = D` (`vp = (D √j / 2)^{2/3}` if that is at most `a²/j`, else
  `vp = (−a²/j + √(a⁴/j² + 4 a D)) / 2`), and `T* = 2 t_r(vp)`.

These are the 7-phase S-curve and its shorter forms (no constant acceleration, no cruise, or neither).

## Guarantees

1. **Within limits:** velocity, acceleration and jerk stay within their limits.
2. **Rest to rest:** velocity and acceleration are 0 at both ends.
3. **Covers `D`:** within `1e-8` in `f64`.
4. **Time-optimal:** no motion within the limits takes less than `T*`.

## Proof (Lean, [`Trajectories.PositionJerk1D`](../lean/Trajectories/PositionJerk1D.lean), ROADMAP 2.2)

Let `M = max v` on `[0, T]`.

- **The S-curve envelope.** For every `t`, `v(t) ≤ S_M(t)`, the velocity of the fastest S-curve to `M` (`S_M(t) = M`
  after `t_r(M)`). Proof: let `α = a(t)`. If `α ≥ j (t_r − t)`, the jerk limit keeps `a ≥ α − j (s − t)`, so
  `v` rises by at least `α² / 2j` within `α / j`. Since `v` never passes `M`, `M − v(t) ≥ α²/2j ≥ j (t_r − t)²/2`, which is at
  least the S-curve's own remaining rise. Otherwise `a(s) ≤ min(a_max, j s, α + j (t − s)) ≤ min(a_max, j s, j (t_r − s))`
  for `s ≤ t`, which is the S-curve's acceleration, so `v(t) ≤ S_M(t)`. By symmetry, `v(t) ≤ S_M(T − t)`.
- **Consequences.** `v` reaches `M`, so `T ≥ 2 t_r(M)`. Integrating the envelope gives `D ≤ M (T − t_r(M))`.
- **Minimizing over `M ≤ v_max`.** `T ≥ max(2 t_r(M), t_r(M) + D/M)`, and that is at least `T*`, because
  `t_r(M)/M` is nonincreasing.

## Checked by tests

[`tests/pjerk.py`](../tests/pjerk.py) compares `T*` with Ruckig's duration (position interface, one DoF, rest
to rest, `max_jerk` set). On 20,048 moves Ruckig is within **2.99 ulp** of `T*`, reaches `D` within `1e-8`, and keeps its
velocity within `v_max`.
