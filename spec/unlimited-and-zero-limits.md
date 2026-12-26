# Spec: limits that are infinite or zero

A user leaves out the speed limit or the acceleration limit, or sets a limit to zero for a joint that must not move.
Before, only the jerk limit could be infinite, and every other limit had to lie in `[1e-6, 1e9)`
([library-and-online-loop.md](library-and-online-loop.md)). This spec says what each combination means for one joint,
and how a thin layer over the existing solvers answers it: [`rattle/unlimited`](../rattle/unlimited/). It has no
solver of its own.

**Reason for the change (2026-12-24).** An infinite limit is the plain way to say "no limit". A user who writes a large
number instead has to know that it may not reach 1e9, and does not learn whether it changed the motion.

**Reason for the second version (2026-12-25).** A review found inputs for which the first contract also allowed another answer than
the one this text gives, such as an error for the range on an input that is not valid. Each clause had its own
conditions, and they overlapped. Now the *kind* of an input is decided once, in a fixed order, and every answer names its
kind. The review also found that an infinite acceleration limit made ordinary cruises fail; the speed limit now bounds the
acceleration too. And a joint that has only to keep its speed is now answered instead of refused.

**Reason for the third version (2026-12-25).** The library, C and Python now take such limits for one joint; see
[In the library](#in-the-library). For that the contract also says that a duration `T` it returns for a steady motion is a finite number and not negative.

## Words

- `v`, `a`, `j` are the limits of speed, acceleration and jerk. Each is **zero** (also `-0`), **usual**
  (in `[1e-6, 1e9)`), **large** (finite, `≥ 1e9`) or **infinite**. Positive limits below `1e-6` are not served.
- A **motion** takes some time `T ≥ 0`, starts in the current state, ends in the target state and keeps to every limit
  at every instant. An infinite limit asks nothing.
- With a finite jerk limit a state is a position, a speed and an acceleration. With `j = ∞` the acceleration may jump, so
  a state is a position and a speed: the current acceleration is not read, and the target acceleration must be 0, as
  in the library.
- `C` is the largest binary64 number below 1e9. It **stands** for a limit that is large or infinite; a smaller limit stands
  for itself.

The layer has three calls. `position` is position control with a finite `j`. `trapezoid` is position control with `j = ∞`, and
does not ask for a current acceleration. `velocity` is velocity control with a finite `j`; the position is not controlled
and `v` is not a parameter. With `j = ∞` and a usual `a` velocity control is nothing new, and the library answers it as before.

## The kind of an input

Every input has exactly one kind. The tables are read from the top, and the first row that applies decides. That no input has
two kinds is proved (`Kinds.antt`), and an answer or error is allowed only for its own kind.

| Kind | Answer |
|---|---|
| invalid | `InvalidInput` |
| no jerk limit | `WithoutJerk` |
| at the target | the motion of 0 s |
| no motion | `NoMotion` |
| steady | the one motion there is, in which the speed or the acceleration stays what it is; `TrajectoryDuration` if it takes more than 7000 s |
| unbounded | `Unbounded` |
| out of range | `LimitRange` |
| for a solver | its fastest motion; `TrajectoryDuration`; or `LimitRange` if a limit that is not there might be needed, see below |

### `position`

| | The first that applies | Kind |
|---|---|---|
| 1 | a number of a state is NaN or infinite, or a limit is NaN or negative | invalid |
| 2 | `j = ∞` | no jerk limit |
| 3 | a limit is zero, and: | |
| 3a | a state is past a limit, or `a0 ≠ af` | no motion |
| 3b | the target is the current state | at the target |
| 3c | `v` is zero | no motion |
| 3d | the target is not on the line that a constant acceleration `a0` follows from the current state, at a later time | no motion |
| 3e | what stays constant, `a0` or for `a0 = 0` the speed `v0`, is not usual in size | out of range |
| 3f | otherwise | steady |
| 4 | a state is past a limit, or a settled speed is past a `v` that is not infinite, however large | invalid |
| 5 | a limit is below `1e-6`, `j` is large, or a state or a settled speed is past `C` where that stands for the limit | out of range |
| 6 | otherwise | for a solver |

The **settled speed** is the one that is left when the current acceleration is taken off as fast as `j` allows, `v0 + a0·|a0|/(2j)`, and
the same backwards from the target, `vf − af·|af|/(2j)`. No motion avoids them.

### `trapezoid` and `velocity`

Both plan a *rate* that has to add up to a given sum: the speed and the distance, or the acceleration and the change of
speed. `m` is the limit of the rate (`v`, or `a`) and `l` that of its change (`a`, or `j`). The rate goes from `b` to `c`,
and the sum is `d`.

| | The first that applies | Kind |
|---|---|---|
| 1 | `trapezoid`: `af ≠ 0`. Both: a number of a state is NaN or infinite, or a limit is NaN or negative | invalid |
| 2 | `velocity`: `j = ∞` | no jerk limit |
| 3 | `m` or `l` is zero, and: | |
| 3a | `b` is past `m`, or `b ≠ c` | no motion |
| 3b | `d = 0` | at the target |
| 3c | `b` is 0 or leads away from the target | no motion |
| 3d | `b` is not usual in size | out of range |
| 3e | otherwise | steady |
| 4 | `b` or `c` is past `m` | invalid |
| 5 | `l = ∞`, `b = c` and `d = 0` | at the target |
| 6 | `l = ∞` | unbounded |
| 7 | a limit is below `1e-6`, `l` is large, or `b` or `c` is past `C` where that stands for `m` | out of range |
| 8 | otherwise | for a solver |

So `InvalidInput` comes before everything else. With a zero limit, a state past a limit is `NoMotion` and not `InvalidInput`:
the input is well formed, and no motion from it keeps to the limits.

## What each combination means

The same, read by the limits. Position control:

| `v` | `a` | `j` | Meaning | Answer |
|---|---|---|---|---|
| zero | any | any | The joint must not move. | `0 s` if it is at the target with speed 0 and has no acceleration to change, else `NoMotion` |
| any | zero | any | The speed never changes. | `0 s`, the cruise, or `NoMotion` |
| any | any | zero | The acceleration never changes. | `0 s`, the one motion, or `NoMotion` |
| usual | infinite | infinite | The speed may jump. | the motion with jumps, `|pf − p0| / v`, see below |
| infinite | infinite | infinite | | `0 s` or `Unbounded` |
| usual, large or infinite | usual | infinite | Trapezoid: full acceleration, a cruise if `v` is reached. | the fastest motion, by `velocity_state` |
| usual, large or infinite | usual, large or infinite | usual | Jerk-limited; a limit that is not there is never reached. | the fastest motion, by `position_jerk_general` |
| any | large | infinite | | `LimitRange` |
| any | any | large | | `LimitRange` |

Velocity control has one row less: the acceleration takes the place of the speed, and the jerk that of the acceleration.

## A limit that is not there

Where `v` is large or infinite, the solver gets `C` in its place, and so for `a`. The answer is the fastest motion under the
real limits only if no faster one needs more than `C`. This is checked after solving, not assumed.

**Why the check is enough.** Any motion of a time `t ≤ T` starts at the acceleration `a0`, ends at `af` and changes it by
at most `j` per second, so at every instant

    |a| ≤ (|a0| + |af| + j T)/2        and, with R the smaller of that and a,        |v| ≤ (|v0| + |vf| + R T)/2.

The speed limit bounds the acceleration too, however long the motion takes. An acceleration `g` takes the speed `g²/j` to
build up and to take off again, less what the ends already have, `a0²/(2j)` and `af²/(2j)`, and the speed has only the room from
`−v` to `v`. So

    g² ≤ 2 v j + (a0² + af²)/2.

If the acceleration is at most `C` by one of its two bounds, and the speed by its own, every motion that is at least as fast
keeps to the stand-ins. The solver's motion is the fastest of those. So it is the fastest of all, and the missing limit was never
reached. If the check fails, the answer is `LimitRange`: a motion that fast might need 1e9 or more.

The time `T` in the check is the returned duration, enlarged by a share of `2⁻⁹` and by `2⁻²⁰ s`. That covers the
solver's rounding, and the share of `2⁻¹⁰` in its tolerance at a jump of the least time.

**When does it fail?**

- `v` usual and `a` missing: only if `4 v j + a0² + af² > 2·C²`, so from rest to rest only if `v·j` is above about 5e17, and then only for motions
  with `j T` above `2·C`. Ordinary cruises of any length are answered.
- No jerk limit and `v` missing: from rest to rest where the peak speed `a T/2` comes to 1e9, up to the enlargement of `T`. The check is sharp.
- With a jerk limit and `v` missing, whether `a` is missing or not: from rest to rest it asks `j T² ≤ 4·C`, or for an `a` that is there `a T ≤ 2·C`.
  The peak speed is `j (T/4)² = j T²/16` where `a` is not reached, and at least `a T/4` where it is. So a refused move has a peak speed above 1/4 of 1e9, and
  some with a peak speed between that and 1e9 are refused although they could be answered. That is a known gap of the layer, not a
  wrong answer. Example: `v = ∞`, `a = j = 9e8`, 439,453,125 m in 2.5 s with a peak speed of 3.5e8. Ordinary moves are not affected: with an `a` that is there, a refusal
  within 7000 s needs `a T > 2·C`, so an `a` above about 2.8e5.

A motion that cannot be done in 7000 s is `TrajectoryDuration` if the check holds at 7000 s, and `LimitRange`
otherwise: then a motion with a speed above 1e9 might do it in less.

## Next to a jump of the least time

Between moving ends the least time can jump as the displacement changes by a rounding step. There the solvers may answer for
a displacement `e` next to the one that was asked for
([position-state-1dof.md](position-state-1dof.md#near-a-jump-of-t)). The layer passes that on: the answer has the least time for
`e` under the real limits, `e` is within the solver's tolerance, and every motion for the displacement that was asked for takes
longer by at least `2⁻¹⁰` of the time. Everywhere else `e` is what was asked for.

## Zero limits

With a zero limit there is nothing to choose: at most one motion joins two states, apart from waiting where the joint
is. The layer decides without rounding whether there is one.

- **A time has no sign:** the word of the time of a steady motion or of a jump is that of a finite number and never that of `-0.0` (`Time`). Reason: `-0.0` has the value of 0, so the
  accuracy alone allowed it, and a caller that orders the words takes it for the longest time.
- **At the target**: the motion of 0 s. With `v` zero this includes equal accelerations that are not 0: the motion of 0 s keeps
  to every limit.
- **No motion**: no motion of any duration exists. This is proved for every such answer. So a joint with `v = 0` that is
  asked to move, or that moves already, is `NoMotion`.
- **Steady**: for example `a = 0`, a joint that cruises at 2 m/s and a target ahead with the same speed. The motion takes
  `(pf − p0)/v0`, or `(vf − v0)/a0` for a constant acceleration. The proved solver `velocity_state` returns this time: it is
  asked for a cruise at the constant rate with that rate as its limit. It takes rates from `1e-6` to below 1e9, so a steady
  motion with a slower or faster rate is `LimitRange`. The first version refused all of them with an error of its own, `NeedsSolver`, which is gone.

## Neither acceleration nor jerk limited

With `a = ∞` and `j = ∞` the speed may change as fast as one likes. Then a motion whose speed is continuous can be made shorter and shorter without reaching a
shortest one: from rest to rest the time comes as near to `|pf − p0| / v` as one likes, and does not get there.

**Position control with a finite speed limit** has an answer all the same: the motion that these come near to, which is a **motion with jumps of the speed**.

- **Definition.** A motion with jumps over `D` in the time `T ≥ 0` is a position `x` on `[0, T]` with `x(T) − x(0) = D` and `|x(q) − x(s)| ≤ v (q − s)` for `s ≤ q`. So the position
  is continuous, and the speed is within the limit wherever there is one. The speeds of the two states are not in the definition: the joint has its own speed before the motion and the target's
  after it, and reaches the speed of the motion by a jump at each end. **So the start speed does not change the motion.** Past the limit the joint first gets back within it, as in every plan since 2026-12-25 ([start-outside.md](start-outside.md), point 11).
- **The least time** is `|D| / v`. At least that much is needed by the condition for `s = 0`, `q = T`; the constant speed `v` towards the target takes just that.
- **Every `T` from there on is possible** in a group, with the constant speed `D / T`.
- **A sample at a jump gives the speed after it**: at `t = 0` already the speed of the motion, not that of the joint, and from `T` on the target held. The acceleration is 0 in between, and a jump
  is not seen in it.
- With `D = 0` the motion takes 0 s and the speed jumps to the target's.
- The cruise at exactly `v` towards a target ahead with that speed is the case in which nothing jumps. (Before, it was `Unbounded` like the rest.)

**`Unbounded` stays** where a jump of the speed does not help: without a speed limit, where the time comes as near to 0 as one likes, and in velocity control, where nothing but the jump would
be left. A joint already in the target state gets `0 s` there.

It is not a motion that a drive can follow: the state jumps, and whoever follows it needs a loop that can take that. A finite acceleration limit is the way to ask for one that can be followed.

## What is promised

For every input of the layer ([`rattle/unlimited/specs`](../rattle/unlimited/specs/Lib.antt)):

1. The answer is one that the kind of the input allows, and no other kind allows it for this input.
2. A motion of a solver is that solver's own answer under the limits that stand for `v` and `a`, which the layer returns with it, with all of that
   solver's contract. The end errors that count for a small move are therefore relative to the motion itself, not to `C`.
3. The least time over all motions **under the real limits** exists, is at most 7000 s, and is the returned duration
   within the solver's accuracy; next to a jump, for the displacement `e` above.
4. A steady motion is a motion, no motion takes any other time than it, and the returned duration is within the solver's accuracy of that time.
5. `LimitRange` for a missing limit names the check that failed, so refusing a move that passes it is not an allowed answer.
   `NoMotion` and `TrajectoryDuration` hold for all motions under the real limits.
6. No input makes it panic or hang. It calls one solver once.

## In the library

`plan` asks the layer when a limit that it reads is infinite or zero, except where only the jerk limit is infinite, which its own rows answer as
before. Every limit that is read has to be zero, infinite or in `[1e-6, 1e9)`. An input whose limits are all in `[1e-6, 1e9)` takes the same way
through `plan` as before, with the same contract.

- **Two things stay with `plan`.** A finite limit from 1e9 on, and a positive one below 1e-6, is still `InvalidInput`, although the layer takes
  the first. Reason: `plan` has always refused it, a caller who means "no limit" now has a plain way to say so, and a typing error in an exponent is
  still found. And a current state may be past a limit by a relative `10⁻¹²`, as before: the layer gets the limit raised to
  that state (`Loosened`, `Speeding`). Zero has no such room.
- **Errors.** `NoMotion`, `Unbounded` and `LimitRange` are errors of `plan` too, beside `InvalidInput` and `TrajectoryDuration`, which keep their
  meaning. An input with only usual limits never gets one of the three.
- **`check`** gives a reason exactly for `InvalidInput`, also here. With a zero limit it does not ask whether a state is past a limit, since that is
  `NoMotion`. An infinite limit is never passed. A current state from 1e9 on under an infinite limit is `LimitRange`, not invalid.
- **Velocity control with `j = ∞`** and an acceleration limit that is zero or infinite is not a call of the layer. The motion of 0 s is the answer if
  the velocity is the target's already. Otherwise it is `NoMotion` for `a = 0` and `Unbounded` for `a = ∞`.
- **The trajectory** has one of the rows that `sample` reads anyway, so every function on a trajectory works unchanged: `sample`, `duration`,
  `jerk`, `extrema`, `first_time_at`, `replan`, the control loops. The motion of 0 s and the steady one have a jerk of 1 in their words
  (any positive number serves: no phase uses it) and one phase in which nothing changes.
- **What is proved** (`Safe`): everything that is proved of an ordinary plan, with an infinite limit asking nothing and a zero limit asking
  exactly for zero. That is `|a|` and `|v|` within the limits up to `2·10⁻¹²` of them at every time, the jerk limit, the exact target after the end, and the
  sharper bounds of the solver that answered, under the numbers that it was given and which are not above the real limits (`SolvedKeeps`).
  The end of a motion of 0 s is exact (`StillKeeps`). A steady motion ends within `2⁻⁵²|vf − v0| + 3·2⁻¹⁰⁷⁴|a0|` of the target speed and within
  `2⁻⁵⁰(|v0| + |vf|) T + 2⁻¹⁰⁰⁰(|v0| + |vf| + 1)` of the target position (`SteadyKeeps`).
- **`stop`** has one answer, after at most 837 tried words, for these limits as for all others. It takes infinite limits, and zero for the speed limit, which a stop may pass. With a zero acceleration or jerk limit a moving
  joint cannot stop: `NoMotion`. With neither the acceleration nor the jerk limited there is no fastest stop, since a stop is velocity control: `Unbounded`. Without an acceleration limit a stop can be `LimitRange`.
- **`replan`** and the control loops hand `plan`'s errors on, and an error leaves what is held as it was. A joint with a zero limit that
  follows a steady motion keeps it: the state between two cycles is a rounded one, and from a rounded state the exact question often has the answer
  `NoMotion`. So `replan` answers "go on" when a new plan is an error and the rest of the held motion is still that of the same request, as it does for every other error.
  **An exception are groups in the loop for several joints.** If any joint of the group gets a new request, all of them are planned again, each from its rounded state. A joint with a zero limit whose own
  request did not change can then be `NoMotion`, or the group `TrajectoryDuration` because two such joints now have different binary64 times. Example, with cycles of 0.01 s: `j_max = 0`, `a = 0.125`,
  `v` from 0.25 to 0.875 and `p` from 0 to 2.8125 in 5 s is `NoMotion` after 480 of the 499 cycles on the way. What is held stays as it was, so all joints go on with their old motions.
  A joint with a zero limit that must not hinder the others gets the mode `independent`.
- **A start that misses a limit by its rounding.** Where `plan` [raises the limits by a hair](library-and-online-loop.md#a-start-that-misses-a-limit-by-its-rounding) to save a detour, an infinite limit stays infinite and the others are raised as
  ever, also `v_max` for a joint whose speed jumps. For one joint with a limit of zero nothing is raised. In a group a limit of zero stays zero while the other limits are raised with those of the group, and the joint keeps its only
  motion. The three errors above are never changed by a raise. A joint of a group that goes on as it is (kinds 6 and 7) passes its limits by at most `2·10⁻¹²` of them, as every joint does; the closer `10⁻¹²` for starts within the limits is not stated for it.
- **Several joints.** `plan_joints` and the loop for several joints take a joint with such a limit, alone and in a group, as the next section says. In C, `motion_plan_axes`, `motion_check_axes` and `motion_shortest_times` still need limits in `[1e-6, 1e9)`:
  the solver behind `motion_plan_axes` gives only the motions from rest to rest, which need all three limits; `motion_plan_joints` plans the others.

## Joints that arrive together

A joint of a group has to take a given time `T`, at most 7000 s, and not its own least time. Which limits can be stretched to a given `T`:

1. **No jerk limit**, `v` and `a` usual: solved, and in the library.
2. **No speed limit**, with or without a jerk limit: `C` stands for it, and a check at the `T` that was found shows that no motion of a shorter common time needs more than `C`.
3. **No acceleration limit, with a jerk limit**: the same, in both controls.
4. **Neither of the two, with a jerk limit**: the same. Where the check fails the answer is `LimitRange`, as for one joint.
5. **A zero limit, at rest at its target**: no solver is needed. `plan_joints` leaves the joint out of the group; `plan_axes` refused it.
6. **A zero limit in velocity control, already at the target speed**: every `T` is possible, but no solver takes a zero limit. A small new case.
   Velocity control with neither an acceleration nor a jerk limit, at the target speed, is the same case: the joint goes on as it is, for every `T`.
7. **A zero limit and a steady motion to a target ahead**: one `T` is possible. New: the search for the common time has to take a joint with one duration.
8. **A zero limit, anything else**: no `T`. The answer is `NoMotion` with the name of the joint, since each joint is planned alone first.
9. **Neither acceleration nor jerk limited**: every `T` above a bound, and no least one. New, and of use only where another joint or a least duration sets `T`.
10. **Refused as before**: finite limits from 1e9 on, and positive ones below 1e-6.

**Done: all of them**, with the solvers that existed, for every pace, in time and on a line, in `plan_joints` and the loop for several joints. In Python also in
`plan_axes`, which hands a call with an infinite or a zero limit to `plan_joints`, as it does for joints that move. Kind 9 needs a speed limit and position control, as alone; without them it is
`Unbounded` with its name. That holds also for position control without any limit in the target state, which has the motion of 0 s alone: in a group it is `Unbounded`, since for a longer time
every speed would do and none is the right one. `plan_joints` says so in the place of the `InvalidInput` that `group_motion` has for a joint without a question.

**How.** `C` stands for a missing limit, and the group is planned. Then, for the duration `t` that was found, one exact test for each such joint: can a motion that takes at most `t`
need more than `C`? The bounds are those of [*A limit that is not there*](#a-limit-that-is-not-there), with `t` for `T`. If no joint can, the
answer is the shortest one under the real limits. If one can, the joints for which none can are
planned once more without the others. If they alone take the same time, nothing shorter is possible with the others either, and the answer stands: a slow joint with usual limits excludes every shorter
time, whatever its partners could do. This is for joints that each have a plan alone: [`plan_joints`](many-axes-modes.md) asks every joint alone first, and gives the error of one that has none, also a `LimitRange`,
without asking the group. Otherwise the answer is `LimitRange` with the name of the first joint that can. When no duration up to 7000 s was found, the test is made for 7000 s.
It is not made where the pace itself allows nothing shorter: a duration of 0 s, exactly the least duration that was asked for, or the first cycle count that lasts as long. Without this exception a long
least duration would be refused for no reason.

**A joint with a zero limit** has a constant acceleration `a` in every motion that it can make (0, unless only the jerk limit is zero). So in the time `T` it arrives if and only if
`v0 + a T = vf` and, in position control, `v0 T + ½ a T² = pf − p0`. Either every `T ≥ 0` does (kind 6: velocity control, `a = 0`, `v0 = vf`; the joint goes on as it is), or one `T₀` does (kind 7).
`T₀` is a fraction and seldom a binary64 number. As alone, the motion then takes the next one, here always the least number `t` that is not below `T₀`. The rules for a group with a joint of kind 7:

- **All joints take the time `t`.** Two such joints fit together if they have the same `t`. Every other joint is asked whether it can take exactly `t`; it is not enough that it is faster.
- **If one cannot, the answer is `TrajectoryDuration` without a name**: each joint has a motion alone, and there is no common one. Reason for not letting the joint arrive early and wait: with a zero limit it
  cannot wait, since its speed or acceleration would have to change.
- **A pace** can only accept or refuse `t`: a least duration above `t` is `TrajectoryDuration`, and with cycles `t` has to be a whole number of them rounded up to binary64.
- `TrajectoryDuration` is exact: for no `T` in the step of binary64 numbers that ends at `t` do the other joints have a motion.
- A joint that is at its target position already, moves, and may not change its speed has `T₀ = 0`: it has passed the target the next moment. It fits only to joints that need no time either.

**A joint with a speed limit alone** (kind 9) can take every `T ≥ |D| / v`, with the constant speed `D / T`, the motion of
[*Neither acceleration nor jerk limited*](#neither-acceleration-nor-jerk-limited). Its motion is of a kind of its own, 4 in [group-motion.md](group-motion.md). A sample at `t = 0` gives the speed of the motion
there too. This motion is only for joints that arrive **in time**. On a line the speed never jumps: all joints there follow one reference, and where no jerk limit applies to it, it always has an acceleration
limit, the least of its joints or, if none has one, a number from 1e9 on, which is `LimitRange`. So one joint with an acceleration limit is enough for a line that has an answer.

**What is promised**, on top of what a group with usual limits has ([group-motion.md](group-motion.md#all-joints-of-a-group)):

1. No common duration that the pace allows, and that all joints have a motion for under their **real** limits, is shorter than the answer, within the bounds of [duration-settings.md](duration-settings.md).
2. `TrajectoryDuration` holds for all motions under the real limits.
3. `LimitRange` names a joint for which the test fails at the duration that was found, and the joints that pass it have an earlier common duration without the others, or there are none. Refusing a
   group that passes it, or one whose other joints already exclude every shorter duration, is not an allowed answer, if each joint has a plan alone. A joint whose own plan is `LimitRange` gives that error to the whole
   call, also next to a partner so slow that the group would have a motion. Next to a joint of kind 7, whose time excludes every other one, `LimitRange`
   is allowed only if all joints of kind 7 arrive in the step of that time, it is at most 7000 s, the pace is in range and allows it, no duration in the step is possible with `C`, and the joints that pass the test have motions for it.

On a line the reference gets the least limit that the joints allow it. If none has one, or if it comes out at 1e9 or more, the reference has none, and the test is made for it. `LimitRange` then names no
joint, because the limit is not that of one joint. The reference can also be out of the solvers' range where each joint alone is not: it has the least jerk limit of all, and may need a speed from 1e9 on to
get rid of its acceleration. With a limit missing that is `LimitRange` too, without a name. `NoLine` is given only if the reference breaks a rule of `plan` with the limits that it really has.

| Wrong program | Clause that it breaks |
|---|---|
| refuses a joint without a limit, as before | the question exists, so `InvalidInput` is not allowed |
| puts `C` for the limit and does not test | 1, or 2 if it finds nothing up to 7000 s |
| answers `LimitRange` whenever a limit is missing | 3 |
| answers `LimitRange` although the other joints already need the time | 3 |
| answers `LimitRange` although a joint of kind 7 gives the time and all have a motion for it | 3 |
| answers `InvalidInput` for a joint of kind 6 | the question exists |
| answers `NoLine` where only `C` is in the way | the rules hold, so `NoLine` is not allowed |
| takes `T₀` rounded down, or the least common time of the others, for a joint of kind 7 | the time is the step that holds `T₀` |
| lets two joints of kind 7 with different times pass | the same |
| answers `TrajectoryDuration` for a group whose joints can take `t` | no `T` in the step is possible |
| gives a joint of kind 9 the speed that it starts with, or its limit where the group takes longer | the motion ends at the target |
| lets the speed of a joint jump that has an acceleration or a jerk limit | only a joint with neither gets a motion of kind 4 |

They are in [`tests/attacks/group_limits`](../tests/attacks/group_limits), and those for one joint in [`tests/attacks/limits`](../tests/attacks/limits).

## Not done

- In C, `motion_plan_axes` asks for usual limits: its answer holds only motions from rest to rest of one form, so use `motion_plan_joints`.
- The library refuses finite limits from 1e9 on.
- Jumps of the speed on a line. If no joint on a line has an acceleration or a jerk limit, the answer is `LimitRange`.
- In a group, a joint with a zero limit is `InvalidInput` if its constant acceleration is not 0 and below 1e-6 in size, or if that acceleration, or its speed in position control without a speed
  limit, is from 1e9 on. Alone it has a motion if it is in the target state, or if its steady motion is in the range of the next point.
- In a loop for several joints, a joint with a zero limit that goes on through a new plan of its group ([exception](#in-the-library)).
- Steady motions slower than `1e-6` or from 1e9 on, and, with a jerk limit and without a speed limit, some moves with a peak speed between
  1/4 of 1e9 and 1e9.
- That `Unbounded` has no fastest motion is argued above, not proved. That a motion with jumps takes at least `|D| / v` is proved.
