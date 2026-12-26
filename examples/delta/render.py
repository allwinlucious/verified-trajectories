"""The clip for demo.py: both runs in turn, the robot drawn by MuJoCo beside the torques of the two runs. Only looks:
the robot is posed along the planned motion."""
import tempfile
from pathlib import Path
from types import SimpleNamespace

import mujoco
import numpy as np
import pinocchio as pin
from matplotlib.colors import to_rgb
from PIL import Image

from delta.robot import ARM, BASE, DOWN, OUT, PLATFORM, TORQUE, forward
from shared.render import SCALE, Painter, encode, plt, snapshot
from shared.scene import MENAGERIE, environment, place_free_body
from shared.theme import THEMES

FPS, SLOWER = 25, 4
PAUSE_S, END_S = 0.4, 1.2            # of the clip, after the first and the second run
WIDTH, HEIGHT = 900, 540             # pixels of the clip
ROBOT = (0, 96, 420, 418)            # x, y from the top, width, height
CAMERA = dict(lookat=(0, 0, 0.84), distance=2.1, azimuth=112, elevation=-11)

MODEL = MENAGERIE / "irb360"         # the robot's shape, fetched by examples/fetch_models.sh
REST = -0.22997                      # the motor angle at which the model is drawn [rad]
SHOULDERS = np.array([0, 0, 1.25])   # of the shoulder axes above the floor, as in scene.xml [m]
SHIFT = SHOULDERS + [0, 0, 0.274]    # from the model's frame to the scene's [m]
HALF_WIDTH = 0.05                    # from an arm's middle to each of its two rods [m]
MIDDLE = SHIFT - [0, 0, 0.211], SHIFT - [0, 0, 0.7925]   # the joints of the middle axis, at rest [m]
MESH_ARM = (1, 3, 2)                 # the model's numbers of motors 1, 2, 3
PLATFORM_PARTS = ("Link_Axis4_6", "Link_Axis4_7")
LOOK = {   # housing and arms; rods, joints and the middle axis; gripper; table
    "light": dict(white="#e9ecf0", dark="#3a414b", gripper="#8b949e", table="#c6ccd3"),
    "dark": dict(white="#c9d1d9", dark="#8b949e", gripper="#aab2bd", table="#2d333d"),
}


def rgba(colour):
    return np.array([*to_rgb(colour), 1])


def meshes():
    """(name, file, position, rotation) of each mesh of the model at rest, in the model's frame."""
    model, _, visual = pin.buildModelsFromUrdf(str(MODEL / "urdf" / "irb360_mimic.urdf"), str(MENAGERIE))
    data, placed = model.createData(), visual.createData()
    pin.updateGeometryPlacements(model, data, visual, placed, pin.neutral(model))
    for geometry, at in zip(visual.geometryObjects, placed.oMg):
        if geometry.meshPath.endswith(".STL"):
            yield Path(geometry.meshPath).stem, geometry.meshPath, at.translation.copy(), at.rotation.copy()


def rotation(axis, angle):
    return pin.exp3(angle * axis / np.linalg.norm(axis))


def between(a, b):
    """The smallest rotation that turns the direction of a into that of b."""
    axis = np.cross(a, b)
    sine = np.linalg.norm(axis)
    return rotation(axis, np.arctan2(sine, a @ b)) if sine > 1e-12 else np.eye(3)


def elbow(i, q):
    return BASE * OUT[i] + ARM * (np.cos(q) * OUT[i] + np.sin(q) * DOWN) + SHOULDERS


class Robot:
    """The model's meshes on scene.xml, in front of the page's colour, posed by the demo's kinematics."""

    def __init__(self, theme):
        look, colours = LOOK[theme], THEMES[theme]
        self.white, self.red = rgba(look["white"]), rgba(colours["diverging"][0])
        spec = environment(mujoco.MjSpec.from_file(str(Path(__file__).with_name("scene.xml"))), theme)
        for name, file, position, turn in meshes():
            part = ("white" if name in ("base_link", "Link_Axis1", "Link_Axis2", "Link_Axis3") else
                    "gripper" if name in PLATFORM_PARTS else "dark")
            quaternion = np.zeros(4)
            mujoco.mju_mat2Quat(quaternion, turn.flatten())
            spec.add_mesh(name=name, file=file)
            spec.worldbody.add_body(name=name, mocap=True).add_geom(
                type=mujoco.mjtGeom.mjGEOM_MESH, meshname=name, pos=position + SHIFT, quat=quaternion,
                rgba=rgba(look[part]))
        for i in range(3):                              # a bar in the motor's colour across the elbow
            side = np.cross(DOWN, OUT[i])
            spec.worldbody.add_body(name=f"motor{i}", mocap=True).add_geom(
                type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.027, 0, 0], rgba=rgba(colours["series"][i]),
                fromto=[*(elbow(i, REST) - 0.066 * side), *(elbow(i, REST) + 0.072 * side)])
        self.model = model = spec.compile()
        self.data = mujoco.MjData(model)
        model.light_castshadow[:] = False               # the box has a shadow of its own
        model.geom("floor").group[0] = 3                # a group that snapshot() hides
        surface, sky = rgba(colours["surface"]), model.texture("sky")
        start, size = sky.adr[0], int(sky.height[0] * sky.width[0])
        model.tex_data[start:start + 3 * size] = np.tile(np.round(255 * surface[:3]), size)
        model.vis.rgba.haze[:] = surface
        for name, colour in (("table", look["table"]), ("pick", colours["series"][6]),
                             ("place", colours["series"][6])):
            model.geom(name).rgba[:] = rgba(colour)

    def place(self, name, turn=np.eye(3), about=np.zeros(3), to=None):
        """Turns the part `name` from its rest pose by `turn` about the point `about`, which goes to `to`."""
        mocap = self.model.body(name).mocapid[0]
        self.data.mocap_pos[mocap] = (about if to is None else to) - turn @ about
        mujoco.mju_mat2Quat(self.data.mocap_quat[mocap], turn.flatten())

    def picture(self, renderer, q, box, over):
        """The robot at the motor angles `q`, the box `box` from the shoulders' middle. An arm whose motor is `over`
        its torque limit is red."""
        rest = forward(np.full(3, REST))
        moved = forward(q) - rest
        for i, k in enumerate(MESH_ARM):
            shoulder, side = BASE * OUT[i] + SHOULDERS, np.cross(DOWN, OUT[i])
            turn = rotation(np.cross(OUT[i], DOWN), q[i] - REST)
            self.place(f"Link_Axis{k}", turn, shoulder)
            self.place(f"motor{i}", turn, shoulder)
            self.model.geom_rgba[self.model.body(f"Link_Axis{k}").geomadr[0]] = self.red if over[i] else self.white
            for j, offset in ((1, HALF_WIDTH * side), (2, -HALF_WIDTH * side)):
                low, high = elbow(i, REST) + offset, rest + PLATFORM * OUT[i] + offset + SHOULDERS
                now = elbow(i, q[i]) + offset
                self.place(f"Link_Axis{k}_{j}", between(high - low, high + moved - now), low, now)
        top, bottom = MIDDLE
        along = between(bottom - top, bottom + moved - top)
        self.place("Link_Axis4_3", along, top)                      # the outer tube hangs on the base,
        self.place("Link_Axis4_4", along, bottom, bottom + moved)   # the inner one on the platform
        for name in ("Link_Axis4_5", *PLATFORM_PARTS):
            self.place(name, about=bottom, to=bottom + moved)
        place_free_body(self.model, self.data, "box", box + SHOULDERS)
        self.data.mocap_pos[self.model.body("shadow").mocapid[0]] = [*box[:2], 0.2075]
        mujoco.mj_kinematics(self.model, self.data)
        view = SimpleNamespace(model=self.model, camera=CAMERA)
        return snapshot(view, self.data, renderer, []).resize(ROBOT[2:], Image.LANCZOS)


class Clip(Painter):
    """Painter's frames with a plot of the torques for each run. `self.t` is the time in the clip."""

    def __init__(self, results, theme):
        self.results = list(results.items())
        self.theme = THEMES[theme]
        self.series, self.red = self.theme["series"][:3], self.theme["diverging"][0]
        self.timeline = SimpleNamespace(duration=max(r.duration for _, r in self.results))     # the plots' time axis
        first, second = (r.duration * SLOWER for _, r in self.results)
        self.starts = (0, first + PAUSE_S)
        self.t = np.arange(0, first + PAUSE_S + second + END_S, 1 / FPS)
        self.robot_drawing = Robot(theme)
        self.moving = []                    # (artist, function of the number of frames so far)
        self.figure()

    def now(self, count):
        """Which run the clip is in after `count` frames, and the robot's time in it [s]."""
        run = int(self.t[count - 1] >= self.starts[1])
        return run, min((self.t[count - 1] - self.starts[run]) / SLOWER, self.results[run][1].duration)

    def torques(self, run, t):
        result = self.results[run][1]
        return np.array([np.interp(t, result.times, result.torques[:, i]) for i in range(3)])

    def figure(self):
        text2, surface = self.theme["text2"], self.theme["surface"]
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": self.theme["faint"],
            "xtick.color": text2, "ytick.color": text2, "axes.labelcolor": text2, "text.color": self.theme["text"],
            "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": surface,
            "axes.facecolor": surface,
        })
        self.fig = plt.figure(figsize=(WIDTH / 100, HEIGHT / 100), dpi=100)
        page = self.fig.add_axes([0, 0, 1, 1])
        page.axis("off")

        def write(x, y, words, size=10, **style):
            return page.text(x, y, words, fontsize=size, va="center", **style)

        write(0.016, 0.958, "Delta robot: motor torques", 15, fontweight="bold")
        write(0.016, 0.026, f"1/{SLOWER} speed. The robot is posed in MuJoCo, not simulated.", color=text2)
        run_line = write(0.016, 0.893, "", 12.5, fontweight="bold")
        over_line = write(0.016, 0.850, "", 11, fontweight="bold", color=self.red)

        def words(count):
            run, t = self.now(count)
            run_line.set_text(f"run {run + 1} of 2, {self.results[run][0]}")
            over = np.flatnonzero(np.abs(self.torques(run, t)) > TORQUE) + 1
            over_line.set_text(f"OVER THE LIMIT: motor {', '.join(map(str, over))}" if len(over) else "")

        self.moving += [(run_line, words), (over_line, lambda count: None)]
        top = 1.08 * max(np.abs(r.torques).max() for _, r in self.results)
        for k, (ax, (name, result)) in enumerate(zip(self.strips(2), self.results)):
            ax.set_position([0.535, (0.505, 0.095)[k], 0.447, 0.29])
            ax.set_ylim(-top, top)
            ax.set_yticks([-TORQUE, 0, TORQUE])
            share = np.abs(result.torques).max() / TORQUE
            write(0.5, (0.867, 0.457)[k], name, 11, fontweight="bold")
            write(0.5, (0.827, 0.417)[k], f"cycle {result.duration:.3f} s,  largest torque {share:.1%} of the limit",
                  color=self.red if share > 1 else text2)
            self.plot(ax, k)
        handles = [plt.Line2D([], [], color=c, linewidth=3) for c in self.series]
        handles.append(plt.Line2D([], [], color=text2, linewidth=1.3, linestyle=(0, (4, 2))))
        self.fig.legend(handles, ["motor 1", "motor 2", "motor 3", f"limit ±{TORQUE:.0f} N m"], loc="center right",
                        bbox_to_anchor=(0.995, 0.958), ncol=4, frameon=False, fontsize=9.5, handlelength=1.4,
                        columnspacing=0.9, labelcolor=text2)
        for artist, _ in self.moving:
            artist.set_animated(True)
        self.fig.canvas.draw()
        self.background = self.fig.canvas.copy_from_bbox(self.fig.bbox)

    def plot(self, ax, k):
        """Run k's torques: all of it faint, what is over the limit red, and in colour what the robot has done."""
        t = np.linspace(0, self.results[k][1].duration, 1500)
        torques = self.torques(k, t)
        for sign in (1, -1):
            ax.axhline(sign * TORQUE, color=self.theme["text2"], linestyle=(0, (5, 3)), linewidth=1.3)
            for torque in torques:
                ax.fill_between(t, sign * TORQUE, torque, where=sign * torque > TORQUE, color=self.red, alpha=0.4,
                                linewidth=0, interpolate=True)
        for torque, colour in zip(torques, self.series):
            ax.plot(t, torque, color=self.theme["faint"], linewidth=1.0)
            line, = ax.plot([], [], color=colour, linewidth=1.8, zorder=3)
            dot, = ax.plot([], [], "o", color=colour, markersize=6.5, markeredgecolor=self.theme["surface"], zorder=5)

            def draw(count, torque=torque, line=line, dot=dot):
                run, at = self.now(count)
                end = 0 if k > run else len(t) if k < run else np.searchsorted(t, at, side="right")
                line.set_data(t[:end], torque[:end])
                dot.set_data(*(([at], [np.interp(at, t, torque)]) if k == run else ([], [])))

            self.moving += [(line, draw), (dot, lambda count: None)]
        cursor = ax.axvline(0, color=self.theme["text"], linewidth=1.0, zorder=4)

        def mark(count):
            run, at = self.now(count)
            cursor.set_visible(k == run)
            cursor.set_xdata([at, at])

        self.moving.append((cursor, mark))

    def frame(self, renderer, t):
        count = max(1, int(np.searchsorted(self.t, t, side="right")))
        image = self.plots(count)
        run, at = self.now(count)
        pieces = self.results[run][1].pieces
        start, motion, move, _, _ = next(x for x in reversed(pieces) if x[0] <= at)
        q = move.q0 + min(motion.sample(at - start)[0], 1) * move.d
        gripped, released = pieces[1][0], pieces[3][0] + pieces[3][1].duration
        box = forward(q) if gripped <= at < released else forward(pieces[1][2].q0 if at < gripped else
                                                                  pieces[3][2].q0 + pieces[3][2].d)
        over = np.abs(self.torques(run, at)) > TORQUE
        image.paste(self.robot_drawing.picture(renderer, q, box - [0, 0, 0.066], over), ROBOT[:2])
        return image


def clip(results, themes, out: Path, stills=None):
    """delta-THEME.gif in `out`, or with `stills` only the frames at these times of the clip, as delta-THEME-N.png."""
    out.mkdir(parents=True, exist_ok=True)
    for theme in themes:
        painter = Clip(results, theme)
        with tempfile.TemporaryDirectory() as pictures, \
                mujoco.Renderer(painter.robot_drawing.model, ROBOT[3] * SCALE, ROBOT[2] * SCALE) as renderer:
            for n, t in enumerate(stills or painter.t):
                painter.frame(renderer, t).save(f"{out}/delta-{theme}-{n}.png" if stills else f"{pictures}/{n:04d}.png")
            if not stills:
                size = encode(pictures, out / f"delta-{theme}.gif", FPS, lossy=40, colours=128)
                print(f"delta-{theme}.gif: {size / 1e6:.2f} MB")
        plt.close(painter.fig)
