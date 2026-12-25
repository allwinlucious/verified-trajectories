#!/usr/bin/env bash
# Builds and runs the same move, and the same control loops for one joint and for three, in Python, C++ and Rust, and checks that all
# three print the same numbers. Also checks the headers from C99, with tests/motion_header.c,
# tests/motion_controller_header.c and tests/motion_joints_controller_header.c.
# On x86-64 Linux with python3, gcc, g++ and rustc; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export MOTION_LIBRARY="$work/libmotion.so" LD_LIBRARY_PATH="$work" PYTHONPATH=python PYTHONDONTWRITEBYTECODE=1

for header in motion_header motion_controller_header motion_joints_controller_header; do
  gcc -std=c99 -Wall -Wextra -Wpedantic -Werror -Iinclude "tests/$header.c" -L"$work" -lmotion -o "$work/c"
  "$work/c"
done

# Prints the reason of a refusal, the jerk and the joints' own times.
python3 examples/library/reasons.py

for name in move loop joints; do
  g++ -std=c++17 -Wall -Werror -Iinclude "examples/library/$name.cpp" -L"$work" -lmotion -o "$work/cpp"
  rustc --edition 2021 -D warnings -L "$work" "examples/library/$name.rs" -o "$work/rust"
  python=$(python3 "examples/library/$name.py")
  cpp=$("$work/cpp")
  rust=$("$work/rust")
  python3 examples/library/check_output.py "$name" "$python" "$cpp" "$rust"
done

# The loop for three joints with motion.hpp: the same line as from C.
g++ -std=c++17 -Wall -Werror -Iinclude examples/library/joints_hpp.cpp -L"$work" -lmotion -o "$work/cpp"
hpp=$("$work/cpp")
[ "$hpp" = "$cpp" ] || { echo "joints_hpp.cpp differs from joints.cpp: $hpp" >&2; exit 1; }
echo "motion.hpp: the same"
