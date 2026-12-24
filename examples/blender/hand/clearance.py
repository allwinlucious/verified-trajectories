"""Does the hand touch itself? MuJoCo measures the distances between its parts along the planned motion, 200 times a second.

The shapes are the model's own collision shapes: capsules for the fingers, boxes for the palm, convex hulls for the
fingertips. scene.py looks at the meshes that are drawn. Only positions are looked at: nothing is simulated.
"""
from itertools import combinations

import mujoco
import numpy as np
from cell import DRIVES, MODEL

RATE = 200
GAP = 0.001                                    # what is asked for [m]
FAR = 0.05                                     # distances beyond this are not looked at [m]


def ranges():
    """The range of each drive: the model's, and for a shared drive that of its tendon's motor."""
    m = mujoco.MjModel.from_xml_path(str(MODEL))
    return [tuple(m.actuator(f"rh_A_{name}").ctrlrange) for name in DRIVES]


def kind(name):
    return {"th": "thumb", "ff": "finger", "mf": "finger", "rf": "finger", "lf": "finger"}.get(name[3:5], "palm")


def check(cycle):
    """The smallest distance between fingers, thumb and palm. Raises if any is below GAP."""
    m = mujoco.MjModel.from_xml_path(str(MODEL))
    d = mujoco.MjData(m)
    shapes = [g for g in range(m.ngeom) if m.geom_group[g] == 3]
    names = {g: m.body(m.geom_bodyid[g]).name for g in shapes}

    def close(a, b):                           # the same part, or one of the two before it: these always touch
        a, b = m.geom_bodyid[a], m.geom_bodyid[b]
        return a in (b, m.body_parentid[b], m.body_parentid[m.body_parentid[b]])
    pairs = [(a, b) for a, b in combinations(shapes, 2) if not close(a, b) and not close(b, a)]
    least = {}
    times = np.append(np.arange(0, cycle.duration, 1 / RATE), cycle.duration)
    for t in times:
        for name, angle in cycle.joints(t).items():
            low, high = m.joint(name).range
            if not low - 1e-9 <= angle <= high + 1e-9:
                raise AssertionError(f"{name} leaves its range at {t:.3f} s: {angle}")
            d.joint(name).qpos = angle
        mujoco.mj_kinematics(m, d)
        for a, b in pairs:
            gap = mujoco.mj_geomDistance(m, d, a, b, FAR, None)
            between = " and ".join(sorted((kind(names[a]), kind(names[b]))))
            if gap < least.get(between, (np.inf,))[0]:
                least[between] = gap, f"{names[a]} and {names[b]}, {t:.2f} s"
    report = {"instants": len(times), "pairs": len(pairs),
              "nearest_m": {k: [round(gap, 5), where] for k, (gap, where) in least.items()}}
    if min(gap for gap, _ in least.values()) < GAP:
        raise AssertionError(f"the hand touches itself: {report}")
    return report
