"""Step 1, in Docker: plan and check the cycle, and write what Blender needs into build/blender/motion.json.

    python examples/blender/export.py              from the recorded answers of the verified binaries
    python examples/blender/export.py --requests   the lines to ask them, into build/blender/solver/
    python examples/blender/export.py --record     their answers, into examples/blender/answers.json

run.sh calls it. The joint angles are samples of the planned motion: three for each frame, at the instants where
Blender's shutter opens, is half way and closes. Nothing in between is left to Blender.
"""
import argparse
import json

import cell
import mujoco
import numpy as np
from cell import FPS, HERE, JOINTS, PART, PICK, PITCH, PLACE, TOOL

OUT = HERE.parents[1] / "build" / "blender"
SOLVER = OUT / "solver"
SHUTTER = 0.5                                  # share of a frame during which the shutter is open
BEFORE, BEHIND = 3, 3                          # parts waiting on the first belt, and leaving on the second
LAST = 0.82                                    # y where a part stops inside the second hood, out of sight [m]


def asked():
    planner = cell.VerifiedPlanner(HERE / "answers.json")
    model = mujoco.MjModel.from_xml_path(str(cell.MENAGERIE / "franka_emika_panda" / "panda.xml"))
    lines = {}
    for program, line in cell.requests(planner, model):
        if line not in lines.setdefault(program, []):
            lines[program].append(line)
    return lines


def write_requests():
    SOLVER.mkdir(parents=True, exist_ok=True)
    for old in SOLVER.iterdir():
        old.unlink()
    for program, lines in asked().items():
        (SOLVER / f"{program}.txt").write_text("".join(f"{i} {line}\n" for i, line in enumerate(lines)))


def record():
    sums = dict(line.split() for line in (SOLVER / "sha256").read_text().splitlines())
    answers = {}
    for program, lines in asked().items():
        rows = [row.split(maxsplit=1) for row in (SOLVER / f"{program}.out").read_text().splitlines()]
        if [i for i, _ in rows] != [str(i) for i in range(len(lines))]:
            raise ValueError(f"{program} did not answer every request exactly once")
        answers[program] = dict(zip(lines, (answer for _, answer in rows)))
    (HERE / "answers.json").write_text(json.dumps({"sha256": sums, "answers": answers}, indent=1) + "\n")


def robot():
    """The arm as a tree of bodies, each with its place in its parent, its joint and its meshes."""
    spec = mujoco.MjSpec.from_file(str(cell.MENAGERIE / "franka_emika_panda" / "panda.xml"))
    files = {mesh.name or mesh.file.rsplit(".", 1)[0]: mesh.file for mesh in spec.meshes}
    colours = {material.name: [float(x) for x in material.rgba] for material in spec.materials}
    bodies = []
    for body in spec.bodies[1:]:
        meshes = [dict(file=files[g.meshname], material=g.material, rgba=colours[g.material])
                  for g in body.geoms if g.group == 2]
        parent = body.parent.name
        bodies.append(dict(name=body.name, parent=None if parent == "world" else parent, pos=list(map(float, body.pos)),
                           quat=list(map(float, body.quat)), joint=body.joints[0].name if body.joints else None,
                           meshes=meshes))
    return bodies


def sample(cycle, data, t):
    """Everything that moves, at one instant."""
    t = min(max(t, 0.0), cycle.duration)       # the cycle begins and ends at rest, so this clips nothing that moves
    q, finger = cycle.joints(t), cycle.finger(t)
    for name, value in zip([*JOINTS, "finger_joint1", "finger_joint2"], [*q, finger, finger]):
        data.qpos[cycle.model.joint(name).qposadr[0]] = value
    mujoco.mj_kinematics(cycle.model, data)
    hand = data.body(TOOL.body)
    turn = hand.xmat.reshape(3, 3)
    tip = hand.xpos + turn @ np.array(TOOL.offset)
    moved_in, moved_out = cycle.advance("in", t), cycle.advance("out", t)
    parts = [[PICK[0], PICK[1] - k * PITCH + moved_in, PICK[2] + PART / 2, 1, 0, 0, 0] for k in range(1, BEFORE + 1)]
    parts += [[PLACE[0], min(PLACE[1] + k * PITCH + moved_out, LAST), PLACE[2] + PART / 2, 1, 0, 0, 0]
              for k in range(1, BEHIND + 1)]
    if t < cycle.grasped:                      # the part that this cycle moves
        mine = [PICK[0], PICK[1], PICK[2] + PART / 2, 1, 0, 0, 0]
    elif t < cycle.released:
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, (turn @ np.diag([1.0, -1.0, -1.0])).ravel())
        mine = [*tip, *quat]
    else:
        mine = [PLACE[0], PLACE[1] + moved_out, PLACE[2] + PART / 2, 1, 0, 0, 0]
    return dict(q=list(map(float, q)), finger=finger, belts=[moved_in, moved_out], tip=list(map(float, tip)),
                parts=[list(map(float, p)) for p in [mine, *parts]])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", action="store_true")
    parser.add_argument("--record", action="store_true")
    options = parser.parse_args()
    if options.requests:
        return write_requests()
    if options.record:
        return record()
    cycle = cell.Cycle()
    checks = json.dumps(cycle.check(), indent=1)
    print(checks)
    (HERE / "checks.json").write_text(checks + "\n")
    data = mujoco.MjData(cycle.model)
    frames = [[sample(cycle, data, (f + shift) / FPS) for shift in (-SHUTTER / 2, 0, SHUTTER / 2)]
              for f in range(cycle.frames)]
    fine = np.linspace(0, cycle.duration, 1201)
    motion = dict(
        fps=FPS, shutter=SHUTTER, duration=cycle.duration, joints=JOINTS,
        part=PART, pitch=PITCH, pick=PICK, place=PLACE, robot=robot(), frames=frames,
        path=[sample(cycle, data, t)["tip"] for t in fine], path_t=list(map(float, fine)),
        speed=cycle.arm.sample(fine)[1].tolist(), speed_limit=list(cell.ARM.velocity),
        events=dict(begin=cycle.arm.begin, grasped=cycle.grasped, released=cycle.released))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "motion.json").write_text(json.dumps(motion))
    print(f"{cycle.frames} frames, {cycle.duration} s")


if __name__ == "__main__":
    main()
