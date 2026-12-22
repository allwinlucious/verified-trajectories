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

## The profile

`fastest(v0, vf, a_max, j_max) -> Profile` and
`with_duration(t_f, v0, vf, a_max, j_max) -> Option<Profile>` return this binary64 record:

```
Profile { t: f64, r: f64, k: f64 }
phase durations (over the reals): r, t - 2r, r
phase jerks:                      k,      0, -k
```

Starting at velocity `v0` and zero acceleration, a phase of jerk `u` has acceleration
`a_i + u s` and velocity `v_i + a_i s + u s²/2` at elapsed time `s`. Propagate the
exact end values between phases and skip zero-length phases. The signed peak acceleration
is `k r`. The real end values are `a_end = 0` and `v_end = v0 + k r (t - r)`. The middle
duration is derived over the reals to preserve the requested total.

## Inputs

The functions require finite f64 inputs in these inclusive ranges. Range endpoints are the
binary64 encodings of the literals.

| Input | Range |
|---|---|
| `v0, vf` | `-V .. V`, with `V = 2e3`, including subnormals |
| `a_max, j_max` | `L_LO .. L_HI`, with `L_LO = 1e-6` and `L_HI = 1e6` |
| `t_f` (with_duration only) | `T_LO .. T_HI`, with `T_LO = 1e-9` and `T_HI = 1e13` |

These positive bounds avoid division by zero and bound all time squares and products with the
limits. On both branches `T* ≤ Δv/a_max + a_max/j_max` by arithmetic–geometric mean on the
triangle branch. For `Δv ≤ 2V` the bound is below `1.005e12 < T_HI`.

## What the functions guarantee

The safety proof, proved first. Comparisons of polynomials and tolerances below are over the reals
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** both functions are `#[total]`, terminate without panicking and return finite fields.
2. **Within limits:** `|k| ≤ j_max` exactly and `|k| r ≤ (1 + 1e-12) a_max`. Rounding a
   ramp time at full jerk can make this peak product exceed the limit. The relative
   allowance applies only to acceleration, and the peak bounds the entire profile.
3. **Sensible duration:** `0 ≤ t ≤ T_HI` and `0 ≤ 2r ≤ t`. On `Some`, `t = t_f` exactly.
   When `v0 = vf`, `r = k = 0`, and `fastest` also has `t = 0`.
4. **Reaches the target:** `|v0 + k r (t - r) - vf| < 1e-8`, and both endpoint
   accelerations are zero exactly. For nonzero velocity change, `k` has the sign of
   `vf - v0`, and velocity is monotone in that direction.
5. **Feasibility:** for `with_duration`, put `R = min(t_f/2, a_max/j_max)` and
   `C = j_max R (t_f - R)`. It returns `Some` whenever the exact `Δv ≤ C`, and
   `None` whenever `Δv > (1 + 1e-12) C`. Either result is allowed in between, and every
   `Some` satisfies items 1–4. This margin permits rounding in the capacity and velocity
   change at the feasibility boundary.

The optimality proof is in AnTT, by the `optimal` clause of `fastest`. Its contract
[`specs.Optimal`](../rattle/scurve/specs/Lib.antt) uses the same real minimum for both guarantees.

6. **Real optimality and feasibility:** `Jerk1D.fastest_isLeast` proves that the `T*`
   above is attained and is least among all real motions. Reflect the acceleration for
   negative velocity changes. `Jerk1D.exists_changes_iff` proves feasibility exactly for
   `t_f ≥ T*`, equivalently `Δv ≤ C` for nonnegative durations. In AnTT,
   `Motion.triangle-least` and `Motion.trapezoid-least` prove `Motion.IsLeast`, which includes
   attainment, the lower bound on every motion and a witness for each longer duration.
7. **Float optimality:** `fastest` satisfies `|t - T*| ≤ 8·2⁻⁵² T* + η`, where
   `η = 2⁻¹⁰⁷⁴` accounts for absolute error under underflow. `with_duration` uses the
   exact requested time and the feasibility rule above. `Optimal.optimal` proves
   `Motion.Accurate` even if the rounded branch test chooses the other regime.
   `Fastest.motion-fastest-returns-clause-optimal` and
   `Fastest.motion-fastest-returns-then-v0-vf-clause-optimal` apply it to the returned time.

### Real motions in AnTT

[`Motion.Changes`](../rattle/scurve/specs/Motion.antt) uses an acceleration `f` and a velocity
`v` on the Dedekind reals. It keeps Lean's acceleration limits, Lipschitz bound and zero
endpoint accelerations. To express the integral using inequalities, `Motion.Step` requires
that for every subinterval `[x,y]` and real `w,m,b`, if `w f(s) ≤ m s + b` throughout it, then
`w (v(y) − v(x)) ≤ (y − x) (m (x + y)/2 + b)`. Negative weights cover lower bounds.

Every Lean motion supplies such a path. The jerk bound makes its acceleration continuous,
so take `v(s) = ∫₀ˢ f` on the interval and integrate the affine bound. This argument explains
the correspondence between the two libraries. The AnTT proof itself allows every path
satisfying the inequalities, without assuming piecewise constant jerk. It constructs
witnesses with three constant-jerk phases and quadratic velocity on each phase.
Both models use the magnitude of the change. Reflecting acceleration and velocity
increments covers decreasing velocities.

For example, over the reals, for nonzero `Δv` and a feasible `t_f`, one answer has `|k| = j_max` and the ramp time
that is the smaller root of `j_max r² - j_max t_f r + Δv = 0`. Any profile that meets items 1–5 is allowed; a lower
jerk on the longest ramps is one (the first crate implementer asked, so this is now explicit).

## The program, for tests

The binary `scurve` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case.

```
in:   id jerk v0 vf a_max j_max t_f
out:  id ok t r k v_end a_end
      id none 0 0 0 0 0
```

`t_f = 0` dispatches to `fastest`. A positive `t_f` dispatches to `with_duration`.
Only `with_duration` can return `none`. For `ok`, compute
`v_end = v0 + (k*r)*(t-r)` in f64 with one round-to-nearest, ties-to-even per operation
and no fused operations, and report `a_end = 0`. Write numbers with shortest round-trip
or 17 significant digits. I/O and parsing are outside the verified functions.

## Checked by tests

The tests compare `T*` with Ruckig's duration through its public API: velocity interface, one DoF, current
and target acceleration 0, `max_jerk = j_max`. This is Ruckig's third-order velocity solver.

Known differences: at the boundary `Δv = a_max² / j_max`, Ruckig's peak acceleration exceeds `a_max` by about
`1e-13`, within its documented tolerance of `1e-12`.

The Ruckig harness parses the same case lines and reports its fastest result.
`tests/check_profiles.py scurve CASES RESULTS --strict` strictly checks the binary's rows, recomputes
the end values, and checks the real limits, duration, direction, endpoint, feasibility and optimum
with rational arithmetic. `tests/cases_duration.py jerk --profiles` includes signed range
corners, adjacent floats at regime and feasibility boundaries, and subnormal velocity changes.
