"""Draws the picture of each numbered example, for light and dark pages: ../media/library/NN-light.png and NN-dark.png.

    docker compose -f examples/docker-compose.yml run --rm pictures

Each example runs as it is, and what is drawn is what the library returned to it: the motions that it keeps in its variables, or
the states that its control loop got. For 11, which is only in C++, these are the positions in numbers.txt.
"""
import contextlib
import io
import re
import runpy
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "python")]

import motion  # noqa: E402
from shared.theme import THEMES  # noqa: E402

MEDIA = HERE.parent / "media" / "library"


def run(name):
    """The variables that the example ends with, and the states of its control loop."""
    states = []

    class Controller(motion.Controller):
        def update(self, *args, **kwargs):
            output = super().update(*args, **kwargs)
            states.append(output.state)
            return output

    kept, motion.Controller = motion.Controller, Controller
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return runpy.run_path(str(HERE / f"{name}.py")), states
    finally:
        motion.Controller = kept


def curve(axis, move, field, end=None, **style):
    """One field of the state of a motion, "p", "v" or "a", over time."""
    end = end or move.duration
    times = [end * k / 400 for k in range(401)]
    return axis.plot(times, [getattr(move.sample(t), field) for t in times], **style)


class Page:
    """One figure in one theme."""

    def __init__(self, theme, columns=1, rows=1):
        self.theme = theme
        self.colors = theme["series"]
        self.figure, axes = plt.subplots(rows, columns, figsize=(3.4, 1.7 if rows == 1 else 1.2 * rows), dpi=200, layout="constrained", facecolor=theme["surface"],
                                         squeeze=False)
        self.axes = list(axes.flat)
        for axis in self.axes:
            axis.set_facecolor(theme["surface"])
            axis.grid(color=theme["grid"], linewidth=0.6)
            axis.tick_params(colors=theme["text2"], labelsize=6.5, length=0)
            axis.spines[:].set_visible(False)

    def label(self, axis, x, y):
        axis.set_xlabel(x, color=self.theme["text2"], fontsize=6.5, labelpad=2)
        axis.set_title(y, color=self.theme["text"], fontsize=7, loc="left", pad=3)

    def level(self, axis, y, text, where="top", x=0.99):
        """A dashed line at y with its name: a limit or a target."""
        axis.axhline(y, color=self.theme["limit"], linewidth=0.9, linestyle=(0, (4, 3)))
        axis.annotate(text, (x, y), xycoords=("axes fraction", "data"), xytext=(0, 2 if where == "top" else -2), textcoords="offset points",
                      ha="right" if x > 0.5 else "left", va="bottom" if where == "top" else "top", fontsize=6, color=self.theme["text2"])

    def note(self, axis, text, at, offset, ha="left"):
        axis.plot(*at, "o", markersize=4, color=self.theme["text"], zorder=5)
        axis.annotate(text, at, xytext=offset, textcoords="offset points", ha=ha, va="center", fontsize=6, color=self.theme["text"])

    def name(self, axis, text, at, offset, ha="left"):
        axis.annotate(text, at, xytext=offset, textcoords="offset points", ha=ha, va="center", fontsize=6, color=self.theme["text"])


def one_joint(page, values, _):
    for axis, field, title in zip(page.axes, "pv", ("position, m", "velocity, m/s")):
        curve(axis, values["move"], field, color=page.colors[0])
        page.label(axis, "s", title)
    page.level(page.axes[0], 1, "target")
    page.level(page.axes[1], 1, "limit")
    page.axes[0].set_ylim(-0.05, 1.18)
    page.axes[1].set_ylim(-0.05, 1.18)


def control_loop(page, _, states):
    shown = range(49, len(states), 50)
    for axis, i, title in zip(page.axes, (0, 1), ("position, m", "velocity, m/s")):
        axis.plot([(k + 1) / 1000 for k in shown], [states[k][i] for k in shown], "o", markersize=2.2, color=page.colors[0])
        page.label(axis, "s, every 50th cycle", title)


def new_target(page, _, states):
    axis, = page.axes
    axis.plot([(k + 1) / 1000 for k in range(len(states))], [state.p for state in states], color=page.colors[0])
    page.level(axis, 1, "first target")
    page.level(axis, 0.3, "new target", x=0.01)
    page.note(axis, "changed here", (0.6, states[599].p), (8, -12))
    axis.set_ylim(-0.05, 1.15)
    page.label(axis, "s", "position, m")


def joints_together(page, values, _):
    axis, = page.axes
    for plan, color, at, text, offset, ha in ((values["together"], 0, 0.4, "each on its own way", (-6, 5), "right"),
                                              (values["line"], 1, 0.62, "on the line", (-5, 7), "right")):
        end = max(joint.duration for joint in plan)
        points = [[joint.sample(end * k / 400).p for joint in plan] for k in range(401)]
        axis.plot(*zip(*points), color=page.colors[color])
        page.name(axis, text, points[int(400 * at)], offset, ha)
    page.note(axis, "start", (0, 0), (7, -1))
    page.note(axis, "target", (1, 0.4), (-6, 3), "right")
    axis.set_ylim(-0.04, 0.46)
    page.label(axis, "first joint, m", "second joint, m")


def velocity(page, values, _):
    axis, = page.axes
    belt = values["belt"]
    curve(axis, belt, "v", belt.duration + 0.4, color=page.colors[0])
    page.level(axis, 0.5, "target velocity", x=0.01)
    page.note(axis, "at speed", (belt.duration, belt.sample(belt.duration).v), (0, -9))
    axis.set_ylim(-0.03, 0.58)
    page.label(axis, "s", "velocity, m/s")


def stop(page, _, states):
    axis, = page.axes
    axis.plot([(k + 1) / 1000 for k in range(len(states))], [state.v for state in states], color=page.colors[0])
    rest = next(k for k in range(500, len(states)) if states[k].v == 0)
    page.note(axis, "stop", (0.5, states[499].v), (6, 3))
    page.note(axis, "at rest, released", ((rest + 1) / 1000, 0), (8, 0))
    axis.set_ylim(-0.08, 1.1)
    page.label(axis, "s", "velocity, m/s")


def duration(page, values, _):
    axis, = page.axes
    for name, color, text, offset, ha in (("fastest", 0, "fastest", (-6, 5), "right"), ("slow", 1, "2.5 s or more", (6, -5), "left")):
        move, = values[name]
        curve(axis, move, "p", color=page.colors[color])
        page.name(axis, text, (move.duration / 2, move.sample(move.duration / 2).p), offset, ha)
    whole = values["whole"]
    end = whole[0].duration
    page.note(axis, f"{whole.cycles} whole cycles", (end, whole[0].sample(end).p), (0, 8), "center")
    axis.set_ylim(-0.05, 1.2)
    page.label(axis, "s", "position, m")


def limits(page, values, _):
    cases = (("lift", "brakes gently", 1, -1), ("free", "no speed limit", None, -3), ("fast", "starts too fast", 1, -3))
    for k, (name, title, v_max, a_min) in enumerate(cases):
        move, column = values[name], page.axes[k::3]
        for axis, field in zip(column, "pva"):
            curve(axis, move, field, color=page.colors[0])
        times = [move.duration * i / 2000 for i in range(2001)]
        column[3].plot(times, [move.jerk(t) for t in times], color=page.colors[0])
        page.label(column[0], "", title)
        page.label(column[3], "s", "")
        if v_max:
            page.level(column[1], v_max, f"limit {v_max}")
        for axis, low, high in ((column[2], a_min, 3), (column[3], -20, 20)):
            page.level(axis, high, f"limit {high}")
            page.level(axis, low, f"limit {low}", "bottom")
        for axis, low, high in zip(column, (-0.1, -0.1, -4.6, -32), (2.2, 1.8, 4.6, 32)):
            axis.set_ylim(low, high)
    for axis, name in zip(page.axes[::3], ("position, m", "velocity, m/s", "acceleration, m/s\u00b2", "jerk, m/s\u00b3")):
        axis.set_ylabel(name, color=page.theme["text2"], fontsize=6.5)
    page.figure.align_ylabels()
    back = values["fast"].recovery
    page.note(page.axes[5], "back within", (back, values["fast"].sample(back).v), (3, 13))


def questions(page, values, _):
    axis, = page.axes
    move = values["move"]
    curve(axis, move, "p", color=page.colors[0])
    page.note(axis, "turns", (values["greatest_at"], values["greatest"]), (0, 8), "center")
    first, again = move.first_time_at(0.1), move.first_time_at(0.1, after=values["greatest_at"])
    page.level(axis, 0.1, "0.1 m")
    page.note(axis, "first", (first, 0.1), (3, -8))
    page.note(axis, "again", (again, 0.1), (5, 7))
    axis.set_ylim(-0.55, 0.36)
    page.label(axis, "s", "position, m")


def errors(page, values, _):
    axis, = page.axes
    move = values["move"]
    curve(axis, move, "v", color=page.colors[0])
    page.level(axis, 2, "limit", x=0.01)
    page.note(axis, "refused: 3 m/s", (move.duration, 3), (-6, 0), "right")
    page.note(axis, "accepted: 1.5 m/s", (move.duration, move.sample(move.duration).v), (-4, -9), "right")
    axis.set_ylim(-0.1, 3.3)
    page.label(axis, "s", "velocity, m/s")


def vectors(page, _, __):
    axis, = page.axes
    text = (HERE / "numbers.txt").read_text().partition("== 11_vectors\n")[2]
    rows = [[0, 0, 0, 0]] + [list(map(float, row)) for row in re.findall(r"^cycle (\d+): (\S+) (\S+) (\S+) m", text, re.M)]
    cycles, *joints = zip(*rows)
    for i, (joint, name) in enumerate(zip(joints, "xyz")):
        axis.plot([k / 1000 for k in cycles], joint, "o-", linewidth=0.8, markersize=2.5, color=page.colors[i])
        page.name(axis, name, (cycles[-1] / 1000, joint[-1]), (6, 0))
    page.label(axis, "s, every 100th cycle", "position, m")


PICTURES = {"01_one_joint": (one_joint, 2), "02_control_loop": (control_loop, 2), "03_new_target": (new_target, 1),
            "04_joints_together": (joints_together, 1), "05_velocity": (velocity, 1), "06_stop": (stop, 1), "07_duration": (duration, 1),
            "08_limits": (limits, 3, 4), "09_questions": (questions, 1), "10_errors": (errors, 1), "11_vectors": (vectors, 1)}


def main():
    MEDIA.mkdir(exist_ok=True)
    plt.rcParams["lines.linewidth"] = 1.6
    for name, (draw, *shape) in PICTURES.items():
        values, states = run(name) if (HERE / f"{name}.py").exists() else ({}, [])
        for theme in THEMES:
            page = Page(THEMES[theme], *shape)
            draw(page, values, states)
            page.figure.savefig(MEDIA / f"{name[:2]}-{theme}.png", facecolor=THEMES[theme]["surface"])
            plt.close(page.figure)


if __name__ == "__main__":
    main()
