"""All three traces share the phase boundaries of the 15 m move."""
from style import draw
from numbers_exact import F, phases, slide
from itertools import accumulate


def plot(axes, blue, orange):
    ends = list(accumulate((length for _, length in phases), initial=0))
    times = [F(i, 40) for i in range(int(40*ends[-1])+1)]
    states = [slide(t) for t in times]
    for ax, label, index in zip(axes, ["Velocity (m/s)", "Acceleration (m/s²)"], [1, 2]):
        ax.plot(times, [x[index] for x in states], color=blue)
        ax.set_ylabel(label)
    axes[0].plot([0, 3, 5, 8], [0, 3, 3, 0], color=orange, ls="--", lw=1.6)
    axes[0].text(4.5, 1, "Dashed without a jerk limit", ha="center", color=orange)
    axes[2].step(ends, [j for j, _ in phases]+[0], where="post", color=blue)
    axes[2].set(xlabel="Time (s)", ylabel="Jerk (m/s³)")
    for ax in axes:
        ax.set(xlim=(0, 9), xticks=list(map(float, ends)))
        if ax != axes[0]:
            ax.set(ylim=(-1.25, 1.25), yticks=[-1, 0, 1])


draw("phases", 3, plot)
