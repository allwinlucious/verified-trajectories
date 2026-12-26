"""Draws a demo: the robot on the left, its tool path in 3D below it, and its motion against the limits on the right."""
from __future__ import annotations

import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
import mujoco
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from PIL import Image  # noqa: E402

from shared.scene import Demo, prepare, set_joints, tool_position  # noqa: E402
from shared.theme import THEMES  # noqa: E402

QUANTITIES = ("position", "velocity", "acceleration", "jerk")
UNITS = ("m", "m/s", "m/s²", "m/s³")

WIDTH, HEIGHT = 1000, 640                   # pixels of the GIF
ROBOT = (12, 60, 560, 310)                  # x, y from the top, width, height
FPS = 20
SCALE = 2                                   # the robot is rendered larger and reduced, which smooths its edges


def pose(demo: Demo, data, timeline, t):
    """The robot and what it carries, as they are at time `t`."""
    set_joints(demo.model, data, demo.joints, timeline.sample([t])[0][:, 0])
    demo.playback(demo.model, data, timeline, t)
    mujoco.mj_kinematics(demo.model, data)


def tool_paths(demo: Demo, data, timeline, times):
    """Array [tool, time, xyz] of where the tool points are."""
    out = np.empty((len(demo.tools), len(times), 3))
    for i, t in enumerate(times):
        pose(demo, data, timeline, t)
        out[:, i] = [tool_position(data, tool) for tool in demo.tools]
    return out


def snapshot(demo: Demo, data, renderer, trails):
    """The posed robot, seen by the demo's camera, with lines through `trails`: (points, colour, opacity, radius)."""
    mujoco.mj_comPos(demo.model, data)
    mujoco.mj_camlight(demo.model, data)
    view = mujoco.MjvCamera()
    view.lookat[:] = demo.camera["lookat"]
    for name in ("distance", "azimuth", "elevation"):
        setattr(view, name, demo.camera[name])
    options = mujoco.MjvOption()
    options.geomgroup[3:] = 0            # collision shapes of the downloaded models
    renderer.update_scene(data, view, options)
    scene = renderer.scene
    for points, colour, opacity, radius in trails:
        rgba = np.array([*matplotlib.colors.to_rgb(colour), opacity], np.float32)
        for a, b in zip(points, points[1:]):
            if np.linalg.norm(b - a) < 1e-4 or scene.ngeom >= scene.maxgeom:
                continue
            geom = scene.geoms[scene.ngeom]
            mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.zeros(9), rgba)
            mujoco.mjv_connector(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, radius, a, b)
            geom.category = mujoco.mjtCatBit.mjCAT_DECOR
            scene.ngeom += 1
    return Image.fromarray(renderer.render())


class Painter:
    def __init__(self, demo: Demo, timeline, theme: str = "light"):
        self.demo, self.timeline, self.theme = demo, timeline, THEMES[theme]
        self.series = self.theme["series"]
        self.diverging = LinearSegmentedColormap.from_list("signed", self.theme["diverging"])
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": self.theme["faint"],
            "axes.labelcolor": self.theme["text2"], "axes.titlecolor": self.theme["text"],
            "xtick.color": self.theme["text2"], "ytick.color": self.theme["text2"],
            "text.color": self.theme["text"], "axes.spines.top": False, "axes.spines.right": False,
            "figure.facecolor": self.theme["surface"], "axes.facecolor": self.theme["surface"],
        })
        self.data = mujoco.MjData(demo.model)
        self.t = np.linspace(0, timeline.duration, int(timeline.duration * 100))
        self.values, self.bounds = timeline.sample(self.t), timeline.bounds(self.t)
        self.paths = tool_paths(demo, self.data, timeline, self.t)
        self.moving = []                    # (artist, function of the number of samples so far)
        self.figure()

    # --- plots ---------------------------------------------------------------------------------------------------

    def figure(self):
        self.fig = plt.figure(figsize=(WIDTH / 100, HEIGHT / 100), dpi=100)
        text = self.fig.text
        text(0.014, 0.968, self.demo.title, color=self.theme["text"], fontsize=15, fontweight="bold", va="center")
        text(0.014, 0.928, self.demo.subtitle, color=self.theme["text2"], fontsize=10.5, va="center")
        text(0.014, 0.022, self.demo.planner.caption, color=self.theme["text"], fontsize=10, va="center", fontweight="bold")
        self.path_plot(self.fig.add_axes([0.03, 0.075, 0.545, 0.335], projection="3d", computed_zorder=False))
        count = len(self.demo.joints)
        if count == 1:
            self.single_plots()
        elif count <= len(self.series):
            self.share_plots()
        else:
            self.many_plots()
        for artist, _ in self.moving:
            artist.set_animated(True)
            artist.set_clip_on(artist.axes.name != "3d")      # a 3D plot is wider than the square it clips to
        self.fig.canvas.draw()
        self.background = self.fig.canvas.copy_from_bbox(self.fig.bbox)

    def strips(self, count, top=0.905, bottom=0.095):
        gap = 0.042
        height = (top - bottom - gap * (count - 1)) / count
        axes = []
        for i in range(count):
            ax = self.fig.add_axes([0.645, top - height - i * (height + gap), 0.34, height])
            ax.set_xlim(0, self.timeline.duration)
            ax.grid(True, axis="y", color=self.theme["grid"], linewidth=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(length=0)
            if i < count - 1:
                ax.set_xticklabels([])
            axes.append(ax)
        axes[-1].set_xlabel("time [s]", labelpad=1)
        return axes

    def curve(self, ax, y, colour, width=2.0):
        ax.plot(self.t, y, color=self.theme["faint"], linewidth=1.0)
        line, = ax.plot([], [], color=colour, linewidth=width, solid_capstyle="round")
        dot, = ax.plot([], [], "o", color=colour, markersize=6, markeredgecolor=self.theme["surface"], markeredgewidth=1.2)
        self.moving += [(line, lambda n: line.set_data(self.t[:n], y[:n])),
                        (dot, lambda n: dot.set_data(self.t[n-1:n], y[n-1:n]))]

    def limit_lines(self, ax, bound):
        for sign in (1, -1):
            ax.plot(self.t, sign * bound, color=self.theme["limit"], linewidth=1.1, linestyle=(0, (4, 3)))

    def single_plots(self):
        for k, ax in enumerate(self.strips(4)):
            y = self.values[k, 0]
            if k == 0:
                low, high = self.demo.model.joint(self.demo.joints[0]).range
                bound = np.full_like(self.t, high)
                self.limit_lines(ax, bound)
            else:
                bound = self.bounds[k - 1, 0]
                self.limit_lines(ax, bound)
            ax.set_ylim(-1.18 * bound.max(), 1.18 * bound.max())
            ax.set_yticks([-bound.max(), 0, bound.max()])
            ax.set_title(f"{QUANTITIES[k]} [{UNITS[k]}]" + ("      dashed: limits" if k == 0 else ""), loc="left",
                         color=self.theme["text"], fontsize=10, pad=3)
            self.curve(ax, y, self.series[0])

    def share_plots(self):
        lows, highs = np.array([self.demo.model.joint(j).range for j in self.demo.joints]).T
        middle, half = (lows + highs) / 2, (highs - lows) / 2
        axes = self.strips(4, top=0.865)
        for k, ax in enumerate(axes):
            shares = (self.values[0] - middle[:, None]) / half[:, None] if k == 0 else self.values[k] / self.bounds[k-1]
            self.limit_lines(ax, np.full_like(self.t, 100))
            ax.set_ylim(-118, 118)
            ax.set_yticks([-100, 0, 100])
            what = "% of its range" if k == 0 else "% of its limit"
            ax.set_title(f"{QUANTITIES[k]}, {what}", loc="left", color=self.theme["text"], fontsize=10, pad=3)
            for y, colour in zip(shares, self.series):
                self.curve(ax, 100 * y, colour, 1.7)
        handles = [plt.Line2D([], [], color=c, linewidth=3) for c in self.series[:len(self.demo.joints)]]
        many = len(handles) > 4              # then the legend says "joint" once and only numbers after it
        if many:
            self.fig.text(0.645, 0.932, "joint", color=self.theme["text2"], fontsize=9.5, va="center")
        self.fig.legend(handles, [l.split()[-1] if many else l for l in self.demo.labels], loc="center left",
                        bbox_to_anchor=(0.68 if many else 0.638, 0.932), ncol=len(handles), frameon=False,
                        fontsize=9.5, handlelength=1.0, columnspacing=0.8, labelcolor=self.theme["text2"])

    def many_plots(self):
        # Too many joints for one line each: a heat map of the velocities, and the busiest joint's share of its limits.
        ax = self.fig.add_axes([0.725, 0.45, 0.26, 0.455])
        shares = 100 * self.values[1] / self.bounds[0]
        ax.imshow(shares, aspect="auto", cmap=self.diverging, vmin=-100, vmax=100, interpolation="nearest",
                  extent=(0, self.timeline.duration, len(shares) - 0.5, -0.5))
        ax.set_yticks(range(len(shares)), self.demo.labels, fontsize=6.6)
        ax.tick_params(length=0)
        ax.set_xticklabels([])
        ax.set_title("velocity of every joint, % of its limit", loc="left", color=self.theme["text"], fontsize=10, pad=3)
        self.fig.text(0.72, 0.918, "red −100 %, blue +100 %", ha="right", color=self.theme["text2"], fontsize=7.5)
        cursor, = ax.plot([], [], color=self.theme["text"], linewidth=1.2)
        self.moving.append((cursor, lambda n: cursor.set_data([self.t[n-1]] * 2, [-0.5, len(shares) - 0.5])))
        for k, ax in enumerate(self.strips(3, top=0.405), start=1):
            box = ax.get_position()
            ax.set_position([0.725, box.y0, 0.26, box.height])
            busiest = 100 * np.abs(self.values[k] / self.bounds[k - 1]).max(axis=0)
            ax.plot(self.t, np.full_like(self.t, 100), color=self.theme["limit"], linewidth=1.1, linestyle=(0, (4, 3)))
            ax.set_ylim(0, 118)
            ax.set_yticks([0, 100])
            ax.set_title(f"{QUANTITIES[k]}, busiest joint, % of its limit", loc="left", color=self.theme["text"], fontsize=9, pad=2)
            self.curve(ax, busiest, self.series[0], 1.6)

    def path_plot(self, ax):
        """The tool's path in space. For one joint a curtain on the path also shows the speed."""
        ax.view_init(*self.demo.view)
        low, high = self.paths.min(axis=(0, 1)), self.paths.max(axis=(0, 1))
        single = len(self.demo.joints) == 1
        if single:
            speed = self.values[1, 0]
            curtain = 0.22 * speed / self.bounds[0].max()
            low, high = low - [0.05, 0.16, 0.28], high + [0.05, 0.16, 0.28]
        middle, half = (low + high) / 2, np.maximum((high - low) / 2 * 1.08, 0.1)
        for i, setter in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
            setter(middle[i] - half[i], middle[i] + half[i])
        ax.set_box_aspect(half, zoom=1.45 if single else 1.1)
        ax.set_proj_type("persp", focal_length=0.6)
        for axis, name in ((ax.xaxis, "x [m]"), (ax.yaxis, "y [m]"), (ax.zaxis, "z [m]")):
            axis.set_pane_color((*self.theme["pane"], 1))
            axis._axinfo["grid"].update(color=self.theme["grid"], linewidth=0.7)
            axis.line.set_color(self.theme["faint"])
            axis.set_major_locator(matplotlib.ticker.MaxNLocator(3, steps=[1, 2, 5, 10]))
            axis.set_label_text(name)
            axis.labelpad = -5
        ax.tick_params(labelsize=8, pad=-3)
        names = "path of the " + self.demo.tools[0].label if len(self.demo.tools) == 1 else "paths of the hands"
        self.fig.text(0.014, 0.40, names, color=self.theme["text"], fontsize=10, va="center")
        if single:
            self.fig.text(0.014, 0.372, "curtain on it: velocity,\nup = to the right", color=self.theme["text2"], fontsize=9, va="top")
        for path, colour in zip(self.paths, self.series):
            x, y, z = path.T
            ax.plot(x, y, z, color=self.theme["faint"], linewidth=1.2, clip_on=False)
            if single:
                ax.plot(x, y, z + curtain, color=self.theme["faint"], linewidth=1.0, clip_on=False)
                sheet = Poly3DCollection([np.zeros((4, 3))], facecolor=colour, alpha=0.22, edgecolor="none")
                ax.add_collection3d(sheet)
                edge, = ax.plot([], [], [], color=colour, linewidth=1.2)
                corners = np.stack([np.c_[x[:-1], y[:-1], z[:-1]], np.c_[x[1:], y[1:], z[1:]],
                                    np.c_[x[1:], y[1:], (z + curtain)[1:]], np.c_[x[:-1], y[:-1], (z + curtain)[:-1]]], 1)
                self.moving += [
                    (sheet, lambda n, s=sheet, c=corners: s.set_verts(c[:max(n - 1, 1)])),
                    (edge, lambda n, e=edge, x=x, y=y, h=z + curtain: e.set_data_3d(x[:n], y[:n], h[:n]))]
            line, = ax.plot([], [], [], color=colour, linewidth=2.2)
            dot, = ax.plot([], [], [], "o", color=colour, markersize=7, markeredgecolor=self.theme["surface"], markeredgewidth=1.2)
            self.moving += [(line, lambda n, l=line, x=x, y=y, z=z: l.set_data_3d(x[:n], y[:n], z[:n])),
                            (dot, lambda n, d=dot, x=x, y=y, z=z: d.set_data_3d(x[n-1:n], y[n-1:n], z[n-1:n]))]
        if len(self.demo.tools) > 1:
            handles = [plt.Line2D([], [], color=c, linewidth=3) for c in self.series[:len(self.demo.tools)]]
            self.fig.legend(handles, [t.label for t in self.demo.tools], loc="upper left", labelcolor=self.theme["text2"],
                            bbox_to_anchor=(0.006, 0.39), frameon=False, fontsize=9.5, handlelength=1.0)

    # --- robot ---------------------------------------------------------------------------------------------------

    def robot(self, renderer, t, count):
        pose(self.demo, self.data, self.timeline, t)
        trails = [(path[:count:6], colour, 0.85, 0.0035) for path, colour in zip(self.paths, self.series)]
        return snapshot(self.demo, self.data, renderer, trails).resize(ROBOT[2:], Image.LANCZOS)

    def plots(self, count):
        """The figure with everything that moves drawn up to sample `count`."""
        canvas = self.fig.canvas
        canvas.restore_region(self.background)
        for artist, update in self.moving:
            update(count)
            if hasattr(artist, "do_3d_projection"):      # a full redraw would do this
                artist.do_3d_projection()
            artist.axes.draw_artist(artist)
        return Image.fromarray(np.asarray(canvas.buffer_rgba())[..., :3].copy())

    def frame(self, renderer, t):
        count = max(1, int(np.searchsorted(self.t, t, side="right")))
        image = self.plots(count)
        image.paste(self.robot(renderer, t, count), ROBOT[:2])
        return image


def _draw(job):
    name, times, folder, theme, prefix = job
    painter = Painter(*prepare(name, theme), theme=theme)
    with mujoco.Renderer(painter.demo.model, ROBOT[3] * SCALE, ROBOT[2] * SCALE, max_geom=20000) as renderer:
        for index, t in times:
            painter.frame(renderer, t).save(f"{folder}/{prefix}{index:04d}.png")


def stills(name, times, folder: Path, theme: str = "light"):
    folder.mkdir(parents=True, exist_ok=True)
    _draw((name, list(enumerate(times)), folder, theme, f"{theme}-"))


def gif(name, duration, out: Path, workers: int, theme: str = "light"):
    """Real time: frame i shows time i / FPS."""
    times = list(enumerate(np.arange(0, duration, 1 / FPS)))
    with tempfile.TemporaryDirectory() as folder:
        jobs = [(name, times[i::workers], folder, theme, "") for i in range(workers)]
        with ProcessPoolExecutor(workers) as pool:
            list(pool.map(_draw, jobs))
        return encode(folder, out, FPS)


def encode(folder, out: Path, fps: float, lossy: int = 30, colours: int = 256) -> int:
    """The frames folder/0000.png, 0001.png, ... as a looping GIF of at most 8 MB. Returns its size."""
    raw = f"{folder}/raw.gif"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{folder}/%04d.png", "-vf",
                    f"split[a][b];[a]palettegen=stats_mode=full:max_colors={colours}[p];"
                    "[b][p]paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", raw], check=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["gifsicle", "-O3", f"--lossy={lossy}", raw, "-o", str(out)], check=True)
    size = out.stat().st_size
    if size > 8_000_000:
        raise ValueError(f"{out} has {size / 1e6:.1f} MB; the limit is 8 MB")
    return size
