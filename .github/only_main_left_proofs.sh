#!/usr/bin/env bash
# Whether a pull request may read the cache of proofs: prints yes only if every cache of that name was left by main.
# GitHub looks for a cache in the pull request's own scope first, and an earlier commit of it could have left one there
# with a step that its last commit no longer shows. The key does not tell: only GitHub's list names the branch.
# Without an answer from GitHub it prints no, and everything is proved. Needs GH_TOKEN and GITHUB_REPOSITORY.
set -euo pipefail
refs=$(gh api --paginate "repos/$GITHUB_REPOSITORY/actions/caches?key=rattle-proofs-&per_page=100" --jq '.actions_caches[].ref') || {
  echo "::warning::GitHub did not list the caches: every crate is proved here" >&2
  echo no
  exit
}
others=$(grep -vxF refs/heads/main <<< "$refs" | sort -u | tr '\n' ' ' || true)
if [ -z "${others// /}" ]; then
  echo yes
else
  echo "::warning::proofs left by $others: delete these caches. Until then every crate is proved here" >&2
  echo no
fi
