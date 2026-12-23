"""What a demo is, plus the floor, light and helpers all of them share."""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import mujoco
import numpy as np

from shared.planner import Limits, Planner, State
from shared.theme import THEMES
from shared.timeline import Move, Timeline

ROOT = Path(__file__).resolve().parents[2]
MENAGERIE = ROOT / "build" / "menagerie"


@dataclass
class Tool:
    """A point whose path is drawn: `offset` in the frame of `body`."""
    body: str
    offset: tuple[float, float, float]
    label: str


@dataclass
class Demo:
    name: str
    title: str
    subtitle: str
    planner: Planner
    model: mujoco.MjModel
    joints: list[str]
    labels: list[str]
    limits: Limits
    start: State
    moves: list[Move]
    tools: list[Tool]
    camera: dict
    view: tuple[float, float] = (22, -60)       # elevation and azimuth of the 3D plot
    playback: Callable = field(default=lambda model, data, timeline, t: None)


def prepare(name, theme="light"):
    """The demo NAME, from NAME/demo.py, with all its moves planned."""
    demo = importlib.import_module(f"{name}.demo").build(theme)
    return demo, Timeline(demo.planner, demo.start, demo.moves, demo.limits)


def environment(spec: mujoco.MjSpec, theme: str = "light"):
    """Floor, light and image size, in the given theme. Only looks."""
    scene = THEMES[theme]["scene"]
    ambient, diffuse, specular = scene["headlight"]
    floor_colour = scene["floor"]
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1600, 1200
    spec.visual.quality.shadowsize = 8192
    spec.visual.headlight.ambient = [ambient] * 3
    spec.visual.headlight.diffuse = [diffuse] * 3
    spec.visual.headlight.specular = [specular] * 3
    spec.visual.map.znear = 0.01
    spec.visual.rgba.haze = scene["haze"]
    spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
                     rgb1=scene["sky"][0], rgb2=scene["sky"][1], width=256, height=1536)
    spec.add_texture(name="floor", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_FLAT,
                     mark=mujoco.mjtMark.mjMARK_EDGE, rgb1=floor_colour, rgb2=floor_colour,
                     markrgb=scene["floor_mark"], width=512, height=512)
    floor = spec.add_material(name="floor", texrepeat=[4, 4], texuniform=True)
    floor.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "floor"
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 0.05], material="floor")
    spec.worldbody.add_light(pos=[1.2, -2.0, 3.5], dir=[-0.3, 0.5, -0.9], castshadow=True, diffuse=[scene["light"]] * 3,
                             type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    return spec


def load(path: Path, theme: str = "light") -> mujoco.MjModel:
    return environment(mujoco.MjSpec.from_file(str(path)), theme).compile()


def set_joints(model, data, joints, q):
    for name, value in zip(joints, q):
        data.qpos[model.joint(name).qposadr[0]] = value


def ranges(model, joints):
    return [tuple(model.joint(name).range) for name in joints]


def tool_position(data, tool: Tool):
    body = data.body(tool.body)
    return body.xpos + body.xmat.reshape(3, 3) @ np.array(tool.offset)


def place_free_body(model, data, name, position, quaternion=(1, 0, 0, 0)):
    address = model.joint(model.body(name).jntadr[0]).qposadr[0]
    data.qpos[address:address + 7] = [*position, *quaternion]
