"""What all loops need in Blender: materials, shapes, the robot, the belts, the path, the light and the camera.

A scene.py is started with the folder of its motion.json and the theme. Every shape but the robot's and every material
is made here or there; there are no image textures.
"""
import json
import sys
from functools import reduce
from math import pi
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from blender import furniture

ROOT = Path(__file__).resolve().parents[2]
FOLDER, THEME = sys.argv[sys.argv.index("--") + 1:][:2]
BUILD = ROOT / FOLDER
DARK = THEME == "dark"
MOTION = json.loads((BUILD / "motion.json").read_text())
FRAMES = MOTION["frames"]
SHIFTS = np.array([-MOTION["shutter"] / 2, 0, MOTION["shutter"] / 2])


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


def belt_material(belt, moved, scale):
    """Rubber with fine ribs across the belt, so that one can see it move. `scale`: of the furniture."""
    m = material(belt.name + " belt", "#15181c", Roughness=0.6)
    _, y, _ = coordinates(m)
    shift = node(m, "ShaderNodeMath", [y, 0.0], operation="SUBTRACT")
    for f, frame in enumerate(FRAMES):
        shift.inputs[1].default_value = belt.away * frame[1]["belts"][moved] / scale
        shift.inputs[1].keyframe_insert("default_value", frame=f)
    rib = math(m, "FRACT", math(m, "DIVIDE", shift.outputs[0], belt.ribs))
    link(m, mix(m, math(m, "LESS_THAN", rib, 0.18), "#1b1f24", "#3a4048"), "Base Color")
    return m


def path_material(passes):
    """The path of the tool: a faint line, bright where the tool has just been.

    `pass1`, `pass2` and so on hold when the tool passes a point, as shares of the cycle; `clock` is the time now.
    """
    m = material("path", "#000000", Roughness=1.0, Specular_IOR_Level=0.0)
    clock = node(m, "ShaderNodeValue")
    clock.name = "clock"
    ages = [math(m, "FRACT", math(m, "ADD", math(m, "SUBTRACT", clock.outputs[0],
            node(m, "ShaderNodeAttribute", attribute_name=name).outputs["Fac"]), 1.0)) for name in passes]
    age = math(m, "MULTIPLY", reduce(lambda a, b: math(m, "MINIMUM", a, b), ages), MOTION["duration"])
    glow = math(m, "EXPONENT", math(m, "DIVIDE", age, -0.45))
    link(m, mix(m, glow, "#1d4f9c", "#6cb0ff") if DARK else mix(m, glow, "#8db7f7", "#0f5bdc"), "Emission Color")
    link(m, math(m, "ADD", math(m, "MULTIPLY", glow, 2.5 if DARK else 0.0), 1.0), "Emission Strength")
    for f in range(len(FRAMES) + 1):
        clock.outputs[0].default_value = f / len(FRAMES)
        clock.outputs[0].keyframe_insert("default_value", frame=f)
    return m


def trail_material(lasts):
    """The trail of a moving point: it glows where the point has just been and is gone after `lasts` seconds."""
    bpy.context.scene["see_through"] = 64      # render.py: one looks through many trails that are gone
    m = material("trail", "#000000", Roughness=1.0, Specular_IOR_Level=0.0)
    clock = node(m, "ShaderNodeValue")
    since = math(m, "SUBTRACT", clock.outputs[0], node(m, "ShaderNodeAttribute", attribute_name="pass").outputs["Fac"])
    age = math(m, "MULTIPLY", math(m, "FRACT", math(m, "ADD", since, 1.0)), MOTION["duration"])
    left = math(m, "MAXIMUM", math(m, "SUBTRACT", 1.0, math(m, "DIVIDE", age, lasts)), 0.0)
    shader = m.node_tree.nodes["Principled BSDF"].inputs
    shader["Emission Color"].default_value = colour("#6cb0ff" if DARK else "#0f5bdc")
    shader["Emission Strength"].default_value = 2.5 if DARK else 1.0
    begins = math(m, "MINIMUM", math(m, "DIVIDE", age, 0.08), 1.0)      # not yet on the moving thing itself
    link(m, math(m, "MULTIPLY", math(m, "POWER", left, 1.5), begins), "Alpha")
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


def tube(name, a, b, radius, mat, sides=48, parent=None):
    """A closed cylinder from a to b."""
    a, b = Vector(a), Vector(b)
    turn = (b - a).to_track_quat("Z", "Y")
    ring = [Vector((radius * np.cos(2 * pi * i / sides), radius * np.sin(2 * pi * i / sides), 0)) for i in range(sides)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([p + turn @ r for p in (a, b) for r in ring], [],
                     [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
                     + [tuple(range(sides))[::-1], tuple(range(sides, 2 * sides))])
    return bevel(add(name, mesh, mat, parent), min(radius / 5, 0.0015), 2)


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


# What stands in the scene

def empty(name, parent=None, place=(0, 0, 0), quat=(1, 0, 0, 0), scale=1.0):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location, o.rotation_mode, o.rotation_quaternion = parent, place, "QUATERNION", quat
    o.scale = [scale] * 3
    return o


def robot(assets, looks, value, left_out=(), sharp=None):
    """The robot as a tree of bodies, each joint keyed to its planned angle or shift, `value(instant, joint)`.

    `looks` maps the model's materials, or a mesh file, to the ones used here. `sharp`: the angle above which an edge
    stays an edge, for meshes that come without normals.
    """
    made = {}
    for body in MOTION["robot"]:
        frame = empty(body["name"], made.get(body["parent"]), body["pos"], body["quat"])      # its place in its parent
        turning = made[body["name"]] = empty(body["name"] + " joint", frame)     # turned or shifted by its joint
        if body["joint"]:
            axis, name = body["joint"]["axis"], body["joint"]["name"]
            turning.rotation_mode = "XYZ"
            animate(turning, "location" if body["joint"]["slides"] else "rotation_euler",
                    recorded(lambda s: [a * value(s, name) for a in axis]))
        for part in body["meshes"]:
            if part["file"] in left_out:
                continue
            path = str(assets / part["file"])
            if path.lower().endswith(".stl"):
                bpy.ops.wm.stl_import(filepath=path, forward_axis="Y", up_axis="Z")
            else:
                bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
            for o in bpy.context.selected_objects:
                o.parent, o.location = turning, part["pos"]
                o.rotation_mode, o.rotation_quaternion, o.scale = "QUATERNION", part["quat"], part["scale"]
                if sharp:
                    o.data.shade_smooth()
                    o.data.set_sharp_from_angle(angle=sharp)
                o.data.materials.clear()
                o.data.materials.append(looks.get(part["file"]) or looks[part["material"]])
    return made


def check_robot(points):
    """Blender's robot against MuJoCo's, at every instant. `points`: (object, point on it, where MuJoCo has it)."""
    worst = 0.0
    for f, frame in enumerate(FRAMES):
        for shift, instant in zip(SHIFTS, frame):
            whole = int(np.floor(f + shift))
            bpy.context.scene.frame_set(whole, subframe=float(f + shift - whole))
            for o, point, where in points:
                worst = max(worst, (o.matrix_world @ Vector(point) - Vector(where(instant))).length)
    print(f"largest distance between Blender's and MuJoCo's robot: {worst:.2e} m")
    if not worst < 1e-5:
        raise SystemExit("the robot in Blender is not where the plan puts it")


def furniture_looks():
    return dict(
        metal=material("aluminium", "#c4c8cc", Metallic=1.0, Roughness=0.32),
        black=material("black", "#17191c", Roughness=0.5),
        hood=material("hood", "#3a424d" if DARK else "#7d8894", Roughness=0.4),
        accent=material("accent", "#2f81f7", Roughness=0.35))


def conveyor(belt, moved, looks, parent=None):
    """A furniture.Belt. `moved`: which of the planned belts it follows."""
    a, b = sorted((belt.inner * belt.side, belt.reach * belt.side))
    x, half, top, radius = belt.x, belt.half, belt.top, 0.02
    # the belt: a loop around two rollers; its ribs move, its shape does not
    n = 24
    arc = [(b - radius + radius * np.sin(u), top - radius + radius * np.cos(u)) for u in np.linspace(0, pi, n)]
    arc += [(a + radius - radius * np.sin(u), top - radius - radius * np.cos(u)) for u in np.linspace(0, pi, n)]
    mesh = bpy.data.meshes.new(belt.name)
    mesh.from_pydata([(x + s * half, y, z) for s in (-1, 1) for y, z in arc], [],
                     [(i, (i + 1) % (2 * n), 2 * n + (i + 1) % (2 * n), 2 * n + i) for i in range(2 * n)])
    add(belt.name + " belt", mesh, belt_material(belt, moved, parent.scale[0] if parent else 1.0), parent, smooth=True)
    for name, low, high, look, edge in furniture.boxes(belt):
        box(f"{belt.name} {name}", low, high, looks[look], edge, parent)
    roller = belt.side * (belt.inner + radius)
    tube(belt.name + " axle", (x - half - 0.020, roller, top - radius), (x + half + 0.020, roller, top - radius), 0.007,
         looks["metal"], parent=parent)


def block(size, mat, bore):
    """The mesh of a machined part: a cube with a bore."""
    made = box("block", [-size / 2] * 3, [size / 2] * 3, mat, 0)
    cutter = tube("cutter", (0, 0, size / 2 - 0.018), (0, 0, size), 0.0125, bore)
    cutter.modifiers.clear()
    cut = made.modifiers.new("bore", "BOOLEAN")
    cut.object, cut.operation, cut.solver = cutter, "DIFFERENCE", "EXACT"
    bevel(made, 0.0022, 3)
    cutter.hide_render = True
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(made.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (made, cutter):
        bpy.data.objects.remove(o)
    return mesh


def carried(mesh):
    """One object for each of the plan's parts, all alike."""
    for i in range(len(FRAMES[0][0]["parts"])):
        o = add(f"part {i}", mesh, None)
        o.rotation_mode = "QUATERNION"
        animate(o, "location", recorded(lambda s: s["parts"][i][:3]))
        animate(o, "rotation_quaternion", recorded(lambda s: s["parts"][i][3:]))


def line_mesh(line, radius, sides):
    """A thin tube along `line`."""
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
    return mesh


def path(line, passes, radius=0.0021, sides=10):
    """The tool's path as a thin tube along `line`, with the times at which the tool passes each of its points."""
    mesh = line_mesh(line, radius, sides)
    names = [f"pass{i + 1}" for i in range(len(passes))]
    for name, when in zip(names, passes):
        mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", np.repeat(when / MOTION["duration"], sides))
    o = add("path", mesh, path_material(names), smooth=True)
    o.visible_shadow = False


def trail(line, when, radius, look, sides=8):
    """What a moving point leaves behind: a thin tube along `line`, which it passes at the times `when`."""
    mesh = line_mesh(line, radius, sides)
    mesh.attributes.new("pass", "FLOAT", "POINT").data.foreach_set("value", np.repeat(when / MOTION["duration"], sides))
    add("trail", mesh, look, smooth=True).visible_shadow = False


def spaced(points, distance):
    """Which of the points to keep so that neighbours are at least `distance` apart."""
    kept = [0]
    for i, p in enumerate(points):
        if np.linalg.norm(p - points[kept[-1]]) > distance:
            kept.append(i)
    return kept


# The studio

def area(name, place, aim, size, power, tint="#ffffff"):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y, lamp.energy, lamp.color = "RECTANGLE", *size, power, colour(tint)[:3]
    o = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(o)
    o.location = place
    o.rotation_euler = (Vector(aim) - Vector(place)).to_track_quat("-Z", "Y").to_euler()


def begin():
    """An empty scene with the loop's frames."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 0, len(FRAMES) - 1, MOTION["fps"]
    scene.render.motion_blur_shutter = MOTION["shutter"]


def stage(low, high, scale=1.0, parent=None):
    """The base plate between two corners (x, y), the ground that only takes shadows, and the light."""
    bevel(box("plate", (*low, -0.03), (*high, 0), plate(), 0, parent), 0.006, 4)
    ground = box("ground", (-8, -8, -0.032 * scale), (8, 8, -0.0301 * scale), material("ground", "#ffffff", Roughness=0.9), 0)
    ground.is_shadow_catcher = True

    world = bpy.context.scene.world = bpy.data.worlds.new("world")
    world.use_nodes = True
    sky = world.node_tree.nodes["Background"].inputs
    sky[0].default_value, sky[1].default_value = colour("#8fa3bf" if DARK else "#ffffff"), 0.10 if DARK else 0.28

    def lamp(name, place, aim, size, power, tint="#ffffff"):
        area(name, *([scale * x for x in v] for v in (place, aim, size)), power * scale ** 2, tint)
    if DARK:
        lamp("key", (1.6, -1.8, 2.4), (0.2, 0, 0.3), (1.4, 1.4), 60, "#fff3e6")
        lamp("rim left", (-1.6, -1.4, 1.5), (0.1, 0, 0.4), (0.5, 1.6), 55, "#a9c8ff")
        lamp("rim right", (-1.4, 1.7, 1.6), (0.1, 0, 0.4), (0.5, 1.6), 55, "#a9c8ff")
        lamp("top", (0.3, 0, 2.6), (0.3, 0, 0), (2.2, 1.0), 30)
    else:
        lamp("key", (1.7, -1.9, 2.5), (0.2, 0, 0.3), (1.4, 1.4), 62, "#fff6ec")
        lamp("fill", (2.2, 2.2, 1.6), (0.2, 0, 0.3), (1.6, 1.6), 9, "#eaf1ff")
        lamp("back", (-1.6, 0.6, 2.2), (0.1, 0, 0.4), (1.8, 0.7), 26)


def finish(corners, air=0.985, shift=-0.018):
    """Adds the camera and saves the scene. The camera looks from the right front, a little from above, and stands just
    far enough away to see all the `corners`, with some `air` around them. `shift` moves the picture up or down."""
    scene = bpy.context.scene
    lens = bpy.data.cameras.new("camera")
    lens.lens, lens.sensor_width = 90, 36
    camera = bpy.data.objects.new("camera", lens)
    scene.collection.objects.link(camera)
    camera.rotation_euler = Vector((-0.905, 0.345, -0.375)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 1800, 900
    bpy.context.view_layer.update()
    camera.location = camera.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for p in corners for c in p])[0]
    lens.lens *= air
    lens.shift_y = shift
    (BUILD / f"{THEME}.blend").unlink(missing_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD / f"{THEME}.blend"), compress=True)
