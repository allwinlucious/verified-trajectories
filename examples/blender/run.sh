#!/usr/bin/env bash
# From the recorded answers to a loop. Blender runs on the host, everything else in Docker.
#     examples/blender/run.sh LOOP NAME WIDTH SAMPLES            every frame, then the loops NAME-{light,dark}.*
#     examples/blender/run.sh LOOP NAME WIDTH SAMPLES --still 95 one frame of each theme, as NAME-{light,dark}.png
#     examples/blender/run.sh LOOP NAME WIDTH SAMPLES --step 2   every second frame, for a quick look
# LOOP is arm (results in build/blender/), humanoid, hand or delta (in build/blender-LOOP/).
# It can be stopped and started again: frames that exist are kept. Use a new NAME after a change to the scene.
# BLENDER: the program. CYCLES_DEVICE=CUDA for an NVIDIA card (METAL if not set). CYCLES_CONCURRENT_STATES_MAX: fewer paths at once, 2 GB of memory instead of 7.
set -euo pipefail
cd "$(dirname "$0")/../.."
case "${1:-}" in
  arm) here=examples/blender folder=build/blender ;;
  humanoid) here=examples/blender/humanoid folder=build/blender-humanoid ;;
  hand) here=examples/blender/hand folder=build/blender-hand ;;
  delta) here=examples/blender/delta folder=build/blender-delta ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
shift
[ $# -ge 3 ] || { sed -n '2,8p' "$0"; exit 1; }
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
export CYCLES_CONCURRENT_STATES_MAX=${CYCLES_CONCURRENT_STATES_MAX:-1048576}
name=$1 width=$2 samples=$3 frames=: still=()
case "${4:-}" in
  --still) frames="$5:$(($5 + 1))" still=(--still "$5") ;;
  --step) frames="::$5" ;;
esac
in_docker() { docker compose -f examples/docker-compose.yml run --rm -T "$@"; }

in_docker fetch examples/fetch_models.sh
in_docker demo python "$here/export.py" | tail -1
for theme in light dark; do
  "$BLENDER" -b --factory-startup --python-exit-code 1 -P "$here/scene.py" -- "$folder" "$theme" 2>&1 |
    grep -E "robot:|Error:|not where"
  "$BLENDER" -b --factory-startup --python-exit-code 1 "$folder/$theme.blend" -P examples/blender/render.py -- \
    --name "$name" --frames "$frames" --width "$width" --samples "$samples" 2>&1 | grep -E "^frame|Error:" || true
done
in_docker demo python examples/blender/compose.py "$folder" --name "$name" ${still[@]+"${still[@]}"}
