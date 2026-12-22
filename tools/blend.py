"""Blends through a corner (spec/blend.md): a numerical check of the claims, and the README animation.

    docker compose run --rm py python tools/blend.py            # check, then write docs/media/blend-light.gif and blend-dark.gif

Both blends below run at full speed and never turn tighter than radius ρ (= R, or v_max / ω):
- tangent arc: follow AB, one arc of radius ρ tangent to both lines, follow BC (the usual blend);
- arc–straight–arc: turn by θ/2 at once, go straight parallel to the chord, turn by θ/2 (the proved optimum).
"""
import sys
from math import cos, sin, tan, pi

import numpy as np

sys.path.insert(0, "tools")
from animate import FPS, OUT, frame_axes, plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from theme import THEMES, apply_theme  # noqa: E402


def simulate(theta, L, rho, v, kind, n=20000):
    c, s = cos(theta / 2), sin(theta / 2)
    w = v / rho  # heading rate on the arcs
    if kind == "tangent":  # straight, arc θ, straight
        straight = L - rho * tan(theta / 2)
        prog = [(straight / v, 0.0), (rho * theta / v, w), (straight / v, 0.0)]
    else:  # arc θ/2, straight, arc θ/2
        prog = [(rho * theta / 2 / v, w), ((2 * L * c - 2 * rho * s) / v, 0.0), (rho * theta / 2 / v, w)]
    T = sum(d for d, _ in prog)
    t = np.linspace(0, T, n)
    x, y, phi = np.empty_like(t), np.empty_like(t), np.empty_like(t)
    t0, x0, y0, p0 = 0.0, -L * c, L * s, -theta / 2
    for k, (d, r) in enumerate(prog):  # exact closed form on each straight and arc
        m = (t >= t0) & ((t < t0 + d) | (k == len(prog) - 1))
        tau = t[m] - t0
        phi[m] = p0 + r * tau
        if r == 0:
            x[m], y[m] = x0 + v * tau * cos(p0), y0 + v * tau * sin(p0)
        else:
            x[m] = x0 + v / r * (np.sin(p0 + r * tau) - sin(p0))
            y[m] = y0 - v / r * (np.cos(p0 + r * tau) - cos(p0))
        p1 = p0 + r * d
        if r == 0:
            x0, y0 = x0 + v * d * cos(p0), y0 + v * d * sin(p0)
        else:
            x0, y0 = x0 + v / r * (sin(p1) - sin(p0)), y0 - v / r * (cos(p1) - cos(p0))
        t0, p0 = t0 + d, p1
    return t, x, y, phi, T


def check():
    rng = np.random.default_rng(3)
    worst_end = worst_t = 0.0
    for _ in range(200):
        theta = rng.uniform(0.05, pi - 0.05)
        rho, v = rng.uniform(0.1, 2), rng.uniform(0.2, 3)
        L = rho * tan(theta / 2) * rng.uniform(1, 4)
        c, s = cos(theta / 2), sin(theta / 2)
        t_star = (2 * L * c - 2 * rho * s + rho * theta) / v
        for kind in ("tangent", "optimal"):
            t, x, y, phi, T = simulate(theta, L, rho, v, kind)
            worst_end = max(worst_end, abs(x[-1] - L * c), abs(y[-1] - L * s), abs(phi[-1] - theta / 2))
            if kind == "optimal":
                worst_t = max(worst_t, abs(T - t_star) / t_star)
                d_b = np.min(np.hypot(x, y))
                assert d_b > 0 and abs(d_b - (L * s - rho * (1 - c))) < 1e-6 * L, (d_b, L * s - rho * (1 - c))
            else:
                gain = (T - t_star) * v
                assert gain >= -1e-9 and abs(gain - 2 * (1 - c) * (L - rho * tan(theta / 2))) < 1e-9
    print(f"200 corners: both blends reach C along BC (worst error {worst_end:.1e}); arc-straight-arc takes T* "
          f"(worst {worst_t:.1e}), misses B by L s - rho (1 - c), and beats the tangent arc by 2 (1 - c)(L - rho tan).")


def check_asymmetric():
    """Legs L1 != L2: the straight is the outer tangent of the turning circles at A and C (ROADMAP: asymmetric corners)."""
    rng = np.random.default_rng(5)
    n = worst = 0
    for _ in range(2000):
        theta = rng.uniform(0.05, pi - 0.05)
        rho = rng.uniform(0.1, 2)
        L1, L2 = rho * tan(theta / 2) * rng.uniform(1, 6, 2)
        c, s = cos(theta / 2), sin(theta / 2)
        dx, dy = (L1 + L2) * c - 2 * rho * s, (L2 - L1) * s  # O2 - O1
        ell, psi = float(np.hypot(dx, dy)), float(np.arctan2(dy, dx))
        if abs(psi) > min(theta / 2, pi / 2 - theta / 2):
            continue  # outside the theorem's hypotheses
        n += 1
        # arc -θ/2 -> ψ, straight ℓ at ψ, arc ψ -> θ/2, all on radius ρ (unit speed)
        x = -L1 * c + rho * (sin(psi) + s) + ell * cos(psi) + rho * (s - sin(psi))
        y = L1 * s + rho * (c - cos(psi)) + ell * sin(psi) + rho * (cos(psi) - c)
        worst = max(worst, abs(x - L2 * c), abs(y - L2 * s))
        bound = (L1 + L2) * c * cos(psi) + (L2 - L1) * s * sin(psi) + rho * (theta - sin(theta / 2 - psi) - sin(theta / 2 + psi))
        assert abs(bound - (rho * theta + ell)) < 1e-9, (bound, rho * theta + ell)
    print(f"{n} asymmetric corners: arc-straight-arc reaches C (worst {worst:.1e}), and its time equals the lower bound.")


def gif(theme_name, theme):
    theta, L, rho, v = 2 * pi / 3, 2.0, 0.6, 1.0
    paths = {k: simulate(theta, L, rho, v, k, n=4000) for k in ("tangent", "optimal")}
    T_max = max(p[4] for p in paths.values())
    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=90)
    fig.subplots_adjust(top=0.84, bottom=0.06, left=0.06, right=0.97)
    frame_axes(fig, ax, "The fastest blend is arc – straight – arc",
               "Same speed, same smallest turning radius; the tangent arc arrives later", theme)
    c, s = cos(theta / 2), sin(theta / 2)
    ax.plot([-L * c, 0, L * c], [L * s, 0, L * s], color=theme["grid"], linewidth=2, zorder=1)
    ax.plot([0], [0], "o", color=theme["text2"], markersize=5)
    ax.annotate("B", (0, 0), xytext=(0, -14), textcoords="offset points", ha="center", color=theme["text2"])
    ax.annotate("A", (-L * c, L * s), xytext=(-12, 0), textcoords="offset points", va="center", color=theme["text2"])
    ax.annotate("C", (L * c, L * s), xytext=(8, 0), textcoords="offset points", va="center", color=theme["text2"])
    names = {"tangent": "tangent arc (usual)", "optimal": "arc – straight – arc (proved fastest)"}
    dots, trails = {}, {}
    for (k, (t, x, y, _, T)), col in zip(paths.items(), theme["series"]):
        ax.plot(x, y, color=col, linewidth=2, alpha=0.25)
        trails[k], = ax.plot([], [], color=col, linewidth=2, label=f"{names[k]}: {T:.2f} s")
        dots[k], = ax.plot([], [], "o", color=col, markersize=9,
                           markeredgecolor=theme["surface"], markeredgewidth=2)
    ax.legend(loc="lower right", frameon=False, labelcolor=theme["text"])
    ax.set_aspect("equal")
    ax.set_xlim(-L * c - 0.3, L * c + 0.3)
    ax.set_ylim(-0.6, L * s + 0.25)
    ax.set_xticks([]), ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    frames = int(FPS * (T_max * 1.6 + 1.5))

    def draw(f):
        tau = min(f / FPS / 1.6, T_max)  # slowed down 1.6x
        for k, (t, x, y, _, T) in paths.items():
            i = min(np.searchsorted(t, tau), len(t) - 1)
            trails[k].set_data(x[: i + 1], y[: i + 1])
            dots[k].set_data([x[i]], [y[i]])
        return list(dots.values()) + list(trails.values())

    FuncAnimation(fig, draw, frames=frames, blit=True).save(
        f"{OUT}/blend-{theme_name}.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)
    print(f"wrote {OUT}/blend-{theme_name}.gif")


if __name__ == "__main__":
    check()
    check_asymmetric()
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        gif(theme_name, theme)
