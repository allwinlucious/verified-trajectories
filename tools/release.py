"""Packages the built motion library for people who have no Rattle: an archive with the shared library and its
header, a Python wheel and their SHA-256 sums, in build/release/. It publishes nothing.

    docker compose run --rm py python tools/release.py

It builds no code: the shared library comes from `bazel build //motion //ffi:motion_ffi //ffi:motion_shared`
(docs/install.md), which checks the proofs. It reads it from MOTION_LIBRARY or build/libmotion.so, and the
licenses of what Rattle links into it from the Rattle sources (--rattle). The same inputs give the same bytes.
"""
import argparse
import base64
import gzip
import hashlib
import io
import os
import re
import shutil
import struct
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The oldest glibc that docs/install.md promises. A library that needs a newer one is refused.
GLIBC_PROMISED = (2, 34)
DISTRIBUTION = "verified_trajectories_motion"
MACHINE_X86_64, SHARED_OBJECT = 62, 3


def version():
    """The version in VERSION, which the header and the Python package must state too."""
    number = (ROOT / "VERSION").read_text().strip()
    for path, line in (("include/motion.h", f'#define MOTION_VERSION "{number}"'),
                       ("python/motion/__init__.py", f'__version__ = "{number}"')):
        if line not in (ROOT / path).read_text().splitlines():
            sys.exit(f"{path} does not say {line!r}, as VERSION does")
    return number


def glibc_needed(library):
    """The newest glibc whose symbols the library asks for."""
    if library[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", library, 16) != (SHARED_OBJECT, MACHINE_X86_64):
        sys.exit("the library is not an x86-64 ELF shared object")
    needed = [tuple(map(int, m.split(b"."))) for m in re.findall(rb"GLIBC_(\d+(?:\.\d+)+)\x00", library)]
    if not needed:
        sys.exit("the library names no glibc version")
    newest = max(needed)
    if newest > GLIBC_PROMISED:
        sys.exit(f"the library needs glibc {'.'.join(map(str, newest))}, newer than docs/install.md promises")
    return GLIBC_PROMISED


def licenses(rattle):
    """(name in an artifact, contents): this project's license, and those of what Rattle links into the library."""
    found = [(name, (ROOT / name).read_bytes()) for name in ("LICENSE", "COMMERCIAL.md")]
    for name in ("LICENSE", "NOTICE"):
        found.append((f"licenses/rattle/{name}", (rattle / name).read_bytes()))
    third_party = []
    for top in ("library", "compiler/backend"):
        for folder, _, files in os.walk(rattle / top):
            path = Path(folder).relative_to(rattle)
            if "third_party" not in path.parts:
                continue
            third_party += [path / f for f in files if f.startswith(("LICENSE", "COPYING", "COPYRIGHT", "NOTICE", "AUTHORS"))]
    if not third_party:
        sys.exit(f"no third-party licenses under {rattle}")
    found += [(f"licenses/rattle/{path.as_posix()}", (rattle / path).read_bytes()) for path in sorted(third_party)]
    return found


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
    parser.add_argument("--library", type=Path, default=Path(os.environ.get("MOTION_LIBRARY") or ROOT / "build/libmotion.so"))
    parser.add_argument("--rattle", type=Path, default=ROOT / "build/rattle-src/rattle", help="the Rattle sources")
    parser.add_argument("--out", type=Path, default=ROOT / "build/release", help="emptied first")
    args = parser.parse_args()

    number = version()
    library = args.library.read_bytes()
    glibc = glibc_needed(library)
    notices = [(name, data, 0o644) for name, data in licenses(args.rattle)]

    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)

    top = f"motion-{number}-linux-x86_64"
    archive(args.out / f"{top}.tar.gz", top, notices + [
        ("include/motion.h", (ROOT / "include/motion.h").read_bytes(), 0o644),
        ("lib/libmotion.so", library, 0o755),
        ("INSTALL.md", (ROOT / "docs/install.md").read_bytes(), 0o644),
    ])

    tag = f"py3-none-manylinux_{glibc[0]}_{glibc[1]}_x86_64"
    info = f"{DISTRIBUTION}-{number}.dist-info"
    metadata = "\n".join([
        "Metadata-Version: 2.1",
        f"Name: {DISTRIBUTION.replace('_', '-')}",
        f"Version: {number}",
        "Summary: One-joint motion planning over proved solvers. x86-64 Linux; noncommercial use only",
        "License: PolyForm-Noncommercial-1.0.0; the shared library includes Apache-2.0 and other code, see licenses/",
        "Project-URL: Source, https://github.com/allwinlucious/verified-trajectories",
        "Requires-Python: >=3.9",
        "Description-Content-Type: text/markdown",
        "",
        (ROOT / "docs/install.md").read_text(),
    ])
    contents = f"Wheel-Version: 1.0\nGenerator: tools/release.py\nRoot-Is-Purelib: false\nTag: {tag}\n"
    wheel(args.out / f"{DISTRIBUTION}-{number}-{tag}.whl", info, [
        ("motion/__init__.py", (ROOT / "python/motion/__init__.py").read_bytes(), 0o644),
        ("motion/libmotion.so", library, 0o755),
        (f"{info}/METADATA", metadata.encode(), 0o644),
        (f"{info}/WHEEL", contents.encode(), 0o644),
    ] + [(f"{info}/{name}", data, mode) for name, data, mode in notices])

    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(args.out.iterdir()))
    (args.out / "SHA256SUMS").write_text(sums)
    print(sums, end="")


if __name__ == "__main__":
    main()
