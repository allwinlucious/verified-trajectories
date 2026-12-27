"""One GIF from four loops, in Docker: the humanoid, the arm, the hand and the delta robot, with a short fade from one
to the next.

    python examples/blender/join.py final build/both     writes build/both-{light,dark}.gif, 900 pixels wide

Run compose.py for the three Blender loops with this name first: it leaves the finished pages in
frames/NAME/THEME-page/. The delta robot's loop is its demo's clip in examples/media/, with its own colours and pauses;
blank rows are cut off above and below it. The robots are at rest where the fade is, and the picture stands still for
it, so each motion keeps its own speed.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

name, out = sys.argv[1:]
LOOPS = [Path("build/blender-humanoid"), Path("build/blender"), Path("build/blender-hand")]
DELTA = "examples/media/delta-{}.gif"
SIZE = 900, 530
TOP = 8                                        # rows cut off above the delta robot's clip; the rest come off below
FADE = 0.4                                     # seconds
STILL = 2                                      # a pixel that changes by at most this many of 255 levels stays as it is
DITHER = "dither=bayer:bayer_scale=4:diff_mode=rectangle"
fps, = {json.loads((loop / "motion.json").read_text())["fps"] for loop in LOOPS}
fade = round(FADE * fps)


def quiet(loop):
    """The pages of a loop without the renderer's faint noise, which would take a quarter of the file."""
    shown = loop[0]
    for page in loop:
        change = np.abs(page.astype(np.int16) - shown).max(axis=2, keepdims=True)
        shown = np.where(change <= STILL, shown, page)
        yield shown


def between(last, first):
    """The pages of a fade."""
    for i in range(1, fade + 1):
        x = i / (fade + 1)
        yield np.asarray(Image.blend(Image.fromarray(last), Image.fromarray(first), x * x * (3 - 2 * x)))


def pages(loops):
    """The pages of the Blender loops, each followed by a fade to the next, the last one's back to the first. Each loop
    starts afresh, so nothing of the one before stays behind."""
    for loop, following in zip(loops, loops[1:] + loops[:1]):
        yield from quiet(loop)
        yield from between(loop[-1], following[0])


def ffmpeg(pictures, *arguments):
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                "{}x{}".format(*SIZE), "-framerate", str(fps), "-i", "-", *arguments],
                               stdin=subprocess.PIPE)
    for page in pictures:
        encoder.stdin.write(page.tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")


def encode(pictures, path, dither=DITHER):
    """`pictures()` as a GIF: first its 256 colours, then the pictures."""
    palette = path.with_suffix(".png")
    ffmpeg(pictures(), "-vf", "palettegen=stats_mode=full", str(palette))
    ffmpeg(pictures(), "-i", str(palette), "-lavfi", f"paletteuse={dither}", "-loop", "0", str(path))
    return path


def fade_clip(last, first, path):
    """A fade to or from the delta robot. Dithering would only make these few pictures larger."""
    raw = encode(lambda: between(last, first), path.with_suffix(".raw.gif"), "dither=none:diff_mode=rectangle")
    subprocess.run(["gifsicle", "-O3", "--lossy=20", str(raw), "-o", str(path)], check=True)
    return path


def crop(theme, path):
    """The delta robot's clip at the size of the others, and its first and last page."""
    clip = Image.open(DELTA.format(theme))
    for i in range(clip.n_frames):
        clip.seek(i)
        page = np.asarray(clip.convert("RGB"), np.int16)
        cut = np.concatenate((page[:TOP], page[TOP + SIZE[1]:]))
        if np.abs(cut - page[0, 0]).max() > STILL:
            raise SystemExit(f"{DELTA.format(theme)}: the rows to cut off are not blank")
    subprocess.run(["gifsicle", "--unoptimize", "--crop", "0,{}+{}x{}".format(TOP, *SIZE), DELTA.format(theme),
                    "-o", str(path)], check=True)
    clip = Image.open(path)
    ends = []
    for i in (0, clip.n_frames - 1):
        clip.seek(i)
        ends.append(np.asarray(clip.convert("RGB")))
    return ends


def join(theme):
    """Writes the GIF of one theme. Its pages are let go on return, before the next theme's are read."""
    path = Path(f"{out}-{theme}.gif")
    loops = [[np.asarray(Image.open(page).convert("RGB").resize(SIZE, Image.LANCZOS))
              for page in sorted((loop / "frames" / name / f"{theme}-page").glob("*.png"))] for loop in LOOPS]
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        delta = folder / "delta.gif"
        first, last = crop(theme, delta)
        blender = encode(lambda: pages(loops), folder / "blender.gif")
        into = fade_clip(loops[-1][-1], first, folder / "into.gif")
        back = fade_clip(last, loops[0][0], folder / "back.gif")
        kept = sum(map(len, loops)) + (len(loops) - 1) * fade        # all but the fade from the hand to the humanoid
        subprocess.run(["gifsicle", "--no-warnings", "-O3", "--loopcount=forever", str(blender), f"#0-{kept - 1}",
                        str(into), str(delta), str(back), "-o", str(path)], check=True)
    print(path, f"{path.stat().st_size / 1e6:.1f} MB")


for theme in ("light", "dark"):
    join(theme)
