"""Seven joints, planned by the verified multi-joint binary: a Franka Emika Robot moves two cubes between pedestals."""
from pathlib import Path

from shared.planner import Limits, State, VerifiedPlanner
from shared.scene import Demo
from franka import cell

HERE = Path(__file__).resolve().parent

# Franka's published joint limits for this robot (control interface documentation). The demo stays at half the speed
# and 40 % of the acceleration. Franka allows 3750 to 10000 rad/s^3 of jerk, which would look like a step in the
# plots; the demo uses 1 % of it.
VELOCITY = (2.175,) * 4 + (2.61,) * 3
ACCELERATION = (15, 7.5, 10, 12.5, 15, 20, 20)
JERK = (7500, 3750, 5000, 6250, 7500, 10000, 10000)
LIMITS = Limits(velocity=[0.5 * x for x in VELOCITY], acceleration=[0.4 * x for x in ACCELERATION],
                jerk=[0.01 * x for x in JERK])

# The two pedestals, and where each cube goes: x, y and the height of what it stands on.
LEFT, RIGHT = (0.42, 0.34, 0.20), (0.42, -0.34, 0.32)
BESIDE_LEFT = (LEFT[0] - 0.04, LEFT[1] + 0.045, LEFT[2])
CUBES = [("orange cube", LEFT, RIGHT), ("aqua cube", BESIDE_LEFT, (*RIGHT[:2], RIGHT[2] + cell.CUBE))]


def moves(arm):
    """Each cube: come down on it, grasp, lift; the same over its new place. Then home."""
    for cube, source, target in CUBES:
        for (x, y, top), event in ((source, "pick"), (target, "place")):
            grasp = top + cell.CUBE / 2
            arm.go(x, y, grasp + 0.12)
            arm.go(x, y, grasp, hold=0.3, event=f"{event} {cube}")
            arm.go(x, y, grasp + 0.12)
    arm.home(hold=0.4)


def build(theme="light"):
    model = cell.model(theme, pedestals=(LEFT, RIGHT))
    arm = cell.Arm(model)
    moves(arm)
    return Demo(
        name="franka", title="Franka arm, seven joints",
        subtitle="Moves two cubes; all joints arrive together, to within rounding",
        planner=VerifiedPlanner(HERE / "answers.json"), model=model, joints=cell.JOINTS,
        labels=[f"joint {i}" for i in range(1, 8)], limits=LIMITS, start=State(cell.HOME), moves=arm.moves,
        tools=[cell.TOOL], camera=dict(lookat=(0.2, 0, 0.36), distance=1.75, azimuth=140, elevation=-18),
        view=(22, -40), playback=cell.playback({cube: source for cube, source, _ in CUBES}))
