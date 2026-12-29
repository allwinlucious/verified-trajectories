# One joint: a camera carriage on a linear rail

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/rail-dark.gif">
  <img src="../media/rail-light.gif" alt="A camera carriage moves along a rail above a row of parts. Beside it: the camera's path in 3D with its velocity drawn as a curtain, and the joint's position, velocity, acceleration and jerk, which stay within their limits.">
</picture>

**Planned by this repository's verified binaries.** Each move is one call:

| Move | Binary |
|---|---|
| Along the whole rail, rest to rest | [`position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk) |
| Arrive at the first part already moving at the scanning speed of 0.4 m/s | [`position_jerk_general`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk_general) |
| Scan the parts at 0.4 m/s | `position_jerk_general`, with the velocity limit lowered to 0.4 m/s |
| Turn round and pass a point behind at 0.5 m/s | `position_jerk_general` |
| Turn round again and stop at home | `position_jerk_general` |

Each move is the fastest one possible between its two states, to within a proved rounding error. The sequence as a
whole is not claimed to be: the points and the speeds at them were chosen by hand.

```sh
examples/run.sh rail
```

This replays the binaries' recorded answers in [`answers.json`](answers.json), which also names the binaries by their
SHA-256. `position_jerk` is the one measured in [`readme-figures.json`](../../docs/data/readme-figures.json). With
[the crates built](../../docs/reproduce.md#the-rattle-binaries), `examples/run.sh --solve` asks the binaries again and
records what they answer. A move without a recorded answer is an error.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/rail-profile-dark.png">
  <img src="../media/rail-profile-light.png" width="900" alt="The camera rail's position, velocity, acceleration and jerk over 7.1 s, each within its limits, drawn as dashed lines. Five moves: rest to rest, arrive at a point already moving, scan at a lower speed limit, turn round, and return home">
</picture>

## Not covered by the proofs

- Reading and writing the numbers, joining the moves and evaluating the phases. Each move starts from the previous
  move's target, not from the end it reached; [`checks.json`](checks.json) records the largest gap, about 1·10⁻¹⁶ m.
- The picture. MuJoCo only draws the carriage at the planned position; nothing is simulated.

## Limits

| | Velocity | Acceleration | Jerk | Position |
|---|---:|---:|---:|---:|
| This demo | 1 m/s (0.4 while scanning) | 3 m/s² | 20 m/s³ | ±0.8 m |
| A real belt axis, [Festo ELGA-TB-KF-70](https://www.festo.com/gb/en/a/download-document/datasheet/8041857) | 5 m/s | 50 m/s² | not given | |

The demo stays far below the real axis so that the eye can follow, as one might for a camera on a mast. The jerk limit
and the rail's length are the demo's own choice.
