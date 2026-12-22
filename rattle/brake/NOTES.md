# Brake

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, state within the limits, `|a| ≤ (1 + 1e-12) a_max`, `|v| ≤ (1 + 1e-12) v_max`,
> `T ≤ T_stop < 1e13`, `|v_end| < 1e-8`, `|a_end| < 1e-8`, and duration bound
> `8·2⁻⁵²·T_opt + 4·2⁻¹⁰⁷⁴`; invalid input returns the empty profile. The linked spec now states the target
> range (limits `[1e-6, 1e9)`, duration at most `7e3 s`, errors otherwise) and relative/ulp bounds; this binary
> does not yet implement them.

## What is implemented

`rattle/brake/` implements the earlier range and bounds of the one-axis jerk-limited emergency braking spec from `spec/brake-1dof.md` as a verified Rattle binary crate:

- `src/motion.rt` defines the verified `Profile` record (`d1, j1, d2, j2, d3, j3, d4, j4`), `empty`, `check_range`, and `stop(v0, a0, v_max, a_max, j) -> Profile`. The three-phase envelope uses FMA residuals to preserve the sign and area near the switch between envelopes. The fourth phase has zero duration.
  When `|v| < 1e-240` and `|a| < 1e-120`, the code scales acceleration up by `2^650` and velocity by `2^1300` exactly. Scaling the ramp times back down by `2^-650` can round in the subnormal range. The factor `TIME_SCALE = 1 - 8 * 2^-53` keeps the sum of the rounded durations at or below `T_stop`.
- `src/main.rt`: Rust CLI wrapper reading `id brake v0 a0 a_max j v_max` lines (skipping blank and `#` lines), invoking `motion::stop`, computing `v_end, a_end` with the prescribed unfused binary64 operations (`next_a = a + jerk * d`, `next_v = v + (a + next_a) * (d * 0.5)`), and printing 17 significant digits (`{:.16e}`).
- `specs/Lib.antt` defines the safety-proof predicates over exact rational values and the optimality-proof contract `Optimal` over Dedekind reals. `specs/Motion.antt` defines a real stop and the least stop time.

## Contracts (as stated in the code)

- `empty() -> Profile` (`#[total]`):
  - `ensures { specs.Empty result }` (all eight fields are `+0.0`).
- `check_range(v0, a0, v_max, a_max, j) -> bool` (`#[total]`):
  - `ensures valid { specs.Inputs v0 a0 v_max a_max j → result ≡ true }`
  - `ensures bounded { result ≡ true → specs.Bounded v0 a0 v_max a_max j }`
- `stop(v0, a0, v_max, a_max, j) -> Profile` (`#[total]`):
  - `ensures safe { specs.Finite result }`
  - `ensures within_limits { specs.Inputs v0 a0 v_max a_max j → specs.WithinLimits v0 a0 v_max a_max j result }`
  - `ensures sensible_duration { specs.Inputs v0 a0 v_max a_max j → specs.Duration v0 a0 v_max a_max j result }`
  - `ensures reaches_rest { specs.Inputs v0 a0 v_max a_max j → specs.Rest v0 a0 result }`
  - `ensures optimal { specs.Inputs v0 a0 v_max a_max j → specs.Optimal v0 a0 v_max a_max j result }`

The safety-proof limit, duration, endpoint, and interior velocity extremum comparisons in `specs/Lib.antt` are stated over exact rationals (`ℚ`) using the exact values denoted by the binary64 inputs and returned fields:
- `Inputs`: finite inputs, `1e-6 ≤ v_max, a_max, j ≤ 1e6` (binary64 literals), `|v0| ≤ v_max`, `|a0| ≤ a_max`, and `a0² ≤ 2 j (v_max - |v0|)`.
- `WithinLimits`: for each of the four phases, `|ji| ≤ j`, endpoint accelerations within `±(1 + 1e-12) a_max`, endpoint velocities within `±(1 + 1e-12) v_max`, and any interior acceleration zero `turn = -a_i / ji ∈ (0, di)` has velocity within `±(1 + 1e-12) v_max`.
- `Duration`: `d1, d2, d3, d4 ≥ 0`, `d1 + d2 + d3 + d4 ≤ v_max / a_max + 2 a_max / j < 1e13`, and at `v0 = a0 = 0` all four durations are `0`.
- `Rest`: after all four phases, `|v_end| < 1e-8` and `|a_end| < 1e-8`.

## Optimality proof

For every valid input, `Optimal` supplies one real time `T_opt` with three properties.

- `Motion.IsLeast` gives a real stop of that duration and a lower bound on every admissible stop. In `proofs/Motion.antt`, integrating the jerk and acceleration envelopes bounds the velocity change of any competitor. The attaining envelope respects the velocity limit by the input headroom inequality.
- `T_opt ≤ T_stop` follows from the same envelope formula, including the zero-time case at rest.
- `Accurate` compares the exact sum of the four returned durations to that same optimum. The absolute error is at most `8 · 2⁻⁵² T_opt + 4 · 2⁻¹⁰⁷⁴`.

The proof follows the computations in `stop`. `Scale` proves that scaling near rest is exact and gives a lower bound on the magnitude of the two products together. `FloatOpt` and `Area` prove the sign decision and bound the compensated area error. When the rounded products cancel, the FMA residuals are exact. `Modes` relates the chosen peak and hold to the rounded root.

`Accuracy.scaled_time_accurate` combines these facts with the ramp and hold rounding bounds. With `s = sqrt(q)` for the exact area and acceleration cap `A`, the triangular and plateau time formulas differ by `(s − A)² / (j A)`. This controls the error when rounding crosses the cap. The resulting relative bound is `15.5 · 2⁻⁵³` before rescaling. `Bridge.optimal` proves that undoing the scale restores the original real optimum and accounts for underflow in the two returned ramps.

## Verification

Run from the repository root with the Rattle source available in `build/rattle-src`.

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //brake/...'
docker compose run --rm -T py python tests/brake.py cases --profiles > build/cases_brake.txt
docker compose run --rm -T rattle rattle/bazel-bin/brake/brake < build/cases_brake.txt > build/results_brake.txt
docker compose run --rm -T py python tests/check_profiles.py brake build/cases_brake.txt build/results_brake.txt --strict
docker compose run --rm -T rattle python3 -B tests/brake_optimality.py rattle/bazel-bin/brake/brake
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*_checker.py'
```

The build checks the theorem and verdict for `//brake:brake` and builds `//brake:brake.tests`. The crate uses no axioms or exempt modules. The checker uses rational envelope areas to compare the duration with both tolerance endpoints, including for irrational optima.

## Checker results (verified binary)

The verified binary produced byte-identical output to the safety-proof binary on all cases from `tests/brake.py cases --profiles`. The separate edge suite exercises zero and subnormal times, range endpoints, tight velocity headroom, cancellation around the switch between envelopes and a hold lost to rounding at the acceleration cap.

- Strict checker output: `brake: 20148 cases passed all profile checks`
- High-precision measurement against the exact real envelope `T_opt` over all 20,148 cases:
  - Worst time error in binary64 ulps at `T_opt`: `10.591` ulps at `b16498`
  - Worst relative error (non-tiny `T_opt > 1e-290`): `5.883 × 2^-52` at `b03124` (within the spec bound `8 × 2^-52`)
  - Worst reported `|v_end|`: `4.307e-09` at `b20103` (`< 1e-8`)
  - Worst reported `|a_end|`: `5.821e-10` at `b20120` (`< 1e-8`)
