"""The figures of the documentation, from the measurements in docs/data. Run it in the py service from the repository root:

    python tools/benchmark.py animate                 docs/media/{optimal,sync,trapezoid}-{light,dark}.gif
    python tools/benchmark.py one-idea                docs/media/{ramps,tie}-{light,dark}.png
    python tools/benchmark.py status                  docs/media/status-{light,dark}.png and status-history GIFs
    python tools/benchmark.py front-page              docs/media/speed-{light,dark}.png
    python tools/benchmark.py performance             docs/media/timings-{light,dark}.png
"""
import json
import sys
import textwrap
import tomllib
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs" / "media"


# ---------------------------------------------------------------------------
# Colours shared by every figure
# ---------------------------------------------------------------------------

THEMES = {
    "light": {
        "surface": "#ffffff",
        "text": "#1f2328",
        "text2": "#59636e",
        "grid": "#e4e7eb",
        "faint": "#c9ced4",
        "limit": "#59636e",
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"],
        "cone": "#cce3fd",
        "fill": "#e8f8f4",
        "states": {
            "done": ("#d9f4ec", "#00805f"),
            "partial": ("#fde9dc", "#b64a12"),
            "next": ("#dceafb", "#1b66bd"),
            "planned": ("#f3f3f3", "#8a8a8a"),
            "na": ("#ffffff", "#8a8a8a"),
        },
    },
    "dark": {
        "surface": "#0d1117",
        "text": "#f0f6fc",
        "text2": "#9198a1",
        "grid": "#2a313c",
        "faint": "#4b5563",
        "limit": "#f0883e",
        "series": ["#5aa2f7", "#f0883e", "#2dcc9f", "#e3b341", "#f778ba", "#3fb950", "#a371f7"],
        "cone": "#1b3550",
        "fill": "#12261f",
        "states": {
            "done": ("#103a2d", "#3fb950"),
            "partial": ("#3d2317", "#f0883e"),
            "next": ("#122a44", "#5aa2f7"),
            "planned": ("#21262d", "#9198a1"),
            "na": ("#0d1117", "#9198a1"),
        },
    },
}


def apply_theme(plt, theme, font_size=11):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": font_size, "axes.edgecolor": theme["grid"],
        "axes.labelcolor": theme["text2"], "xtick.color": theme["text2"], "ytick.color": theme["text2"],
        "text.color": theme["text"], "axes.spines.top": False, "axes.spines.right": False,
        "figure.facecolor": theme["surface"], "axes.facecolor": theme["surface"],
    })


def save(fig, filename, theme):
    fig.savefig(MEDIA / filename, facecolor=theme["surface"])
    plt.close(fig)


def performance_main():
    """Two quantiles for one joint and a synchronized group, on the same logarithmic scale."""
    data = json.loads((ROOT / "docs/data/library-speed.json").read_text())
    rows = {(r["what"], r["joints"], r["start"]): r for r in data["next_to_ruckig"] if r["limits"] == "jerk" and not r["disturbed"]}
    labels = ["Rest → rest", "Moving → rest", "Moving → moving", "Follow", "Replan", "Sample"]
    for name, theme in THEMES.items():
        apply_theme(plt, theme, 10)
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), dpi=150, sharey=True)
        fig.subplots_adjust(left=.18, right=.97, top=.75, bottom=.12, wspace=.12)
        fig.text(.035, .91, "Calls with a jerk limit", weight="bold", size=15)
        fig.text(.035, .845, "Median (circle) and p99 (bar), log µs. Triangle at 0.02 µs for values at or below clock cost.", color=theme["text2"])
        for n, ax in zip((1, 7), axes):
            ax.set_title("One joint" if n == 1 else "Seven joints", loc="left", weight="bold", size=11)
            ax.set_xscale("log")
            ax.set_xlim(.007, 10)
            ax.set_xticks([.01, .03, .1, .3, 1, 3, 10], ["0.01", "0.03", "0.1", "0.3", "1", "3", "10"])
            ax.set_yticks(range(6), labels)
            ax.set_ylim(5.5, -.5)
            ax.grid(axis="x", color=theme["grid"])
            ax.tick_params(length=0, pad=6)
            ax.spines[["left", "bottom"]].set_visible(False)
            calls = [("plan", s, "") for s in ("rest", "moving", "through")]
            calls += [("loop", "rest", "_follows"), ("loop", "rest", "_plans"), ("batch" if n > 1 else "sample", "moving", "")]
            for i, (what, start, suffix) in enumerate(calls):
                for side, offset, color in zip(("library", "ruckig"), (-.16, .16), theme["series"]):
                    row = rows[what, n, start][side + suffix]
                    x, y = np.median(row["median_ns"]) / 1000, row["p99_ns"] / 1000
                    floor = rows[what, n, start]["clock_ns"] / 1000
                    ax.plot([max(x, floor), max(y, floor)], [i + offset] * 2, color=color, linewidth=1.6)
                    ax.plot(max(y, floor), i + offset, "|", color=color, markersize=8, markeredgewidth=1.6)
                    ax.plot(max(x, floor), i + offset, "<" if x <= floor else "o", color=color, markersize=5)
        handles = [plt.Line2D([], [], color=c, marker="o", label=s) for c, s in zip(theme["series"], ("Library", "Ruckig"))]
        fig.legend(handles=handles, loc="upper right", bbox_to_anchor=(.98, .97), ncol=2, frameon=False)
        save(fig, f"timings-{name}.png", theme)


def front_page_main():
    """The closed-form solvers, using the medians on inputs both solvers answered."""
    results = json.loads((ROOT / "docs" / "data" / "benchmark-native.json").read_text())
    names = {"velocity": "Change of speed", "position": "Move, rest to rest", "scurve": "Change of speed, jerk limit",
             "position_jerk": "Move, rest to rest, jerk limit", "brake": "Emergency stop, jerk limit"}
    rows = [(names[p["phase"]], p["rattle_ns"], p["ruckig_ns"])
            for p in results["phases"]]
    top = max(max(row[1:]) for row in rows)
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(10, 4.3), dpi=140)
        fig.subplots_adjust(left=.235, right=.965, top=.74, bottom=.03)
        colours = theme["series"][:2]
        for i, (_, *values) in enumerate(rows):
            for offset, value, colour in zip((-.19, .19), values, colours):
                ax.barh(i + offset, value, height=.34, color=colour)
                ax.text(value + .01 * top, i + offset, f"{value:.{0 if value >= 9.95 else 1}f} ns", va="center", fontsize=10)
        ax.set_xlim(0, 1.08 * top)
        ax.set_ylim(len(rows) - .5, -.5)
        ax.set_yticks(range(len(rows)), [row[0] for row in rows])
        ax.set_xticks([])
        ax.tick_params(axis="y", length=0, labelcolor=theme["text"])
        ax.spines["bottom"].set_visible(False)
        ax.text(0, 1.115, "Closed-form solvers", transform=ax.transAxes, fontsize=13, fontweight="bold")
        ax.text(0, 1.035, "the solver alone, nanoseconds a call", transform=ax.transAxes, fontsize=10, color=theme["text2"])
        handles = [plt.Rectangle((0, 0), 1, 1, color=c, label=n) for c, n in zip(colours, ("proved binary", "Ruckig"))]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.225, 1.0), ncol=2, frameon=False, fontsize=11)
        save(fig, f"speed-{name}.png", theme)


# ---------------------------------------------------------------------------
# Spec animations
# ---------------------------------------------------------------------------

FPS = 20


def fastest(v0, vf, a_max, a_min):
    """spec: fastest. Full acceleration up, or full braking down."""
    a = a_max if vf >= v0 else a_min
    return a, (vf - v0) / a


def with_duration(t_f, v0, vf, a_max, a_min):
    """spec: with_duration. One constant acceleration that arrives at exactly t_f."""
    a = (vf - v0) / t_f
    return (a, t_f) if a_min <= a <= a_max else None


def frame_axes(fig, ax, title, caption, theme):
    ax.grid(True, color=theme["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    fig.text(0.09, 0.945, title, color=theme["text"], fontsize=13, va="center")
    fig.text(0.09, 0.895, caption, color=theme["text2"], fontsize=10, va="center")


def optimal_gif(theme_name, theme):
    v0, vf, a_max, a_min = -0.5, 2.0, 1.0, -1.5
    a_star, t_star = fastest(v0, vf, a_max, a_min)
    horizon = 2.2 * t_star
    t = np.linspace(0, horizon, 400)

    # Random accelerations within the limits, held at vf once they get there (u = 0 is allowed).
    rng = np.random.default_rng(7)
    others = []
    for _ in range(6):
        knots = rng.uniform(0.25, 0.95, 12) * a_max  # always within [a_min, a_max]
        u = np.repeat(knots, len(t) // 12 + 1)[: len(t)]
        v = v0 + np.concatenate([[0], np.cumsum(u[:-1] * np.diff(t))])
        hit = np.argmax(v >= vf) if (v >= vf).any() else len(v)
        v[hit:] = vf
        others.append((v, t[hit] if hit < len(t) else None))

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "No acceleration within the limits reaches the target sooner",
               "shaded: every velocity the limits can reach by then     grey: other profiles within the limits", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(-3.5, 3.2)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(vf, color=theme["text2"], linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, vf + 0.12, "target velocity", color=theme["text2"], ha="right", fontsize=10)
    ax.axvline(t_star, color=theme["grid"], linewidth=1)
    ax.text(t_star + 0.04, -3.3, "T*", color=theme["text2"], fontsize=11)

    cone = [None]
    lines = [ax.plot([], [], color=theme["text2"], linewidth=1.2, alpha=0.55)[0] for _ in others]
    (best,) = ax.plot([], [], color=theme["series"][0], linewidth=2.5, solid_capstyle="round")
    (dot,) = ax.plot([], [], "o", color=theme["series"][0], markersize=9,
                     markeredgecolor=theme["surface"], markeredgewidth=2)
    label = ax.text(0, 0, "", color=theme["text"], fontsize=10)
    arrivals = [ax.plot([], [], "o", color=theme["text2"], markersize=6)[0] for _ in others]
    v_best = np.where(t <= t_star, v0 + a_star * t, vf)

    n = int(FPS * 4.5)
    hold = int(FPS * 2)

    def draw(k):
        i = min(len(t) - 1, int(len(t) * min(k, n) / n))
        if cone[0] is not None:
            cone[0].remove()
        cone[0] = ax.fill_between(t[: i + 1], v0 + a_min * t[: i + 1], v0 + a_max * t[: i + 1],
                                  color=theme["cone"], alpha=0.6, linewidth=0)
        for line, arrival, (v, t_hit) in zip(lines, arrivals, others):
            line.set_data(t[: i + 1], v[: i + 1])
            if t_hit is not None and t[i] >= t_hit:
                arrival.set_data([t_hit], [vf])
        best.set_data(t[: i + 1], v_best[: i + 1])
        dot.set_data([t[i]], [v_best[i]])
        if t[i] >= t_star:
            label.set_position((t_star - 0.08, vf + 0.3))
            label.set_ha("right")
            label.set_text(f"fastest: full acceleration, T* = {t_star:.2f} s")
        return []

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(
        MEDIA / f"optimal-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def sync_gif(theme_name, theme):
    axes = [  # (name, v0, vf, a_max, a_min)
        ("joint 1", 0.0, 1.5, 2.0, -2.0),
        ("joint 2", 1.0, -0.8, 1.5, -1.0),
        ("joint 3", -0.4, 0.6, 0.6, -0.6),
    ]
    fast = [fastest(*ax_[1:]) for ax_ in axes]
    t_sync = max(t for _, t in fast)
    sync = [with_duration(t_sync, *ax_[1:]) for ax_ in axes]
    horizon = 1.25 * t_sync
    t = np.linspace(0, horizon, 300)

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.86, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "Three axes, synchronized to finish together",
               "dashed: each axis alone, as fast as possible     solid: synchronized with with_duration", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(-1.3, 2.0)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axvline(t_sync, color=theme["grid"], linewidth=1)
    ax.text(t_sync + 0.03, -1.22, "all done", color=theme["text2"], fontsize=10)

    profiles = []
    for (name, v0, vf, *_), (a_f, t_f), (a_s, _), color in zip(axes, fast, sync, theme["series"]):
        vfast = np.where(t <= t_f, v0 + a_f * t, vf)
        vsync = np.where(t <= t_sync, v0 + a_s * t, vf)
        (lf,) = ax.plot([], [], color=color, linewidth=1.5, linestyle=(0, (3, 3)), alpha=0.7)
        (ls,) = ax.plot([], [], color=color, linewidth=2.5, solid_capstyle="round")
        (dot,) = ax.plot([], [], "o", color=color, markersize=8,
                         markeredgecolor=theme["surface"], markeredgewidth=2)
        ax.text(horizon * 1.01, vf, name, color=theme["text"], va="center", fontsize=10, clip_on=False)
        profiles.append((vfast, vsync, lf, ls, dot))

    n = int(FPS * 4)
    hold = int(FPS * 2)

    def draw(k):
        i = min(len(t) - 1, int(len(t) * min(k, n) / n))
        for vfast, vsync, lf, ls, dot in profiles:
            lf.set_data(t[: i + 1], vfast[: i + 1])
            ls.set_data(t[: i + 1], vsync[: i + 1])
            dot.set_data([t[i]], [vsync[i]])
        return []

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(
        MEDIA / f"sync-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def position_t_star(D, v_max, a_max):
    """docs/math.md, chapter 2: a triangle if v_max is never reached, else a trapezoid."""
    return 2 * np.sqrt(D / a_max) if D <= v_max ** 2 / a_max else D / v_max + v_max / a_max


def trapezoid_gif(theme_name, theme):
    v_max, a_max = 1.0, 1.0
    distances = np.concatenate([np.linspace(0.05, 4.0, int(FPS * 4)), np.full(FPS * 2, 4.0)])
    horizon = position_t_star(4.0, v_max, a_max) * 1.05

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "The fastest move: a triangle, then a trapezoid",
               "shaded area: the distance covered     proved time-optimal in Lean", theme)
    ax.set_xlim(0, horizon)
    ax.set_ylim(0, 1.45)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(v_max, color=theme["text2"], linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, v_max + 0.04, "velocity limit", color=theme["text2"], ha="right", fontsize=10)
    fill = [None]
    (line,) = ax.plot([], [], color=theme["series"][0], linewidth=2.5, solid_joinstyle="round")
    label = ax.text(0, 0, "", color=theme["text"], fontsize=10)

    def draw(k):
        D = distances[k]
        T = position_t_star(D, v_max, a_max)
        t = np.linspace(0, T, 300)
        v = np.minimum(v_max, np.minimum(a_max * t, a_max * (T - t)))
        if fill[0] is not None:
            fill[0].remove()
        fill[0] = ax.fill_between(t, 0, v, color=theme["cone"], alpha=0.8, linewidth=0)
        line.set_data(t, v)
        shape = "triangle" if D <= v_max ** 2 / a_max else "trapezoid"
        label.set_position((0.12, 1.22))
        label.set_text(f"{shape}\nD = {D:.2f} m, T* = {T:.2f} s")
        return []

    FuncAnimation(fig, draw, frames=len(distances), interval=1000 / FPS).save(
        MEDIA / f"trapezoid-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def animate_main():
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        optimal_gif(theme_name, theme)
        sync_gif(theme_name, theme)
        trapezoid_gif(theme_name, theme)


# ---------------------------------------------------------------------------
# The two figures of docs/math.md, chapter 1
# ---------------------------------------------------------------------------

def change_time(x, a_max, e):
    """tau: the time of a change of speed by x >= 0, with e = 1/J."""
    return x / a_max + a_max * e if x >= a_max ** 2 * e else 2 * np.sqrt(x * e)


def change_speed(s, x, a_max, e):
    """The speed gained s seconds after the start of a change by x."""
    T = change_time(x, a_max, e)
    s = np.clip(s, 0, T)
    ramp = min(a_max * e, T / 2)
    first = np.minimum(s, T / 2)
    half = first ** 2 / (2 * e) if e and ramp == T / 2 else np.where(
        first < ramp, first ** 2 / (2 * e) if e else 0, a_max * (first - ramp / 2))
    return np.where(s <= T / 2, half, x - np.interp(T - s, s, half)) if e else a_max * s


def ramps_png(theme_name, theme):
    v_max, a_max, D = 1.0, 2.0, 1.5
    fig, ax = plt.subplots(figsize=(8, 3.9), dpi=130)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.95, bottom=0.14)
    ax.grid(color=theme["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for J, color, y in ((np.inf, theme["series"][0], 0.80), (10., theme["series"][1], 0.58), (4., theme["series"][2], 0.36)):
        e = 1 / J
        tau = change_time(v_max, a_max, e)
        T = D / v_max + tau
        t = np.linspace(0, T, 4001)
        up = change_speed(t, v_max, a_max, e)
        v = np.minimum(up, up[::-1])
        ax.plot(t, v, color=color, linewidth=2)
        name = "no jerk limit" if J == np.inf else f"J = {J:g}"
        ax.plot([2.62, 2.70], [y, y], color=color, linewidth=2)
        ax.text(2.75, y, f"{name}\n{D:g} + {v_max / a_max:g} + {a_max * e:g} = {T:g} s", va="center", fontsize=11)
    ax.text(2.62, 0.95, "T = D/V + V/A + A/J", fontsize=11)
    ax.set_xlim(0, 3.6)
    ax.set_xticks(np.arange(0, 2.6, 0.5))
    ax.set_ylim(0, 1.08)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("speed [m/s]")
    save(fig, f"ramps-{theme_name}.png", theme)


def tie_times(e, d):
    """The least times from 1 m/s to 2 m/s over the ways d, with V = 3 and A = 1, for ways that need no hold at V."""
    v0, vf, v_max, a_max = 1., 2., 3., 1.
    def way(w):
        return (v0 + w) / 2 * change_time(abs(w - v0), a_max, e) + (w + vf) / 2 * change_time(abs(w - vf), a_max, e)
    def time(w):
        return change_time(abs(w - v0), a_max, e) + change_time(abs(w - vf), a_max, e)
    direct = way(vf)
    # Beyond the direct change the way grows with the peak. Short of it the joint first slows down, and the way falls again
    # once the trough is low enough: the first level behind the crest.
    lows = np.linspace(v0, -v_max, 60001)
    ways = np.array([way(w) for w in lows])
    crest = int(np.argmax(ways))
    highs = np.linspace(vf, v_max, 6001)
    tops = np.array([way(w) for w in highs])
    d = list(d)
    if any(not ways[-1] <= x <= tops[-1] for x in d):
        raise ValueError(f"only for ways from {ways[-1]:g} to {tops[-1]:g} m: beyond them the motion holds its speed")
    return [time(np.interp(x, tops, highs)) if x >= direct
            else time(np.interp(-x, -ways[crest:], lows[crest:])) for x in d], direct


def tie_png(theme_name, theme):
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.95, bottom=0.13)
    ax.grid(color=theme["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for J, color in ((np.inf, theme["series"][0]), (10., theme["series"][1]), (2., theme["series"][2])):
        e = 1 / J
        direct = tie_times(e, [])[1]
        left, right = np.linspace(1.0, direct - 1e-9, 120), np.linspace(direct, 2.6, 80)
        ax.plot(left, tie_times(e, left)[0], color=color, linewidth=2)
        ax.plot(right, tie_times(e, right)[0], color=color, linewidth=2)
        at = [tie_times(e, [d])[0][0] for d in (direct - 1e-9, direct)]
        ax.plot([direct] * 2, at, color=color, linewidth=1.2, linestyle=(0, (2, 3)))
        ax.plot([direct], at[1:], "o", color=color, markersize=8, markeredgecolor=theme["surface"], markeredgewidth=2)
        name = "no jerk limit" if J == np.inf else f"J = {J:g}"
        ax.text(1.02, {np.inf: 4.6, 10.: 5.8, 2.: 6.65}[J], name, fontsize=11)
        ax.plot([1.5], [tie_times(e, [1.5])[0][0]], "o", color=color, markersize=8,
                markeredgecolor=theme["surface"], markeredgewidth=2)
    ax.axvline(1.5, color=theme["text2"], linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    ax.set_xlim(1.0, 2.6)
    ax.set_ylim(0, 7.6)
    ax.set_xlabel("way D [m]")
    ax.set_ylabel("least time [s]")
    save(fig, f"tie-{theme_name}.png", theme)


def one_idea_main():
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        ramps_png(theme_name, theme)
        tie_png(theme_name, theme)


# ---------------------------------------------------------------------------
# Progress matrix
# ---------------------------------------------------------------------------

STATES = {  # glyph, legend label
    "done": ("✓", "done"),
    "partial": ("◐", "partly"),
    "next": ("→", "next"),
    "planned": ("○", "planned"),
    "na": ("–", "not applicable"),
}


def load_status_config(path=ROOT / "docs" / "data" / "status.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


def snapshots(cfg):
    """The matrix after each milestone: (milestone, {cell: (state, note)}, changed cells)."""
    cells, out = {}, []
    for m in cfg["milestone"]:
        m = dict(m, commit="this commit" if m["commit"] == "next" else m["commit"])
        changed = set()
        for key, val in m["set"].items():
            state, _, note = (x.strip() for x in val.partition("|"))
            assert state in STATES, f"{m['commit']}: unknown state {state!r}"
            cells[key] = (state, note)
            changed.add(key)
        out.append((m, dict(cells), changed))
    return out


def status_heights(cfg):
    """Keep each row tall enough for its longest note throughout the history."""
    heights = {p["id"]: 0.95 for p in cfg["phase"]}
    for milestone in cfg["milestone"]:
        for key, value in milestone["set"].items():
            row = key.split(".")[0]
            lines = textwrap.wrap(value.partition("|")[2].strip(), width=40)
            heights[row] = max(heights[row], 0.32 + 0.15 * len(lines))
    return heights


def draw_status_matrix(ax, cfg, heights, cells, changed, title, subtitle, theme):
    ax.clear()
    ax.set_axis_off()
    cols, phases = cfg["columns"], [p for p in cfg["phase"] if any(f"{p['id']}.{c}" in cells for c in cfg["columns"])]
    W, H = ax.figure.get_size_inches()
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.text(0.1, H - 0.28, title, fontsize=15, color=theme["text"], va="center")
    ax.text(0.1, H - 0.82, textwrap.fill(subtitle, width=200), fontsize=10.5, color=theme["text2"], va="center")
    x0, cw, top = 4.4, (W - 4.5) / len(cols), H - 1.45
    for j, t in enumerate(cfg["column_titles"]):
        ax.text(x0 + j * cw + cw / 2, top, t, fontsize=11, color=theme["text2"], ha="center", va="center")
    bottom = top - 0.3
    for p in phases:
        row_h = heights[p["id"]]
        bottom -= row_h
        y = bottom + row_h / 2
        ax.text(0.1, y, p["name"], fontsize=10.5, color=theme["text"], va="center")
        for j, c in enumerate(cols):
            state, note = cells.get(f"{p['id']}.{c}", ("planned", ""))
            fill, ink = theme["states"][state]
            glyph, _ = STATES[state]
            key = f"{p['id']}.{c}"
            ax.add_patch(FancyBboxPatch((x0 + j * cw + 0.06, bottom + 0.09), cw - 0.12, row_h - 0.18,
                                        boxstyle="round,pad=0,rounding_size=0.08", facecolor=fill,
                                        edgecolor=theme["text"] if key in changed else (theme["grid"] if state == "na" else fill),
                                        linewidth=2.2 if key in changed else 1))
            ax.text(x0 + j * cw + 0.22, y, glyph, fontsize=13, color=ink, va="center", fontweight="bold")
            ax.text(x0 + j * cw + 0.5, y, textwrap.fill(note, width=40),
                    fontsize=8.5, color=theme["text"], va="center", linespacing=1.15)
    lx = x0
    for state in ("done", "partial", "next", "planned"):
        fill, ink = theme["states"][state]
        glyph, label = STATES[state]
        ax.text(lx, 0.3, glyph, fontsize=12, color=ink, va="center", fontweight="bold")
        ax.text(lx + 0.3, 0.3, label, fontsize=10, color=theme["text2"], va="center")
        lx += 1.6
    ax.text(W - 0.1, 0.3, "outlined: changed by this commit", fontsize=10, color=theme["text2"], va="center",
            ha="right")


def status_main():
    cfg = load_status_config()
    snaps = snapshots(cfg)
    heights = status_heights(cfg)
    W, H = 21.0, 1.45 + sum(heights.values()) + 0.95
    # One frame per milestone for 1.5 seconds, six seconds for the last.
    frames = list(range(len(snaps))) + [len(snaps) - 1] * 3
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig = plt.figure(figsize=(W, H), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
        last, cells, changed = snaps[-1]
        draw_status_matrix(ax, cfg, heights, cells, changed, "Progress: spec → Lean → verified binary → test evidence",
             f"latest: {last['commit']} · {last['label']}", theme)
        fig.savefig(MEDIA / f"status-{theme_name}.png", facecolor=theme["surface"])

        def frame(k):
            m, cells, changed = snaps[k]
            draw_status_matrix(ax, cfg, heights, cells, changed, f"Commit {k + 1} of {len(snaps)}: {m['commit']}", m["label"], theme)

        FuncAnimation(fig, frame, frames=frames).save(MEDIA / f"status-history-{theme_name}.gif",
                                                       writer=PillowWriter(fps=2 / 3))
        plt.close(fig)


MODES = {"performance": performance_main, "animate": animate_main, "one-idea": one_idea_main, "status": status_main, "front-page": front_page_main}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        sys.exit(__doc__)
    MODES[sys.argv[1]]()
