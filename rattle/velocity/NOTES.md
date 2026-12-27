# Velocity crate

The crate solves [velocity control without a jerk limit](../../docs/math.md#velocity-control-without-a-jerk-limit) over its whole range: any finite velocities, limits of
magnitude in `[1e-6, 1e9)`, durations of at most `7e3 s`, and everything else rejected with
`ErrorInvalidInput` or `ErrorTrajectoryDuration`.

## Code

`fastest` picks the limit by direction and divides the rounded velocity change by it. It returns
`Result<Profile, Error>`; `with_duration` returns `Result<Option<Profile>, Error>`, where `Ok(None)` is a valid
request with no profile of exactly that duration. `run_case` validates the inputs for the text protocol.

Three details carry the edges of the range:

- **The refusal of long moves is decided over the reals.** `too_long` asks whether `(vf − v0)/a > 7000`. It
  compares `vf − v0` with `7000·a`, both rounded. When the two rounded values are equal, it compares their exact
  rounding errors (a two-sum for the subtraction, a fused multiply-add for the product). A rounded quotient
  alone would accept some moves above 7000 s and refuse some at or below it. A rounded quotient of at most 6999 does
  settle it, so `plan` tries that first and skips the exact comparison for most moves.
- **The returned duration is capped at 7000.** For an accepted move, rounding the subtraction and then the
  division can give one step above 7000. The cap keeps `0 ≤ t ≤ 7e3` and only moves `t` towards `T*`.
- **Huge velocities.** Beyond `±1e30`, two different velocities differ by at least `2^46`, so any such move is
  too long. It is refused before any arithmetic that could overflow.

`with_duration` divides the velocity change by `t_f` and compares the result with each limit scaled by
`1 + 2⁻⁵¹`. `A_TOL = 2⁻⁵⁰` covers that padding and the rounding of the scaled limit.

## Proof

Both functions are `#[total]`. There are no `sorry`s, axioms or unproved modules.

- `specs/Lib.antt` states the guarantees: `Fastest`, `Timed` (`with_duration`) and `Answer` (`run_case`,
  including which error each rejected input gets).
- `proofs/Arithmetic.antt` bounds the roundings of the subtraction, division and multiplication for any
  velocities, relative to the velocity change, underflow included.
- `proofs/Kinematics.antt` proves the refusal test exact, then the profile guarantees: the endpoint bound
  `max(1e-8, 8·2⁻⁵³·max(|v0|, |vf|))`, the duration bound `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴`, the limits, and success of
  `with_duration` whenever the exact quotient `(vf − v0)/t_f` is within them or `t_f` is at least the fastest
  duration.
- `proofs/Answers.antt` proves the clauses `exact`: each result is a function of the arguments (`planned`, `timed`,
  `answered` and `long` in the specs), so equal inputs give equal bits. For `fastest` the older clauses already left
  one result, and the proof uses only them. For `with_duration` they left two when the acceleration is a rounding
  above a limit and the duration below the least one. The clauses say which bits come back from this version, not from
  the next one.
- `proofs/Obligations.antt` connects the lemmas to Rattle's generated goals.

The `optimal` clause of `fastest` pairs a real minimum with the error bound on the returned time. Its logic
level is at least 1 because the minimum quantifies over paths on the Dedekind reals. `specs/Motion.antt` bounds
velocity increments on every subinterval, and `proofs/Motion.antt` proves `fastest_isLeast`. The `agrees` clause
of `with_duration` says it succeeds at any `t_f` at or above the duration `fastest` returns.

The clauses `full` (`fastest`), `even` (`with_duration`) and `steady` (`run_case`) fix the acceleration and bound the
end error relative to the change of velocity. The older clauses allow an error of `1e-8` for any change, so two wrong
programs met them: one that never moves and one that holds half the limit. Both are proved in
[`tests/attacks/velocity`](../../tests/attacks/velocity/), with proofs that the new clauses refuse them. A third one,
`shy`, met those clauses too and gave other bits than `with_duration`; `exact` refuses it.

## Verification

`bazel build //velocity:velocity` passes on x86-64 Linux with the pinned Rattle commit, compiler and Bazel of
`.github/workflows/rattle.yml`, run directly rather than on a CI runner. The query for unproved modules,
axioms and proof-skipping targets is empty. Removing the duration cap, or replacing the tie comparison with a
comparison of the rounded values, makes the build fail.

Tests on the built binary, using exact fractions:

- `python3 tests/range_test.py velocity rattle/bazel-bin/velocity/velocity_cli`: 93,002 cases at the edges of the range
  and across it, no failures; worst duration 0.88 units of `2⁻⁵²` from the exact optimum.
- `tests/check.py velocity … --strict` on the 81,079 cases of `tests/cases.py velocity`: no failures; worst 0.92.
- `python3 tests/range_test.py edges velocity rattle/bazel-bin/velocity/velocity_cli`: seven edge cases.

The comparison with Ruckig over this range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md).

## History: verification of the earlier range

These runs were of the earlier code (limits and velocities up to `1e6`, durations up to `1e13`).

For the optimality proof, `bazel build //velocity/...` checked the theorem and verdict
in Docker. All 81,079 results matched the safety-proof binary byte for byte
and passed `tests/check.py velocity … --strict` (worst 0.92 ulp). All 20,297 fastest
times also met the tighter bound above using exact fractions. Run
`python3 tests/range_test.py edges velocity rattle/bazel-bin/velocity/velocity_cli`
from the project root in the Rattle container for the seven edge cases.

### Safety proof of the earlier range

`bazel build //...` passed on Modal in job `rattle-prove-20261220-053050`,
including the `velocity` theorem and verdict. The built sources match the
local crate. The build declares no axioms or modules exempt from proof.
Four prove jobs were used in total, one earlier RWTH attempt and three Modal
jobs. The successful log is in `build/out-4/out/prove.log`.

A fresh Docker generation matched all 81,079 staged cases. A separate
arithmetic check of the formulas on those cases passed the safety-proof bounds
with a maximum endpoint error of `3.4924596548080444e-10`.

The strict check then passed. `jobs/prove_job.sh` now collects the binary from
Bazel's `up-to-date` lines, because the macro's rule is not of kind
`rattle_binary`. Job `rattle-prove-20261220-054316` on Modal proved and built the
crate again, then ran all 81,079 cases. `tests/check.py --strict` passed every
guarantee, including the then-unproved optimality-proof items. The worst case was 0.92 ulp from
the exact optimal time. Six cases first failed the bound on the duration: their `T*` is below
the smallest `f64`, so the spec gained an underflow term. Binary sha256:
`c0d8e7424e263c238a6b5f3ea1a315f9fd537f812801bf23700dfe980304dd16`.
