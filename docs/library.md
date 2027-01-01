# Using the library

[`rattle/motion`](../rattle/motion/) is one library over one proved planner. For one joint, `plan` a motion, then
`sample` it at any time. For several joints from rest to rest, see [below](#several-joints). A state is (position, velocity, acceleration).
Leave out `j_max` for no jerk limit, or pass `control="velocity"` to reach a target velocity instead. Inputs with no
answer raise `motion.InvalidInput`, which says [what is wrong](#why-an-input-is-refused), or `motion.TrajectoryDuration`
(in C, a status code).

## Install it

[Installing the library](install.md) covers the packaged shared library, header and Python wheel, which need no
Rattle, and their platform limits. [`examples/moveit/`](../examples/moveit/README.md) uses the package to smooth the trajectories of MoveIt 2.

## Build it

Build the shared library once, on x86-64 Linux or emulated. It needs Rattle's sources and compiler, which the
first command downloads into `build/rattle-src` ([what it trusts](reproduce.md#the-rattle-binaries)).

```sh
tools/fetch_rattle.sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
    //motion //ffi:motion_ffi //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
```

## Call it

[Short numbered examples](../examples/library/README.md#one-subject-each) show one subject each, in Python and in C++ (the one about your own vector types only in C++), with a picture of the motion.

The same move in [Python](../examples/library/move.py), [C++](../examples/library/move.cpp) and
[Rust](../examples/library/move.rs), and the same control loop in [Python](../examples/library/loop.py),
[C++](../examples/library/loop.cpp) and [Rust](../examples/library/loop.rs). There is one for several joints too
([Python](../examples/library/joints.py), [C++](../examples/library/joints.cpp), [Rust](../examples/library/joints.rs)). This builds and runs them all, the
numbered ones too, and checks that the languages print the same numbers, as CI does:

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
  in Rattle depends on `//motion` or `//joint_loop` instead.

## The functions

The library keeps nothing between calls. [What is accepted](../spec/motion.md#what-is-accepted) and each [error](../spec/motion.md#the-errors) are in the specification.

**Python:**

`plan(current, target, v_max, a_max, j_max=math.inf, control="position", v_min=None, a_min=None, tolerance=0.0)` returns a `Trajectory`. It raises
`motion.InvalidInput` or `motion.TrajectoryDuration`, both subclasses of `motion.Error`. The second one says that the planner [found no answer within 7000 s](../spec/motion.md#promise-too-long-means-that-nothing-was-found).
It can miss a motion. It can also return a short motion within the allowed error even when reaching the exact target takes longer than 7000 s.
A joint with an infinite or a zero limit has [three more possible errors](#a-joint-without-a-limit-or-with-a-limit-of-zero).
`plan_axes(start, target, v_max, a_max, j_max, line=False)` plans any number of joints from rest to rest and returns one
`Trajectory` for each; every argument but `line` has one number for each joint.
`plan_joints(joints, min_duration=None, cycle=None)` plans any number of `motion.Joint(current, target, v_max, a_max, j_max=math.inf, control="position",
mode="time", v_min=None, a_min=None, tolerance=0.0)`, each with its own mode, and returns one motion for each, to sample like a `Trajectory`. It can also raise `motion.NoLine` and
`motion.SpeedLimit`: [Several joints](#several-joints).
`motion.replan(trajectory, count, cycle, ...)`, with the arguments of `plan` after these, is for a loop that plans in every cycle:
[a loop without a controller](#a-loop-without-a-controller).
`motion.check` and `motion.check_axes` name the first rule that an input breaks, `Trajectory.jerk(t)` is the jerk, and
`motion.shortest_times` has the time each joint would need alone. `motion.__version__` is the version.

`motion.Controller(cycle)` is the same once per control cycle, with a protective stop, and
`motion.stop(current, v_max, a_max, j_max=math.inf)` is a stop as a `Trajectory`:
[Once per control cycle](#once-per-control-cycle).
`motion.JointController(cycle)` is the loop for a list of `motion.Joint`, with a stop of all of them.

**C:** [`motion.h`](../include/motion.h) has the types and,
in `MOTION_VERSION`, the version. [How a call is answered](#how-a-call-is-answered) links each function to its code and contract.

| Function | What it does |
|---|---|
| `motion_plan(const motion_input *, motion_trajectory *)` | plans from `current` to `target` under `limits` |
| `motion_plan_axes(const motion_axis *, size_t count, uint32_t line, motion_trajectory *, size_t out_count)` | plans `count` joints together, from rest to rest, on a straight line if `line` is 1 |
| `motion_plan_joints(const motion_joint *, size_t count, const motion_joints_settings *, motion_move *, size_t out_count, uint64_t *cycles, uint32_t *joint)` | plans `count` joints, each with its own mode; the settings may be null for none, `cycles` gets the length in control cycles, `joint` the joint that an error is about, and both may be null |
| `motion_sample(const motion_trajectory *, double t, motion_state *)` | the state at `t >= 0` |
| `motion_duration(const motion_trajectory *, double *)` | the duration in seconds |
| `motion_recovery(const motion_trajectory *, double *)` | the time until which the motion may be past a limit: 0 for a start within them |
| `motion_move_sample(const motion_move *, double t, motion_state *)`, `motion_move_duration(const motion_move *, double *)`, `motion_move_jerk(const motion_move *, double t, double *)`, `motion_move_recovery(const motion_move *, double *)` | the same for one joint of `motion_plan_joints` |
| `motion_moves_sample(const motion_move *, size_t count, double t, motion_state *, size_t out_count)` | the states of all joints of a plan at `t`, as `motion_move_sample` gives them, [mostly in less time](performance.md#the-control-loop) than a call for each; it stops at the first joint with an error |
| `motion_moves_duration(const motion_move *, size_t count, motion_span *)` | how long a whole plan of `motion_plan_joints` takes: when its first and its last joint end, and which these are |
| `motion_replan(motion_held *, uint64_t count, double cycle, const motion_input *)` | for a loop that plans in every cycle: keeps the rest of the motion held unless a new one is strictly shorter, the input asks for something else, or the state is not on it at `count * cycle`. Start with a zeroed `motion_held`, which only this function writes; `cycle` is the nominal period, not a measured one |
| `motion_jerk(const motion_trajectory *, double t, double *)` | the jerk from `t >= 0` on |
| `motion_check(const motion_input *, motion_reason *)` | the first rule that an input of `motion_plan` breaks, if any |
| `motion_check_axes(const motion_axis *, size_t count, uint32_t line, motion_reason *)` | the same for `motion_plan_axes`, with the joint |
| `motion_shortest_times(const motion_axis *, size_t count, double *times, size_t times_count)` | the time each joint would need alone |

Each returns `MOTION_OK`, `MOTION_INVALID_INPUT` or `MOTION_TRAJECTORY_DURATION` (with an infinite or a zero limit
also `MOTION_NO_MOTION`, `MOTION_UNBOUNDED` or `MOTION_LIMIT_RANGE`), `motion_plan_joints` also
`MOTION_NO_LINE` or `MOTION_SPEED_LIMIT` and `motion_replan` also `MOTION_KEPT`, and writes its output only on
`MOTION_OK`. Under [changed floating-point settings](#changed-floating-point-settings) every one returns `MOTION_FLOAT_SETTINGS`. `motion_plan_joints`, `motion_joints_controller_update` and `motion_joints_controller_stop` write the joint, if it is not null, on every call, also on an error. A pointer must be null or point to a whole struct. Null is refused, except
where the headers allow it, as for `joint` of these three and `settings` and `cycles` of `motion_plan_joints`. Set `control` to `MOTION_POSITION` or
`MOTION_VELOCITY`; `INFINITY` is in `<math.h>`. A `motion_trajectory` is plain data that may be copied, but only
`motion_plan`, `motion_replan`, `motion_plan_axes` and `motion_stop` should fill it in, as only `motion_plan_joints` a `motion_move`, and it is not a format to store or pass between versions. The headers have the exact signatures and what each function writes.

[`motion_controller.h`](../include/motion_controller.h)
declares and explains the control loop and the protective stop, with the same status codes, and
[`motion_joints_controller.h`](../include/motion_joints_controller.h)
those for several joints.

[`motion_queries.h`](../include/motion_queries.h) answers questions
about a `motion_trajectory`, and with `motion_move_` for `motion_` the same about a `motion_move`, a joint of `motion_plan_joints`:

| Function | What it does |
|---|---|
| `motion_extrema(const motion_trajectory *, motion_range *)` | the least position, rounded down, and the greatest, rounded up, each with the first time there |
| `motion_first_time_at(const motion_trajectory *, double position, double after, motion_instant *)` | the first time from `after` on at which the motion is at `position`; `found` is 0 if there is none |
| `motion_first_time_at_speed(const motion_trajectory *, double speed, double after, motion_instant *)` | the same for a speed, with its sign |
| `motion_phases(const motion_trajectory *, motion_phase_list *)` | the pieces of constant jerk: start, length, jerk, and the state at the start of each |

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
- **Samples of a plan:** `plan.sample(t, position, velocity, acceleration)` reads all joints at one time, for `motion::plan_joints` with
  `motion_moves_sample`: one call for up to 64 joints, and for more two calls for each 64, as nothing is written before every joint is asked. An error names the first joint that has one, and nothing is written then. `plan[i].sample(t)` reads one joint.
- **Questions about a motion** are methods of `motion::Trajectory` and `motion::Move`: `extrema()`, `first_time_at(position, after)`, `first_time_at_speed(speed, after)`
  and `phases()`, as [below](#how-far-a-motion-goes-and-when-it-is-at-a-position).
- **Other structs** are those of C, with the constants `MOTION_...`. `motion::Replanner` is `motion_replan` with its memory.
- **Allocation:** the header takes no memory from the heap in a control cycle: a test counts the calls of `malloc` and `new` in
  1500 cycles of the three loops, with new targets and stops. The library has an allocator of its own, which
  [some calls use](determinism-and-running-time.md) and which the test does not see.
- **It is not proved.** [Tests](../tests/interfaces/motion_hpp.cpp) compare it with the C calls bit for bit.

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

**With a speed limit alone the speed can jump.** A joint at rest within tolerance of a target at rest stays there.
Otherwise the motion goes at the constant speed `v_max` straight to the target, in `|target - start| / v_max` seconds. Its position is continuous, and its speed is
within the limit. A sample at a jump gives the speed after it, at `t = 0` already that of the motion and from the end on the target's. The acceleration is 0 in between.
Past `v_max` the joint is first brought back within it, as from any [start outside the limits](#a-start-outside-the-limits), in about `10⁻⁹ s` for each m/s past it. No drive can follow a jump, so give an acceleration limit for a motion that a machine has to follow.

Three errors belong to these limits, in C++ `no_motion`, `unbounded` and `limit_range`. An input whose limits are all in `[1e-6, 1e9)` never gets them.

| Python | C | Meaning |
|---|---|---|
| `NoMotion` | `MOTION_NO_MOTION` | A limit is zero, and no motion of any duration keeps to the limits. |
| `Unbounded` | `MOTION_UNBOUNDED` | Neither the acceleration nor the jerk is limited, and no speed limit gives a shortest time either: in position control because `v_max` is infinite too, in velocity control because it reads none. One can always be shorter. A joint in the target state gets 0 s, but in a group position control without any limit is `Unbounded` there too. |
| `LimitRange` | `MOTION_LIMIT_RANGE` | No motion was found that needs only speeds and accelerations below 1e9 where there is no limit; or a zero limit keeps a speed or acceleration that is not from 1e-6 to below 1e9. In a group such a joint in its target state, which alone gets 0 s, is `InvalidInput` instead, if its acceleration is not 0 and below 1e-6, or its speed or acceleration is from 1e9 on. |

With a zero limit whether there is a motion is decided exactly, without rounding. A target or a state that was computed with a rounding error can therefore be `NoMotion`.
While the target, tolerance and limits stay the same, a loop that calls `replan` with the rounded state of each cycle goes on with the motion that it has, and so does a controller.
A changed target is a new request: if it is `NoMotion`, both raise it, even if it differs only by a rounding error, and what is held stays as it was.
**In a loop for several joints, a new target of one joint plans its whole group again**, also a joint with a zero limit whose own request stays the same. From its rounded state that joint is then often `NoMotion`,
or the group `TrajectoryDuration`, and all joints go on with the motions that they have. Give such a joint the mode `independent` if the others get new targets on the way. The meaning of every combination is in the
[spec](../spec/motion.md#promise-a-missing-limit-is-no-limit).

## Allowing a position error

In position control, `tolerance` allows an extra distance on either side of the target. Give it in the unit of the position.
For example, with positions in millimetres this move can stop 0.01 mm short of 100 mm.

```python
motion.plan((0, 0, 0), (100, 0, 0), v_max=100, a_max=200, j_max=1000, tolerance=0.01)
```

- In Python use `tolerance=` in `plan`, `replan`, `check`, `Controller.update` or each `Joint`. Leave it out for 0.
- In C set the last field of `motion_input` or `motion_joint`, for example `input.tolerance = 0.01;`. In C++ these are
  `motion::Input` and `motion::Joint`. An aggregate initializer that ends with the limits gives 0. If you assign fields individually, zero-initialize the struct first.
- In Rust append `tolerance: f64` after `limits` in both input structs. Give it `0.0` for the default.
- Recompile with the new headers and use matching bindings. The request layout changed, including the request kept by a controller.

The distance must be between 0 and `1e9` inclusive (rule 21).
Velocity control and joints switched off ignore it. For different distances in a group use `plan_joints`. The shorter `plan_axes` interface always uses 0.

Even an ordinary move can use up the whole distance. A joint already close enough with the right velocity and acceleration
can take no time. After the end it goes on from where it arrived, so `first_time_at` can miss the requested target.
Keep giving the same target in a loop. Adding each new distance to the last position reached can accumulate the errors.
See [the position tolerance](../spec/motion.md#the-tolerance).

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
- **A start past a limit is refused** where one that is read differs, and for a stop an acceleration past its limit where `a_min` differs. There is no [way back](#a-start-outside-the-limits) into such limits yet: `motion.InvalidInput`. A line with such a joint on it has none either: if a joint with equal limits on it starts outside, or only the line does, the error is `motion.NoLine`. What a commanded state misses by rounding [is accepted](../spec/motion.md#promise-the-library-takes-limits-per-direction).
- **Joints that arrive together** can have them next to joints with equal ones, in every mode, with a minimum duration and with whole cycles. On a line each joint keeps its own limit whichever way it runs.
  `plan_axes` takes equal limits only. **Planning such a group takes longer:** for 2 to 4 joints 1.0 ms (median) and at most 4.4 ms, on a line 0.6 and 2.1 ms, against 0.13 and 0.07 ms with equal limits.
  Measured from Python with `tests/checks/check_library_limits.py times`, 1,211 groups, on 4 cores of a cloud machine with an Intel Xeon at 2.3 GHz, 2026-12-26. A cycle that only follows the motion does not plan.

```python
# a lift with 3 m/s² upwards and 1 m/s² downwards, together with an axis that is the same both ways, in 2 s or more
motion.plan_joints([
    motion.Joint((0, 0, 0), (-1, 0, 0), v_max=1, a_max=3, j_max=20, a_min=-1),
    motion.Joint((0, 0, 0), (0.5, 0, 0), v_max=1, a_max=3, j_max=20),
], min_duration=2)
```

The motion is the fastest one there is, and it keeps each limit within a tolerance of the larger of the two. A stop from a state from which a stop within all limits exists keeps `v_min` and `v_max` exactly. The [spec](../spec/motion.md#promise-the-library-takes-limits-per-direction) has the rules, and [one list](../spec/motion.md#what-is-refused-with-limits-per-direction) says what is refused and why.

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

It is proved that this is the first rule broken, and that there is a reason exactly when `plan` (`plan_axes`) refuses the input as invalid,
but for a start past a limit (rules 17 to 19): `plan` [can recover from such a start](#a-start-outside-the-limits),
and `check` still names the rule, so a caller who wants to refuse such a start can ask it first. A motion longer than 7000 s is not invalid, so it has none. The texts
are not covered by a proof, only that they end within their 96 bytes.

## A start outside the limits

A measured state can be past a limit, and so can the present speed when a limit is lowered. A motion of `plan` or `replan` then first gets back within the
limits and is the fastest one from there. So does a stop with a jerk limit from an acceleration past its limit; one from any other state has no way back. [Not every such start](../spec/motion.md#what-is-refused) gets one: a way back of more than 7000 s is `motion.TrajectoryDuration`, for example, and there is none where a limit that is read [differs by direction](#limits-for-each-direction), for a stop only where `a_min` does. In general the way back is not the shortest of all: it is compared with ways that take the excess of the acceleration away at the full jerk ([the exact promise](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind)):

```python
motion.check((0, 2, 0), (5, 0, 0), v_max=1, a_max=1, j_max=10).text   # the current velocity is past the speed limit
slowing = motion.plan((0, 2, 0), (5, 0, 0), v_max=1, a_max=1, j_max=10)
slowing.recovery                                                      # 1.05 s, rounded up: until then the speed is past 1 m/s
```

- `recovery` (in C, `motion_recovery`) is 0 for a start within the limits. `sample`, `duration` and `jerk` read both parts as one motion. The duration of such a motion is
  rounded up, and not toward zero as every other, so that `recovery`, which is rounded up too, never exceeds it.
- What holds [on the way back](../spec/motion.md#promise-the-way-back-gets-no-worse) is in the spec. From its end on every limit holds.
- The way back and the fastest motion after it need not be the shortest together: a slower way back can give a shorter whole.
- A start that is [too far outside](../spec/motion.md#what-is-refused) is refused as invalid.
- The targets have to be within the limits as before. `Controller` and its `stop` take a start outside in the same way, so a limit can be lowered below the present speed while
  the loop runs.
- `plan_joints` and `JointController` do the same for each joint, and then the group arrives together in the least common time that is left to all. Each joint has its own `recovery`. `plan_axes` does the same where it is given states
  with a speed or an acceleration. In C, `motion_plan_axes` takes positions only, so its joints start at rest.
- **Several joints on a line stay on it** on the way back, all with the same `recovery` ([the rules](../spec/motion.md#promise-several-joints-get-back-then-arrive-together)). So a
  limit can be lowered below the present speed of a group on a line too. Their states have to be on one line, as for a start within the limits: `motion.NoLine` otherwise.
  - A joint without a `j_max` can pass its own `a_max` on the way back, also if it starts within its limits.
  - Pass a joint without a `j_max` with the acceleration that it has, in a single call and in a loop ([why](../spec/motion.md#promise-moving-on-one-line)).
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

What is proved of it is in the [spec](../spec/motion.md#promise-the-jerk-of-the-moment).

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
- With `tolerance=0` a motion ends near its target, up to rounding. `first_time_at` counts that end as being at the target, and `first_time_at_speed` as having the
  target speed; `extrema` does not add the target to its range. For [some kinds of motion](../spec/motion.md#promise-the-first-time-at-a-position) it is proved that the end counts, for others only tested. With a jerk limit
  and no limit of 0 it always counts, however far the errors of the end let it be off.
- **Where the speed jumps** (neither an acceleration nor a jerk limit) the motion has one speed from its start to its end. `extrema` and `first_time_at` are those of that line, `phases` is one phase with that
  speed, and `first_time_at_speed` finds that speed at the start and the target speed at the end, but never a speed that a jump passes over. That the end counts as the target is proved
  if the motion takes time. One that takes no time has only the speed that `sample` gives at `0`, and the target speed, alone or in a group.
- `first_time_at_speed` of a joint's own start speed can be later than 0, or `None`, for a joint on a line that follows another one ([why](../spec/motion.md#promise-the-first-time-at-a-speed)).
- What `sample` gives after the end is not asked about. So for a joint that is `"off"`, whose motion takes no time, `extrema` gives its start alone and there
  are no phases, although `sample` goes on at its acceleration.
- `extrema`, `phases` and the first times answer for every motion that `plan` or `plan_joints` returns without a way back, the first times for every finite position or speed and every finite time `after ≥ 0`. A motion with a way back they refuse.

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
  out of range (`v_max` too), a stop of more than 7000 s, with a jerk limit an acceleration about four billion times `a_max` or more (too far outside, as [above](#a-start-outside-the-limits)), where `a_min` differs from `-a_max` an acceleration past one of the two by more than its [rounding](../spec/motion.md#promise-a-stop-under-limits-per-direction), and before the first `update`. Limits that are
  infinite or zero are taken, but some of them leave no stop: a joint that moves cannot come to rest with `a_max=0` (`NoMotion`), there is no
  fastest stop with neither `a_max` nor `j_max` (`Unbounded`), and without `a_max` the shortest stop can need an acceleration of 1e9 or more (`LimitRange`).

### A loop without a controller

A loop that plans in every cycle calls [`replan`](../rattle/outside/src/replan.rt) (`motion_replan` in C). With `plan` alone it may
never reach a target that moves. `replan` keeps the rest of the motion held unless a new one is strictly shorter. It is [proved](../spec/motion.md#promise-planning-in-every-cycle-arrives) that then the motion ends, for up to `2⁵³` cycles, if the caller passes the commanded state back, keeps the target, tolerance, limits and one nominal cycle time from `1e-6` to `1e3` s (`replan` refuses any other as invalid), and gets a state from `sample` in every cycle. The motion is held together with the input it was planned for
(`motion_held` in C, the `Trajectory` itself in Python), so a changed target or limit gives a new motion or an error. That is about the numbers that the control reads:
velocity control reads neither the target position nor `v_max` and `v_min`, so a change of those alone can keep the motion.
Each joint needs its own held motion and its own count. After an error the motion
held is as it was: go on with it, one cycle further, under the limits it was planned for, or follow a stop from the last commanded
state (`motion_stop` in C, `motion.stop` in Python). To sample at the old count again would be a dead stop.
The rest is only kept if the state passed in is the sample of the held motion at the double `count * cycle`: a wrong count or another cycle time gives a
new motion from that state, not a jump. `cycle` has to be the nominal, constant period: after one change of it 14 of 691 test moves to a moving
target took a detour, and with a period that changed at random by about 0.1 % in every cycle 229 of the 691 did not
arrive within 5 times their first duration ([spec](../spec/motion.md#promise-planning-in-every-cycle-arrives)).

### Not a safety function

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

The group arrives together in the least time in which it can, up to `2⁻³⁸` of it and `2⁻⁴⁰ s` (for 4 s 15.5 ps, and [rarely more](../spec/motion.md#12-what-is-not-proved)), also if its joints start or arrive moving, are controlled by velocity or have no jerk limit.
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

Without a jerk limit, each joint may miss its target by its own `tolerance` plus `2⁻⁴⁸·V·T` and rounding ([the table](../spec/motion.md#11-all-tolerances)).
Here `V` is its speed limit and `T` the duration. On a line the smallest distance after scaling sets the distance for the whole line.

The duration is the whole number of cycles rounded up to a binary64 number, so it can be one rounding step more than `cycles * cycle` in Python or C. The count
decides when the motion is over, as in the loop above. `while k * cycle < duration` runs one cycle more for about half of all numbers.
`cycles` is 0 for a group that is at its targets at once, and `None` without `cycle` or a group; in C both are 0.

How long the whole takes is one call, exact, for the answer of `plan_joints` or `plan_axes`:

```python
whole = motion.span(arm)   # Span(first, last, first_joint, last_joint)
whole.last                 # the duration: from then on every joint has ended
```

`first` is when the first joint ends. It is less than `last` where **joints arrive separately**: with `"independent"` or `"time_if_necessary"`, and for a joint that is off or
at its target already, which ends at 0. A group of `plan_joints` has one duration, so there the two are the same number. The joints of `plan_axes` arrive together as well, but
their durations can differ by rounding, so do not compare the two for equality to learn whether joints arrived together. Both are the `duration` of their joint, which is rounded up
after a start outside the limits and toward zero otherwise. So `first` can even be one rounding step more than `last`, where the two ends are that close. In C this is `motion_moves_duration`, for `motion_plan_joints`, and in
C++ `Moves::duration()`.

In C the motions of `motion_plan_joints` are read with `motion_move_sample`, `motion_move_duration`, `motion_move_recovery` and `motion_move_jerk`, and
all of them at one time with `motion_moves_sample`, which C++ calls in `Moves::sample`. Python reads each joint by itself.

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
  leads there from these states. Such a plan took 0.1 to 0.4 ms for 6 joints and 0.6 to 1.5 ms for 32, and about twice that where the group is [planned again under raised limits](#a-start-that-misses-a-limit-by-its-rounding), so it can be longer than a cycle. The old motions go on if the old joints are passed again.
- **To a target in motion, change a joint only when it has a new target.** A commanded state is rounded, and can miss by a hair the only motion that is as fast. Then the rule of
  [the next section](#a-start-that-misses-a-limit-by-its-rounding) saves nearly every detour, but each new plan uses up some of its room. A joint that is passed back unchanged keeps its motion and needs none of it.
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
memory that the caller gives: a `motion_joints_head` and one `motion_joint_place` for each joint ([their sizes](../spec/motion.md#6-the-control-loop)). The library keeps nothing of its own between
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

How long a cycle takes for 1 to 128 joints is in [a table](performance.md#the-control-loop).

## A start that misses a limit by its rounding

A sampled state is rounded. On the way to a target **in motion** it can miss by a hair the only motion that is as fast, and within the exact limits the joint then has to turn back and come again: up to minutes later.
So `plan`, `plan_joints` and the loops do this:

- **The limits as given are tried first.** A short motion that ends [close enough to the target to count](../spec/motion.md#promise-a-target-next-to-a-jump) is never passed over for a detour, for one joint and for a group.
- Where the target may be next to a jump of the least time and raised limits save at least `2⁻¹⁰` (0.1 %) of the time, `v_max` (in position control), `a_max` and `j_max` may be [raised by a hair](../spec/motion.md#promise-a-start-next-to-a-jump) that saves the detour.
  Joints that arrive together are raised alike.
- **A joint is not raised** if it starts too far past a limit, for one joint if a limit is 0, or in position control if `v_max` is finite and above
  `999999999`: give `math.inf` if no speed limit is meant ([the exact rule](../spec/motion.md#promise-a-start-next-to-a-jump)).
- Speed and acceleration then pass their limits by at most a relative **`1e-12`** in all, the planner's own errors included, and for one joint the jerk too. For a joint of a group on a line it is `2e-12`, also for a joint of a group that starts more than about `2.3e-13` past a limit, and for one that goes on as it is, because a limit is 0 or because it has neither limit in velocity control.
  The jerk of a joint of a group passes its limit by at most `1e-12` after a raise.
- **The states on the way are starts that `plan` accepts** for a new target, unless the speed that is left without the acceleration there is past `v_max` by more than that, as near the end of a motion that arrives with an
  acceleration. This is tested, not proved.
- **From rest or to rest nothing is raised** for one joint, and nothing takes longer. A group is raised only if some joint starts in motion and some target is in motion, but then its joints from rest or to rest are raised too.
- **With a finite `v_max` just below `1e9`** `plan` refuses some rounded states of its own motions, because their speed, or the speed that is left without the acceleration, comes out at `1e9` or more. Give `math.inf` if no speed limit is meant.

| New plans on the way, position control, target in motion | Number | Detours |
|---|---:|---:|
| one joint, with a jerk limit | 50,000 | 39 |
| one joint, without | 50,000 | 52 |
| seven joints together, with a jerk limit | 3,000 | 5 |
| seven joints together, without | 3,000 | 21 |

A detour is a new motion that takes longer than the rest of the old one by more than 0.1 %. The rule may leave one, and
[a test](../tests/checks/check_late_replans.py) has a fixed limit for how many.

**`plan` in every cycle uses up the room**, because each new state is rounded again. In 541 of 1,000 random loops of 1 ms to a target in motion the joint then arrived late, half of these by more
than 5.8 s; with `replan` in none. The controllers keep their motion by themselves. To a target at rest none of 1,000 loops was late. Use `replan`, `Controller` or
`JointController` (`JointsController` in C++): they keep the rest of the motion instead.

**`plan_joints` in every cycle does not arrive at a target in motion:** in 997 random loops of seven joints and 1 ms none was there after four times the
duration of its first plan. To targets at rest none was late. There is no `replan` for several joints: use `JointController`.

On the way to a target in motion a `plan` took 0.5 µs (median; 1 µs for 99 of 100), and 1 to 2 µs where the limits were raised, 30 µs for 99 of 100. Joints together are planned a second time only
where they could arrive early enough. Three joints took 0.02 ms without and 0.06 ms with a jerk limit, six 0.03 and 0.11 ms, and about twice as long where the limits were raised (2026-12-28, one PC, through Python).

## How a call is answered

Follow the left link of each arrow to the C entry point (the common `motion_` prefix is omitted)
and the right link to its postcondition, including the error cases. Inside the library the links
give the crate, file and function. Start at [`ffi/settings.default_settings`](../rattle/ffi/src/settings.rt) for the floating-point
environment check. The entry point reads the arguments and translates the result to a status and outputs.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/calls-dark.png">
  <img src="media/calls-light.png" width="840" alt="One joint tries a direct solution before a checked trial or search. Several joints separate independent moves and find a time the group can share.">
</picture>

### One joint

[`plan`](../rattle/ffi/src/lib.rt) → [`PlanCall`](../rattle/ffi/specs/Lib.antt)

1. **Find the start.** [`outside/plan.plan`](../rattle/outside/src/plan.rt) sends a clear violation straight to [`outside/plan.recovered`](../rattle/outside/src/plan.rt).
   Otherwise it tries [`motion/plan.plan`](../rattle/motion/src/plan.rt) first. With equal limits an invalid start can still qualify for recovery.
   [`outside/plan.back_counted`](../rattle/outside/src/plan.rt) finds the return and checks its landing. For bounded speed, acceleration and jerk in position control, [`recovery/solve.recover_counted`](../rattle/recovery/src/solve.rt) tries a quick solution then exact comparisons. Keep the return as a prefix and plan from its end.
2. **Choose the problem.** After [`motion/reason.check`](../rattle/motion/src/reason.rt), a speed request ending at zero acceleration
   can take [`motion/plan.straight`](../rattle/motion/src/plan.rt) or the braking formula in [`motion/stop.formed`](../rattle/motion/src/stop.rt).
   Otherwise [`motion/plan.sought`](../rattle/motion/src/plan.rt) separates equal from directional limits.
   [`motion/plan.plan_even`](../rattle/motion/src/plan.rt) handles missing or zero limits. With a jerk bound, solving for speed
   uses the position problem one derivative lower, with speed and acceleration as the state.
3. **Position with jerk.** For equal limits [`motion/checked.jerk`](../rattle/motion/src/checked.rt) tries the rest case first when position tolerance is zero.
   The rest formula [`fast/one.formula`](../rattle/fast/src/one.rt) can return immediately. In [`fast/one.plan`](../rattle/fast/src/one.rt) the remaining cases go through input checks,
   an already finished move and, for zero final acceleration and zero position tolerance, a direct trial.
   Directional limits go through [`motion/checked.uneven`](../rattle/motion/src/checked.rt) to [`fast/sided.apart`](../rattle/fast/src/sided.rt), which checks for
   standstill before its trial.
4. **Try the [cruise](math.md#a-change-of-speed-a-hold-a-change-of-speed).** [`fast/sided.direct`](../rattle/fast/src/sided.rt) joins the ramps at the speed limit or,
   where enabled, solves a quadratic for two acceleration holds. For a bounded row of lengths,
   [`fast/sided.shape`](../rattle/fast/src/sided.rt) and [`fast/sided.space`](../rattle/fast/src/sided.rt) can settle the cruise. The proof covers rounding,
   landing, limits and every earlier arrival within the target allowance. No further test runs.
   Otherwise a trial can be discarded early or checked for those properties by [`fast/near.right`](../rattle/fast/src/near.rt)
   or [`fast/sided.checked`](../rattle/fast/src/sided.rt).
5. **Search if needed.** With equal limits [`fast/near.fastest`](../rattle/fast/src/near.rt) tries a root, tests it and
   refines it if needed. [`fast/gaps.first`](../rattle/fast/src/gaps.rt) and its directional counterpart [`fast/gaps.first_sided`](../rattle/fast/src/gaps.rt)
   look for the first feasible time using the extreme distances at a given time. Near a jump
   the planner can retry with the permitted increase in limits.
6. **Position without jerk** takes a separate route. [`motion/checked.plain`](../rattle/motion/src/checked.rt) tries a rest formula.
   For ordinary equal limits [`fast/parabola.direct`](../rattle/fast/src/parabola.rt) tests a peak and whether it wins.
   [`fast/parabola.straight`](../rattle/fast/src/parabola.rt) handles blocked times. The general [`fast/parabola_plan.winding`](../rattle/fast/src/parabola_plan.rt)
   also handles directional limits. The search checks the resulting landing.

### Several joints

[`plan_axes`](../rattle/ffi/src/axes.rt) → [`AxesCall`](../rattle/ffi/specs/Axes.antt)

[`motion/axes.plan_axes`](../rattle/motion/src/axes.rt) checks the axes. For a line it solves one normalised rest move.
Otherwise it solves each rest move, stretches to the slowest and can retry a little later
if the rounded lengths do not fit.

[`plan_joints`](../rattle/ffi/src/joints.rt) → [`JointsCall`](../rattle/ffi/specs/Joints.antt)

1. [`ffi/joints.answer`](../rattle/ffi/src/joints.rt) reads the modes and timing. [`outside_joints/joints.plan_parts`](../rattle/outside_joints/src/joints.rt) allows
   for each recovery prefix as a wait. [`joint_modes/joints.motions`](../rattle/joint_modes/src/joints.rt) sends independent joints
   through the single planner. A lone synchronised joint with free timing can go alone too.
2. [`joint_modes/joints.group_found`](../rattle/joint_modes/src/joints.rt) tries shortcuts for free timing without waits, first for
   rest moves on a line and then for other rest moves. For a moving line [`group_motion/line.arrange`](../rattle/group_motion/src/line.rt) uses a reference joint.
   For a shared time [`group_motion/group.together`](../rattle/group_motion/src/group.rt) accounts for stationary joints, ramps
   and fixed times before calling [`group_motion/quick.plan`](../rattle/group_motion/src/quick.rt).
3. [`group_motion/quick.searched`](../rattle/group_motion/src/quick.rt) chooses [`fast/parabola_plan.plan_all`](../rattle/fast/src/parabola_plan.rt) without jerk,
   [`fast/group_all.plan_paced`](../rattle/fast/src/group_all.rt) or [`fast/group_all.plan_waiting`](../rattle/fast/src/group_all.rt) with jerk, and
   [`fast/mixed.plan_many`](../rattle/fast/src/mixed.rt) for a mixture. Start from the individual lower bounds and the requested
   timing. [`fast/search.meet`](../rattle/fast/src/search.rt) skips times blocked for any member, respecting the cycle grid if present. [`fast/parabola_group.meet`](../rattle/fast/src/parabola_group.rt) handles the simpler free case without jerk.
   Check the fit of each row in the time left after its wait. The group planner checks the
   common finish and combines the results with the independent moves. [`joint_modes/joints.first_leaves`](../rattle/joint_modes/src/joints.rt) checks for a limit violation after an early finish.

### Stopping and updating

| Entry and contract | Route |
|---|---|
| [`stop`](../rattle/ffi/src/online.rt) → [`HaltCall`](../rattle/ffi/specs/Online.antt) | [`outside/stop.stop`](../rattle/outside/src/stop.rt) tries an ordinary stop first and can retry with recovery. [`motion/stop.stop_counted`](../rattle/motion/src/stop.rt) tries the braking formula then the general speed problem with target speed and acceleration zero. |
| [`replan`](../rattle/ffi/src/lib.rt) → [`ReplanCall`](../rattle/ffi/specs/Lib.antt) | [`outside/replan.replan`](../rattle/outside/src/replan.rt) delegates to [`motion/replan.replan`](../rattle/motion/src/replan.rt) without a prefix. Check that the request still matches and the old sample at count times cycle agrees. Plan again. A matching remainder can be kept if there is no shorter replacement. |
| [`controller_init`](../rattle/ffi/src/online.rt) → [`InitCall`](../rattle/ffi/specs/Single.antt) <br> [`joints_controller_init`](../rattle/ffi/src/joints_online.rt) → [`InitCall`](../rattle/ffi/specs/JointsOnline.antt) | [`joint_loop/several.start`](../rattle/joint_loop/src/several.rt) checks the cycle and sets up empty memory. |
| [`controller_update`](../rattle/ffi/src/online.rt) → [`UpdateCall`](../rattle/ffi/specs/Single.antt) <br> [`controller_update_timed`](../rattle/ffi/src/online.rt) → [`TimedCall`](../rattle/ffi/specs/Single.antt) <br> [`joints_controller_update`](../rattle/ffi/src/joints_online.rt) → [`UpdateCall`](../rattle/ffi/specs/JointsOnline.antt) | [`ffi/online.serve`](../rattle/ffi/src/online.rt) adapts one joint to [`joint_loop/several.update`](../rattle/joint_loop/src/several.rt). While stopping, follow the stop. Otherwise follow unchanged commands or use [`joint_loop/slices.calculate`](../rattle/joint_loop/src/slices.rt) to send the changed set to [`outside_joints/timing.plan_joints_each`](../rattle/outside_joints/src/timing.rt). Sample before committing the new state. |
| [`controller_set_cycle`](../rattle/ffi/src/online.rt) → [`CycleCall`](../rattle/ffi/specs/Single.antt) <br> [`joints_controller_set_cycle`](../rattle/ffi/src/joints_online.rt) → [`CycleCall`](../rattle/ffi/specs/JointsOnline.antt) | [`joint_loop/several.set_cycle`](../rattle/joint_loop/src/several.rt) checks the new period and preserves elapsed time when changing clocks. |
| [`controller_stop`](../rattle/ffi/src/online.rt) → [`StopCall`](../rattle/ffi/specs/Single.antt) <br> [`joints_controller_stop`](../rattle/ffi/src/joints_online.rt) → [`StopCall`](../rattle/ffi/specs/JointsOnline.antt) | [`joint_loop/several.protective_stop`](../rattle/joint_loop/src/several.rt) plans from the commanded states. |
| [`controller_release`](../rattle/ffi/src/online.rt) → [`ReleaseCall`](../rattle/ffi/specs/Single.antt) <br> [`joints_controller_release`](../rattle/ffi/src/joints_online.rt) → [`ReleaseCall`](../rattle/ffi/specs/JointsOnline.antt) | [`joint_loop/several.release`](../rattle/joint_loop/src/several.rt) leaves stop mode. |

### Reading a motion and asking questions

| Entry and contract | Route |
|---|---|
| [`check`](../rattle/ffi/src/more.rt) → [`CheckCall`](../rattle/ffi/specs/More.antt) <br> [`check_axes`](../rattle/ffi/src/more.rt) → [`CheckAxesCall`](../rattle/ffi/specs/More.antt) | [`motion/reason.check`](../rattle/motion/src/reason.rt) or [`motion/reason.check_axes`](../rattle/motion/src/reason.rt) returns the first broken input rule without planning. |
| [`shortest_times`](../rattle/ffi/src/more.rt) → [`TimesCall`](../rattle/ffi/specs/More.antt) | [`motion/times.shortest_times`](../rattle/motion/src/times.rt) checks the axes and solves them separately, without stretching. |
| [`sample`](../rattle/ffi/src/lib.rt) → [`Samples`](../rattle/ffi/specs/Lib.antt) <br> [`move_sample`](../rattle/ffi/src/joints.rt) → [`Samples`](../rattle/ffi/specs/Joints.antt) <br> [`moves_sample`](../rattle/ffi/src/samples.rt) → [`SamplesCall`](../rattle/ffi/specs/Samples.antt) | [`ffi/lib.state_at`](../rattle/ffi/src/lib.rt) or [`ffi/joints.soon`](../rattle/ffi/src/joints.rt) tries a quick evaluation. [`ffi/samples.four`](../rattle/ffi/src/samples.rt) handles a batch. Fall back to selecting the prefix or main motion and evaluating the appropriate segment. [`motion/sample.sample_counted`](../rattle/motion/src/sample.rt) and [`shared_motion/sample.sample`](../rattle/shared_motion/src/sample.rt) give the exact state rounded once toward zero, using exact arithmetic when the quick rounding is uncertain. |
| [`duration`](../rattle/ffi/src/lib.rt) → [`Durations`](../rattle/ffi/specs/Lib.antt) <br> [`move_duration`](../rattle/ffi/src/joints.rt) → [`Durations`](../rattle/ffi/specs/Joints.antt) <br> [`moves_duration`](../rattle/ffi/src/spans.rt) → [`SpanCall`](../rattle/ffi/specs/Spans.antt) | [`outside/parts.duration`](../rattle/outside/src/parts.rt) or [`outside_joints/motion.duration`](../rattle/outside_joints/src/motion.rt) uses the main duration alone (rounded toward zero) or includes recovery (rounded up). [`outside_joints/span.span`](../rattle/outside_joints/src/span.rt) compares exact end times before reporting the earliest and latest. |
| [`recovery`](../rattle/ffi/src/lib.rt) → [`Recoveries`](../rattle/ffi/specs/Lib.antt) <br> [`move_recovery`](../rattle/ffi/src/joints.rt) → [`Recoveries`](../rattle/ffi/specs/Joints.antt) | [`outside/parts.recovery`](../rattle/outside/src/parts.rt) and [`outside_joints/motion.recovery`](../rattle/outside_joints/src/motion.rt) return zero without a prefix, otherwise its length rounded up. |
| [`jerk`](../rattle/ffi/src/more.rt) → [`JerkCall`](../rattle/ffi/specs/More.antt) <br> [`move_jerk`](../rattle/ffi/src/jerks.rt) → [`MoveJerkCall`](../rattle/ffi/specs/Jerks.antt) | [`outside/jerk.jerk`](../rattle/outside/src/jerk.rt) and [`outside_joints/jerk.jerk`](../rattle/outside_joints/src/jerk.rt) select the prefix or main motion and locate the active segment. |

The following questions require a motion without recovery. [`ffi/questions.direct`](../rattle/ffi/src/questions.rt) and
[`ffi/joints.unpacked_main`](../rattle/ffi/src/joints.rt) check this. A joint can have its own curve or share one.

| Entry and contract | Route |
|---|---|
| [`phases`](../rattle/ffi/src/phases.rt) → [`PhasesCall`](../rattle/ffi/specs/Phases.antt) <br> [`move_phases`](../rattle/ffi/src/phases.rt) → [`MovePhasesCall`](../rattle/ffi/specs/Phases.antt) | [`queries/phases.phases`](../rattle/queries/src/phases.rt) and [`queries/phases.motion_phases`](../rattle/queries/src/phases.rt) list the constant jerk pieces with times rounded toward zero. |
| [`extrema`](../rattle/ffi/src/questions.rt) → [`ExtremaCall`](../rattle/ffi/specs/Questions.antt) <br> [`move_extrema`](../rattle/ffi/src/questions.rt) → [`MoveExtremaCall`](../rattle/ffi/specs/Questions.antt) | [`queries/extrema.extrema`](../rattle/queries/src/extrema.rt) considers endpoints and turns, reversing the sign for the other extreme. Round the bounds outwards. |
| [`first_time_at`](../rattle/ffi/src/questions.rt) → [`FirstCall`](../rattle/ffi/specs/Questions.antt) <br> [`move_first_time_at`](../rattle/ffi/src/questions.rt) → [`MoveFirstCall`](../rattle/ffi/specs/Questions.antt) <br> [`first_time_at_speed`](../rattle/ffi/src/questions.rt) → [`SpeedCall`](../rattle/ffi/specs/Questions.antt) <br> [`move_first_time_at_speed`](../rattle/ffi/src/questions.rt) → [`MoveSpeedCall`](../rattle/ffi/specs/Questions.antt) | [`queries/first.first_time_at`](../rattle/queries/src/first.rt) and [`queries/first.first_time_at_speed`](../rattle/queries/src/first.rt) use [`queries/seek.seek`](../rattle/queries/src/seek.rt). Scan segments in order, including tangencies. Exact comparisons locate the first hit down to the floating-point time rounded down. |

## What is proved

[The specification](../spec/motion.md) says what every call promises, which contract or theorem stands behind it,
[by how much a motion may miss its limits and its target](../spec/motion.md#11-all-tolerances), and [what is not proved](../spec/motion.md#12-what-is-not-proved).
For a motion of `plan` these are the contract `safe` of [`plan`](../rattle/motion/src/plan.rt), spelled out in [`specs.Answer.Safe`](../rattle/motion/specs/Answer.antt), for
the limits and the end, and the contract of [the planner](../rattle/fast/specs/Clause.antt) for the least time. The other contracts are in
[`outside`](../rattle/outside/specs/Lib.antt) for a start outside the limits, [`joint_modes`](../rattle/joint_modes/specs/Lib.antt) and [`group_motion`](../rattle/group_motion/)
for several joints, and [`outside_joints`](../rattle/outside_joints/specs/Lib.antt) for several that start outside.

The jerk limit is proved for the exact acceleration until the motion ends, and not stated for the differences of rounded samples.

Using the library adds things that you have to trust on top of the proofs: the step that makes `libmotion.so`, the headers, the Python wrapper, and what a caller
passes in. [What no contract covers](trust.md#what-no-contract-covers) lists them, and the [platform limits](install.md#platform-limits) say what the machine has to be.

## What is missing

- **No position limits, collision checks or waypoints.** `extrema` says afterwards how far the motion of a joint goes. With several joints, nothing but `line=True` says where they go on
  the way.
- **The control loop for several joints does not shorten a motion that a joint keeps.** `replan` is for one joint. Nothing is proved about the position from one
  motion to the next when the input changes. A group on a line gets no new target off that line while it moves (`motion.NoLine`), and a stop brakes each joint by itself, not along the path.
- **The questions about a motion** ([its phases, how far it goes, when it is at a position or has a speed](#how-far-a-motion-goes-and-when-it-is-at-a-position)) **refuse a motion with a way back** as invalid: they are
  answered for motions that start within the limits. The duration, the states and the jerk are there for every motion.
- **Nothing proves that a rounding error never costs a detour.** The least time jumps at some targets, and next to them a rounding error of the target or of a start in motion decides between the short way and a long one.
  Proved is that a short motion that ends [close enough to the target to count](../spec/motion.md#promise-a-target-next-to-a-jump) is taken. How often a detour is left beyond that is [measured](../spec/motion.md#12-what-is-not-proved), not proved.
- **Limits that [differ by direction](#limits-for-each-direction) all have to be there, and where one that is read differs the joint has to start within them, for a stop only within those of the acceleration where they differ.** No limit may be infinite or 0, and there is no way back into such limits: [the list](../spec/motion.md#what-is-refused-with-limits-per-direction).
- **A motion can be missed.** The planner checks each motion that it finds and returns none that does not pass, so it can say `TrajectoryDuration` or `LimitRange`
  [although there is a motion](../spec/motion.md#2-inputs-limits-and-errors). That is rare, and measured. A stop from within limits above 0 is never missed: it is refused only if every stop takes more than 7000 s, or, without an acceleration limit, if it needs an acceleration of 1e9 or more (`LimitRange`). With neither an acceleration nor a jerk limit there is no shortest stop, and a joint in motion gets `Unbounded`.
- **Some infinite and zero limits are refused.** Joints on a line of which none has an acceleration or a jerk limit are refused with `LimitRange`; in time they have a motion.
  A joint that a zero limit leaves only one duration makes the group take that one, and if another joint cannot, the error is `TrajectoryDuration` without a joint. In C, `motion_plan_axes` needs limits in `[1e-6, 1e9)`; `motion_plan_joints` takes the others.
  Some moves with a limit left out are refused with `LimitRange`, because they might need 1e9 there
  ([which ones](../spec/motion.md#promise-a-missing-limit-is-no-limit)). A finite limit from 1e9 on is refused as invalid: write infinity for no limit.
- **Some states and targets close to the speed limit are refused** although a motion exists
  ([which ones](../spec/motion.md#what-is-accepted)). Velocity control has no speed limit.
- **Where a motion ends is bounded more loosely than how long it takes.** The [allowance](../spec/motion.md#11-all-tolerances)
  follows the size of the motion. It can exceed a very small distance if the joint is moving at the start or the end.
- **No running time is proved, only [a number of steps](../spec/motion.md#promise-the-work-is-bounded), and not for every call:** none for a call that plans, none for a stop with some infinite and zero limits or with a way back, and none for the loop for several joints as a
  whole. How long calls take is [measured](performance.md).
