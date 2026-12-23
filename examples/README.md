# Robot demos

Robots in [MuJoCo](https://mujoco.org), moved by planned trajectories, with every joint's motion drawn against its
limits.

**Only the one-joint demo is planned by this repository's verified binaries.** The two-joint demo is planned and
synchronised by [Ruckig](https://github.com/pantor/ruckig), not by verified code, because this repository has no
verified multi-joint library yet.

| Demo | Joints | Planned by |
|---|---:|---|
| [Camera carriage on a linear rail](rail/README.md) | 1 | **this repository's verified binaries** |
| [Two-joint arm](two_joint_arm/README.md) | 2 | Ruckig, not verified code |

## Run them

You need Docker, and nothing else. The first run builds the image.

```sh
examples/run.sh rail            # or two_joint_arm, all
examples/run.sh rail --check    # only plan and check
```

Each run plans the motion, checks it, writes the results to the demo's `checks.json` and draws `media/<demo>-light.gif` and `media/<demo>-dark.gif`, one for GitHub's light page and one for its dark page.

## What is checked, and what is not

[`timeline.py`](timeline.py) checks 1000 samples a second of every joint against its velocity, acceleration and jerk
limits and its position range. It also computes the exact peaks between samples, and checks that every move ends on its
target to within 10⁻⁸. A violation stops the demo. These checks are ordinary Python, not proofs.

- **Nothing is simulated.** The robots are posed along the planned motion (kinematic playback). No motor has to follow
  it, and no force, contact or balance is computed.
- **Collisions are not checked.**
- The proofs cover the solver functions in the binaries. They don't cover the text going in and out, the sampling, the
  plots or MuJoCo.

## Swap the planner

The demos only know the interface in [`planner.py`](planner.py): `plan(start, target, limits) -> Trajectory`, where a
trajectory is a list of constant-jerk phases for each joint. `VerifiedPlanner` implements it for one joint and refuses
more; `RuckigPlanner` implements it for any number. A verified multi-joint library would be a third class, and a demo
would switch to it on its `planner=` line.

## Models and licences

The rail and two-joint arm models were written for this repository under the MIT licence.
