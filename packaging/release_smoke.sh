#!/usr/bin/env bash
# Installs the artifacts of packaging/release.py in clean x86-64 containers and runs the C++, Rust and Python examples
# against what was installed. The containers see the artifacts, the examples and VERSION, not the rest of the
# repository, and have no network. AlmaLinux 9 has the oldest glibc that docs/install.md promises.
#     packaging/release_smoke.sh [folder of the artifacts, default build/release]
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
release=$(cd "${1:-$root/build/release}" && pwd)
cd "$root"
tag=motion-release-smoke-$$
trap 'docker image rm "$tag-almalinux" "$tag-ubuntu" >/dev/null 2>&1 || true' EXIT
for base in almalinux:9 ubuntu:24.04; do
    echo "== $base"
    image=$tag-${base%:*}
    docker build -q --platform linux/amd64 --build-arg BASE="$base" -t "$image" packaging/release_smoke >/dev/null
    docker run --rm --platform linux/amd64 --network none \
        -v "$release:/release:ro" -v "$PWD/examples/library:/examples:ro" -v "$PWD/packaging/release_smoke:/smoke:ro" \
        -v "$PWD/VERSION:/VERSION:ro" "$image" bash /smoke/inside.sh
done
