"""The rectangle lost to starting and stopping."""
from style import draw


def plot(axes, blue, orange):
    ax = axes[0]
    t, v = [0, 3, 5, 8], [0, 3, 3, 0]
    ax.fill_between(t, v, color=blue, alpha=.16)
    ax.fill_between(t, v, 3, color=orange, alpha=.12)
    ax.plot(t, v, color=blue)
    ax.plot([0, 8], [3, 3], ls="--", lw=1.5, color=orange)
    for x, label in [(2, "9/2 m"), (4, "6 m"), (6, "9/2 m")]:
        ax.text(x, .8, label, ha="center", color=blue, weight="bold")
    for x in (3, 5):
        ax.vlines(x, 0, 3, color=blue, lw=1, ls=":")
    for x in (.85, 7.15):
        ax.text(x, 2.2, "lost", ha="center", color=orange)
    ax.set(xlabel="Time (s)", ylabel="Velocity (m/s)", xlim=(0, 8), ylim=(0, 3.3),
           xticks=range(9), yticks=range(4))


draw("area", 1, plot)
