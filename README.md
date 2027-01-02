# verified-trajectories

A library that plans the fastest motion of a robot joint from one state to another, within limits on speed,
acceleration and jerk. Several joints can arrive together. The math of the spec is proved in
[Lean](https://lean-lang.org), the program in [Rattle](https://github.com/anthropics/rattle). The result is a native
library for Python, C, C++ and Rust.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/blender-dark.gif">
  <img src="examples/media/blender-light.gif" width="900" alt="Rendered animation: a Unitree G1 humanoid takes a crate from a low belt and sets it down on a higher one, then a Franka arm moves orange parts from belt to belt, then a Shadow Hand counts from one to five, makes a fist and opens finger by finger, then a delta robot takes orange parts from a belt and sets them down on another in groups of four. A strip below shows the speed of each joint over time; all joints start and stop together except when the hand opens, and none passes its limit">
</picture>

<sub>Unitree G1 (29 joints), Franka arm (7 joints), Shadow Hand (20 drives) and a delta robot (3 motors), in real time,
rendered in Blender. Planned with [earlier programs](examples/README.md) of this repository. Nothing is simulated.
[Source](examples/blender/README.md), [delta robot within its torque limits](examples/delta/README.md),
[more robots](examples/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

## From the spec to the binary

1. The [spec](spec/motion.md) defines the limits, the target tolerances and what counts as a shorter motion.
2. [Lean](https://lean-lang.org) proves the [math over real numbers](lean/Trajectories/).
3. [Rattle](https://github.com/anthropics/rattle) checks proofs of the [planner](rattle/fast/) against contracts
   that account for rounding ([side by side](docs/lean-to-antt.md)).
4. The crates build with proof checking. Building `libmotion.so` compiles them together without proof checking.

The [basic idea](docs/math.md#1-one-idea-for-all-solvers) is to change to a speed, hold it, then change to the end speed.
With a jerk limit the changes can trace S-curves, and without one they can be straight ramps.
A formula answers common moves and gives the planner a starting point when it searches over durations.
The planner checks an answer before returning it unless the formula is proved to need no check.

## Usage

```python
"""Plan the fastest 1 m move from rest to rest, then sample it half a second in."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(move.duration, *move.sample(0.5))
```

```
1.4833333333333332 0.2583333333333333 1.0 0.0
```

The exact optimum is 89/60 s. Use `math.inf` for a missing speed limit with equal limits in both directions.
The [spec](spec/motion.md#promise-the-least-time-on-the-target) gives the end tolerances.

The same move is in [C++](examples/library/move.cpp) and [Rust](examples/library/move.rs).
See the [examples](examples/library/README.md#one-subject-each), the [library guide](docs/library.md) and the
[control loops](rattle/joint_loop/).

## What is proved

The [spec](spec/motion.md) states each promise precisely and names its exceptions.

- From a start within the limits, the motion stays within the stated bounds.
- The motion ends at the target within the [stated tolerances](spec/motion.md#11-all-tolerances).
- No comparable motion to the target is shorter by more than the stated margin.
- When a plan starts outside the limits, it first brings the joint back by the shortest way of its kind. With directional
  limits, recovery caps acceleration if the speed range is too narrow for a ramp from either acceleration limit to zero.
- The proofs also cover the contracts for stops, groups, control cycles and samples.

Tests cover how often motions are missed, repeatability of general plans, memory use in following cycles, and the
built library and its wrappers.
The guarantees rely on the spec, Lean, Rattle and the final build that recompiles the crates together without checking proofs.
The planner can miss a motion that exists, and no running time is proved ([trust notes](docs/trust.md),
[chapter 12 of the spec](spec/motion.md#12-what-is-not-proved)).

## Status

Work in progress. One joint can move to a target position or velocity, or brake to rest. Several joints can arrive
together from rest or in motion, including along a line. The [spec](spec/motion.md#9-limits-per-direction) says when
limits can differ by direction. The library plans without waypoints or position limits.
Open work is in the [issues](https://github.com/allwinlucious/verified-trajectories/issues).

## Building

The library targets x86-64-v3 Linux with glibc 2.34 or newer. See the [install guide](docs/install.md) for the archive and Python wheel
for a published version, or [build the library from source](docs/library.md#build-it) with the Rattle compiler.

To see something without building, replay a demo's recorded answers (needs Docker):

```sh
examples/run.sh rail
```

## Checking the proofs

```sh
cd lean
docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

See [docs/reproduce.md](docs/reproduce.md) for the Rattle checks and tests.

The proofs are only worth as much as what they state. Check the [spec](spec/motion.md) and the [contracts](statements/) yourself.

## Performance

Both libraries ran on the same core of an AMD Ryzen 7 9850X3D under Linux on WSL2.
Medians in µs with a jerk limit. Outside starts include recovery. Samples and queries use stored plans.
The directional timing covers wide speed ranges only. The [current replay](docs/performance.md#starts-outside-the-limits)
answers all 2,000 groups, including the 1,278 that need the cap.

| Call | Joints | Library | [Ruckig](https://github.com/pantor/ruckig) |
|---|---:|---:|---:|
| Moving to moving | 1 | 0.09 | 0.35 |
| Outside, equal limits (2,000 of 2,000) | 1 | 0.51 | 0.09 |
| Outside, directional limits (722 groups with wide ranges) | 7 | 7.29 | 2.93 |
| Cycle that follows | 7 | 0.38 | 0.081 |
| Cycle that replans | 7 | 2.40 | 3.25 |
| Sample all joints | 7 | 0.25 | 0.03 |
| Position extrema | 1 | 23.83 | 0.03 |
| First time at the midpoint | 1 | 10.77 | 0.07 |

[Full tables, common inputs, query setup and 99th percentiles](docs/performance.md)

## Folders

| Folder | What is in it |
|---|---|
| [`spec/`](spec/) | what the library has to do, in plain language |
| [`lean/`](lean/) | the math, proved about real numbers |
| [`rattle/`](rattle/) | the planner and the library, each crate with its contracts and proofs |
| [`statements/`](statements/) | what is proved about each crate, for reading |
| [`include/`](include/), [`python/`](python/) | the C and C++ headers, and the Python package |
| [`examples/`](examples/) | short programs that use the library, and the robot demos |
| [`tests/`](tests/) | exact checkers, random tests, tests from C, C++ and Rust, and programs that the contracts admit or refuse |
| [`docs/`](docs/) | the pages, with their pictures and measurements |
| [`packaging/`](packaging/), [`tools/`](tools/) | the release build, measurements, figures and helpers |

## License

[PolyForm Noncommercial](LICENSE). Commercial use needs a [paid license](COMMERCIAL.md). The Rattle skills in
[`.claude/skills/`](.claude/skills/) are Apache-2.0.

Not affiliated with Anthropic or the authors of Ruckig. Contains no Ruckig code.
