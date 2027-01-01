"""Two extremes for the moving gates at the same duration."""
from style import draw


def plot(axes, blue, orange):
    ax = axes[0]
    for x, y, color, label in [([0, 2, 3], [1, 3, 2], blue, "Peak   ·   6½ m"),
                                ([0, 1, 3], [1, 0, 2], orange, "Trough   ·   2½ m")]:
        ax.plot(x, y, color=color, marker="o")
        ax.text(x[1], y[1]+(.25 if y[1] else .55), label, ha="center", color=color, weight="bold")
    ax.set(xlabel="Time (s)", ylabel="Velocity (m/s)", xlim=(-.05, 3.05),
           ylim=(-.1, 3.65), xticks=range(4), yticks=range(4))


draw("routes", 1, plot)
