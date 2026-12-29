# Four loops, rendered in Blender

- **The work cell:** a Franka arm takes parts from one belt to another, in 6.16 s.
- **[The humanoid](humanoid/README.md):** a Unitree G1 takes crates of these parts from one belt to another.
- **[The hand](hand/README.md):** a Shadow Hand counts.
- **[The delta robot](delta/README.md):** it takes parts from one belt and sets them down on another in groups of four.

All are played in real time.

**Everything that moves is planned by this repository's verified binaries:** joints that move together by
[`multi_axis`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/multi_axis), those that move on their own (the Franka's fingers, the belts) by
[`position_jerk`](https://github.com/allwinlucious/verified-trajectories/tree/3027e4a3/rattle/position_jerk). `position_jerk` also plans the delta robot's way along a line in
its motor angles. The answers are recorded ([Franka](answers.json)), with the binaries' SHA-256. The Franka's limits are
those of the [Franka demo](../franka/README.md#limits).

**The strip shows the speed of each joint**, as a share of that joint's own limit. All joints of a move start and stop
together, and none passes its limit. The strong line is always the joint that is nearest to its limit at that moment.

The blue line is the path of the fingertips, stronger where they have just been. The checks of the
[other demos](../README.md#what-is-checked-and-what-is-not) run on every planned motion first ([Franka](checks.json)).

Kinematic playback: nothing is simulated, and what a robot holds is drawn in its hand. Collisions are not checked for the
Franka. The joint positions at the stops come from a small inverse-kinematics solver, which is not verified either.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The scripts use a Mac's GPU (Metal).

```sh
examples/blender/run.sh arm test 1200 48 --still 62     # one picture of each theme
examples/blender/run.sh arm clip 640 40 --step 2        # a small clip, every second frame
examples/blender/run.sh arm final 1800 128              # every frame
```

The results are `NAME-{light,dark}.{png,webp,gif,mp4}` in `build/blender/`, which git ignores. The other loops take
`humanoid`, `hand` or `delta` in place of `arm`: see [the humanoid](humanoid/README.md#make-it), [the hand](hand/README.md#make-it)
and [the delta robot](delta/README.md#make-it).

To make the joined GIF on the front page, run all four loops with the same name, then join them in the demo container:

```sh
examples/blender/run.sh humanoid final 1800 128
examples/blender/run.sh arm final 1800 128
examples/blender/run.sh hand final 1800 128
examples/blender/run.sh delta final 1800 128
docker compose -f examples/docker-compose.yml run --rm -T demo python examples/blender/join.py final build/both
```

[`join.py`](join.py) puts the G1 first, then the Franka, then the hand, then the delta robot, 900 pixels wide at
25 pictures a second, with a 0.4 s fade while the robots stand still. It writes `build/both-{light,dark}.gif`, which are
`../media/blender-{light,dark}.gif`.

| Step | Script | Runs in |
|---|---|---|
| What happens, and when | [`cell.py`](cell.py), [`humanoid/cell.py`](humanoid/cell.py), [`hand/cell.py`](hand/cell.py), [`delta/cell.py`](delta/cell.py) | |
| Plan, check and export the joint angles | [`export.py`](export.py), [`humanoid/export.py`](humanoid/export.py), [`hand/export.py`](hand/export.py), [`delta/export.py`](delta/export.py) | Docker |
| Build the scene | [`scene.py`](scene.py), [`humanoid/scene.py`](humanoid/scene.py), [`hand/scene.py`](hand/scene.py), [`delta/scene.py`](delta/scene.py) | Blender |
| Render the frames | [`render.py`](render.py) | Blender |
| Add the page colour and the strip, encode the loop | [`compose.py`](compose.py) | Docker |

All loops share [`loop.py`](loop.py) (asking the binaries, exporting), [`furniture.py`](furniture.py) (the belts, also
for the check above) and [`studio.py`](studio.py) (materials, light, camera and everything else in Blender).

- **No motion is made up between frames.** `export.py` samples the plan three times for each frame: when the shutter
  opens, half way, and when it closes. Blender only blurs between these. `scene.py` stops if the fingertips, or the
  G1's hands, are more than 0.01 mm from where MuJoCo puts them at any of these instants, or if one of the delta robot's
  closed chains is open by more than 0.1 mm.
- **The loop closes** because all parts and all crates look alike and each belt moves on by whole places. The part
  that leaves stops inside the second hood, out of sight. The cycle begins and ends at rest, and lasts an even number of frames (a pause of about 0.1 s at the end makes up the difference).
- **After a change to the strip only**, no frame has to be rendered again: run the `export.py` of the loop and then
  `compose.py`, both in Docker as in [`run.sh`](run.sh).
- **After a change to the moves**, ask the binaries again with [`solve.sh arm`](solve.sh) (or `humanoid`, `hand` or `delta`), which
  needs [the crates built](../../docs/reproduce.md#the-rattle-binaries). A move without a recorded answer is an error.

On a MacBook with an M5 and 16 GB, a frame of the Franka's `final` takes 12 s, so both themes take a bit over an hour.
Blender's memory peaks at 2.8 to 2.9 GB with the cap that `run.sh` sets, and at about 7 GB without it. The first run on a
machine also compiles Blender's GPU code, which took five minutes.

## The file format

Animated GIF. GitHub's Markdown keeps it inside `<picture>`, so each theme gets its own loop, and serves the file
unchanged. A `<video>` that points into the repository is removed, so an MP4 can only be linked.

GIF, because macOS (and so Safari) decodes all earlier pictures of an animated WebP again for each picture. Measured on a
MacBook with an M5, 900 pixels and 152 pictures: WebP takes 25 ms a picture at the start and 290 ms at the end, GIF 3
ms throughout.

The front page's GIF is 15.0 MB (light) and 12.5 MB (dark). It would be 19.9 MB and 14.7 MB without one step in
[`join.py`](join.py): a pixel that changes by at most 2 of 255 levels stays as it is, so the renderer's faint noise is
not stored. Each loop starts afresh, or a trace of the one before would stay in the background. Measured in light with the
first two loops alone (9.9 MB): 128 colours save 24 %, no dithering 9 %, a weaker one 3 %, and gifsicle's lossy mode 2 %.
They are not used, because the noise step saves more and keeps the soft shadows as they are.

The same small clips (640 pixels wide, every second frame; the hand's before its last pose was held longer):

| | WebP | GIF | MP4 |
|---|---:|---:|---:|
| Franka, light | 0.67 MB | 1.33 MB | 0.12 MB |
| Franka, dark | 0.72 MB | 0.88 MB | 0.12 MB |
| G1, light | 0.74 MB | 0.98 MB | 0.12 MB |
| G1, dark | 0.73 MB | 0.74 MB | 0.12 MB |
| Hand, light | 0.74 MB | 1.59 MB | 0.15 MB |
| Hand, dark | 0.78 MB | 1.13 MB | 0.14 MB |
| Delta robot, light | 1.05 MB | 1.15 MB | 0.18 MB |
| Delta robot, dark | 0.97 MB | 0.90 MB | 0.15 MB |

GIF also has only 256 colours, which shows in the soft shadows.

## Sources

Three robots are from [MuJoCo Menagerie](../README.md#models-and-licences): the Franka Emika Panda and the Shadow Hand
(E3M5, right hand) under Apache-2.0 and the Unitree G1 under BSD-3-Clause. The delta robot is the model `irb360` of
[MecHaRo-Lab_IRB360](../README.md#models-and-licences), under Apache-2.0. All are downloaded and not stored here. The
renders leave out the makers' logos and names and use other materials. Everything else is made by the scripts, without
image textures.
