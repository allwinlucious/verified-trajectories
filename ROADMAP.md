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
| 2.2 | Position control, rest to rest, with jerk limits | The 7-phase S-curve is time-optimal, with its 4 shape cases | 🔜 |
| 2.3 | Synchronization for 2.2 | Which durations are feasible (with jerk limits, not always an interval: a known subtlety) | ⬜ |

## Stage 3: braking

The safety guarantee: **from any state within the limits, the axis can stop, and it does so within a proved
time and distance.** This is what an emergency stop or a protective stop relies on.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 3.1 | Stop from `(v, a)` under acceleration + jerk limits | The time-optimal stop, with closed forms for its time `t_stop(v, a)` and distance | 🔜 |
| 3.2 | A worst-case bound | For every state within the limits, a stop within all limits in at most `T_stop = v_max/a_max + 2 a_max/j` (`Brake.exists_stop`; tight on Ruckig's optimal stops, 99.95 %) | ✅ |
| 3.3 | Many axes | All axes stop within the bound, together, and the stop stays within every limit at every instant | ⬜ |

## Stage 4: blends

Moving from `A` to `C` through a corner `B` without stopping, and without passing through `B`: the path leaves
segment `AB`, curves, and joins segment `BC`. Two ways to constrain the blend:

- **By a blend radius `r`:** the blend stays within distance `r` of `B` (it starts and ends where the path
  enters and leaves the ball of radius `r` around `B`), like an industrial robot's blend radius.
- **By an angular velocity `ω`:** the direction of motion turns no faster than `ω`. At speed `v` this bounds
  the curvature by `ω / v`.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 4.1 | The blend problem, stated exactly | The spec: the path class, the speed and acceleration limits, and the two constraints | ⬜ |
| 4.2 | Shortest blend under a curvature bound | Among curves from line `AB` to line `BC` with curvature at most `κ`, the tangent circular arc is shortest (a Dubins-type result) | ⬜ |
| 4.3 | Time-optimal blend under the radius constraint | The optimal blend shape and speed profile for a given corner angle and radius, and its time | ⬜ |
| 4.4 | Time-optimal blend under the angular-velocity constraint | The same with the turning-rate bound, including the trade-off of slowing down to turn tighter | ⬜ |
| 4.5 | A-B-C end to end | The full path from `A` to `C` is time-optimal given the blend constraint, with straight segments from stage 1 or 2 | ⬜ |

A note on 4.3 and 4.4: with only a speed limit, the answer is a circular arc at full speed. With acceleration
limits, a constant-speed arc is in general **not** time-optimal (a faster path can slow down into the
corner), so stating 4.1 precisely is part of the research: what is fixed (speed at entry and exit, the
acceleration model) decides what "optimal" means.

## Rattle, alongside

| # | Milestone | Status |
|---|---|---|
| R0 | Build the Rattle compiler | ⏳ building |
| R1 | Velocity control (1.1) in Rattle, from the spec alone, with proofs | ⬜ |
| R2 | Float error: the computed `T*` is within a few ulps of the real optimum | ⬜ |
| R3 | Carry the Lean theorems into Rattle's logic (AnTT), so the proof chain is unbroken | ⬜ |
| R4 | Position control and braking (1.2–1.4, 3.x) in Rattle | ⬜ |

## Tests against Ruckig

| Spec | Status |
|---|---|
| Velocity, 1 axis (1.1) | ✅ every guarantee met in Ruckig's range; durations within 0.92 ulp |
| Position, rest to rest (1.2) | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| Jerk-limited velocity (2.1) | ✅ durations within 1.54 ulp of the Lean-proved `T*`; 2 peaks over `a_max` by `1e-13`, within Ruckig's `1e-12` |
| Jerk-limited position (2.2) | ⬜ Ruckig's main use case: the strongest comparison |
| Braking, blends | ⬜ Ruckig doesn't blend; blends get their own reference tests |

## Open questions

- **Stage 2 and 4 need optimal-control theory Mathlib doesn't have.** The proofs so far bound the velocity
  pointwise and integrate. Jerk limits may still yield to that method; blends probably need a form of
  Pontryagin's maximum principle, or a direct argument for this class of curves.
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's translator, or does each need
  a hand-written bridge?
