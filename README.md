<div align="center">

# verified-trajectories

### The fastest move your robot's limits allow. Proved, not just benchmarked.

**For one joint, no motion within the speed, acceleration and jerk limits is faster**, beyond a proved rounding error.<br>
A machine-checked proof says so. Several joints, rest to rest: the same, on a straight line in joint space<br>
or with every joint on its own path.

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-666666)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/banner-dark.gif">
  <img src="examples/media/banner-light.gif" width="900" alt="Four robots moving at once, side by side in one row, each with the path of its tool: a camera carriage on a linear rail, a two-joint arm, a Franka arm moving two cubes between two pedestals, and a Unitree G1 humanoid raising its arms, squatting, turning and waving">
</picture>

[Camera rail](examples/rail/README.md) · [Two-joint arm](examples/two_joint_arm/README.md) ·
[Three-axis gantry](examples/gantry/README.md) · [Franka arm](examples/franka/README.md) ·
[Unitree G1 humanoid](examples/humanoid/README.md)<br>
<sub>Planned by the proved binaries (all but the Franka's fingers) and drawn in MuJoCo. No physics, no collision checks, and
the humanoid does not balance.<br>So that the banner loops, some robots play up to 11 % slower than planned.</sub>

</div>

## "Fastest" is a theorem here

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/fastest-dark.gif">
  <img src="examples/media/fastest-light.gif" width="900" alt="Speed, acceleration and jerk of a 1 m move that takes 1.483 s, each touching its dashed limit. Three attempts then try to arrive 2 % sooner, in 1.454 s: with more speed the move reaches 1.05 m/s against a limit of 1, with more acceleration 3.77 m/s² against 3, with more jerk 24.9 m/s³ against 20">
</picture>

Blue is a proved binary's answer for a 1 m move. Red is three tries at arriving 2 % sooner. Each breaks a limit.

Three tries prove nothing. The [theorem](lean/Trajectories/PositionJerk1D.lean) covers **every** motion: none within these
limits takes less than 89/60 s. The [contract](rattle/position_jerk/NOTES.md#contracts-and-proofs) covers the code,
rounding included: it puts this answer within **3 femtoseconds** of that least time.

Tests sample a planner's answers. A proof covers them all.

## Numbers you can check

| | |
|---:|---|
| **714,391** | test cases for eight of the ten solvers, and every answer passes a strict checker ([data](docs/readme-figures.json), [rerun it](docs/reproduce.md#the-measured-figures)) |
| **2.3&nbsp;in&nbsp;10¹⁵** | the most by which any fastest-move solver's duration can exceed the least time for its problem, underflow aside: proved, not measured ([bounds](docs/verified-code.md#how-close-to-the-least-time)) |
| **8&nbsp;to&nbsp;31&nbsp;ns** | per solve for the five closed-form solvers, measured on one desktop processor ([benchmark](docs/benchmark.md)) |
| **352** | theorems in Lean, with no gaps: CI rejects an unfinished proof or an added axiom ([check](lean/scripts/CheckAxioms.lean)) |

## Five moves, inside their limits

<a href="examples/rail/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/rail-profile-dark.png">
  <img src="examples/media/rail-profile-light.png" width="900" alt="The camera rail's position, velocity, acceleration and jerk over 7.1 s, each within its limits, drawn as dashed lines. Five moves: rest to rest, arrive at a point already moving, scan at a lower speed limit, turn round, and return home">
</picture>
</a>

The camera rail from the banner. Four of the five moves start or end in motion, and each is the fastest between its two
states, within the bound above. The points in between were chosen by hand. The limits on speed, acceleration and jerk are proved to hold, up to
rounding; the position range is only [checked](examples/shared/timeline.py).

## Plan a move in three lines

One library, [`motion`](docs/library.md), for one joint: `plan` a motion, then `sample` it at any time. CI builds and runs
the same move in all three languages.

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

The library's contract covers the samples too: in position control they keep the speed and acceleration limits until the
motion ends, up to 2 parts in 10¹², and the motion ends on the target within a stated tolerance
([what is proved](docs/library.md#what-is-proved)).

**What is proved** about every motion that `plan` returns (the `safe` contract of
[`plan`](rattle/motion/src/plan.rt), spelled out in [`specs.Safe`](rattle/motion/specs/Lib.antt)), for every time and
for what `sample` returns, rounding included:

- `|a| ≤ a_max` and, in position control, `|v| ≤ v_max`, both with `2·10⁻¹²` of relative room. The velocity bound
  holds until the motion ends; after that the target acceleration is held, so a non-zero `af` carries the velocity on.
- With a jerk limit, the exact acceleration changes no faster than `j_max` until the motion ends.
- The motion ends on the target within the tolerance of the solver that answered. From then on, for `t > 0`, `sample`
  returns the target acceleration; if that is zero, the target velocity; and at rest, in position control, the
  target position.

A [controller](docs/library.md#once-per-control-cycle), called once per cycle, plans again when its input changes and has a
protective stop, both proved.

Not covered: nothing is proved across a change of the input, there is no position limit, and the jerk limit is not
stated for the differences of rounded samples. The [spec](spec/library-and-online-loop.md#the-first-version) lists the other differences.
[Build and use the library](docs/library.md).

## AI agents wrote it. Proof checkers judge it.

AI agents proved the math, wrote the programs in [Rattle](https://github.com/anthropics/rattle) and proved them against
the specs. No agent decides what counts as proved: a missing proof fails the build.

```mermaid
flowchart LR
    S["<b>Spec</b><br/>what must be true,<br/>in physics terms"]
    L["<b>Lean proof</b><br/>no motion within the<br/>limits is faster"]
    R["<b>Rattle code + AnTT proof</b><br/>the code finds that motion,<br/>rounding included"]
    B["<b>x86-64 binary</b><br/>proved solver code;<br/>text I/O and library<br/>join not proved"]
    T["<b>Tests</b><br/>714,391 cases checked;<br/>360,827 timed against<br/>exact reference times"]
    S --> L -->|"theorem restated<br/>and proved again"| R -->|"Rattle's verified<br/>backend"| B
    S -->|"written from<br/>the spec alone"| R
    S --> T
    B --> T
```

## What it solves

Nine solvers for **one joint**:

| The binary computes the fastest… | No jerk limit | Jerk limit |
|---|---|---|
| change of velocity | [`velocity`](rattle/velocity/) | [`scurve`](rattle/scurve/), [`velocity_state`](rattle/velocity_state/) (from any state) |
| move, rest to rest | [`position`](rattle/position/) | [`position_jerk`](rattle/position_jerk/) |
| move, between moving states | [`position_state`](rattle/position_state/) (from any state) | [`position_jerk_general`](rattle/position_jerk_general/) (from any state), [`position_jerk_state`](rattle/position_jerk_state/) (zero end accelerations) |
| emergency stop | | [`brake`](rattle/brake/) |

A tenth, [`multi_axis`](rattle/multi_axis/NOTES.md), moves **several joints** from rest to rest under jerk limits so
that they finish together, to within rounding: each on its own path, or all on a straight line in joint space with the
same phase times, where "fastest" means the fastest on that line. On its own path, proved durations agree within a
factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, not exactly (an axis with almost no way to go may stay still).

Two more bring joints that **already move** to their targets, with zero acceleration at both ends
([spec](spec/fixed-duration.md)): [`fixed_duration`](rattle/fixed_duration/NOTES.md) takes one joint there in exactly the
given time, or says truthfully that this time is impossible, and [`moving_axes`](rattle/moving_axes/NOTES.md) finds one
time for all joints. It is at most one binary64 number later than the earliest time in which all can end exactly on target.
It can be earlier than that, because each joint only has to
[end within a small tolerance](spec/fixed-duration.md#several-joints).

All twelve take limits of magnitude from `1e-6` to below `1e9` and finite inputs; a least time above `7000 s` is
refused, within a rounding band of about `1.6e-12 s` at that edge (some moves just under `7000 s` can be refused, and
some returned durations can pass it). Anything else outside the input range gets an error. `velocity`, `position` and
`scurve` also accept a requested duration from `1e-9` to `7000 s` and return `none` (not an error) when no motion fits
it; `fixed_duration` accepts a requested duration from `0` to `7000 s` and says so when no motion fits it. Each spec's
status paragraph says what its binary's proof covers.

## What is missing, and what is slower

- **No position limits or collision checks,** and the control loop is for one joint. When its input changes, nothing is
  proved about the jump from one motion to the next.
- **Several moving joints only with zero acceleration at both ends**, and without limits on where a joint goes on the
  way. No blends through a corner ([math, partly proved](docs/math.md)).
- **Slower than Ruckig for jerk-limited moves between moving states:** end to end, reading and writing text included,
  35 µs against 3.2 µs a case with `position_jerk_state`, and 25 µs against 3.8 µs with `position_jerk_general`, on
  generated cases ([measured](docs/benchmark.md#the-moving-state-binaries); the solvers alone are not compared). Both have
  become faster since and have not been compared again: by class of input, on another machine, the general solver went from 46–105 to
  4.4–7.0 µs a call on average ([measured](docs/general-solver-speed.md#done-enclosures-first)), with rare inputs up to 0.6 ms.
  `multi_axis` takes 0.8 to 6 ms for 7 to 30 axes, and a library sample 18 to 66 µs; `fixed_duration` and `moving_axes` have
  not been timed natively. No running time is proved.
- **Less accurate than Ruckig in places:** the duration of a stop, and the end state at very large limits; the worst
  measured end-state miss is `2.1e-3`, in the wide-range comparison of eight of the ten binaries. All measured errors
  are inside the proved tolerances, which can be much wider near the top of the range (about `0.8` for
  `position_jerk_general`)
  ([comparison](docs/ruckig-comparison.md#where-the-binaries-are-worse)).
- **One clause short:** for rest-to-rest moves without a jerk limit, "fastest" is proved of `position`'s `fastest`,
  but the `position` binary's `run_case` and the library's contract use `Checked`, which leaves it out even for
  `t = 0`.

## Try it

With Docker, from a clone of this repository:

```sh
examples/run.sh rail            # a demo: rail, two_joint_arm, gantry, franka, humanoid, all

# check the math (downloads about 5 GB)
cd lean && docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

The demos replay recorded answers. There is no package to install yet: the library and the binaries run on x86-64 Linux
and are [built with the Rattle compiler](docs/reproduce.md#the-rattle-binaries).

## What you have to trust

Not the agents, and not the proofs: checkers read those. You do have to trust

- the **statements**: specs, theorems and contracts. CI fails if a recorded contract changes unnoticed
  ([`statements/`](statements/));
- the **step from Lean to AnTT**, Rattle's proof language, where the theorems are restated by hand and proved again;
- the **tools**: Lean's kernel, and Rattle, a research preview;
- the **code around the solvers**: text input and output, and for the library
  [the parts that join and wrap it](docs/library.md#what-no-proof-covers): the step that joins the proved crates, the
  [C functions](rattle/ffi/src/lib.rt) among them, into `libmotion.so` (`rattle_join`), the hand-written
  [header](include/motion.h) and [Python wrapper](python/motion/__init__.py), and the pointers and structs a caller
  passes in.

[The full list](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity) says what else is assumed.

## Read more

- [Method](https://github.com/allwinlucious/verified-trajectories/wiki/Method): one guarantee followed from the spec to the binary
- [Evaluation](https://github.com/allwinlucious/verified-trajectories/wiki/Evaluation), [speed](docs/benchmark.md) and [comparison with Ruckig](docs/ruckig-comparison.md)
- [Robot demos](examples/README.md), [progress log](docs/progress.md) and [roadmap](ROADMAP.md)

This project is independent, and not affiliated with Anthropic or with Ruckig's authors. It contains no Ruckig code.
Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md). Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0.
