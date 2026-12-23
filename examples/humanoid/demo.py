"""Twenty-nine joints, planned by the verified multi-joint binary: a Unitree G1 raises its arms, squats, turns and waves."""
from pathlib import Path

from shared.planner import Limits, State, VerifiedPlanner
from shared.scene import Demo, Tool
from shared.timeline import Move
from humanoid.body import NAMES, left_foot_stays, model, pose

HERE = Path(__file__).resolve().parent

# Maximum joint speeds from Unitree's own model file (g1_29dof.urdf in unitree_ros), in rad/s. The demo uses a tenth.
# Unitree publishes no acceleration or jerk limits there; those are this demo's choice.
SPEED = dict(hip_pitch=32, hip_roll=32, hip_yaw=32, knee=20, ankle_pitch=30, ankle_roll=30, waist_yaw=32,
             waist_roll=30, waist_pitch=30, shoulder_pitch=37, shoulder_roll=37, shoulder_yaw=37, elbow=37,
             wrist_roll=37, wrist_pitch=22, wrist_yaw=22)
LIMITS = Limits(velocity=[0.1 * SPEED[n.removeprefix("left_").removeprefix("right_")] for n in NAMES],
                acceleration=[10.0] * len(NAMES), jerk=[80.0] * len(NAMES))

# The moves: a pose and how long to hold it.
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
POSES += [(pose(**WAVE, right_elbow=angle), 0.0) for angle in (0.4, -0.4, 0.4, -0.4)]
POSES.append((STAND, 0.4))


def build(theme="light"):
    m = model(theme)
    return Demo(
        name="humanoid", title="Unitree G1 humanoid, 29 joints",
        subtitle="Every body joint is planned; the left foot is held in place, nothing balances",
        planner=VerifiedPlanner(HERE / "answers.json", straight=True), model=m, joints=[f"{n}_joint" for n in NAMES],
        labels=[n.replace("_", " ") for n in NAMES], limits=LIMITS, start=State(STAND),
        moves=[Move(State(p), hold=h) for p, h in POSES],
        tools=[Tool("left_wrist_yaw_link", (0.1, 0, 0), "left hand"),
               Tool("right_wrist_yaw_link", (0.1, 0, 0), "right hand")],
        camera=dict(lookat=(0, 0, 0.72), distance=2.2, azimuth=160, elevation=-10), view=(16, -35),
        playback=left_foot_stays(m))
