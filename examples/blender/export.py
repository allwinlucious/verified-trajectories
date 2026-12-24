"""Step 1, in Docker: plan and check the cycle, and write what Blender needs into build/blender/motion.json.

    python examples/blender/export.py              from the recorded answers of the verified binaries
    python examples/blender/export.py --requests   the lines to ask them, into build/blender/solver/
    python examples/blender/export.py --record     their answers, into examples/blender/answers.json

run.sh calls it. The joint angles are samples of the planned motion: three for each frame, at the instants where
Blender's shutter opens, is half way and closes. Nothing in between is left to Blender.
"""
import cell
import mujoco
import numpy as np
from cell import HERE, JOINTS, MODEL, PART, PICK, PITCH, PLACE, TOOL

from blender import loop

BEFORE, BEHIND = 3, 3                          # parts waiting on the first belt, and leaving on the second
LAST = 0.82                                    # y where a part stops inside the second hood, out of sight [m]


def requests():
    return cell.requests(cell.VerifiedPlanner(HERE / "answers.json"), mujoco.MjModel.from_xml_path(str(MODEL)))


def sample(cycle, t):
    """Everything that moves, at one instant."""
    data = cycle.data
    q, finger = cycle.joints(t), cycle.finger(t)
    for name, value in zip([*JOINTS, "finger_joint1", "finger_joint2"], [*q, finger, finger]):
        data.qpos[cycle.model.joint(name).qposadr[0]] = value
    mujoco.mj_kinematics(cycle.model, data)
    hand = data.body(TOOL.body)
    turn = hand.xmat.reshape(3, 3)
    tip = hand.xpos + turn @ np.array(TOOL.offset)
    moved_in, moved_out = cycle.advance("in", t), cycle.advance("out", t)
    parts = [[PICK[0], PICK[1] - k * PITCH + moved_in, PICK[2] + PART / 2, 1, 0, 0, 0] for k in range(1, BEFORE + 1)]
    parts += [[PLACE[0], min(PLACE[1] + k * PITCH + moved_out, LAST), PLACE[2] + PART / 2, 1, 0, 0, 0]
              for k in range(1, BEHIND + 1)]
    if t < cycle.grasped:                      # the part that this cycle moves
        mine = [PICK[0], PICK[1], PICK[2] + PART / 2, 1, 0, 0, 0]
    elif t < cycle.released:
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, (turn @ np.diag([1.0, -1.0, -1.0])).ravel())
        mine = [*tip, *quat]
    else:
        mine = [PLACE[0], PLACE[1] + moved_out, PLACE[2] + PART / 2, 1, 0, 0, 0]
    return dict(q=list(map(float, q)), finger=finger, belts=[moved_in, moved_out], tip=list(map(float, tip)),
                parts=[list(map(float, p)) for p in [mine, *parts]])


def special(cycle, fine):
    """What only this loop's scene.py needs, and the lines of the strip."""
    return dict(joints=JOINTS, part=PART, pitch=PITCH, pick=PICK, place=PLACE, robot=loop.robot(MODEL),
                strip=loop.shares(cycle.arm, cell.ARM, fine),
                events=dict(begin=cycle.arm.begin, grasped=cycle.grasped, released=cycle.released))


if __name__ == "__main__":
    loop.main(HERE, HERE.parents[1] / "build" / "blender", requests, lambda: (cell.Cycle(), special), sample)
