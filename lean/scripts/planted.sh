# Sourced by the tests of the gates, from lean/. Makes a scratch copy of the project whose only module is
# Trajectories/Planted.lean, so that a fault planted there takes seconds to build, and moves into it.
# The packages have to be built already.
lean_dir=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/Trajectories" "$work/.lake"
cp -R scripts lakefile.toml lake-manifest.json lean-toolchain "$work"
ln -s "$lean_dir/.lake/packages" "$work/.lake/packages"
echo "import Trajectories.Planted" > "$work/Trajectories.lean"
cd "$work"

build() {
  lake build > build.txt 2>&1 || { cat build.txt; exit 1; }
}

# `refuses COMMAND TEXT...`: the command has to fail and say each of these.
refuses() {
  local command=$1 text
  shift
  if $command > check.txt 2>&1; then
    cat check.txt
    echo "::error::$command accepted: $*" >&2
    exit 1
  fi
  for text in "$@"; do
    grep -qF -- "$text" check.txt || { cat check.txt; echo "::error::$command did not say: $text" >&2; exit 1; }
  done
  echo "refused: $*"
}
