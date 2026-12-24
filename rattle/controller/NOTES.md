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
- Every commanded state keeps the velocity and acceleration limits with `2·10⁻¹²` of room (`Bounded`), and the last
  one holds the target (`Arrives`).
- `Sound`, that the motion held is one that `plan` or the stop has promised, holds after `controller` and is kept by
  every call.
- Each C function gives the controller's answer, for the controller that the caller's memory stands for, and refuses
  memory that stands for none ([`rattle/ffi/specs/Online.antt`](../ffi/specs/Online.antt)).
- `proofs/Loop.antt` (`one-motion`): any number of calls without a new input give the samples of one motion.

Not proved: anything across a change of the input, for example a bound on the jump of the commanded position when the
caller passes in another state. The headers and the Python wrapper are written by hand and tested.
