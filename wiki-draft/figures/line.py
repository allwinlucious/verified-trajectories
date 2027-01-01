"""Move the falling line, then clip to the two endpoint bounds."""
from style import draw


def plot(axes, blue, orange):
    ax = axes[0]
    for sign, label in [(1, "Upper"), (-1, "Lower")]:
        ax.plot([0, 1, 7, 8], [0, sign, sign, 0], color=blue, alpha=.65)
        ax.text(2, sign*1.19, label, ha="center", color=blue)
    ax.plot([3.5, 6.5], [1.5, -1.5], color=orange, ls="--", lw=1.6)
    ax.text(5.5, .45, "5 − t", color=orange)
    ax.text(3, -.55, "4 − t", color=orange)
    t = [0, 1, 3, 5, 7, 8]
    a = [0, 1, 1, -1, -1, 0]
    ax.plot(t, a, color=orange, lw=3)
    ax.fill_between(t, a, color=orange, alpha=.14)
    ax.set(xlabel="Time (s)", ylabel="Acceleration (m/s²)", xlim=(0, 8),
           ylim=(-1.5, 1.5), xticks=range(9), yticks=[-1, 0, 1])


draw("line", 1, plot)
