set -eu
runfiles=$(realpath /work/rattle/bazel-bin/brake/brake.dev.runfiles)
trial=$(mktemp -d)
ln -s "$runfiles/rattle+" "$trial/rattle+"
ln -s "$runfiles/rattle++call_table+call_table" "$trial/rattle++call_table+call_table"
mkdir "$trial/work"
ln -s /work/rattle/brake "$trial/work/brake"
cd "$trial/work"
RATTLE_DEV_STATE=/work/rattle/brake/.dev-state "$runfiles/_main/brake/brake.dev" --antt Arithmetic.antt=brake/proofs/Arithmetic.antt --antt Velocity.antt=brake/proofs/Velocity.antt --antt Tiny.antt=brake/proofs/Tiny.antt --antt Roundoff.antt=brake/proofs/Roundoff.antt --antt Normal.antt=brake/proofs/Normal.antt "$@"
