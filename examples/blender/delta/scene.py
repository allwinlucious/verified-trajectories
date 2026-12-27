"""Step 2, in Blender: build the delta robot's scene and save it as build/blender-delta/{light,dark}.blend.

    Blender -b --factory-startup -P examples/blender/delta/scene.py -- build/blender-delta light

The studio, the belts and the machined parts are those of the first loop (../studio.py), with the furniture at a larger
scale. The three closed chains are then checked at every instant.
"""
import sys
from math import radians
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from blender import studio  # noqa: E402
from blender.furniture import Belt  # noqa: E402
from blender.studio import DARK, FRAMES, MOTION, SHIFTS, box, material  # noqa: E402

SCALE, PART, HEIGHT = (MOTION[k] for k in ("scale", "part", "height"))
BORED = 0.05                                   # edge of the first loop's part, which is made larger here [m]
POSTS, WIDE = 0.64, 0.06                       # y of the frame's posts, and how wide its profiles are [m]
LUGS, LUG = 0.371, HEIGHT + 0.279              # radius and height of the holes in the housing's three lugs [m]
LID, ROUND = HEIGHT + 0.350, 0.405             # a round plate over the housing's lid, and its radius [m]
TOP = LID + 0.018                              # the beam lies on it [m]


def add_stud(mesh):
    """The model's platform has a stud at five of its six corners. The sixth gets a copy of the first arm's."""
    x, y, z = next(r for r in MOTION["rods"] if r["rod"] == "Link_Axis1_2")["on_platform"]
    bar = y + 0.019                            # the stud begins here, at the end of a bar
    whole = bmesh.new()
    whole.from_mesh(mesh)
    faces = [f for f in whole.faces if min(v.co.y for v in f.verts) < bar - 1e-4 and all(
        v.co.y < bar + 1e-4 and abs(v.co.x - x) < 0.0125 and abs(v.co.z - z) < 0.0125 for v in f.verts)]
    edges, corners = {e for f in faces for e in f.edges}, {v for f in faces for v in f.verts}
    made = bmesh.ops.duplicate(whole, geom=[*corners, *edges, *faces])["geom"]
    bmesh.ops.rotate(whole, matrix=Matrix.Rotation(radians(-120), 3, "Z"),
                     verts=[v for v in made if isinstance(v, bmesh.types.BMVert)])
    whole.to_mesh(mesh)
    whole.free()


def robot():
    """Every mesh of the model, keyed to its place at every instant."""
    white = material("robot white", "#d6dade" if DARK else "#dadee2", Roughness=0.32, Coat_Weight=0.35, Coat_Roughness=0.12)
    black = material("robot black", "#1c1e21", Roughness=0.45)
    rods = material("rods", "#7d8894" if DARK else "#1c1e21", Roughness=0.45)
    metal = material("shaft", "#c4c8cc", Metallic=1.0, Roughness=0.32)
    look = {**dict.fromkeys(("base_link", "Link_Axis1", "Link_Axis2", "Link_Axis3"), white),
            **dict.fromkeys(("Link_Axis4_3", "Link_Axis4_4", "Link_Axis4_7"), metal),
            **{r["rod"]: rods for r in MOTION["rods"]}}
    made = {}
    for name, file in MOTION["files"].items():
        bpy.ops.wm.stl_import(filepath=str(studio.ROOT / "build/menagerie/irb360/meshes/visual" / file),
                              forward_axis="Y", up_axis="Z")
        o = made[name] = bpy.context.selected_objects[0]
        if name == "Link_Axis4_7":
            add_stud(o.data)
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=radians(35))
        o.data.materials.clear()
        o.data.materials.append(look.get(name, black))
        o.rotation_mode = "QUATERNION"
        if name in MOTION["still"]:
            o.location, o.rotation_quaternion = MOTION["still"][name][:3], MOTION["still"][name][3:]
        else:
            studio.animate(o, "location", studio.recorded(lambda s: s["meshes"][name][:3]))
            studio.animate(o, "rotation_quaternion", studio.recorded(lambda s: s["meshes"][name][3:]))
    plug = made["plug"] = studio.tube("plug", (0, 0, -0.018), (0, 0, 0.008), 0.0145, black)    # holds a part in its bore
    studio.animate(plug, "location", studio.recorded(lambda s: s["tip"]))
    return made


def check_chains(made):
    """The three closed chains, at every instant, by the known points of the model: each rod ends on its arm and on the
    platform, the rods of a pair are parallel, and their ends are on Pinocchio's chains."""
    def at(name, point):
        return made[name].matrix_world @ Vector(point)
    apart = turned = 0.0
    for f, frame in enumerate(FRAMES):
        for shift, instant in zip(SHIFTS, frame):
            whole = int(np.floor(f + shift))
            bpy.context.scene.frame_set(whole, subframe=float(f + shift - whole))
            rods = [(at(r["rod"], r["top"]), at(r["rod"], r["end"])) for r in MOTION["rods"]]
            for (top, end), r in zip(rods, MOTION["rods"]):
                apart = max(apart, (top - at(r["arm"], r["on_arm"])).length,
                            (end - at("Link_Axis4_7", r["on_platform"])).length)
            for (a, b), (c, d), (high, low) in zip(rods[::2], rods[1::2], instant["chains"]):
                turned = max(turned, ((b - a) - (d - c)).length)
                apart = max(apart, ((a + c) / 2 - Vector(high)).length, ((b + d) / 2 - Vector(low)).length)
    print(f"robot: the chains are closed within {1000 * apart:.3f} mm and the pairs parallel within {1000 * turned:.3f} mm")
    if not max(apart, turned) < 1e-4:
        raise SystemExit("Error: a chain is not closed")


def check_room(made):
    """No surface of the robot's moving parts, or of the pin, crosses one of the belts, the frame or a part."""
    def trees(objects):
        return [(o.name, BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices],
                                              [p.vertices[:] for p in o.data.polygons])) for o in objects]
    moving = [o for name, o in made.items() if name not in MOTION["still"]]
    others = [o for o in bpy.data.objects if o.type == "MESH" and o not in made.values()]
    parts = [o for o in others if o.name.startswith("part ")]
    still = trees(o for o in others if o not in parts)
    for f in range(len(FRAMES)):
        bpy.context.scene.frame_set(f)
        near = still + trees(parts)
        for name, mine in trees(moving):
            for other, theirs in near:
                if mine.overlap(theirs):
                    raise SystemExit(f"Error: {name} crosses {other} in frame {f}")
    print(f"robot: {len(moving)} moving parts cross nothing in {len(FRAMES)} frames")


def frame(looks):
    """Two posts and a beam of the belts' aluminium, and a round plate under it from which the robot hangs."""
    half = WIDE / 2
    studio.tube("round plate", (0, 0, LID), (0, 0, TOP), ROUND, looks["hood"], 128)
    studio.tube("rim", (0, 0, LID + 0.005), (0, 0, LID + 0.012), ROUND + 0.004, looks["accent"], 128)
    for angle in np.radians((36, 156, 276)):
        x, y = LUGS * np.cos(angle), LUGS * np.sin(angle)
        studio.tube("spacer", (x, y, LUG), (x, y, LID), 0.016, looks["metal"])
    for side in (-1, 1):
        y = side * POSTS
        box("post", (-half, y - half, 0.006), (half, y + half, TOP), looks["metal"], 0.003)
        box("post groove", (half - 0.001, y - 0.006, 0.05), (half + 0.0008, y + 0.006, TOP - 0.03), looks["black"], 0)
        box("post foot", (-half - 0.03, y - half - 0.03, 0), (half + 0.03, y + half + 0.03, 0.010), looks["black"], 0.003)
    box("beam", (-half, -POSTS - half, TOP), (half, POSTS + half, TOP + WIDE), looks["metal"], 0.003)
    box("beam groove", (half - 0.001, -POSTS, TOP + half - 0.006), (half + 0.0008, POSTS, TOP + half + 0.006), looks["black"], 0)
    for side in (-1, 1):
        y = side * (POSTS + half)
        box("cap", (-half, y - 0.003, TOP), (half, y + 0.003, TOP + WIDE), looks["black"], 0.002)


def paths():
    """The gripper's path: once down to the pick, and from there a branch to each of the four places. It follows each
    branch once each way."""
    times, points, begin = np.array(MOTION["path_t"]), np.array(MOTION["path"]), [*MOTION["begin"], MOTION["duration"]]

    def way(*moves):
        inside = np.any([(times >= begin[m]) & (times <= begin[m + 1]) for m in moves], axis=0)
        return times[inside], points[inside]

    def draw(line, *visits):
        line = line[[*studio.spaced(line[:-1], 0.003), -1]]
        passes = []
        for when, there in visits:
            passes.append(when[np.linalg.norm(line[:, None] - there[None], axis=2).argmin(axis=1)])
        studio.path(line, passes, 0.0028)
    draw(way(2)[1], *(way(6 * n + k) for n in range(4) for k in (1, 2)))
    for n in range(4):
        draw(way(6 * n + 3, 6 * n + 4)[1], way(6 * n + 3, 6 * n + 4), way(6 * n + 5, (6 * n + 6) % 24))


studio.begin()
looks = studio.furniture_looks()
made = robot()
big = studio.empty("furniture", scale=SCALE)
for i, belt in enumerate(MOTION["belts"]):
    studio.conveyor(Belt(**belt), i, looks, big)
frame(looks)
mesh = studio.block(BORED, material("anodised", "#f0702a", Metallic=0.85, Roughness=0.3), looks["black"])
mesh.transform(Matrix.Scale(PART / BORED, 4))
studio.carried(mesh)
bpy.context.view_layer.update()
check_chains(made)
check_room(made)
paths()
low, high = (-0.26, -1.06), (0.50, 1.06)
studio.stage([v / SCALE for v in low], [v / SCALE for v in high], SCALE, big)
studio.finish([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (-0.03 * SCALE, 0.0)]
              + [(0, y, TOP + WIDE) for y in (-POSTS, POSTS)], air=0.93, shift=0.002)
