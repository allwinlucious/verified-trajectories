# Three motors, one platform: a delta robot within its torque limits

A pick-and-place delta robot moves a box in six moves, once with guessed motor acceleration limits and once with limits worked out from the motors' torque limit. Its shape is the model `irb360` of [MecHaRo-Lab_IRB360](https://github.com/micmzr/MecHaRo-Lab_IRB360/tree/5a20636db4a68dccb87a88f84fbd52afabcbf276/ws_ros2_abb/src/irb360) (Apache-2.0), and so are the lengths: base, arms, rods and platform. **Masses, inertias, payload and torque limit are made up for this demo** ([`robot.py`](robot.py)), in the size of such a robot, and are not the manufacturer's data: 80 N m a motor at the arm's axis, a payload of 1 kg.

| Acceleration limits | Cycle | Largest torque, share of the limit |
|---|---:|---:|
| guessed: 200 rad/s² for every motor | 0.716 s | 171 %, too much |
| from the torque limits, move by move | 0.727 s | 95.8 % (96.0 % is the bound for every moment) |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../media/delta-dark.gif">
  <img src="../media/delta-light.gif" alt="A delta robot moves a box in six moves, first with guessed acceleration limits, then with limits from the torques. Beside it: the torque of its three motors over time and their limit of 80 N m, which the first run passes and the second does not.">
</picture>

*Planned by this repository's verified binary `position_jerk`, shown at a quarter of the speed. The robot is posed in MuJoCo, not simulated.*

## Run it

```sh
examples/run.sh delta            # plan, check, print the table, draw the clip
examples/run.sh delta --check    # only plan and check
examples/run.sh delta --still 1.3 --theme dark    # one frame, 1.3 s into the clip, as a PNG
examples/run.sh delta --test     # lengths, the model against virtual work, the bounds, and a check that has to fail
```

The clip (`examples/media/delta-{light,dark}.gif`) shows both runs, one after the other. The model is downloaded on the first run. [`demo.py`](demo.py) reads from top to bottom: places, limits, plan, check. The verified binary's answers are recorded in [`answers.json`](answers.json); `examples/run.sh --solve` asks again.

## How it works

- **Model:** [Pinocchio](https://github.com/stack-of-tasks/pinocchio) with the three loops closed: inverse dynamics of the opened arms, then the forces that hold each rod on the platform. An independent calculation by virtual work ([`bounds.py`](bounds.py)) gives the same torques at random poses, speeds and accelerations.
- **A move** is a straight line in the motor angles, `q(s) = q0 + s (q1 - q0)`, so a motor's torque is `m(s) s'' + c(s) s'² + g(s)`. The [verified binary `position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk) plans `s` from rest to rest under limits on `s'`, `s''` and `s'''`.
- **Limits:** `m`, `c` and `g` are computed at 2000 values of `s`. Between them they change at most by a bound that follows from the lengths and masses and from how far the pose is from a singular one. The limit on `s''` keeps every motor within its torque with these margins, less what the check below can add between two samples, which is worked out from the same bounds. It is the same for speeding up and braking. The motors' speed and jerk limits bound `s'` and `s'''`.
- **Check:** the torque of the finished motion at samples at most 10 µs apart, plus the most it can change in between, which is finite because the jerk is limited. So the bound holds at every moment. Standing still, a motor holds a weight that is among the samples.
- **Path:** a line in motor angles is a curve of the platform, here up to 57 mm from the straight line. The box stays above the table. Results: [`checks.json`](checks.json).

## What is only computed or simulated

This is a calculation with margins for a model, **not a machine-checked proof**. Nothing is simulated. Only the planner's solver is proved: not the model, the bounds or the check, and rounding in floating point is not bounded in them.

The model has no friction, no play, no bending, no gear losses and one torque limit at all speeds. Its two rods per arm count as one of their joint mass. No controller has to follow the motion. The box is gripped and released at once, and the clip only poses the robot: no contact or collision is computed, apart from the box's height above the table.
