#!/usr/bin/env bash
# Installs the artifacts of tools/release.py in clean x86-64 containers and runs the C++, Rust and Python examples
# against what was installed. The containers see the artifacts and the examples, not the rest of the repository,
# and have no network. AlmaLinux 9 has the oldest glibc that docs/install.md promises.
#     tools/release_smoke.sh [folder of the artifacts, default build/release]
set -euo pipefail
cd "$(dirname "$0")/.."
release=$(cd "${1:-build/release}" && pwd)
image=motion-release-smoke-$$
trap 'docker image rm "$image" >/dev/null 2>&1 || true' EXIT
for base in almalinux:9 ubuntu:24.04; do
    echo "== $base"
    docker build -q --platform linux/amd64 --build-arg BASE="$base" -t "$image" tools/release_smoke >/dev/null
    docker run --rm --platform linux/amd64 --network none \
        -v "$release:/release:ro" -v "$PWD/examples/library:/examples:ro" -v "$PWD/tools/release_smoke:/smoke:ro" \
        "$image" bash /smoke/inside.sh
done
