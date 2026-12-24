# Several axes from rest to rest, under velocity, acceleration and jerk limits

`together` and `straight` take one `(distance, v_max, a_max, j_max)` per axis and return one seven-phase profile per
axis, or `ErrorInvalidInput` or `ErrorTrajectoryDuration`. [Specification](../../spec/multi-axis-rest.md)

## The code

- `src/solve.rt`: `together` solves every axis alone, takes the longest duration, and stretches each axis's times
  `(r, h, c)` to it. `straight` finds the largest floats that are limits of the line for every axis, solves the line
  once, and shares its times. In both, each axis's jerk is found afterwards. Every stretched time and jerk is the
  result of a search over binary64 words whose test is exact dyadic arithmetic (64-bit limbs, from [`//ramps`](../ramps/)),
  so no proof depends on rounding. The slowest axis of `together` keeps its times without a search.
- `src/guess.rt`: floating-point estimates of those words, in about twice the precision of binary64. The searches try
  the estimate first, then growing steps from it, then midpoints. Nothing is claimed or assumed about the estimates.
- The library `//multi_axis` calls the proved one-axis solver, the library [`//position_jerk`](../position_jerk/).
- `src/main.rt`: the program `multi_axis_cli` over the library. It reads and prints text and is outside the contracts.

## What is proved

`specs/Lib.antt` states it (`Together`, `Straight`); the build fails without the proofs, and there are no axioms or
unproved modules.

- Errors: `ErrorInvalidInput` exactly for inputs outside the range. `together` returns `ErrorTrajectoryDuration`
  exactly when some axis's `T*` exceeds `7000 s`. A `straight` refusal means that no motion on the line takes
  `7000 (1 − 2u) s` or less, and its answers come with one of at most `7000 s` (`u = 2⁻⁵³`).
- Every axis of an answer: the jerk limit exactly, and the velocity and acceleration limits with a
  relative room of `5·2⁻⁵³`, at every instant of every phase; zero end velocity and acceleration,
  never past the target and short of it by at most `1.1e-8 + 2⁻⁴⁸ D`.
- One duration: the same `(r, h, c)` on a line. Otherwise equal only within a factor `1 + 2u` plus
  `2⁻¹⁰⁷⁰ s` (see below), except for axes that stay still, which only those with `|d| ≤ 1.1e-8 + 2⁻⁴⁸ D` may.
- Time-optimal: at most `(1 + 20u)` times the duration of any motion of the axes (`together`), or of any motion on
  the line (`straight`), plus `2⁻¹⁰⁷⁰ s`.

Not proved:

- For `together`, that the axes have motions of one *exactly* equal duration of at most `7000 s` when it does not
  refuse. The contract gives each axis its own motion of at most `7000 s`, and the answer's durations agree within
  `(1 + 2u)` plus `2⁻¹⁰⁷⁰ s`.
- Running time, and anything about `main.rt`, such as reading the numbers.
- Starting or ending in motion. Several moving axes are [another problem](../../spec/sync-ndof.md).

## Tests

- [`tests/check_multi_axis.py`](../../tests/check_multi_axis.py) judges every guarantee in exact arithmetic. The
  4,036 cases of seed 1 (1 to 32 axes, ordinary moves, the whole input range, edges and errors) pass: 3,268 answers,
  754 refusals as too long and 14 as invalid input. CI runs the same on the binary it builds.
- [`tests/test_multi_axis_checker.py`](../../tests/test_multi_axis_checker.py): the checker refuses wrong answers.

```sh
docker compose run --rm -T py python tests/check_multi_axis.py cases > build/multi_axis.txt
docker compose run --rm -T rattle sh -c 'cd rattle && bazel-bin/multi_axis/multi_axis_cli < ../build/multi_axis.txt' > build/multi_axis.out
docker compose run --rm -T py python tests/check_multi_axis.py check build/multi_axis.txt build/multi_axis.out
```

## Running time

Native x86-64, one core of a shared cloud machine, the least of nine interleaved runs (2026-12-24), µs per call. "Before"
bisects with the arithmetic of `position_jerk`; "estimates" starts the same searches from `guess.rt`; "now" also
compares in 64-bit limbs:

| Axes | Input | `together` before | estimates | now | `straight` before | estimates | now |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | ordinary | 252 | 10 | 1.8 | 165 | 9.8 | 1.7 |
| 7 | ordinary | 2,046 | 114 | 14 | 1,344 | 72 | 11 |
| 30 | ordinary | 8,816 | 511 | 64 | 5,786 | 301 | 48 |
| 1 | slow | 494 | 24 | 1.7 | 363 | 21 | 1.9 |
| 7 | slow | 2,793 | 174 | 14 | 2,349 | 96 | 15 |
| 30 | slow | 13,074 | 809 | 62 | 10,914 | 425 | 65 |

"Ordinary" is the mean of 20 random moves. "Slow": every axis is `1e-323 8 9 8e8`, the slowest input found for the first
version, except that with several axes the last is `1 1 2 3`. A slower input for this version was not searched for. The
output of all three is byte-identical on 20,108 generated cases, and the exact checker passes them. No profiler ran: it
stopped on these binaries. The table shows where the time went: first into about 62 exact comparisons for each search,
then into the arithmetic of the few that are left.
