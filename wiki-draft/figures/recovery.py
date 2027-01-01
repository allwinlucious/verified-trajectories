"""An overspeed start, return to the limit and the remaining trip."""
from style import draw
from numbers_exact import advance
import numpy as np


def plot(axes, blue, orange):
    lo, hi = 0, .5
    for _ in range(50):
        z = (lo+hi)/2
        w = 2.5+z*z
        if (2.5+w)*z+w*(w+1)/2 < 55/8:
            lo = z
        else:
            hi = z
    p, v, a = 0, 4, 0
    start = 0
    for jerk, length in [(-1, 1), (0, .5), (1, 1+z), (-1, z+1), (0, w-1), (1, 1)]:
        t = np.linspace(0, length, 81)
        color = orange if start < 1.5 else blue
        axes[0].plot(start+t, v+a*t+jerk*t*t/2, color=color)
        axes[1].plot(start+t, a+jerk*t, color=color)
        p, v, a = advance((p, v, a), jerk, length)
        start += length
    assert abs(p-15)+abs(v)+abs(a) < 1e-10
    for ax in axes:
        ax.axvspan(0, 1.5, color=orange, alpha=.1)
        ax.axvline(1.5, color=orange, ls=":", lw=1.5)
        ax.set(xlim=(0, 7), xticks=[0, 1.5, 2.5, 4, 5, 6, 7])
    axes[0].axhline(3, color=orange, lw=1.3, ls="--")
    axes[0].text(.75, 1, "Recovery", ha="center", color=orange)
    axes[0].text(4, 3.35, "Main trip", color=blue)
    axes[0].set(ylabel="Speed (m/s)", ylim=(-.1, 4.25))
    axes[1].set(ylabel="Acceleration (m/s²)", xlabel="Time from entry (s)", ylim=(-1.2, .65))


draw("recovery", 2, plot)
