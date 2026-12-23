"""The Franka demo's scene: the robot, two pedestals, two cubes, and how the arm and the cubes are drawn."""
import mujoco
import numpy as np

from shared.carry import boxes_playback
from shared.ik import point_down
from shared.planner import State
from shared.scene import MENAGERIE, Tool, environment, set_joints
from shared.timeline import Move

JOINTS = [f"joint{i}" for i in range(1, 8)]
TOOL = Tool("hand", (0, 0, 0.1034), "fingertips")
HOME = (0, 0, 0, -1.57079, 0, 1.57079, -0.7853)
CUBE = 0.05
COLOURS = {"orange cube": [.957, .447, .188, 1], "aqua cube": [0, .72, .58, 1]}


def model(theme, pedestals):
    """Each pedestal is (x, y, height)."""
    spec = environment(mujoco.MjSpec.from_file(str(MENAGERIE / "franka_emika_panda" / "panda.xml")), theme)
    world, box = spec.worldbody, mujoco.mjtGeom.mjGEOM_BOX
    for x, y, height in pedestals:
        world.add_geom(type=box, pos=[x, y, height / 2], size=[0.085, 0.085, height / 2], rgba=[.93, .94, .96, 1])
        world.add_geom(type=box, pos=[x, y, height - 0.004], size=[0.087, 0.087, 0.005], rgba=[.145, .49, .878, 1])
    for name, colour in COLOURS.items():
        cube = world.add_body(name=name)
        cube.add_freejoint()
        cube.add_geom(type=box, size=[CUBE / 2] * 3, rgba=colour, mass=0.05, contype=0, conaffinity=0)
    spec.delete(spec.key("home"))         # its size no longer fits once the cubes are added
    return spec.compile()


class Arm:
    """Collects the moves. `go` takes the fingertips to a point; each search starts from the pose before it."""

    def __init__(self, model):
        self.model, self.moves, self.seed = model, [], HOME

    def go(self, x, y, z, **options):
        self.seed = point_down(self.model, TOOL, JOINTS, HOME, np.array([x, y, z]), self.seed)
        self.moves.append(Move(State(self.seed), **options))

    def home(self, **options):
        self.moves.append(Move(State(HOME), **options))


def playback(tops):
    """`tops` maps each cube to (x, y, height of the top it first stands on)."""
    cubes = {name: (x, y, top + CUBE / 2) for name, (x, y, top) in tops.items()}
    carry = boxes_playback(cubes, TOOL, 0.0, JOINTS, set_joints)

    def draw(model, data, timeline, t):
        # The fingers are not planned: they open and close at a constant rate while the arm stands still.
        opening = 0.04
        for begin, trajectory, move in zip(timeline.begin, timeline.trajectories, timeline.moves):
            progress = np.clip((t - begin - trajectory.duration) / 0.2, 0, 1)
            if move.event.startswith("pick"):
                opening += (CUBE / 2 - opening) * progress
            elif move.event.startswith("place"):
                opening += (0.04 - opening) * progress
        set_joints(model, data, ["finger_joint1", "finger_joint2"], [opening] * 2)
        carry(model, data, timeline, t)

    return draw
