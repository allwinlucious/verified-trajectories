"""Step 1, in Docker: plan and check the delta robot's cycle, and write build/blender-delta/motion.json for Blender.

The same as ../export.py for the arm, with the same options. run.sh and solve.sh call it. The model comes as a tree, but
the robot has three closed chains, so every mesh is placed here from the motor angles.
"""
from dataclasses import asdict

import cell
import numpy as np
import pinocchio as pin
from cell import FIRST, HERE, PART, PICK, SCALE, SHOULDERS, SPEED

from blender import loop
from delta.render import HALF_WIDTH, MESH_ARM, MIDDLE, REST, between, meshes, rotation
from delta.render import SHIFT as LIFT
from delta.render import SHOULDERS as AT
from delta.robot import ARM, BASE, DOWN, OUT, PLATFORM, Model, forward

UP = np.array([0, 0, SHOULDERS])
SHIFT = LIFT - AT + UP                         # from the model's frame to the scene's [m]
TOP, BOTTOM = (p - AT + UP for p in MIDDLE)    # the joints of the middle axis, with the motors at REST
HELD = forward(np.full(3, REST)) + UP          # the platform's middle there
MESHES = {name: (file, pin.SE3(turn, at + SHIFT)) for name, file, at, turn in meshes()}
STILL = ["base_link", "Link_Axis4_1", "Link_Axis4_2"]
RODS = [(f"Link_Axis{k}_{j}", f"Link_Axis{k}", i, side) for i, k in enumerate(MESH_ARM) for j, side in ((1, 1), (2, -1))]
BESIDE = 0.009                                 # the model's arms and the tops of its rods are off the middle by this [m]
MODEL = Model()
ELBOWS = [MODEL.model.getJointId(f"down{i}") for i in range(3)]
ENDS = [MODEL.model.getFrameId(f"rod end {i}") for i in range(3)]


def across(i):
    """Along the axis of motor i."""
    return np.cross(DOWN, OUT[i])


def elbow(i, q, side):
    """The end of an upper arm where one of its two rods hangs."""
    return BASE * OUT[i] + ARM * (np.cos(q) * OUT[i] + np.sin(q) * DOWN) + side * HALF_WIDTH * across(i) + UP


def end(i, platform, side):
    """The point of the platform that holds the other end of this rod."""
    return platform + PLATFORM * OUT[i] + side * HALF_WIDTH * across(i)


def moved(turn, about, to):
    return pin.SE3(turn, to - turn @ about)


def poses(q):
    """Where every moving mesh is, from where it is with the motors at REST."""
    platform = forward(q) + UP
    out = {}
    for i, k in enumerate(MESH_ARM):
        shoulder = BASE * OUT[i] + UP
        out[f"Link_Axis{k}"] = moved(rotation(-across(i), q[i] - REST), shoulder - BESIDE * across(i), shoulder)
    for name, _, i, side in RODS:
        a, b = elbow(i, REST, side) - BESIDE * across(i), end(i, HELD, side)
        now = elbow(i, q[i], side)
        out[name] = moved(between(b - a, end(i, platform, side) - now), a, now)
    low = BOTTOM + platform - HELD
    along = between(BOTTOM - TOP, low - TOP)
    out["Link_Axis4_3"] = moved(along, TOP, TOP)                 # the outer tube hangs on the base,
    out["Link_Axis4_4"] = moved(along, BOTTOM, low)              # the inner one on the platform
    for name in ("Link_Axis4_5", "Link_Axis4_6", "Link_Axis4_7"):
        out[name] = moved(np.eye(3), BOTTOM, low)
    return out


def placed(name, move=None):
    """A mesh's position and quaternion (w first) in the scene."""
    at = (move or pin.SE3.Identity()) * MESHES[name][1]
    x, y, z, w = pin.Quaternion(at.rotation).normalized().coeffs()
    return [*map(float, at.translation), float(w), float(x), float(y), float(z)]


def chains(q):
    """The upper and lower ends of the three pairs of rods, from Pinocchio's closed chains."""
    model, data = MODEL.model, MODEL.data
    pin.framesForwardKinematics(model, data, MODEL.pose(q))
    return [[(p.translation + UP).tolist() for p in (data.oMi[e], data.oMf[f])] for e, f in zip(ELBOWS, ENDS)]


def sample(cycle, t):
    """Everything that moves, at one instant."""
    q, _ = cycle.motors(t)
    platform = cycle.platform(t)
    return dict(q=q.tolist(), meshes={name: placed(name, move) for name, move in poses(q).items()}, chains=chains(q),
                belts=list(cycle.advance(t)), platform=platform.tolist(), tip=(platform - [0, 0, cell.TOOL]).tolist(),
                parts=[[*map(float, p), 1, 0, 0, 0] for p in cycle.parts(t)])


def special(cycle, fine):
    """What only this loop's scene.py needs, and the lines of the strip."""
    def local(name, point):
        return MESHES[name][1].actInv(point).tolist()

    def top(i, side):
        return elbow(i, REST, side) - BESIDE * across(i)
    rods = [dict(rod=name, arm=arm, top=local(name, top(i, side)),
                 on_arm=local(arm, top(i, side)), end=local(name, end(i, HELD, side)),
                 on_platform=local("Link_Axis4_7", end(i, HELD, side))) for name, arm, i, side in RODS]
    return dict(files={name: file.rsplit("/", 1)[1] for name, (file, _) in MESHES.items()},
                still={name: placed(name) for name in STILL}, rods=rods, scale=SCALE, part=PART,
                belts=[asdict(b) for b in cell.BELTS], pick=[PICK[0], PICK[1], FIRST], height=SHOULDERS, tool=cell.TOOL,
                strip=np.round([np.abs(cycle.motors(t)[1]) / SPEED for t in fine], 6).T.tolist(),
                begin=cycle.way.begin, grasped=cycle.grasped, released=cycle.released)


if __name__ == "__main__":
    loop.main(HERE, HERE.parents[2] / "build" / "blender-delta", cell.requests, lambda: (cell.Cycle(), special), sample)
