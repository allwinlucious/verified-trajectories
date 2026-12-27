# Installing the library (0.1.0)

A library that plans and samples the motion of one joint, or of any number of joints together. Using the packaged form needs no Rattle, Bazel or Lean.
Nothing is published yet: there is no release to download and no package index has it, so the two files come from
[making them yourself](#make-the-files).

| File | What is in it |
|---|---|
| `motion-0.1.0-linux-x86_64.tar.gz` | `lib/libmotion.so`, the C headers and `motion.hpp` in `include/`, the files for [CMake and pkg-config](#cmake-and-pkg-config), this guide, the licenses |
| `verified_trajectories_motion-0.1.0-py3-none-manylinux_2_34_x86_64.whl` | the Python package `motion` with the library inside, the licenses |

## Platform limits

- **x86-64 Linux only.** There is no macOS, Windows or ARM build. x86-64 emulation (Docker on an Apple silicon Mac)
  is used to develop and test it, and is not a supported target.
- **The processor must be x86-64-v3** (AVX2, FMA, BMI2: Intel Haswell or AMD Excavator, and later, though not every
  low-end model). Nothing checks this: on an older processor the program dies on an illegal instruction.
- **glibc 2.34 or newer** (RHEL 9, Ubuntu 22.04, Debian 12). No musl, so no Alpine.
- **The floating-point settings of the calling thread must be the default ones:** round to nearest, subnormals kept. Linking
  with `-ffast-math` or `-Ofast` can switch on flush-to-zero for the whole process. Every call checks this first, and under other settings it changes nothing
  and returns `MOTION_FLOAT_SETTINGS` ([what to do](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#changed-floating-point-settings)). Unmasked exceptions are not
  checked: they end the program with a signal.
- Call it from any thread, but not from a signal handler, and do not `longjmp` or unwind through a call. Calls on
  [one controller](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#once-per-control-cycle) must not overlap. After a `fork` in a program with several threads, do not call it in the child. (These are
  [Rattle's rules for foreign callers](https://github.com/anthropics/rattle/blob/main/rattle/compiler/backend/abi/ffi/README.md).)
- No bound on the time or memory of a call is proved, so it makes no real-time promise.

## License

Free for noncommercial use under
[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0), in the file `LICENSE`.
**Commercial use needs a paid license** (`COMMERCIAL.md`). Whoever gets a copy from you must get the license and its
`Required Notice:` line too. `libmotion.so` also contains code of Rattle's runtime and standard library, under
Apache-2.0 and the licenses of what that code adapts: see `licenses/rattle/`, which has the licenses and notices of
Rattle's repository, laid out as they are there; `rattle/NOTICE` in it is about that library. There is no warranty.

## Install

C and C++, in any folder that you may write to (here `/opt`, as root):

```sh
tar -xzf motion-0.1.0-linux-x86_64.tar.gz -C /opt
M=/opt/motion-0.1.0-linux-x86_64
g++ -std=c++17 -I"$M/include" app.cpp -L"$M/lib" -lmotion -Wl,-rpath,"$M/lib" -o app
```

### CMake and pkg-config

The unpacked folder can be moved anywhere, as a whole: its files find the library from where they are. In a CMake project,
with `-DCMAKE_PREFIX_PATH=/opt/motion-0.1.0-linux-x86_64`:

```cmake
find_package(motion 0.1 REQUIRED)
target_link_libraries(app PRIVATE motion::motion)
```

It asks for C++17 in a project with C++, and works in one with C alone. A version fits if its first two numbers are the ones asked
for and it is not older than that: 0.1.0 does not fit `find_package(motion 0.1.5)`. With pkg-config, which leaves the run path to you:

```sh
export PKG_CONFIG_PATH="$M/lib/pkgconfig"
g++ -std=c++17 app.cpp $(pkg-config --cflags --libs motion) -Wl,-rpath,"$(pkg-config --variable=libdir motion)" -o app
```

This command needs a folder without spaces in its path; CMake does not mind them.

### Rust and Python

Rust has no crate. Declare the C functions and structs as
[the example](https://github.com/allwinlucious/verified-trajectories/blob/main/examples/library/move.rs) does, then:

```sh
rustc --edition 2021 app.rs -L "$M/lib" -C link-arg=-Wl,-rpath,"$M/lib" -o app
```

Python 3.9 or newer, from the file (do not ask an index for it by name):

```sh
python3 -m venv venv
venv/bin/pip install --no-index ./verified_trajectories_motion-0.1.0-py3-none-manylinux_2_34_x86_64.whl
```

## API

A state is position, velocity and acceleration. Position is in any unit, time in seconds. A motion is planned once
and then sampled at any time. The library keeps nothing between calls.

### Python

```python
import motion

move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
move.duration       # seconds
move.sample(0.5)    # State(p, v, a) at t = 0.5
```

`plan(current, target, v_max, a_max, j_max=math.inf, control="position")` returns a `Trajectory`. It raises
`motion.InvalidInput` or `motion.TrajectoryDuration`, both subclasses of `motion.Error`; a joint with an infinite or a zero limit has
[three more](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#a-joint-without-a-limit-or-with-a-limit-of-zero).
`plan_axes(start, target, v_max, a_max, j_max, line=False)` plans any number of joints from rest to rest and returns one
`Trajectory` for each; every argument but `line` has one number for each joint.
`plan_joints(joints, min_duration=None, cycle=None)` plans any number of `motion.Joint(current, target, v_max, a_max, j_max=math.inf, control="position",
mode="time")`, each with its own mode, and returns one motion for each, to sample like a `Trajectory`. It can also raise `motion.NoLine` and
`motion.SpeedLimit`: [Several joints](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#several-joints).
`motion.replan(trajectory, count, cycle, ...)`, with the arguments of `plan` after these, is for a loop that plans in every cycle:
[Using the library](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#what-is-proved).
`motion.check` and `motion.check_axes` name the first rule that an input breaks, `Trajectory.jerk(t)` is the jerk, and
`motion.shortest_times` has the time each joint would need alone. `motion.__version__` is the version.

`motion.Controller(cycle)` is the same once per control cycle, with a protective stop, and
`motion.stop(current, v_max, a_max, j_max=math.inf)` is a stop as a `Trajectory`:
[Using the library](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#once-per-control-cycle).
`motion.JointController(cycle)` is the loop for a list of `motion.Joint`, with a stop of all of them.

### C++

[`motion.hpp`](https://github.com/allwinlucious/verified-trajectories/blob/main/include/motion.hpp) is one header for C++17 over the
C functions below: `motion::plan(input)` calls `motion_plan`. What can fail returns a `motion::Result`: ask it for `ok()`, or call
`value()`, which throws if there is none. Numbers for several joints come from `std::vector`, `std::array`, Eigen vectors and the
like: [From C++](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#from-c).

### C

[`motion.h`](https://github.com/allwinlucious/verified-trajectories/blob/main/include/motion.h) has the types and,
in `MOTION_VERSION`, the version.

| Function | What it does |
|---|---|
| `motion_plan(const motion_input *, motion_trajectory *)` | plans from `current` to `target` under `limits` |
| `motion_plan_axes(const motion_axis *, size_t count, uint32_t line, motion_trajectory *, size_t out_count)` | plans `count` joints together, from rest to rest, on a straight line if `line` is 1 |
| `motion_plan_joints(const motion_joint *, size_t count, const motion_joints_settings *, motion_move *, size_t out_count, uint64_t *cycles, uint32_t *joint)` | plans `count` joints, each with its own mode; the settings may be null for none, `cycles` gets the length in control cycles, `joint` the joint that an error is about, and both may be null |
| `motion_sample(const motion_trajectory *, double t, motion_state *)` | the state at `t >= 0` |
| `motion_duration(const motion_trajectory *, double *)` | the duration in seconds |
| `motion_recovery(const motion_trajectory *, double *)` | the time until which the motion may be past a limit: 0 for a start within them |
| `motion_move_sample(const motion_move *, double t, motion_state *)`, `motion_move_duration(const motion_move *, double *)`, `motion_move_jerk(const motion_move *, double t, double *)`, `motion_move_recovery(const motion_move *, double *)` | the same for one joint of `motion_plan_joints` |
| `motion_moves_duration(const motion_move *, size_t count, motion_span *)` | how long a whole plan of `motion_plan_joints` takes: when its first and its last joint end, and which these are |
| `motion_replan(motion_held *, uint64_t count, double cycle, const motion_input *)` | for a loop that plans in every cycle: keeps the rest of the motion held unless a new one is strictly shorter, the input asks for something else, or the state is not on it at `count * cycle`. Start with a zeroed `motion_held`, which only this function writes; `cycle` is the nominal period, not a measured one |
| `motion_jerk(const motion_trajectory *, double t, double *)` | the jerk from `t >= 0` on |
| `motion_check(const motion_input *, motion_reason *)` | the first rule that an input of `motion_plan` breaks, if any |
| `motion_check_axes(const motion_axis *, size_t count, uint32_t line, motion_reason *)` | the same for `motion_plan_axes`, with the joint |
| `motion_shortest_times(const motion_axis *, size_t count, double *times, size_t times_count)` | the time each joint would need alone |

Each returns `MOTION_OK`, `MOTION_INVALID_INPUT` or `MOTION_TRAJECTORY_DURATION` (with an infinite or a zero limit
also `MOTION_NO_MOTION`, `MOTION_UNBOUNDED` or `MOTION_LIMIT_RANGE`), `motion_plan_joints` also
`MOTION_NO_LINE` or `MOTION_SPEED_LIMIT` and `motion_replan` also `MOTION_KEPT`, and writes its output only on
`MOTION_OK`. Under [changed floating-point settings](#platform-limits) every one returns `MOTION_FLOAT_SETTINGS`. `motion_plan_joints`, `motion_joints_controller_update` and `motion_joints_controller_stop` write the joint, if it is not null, on every call, also on an error. A pointer must be null or point to a whole struct. Null is refused, except
where the headers allow it, as for `joint` of these three and `settings` and `cycles` of `motion_plan_joints`. Set `control` to `MOTION_POSITION` or
`MOTION_VELOCITY`; `INFINITY` is in `<math.h>`. A `motion_trajectory` is plain data that may be copied, but only
`motion_plan`, `motion_replan` and `motion_plan_axes` should fill it in, as only `motion_plan_joints` a `motion_move`, and it is not a format to store or pass between versions.

[`motion_controller.h`](https://github.com/allwinlucious/verified-trajectories/blob/main/include/motion_controller.h)
declares and explains the control loop and the protective stop, with the same status codes, and
[`motion_joints_controller.h`](https://github.com/allwinlucious/verified-trajectories/blob/main/include/motion_joints_controller.h)
those for several joints.

[`motion_queries.h`](https://github.com/allwinlucious/verified-trajectories/blob/main/include/motion_queries.h) answers questions
about a `motion_trajectory`, and with `motion_move_` for `motion_` the same about a `motion_move`, a joint of `motion_plan_joints`:

| Function | What it does |
|---|---|
| `motion_extrema(const motion_trajectory *, motion_range *)` | the least position, rounded down, and the greatest, rounded up, each with the first time there |
| `motion_first_time_at(const motion_trajectory *, double position, double after, motion_instant *)` | the first time from `after` on at which the motion is at `position`; `found` is 0 if there is none |
| `motion_first_time_at_speed(const motion_trajectory *, double speed, double after, motion_instant *)` | the same for a speed, with its sign |
| `motion_phases(const motion_trajectory *, motion_phase_list *)` | the pieces of constant jerk: start, length, jerk, and the state at the start of each |

### Inputs and results

- Limits are in `[1e-6, 1e9)`. Each may instead be infinity, for no limit, or 0, for what must never change
  ([more](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#a-joint-without-a-limit-or-with-a-limit-of-zero)), but not in `motion_plan_axes`, and for joints that arrive together
  [not every kind](https://github.com/allwinlucious/verified-trajectories/blob/main/spec/unlimited-and-zero-limits.md#joints-that-arrive-together) is possible.
- With `j_max` infinite the target acceleration must be 0 and the current one is ignored.
- Velocity control reaches the target velocity and acceleration, and ignores the target position and `v_max`.
- States and targets must respect the limits (the current state to within a relative `1e-12`).
- With a jerk limit, position control also refuses, even where a motion exists, a current state whose speed once its
  acceleration is brought to zero (`v + a |a| / (2 j_max)`) is past `v_max`, and a target whose speed before its
  acceleration was built up from zero (`v - a |a| / (2 j_max)`) is past it.
- A motion longer than 7000 s is refused.
- Samples are rounded toward zero. After the end, the target acceleration is held, so a non-zero target acceleration
  or velocity carries the state on past the target and, in time, past the limits.

## What is proved

The proofs cover every motion that `plan` returns, also inside the controller: it keeps the acceleration and, in position control, the velocity
limit (with `2·10⁻¹²` of relative room, the velocity one until the motion ends) and the jerk limit (with `10⁻¹²`), and ends on the
target within stated tolerances. The jerk limit is proved for the exact acceleration until the motion ends, not for
differences of the rounded samples. Where the least time jumps, `plan` may answer for the end of a short motion that is a rounding error off
the target, or raise the limits by a hair within those bounds; that this always avoids a detour is tested, not proved ([what is missing](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#what-is-missing)). The exact statements and what they leave out are in
[Using the library](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/library.md#what-is-proved).

No proof covers the step that compiles and joins the proved code into `libmotion.so`, the headers (`motion.hpp` too), the Python wrapper, your own
declarations, or the packaging script. The script packages only a library that it has just had Bazel build from the
checkout, which checks the proofs; it trusts the Rattle sources and compiler that it finds in `build/rattle-src`.

## Make the files

In a checkout of the repository or an unpacked archive of it, on x86-64 Linux or emulated, with git, curl and Docker, and about 8 GB of free memory.
The first command downloads Rattle's sources and compiler, pinned by SHA-256, into `build/rattle-src`. The second builds
the library, checking its proofs, and packages it into `build/release/` with `SHA256SUMS`: 6 to 10 minutes
on 16 processors, each time, since no earlier proof is used. The third installs the files in clean containers without network and runs the Python, C++ and Rust examples.
The second needs the network the first time, when Docker builds its image and Bazel downloads the build rules that it uses, with the sums in `rattle/MODULE.bazel.lock`. The third needs it for the images of its containers.
The files belong to root, as the container's user; reading and copying them needs no rights.

```sh
tools/fetch_rattle.sh
docker compose run --rm rattle python3 tools/release.py
tools/release_smoke.sh
```

CI tries both on each pull request and after each merge, with the proofs that the run has at hand, on a pull request mostly ones that a run on main made ([`--disk-cache`](https://github.com/allwinlucious/verified-trajectories/blob/main/docs/trust.md#the-tools)), and publishes nothing.
