"""Two failures of the upper test for ends that join."""
from style import draw
import numpy as np


def plot(axes, blue, orange):
    ax, pair = axes
    d = np.linspace(0, 1.26, 601)
    t = 1+d*d
    upper = (d*(1-d))**2/2
    ax.plot(t, upper, color=blue)
    ax.axhline(.02, ls="--", lw=1.6, color=orange)
    ax.fill_between(t, upper, .02, where=upper < .02, interpolate=True, color=orange, alpha=.24)
    ax.text(1.25, .035, "Largest displacement", color=blue, ha="center")
    ax.text(1.79, .023, "Target", color=orange)
    ax.set(xlim=(1, 2.4), ylim=(-.002, .041), xticks=[1, 1.25, 1.5, 1.75, 2, 2.25],
           xlabel="Duration (s)", ylabel="Displacement (m)")


    t = np.linspace(1.25, 3.75, 501)
    for v, target, color in [(1, 15/16, blue), (1.5, 35/16, orange)]:
        excess = v*t-t*t/4-target
        pair.plot(t, excess, color=color)
        pair.fill_between(t, excess, 0, where=excess > 0, color=color, alpha=.24)
        pair.text(2*v, .08, f"v = {v} m/s", color=color, ha="center")
    pair.axhline(0, lw=1, ls="--", color=blue)
    pair.set(xlim=(1.25, 3.75), ylim=(-.12, .12), xlabel="Duration (s)",
             ylabel="Minimum minus\nrequest (m)")


draw("openings", 2, plot)
