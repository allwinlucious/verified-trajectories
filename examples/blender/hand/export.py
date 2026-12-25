"""Step 1, in Docker: plan and check the hand's cycle, and write build/blender-hand/motion.json for Blender.

The same as ../export.py for the arm, with the same options. run.sh and solve.sh call it.
"""
import cell
import mujoco
import numpy as np
from cell import DRIVES, HERE, MODEL

from blender import loop

m = mujoco.MjModel.from_xml_path(str(MODEL))
d = mujoco.MjData(m)
TIPS = [f"rh_{finger}distal" for finger in ("th", "ff", "mf", "rf", "lf")]
TIP = np.array([0, 0, 0.022])                  # a point inside each fingertip, in its body's frame [m]


def sample(cycle, t):
    """Everything that moves, at one instant."""
    at = cycle.joints(t)
    for name, angle in at.items():
        d.joint(name).qpos = angle
    mujoco.mj_kinematics(m, d)
    # as the hand stands in the scene: upright, its forearm turned out of the model's lying pose
    base = d.body("rh_forearm")
    turn = base.xmat.reshape(3, 3).T
    tips = [(turn @ (d.body(b).xpos + d.body(b).xmat.reshape(3, 3) @ TIP - base.xpos)).tolist() for b in TIPS]
    return dict(q=at, tips=tips, tip=tips)


def special(cycle, fine):
    """What only this loop's scene.py needs, and the lines of the strip."""
    return dict(robot=loop.robot(MODEL), tips=TIPS, tip=TIP.tolist(), strip=loop.shares(cycle.hand, cell.LIMITS, fine),
                strip_joints=DRIVES, begin=cycle.hand.begin)


if __name__ == "__main__":
    loop.main(HERE, HERE.parents[2] / "build" / "blender-hand", cell.requests, lambda: (cell.Cycle(), special), sample)
