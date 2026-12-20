# Spec: blending through a corner, A → B → C

The path goes from `A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle
`θ ∈ (0, π)`. A blend goes from `A`, starting along `AB`, to `C`, arriving along `BC`, **without touching `B`**: the
motion never stops at the corner. The question is which blend is fastest, and the answer is proved.

## Two scenarios, one constraint each

The motion has speed `0 ≤ u ≤ v_max` (the path speed limit is always there) and heading `φ`. Exactly one blend
constraint applies:

1. **Blend radius `R`:** the path never turns tighter than radius `R`, so its curvature is `|φ'| / u ≤ 1 / R`. This is
   a constraint on the shape, whatever the speed.
2. **Turn rate `ω`:** the heading turns no faster than `ω`, so `|φ'| ≤ ω` (the angular velocity of the tool's direction).
   This is a constraint on the motion: going slower allows a tighter turn.

Why "radius" means a turning radius here: if it meant a zone of radius `r` around `B` that the blend must stay in,
with no limit on turning, there would be no fastest blend at all. Paths that turn ever more sharply get ever
closer to the chord across the zone, but never reach it, because the chord would turn instantly.

Both scenarios have the same structure: at full speed the smallest turning radius is

    ρ = R            (radius scenario)
    ρ = v_max / ω    (turn-rate scenario)

## The theorem: the fastest blend is arc – straight – arc

Coordinates: `B` at the origin, the bisector of the corner along the x-axis, `c = cos(θ/2)`, `s = sin(θ/2)`. `AB`
arrives with heading `−θ/2`, and `BC` leaves with heading `+θ/2`.

**Lower bound.** For every direction `ψ` with `|ψ| ≤ min(θ/2, π/2 − θ/2)`, every blend from `A` to `C` takes

    T ≥ ( ⟨C − A, (cos ψ, sin ψ)⟩ + ρ · (θ − sin(θ/2 − ψ) − sin(θ/2 + ψ)) ) / v_max

*Proof (calibration).* Let `k(x) = 1 − max(cos x, 0)` and `K' = k`. Pointwise,
`v_max ≥ u cos(φ − ψ) + ρ · k(φ − ψ) · φ'`, because `ρ |φ'| ≤ v_max` (turn rate) or `ρ |φ'| ≤ u` (radius), and
`cos x + k(x) ≤ 1`. Integrate over `[0, T]`: `∫ u cos(φ − ψ)` is the displacement along direction `ψ`, and
`∫ k(φ − ψ) φ'` is `K(θ/2 − ψ + 2πm) − K(−θ/2 − ψ)`, at least `θ − sin(θ/2 − ψ) − sin(θ/2 + ψ)` for every number
`m` of extra full turns. For `m ≥ 0` this follows from `K` increasing and `K(x) = x − sin x` on `[−π/2, π/2]`.
For `m < 0` the heading sweeps `[−π, −π/2]`, where `k = 1`, so the integral is at least `π/2`, which is more than the
target (at most `π − 2`). The condition on `ψ` keeps `θ/2 ± ψ` within `π/2`. Without it the clipped `k` falls below
`1 − cos`, and the bound fails: a numerical check found such cases.

**Achieved by the arc–straight–arc path at full speed:**
1. Turn on radius `ρ` from heading `−θ/2` to `ψ`.
2. Go straight with heading `ψ`.
3. Turn on radius `ρ` from `ψ` to `+θ/2`.

The heading `ψ` is the one for which the path reaches `C` exactly. Its time equals the lower bound for that `ψ`,
so no blend is faster. The path exists when `A` and `C` are far enough from `B` for the two arcs and a straight of
nonnegative length. For a symmetric corner (`|AB| = |BC| = L`), `ψ = 0` and the condition is `L ≥ ρ tan(θ/2)`.
The time is

    T* = ( 2 L c − 2 ρ s + ρ θ ) / v_max

**What it overturns.** The usual blend follows the lines and turns on a single arc tangent to both. It is fastest
only when the arc already starts at `A` (`L = ρ tan(θ/2)`). Otherwise turning early and crossing straight is strictly
faster, by `2 (1 − c)(L − ρ tan(θ/2)) / v_max`.

**Not touching `B`:** the arc–straight–arc path stays at distance `L s − ρ (1 − c) > 0` from `B` in the symmetric case.

## Status

- Proved in Lean, [`Trajectories.Blend`](../lean/Trajectories/Blend.lean): the lower bound for every allowed `ψ`
  (`lower_bound`), and for the symmetric corner the arc–straight–arc path is time-optimal in both scenarios
  (`radius_isLeast`, `turnRate_isLeast`).
- Checked numerically ([`tools/blend.py`](../tools/blend.py)): the distance from `B`, and the gain over the
  tangent arc.
- Proved for asymmetric corners too (`radius_isLeast2`, `turnRate_isLeast2`): the straight is the outer tangent of
  the turning circles centered at `O1 = A + ρ (s, c)` and `O2 = C + ρ (−s, c)`, of length `ℓ = |O2 − O1|` and
  direction `ψ`. The fastest time is `(ρ θ + ℓ) / v_max` whenever `|ψ| ≤ min(θ/2, π/2 − θ/2)`.
- Proved (`turnRate_short_isLeast`): in the turn-rate scenario, when `L ≤ (v_max/ω) tan(θ/2)` the turn doesn't fit
  at full speed. The fastest blend is then the single arc tangent at `A` and `C`, run at the constant speed
  `ω L / tan(θ/2)` that turns at exactly `ω`. It takes `θ / ω`, the least time any blend needs to turn by `θ`. At the
  threshold this equals the long-leg `T*`.
- Open: in the radius scenario with `L < R tan(θ/2)`, whether any blend exists. The turn can't be done at radius
  `R` within the legs, and slowing down doesn't help.
