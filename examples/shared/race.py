"""The race in docs/math.md: one proved move against 240 others that keep the same limits. Run through run.sh:

    examples/run.sh front-page --only race

In blue, a move computed by the proved binary position_jerk: 1 m from rest to rest, its phases as recorded in
docs/data/readme-figures.json. In grey, moves made up here in ordinary Python: gentler and lopsided ones, ones that stop on
the way, start backwards or overshoot. `field` checks each in exact arithmetic: to within 1e-9, it keeps the three
limits and ends at rest on the target. That the grey ones all arrive later proves nothing. That *every* move within the
limits does is the theorem (lean/Trajectories/PositionJerk1D.lean, `fastest_isLeast`).
"""
from __future__ import annotations

import os
import random
import tempfile
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from math import sqrt
from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from shared.fastest import BROKEN, proved  # noqa: E402
from shared.planner import JointMotion  # noqa: E402
from shared.render import encode  # noqa: E402
from shared.theme import THEMES  # noqa: E402

FPS = 20
OTHERS = 240
SLOWED = 3                                  # the race runs this many times slower than the motion
END = 2.7                                   # seconds of motion shown
LOOK = 3.2                                  # seconds on the finished picture, which is also the first frame
RACE = END * SLOWED
LENGTH = LOOK + RACE + 1.0
GREY = {"light": "#8c959f", "dark": "#6e7681"}


def ramp(change, a, j):
    """Jerk phases of the quickest speed change from no acceleration to none."""
    if change <= a * a / j:
        r = sqrt(change / j)
        return [(r, j), (r, -j)]
    return [(a / j, j), (change / a - a / j, 0.0), (a / j, -j)]


def length(phases):
    return sum(d for d, _ in phases)


def hop(distance, v, up, down):
    """A rest-to-rest move: speeds up within the limits `up` = (a, j), and slows down within `down`."""
    size = abs(distance)

    def covered(peak):
        return peak * (length(ramp(peak, *up)) + length(ramp(peak, *down))) / 2

    peak = v
    if covered(v) > size:
        low, high = 0.0, v
        for _ in range(80):
            peak = (low + high) / 2
            low, high = (peak, high) if covered(peak) < size else (low, peak)
    cruise = max(0.0, (size - covered(peak)) / peak)
    phases = ramp(peak, *up) + [(cruise, 0.0)] + [(d, -u) for d, u in ramp(peak, *down)]
    return phases if distance > 0 else [(d, -u) for d, u in phases]


def field(limits, best):
    """The other moves, always the same ones, each checked in exact arithmetic to within 1e-9."""
    draw = random.Random(7)
    v, a, j = limits

    def some(low):
        return a * draw.uniform(low, 1), j * draw.uniform(low, 1)

    moves = []
    while len(moves) < OTHERS:
        kind = draw.random()
        if kind < 0.45:                                             # gentler, often lopsided
            low = draw.choice([0.15, 0.4, 0.8])
            phases = hop(1.0, v * draw.uniform(max(low, 0.5), 1), some(low), some(low))
        elif kind < 0.65:                                           # stops on the way
            stop = draw.uniform(0.1, 0.9)
            phases = hop(stop, v, some(0.6), some(0.6)) + hop(1 - stop, v, some(0.6), some(0.6))
        elif kind < 0.82:                                           # goes too far and comes back
            far = draw.uniform(0.01, 0.14)
            phases = hop(1 + far, v, some(0.8), some(0.8)) + hop(-far, v, some(0.8), some(0.8))
        else:                                                       # starts the wrong way
            back = draw.uniform(0.005, 0.1)
            phases = hop(-back, v, some(0.8), some(0.8)) + hop(1 + back, v, some(0.8), some(0.8))
        motion = JointMotion(0.0, 0.0, phases)
        if motion.duration > END:
            continue
        near = Fraction(1, 10**9)
        _, position, speed, acceleration = motion.knots[-1]
        assert max(abs(position - 1), abs(speed), abs(acceleration)) < near
        assert all(peak <= Fraction(limit) * (1 + near) for peak, limit in zip(motion.peaks(), limits))
        assert motion.duration > best.duration
        moves.append(motion)
    return moves


def position(motion, t):
    """Position at the times `t`; it stays where it ended."""
    return motion.sample(np.minimum(t, motion.duration * (1 - 1e-12)))[0]


class Picture:
    def __init__(self, theme):
        self.theme, self.red, self.grey = THEMES[theme], BROKEN[theme], GREY[theme]
        self.blue = self.theme["series"][0]
        self.best, self.limits = proved()
        self.others = field(self.limits, self.best)
        self.t = np.linspace(0, END, 541)
        self.paths = np.array([position(m, self.t) for m in self.others])
        self.path = position(self.best, self.t)
        draw = random.Random(3)
        self.lanes = np.array([draw.choice([-1, 1]) * draw.uniform(0.16, 0.92) for _ in self.others])
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 11, "text.color": self.theme["text"],
            "axes.edgecolor": self.theme["faint"], "axes.labelcolor": self.theme["text2"],
            "xtick.color": self.theme["text2"], "ytick.color": self.theme["text2"],
            "axes.spines.top": False, "axes.spines.right": False,
            "figure.facecolor": self.theme["surface"], "axes.facecolor": self.theme["surface"]})
        self.fig = plt.figure(figsize=(9, 5), dpi=120)

    def frame(self, time, out):
        finished = time < LOOK or time >= LOOK + RACE
        now = END if finished else (time - LOOK) / SLOWED
        fig, theme, best = self.fig, self.theme, self.best.duration
        fig.clear()
        shown = self.t <= now + 1e-9
        t = np.append(self.t[shown], now)
        here = np.array([position(m, np.array([now]))[0] for m in self.others])
        lead = position(self.best, np.array([now]))[0]
        ends = np.array([m.duration for m in self.others])
        home = ends <= now

        # The track, seen from above.
        track = fig.add_axes([0.075, 0.70, 0.90, 0.235])
        track.set_xlim(-0.115, 1.165)
        track.set_ylim(-1.05, 1.05)
        track.axis("off")
        for x in (0, 1):
            track.axvline(x, color=theme["faint"], linewidth=1.4, zorder=0)
        track.scatter(here, self.lanes, s=15, color=self.grey, alpha=0.75, linewidths=0)
        track.scatter([lead], [0], s=150, color=self.blue, zorder=5, linewidths=0)
        fig.text(0.075 + 0.90 * 0.115 / 1.28, 0.955, "start", ha="center", va="center", fontsize=10.5, color=theme["text2"])
        fig.text(0.075 + 0.90 * 1.115 / 1.28, 0.955, "1 m", ha="center", va="center", fontsize=10.5, color=theme["text2"])
        if finished:
            fig.text(0.51, 0.865, "One metre, from rest to rest", ha="center", va="center", fontsize=15,
                     fontweight="bold")
            fig.text(0.51, 0.785, f"In blue the proved move, in grey {OTHERS} others.\nAll keep the same limits on speed, acceleration and jerk.",
                     ha="center", va="center", fontsize=11.5, color=theme["text2"], linespacing=1.45)
        else:
            fig.text(0.51, 0.955, f"{now:.2f} s", ha="center", va="center", fontsize=12.5, fontweight="bold")

        # The same moves, as position over time.
        ax = fig.add_axes([0.075, 0.105, 0.90, 0.545])
        ax.set_xlim(0, END)
        ax.set_ylim(-0.13, 1.27)
        ax.axvspan(0, best, ymin=(1.0 + 0.13) / 1.40, ymax=1, color=self.red, alpha=0.10, linewidth=0)
        ax.axhline(1, color=theme["faint"], linewidth=1.0, zorder=0)
        ax.axhline(0, color=theme["grid"], linewidth=0.9, zorder=0)
        for path, end, p in zip(self.paths, ends, here):
            ax.plot(np.minimum(t, end), np.append(path[shown], p), color=self.grey, linewidth=0.8, alpha=0.33)
        ax.plot(np.minimum(t, best), np.append(self.path[shown], lead), color=self.blue, linewidth=3, zorder=5,
                solid_capstyle="round")
        ax.scatter(ends[home], np.ones(home.sum()), s=17, color=self.grey, linewidths=0, zorder=4)
        ax.text(0.03, 1.19, "No move within the limits ends here: a theorem", fontsize=10.5, va="center", color=self.red, fontweight="bold")
        if now >= best:
            ax.scatter([best], [1], s=95, color=self.blue, zorder=6, linewidths=0)
            ax.text(best + 0.03, 1.19, f"{best:.3f} s, the proved move", fontsize=10.5, va="center",
                    color=self.blue, fontweight="bold")
        ax.set_yticks([0, 0.5, 1])
        ax.set_yticklabels(["0", "0.5", "1 m"])
        ax.set_xticks([0, 0.5, 1, 1.5, 2, 2.5])
        ax.set_xticklabels(["0", "0.5", "1", "1.5", "2", "2.5"])
        ax.set_xlabel("time [s]", labelpad=1, fontsize=10.5)
        ax.tick_params(length=0)
        fig.savefig(out)


def draw_frames(job):
    theme, numbers, folder = job
    picture = Picture(theme)
    for i in numbers:
        picture.frame(i / FPS, f"{folder}/{i:04d}.png")


def draw(theme, out: Path):
    workers = min(4, os.cpu_count() or 1)
    with tempfile.TemporaryDirectory() as folder:
        with ProcessPoolExecutor(workers) as pool:
            list(pool.map(draw_frames, [(theme, range(round(LENGTH * FPS))[i::workers], folder) for i in range(workers)]))
        return encode(folder, out, FPS, 60, 96)


def stills(theme, folder: Path):
    """The first frame, and three moments of the race."""
    picture = Picture(theme)
    for i, now in enumerate((None, 0.6, 1.3, 1.6)):
        picture.frame(0 if now is None else LOOK + now * SLOWED, folder / f"race-{theme}-{i}.png")
