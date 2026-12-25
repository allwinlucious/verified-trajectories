# Rest-to-rest position with velocity, acceleration, and jerk limits

`fastest` takes any finite `D ≥ 0` and limits in `[1e-6, 1e9)` and returns the four fields of the symmetric
seven-phase profile, or `ErrorTrajectoryDuration` when the fastest motion takes more than `7000 s`. `run_case` adds
the input test and returns `ErrorInvalidInput` otherwise. [Specification](../../spec/position-jerk-1dof.md)

## The code

- `src/candidate.rt`: the closed forms for the three kinds of ramp, then the hold and cruise times. The cube-root
  operand is scaled by `2^600` (and the result by `2^-200`) so tiny distances keep their relative accuracy. With the
  acceleration limit reached, the root of `s (s + a/j) = D/a` is the rationalized quadratic formula followed by one
  Newton step on a fused residual; the step is what brings the peaks within `5·2⁻⁵³` of the limits.
- `src/motion.rt`: `D = 0` returns zeros, `D > 7e12` is refused (no accepted move is longer). Otherwise it takes
  `candidate::times`. A float duration up to `6999 s` is returned as it is. Above that, `src/exact.rt` decides
  `T* ≤ 7000 s` in exact arithmetic, and `src/trim.rt` cuts back times that rounding carried past `7000 s`, with two
  error-free sums for the room that is left.

## Contracts and proofs

- `#[total]` on `run_case`, `fastest`, `times`, `reaches` and `trim`: they terminate without panicking.
- `Answer` (`run_case`): `ErrorInvalidInput` exactly for inputs outside the range.
- `Fastest` (`fastest`): an `Ok` answer is `Valid`, `ExactMotion` and `Optimal`; an error is `Refused`, which proves
  that the least duration is not within `7000 s`.
  - `Valid`: finite fields; `0 ≤ k ≤ j_max`; `k r ≤ (1 + 5·2⁻⁵³) a_max`; `0 ≤ k r (r + h) ≤ (1 + 5·2⁻⁵³) v_max`;
    `r, h, c ≥ 0` and `4r + 2h + c ≤ 7000`; all zeros for `D = 0`; distance within `max(1e-8, 8·2⁻⁵³·D)`.
    `proofs/Phases.antt` derives the limits at every time of every phase from these peaks.
  - `ExactMotion` (`proofs/Kinematics.antt`): exact phase integration gives the end point, with zero final velocity
    and acceleration.
  - `Optimal`: the least duration `T*` exists over every real motion within the limits, `T* ≤ 7000`, and
    `|T − T*| ≤ 8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴`. `specs/Motion.antt` states `Moves` and `IsLeast` over the constructive
    Dedekind reals; `proofs/Motion.antt` (`fastest_isLeast`) is the Lean theorem carried into AnTT.
- `Arrives` (`fastest` and `run_case`): the end error is at most `8·2⁻⁵³·D` for every `D`, with no `1e-8` floor, and
  `k = j_max` for `D > 0`. `Valid` keeps its floor, under which a profile with `k = 0` passed for `D < 1e-8`.
  `tests/attacks/position_jerk` has two such wrong solvers with a proof that `Arrives` refuses them, and
  `proofs/Stopped.antt` there proves that a false refusal, a slower motion and swapped phase times are refused.
- `exact` (every function of `src/motion.rt`, `candidate.rt` and `trim.rt`, and `reaches`): the result is a function of the
  arguments, defined in [`specs/One.antt`](specs/One.antt): the arithmetic of the program over the binary64 model, with
  the cube root and `reaches` over the rationals. The clauses above are allowances, so a program that answers a move of 0 m
  with a jerk of -0.0 met them all (`signed_zero` in
  [`tests/attacks/position_jerk`](../../tests/attacks/position_jerk/src/lib.rt)); `exact` refuses it. The library promises of
  `cbrt_nearest` that its result rounds the real cube root. [`proofs/Nearest.antt`](proofs/Nearest.antt) shows that this
  is the number `specs.nearest_root`: of the two neighbors around the root, the one on its side of their middle.
  [`proofs/One.antt`](proofs/One.antt) has the four clauses that the default tactic does not prove. No loop searches here;
  the recursions of `src/exact.rt` have no proved bound beyond their termination measure.
- How the float bounds are reached:
  - `proofs/Candidate.antt`, `Newton.antt`, `Roots.antt`: for each kind of ramp, the rounded `(r, h, c)` is the exact
    optimum of a nearby problem (same distance, limits within `σ`, `σ²`, `σ³`, `σ = 1 + 2⁻⁴⁹`), which gives the
    duration bound (`Nearby`); and the peaks and the distance are bounded directly (`Tight`), which gives `Valid`.
  - `proofs/Reach.antt`: `T* ≤ 7000` bounds the distance, and the exact test's two answers imply the two sides.
  - `proofs/Finish.antt`: validity, end error and optimality of the returned times, also after they are cut back, and
    the two refusals. The cut costs less than `2⁻⁵⁶·D`, because a cut time leaves at least 1700 s of the move. `proofs/Exact.antt`, `Bits.antt` and `Trim.antt` cover the exact arithmetic and the cut.

## Validation

- `bazel build //position_jerk/...` passes in Docker, with no axioms and no unproved modules. It fails, as it should,
  with the closer look moved past `7000 s` (`total <= 7001.0`), or with the margin of `trim.rt` removed.
- [`tests/range_test.py`](../../tests/range_test.py) (`position_jerk`): 31,290 cases at the edges of the range and
  across it for each of three seeds, judged by `tests/check.py` in exact arithmetic, errors included: no
  failures, worst duration error `1.27·2⁻⁵²·T*`.
- `tests/check.py position_jerk` passes all 20,259 cases of `tests/cases.py position_jerk --profiles` (39 of them
  now refused: low limits make them longer than `7000 s`), and `tests/range_test.py edges position_jerk` its 12 edge cases.
- After `exact` was added the binary is the same file. It was run again on 20,090 cases of `tests/cases.py position_jerk`, on
  120,018 moves down to `5e-324` m under limits from `1e-6` to just below `1e9`, and by `tests/range_test.py` on 31,290: no
  failures.
- The comparison with Ruckig over this range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md).
- Native timing of this code is in [docs/benchmark.md](../../docs/benchmark.md).
