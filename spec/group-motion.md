# Spec: the motion of a joint in a group

[duration-settings.md](duration-settings.md) finds the common duration of joints that already move, and for each joint the numbers of its
motion. This file says what position, speed and acceleration those numbers mean at a time, so that a controller can read them.

**Status.** Implemented and proved: `rattle/shared_motion` and `rattle/group_motion`. `sample` and `sample_cycle` are proved for all kinds and for the scale, and so are the four functions that write a motion from the answer of a solver.
`together` and `arrange`, which plan all joints of a group, are proved too, also for joints on a line, and `plan_joints` of the library calls them.

## Why there is a second kind of motion

The fastest motion of one joint is a list of at most seven phases (`Trajectory` in `rattle/motion`). A motion of exactly a given
duration `T` is different in three ways:

* With a jerk limit it is the **mix** of two motions of the duration `T`, with the weight `m`: `(1 − m)·low + m·high`, at every instant.
* Each of the two can have nine phases: a ramp that removes `a0`, seven phases from acceleration 0 to 0, and a ramp that builds up `af`.
* One phase is what the others leave of `T`. Its length is not a binary64 number, so it is not stored. That is why every joint of the group ends at exactly the same `T`.

`Trajectory` stays as it is, with its proofs and its speed. A single joint, and a group from rest to rest, still get one.

## The numbers

| Field | Meaning |
|---|---|
| `kind` | 0: position control with a jerk limit. 1: velocity control with one. 2: position control without one. 3: velocity control without one. 4: position control with jumps of the speed |
| `t` | the duration `T` |
| `j` | the limit on the rate: the jerk limit for the kinds 0 and 1, the acceleration limit for 2, the number 1 for 3 and 4 |
| `p0, v0, a0`, `pf, vf, af` | the states at both ends of this joint. For the kind 4, `v0` is the speed before the motion, which no sample gives |
| `weight`, `l0 … l4`, `h0 … h4` | kind 0: `m` and the two rows of [fixed-duration-general.md](fixed-duration-general.md) |
| `down`, `l0` | the other kinds: the direction, and the level of [fixed-duration-state.md](fixed-duration-state.md) |
| `rp, rv, ra`, `rvf, raf`, `num`, `den` | the reference motion and the scale `num / den`, see below |

In the kinds 1 to 4 the words `weight`, `l1 … l4` and `h0 … h4` say nothing, and they are 0. The caller stores the motion, so without this rule two builds could give
other bits for one motion (`noisy` in [`tests/attacks/group_motion`](../tests/attacks/group_motion/src/lib.rt)).

**Scale.** The phases describe a *reference* joint that starts at `rp, rv, ra`. This joint moves as

    p(t) = p0 + (num / den) (r(t) − rp),   v = (num / den) r',   a = (num / den) r''.

Off the line the reference is the joint itself and the scale is `1 / 1`. On a line all joints of the group have the same reference, and `num / den` is
the ratio of two speeds or distances, kept as two numbers. So the joints are at the same fraction of their way at every instant, exactly.

## What is promised

`sample(motion, t)` is, for a finite `t ≥ 0`, the exact state at `t`, each number rounded toward zero to binary64:

1. at `t = 0` the state `p0, v0, a0`; for the kind 4 the motion itself at 0, so the position `p0` and already the constant speed (or with `T = 0` the target). For a joint without a jerk limit the words say
   `a0 = -0.0`, and where `T > 0` the acceleration is that of the motion at 0. A joint with a jerk limit keeps its own `a0`: the motion of a follower starts with the reference's acceleration times the ratio, which can
   differ from `a0` by what the line allows, also where `a0` is 0 (its words say `+0.0` for both zeros);
2. for `0 < t < T` the scaled mix above, computed without any rounding;
3. from `T` on the target held: `af`, `vf + af τ`, `pf + vf τ + ½ af τ²` with `τ = t − T`. In velocity control the position goes on from the one that was reached.

Without a jerk limit the acceleration jumps. **At a switch it is that of the phase that begins there**, phases that take no time skipped, and at `t = 0` that of the first phase. This is the rule of a joint on its own
([library-and-online-loop.md](library-and-online-loop.md#sampling-at-any-time)) and of the jerk. One rule for both, so that a motion does not read differently when the joint moves in a group. A caller who wants the acceleration before a switch samples before it.

`sample_cycle(motion, k, δ)` is the same at the exact product `k δ`.

It is refused, as for a `Trajectory`, for numbers that are not such a motion (a number that is not finite, a `kind`, `down` or row number out of range, `j ≤ 0`,
`den ≤ 0`, `t < 0`, a row with a phase of negative length, or a row whose phases do not add up to `T`, as the questions about a joint of a group need them), for a time that is negative or not finite, and for a state too large for binary64. Nothing else is refused. The error is always `InvalidInput`.
(Named since 2026-12-25: the contract left the error open for a time out of range, so `TrajectoryDuration`, which says that the motion takes too long, was a possible answer to the time NaN.
See `late` in [`tests/attacks/group_motion`](../tests/attacks/group_motion/src/lib.rt).)

## From the answer of a solver

`blend(p, pf, T, joint, answer)` writes the motion for a joint of `moving_axes_general`: position control with a jerk limit, from the position `p`. `pf` is the target that is held at the end.
From the answer of the solver for `T` it promises, for the motion as `sample` computes it:

1. the numbers of the motion are those of the joint and of the answer, and `sample` never refuses the motion as malformed. No phase of its rows is negative and
   each row takes exactly `T ≤ 7000` (`Spanned`). `sample`, `duration`, the jerk and the [questions about a joint of a group](library-and-online-loop.md#questions-about-a-joint-of-a-group)
   refuse words with a negative phase, so without this promise it could not be proved that they answer for every planned motion. None of them tests the `7000`;
2. at every instant in `[0, T]` the acceleration is within `A` exactly, and the speed within `V (1 + 2⁻⁴³)`;
3. just before the target is held, at `T`, the acceleration is `af` exactly, the speed is within `2⁻⁴³ V` of `vf`, and the position within `2·2⁻⁴³ V (T + 1000002·2⁻¹⁰²²)` of `p + D`.
   The finer errors of [fixed-duration-general.md](fixed-duration-general.md) hold too: the answer of the solver meets its whole contract, and clause 1 names its numbers.

`p + D` is the exact sum. The joint's `D` is `pf − p` rounded once, so at `T` the held target differs from it by that rounding.

`blend_uneven` does the same for a joint whose limits differ by direction. Its promise 2 is said of each limit by itself: the acceleration keeps to both exactly, and the speed is within `v_max (1 + 2⁻⁴³)`
upwards and `v_min (1 + 2⁻⁴³)` downwards, at every instant. The solver tests its rows only where phases meet and where the speed turns; that the limits then hold in between is proved here
([`Track.antt`](../rattle/shared_motion/proofs/Track.antt)). In 3, `V` is the larger of the two speed limits.

The other three kinds have a function each, from an answer of `fixed_duration_state` for `T`: the direction and the level `x`. `gap` is the distance from `x` to the next binary64 number,
`T⁻` the binary64 number before `T`, and `err(R, b, c) = gap R T + ½ (|b| + |c|) R (T − T⁻)`.

| Function | At every instant in `[0, T]` | At `T`, before the target is held |
|---|---|---|
| `velocity_jerk` | `\|a\| ≤ A` | the acceleration is `af` exactly, `J \|v − vf\| ≤ err(J, a0, af)` |
| `velocity_skew` | `−l ≤ a ≤ A`, for a limit in each direction | as `velocity_jerk` |
| `position_plain` | `\|a\| ≤ A`, `\|v\| ≤ V` | the speed is `vf` exactly, `A \|p − pf\| ≤ err(A, v0, vf)` |
| `velocity_plain` | `\|a\| ≤ A` | `\|v − vf\| ≤ gap T` |

**Kind 4** has one constant speed, `x` in the direction `down`: `p0 ± x t`, and the acceleration 0. The speed jumps to it at the start and to `vf` at `T`
([why](unlimited-and-zero-limits.md#neither-acceleration-nor-jerk-limited)). `position_jumps` writes it from an answer for the way from `p0` to `pf` at the rate `V`: `|v| ≤ V` at every instant in `[0, T]`, and
`|p − pf| ≤ gap T` at `T`, before the target is held.

**A constant acceleration `a`**, for a joint with a zero limit, needs no kind of its own: in velocity control it is kind 3 with the level `|a|`, and in position control kind 2 with the rate `|a|` and a level that is not
reached by `T`, or for `a = 0` the level 0. `coast` writes it. `sample` is exact, so all that is missed at `T` comes from `T`, which is a binary64 number and not the exact time `T₀` in `(T⁻, T]`:
at most `|a| (T − T₀)` of the speed, and `|vf| (T − T₀) + ½ |a| (T − T₀)²` of the position.

As in the rest of the library, a joint without a jerk limit ignores the acceleration that it had before: the group's words say `a0 = -0.0`, and `sample` gives the acceleration of the motion.

| Wrong program | Clause that it breaks |
|---|---|
| holds the start until `T` | 2 |
| samples only one of the two motions | 2 |
| rounds the phases to binary64 and ends a little before or after `T` | 2 |
| goes on after `T` | 3 |
| refuses a time or a motion | the refusals are named |
| swaps the two rows, or leaves out the weight | 1 of `blend` |
| gives the motion of another duration | 1 of `blend` |

## All joints of a group

`together(inputs, pace)` plans the joints of one group. An input is that of `plan` ([library-and-online-loop.md](library-and-online-loop.md)), and `pace` says which common duration is wanted: the shortest, the shortest of at least
a given time, or the fewest whole control cycles that last at least a given time.

Each joint asks one question of the solver of its kind:

| Control | Jerk limit | Question |
|---|---|---|
| position | finite | `D = pf − p0`, rounded once, from `v0, a0` to `vf, af` within `V, A, J` |
| velocity | finite | from `v0` to `vf`, with `a0, af` at the ends, within `A` and `J` |
| position | none | from `p0` to `pf`, with `v0, vf` at the ends, within `V` and `A`. `af` has to be 0 |
| velocity | none | from `v0` to `vf` within `A`. `af` has to be 0 |
| position | none, and no acceleration limit either | from `p0` to `pf` at the rate `V`. `v0` and `vf` have to be within `V`, and `af` has to be 0 |
| both, with a zero limit | any | whether a constant acceleration takes it there at all; and at what time |

`V` and `A` are raised to a start that is past them by at most `10⁻¹²` of them, as `plan` does. Otherwise a joint that a controller samples at its limit could be planned alone, and not in a group.
A limit that is used has to be in the accepted range itself. (Corrected: for the limit `∞`, which no speed is within by the rule for raising, the speed at the start took its place.)
An infinite `V`, or with a jerk limit an infinite `A`, is replaced by the largest number below 1e9 and tested afterwards
([unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#joints-that-arrive-together)).
`D` has to be as close to `pf − p0` as `plan_axes` asks for. A rounded difference always is, unless it overflows, and `plan` refuses such a joint first. The program still checks it, so
that the contract does not rest on that.

What is promised:

1. The common duration, and the answer for each joint, are what [duration-settings.md](duration-settings.md) promises for these questions. So the duration is the shortest one, within the bounds there.
2. The motion of each joint is written from its answer, with everything that this file says above. All of them have the same duration, as one number.
3. `InvalidInput` names the first joint that has no question in the accepted range. Without a name it is about the group: no joint at all, or a time or cycle out of range. That it is the first is proved since
   2026-12-25; before, any joint without a question would do (`last_named` in [`tests/attacks/group_motion`](../tests/attacks/group_motion/src/lib.rt)).
4. `TrajectoryDuration` means that no duration up to 7000 s is possible, as in [duration-settings.md](duration-settings.md). With a joint that has only one time, because of a zero limit, 1 and 4 are as
   [unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#joints-that-arrive-together) says.
5. `LimitRange` names a joint without a speed or acceleration limit that might need more than the number in its place to be faster, where the other joints do not need the time by themselves. 1 and 4 hold under the limits that the joints really have.

| Wrong program | Clause that it breaks |
|---|---|
| refuses every group, or a valid joint | 3 and 4 |
| plans a slower group than it could | 1 |
| gives one joint the motion of another, or one motion too few | 2 |
| changes a limit or a target before it asks | the question is stated number by number |

### Limits that differ by direction

A joint with such limits asks the solver for a limit in each direction, by position ([fixed-duration-general.md](fixed-duration-general.md#one-joint-with-different-limits-in-each-direction))
or by velocity ([fixed-duration-state.md](fixed-duration-state.md#a-limit-for-each-direction)), with a jerk limit and all limits in the accepted range. Each limit is raised by itself to a start that is past it, as `plan` does
(point 4 in [library-and-online-loop.md](library-and-online-loop.md#limits-for-each-direction)). No number stands for a missing one, so such a joint has no question then. Reason for asking its own solver only where the limits
differ: a joint with equal limits keeps its answers, bit for bit, and its speed.

## A group with joints on a line

`arrange(members, pace)` is what `plan_joints` calls. A member is an input and whether it has to stay on the line. With at most one such joint it is `together`, since one joint is always on
its line. Several move as one: the **reference**, one of them, is planned under limits that hold for all, together with the joints off the line, and each other one gets its motion times a
ratio `num / den` of two binary64 numbers. So all are at the same share of their way at every instant, exactly, and the time is the least in which that is possible. This is
*Phase synchronization* of [many-axes-modes.md](many-axes-modes.md#phase-synchronization) with one of the joints as `u`.

**The reference.** Five numbers of a joint are proportional on a line: `v0`, `vf`, `af`, `a0`, and the way `pf − p0`, rounded once. (`a0` only with a jerk limit, and the way only in position control.)
They are tried in this order, without those that are 0 for all, and without a `v0` of at most `2⁻²⁰` s (about 10⁻⁶ s) times the `a0` of the joint that has the largest `v0`. The first by which every joint is on the line decides. The first joint that has the largest of it is the reference. The way is the last, because it is the least exact: near the target the
rounding of a sampled position is much of what is left of it. (Changed on 2026-12-26: before, the first number that is not 0 for all decided, whatever the others said. A speed that a loop samples where it changes its sign is all rounding, and tells no ratio. A joint without a jerk limit does not
contradict it, because its `a0` is not compared: without targets in motion it was then sent along at any ratio, also in the wrong direction. The acceleration alone makes such a small speed in 10⁻⁶ s, so it tells the ratio better. Where the first number put every joint on the line and is no such speed, it still decides.) If some joint has a jerk limit, the reference is one with a jerk limit, because the others say nothing about the acceleration at the start.
The ratio of a joint is that of this number, and 1 if it is 0 for all. If this number is `a0` and the joint has no jerk limit, its ratio is that of the ways. Where the way of the reference tells none either, it is that of the acceleration that is given for the joint, over `a0`: in velocity control, or if this way is
at most `2⁻²⁰` of the larger of its two positions (then their rounding can be more than about `10⁻¹⁰` of it) or `2⁻⁴⁰` s² times `a0` (what `a0` moves in 10⁻⁶ s). (New on 2026-12-26. Else the acceleration given for a joint without a jerk limit is not used. Nothing else is left to tell the ratio here, and the loop gives the one that it commanded, which has it.
If it is 0 or not finite the ratio is 0, so a joint that moves is not on the line.)

**Who is on the line.** A joint has to be controlled as the reference is. Its `v0`, `vf`, `af` and, with a jerk limit, `a0` have to be the reference's times the ratio, up to `10⁻¹²` of the number itself.
In position control its exact way has to be that of the reference times the ratio, up to `10⁻¹⁰` of its way and `2⁻⁵⁰` of the positions that it comes from (its own, and the reference's times the ratio).
The state at the start may also be off by what the reference does in `10⁻¹²` s, times the ratio: `v0` by its acceleration `a0` for that long, `a0` by its jerk limit for that long, and the way by its speed `v0` for that long. (New on 2026-12-26. On a way back along the line, point 15 of [start-outside.md](start-outside.md),
each joint has a rate of its own, rounded. Where the acceleration, the speed or the way of the line goes through 0, what is left of it is rounding, so no share of the number itself can bound it.) The rounding of a rate is `2⁻⁵²` of what the rate does, so `10⁻¹²` s covers that of more than an hour. The tests are in
exact arithmetic. So no error of the target is a share of a limit, and states that a controller sampled along the line pass, on the way back too. (That they pass is tested, not proved.) The motion starts at the joint's own state and holds its own target, so a joint that is
off by less than that is off the exact line by as much, and no more, when the target is held.

**The limits.** The reference's limit is the least `limit · den / |num|` over the joints on the line, rounded toward zero, for the speed (position control only), the acceleration and the jerk.
Where the speed or acceleration limits of some joint on the line differ by direction, this is done for each direction of the reference, and a joint with `num < 0` runs the other way: its limit downwards counts for the reference upwards, and the
other way round. If the limit downwards is left with 0, by rounding, the one upwards is 0 too: a lower limit of 0 would mean that both are the same. A 0 upwards alone stays, and is out of range for such limits. Where both come out the same, the reference has equal limits. Where the limits of one kind differ, every speed limit (in position control) and
acceleration limit has to be there: if one is `1e9` or more, or infinite, also of the other kind or in both directions, the error is `LimitRange` without a joint, since no number stands for it there.

What is promised:

1. The reference and the other joints of the group have what *All joints of a group* promises for these inputs: the shortest duration, or the fewest cycles.
2. The motion of a joint on the line has the phases of the reference, its own states at both ends, and the ratio above.
3. `Line` names a joint that asked for the line: one that is not on it with the reference, or the reference itself if it breaks a rule of `plan` with these limits, although each joint has one within its own.
   (That it is the first that is not on the line is tested, not proved.) The second can be when one of these limits is below the accepted range, or when the least speed limit and the least jerk limit are those of different joints: the acceleration at the start cannot be removed in time.
   Where the reference has no speed or no acceleration limit, a number stands for it ([unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#joints-that-arrive-together)). If the reference is out of
   the accepted range with that number and breaks no rule without it, the error is `LimitRange`, and names no joint.
4. The other errors are those of the group. Each joint is asked first whether it has a question at all.

It follows, and is proved, that every joint on the line keeps to its own acceleration limit and, in position control, to its own speed limit with a relative `2·10⁻¹²`, as every other joint does, and where its limits differ by direction to each of them, with
`1.4·10⁻¹²` of the larger one. That its acceleration changes no faster than its jerk limit allows, between two times after the start and before the end, is proved in the same way: exactly, or up to a relative `10⁻¹²` if the limits of the group were raised.

**Arriving in motion.** A state that was sampled is rounded. If the only motion that is as fast ends at a limit in motion, the rounded state can miss it by a hair, and the next possible duration is much
later: the joint has to turn and come again. In 15,000 replans on the way to a target in motion this was so for 402 single joints (2.7%), and for 416 of 15,000 groups of three (2.8%). Then, and only then, the limits of the joints of the group are
raised by the same few units in the last place, at most a relative `2⁻⁴²`; a joint that starts further than that past a limit keeps its own. The rule is [*A start that misses a limit by its rounding*](library-and-online-loop.md#a-start-that-misses-a-limit-by-its-rounding); with it none of 15,000 was late.
It does not last for hundreds of replans of one motion, since each uses up some of the room. So a caller that goes on with a motion should keep it, and plan again only when something changes.

| Wrong program | Clause that it breaks |
|---|---|
| sends one of several joints that asked for the line another way, or lets it start later | 2 |
| gives a slower motion on the line than there is | 1 |
| plans the reference under its own limits only | the limits |
| refuses a group because the limits of a joint differ by direction, or looks at the upper ones only, on a line or off it (`turned_away` and `upper_only` in [`tests/attacks/group_motion`](../tests/attacks/group_motion/src/uneven.rt)) | 3, and the limits of the joint |
| gives the error `Line` to a group without two such joints | the error says that there are two |
| gives the error `Line` for a joint with the numbers of the reference | 3 |
| gives the error `Line` where only the number for a missing limit is in the way | 3 |
| gives the error `Line` for a joint without a jerk limit, because of its `a0` | who is on the line |
| takes another reference if two are as large, so that the words of the answer are not determined | the reference |
