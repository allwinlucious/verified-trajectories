#!/usr/bin/env bash
# Makes ml/src: the Lean theorems of theorems.txt, with all of Lean's core and Mathlib that they use, as
# Rattle's translator writes them in AnTT. Both AnTT kernels check the result (tools/lean_to_antt), and the
# statements they read are copied to statements/.
#
#     translated/generate.sh
#
# Runs in Docker and installs nothing. It needs the Rattle sources (build/rattle-src, or ANTT_SRC for their
# antt/ folder) and Mathlib in lean/.lake/packages. Work files and caches go to build/translated; the first
# run builds AnTT there and takes about 15 minutes on a laptop, later runs about 4.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/.." && pwd)
antt=${ANTT_SRC:-$root/build/rattle-src/antt}
work=${WORK:-$root/build/translated}
image=lean-to-antt:4.35.0
[ -d "$antt/mathlib/tools" ] || { echo "no Rattle sources at $antt (set ANTT_SRC)" >&2; exit 2; }

# The modules of lean/Trajectories that the theorems are in, each after the modules it imports. Only these
# are compiled: the translator's image is x86-64, and all of lean/ takes long under emulation.
modules=()
add() {
  local module=$1 file="$root/lean/Trajectories/$1.lean" import
  case " ${modules[*]-} " in *" $module "*) return ;; esac
  [ -f "$file" ] || { echo "no Lean module $file" >&2; exit 2; }
  for import in $(sed -n 's/^import[[:space:]]*Trajectories\.\([A-Za-z0-9_]*\)[[:space:]]*$/\1/p' "$file"); do
    add "$import"
  done
  modules+=("$module")
}
names=()
while IFS= read -r name || [ -n "$name" ]; do
  case $name in '' | '#'*) continue ;; esac
  names+=("$name")
  module=${name#Trajectories.}
  add "${module%%.*}"
done < "$here/theorems.txt"

rm -rf "$work/lean/Trajectories"
mkdir -p "$work/lean/Trajectories" "$work/lean/.lake" "$work/run" "$root/lean/.lake/packages"
cp "$root/lean/lakefile.toml" "$root/lean/lake-manifest.json" "$root/lean/lean-toolchain" "$work/lean/"
for module in "${modules[@]}"; do cp "$root/lean/Trajectories/$module.lean" "$work/lean/Trajectories/"; done
printf 'import Trajectories.%s\n' "${modules[@]}" > "$work/lean/Trajectories.lean"

docker image inspect "$image" > /dev/null 2>&1 ||
  docker build --platform linux/amd64 -t "$image" "$root/tools/lean_to_antt"
docker run --rm --platform linux/amd64 --name "${NAME:-translated-lean-run}" \
  -v "$antt":/src/antt:ro \
  -v "$work/lean":/src/lean \
  -v "$root/lean/.lake/packages":/src/lean/.lake/packages \
  -v "$here/theorems.txt":/theorems.txt:ro \
  -v "$work/run":/work \
  -e JOBS="${JOBS:-1}" -e TASK_MEMORY="${TASK_MEMORY:-6GiB}" \
  "$image" /theorems.txt /work

grep -q '^PASSED: ' "$work/run/check.log" || { echo "the kernels did not pass: $work/run/check.log" >&2; exit 1; }
rm -rf "$here/ml/src" "$here/statements"
mkdir -p "$here/ml/src" "$here/statements"
cp -R "$work/run/tree/src/." "$here/ml/src/"
for name in "${names[@]}"; do cp "$work/run/statements/$name.txt" "$here/statements/"; done
tail -1 "$work/run/check.log"
