#!/usr/bin/env bash
# Puts Rattle's sources and compiler into build/rattle-src, at the versions and SHA-256 sums that the env of
# .github/workflows/rattle.yml names, which calls this too. About a minute; needs git and curl.
#     tools/fetch_rattle.sh
# Bootstrapping Rattle takes 3-6 hours and 32 GB, so this downloads the community's toolchain archive. Its compiler's
# SHA-256 equals the one from a from-source bootstrap (jobs/bootstrap_job.sh): compare them again on a version bump.
# A compiler that is there already is never replaced: with the pinned sum it stays, with another one this stops.
set -euo pipefail
cd "$(dirname "$0")/.."

pinned() {
  local value
  value=$(sed -n "s/^      $1: //p" .github/workflows/rattle.yml)
  [[ $value =~ ^[0-9a-f.]+$ ]] || { echo "no $1 in .github/workflows/rattle.yml" >&2; exit 1; }
  echo "$value"
}
commit=$(pinned RATTLE_COMMIT)
version=$(pinned RATTLE_TOOLCHAIN_VERSION)
archive_sum=$(pinned RATTLE_TOOLCHAIN_SHA256)
compiler_sum=$(pinned RATTLE_COMPILER_SHA256)

compiler=build/rattle-src/rattle/build/rattle
there=
if [[ -e $compiler || -L $compiler ]]; then
  there=$(sha256sum < "$compiler") || { echo "$compiler cannot be read" >&2; exit 1; }
  there=${there%% *}
  [[ $there == "$compiler_sum" ]] || {
    echo "$compiler is another compiler (SHA-256 $there) than the pinned one ($compiler_sum)." >&2
    echo "It is not replaced: move it away to get the pinned one." >&2
    exit 1
  }
fi

mkdir -p build/rattle-src
git -C build/rattle-src init -q
git -C build/rattle-src fetch -q --depth 1 https://github.com/anthropics/rattle "$commit"
git -C build/rattle-src checkout -q "$commit"

if [[ $there ]]; then
  echo "$compiler: there already, with the pinned sum"
  exit
fi

name=rattle-$version-linux-x86_64
archive=build/$name.tar.gz
trap 'rm -f "$archive"' EXIT
curl -fsSL --retry 3 -o "$archive" \
  "https://github.com/rattle-tools/rattle-toolchain/releases/download/v$version/$name.tar.gz"
echo "$archive_sum  $archive" | sha256sum -c -
mkdir -p "$(dirname "$compiler")"
fresh=$(mktemp -d "$(dirname "$compiler")/fresh.XXXXXX")
trap 'rm -rf "$archive" "$fresh"' EXIT
tar -xzf "$archive" -C "$fresh" --strip-components=3 "$name/rattle/build/rattle"
chmod 755 "$fresh/rattle"
echo "$compiler_sum  $fresh/rattle" | sha256sum -c -
# A compiler may have come there meanwhile. `ln` never replaces one, nor goes into a folder of that name.
ln -T "$fresh/rattle" "$compiler" || { echo "$compiler has come there meanwhile and is not replaced." >&2; exit 1; }
