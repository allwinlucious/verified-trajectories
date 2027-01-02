# Motion: what this library promises

This library computes how a robot joint gets from the state it is in to the state it should reach, as fast as its limits allow,
for one joint or for any number of joints together. This page says which answers it gives and what they are worth. How they are
found, and why nothing is faster, is in [docs/math.md](../docs/math.md).

Chapters 1 and 2 have the definitions, the limits and the errors. Chapters 3 to 8 say what each function promises, for limits that
are equal in both directions. Chapter 9 is about limits per direction, for one joint and for joints that arrive together. Chapter 10 is about equal bits and the work of a call. **All tolerances are in one table, in chapter 11, and all that is
not proved is listed in chapter 12.**

## How to read this page

**Promises.** Each heading that starts with *Promise* is the name of one promise. The last lines under it say what stands behind
it:

- **Lean** names a theorem of [`lean/`](../lean/), recorded in [`lean/statements.txt`](../lean/statements.txt). It is about real
  numbers: about the problem, not about the program.
- **Contract** names what is proved of the program itself, as `crate function: clause`, or without a clause if the function has
  only one or if the one that is meant has no name there, and as `crate module::function` where two modules have a function of that
  name. It is recorded in [`statements/`](../statements/). A name in brackets after it is a definition that the clause uses.
- **Theorem** names a statement about the contracts, mostly about many calls in a row, that is proved in a file of
  [`rattle/`](../rattle/) or [`tests/attacks/`](../tests/attacks/) and not recorded in `statements/`.
- **Tested, not proved** means what it says.

The functions of the library are in several crates, each over the one before: `outside` over `motion` for one joint,
`outside_joints` over `joint_modes` for several. The upper one adds the starts outside the limits (chapter 4). For every other
input it hands on the answer of the lower one, and this page cites the lower one there (`outside plan` (`Planned`),
`outside_joints plan_joints_at: planned` (`Planned`)).

What the proofs themselves rest on is in [docs/trust.md](../docs/trust.md).

**Numbers.** Inputs and outputs are binary64 floating-point numbers. An input counts as exactly the number that it is, and a
comparison in this page is exact unless a tolerance is written there. Two small numbers come up often:

| Name | Value | Meaning |
|---|---|---|
| `u` | `2⁻⁵³ ≈ 1.1·10⁻¹⁶` | rounding a number to binary64 changes it by at most this share |
| `η` | `2⁻¹⁰⁷⁴ ≈ 4.9·10⁻³²⁴` | the smallest positive binary64 number |

In a term with `η`, or with a power like `2⁻¹⁰²²`, every quantity stands for its bare number in the units in use, so `η/j_max` is
a time in seconds.

**Units** are the caller's choice, the same throughout: this page writes metres and seconds. Only the bounds on time are fixed, in
seconds.

**The functions** that the promises are about:

| Function | What it answers | Chapter |
|---|---|---|
| `plan` | the motion of one joint; `check` says why it refuses an input | 3, 2 |
| `plan_joints`, `plan_axes` | the motions of several joints; `check_axes`, `shortest_times` go with the second | 5 |
| `controller`, `update`, `protective_stop`, `release` | a **controller** holds a motion and gives the state to command in each control cycle | 6, 7 |
| `replan` | a new motion or "go on", for a caller without a controller | 6 |
| `stop` | the motion that brakes a joint to rest | 7 |
| `recovery` | how long a motion that starts outside the limits takes to get back within them | 4 |
| `sample`, `duration`, `jerk`, `extrema`, `first_time_at`, `first_time_at_speed`, `phases`, `span` | questions about a motion | 8 |

In C each has the prefix `motion_`. The C++ header and the Python and Rust interfaces call the C functions.

## 1. The problem

A **joint** is one coordinate that moves. Its **state** is a position `p`, a velocity `v` and an acceleration `a`. A **motion**
starts in the **current state** `(p0, v0, a0)` and ends in the **target state** `(pf, vf, af)`.

**Limits.** At every instant of a motion

    v_min ≤ v ≤ v_max,    a_min ≤ a ≤ a_max,    |jerk| ≤ j_max,

where `v_min` and `a_min` are negative. The **jerk** is the rate at which the acceleration changes: between two instants that are
`s` seconds apart it changes by at most `j_max·s`. The jerk limit is the same in both directions.

Usually the limits are **equal in both directions**: `v_min = −v_max` and `a_min = −a_max`. This page then writes `|v| ≤ v_max`
and `|a| ≤ a_max`. The library takes different ones too, and chapter 9 says what then holds; the chapters before it are
about equal limits. Where a theorem covers different limits, the page says so.

**Without a jerk limit** (`j_max = ∞`) the acceleration may jump. It is then no part of the state: `a0` is not read, and `af` has
to be 0. Only for joints on a line (chapter 5) `a0` can count here too.

**Control.** What has to be reached is one of two things:

| Control | The target | Limits that hold |
|---|---|---|
| by position | `pf`, `vf` and `af` | speed, acceleration, jerk |
| by velocity | `vf` and `af`; the position goes where it goes | acceleration, jerk |

**Duration.** A motion takes a time `T ≥ 0`. The **least time** `T*` is the smallest duration of any motion from the current to
the target state within the limits. A motion of that duration is a **fastest** motion. "Fastest" on this page is always meant over
all motions whatsoever, not only over those of some simple shape.

A **group** has one arrival time for all its joints. With just one joint and no duration setting, the joint is free to take its
own least time. Chapter 3 gives the stronger promises for that case. Chapter 5 says which joints must arrive together and how
the library chooses their common duration.

**Settled speed.** A joint cannot drop an acceleration at once. While it takes `a0` away as fast as the jerk limit allows, its
velocity still changes, and ends at

    v0 + a0·|a0| / (2·j_max).

This is the settled speed of the current state. For the target, read backwards in time, it is `vf − af·|af| / (2·j_max)`. If one
of the two is past a speed limit, then so is the joint, sooner or later, whatever it does, unless the motion is over before.

### Promise: a fastest motion exists

If the current and the target state are within the limits, and in position control with a jerk limit both settled speeds are too,
then a motion exists for every distance, and one of them is a fastest one. The least time is attained, not only approached.

- **Lean**, for limits per direction: `Directional.closed_isLeast` (position control with a jerk limit), `Ramp.fastest_isLeast`
  (position control without a jerk limit, and velocity control with one), `Velocity1D.fastest_isLeast` (velocity control without
  one).

### Promise: longer is not always possible

From rest to rest every duration above the least time is possible too. Otherwise there can be **blocked** durations: longer than
the least time, and yet no motion takes exactly that long. Every duration from some point on is possible.

- **Lean:** `Position1D.exists_moves_iff` (rest to rest, without a jerk limit), `ManyAxes.rest_target_wait` (with one: a joint
  can wait at a target at rest), `Ramp.exists_moves_iff_gaps` (exactly which durations are possible
  without a jerk limit, limits per direction), `Directional.feasible_iff` (the same with one),
  `PositionJerkGeneral1D.eventually_exists_motion` (every long enough duration).

### Promise: no direction is special

Turning all signs around (positions, velocities, accelerations, and with them the lower and upper limits) leaves the least time as
it is. So does running the motion backwards in time, with `a_min` and `a_max` exchanged accordingly.

- **Lean**, for limits per direction: `Recovery.durations_mirror`, `Recovery.durations_reverse` (with a jerk limit),
  `Ramp.durations_mirror`, `Ramp.durations_reverse` (without one).

### Example

A joint passes a point at 1 m/s and has to be at that same point again, at 1 m/s. Its limits are 1 m/s and 1 m/s², without a jerk
limit. It can do so in 0 s, because it is already there. If it may not, it has to brake, go back beyond the point, and come again.
That takes 4 s at least. So the possible durations are 0 s and everything from 4 s on, and 2 s is blocked.

## 2. Inputs, limits and errors

### What is accepted

| Input | Accepted | Not read |
|---|---|---|
| `p0`, `pf`, `v0`, `vf`, `a0`, `af` | any finite number, within the limits below | `a0` without a jerk limit, but for joints on a line ([chapter 5](#promise-moving-on-one-line)); `pf` in velocity control |
| `v_max` | from `10⁻⁶` to below `10⁹`, or `∞`, or 0 | in velocity control |
| `a_max`, `j_max` | the same | |
| `v_min`, `a_min` | 0, `−v_max` and `−a_max`: equal limits; other numbers: chapter 9 | `v_min` in velocity control |
| `tolerance` | from 0 to `1e9` inclusive. The default is 0 | in velocity control or when switched off |
| time to sample at | finite, `≥ 0` | |
| cycle time | from `10⁻⁶` to `10³` s | |
| `min_duration` of a group (chapter 5) | finite, `≥ 0`; `−0.0` counts as 0 | without a group |

In C a list of joints is a pointer and a length. There is no largest number of joints. The list for the answers has to be as long
as that of the joints, otherwise the call is `InvalidInput`. With the length 0 the pointer may be null.

`plan_axes`, `check_axes` and `shortest_times` take joints at rest, and no limit that is 0 or `∞`. The Python functions of these
names do take such limits, with the answers of `plan_joints`, `check` and `plan`, and `plan_axes` there also takes states in
motion. Python has one rule more: its `plan_joints` refuses a `min_duration` or a `cycle` that is 0, negative or not finite, also
without a group; for no setting, leave it out. And one iterator given for two arguments is refused: the two would share its
numbers, and each joint would get wrong ones without an error.

A field that is not read may hold anything, also something that is not a number. Tested, not proved, is that it changes no bit of
an answer ([test](../tests/checks/check_repeat.py)).

**The target has to fit the limits**, unless one of the limits is 0 (*a zero limit holds still*, below):

- `|vf| ≤ v_max` in position control, `|af| ≤ a_max` with a jerk limit, and `af = 0` without one;
- in position control with a jerk limit, its settled speed is within the speed limit.

**The current state may be outside the limits.** The joint then first gets back within them, and chapter 4 says how. The state is
*within the limits* if the same three numbers are within them: the velocity in position control, the acceleration with a jerk
limit, and the settled speed in position control with a jerk limit.

The [duration cap](#promise-too-long-means-that-nothing-was-found) is **7000 s**. For an untimed joint on its own or a stop,
it applies separately to the way back and the main motion. For a group that waits for a return or a joint with a timing,
it applies to the whole motion.

### Promise: a small excess is accepted

A controller that runs at a limit is handed back a state that rounding has pushed a hair past it. So the current velocity, the
current acceleration and the current settled speed may each be past their limit by up to a share of `10⁻¹²` and still count as
within it. For that call the limit then counts as raised to that value, in both directions; the raised limit has to be below `10⁹`
too. This page writes `V`
and `A` for the speed and acceleration limits **that count**: `v_max` and `a_max`, or the raised ones.

A target gets no such room. The settled speed of the target is compared with `V`.

- **Contract:** `motion plan: planned` (`Holding`); `fast one::plan` (`Counts`, `Settles`), `fast parabola_plan::plan` (`Arch-Accepted`).

### The tolerance

In position control each joint may have its own **distance** `tolerance`, called `w` here, in the same unit as `p0` and `pf`.
Since acceleration may jump without a jerk limit, only the position and speed matter there. The distance gives the joint room to finish on either side of `pf`, in addition to rounding and the share of the speed limit in
[chapter 3](#promise-the-least-time-on-the-target). It gives no extra room for a miss of speed or acceleration.
The calls for axes from rest to rest (`plan_axes`, `check_axes` and `shortest_times`) use 0.

Between two rests without a jerk limit, a joint already within the distance stays where it is if it has a speed or
acceleration limit. It can wait there while other joints move. [With no limits](#promise-a-missing-limit-is-no-limit)
the rule for `Unbounded` applies.

**Every move can use up the tolerance**, even one that saves very little time. With `w = 0.01 mm` a move of 1 m
can stop 0.01 mm short. At 1 m/s that saves about 0.01 ms. Near a jump of the least time the same distance can save
a whole detour. The joint goes on from the place it reached. A series of relative moves measured from that place can
add up the misses. To stay within the same distance of a fixed target, keep asking for that target.

### What is too small to count

Where the start or the target is in motion, a way of less than `10⁻⁶⁰` counts as 0, and so does a speed or an acceleration of less than
`10⁻⁶⁰` beside larger numbers. In a group a joint whose way, speeds and accelerations are all below `10⁻⁶⁰` beside larger ones may stand
still. A tolerance below `10⁻⁶⁰` in the units of the planner can count as 0 too. The end may miss what was left out. A motion that has only such small numbers is planned like any other.

- **Contract:** `motion plan: planned` (`Dropped`, `Reads`).

### The errors

A call returns either an answer, for which every promise of this page holds, or one of these errors:

| Error | In C | Meaning |
|---|---|---|
| `InvalidInput` | 1 | a number is outside of what is accepted |
| `TrajectoryDuration` | 2 | no motion was found within the applicable 7000 s cap |
| `Line` | 3 | several joints cannot stay on one line (chapter 5) |
| `SpeedLimit` | 4 | a joint would pass its speed limit while others still move (chapter 5) |
| `NoMotion` | 6 | a limit is zero, and no motion keeps to it |
| `Unbounded` | 7 | neither acceleration nor jerk is limited, and no speed limit sets a shortest time |
| `LimitRange` | 8 | a limit is missing or zero, and no motion was found that needs only numbers in the accepted range |
| `FloatSettings` | 9 | the thread has changed floating-point settings (next promise) |

In C, 0 is success, and 5 is not an error (chapter 6).

### Promise: changed floating-point settings are refused

The promises hold for the usual settings of a processor: rounding to nearest, and very small numbers kept and not replaced by 0. A
program can change them for a thread, for example by loading code that was built with `-ffast-math`. So every function of the C
interface, and with it every call from C++, Python and Rust, looks at the settings of its thread first. If they are others it
answers `FloatSettings`, before any other error and whatever the arguments are.

Nothing is written then, but for "no joint" where an error names a joint. An `update` that is refused counts no cycle. **A stop is
refused too**, so the caller has to look at the answer. The library never changes the settings: restore them and call again. The
motion or the controller is as good as before.

One function of C++ does not look: `JointsOutput::states` only copies states that are computed already.

A trap for floating-point exceptions that a program has switched on is not noticed: it ends the program where the exception
occurs. A program that uses the proved crates without the C interface is not checked.

- **Proved** is that there is no false alarm: under the usual settings, the only ones that the logic of the proofs knows, the
  check passes (its clause in [`statements/ffi.txt`](../statements/ffi.txt) is `result ≡ true`), and the contracts of the C
  functions leave no room for this error.
- **Tested, not proved:** that every function notices each of the 15 other combinations of rounding and flushing, and that the
  only write is the no-joint marker where applicable ([test](../tests/interfaces/float_settings.c)).

### Promise: every call answers

No input, and no content of the memory that is handed in, makes a call panic, run forever or read outside of its arguments. In C,
that memory has to be initialized, and the pointers and lengths have to be valid. A null pointer is refused, but a null list with
a length other than 0 is undefined. The one exception is the machine: a call that needs memory and gets none ends the process. The
first call of each thread always needs some, since it maps a stack of 8 MiB.

Any thread may call the library, but a signal handler may not: one that interrupts another call can crash.

- **Contract:** every public function of these crates of the library (motion, outside, controller, joint modes and their loop,
  outside joints, queries, ffi) is recorded with the mark "total": for every argument that meets its preconditions it returns,
  without a panic. No function of C has a precondition, and none that this page tells a program to call. The few that have one
  ("requires" in the record) are public in Rust for other parts of the library only.

### Promise: an error changes nothing

A call that returns an error leaves its output and the motion held by a controller as they were, with two exceptions in C.
Calls with a joint output write which joint to blame or the no-joint marker. `motion_moves_sample` writes the states before the
first joint with an error. So a caller
whose new target is refused in the control loop can pass the old input again, and the old motion goes on. The memory of a
controller for several joints also has room for the cycle that is being computed (chapter 6); that part may change, and means
nothing between two calls.

- **Contract:** `joint_loop update: left`, `joint_loop protective_stop: left`, `joint_loop set_cycle: left` (`Left`), and in C
  `ffi motion_plan`, `ffi motion_plan_joints`, `ffi motion_controller_update`, `ffi motion_joints_controller_update`.

### Promise: valid input is not refused

From a current state within the limits, `InvalidInput` is returned only for input outside of what this chapter accepts, and always
for such input. So a move is never invalid because it is short, or because no simple motion fits it. From a state
outside the limits the [return](#what-is-refused) can also fail. The start can be too far out or its return can end at a number
too large for binary64.

- **Contract:** `motion plan: planned`, `motion check: agrees`; `outside plan` (`Planned`, `Landed`).

### Promise: too long means that nothing was found

The planner searches up to and including 7000 s. From outside the limits, an untimed joint on its own has this much time
for each part, the return and the main motion. The same holds for a stop. A group that waits for a return or a joint
with a timing has 7000 s for both parts together. `TrajectoryDuration` means that the planner found no answer within
the applicable cap. The request meets the input rules except for a possible start outside the limits (rules 17 to 19).

The least time to the exact target can exceed 7000 s even when a short motion ends
within the allowed error. For example, from `(0, 2000, 0)` to `(2500.625 − 2⁻³⁶, 2001, 0)` under limits `(3000, 1, 4)`, the
joint travels 2500.625 m in 1.25 s. It misses by `2⁻³⁶ m`, less than the allowed `2⁻⁴³·3000·1.25 m`.

For some requests the error says more.

- For a stop or [a change of the speed](#promise-a-change-of-the-speed) from within the limits, every such motion
  takes more than 7000 s. For a stop with a return, [chapter 7](#promise-why-a-stop-is-refused) gives the test for each part separately.
- For a joint from rest to rest in position control with a jerk limit and `w = 0`, between two different places of at most `2⁹⁹⁶ m`, with every limit given
  and the same in both directions, it says that every motion takes at least `7000·(1 − 2⁻⁴³)` s, which is 0.8 ns less.

For other requests it can also be the answer although a motion exists: the planner looks for one in floating point, checks what it finds, and
gives nothing that does not pass. How rarely that happens is tested, with a fixed limit for each kind of request.
Another such kind of request arises when the joint starts or ends at a speed that is not 0 but below `2⁻⁴³` of its speed limit, as `10⁻⁹ m/s` under `10⁹ m/s`.

For example, in velocity control from speed 0 and acceleration 2, with acceleration in [−0.5, 1] and jerk 1, the return
takes 1 s and ends at speed 1.5 and acceleration 1. Reaching speed 7001 with zero acceleration then takes exactly 7000 s.
The untimed joint gets both parts. With whole seconds required the combined time of 7001 s gives `TrajectoryDuration`,
while speed 7000 is reached in 7000 s including the return.

With a minimum duration or whole cycles (chapter 5) the error says that nothing was
found among the durations that they allow. A move that takes 4 s alone gets it with a minimum of 6999 s and cycles of 999 s: 7 cycles are
6993 s, and 8 are 7992 s.

With or without a jerk limit, a speed or acceleration limit near `10⁻⁶` beside a rate near `10⁹` may lead to refusal
within the last `10⁻⁶ s`. The contract leaves room for rounding by bounding the duration of a main motion by 7001 s.

- **Contract:** `motion plan: planned` (`Unfound`, `Formed`), `motion plan: late`, `outside plan: late` (`Refused-late`, from rest to rest), `motion plan: safe`
  (`Timely`: the 7001 s).
- **Tested, not proved:** how rarely a motion that exists is not found ([test](../tests/checks/check_fast.py)).

### Promise: the reason is the first rule broken

`check(input)` gives the first rule of this list that is broken, and the number concerned. `check_axes` does it for `plan_axes`,
for the first joint that breaks a rule. If it gives none, `plan` does not answer `InvalidInput`. If it gives one of the rules 17
to 19, the current state is outside the limits. `plan` then looks for a motion with a way back, and can still refuse: the target
may break rule 20 as well, which `check` does not say, and chapter 4 has the other reasons. Every other rule makes `plan` refuse
the input as invalid. For `plan_axes`, whose joints are at rest, a reason is given exactly when the plan is `InvalidInput`.

| | Rule | Holds when |
|---|---|---|
| 1 | control | it is by position or by velocity (C only) |
| 2 | line | it is 0 or 1 (`plan_axes`, C only) |
| 3 | joints | there is at least one (`plan_axes`) |
| 4–6 | speed, acceleration, jerk limit | each is accepted, if it is read |
| 7–9 | current position, velocity, acceleration | each is finite, if it is read |
| 10–12 | target position, velocity, acceleration | each is finite, if it is read |
| 13 | distance | `pf − p0` in binary64 is within a share of `2⁻⁵¹` of the exact difference (`plan_axes`) |
| 14 | target not held | without a jerk limit: `af = 0` |
| 15 | target velocity | position control: `\|vf\| ≤ v_max` |
| 16 | target acceleration | with a jerk limit: `\|af\| ≤ a_max` |
| 21 | tolerance | the distance is from 0 to `1e9` inclusive |
| 17 | current velocity | position control: `\|v0\|` within `v_max` and the small excess |
| 18 | current acceleration | with a jerk limit: `\|a0\|` within `a_max` and the small excess |
| 19 | no stop | position control with a jerk limit: the current settled speed is within the limit that counts |
| 20 | target cannot be reached | the same for the settled speed of the target |

Rule 21 applies only by position. It comes before recovery from a start outside the limits.
With a zero limit rules 15 to 20 are not asked, since a state past a limit is then `NoMotion`. An infinite limit is never passed.

The number concerned is the field that the rule names: `v0` for rule 19, `vf` for rule 20, the rounded distance for rule 13, and 0
for rules 1 to 3. The text that comes with a reason in C and Python is not covered by a proof.

- **Contract:** `motion check: checked, agrees`, `motion check_axes: checked, agrees`; `outside outside` (`Out`: the rules 17 to
  19).

### Promise: a missing limit is no limit

`v_max`, `a_max` and `j_max` may each be `∞`. Such a limit asks nothing, and the answer is the fastest motion under the limits
that are there. Finite limits from `10⁹` on are refused, so that a slip in an exponent is found.

- With **neither** `a_max` **nor** `j_max` the speed may change as fast as one likes. In position control with a finite `v_max`
  the answer is the motion of the next promise. Without a speed limit, or in velocity control, motions can be made shorter and
  shorter without end: the answer is `Unbounded`, unless the joint is at its target already.
- The library computes with numbers below `10⁹`. If a motion at least as fast **might** need a speed or an acceleration of `10⁹`
  or more where there is no limit, the answer is `LimitRange`, and so it is for a state of that size. The test errs on one side: some
  moves that need a little less are refused although they could be answered. For [a change of the speed](#promise-a-change-of-the-speed) only the
  shortest motion itself counts: the answer is `LimitRange` if `|a0|` is more than `10⁹` or its peak is `10⁹` or more.
- `LimitRange` for a request with a missing limit says, like `TrajectoryDuration`, that it keeps every rule and that no motion was found.
  If no answer is found within 7000 s for such a bounded request, it gets one of the two.

- **Contract:** `motion plan: planned` (`Stands`, `Opened`, `Unfound`).
- **Neither proved nor tested:** that `Unbounded` input has no fastest motion. There is an argument for it.

### Promise: with a speed limit alone, the speed jumps

In position control without an acceleration and a jerk limit, and with a finite `v_max`, a joint at rest within the tolerance of a target at rest stays there.
Otherwise the motion goes at the speed `V` straight
to the target and takes `|pf − p0| / V`. Its speed **jumps** at the start, from `v0` to that of the motion, and at the end to
`vf`. No motion within `V` with continuous position reaches `pf` itself sooner. `v0` counts only in one way: a small excess of it raises `V`.

The acceleration is 0 all the way.

- **Contract:** `motion plan: planned` (`Speeding`, `Leapt`), `motion plan: safe` (`Always`).

### Promise: a zero limit holds still

`v_max`, `a_max` and `j_max` may each be 0. Then something never changes, and at most one motion fits, apart from waiting.
In position control a joint held at rest is at its target if the target is at rest and `|pf − p0| ≤ w`.
A moving joint still has to meet the target at the time fixed by its cruise or constant acceleration.

| Limit that is 0 | What never changes | The answer |
|---|---|---|
| `v_max` | the position | 0 s if the joint is at its target with speed 0 and has no acceleration to change, otherwise `NoMotion` |
| `a_max` | the velocity | 0 s at the target, a cruise that lasts `(pf − p0)/v0`, or `NoMotion` |
| `j_max` | the acceleration | 0 s at the target, the one motion at that acceleration, or `NoMotion` |

`NoMotion` is decided exactly: no motion of any duration exists. A state past a limit is `NoMotion` too, when another limit is
zero, since a joint with a zero limit has no way back; zero itself has no room for a small excess. If the speed or acceleration
that stays constant is below `10⁻⁶` or from `10⁹` on, the answer is `LimitRange`.

The duration of the cruise, and of the motion at one acceleration, is rounded ([the table](#11-all-tolerances)). So a motion
of 0 s with `w = 0` can end beside its target, by less than `10⁻²⁹⁰` in the units of the target.

- **Contract:** `motion plan: planned` (`Opened`, `Held`), `motion plan: safe` (`Always`).

### Example

`v_max = 1`, `a_max = 1`, `j_max = 1`, and the joint is at `v0 = 0.8` with `a0 = 0.8`. Both are within their limits, but the
settled speed is `0.8 + 0.8²/2 = 1.12`. The joint will pass 1 m/s whatever it does. In position control `check` gives rule 19, *no
stop*, with the number 0.8, and `plan` answers with a motion that begins with a way back. In velocity control the same state is
within the limits, since no speed limit holds there.

## 3. One joint

`plan` is the call for a group of one with no duration setting. Its promises apply from a start within the limits or, for a
start outside them, from the end of the way back (chapter 4).

`plan(input)` returns a **trajectory**: the current state and up to seven **phases**. In a phase the jerk is constant: `j_max`,
`−j_max` or 0. (Without a jerk limit there are up to three phases, and the acceleration is constant in each.) The phases say
exactly, at every real instant, where the joint is and how fast; that is the motion that the promises below are about. Reading a
trajectory at a time is chapter 8.

`T` is the duration of the returned motion.

### Promise: within the limits

At every instant from the start to the end:

| What | Bound |
|---|---|
| acceleration | `\|a\| ≤ a_max·(1 + 2·10⁻¹²)` |
| speed, in position control | `\|v\| ≤ v_max·(1 + 2·10⁻¹²)` |
| change of the acceleration over `s` seconds, with a jerk limit | at most `j_max·(1 + 10⁻¹²)·s` |

The bound on the acceleration holds after the end as well, and the bound on the speed too if `af = 0`. From a state within the
limits as given, `|a|` and `|v|` pass them by at most a share of `10⁻¹²`. The jerk limit is exact, but for *a start next to a
jump* below, where it is passed by a share of at most `2⁻⁴²`.

Nothing limits the position: the library knows no position limits, and a motion may leave the stretch between start and target.

**At which times this is proved.** At every rational time, so at every binary64 number and after every whole number of cycles. For
the calls of the library "at every instant" means in the proofs:

| Call | acceleration | speed in position control | change of the acceleration, with a jerk limit |
|---|---|---|---|
| `plan`, `replan`, `stop`, `plan_axes`, and a joint of `plan_joints` with a motion of its own | every rational time from the start on, and every sample | the same times until the end, and after it if `af = 0` | between any two rational times from the start on and before the end |
| the same calls on a way back (chapter 4) | the bounds of chapter 4, not the limits, at every rational time before its end | the bounds of chapter 4, not the limit, at the same times | no clause for the change; the jerk that `jerk` gives is `±j_max`, for a joint that follows on a line its share of that of the line, or 0 |
| a joint of `plan_joints` in a group (chapter 5) | every rational time after the start, and every sample after it | the same times until the end, and after it if `af = 0` | between any two rational times after the start and before the end |
| the controllers (chapter 6) and `protective_stop` (chapter 7) | every commanded state, and the motion that is followed as above | the same, until the motion ends, and after it if `af = 0` | the motion that is followed, as above |

A sample is the exact state at a rational time, rounded toward zero, so it is within the bounds that hold at that time. That a
speed limit also holds after the end of a joint with `af ≠ 0`, while others still move, is a promise of its own in chapter 5.

For the times between the rational ones the bounds are argued, not proved. Within a phase the acceleration is a straight line and the
speed a parabola, also for a joint in a group. So a bound that is passed at some time in a range of the table is passed at rational
times right after it as well, which are still in that range, and there it holds. The start and the end that the table leaves out are
left out here too. That a clause says so for every real time is
[issue #207](https://github.com/allwinlucious/verified-trajectories/issues/207).

- **Contract:** `motion plan: safe` (`Always`, `Hair`; the jerk limit in `Jerk-kept`, and in `Within-sides` for limits per
  direction).

### Promise: the least time, on the target

Every returned motion ends within the errors of the rows *one joint* of [the table](#11-all-tolerances).

**By position the end may miss by at most `w + k·T + r`**, including the caller’s distance `w` and the rounding of the positions. With a jerk
limit `k` is `2⁻⁴³` of the speed limit, the speed may be off by `k` too, and the acceleration by nothing. Without one `k` is `2⁻⁴⁸` of it, and the speed
is off by rounding alone. `r` is `2⁻⁴⁹·(|p0| + |pf|)`, and 0 between two states at rest.
After 3 s at a speed limit of 1 m/s `k·T` is 0.34 pm with a jerk limit and 11 fm without one, and with `|p0| + |pf| = 1 m` `r` is 1.8 fm.

This share does not shrink for a slow motion. Under `v_max = 1000 m/s` a motion of 100 s may end 11 nm beside its target with a jerk limit and 0.36 nm without one, however slow it is. So give the
speed limit that the joint has, and no large number in place of one: write `∞` for no limit.

The duration is compared with **every** motion within the limits that count and that ends close enough to the target: within half of what the end may miss.
The reason for the half: what an answer may miss and what counts against it have to be apart, since both are computed with rounding.

- **By position with a jerk limit**, with `x` as its miss of the position, `y` as that of the speed and `s` as its time, that is
  `|x| + |y|·s ≤ (w + k·s + r)/2` and `|y| ≤ k/2`.
- **By position without a jerk limit** it is `|x| ≤ (w + k·s + r)/2`, and the speed at the end is the target's, exactly.
  The limit of `10⁹` on `w` leaves room for `r` on top. The planner rounds their sum down for the end of the motion and allows for that rounding
  in the comparison so that half the full sum counts.
- **By velocity with a jerk limit, to a speed that is not held (`af ≠ 0`)** it is the same with accelerations in place of the speeds, and speeds in place of the positions.

Without a jerk limit the returned motion takes at most `2⁻³⁹` of the time of such a motion longer, 1.8 ps in a second, and `k/(2·a_max)`, the time in which the speed changes by half of `k`:
2 fs at 1 m/s and 1 m/s². The rounding of the phases comes on top ([the table](#11-all-tolerances)).

- **With only rounding allowed** the aim is to save a detour. If the motion to the target itself takes no more than that part longer, it is the answer, and only rounding is missed. The reason: a
  joint that has used the tolerance up has none left when it is asked again near its end, and would turn. The planner does so, and the contract allows both.
- **Asked again on its way, a joint goes on.** The state is rounded then, and the rest of the motion ends a hair beside the target. `r` has room for that, so the joint does
  not turn back for it. Only in the last instant it can still have to: where the speed is a rounding step off the target's and less time is left than it takes to make that up.

The motions that end exactly on the target are among those compared, and with a jerk limit and `w = 0` only these count from rest to rest. With a jerk limit the returned one takes at most `2⁻³⁸`
of that time and `2⁻⁴⁰ s` longer: for a motion of 1 s that is 4.5 ps. A motion that ends further off, but within what the end may miss, may be the answer, and need not
be. So the answer can be shorter than the least time to exactly the target, but only as far as the errors at the end allow. A shorter
motion whose end speed the target could not keep within its limits need not be the answer either. For [a change of the speed](#promise-a-change-of-the-speed) more is promised, next
to other motions.

Without a jerk limit in velocity control, with a speed limit alone and with a zero limit there is one motion to give, and its duration is
right up to rounding.

A joint that is in its target state already gets a motion of 0 s. By position with a jerk limit so does one in motion that has the acceleration of the target and is within `w + r` of
its position and within `k` of its speed, both less at most two billionths of them for the rounding of the comparison, alone and in a group. That it is
0 s is tested. Within half of `w + r` and of `k` it is proved that the motion takes at most `2⁻⁴⁰ s`.

- **Contract:** `motion plan: planned` (`Smooth` with a jerk limit in position control, `Plainly` without one, with the distance in `Plain-distance` and the rounding in `May-miss`, and for velocity under a
  jerk limit with `af ≠ 0`; `Ramped`, `Opened`), which say how the request and the answer of the planner belong together; `fast one::plan`
  (`Lands`, `Unbeaten`), `fast parabola_plan::plan` (`Bow-Answered`: `Bow-Lands`, `Bow-Least`, `Bow-Words`), `motion checked::missed` (`Missed`).
- **Tested, not proved:** `r` and `k` for an answer of less than 7 ms from or to a state in motion. The contract lets it be planned in units of at most
  `2⁻²⁰ s`, where the positions may count from the start on and a speed limit may count as missing if it is `10⁹` or more. The library does so only
  where it finds no answer in seconds. No longer answer can come from such units, and that is proved.
- **A lower speed limit.** Where the limits differ by direction, the planner may take a lower number for that of one direction, at least 48 times that of the
  other one. The errors that count are measured by the smaller limit, so the same motions count, and that is proved too. Some requests whose limits are very far apart have an answer only so.
- **Lean:** the least time itself, as in chapter 1.

### Promise: a change of the speed

By velocity, with a jerk limit and an acceleration limit that are not 0, from a start within the limits and to a speed that is held (`af = 0`),
the least motion has a formula: a ramp of the acceleration to a peak, a hold and a ramp to 0. The library takes the three lengths from it, in
exact numbers, and rounds each of them down. So of such a change more is **proved** than of other motions:

- **There is always an answer**, unless every such motion takes more than 7000 s, or `a_max = ∞` and `|a0|` is more than `10⁹`
  or the peak of the least one is `10⁹` or more.
- **No motion is shorter**, to the last bit, among all that keep the limits and end exactly on the target. If the start is past `a_max` by a small
  excess that is accepted (chapter 2), the limit goes up to it for this. If `a_max = ∞`, it is the shortest under any limit of the acceleration.
- **There is one answer** for each request.

So here the comparison is with the motions that end exactly on the target, and not with those of the promise before. One that ends a hair
beside it, within the allowed errors, can be shorter by up to `10⁻⁷` of the time, 0.1 µs in a second. That is so where taking the
acceleration away leads next to the target by itself: then the last bit of the speed costs time. If one limit of the acceleration is `k` times
the other, it can be another `2·10⁻¹⁵·k` of the time, so up to a thousandth at `k = 5·10¹¹`.

The end misses the target by the rows *by velocity, jerk limit* of [the table](#11-all-tolerances). The same holds under limits per direction,
however far apart they are. It is what chapter 7 says of a stop, which is the change to the speed 0.

- **Tested, not proved:** by how much a motion that ends beside the target can be shorter.
- **Contract:** `outside plan: least` and `motion plan: least` (`Least`: `Soonest`, `Soonest-free`, `Rests`, `Rests-own`), `motion plan: planned`
  (`Formed`).
- **Theorem:** `one-change` in [OneStop.antt](../rattle/outside/lemmas/OneStop.antt).

### Promise: a short move is made

Take a joint in position control at rest at both ends, with `w = 0` and distance `D > 0`. Measure its displacement over the
phases, before the step onto the target. With a jerk limit only exact arrivals count for the least time.

- For one joint with three positive finite limits, the same in both directions, the rest formula moves towards the target and
  misses by at most `2⁻⁴⁶·D`. This holds for `plan` between positions of magnitude at most `2⁹⁹⁶ m` whenever an exact motion
  takes less than `7000·(1 − 2⁻⁴³) s`. Even a subnormal distance counts. A rounded sample can still equal the start.
  For example, from 0 to `2⁻²⁰ m` with limits `(2²⁹, 1, 1)` the move takes `2⁻⁵ s`. Halfway the joint has gone `2⁻²¹ m`,
  although the ordinary allowance of `2⁻¹⁹ m` would let it stand still.
- Without a jerk limit the direct rest formula gives the same direction and a miss of at most `2⁻³⁸·D` including the rounding
  of the ramps. The search can take over, for example when the peak speed is small beside the speed limit.
- For each joint of the rest call `plan_axes` (chapter 5) the miss is at most `2⁻⁴⁷·D` for `D ≥ 2⁻⁹⁸⁵ m`, even beside a slower joint. Below that, the
  bound in [the table](#11-all-tolerances) still holds. Its `2⁻¹⁰³⁴ m` for underflow can cover the whole distance.
- For a searched motion, including limits per direction and joints of `plan_joints`, use the whole position allowance in
  the table, including rounding and underflow. If it is at most `e·D` with `e < 1`, the motion goes towards the target and
  misses by at most `e·D`. There is no promise of the small shares of the direct formulas here.

With `w > 0` a joint at rest can stay where it is for a target at rest within `w`. For example, from 0 to 0.5 mm with `w = 1 mm` it takes 0 s. Where the bounds contain no share of a limit, every error at the end is bounded by the motion's own size as well: these are the rows *next to its
own size* of [the table](#11-all-tolerances).

Beside a slower joint in `plan_joints`, the allowance can cover the whole move. At a speed limit of 1 m/s this can happen
below 0.11 pm for each second with a jerk limit, or 4 fm without one. Such a move may be left out.
If any joint in a group has a positive position tolerance and a joint has less than `1e-50` to travel, the planner may find no answer.

- **Contract:** `fast one::formula: progress` (`Travels`), `motion plan: late`, `outside plan: late` and `ffi motion_plan` (`Made`),
  `fast parabola_plan::resting: told` (`Bow-Progress`), `motion plan_axes: planned` (`Advances`).
  For the search, `motion plan: planned` and `group_motion together` use `Arrives-at` and `Drives` (`Closer`), or
  `Bow-Drives` and `Bow-Words` (`Bow-End`).

### Promise: the target is held

At the end the joint takes the target velocity and acceleration. At `τ` seconds after the end

    a = af,    v = vf + af·τ,    p = pe + vf·τ + af·τ²/2.

In position control with `w = 0`, `pe = pf`. The joint steps from the end of the phases onto the target.
With a positive distance, or in velocity control, `pe` is the position reached. A joint whose target is at rest
stands there. Before the end neither position nor velocity jumps, and with a jerk limit neither does acceleration.
The exception is the speed with a speed limit alone (chapter 2).

A joint whose target is in motion goes on, and with `af ≠ 0` sooner or later passes its speed limit. Give it a new target in time.

- **Contract:** For one joint, `motion plan: planned` implies `Continues` by `plan-continues`. With a positive tolerance
  this selects the reached position in `Moved-on`, the position equation of `motion plan: safe` (`Holds-exact`).
  `Holds-target` gives the sampled target components. In a group, `Keeps-own` includes `Continues`.
  For shared motions, `Keeps-shared` gives `Aimed-shared`, which selects the last phase endpoint in
  `shared_motion`'s `arrived`. The definition of `going` advances that state at the target acceleration.
  Continuity within the motion follows from the phases.

### Jumps of the least time

Chapter 1 has a joint for which 0 s is possible, and then nothing below 4 s. Now move the target a hair behind the joint. The
motion of 0 s is gone, and the least time is 4 s. The least time has **jumped**.

A rounding error in the target, or in the current state, can be enough to land on the wrong side of a jump, where the fastest
motion is a long **detour**. The next two promises are about that.

### Promise: a target next to a jump

A short motion that ends close enough to count (*the least time, on the target*) counts like one that ends on the
target. So **it is never passed over for a detour**: the answer takes at most as much longer as is said there.

Take a joint without a jerk limit that goes from 1 to 2 m/s, with `v_max = 3` and `a_max = 1`, over a way that is `10⁻¹⁵ m` short of
1.5 m. It gets a motion of 1 s. One that ends exactly on the target has to turn back first, and takes about 5 s.

The errors of a motion grow with its time, but for the rounding `r` of the positions, so a motion of almost no time has
almost none. Between two equal states in motion, a target that is further behind the start than that therefore keeps the long way, as in the
example above.

- **Contract:** `fast one::plan` (`Unbeaten`, `Within`), `fast parabola_plan::plan` (`Bow-Least`, `Counted-by`).

### Promise: a start next to a jump

On the way to a target in motion the limits may be raised by a hair to avoid a detour:

- `v_max` (in position control), `a_max` and `j_max` are each replaced by the 1024th binary64 number after it, or the last one below
  `10⁹`. That is a share of at most `2⁻⁴² ≈ 2.3·10⁻¹³`. A missing limit stays missing.
- This is done only if the start is within the raised limits, its settled speed included. And either the motion under them is shorter than
  the answer under the limits as given by a factor of at least `1 + 2⁻¹⁰`, or no motion was found under the limits as given.
- A joint starts in motion if `v0` is not 0 or, with a jerk limit, `a0` is not 0. Without a jerk limit `a0` does not count, because
  it is not read. The same holds for the target.
- It is never done from rest or to rest, with a zero limit, where limits differ by direction (chapter 9), or in position control with a
  finite `v_max` above `999999999`.

The answer then has the least time under the raised limits, in the sense above, so it can be faster than any motion under those given.
The bounds of *within the limits* include this. The target is reached as always.

For joints that arrive together (chapter 5) the rule is about their common duration. It applies if some joint of the group starts in
motion and some joint, the same or another, has a target in motion. Then the limits of **every** joint of the group are raised, **also of
one that itself starts or ends at rest**. These keep theirs: a joint whose start is outside the raised limits, one with a finite `v_max`
above `999999999`, one whose limits differ by direction, and one with a zero limit.

- **Contract:** `motion plan: planned` (`Smooth-by`), `motion plan: safe` (`Jerk-kept`); `fast one::plan_raised` (`Planned-after`),
  `fast mixed::plan_many` (`Answered-on`, `Raised-joint`).
- **Tested, not proved:** that the raise is made where it saves a detour, that limits are raised without an answer under those given only in
  rare cases, and that the states of such a motion are accepted again as a start. The planner tells the second in the word `tries`; the
  library does not. So that a raise saves that share, where the limits as given have an answer, is proved of the planner and not of the library.

### Example

From rest at 0 m to rest at 1 m, with `v_max = 1`, `a_max = 1`, `j_max = 1`. The joint speeds up during the first half and brakes
during the second, and the jerk is 1 or −1 all the way. The least time is `4·(1/2)^(1/3) ≈ 3.175 s`, and the returned duration is
at most `1.3·10⁻¹¹ s` longer. The top speed is 0.63 m/s and the largest acceleration 0.79 m/s², so neither limit is reached. The
phases end within `5·10⁻¹³ m` of 1 m, and from then on the samples are exactly 1 m, 0 m/s and 0 m/s².

## 4. Starting outside the limits

A joint can be outside its limits: it was measured there, or a limit was lowered while it moved. This chapter is about more than
the small excess of chapter 2, so about the states for which `check` gives one of the rules 17 to 19. No limit is 0 here.

From such a state the motion has two parts. The **way back** ends in a state within the limits. The **main part** is the fastest
motion from there to the target. The motion is one trajectory: `sample`, `duration` and `jerk` read both parts, a controller
follows them as one, and `recovery` gives the time `T_r` at which the main part begins.

### Promise: a start outside gets back first

A motion that `plan` returns has these two parts exactly if the current state is outside the limits. For every other state it is
one of chapter 3. What `plan` refuses from outside is listed below.

The same holds for everything built on it: `replan`, `stop`, `plan_joints` and the controllers. So a limit can be lowered below
the present speed while a joint moves.

The way back leads into the limits as they were given. It is, by the kind of control:

| Control | Jerk limit | The way back |
|---|---|---|
| by position | yes | the jerk is `±j_max` for a time `d₁`, then the acceleration is held for a time `d₂` |
| by position | no | the acceleration is `±a_max` until the speed is at `v_max` |
| by velocity | yes | the jerk is `±j_max` until the acceleration reaches the limit it passed |

Without a speed limit no speed is outside, so only the acceleration gets back.

- **Contract:** `outside plan` (`Planned`, `Recovered`, `Way`), `outside outside`.

### Promise: the way back is the shortest of its kind

`T_r` is, up to rounding ([the table](#11-all-tolerances)), the least time in which the joint can be in a state within the limits.
With which ways back it is compared depends on the control:

- **In velocity control, and for a stop:** with every way that keeps the jerk limit. Without a jerk limit no way back is needed.
- **In position control with a jerk limit:** use the capped acceleration limits below in both directions. Compare with every way
  that removes any excess acceleration at full jerk and keeps the capped limits from then on. Allow only the speed overshoot
  already present at `v0` or unavoidable while removing `a0` at full jerk. From `v0 = 2`, `a0 = 0`, `v_max = 1` no way counts
  that speeds up first.
- **In position control without a jerk limit:** with every way that keeps the acceleration limit.

So a way that stays above the acceleration limit for longer can be shorter. Example: `v0 = −10`, `a0 = 2`, all limits 1. The way
back takes 8.5 s: the acceleration falls to 1 in the first second and stays there. Keeping the acceleration 2 for 3.75 s first
would take 4.75 s. The library does not take such a way, as it is past the acceleration limit for longer than it has to be.

With equal limits in position control with a jerk limit, the way back has a smaller acceleration limit in two cases. [Chapter 9](#a-start-outside-limits-per-direction) gives the cap for limits per direction.

- **The speed limit is low for the acceleration limit:** `a_max² > 4·j_max·v_max`. The way back then has the acceleration limit
  `2·√(j_max·v_max)`, rounded down, which no motion within the limits ever exceeds.
- **There is no acceleration limit.** The largest number below `10⁹` stands for it, and nearly always the first case applies to
  that number. From 100 m/s to 1 m/s at `j_max = 10` the way back takes 15.97 s, where 6.3 s are possible with larger
  accelerations.

Without a jerk and an acceleration limit no way back is the shortest. The largest number below `10⁹` stands for the limit there too, so the joint
needs about `10⁻⁹ s` for each m/s.

**The sum of the two parts need not be the least one.** A slower way back can end in a state from which the target is reached
sooner.

- **Contract:** `outside both`, `outside one`, `outside shed: soonest`, `outside usable` (`Fastest-back`, `Soonest`, `Usable`),
  `outside choose` (`Chosen`, `Cap`), `recovery recover: fastest`.
- **Lean** proves existence for every speed range (`Recovery.exists_recovery`, `Recovery.recovery_isLeast`).
  The formula for the least time (`Recovery.recoveryTime_isLeast`) requires `Wide`, which the capped limits satisfy.

### Promise: the way back gets no worse

Turn the signs so that the joint gets back by a falling acceleration (a falling speed without a jerk limit).
On reversing signs replace each interval `[l, h]` by `[−h, −l]`. At every instant before `T_r`:

- the acceleration changes no faster than `j_max` allows;
- with a jerk limit the acceleration goes from `a0` down, and passes `a_min` by at most `2⁻¹⁸·|a_min|`;
- in position control the speed is at least the smaller of `v0` and `v_min`, and at most the largest of `v0`, `v_max` and, while `a0 > 0` is taken
  away, `v0 + a0²/(2·j_max)`, which no motion can avoid. Each speed limit has room of `2⁻¹⁸` of its own magnitude here.

In position control with a jerk limit, apply the cap in both directions before turning the signs.
The acceleration allowance of `2⁻¹⁸` is a share of the capped magnitude.
The position is free.

- **Contract:** `outside plan: kept, safe` (`Rides`, `RidesAt`, `Capped`, `Eased`, `Passing`), `outside back: kept` (`Returning`),
  `outside choose` (`Chosen`, `Cap`). The [proof of `rides-capped`](../tests/attacks/outside/proofs/Lib.antt) derives
  the bound at `lower-a` or `upper-a` according to the direction.

### Promise: from there on, everything holds

From `T_r` on, `T_r` included, the limits hold as chapter 3 says, and the motion has all promises of chapter 3 for the state in
which its main part starts. For [a short move](#promise-a-short-move-is-made), measure the distance from that state
and the displacement over the main phases before the target is held. A search with limits per direction uses the
position allowance for the search, even if the original start and target are close together.

That state is the exact end of the way back, each number rounded to binary64 and then, if it is past a limit, moved to it.
In position control with a jerk limit the speed is then moved the least number of binary64 steps needed to put
`v + a·|a|/(2·j_max)` inside the speed interval too. So at
`T_r` the motion makes a small step, whose bound is in [the table](#11-all-tolerances). As a rule it is a few roundings.

After a recovery every valid target can be reached, and in every long enough time.

- **Contract:** `outside plan` (`Recovered`, `Landed`, `StepAt`, `Precise`), `outside plan: safe`.
- **Lean:** `Recovery.recovery_then_motion`, `Recovery.total_eventuallyAll`.

### Promise: when the joint is back

`recovery(motion)` is `T_r`, rounded **up** to binary64, and 0 for a motion without a way back. So a sample at that time is within
the limits. The duration of a motion with a way back is rounded up too, not toward zero as every other, so `recovery` never
exceeds it, and at the duration the motion has ended.

- **Contract:** `outside recovery` (`Recovers`), `outside recovery: part`, `outside duration` (`Lasts`).

### What is refused

| Error | When |
|---|---|
| `InvalidInput` | another rule of chapter 2 is broken as well (a target outside the limits is, as ever), the start is **too far outside**, or the way back ends at a number too large for binary64 |
| `TrajectoryDuration` | for one of the two parts no motion of at most 7000 s was found; in a group that waits for a way back, and with a timing, for both together |
| `NoMotion` | a limit that is read is 0 |
| `LimitRange` | a limit is `∞`, and the main part might need a number from `10⁹` on in its place |

*Too far outside* is a start for which one rounding step of `d₁` or `d₂` is large against the limits, so that the step at `T_r`
could not be kept small. In position control with equal limits and a jerk limit two factors tell it, each counted as 1 if it is less:

- the acceleration, `|a0|` divided by **the smaller of `a_max` and `2·√(j_max·v_max)`**, the limit that the way back has;
- the speed that has to come down, which is the settled speed, `|v0 + a0·|a0|/(2·j_max)|`, divided by `v_max`.

A start is refused for this only if their product is about `4·10⁸` (`2³²/10`) or more. So it can be refused although `|a0| ≤ a_max`: from
`v0 = 0` and `a0 = 2600`, with `v_max = 10⁻⁶`, `a_max = 10⁴` and `j_max = 10⁶`, the factors are 1300 and 3.4 million.

In velocity control, and for a stop, only `|a0|` divided by the magnitude of the limit passed counts, and in position control without a jerk limit only `|v0|/v_max`.
Either has to be about `2³²` or more.

Exactly, put `g(d) = d·2⁻⁵² + 2⁻¹⁰⁷⁴`, `s = j_max·g(d₁)`. In position control with jerk, let `A` and `B` be the smaller
and larger magnitudes of the acceleration limits of the way back, and `V` the smaller magnitude of the speed limits.
The start is too far outside if either inequality fails.

    s ≤ A·2⁻²⁰
    (B + 2s)·(2g(d₁) + g(d₂)) + s·d₂ ≤ V·2⁻²⁰

By velocity only the first test applies with `A` the magnitude of the limit passed. Without a jerk limit in position
control the test is `a_max·g(d₂) ≤ v_max·2⁻²⁰` with the acceleration used for the return.

The questions `extrema`, `first_time_at`, `first_time_at_speed` and `phases` refuse a motion with a way back as `InvalidInput`.

- **Contract:** `outside plan` (`Planned`, `Ways`, `Landed`, `Precise`).

### Promise: several joints get back, then arrive together

`plan_joints` does the same for each joint. Each has its own way back and its own `recovery`. The group arrives together at a time
`T` that leaves each joint time for its motion after recovery. `T` is a binary64
number, or a whole number of cycles rounded up to one. Each joint ends at most one rounding of its own duration before `T` and
never after it, and `duration` gives the same number for all joints of the group.

- The bounds of *no shorter common duration* in chapter 5 apply to `T` for these ways back. Whether slower ones would let
  the group arrive sooner is left open.
- `min_duration` and whole cycles count from the start of the whole motion, the way back included. A way back is never made
  longer.
- A group that waits for a way back gets no raised limits (*a start next to a jump*).

**A group on a line gets back along its line if all its joints have equal limits in both directions.** One joint leads: it is planned under the limits of the line (chapter 5). The
others have the same two times `d₁` and `d₂`, and the rate of the leading joint times their ratio, rounded down. So all begin
their main part at the same instant, each within its own limits. The way back of the joint that leads is the
shortest one on the line, in the sense above. The cap is computed under the limits of the line before scaling the ramp.

- The line can be outside its limits although no joint is outside its own, since the tightest speed limit and the tightest jerk
  limit can be those of different joints.
- A joint without a jerk limit takes the acceleration of the joint that leads, times its ratio. Until its `recovery` it can so
  pass its own `a_max`, even from a start within its limits. Pass such a joint with the acceleration that it has.

In the planner the errors of the ways back come before all others, also before that of a setting out of range. Python refuses a
`min_duration` or `cycle` that is not a finite time above 0 before it asks the planner. Any other one, such as a cycle of 2000
s, it passes on, and the order is that of the planner. The line is looked at first. If the joint that leads has no way back, the
error names that joint. The error is `Line` if the joints are not in one ratio, with one that is not in it with the joint that
leads, and if no joint of the line has an acceleration or a jerk limit, with the first that starts outside. After that the error
names the first joint that has no way back, which is `Line` for a joint that the way back on the line does not bring in.

In a group that waits for a way back, the planner gives a setting out of range no motion, and no error but that of the setting, of
a way back or of a joint alone. With settings in range the search for the common time never calls the group as a whole an
`InvalidInput`. Whether the joints on a line begin at one time is told by the joint that leads, not by one off the line. And if a
joint with a zero limit leaves one time, a missing limit is blamed only if nothing was found for that time.

- **Contract:** `outside_joints plan_joints_at: planned, bounded, kept` (`Recovered`, `Unready`, `Undrawn`);
  `fast mixed::plan_many` (`Together-on`: the waits); `outside_joints draw` (`Drawing`), `outside_joints follow` (`Followed`).
- **Tested, not proved:** that the joints of a line are on it at every instant of the way back, which follows from the rates and
  times.

### Example

All limits are 1, and the joint moves at 2 m/s with no acceleration. The way back takes 1.5 s: for 1 s the acceleration goes down
to −1 m/s², which leaves 1.5 m/s, and it stays there for 0.5 s, until the joint is at 1 m/s. The settled speed is then `1 − 1/2 =
0.5`, within the limit as well. `recovery` is 1.5 s, and from then on no limit is passed.

## 5. Several joints

`plan_joints(joints)` plans any number of joints in one call. The joints of a group arrive together and may differ in control and limits.
An off or independent joint belongs to no group and ignores the duration settings. A group of one has
no other joint to wait for. Without a duration setting it gets its own fastest motion with all the promises of chapter 3.
A minimum duration or a cycle applies even to a group of one.

Each joint has its own state, target, tolerance, limits and control, and one **mode**.

| Mode | In C | The joint |
|---|---|---|
| `Time` | 0 | arrives together with the other joints of its group |
| `IfNecessary` | 1 | takes its own fastest motion and waits at the target, if the target is at rest; otherwise as `Time` |
| `Line` | 2 | stays with the group on the straight line from start to target |
| `Independent` | 3 | takes its own fastest motion, whatever the others do |
| `Off` | 4 | is not planned |
| all if moving | 5 | is `Time` or `Independent`, as the whole list decides (*all together as soon as one arrives moving*) |

The answer has one motion for each joint, in the same order, all starting at the same instant.

The group consists of the joints with `Time` and `Line` and those with `IfNecessary` whose target is in motion. A joint that
**stands** is left out of it. It is at rest now and at the target, and in position control already there. It fits any duration
and any line.

`plan_axes` is a smaller call for the most common case: joints in position control with a jerk limit, all from rest to rest,
together or on a line. Each joint is planned alone, and the faster ones are stretched to the time of the slowest. `plan_joints` takes the
same joints, as a group like every other. The last digits can differ, and so can the joint that an error names.

This chapter is about joints that start within their limits. If one does not, chapter 4 says what comes first; the promises here
then hold for the main parts.

### Promise: arriving together

All joints of a group start in their own current state, keep to their own limits, and end at the same instant.

- A group normally shares one binary64 duration `T`. In `plan_axes`, a joint that has a way to go takes `T` up to a share
  of `2⁻⁴⁰`, by which phases may be made longer where rounding would pass a limit. So it is where `plan_joints` uses that planner for a
  rest-to-rest group with zero tolerance, no wait and no timing, all sharing a line or all taking their own ways.
- The limits hold as in chapter 3. In `plan_axes` the jerk limit is exact. In `plan_joints` the acceleration of
  each joint with a jerk limit changes within `s` seconds by at most `j_max·s`, on a line too, between two times after the start and
  before the end. Both ends are left out: there the states are the given one and the end state of chapter 3. If the limits of the group were raised
  (*a start next to a jump*, chapter 3), it is at most `j_max·(1 + 10⁻¹²)·s`.
- When the phases end, the errors are those of the rows *a group* of [the table](#11-all-tolerances), or of the row
  *plan_axes* for the rest-to-rest case above.
- After the end each joint holds its target as in chapter 3.

- **Contract:** `joint_modes plan_joints_at: planned, kept, bounded` (the jerk limit: `Jerks-shared` in `Keeps-shared`);
  `outside_joints plan_joints_at: exact` (the jerk limit without room, unless the group was raised);
  `group_motion group::together` (`Together`); `fast mixed::plan_many` (`Together-on`); `motion plan_axes: planned` (`Safe`, `Takes`).

### Promise: no shorter common duration

The duration `T` is compared with every common duration, a binary64 number, at which **each** joint has a motion within its limits that
ends close enough to count. `T` is at most `2⁻³⁸` of it and `2⁻⁴⁰ s` longer: 4.5 ps for a duration of 1 s. The durations at
which every joint can end exactly on its target are among them. On a line, "possible" means possible on that line, within the limits of the
line (next promise). How close is enough:

- **By position** half the allowance counts, as [for one joint](#promise-the-least-time-on-the-target). With a jerk limit use
  each joint’s own `w` and `V` and the group’s `T`. Without a jerk limit the bound is `(w + k·T + r)/2`. This lets the rest
  of a motion count when the joint is asked again from a rounded state near its target.
- **By velocity with a jerk limit** it is half of `k·T + r`, in accelerations and speeds.
- **Every other joint** has the errors of its row *a group* in [the table](#11-all-tolerances).
- Of a joint with a jerk limit whose limits differ by direction only small errors count (chapter 9).

In `plan_axes`, `T` is the time of the slowest joint alone, or on a line that of the longest way under the limits of the line.

The way that a joint has to go is `pf − p0` exactly, but for a joint with a jerk limit and no zero limit, and in `plan_axes`: there it
is `pf − p0` rounded once to binary64. By velocity the change is `vf − v0` exactly. On a line this is about the reference and the limits of the line. The least times of the exact
and of the rounded way can differ by many binary64 numbers, where the least time is sensitive to the way or jumps.

`T` can be later than the slowest joint needs alone, because that time may be blocked for another joint (chapter 1). `T` can also
be early, when every joint arrives within the errors above without an exact motion of that duration. How early has no small bound,
because the least time can jump (chapter 3). Take a joint of a group that goes from 1 to 2 m/s, with `v_max = 3`, `a_max = 1` and
`j_max = 4`, over a way that is `10⁻¹³ m` short of 1.875 m. It can get 1.25 s, where a motion that ends exactly on the target takes
about 5.27 s.

`TrajectoryDuration` means that no common duration up to 7000 s was found, among those that a minimum duration and whole cycles
allow. As for one joint, one that exists can be missed.

- **Lean:** `DirectionalSync.tSync_isLeast` (a least common duration exists, limits per direction), `ManyAxes.sync_exists_isLeast`
  (for every group of valid joints there is one), `SyncGeneral.tSync_eq_max_of_rest` (from rest to rest it is that of the slowest
  joint).
- **Contract:** `fast mixed::plan_many` (`Together-on`: `NoLater-on`); `group_motion group::together` (`Together`);
  `joint_modes plan_joints_at: planned`; `motion plan_axes: planned` (`Slowest`).
- **Tested, not proved:** how rarely a common duration that exists is not found.

### Promise: moving on one line

If several joints of the group have the mode `Line`, then until the end the displacement, the speed and the acceleration of each
are one fixed multiple of those of the others, exactly. So the joints stay on one straight line. That line can miss the one
through the targets by a hair: in `plan_axes` by the errors at the end in *arriving together*, otherwise by the tolerance for
who is on a line. The motion takes the least time of all motions on that line within the limits of the line, together with the
other joints of the group. This can take longer than arriving together without the line, never less.

The line has to exist. All joints on it have the same control, and their `v0`, `vf`, `af`, with a jerk limit `a0`, and in position
control the way `pf − p0`, are in one ratio to those of one of them, the **reference**. Because sampled states are rounded, each
of these numbers may be off by a hair ([the table](#11-all-tolerances)).

The ratio is told by the first of the numbers `v0`, `vf`, `af`, `a0` and the way, in this order, that is not 0 for all joints and
by which all are on the line, and the reference is the first joint with the largest of it, among those with a jerk limit if a joint
of the line has one. A `v0` that is all rounding, at most what `a0` makes of it in `2⁻²⁰ s`, tells none. A joint without
a jerk limit does not need its `a0` otherwise, but **pass such a joint with the acceleration that it has**: where neither speeds
nor targets nor ways tell its ratio, that acceleration does. Without it the answer can be `Line`, or the ratio can be off.

**The tolerance of the line** is the least distance the joints on it allow, after division by the magnitude of
each joint’s ratio to the reference. If any joint on the line has `w = 0`, the reference has 0 too.
For example, if the second joint goes twice as far as the first, distances of 1 and 0.4 mm allow the first joint 0.2 mm.

**The limits of the line** are the tightest ones: the limits of each joint are divided by its ratio to the reference, and the
least of each kind counts. That quotient is rounded down to binary64. This costs next to nothing, except next
to a jump of the least time (chapter 3). Take `v0 = 4` and 3 m/s, ways of 6 and 4.5 m to rest, and `a_max = 10` and 1 m/s²,
without jerk limits. Within the exact limit, 4/3 m/s² for the reference, both joints stop on their targets after 3 s. Within the
rounded one they pass them by a rounding error, and the way back takes `3·10⁻⁸ s` more.

If the joints are not on a line, or no motion on it keeps the limits of the line, the error is `Line`. If a limit is missing and a
motion on the line might need `10⁹` or more, it is `LimitRange`. The library never sends a joint off a line that was asked for.
In `plan_axes` the line always exists. The second case can happen although each joint alone has a motion.

- **Lean:** `DirectionalLine.line_motion_iff` (a line is one joint with the tightest limits, for limits per direction),
  `DirectionalLine.line_isLeast`, `DirectionalLine.tSync_le_line`.
- **Contract:** `group_motion line::arrange` (`Arranged`, `OnLine`); `motion plan_axes: planned` (`On-line`, `Shared`);
  `joint_modes plan_joints_at: planned, kept`.

### Promise: alone means alone

A joint that is `Independent`, or `IfNecessary` with a target at rest, gets a motion with all promises that `plan` makes for it
(chapter 3), however long the others take. That it has the same bits is tested, not proved. After its own end it holds its target.

- **Contract:** `joint_modes plan_joints_at: planned` (`Alone`, and `Lonely` for a group of one without a duration setting).

### Promise: off means not planned

A joint that is `Off` goes on at its current acceleration for ever: `v = v0 + a0·t` and `p = p0 + v0·t + a0·t²/2`, with `a0` also
where it has no jerk limit. Its target, tolerance and limits are not read, and none of its limits is promised. Only its current state has to be finite. It never changes another joint's motion.

- **Contract:** `joint_modes plan_joints_at: planned` (`Drifts`).

### Promise: all together as soon as one arrives moving

A joint with the mode "all if moving" is a `Time` joint if some joint of the list **arrives moving**, and an `Independent` one if
none does. To arrive moving is to have a target velocity or acceleration that is not zero, in a mode other than `Independent` and
`Off`. With `IfNecessary`, in contrast, only the joints that arrive moving wait for each other. The control loops of chapter 6
take this mode as well.

- **Contract:** `joint_modes settle` (`arriving`, `settled`).

### Promise: the speed limit until the last joint ends

A joint in position control with `af ≠ 0` keeps accelerating after its own end, while others may still move. If it would pass its
speed limit by more than a share of `10⁻¹²` before the last joint ends, the call is refused with `SpeedLimit`. In every answer
with equal limits, each planned joint in position control keeps `|v| ≤ v_max·(1 + 2·10⁻¹²)` until the last joint has ended.
With limits per direction the allowance for either limit is `2·10⁻¹¹` times the larger speed limit in magnitude.

- **Contract:** `joint_modes plan_joints_at: planned, bounded`.

### Promise: not before the minimum duration

With `min_duration` the group arrives at a time `min_duration ≤ T ≤ 7000 s`, exactly.
`T` is compared with every common duration from `min_duration` on, as in *no shorter common duration*. Because durations can be
blocked, `T` can be much later than `min_duration`.

A number that is not accepted is `InvalidInput`; one above 7000 s is `TrajectoryDuration`.

- **Contract:** `fast mixed::plan_many` (`On-pace`, `NoLater-on`); `group_motion group::together` (`Together`).
- **Lean:** `DirectionalSync.search_isLeast`.

### Promise: whole cycles

With `cycle` the group arrives after a whole number `k` of control cycles, with `min_duration ≤ k·cycle ≤ 7000 s`, compared exactly.
It is the smallest number that is possible, in the sense of *no shorter common duration*: a cycle is always longer than the `2.7·10⁻⁸ s`
that an answer may lose. The answer gives `k`. Zero cycles are possible when every joint is there already and
no minimum duration or wait requires time. A gap within `w` alone does not force a first cycle.

`T` is `k·cycle` rounded up to binary64. So count cycles, and do not compare `k·cycle`, computed in binary64, with `T`: for a
cycle of 1 ms that comes out one cycle too long for about half of all counts.

A hair can cost a whole cycle. From −2.567 to −2.045 m/s at 1 m/s² takes 523 cycles of 1 ms and not 522: the two binary64 numbers are
`2.2·10⁻¹⁶ m/s` further apart than what 522 cycles are enough for, and a joint by velocity without a jerk limit may miss only half of that.

- **Contract:** `fast mixed::plan_many` (`On-pace`, `Arrives-on`).
- **Lean:** `DirectionalSync.discrete_search`.

Both settings are about the group. Joints outside of it keep their own fastest motion, and without a group the settings are not
read. In C, 0 means no setting.

### Promise: the joint to blame

An error gives no joint a motion. It names one joint that caused it, by its place in the list from 0 on, or none if only the group
as a whole did:

| Error | The joint named | None is named when |
|---|---|---|
| `InvalidInput` | one that `plan` refuses, also as too far outside; one that is off with a state that is not finite; one whose kept speed or acceleration a group cannot take | the list is empty, the answers have another length, or a setting is out of range |
| `TrajectoryDuration` | one for which alone no motion of at most 7000 s was found | that is so only for the group, there is no whole number of cycles up to there, or the group cannot meet the one time of a joint with a zero limit |
| `Line` | one that is not on the line with the reference, or the reference if no motion keeps the limits of the line | never |
| `SpeedLimit` | one that would pass its speed limit | never |
| `NoMotion`, `Unbounded`, `LimitRange` | one for which `plan` answers so, or whose missing limit might be needed | `LimitRange` for a group with several joints on a line, if every joint alone has a motion; also if the missing limit is that of a joint beside the line |

The number of the joint has 32 bits in C. The program names the first such joint of the step that fails: the ways back come
first (chapter 4), then each joint alone, then the group, then the speed limit until the last joint ends. So a joint that is too
far outside is named before one with an invalid target, wherever the two stand in the list. Among the ways back, that of a line
comes before those of single joints: if the joint that leads it has none, that joint is named, also when an earlier joint off
the line has none either.

For joints that start within their limits, and for the main parts, that it is the first is proved for a joint that has no motion
alone, whatever the error, for one whose kept speed or acceleration a group cannot take, and for `SpeedLimit`. It is tested, not
proved, for `Line` and for a `LimitRange` that only the group has. In C and Python a mode or a value that cannot be read at all
comes before the errors of planning. In `motion_plan_joints` and in `update` of the Python controller it also comes before a
minimum duration that is negative or not finite. `plan_joints` in Python is the exception: it refuses a setting that is not a
finite time above 0 before it reads the joints. An update of the C controller outside a protective stop (a stop reads no entry
and no setting, chapter 7), passed the controller as it was set up, with all its places, refuses in this order: the call itself (changed floating-point settings, no controller or no place
for the flags, or sizes of the arrays that do not fit: no entry, more entries than the controller has places, or an `out_count`
other than their number), with no joint; a `cycle` of the settings that is neither 0 nor that of the controller, with no joint;
a mode or a control that does not exist; a minimum duration that is negative or not finite, with no joint; and then the errors of
planning. In both C calls, of the joints whose mode or control does not exist the first is named. That is proved.

- **Contract:** `joint_modes plan_joints_at: planned` (`Refusal`, `Fails-at`, `First-leaves`); `group_motion line::arrange`
  (`Arranged`); `ffi motion_plan_joints`, `ffi motion_joints_controller_update` (`Unasked`).

### Promise: missing limits in a group

A joint of a group may lack any of its limits. The promises above then hold under the limits that it really has. If a shorter
common duration might exist with a speed or an acceleration of `10⁹` or more where there is no limit, the answer is `LimitRange`.
It is not if the other joints alone need the time anyway, or if nothing shorter is allowed: `T` is 0 s, exactly `min_duration`, or
the first whole number of cycles from there. A joint that alone is `LimitRange` gives the whole call that error.

A joint in position control **with a speed limit alone** can wait for any time between two rests within the tolerance.
Otherwise it can take every time from `|pf − p0| / V` on. It goes at one speed, which
jumps at the start and at the end, as in chapter 2. Its speed is at most `V` all the way.

On a **line** the speed never jumps: if no joint of the line has an acceleration or a jerk limit, the answer is `LimitRange`, and
no joint is named. If one of them starts outside its limits it is `Line`, with the first that does (chapter 4).

A joint with neither an acceleration nor a jerk limit goes on as it is if it is in velocity control at its target speed. Every
other such joint, but for the case above, is `Unbounded`: in velocity control at another speed, and in position control without a
speed limit, also if it is in motion and in its target state. At rest at its target it stands, and is left out of the group,
whatever its limits.

- **Contract:** `group_motion line::arrange` (`Arranged`); `joint_modes plan_joints_at: planned, kept` (`Refusal`, `stands`, `boundless`).

### Promise: zero limits in a group

A joint with a zero limit keeps one acceleration, 0 unless only `j_max` is zero. These are the possibilities in a group.

| The joint | What the group does |
|---|---|
| stays at rest within `w` of its target at rest | it fits every duration |
| goes on as it is, at its target speed, in velocity control | it fits every duration |
| reaches its target at exactly one time `T₀` | all joints take `T`, the first binary64 number that is not before `T₀` |
| neither | `NoMotion`, with its name |

A joint that reaches its target at only one time cannot wait. So if another joint cannot take exactly `T`, or `min_duration` or `cycle` do not allow it,
the answer is `TrajectoryDuration` without a name, also when each joint has a motion alone; or `LimitRange`, if a joint with a
missing limit might take `T` with `10⁹` or more. Because `T` is rounded up from `T₀`, such a joint ends off its target by what it
does in `T − T₀`.

A group refuses with `InvalidInput` a kept acceleration that is not 0 and below `10⁻⁶` in size, one from `10⁹` on, and in position
control without a speed limit a current or target speed past `10⁹` by more than a share of `10⁻¹²`, although the joint alone may
have a motion.

- **Contract:** `group_motion line::arrange` (`Arranged`, `Ranged`, `Coasted`, `Dated`); `joint_modes plan_joints_at:
  planned`. The distances in the table follow from these: the motion is exactly the one at constant acceleration, and its duration
  is the binary64 step that holds the exact time.

### Promise: own shortest times

`shortest_times(axes)` says how long each joint of a `plan_axes` call would take alone: the duration of the motion that `plan` gives for
its distance rounded once, then rounded toward zero. The slowest joint is the one that sets the common duration.

- **Contract:** `motion shortest_times: alone, alike`.
- **Tested, not proved:** that the largest time is the common duration, to a share of `10⁻¹²`.

### Example

Joint 1 is the joint of the example in chapter 1: at 1 m/s at its target, limits 1 and 1, no jerk limit. Joint 2 goes from rest to
rest over 1 m under the same limits, which takes 2 s. Alone, joint 1 needs 0 s and joint 2 needs 2 s. Together they take 4 s,
because 2 s is blocked for joint 1. With `min_duration = 4.1` and `cycle = 0.25` they take 17 cycles, 4.25 s.

## 6. The control loop

A **controller** is called once per control cycle and returns the state to command. `controller(δ)` makes one for the cycle time
`δ`, and `update(input)` is one cycle. There is a controller for one joint and one for several, which takes the joints of
`plan_joints`.

The loop is: call `update`, command the state that it returns, and pass that same state back as the current state of the next
input.

`t` is the **time on the motion**: the exact sum of the cycle times since the motion was planned, so `k·δ` in its cycle `k` as
long as `δ` stays the same. Each `update` that succeeds answers with the **state** to command, **finished**, **new_calculation**
(this call planned), **time** (`t`, rounded to nearest) and **jerk** (chapter 8).

A request can have a **timing**, a minimum duration and whole cycles (below). For one joint it is then a call of `update`,
which has every clause that this chapter and the next cite of `update`.

The controller is plain data that the caller holds. For several joints it is a **head** of 40 bytes and a list of **places**, one
of 1,088 bytes for each joint. There may be more places than joints, so the number of joints can change while the loop runs. More
joints than places are `InvalidInput`. `now` in a place is what is held for that joint, with the state commanded last; the rest of
a place is room for the cycle that is being computed.

Calls on one controller must not overlap in time; from another thread, set a flag that the thread of the loop reads, or put one
lock around every call.

### Promise: an unchanged input plans nothing

`update` plans only if it has to: when nothing has been commanded yet, after a release, or when the input or the timing differs
from the expected one. **Expected** is what the motion was planned for, with the state commanded last as the current state. A change of `w` in position control asks for a new plan. Fields
that are not read are not compared. In every other case it follows the motion that it has. When it plans, the answer has all
promises of `plan` or `plan_joints`; with a timing, one joint that has to move is planned as a group of one (chapter 5).

- **Contract:** `joint_loop update` (`Updated`).

### Promise: the state at the exact time

The state in each cycle is the exact state of the motion at `t`, each number rounded toward zero. Nothing drifts, however long the
motion. `time` never goes back on one motion.

`update` answers `InvalidInput` when a joint has followed one plan for `2⁵³` cycles, which is 285 years at 1 µs, or when its state
is too large for binary64. With several joints the error names such a joint.

- **Contract:** `joint_loop update` (`Followed`).
- **Theorem:** `one-motion` in [Runs.antt](../rattle/joint_loop/proofs/Runs.antt), for each of one or several joints, over any number of
  cycles.

### Promise: finished means arrived

`finished` is true exactly from the first cycle with `t ≥ T` on, compared exactly. Then the commanded acceleration is `af`.
If `af = 0`, the velocity is `vf`. If also `vf = 0`, the joint holds `pe` of chapter 3, exactly `pf` in position control with `w = 0`.

One cycle is excepted: after a way back whose main part takes no time, the cycle with `t = T_r` exactly can miss this by the step
between the two parts (chapter 4). From the next cycle on it holds.

With several joints each has its own `finished`, and the answer has one for all. A joint that is `Off` counts as finished from its
first cycle on, also while it moves.

- **Contract:** `joint_loop update` (`Followed`, `Arrived`).

### Promise: a minimum duration and whole cycles in the loop

In C the timing of one joint is an argument of `motion_controller_update_timed`; that of several is `min_duration` and `cycle` of
the input, where `cycle` is 0 or the cycle time of the controller. The motion keeps the timing with the duration bounds of
*not before the minimum duration* and *whole cycles*.

- **It counts for every joint that has to move**, not only for the group. A joint that waits for no other keeps to it by itself,
  planned as a group of one, so two such joints can end at different times. A joint that stands, or is off, does not read it.
- **It counts from the cycle that plans**, and a way back is part of what it counts (chapter 4). While the request stays the same,
  the minimum is not counted down. A new timing plans every joint again. A new target plans the joints that it plans anyway, and
  the minimum counts in full for those, as it does for all after a release. So with a target that changes in every cycle the end
  moves on: to arrive at a fixed instant, pass the time that is left. A stop has no timing.
- **With whole cycles `finished` comes in exactly the planned cycle**, and its command is that of the end state. For this a `t` below
  `T`, but above the binary64 number before `T`, counts as `T`. If the cycle time changes on the way, the end can lie between two
  cycles. One case is excepted: a joint that its way back alone leaves at rest on its target has arrived then, also before the
  planned cycle and before the minimum duration.
- **Errors.** A minimum that is negative or not finite is `InvalidInput` without a joint, also if no joint would use it, and
  whatever the planner would say of the joints. What the C controller refuses before it is in [*the joint to
  blame*](#promise-the-joint-to-blame). If a
  joint that has to move cannot meet the timing, for example a minimum above 7000 s, the answer is `TrajectoryDuration`: with its
  name if it waits for no other, without a name if the group cannot.

- **Contract:** `joint_loop update` (`Uncalculated`, `Goes`);
  `joint_modes plan_joints_each: planned, bounded, kept` (`Apart`, `Unspread`); `joint_modes clock::read`
  (`snapped`).
- **Theorem:** the end in the planned cycle, for one joint over the whole loop: `ends-in-its-cycle` in
  [Ends.antt](../rattle/joint_loop/proofs/Ends.antt).
- **Tested, not proved:** the same for every motion of a group over a whole loop.

### Promise: the cycle time may change

`set_cycle(δ')` sets the cycle time for the cycles to come. **Nothing is planned**: the loop goes on along the same motions, a
stop along the same stop, and `t` grows by exactly `δ'` in each cycle. Any number of changes adds no error. Setting the cycle time
that is set changes nothing.

`set_cycle` answers `InvalidInput`, without a joint, for a cycle time that is not accepted, and for a new one when a motion has
gone on for `2⁵⁶` s. Once the cycle time has changed, so does the `update` that would reach that time. The `2⁵³` cycles of a
motion are counted on across a change.

- **Contract:** `joint_loop set_cycle` (`Recycled`); `ffi motion_controller_set_cycle`,
  `ffi motion_joints_controller_set_cycle`.

### Promise: every command within the limits

Whatever calls are made, each commanded state keeps `|a| ≤ a_max·(1 + 2·10⁻¹²)`, and in position control
`|v| ≤ v_max·(1 + 2·10⁻¹²)` until the motion ends; with several joints, until the last of them has ended, also when their motions
were planned in different cycles. The limits are those that the motion was planned for. Joints that are `Off` are not covered.

During a way back, so before `recovery` of the motion that is followed, the bounds of chapter 4 hold instead. For a joint of a
group the cycle that hits the very start of the main part has neither bound from the proof: its state is the one between the
parts, which chapter 4 puts within the limits.

This holds for a controller that `controller` made and only these calls have changed.

- **Contract:** `joint_loop update` (`Sound`, `Limited`, `Within`).

### Promise: passing the state back is enough

If the caller passes every commanded state back and changes nothing else, there is one plan, made in the first cycle, and the
commands are its states at the times `t`, also if the cycle time changes on the way. The joint is `finished` in the first cycle
with `t ≥ T`. (No number that is compared may be a NaN.)

- **Theorem:** for one or several joints `one-calculation` and `from-the-plan` in [Passed.antt](../rattle/joint_loop/proofs/Passed.antt), and
  `passed-back-arrives` in [Ends.antt](../rattle/joint_loop/proofs/Ends.antt).

### Promise: each joint keeps its own motion

With several joints, one that changes does not disturb the rest:

- A joint outside the group whose mode, target, tolerance, limits and passed-back state are as expected keeps its motion and its own count
  `k`.
- The group keeps its motions if none of its joints changed. If one did, the whole group is planned again, from the states
  commanded last, also while it moves.
- With another number of joints, or another timing, every joint is planned again.

So an independent joint arrives when its first motion ends, even if another joint gets a new target in every cycle.

A joint with a **zero limit** does not bear a new plan from a rounded state well: when its group is planned again because another
joint changed, the answer can be `NoMotion`, or `TrajectoryDuration` for the group. The old motions then go on. Such a joint is
better `Independent`.

Motions from different cycles can end in another order than one plan would have allowed. So the test of *the speed limit until the
last joint ends* is made again for all joints together, and `SpeedLimit` can name a joint that was not changed.

An error names a joint by its place in the whole list, also when only some of the joints were planned again.

- **Contract:** `joint_loop update` (`Calculated`, `Limited`, `Uncalculated`: the place in the list).
- **Theorem:** `one-motion` in [Runs.antt](../rattle/joint_loop/proofs/Runs.antt) and `alone-back` in
  [Passed.antt](../rattle/joint_loop/proofs/Passed.antt), for a joint outside the group over many cycles. For a joint of the group
  it is proved for each cycle, not as one theorem.

### Promise: planning in every cycle arrives

A caller without a controller can call `replan` in every cycle. It takes the motion held together with the input that it was
planned for, the count `k`, the cycle time `δ`, and the new input. It answers with a new motion, or with "go on" (in C, 5).

A motion with a way back is held and followed like any other. "Go on" is allowed only if the request is the same (control, target, tolerance where read,
and limits), and the current state is exactly the state that the held motion has at `k·δ`, rounded as `sample` rounds it at the
binary64 number `k·δ`. And then `replan` does go on, unless a new motion would be strictly shorter than what is left of the old
one. An error is returned only where going on is not allowed, and the motion held is then unchanged.

If the caller passes back what it was given, and `sample` answers in every cycle (no state is too large for binary64), the time that
is left shrinks by at least `δ` in every cycle, so the joint arrives when the first motion would have, or before; rounding can add
one cycle.

What `replan` answers keeps to the limits of the new input with the bounds of the table in chapter 3, on a way back with those of
chapter 4, and to each limit by itself where they differ by direction (chapter 9). For a kept motion this holds if the motion held
did so for the input held, as every motion of `plan` and `replan` does. A kept motion also stays exact in its jerk
limit, the one given or the raised one.

Calling `plan` in every cycle has no such promise of arriving: each state is rounded again, which uses up the room of *a start next
to a jump*, and near a jump of the least time (chapter 3) the joint may never arrive.

`δ` is the nominal cycle time, the same number in every call. A measured one, or a measured state, makes every cycle a new start,
and nothing is promised about when that arrives.

- **Contract:** `motion replan` (`Replanned`); `outside replan` (`Replanned`, `Safe`).
- **Theorem:** `arrives`, for up to `2⁵³` cycles: for motions without a way back in [motion](../rattle/motion/proofs/Arrives.antt), and
  for all, with the way back counted in the time that is left, in [outside](../rattle/outside/proofs/Arrives.antt).

### What the loop does not do

It starts each plan from the numbers in the input, and promises nothing about the position across a change of the input beyond
that. A state that was measured, and not commanded, is a change in every cycle.

### Example

From 0 to 1 m, at rest at both ends, with limits 1 and 1 and no jerk limit, takes 2 s. With `δ = 0.3` the controller plans in
cycle 1 and commands `p = 0.045` at 0.3 s. In cycle 6, at 1.8 s, the joint is at 0.98 m. In cycle 7, at 2.1 s, `finished` is true
and the command is exactly 1 m at rest. If the caller changes the target in cycle 4, that cycle plans again, from the state
commanded in cycle 3, and the count starts anew.

## 7. The stop

`protective_stop(limits)` on a controller brakes the joint to rest, from the state commanded last, under the limits given with it.
They may be higher than those of the motion. `release()` ends the stop, and the next `update` plans from its input.
`stop(state, limits)` returns the same stop as a trajectory, without a controller.

Where the joint comes to rest is a result, not a target. There is no promise about the way it takes.

### Promise: the stop reads no input

From the stop until the release every `update` follows the stop, whatever input it gets: an unchanged one, a new target, one that
is not a number, in C even a null pointer.

In Python `stop` may come while an `update` runs, from another thread or from an object that the `update` reads. From the next
`update` on every one follows the stop then too, also if the list of joints has become longer or shorter, or if reading it fails.
The same holds for a `stop` from a signal handler that interrupts the `update`, at any moment. **Only `stop` may come from such a
handler:** a `set_cycle` or a `release` there can be lost or make the `update` fail.
This is tested, not proved, as no proof covers the Python code.

- **Contract:** `joint_loop update` (`Updated`); `ffi motion_controller_update`,
  `ffi motion_joints_controller_update`.

### Promise: a stop within the limits

If the state is within the limits of the stop (velocity, acceleration and settled speed, all limits finite and above 0), then `|a| ≤ a_max`
and `|v| ≤ v_max` hold **exactly** at every instant and in every command, and the acceleration changes by no more than `j_max`
allows.

From such a state there is always a stop, and the library **always gives one**, unless every stop takes more than 7000 s.

From any other state the stop is the fastest change to rest in velocity control: `|a| ≤ a_max·(1 + 2·10⁻¹²)`, the jerk limit
holds, and the speed is not bounded. If the acceleration is beyond the small excess, the stop begins with a way back to the limit it passed (chapter 4). A
joint that still speeds up reaches at least `|v| + a²/(2·j_max)` on any stop.

- **Lean:** `Brake.exists_stop_iff` (a stop within the limits exists exactly from the states within them), `Recovery.exists_stop`
  (from every state within them one exists, limits per direction).
- **Contract:** `motion stop: stops` (`Braked`), `motion stop: safe`;
  `joint_loop protective_stop` (`Stopped`, `Sound`).
- **Theorem:** `stop-keeps` in [Runs.antt](../rattle/joint_loop/proofs/Runs.antt), for several joints in every cycle until the
  release.

### Promise: the shortest stop

**No stop is shorter**, to the last bit, and from every state there is one answer. What that means goes by the limits and the
acceleration `a0`:

| Limits and start | The stop |
|---|---|
| `a_max` and `j_max` finite and above 0, `a0` within its limit | the shortest of all |
| the same, `a0` past its limit by at most `10⁻¹²` of the larger of the two limits | the shortest of all under the limit `\|a0\|` on that side. No limit goes up to `10⁹`, so an `\|a0\|` of that size counts as farther past |
| the same, `a0` farther past its limit | the acceleration returns to the limit it passed at the rate `j_max`, which nothing does faster (chapter 4). Then the shortest stop from there, also with [limits per direction](#promise-a-stop-under-limits-per-direction) |
| `a_max = ∞` | the shortest of all, under any limit of the acceleration. It holds no peak |
| no jerk limit, `a_max` above 0 | one ramp at `a_max`, in `\|v0\|/a_max`, rounded down |
| `a_max = 0` or `j_max = 0` | only a joint with `v0 = 0`, and with a jerk limit `a0 = 0` too, has a stop: it stands already, and the stop takes 0 s |
| neither `a_max` nor `j_max` | the same for `v0 = 0`, whatever `a0` is. From any other speed there is no shortest stop |

From a state within the limits the [bound on the duration](../docs/math.md#braking) for limits per direction reduces for equal limits to

    v_max/a_max + 2·a_max/j_max.

This bound is exact. With a jerk limit the stop has a formula: a ramp of the acceleration to a peak, a hold and a ramp to 0. The library
takes the three lengths from exact numbers and rounds each of them down, so the stop can neither take longer nor pass a limit by its
rounding. What it misses instead is the end, by the rows of the next promise.

- **Lean:** `Brake.optimal_stop`; for limits per direction the bound on the duration in `Recovery.exists_stop`.
- **Contract:** `motion stop: stops` (`Stops`), `motion stop: safe` (`Halts`: `Exactly`), `motion stop: soonest, near, endless`
  (`Soonest`, `Nearly-soonest`, `Freely-soonest`); `outside stop` (`Stopped`: `Caught`), `outside stop: only`.

### Promise: at rest at the end

When its phases end, a stop from a state within the limits misses rest by at most what the rows *a stop* of [the
table](#11-all-tolerances) say, next to the limits and next to the stop itself. From then on the commanded velocity and
acceleration are exactly 0, for a stop from any state.

- **Contract:** `motion stop: safe` (`Exactly`, `Always`); `joint_loop update` (`Arrived`).

### Promise: every joint stops

With several joints each gets its own stop, under limits of its own, one entry for each joint; also a joint that is `Off`. It
works from every state from which each joint can stop alone, whatever the modes. The joints do not come to rest at the same time,
and joints on a line leave it.

- **Contract:** `joint_loop protective_stop` (`Stopped`).

### Promise: why a stop is refused

A refused stop **does not stop**, so the answer has to be looked at. With several joints either all stop or none, and the error
names the first that cannot.

| Error | When |
|---|---|
| `InvalidInput` | nothing has been commanded yet; a limit that is not accepted, `v_max` included; with a jerk limit, an acceleration whose magnitude is about `2³²` times that of the limit it passed or more, or a way back that ends at a number too large for binary64 (chapter 4); another number of limits than joints; for `stop`, a state that is not finite (without a jerk limit `a0` is not read) |
| `TrajectoryDuration` | every stop takes more than 7000 s. If there is a way back: that one does, or every stop from the state where it ends, as rounded in chapter 4. Each of the two parts may take 7000 s |
| `FloatSettings` | the settings of the thread are changed (chapter 2) |
| `NoMotion` | the joint is not at rest, and `a_max = 0` or `j_max = 0` |
| `Unbounded` | the joint is not at rest, and neither acceleration nor jerk is limited, so no stop is the shortest |
| `LimitRange` | `a_max` is missing, and `\|a0\|` is more than `10⁹`, or the peak of the shortest stop is `10⁹` or more, whatever time that takes |

`v_max` may be `∞` or 0 too: a stop may pass it.

- **Contract:** `motion stop: stops`; `outside stop` (`Stopped`); `joint_loop
  protective_stop` (`Stopped`).

### After the stop

A second stop during a stop, or a release before the joints rest, plans from the state reached. Joints of a line have then mostly
left it, and an `update` has the error `Line`: stop again, or ask for another mode.

### Example

A joint moves at 1 m/s with no acceleration. A stop with `v_max = 1`, `a_max = 10` and `j_max = 1000` takes 110 ms: 10 ms until it
brakes with 10 m/s², 90 ms at that, and 10 ms to take the braking away again. The bound is `1/10 + 20/1000`, so no stop from
within these limits takes more than 120 ms. With `v_max = 0.5` the state is not within the limits. The stop is the same, but the
promise about the speed does not hold, since the joint is too fast from the start.

## 8. Questions about a motion

The motion is that of the exact phases, at every real time. A number that the library returns about it is one exact number,
rounded once in a stated direction, so the error is less than the distance between two neighbouring binary64 numbers.

The questions are about the motion of one joint and about that of one joint among several alike; `span` is about the motions of
all joints. In C and Python they give the same answers ([`include/motion_queries.h`](../include/motion_queries.h); `span` is
`motion_moves_duration`).

They refuse with `InvalidInput`, and only for this:

| Question | Refused |
|---|---|
| each | numbers that are **no motion**: one is not finite, a choice among kinds or signs is none that exists, the jerk is not positive, the duration or a phase has a negative length, the ratio of a joint in a group to its reference has a denominator that is not positive, the phases of such a joint do not take its whole duration, or the way back is none: a time in it has a negative sign, its rate is not positive, or it only holds and yet has a first time other than 0; for `extrema`, `first_time_at`, `first_time_at_speed` and `phases` also every motion with a way back |
| `sample` | a time that is negative or not finite; a state too large for binary64 |
| `duration` | a duration too large for binary64 |
| `jerk` | a time that is negative or not finite |
| `extrema` | a time in the answer too large for binary64 |
| `first_time_at`, `first_time_at_speed` | a position or speed that is not finite, an `after` that is negative or not finite, a time in the answer too large for binary64 |
| `span` | no motion at all, or one that `duration` refuses |

A motion that the library returned is never refused otherwise, if the other arguments are accepted.

### Promise: a sample is the exact state

`sample(motion, t)` is the exact state at the time `t`, each of the three numbers rounded toward zero. At `t = 0` it is the
current state as it was given; without a jerk limit its acceleration is that of the first phase that takes time or, if none
takes time, the acceleration stored in the motion's `a0` field (0 for a single joint in velocity control, the current acceleration
for a joint that is `Off`), and with a speed limit alone (chapter 2) its speed is already that of the motion. From the end on
it is the target, held as in chapter 3.

Rounding toward zero never makes a number larger, so a sample keeps every bound on `|a|` and `|v|` that the motion keeps. Where
the acceleration jumps, without a jerk limit, a sample has that of the phase that begins.

A joint of a group is sampled in the same way (`move_sample` in C), and so is a motion at the exact product of a count and a cycle
time. In C `motion_moves_sample` reads all joints of a plan at one time, because four joints in motion, side by side, mostly take less time
than four calls. Each joint gets what `move_sample` gives; the call stops at the first joint with an error and returns it, and the places
from that joint on stay as they were. An empty list, or an output of another length, is refused, and nothing is written.

For a motion with a way back `t` counts from the start of the way back, and `sample` reads the part that `t` is in.

- **Contract:** `motion sample: exact, only` (`Sampled`); `outside sample` (`Sampled`); `shared_motion sample: exact` (`exact`, `opened`, `lifted`);
  `joint_modes read` (`Whole`), also for a joint alone at the product of a count and a cycle time;
  `ffi motion_moves_sample` (`SamplesCall`).

### Promise: the duration

`duration(motion)` is the exact sum of the phase lengths, rounded toward zero, or up for a motion with a way back (chapter 4). So
without a way back a sample at that time can still be the state a moment before the target. Whoever needs the target samples a
little later, or uses the controller, which compares exactly. The duration of a joint of a group is a binary64 number
and is returned as it is.

- **Contract:** `motion duration: exact, only`; `outside duration` (`Lasts`).

### Promise: the jerk of the moment

`jerk(motion, t)` is the jerk of the motion from `t` on. At a switch it is that of the phase that begins. From the end on it is 0,
and without a jerk limit always, also where the acceleration or the speed jumps. For one joint it is exactly `j`, `−j` or 0, where
`j` is `j_max`, or the raised one of *a start next to a jump*. For a joint of `plan_axes`, `j` is a number
of the joint's own, at most `j_max`: a joint that waits for others or stays on a line can need less. For a joint in a group
it is the exact jerk rounded toward zero, or an infinity if that is too large for binary64. Before the end it is, for each
of them, within every jerk limit that the motion keeps to.

On a way back it is `j_max` or `−j_max` and then 0, and without a jerk limit 0.

Each `update` of a controller answers with it for the time `t` of its state. It holds until the next switch, which can come before
the next cycle. For a motion planned with a timing it is rounded as for a joint in a group.

- **Contract:** `motion jerk: exact, bounds, ends`; `outside jerk` (`Jerks`); `joint_modes jerk::jerk` (`Under`);
  `joint_loop update` (`Goes`); `ffi motion_jerk`, `ffi motion_move_jerk`.

### Promise: the extremes enclose the motion

`extrema` gives the least and the greatest position between the start and the end. The least is rounded **down** and the greatest
**up**, so the motion is between the two at every instant, and a comparison with a clearance needs no margin. A position too large
for binary64 comes out as infinite. Each comes with the first time at which it is taken, rounded down.

The target that is held after the end is not part of this: the phases end near it, not always on it. A joint that is off takes no
time, so its extremes are its start, although its samples go on from there.

- **Contract:** `queries extrema: exact, accepts`; `queries motion_extrema: exact, accepts`; `ffi motion_extrema`,
  `ffi motion_move_extrema`.
- **Theorem:** `same-motion-of-one` in [Agree.antt](../rattle/queries/proofs/Agree.antt): for one joint and
  without a way back, at every rational time from the start to before the end, the motion that `extrema`, `first_time_at` and
  `first_time_at_speed` speak of has the position and the speed that `sample` rounds, and no other.

### Promise: the first time at a position

`first_time_at(motion, position, after)` is the first time from `after` on, and up to the end of this joint's motion, at which it
is at `position`, or "never". What the joint does after the end, while the target is held, is not part of this, also if the target
is in motion. It is rounded down, so at the returned time the joint may not be there yet, but it is before the next binary64
number. "Never" is exact: the motion is at the position at no real time in that stretch, and does not touch it either.

**With a positive distance the joint can stop short.** Then `first_time_at(pf)` can give "never", even when the joint has finished.

**With zero distance the target counts at the end.** In position control, if the phases end next to `pf` and not on it, and the motion is nowhere
else at `pf`, the answer for `pf` is the end time. For a joint in a group this needs no condition. For one joint "next
to" is bounded in the rows *`pf` counts as reached* of [the table](#11-all-tolerances), which are shares of the way or of the
motion's own greatest speed, and without a jerk limit this needs no condition either. So the answer for `pf` can be a time although `pf` lies outside of what `extrema` returns, by a
rounding.

For a motion that takes time, `w = 0` and `after ≤ T`, the answer for `pf` is **proved** never to be "never" for a motion of
`plan_axes`, for one without a jerk limit, and for every one with a jerk limit where neither that nor
the acceleration limit is 0. There the end counts as `pf`
however far the errors of the end let it be off, as `sample` gives `pf` itself at the end. For the others it is tested.

- **Contract:** `queries first_time_at: exact, replies, hits`; `queries motion_first_time_at: exact, replies, hits`;
  `ffi motion_first_time_at`, `ffi motion_move_first_time_at`.

### Promise: the first time at a speed

`first_time_at_speed(motion, speed, after)` is the same question about the speed, with its sign, with the same rounding and the
same "never". The speed 0 asks when the joint stands or turns back. A speed that a jump passes over is at no instant, and neither
is the speed of the state before a jump at the start. The target speed counts at the end, in both kinds of control: if
`speed = vf`, `after ≤ T` and no time matches, the answer is `T`.

A joint that follows another one on a line starts with the speed of the leading joint times its ratio. `sample` at 0 still gives its
own `v0`, which can differ from that by a hair (chapter 5). So for the speed `v0` the answer can be later than 0, or "never".

- **Contract:** `queries first_time_at_speed: exact, replies`; `queries motion_first_time_at_speed: exact, replies`;
  `ffi motion_first_time_at_speed`, `ffi motion_move_first_time_at_speed`.

### Promise: the phases

`phases` lists the pieces of a motion on which the jerk is constant: when each starts, how long it takes, its jerk, and the state
at its start. Each number is the exact one rounded toward zero, or an infinity if too large. With the exact numbers the motion is
`p + v·τ + a·τ²/2 + jerk·τ³/6` for `0 ≤ τ ≤ length`; with the rounded ones it is off by rounding errors that grow with the length,
so `sample` stays the way to get a state. Phases that take no time are left out, so a motion of 0 s has none. There are at most 7
for one joint, and 18 for a joint in a group, where neighbours can have the same jerk. Without a jerk limit the jerk is 0 in each,
and the acceleration can jump between them. Jumps of the speed are at the two ends of the motion.

- **Contract:** `queries phases: exact, drawn`; `queries shared_phases: exact, drawn`; `queries motion_phases: exact, accepts`;
  `ffi motion_phases`, `ffi motion_move_phases`.

### Promise: when the joints end

`span(motions)` gives two times and two joints: `first`, when the first joint of a plan ends, `last`, when the last one does, and
which joints those are, the one with the smallest place where several end at the same exact time. The motions are compared
exactly. The two times are what `duration` gives for that joint, so at `last` it can still be a moment before its end. Where only
one of the two joints has a way back, and they end closer than one rounding step, `first` can so be one step above `last`.

Every joint counts: one that stands or is off ends at 0 s, and `first` is then 0. The joints of a `plan_axes` call arrive
together, but their durations can differ by a share of `2⁻³⁹`, so `first = last` is no test of arriving together.

- **Contract:** `outside_joints span::span` (`Spans`); `ffi motion_moves_duration`.

### Example

The move of the example in chapter 6 (0 to 1 m, limits 1 and 1, no jerk limit) has the duration 2 s. `sample` at 0.5 s is 0.125 m,
0.5 m/s, 1 m/s². At 1 s, where the joint begins to brake, it is 0.5 m, 1 m/s and −1 m/s². `first_time_at` 0.5 m is 1 s, and so is
`first_time_at_speed` 1 m/s. The extremes are 0 m at 0 s and 1 m at 2 s, and `phases` gives two of 1 s each.

## 9. Limits per direction

### Promise: the library takes limits per direction

`v_min` and `a_min` are the limits in the negative direction, for a joint that can do more one way than the other, such as one that
carries a weight up and down. **0, of either sign, means the same as the other direction**, and so
does `−v_max` or `−a_max`: then every chapter before this one holds as it stands, and the answers have the same bits as without
the two. (In Python leave them out for this, or write the negated limit; next to a limit that is not 0,
0 is refused there.)

If one that is read differs from the other direction, then

- every limit that is read has a size from `10⁻⁶` to below `10⁹`, `j_max` too. No limit may be `∞`, 0 or missing;
- the target, with its settled speed, is within the limits of its direction. The current state may be past a limit by a share of
  `10⁻¹²` of the larger of the two, and only the limit that it passes counts as raised. A state further out gets a way back under chapter 4
  ([*a start outside*](#a-start-outside-limits-per-direction));
- the motion has the least time under the limits that count, in the sense of chapter 3, with one more condition: `V` is the larger speed limit there, but an
  error of the speed counts for this by no more than `¾·2⁻³⁹` of the smaller one, and one of the position by no more than that times the duration, plus `(w + r)/2`. More would be worth more time at that speed than the
  answer may lose. By velocity the acceleration limits
  stand for the speed limits here, and the errors are those of the row *by velocity, jerk limit*, without that condition. If `af = 0`,
  it is the least of those that end [exactly on the target](#promise-a-change-of-the-speed). No limit is raised to save a detour;
- from the end of any way back, at every instant and in every sample `a_min − 2·10⁻¹²·W ≤ a ≤ a_max + 2·10⁻¹²·W`, and in position control until the motion ends
  `v_min − 2·10⁻¹¹·V ≤ v ≤ v_max + 2·10⁻¹¹·V`, where `W` and `V` are the larger of the two limits. This also holds for every state
  that a controller commands, for one joint and for several, on a line too. Until then chapter 4 applies;
- `check` gives the first of its 21 rules that is broken, read with the limit on the side of the number. Rules 4 and 5 name `v_min`
  or `a_min` where the other one is accepted;
- `TrajectoryDuration` says, as in chapter 2, that no motion was found. Where the two speed limits are more than about 100 times apart
  this can happen for a motion that exists.

`plan`, `replan`, `check`, `stop`, the controllers and `plan_joints` take them, and the questions of chapter 8 read these motions
like all others. [What is refused](#what-is-refused-with-limits-per-direction) is one list.

- **Contract:** `motion plan: planned` (`Sided`), `motion plan: safe` (`Within-sides`); `fast sided::plan` (`Sided-Planned-jerk`: `Slight`),
  `motion checked::ramps_sides` via `fast parabola_plan::once` (`Bow-Told`); `motion check: checked, agrees`
  (`HoldsSided`); `joint_modes plan_joints_at: kept` (`Sides-shared`);
  `joint_loop update` (`Limited`).
- **Theorem:** a program that never looks at the lower limits does not meet the contract:
  [Sides.antt](../tests/attacks/limits/proofs/Sides.antt).
- **Tested, not proved:** the same bits for equal limits, and how rarely a motion that exists is not found.

### Promise: such joints arrive together

A joint of a group may have limits per direction next to joints with equal ones, by position and by velocity, with every mode of
chapter 5, with a `min_duration` and with whole cycles, and also alone with one of these two. Everything that chapter 5 promises
of a group holds, with these differences:

- *Within the limits* and *on the target* mean the bounds above and the rows *limits per direction* of
  [the table](#11-all-tolerances).
- For the shortest common duration, only small errors count for such a joint by position with a jerk limit, as above. By velocity it counts like a joint with equal limits, with a peak of the acceleration within the limit of its direction.
- No limit of such a joint is raised to save a detour. Those of the others in its group still are.
- **On a line** the limits of the line are the tightest ones for each direction. A joint whose ratio to the reference is negative
  runs the other way, so its limit downwards is one for the reference upwards. If the limit downwards is left with 0, by
  rounding, the one upwards is 0 too; a 0 upwards alone is out of range, and the group is refused.

To have **one joint in a given duration** `T`, give `min_duration = T`. If the joint has a motion of that duration that ends close enough
to count (chapter 3), the answer takes `T`, or at most `2⁻³⁸·T + 2⁻⁴⁰ s` longer. Otherwise it takes a later duration.

- **Contract:** `joint_modes plan_joints_at: planned, kept, bounded`; `group_motion line::arrange` (`Arranged`,
  `Shared-limits`); `fast mixed::plan_many` (`Mixed-on`: `Sided-Reaches`, `Leaning-Reaches`, `Sided-Keeps-mix`), at every instant and not
  only where phases meet; `outside_joints plan_joints_at: planned, bounded, kept`; `joint_loop update`.
- **Lean:** `DirectionalSync.tSync_isLeast`, `DirectionalSync.search_isLeast`, `DirectionalLine.line_motion_iff`.
- **Theorem:** a program that refuses such joints in a group, or reads only their upper limits, on a line or
  off it, does not meet the contract: [Uneven.antt](../tests/attacks/group_motion/proofs/Uneven.antt).

### What is refused with limits per direction

The list is for an input in which a limit that is read differs from the other direction.

| Input | Answer | Why |
|---|---|---|
| a limit of `∞`, or no jerk limit | `InvalidInput`, rules 4 to 6 | the library takes only finite limits here, a jerk limit among them |
| a limit of 0 (as `v_min` or `a_min` a 0 means the other direction), or one of a size below `10⁻⁶` or from `10⁹` on; a positive `v_min` or `a_min` | `InvalidInput`, rules 4 to 6 | the range of the planner. A joint that may move in one direction only has no motion that comes back from an overshoot, so a rounding error could leave it without any |
| a target past the limit of its direction, or one that cannot be reached within it | `InvalidInput`, rules 15, 16 and 20 | no motion within the limits ends there |
| `plan_axes` | `InvalidInput`, rules 4 and 5 | it is the smaller call, for joints from rest to rest with equal limits. `plan_joints` takes the same joints with such limits |
| a line whose tightest limits differ by direction, where one of the tightest speed or acceleration limits is missing or `10⁹` or more | `LimitRange`, no joint | the reference would have an infinite limit next to one that differs, the first line of this table. No joint on the line then has that limit itself, or it moves so little that its own allows the reference `10⁹` or more. The two `Line` cases with a joint outside its own limits, or with joints in no ratio, come before this one, and this one before the last line of this table |
| two or more joints on a line, with a limit that differs on any of them and any joint outside its own limits | `Line`, naming the first outside joint. If the joints are not in one ratio it names one out of ratio with the reference. The first eligible outside joint leads. If none qualifies, an eligible joint leads. If any joint has a jerk limit only joints with one are eligible | the line would have to get back together and a follower could pass its own limits |
| the same line, if no joint is outside its own limits and it is not the `LimitRange` case above: the reference starts outside the tightest limits, since the least speed limit and the least jerk limit can be those of different joints, or one of them is out of the accepted range in another way, such as below `10⁻⁶` | `Line`, with the reference | from outside, the same; out of range, the planner does not take the reference |

A `min_duration` or a `cycle` out of range, more than 7000 s, and joints that are on no line are refused with the same errors as for equal
limits. The joint that `Line` names is one that is not in one ratio with the reference. Which joint is the reference can depend on whose
limits differ, so with equal limits it can be another one.

### A start outside limits per direction

In position control a start outside gets the [shortest way back of its kind](#promise-the-way-back-is-the-shortest-of-its-kind)
with the given acceleration limits if the range of speeds holds a ramp from either acceleration limit to zero. The test is exact.

    2·j_max·(v_max − v_min) ≥ max(a_max², a_min²)

For a narrower range the shortest way back of its kind uses each acceleration limit capped in magnitude at
`√(2·j_max·(v_max − v_min))`, rounded down to binary64. Without the cap the ramp could pass the opposite speed limit. The test
applies only to a way back. For speeds in [−0.5, 1.5], accelerations in [−1, 2] and jerk 1, both sides are 4.
From speed 2.5 and acceleration 0 the joint reaches (1.5, −1) in 1.5 s. At an upper speed of 1.4999999999999998
that start gets a way back with `a_max` capped at 1.9999999999999998 and a start at rest keeps the given limits.

For speeds and accelerations in [−1, 2] and jerk 2, from (3, 0) the acceleration falls for 0.5 s and holds at −1 for
0.75 s to reach (2, −1). From (−2, 0) it rises for 1 s to reach (−1, 2). From (1.5, 2) the settled speed is 2.5,
so that joint too gets back first, in 1.75 s. From (0, −3) it takes 2.625 s.

These times count in full for one joint, for several and in both controllers. From position 0 to rest at 0, the
first two joints together in cycles of 0.125 s begin their main parts after 10 and 8 cycles and finish together
after 78 cycles (9.75 s). A single joint marked for a line gets its own way back. Two copies of the first joint
asked to stay on a line give `Line` at joint 0.

Changing just the lower limit can start a return. Take the same limits with `v_min = −2`, moving from position 0
at speed −2 with zero acceleration to rest at −10. After one cycle of 0.125 s the speed is still −2.
Setting `v_min = −1` then starts a return of 1 s. The next command has speed −1.984375 and acceleration 0.25.

The [rounding test](#what-is-refused) uses the smaller speed magnitude even when the larger limit
leaves ample room for the ramp. With speeds in [−9, 0.000001], acceleration in [−1, 1] and jerk 10⁶, from (0, 100)
the return takes 0.0050995 s. From (0, 2600) the speed error bound exceeds 2⁻²⁰ times 0.000001 and the start is refused.
Reversing all signs gives the same results.

- **Contract:** `outside plan` (`Ways`, `Landed`, `Precise`, `Rides`), `outside choose` (`Chosen`, `Cap`),
  `recovery recover: fastest, exact, plain` (`Physical`).

### Promise: a stop under limits per direction

From a state from which a stop within all the limits exists, `stop` and `protective_stop` always give one, unless every stop takes more than
7000 s, and the speed keeps to `v_min` and `v_max` exactly. From any other state within the limits of the acceleration the stop is the
fastest change to rest in velocity control, which does not bound the speed. The acceleration has the bound above in both.

No stop is shorter, however far apart the limits are. For a stop with a way back this comparison starts at the end of the return.

In velocity control and for a stop an acceleration beyond the small excess returns to the limit it passed at full jerk under
the rounding and refusal rules of chapter 4. With acceleration in [−1, 2] and jerk at most 2, from −3 it reaches −1
in 1 s and from 3 it reaches 2 in 0.5 s. In velocity control from speed zero to rest together in cycles of 0.125 s the two joints
finish in 4.25 s. A protective stop ordered after the first cycle starts from −2.75 and 2.75 and has 0.875 s
and 0.375 s of return left. A refused stop does not stop.

- **Contract:** `motion stop: stops` (`Stops`), `motion stop: safe` (`Halts`: `Brakeable`, `Within-sides`, `Rests`), `motion stop:
  soonest` (`Soonest`); `joint_loop protective_stop` (`Stopped`, `Sound`).
- **Theorem:** `stop-keeps-each` in [Runs.antt](../rattle/joint_loop/proofs/Runs.antt), for several joints in every cycle until the
  release.

### Example

A joint at rest at 0 m has to be at 1 m, at rest, with a speed from −2 to 4 m/s, an acceleration from −1 to 2 m/s² and a jerk of
at most 1 m/s³. It takes about 3.2 s. With `min_duration = 5` it gets a motion that takes 5 s.

## 10. The same bits again, and limits on work

### Promise: the same bits again

Two calls of the same binary with the same input bits, and for a controller the same stored bits, return the same bits: on any
thread, in any order, whatever else runs. The library keeps nothing between calls. (`0.0` and `−0.0`, or two different NaNs, are
different inputs.)

Nothing is promised across versions of the library: a new one may return other motions with the same promises.

This is proved where the contract of a function admits one answer only:

| Function | The same bits |
|---|---|
| `sample`, `duration`, a sample at a cycle | proved: contract; for a joint in a group and for a motion with a way back: theorem |
| `check`, `check_axes` | proved: theorem |
| `jerk` | proved for the number, also with a way back: theorem; the sign of a jerk of 0 is open for one joint |
| `extrema`, `first_time_at`, `first_time_at_speed`, `phases`, `span` | proved: theorem |
| `controller`, `release`, `set_cycle`, and an `update` that follows a motion, for one or several joints | proved: contract, and for `set_cycle` and `update` a theorem. If an `update` is refused, which joint the error names is tested, where several have no next cycle |
| `stop`, and `protective_stop` | proved from every state, also for a refusal: contract; a stop depends on the state commanded last and these limits, on nothing else |
| `plan` by velocity with a jerk limit and an acceleration limit that are not 0, from within the limits to a speed that is held | proved, also for a refusal: theorem |
| `plan` otherwise, `replan`, `plan_axes`, `plan_joints`, an `update` that plans, `shortest_times` | tested |

- **Contract:** `motion sample: only`, `motion duration: only`, `outside_joints command: only`;
  `ffi motion_controller_init`, `ffi motion_joints_controller_init` (`InitCall`), `joint_loop release`; `outside stop: only`,
  `joint_loop protective_stop` (`Halts`).
- **Theorem:** `one-change` in [OneStop.antt](../rattle/outside/lemmas/OneStop.antt), for `plan`; `updated-one` and `recycled-one` in
  [OneCycle.antt](../rattle/joint_loop/lemmas/OneCycle.antt), for `update` and `set_cycle`; `sample-one` and `duration-one` in [Samples.antt](../tests/attacks/joint_modes/lemmas/Samples.antt),
  for a joint in a group or alone; `call-one` and `moves-one` in [Called.antt](../tests/attacks/joint_loop/proofs/Called.antt), for
  `motion_move_sample` and `motion_moves_sample`, also with a way back; `one-sampled` in [LoopGoals.antt](../rattle/outside/proofs/LoopGoals.antt), for a sample of a
  motion with a way back; `check`, `check_axes` and `jerk` in [only.rt](../tests/attacks/reasons/src/only.rt); `one-jerk`, for a
  joint in a group, and `one-number`, for a motion with a way back too, in [Jerks.antt](../tests/attacks/queries/proofs/Jerks.antt); `motion_extrema`, `motion_first_time_at`,
  `motion_first_time_at_speed` and `motion_phases` in [only.rt](../tests/attacks/queries/src/only.rt); `own-one` and `one-span` in
  [Span.antt](../tests/attacks/outside_joints/proofs/Span.antt), for the duration and the end of all joints with ways back.
- **Tested, not proved:** every C function, on one thread and on twelve at once.

### Promise: the work is bounded

The work of these calls has a bound for every input. It is counted in **steps**. A step is one pass of a loop over 64-bit words,
one call of a recursion on 32-bit words, one operation on an exact number, or one check of a number against its limits. Two parts of it are counted apart: the **numbers
tried** in searches, and the length of the longest exact number, in **words** of 64 bits.

| Call | Steps, at most | Numbers tried | Words |
|---|---|---|---|
| a cycle of a controller for one joint that follows a motion | 1,102,727 | 300 | 259 |
| the same, planned with a timing | 2,674,401 | 300 | 336 |
| the same two for a motion with a way back | 60,000 more | 300 | as above |
| a `stop` under equal limits where neither `a_max` nor `j_max` is `∞` or 0, from any state without a way back | 1,100,000 | in the steps | |
| a `stop` under limits per direction, from an acceleration that is past them by no more than a rounding | 1,100,000 | in the steps | |
| a `stop` with a jerk limit and `a_max = ∞` | 1,100,000 | in the steps | |
| a `stop` without a jerk limit, under equal limits where `a_max` is neither `∞` nor 0 | 185,000 | 100 | |
| any other `stop` without a way back | none | none | |
| a `stop` with a way back, and every call that plans | none | none | |

A sample tries words only where floats do not decide the result: at most 100 for each of its three numbers. For a joint in a group too.

In a cycle of a controller the column counts the searches for the state. It leaves out the one for the end of a motion with a way
back in whole cycles, and the one that rounds the jerk of a motion with a timing: at most 100 numbers each, proved, and their steps are
in the first column.

The rows of a `stop` count the work of `motion stop_counted`, also where that refuses the limits or the state. If it answers `InvalidInput`,
the call looks at the limits and the state again, and plans a way back if there is one. That work is not counted. If it answers
`TrajectoryDuration`, so does the call, at once.

The planner itself computes in floating point, without exact numbers and without a loop over words. What is counted of a stop are the exact
numbers that its lengths come from, with all the numbers that are tried for them.

These are bounds for every content of the memory, and far above what occurs: a cycle that follows a planned motion of one joint took at most
2,930 steps in the tests, and a stop at most 1,784 in 120,000 random ones. No step has a time in seconds; [times](../docs/performance.md#the-control-loop) are measured. A call
that plans can take longer than a control cycle of 1 ms.

The numbers are proved of the count that the function named below returns. That this count has every step of the call is read from
the source; tests ask for the exact count of some calls. For the controller for several joints each joint keeps to these limits,
but no clause adds them up.

- **Contract:** `outside_joints clock::command: most, limbs, steps`; `joint_modes read: most, limbs, steps`;
  `motion stop_counted: work, ready, nearly,
  open, free, least`.

### Promise: no memory while following

An `update` that follows a motion asks the system for no memory, for one joint and for several, also after a change of the cycle
time and on a way back. Neither do `sample`, `duration` and `jerk`. All other questions of chapter 8 do, so they are
not for a control cycle, and so do an `update` that plans, `plan`, `replan` and `stop`.

**The first call of a thread is an exception, whichever it is:** it maps a stack of 8 MiB, and the process ends if there is no
memory for it. This also counts for a controller that was copied or handed to another thread. So let the thread of the loop make
one call before the loop starts.

- **Tested, not proved.**

### Example

A controller is copied after cycle 100, as plain bytes. Both copies get the same 50 inputs, one of them on another thread and a
day later. As long as the inputs change nothing, their 50 answers are equal bit for bit, and that is proved. If the target changes
on the way, they are equal as well, and that is tested.

## 11. All tolerances

This is the only place with the numbers. Every row holds for every input that its motions have; rounding is included. Limits and
errors in the columns:

- **over `a_max`**, **over `v_max`**: the share of the limit by which `|a|` or `|v|` may pass it at any instant.
- **duration**: by how much `T` may miss the least time `T*`. `ε` stands for: at most `2⁻³⁸·T* + 2⁻⁴⁰ s` longer, and shorter only as far as
  the errors at the end allow.
- **end**: by how much acceleration, velocity and position may miss the target when the phases end. After the end the joint goes on from `pe` (chapter 3).

"0" means exact, "–" that there is nothing to say: the limit or the quantity is not part of the problem, or a row next to it
has the bound.

| Motions | over `a_max` | over `v_max` | duration | end: `a` | end: `v` | end: `p` |
|---|---|---|---|---|---|---|
| **One joint**, every motion of `plan` within the limits as given | `10⁻¹²` | `10⁻¹²` | – | – | – | – |
| every motion of `plan`, and every commanded state | `2·10⁻¹²` | `2·10⁻¹²` | – | – | – | – |
| by velocity, no jerk limit | 0 | – | `2u·T* + η` | – | `2u·Δv + η·a_max` | – |
| by velocity, jerk limit | `8u` of `A`; if `af = 0`: 0 | – | `2⁻³⁹·T + k/(2·j_max)` longer; if `af = 0`: 0, never longer | `8u·s` | `k·T + r + 8u·s·T` | – |
| the same, if `af = 0` | – | – | – | `4u·s` | `16u·s·T` | – |
| by position, no jerk limit | 0 | `8u` of `V` | `2⁻³⁹·T + k/(2·a_max)` longer; shorter as for `ε` | – | `8u·s` | `w + k·T + r + 8u·s·T` |
| by position, jerk limit | 0 of `A` | `2⁻⁴³` of `V` | `ε` | 0 | `k` | `w + k·T + r` |
| with a speed limit alone | – | 0 of `V` | `2u·T* + η` | – | the speed jumps | `2u·D + η·V` |
| with a zero limit | – | – | `2u·T* + η` | 0 | `\|a0\|·(2u·T + η)` | `(\|v0\| + \|vf\|)·(2u·T + η)` |
| **The start:** a small excess that is accepted | `10⁻¹²` | `10⁻¹²` | – | – | – | – |
| limits raised for *a start next to a jump* (the jerk limit too) | `2⁻⁴²` | `2⁻⁴²` | – | – | – | – |
| **The way back**; at its end: the step to the main part | `2⁻¹⁸` | `2⁻¹⁸` | `2u·T_r + 2η` | `2⁻¹⁸·a_max` | `2⁻¹⁸·v_max`; by velocity `2u·\|v\| + η` | `2u·\|p\| + η` |
| the same for a joint that follows on a line | – | – | – | `2⁻²⁰·a_max` | `2⁻²⁰·v_max` | – |
| **`plan_axes`** | `5u` | `5u` | the slowest joint as *by position, jerk limit*; the others `2⁻⁴⁰` of it | 0 | 0 | `24u·D + 2⁻¹⁰³⁴` |
| **A group**, by position, jerk limit | `2·10⁻¹²` | `2·10⁻¹²` | `ε` | 0 | `k` | `w + k·T + r` |
| a group, by velocity, jerk limit | `2·10⁻¹²` | – | `ε` | 0 | `k·T + r + 8u·s·T` | – |
| a group, by position, no jerk limit | `2·10⁻¹²` | `2·10⁻¹²` | `ε` | – | 0 | `w + k·T + r + 8u·s·T` |
| a group, by velocity, no jerk limit | `2·10⁻¹²` | – | one binary64 number | – | `g·T` | – |
| a group, by position, limits per direction | `2·10⁻¹²·W`, not a share | `2·10⁻¹¹·V`, not a share | `ε` | 0 | `k` | `w + k·T + r` |
| a group, by velocity, limits per direction | `2·10⁻¹²·W`, not a share | – | `ε` | 0 | `k·T + r + 8u·s·T` | – |
| a group, with a speed limit alone | – | 0 of `V` | one binary64 number | – | the speed jumps | one rounding step of the speed, times `T` |
| a group, with a zero limit, exactly at `T₀` | – | – | the first binary64 number that is not before `T₀` | 0 | `\|a\|·(T − T₀)` | `\|vf\|·(T − T₀) + ½·\|a\|·(T − T₀)²` |
| who is **on a line**: each number, next to the reference times the ratio | – | – | – | `10⁻¹²·\|a\|` | `10⁻¹²·\|v\|` | `10⁻¹⁰` of the way and `2⁻⁵⁰` of the positions |
| **A stop** from within the limits | 0 | 0 | `ε` | `22u·a_max + 2η·max(1, a_max)` | `75u·v_max + 2η·max(1, v_max)` | – |
| the same, next to its own size | – | – | – | `12u·(\|a0\| + \|a₁\|) + 2η·j_max` | `75u·(\|v0\| + a0²/(2·j_max)) + 2η` | – |
| the same, with a jerk limit and `a_max = ∞` | – | – | `ε` | `4u·(\|a0\| + \|a₁\| + 2·10⁻⁶)` | `8u·(\|a0\| + \|a₁\| + 2·10⁻⁶)·T` | – |
| **`pf` counts as reached at the end with `w = 0`**, for `first_time_at`: `plan_axes` | – | – | – | – | – | `25u·D + 2⁻¹⁰³⁴`; if `T = 0`, `25u·D` |
| without a jerk limit | – | – | – | – | – | always |
| with a jerk limit, and `a_max` or `j_max` 0 | – | – | – | – | – | `16u·s·T` |
| otherwise, with a jerk limit | – | – | – | – | – | always, as far as the end may miss it |
| **Limits per direction** (chapter 9) from the end of any way back, for `plan`, `stop` and every commanded state | `2·10⁻¹²·W`, not a share | `2·10⁻¹¹·V`, not a share; a stop from any state: – | – | – | – | – |
| one joint, by position | 0 | `2⁻⁴³·V`, not a share | `ε` | 0 | `k` | `w + k·T + r` |
| one joint, by velocity | `8u·W`, not a share; if `af = 0`: 0 | – | as with equal limits | `8u·s` | `k·T + r + 8u·s·T` | – |

**The letters.** `u = 2⁻⁵³` and `η = 2⁻¹⁰⁷⁴`, `T` is the duration, `V` and `A` are the limits that count (chapter 2), `D = |pf −
p0|` and `Δv = |vf − v0|`, exactly.

- `w` is the [position tolerance](#the-tolerance). For a zero limit or a speed limit alone the position errors in the table are for a moving joint.
  A joint held at rest can be up to `w` from its target.
- `k` is a share of the limit that counts, and `r` is the rounding of the positions. By position `k` is `2⁻⁴³·V` with a jerk limit and `2⁻⁴⁸·V` without one, and `r` is
  `2⁻⁴⁹·(|p0| + |pf|)`, or 0 if the start and the target are at rest. By velocity with a jerk limit `k` is `2⁻⁴⁸` of `A`, or of `W`, and `r` is `2⁻⁴⁹·(|v0| + |vf|)`, or 0 if `a0`
  and `af` are 0. `2⁻⁴⁸` is larger by at most a part of `2⁻⁴⁰` of itself, and `r` holds up to its rounding there. Under limits raised by a hair the raised ones count.
- On a line, with a jerk limit in position control, `V` in `k` is that of the
  line (chapter 5) times the joint's ratio, so never more than the joint's own, but a joint without a speed limit has one there if another joint
  on the line does.
- Where `v_max` or `a_max` is missing there is no `V` or `A`, and a bound with it says nothing: that of the row *next to its own size* is left. Only `k` has a number
  in place of a missing `V`, which refuses no request. With a jerk limit it is `10⁻⁶`, or at most a hair more than the larger of two speeds. The one is the greatest that a motion with the same speeds and accelerations at its ends
  can reach in 8 times the duration. The other is 32 times `|v| + a²/(2J)`, with the larger speed and the larger acceleration of the two ends: next to a jump of the least time the short way takes
  far less time than one that turns round, and with a number for the short way alone neither of them would count. Example: from rest to rest over 1 m with 1 m/s² and 10 m/s³, 2.1 s, the end is off by at most 2.1 pm. A motion that starts and ends at 1 m/s without
  acceleration may miss that speed by 3.7 pm/s however short it is.
- By position without a jerk limit and without a speed limit `V` is a number that the library takes for it, above all speeds that this motion could reach in its time. That it is at most
  `16·(|v0| + |vf| + a_max·T) + 10⁻⁶` is tested and not proved.
- `s` is the largest speed of this motion where two of its phases meet and at the target; in velocity control the largest
  acceleration. For `first_time_at` and in a group it is the greatest speed of the motion, or
  by velocity the greatest acceleration.
- `a₁` is the acceleration at the end of the first phase of a stop.
- `g` is at most `2u` times the largest change from the start of the acceleration (velocity control) or of the speed (position
  control), so at most `4u` of the limit; without a jerk limit in velocity control at most `2u` times the largest acceleration.
- `W` is the larger of `a_max` and `|a_min|`; with limits per direction `V` is the larger of `v_max` and `|v_min|`.

**In usual units.** A joint goes 1 m from rest to rest at up to 1 m/s, with a jerk limit, and takes about 3 s. The limits may be passed by
1 pm/s, the end may be off by 0.4 pm, and the motion may take 12 ps longer than the shortest one.

**What the rows leave out.**

- The jerk limit is exact, but where limits are raised: there the acceleration changes by at most `j_max·(1 + 10⁻¹²)` a second. For a
  motion that a controller follows with other joints, that is what is proved, raised or not.
- In a group a way that is rounded (chapter 5, *no shorter common duration*) counts as rounded for the error of the position too. "One
  binary64 number" means that every common duration that is possible is larger than the binary64 number just before `T`.
- Terms for underflow: every phase time and every peak of the acceleration may be off by `η` more.
- A very short motion is planned in a unit of time below its duration, one in motion at an end only where it finds none in seconds
  and then in one of at most `2⁻²⁰ s`, and one next to 7000 s in units of 2 s. The numbers `10⁻⁶` and `10⁹` in the letters count in that unit.
- What is below `10⁻⁶⁰` and counts as 0 (chapter 2).
- For a line, a number may also be off by what the reference does in `10⁻¹² s`, times the ratio.
- The rows of a stop are for equal limits. Under limits per direction it has the last row, *one joint, by velocity*, for its end. An
  acceleration that is past its limit by at most `10⁻¹²` of the larger of the two counts as the limit there.
- A stop from outside the limits it is given has the rows of velocity control, and of the way back.
- On the way back each share applies to the magnitude of the limit on that side, with the exceptions for the starting
  state in chapter 4. With limits per direction read `W` and `V` for `a_max` and `v_max` in the bounds on the step
  between parts. For acceleration in [−2, 1] a return from −3 at jerk 2 reaches −2 in 0.5 s with zero acceleration step.
- A sample, a duration and each answer to a question is the exact number, rounded once. The direction is in chapter 8.

- **Contract:** those of the promises in the chapters named. For the kinds of `plan`: `motion plan: planned` (`Smooth`,
  `Plainly`, `Formed`, `Ramped`, `Leapt`, `Held`, `Sided`) for the end and the duration, and `motion plan: safe` for the limits.

## 12. What is not proved

A promise that is not in this list has a proof behind it, named under its heading.

**What the promises do not say**

- Nothing limits the position. The library knows no position limits, no obstacles and no waypoints.
- Nothing is said about the position across a change of the input, about where a stop ends, or about a measured state that is
  passed in every cycle.
- Of a motion with a way back only each part is the shortest, the way back in the sense of chapter 4, and not the whole. The same
  holds for a group that waits for one.
- No time in seconds is promised for any call, and no bound on the work of a call that plans.
- Where an error lists more than one cause, which joint is named is proved only where the promise says "first".
- For joints from rest to rest (`plan_axes`), nothing says that a faster joint spends the common duration well. A joint with a
  move of 0 m takes 0 s. Without `line` each other joint takes the phases of its own fastest move, and for a faster one every
  phase time is stretched by the same factor and then rounded by itself, so the durations
  agree as [promised](#promise-arriving-together) and not bit for bit. With `line` the joints that move have the same
  phase times (`motion plan_axes: planned`, `On-line`). No other aim is stated for it.

**What is tested and not proved**

- That changed floating-point settings are noticed (chapter 2).
- That the planner always finds an answer where one exists (chapter 2), but for the kinds that chapter 2
  names, and how rarely a new plan on the way to a target in motion takes a
  detour because of a rounding error of the start (chapter 3). Both are tested with fixed limits.
- That the rounded states of a motion with raised limits are accepted again as a start (chapter 3).
- That the joints of a line are on it at every instant of a way back (chapter 4).
- For several joints over a whole loop: that with whole cycles every motion of a group ends in its planned cycle, and that a joint
  of a group keeps its motion while joints outside of the group change. Each single cycle is proved (chapter 6).
- That `first_time_at` finds the target position at the end, for the kinds of motion that chapter 8 names.
- Equal bits of the calls that plan, but for a change of the speed (chapter 10), and that equal limits given as `v_min` and `a_min` change none
  (chapter 9).
- That a cycle which follows a motion asks for no memory, after the first call of its thread (chapter 10).
- That a stop which comes while an `update` of the Python loop runs is kept (chapter 7).

**What is argued and not checked**

- That without an acceleration and a jerk limit `Unbounded` input has no fastest motion (chapter 2).
- That the search for a common time after ways back needs at most `17·n + 1` rounds for `n` joints, none of them in position control
  with limits per direction. That it ends is proved, for those too.
- That each step of the exact arithmetic is counted in the bounds of chapter 10, and that nothing jumps before the end of a motion
  (chapter 3): both are read from the definitions.
- How the statements in Lean and the contracts belong together. The two are proved by different tools, and no tool compares them.
  Where a least time is in a contract, it is proved there again, about the real numbers of that logic.

**What has to be trusted**

- The proof checkers, the compiler, and the model of the processor that the proofs use.
- The step that turns the proved source into the shared library, the C and C++ headers, and the Python and Rust interfaces.
- The pointers and lengths that a caller hands in, that calls on one controller do not overlap, that no call comes from a signal
  handler, and the other [rules for callers](../docs/install.md#platform-limits).
- A processor with fused multiply-add (`x86-64-v3`), and the usual floating-point settings for as long as a call takes. The first
  is not checked, the second only at the start of a call.

[docs/trust.md](../docs/trust.md) explains these, and says what is recorded so that a change is noticed.
