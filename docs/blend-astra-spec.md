# Spec: blending through a corner, A → B → C

The path goes from `A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle
`θ ∈ (0, π)`. A blend goes from `A`, along `AB`, to `C`, along `BC`, **without touching `B`**: the motion does not
go through the corner point. The goal is the **mathematically time-optimal blend** for each scenario below, proved
in Lean.

## The motion and its limits

The tool is a point moving in the plane. Each segment carries its own limits: `AB` has a velocity limit, an
acceleration limit and a jerk limit, and `BC` has its own. Inside the blend, the limits are the **stricter of the
two segments**:

    V = min(v_AB, v_BC)      A = min(a_AB, a_BC)      J = min(j_AB, j_BC)

The limits are on magnitudes in the plane (`|v| ≤ V`, `|a| ≤ A`, `|j| ≤ J`). The motion cruises at full speed `V`
along both segments: it is at speed `V`, heading along `AB`, at `A`, and at speed `V`, heading along `BC`, at `C`.

## Two scenarios

Exactly one blend constraint applies, never both.

1. **Blend radius `r`.** Inside the circle of radius `r` drawn around `B`, the path can be anything. Outside it,
   the path stays on `AB` and `BC`.
2. **Turn rate `ω`.** The tool has its own continuous orientation `φ`. Whenever the speed is positive,
   the velocity points along `φ`. At rest the tool may rotate, but its orientation cannot jump: the same
   `|φ'| ≤ ω` applies throughout, including while stopped. Turning in place through an angle `Δφ` therefore
   takes at least `|Δφ|/ω` when `ω > 0`. The clock keeps running during that turn.

## What to prove

- For each scenario, the time-optimal blend and its time: prove that no blend within the limits is faster.
- When the blend is too tight for the motion at full speed (for example a small radius `r`), the motion has to slow
  down before the blend. Prove the time-optimal motion in that case, or, if the exact optimum is out of reach,
  proved bounds on it.
- For turns of more than 120°, the goal is the path that completes the motion from `A` through the corner to `C`
  fastest. If above some angle it is faster to stop, the fastest motion stops.

State clearly which limits each theorem uses. If a theorem leaves a limit out (for example jerk), say so.
