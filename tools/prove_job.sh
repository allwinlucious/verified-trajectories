#!/bin/bash
# Builds and proves this repository's Rattle crate (rattle/) on a Linux x86-64 host.
#
# Inputs in $IN: `rattle` (the compiler from bootstrap_job.sh) and `crate.tar` (this repo's rattle/ folder).
# Optional: `cases.txt` (from tests/checks/cases.py); `velocity_cli` is then run on it, into $OUT/results.txt.
# Outputs in $OUT: prove.log, every built program (NAME_cli), and results.txt when cases were given.
set -euo pipefail
RATTLE_SHA=3237c1496bb7566637d2bacf51c67d8c984d4e56
BAZELISK=v1.25.0
CORES=${CORES:-12}
: "${OUT:?}"
IN=$PWD W=$PWD/work; mkdir -p "$W/bin" "$OUT"
exec > >(tee -a "$OUT/prove.log") 2>&1

fetch() { if command -v curl >/dev/null; then curl -sSfL -o "$1" "$2"; else python3 -c 'import sys,urllib.request;urllib.request.urlretrieve(sys.argv[2],sys.argv[1])' "$1" "$2"; fi; }

echo "== toolchain"
fetch "$W/bin/micromamba" https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-linux-64
chmod +x "$W/bin/micromamba"
MAMBA_ROOT_PREFIX=$W/mamba "$W/bin/micromamba" create -y -q -p "$W/env" -c conda-forge gcc gxx binutils coreutils git make curl
ln -sf "$W/env/bin/gcc" "$W/bin/cc"
# conda-forge names its binutils x86_64-conda-linux-gnu-ar and so on; Bazel's C toolchain looks for `ar`, `ld`, ...
for t in "$W"/env/bin/x86_64-conda-linux-gnu-*; do
  n=${t##*/x86_64-conda-linux-gnu-}; [ -e "$W/env/bin/$n" ] || ln -sf "$t" "$W/bin/$n"
done
printf '#!/bin/sh\necho %s\n' "$CORES" > "$W/bin/nproc"; chmod +x "$W/bin/nproc"
export PATH=$W/bin:$W/env/bin:$PATH
command -v cc ar ld
fetch "$W/bin/bazel" "https://github.com/bazelbuild/bazelisk/releases/download/$BAZELISK/bazelisk-linux-amd64"
chmod +x "$W/bin/bazel"

echo "== rattle"
git clone -q https://github.com/anthropics/rattle "$W/rattle"
git -C "$W/rattle" checkout -q $RATTLE_SHA
install -D -m 755 "$IN/rattle" "$W/rattle/rattle/build/rattle"
sha256sum "$W/rattle/rattle/build/rattle"

echo "== crate"
mkdir -p "$W/crate" && tar -xf "$IN/crate.tar" -C "$W/crate"
cd "$W/crate"
# The crate's MODULE.bazel points at Rattle with local_path_override; aim it at this checkout.
sed -i "s|path = \"[^\"]*\",  # rattle|path = \"$W/rattle/rattle\",  # rattle|" MODULE.bazel
grep -n 'path =' MODULE.bazel

echo "== build and prove $(date -u)"
set +e
export BAZELISK_HOME=$W/bazelisk
bazel=(bazel --output_user_root="$W/bazel" --host_jvm_args=-Xmx${BAZEL_HEAP:-6g})
trap '"${bazel[@]}" shutdown || true' EXIT
# Fixed heap and resources: in some containers (RWTH) the JVM and Bazel see the host's 64 cores and ~750 GB and
# size themselves to it, and the container's memory limit then kills the build (exit 137).
"${bazel[@]}" build --jobs="$CORES" --local_resources=cpu="$CORES" \
  --local_resources=memory="${BAZEL_MEM_MB:-12000}" //...
status=$?
set -e
echo "== bazel exit $status $(date -u)"
[ $status -eq 0 ] || exit $status

# Every program NAME/NAME_cli that was built, each with its proof verdict beside it.
for bin in bazel-bin/*/*_cli; do
  [ -f "$bin" ] && [ -x "$bin" ] && [ -s "$bin.verdict" ] || { echo "no built program with a proof verdict: $bin" >&2; exit 1; }
  install -m 755 "$bin" "$OUT/$(basename "$bin")"
done
ls -l "$OUT"
if [ -f "$IN/cases.txt" ]; then
  "$OUT/velocity_cli" < "$IN/cases.txt" > "$OUT/results.txt"
  wc -l "$OUT/results.txt"
fi
