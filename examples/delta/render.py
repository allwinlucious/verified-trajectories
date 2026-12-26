"""The cycle with torque limits as a clip, drawn by MuJoCo. Only looks: the robot is posed along the planned motion."""
import tempfile
from pathlib import Path
from types import SimpleNamespace

import mujoco
import numpy as np
from PIL import ImageDraw, ImageFont

from delta.robot import ARM, BASE, DOWN, OUT, PLATFORM, forward
from shared.render import encode, snapshot
from shared.scene import load, place_free_body
from shared.theme import THEMES

FPS, SLOWER = 25, 4
UP = np.array([0, 0, 1.25])          # of the robot's base above the floor, as in scene.xml


def links(q, p):
    """The arms, rods and platform as lines: (points, colour, opacity, radius)."""
    for i, (out, side) in enumerate(zip(OUT, np.cross(DOWN, OUT))):
        elbow = BASE * out + ARM * (np.cos(q[i]) * out + np.sin(q[i]) * DOWN) + UP
        yield [BASE * out + UP, elbow], "#f2f4f7", 1.0, 0.024
        yield [elbow - 0.045 * side, elbow + 0.045 * side], "#2b3038", 1.0, 0.012
        for offset in (-0.04 * side, 0.04 * side):
            yield [elbow + offset, p + PLATFORM * out + offset + UP], "#59636e", 1.0, 0.007
    yield [p + PLATFORM * OUT[i % 3] + UP for i in range(4)], "#2b3038", 1.0, 0.016


def clip(result, folder: Path, themes, stills=None):
    """The clip as delta-THEME.gif, or with `stills` only the frames at these times, as delta-THEME-N.png."""
    camera = dict(lookat=(0, 0, 0.75), distance=2.05, azimuth=115, elevation=-14)
    pieces = result.pieces
    gripped, released = pieces[1][0], pieces[3][0] + pieces[3][1].duration
    times = stills or np.arange(0, result.duration, 1 / (FPS * SLOWER))
    folder.mkdir(parents=True, exist_ok=True)
    for theme in themes:
        colours = THEMES[theme]
        model = load(Path(__file__).with_name("scene.xml"), theme)
        data, view = mujoco.MjData(model), SimpleNamespace(model=model, camera=camera)
        with tempfile.TemporaryDirectory() as pictures, mujoco.Renderer(model, 960, 1280) as renderer:
            trail, resting = [], []
            for n, t in enumerate(times):
                clock, motion, move, _, _ = next(x for x in reversed(pieces) if x[0] <= t)
                q = move.q0 + min(motion.sample(t - clock)[0], 1) * move.d
                p = forward(q)
                trail.append(p + UP)
                if not resting or gripped <= t < released:          # the box rides below the platform, or lies
                    resting = [p - [0, 0, 0.05] + UP]
                    if t < gripped:
                        resting = [forward(pieces[1][2].q0) - [0, 0, 0.05] + UP]
                place_free_body(model, data, "box", resting[0])
                mujoco.mj_kinematics(model, data)
                lines = [*links(q, p), (trail, colours["series"][0], 0.8, 0.003)]
                image = snapshot(view, data, renderer, lines).resize((640, 480))
                ImageDraw.Draw(image).text((12, 456), f"1/{SLOWER} speed, posed in MuJoCo, not simulated",
                                           fill=colours["text"], font=ImageFont.load_default(14))
                image.save(folder / f"delta-{theme}-{n}.png" if stills else f"{pictures}/{n:04d}.png")
            if not stills:
                encode(pictures, folder / f"delta-{theme}.gif", FPS)
