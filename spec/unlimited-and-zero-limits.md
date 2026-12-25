# Spec: limits that are infinite or zero

A user leaves out the speed limit or the acceleration limit, or sets a limit to zero for a joint that must not move.
Until now only the jerk limit may be infinite, and every other limit must lie in `[1e-6, 1e9)`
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
| any | infinite | infinite | The speed may jump. | `Unbounded`, see below |
| usual, large or infinite | usual | infinite | Trapezoid: full acceleration, a cruise if `v` is reached. | the fastest motion, by `position_state` |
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

- **At the target**: the motion of 0 s. With `v` zero this includes equal accelerations that are not 0: the motion of 0 s keeps
  to every limit.
- **No motion**: no motion of any duration exists. This is proved for every such answer. So a joint with `v = 0` that is
  asked to move, or that moves already, is `NoMotion`.
- **Steady**: for example `a = 0`, a joint that cruises at 2 m/s and a target ahead with the same speed. The motion takes
  `(pf − p0)/v0`, or `(vf − v0)/a0` for a constant acceleration. The proved solver `position_state` returns this time: it is
  asked for a cruise at the constant rate with that rate as its limit. It takes rates from `1e-6` to below 1e9, so a steady
  motion with a slower or faster rate is `LimitRange`. The first version refused all of them with an error of its own, `NeedsSolver`, which is gone.

## Neither acceleration nor jerk limited

With `a = ∞` and `j = ∞` the speed can jump. Then a motion can be made shorter and shorter without reaching a
shortest one: from rest to rest the time comes as near to `|pf − p0| / v` as one likes, or to 0 without a speed limit,
and does not get there. The answer is `Unbounded`, except that a joint already in the target state gets `0 s`.
(There is one case with a fastest motion, a joint that already cruises at exactly `v` with the target ahead at that speed.
It is `Unbounded` too.)

A user may mean something else by this: a joint whose speed does jump, from its current value to `v` and at the end to the target
speed. That takes `|pf − p0| / v`, the time that motions only come near to, and it is what Ruckig returns for these limits. It is not a
motion as defined above, because its speed at the start is not that of the joint. If the library should offer it, it needs a name of
its own.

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

## Not done

- Several joints. `plan_axes` still asks for usual limits. A joint that must not move can be left out of the call.
- The library, C and Python do not call the layer yet.
- Steady motions slower than `1e-6` or from 1e9 on, and, with a jerk limit and without a speed limit, some moves with a peak speed between
  1/4 of 1e9 and 1e9.
- That `Unbounded` has no fastest motion is argued above, not proved.
