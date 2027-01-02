# The math, problem by problem

How the fastest motions are found, why they are the fastest, and how the programs find them without a rounding error in
a decision. What the library promises is on another page, [the specification](../spec/motion.md); this one gives the
reasons. It needs calculus and nothing else, and is meant to be read from the top: chapter 1 has the one formula behind
every case and the one idea that all solvers share, chapters 2 and 3 the two problems of a single joint, 4 the places where the least time jumps, 5 stops and
starts outside the limits, 6 several joints, 7 the step from real numbers to binary64, and 8 blends.

**Proved** at the end of a section names the theorems in [`lean/`](../lean/) (about real numbers) and the crates in
[`rattle/`](../rattle/) (about the programs). What is only computed or tested is called so. For the programs see [What is proved](trust.md#what-is-proved-crate-by-crate); for the statements of both side by side, [From Lean to AnTT](lean-to-antt.md).

| Problem | The optimum | Lean | Proved program |
|---|---|---|---|
| Velocity, acceleration limit | full acceleration | ✅ `Velocity1D` | formula in `motion` |
| Position, rest to rest | trapezoid or triangle | ✅ `Position1D` | ✅ `fast` |
| Velocity, jerk limit | S-curve | ✅ `Jerk1D` | ✅ `fast` |
| Position, jerk limit, rest to rest | 7-phase S-curve | ✅ `PositionJerk1D` | ✅ `fast` |
| Velocity from any state, jerk limit | three phases | ✅ `VelocityState1D` | ✅ `fast` |
| Position from any state, acceleration limit | three phases, with blocked durations | ✅ `PositionState1D` | ✅ `fast` |
| The two rows above, with limits per direction | three phases, with blocked durations | ✅ `Ramp` | ✅ `fast` |
| Position from any state to any state, jerk limit | the least of finitely many candidate times, each from a root of a polynomial of degree at most four, or an explicit cruise | ✅ `PositionJerkGeneral1D` | ✅ `fast` |
| The same, with limits per direction | the same | ✅ `Directional` | ✅ `fast` |
| One joint in a given duration | a mix of the furthest and the least motion of that duration | ✅ `FixedDuration`, `Directional` | ✅ `fast` |
| Braking, from every state that can stop within the limits | a stop within `v/a + 2a/j`; the fastest stop | ✅ `Brake`, `Recovery` | ✅ `fast`, as velocity control to rest |
| The way back from outside the limits | one ramp and one hold under capped acceleration limits | ✅ `Recovery` | ✅ `recovery` |
| Many joints, rest to rest | the slowest joint's `T*` | ✅ `Sync` without a jerk limit, `SyncGeneral` with one | ✅ `fast` |
| Many joints, any states | the least candidate that every joint can do; no formula | ✅ `SyncSearch`, `DirectionalSync` | ✅ `fast` |
| Blend, turning radius or turn rate, speed limit only | arc – straight – arc, if the legs are long enough | ✅ `Blend` | ⬜ |
| Blend zone, acceleration limit, the turn fits, θ ≤ 120° | arc – straight – arc from the circle | ✅ `BlendZone` | ⬜ |
| Blend zone, θ > 120° | slow slightly, catenary in velocity space | 🟡 computed, not proved | ⬜ |
| Blend zone, tight | carry speed in, brake while turning | 🟡 bracket proved | ⬜ |
| Blends, jerk limit everywhere | full speed, curvature ramped within the jerk limit | 🟡 bracket proved [under conditions](blends.md#what-is-proved-in-lean), gap `≤ τ(1 − cos(θ/2))` | ⬜ |

## 1. One idea for all solvers

### A change of speed, a hold, a change of speed

Take a trapezoid: speed up to `w`, hold `w`, slow down. With a jerk limit `J` only the time of a change of speed is
different. Write `e = 1/J` for the time in which the acceleration changes by 1, so that no jerk limit is `e = 0`. To
change the speed by `x ≥ 0`, without acceleration before and after, takes at least

    τ(x) = x/A + A e     if x ≥ A² e:   the acceleration rises to its limit A, stays there and falls again
    τ(x) = 2 √(x e)      otherwise:     it rises and falls, and does not reach A

The mean speed on the way is halfway between the two ends. **Without acceleration
at start and target a fastest motion is a change to some speed `w`, a hold, and a change to the end speed:**

    D = (v0 + w)/2 · τ(|w − v0|)  +  w · hold  +  (w + vf)/2 · τ(|w − vf|),      T = τ(|w − v0|) + hold + τ(|w − vf|).

There is a hold only at a speed limit, `w = V` or `w = −V`; otherwise `w` comes from the equation. If the target is
farther than the direct change from `v0` to `vf` gets, `w` is above both speeds, and if it is nearer, below both. With
limits that differ by direction the two changes have different `A`.

**Every other case is what is left** when a limit is not there or not reached. The first four rows are from rest to rest
over a way of the size `D ≥ 0`; for a target behind the start take the mirror image:

| Case | What is left |
|---|---|
| every limit reached: `V ≥ A²/J` and `D ≥ V · τ(V)` | `T = D/V + V/A + A/J` |
| no jerk limit, `V` reached: `D ≥ V²/A` | `T = D/V + V/A`: the trapezoid |
| no jerk limit, `V` not reached: `D ≤ V²/A` | `T = 2 √(D/A)`: the triangle |
| a speed limit alone | `T = D/V` |
| `V` not reached, with any speeds at the ends | no hold |
| `A` not there or not reached | `τ(x) = 2 √(x/J)`; without a jerk limit `A` is always reached |
| control of the speed, a stop | one `τ` alone |

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/ramps-dark.png">
  <img src="media/ramps-light.png" width="700" alt="Speed over time of one move over 1.5 m from rest to rest, with the speed limit 1 and the acceleration limit 2. Without a jerk limit it is a trapezoid of 2 s. With the jerk limit 10 the corners are round and it takes 2.2 s, with the jerk limit 4 it takes 2.5 s: each time A/J more">
</picture>
</div>

**One parabola.** If both changes reach `A`, put `τ` into the way without a hold. With `κ = A² e`

    A D = w² + κ w − (v0² + vf²)/2 + κ (v0 + vf)/2,
    w = −κ/2 + √( κ²/4 + A D + (v0² + vf²)/2 − κ (v0 + vf)/2 ),

for a `w` above both speeds. For `κ = 0` this is the usual peak of a triangle, `w² = A D + (v0² + vf²)/2`.

**Accelerations at the ends** shift the ends. Take the motion that first speeds up: its acceleration rises from `a0`,
and at the end it rises to `af`. (For the other direction change the signs of the way, the speeds and the
accelerations.) Move both ends along these two ramps to where the acceleration is 0. The formula above holds for the
motion between the moved ends, with `D'`, `T'`, `v0'` and `vf'`:

    v0' = v0 − a0² e/2,      vf' = vf − af² e/2,      T' = T + a0 e − af e,
    D'  = D + (v0 a0 e − a0³ e²/3) − (vf af e − af³ e²/3).

The signs count. For `a0 > 0` the start moves back in time and a piece is added, for `a0 < 0` it moves forward and a
piece is cut off; at the end `af > 0` cuts and `af < 0` adds. So `T'` and `D'` are not those of the motion itself. From
1 m/s without acceleration to 1.5 m/s with 1 m/s², over 7/6 m with `J = 1` and `V = A = 3`, the acceleration just rises
for 1 s. There `v0' = vf' = 1`, `D' = 0` and `T' = 0`.

Two things do not follow from the shift alone. The motion has to pass `a0` and `af` on its ramps, so there can be
durations that no motion takes ([levels](#levels-and-the-gap-between-them)). And between the two changes the
acceleration has to pass 0. Where it keeps one sign there is no speed `w`, and [chapter
3](#levels-and-the-gap-between-them) has the motion. Without a jerk limit nothing is shifted: that is why `a0` counts
for nothing there.

### Without a jerk limit as the limit of it

**More limit, less time.** Raising a limit adds motions, so as long as start and target are within the limits the
least time `T_J` never grows with `J`, `V` or `A`, and never falls below `T_∞`, that without a jerk limit.

**The other side is a moving average.** Take any motion without a jerk limit, and at each instant the mean of its
speed over the last `δ` seconds, with the end speeds held before and after. The result keeps the limits `V` and `A`,
and its acceleration changes at most at the rate `2A/δ`. It has no acceleration at its ends, takes `δ` longer, and
gets `(v0 + vf)/2 · δ` farther. So with `δ = 2A/J`

    T_∞(D)  ≤  T_J(D)  ≤  T_∞( D − (v0 + vf)/2 · δ ) + δ.

As `J` grows, `δ` goes to 0 and both sides meet, wherever `T_∞` does not jump at `D`. From rest to rest it never
jumps, and `T_J` is at most `2A/J` more than `T_∞`. The line also says where to look for exceptions. There are two
places where "one limit less" is not simply "a little faster".

**An exact tie.** From 1 m/s to 2 m/s over 1.5 m, with `V = 3` and `A = 1`, one ramp does it in 1 s. Any jerk limit
makes that ramp a little longer. It then ends beyond the target, and the joint has to slow down, roll back and come
again. That takes 7.32, 5.25, 5.02 and 5.0002 s for `J` = 1, 10, 100 and 10⁴, and never less than 5 s. So the least
times go to 5 s, and not to 1 s.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/tie-dark.png">
  <img src="media/tie-light.png" width="700" alt="The least time from 1 to 2 m/s over the way D. Each curve falls slowly at 5 to 6.5 s and jumps down to about 1 s at the way of the direct ramp: 1.5 m without a jerk limit, 1.65 m for J = 10, 2.25 m for J = 2. At 1.5 m the curve without a jerk limit is already at 1 s, the others are still above 5 s">
</picture>
</div>

The jump is at the end of the direct ramp, and moves to 1.5 m as `J` grows. At every other way the curves meet.
[Chapter 4](#4-where-the-least-time-jumps) lists the places where a least time with a jerk limit jumps. That the list is
complete is the result of a scan and not of a proof.

**A start outside the limits.** The library first takes [the shortest way back of its kind](#the-way-back), then plans from the
state it reaches. A slower way back covers more ground, so a *smaller* jerk limit can give the
shorter whole. From 3 m/s to rest over 10 m, with `V = A = 1` in both directions, it takes 8.5 s without a jerk limit
and 8.432 s with `J = 2`. In tests with the library, all with equal limits in both directions, the time grew with `J` in
this way by up to 9 %. The [acceleration cap](../spec/motion.md#a-start-outside-limits-per-direction) applies when the limits differ by direction.

**Proved**, for motions without acceleration at their ends unless another is named:
`PositionJerkState1D.fastest_isLeast` (the fastest motion, equal limits), `PositionJerk1D.fastest_isLeast` and
`Ramp.fastest_isLeast` (the table, with and without a jerk limit), `VelocityState1D.fastest_isLeast` (control of the
speed), `OneIdea.way_held` and `OneIdea.way_free` (the parabola, and that it is the way without a jerk limit for `e =
0`), `Directional.Fits.motion` (the shifted ends, for limits per direction and any end accelerations with [settled
speeds](#the-settled-speed) within the limits, at jerk limit 1),
`Recovery.Motion.mono` and `Recovery.Motion.moves` (more limit, less time, for any ends), `OneIdea.average` (the
moving average), `OneIdea.least_near` and `OneIdea.least_near_rest` (the line above, for limits per direction with the
larger of the two for `A`), `OneIdea.tends` (the limit, for equal limits in both directions), `OneIdea.alone` (the 1 s of
the tie, and never less than 5 s), `OneIdea.alone_tends` (its least times go to 5 s).

**Only computed or tested:** the times of the tie for the four jerk limits, the limit for moves with accelerations at
the ends, and everything about a start outside the limits. The line `T = D/V` has no theorem.

### How far a joint can get in a given time

**A motion** of duration `T` is a function on `[0, T]`: the acceleration `a(t)`, or the speed `v(t)` where the jerk is
not limited. A limit on a rate is written without a derivative, `|a(t) − a(s)| ≤ J |t − s|`, so nothing has to be
assumed about the shape of a motion: the theorems compare with *every* motion within the limits, and not with those of
some list of shapes. The **least time** `T*` is the smallest duration of a motion from the start to the target.

**How far a joint can get in the time `T`.** Fix the two end states and a duration `T`, and leave the distance open. Two
motions of the same duration can be **mixed**: `1 − m` times one plus `m` times the other, at every instant, for a
weight `m` from 0 to 1. The mix keeps every limit, because a limit is an interval, and it has the same end states. Its
distance runs from that of the one motion to that of the other. So the distances that are possible in the time `T` have
no holes: they are an interval

    [ least(T), most(T) ],

or there is no motion of this duration at all. The interval contains its two ends, because motions within the limits
cannot change arbitrarily fast: a sequence of motions whose distances approach the end has a part that converges, and
what it converges to is a motion too.

Everything about one joint follows from the two motions at the ends of this interval, the one that goes **furthest** and
the one that goes **least far**:

- **Is `T` possible?** Exactly if `least(T) ≤ D ≤ most(T)`.
- **Which motion takes exactly `T`?** The mix of the two with `m = (D − least)/(most − least)`.
- **What is the least time?** The first `T` at which the interval contains `D`. As `T` grows both ends move without a
  jump, so at that moment `D` is at one of them (and at the very first duration of a stretch there is only one motion
  anyway): **a fastest motion is the furthest one of its duration, or the least far one.** That is why it has few
  phases.

Each solver is therefore a formula for the furthest motion of a duration, and a search for the first duration that is
enough. The least far motion needs no formula of its own, by the first of two symmetries:

- **Mirror.** Change the signs of positions, speeds and accelerations, and exchange each upper limit with the lower one.
  The possible durations stay the same, and the furthest motion becomes the least far one.
- **Time reversal.** Run a motion backwards: the two end states change places, accelerations change their sign, speeds
  and the distance do not. The possible durations stay the same, with `a_min` and `a_max` exchanged accordingly.

**A longer time is not always possible.** `most(T)` can fall for a while as `T` grows. A joint that rolls backwards at
both ends gets less far with more time. Then `D` can lie within the interval, later outside, and then inside again. The
durations between are **blocked**. This is what makes several joints hard ([chapter 6](#6-several-joints)), and it makes
the least time jump ([chapter 4](#4-where-the-least-time-jumps)).

**Proved:** `Recovery.Motion.mix`, `PositionJerkGeneral1D.exists_motion_iff` (the interval),
`Recovery.durations_closed`, `Ramp.durations_closed`, `Recovery.durations_mirror`, `Recovery.durations_reverse`,
`Ramp.durations_mirror`, `Ramp.durations_reverse`.

## 2. One quantity with a limited rate

### Velocity control without a jerk limit

A joint at velocity `v0` must reach `vf` with an acceleration in `[a_min, a_max]`
([`Velocity1D`](../lean/Trajectories/Velocity1D.lean)). Full acceleration (or full braking) is fastest, against every
acceleration function, measurable or not. For `t_f > 0` a profile of exactly `t_f` exists **if and only if** `t_f ≥ T*`:
it has the constant acceleration `(vf − v0)/t_f`. (In 0 s only a joint that is at `vf` already arrives, and no
acceleration is needed.) That is what lets several joints finish together.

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

### The ramp problem

The next problems are one. A quantity `x` goes from `b` to `c`, stays in `[−N, P]`, changes at most at the rate `R`, and
its integral has to be `D`:

| Problem | `x` | `b`, `c` | `N`, `P` | `R` | `D` |
|---|---|---|---|---|---|
| position control without a jerk limit | the speed | `v0`, `vf` | speed limits | `a_max` | the distance |
| velocity control with a jerk limit | the acceleration | `a0`, `af` | acceleration limits | `j_max` | `vf − v0` |

From rest to rest, and from one constant speed to another, `b = c = 0`. One planner, [`parabola.rt`](../rattle/fast/src/parabola.rt) of
`fast`, answers both rows from any state, so one proof has to be right and not two copies. (With a different rate upwards and downwards the same
holds with a few more letters: that is how [`Ramp`](../lean/Trajectories/Ramp.lean) states and proves it.)

**The furthest motion.** The rate and the two ends leave `x` only the room below three lines:

    x(s) ≤ min( P,  b + R s,  c + R (T − s) ).

This upper line is itself a motion, for every `T` from `T_min = |c − b| / R` on. So it is the furthest one: rise at the
full rate, hold at the limit if it is reached, fall at the full rate. With the peak `p`, which is `(b + c + R T)/2` or
`P` if that is less,

    R · most(T) = p (R T + b + c) − p² − (b² + c²)/2.

**The least time.** At `T = T_min` there is only the bare ramp from `b` to `c`, with the integral
`D₀ = (b + c)/2 · T_min`. If `D = D₀` that is the answer. If `D > D₀`, a peak above both ends is needed. Without a hold
its square is

    q = R D + (b² + c²)/2,

and the motion goes to `√q` and back, or to `P` with a hold there:

| | `T*` | phases |
|---|---|---|
| `√q ≤ P` | `(2√q − b − c)/R` | rise for `(√q − b)/R`, fall for `(√q − c)/R` |
| `√q > P` | `D/P + ((P − b)² + (P − c)²)/(2 R P)` | rise for `(P − b)/R`, hold for `(q − P²)/(R P)`, fall for `(P − c)/R` |

If `D < D₀`, mirror: the same with `−D, −b, −c` and `N` for `P`. No case has to be made for a start that moves the wrong
way, or for a joint that brakes past its target and comes back: the signs of `b`, `c` and `D − D₀` say it. With
`b = c = 0` the table gives the **trapezoid** (a triangle for short moves) and, one derivative higher, the **S-curve** of a
change of speed: the times of [chapter 1](#a-change-of-speed-a-hold-a-change-of-speed), there `τ(x)` for a change by `x`.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/trapezoid-dark.gif">
  <img src="media/trapezoid-light.gif" width="700" alt="Animated plot: as the distance grows from 0.05 m to 4 m, the fastest velocity profile grows as a triangle until it touches the velocity limit at 1 m, then widens into a trapezoid; the shaded area under it is the distance">
</picture>
</div>

**Which durations are blocked.** If `b` or `c` is at least 0, the furthest motion gets further with more time. If both
are negative it first loses ground: its peak is below 0. It then reaches less than `D` between the two times at which
`most(T) = D`, and these are

    (−b − c − 2√q)/R    and    (−b − c + 2√q)/R,

the second one later if the way back holds at `P`. So if both ends have the same sign, and `D` lies between `D₀` and the
way of stopping and starting again, `(b² + c²)/(2R)` in that direction, one stretch of durations is blocked. In all
other cases every duration from `T*` on is possible. In words: a joint that passes through with too little way to cover
can pass straight through or stop, go back and come again. In between, even full braking covers too much.

**Example.** `D = 0`, `b = c = 1`, all limits 1: 0 s is possible, and then everything from 4 s on.

**A motion of a given duration** needs no mix here. Go from `b` to a level `L` at the full rate, stay, and go to `c` at
the full rate. With `S = R T` the integral is `G(L)/R` with

    G(L) = L S − ½ (L − b)|L − b| − ½ (L − c)|L − c|,

which grows with `L`. (The two ramps can have the same direction, for example speed
0 to 1/2 to 1. The three phases of a *fastest* motion cannot say that.)

**Each way of being blocked is one interval.** Up to a constant `R · most(T)` is the largest value of `p k − p²` over
`p ≤ P`, with `k = S + b + c`. A maximum of straight lines in `k` is convex, and a convex function is below a given
number on one interval only. So a duration is blocked in one of three ways, too short for the change from `b` to `c`,
too short of `D`, or too far beyond it, and each way holds on one interval. The search of [chapter 6](#6-several-joints)
rests on that.

**Proved:** `Velocity1D.fastest_isLeast`, `Velocity1D.withDuration_within_iff`; `Ramp.exists_moves_iff` (the interval),
`Ramp.fastest_isLeast`, `Ramp.exists_moves_iff_gaps` and `Ramp.gap_signs` (the blocked durations); with equal limits
`PositionState1D.fastest_isLeast`, `PositionState1D.exists_motion_iff`, `VelocityState1D.fastest_isLeast`;
`Position1D.exists_moves_iff` and `Jerk1D.exists_changes_iff` (from 0 to 0 every longer duration is possible). Program: `fast`.

## 3. Position with a jerk limit

Now two integrals are fixed, that of the acceleration (`vf − v0`) and that of the speed (`D`), and the speed is limited
too.

### From rest to rest

Rise to a peak speed `w` on the S-curve, cruise, and fall on its mirror image. Rise and fall together cover
`w · τ(w)`. So

- if `v_max · τ(v_max) ≤ D`, the peak is `v_max` and `T* = τ(v_max) + D/v_max`;
- otherwise there is no cruise, `T* = 2 τ(w)`, and `w` solves `w · τ(w) = D`: `w = (D √J / 2)^(2/3)` if that is at
  most `A²/J`, else `w = (−A²/J + √(A⁴/J² + 4 A D)) / 2`.

A program returns it as four numbers: ramps of length `r`, holds `h`, a cruise `c` and the jerk `k`. The seven phases
last `r, h, r, c, r, h, r` with the jerks `k, 0, −k, 0, −k, 0, k`. The peak acceleration is `k r`, the peak speed
`k r (r + h)`, the distance `k r (r + h)(2r + h + c)`, and the time `4r + 2h + c`.

[`rest.rt`](../rattle/fast/src/rest.rt) of `fast` calculates the peak acceleration `p = k r` and the times multiplied by
`J`, in floats, and checks nothing afterwards: a small error only makes the motion the fastest one for a way and a speed limit
that are nearly the given ones. Which case it is, a product tells: with no hold and no cruise a motion goes at most `2 m³/J²`
far, with `m` the smaller of `A` and `√(v_max J)`. Only then a cube root is needed. Where `p` is held at `A`, `x = A + J h` solves
`x (x + A) = q` for `q = D J²/A`, and `x = √(q + A²/4) − A/2` loses little, since `q ≥ 2 A²`. A limit that is
missing gets a number that no motion as short as the answer reaches, from a guess of its time that is never too short.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/media/fastest-dark.gif">
  <img src="../examples/media/fastest-light.gif" width="700" alt="Speed, acceleration and jerk of a 1 m move that takes 1.483 s, each touching its dashed limit. Three attempts then try to arrive 2 % sooner, in 1.454 s, with more speed, more acceleration or more jerk; each breaks that limit">
</picture>
</div>

**Why nothing is faster.** Let `M` be the greatest speed of some motion. Its speed never exceeds the S-curve that rises
from 0 to `M` in `τ(M)`:

- Suppose the acceleration at the time `t` is `α ≥ J (τ(M) − t)`. It cannot vanish faster than in `α/J`, and until then
  the speed rises by at least `α²/(2J)`, which is at least what the S-curve still has to gain. The speed never passes
  `M`, so it is below the S-curve now.
- Otherwise every acceleration before `t` was at most `min(A, J s, J (τ(M) − s))`, which is the S-curve's. So is the
  speed.

The same holds backwards from the end. So the motion takes at least `2 τ(M)`, and covers at most `M (T − τ(M))`.
Then `T ≥ max(2 τ(M), τ(M) + D/M)`, which is least at the peak speed above, because `τ(M)/M` falls as `M` grows.

The same move against 240 others that keep the same limits, up to rounding. Some of them are ahead for a moment, but
those overshoot and have to come back. The theorem covers every motion there is, not only these.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/media/race-dark.gif">
  <img src="../examples/media/race-light.gif" width="700" alt="A race over one metre, from rest to rest. A blue dot, the proved move, comes to rest at 1 m after 1.483 s. 240 grey dots, other moves within the same limits, all come to rest later; some are ahead for a moment but overshoot. The times before 1.483 s are shaded: no move within the limits ends there, which is a theorem">
</picture>
</div>

### The settled speed

An acceleration cannot be dropped at once. A joint with `a0 > 0` has at least the acceleration `a0 − J t` until `a0/J`,
so its speed rises by at least `a0²/(2J)` whatever it does. So the **settled speeds**

    v0 + a0|a0|/(2J)    and, backwards in time from the target,    vf − af|af|/(2J)

have to be within the speed limits, or no motion longer than `|a0|/J` (or `|af|/J`) keeps them. If they are, a motion
exists for every distance: take `a0` off, stop, wait, cover the rest from rest to rest, and build up the end state.

### The furthest motion of a duration

From here on time stays in seconds, and distances, speeds, accelerations and their limits are divided by `J`. That makes
the jerk limit 1. `P` and `N` are the sizes of `a_max` and `a_min`; they are the same number for equal limits.

Leave the speed limit out at first. The acceleration has to stay between two lines,

    max(−N, a0 − t, af − (T − t))  ≤  a(t)  ≤  min(P, a0 + t, af + (T − t)),

and its integral is given. To get far, be fast early. So follow the upper line, then a falling line of slope −1, then
the lower line:

    rise to p,  hold for h at P,  fall to −z,  hold for k at −N,  rise to af.

There is one position of the falling line for which the integral is right. **No motion of this duration goes further.**
Compare any other motion with it, by the difference of the accelerations: at first the other one is not above the upper
line, so the difference is at most 0. Along the falling line the other one falls no faster, so the difference grows. At
last the other one is not below the lower line, so it is at least 0. So the difference of the speeds starts at 0, falls,
rises, and ends at 0. It is never positive: the other motion is nowhere faster.

If this motion passes `v_max`, it does so where the acceleration is zero on the falling line, as the settled speeds are
within the limits. Then the falling line is cut there: ramp to `v_max`, cruise for `c`, ramp down. The same comparison
holds for each ramp.

**In numbers.** Extend the first and the last rise to acceleration zero. The speeds there are the settled speeds of the
rising lines,

    l = v0 − a0²/2,    r = vf − af²/2,

and `m = l + p² + p h = r + z² + z k` is the speed where the falling line passes acceleration zero. With
`T = 2(p + z) + h + k + c + af − a0`, and the distance corrected for the two extensions,

    W = D + l a0 − r af + (a0³ − af³)/6,

the motion covers `D` exactly if

    2W = (m + l)(2p + h) + (m + r)(2z + k) + 2 m c.

(Each half of the extended motion is symmetric in time, so it covers its mean end speed times its duration.)

### Which durations are possible

For a given `T` no equation of higher degree is needed. Let `S = T + a0 − af` and `c' = r − l`. The furthest motion
without the speed limit is the first row that applies:

| Case | `p` | `z` | `h` | `k` |
|---|---|---|---|---|
| `S = 0`: one rising line | `a0` | `−a0` | `0` | `0` |
| no hold: `S²/4 − N S ≤ c' ≤ P S − S²/4` | `S/4 + c'/S` | `S/4 − c'/S` | `0` | `0` |
| both holds: `(P+N)² − N S ≤ c' ≤ P S − (P+N)²` | `P` | `N` | `(c' + N S − (P+N)²)/(P+N)` | `(P S − c' − (P+N)²)/(P+N)` |
| hold at the top: `(P − N) S/2 ≤ c'` | `P` | `√(P S − c') − P` | `S − 2√(P S − c')` | `0` |
| hold at the bottom: otherwise | `√(N S + c') − N` | `N` | `0` | `S − 2√(N S + c')` |

A motion of this duration joins the two states exactly if `S ≥ 0`, `−N S ≤ c' ≤ P S` (with `c' = 0` if `S = 0`), `a0 ≤ p`
and `−af ≤ z`. If then `p > 0`, `z > 0` and `m > v_max`, the ramps and the cruise at `v_max` take its place: to gain the
speed `g` from acceleration zero under the limit `A`, the switch is `min(A, √g)` and the hold `max(0, g/A − A)`, with
`g = v_max − l` and `P` for the first ramp and `g = v_max − r` and `N` for the last.

The distance of this motion is `most(T)`, that of the mirrored one gives `least(T)`, and the **test of a duration** is
`least(T) ≤ D ≤ most(T)`: comparisons and square roots only. The motion of exactly this duration is the mix. Each of the
two has at most seven phases, so the mix has at most 13.

### The least time

`T*` is the first `T` that passes the test, and there `D` is at one of the two ends. Put in the case, and the lengths
can be eliminated. With `c' = r − l` as before:

| At the first contact | Equation |
|---|---|
| no hold, `x = p + z` | `x⁴ + 4(l + r) x² − 4 W x − c'² = 0`, `p = (x + c'/x)/2`, `z = (x − c'/x)/2`; or `x = 0` with `c' = W = 0`, one rising line |
| hold at the top, `y = z` | `(l + r + y²)(P² + c' + y²) + 2 P y (2r + y²) − 2 P W = 0`, `h = (c' + y² − P²)/P` |
| hold at the bottom, `y = p` | the same with `l` and `r`, and `P` and `N`, exchanged |
| both holds | `(P+N) m² + P N (P+N) m + P N (P l + N r) − N l² − P r² − 2 P N W = 0` |
| cruise | the rest of the distance at `v_max` |

Each is a polynomial of degree at most four in one unknown, so a joint and its mirror image have finitely many candidate
times, and `T*` is the least of them whose phases fit. **The case `x = 0` matters only for a move of no duration**: a
rising line that takes time is also a falling line of the mirrored joint.

**The program does not find these roots.** They serve the proof, and an independent checker of the tests. A program asks the test
above for one `T` after another and narrows `T` down ([chapter 7](#7-from-real-numbers-to-binary64)).

**Without end accelerations** (`a0 = af = 0`, equal limits) the furthest motion is that of [chapter 1](#a-change-of-speed-a-hold-a-change-of-speed): a change
from `v0` to a peak `m`, a hold, and a change to `vf`. Without the hold it lasts `R(m) = τ(|m − v0|) + τ(|m − vf|)` and covers

    B(m) = ( (m + v0) τ(|m − v0|) + (m + vf) τ(|m − vf|) ) / 2.

If `D` is beyond the direct ramp from `v0` to `vf`, the peak is the *first* root of `B(m) = D` above both speeds, or
`v_max` with a cruise. The first, because `B` can fall before it rises:
for a joint that moves backwards at both ends. An example of a blocked duration: `v0 = vf = 1`, `V = A = 2`, `J = 1`,
`D = 7/4` is possible in 2 s, not in 4 s, and again in 6 s.

### Levels, and the gap between them

One number describes all the furthest motions of a joint. Read the motion in the direction in which `r ≥ l` (otherwise
backwards in time), and call `y = z + k` its **level**. Every other length follows from the level, and the duration
grows with it. The solvers think in levels, and two facts about them are used again and again.

**Some levels are no motions.** The first phase rises from `a0`, so the peak must not be below `a0`. If `a0 > 0` and

    g = a0² − (r − l) > 0,

the levels strictly between `−√g` and `√g` have a peak below `a0`. So no motion at all takes a duration between those of
the two ends, which are `4√g` apart (more if the trough has to be held on the upper side). For example, with
`v0 = vf = 0`, `a0 = af = 1` and all limits 1 nothing lasts between 0 s and 4 s, wherever it ends: the acceleration has
to come down to −1 and back. Levels below `−af` are no motions either. The first level is that of the **direct motion**,
the quickest one between the two states.

**What a little more time brings.** Let the falling line start at the speed `v₁` with the acceleration `a₁` and last
`t`. If the duration grows by a little `δ`, the furthest distance grows by `s δ` with

    s = v₁ + a₁ t/2 = m + p z/2    (the second for a line from p to −z).

This is the **waiting speed**. If it is negative, more time loses ground.

### One check of the least time

That a duration is possible is one test. That no shorter one is would take a search, but a few levels say it as well.
In the units of this chapter, with equal limits, let `F(y)` be twice the furthest way of the level `y` without a cruise,
to be compared with `2W`. It changes by `2 s` for each unit of the duration, `s` the waiting speed.

**The zones.** `s` falls with the level up to one level, and grows after it. So up to there `F`, over the duration, lies
below its tangents, and after it above them. With `z = y` below zero, `s` falls exactly

- while the peak is held (`A² ≤ c' + y²`): for `4 y ≤ −A`;
- while it is free: for `c'² ≤ 12 y² (y² + c')`.

**The crest.** So `F` has at most one greatest value inside, where `s = 0` in the first zone. The two equations of
[places 4 and 5](#the-five-places) give it, with `y = −q`:

- held, `q = (A/2 + √(A²/4 − 4r))/2`, if `16 r ≤ A²` and `A² ≤ c' + q²`;
- free, `q² = (√((8r − c')² − 48 r²) − (8r − c'))/6`, if the root is real, `8r ≤ c'`, `r + q² ≥ 0` and `c' + q² ≤ A²`.

Where the inner root is zero (held: `16 r = A²`; free: `(8r − c')² = 48 r²`), `s` can touch zero there without a change of sign.
Then this level is no greatest value, and `F` grows on through it. Asking it as well does no harm.

**Nothing earlier.** Let `F` be below `2W` at the first level, at the crest, if it lies between, and at a level `b`. Then
it is below `2W` at every level between, and no motion takes less time than `b`. At `v_max` the same holds for a cruise
that ends short of `D`. A gap splits the levels: up to it as above, and behind it from its end on, in the direction that
is still short of `D`; one direction is enough.

In place of the exact crest any level of the first zone will do. If its waiting speed is `s`, and the levels to be
excluded span the time `t`, no `F` in the first zone is more than `2|s|t` above the one there; beyond that zone the miss at `b`
counts as before. At `b` a computed miss must be larger than its own error, and at the level used in place of the crest
it must be larger than the sum of its own error and `2|s|t`.

**The reading** in which `r ≥ l` is free to choose at `r = l`, but for one case. A single rising line from `a0` to `af`
with `a0 ≤ af < 0` has no level there; it has one when read backwards.

**The first root is the least time.** Up to the crest `F` is `2W` at one duration at most, and so it is after a
miss in the second zone, or in the first where `s ≤ 0`. (One duration is one level, but for `r = l`: there the levels from
`−A` to 0 are all the same motion.) So the least time is that of a level `b` with `F(b) = 2W`

- if a level of the first zone at or after `b` is beyond `2W`, or `b` is in the first zone with `s ≥ 0`, the crest itself
  included (at `r = l` such a `b` is the first motion);
- or if the levels up to one with `s ≤ 0`, or in the second zone, miss `2W`, and `b` comes after it.

`F` need not reach `2W` at all, for its levels end at `v_max`. If the last one, with the peak speed `v_max`, is short of `2W`, a
cruise after it makes up the rest. If it is beyond `2W`, a cruise does not help, since it only adds distance.

**Near the root.** The miss is a polynomial times a positive factor, one of four. Which one depends on the row:
[the least time](#the-least-time) has those without a hold, with a held peak and with both holds, each for the levels
where that row applies, and the cruise, of at least 0 s, has a line. Let the size `|G(x)|` of the polynomial at a computed `x` be
at most `d`, and its slope at least `σ > 0` on all of `x − δ` to `x + δ`, with `d ≤ σ δ`. Then it has exactly one root in this
interval, within `d/σ` of `x`. The root is a level only if it is also in the range of the row. The slopes over the interval
have lower bounds in numbers at `x`.

**The first motion.** Every motion takes at least the time of the first level, wherever it ends, and at least
`|af − a0|`. If the first motion ends at `D`, or as near to it as is asked, it is the answer. Where the end speeds are
met only up to an error, a lower bound of `c'` gives a lower bound of that time.

**A group** has no common duration below what one of its joints needs. If `T` is this bound rounded up, every common duration
is larger than the binary64 number before `T`, also where a joint arrives at `T` only within the tolerance. If every joint
has a motion of exactly the duration `T`, then `T` is the least common duration among the binary64 numbers. With gaps the
bound goes up in steps: from a duration that nothing is below, to the next one that a single joint allows.

**Proved**, all for limits per direction and any jerk limit: `Directional.Upper.greatest` (nothing goes further),
`Directional.joins_iff`, `Directional.free_unique`, `Directional.reach_isGreatest`, `Directional.feasible_iff` (the
test), `Directional.accel_phased` (at most 12 switch times), `Directional.root_iff_upper`, `Directional.root_finite`,
`Directional.closed_isLeast`, `Directional.tClosed_eq_min'` (the least time is the least of the finite list),
`Directional.rest_missing` (the case `x = 0`), `Recovery.eventually_motion` (every long enough duration). From rest to
rest `PositionJerk1D.fastest_isLeast`, without end accelerations `PositionJerkState1D.fastest_isLeast`. The check, for
equal limits, is in [`LeastTime`](../lean/Trajectories/LeastTime.lean): `early_tangent`, `late_tangent` (the zones),
`held_crest`, `free_crest`, `clear_closed` (the crest), `clear_computed` (any level near it, with errors),
`nothing_earlier`, `nothing_earlier_gap`, `root_least`, `root_least_early`, `root_near` with `free_level`, `held_level`, `both_level` and
`free_slope`, `held_slope`, `both_slope`, `first_le`, `change_le`, `first_answer`, and `units_iff` for any jerk limit; for
a group `Durations.common_step`, `Durations.before_rounded_up`, `Durations.rounded_up_isLeast`. Program: `fast`.

### A window at the target

Let a motion end with a speed in `[w1, w2]` and at a position in `[d1(t), d2(t)]`, where `t` is its duration: both position
bounds may change with it. The start keeps the limits also while its acceleration is taken off at full jerk
([the settled speed](#the-settled-speed)), and the end acceleration `af` is within its own limits. What is the least time?

The pairs (end speed, end position) that motions of the duration `t` reach form a convex set, since a mix of two motions is a
motion. It lies aslant: to a higher end speed there is always a motion that goes at least as far. So as long as it misses the
window and then meets it, at the least time one of four motions ends in the window:

1. one to the corner `(w2, d1)`, fast and near;
2. one to the corner `(w1, d2)`, slow and far;
3. the one with a single peak: up at full jerk, held at the acceleration limit if it gets there, down at full jerk. It is the
   only motion of its duration that ends so fast, so it has one parameter, the duration;
4. its mirror, down and up.

At the other two corners motion 3 or 4 does the same. In 1 and 2 the position is the furthest or the least one for that end
speed at its duration. So its duration solves the equation of the furthest motion ([with a jerk
limit](#the-furthest-motion-of-a-duration), [without one](#the-ramp-problem)), or of its mirror, with the bound at that same duration, `d1(t)` or `d2(t)`, in place of a fixed distance. If the bound moves, this need
not be the least time to the point where the motion ends: a shorter motion can reach that point when the bound is not there yet.
Motions 3 and 4 end on the edge of the window, a root for the speed or for the position, or they are the single ramp of the
duration `|af − a0|/j`. Without a jerk limit 3 is the speed that rises at the full rate from the start to the end, 4 the one
that falls, and the first of both is no motion at all.

**What the window needs.** It may have any size and shape, also none in one direction, and may move, grow or shrink with the
duration, without jumps. But `w1` and `w2` have to be end speeds that keep the limits: the speed itself, and with a jerk limit also
its settled speed `w − af |af|/(2j)`, read backwards in time, at which a ramp from acceleration zero to `af` begins. How the axis
could go on after the end does not matter. So the window has to lie in the interval

    max(v_min, v_min + af |af|/(2j)) ≤ w ≤ min(v_max, v_max + af |af|/(2j))

(without a jerk limit in `v_min ≤ w ≤ v_max`). In position control the library refuses a target outside this interval, for the
limits that count: those given, or those raised for a start a hair beyond them ([the specification](../spec/motion.md)).

**Cutting a wider window** off there can change the problem, and its least time. Only a motion shorter than `|af|/j` can end outside
the interval, one whose acceleration is never zero, and the cut drops it. With all limits 1, the start at the speed −15/16 and the
acceleration 1/2, and `af = 1`, the interval begins at −1/2. A single ramp of 1/2 ends at the speed −9/16 and the position −37/96.
With `d1 = d2 = −37/96` it is the first motion to end in the speeds from −9/16 to −1/2, and it does not end in what the cut leaves.
Without a jerk limit no motion ends outside the interval, so there the cut changes nothing.

Of a window that is not cut the list can miss the shortest motion: from rest over the distance 100, with `v_max = a_max = 1` and no
jerk limit, the least time to a speed from 9/10 to 11/10 is 100.5, at the speed 1. The corner at 11/10 has no motion, and the one at
9/10 takes 100.505.

**When the list is finite.** If each position bound is always on one of finitely many lines `p + q t` with `v_min < q < v_max`, the
list has finitely many durations. A line is a target at rest for speeds that are all less by `q`. At `q = v_max` this fails: an axis
that starts and ends at `v_max` and has to be at `d(t) = v_max t` does so at every duration, at the furthest position each time.

**Proved** for limits per direction, with any jerk limit and without one, in [`Window`](../lean/Trajectories/Window.lean):
`search` (the least time of the list is the least time of all motions), `listed_finite`, `exists_least`, `crest_unique`,
`trough_unique`, `rise_unique`, `fall_unique`, and `not_uncut` (the example). The speeds of the window are fixed there. No program
uses it yet.

**From a later duration on, and for speeds that change.** If no motion of the duration `o` ends in the window, the least
duration after `o` at which one does belongs to one of the four motions too. So a joint that waits for others takes its next
possible time from the same motions. The speeds `w1(t)`, `w2(t)` may change with the duration as well; a corner is then the
one of the duration in question. For let `W(t)` be `w2(t)`, or the speed of motion 3 if that is less. Some motion of the
duration `t` ends in the window exactly if

- motion 3 ends at least as fast as `w1(t)`, and motion 4 at most as fast as `w2(t)`;
- the furthest motion to the speed `W(t)` gets to `d1(t)`, and in the mirror image the same holds for `d2(t)`.

Each of these compares two numbers that change without jumps. Between a duration at which all hold and an earlier one at
which one fails there is one at which all hold and one is an equality. Then motion 3 or 4 ends in the window, or a corner is
reached.

This is not proved, and no program uses it.

## 4. Where the least time jumps

Fix the end states and move the target. `T*(D)` is the time of the first level that reaches `D`. So it can jump only at
the end of a motion that gets further than all that take a little longer: a target just beyond that end has to wait for
a much slower motion, a **detour**. Rounding errors put targets there, since a target is often computed as the end of a
motion.

### The five places

In each of the two directions:

| | The motion | Why a little more time does not help |
|---|---|---|
| 1 | The **direct motion**, the quickest one between the two states | Its waiting speed is negative. A joint that rolls backwards all the way ends further back if it takes longer. |
| 2 | The last one **before the gap** of durations that nothing takes | There is no motion that takes a little longer. |
| 3 | The first one **after the gap** | As 1: its waiting speed is negative. |
| 4 | The **furthest motion of its duration**, with the peak held at the limit | Its waiting speed is zero and falls. The furthest distance has a crest here. |
| 5 | The same without a hold | As 4. |

Without a jerk limit, and in velocity control, only place 1 exists: where `D` crosses `D₀` and `b`, `c` have the same
strict sign. There the peak of the furthest motion is below 0 at first. For `b = c = −2`, `R = 1` and a limit of 10,
`T*` is 0 at `D = 0`, goes to 0 from one side, and to 8 from the other.

**Motions 1 to 3** have one ramp of the acceleration each way, or a single one. With `G⁺ = (a0² + af²)/2 + J (vf − v0)`
and `G⁻ = (a0² + af²)/2 − J (vf − v0)` the direct motion goes to `±√G⁺` or `±√G⁻` and from there to `af`, with a hold if
that is past a limit. If `a0` and `af` have the same sign, say both positive, and `0 < G⁻ < min(a0², af²)`, there are
three such motions: the direct one, the one that goes to `+√G⁻`, before the gap, and the one that goes to `−√G⁻`, after
it. If `−√G⁻` is below `a_min`, the last one goes to `a_min` and holds it for `(G⁻ − a_min²)/(|a_min| J)`.

A motion with one ramp each way becomes one with three in two ways, by a new ramp at the start or at the end, so it has
two waiting speeds. With `t₀`, `t₁` the lengths of its first and last ramp:

    s₀ = v0 + a0 t₀/2,    s₁ = vf − af t₁/2.

A single ramp through zero, or from or to zero, has `s₀ = v0 + a0 T/2` and `s₁ = v0 + a0|a0|/(2J)`.

**Motions 4 and 5, the crests,** have three ramps and the waiting speed 0. Read them so that the last ramp rises to
`af > 0`; the acceleration goes up to `p`, down to `q > 0` and up to `af`. Then `z = −q`, `m = r + q²` in units of the
jerk, and `s = 0` says `p q = 2(r + q²)`. With `p² = q² + r − l` for a free peak, or `p = P` for one that is held:

    free:   3 q⁴ + (8 r − c') q² + 4 r² = 0,  c' = r − l;        held:   q² − P q/2 + r = 0,  q > P/4.

| Place | `T*` jumps for a target just above the end | just below it |
|---|---|---|
| 1, also a single ramp with `a0 af ≤ 0` | `s₀ < 0` and `s₁ < 0` | `s₀ > 0` and `s₁ > 0` |
| 2 | `s₀ > 0` and `s₁ > 0` | `s₀ < 0` and `s₁ < 0` |
| 3, with the trough held or not | `s₀ < 0` and `s₁ < 0` | `s₀ > 0` and `s₁ > 0` |
| a single ramp with `a0 af > 0`, or equal states with `a0 = af ≠ 0`: places 1 and 2 together | always | always |
| 4 and 5 | if the crest is read with the signs as given | if they are changed |

On the other side of place 2 a quicker motion gets there, so `T*` does not jump. With waiting speeds of opposite signs
there is no jump. If one of them is zero, the motion is a crest too, and the last row decides, or `T*` only rises
steeply there, like a square root. The speed limits move no place: along these motions the speed is extreme where the
acceleration is zero, and those are the settled speeds.

Examples with `J = 1` and `|a| ≤ 3` (the last one `|a| ≤ 1`):

| `v0 a0 vf af` | the motion ends at | `s₀`, `s₁` | `T*` there, just below, just above |
|---|---|---|---|
| `0 0 0 0` | 0 after 0 s | 0, 0 | 0, small, small: no jump |
| `1 0 1.5 1` | 7/6 after 1 s | 1, 1 | 1, **4.60**, 1 |
| `5 −1 5 1` | 28/3 after 2 s | 4, 4.5 | 2, **8.81**, 2 |
| `−3 0 0.5 1` | −29/6 after 3 s | −3, 0: a crest | 3, 3, **5.32** |
| `0.5 1 0.5 1` | 0 after 0 s | | 0, **6**, **6** |

**What is known of this list.** The table is derived by hand and compared with an exact reference; it is not a theorem.
That there is no sixth place is the result of a search and not of a proof: [a scan](../tests/random/jumps/scan.c) that asks
only for the least time, and knows no formula, found 16,177 jumps between 30,000 random pairs of states, and each lies
at one of the five (2026-12-25). [A test](../tests/random/stress_directional_jumps.py) compares the table with the exact least
time on both sides of every such end.

### A rounding error must not cost a detour

At these places the least time for a displacement `e` next to the one that was asked can be far shorter. The
conditions under which a motion to `e` is an answer are [in the specification](../spec/motion.md#promise-a-target-next-to-a-jump). The reasons:

- **The end of the motion is within the tolerance.** Alone this admits wrong programs. The tolerance grows with the
  speed limit, so for a small move under a large limit a motion the wrong way, or none at all, ends within it.
- **`e` is the end of a motion of the list, or the binary64 number next to it, and `D` is beyond it.** Otherwise a
  slightly quicker answer for a slightly nearer target would do anywhere.
- **The least time really jumps there, by a share of at least `2⁻¹⁰`.** With end speeds of `10⁻¹⁰⁰` it jumps by some
  `10⁻⁹⁴ s`. That is a jump, but what is gained came from the ordinary slope of `T*`.
- **`e` is a rounding error of the two positions away, `2⁻⁴⁹ (|p0| + |pf|)`.** The positions count and not their
  difference, because a difference of large numbers is itself rounded. In velocity control, 1 + 0.015 is off by
  `9.8·10⁻¹⁷`, 29 times `2⁻⁵² · 0.015`.
- **It is also at most `2⁻¹⁰ |D|` away.** Between two positions near `2³¹` that differ by one step, a rounding error of
  the positions is larger than the move. With this condition `e` has the sign of `D` and nearly its length: a nearby
  answer never goes the wrong way, stops half-way or stands still.

**Where a detour stays.** A single ramp with `a0 af > 0` is the only motion of its duration, with none for a while
before and after. If its end is no binary64 number, both neighbours need the detour, and there is no `e`. It takes
`2J(vf − v0) = ±(af² − a0²)` exactly, or nearly so. And next to displacement 0 the last condition leaves no room.
Between two equal states the direct motion is no motion at all, so a target a hair behind keeps its long way round. For
one joint the planner in floating point therefore looks for the shortest motion that ends within a share of the errors that count, and not only for one that ends exactly at the target. Where the limits differ by direction, an error counts there up to a
share of the smaller speed limit only, also for a motion that never goes that way: at that speed a longer way would be worth more time than an answer may be late, and one
bound for both directions is enough for the search. For the first
two the library also [solves once more under limits raised by a hair](../spec/motion.md#promise-a-start-next-to-a-jump) if they are equal
in both directions. That avoids many of these detours, and in the tests of 2026-12-25 it avoided all: the solver
alone took one at 833 of 841 single ramps, and at 246 of 10,428 targets at or near displacement 0.

**Why the raise is that small.** The states of a raised motion have to be accepted again as a start, which may pass a limit
by a share of `10⁻¹²`. The settled speed `v + a|a|/(2j)` is the critical one: the raise of `v_max` counts once in it and
that of `j` twice. With 1024 steps of `2⁻⁵²` and the error of the solver it passes `v_max` by at most
`3·1024·2⁻⁵² + 2⁻⁴³ ≈ 8·10⁻¹³`, and the rest is room for the rounding of the state. From about 1330 steps on there is none.
Near `10⁹` the raise stops, since no limit from there on is accepted.

**Why the raise seldom costs a second solve.** One joint may get a raise only under the conditions of the
[specification](../spec/motion.md#promise-a-start-next-to-a-jump). The planner tries once more under raised limits only where its search met such a jump, and keeps that
answer if it is shorter by a factor of `1 + 2⁻¹⁰`, or where it found nothing under the limits as given: there a rounded state on the way can leave
no motion that ends within the errors.

That the short motion is found wherever it is allowed is tested.

## 5. Stopping, and getting back within the limits

### Braking

From **any** state with `|v0| ≤ v_max`, `|a0| ≤ a_max` and the settled speed within `v_max` there is a stop that keeps
speed, acceleration and jerk within their limits at every instant, and takes at most

```
T_stop = v_max / a_max + 2 · a_max / j        e.g. 1 m/s, 10 m/s², 1000 m/s³  →  120 ms
```

Take the acceleration off, then stop with an S-curve. Without the third condition there is no stop at all. With limits
per direction, `P = a_max` and `N = |a_min|`, the bound is `max(v_max/N + N/j, |v_min|/P + P/j) + max(P, N)/j`.

**The fastest stop is velocity control to rest,** the ramp problem of chapter 2 with `c = 0` and `D = −v0`. Nothing more
has to be said about the speed limits. Let `w = v0 + a0|a0|/(2j)` be the settled speed. If `w = 0`, taking the
acceleration off at the full jerk, in `|a0|/j`, is the whole stop. If not, take `w < 0` (else mirror). The first jerk is
then positive. While the acceleration is negative, the speed falls from `v0` to `w`; from then on it rises to 0. So it
stays between `v0`, `w` and 0, which are all within the limits. The explicit stop for `w ≠ 0`, with `b = −sign(w) a0`:

    q = sign(w) j v0 + b²/2,    p = √q, or the acceleration limit in this direction if that is less,
    ramp to p for (p − b)/j,    hold for (q − p²)/(j p),    ramp to 0 for p/j.

**Rounding keeps the limits exactly.** A stop from a state within the limits must not pass one by a rounding error, nor take longer than the
least one. The program takes the formula in exact numbers and rounds `p` and each of the three lengths **down**. Then no ramp goes past its peak and
no hold sheds more speed than there is, so nothing has to be checked afterwards, and the time is never longer than the least one. What is lost is
a little of the change of speed, which is less than the end may miss.

The hold is computed as if the first ramp had reached `p` exactly. So its rounding cannot make the stop longer, and it costs the end no more than
the other roundings do, also where that ramp starts far on the other side of 0.

**Any other change of the speed to one that is held is the same formula** with `v0 − vf` for `v0`: `D = vf − v0` and still `c = 0`. The program for the
stop answers it too, so no search is left there. Rounding down has a price where the acceleration alone nearly gives the change: with `w` next to 0
the peak is `√(j·|w|)`, so a rounding `δ` of the speed can cost the time `2·√(δ/j)`. With `δ = 16u·|a0|²/j` that is `8·√u` of `|a0|/j`, less than
`10⁻⁷`. It counts only against motions that end beside the target.

**A guess and two signs give each of these numbers.** Division and square root in floating point give a word that is at most a step beside the one asked
for. The word `w` is the right one for a length `m/d` if `m − w·d ≥ 0` and `m − w'·d < 0` for the next word `w'`, and for `√q` if `q − w² ≥ 0` and
`q − w'² < 0`. Pairs of floats tell these signs with a bound of their error, and where the bound does not suffice, as at most ties, the exact numbers do.
Both give the same words, since there is only one that fits.

**Proved:** `Brake.exists_stop`, `Brake.exists_stop_iff`, `Brake.optimal_stop`, `BrakeN.all_stop` (several joints, by
the largest bound), `Recovery.exists_stop`.

### The way back

A state outside the limits first has to get back: to a speed, an acceleration and a settled speed within them. On the
way the excess of the acceleration has to fall as fast as the jerk allows, and the speed may pass its limit no further
than removing the acceleration forces it to.

Say `a0 > a_max`, or `a0` is within its limits and the speed or the settled speed is above `v_max`. The other cases are
the mirror image. The fastest way back lets the acceleration fall at the full jerk, and then holds it. With

    w = 2j (v0 − v_max) + a0²,    u = 2j (v0 − v_min) + a0² − a_max²,

| | when | ramp | hold | ends with |
|---|---|---|---|---|
| only the acceleration is outside | `a0 > a_max`, `u > 0`, `w ≤ 0` | `(a0 − a_max)/j` | – | `a = a_max` |
| the same, and far too slow | `a0 > a_max`, `u ≤ 0` | `(a0 − a_max)/j` | `−u/(2 j a_max)` | `a = a_max`, `v = v_min` |
| too fast by a little | otherwise, `w ≤ a_min²` | `(a0 + √w)/j` | – | `v = v_max` |
| too fast by more | otherwise | `(a0 − a_min)/j` | `(w − a_min²)/(2 j \|a_min\|)` | `v = v_max`, `a = a_min` |

Why it is the fastest: the acceleration cannot fall faster than the ramp, and must not fall below `a_min`. Integrate
those two facts, and no motion has shed more speed by any given time.

With all limits 1: speed 2 without acceleration takes 1.5 s (ramp 1, hold 0.5); speed 0 with the acceleration 2 takes
3.5 s, and passes speed 2 on the way.

**The table needs a wide speed range,** one that holds a ramp from either acceleration limit to zero:
`2j (v_max − v_min) ≥ max(a_max, |a_min|)²`. At either speed limit the acceleration pointing into the interval needs
`a²/(2j)` of speed to reach zero. The library caps each acceleration magnitude for the return at
`√(2j (v_max − v_min))` rounded down. For equal limits this is `2√(j v_max)` rounded down. On reflection the
intervals become `[−v_max, −v_min]` and `[−a_max, −a_min]`. For example, with both intervals [−1, 2] and jerk 2,
from (3, 0) the last row gives 0.5 s of ramp and 0.75 s of hold. From (−2, 0) the reflected third row gives 1 s.
Without a jerk limit the library takes equal limits and brakes for `(v0 − v_max)/|a_min|`.

After the way back the main part has the usual [time and endpoint bounds](../spec/motion.md#promise-the-least-time-on-the-target).
A slower way back can give a shorter whole ([an example](#without-a-jerk-limit-as-the-limit-of-it)).

**Proved:** `Recovery.recovery_isLeast` (a fastest way back exists, for any limits), `Recovery.recoveryTime_isLeast`
(the table), `Recovery.recovery_no_jerk`, `Recovery.recovery_then_motion`. Program: `recovery`.

## 6. Several joints

### The least common duration

Joints that arrive together need a duration that is possible for each of them. From rest to rest every longer duration
is possible, because a joint can wait at its target, so the slowest joint decides: `T_S = max Tᵢ*`.

In motion this is false, because a duration can be blocked. One joint has to come back to its own state,
`D = v0 = vf = 0` and `a0 = af = 1`, with all limits 1. It can do so in 0 s, or from 4 s on. Another one moves from rest
to rest over 1 with the same limits and needs 3.17 s. Together they take 4 s.

A common duration always exists if every state is within its limits with its settled speed: each joint can stop, wait as
long as needed, and go on, so it has every long enough duration. The least one is attained: what a sequence of possible
durations converges to is possible too.

**A finite search over the real numbers.** The set of possible durations of a joint begins and ends only at a duration
at which `D` touches the end of the interval of distances, and those are the finitely many roots of chapter 3. So `T_S`
is the least of all roots of all joints that is possible for every joint. The durations without a common motion are
those below `T_S` and those inside finitely many blocked intervals between roots.

**Proved:** `Sync.allMove_isLeast` and `SyncGeneral.sync_isLeast_of_rest` (rest to rest), `ManyAxes.blocked_jerk_common`
(the example), `ManyAxes.sync_exists_isLeast`, `DirectionalSync.tSync_isLeast_search`, `DirectionalSync.notMem_iff`,
`DirectionalSync.gaps_lt`.

### How many durations are blocked

For one joint with a jerk limit: at most four intervals, two for each direction, besides the durations that are too
short to join the two states or lie in the [gap between two levels](#levels-and-the-gap-between-them), which no target
can change. This holds for limits per direction, under two conditions:

- `v_min < 0 < v_max`.
- Both states are within the limits with their [settled speeds](#the-settled-speed), `v0 + a0 |a0|/(2J)` for the start
  and, because it is read backwards in time, `vf − af |af|/(2J)` for the target. A state can fail this and still have a
  motion: with all limits 1, the acceleration 1 held for 0.05 s leads from 0.9 to 0.95 m/s, and the settled speed of
  that start is 1.4 m/s. Nothing is proved about the number of intervals for such states.

The reason is the shape of the furthest way over the duration. As long as the motion has no cruise the way grows at the
[waiting speed](#levels-and-the-gap-between-them). That one first falls and then grows ([the
zones](#one-check-of-the-least-time)), so this part of the way is first concave and then convex. In the concave part the
way is above `D` on one interval, in the convex part below `D` on one. With a cruise it grows at `v_max` in a straight
line. That slope can be smaller than the one just before: from rest to rest with all limits 1 the way is `T³/32` up to 4
s and `T − 2` from there on, and its slope falls from 1.5 to 1. So the whole is not convex, but the line only rises, and
once the way is past `D` there it stays so. As the time grows a direction can be shut, open, shut and open for good, and
no more. Up to the level 0
only the peak or only the trough can reach its limit, never both, and so two different limits change nothing there.
From level 0 on the way of two ramps lies above its tangents whatever the two limits are.

With equal limits a direction is shut on one interval only from the first duration on at which its acceleration passes
zero while it falls.

**Proved:** `Openings.two_pieces` (a direction), `Openings.blocked_four` (a joint), `Blocked.tangent` (the two ramps),
`Blocked.blocked_two` (equal limits), all at jerk limit 1, which is a [choice of
units](#the-furthest-motion-of-a-duration).

### How the program searches

Every joint has a least time of its own, and no common duration is below the greatest of them. So the program asks all joints for a motion of that duration. A joint that
has none is blocked there and names a later time, up to which it stays blocked, and all are asked for that one. **The durations that are blocked in one way have no hole**, so no
possible duration is skipped; next to a tie, where a joint may just miss its target, the next two sections say what counts. The times are guesses in floats. The answer
is trusted for nothing: each motion is checked by itself, and the check goes over the durations before it once more.

### Next to a tie, without a jerk limit

In time `t` a joint may miss its place by `w + k·t + r`. Here `w` is the caller's distance, `k` is `2⁻⁴⁸` of the speed limit and `r` is a rounding of the
two positions, 0 between two states at rest. The speed at the end is that of the target. A motion that is compared with an answer counts if it ends at
that speed too and misses its place by no more than half of `w + k·t + r`.

The planner adds `w` and `r` in two words and rounds down. If the sum leaves its range it keeps `w` alone.
Between two rests it compares both words of the displacement with `w` so that a joint exactly at the boundary can stay still.

Take the one ramp from speed to speed. It takes `S`, and let the target be `X` past its end. With the faster end speed `M`, a joint that has `x` longer
than `S` gets at most `M·x + a·x²/4` past that end, or past the speed limit a straight line that touches this parabola. So the direction of `X` is blocked for `x` if

    X  >  M·x + a·x²/4 + (w + k·(S + x) + r)/2 .

The right side is convex in `x`. If the target is out of reach at two durations, it is so at all between them, and a test at both ends proves the whole stretch
([`parabola.rt`](../rattle/fast/src/parabola.rt)). The other direction is the same, mirrored, with limits that differ by direction too. There `M` can be
below 0, and the joint has to turn before it comes back: it is blocked between the two roots of the parabola. So each direction blocks one stretch at most, and a joint two.

The program starts at the longest `S` and takes the latest end of a stretch in which one of the joints is, then the next from there. Each step leaves one
stretch for good, so `2 n` steps are enough for `n` joints ([`parabola_group.rt`](../rattle/fast/src/parabola_group.rt)). The roots need no proof, because each step is tested: a
wrong root only makes it say no. They are computed for 0.735 of the tolerance. The proof that nothing counts needs half of it and that a motion lands the whole, so
there is room on both sides for the roundings, and both tests are in plain floats, with the lower halves of the largest terms.

The end of a blocked stretch is a time at which the tolerance is just used up. One step of Newton's method from there gives the time at which the target itself is reached. If that is
later by no more than a `2⁻³⁹`th, the joints go there, and the tolerance is kept for the next time that they are asked. Else the target is next to a jump.

**The usual request needs no search.** Take the motion that rises to one peak and falls again, or holds the speed limit, straight to the target. If it lasts `T` and its speed is `z`
at the peak, a joint that has only `(1 − 2⁻³⁹)·T` gets short of the target by about `2⁻³⁹·T·z`. Where that is more than the joint may miss and the peak is clear of
both ends, the right side above says at two durations, that of the ramp and `(1 − 2⁻³⁹)·T`, that nothing shorter counts. Four compares of floats decide that
(`leads` in [`parabola.rt`](../rattle/fast/src/parabola.rt), proved in [`ParabolaLeads`](../rattle/fast/proofs/ParabolaLeads.antt)). In a group the joint that takes
longest this way is compared so, and of the others only that they land. From rest to rest the same proof covers the formula by itself. All other requests go through the search.

**Why a share of the limit,** and not of the motion's own speed: with one number for the whole request the right side above is one parabola. With the greatest speed on
the way in its place the tolerance changes with the motion that it is asked of, and two durations no longer say anything of those between.

**Proved:** in AnTT, for real numbers in [`ParabolaWay`](../rattle/fast/proofs/ParabolaWay.antt), for one step of the program in
[`ParabolaShut`](../rattle/fast/proofs/ParabolaShut.antt), that a motion lands and that none that counts is shorter in
[`ParabolaLands`](../rattle/fast/proofs/ParabolaLands.antt), and for a group in [`ParabolaGroup`](../rattle/fast/proofs/ParabolaGroup.antt).

**With a jerk limit** the search goes from opening to opening. Fix a joint, a time `T` and a direction. Among the motions of that time, take the one
that gets furthest. Its way grows with the end speed, so only the fastest end that is allowed counts or, if the time does not reach that one, the
fastest end there is. The joint is open at `T` if and only if this motion reaches the target in both directions. So there are two reasons to be shut in
each direction: the speed is not gained, or the way is too short. If a joint is shut, the search goes to the time at which its reason ends, and it is done
when all joints are open.

When a reason ends is the root of a function of the time whose bend is known, so Newton's rule goes to it from one side. `b` and `f` are the
accelerations at the ends, `p` and `z` the two peaks, `E = p² − z²`, and times are multiplied by the jerk limit:

| Function | Shape | Where it changes |
|---|---|---|
| speed gained by the fastest end | falls, then rises | one peak, `E = p²` |
| way of the furthest motion, end fixed | concave, then convex | `p² + 4pz + z² = 0`; with one peak held at its limit, the other one at a quarter of that below 0 |
| the same, while the fastest end is out of reach | concave, then convex | `3p = f` |

**With limits per direction** the first peak has one limit and the last peak the other, and the table stays the same with the limit of the peak that is held.
In both cases there is one exception: if the larger peak reaches its limit while the other one is between 0.268 and 0.25 of it below 0, the way is
convex for a moment, then concave again. So a piece of time that is tested ends there.

A piece of time is shut if the function stays below the target on it. For the speed the program asks that at both ends of the piece. For the way it uses a bound that is convex in the time, below.
One pair of errors holds for a whole piece, of the speed and of the way for each second. It is what counts against an answer, which is the same at every time, and for the roundings a little more: 0.004 of that
and at most 0.013 of what the acceleration in question allows an answer at one of the two ends, the one where that is more. It need not be the later one: the way that is left
asks for a larger acceleration in a shorter time. A piece need not start where the last opening was found exactly. It starts a little before, and the reason before it is tested up to there.

So a time that is not shut in one piece is walked from its last time to its first: what is shown for its end stays shown, and a shorter piece is easier to show.
The bound of the way says how far back it gets, and the next piece ends there. A piece that shows nothing is made shorter, by its ratio if it is a wide one, and after one that is
shown the next one is as wide as that and wider.

**Any ramps give a bound of the way.** Let the time be `T = x + h + L + k + y` with five parts that are not below 0, `b` and `f` the accelerations at both ends, `a` and
`n` the limits up and down, and a jerk of 1. In the first `x` the acceleration is at most what full jerk makes of `b`, and in the next `h` at most `a`. Seen from the end,
the same holds for the last `y` and `k`. That bounds the speed after `x + h` and before `k + y`, by `w` and `z`, and the way covered in these parts. Between them the
speed is a function with a slope that changes by no more than 1 for each unit of time, so it covers at most `L (w + z)/2 + L³/12`. The sum is a bound for *every* motion of the
time, whatever the parts are, and with those of the furthest motion it is its way. So nothing has to be known of the parts that a program takes. If the end may be as fast as
it likes, `y` and `k` are 0, and the acceleration only has to come back to `f`: then the bound is `L (w + L (f/2 + L/3))` for what follows the first two parts.

**At the limit `V` of the speed** the middle part is counted in three pieces: up to the limit in a time `g`, at it, and from it in a time `j`. The speed at the end of the first
piece is at most `V`, so by the same rule the piece covers at most `g (w + V)/2 + g³/12`, and the last one at most `j (z + V)/2 + j³/12`. What is between them covers at most `V` in each unit
of time. The sum is a bound for any `g` and `j` that are not below 0 and are together no longer than `L`.

**From one time to an earlier one.** Keep `x` and `y`, and let `h`, `k` and `L` get no longer. Then the bound is a convex function of the time. With an end that is free it is one
but for what the end bends it: at most half of `−f − 2L` times the square of the step, with the shorter `L`, where that is above 0. So if it is below 0 at the later time, and at the earlier
one by more than that bend, it is below 0 at every time between. With an end that is given there is no bend, and below 0 at both is enough. At the limit of the speed `g` and `j` stay the same too, and
the shorter `L` still has to hold both. The program
goes back from the last time of a piece so: it takes the ramps of the furthest motion, shortens the longest of the holds and `L`, and asks for the bound at both times. In
floats the bound is raised by what all its roundings are worth together, counted in the speeds between the parts.

**Tested on numbers, not proved:** the three shapes, on millions of random pairs of end states. No joint had more than 2 gaps. The search needs neither for its answers,
since the test of a piece decides, and it refuses where it does not get through.

**Where one joint sets the time.** Far from every jump the group arrives when its slowest joint does, and that joint alone shows that nothing
shorter would do: if it has no motion in all that its wait leaves of the times before, the others need not be asked. So only the joint that
seems to need longest is planned by itself, and each of the others is asked for one motion of the time that this leaves it. If one of them cannot,
that one is planned next, three joints at most. If the joint that set the time may have a shorter motion after all, the search above decides.

**Proved:** in AnTT that one joint is enough, in [`Arrivals`](../rattle/fast/proofs/Arrivals.antt). For the search by openings: that no motion that counts takes
a time that it rules out, for one joint in [`gaps.rt`](../rattle/fast/src/gaps.rt). The bound for any ramps is in
[`AnyRamps`](../rattle/fast/lemmas/LeastTime/AnyRamps.antt), and the times between two in [`BetweenTimes`](../rattle/fast/lemmas/LeastTime/BetweenTimes.antt).

### Next to a tie, with a jerk limit

For one joint alone the full test is the one above: from one opening to the next, whether the joint is shut up to the time of the answer. The openings
are guesses with the misses that count, and each piece between them is tested.

**At the first opening** [one joint](../rattle/fast/src/one.rt) uses the same search under equal limits and [limits per direction](../rattle/fast/src/sided.rt).
At that time the target is at an end of the interval of ways, up to the allowed misses. The joint finds the two furthest rows and their shares
as in a group. It tries the row with the larger share first, then the other if needed. Taking one row keeps the jerk at zero or at a limit.
When both ends have nearly the same nonzero acceleration, the difference of two rounded accelerations can lose much of a short ramp's time.
A hold at a peak can carry the remaining time. The tests of the landing, the limits and the earlier times apply to the row as it stands.

With equal limits the formula from rest to rest comes first. In motion the planner tries the quickest row to the target before looking for the first opening.

**Of two right answers the shorter one.** An answer may miss the target by all that the table of the specification allows. Against it count only the
motions that end within half of that. After its state was rounded, the rest of a motion can end a hair outside of this half. Then the detour that
ends exactly at the target is right too. So the first motion that is found is the answer only if nothing that ends within 97/100 of what an answer may
miss is shorter. At the first opening the test counts half of what an answer may miss, with a margin for rounding.

**Far from every jump** two looks at the furthest way do the same as the full test. Read the motions so that the joint first goes towards the
target, and let the errors allow `e` of the speed at the end and `p t` of the position after the time `t`.

- **A motion that ends faster or slower by `y` moves the furthest way by at most `|y| t`.** Change its end evenly over the time: this is again a
  motion, and the change of the way is at most that. So a motion of the time `t` that ends inside of the errors is no further than the furthest one
  that ends exactly at the target's speed, plus `(e + p) t`.
- **Along the levels the furthest way falls first and then grows.** If it is short of the target by more than `(e + p) T` at the first level and at
  one that lasts at least `T`, it is so between them. If the joint waits before the first level can end, the way may have a crest there, so it must
  fall from the first level on, or grow up to the level 0, or miss by enough up to there.
- **Before the first level** only motions with nearly one peak end at nearly the target's speed. From a peak `P` on they are shorter by about
  `e / P` at most, so the first level has to miss by that much more.

The level that lasts long enough may be a guess: it is tested. Where the joint would reach the speed limit first, or hold both peaks, that motion takes
the place of the second look. If one of these says no, the full test decides.

**Proved:** in AnTT, for the program with its roundings, in [`ClearFar`](../rattle/fast/proofs/ClearFar.antt), and for each step in
[`ClearYes`](../rattle/fast/proofs/ClearYes.antt).

### At least so long, and whole cycles

With a **minimum duration** the same search starts there: the least possible duration from `t_min` on is `t_min` itself
or the end of a blocked interval. Rounding the fastest duration up would be wrong, since what comes out can be blocked.
With the joint of chapter 2 (0 s, or 4 s and more), a minimum of 1 s gives 4 s.

With **whole cycles** of length `δ` the search runs over the numbers `k δ`. The motion lasts the least binary64 number
that is not below the exact product `k δ`. The rounded product can be just below it, and a refusal at a duration says
nothing about later ones. The same joint with `δ = 0.75 s` takes 6 cycles.

For about half of all `k` the instant `k δ` is then a little before the end `T` of the motion, for example for `k = 3`
and `δ = 0.1`. A control loop that compares the two would be finished one cycle late. So with whole cycles it counts an
instant that is before `T`, but after the binary64 number before `T`, as `T` itself: in cycle `k` the state is the
target, and the motion is finished.

**When joints begin at different times**, because some have to get back within their limits first, joint `i` has `T − T_r,i`
for its motion, where its way back takes `T_r,i`. The search asks every joint, and one that has no motion for its duration
names a later `T`.

**The planner in doubles** does not trust its search here either. It goes over the arrivals once more, from the first one that is allowed:
a joint is blocked from what its wait leaves of this arrival up to some later duration, by the test of the section before. So every
arrival before that duration has passed is out, and the walk goes on at the next one that is allowed. The time of a joint is the last
binary64 number that is not above the exact `T − T_r,i`.

**Proved:** `DirectionalSync.search_isLeast`, `DirectionalSync.discrete_search`, `MinDuration.example_min_duration`,
`MinDuration.example_discrete`. In AnTT for the planner in doubles, without a jerk limit:
the pace in [`Pace`](../rattle/fast/proofs/Pace.antt), the walk in [`Arrivals`](../rattle/fast/proofs/Arrivals.antt).

### On a straight line

Joints stay on the line `pᵢ = p0ᵢ + uᵢ s` if one number `s(t)` drives them all, and that needs start and target states
in the same proportion `uᵢ`. A joint with `uᵢ = 0` stands still and sets no limit. For every other one each limit,
divided by `uᵢ`, is a limit on `s`. A joint with `uᵢ < 0` gives its lower limit to the upper side. So **a line is one
joint** with these limits, taken over the joints with `uᵢ ≠ 0`:

    V⁺ = min over i of max(v_minᵢ/uᵢ, v_maxᵢ/uᵢ),    V⁻ = max over i of min(v_minᵢ/uᵢ, v_maxᵢ/uᵢ),    J = min over i of jᵢ/|uᵢ|,

the acceleration like the speed, and everything of chapter 3 applies to it. A motion on the line is never faster than
arriving together, and often slower. With `D = (10, 10)`, speed limits `(1, 100)` and acceleration limits `(10, 0.5)`
without a jerk limit, arriving together takes 10.1 s and the line 12 s. There can also be no motion on it although each
joint has one: the tightest speed limit and the tightest jerk limit may come from different joints, and then the settled
speed of the line is past its limit.

From rest to rest the limits of the line are quotients, in general no binary64 numbers. They are rounded down, which
keeps every joint within its own limits and makes the least time longer by a share of at most `2⁻⁵²`. So a line that
needs just under 7000 s can be refused as too long.

**Proved:** `DirectionalLine.line_motion_iff`, `DirectionalLine.line_isLeast`, `DirectionalLine.tSync_le_line`,
`PhaseSync.example_time`, `PhaseSync.example_line`, `PhaseSync.scalar_infeasible`.

### A limit that is not there

The planner computes with finite limits, so a number stands in for a missing one. The answer is right if no motion as fast needs more. A motion of the time `T` starts at `a0`,
ends at `af`, and changes its acceleration by at most `J` per second, so at every instant

    |a| ≤ (|a0| + |af| + J T)/2,    |v| ≤ (|v0| + |vf| + a T)/2  with a the smaller of a_max and the first bound.

A speed limit `V` bounds the acceleration too, however long the motion takes. Building up an acceleration `g` and taking
it off again changes the speed by `g²/J`, less what the ends already have, and there is only the room from `−V` to `V`:

    g² ≤ 2 V J + (a0² + af²)/2.

These bounds, for a guess of the time, are the numbers that stand in. The answer counts only if they also hold for its own time, with room for rounding; else its time is the next guess.
By position with a jerk limit the end may miss a share of the speed limit, so there the number for a missing one must not be too large either ([chapter 11](../spec/motion.md#11-all-tolerances)).
What 8 times the answer's time reaches is not enough as a bound. Next to a jump of the least time the short way takes far less time than one that turns round. Under a number for the short way
its end may miss too little, and under one for the long way the short way counts. So a number up to 32 times `|v| + a²/(2J)`, with the larger speed and acceleration of the two ends, will do as well. A number of `10⁹` or more is no limit that the planner takes. Where the bounds ask for one the answer is the error `LimitRange`, also if a motion needs less: the bounds are not sharp.

## 7. From real numbers to binary64

How close the answers come is in [one table of the specification](../spec/motion.md#11-all-tolerances). This chapter
says how the programs get there, and why the bounds have the form that they have.

### Decide exactly, round once

**A binary64 number is a fraction,** so sums, products and comparisons of inputs can be done without rounding. Only
square roots are left, and a comparison does not need the root: the sign of `q + s√g` follows from the signs of `q` and
`s`, and if they differ from comparing `q²` with `s² g`. A cruise has two roots. Its test has the form `x ≥ s√g + t√h`
with `s, t ≥ 0`: for `x ≥ 0` square it, and one root is left. So the test of a duration in chapter 3 is exact for every
fraction `T`, also at a jump, where the smallest error would pick the wrong side.

**A sample of one joint is mostly found without exact numbers.** Each number on the way from the start of the
motion to the state is held as the sum of two binary64 numbers, with a proved bound on what that sum is off by: about
`2⁻⁸⁸` of the size of its terms and `2⁻¹⁷⁰`. If every number within the bound rounds toward zero to the same word, that
is the word of the exact one. The test for that never says yes wrongly, but it can miss some cases. It is sure to say
yes if the first number is from `2⁻¹⁰⁰⁰` to below `2¹⁰⁰⁰` in size and the bound is less than the size of the second, or
if the first is below `2¹⁰⁰⁰` in size and the bound and the second are both 0. Where the exact number is itself a
binary64 number, those a little nearer to 0 round to the word before it, however small the bound is. So a second pass
over the same steps looks at each one for what it loses. Where it finds that nothing was lost, the sum is exact, and the
bound is 0. It may miss that: products of two floats other than 0 count as lost up to `2⁻⁹⁶⁰`, even if they are exact,
and so does half of a product if the factor that is halved has no half, such as `2⁻¹⁰⁷⁴`. Then the bound stays. Where
this does not tell either, the state is computed with exact numbers. The same bound decides on which side of a switch between two phases a time lies.

Without a jerk limit the proof is in [`Quick.antt`](../rattle/motion/proofs/Quick.antt), and holds for the scale 1, for
motions whose words `p0` to `w2` are up to `2¹⁰⁰` in size, and for times from 0 to `2¹⁰⁰` but not −0.0.

With a jerk limit `j` the pairs walk over the length `σ = j·t`, phase by phase. They hold the acceleration `a`, and of
the speed and the position only what the motion adds: `w = 2·j·(v − v0)` and `q = 6·j²·(p − p0 − v0·t)`. A phase of the
length `l` with the jerk `k·j`, where `k` is −1, 0 or 1, turns `a` into `a' = a + k·l`, adds `l·(a' + a)` to `w`, and
`l·(3·w + l·(a' + 2·a))` to `q`. That needs no division. The speed is divided by `2·j` at the end, and the position by 6
and twice by `j`. A sixth is not a binary64 number, so a quotient counts as exact only if the product with the divisor
gives the dividend back. Each phase adds at most `40·2⁻¹⁰⁰` of the size of the terms to the error, which stays below
`2⁻⁹¹` of it up to the last division. After the end of a motion that holds the place that it reaches, its duration is
added up from the phases. It is not taken as `t` less what is left of `t`, because the error of that grows with `t`.
The proofs are in [`Curving.antt`](../rattle/motion/lemmas/Curving.antt), for one phase,
[`Curve.antt`](../rattle/motion/proofs/Curve.antt) and [`Walking.antt`](../rattle/motion/proofs/Walking.antt). They hold
for `j` from `2⁻⁶⁰` to `2⁶⁰`, for motions whose other words but `lim` are up to `2⁶⁰` in size, and for times from 0 to
`2⁶⁰` but not −0.0. All else is found with exact numbers. So are the last moments before a stop, where the speed is so
close to 0 that its last digit is finer than the bound.

**So is a sample of a joint that moves in a group.** Its words name phases that hold only if none has a negative length, so all lengths of a level or a row are found on pairs
before the walk, and a sample from its end on or at its start looks at them too. Under position control without a jerk limit
the first phase may last longer than the motion. Then the joint has one acceleration, and no other length is looked at. Every
word is read, also those that the kind of the motion does not use: a motion that is not well formed has no answer here, and
is refused as before. The walk is the one above, over one level, or over two rows with up to seven phases whose results are mixed by the
weight. Position control without a jerk limit walks with the speed in the place of the acceleration. A joint without
a jerk limit under velocity control, and one whose speed jumps, have one phase. What the walk adds is multiplied by the joint's
scale `num/den`, and its start is added last. Next to a switch, within the error of the lengths, there is no answer. The
proofs are in [`Quick.antt`](../rattle/shared_motion/proofs/Quick.antt) of `shared_motion` and the files that it uses. They hold for the
rate `j` from `2⁻⁶⁰` to `2⁶⁰`, a duration up to `2⁵⁰` s, a weight from 0 to 1, a denominator from `2⁻⁴⁰` to `2⁴⁰`, a numerator up to
`2⁴⁰` and other words up to `2⁶⁰` in size, and for times from 0 to `2⁶⁰` but not −0.0. At the time 0 a joint whose speed or
acceleration jumps there is left out. Where the pairs do not tell, exact numbers decide.

**Three numbers are told by a formula where that walk loses too much.** Its bound is a part of the largest terms, so it is too wide for a
small result of large ones, and for a speed that is a float exactly.

- **Near the end** of a motion of two rows, with less than half of it left, the speed and the acceleration are counted from the end. The speed `E` with
  which a row ends does not depend on the time. For a row that turns the acceleration `b` into `p`, holds that for the length `h`, turns it into `−z`,
  holds that for `l` and ends with `f`,

      2·j·E = 2·j·v₀ + 2p·(p + h) − 2z·(z + l) + f² − b²,

  for the row that starts upward, with the other sign of the last four terms for the other. The hold that is not among the words is what the others
  leave of `j·T`. The last ramps, walked from the end, then take away what the row still gains, and only two small numbers are left to subtract. The two rows do not end with the same `E`:
  their words are rounded, and `E` is the speed that these words give, not the target. So it is computed and not taken from the request.
- **Early** in such a motion no more of a phase is taken than the time that has passed. So the sizes are those of what has been added, and not those of
  the whole row. Both are asked for what the walk has not told, in the first pass and in the second: a row whose ramps fill the whole time has a hold of
  length 0, and only the second pass, which knows what is exact, tells that it is not negative.
- **On a hold at the speed limit** of rows 3 and 4 of a motion of its own the speed is a sum of a few products of words, and none of them is of the time.

The sums of products are held as three floats ([`triple.rt`](../rattle/pairs/src/triple.rt)), with one more for what is lost, about `2⁻¹⁵⁰` of the
largest term: two would lose the digits that are left when the terms cancel. The proofs are in
[`Triple.antt`](../rattle/pairs/proofs/Triple.antt), [`Closing.antt`](../rattle/shared_motion/proofs/Closing.antt) for `E`,
[`Nearing.antt`](../rattle/shared_motion/proofs/Nearing.antt) and [`Coasting.antt`](../rattle/motion/proofs/Coasting.antt).
Without a formula stay the last moments of a motion that ends at rest: there the speed itself is next to 0.

**So is a control cycle that follows a motion,** for one joint and for each joint of several. After `k ≤ 2⁵³` cycles the time `k·δ` is a
product of two binary64 numbers, so one pair holds it exactly. Once the cycle time has changed, the time is a whole number of ticks of `2⁻⁷²` s.
Its leading and its other bits are two floats, and their sum is the time unless they are too many for that. The walk to that time gives the state, and says in which phase the time lies and whether the motion
has ended. So the jerk needs no walk of its own. In a group that moves in whole cycles a time past the binary64 number before
the end, but not past the end, is first moved to the end. If one of the three is not told, all are found as before. Two cases need no bound: a weight of 0 or 1 takes one of the two
rows as it is, and two rows with the same exact acceleration have it in the mix too. In a joint that sets the arrival time of its group these hold for
many cycles in a row. The proofs are in [`Clock.antt`](../rattle/joint_modes/proofs/Clock.antt) of `joint_modes`.

**Before that walk, a state strictly inside a motion is summed over its switches,** which needs no walk and does the same steps for every
motion, so four joints are read side by side. The rate of a row changes at a switch `s_k` by `c_k`. With `x_k = max(0, s − s_k)` for the
length `s = j·t` the row adds `Σ c_k·x_k` to the acceleration, `Σ c_k·x_k²` to `2·j` times the speed and `Σ c_k·x_k³` to `6·j²` times
the position. The three switches before the hold that is left over are counted from the start and the three after it from the end, so no
two large sums cancel. The bound is `2⁻⁸⁰` of the size of the largest term, for all steps at once. A joint is told if no word is negative, no
switch is within the bound and each number rounds to one word. Otherwise the walk above decides for that joint. An
acceleration on a hold and a jerk are often a binary64 number exactly, above all with limits of few digits, and no bound tells those. So
for the weight `c` they are computed as `c·(up + down) − down`, each step with what it loses, and are known if that is 0. For a joint of a
group with a jerk limit whose row takes the first acceleration away at the start and builds the last one up at the end, this holds only
between these two ramps. Joints under velocity control, on a line at another scale or without a jerk limit on a motion of their own always take the walk.
Before its first switch a motion is one polynomial: with the rate `r` of the first ramp the acceleration is `b + r·j·t`, and so on. There that is
taken instead of the sum. Its bound is a part of what the numbers are by then and not of the whole motion, so it also tells in the first
milliseconds after a start from rest, which are all that a loop asks for if it plans in every cycle. A row of a group that would first take an
acceleration away begins with its next ramp if there is none. Without a jerk limit the speed is on a ramp, and the place is the polynomial that the speed is with one. The product `j·t` of two floats is a pair
exactly. So where `r` is 1 or −1, the acceleration there is known without an error, and without a jerk limit the speed on a first ramp from rest.
The bound does not tell a speed or a place that is a float exactly. There that happens where the limits have few digits and the time is a whole number of
parts `2⁻ⁿ` of a second, as in a cycle of `2⁻¹⁵ s`: without a jerk limit the place `t²/2` is one each time, and the walk decides nearly all of these states.
After a way back the time counts from the start of the main part, for a sample and for a cycle.
The walk needs fewer steps for one joint than the sum does. So a joint's own motion takes the walk alone in the `sample` of one joint, in the cycles
of its controller, and in a cycle for several joints where the four lanes did not tell. A joint that was planned with a least duration or for whole cycles follows a
motion of a group, also alone, and its controller asks the switches first. For a motion of a group without a way back the C function
`motion_move_sample` asks them and then walks by itself, and `sample` of `outside_joints`, which it calls only on a motion with a way back, walks without asking them. Four joints are read
side by side only if their motions began in the same cycle, are of one kind and have no way back, and the settings of the loop ask for no whole cycles. Else a
cycle asks for each joint of a group by itself.
Words up to `2¹⁰⁰` in size are read this way, and `j` from `2⁻⁶⁰`, at times from `2⁻⁵⁹` s on. For a joint of a group the duration is at most `2⁵⁰` s
and the time before the end by more than a part of `10⁻¹³` of it. For a joint's own motion the duration is between `2⁻⁵⁰` and `2¹⁰⁰` s. The proofs are in [`Group.antt`](../rattle/switches/proofs/Group.antt), [`Rows.antt`](../rattle/switches/proofs/Rows.antt), [`Start.antt`](../rattle/switches/proofs/Start.antt) and [`Finds.antt`](../rattle/switches/proofs/Finds.antt)
of `switches`, and for motions of one joint in [`Ones.antt`](../rattle/switches/proofs/Ones.antt).

**On a motion with a way back** the main part begins at the sum of two binary64 numbers, and the time since then is a difference of two pairs.
Both are taken only if nothing is lost, so the pair that the main part is walked to is the time itself. Before that time the way back is walked
as a motion of its own. A sample, a jerk and a cycle do the same. The proofs are in [`Paired.antt`](../rattle/outside/proofs/Paired.antt) of
`outside`, and in [`Jerk.antt`](../rattle/outside_joints/proofs/Jerk.antt) and [`Clock.antt`](../rattle/outside_joints/proofs/Clock.antt) of `outside_joints`.

**The way back into the limits is found in the same manner,** its times and the state in which it ends. Each number there is such a sum with
its bound: a sum or a product adds `2⁻¹⁰⁰` of the size of its terms and `2⁻²⁰⁰` to what the errors of its operands can make, and takes one and
a half times the result, or keeps the bound 0 if nothing was lost. A time is guessed in floats, and it is the right word if its number times the rate is
not past what the time has to cover, and that of the next word is. A step is computed with exact numbers
if the bound does not tell one of its comparisons, or if its guess is not the word that they ask for, also where that is only one word away. The proofs see the exact value of each such number, so the bounds are treated once, in
[`Close.antt`](../rattle/recovery/proofs/Close.antt), and the steps above them are exact algebra
([`recovery`](../rattle/recovery/src/quick.rt), [`outside`](../rattle/outside/src/quick.rt)). Numbers past `2⁹⁸` count as unknown.

**The accepted limits are at least `10⁻⁶`,** although the theorems need only positive ones: the proofs divide by them,
and bound each quotient and each rounding error with it.

### One joint by a formula, without a test of its own

A test of an answer costs more than the answer. From rest to rest with a jerk limit none is needed: the answer is in plain floats
([`one.rt`](../rattle/fast/src/one.rt)). The words are those of chapter 3: a cube root or a square root, a quotient, and what is left of the way for the
cruise. Every step adds terms of one sign or takes away less than it keeps, so the end is off by a few units of `2⁻⁵³` of the way, and the table allows a share
of `2⁻⁴³`. Nothing jumps between two states at rest, and only motions to the very target count as shorter.

**Proved** ([how](#from-rest-to-rest)).

**Without a jerk limit** an ordinary request of one joint is planned with one look and one test. After the one ramp only the direction of what is left of the way
can be blocked, and by one stretch at most. So one time is left to try, and the test of the step before shows that nothing shorter counts.

### An error is a share of the motion

The first contracts bounded the errors at the end by a share of the *limits*. That admits wrong programs. From rest over
`2⁻²⁰` (about a millionth) under limits near `5·10⁸` the fastest motion takes 1/32 s, and an allowed error of `2⁻⁴³` of
the speed limit times that is twice the way. A program that stands still for 1/32 s meets such a contract. So does one
that moves the wrong way.

So the bounds are shares of what the motion itself does. The errors are a share of the **pace**: the speeds at both ends, and every change of speed along the motion, added up without
sign. The shorter motions that an answer is compared with are measured by speeds that are known before the motion: those at both ends, with what their accelerations can add.

**Without a jerk limit** the bound is a share of the limit again, `2⁻⁴⁸·V·T`, because [one parabola](#next-to-a-tie-without-a-jerk-limit) then answers for all times at once. The
program that stands still still meets such a contract, but only for a target that is no further away than that: 4 fm after a second at a limit of 1 m/s.

### Exactly the given duration

A motion that has to last exactly `T` is the mix of the furthest and the least one ([chapter
1](#how-far-a-joint-can-get-in-a-given-time)), so an answer can be two rows and a weight.

**One length is not stored.** In each row one hold, or the cruise, is *what the others leave of `T`*. So every row lasts
exactly `T`, by definition and without a rounding error, and joints that arrive together share one number.

**Proved:** `FixedDuration.feasible_iff`, `PositionJerkGeneral1D.exists_phased_motion`; for limits per direction
`Directional.feasible_iff`, and for a table of the furthest motions `DirectionalTable.side_far`, `DirectionalTable.side_near`,
`DirectionalTable.side_within`.

## 8. Blends through a corner

No program plans blends yet. How to move from `A` past a corner `B` to `C` without stopping, within limits on speed, acceleration and
jerk in the plane, is on [the page on blends](blends.md): the model, each result with its conditions, the proofs and what is open.

## 9. Open problems

- **Jumps of the least time:** a proof that there is no sixth place. An answer does not depend on it: it could only
  leave a detour.
- **No jerk limit as the limit of a growing one:** a proof for moves with accelerations at the ends, and a bound on what a
  smaller jerk limit can gain for a start outside the limits.
- **The way back in a narrow speed range:** an explicit fastest one without the cap. That one exists is proved.
- **Blends:** [the list on their page](blends.md#open).
