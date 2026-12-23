"""Two joints, planned by the verified multi-joint binary: a horizontal arm visits the five points of a star."""
from math import acos, atan2, cos, pi, radians, sin
from pathlib import Path

from shared.planner import Limits, State, VerifiedPlanner
from shared.scene import Demo, Tool, load
from shared.timeline import Move

HERE = Path(__file__).resolve().parent
INNER, OUTER = 0.325, 0.275

# Omron eCobra 600 data sheet: 386 and 720 degrees per second. The demo uses 30 % of that, so the eye can follow.
# The data sheet gives no acceleration or jerk; those are this demo's choice.
LIMITS = Limits(velocity=(0.3 * radians(386), 0.3 * radians(720)), acceleration=(12, 20), jerk=(120, 200))


def joints_at(x, y):
    """Elbow-left inverse kinematics of the two links.

    Rounded, so that every machine asks the planner the same question and finds its recorded answer."""
    elbow = acos((x*x + y*y - INNER**2 - OUTER**2) / (2 * INNER * OUTER))
    return round(atan2(y, x) - atan2(OUTER * sin(elbow), INNER + OUTER * cos(elbow)), 12), round(elbow, 12)


POINTS = [(0.43 + 0.15 * cos(2 * pi * k * 2 / 5), 0.15 * sin(2 * pi * k * 2 / 5)) for k in range(5)]


def build(theme="light"):
    states = [State(joints_at(*p)) for p in POINTS]
    return Demo(
        name="two_joint_arm", title="Two-joint arm",
        subtitle="Five points of a star; both joints arrive together, to within rounding",
        planner=VerifiedPlanner(HERE / "answers.json"), model=load(HERE / "arm.xml", theme),
        joints=["shoulder", "elbow"], labels=["shoulder", "elbow"], limits=LIMITS, start=states[0],
        moves=[Move(s, hold=0.25) for s in states[1:] + states[:1]],
        tools=[Tool("outer", (0.275, 0, -0.335), "tool tip")],
        camera=dict(lookat=(0.27, 0, 0.17), distance=1.2, azimuth=145, elevation=-32), view=(38, -60))
