#!/bin/sh
# Downloads the Franka and Unitree G1 models from MuJoCo Menagerie at a pinned commit into build/menagerie/, which
# git ignores. Each folder keeps the licence file it comes with. run.sh calls this inside the demo image.
set -eu
COMMIT=a1fdbbd299fac0ac63c22b273f7eda270aed728b
DEST=/work/build/menagerie
[ "$(cat "$DEST/COMMIT" 2>/dev/null || true)" = "$COMMIT" ] && exit 0
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
git init -q "$TMP"
cd "$TMP"
git remote add origin https://github.com/google-deepmind/mujoco_menagerie
git config core.sparseCheckout true
printf '/franka_emika_panda/\n/unitree_g1/\n' > .git/info/sparse-checkout
git fetch -q --depth 1 --filter=blob:none origin "$COMMIT"
git checkout -q FETCH_HEAD
mkdir -p "$DEST"
cp -R franka_emika_panda unitree_g1 "$DEST/"
echo "$COMMIT" > "$DEST/COMMIT"
