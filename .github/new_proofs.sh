#!/usr/bin/env bash
# The job proofs hands the proofs that it made to the jobs that need them, without those that they restore themselves:
#
#     .github/new_proofs.sh before    # before the build: notes what RATTLE_DISK_CACHE has
#     .github/new_proofs.sh pack      # after it: new-proofs.tar has the files that came since
#
# A proof that this leaves out is made again by the job that needs it.
set -euo pipefail
list() { (cd "$RATTLE_DISK_CACHE" && find . -type f ! -path './tmp/*' -printf '%P\n') | LC_ALL=C sort; }
case "${1:-}" in
  before) list > proofs-before.txt; echo "$(wc -l < proofs-before.txt) files, $(du -sh "$RATTLE_DISK_CACHE" | cut -f1)" ;;
  pack)
    list | LC_ALL=C comm -13 proofs-before.txt - > proofs-new.txt
    tar -C "$RATTLE_DISK_CACHE" -cf new-proofs.tar -T proofs-new.txt
    echo "$(wc -l < proofs-new.txt) new files, $(du -h new-proofs.tar | cut -f1)" ;;
  *) echo "usage: $0 before | pack" >&2; exit 2 ;;
esac
