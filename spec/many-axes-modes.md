# Spec: many axes, synchronization modes and per-axis settings

ROADMAP: many-axes modes. This builds on [sync-ndof.md](sync-ndof.md), which defines time synchronization of jerk-limited
position control and proves in Lean that the earliest common duration exists whenever any common duration does.
This file adds the other modes, per-axis settings, what each axis does, and what still has to be proved.
[library-and-online-loop.md](library-and-online-loop.md) gives the types, sampling, the loop and the errors, which
apply to each axis here.

**Status:** the library has the part in *The first version* below. The rest of this file is the goal, of which
*What is already proved* lists the proved parts.

**Accepted input range (implemented only for that mode).** Each enabled axis follows the library spec's range: positive
`v_max, a_max, j_max` in `[1e-6, 1e9)` (the lower bound is kept because the solver proofs need bounded nonzero
divisors, reciprocals and rounding terms), finite positions, velocities and
accelerations obeying the state conditions, and a common trajectory duration `T ≤ 7e3 s`. Anything outside the
library's range or a disabled axis's finite-state condition is `ErrorInvalidInput`; a valid group whose common
duration exceeds `7e3 s` is `ErrorTrajectoryDuration` (replacing the old `1e13` cap). Accuracy bounds are
relative to the values and ulp-floored, as in the library and solver specs; fixed absolute decimals that
binary64 cannot hold at `1e9` are replaced (`docs/wide-limit-bounds.md`). The existing one-axis binaries have this
range and relative bounds.

## The first version

`plan_joints` in [`rattle/joint_modes`](../rattle/joint_modes/) (C: `motion_plan_joints`, Python:
`motion.plan_joints`) takes any number of joints, also from C and Python. Each has its own input, as for `plan` (control by position
or by velocity, current state, target, limits), and **one** mode. Off is a mode, not a second setting, so no setting is
ever ignored because of another one. The answer has one motion for each joint, in the same order, all starting at the
same instant. It is a layer over `plan`, `plan_axes` and `rattle/group_motion` ([group-motion.md](group-motion.md)) and finds no motion of its own. The loop that calls it once per
control cycle is [many-axes-loop.md](many-axes-loop.md).

| Mode | Python, C | What it promises |
|---|---|---|
| `Time` | `"time"`, 0 | The joint starts and arrives together with the other joints of its group, in the least time in which all of them can. |
| `IfNecessary` | `"time_if_necessary"`, 1 | Only as much synchronization as needed. A joint whose target is at rest (`vf = af = 0`) takes its own fastest motion and waits there. One that has to arrive moving cannot wait, so it is a `Time` joint. |
| `Line` | `"line"`, 2 | The joints of the group stay on the straight line between start and target, in the least time in which they can. If they cannot, the call says so. The joint is never sent another way without that being asked for. |
| `Independent` | `"independent"`, 3 | The joint's own fastest motion, whatever the others do. After its end its target is held: at rest it waits, and with `vf ≠ 0` it passes the target and goes on. |
| `Off` | `"off"`, 4 | The joint is not planned. It goes on at its current acceleration, as in *Disabled axes*. Target and limits are not used and may have any value; only the current state has to be finite. In C they still have to be initialized, as everything that a `const` pointer points to. |

A caller who wants *all* joints together as soon as one of them arrives moving, and not only the moving ones as `IfNecessary` has it, has the mode `"all_if_moving"`
(C: `MOTION_ALL_IF_MOVING`, 5). It is `Time` or `Independent`, chosen for the whole list: [loop-durations.md](loop-durations.md#all-together-as-soon-as-one-arrives-moving).

**The group.** The joints with `Time`, those with `Line`, and those with `IfNecessary` that arrive moving are one group.
A joint that **stands** is left out of it: zero velocity and acceleration at both ends, and in position control a target
where it is. Without a jerk limit (`j_max = ∞`) `plan` does not use the current acceleration, so it does not count here either, whatever its value is (changed after a review: such a joint
made the whole group an error although it had nothing to do). It stays where it is in every duration and on every line. Control may differ from joint to joint.

- A group of **one** joint has nothing to wait for: it takes its own fastest motion.
- A group of **several** joints that all go from rest to rest in position control under a finite `j_max`, all `Line` or none, gets
  `plan_axes`'s answer. Between two points at rest the straight line is always possible.
- **Any other group** starts or arrives moving, or has a joint controlled by velocity, or one without a jerk limit. It arrives together in the
  least time in which it can, by *All joints of a group* in [group-motion.md](group-motion.md). Its joints end at exactly the same duration,
  as one number. This can be later than the slowest joint needs alone: a joint at the speed 1 with the limits 1 and 1 that has to be where it is, at that speed, can do so
  at once or after 4 s, and not in between.
- A single joint with `Line` in such a group is on its line whatever it does, so it is planned with the others. **Two or more** move as one joint,
  their reference, by *A group with joints on a line* in [group-motion.md](group-motion.md), if their states are on one line. The other joints of the group arrive with them.

(Changed: before, any group but the first kind was the error `CommonDuration`, which said that the library could not plan it. Robots that are replanned while
they move are the usual case, and the solver for them is there now. So the error is gone. The error `Line` took its place for joints that move on a line, and since these are planned too, it only says that there is no motion on the line.)

**When a straight line is not possible.** Joints that move or have to arrive moving can stay on one line only if their
states are collinear (*Phase synchronization*). In binary64 that is tested with a stated share of the joint's own numbers, since a state that a controller sampled is rounded.
If they are not, or if the least limits of all of them leave no motion, the call has the error `Line` (or `LimitRange`, where a limit is missing and there might be a motion with 1e9 or more). (Changed: before, it was the error for every such group, whether or not there was a line.)
There is no fallback to `Time`, so nothing to report about one. The reason: a caller that asks for a line usually needs it, to pass an obstacle or to keep a tool on a path. A joint path
that leaves the line has to be asked for. The fallback of *Phase synchronization* stays the plan for a later version
only if the caller can see it in the answer.

**Settings for the duration.** Two settings are about the group, and are not read if there is none:

- `min_duration`: the group arrives at the first possible time that is not before this one, in seconds.
- `cycle`: the group arrives after a whole number of control cycles of this length, from `10⁻⁶` to `10³` s: the smallest number that is possible and not before
  `min_duration`. The answer gives the number.

In C, 0 is no setting. The promises are those of [duration-settings.md](duration-settings.md). With a setting, a group can be one joint. A joint
outside the group keeps its own fastest motion, since the setting is for those who arrive together. So with both settings at 0 nothing changes for a caller.

**After a joint's own end.** The trajectories have different ends if some joints are independent. A joint in position
control with `af ≠ 0` keeps accelerating after its end, and can pass its speed limit before the last joint ends. The call
then has the error `SpeedLimit` (`ErrorSynchronizationCalculation` above). The comparison is exact: with `T` the largest
exact duration, `|vf + af (T − Tᵢ)| ≤ v_max (1 + 10⁻¹²)` for every such joint. So without an error, the speed of every
joint in position control is at most `v_max (1 + 2·10⁻¹²)` until the last joint has ended. At `t = 0` the state is the one given. After that the target is still
held, and the caller has to plan again.

**Errors.** No joint gets a trajectory on an error.

| Error | When | Name in C |
|---|---|---|
| `InvalidInput` | no joint; a joint that `plan` refuses; an `Off` joint with a current state that is not finite; a group that is refused as a whole, such as for a setting out of range | `MOTION_INVALID_INPUT` (1) |
| `TrajectoryDuration` | a joint or the group needs more than `7000 s`, or has no motion in whole cycles up to there | `MOTION_TRAJECTORY_DURATION` (2) |
| `Line` | several joints have to stay on the line, and one of them is not on it, or they have no motion there within all their limits, or, from a start outside, no way back along it ([start-outside.md](start-outside.md), point 15) | `MOTION_NO_LINE` (3), in Python `NoLine` |
| `SpeedLimit` | a joint that has ended would pass its speed limit before the last one ends | `MOTION_SPEED_LIMIT` (4) |
| `NoMotion`, `Unbounded`, `LimitRange` | what `plan` answers for a joint alone that has an infinite or a zero limit ([unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#in-the-library)). `LimitRange` also when the group might be faster with 1e9 or more [where a joint has no limit](unlimited-and-zero-limits.md#joints-that-arrive-together) and its other joints do not need the time by themselves, or when joints on a line might need that much to have a motion there; since 2026-12-25 | `MOTION_NO_MOTION` (6), `MOTION_UNBOUNDED` (7), `MOTION_LIMIT_RANGE` (8) |

**Which joint.** An error also names one joint that caused it, by its place in the list from 0 on, so that a caller knows what
to change. The first release needs this: among many joints, "invalid input" alone cannot be acted on.

The table is about joints that start within their limits. If a joint starts outside ([start-outside.md](start-outside.md), point 10), its way back is asked first: an error of a way back names its joint, the first if several fail, also when an earlier joint has an error of the table. The way back of joints on a line comes before those of the other joints.
For example, a target past the speed limit for joint 0 and a way back of more than 7000 s for joint 1 give `TrajectoryDuration` with joint 1. The table then holds for the joints from the states in which the ways back end.

| Error | The joint named | No joint is named when |
|---|---|---|
| `InvalidInput` | the first that `plan` refuses, or that is off with a state that is not finite. If there is none, the first of the group with [a kind of limit](unlimited-and-zero-limits.md#joints-that-arrive-together) that a group cannot have | the list is empty or too long, or a setting is out of range |
| `TrajectoryDuration` | the first that needs more than `7000 s` alone; if an earlier joint has another error, that is given | only the group together needs more than `7000 s` |
| `NoMotion`, `Unbounded`, `LimitRange` | the first for which `plan` answers so; if an earlier joint has another error, that is given. If there is none, `LimitRange` names the first joint of the group that might need more | `LimitRange` of a group with several joints on a line |
| `Line` | the first joint that is not on the line with the reference; or the reference, if there is no motion within the limits of all; from a start outside, the first that cannot get back along the line | never |
| `SpeedLimit` | the first that passes its speed limit | never |

**What cannot be read comes first.** The table is about joints that can be read. The C function first looks for an unknown mode or control in
all `count` joints, and Python for a value of the wrong type or shape; the first such joint is named with `InvalidInput`, also if an earlier
joint has another error. (Corrected after a review: the table had promised the first of all.)

Several joints can be at fault, and one is named. That it is a cause is proved; that it is the first is tested. In C the third argument, which may be null, gets the place or
`MOTION_NO_JOINT`; it is written on every call. In Python it is the attribute `joint` of the exception, `None` if no joint is named, and part of its text.

**Reading the motions.** A joint outside a moving group has the trajectory of `plan` or `plan_axes`, and a joint in one has the motion of
[group-motion.md](group-motion.md), which is a mix of two. `rattle/joint_modes` has one type for both, with a function for the state at a time and one for the duration, and
in C these are `motion_move_sample` and `motion_move_duration`. The jerk of a motion in a group is not offered.

**Differences from the rules below, in this version:** the one named above (no fallback from the line); an error names the joint but not the field (for a joint that `plan` refuses, `check` gives the
[reason](library-and-online-loop.md#reasons-jerk-and-own-times), and Python adds it to the error); `T` is not returned, it is the largest `duration`; no
stored state for several joints. Joints that start outside their limits: [start-outside.md](start-outside.md), point 10.

### Compared with Ruckig

[`tests/check_joint_modes.py`](../tests/check_joint_modes.py) gives both the same calls: 1,447 calls with 1 to 32 joints, one
synchronization and one control for each joint, through Ruckig's public interface. `Line` is its phase synchronization and
`Off` a joint that is not enabled. 1,027 durations, 121 of them with a group that moves, and 30,024 positions are compared and agree; the
largest difference of a position is `6.2·10⁻¹³`. Positions are compared where there is only one right motion, so not inside
a group that only has to arrive together. Three things differ, and are counted instead. (A fourth is taken out of the calls: Ruckig refuses a joint without a jerk limit whose acceleration at the start is not a number, which is not read here. It gets 0 instead.)

- **The line.** In 301 of the 387 planned calls with a line of several joints (125 of the 161 from rest to rest, and 176 of the 226 in which they move), Ruckig's joints are at different shares of their ways
  at the same time, by more than 10⁻⁶ of the way. So they are not on the line, and in 191 of these calls they arrive earlier than any motion on the line. `plan_joints` stays on it.
- **The speed limit after a joint's end.** In 119 calls Ruckig returns a motion in which a joint that has ended passes its speed limit before the
  last one ends. `plan_joints` answers `SpeedLimit`.
- **Who sets the duration.** In 128 calls an independent joint takes longer than the group. Ruckig then stretches the group to
  the end of that joint. `plan_joints` gives the group its own least time, since an independent joint has no part in it.

Of the joints that are off, 2,147 were given by Ruckig at the start as they are. For 143 it gave position 0 instead, 89 of them in
calls with every joint off; those are not compared.

## Input

`n ≥ 1` axes. Each axis `i` has the one-axis input (`p0, v0, a0, pf, vf, af, v_max, a_max, j_max`) and three
settings. A setting given per axis overrides the global one. Each synchronization mode is defined in its section
below.

| Setting | Values | Default |
|---|---|---|
| `control` | `position`, `velocity` | `position` |
| `synchronization` | `Time`, `TimeIfNecessary`, `Phase`, `None` | `Time` |
| `enabled` | yes, no | yes |

## The output

One trajectory per axis, sharing the time origin, and one duration `T`: the largest duration of an enabled axis
(`0` if no axis is enabled). `sample(t)` returns all axes at the same `t`.

An axis whose own motion ends at `Tᵢ < T` continues after `Tᵢ` from its **exact target state**, as in the library
spec's sampling after `T`: in position control `(pfᵢ, vfᵢ, afᵢ)`, in velocity control `(p_endᵢ, vfᵢ, afᵢ)` with the
exact end position, and constant acceleration `afᵢ` (`0` when `j_maxᵢ = +∞`). Thus an axis finished at rest at its
target stays exactly there. The step at `Tᵢ` is at most `(E_p, E_v, E_a)` (`E_p = 0` in velocity control; the
acceleration component only for finite `j_maxᵢ`), with the scale-aware relative/ulp-floored bounds of the
library and solver specs, the one exception to continuity. Axes in a synchronized group (`Time`,
and `Phase` with it) share one end `T_S`: each axis's last phase lasts until `T_S` (`= T` when no longer axis sets
`T`), not until a separately rounded phase sum, and its continuation, if `T_S < T`, starts at `T_S`.

## Disabled axes

A disabled axis is not planned. It moves at its current acceleration for all `t ≥ 0`:

    a(t) = a0,   v(t) = v0 + a0 t,   p(t) = p0 + v0 t + a0 t²/2.

Its target and limits are ignored and **not validated**; `p0, v0, a0` must be finite (the accepted current-state
range of the library, with no separate `1e6` or `1e9` caps), else `ErrorInvalidInput`. A finite fed-back state is
accepted whatever its magnitude, so disabling an axis never adds a narrower range; a velocity-controlled disabled
axis may run `p` without bound. No limit is promised for it: with `a0 ≠ 0` its velocity grows without bound. Its
`a0` is used whatever its `j_max`, which is not read. Its ignored fields are not compared by the loop either. A
disabled axis never changes another axis's motion.

## Time synchronization

Let `S` be the enabled axes with `Time`. For axis `i`, `Feasibleᵢ` is the set of durations at which a motion of
that axis exists (position or velocity control, with its own limits). The common duration is

    T_S = min ⋂_{i ∈ S} Feasibleᵢ,

and every axis in `S` performs some motion of duration exactly `T_S`. Which motion is free: any that satisfies the
guarantees, except that an axis at rest at its target (`v0 = vf = af = 0`, `a0 = 0` when `j_max` is finite, and in
position control `D = 0`) stays there.

`T_S` can exceed the largest of the axes' own optima, because a duration can be **blocked** for one axis:

- jerk-limited: the example in [sync-ndof.md](sync-ndof.md), `T_S = 4 > 3.17`;
- acceleration-limited: axis 1 has `D = 0`, `v0 = vf = 1`, `v_max = a_max = 1`, so it is feasible exactly at
  `{0} ∪ [4, ∞)`; axis 2 is rest to rest with `D = v_max = a_max = 1`, feasible on `[2, ∞)`. So `T_S = 4`.

### A common duration always exists

sync-ndof.md takes `⋂ Feasibleᵢ ≠ ∅` as a hypothesis. Under the validity conditions of the library spec plus the two
directional conditions, the following shows that it always holds.

Each axis can: remove `a0` at full jerk, stop, **wait at rest for any time `W ≥ 0`**, start again, and add `af`.
Concretely, in jerk-limited position control, join the initial ramp, a
[motion of jerk-limited moving states](position-jerk-state-1dof.md) to rest covering any distance, a wait, a motion of jerk-limited moving states from rest covering
the remaining distance, and the final ramp. The jerk-limited moving states problem is solvable for every distance, so the durations of this family are
`Bᵢ + W`. Hence `[Bᵢ, ∞) ⊆ Feasibleᵢ`, the intersection contains `[maxᵢ Bᵢ, ∞)`, and every blocked duration is
below `Bᵢ`. Velocity control is the same with a hold at zero acceleration in place of the wait.

This is proved in Lean (`ManyAxes.sync_exists_isLeast`, `ManyAxes.accel_sync`, `ManyAxes.mixed_exists_isLeast`).

If a directional condition fails for an axis, its set can be empty, or bounded. Then an empty intersection is
possible, and the result is `ErrorInvalidInput`. An axis that has no within-limit motion at any duration recovers
instead ([limits-and-durations.md](limits-and-durations.md)). An axis that has one never does, so an empty intersection
stays `ErrorInvalidInput`.

An axis replanned from the stored state with its target unchanged also has the rest of its old trajectory under the
library spec's rest conditions (control, target, limits, and timing not stricter). The rests of the axes of one old
synchronized group count together as one common duration, the group's old
remaining time `T_S,old − k δ`, each ending within `ε T_S,old + η` of it; in `Discrete` the group's rest lasts
`(K_S − k) δ` by the group's own cycle count `K_S`. A `None` axis's rest is its own `T_old,i − k δ`, or `0` once that
axis has ended, with its own discrete count. A rest cannot be stretched; it is usable when the common duration is that
group rest duration.

### Where the common duration is

- At `T_S`, either `T_S = maxᵢ Tᵢ*`, or some axis is infeasible at times arbitrarily close below `T_S`, so `T_S` is
  on the boundary of that axis's feasible set.
- **Jerk-limited:** under the directional conditions, every boundary point of `Feasibleᵢ` is an envelope contact, so
  it is among the finitely many candidate roots of
  [position-jerk-general-1dof.md](position-jerk-general-1dof.md) (position control). In velocity control the boundaries
  are `|af − a0|/j` and the roots of `∫H_T = vf − v0` and `∫G_T = vf − v0`
  ([velocity-state-1dof.md](velocity-state-1dof.md)).
- **Acceleration-limited:** the only boundaries above `Tᵢ*` that are infeasible just below are the right ends `T₂` of
  the blocked intervals.

So `T_S` is the least element of an explicit finite set of candidates that is feasible for every axis in `S`. For
acceleration-limited position control the candidates are the `Tᵢ*` and the `T₂ᵢ`.

Proved in Lean: `Durations.exists_leftEdge_of_isLeast_common` (the infeasible durations just below),
`PositionJerkGeneral1D.frontier_feasible_subset_roots`, `VelocityState1D.frontier_feasible_subset_candidates`
(at most seven explicit durations), `ManyAxes.tSync_mem_roots` and `ManyAxes.accel_leftEdge`. `SyncSearch.tSync_isLeast_search`
states the search itself: `T_S` is the least candidate that is at least every `Tᵢ*` and passes the explicit test of
*The motion at a given duration* on every axis; `SyncSearch.search_isLeast` and `discrete_search` are the same with a
minimum duration and a control cycle. At jerk limit `1`, `Blocked.blocked_two` bounds the blocked intervals of an axis
by two from the first duration that is steady in both directions, for the furthest motion and for its mirror
(sufficient tests: `steady_of_contact`, `steady_of_ge`), and from the first duration that joins the end speeds when
both end accelerations are zero (`zero_blocked_two`). Before both directions are steady the number of blocked
intervals is not bounded by a theorem. The results above need the directional conditions, and
comparing candidates exactly in floating point is still open.

With limits per direction (limits-and-durations.md, section 1, *Several joints*) the same is proved for any jerk
limits: `DirectionalSync.tSync_isLeast_search`, `search_isLeast` and `discrete_search` are the three searches,
`notMem_iff` says exactly which durations have no common motion (those below `T_S` and those strictly inside a
blocked interval, whose two ends are candidates), and `gaps_lt` says that there are finitely many blocked
intervals, fewer than candidates. The search is one theorem for both kinds of limits
(`Durations.search_common`, `search_ge`, `search_cycles` in `DurationSearch.lean`).

### The motion at a given duration

At `T ∈ Feasibleᵢ`, if `L < U`, mixing the lower and upper envelope accelerations with weight `(D − L)/(U − L)`
gives a motion of duration `T`; if `L = U`, either extremal profile suffices (`PositionJerkGeneral1D.exists_motion_iff`
proves this exists). If each envelope has at most 7 phases, the mixture has at most 13, each with constant jerk in
`[−j_max, j_max]`. Proved under the directional conditions (`PositionJerkGeneral1D.exists_phased_motion`: at most
12 breakpoints).

`T ∈ Feasibleᵢ` is decided by comparisons of numbers in closed form (`FixedDuration.feasible_iff`: the end states can
be joined in the time `T`, and `D` lies between the two reaches, each given by `FixedDuration.contact` with square
roots only). The mixture is written down as `FixedDuration.accel` (`accel_motion`), with its at most 12 switch times
`betweenBreaks` (`accel_phased`). For velocity control `FixedDuration.velocity_at` gives the test and the motion at
jerk limit `1`, without a count of its phases.

## TimeIfNecessary

An axis with `TimeIfNecessary` runs as `None` if `vf = 0` and `af = 0`, and as `Time` otherwise (the test is
exact). An axis that ends at rest can wait there; one that ends moving cannot.

## No synchronization

Each axis with `None` performs its own time-optimal motion, of duration `Tᵢ*`. Afterwards it continues at constant
acceleration until `T`. An axis with `vfᵢ ≠ 0` passes its target and keeps moving; that is what the target asks for.

## Axes that end before `T`

A `None` axis can be longer than the synchronized group, so `Time` and `Phase` axes can end before `T` too. Group
axes share one end `T_S`: an axis's last phase lasts until `T_S` (its duration is `T_S` minus the earlier phases),
and its continuation starts at `T_S`, not at a separately rounded phase sum. In position control an axis with `af ≠ 0`
then keeps accelerating from its exact target state. Limits must hold on all of `[0, T]`, so for **every** enabled
position-control axis, of any mode, whose **exact planned motion** ends strictly before `T` (a `None` axis at `Tᵢ*`,
or a group axis when `T_S < T`): if its velocity at `T` under that exact-target continuation (`vf`, or
`vf + af (T − Tᵢ)` when `af ≠ 0`, with `Tᵢ = T_S` for a group axis) is outside `[v_minᵢ, v_maxᵢ]` with the
`(1 + τ)` tolerance (per-direction limits of limits-and-durations.md; `[−v_maxᵢ, v_maxᵢ]` when symmetric), the result
is `ErrorSynchronizationCalculation`. The test is exact. With `af = 0` it never fails.

## Phase synchronization

The enabled axes with `Phase` move along a **straight line** in joint space. Let `P` be that set.

`P` is **collinear** if all its axes use the same control interface and there are a vector `u ∈ ℝ^P` and numbers
`d, σ0, σf, αf` — and `α0` when some axis has finite `j_max` — with, for every `i ∈ P`,

    (Dᵢ, v0ᵢ, vfᵢ, afᵢ) = uᵢ · (d, σ0, σf, αf)

exactly over the reals (in velocity control, `Dᵢ` and `d` are left out), and `a0ᵢ = uᵢ α0` for every axis with finite
`j_max`. (`a0` is ignored when `j_max = +∞`; if none has finite `j_max`, `α0` is left out.) Then
`pᵢ(t) = p0ᵢ + uᵢ s(t)` for one scalar motion `s` from `(0, σ0)` to `(d, σf)` under

    V = min v_maxᵢ / |uᵢ|,   A = min a_maxᵢ / |uᵢ|,   J = min j_maxᵢ / |uᵢ|    over uᵢ ≠ 0,

with acceleration starting at `α0` and ending at `αf` when `J` is finite; when `J = +∞` acceleration is ignored.

Axes with `uᵢ = 0` stay at their state, which is zero velocity and acceleration. If `u = 0`, nothing moves.

The line is straight, but `s` may leave the interval between start and target (overshoot).

**Straight-line motions are exactly scalar motions.** `|uᵢ ṡ| ≤ v_maxᵢ` for all `i` is `|ṡ| ≤ V`, and likewise for
acceleration and jerk. So the fastest straight-line motion is the fastest scalar motion (`PhaseSync.line_motion_iff`,
`PhaseSync.line_moves_iff`).

**With limits per direction** the scalar motion has limits per direction too: a joint with `uᵢ < 0` gives its
lower limits to the upper side. The formulas, the condition on the states and the test for "as fast as time
synchronization" are in limits-and-durations.md, section 1, *A straight line of several joints*
(`DirectionalLine.line_motion_iff`, `line_isLeast`, `line_fast_iff`).

**Replanning along the same line.** The trajectory keeps the direction `u` and the scalar motion `s`. When a
calculation starts from the stored state and the new target stays on the same line in direction `u`, it replans the
scalar motion from the stored exact scalar state at `k δ` and keeps `u`, rather than testing collinearity on the
rounded per-axis states.

**Together with `Time`.** The phase group and the time group finish together. The phase group enters the
intersection as one more axis, with the scalar problem's feasible set:

    T_S = min (Feasible_scalar ∩ ⋂_{i ∈ Time} Feasibleᵢ).

**Fallback.** If `P` is not collinear, or the scalar problem has no motion at any duration, or the scalar problem
has no duration meeting the call's requirements (a common duration with the `Time` axes, `t_min`, `Discrete`), every
axis in `P` is treated as `Time`. The scalar feasible set can be nonempty but bounded, with no duration meeting those
requirements (for example, no duration as long as a `Time` axis needs); the `Time` fallback then supplies a common
duration only if the full `Time` group has one. The no-motion case can happen even when every axis alone has a
motion: the scalar directional conditions combine the tightest velocity and jerk limits, which may come from
different axes. The trajectory must report which mode was used.

Phase synchronization can be slower than time synchronization, never faster: a straight-line motion is a
synchronized motion. Example with `j_max = ∞`, rest to rest, `D = (10, 10)`, `v_max = (1, 100)`, `a_max = (10, 0.5)`:
time synchronization takes `10.1 s`; the straight line is limited by `V = 1` and `A = 0.5` and takes `12 s`.

## Mixed control interfaces

Axes with position and velocity control may be in the same `Time` group: the intersection is over each axis's own
feasible set. A phase group with mixed interfaces is not collinear.

## Errors

| Input or event | Result |
|---|---|
| `n = 0`, or arrays of different lengths | `ErrorInvalidInput` |
| any enabled axis invalid by the library spec's table (not a current state that recovers under limits-and-durations.md) | `ErrorInvalidInput` for the whole call, naming the lowest such axis |
| a disabled axis with non-finite `p0, v0, a0` | `ErrorInvalidInput` |
| the synchronized axes have no common duration meeting the call's requirements within the limits (and no recovery applies) | `ErrorInvalidInput` |
| an axis that ends before `T` would leave its velocity limit (above) | `ErrorSynchronizationCalculation` |
| `T > 7e3` (or a required duration above the cap) | `ErrorTrajectoryDuration` |

No partial result: on an error no axis gets a new trajectory.

## Guarantees

1. **Each enabled axis:** guarantees 1–3 of the library spec (limits at every instant, continuity, target), the
   target being reached at `T_S` for `Time` and `Phase` axes and at `Tᵢ*` for `None` axes, and limits holding on all of
   `[0, T]`. The reports and `validate_input` of the library spec apply per axis.
2. **Time:** `|T_computed − T_S| ≤ ε T_S + η`, and no motion of all axes in `S` with a shorter common duration exists.
3. **None:** `|Tᵢ_computed − Tᵢ*| ≤ ε Tᵢ* + η`.
4. **Phase:** every sample satisfies `|pᵢ(t) − p0ᵢ − uᵢ s(t)| ≤ β_line`, and `s` is time-optimal as in 2.
5. **Disabled:** the formulas above are finite and hold within the sampling error.
6. **Deterministic**, and permuting the axes leaves `T` unchanged and permutes the motions the same way.

`ε, η, β_line` must be stated in the contract and proved.

## What is already proved

- `Trajectories.SyncGeneral` (jerk-limited position, symmetric limits): closedness, `sync_isLeast`, `sync_attained`,
  `max_tStar_le_tSync`, and `T_S = max Tᵢ*` rest to rest.
- `Trajectories.Sync` (acceleration-limited, rest to rest): the least common duration is the largest `Tᵢ*`.
- `PositionState1D.exists_motion_iff`: the feasible set of an acceleration-limited position axis from any state.
- `Trajectories.ManyAxes`: the least common duration exists under the validity and directional conditions, is a
  candidate of one axis, and both blocked examples give `4`. An axis with a target at rest can wait.
- `Trajectories.PhaseSync`: straight-line motions are scalar motions and are never faster than time
  synchronization; the example takes `10.1` and `12`; the collinear scalar problem can have no motion although
  each axis has one.
- `PositionJerkGeneral1D.exists_phased_motion`: at every feasible duration some motion has at most 13 phases.
- `Trajectories.FixedDuration`: the explicit test for a duration and the motion at it, written down.
- `Trajectories.SyncSearch`: `T_S` is the least candidate that passes that test, also with a minimum duration and a
  control cycle; permuting the axes leaves the common durations and `T_S` unchanged (`common_perm`, `tSync_perm`:
  guarantee 6 over the reals).
- `Trajectories.Blocked` (jerk limit `1`): at most two blocked intervals from the first duration that is steady in
  both directions.
- `Trajectories.DurationSearch`: the search among finitely many candidates and the blocked intervals, stated once
  for any sets of durations with candidates and a test. `SyncSearch` uses the directional search with equal limits in both directions.
- `Trajectories.DirectionalSync` (limits per direction, any jerk limits): the least common duration exists and is
  the least candidate that passes the test, also with a minimum duration and a control cycle; the durations
  without a common motion, exactly; symmetric limits as a special case.
- `Trajectories.DirectionalLine` (limits per direction): a straight line of several joints is one joint with
  limits per direction; when the states allow it; never faster than time synchronization, and as fast exactly
  when `T_S` passes the test of the line.
- Against Ruckig, the time-synchronized reference agrees on 10,000 cases (sync-ndof.md). The modes
  of the library are compared in *Compared with Ruckig* above.

For the library's first version, the choice of the group, joints that are off, the errors and the binary64 guarantees are
proved in AnTT ([notes](../rattle/joint_modes/NOTES.md)). Beyond it, everything marked *to be proved* above, the mode selection of `TimeIfNecessary` and `Phase` (collinearity and
fallback), disabled axes, replanning, and every float-level guarantee are unproved.

## Cases to test

| Case | Expected |
|---|---|
| the two blocked examples above | `T = 4`, both axes on target at `T` |
| rest to rest, 2–8 axes, `Time` | `T = max Tᵢ*` |
| random states, 2–8 axes, `Time` | common duration agrees with `tests/check.py`; every axis passes guarantee 1 |
| the phase example above, `Time` and `Phase` | `10.1` and `12`; with `Phase`, `p₁(t) = p₂(t)` |
| collinear input with a negative `uᵢ` and one `uᵢ = 0` | straight line; the zero axis stays |
| collinear input, one component changed by 1 ulp | fallback to `Time`, reported |
| collinear, but the scalar problem has no motion at any duration | fallback to `Time`, reported |
| collinear scalar set nonempty but bounded, sharing no duration with a `Time` axis, `t_min` or `Discrete` | fallback to `Time`, reported |
| `Phase` retargeted along the same line from the stored state (`j_max = ∞`, `D = (1, 3)` then `(2, 6)` at `0.5 s`) | stays `Phase`; exact scalar state and stored `u` used |
| `Time` group replanned from the stored state with nothing new and old rest durations differing in their last bits (`0.30000000000000004` and `0.3`) | rests count as one common duration; no recovery |
| `Time` group arriving at `vf = v_max = 1`, `af = a_max = 100`, `j_max = 1e4`, `T ≈ 100` | all group axes end at shared `T_S`; limits hold on `[0, T]`; no `ErrorSynchronizationCalculation` from rounding |
| `Time` group of `T_S = 12 s` with a `None` axis of `20 s`, replanned from the stored state at `1 s` with nothing new | group rest `11 s`, not `19 s`; `None` rest `19 s` |
| a `Time` axis, `D = 0.5` from rest, `vf = 0`, `af = 1`, and a `None` axis `D = 10` rest to rest, all limits `1` | `ErrorSynchronizationCalculation` |
| `TimeIfNecessary` with one axis at rest target and one moving target | the first at `T₁*`, the second in the group |
| `None` with `vf ≠ 0` on the faster axis | it passes its target, limits hold to `T` |
| `None`, position, `vf = 0`, `af = 1`, `v_max = 1`, and another axis more than 1 s longer | `ErrorSynchronizationCalculation` |
| one axis disabled with `a0 ≠ 0` and nonsense limits and target | no error; constant acceleration |
| disabled axis in velocity control with large `p0`; disabled axis with large finite `|v0|`; non-finite `v0` | accepted; accepted; `ErrorInvalidInput` |
| all axes disabled | `T = 0` |
| one axis, any mode | the one-axis answer |
| axes permuted | same `T`, motions permuted |
| every row of the error table | that result, no trajectory |

## Open questions

- **Deciding feasibility exactly.** Comparing candidate roots of different axes, and testing whether an axis is
  feasible at another axis's root, are comparisons of algebraic numbers. At a jump, a wrong decision changes `T` by a
  lot. How to decide them exactly, at a bounded cost per call, is not known yet.
- **Tolerances near a contact.** At a contact the only motion is an extremal one; a rounded duration may have none.
  The contract must allow the endpoint error this causes, and it is not yet derived.
- **The candidate set without the directional conditions**, needed for states late in a trajectory.
- **Exact collinearity** of a caller's direction computed in floating point is fragile: it is rarely exactly
  collinear, so it falls back to `Time`. A replan from a stored `Phase` trajectory keeps the stored direction and
  scalar state (above), so it is not affected. A tolerance for new directions would need a new statement of what
  "straight" means.
- **Mixed modes:** whether a longer `None` axis stretches the synchronized group, and how a velocity-limit violation
  of a `None` axis is treated, are open questions for the tests against Ruckig.
- **Zero limits.** Zero limits are rejected with `ErrorInvalidInput` on enabled axes.
