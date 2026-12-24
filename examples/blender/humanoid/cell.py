"""What the humanoid does, and when: a Unitree G1 takes crates from one conveyor belt to another.

It stands between the ends of the two belts. In one cycle it lifts a crate with both hands, turns at the waist and sets
it down, and each belt advances by one place. All crates look alike, so the end of the cycle looks exactly like its
beginning. Everything that moves is planned: the 29 joints of the body and the belts.
"""
import sys
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[0] = str(HERE.parents[1])

from blender.furniture import Belt  # noqa: E402
from blender.loop import FPS, closed, one  # noqa: E402
from humanoid.body import ARMS, NAMES, left_foot_stays, pose  # noqa: E402
from humanoid.demo import LIMITS as BODY  # noqa: E402
from shared.ik import reach  # noqa: E402
from shared.planner import Limits, State, VerifiedPlanner  # noqa: E402
from shared.scene import MENAGERIE, Tool, set_joints  # noqa: E402
from shared.timeline import Move, Timeline  # noqa: E402

MODEL = MENAGERIE / "unitree_g1" / "g1.xml"
JOINTS = [f"{name}_joint" for name in NAMES]
CRATE = (0.15, 0.22, 0.12)                     # along the belt, between the hands, and its height [m]
MASS = 2.5                                     # of a crate with its six parts [kg]
TURN = 1.3                                     # each belt leads away from the waist's axis, this far to one side [rad]
OUT = 0.36                                     # from that axis to the crate that is picked up or set down [m]
PITCH = 0.30                                   # distance between crates on a belt [m]
FAR = 0.99                                     # where a crate stops inside the second hood, out of sight [m]
BELT = Limits([0.4], [1.0], [6.0])

# The furniture is that of the first loop, larger. These lengths are in its own scale.
SCALE = 1.65


def belt(name, side, height):
    return Belt(name, side, 0.0, height / SCALE, half=0.126 / SCALE, inner=0.27 / SCALE, mouth=0.87 / SCALE,
                reach=1.12 / SCALE, headroom=0.19 / SCALE, below=(height - 0.26) / SCALE, ribs=PITCH / 18 / SCALE, away=side)


FIRST, SECOND = 0.68, 0.84                     # heights of the two belts [m]
BELTS = [belt("first", -1, FIRST), belt("second", 1, SECOND)]

# How the left hand holds a crate, in the crate's own directions (away from the robot, left, up): the palm and the wrist
# touch its side, the thumb is over the rim and the fingers reach round the far corner. The right hand mirrors it.
PALM = -0.185                                  # the hand's turn about the vertical [rad]
GRIP = np.array([CRATE[0] / 2 - 0.12, CRATE[1] / 2 + 0.031, CRATE[2] / 2 - 0.036])
OPEN = 0.06                                    # how far each hand goes to the side to let go [m]
HANDS = [Tool(f"{side}_wrist_yaw_link", (0.0, 0.0, 0.0), f"{side} hand") for side in ("left", "right")]
ELBOWS = dict(both_shoulder_roll=0.45, both_shoulder_yaw=-0.2, both_elbow=0.2)     # where the arm's spare direction pulls it


def about(turn):
    c, s = np.cos(turn), np.sin(turn)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


# How the body stands when it picks up and sets down: with bent knees (`squat`) and leaning at the waist.
PICK, PLACE = dict(squat=0.95, waist_pitch=0.36), dict(squat=0.35, waist_pitch=0.22)


class Robot:
    """The model, with the pelvis placed so that the left foot stays where it is."""

    def __init__(self, model=None):
        self.model = model or mujoco.MjModel.from_xml_path(str(MODEL))
        self.data = mujoco.MjData(self.model)
        self._stand = left_foot_stays(self.model)
        # Bending the knees also moves the waist a little. Each belt leads away from where it is then.
        self.axis = [float(self.put(pose(**body)).body("waist_yaw_link").xpos[0]) for body in (PICK, PLACE)]

    def put(self, q):
        set_joints(self.model, self.data, JOINTS, q)
        self._stand(self.model, self.data, None, 0)
        mujoco.mj_kinematics(self.model, self.data)
        return self.data

    def spot(self, k, out=OUT):
        """The middle of a crate on the first (0) or the second belt (1)."""
        return about((-TURN, TURN)[k]) @ [out, 0, 0] + [self.axis[k], 0, (FIRST, SECOND)[k] + CRATE[2] / 2]

    def holding(self, out, height, apart=0.0, turn=0.0, **body):
        """The pose with a crate's middle `out` from the waist's axis at `height`, each hand `apart` from it."""
        arm = [f"left_{part}" for part in ARMS]
        home = dict(zip(NAMES, pose(**ELBOWS)))
        axis = self.put(pose(**body, **ELBOWS)).body("waist_yaw_link").xpos[0]
        wrist = np.array([axis + out, 0, height]) + GRIP + [0, apart, 0]
        q = reach(self.model, HANDS[0], [f"{name}_joint" for name in arm], [home[n] for n in arm], wrist, about(PALM),
                  [home[n] for n in arm], others=self.data.qpos.copy())
        return pose(**body, waist_yaw=turn, **{f"both_{part}": angle for part, angle in zip(ARMS, q)})


def poses(robot):
    """The eight poses of the cycle, by name."""
    pick = dict(out=OUT, height=FIRST + CRATE[2] / 2, turn=-TURN, **PICK)
    place = dict(out=OUT, height=SECOND + CRATE[2] / 2, turn=TURN, **PLACE)
    lifted = dict(out=0.32, height=0.92, turn=-TURN, squat=0.45, waist_pitch=0.08)
    higher = dict(out=0.31, height=0.99, turn=TURN, squat=0.05, waist_pitch=0.0)       # it stands up while it turns
    # The empty hands leave to the side and upwards, because the fingers reach round the crate's corners.
    away = dict(out=0.29, height=1.02, apart=0.09, turn=TURN, squat=0.1, waist_pitch=0.0)
    back = dict(out=0.29, height=0.89, apart=0.09, turn=-TURN, squat=0.45, waist_pitch=0.05)
    return {"around pick": robot.holding(apart=OPEN, **pick), "at pick": robot.holding(**pick),
            "carry from pick": robot.holding(**lifted), "carry to place": robot.holding(**higher),
            "at place": robot.holding(**place), "around place": robot.holding(apart=OPEN, **place),
            "free at place": robot.holding(**away), "free at pick": robot.holding(**back)}


# The moves in order, by the pose they lead to, and how long to stand still there [s].
CYCLE = [("at pick", 0.1), ("carry from pick", 0.0), ("carry to place", 0.0), ("at place", 0.1), ("around place", 0.0),
         ("free at place", 0.0), ("free at pick", 0.0), ("around pick", 0.0)]


def requests():
    """Every motion of the cycle, as the lines to ask the binaries."""
    at, planner = poses(Robot()), VerifiedPlanner(HERE / "answers.json", straight=True)
    stops = ["around pick", *(name for name, _ in CYCLE)]
    asked = [planner.request(State(at[a]), State(at[b]), BODY) for a, b in zip(stops, stops[1:])]
    asked.append(planner.request(State((0.0,)), State((PITCH,)), BELT))
    return [one[:2] for one in asked]


class Cycle:
    """The planned cycle on one clock. Time 0 is at rest, with the hands beside the crate to pick up."""

    def __init__(self, answers=HERE / "answers.json"):
        self.robot = Robot()
        at = poses(self.robot)
        self.frames, self.body = closed(answers, State(at["around pick"]),
                                        [Move(State(at[name]), hold=hold) for name, hold in CYCLE], BODY, straight=True)
        self.duration = self.frames / FPS
        self.belt = Timeline(VerifiedPlanner(answers), State((0.0,)), [Move(State((PITCH,)))], BELT)
        begin = self.body.begin
        self.grasped, self.released = begin[1], begin[4]
        self.belt_begin = [begin[2], begin[6]]           # each belt advances while the robot turns to the other one
        if max(self.belt_begin) + self.belt.duration > self.duration:
            raise ValueError("a belt is still moving when the cycle ends")

    def joints(self, t):
        return self.body.sample([t])[0, :, 0]

    def advance(self, belt, t):
        """How far a belt has moved in this cycle."""
        return one(self.belt.trajectories[0], t - self.belt_begin[belt], 0.0, PITCH)

    def between(self, data):
        """The middle of a crate held by the hands: from the middle between them, `GRIP` back."""
        turn = np.arctan2(*(data.body("torso_link").xmat.reshape(3, 3)[[1, 0], 0]))
        middle = (data.body(HANDS[0].body).xpos + data.body(HANDS[1].body).xpos) / 2
        return middle - about(turn) @ [GRIP[0], 0, GRIP[2]], turn

    def crates(self, t, data):
        """(middle, turn about the vertical) of every crate; first the one that this cycle moves."""
        spot = self.robot.spot
        came, went = self.advance(0, t), self.advance(1, t)
        if t < self.grasped:
            mine = spot(0), -TURN
        elif t < self.released:
            mine = self.between(data)
        else:
            mine = spot(1, OUT + went), TURN
        waiting = [(spot(0, OUT + k * PITCH - came), -TURN) for k in (1, 2)]
        return [mine, *waiting, *((spot(1, min(OUT + k * PITCH + went, FAR)), TURN) for k in (1, 2))]

    def check(self):
        """The demos' checks of every planned motion, and MuJoCo's of the poses. Raises on any violation."""
        from blender.humanoid.stance import check
        ranges = [tuple(self.robot.model.joint(name).range) for name in JOINTS]
        return {"frames": self.frames, "cycle_s": self.duration, "body": self.body.check(ranges),
                "belt": self.belt.check([(0.0, PITCH + 1e-12)]), "poses": check(self)}
