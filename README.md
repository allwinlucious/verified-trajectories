<div align="center">

# verified-trajectories

### Robot motions that are proved to be the fastest

AI agents did the math, wrote the code and proved it correct. Proof checkers, not the agents, had the last word.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/banner-dark.gif">
  <img src="examples/media/banner-light.gif" width="900" alt="Four robots moving at once, each with the path of its tool: a camera carriage on a linear rail, a two-joint arm, a Franka arm moving cubes between two pedestals, and a Unitree G1 humanoid raising its arms, squatting, turning and waving">
</picture>

<sub>Joint motions planned by the proved binaries (all but the Franka's fingers), drawn in MuJoCo without physics.
[See each robot, and a gantry, up close](examples/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

</div>

A robot joint has to get from here to there. Its motor allows only so much speed, acceleration and jerk. What is the
quickest move that breaks none of those limits?

This library answers with a motion and a guarantee: **it keeps the limits and ends on the target, both within proved
tolerances, and no motion within the limits is faster.** The guarantee is a proof about the code itself, checked by a
machine. Rounding errors are part of it: each has a proved bound. For one joint, the duration is within [2 parts in 10¹⁵
of the best possible](docs/verified-code.md#how-close-to-the-least-time), plus a tiny underflow term.

## Nothing beats the blue one

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/race-dark.gif">
  <img src="examples/media/race-light.gif" width="900" alt="A race over one metre, from rest to rest. A blue dot, the proved move, comes to rest at 1 m after 1.483 s. 240 grey dots, other moves within the same limits, all come to rest later; some are ahead for a moment but overshoot. The times before 1.483 s are shaded: no move within the limits ends there, which is a theorem">
</picture>

One metre, with at most 1 m/s, 3 m/s² and 20 m/s³. A proved binary planned the blue move. The 240 grey ones obey the same
limits, up to rounding. Some even get ahead for a moment, but those overshoot and have to come back.

A benchmark would stop here: 240 tried, none faster. **The [theorem](lean/Trajectories/PositionJerk1D.lean) covers every
motion there is.** The least time is exactly 89/60 s, and the binary's answer is proved to be within 3 femtoseconds of it.

## From a sentence to a binary

Here is how that guarantee gets from an idea into machine code.

**1. The spec says it in words.** From [`spec/position-jerk-1dof.md`](spec/position-jerk-1dof.md):

> **Time-optimal:** no motion within the limits takes less than `T*`.

**2. An agent proves the math in [Lean](https://lean-lang.org).** The set holds the duration of every motion within the
limits. `tStar` is its least element:

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
```

**3. An agent writes the code with the promise attached.** [Rattle](https://github.com/anthropics/rattle) looks like Rust,
but a function can carry a contract, and the build fails until the contract is proved:

```rust
pub fn fastest<level l>(d: f64, v: f64, a: f64, j: f64) -> Result<Profile, Error>
    where l >= 1, logic l
    requires domain { specs.Inputs d v a j }
    ensures outcome { specs.Fastest d v a j result }
```

`specs.Fastest` says that the limits hold, that the move covers its distance, and that its duration is the least one, each
up to a stated tolerance. The Lean theorem is restated in Rattle's proof language and proved again there.

**4. The build checks the proof and emits an x86-64 binary.** The checker does not care who wrote the code or how sure they
were. In [this function](rattle/position_jerk/src/motion.rt), change `6999.0` to `7001.0`, so that moves just over the
allowed 7000 s could slip through, and [there is no binary](rattle/position_jerk/NOTES.md#validation).

The first commit is from 20 December 2026. Four days later there were
[twelve proved solvers](docs/verified-code.md), and a [progress log](docs/progress.md).

## Proved does not mean slow

[Ruckig](https://github.com/pantor/ruckig) is an established open-source planner for the same problems. It serves here as
an independent check, through its public API. Speed on the same generated inputs:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/speed-dark.png">
  <img src="docs/media/speed-light.png" width="900" alt="Bar chart of the time per call of five closed-form solvers, proved binary against Ruckig, in nanoseconds: change of speed 7.5 against 29, move from rest to rest 11 against 58, change of speed with a jerk limit 18 against 63, move from rest to rest with a jerk limit 31 against 144, emergency stop 27 against 60">
</picture>

- **Rest to rest, simple speed changes and stops: 2 to 5 times faster.** Each of these solvers does one job, while Ruckig's
  is general. The speed change and the stop have changed since the chart was measured, and take
  [about as long as before](docs/benchmark.md#the-stop-and-velocity-since).
- **Joints already in motion: no current comparison.** These four solvers have become faster since they were last timed
  next to Ruckig. Back then, reading and writing text included, the two for jerk-limited moves took
  [11 and 7 times as long](docs/benchmark.md#the-moving-state-binaries) as Ruckig, `position_state` 1.1 times and
  `velocity_state` about the same. Ruckig's solver alone was likely faster than all four. The most general one now takes
  [4.4 to 7.0 µs a call](docs/general-solver-speed.md#done-enclosures-first), averaged over each kind of input on a cloud
  machine, down from 46 to 105 µs. The slowest input known takes 0.6 ms.
- **Durations.** On [409,270 inputs](docs/ruckig-comparison.md) from the whole range that eight of the binaries accept,
  extreme values included, none of their durations is off by more than 10⁻⁸ (relative, or in seconds below 1 s). Ruckig
  gives no answer on 10,463 of them, a longer motion on 1,024 and a shorter one on 4,712, nearly all of which end within
  10⁻⁸ of the target instead of exactly on it. Three of the eight have been made faster since, with
  [identical output](docs/general-solver-speed.md#done-enclosures-first) on 152,090 test cases.
- **Targets a rounding error out of reach.** For a joint in motion, such a target can cost a detour that takes several times as
  long. The proved solvers then end within a stated tolerance of it instead, and
  [the proof covers that too](spec/position-jerk-general-1dof.md#near-a-jump-of-t).
- **Where Ruckig is more accurate:** the least accurate 1% of stop durations (a typical stop is closer to the optimum
  than Ruckig's), and the end state of joints already in motion when the limits are very large
  ([details](docs/ruckig-comparison.md#where-the-binaries-are-worse)).

Ruckig also does things that this library does not, such as limits that differ by direction, or a control loop for many
joints.
[How the speed was measured](docs/benchmark.md).

## Use it

`plan` a motion for one joint, then `sample` it at any time. This is the blue move:

```python
"""Plan the fastest 1 m move from rest to rest, then sample it half a second in."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(move.duration, *move.sample(0.5))
```

It prints `1.4833333333333332 0.2583333333333333 0.9999999999999999 0.0`: the duration, then position, speed and
acceleration after half a second. The [library's contract](docs/library.md#what-is-proved) covers the samples too: until
the motion ends, they keep the speed and acceleration limits to within 2 parts in 10¹².

<details>
<summary>The same move in C++</summary>

```cpp
// Plan the fastest 1 m move from rest to rest, then sample it half a second in.
#include <cstdio>
#include "motion.h"

int main() {
    motion_input input{};
    input.control = MOTION_POSITION;
    input.current = {0, 0, 0};  // position, velocity, acceleration
    input.target = {1, 0, 0};
    input.limits = {1, 3, 20};  // v_max, a_max, j_max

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
<summary>The same move in Rust, through the C interface</summary>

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
    let limits = Limits { v_max: 1.0, a_max: 3.0, j_max: 20.0 };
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

**There is no download yet.** The library runs on x86-64 Linux, and for now you
[build it with the Rattle compiler](docs/library.md#build-it). CI builds it and runs these three programs.

### What it can plan

| | You get | Solvers |
|---|---|---|
| **One joint, to a position** | the fastest move, from rest or in motion, with or without a jerk limit | [`position`](rattle/position/), [`position_state`](rattle/position_state/), [`position_jerk`](rattle/position_jerk/), [`position_jerk_state`](rattle/position_jerk_state/), [`position_jerk_general`](rattle/position_jerk_general/) |
| **One joint, to a speed** | the fastest change of speed, with or without a jerk limit | [`velocity`](rattle/velocity/), [`scurve`](rattle/scurve/), [`velocity_state`](rattle/velocity_state/) |
| **One joint, to a stop** | the fastest stop that keeps the speed, acceleration and jerk limits on the way | [`brake`](rattle/brake/) |
| **One joint, in a given time** | a move of exactly that duration for a joint that may already move, with zero acceleration at both ends, or the answer that there is none | [`fixed_duration`](rattle/fixed_duration/) |
| **Many joints, from rest to rest** | the fastest move in which all finish together, freely or on a straight line in joint space | [`multi_axis`](rattle/multi_axis/) |
| **Many joints, already moving** | one common duration, at most one floating-point step later than the earliest that brings all exactly to their targets | [`moving_axes`](rattle/moving_axes/) |

The library covers the first three rows, the many joints from rest to rest, and
[joints that move independently or are switched off](docs/library.md#several-joints). The others are separate proved solvers, with text programs around them.

## The spec is the hard part

A proof shows that the code does what the spec says. It cannot show that the spec says the right thing. Writing the
proofs and tests kept turning up places where it did not:

- The first verified binary failed six test cases. The spec had demanded a relative accuracy that is
  [impossible next to the smallest floating-point number](docs/ruckig-comparison.md#other-comparisons-specs-against-ruckig).
- The test generator found inputs whose motion takes twice as long as the spec promised.
- A review found that a program that stands still could meet one contract, if the speeds were close enough. The program did
  not do that, but [the contract now rules it out](docs/progress.md).

So everything is also tested: eight of the solvers answered [714,391 cases](docs/reproduce.md#the-measured-figures), and a
strict checker passed every answer.

## What is missing

- No position limits or collision checks. The [control loop](docs/library.md#once-per-control-cycle) and its protective stop
  are for one joint, and nothing is proved about the jump from one motion to the next when its input changes.
- Many joints that already move need zero acceleration at both ends. Nothing limits where they go on the way.
- Some starts and targets close to the speed limit are refused, even where a motion exists.
- A state past a limit is refused, not recovered. The library allows the current state a relative 10⁻¹² past one, and
  then what it proves, the fastest time included, is for the limit raised that far. Velocity control has no speed limit.
- Where a move ends is bounded more loosely than how long it takes. For a very small move the
  [allowance](docs/verified-code.md#how-close-to-the-target) can be larger than the move.
- No running time is proved. On a cloud machine, `plan` for one joint takes 0.04 to 10 µs and `sample` 0.5 to 0.9 µs on average, by kind of motion ([measurements](docs/benchmark.md#the-librarys-sample-before-and-after)).

## What you have to trust

- **The statements.** Read the [specs](spec/) and [contracts](statements/), not the proofs. Agents wrote those too, and no
  human review of them is recorded. CI fails if a contract changes without its record changing with it; reading that
  diff is a person's job.
- **The step from Lean to Rattle.** The theorem is restated by hand. [Both versions, side by side](docs/lean-to-antt.md).
- **The tools:** Lean's kernel, Mathlib and Rattle, a research preview whose authors advise against using it in
  production, with the prebuilt compiler and Mathlib cache that CI downloads.
- **The code around the solvers:** text input and output, the C header, the Python wrapper, and
  [the step that links the library](docs/library.md#what-no-proof-covers).
- **The machine:** x86-64-v3, with the default floating-point mode, which nothing checks.

[More on what is assumed](docs/trust.md), and longer notes on the
[wiki](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity).

## Check it yourself

You need Docker and a clone of this repository:

```sh
# move a robot (replays recorded answers of the proved binaries)
examples/run.sh rail

# check every Lean proof (downloads about 5 GB)
cd lean && docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

The Rattle proofs need x86-64 Linux or emulation: [how to rebuild everything](docs/reproduce.md).

**Read on:** [the math, problem by problem](docs/math.md) ·
[one guarantee followed through every step](https://github.com/allwinlucious/verified-trajectories/wiki/Method) ·
[how the agents were kept away from other planners' code](docs/clean-room.md) · [roadmap](ROADMAP.md)

---

Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md).
Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0. An independent project, not affiliated with Anthropic
or with Ruckig's authors. It contains no Ruckig code.
