# Many-axis modes: reference checker and Ruckig comparison

The modes that the library has are compared with Ruckig in
[the comparison](ruckig-comparison.md#the-modes-of-several-joints). This page is about an older reference for all modes.

## Removed reference

`tests/modes.py` and its checkers and tests (`tests/test_modes_checker.py`, `tests/test_modes_properties_checker.py`) are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`; they will come back with the library.

The reference for [`spec/many-axes-modes.md`](https://github.com/allwinlucious/verified-trajectories/blob/848d6b46/spec/many-axes-modes.md),
[`spec/limits-and-durations.md`](https://github.com/allwinlucious/verified-trajectories/blob/848d6b46/spec/limits-and-durations.md) and
[`spec/library-and-online-loop.md`](https://github.com/allwinlucious/verified-trajectories/blob/848d6b46/spec/library-and-online-loop.md) was
`tests/modes.py`, with unit tests in `tests/test_modes_checker.py`.  It was written
from the spec alone and uses the same envelope formulation as the
synchronized-position reference in `tests/check.py` without
importing it; 80 of that file's generated cases are cross-checked by its
tests.

## What the reference checks

All inputs are binary64 values read as exact rationals (`Fraction`).  The
reference uses rational interval arithmetic and exact Sturm root isolation;
it does not use floating-point tolerances to compute a duration.  Its own
crashes or unsupported cases are never turned into an expected result:
unexpected exceptions and explicit `ExpectedUnjudged` cases are reported as
unjudged, make `compare` return a nonzero count and make the command-line
check exit nonzero visibly.

- **Modes.** `Time`, `TimeIfNecessary` (the exact `vf = 0 and af = 0` test),
  `Phase`, `None`, disabled axes, per-axis overrides, and mixed position and
  velocity control in a `Time` group.
- **One-axis feasible sets.** Acceleration-limited position control
  (`PositionState1D` formulas, including blocked intervals), jerk-limited
  position control (the exact counterparts of `PositionJerkGeneral1D`'s
  envelope contacts as quartic, quadratic and square-root candidates, with
  the speed-cap branch on `d <= a^2`), and acceleration- and jerk-limited
  velocity control.  A jerk-limited position axis whose settled-speed
  directional condition fails gets the strict upper bound on its duration
  from the acceleration-removal time and uses the envelope contacts inside
  that bound.  No feasible contact raises `NoMotion`, which is caught only
  where the spec assigns fallback or recovery/unjudged behavior.  Candidate
  feasibility is decided exactly (polynomial sign at algebraic candidates
  for position-state, velocity-state and acceleration-limited velocity, and
  contact-interval membership for general jerk-limited position); a case
  that remains undecided is reported as `ExpectedUnjudged`, never dropped by
  a precision cutoff.
- **Current ranges (updated).** Positive limits `v_max, a_max, j_max` in
  `[1e-6, 1e9)` with `j_max = +∞` allowed; positions and velocities are any
  finite binary64 values, with exact `pf - p0` and no position, displacement
  or velocity caps; disabled axes validate only finite `p0, v0, a0`; the
  duration cap is `7e3` s (`ErrorTrajectoryDuration`, code `-101`).
- **Effective limits (implemented).** For an enabled axis with finite
  `j_max`, a current state up to `(1 + τ)` past `a_max` or (in position
  control) `v_max` is accepted and planned with `a_max' = max(a_max, |a0|)`
  and `v_max' = max(v_max, |v0|, |w|)` (with `|v0|, |w|` included only when
  at most `(1 + τ) v_max`); beyond that is `ErrorInvalidInput` until
  recovery is built.  Targets get no tolerance.  Acceleration-limited
  position control uses the raised velocity limit; velocity control ignores
  `v_max`.  No within-limit motion becomes `ExpectedUnjudged` (recovery is
  not implemented) unless the target fails its directional condition, which
  is `ErrorInvalidInput`.
- **Expected duration.** For the synchronized group, the least element of the
  finite candidate set (each axis's `T*` and feasible-set boundary times, plus
  the Phase scalar problem when it applies) that is feasible for every axis.
  A `None` axis contributes its own `T*`; the overall duration is the largest
  enabled-axis duration, or zero when no axis is enabled.
- **Phase synchronization.** Exact collinearity over the rationals of
  `(D, v0, vf, af)` in position control (or `(v0, vf, af)` in velocity
  control), plus `a0 = u alpha0` only for axes with finite `j_max`.  Scalar
  limits `V, A, J`, zero-`u` axes, straight-line consistency of position,
  velocity and acceleration samples, and fallback to `Time` when the axes
  are not collinear, the scalar problem has no motion, or its feasible set
  shares no duration with the `Time` group.  The bounded scalar Phase set is
  kept as `Phase` when there is no conflicting requirement, and falls back
  when it shares no duration.  The line check takes its scalar reference from
  the axis with the smallest tolerance divided by `|u|` (with the binary64
  spacing as tie-breaker), independent of axis order.  For velocity-control
  Phase, the scalar end position `(p - p0)/u` is also checked against the
  scalar problem's displacement range at `T_S` and its continuation to `T`.
- **Position in velocity control.** For a `None` velocity-control axis or a
  single-axis velocity-control case, the end position is integrated from the
  unique time-optimal closed-form profile.  For other velocity-control axes,
  the reported `p` is checked against the displacement range `[L, U]` at the
  axis's duration, using the no-velocity-cap position-jerk envelope, plus
  continuation after the axis's own end.  Continuation from the exact target
  state uses the integrated `p_end` for these axes.
- **Continuation and samples (updated).** An axis whose exact planned motion
  ends at `T_i < T` continues from its exact target state at constant
  acceleration `af_i` (`0` when `j_max = +inf`), with `T_i = T_S` for group
  axes.  The velocity check at `T` uses `vf` or `vf + af (T - T_i)`.
  A successful result must include `extra` samples including `t = 0` and, for
  `T > 0`, an interior sample `0 < t < T`.  `sample(0)` is checked exactly:
  `p0, v0`, and `a0` for finite `j_max` (for `j_max = +inf` its acceleration
  is bounded); disabled axes and rest-at-target axes are checked against
  their formulas.  For a position-control sample before the axis's own end,
  `p` must satisfy the reachability bounds `|p - p0| <= V t` and
  `|p - pf| <= V (T_i - t)`; extra samples are checked for limits,
  continuation, disabled-axis formulas, rest-at-target and the Phase
  straight line.
- **Tolerance.** Position tolerance follows the spec's relative/ulp-floored
  form, never absolute position: `max(1e-8, 12u |D|, 8*2^-52 V T)` for
  position control, with velocity and acceleration tolerances scaled by the
  limits and duration (`max(1e-8, ...)` floors and limit-scaled underflow
  terms).  Equality also accepts the nearest binary64 rounding of a
  non-dyadic exact expected value, but not a neighbouring ulp; a one-ulp
  shift at a binary64 target at large position is rejected.
- **Result format.** A result line is

      id code duration reported [3*n states at T] extra m (t 3*n states)*

  where `reported` is `none`, `scalar`, `fallback`, `axis=k` (zero-based
  lowest invalid axis), or `-`.  The sample list is required as above.

The checker uses `REL_TOL = 1000 * 2^-52` on duration.  The spec still does
not give numeric values for `ε, η, β_line`.

The updated spec settled the earlier continuation-value ambiguity, the
scalar directional-condition/no-motion distinction, and the `T` cap (now
`7e3` with a real tested over-cap input).  The open question of an exact
candidate set without directional conditions remains in the spec; the
reference uses the strict acceleration-removal duration bound and envelope
contacts inside it for the tested bounded cases.

## Generated cases and tests

The removed `tests/modes.py` and its tests ran:

```sh
python tests/modes.py
python tests/modes.py cases > build/cases_modes.txt
python tests/modes.py check build/cases_modes.txt build/ruckig_modes.txt --allow-unreported --strict
python -m unittest discover -s tests -p 'test_modes_checker.py'
python -m unittest discover -s tests -p 'test_modes_properties_checker.py'
```

They are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488` and come back with the library.

`tests/modes.py cases` emitted 190 cases runnable by the Ruckig harness (one
global control interface and synchronization mode, with per-axis enabled
flags).  They cover the updated spec's case table (blocked examples, 2–8 rest
axes, random Time cases, the Phase example, collinear negative/zero `u`,
1-ulp fallback, scalar no-motion fallback, bounded scalar fallback,
TimeIfNecessary mixed axes, `None` moving targets, synchronization errors,
disabled axes and large finite states, all-disabled, rest-at-target, velocity
ranges and large `p0`, `Time` group arriving at `vf = v_max`, `af = a_max`,
`j_max = 1e4` around `T = 100`, limit upper boundary, real `7e3` over-cap,
and error rows) plus seeded random Time, position-state, velocity-state,
acceleration-limited velocity, collinear Phase and velocity-control Phase
cases.  Eleven further override cases (per-axis control/synchronization
mixing, including a Time axis with a Phase group, a Time axis with a longer
None axis, and the bounded scalar Phase cases) are checked by the reference
only: the multi-DoF Ruckig input used by the harness takes one control
interface and one synchronization mode for all axes.  The unit tests pass
(40 tests), the four bulk randomised property tests pass (160 axis-duplication
cases plus 50 each for group-time lower bounds, axis permutation and unit
scaling, seeded and including tiny and huge magnitudes), and all 201 generated
cases pass the reference's own valid-result lines.

The review cases are reproduced and covered by unit tests: identical axes at
a speed-cap contact (`d <= a^2`), the current ranges and `7e3` cap, position
tolerance at `p = 10^9`, a crashing reference reported as unjudged, effective
limits at 1 ulp past a limit, velocity-control end positions, `sample(0)` and
required samples, the Time-group arriving-at-limits case, a truncated `extra`
field reported as a failed row, the narrow feasible window of two identical
axes, velocity-control Phase scalar range, interior-sample position
reachability, order-independent Phase rounding, distance/speed-scaled
tolerance, tiny durations, and tests catching removal of the TimeIfNecessary
`af` test, interior velocity limit, disabled-axis sample check, full
duration search, and motion permutation.  Unused helpers and caches were
removed.  The command line requires `--strict` to make differences fail the
run (unjudged cases already fail it visibly).

For a cross-check of the exact reference, 80 of the existing
`tests/cases.py` generated cases (rest and arbitrary states, 2–6 axes) match
`sync.t_sync` to within `1e-9` relative; the differences are zero in binary64
prints of both.

## Ruckig oracle: 190 cases, 178 agree, 12 disagree

The harness has a `modes` kind that feeds one `DynamicDOFs` position- or
velocity-control input with `Synchronization::Time`, `TimeIfNecessary`,
`Phase` or `None`, the enabled mask, and samples at `t = 0`, `T/2` and `T`.
Ruckig has no report field for the Phase mode used, so its output prints
`unreported` and the check is run with `--allow-unreported`.

All random `Time`, acceleration-limited position, jerk-limited velocity,
acceleration-limited velocity, Phase collinear, velocity-control Phase, and
non-override edge cases agree except the rows below.  The flipped cases
(`limit_2e6_valid`, `position_p0_2e9_valid`, `disp_2e4_valid`,
`velocity_v0_2e6_valid`, `disabled_v0/a0/p0` large finite states) and the new
`time_group_arriving_at_limits` case now agree.  The 12 remaining
disagreements are:

| Case(s) | Ruckig | Spec reference | Why |
|---|---|---|---|
| `phase_example_phase`, `collinear_rest_one_ulp`, `phase_cross_limits_b` | `10.1`, `10.1`, `8.9442719` (the time-synchronized durations) | `12`, `12`, `9` | When the straight-line Phase problem is slower than Time, Ruckig returns the Time result and its midpoint states are not on the straight line (for the Phase example, axis 1 has velocity `1.3521296` while axis 0 has `1`, and acceleration on the second axis differs).  When the scalar and Time durations coincide, Ruckig's output is on the straight line. |
| `time_if_necessary_mixed` | `T = 3.1748021`, moving Time axis final `p = 0.2, v = 0.5` (target) | same `T`, final continuation `p = 0.5565200, v = 0.5` | With a rest target (None, own `T* = 3.1748021`) and a moving target (Time alone, `T_S = 2.4617621`), the spec ends the moving axis at `T_S` and continues it from its exact target at constant velocity to `T`.  Ruckig time-synchronizes the moving axis to the longest rest axis, giving it duration `T` instead.  Its midpoint state equals the global-`Time` result, while the `None`-mode result matches the spec's continuation. |
| `none_sync_error` | success, `T = 12`, axis 0 ends `p = 25.7198875, v = 7.1020965, a = 1` | `ErrorSynchronizationCalculation` | The shorter None axis ends with `vf = 0, af = 1` and a longer None axis makes `T - T_0 > 1`; its exact-target continuation velocity `7.102 > (1 + 1e-12) * 1` leaves the velocity limit.  Ruckig plans the continuation without checking that limit. |
| `disabled_nonsense`, `all_disabled`, `disabled_with_a0_nonzero_time` | `-100` (`ErrorInvalidInput`) | success; limits and target of a disabled axis ignored | Each has a disabled axis with negative `v_max`.  Probes show Ruckig accepts disabled axes with `a_max = 0` or `j_max = 0`, and matches the constant-acceleration formula at samples when the disabled limits are positive; it still rejects negative `max_velocity` on a disabled axis, while the spec says all its limits are ignored and not validated. |
| `all_disabled_valid` | success `T = 0`, states `(0, 0, 0)` | `T = 0`, states `(p0, v0, a0)` | Ruckig returns zero states for disabled axes at zero duration instead of the current state required by the disabled-axis formula (at `T = 0`: `p0, v0, a0`).  At positive duration disabled-axis state matches the formula. |
| `invalid_target_af_inf_jerk` | success, `T = 2`, final acceleration `1` | `ErrorInvalidInput` | The library spec requires `af = 0` when `j_max = +inf` (acceleration is not part of the state); Ruckig accepts a nonzero target acceleration with infinite jerk and uses it. |
| `limit_upper_exclusive_invalid` | success, `T = 3.1748021` | `ErrorInvalidInput` | The current range is `[1e-6, 1e9)` with upper endpoint exclusive; Ruckig accepts `a_max = 1e9`. |
| `T_over_7e3_error` | success, `T = 10003` | `ErrorTrajectoryDuration` (`-101`) | The current duration cap is `7e3` s; Ruckig does not implement this project's duration cap. |

The per-axis override cases with a `Time` + longer `None` synchronization
error and mixed control interfaces were not sent to Ruckig: they cannot be
expressed as one multi-DoF input with a single global synchronization mode.
The reference finds `ErrorSynchronizationCalculation` for the former and
`fallback` -> `Time` for mixed Phase interfaces.  The previous
`invalid_settled_speed` disagreement was withdrawn after the limits spec was
fixed: that state has no within-limit motion and is now an unjudged recovery
case in this reference, not an expected `-100`.

## Spec ambiguities and issues (not changed)

The checker follows the current spec text; the following points remain after
rechecking the list against the updated specs.

1. **No numeric `ε, η, β_line`.** Guarantee 2/4 say they must be stated in
   the contract and proved, but the many-axes spec still gives no numbers.
   The checker uses the existing `tests/common.py` relative duration tolerance
   `1000·2⁻⁵²` and the spec-derived relative/ulp-floored endpoint tolerance
   described above (with a `1e-8` floor).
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
   spec defines the nonempty bounded scalar set and its fallback, and no
   longer equates a failed directional condition with no motion at any
   duration.  The spec's own open question still says the candidate set
   without directional conditions is unknown; the reference uses the strict
   acceleration-removal duration bound and envelope contacts inside it for
   the tested bounded cases.  For a general bounded set this is not proved to
   enumerate every boundary.
5. **Missing reporting format and error precedence.** The spec still says
   the trajectory must report which Phase mode was used, but no result field
   or error-name format is defined.  The checker defines `reported` tokens as
   above and uses zero-based `axis=k`; error-table precedence among multiple
   errors remains unstated.
6. **Zero vector `u` and Phase duration.** The spec still says if `u = 0`
   nothing moves, but does not define its scalar feasible set or optimal
   duration.  The checker treats it as feasible at every duration with
   `T* = 0`, so Time axes determine `T` and zero-Phase-only input gives
   `T = 0`.
7. **Unimplemented parts of the referenced specs.** Asymmetric per-direction
   limits (`v_min, a_min`), recovery from no within-limit motion, `t_min`,
   `Discrete`, kept rests and replanning from a stored state are not
   implemented by this stateless direct-planning reference.  A case that
   needs recovery is reported unjudged (and fails the run visibly), not
   silently given an expected error.  The updated spec's cases for
   stored-state Phase replanning, group rest durations, timing settings and
   recovery were not covered by `tests/modes.py` (removed, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`).
8. **Disabled-axis limits.** The updated spec validates disabled current
   states only for finiteness but still says disabled target and limits are
   ignored and not validated; Ruckig validates negative `max_velocity` on a
   disabled axis.  The reference follows the spec.
