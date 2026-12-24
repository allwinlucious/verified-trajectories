"""What happens in the work cell, and when: one cycle of a Franka arm between two conveyor belts.

One cycle moves one part, and each belt advances by one pitch. All parts look the same, so the end of the cycle looks
exactly like its beginning. Everything that moves is planned: the seven arm joints, the fingers and the belts.
"""
import sys
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[0] = str(HERE.parent)

from franka.cell import HOME, JOINTS, TOOL  # noqa: E402
from franka.demo import LIMITS as ARM  # noqa: E402
from shared.ik import point_down  # noqa: E402
from shared.planner import Limits, State, VerifiedPlanner  # noqa: E402
from shared.scene import MENAGERIE  # noqa: E402
from shared.timeline import Move, Timeline  # noqa: E402

FPS = 25
PART = 0.05                                    # edge of a part [m]
PITCH = 0.14                                   # distance between parts on a belt [m]
PICK, PLACE = (0.42, -0.34, 0.12), (0.42, 0.34, 0.20)   # x, y and height of the two belts where the arm meets them
CLEAR = 0.12                                   # how far the arm rises before it turns [m]
OPEN, CLOSED = 0.035, PART / 2                 # each finger's distance from the middle [m]
SETTLE = 0.06                                  # pause between arriving and closing or opening the fingers [s]
FINGERS = Limits([0.05], [1.0], [20.0])
BELT = Limits([0.25], [0.6], [4.0])


def poses(model):
    """The four joint positions of the cycle: over the pick, at it, over the place, at it."""
    at = {}
    for name, (x, y, top) in (("pick", PICK), ("place", PLACE)):
        turned = seed = (float(np.arctan2(y, x)), *HOME[1:])      # home, turned towards the belt
        for where, lift in (("over ", CLEAR), ("at ", 0.0)):
            seed = point_down(model, TOOL, JOINTS, turned, np.array([x, y, top + PART / 2 + lift]), seed)
            at[where + name] = State(seed)
    return at


def requests(planner, model):
    """Every motion of the cycle as (start, target, limits)."""
    at = poses(model)
    stops = ["over pick", "at pick", "over pick", "over place", "at place", "over place", "over pick"]
    asked = [(at[a], at[b], ARM) for a, b in zip(stops, stops[1:])]
    asked += [(State((OPEN,)), State((CLOSED,)), FINGERS), (State((CLOSED,)), State((OPEN,)), FINGERS),
              (State((0.0,)), State((PITCH,)), BELT)]
    return [planner.request(*one)[:2] for one in asked]


class Cycle:
    """The planned cycle on one clock. Time 0 is at rest over the pick, with nothing in the hand."""

    def __init__(self, answers=HERE / "answers.json"):
        self.model = mujoco.MjModel.from_xml_path(str(MENAGERIE / "franka_emika_panda" / "panda.xml"))
        planner = VerifiedPlanner(answers)
        at = poses(self.model)
        fingers = {name: planner.plan(State((a,)), State((b,)), FINGERS)
                   for name, a, b in (("close", OPEN, CLOSED), ("open", CLOSED, OPEN))}
        grip = {name: SETTLE + one.duration + SETTLE for name, one in fingers.items()}
        moves = [Move(at["at pick"], hold=grip["close"]), Move(at["over pick"]), Move(at["over place"]),
                 Move(at["at place"], hold=grip["open"]), Move(at["over place"]), Move(at["over pick"])]
        arm = Timeline(planner, at["over pick"], moves, ARM)
        # The cycle lasts an even number of frames: the rest is one short pause at the end.
        self.frames = 2 * int(np.ceil((arm.duration * FPS + 1) / 2))
        self.duration = self.frames / FPS
        moves[-1].hold = self.duration - arm.duration
        self.arm = arm = Timeline(VerifiedPlanner(answers), at["over pick"], moves, ARM)
        self.closing = arm.begin[0] + arm.trajectories[0].duration + SETTLE
        self.opening = arm.begin[3] + arm.trajectories[3].duration + SETTLE
        self.grasped = self.closing + fingers["close"].duration
        self.released = self.opening
        self.fingers = Timeline(VerifiedPlanner(answers), State((OPEN,)), [Move(State((CLOSED,)), hold=1.0),
                                                          Move(State((OPEN,)), hold=1.0)], FINGERS)
        self.close, self.open = fingers["close"], fingers["open"]
        self.belt = Timeline(VerifiedPlanner(answers), State((0.0,)), [Move(State((PITCH,)))], BELT)
        # Each belt advances while the arm is on its way to the other one.
        self.belt_begin = {"in": arm.begin[2], "out": arm.begin[5]}
        for name, begin in self.belt_begin.items():
            if begin + self.belt.duration > self.duration:
                raise ValueError(f"the belt '{name}' is still moving when the cycle ends")

    def joints(self, t):
        return self.arm.sample([t])[0, :, 0]

    def finger(self, t):
        """Distance of each finger from the middle."""
        if t < self.opening:
            return self._one(self.close, t - self.closing, OPEN, CLOSED)
        return self._one(self.open, t - self.opening, CLOSED, OPEN)

    def advance(self, belt, t):
        """How far a belt has moved in this cycle."""
        return self._one(self.belt.trajectories[0], t - self.belt_begin[belt], 0.0, PITCH)

    @staticmethod
    def _one(trajectory, t, before, after):
        if t <= 0:
            return before
        return after if t >= trajectory.duration else float(trajectory.sample([t])[0, 0, 0])

    def check(self):
        """The demos' checks of every planned motion. Raises on any violation."""
        ranges = [tuple(self.model.joint(name).range) for name in JOINTS]
        return {"frames": self.frames, "cycle_s": self.duration, "arm": self.arm.check(ranges),
                "fingers": self.fingers.check([(0.0, 0.04)]), "belt": self.belt.check([(0.0, PITCH + 1e-12)])}
