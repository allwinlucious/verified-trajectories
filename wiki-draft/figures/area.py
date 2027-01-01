"""One more second adds one strip at the speed limit."""
from style import draw


def plot(axes, blue, orange):
    for ax, end in zip(axes, (7, 8)):
        t, v = [0, 3, end-3, end], [0, 3, 3, 0]
        ax.fill_between(t, v, color=blue, alpha=.16)
        ax.fill_between(t, v, 3, color=orange, alpha=.12)
        ax.plot(t, v, color=blue)
        ax.plot([0, end], [3, 3], ls="--", lw=1.5, color=orange)
        for x, area in [(2, "9/2"), (end/2, 3*(end-6)), (end-2, "9/2")]:
            ax.text(x, .65, f"{area} m", ha="center", color=blue, weight="bold")
        ax.vlines(t[1:3], 0, 3, color=blue, lw=1, ls=":")
        for x in (.85, end-.85):
            ax.text(x, 2.2, "lost", ha="center", color=orange)
        ax.set(title=f"{end} s   ·   {3*end-9} m", ylabel="Velocity (m/s)",
               xlim=(0, 8), ylim=(0, 3.3), xticks=range(9), yticks=range(4))
    axes[-1].set_xlabel("Time (s)")


draw("area", 2, plot)
