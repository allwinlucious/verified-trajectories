#!/usr/bin/env bash
# Shows that scripts/check_packages.sh fails on a compiled file with other bytes, on a compiled file that is
# new and on a changed source of a package. The packages have to be fetched.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh
cp "$lean_dir/packages.sha256" .

# Qq is small: it is copied, so that the faults are planted in the copy and the shared packages stay as they are.
rm .lake/packages
mkdir .lake/packages
for p in "$lean_dir"/.lake/packages/*; do ln -s "$p" ".lake/packages/$(basename "$p")"; done
rm .lake/packages/Qq
cp -a "$lean_dir/.lake/packages/Qq" .lake/packages/Qq
scripts/check_packages.sh > check.txt 2>&1 || { cat check.txt; echo "::error::refused unchanged packages" >&2; exit 1; }
echo "accepted: the same bytes in another place"

lib=.lake/packages/Qq/.lake/build/lib/lean/Qq
cp "$lib/Macro.olean" saved
printf '\0' >> "$lib/Macro.olean"
refuses scripts/check_packages.sh "compiled files differ"
cp saved "$lib/Macro.olean"

cp saved "$lib/Planted.olean"
refuses scripts/check_packages.sh "compiled files differ"
rm "$lib/Planted.olean"

echo "-- planted" >> .lake/packages/Qq/Qq/Macro.lean
refuses scripts/check_packages.sh "package Qq has changed or added files"
