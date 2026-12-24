#!/bin/bash
# Translates Lean theorems of this repository to AnTT on a Linux x86-64 host, with Rattle's own translator
# (tools/lean_to_antt/lean_to_antt.sh), and has both AnTT kernels check the result.
#
# Inputs in $IN: lean_to_antt.sh, theorems.txt, and the Lean project, either as lean.tar (the lean/ folder
# without .lake) or as flat files: lakefile.toml, lake-manifest.json, lean-toolchain, Trajectories.lean and
# each module that it imports (Model.lean for Trajectories.Model, and so on).
# Outputs in $OUT: translate.log, check.log, left-out.tsv, statements.tar.gz (the axioms and each theorem
# as the kernels read it), ml.tar.gz (the translated library, src/ only), sizes.txt, and the programs antt
# and antt-core, which check a bridge to the translation without Bazel.
# Installs nothing outside the job folder.
set -euo pipefail
RATTLE_SHA=3237c1496bb7566637d2bacf51c67d8c984d4e56
CORES=${CORES:-8}
: "${OUT:?}"
IN=$PWD W=$PWD/work; mkdir -p "$W/bin" "$W/home" "$OUT"
exec > >(tee -a "$OUT/translate.log") 2>&1

fetch() { if command -v curl >/dev/null; then curl -sSfL -o "$1" "$2"; else python3 -c 'import sys,urllib.request;urllib.request.urlretrieve(sys.argv[2],sys.argv[1])' "$1" "$2"; fi; }

echo "== preflight $(date -u)"
uname -m; nproc; grep -E 'MemTotal|MemAvailable' /proc/meminfo; df -h "$W" | tail -1
[ "$(uname -m)" = x86_64 ] || { echo "not x86_64"; exit 2; }

echo "== toolchain (local to the job folder)"
fetch "$W/bin/micromamba" https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-linux-64
chmod +x "$W/bin/micromamba"
MAMBA_ROOT_PREFIX=$W/mamba "$W/bin/micromamba" create -y -q -p "$W/env" -c conda-forge \
  gcc gxx binutils coreutils git make curl python util-linux time
ln -sf "$W/env/bin/gcc" "$W/bin/cc"
for t in "$W"/env/bin/x86_64-conda-linux-gnu-*; do
  n=${t##*/x86_64-conda-linux-gnu-}; [ -e "$W/env/bin/$n" ] || ln -sf "$t" "$W/bin/$n"
done
printf '#!/bin/sh\necho %s\n' "$CORES" > "$W/bin/nproc"; chmod +x "$W/bin/nproc"
export HOME=$W/home XDG_CACHE_HOME=$W/cache ELAN_HOME=$W/elan RUSTUP_HOME=$W/rustup CARGO_HOME=$W/cargo
export CARGO_BUILD_JOBS=$CORES
export PATH=$W/bin:$W/elan/bin:$W/cargo/bin:$W/env/bin:$PATH
fetch "$W/elan-init.sh" https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh
sh "$W/elan-init.sh" -y --no-modify-path --default-toolchain none
fetch "$W/rustup-init.sh" https://sh.rustup.rs
sh "$W/rustup-init.sh" -y --no-modify-path --profile minimal --default-toolchain none
command -v cc ar ld git python3 flock elan rustup

echo "== rattle (for antt and its translator)"
git clone -q https://github.com/anthropics/rattle "$W/rattle"
git -C "$W/rattle" checkout -q $RATTLE_SHA

echo "== lean project"
mkdir -p "$W/lean/Trajectories"
if [ -f "$IN/lean.tar" ]; then
  tar -xf "$IN/lean.tar" -C "$W/lean"
else
  cp "$IN/lakefile.toml" "$IN/lake-manifest.json" "$IN/lean-toolchain" "$IN/Trajectories.lean" "$W/lean/"
  for m in $(sed -n 's/^import[[:space:]]*Trajectories\.\([A-Za-z0-9_]*\).*/\1/p' "$IN/Trajectories.lean"); do
    cp "$IN/$m.lean" "$W/lean/Trajectories/"
  done
fi
(cd "$W/lean" && elan toolchain install "$(cat lean-toolchain)" >/dev/null && lean --version)
# Mathlib's compiled files come from its cache; only this repository's modules are compiled here.
(cd "$W/lean" && lake exe cache get)

echo "== translate and check $(date -u)"
set +e
ANTT_SRC=$W/rattle/antt LEAN_DIR=$W/lean JOBS=$CORES TASK_MEMORY=${TASK_MEMORY:-8GiB} \
  sh "$IN/lean_to_antt.sh" "$IN/theorems.txt" "$W/run"
status=$?
set -e
echo "== lean_to_antt exit $status $(date -u)"

R=$W/run
for f in check.log left-out.tsv; do [ -f "$R/$f" ] && cp "$R/$f" "$OUT/"; done
[ -d "$R/statements" ] && tar -czf "$OUT/statements.tar.gz" -C "$R" statements
[ -d "$R/tree/src" ] && tar -czf "$OUT/ml.tar.gz" -C "$R/tree" src
for b in antt antt-core; do [ -x "$R/antt-target/release/$b" ] && install -m 755 "$R/antt-target/release/$b" "$OUT/$b"; done
{
  echo "translated library:"; [ -d "$R/tree/src" ] && { find "$R/tree/src" -name '*.antt' | wc -l; du -sh "$R/tree/src"; }
  echo "drafts:"; du -sh "$R/out" 2>/dev/null || true
  echo "work folder:"; du -sh "$R" 2>/dev/null || true
} > "$OUT/sizes.txt"
cat "$OUT/sizes.txt"; ls -l "$OUT"
exit $status
