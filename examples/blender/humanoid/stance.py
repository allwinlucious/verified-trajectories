"""What MuJoCo says about the poses along the planned motion: does the robot stand, and does it touch anything?

Fifty instants a second. The robot's shapes are its model's collision shapes, mostly convex hulls of the meshes. The hands
are hulls towards the furniture, and hands and wrists are taken point by point towards the crates, because the fingers
reach round a crate's corner. Furniture and crates are boxes. Only positions are looked at: nothing here computes a force, and nothing is simulated.
"""
from itertools import combinations

import mujoco
import numpy as np
from cell import BELTS, CRATE, GRIP, HANDS, MASS, MODEL, SCALE, TURN, Robot, about

from blender.furniture import boxes

RATE = 50
FAR = 0.3                                      # distances beyond this are not looked at [m]
BALANCE, GAP, SLIP, REST = 0.03, 0.01, 0.002, 1e-5     # what is asked for [m]
MESH, BOX, BALL = mujoco.mjtGeom.mjGEOM_MESH, mujoco.mjtGeom.mjGEOM_BOX, mujoco.mjtGeom.mjGEOM_SPHERE


def turned(angle):
    return [np.cos(angle / 2), 0, 0, np.sin(angle / 2)]


def world(axis, crates):
    """The robot with its hands as solid shapes, the furniture, and crates to put anywhere."""
    spec = mujoco.MjSpec.from_file(str(MODEL))
    for hand in HANDS:
        body = spec.body(hand.body)
        for g in [g for g in body.geoms if g.meshname.endswith("rubber_hand")]:
            body.add_geom(type=MESH, meshname=g.meshname, pos=g.pos, quat=g.quat, group=3, density=0)
    for belt, x in zip(BELTS, axis):
        a, b = sorted((belt.inner * belt.side, belt.reach * belt.side))
        surface = "surface", (belt.x - belt.half, a, belt.top - 0.04), (belt.x + belt.half, b, belt.top), "", 0
        for kind, some in (("surface", [surface]), ("furniture", boxes(belt))):
            body = spec.worldbody.add_body(name=f"{belt.name} {kind}", pos=[x, 0, 0],
                                           quat=turned(belt.side * (TURN - np.pi / 2)))
            for _, low, high, _, _ in some:
                low, high = SCALE * np.array(low), SCALE * np.array(high)
                body.add_geom(type=BOX, pos=(low + high) / 2, size=np.abs(high - low) / 2)
    for k in range(crates):
        spec.worldbody.add_body(name=f"crate {k}", mocap=True).add_geom(type=BOX, size=np.array(CRATE) / 2)
    return Robot(spec.compile())


def hand_points(m, name):
    """The points of the visible meshes of a hand or a wrist, in the frame of its body."""
    points = []
    for g in range(m.ngeom):
        if m.body(m.geom_bodyid[g]).name == name and m.geom_group[g] == 2:
            i, turn = m.geom_dataid[g], np.empty(9)
            mujoco.mju_quat2Mat(turn, m.geom_quat[g])
            mesh = m.mesh_vert[m.mesh_vertadr[i]:m.mesh_vertadr[i] + m.mesh_vertnum[i]]
            points.append(mesh @ turn.reshape(3, 3).T + m.geom_pos[g])
    return np.vstack(points)


def check(cycle):
    """Looks at the whole cycle and raises if the robot does not stand, loses its grip or touches anything else."""
    # Nothing jumps when the hands close and open: they hold the crate where it stands on the belt.
    for k, at in enumerate((cycle.grasped, cycle.released)):
        jump = np.linalg.norm(cycle.between(cycle.robot.put(cycle.joints(at)))[0] - cycle.robot.spot(k))
        if jump > REST:                        # the model's two shoulders differ by this much
            raise AssertionError(f"the crate jumps by {jump} m")

    count = len(cycle.crates(0.0, cycle.robot.data))
    robot = world(cycle.robot.axis, count)
    m, d = robot.model, robot.data
    owner = [m.body(m.geom_bodyid[g]).name for g in range(m.ngeom)]
    furniture, surfaces = ([g for g in range(m.ngeom) if owner[g].endswith(kind)] for kind in ("furniture", "surface"))
    crates = [owner.index(f"crate {k}") for k in range(count)]
    body = [g for g in range(m.ngeom) if m.geom_group[g] == 3 and m.geom_type[g] != BALL]
    soles = [g for g in range(m.ngeom) if owner[g].endswith("ankle_roll_link") and m.geom_type[g] == BALL]
    own = sorted({b for b in range(1, m.nbody) if m.body_rootid[b] == m.body("pelvis").id})
    hands = {name: hand_points(m, name) for hand in HANDS for name in (hand.body, hand.body.replace("yaw", "pitch"))}

    def close(a, b):                           # the same part, or one of the two before it on the limb: always touching
        a, b = m.geom_bodyid[a], m.geom_bodyid[b]
        return a in (b, m.body_parentid[b], m.body_parentid[m.body_parentid[b]])
    pairs = [(a, b) for a, b in combinations(body, 2) if not close(a, b) and not close(b, a)]
    least = {}

    def nearest(kind, some):
        for a, b in some:
            gap = mujoco.mj_geomDistance(m, d, a, b, FAR, None)
            if gap < least.get(kind, (np.inf,))[0]:
                least[kind] = (gap, f"{owner[a]} and {owner[b]}, {t:.2f} s")

    balance, inside, slip, moved, begin = np.inf, 0.0, 0.0, 0.0, None
    times = np.append(np.arange(0, cycle.duration, 1 / RATE), cycle.duration)
    for t in times:
        robot.put(cycle.joints(t))
        places = cycle.crates(t, d)
        for k, (middle, turn) in enumerate(places):
            d.mocap_pos[k], d.mocap_quat[k] = middle, turned(turn)
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        held = cycle.grasped <= t < cycle.released
        nearest("robot and itself", pairs)
        nearest("robot and furniture", [(a, b) for a in body for b in furniture + surfaces])
        nearest("robot without hands and crates", [(a, b) for a in body if owner[a] not in hands for b in crates])
        if held:
            nearest("held crate and furniture", [(crates[0], b) for b in furniture])
            nearest("held crate and other crates", [(crates[0], b) for b in crates[1:]])
            nearest("held crate and belt surface", [(crates[0], b) for b in surfaces])
        for name, points in hands.items():     # how deep any point of the hands is inside a crate
            at = d.body(name)
            points = points @ at.xmat.reshape(3, 3).T + at.xpos
            for middle, turn in places:
                out = np.abs((points - middle) @ about(turn)) - np.array(CRATE) / 2
                inside = max(inside, -out.max(axis=1).min())
        if held:                               # how far each hand is from where it took hold
            middle, turn = places[0]
            for hand, mirror in zip(HANDS, (1, -1)):
                slip = max(slip, np.linalg.norm((d.body(hand.body).xpos - middle) @ about(turn) - GRIP * [1, mirror, 1]))
        # the centre of mass, with the crate, above the feet: how far inside a rectangle within the soles' outline
        weight, points = m.body_mass[own], d.xipos[own]
        if held:
            weight, points = np.append(weight, MASS), np.vstack([points, places[0][0]])
        x, y, _ = weight @ points / weight.sum()
        feet = d.geom_xpos[soles]
        across = np.sort(feet[:, 1])           # the heels are narrower than the toes: the second from outside
        balance = min(balance, x - feet[:, 0].min(), feet[:, 0].max() - x, y - across[1], across[-2] - y)
        begin = feet.copy() if begin is None else begin
        moved = max(moved, np.abs(feet - begin).max())
    report = {"instants": len(times), "centre_of_mass_inside_feet_by_m": round(float(balance), 4),
              "feet_move_by_m": float(moved), "hands_slide_on_crate_by_m": round(float(slip), 5),
              "hands_inside_a_crate_by_m": round(float(inside), 5),
              "nearest_m": {k: [round(gap, 4), where] for k, (gap, where) in least.items()}}
    resting = least.pop("held crate and belt surface")[0]      # it leaves one belt and comes to stand on the other
    if (balance < BALANCE or moved > REST or max(slip, inside) > SLIP or resting < -REST
            or min(gap for gap, _ in least.values()) < GAP):
        raise AssertionError(f"the robot does not stand, or touches something: {report}")
    return report
