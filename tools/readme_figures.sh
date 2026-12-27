#!/usr/bin/env bash
# Runs the verified binaries on eight kinds of cases, checks every answer, and redraws the figure of the wiki's first page from the answers.
#     tools/readme_figures.sh            (about a minute; needs the crates built, see docs/reproduce.md)
# BIN: where the rattle service finds the binaries. PROJECT: the Docker project that holds Rattle's build cache.
set -euo pipefail
cd "$(dirname "$0")/.."
BIN=${BIN:-/work/rattle/bazel-bin}
dc() { docker compose ${PROJECT:+-p "$PROJECT"} run --rm -T "$@"; }

dc py python tools/benchmark.py readme cases
# The moves between speeds under a jerk limit are the slowest under emulation, so their cases are split into parts that run side by side.
dc -e BIN="$BIN" rattle bash -euc '
  cd build/readme && rm -f ./*.out ./*.part.*
  sha256sum "$BIN"/{velocity,position,position_jerk,brake,velocity_state,position_jerk_general}/* \
    2>/dev/null | awk "{n = split(\$2, p, \"/\"); if (p[n] == p[n-1] \"_cli\") print p[n-1], \$1}" > sha256
  # S-curves of the velocity are the rows "jerk" of position, moves without a jerk limit the rows "pstate" of velocity_state,
  # and position_jerk_general answers position_jerk_state.
  sed -n "s/^position /scurve /p; s/^velocity_state /position_state /p" sha256 > more; cat more >> sha256; rm more
  sed -i "s/^position_jerk_general /position_jerk_state /" sha256
  test "$(wc -l < sha256)" = 8
  for t in *.txt; do
    p=${t%.txt}; n=1; [ "$p" = position_jerk_state ] && n=8
    split -n "l/$n" -d "$t" "$p.part."
  done
  pids=(); for part in *.part.??; do p=${part%%.*}; p=${p/#scurve/position}; p=${p/#position_state/velocity_state}; p=${p/#position_jerk_state/position_jerk_general}; "$BIN/$p/${p}_cli" < "$part" > "$part.res" & pids+=($!); done
  for pid in "${pids[@]}"; do wait "$pid"; done
  for t in *.txt; do cat "${t%.txt}".part.??.res > "${t%.txt}.out"; done
  rm -f ./*.part.*'
dc py python tools/benchmark.py readme measure
dc py python tools/benchmark.py readme plot
