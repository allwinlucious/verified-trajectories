#!/bin/sh
# Downloads the Franka, Unitree G1 and Shadow Hand models from MuJoCo Menagerie, and the delta robot's model, each at a
# pinned commit into build/menagerie/, which git ignores. Each folder keeps the licence file it comes with. run.sh calls
# this inside the demo image.
set -eu
DEST=/work/build/menagerie
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# fetch DIRECTORY REPOSITORY COMMIT PATH...: these paths of the repository at this commit.
fetch() {
  git init -q "$TMP/$1"
  cd "$TMP/$1"
  git remote add origin "https://github.com/$2"
  git config core.sparseCheckout true
  commit=$3
  shift 3
  printf '/%s\n' "$@" > .git/info/sparse-checkout
  git fetch -q --depth 1 --filter=blob:none origin "$commit"
  git checkout -q FETCH_HEAD
}

COMMIT=a1fdbbd299fac0ac63c22b273f7eda270aed728b
MODELS="franka_emika_panda unitree_g1 shadow_hand"
if [ "$(cat "$DEST/COMMIT" 2>/dev/null || true)" != "$COMMIT $MODELS" ]; then
  fetch menagerie google-deepmind/mujoco_menagerie "$COMMIT" $(printf '%s/ ' $MODELS)
  mkdir -p "$DEST"
  cp -R $MODELS "$DEST/"
  echo "$COMMIT $MODELS" > "$DEST/COMMIT"
fi

# The delta robot's model. Its meshes' origin is not stated there, so they are not stored here.
cat > "$TMP/irb360.sha256" <<'SUMS'
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  LICENSE
379a3701614a0e933fd20de79992da506945af224e045071df5ef53787de6bdb  urdf/irb360_mimic.urdf
103e5a6b95b6a691b8df9b1833c111d21f593f19d1da39dbde9b263266b94b29  meshes/visual/base_link.STL
5a4a1bfd81ee56a53182546ef38e5f6b33ec0933384c92bb93c0de28e9be9faa  meshes/visual/Link_Axis1.STL
4013a5a1a31cb96c2229c4ec693641772b9a3c2ffc69391894b4ce8e42adad99  meshes/visual/Link_Axis1_1.STL
828c9f867ddcf3508a60694badba3be9d3836d321be66ee27d9a1a038e646ada  meshes/visual/Link_Axis1_2.STL
935f4cc485ff951d4e4d60edace84e7992d8fe4a66b6927b7b52ef021b3efab5  meshes/visual/Link_Axis2.STL
52f66857541d3832430cf96679540fa692f022aa88f6725cc07d305fe764fad0  meshes/visual/Link_Axis2_1.STL
b230c68dad12143a2b163eaae4cb63685b2b35b6a227274363642f6a0ff6e058  meshes/visual/Link_Axis2_2.STL
08464b80f691530109d004b9e5402eab2f927b5d9dfc7d0f7752a444fca8bd61  meshes/visual/Link_Axis3.STL
294b7237c5c65c47153374236f215bfdc44e6b8fabb054a44cb965f9d65afa4d  meshes/visual/Link_Axis3_1.STL
8bf26ac532e3434bfe68223ceb874fb0e1fcfd6513667cb38bfbde166365bd44  meshes/visual/Link_Axis3_2.STL
c0a26c04ec9e45d73ae4d24804c446927481201d1c04b3c24a29a3c10264f0a8  meshes/visual/Link_Axis4_1.STL
270228f0eca44c5f3a9e2c877b9d32943c1d0e4a1687926bcae0ab0f8b734698  meshes/visual/Link_Axis4_2.STL
4ddeb4bf75f07db5abaf4e8e64d08d4628cbf971c51950f0afd44dcf93d4db50  meshes/visual/Link_Axis4_3.STL
ef88092ac58d76f4df9817e8ab9537cab38adbf3ce97e48eec2476cae978ba80  meshes/visual/Link_Axis4_4.STL
f468ad5d1655796bf80a0b6cdf79106df66c0793d9626c4484d7181152d7e28c  meshes/visual/Link_Axis4_5.STL
9f0f1ec09987fffa155b8e8c5bb930d96b15dd1150533820e556d8075c093641  meshes/visual/Link_Axis4_6.STL
9beb9c2a57f4c2a02e3a80e70d07318c100860c91bf345bd100356be345004bf  meshes/visual/Link_Axis4_7.STL
SUMS
if ! (cd "$DEST/irb360" 2>/dev/null && sha256sum --status -c "$TMP/irb360.sha256"); then
  SOURCE=ws_ros2_abb/src/irb360
  fetch delta micmzr/MecHaRo-Lab_IRB360 5a20636db4a68dccb87a88f84fbd52afabcbf276 LICENSE "$SOURCE/urdf/" "$SOURCE/meshes/visual/"
  mkdir -p "$DEST/irb360"
  cp -R "$TMP/delta/$SOURCE/urdf" "$TMP/delta/$SOURCE/meshes" "$TMP/delta/LICENSE" "$DEST/irb360/"
  (cd "$DEST/irb360" && sha256sum --quiet -c "$TMP/irb360.sha256")
fi
