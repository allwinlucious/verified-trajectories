"""Step 2, in Blender: build the work cell and save it as build/blender/{light,dark}.blend.

    Blender -b --factory-startup -P examples/blender/scene.py -- build/blender light

Reads build/blender/motion.json (export.py) and the robot's meshes (examples/fetch_models.sh). The robot is a tree of
bodies, and each joint is turned to the planned angle at three instants of every frame. The arm's position is then
compared with MuJoCo's.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from blender import studio  # noqa: E402
from blender.furniture import Belt  # noqa: E402
from blender.studio import MOTION, colour, material  # noqa: E402

PICK, PLACE, PITCH, PART = (MOTION[k] for k in ("pick", "place", "pitch", "part"))
LOGOS = {"link6_1.obj", "link5_1.obj"}          # the maker's logo and lettering on the arm, left out


def arm():
    looks = {
        "white": material("robot white", "#eceef0", Roughness=0.32, Coat_Weight=0.35, Coat_Roughness=0.12),
        "off_white": material("robot grey", "#d5d9dd", Roughness=0.38, Coat_Weight=0.2, Coat_Roughness=0.2),
        "black": material("robot black", "#1c1e21", Roughness=0.45),
        "light_blue": material("robot ring", "#2f81f7", Roughness=0.3),
        "green": material("robot light", "#3fb950", Emission_Color=colour("#3fb950"), Emission_Strength=1.0),
    }
    joints = MOTION["joints"]
    made = studio.robot(studio.ROOT / "build" / "menagerie" / "franka_emika_panda" / "assets", looks,
                        lambda s, name: s["q"][joints.index(name)] if name in joints else s["finger"], LOGOS)
    studio.check_robot([(made["hand"], (0, 0, 0.1034), lambda s: s["tip"])])


def path():
    """The fingertips' path from the pick to the place, which they follow once each way."""
    times, points = np.array(MOTION["path_t"]), np.array(MOTION["path"])
    begin = MOTION["events"]["begin"]
    chosen = points[(times >= begin[1]) & (times <= MOTION["events"]["released"])]
    line = chosen[studio.spaced(chosen, 0.003)]
    near = np.linalg.norm(line[:, None] - points[None], axis=2) < 0.004
    split = begin[4] - 0.2                     # the way there, and the way back
    passes = [np.array([np.mean(times[row & half]) if (row & half).any() else np.mean(times[row]) for row in near])
              for half in (times < split, times >= split)]
    # over the pick the tool goes down before it comes up: two passes, both before the turn
    down = points[:, 1] < PICK[1] + 0.004
    for i, p in enumerate(line):
        if p[1] < PICK[1] + 0.004:
            visits = times[near[i] & down]
            middle = MOTION["events"]["grasped"]
            for k, group in enumerate((visits[visits < middle], visits[(visits >= middle) & (visits < split)])):
                passes[k][i] = group.mean() if len(group) else visits.mean()
    studio.path(line, passes)


studio.begin()
looks = studio.furniture_looks()
arm()
studio.conveyor(Belt("first", -1, PICK[0], PICK[2], PICK[1], ribs=PITCH / 14), 0, looks)
studio.conveyor(Belt("second", 1, PLACE[0], PLACE[2], PLACE[1], ribs=PITCH / 14), 1, looks)
studio.carried(studio.block(PART, material("anodised", "#f0702a", Metallic=0.85, Roughness=0.3), looks["black"]))
path()
studio.stage((-0.17, -0.93), (0.56, 0.93))
studio.finish([(x, y, z) for x in (-0.17, 0.56) for y in (-0.93, 0.93) for z in (-0.03, 0.0)]
              + [(x, y, 0.80) for x in (-0.1, 0.2) for y in (-0.12, 0.12)])           # the arm's elbow
