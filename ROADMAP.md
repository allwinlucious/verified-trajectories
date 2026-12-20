# Roadmap

Each problem goes through the same steps: a **spec**, the **math in Lean**, **tests against Ruckig** where it
applies, and later **code in Rattle** that is proved to meet the spec down to floating point. The Lean track
leads; the Rattle track follows.

Legend: ✅ done · 🔜 next · ⬜ planned

## Stage 1: time-optimal profiles without jerk limits

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 1.1 | Velocity control, acceleration limit | Full acceleration is time-optimal; a profile of duration `t_f` exists iff `t_f ≥ T*` | ✅ |
| 1.2 | Position control, rest to rest, velocity + acceleration limits | The trapezoid (or triangle) is time-optimal | ✅ |
| 1.3 | Synchronization for 1.2 | A motion of duration `T` exists **iff** `T ≥ T*`: the feasible durations are exactly `[T*, ∞)` | ✅ |
| 1.4 | Many axes, time-synchronized | The slowest axis's `T*` is the optimal common time, and every axis can meet it (from 1.3) | ✅ |

## Stage 2: jerk limits

Real motors and gearboxes need bounded jerk; this is the core of Ruckig's problem.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 2.1 | Velocity control with acceleration + jerk limits | The S-curve (jerk up, constant acceleration, jerk down) is time-optimal; every longer duration is possible | ✅ |
| 2.2 | Position control, rest to rest, with jerk limits | The 7-phase S-curve is time-optimal, with its 4 shape cases (`PositionJerk1D.fastest_isLeast`) | ✅ |
| 2.3 | Synchronization for 2.2 | Which durations are feasible (with jerk limits, not always an interval: a known subtlety) | ⬜ |

## Stage 3: braking

The safety guarantee: **from any state within the limits, the axis can stop, and it does so within a proved
time and distance.** This is what an emergency stop or a protective stop relies on.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 3.1 | Stop from `(v, a)` under acceleration + jerk limits | The time-optimal stop: the least duration whose velocity change fits between the two jerk envelopes, attained by an envelope (`Brake.optimal_stop`; matches Ruckig on 20,000 states) | ✅ |
| 3.2 | A worst-case bound | For every state within the limits, a stop within all limits in at most `T_stop = v_max/a_max + 2 a_max/j` (`Brake.exists_stop`; tight on Ruckig's optimal stops, 99.95 %) | ✅ |
| 3.3 | Many axes | All axes stop within the largest of their bounds and hold at rest, within every limit at every instant (`BrakeN.all_stop`) | ✅ |

## Stage 4: blends

Moving from `A` to `C` through a corner `B` without stopping, and without passing through `B`. Two separate
scenarios, one constraint each (see [`spec/blend.md`](spec/blend.md)):

- **Blend radius `R`:** the path never turns tighter than radius `R` (a bound on its shape).
- **Turn rate `ω`:** the direction of motion turns no faster than `ω` (a bound on the motion).

At full speed both give a smallest turning radius `ρ` (`R`, or `v_max / ω`), and the same proof covers both.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 4.1 | The blend problem, stated exactly | The spec: the motion, the two scenarios, and why a radius *zone* alone has no optimum | ✅ |
| 4.2 | A lower bound on every blend | For every direction `ψ` (within `π/2` of the turn), a calibration inequality bounds the time of any blend from below (`Blend.lower_bound`) | ✅ |
| 4.3 | Time-optimal blend, radius scenario | Arc – straight – arc at full speed is the fastest blend of a symmetric corner (`Blend.radius_isLeast`) | ✅ |
| 4.4 | Time-optimal blend, turn-rate scenario | The same with `ρ = v_max / ω` (`Blend.turnRate_isLeast`) | ✅ |
| 4.5 | Asymmetric corners | Legs of different lengths: the straight is the outer tangent of the turning circles at `A` and `C`, and the lower bound for its direction `ψ` is tight (`Blend.radius_isLeast2`, `Blend.turnRate_isLeast2`) | ✅ |
| 4.6 | Short legs, turn rate | When `L ≤ (v_max / ω) tan(θ/2)` the turn doesn't fit at full speed: the arc tangent at `A` and `C`, at the reduced speed that turns at exactly `ω`, takes `θ / ω` and is fastest (`Blend.turnRate_short_isLeast`) | ✅ |

The finding: the common blend, a single arc tangent to both lines, is fastest only when it starts right at
`A`. Otherwise arc – straight – arc is strictly faster.

## Rattle, alongside

| # | Milestone | Status |
|---|---|---|
| R0 | Build the Rattle compiler | ✅ |
| R1 | Velocity control (1.1) in Rattle, from the spec alone, with proofs | ✅ guarantees 1–5 of both functions |
| R2 | Float error: the computed `T*` is within a few ulps of the real optimum | 🧪 0.92 ulp in tests; proof open |
| R3 | Carry the Lean theorems into Rattle's logic (AnTT), so the proof chain is unbroken | ⬜ |
| R4 | Position control and braking (1.2–1.4, 3.x) in Rattle | ⬜ |

## Tests against Ruckig

| Spec | Status |
|---|---|
| Velocity, 1 axis (1.1) | ✅ every guarantee met in Ruckig's range; durations within 0.92 ulp |
| Position, rest to rest (1.2) | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| Jerk-limited velocity (2.1) | ✅ durations within 1.54 ulp of the Lean-proved `T*`; 2 peaks over `a_max` by `1e-13`, within Ruckig's `1e-12` |
| Jerk-limited position (2.2) | ✅ durations within 2.99 ulp of the spec's closed-form `T*` on 20,048 moves (proved optimal in Lean) |
| Braking, blends | ⬜ Ruckig doesn't blend; blends get their own reference tests |

## Open questions

- **Stage 2 and 4 need optimal-control theory Mathlib doesn't have.** The proofs so far bound the velocity
  pointwise and integrate. Jerk limits may still yield to that method; blends probably need a form of
  Pontryagin's maximum principle, or a direct argument for this class of curves.
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's translator, or does each need
  a hand-written bridge?
