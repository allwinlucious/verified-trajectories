# Spec: limits that are infinite or zero

A user leaves out the speed limit or the acceleration limit, or sets a limit to zero for a joint that must not move.
Until now only the jerk limit may be infinite, and every other limit must lie in `[1e-6, 1e9)`
([library-and-online-loop.md](library-and-online-loop.md)). This spec says what each combination means for one joint,
and how a thin layer over the existing solvers answers it: [`rattle/unlimited`](../rattle/unlimited/). It has no
solver of its own.

**Reason for the change (2026-12-24).** An infinite limit is the plain way to say "no limit". A user who writes a large
number instead has to know that it may not reach 1e9, and does not learn whether it changed the motion.

## Words

- `v`, `a`, `j` are the limits of speed, acceleration and jerk. Each is **zero** (also `-0`), **usual**
  (in `[1e-6, 1e9)`), **large** (finite, `≥ 1e9`) or **infinite**.
- A **motion** takes some time `T ≥ 0`, starts in the current state, ends in the target state and keeps to every limit
  at every instant. An infinite limit asks nothing.
- With a finite jerk limit a state is a position, a speed and an acceleration. With `j = ∞` the acceleration may jump, so
  a state is a position and a speed: the current acceleration is not read, and the target acceleration must be 0, as
  in the library.
- In velocity control the position is not controlled and `v` is not read, whatever it is.

## What each combination means

Position control. The first row that applies counts.

| `v` | `a` | `j` | Meaning | Answer |
|---|---|---|---|---|
| zero | any | any | The joint must not move. | `0 s` if it is at the target and at rest there, else `NoMotion` |
| any | zero | any | The speed never changes. | `0 s`, `NoMotion` or `NeedsSolver`, see *Zero limits* |
| any | any | zero | The acceleration never changes. | the same |
| any | infinite | infinite | The speed may jump. | `Unbounded`, see below |
| usual, large or infinite | usual | infinite | Trapezoid: full acceleration, a cruise if `v` is reached. | the fastest motion, by `position_state` |
| usual, large or infinite | usual, large or infinite | usual | Jerk-limited; a limit that is not there is never reached. | the fastest motion, by `position_jerk_general` |
| any | large | infinite | | `LimitRange` |
| any | any | large | | `LimitRange` |

Velocity control is the same with one row less: the acceleration takes the place of the speed, and the jerk that of the
acceleration. With a usual `j` and any `a` that is not zero the answer is the fastest change of speed. With `j = ∞` and
a usual `a` nothing is new, and the library answers it as before (`velocity`); the layer does not take that case.

With `j = ∞` the acceleration may jump, so position control without a jerk limit is a call of its own (`trapezoid`), which
does not ask for a current acceleration. The other two calls (`position` and `velocity`) answer `WithoutJerk` for
`j = ∞`.

A positive limit below `1e-6` is `LimitRange`, unless another limit is zero: then the rows for zero limits come first.

## A limit that is not there

Let `C` be the largest binary64 number below 1e9. Where `v` is large or infinite, the solver gets `C` in its place, and so
for `a`. The answer is the fastest motion under the real limits only if no faster one needs more than `C`. This is
checked after solving, not assumed.

**Why the check is enough.** Let `T` be the time of the fastest motion under the stand-ins. Any motion of a time
`t ≤ T` starts at the acceleration `a0`, ends at `af` and changes it by at most `j` per second, so at every instant

    |a| ≤ (|a0| + |af| + j t)/2        and, with R the smaller of that and a,        |v| ≤ (|v0| + |vf| + R t)/2.

If both are at most `C` for `t = T`, every motion that is at least as fast keeps to the stand-ins. The solver's motion is
the fastest of those. So it is the fastest of all, and the missing limit was never reached. If the check fails, the
answer is `LimitRange`: a motion that fast might need 1e9 or more.

The time `T` in the check is the returned duration, enlarged by a share of `2⁻²⁰` and by `2⁻²⁰ s`, which covers the
solver's rounding.

**When does it fail?** From rest to rest without a jerk limit, exactly when the peak speed `a T / 2` comes to 1e9. With a
jerk limit and no other limit it asks `j T² ≤ 4·C`, while the peak speed is `j T²/8`, so moves whose peak speed is
between 1/8 of 1e9 and 1e9 are refused although they could be answered. That is a known gap of the layer, not a wrong
answer.

A motion that cannot be done in 7000 s is `TrajectoryDuration` if the check holds at 7000 s, and `LimitRange`
otherwise: then a motion with a speed above 1e9 might do it in less.

## Zero limits

With a zero limit there is nothing to choose: at most one motion joins two states, apart from waiting where the joint
is. The layer decides exactly, without rounding, which of three cases holds.

- **`0 s`**: the target is the current state.
- **`NoMotion`**: no motion of any duration exists. This is proved for every such answer. So a joint with `v = 0` that is
  asked to move, or that moves already, is `NoMotion`.
- **`NeedsSolver`**: the states lie on the one line that the joint can follow, for example `a = 0`, a joint that cruises at
  2 m/s and a target ahead with the same speed. A motion exists and takes `(pf − p0)/v0`. No solver here returns it, because
  all of them need a positive acceleration limit. **This combination needs a new, small solver.** It does not come
  up for a joint that must not move.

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

## Errors

| Error | When |
|---|---|
| `InvalidInput` | a NaN or infinite number in a state; a NaN or negative limit; a state past a limit that is there, or, with a jerk limit, one whose settled speed is past the speed limit; a target acceleration that is not 0 with `j = ∞` |
| `LimitRange` | a positive limit below `1e-6`; a large `j`, or a large `a` with `j = ∞`; or a missing or large limit, and the motion or its states might pass 1e9 |
| `NoMotion` | a zero limit, and no motion of any duration exists |
| `NeedsSolver` | a zero limit, and the states lie on the one line there is, away from each other |
| `Unbounded` | neither `a` nor `j` limited, and the state is not the target |
| `TrajectoryDuration` | every motion takes more than 7000 s |
| `WithoutJerk` | `position` or `velocity` is called with `j = ∞`; `trapezoid` or the library's `velocity` answers that |

With a zero limit, a state past a limit is `NoMotion` and not `InvalidInput`: no motion from it keeps to the limits.

## What is promised

For every input of the layer ([`rattle/unlimited/specs`](../rattle/unlimited/specs/Lib.antt)):

1. An answered motion is the solver's own answer under the limits `v'`, `a'` that the layer returns with it, with all of that
   solver's contract. `v'` is `v` where `v` is usual and `C` where it is not, and so for `a'`. The end errors that count
   for a small move are therefore the solver's bounds relative to the motion itself, not the ones relative to `C`.
2. The least time over all motions **under the real limits** exists, is at most 7000 s, and is the returned duration
   within the solver's accuracy.
3. Each error holds only for the inputs of the table above. `LimitRange` for a missing limit names the check that failed,
   so refusing a move that passes it is not an allowed answer.
4. No input makes it panic or hang. It calls one solver once.

## Not done

- Several joints. `plan_axes` still asks for usual limits. A joint that must not move can be left out of the call.
- The library, C and Python do not call the layer yet.
- `NeedsSolver` above, and the moves between 1/8 of 1e9 and 1e9.
- That `Unbounded` has no fastest motion is argued above, not proved.
