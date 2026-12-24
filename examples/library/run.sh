#!/usr/bin/env bash
# Builds and runs the same move in Python, C++ and Rust, and checks that all three print the same numbers.
# On x86-64 Linux with python3, g++ and rustc; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export MOTION_LIBRARY="$work/libmotion.so" LD_LIBRARY_PATH="$work" PYTHONPATH=python PYTHONDONTWRITEBYTECODE=1

g++ -std=c++17 -Wall -Werror -Iinclude examples/library/move.cpp -L"$work" -lmotion -o "$work/cpp"
rustc --edition 2021 -D warnings -L "$work" examples/library/move.rs -o "$work/rust"

python=$(python3 examples/library/move.py)
cpp=$("$work/cpp")
rust=$("$work/rust")
python3 examples/library/check_output.py "$python" "$cpp" "$rust"
