"""Limits for a move from the motors' torque limit, and the check of a planned move: demo.py makes a `Move` of each
move, takes its limits from `quickest_limits`, and has `check` pass the planned motion.

A move is q(s) = q0 + s d with d = q1 - q0, and the torque of a motor is m(s) s'' + c(s) s'^2 + g(s). `terms` computes
m, c and g by virtual work, without Pinocchio. `slopes` bounds |dm/ds|, |dc/ds| and |dg/ds| on a piece of the move from
the lengths of the robot's parts, so values at samples and these bounds hold for every s. Rounding in binary64 is not
bounded: this is a calculation with margins, not a proof.
"""
import numpy as np

from delta.robot import (ARM, ARM_MASS, DOWN, GRAVITY, PLATFORM_MASS, ROD, RODS_MASS, ROTOR, elbows, forward)

PIECES = 2000                                    # of a move; the middle of each is sampled
STEP = 1e-5                                      # between the samples in time of a planned move, at most [s]
ARM_INERTIA = ARM_MASS * ARM**2 / 3 + ROTOR


def points(load):
    """Point masses that move as the rods and the platform do: (arm, share of the elbow, share of the platform, mass).
    A thin rod moves like a sixth of its mass at each end and two thirds in the middle."""
    for i in range(3):
        for share, mass in ((0, 1), (0.5, 4), (1, 1)):
            yield i, 1 - share, share, mass * RODS_MASS / 6
    yield 0, 0, 1, PLATFORM_MASS + load


def terms(q0, d, s, load):
    """m, c and g of the three motors at s, by virtual work."""
    q = q0 + s * d
    cos, sin = np.cos(q), np.sin(q)
    out = elbows(np.zeros(3))
    out /= np.linalg.norm(out, axis=1)[:, None]
    along = ARM * (-sin[:, None] * out + cos[:, None] * DOWN)          # d(elbow)/dq
    bend = ARM * (-cos[:, None] * out - sin[:, None] * DOWN)           # d^2(elbow)/dq^2
    rods = forward(q) - elbows(q)
    jacobian = np.linalg.solve(rods, np.diag((rods * along).sum(1)))   # d(platform)/dq: each rod keeps its length
    e1, e2 = d[:, None] * along, (d * d)[:, None] * bend
    p1 = jacobian @ d
    p2 = np.linalg.solve(rods, (rods * e2).sum(1) - ((p1 - e1)**2).sum(1))
    m, c = ARM_INERTIA * d, np.zeros(3)
    g = -ARM_MASS * GRAVITY * ARM / 2 * cos
    for i, elbow, platform, mass in points(load):
        virtual = platform * jacobian                   # d(point)/dq, a column for each motor
        virtual[:, i] += elbow * along[i]
        m += mass * (elbow * e1[i] + platform * p1) @ virtual
        c += mass * (elbow * e2[i] + platform * p2) @ virtual
        g -= mass * GRAVITY * DOWN @ virtual
    return m, c, g


def slopes(q0, d, s, half, load):
    """For s - half .. s + half: bounds on |dm/ds|, |dc/ds|, |dg/ds| of the motors, and on the platform's |dp/ds|.

    The platform p and the elbows e_i satisfy |p - e_i| = ROD. With the matrix A of the rods p - e_i and its smallest
    singular value `least`, each derivative of that equation gives |p'|, |p''|, |p'''| <= |right hand side| / least.
    """
    q = q0 + s * d
    start = np.linalg.svd(forward(q) - elbows(q), compute_uv=False)[-1]
    e1, e2, e3 = (ARM * np.abs(d)**k for k in (1, 2, 3))
    # While least >= start / 2 the rods turn at most this fast, so within `half` least cannot fall below start / 2.
    fall = half * np.linalg.norm(ROD * np.linalg.norm(e1) / (start / 2) + e1)
    assert fall <= start / 2, "too close to a singular pose for this spacing"
    least = start - fall
    p1 = ROD * np.linalg.norm(e1) / least
    w1 = p1 + e1                                       # how fast each rod's vector can change
    p2 = np.linalg.norm(ROD * e2 + w1**2) / least
    w2 = p2 + e2
    p3 = np.linalg.norm(ROD * e3 + 3 * w1 * w2) / least
    jacobian = np.full(3, ROD * ARM / least)                                  # |dp/dq_j|
    turn = (ARM * w1 + ROD * ARM * np.abs(d) + np.linalg.norm(w1) * jacobian) / least      # |d/ds dp/dq_j|
    m, c, g = np.zeros(3), np.zeros(3), ARM_MASS * GRAVITY * ARM / 2 * np.abs(d)
    for i, elbow, platform, mass in points(load):
        x1 = elbow * e1[i] + platform * p1             # |x'|, |x''|, |x'''| of the point
        x2 = elbow * e2[i] + platform * p2
        x3 = elbow * e3[i] + platform * p3
        virtual, change = platform * jacobian, platform * turn
        virtual[i] += elbow * ARM
        change[i] += elbow * ARM * abs(d[i])
        m += mass * (x2 * virtual + x1 * change)
        c += mass * (x3 * virtual + x2 * change)
        g += mass * GRAVITY * change
    return m, c, g, p1


class Move:
    """m, c and g of one move at the middle of each piece, and the margins that make them hold on the whole piece."""

    def __init__(self, q0, q1, load):
        self.q0, self.d, self.load = q0, q1 - q0, load
        self.s = (np.arange(PIECES) + 0.5) / PIECES
        self.half = 0.5 / PIECES
        self.m, self.c, self.g = np.moveaxis(np.array([terms(q0, self.d, s, load) for s in self.s]), 1, 0)
        bounds = [slopes(q0, self.d, s, self.half, load) for s in self.s]
        self.dm, self.dc, self.dg = (np.array([b[k] for b in bounds]) for k in range(3))
        self.platform_speed = max(b[3] for b in bounds)                   # per unit of s
        self.m_most = np.abs(self.m) + self.half * self.dm
        self.c_most = np.abs(self.c) + self.half * self.dc

    def acceleration(self, speed, torque):
        """The largest |s''| with which every motor stays within `torque` at every s and every |s'| <= speed.
        Below 0 if there is none. It is the same for speeding up and for braking."""
        square = speed**2
        rest = np.maximum(np.abs(self.g) + self.half * self.dg,
                          np.abs(self.g + self.c * square) + self.half * (self.dg + square * self.dc))
        return float(((torque - rest) / self.m_most).min())

    def change(self, speed, acceleration, jerk):
        """A bound on |d torque / dt| of each motor, anywhere on the move, while the first three derivatives of s stay
        within these: a speed and an acceleration for each time, and one jerk."""
        dm, m, dc, c, dg = (x.max(axis=0) for x in (self.dm, self.m_most, self.dc, self.c_most, self.dg))
        speed, acceleration = speed[:, None], acceleration[:, None]
        return dm * speed * acceleration + m * jerk + dc * speed**3 + 2 * c * speed * acceleration + dg * speed


def check(move, motion, model, torque, step=STEP):
    """The torques of a planned s(t) with the model, at samples at most `step` apart, and a bound for every moment:
    no time is further than half a step from a sample. Raises if the bound passes `torque`.
    Returns (times, torques, bound of each motor)."""
    times = np.linspace(0, motion.duration, int(np.ceil(motion.duration / step)) + 1)
    s, ds, dds, _ = motion.sample(times)
    assert -1e-12 <= s.min() and s.max() <= 1 + 1e-12, "s leaves the move"
    torques = np.array([model.torques(move.q0 + a * move.d, b * move.d, c * move.d) for a, b, c in zip(s, ds, dds)])
    speed, acceleration, jerk = map(float, motion.peaks())                # exact, between samples too
    gap = (times[1] - times[0]) / 2
    near_speed = np.minimum(speed, np.abs(ds) + gap * acceleration)       # within half a step of each sample
    near_acceleration = np.minimum(acceleration, np.abs(dds) + gap * jerk)
    bound = (np.abs(torques) + gap * move.change(near_speed, near_acceleration, jerk)).max(axis=0)
    if bound.max() > torque:
        raise AssertionError(f"a motor may need {bound.max():.3f} N m, and its limit is {torque:.3f} N m")
    return times, torques, bound


def round_down_to_4_digits(x):
    """So that the planner's request is the same on every machine."""
    step = 10.0 ** (np.floor(np.log10(x)) - 3)
    return float(f"{np.floor(x / step) * step:.4g}")


def quickest_limits(move, torque, speed_limit, jerk_limit):
    """(speed, acceleration, jerk) of s with which every motor stays within `torque`: of 40 speeds up to the motors'
    `speed_limit`, the one with which the move should take the least time."""
    farthest = np.abs(move.d).max()
    jerk = jerk_limit / farthest
    best = None
    for speed in speed_limit / farthest * np.arange(1, 41) / 40:
        acceleration = move.acceleration(speed, torque)
        if acceleration <= 0:
            continue
        # Room for what the check adds between samples. At a smaller |s''| it adds no more than at this one.
        added = STEP / 2 * move.change(np.array([speed]), np.array([acceleration]), jerk)[0]
        acceleration = move.acceleration(speed, torque - added)
        if acceleration <= 0:
            continue
        reached = min(speed, np.sqrt(acceleration))
        duration = 1 / reached + reached / acceleration + acceleration / jerk
        if best is None or duration < best[0]:
            best = duration, speed, acceleration
    if best is None:
        raise AssertionError(f"no speed keeps every motor within {torque:.3f} N m on this move")
    return tuple(map(round_down_to_4_digits, (best[1], best[2], jerk)))
