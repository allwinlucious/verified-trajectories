# Seven joints: a Franka arm

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/franka-dark.gif">
  <img src="../media/franka-light.gif" alt="A Franka arm moves two cubes between two pedestals. Beside it: the fingertips' path in 3D and seven joints' motion as shares of their limits. Planned by the verified multi-joint binary.">
</picture>

**Planned by this repository's verified binary [`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis)**, one call per move.
All seven joints arrive together to within rounding: the slowest sets the time, and the others are stretched to it.
Their proved durations agree within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, unless a joint has almost no way to go and stays still; no theorem says they are exactly equal. The joint positions at each point come from a small [inverse-kinematics solver](../shared/ik.py), also not verified.

```sh
examples/run.sh franka
```

This replays the binary's recorded answers in [`answers.json`](answers.json).

Kinematic playback: nothing is simulated, and collisions are not checked. Grasping is only drawn: a held cube is placed
at the fingertips, and the fingers open and close at a constant rate that no planner computed. Results:
[`checks.json`](checks.json).

## Limits

From [Franka's documentation](https://frankarobotics.github.io/docs/robot_specifications.html), "Limits for Franka
Emika Robot (FER)", reduced so that the eye can follow and the jerk phases show in the plots:

| Joint | 1 | 2 | 3 | 4 | 5 | 6 | 7 | This demo uses |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Velocity [rad/s] | 2.175 | 2.175 | 2.175 | 2.175 | 2.61 | 2.61 | 2.61 | 50 % |
| Acceleration [rad/s²] | 15 | 7.5 | 10 | 12.5 | 15 | 20 | 20 | 40 % |
| Jerk [rad/s³] | 7500 | 3750 | 5000 | 6250 | 7500 | 10000 | 10000 | 1 % |

The position ranges are the model's, which match the same page.

The model is from MuJoCo Menagerie, under Apache-2.0; see [models and licences](../README.md#models-and-licences).
