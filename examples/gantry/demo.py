"""Three linear axes, planned by Ruckig: a gantry stacks three boxes."""
from pathlib import Path

from shared.carry import boxes_playback
from shared.planner import Limits, RuckigPlanner, State
from shared.scene import Demo, Tool, load, set_joints
from shared.timeline import Move

HERE = Path(__file__).resolve().parent

# Toothed-belt axes such as Festo's ELGA-TB-KF allow 5 m/s and 50 m/s^2. The demo sets lower limits, as one would for
# loose parts; the jerk limits are its own choice.
LIMITS = Limits(velocity=(1.2, 1.2, 0.8), acceleration=(6, 6, 6), jerk=(60, 60, 60))

TOOL = Tool("lift", (0, 0, -0.126), "gripper")
HEIGHT = 0.51 + 0.045 - 0.13 - 0.126       # of the gripper when z = 0
OFFSET = 0.085                             # the lift hangs in front of the bridge
BOX = 0.05
TABLE = 0.046
SAFE = 0.0


def axes(x, y, top):
    """Axis positions that put the gripper on a box whose top is at height `top`."""
    return x - OFFSET, y, top - HEIGHT


def build(theme="light"):
    picks = {"box one": (-0.32, -0.17), "box two": (-0.32, 0.0), "box three": (-0.32, 0.17)}
    home = State((0.0, 0.0, SAFE))
    moves = []
    for level, (name, (x, y)) in enumerate(picks.items(), start=1):
        down, up = axes(x, y, TABLE + BOX), axes(0.32, 0, TABLE + level * BOX)
        moves += [
            Move(State((down[0], down[1], SAFE - 0.02), (0, 0, -0.35))),         # over the box, already going down
            Move(State(down), hold=0.12, event=f"pick {name}"),
            Move(State((down[0], down[1], SAFE - 0.04), (0, 0, 0.35))),          # up, still rising when x and y start
            Move(State((up[0], up[1], SAFE - 0.02), (0, 0, -0.35))),
            Move(State(up), hold=0.12, event=f"place {name}"),
            Move(State((up[0], up[1], SAFE - 0.04), (0, 0, 0.35))),
        ]
    moves.append(Move(home, hold=0.5))
    first = {name: (x, y, TABLE + BOX / 2) for name, (x, y) in picks.items()}
    joints = ["x", "y", "z"]
    return Demo(
        name="gantry", title="Three-axis gantry", subtitle="Picks three boxes and stacks them",
        planner=RuckigPlanner(), model=load(HERE / "gantry.xml", theme), joints=joints, labels=joints, limits=LIMITS,
        start=home, moves=moves, tools=[TOOL],
        camera=dict(lookat=(0, 0, 0.27), distance=1.75, azimuth=62, elevation=-24), view=(24, -60),
        playback=boxes_playback(first, TOOL, BOX / 2, joints, set_joints))
