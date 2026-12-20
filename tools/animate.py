"""Animations for the README (docs/media/*.gif).

    docker compose run --rm py python tools/animate.py

They illustrate the spec with its exact formulas, the ones the Lean proof is about. They are not output of
the verified implementation; once that exists, its results replace these numbers.
"""
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402

# Validated default palette (light surface): categorical slots 1-3, text inks, recessive grid.
SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894"]
CONE = "#cce3fd"
OUT = "docs/media"
FPS = 20

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
})


def fastest(v0, vf, a_max, a_min):
    """spec: fastest. Full acceleration up, or full braking down."""
    a = a_max if vf >= v0 else a_min
    return a, (vf - v0) / a


def with_duration(t_f, v0, vf, a_max, a_min):
    """spec: with_duration. One constant acceleration that arrives at exactly t_f."""
    a = (vf - v0) / t_f
    return (a, t_f) if a_min <= a <= a_max else None


def frame_axes(fig, ax, title, caption):
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    fig.text(0.09, 0.945, title, color=TEXT, fontsize=13, va="center")
    fig.text(0.09, 0.895, caption, color=TEXT2, fontsize=10, va="center")


def optimal_gif():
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
               "shaded: every velocity the limits can reach by then     grey: other profiles within the limits")
    ax.set_xlim(0, horizon)
    ax.set_ylim(-3.5, 3.2)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(vf, color=TEXT2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, vf + 0.12, "target velocity", color=TEXT2, ha="right", fontsize=10)
    ax.axvline(t_star, color=GRID, linewidth=1)
    ax.text(t_star + 0.04, -3.3, "T*", color=TEXT2, fontsize=11)

    cone = [None]
    lines = [ax.plot([], [], color=TEXT2, linewidth=1.2, alpha=0.55)[0] for _ in others]
    (best,) = ax.plot([], [], color=SERIES[0], linewidth=2.5, solid_capstyle="round")
    (dot,) = ax.plot([], [], "o", color=SERIES[0], markersize=9, markeredgecolor=SURFACE, markeredgewidth=2)
    label = ax.text(0, 0, "", color=TEXT, fontsize=10)
    arrivals = [ax.plot([], [], "o", color=TEXT2, markersize=6)[0] for _ in others]
    v_best = np.where(t <= t_star, v0 + a_star * t, vf)

    n = int(FPS * 4.5)
    hold = int(FPS * 2)

    def draw(k):
        i = min(len(t) - 1, int(len(t) * min(k, n) / n))
        if cone[0] is not None:
            cone[0].remove()
        cone[0] = ax.fill_between(t[: i + 1], v0 + a_min * t[: i + 1], v0 + a_max * t[: i + 1],
                                  color=CONE, alpha=0.6, linewidth=0)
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

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(f"{OUT}/optimal.gif",
                                                                      writer=PillowWriter(fps=FPS))
    plt.close(fig)


def sync_gif():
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
               "dashed: each axis alone, as fast as possible     solid: synchronized with with_duration")
    ax.set_xlim(0, horizon)
    ax.set_ylim(-1.3, 2.0)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axvline(t_sync, color=GRID, linewidth=1)
    ax.text(t_sync + 0.03, -1.22, "all done", color=TEXT2, fontsize=10)

    profiles = []
    for (name, v0, vf, *_), (a_f, t_f), (a_s, _), color in zip(axes, fast, sync, SERIES):
        vfast = np.where(t <= t_f, v0 + a_f * t, vf)
        vsync = np.where(t <= t_sync, v0 + a_s * t, vf)
        (lf,) = ax.plot([], [], color=color, linewidth=1.5, linestyle=(0, (3, 3)), alpha=0.7)
        (ls,) = ax.plot([], [], color=color, linewidth=2.5, solid_capstyle="round")
        (dot,) = ax.plot([], [], "o", color=color, markersize=8, markeredgecolor=SURFACE, markeredgewidth=2)
        ax.text(horizon * 1.01, vf, name, color=TEXT, va="center", fontsize=10, clip_on=False)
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

    FuncAnimation(fig, draw, frames=n + hold, interval=1000 / FPS).save(f"{OUT}/sync.gif",
                                                                      writer=PillowWriter(fps=FPS))
    plt.close(fig)


def position_t_star(D, v_max, a_max):
    """spec/position-1dof.md: a triangle if v_max is never reached, else a trapezoid."""
    return 2 * np.sqrt(D / a_max) if D <= v_max ** 2 / a_max else D / v_max + v_max / a_max


def trapezoid_gif():
    v_max, a_max = 1.0, 1.0
    distances = np.concatenate([np.linspace(0.05, 4.0, int(FPS * 4)), np.full(FPS * 2, 4.0)])
    horizon = position_t_star(4.0, v_max, a_max) * 1.05

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.85, bottom=0.13)
    frame_axes(fig, ax, "The fastest move: a triangle, then a trapezoid",
               "shaded area: the distance covered     proved time-optimal in Lean")
    ax.set_xlim(0, horizon)
    ax.set_ylim(0, 1.45)
    ax.set_xlabel("time [s]")
    ax.set_ylabel("velocity [m/s]")
    ax.axhline(v_max, color=TEXT2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(horizon * 0.995, v_max + 0.04, "velocity limit", color=TEXT2, ha="right", fontsize=10)
    fill = [None]
    (line,) = ax.plot([], [], color=SERIES[0], linewidth=2.5, solid_joinstyle="round")
    label = ax.text(0, 0, "", color=TEXT, fontsize=10)

    def draw(k):
        D = distances[k]
        T = position_t_star(D, v_max, a_max)
        t = np.linspace(0, T, 300)
        v = np.minimum(v_max, np.minimum(a_max * t, a_max * (T - t)))
        if fill[0] is not None:
            fill[0].remove()
        fill[0] = ax.fill_between(t, 0, v, color=CONE, alpha=0.8, linewidth=0)
        line.set_data(t, v)
        shape = "triangle" if D <= v_max ** 2 / a_max else "trapezoid"
        label.set_position((0.12, 1.22))
        label.set_text(f"{shape}\nD = {D:.2f} m, T* = {T:.2f} s")
        return []

    FuncAnimation(fig, draw, frames=len(distances), interval=1000 / FPS).save(f"{OUT}/trapezoid.gif",
                                                                              writer=PillowWriter(fps=FPS))
    plt.close(fig)


if __name__ == "__main__":
    optimal_gif()
    sync_gif()
    trapezoid_gif()
