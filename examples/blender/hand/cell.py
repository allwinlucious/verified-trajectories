"""What the hand does, and when: a Shadow Hand counts from one to five, makes a fist and opens finger by finger.

Two kinds of moves. From pose to pose every joint starts and arrives at the same moment (multi_axis). Out of the fist the
fingers follow one another, and each joint moves for itself, as fast as its limits allow (position_jerk).
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[0] = str(HERE.parents[1])

from blender.loop import FPS, closed  # noqa: E402
from shared.planner import JointMotion, Limits, State, Trajectory, VerifiedPlanner  # noqa: E402
from shared.scene import MENAGERIE  # noqa: E402
from shared.timeline import Move  # noqa: E402

MODEL = MENAGERIE / "shadow_hand" / "right_hand.xml"
FINGERS = ["FF", "MF", "RF", "LF"]             # first (index), middle, ring and little finger
THUMB = ["THJ5", "THJ4", "THJ3", "THJ2", "THJ1"]
# The hand's 20 drives. A finger's last two joints, J2 and J1, share one, J0: its angle is their sum.
DRIVES = ["WRJ2", "WRJ1", *THUMB, *(f"{finger}{j}" for finger in FINGERS for j in ("J4", "J3", "J0")), "LFJ5"]

# Top speeds [rad/s] from the maker's own description of the hand: 4 for these thumb joints and 2 for all others, so 4 for
# the sum J0. The maker gives no acceleration or jerk. They are chosen: a joint takes 0.2 s to
# its top speed.
SPEED = [4.0 if name in ("THJ5", "THJ4", "THJ3", "THJ1") or name.endswith("J0") else 2.0 for name in DRIVES]
LIMITS = Limits(SPEED, [10 * v for v in SPEED], [100 * v for v in SPEED])


def pose(up, thumb, spread=(0, 0, 0, 0), wrist=(0, 0)):
    """The angles of all drives, in the order of DRIVES: which fingers are up, the thumb's five joints from the palm on,
    how far each finger leans to its side, and the wrist (to the side, forwards)."""
    at = dict(zip(DRIVES, (*wrist, *thumb)), LFJ5=0.0)
    for finger, lean in zip(FINGERS, spread):
        at |= {f"{finger}J4": lean, f"{finger}J3": 0.05 if finger in up else 1.45,
               f"{finger}J0": 0.12 if finger in up else 2.95}
    return State([at[name] for name in DRIVES])


# The thumb's angles were searched for, so that it stays clear of the fingers on the way from pose to pose as well.
FIST = pose([], (0.33, 1.2, 0.2, 0.28, 0.68), wrist=(-0.05, 0.14))
ONE = pose(FINGERS[:1], (-0.1, 1.2, 0.2, 0.475, 1.362), (-0.05, 0, 0, 0), wrist=(-0.03, 0.04))
TWO = pose(FINGERS[:2], (0.103, 1.2, 0.2, 0.5, 1.495), (-0.27, 0.17, 0, 0), wrist=(0.05, 0.02))
THREE = pose(FINGERS[:3], (0.526, 1.2, 0.2, 0.5, 1.485), (-0.27, 0, -0.27, 0), wrist=(-0.03, 0.0))
FOUR = pose(FINGERS, (0.7, 1.2, 0.2, 0.45, 1.4), (-0.25, -0.03, -0.1, -0.3), wrist=(0.04, 0.0))
FIVE = pose(FINGERS, (-0.5, 0.5, 0.0, 0.0, 0.0), (-0.33, -0.06, -0.12, -0.33), wrist=(-0.02, -0.08))
# The poses in order, and how long to stay [s]: at the end until the trails of scene.py are gone.
CYCLE = [(ONE, 0.3), (TWO, 0.3), (THREE, 0.3), (FOUR, 0.3), (FIVE, 0.36), (FIST, 0.3), (FIVE, 0.62)]
WAVE = FIST, FIVE                              # the move in which the fingers follow one another
ORDER, AFTER = ["TH", *FINGERS], 0.15          # who follows whom, and how much later [s]


class HandPlanner(VerifiedPlanner):
    """Asks multi_axis for every move but the wave, and position_jerk for each joint of the wave."""

    def alone(self, start, target, limits):
        """The wave, joint by joint: (when it starts, its own start, target and limits)."""
        for name, *numbers in zip(DRIVES, start.position, target.position, limits.velocity, limits.acceleration, limits.jerk):
            a, b, v, acc, jerk = numbers
            late = 0.0 if name.startswith("WR") else AFTER * ORDER.index(name[:2])
            yield late, State([a]), State([b]), Limits([v], [acc], [jerk])

    def plan(self, start, target, limits):
        if (start, target) != WAVE:
            return super().plan(start, target, limits)
        joints = []
        for late, a, b, own in self.alone(start, target, limits):
            phases = super().plan(a, b, own).joints[0].phases if a != b else []
            joints.append(JointMotion(a.position[0], 0.0, [(late, 0.0), *phases]))
        return Trajectory(joints)


def requests():
    """Every motion of the cycle, as the lines to ask the binaries."""
    planner = HandPlanner(HERE / "answers.json", straight=True)
    stops = [FIVE, *(pose for pose, _ in CYCLE)]
    for start, target in zip(stops, stops[1:]):
        if (start, target) != WAVE:
            yield planner.request(start, target, LIMITS)[:2]
        else:
            yield from (planner.request(a, b, own)[:2] for _, a, b, own in planner.alone(start, target, LIMITS) if a != b)


class Cycle:
    """The planned cycle on one clock. Time 0 is at rest, with the open hand."""

    def __init__(self, answers=HERE / "answers.json"):
        self.frames, self.hand = closed(answers, FIVE, [Move(at, hold) for at, hold in CYCLE], LIMITS, straight=True,
                                        planner=HandPlanner)
        self.duration = self.frames / FPS

    def joints(self, t):
        """The angle of each of the hand's 24 joints, by the model's names. A shared drive gives half to each joint."""
        at = {}
        for name, angle in zip(DRIVES, self.hand.sample([t])[0, :, 0]):
            at |= {f"rh_{name[:-1]}{j}": angle / 2 for j in "21"} if name.endswith("J0") else {f"rh_{name}": angle}
        return at

    def together(self):
        """How far apart the joints of one pose arrive [s], and the shortest and longest way they have [rad]."""
        moves = [(start, move.target, plan) for start, move, plan in
                 zip([FIVE, *(at for at, _ in CYCLE)], self.hand.moves, self.hand.trajectories)]
        spread, ways = 0.0, []
        for start, target, plan in moves:
            if (start, target) != WAVE:
                far = np.abs(np.subtract(target.position, start.position))
                ends = [joint.duration for joint, way in zip(plan.joints, far) if way]
                spread, ways = max(spread, max(ends) - min(ends)), [*ways, *far[far > 0]]
        return {"arrivals_apart_s": spread, "shortest_way_rad": round(float(min(ways)), 4),
                "longest_way_rad": round(float(max(ways)), 4)}

    def check(self):
        """The demos' checks of every planned motion, and MuJoCo's of the poses. Raises on any violation."""
        from blender.hand.clearance import check, ranges
        return {"frames": self.frames, "cycle_s": self.duration, "hand": self.hand.check(ranges()),
                "poses_all_at_once": self.together(), "clearance": check(self)}
