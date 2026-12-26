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
3. **Reaches the target:** the velocity changes by exactly `vf − v0` over the reals, and in `f64` to within `10·2⁻⁵³·Δv`.
4. **Time-optimal:** no motion within the limits does it in less than `T*`.
5. **Every longer duration is possible:** for every `T ≥ T*` a motion within the limits takes exactly `T`.

Items 1 to 5 over the reals are proved in Lean: [`Trajectories.Jerk1D`](../lean/Trajectories/Position1D.lean).
It is the position problem of [position-1dof.md](position-1dof.md) one derivative higher (acceleration for
velocity, jerk for acceleration), so the proofs are the same.

## Who answers it

Since 2026-12-26 there is no solver for this problem alone. [`position`](../rattle/position/NOTES.md) answers it: its
`between(v0, vf, a_max, j_max)` takes both ends ([position-1dof.md](position-1dof.md#two-ends-instead-of-a-distance)) and returns

```
Profile { t: f64, r: f64, k: f64 }
phase durations (over the reals): r, t - 2r, r
phase jerks:                      k,      0, -k      with the sign of vf - v0 given to k by the caller
```

or an error. The library's [`plan`](library-and-online-loop.md) calls it for velocity control under a jerk limit without an
acceleration at either end. Starting at velocity `v0` and zero acceleration, a phase of jerk `u` has acceleration
`a_i + u s` and velocity `v_i + a_i s + u s²/2` at elapsed time `s`. The signed peak acceleration is `k r`, and the end is
`a_end = 0` and `v_end = v0 + k r (t - r)`.

The earlier solver, the crate `scurve`, gave the same answers up to 2 units in the last place of `t` and `r` in 43,193 cases for
each of three seeds, and up to 3 in 9,000,000 random inputs of the library; which inputs are refused, and with which error, did not change. It
also answered a requested duration. The library has never used that; [fixed-duration-state.md](fixed-duration-state.md) covers it.

## Inputs

| Input | Range |
|---|---|
| `v0, vf` | any finite binary64 values, including subnormals; no separate velocity cap |
| `a_max, j_max` | `1e-6 ≤ limit < 1e9` |

A successful move satisfies `Δv ≤ a_max T* < 1e9 · 7e3 = 7e12`. **Errors:** a value that is not finite or a limit outside its
range is `ErrorInvalidInput`. A valid input whose least duration exceeds `7e3 s` is `ErrorTrajectoryDuration`.

## What is guaranteed

Over the exact values that the binary64 inputs and fields denote (`Between` in
[`specs/Lib.antt`](../rattle/position/specs/Lib.antt)):

1. **Within limits:** `|k| = j_max` for `v0 ≠ vf`, and `|k| r ≤ (1 + 8·2⁻⁵³) a_max`.
2. **Sensible duration:** `0 ≤ t ≤ 7e3` and `0 ≤ 2r ≤ t`. When `v0 = vf`, `t = r = k = 0`.
3. **Reaches the target:** `|v0 + k r (t - r) - vf| ≤ 10·2⁻⁵³·Δv`, without an absolute term.
4. **Optimal:** `|t - T*| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴`, for the least time `T*` over all real motions. A refusal for the duration
   means that `T*` is above `7e3 s`.
5. **One answer:** the result is a function of the inputs, refusals included (`joined`).

Item 3 had the bound `2⁻⁴⁹·Δv + 2⁻⁹⁰⁰` once. A change below `2⁻⁹⁰⁰` is smaller than that, so a program that stood still met it.
[`tests/attacks/position`](../tests/attacks/position/proofs/Ends.antt) proves that standing still is refused for every change,
and so are a slower answer and a false refusal.

The motions of item 4 are those of [position-1dof.md](position-1dof.md#real-motions-in-antt), with the change of the velocity for
the position and the acceleration for the velocity. Both use the magnitude of the change; reflecting the acceleration covers
decreasing velocities.

## Checked by tests

The binary `position` reads such a case as a row `id jerk v0 vf a_max j_max 0`
([the program](position-1dof.md#the-program-for-tests)). `tests/check.py scurve CASES RESULTS --strict` checks its answers with
rational arithmetic: which inputs are refused and with which error, the end, the limits, the duration and the optimum.
`tests/cases.py scurve --profiles` includes the edges of the range and inputs outside it, adjacent floats at the change of regime
and at `7e3 s`, and subnormal changes.

The tests compare `T*` with Ruckig's duration through its public API: velocity interface, one DoF, current
and target acceleration 0, `max_jerk = j_max`. This is Ruckig's third-order velocity solver. The Ruckig harness parses the same
case lines.

Known differences: at the boundary `Δv = a_max² / j_max`, Ruckig's peak acceleration exceeds `a_max` by about
`1e-13`, above the `8·2⁻⁵³` allowance. The comparison over the current range is in [docs/ruckig-comparison.md](../docs/ruckig-comparison.md).
