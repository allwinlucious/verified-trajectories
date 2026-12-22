#!/bin/sh
# Translates listed Lean theorems to AnTT and checks them with both kernels.
#
#   lean_to_antt.sh THEOREMS_FILE WORK_DIR
#
# THEOREMS_FILE: one fully qualified Lean name per line ('#' comments), of a
# theorem that LEAN_DIR/Trajectories.lean reaches through its imports.
# Environment:
#   ANTT_SRC     AnTT source tree (with lib/, Cargo.toml and mathlib/). No default
#                is guessed on a compute host; locally pass the rattle-src copy.
#   LEAN_DIR     Lean project (default: ../../lean relative to this script, else /src/lean)
#   JOBS         threads for dump/translate/check (default 1: one AnTT task can
#                take several GiB, so raise this only with the RAM to match)
#   TASK_MEMORY  per-task memory limit passed to AnTT (default 6GiB)
#   SKIP_LEAN_BUILD=1  use existing .lake oleans as-is, even if older than the sources
# Adapted from mathlib/tools/run.sh (target `grh`, minus its grh bridge):
# dump only the listed roots, translate them over translate/base, check with
# mathlib/tools/check.py, which ends in antt-core --kernel both.
set -eu

die() { echo "lean_to_antt: $*" >&2; exit 2; }

# --- parse the theorem list -------------------------------------------------
parse_list() {
  [ -f "$1" ] || die "theorems file not found: $1"
  _tmp=$(mktemp)
  # Strip comments and blank lines; reject anything not fully qualified.
  while IFS= read -r _line || [ -n "$_line" ]; do
    _line=$(printf '%s' "$_line" | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//')
    [ -n "$_line" ] || continue
    case $_line in
      *.*) ;;
      *) rm -f "$_tmp"; die "theorem name is not fully qualified (needs a namespace): $_line" ;;
    esac
    case $_line in
      *[!A-Za-z0-9_.\']*|.*|*.) rm -f "$_tmp"; die "bad theorem name: $_line" ;;
    esac
    printf '%s\n' "$_line" >> "$_tmp"
  done < "$1"
  [ -s "$_tmp" ] || { rm -f "$_tmp"; die "no theorems listed in $1"; }
  awk '!seen[$0]++' "$_tmp"; rm -f "$_tmp" # check.py refuses a repeated name
}

[ $# -eq 2 ] || die "usage: lean_to_antt.sh THEOREMS_FILE WORK_DIR"
THEOREMS_FILE=$1; WORK_IN=$2
# First, so that no verdict or statement of an earlier run outlives a failed one.
if [ -e "$WORK_IN/.mathlib-antt" ]; then
  rm -rf "$WORK_IN/statements" "$WORK_IN/out" "$WORK_IN/check.log" "$WORK_IN/check.time" \
    "$WORK_IN/lean.dump" "$WORK_IN/left-out.tsv"
fi
NAMES=$(parse_list "$THEOREMS_FILE")

# --- locate inputs ----------------------------------------------------------
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LEAN_DIR=${LEAN_DIR:-}
if [ -z "$LEAN_DIR" ]; then
  if [ -f "$SCRIPT_DIR/../../lean/lakefile.toml" ]; then LEAN_DIR=$SCRIPT_DIR/../../lean;
  elif [ -f /src/lean/lakefile.toml ]; then LEAN_DIR=/src/lean;
  else die "LEAN_DIR is not set and no Lean project was found"; fi
fi
[ -n "${ANTT_SRC:-}" ] || die "ANTT_SRC is not set (point it at the AnTT source tree)"
[ -d "$ANTT_SRC/lib" ] && [ -f "$ANTT_SRC/Cargo.toml" ] || die "ANTT_SRC has no lib/ or Cargo.toml: $ANTT_SRC"
MATHLIB_TOOLS=$ANTT_SRC/mathlib
[ -f "$MATHLIB_TOOLS/tools/check.py" ] && [ -d "$MATHLIB_TOOLS/tools/translate" ] \
  || die "ANTT_SRC has no mathlib/tools translator: $ANTT_SRC"
[ -f "$LEAN_DIR/lakefile.toml" ] || die "LEAN_DIR has no lakefile.toml: $LEAN_DIR"

JOBS=${JOBS:-1}; TASK_MEMORY=${TASK_MEMORY:-6GiB}
case $JOBS in *[!0-9]*|'') die "JOBS must be a positive integer" ;; esac
[ "$JOBS" -gt 0 ] || die "JOBS must be a positive integer"

mkdir -p "$WORK_IN"; WORK=$(CDPATH= cd -- "$WORK_IN" && pwd)
if [ -n "$(ls -A "$WORK")" ] && [ ! -e "$WORK/.mathlib-antt" ]; then
  die "WORK_DIR must be empty, or the folder of an earlier run: $WORK"
fi
touch "$WORK/.mathlib-antt"
START=$(date +%s)
echo "== lean_to_antt: $(printf '%s\n' "$NAMES" | wc -l) theorem(s), JOBS=$JOBS TASK_MEMORY=$TASK_MEMORY"
printf '%s\n' "$NAMES"
uname -m; free -m 2>/dev/null || true

# --- toolchain --------------------------------------------------------------
command -v lean >/dev/null || die "lean is not on PATH (use the Docker image)"
command -v cargo >/dev/null || die "cargo is not on PATH (use the Docker image)"
command -v python3 >/dev/null || die "python3 is not on PATH (use the Docker image)"
if [ -f "$ANTT_SRC/rust-toolchain.toml" ] && command -v rustup >/dev/null; then
  CHANNEL=$(sed -n 's/.*channel[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' "$ANTT_SRC/rust-toolchain.toml" | head -1)
  [ -z "$CHANNEL" ] || rustup toolchain install --profile minimal "$CHANNEL" >/dev/null
  [ -z "$CHANNEL" ] || rustup default "$CHANNEL" >/dev/null
fi
LEAN_SYSROOT=$(cd "$LEAN_DIR" && lean --print-prefix)
LEAN_BIN=$LEAN_SYSROOT/bin/lean
"$LEAN_BIN" --version
case $("$LEAN_BIN" --version) in *"version 4.35.0,"*) ;; *) die "this needs Lean 4.35.0" ;; esac

# --- build AnTT (binaries land in WORK, ANTT_SRC may be read-only) ----------
# Always: cargo decides what is stale, so old kernels never judge new sources.
echo "== build antt / antt-core"
cargo build --release --manifest-path "$ANTT_SRC/Cargo.toml" \
  -p antt -p antt-core --target-dir "$WORK/antt-target"
PATH=$WORK/antt-target/release:$PATH; export PATH
antt --version

# --- build the Lean project, one module at a time ---------------------------
if [ "${SKIP_LEAN_BUILD:-}" != "1" ]; then
  cd "$LEAN_DIR"
  [ -d .lake/packages/mathlib ] || lake exe cache get
  # Always: lake decides what is stale. The root comes last, after its imports.
  for m in $(sed -n 's/^import[[:space:]]*\(Trajectories\.[A-Za-z0-9_.]*\).*/\1/p' Trajectories.lean) \
      Trajectories; do
    echo "== lake build $m"
    lake build "$m"
  done
fi

# --- dump only the listed theorems and what they need (run.sh `grh` shape) --
echo "== dump"
mkdir -p "$WORK/lean"
TR=$MATHLIB_TOOLS/tools/translate
(cd "$TR/lean" && "$LEAN_BIN" -c "$WORK/lean/Dump.c" Dump.lean \
  && "$LEAN_SYSROOT/bin/leanc" -O2 -o "$WORK/lean/dump" "$WORK/lean/Dump.c" dump.c)
cargo build --release --offline --quiet --manifest-path "$TR/Cargo.toml" --target-dir "$WORK/target"
rm -rf "$WORK/base"; cp -rL "$TR/base" "$WORK/base"
(cd "$WORK/base" && "$LEAN_BIN" -o "$WORK/lean/TrOv.olean" TrOv.lean)

LEAN_PATH=$WORK/lean:$LEAN_DIR/.lake/build/lib/lean
for p in "$LEAN_DIR"/.lake/packages/*/; do
  [ -d "$p.lake/build/lib/lean" ] && LEAN_PATH=$LEAN_PATH:$p.lake/build/lib/lean
done
export LEAN_PATH LEAN_SYSROOT LEAN_STACK_SIZE_KB=2000000 TR_THREADS=$JOBS
DUMP=$WORK/lean/dump
"$DUMP" "$WORK/overrides.dump" -a TrOv
DUMP_ARGS="-i Mathlib -i Trajectories"
for n in $NAMES; do DUMP_ARGS="$DUMP_ARGS -r $n"; done
# Intentional word splitting: theorem names are validated above.
# shellcheck disable=SC2086
"$DUMP" "$WORK/lean.dump" $DUMP_ARGS

# --- translate --------------------------------------------------------------
echo "== translate"
mkdir -p "$WORK/out"
# shellcheck disable=SC2086
TR_OV=$WORK/overrides.dump "$WORK/target/release/tr" run \
  "$WORK/lean.dump" "$WORK/out" "$WORK/base" $NAMES

# --- check with both kernels (check.py ends in antt-core --kernel both) -----
echo "== check"
export JOBS TASK_MEMORY
set +e
if [ -x /usr/bin/time ]; then
  /usr/bin/time -v python3 "$MATHLIB_TOOLS/tools/check.py" "$WORK" "$ANTT_SRC" $NAMES \
    > "$WORK/check.log" 2> "$WORK/check.time"; STATUS=$?
  grep -E "Maximum resident|Elapsed" "$WORK/check.time" || true
else
  python3 "$MATHLIB_TOOLS/tools/check.py" "$WORK" "$ANTT_SRC" $NAMES \
    > "$WORK/check.log" 2>&1; STATUS=$?
fi
set -e
cat "$WORK/check.log"
[ "$STATUS" -eq 0 ] || { echo "FAILED: check.py exited $STATUS (see $WORK/check.log)" >&2; exit "$STATUS"; }

echo "== report"
echo "elapsed_seconds=$(( $(date +%s) - START ))"
du -sh "$WORK"; wc -c "$WORK"/statements/*.txt 2>/dev/null || true
for n in $NAMES; do
  echo "--- translated statement and axioms: $n ($WORK/statements/$n.txt)"
done
echo "axioms file: $WORK/statements/axioms.txt"
grep -E "^PASSED" "$WORK/check.log"
