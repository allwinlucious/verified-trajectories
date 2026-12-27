"""What the planning steps of all loops share: asking the verified binaries, and writing what Blender needs."""
import argparse
import json

import mujoco
import numpy as np

from shared.planner import VerifiedPlanner
from shared.timeline import Timeline

FPS = 25
SHUTTER = 0.5                                  # share of a frame during which the shutter is open


def closed(answers, start, moves, limits, straight=False, planner=VerifiedPlanner):
    """The moves on one clock, for an even number of frames: the rest is one short pause at the end."""
    first = Timeline(planner(answers, straight), start, moves, limits)
    frames = 2 * int(np.ceil((first.duration * FPS + 1) / 2))
    moves[-1].hold += frames / FPS - first.duration
    return frames, Timeline(planner(answers, straight), start, moves, limits)


def one(trajectory, t, before, after):
    """The position of a single joint `t` seconds after its only motion began."""
    if t <= 0:
        return before
    return after if t >= trajectory.duration else float(trajectory.sample([t])[0, 0, 0])


def shares(timeline, limits, times):
    """The strip under the picture: every joint's speed at each time, as a share of that joint's own limit."""
    speeds = np.abs(timeline.sample(times)[1]) / np.array(limits.velocity)[:, None]
    return np.round(speeds, 6).tolist()


def robot(file):
    """A robot as a tree of bodies, each with its place in its parent, its joint and its visible meshes."""
    spec = mujoco.MjSpec.from_file(str(file))
    files = {mesh.name or mesh.file.rsplit(".", 1)[0]: mesh for mesh in spec.meshes}
    bodies = []
    for body in spec.bodies[1:]:
        meshes = [dict(file=files[g.meshname].file, material=g.material, pos=list(map(float, g.pos)),
                       quat=list(map(float, g.quat)), scale=list(map(float, files[g.meshname].scale)))
                  for g in body.geoms if g.group == 2]
        joint = next((dict(name=j.name, slides=j.type == mujoco.mjtJoint.mjJNT_SLIDE, axis=list(map(float, j.axis)))
                      for j in body.joints if j.type != mujoco.mjtJoint.mjJNT_FREE), None)
        parent = body.parent.name
        bodies.append(dict(name=body.name, parent=None if parent == "world" else parent, pos=list(map(float, body.pos)),
                           quat=list(map(float, body.quat)), joint=joint, meshes=meshes))
    return bodies


def _asked(requests):
    lines = {}
    for program, line in requests():
        if line not in lines.setdefault(program, []):
            lines[program].append(line)
    return lines


def _write_requests(solver, requests):
    solver.mkdir(parents=True, exist_ok=True)
    for old in solver.iterdir():
        old.unlink()
    for program, lines in _asked(requests).items():
        (solver / f"{program}.txt").write_text("".join(f"{i} {line}\n" for i, line in enumerate(lines)))


def _record(solver, requests, answers):
    sums = dict(line.split() for line in (solver / "sha256").read_text().splitlines())
    recorded = {}
    for program, lines in _asked(requests).items():
        rows = [row.split(maxsplit=1) for row in (solver / f"{program}.out").read_text().splitlines()]
        if [i for i, _ in rows] != [str(i) for i in range(len(lines))]:
            raise ValueError(f"{program} did not answer every request exactly once")
        recorded[program] = dict(zip(lines, (answer for _, answer in rows)))
    answers.write_text(json.dumps({"sha256": sums, "answers": recorded}, indent=1) + "\n")


def main(here, out, requests, plan, sample):
    """The command line of every export.py.

    `requests()` lists what to ask the binaries. `plan()` gives the cycle, which has `frames`, `duration` and
    `check()`, and what Blender needs besides the frames. `sample(cycle, t)` is everything that moves at one instant,
    with the point whose path is drawn under "tip".
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--check", action="store_true", help="only plan and check")
    options = parser.parse_args()
    if options.requests:
        return _write_requests(out / "solver", requests)
    if options.record:
        return _record(out / "solver", requests, here / "answers.json")
    cycle, special = plan()
    checks = json.dumps(cycle.check(), indent=1)
    print(checks)
    (here / "checks.json").write_text(checks + "\n")
    if options.check:
        return

    def at(t):                                 # the cycle begins and ends at rest, so this clips nothing that moves
        return sample(cycle, min(max(t, 0.0), cycle.duration))
    frames = [[at((f + shift) / FPS) for shift in (-SHUTTER / 2, 0, SHUTTER / 2)] for f in range(cycle.frames)]
    fine = np.linspace(0, cycle.duration, 1201)
    motion = dict(fps=FPS, shutter=SHUTTER, duration=cycle.duration, frames=frames,
                  path=[at(t)["tip"] for t in fine], path_t=list(map(float, fine)), **special(cycle, fine))
    out.mkdir(parents=True, exist_ok=True)
    (out / "motion.json").write_text(json.dumps(motion))
    print(f"{cycle.frames} frames, {cycle.duration} s")
