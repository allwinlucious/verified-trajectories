"""Checks what packaging/release_smoke/inside.sh installed: the version, a loop with replan, which no example has, and the
licenses in the archive and the wheel.

    check.py <unpacked archive> <version>, with the wheel installed
"""
import re
import sys
from importlib import metadata
from pathlib import Path

import motion

prefix, version = Path(sys.argv[1]), sys.argv[2]


def need(condition, message):
    if not condition:
        sys.exit(f"smoke test: {message}")


# The package is the installed one, with its own library.
need(motion.__file__.startswith(sys.prefix + "/"), f"imported {motion.__file__}, not the installed package")
need(motion.__version__ == version, f"motion.__version__ is {motion.__version__}, not {version}")
installed = metadata.distribution("verified-trajectories-motion")
need(installed.version == version, f"the wheel says version {installed.version}, not {version}")

# The loop of replan's own description. It may change to a new motion that is shorter, if only by a rounding, and it arrives as
# soon as the first plan does.
request = dict(target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
followed = motion.plan(current=(0, 0, 0), **request)
need(1.4833 < followed.duration < 1.4834, f"the first plan takes {followed.duration} s")
count = cycles = 0
while count * 0.001 < followed.duration and cycles < 2000:
    count, cycles = count + 1, cycles + 1
    state = followed.sample(count * 0.001)
    new = motion.replan(followed, count, 0.001, state, **request)
    if new is not followed:
        followed, count = new, 0
need(cycles == 1484, f"the loop with replan ends after {cycles} cycles")
need(abs(state.p - 1) < 1e-12 and abs(state.v) < 1e-12, f"the loop with replan ends at {state}")

info = Path(installed.locate_file(f"verified_trajectories_motion-{version}.dist-info"))


def licenses(folder):
    paths = [folder / "LICENSE", folder / "COMMERCIAL.md", *(folder / "licenses").rglob("*")]
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in paths if p.is_file()}


archived, wheeled = licenses(prefix), licenses(info)
required = ["LICENSE", "COMMERCIAL.md"] + [f"licenses/rattle/{name}" for name in (
    "LICENSE", "NOTICE", "rattle/LICENSE", "rattle/NOTICE", "antt/LICENSE", "antt/NOTICE.md")]
for name in required:
    need(archived.get(name), f"the archive has no {name}")
    need(wheeled.get(name), f"the wheel has no {name}")
need((prefix / "INSTALL.md").is_file(), "the archive has no INSTALL.md")
differing = sorted(n for n in archived.keys() | wheeled.keys() if archived.get(n) != wheeled.get(n))
need(not differing, f"the archive and the wheel differ in {', '.join(differing[:5])}")

# The third-party folders that the notices name are there.
shipped = {name for path in archived for above, name in zip(path.split("/"), path.split("/")[1:-1])
           if above == "third_party"}
for path, data in archived.items():
    if path.rsplit("/", 1)[-1].startswith("NOTICE"):
        for name in re.findall(r"third_party/([\w-]+)", data.decode()):
            need(name == "PROJECT" or name in shipped, f"{path} names third_party/{name}, which has no license here")
