"""The acceleration difference changes sign once. Its integral never turns positive."""
from style import draw
from numbers_exact import F, advance


def motion(t, wait, hold):
    state = (0, 0, 0)
    for j, length in [(0, wait), (1, 1), (0, hold), (-1, 2), (0, hold), (1, 1)]:
        state = advance(state, j, min(t, length))
        t -= min(t, length)
    return state


def plot(axes, blue, orange):
    top, diff, lower = axes
    t = [F(i, 40) for i in range(321)]
    early = [motion(s, 0, 2) for s in t]
    late = [motion(s, 1, 1) for s in t]
    assert early[-1] == (12, 0, 0) and late[-1] == (6, 0, 0)
    for row, color, label, ls in [(early, blue, "Furthest", "-"), (late, orange, "Delayed", "--")]:
        top.plot(t, [x[2] for x in row], ls=ls, color=color, label=label)
    top.set_title("Two accelerations", loc="left")
    diff.set_title("Delayed minus furthest", loc="left")
    lower.set_title("Area accumulated since the start", loc="left")
    top.legend(ncol=2, loc="upper right", fontsize=10)
    top.set(ylabel="Acceleration\n(m/s²)", ylim=(-1.25, 1.65), yticks=[-1, 0, 1])
    for ax, i in [(diff, 2), (lower, 1)]:
        y = [float(b[i]-a[i]) for a, b in zip(early, late)]
        ax.axhline(0, color=blue, lw=1.2)
        ax.plot(t, y, color=orange)
        ax.fill_between(list(map(float, t)), y, color=orange, alpha=.13)
    diff.set(ylabel="Difference in\nacceleration (m/s²)", ylim=(-1.2, 1.2), yticks=[-1, 0, 1])
    lower.set(ylabel="Difference in\nvelocity (m/s)", ylim=(-1.2, .2), xlabel="Time (s)")
    for ax in axes:
        ax.set(xlim=(0, 8), xticks=range(9))


draw("comparison", 3, plot)
