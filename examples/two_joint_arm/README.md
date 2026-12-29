# Two joints: a horizontal arm

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/two_joint_arm-dark.gif">
  <img src="../media/two_joint_arm-light.gif" alt="A two-joint arm visits the five points of a star. Beside it: the tool tip's path in 3D and both joints' motion as shares of their limits. Planned by the verified multi-joint binary.">
</picture>

**Planned by this repository's verified binary [`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis)**, one call per move.
Both joints arrive at each point together to within rounding: the slower one sets the time, and the other is
stretched to it. Their proved durations agree within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, unless a joint has almost no way to go and stays still; no theorem says they are exactly equal. Between the points the tool's path is curved, because the plan is made for the joints and not for the tool.

```sh
examples/run.sh two_joint_arm
```

This replays the binary's recorded answers in [`answers.json`](answers.json). The inverse kinematics that chooses the
joint positions, the sampling and the picture are not verified.

Kinematic playback: nothing is simulated, and collisions are not checked. Results: [`checks.json`](checks.json).

## Limits

| | Shoulder | Elbow | Source |
|---|---:|---:|---|
| Range | ±105° | ±157.5° | [Omron eCobra 600 data sheet](https://assets.omron.com/m/13d6e5727e8ad4f4/original/eCobra-600-Lite-Standard-Pro-Datasheet.pdf) |
| Velocity | 115.8°/s | 216°/s | 30 % of the same data sheet's 386°/s and 720°/s |
| Acceleration | 12 rad/s² | 20 rad/s² | this demo's choice; the data sheet gives none |
| Jerk | 120 rad/s³ | 200 rad/s³ | this demo's choice; the data sheet gives none |

The model is original and only shares its reach (0.6 m) and joint limits with the real robot.
