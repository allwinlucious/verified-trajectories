"""Seven joints, planned by the verified multi-joint binary: a Franka Emika Robot moves two cubes between pedestals."""
from pathlib import Path

import mujoco
import numpy as np

from carry import boxes_playback
from planner import Limits, State, VerifiedPlanner
from scene import MENAGERIE, Demo, Tool, environment, ranges, set_joints
from timeline import Move

HERE = Path(__file__).resolve().parent
JOINTS = [f"joint{i}" for i in range(1, 8)]
TOOL = Tool("hand", (0, 0, 0.1034), "fingertips")
HOME = (0, 0, 0, -1.57079, 0, 1.57079, -0.7853)

# Franka's published joint limits for this robot (control interface documentation). The demo stays at half the speed
# and 40 % of the acceleration. Franka allows 3750 to 10000 rad/s^3 of jerk, which would look like a step in the
# plots; the demo uses 1 % of it.
FRANKA = Limits(velocity=(2.175,) * 4 + (2.61,) * 3, acceleration=(15, 7.5, 10, 12.5, 15, 20, 20),
                jerk=(7500, 3750, 5000, 6250, 7500, 10000, 10000))
LIMITS = Limits(velocity=[0.5 * x for x in FRANKA.velocity], acceleration=[0.4 * x for x in FRANKA.acceleration],
                jerk=[0.01 * x for x in FRANKA.jerk])

CUBE = 0.05
LEFT, RIGHT = (0.42, 0.34, 0.20), (0.42, -0.34, 0.32)      # pedestal positions; the last number is the height


def model(theme="light"):
    spec = environment(mujoco.MjSpec.from_file(str(MENAGERIE / "franka_emika_panda" / "panda.xml")), theme)
    world, box = spec.worldbody, mujoco.mjtGeom.mjGEOM_BOX
    for x, y, height in (LEFT, RIGHT):
        world.add_geom(type=box, pos=[x, y, height / 2], size=[0.085, 0.085, height / 2], rgba=[.93, .94, .96, 1])
        world.add_geom(type=box, pos=[x, y, height - 0.004], size=[0.087, 0.087, 0.005], rgba=[.145, .49, .878, 1])
    for name, colour in (("orange cube", [.957, .447, .188, 1]), ("aqua cube", [0, .72, .58, 1])):
        cube = world.add_body(name=name)
        cube.add_freejoint()
        cube.add_geom(type=box, size=[CUBE / 2] * 3, rgba=colour, mass=0.05, contype=0, conaffinity=0)
    spec.delete(spec.key("home"))         # its size no longer fits once the cubes are added
    return spec.compile()


def inverse_kinematics(m, target, seed):
    """Joint positions with the fingertips at `target`, pointing down. Damped least squares, from `seed`."""
    data, body = mujoco.MjData(m), m.body(TOOL.body).id
    set_joints(m, data, JOINTS, seed)
    columns = [m.joint(j).dofadr[0] for j in JOINTS]
    addresses = [m.joint(j).qposadr[0] for j in JOINTS]
    down = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]])
    linear, angular = np.zeros((3, m.nv)), np.zeros((3, m.nv))
    low, high = np.array(ranges(m, JOINTS)).T
    for _ in range(500):
        mujoco.mj_kinematics(m, data)
        mujoco.mj_comPos(m, data)
        rotation = data.xmat[body].reshape(3, 3)
        point = data.xpos[body] + rotation @ TOOL.offset
        turn = 0.5 * sum(np.cross(rotation[:, i], down[:, i]) for i in range(3))
        error = np.concatenate([target - point, turn])
        if np.abs(error).max() < 1e-9:
            # Rounded, so that every machine asks the planner the same question and finds its recorded answer.
            return tuple(round(float(data.qpos[a]), 7) for a in addresses)
        mujoco.mj_jac(m, data, linear, angular, point, body)
        jacobian = np.vstack([linear, angular])[:, columns]
        step = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + 1e-6 * np.eye(6), error)
        # The spare direction pulls towards the home pose, which keeps the elbow in place.
        rest = np.array(HOME) - data.qpos[addresses]
        step += 0.2 * (rest - np.linalg.pinv(jacobian) @ (jacobian @ rest))
        data.qpos[addresses] = np.clip(data.qpos[addresses] + step, low + 0.02, high - 0.02)
    raise ValueError(f"no joint positions found for {target}")


def build(theme="light"):
    m = model(theme)
    moves, seed = [], HOME

    def go(x, y, z, **options):
        nonlocal seed
        seed = inverse_kinematics(m, np.array([x, y, z]), seed)
        moves.append(Move(State(seed), **options))

    def transfer(cube, source, target):
        above = 0.12
        for (x, y, z), event in ((source, "pick"), (target, "place")):
            go(x, y, z + CUBE / 2 + above)
            go(x, y, z + CUBE / 2, hold=0.3, event=f"{event} {cube}")
            go(x, y, z + CUBE / 2 + above)

    transfer("orange cube", LEFT, RIGHT)
    left_again = (LEFT[0] - 0.04, LEFT[1] + 0.045, LEFT[2])
    transfer("aqua cube", left_again, (*RIGHT[:2], RIGHT[2] + CUBE))
    moves.append(Move(State(HOME), hold=0.4))

    cubes = {"orange cube": (*LEFT[:2], LEFT[2] + CUBE / 2), "aqua cube": (*left_again[:2], LEFT[2] + CUBE / 2)}
    carry = boxes_playback(cubes, TOOL, 0.0, JOINTS, set_joints)

    def playback(model_, data, timeline, t):
        # The fingers are not planned: they open and close at a constant rate while the arm stands still.
        opening = 0.04
        for begin, trajectory, move in zip(timeline.begin, timeline.trajectories, timeline.moves):
            progress = np.clip((t - begin - trajectory.duration) / 0.2, 0, 1)
            if move.event.startswith("pick"):
                opening += (CUBE / 2 - opening) * progress
            elif move.event.startswith("place"):
                opening += (0.04 - opening) * progress
        set_joints(model_, data, ["finger_joint1", "finger_joint2"], [opening] * 2)
        carry(model_, data, timeline, t)

    return Demo(
        name="franka", title="Franka arm, seven joints", subtitle="Moves two cubes; all joints arrive together, to within rounding",
        planner=VerifiedPlanner(HERE / "answers.json"), model=m, joints=JOINTS, labels=[f"joint {i}" for i in range(1, 8)], limits=LIMITS,
        start=State(HOME), moves=moves, tools=[TOOL],
        camera=dict(lookat=(0.2, 0, 0.36), distance=1.75, azimuth=140, elevation=-18), view=(22, -40),
        playback=playback)
