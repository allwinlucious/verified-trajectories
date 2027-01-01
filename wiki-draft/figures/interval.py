"""One scale for caller tolerance, counted rivals and a sample answer."""
from style import draw


def plot(axes, blue, orange):
    ax = axes[0]
    ax.axvline(15, lw=1.2, ls=":", color=blue)
    for left, right, y, label in [(12, 18, 2, "Accepted by the fixture"),
                                   (13.5, 16.5, 1, "Counts against the plan")]:
        ax.plot([left, right], [y, y], marker="o", lw=4, color=blue)
        ax.text(15, y+.21, label, ha="center", color=blue)
    ax.scatter([12.46875], [0], color=orange, s=85)
    ax.text(12.7, 0, "Returned   ·   12.469 m", va="center", color=orange)
    ax.set(xlim=(11.7, 18.3), ylim=(-.4, 2.7), yticks=[],
           xticks=[12, 13.5, 15, 16.5, 18], xlabel="Final position (m)")
    ax.spines["left"].set_visible(False)


draw("interval", 1, plot)
