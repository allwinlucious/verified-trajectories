#!/usr/bin/env bash
# Builds and runs the same move, and the same control loop, in Python, C++ and Rust, and checks that all
# three print the same numbers.
# On x86-64 Linux with python3, g++ and rustc; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export MOTION_LIBRARY="$work/libmotion.so" LD_LIBRARY_PATH="$work" PYTHONPATH=python PYTHONDONTWRITEBYTECODE=1

for name in move loop; do
  g++ -std=c++17 -Wall -Werror -Iinclude "examples/library/$name.cpp" -L"$work" -lmotion -o "$work/cpp"
  rustc --edition 2021 -D warnings -L "$work" "examples/library/$name.rs" -o "$work/rust"

  python=$(python3 "examples/library/$name.py")
  cpp=$("$work/cpp")
  rust=$("$work/rust")
  printf '%s\nPython: %s\nC++:    %s\nRust:   %s\n' "$name" "$python" "$cpp" "$rust"
  python3 - "$name" "$python" "$cpp" "$rust" <<'PY'
import sys
name, *lines = sys.argv[1:]
rows = [list(map(float, line.split())) for line in lines]
if rows[1:] != rows[:-1]:
    sys.exit(f"{name}: the three languages differ")
if name == "move" and rows[0] != [1.3833333333333333, 0.3083333333333333, 0.9999999999999999, 0.0]:   # as the README says
    sys.exit(f"move: got {rows[0]!r}")
if name == "loop" and rows[0][2:] != [0.0, 0.0]:
    sys.exit(f"loop: does not end at rest: {rows[0]!r}")
PY
done
