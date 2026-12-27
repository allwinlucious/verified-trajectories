"""Draws media/NAME-light.svg and -dark.svg, the picture of each numbered example, from what the library returns to it.

It runs each Python example and keeps what `plan`, `plan_axes`, `plan_joints` and the controller return. The picture of
11_vectors, which is C++ only, is drawn from the numbers that it prints, in output/11_vectors.txt. With the library
built, from the repository root:

    docker compose run --rm -e PYTHONPATH=python py python examples/library/draw.py
"""
import contextlib
import io
import re
import runpy
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import motion  # noqa: E402

HERE = Path(__file__).resolve().parent
THEMES = {
    "light": dict(surface="#ffffff", text="#1f2328", grid="#d8dee4", series=("#257de0", "#f47230", "#00b894")),
    "dark": dict(surface="#0d1117", text="#e6edf3", grid="#30363d", series=("#338ced", "#e76624", "#00a888")),
}
PLANNERS = ("plan", "plan_axes", "plan_joints", "stop")


def run(name):
    """What the example got from the library: the answers of the planners, and each control cycle as (target, state)."""
    answers, cycles, stops = [], [], []
    real = {planner: getattr(motion, planner) for planner in PLANNERS}
    update, stop = motion.Controller.update, motion.Controller.stop

    def keep(function):
        def call(*args, **kwargs):
            answers.append(function(*args, **kwargs))
            return answers[-1]
        return call

    def updated(self, current, target, *args, **kwargs):
        out = update(self, current, target, *args, **kwargs)
        cycles.append((target[0], out.state))
        return out

    def stopped(self, *args, **kwargs):
        stops.append(len(cycles))
        stop(self, *args, **kwargs)

    for planner, function in real.items():
        setattr(motion, planner, keep(function))
    motion.Controller.update, motion.Controller.stop = updated, stopped
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            values = runpy.run_path(str(HERE / f"{name}.py"))
    finally:
        for planner, function in real.items():
            setattr(motion, planner, function)
        motion.Controller.update, motion.Controller.stop = update, stop
    return answers, cycles, stops, values


def times(end, after=0.0):
    return [(end + after) * k / 600 for k in range(601)]


def panels(theme, *labels, xlabel="time [s]"):
    figure, axes = plt.subplots(len(labels), 1, figsize=(4.0, 1.25 * len(labels) + 0.9), sharex=True, squeeze=False)
    for axis, label in zip(axes[:, 0], labels):
        axis.set_ylabel(label)
        axis.grid(color=theme["grid"], linewidth=0.7)
        axis.spines[["top", "right"]].set_visible(False)
    axes[-1, 0].set_xlabel(xlabel)
    return figure, list(axes[:, 0])


def mark(axis, theme, x, text):
    axis.axvline(x, color=theme["text"], linewidth=0.8, linestyle=":")
    axis.annotate(text, (x, 1), xycoords=("data", "axes fraction"), xytext=(3, -2), textcoords="offset points", va="top", fontsize=8)


def level(axis, theme, y, text):
    axis.axhline(y, color=theme["text"], linewidth=0.8, linestyle="--")
    axis.annotate(text, (1, y), xycoords=("axes fraction", "data"), xytext=(0, 2), textcoords="offset points", ha="right", fontsize=8)


def curve(axes, theme, ts, states, color=0, **style):
    """Position in the first panel, speed in the second."""
    for axis, values in zip(axes, ([s.p for s in states], [s.v for s in states])):
        axis.plot(ts, values, color=theme["series"][color], linewidth=2, **style)


def dots(axes, theme, ts, states):
    for axis, values in zip(axes, ([s.p for s in states], [s.v for s in states])):
        axis.plot(ts, values, "o", color=theme["series"][0], markersize=5, markeredgecolor=theme["surface"])


def position(theme):
    move = run("01_position")[0][0]
    figure, axes = panels(theme, "position [m]", "speed [m/s]")
    ts = times(move.duration)
    curve(axes, theme, ts, [move.sample(t) for t in ts])
    printed = (0.1, 0.5, 1.0, 1.4)
    dots(axes, theme, printed, [move.sample(t) for t in printed])
    return figure


def cycle(theme):
    cycles = run("02_cycle")[1]
    figure, axes = panels(theme, "position [m]", "speed [m/s]")
    states = [state for _, state in cycles]
    ts = [0.001 * (k + 1) for k in range(len(states))]
    curve(axes, theme, ts, states)
    dots(axes, theme, ts[249::250] + ts[-1:], states[249::250] + states[-1:])
    return figure


def new_target(theme):
    cycles = run("03_new_target")[1]
    figure, axes = panels(theme, "position [m]", "speed [m/s]")
    ts = [0.001 * (k + 1) for k in range(len(cycles))]
    curve(axes, theme, ts, [state for _, state in cycles])
    axes[0].plot(ts, [target for target, _ in cycles], color=theme["text"], linewidth=0.8, linestyle="--", label="target")
    axes[0].legend(frameon=False, fontsize=8)
    for axis in axes:
        mark(axis, theme, 0.6, "new target" if axis is axes[0] else "")
    return figure


def together(theme):
    answers = run("04_together")[0]
    figure, (axis,) = panels(theme, "joint 2 [m]", xlabel="joint 1 [m]")
    figure.set_size_inches(4.0, 2.8)
    for color, (label, (first, second)) in enumerate(zip(("each on its own way", "on a straight line"), answers)):
        ts = times(first.duration)
        axis.plot([first.sample(t).p for t in ts], [second.sample(t).p for t in ts], color=theme["series"][color], linewidth=2,
                  label=label)
    axis.legend(frameon=False, fontsize=8)
    return figure


def velocity(theme):
    turn = run("05_velocity")[0][0]
    figure, axes = panels(theme, "position [m]", "speed [m/s]")
    ts = times(turn.duration, after=1)
    curve(axes, theme, ts, [turn.sample(t) for t in ts])
    for axis in axes:
        mark(axis, theme, turn.duration, "new speed reached" if axis is axes[0] else "")
    return figure


def stop(theme):
    _, cycles, stops, _ = run("06_stop")
    figure, axes = panels(theme, "position [m]", "speed [m/s]")
    ts = [0.001 * (k + 1) for k in range(len(cycles))]
    curve(axes, theme, ts, [state for _, state in cycles])
    for axis in axes:
        mark(axis, theme, 0.001 * stops[0], "stop" if axis is axes[0] else "")
    return figure


def duration(theme):
    answers = run("07_duration")[0]
    figure, (axis,) = panels(theme, "speed [m/s]")
    figure.set_size_inches(4.0, 2.8)
    styles = (("fastest", "-"), ("at least 2 s", "-"), ("whole cycles of 4 ms", "--"))
    for color, ((label, line), plan) in enumerate(zip(styles, answers)):
        ts = times(plan[0].duration)
        axis.plot(ts, [plan[0].sample(t).v for t in ts], color=theme["series"][color], linewidth=2, linestyle=line, label=label)
    axis.set_ylim(0, 1.5)
    axis.legend(frameon=False, fontsize=8)
    return figure


def limits(theme):
    answers = run("08_limits")[0]
    figure, (axis,) = panels(theme, "speed [m/s]")
    figure.set_size_inches(4.0, 2.8)
    for color, (label, move) in enumerate(zip(("brakes at 1 m/s²", "no jerk limit", "starts past the limit"), answers)):
        ts = times(move.duration)
        axis.plot(ts, [move.sample(t).v for t in ts], color=theme["series"][color], linewidth=2, label=label)
    level(axis, theme, 1, "v_max")
    axis.set_ylim(0, 2.1)
    axis.legend(frameon=False, fontsize=8)
    return figure


def questions(theme):
    answers, _, _, values = run("09_questions")
    move, extrema = answers[0], values["extrema"]
    figure, (axis,) = panels(theme, "position [m]")
    figure.set_size_inches(4.0, 2.8)
    ts = times(move.duration)
    axis.plot(ts, [move.sample(t).p for t in ts], color=theme["series"][0], linewidth=2)
    level(axis, theme, 0.2, "0.2 m")
    for t, p, text in ((values["first"], 0.2, "first"), (values["again"], 0.2, "again"),
                       (extrema.greatest_at, extrema.greatest, "greatest")):
        axis.plot(t, p, "o", color=theme["series"][1], markersize=7, markeredgecolor=theme["surface"])
        axis.annotate(text, (t, p), xytext=(5, 5), textcoords="offset points", fontsize=8)
    axis.set_ylim(extrema.least - 0.03, extrema.greatest + 0.08)
    return figure


def errors(theme):
    answers, _, _, values = run("10_errors")
    move = answers[-1]
    figure, (axis,) = panels(theme, "speed [m/s]")
    figure.set_size_inches(4.0, 2.8)
    ts = times(move.duration)
    axis.plot(ts, [move.sample(t).v for t in ts], color=theme["series"][0], linewidth=2)
    level(axis, theme, values["request"]["v_max"], "v_max")
    refused = motion.check(**dict(values["request"], target=(1, 3, 0))).value
    axis.plot(move.duration, refused, "X", color=theme["series"][1], markersize=9, clip_on=False)
    axis.annotate("refused target", (move.duration, refused), xytext=(-8, -3), textcoords="offset points", ha="right", fontsize=8)
    axis.set_ylim(0, 3.2)
    return figure


def vectors(theme):
    text = (HERE / "output" / "11_vectors.txt").read_text()
    rows = [[float(x) for x in re.findall(r"-?\d+\.\d+", line)] for line in text.splitlines()]
    figure, (axis,) = panels(theme, "angle [rad]")
    figure.set_size_inches(4.0, 2.8)
    for joint in range(3):
        axis.plot([row[0] for row in rows], [row[1 + joint] for row in rows], "o-", color=theme["series"][joint], linewidth=2,
                  markersize=4, label=f"joint {joint + 1}")
    axis.legend(frameon=False, fontsize=8, loc="center right", bbox_to_anchor=(1, 0.7))
    return figure


PICTURES = {"01_position": position, "02_cycle": cycle, "03_new_target": new_target, "04_together": together,
            "05_velocity": velocity, "06_stop": stop, "07_duration": duration, "08_limits": limits,
            "09_questions": questions, "10_errors": errors, "11_vectors": vectors}


def main():
    (HERE / "media").mkdir(exist_ok=True)
    for mode, theme in THEMES.items():
        text, surface = theme["text"], theme["surface"]
        plt.rcParams.update({
            "font.size": 10, "text.color": text, "axes.labelcolor": text, "axes.edgecolor": theme["grid"], "xtick.color": text,
            "ytick.color": text, "figure.facecolor": surface, "axes.facecolor": surface, "svg.fonttype": "path",
            "svg.hashsalt": "examples", "path.simplify_threshold": 0.2})
        for name, draw in PICTURES.items():
            figure = draw(theme)
            figure.tight_layout()
            figure.savefig(HERE / "media" / f"{name}-{mode}.svg", metadata={"Date": None})
            plt.close(figure)


if __name__ == "__main__":
    main()
