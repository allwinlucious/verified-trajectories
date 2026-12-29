# Blender loop: a delta robot sorts parts into groups

A delta robot takes parts from one belt, one after the other, and sets them down on another in groups of four, in 7.44 s, played in real time. The parts are those of the [first loop](../README.md), 7 cm instead of 5 cm wide. The blue lines are the paths of its gripper: one down to the pick, and from there one to each of the four places.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The result is in `build/blender-delta/`; more options and how the loops are built are on the [Blender page](../README.md#make-it).

```sh
examples/blender/run.sh delta final 1800 128
docker compose -f examples/docker-compose.yml run --rm -T demo python examples/blender/delta/export.py --check    # only plan and check
```

A frame takes about 10 s in light and 12 s in dark on a MacBook with an M5, so both themes take about 70 minutes.

## How it works

The robot, its masses and its payload of 1 kg are those of the [delta demo](../../delta/README.md), and so is the planning: a move is a straight line in the three motor angles, and the verified binary [`position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk) plans how far along it the robot is. The limits of each move are worked out from the torque that its motors may use. All 24 moves go from rest to rest. The belts are planned by `position_jerk` too. The recorded answers are in [`answers.json`](answers.json), the checks in [`checks.json`](checks.json).

**The limits are lower than in the demo:** one part takes about 1.8 s here and 0.73 s there.

| Limit of each motor | Here | In the delta demo |
|---|---:|---:|
| Torque | 20 N m | 80 N m |
| Speed | 4 rad/s | 12 rad/s |
| Jerk | 700 rad/s³ | 20000 rad/s³ |

The acceleration limit follows from the torque, move by move. The largest torque is 19.88 N m, and 19.89 N m is the bound for every moment. All these numbers are made up for the demos, not the manufacturer's data.

**The strip** shows the speed of the three motors, as shares of 4 rad/s. On a straight line in the motor angles their speeds keep the same ratio during a move, and all start and stop together.

## What is checked, and what is not

[`cell.py`](cell.py) stops if a planned motion passes a limit, if a motor may need more than its torque, or if the part in the gripper comes closer than 12 mm to another part or to the belts. The smallest distances found are 14 mm and 25 mm, 200 times a second.

[`scene.py`](scene.py) checks the known points of the model, carried along with its parts, at every instant that Blender gets: each of the six rods has to end on its arm and on the platform, the two rods of a pair have to be parallel, and their ends have to be on the closed chains of Pinocchio's model, all to within 0.1 mm. The model's rods are 0.05 mm too long for this plan. In every frame, the surfaces of the robot's moving parts and of the pin that holds the parts may not cross those of the belts, the frame or the parts.

Nothing is simulated: no force, friction or grip is computed for the picture, and the torques are those of a model without friction or bending.
