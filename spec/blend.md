# Spec: blending through a corner, A → B → C

The path goes from `A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle
`θ ∈ (0, π)`. A blend replaces the sharp corner: the motion goes from `A` to `C` **without stopping at `B`**. The
question is which blend is fastest, and the answer is proved.

## The motion and its limits

The tool is a point moving in the plane. Each segment carries its own limits: `AB` has a speed limit, an
acceleration limit and a jerk limit, and `BC` has its own. Inside the blend, the limits are the **stricter of
the two segments**:

    V = min(v_AB, v_BC)      A = min(a_AB, a_BC)      (J = min(j_AB, j_BC), not used yet)

So at every point of the blend both segments' limits hold. The limits are on magnitudes in the plane: speed
`|v| ≤ V` and acceleration `|a| ≤ A`. On a straight segment these are the segment's own limits along the line.
On a curve the acceleration also has a sideways part, `u²/radius` at speed `u`, so a fast motion needs a wide
turn: at full speed the tightest turn has radius

    ρ = V² / A

In speed `u` and heading `φ`, `|a|² = u'² + (u φ')²`. The motion cruises at full speed along both segments: it
is at speed `V` at `A` and at `C`. If a segment's own speed limit is higher than `V`, the motion slows to `V` on
that segment before the blend, which is the same on every blend and is left out.

Jerk limits are not part of this spec yet. With a jerk limit, curvature must change continuously, the arcs
become clothoid-like curves, and closed forms are unlikely.

## Two scenarios

Exactly one blend constraint applies.

1. **Blend zone, radius `r`.** Inside the circle of radius `r` centered at `B` the path can be anything. Outside
   it, the path stays on `AB` and `BC`. The motion follows `AB` forward to the circle, at the point `P` at distance
   `r` from `B`, stays inside the circle, and leaves it at `Q` on `BC`, at distance `r` from `B`, then follows `BC`
   forward to `C`.
2. **Turn rate `ω`.** The heading turns no faster than `ω`, `|φ'| ≤ ω` (the angular velocity of the tool's
   direction). The path may leave the lines anywhere.

Coordinates: `B` at the origin, the bisector of the corner along the x-axis, `c = cos(θ/2)`, `s = sin(θ/2)`.
`AB` arrives with heading `−θ/2`, and `BC` leaves with heading `+θ/2`. Legs `L1 = |AB|`, `L2 = |BC|`.

## Scenario 1: the blend zone

### The fastest blend, when the turn fits the zone

**Theorem.** If `θ < 120°`, `r ≥ ρ tan(θ/2)` and both legs reach the circle (`L1, L2 ≥ r`), the fastest blend is: full speed along `AB` to `P`, a full-speed
arc of radius `ρ`, a straight along the bisector, a full-speed arc of radius `ρ` ending at `Q`, then full speed to `C`.
Its time is

    T* = (L1 + L2 − 2r + 2 r c) / V  +  (V / A) · (θ − 2 s)

**Proof (calibration in velocity space).** Units with `V = A = 1`; let `q = |v|` and `φ` the heading of `v` from the
bisector. On the legs, time is distance plus the time lost to slowing: `t_AB = (L1 − r) + ∫(1 − q)`. In the zone,
measured along the bisector `e`, `t_zone = 2 r c + ∫(1 − ⟨v, e⟩)`, because `Q − P = (2 r c, 0)`. So

    T = (L1 + L2 − 2r + 2 r c) + ∫_AB (1 − q) + ∫_zone (1 − ⟨v, e⟩) + ∫_BC (1 − q)

and the excess is a cost on the **velocity curve**. To bound it, use

    G(v) = q² (2 − q)² · K̃(φ)

where `K̃(φ) = φ − sin φ` for `|φ| ≤ θ/2`, constant from `θ/2` to `π/2` (and from `−π/2` to `−θ/2`), then linear on
`[π/2, π]` and `[−π, −π/2]`, to the same value at `±π`, so `G` is a function of `v`. It satisfies

- in the zone: `|∇G(v)| ≤ 1 − ⟨v, e⟩` everywhere in the disk `|v| ≤ 1`. In polar form this is
  `(4q(2−q)(1−q) K̃)² + (q(2−q)² K̃')² ≤ (1 − q cos φ)²`. Since `|a| ≤ 1`, `dG/dt ≤ 1 − ⟨v, e⟩`;
- on the legs, where the heading is fixed: `|∂G/∂q| = 4q(2−q)(1−q) |K̃| ≤ 1 − q`, because `K̃ ≤ K(π/3) < 1/4`.

Integrating, the excess is at least `G(v_C) − G(v_A) = G(u1) − G(u0) = 2 (θ/2 − s) = θ − 2s`. The full-speed path
meets this bound: its velocity runs along the unit circle from `u0` to `e` and on to `u1`, where `|∇G|` equals the
weight, and it waits at `e`, where the weight is 0, while it goes straight.

**How close to 120° the proof goes.** This `G` works for knees up to about 59.995°, so for `θ` up to about
119.99°. Right at the edge its margin vanishes, and a knee of `60° − 0.0003°` breaks it (a counterexample checked in
Lean). The Lean theorem takes `cos(θ/2) ≥ 0.51`, which is `θ ≤ 118.7°`, leaving room for a clean proof.

**The `θ < 120°` condition is sharp.** On the circle `|v| = 1` the weight is `1 − cos φ`. Moving inward by `δ` changes
the cost density by `δ (2 cos φ − 1)`, which is negative for `|φ| > 60°`. So for `θ > 120°`, slowing a little in
the middle of each arc is strictly faster, even when the zone is huge. Numerically (`tools/blend_ocp.py`), the
full-speed blend loses 0.9% of `V/A` at 165° and 1.45% at 170°, the same at every zone radius. In that regime the
optimal velocity curve leaves the circle: in velocity space the cost `(1 − ⟨v, e⟩)|dv|` has catenaries as
geodesics.

### Tight zones: slow down first

If `r < ρ tan(θ/2)`, a full-speed turn doesn't fit in the zone, and the motion must slow down before the corner. At `r = 0` the motion must stop at `B` and turn on the spot. Turning takes time even at rest, because the
heading is continuous, so the time is an infimum that no motion reaches. So `r > 0` throughout.

**Upper bound (the slow arc).** Brake on `AB` to the speed `q_b = sqrt(A r / tan(θ/2))`, turn on the single arc of
radius `q_b² / A = r / tan(θ/2)`, tangent to both lines at `P` and `Q`, and speed up on `BC`. With legs long
enough to brake and to speed up, `L1 − r, L2 − r ≥ (V² − q_b²)/(2A)`:

    T_slow = (L1 + L2 − 2r) / V + (V − q_b)² / (A V) + θ q_b / A

**Lower bound.** The calibration above holds for every motion, whatever `r`, and gives
`T ≥ (L1 + L2 − 2r + 2 r c)/V + (V/A)(θ − 2s)`. For tight zones it is weak. A second bound uses the zone's size:
in the zone the velocity must swing from `q0 u0` to `q1 u1`, which takes at least `|q1 u1 − q0 u0| / A`, while the
chord is only `2 r c` long. With the braking cost `(V − q)²/(2A)` on each leg, every motion has

    V·T ≥ L1 + L2 − 2r + 2rc + ((V − q0)² + (V − q1)²)/(2A) + max(Gpart, V |q1 u1 − q0 u0|/A − 2rc)

where `q0` and `q1` are its speeds at `P` and `Q`, and `Gpart = (V²/A)(h(q0/V) + h(q1/V))(θ/2 − s)`. Minimized over
`q0, q1`, this is 80–99% of the optimum's excess time for small zones (`r ≤ 0.1 V²/A`), and 48–70% near the fitting
radius.

**The true optimum, numerically.** It is faster than the slow arc, by up to 3.6% in the cases tried. It enters the
zone faster than `q_b`, keeps braking while it turns (the acceleration is always at its limit, split between
braking and turning), and reaches its lowest speed in the middle.

| θ | r (units `V²/A`) | optimum | slow arc | entry speed | lowest speed |
|---:|---:|---:|---:|---:|---:|
| 60° | 0.2 | 6.7676 | 6.7856 | 0.626 | 0.558 |
| 90° | 0.5 | 7.1798 | 7.1965 | 0.773 | 0.668 |
| 120° | 1.0 | 7.6409 | 7.6491 | 0.816 | 0.742 |
| 150° | 1.0 | 7.5522 | 7.5878 | 0.616 | 0.488 |

(Legs `L = r + 3`, times in `V/A`.) A closed form for this optimum is unlikely. Open: a lower bound for tight zones
that is close to it.

## Scenario 2: the turn rate

With speed `|v| ≤ V`, acceleration `|a| ≤ A` and turn rate `|φ'| ≤ ω`, the tightest full-speed turn has radius

    ρ = max(V / ω, V² / A)

**Theorem.** For long enough legs, the fastest blend is arc – straight – arc at full speed with radius `ρ`. The
straight is the outer tangent of the turning circles at `A` and `C`, with direction `ψ`, and the time is
`(ρ θ + ℓ) / V`, where `ℓ` is the straight's length. For the symmetric corner, `T* = (2 L c − 2 ρ s + ρ θ) / V`.

- **If the turn rate binds** (`V/ω ≥ V²/A`): the earlier calibration with `K(x) = ∫ 1 − max(cos, 0)`, valid when
  `|ψ| ≤ min(θ/2, π/2 − θ/2)`. The acceleration limit only removes motions, and the optimal blend turns at `ω`
  with sideways acceleration `V ω ≤ A`, so the earlier proof carries over.
- **If the acceleration binds** (`V²/A > V/ω`): the velocity calibration above along direction `ψ`, with knees at
  `θ/2 − ψ` and `θ/2 + ψ`. It holds when both are below 60°. The turn-rate limit only removes motions, and the optimal
  blend turns at rate `A/V ≤ ω`.

**Short legs, turn rate binding** (proved earlier, `turnRate_short_isLeast`): when `L ≤ (V/ω) tan(θ/2)` the blend is
the single arc tangent at `A` and `C`, at the constant speed `ω L / tan(θ/2)`, in time `θ / ω`.

## The earlier result: a minimum turning radius

Before this spec settled on the zone, scenario 1 was a minimum turning radius `R`: `|φ'| ≤ u / R`, with no
acceleration limit. The same arc–straight–arc shape is optimal there (`radius_isLeast`, `radius_isLeast2`). It
stays proved, but it is not one of the two scenarios.

## Status

- Proved in Lean, [`Trajectories.Blend`](../lean/Trajectories/Blend.lean): speed limit with a turn-rate limit,
  long and short legs, and the turning-radius version.
- To prove: the zone theorem, the zone lower bound for every `r`, the slow arc's membership (an upper bound),
  and scenario 2 with the acceleration limit.
- Checked numerically: [`tools/blend_ocp.py`](../tools/blend_ocp.py) solves the minimum-time problem directly
  (CasADi and IPOPT), and [`tools/blend_calib.py`](../tools/blend_calib.py) checks the calibration's inequalities
  on a fine grid for every pair of knees below 60°.
- Open: the exact optimum for tight zones and for `θ > 120°`, and jerk limits.
