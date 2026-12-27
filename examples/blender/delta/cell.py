"""What the delta robot does, and when: it takes parts from one conveyor belt and sets them down on another, in groups of
four.

One cycle moves four parts. The first belt advances by one place for each of them, the second by one group, and all parts
look alike, so the end of the cycle looks exactly like its beginning. A move is a straight line in the three motor
angles, as in the delta demo, and its limits follow from the torque that the motors may use.
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[0] = str(HERE.parents[1])

from blender.furniture import Belt, boxes  # noqa: E402
from blender.loop import FPS, closed, one  # noqa: E402
from delta.bounds import Move as Line  # noqa: E402
from delta.bounds import check as check_torque  # noqa: E402
from delta.bounds import quickest_limits  # noqa: E402
from delta.cycle import REST_AT_0, REST_AT_1, check_plan, planner_limits  # noqa: E402
from delta.robot import PAYLOAD, Model, forward, inverse  # noqa: E402
from shared.planner import Limits, State, VerifiedPlanner  # noqa: E402
from shared.timeline import Move, Timeline  # noqa: E402

TORQUE, SPEED, JERK = 20.0, 4.0, 700.0         # that each motor may use here: N m, rad/s, rad/s^3
BELT = Limits([0.5], [1.5], [10.0])

PART = 0.07                                    # edge of a part: of aluminium, it weighs a little less than PAYLOAD [m]
SHOULDERS = 1.04                               # height of the motors' axes above the plate [m]
TOOL = 0.042                                   # from the platform's middle down to the part's top [m]
SCALE = 1.4                                    # of the furniture, against the first loop
FIRST, SECOND = 0.17, 0.20                     # heights of the two belts [m]
MIDDLE = 0.19                                  # x of both belts [m]
PICK = (MIDDLE, -0.22, FIRST)
PITCH = 0.14                                   # distance between parts on the first belt [m]
GROUP, APART = (MIDDLE, 0.25, SECOND), 0.092   # middle of the group that is laid down, and distance in it [m]
QUEUE = -0.86                                  # y where a part waits inside the first hood, out of sight [m]
NEXT_GROUP = 0.31                              # distance between groups on the second belt [m]
PLACES = [(GROUP[0] + a * APART / 2, GROUP[1] + b * APART / 2, SECOND) for b, a in ((1, -1), (1, 1), (-1, -1), (-1, 1))]
CLEAR = 0.10                                   # how far a part is lifted off the first belt [m]
OVER = 0.10                                    # and how far above the second it arrives [m]
GRIP = 0.08                                    # pause in which the gripper closes or opens [s]
HALVES = 0.075, 0.105                          # half the width of each belt [m]
RATE = 200                                     # how often the distances are measured [1/s]
AWAY = 0.012                                   # asked for between the part in the gripper and everything else [m]


def belt(name, side, top, half, **more):
    return Belt(name, side, MIDDLE / SCALE, top / SCALE, half=half / SCALE, inner=0.13 / SCALE, mouth=0.71 / SCALE,
                reach=0.95 / SCALE, headroom=0.13 / SCALE, **more)


BELTS = [belt("first", -1, FIRST, HALVES[0], meet=PICK[1] / SCALE, ribs=PITCH / 10 / SCALE),
         belt("second", 1, SECOND, HALVES[1], ribs=NEXT_GROUP / 22 / SCALE)]


def angles(place, lift=0.0):
    """The motor angles with which the gripper holds a part that stands at `place`, or `lift` above it."""
    x, y, top = place
    return inverse(np.array([x, y, top + PART + lift + TOOL - SHOULDERS]))


def lines():
    """The moves of the cycle: (motor angles at its start and end, load [kg], pause after it [s]). It begins over the
    last place, with nothing in the gripper."""
    at, over, start = angles(PICK), angles(PICK, CLEAR), angles(PLACES[-1], OVER)
    for place in PLACES:
        there, above = angles(place), angles(place, OVER)
        yield start, over, 0.0, 0.0
        yield over, at, 0.0, GRIP
        yield at, over, PAYLOAD, 0.0
        yield over, above, PAYLOAD, 0.0
        yield above, there, PAYLOAD, GRIP
        yield there, above, 0.0, 0.0
        start = above


def planned(job):
    """A move with its limits: those with which no motor passes TORQUE, SPEED or JERK."""
    a, b, load, _ = job
    line = Line(a, b, load)
    return line, quickest_limits(line, TORQUE, SPEED, JERK)


def checked(job):
    """The largest speed of a motor in a planned move, the largest torque, and the bound on it for every moment."""
    line, numbers, motion = job
    check_plan("a move", line, motion, numbers)
    speed, _, jerk = np.abs(line.d).max() * np.array([float(peak) for peak in motion.peaks()])
    if speed > SPEED * (1 + 1e-12) or jerk > JERK * (1 + 1e-12):
        raise AssertionError(f"a motor reaches {speed:.3f} rad/s and {jerk:.1f} rad/s^3")
    _, torques, bound = check_torque(line, motion, Model(line.load), TORQUE)
    return speed, float(np.abs(torques).max()), float(bound.max())


def moves():
    with Pool() as pool:
        return pool.map(planned, lines(), chunksize=1)


def requests():
    planner = VerifiedPlanner(HERE / "answers.json")
    for _, numbers in moves():
        yield planner.request(REST_AT_0, REST_AT_1, planner_limits(numbers))[:2]
    for way in (PITCH, NEXT_GROUP):
        yield planner.request(State((0.0,)), State((way,)), BELT)[:2]


class Cycle:
    """The planned cycle on one clock. The number that is planned grows by 1 in each move, from 0 to 24."""

    def __init__(self, answers=HERE / "answers.json"):
        planner = VerifiedPlanner(answers)
        self.lines, self.limits = zip(*moves())
        asked = [Move(State((n + 1,)), pause, planner_limits(numbers))
                 for n, ((*_, pause), numbers) in enumerate(zip(lines(), self.limits))]
        self.frames, self.way = closed(answers, REST_AT_0, asked, asked[0].limits)
        self.duration = self.frames / FPS
        begin, ends = self.way.begin, [b + t.duration for b, t in zip(self.way.begin, self.way.trajectories)]
        self.grasped = [ends[6 * n + 1] + GRIP / 2 for n in range(4)]
        self.released = [ends[6 * n + 4] + GRIP / 2 for n in range(4)]
        self.belts = [Timeline(planner, State((0.0,)), [Move(State((way,)))], BELT) for way in (PITCH, NEXT_GROUP)]
        self.first_begins = [begin[6 * n + 3] for n in range(4)]      # when the part is off the belt
        latest = [*(begin[6 * n + 1] for n in range(1, 4)), self.duration]
        if any(b + self.belts[0].duration > end for b, end in zip(self.first_begins, latest)):
            raise ValueError("the first belt still moves when the gripper comes down")
        if self.belts[1].duration > begin[4]:
            raise ValueError("the second belt still moves when the first part comes down")

    def motors(self, t):
        """The three motors' angles and speeds."""
        s, ds = self.way.sample([t])[:2, 0, 0]
        n = int(self.way.index(t))
        line = self.lines[n]
        return line.q0 + min(max(s - n, 0.0), 1.0) * line.d, ds * line.d

    def platform(self, t):
        return forward(self.motors(t)[0]) + [0, 0, SHOULDERS]

    def advance(self, t):
        """How far the two belts have moved in this cycle."""
        first, second = (b.trajectories[0] for b in self.belts)
        return sum(one(first, t - b, 0.0, PITCH) for b in self.first_begins), one(second, t, 0.0, NEXT_GROUP)

    def parts(self, t):
        """The middle of every part: the four of this cycle, those that wait, and the groups that leave."""
        first, second = self.advance(t)
        gripped = self.platform(t) - [0, 0, TOOL + PART / 2]
        up = np.array([0, 0, PART / 2])

        def waiting(n):
            return np.array([PICK[0], max(PICK[1] - n * PITCH + first, QUEUE), FIRST]) + up
        out = []
        for n, place in enumerate(PLACES):
            if t < self.grasped[n]:
                out.append(waiting(n))
            else:
                out.append(gripped if t < self.released[n] else np.array(place) + up)
        out += [waiting(n) for n in range(4, 8)]
        return out + [np.array([x, y + n * NEXT_GROUP + second, z]) + up for n in (0, 1) for x, y, z in PLACES]

    def clearance(self):
        """The smallest distances from the part in the gripper to another part and to the belts with all that stands
        beside them, 200 times a second. All of them are boxes along the axes. The belts' surfaces only count on the way
        across: before and after it, the part stands on them."""
        beside = [np.array([low, high]) * SCALE for belt in BELTS for _, low, high, *_ in boxes(belt)]
        surfaces = [np.array([(MIDDLE - half, y - 0.41, 0), (MIDDLE + half, y + 0.41, top)])
                    for half, y, top in ((HALVES[0], -0.54, FIRST), (HALVES[1], 0.54, SECOND))]
        least = {"another part": np.inf, "belts": np.inf}
        for t in np.arange(0, self.duration, 1 / RATE):
            n, step = divmod(int(self.way.index(t)), 6)
            if step not in (2, 3, 4):          # up from the first belt, across, down to the second
                continue
            parts = self.parts(t)
            mine = parts.pop(n)
            for name, group in (("another part", [np.array([p - PART / 2, p + PART / 2]) for p in parts]),
                                ("belts", beside + surfaces * (step == 3))):
                low, high = np.moveaxis(np.array(group), 1, 0)
                gap = np.maximum(np.maximum(low - mine, mine - high) - PART / 2, 0)
                least[name] = min(least[name], float(np.linalg.norm(gap, axis=1).min()))
        if min(least.values()) < AWAY:
            raise AssertionError(f"the part in the gripper comes too close: {least}")
        return {name: round(gap, 5) for name, gap in least.items()}

    def check(self):
        """The demos' checks of every planned motion, the torques, and the distances. Raises on any violation."""
        planner = VerifiedPlanner(HERE / "answers.json")
        plans = [planner.plan(REST_AT_0, REST_AT_1, planner_limits(numbers)).joints[0] for numbers in self.limits]
        with Pool() as pool:
            speeds, torques, bounds = zip(*pool.map(checked, zip(self.lines, self.limits, plans), chunksize=1))
        return {"frames": self.frames, "cycle_s": self.duration,
                "moves": self.way.check([(-1e-9, len(self.lines) + 1e-9)]),
                "motors": {"largest_speed_rad_s": round(max(speeds), 6), "largest_torque_Nm": round(max(torques), 6),
                           "bound_at_every_moment_Nm": round(max(bounds), 6)},
                "belts": [belt.check([(0.0, way + 1e-12)]) for belt, way in zip(self.belts, (PITCH, NEXT_GROUP))],
                "part_in_the_gripper_stays_away_m": self.clearance()}
