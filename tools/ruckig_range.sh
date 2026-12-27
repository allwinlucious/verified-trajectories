#!/usr/bin/env bash
# Compares the verified binaries with Ruckig on every case they solve: the cases CI gives Ruckig,
# random cases over the whole accepted range, and boundary cases. Every binary answer is strict-checked first.
#     tools/ruckig_range.sh            (needs the crates built, see docs/reproduce.md)
# BIN: where the rattle service finds the binaries. PROJECT: the Docker project that holds Rattle's build cache.
# PROGRAMS: only these, for example PROGRAMS=brake; the other records are kept.
# Writes docs/data/ruckig-range.json.
set -euo pipefail
cd "$(dirname "$0")/.."
BIN=${BIN:-/work/rattle/bazel-bin}
PROGRAMS=${PROGRAMS:-velocity position scurve position_jerk brake velocity_state position_state position_jerk_state}
CORPORA="ci wide edges"
IMAGE=verified-trajectories-ruckig-x86
W=build/ruckig-range
dc() { docker compose ${PROJECT:+-p "$PROJECT"} run --rm -T "$@"; }

# Ruckig for x86-64, like the binaries and like CI, whatever the host is.
docker build -q --platform linux/amd64 -t "$IMAGE" tests/ruckig >/dev/null
trap 'docker image rm -f "$IMAGE" >/dev/null' EXIT

rm -rf "$W" && mkdir -p "$W"
dc py sh -ec "for p in $PROGRAMS; do for c in $CORPORA; do
  python tests/random/range_test.py corpus \$p \$c > $W/\$p-\$c.txt; done; done"

# The binaries, in parts that run side by side (exact arithmetic is slow under emulation). position_jerk_general answers the cases `position_jerk_state`.
dc -e BIN="$BIN" rattle bash -euc "
  cd $W
  for p in $PROGRAMS; do
    q=\${p/#scurve/position}; q=\${q/#position_state/velocity_state}; q=\${q/#position_jerk_state/position_jerk_general}; b=\$BIN/\$q; if [ -d \"\$b\" ]; then b=\$b/\${q}_cli; fi  # S-curves are rows of position, moves without a jerk limit of velocity_state
    sha256sum \"\$b\" | awk -v p=\$p '{print p, \$1}' >> sha256
    for c in $CORPORA; do
      split -n l/8 -d \$p-\$c.txt part.
      pids=(); for part in part.??; do \"\$b\" < \$part > \$part.res & pids+=(\$!); done
      for pid in \"\${pids[@]}\"; do wait \$pid; done
      cat part.??.res > \$p-\$c.ours; rm part.*
    done
  done"

# Ruckig crashes or does not return on some extreme inputs. A part that fails is halved until the case is alone,
# and that case is recorded with the result code -998 (crash) or -999 (no answer in 10 s).
docker run --rm -i --platform linux/amd64 -v "$PWD/$W:/w" --entrypoint bash "$IMAGE" -s -- "$PROGRAMS" "$CORPORA" <<'END'
set -uo pipefail
answer() {  # FIRST LAST: line numbers of /tmp/cases
  sed -n "$1,$2p" /tmp/cases > /tmp/part
  local status=0
  timeout 10 ruckig-harness < /tmp/part > /tmp/out || status=$?
  if [ "$status" = 0 ]; then
    cat /tmp/out
  elif [ "$1" = "$2" ]; then
    local id rest code=-998
    [ "$status" = 124 ] && code=-999
    read -r id rest < /tmp/part; echo "$id $code 0 0 0"
  else
    local mid=$(( ($1 + $2) / 2 )); answer "$1" "$mid"; answer "$((mid + 1))" "$2"
  fi
}
cd /w
for p in $1; do for c in $2; do
  cp "$p-$c.txt" /tmp/cases; answer 1 "$(wc -l < /tmp/cases)" > "$p-$c.ruckig" 2>/dev/null
  echo "$p-$c: $(grep -c ' -998 ' "$p-$c.ruckig") crashes, $(grep -c ' -999 ' "$p-$c.ruckig") without an answer"
done; done
END

dc py sh -ec "for p in $PROGRAMS; do for c in $CORPORA; do
  python tests/random/range_test.py oracle \$p $W/\$p-\$c.txt $W/\$p-\$c.ours $W/\$p-\$c.ruckig --json $W/\$p-\$c.json; done; done
python - <<'END'
import json
from pathlib import Path
W = Path('$W')
record = Path('docs/data/ruckig-range.json')
out = json.loads(record.read_text())
out['sha256'].update(line.split() for line in (W / 'sha256').read_text().splitlines())
for p in '$PROGRAMS'.split():
    out['results'][p] = {c: json.loads((W / f'{p}-{c}.json').read_text()) for c in '$CORPORA'.split()}
record.write_text(json.dumps(out, indent=1) + chr(10))
END"
