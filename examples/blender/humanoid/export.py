"""Step 1, in Docker: plan and check the humanoid's cycle, and write build/blender-humanoid/motion.json for Blender.

The same as ../export.py for the arm, with the same options. run.sh and solve.sh call it.
"""
import cell
import numpy as np
from cell import CRATE, HANDS, HERE, JOINTS, MODEL, SCALE, TURN

from blender import loop


def sample(cycle, t):
    """Everything that moves, at one instant."""
    data = cycle.robot.put(cycle.joints(t))
    crates = [[*map(float, middle), float(np.cos(turn / 2)), 0.0, 0.0, float(np.sin(turn / 2))]
              for middle, turn in cycle.crates(t, data)]
    return dict(q=data.qpos[7:].tolist(), pelvis=data.qpos[:7].tolist(), belts=[cycle.advance(k, t) for k in (0, 1)],
                hands=[data.body(hand.body).xpos.tolist() for hand in HANDS], tip=cycle.between(data)[0].tolist(),
                parts=crates)


def special(cycle, fine):
    """What only this loop's scene.py needs, and the lines of the strip."""
    model = cycle.robot.model
    return dict(joints=[model.joint(i).name for i in range(1, model.njnt)], crate=CRATE, axis=cycle.robot.axis, turn=TURN,
                scale=SCALE, belts=[vars(belt) for belt in cell.BELTS], robot=loop.robot(MODEL),
                strip=loop.shares(cycle.body, cell.BODY, fine), strip_joints=JOINTS)


if __name__ == "__main__":
    loop.main(HERE, HERE.parents[2] / "build" / "blender-humanoid", cell.requests, lambda: (cell.Cycle(), special), sample)
