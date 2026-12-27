#!/bin/bash
# Builds the Rattle compiler (rattle/bootstrap.sh) on a Linux x86-64 host.
# Runs in $IN, writes build/rattle and logs to $OUT. Installs nothing outside the job folder.
set -euo pipefail
RATTLE_SHA=3237c1496bb7566637d2bacf51c67d8c984d4e56
BAZELISK=v1.25.0
: "${OUT:?}"
W=$PWD/work; mkdir -p "$W" "$OUT"
exec > >(tee -a "$OUT/bootstrap.log") 2>&1

echo "== preflight"
uname -m; nproc; grep -E 'MemTotal|MemAvailable' /proc/meminfo; df -h "$W" || true
bash --version | head -1; ls --version | head -1 || true
cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max 2>/dev/null || true
# Downloads: curl if the host has it, else Python.
fetch() { if command -v curl >/dev/null; then curl -sSfL -o "$1" "$2"; else python3 -c 'import sys,urllib.request;urllib.request.urlretrieve(sys.argv[2],sys.argv[1])' "$1" "$2"; fi; }
[ "$(uname -m)" = x86_64 ] || { echo "not x86_64"; exit 2; }
grep -qw avx2 /proc/cpuinfo || { echo "no AVX2"; exit 2; }

echo "== toolchain (local to the job folder)"
# gcc, GNU coreutils >= 8.31, git and make from conda-forge, via a static micromamba.
mkdir -p "$W/bin"
fetch "$W/bin/micromamba" https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-linux-64
chmod +x "$W/bin/micromamba"
export MAMBA_ROOT_PREFIX=$W/mamba
"$W/bin/micromamba" create -y -q -p "$W/env" -c conda-forge gcc gxx coreutils git make curl
ln -sf "$W/env/bin/gcc" "$W/bin/cc"
export RUSTUP_HOME=$W/rustup CARGO_HOME=$W/cargo PATH=$W/cargo/bin:$W/bin:$W/env/bin:$PATH
cc --version | head -1; ls --version | head -1; git --version
printf '8.31\n%s\n' "$(ls --version | sed -n '1s/.* //p')" | sort -CV || { echo "coreutils too old"; exit 2; }
fetch "$W/rustup-init.sh" https://sh.rustup.rs
sh "$W/rustup-init.sh" -y --no-modify-path --default-toolchain none
fetch "$W/bin/bazel" "https://github.com/bazelbuild/bazelisk/releases/download/$BAZELISK/bazelisk-linux-amd64"
chmod +x "$W/bin/bazel"

echo "== source"
git clone -q https://github.com/anthropics/rattle "$W/rattle"
git -C "$W/rattle" checkout -q $RATTLE_SHA
cd "$W/rattle/rattle"
(cd ../antt && rustup toolchain install && rustup show && rustup target add x86_64-unknown-linux-musl)

echo "== bootstrap $(date -u)"
# A container sees the host's cores and memory, and bootstrap.sh sizes its parallelism from them
# (up to nproc jobs of ~4.3 GB). Pin it to the cores we were given, so nproc and cargo see only those.
CORES=${CORES:-12} JOBS=${JOBS:-${CORES:-12}}
printf '#!/bin/sh\necho %s\n' "$CORES" > "$W/bin/nproc"; chmod +x "$W/bin/nproc"   # first on PATH
export CARGO_BUILD_JOBS=$CORES JOBS
PIN=(); taskset -c 0-$((CORES - 1)) true 2>/dev/null && PIN=(taskset -c 0-$((CORES - 1)))
echo "nproc=$(nproc) JOBS=$JOBS pin=${PIN[*]:-none}"
time "${PIN[@]}" ./bootstrap.sh
echo "== done $(date -u)"
cp build/rattle "$OUT/rattle"
sha256sum build/rattle | tee "$OUT/rattle.sha256"
echo $RATTLE_SHA > "$OUT/RATTLE_SHA"
