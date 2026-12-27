#!/usr/bin/env bash
# Builds tests/interfaces/motion_hpp.cpp with GCC and Clang as C++17 and C++20, all warnings being errors, and runs it, and once
# more with the address and undefined-behaviour sanitizers. Also checks that
# include/motion.hpp calls every function of the C headers, that two files of one program can include it, and that the
# example of docs/library.md compiles and runs.
# On x86-64 Linux with g++, clang++ and Eigen; the library is MOTION_LIBRARY, or build/libmotion.so. In Docker:
#     docker compose -f examples/docker-compose.yml run --rm library tests/interfaces/motion_hpp.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "${MOTION_LIBRARY:-build/libmotion.so}" "$work/libmotion.so"
export LD_LIBRARY_PATH="$work"

for function in $(sed -n 's/^uint32_t \(motion_[a-z_]*\)(.*/\1/p' include/*.h); do
  grep -qw "$function" include/motion.hpp || { echo "include/motion.hpp does not call $function" >&2; exit 1; }
done

awk '/^## /{on = $0 == "## From C++"} /^```/{code = on && $0 == "```cpp"; next} code' docs/library.md > "$work/snippet"
[ -s "$work/snippet" ] || { echo "docs/library.md has no example under From C++" >&2; exit 1; }
{ printf '#include <cstdio>\n#include <motion.hpp>\n#include <vector>\nint main() {\n'; cat "$work/snippet"; echo '}'; } > "$work/doc.cpp"
echo '#include <motion.hpp>
motion::Result<motion::Trajectory> second(const motion::Input &input) { return motion::plan(input); }' > "$work/second.cpp"

check() {  # compiler, standard, more options
  local out="$work/$1-$2${3:+-sanitized}"
  local build=("$1" "-std=c++$2" -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror -O2 -Iinclude "${@:3}")
  "${build[@]}" -isystem /usr/include/eigen3 tests/interfaces/motion_hpp.cpp "$work/second.cpp" -L"$work" -lmotion -o "$out"
  "${build[@]}" "$work/doc.cpp" -L"$work" -lmotion -o "$out-doc"
  "$out"
  "$out-doc"
}

# All side by side, each with its own output.
sanitize=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all)
runs=("g++ 17" "g++ 20" "clang++ 17" "clang++ 20" "g++ 17 sanitized")
for run in "${runs[@]}"; do
  read -r compiler standard sanitized <<< "$run"
  (check "$compiler" "$standard" ${sanitized:+"${sanitize[@]}"}; touch "$work/$run.ok") > "$work/$run.log" 2>&1 &
done
wait
failed=0
for run in "${runs[@]}"; do
  echo "== $run"
  cat "$work/$run.log"
  [ -e "$work/$run.ok" ] || { echo "failed" >&2; failed=1; }
done
exit $failed
