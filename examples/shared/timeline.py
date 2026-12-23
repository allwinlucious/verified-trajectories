"""A demo's moves joined on one clock, and the checks every sample has to pass."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from shared.planner import Limits, Planner, State, Trajectory

VERIFIED_SLACK = 1e-12   # the binaries' contract: limits hold up to one part in 10^12
RUCKIG_SLACK = 1e-9      # Ruckig promises no figure; this is what these demos hold it to
RATE = 1000              # samples per second that are checked


@dataclass
class Move:
    """Go to `target`, then stand still for `hold` seconds. `event` is an instruction to the playback."""
    target: State
    hold: float = 0.0
    limits: Limits | None = None
    event: str = ""


class Timeline:
    def __init__(self, planner: Planner, start: State, moves: list[Move], limits: Limits):
        self.planner, self.start, self.moves = planner, start, moves
        self.limits = [m.limits or limits for m in moves]
        self.begin: list[float] = []            # when each move starts
        self.trajectories: list[Trajectory] = []
        clock, state = 0.0, start
        for move, bounds in zip(moves, self.limits):
            if move.hold and any(move.target.velocity):
                raise ValueError("cannot hold at a moving target")
            trajectory = planner.plan(state, move.target, bounds)
            self.begin.append(clock)
            self.trajectories.append(trajectory)
            clock += trajectory.duration + move.hold
            state = move.target                 # each move is planned from the previous target, not its rounding
        self.duration = clock

    def index(self, t):
        return np.clip(np.searchsorted(self.begin, t, side="right") - 1, 0, len(self.moves) - 1)

    def sample(self, t):
        """Array [position|velocity|acceleration|jerk, joint, time]."""
        t = np.asarray(t, float)
        out = np.empty((4, len(self.start.position), len(t)))
        for i, trajectory in enumerate(self.trajectories):
            mask = self.index(t) == i
            local = t[mask] - self.begin[i]
            out[:, :, mask] = trajectory.sample(local)
            held = local >= trajectory.duration
            if self.moves[i].hold and held.any():
                rows = np.flatnonzero(mask)[held]
                out[0][:, rows] = np.array(self.moves[i].target.position)[:, None]
                out[1:, :, rows] = 0.0
        return out

    def bounds(self, t):
        """Array [velocity|acceleration|jerk, joint, time] of the limits in force."""
        table = np.array([[b.velocity, b.acceleration, b.jerk] for b in self.limits])
        return np.moveaxis(table[self.index(np.asarray(t, float))], 0, -1)

    def check(self, position_range):
        """Check every sample, the exact peaks between samples, and the joins. Raises on any violation."""
        slack = VERIFIED_SLACK if self.planner.verified else RUCKIG_SLACK
        t = np.arange(int(np.ceil(self.duration * RATE)) + 1) / RATE
        t[-1] = self.duration
        values, bounds = self.sample(t), self.bounds(t)
        shares = np.abs(values[1:]) / bounds
        peaks, position_gap, velocity_gap, acceleration_gap = np.zeros(3), 0.0, 0.0, 0.0
        for move, limit, trajectory in zip(self.moves, self.limits, self.trajectories):
            for i, joint in enumerate(trajectory.joints):
                exact = joint.peaks()
                share = [float(e / Fraction(b[i])) for e, b in
                         zip(exact, (limit.velocity, limit.acceleration, limit.jerk))]
                peaks = np.maximum(peaks, share)
                _, p, v, a = joint.knots[-1]
                late = trajectory.duration - joint.duration    # synchronised joints end together, up to rounding
                position_gap = max(position_gap, abs(float(p - Fraction(move.target.position[i]))) +
                                   abs(late * move.target.velocity[i]))
                velocity_gap = max(velocity_gap, abs(float(v - Fraction(move.target.velocity[i]))))
                acceleration_gap = max(acceleration_gap, abs(float(a)))
        low, high = np.array(position_range, float).T
        report = {
            "planner": self.planner.name, "verified_planner": self.planner.verified,
            "joints": len(self.start.position), "moves": len(self.moves), "duration_s": round(self.duration, 6),
            "samples_checked": int(values.shape[1] * values.shape[2]),
            "largest_share_of_limit": dict(zip(("velocity", "acceleration", "jerk"), map(float, peaks))),
            "largest_position_gap_between_moves": position_gap,
            "largest_velocity_gap_between_moves": velocity_gap,
            "smallest_distance_to_position_range": float(
                min((values[0] - low[:, None]).min(), (high[:, None] - values[0]).min())),
        }
        problems = []
        # A sample is itself rounded, so it gets a few units in the last place on top of the contract's slack.
        if shares.max() > 1 + slack + 1e-14 or peaks.max() > 1 + slack:
            problems.append(f"a limit is exceeded: {max(shares.max(), peaks.max())!r} of it")
        if position_gap > 1e-8 or velocity_gap > 1e-8 or acceleration_gap > 1e-8:
            problems.append(f"a target is missed: {position_gap}, {velocity_gap}, {acceleration_gap}")
        if report["smallest_distance_to_position_range"] < 0:
            problems.append("a joint leaves its position range")
        if problems:
            raise AssertionError("; ".join(problems))
        return report
