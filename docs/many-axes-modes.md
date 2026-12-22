# Many-axis modes: reference checker and Ruckig comparison

The reference for [`spec/many-axes-modes.md`](../spec/many-axes-modes.md) is
[`tests/modes.py`](../tests/modes.py), with unit tests in
[`tests/test_modes_checker.py`](../tests/test_modes_checker.py).  It is built
from the spec alone and extends the synchronized-position reference in
[`tests/sync.py`](../tests/sync.py).

## What the reference checks

All inputs are binary64 values read as exact rationals (`Fraction`).  The
reference uses rational interval arithmetic and exact Sturm root isolation;
it does not use floating-point tolerances to compute a duration.

- **Modes.** `Time`, `TimeIfNecessary` (the exact `vf = 0 and af = 0` test),
  `Phase`, `None`, disabled axes, per-axis overrides, and mixed position and
  velocity control in a `Time` group.
- **One-axis feasible sets.** Acceleration-limited position control
  (`PositionState1D` formulas, including blocked intervals), jerk-limited
  position control (the exact counterparts of `PositionJerkGeneral1D`'s
  envelope contacts as quartic, quadratic and square-root candidates),
  acceleration- and jerk-limited velocity control, and continued
  constant-acceleration motion of disabled axes.
- **Expected duration.** For the synchronized group, the least element of the
  finite candidate set (each axis's `T*` and feasible-set boundary times, plus
  the Phase scalar problem when it applies) that is feasible for every axis.
  A `None` axis contributes its own `T*`; the overall duration is the largest
  enabled-axis duration, or zero when no axis is enabled.
- **Phase synchronization.** Exact collinearity over the rationals of
  `(D, v0, a0, vf, af)` (or `(v0, a0, vf, af)` in velocity control), scalar
  limits `V, A, J`, fallback reporting, zero-`u` axes, and straight-line
  consistency of position, velocity and acceleration samples.
- **Continuation and errors.** A Time/Phase/None axis whose own motion ends at
  `T_i < T` continues at constant acceleration; its velocity at `T` is tested
  against `±(1 + 1e-12) v_max` (`ErrorSynchronizationCalculation`).  The
  reference also validates inputs (constant ignored fields, positive limits,
  supported ranges, target/current directional conditions), names the lowest
  invalid axis, and checks `T > 1e13` (`ErrorTrajectoryDuration`).
  `n = 0` and malformed array lengths give `ErrorInvalidInput`.
- **Result format.** A result line is

      id code duration reported [3*n states at T] [extra m (t 3*n states)*]

  where `reported` is `none`, `scalar`, `fallback`, `axis=k` (zero-based
  lowest invalid axis), or `-`.  The optional `extra` samples are checked for
  limits, continuation, disabled-axis formulas and the Phase straight line.
  The checker rejects wrong codes, durations, endpoints, continuations,
  disabled trajectories, straight-line samples, reported modes, malformed or
  missing results, and error results that carry state fields.

The checker uses `REL_TOL = 1000 * 2^-52` on duration and a relative/absolute
`1e-8` endpoint tolerance (both taken from the existing one-axis checkers).
The spec does not state numeric values for `ε, η, β_line`; see the
ambiguities below.

## Generated cases and tests

```sh
docker compose run --rm -T py python tests/modes.py
docker compose run --rm -T py python tests/modes.py cases > build/cases_modes.txt
docker compose run --rm -T ruckig < build/cases_modes.txt > build/ruckig_modes.txt
docker compose run --rm -T py python tests/modes.py check build/cases_modes.txt build/ruckig_modes.txt --allow-unreported
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_modes_checker.py'
```

`tests/modes.py cases` emits 178 cases runnable by the Ruckig harness (one
global control interface and synchronization mode, with per-axis enabled
flags).  They cover the spec's case table (blocked examples, 2–8 rest axes,
random Time cases, the Phase example, collinear negative/zero `u`, 1-ulp
fallback, scalar no-motion fallback, TimeIfNecessary mixed axes, `None`
moving targets, synchronization errors, disabled axes, all-disabled,
permutation, and error rows) plus seeded random Time, position-state,
velocity-state, acceleration-limited velocity, collinear Phase and
velocity-control Phase cases.  Nine further override cases (per-axis
control/synchronization mixing, including a Time axis with a Phase group and
a Time axis with a longer None axis) are checked by the reference only:
the multi-DoF Ruckig input used by the harness takes one control interface and
one synchronization mode for all axes.  The unit tests pass (23 tests) and
all 187 generated cases pass the reference's own valid-result lines.

For a cross-check of the exact reference, 80 of the existing
`tests/sync.py` generated cases (rest and arbitrary states, 2–6 axes) match
`sync.t_sync` to within `1e-9` relative; the differences are zero in binary64
prints of both.

## Ruckig oracle: 178 cases, 166 agree, 12 disagree

The harness now has a `modes` kind that feeds one `DynamicDOFs` position- or
velocity-control input with `Synchronization::Time`, `TimeIfNecessary`,
`Phase` or `None`, the enabled mask, and samples at the final duration and
half of it.  Ruckig has no report field for the Phase mode used, so its
output prints `unreported` and the check is run with `--allow-unreported`.

All 60 random `Time` cases, all 25 acceleration-limited position cases, all
25 jerk-limited velocity cases, all 10 acceleration-limited velocity cases,
the blocked examples, rest-to-rest 2–8 axes, permutation cases, one-axis
cases, collinear negative/zero Phase cases, velocity-control collinear Phase
cases, and the non-override edge cases agree with the expected duration and
states.  The 12 disagreements are:

| Case(s) | Ruckig | Spec reference | Why |
|---|---|---|---|
| `phase_example_phase`, `collinear_rest_one_ulp`, `phase_cross_limits_b` | `10.1`, `10.1`, `8.9442719` (the time-synchronized durations) | `12`, `12`, `9` | When the straight-line Phase problem is slower than Time, Ruckig returns the Time result and its midpoint states are not on the straight line (for the Phase example, axis 1 has velocity `1.3521296` while axis 0 has `1`, and acceleration on the second axis differs).  When the scalar and Time durations coincide, Ruckig's output is on the straight line. |
| `time_if_necessary_mixed` | `T = 3.1748021`, moving Time axis final `p = 0.2, v = 0.5` (target) | same `T`, final continuation `p = 0.5565200, v = 0.5` | With a rest target (None, own `T* = 3.1748021`) and a moving target (Time alone, `T_S = 2.4617621`), the spec ends the moving axis at `T_S` and continues it at constant velocity to `T`.  Ruckig time-synchronizes the moving axis to the longest rest axis, giving it duration `T` instead.  Its midpoint state equals the global-`Time` result, while the `None`-mode result matches the spec's continuation.  The other two TimeIfNecessary cases (`time_if_necessary_rest_faster`, `time_if_necessary_all_rest`) agree because their overall duration coincides with the moving group or all axes rest. |
| `none_sync_error` | success, `T = 12`, axis 0 ends `p = 25.7198875, v = 7.1020965, a = 1` | `ErrorSynchronizationCalculation` | The shorter None axis ends with `vf = 0, af = 1` and a longer None axis makes `T - T_0 > 1`; its continuation velocity `7.102 > (1 + 1e-12) * 1` leaves the velocity limit.  Ruckig plans the continuation without checking that limit.  This is the open question in the spec about a `None` velocity-limit violation. |
| `disabled_nonsense`, `all_disabled`, `disabled_with_a0_nonzero_time` | `-100` (`ErrorInvalidInput`) | success; limits and target of a disabled axis ignored | Each has a disabled axis with negative `v_max`.  Probes show Ruckig accepts disabled axes with `a_max = 0` or `j_max = 0`, and matches the constant-acceleration formula at non-final and final samples when the disabled limits are positive; it still rejects negative `max_velocity` on a disabled axis, while the spec says all its limits are ignored and not validated. |
| `all_disabled_valid` | success `T = 0`, states `(0, 0, 0)` | `T = 0`, states `(p0, v0, a0)` | Ruckig returns zero states for disabled axes at zero duration instead of the current state required by the disabled-axis formula (at `T = 0`: `p0, v0, a0`).  At positive duration disabled-axis state matches the formula. |
| `invalid_target_af_inf_jerk` | success, `T = 2`, final acceleration `1` | `ErrorInvalidInput` | The library spec requires `af = 0` when `j_max = +∞` (acceleration is not part of the state); Ruckig accepts a nonzero target acceleration with infinite jerk and uses it. |
| `invalid_settled_speed` | success, `T = 4.6400533` | `ErrorInvalidInput` | With `v0 = 0.4, a0 = 1, j_max = 1, v_max = 0.5`, the settled speed `v0 + a0|a0|/(2 j_max) = 0.9` is outside the velocity limit; the spec's current-state validity condition rejects it.  Ruckig plans a motion anyway (it cannot stay within `±0.5` while removing `a0`), so it does not enforce this directional current-state rule.  Limits-and-durations recovery, which the many-axes spec mentions for a failing current-state condition, is not implemented in this reference. |
| `invalid_velocity_range` | success, `T = 3001` | `ErrorInvalidInput` | `|v0| = 3000` is outside the library's supported range `[-2000, 2000]`; Ruckig does not implement this project's supported range. |

The per-axis override cases with a `Time` + longer `None` synchronization
error and mixed control interfaces were not sent to Ruckig: they cannot be
expressed as one multi-DoF input with a single global synchronization mode.
The reference finds `ErrorSynchronizationCalculation` for the former and
`fallback` -> `Time` for mixed Phase interfaces.

## Spec ambiguities and issues (not changed)

The checker follows the spec text; the following points were observed while
implementing it and are listed rather than silently resolved in
[`spec/many-axes-modes.md`](../spec/many-axes-modes.md).

1. **No numeric `ε, η, β_line`.** Guarantee 2/4 say they must be stated in
   the contract and proved, but the many-axes spec gives no numbers.  The
   checker uses the existing `tests/sync.py` relative tolerance
   `1000·2⁻⁵²` and a `1e-8` relative/absolute endpoint and straight-line
   tolerance.
2. **The 1-ulp collinearity case row is inconsistent with the definition.**
   Collinearity is defined with an arbitrary scaling vector `u`.  If only
   `D_i` is nonzero (rest-to-rest axes), changing one `D_i` by 1 ulp still
   gives exact collinearity with a rescaled `u_i`; the tuple `(10, 0, 0, 0, 0)`
   and `(nextafter(10), 0, 0, 0, 0)` satisfy `tuple_i = u_i * scalar` over the
   reals.  The checker includes both this (still `scalar`) case and a moving
   case where changing `v0` by 1 ulp really breaks collinearity and gives
   `fallback`.
3. **Phase in velocity control leaves `δ` undefined.** The scalar tuple
   omits `D` and `δ`, yet the scalar motion is written from
   `(0, σ0, α0)` to `(δ, σf, αf)`.  Here `δ` can only be the scalar position
   displacement produced by integrating the velocity profile; the reference
   treats it as derived and validates the line relation from sampled
   positions, not as an input target.
4. **"Scalar problem has no motion at any duration" is not the same as
   failing scalar directional conditions.** The spec attributes the second
   fallback case to the combined scalar directional conditions.  A failing
   directional condition does not prove there is no motion for some
   displacement: for example a position-control scalar with
   `σ0 = 0.5, α0 = 2, σf = 1, αf = 2, V = 1.5, A = 2, J = 1` has
   `w0 = 2.5 > V`, but the constant-acceleration motion over `0.25 s` with
   `δ = 0.1875` is within all limits.  Deciding existence without the
   directional conditions is the spec's own open question; the reference
   treats scalar directional failure as the intended no-motion fallback.
5. **Missing reporting format and error precedence.** The spec says the
   trajectory must report which Phase mode was used, but no result field or
   error-name format is defined.  The checker defines `reported` tokens as
   above and uses zero-based `axis=k`.  The error table does not state
   precedence among multiple errors (for example invalid input and a
   synchronization error, or synchronization error and `T > 1e13`); the
   reference checks input validity first (lowest axis), then no common
   duration, then continuation limits, then the duration bound.
6. **Continuation test values.** "The test is exact" uses `v_end, a_end` of
   the computed motion, while the motion only reaches target to tolerance
   `E_v, E_p`; the checker uses target `vf, af` and the reference `T_i`.
   This could flip only at an exact tolerance boundary.
7. **Zero vector `u` and Phase duration.** The spec says if `u = 0` nothing
   moves, but does not define its scalar feasible set or optimal duration.
   The checker treats it as feasible at every duration with `T* = 0`, so
   Time axes determine `T` and zero-Phase-only input gives `T = 0`.
8. **Unimplemented parts of the referenced specs.** Limits per direction
   (`v_min, a_min`), effective limits with `τ`, and recovery from a current
   state outside the limits come from `limits-and-durations.md`; the
   reference implements symmetric limits and the base validity table only,
   rejecting directional failures that would recover under that extension.
9. **`T > 1e13` row.** The checker implements and unit-tests the error path
   (by lowering the bound in the test), but none of the generated valid
   inputs within the library's supported ranges reaches `1e13` s; the
   largest reference durations in the cases are around `4e12` s.  Whether
   that error row is reachable under the supported range is unclear.
10. **Disabled-axis negative limits.** The spec says disabled target and
    limits are neither validated nor read; Ruckig rejects a negative
    `max_velocity` even when the axis is disabled.  The reference follows
    the spec (disabled target and limits ignored).
