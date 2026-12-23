"""The one place where demos get trajectories: `VerifiedPlanner` (one joint, verified binaries) and
`RuckigPlanner` (any joints, Ruckig's public Python API, not verified code). A verified multi-joint library
can replace `RuckigPlanner` behind the same `Planner` protocol. The proofs cover the solver functions inside
the binaries, not this text I/O or the sampling.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Protocol

import numpy as np

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class State:
    position: tuple[float, ...]
    velocity: tuple[float, ...] = ()
    def __post_init__(self):
        object.__setattr__(self, "position", tuple(map(float, self.position)))
        object.__setattr__(self, "velocity", tuple(map(float, self.velocity)) or (0.0,) * len(self.position))


@dataclass(frozen=True)
class Limits:
    velocity: tuple[float, ...]
    acceleration: tuple[float, ...]
    jerk: tuple[float, ...]
    def __post_init__(self):
        for name in ("velocity", "acceleration", "jerk"):
            object.__setattr__(self, name, tuple(map(float, getattr(self, name))))


@dataclass
class JointMotion:
    """One joint: a start state and phases of constant jerk, `(duration, jerk)`.
    Phase-boundary states use exact rational arithmetic on the returned binary64 numbers; samples are
    closed-form polynomials from the boundary before them.
    """
    position: float
    velocity: float
    phases: list[tuple[float, float]]
    knots: list[tuple[Fraction, ...]] = field(init=False)  # time, position, velocity, acceleration
    def __post_init__(self):
        t, p, v, a = Fraction(0), Fraction(self.position), Fraction(self.velocity), Fraction(0)
        self.knots = [(t, p, v, a)]
        self.phases = [(d, u) for d, u in self.phases if d > 0]
        for duration, jerk in self.phases:
            s, u = Fraction(duration), Fraction(jerk)
            t, p, v, a = t + s, p + v*s + a*s*s/2 + u*s**3/6, v + a*s + u*s*s/2, a + u*s
            self.knots.append((t, p, v, a))
        self._t, self._p, self._v, self._a = (np.array([float(k[i]) for k in self.knots]) for i in range(4))
        self._j = np.array([u for _, u in self.phases] + [0.0])
    @property
    def duration(self) -> float:
        return float(self.knots[-1][0])
    def sample(self, t):
        i = np.clip(np.searchsorted(self._t, t, side="right") - 1, 0, len(self._t) - 1)
        s, p, v, a, u = t - self._t[i], self._p[i], self._v[i], self._a[i], self._j[i]
        return np.array([p + s*(v + s*(a/2 + s*u/6)), v + s*(a + s*u/2), a + s*u, u])
    def peaks(self):
        speeds, accelerations = [abs(k[2]) for k in self.knots], [abs(k[3]) for k in self.knots]
        for (duration, jerk), (_, _, v, a) in zip(self.phases, self.knots):
            if jerk and 0 < -a / Fraction(jerk) < Fraction(duration):  # velocity turns where acceleration is zero
                speeds.append(abs(v - a*a / (2*Fraction(jerk))))
        return max(speeds), max(accelerations), max((abs(Fraction(u)) for _, u in self.phases), default=Fraction(0))


@dataclass
class Trajectory:
    joints: list[JointMotion]
    @property
    def duration(self) -> float:
        return max(j.duration for j in self.joints)
    def sample(self, t):
        return np.stack([j.sample(np.asarray(t, float)) for j in self.joints], axis=1)


class Planner(Protocol):
    name: str
    verified: bool
    caption: str   # shown on every GIF
    def plan(self, start: State, target: State, limits: Limits) -> Trajectory: ...


class VerifiedPlanner:
    """One joint, by the verified binaries. run.sh runs them in the `rattle` service and this class reads
    their recorded answers; a missing answer is an error, never a guess.
    """
    name = "verified one-joint binaries"
    verified = True
    caption = "Planned by this repository's verified one-joint binaries. Playback and plots are ordinary code."
    def __init__(self, answers: Path):
        self.path = answers
        self.answers = json.loads(answers.read_text())["answers"] if answers.exists() else {}
    @staticmethod
    def request(start: State, target: State, limits: Limits) -> tuple[str, str, int]:
        if len(start.position) != 1:
            raise NotImplementedError("there is no verified multi-joint planner yet")
        distance = target.position[0] - start.position[0]
        v0, vf = start.velocity[0], target.velocity[0]
        bounds = f"{limits.velocity[0]!r} {limits.acceleration[0]!r} {limits.jerk[0]!r}"
        if v0 == vf == 0:
            return "position_jerk", f"position {abs(distance)!r} {bounds} 0", -1 if distance < 0 else 1
        return "position_jerk_state", f"pjstate {distance!r} {v0!r} {vf!r} {bounds}", 1
    def plan(self, start: State, target: State, limits: Limits) -> Trajectory:
        program, line, sign = self.request(start, target, limits)
        try:
            status, *fields = self.answers[program][line].split()
        except KeyError:
            raise LookupError(f"no recorded answer of {program} for `{line}`: run examples/run.sh --solve") from None
        if status != "ok":
            raise ValueError(f"{program} answered `{status}` to `{line}`")
        numbers = list(map(float, fields))
        if program == "position_jerk":     # spec/position-jerk-1dof.md, "The profile"
            r, h, c, k = numbers[:4]
            phases = [(r, k), (h, 0.0), (r, -k), (c, 0.0), (r, -k), (h, 0.0), (r, k)]
        else:                              # spec/position-jerk-state-1dof.md, "Binary64 inputs and profile"
            r1, h1, c, r2, h2, k = numbers[:6]
            phases = [(r1, k), (h1, 0.0), (r1, -k), (c, 0.0), (r2, -k), (h2, 0.0), (r2, k)]
        phases = [(duration, sign * jerk) for duration, jerk in phases]
        return Trajectory([JointMotion(start.position[0], start.velocity[0], phases)])


class RuckigPlanner:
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
        for t in np.linspace(0, answer.duration, 9):
            difference = np.abs(planned.sample([t])[:3, :, 0] - np.array(answer.at_time(t)[:3]))
            if difference.max() > 1e-6:
                raise AssertionError(f"phases and at_time() differ by {difference.max()} at t = {t}")
        return planned
