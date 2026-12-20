# Roadmap

Each problem goes through the same steps: a **spec**, the **math in Lean**, **tests against Ruckig**, and
later **code in Rattle** that is proved to meet the spec down to floating point. The Lean track moves fastest
and leads; the Rattle track follows.

Legend: ✅ done · 🔜 next · ⬜ planned

## Track 1: the math (Lean 4 + Mathlib)

### Stage A: time-optimal profiles, one axis

| # | Problem | What gets proved | Status |
|---|---|---|---|
| A1 | Velocity control, acceleration limit | Full acceleration is time-optimal; a profile of duration `t_f` exists iff `t_f ≥ T*` | ✅ |
| A2 | Position control, rest to rest, velocity + acceleration limits | The trapezoid (or triangle) is time-optimal | ✅ |
| A3 | A2 with asymmetric limits (`a_min ≠ −a_max`, `v_min ≠ −v_max`) | The asymmetric trapezoid is time-optimal | 🔜 |
| A4 | Position control from any start velocity to any target velocity | Optimal, including the cases that must brake first or overshoot | ⬜ |
| A5 | Position control with a given duration `t_f` (for synchronization) | A profile exists for **every** `t_f ≥ T*` (lower the cruise velocity), and a formula for it | ⬜ |

### Stage B: properties beyond optimality

These are what make a planner safe to run in a real-time loop, and they are rarely proved anywhere.

| # | Property | Why it matters | Status |
|---|---|---|---|
| B1 | **Time consistency** (Bellman): the rest of an optimal profile is optimal from the state it passes through | Replanning every control cycle doesn't change the motion | ⬜ |
| B2 | **Continuity** of `T*` in the inputs, and monotonicity in the limits | Small sensor noise gives small changes; raising a limit never slows a move | ⬜ |
| B3 | **Limits hold at every instant**, not only at samples | No violation between control ticks | ⬜ |
| B4 | **Feasibility of braking**: from any state within limits, a stop within limits exists, with its distance | The emergency-stop guarantee | ⬜ |

### Stage C: many axes

| # | Problem | What gets proved | Status |
|---|---|---|---|
| C1 | Time synchronization of `n` axes (each finishes at the same time) | The slowest axis's `T*` is the optimal common time; with A5, every axis can meet it | ⬜ |
| C2 | Phase synchronization (straight-line motion in joint space) | Optimal common time for a straight-line path, and when it exists | ⬜ |

### Stage D: jerk limits (S-curves)

| # | Problem | What gets proved | Status |
|---|---|---|---|
| D1 | Velocity control with acceleration + jerk limits | The 3-phase S-curve is time-optimal | ⬜ |
| D2 | Position control, rest to rest, with jerk limits | The 7-phase S-curve is time-optimal (the core of Ruckig's problem) | ⬜ |
| D3 | General boundary states with jerk limits | Optimal, case by case: the hard part of real planners | ⬜ |

## Track 2: the code (Rattle)

| # | Milestone | Status |
|---|---|---|
| R0 | Build the Rattle compiler | ⏳ building |
| R1 | Velocity control (A1) in Rattle, from the spec alone, with phase 1 proofs | ⬜ |
| R2 | Float error: the computed `T*` is within a few ulps of the real optimum | ⬜ |
| R3 | Carry the Lean theorems into Rattle's logic (AnTT), so the proof chain is unbroken | ⬜ |
| R4 | Position control (A2–A5) in Rattle | ⬜ |
| R5 | A multi-axis planner (C1) in Rattle, compiled to a verified x86-64 binary | ⬜ |

## Track 3: tests against Ruckig

Every spec gets a comparison with Ruckig through its public API, on tens of thousands of cases, with exact
or 50-digit arithmetic for the reference values.

| Spec | Status |
|---|---|
| Velocity, 1 axis (A1) | ✅ every guarantee met in Ruckig's range; durations within 0.92 ulp |
| Position, rest to rest (A2) | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| Each later spec | ⬜ with it |

## Open questions

- **How far does Lean + Mathlib go before the proofs need new theory?** Stage D needs a form of Pontryagin's
  maximum principle for bang-bang control, which Mathlib doesn't have. Proving it for this class of problems
  could be a contribution of its own.
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's Lean-to-AnTT translator, or
  does each need a hand-written bridge?
- **How much of the work can an agent do on its own** once the spec is right? Each stage records how many
  iterations the proofs took.
