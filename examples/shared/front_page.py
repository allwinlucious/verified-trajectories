"""Pictures for the front page and the math page. Run through run.sh, inside the demo image:

    examples/run.sh front-page                  media/{banner,race,fastest}-{light,dark}.gif, media/rail-profile-{light,dark}.png
    examples/run.sh front-page --still 0 7      frames of all of them as PNGs in build/examples/front-page/
    examples/run.sh front-page --only race      only one of them: banner, race, fastest or rail-profile

The banner shows every demo planned by this repository's code, side by side and all moving at once: the robot and the path of its
tool, nothing else. race.py draws the README's second picture, and fastest.py the one in docs/math.md. The last is the
rail's motion against its limits, for the rail's page. Each demo's own page keeps the full animation.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1]
sys.path[0] = str(EXAMPLES)

import matplotlib  # noqa: E402
import mujoco  # noqa: E402
import numpy as np  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from shared import fastest, race  # noqa: E402
from shared.render import QUANTITIES, UNITS, encode, pose, snapshot, tool_paths  # noqa: E402
from shared.scene import prepare, ranges  # noqa: E402
from shared.theme import THEMES  # noqa: E402

FPS = 10                                            # 100 ms a frame; more would pass the size limit
PANEL = (294, 388)                                  # taller than wide
GAP = 8
SIZE = (4 * PANEL[0] + 3 * GAP, PANEL[1])           # one row, 1200 pixels wide, shown 900 wide in the README
SCALE = 2                                           # panels are rendered larger and reduced
LOSSY, COLOURS = 80, 192                            # both under the usual settings, to stay within the size limit
TRAIL = 1.5                                         # seconds of the path drawn brightly behind the tool
FADE = 0.4                                          # seconds in which the cubes leave and come back
START = 1.5                                         # the first frame is this far into the loop, with everything in sight
SLOWEST = 1.15                                      # no panel plays more than this much slower than planned

# Demo, name, joints, how many times it runs in one loop, and its camera in a panel. Each camera is set so that the
# whole motion fills the panel below the label.
PANELS = [
    ("rail", "Camera rail", "1 joint", 4,
     dict(azimuth=150, elevation=-36, distance=2.64, lookat=(0.186, 0.159, 0.382))),
    ("two_joint_arm", "Two-joint arm", "2 joints", 6,
     dict(azimuth=170, elevation=-30, distance=1.288, lookat=(0.258, -0.013, 0.187))),
    ("franka", "Franka arm", "7 joints", 2,
     dict(azimuth=165, elevation=-15, distance=1.727, lookat=(0.198, 0.033, 0.399))),
    ("humanoid", "Unitree G1", "29 joints", 3,
     dict(azimuth=160, elevation=-14, distance=2.284, lookat=(-0.046, -0.03, 0.852))),
]
ORDER = [name for name, *_ in PANELS]


class Loop:
    """One length for all panels. Each demo runs a whole number of times in it, so the GIF has no jump.

    A demo that does not fit exactly is played slower, never faster: slower motion stays within the limits."""

    def __init__(self, durations):
        longest = max(count * duration for (*_, count, _), duration in zip(PANELS, durations))
        self.frames = int(np.ceil(longest * FPS))
        self.length = self.frames / FPS
        self.periods = [self.length / count for *_, count, _ in PANELS]
        self.slower = [period / duration for period, duration in zip(self.periods, durations)]
        if max(self.slower) > SLOWEST:
            raise ValueError(f"a panel would play {max(self.slower):.2f} times slower: change the counts in PANELS")


class Panel:
    def __init__(self, name, title, joints, camera, theme):
        self.title, self.joints, self.theme = title, joints, THEMES[theme]
        self.demo, self.timeline = prepare(name, theme)
        self.demo.model.vis.quality.shadowsize = 2048     # enough at this size, and much less memory
        self.timeline.check(ranges(self.demo.model, self.demo.joints))
        first, last = self.demo.start, self.demo.moves[-1].target
        if first != last:
            raise ValueError(f"{name} does not end where it starts, so it cannot repeat")
        self.camera = {**self.demo.camera, **camera}
        self.data = mujoco.MjData(self.demo.model)
        self.t = np.linspace(0, self.timeline.duration, int(self.timeline.duration * 25), endpoint=False)
        self.paths = tool_paths(self.demo, self.data, self.timeline, self.t)
        # Loose boxes are back where they began when a demo repeats: they fade out and in instead of jumping.
        self.loose = [g for g in range(self.demo.model.ngeom)
                      if self.demo.model.body(self.demo.model.geom_bodyid[g]).name.endswith(" cube")]

    def image(self, renderer, t):
        """The panel at time `t` of the demo's own clock."""
        pose(self.demo, self.data, self.timeline, t)
        visible = np.clip(min(t, self.timeline.duration - t) / FADE, 0, 1)
        for g in self.loose:
            self.demo.model.geom_rgba[g, 3] = visible
        surface = np.array(matplotlib.colors.to_rgb(self.theme["surface"]))
        now = int(np.searchsorted(self.t, t, side="right")) - 1
        behind = int(TRAIL * len(self.t) / self.timeline.duration)
        trails = []
        for path, colour in zip(self.paths, self.theme["series"]):
            quiet = 0.4 * np.array(matplotlib.colors.to_rgb(colour)) + 0.6 * surface
            thin = 0.0011 * self.camera["distance"]           # the same width on screen in every panel
            trails.append((np.vstack([path, path[:1]])[::2], quiet, 1.0, thin))
            # The demo repeats, so the trail runs over from the end of the path to its start.
            recent = path.take(range(now - behind, now + 1), axis=0, mode="wrap")
            trails.append((recent, colour, 1.0, 2.6 * thin))
        picture = snapshot(self.demo, self.data, renderer, trails, self.camera).resize(PANEL, Image.LANCZOS)
        draw = ImageDraw.Draw(picture)
        for text, weight, size, colour, y in ((self.title, "bold", 24, "text", 9), (self.joints, "normal", 20, "text2", 39)):
            font = ImageFont.truetype(matplotlib.font_manager.findfont(f"DejaVu Sans:{weight}"), size)
            draw.text((PANEL[0] / 2, y), text, font=font, fill=self.theme[colour], anchor="ma")
        return picture


def draw_panel(job):
    """Frames `numbers` of one panel, as folder/PANEL-NNNN.png. One panel at a time keeps the memory small."""
    index, numbers, folder, theme, loop = job
    name, title, joints, _, camera = PANELS[index]
    panel = Panel(name, title, joints, camera, theme)
    with mujoco.Renderer(panel.demo.model, PANEL[1] * SCALE, PANEL[0] * SCALE, max_geom=20000) as renderer:
        for number in numbers:
            t = (number / FPS + START) % loop.periods[index] / loop.slower[index]
            panel.image(renderer, t).save(f"{folder}/{index}-{number:04d}.png")


def draw_frames(numbers, folder, theme, loop: Loop, prefix=""):
    """Frames `numbers` of the banner, as folder/NNNN.png."""
    numbers = list(dict.fromkeys(numbers))
    jobs = [(i, numbers[part::2], folder, theme, loop) for i in range(len(PANELS)) for part in range(2)]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(draw_panel, [job for job in jobs if job[1]]))
    for number in numbers:
        canvas = Image.new("RGB", SIZE, THEMES[theme]["surface"])
        for i in range(len(PANELS)):
            panel = Path(folder) / f"{i}-{number:04d}.png"
            canvas.paste(Image.open(panel), (i * (PANEL[0] + GAP), 0))
            panel.unlink()
        canvas.save(f"{folder}/{prefix}{number:04d}.png")


def banner(theme, out: Path, loop: Loop):
    with tempfile.TemporaryDirectory() as folder:
        draw_frames(list(range(loop.frames)), folder, theme, loop)
        return encode(folder, out, FPS, LOSSY, COLOURS)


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
    fig.text(0.012, 0.945, "Planned by the proved binaries position_jerk and position_jerk_state. Dashed: limits.",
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
    parser.add_argument("--still", type=float, nargs="+", help="banner frames at these seconds of the loop")
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    parser.add_argument("--only", choices=["banner", "race", "fastest", "rail-profile"])
    options = parser.parse_args()
    themes = ("light", "dark") if options.theme == "both" else (options.theme,)
    wanted = [options.only] if options.only else ["race", "fastest", "rail-profile", "banner"]
    if "banner" in wanted:
        loop = Loop([prepare(name)[1].duration for name in ORDER])
        print(f"loop of {loop.length} s at {FPS} frames a second; played slower by " +
              ", ".join(f"{name} {100 * (factor - 1):.1f} %" for name, factor in zip(ORDER, loop.slower)))
    if "fastest" in wanted:
        _, limits, reached = fastest.check()
        print(f"{100 * fastest.SOONER:g} % sooner by raising one limit: " +
              ", ".join(f"{n} {r:.4g} (limit {l:g})" for n, r, l in zip(fastest.NAMES, reached, limits)))
    for theme in themes:
        if options.still:
            folder = EXAMPLES.parent / "build" / "examples" / "front-page"
            folder.mkdir(parents=True, exist_ok=True)
            if "banner" in wanted:
                frames = list(dict.fromkeys(int(s * FPS) % loop.frames for s in options.still))
                draw_frames(frames, folder, theme, loop, f"{theme}-")
            if "race" in wanted:
                race.stills(theme, folder)
            if "fastest" in wanted:
                fastest.stills(theme, folder)
            if "rail-profile" in wanted:
                rail_profile(theme, folder / f"rail-profile-{theme}.png")
            continue
        for name in wanted:
            out = EXAMPLES / "media" / f"{name}-{theme}.{'png' if name == 'rail-profile' else 'gif'}"
            size = {"banner": lambda: banner(theme, out, loop), "race": lambda: race.draw(theme, out),
                    "fastest": lambda: fastest.draw(theme, out),
                    "rail-profile": lambda: rail_profile(theme, out)}[name]()
            print(f"{out.relative_to(EXAMPLES.parent)}: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
