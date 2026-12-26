"""Pictures for the math page and the rail's page. Run through run.sh, inside the demo image:

    examples/run.sh front-page                  media/{race,fastest}-{light,dark}.gif, media/rail-profile-{light,dark}.png
    examples/run.sh front-page --still          frames of all of them as PNGs in build/examples/front-page/
    examples/run.sh front-page --only race      only one of them: race, fastest or rail-profile

race.py and fastest.py draw the two in docs/math.md. The last is the rail's motion against its limits.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1]
sys.path[0] = str(EXAMPLES)

import matplotlib  # noqa: E402
import numpy as np  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from shared import fastest, race  # noqa: E402
from shared.render import QUANTITIES, UNITS  # noqa: E402
from shared.scene import prepare, ranges  # noqa: E402
from shared.theme import THEMES  # noqa: E402

# The rail's moves, in the order of rail/demo.py.
MOVE_NAMES = ("rest to rest", "arrive moving", "scan, slower", "turn round", "home")


def rail_profile(theme, out: Path):
    """Position, velocity, acceleration and jerk of the rail demo against its limits."""
    colour = THEMES[theme]
    demo, timeline = prepare("rail", theme)
    timeline.check(ranges(demo.model, demo.joints))
    t = np.linspace(0, timeline.duration, 8000)
    values, bounds = timeline.sample(t), timeline.bounds(t)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 12, "text.color": colour["text"], "axes.edgecolor": colour["faint"],
        "axes.labelcolor": colour["text2"], "xtick.color": colour["text2"], "ytick.color": colour["text2"],
        "axes.spines.top": False, "axes.spines.right": False,
        "figure.facecolor": colour["surface"], "axes.facecolor": colour["surface"],
    })
    fig, axes = plt.subplots(4, 1, figsize=(9, 8.5), dpi=200, sharex=True)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.84, bottom=0.062, hspace=0.34)
    fig.text(0.012, 0.976, "Camera rail: one joint, five moves", fontsize=15, fontweight="bold", va="center")
    fig.text(0.012, 0.945, "Planned by the proved binaries position_jerk and position_jerk_general. Dashed: limits.",
             fontsize=11.5, color=colour["text2"], va="center")
    position_limit = demo.model.joint(demo.joints[0]).range[1]
    for k, ax in enumerate(axes):
        bound = np.full_like(t, position_limit) if k == 0 else bounds[k - 1, 0]
        for sign in (1, -1):
            ax.plot(t, sign * bound, color=colour["limit"], linewidth=1.3, linestyle=(0, (4, 3)))
        ax.plot(t, values[k, 0], color=colour["series"][0], linewidth=2.2)
        top = bound.max()
        ax.set_ylim(-1.18 * top, 1.18 * top)
        ax.set_yticks([-top, 0, top])
        ax.set_xlim(0, timeline.duration)
        ax.set_title(f"{QUANTITIES[k]} [{UNITS[k]}]", loc="left", fontsize=12.5, pad=4)
        ax.grid(True, axis="y", color=colour["grid"], linewidth=0.9)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for begin in timeline.begin[1:]:
            ax.axvline(begin, color=colour["faint"], linewidth=1.0)
    edges = [*timeline.begin, timeline.duration]
    for name, start, end in zip(MOVE_NAMES, edges[:-1], edges[1:], strict=True):
        axes[0].text((start + end) / 2, 1.2, name, transform=axes[0].get_xaxis_transform(), ha="center",
                     va="bottom", fontsize=11.5, color=colour["text2"])
    axes[-1].set_xlabel("time [s]", labelpad=2)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out.stat().st_size


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--still", action="store_true", help="only frames, as PNGs")
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    parser.add_argument("--only", choices=["race", "fastest", "rail-profile"])
    options = parser.parse_args()
    themes = ("light", "dark") if options.theme == "both" else (options.theme,)
    wanted = [options.only] if options.only else ["race", "fastest", "rail-profile"]
    if "fastest" in wanted:
        _, limits, reached = fastest.check()
        print(f"{100 * fastest.SOONER:g} % sooner by raising one limit: " +
              ", ".join(f"{n} {r:.4g} (limit {l:g})" for n, r, l in zip(fastest.NAMES, reached, limits)))
    for theme in themes:
        if options.still:
            folder = EXAMPLES.parent / "build" / "examples" / "front-page"
            folder.mkdir(parents=True, exist_ok=True)
            if "race" in wanted:
                race.stills(theme, folder)
            if "fastest" in wanted:
                fastest.stills(theme, folder)
            if "rail-profile" in wanted:
                rail_profile(theme, folder / f"rail-profile-{theme}.png")
            continue
        for name in wanted:
            out = EXAMPLES / "media" / f"{name}-{theme}.{'png' if name == 'rail-profile' else 'gif'}"
            size = {"race": lambda: race.draw(theme, out),
                    "fastest": lambda: fastest.draw(theme, out),
                    "rail-profile": lambda: rail_profile(theme, out)}[name]()
            print(f"{out.relative_to(EXAMPLES.parent)}: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
