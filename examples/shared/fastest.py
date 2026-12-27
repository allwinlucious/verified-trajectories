"""The animation of what "fastest" means, in docs/math.md. Run through run.sh:

    examples/run.sh front-page --only fastest

In blue, a move computed by the proved binary position_jerk: 1 m from rest to rest, its phases as recorded in
docs/data/readme-figures.json. In red, three attempts that arrive sooner. Each is the same kind of profile, worked out here
in ordinary Python to arrive at the earlier time by raising one of the three limits and keeping the other two, so it
breaks exactly that one. `check` tests this in exact arithmetic. The attempts are examples: that *no* motion within the
limits arrives sooner is the theorem (lean/Trajectories/PositionJerk1D.lean, `fastest_isLeast`).
"""
from __future__ import annotations

import json
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from math import sqrt
from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from shared.planner import JointMotion  # noqa: E402
from shared.render import encode  # noqa: E402
from shared.theme import THEMES  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FPS = 20
SOONER = 0.02                               # the attempts arrive this share of the time earlier
DISTANCE = 1.0
LEAST_TIME = Fraction(89, 60)
NAMES = ("speed", "acceleration", "jerk")
UNITS = ("m/s", "m/s²", "m/s³")
BROKEN = {"light": "#cf222e", "dark": "#ff7b72"}
# Seconds of the parts of one loop: say the theorem, draw the proved move, look at it, then for each attempt push,
# look, let go. The theorem comes first because a paused GIF shows its first frame.
SAY, DRAW, LOOK, PUSH, HOLD, BACK = 2.6, 1.6, 1.6, 1.5, 1.7, 0.5
LENGTH = SAY + DRAW + LOOK + 3 * (PUSH + HOLD + BACK)


def proved():
    """The binary's answer and its limits."""
    moves = json.loads((ROOT / "docs" / "data" / "readme-figures.json").read_text())["moves"]
    move = next(m for m in moves if m["program"] == "position_jerk")
    return JointMotion(0.0, 0.0, [tuple(p) for p in move["phases"]]), tuple(move["limits"])


def attempt(limits, which, duration):
    """The move that takes `duration` with limit number `which` raised, and that raised limit.

    With a hold and a cruise the profile takes V/A + A/J + D/V (docs/math.md, "From rest to rest"), solved here for one limit."""
    v, a, j = limits
    if which == 0:
        b = duration - a / j
        v = (b - sqrt(b * b - 4 * DISTANCE / a)) * a / 2
    elif which == 1:
        b = duration - DISTANCE / v
        a = (b - sqrt(b * b - 4 * v / j)) * j / 2
    else:
        j = a / (duration - DISTANCE / v - v / a)
    ramp, hold, cruise = a / j, v / a - a / j, DISTANCE / v - v / a - a / j
    phases = [(ramp, j), (hold, 0.0), (ramp, -j), (cruise, 0.0), (ramp, -j), (hold, 0.0), (ramp, j)]
    assert min(d for d, _ in phases) > 0, "the profile has lost its hold or its cruise"
    return JointMotion(0.0, 0.0, phases), (v, a, j)[which]


def check():
    """The proved move uses one limit fully at every moment, and each attempt breaks exactly the limit it raised."""
    best, limits = proved()
    near = Fraction(1, 10**12)
    duration, position, speed, acceleration = best.knots[-1]
    assert abs(duration - LEAST_TIME) < near
    assert max(abs(position - Fraction(DISTANCE)), abs(speed), abs(acceleration)) < near
    for (_, _, v0, a0), (_, _, v1, a1), (_, jerk) in zip(best.knots, best.knots[1:], best.phases):
        shares = (min(abs(v0), abs(v1)) / Fraction(limits[0]), min(abs(a0), abs(a1)) / Fraction(limits[1]),
                  abs(Fraction(jerk)) / Fraction(limits[2]))
        assert abs(max(shares) - 1) < near, shares
    assert all(peak <= Fraction(limit) * (1 + near) for peak, limit in zip(best.peaks(), limits))
    results = []
    for which in range(3):
        motion, reached = attempt(limits, which, best.duration * (1 - SOONER))
        _, position, speed, acceleration = motion.knots[-1]
        assert max(abs(position - Fraction(DISTANCE)), abs(speed), abs(acceleration)) < near
        assert abs(motion.duration - best.duration * (1 - SOONER)) < 1e-12
        over = [peak > Fraction(limit) * (1 + near) for peak, limit in zip(motion.peaks(), limits)]
        assert over == [k == which for k in range(3)], over
        results.append(reached)
    return best, limits, results


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def scene(t):
    """At time `t` of the loop: how much of the proved move is drawn, which attempt runs, and how far it is pushed."""
    if t < SAY:
        return 1.0, None, 0.0
    if t < SAY + DRAW + LOOK:
        return min((t - SAY) / DRAW, 1.0), None, 0.0
    which, local = divmod(t - SAY - DRAW - LOOK, PUSH + HOLD + BACK)
    if local < 1e-9:
        local = 0.0
    if local < PUSH:
        push = ease(local / PUSH)
    else:
        push = 1 - ease((local - PUSH - HOLD) / BACK)
    return 1.0, min(int(which), 2), push


class Picture:
    def __init__(self, theme):
        self.theme, self.broken = THEMES[theme], BROKEN[theme]
        self.best, self.limits, _ = check()
        self.blue = self.theme["series"][0]
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 11, "text.color": self.theme["text"],
            "axes.edgecolor": self.theme["faint"], "axes.labelcolor": self.theme["text2"],
            "xtick.color": self.theme["text2"], "ytick.color": self.theme["text2"],
            "axes.spines.top": False, "axes.spines.right": False,
            "figure.facecolor": self.theme["surface"], "axes.facecolor": self.theme["surface"]})
        self.fig = plt.figure(figsize=(9, 4.3), dpi=100)

    def curves(self, motion, until=None):
        """Speed, acceleration and jerk, with both ends of every phase so that the steps are upright."""
        end = motion.duration if until is None else until
        edges = np.unique(np.concatenate([motion._t, motion._t - 1e-9, np.linspace(0, motion.duration, 500)]))
        t = np.append(edges[(edges >= 0) & (edges < end)], end)
        values = motion.sample(np.minimum(t, motion.duration - 1e-9))[1:]
        return t, values

    def frame(self, time, out):
        drawn, which, push = scene(time)
        fig, theme = self.fig, self.theme
        fig.clear()
        best = self.best.duration
        duration = best * (1 - SOONER * push)
        motion = reached = None
        if which is not None and push > 0:
            motion, reached = attempt(self.limits, which, duration)
        if time < SAY:
            title, colour = f"No move within these limits arrives before {best:.3f} s. That is a theorem.", theme["text"]
        elif which is None:
            title, colour = f"1 m from rest to rest in {best:.3f} s. At every moment, one limit is fully used.", theme["text"]
        else:
            title, colour = f"Try {100 * SOONER:g} % sooner with more {NAMES[which]}: it breaks the {NAMES[which]} limit.", self.broken
        fig.text(0.012, 0.945, title, fontsize=14.5, fontweight="bold", va="center", color=colour)
        self.finish(duration, motion is not None)
        whole = self.curves(self.best)
        t0, v0 = self.curves(self.best, drawn * best)
        for k in range(3):
            limit = self.limits[k]
            ax = fig.add_axes([0.052 + k * 0.33, 0.135, 0.275, 0.475])
            top = 1.42 * limit
            low = -0.06 * limit if k == 0 else -top
            ax.set_xlim(0, 1.53)
            ax.set_ylim(low, top)
            for edge, far in ((limit, top), (-limit, low)):
                if abs(far) > limit:
                    ax.axhspan(edge, far, color=self.broken, alpha=0.09, linewidth=0)
                    ax.axhline(edge, color=theme["limit"], linewidth=1.3, linestyle=(0, (4, 3)))
            ax.axhline(0, color=theme["grid"], linewidth=0.9, zorder=0)
            ax.set_yticks([0, limit] if k == 0 else [-limit, 0, limit])
            ax.set_yticklabels([f"{y:g}".replace("-", "−") for y in ax.get_yticks()])
            ax.set_xticks([0, 0.5, 1, 1.5])
            ax.set_xticklabels(["0", "0.5", "1", "1.5"])
            ax.set_xlabel("time [s]", labelpad=1, fontsize=10.5)
            ax.tick_params(length=0)
            ax.set_title(f"{NAMES[k]} [{UNITS[k]}]", loc="left", fontsize=11.5, pad=5, color=theme["text"])
            if motion or drawn < 1:
                ax.plot(whole[0], whole[1][k], color=self.blue, linewidth=2.4, alpha=0.45 if motion else 0.25)
            if not motion:
                ax.plot(t0, v0[k], color=self.blue, linewidth=2.4, solid_joinstyle="round")
            if motion:
                t1, v1 = self.curves(motion)
                ax.plot(t1, v1[k], color=self.broken, linewidth=2.2, solid_joinstyle="round")
                if k == which:
                    for sign in (1, -1):
                        ax.fill_between(t1, sign * limit, sign * np.maximum(sign * v1[k], limit), color=self.broken,
                                        alpha=0.45, linewidth=0)
                    if best - duration > 0.008:
                        ax.text(0.76, 1.23 * limit, f"reaches {reached:.3g}", ha="center", va="center", fontsize=11.5,
                                fontweight="bold", color=self.broken)
        fig.savefig(out)

    def finish(self, duration, sooner):
        """A stretch of the time axis around the least time."""
        best, theme = self.best.duration, self.theme
        ax = self.fig.add_axes([0.052, 0.775, 0.935, 0.085])
        ax.set_xlim(1.44, 1.5)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.axvspan(1.44, best, ymin=0.3, ymax=0.7, color=self.broken, alpha=0.16, linewidth=0)
        ax.axvspan(best, 1.5, ymin=0.3, ymax=0.7, color=theme["grid"], linewidth=0)
        ax.text(1.44, 0.1, "arrival times that no move within the limits reaches", fontsize=10.5, va="top",
                color=theme["text2"])
        ax.text(best, 0.02, "the least time", fontsize=10.5, ha="center", va="top", color=theme["text2"])
        for at, colour in ((best, self.blue), (duration, self.broken)):
            if colour == self.broken and not sooner:
                continue
            ax.plot([at, at], [0.1, 0.9], color=colour, linewidth=3, solid_capstyle="round")
            if colour == self.blue or best - at > 0.008:
                ax.text(at, 0.98, f"{at:.3f} s", ha="center", va="bottom", fontsize=11, fontweight="bold", color=colour)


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
        return encode(folder, out, FPS)


def stills(theme, folder: Path):
    """The first frame, and each attempt fully pushed."""
    picture = Picture(theme)
    for i in range(4):
        time = 0 if i == 0 else SAY + DRAW + LOOK + (i - 1) * (PUSH + HOLD + BACK) + PUSH + 0.1
        picture.frame(time, folder / f"fastest-{theme}-{i}.png")
