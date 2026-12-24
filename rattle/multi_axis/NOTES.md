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

- `together` and `straight` are `#[total]`: they end on every input, without a panic. How long they take is not proved.
- Errors: `ErrorInvalidInput` exactly for inputs outside the range. `together` returns `ErrorTrajectoryDuration`
  exactly when some axis's `T*` exceeds `7000 s`. A `straight` refusal means that no motion on the line takes
  `7000 (1 − 2u) s` or less, and its answers come with one of at most `7000 s` (`u = 2⁻⁵³`).
- Every axis of an answer: the jerk limit exactly, and the velocity and acceleration limits with a
  relative room of `5·2⁻⁵³`, at every instant of every phase; zero end velocity and acceleration,
  never past the target and short of it by at most `17u` of the axis's own distance plus `2⁻¹⁰³⁵` (`arrives`). Only
  an axis with distance 0 takes no time.
- One duration: the same `(r, h, c)` on a line. Otherwise equal only within a factor `1 + 2u` plus
  `2⁻¹⁰⁷⁰ s` (see below), except for axes that stay still, which only those with `|d| ≤ 1.1e-8 + 2⁻⁴⁸ D` may
  and those with `d = 0` always do. So a move over no distance at all lasts exactly `0 s`.
- Time-optimal: at most `(1 + 20u)` times the duration of any motion of the axes (`together`), or of any motion on
  the line (`straight`), plus `2⁻¹⁰⁷⁰ s`.

Not proved:

- How a faster axis of `together` spends the common duration. The program stretches its fastest move, but the contract
  also allows a harder start and a longer cruise, within the limits.
- Running time, and anything about `main.rt`, such as reading the numbers.
- Starting or ending in motion. Several moving axes are [another problem](../../spec/sync-ndof.md).

## Tests

- [`tests/check_multi_axis.py`](../../tests/check_multi_axis.py) judges every guarantee in exact arithmetic. The
  4,040 cases of seed 1 (1 to 32 axes, ordinary moves, the whole input range, edges and errors) pass: 3,272 answers,
  754 refusals as too long and 14 as invalid input. CI runs the same on the binary it builds.
- [`tests/attacks/multi_axis`](../../tests/attacks/multi_axis/): wrong programs that met the contract before `arrives`
  and `#[total]`, with proofs that `arrives` refuses them. `proofs/Stopped.antt` proves that the contract also refuses
  a false `ErrorTrajectoryDuration` of `together`, a slower answer, and missing, extra or swapped axes, and that axes
  with an answer have motions of one exactly equal duration of at most `7000 s`.
- [`tests/attacks/axes`](../../tests/attacks/axes/): `plan_axes` of [`rattle/motion`](../motion/) over these wrong
  programs, which met its contract until that passed `arrives` on.
- [`tests/test_multi_axis_checker.py`](../../tests/test_multi_axis_checker.py): the checker refuses wrong answers.

```sh
docker compose run --rm -T py python tests/check_multi_axis.py cases > build/multi_axis.txt
docker compose run --rm -T rattle sh -c 'cd rattle && bazel-bin/multi_axis/multi_axis_cli < ../build/multi_axis.txt' > build/multi_axis.out
docker compose run --rm -T py python tests/check_multi_axis.py check build/multi_axis.txt build/multi_axis.out
```

## Running time

Native x86-64, one core of a shared cloud machine, the least of nine interleaved runs (2026-12-24), µs per call.
"Before" is the first version of the solver, as at `810052d`:

| Axes | Input | `together` before | now | `straight` before | now |
|---:|---|---:|---:|---:|---:|
| 1 | ordinary | 192 | 0.72 | 130 | 0.80 |
| 7 | ordinary | 1,570 | 6.3 | 1,017 | 4.9 |
| 30 | ordinary | 6,647 | 27 | 4,543 | 20 |
| 1 | slow | 479 | 0.76 | 313 | 0.89 |
| 7 | slow | 2,428 | 5.1 | 2,005 | 4.8 |
| 30 | slow | 10,990 | 22 | 9,304 | 20 |

"Ordinary" is the mean of 20 random moves. "Slow": every axis is `1e-323 8 9 8e8`, the slowest input found for the first
version, except that with several axes the last is `1 1 2 3`. A slower input for this version was not searched for. The
output is byte-identical to the first version's on 20,108 generated cases, and the exact checker passes them.

Three changes made the difference, here for 7 axes, `together`, ordinary. In one run, starting the searches from the
estimates of `guess.rt` went from 2,046 to 114 µs, and comparing in 64-bit limbs to 14 µs. In the run of the table, the
faster limbs that `ramps` got later went from 12 to 6.3 µs. There is no profile by function: the profiler stopped on
these binaries.
