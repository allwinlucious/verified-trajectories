# Three axes: a pick-and-place gantry

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/gantry-dark.gif">
  <img src="../media/gantry-light.gif" alt="A three-axis gantry picks three boxes and stacks them. Beside it: the gripper's path in 3D and the three axes' motion as shares of their limits. Planned by this repository's verified binary for joints that already move.">
</picture>

**Planned by this repository's verified binary [`moving_axes_general`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/moving_axes_general)**, one call per move. The
gripper doesn't stop above the boxes: it passes those points while already moving up or down, which rounds the corners
of its path, and it passes the middle of each crossing at full speed. All three axes take exactly the same time for each
move. That time is at most one binary64 number later than the shortest one in which all three can end exactly on target.

The middle point is there for the lift. It starts a crossing rising and ends it descending, and the planner limits
speed, acceleration and jerk, but **not where an axis goes on the way**. Without that point the lift would spend the time
on a detour above its end stop. `checks.json` shows that every axis stays in its range; that is checked, not proved.

```sh
examples/run.sh gantry
```

This replays the binary's recorded answers in [`answers.json`](answers.json).

Kinematic playback: nothing is simulated, and collisions are not checked. Grasping is only drawn: a held box is placed
at the gripper. Results: [`checks.json`](checks.json).

## Limits

| | x and y | z | Real belt axis, [Festo ELGA-TB-KF-70](https://www.festo.com/gb/en/a/download-document/datasheet/8041857) |
|---|---:|---:|---:|
| Velocity | 1.2 m/s | 0.8 m/s | 5 m/s |
| Acceleration | 6 m/s² | 6 m/s² | 50 m/s² |
| Jerk | 60 m/s³ | 60 m/s³ | not given |

The demo stays below the real axis, as one would with loose parts. The jerk limits and the ranges are its own choice.
