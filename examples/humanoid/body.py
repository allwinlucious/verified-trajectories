"""The humanoid demo's robot: joint names, poses by name, the model, and how the standing robot is drawn."""
import mujoco
import numpy as np

from shared.scene import MENAGERIE, environment

LEGS = ["hip_pitch", "hip_roll", "hip_yaw", "knee", "ankle_pitch", "ankle_roll"]
ARMS = ["shoulder_pitch", "shoulder_roll", "shoulder_yaw", "elbow", "wrist_roll", "wrist_pitch", "wrist_yaw"]
NAMES = [f"{side}_{part}" for side in ("left", "right") for part in LEGS] + ["waist_yaw", "waist_roll", "waist_pitch"] \
    + [f"{side}_{part}" for side in ("left", "right") for part in ARMS]


def pose(squat=0.0, **joints):
    """Joint angles by name; `both_X` sets the left and right joint, mirrored where the axes are mirrored."""
    angles = dict.fromkeys(NAMES, 0.0)
    for side in ("left", "right"):          # thigh, shin and foot angles cancel, so the feet stay flat
        angles[f"{side}_hip_pitch"] = -squat / 2
        angles[f"{side}_knee"] = squat
        angles[f"{side}_ankle_pitch"] = -squat / 2
    for name, value in joints.items():
        if name.startswith("both_"):
            part = name.removeprefix("both_")
            angles[f"left_{part}"] = value
            angles[f"right_{part}"] = -value if part.endswith(("roll", "yaw")) else value
        else:
            angles[name] = value
    return tuple(angles[n] for n in NAMES)


def model(theme="light"):
    return environment(mujoco.MjSpec.from_file(str(MENAGERIE / "unitree_g1" / "g1.xml")), theme).compile()


def left_foot_stays(m):
    """A playback in which the pelvis is placed so that the left foot never moves. Nothing here balances."""
    foot = m.body("left_ankle_roll_link").id
    data = mujoco.MjData(m)
    mujoco.mj_kinematics(m, data)
    lowest = min(data.geom_xpos[g][2] - m.geom_size[g][0] for g in range(m.ngeom)
                 if m.geom_bodyid[g] == foot and m.geom_type[g] == mujoco.mjtGeom.mjGEOM_SPHERE)
    stance = data.xpos[foot].copy()
    stance[2] -= lowest                      # sole on the floor
    upright = data.xmat[foot].reshape(3, 3).copy()

    def draw(model_, d, timeline, t):
        d.qpos[:7] = [0, 0, 0, 1, 0, 0, 0]
        mujoco.mj_kinematics(model_, d)
        rotation = upright @ d.xmat[foot].reshape(3, 3).T
        quaternion = np.empty(4)
        mujoco.mju_mat2Quat(quaternion, rotation.ravel())
        d.qpos[:3] = stance - rotation @ d.xpos[foot]
        d.qpos[3:7] = quaternion

    return draw
