"""One GIF from the four loops, in Docker: the humanoid, the arm, the hand and the delta robot, with a short fade from
one to the next.

    python examples/blender/join.py final build/both     writes build/both-{light,dark}.gif, 900 pixels wide

Run compose.py for all loops with this name first: it leaves the finished pages in frames/NAME/THEME-page/. Every frame
has to be there, so a clip made with --step cannot be joined. The robots are at rest where the fade is, and the picture
stands still for it, so the motions stay in real time.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

name, out = sys.argv[1:]
LOOPS = [Path("build/blender-humanoid"), Path("build/blender"), Path("build/blender-hand"),
         Path("build/blender-delta")]
SIZE = 900, 530
FADE = 0.4                                     # seconds
STILL = 2                                      # a pixel that changes by at most this many of 255 levels stays as it is
DITHER = "dither=bayer:bayer_scale=4:diff_mode=rectangle"
MOTIONS = [json.loads((loop / "motion.json").read_text()) for loop in LOOPS]
fps, = {motion["fps"] for motion in MOTIONS}
fade = round(FADE * fps)


def quiet(loop):
    """The pages of a loop without the renderer's faint noise, which would take a quarter of the file."""
    shown = loop[0]
    for page in loop:
        change = np.abs(page.astype(np.int16) - shown).max(axis=2, keepdims=True)
        shown = np.where(change <= STILL, shown, page)
        yield shown


def pages(loops):
    """The pages of the loops, with the fades. Each loop starts afresh, so nothing of the one before stays behind."""
    for loop, following in zip(loops, loops[1:] + loops[:1]):
        yield from quiet(loop)
        for i in range(1, fade + 1):
            x = i / (fade + 1)
            yield np.asarray(Image.blend(*map(Image.fromarray, (loop[-1], following[0])), x * x * (3 - 2 * x)))


def ffmpeg(pictures, *arguments):
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                "{}x{}".format(*SIZE), "-framerate", str(fps), "-i", "-", *arguments],
                               stdin=subprocess.PIPE)
    for page in pictures:
        encoder.stdin.write(page.tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")


def join(theme):
    """Writes the GIF of one theme. Its pages are let go on return, before the next theme's are read."""
    loops = [[np.asarray(Image.open(page).convert("RGB").resize(SIZE, Image.LANCZOS))
              for page in sorted((loop / "frames" / name / f"{theme}-page").glob("*.png"))] for loop in LOOPS]
    for folder, loop, motion in zip(LOOPS, loops, MOTIONS):
        if len(loop) != len(motion["frames"]):
            raise SystemExit(f"{folder}: {name} has {len(loop)} {theme} pages for {len(motion['frames'])} frames")
    path, palette = Path(f"{out}-{theme}.gif"), Path(f"{out}-{theme}-palette.png")
    # The 256 colours are those of the first three loops. The delta robot's scene has the same materials and light.
    ffmpeg(pages(loops[:3]), "-vf", "palettegen=stats_mode=full", str(palette))
    ffmpeg(pages(loops), "-i", str(palette), "-lavfi", f"paletteuse={DITHER}", "-loop", "0", str(path))
    palette.unlink()
    print(path, f"{path.stat().st_size / 1e6:.1f} MB")


for theme in ("light", "dark"):
    join(theme)
