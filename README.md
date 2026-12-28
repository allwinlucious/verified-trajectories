# verified-trajectories

A formally verified trajectory generation library for robots. It computes the fastest motion from one state to another
within a joint's velocity, acceleration and jerk limits.

Every solver starts as a [spec](spec/motion.md) in plain language. The math is proved in [Lean](https://lean-lang.org), the code is
written in [Rattle](https://github.com/anthropics/rattle) and proved to do what the spec says. The result is an ordinary
native library, callable from Python and C.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/blender-dark.gif">
  <img src="examples/media/blender-light.gif" width="900" alt="Rendered animation: a Unitree G1 humanoid takes a crate from a low belt and sets it down on a higher one, then a Franka arm moves orange parts from belt to belt, then a Shadow Hand counts from one to five, makes a fist and opens finger by finger, then a delta robot takes orange parts from a belt and sets them down on another in groups of four. A strip below shows the speed of each joint over time; all joints start and stop together except when the hand opens, and none passes its limit">
</picture>

<sub>Unitree G1 (29 joints), Franka arm (7 joints), Shadow Hand (20 drives) and a delta robot (3 motors), in real time,
rendered in Blender. Planned with [`multi_axis`](rattle/multi_axis/) and
[`position_jerk`](rattle/position_jerk/). Nothing is simulated. [Source](examples/blender/README.md),
[delta robot within its torque limits](examples/delta/README.md), [more robots](examples/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

## Proved, tested, assumed

| Status | What |
|---|---|
| Proved, but for the planner | From a start within the limits, `plan` (one joint) and `plan_axes` (joints at rest; with `line`, on the line) take no longer than the fastest motion there is, up to a stated rounding error. `plan` can take much less where the least time jumps, by missing a limit or the target by a rounding. From outside the limits, `plan` first gets back within them. In general that way back is not the shortest of all: it is compared with ways that take the excess of the acceleration away at the full jerk ([the exact promise](spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind)). |
| Proved, but for the planner | From a start within the limits, the motion of `plan` keeps the acceleration and jerk limits, and in position control the speed limit, until it ends, and reaches the target (in velocity control a velocity, not a position), each up to a stated allowance. |
| Proved | The same input gives the same bits in `sample`, `duration`, a stop from within limits that are equal in both directions and a one-joint control cycle that follows its motion, among others. |
| Proved | For one joint, a stop from within the limits and such a control cycle report a number of steps with a proved upper limit (a stop not with limits per direction, nor with every infinite or zero limit). No running time is proved. |
| Tested only | The C and C++ headers, the Python wrapper, the shared library as built, the same bits from `plan`, `plan_axes` and `plan_joints`, that the reported steps are all the steps, and that a following control cycle asks for no memory. |
| Assumed | The specs and contracts say the right thing: a proof only shows that the code meets them. |
| Assumed | The tools are sound: Rattle and its proof language AnTT (a research preview), and the step that joins the shared library. |
| Assumed | An x86-64-v3 processor, Linux, the default floating-point settings, and valid pointers and declarations from the caller. |

[Details](docs/trust.md)

## How it works

Each solver goes through the same steps:

1. **Spec.** A [document](spec/motion.md) says what the solver has to do: the inputs, the limits, what "fastest" means, how much
   rounding error is allowed. For example: "no motion within the limits takes less than `T*`".
2. **Lean proof.** The spec is turned into [theorems](lean/Trajectories/) about real numbers, which are then proved. This
   settles whether the math is right, separately from any code.
3. **Rattle code.** Rattle looks like Rust, but a function can carry a contract. The theorem becomes a contract that also
   covers floating-point rounding, and the [solver](rattle/) is written together with its proof.
4. **Binary.** The compiler checks the proof and only then emits machine code. If the code and the contract disagree,
   there is no binary.

[docs/lean-to-antt.md](docs/lean-to-antt.md) shows the theorems next to the contracts. The solvers were written
[without access to other planners' source](docs/reproduce.md#clean-room).

## Folders

| Folder | What is in it |
|---|---|
| [`spec/`](spec/) | what every solver has to do, in plain language |
| [`lean/`](lean/) | the math, proved about real numbers |
| [`rattle/`](rattle/) | the solvers and the library, each crate with its contract and its proof |
| [`statements/`](statements/) | what is proved about each crate, for reading |
| [`include/`](include/), [`python/`](python/) | the C and C++ headers, and the Python package |
| [`examples/`](examples/) | short programs that use the library, and the robot demos |
| [`tests/`](tests/) | `checks`: exact checkers of the solvers and the library; `unit`: the tests of those checkers and of the tools; `random`: random tests; `interfaces`: tests from C, C++ and Rust; `attacks` and `refused`: programs, most of them wrong, that show what the contracts admit and refuse; `programs`: a test program that counts memory requests; `ruckig`: the same inputs given to Ruckig |
| [`docs/`](docs/) | the pages, with their pictures in `media` and the raw measurements in `data` |
| [`packaging/`](packaging/) | what builds and checks a release |
| [`tools/`](tools/) | measurements, figures and helpers |

## Usage

```python
"""Plan the fastest 1 m move from rest to rest, then sample it half a second in."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(move.duration, *move.sample(0.5))
```

```
1.4833333333333332 0.2583333333333333 0.9999999999999999 0.0
```

The exact optimum is 89/60 s. There is also a C API: the same example in [C++](examples/library/move.cpp) and
[Rust](examples/library/move.rs).
[Eleven short examples](examples/library/README.md#one-subject-each) in Python and C++ go from one joint and a control loop to joints together, stops, limits, questions about a motion and errors
(the one about your own vector types is only in C++). See
[docs/library.md](docs/library.md) for the rest.

## Status

Work in progress. One joint works from any state, to a position, a velocity or a stop. Several joints, at rest or
already moving, arrive together. A joint that starts outside its limits first gets back within them, and joints on a line do so along it; with limits per direction this is [not possible yet](spec/motion.md#what-is-refused). Joints can have separate
limits for each direction, also when they arrive together. There are no waypoints and no position limits. [docs/trust.md](docs/trust.md) lists what is proved today, and
open work is in the [issues](https://github.com/allwinlucious/verified-trajectories/issues).

## Performance

Time per call for one joint, next to [Ruckig](https://github.com/pantor/ruckig) on the same inputs:

| | this library | Ruckig |
|---|---:|---:|
| velocity | 6.7 ns | 29 ns |
| velocity, jerk-limited | 14 ns | 59 ns |
| position, rest to rest | 13 ns | 55 ns |
| position, rest to rest, jerk-limited | 31 ns | 144 ns |
| stop | 26 ns | 61 ns |

These are special cases with a solver of their own, timed without the library around it, while Ruckig runs its general one. Called through
the C interface the library is slower than Ruckig: 2.9 µs against 0.13 µs for a jerk-limited move of a joint that is already moving, and
100 µs against 3.0 µs for seven such joints that arrive together.
[Setup and all numbers](docs/performance.md), [accuracy](docs/performance.md#the-eight-binaries-over-their-whole-input-range).

## Building

x86-64 Linux only. There are no prebuilt packages yet, so you need the Rattle compiler:
[build instructions](docs/library.md#build-it).

To see something without building, replay a recorded demo (needs Docker):

```sh
examples/run.sh rail
```

## Checking the proofs

```sh
cd lean
docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

This checks the Lean part and downloads about 5 GB. [docs/reproduce.md](docs/reproduce.md) has the commands for the Rattle
part and the tests. CI checks all proofs after every merge, and on a pull request those that it could change.

What you should check yourself are the [spec](spec/motion.md) and the [contracts](statements/): the proofs are only worth as much as what they prove. You also have
to trust Lean and Rattle themselves (Rattle is a research preview, not meant for production), and the thin C, C++ and
Python wrappers, which are tested but not proved. **The proofs of the library are not finished.** One planner in floating point, `rattle/fast`, answers `plan`
and most groups of joints. It checks each of its answers once, and nothing plans behind it. Its own goals are open, and so are those of the six functions that call it: `jerk`, `plain`
and `velocity` in `rattle/motion/src/checked.rt`, `plan`, `smooth` and `turned` in `rattle/group_motion/src/quick.rt`. What is proved about the rest of the library
takes their contracts as given, and `.github/rattle_proofs.sh` refuses these crates until the last goal is closed. For speed control under a jerk limit, for a
missing limit and for groups those contracts still describe exact answers, which this planner does not give to the last digit: until they are restated, nothing is proved there. One test, `tests/programs/cycle_cost`, which counts memory requests, is built without proofs and is no part of the library. See [docs/trust.md](docs/trust.md).

## License

[PolyForm Noncommercial](LICENSE). Commercial use needs a [paid license](COMMERCIAL.md). The Rattle skills in
[`.claude/skills/`](.claude/skills/) are Apache-2.0.

Not affiliated with Anthropic or the authors of Ruckig. Contains no Ruckig code.
