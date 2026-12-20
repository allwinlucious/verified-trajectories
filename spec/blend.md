# Spec (draft): blending through a corner, A → B → C

**Status: problem formulation.** This file states the blend problem precisely enough to prove theorems about
it, and ranks the candidate theorems. Making "the optimal blend" well defined turns out to be most of the work:
some natural versions have no optimum at all.

## Setting

A path in the plane (or in joint space, where everything below holds in the plane of the corner) goes from
`A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle `θ ∈ (0, π)`. A
blend leaves segment `AB` before `B`, follows a curve, and joins segment `BC` after `B`, without passing
through `B`, so the motion never stops at the corner.

The motion is a curve `p(t)` with velocity `p'(t)`, speed `|p'(t)| ≤ v_max`, and heading `φ(t)` (the direction of
`p'`). Its curvature is `κ`, and its heading rate is `φ' = |p'| · κ`.

## Two ways to constrain the blend

1. **Blend radius `r`.** The blend starts where the path enters the ball of radius `r` around `B` and ends where
   it leaves it. Between those two points `P` (on `AB`) and `Q` (on `BC`), with `|PB| = |QB| = r`, the path stays
   inside the ball.
2. **Angular velocity `ω`.** The heading turns no faster than `ω`: `|φ'(t)| ≤ ω` at every instant.

## What "optimal" can mean, and when it exists

| Constraints | Optimal blend | Exists? |
|---|---|---|
| Radius `r`, speed limit only | The straight chord `PQ` is shortest, but it turns instantly (infinite heading rate). Smooth blends get arbitrarily close to it | **No**: an infimum, never reached |
| Radius `r` + a curvature bound `κ_max` | Shortest curve from `P` to `Q` with the tangents of `AB` and `BC` and curvature `≤ κ_max`, inside the ball | Yes, when `κ_max ≥ 1/R`, where `R = r / tan(θ/2)` is the radius of the arc tangent at `P` and `Q` |
| Angular velocity `ω` + speed limit | Full speed, turning at full rate `ω`: an arc of radius `v_max / ω` tangent to both lines | Yes (a Dubins-type problem) |
| Radius or `ω` + a lateral acceleration limit `v² κ ≤ a_max` | Speed and shape trade off: it can pay to slow into the corner | Yes, but a constant-speed arc is in general **not** optimal |

## Candidate theorems, from most to least provable

1. **Turning time.** Under `|φ'| ≤ ω`, any blend that turns the heading by `θ` takes at least `θ / ω`, whatever
   the speed. *Elementary; a good first Lean result.*
2. **The tangent arc fits the radius.** The arc of radius `R = r / tan(θ/2)`, tangent to `AB` at `P` and to `BC`
   at `Q`, has its center at distance `r / sin(θ/2)` from `B`, stays inside the ball of radius `r` around `B`,
   and misses `B` by `r · tan(θ/4) > 0`. *Elementary geometry.*
3. **Least curvature.** Among `C¹` curves from `P` to `Q` with the tangents of `AB` and `BC`, the maximum
   curvature is at least `1 / R`, with equality only for the tangent arc. *A Schur-type comparison argument;
   moderate.*
4. **Time-optimal under `ω` at bounded speed.** From `AB` to `BC`, the fastest motion under `|p'| ≤ v_max` and
   `|φ'| ≤ ω` runs at `v_max` along the arc of radius `v_max / ω` tangent to both lines, and its time follows.
   *Needs a Dubins-type argument for this special configuration; hard but within reach.*
5. **Time-optimal with a lateral acceleration limit.** *Needs optimal-control theory (a maximum principle)
   that Mathlib doesn't have. Research.*

The plan is to prove 1 to 3 first, then 4, and to state 5 as an open problem with numerical evidence.
