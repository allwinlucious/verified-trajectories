#!/usr/bin/env bash
# The text programs solve the rows of their format, skip comments and refuse every other row.
#     tests/checks/check_rows.sh rattle/bazel-bin        # on x86-64 Linux, with the programs built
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

prints() {  # prints PROGRAM ROW OUTPUT: the program ends well, and OUTPUT, a pattern, is the whole line that answers the row
    local got status=0
    got=$(printf '%s\n' "$2" | "$bin/$1") || status=$?
    # shellcheck disable=SC2053
    [[ $status -eq 0 && $got == $3 ]] || { echo "FAIL $1: $2 gives $got (exit $status), expected $3"; failures=$((failures + 1)); }
}

check queries/queries_cli "c words 0 0 0 0 0 0 0 0 4607182418800017408 0 0 0 0 0 0 0 0"
check queries/queries_cli "c plan position 0 0 0 1 0 0 1 1 1 1 0"

# Every number of these answers can be worked out by hand.
program=recovery/recovery_cli
check $program "c recovery 0 3 -5 6 -1 2 4"
prints $program "c recovery 0 3 -5 6 -1 2 4" "c ok 2.5000000000000000e-1 0.0000000000000000e0 -4.0000000000000000e0 6.2500000000000000e-1 2.0000000000000000e0"
prints $program "c recovery 10 0 -5 6 -1 2 4" "c ok 2.5000000000000000e-1 3.8750000000000000e0 -4.0000000000000000e0 6.0000000000000000e0 -1.0000000000000000e0"
prints $program "c recovery -9 0 -5 6 -1 2 4" "c ok 5.0000000000000000e-1 1.7500000000000000e0 4.0000000000000000e0 -5.0000000000000000e0 2.0000000000000000e0"
prints $program "c recovery 0 3 -5 6 -1 2 0" "c ErrorInvalidInput 0 0 0 0 0"
prints $program "c recovery 0 3 -0.1 0.1 -1 2 4" "c ErrorVelocityRange 0 0 0 0 0"
prints $program "c recovery 1e6 0 -5 6 -1 2 4" "c ErrorTrajectoryDuration 0 0 0 0 0"

# Up to 1/2 at 1 s and back; and past the largest number, at 1.75e308 after 1/20 s.
program=queries/queries_cli unit=4607182418800017408 half=4602678819172646912
hump="0 0 0 $unit 0 0 0 0 $unit 0 13830554455654793216 4611686018427387904 0 0 0"
flies="0 0 9218378953502702454 9214871658872686752 0 0 0 0 $unit 0 0 $unit 0 0 0"
prints $program "c words $hump $half 0" "c $hump ok 0 0 $half $unit at $unit"
prints $program "c words $flies 9218629474547703576 0" "c $flies ok 9218378953502702454 0 9218868437227405312 $unit at 4587366580439587237"
prints $program "c words $flies 0 0" "c $flies ok 9218378953502702454 0 9218868437227405312 $unit never"
prints $program "c words 7 ${hump#0 } $half 0" "c 7 ${hump#0 } error error"

# The checksum of queries takes in the times of the extrema: over 1 in 1 second or in 1/2 the rest is the same. A plan that
# is refused is not called, and does not count.
two=4611686018427387904
timed() { printf '%b' "$1" | "$bin/queries/queries_cli" --time-solver 3; }
slow=$(timed "a words 0 0 0 $unit 0 0 0 0 $unit 0 0 $unit 0 0 0 0 0\n") fast=$(timed "a words 0 0 0 $two 0 0 0 0 $unit 0 0 $half 0 0 0 0 0\n")
[ "${slow##*checksum=}" != "${fast##*checksum=}" ] || { echo "FAIL queries: the checksum misses the times of the extrema"; failures=$((failures + 1)); }
[[ $(timed "a plan position 0 0 0 1 0 0 0 1 1 0 0\nb plan position 0 0 0 1 0 0 1 1 1 0 0\n") == "solver_time cases=2 calls=6 "* ]] ||
  { echo "FAIL queries: refused plans count as calls"; failures=$((failures + 1)); }

echo "$failures failures"
[ "$failures" -eq 0 ]
