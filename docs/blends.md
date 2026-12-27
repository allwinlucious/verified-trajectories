# Blending through a corner, A → B → C

The path goes from `A` to `B`, then from `B` to `C`. The corner at `B` turns the direction of motion by an angle
`θ ∈ (0, π)`. A blend replaces the sharp corner: the motion goes from `A` to `C` **without stopping at `B`**. The
question is which blend is fastest. This page has the model, the proofs in words, what is only computed, what is open, and
an inventory of the lemmas. The library plans no blends: no program and
no contract here is about them. The results are about real numbers, for any positive limits `V, A, J, ω`.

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
   is small. That is not the model here.) [The model with a jerk limit](#the-model-with-a-jerk-limit) says what follows for stops.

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
together are `zone_isLeast_iff_le_two_pi_div_three`). Numerically, the
full-speed blend loses 0.9% of `V/A` at 165° and 1.45% at 170°, the same at every zone radius. In that regime the
optimal velocity curve leaves the circle: in velocity space the cost `(1 − ⟨v, e⟩)|dv|` has catenaries as
geodesics.

### The fastest blend above 120°

[Computed, not proved](#what-is-computed-only): for `θ > 120°` the fastest blend through a zone the turn fits in still crosses at full speed along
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

Two independent computations agree: the shortest path in
velocity space on a grid, and the direct minimum-time solution of the whole motion. The
catenary values are below both by about 1e-4, their discretization error.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-above-120-dark.png">
  <img src="media/blend-above-120-light.png" width="900" alt="Left: speed through the turn against the direction of motion for corners of 150, 165 and 178 degrees; each dips below full speed near the ends, to about 0.976, 0.926 and 0.857 V. Right: time saved over the full-speed blend, zero at 120 degrees and rising to 0.03 V/A at 178 degrees">
</picture>

**Stopping is not faster.** Stopping at `B` is an allowed blend, so the optimum is never slower than it, and the computed
optimum is strictly faster: the natural stop-and-go plan costs `1 + θ/2 − sin(θ/2)`, more than the computed `D(θ)` at
every angle, and that optimum never slows below 0.86 `V`, even at 178°. Only as the zone shrinks to a point does the fastest blend tend to
a stop.

Not proved: optimality of the catenary blend needs a calibration built from the field of catenaries, which has no
known closed form. An argument in velocity space alone can reach about 172° at most; closer to 180° the proof has to use positions too. The lower bound `zone_lower_bound` is proved only for `θ ≤ 120°`.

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

(Legs `L = r + 3`, times in `V/A`.) A closed form for this optimum is unlikely.

## Scenario 2: the turn rate

With speed `|v| ≤ V`, acceleration `|a| ≤ A` and turn rate `|φ'| ≤ ω`, the tightest full-speed turn has radius

    ρ = max(V / ω, V² / A)

**Theorem.** For long enough legs, the fastest blend is arc – straight – arc at full speed with radius `ρ`. The
straight is the outer tangent of the turning circles at `A` and `C`, with direction `ψ`, and the time is
`(ρ θ + ℓ) / V`, where `ℓ` is the straight's length. For the symmetric corner, `T* = (2 L c − 2 ρ s + ρ θ) / V`.

- **If the turn rate binds** (`V/ω ≥ V²/A`): the calibration of [a minimum turning radius](#a-minimum-turning-radius) with `K(x) = ∫ 1 − max(cos, 0)`, valid when
  `|ψ| ≤ min(θ/2, π/2 − θ/2)`. The acceleration limit only removes motions, and the optimal blend turns at `ω`
  with sideways acceleration `V ω ≤ A`, so that proof carries over.
- **If the acceleration binds** (`V²/A > V/ω`): the velocity calibration above along direction `ψ`, with knees at
  `θ/2 − ψ` and `θ/2 + ψ`. It holds when both are at most 60°. The turn-rate limit only removes motions, and the optimal
  blend turns at rate `A/V ≤ ω`.

**Short legs, turn rate binding** (`turnRate_short_isLeast`): when `L ≤ (V/ω) tan(θ/2)` the blend is
the single arc tangent at `A` and `C`, at the constant speed `ω L / tan(θ/2)`, in time `θ / ω`.

## A minimum turning radius

With a minimum turning radius `R` in place of a zone, `|φ'| ≤ u / R`, and no acceleration limit, the same arc–straight–arc
shape is optimal (`radius_isLeast`, `radius_isLeast2`). It is not one of the two scenarios. A single arc tangent to both
lines is **not** fastest where the legs are longer than the turn needs. The theorems are for legs `L ≥ ρ tan(θ/2)` with `ρ` the
tightest radius; `…2` is for legs of different lengths, which also need the straight's direction `ψ` to have
`|ψ| ≤ min(θ/2, π/2 − θ/2)`.

The lower bound for every blend is a calibration, `v_max ≥ u cos(φ − ψ) + ρ k(φ − ψ) φ'`, integrated over the motion. It
needs no analysis beyond the fundamental theorem of calculus, and it also covers blends that loop.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-dark.gif">
  <img src="media/blend-light.gif" width="700" alt="Animation: two dots go from A to C past corner B at the same speed and the same tightest turning radius; the one on the usual tangent arc arrives at 3.18 s, the one turning early and crossing straight at 2.22 s">
</picture>

## What is proved in Lean

Each result is a theorem in [`lean/Trajectories/Blends/`](../lean/Trajectories/Blends/).

- [`Trajectories.Blend`](../lean/Trajectories/Blends/Blend.lean): speed limit with a turn-rate limit,
  long and short legs (`turnRate_isLeast`, `turnRate_isLeast2`, `turnRate_short_isLeast`), and the turning-radius version.
- [`Trajectories.BlendZone`](../lean/Trajectories/Blends/BlendZone.lean), for `cos(θ/2) ≥ 1/2`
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
- With the jerk limit, [`Trajectories.BlendJerk`](../lean/Trajectories/Blends/BlendJerk.lean), in the general
  model of [`BlendAstra`](../lean/Trajectories/Blends/BlendAstra.lean) (Cartesian motion with speed, acceleration and jerk
  limits; a zone that allows revisits, reversals and stops; a heading that is rate-limited even at rest):
  - `jerkZone_lower`: for `θ ≤ 120°` and `r ≤ L1, L2`, every jerk-limited zone blend takes at least `zoneTime`, the
    full-speed time without the jerk limit (the speed-and-acceleration optimum when the turn fits the zone). The proof is the velocity-space calibration, which depends only on the velocity, so revisits don't matter.
  - `jerkZone_bracket`: the largest of that bound and two from `BlendAstra` (the zone-size bound and the time to
    reverse the sideways velocity under the jerk limit).
  - `jerkRate_lower`, `jerkRate_lower2`, `jerkRate_bracket`: the same for the turn-rate scenario, via a bridge
    from the Cartesian model with a heading to the speed-and-heading model, plus `θ/ω ≤ T`. `jerkRate_lower` needs equal
    legs and `V/ω ≥ V²/A` or `θ ≤ 120°`; `jerkRate_lower2`, its own condition on the direction of the straight.
- The upper bound with the jerk limit, [`Trajectories.BlendJerkUpper`](../lean/Trajectories/Blends/BlendJerkUpper.lean):
  - `jerkZone_upper`: a blend that never slows down is feasible. It runs at speed `V` throughout, and in each
    half-turn its turn rate rises linearly from 0 to `A/V` at slope `k = √((J/V)² − (A/V)⁴)`, holds, and falls back,
    so `|a| ≤ A` and `|j| = V√(w'² + w⁴) ≤ J`. Hypotheses: `J > A²/V`, the half-turn reaches the cap
    (`(A/V)·τ ≤ θ/2`, `τ = (A/V)/k`), the zone has room, `V·(θ/(2A/V) + τ) < r cos(θ/2)`, and `r ≤ L1, L2`.
  - `jerkZone_bracket2`: under the hypotheses of `jerkZone_upper` and `θ ≤ 120°`, the infimum of the times lies in
    `[zoneTime, zoneTime + E]`, and some blend takes `zoneTime + E`. That some blend takes the infimum is not proved.
  - `jerk_gap_le`: `E ≤ τ(1 − cos(θ/2))`; for `J ≥ 2A²/V` that is at most `(2A/J)(1 − cos(θ/2))`.
  - `jerkRate_upper`, `jerkRate_bracket2`: the same for the turn-rate scenario, with `ρ = max(V/ω, V²/A)`.
- [`Trajectories.BlendAstra`](../lean/Trajectories/Blends/BlendAstra.lean), the files `BlendAstra*.lean`: exact jerk-limited optima for a family with
  matched legs, slowdown before a tight zone, jerk-limited constructions (upper bounds), and `T ≥ θ/ω` for every
  turn-rate trip, stops included. The next sections have [their statements](#the-model-with-a-jerk-limit).
- [`Trajectories.BlendSharp`](../lean/Trajectories/Blends/BlendSharp.lean): `zone_not_optimal`, for
  `120° < θ < 180°` and `(V²/A)(θ/2) ≤ r·min(cos(θ/2), sin(θ/2))`, `r ≤ L1, L2`, some allowed trip is strictly faster
  than `zoneTime` (a mirrored polynomial inward bump on the arc beyond 60°). So the 120° threshold is exact.

## The model with a jerk limit

This section and those up to [the examples](#examples-with-numbers-proved) are about `Trajectories.BlendAstra`: `lean/Trajectories/Blends/BlendAstra*.lean`, 40 theorems.
`Trajectories.lean` imports the base module and the examples, which import the rest. They have an exact optimum for a family in
**each** scenario, and necessary and sufficient conditions for attaining that particular lower bound. The general
optimal-control problem is not solved. For tighter disks there are two-sided time bounds, a first-contact speed bound and a proof
of slowdown strictly outside the disk. For the rate scenario there are rolling and stopped constructions, both with a continuous,
rate-limited tool orientation. The disk is the blend zone.

Write `L = |AB|`, `M = |BC|`, `c = cos(θ/2)`, `s = sin(θ/2)`. In the chosen
coordinates B is the origin. `Trip` prescribes positions `(-Lc,Ls)` and
`(Mc,Ms)` and velocities `(Vc,-Vs)` and `(Vc,Vs)`. `Angle` means
`c,s > 0` and `c²+s²=1`. `angle_of_turn` proves these properties for
`0 < θ < π`. The coordinates are a choice of frame, not equal-length or
symmetry requirements on competitors.

* `V,A,J` are the positive effective limits, i.e. supply the three minima
  above. `Safe` uses them throughout the timed motion, including
  braking on the straight portions. If larger segment-specific limits are
  allowed there, the constructions are still feasible, but the lower
  bounds need the stated caps on the intervals to which they are applied.
* `Kinematics` requires continuous velocity and acceleration and both
  integral equations on **every** subinterval. Acceleration is zero at
  both ends. This models a jerk-limited join to straight constant-velocity
  cruise before A and after C, as in `Jerk1D`. If only instantaneous
  endpoint velocities are prescribed, zero endpoint accelerations are an
  **extra hypothesis** for the jerk-based lower bound and rigidity.
* `Safe` uses squared Euclidean norms of velocity, acceleration and
  acceleration differences, the last bounded by `J²|t-u|²`. Thus jerk is
  bounded in the Lipschitz sense, allowing switches, not jumps in
  acceleration. `Safe` explicitly excludes `(0,0)` at every time.
  `times` is the set of durations admitting a safe trip with the supplied
  constraint. `IsLeast` includes both feasibility and comparison against
  every such trip, not just the candidate family.
* `Disk` is the union of the closed disk and the two **finite** segments.
  It is not the `Blend.Radius` curvature constraint. There is no
  simple-curve, single-visit or monotone-progress hypothesis.
* `Turn θ c s` pairs the Cartesian data with `0<θ<π` and the specified
  cosine and sine. `Rate θ ω T p` requires witnesses `φ, φ', speed`
  satisfying `Heading`: orientation continuous on `[0,T]`, right derivative
  `φ'` with `|φ'|≤ω` on `(0,T)`, nonnegative speed and velocity
  `speed·(cos φ,sin φ)` everywhere, `φ(0)=−θ/2` and `φ(T)=θ/2+2πm`
  for an integer m. There is no exception at rest. `rolling` means
  strictly positive squared speed everywhere; `Stopped` means both
  components vanish at some time. A disk constraint is never required
  in a rate theorem or conversely.

The statements below assume these conventions unless explicitly relaxed.
For lower bounds the limits actually used are listed, even when `Safe` carries
more fields. All planar feasibility certificates check V, A, J and avoidance.

## The exact time and when it is attainable

Let `F(D,A,J) = Jerk1D.tStar D A J` for a nonnegative change D:

* `2√(D/J)` if `D ≤ A²/J`;
* `D/A + A/J` otherwise.

Write `τ(v) = F(2vs,A,J)`, `l(v) = v τ(v)/2` and
`P(T) = min(A, JT/2)` (`duration`, `leg`, `peak` in Lean).

| Theorem | Statement and use |
|---|---|
| `transverse_bound` | Every safe trip has `T ≥ τ(V)`. Only the endpoint transverse velocities, A, J and zero endpoint accelerations are needed. No disk, rate, interior speed cap or leg-length condition. |
| `forward_bound` | `(L+M)c ≤ VT`, by the speed cap alone. |
| `optimal_pulse` | For `D ≥ 0`, the acceleration `a(t) = min(A,Jt,J(T−t))` at `T=F(D,A,J)` is a `Pulse`: it realizes D with the scalar A,J limits, is continuous, symmetric and positive in the interior. |
| `sweep_safe` | For any such symmetric `Pulse` of area `2Vs` and duration T, `sweep` is safe with V,A,J. |
| `sweep_disk` | That sweep is admissible for `Disk` on legs `VT/2` if `r ≥ VT/2`. Uses the geometry of the pulse, not independent rate or curvature assumptions. |
| `sweep_rate` | The same sweep satisfies `Rate` if `A ≤ ωVc`. This is a sufficient condition using its acceleration cap. |
| `disk_isLeast` | For `L=M=l(V)` and `r ≥ l(V)`, the least disk time is `τ(V)`. In this exact family the endpoints are on or inside the disk. |
| `rate_isLeast` | For `L=M=l(V)` and `A ≤ ωVc`, the least rate time is `τ(V)`. |
| `rate_peak_isLeast` | The same exact conclusion under the weaker sharp condition `P(τ(V)) ≤ ωVc`, including triangular acceleration pulses whose peak is below A. |
| `equality_accel` | At `T=τ(V)` every safe trip has `ax=0`, `ay=min(A,Jt,J(T−t))` on the entire interval. |
| `equality_forward` | At equality `vx=Vc>0` everywhere. Thus **no** minimizer in either exact family stops, at any angle strictly below π. |
| `equality_legs` | Equality forces `L=M=VT/2`, with no geometric constraint needed. |
| `disk_attains_iff` | For `r ≥ 0`, `τ(V)` is a feasible disk time **iff** `L=M=l(V)` and `r ≥ l(V)`. |
| `rate_attains_iff` | `τ(V)` is a feasible rate time **iff** `L=M=l(V)` and `P(τ(V)) ≤ ωVc`. |

The attaining motion starts at `(-Lc,Ls)`. Its velocity is
`(Vc, −Vs + ∫₀ᵗ a(z) dz)`. The transverse acceleration reverses the
transverse component while the forward component stays constant. The
integrated pulse has mean `Vs` by reflection, so total transverse
displacement is zero. Throughout the sweep `0 < y ≤ Ls` and `|x| ≤ Lc`.
In particular it slows to `Vc` at mid-turn but never touches B.

For the lower bound, projecting onto y gives an actual `Jerk1D.Changes`
problem. For rigidity, the planar acceleration norm at each instant is
bounded by the scalar envelope above, from the acceleration ball and
the jerk balls about the two endpoints. Its integral already equals the
required transverse change. By continuity any strict deficit contradicts
that equality. There is then no acceleration left for x. At the midpoint
`vy=0` and `ay=P(T)`, which gives the sharp rate test. For an outside
approach, the first-entry tangent would force full speed there, inconsistent
with the strictly positive accumulated transverse acceleration.

The iff results characterize **attainment of this bound**, not feasibility
at other times. Failure of the test implies strict inequality for each
feasible path, not necessarily a positive gap for the infimum.

## Tight disk: lower bounds and slowdown

Assume `0 ≤ r < L` and `M ≥ 0` for the incoming contact results.

* `first_entry`: there are a time `0 < u ≤ T` and speed `w ≥ 0` at
  `(-rc,rs)` with velocity `(wc,−ws)`. At every earlier time `x < −rc`
  and `y > rs`, hence the point is outside the disk. This uses geometry,
  continuity and kinematics, not the magnitudes of the limits. The first
  exit from this open rectangle is obtained by compactness; the incoming
  line determines the position and the left slopes determine the velocity.
* `disk_entry_bound`: such an entry satisfies `(ws)² ≤ 2Ar(1+s)`.
  Only the upper vertical acceleration bound, geometry and nonnegative
  final vertical velocity are needed. Everywhere `y ≥ −r`; canceling the
  downward component needs a drop of at least `(ws)²/(2A)`.
* `tight_disk_slows`: if `2Ar(1+s) < (Vs)²`, then `w < V` and at some
  `0 < t < u` the point is strictly outside and its speed strictly below V.
  This uses continuity, not a braking prescription. The test is sufficient,
  not claimed necessary.
* `disk_time_bound`: if also `r < M`, put
  `b = min(V, √(2Ar(1+s))/s)`. Then

  `VT ≥ L + M − 2r + 2rc + (V−b)²/A`.

  The first two straight portions cost at least their lengths divided by
  V, with an additional projected speed deficit of `(V−b)²/(2A)` on
  each side. Between first entry and last exit the x displacement is `2rc`.
  This uses V and A, not J. Take the maximum with the transverse and
  forward bounds. Repeated visits and intermediate stops are allowed.

## Feasible times, including approach and departure

`join_safe` proves that any two safe phases with matching frames concatenate
to a safe motion of the summed duration. In particular the **planar** jerk
inequality holds even for pairs of times straddling the join.
`pulse_at` proves that for `D > 0` and `H ≥ F(D,A,J)` there exists a
symmetric pulse of area D and duration H under A,J. It scales the
duration-H envelope by the ratio of D to its area.

Write `h(X,w,d)=2(X−d)/(V+w)` (`flank V w d X`). For reduced-speed
constructions take `0 < w < V`, `H=h(L,w,d)`, `K=h(M,w,d)` and require
both H and K to be at least `F(V−w,A,J)`. These are sufficient length
conditions: the approach and departure each use a symmetric speed change,
with mean speed `(V+w)/2`. Unequal outer durations are allowed.

* `disk_upper`: choose `d=l(w) ≤ r`. Then `H+τ(w)+K` belongs to the
  disk time set. Brake along AB, sweep between the two radius-d points,
  accelerate along BC. This works even for very small positive disks
  when the length conditions hold. It is not claimed optimal.
* `rate_upper`: choose `0 < B ≤ A` with `B ≤ ωwc`, a central duration
  `T ≥ F(2ws,B,J)` and `d=wT/2`. A rate trip of duration `H+T+K`
  exists and has `vx>0` everywhere. Only the central pulse needs the
  smaller acceleration cap B; the outer pulses can use A.
* `rate_rolling_upper`: if `0 < B ≤ A`, `B ≤ ωVc` and `T ≥ F(2Vs,B,J)`,
  there is a rolling rate trip on equal legs `L=M=VT/2` of duration T.
  No outer pulses are needed.

## Angular lower bounds and stops

* `Heading.elapsed`: `|φ(v)−φ(u)|≤ω(v−u)` for `0≤u≤v≤T`, including
  stationary intervals. The right-derivative mean value inequality applies
  starting strictly inside; continuity then gives the left endpoint.
  No integrability hypothesis on the derivative is needed.
* `rate_time_bound`: `θ ≤ ωT` for any `Rate` and `T ≥ 0`, since
  `|θ+2πm| ≥ θ` for every winding. This needs no translational limits.
  `rate_time_le`: for `ω>0`, `θ/ω ≤ T` on a safe rate trip.
* `Rate.cross`: for a safe rate trip with `ω≥0`,
  `|vx ay − vy ax| ≤ ω(vx²+vy²)`. Only kinematics and the heading
  conditions are used. `rate_of_forward`: conversely, for a safe trip
  with the specified directions, `V>0` and `vx>0` everywhere,
  `CrossBound` gives `Rate`. The witness is `φ=arctan(vy/vx)`,
  `speed=vx/cos φ`, with winding zero. Positivity is **not** imposed
  on competitors for the lower bounds or optimality results.
* `stop_bound`: if a safe trip ever has both velocity components zero,
  `2V ≤ AT`. Project onto the initial direction before the stop and onto
  the final direction after it. This needs A and endpoint speeds, no J.
* `stop_acceleration`: at any zero velocity on a safe rate trip,
  `ax=ay=0`. The component along the fixed instantaneous orientation
  has a local minimum by continuity of the heading and nonnegative speed.
  The normal acceleration vanishes by differentiating the velocity's zero
  normal component. Endpoint accelerations are already zero.
* `stopped_strict`: every stopped trip takes **strictly more** than
  `2F(V,A,J)`. Project the changes on both sides of a stop along their
  respective legs. Equality in either 1-D minimum uses up the acceleration
  envelope in that direction, so the stop would lie on that line. Equality
  on both sides forces the stop to be B, excluded by `Safe`. This uses
  A,J and endpoint speeds, not a numerical lower bound on ω.
* `dwell_bound`: if velocity vanishes throughout `[u,t]` and `ω>0`, then
  `T > 2F(V,A,J) + |φ(t)−φ(u)|/ω`. The two projection arguments apply
  before and after the dwell, and `Heading.elapsed` applies inside it.
* `rate_or_stop`: `θ ≤ ωT` **and** (`rolling` or `2F(V,A,J) < T`).
* `rolling_beats_stops`: under the hypotheses of `rate_rolling_upper`,
  if `T ≤ 2F(V,A,J)` the rolling witness of time T strictly beats
  every stopped trip for those same endpoints and limits.
* `turn_in_place`: at a fixed point of positive height, a stationary
  rotation from α to β for `α≤β`, `ω>0` is feasible in `(β−α)/ω`.
  Position stays fixed, velocity and acceleration vanish, and the angular
  rate is ω. All three magnitude constraints are checked.
* `stopped_upper`: choose `0 < U ≤ V`, `D=F(U,A,J)`, `d>0` with
  `dc=DU/2`. Let `H=h(L,0,d)` and `K=h(M,0,d)` each be at least
  `F(V,A,J)`. For `ω>0` a stopped rate trip exists of duration
  `H+2D+K+θ/ω`. Brake to rest at `(-dc,ds)`, turn through `θ/2`,
  cross horizontally rest-to-rest reaching speed U, turn through `θ/2`
  at `(dc,ds)`, then accelerate along BC. The chord has positive height.
  All three magnitude limits hold, including jerk across both stops.

**Can a stop ever beat the best rolling trip?** The proofs exclude this in the families above, and `rolling_beats_stops` also on a range of
equal legs beyond the exact family. In general it is [open](#open): equal angular lower bounds alone do not order the two classes.

There is no angle-only rule making a stop universally faster above 120°:
the exact nonstopping families exist for every `θ ∈ (0,π)` by choosing
matching lengths and a sufficient radius or rate.

## Examples with numbers, proved

These are exact real-number instances, not simulation or floating-point
optimization. No separate numerical experiments or external oracle were used.

* `tight_example`: `c=7/25, s=24/25` (about 147.5°), `V=A=1`, `J=10`,
  `L=M=5/8`, `r=2/25`. Every feasible trip slows outside and takes
  **more than 2.02**. A feasible time is **2.348**: choose `w=1/4`,
  `d=0.0725`, central time `0.58`, outer times `0.884` each. Thus the
  infimum is in `[2.02,2.348]`; strictness is pathwise.
* `Poly.rolling_trip`: for `37/10 ≤ s/c ≤ 15/4`, `V=A=J=1`, `ω=1/4`
  and equal legs with `H=h(L,1/2,15/4) ≥ F(1/2,1,1)`, there is a rolling
  trip taking `2H+15`. On the central sweep `vx=c/2`, `vy=s f(z)/2`,
  `z=(2t−15)/15` and `f(z)=(23z+25z³+56z⁵−54z⁷)/50`. Varying
  acceleration this way allows quicker changes where `|vy|` is large,
  while respecting the angular rate near the middle.
* `stop_example`: `θ=150°`, `V=A=J=1`, `ω=1/4`, `L=M=1+1/c`.
  Every trip takes **more than 10**. With `U=1`, `d=1/c`, the four
  translational phases take 2 each, and two rotations take `θ/ω` in
  total. The resulting stopped time is `8+10π/3 > 18` (about 18.47). For the rolling
  witness above, `H < 3/2`, giving **less than 18**. Neither witness
  is asserted optimal, and the comparison is with this stopped construction, not with the infimum over all stopped paths.

## What is computed only

The scripts behind these numbers are not in the repository; they are in
[git history](https://github.com/allwinlucious/verified-trajectories/tree/c1d8366f72b7392b9a30ed93074f2595d282c488) at `c1d8366f72b7392b9a30ed93074f2595d282c488`.

- **The blend zone up to 120°:** the minimum-time problem was solved directly (CasADi and IPOPT), and the calibration's inequalities were checked
  on a fine grid for every pair of knees up to 60°.
- **Above 120°:** [the fastest blend](#the-fastest-blend-above-120), by catenaries, and its table.
- **Tight zones:** [the optimum](#tight-zones-slow-down-first) next to the slow arc, and its table.
- **With the jerk limit,** the optimum in a big zone
  still runs at full speed, and it is slower than `zoneTime` by about `0.1–0.3 · A/J` (at 60°–90°), so the proved
  lower bound is tight as `J → ∞`. The full-speed construction with the turn rate raised as fast as the jerk limit
  allows (`V√(w'² + w⁴) = J`) matches the numerical optimum to
  within the solver's discretization error at every `J` tried, so it is very likely the exact optimum. The linear
  ramps of `jerkZone_upper` cost about 3 % more extra time.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-jerk-dark.png">
  <img src="media/blend-jerk-light.png" width="900" alt="Two panels, for 60 and 90 degree corners: time above the no-jerk optimum against the jerk limit, on a log scale. The full-speed construction's curve falls from 0.09 and 0.21 toward zero as J grows; the points of the direct numerical optimum lie on it">
</picture>

## Open

- **Jerk-limited blends:** a proof that the full-speed construction is the exact jerk-limited optimum (the real problem; proved to within
  `τ(1 − cos(θ/2))` under the hypotheses above), closing the `O(A/J)` bracket.
- **Tight zones:** the exact optimum between the proved bounds, a lower bound that is close to it, and optimal braking and disk shape.
- **Above 120°:** a proof of the catenary blend's optimality. The speed-and-acceleration results above are its lower bounds and its `J → ∞` limit.
- **Off the matched families:** optimal times and paths.
- **Stops:** the exact stopping boundary and optimal stopped time, and whether any admissible stopped path can strictly beat all rolling paths.
  There is neither a general exclusion proof nor a counterexample.
- **The angular lower bound:** whether it is sharp with cruise joins.
- **Existence of minimizers** in general: excluding B is a strict constraint.

The constructive length tests are not infeasibility tests. The disk and rate results do not assume
an unproved reduction to arcs, symmetry or a finite switching pattern.

## Lemma inventory

Here and above names are relative to `Trajectories.BlendAstra`.
The following are mathematical restatements; interval restrictions are to
the phase under discussion. Analytic and algebraic lemmas impose no limits
other than the bounds named in their statements.

### Base and rigidity

* `component`: `x²+y² ≤ b²`, `b ≥ 0` imply `|y| ≤ b`.
* `prim_zero`, `prim_step`, `prim_cont`: the primitive from zero vanishes
  there; for continuous f its increments integrate f and it is continuous.
* For a pulse a with area D and duration T, write `I=prim a`.
  `Pulse.area`: `I(T)=D`; `Pulse.reflect`: `I(T−t)=D−I(t)`;
  `Pulse.moment`: `∫₀ᵀ I=TD/2`; `Pulse.positive`: `I(t)>0` for
  `0<t≤T`; `Pulse.bounds`: `0≤I≤D`; `Pulse.mono`: I is nondecreasing;
  `Pulse.second_pos`: `∫₀ᵗ I>0` for `0<t≤T`.
* `ramp_kin`: `x₀+v₀t+k∫₀ᵗ I` has velocity `v₀+kI` and acceleration
  `ka`, with the specified continuity, integrals and zero endpoint acceleration.
* `sweep_trip`: pulse area `2Vs` gives the prescribed trip on legs `VT/2`.
  `sweep_box`: `0<y≤VTs/2` for that sweep.
* `equality_vertical`: at the transverse lower bound `vy=−Vs+I` for the
  optimal pulse. `sweep_cross`, `peak_cross`: the pulse sweep satisfies
  `CrossBound` if `A≤ωVc`, or for the profile if `min(A,JT/2)≤ωVc`.

### Contacts, projections and angular analysis

* `Kinematics.derivative`: position has derivative v within the interval;
  `Kinematics.leftSlope`: its left secants converge to v at positive times;
  `Kinematics.acceleration`: the interior velocity derivative is a.
* `velocity_upper`: `a≤A` implies `v(t)≤v(u)+A(t−u)` for `u≤t`;
  `velocity_lower`: `a≥−A` implies `v(u)≤v(t)+A(t−u)`.
* `floor_brake`: with `x≥−r`, `a≤A`, `v(T)≥0` and `v(u)≤0`,
  `v(u)²≤2A(x(u)+r)`.
* `rev_mem`: `T−t` stays in the interval. `mirror_safe`, `mirror_trip`,
  `mirror_disk`: reversing time and reflecting x preserves safety and
  disk compliance and exchanges the trip's legs.
* `proj_evolves`: linear combinations preserve the integral evolution
  relation for continuous integrands. `proj_kin`: projecting a safe path
  gives scalar kinematics. `proj_abs`: unit projection of a vector in a
  radius-B ball has absolute value at most B. `proj_time`: a unit
  projected displacement is at most `V(t−u)`.
* `braking_loss`: for scalar `v≤V`, `a≥−A`, `v(0)=V`, `v(t)=w`,
  `x(t)−x(0)+(V−w)²/(2A)≤Vt`. `entry_time`: for an entry at time u
  with speed `w≤B≤V`, `L−r+(V−B)²/(2A)≤Vu`.
  `initial_stop`: reaching zero velocity at t requires `V≤At`.
* `turn_of_angle`: each `0<θ<π` gives `Turn θ (cos(θ/2)) (sin(θ/2))`.
  `Heading.normal`: at interior times, `ay cos φ − ax sin φ = speed·φ'`.
* `earliest_stop`: stopping with zero acceleration at t requires
  `t≥F(V,A,J)`; equality implies `s x(t)+c y(t)=0`.
  `outside_dwell`: if the tool is at rest at u and t at the same
  location, `T > 2F(V,A,J) + (t−u)`.

### Joins and feasible paths

* `glue_left`, `glue_right`: a joined function is the left function
  through H and the right function at `t−H` thereafter, including H when
  values match. `glue_cont`: matching continuous pieces stay continuous.
  `glue_evolves`: matching evolved functions and continuous matching
  integrands satisfy the integral equation across the join. `join_kin`:
  matching position and velocity suffice to concatenate axes in `Kinematics`.
* `frame_left`, `frame_right`: the corresponding identities for all six
  state components. `join_all`: pointwise frame predicates pass to the
  join. `plane_triangle`: adding vectors in balls of radii B,C gives a
  vector of norm at most `B+C`. `join_jerk`: the J-Lipschitz acceleration
  bound passes to a matched join.
* `Via.append`: feasible phases satisfying a frame predicate and sharing
  a frame give a feasible phase of summed duration. `Via.trip`: prescribed
  incoming and outgoing ray frames give the required trip.
* `straight_frame`: a straight phase is a scalar ramp multiplied by the
  fixed ray direction. `scaled_sq`: scaling a unit vector by a scalar of
  absolute value ≤B gives squared norm ≤B². `straight_via`: a pulse on
  a unit ray with positive radial distance, bounded scalar speed and
  matching endpoint data realizes a safe phase satisfying any predicate
  valid throughout the radial position and velocity ranges.
* `inbound`, `outbound`: a pulse of area `V−w` and duration H realizes
  respectively braking and acceleration between radii `d+(V+w)H/2`
  and `d>0`, `w≥0`. `three_phase`: these phases of lengths H,K enclose
  a sweep of length T and area `2ws` at radius `d=wT/2`, preserving
  safety and the common frame predicate, for `0<w≤V`. `flank_fit`:
  `d+(V+w)h(X,w,d)/2=X` for positive V,w.
* `rate_from_pulse`: with the outer time tests, a pulse of area `2ws`
  satisfying `CrossBound` on its sweep yields a forward, oriented trip.
  `horizontal`: a signed pulse with speed in `[0,V]` at constant positive
  height realizes a safe horizontal phase facing angle zero.
  `chord`: two such phases with pulse area `U≤V`, duration T and
  `dc=TU/2` connect the two radius-d points rest-to-rest in `2T`.
* `Plan.append`: matched frames **and orientations** concatenate, with
  the right derivative at each switch supplied by the next phase.
  `Plan.rate`: a plan between the required endpoint angles witnesses
  `Rate`. `Via.constant`: a phase whose velocity is a nonnegative
  multiple of a fixed direction admits that constant heading.
  `still_kin`: a stationary axis satisfies `Kinematics`.
* In `Poly`, `df`, `ds`, `dt` give `f'=slope`, `slope'=bend` and
  `z'=2/15`. `mem`: `|z|≤1` on `[0,15]`. `factor` writes `f'` as
  `(1−z²)(23+98z²+378z⁴)/50`. `slope_range` and `bend_range` give
  `0≤f'≤10`, `|f''|≤71`. `ratio` gives `2f'≤1+(37/10)²f²` on this
  interval. `acc_cont` and `area` prove continuity of `s f'(z)/15`
  and primitive `s(f(z)+1)/2`. `pulse` certifies it as a duration-15
  pulse with A=J=1 for `0<s≤1`; `cross` proves the angular determinant
  bound for the directions in `Poly.rolling_trip`.
