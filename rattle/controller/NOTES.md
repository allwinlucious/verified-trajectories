# The online control loop, for one axis

`update` is called once per control cycle. It plans when the input changes, follows the motion it holds otherwise, and
returns the state to command. `protective_stop` makes it brake whatever the input says, until `release`.
[Specification](../../spec/motion.md#6-the-control-loop)

## The code

- `src/control.rt`: `Controller` (the cycle time, the clock of the motion, the mode, the timing, the expected
  input and the motion), `controller`, `update`, `update_timed`, `set_cycle`, `protective_stop` and `release`. The private `follow` gives out the
  next cycle, for a motion that is followed and for one that was just planned.
- [`outside_joints::clock`](../outside_joints/src/clock.rt) samples the motion at the time on it, says whether it has ended, and gives its jerk, on its way back too. That time is kept by
  [`joint_modes::clock`](../joint_modes/src/clock.rt): the cycles since the plan, and once the cycle time has changed the exact time since then. `stamp` rounds it to nearest for the answer.
- [`rattle/outside`](../outside/) plans and stops, also from a state outside the limits: its motion is a way back and a main part
  ([chapter 4](../../spec/motion.md#4-starting-outside-the-limits)). Within the limits it is [`rattle/motion`](../motion/): `src/cycles.rt` samples a trajectory at `k·δ`, a product
  that is never rounded, `src/ticks.rt` at the sum of cycle times, and `src/stop.rt` is the stop, over [`brake`](../brake/) or over `plan` in velocity control.
- The interfaces are [`rattle/ffi/src/online.rt`](../ffi/src/online.rt) (C,
  [`include/motion_controller.h`](../../include/motion_controller.h)) and
  [`python/motion/controller.py`](../../python/motion/controller.py). A C caller owns the memory of its controller,
  and every call checks what it finds there.

## What is proved

`specs/Lib.antt` states it; the build fails without the proofs, and there are no axioms or unproved modules.

- `update` plans exactly when it does not follow (`Updated`), and its answer is the state of that motion at the exact
  time `(k + 1)·δ`, or the exact sum of the cycle times once these have changed, each value rounded toward zero, with the jerk from that exact time on (`Followed`). `time` is this exact time rounded to nearest, and never goes down on one motion. An error leaves the controller as it was.
- `finished` is true exactly from the first cycle at or past the end on.
- For a controller that `controller` made and only these calls changed (`Sound`): every commanded state keeps, after the way back if there is one, `a_max`, and
  in position control `v_max` until the motion ends, both with `2·10⁻¹²` of relative room (`Bounded`, with what `plan`
  promises). After the end a target acceleration other than 0 is held, and carries the velocity on.
- For the same controllers, a finished motion commands the target acceleration; if that is 0, the target velocity; and if
  that is 0 too, in position control, the target position (`Arrives`). Left out is the cycle that hits the end of a way back exactly
  ([why](../../spec/motion.md#promise-finished-means-arrived)).
- A stop goes on whatever the input, and its limits are all checked, `v_max` too (`Stopped`, `Stops`).
- `Sound`, that the motion held is one that `plan` or the stop has promised, holds after `controller` and is kept by
  every call.
- On the way back the commanded acceleration and speed keep to the bounds of that part (`Bounded`, through `BoundsOn` of `outside_joints`).
- Each C function gives the controller's answer, for the controller that the caller's memory stands for, and refuses
  memory that stands for none, and without a stop a request that asks for no input ([`rattle/ffi/specs/Online.antt`](../ffi/specs/Online.antt)).
- A cycle that follows has one result (the clause `only` of `follow` and of `update`, `proofs/Single.antt`): the output and
  the controller after it, bit for bit. `controller` names the whole new controller (`Built`). For an `update` that plans
  this is not stated, because the contract of `plan` admits more than one motion.
- Such a cycle takes at most 1,168,340 steps, or 2,675,235 for a motion planned with a timing, and 93,000 more with a way back, the question whether the motion has ended and the jerk included (the clause `steps` of `follow_counted`,
  [where the number comes from](../../docs/determinism-and-running-time.md#the-work-of-a-following-cycle)).
- `proofs/Loop.antt` (`one-motion`): any number of calls without a new input give the samples of one motion.
  `proofs/Passed.antt` (`passed-back`): that is so when the caller passes the commanded state back and changes nothing.

Not proved: anything across a change of the input, for example a bound on the jump of the commanded position when the
caller passes in another state. The headers and the Python wrapper are written by hand and tested.

## Time per call

[`tests/time_controller.cpp`](../../tests/time_controller.cpp) times single calls of the C interface, here on a shared
cloud machine (AMD EPYC 7763, 2026-12-24, the library of commit `959b571`, before a cycle tried enclosures first, with every check that is described above): the
lowest and highest median of three runs, in µs, over 2,000 planning, 20,000 following and 5,000 stop calls for one motion
of each kind. The clock's own time is included.

| Motion | `update` that plans | `update` that follows | `stop` |
|---|---:|---:|---:|
| velocity, no jerk limit | 2.0 | 1.9 | 0.12–0.13 |
| velocity, from rest in acceleration | 3.3–3.4 | 3.7 | 0.14–0.15 |
| velocity, any state | 3.7 | 2.7 | 0.14 |
| position, rest to rest, no jerk limit | 2.2 | 2.1 | 0.12–0.14 |
| position, moving, no jerk limit | 3.4 | 2.0 | 0.12–0.13 |
| position, rest to rest | 2.6 | 2.8 | 0.14 |
| position, moving | 7.5–7.6 | 2.9 | 0.14 |
| position, any state | 8.1–8.2 | 3.0–3.1 | 0.14 |

Since 2026-12-25 a cycle tries the 128-bit enclosures first, as `sample` does, and takes the exact numbers only where those
cannot tell. The two libraries, built the same way and timed in turn on a desktop PC under other load (AMD Ryzen 7 9850X3D,
2026-12-25), gave these lowest and highest medians of three runs for an `update` that follows, in µs:

| Motion | Before | With enclosures first |
|---|---:|---:|
| velocity, no jerk limit | 1.7–1.9 | 0.54–0.58 |
| velocity, from rest in acceleration | 3.4–3.6 | 0.79–0.83 |
| velocity, any state | 2.4–2.6 | 0.77–0.82 |
| position, rest to rest, no jerk limit | 1.9–2.0 | 0.60–0.62 |
| position, moving, no jerk limit | 1.8–1.9 | 0.59–0.62 |
| position, rest to rest | 2.5–2.6 | 0.78–0.83 |
| position, moving | 2.6–2.9 | 0.80–0.86 |
| position, any state | 2.7–3.0 | 0.82–0.87 |

On the cloud machine, before the change, the 99th percentile was at most 57 µs for an `update` that plans, 14 µs for one that follows and 0.26 µs for `stop`. These are
measurements of eight motions, not a bound: `stop` can also call the slower solver of velocity control, for a state
outside the limits.

An `update` that follows asks for no memory: where an enclosure cannot tell it computes on exact numbers in buffers of
fixed size ([what is proved and tested](../../docs/determinism-and-running-time.md#a-following-cycle)). **The slowest cycle is not in this table**: over 2,508 runs
with small moves and huge limits among them, the slowest `update` that follows took 11 µs before, 68 to 71 µs with
the exact numbers in arrays returned by value (`2c32083`) and 15 to 21 µs since they are written into numbers that the
caller lends (`97a36939`; Intel Xeon 2.20 GHz). Right after the same call it takes 9 µs: the rest is that an exact
cycle is rare and finds its code and numbers outside the caches
([the measurement](../../docs/determinism-and-running-time.md#a-cycle-before-and-after-the-numbers-left-the-heap)).
