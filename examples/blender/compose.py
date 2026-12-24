"""Step 4, in Docker: lay the frames on GitHub's page colour, add the strip with a joint's speed, and encode the loop.

    python examples/blender/compose.py --name test --still 60      one picture of each theme rendered so far
    python examples/blender/compose.py --name final                the loops: animated WebP, GIF and MP4

Reads build/blender/frames/NAME/{light,dark}/ and writes build/blender/NAME-{light,dark}.*
"""
import argparse
import json
import subprocess
from functools import cache
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

BUILD = Path(__file__).resolve().parents[2] / "build" / "blender"
MOTION = json.loads((BUILD / "motion.json").read_text())
FONT = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
LOOKS = {"light": dict(page="#ffffff", text="#59636e", line="#1f6feb", limit="#8b949e", fill=(31, 111, 235, 26)),
         "dark": dict(page="#0d1117", text="#9198a1", line="#58a6ff", limit="#6e7681", fill=(88, 166, 255, 34))}
QUALITY = 78                                   # of the WebP
JOINT = 0                                      # the strip shows the base joint
FINE = 3                                       # the strip is drawn larger and scaled down


def strip(theme, width, height, frame):
    """The base joint's speed over the whole cycle, its limit, and where the cycle is now."""
    look, k = LOOKS[theme], FINE * width / 900
    image = Image.new("RGBA", (width * FINE, height * FINE), look["page"])
    over = Image.new("RGBA", image.size, (0, 0, 0, 0))
    pen, soft = ImageDraw.Draw(image), ImageDraw.Draw(over)
    font = ImageFont.truetype(str(FONT), round(11.5 * k))
    left, right, top, bottom = 170 * k, 860 * k, 9 * k, image.height - 8 * k
    limit = MOTION["speed_limit"][JOINT]
    speed = np.abs(np.array(MOTION["speed"][JOINT]))
    times = np.array(MOTION["path_t"]) / MOTION["duration"]
    x, y = left + (right - left) * times, bottom - (bottom - top) * speed / limit
    now = frame / len(MOTION["frames"])
    here = left + (right - left) * now
    line = list(zip(x, y))
    soft.polygon([(left, bottom), *line, (right, bottom)], fill=look["fill"])
    image.alpha_composite(over)
    pen.line([(left, bottom), (right, bottom)], fill=look["limit"], width=round(0.6 * k))
    for a in np.arange(left, right, 9 * k):    # the limit, dashed
        pen.line([(a, top), (min(a + 5 * k, right), top)], fill=look["limit"], width=round(1.1 * k))
    pen.line(line, fill=look["line"], width=round(1.6 * k), joint="curve")
    r, level = 3.6 * k, np.interp(now, times, y)
    pen.ellipse([here - r, level - r, here + r, level + r], fill=look["line"])
    pen.text((left - 10 * k, top), "limit", font=font, fill=look["text"], anchor="rm")
    pen.text((left - 10 * k, (top + bottom) / 2 + 6 * k), "speed of the base joint", font=font, fill=look["text"], anchor="rm")
    return image.resize((width, height), Image.LANCZOS)


@cache
def edge(width, height):
    """Lets the shadow on the ground fade out before the picture ends."""
    x, y = (np.minimum(np.arange(n), np.arange(n)[::-1]) for n in (width, height))
    away = np.clip(np.minimum(x[None], y[:, None]) / (0.03 * width), 0, 1)
    return Image.fromarray(np.uint8(np.round(255 * away * away * (3 - 2 * away))))


def picture(name, theme, frame, width=None):
    drawn = Image.open(BUILD / "frames" / name / theme / f"{frame:04d}.png").convert("RGBA")
    if width:
        drawn = drawn.resize((width, width * drawn.height // drawn.width), Image.LANCZOS)
    band = round(drawn.width * 0.062)
    drawn.putalpha(ImageChops.multiply(drawn.getchannel("A"), edge(*drawn.size)))
    page = Image.new("RGBA", (drawn.width, drawn.height + band), LOOKS[theme]["page"])
    page.alpha_composite(drawn)
    page.paste(strip(theme, drawn.width, band, frame), (0, drawn.height))
    return page.convert("RGB")


def loop(name, theme, width=None):
    """Writes the loop as WebP, GIF and MP4 and returns their sizes."""
    numbers = sorted(int(p.stem) for p in (BUILD / "frames" / name / theme).glob("[0-9]*.png"))
    step = numbers[1] - numbers[0]
    if numbers != list(range(0, len(MOTION["frames"]), step)):
        raise SystemExit(f"{name}/{theme}: frames are missing")
    frames = [np.asarray(picture(name, theme, n, width)) for n in numbers]
    # Where nothing moves, the renderer still leaves differences of a level or two. Taking the usual value there keeps
    # these places perfectly still and the file small.
    usual = np.median(np.stack(frames[::max(1, len(frames) // 24)]), axis=0).astype(np.int16)
    still = []
    for frame in frames:
        change = np.abs(frame - usual).max(axis=2, keepdims=True)
        keep = np.clip((change - 2) / 4, 0, 1)
        still.append(Image.fromarray(np.uint8(np.round(usual + keep * (frame - usual)))))
    out = BUILD / f"{name}-{theme}"
    ms = 1000 * step // MOTION["fps"]
    still[0].save(out.with_suffix(".webp"), save_all=True, append_images=still[1:], duration=ms, loop=0,
                  quality=QUALITY, method=4, minimize_size=False, allow_mixed=False)
    folder = BUILD / "frames" / name / f"{theme}-page"
    folder.mkdir(exist_ok=True)
    for i, image in enumerate(still):
        image.save(folder / f"{i:04d}.png", compress_level=1)
    source = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", f"{MOTION['fps']}/{step}", "-i", str(folder / "%04d.png")]
    subprocess.run([*source, "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-crf", "20", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out.with_suffix(".mp4"))], check=True)
    palette = "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    subprocess.run([*source, "-vf", palette, "-loop", "0", str(out.with_suffix(".gif"))], check=True)
    return {kind: (out.with_suffix("." + kind)).stat().st_size for kind in ("webp", "gif", "mp4")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="test")
    parser.add_argument("--still", type=int)
    parser.add_argument("--width", type=int)
    parser.add_argument("--theme", choices=list(LOOKS))
    options = parser.parse_args()
    for theme in [options.theme] if options.theme else LOOKS:
        if options.still is None:
            sizes = loop(options.name, theme, options.width)
            print(theme, ", ".join(f"{kind} {size / 1e6:.2f} MB" for kind, size in sizes.items()))
        elif (BUILD / "frames" / options.name / theme / f"{options.still:04d}.png").exists():
            picture(options.name, theme, options.still, options.width).save(BUILD / f"{options.name}-{theme}.png")


if __name__ == "__main__":
    main()
