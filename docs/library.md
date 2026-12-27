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

Build the shared library once, on x86-64 Linux or emulated. It needs Rattle's sources and compiler, which the
first command downloads into `build/rattle-src` ([what it trusts](reproduce.md#the-rattle-binaries)).

```sh
tools/fetch_rattle.sh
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
  [`include/motion_joints_controller.h`](../include/motion_joints_controller.h) for that of several joints, or
  [`include/motion_queries.h`](../include/motion_queries.h) for [questions about a motion](#how-far-a-motion-goes-and-when-it-is-at-a-position), and link the shared library.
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
motion::JointsController controller = motion::JointsController::create(0.001, 3).value();
for (bool finished = false; !finished;) {
    joints.current(position, velocity, acceleration);
    const motion::JointsOutput output = controller.update(joints).value();
    output.states(position, velocity, acceleration).value();  // command these
    finished = output.finished;
}
```

- **Errors:** what can fail returns a `motion::Result`. Ask it for `ok()`, `error()` and `joint()`, which throws nothing, or call
  `value()`, which throws `motion::Exception` if there is none. `motion::check(input)` has [the reason](#why-an-input-is-refused).
- **Durations:** `controller.update(input, {min_duration, whole_cycles})` has [the timing](#once-per-control-cycle) of one joint; for several joints it is in
  `joints.min_duration` and `joints.cycle`. Both controllers have `set_cycle(seconds)`.
- **Joints:** their number is known when the program runs. The numbers come from and go to any container with `size()` and
  `[]`: `std::vector`, `std::array`, an Eigen vector. Containers of different sizes are refused as `invalid_input`.
  `JointsController::create(cycle, joints)` takes the memory for this many joints. `update` with more is refused, and its output is a view into the controller, valid until the next successful `update`.
- **Questions about a motion** are methods of `motion::Trajectory` and `motion::Move`: `extrema()`, `first_time_at(position, after)`, `first_time_at_speed(speed, after)`
  and `phases()`, as [below](#how-far-a-motion-goes-and-when-it-is-at-a-position).
- **Other structs** are those of C, with the constants `MOTION_...`. `motion::Replanner` is `motion_replan` with its memory.
- **Allocation:** the header takes no memory from the heap in a control cycle: a test counts the calls of `malloc` and `new` in
  1500 cycles of the three loops, with new targets and stops. The library has an allocator of its own, which
  [some calls use](determinism-and-running-time.md) and which the test does not see.
- **It is not proved.** [Tests](../tests/motion_hpp.cpp) compare it with the C calls bit for bit.

[`joints_hpp.cpp`](../examples/library/joints_hpp.cpp) is the loop above with a stop. To link it with CMake or pkg-config, see
[Installing the library](install.md#cmake-and-pkg-config).

## Changed floating-point settings

The bounds are proved for the default settings of x86-64: round to nearest, subnormal numbers kept. Other code in the program can change them for its thread:
a program or a plugin built with `-ffast-math`, audio code that turns on flush-to-zero, a call of `fesetround`. **Every call looks at the settings first and refuses under wrong ones:**

| C, Rust | C++ | Python |
|---|---|---|
| `MOTION_FLOAT_SETTINGS`, 9 | `Error::float_settings`; `check` and `check_axes` have no error, so their `rule` is `motion::unanswered` | `motion.FloatSettings` |

- **Nothing changes:** the outputs, the controller and the motion held stay as they were, and the settings too. The library never sets them. Only the output `joint` of `motion_plan_joints`, `motion_joints_controller_update` and
  `motion_joints_controller_stop` is written, as in every call: it is `MOTION_NO_JOINT`.
- **What to do:** restore them with `fesetenv(FE_DFL_ENV)` or `_mm_setcsr(0x1f80)` in that thread and call again. Better, find what changed them: your own code computes with them too.
- **A refused `update` commands no new state, and a refused `stop` does not stop.** Handle this error like every other one of the loop.
- **The cost** is about 1 to 3 ns per call. In a control cycle that follows its motion, which took 1.25 µs on the same machine, that is below what can be measured.
- **Not noticed:** unmasked exceptions, as after `feenableexcept`. They end the program with a signal at the operation that raises one. A call that rounds a result raises "inexact", which is ordinary.

What is checked, tested and still assumed is in the [spec](../spec/motion.md#promise-changed-floating-point-settings-are-refused) and [here](trust.md#the-machine-that-runs-it).

## A joint without a limit, or with a limit of zero

For one joint each limit may also be infinite, which means that there is none, or zero, which means that the thing never changes. The answer is still the
fastest motion under the limits that are there.

```python
from math import inf
motion.plan((0, 0, 0), (1, 0, 0), v_max=inf, a_max=2, j_max=10)   # no speed limit
motion.plan((0, 0, 0), (1, 0, 0), v_max=1, a_max=inf, j_max=10)   # no acceleration limit
motion.plan((0, 0, 0), (1, 0, 0), v_max=1, a_max=inf)             # neither: 1 s at 1 m/s, the speed jumps
motion.plan((0, 1, 0), (5, 1, 0), v_max=1, a_max=0)               # goes on at its speed for 5 s
motion.plan((0, 0, 0), (1, 0, 0), v_max=0, a_max=1, j_max=1)      # raises NoMotion: the joint must not move
```

**With neither an acceleration nor a jerk limit the speed jumps.** The motion goes at the constant speed `v_max` straight to the target, in `|target - start| / v_max` seconds. Its position is continuous, and its speed is
within the limit. A sample at a jump gives the speed after it: at `t = 0` already that of the motion, not the joint's own, and from the end on the target's. The acceleration is 0 in between. The start speed
does not change this motion. Past `v_max` the joint is first brought back within it, as from any [start outside the limits](#a-start-outside-the-limits), in about `10⁻⁹ s` for each m/s past it. No drive can follow a jump, so give an acceleration limit for a motion that a machine has to follow.

Three errors belong to these limits, in C++ `no_motion`, `unbounded` and `limit_range`. An input whose limits are all in `[1e-6, 1e9)` never gets them.

| Python | C | Meaning |
|---|---|---|
| `NoMotion` | `MOTION_NO_MOTION` | A limit is zero, and no motion of any duration keeps to the limits. |
| `Unbounded` | `MOTION_UNBOUNDED` | Neither the acceleration nor the jerk is limited, and no speed limit gives a shortest time either: in position control because `v_max` is infinite too, in velocity control because it reads none. One can always be shorter. A joint in the target state gets 0 s, but in a group position control without any limit is `Unbounded` there too. |
| `LimitRange` | `MOTION_LIMIT_RANGE` | The fastest motion might need a speed or acceleration from 1e9 on where there is no limit; or a zero limit keeps a speed or acceleration that is not from 1e-6 to below 1e9. In a group such a joint in its target state, which alone gets 0 s, is `InvalidInput` instead, if its acceleration is not 0 and below 1e-6, or its speed or acceleration is from 1e9 on. |

With a zero limit whether there is a motion is decided exactly, without rounding. A target or a state that was computed with a rounding error can therefore be `NoMotion`.
While the target and the limits stay the same, a loop that calls `replan` with the rounded state of each cycle goes on with the motion that it has, and so does a controller.
A changed target is a new request: if it is `NoMotion`, both raise it, even if it differs only by a rounding error, and what is held stays as it was.
**In a loop for several joints, a new target of one joint plans its whole group again**, also a joint with a zero limit whose own request stays the same. From its rounded state that joint is then often `NoMotion`,
or the group `TrajectoryDuration`, and all joints go on with the motions that they have. Give such a joint the mode `independent` if the others get new targets on the way. The meaning of every combination is in the
[spec](../spec/motion.md#promise-a-missing-limit-is-no-limit).

## Limits for each direction

A joint can have other limits downwards than upwards: `v_min` and `a_min` are the limits in the negative direction, as negative numbers.

```python
# braking against gravity: up at 3 m/s², down at 1 m/s²
motion.plan((0, 0, 0), (1, 0, 0), v_max=1, a_max=3, j_max=20, a_min=-1)
```

- **Leave them out for the same limits in both directions.** `v_min=-v_max` and `a_min=-a_max` mean the same, and give the same bits. In C, C++ and Rust they are the last
  two fields of the limits, and there 0 means the same as the other direction. A struct declared by hand needs these two fields.
- **All limits have to be there:** where one differs, each has a size in `[1e-6, 1e9)`, `j_max` too. Infinity, 0 and no jerk limit are refused. Velocity control reads neither `v_max` nor `v_min`.
- **`plan`, `replan`, `check`, `stop`, both control loops and `plan_joints`** take them, from Python, C, C++ and Rust. The questions about a motion work as for every other one.
- **A start past a limit is refused.** There is no [way back](#a-start-outside-the-limits) into such limits yet: `motion.InvalidInput`. A line with such a joint on it has none either: if a joint with equal limits on it starts outside, or only the line does, the error is `motion.NoLine`. What a commanded state misses by rounding is accepted: a relative `10⁻¹²` of the larger of the two limits.
- **Joints that arrive together** can have them next to joints with equal ones, in every mode, with a minimum duration and with whole cycles. On a line each joint keeps its own limit whichever way it runs.
  `plan_axes` takes equal limits only. **Planning such a group takes longer:** for 2 to 4 joints 1.0 ms (median) and at most 4.4 ms, on a line 0.6 and 2.1 ms, against 0.13 and 0.07 ms with equal limits.
  Measured from Python with `tests/check_library_limits.py times`, 1,211 groups, on 4 cores of a cloud machine with an Intel Xeon at 2.3 GHz, 2026-12-26. A cycle that only follows the motion does not plan.

```python
# a lift with 3 m/s² upwards and 1 m/s² downwards, together with an axis that is the same both ways, in 2 s or more
motion.plan_joints([
    motion.Joint((0, 0, 0), (-1, 0, 0), v_max=1, a_max=3, j_max=20, a_min=-1),
    motion.Joint((0, 0, 0), (0.5, 0, 0), v_max=1, a_max=3, j_max=20),
], min_duration=2)
```

It is proved for every time and every sample, with `A` and `V` the larger of the two sizes: `a_min − 2·10⁻¹² A ≤ a ≤ a_max + 2·10⁻¹² A`, and in position control, until the motion ends, `v_min − 2·10⁻¹¹ V ≤ v ≤ v_max + 2·10⁻¹¹ V`.
The motion is the fastest one there is. A stop from a state from which a stop within all limits exists keeps `v_min` and `v_max` exactly. The [spec](../spec/motion.md#promise-the-library-takes-limits-per-direction) has the rules, and [one list](../spec/motion.md#what-is-refused-with-limits-per-direction) says what is refused and why.

## Why an input is refused

`motion.check` takes the arguments of `plan` and names the first rule that they break, with the value concerned, or
returns `None`. `motion.check_axes` does the same for `plan_axes` and names the joint too. An `InvalidInput` says the
same, and holds it as `error.reason`:

```python
fast = dict(current=(0, 0, 0), target=(1, 3, 0), v_max=2, a_max=5, j_max=10)
motion.check(**fast).text   # 'the target velocity is past the speed limit'
motion.plan(**fast)         # raises InvalidInput: the same text, and 3.0
```

In C, `motion_check` and `motion_check_axes` fill in a `motion_reason`: the rule as a number (`MOTION_RULE_...`, 0 for
an accepted input), the joint, the value and a text. The rules and their order are in the
[spec](../spec/motion.md#promise-the-reason-is-the-first-rule-broken). An error for an argument of the wrong shape or type
comes from the Python layer itself, and has no `reason`.

In `plan_joints` an `InvalidInput` has the reason of the joint that it names, if `plan` refuses that joint. It has none if the
joint is off, or if no single joint is named. There is no `check` for the whole list: ask `check` about one joint. In C, fill a
`motion_input` with the joint's control, states and limits.

It is proved that the rule is broken, that every rule before it holds, and that **there is a reason exactly when `plan`
(`plan_axes`) refuses the input as invalid**, but for the three rules about a start past a limit (17 to 19): `plan` [recovers from such a start](#a-start-outside-the-limits),
and `check` still names the rule, so a caller who wants to refuse such a start can ask it first. A motion longer than 7000 s is not invalid, so it has none. The texts
are not covered by a proof, only that they end within their 96 bytes.

## A start outside the limits

A measured state can be past a limit, and so can the present speed when a limit is lowered. `plan`, `replan` and `stop` then get back within the
limits and take the fastest motion from there. The way back is the fastest one that brings the acceleration within its limit at the full jerk and keeps it there, and lets the speed get no further past its limit than taking all of the start acceleration away at the full jerk does:

```python
motion.check((0, 2, 0), (5, 0, 0), v_max=1, a_max=1, j_max=10).text   # the current velocity is past the speed limit
slowing = motion.plan((0, 2, 0), (5, 0, 0), v_max=1, a_max=1, j_max=10)
slowing.recovery                                                      # 1.05 s, rounded up: until then the speed is past 1 m/s
```

- `recovery` (in C, `motion_recovery`) is 0 for a start within the limits. `sample`, `duration` and `jerk` read both parts as one motion. The duration of such a motion is
  rounded up, and not toward zero as every other, so that `recovery`, which is rounded up too, never exceeds it.
- Until then the jerk limit holds, the acceleration goes from that of the start to the limit in the direction that brings the joint back and at most `2⁻¹⁸` of the limit past it
  (from `(0, 2, 0)` that is to `-a_max`), and the speed rises above the start's only while an
  acceleration that has the same direction is taken away. From then on every limit holds.
- Each of the two parts is the fastest, the way back in [this sense](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind): in position control one that stays above `a_max` for longer could be shorter. Their sum need not be the least: a slower recovery can give a shorter whole. In position control with a jerk limit and a speed limit that is low for the acceleration limit
  (`a_max² > 4 j_max v_max`) the recovery is the fastest in this sense under the smaller acceleration limit `2 √(j_max v_max)`. Without `a_max` a finite number takes its place, so a faster one can exist.
- A start that is so far outside that a rounding step of binary64 is large against the limits is refused as invalid. That can be so from about `4·10⁸` on for the product of two factors:
  that of the acceleration past its limit, and that of the speed past `v_max`. A factor counts as 1 where the limit holds.
  - The speed is the one that has to come down. With a jerk limit that is the one that the joint reaches while its acceleration is taken away, `|v + a |a| / (2 j_max)|`.
  - In position control with a jerk limit the factor of the acceleration is against the smaller of `a_max` and `2 √(j_max v_max)`. In velocity control only the acceleration counts.
  - For example, with `v_max=1e-6`, `a_max=1e4` and `j_max=1e6` a start at speed 0 with 2600 m/s² is refused, though that is within `a_max`: the limit that counts is 2 m/s², and the speed reaches 3.4 m/s.
- The targets have to be within the limits as before. `Controller` and its `stop` take a start outside in the same way, so a limit can be lowered below the present speed while
  the loop runs.
- `plan_joints` and `JointController` do the same for each joint, and then the group arrives together in the least common time that is left to all. Each joint has its own `recovery`. `plan_axes` does the same where it is given states
  with a speed or an acceleration. In C, `motion_plan_axes` takes positions only, so its joints start at rest.
- **Several joints on a line stay on it** on the way back. They get back together, all with the same `recovery`, in the least time (in the sense above) in which the line can under the limits that hold for all of its joints, and go on along it. So a
  limit can be lowered below the present speed of a group on a line too. Their states have to be on one line, as for a start within the limits: `motion.NoLine` otherwise.
  - In position control with a jerk limit, where these limits have no `a_max`, or a low `v_max`, it is the least time with accelerations up to `2√(j_max v_max)`, as for one joint: 15.97 s instead of 6.3 s from 100 m/s to 1 m/s at `j_max = 10`.
  - A joint without a `j_max` takes the acceleration of the joint that leads times its ratio during the way back, so it can pass its own `a_max` then, also if it starts within its limits.
  - Pass a joint without a `j_max` with the acceleration that it has, in a single call and in a loop. Where the speeds are near 0 and neither the targets nor the ways tell its ratio, its acceleration does. Without it the answer can be `motion.NoLine`, or the ratio can be off.
  - The exception: a joint without a `j_max` that is exactly at its target, at rest, stands, whatever its acceleration is. It does not count, so the others go on along the line without it, and there is no error.
- `min_duration` and `whole_cycles` are about the whole motion, the way back included. The way back stays the same, and the time is added after it.
- With `v_max` or `a_max` infinite, only the other limit is got back to. (Velocity control does not read `v_max`, so there it does not count.) With a timing, or in a group that waits for a way back, such a joint gets `motion.LimitRange` only where
  a motion might need 1e9 or more to arrive sooner. With a limit of 0 there is no way back within it, and `plan` gives `motion.NoMotion`. Beside other joints that get back it is planned: the group arrives when that joint does, or gets
  `motion.TrajectoryDuration`.

The [spec](../spec/motion.md#4-starting-outside-the-limits) has the rules, and [the mathematics](math.md#the-way-back) the reasons.

## The jerk at a time

`trajectory.jerk(t)` (in C, `motion_jerk`, and `motion_move_jerk` for a joint of `motion_plan_joints`) is the jerk from the time `t` on,
for one joint or any joint of `plan_axes` or `plan_joints`:

- At a switch it is the jerk of the phase that begins there. From the end of the motion on it is 0.
- Without a jerk limit the acceleration jumps at the switches, and the jerk is 0 at every time. A sample gives the acceleration of the phase that begins at the switch, and at `t = 0` that of the first one, for a joint alone and in a group.
- Where the acceleration or the speed jumps the jerk would be infinite: this is the jerk right after the jump, 0 without a jerk limit.
- It is exact, not rounded: 0, or the jerk of the trajectory with its sign. It is rounded toward zero for a joint in a group that moves, and in the control loops for every motion that was planned with
  `min_duration` or `whole_cycles`, also of a single joint: there it is a mix of the jerks of two motions, scaled on a line. It changes where either of the two switches.

It is proved that right after `t` the exact acceleration changes by exactly this jerk times the time, and that its size
is at most `j_max` until the motion ends, or at most the raised `j_max` where `plan` raised the limits ([below](#a-start-that-misses-a-limit-by-its-rounding)), which is a relative
`1e-12` more at most. For a joint in a group that moves the first is proved of the number before it is rounded, and the second for the returned number.

The outputs of both control loops have it too, as `jerk`: the jerk from the time of the commanded state on, 0 once the motion has ended.
The time is the exact one, the product of count and cycle time or the sum of the cycle times if that has changed, so near a switch it can differ from `trajectory.jerk(k * cycle)`, whose time is
rounded. `motion_state` still holds position, velocity and acceleration only.

## How far a motion goes, and when it is at a position

```python
throw = motion.plan(current=(0, 1, 0), target=(0, -1, 0), v_max=2, a_max=1, control="velocity")
throw.extrema()               # Extrema(least=0.0, least_at=0.0, greatest=0.5, greatest_at=1.0)
throw.first_time_at(0.5)      # 1.0
throw.first_time_at(0, 0.5)   # 2.0: from 0.5 s on
throw.first_time_at(0.6)      # None: it is never there
throw.phases()                # [Phase(start=0.0, length=2.0, jerk=0.0, p=0.0, v=1.0, a=-1.0)]
throw.first_time_at_speed(0)  # 1.0: where it turns. A speed has its sign, so 0.5 and -0.5 are two questions
```

Every motion of `plan`, `plan_axes` and `plan_joints` has the four methods, also a joint of a group that moves together, on a line or not. In C they are
`motion_extrema`, `motion_first_time_at`, `motion_first_time_at_speed` and `motion_phases` of [`motion_queries.h`](../include/motion_queries.h), and `motion_move_extrema`,
`motion_move_first_time_at`, `motion_move_first_time_at_speed` and `motion_move_phases` for a `motion_move`.

- `least` is rounded down and `greatest` up, so the motion is between the two **at every instant** from its start to its end, not only at sampled ones. That
  answers whether a motion passes a position limit, which `plan` does not know.
- `phases` gives the pieces of constant jerk that take time, each number rounded toward zero. `sample` stays the way to get a state.
- Times are rounded down. At the time of `first_time_at` the motion may not be there yet, but it is before the next double.
- A motion ends near its target, up to rounding. `first_time_at` counts that end as being at the target, and `first_time_at_speed` as having the
  target speed; `extrema` does not add the target to its range. That the end counts is proved for motions that take time: for every one of `plan_axes`, and for a
  move of `plan` from rest to rest under finite limits above 0 whose length `pf - p0` is exactly a binary64 number, without a jerk limit at least `2⁻⁷⁴` ([which moves exactly](../spec/motion.md#promise-the-first-time-at-a-position)); for others, such as from
  `0.1` to `0.7`, it is only tested. Next to a
  [jump of the least time](../spec/motion.md#promise-a-target-next-to-a-jump) a moving one can end beside its target.
- **Where the speed jumps** (neither an acceleration nor a jerk limit) the motion has one speed from its start to its end. `extrema` and `first_time_at` are those of that line, `phases` is one phase with that
  speed, and `first_time_at_speed` finds that speed at the start and the target speed at the end, but never a speed that a jump passes over. That the end counts as the target is proved
  if the motion takes time. One that takes no time has only the speed that `sample` gives at `0`, and the target speed, alone or in a group.
- `first_time_at_speed` of a joint's own start speed can be later than 0, or `None`, for a joint on a line that follows another one ([why](../spec/motion.md#promise-the-first-time-at-a-speed)).
- What `sample` gives after the end is not asked about. So for a joint that is `"off"`, whose motion takes no time, `extrema` gives its start alone and there
  are no phases, although `sample` goes on at its acceleration.
- `extrema` answers for every motion that `plan` or `plan_joints` returns, and the first times for every finite position or speed and every time `after ≥ 0`.

What this section calls proved is proved over the real numbers. The calls allocate and take many
exact steps, so make them when planning, not in every control cycle.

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
- `controller.update(..., min_duration=2.0)` lets the motion end after 2 s or later, counted from the cycle in which the request is new, and
  `whole_cycles=True` lets it end exactly in a control cycle. While all arguments stay the same nothing is planned again
  ([spec](../spec/motion.md#promise-a-minimum-duration-and-whole-cycles-in-the-loop)). A joint that is at rest at its target already has arrived in the first cycle, whatever the two are. Any other joint is then planned as a group of one, and
  infinite limits and limits of 0 count as in [a group](#several-joints): with neither an acceleration nor a jerk limit it needs a speed limit, and a limit of 0 can leave only one duration,
  which is `TrajectoryDuration` if the two do not allow it.
- `controller.set_cycle(seconds)` changes the cycle time between two updates. The loop goes on along the same motion. The times add up exactly, and `output.time`, which is the exact time
  rounded to nearest, never goes down on one motion. The cycles are counted on, at most 2⁵³ for one motion. Only a motion that has gone on for 2⁵⁶ s, two thousand million years, refuses another cycle time.
- `controller.stop(v_max, a_max, j_max)` is the protective stop: from the next `update` on, the axis brakes to rest
  whatever the input says, until `controller.release()`. `motion.stop(state, ...)` gives the same stop as a trajectory.
  During a stop the arguments of `update` are not read, so they may be anything, `None` or a null pointer included.
- `stop` and `release` may be called from any thread, also during an `update`, and from an object that the `update` reads: the Python controllers
  have a lock, and such a stop is not lost, whatever the list of joints is. A signal handler that interrupts an `update` may call `stop` only: a `set_cycle` or a `release` there can be lost or make the `update` fail. The C functions have none, and there **calls on one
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
  out of range (`v_max` too), a stop of more than 7000 s, an acceleration about four billion times `a_max` or more (too far outside, as [above](#a-start-outside-the-limits)), and before the first `update`. Limits that are
  infinite or zero are taken, but some of them leave no stop: a joint that moves cannot come to rest with `a_max=0` (`NoMotion`), there is no
  fastest stop with neither `a_max` nor `j_max` (`Unbounded`), and without `a_max` a stop might need 1e9 or more (`LimitRange`).

This is software, not a safety function: it is not certified, and it only computes states. Nothing here checks that
the drive follows them.

## Several joints

`motion.plan_axes` (in C, `motion_plan_axes`) moves any number of joints from rest to rest, all in one duration up to
rounding, and returns one trajectory for each joint:

```python
joints = motion.plan_axes(start=[0, 0.5], target=[1, -0.2], v_max=[2, 2], a_max=[5, 5], j_max=[50, 50])
states = [joint.sample(0.1) for joint in joints]
```

Each joint takes its own way; `line=True` keeps them on the straight line between start and target. In C every limit has
to be in `[1e-6, 1e9)`. In Python a limit may also be infinite or 0, as for [one joint](#a-joint-without-a-limit-or-with-a-limit-of-zero). In Python, a joint that starts or arrives moving has its state in the place of the position, `(position, velocity, acceleration)`, as in `start=[(0, 0.3, 0), 0.5]`. Both are calls of
`plan_joints` (below), which is also the function for them in C. A joint with nothing to move, or less than `2⁻¹⁰³³`, may stay still; its own `duration` is then 0, so take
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
[spec](../spec/motion.md#5-several-joints) has the exact rules.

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

How long the whole takes is one call, exact, for the answer of `plan_joints` or `plan_axes`:

```python
whole = motion.span(arm)   # Span(first, last, first_joint, last_joint)
whole.last                 # the duration: from then on every joint has ended
```

`first` is when the first joint ends. It is less than `last` where **joints arrive separately**: with `"independent"` or `"time_if_necessary"`, and for a joint that is off or
at its target already, which ends at 0. A moving group has one duration, so there the two are the same number. The joints of a group from rest to rest arrive together as well, but
their durations can differ by rounding, so do not compare the two for equality to learn whether joints arrived together. Both are the `duration` of their joint, which is rounded up
after a start outside the limits and toward zero otherwise. So `first` can even be one rounding step more than `last`, where the two ends are that close. In C this is `motion_moves_duration`, for `motion_plan_joints`, and in
C++ `Moves::duration()`.

In C the motions of `motion_plan_joints` are read with `motion_move_sample`, `motion_move_duration`, `motion_move_recovery` and `motion_move_jerk`.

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
  leads there from these states. Such a plan took 0.1 to 0.4 ms for 6 joints and 0.6 to 1.5 ms for 32, and several times that where a detour is [avoided](#a-start-that-misses-a-limit-by-its-rounding), so it can be longer than a cycle. The old motions go on if the old joints are passed again.
- **To a target in motion, change a joint only when it has a new target.** A commanded state is rounded, and can miss by a hair the only motion that is as fast. Then the rule of
  [the next section](#a-start-that-misses-a-limit-by-its-rounding) saves the detour, but each new plan uses up some of its room. A joint that is passed back unchanged keeps its motion and needs none of it.
- `controller.update(joints, min_duration=2.0)` lets no joint arrive before 2 s, counted from the cycle in which this request is new, and `whole_cycles=True`
  lets every motion end exactly in a control cycle. Both count for each joint that has to move, also for one that is `"independent"`, or `"time_if_necessary"` with a target at rest: it waits for no other joint, but ends no earlier than that. (In
  `plan_joints` they are about the group alone.) A target that changes counts the minimum anew for the joints that are planned again. A joint that is at rest at its target has arrived in the first cycle, whatever the two are.
  A negative `min_duration` is refused also if no joint would use it. For infinite limits and limits of 0 the rules are those of the loop for one joint.
- The mode `"all_if_moving"` lets all joints arrive together as soon as one of them arrives moving, and else each in its own time. With `"moving_together"` (the same as `"time_if_necessary"`)
  only those that arrive moving wait for each other.
- `controller.set_cycle(seconds)` changes the cycle time between two updates. The loop goes on along the same motions, with the times and the ends as for one joint.
- `controller.stop([(v_max, a_max, j_max), ...])`, one entry for each joint, brakes every joint to rest by itself, also those that are off and
  a group in motion, whatever `update` gets, until `controller.release()`. The joints do not come to rest at the same time, and leave a line.
- A joint that is off counts as finished from the first cycle on, also while it goes on moving. So the loop above, which ends when `output.finished` is true, can end with
  such a joint in motion.
- An error leaves the controller as it was, and its `joint` says which joint caused it. A `stop` that raises stops **no** joint.

The [spec](../spec/motion.md#promise-each-joint-keeps-its-own-motion) has the exact rules.

### Any number of joints

No call has a largest number of joints, and a robot pays only for the joints it has. In C, each array comes with its length, and the control loop works in
memory that the caller gives: a `motion_joints_head` of 40 bytes and one `motion_joint_place` of 1,040 bytes for each joint. The library keeps nothing of its own between
two calls, and a cycle in which no request changes asks for no memory. [`joints_43.c`](../examples/library/joints_43.c) is a whole program for 43 joints, as of a humanoid with two hands:

```c
motion_joints_head head;
motion_joint_place places[43];
motion_joints_controller_init(&head, places, 43, 0.001);
/* in every cycle, with motion_joint joints[43], motion_output out[43], motion_joints_flags flags and uint32_t joint: */
motion_joints_controller_update(&head, places, 43, joints, 43, NULL, out, 43, &flags, &joint);
```

- An `update` may have fewer joints than there are places. More are refused, and so is an `out` with another length than the joints.
- **The library cannot notice a null array with a length other than 0**, nor a length that is larger than the array.
- Python and C++ take the memory themselves: Python for as many joints as an `update` has, C++ for as many as `create` was told.

Median time of one `motion_joints_controller_update` in µs, C calls on a desktop PC (AMD Ryzen 7 9850X3D), three of four joints in one group:

| Joints | 1 | 3 | 6 | 32 | 43 | 128 |
|---|---:|---:|---:|---:|---:|---:|
| A cycle that follows | 0.7 | 2.0 | 4.1 | 22 | 29 | 86 |
| A cycle that plans all joints from rest | 1.0 | 4.9 | 8.8 | 50 | 68 | 205 |

## A start that misses a limit by its rounding

A sampled state is rounded. On the way to a target **in motion** it can miss by a hair the only motion that is as fast, and within the exact limits the joint then has to turn back and come again: up to minutes later.
So `plan`, `plan_joints` and the loops do this:

- **The limits as given are tried first.** Their answer stays unless the rule below saves at least `2⁻¹⁰` (0.1 %) of its time.
- If it does, `v_max` (in position control), `a_max` and `j_max` are raised by a number `k` of units in the last place that saves the detour, where `k − 1` does not, at most 1024. That is a relative `2.3·10⁻¹³`.
  A raised limit stays below `1e9`, and `math.inf` stays `math.inf`. Joints that arrive together share one `k`.
- **A joint is not raised** if it starts more than about `2.3e-13` past a limit (such a start is accepted up to `1e-12`), the speed that is left without the acceleration included; for one joint if a limit is 0; or in position control if `v_max` is finite and above
  `999999999`: give `math.inf` if no speed limit is meant. In a group a joint that starts too far past a limit, or has such a `v_max`, keeps its own limits, and the others are raised all the same. There a limit of 0 stays 0, and the other limits of its joint are raised with the group.
- Speed and acceleration then pass their limits by at most a relative **`1e-12`** in all, the solvers' own errors included, and for one joint the jerk too. For a joint of a group on a line it is `2e-12`, also for a joint of a group that starts more than about `2.3e-13` past a limit, and for one that goes on as it is, because a limit is 0 or because it has neither limit in velocity control.
  The jerk of a joint of a group passes its limit by at most `1e-12` after a raise.
- **The states on the way are starts that `plan` accepts** for a new target, unless the speed that is left without the acceleration there is past `v_max` by more than that, as near the end of a motion that arrives with an
  acceleration. This is tested, not proved.
- **From rest or to rest nothing is raised** for one joint, and nothing takes longer. A group is raised only if some joint starts in motion and some target is in motion, but then its joints from rest or to rest get the same `k`.
- **With a finite `v_max` just below `1e9`** `plan` refuses some rounded states of its own motions, because their speed, or the speed that is left without the acceleration, comes out at `1e9` or more. Give `math.inf` if no speed limit is meant.

| Replans on the way | Number | Detours without the rule | With it | Worst delay without | With it |
|---|---:|---:|---:|---:|---:|
| one joint, position control, target in motion | 15,000 | 402 | 0 | 23 s | 3 ms |
| one joint, velocity control, target in motion | 15,000 | 102 | 2 | 41 s | 13 ms |
| three joints together, targets in motion | 15,000 | 416 | 0 | 157 s | 75 ns |
| six joints together, targets in motion | 7,020 | 229 | 0 | 157 s | 44 ns |
| targets at rest | 22,500 | 0 | 0 | 0.07 ms | 0.07 ms |

**`plan` in every cycle uses up the room**, because each new state is rounded again. Of 100 joints planned 400 times on the way, 38 still arrived late (63 without the rule). Use `replan`, `Controller` or
`JointsController`: they keep the rest of the motion instead.

With start and target in motion a `plan` takes about twice as long (7 µs instead of 3 in one measurement), and about 0.1 ms where a detour is avoided. For joints together it is twice as long too
(0.15 ms for three, 0.3 ms for six), and where a detour is avoided 0.7 ms for three joints and 1.5 ms for six, up to 3 and 5 ms for 99 of 100: more than a control cycle of 1 ms. The [spec](../spec/motion.md#promise-a-start-next-to-a-jump) has
the exact rule.

## What is proved

For every motion that `plan` returns (the `safe` contract of
[`plan`](../rattle/motion/src/plan.rt), spelled out in [`specs.Raise.Safe`](../rattle/motion/specs/Raise.antt)), for every time
and for what `sample` returns, rounding included:

- `|a| ≤ a_max` and, in position control, `|v| ≤ v_max`, both with `2·10⁻¹²` of relative room. The velocity bound
  holds until the motion ends; after that the target acceleration is held, so a non-zero `af` carries the velocity on.
- With a jerk limit, the exact acceleration changes no faster than `j_max (1 + 10⁻¹²)` until the motion ends, and no faster than `j_max` where no limit was [raised](#a-start-that-misses-a-limit-by-its-rounding).
- `10⁻¹²` is the room for `|a|` and `|v|` too where a limit was raised, and from every start within the limits. For a finite `j_max` in position control that includes the speed that is left
  when the acceleration is taken away, `|v0 + a0 |a0| / (2 j_max)| ≤ v_max`.
- The motion ends on the target within the tolerance of the solver that answered ([table](../spec/motion.md#11-all-tolerances)). The widest is that of a move under a jerk limit
  with a speed or an acceleration at an end, or from rest to rest where `pf − p0` is not a binary64 number (0.1 to 0.7): `2⁻⁴³` (about `1.1·10⁻¹³`) of the speed limit that the solver was given (a raised one after a raise, and for `v_max = ∞` the one that stands in for it) times the duration,
  0.1 pm for a second at 1 m/s, and `2⁻¹⁰⁶⁵ v_max / j_max` more for underflow. From then on, for `t > 0`, `sample`
  returns the target acceleration; if that is zero, the target velocity; and at rest, in position control, the
  target position.

`plan` answers as the solver for that input does, under that solver's proved contract. So the motion is also proved to be
the fastest, within [that solver's bound](verified-code.md#how-close-to-the-least-time), with one exception. If the
starting state is slightly past `v_max` or `a_max` (by at most `10⁻¹²` relative), `plan` raises that limit before
solving (`Relaxed`, and `Settled` for the settled speed under a jerk limit, in
[`specs`](../rattle/motion/specs/Lib.antt)), so optimality is proved under the raised limit, not the caller's original
one. The other exception is the raise that saves a detour: the motion is then the fastest under the raised limits.
`sample` returns the exact state of the planned phases, rounded toward zero.

A loop that plans in every cycle calls [`replan`](../rattle/outside/src/replan.rt) (`motion_replan` in C). With `plan` alone it may
never reach a target that moves. `replan` keeps the rest of the motion held unless a new one is strictly shorter. It is proved
([`Arrives`](../rattle/motion/proofs/Arrives.antt)) that then the time left goes down by at least one cycle in every cycle, so that
the motion ends, for a caller that passes the commanded state back, keeps the target and the limits and gets a state from every sample, also if it begins with
a way back into the limits ([the theorem for that](../rattle/outside/proofs/Arrives.antt)). The motion followed is in
every cycle one that `plan` promises for that target, with its bounds on the end. The motion is held together with the input it was planned for
(`motion_held` in C, the `Trajectory` itself in Python), so a changed target or limit always gives a new motion or an error. It is proved
that a kept rest stays within the limits of the input that is passed, with the room that `plan` has, if only `replan` wrote what is
held; velocity control does not read `v_max`. Each joint needs its own held motion and its own count. After an error the motion
held is as it was: go on with it, one cycle further, under the limits it was planned for, or follow a stop from the last commanded
state (`motion_stop` in C, `motion.stop` in Python). To sample at the old count again would be a dead stop.
The rest is only kept if the state passed in is the sample of the held motion at the double `count * cycle`: a wrong count or another cycle time gives a
new motion from that state, not a jump. `cycle` has to be the nominal, constant period: after one change of it 14 of 691 test moves to a moving
target took a detour, and with a period that changed at random by about 0.1 % in every cycle 229 of the 691 did not
arrive within 5 times their first duration ([spec](../spec/motion.md#promise-planning-in-every-cycle-arrives)).

From a start outside the limits ([`Recovered`](../rattle/outside/specs/Lib.antt) [`Keeps`](../rattle/outside/specs/Lib.antt) and [`Rides`](../rattle/outside/specs/Lib.antt) of the crate `outside`) it is proved that the way back
takes the least time [of its kind](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind), what holds on the way, that the main part begins in a state within the limits, by how much at most that state misses the exact end of the way back (at most 2⁻¹⁸ of a limit, and as a rule a few
roundings of its numbers), and that the main part is what `plan` answers from that state, with all of the above.
For several joints [`outside_joints`](../rattle/outside_joints/specs/Lib.antt) proves the same of each, and that no earlier common time leaves every joint a duration in which it has a motion ([the rules](../spec/motion.md#promise-several-joints-get-back-then-arrive-together)). For joints on a line it proves that the way back of the joint that leads takes the least time in that sense under the limits of the line, that
the others have the same two times and its rate times their ratio, rounded down, and that each begins its main part within its own limits and keeps to them from there on. Before that, a joint without a jerk limit has the acceleration of the joint that leads times its ratio, which can be past its own limit. That they are on the line at every time of the way back follows from this, and is tested.

For the controller it is proved when it plans, that an unchanged input gives the samples of one motion at the exact
times `k·cycle`, or, if the cycle time is changed on the way, at the exact sum of the cycle times, that `finished` is exact, that errors change
nothing, and that every commanded state keeps the bounds above. With a timing the motion is the fastest one that ends when the timing allows, and with whole cycles and
one cycle time a motion of `n` cycles has `finished` in cycle `n` and not before. `time` is the exact time rounded to nearest and never goes down on one motion. A stop from a state within the limits keeps `a_max` and `v_max` exactly. The
[spec](../spec/motion.md#6-the-control-loop) has the details and what is left open.

Not covered: there is no position limit, nothing is stated across a change of the input, and the jerk limit is not
stated for the differences of rounded samples. The tests check the limits and the end state at about a hundred times
of each motion they plan, and a test is not a proof. The
[spec](../spec/motion.md#12-what-is-not-proved) lists what is not proved.

For several joints, [`specs.Axes.Planned`](../rattle/motion/specs/Axes.antt) says the same of every joint, for every
time and sample: `|v|` and `|a|` within their limits with `5·2⁻⁵³` of relative room, the jerk limit, the end on the
target within `1.2e-8 + 2⁻⁴⁷ D` for the longest distance `D` and within `24·2⁻⁵³ |d| + 2⁻¹⁰³⁴` for the joint's own
distance `d`, and the target held from then on. The profiles are those
of [`multi_axis`](../rattle/multi_axis/), with its proof of the least time, for the distances
`target - start` rounded to binary64. That proof is about these rounded distances, not the exact ones. The C function's
contract, [`AxesCall`](../rattle/ffi/specs/Axes.antt), says that it gives this answer for the first `count` joints,
and zeros after them.

For joints with modes, [`specs.Planned`](../rattle/joint_modes/specs/Lib.antt) says that each has the motion that `plan`,
`plan_axes` or [`group_motion`](../rattle/group_motion/) promises, or goes on as it is if it is off, and when each error is given. `specs.Bounded` says that every joint
controlled by position keeps its speed limit, with `2·10⁻¹²` of relative room, until the last one ends.

For the loop of several joints it is proved which joints are planned in a cycle, that every other one keeps its motion and so ends on time, that a caller who passes the
commanded states back gets the samples of one plan, also if the cycle time changes on the way, that the time in its answers never goes down, that a joint planned with a timing has the motion that the timing allows, that every commanded state of a joint that is not off keeps the limits as above, also between motions that were planned at different times, that an error changes nothing, and that a stop from states within
the limits keeps every joint's `a_max` and `v_max` exactly.
**Tested and not proved for several joints:** that with whole cycles each motion has `finished` in its cycle `n` and not before, over the whole loop. That is proved over the loop for one joint, and here only for
a single motion that lasts `n` cycles; the loop is compared with a model.

## What is missing

- **No position limits, collision checks or waypoints.** `extrema` says afterwards how far the motion of a joint goes. With several joints, nothing but `line=True` says where they go on
  the way.
- **The control loop for several joints does not shorten a motion that a joint keeps.** `replan` is for one joint. Nothing is proved about the position from one
  motion to the next when the input changes. A group on a line gets no new target off that line while it moves (`motion.NoLine`), and a stop brakes each joint by itself, not along the path.
- **The questions about a motion** ([its phases, how far it goes, when it is at a position or has a speed](#how-far-a-motion-goes-and-when-it-is-at-a-position)) **refuse a motion with a way back** as invalid: they are
  answered for motions that start within the limits. The duration, the states and the jerk are there for every motion.
- **Nothing proves that a rounding error never costs a detour.** The least time jumps at some targets, and next to them a rounding error of the target or of a start in motion decides between the short way and a long one.
  `plan` may answer for the end of a short motion that is a rounding error off the target ([spec](../spec/motion.md#promise-a-target-next-to-a-jump)), or [raise the limits by a hair](#a-start-that-misses-a-limit-by-its-rounding).
  It is proved that both keep their bounds, not that they always find the short way. Measured: none of 66,791 targets at such jumps took a detour, and 2 of 52,020 replans on the way to a target in motion, by at most 13 ms.
- **Limits that [differ by direction](#limits-for-each-direction) all have to be there, and the joint has to start within them.** No limit may be infinite or 0, and there is no way back into such limits: [the list](../spec/motion.md#what-is-refused-with-limits-per-direction).
- **Some infinite and zero limits are refused.** Joints on a line of which none has an acceleration or a jerk limit are refused with `LimitRange`; in time they have a motion.
  A joint that a zero limit leaves only one duration makes the group take that one, and if another joint cannot, the error is `TrajectoryDuration` without a joint. In C, `motion_plan_axes` needs limits in `[1e-6, 1e9)`; `motion_plan_joints` takes the others.
  Some moves with a limit left out are refused with `LimitRange`, because they might need 1e9 there
  ([which ones](../spec/motion.md#promise-a-missing-limit-is-no-limit)). A finite limit from 1e9 on is refused as invalid: write infinity for no limit.
- **Some states and targets close to the speed limit are refused** although a motion exists
  ([which ones](install.md#inputs-and-results)). Velocity control has no speed limit.
- **Where a motion ends is bounded more loosely than how long it takes.** The [allowance](verified-code.md#how-close-to-the-target)
  follows the size of the motion. It can exceed a very small distance if the joint is moving at the start or the end.
- **No running time is proved, only a number of steps, and not for every call.** A step is one pass of a loop over 64-bit words, one call of a recursion on 32-bit words, or one operation on an exact number
  ([definition](determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)):

  | Call | Proved limit |
  |---|---|
  | `stop`, and `protective_stop` of one joint, which calls it once | 3,186,081 steps; with limits that differ by direction none; with an infinite or a zero acceleration limit, or a zero jerk limit none, only at most 837 words tried; from a state outside the limits, and if the limits or the state are refused, none |
  | `update` of one joint, in a cycle that follows its motion | 1,168,340 steps, or 2,675,235 for a motion with a minimum duration or in whole cycles; 93,000 more for a motion with a way back |
  | the same two for several joints | none yet |
  | `plan`, `plan_axes`, `plan_joints`, `replan`, and an `update` that plans | none |

  The limits hold for every input and are far above what occurs: the tests saw at most 23,449 steps in a stop and 6,449 in the sample of a cycle, of a motion with arbitrary words; a cycle that follows a planned motion took at most 5,231. On a cloud machine `plan` for one joint takes 0.04 to 10 µs on average by kind of motion,
  and `sample` 0.5 to 0.9 µs ([measurements](speed.md#the-librarys-sample-before-and-after)).

## What no proof covers

Using the library adds things that you have to trust on top of the [proofs](trust.md):

- the step that makes `libmotion.so` (`rattle_join`): it compiles the proved crates again, as one and optimized, and the
  compiler says of that machine code that no theorem covers it. The proofs are about the source and its contracts
- the hand-written headers ([`motion.h`](../include/motion.h),
  [`motion_controller.h`](../include/motion_controller.h),
  [`motion_joints_controller.h`](../include/motion_joints_controller.h),
  [`motion_queries.h`](../include/motion_queries.h)), the C++ header
  [`motion.hpp`](../include/motion.hpp), the [Python wrapper](../python/motion/), and the Rust
  declarations that a Rust caller writes
- the pointers and structs that a caller passes in: the contracts of the [C functions](../rattle/ffi/src/) say that
  each gives the library's answer, but take it as given that the pointers keep to the rules at the top of the header
- a program's proof verdict: `motion` and `ffi` are libraries whose theorems are checked, and no program's verdict
  covers them
- that a call under [changed floating-point settings](#changed-floating-point-settings) is refused: that is tested. And a processor with fused multiply-add ([platform limits](install.md#platform-limits))

The whole list is in [What you have to trust](trust.md).
