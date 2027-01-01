"""One shared duration, three different displacements."""
from style import draw
from numbers_exact import F, slide


def plot(axes, blue, orange):
    ax = axes[0]
    t = [F(i, 20) for i in range(181)]
    v = [slide(s)[1] for s in t]
    for scale, label in [(1, "15 m"), (-1, "−15 m"), (F(1, 2), "7½ m")]:
        mix = scale == F(1, 2)
        color = orange if mix else blue
        ax.plot(t, [scale*x for x in v], color=color, ls="-" if mix else "--")
        ax.text(4.5, 3*float(scale)+.28, label, ha="center", color=color, weight="bold")
    ax.axhline(0, color=blue, alpha=.5, lw=1)
    ax.set(xlim=(0, 9), ylim=(-3.5, 4), xticks=range(10), yticks=[-3, 0, 1.5, 3],
           xlabel="Time (s)", ylabel="Velocity (m/s)")


draw("mix", 1, plot)
