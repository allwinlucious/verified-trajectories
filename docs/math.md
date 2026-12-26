# The math, problem by problem

What is proved in [Lean](../lean/), what is only computed, and what is open. For the verified
binaries, see [The verified code](verified-code.md); for the statements side by side, [From Lean to AnTT](lean-to-antt.md).

| Problem | The optimum | Lean | Verified binary |
|---|---|---|---|
| Velocity, acceleration limit | full acceleration | ✅ `Velocity1D` | ✅ |
| Position, rest to rest | trapezoid or triangle | ✅ `Position1D` | ✅ |
| Velocity, jerk limit | S-curve | ✅ `Jerk1D` | ✅ |
| Position, jerk limit, rest to rest | 7-phase S-curve | ✅ `PositionJerk1D` | ✅ |
| Braking, from every state that can stop within the limits | a stop within `v/a + 2a/j`; the optimal stop | ✅ `Brake`, `BrakeN` | ✅ one axis |
| Velocity from any state, jerk limit | three phases | ✅ `VelocityState1D` | ✅ |
| Position from any state, acceleration limit | three phases, with blocked intervals | ✅ `PositionState1D` | ✅ |
| The two rows above, with limits per direction | three phases, with blocked intervals | ✅ `Ramp` | 🟡 with a jerk limit: velocity (`velocity_state`), with a protective stop, and position (`position_jerk_directional`) |
| Position between moving states, jerk limit, zero end accelerations | seven phases | ✅ `PositionJerkState1D` | ✅ |
| Position from any state to any state, jerk limit | the least of finitely many candidate times, each from a real root of a polynomial of degree at most four, or an explicit cruise | ✅ `PositionJerkGeneral1D` | ✅ |
| Many axes, rest to rest | the slowest axis's `T*` | ✅ `Sync` without a jerk limit, `SyncGeneral` with one | ✅ `multi_axis`, with a jerk limit (optimal by `position_jerk`'s theorem, in AnTT), durations equal to within rounding |
| Many axes, any states | the earliest common duration | 🟡 exists and is attained (`SyncGeneral`, `ManyAxes`); no closed form | ✅ `moving_axes_general`: at most one binary64 number later than the earliest |
| Blend, turning radius or turn rate, speed limit only | arc – straight – arc, if the legs are long enough | ✅ `Blend` | ⬜ |
| Blend zone, acceleration limit, the turn fits, θ ≤ 120° | arc – straight – arc from the circle | ✅ `BlendZone` | ⬜ |
| Blend zone, θ > 120° | slow slightly, catenary in velocity space | 🟡 computed, not proved | ⬜ |
| Blend zone, tight | carry speed in, brake while turning | 🟡 bracket proved | ⬜ |
| Blends, jerk limit everywhere | full speed, curvature ramped within the jerk limit | 🟡 bracket proved [under conditions](#with-the-jerk-limit-everywhere), gap `≤ τ(1 − cos(θ/2))` | ⬜ |

## One axis

**Velocity control** ([spec](../spec/velocity-1dof.md), [`Velocity1D.lean`](../lean/Trajectories/Velocity1D.lean)). An
axis at velocity `v0` must reach `vf` with acceleration in `[a_min, a_max]`. Full acceleration (or full braking) is
fastest, against every acceleration function, measurable or not; and a profile of exactly `t_f` exists **iff**
`t_f ≥ T*` (`fastest_isLeast`, `withDuration_within_iff`). That is what lets several axes finish together.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/optimal-dark.gif">
  <img src="media/optimal-light.gif" width="700" alt="Animated plot: the set of reachable velocities grows over time; the full-acceleration profile reaches the target velocity first, at T* = 2.5 s, and six other profiles within the limits arrive later">
</picture>
</div>

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/sync-dark.gif">
  <img src="media/sync-light.gif" width="700" alt="Animated plot: three joints each change velocity; dashed lines show each joint's fastest profile, solid lines show all three synchronized to finish together at 1.8 s">
</picture>
</div>

```lean
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin)
```

**Position control** ([spec](../spec/position-1dof.md), [`Position1D.lean`](../lean/Trajectories/Position1D.lean)). Rest
to rest over a distance `D`, under velocity and acceleration limits, the trapezoid (a triangle for short moves) is
fastest, and the feasible durations are exactly `[T*, ∞)`. The proof bounds the velocity at each instant by
`min(v_max, a_max·t, a_max·(T − t))` and integrates.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/trapezoid-dark.gif">
  <img src="media/trapezoid-light.gif" width="700" alt="Animated plot: as the distance grows from 0.05 m to 4 m, the fastest velocity profile grows as a triangle until it touches the velocity limit at 1 m, then widens into a trapezoid; the shaded area under it is the distance">
</picture>
</div>

**Jerk limits** ([spec](../spec/jerk-velocity-1dof.md), [`Jerk1D.lean`](../lean/Trajectories/Jerk1D.lean),
[`PositionJerk1D.lean`](../lean/Trajectories/PositionJerk1D.lean)). A velocity change under acceleration and jerk
limits is the position problem one derivative higher, so the **S-curve** is fastest by the same proof. Rest to rest
under all three limits, the **7-phase S-curve** is fastest in all its shapes. The key step is that a motion's
velocity never exceeds the fastest S-curve to its own peak velocity, from either end.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/media/fastest-dark.gif">
  <img src="../examples/media/fastest-light.gif" width="700" alt="Speed, acceleration and jerk of a 1 m move that takes 1.483 s, each touching its dashed limit. Three attempts then try to arrive 2 % sooner, in 1.454 s, with more speed, more acceleration or more jerk; each breaks that limit">
</picture>
</div>

The same move against 240 others that keep the same limits, up to rounding. Some of them are ahead for a moment, but those
overshoot and have to come back. The theorem covers every motion there is, not only these.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/media/race-dark.gif">
  <img src="../examples/media/race-light.gif" width="700" alt="A race over one metre, from rest to rest. A blue dot, the proved move, comes to rest at 1 m after 1.483 s. 240 grey dots, other moves within the same limits, all come to rest later; some are ahead for a moment but overshoot. The times before 1.483 s are shaded: no move within the limits ends there, which is a theorem">
</picture>
</div>

## Many axes

When `n` axes, each with its own distance and limits, must finish together from rest to rest, the least common duration
is the largest of their own `T*`, and every axis can meet it: without a jerk limit in
[`Sync.lean`](../lean/Trajectories/Sync.lean) (`allMove_isLeast`), with one in
[`SyncGeneral.lean`](../lean/Trajectories/SyncGeneral.lean) (`sync_isLeast_of_rest`). From moving states that satisfy the
[directional conditions](../spec/position-jerk-general-1dof.md) a common duration exists and the least one is attained
([`ManyAxes.lean`](../lean/Trajectories/ManyAxes.lean), `sync_exists_isLeast`), but it can be longer than every axis's
own `T*`.

## Braking

[`Brake.lean`](../lean/Trajectories/Brake.lean), [`BrakeN.lean`](../lean/Trajectories/BrakeN.lean): the guarantee behind a
protective stop. From **any** state `(v0, a0)` with `|v0| ≤ v_max`, `|a0| ≤ a_max` and `|v0 + a0|a0|/(2j)| ≤ v_max` there is
a stop that keeps velocity, acceleration and jerk within their limits at every instant, and takes at most

```
T_stop = v_max / a_max + 2 · a_max / j        e.g. 1 m/s, 10 m/s², 1000 m/s³  →  120 ms
```

(`exists_stop`). The third condition is the speed once the acceleration is gone; without it there is no stop
(`exists_stop_iff`). The time-optimal stop exists: it is the least time for which the velocity change fits between the
two acceleration envelopes the jerk limit allows (`optimal_stop`). `n` axes all stop by the largest of their bounds
(`all_stop`). Ruckig's stops stay under the bound, up to within 0.0001 % of it.

## Blends through a corner

The task is to move from `A` past a corner `B` to `C` without stopping and without touching `B`
([spec](../spec/blend.md)). The motion obeys the stricter of the two segments' limits on speed `V`, acceleration `A`
and jerk `J`, as magnitudes in the plane. Not every result below has all three limits: each says which. There are two
scenarios, with one constraint each:

- **Blend zone:** inside the circle of radius `r` around `B` the path can be anything; outside, it stays on the
  lines.
- **Turn rate:** the tool's heading turns no faster than `ω`, even when the tool is at rest.

### The usual blend is not the fastest

[`Blend.lean`](../lean/Trajectories/Blends/Blend.lean): with a speed limit and a turn-rate limit or a minimum turning radius,
and no acceleration or jerk limit, a single arc tangent to both lines is **not** fastest where the legs are longer than
the turn needs. Arc – straight – arc at full speed is: turn half the angle as tightly as allowed, cross straight, then
turn the other half (`radius_isLeast`, `turnRate_isLeast`, for legs `L ≥ ρ tan(θ/2)` with `ρ` the tightest radius; `…2`
for legs of different lengths, which also need the straight's direction `ψ` to have `|ψ| ≤ min(θ/2, π/2 − θ/2)`).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-dark.gif">
  <img src="media/blend-light.gif" width="700" alt="Animation: two dots go from A to C past corner B at the same speed and the same tightest turning radius; the one on the usual tangent arc arrives at 3.18 s, the one turning early and crossing straight at 2.22 s">
</picture>

The lower bound for every blend is a calibration, `v_max ≥ u cos(φ − ψ) + ρ k(φ − ψ) φ'`, integrated over the
motion. It needs no analysis beyond the fundamental theorem of calculus, and it also covers blends that loop.

### The blend zone

[`BlendZone.lean`](../lean/Trajectories/Blends/BlendZone.lean), with speed and acceleration limits and no jerk limit. The blends
compared follow the first leg forward into the circle, do anything inside it, and follow the second leg forward out of it.

- **The turn fits** (`r ≥ (V²/A) tan(θ/2)`, and both legs reach the circle) **and `θ ≤ 120°`:** full-speed arc – straight – arc, starting where the
  path enters the circle, is fastest (`zone_isLeast`):
  `T* = (L1 + L2 − 2r + 2r cos(θ/2))/V + (V/A)(θ − 2 sin(θ/2))`. The proof is a calibration in *velocity space*,
  `G(v) = q²(2 − q)² K̃(φ) + q²(1 − q)² M̃(φ)`, which the removed blend experiments (in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`) also check numerically.
- **Above 120° that blend is no longer fastest** in a zone with room for the slowdown,
  `(V²/A)(θ/2) ≤ r·min(cos(θ/2), sin(θ/2))`, and legs of at least `r`, however large the zone is beyond that
  (`BlendSharp.zone_not_optimal`: a slight inward slowdown is strictly faster). The threshold is exact: more than 60° from
  the bisector, slowing down a little changes the time by `δ(2 cos φ − 1) < 0`. The fastest blend brakes slightly on
  the leg and turns along a **catenary** in velocity space, `1 − v_x = C cosh((v_y − y0)/C)`, before rejoining full
  speed (computed by the removed blend experiments, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`). It never stops. This is computed two independent ways, but not
  proved:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-above-120-dark.png">
  <img src="media/blend-above-120-light.png" width="900" alt="Left: speed through the turn against the direction of motion for corners of 150, 165 and 178 degrees; each dips below full speed near the ends, to about 0.976, 0.926 and 0.857 V. Right: time saved over the full-speed blend, zero at 120 degrees and rising to 0.03 V/A at 178 degrees">
</picture>

- **Tight zones.** The obvious plan (brake, one arc at the speed that fits, speed up) is a proved upper bound where the
  legs are long enough to brake and speed up (`slowArc_mem`), and for `θ ≤ 120°` the zone's size gives a lower bound
  (`zone_lower_bound_tight`). That a tight zone forces a slowdown before it is proved only for
  `r < V² sin²(θ/2) / (2A (1 + sin(θ/2)))`, for jerk-limited motions (`BlendAstra.tight_disk_slows`). Computed, not
  proved: the optimum carries speed into the zone and brakes while turning, and is up to 3.6 % faster than the obvious
  plan in the cases tried.
- **Turn rate with an acceleration limit:** arc – straight – arc with `ρ = max(V/ω, V²/A)` is fastest
  (`turnAccel_isLeast`), for legs `L ≥ ρ tan(θ/2)` and either `V/ω ≥ V²/A` or `θ ≤ 120°`. For legs of different
  lengths (`…2`) the condition is on the direction of the straight ([spec](../spec/blend.md#scenario-2-the-turn-rate)).

### With the jerk limit everywhere

A jerk-limited motion cannot switch its sideways acceleration on at once, so the arcs above are only reached in the
limit `J → ∞`. For the real problem:

- **Lower bound** ([`BlendJerk.lean`](../lean/Trajectories/Blends/BlendJerk.lean)): every jerk-limited blend takes at least the
  full-speed time without the jerk limit (`jerkZone_lower`, for `θ ≤ 120°` and `r` at most either leg;
  `jerkRate_lower`, for equal legs and either `V/ω ≥ V²/A` or `θ ≤ 120°`). This holds in a general model where the path
  may revisit the zone, reverse or stop, because the velocity-space calibration doesn't depend on where the point is.
- **Upper bound** ([`BlendJerkUpper.lean`](../lean/Trajectories/Blends/BlendJerkUpper.lean)): a blend that never slows down,
  with its turn rate ramped up and down linearly within the jerk limit, is feasible (`jerkZone_upper`,
  `jerkRate_upper`), given that `J` can reach the turn rate without slowing (`J > A²/V` in a zone), that the ramp ends
  within half the turn, and that the zone or the legs have room for it. Under those conditions and those of the lower
  bound, the infimum of the blend times lies in `[zoneTime, zoneTime + E]` (for the turn rate, the same around its own
  full-speed time), and a blend takes `zoneTime + E`; that some blend takes the infimum is not proved
  (`jerkZone_bracket2`, `jerkRate_bracket2`). The gap is `E ≤ τ(1 − cos(θ/2))`, with
  `τ` the ramp time, so it is at most `(2A/J)(1 − cos(θ/2))` for `J ≥ 2A²/V` (`jerk_gap_le`).
- **Numerically** (removed blend experiment, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`), the optimum is that construction, with the
  turn rate ramped as fast as the jerk limit allows. Whether it is exactly optimal is open:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/blend-jerk-dark.png">
  <img src="media/blend-jerk-light.png" width="900" alt="Two panels, for 60 and 90 degree corners: time above the no-jerk optimum against the jerk limit, on a log scale. The full-speed construction's curve falls from 0.09 and 0.21 toward zero as J grows; the points of the direct numerical optimum lie on it">
</picture>

An independent attempt by another agent (Cursor's GPT-6.3 Astra, [`docs/blend-astra.md`](blend-astra.md),
`BlendAstra*.lean`) adds three results: exact jerk-limited optima for a family with matched legs, a proof that a
tight enough zone (the bound above) forces a slowdown before it, and `T ≥ θ/ω` for every turn-rate trip, stops included. Turning on the spot
costs time.

## Open problems

- **Blend zone above 120°:** prove the catenary blend optimal. An argument in velocity space alone can reach about
  172° at most; closer to 180° the proof has to use positions too.
- **Jerk-limited blends:** prove the full-speed construction exactly optimal, closing the `O(A/J)` bracket.
- **Tight zones:** find the exact optimum between the proved bounds.

The full plan is in [ROADMAP.md](../ROADMAP.md).
