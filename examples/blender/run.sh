#!/usr/bin/env bash
# From the recorded answers to the loop. Blender runs on the host, everything else in Docker.
#     examples/blender/run.sh NAME WIDTH SAMPLES            every frame, then the loops build/blender/NAME-{light,dark}.*
#     examples/blender/run.sh NAME WIDTH SAMPLES --still 95 one frame of each theme, as build/blender/NAME-*.png
#     examples/blender/run.sh NAME WIDTH SAMPLES --step 2   every second frame, for a quick look
# It can be stopped and started again: frames that exist are kept. Use a new NAME after a change to the scene.
# BLENDER: the program. CYCLES_CONCURRENT_STATES_MAX: fewer paths at once, 2 GB of memory instead of 7.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ $# -ge 3 ] || { sed -n '2,7p' "$0"; exit 1; }
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
export CYCLES_CONCURRENT_STATES_MAX=${CYCLES_CONCURRENT_STATES_MAX:-1048576}
name=$1 width=$2 samples=$3 frames=: still=()
case "${4:-}" in
  --still) frames="$5:$(($5 + 1))" still=(--still "$5") ;;
  --step) frames="::$5" ;;
esac
in_docker() { docker compose -f examples/docker-compose.yml run --rm -T "$@"; }

in_docker fetch examples/fetch_models.sh
in_docker demo python examples/blender/export.py | tail -1
for theme in light dark; do
  "$BLENDER" -b --factory-startup --python-exit-code 1 -P examples/blender/scene.py -- "$theme" 2>&1 |
    grep -E "fingertips:|Error:|not where"
  "$BLENDER" -b --factory-startup --python-exit-code 1 "build/blender/$theme.blend" -P examples/blender/render.py -- \
    --name "$name" --frames "$frames" --width "$width" --samples "$samples" 2>&1 | grep -E "^frame|Error:" || true
done
in_docker demo python examples/blender/compose.py --name "$name" ${still[@]+"${still[@]}"}
