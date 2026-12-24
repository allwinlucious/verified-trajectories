# verified-trajectories

A formally verified trajectory generation library for robot joints, written in
[Rattle](https://github.com/anthropics/rattle).

Given the current state, a target, and limits on velocity, acceleration and jerk, it computes the time-optimal motion.
There is a machine-checked proof that the result stays within the limits, reaches the target, and that no faster motion
exists, up to stated rounding errors. The proof is about the code itself, not just the math.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/blender-humanoid-dark.webp">
  <img src="examples/media/blender-humanoid-light.webp" width="900" alt="Rendered animation: a Unitree G1 humanoid bends its knees, takes a crate from a low belt, turns at the waist and sets the crate down on a higher belt. A strip below shows the speed of each joint over time; all joints start and stop together, and none passes its limit">
</picture>

<sub>Unitree G1, 29 joints, real time. Planned with [`multi_axis`](rattle/multi_axis/), rendered in Blender. Kinematics
only, no physics. [Source](examples/blender/README.md), [more robots](examples/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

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
[Rust](examples/library/move.rs). See [docs/library.md](docs/library.md) for the rest.

## Features

- Position and velocity control for one joint, from any state within the limits, with or without a jerk limit
- Time-optimal stop
- Controller for one joint: call `update` once per control cycle (there is no proved bound on its running time yet)
- Up to 32 joints from rest to rest, synchronized, optionally on a straight line in joint space
- Python, C and C++, or anything else that can call C

Not supported yet: several joints that are already moving, waypoints, position limits. See the [roadmap](ROADMAP.md).

## Building

x86-64 Linux only. There are no prebuilt packages yet, so you need the Rattle compiler:
[build instructions](docs/library.md#build-it).

To see something without building, replay a recorded demo (needs Docker):

```sh
examples/run.sh rail
```

## Performance

Time per call for one joint, next to [Ruckig](https://github.com/pantor/ruckig) on the same inputs:

| | this library | Ruckig |
|---|---:|---:|
| velocity | 7.5 ns | 29 ns |
| velocity, jerk-limited | 18 ns | 63 ns |
| position, rest to rest | 11 ns | 58 ns |
| position, rest to rest, jerk-limited | 31 ns | 144 ns |
| stop | 27 ns | 60 ns |

These are special cases with a solver of their own, while Ruckig runs its general one. For jerk-limited moves of a joint
that is already moving, Ruckig was 7 to 11 times faster when last measured, on older versions and including text I/O.
[Setup and all numbers](docs/benchmark.md), [accuracy](docs/ruckig-comparison.md).

## Verification

The math is proved in [Lean](https://lean-lang.org). [This theorem](lean/Trajectories/PositionJerk1D.lean) says that `tStar`
is the least duration of any motion within the limits:

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
```

The code has a contract that says the same with rounding errors, and doesn't compile until the contract is proved:

```rust
#[total]
pub fn fastest<level l>(d: f64, v: f64, a: f64, j: f64) -> Result<Profile, Error>
    where l >= 1, logic l
    requires domain { specs.Inputs d v a j }
    ensures outcome { specs.Fastest d v a j result }
    ensures arrives { specs.Arrives d j result }
```

The specs, proofs and code were all written by AI agents, starting from the [specs](spec/) and
[without access to other planners' source](docs/clean-room.md). To check the result you only have to read the specs and
the [contracts](statements/), not the proofs. As far as is recorded, no human has reviewed them yet.

You also have to trust Lean and Rattle themselves (Rattle is a research preview, not meant for production) and the thin
C and Python wrappers, which are tested but not proved. Details in [docs/trust.md](docs/trust.md).

Checking the Lean proofs downloads about 5 GB:

```sh
cd lean
docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

[docs/reproduce.md](docs/reproduce.md) has the commands for everything else.

## License

[PolyForm Noncommercial](LICENSE). Commercial use needs a [paid license](COMMERCIAL.md). The Rattle skills in
[`.claude/skills/`](.claude/skills/) are Apache-2.0.

Not affiliated with Anthropic or the authors of Ruckig. Contains no Ruckig code.
