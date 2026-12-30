# Robot demos

Robots in [MuJoCo](https://mujoco.org), moved by planned trajectories, with every joint's motion, or each motor's
torque, drawn against its limits.

**All six demos are planned by this repository's verified binaries.** The gantry passes through points while moving
([`moving_axes_general`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/moving_axes_general)); the other demos with several joints move from rest to rest
([`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis)). The delta robot plans one number along a straight line in its motor angles
([`position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/franka-dark.gif">
  <img src="media/franka-light.gif" alt="A Franka arm moves two cubes between two pedestals. Beside it: the path of its fingertips in 3D, and the position, velocity, acceleration and jerk of its seven joints as shares of their limits. Planned by the verified multi-joint binary.">
</picture>

*Planned by this repository's verified multi-joint binary.*

| Demo | Joints | Planned by |
|---|---:|---|
| [Camera carriage on a linear rail](rail/README.md) | 1 | **this repository's verified binaries** |
| [Two-joint arm](two_joint_arm/README.md) | 2 | **this repository's verified binaries** |
| [Three-axis gantry](gantry/README.md) | 3 | **this repository's verified binaries** |
| [Franka arm](franka/README.md) | 7 | **this repository's verified binaries** |
| [Unitree G1 humanoid](humanoid/README.md) | 29 | **this repository's verified binaries** |
| [Delta robot within its torque limits](delta/README.md) | 3 motors, closed chain | **this repository's verified binaries** |

## Read one

Each demo starts from one short script, `NAME/demo.py`. In the first five it is the robot, its limits and the list of moves,
and planning, checking, drawing and recording are shared and live in [`shared/`](shared/). Start with
[the rail](rail/demo.py). The delta robot brings its own model, checks and drawing, on the shared layout.

[`library/`](library/README.md) is not a robot demo: its [eleven short examples](library/README.md#one-subject-each) of the
[`motion` library](../docs/library.md) go from one joint and a control loop to joints together, stops, limits, questions about a motion and errors. They are in Python
and C++, the one about your own vector types only in C++, and one move and two loops are there in Rust too.

[`blender/`](blender/README.md) renders four loops with Blender, planned by the same binaries: the Franka arm in a small
work cell, [the G1 humanoid](blender/humanoid/README.md) moving crates between two belts,
[a Shadow Hand](blender/hand/README.md) that counts, and [the delta robot](blender/delta/README.md) setting down parts in
groups of four. The picture of the [README](../README.md), `media/blender-light.gif` and `media/blender-dark.gif`, joins
these four loops.

## Run them

You need Docker, and nothing else. Each run first builds the image, which is quick when nothing changed. The Franka, humanoid and delta demos also download the
models (about 86 MB, with the hand for [`blender/`](blender/README.md), into the git-ignored `build/menagerie/`).

```sh
examples/run.sh rail            # or two_joint_arm, gantry, franka, humanoid, delta, all
examples/run.sh rail --check    # only plan and check
examples/run.sh all --still 2   # one frame of each theme and demo, 2 s in, as PNGs in build/examples/
```

Each run plans the motion, checks it, writes the results to the demo's `checks.json` and draws `media/<demo>-light.gif` and `media/<demo>-dark.gif`, one for GitHub's light page and one for its dark page.

`examples/run.sh front-page` ([`shared/front_page.py`](shared/front_page.py)) draws three more pictures, each for light and
dark pages:

- `media/race` ([`shared/race.py`](shared/race.py)), for [the math page](../docs/math.md): the blue move is a recorded answer of `position_jerk`. The 240 grey ones
  are made up in ordinary Python, and each is checked in exact arithmetic: it keeps the limits
  and ends at rest on the target, to within 10⁻⁹.
- `media/fastest` ([`shared/fastest.py`](shared/fastest.py)), for the same page: the same blue move, and
  three attempts in red, also ordinary Python.
- `media/rail-profile`, for [the rail's page](rail/README.md).

## What is checked, and what is not

For the first five demos, [`shared/timeline.py`](shared/timeline.py) checks 1000 samples a second of every joint against its velocity, acceleration and jerk
limits and its position range. It also computes the exact peaks between samples, and checks that every move ends on its
target to within 10⁻⁸. A violation stops the demo. These checks are ordinary Python, not proofs.

- **Nothing is simulated.** The robots are posed along the planned motion (kinematic playback). No motor has to follow
  it, and no force, contact or balance is computed.
- **Collisions are not checked**, and grasping is only drawn.
- The proofs cover the solver functions in the binaries. They don't cover the text going in and out, the sampling, the
  plots or MuJoCo.

## Swap the planner

The demos only know the interface in [`shared/planner.py`](shared/planner.py): `plan(start, target, limits) -> Trajectory`, where a
trajectory is a list of constant-jerk phases for each joint. `VerifiedPlanner` implements it for any number
of joints between any velocities, with zero acceleration at both ends; so does `RuckigPlanner`, with
[Ruckig](https://github.com/pantor/ruckig), which is not verified code and which no demo uses.

The verified binaries only run on x86-64 Linux, so their answers are recorded in each demo's `answers.json`, with the
binary's SHA-256, and a move without a recorded answer is an error. With [the crates
built](../docs/reproduce.md#the-rattle-binaries), `examples/run.sh --solve` asks the binaries again.

## Models and licences

| Model | Source | Licence |
|---|---|---|
| Rail, two-joint arm, gantry | written for this repository | [PolyForm Noncommercial](../LICENSE), like the repository |
| `irb360`, the shape of the delta robot | [MecHaRo-Lab_IRB360](https://github.com/micmzr/MecHaRo-Lab_IRB360/tree/5a20636db4a68dccb87a88f84fbd52afabcbf276) | Apache-2.0 |
| Franka Emika Panda | [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_emika_panda) | Apache-2.0 |
| Unitree G1 | [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/unitree_g1) | BSD-3-Clause |
| Shadow Hand (E3M5), only in [`blender/`](blender/hand/README.md) | [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/shadow_hand) | Apache-2.0 |

These downloaded models are not stored here; the source of `irb360` does not say where its meshes come from.
[`fetch_models.sh`](fetch_models.sh) downloads them at the pinned commits in the links, together with their licence files.
