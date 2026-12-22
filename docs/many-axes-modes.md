# Many-axis modes: reference checker and Ruckig comparison

The reference for [`spec/many-axes-modes.md`](../spec/many-axes-modes.md),
[`spec/limits-and-durations.md`](../spec/limits-and-durations.md) and
[`spec/library-and-online-loop.md`](../spec/library-and-online-loop.md) is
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
  envelope contacts as quartic, quadratic and square-root candidates), and
  acceleration- and jerk-limited velocity control.  A jerk-limited position
  axis whose settled-speed directional condition fails gets the strict upper
  bound on its duration from the acceleration-removal time (the bounded
  within-limit set of the updated limits spec), and uses the envelope
  contacts inside that bound.
- **Expected duration.** For the synchronized group, the least element of the
  finite candidate set (each axis's `T*` and feasible-set boundary times, plus
  the Phase scalar problem when it applies) that is feasible for every axis.
  A `None` axis contributes its own `T*`; the overall duration is the largest
  enabled-axis duration, or zero when no axis is enabled.
- **Phase synchronization (updated definition).** Exact collinearity over the
  rationals of `(D, v0, vf, af)` in position control (or `(v0, vf, af)` in
  velocity control), plus `a0 = u alpha0` only for axes with finite `j_max`
  (`a0` is ignored when `j_max = +inf`).  Scalar limits `V, A, J`, zero-`u`
  axes, straight-line consistency of position, velocity and acceleration
  samples, and fallback to `Time` when the axes are not collinear, the scalar
  problem has no motion, or its feasible set shares no duration with the
  `Time` group.  The bounded scalar Phase set is kept as `Phase` when there
  is no conflicting requirement, and falls back when it shares no duration.
- **Continuation and errors (updated targets).** An axis whose exact planned
  motion ends at `T_i < T` continues from its exact target state at constant
  acceleration `af_i` (`0` when `j_max = +inf`), with `T_i = T_S` for group
  axes.  The velocity check at `T` uses `vf` or `vf + af (T - T_i)`, outside
  `±(1 + 1e-12) v_max` giving `ErrorSynchronizationCalculation`.  An axis at
  rest at its target (`v0 = vf = af = 0`, `a0 = 0` for finite `j_max`, and
  `D = 0` in position control) must stay there at every sample.
- **Validation and ranges (updated).** Enabled velocity control accepts
  `|v0|, |vf| <= 1e6`, and its `p0` has no range bound beyond finiteness.
  Disabled axes validate finite `p0, v0, a0`, `|v0|, |a0| <= 1e6`, and
  `|p0| <= 1e9` in position control (no `p0` bound in velocity control);
  their targets and limits are ignored and not validated.  Other input
  checks (positive limits, position ranges, target/current limits, ignored
  fields, `af = 0` at infinite jerk, `T > 1e13`, lowest invalid axis, `n = 0`
  and mismatched array lengths) are kept.
- **Result format.** A result line is

      id code duration reported [3*n states at T] [extra m (t 3*n states)*]

  where `reported` is `none`, `scalar`, `fallback`, `axis=k` (zero-based
  lowest invalid axis), or `-`.  Extra samples are checked for limits,
  exact-target continuation, disabled-axis formulas, rest-at-target and the
  Phase straight line.

The checker uses `REL_TOL = 1000 * 2^-52` on duration and a relative/absolute
`1e-8` endpoint tolerance (both taken from the existing one-axis checkers).
The spec still does not give numeric values for `ε, η, β_line`.

The updated spec settled the earlier continuation-value ambiguity: the
continuation is now explicitly from the exact target state with `vf, af`, not
the last computed phase value.  It also settled the earlier scalar
directional-condition ambiguity by defining the nonempty bounded set and the
fallback when it shares no duration; the open question of an exact candidate
set without directional conditions remains in the spec.  The reference
implements the bounded set through the strict acceleration-removal bound and
the existing envelope contacts, and unit-tests both a bounded scalar Phase
that stays `Phase` (`T = 0.25 s`) and one that falls back to `Time`.

## Generated cases and tests

```sh
docker compose run --rm -T py python tests/modes.py
docker compose run --rm -T py python tests/modes.py cases > build/cases_modes.txt
docker compose run --rm -T ruckig < build/cases_modes.txt > build/ruckig_modes.txt
docker compose run --rm -T py python tests/modes.py check build/cases_modes.txt build/ruckig_modes.txt --allow-unreported
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_modes_checker.py'
```

`tests/modes.py cases` emits 184 cases runnable by the Ruckig harness (one
global control interface and synchronization mode, with per-axis enabled
flags).  They cover the updated spec's case table (blocked examples, 2–8 rest
axes, random Time cases, the Phase example, collinear negative/zero `u`,
1-ulp fallback, scalar no-motion fallback, bounded scalar fallback, TimeIfNecessary
mixed axes, `None` moving targets, synchronization errors, disabled axes and
the new disabled ranges, all-disabled, rest-at-target, velocity range and
large `p0` cases, permutation, and error rows) plus seeded random Time,
position-state, velocity-state, acceleration-limited velocity, collinear
Phase and velocity-control Phase cases.  Eleven further override cases
(per-axis control/synchronization mixing, including a Time axis with a Phase
group, a Time axis with a longer None axis, and the bounded scalar Phase
cases) are checked by the reference only: the multi-DoF Ruckig input used by
the harness takes one control interface and one synchronization mode for all
axes.  The unit tests pass (26 tests) and all 195 generated cases pass the
reference's own valid-result lines.

For a cross-check of the exact reference, 80 of the existing
`tests/sync.py` generated cases (rest and arbitrary states, 2–6 axes) match
`sync.t_sync` to within `1e-9` relative; the differences are zero in binary64
prints of both.

## Ruckig oracle: 184 cases, 170 agree, 14 disagree

The harness now has a `modes` kind that feeds one `DynamicDOFs` position- or
velocity-control input with `Synchronization::Time`, `TimeIfNecessary`,
`Phase` or `None`, the enabled mask, and samples at the final duration and
half of it.  Ruckig has no report field for the Phase mode used, so its
output prints `unreported` and the check is run with `--allow-unreported`.

All 60 random `Time` cases, all 25 acceleration-limited position cases, all
25 jerk-limited velocity cases, all 10 acceleration-limited velocity cases,
the blocked examples, rest-to-rest 2–8 axes, permutation cases, one-axis
cases, collinear negative/zero Phase cases, velocity-control collinear Phase
cases, the corrected infinite-jerk `a0`-ignored Phase case, the rest-at-target
case, the large velocity-state case, the disabled velocity-control large-`p0`
case, and the non-override edge cases agree with the expected duration and
states.  The 14 disagreements are:

| Case(s) | Ruckig | Spec reference | Why |
|---|---|---|---|
| `phase_example_phase`, `collinear_rest_one_ulp`, `phase_cross_limits_b` | `10.1`, `10.1`, `8.9442719` (the time-synchronized durations) | `12`, `12`, `9` | When the straight-line Phase problem is slower than Time, Ruckig returns the Time result and its midpoint states are not on the straight line (for the Phase example, axis 1 has velocity `1.3521296` while axis 0 has `1`, and acceleration on the second axis differs).  When the scalar and Time durations coincide, Ruckig's output is on the straight line. |
| `time_if_necessary_mixed` | `T = 3.1748021`, moving Time axis final `p = 0.2, v = 0.5` (target) | same `T`, final continuation `p = 0.5565200, v = 0.5` | With a rest target (None, own `T* = 3.1748021`) and a moving target (Time alone, `T_S = 2.4617621`), the spec ends the moving axis at `T_S` and continues it from its exact target at constant velocity to `T`.  Ruckig time-synchronizes the moving axis to the longest rest axis, giving it duration `T` instead.  Its midpoint state equals the global-`Time` result, while the `None`-mode result matches the spec's continuation. |
| `none_sync_error` | success, `T = 12`, axis 0 ends `p = 25.7198875, v = 7.1020965, a = 1` | `ErrorSynchronizationCalculation` | The shorter None axis ends with `vf = 0, af = 1` and a longer None axis makes `T - T_0 > 1`; its exact-target continuation velocity `7.102 > (1 + 1e-12) * 1` leaves the velocity limit.  Ruckig plans the continuation without checking that limit.  This is the open question in the spec about a `None` velocity-limit violation. |
| `disabled_nonsense`, `all_disabled`, `disabled_with_a0_nonzero_time` | `-100` (`ErrorInvalidInput`) | success; limits and target of a disabled axis ignored | Each has a disabled axis with negative `v_max`.  Probes show Ruckig accepts disabled axes with `a_max = 0` or `j_max = 0`, and matches the constant-acceleration formula at samples when the disabled limits are positive; it still rejects negative `max_velocity` on a disabled axis, while the spec says all its limits are ignored and not validated. |
| `disabled_v0_too_large`, `disabled_a0_too_large`, `disabled_position_p0_too_large` | success (Ruckig ignores disabled-axis state ranges) | `ErrorInvalidInput`, naming the disabled axis | The updated spec adds disabled ranges `|v0|, |a0| <= 1e6`, and `|p0| <= 1e9` in position control; Ruckig accepts `v0 = 2e6`, `a0 = 2e6`, and `p0 = 2e9` on a disabled axis.  Ruckig agrees on the accepted large velocity-control `p0`. |
| `all_disabled_valid` | success `T = 0`, states `(0, 0, 0)` | `T = 0`, states `(p0, v0, a0)` | Ruckig returns zero states for disabled axes at zero duration instead of the current state required by the disabled-axis formula (at `T = 0`: `p0, v0, a0`).  At positive duration disabled-axis state matches the formula. |
| `invalid_target_af_inf_jerk` | success, `T = 2`, final acceleration `1` | `ErrorInvalidInput` | The library spec requires `af = 0` when `j_max = +inf` (acceleration is not part of the state); Ruckig accepts a nonzero target acceleration with infinite jerk and uses it. |
| `invalid_velocity_range` | success, `T = 2000001` | `ErrorInvalidInput` | `|v0| = 2e6` exceeds the updated supported velocity range `<= 1e6`; Ruckig does not implement this project's supported range.  The old `v0 = 3000` case is now inside the range and agrees. |

The per-axis override cases with a `Time` + longer `None` synchronization
error and mixed control interfaces were not sent to Ruckig: they cannot be
expressed as one multi-DoF input with a single global synchronization mode.
The reference finds `ErrorSynchronizationCalculation` for the former and
`fallback` -> `Time` for mixed Phase interfaces.  The previous
`invalid_settled_speed` disagreement was withdrawn after the limits spec was
fixed: that state has no within-limit motion and now recovers under
limits-and-durations, while the reference does not implement recovery.

## Spec ambiguities and issues (not changed)

The checker follows the current spec text; the following points remain after
rechecking the list against the updated specs.

1. **No numeric `ε, η, β_line`.** Guarantee 2/4 say they must be stated in
   the contract and proved, but the many-axes spec still gives no numbers.
   The checker uses the existing `tests/sync.py` relative tolerance
   `1000·2⁻⁵²` and a `1e-8` relative/absolute endpoint and straight-line
   tolerance.
2. **The 1-ulp collinearity case row is still inconsistent with the
   definition.** With the updated tuple, `(D, v0, vf, af)` plus `a0` for
   finite `j_max`, if only `D_i` is nonzero (rest-to-rest axes), changing one
   `D_i` by 1 ulp still gives exact collinearity with a rescaled `u_i`:
   `(10, 0, 0, 0)` and `(nextafter(10), 0, 0, 0)` satisfy
   `tuple_i = u_i * scalar` over the reals.  The checker includes both this
   (still `scalar`) case and a moving case where changing `v0` by 1 ulp
   really breaks collinearity and gives `fallback`.
3. **Phase in velocity control still leaves `d` undefined.** The updated
   definition omits `D_i` and `d` from the collinearity relation in velocity
   control, but still writes the scalar motion from `(0, σ0)` to `(d, σf)`.
   That displacement can only be the scalar integral of the velocity profile;
   the reference treats it as derived and validates the line relation from
   sampled positions, not as an input target.
4. **Exact candidate set without directional conditions remains open.** The
   updated spec defines the nonempty bounded scalar set and its fallback, and
   no longer equates a failed directional condition with no motion at any
   duration.  The spec's own open question still says the candidate set
   without directional conditions is unknown; the reference uses the strict
   acceleration-removal duration bound and envelope contacts inside it for
   the tested bounded cases.  For a general bounded set this is not proved to
   enumerate every boundary.
5. **Missing reporting format and error precedence.** The spec still says
   the trajectory must report which Phase mode was used, but no result field
   or error-name format is defined.  The checker defines `reported` tokens as
   above and uses zero-based `axis=k`; error-table precedence among multiple
   errors remains unstated.  The updated `validate_input` rule and field order
   is deterministic and is followed where the reference validates.
6. **Zero vector `u` and Phase duration.** The spec still says if `u = 0`
   nothing moves, but does not define its scalar feasible set or optimal
   duration.  The checker treats it as feasible at every duration with
   `T* = 0`, so Time axes determine `T` and zero-Phase-only input gives
   `T = 0`.
7. **Unimplemented parts of the referenced specs.** Limits per direction
   (`v_min, a_min`), effective limits with `τ`, `t_min`, `Discrete`,
   recovery from no within-limit motion (now the only recovery case, and the
   earlier settled-speed case now falls under it), kept rests and replanning
   from a stored state are not implemented by this stateless direct-planning
   reference.  The updated spec added cases for stored-state Phase replanning,
   group rest durations, timing settings and recovery; those are not covered
   by `tests/modes.py`.
8. **`T > 1e13` row.** The checker implements and unit-tests the error path
   (by lowering the bound in the test), but none of the generated valid
   inputs within the supported ranges reaches `1e13` s; whether that error row
   is reachable under the supported range is still unclear.
9. **Disabled-axis limits.** The updated spec validates disabled current-state
   ranges but still says disabled target and limits are ignored and not
   validated; Ruckig validates negative `max_velocity` on a disabled axis and
   does not validate the new disabled state ranges.  The reference follows
   the spec.
