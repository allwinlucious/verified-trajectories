<div align="center">

# verified-trajectories

**AI agents wrote this robot motion code, and machine-checked proofs say what it does.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-666666)](LICENSE)

<a href="examples/rail/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/rail-dark.gif">
  <img src="examples/media/rail-light.gif" width="900" alt="A camera carriage on a linear rail, moved by the recorded answers of the proved one-joint binaries. Beside it: the camera's path in 3D, and position, velocity, acceleration and jerk within their limits">
</picture>
</a>

**Camera rail, 1 joint.** Planned by our proved binaries `position_jerk` and `position_jerk_state`.

<table>
<tr>
<td width="50%" valign="top">

<a href="examples/two_joint_arm/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/two_joint_arm-dark.gif">
  <img src="examples/media/two_joint_arm-light.gif" width="440" alt="A two-joint arm draws the five points of a star. Planned by the proved binary multi_axis">
</picture>
</a>

<b>Two-joint arm</b><br>Planned by our proved <code>multi_axis</code>.
</td>
<td width="50%" valign="top">

<a href="examples/franka/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/franka-dark.gif">
  <img src="examples/media/franka-light.gif" width="440" alt="A Franka arm moves two cubes between two pedestals. Planned by the proved binary multi_axis">
</picture>
</a>

<b>Franka arm, 7 joints</b><br>Planned by our proved <code>multi_axis</code>.
</td>
</tr>
<tr>
<td width="50%" valign="top">

<a href="examples/humanoid/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/humanoid-dark.gif">
  <img src="examples/media/humanoid-light.gif" width="440" alt="A humanoid raises its arms, squats, turns and waves. Planned by the proved binary multi_axis">
</picture>
</a>

<b>Unitree G1 humanoid, 29 joints</b><br>Planned by our proved <code>multi_axis</code>. It does not balance.
</td>
<td width="50%" valign="top">

<a href="examples/gantry/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/gantry-dark.gif">
  <img src="examples/media/gantry-light.gif" width="440" alt="A gantry picks three boxes and stacks them. Planned by Ruckig, not by our proved code">
</picture>
</a>

<b>Gantry, 3 axes</b><br><b>Planned by Ruckig</b>, our test oracle, not by our proved code.
</td>
</tr>
</table>

</div>

Kinematic playback in MuJoCo: nothing is simulated and collisions are not checked. The proofs cover the solver
functions, not the playback or the plots. Each demo has one [short script](examples/README.md): robot, limits, moves.

## What this is

A motion planner decides how a robot joint speeds up and slows down. If it is wrong, the robot jerks, breaks a limit
or crashes, and tests can only sample its answers. So here **AI agents prove the math, carry it into
[Rattle](https://github.com/anthropics/rattle), and build binaries proved to meet the specs they were written from.**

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
  <img src="docs/media/moves-light.png" width="900" alt="Velocity, acceleration and jerk over time for three moves computed by the proved binaries, each with its limits as dashed lines: 1 m from rest to rest in 1.483 s; a joint moving forward that must reach a target behind it in 1.084 s; an emergency stop while still speeding up in 0.517 s. Every curve stays within its limits">
</picture>

Eight of the binaries also pass 714,391 test cases against exact reference times
([evaluation](https://github.com/allwinlucious/verified-trajectories/wiki/Evaluation)). The any-state jerk-limited
one and the several-joint one [have](rattle/position_jerk_general/NOTES.md#tests)
[their own](rattle/multi_axis/NOTES.md#tests).

## Call it from Python, C++ or Rust

[`rattle/motion`](rattle/motion/) is one library over the solvers, for one joint: `plan` a motion, then `sample` it.
The same move in all three, built and run by CI:

<details open>
<summary><b>Python</b> (<a href="examples/library/move.py">move.py</a>)</summary>

```python
"""Plan the fastest 1 m move from rest to rest, then sample it half a second in."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=4, j_max=30)
print(move.duration, *move.sample(0.5))
```

</details>
<details>
<summary><b>C++</b> (<a href="examples/library/move.cpp">move.cpp</a>)</summary>

```cpp
// Plan the fastest 1 m move from rest to rest, then sample it half a second in.
#include <cstdio>
#include "motion.h"

int main() {
    motion_input input{};
    input.control = MOTION_POSITION;
    input.current = {0, 0, 0};  // position, velocity, acceleration
    input.target = {1, 0, 0};
    input.limits = {1, 4, 30};  // v_max, a_max, j_max

    motion_trajectory move;
    motion_state state;
    double duration;
    if (motion_plan(&input, &move) != MOTION_OK || motion_duration(&move, &duration) != MOTION_OK ||
        motion_sample(&move, 0.5, &state) != MOTION_OK)
        return 1;
    std::printf("%.17g %.17g %.17g %.17g\n", duration, state.p, state.v, state.a);
}
```

</details>
<details>
<summary><b>Rust, through the C interface</b> (<a href="examples/library/move.rs">move.rs</a>)</summary>

```rust
//! The fastest 1 m move from rest to rest, sampled at 0.5 s, through include/motion.h.
#[repr(C)] struct State { p: f64, v: f64, a: f64 }
#[repr(C)] struct Limits { v_max: f64, a_max: f64, j_max: f64 }
#[repr(C)] struct Input { control: u32, current: State, target: State, limits: Limits }
#[repr(C)] struct Trajectory { row: u32, flip: u32, words: [u64; 13] }

#[link(name = "motion")]
extern "C" {
    fn motion_plan(input: *const Input, out: *mut Trajectory) -> u32;
    fn motion_duration(trajectory: *const Trajectory, seconds: *mut f64) -> u32;
    fn motion_sample(trajectory: *const Trajectory, t: f64, out: *mut State) -> u32;
}

fn main() {
    let rest = |p| State { p, v: 0.0, a: 0.0 };
    let limits = Limits { v_max: 1.0, a_max: 4.0, j_max: 30.0 };
    let input = Input { control: 0, current: rest(0.0), target: rest(1.0), limits }; // 0: position
    let mut trajectory = Trajectory { row: 0, flip: 0, words: [0; 13] };
    let (mut duration, mut state) = (0.0, rest(0.0));
    // SAFETY: each pointer is to a whole value of the type that the header declares.
    unsafe {
        assert_eq!(motion_plan(&input, &mut trajectory), 0);
        assert_eq!(motion_duration(&trajectory, &mut duration), 0);
        assert_eq!(motion_sample(&trajectory, 0.5, &mut state), 0);
    }
    println!("{duration:?} {:?} {:?} {:?}", state.p, state.v, state.a);
}
```

</details>

All three get a duration of 1.3833333333333333 s and, at 0.5 s, position 0.3083333333333333, velocity
0.9999999999999999 and acceleration 0.

**What is proved** about every motion that `plan` returns (the `safe` contract of
[`plan`](rattle/motion/src/plan.rt), spelled out in [`specs.Safe`](rattle/motion/specs/Lib.antt)), for every time and
for what `sample` returns, rounding included:

- `|a| ≤ a_max` and, in position control, `|v| ≤ v_max`, both with `2·10⁻¹²` of relative room. The velocity bound
  holds until the motion ends; after that the target acceleration is held, so a non-zero `af` carries the velocity on.
- With a jerk limit, the exact acceleration changes no faster than `j_max` until the motion ends.
- The motion ends on the target within the tolerance of the solver that answered. From then on `sample` returns the
  target acceleration; if that is zero, the target velocity; and at rest, in position control, the target position.

Not covered: there is no control loop yet, no position limit, and the jerk limit is not stated for the differences of
rounded samples. The [spec](spec/library-and-online-loop.md#the-first-version) lists the other differences.
[Build and use the library](docs/library.md).

## What works, and what does not yet

Nine proved binaries each solve one problem for **one joint**:

| The binary computes the fastest… | No jerk limit | Jerk limit |
|---|---|---|
| change of velocity | [`velocity`](rattle/velocity/) | [`scurve`](rattle/scurve/), [`velocity_state`](rattle/velocity_state/) (from any state) |
| move, rest to rest | [`position`](rattle/position/) | [`position_jerk`](rattle/position_jerk/) |
| move, between moving states | [`position_state`](rattle/position_state/) (from any state) | [`position_jerk_general`](rattle/position_jerk_general/) (from any state), [`position_jerk_state`](rattle/position_jerk_state/) (zero end accelerations) |
| emergency stop | | [`brake`](rattle/brake/) |

A tenth, [`multi_axis`](rattle/multi_axis/NOTES.md), moves **several joints** from rest to rest under jerk limits,
finishing together: on a straight line in joint space with the same phase times, or each on its own path with proved
durations that agree within a factor `1 + 2⁻⁵²`, not exactly. All ten take limits below `1e9` and moves of at most
`7e3 s`, and refuse the rest with an error. Each spec's status paragraph says what its binary's proof covers.

**Not yet:**

- **No control loop.** The library plans and samples; it does not replan from cycle to cycle
  ([spec](spec/library-and-online-loop.md#the-first-version)).
- **Several axes only from rest to rest.** No synchronizing of moving axes and no blends through a corner
  ([math, partly proved](docs/math.md)).
- **Worse than Ruckig in places** ([comparison](docs/ruckig-comparison.md)): the jerk-limited solvers for moving
  states are slower, the stop's duration is less accurate, and at very large limits end states miss the target by
  more (up to 0.002, inside the proved tolerance). Nothing is proved about running time.

## Try it

With Docker, from a clone of this repository:

```sh
examples/run.sh rail            # a demo: rail, two_joint_arm, gantry, franka, humanoid, all

# check the math (downloads about 5 GB)
cd lean && docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

The demos replay recorded answers of the binaries. To build and prove those yourself, see
[reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It).

## What you have to trust

The proofs are machine-checked, so you need not read them. You do have to trust the **statements** (specs, theorems,
contracts), the **hand-made step from Lean to AnTT**, and the **checkers** (Lean's kernel and Rattle, a research
preview). The contracts cover the solver functions, not the text input and output around them, and not speed.
Each binary's and the library's statement is recorded in [`statements/`](statements/), and CI fails if a contract or a
definition it uses changes without the record ([what that leaves out](tools/statements.py)).

Calling the [library](docs/library.md#what-no-proof-covers) adds things no proof covers: the step that joins the
proved crates into `libmotion.so` (`rattle_join`), the hand-written [header](include/motion.h) and
[Python wrapper](python/motion/__init__.py), and the pointers and structs a caller passes in.
[The full list](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity) says what
else is assumed.

## Read more

- [Method](https://github.com/allwinlucious/verified-trajectories/wiki/Method): how agents prove and build it, with one guarantee followed from Lean to AnTT to Rattle code
- [Robot demos](https://github.com/allwinlucious/verified-trajectories/wiki/Robot-Demos) and [their code](examples/README.md), [speed against Ruckig](docs/benchmark.md)
- [Conclusion and future work](https://github.com/allwinlucious/verified-trajectories/wiki/Conclusion-and-Future-Work) and [progress log](docs/progress.md)

This project is independent, and not affiliated with Anthropic or with Ruckig's authors. It contains no Ruckig code.
Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md). Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0.
