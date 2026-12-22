# Spec: velocity control of one axis under an acceleration limit

This spec is the only input for writing the implementation. It describes what any correct answer must
satisfy, not how to compute it. The implementation and its proofs are written from this file alone.

## The problem

One axis moves with velocity `v(t)`. The controller picks its acceleration `u(t)`, which must stay within
`[a_min, a_max]`, where `a_min < 0 < a_max`. Starting at velocity `v0` at time 0, the axis must reach the
target velocity `vf`.

The answer is a **profile**: one constant acceleration `a`, held for a duration `t`:

```
Profile { a: f64, t: f64 }      v(s) = v0 + a·s   for 0 ≤ s ≤ t
```

Two functions are asked for:

- `fastest(v0, vf, a_max, a_min) -> Profile` reaches `vf` as soon as possible.
- `with_duration(t_f, v0, vf, a_max, a_min) -> Option<Profile>` reaches `vf` at exactly `t_f`, or reports
  that it can't. Several axes use it to finish together, at the slowest axis's time.

## Inputs

Every function `requires` all of these, so the implementation never sees anything else.

| Input | Meaning | Allowed values |
|---|---|---|
| `v0` | start velocity | any finite binary64 value |
| `vf` | target velocity | any finite binary64 value |
| `a_max` | largest acceleration | `L_LO ≤ a_max < 1e9` |
| `a_min` | smallest acceleration (braking, negative) | `−1e9 < a_min ≤ −L_LO` |
| `t_f` | required duration (`with_duration` only) | `T_LO ≤ t_f ≤ T_HI` |

The velocity states have no separate cap: their difference is what enters the problem, and an input
whose fastest motion takes more than `T_HI` is rejected for its duration instead.

| Constant | Value | Why |
|---|---|---|
| `L_LO` | `1e-6` | Retained lower bound the proof needs: `a_max` and `|a_min|` must stay bounded away from zero so the divisor and reciprocal bounds (`Divisor` needs `≥ 1e-10`, `inv-size ≤ 1e10`) and the rounding bounds remain valid |
| `L_HI` | `1e9`, exclusive | New upper bound: every acceleration limit is below `1e9` |
| `T_LO` | `1e-9` | Retained lower bound the proof needs: keeps the duration divisor away from zero and lets the proof absorb the absolute rounding term (`carry`) in the feasibility estimate |
| `T_HI` | `7e3` | New maximum trajectory duration in seconds |
| `V_TOL` | `1e-8` | How close the final velocity must be to `vf` (chosen for the old range; see the tolerance note below) |
| `A_TOL` | `1e-12` | How far `with_duration` may exceed a limit, relative to it, to allow for rounding |

The lower limits are part of the contract: each bounds a division or reciprocal that the proofs
control. The old numerator cap `V = 1e6` is removed; the proof's arithmetic bounds must instead be
stated for the new scales, and every input whose least duration exceeds `T_HI` is rejected as
described under **Errors**.

**Errors.** Inputs outside the table are `ErrorInvalidInput`: non-finite values, a non-positive
limit, or a limit with magnitude outside `[L_LO, 1e9)`; for `with_duration`, `t_f < T_LO` is also
`ErrorInvalidInput`. A valid input whose least trajectory duration `T*` is above `7e3 s`, and a
requested `t_f > 7e3 s`, are `ErrorTrajectoryDuration`. A valid `with_duration` request in
`[T_LO, T_HI]` with no profile of exactly that duration still returns `None`.

**Range status.** The `velocity` binary does not yet accept this range: it still checks
`|v0|, |vf| ≤ 1e6`, `a_max, |a_min| ∈ [1e-6, 1e6]` and `t_f ∈ [1e-9, 1e13]`, prints `none` outside
that old range, and has no error for a duration above `7e3`. Its tolerances were chosen for the old
range; at limits near `1e9` some become too loose or too tight (see `docs/input-range-work.md`), so
they are not yet re-derived here.

## What `fastest` guarantees

The safety proof, proved first:

1. **Safe:** it terminates, never panics and never produces a NaN or an infinity (`#[total]`).
2. **Within limits:** `a_min ≤ p.a ≤ a_max`, exactly, with no tolerance.
3. **Sensible duration:** `0 ≤ p.t ≤ T_HI`.
4. **Reaches the target:** `|v0 + p.a · p.t − vf| < V_TOL`, with the left side computed in `f64` as written.
5. **Moves the right way:** if `vf > v0` then `p.a > 0`, and if `vf < v0` then `p.a < 0`. If `vf = v0`,
   then `p.t = 0` and `p.a` may be any value within the limits.

The optimality proof, proved in AnTT by `fast-optimal` (`motion-fastest-returns-clause-optimal`):

6. **Time-optimal over the reals:** for every measurable `u : [0, T] → [a_min, a_max]` with
   `v0 + ∫₀ᵀ u = vf`, `T ≥ T*`, where `T* = (vf − v0)/a_max` if `vf ≥ v0`, and `(vf − v0)/a_min` otherwise.
   `Motion.fastest_isLeast` proves both the bound and attainment by a constant acceleration. It takes
   the chosen direction and `T*·a* = vf−v0` instead of assuming decidable order on arbitrary reals.
   `least-time` supplies both from the binary64 comparison and the exact rational quotient.
   AnTT uses real velocity paths with `a_min·(t−s) ≤ v(t)−v(s) ≤ a_max·(t−s)` for `0 ≤ s ≤ t ≤ T`.
   These inequalities avoid a Lebesgue integral in AnTT. Every bounded measurable Lean control gives such a
   path by integrating the two bounds on each subinterval. Lean also allows nonintegrable controls: its
   integral then defaults to zero, so the same endpoints and time are covered by the constant velocity path.
7. **Time-optimal in floats:** `|p.t − T*| ≤ ε · T* + η` for `ε = 2⁻⁵¹` (two units of `2⁻⁵²`), and
   `η = 2⁻¹⁰⁷⁴`, the smallest positive `f64`. `Arithmetic.accurate` bounds the two roundings
   against the same `T*` used in item 6.

The `η` term was added after the first verified build. When `vf − v0` is the smallest subnormal and
`a_max = 1e6`, `T*` is about `5e-330`. The nearest `f64` is `0`, a relative error of 100%.
A relative bound alone can't cover underflow; one rounding is within `2⁻⁵³·|x| + η/2`.

## What `with_duration` guarantees

The safety proof:

1. **Safe:** it terminates, never panics and never produces a NaN or an infinity.
2. **Exact duration:** on `Some(p)`, `p.t = t_f`.
3. **Within limits, up to rounding:** on `Some(p)`, `a_min − A_TOL · |a_min| ≤ p.a ≤ a_max + A_TOL · |a_max|`, compared
   over the reals (every `f64` is read as the real number it denotes).
4. **Reaches the target:** on `Some(p)`, `|v0 + p.a · t_f − vf| < V_TOL`.
5. **Fails only when it must:** let `a* = (vf − v0) / t_f`, computed over the reals from the inputs' exact values. If
   `a_min ≤ a* ≤ a_max`, it returns `Some`.

Items 3 and 5 were revised after the clean-room implementer found them ambiguous. Item 5 said "up to the rounding
of one division", without saying whether the rounding applies to the exact quotient or to the `f64` expression
`(vf − v0) / t_f`. An exact input shows that the two readings disagree:
`v0 = −5·2⁻³⁹, vf = 98304, a_max = 32768, t_f = 3`. Item 3's absolute `A_TOL` was also smaller than one rounding of
the division at large limits: near `a_max = 1e6`, one ulp is about `1.2e-10`. Now the tolerance is relative, and
item 5 is exact: when an acceleration within the true limits exists, `with_duration` must find one. Computing
`(vf − v0) / t_f` in `f64` has a relative error below `4.5e-16`, far inside `A_TOL`.

The optimality proof, proved in AnTT by `requested-agrees` and `motion-with_duration-returns-clause-agrees`:

6. **Agrees with `fastest`:** if `t_f ≥ fastest(v0, vf, a_max, a_min).t`, it returns `Some`.
   Both contracts use `fast_time`, which `fastest` proves equal to its returned duration. This
   threshold can round below `T*`, so the proof uses the padding in the acceptance test, not just item 5.

## The program, for tests

Besides the two functions, the crate has a binary `velocity` that the tests run. It reads lines from stdin
and writes one line per case to stdout. This wrapper does I/O and parsing, which the contracts above don't
cover, so it may be written in Rattle's Rust dialect without proofs; the functions it calls are the verified ones.

```
in:   id kind v0 vf a_max a_min t_f        kind is `fastest` or `with_duration`; t_f is 0 for fastest
      lines starting with `#` are skipped
out:  id ok t a v_end                       for a profile; v_end = v0 + a·t, computed in f64
      id none 0 0 0                         when with_duration returns None
```

Numbers are written so that they read back as the same `f64` (17 significant digits, or shortest round-trip).

## Checked by tests, not proofs

The proofs show that the code meets this spec. The tests check that this spec matches an established
motion planner. They compare both functions with [Ruckig](https://github.com/pantor/ruckig) through its
public API, using a velocity control interface with a second-order (jerk-unlimited) profile. Ruckig is
fetched at a pinned commit when the tests build, and none of its code is in this repository.

- Random inputs across the old allowed ranges, plus every corner: `±V`, `A_LO`, `A_HI`, `T_LO`, `T_HI`,
  `v0 = vf`, and `vf − v0` of one ulp. The test generator has not yet been extended to the new range.
- For each input, both answers must meet this spec. Durations must agree to `1e-12` relative, and
  `with_duration` must succeed or fail on the same inputs.
- Every disagreement is listed in the test report with its input. It is then either a gap in this spec,
  which gets fixed here, or a known difference that gets explained here.

Known differences, from the first run (81,077 cases, Ruckig `4b30fdc`). Within Ruckig's documented range,
Ruckig meets every guarantee above, and its durations are within 0.92 ulp of the exact optimum.

- **Range.** The first comparison was made on the old range; cases with durations beyond `7e3` s were reported, not compared. Under this spec they are outside the accepted range and return `ErrorTrajectoryDuration`.
- **A `t_f` that is too short.** Ruckig treats `t_f` as a minimum and returns a longer profile, where
  `with_duration` returns `None`.
- **A change of one ulp.** For `|vf − v0|` below its precision, Ruckig returns an empty profile (`t = 0`),
  which reaches the target within `V_TOL` but breaks guarantee 5 of `fastest`. The spec keeps guarantee 5:
  an exact answer exists, so a verified implementation can give it.
- When `vf = v0`, any `p.a` within the limits is allowed, so accelerations may differ while both durations are 0.
