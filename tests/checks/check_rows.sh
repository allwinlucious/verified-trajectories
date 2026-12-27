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

# Every number of these answers can be worked out by hand.
program=recovery/recovery_cli
check $program "c recovery 0 3 -5 6 -1 2 4"
prints $program "c recovery 0 3 -5 6 -1 2 4" "c ok 2.5000000000000000e-1 0.0000000000000000e0 -4.0000000000000000e0 6.2500000000000000e-1 2.0000000000000000e0"
prints $program "c recovery 10 0 -5 6 -1 2 4" "c ok 2.5000000000000000e-1 3.8750000000000000e0 -4.0000000000000000e0 6.0000000000000000e0 -1.0000000000000000e0"
prints $program "c recovery -9 0 -5 6 -1 2 4" "c ok 5.0000000000000000e-1 1.7500000000000000e0 4.0000000000000000e0 -5.0000000000000000e0 2.0000000000000000e0"
prints $program "c recovery 0 3 -5 6 -1 2 0" "c ErrorInvalidInput 0 0 0 0 0"
prints $program "c recovery 0 3 -0.1 0.1 -1 2 4" "c ErrorVelocityRange 0 0 0 0 0"
prints $program "c recovery 1e6 0 -5 6 -1 2 4" "c ErrorTrajectoryDuration 0 0 0 0 0"
program=fixed_duration_state/fixed_duration_state_cli
prints $program "c level 0 5 1 0 3 1 4" "c ok 1 6.3397459621556129e-1"    # (3 - sqrt 3) / 2
prints $program "c level 5 0 -1 0 3 1 4" "c ok -1 6.3397459621556129e-1"
prints $program "c ramp 1 3 1 4" "c ok 1 5.0000000000000000e-1"
prints $program "c ramp 3 1 1 4" "c ok -1 5.0000000000000000e-1"
prints $program "c ramp 1 9 1 4" "c ErrorImpossible"
for wrong in "ramp 1 3 1 x" "ramp 1 3 1" "ramp 1 3 1 4 0" "level 0 5 1 0 3 1" "level 0 5 1 0 3 1 4 0" "other 1 3 1 4"; do
    prints $program "c $wrong" "c ErrorInvalidInput"
done
program=durations/durations_cli
one_joint='@([1-9]|1[0-7])' two_joints='@([1-9]|[12][0-9]|3[0-3])'    # the rounds of the search: at most 16 for each joint, and one
check $program "c minimum 1 0 ramp 1 3 0.5"
prints $program "c minimum 1 0 ramp 1 3 0.5" "c ok 1 $one_joint 4616189618054758400 4.0000000000000000e0 level 1 5.0000000000000000e-1"
prints $program "c minimum 1 5 ramp 3 1 0.5" "c ok 1 $one_joint 4617315517961601024 5.0000000000000000e0 level -1 3.9999999999999997e-1"
prints $program "c cycles 1 5 0.75 ramp 1 3 0.5" "c ok 1 $one_joint 7 5.2500000000000000e0 level 1 3.8095238095238093e-1"
prints $program "c minimum 2 4 ramp 1 3 0.5 level 0 2 0 0 1 1" "c ok 2 $two_joints 4616189618054758400 4.0000000000000000e0 level 1 5.0000000000000000e-1 level 1 5.8578643762690485e-1"    # 2 - sqrt 2
zero=0.0000000000000000e0 one=1.0000000000000000e0
prints $program "c minimum 1 0 2 0 0 0 0 1 1 1" "c ok 1 $one_joint 4616189618054758400 4.0000000000000000e0 $one $one -1 4 $one $one $zero $zero 1 4 $one $one $zero $zero"
# With a limit for each direction: `band` for the speed, and `sided` for the position.
gap="sided 0 0 1 0 1 -2 4 -1 2 1" turn="$one $one -1 1 $one $one $zero $zero 1 1 $one $one $zero $zero"
prints $program "c minimum 1 0 band 0 4 0 0 -1 2 1" "c ok 1 $one_joint 4616189618054758400 4.0000000000000000e0 level 1 2.0000000000000000e0"
prints $program "c minimum 1 0 band 0 -4 0 0 -1 2 1" "c ok 1 $one_joint 4617315517961601024 5.0000000000000000e0 level -1 $one"
prints $program "c minimum 1 3 $gap" "c ok 1 +([0-9]) 4616189618054758400 4.0000000000000000e0 $turn"
prints $program "c cycles 2 0.5 1 $gap band 0 4 0 0 -1 2 1" "c ok 2 +([0-9]) 4 4.0000000000000000e0 $turn level 1 2.0000000000000000e0"
prints $program "c minimum 1 0 band 0 4 -1.5 0 -1 2 1" "c ErrorInvalidInput 0"
prints $program "c minimum 1 0 band 0 -9000 0 0 -1 2 1" "c ErrorTrajectoryDuration 0"

answers() {  # answers JOINT NUMBER...: the least duration in each of ten settings, as its word, or as the number of cycles
    local joint=$1 setting
    shift
    for setting in "minimum 1 0" "minimum 1 5e-324" "minimum 1 0.3333333333333333" "minimum 1 1" "minimum 1 1.0000000000000002" "minimum 1 4.5" \
        "minimum 1 50" "cycles 1 0 0.75" "cycles 1 0.1 0.3333333333333333" "cycles 1 0.5 0.001"; do
        prints $program "c $setting sided $joint" "c ok 1 +([0-9]) $1 *"
        shift
    done
}
# Durations that stand alone, gaps, a third of a second, which is no binary64 number, equal limits and a joint at its target.
answers "0.0 0.0 1.0 0.0 1.0 -2.0 4.0 -1.0 2.0 1.0" 0 4616189618054758400 4616189618054758400 4616189618054758400 4616189618054758400 4616752568008179712 4632233691727265792 0 12 4000
answers "0.07407407407407407 0.0 1.0 0.5 2.0 -1.0 10.0 -1.0 2.0 3.0" 4610184818551597739 4610184818551597739 4610184818551597739 4610184818551597739 4610184818551597739 4616752568008179712 4632233691727265792 3 5 1667
answers "0.5 1.0 0.0 2.5 9.0 -1.0 10.0 -9.0 10.0 27.0" 4606115967020366641 4606115967020366641 4606115967020366641 4607182418800017408 4607182418800017409 4616752568008179712 4632233691727265792 2 3 882
answers "2.0 0.0 3.0 4.5 6.0 -3.0 30.0 -3.0 6.0 3.0" 4607182418800017408 4607182418800017408 4607182418800017408 4607182418800017408 4617315517961601024 4617315517961601024 4632233691727265792 7 3 5000
answers "0.25 0.0 0.0 0.0 0.0 -1.0 2.0 -1.0 2.0 1.0" 4611686018427387904 4611686018427387904 4611686018427387904 4611686018427387904 4611686018427387904 4616752568008179712 4632233691727265792 3 6 2000
answers "1.0 0.0 0.0 0.0 0.0 -1.0 1.0 -1.0 1.0 1.0" 4614331437586148925 4614331437586148925 4614331437586148925 4614331437586148925 4614331437586148925 4616752568008179712 4632233691727265792 5 10 3175
answers "0.0 0.0 0.0 0.0 0.0 -1.0 2.0 -3.0 1.0 1.0" 0 1 4599676419421066581 4607182418800017408 4607182418800017409 4616752568008179712 4632233691727265792 0 1 500
prints $program "c minimum 1 0 ramp 1 3 -1" "c ErrorInvalidInput 0"
prints $program "c minimum 1 0 ramp 0 9000 1" "c ErrorTrajectoryDuration 0"

# Up to 1/2 at 1 s and back; and past the largest number, at 1.75e308 after 1/20 s.
program=queries/queries_cli unit=4607182418800017408 half=4602678819172646912
hump="0 0 0 $unit 0 0 0 0 $unit 0 13830554455654793216 4611686018427387904 0 0 0"
flies="0 0 9218378953502702454 9214871658872686752 0 0 0 0 $unit 0 0 $unit 0 0 0"
prints $program "c words $hump $half 0" "c $hump ok 0 0 $half $unit at $unit"
prints $program "c words $flies 9218629474547703576 0" "c $flies ok 9218378953502702454 0 9218868437227405312 $unit at 4587366580439587237"
prints $program "c words $flies 0 0" "c $flies ok 9218378953502702454 0 9218868437227405312 $unit never"
prints $program "c words 7 ${hump#0 } $half 0" "c 7 ${hump#0 } error error"

# The checksum takes in every axis, not just the first.
sum() { printf 'c together 2 1 1 1 1 %s 1 1 1\n' "$1" | "$bin/multi_axis/multi_axis_cli" --time-solver 1 | sed 's/.*checksum=//'; }
[ "$(sum 0.5)" != "$(sum 0.25)" ] || { echo "FAIL multi_axis: the checksum misses the second axis"; failures=$((failures + 1)); }

# That of queries takes in the times of the extrema: over 1 in 1 second or in 1/2 the rest is the same. A plan that
# is refused is not called, and does not count.
two=4611686018427387904
timed() { printf '%b' "$1" | "$bin/queries/queries_cli" --time-solver 3; }
slow=$(timed "a words 0 0 0 $unit 0 0 0 0 $unit 0 0 $unit 0 0 0 0 0\n") fast=$(timed "a words 0 0 0 $two 0 0 0 0 $unit 0 0 $half 0 0 0 0 0\n")
[ "${slow##*checksum=}" != "${fast##*checksum=}" ] || { echo "FAIL queries: the checksum misses the times of the extrema"; failures=$((failures + 1)); }
[[ $(timed "a plan position 0 0 0 1 0 0 0 1 1 0 0\nb plan position 0 0 0 1 0 0 1 1 1 0 0\n") == "solver_time cases=2 calls=6 "* ]] ||
  { echo "FAIL queries: refused plans count as calls"; failures=$((failures + 1)); }

echo "$failures failures"
[ "$failures" -eq 0 ]
