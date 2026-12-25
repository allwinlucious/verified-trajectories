# Three loops, rendered in Blender

- **The work cell:** a Franka arm takes parts from one belt to another, in 6.16 s.
- **[The humanoid](#the-humanoid):** a Unitree G1 takes crates of these parts from one belt to another, in 6.08 s.
- **[The hand](#the-hand):** a Shadow Hand counts to five, makes a fist and opens finger by finger, in 9.12 s.

All are played in real time.

**Everything that moves is planned by this repository's verified binaries:** joints that move together by
[`multi_axis`](../../rattle/multi_axis/NOTES.md), those that move on their own (the Franka's fingers, the belts, the hand
when it opens finger by finger) by [`position_jerk`](../../rattle/position_jerk/NOTES.md). Their answers are recorded
([Franka](answers.json), [G1](humanoid/answers.json), [hand](hand/answers.json)), with the binaries' SHA-256. The limits
are those of the [Franka](../franka/README.md#limits) and the [humanoid](../humanoid/README.md#limits) demos; the hand's
are [below](#the-hand).

**The strip shows the speed of each joint**, as a share of that joint's own limit. All joints of a move start and stop
together, and none passes its limit. The strong line is always the joint that is nearest to its limit at that moment.

The blue line is the path of the fingertips, or of the point between the G1's hands, stronger where they have just been.
The hand's fingertips leave short trails instead, only where they travel far, and the loop ends when these are gone.
The checks of the [other demos](../README.md#what-is-checked-and-what-is-not) run on every planned motion first
([Franka](checks.json), [G1](humanoid/checks.json), [hand](hand/checks.json)).

Kinematic playback: nothing is simulated, and what a robot holds is drawn in its hand. Collisions are not checked for the
Franka. The joint positions at the stops come from a small inverse-kinematics solver, which is not verified either.

## The humanoid

It bends its knees, takes a crate between both hands, stands up while it turns at the waist and sets the crate down on
the higher belt. Each move is a straight line in the space of its 29 joints, so hips, knees and ankles cancel and both
feet stay flat where they are. 22 joints move. The hip roll, hip yaw and ankle roll of both legs and the waist roll stay
still, so the strip leaves them out.

**The library plans joint motions, not balance.** Nothing here shows that a real G1 could do this: no force, torque,
friction or grip strength is computed. [`stance.py`](humanoid/stance.py) looks at the positions only, 50 times a second
with MuJoCo, and stops if one of these fails:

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

The centre of mass is that of a robot standing still. How fast it moves is not taken into account, although it turns with
up to 3.2 rad/s. "Itself" leaves out parts that are at most two joints apart on the same limb, because these always touch.
The robot's shapes are the model's own collision shapes, mostly convex hulls of its meshes, and the hands. The hands of this model cannot close: the palms press from the sides,
the thumbs lie over the rim and the fingers reach round the far corners.

## The hand

It has 24 joints and 20 drives: the last two joints of each finger share one, as in the model, and each takes half of its
angle. The maker says that the middle joint never bends less than the last one; here they bend equally.

- **All together:** from pose to pose, every joint starts and arrives at the same moment, although one has 0.01 rad to go
  and another 2.83 rad (joints with no way to go stay still). These six moves are straight lines in the space of the
  joints, each planned as one.
- **One after another:** out of the fist, the thumb begins and each finger follows 0.15 s later. Here every joint is
  planned alone and takes the shortest time its own limits allow, so the lines in the strip cross.

| Limit | Value | Source |
|---|---|---|
| Position | ranges from the model | MuJoCo Menagerie |
| Speed | 4 rad/s for four of the thumb's joints (THJ1, THJ3, THJ4, THJ5), 2 rad/s for all others | the maker's [description of the hand](https://github.com/shadow-robot/sr_common/tree/172c3d9c3715ee75eb10dfe4ee57e26a342b4529/sr_description/hand/xacro) |
| Acceleration, jerk | 10 /s and 100 /s² times the speed limit: 0.2 s to full speed | chosen; that description gives none |

A shared drive has twice the limits of one joint, because its angle is the sum of two.

**The hand does not touch itself.** [`clearance.py`](hand/clearance.py) measures the distances with MuJoCo 200 times a
second, between the model's collision shapes, and stops below 1 mm:

| Smallest distance between | Found |
|---|---:|
| two fingers | 1.3 mm |
| the thumb and a finger | 1.5 mm |
| a finger and the palm | 4.0 mm |
| the thumb and the palm | 7.7 mm |

Parts that are at most two joints apart on the same finger are left out, because these always touch. [`scene.py`](hand/scene.py)
also looks at the shapes that are drawn, in every frame, and stops if one passes through another. The thumb's angles were
searched for with this check in mind.

Nothing is simulated and nothing is grasped: no force, tendon or motor is computed, so nothing here
shows that a real hand could follow.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The scripts use a Mac's GPU (Metal).

```sh
examples/blender/run.sh arm test 1200 48 --still 62     # one picture of each theme
examples/blender/run.sh arm clip 640 40 --step 2        # a small clip, every second frame
examples/blender/run.sh arm final 1800 128              # every frame
examples/blender/run.sh humanoid final 1800 128         # the same for the humanoid
examples/blender/run.sh hand final 1800 128             # and for the hand
```

The results are `NAME-{light,dark}.{png,webp,gif,mp4}` in `build/blender/`, `build/blender-humanoid/` and
`build/blender-hand/`, which git ignores.

To make the joined GIF on the front page, run all loops with the same name, then join them in the demo container:

```sh
examples/blender/run.sh humanoid final 1800 128
examples/blender/run.sh arm final 1800 128
examples/blender/run.sh hand final 1800 128
docker compose -f examples/docker-compose.yml run --rm -T demo python examples/blender/join.py final build/both
```

[`join.py`](join.py) puts the G1 first, then the Franka, then the hand, 900 pixels wide at 25 pictures a second, with a
0.4 s fade while the robots stand still. It writes `build/both-{light,dark}.gif`.

| Step | Script | Runs in |
|---|---|---|
| What happens, and when | [`cell.py`](cell.py), [`humanoid/cell.py`](humanoid/cell.py), [`hand/cell.py`](hand/cell.py) | |
| Plan, check and export the joint angles | [`export.py`](export.py), [`humanoid/export.py`](humanoid/export.py), [`hand/export.py`](hand/export.py) | Docker |
| Build the scene | [`scene.py`](scene.py), [`humanoid/scene.py`](humanoid/scene.py), [`hand/scene.py`](hand/scene.py) | Blender |
| Render the frames | [`render.py`](render.py) | Blender |
| Add the page colour and the strip, encode the loop | [`compose.py`](compose.py) | Docker |

All loops share [`loop.py`](loop.py) (asking the binaries, exporting), [`furniture.py`](furniture.py) (the belts, also
for the check above) and [`studio.py`](studio.py) (materials, light, camera and everything else in Blender).

- **No motion is made up between frames.** `export.py` samples the plan three times for each frame: when the shutter
  opens, half way, and when it closes. Blender only blurs between these. `scene.py` stops if the fingertips, or the
  G1's hands, are more than 0.01 mm from where MuJoCo puts them at any of these instants.
- **The loop closes** because all parts and all crates look alike and each belt moves on by exactly one place. The part
  that leaves stops inside the second hood, out of sight. The hand ends in the pose it began with. The cycle begins and
  ends at rest, and lasts an even number of frames (a pause of about 0.1 s at the end makes up the difference).
- **After a change to the strip only**, no frame has to be rendered again: run the `export.py` of the loop and then
  `compose.py`, both in Docker as in [`run.sh`](run.sh).
- **After a change to the moves**, ask the binaries again with [`solve.sh arm`](solve.sh) (or `humanoid`, or `hand`), which
  needs [the crates built](../../docs/reproduce.md#the-rattle-binaries). A move without a recorded answer is an error.

On a MacBook with an M5 and 16 GB, a frame of the Franka's `final` takes 12 s, so both themes take a bit over an hour. A
frame of the G1's took 18 s while another render shared the GPU, which would make 1.5 hours. A frame of the hand's takes
about 11 s, so its frames in both themes take about 80 minutes. On an RTX 3080, a frame at 1800 pixels takes about 3 s
with `CYCLES_DEVICE=CUDA`, so the hand's 456 frames take about 23 minutes. Blender's memory peaks at 2.8 to 2.9 GB with the cap that `run.sh` sets, and at about 7 GB
without it. The first run on a machine also compiles Blender's GPU code, which took five minutes.

## The file format

Animated GIF. GitHub's Markdown keeps it inside `<picture>`, so each theme gets its own loop, and serves the file
unchanged. A `<video>` that points into the repository is removed, so an MP4 can only be linked.

GIF, because macOS (and so Safari) decodes all earlier pictures of an animated WebP again for each picture. Measured on a
MacBook with an M5, 900 pixels and 152 pictures: WebP takes 25 ms a picture at the start and 290 ms at the end, GIF 3
ms throughout.

The joined GIF of all three loops is 11.2 MB (light) and 9.3 MB (dark). It would be 15.3 MB and 11.0 MB without one step
in [`join.py`](join.py): a pixel that changes by at most 2 of 255 levels stays as it is, so the renderer's faint noise is not stored. Each loop starts afresh, or a trace of the one before would stay in the
background. Measured in light with the first two loops alone (9.9 MB): 128 colours save 24 %, no dithering 9 %, a weaker
one 3 %, and gifsicle's lossy mode 2 %. They are not used, because the noise step saves more and keeps the soft shadows as
they are.

The same small clips (640 pixels wide, every second frame; the hand's before its last pose was held longer):

| | WebP | GIF | MP4 |
|---|---:|---:|---:|
| Franka, light | 0.67 MB | 1.33 MB | 0.12 MB |
| Franka, dark | 0.72 MB | 0.88 MB | 0.12 MB |
| G1, light | 0.74 MB | 0.98 MB | 0.12 MB |
| G1, dark | 0.73 MB | 0.74 MB | 0.12 MB |
| Hand, light | 0.74 MB | 1.59 MB | 0.15 MB |
| Hand, dark | 0.78 MB | 1.13 MB | 0.14 MB |

GIF also has only 256 colours, which shows in the soft shadows.

## Sources

All three robots are from [MuJoCo Menagerie](../README.md#models-and-licences), downloaded and not stored here: the Franka
Emika Panda and the Shadow Hand (E3M5, right hand) under Apache-2.0 and the Unitree G1 under BSD-3-Clause.
The renders leave out the makers' logos and names and use other materials. The G1's head is open in the model, and a
plain dark visor closes it. Everything else is made by the scripts, without image textures.
