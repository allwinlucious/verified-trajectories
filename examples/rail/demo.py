"""One joint, planned by the verified binaries: a camera carriage on a linear rail."""
from pathlib import Path

from shared.planner import Limits, State, VerifiedPlanner
from shared.scene import Demo, Tool, load
from shared.timeline import Move

HERE = Path(__file__).resolve().parent

# A toothed-belt axis such as Festo's ELGA-TB-KF-70 allows 5 m/s and 50 m/s^2. These are the lower limits one would
# set for a camera on a mast; the jerk limit is this demo's own choice.
LIMITS = Limits(velocity=(1.0,), acceleration=(3.0,), jerk=(20.0,))
SCAN = Limits(velocity=(0.4,), acceleration=(3.0,), jerk=(20.0,))     # the camera's speed limit while it looks

MOVES = [
    Move(State((0.7,)), hold=0.3),                     # along the whole rail, rest to rest
    Move(State((0.15,), (-0.4,))),                     # arrive at the first part already at scanning speed
    Move(State((-0.35,), (-0.4,)), limits=SCAN),       # scan at constant speed
    Move(State((0.1,), (0.5,))),                       # the next target is behind: turn round
    Move(State((-0.7,)), hold=0.3),                    # and turn round again, home
]


def build(theme="light"):
    return Demo(
        name="rail", title="One joint on a linear rail",
        subtitle="The curves are the binaries' constant-jerk phases, in closed form",
        planner=VerifiedPlanner(HERE / "answers.json"), model=load(HERE / "rail.xml", theme),
        joints=["rail"], labels=["rail"], limits=LIMITS, start=State((-0.7,)), moves=MOVES,
        tools=[Tool("carriage", (0, -0.17, -0.254), "camera")],
        camera=dict(lookat=(0, -0.05, 0.46), distance=1.95, azimuth=103, elevation=-15), view=(20, -62))
