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
rendered in Blender. Planned with [earlier programs](examples/README.md) of this repository. Nothing is simulated. [Source](examples/blender/README.md),
[delta robot within its torque limits](examples/delta/README.md), [more robots](examples/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

## From the spec to the binary

1. Spec: [a document](spec/motion.md) says in plain language what a motion has to do. It names the limits, what
   "fastest" means, and how far the end may miss the target.
2. Lean: the math is stated as [theorems](lean/Trajectories/) about real numbers, and proved.
3. Rattle: it looks like Rust, and a function can carry a contract. The contracts state the same promises with
   floating-point rounding, and the [planner](rattle/fast/) is proved against them
   ([side by side](docs/lean-to-antt.md)).
4. Binary: the compiler checks every proof of the crates before it compiles them. The step that joins them into
   `libmotion.so` compiles them again and checks no proof.

All of it rests on one formula: change to a speed, hold it, change to the end speed. The jerk limit `J` appears in it
only as the number `1/J`, and with `1/J = 0` the seven phases of an S-curve become the three of a trapezoid
([docs/math.md](docs/math.md#1-one-idea-for-all-solvers)). Most requests without a jerk limit are answered by the
formula directly. The others search over durations for the first one that is possible. There is one planner, in
floating point. It checks an answer before it returns it, unless its formula is proved to need no check.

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

The exact optimum is 89/60 s. Give each joint the speed limit it has, and `math.inf` for none. How far a motion may
miss its target is a share of that limit ([spec, chapter 3](spec/motion.md#promise-the-least-time-on-the-target)).

The same example is there in [C++](examples/library/move.cpp) and [Rust](examples/library/move.rs).
[Eleven short examples](examples/library/README.md#one-subject-each) in C++, ten of them in Python too, cover control
loops, joints together, stops, limits, questions about a motion and errors. The control loops for one joint and for
several rest on one crate, [`rattle/joint_loop`](rattle/joint_loop/).
[docs/library.md](docs/library.md) has the rest.

## What is proved

| | In plain words |
|---|---|
| Proved | From a start within the limits, a planned motion keeps them at every rational time and ends at the target, within the [stated tolerances](spec/motion.md#11-all-tolerances). |
| Proved | Up to a stated margin, no motion within the limits that ends on the target is shorter. On a line this compares motions along the line. |
| Proved | A start outside the limits first gets a way back into them, the shortest of its kind. The limits do not hold on the way back. |
| Proved | The library around the planner: `plan`, `plan_axes`, `stop`, groups, the control loop and `sample`. |
| Proved | The planner may find no answer, and then says only that. A motion it gives takes at most 7000 s. |
| Proved | The same input gives the same bits in `sample`, `duration`, `stop` and a control cycle that follows its motion. |
| Tested | How rarely the planner finds no answer although a motion exists, and that `plan`, `plan_axes` and `plan_joints` give the same bits. |
| Tested | The C and C++ headers, the Python wrapper, the shared library as built, and that a following control cycle asks for no memory. |
| Assumed | That the spec says the right thing, and that Lean, Rattle and its proof language AnTT (a research preview) are sound. |
| Assumed | The step that joins the shared library, an x86-64-v3 processor, Linux, the default floating-point settings, and valid pointers and declarations from the caller. |

No running time is proved. [docs/trust.md](docs/trust.md) has the details, [chapter 12 of the spec](spec/motion.md#12-what-is-not-proved) the list.

## Status

Work in progress. One joint goes from any state to a position, a velocity or a stop. Several joints arrive together,
from rest or in motion. Limits may differ by direction. A joint outside its limits first gets back within them, if its
limits are the same in both directions. There are no waypoints and no position limits. Open work is in the [issues](https://github.com/allwinlucious/verified-trajectories/issues).

## Building

x86-64 Linux only. There are no prebuilt packages yet, so you need the Rattle compiler:
[build instructions](docs/library.md#build-it).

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

This checks the Lean part and downloads about 5 GB. [docs/reproduce.md](docs/reproduce.md) has the commands for the
Rattle part and the tests. CI checks all proofs after every merge, and on a pull request those that it could change.

The proofs are only worth as much as what they state. Check the [spec](spec/motion.md) and the [contracts](statements/) yourself.

## Performance

[docs/performance.md](docs/performance.md) has the setup and the numbers, next to [Ruckig](https://github.com/pantor/ruckig)
on the same inputs. They are older than the present planner and will be measured again.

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
