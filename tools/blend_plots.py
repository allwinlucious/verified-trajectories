"""Figures for the blend results (docs/media/blend-*.png), and the full-speed jerk-limited construction.

    docker compose run --rm py python tools/blend_plots.py

Units V = A = 1, so J is in A²/V and times are in V/A.

- `full_speed_extra(theta, J)`: a jerk-limited blend that never slows down. It turns at full speed with the turn rate
  w raised from 0 as fast as the jerk limit allows (V·√(w'² + w⁴) = J), held at A/V and lowered again, twice (θ/2,
  straight, θ/2). Returns its zone time minus the proved no-jerk optimum's, the lower bound `BlendJerk.jerkZone_lower`.
- Figure blend-jerk.png: that gap against the direct numerical optimum (tools/blend_ocp_jerk.py), as J grows.
- Figure blend-above-120.png: above 120° the fastest blend leaves the full-speed circle in velocity space.
"""
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402
from scipy.optimize import brentq  # noqa: E402

SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894"]
OUT = "docs/media"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
})


def _ramp(J, w_cap):
    """Turn rate raised as fast as the jerk limit allows, from 0 to w_cap: time, angle turned, dense solution."""
    rhs = lambda t, y: [y[1], np.sqrt(max(J ** 2 - y[1] ** 4, 0.0))]
    hit = lambda t, y: y[1] - w_cap
    hit.terminal = True
    s = solve_ivp(rhs, [0, 100], [0.0, 0.0], events=hit, dense_output=True, rtol=1e-11, atol=1e-13)
    return s.t[-1], s.y[0][-1], s.sol


def full_speed_extra(theta, J):
    """Zone time of the full-speed jerk-limited blend minus the no-jerk optimum (V = A = 1, J > 1)."""
    half = theta / 2
    if 2 * _ramp(J, 1.0)[1] <= half:
        w = 1.0
    else:
        w = brentq(lambda x: 2 * _ramp(J, x)[1] - half, 1e-6, 1 - 1e-12)
    tr, ph, sol = _ramp(J, w)
    hold = (half - 2 * ph) / w

    def heading(t):  # first half-turn, from -θ/2 to 0
        if t < tr:
            return -half + sol(t)[0]
        if t < tr + hold:
            return -half + ph + w * (t - tr)
        u = 2 * tr + hold - t
        return -sol(u)[0] if u > 0 else 0.0

    th_half = 2 * tr + hold
    ts = np.linspace(0, th_half, 20001)
    X = 2 * np.trapezoid([np.cos(heading(t)) for t in ts], ts)
    return 2 * th_half - X - (theta - 2 * np.sin(theta / 2))


def caption(fig, title, text):
    fig.text(0.07, 0.95, title, color=TEXT, fontsize=13, va="center")
    fig.text(0.07, 0.905, text, color=TEXT2, fontsize=10, va="center")


def jerk_figure():
    from blend_ocp_jerk import solve, no_jerk_bound
    Js = np.geomspace(1.2, 40, 40)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), dpi=100, sharey=True)
    for ax, (deg, r) in zip(axes, [(60, 2.0), (90, 3.0)]):
        th = np.radians(deg)
        ax.plot(Js, [full_speed_extra(th, J) for J in Js], color=SERIES[0], linewidth=2)
        pts = []
        for J in (1.5, 2, 4, 8, 20):
            T, L, _, _ = solve(th, r, J)
            pts.append((J, T - no_jerk_bound(th, r, L)))
        ax.plot(*zip(*pts), "o", color=SERIES[1], markersize=8, markeredgecolor=SURFACE, markeredgewidth=2)
        ax.axhline(0, color=TEXT2, linewidth=1)
        ax.set_xscale("log")
        ax.set_xlabel("jerk limit J  (A²/V)")
        ax.grid(True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.set_title(f"θ = {deg}°", color=TEXT, loc="left", fontsize=12)
        ax.annotate("full-speed construction", (Js[6], full_speed_extra(th, Js[6])), xytext=(12, 10),
                    textcoords="offset points", color=TEXT, fontsize=10)
        ax.annotate("numerical optimum", pts[2], xytext=(10, 12), textcoords="offset points", color=TEXT, fontsize=10)
        ax.text(Js[0], 0.005, "proved lower bound (jerkZone_lower)", color=TEXT2, fontsize=10, va="bottom")
        ax.set_xticks([1.5, 2, 5, 10, 20, 40], ["1.5", "2", "5", "10", "20", "40"])
        ax.minorticks_off()
    axes[0].set_ylabel("time above the no-jerk optimum  (V/A)")
    caption(fig, "With the jerk limit, the fastest blend still runs at full speed",
            "Turning as fast as the jerk limit allows matches the direct numerical optimum, and its extra time "
            "falls like A/J.")
    fig.subplots_adjust(top=0.82, bottom=0.13, left=0.07, right=0.98, wspace=0.08)
    fig.savefig(f"{OUT}/blend-jerk.png")


def above_120_figure():
    from blend_fast import catenary_table
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 5.6), dpi=100)
    tab = catenary_table([150, 165, 178])
    for k, deg in enumerate((150, 165, 178)):
        th = np.radians(deg)
        c, s = np.cos(th / 2), np.sin(th / 2)
        D, q0, phi1, C, y0 = tab[deg]
        yy = np.linspace(-q0 * s, -np.sin(phi1), 300)
        xx = 1 - C * np.cosh((yy - y0) / C)
        ang = np.concatenate([[-deg / 2], np.degrees(np.arctan2(yy, xx)), [-np.degrees(phi1), 0]])
        spd = np.concatenate([[1.0], np.hypot(xx, yy), [1.0, 1.0]])
        ang, spd = np.concatenate([ang, -ang[::-1]]), np.concatenate([spd, spd[::-1]])
        ax.plot(ang, spd, color=SERIES[k], linewidth=2)
        i = int(np.argmin(spd))
        ax.annotate(f"θ = {deg}°", (ang[i], spd[i]), xytext=(8, -14), textcoords="offset points", color=TEXT, fontsize=10)
    ax.axhline(1, color=TEXT2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(0, 1.004, "full speed, the optimum below 120°", color=TEXT2, fontsize=10, ha="center", va="bottom")
    ax.set_xlabel("direction of motion, from the bisector  (degrees)")
    ax.set_ylabel("speed  (V)")
    ax.set_ylim(0.835, 1.03)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("speed through the turn", color=TEXT, loc="left", fontsize=12)
    degs = list(range(121, 179))
    tab = catenary_table(degs)
    saved = [(np.radians(d) - 2 * np.sin(np.radians(d) / 2) - tab[d][0]) for d in degs]
    bx.plot(degs, saved, color=SERIES[0], linewidth=2)
    bx.grid(True, color=GRID, linewidth=0.8)
    bx.set_axisbelow(True)
    bx.set_xlabel("corner angle θ  (degrees)")
    bx.set_ylabel("time saved over the full-speed blend  (V/A)")
    bx.set_title("the saving starts at exactly 120°", color=TEXT, loc="left", fontsize=12)
    caption(fig, "Above 120°, the fastest blend slows down slightly",
            "In a zone the turn fits in: brake a little on the leg, turn along a catenary in velocity space, join full "
            "speed. It never stops.")
    fig.subplots_adjust(top=0.82, bottom=0.12, left=0.07, right=0.98, wspace=0.22)
    fig.savefig(f"{OUT}/blend-above-120.png")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "tools")
    above_120_figure()
    jerk_figure()
