"""Three attempts between the gates with acceleration jumps allowed."""
from style import draw


def plot(axes, blue, orange):
    for ax, t, v, label in [
        (axes[0], [0, 1], [1, 2], "1 s   ·   3/2 m"),
        (axes[1], [0, .5, 2], [1, .5, 2], "2 s   ·   9/4 m"),
        (axes[2], [0, 1, 2, 3, 5], [1, 0, -1, 0, 2], "5 s   ·   3/2 m")]:
        ax.axhline(0, color=blue, lw=.9)
        ax.plot(t, v, color=blue)
        for side, color in [(1, blue), (-1, orange)]:
            ax.fill_between(t, [x if side*x > 0 else 0 for x in v], color=color, alpha=.24)
        ax.set(title=label, xlim=(0, 5), ylim=(-1.2, 2.3), xticks=range(6),
               yticks=range(-1, 3), ylabel="Velocity (m/s)")
    axes[2].set_xlabel("Time from first gate (s)")


draw("gates", 3, plot)
