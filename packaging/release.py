"""Builds the motion library, checking its proofs, and packages it for people who have no Rattle: an archive with
the shared library, its headers and files for CMake and pkg-config, a Python wheel and their SHA-256 sums, in build/release/. It publishes nothing.
build/release-source.json says which commit they were built from, or null if the tree had changes or git could not tell.

    docker compose run --rm rattle python3 packaging/release.py

It packages only what it has just had Bazel build from this tree, with the Rattle sources and compiler in
build/rattle-src, and refuses unproved modules and axioms. The licenses come from the same sources. The same inputs
give the same bytes. Bazel starts from an empty folder, which is deleted afterwards, so that every proof is made here, the
standard library's too. With --disk-cache FOLDER, Bazel takes proofs whose inputs are the same from there and from earlier
builds (docs/trust.md): CI tries the packages so. Never make a release with it.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RATTLE = ROOT / "build/rattle-src"  # Rattle's repository
OUT = ROOT / "build/release"
SOURCE = ROOT / "build/release-source.json"  # not in OUT, which holds only what is published
# The oldest glibc that docs/install.md promises, and the only libraries the shared library may link.
GLIBC_PROMISED = (2, 34)
GLIBC_LIBRARIES = {"libc.so.6", "libm.so.6", "ld-linux-x86-64.so.2"}
DISTRIBUTION = "verified_trajectories_motion"
# A library's theorem needs those of every crate below it, so these check the proofs of all that is linked.
TARGETS = ("//motion", "//joint_loop", "//ffi:motion_ffi", "//ffi:motion_shared")
# Targets whose build would not check all of their proofs.
UNPROVED = " + ".join(f"attr({name}, {value}, //...)" for name, value in
                      (("unproved", r'"\[.+\]"'), ("axioms", r'"\[.+\]"'), ("proves_on_build", 0), ("proved", 0)))


def version():
    """The version in VERSION, which the header, the Python package and the install guide must state too."""
    number = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", number):
        sys.exit(f"VERSION is {number!r}, not three numbers with dots")
    for path, line in (("include/motion.h", f'#define MOTION_VERSION "{number}"'),
                       ("python/motion/__init__.py", f'__version__ = "{number}"')):
        if line not in (ROOT / path).read_text().splitlines():
            sys.exit(f"{path} does not say {line!r}, as VERSION does")
    # Check the shipped guide's title, file names and versioned links.
    guide = (ROOT / "docs/install.md").read_text()
    lost = [link for link in re.findall(r"\]\(([^)\s]+)", guide) if not link.startswith(("https://", "#"))]
    if lost:
        sys.exit(f"docs/install.md links {', '.join(lost)}, which leads nowhere from inside the packages")
    stated = set(re.findall(r"(?:\(|motion-|/v)(\d+\.\d+\.\d+)", guide))
    if stated != {number}:
        sys.exit(f"docs/install.md names version {', '.join(sorted(stated))}, but VERSION says {number}")
    return number


def commit():
    """The commit that the tree is, without any change or new file, else None."""
    # An unpacked archive may even be inside an unrelated checkout.
    if not (ROOT / ".git").exists():
        return None

    def git(*words):
        return subprocess.run(["git", "-c", "safe.directory=*", "--no-optional-locks", *words], cwd=ROOT, check=True,
                              stdout=subprocess.PIPE, text=True).stdout.strip()
    try:
        return None if git("status", "--porcelain") else git("rev-parse", "HEAD")
    except (OSError, subprocess.CalledProcessError):
        return None


def proved_library(folder, cache=None):
    """Has Bazel build the shared library from this tree, which checks the proofs, and returns the path of a copy in `folder`.

    Bazel's usual output folder outlives a checkout and has the proofs of earlier builds, so only a trial with a cache uses it."""
    fresh = [] if cache else [f"--output_base={folder / 'bazel'}"]
    caching = [f"--disk_cache={cache}"] if cache else []

    def bazel(command, *words):
        return subprocess.run(
            ["bazel", *fresh, "--ignore_all_rc_files", "--host_jvm_args=-Xmx3g", command, *caching,
             "--lockfile_mode=error", f"--override_module=rattle={RATTLE / 'rattle'}", *words],
            cwd=ROOT / "rattle", check=True, stdout=subprocess.PIPE, text=True).stdout

    try:
        loose = bazel("query", UNPROVED).split()
        if loose:
            sys.exit(f"unproved modules, axioms or proof-skipping targets in: {' '.join(loose)}")
        # No links in rattle/ to a folder that goes away.
        bazel("build", "--local_resources=memory=5000", *(["--symlink_prefix=/"] if fresh else []), *TARGETS)
        return shutil.copy(Path(bazel("info", "bazel-bin").strip()) / "ffi/motion_shared", folder / "libmotion.so")
    finally:
        if fresh:
            bazel("clean", "--expunge")


def check_links(library):
    """Refuses a library that would not load wherever docs/install.md says it does."""
    report = subprocess.run(["readelf", "--wide", "--dynamic", "--version-info", library],
                            check=True, stdout=subprocess.PIPE, text=True).stdout
    other = set(re.findall(r"\(NEEDED\)\s+Shared library: \[(.*)\]", report)) - GLIBC_LIBRARIES
    if other:
        sys.exit(f"the library links {', '.join(sorted(other))}, which is not part of glibc")
    for name in re.findall(r"Name: GLIBC_(\w+(?:\.\w+)*)", report):
        if not re.fullmatch(r"[\d.]+", name) or tuple(map(int, name.split("."))) > GLIBC_PROMISED:
            sys.exit(f"the library needs GLIBC_{name}, which docs/install.md does not promise")


def packaged(name, number):
    """A file of packaging/ with the version filled in."""
    return (ROOT / "packaging" / name).read_text().replace("@VERSION@", number).encode()


def licenses():
    """(name in an artifact, contents): this project's license, and every license and notice in Rattle's sources,
    laid out as they are there, so that the paths in its notices lead to them."""
    paths = {Path("LICENSE"), Path("NOTICE")}
    for top in ("rattle", "antt", "x86-model"):
        for folder, folders, files in os.walk(RATTLE / top):
            folder = Path(folder).relative_to(RATTLE)
            # rattle/build holds the compiler.
            folders[:] = [f for f in folders if not f.startswith((".", "bazel-")) and folder / f != Path("rattle/build")]
            paths |= {folder / f for f in files
                      if f.startswith(("LICENSE", "UNLICENSE", "COPYING", "COPYRIGHT", "NOTICE", "AUTHORS"))
                      or (f == "readme" and "third_party" in folder.parts)}
    found = {path.as_posix(): (RATTLE / path).read_bytes() for path in paths}

    # Every folder of third-party code and every notice that a notice names must be among them.
    shipped = {name for path in paths for above, name in zip(path.parts, path.parts[1:-1]) if above == "third_party"}
    missing = set()
    for path in paths:
        if not path.name.startswith("NOTICE"):
            continue
        text = found[path.as_posix()].decode()
        missing |= {f"third_party/{name}" for name in re.findall(r"third_party/([\w-]+)", text)
                    if name != "PROJECT" and name not in shipped}
        missing |= {name for name in re.findall(r"(?:bootstrap/LICENSE-[A-Z]+|(?:rattle|antt|x86-model|compiler)/[\w/-]*NOTICE(?:\.md)?)", text)
                    if name not in found and f"rattle/{name}" not in found}
    if missing:
        sys.exit(f"Rattle's notices name what has no license under {RATTLE}: {', '.join(sorted(missing))}")

    own = [(name, (ROOT / name).read_bytes()) for name in ("LICENSE", "COMMERCIAL.md")]
    return own + [(f"licenses/rattle/{name}", data) for name, data in sorted(found.items())]


def archive(path, top, files):
    """A .tar.gz of (name, contents, mode) under the folder `top`."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, data, mode in sorted(files):
            entry = tarfile.TarInfo(f"{top}/{name}")
            entry.size, entry.mode, entry.mtime = len(data), mode, 0
            tar.addfile(entry, io.BytesIO(data))
    with open(path, "wb") as out, gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as packed:
        packed.write(raw.getvalue())


def wheel(path, info, files):
    """A wheel of (name, contents, mode); `info` is its .dist-info folder."""
    record = []
    for name, data, _ in sorted(files):
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        record.append(f"{name},sha256={digest},{len(data)}")
    record.append(f"{info}/RECORD,,")
    with zipfile.ZipFile(path, "w") as out:
        for name, data, mode in sorted(files) + [(f"{info}/RECORD", ("\n".join(record) + "\n").encode(), 0o644)]:
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (0o100000 | mode) << 16
            out.writestr(entry, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--disk-cache", metavar="FOLDER", help="take unchanged proofs from here; not for a release")
    arguments = parser.parse_args()

    # First, so that a refusal leaves no earlier files behind to be taken for new ones.
    if OUT.exists():
        shutil.rmtree(OUT)
    SOURCE.unlink(missing_ok=True)
    source = commit()
    number = version()
    notices = [(name, data, 0o644) for name, data in licenses()]
    # Not in /tmp, which Bazel hides from what it runs.
    place = Path.home() / ".cache"
    place.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="motion-release-", dir=place) as folder:
        built = Path(proved_library(Path(folder), arguments.disk_cache))
        check_links(built)
        library = built.read_bytes()
    OUT.mkdir(parents=True)

    top = f"motion-{number}-linux-x86_64"
    headers = ("motion.h", "motion_controller.h", "motion_joints_controller.h", "motion_queries.h", "motion.hpp")
    archive(OUT / f"{top}.tar.gz", top, notices + [
        (f"include/{name}", (ROOT / "include" / name).read_bytes(), 0o644) for name in headers
    ] + [
        ("lib/libmotion.so", library, 0o755),
        ("lib/cmake/motion/motion-config.cmake", packaged("motion-config.cmake", number), 0o644),
        ("lib/cmake/motion/motion-config-version.cmake", packaged("motion-config-version.cmake.in", number), 0o644),
        ("lib/pkgconfig/motion.pc", packaged("motion.pc.in", number), 0o644),
        ("INSTALL.md", (ROOT / "docs/install.md").read_bytes(), 0o644),
    ])

    tag = f"py3-none-manylinux_{GLIBC_PROMISED[0]}_{GLIBC_PROMISED[1]}_x86_64"
    info = f"{DISTRIBUTION}-{number}.dist-info"
    metadata = "\n".join([
        "Metadata-Version: 2.1",
        f"Name: {DISTRIBUTION.replace('_', '-')}",
        f"Version: {number}",
        "Summary: Motion planning for one joint or several over one proved planner. x86-64 Linux; noncommercial use only",
        "License: PolyForm-Noncommercial-1.0.0; the shared library includes Apache-2.0 and other code, see licenses/",
        "Project-URL: Source, https://github.com/allwinlucious/verified-trajectories",
        "Requires-Python: >=3.9",
        "Description-Content-Type: text/markdown",
        "",
        (ROOT / "docs/install.md").read_text(),
    ])
    contents = f"Wheel-Version: 1.0\nGenerator: packaging/release.py\nRoot-Is-Purelib: false\nTag: {tag}\n"
    wheel(OUT / f"{DISTRIBUTION}-{number}-{tag}.whl", info, [
        ("motion/__init__.py", (ROOT / "python/motion/__init__.py").read_bytes(), 0o644),
        ("motion/queries.py", (ROOT / "python/motion/queries.py").read_bytes(), 0o644),
        ("motion/controller.py", (ROOT / "python/motion/controller.py").read_bytes(), 0o644),
        ("motion/joints_controller.py", (ROOT / "python/motion/joints_controller.py").read_bytes(), 0o644),
        ("motion/libmotion.so", library, 0o755),
        (f"{info}/METADATA", metadata.encode(), 0o644),
        (f"{info}/WHEEL", contents.encode(), 0o644),
    ] + [(f"{info}/{name}", data, mode) for name, data, mode in notices])

    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(OUT.iterdir()))
    (OUT / "SHA256SUMS").write_text(sums)
    SOURCE.write_text(json.dumps({"commit": source if source == commit() else None, "sha256": {
        name: digest for digest, name in map(str.split, sums.splitlines())}}, indent=1) + "\n")
    print(sums, end="")


if __name__ == "__main__":
    main()
