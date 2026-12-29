# Blender loop: a hand counts

A Shadow Hand counts to five, makes a fist and opens finger by finger, in 9.12 s, played in real time. Its fingertips leave short trails, only where they travel far. It ends in the pose it began with, and the loop ends when the trails are gone.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The result is in `build/blender-hand/`; more options and how the loops are built are on the [Blender page](../README.md#make-it).

```sh
examples/blender/run.sh hand final 1800 128
```

A frame takes about 11 s on a MacBook with an M5, so both themes take about 80 minutes, and about 3 s on an RTX 3080 with `CYCLES_DEVICE=CUDA`, so the 456 frames take about 23 minutes.

## How it works

It has 24 joints and 20 drives: the last two joints of each finger share one, as in the model, and each takes half of its angle. The maker says that the middle joint never bends less than the last one; here they bend equally.

- **All together:** from pose to pose, every joint starts and arrives at the same moment, although one has 0.01 rad to go and another 2.83 rad (joints with no way to go stay still). These six moves are straight lines in the space of the joints, each planned as one by [`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis).
- **One after another:** out of the fist, the thumb begins and each finger follows 0.15 s later. Here every joint is planned alone by [`position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk) and takes the shortest time its own limits allow, so the lines in the strip cross.

The recorded answers are in [`answers.json`](answers.json), the checks of every planned motion in [`checks.json`](checks.json).

| Limit | Value | Source |
|---|---|---|
| Position | ranges from the model | MuJoCo Menagerie |
| Speed | 4 rad/s for four of the thumb's joints (THJ1, THJ3, THJ4, THJ5), 2 rad/s for all others | the maker's [description of the hand](https://github.com/shadow-robot/sr_common/tree/172c3d9c3715ee75eb10dfe4ee57e26a342b4529/sr_description/hand/xacro) |
| Acceleration, jerk | 10 /s and 100 /s² times the speed limit: 0.2 s to full speed | chosen; that description gives none |

A shared drive has twice the limits of one joint, because its angle is the sum of two.

## What is only simulated

Nothing is simulated and nothing is grasped: no force, tendon or motor is computed, so nothing here shows that a real hand could follow. **The hand does not touch itself.** [`clearance.py`](clearance.py) measures the distances with MuJoCo 200 times a second, between the model's collision shapes, and stops below 1 mm. The smallest found between two fingers is 1.3 mm, between the thumb and a finger 1.5 mm, between a finger and the palm 4.0 mm and between the thumb and the palm 7.7 mm.

Parts that are at most two joints apart on the same finger are left out, because these always touch. [`scene.py`](scene.py) also looks at the shapes that are drawn, in every frame, and stops if one passes through another. The thumb's angles were searched for with this check in mind.
