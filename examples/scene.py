"""What a demo is, plus the floor, light and helpers all of them share."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import mujoco
import numpy as np

from planner import Limits, Planner, State
from timeline import Move

ROOT = Path(__file__).resolve().parents[1]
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


def environment(spec: mujoco.MjSpec):
    """Floor, light and image size. Only looks."""
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1600, 1200
    spec.visual.quality.shadowsize = 8192
    spec.visual.headlight.ambient = [0.42] * 3
    spec.visual.headlight.diffuse = [0.35] * 3
    spec.visual.headlight.specular = [0.1] * 3
    spec.visual.map.znear = 0.01
    spec.visual.rgba.haze = [0.86, 0.89, 0.92, 1]
    spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
                     rgb1=[0.93, 0.95, 0.97], rgb2=[0.80, 0.85, 0.90], width=256, height=1536)
    spec.add_texture(name="floor", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_FLAT,
                     mark=mujoco.mjtMark.mjMARK_EDGE, rgb1=[0.86, 0.89, 0.92], rgb2=[0.86, 0.89, 0.92],
                     markrgb=[0.76, 0.80, 0.84], width=512, height=512)
    floor = spec.add_material(name="floor", texrepeat=[4, 4], texuniform=True)
    floor.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "floor"
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 0.05], material="floor")
    spec.worldbody.add_light(pos=[1.2, -2.0, 3.5], dir=[-0.3, 0.5, -0.9], castshadow=True, diffuse=[0.55] * 3,
                             type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    return spec


def load(path: Path) -> mujoco.MjModel:
    return environment(mujoco.MjSpec.from_file(str(path))).compile()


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
