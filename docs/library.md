# Using the library

[`rattle/motion`](../rattle/motion/) is one library over the proved solvers. For one joint, `plan` a motion, then
`sample` it at any time. For several joints from rest to rest, see [below](#several-joints). It picks the solver that fits the input. A state is (position, velocity, acceleration).
Leave out `j_max` for no jerk limit, or pass `control="velocity"` to reach a target velocity instead. Inputs with no
answer raise `motion.InvalidInput`, which says [what is wrong](#why-an-input-is-refused), or `motion.TrajectoryDuration`
(in C, a status code).

## Install it

[Installing the library](install.md) covers the packaged shared library, header and Python wheel, which need no
Rattle, and their platform limits.

## Build it

Build the shared library once, on x86-64 Linux or emulated. It needs the Rattle compiler
([reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It)).

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
    //motion //controller //ffi:motion_ffi //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
```

## Call it

The same move in [Python](../examples/library/move.py), [C++](../examples/library/move.cpp) and
[Rust](../examples/library/move.rs), and the same control loop in [Python](../examples/library/loop.py),
[C++](../examples/library/loop.cpp) and [Rust](../examples/library/loop.rs). There is one for several joints too
([Python](../examples/library/joints.py), [C++](../examples/library/joints.cpp), [Rust](../examples/library/joints.rs)). This builds and runs them all and checks
that the three languages print the same numbers, as CI does:

```sh
docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
```

- **Python:** the package in [`python/motion/`](../python/motion/__init__.py). It loads `MOTION_LIBRARY`, or
  `build/libmotion.so`. For your own script:
  `docker compose run --rm -e PYTHONPATH=python rattle python3 your_script.py`.
- **C++:** include [`include/motion.hpp`](../include/motion.hpp), see [below](#from-c).
- **C:** include [`include/motion.h`](../include/motion.h), or
  [`include/motion_controller.h`](../include/motion_controller.h) for the control loop, or
  [`include/motion_joints_controller.h`](../include/motion_joints_controller.h) for that of several joints, and link the shared library.
- **Rust:** the same C interface, with its structs and functions declared by hand, as the example does. Code written
  in Rattle depends on `//motion`, `//controller` or `//joint_loop` instead.

## From C++

[`motion.hpp`](../include/motion.hpp) is one header for C++17 and later over the C functions: `motion::x` calls `motion_x`, and
needs only the standard library. One joint, then a control loop for several:

```cpp
const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};  // control, current, target, limits
const motion::Trajectory move = motion::plan(input).value();
std::printf("%g s, at 0.5 s: %g m\n", move.duration().value(), move.sample(0.5).value().p);

const std::vector<double> zero(3), v_max(3, 1.0), a_max(3, 4.0), j_max(3, 30.0), target{0.8, -0.3, 0.2};
std::vector<double> position(3), velocity(3), acceleration(3);
motion::Joints joints(3);
joints.limits(v_max, a_max, j_max).target(target, zero, zero);
motion::JointsController controller = motion::JointsController::create(0.001).value();
for (bool finished = false; !finished;) {
    joints.current(position, velocity, acceleration);
    const motion::JointsOutput output = controller.update(joints).value();
    output.states(position, velocity, acceleration).value();  // command these
    finished = output.finished;
}
```

- **Errors:** what can fail returns a `motion::Result`. Ask it for `ok()`, `error()` and `joint()`, which throws nothing, or call
  `value()`, which throws `motion::Exception` if there is none. `motion::check(input)` has [the reason](#why-an-input-is-refused).
- **Joints:** their number is known when the program runs. The numbers come from and go to any container with `size()` and
  `[]`: `std::vector`, `std::array`, an Eigen vector. Containers of different sizes, or for more than 32 joints, are refused as `invalid_input`.
- **Other structs** are those of C, with the constants `MOTION_...`. `motion::Replanner` is `motion_replan` with its memory.
- **Allocation:** the header takes no memory from the heap in a control cycle: a test counts the calls of `malloc` and `new` in
  1500 cycles of the three loops, with new targets and stops. The library has an allocator of its own, which
  [some calls use](determinism-and-running-time.md) and which the test does not see.
- **It is not proved.** [Tests](../tests/motion_hpp.cpp) compare it with the C calls bit for bit.

[`joints_hpp.cpp`](../examples/library/joints_hpp.cpp) is the loop above with a stop. To link it with CMake or pkg-config, see
[Installing the library](install.md#cmake-and-pkg-config).

## Why an input is refused

`motion.check` takes the arguments of `plan` and names the first rule that they break, with the value concerned, or
returns `None`. `motion.check_axes` does the same for `plan_axes` and names the joint too. An `InvalidInput` says the
same, and holds it as `error.reason`:

```python
fast = dict(current=(0, 1.9, 2), target=(1, 0, 0), v_max=2, a_max=5, j_max=10)
motion.check(**fast).text   # 'no stop is possible within the limits from the current velocity and acceleration'
motion.plan(**fast)         # raises InvalidInput: the same text, and 1.9
```

In C, `motion_check` and `motion_check_axes` fill in a `motion_reason`: the rule as a number (`MOTION_RULE_...`, 0 for
an accepted input), the joint, the value and a text. The rules and their order are in the
[spec](../spec/library-and-online-loop.md#reasons-jerk-and-own-times). An error for an argument of the wrong shape or type
comes from the Python layer itself, and has no `reason`.

In `plan_joints` an `InvalidInput` has the reason of the joint that it names, if `plan` refuses that joint. It has none if the
joint is off, or if no single joint is named. There is no `check` for the whole list: ask `check` about one joint. In C, fill a
`motion_input` with the joint's control, states and limits.

It is proved that the rule is broken, that every rule before it holds, and that **there is a reason exactly when `plan`
(`plan_axes`) refuses the input as invalid**. A motion longer than 7000 s is not invalid, so it has none. The texts
are not covered by a proof, only that they end within their 96 bytes.

## The jerk at a time

`trajectory.jerk(t)` (in C, `motion_jerk`) is the jerk from the time `t` on, for one joint or any joint of
`plan_axes` or `plan_joints`:

- At a switch it is the jerk of the phase that begins there. From the end of the motion on it is 0.
- Without a jerk limit the acceleration jumps at the switches, and the jerk is 0 at every time.
- It is exact, not rounded: 0, or the jerk of the trajectory with its sign.

It is proved that right after `t` the exact acceleration changes by exactly this jerk times the time, and that its size
is at most `j_max` until the motion ends. No struct changed for it: `motion_state` still holds position, velocity and
acceleration, and so does the output of the controller, which has no jerk.

## Once per control cycle

A `Controller` holds one motion and gives out its next state in each cycle:

```python
controller = motion.Controller(cycle=0.001)
state = (0, 0, 0)
while True:
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=4, j_max=30)
    state = output.state        # command it, and pass it back
    if output.finished:
        break
```

- While the commanded state is passed back and nothing else changes, the same motion is followed. Any other change of
  the input plans again, from the state that is passed in.
- `controller.stop(v_max, a_max, j_max)` is the protective stop: from the next `update` on, the axis brakes to rest
  whatever the input says, until `controller.release()`. `motion.stop(state, ...)` gives the same stop as a trajectory.
  During a stop the arguments of `update` are not read, so they may be anything, `None` or a null pointer included.
- `stop` and `release` may be called from any thread, also during an `update`: the Python controllers have a lock. The C functions have none, and there **calls on one
  controller must not overlap**: an `update` writes the whole controller back at its end, so a stop from another thread during it would be lost. In C, set an atomic flag in
  that thread, and let the control loop call the stop:

  ```c
  static atomic_int stop_wanted;             /* any thread: atomic_store(&stop_wanted, 1); */

  /* once per cycle, in the one thread that calls the controller: */
  if (atomic_load(&stop_wanted) && motion_controller_stop(&controller, &limits) == MOTION_OK)
      atomic_store(&stop_wanted, 0);         /* refused: it is asked again in the next cycle, so handle that */
  motion_controller_update(&controller, &input, &output);
  ```

  Or hold one lock around every call on the controller. The same holds for the loop for several joints below.
- An error leaves the controller as it was. In particular a `stop` that raises does not stop. It raises for a limit
  out of range, `v_max` too.

This is software, not a safety function: it is not certified, and it only computes states. Nothing here checks that
the drive follows them.

## Several joints

`motion.plan_axes` (in C, `motion_plan_axes`) moves up to 32 joints from rest to rest, all in one duration up to
rounding, and returns one trajectory for each joint:

```python
joints = motion.plan_axes(start=[0, 0.5], target=[1, -0.2], v_max=[2, 2], a_max=[5, 5], j_max=[50, 50])
states = [joint.sample(0.1) for joint in joints]
```

Each joint takes its own way; `line=True` keeps them on the straight line between start and target. Every `j_max` has
to be finite. In Python, a joint that starts or arrives moving has its state in the place of the position, `(position, velocity, acceleration)`, as in `start=[(0, 0.3, 0), 0.5]`. That is a call of
`plan_joints` (below), which is also the function for it in C. A joint with nothing to move, or less than `2⁻¹⁰³³`, may stay still; its own `duration` is then 0, so take
the largest one.

`motion.shortest_times` (in C, `motion_shortest_times`) takes the same arguments without `line`, and gives the time that
each joint would need alone. The slowest joint sets the common duration, so this shows which one that is, and how much time
the others have to spare:

```python
motion.shortest_times(start=[0, 0.5], target=[1, -0.2], v_max=[2, 2], a_max=[5, 5], j_max=[50, 50])   # [1.0, 0.855], rounded
```

Each time is proved to be the least one within a relative `8·2⁻⁵²` and `2⁻¹⁰⁷⁴ s`, then rounded toward zero. That the
largest is the common duration is only tested, to a relative `10⁻¹²`. On a line the common duration can be longer.

[`reasons.py`](../examples/library/reasons.py) shows the reasons, the jerk and these times in one short script.

`motion.plan_joints` takes joints that each have a state, a target, limits, a control and a mode of their own:

```python
arm = motion.plan_joints([
    motion.Joint((0, 0, 0), (1, 0, 0), v_max=2, a_max=5, j_max=50),                         # arrives with the next one
    motion.Joint((0.5, 0, 0), (-0.2, 0, 0), v_max=2, a_max=5, j_max=50),
    motion.Joint((0, 0.3, 0), (0, 1, 0), 2, 5, 50, control="velocity", mode="independent"),
    motion.Joint((0.1, 0, 0), mode="off"),                                                  # only its state counts
])
```

| Mode | The joint |
|---|---|
| `"time"` | arrives together with the other joints of the group |
| `"time_if_necessary"` | takes its own fastest motion and waits, if it ends at rest; otherwise as `"time"` |
| `"line"` | stays with the group on the straight line from start to target |
| `"independent"` | takes its own fastest motion |
| `"off"` | is not planned, and goes on at its acceleration |

The group arrives together in the least time in which it can, also if its joints start or arrive moving, are controlled by velocity or have no jerk limit.
Several joints with `"line"` stay on it also if they start or arrive moving, as after a replan on the way. For that their speeds, accelerations and ways have to be in one ratio, up to
rounding; otherwise, or if the limits of all together leave no motion, the error is `motion.NoLine`. No joint is ever sent off a line that was asked for. If a joint ends with an
acceleration and would pass its speed limit before the last joint ends, the error is `motion.SpeedLimit`. An error's `joint` is the place of a joint that
caused it, from 0 on, or `None` if only the group as a whole did. The
[spec](../spec/many-axes-modes.md#the-first-version) has the exact rules.

Two settings are about the group. With `min_duration=2.0` it arrives at the first possible time that is not before 2 s, and with `cycle=0.004` after a whole
number of control cycles of 4 ms, which is `cycles` of the answer:

```python
arm = motion.plan_joints(joints, min_duration=2.0, cycle=0.004)
arm.cycles            # at least 500
arm[0].sample(0.1)    # as for any other motion

for k in range(1, arm.cycles + 1):
    t = k * 0.004 if k < arm.cycles else arm[0].duration
    states = [joint.sample(t) for joint in arm]
```

The duration is the whole number of cycles rounded up to a binary64 number, so it can be one rounding step more than `cycles * cycle` in Python or C. The count
decides when the motion is over, as in the loop above. `while k * cycle < duration` runs one cycle more for about half of all numbers.
`cycles` is 0 for a group that is at its targets at once, and `None` without `cycle` or a group; in C both are 0.

In C the motions of `motion_plan_joints` are read with `motion_move_sample` and `motion_move_duration`. The jerk of a joint in a group that moves is not available.

### Once per control cycle

A `JointController` does for such a list of joints what `Controller` does for one:

```python
controller = motion.JointController(cycle=0.001)
while True:
    output = controller.update(arm)
    # command output.joints[i].state, and pass each one back:
    arm = [joint._replace(current=one.state) for joint, one in zip(arm, output.joints)]
    if output.finished:
        break
```

- A joint that is passed back unchanged keeps its motion, also while others are planned again. So one joint can follow a target that moves in
  every cycle, and the others still arrive on time. The joints that arrive together are the exception: if one of them changes, all of them are planned again.
- With another number of joints than in the cycle before, every joint is planned again.
- Such a group can get a new target while it moves: it is planned from the commanded states and arrives together. With `"line"` that raises `motion.NoLine` if no straight line
  leads there from these states. Such a plan took about 0.5 ms for 6 joints and 6 ms for 32 ([measured](../rattle/joint_loop/NOTES.md#time-per-call)), so it can be longer than a cycle. The old motions go on if the old joints are passed again.
- **A target in motion can be reached much later after a new plan on the way.** A commanded state is rounded, and can miss by a hair the only motion that is as fast. In
  15,000 new plans each this was so for 3% of single joints and 1.8% of groups of three, at worst by minutes. With targets at rest none was more than 0.07 ms later. So
  change a joint only when it has a new target ([spec](../spec/group-motion.md#a-group-with-joints-on-a-line)).
- The settings `min_duration` and `cycle` of `plan_joints` do not exist here: the loop asks for the least time. In C a value other than 0 is refused.
- `controller.stop([(v_max, a_max, j_max), ...])`, one entry for each joint, brakes every joint to rest by itself, also those that are off and
  a group in motion, whatever `update` gets, until `controller.release()`. The joints do not come to rest at the same time, and leave a line.
- A joint that is off counts as finished from the first cycle on, also while it goes on moving. So the loop above, which ends when `output.finished` is true, can end with
  such a joint in motion.
- An error leaves the controller as it was, and its `joint` says which joint caused it. A `stop` that raises stops **no** joint.

The [spec](../spec/many-axes-loop.md) has the exact rules.

## What is proved

For every motion that `plan` returns (the `safe` contract of
[`plan`](../rattle/motion/src/plan.rt), spelled out in [`specs.Safe`](../rattle/motion/specs/Lib.antt)), for every time
and for what `sample` returns, rounding included:

- `|a| ≤ a_max` and, in position control, `|v| ≤ v_max`, both with `2·10⁻¹²` of relative room. The velocity bound
  holds until the motion ends; after that the target acceleration is held, so a non-zero `af` carries the velocity on.
- With a jerk limit, the exact acceleration changes no faster than `j_max` until the motion ends.
- The motion ends on the target within the tolerance of the solver that answered. From then on, for `t > 0`, `sample`
  returns the target acceleration; if that is zero, the target velocity; and at rest, in position control, the
  target position.

`plan` answers as the solver for that input does, under that solver's proved contract. So the motion is also proved to be
the fastest, within [that solver's bound](verified-code.md#how-close-to-the-least-time), with one exception. If the
starting state is slightly past `v_max` or `a_max` (by at most `10⁻¹²` relative), `plan` raises that limit before
solving (`Relaxed`, and `Settled` for the settled speed under a jerk limit, in
[`specs`](../rattle/motion/specs/Lib.antt)), so optimality is proved under the raised limit, not the caller's original
one.
`sample` returns the exact state of the planned phases, rounded toward zero.

A loop that plans in every cycle calls [`replan`](../rattle/motion/src/replan.rt) (`motion_replan` in C). With `plan` alone it may
never reach a target that moves. `replan` keeps the rest of the motion held unless a new one is strictly shorter. It is proved
([`Arrives`](../rattle/motion/proofs/Arrives.antt)) that then the time left goes down by at least one cycle in every cycle, so that
the motion ends, for a caller that passes the commanded state back and keeps the target and the limits. The motion followed is in
every cycle one that `plan` promises for that target, with its bounds on the end. The motion is held together with the input it was planned for
(`motion_held` in C, the `Trajectory` itself in Python), so a changed target or limit always gives a new motion or an error. It is proved
that a kept rest stays within the limits of the input that is passed. The rest is only kept if the state passed in is the
sample of the held motion at the double `count * cycle`: a wrong count or another cycle time gives a
new motion from that state, not a jump. `cycle` has to be the nominal, constant period: after one change of it 14 of 691 test moves to a moving
target took a detour, and with a measured period in every cycle 229 of the 691 did not arrive in 5 times their first duration
([spec](../spec/library-and-online-loop.md#planning-again-in-every-cycle)).

For the controller it is proved when it plans, that an unchanged input gives the samples of one motion at the exact
times `k·cycle`, that `finished` is exact, that errors change nothing, and that every commanded state keeps the bounds
above. A stop from a state within the limits keeps `a_max` and `v_max` exactly. The
[spec](../spec/library-and-online-loop.md#the-controller) has the details and what is left open.

Not covered: there is no position limit, nothing is stated across a change of the input, and the jerk limit is not
stated for the differences of rounded samples. The tests check the limits and the end state at about a hundred times
of each motion they plan, and a test is not a proof. The
[spec](../spec/library-and-online-loop.md#the-first-version) lists what differs from the full library design.

For several joints, [`specs.Axes.Planned`](../rattle/motion/specs/Axes.antt) says the same of every joint, for every
time and sample: `|v|` and `|a|` within their limits with `5·2⁻⁵³` of relative room, the jerk limit, the end on the
target within `1.2e-8 + 2⁻⁴⁷ D` for the longest distance `D` and within `24·2⁻⁵³ |d| + 2⁻¹⁰³⁴` for the joint's own
distance `d`, and the target held from then on. The profiles are those
of [`multi_axis`](../rattle/multi_axis/NOTES.md#what-is-proved), with its proof of the least time, for the distances
`target - start` rounded to binary64. That proof is about these rounded distances, not the exact ones. The C function's
contract, [`AxesCall`](../rattle/ffi/specs/Axes.antt), says that it gives this answer for the first `count` joints,
and zeros after them.

For joints with modes, [`specs.Planned`](../rattle/joint_modes/specs/Lib.antt) says that each has the motion that `plan`,
`plan_axes` or [`group_motion`](../rattle/group_motion/NOTES.md) promises, or goes on as it is if it is off, and when each error is given. `specs.Bounded` says that every joint
controlled by position keeps its speed limit, with `2·10⁻¹²` of relative room, until the last one ends
([notes](../rattle/joint_modes/NOTES.md)).

For the loop of several joints it is proved which joints are planned in a cycle, that every other one keeps its motion and so ends on time, that a caller who passes the
commanded states back gets the samples of one plan, that every commanded state of a joint that is not off keeps the limits as above, also between motions that were planned at different times, that an error changes nothing, and that a stop from states within
the limits keeps every joint's `a_max` and `v_max` exactly ([notes](../rattle/joint_loop/NOTES.md#what-is-proved)).

## What is missing

- **No position limits, collision checks or waypoints.** With several joints, nothing but `line=True` says where they go on
  the way.
- **The control loop for several joints does not shorten a motion that a joint keeps.** `replan` is for one joint. Nothing is proved about the position from one
  motion to the next when the input changes. A group on a line gets no new target off that line while it moves (`motion.NoLine`), and a stop brakes each joint by itself, not along the path.
- **Two things about a motion that a joint shares with a group that moves:** its jerk is not available, and the size of the exact numbers that sampling it takes has no proved bound.
- **A state past a limit is refused**, apart from the relative `10⁻¹²` above. The solver for the way back,
  [`recovery`](../rattle/recovery/NOTES.md), is proved and not in the library yet.
- **A long way round for a target a rounding error off.** `plan` answers with the least motion for the target exactly as given, and the least
  time jumps at some targets. Where it jumps at the end of the direct motion, `plan` may answer with that short motion. At one
  other place it does not. In position control with a finite jerk limit, two motions with one ramp each way can join the end states. Next to the end of the slower
  one a target can need a detour: in tests 2,515 of 12,000 targets within two units in the last place, up to **283 times as long** as that motion.
  - *Which inputs:* the start and target accelerations are both nonzero with the same sign, and the speed changes little between them (if
    `a_max` is not reached: `|a0² − af²| / 2 ≤ |vf − v0| · j_max ≤ (a0² + af²) / 2`). The target position is the end of that motion to a rounding
    error, for example one computed from the caller's own ramps. It never happens with an acceleration of 0 at either end.
  - *What to do:* check the duration of a plan for such a target, and plan to the end that the caller's own motion has, a step nearer.
  - Ruckig returns the short motion for 2,028 of the 2,515
    ([comparison](ruckig-comparison.md#where-the-binaries-are-worse), [spec](../spec/position-jerk-general-1dof.md#near-a-jump-of-t)).
- **The limits are the same in both directions.** The mathematics for limits per direction is proved in Lean
  ([spec](../spec/limits-and-durations.md)).
- **Every limit but the jerk limit has to be usual.** A joint without a speed or acceleration limit, or with a limit of zero, is
  solved by [`unlimited`](../rattle/unlimited/NOTES.md), which is proved and not in the library yet. It does not take every combination either
  ([which ones](verified-code.md)).
- **Some states and targets close to the speed limit are refused** although a motion exists
  ([which ones](install.md#inputs-and-results)). Velocity control has no speed limit.
- **Where a motion ends is bounded more loosely than how long it takes.** The [allowance](verified-code.md#how-close-to-the-target)
  follows the size of the motion. It can exceed a very small distance if the joint is moving at the start or the end.
- **No running time is proved.** On a cloud machine `plan` for one joint takes 0.04 to 10 µs on average by kind of motion,
  and `sample` 0.5 to 0.9 µs ([measurements](benchmark.md#the-librarys-sample-before-and-after)).

## What no proof covers

Using the library adds things that you have to trust on top of the [proofs](trust.md):

- the step that makes `libmotion.so` (`rattle_join`): it compiles the proved crates again, as one and optimized, and the
  compiler says of that machine code that no theorem covers it. The proofs are about the source and its contracts
- the hand-written headers ([`motion.h`](../include/motion.h),
  [`motion_controller.h`](../include/motion_controller.h),
  [`motion_joints_controller.h`](../include/motion_joints_controller.h)), the C++ header
  [`motion.hpp`](../include/motion.hpp), the [Python wrapper](../python/motion/), and the Rust
  declarations that a Rust caller writes
- the pointers and structs that a caller passes in: the contracts of the [C functions](../rattle/ffi/src/) say that
  each gives the library's answer, but take it as given that the pointers keep to the rules at the top of the header
- a program's proof verdict: `motion` and `ffi` are libraries whose theorems are checked, and no program's verdict
  covers them
- the caller's floating-point environment, which must stay the default one (round to nearest, subnormals kept, no
  traps), and a processor with fused multiply-add ([platform limits](install.md#platform-limits))

The whole list is in [What you have to trust](trust.md).
