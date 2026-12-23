"""Twenty-nine joints, planned by the verified multi-joint binary: a Unitree G1 raises its arms, squats, turns and waves."""
from pathlib import Path

import mujoco
import numpy as np

from planner import Limits, State, VerifiedPlanner
from scene import MENAGERIE, Demo, Tool, environment
from timeline import Move

HERE = Path(__file__).resolve().parent
LEGS = ["hip_pitch", "hip_roll", "hip_yaw", "knee", "ankle_pitch", "ankle_roll"]
ARMS = ["shoulder_pitch", "shoulder_roll", "shoulder_yaw", "elbow", "wrist_roll", "wrist_pitch", "wrist_yaw"]
NAMES = [f"{side}_{part}" for side in ("left", "right") for part in LEGS] + ["waist_yaw", "waist_roll", "waist_pitch"] \
    + [f"{side}_{part}" for side in ("left", "right") for part in ARMS]

# Maximum joint speeds from Unitree's own model file (g1_29dof.urdf in unitree_ros), in rad/s. The demo uses a tenth.
# Unitree publishes no acceleration or jerk limits there; those are this demo's choice.
SPEED = dict(hip_pitch=32, hip_roll=32, hip_yaw=32, knee=20, ankle_pitch=30, ankle_roll=30, waist_yaw=32,
             waist_roll=30, waist_pitch=30, shoulder_pitch=37, shoulder_roll=37, shoulder_yaw=37, elbow=37,
             wrist_roll=37, wrist_pitch=22, wrist_yaw=22)
LIMITS = Limits(velocity=[0.1 * SPEED[n.removeprefix("left_").removeprefix("right_")] for n in NAMES],
                acceleration=[10.0] * len(NAMES), jerk=[80.0] * len(NAMES))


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


STAND = pose(squat=0.2, both_shoulder_pitch=0.2, both_shoulder_roll=0.2, both_elbow=1.0)
POSES = [
    (pose(squat=0.1, both_shoulder_roll=1.45, both_elbow=1.5), 0.15),                         # arms out to the sides
    (pose(squat=1.5, waist_pitch=0.25, both_shoulder_pitch=-1.35, both_shoulder_roll=0.1, both_elbow=1.4), 0.2),
    (pose(squat=0.3, waist_yaw=0.7, left_shoulder_pitch=-1.4, left_shoulder_roll=0.2, left_elbow=1.4,
          right_shoulder_pitch=0.6, right_shoulder_roll=-0.3, right_elbow=0.2, right_wrist_roll=0.5), 0.1),
    (pose(squat=0.3, waist_yaw=-0.7, right_shoulder_pitch=-1.4, right_shoulder_roll=-0.2, right_elbow=1.4,
          left_shoulder_pitch=0.6, left_shoulder_roll=0.3, left_elbow=0.2, left_wrist_roll=-0.5), 0.1),
]
WAVE = dict(squat=0.2, left_shoulder_pitch=0.2, left_shoulder_roll=0.2, left_elbow=1.0,
            right_shoulder_roll=-1.6, right_shoulder_yaw=-1.5)          # right forearm upright
for angle in (0.4, -0.4, 0.4, -0.4):
    POSES.append((pose(**WAVE, right_elbow=angle), 0.0))
POSES.append((STAND, 0.4))


def model(theme="light"):
    return environment(mujoco.MjSpec.from_file(str(MENAGERIE / "unitree_g1" / "g1.xml")), theme).compile()


def build(theme="light"):
    m = model(theme)
    foot = m.body("left_ankle_roll_link").id
    data = mujoco.MjData(m)
    mujoco.mj_kinematics(m, data)
    lowest = min(data.geom_xpos[g][2] - m.geom_size[g][0] for g in range(m.ngeom)
                 if m.geom_bodyid[g] == foot and m.geom_type[g] == mujoco.mjtGeom.mjGEOM_SPHERE)
    stance = data.xpos[foot].copy()
    stance[2] -= lowest                      # sole on the floor
    upright = data.xmat[foot].reshape(3, 3).copy()

    def playback(model_, d, timeline, t):
        """Nothing here balances: the pelvis is placed so that the left foot never moves."""
        d.qpos[:7] = [0, 0, 0, 1, 0, 0, 0]
        mujoco.mj_kinematics(model_, d)
        rotation = upright @ d.xmat[foot].reshape(3, 3).T
        quaternion = np.empty(4)
        mujoco.mju_mat2Quat(quaternion, rotation.ravel())
        d.qpos[:3] = stance - rotation @ d.xpos[foot]
        d.qpos[3:7] = quaternion

    return Demo(
        name="humanoid", title="Unitree G1 humanoid, 29 joints",
        subtitle="Every body joint is planned; the left foot is held in place, nothing balances",
        planner=VerifiedPlanner(HERE / "answers.json", straight=True), model=m, joints=[f"{n}_joint" for n in NAMES],
        labels=[n.replace("_", " ") for n in NAMES], limits=LIMITS, start=State(STAND),
        moves=[Move(State(p), hold=h) for p, h in POSES],
        tools=[Tool("left_wrist_yaw_link", (0.1, 0, 0), "left hand"),
               Tool("right_wrist_yaw_link", (0.1, 0, 0), "right hand")],
        camera=dict(lookat=(0, 0, 0.72), distance=2.2, azimuth=160, elevation=-10), view=(16, -35), playback=playback)
