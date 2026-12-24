"""Step 2, in Blender: build the humanoid's scene and save it as build/blender-humanoid/{light,dark}.blend.

    Blender -b --factory-startup -P examples/blender/humanoid/scene.py -- build/blender-humanoid light

The studio, the belts and the machined parts are those of the first loop (../studio.py), with the furniture at a larger
scale. The hands and the feet are then compared with MuJoCo's at every instant.
"""
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from blender import studio  # noqa: E402
from blender.furniture import Belt  # noqa: E402
from blender.studio import DARK, FRAMES, MOTION, material  # noqa: E402

SCALE, AXIS, TURN = (MOTION[k] for k in ("scale", "axis", "turn"))
LENGTH, WIDTH, HEIGHT = MOTION["crate"]
PART = 0.05                                    # edge of a machined part, as in the first loop [m]
LOGOS = {"logo_link.STL"}                      # the maker's name on the chest, left out


def visor(torso):
    """A dark visor for the model's head, which is open where the face is and has only a thin frame around it.

    The visor's edge runs inside that frame at every height, so no gap is left. In metres, from the torso's middle.
    """
    heights, middle = zip((0.42, 0.046), (0.41, 0.046), (0.40, 0.047), (0.39, 0.0445), (0.38, 0.042), (0.37, 0.038),
                          (0.36, 0.0325), (0.35, 0.023), (0.34, 0.012))     # half the width at the frame's middle
    fit = np.polynomial.Polynomial.fit(heights, middle, 4)
    rows, sides, edge = np.linspace(0.337, 0.428, 40), 96, 0.036            # `edge`: x of the frame's middle
    round_ = 2 * pi * np.arange(sides) / sides
    points = [(edge + (0.27 * fit(z) if cos(a) > 0 else 0.056) * cos(a), fit(z) * sin(a), z) for z in rows for a in round_]
    faces = [(r * sides + k, r * sides + (k + 1) % sides, (r + 1) * sides + (k + 1) % sides, (r + 1) * sides + k)
             for r in range(len(rows) - 1) for k in range(sides)]
    ends = [tuple(range(sides))[::-1], tuple(range((len(rows) - 1) * sides, len(rows) * sides))]
    mesh = bpy.data.meshes.new("visor")
    mesh.from_pydata(points, [], faces + ends)
    studio.add("visor", mesh, material("visor", "#0b0d10", Roughness=0.5, Specular_IOR_Level=0.25), torso, smooth=True)


def humanoid():
    white = material("robot white", "#eceef0" if DARK else "#dadee2", Roughness=0.32, Coat_Weight=0.35, Coat_Roughness=0.12)
    black = material("robot black", "#1c1e21", Roughness=0.45)
    dark = [f"{side}_{part}" for side in ("left", "right") for part in ("rubber_hand.STL", "wrist_yaw_link.STL",
            "wrist_roll_link.STL")] + ["waist_yaw_link_rev_1_0.STL", "waist_roll_link_rev_1_0.STL"]
    joints = MOTION["joints"]
    made = studio.robot(studio.ROOT / "build" / "menagerie" / "unitree_g1" / "assets",
                        {"metal": white, "black": black, **dict.fromkeys(dark, black)}, lambda s, name: s["q"][joints.index(name)], LOGOS, radians(35))
    visor(made["torso_link"])
    pelvis = made["pelvis"]                    # placed so that the left foot stays where it is
    pelvis.parent.location, pelvis.parent.rotation_quaternion = (0, 0, 0), (1, 0, 0, 0)
    pelvis.rotation_mode = "QUATERNION"
    studio.animate(pelvis, "location", studio.recorded(lambda s: s["pelvis"][:3]))
    studio.animate(pelvis, "rotation_quaternion", studio.recorded(lambda s: s["pelvis"][3:]))
    studio.check_robot([(made[f"{side}_wrist_yaw_link"], (0, 0, 0), lambda s, i=i: s["hands"][i])
                        for i, side in enumerate(("left", "right"))])


def crate(shell, inlay, block):
    """An open crate with six machined parts in it, as one mesh."""
    x, y, z, wall = LENGTH / 2, WIDTH / 2, HEIGHT / 2, 0.006
    pieces = [studio.box("wall", low, high, shell, 0.0018) for low, high in (
        ((-x, -y, -z), (x, y, -z + wall)), ((-x, -y, -z), (-x + wall, y, z)), ((x - wall, -y, -z), (x, y, z)),
        ((-x, -y, -z), (x, -y + wall, z)), ((-x, y - wall, -z), (x, y, z)))]
    top = z - 0.012                            # the parts end a little below the rim
    pieces.append(studio.box("inlay", (-x + wall, -y + wall, -z + wall), (x - wall, y - wall, top - 0.03), inlay, 0))
    for i in (-0.5, 0.5):
        for k in (-1, 0, 1):
            o = studio.add("part", block, None)
            o.location = (i * 0.062, k * 0.064, top - PART / 2)
            pieces.append(o)
    bpy.context.view_layer.update()
    for o in pieces:                           # one mesh, with the bevels applied
        o.data = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear()
        o.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    mesh = pieces[0].data
    bpy.data.objects.remove(pieces[0])
    return mesh


studio.begin()
looks = studio.furniture_looks()
humanoid()
big = studio.empty("furniture", scale=SCALE)
for i, belt in enumerate(MOTION["belts"]):
    turn = belt["side"] * (TURN - pi / 2)
    turned = studio.empty(belt["name"], None, (AXIS[i], 0, 0), (cos(turn / 2), 0, 0, sin(turn / 2)), SCALE)
    studio.conveyor(Belt(**belt), i, looks, turned)
orange = material("anodised", "#f0702a", Metallic=0.85, Roughness=0.3)
shell = material("crate", "#aeb8c4" if DARK else "#c3cbd4", Roughness=0.45)
inlay = material("inlay", "#5d6874", Roughness=0.6)
studio.carried(crate(shell, inlay, studio.block(PART, orange, looks["black"])))
points = np.array(MOTION["path"])
kept = [*studio.spaced(points, 0.006), len(points) - 1]
when = np.array(MOTION["path_t"])[kept]
studio.path(points[kept], [when, when], 0.0035)
low, high = (-0.30, -1.30), (0.66, 1.30)
studio.stage([v / SCALE for v in low], [v / SCALE for v in high], SCALE, big)
studio.finish([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (-0.05, 0.0)]
              + [(x, y, 1.32) for x in (-0.12, 0.15) for y in (-0.15, 0.15)], air=0.95, shift=-0.007)          # the head
