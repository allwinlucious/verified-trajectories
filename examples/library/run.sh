#!/usr/bin/env bash
# Builds and runs the same move in Python, C++ and Rust, and checks that all three print the same numbers.
# Also checks the header from C99, with tests/motion_header.c.
# On x86-64 Linux with python3, gcc, g++ and rustc; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export MOTION_LIBRARY="$work/libmotion.so" LD_LIBRARY_PATH="$work" PYTHONPATH=python PYTHONDONTWRITEBYTECODE=1

g++ -std=c++17 -Wall -Werror -Iinclude examples/library/move.cpp -L"$work" -lmotion -o "$work/cpp"
gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -Iinclude tests/motion_header.c -L"$work" -lmotion -o "$work/c"
rustc --edition 2021 -D warnings -L "$work" examples/library/move.rs -o "$work/rust"

"$work/c"
python=$(python3 examples/library/move.py)
cpp=$("$work/cpp")
rust=$("$work/rust")
printf 'Python: %s\nC++:    %s\nRust:   %s\n' "$python" "$cpp" "$rust"
python3 - "$python" "$cpp" "$rust" <<'PY'
import sys
expected = [1.3833333333333333, 0.3083333333333333, 0.9999999999999999, 0.0]   # as the README says
for line in sys.argv[1:]:
    if list(map(float, line.split())) != expected:
        sys.exit(f"expected {expected}, got {line!r}")
PY
