"""One loop from both, in Docker: the humanoid, then the arm, with a short fade from one to the other.

    python examples/blender/join.py final build/both     writes build/both-{light,dark}.gif, 900 pixels wide

Run compose.py for both loops with this name first: it leaves the finished pages in frames/NAME/THEME-page/. Both robots
are at rest where the fade is, and the picture stands still for it, so the motions stay in real time.
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

name, out = sys.argv[1:]
LOOPS = [Path("build/blender-humanoid"), Path("build/blender")]
SIZE = 900, 530
FADE = 0.4                                     # seconds
PALETTE = "split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
fps, = {json.loads((loop / "motion.json").read_text())["fps"] for loop in LOOPS}
fade = round(FADE * fps)


def pages(theme):
    loops = [[Image.open(page).convert("RGB").resize(SIZE, Image.LANCZOS)
              for page in sorted((loop / "frames" / name / f"{theme}-page").glob("*.png"))] for loop in LOOPS]
    for loop, following in zip(loops, loops[1:] + loops[:1]):
        yield from loop
        for i in range(1, fade + 1):
            x = i / (fade + 1)
            yield Image.blend(loop[-1], following[0], x * x * (3 - 2 * x))


for theme in ("light", "dark"):
    path = Path(f"{out}-{theme}.gif")
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                "{}x{}".format(*SIZE), "-framerate", str(fps), "-i", "-", "-vf", PALETTE, "-loop", "0",
                                str(path)], stdin=subprocess.PIPE)
    for page in pages(theme):
        encoder.stdin.write(page.tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")
    print(path, f"{path.stat().st_size / 1e6:.1f} MB")
