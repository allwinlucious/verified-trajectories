# Spec: blending through a corner, A → B → C

The path goes from `A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle
`θ ∈ (0, π)`. A blend replaces the sharp corner: the motion goes from `A` to `C` **without stopping at `B`**. The
question is which blend is fastest, and the answer is proved.

## The motion and its limits

The tool is a point moving in the plane. Each segment carries its own limits: `AB` has a speed limit, an
acceleration limit and a jerk limit, and `BC` has its own. Inside the blend, the limits are the **stricter of
the two segments**:

    V = min(v_AB, v_BC)      A = min(a_AB, a_BC)      J = min(j_AB, j_BC)

So at every point of the blend both segments' limits hold. The limits are on magnitudes in the plane: speed
`|v| ≤ V`, acceleration `|a| ≤ A` and jerk `|j| ≤ J`. **The jerk limit applies everywhere**: on the legs, in the
blend, and across every join between them. On a straight segment these are the segment's own limits along the line.
On a curve the acceleration also has a sideways part, `u²/radius` at speed `u`, so a fast motion needs a wide
turn: at full speed the tightest turn has radius

    ρ = V² / A

In speed `u` and heading `φ`, `|a|² = u'² + (u φ')²`. The motion cruises at full speed along both segments: it
is at speed `V` at `A` and at `C`. If a segment's own speed limit is higher than `V`, the motion slows to `V` on
that segment before the blend, which is the same on every blend and is left out.

Because jerk is limited, acceleration is continuous: a motion can't switch its sideways acceleration on at the
start of a turn, so curvature builds up gradually (clothoid-like entries). The motion cruises with zero
acceleration at `A` and `C`.

**What the results below cover.** Every jerk-limited motion is also a motion with only the speed and acceleration
limits. So any lower bound proved without the jerk limit is a lower bound for the real problem. An optimum proved
without it (the full-speed arcs below switch acceleration on instantly) is not attainable, but it is the limit as
`J → ∞`. Results proved without `J` say so.

## Two scenarios

Exactly one blend constraint applies.

1. **Blend zone, radius `r`.** Inside the circle of radius `r` centered at `B` the path can be anything. Outside
   it, the path stays on `AB` and `BC`. The motion follows `AB` forward to the circle, at the point `P` at distance
   `r` from `B`, stays inside the circle, and leaves it at `Q` on `BC`, at distance `r` from `B`, then follows `BC`
   forward to `C`.
2. **Turn rate `ω`.** The heading turns no faster than `ω`, `|φ'| ≤ ω` (the angular velocity of the tool's
   direction). The path may leave the lines anywhere.

   The heading `φ` is the tool's own orientation, and it moves along the path: while the tool moves, `φ` is the
   direction of motion. It is continuous and obeys `|φ'| ≤ ω` at all times, **including at rest**, so turning on the
   spot costs time: at least `Δφ / ω`. A stop therefore never buys a free change of direction. (Under the other
   reading, where a stopped point can leave in any direction instantly, a stop can beat every rolling blend when `ω`
   is small; an independent attempt proved such a 150° example. That is not this spec's model.)

Coordinates: `B` at the origin, the bisector of the corner along the x-axis, `c = cos(θ/2)`, `s = sin(θ/2)`.
`AB` arrives with heading `−θ/2`, and `BC` leaves with heading `+θ/2`. Legs `L1 = |AB|`, `L2 = |BC|`.

## Scenario 1: the blend zone

### The fastest blend, when the turn fits the zone

**Theorem.** If `θ ≤ 120°`, `r ≥ ρ tan(θ/2)` and both legs reach the circle (`L1, L2 ≥ r`), the fastest blend is: full speed along `AB` to `P`, a full-speed
arc of radius `ρ`, a straight along the bisector, a full-speed arc of radius `ρ` ending at `Q`, then full speed to `C`.
Its time is

    T* = (L1 + L2 − 2r + 2 r c) / V  +  (V / A) · (θ − 2 s)

**Proof (calibration in velocity space).** Units with `V = A = 1`; let `q = |v|` and `φ` the heading of `v` from the
bisector. On the legs, time is distance plus the time lost to slowing: `t_AB = (L1 − r) + ∫(1 − q)`. In the zone,
measured along the bisector `e`, `t_zone = 2 r c + ∫(1 − ⟨v, e⟩)`, because `Q − P = (2 r c, 0)`. So

    T = (L1 + L2 − 2r + 2 r c) + ∫_AB (1 − q) + ∫_zone (1 − ⟨v, e⟩) + ∫_BC (1 − q)

and the excess is a cost on the **velocity curve**. To bound it, use

    G(v) = q² (2 − q)² · K̃(φ) + q² (1 − q)² · M̃(φ)

where `K(φ) = φ − sin φ` and `M(φ) = K(φ) (cos φ − 1/2)`. Each of `K̃`, `M̃` equals `K`, `M` for `|φ| ≤ θ/2`, is
constant from `θ/2` to `π/2` (and from `−π/2` to `−θ/2`), then linear on `[π/2, π]` and `[−π, −π/2]`, to the same value
at `±π`, so `G` is a function of `v`. It satisfies

- in the zone: `|∇G(v)| ≤ 1 − ⟨v, e⟩` everywhere in the disk `|v| ≤ 1`. In polar form this is
  `(4q(2−q)(1−q) K̃ + 2q(1−q)(1−2q) M̃)² + (q(2−q)² K̃' + q(1−q)² M̃')² ≤ (1 − q cos φ)²`.
  Since `|a| ≤ 1`, `dG/dt ≤ 1 − ⟨v, e⟩`;
- on the legs, where the heading is fixed: `|∂G/∂q| ≤ 1 − q`, because `|K̃| ≤ 1/5` and
  `|M̃| ≤ 1/10`.

Integrating, the excess is at least `G(v_C) − G(v_A) = G(u1) − G(u0)`. At `q = 1` the second term vanishes, and at
rest both do, so this is `2 (θ/2 − s) = θ − 2s`. (At the points `P` and `Q`, where the speed is free, the second term
is nonnegative and only helps.) The full-speed path meets the bound: its velocity runs along the unit circle from `u0`
to `e` and on to `u1`, where `|∇G|` equals the weight, and it waits at `e`, where the weight is 0, while it goes
straight.

**Why the second term.** With `G = q² (2 − q)² K̃` alone, the inequality has no margin left at knees of 60° and fails
just below them (at about `60° − 0.0003°`), so that function cannot give the theorem up to 120°. The second term is
zero at rest and on the speed circle, with zero slope in `q` there, so it changes neither the value of the bound nor
the equality case. It falls with `φ` near 60°, which buys the margin. The inequality then holds for all knees up to
60° inclusive: with `k = 1 − cos φ ∈ [0, 1/2]`, the Lean proof uses `K ≤ 0.385 k` and `K sin φ ≥ 0.4 k²`, which leave
a polynomial inequality in `q` and `k`, written as a sum of nonnegative terms.

**The `θ ≤ 120°` condition is sharp.** On the circle `|v| = 1` the weight is `1 − cos φ`. Moving inward by `δ` changes
the cost density by `δ (2 cos φ − 1)`, which is negative for `|φ| > 60°`. So for `θ > 120°`, slowing a little in
the middle of each arc is strictly faster, however large the zone, once it has room for the slowdown,
`(V²/A)(θ/2) ≤ r·min(cos(θ/2), sin(θ/2))`, with `L1, L2 ≥ r` (`BlendSharp.zone_not_optimal`; both directions
together are `zone_isLeast_iff_le_two_pi_div_three`). Numerically (the removed blend script, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`), the
full-speed blend loses 0.9% of `V/A` at 165° and 1.45% at 170°, the same at every zone radius. In that regime the
optimal velocity curve leaves the circle: in velocity space the cost `(1 − ⟨v, e⟩)|dv|` has catenaries as
geodesics.

### The fastest blend above 120°

Computed, not proved: for `θ > 120°` the fastest blend through a zone the turn fits in still crosses at full speed along
the bisector, but it slows down for the start and end of the turn. In velocity space (units `V = A = 1`):

1. Brake on `AB` to speed `q0`.
2. Follow the catenary `1 − v_x = C cosh((v_y − y0)/C)` from `q0 u0` until it touches the full-speed circle
   tangentially at angle `φ1` from the bisector (`φ1 < 60°`, where the circle is again the cheapest path).
3. Follow the circle to full speed along the bisector, go straight, and mirror steps 1–2 onto `BC`.

The acceleration is at its limit throughout the turn, split between braking and turning. Four equations fix
`(q0, φ1, C, y0)`: the catenary passes through `q0 u0`, touches the circle at `φ1` (point and slope), and the start
meets the transversality condition for the braking cost, `(1 − q0 c) ⟨t, u0⟩ = −(1 − q0)` with `t` the catenary's
unit tangent. The cost along a catenary integrates in closed form, `∫ w ds = C [η/2 + (C/4) sinh(2η/C)]`, so the
extra time `(V/A) D(θ)` is

| θ | D, fastest | D, full speed | saved | `q0` | `φ1` |
|---:|---:|---:|---:|---:|---:|
| 130° | 0.456306 | 0.456312 | 6.7e-6 | 0.9988 | 55.4° |
| 140° | 0.563886 | 0.564076 | 1.9e-4 | 0.9920 | 51.1° |
| 150° | 0.684817 | 0.686142 | 1.3e-3 | 0.9760 | 46.9° |
| 165° | 0.887784 | 0.896904 | 9.1e-3 | 0.9301 | 40.7° |
| 178° | 1.077024 | 1.106991 | 3.0e-2 | 0.8663 | 35.4° |

(the removed blend script, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`). Two independent computations agree: the shortest path in
velocity space on a grid, and the direct minimum-time solution of the whole motion (both by removed scripts, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`). The
catenary values are below both by about 1e-4, their discretization error.

**Stopping is not faster.** Stopping at `B` is an allowed blend, so the optimum is never slower than it, and the computed
optimum is strictly faster: the natural stop-and-go plan costs `1 + θ/2 − sin(θ/2)`, more than the computed `D(θ)` at
every angle, and that optimum never slows below 0.86 `V`, even at 178°. Only as the zone shrinks to a point does the fastest blend tend to
a stop.

Not proved: optimality of the catenary blend needs a calibration built from the field of catenaries, which has no
known closed form. The lower bound `zone_lower_bound` is proved only for `θ ≤ 120°`.

### Tight zones: slow down first

If `r < ρ tan(θ/2)`, the full-speed blend of the theorem above does not fit in the zone. That every motion must then slow
down is not proved up to that radius, and a full-speed path that loops inside the zone is not ruled out. It is proved in a
smaller zone: when `r < V² sin²(θ/2) / (2A (1 + sin(θ/2)))`, every jerk-limited motion is already below full speed before
it first enters the zone (`BlendAstra.tight_disk_slows`, legs longer than `r`). At `r = 0` the motion must stop at `B` and turn on the spot. Turning takes time even at rest, because the
heading is continuous, so the time is an infimum that no motion reaches. So `r > 0` throughout.

**Upper bound (the slow arc).** Brake on `AB` to the speed `q_b = sqrt(A r / tan(θ/2))`, turn on the single arc of
radius `q_b² / A = r / tan(θ/2)`, tangent to both lines at `P` and `Q`, and speed up on `BC`. With legs long
enough to brake and to speed up, `L1 − r, L2 − r ≥ (V² − q_b²)/(2A)`:

    T_slow = (L1 + L2 − 2r) / V + (V − q_b)² / (A V) + θ q_b / A

**Lower bound**, proved for `θ ≤ 120°`. The calibration above holds for every motion, whatever `r`, and gives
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
  `θ/2 − ψ` and `θ/2 + ψ`. It holds when both are at most 60°. The turn-rate limit only removes motions, and the optimal
  blend turns at rate `A/V ≤ ω`.

**Short legs, turn rate binding** (proved earlier, `turnRate_short_isLeast`): when `L ≤ (V/ω) tan(θ/2)` the blend is
the single arc tangent at `A` and `C`, at the constant speed `ω L / tan(θ/2)`, in time `θ / ω`.

## The earlier result: a minimum turning radius

Before this spec settled on the zone, scenario 1 was a minimum turning radius `R`: `|φ'| ≤ u / R`, with no
acceleration limit. The same arc–straight–arc shape is optimal there (`radius_isLeast`, `radius_isLeast2`). It
stays proved, but it is not one of the two scenarios.

## Accepted input range and errors (not yet implemented)

The proved results over the reals hold for any positive limits `V, A, J, ω` and finite geometry. A
future solver accepts those positive limits in `[L_LO, 1e9)` with `L_LO = 1e-6` (kept because the
finite-arithmetic proofs will need bounded reciprocals and ratios; the real proofs need only
positivity), finite leg lengths, zone radius, and heading/turn-rate data with `r > 0` in the zone
scenario, and trajectory durations at most `7e3 s`. Non-finite or out-of-range inputs, non-positive
limits, or `r ≤ 0` in the zone scenario are `ErrorInvalidInput`; a valid case whose least duration
exceeds `7e3 s` is `ErrorTrajectoryDuration`.

**Range and accuracy status.** A future solver follows the same relative/ulp-floored accuracy rule as
the other specs (fixed absolute decimals that binary64 cannot hold at `1e9` are replaced; see
`docs/wide-limit-bounds.md`). No blend solver or binary exists yet; the seven one-axis binaries already accept this
range. The Lean results and the
numerical tools in `tools/` work in their stated units over the reals.

## Status

- Proved in Lean, [`Trajectories.Blend`](../lean/Trajectories/Blends/Blend.lean): speed limit with a turn-rate limit,
  long and short legs, and the turning-radius version.
- Proved in Lean, [`Trajectories.BlendZone`](../lean/Trajectories/Blends/BlendZone.lean), for `cos(θ/2) ≥ 1/2`
  (`θ ≤ 120°`) where an angle condition applies:
  - `calibration_inequality`: the velocity-space calibration's two inequalities.
  - `zone_lower_bound`: every zone blend takes at least `T*`, for every `r ≥ 0`.
  - `zone_isLeast`: when the turn fits the zone, `T*` is the least time; the witness stays inside the circle.
  - `zone_isLeast_iff_le_two_pi_div_three` (in `BlendSharp`): when the zone also has room for the slowdown
    (`(V²/A)(θ/2) ≤ r·min(cos(θ/2), sin(θ/2))`), `T*` is the least time exactly when `θ ≤ 120°`.
  - `slowArc_mem`: the slow arc is an allowed blend, an upper bound for tight zones (any `θ < π`, `r > 0`).
  - `zone_lower_bound_tight`: the zone-size lower bound for tight zones.
  - `turnAccel_isLeast`, `turnAccel_isLeast2`: scenario 2 with the acceleration limit, symmetric and asymmetric,
    with `ρ = max(V/ω, V²/A)`. When the turn rate binds, any `θ < π`.
- Checked numerically (removed blend scripts, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`): the minimum-time problem was solved directly
  (CasADi and IPOPT), and the calibration's inequalities were checked
  on a fine grid for every pair of knees up to 60°.
- Proved in Lean with the jerk limit, [`Trajectories.BlendJerk`](../lean/Trajectories/Blends/BlendJerk.lean), in the general
  model of [`BlendAstra`](../lean/Trajectories/Blends/BlendAstra.lean) (Cartesian motion with speed, acceleration and jerk
  limits; a zone that allows revisits, reversals and stops; a heading that is rate-limited even at rest):
  - `jerkZone_lower`: for `θ ≤ 120°` and `r ≤ L1, L2`, every jerk-limited zone blend takes at least `zoneTime`, the
    full-speed time without the jerk limit (the speed-and-acceleration optimum when the turn fits the zone). The proof is the velocity-space calibration, which depends only on the velocity, so revisits don't matter.
  - `jerkZone_bracket`: the largest of that bound and two from `BlendAstra` (the zone-size bound and the time to
    reverse the sideways velocity under the jerk limit).
  - `jerkRate_lower`, `jerkRate_lower2`, `jerkRate_bracket`: the same for the turn-rate scenario, via a bridge
    from the Cartesian model with a heading to the speed-and-heading model, plus `θ/ω ≤ T`. `jerkRate_lower` needs equal
    legs and `V/ω ≥ V²/A` or `θ ≤ 120°`; `jerkRate_lower2`, its own condition on the direction of the straight.
- Proved in Lean, the upper bound with the jerk limit, [`Trajectories.BlendJerkUpper`](../lean/Trajectories/Blends/BlendJerkUpper.lean):
  - `jerkZone_upper`: a blend that never slows down is feasible. It runs at speed `V` throughout, and in each
    half-turn its turn rate rises linearly from 0 to `A/V` at slope `k = √((J/V)² − (A/V)⁴)`, holds, and falls back,
    so `|a| ≤ A` and `|j| = V√(w'² + w⁴) ≤ J`. Hypotheses: `J > A²/V`, the half-turn reaches the cap
    (`(A/V)·τ ≤ θ/2`, `τ = (A/V)/k`), the zone has room, `V·(θ/(2A/V) + τ) < r cos(θ/2)`, and `r ≤ L1, L2`.
  - `jerkZone_bracket2`: under the hypotheses of `jerkZone_upper` and `θ ≤ 120°`, the infimum of the times lies in
    `[zoneTime, zoneTime + E]`, and some blend takes `zoneTime + E`. That some blend takes the infimum is not proved.
  - `jerk_gap_le`: `E ≤ τ(1 − cos(θ/2))`; for `J ≥ 2A²/V` that is at most `(2A/J)(1 − cos(θ/2))`.
  - `jerkRate_upper`, `jerkRate_bracket2`: the same for the turn-rate scenario, with `ρ = max(V/ω, V²/A)`.
- Independent attempt ([`docs/blend-astra.md`](../docs/blend-astra.md)): exact jerk-limited optima for a family with
  matched legs, proved slowdown before a tight zone, jerk-limited constructions (upper bounds), and `T ≥ θ/ω` for every
  turn-rate trip, stops included.
- Numerically (removed blend script, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`): with the jerk limit, the optimum in a big zone
  still runs at full speed, and it is slower than `zoneTime` by about `0.1–0.3 · A/J` (at 60°–90°), so the proved
  lower bound is tight as `J → ∞`. The full-speed construction with the turn rate raised as fast as the jerk limit
  allows (`V√(w'² + w⁴) = J`) matches the numerical optimum to
  within the solver's discretization error at every `J` tried, so it is very likely the exact optimum. The linear
  ramps of `jerkZone_upper` cost about 3 % more extra time.
- Proved in Lean, [`Trajectories.BlendSharp`](../lean/Trajectories/Blends/BlendSharp.lean): `zone_not_optimal`, for
  `120° < θ < 180°` and `(V²/A)(θ/2) ≤ r·min(cos(θ/2), sin(θ/2))`, `r ≤ L1, L2`, some allowed trip is strictly faster
  than `zoneTime` (a mirrored polynomial inward bump on the arc beyond 60°). So the 120° threshold is exact.
- Computed, not proved: the fastest blend above 120° (catenaries), by a removed blend script (in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`).
- Open: a proof that the full-speed construction is the exact jerk-limited optimum (the real problem; proved to within
  `τ(1 − cos(θ/2))` under the hypotheses above); the exact optimum for tight zones; a proof of the catenary blend's optimality above 120°. The speed-and-acceleration results above are its lower bounds and its `J → ∞` limit.
