# The control loop for several joints

One controller for any number of joints, called once per control cycle. It is *The controller* of
[library-and-online-loop.md](library-and-online-loop.md) for a list of joints as `plan_joints` takes them
([many-axes-modes.md](many-axes-modes.md), *The first version*): each has a mode, a control, a current state, a target and limits.
The program is [`rattle/joint_loop`](../rattle/joint_loop/), from C
[`include/motion_joints_controller.h`](../include/motion_joints_controller.h), from Python `motion.JointController`.

## The calls

| Call | What it does |
|---|---|
| `controller(places, cycle)` | A controller for a cycle time from `1e-6` to `1e3` seconds, in the memory given. |
| `update(joints)` | One cycle: the state to command for each joint. |
| `protective_stop(limits)` | From the next `update` on every joint brakes to rest, whatever the input is. One entry of limits for each joint. |
| `release()` | Ends the stop. The next `update` plans from the current states of its input. |

The controller is plain data that the caller holds ([its memory](#the-interface-over-the-callers-memory)). For each joint it has the **request** that its motion was planned for, with
the last commanded state as the current state, the motion, its own or the one that it shares with a group, and the number of cycles `k` since that motion was planned. **Each joint counts its own
cycles.** The reason is the rule for planning again: one joint can get a new motion while another goes on with its old one.

A new controller is fixed in every word: it has no joints, and each of its places is `Off` with the same contents, those of a new controller for one joint:
a request of velocity control whose states are 0 and whose limits are 1, a motion whose words are 0, and the count 0. No call reads
these places before it plans, but the caller holds the memory, and equal calls have to give equal bits (`dirty` in [`tests/attacks/new_joint_loop`](../tests/attacks/new_joint_loop/src/lib.rt)).

## One cycle

A joint is **unchanged** if its mode is the one held and every field that its mode and control read is equal, as a number, to the one held. For a joint
that is `Off` these are the three numbers of its current state. For any other they are the fields that the one-joint loop compares.

1. **Stopping:** follow the stops. The input is not read.
2. **Following, with as many joints as are held, all unchanged:** follow the motions held. Nothing is planned.
3. **Otherwise plan.** With another number of joints than held, before the first plan and after a release, every joint is planned. Otherwise:
   - A joint that is unchanged and not in the group **keeps its motion** and its count.
   - The group (*The group* of the first version, for the input of this cycle) keeps its motions if every joint in it is unchanged. If one of them
     changed, all of the group is planned again, since they are to arrive together. This is so also while they move: the group is planned from the
     states commanded last. (Changed on 2026-12-25: before, a group in motion was the error `CommonDuration`, because `plan_joints` could plan several joints only from
     rest to rest. It now plans them from any state, and a target that changes on the way is the usual case for a robot.)
   - `plan_joints` plans the other joints, as one call for all of them. Their counts start at 0.
4. Each joint's count goes up by one, and its answer is the exact state at `k δ`, each value rounded toward zero, with `finished` (`k δ ≥ T`, compared exactly),
   `new_calculation` (this call planned this joint) and `time` (`k δ`, rounded to nearest). The answer of the call has also `finished`, whether
   every joint has finished, and `new_calculation`, whether this call planned at all.

**Why an unchanged joint is not planned again.** Planning again starts from the sample, which is rounded. A motion planned from
there can be longer than what was left, and a loop that plans in every cycle may then never arrive. Between several joints
this happens without anybody asking for it: one joint follows a target that moves, so its request changes in every cycle, and the others would be planned again each
time. With the rule above they are not. A joint that keeps its motion arrives when that motion ends, whatever the others do.
The rule is stricter than *replan* of one joint, which may switch to a plan that is shorter than the rest: here the motion that a joint has
is the one it had, so a joint that arrives with others stays together with them.

**The speed limit across plans.** `plan_joints` makes sure that a joint with a target acceleration does not pass its speed limit
after its own end while other joints still move. With kept motions that has to hold for all joints together, also the kept ones. So it is decided again for the
whole list: with `Rᵢ = Tᵢ − kᵢ δ` the time that joint `i` has left (negative once it has ended) and `R` that of another joint with `R ≥ Rᵢ`,
`|vf + af (R − Rᵢ)| ≤ v_max (1 + 10⁻¹²)`, exactly. If not, the call has the error `SpeedLimit` with that joint. The joint may be one that was
not changed: a new, longer motion of another joint can be the reason. A new target for it, for example one with `af = 0`, resolves it.

**A joint that is off has finished from its first cycle on**, also while it goes on moving: its motion is to go on as it is, and nothing is left of it to wait for. So a loop that
ends when the call has `finished` ends with such a joint in motion. Stop it first if it is to stand.

**After the last joint has ended** no speed is promised for a joint with a target acceleration, as in the one-joint loop.

## The protective stop

`protective_stop(limits)` plans for each joint its own stop from the last commanded state (*Which stop* of the one-joint controller), under that joint's
limits. Every joint gets one, also one that is `Off`, because a stop that leaves a joint moving is not a stop of the machine. Its limits are
therefore read and have to be in range.

- **It works from every state from which each joint can stop on its own**, also from an acceleration past the given `a_max`: that joint first gets back to it ([start-outside.md](start-outside.md)). (Changed on 2026-12-25: that
  was refused, and a refused stop does not stop.) There is no condition between the joints. In particular the error `Line` is
  not possible, so joints that are moving together can always be stopped, also where no straight line leads on.
- **Each joint stops as fast as it can by itself.** The joints do not come to rest at the same time, and joints on a line leave it. The reason: a stop that waits for
  the slowest joint takes longer for all others, and the first purpose of this one is to take speed out. A stop along the path is another function,
  which is not there.
- From a state within the limits every sample keeps `|a| ≤ a_max` and `|v| ≤ v_max` of that joint exactly, whatever the inputs are, until the release.
- If one joint cannot stop, no joint gets a stop: the call has the error of that joint, with its place, the **first** one if several cannot, and the controller **goes on as before**. The causes are the ones of
  one joint: limits out of range, a stop of more than `7000 s`, an acceleration too far past `a_max`, and with infinite or zero limits `NoMotion`, `Unbounded` and `LimitRange`
  ([library-and-online-loop.md](library-and-online-loop.md)). The caller has to look at the answer, and can
  call again with other limits.
- Before the first command, or with another number of limits than joints, it is `InvalidInput` without a joint.
- **One stop for each controller and each list of limits**, bit for bit: the contract admits one new controller and one answer (the clause `only`, 2026-12-25).
  For that the contract now says that the joint named is the first; before, any joint that could not stop would do
  ([`last_refused`](../tests/attacks/last_joint/src/wrong.rt)). The program named the first already, and none of its answers changed.

**Calls on one controller must not overlap.** A call reads the whole controller, computes, and writes it back. If a stop ran in another thread in between, `update` would
write the old motion over it and the stop would be lost, although it had answered that all is well. So a caller that wants a stop from another thread has two ways:

- set a flag there (an atomic one), and let the thread that calls `update` look at it before each `update` and call `protective_stop` itself. This never waits, so it is
  the one for a control loop. The stop starts at most one cycle later, and its answer comes in that thread.
- hold one lock around every call on that controller.

The Python controllers, of one joint and of several, have such a lock for the call itself, but not while they read their arguments, which may take any time. There
`stop` and `release` may come from any thread. (Written down on 2026-12-25. Before, no text said it, and the Python controllers could lose a stop.)

A stop during a stop plans again from the states reached. When all stops have ended, the joints are at rest exactly (`v = 0`, `a = 0`), so after the release any
group can be planned. A release before that plans from the states reached. The joints of a line have braked each by itself then, so they are mostly off it, and the call has the
error `Line`: stop again, or ask for another mode.

## Errors

The errors and the joint they name are those of `plan_joints`, with the place in the list given to `update`, not in the shorter list that was
planned. Beyond those:

| Error | Joint | When |
|---|---|---|
| `InvalidInput` | none | more joints than places; memory that is not a controller (the cycle time or the number of joints out of range) |
| `InvalidInput` | the first | a count that has reached `2^53` cycles, or a state that is too large for binary64, which only a joint that keeps accelerating can reach |
| `SpeedLimit` | the first | above |

**An error leaves the controller as it was**, and the output too. The motions held go on if the old request is passed again, so a caller that gets an error for a new
target can stay on the old one or stop.

`Line` is the answer when joints on a line are planned while they move and no straight line leads from their states to their targets: a new target off the line, or a release before
the joints have come to rest. A caller can let the group arrive, stop it first, or give the joints the mode `Time`.

## What is proved

The contracts are in [`rattle/joint_loop/specs/Lib.antt`](../rattle/joint_loop/specs/Lib.antt).

1. **Every call answers.** No input and no contents of the memory make a call panic or hang.
2. **When it plans, and what** (`Updated`, `Calculated`): exactly the rules 1 to 3. The planned joints have an answer of `plan_joints` with all of its contract.
3. **What it answers** (`Followed`): rule 4 for every joint.
4. **Errors** (`Uncalculated`, and `Followed` for the last cycle): each has one of the causes above, the joint named is a cause, and the controller is equal to what it was.
5. **Limits** (`Sound`, `Limited`): for a controller that `controller` made and only these calls changed, each commanded state of a joint that is not off keeps
   `|a| ≤ a_max (1 + 2·10⁻¹²)`, and in position control `|v| ≤ v_max (1 + 2·10⁻¹²)` until the last joint has ended, also for a joint that has ended before, and also
   when the motions come from different calculations. After a start outside the limits, or a limit lowered below what the joint has, this holds from the end of the way back on
   (`Covers`; for a joint of a group without the very start of its main part, see [start-outside.md](start-outside.md), point 10); before that the state keeps to the bounds of the way back (`Within`).
6. **The end** (`Arrived`): a joint that has finished, and is not off, is at its target, as for one joint. One cycle is left out: one that hits the very start of the main part after a way back, `k·δ = T_r` exactly.
   If the main part takes no time, the joint has finished there, and the state can miss the target by a rounding; from the next cycle on it is the target.
7. **The stop** (`Stopped`, and the theorem `stop-keeps` in [`proofs/Runs.antt`](../rattle/joint_loop/proofs/Runs.antt) over any number of cycles with any inputs).
8. **Arrival** (the theorem `one-motion`, there too): over any number of cycles in which a joint keeps its motion, whatever happens to the others, its answers are the
   samples of one motion at `δ, 2δ, 3δ, …`. So it has arrived after `⌈T/δ⌉` cycles.
9. **Passing the states back is enough** ([`proofs/Passed.antt`](../rattle/joint_loop/proofs/Passed.antt), for any number of calls that each answer and that do not begin during
   a stop). If the caller passes every commanded state back and changes nothing else, and no number of the first list that is compared is a NaN, then
   - `always-follows`: every call after the first one follows;
   - `one-calculation`: if the first call plans, all answers are of that one calculation, for each joint the samples of one motion, and only the first call has `new_calculation`;
   - `from-the-plan`: if there was no motion to keep, there is one answer of `plan_joints` for the first list, and the answers of joint `i` are the samples of its
     motion at `δ, 2δ, 3δ, …`.
   - `alone-back`: for one joint that is independent or off, it is enough that its own state is passed back. The others may change in every cycle, as long as their number
     stays: its answers are the samples of one motion from the first call on, that call's planning included.

   Not proved over many cycles: that a joint **of a group** goes on while joints outside of the group change and its states are passed back. Each single
   call is proved (point 2), and `one-motion` covers any number of them if the whole group is unchanged in each.

The C functions have the same contract for the controller that the caller's memory stands for
([`JointsOnline.antt`](../rattle/ffi/specs/JointsOnline.antt)). How it was tested is in the [notes](../rattle/joint_loop/NOTES.md#tests).

## Durations and the cycle time

A minimum duration, durations in whole cycles, a change of the cycle time while a motion goes on, and the mode in which all joints arrive together as soon as one arrives moving
are in [loop-durations.md](loop-durations.md). (Changed: the first version had none of them, and refused the two settings.)

## What is not there

- Stored exact states. A calculation starts from the numbers in the input.
- A way back for joints on a line: a start outside, or a limit lowered below the present speed, is the error `Line` there.
- A joint whose request is passed with a **measured** state instead of the commanded one is changed in every cycle, and its group is then planned in every cycle. Nothing says when it
  arrives, and joints on a line get the error `Line` as soon as the measured states are not on one.
- Nothing is promised about the position across a change of the input, or about where a stop ends.
- That a cycle that follows asks for no memory is tested and not proved
  ([how](determinism-and-running-time.md#the-allocator-counted)). `plan_joints`, called only in a cycle that plans, returns a list on the heap.

## The interface over the caller's memory

There is no largest number of joints. The reason: a call costs each robot only its own joints, and with a fixed maximum every robot would pay for the largest one in every cycle.

**The memory.** A controller is a *head* of 40 bytes (the cycle time, the mode, the number of joints in use, the timing) and one *place* of 1,040 bytes for each joint. A place has
three parts: `now`, what is held for the joint; and `next` and `answer`, room in which a cycle writes the motion after it and its answer. Both belong to the caller, who
gives them to each call with the number of places. A controller with more places than joints is allowed, so the number of joints can change while it runs.

**One cycle.** Every joint is computed into `next` and `answer` first. Only when all have an answer does `next` become what is held, and are the answers copied to the output. So
an error changes neither the head nor any `now` nor the output, without a second copy of the controller. `next` and `answer` may have changed: they mean nothing between two calls.
A cycle that follows asks for no memory. One that plans does.

| Call | Arrays, each with its length |
|---|---|
| `init(head, places, cycle)` | the places, which may be uninitialized |
| `update(head, places, joints, settings, out, flags, joint)` | the places; the joints; the output, one entry for each joint |
| `set_cycle(head, places, cycle)` | the places |
| `stop(head, places, limits, joint)` | the places; the limits, one entry for each joint |
| `release(head)` | none: only the mode changes |

`settings` are the minimum duration and the cycle for durations in whole cycles; null is the same as two zeros, no setting. `flags` gets the call's `finished` and `new_calculation`.

**What is refused**, as `InvalidInput` without a joint, and nothing changes:

- a null `head` or `flags`;
- no joints, or in `init` no places; more joints than places;
- an output that is not exactly as long as the list of joints, or, during a stop, as the number of joints in use. The reason: a shorter one could not hold the answer,
  and a longer one is a mistake about which joints are meant;
- another number of limits than joints in use;
- a head whose mode or timing is no code, or that says more joints than there are places; and a place in use whose `now` holds nothing that a call wrote. Places that are not in use do
  not change the answer, but have to be initialized: a cycle that plans for more joints than before reads them. `release` reads no place at all.

The place of the joint that an error names has 32 bits. A joint from the place `2³² − 1` on, which needs 4 TB of places, gets the number that stands for no joint.

**The planners and the questions** (`motion_plan_joints`, `motion_plan_axes`, `motion_check_axes`, `motion_shortest_times`, `motion_moves_duration`) take a list as a pointer and a length too, and
write to an array of the same length. Another length of the output, or no joints, is `InvalidInput`.

**What the caller has to guarantee**, because no program can check it from the inside:

- each array pointer points to at least as many whole, aligned values as its length says. With the length 0 it may be null. **A null array with another length is not refused, and is undefined**: the
  language of the proofs passes an array as a list that is there, and only a single value as one that may be missing;
- what an input points to is initialized. Places are, once `init` has answered that all is well;
- no two arrays or values of one call overlap, and calls on one controller do not overlap in time.

The wrappers for Python and C++ make the arrays themselves, so they never break the first two.
