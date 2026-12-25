# For tests/cycle_refused.sh and tests/pattern_refused.sh, which source it: work_on_a_copy NAME PACKAGE
#
# Copies rattle/ to build/refused/NAME/rattle and goes there, so that a wrong program is never in the sources that are checked out,
# not even while a trial runs or after one was stopped half way. A copy that was left behind is replaced at the next start.
# It sets `root`, the checkout, `package`, `keep`, a folder for the log and the sources of the package as they were, and
# `bazel`, the command to use. `restore` puts these sources back into the copy.
#
# The copy is another Bazel workspace. It uses the output base of the checkout, or Rattle's library would be built once more for it.
# So a build of the checkout and a trial wait for each other.
work_on_a_copy() {
  root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
  package=$2
  local folder="$root/build/refused/$1" base
  mkdir -p "$root/build/refused" || exit 2
  # The lock ends with this process, however it ends. Bazel is started without it (9>&-), since its server lives on.
  exec 9> "$folder.lock"
  flock -n 9 || { echo "$1 runs already, in $folder" >&2; exit 2; }
  base=$(cd "$root/rattle" && ${BAZEL:-bazel} info ${OPTIONS:-} output_base 2> /dev/null 9>&-) && [ -n "$base" ] \
    || { echo "bazel names no output base" >&2; exit 2; }
  bazel="${BAZEL:-bazel} --output_base=$base"
  rm -rf "$folder"
  trap 'cd "$root"; rm -rf "$root/build/refused/'"$1"'"' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM HUP
  keep="$folder/keep"
  # MODULE.bazel looks for Rattle in ../build/rattle-src.
  mkdir -p "$folder/rattle" "$folder/build" "$keep" && ln -s "$root/build/rattle-src" "$folder/build/rattle-src" \
    && tar -C "$root/rattle" --exclude='./bazel-*' -cf - . | tar -C "$folder/rattle" -xf - \
    && cp -R "$folder/rattle/$package/src" "$folder/rattle/$package/proofs" "$keep" \
    && cd "$folder/rattle" || exit 2
}

restore() {
  rm -rf "$package/src" "$package/proofs"
  cp -R "$keep/src" "$keep/proofs" "$package"
}
