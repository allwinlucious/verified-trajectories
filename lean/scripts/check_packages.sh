#!/usr/bin/env bash
# Checks what is under .lake/packages against the commits in lake-manifest.json and against packages.sha256,
# without loading any of it. Run it after `lake exe cache get` and before `lake build`, which runs code from
# these files. What this does and does not guarantee is in docs/lean-gates.md. scripts/test_packages.sh tests it.
#
#   scripts/check_packages.sh           fails if the packages differ
#   scripts/check_packages.sh update    rewrites packages.sha256
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."
record=$PWD/packages.sha256

case "${1-}" in
  "" | update) ;;
  *) echo "usage: scripts/check_packages.sh [update]" >&2; exit 2 ;;
esac

# The sources: each package at its commit, with no file changed or added.
# In the manifest each package has a "type" line, and a git package has a "rev" line and then a "name" line.
listed=$(awk -F'"' '$2 == "rev" { rev = $4 } $2 == "name" && rev { print $4, rev; rev = "" }' lake-manifest.json)
if [[ -z $listed || $(wc -l <<< "$listed") != $(grep -c '"type":' lake-manifest.json) ]]; then
  echo "::error::cannot read a name and a commit for each package of lake-manifest.json" >&2
  exit 1
fi
while read -r name rev; do
  at=$(git -c safe.directory='*' -C ".lake/packages/$name" rev-parse HEAD)
  if [[ $at != "$rev" ]]; then
    echo "::error::package $name is at $at, lake-manifest.json says $rev" >&2
    exit 1
  fi
  changed=$(git -c safe.directory='*' -C ".lake/packages/$name" status --porcelain)
  if [[ -n $changed ]]; then
    echo "::error::package $name has changed or added files:" >&2
    echo "$changed" >&2
    exit 1
  fi
done <<< "$listed"

# The compiled files: everything that a build could load. Lake's own notes (.trace, .hash) and the editor's
# .ilean files are not code, and Cache/ is built here from the checked sources.
list=$(mktemp)
trap 'rm -f "$list"' EXIT
(cd .lake/packages && find ./*/.lake/build/lib ! -type d ! -name '*.trace' ! -name '*.hash' ! -name '*.ilean' \
  ! -path './mathlib/.lake/build/lib/lean/Cache/*' -print0 | sort -z | xargs -0 sha256sum) > "$list"
now="$(wc -l < "$list" | tr -d ' ') files, sha256 $(sha256sum < "$list" | cut -c1-64)"

if [[ ${1-} == update ]]; then
  echo "$now" > "$record"
  echo "wrote packages.sha256: $now"
  exit
fi
was=$(cat "$record" 2> /dev/null || echo "not recorded")
if [[ $was != "$now" ]]; then
  echo "::error::the packages' compiled files differ from packages.sha256" >&2
  echo "recorded: $was" >&2
  echo "now:      $now" >&2
  echo "If the packages or the toolchain were meant to change, run in lean/, after a fresh \`lake exe cache get\`:" >&2
  echo "  docker compose run --rm lean scripts/check_packages.sh update" >&2
  exit 1
fi
echo "PACKAGES_OK $now"
