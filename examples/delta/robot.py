"""The delta robot: its numbers, its kinematics, and its torques from a Pinocchio model with the three loops closed.

It gives demo.py the motors' speed, torque and jerk limits, the payload, `forward` and `inverse` between motor angles and
platform, and `Model.torques`. The lengths are those of the model irb360 that the clip draws; the masses, inertias and
limits are made up for this demo. The shoulder axes are at z = 0 and the platform hangs below them. Motor angle q is the angle of an upper arm below the horizontal.
"""
import numpy as np
import pinocchio as pin

BASE, PLATFORM = 0.20, 0.045             # radius of the shoulder axes and of the rods' ends on the platform [m]
ARM, ROD = 0.35, 0.80                    # length of an upper arm and of the rods [m]
ARM_MASS, RODS_MASS = 1.0, 0.24          # one upper arm; the two parallel rods of one arm together [kg]
PLATFORM_MASS, PAYLOAD = 0.5, 1.0        # [kg]
ROTOR = 0.05                             # motor and gear as inertia at the arm's axis [kg m^2]
TORQUE, SPEED, JERK = 80.0, 12.0, 20000  # each motor at the arm's axis: N m, rad/s, rad/s^3
GRAVITY = 9.81

ANGLES = 2 * np.pi * np.arange(3) / 3
OUT = np.stack([np.cos(ANGLES), np.sin(ANGLES), 0 * ANGLES], 1)   # from the middle towards each shoulder
DOWN = np.array([0.0, 0.0, -1.0])


def elbows(q):
    """The elbows, each shifted by the platform's radius: the platform is at distance ROD from all three."""
    return (BASE - PLATFORM + ARM * np.cos(q))[:, None] * OUT + (ARM * np.sin(q))[:, None] * DOWN


def forward(q):
    """The platform's position: the lower of the two points at distance ROD from the three shifted elbows."""
    a, b, c = elbows(q)
    x = (b - a) / np.linalg.norm(b - a)
    across = c - a - (x @ (c - a)) * x
    y = across / np.linalg.norm(across)
    d, i, j = np.linalg.norm(b - a), x @ (c - a), y @ (c - a)
    u = d / 2
    v = (i * i + j * j - 2 * i * u) / (2 * j)
    normal = np.cross(x, y)
    normal = normal if normal[2] < 0 else -normal
    return a + u * x + v * y + np.sqrt(ROD**2 - u * u - v * v) * normal


def inverse(p):
    """The motor angles that hold the platform at p, with the elbows outwards."""
    x = OUT @ p - (BASE - PLATFORM)                  # outwards from the shoulder
    z = -p[2]                                        # below the shoulder
    side = p @ p - (OUT @ p)**2 - z * z              # across the arm's plane, squared
    reach = (x * x + z * z + side + ARM**2 - ROD**2) / (2 * ARM)
    return np.arctan2(z, x) - np.arccos(reach / np.hypot(x, z))


def _inertia(mass, length, extra=0.0):
    """A thin uniform rod along x, from its joint."""
    across = mass * length**2 / 12
    return pin.Inertia(mass, np.array([length / 2, 0, 0]), np.diag([0, across + extra, across]))


class Model:
    """A tree of three arms with their rods and a free platform; the loops are closed where the rods meet it.

    The two rods of an arm are parallel and move alike, so one rod of their joint mass stands for both.
    """

    def __init__(self, load=0.0):
        self.model = model = pin.Model()
        self.ends = []                                   # frame pairs that have to coincide
        rod_ends = []
        for i, angle in enumerate(ANGLES):
            turn = pin.utils.rpyToMatrix(0, 0, angle)
            shoulder = model.addJoint(0, pin.JointModelRY(), pin.SE3(turn, BASE * OUT[i]), f"motor{i}")
            model.appendBodyToJoint(shoulder, _inertia(ARM_MASS, ARM, ROTOR), pin.SE3.Identity())
            elbow = model.addJoint(shoulder, pin.JointModelRY(), pin.SE3(np.eye(3), np.array([ARM, 0, 0])), f"down{i}")
            rod = model.addJoint(elbow, pin.JointModelRZ(), pin.SE3.Identity(), f"side{i}")
            model.appendBodyToJoint(rod, _inertia(RODS_MASS, ROD), pin.SE3.Identity())
            rod_ends.append(self._frame(rod, np.array([ROD, 0, 0]), f"rod end {i}"))
        platform = model.addJoint(0, pin.JointModelTranslation(), pin.SE3.Identity(), "platform")
        model.appendBodyToJoint(platform, pin.Inertia(PLATFORM_MASS + load, np.zeros(3), np.zeros((3, 3))),
                                pin.SE3.Identity())
        for i in range(3):
            self.ends.append((rod_ends[i], self._frame(platform, PLATFORM * OUT[i], f"platform {i}")))
        model.gravity.linear = GRAVITY * DOWN
        self.data = model.createData()
        self.motors, self.passive = [0, 3, 6], [1, 2, 4, 5, 7, 8, 9, 10, 11]

    def _frame(self, joint, at, name):
        return self.model.addFrame(pin.Frame(name, joint, 0, pin.SE3(np.eye(3), at), pin.FrameType.OP_FRAME))

    def pose(self, q):
        """All twelve joint positions at the motor angles q."""
        p = forward(q)
        full = np.zeros(12)
        for i, angle in enumerate(ANGLES):
            turn = pin.utils.rpyToMatrix(0, 0, angle)
            elbow = BASE * OUT[i] + turn @ (ARM * np.array([np.cos(q[i]), 0, -np.sin(q[i])]))
            x, y, z = turn.T @ (p + PLATFORM * OUT[i] - elbow) / ROD
            full[3 * i:3 * i + 3] = q[i], np.arctan2(-z, x) - q[i], np.arcsin(y)
        full[9:] = p
        return full

    def _each(self, read):
        return np.concatenate([read(rod) - read(platform) for rod, platform in self.ends])

    def torques(self, q, dq, ddq):
        """The three motor torques for the motor angles, speeds and accelerations: inverse dynamics of the closed chain."""
        model, data, world = self.model, self.data, pin.ReferenceFrame.LOCAL_WORLD_ALIGNED
        full = self.pose(q)
        pin.computeJointJacobians(model, data, full)
        pin.updateFramePlacements(model, data)
        jacobian = self._each(lambda frame: pin.getFrameJacobian(model, data, frame, world)[:3].copy()).reshape(9, 12)
        passive, motors = jacobian[:, self.passive], jacobian[:, self.motors]
        v, a = np.zeros(12), np.zeros(12)
        v[self.motors], v[self.passive] = dq, -np.linalg.solve(passive, motors @ dq)
        a[self.motors] = ddq
        pin.forwardKinematics(model, data, full, v, a)     # the loops' acceleration with the passive joints held
        drift = self._each(lambda frame: pin.getFrameClassicalAcceleration(model, data, frame, world).linear.copy())
        a[self.passive] = -np.linalg.solve(passive, drift)
        tree = pin.rnea(model, data, full, v, a)
        loop = np.linalg.solve(passive.T, tree[self.passive])         # the forces that close the loops
        return tree[self.motors] - motors.T @ loop
