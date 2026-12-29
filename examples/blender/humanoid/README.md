# Blender loop: a humanoid moves crates

A Unitree G1 bends its knees, takes a crate between both hands, stands up while it turns at the waist and sets the crate down on the higher belt, in 6.08 s, played in real time. The blue line is the path of the point between its hands. The G1's head is open in the model, and a plain dark visor closes it.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The result is in `build/blender-humanoid/`; more options and how the loops are built are on the [Blender page](../README.md#make-it).

```sh
examples/blender/run.sh humanoid final 1800 128
```

A frame took 18 s on a MacBook with an M5 while another render shared the GPU, which would make 1.5 hours.

## How it works

Each move is a straight line in the space of its 29 joints, planned by the verified binary [`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis), so hips, knees and ankles cancel and both feet stay flat where they are. 22 joints move. The hip roll, hip yaw and ankle roll of both legs and the waist roll stay still, so the strip leaves them out. The limits are those of the [humanoid demo](../../humanoid/README.md#limits); the recorded answers are in [`answers.json`](answers.json), the checks of every planned motion in [`checks.json`](checks.json).

## What is only simulated

**The library plans joint motions, not balance.** Nothing here shows that a real G1 could do this: no force, torque, friction or grip strength is computed. [`stance.py`](stance.py) looks at the positions only, 50 times a second with MuJoCo, and stops if one of these fails:

| Checked | Asked for | Found |
|---|---:|---:|
| The centre of mass, with a crate of 2.5 kg, stays inside the feet, by | 3 cm | 6.1 cm |
| Neither foot moves, by more than | 0.01 mm | 0.00 mm |
| The robot stays away from itself, by | 1 cm | 2.3 cm |
| The robot stays away from the belts, by | 1 cm | 3.2 cm |
| All but the hands and wrists stay away from the crates, by | 1 cm | 1.1 cm |
| The held crate stays away from the belts' frames, by | 1 cm | 1.7 cm |
| No point of a hand or wrist is inside a crate, by more than | 2 mm | 0.0 mm |
| The hands do not slide along the crate, by more than | 2 mm | 1.1 mm |

The centre of mass is that of a robot standing still. How fast it moves is not taken into account, although it turns with up to 3.2 rad/s. "Itself" leaves out parts that are at most two joints apart on the same limb, because these always touch. The robot's shapes are the model's own collision shapes, mostly convex hulls of its meshes, and the hands. The hands of this model cannot close: the palms press from the sides, the thumbs lie over the rim and the fingers reach round the far corners.
