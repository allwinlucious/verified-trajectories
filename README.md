# verified-trajectories

**The fastest motion for a robot joint, from code that is proved correct.**

You say where a joint is, where it should go, and how much speed, acceleration and jerk it may use. The library answers
with the fastest motion within those limits. That it is the fastest is proved, and the proof covers the code itself,
rounding errors included. AI agents wrote the code and the proofs, and nothing counted until a proof checker had
accepted it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/blender-humanoid-dark.webp">
  <img src="examples/media/blender-humanoid-light.webp" width="900" alt="Rendered animation: a Unitree G1 humanoid bends its knees, takes a crate from a low belt, turns at the waist and sets the crate down on a higher belt. A strip below shows the speed of each joint over time; all joints start and stop together, and none passes its limit">
</picture>

<sub>Every joint motion was planned by the proved solvers and is played in real time. This is an animation: no forces or
balance are computed, and no real G1 has done this. [How it was rendered](examples/blender/README.md)</sub>

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Spec tests](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)

## An example

A joint moves one metre from rest to rest, with at most 1 m/s, 3 m/s² and 20 m/s³:

```python
"""Plan the fastest 1 m move from rest to rest, then sample it half a second in."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(move.duration, *move.sample(0.5))
```

This prints `1.4833333333333332 0.2583333333333333 0.9999999999999999 0.0`: the duration in seconds, then the position,
speed and acceleration after half a second. The least time for this move is exactly 89/60 s, and the duration is proved
to be [within 3 femtoseconds](docs/verified-code.md#how-close-to-the-least-time) of it.

There is no package to download yet. [Try it](#try-it) says what you can run today. The same move is also written in
[C++](examples/library/move.cpp) and [Rust](examples/library/move.rs), and CI runs all three.

## What it plans

| For | You get |
|---|---|
| One joint | the fastest motion to a position or a speed, from rest or already moving, with or without a jerk limit |
| One joint, to a stop | the fastest stop within the limits |
| One joint, in a control loop | the next state in every cycle, a new plan when the target changes, and a protective stop |
| Up to 32 joints | the fastest motion from rest to rest in which all arrive together, each its own way or on a straight line |

[Using the library](docs/library.md) has the details. Three more solvers are proved and
[not in the library yet](docs/verified-code.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/blender-arm-dark.webp">
  <img src="examples/media/blender-arm-light.webp" width="600" alt="Rendered animation: a Franka arm takes orange parts from one belt and sets them down on another. A strip below shows the speed of each joint over time; all joints start and stop together, and none passes its limit">
</picture>

<sub>The seven joints of a Franka arm, planned the same way and also drawn without physics.
[More robots](examples/README.md)</sub>

## What is proved

The mathematics is proved in [Lean](https://lean-lang.org), a proof checker. This is the
[theorem](lean/Trajectories/PositionJerk1D.lean) behind the example:

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
```

The set holds the duration of every motion within the limits. The theorem says that `tStar` is one of them, and that none
is smaller.

A program rounds its numbers, so the code needs a proof of its own. It is written in
[Rattle](https://github.com/anthropics/rattle), a language close to Rust in which a function can carry a contract:

```rust
#[total]
pub fn fastest<level l>(d: f64, v: f64, a: f64, j: f64) -> Result<Profile, Error>
    where l >= 1, logic l
    requires domain { specs.Inputs d v a j }
    ensures outcome { specs.Fastest d v a j result }
    ensures arrives { specs.Arrives d j result }
```

`Fastest` says that the motion keeps the limits, covers the distance and takes the least time, each up to a stated
rounding error. The theorem about the least time is proved again here, so the binary does not depend on the Lean proof.

The build fails until the whole contract is proved. You can test that: change `6999.0` to `7001.0` in
[this function](rattle/position_jerk/src/motion.rt), so that a motion slightly over the allowed 7000 s could get through, and
[it no longer builds](rattle/position_jerk/NOTES.md#validation).

## How it was made

AI agents wrote the specs, the mathematics, the code and the proofs. The first commit is from 20 December 2026, and four
days later there were [thirteen proved solvers](docs/verified-code.md). The agents that wrote the solvers worked from the
specs and [did not see the source of any other planner](docs/clean-room.md).

A proof shows that a program does what its contract says, and a contract can say too little. So agents also wrote
[wrong programs on purpose](tests/attacks/README.md), to see whether the contracts would let them pass. They tried twelve
of the thirteen solvers and got a wrong program past every one of the twelve contracts. One of these programs stood still
when it was asked to move less than 10 nanometres, because the contract allowed an error of that size. The line `arrives`
in the contract above was added for this. CI now checks that the contracts refuse all these programs.

## Next to Ruckig

[Ruckig](https://github.com/pantor/ruckig) is an established open-source planner for the same problems. The tests use it as
an independent check.

It does more: it plans several joints that are already moving, and takes different limits for each direction. It was also
faster on jerk-limited moves of a joint that is already moving. When they were last timed, the two proved solvers for these
took [7 and 11 times as long](docs/benchmark.md#the-moving-state-binaries). They have become faster since, and have not
been timed next to Ruckig again.

For moves from rest to rest, simple speed changes and stops, the proved solvers took
[a fifth to a half of Ruckig's time](docs/benchmark.md#solver-only-the-five-closed-form-binaries). Each of them does only
that one job.

On [409,270 inputs](docs/ruckig-comparison.md), many of them extreme on purpose, Ruckig gave no answer to 10,463 and a
longer motion for 1,024. With very large limits, some of the proved solvers
[end further from the target](docs/ruckig-comparison.md#where-the-binaries-are-worse) than Ruckig does.

## Where it falls short

- The agents wrote the specs and contracts too, and there is no record of a human reviewing them.
- Rattle is a research preview. Its authors say that it [has known
  holes](https://github.com/anthropics/rattle#security-considerations) and ask not to use it in production.
- The step that links the solvers into one library, the C header and the Python wrapper are tested, not proved.
- There are no position limits, collision checks or waypoints, and joints that move together start and end at rest.
- No bound on the running time is proved, so there is no real-time promise.
- It runs on x86-64 Linux only.

The full lists: [what you have to trust](docs/trust.md) and [what the library leaves out](docs/library.md#what-is-missing).

## Try it

With Docker and a clone of this repository, you can draw a camera carriage on its rail, moved by recorded answers of the
proved solvers. The animations go to `examples/media/`:

```sh
examples/run.sh rail
```

You can check the Lean proofs yourself. This downloads about 5 GB, and on a Mac it may need
[an extra step](docs/reproduce.md#the-lean-proofs):

```sh
cd lean
docker compose run --rm lean sh -c \
    'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

To plan your own motions, [build the library](docs/library.md#build-it) with the Rattle compiler, which also checks its
proofs. CI checks all proofs on every change, and [fails if a theorem or a contract changes](docs/trust.md#the-statements)
without its record. [Reproduce everything](docs/reproduce.md) has every command.

To read on: [the math, problem by problem](docs/math.md), [one guarantee followed through every
step](https://github.com/allwinlucious/verified-trajectories/wiki/Method), the [progress log](docs/progress.md) and the
[roadmap](ROADMAP.md).

---

Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md).
Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0. An independent project, not affiliated with Anthropic
or with Ruckig's authors. It contains no Ruckig code.
