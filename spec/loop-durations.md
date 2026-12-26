# Spec: durations and the cycle time in the control loops

`plan_joints` has two settings for the duration, a minimum and whole control cycles. The two control loops, for one joint
([library-and-online-loop.md](library-and-online-loop.md#the-controller)) and for several ([many-axes-loop.md](many-axes-loop.md)), only asked for the least
time. This file gives them both settings, lets the cycle time change while a motion goes on, and adds a mode in which all joints arrive together as soon as one of
them arrives moving. Everything that is not said here stays as those two files have it. **A loop that uses none of this gives the same bits as before.**

## The setting

A request has, next to the joints, one **timing**:

| Field | Meaning | None |
|---|---|---|
| `least` | The motion lasts at least this many seconds. Finite and `≥ 0`; `−0.0` is `0`. | 0 |
| `whole` | The motion lasts a whole number of the loop's own control cycles. | no |

There is no second cycle time in the request, since a loop has one: a duration in whole cycles of another length would end between two calls.

The planner's promises are those of [duration-settings.md](duration-settings.md): the first duration that is possible, not before `least`, and with `whole` the fewest cycles.

A `least` that is not finite or is negative is `InvalidInput`, without a joint, in every call that is not a stop, also if no joint would use it. The reason: a setting that
is wrong must not be found out only once a joint moves. One above 7000 s is `TrajectoryDuration` as soon as a joint uses it.

### When it is read

1. **Planned once.** The timing is part of the request. While the request stays the same, `update` follows the motion that it planned in the first cycle, and plans nothing.
   Two timings are the same if `least` is equal as a number and `whole` is equal.
2. **Counted from the first cycle of the request.** That cycle ends `δ` after the motion begins. So with `least = 1` and `δ = 0.1` the motion ends in the tenth cycle at
   the earliest. The minimum is not counted down: a request that is the same in the fifth cycle does not ask for one more second.
3. **A changed timing** is a changed request: every joint is planned again from its commanded state, and the new minimum counts from that cycle.
4. **A changed target** (or limit, mode or state) of a joint is a new request for the joints that the rules of the loop plan again, and `least` counts from that cycle *for those*. A joint that
   keeps its motion keeps its end. So a target that changes in every cycle moves the end along with it, and with `least` larger than the way needs the joint does not arrive while the target
   changes. That is what "a minimum duration of the motion to this target" means. A caller who wants a fixed instant passes what is left of it as `least` with the new target.
5. **After a refused update** nothing has changed: neither the motion nor the timing held nor the count. The old request, with the old timing, goes on in the next call without a plan.
6. **After a stop** has been released the next `update` plans, also for the request from before the stop, and `least` counts from that cycle in full. The stop itself has no minimum and no
   whole cycles: it takes out speed as fast as it can. During a stop the timing is not read, as nothing else is.

### The last cycle of a motion in whole cycles

A duration of `n` cycles is the exact product `n δ`. The motion has it rounded **up** to a binary64 number `T`, for the reason in [duration-settings.md](duration-settings.md#the-answer), so for about half
of all `n` the instant `n δ` lies before `T`, by less than one rounding step. A loop that compares `n δ ≥ T` then has `finished` one cycle late, and in cycle `n` a state that is not
the target. So with `whole`, for a motion whose duration is one number `T` (a motion of [group-motion.md](group-motion.md)):

> An instant `t < T` that is larger than the binary64 number before `T` counts as `T`: the state is that at `T`, and the motion has ended.

So such a motion is at its target, with `finished`, in cycle `n` exactly. The rule looks only at the motion and the instant, so it also holds after the cycle time has changed.
Without `whole` no instant is moved. (`motion_plan_joints` returns the number `n` for the same purpose; there the caller counts.)

## Joints that move independently

In `plan_joints` the settings are about the group, and a joint outside of it does not read them. In the loops **the timing counts for every joint, for each by itself**:

| Joint | With a timing |
|---|---|
| in the group | The group arrives together at the first time that is possible for all, as in `plan_joints`. |
| `Independent`, or waiting for nobody because its mode is `IfNecessary` and its target is at rest | Its own first possible duration that is at least `least`, and with `whole` its own number of cycles. It does not wait for another joint, so two such joints can have different ends, both after `least`. |
| standing: at rest at its target already | Nothing. It has arrived in the first cycle. It has no motion that could last longer. |
| `Off` | Nothing. It is not planned. |

The reason: a caller sets a minimum so that no joint arrives earlier, for example since something else has to be ready first. A joint that ignores it without a word breaks this. For the
one-joint loop it is the only meaning that the minimum can have.

`motion_plan_joints` itself is unchanged, since a caller of it today gets the independent joints' fastest motions with a minimum duration set, and old settings are to give the old bits.
In Rattle its counterpart for the loops is `plan_joints_each`.

An independent joint with a timing is planned as a group of one, so it has every guarantee of [group-motion.md](group-motion.md): it lasts exactly its duration and keeps its limits, and it is not the fastest motion followed by a wait.
So its limits are those of a group, and infinite limits and limits of 0 are allowed as there ([limits](unlimited-and-zero-limits.md#in-the-library)): with only a speed limit it goes at a lower speed, and one that a limit of 0 lets only go on has
one duration, or any if it is controlled by velocity and has its target velocity already. If the timing does not allow that one duration the error is `TrajectoryDuration` with this joint. Reason: the joint cannot wait at its target, so a longer motion
does not exist. (Until 2026-12-25 these limits were refused with a timing, since groups did not take them.) Without a timing, and at rest at its target, the joint is planned as before.
If no duration from `least` to 7000 s is possible for it, the call has the error `TrajectoryDuration` with this joint.

## A start outside the limits

With a start outside the limits, or a limit lowered below the present speed, the motion of a joint is its way back and then its main part ([start-outside.md](start-outside.md)). **To the timing the two are one motion:**

- **The minimum duration counts from the first cycle of the request, the way back included.** The main part lasts at least what the way back leaves of `least`. The reason: `least` says when something else will be ready, and a caller does not know beforehand whether a joint starts outside, or for how long it stays there.
  If the main part had `least` for itself, the joint would arrive later than was asked, by a time that nobody named. A way back is never made longer: it is safety, and stays the fastest one also if `least` leaves a lot of time.
- **Whole cycles count from there too.** The way back and the main part together last `n` cycles, the fewest that are possible. Where the way back ends inside of a cycle is no matter: no cycle begins there. In cycle `n` the joint is at its target, with `finished`, and in no cycle before.
  The rule for the last cycle is that of the table above with the end of the whole: the exact end is `T_r + T_main`, `T` is that number rounded up to binary64, and an instant that is larger than the number before `T` and not after the exact end counts as the end.
- **A joint that stands in its target state when its way back ends** has no motion left that could last longer, and arrives there, as a standing joint arrives at once. With a timing it can so be finished before `least`. That needs a target at rest, or without a position, that the way back happens to hit to the last bit.
- **A changed cycle time** changes no instant on a way back either: the time on the motion is one time for both parts.
- **The protective stop** has no timing, so its way back and its main part are the fastest ones.
- **Limits:** a joint with an infinite speed or acceleration limit that starts outside is planned with a timing too, and gets `LimitRange` only where its found time might not be the first, as in point 11 of start-outside.md. With a zero limit that is read a start outside is `NoMotion`. (Changed on 2026-12-26: before, a timing was `LimitRange` for both.)
- The time on the way back that is longer than `least`, or than a cycle, is no error. If the way back and the main part cannot end by 7000 s, the error is `TrajectoryDuration` with this joint.

## The cycle time can change

`set_cycle(δ')` sets the cycle time from the next `update` on, `1e-6` to `1e3` s as at the beginning. **The loop goes on along the same motions.** Nothing is planned.

Let `s` be the time of the last commanded state on a motion and `m` the number of cycles since the last change of the cycle time. Then the state in cycle `m` is that at

    s + m δ'

exactly, before it is rounded toward zero. `s` is stored exactly, so any number of changes adds no error. It can be: every cycle time in `[1e-6, 1e3]` is a whole multiple of `2⁻⁷²` s, since `1e-6` is at least `2⁻²⁰` and a
binary64 number has 53 bits. So is every sum of cycles, and two 64-bit words hold it up to `2⁵⁶` s, two thousand million years.

- **Setting the cycle time that is set** changes nothing at all.
- **During a stop** it holds too: the stop goes on along the same motion. After a release the next `update` plans, as always.
- **Before the first `update`** only the cycle time is set.
- `time` is the exact time on the motion, `s + m δ'`, rounded to nearest, before a change and after it. Without a change that is the binary64 product `n δ`, as before. **It never goes back on one motion**, also not in the cycle after a
  change: the exact time grows by a cycle time, and rounding to nearest keeps the order. The reason for one rounding: until 2026-12-25 the time after a change was rounded toward zero, and with `δ = 999.9` s in cycle 17181588 and
  then `δ' = 1e-6` s it went from 17179869841.2 to 17179869841.199997. Now `time` is one conversion and one product, and has no search.
- **The cycles of a motion are counted on across a change**, at most `2⁵³` of them. The next `update` is refused, as without a change. Otherwise a change would give a loop at that end new cycles, and the limit would depend on it.
- **The time on a motion ends at `2⁵⁶` s once the cycle time has changed.** Within `2⁵³` cycles it can only get there with cycles of 8 s or more. `set_cycle` is refused if the time so far is not below it, and the next `update` if its cycle
  would reach it. Both leave the controller as it was. A stop, or a new request, begins a new motion with a new time.
- **Whole cycles** are about the cycle time at the time of planning. A motion that was planned to last `n δ` keeps this duration when the cycle time changes, so it can then end between two
  cycles; `finished` comes with the first cycle at or after its end. To have it end on a new cycle would be a new plan, and nobody asked for one. The next plan uses the new cycle time.
- A changed cycle time is not a changed request.
- An error (a cycle time out of range, memory that is not a controller, or a time from `2⁵⁶` s on) leaves the controller as it was, with the old cycle time.

A cycle time that is measured anew in every cycle can be set in every cycle. Commands computed with the wrong cycle time are not made good: the state in a cycle is that at the time counted so far.

## All together as soon as one arrives moving

There are two ways to synchronize only when it is needed, and both are useful:

| Mode | Rattle | C | Python | Who waits |
|---|---|---|---|---|
| **the moving ones together** (as before) | `Mode::IfNecessary` | `MOTION_TIME_IF_NECESSARY` = `MOTION_MOVING_TOGETHER`, 1 | `"time_if_necessary"` or `"moving_together"` | Only the joints that arrive moving arrive together. One whose target is at rest takes its own time and waits there. |
| **all together if one is moving** (new) | `settle` | `MOTION_ALL_IF_MOVING`, 5 | `"all_if_moving"` | As soon as one joint arrives moving, all arrive together. If every target is at rest, each joint takes its own time. |

The new mode is a choice between two old ones, made for the whole list in each call: each joint that has it is a `Time` joint if some joint of the list **arrives moving**, and an `Independent` one if none does.
*Arrives moving*: the target has a velocity or an acceleration that is not zero, and the mode is not `Independent` or `Off`. A joint with one of these two modes takes no part in any synchronization, so it does not cause one.

So all that is said about `Time` and `Independent` holds for it, the timing above included. In the loop:

- If a target changes so that now some joint arrives moving, or now none does, the choice changes, and the joints with this mode are planned again. The others keep their motions if the rules of the loop let them.
- While the choice stays, a joint with this mode that is `Independent` by it keeps its motion when another one changes.

The mode works in `motion_plan_joints` too. A call without it is not changed.

## Memory and time

A cycle that follows asks for no memory, also after a change of the cycle time, with whole cycles, and for a motion with a minimum duration. This is tested by counting, as for the loops so far
([how](determinism-and-running-time.md#the-allocator-counted)). A loop without a timing and with one cycle time gives the same bits as before. The loop for several
joints is as fast as before. The one for one joint takes about 16 ns longer, 3% of a cycle that follows: its memory holds the timing and the longer kind of motion. A cycle of one joint with a timing takes about 2.6 µs instead of 0.6 µs, as its motion is on exact numbers.

## Proof obligations

1. `Updated` for both loops has the timing in what is compared, and in what the plan is asked for.
2. The answer is the state at the exact time above, with `finished` decided exactly, and the jerk from that time on, also after a change of the cycle time and in the last of whole cycles.
3. `set_cycle` changes the cycle time and the way the time is stored, and nothing else: request, motion, mode and the time on each motion are equal before and after.
4. The guarantees of both loops (limits, the end, the stop, one motion over many cycles) hold with a timing and across changes of the cycle time. `time` is in each of these answers the number that the exact time on the motion rounds to,
   which while no cycle time has changed is the product of the count and the cycle time, and it never goes down from one answer to the next.
5. With `whole` and an unchanged cycle time, a motion that was planned for `n` cycles has `finished` in cycle `n` and not before.
   Proved for one joint that does not stand still, over any number of cycles (`ends-in-its-cycle` in [Whole.antt](../rattle/controller/proofs/Whole.antt)). For several joints the same rule
   for the last cycle is proved for one motion of `n` cycles (`ends-in` and `not-before` in [Whole.antt](../rattle/joint_modes/lemmas/Whole.antt)); that every motion of a group
   is such a motion, over a whole loop, is tested against a model and not proved. With a way back the same is proved of one joint, but for one that stands in its target state when its way back ends (`Comes-to-rest`).
6. The new mode gives each joint the mode in the table, and leaves all other joints as they are.

## Wrong programs

| Wrong program | What it breaks |
|---|---|
| ignores the timing, or reads it only for the group | the plan |
| compares the timing not at all, so a changed minimum goes unnoticed | when it plans |
| counts the minimum down, or plans in every cycle with a minimum | planned once |
| gives `least`, or the cycles, to the main part alone, so a joint that starts outside arrives late | the plan |
| ends a motion with a way back at the end of the main part's own last cycle | the last cycle |
| drops the timing on an error, or keeps the new one | an error changes nothing |
| compares `n δ ≥ T` with whole cycles, and is one cycle late | the last cycle |
| moves instants without `whole` | the answer at the exact time |
| gives the jerk at the count times the new cycle time, or at the rounded time | the jerk in the answer |
| changes the cycle time and goes on with the count times the new one, so the motion jumps | the time on the motion |
| stores the time rounded | the same |
| rounds `time` toward zero, before a change or after it | the time in the answer |
| begins to count at 0 again when the cycle time changes, and goes on past `2⁵³` cycles | the end of the clock |
| plans again when the cycle time changes | nothing else changes |
| starts the motion again when the cycle time changes | the time on the motion |
| sets the cycle time out of range, or half of it on an error | an error changes nothing |
| makes every joint `Time`, or only the moving ones, in the new mode | the table |
