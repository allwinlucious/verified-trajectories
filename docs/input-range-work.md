# Accepted input range: what changes in code and proofs

The accepted input range for every solver is this repository's own specification:

- every positive velocity, acceleration and jerk limit, and the magnitude of every negative
  directional limit, is in `[L_LO, 1e9)` with `L_LO = 1e-6` retained;
- every trajectory duration is at most `7e3 s`;
- anything else is rejected with an error: inputs outside the range are `ErrorInvalidInput`, and a
  valid input whose required trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`;
- states and displacements are finite binary64 values satisfying the problem's own conditions, with
  no separate old cap (`1e6`, `2000`, `2e3`, `1e4`, `1e9` positions). A successful position move has
  `|D| ≤ v_max T* < 1e9 · 7e3 = 7e12`, and a successful velocity move has
  `|Δv| ≤ a_max T* < 7e12`; larger requests naturally fall under the duration error.

**Owner decisions now reflected in the specs.** Accuracy at large values is relative to the value and
ulp-floored, as tight as [wide-limit-bounds.md](wide-limit-bounds.md) shows is achievable; fixed
absolute decimals that binary64 cannot hold are replaced. The specs state the new relative/ulp-floored
bounds. `velocity`, `position`, `scurve` (since replaced by `position`), `brake`, `position_jerk`, `velocity_state` and `position_state` (since replaced by `velocity_state`) now implement
their new ranges and bounds, and so does `position_jerk_state` (2026-12-23). The tables and
per-crate "Bounds" notes below record the old bounds and the diagnosis that led to the replacements;
where they say "flagged for re-derivation" or list an old loose bound, the specs now use the replacement
formulas from `docs/wide-limit-bounds.md`.

The lower bounds are kept because the existing proofs need them:

- `1e-6` on a limit bounds away from zero the divisors and ratios (`Divisor`, `inv-size`, `limit_lo`,
  `sqrt(j)`, `timeBound`, `inv-bound`, `hold-denominator`). Removing it would let a positive limit be
  subnormal and would break the reciprocal and rounding estimates.
- `1e-9` on a requested duration `t_f` (where `with_duration` exists) keeps its divisor and the
  absolute rounding term (`carry`, `duration`, `low_ramp`) controlled. The old `1e13` upper bound is
  replaced by `7e3`; the new cap actually tightens the duration-accuracy bounds.
- The real-number Lean theorems need only positive limits (not the numerical lower bound) and do not
  depend on the duration cap; the cap is a solver-contract rule.

All ten solver crates now implement and prove them.

## Error bounds at a limit of 1e9

The old tolerances were sized for limits up to `1e6` and durations up to `1e13`. At `1e9` the
following become too loose in absolute physical units.

| Bound (current spec) | Old worst value (at `1e6`) | New value at `1e9` | Why it matters |
|---|---:|---:|---|
| relative limit allowance `1e-12 · limit` (acceleration/velocity cap in `Limits`, `WithinLimits`, `Checks`) | `1e-6` | **`1e-3`** in the limit's units | at `a_max = v_max = 1e9` the profile may exceed a limit by `1e-3` and still pass |
| relative feasibility margin `1e-12 · C` (`position`, `jerk-velocity`, library capacity tests) | about `2e-9 m` / `4e-9 m/s` under the old `D ≤ 2e3` and `Δv ≤ 4000` caps | **up to `6.999`** (distance in m or velocity change in m/s) | at `t = 7e3` and a ratio `R = 1` (position: `v_max = a = 1e9`; jerk-limited velocity: `a = j = 1e9`), `C = 1e9 · (7000 − 1) = 6.999e12`, so `1e-12 C = 6.999`; at a capacity boundary a solver could accept/reject inputs differing by several metres or m/s |
| position-from-any-state position allowance `max(1e-8, 3e-15 · v_max² / a_max)` | `3.0e3 m` at `v_max = 1e6, a_max = 1e-6` | **`3.0e9 m`** at `v_max = 1e9, a_max = 1e-6` | the guarantee permits a three-billion-metre miss; the old limitation is worsened by `1000²` |
| velocity-from-any-state velocity allowance `max(1e-8, 3e-15 · a_max² / j_max)` | `3.0e3 m/s` at `a_max = 1e6, j_max = 1e-6` | **`3.0e9 m/s`** at `a_max = 1e9, j_max = 1e-6` | same cancellation allowance, also `1000²` larger |
| jerk-limited moving-state position allowance `1e-9 + 1e-14 · v_max · T` | `7.0e-5 m` at `v_max = 1e6, T = 7e3` (old spec's `1e13` cap gave up to `1e8 m`) | **`0.070000001 m`** at `v_max = 1e9, T = 7e3` | coefficient is about 45 binary64 ulps of `v_max T`; still loose for a small target distance |
| brake worst-case time `T_stop = v_max/a_max + 2a_max/j` | `< 3.001e12 s` | **`< 3.001e15 s`** | no longer below the `7e3` duration cap; the duration bound alone cannot accept states, and `T_opt > 7e3` must be rejected |

The following absolute tolerances become too **tight** (not too loose) because one binary64 ulp grows
with the value:

- `1e-8` final velocity/position tolerance at scale `1e9` is `0.084` ulp (`ulp(1e9) = 1.1921e-7`);
  the old range had `ulp(1e6) = 1.164e-10`, about 86 ulps.
- `2e-9` velocity tolerance in `position_jerk_state` is `0.0168` ulp at `v = 1e9`.
- `1e-8` distance tolerance (`P_TOL`, `position-jerk`, `jerk-velocity` endpoint, `brake` rest) is
  `1.0e-5` ulp at the maximum accepted displacement `7e12` (`ulp(7e12) = 9.766e-4`); at `1e9` it is
  already `0.084` ulp. `1e-9` in the moving-state position bound is `1.0e-6` ulp at `7e12`.
- These tolerances need to become relative or be floored by a small multiple of the relevant ulp
  (or by the input magnitude), not simply kept as fixed decimals.

Duration-accuracy bounds become **tighter** thanks to the cap, not looser: at `T* = 7e3`,
`2⁻⁵¹·T* = 3.1086244689504383e-12`, `2⁻⁵²·T* = 1.5543122344752192e-12`, and
`8·2⁻⁵²·T* = 1.2434497875801753e-11` (the old `1e13` cap allowed `4.4e-3`, `2.2e-3`, and `1.8e-2`
seconds respectively). Duration-accuracy `η` terms stay as they are; endpoint underflow terms now
scale with `max(1, limit)` (review found fixed `4η`/`8η` miss subnormal durations by `10⁴`–`10⁵`).

## Per crate

### velocity

**Done.** The code and proofs cover the whole range and the new bounds; see
[the crate's notes](../rattle/velocity/NOTES.md). Two things the plan did not foresee: an accepted move's rounded
duration can land one step above `7e3`, so the code caps it, and the refusal of a long move needs the exact
rounding errors at a tie. The comparison with Ruckig over the new range is in [ruckig-comparison.md](ruckig-comparison.md).

### position

**Done (2026-12-23).** The crate implements and proves the new range, errors and bounds; see its
[notes](../rattle/position/NOTES.md). It decides `D ≤ C` exactly instead of padding the capacity. The rest of this
section is the plan that was made from the old code.

**Old domain:** `D ∈ [0, 2e3]`, `v_max, a_max ∈ [1e-6, 1e6]`, `t_f ∈ [1e-9, 1e13]`.

**Code (`rattle/position/src/motion.rt`, `main.rt`):**

- `run_case` hard-codes `0 ≤ d ≤ 2e3` and the old limits/time range and returns `None` for both
  invalid and infeasible requests. Replace with finite `D ≥ 0`, limits `[1e-6, 1e9)`,
  `t_f ∈ [1e-9, 7e3]`, and distinct error results; reject `T* > 7e3` in `fastest` and
  `t_f > 7e3` in `with_duration`.
- The arithmetic formulas handle larger values in binary64 (`D ≤ 7e12`, `D/a ≤ 7e18`), but the
  `d < 1e-20` branch threshold and the capacity/requested-division tolerances should be rechecked
  against the scale-aware tolerances below.

**Proofs:**

- `specs/Lib.antt`: `d_hi = 2000`, `l_hi = 1e6`, `t_hi = 1e13`; `Inputs`, `Duration`,
  `Feasibility` (the `1e-12` padding), `Reaches` (`1e-8`), and `Accurate` need the new domain,
  error-result predicates, and reviewed tolerances.
- `proofs/Arithmetic.antt`: `d-hi-val`, `l-hi-val`, `t-hi-val`, `distance`, `limit`, `duration`;
  `sqrt-bound` currently allows `x ≤ 2^58`, but `D/a` can reach `7e18` (above `2^58`).
- `proofs/Profiles.antt`: `limit_hi = 1e6`, `speed-quotient` `Bound x 0 2000` (now up to `7e12`),
  `tau-bounds` `v/a ∈ [2⁻⁴², 1.2e12]` (new extremes `10⁻¹⁵` and `1e15`, so lower about `2⁻⁵⁰` and
  upper `1e15`), `tau-round`, `tau-rel`, `capacity-nonneg`.
- `proofs/Fast.antt` and `FastGoals.antt`: `Bound d 0 2000`; `distance-ratio` bounds
  `[2⁻⁸⁹, 2.3e9]` become about `[2⁻⁹⁸, 7e18]`; `triangle-ramp ≤ 1e5` and `r ≤ 1e5`
  become about `2.65e9` (`sqrt(7e18)`), or the proof first rejects durations above `7e3`;
  `Bound t 0 1e5` needs the accepted `T ≤ 7e3` branch.
- `proofs/Fixed.antt`: `requested-round` `Bound d 0 2000`, `threshold-round` power bounds,
  `actual ≤ 2^88` lower/upper constants; `Estimates.antt` small-cutoff and `28ε` estimates;
  `Roots.antt` `sqrt-small`/`sqrt-normal`; `Optimum.antt`, `Times.antt`, `Feasible.antt`,
  `CommonGoals.antt`, `Algebra.antt` need the new ratio and duration bounds.
- Add the rejection branch before proofs assume a bounded successful duration.

**Bounds:** `P_TOL = 1e-8` is `1e-5` ulp at `D = 7e12`; relative velocity allowance is `1e-3`;
the feasibility margin reaches `6.999`; duration accuracy at `7e3` is `1.2434e-11`.

### scurve (jerk-limited velocity)

**Done (2026-12-23):** the crate implements the new range, errors and bounds. It was replaced by `position` on 2026-12-26. What follows is the plan made before that work.

**Old domain:** `v0, vf ∈ [-2e3, 2e3]`, `a_max, j_max ∈ [1e-6, 1e6]`,
`t_f ∈ [1e-9, 1e13]`.

**Code (`rattle/scurve/src/motion.rt`, `main.rt`):**

- `run_case` has the old velocity/limit/time checks and returns `None` for invalid and infeasible
  results. Accept finite velocities, limits in `[1e-6, 1e9)`, `t_f ≤ 7e3`; add error results,
  reject `T* > 7e3` in `fastest` and `t_f > 7e3` in `with_duration`, and retain `None` only for a
  valid exact-duration infeasibility. Update the parser output for errors.
- The closed-form candidate still fits binary64 (`Δv ≤ 7e12`, `a/j ≤ 1e15`, time ≤ `7e3`), but
  `motion.rt`'s tiny-`m` clamp (`1e-300`) and branch tests should be rechecked at the new
  extremes.

**Proofs:**

- `specs/Lib.antt`: `v_max/v_min = ±2000` removed, `l_hi = 1e6` to `1e9`, `t_hi = 1e13` to
  `7e3`; `Amount ≤ 4001` and `Sized ≤ 1e14` must cover the successful `Δv ≤ 7e12` branch;
  `Accepts`, `Guarantees`, `Optimal`, and the error predicate need updating; `end_tol = 1e-8`
  needs scale review.
- `proofs/Kin.antt`: `vmax-val`, `vmin-val`, `lhi-val`, `thi-val`, `Vel`/`Lim`/`Dur`, and
  `change-size ≤ 4000`; `ratio` bounds (old `a/j` about `1e-12..1e12`) become about
  `1e-15..1e15`.
- `proofs/Arith.antt`: `sqrt_near` cap `M ≤ 1e6` is too small for `sqrt(Δv)` up to about
  `2.65e6` (and `sqrt(j)` up to `31623`); `big`, `range2`, quotient bounds follow the new sizes.
- `proofs/Roots.antt`: `sqrt-limit` upper `val s ≤ 1001` (old `sqrt(1e6)`) must grow to about
  `31623`; `triangle` quotient upper `3000000` and related limits grow with `Δv/a`.
- `proofs/Trapezoid.antt`: `y ≤ 3e12`, `t ≤ 3e12`, `x+y ≤ 2.1e12` rely on old `a/j ≤ 1e12`;
  with `a/j ≤ 1e15` they need `1e15` bounds (the `7e3` duration cap bounds accepted times).
- `proofs/Rate.antt`: `t ≤ 1e13`, product `r(t-r)` bounds, `q_w`, `wf`, `rhi`, `plo` constants;
  `Bounds.antt`: `Δ ≤ 4000`, `g ≤ 1e26`, `tol ≤ 5e-9`; `Candidate.antt`: `dv ≤ 4001`,
  `ramp ≤ 2.1e12`, `sqrt dv ≤ 65`, quotient bounds; `With.antt`: `span ≤ 1e23`, `Rlo`, `clo`,
  `g1`; `Fastest.antt`, `Close.antt`, `Optimal.antt`, `Change.antt`, `Jerk.antt`, `Ramp.antt`,
  `Kin.antt` all carry old-scale rational constants and need recalibration.
- Add the `T* > 7e3` error branch to the fast-path proof.

**Bounds:** relative peak tolerance `1e-12 · a_max = 1e-3`; `1e-8` velocity endpoint tolerance is
`0.084` ulp at `1e9`; feasibility margin reaches `6.999` in velocity-change units; duration
accuracy at `7e3` is `1.2434e-11`.

### position_jerk (jerk-limited rest-to-rest position)

**Done (2026-12-23).** The crate implements and proves the new range, errors and bounds; see its
[notes](../rattle/position_jerk/NOTES.md). One Newton step on a fused residual tightens the longitudinal root, the edge
of `7e3 s` is decided in exact arithmetic, and times that rounding carries past it are cut back. The rest of this
section is the plan that was made from the old code.

**Old domain:** `D ∈ [0, 2e3]`, `v_max, a_max, j_max ∈ [1e-6, 1e6]`.

**Code (`rattle/position_jerk/src/motion.rt`, `candidate.rt`, `main.rt`):**

- `run_case` has the old `d ≤ 2000` and limit checks and returns `None` on failure. Accept finite
  `D ≥ 0`, limits `[1e-6, 1e9)`, and reject `T* > 7e3` with `ErrorTrajectoryDuration` and invalid
  input with `ErrorInvalidInput`; update protocol output.
- The closed-form candidate computes squares, cube-root arguments, and products with `D`, `v`, `a`,
  `j`; these fit binary64 in magnitude, but the tiny-distance scaling path (`2^600` / `2^-200`) and
  all intermediate bounds must be rechecked at `D = 7e12` and limits `1e-6..1e9`.

**Proofs:**

- `specs/Lib.antt`: `distance_hi = 2000`, `limit_hi = 1e6`, `Timing` `≤ 1e13`,
  `tolerance = 1e-8`, `Valid` tolerances; replace with the new domain/error branch and review
  tolerances.
- `proofs/Validation.antt`: `distance_bound = 2000`, `limit_bound = 1000000`, time bound
  `2e14`/`1e13`, `qS_bound ≤ 2e13`, padding constants; extend validation for errors and `7e3`.
- `proofs/Candidate.antt`: `d_hi ≤ 2000`, `v_hi/a_hi/j_hi ≤ 1e6`, `tj_hi ≤ 2e6`, and all derived
  size/product bounds; `double` and nearby-optimum scaling remain but their numeric bounds move.
- `proofs/Optimality.antt`: `c_bound ≤ 1e10`, `dur_bound ≤ 1e13` (now `7e3`), peak tolerance
  `1+1e-12`, `dist_err < 1e-8`; `Enclosure.antt`, `Fallback.antt`, `Roots.antt`,
  `Kinematics.antt`, `Phases.antt`, `Arithmetic.antt`, `Lib.antt`, `Obligations.antt` all carry
  old-scale constants and the safety/optimality error obligations.

**Bounds:** `A ≤ (1+1e-12) a_max` and `W ≤ (1+1e-12) v_max` each allow `1e-3` at `1e9`;
`P_TOL = 1e-8` is `1e-5` ulp at `7e12`; duration accuracy at `7e3` is `1.2434e-11`.

### brake

**Done (2026-12-23).** The crate is reproved for the new range with exact limits and the errors; see its
[notes](../rattle/brake/NOTES.md). What follows describes the code before that.

**Old domain:** `v_max, a_max, j ∈ [1e-6, 1e6]`, state within the limits and
`a0² ≤ 2j(v_max − |v0|)`.

**Code (`rattle/brake/src/motion.rt`, `main.rt`):**

- `check_range` checks `≤ 1e6`; change to `[1e-6, 1e9)`. Invalid input currently returns `empty()`
  (an all-zero profile, indistinguishable from a zero-duration stop) and must become
  `ErrorInvalidInput`; a valid input with `T_opt > 7e3` must return `ErrorTrajectoryDuration`
  (and the returned rounded duration must not exceed `7e3` on accepted inputs). Update protocol
  output.
- The `prove! magnitude` claims in `motion.rt` are powers of ten (`10^155` etc.) with large margins;
  recheck them rather than assuming, and keep the `small`/`TIME_SCALE` path intact because near-rest
  scaling is what makes the proof work. The input range change also affects the `magnitude` proofs
  in `Final.antt`/`Normal.antt`/`Scale.antt`.

**Proofs:**

- `specs/Lib.antt`: `upper_float = 1e6` -> `1e9`, `upper_limit`; `Duration` currently proves
  `stop_time < 1e13`, which is false at the new range (`T_stop < 3.001e15`). Split the proof:
  retain the real `T_opt ≤ T_stop` theorem, and make the solver contract either return
  `ErrorTrajectoryDuration` when `T_opt > 7e3` or prove `T ≤ 7e3` on the accepted branch.
  `Rest` tolerances `1e-8`, `WithinLimits` `allowance = 1+1e-12`, and `Accurate` need review.
- `proofs/Lib.antt`: `upper-value`, `limit-comparison`, `limit-size`, `limit-inverse`; the lower
  bound `lower_float`/`lower_limit = 1e-6` stays, but upper assumptions `1e6` in every lemma move
  to `1e9`; add error-branch obligations.
- `proofs/Time.antt`: `cap-bound` conclusion `3.001e12` becomes about `3.001e15` and its upper
  arguments `1e6` become `1e9`. `Stationary.antt` uses `T_stop < 1e13`;
  `Envelope.antt` has many `vm/am/j ≤ 1e6`, `d ≤ 2e12`, `factor ≤ 2e6`, `j*vm` bounds and the
  `1e-8` rest estimates; `Final.antt`, `Normal.antt`, `Scale.antt`, `Accuracy.antt`, `Area.antt`,
  `FloatOpt.antt`, `Roundoff.antt`, `Bridge.antt`, `Modes.antt`, `Tiny.antt` all contain old
  `1e6` upper-limit hypotheses and derived constants (`abs c ≤ 1e6`, `α_top`, `area_err`,
  `2000000*eta` terms, etc.) that must be re-derived for `1e9`. The lower-bound inverse proofs
  (`limit-positive`, `inv-bound ≤ 1000100`, `hold-denominator`) remain valid only because
  `L_LO = 1e-6` stays.

**Bounds:** `|a|, |v| ≤ (1+1e-12) limit` allows `1e-3`; `|v_end|, |a_end| < 1e-8` is `0.084` ulp at
`1e9` (old `1.16e-10` ulp at `1e6`); `T_stop` reaches `3.001e15 s` and no longer fits `7e3`;
duration accuracy at `7e3` is `1.2434e-11`.

### velocity_state (velocity from any state, jerk-limited)

**Done (2026-12-23).** The crate implements and proves the new range, errors and bounds; see its
[notes](../rattle/velocity_state/NOTES.md). The duration refusal is decided exactly in the dyadic arithmetic the
solver already had, and no post-check or new search cap was needed. The rest of this section is the plan that was
made from the old code.

**Old domain:** `|v0|, |vf| ≤ 2000`, `a_max, j_max ∈ [1e-6, 1e6]`, `|a0|, |af| ≤ a_max`.

**Code (`rattle/velocity_state/src/main.rt`, `check.rt`, `motion.rt`):**

- `main.rt` asserts the old ranges (`panic` on violation) instead of returning errors; change it
  to validate finite velocities, limits `[1e-6, 1e9)`, `|a0|, |af| ≤ a_max`, and print error
  codes. `fastest` must reject `T* > 7e3` with `ErrorTrajectoryDuration`; the exact search's
  `specs.top` (encoding of `2^44`) is still larger than `7e3`, so the rejection can be a post-check
  or the search cap can be lowered, but the contract must carry the error branch.
- The dyadic arithmetic code (`nat.rt`, `check.rt`) is magnitude-independent in bit length except
  for the input exponents; recheck the `motion.rt` size guards (`x.now.1 ≤ 20000`, etc.) with the
  new inputs.

**Proofs:**

- `specs/Lib.antt`: `Inputs` lower `1e-6` stays, upper `1e6` -> `1e9`, remove the
  `bounded v0/vf 2000` conjuncts (finite bits remain); `Checks.Physical` time cap `1e13` -> `7e3`,
  `cap = a(1+1e-12)`, `small = 1e-8`, `tol = max(1e-8·j, 3e-15·a²)`, and the error result.
- `proofs/Bridge.antt`: `Limit ≤ 1e6` -> `1e9`; `rounded` time cap `1e13` -> `7e3`;
  `timeBound` `2.2e12` derived from `j·t ≤ 2a` with old `a/j`; `holdError` and `physical`
  `a·h ≤ 4000` derived from old `|Δv| ≤ 4000` (new successful `≤7e12`); `H : h ≤ 5e9`
  (`4000/a`) changes with it; `bounded`/`rat 2000` uses in `physical` bounds; `tol₁`/`tol₂`.
  `proofs/Motion.antt`, `Invariants.antt`, `Lib.antt` check constant propagation and error
  obligations; the `Accurate` constants `2⁻⁵²`, `3·2⁻¹⁰⁷⁴` stay, but the duration cap changes the
  accepted time domain.
- `specs/Motion.antt`/`proofs/Motion.antt`: real inequalities are range-free, but tie the new
  error-bearing result into `Fastest`/`Optimal`.

**Bounds:** acceleration allowance `1e-3`; final velocity allowance `max(1e-8, 3e-15 a²/j)` reaches
`3.0e9 m/s` at `a=1e9, j=1e-6`; the `1e-8` floor and `1e-8` final acceleration error are
`0.084` ulp at `1e9`; duration accuracy at `7e3` is `1.5543e-12`.

### position_state (position from any state, acceleration-limited)

**Done (2026-12-23).** The crate implements and proves the new range, errors and bounds; see its
[notes](../rattle/velocity_state/NOTES.md#position-control-without-a-jerk-limit): the crate is gone since 2026-12-26, and `velocity_state` answers. The duration test is exact in the dyadic arithmetic, before the search.
The rest of this section is the plan that was made from the old code.

**Old domain:** `|D| ≤ 10000`, `|v0|, |vf| ≤ v_max`, `v_max, a_max ∈ [1e-6, 1e6]`.

**Code (`rattle/position_state/src/main.rt`, `check.rt`, `motion.rt`):**

- `main.rt` asserts `|D| ≤ 10000` and old limits; replace with validation for finite `D`, limits
  `[1e-6, 1e9)`, `|v0|, |vf| ≤ v_max`, and error output. Reject `T* > 7e3` with
  `ErrorTrajectoryDuration`. As in `velocity_state`, `specs.top` remains above `7e3` but the output
  contract needs the error branch; recheck dyadic size guards.
- The profile formulas handle `|D| ≤ 7e12` and `v/a` up to `1e15` in binary64; the square-root
  comparisons and reversal allowances must be rechecked at those scales.

**Proofs:**

- `specs/Lib.antt`: `Inputs` lower `1e-6` stays, upper `1e6` -> `1e9`, `bounded d 10000` -> new
  bound/error split; `Checks.Physical` duration `1e13` -> `7e3`, `cap`, `small`, `tol`; `Motion`
  error result.
- `proofs/Bridge.antt`: `Limit ≤1e6` -> `1e9`; `rounded` time `1e13` -> `7e3`; `timeBound`
  `2.2e12`; `holdError`/`physical` `a·h ≤ 10000` -> successful `|D| ≤ 7e12`; `H : h ≤ 1.1e10`
  (`10000/a`); `bounded d ≤ 10000` uses in the low/high orientation bounds; `tol₁`/`tol₂`.
  Update `specs/Checks.antt` and `proofs/Lib.antt`/`Invariants.antt` constants and obligations.
- The exact comparison in `check.rt` uses `q` products of velocities up to `1e9` (≤`1e18`),
  still inside the dyadic representation; the proof bounds (`q`/`a` sums, `top`) need updating.

**Bounds:** velocity allowance `1e-3`; position allowance `max(1e-8, 3e-15 v²/a)` reaches
`3.0e9 m`; floor `1e-8` is `0.084` ulp at `v=1e9` and `1e-5` ulp at `D=7e12`; duration accuracy at
`7e3` is `1.5543e-12`.

### position_jerk_state (jerk-limited position between moving states)

**Done (2026-12-23).** The crate implements and proves the new range, errors and bounds; see its
[notes](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md). The duration test is exact in the dyadic arithmetic, before the search,
and the rounded phases are summed after it. The rest of this section is the plan that was made from the old code.

**Old domain:** `D ∈ [-2000, 2000]`, `|v0|, |vf| ≤ v_max`, `v_max, a_max, j_max ∈ [1e-6, 1e6]`.

**Code (`rattle/position_jerk_state/src/main.rt`, `motion.rt`, `nat.rt`, `check.rt`):**

- `main.rt` asserts `|D| ≤ 2000` and old limits; replace with validation/error output. Reject
  `T* > 7e3` with `ErrorTrajectoryDuration`. The exact dyadic implementation (`nat.rt`) stores
  exponents up to `1074`; larger magnitudes lower the exponent, so the `now.1` size guards are
  likely still satisfied, but `motion.rt`'s `requires` bounds on computed `D` values (e.g.
  `d.now.1 ≤ 4000`, `m.now.1 ≤ 6000`) must be checked when the bounds of `Bridge` move.
- The solver does not have a runtime acceptance test; the error branch must be added to its
  contract/wrapper, and the parser must not panic on invalid input.

**Proofs:**

- `specs/Lib.antt`: `Inputs` lower `1e-6` stays, upper `1e6` -> `1e9`, `bounded d ±2000` -> new
  bound/error; `Checks.Physical` `cap`/`capv`, `vtol = 2e-9`, `ptol = 1e-9 + 1e-14·v·t`, duration
  `1e13` -> `7e3`.
- `proofs/Bridge.antt`: `Limit ≤ 1e6` -> `1e9`; `α_top ≤ 1.1e12` derived from old `V`;
  `α_floor ≥ 1/2e12`; `ramp_time x ≤ 2e6` (old `2V = 2e6`; new `2e9`), `rt ≤ 4.3e12`;
  `finish` assumes `D ≤ 2000` (new success `|D| ≤ 7e12`); `Δ = 8·unit·V + 1e7·tiny` and
  `Δsmall ≤ 2e-9` now fails because `8·unit·1e9 ≈ 8.9e-7 > 2e-9` — the endpoint velocity tolerance
  and its proof must be rescaled; `slack = 1e-14·V·t + 1e-9`; `limit` upper `1e6`;
  `dlo/dhi ±2000`. Update `proofs/Envelope.antt`, `Optimum.antt`, `Peak.antt`, `Rad.antt`,
  `Scurve.antt`, `Words.antt`, `Invariants.antt`, `Lib.antt` bound constants and error branch.
- The optimality constants `2⁻⁵²`, `4·2⁻¹⁰⁷⁴` remain; the target `T* ≤ 7e3` branch is new.

**Bounds:** acceleration/velocity allowances `1e-3`; final velocity `2e-9` is `0.0168` ulp at
`1e9` (must scale); final position `1e-9 + 1e-14·v·T` reaches `0.070000001 m` at `v=1e9, T=7e3`;
the old `4e12`-second long-reversal example is now rejected for duration; duration accuracy at
`7e3` is `1.5543e-12`.

## Specs and components without a crate yet

- **`position-jerk-general` (done, 2026-12-23):** [`position_jerk_general`](../rattle/position_jerk_general/NOTES.md)
  has these ranges, errors and relative bounds. The Decimal reference's polynomial `1e-36` and phase `1e-30`
  thresholds were tuned to old test scales and still need scale checks; the tests of the binary do not use them.
- **`library-and-online-loop`:** planning, sampling, the control loop and the protective stop are built for one axis
  ([`motion`](../rattle/motion/), [`controller`](../rattle/controller/NOTES.md)) with this range.
- **`limits-and-durations`, `many-axes-modes`, `sync-ndof`:** nothing is built, except the rest-to-rest case of several
  axes ([`multi_axis`](../rattle/multi_axis/NOTES.md)). The specs now state `[1e-6, 1e9)`, `T ≤ 7e3`, `ErrorInvalidInput` and
  `ErrorTrajectoryDuration`; implementations must use these from the start. The reference and
  case generators for `sync-ndof` still use the old general-problem ranges and must be extended.
  The online-loop tolerances (`β_p`, `β_v`, `β_a`) and the synchronization candidates/root
  decisions are unproved and need the same scale-aware treatment as the crates above.
- **`blend`:** no solver or binary. Real proofs are over all positive limits; a future solver
  inherits the new range, error rules, and finite-arithmetic tolerances.

## Order of work

1. **Settle the shared error interface and scale-aware tolerances.** Choose the result/error type
   used by every verified crate and the text-protocol error lines; replace the fixed absolute
   `1e-8`/`2e-9` tolerances and document the relative/ulp-floored formulas for every spec. This
   avoids repeated spec changes in each crate.
2. **Velocity crate (done).** It has the smallest arithmetic proof and establishes the pattern: range
   constants, error branch, scaled `Arithmetic`/`Kinematics` bounds, and the `with_duration`
   `T_LO` role. Update its case generator and checker cases at the same time.
3. **Position crate (done).** Same arithmetic template with square roots and a capacity/feasibility
   margin; recalibrate the ratio, cutoff, and `with_duration` bounds, and split the duration-error
   branch.
4. **S-curve (jerk-limited velocity) crate (done).** Add the `a/j` and `√Δv` bounds, then the S-curve
   frontier formulas that the jerk-limited state crate needs.
5. **7-phase jerk-limited position crate (done).** Reuse the new S-curve bounds; update validation,
   candidate/optimality constants, and the `T* ≤ 7e3` rejection.
6. **Brake crate (done).** Independent of the others, but touches many proof modules; keep the lower
   bound and near-rest scaling, replace all upper-limit hypotheses and the `T_stop`/`Duration`
   contract, and add `T_opt > 7e3` rejection.
7. **Velocity-from-any-state and position-from-any-state crates (done).** They share the dyadic exact
   search and `Bridge` template. Do the range/error bounds, `timeBound`/`holdError`/`Physical`
   constants, and scale-aware endpoint tolerances together; update their generators/checkers.
8. **Jerk-limited moving-state crate (done).** It depends on the S-curve bounds and the dyadic state
   pairing; update its `Bridge` constants, endpoint velocity scaling, and duration error branch.
   Its long-reversal limitation is removed by the `T ≤ 7e3` rejection, but the scaled position
   bound still needs review.
9. **Unextended specs and tools.** Extend the general jerk-limited reference and sync cases, the
   library/many-axes/limits-durations implementations when built, and add range-boundary and
   rejection cases (`limit = nextDown(1e9)`, `limit = 1e9`, `T = 7e3`, `T = nextUp(7e3)`,
   non-finite values, and state extremes) to the test corpora.

Lean real-number files need no numerical range edits; the work is in the Rattle code, AnTT
contracts/proofs, and the checkers/case generators.
