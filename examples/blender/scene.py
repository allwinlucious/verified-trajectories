"""Step 2, in Blender: build the work cell and save it as build/blender/{light,dark}.blend.

    Blender -b --factory-startup -P examples/blender/scene.py -- light

Reads build/blender/motion.json (export.py) and the robot's meshes (examples/fetch_models.sh). Every other shape and
every material is made here; there are no image textures. The robot is a tree of bodies, and each joint is turned to
the planned angle at three instants of every frame. The arm's position is then compared with MuJoCo's.
"""
import json
import sys
from math import pi, radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "blender"
ASSETS = ROOT / "build" / "menagerie" / "franka_emika_panda" / "assets"
THEME = sys.argv[sys.argv.index("--") + 1]
DARK = THEME == "dark"
MOTION = json.loads((BUILD / "motion.json").read_text())
PICK, PLACE, PITCH, PART = (MOTION[k] for k in ("pick", "place", "pitch", "part"))
FRAMES = MOTION["frames"]
SHIFTS = np.array([-MOTION["shutter"] / 2, 0, MOTION["shutter"] / 2])
MOUTH, REACH, INNER = 0.70, 0.84, 0.235        # |y| where a hood begins, where a belt ends, and its inner end
LOGOS = {"link6_1.obj", "link5_1.obj"}          # the maker's logo and lettering on the arm, left out


# Materials

def colour(text):
    """'#rrggbb' as linear RGBA."""
    c = np.array([int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return (*np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4), 1.0)


def material(name, base, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = colour(base)
    for key, value in inputs.items():
        shader.inputs[key.replace("_", " ")].default_value = value
    return m


def node(m, kind, inputs=(), **settings):
    """Adds a node; `inputs` are values or sockets."""
    n = m.node_tree.nodes.new(kind)
    for key, value in settings.items():
        setattr(n, key, value)
    for socket, value in zip(n.inputs, inputs):
        if isinstance(value, bpy.types.NodeSocket):
            m.node_tree.links.new(value, socket)
        elif value is not None:
            socket.default_value = value
    return n


def math(m, operation, *inputs):
    return node(m, "ShaderNodeMath", inputs, operation=operation).outputs[0]


def link(m, socket, name):
    m.node_tree.links.new(socket, m.node_tree.nodes["Principled BSDF"].inputs[name])


def bump(m, height, distance):
    n = m.node_tree.nodes.new("ShaderNodeBump")
    n.inputs["Distance"].default_value = distance
    m.node_tree.links.new(height, n.inputs["Height"])
    link(m, n.outputs[0], "Normal")


def mix(m, factor, a, b):
    n = m.node_tree.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    m.node_tree.links.new(factor, n.inputs[0])
    n.inputs[6].default_value, n.inputs[7].default_value = colour(a), colour(b)
    return n.outputs[2]


def coordinates(m):
    where = node(m, "ShaderNodeTexCoord").outputs["Object"]
    return node(m, "ShaderNodeSeparateXYZ", [where]).outputs


def plate():
    """The base plate: painted metal with a grid of threaded holes."""
    a, b = ("#2b3038", "#59636f") if DARK else ("#aeb5bd", "#3c4149")
    m = material("plate", a, Roughness=0.42, Metallic=0.35)
    x, y, _ = coordinates(m)
    square = [math(m, "POWER", math(m, "SUBTRACT", math(m, "FRACT", math(m, "DIVIDE", c, 0.05)), 0.5), 2.0) for c in (x, y)]
    away = math(m, "SQRT", math(m, "ADD", *square))
    hole = math(m, "LESS_THAN", away, 0.075)
    link(m, mix(m, hole, a, b), "Base Color")
    return m


def belt_material():
    """Rubber with fine ribs across the belt, so that one can see it move."""
    m = material("belt", "#15181c", Roughness=0.6)
    _, y, _ = coordinates(m)
    rib = math(m, "FRACT", math(m, "DIVIDE", y, PITCH / 14))
    link(m, mix(m, math(m, "LESS_THAN", rib, 0.18), "#1b1f24", "#3a4048"), "Base Color")
    return m


def path_material():
    """The path of the fingertips: a faint line, bright where the tool has just been.

    `pass1` and `pass2` hold when the tool passes a point, as shares of the cycle; `clock` is the time now.
    """
    m = material("path", "#1f6feb", Roughness=0.5)
    clock = node(m, "ShaderNodeValue")
    clock.name = "clock"
    ages = [math(m, "FRACT", math(m, "ADD", math(m, "SUBTRACT", clock.outputs[0],
            node(m, "ShaderNodeAttribute", attribute_name=name).outputs["Fac"]), 1.0)) for name in ("pass1", "pass2")]
    age = math(m, "MULTIPLY", math(m, "MINIMUM", *ages), MOTION["duration"])
    glow = math(m, "EXPONENT", math(m, "DIVIDE", age, -0.45))
    low, high = (0.35, 5.0) if DARK else (0.25, 1.1)
    link(m, math(m, "ADD", math(m, "MULTIPLY", glow, high), low), "Emission Strength")
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = colour("#2f81f7" if DARK else "#1f6feb")
    for f in range(len(FRAMES) + 1):
        clock.outputs[0].default_value = f / len(FRAMES)
        clock.outputs[0].keyframe_insert("default_value", frame=f)
    return m


# Shapes

def add(name, mesh, mat, parent=None, smooth=False):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        mesh.materials.append(mat)
    if smooth:
        mesh.shade_smooth()
    o.parent = parent
    return o


def bevel(o, width, segments=3):
    b = o.modifiers.new("bevel", "BEVEL")
    b.width, b.segments, b.limit_method, b.harden_normals = width, segments, "ANGLE", True
    o.data.shade_smooth()
    return o


def box(name, low, high, mat, edge=0.003, parent=None):
    low, high = np.array(low, float), np.array(high, float)
    corners = [[(low, high)[i][0], (low, high)[j][1], (low, high)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    o = add(name, mesh, mat, parent)
    return bevel(o, edge) if edge else o


def tube(name, a, b, radius, mat, sides=48):
    """A closed cylinder from a to b."""
    a, b = Vector(a), Vector(b)
    turn = (b - a).to_track_quat("Z", "Y")
    ring = [Vector((radius * np.cos(2 * pi * i / sides), radius * np.sin(2 * pi * i / sides), 0)) for i in range(sides)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([p + turn @ r for p in (a, b) for r in ring], [],
                     [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
                     + [tuple(range(sides))[::-1], tuple(range(sides, 2 * sides))])
    return bevel(add(name, mesh, mat), min(radius / 5, 0.0015), 2)


def animate(o, path, values):
    """Keys `values` (one row for each frame and shutter instant) on the property `path`, with straight lines between."""
    values = np.asarray(values, float).reshape(len(FRAMES) * 3, -1)
    times = (np.arange(len(FRAMES))[:, None] + SHIFTS).ravel()
    o.animation_data_create()
    if not o.animation_data.action:
        o.animation_data.action = bpy.data.actions.new(o.name)
    for i, row in enumerate(values.T):
        curve = o.animation_data.action.fcurve_ensure_for_datablock(o, path, index=i)
        curve.keyframe_points.add(len(times))
        curve.keyframe_points.foreach_set("co", np.column_stack([times, row]).ravel())
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        curve.update()


def recorded(read):
    return [read(instant) for frame in FRAMES for instant in frame]


# The cell

def robot():
    looks = {
        "white": material("robot white", "#eceef0", Roughness=0.32, Coat_Weight=0.35, Coat_Roughness=0.12),
        "off_white": material("robot grey", "#d5d9dd", Roughness=0.38, Coat_Weight=0.2, Coat_Roughness=0.2),
        "black": material("robot black", "#1c1e21", Roughness=0.45),
        "light_blue": material("robot ring", "#2f81f7", Roughness=0.3),
        "green": material("robot light", "#3fb950", Emission_Color=colour("#3fb950"), Emission_Strength=1.0),
    }
    made = {}
    for body in MOTION["robot"]:
        frame = bpy.data.objects.new(body["name"], None)          # where the body sits in its parent
        bpy.context.scene.collection.objects.link(frame)
        frame.parent = made.get(body["parent"])
        frame.location, frame.rotation_mode, frame.rotation_quaternion = body["pos"], "QUATERNION", body["quat"]
        turning = bpy.data.objects.new(body["name"] + " joint", None)    # turned or shifted by its joint
        bpy.context.scene.collection.objects.link(turning)
        turning.parent = made[body["name"]] = frame
        made[body["name"]] = turning
        if body["joint"] in MOTION["joints"]:
            i = MOTION["joints"].index(body["joint"])
            animate(turning, "rotation_euler", recorded(lambda s: (0, 0, s["q"][i])))
        elif body["joint"]:
            animate(turning, "location", recorded(lambda s: (0, s["finger"], 0)))
        for part in body["meshes"]:
            if part["file"] in LOGOS:
                continue
            bpy.ops.wm.obj_import(filepath=str(ASSETS / part["file"]), forward_axis="Y", up_axis="Z")
            for o in bpy.context.selected_objects:
                o.parent = turning
                o.data.materials.clear()
                o.data.materials.append(looks[part["material"]])
    return made


def check_arm(made):
    """Blender's fingertips against MuJoCo's, at every instant."""
    worst = 0.0
    for f, frame in enumerate(FRAMES):
        for shift, instant in zip(SHIFTS, frame):
            whole = int(np.floor(f + shift))
            bpy.context.scene.frame_set(whole, subframe=float(f + shift - whole))
            tip = made["hand"].matrix_world @ Vector((0, 0, 0.1034))
            worst = max(worst, (tip - Vector(instant["tip"])).length)
    print(f"largest distance between Blender's and MuJoCo's fingertips: {worst:.2e} m")
    if not worst < 1e-5:
        raise SystemExit("the arm in Blender is not where the plan puts it")


def conveyor(name, side, top, moved, looks):
    """A belt along y. `side` is -1 for the first belt (left) and 1 for the second."""
    x, half, inner, outer = PICK[0], 0.055, INNER * side, REACH * side
    a, b = sorted((inner, outer))
    radius = 0.02
    # the belt: a loop around two rollers; its ribs move, its shape does not
    n = 24
    arc = [(b - radius + radius * np.sin(u), top - radius + radius * np.cos(u)) for u in np.linspace(0, pi, n)]
    arc += [(a + radius - radius * np.sin(u), top - radius - radius * np.cos(u)) for u in np.linspace(0, pi, n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x + s * half, y, z) for s in (-1, 1) for y, z in arc], [],
                     [(i, (i + 1) % (2 * n), 2 * n + (i + 1) % (2 * n), 2 * n + i) for i in range(2 * n)])
    ribs = looks["belt"].copy()
    ribs.name = name + " belt"
    y = next(n for n in ribs.node_tree.nodes if n.type == "SEPXYZ").outputs[1]
    divide = y.links[0].to_node
    shift = node(ribs, "ShaderNodeMath", [y, 0.0], operation="SUBTRACT")
    ribs.node_tree.links.new(shift.outputs[0], divide.inputs[0])
    for f, frame in enumerate(FRAMES):
        shift.inputs[1].default_value = frame[1]["belts"][moved]
        shift.inputs[1].keyframe_insert("default_value", frame=f)
    add(name + " belt", mesh, ribs, smooth=True)
    for s in (-1, 1):                          # side profiles with a groove, and legs
        edge = x + s * (half + 0.009)
        box(name + " side", (edge - 0.008, a + 0.004, top - 0.044), (edge + 0.008, b - 0.004, top + 0.004), looks["metal"], 0.002)
        box(name + " groove", (edge + s * 0.0065, a + 0.02, top - 0.024), (edge + s * 0.0085, b - 0.02, top - 0.016), looks["black"], 0)
        for y in (a + 0.10, b - 0.10):
            box(name + " leg", (edge - 0.008, y - 0.015, 0.006), (edge + 0.008, y + 0.015, top - 0.04), looks["metal"], 0.002)
            if abs(y) < MOUTH:                 # the outer legs stand inside the hood
                box(name + " foot", (edge - 0.02, y - 0.03, 0), (edge + 0.02, y + 0.03, 0.007), looks["black"], 0.002)
    tube(name + " axle", (x - half - 0.020, inner - side * -radius, top - radius), (x + half + 0.020, inner - side * -radius, top - radius), 0.007, looks["metal"])
    # the hood at the outer end, open towards the arm
    near, far = MOUTH * side, (REACH + 0.03) * side
    low, high = sorted((near, far))
    wide, tall, wall = half + 0.024, top + 0.095, 0.006
    for s in (-1, 1):
        c = x + s * wide
        box(name + " hood side", (c - wall / 2, low, 0), (c + wall / 2, high, tall), looks["hood"], 0.002)
    box(name + " hood top", (x - wide - wall / 2, low, tall - wall / 2), (x + wide + wall / 2, high, tall + wall / 2), looks["hood"], 0.002)
    box(name + " hood back", (x - wide, far - wall / 2, 0), (x + wide, far + wall / 2, tall), looks["hood"], 0.002)
    for i in range(5):                         # vents
        z = 0.05 + 0.012 * i
        box(name + " vent", (x + wide + 0.001, low + 0.03, z), (x + wide + 0.0045, high - 0.03, z + 0.005), looks["black"], 0)
    box(name + " trim", (x - wide - 0.005, near - 0.004, tall - 0.012), (x + wide + 0.005, near + 0.004, tall + 0.006), looks["accent"], 0.002)
    # a light barrier where the arm meets the belt
    meet = (PICK if side < 0 else PLACE)[1]
    post = x - half - 0.034
    box(name + " post", (post - 0.005, meet - 0.005, 0), (post + 0.005, meet + 0.005, top + 0.045), looks["metal"], 0.001)
    box(name + " eye", (post - 0.009, meet - 0.011, top + 0.02), (post + 0.013, meet + 0.011, top + 0.055), looks["black"], 0.003)


def parts(mat, bore):
    """Machined blocks: an anodised cube with a bore, all alike."""
    block = box("block", [-PART / 2] * 3, [PART / 2] * 3, mat, 0)
    cutter = tube("cutter", (0, 0, PART / 2 - 0.018), (0, 0, PART), 0.0125, bore)
    cutter.modifiers.clear()
    cut = block.modifiers.new("bore", "BOOLEAN")
    cut.object, cut.operation, cut.solver = cutter, "DIFFERENCE", "EXACT"
    bevel(block, 0.0022, 3)
    cutter.hide_render = True
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(block.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (block, cutter):
        bpy.data.objects.remove(o)
    for i in range(len(FRAMES[0][0]["parts"])):
        o = add(f"part {i}", mesh, None)
        o.rotation_mode = "QUATERNION"
        animate(o, "location", recorded(lambda s: s["parts"][i][:3]))
        animate(o, "rotation_quaternion", recorded(lambda s: s["parts"][i][3:]))


def path(mat, radius=0.0021, sides=10):
    """The fingertips' path as a thin tube, from the pick to the place."""
    times, points = np.array(MOTION["path_t"]), np.array(MOTION["path"])
    begin = MOTION["events"]["begin"]
    chosen = (times >= begin[1]) & (times <= MOTION["events"]["released"])
    line = [points[chosen][0]]
    for p in points[chosen]:
        if np.linalg.norm(p - line[-1]) > 0.003:
            line.append(p)
    line = np.array(line)
    near = np.linalg.norm(line[:, None] - points[None], axis=2) < 0.004
    split = begin[4] - 0.2                     # the way there, and the way back
    passes = [np.array([np.mean(times[row & half]) if (row & half).any() else np.mean(times[row]) for row in near])
              for half in (times < split, times >= split)]
    # over the pick the tool goes down before it comes up: two passes, both before the turn
    down = points[:, 1] < PICK[1] + 0.004
    for i, p in enumerate(line):
        if p[1] < PICK[1] + 0.004:
            visits = times[near[i] & down]
            middle = MOTION["events"]["grasped"]
            for k, group in enumerate((visits[visits < middle], visits[(visits >= middle) & (visits < split)])):
                passes[k][i] = group.mean() if len(group) else visits.mean()
    vertices, faces = [], []
    for i, p in enumerate(line):
        along = line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]
        turn = Vector(along).to_track_quat("Z", "X")
        for k in range(sides):
            vertices.append(Vector(p) + turn @ Vector((radius * np.cos(2 * pi * k / sides), radius * np.sin(2 * pi * k / sides), 0)))
        if i:
            faces += [((i - 1) * sides + k, (i - 1) * sides + (k + 1) % sides, i * sides + (k + 1) % sides, i * sides + k)
                      for k in range(sides)]
    mesh = bpy.data.meshes.new("path")
    mesh.from_pydata(vertices, [], faces)
    for name, when in zip(("pass1", "pass2"), passes):
        mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", np.repeat(when / MOTION["duration"], sides))
    o = add("path", mesh, mat, smooth=True)
    o.visible_shadow = False


def area(name, place, aim, size, power, tint="#ffffff"):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y, lamp.energy, lamp.color = "RECTANGLE", *size, power, colour(tint)[:3]
    o = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(o)
    o.location = place
    o.rotation_euler = (Vector(aim) - Vector(place)).to_track_quat("-Z", "Y").to_euler()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 0, len(FRAMES) - 1, MOTION["fps"]
    scene.render.motion_blur_shutter = MOTION["shutter"]
    looks = dict(
        metal=material("aluminium", "#c4c8cc", Metallic=1.0, Roughness=0.32),
        black=material("black", "#17191c", Roughness=0.5),
        hood=material("hood", "#3a424d" if DARK else "#7d8894", Roughness=0.4),
        accent=material("accent", "#2f81f7", Roughness=0.35),
        belt=belt_material())
    check_arm(robot())
    conveyor("first", -1, PICK[2], 0, looks)
    conveyor("second", 1, PLACE[2], 1, looks)
    parts(material("anodised", "#f0702a", Metallic=0.85, Roughness=0.3), looks["black"])
    path(path_material())
    bevel(box("plate", (-0.17, -0.93, -0.03), (0.56, 0.93, 0), plate(), 0), 0.006, 4)
    ground = box("ground", (-8, -8, -0.032), (8, 8, -0.0301), material("ground", "#ffffff", Roughness=0.9), 0)
    ground.is_shadow_catcher = True

    world = scene.world = bpy.data.worlds.new("world")
    world.use_nodes = True
    sky = world.node_tree.nodes["Background"].inputs
    sky[0].default_value, sky[1].default_value = colour("#8fa3bf" if DARK else "#ffffff"), 0.10 if DARK else 0.28
    if DARK:
        area("key", (1.6, -1.8, 2.4), (0.2, 0, 0.3), (1.4, 1.4), 60, "#fff3e6")
        area("rim left", (-1.6, -1.4, 1.5), (0.1, 0, 0.4), (0.5, 1.6), 55, "#a9c8ff")
        area("rim right", (-1.4, 1.7, 1.6), (0.1, 0, 0.4), (0.5, 1.6), 55, "#a9c8ff")
        area("top", (0.3, 0, 2.6), (0.3, 0, 0), (2.2, 1.0), 30)
    else:
        area("key", (1.7, -1.9, 2.5), (0.2, 0, 0.3), (1.4, 1.4), 62, "#fff6ec")
        area("fill", (2.2, 2.2, 1.6), (0.2, 0, 0.3), (1.6, 1.6), 9, "#eaf1ff")
        area("back", (-1.6, 0.6, 2.2), (0.1, 0, 0.4), (1.8, 0.7), 26)

    lens = bpy.data.cameras.new("camera")
    lens.lens, lens.sensor_width = 90, 36
    camera = bpy.data.objects.new("camera", lens)
    scene.collection.objects.link(camera)
    # Looks from the right front, a little from above, and stands just far enough away to see all of it.
    camera.rotation_euler = Vector((-0.905, 0.345, -0.375)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 1800, 900
    bpy.context.view_layer.update()
    corners = [(x, y, z) for x in (-0.17, 0.56) for y in (-0.93, 0.93) for z in (-0.03, 0.0)]
    corners += [(x, y, 0.80) for x in (-0.1, 0.2) for y in (-0.12, 0.12)]          # the arm's elbow
    fitted = camera.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for p in corners for c in p])[0]
    camera.location = fitted
    lens.lens *= 0.985                         # some air around it
    lens.shift_y = -0.018                      # the arm needs less room above than the plate below
    (BUILD / f"{THEME}.blend").unlink(missing_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD / f"{THEME}.blend"), compress=True)


main()
