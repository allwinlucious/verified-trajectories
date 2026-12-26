"""The one place where demos get trajectories from: `plan(start, target, limits) -> Trajectory`.

Two planners implement it today:

- `VerifiedPlanner`: answered by this repository's verified binaries. One joint between any states
  (rattle/position_jerk and rattle/position_jerk_general), several joints from rest to rest (rattle/multi_axis), or
  several joints between any velocities (rattle/moving_axes_general).
- `RuckigPlanner`: any number of joints between any states, planned and synchronised by Ruckig through its public
  Python API. Not verified code.

This file is ordinary Python. The proofs cover the solver functions inside the binaries, not the text that goes in
and out of them, nor the sampling below.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Protocol

import numpy as np

@dataclass(frozen=True)
class State:
    """Position and velocity of every joint. Acceleration is zero at every start and target in these demos."""
    position: tuple[float, ...]
    velocity: tuple[float, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "position", tuple(map(float, self.position)))
        object.__setattr__(self, "velocity", tuple(map(float, self.velocity)) or (0.0,) * len(self.position))


@dataclass(frozen=True)
class Limits:
    """Symmetric limits of every joint."""
    velocity: tuple[float, ...]
    acceleration: tuple[float, ...]
    jerk: tuple[float, ...]

    def __post_init__(self):
        for name in ("velocity", "acceleration", "jerk"):
            object.__setattr__(self, name, tuple(map(float, getattr(self, name))))


@dataclass
class JointMotion:
    """One joint: a start state and phases of constant jerk, `(duration, jerk)`.

    The state at each phase boundary is computed exactly (rational arithmetic on the returned binary64 numbers).
    Samples are closed-form polynomials from the boundary before them; nothing is integrated step by step.
    """
    position: float
    velocity: float
    phases: list[tuple[float | Fraction, float | Fraction]]
    knots: list[tuple[Fraction, ...]] = field(init=False)  # time, position, velocity, acceleration

    def __post_init__(self):
        t, p, v, a = Fraction(0), Fraction(self.position), Fraction(self.velocity), Fraction(0)
        self.knots = [(t, p, v, a)]
        if not all(d >= 0 for d, _ in self.phases):
            raise ValueError(f"a phase has a negative duration: {[float(d) for d, _ in self.phases]}")
        self.phases = [(d, u) for d, u in self.phases if d > 0]
        for duration, jerk in self.phases:
            s, u = Fraction(duration), Fraction(jerk)
            t, p, v, a = t + s, p + v*s + a*s*s/2 + u*s**3/6, v + a*s + u*s*s/2, a + u*s
            self.knots.append((t, p, v, a))
        self._t, self._p, self._v, self._a = (np.array([float(k[i]) for k in self.knots]) for i in range(4))
        self._j = np.array([float(u) for _, u in self.phases] + [0.0])

    @property
    def duration(self) -> float:
        return float(self.knots[-1][0])

    def sample(self, t):
        """Position, velocity, acceleration and jerk at the times `t`. After the end: the end velocity continues."""
        i = np.clip(np.searchsorted(self._t, t, side="right") - 1, 0, len(self._t) - 1)
        s, p, v, a, u = t - self._t[i], self._p[i], self._v[i], self._a[i], self._j[i]
        return np.array([p + s*(v + s*(a/2 + s*u/6)), v + s*(a + s*u/2), a + s*u, u])

    def peaks(self):
        """Exact largest |velocity|, |acceleration| and |jerk| over the whole motion, between samples too."""
        speeds, accelerations = [abs(k[2]) for k in self.knots], [abs(k[3]) for k in self.knots]
        for (duration, jerk), (_, _, v, a) in zip(self.phases, self.knots):
            if jerk and 0 < -a / Fraction(jerk) < Fraction(duration):  # velocity turns where acceleration is zero
                speeds.append(abs(v - a*a / (2*Fraction(jerk))))
        return max(speeds), max(accelerations), max((abs(Fraction(u)) for _, u in self.phases), default=Fraction(0))


def mixed(low, high, weight):
    """The phases of `1 - weight` times the first motion plus `weight` times the second, both of the same duration."""
    ends = []
    for phases in (low, high):
        t, rows = Fraction(0), []
        for duration, jerk in phases:
            if duration < 0:
                raise ValueError(f"a phase has a negative duration: {float(duration)}")
            t += Fraction(duration)
            rows.append((t, Fraction(jerk)))
        ends.append(rows)
    if ends[0][-1][0] != ends[1][-1][0]:
        raise ValueError("the two motions take different times")
    out, last = [], Fraction(0)
    for t in sorted({t for rows in ends for t, _ in rows} - {Fraction(0)}):
        a, b = (next(jerk for end, jerk in rows if end >= t) for rows in ends)
        out.append((t - last, a + Fraction(weight) * (b - a)))
        last = t
    return out


@dataclass
class Trajectory:
    joints: list[JointMotion]

    @property
    def duration(self) -> float:
        return max(j.duration for j in self.joints)

    def sample(self, t):
        """Array [position|velocity|acceleration|jerk, joint, time]."""
        return np.stack([j.sample(np.asarray(t, float)) for j in self.joints], axis=1)


class Planner(Protocol):
    name: str
    verified: bool
    caption: str   # shown on every GIF

    def plan(self, start: State, target: State, limits: Limits) -> Trajectory: ...


class VerifiedPlanner:
    """By the verified binaries: one joint or several joints, between any velocities.

    Several joints from rest to rest are rattle/multi_axis (spec/multi-axis-rest.md). With `straight` they stay on a
    straight line in joint space; otherwise each takes its own path and they arrive together, to within rounding.
    Several joints that start or end moving are rattle/moving_axes_general (spec/fixed-duration-general.md): all take
    exactly the same time.

    The binaries only run on x86-64 Linux, so run.sh runs them in the `rattle` service, and this class reads their
    answers from a file. `request` is the exact line sent to a binary; a missing answer is an error, never a guess.
    """
    name = "verified one-joint binaries"
    verified = True
    caption = "Planned by this repository's verified one-joint binaries. Playback and plots are ordinary code."

    def __init__(self, answers: Path, straight: bool = False):
        self.path = answers
        self.straight = straight
        self.answers = json.loads(answers.read_text())["answers"] if answers.exists() else {}

    def request(self, start: State, target: State, limits: Limits) -> tuple[str, str, int]:
        """(program, input line without its id, sign). position_jerk takes distances >= 0; sign mirrors its answer."""
        joints = len(start.position)
        if joints > 1:
            if any(start.velocity) or any(target.velocity):
                if self.straight:
                    raise NotImplementedError("a straight line in joint space is only planned from rest to rest")
                numbers = [x for q in zip(start.position, target.position, start.velocity, target.velocity,
                                          limits.velocity, limits.acceleration, limits.jerk, strict=True)
                           for x in (q[1] - q[0], q[2], 0.0, q[3], 0.0, *q[4:])]
                return "moving_axes_general", f"movinggeneral {joints} " + " ".join(map(repr, numbers)), 1
            numbers = [x for axis in zip(start.position, target.position, limits.velocity, limits.acceleration,
                                         limits.jerk, strict=True)
                       for x in (axis[1] - axis[0], *axis[2:])]
            mode = "straight" if self.straight else "together"
            return "multi_axis", f"{mode} {joints} " + " ".join(map(repr, numbers)), 1
        distance = target.position[0] - start.position[0]
        v0, vf = start.velocity[0], target.velocity[0]
        bounds = f"{limits.velocity[0]!r} {limits.acceleration[0]!r} {limits.jerk[0]!r}"
        if v0 == vf == 0:
            return "position_jerk", f"position {abs(distance)!r} {bounds} 0", -1 if distance < 0 else 1
        return "position_jerk_general", f"pjgeneral {distance!r} {v0!r} 0.0 {vf!r} 0.0 {bounds}", 1

    def plan(self, start: State, target: State, limits: Limits) -> Trajectory:
        program, line, sign = self.request(start, target, limits)
        try:
            status, *fields = self.answers[program][line].split()
        except KeyError:
            raise LookupError(f"no recorded answer of {program} for `{line}`: run examples/run.sh --solve") from None
        if status != "ok":
            raise ValueError(f"{program} answered `{status}` to `{line}`")

        def rest(r, h, c, k):              # spec/position-jerk-1dof.md, "The profile"
            return [(r, k), (h, 0.0), (r, -k), (c, 0.0), (r, -k), (h, 0.0), (r, k)]

        if program == "moving_axes_general":  # a count, the common duration, then a limit, a weight and two rows per joint
            count, duration, *numbers = fields
            numbers = list(map(float, numbers))
            if int(count) != len(start.position) or len(numbers) != 14 * int(count):
                raise ValueError(f"moving_axes_general answered `{count}` rows to `{line}`")
            self.name = "verified binary for moving joints"
            self.caption = ("Planned by this repository's verified binary for joints that already move. "
                            "Playback in MuJoCo is kinematic.")

            def row(jerk, sign, number, p, z, h, k):
                """spec/fixed-duration-general.md, "The answer", with no acceleration at either end: one length is what is left."""
                p, z, h, k, jerk = map(Fraction, (p, z, h, k, jerk))
                rest = Fraction(float(duration)) * jerk - (2 * p + h + 2 * z + k)
                up, down = (jerk * int(sign), -jerk * int(sign))
                parts = {1: [(p, up), (h, 0), (p, down), (rest, 0), (z, down), (k, 0), (z, up)],
                         0: [(p, up), (rest, 0), (p + z, down), (k, 0), (z, up)],
                         2: [(p, up), (h, 0), (p + z, down), (rest, 0), (z, up)]}[int(number) % 3]
                return [(length / jerk, jerks) for length, jerks in parts]

            def joint(i):
                _, weight, *rows = numbers[14 * i:14 * i + 14]
                low, high = (row(limits.jerk[i], *rows[6 * n:6 * n + 6]) for n in range(2))
                return JointMotion(start.position[i], start.velocity[i], mixed(low, high, weight))
            return Trajectory([joint(i) for i in range(len(start.position))])
        if program == "multi_axis":        # a count, then one rest-to-rest profile per joint
            count, *numbers = fields
            numbers = list(map(float, numbers))
            if int(count) != len(start.position) or len(numbers) != 4 * int(count):
                raise ValueError(f"multi_axis answered `{count}` profiles to `{line}`")
            self.name = "verified multi-joint binary"
            self.caption = ("Planned by this repository's verified multi-joint binary. "
                            "Playback in MuJoCo is kinematic.")
            return Trajectory([JointMotion(position, 0.0, rest(*numbers[4 * i:4 * i + 4]))
                               for i, position in enumerate(start.position)])
        numbers = list(map(float, fields))
        if program == "position_jerk":
            phases = rest(*numbers[:4])
        else:                              # spec/position-jerk-general-1dof.md, with no acceleration at either end
            way, p, z, h, k, c = map(Fraction, numbers)
            j = Fraction(limits.jerk[0])
            phases = [(p / j, way * j), (h / j, 0), (p / j, -way * j), (c / j, 0), (z / j, -way * j), (k / j, 0), (z / j, way * j)]
        phases = [(duration, sign * jerk) for duration, jerk in phases]
        return Trajectory([JointMotion(start.position[0], start.velocity[0], phases)])


class RuckigPlanner:
    """Any number of joints, by Ruckig (public Python API), with Ruckig's own synchronisation.

    `straight` asks for Ruckig's phase synchronisation, which keeps the joints on a straight line in joint space
    when it can. Otherwise the joints only share the arrival time.
    """
    name = "Ruckig"
    verified = False
    caption = "Planned by Ruckig, not by verified code. Playback in MuJoCo is kinematic."

    def __init__(self, straight: bool = False):
        self.straight = straight

    def plan(self, start: State, target: State, limits: Limits) -> Trajectory:
        import ruckig
        n = len(start.position)
        request = ruckig.InputParameter(n)
        request.current_position, request.current_velocity = start.position, start.velocity
        request.target_position, request.target_velocity = target.position, target.velocity
        request.max_velocity, request.max_acceleration = limits.velocity, limits.acceleration
        request.max_jerk = limits.jerk
        kinds = ruckig.Synchronization
        request.synchronization = kinds.Phase if self.straight else kinds.Time
        answer = ruckig.Trajectory(n)
        result = ruckig.Ruckig(n).calculate(request, answer)
        if result not in (ruckig.Result.Working, ruckig.Result.Finished):
            raise ValueError(f"Ruckig: {result}")
        joints = []
        for p0, v0, profile in zip(start.position, start.velocity, answer.profiles[0]):
            joints.append(JointMotion(p0, v0, list(zip(profile.t, profile.j))))
        planned = Trajectory(joints)
        # The phases must describe the same motion as Ruckig's own at_time().
        for t in np.linspace(0, answer.duration, 9):
            difference = np.abs(planned.sample([t])[:3, :, 0] - np.array(answer.at_time(t)[:3]))
            if difference.max() > 1e-6:
                raise AssertionError(f"phases and at_time() differ by {difference.max()} at t = {t}")
        return planned
