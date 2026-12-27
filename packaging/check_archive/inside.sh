#!/usr/bin/env bash
# One step of packaging/check_archive.sh, inside its systems and in the unpacked archive. The commands come out of the
# `sh` blocks of the docs, so that a step fails when a command there does.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ ! -e .git ] || { echo "this is a checkout, not an unpacked archive" >&2; exit 1; }

# Runs block number $3 under heading $2 of page $1, which must have the command $4, through the filter $5.
documented() {
  local lines
  lines=$(awk -v heading="$2" -v n="$3" '
    /^```/ { if (code) code = printing = 0; else { code = 1; if (here && /^```sh/ && ++k == n) printing = 1 }; next }
    !code && /^#/ { here = $0 == heading }
    printing' "$1" | sed "${5-}")
  grep -v '^ *#' <<< "$lines" | grep -qF -- "$4" || { echo "$1: block $3 under $2 does not run $4" >&2; exit 1; }
  bash -euxo pipefail -c "$lines" < /dev/null
}

case $1 in
  demo) documented README.md "## Building" 1 "examples/run.sh rail" ;;
  tests) documented docs/reproduce.md "## The tests" 1 "unittest discover" ;;
  built-tests)
    documented docs/reproduce.md "## The tests" 3 "python -m unittest" 2>&1 | tee build/built-tests.txt
    ! grep "skipped" build/built-tests.txt ;;
  limits) documented docs/reproduce.md "## The Rattle binaries" 7 "check_library_limits.py" ;;
  library) documented docs/library.md "## Build it" 1 "//ffi:motion_shared" ;;
  usage)  # the program in the README prints what it says
    awk '/^```python/ { code = 1; next } /^```/ { code = 0 } code' README.md > build/usage.py
    awk '/^## Usage/ { section = 1 } section && /^```python/ { here = 1 } here && /^```$/ && ++k == 2 { code = 1; next } /^```/ { code = 0 } code' README.md > build/usage.txt
    docker compose run --rm -T -e PYTHONPATH=python rattle python3 build/usage.py | tee build/usage.out
    [ -s build/usage.txt ] && diff build/usage.txt build/usage.out ;;
  call) documented docs/library.md "## Call it" 1 "examples/library/run.sh" ;;
  check-demos) examples/run.sh all --check ;;
  crates) documented docs/reproduce.md "## The Rattle binaries" 1 "//..." ;;
  proofs) documented docs/reproduce.md "## The Rattle binaries" 2 "tests/attacks/run.sh" ;;
  stress) documented docs/reproduce.md "## The tests" 2 "tests/random/stress.py" ;;
  package) documented docs/install.md "## Make the files" 1 "packaging/release.py" ;;
  lean-download)  # it can stand still: docs/reproduce.md says to run it again then
    for _ in 1 2 3 4 5 6; do
      ! timeout 600 bash packaging/check_archive/inside.sh lean-download-once || exit 0
    done
    exit 1 ;;
  lean-download-once) documented docs/reproduce.md "## The Lean proofs" 1 "cache get" '/cache get/q' ;;
  lean) documented docs/reproduce.md "## The Lean proofs" 1 "lake build" '/cache get/d' ;;
  *) echo "no step $1" >&2; exit 2 ;;
esac
