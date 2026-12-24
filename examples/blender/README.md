# The work cell, rendered in Blender

A Franka arm takes parts from one belt to another, in a loop of 6.16 s, played in real time.

**Everything that moves is planned by this repository's verified binaries:** the seven arm joints by
[`multi_axis`](../../rattle/multi_axis/NOTES.md), each finger and the belts by
[`position_jerk`](../../rattle/position_jerk/NOTES.md). Their answers are recorded in [`answers.json`](answers.json),
with the binaries' SHA-256. The arm's limits are those of [the Franka demo](../franka/README.md#limits).

The blue line is the path of the fingertips, stronger where they have just been. The strip shows the speed of the base
joint, which reaches its limit twice in each loop and never passes it. The checks of the [other
demos](../README.md#what-is-checked-and-what-is-not) run on every planned motion first ([`checks.json`](checks.json)).

Kinematic playback: nothing is simulated, collisions are not checked, and a held part is drawn at the fingertips.
The joint positions at the four stops come from a small inverse-kinematics solver, which is not verified either.

## Make it

Blender 5.3.1 has to be installed; everything else runs in Docker. The scripts use a Mac's GPU (Metal).

```sh
examples/blender/run.sh test 1200 48 --still 62     # one picture of each theme
examples/blender/run.sh clip 640 40 --step 2        # a small clip, every second frame
examples/blender/run.sh final 1800 128              # every frame
```

The results are `build/blender/NAME-{light,dark}.{png,webp,gif,mp4}`, which git ignores.

| Step | Script | Runs in |
|---|---|---|
| What happens in the cell, and when | [`cell.py`](cell.py) | |
| Plan, check and export the joint angles | [`export.py`](export.py) | Docker |
| Build the scene | [`scene.py`](scene.py) | Blender |
| Render the frames | [`render.py`](render.py) | Blender |
| Add the page colour and the strip, encode the loop | [`compose.py`](compose.py) | Docker |

- **No motion is made up between frames.** `export.py` samples the plan three times for each frame: when the shutter
  opens, half way, and when it closes. Blender only blurs between these. `scene.py` stops if the fingertips are more
  than 0.01 mm from where MuJoCo puts them at any of these instants.
- **The loop closes** because all parts look alike and each belt moves on by exactly one place. The part
  that leaves stops inside the second hood, out of sight. The cycle begins and
  ends at rest, and lasts an even number of frames (a pause of about 0.1 s at the end makes up the difference).
- **After a change to the moves**, ask the binaries again with [`solve.sh`](solve.sh), which needs [the crates
  built](../../docs/reproduce.md#the-rattle-binaries). A move without a recorded answer is an error.

On a MacBook with an M5 and 16 GB, a frame of `final` takes 12 s, so both themes take a bit over an hour. Blender's memory
peaks at 2.8 GB with the cap that `run.sh` sets, and at about 7 GB without it. The first run on a machine also compiles
Blender's GPU code, which took five minutes.

## The file format

Animated WebP. GitHub's Markdown keeps it inside `<picture>`, so each theme gets its own loop, and serves the file
unchanged. A `<video>` that points into the repository is removed, so an MP4 can only be linked. The same small clip (640
pixels wide, 77 frames):

| | WebP | GIF | MP4 |
|---|---:|---:|---:|
| Light | 0.58 MB | 1.27 MB | 0.12 MB |
| Dark | 0.64 MB | 0.86 MB | 0.11 MB |

GIF also has only 256 colours, which shows in the soft shadows. At 1800 pixels and 25 frames a second, the WebP is
estimated at 4 to 5 MB for each theme (from how the small clip grows with its width and its number of
frames).

## Sources

The arm is the Franka Emika Panda of [MuJoCo Menagerie](../README.md#models-and-licences), under Apache-2.0,
downloaded and not stored here. The renders leave out two of its meshes, the maker's logo and name, and use other
materials. The rest of the scene is made by `scene.py`, without image textures.
