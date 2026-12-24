# Several axes from rest to rest, under velocity, acceleration and jerk limits

`together` and `straight` take one `(distance, v_max, a_max, j_max)` per axis and return one seven-phase profile per
axis, or `ErrorInvalidInput` or `ErrorTrajectoryDuration`. [Specification](../../spec/multi-axis-rest.md)

## The code

- `src/solve.rt`: `together` solves every axis alone, takes the longest duration, and stretches each axis's times
  `(r, h, c)` to it. `straight` finds the largest floats that are limits of the line for every axis, solves the line
  once, and shares its times. In both, each axis's jerk is found afterwards. Every stretched time and jerk is the
  result of a search over binary64 words whose test is exact dyadic arithmetic, so no proof depends on rounding. The
  slowest axis of `together` keeps its times without a search.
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
- Every axis of an answer: the stated limits at every instant of every phase, zero end velocity and acceleration,
  never past the target and short of it by at most `1.1e-8 + 2⁻⁴⁸ D`.
- One duration: the same `(r, h, c)` on a line. Otherwise equal only within a factor `1 + 2u` (see below), except
  for axes that stay still.
- Time-optimal: at most `(1 + 20u)` times the duration of any motion of the axes (`together`), or of any motion on
  the line (`straight`), plus `2⁻¹⁰⁷⁰ s`.

Not proved:

- For `together`, that the axes have motions of one *exactly* equal duration of at most `7000 s` when it does not
  refuse. The contract gives each axis its own motion of at most `7000 s`, and the answer's durations agree within
  `(1 + 2u)`.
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

Native x86-64, one shared PC with other work running, least of at least 15 runs (2026-12-24), µs per call before and
after the searches started from estimates:

| Axes | Input | `together` before | after | `straight` before | after |
|---:|---|---:|---:|---:|---:|
| 1 | ordinary | 137 | 6.4 | 111 | 6.4 |
| 2 | ordinary | 326 | 17 | 232 | 13 |
| 7 | ordinary | 1,197 | 72 | 833 | 44 |
| 30 | ordinary | 5,483 | 321 | 3,831 | 191 |
| 1 | slow | 412 | 20 | 267 | 16 |
| 2 | slow | 408 | 27 | 366 | 17 |
| 7 | slow | 1,935 | 137 | 1,657 | 68 |
| 30 | slow | 9,273 | 629 | 7,821 | 299 |

"Slow": every axis is `1e-323 8 9 8e8`, the slowest input found before the change, except that with several axes the
last is `1 1 2 3`. The output is byte-identical to the earlier binary's on 142,113 generated cases. In an emulation of
the estimates on 14 kinds of input, every search took two probes, or one: none can take fewer. What is left is mostly
the exact arithmetic that prepares and makes those comparisons; it was not profiled.

`python tests/stress_multi_axis.py speed BINARY` times other sizes and kinds of input.
