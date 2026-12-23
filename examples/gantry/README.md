# Three axes: a pick-and-place gantry

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/gantry-dark.gif">
  <img src="../media/gantry-light.gif" alt="A three-axis gantry picks three boxes and stacks them. Beside it: the gripper's path in 3D and the three axes' motion as shares of their limits. Planned by Ruckig, not by verified code.">
</picture>

**Planned by Ruckig, not by verified code.** Ruckig also synchronises the axes. The gripper doesn't stop above the
boxes: it passes those points while already moving up or down, which rounds the corners of its path. That is why this
demo is still on Ruckig: the verified binary for several joints only moves from rest to rest.

```sh
examples/run.sh gantry
```

Kinematic playback: nothing is simulated, and collisions are not checked. Grasping is only drawn: a held box is placed
at the gripper. Results: [`checks.json`](checks.json).

## Limits

| | x and y | z | Real belt axis, [Festo ELGA-TB-KF-70](https://www.festo.com/gb/en/a/download-document/datasheet/8041857) |
|---|---:|---:|---:|
| Velocity | 1.2 m/s | 0.8 m/s | 5 m/s |
| Acceleration | 6 m/s² | 6 m/s² | 50 m/s² |
| Jerk | 60 m/s³ | 60 m/s³ | not given |

The demo stays below the real axis, as one would with loose parts. The jerk limits and the ranges are its own choice.
