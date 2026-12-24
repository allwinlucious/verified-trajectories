# The online control loop, for one axis

`update` is called once per control cycle. It plans when the input changes, follows the motion it holds otherwise, and
returns the state to command. `protective_stop` makes it brake whatever the input says, until `release`.
[Specification](../../spec/library-and-online-loop.md#the-controller)

## The code

- `src/control.rt`: `Controller` (the cycle time, the number of cycles since the last plan, the mode, the expected
  input and the trajectory), `controller`, `update`, `protective_stop` and `release`. The private `follow` gives out the
  next cycle, for a motion that is followed and for one that was just planned.
- [`rattle/motion`](../motion/) plans, samples and stops: `src/cycles.rt` samples a trajectory at `k·δ`, a product
  that is never rounded, and `src/stop.rt` is the stop, over [`brake`](../brake/) or over `plan` in velocity control.
- The interfaces are [`rattle/ffi/src/online.rt`](../ffi/src/online.rt) (C,
  [`include/motion_controller.h`](../../include/motion_controller.h)) and
  [`python/motion/controller.py`](../../python/motion/controller.py). A C caller owns the memory of its controller,
  and every call checks what it finds there.

## What is proved

`specs/Lib.antt` states it; the build fails without the proofs, and there are no axioms or unproved modules.

- `update` plans exactly when it does not follow (`Updated`), and its answer is the state of that motion at the exact
  time `(k + 1)·δ`, each value rounded toward zero (`Followed`). An error leaves the controller as it was.
- `finished` is true exactly from the first cycle at or past the end on.
- For a controller that `controller` made and only these calls changed (`Sound`): every commanded state keeps `a_max`, and
  in position control `v_max` until the motion ends, both with `2·10⁻¹²` of relative room (`Bounded`, with what `plan`
  promises). After the end a target acceleration other than 0 is held, and carries the velocity on.
- For the same controllers, a finished motion commands the target acceleration; if that is 0, the target velocity; and if
  that is 0 too, in position control, the target position (`Arrives`).
- A stop goes on whatever the input, and its limits are all checked, `v_max` too (`Stopped`, `Stops`).
- `Sound`, that the motion held is one that `plan` or the stop has promised, holds after `controller` and is kept by
  every call.
- Each C function gives the controller's answer, for the controller that the caller's memory stands for, and refuses
  memory that stands for none, and without a stop a request that asks for no input ([`rattle/ffi/specs/Online.antt`](../ffi/specs/Online.antt)).
- `proofs/Loop.antt` (`one-motion`): any number of calls without a new input give the samples of one motion.
  `proofs/Passed.antt` (`passed-back`): that is so when the caller passes the commanded state back and changes nothing.

Not proved: anything across a change of the input, for example a bound on the jump of the commanded position when the
caller passes in another state. The headers and the Python wrapper are written by hand and tested.

## Time per call

[`tests/time_controller.cpp`](../../tests/time_controller.cpp) times single calls of the C interface, here on a shared
cloud machine (AMD EPYC 7763, 2026-12-24): the lowest and highest median of three runs, in µs, over 2,000 planning,
20,000 following and 5,000 stop calls for one motion of each kind. The clock's own time is included.

**These times are from before three changes:** `stop` now also checks `v_max` with exact numbers, every cycle checks that the
stored motion is a trajectory, and `brake` has a new algorithm. They were not measured again, so `stop` in particular may
take longer than the table says.

| Motion | `update` that plans | `update` that follows | `stop` |
|---|---:|---:|---:|
| velocity, no jerk limit | 30–38 | 29–35 | 0.07–0.08 |
| velocity, from rest in acceleration | 49–51 | 73–76 | 0.08–0.09 |
| velocity, any state | 34–36 | 45–47 | 0.09 |
| position, rest to rest, no jerk limit | 38–40 | 38–39 | 0.07–0.08 |
| position, moving, no jerk limit | 35–36 | 30–31 | 0.07–0.08 |
| position, rest to rest | 47–49 | 71–74 | 0.09 |
| position, moving | 69–72 | 72–75 | 0.08–0.09 |
| position, any state | 90–92 | 49–50 | 0.08–0.09 |

Every `update` takes one exact sample, which is most of these times. The 99th percentile was at most 0.21 ms except
twice, at 0.29 and 0.49 ms, on a machine that other programs share. These are measurements of eight motions, not a bound:
`stop` can also call the slower solver of velocity control, for a state outside the limits.
