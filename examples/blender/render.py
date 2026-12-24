"""Step 3, in Blender: render frames of a loop's {light,dark}.blend with Cycles into frames/ beside it.

    Blender -b --factory-startup build/blender/light.blend -P examples/blender/render.py -- \\
        --width 1800 --samples 128 [--frames 0:150:1] [--name final]

The film is transparent: compose.py lays the frames on GitHub's page colour. A frame that exists is not drawn again.
"""
import argparse
import os
import sys
import time
from pathlib import Path

import bpy

parser = argparse.ArgumentParser()
parser.add_argument("--width", type=int, default=900)
parser.add_argument("--samples", type=int, default=32)
parser.add_argument("--frames", default=":", help="start:stop:step")
parser.add_argument("--name", default="test")
options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
theme = Path(bpy.data.filepath).stem
cycles = bpy.context.preferences.addons["cycles"].preferences    # of this run only: nothing is saved
cycles.compute_device_type = os.environ.get("CYCLES_DEVICE", "METAL")    # OPTIX or CUDA on an NVIDIA card
cycles.refresh_devices()
for device in cycles.devices:
    device.use = device.type == cycles.compute_device_type
render = scene.render
render.engine = "CYCLES"
engine = scene.cycles
engine.device = "GPU"
engine.samples, engine.use_adaptive_sampling, engine.adaptive_threshold = options.samples, True, 0.02
engine.use_denoising, engine.denoiser, engine.denoising_use_gpu = True, "OPENIMAGEDENOISE", True
engine.max_bounces, engine.diffuse_bounces, engine.glossy_bounces = 6, 3, 3
engine.transparent_max_bounces = scene.get("see_through", 4)      # more where many trails lie behind each other
engine.seed, engine.use_animated_seed = 0, False                  # the same noise in every frame: still parts stay still
engine.sample_clamp_indirect = 4.0
render.use_persistent_data = True
render.use_motion_blur, render.motion_blur_position = True, "CENTER"
render.resolution_x, render.resolution_y, render.resolution_percentage = options.width, options.width // 2, 100
render.film_transparent = True
render.image_settings.file_format, render.image_settings.color_mode = "PNG", "RGBA"
render.image_settings.compression = 40
scene.view_settings.view_transform = "Khronos PBR Neutral"

folder = Path(bpy.data.filepath).parent / "frames" / options.name / theme
folder.mkdir(parents=True, exist_ok=True)
start, stop, step = (int(x) if x else None for x in (options.frames.split(":") + ["", ""])[:3])
for frame in range(scene.frame_start, scene.frame_end + 1)[slice(start, stop, step)]:
    out = folder / f"{frame:04d}.png"
    if out.exists():
        continue
    begin = time.time()
    scene.frame_set(frame)
    render.filepath = str(folder / "part.png")
    bpy.ops.render.render(write_still=True)
    (folder / "part.png").rename(out)
    print(f"frame {frame}: {time.time() - begin:.1f} s", flush=True)
