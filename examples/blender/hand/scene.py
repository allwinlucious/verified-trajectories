"""Step 2, in Blender: build the hand's scene and save it as build/blender-hand/{light,dark}.blend.

    Blender -b --factory-startup -P examples/blender/hand/scene.py -- build/blender-hand light

The studio is that of the other loops (../studio.py), at a smaller scale. The fingertips are then compared with MuJoCo's
at every instant, and the drawn parts are searched for any place where one passes through another.
"""
import sys
from itertools import combinations
from math import radians
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from blender import studio  # noqa: E402
from blender.studio import DARK, FRAMES, MOTION, box, material  # noqa: E402

SCALE = 0.30                                   # of the plate, its holes and the light, against the first loop
TURN = radians(-14)                            # the palm looks a little past the camera
FAR = 0.06                                     # a fingertip that travels less in a move leaves no trail [m]
LASTS = 0.55                                   # how long a trail can be seen [s]
BESIDE = 0.040                                 # how far a finger's trail stays from the thumb's tip [m]
DEEP = 0.172                                   # how much of the forearm is below the plate [m]


def hand():
    white = material("robot white", "#d6dade" if DARK else "#c6ccd2", Roughness=0.32, Coat_Weight=0.35, Coat_Roughness=0.12)
    black = material("robot black", "#1c1e21", Roughness=0.45)
    metal = material("aluminium", "#c4c8cc", Metallic=1.0, Roughness=0.32)
    dark = ["f_distal_pst.obj", "th_distal_pst.obj", "forearm_1.obj"]
    made = studio.robot(studio.ROOT / "build" / "menagerie" / "shadow_hand" / "assets",
                        {"black": white, "gray": white, "metallic": metal, **dict.fromkeys(dark, black)},
                        lambda s, name: s["q"][name], sharp=radians(35))
    # upright: export.py gives all points as seen from the forearm
    made["rh_forearm"].parent.rotation_quaternion = (1, 0, 0, 0)
    studio.check_robot([(made[body], MOTION["tip"], lambda s, i=i: s["tips"][i]) for i, body in enumerate(MOTION["tips"])])
    check_meshes(made)
    stand = studio.empty("stand", None, (0, 0, -DEEP), (np.cos(TURN / 2), 0, 0, np.sin(TURN / 2)))
    made["rh_forearm"].parent.parent = stand
    return stand


def check_meshes(made):
    """No drawn part passes through another one, in any frame. Parts that share a joint do, and are left out."""
    parents = {b["name"]: b["parent"] for b in MOTION["robot"]}
    parts = {}
    for name, turning in made.items():
        for o in turning.children:
            if o.type == "MESH":
                o.data.calc_loop_triangles()
                corners = np.empty(3 * len(o.data.vertices))
                o.data.vertices.foreach_get("co", corners)
                parts.setdefault(name, []).append((o, corners.reshape(-1, 3), [t.vertices[:] for t in o.data.loop_triangles]))

    def near(a, b):                            # the same limb, up to two joints apart
        return a in (parents[b], parents[parents[b]] if parents[b] else None)
    pairs = [(a, b) for a, b in combinations(parts, 2) if not near(a, b) and not near(b, a)]
    for f in range(len(FRAMES)):
        bpy.context.scene.frame_set(f)
        trees = {}
        for name, some in parts.items():
            trees[name] = []
            for o, corners, triangles in some:
                place = np.array(o.matrix_world)
                trees[name].append(BVHTree.FromPolygons((corners @ place[:3, :3].T + place[:3, 3]).tolist(), triangles,
                                                        all_triangles=True))
        for a, b in pairs:
            if any(x.overlap(y) for x in trees[a] for y in trees[b]):
                raise SystemExit(f"Error: {a} passes through {b} in frame {f}")
    print(f"robot: no drawn part passes through another one, {len(pairs)} pairs in {len(FRAMES)} frames")


def trails(stand):
    """The way of each fingertip in each move, visible for a moment after it has passed. Short ways are left out."""
    look = studio.trail_material(LASTS)
    times = np.array(MOTION["path_t"])
    place = np.array(stand.matrix_world)
    thumb, *fingers = (np.array(MOTION["path"]) @ place[:3, :3].T + place[:3, 3]).transpose(1, 0, 2)
    for points in (thumb, *fingers):
        for begin, end in zip(MOTION["begin"], [*MOTION["begin"][1:], MOTION["duration"]]):
            move = (times >= begin) & (times <= end)
            line, when = points[move], times[move]
            way = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
            if way[-1] > FAR:
                if points is not thumb:        # a finger that opens past the thumb: its trail begins beyond it
                    near = [np.linalg.norm(thumb[(times >= t) & (times <= t + LASTS)] - p, axis=1).min() < BESIDE
                            for p, t in zip(line[way < way[-1] / 2], when)]
                    begins = max(np.flatnonzero(near), default=-1) + 1
                    line, when = line[begins:], when[begins:]
                kept = studio.spaced(line, 0.0012)
                studio.trail(line[kept], when[kept], 0.0011, look)


studio.begin()
stand = hand()
bpy.context.view_layer.update()
trails(stand)
small = studio.empty("small", scale=SCALE)
low, high = (-0.09, -0.18), (0.09, 0.18)
studio.stage([v / SCALE for v in low], [v / SCALE for v in high], SCALE, small)
looks = studio.furniture_looks()
studio.tube("rim", (0, 0, 0), (0, 0, 0.002), 0.0765, looks["accent"], 128)
studio.tube("flange", (0, 0, 0), (0, 0, 0.005), 0.0745, looks["hood"], 128)
studio.finish([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (-0.03 * SCALE, 0.0)]
              + [(0.02, y, 0.455 - DEEP) for y in (-0.03, 0.03)], air=0.94, shift=0.0)   # the middle fingertip
