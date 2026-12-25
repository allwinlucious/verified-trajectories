# Spec: velocity control of one axis under acceleration and jerk limits

The axis changes its velocity from `v0` to `vf`, starting and ending at zero acceleration (cruising), with
`|acceleration| ≤ a_max` and `|jerk| ≤ j_max`, where `a_max > 0` and `j_max > 0`. Let `Δv = |vf − v0|`.

A motion is its acceleration `a(t)` on `[0, T]`, with `a(0) = a(T) = 0`, `|a| ≤ a_max`, and the jerk limit
stated without derivatives: `|a(s) − a(r)| ≤ j_max · |s − r|`. The velocity change is `∫₀ᵀ a`.

## The fastest motion: the S-curve

- If `Δv ≤ a_max² / j_max`, the acceleration never reaches `a_max`: jerk up for `√(Δv / j_max)`, then down
  for as long. `T* = 2 √(Δv / j_max)`.
- Otherwise: jerk up to `a_max` in `a_max / j_max`, hold `a_max`, jerk down. `T* = Δv / a_max + a_max / j_max`.

The acceleration is `min(a_max, j_max · t, j_max · (T* − t))` (with the sign of `vf − v0`).

## Guarantees

1. **Within limits:** `|a| ≤ a_max` and `|jerk| ≤ j_max` throughout.
2. **Cruise to cruise:** the acceleration is 0 at the start and the end.
3. **Reaches the target:** the velocity changes by exactly `vf − v0` over the reals, and in `f64` by less than `EndTol(Δv) = 2⁻⁴⁹·Δv + 2⁻⁹⁰⁰` (relative to the change, with an underflow term). The looser `2⁻⁴⁹ = 16u` leaves room above the `8u` feasibility margin when `k` is clamped; `2⁻⁵⁰` is a tighter target for later proof/parameter tightening.
4. **Time-optimal:** no motion within the limits does it in less than `T*`.
5. **Every longer duration is possible:** for every `T ≥ T*` a motion within the limits takes exactly `T`.

Items 1 to 5 over the reals are proved in Lean: [`Trajectories.Jerk1D`](../lean/Trajectories/Jerk1D.lean).
It is the position problem of [position-1dof.md](position-1dof.md) one derivative higher (acceleration for
velocity, jerk for acceleration), so the proofs are the same.

## The profile

`fastest(v0, vf, a_max, j_max) -> Result<Profile, Error>` and
`with_duration(t_f, v0, vf, a_max, j_max) -> Result<Option<Profile>, Error>` return this binary64 record:

```
Profile { t: f64, r: f64, k: f64 }
phase durations (over the reals): r, t - 2r, r
phase jerks:                      k,      0, -k
```

Starting at velocity `v0` and zero acceleration, a phase of jerk `u` has acceleration
`a_i + u s` and velocity `v_i + a_i s + u s²/2` at elapsed time `s`. Propagate the
exact end values between phases and skip zero-length phases. The signed peak acceleration
is `k r`. The real end values are `a_end = 0` and `v_end = v0 + k r (t - r)`. `a_end = 0` is built into the profile, whose
two ramps have one length: the contract states it, but it holds for any `t`, `r` and `k`. The middle
duration is derived over the reals to preserve the requested total.

## Inputs

The functions require finite f64 inputs in these ranges; the program checks them. Range endpoints are the
binary64 encodings of the literals.

| Input | Range |
|---|---|
| `v0, vf` | any finite binary64 values, including subnormals; no separate velocity cap |
| `a_max, j_max` | `L_LO ≤ limit < L_HI`, with `L_LO = 1e-6` and `L_HI = 1e9` (upper endpoint exclusive) |
| `t_f` (with_duration only) | `T_LO ≤ t_f ≤ T_HI`, with `T_LO = 1e-9` and `T_HI = 7e3` |

`L_LO` is kept because the proof needs a positive lower bound: `Kin.Lim` guards the `a/j` ratio,
the square-root bounds in `Roots` need `sqrt(j)` bounded away from zero, and `T_LO` keeps the
requested-duration divisor and its rounding term away from zero. The old velocity cap `±2e3`,
upper limit `1e6`, and duration cap `1e13` are replaced. A successful move satisfies
`Δv ≤ a_max T* < 1e9 · 7e3 = 7e12`; a larger change needs a duration above the cap and is rejected
with the duration error.

**Errors.** Non-finite values, a non-positive limit, a limit outside `[L_LO, 1e9)`, or a requested
`t_f < T_LO` are `ErrorInvalidInput`. A valid input whose least duration exceeds `7e3 s`, or a
requested `t_f > 7e3 s`, is `ErrorTrajectoryDuration`. A valid `with_duration` request in
`[T_LO, T_HI]` with no profile of exactly that duration still returns `None`.

**Range and bound status.** The [`scurve`](../rattle/scurve/NOTES.md) crate implements this range, these
errors and the bounds below, and `bazel build //scurve/...` proves them with no axioms or unproved modules.
With `u = 2⁻⁵³`, the peak allowance is `8u = 2⁻⁵⁰`, the feasibility margin is `8u`, and the endpoint bound is
`2⁻⁴⁹·Δv + 2⁻⁹⁰⁰ = 16u·Δv + 2⁻⁹⁰⁰`, leaving room above the margin (`2⁻⁵⁰·Δv` is a tighter target). The
bounds follow [wide-limit-bounds.md](../docs/wide-limit-bounds.md).

## What the functions guarantee

The safety proof, proved first. Comparisons of polynomials and tolerances below are over the reals
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** both functions are `#[total]`, terminate without panicking and return finite fields.
2. **Within limits:** `|k| ≤ j_max` exactly and `|k| r ≤ (1 + 8·2⁻⁵³) a_max` (the bound
   `2⁻⁵⁰`). Rounding a ramp time at full jerk can make this peak product exceed the limit.
   The relative allowance applies only to acceleration, and the peak bounds the entire profile.
3. **Sensible duration:** `0 ≤ t ≤ T_HI` and `0 ≤ 2r ≤ t`. On `Some`, `t = t_f` exactly.
   When `v0 = vf`, `r = k = 0`, and `fastest` also has `t = 0`.
4. **Reaches the target:** `|v0 + k r (t - r) - vf| < EndTol(Δv)`, where
   `EndTol(Δv) = 2⁻⁴⁹·Δv + 2⁻⁹⁰⁰`, and both endpoint accelerations are zero exactly. For
   nonzero velocity change, `k` has the sign of `vf - v0`, and velocity is monotone in that direction.
   `2⁻⁵⁰·Δv` is a tighter target; the looser `2⁻⁴⁹` leaves room above the feasibility margin.
5. **Feasibility:** for `with_duration`, put `R = min(t_f/2, a_max/j_max)` and
   `C = j_max R (t_f - R)`. It returns `Some` whenever the exact `Δv ≤ C`, and
   `None` whenever `Δv > (1 + 8·2⁻⁵³) C`. Either result is allowed in between, and every
   `Some` satisfies items 1–4. The code accepts a rounded rate of at most `j_max`, rejects one above
   `j_max (1 + 2⁻⁵⁰)`, and compares `Δv` with `C` exactly in between. The wider `2⁻⁴⁹` endpoint bound covers the
   margin plus rounding when `k` is clamped. The duration error comes first: a move whose least duration exceeds
   `7e3 s` is refused for every `t_f`.

The optimality proof is in AnTT, by the `optimal` clause of `fastest`. Its contract
[`specs.Optimal`](../rattle/scurve/specs/Lib.antt) uses the same real minimum for both guarantees.

6. **Real optimality and feasibility:** `Jerk1D.fastest_isLeast` proves that the `T*`
   above is attained and is least among all real motions. Reflect the acceleration for
   negative velocity changes. `Jerk1D.exists_changes_iff` proves feasibility exactly for
   `t_f ≥ T*`, equivalently `Δv ≤ C` for nonnegative durations. In AnTT,
   `Motion.triangle-least` and `Motion.trapezoid-least` prove `Motion.IsLeast`, which includes
   attainment, the lower bound on every motion and a witness for each longer duration.
7. **Float optimality:** `fastest` satisfies `|t - T*| ≤ 8·2⁻⁵² T* + η`, where
   `η = 2⁻¹⁰⁷⁴` accounts for absolute error under underflow. `with_duration` uses the
   exact requested time and the feasibility rule above. `Optimal.optimal` proves
   `Motion.Accurate` even if the rounded branch test chooses the other regime.
   The `planned` goals of `Plan` (such as `Plan.motion-plan-returns-clause-planned`) apply it to the
   duration that `fastest` returns. The same minimum justifies each duration refusal.

Items 1 to 7 leave one hole: a change below `2⁻⁹⁰⁰` is smaller than its own tolerance. From 0 to `2⁻⁹⁰¹ m/s` with limits of
1, a program could answer with `r = 0` and `k = 1`, for the least duration or a requested one, and never move
([`tests/attacks/scurve`](../tests/attacks/scurve/src/attack.rt) proves it). Such a change matters to no machine, but the
absolute term also hides a relative error up to `2⁻²⁰` for a change of `2⁻⁸⁸⁰`. So on 2026-12-24 two items were added
that measure the answer against the change alone, for `v0 ≠ vf`:

8. **Full jerk** (`ensures full`): on `fastest`, `|k| = j_max` and `|v_end − vf| ≤ 10·2⁻⁵³·Δv`, with no absolute term.
9. **Paced** (`ensures paced`): on `Some` of `with_duration`, `r` is `R = min(t_f/2, a_max/j_max)` to within a relative `2⁻⁵³`,
   and `|k|` is a jerk `q` rounded once, where `|q r (t_f − r) − Δv| ≤ 4·2⁻⁵³·Δv`. If `q` rounds to `j_max` or more, `|k|` may
   be `j_max`; if `q` rounds to 0, `|k|` is `1e-300`, because `k` must have the sign of the change.

Item 9 has no bound relative to `Δv` on the end velocity, since a jerk can be too small for binary64: over 7000 s, a change
below about `3e-317` needs a jerk that rounds to 0, and the answer then changes the velocity by up to `1.2e-293 m/s`. `run_case`
promises both items (`ensures measured`).

**One result per input.** The ramp of a fastest profile, the jerk of a move that needs none (0.0 or -0.0) and the
verdict of `with_duration` just above the capacity were still open: two different results could meet every item. The
clause `exact` of `fastest`, `with_duration` and `run_case` says that the result is a function of the arguments that
the crate's specs define (`quickest`, `timed`, `answered`), refusals included, so
[equal input bits give equal result bits](determinism-and-running-time.md#deterministic). It adds no promise about the
motion, and nothing is promised about bits across versions. Added on 2026-12-24.

### Real motions in AnTT

[`Motion.Changes`](../rattle/scurve/specs/Motion.antt) uses an acceleration `f` and a velocity
`v` on the Dedekind reals. It keeps Lean's acceleration limits, Lipschitz bound and zero
endpoint accelerations. To express the integral using inequalities, `Motion.Step` requires
that for every subinterval `[x,y]` and real `w,m,b`, if `w f(s) ≤ m s + b` throughout it, then
`w (v(y) − v(x)) ≤ (y − x) (m (x + y)/2 + b)`. Negative weights cover lower bounds.

Every Lean motion supplies such a path. The jerk bound makes its acceleration continuous,
so take `v(s) = ∫₀ˢ f` on the interval and integrate the affine bound. This argument explains
the correspondence between the two libraries. The AnTT proof itself allows every path
satisfying the inequalities, without assuming piecewise constant jerk. It constructs
witnesses with three constant-jerk phases and quadratic velocity on each phase.
Both models use the magnitude of the change. Reflecting acceleration and velocity
increments covers decreasing velocities.

For example, over the reals, for nonzero `Δv` and a feasible `t_f`, one answer has `|k| = j_max` and the ramp time
that is the smaller root of `j_max r² - j_max t_f r + Δv = 0`. Items 1–5 allow any such profile. Item 9 settles on the
lowest jerk, on the longest ramps.

## The program, for tests

The binary `scurve` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case. A line of another kind, with a column missing
or too many, or with a number that cannot be read stops the program with an error: a skipped case would go unnoticed.

```
in:   id jerk v0 vf a_max j_max t_f
out:  id ok t r k v_end a_end
      id none 0 0 0 0 0
      id ErrorInvalidInput 0 0 0 0 0
      id ErrorTrajectoryDuration 0 0 0 0 0
```

`t_f = 0` dispatches to `fastest`. A positive `t_f` dispatches to `with_duration`.
Only `with_duration` can return `none`. For `ok`, compute
`v_end = v0 + (k*r)*(t-r)` in f64 with one round-to-nearest, ties-to-even per operation
and no fused operations, and report `a_end = 0`. Write numbers with shortest round-trip
or 17 significant digits. I/O and parsing are outside the verified functions.

## Checked by tests

The tests compare `T*` with Ruckig's duration through its public API: velocity interface, one DoF, current
and target acceleration 0, `max_jerk = j_max`. This is Ruckig's third-order velocity solver.

Known differences: at the boundary `Δv = a_max² / j_max`, Ruckig's peak acceleration exceeds `a_max` by about
`1e-13`, above the `8·2⁻⁵³` allowance. The comparison over the current range is in [docs/ruckig-comparison.md](../docs/ruckig-comparison.md).

The Ruckig harness parses the same case lines and reports its fastest result.
`tests/check.py scurve CASES RESULTS --strict` strictly checks the binary's rows: which inputs are
refused and with which error, and, with rational arithmetic, the recomputed end values, the real limits,
duration, direction, endpoint, feasibility and optimum. `tests/cases.py scurve --profiles` includes the
edges of the range and inputs outside it, adjacent floats at regime and feasibility boundaries, and
subnormal velocity changes.
