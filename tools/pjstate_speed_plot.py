"""Time per case of position_jerk_state by input class, before and after the speed work.

    python tools/pjstate_speed_plot.py

Writes docs/media/pjstate-speed-{light,dark}.png. The numbers were measured on one native x86-64 cloud machine with the
binaries built from main (before) and from the faster search and arithmetic (after), process startup removed.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from theme import THEMES, apply_theme  # noqa: E402

# class: (microseconds before, microseconds after)
TIMES = {
    "both_triangular": (5974, 58.5),
    "both_saturated": (15676, 252.9),
    "moving_away": (4764, 72.8),
    "overshoot_return": (4856, 48.6),
    "cruise_at_limit": (1556, 32.9),
    "cruise_at_negative_limit": (1576, 26.6),
    "just_reaches_limit": (422, 11.9),
    "direct_ramp": (470, 21.5),
    "zero_same_state": (473, 20.9),
    "zero_rest": (637, 9.3),
    "zero_displacement_loop": (15652, 227.6),
    "duration_gap": (7032, 61.2),
    "acceleration_boundary": (43016, 211.1),
    "away_at_limit": (4170, 51.6),
    "opposite_limits": (545, 17.2),
    "zero_same_negative": (474, 22.2),
    "zero_same_interior": (549, 19.5),
    "direct_below": (6672, 82.4),
    "direct_above": (10233, 148.7),
    "rounded_direct": (11047, 108.7),
    "rest": (26595, 190.1),
    "jerk_limit": (12699, 131.7),
    "isolated_limit": (10844, 129.4),
    "random": (11928, 70.2),
}


def main():
    rows = sorted(TIMES.items(), key=lambda row: row[1][0])
    for name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig, ax = plt.subplots(figsize=(9, 7.2), dpi=150)
        y = range(len(rows))
        before, after = [v[0] for _, v in rows], [v[1] for _, v in rows]
        ax.hlines(y, after, before, color=theme["faint"], linewidth=2, zorder=1)
        for values, color, label in ((before, theme["series"][1], "before"), (after, theme["series"][0], "after")):
            ax.scatter(values, y, s=55, color=color, edgecolors=theme["surface"], linewidths=1.5, label=label, zorder=2)
        ax.set_yticks(y, [n.replace("_", " ") for n, _ in rows])
        ax.set_xscale("log")
        ax.set_xlim(5, 100_000)
        ax.set_xticks([10, 100, 1000, 10_000], ["10 µs", "100 µs", "1 ms", "10 ms"])
        ax.set_title("position_jerk_state: time per case by input class", loc="left")
        ax.grid(axis="x", color=theme["grid"])
        ax.grid(axis="y", visible=False)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0)
        ax.legend(loc="lower right", frameon=False)
        fig.tight_layout()
        fig.savefig(f"docs/media/pjstate-speed-{name}.png")
        plt.close(fig)


if __name__ == "__main__":
    main()
