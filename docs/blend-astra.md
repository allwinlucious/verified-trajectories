# Astra: blending through a corner

I proved an exact optimum for a family in **each** scenario, and necessary
and sufficient conditions for attaining that particular lower bound. I did
not solve the general optimal-control problem. For tighter disks there are
two-sided time bounds, a first-contact speed bound and a proof of slowdown
strictly outside the disk. For the rate scenario there are rolling and
stopped constructions, both with a continuous, rate-limited tool orientation.

All results below are in `Trajectories.BlendAstra`. The files are
`lean/Trajectories/Blends/BlendAstra*.lean`. `Trajectories.lean` imports the base
module and the examples (which import the rest). `scripts/CheckAxioms.lean`
in `lean/` checks all 40 new `theorem` declarations. The supporting `lemma`
statements are inventoried at the end.

## After the correction

**Turning on the spot costs time.** I changed scenario 2 in [`docs/blends.md`](blends.md)
and replaced the main `Rate` predicate. I removed the free-reset results,
including `stops_beat_rolling`. The determinant inequality survives only
as `CrossBound`, a necessary condition and a way to build a heading for
strictly forward paths. It is not a second admissibility model.

* `rate_time_bound` and `rate_time_le` now apply to **every** trip, stops
  included. The former disjunction `rate_or_stop` is now a conjunction:
  everyone pays the angular lower bound, and a stopped trip must also
  exceed twice the jerk-limited braking time. `dwell_bound` shows how
  to add the angular cost of an actual stationary turn to the braking
  and acceleration times, without double counting turns while moving.
* The sharp rate threshold, exact matched-leg optimum and rolling upper
  bounds still hold. Their witnesses now include an actual orientation.
  `rolling_beats_stops` also excludes a stopping advantage on a range of
  equal legs beyond the exact family.
* `stopped_upper` now includes two stationary rotations. In `stop_example`
  (150°), eight seconds is **impossible**. The corrected construction
  takes `8 + 10π/3` seconds (about 18.47). A new polynomial rolling
  competitor takes **less than 18** with the same limits and geometry.
  Thus the old example no longer supports a stopping advantage.

**Can a stop ever beat the best rolling trip?** The proofs exclude this
in the families above. I have neither a general exclusion proof nor a
corrected counterexample. The 150° comparison is against a specific
stopped construction, not the infimum over all stopped paths. Equal
angular lower bounds alone do not order the two classes.

## Model and assumptions

Write `L = |AB|`, `M = |BC|`, `c = cos(θ/2)`, `s = sin(θ/2)`. In the chosen
coordinates B is the origin. `Trip` prescribes positions `(-Lc,Ls)` and
`(Mc,Ms)` and velocities `(Vc,-Vs)` and `(Vc,Vs)`. `Angle` means
`c,s > 0` and `c²+s²=1`. `angle_of_turn` proves these properties for
`0 < θ < π`. The coordinates are a choice of frame, not equal-length or
symmetry requirements on competitors.

* `V,A,J` are the positive effective limits, i.e. supply the three minima
  in the spec. `Safe` uses them throughout the timed motion, including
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
  It is not the earlier `Blend.Radius` curvature constraint. There is no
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
For lower bounds I list the limits actually used, even when `Safe` carries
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

There is no angle-only rule making a stop universally faster above 120°:
the exact nonstopping families exist for every `θ ∈ (0,π)` by choosing
matching lengths and a sufficient radius or rate.

## Numerical results checked by Lean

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
  total. The resulting stopped time is `8+10π/3 > 18`. For the rolling
  witness above, `H < 3/2`, giving **less than 18**. Neither witness
  is asserted optimal.

## Supporting lemma inventory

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

## Verification and open questions

Built individual modules one at a time in Docker, then ran, from `lean/`:

```
docker compose run --rm lean lake build Trajectories.Blends.BlendAstra
docker compose run --rm lean lake build
docker compose run --rm lean lake env lean scripts/CheckAxioms.lean
```

All passed. Every printed dependency list was exactly `propext`,
`Classical.choice`, `Quot.sound`. The full build replayed warnings from
pre-existing modules. No proof placeholders, new axioms or native decisions.

Open: optimal times and paths off the matched families, optimal braking
and disk shape for tight disks, the exact stopping boundary and optimal
stopped time, and existence of minimizers in general (excluding B is a
strict constraint). I did not establish whether any admissible stopped
path can strictly beat all rolling paths under the corrected rate rule,
or whether the angular lower bound is sharp with cruise joins. The constructive length
tests are not infeasibility tests. The disk and rate results do not assume
an unproved reduction to arcs, symmetry or a finite switching pattern.
