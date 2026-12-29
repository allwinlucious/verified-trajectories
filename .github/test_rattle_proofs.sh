#!/usr/bin/env bash
# Shows that .github/rattle_proofs.sh and rattle.cquery refuse a crate that would not be proved, in each form a
# Bazel file can say so. Builds nothing. Run it from the repository, as rattle_proofs.sh.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
RATTLE_SOURCES=$(cd "${RATTLE_SOURCES:-build/rattle-src/rattle}" && pwd)
export RATTLE_SOURCES
repository=$PWD
work=$(mktemp -d)
bazel=(bazel --ignore_all_rc_files --host_jvm_args=-Xmx3g)
trap 'cd "$work/rattle" && "${bazel[@]}" clean --expunge > /dev/null 2>&1 || true; cd / && rm -rf "$work"' EXIT

# Copies rattle/ again and adds these lines to the rule NAME of CRATE.
edited() {
  mkdir -p "$work/rattle"
  (cd "$repository/rattle" && tar -c --exclude='./bazel-*' .) | tar -x -C "$work/rattle"
  python3 - "$work/rattle/$1/BUILD.bazel" "name = \"$2\"," "$3" <<'PYTHON'
import sys
path, name, lines = sys.argv[1:]
text = open(path).read()
if text.count(name) != 1:
    sys.exit(f"{path}: {name} is there {text.count(name)} times")
open(path, "w").write(text.replace(name, f"{name}\n    {lines}"))
PYTHON
}

# The command, which has to fail and say this.
refused() {
  local text=$1
  shift
  if (cd "$work" && "$@") < /dev/null > "$work/log" 2>&1; then
    echo "::error::accepted $what" >&2
    exit 1
  fi
  grep -qF -- "$text" "$work/log" || { cat "$work/log"; echo "::error::no '$text' for $what" >&2; exit 1; }
  echo "refused $what: $text"
}

# Whether rattle.cquery lists this target. If the file calls fail(), cquery still exits with 0, but leaves it out.
actions() {
  cd rattle && [ "$("${bazel[@]}" cquery --lockfile_mode=error --repository_cache="$HOME/.cache/rattle-downloads" \
    --override_module=rattle="$RATTLE_SOURCES" "$1" --output=starlark --starlark:file="$here/rattle.cquery")" = "$1" ]
}

off='select({"//conditions:default": False})'
while IFS='|' read -r crate name lines text; do
  what="$name with $lines"
  edited "$crate" "$name" "$lines"
  refused "proof-skipping targets in: //$crate:$name" "$here/rattle_proofs.sh" check
  # The second net, for a form that the attributes do not show.
  refused "$text" actions "//$crate:$name"
done <<TRIALS
ramps|ramps|proved = False,|//ramps:ramps needs one RattleTheorem action
ramps|ramps|proves_on_build = $off,|building @@//ramps:ramps does not check its proofs
motion|motion|unproved = select({"//conditions:default": ["plan"]}),|@@//motion:motion runs RattleTheorem with --unproved-module
recovery|recovery_cli|proved = $off,|//recovery:recovery_cli needs one RattleVerdict action
TRIALS

what="a second library in ramps"
edited ramps ramps ""
echo 'rattle_library(name = "more", deps = ["@rattle//library/std"])' >> "$work/rattle/ramps/BUILD.bazel"
refused "+//ramps:more " "$here/rattle_proofs.sh" check
