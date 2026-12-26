# The online control loop, for several joints

[Specification](../../spec/many-axes-loop.md)

`update` is called once per control cycle with any number of joints, each with an input as for `plan` and a mode. It returns the state to
command for each of them. `protective_stop` makes every joint brake whatever the input says, until `release`.

## How it works

- `src/several.rt`: a controller is a `Head` and one `Place` for each joint, in an array of the caller's ([`places.rt`](src/places.rt)). A place holds the joint's request, its motion (`Motion`: a trajectory of its own, or one that it shares with a group) and its own clock (`Held`):
  the cycles since the motion began, and once the cycle time has changed the exact time since then ([`clock.rt`](../joint_modes/src/clock.rt)).
- In each cycle `current` and `all_unchanged` decide whether anything changed. If not, `follow` takes every motion one cycle on. One cycle of a joint is the same for
  both kinds of motion: `sample`, `ended` and `jerk` of `outside_joints::clock`, all at the exact time that `later` of `joint_modes::clock` gives, on a way back too, and `stamp` of [`controller`](../controller/NOTES.md) for the time in the answer, rounded to nearest.
- `set_cycle` writes the time on each clock exactly, without the cycle time that led to it, and changes the cycle time. No motion is planned.
- If something changed, `plan` gives `calculate` ([`slices.rt`](src/slices.rt)) copies of the motions held and the joints asked for, with the mode that `all_if_moving` stands for now (`Ask` in [`places.rt`](src/places.rt)). It asks `plan_joints_each` (`outside_joints`: [`joint_modes`](../joint_modes/NOTES.md), and ways back for joints outside their limits) for the joints that do not keep their motion,
  with the timing of the request: the group as `plan_joints` does, and each joint that waits for no other as a group of one if there is a timing. It puts the answers between the motions that are kept (`weave`), and compares the speed of every joint with its limit until each other
  one ends (`first_leaves`), exactly, from the length and the rate of each motion (`span`, `rate`).
- `protective_stop` asks `stop` of `outside` for each joint by itself: that of [`motion`](../motion/), after a way back if the acceleration is past the limit.
- The interfaces are [`rattle/ffi/src/joints_online.rt`](../ffi/src/joints_online.rt) (C,
  [`include/motion_joints_controller.h`](../../include/motion_joints_controller.h)) and
  [`python/motion/joints_controller.py`](../../python/motion/joints_controller.py).

**Which joints keep their motion.** A plan from the commanded state starts at a rounded state and can take longer than what was left of the old
one. So planning a joint again without need can keep it from ever arriving. Here a joint that did not change is never planned again because of
others, unless it is in a group of which one changed: those are to arrive together.

**What `replan` would change** (the one-joint call that keeps the rest of a motion unless a new one is strictly shorter; it is not connected). The loop does not
need it to arrive: it never plans a joint again whose request is unchanged and whose commanded state came back. To get a shorter motion where there is one:

- Putting it in the place of `plan_joints` in `calculate` does nothing. `replan` keeps a rest only for an unchanged request, and `keeps` has taken those joints out before.
- It belongs in the choice itself (`follows`, `keeps` and `asked` in `src/several.rt`), for the unchanged joints outside the group.
- Its answer "keep" has to leave the motion and the count as they are. `weave` starts every planned joint at count 0.
- `replan` accepts a held motion only if the state is its sample at the rounded `(double)count * cycle`. This loop commands the sample at the exact `k·δ`, and with
  `δ = 0.001` the two can differ in the last bit, so `replan` would plan afresh. It needs a variant on the exact time.
- A group needs one decision for all of its joints, or they do not arrive together.
- `first_leaves` stays after it, since a shorter motion of one joint changes how long the others hold.
- In the contract it changes `keeps`, `asked`, `woven`, `Woven` and `Uncalculated` in [`specs/Lib.antt`](specs/Lib.antt), then `Goes-on` and the theorems over many cycles, the wrong
  answer `no-replan` in [`tests/attacks/joint_loop`](../../tests/attacks/joint_loop/proofs/Refused.antt), and `Model.keeps` in the checker.

**Threads.** A call writes in the places that the caller gives, so calls on one controller must not overlap, or a stop is lost. The Python wrapper has a lock; C callers
have [two ways](../../spec/many-axes-loop.md#the-protective-stop).

**Memory.** A cycle that follows works in the caller's places and asks for no memory: `sample`, `ended` and `jerk` compute their exact numbers in buffers of fixed size, as in the one-joint loop, also for a motion that a joint shares with its group.
That is tested for three joints, with motions of their own and as a group, and not proved ([`tests/check_cycle_cost.py`](../../tests/check_cycle_cost.py)). A cycle that plans does ask: `plan_joints` returns a list, and the comparison of the speeds
computes on numbers of the heap.

## What is proved

[`specs/Lib.antt`](specs/Lib.antt) states it; the build fails without the proofs, and there are no axioms or unproved modules.

- Every function is total: no input and no contents of the memory make a call panic or hang.
- `Updates`: a call plans exactly when something changed, and which joints. The planned ones have an answer of `plan_joints_each` for the timing of the request with all
  of its contract, the others the motion that they had (`Woven`). No joint of the result passes its speed limit before another ends (`First-leaves`).
- `Followed`: every answer is the state of the joint's motion at the exact time one cycle after the last, each value rounded toward zero, and the jerk from that time on: `(k + 1)·δ`, with `k` the joint's own count,
  and after a change of the cycle time the exact sum of the cycle times. With whole cycles a time in the last rounding step before the end is the end. `time` is this time rounded to nearest.
- An error has one of the stated causes, the joint it names is a cause, and the controller is what it was.
- For a controller that `controller` made and only these calls changed (`Sound`): every commanded state of a joint that is not off keeps `a_max`, and in position control `v_max` until the
  last joint has ended, both with `2·10⁻¹²` of relative room, also when the motions come from different calculations (`Limited`). A
  joint that has finished is at its target (`Arrived`), also at the end of a motion that it shares with a group.
- `Stopped`: every joint gets its own stop, also one that is off. It is refused only if a joint cannot stop by itself, never because of what
  they are together.
- `Recycled`: `set_cycle` changes no request, no motion and no time on a motion, and an error leaves the controller as it was.
- Over any number of cycles, from these contracts alone ([`proofs/Runs.antt`](proofs/Runs.antt)): `one-motion`, a joint that keeps its motion gets the samples of that
  one motion at the sums of the cycle times, `δ, 2δ, …` if that never changes, whatever happens to the others, so it finishes on time, and the time in its answers never goes down (`Never-back`); and `stop-keeps`, after a stop from states within the
  limits every joint keeps `|a| ≤ a_max` and `|v| ≤ v_max` exactly, for any inputs, until the release.
- Each C function gives this answer for the controller that the caller's memory stands for, and refuses memory that stands for none
  ([`rattle/ffi/specs/JointsOnline.antt`](../ffi/specs/JointsOnline.antt)).

[`tests/attacks/joint_loop`](../../tests/attacks/joint_loop/proofs/Refused.antt) proves for every program that wrong answers of nine kinds do not meet this
contract. No wrong program that meets it was found.

- Also over any number of cycles ([`proofs/Passed.antt`](proofs/Passed.antt)): a caller that passes the commanded states back and changes nothing else gets the samples of one
  calculation, the planning call included (`always-follows`, `one-calculation`, `from-the-plan`), and a joint outside the group gets those of one motion if only
  its own state is passed back (`alone-back`).

Not proved: that with whole cycles every motion of the loop has `finished` in its cycle `n` and not before. For one motion of `n` cycles the rule for the last cycle is proved (`ends-in` and `not-before` in
[`joint_modes/lemmas/Whole.antt`](../joint_modes/lemmas/Whole.antt)), and for the loop of one joint the whole statement; here it is compared with a model ([`tests/check_joint_loop.py`](../../tests/check_joint_loop.py)).
Also not proved: that a joint of a group goes on over many cycles while joints outside of the group change and its states are passed back (each call is proved, and `one-motion` covers
many if the whole group is unchanged in each, `Goes-on`); anything across a change of the input, as for one joint; which joint is named if several are a cause (the program names the first), but for a stop, whose contract names the first (`Stopped`); the header
and the Python wrapper, which are written by hand and tested.

## Not there

- A way back for several joints on a line: `Line`.
- A motion on from a line that the joints have left, as after a release during a stop: that is the error `Line`.
- A proved bound on the size of the exact numbers in a cycle of a motion shared with a group.
- A joint that keeps its motion gets no faster one when its limits stay and others change. A change of its own request always plans.
- A stop along the path, or one in which the joints come to rest together.

## Tests

[`tests/check_joint_loop.py`](../../tests/check_joint_loop.py) has the loop a second time, in Python and from the spec alone, and compares every state, time, flag, error and named
joint bit for bit: 900 random sessions with 25,338 answered cycles, 1,043 stops, 360 releases (53 of them before the joints were at rest) and 1,662 errors of `update`, 0 differences. In 741 of the cycles a group was planned while it moved. 43 joints
with a group, an error of the last one, a new target of the first and a stop are compared too. An error changed no bit of
the memory. In 2,734 of the cycles some joints were planned while others kept their motions. 3,000 more calls ran on memory that no call wrote.
[`tests/test_joint_loop_checker.py`](../../tests/test_joint_loop_checker.py) shows that the checker refuses eleven loops with one mistake each.
Ruckig is not compared here: the motions are those of `plan_joints`, which are.

## Time per call

Median and 99th percentile in µs of single calls of the C interface, called from Python, on a shared PC (AMD Ryzen 7 9850X3D, 2026-12-25, much other work running). One set of limits, a group
and one independent joint; 60 calls that plan all, 60 stops, 6,000 of each other kind of `update`.

| Joints | The group starts | plan all | follow | plan the independent one, the others go on | `protective_stop` |
|---:|---|---:|---:|---:|---:|
| 1 | at rest | 3.1, 88 | 2.9, 5.6 | | 3.4, 6.1 |
| 3 | at rest | 5.7, 29 | 4.1, 6.0 | 7.1, 18 | 3.7, 5.0 |
| 6 | at rest | 8.9, 27 | 5.7, 13 | 8.8, 21 | 3.9, 5.5 |
| 32 | at rest | 43, 83 | 21, 39 | 24, 57 | 5.9, 9.9 |
| 3 | moving (before the change below) | 257, 422 | 8.3, 42 | 12, 50 | 3.5, 25 |
| 6 | moving (before) | 521, 1,219 | 16, 81 | 25, 93 | 3.9, 7.1 |
| 32 | moving (before) | 6,144, 13,839 | 84, 165 | 87, 162 | 7.6, 18 |

These are measurements of a few motions, not a bound. **A new target for a group in motion costs far more than one from rest**: the search asks the general solver for every joint at several
durations.

**Planning a group in motion** was measured again on the same PC with a load of 3 to 7 from other work. *Before* has the
[limits raised against a detour](../../spec/library-and-online-loop.md#a-start-that-misses-a-limit-by-its-rounding), which cost a second solve where a start and a target are in motion, but not yet the faster search: *now* enclosures are
asked before exact numbers, and guesses in binary64 say where a search starts ([how](../fixed_duration_general/NOTES.md#enclosures-first)). The medians of one size are 3.7 to 6.4 times as fast in each of three runs.
[`tests/time_groups.cpp`](../../tests/time_groups.cpp) calls `motion_plan_joints` of both libraries in turn on the same random groups, each joint with limits of its own and half of the targets at rest.
Next to a joint that a zero limit lets only go on, or whose speed jumps, nothing changes: such a joint is solved without enclosures and guesses (`group_motion` gives it its motion, and `fixed_duration_state` that of
a jump), and only its partners with a jerk limit use them, at the common duration. Of 2,000 random groups of each kind the program compares, 1,061 and 2,000 have a motion, and all answers are the same words as before.
Median and 99th percentile in µs of 900 calls, each number the middle one of the three runs:

| Joints | before | now |
|---:|---:|---:|
| 2 | 524, 975 | 83, 275 |
| 3 | 699, 1,903 | 125, 344 |
| 6 | 1,232, 3,262 | 257, 647 |
| 12 | 1,912, 4,240 | 453, 909 |
| 32 | 3,924, 6,393 | 1,053, 1,662 |

The medians of the three runs differ by up to a factor of 1.8, and those of the two libraries go up and down together.

With the start and the target of every joint in motion, 300 groups each, `plan_joints` from Python, median and 99th percentile in ms, again the middle one of three runs:

| Joints | before | now |
|---:|---:|---:|
| 6 | 1.2, 2.5 | 0.26, 0.47 |
| 32 | 4.4, 8.7 | 1.4, 1.8 |

Where a detour is avoided it takes about five times as long: 0.7 ms for 3 joints and 1.4 to 1.7 ms for 6 in the median (3.5 and 6.6 ms before), 2 to 3 and 3 to 5 ms for 99 of 100, in two runs with 100 and 61 such plans.

The loop itself: the `update` that plans a group on its way to new targets at rest, called from Python as in the first table, with one set of limits (1, 4, 30) and one independent joint
beside the group. Both libraries ran in turn, three runs of 100 such calls for each size. Median and 99th percentile in µs, each number the middle one of the three:

| Joints | before | now |
|---:|---:|---:|
| 3 | 274, 422 | 75, 200 |
| 6 | 497, 696 | 141, 239 |
| 32 | 1,855, 2,800 | 588, 916 |

With 100 calls the 99th percentile is nearly the slowest one. For 32 joints a call that plans does not always fit in a cycle of 1 ms, and with targets in motion mostly not.
