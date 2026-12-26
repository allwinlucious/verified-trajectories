#!/usr/bin/env bash
# The text programs solve the rows of their format, skip comments and refuse every other row.
#     tests/check_rows.sh rattle/bazel-bin        # on x86-64 Linux, with the programs built
set -uo pipefail
bin=$1
failures=0

row() {  # row accept|refuse PROGRAM INPUT: with and without --time-solver
    local expected=$1 program=$2 input=$3 mode out got
    for mode in "" "--time-solver 1"; do
        # shellcheck disable=SC2086
        if out=$(printf '%b' "$input" | "$bin/$program" $mode 2>/dev/null) && [ -n "$out" ]; then got=accept; else got=refuse; fi
        [ "$got" = "$expected" ] || { echo "FAIL $program $mode: $got, expected $expected: $input"; failures=$((failures + 1)); }
    done
} 2>/dev/null

check() {  # check PROGRAM ROW: as it is, below an indented comment, with a column more, with another kind
    row accept "$1" "$2\n"
    row accept "$1" "  # a comment\n\n$2\n"
    row refuse "$1" "$2 0\n"
    row refuse "$1" "$(sed -E 's/^c [^ ]+/c other/' <<<"$2")\n"
}

check velocity/velocity_cli "c fastest 0 1 1 -1 0"
check velocity/velocity_cli "c with_duration 0 1 1 -1 2"
check brake/brake_cli "c brake 0.5 0 1 1 1"
check position/position_cli "c position 1 1 1 0 0"
check position/position_cli "c jerk 0 1 2 3 0"
row refuse position/position_cli "c jerk 0 1 2 3 4\n"
row refuse position/position_cli "c position 1 1 1 1 0\n"
check position_jerk/position_jerk_cli "c position 1 1 1 1 0"
check multi_axis/multi_axis_cli "c together 2 1 1 1 1 2 1 1 1"
check queries/queries_cli "c words 0 0 0 0 0 0 0 0 4607182418800017408 0 0 0 0 0 0 0 0"
check queries/queries_cli "c plan position 0 0 0 1 0 0 1 1 1 1 0"

# The checksum takes in every axis, not just the first.
sum() { printf 'c together 2 1 1 1 1 %s 1 1 1\n' "$1" | "$bin/multi_axis/multi_axis_cli" --time-solver 1 | sed 's/.*checksum=//'; }
[ "$(sum 0.5)" != "$(sum 0.25)" ] || { echo "FAIL multi_axis: the checksum misses the second axis"; failures=$((failures + 1)); }

# That of queries takes in the times of the extrema: over 1 in 1 second or in 1/2 the rest is the same. A plan that
# is refused is not called, and does not count.
one=4607182418800017408 two=4611686018427387904 half=4602678819172646912
timed() { printf '%b' "$1" | "$bin/queries/queries_cli" --time-solver 3; }
slow=$(timed "a words 0 0 0 $one 0 0 0 0 $one 0 0 $one 0 0 0 0 0\n") fast=$(timed "a words 0 0 0 $two 0 0 0 0 $one 0 0 $half 0 0 0 0 0\n")
[ "${slow##*checksum=}" != "${fast##*checksum=}" ] || { echo "FAIL queries: the checksum misses the times of the extrema"; failures=$((failures + 1)); }
[[ $(timed "a plan position 0 0 0 1 0 0 0 1 1 0 0\nb plan position 0 0 0 1 0 0 1 1 1 0 0\n") == "solver_time cases=2 calls=6 "* ]] ||
  { echo "FAIL queries: refused plans count as calls"; failures=$((failures + 1)); }

echo "$failures failures"
[ "$failures" -eq 0 ]
