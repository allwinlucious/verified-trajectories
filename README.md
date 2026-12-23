<div align="center">

# verified-trajectories

**AI agents wrote this robot motion code, and machine-checked proofs say what it does.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-666666)](LICENSE)

<a href="examples/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/rail-dark.gif">
  <img src="examples/media/rail-light.gif" width="900" alt="A camera carriage on a linear rail, moved by the recorded answers of the verified one-joint binaries. Beside it: the camera's path in 3D, and position, velocity, acceleration and jerk within their limits">
</picture>
</a>
</div>

A motion planner decides how a robot joint speeds up and slows down. If it is wrong, the robot jerks, breaks a limit
or crashes, and tests can only sample its answers. So here **AI agents prove the math, carry it into
[Rattle](https://github.com/anthropics/rattle), and build binaries proved to meet the specs they were written from.**

> **All ten binaries take the specs' current input range**: limits below `1e9` and moves of at most `7e3 s`, and they
> refuse the rest with an error. Each spec's status paragraph says what its binary's proof covers.

```mermaid
flowchart LR
    S["<b>Spec</b><br/>what must be true,<br/>in physics terms"]
    L["<b>Lean proof</b><br/>no motion within the<br/>limits is faster"]
    R["<b>Rattle code + AnTT proof</b><br/>the code finds that motion,<br/>rounding included"]
    B["<b>x86-64 binary</b><br/>proved to do<br/>what the code says"]
    T["<b>Tests</b><br/>714,391 cases,<br/>exact reference times"]
    S --> L -->|"theorem restated<br/>and proved again"| R -->|"Rattle's verified<br/>backend"| B
    S -->|"written from<br/>the spec alone"| R
    S --> T
    B --> T
```

## Fastest, as a theorem

Each of these moves, computed by the binaries, pushes against its limits. **No motion within the limits is faster**,
and the returned duration is within a proved rounding error of that optimum.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/moves-dark.png">
  <img src="docs/media/moves-light.png" width="900" alt="Velocity, acceleration and jerk over time for three moves computed by the verified binaries, each with its limits as dashed lines: 1 m from rest to rest in 1.483 s; a joint moving forward that must reach a target behind it in 1.084 s; an emergency stop while still speeding up in 0.517 s. Every curve stays within its limits">
</picture>

The bounds are at most 8 parts in 2⁵², about 2 femtoseconds on a one-second move. On 714,391 cases, run on x86-64
emulated on an ARM Mac, every answer passed its strict checker and every fastest duration stayed inside its bound
([evaluation](https://github.com/allwinlucious/verified-trajectories/wiki/Evaluation)). Two binaries are not in these
figures and have their own tests: the jerk-limited one for [any state](rattle/position_jerk_general/NOTES.md#tests)
and the one for [several joints](rattle/multi_axis/NOTES.md#tests).

**Speed**, on a native x86-64 PC ([benchmark](docs/benchmark.md)): the five solvers without a general start state take
8 to 31 ns a call (Ruckig: 29 to 144 ns). The three for moving states are slower: in that run 38 to 150 µs end to
end, against about 3 µs. The two that took over 100 µs have since been made 30 to 40 times faster
([measured](docs/moving-states-speed.md#velocity-and-position-from-any-state) on another machine). The any-state
jerk-limited solver takes 0.1 to 0.4 ms a call on average ([measured](docs/general-solver-speed.md#done-the-first-two-steps)
on a server), and 14 ms on the slowest input found.

## Use it from Python, Rust or C

[`rattle/motion`](rattle/motion/) is one library over the solvers below, for one joint: `plan` a motion, then
`sample` it at any time. It picks the solver that fits the input.

```python
import motion

# one joint: (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=4, j_max=30)
move.duration      # 1.3833333333333333 s
move.sample(0.5)   # State(p=0.3083333333333333, v=0.9999999999999999, a=0.0)
```

**No theorem says that the sampled motion stays within the limits or ends on the target.** What is proved: `plan`
answers as the solver for that input does, under that solver's proved contract, and `sample` returns the exact state
of the planned phases, rounded toward zero. The tests check the limits and the end state at about a hundred times of
each motion they plan, and a test is not a proof. There is no control loop yet, and the
[spec](spec/library-and-online-loop.md#the-first-version) lists the other differences.

Leave out `j_max` for no jerk limit, or pass `control="velocity"` to reach a target velocity instead. Inputs with no
answer raise `motion.InvalidInput` or `motion.TrajectoryDuration`. Build the shared library once (x86-64 Linux, or
emulated; needs the Rattle compiler, see
[reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It)) and run:

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
    //motion //ffi:motion_ffi //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
docker compose run --rm -e PYTHONPATH=python rattle python3 your_script.py
```

C and C++ include [`include/motion.h`](include/motion.h) and link the same file. Rust depends on `//motion`.

## What works, and what does not yet

Nine verified binaries each solve one problem for **one joint**:

| The binary computes the fastest… | No jerk limit | Jerk limit |
|---|---|---|
| change of velocity | [`velocity`](rattle/velocity/) | [`scurve`](rattle/scurve/), [`velocity_state`](rattle/velocity_state/) (from any state) |
| move, rest to rest | [`position`](rattle/position/) | [`position_jerk`](rattle/position_jerk/) |
| move, between moving states | [`position_state`](rattle/position_state/) (from any state) | [`position_jerk_general`](rattle/position_jerk_general/) (from any state), [`position_jerk_state`](rattle/position_jerk_state/) (zero end accelerations) |
| emergency stop | | [`brake`](rattle/brake/) |

A tenth, [`multi_axis`](rattle/multi_axis/NOTES.md), moves **several joints** from rest to rest under jerk limits,
finishing together. On a straight line in joint space, all joints share the same phase times. With each joint on its
own path, the proved durations agree within a factor `1 + 2⁻⁵²`, not exactly, and no theorem says that motions of one
exactly equal duration exist. It plans four of the five [robot demos](examples/README.md).

**Not yet:**

- **No control loop.** The library plans and samples. Replanning from cycle to cycle, position extrema and the other
  parts of the [library spec](spec/library-and-online-loop.md) are not built.
- **Several axes only from rest to rest.** Synchronizing moving axes, and blends through a corner, have
  [math, partly proved](docs/math.md). The `motion` library plans one axis; `multi_axis` is not part of it.
- **Worse than Ruckig in places** ([comparison](docs/ruckig-comparison.md)). The stop's duration is less accurate, and
  at very large limits end states miss the target by more (up to 0.002, inside the proved tolerance). Nothing is proved
  about running time.

## Try it

With Docker, from a clone of this repository:

```sh
# the checkers that judge the binaries reject bad answers
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*_checker.py'

# check the math (downloads about 5 GB)
cd lean && docker compose run --rm lean sh -c 'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

CI builds and proves all the Rattle crates and the library too, and tests the library from Python against Ruckig's
durations. To build them yourself, see
[reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It).

## What you have to trust

The proofs are machine-checked, so you need not read them. You do have to trust the **statements** (specs, theorems,
contracts), the **hand-made step from Lean to AnTT**, and the **checkers** (Lean's kernel and Rattle, a research
preview). The contracts cover the solver functions, not the text input and output around them, and not speed.
Each binary's and the library's statement is recorded in [`statements/`](statements/), and CI fails if a contract or a
definition it uses changes without the record ([what that leaves out](tools/statements.py)).

Using the library adds things no proof covers: the step that joins the proved crates into `libmotion.so`
(`rattle_join`), the hand-written [header](include/motion.h) and [Python wrapper](python/motion/__init__.py), the
pointers and structs a caller passes in, and the reading of each solver's phases that `sample` relies on (above).
[The full list](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity) says what
else is assumed.

## Read more

- [Method](https://github.com/allwinlucious/verified-trajectories/wiki/Method): how agents prove and build it, with one guarantee followed from Lean to AnTT to Rattle code
- [Robot demos](https://github.com/allwinlucious/verified-trajectories/wiki/Robot-Demos) and [their code](examples/README.md): four of the five are planned by verified binaries
- [Conclusion and future work](https://github.com/allwinlucious/verified-trajectories/wiki/Conclusion-and-Future-Work) and [progress log](docs/progress.md)

This project is independent, and not affiliated with Anthropic or with Ruckig's authors. It contains no Ruckig code.
Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md). Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0.
