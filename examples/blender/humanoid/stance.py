"""What MuJoCo says about the poses along the planned motion: does the robot stand, and does it touch anything?

Fifty instants a second. Shapes are the convex hulls of the model's meshes, the boxes of the furniture and the crates
as boxes. Only positions are looked at: nothing here computes a force, and nothing is simulated.
"""
from itertools import combinations

import mujoco
import numpy as np
from cell import BELTS, CRATE, GRIP, HANDS, MASS, MODEL, SCALE, TURN, Robot, about

from blender.furniture import boxes

RATE = 50
FAR = 0.3                                      # distances beyond this are not looked at [m]
LEAST = dict(balance=0.03, gap=0.01, slip=0.002, foot=1e-6, belt=-5e-4)   # what is asked for [m]


def world(axis):
    """The robot with its hands as solid shapes, the furniture, and a crate to put anywhere."""
    spec, mesh, box = mujoco.MjSpec.from_file(str(MODEL)), mujoco.mjtGeom.mjGEOM_MESH, mujoco.mjtGeom.mjGEOM_BOX
    for hand in HANDS:
        body = spec.body(hand.body)
        for g in [g for g in body.geoms if g.meshname.endswith("rubber_hand")]:
            body.add_geom(type=mesh, meshname=g.meshname, pos=g.pos, quat=g.quat, group=3, density=0)
    for belt, x in zip(BELTS, axis):
        turn = belt.side * (TURN - np.pi / 2)
        body = spec.worldbody.add_body(name=belt.name, pos=[x, 0, 0], quat=[np.cos(turn / 2), 0, 0, np.sin(turn / 2)])
        surface = ("surface", (belt.x - belt.half, min(belt.inner * belt.side, belt.reach * belt.side), belt.top - 0.04),
                   (belt.x + belt.half, max(belt.inner * belt.side, belt.reach * belt.side), belt.top), "", 0)
        for name, low, high, _, _ in [*boxes(belt), surface]:
            low, high = SCALE * np.array(low), SCALE * np.array(high)
            body.add_geom(name=f"{belt.name} {name}" if name == "surface" else "", type=box, pos=(low + high) / 2, size=np.abs(high - low) / 2)
    for k in range(2):
        spec.worldbody.add_body(name=f"crate {k}", mocap=True).add_geom(type=box, size=np.array(CRATE) / 2)
    return Robot(spec.compile())


def check(cycle):
    robot = world(cycle.robot.axis)
    m, d = robot.model, robot.data
    owner = [m.body(m.geom_bodyid[g]).name for g in range(m.ngeom)]
    furniture = [g for g in range(m.ngeom) if owner[g] in ("first", "second")]
    surfaces = [m.geom(f"{belt.name} surface").id for belt in BELTS]
    crate, following = (owner.index(f"crate {k}") for k in range(2))
    ball = mujoco.mjtGeom.mjGEOM_SPHERE
    body = [g for g in range(m.ngeom) if m.geom_group[g] == 3 and m.geom_type[g] != ball]
    soles = [g for g in range(m.ngeom) if owner[g].endswith("ankle_roll_link") and m.geom_type[g] == ball]
    parts = [b for b in range(1, m.nbody) if m.body(b).name not in ("first", "second", "crate 0", "crate 1")]

    def above(b):                              # the body itself and the two before it on the limb
        return {b, m.body_parentid[b], m.body_parentid[m.body_parentid[b]]}
    pairs = [(a, b) for a, b in combinations(body, 2)
             if m.geom_bodyid[a] not in above(m.geom_bodyid[b]) and m.geom_bodyid[b] not in above(m.geom_bodyid[a])]
    arms = [g for g in body if "wrist" in owner[g]]
    others = [g for g in body if g not in arms]
    shapes = {}                                # of each hand and wrist: its vertices, for how they touch the crate
    for g in range(m.ngeom):
        if owner[g] in [hand.body for hand in HANDS] and m.geom_group[g] == 2:
            i, turn = m.geom_dataid[g], np.empty(9)
            mujoco.mju_quat2Mat(turn, m.geom_quat[g])
            points = m.mesh_vert[m.mesh_vertadr[i]:m.mesh_vertadr[i] + m.mesh_vertnum[i]]
            shapes.setdefault(owner[g], []).append(points @ turn.reshape(3, 3).T + m.geom_pos[g])

    def nearest(kind, some):
        for a, b in some:
            gap = mujoco.mj_geomDistance(m, d, a, b, FAR, None)
            if gap < least[kind][0]:
                least[kind] = (gap, f"{owner[a]} and {owner[b]}, {t:.2f} s")

    least = {k: (FAR, "") for k in ("robot and itself", "robot and furniture", "held crate and robot", "hands and next crate",
                                    "held crate and furniture", "held crate and belt")}
    # the held crate is where the belts hand it over: nothing jumps when the hands close and open
    for k, at in enumerate((cycle.grasped, cycle.released)):
        jump = np.linalg.norm(cycle.between(robot.put(cycle.joints(at)))[0] - robot.spot(k))
        if jump > 1e-5:                        # the model's two shoulders differ by this much
            raise AssertionError(f"the crate jumps by {jump} m")
    balance, deepest, slip, moved, begin = np.inf, 0.0, 0.0, 0.0, None
    for t in np.append(np.arange(0, cycle.duration, 1 / RATE), cycle.duration):
        robot.put(cycle.joints(t))
        crates = cycle.crates(t, d)
        for k in range(2):
            middle, turn = crates[k if t < cycle.released else 3 * k]   # the moved one, and its neighbour on the belt
            d.mocap_pos[k], d.mocap_quat[k] = middle, [np.cos(turn / 2), 0, 0, np.sin(turn / 2)]
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        held = cycle.grasped <= t < cycle.released
        nearest("robot and itself", pairs)
        nearest("robot and furniture", [(a, b) for a in body for b in furniture])
        nearest("held crate and robot", [(crate, b) for b in others])
        nearest("hands and next crate", [(a, following) for a in arms])
        middle, turn = crates[0]
        if held:                               # it leaves one belt and comes to stand on the other
            nearest("held crate and furniture", [(crate, b) for b in furniture if b not in surfaces])
            nearest("held crate and belt", [(crate, b) for b in surfaces])
        # the centre of mass above the feet: its distance to the edge of a rectangle inside the outline of both soles
        weight, points = m.body_mass[parts], d.xipos[parts]
        if held:
            weight, points = np.append(weight, MASS), np.vstack([points, middle])
        x, y, _ = weight @ points / weight.sum()
        feet = d.geom_xpos[soles]
        across = np.sort(feet[:, 1])           # the heels are narrower than the toes: the second from outside
        balance = min(balance, x - feet[:, 0].min(), feet[:, 0].max() - x, y - across[1], across[-2] - y)
        begin = feet.copy() if begin is None else begin
        moved = max(moved, np.abs(feet - begin).max())
        if held:                               # how deep a hand is in the crate, and how much it slides along it
            for hand, mirror in zip(HANDS, (1, -1)):
                pose = d.body(hand.body)
                wanted = GRIP * [1, mirror, 1]
                slip = max(slip, np.linalg.norm(about(turn).T @ (pose.xpos - middle) - wanted))
                points = np.vstack(shapes[hand.body]) @ pose.xmat.reshape(3, 3).T + pose.xpos
                away = np.abs((points - middle) @ about(turn)) - np.array(CRATE) / 2
                deepest = max(deepest, -away.max(axis=1).min())
    report = {"instants": len(np.arange(0, cycle.duration, 1 / RATE)) + 1,
              "centre_of_mass_inside_feet_by_m": round(float(balance), 4), "feet_move_by_m": float(moved),
              "hand_slides_on_crate_by_m": round(float(slip), 5), "hand_inside_crate_by_m": round(float(deepest), 5),
              "nearest_m": {k: [round(gap, 4), where] for k, (gap, where) in least.items()}}
    if (balance < LEAST["balance"] or moved > LEAST["foot"] or max(slip, deepest) > LEAST["slip"]
            or least["held crate and belt"][0] < LEAST["belt"]
            or min(gap for k, (gap, _) in least.items() if k != "held crate and belt") < LEAST["gap"]):
        raise AssertionError(f"the robot does not stand, or touches something: {report}")
    return report
