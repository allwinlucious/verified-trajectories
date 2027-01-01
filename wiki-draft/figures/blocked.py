"""The smallest possible displacement between gates, until 6 s."""
from style import draw
from numbers_exact import F


def plot(axes, blue, orange):
    ax = axes[0]
    t = [F(i, 40) for i in range(40, 241)]
    least = [F(5, 2)-((3-s)/2)**2 for s in t]
    ax.plot(t, least, color=blue)
    ax.axhline(1.5, color=orange, ls="--", lw=1.6)
    ax.fill_between(list(map(float, t)), 1.5, list(map(float, least)),
                    where=[s <= 5 for s in t], color=blue, alpha=.16)
    ax.scatter([1, 5], [1.5, 1.5], color=orange, s=54, zorder=4)
    ax.text(3, 1.88, "Even the least is too far", ha="center", color=blue)
    ax.text(3, 2.64, "Least displacement", ha="center", color=blue)
    ax.text(3, 1.22, "Required displacement", ha="center", color=orange)
    ax.set(xlabel="Duration (s)", ylabel="Displacement (m)",
           xlim=(.8, 6), ylim=(0, 3), xticks=range(1, 7))


draw("blocked", 1, plot)
