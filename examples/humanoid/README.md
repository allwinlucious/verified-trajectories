# Twenty-nine joints: a Unitree G1 humanoid

![A Unitree G1 humanoid raises its arms, squats, turns and waves. Beside it: the paths of its hands in 3D, a heat map of all 29 joint velocities, and the busiest joint's velocity, acceleration and jerk as shares of their limits. Planned by Ruckig, not by verified code.](../media/humanoid.gif)

**Planned by Ruckig, not by verified code.** All 29 body joints are planned and synchronised by Ruckig, including those
that stay still. The demo uses Ruckig's phase synchronisation, which moves the joints in proportion to each other. That
keeps the feet flat, because hip, knee and ankle angles cancel all the way.

```sh
examples/run.sh humanoid
```

**The robot does not balance.** This is kinematic playback: the pelvis is placed so that the left foot stays where it
is. No forces are computed, and nothing shows that the real robot could do this without falling. Collisions are not
checked. Results: [`checks.json`](checks.json).

## Limits

| | Value | Source |
|---|---|---|
| Position | ranges from the model | MuJoCo Menagerie, the same as Unitree's file below |
| Velocity | 2 to 3.7 rad/s | 10 % of the 20 to 37 rad/s in Unitree's [`g1_29dof.urdf`](https://github.com/unitreerobotics/unitree_ros/blob/master/robots/g1_description/g1_29dof.urdf) |
| Acceleration | 10 rad/s² | this demo's choice; Unitree's file gives none |
| Jerk | 80 rad/s³ | this demo's choice; Unitree's file gives none |

The model is from MuJoCo Menagerie, under BSD-3-Clause; see [models and licences](../README.md#models-and-licences).
