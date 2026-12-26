# Wide-limit error bounds: proof slack, rounding, and unavoidable resolution

> **Decisions applied (including review corrections).** The accepted range is this repository's own
> specification: limits in `[1e-6, 1e9)`, duration at most `7e3 s`, anything else an error. The
> specs replace the fixed/loose bounds classified here with relative/ulp-floored bounds, and all binaries have
> since been reproved for the new ones. The measurements below describe their earlier
> binaries. Lead decisions: the state crates use
> the relative allowance `(1 + 2⁻⁵¹)·limit` on both `|a|` and `|v|` (exact limits are false
> because ramp times round down separately, observed excess up to `2.93u`/`2.41u`); position uses
> a `4u` code padding, an `8u` spec feasibility margin above it, and `P_TOL = 12u·D` (at least the
> margin, so `None whenever` and the target guarantee are compatible). Where a proof is not yet
> written the specs use derived looser constants and mark tighter values as targets (brake
> `75u`/`22u` with `42u`/`11u` targets; scurve endpoint `2⁻⁴⁹` with `2⁻⁵⁰` target). Underflow
> terms in endpoint bounds scale with the limit (`·max(1, limit)`), because a duration near the
> resolution `2⁻¹⁰⁷⁴` leaves error about `limit·2⁻¹⁰⁷⁴`. The library is released only after the
> general any-state solver is proved, and an importable C++/Python library without a verdict ships
> beside the verified control program, labelled as such.
>
> **Since then:** `position` has also been re-proved for the new range (2026-12-23). It decides `D ≤ C` exactly
> instead of using the `4u` padding, so what this note says about the old `position` code is history; see its
> [notes](../rattle/position/NOTES.md).
> `scurve` has also been re-proved for the new range (2026-12-23), and `position` replaced it on 2026-12-26.
> `velocity_state` has been re-proved too (2026-12-23), with the bounds proposed below; its
> [notes](../rattle/velocity_state/NOTES.md) describe the code as it is now.
> `brake` has been re-proved too (2026-12-23), with the exact limit `1` and the `75u`/`22u` rest bounds below.
> `position_jerk_state` has been re-proved as well (2026-12-23), with the bounds proposed below; its
> [notes](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md) describe the code as it is now.
> Its [notes](../rattle/brake/NOTES.md) describe the code as it is now.

This note examines the error bounds that stop being useful when the accepted limits grow to `[1e-6, 1e9)`
with durations at most `7e3 s` (the range specified on branch `workflow/input-range-a`). It reads the
specifications, the Rattle sources and the AnTT proofs in this checkout, and reports exact computations on
the already-built binaries in `/Users/allwin/Desktop/verified-trajectories/rattle/bazel-bin`. No verified
code was changed.

Write `u = 2^-53 = 1.1102230246251565e-16` for binary64 unit roundoff and `s = 2^-52 = 2u` for the
relative spacing used by several AnTT estimates. A relative error of `2s` is about two units in the last
place of a significand; absolute errors are compared with `ulp(x)`.

## Method and conventions

All binaries were run inside the rattle compose service of project `verified-trajectories`:

```sh
docker compose -p verified-trajectories \
  -f /Users/allwin/Desktop/verified-trajectories/docker-compose.yml \
  run --rm --no-deps -T rattle \
  sh -c 'printf "…input line…\n" | /work/rattle/bazel-bin/velocity/velocity_cli'
```

`EXACT reference` below means a Python `fractions.Fraction` replay of the returned binary64 fields (parsed
back with round-trip decimal printing): exact real profile polynomials, exact endpoint/limit comparisons,
exact distance/velocity residuals, and exact rational ratios. The binaries were not used as a black-box
oracle for the bounds themselves; their returned fields were the inputs to those exact rational checks.

The measurements below were made on the earlier binaries, which enforced their old input guards (`limits ≤ 1e6`,
`|D| ≤ 2000/10000`, `|v| ≤ 2000`, etc.). To exercise the new range, wide inputs were mapped into the old domain through
exact power-of-two similarity transformations. Multiplication by a power of two only shifts binary64
exponents, so every arithmetic operation and every rounding decision is preserved, and the returned
fields can be mapped back with the inverse powers. This was checked bit-for-bit in the overlap domain for
each family. The maps used were:

| Crate | Length scale `L` | Time scale `T` | Derived scales |
|---|---:|---:|---|
| `velocity` | — | powers of two chosen per case | `v ↦ 2^kv v`, `a ↦ 2^ka a`, `t ↦ 2^(kv-ka) t` |
| `position` | `2^-33` | `2^-7` | `v ↦ 2^-26`, `a ↦ 2^-19`, `D ↦ 2^-33` |
| `scurve` | — | `2^-16` | `v ↦ 2^-32`, `a ↦ 2^-16`, `j ↦ 1` |
| `position_jerk` | `2^-33` | `2^-7` | `v ↦ 2^-26`, `a ↦ 2^-19`, `j ↦ 2^-12` |
| `brake` | `2^-33` | `2^-7` | `v ↦ 2^-26`, `a ↦ 2^-19`, `j ↦ 2^-12` |
| `velocity_state` | — | `2^-10` | `v ↦ 2^-32`, `a ↦ 2^-22`, `j ↦ 2^-12` |
| `position_state` | `2^-40` | `2^-10` | `v ↦ 2^-30`, `a ↦ 2^-20` |
| `position_jerk_state` | `2^-40` | `2^-10` | `v ↦ 2^-30`, `a ↦ 2^-20`, `j ↦ 2^-10` |

The three verdicts used below are:

- **proof slack** — the binary's actual arithmetic is much tighter than the decimal tolerance; the
  constant came from weakening an already-proved bound, or from bounding terms separately with old
  maxima. The fix is a tighter spec constant and proof arithmetic (sometimes also a smaller code padding
  literal where the code deliberately accepts a padded comparison).
- **algorithm / binary64 quantization** — the binary has a real scale-dependent error: cancellation between
  large excursions, or binary64 grid spacing of phase durations/switch times. The bound must grow with
  the scale (and be stated per returned duration or limit product), not be a fixed decimal.
- **unavoidable binary64** — a fixed absolute decimal tolerance is below `ulp(scale)` (for example
  `1e-8` at `1e9` or at `7e12`). No implementation can keep it; it must become relative or ulp-floored.

## Summary of the loose bounds

| Bound in the current specs | Crate(s) | Actual worst seen at wide scale (`EXACT reference`) | Verdict | Tightest justified replacement |
|---|---|---:|---|---|
| `1e-12 · limit` limit allowance (several names) | all | velocity output `1+5.00044e-13` (padding literal); exact-feasible output `1+1.16e-16`; position peak `1+1.06e-16`; scurve peak `1+1.02e-16`; position_jerk peaks `1+1.06e-16` / `1+3.02e-16`; brake and three state crates `1+0` | proof slack, or code padding in `velocity`/`scurve` | per-crate bounds below; `velocity`/`scurve` padding literal is the actual floor |
| feasibility margin `1e-12 · C` | `position`, `scurve` | position boundary accepted at `+5e-14`, rejected at `+1e-13`; scurve accepted at `+5e-13`, rejected at `+1e-12` | proof slack (code uses `5e-14` / `5e-13` padding) | lead decision for position: spec margin `1+8u`, code padding `1+4u`, `P_TOL = 12u·D`; scurve: spec margin `1+8u`, code padding `1+4u`, endpoint tolerance `2⁻⁴⁹Δv = 16uΔv` (`2⁻⁵⁰Δv` target) |
| `max(1e-8, 3e-15 v²/a)` position allowance | `position_state` | max `1.896e-3 m` at `D=4.48e12`; old tolerance failed in 2791/3000 wide cases (up to 6128×) | algorithm/quantization + missing duration term | `4·2^-52·v_max·T` (observed `2.64·2^-52 v_max T`); uniform at `T≤7e3`: `0.00622 m` |
| `max(1e-8, 3e-15 a²/j)` velocity allowance | `velocity_state` | max `1.930e-3 m/s` at `T=5829.8`; old tolerance failed in 1805/2864 cases (up to 5074×) | algorithm/quantization + missing duration term | `4·2^-52·a_max·T` (observed `2.13·2^-52 a_max T`); uniform: `0.00622 m/s` |
| `1e-9 + 1e-14 v_max T` position allowance | `position_jerk_state` | max `1.853e-3 m`, relative `7.16e-16` (6.45u), `3.59·2^-52 v_max T`; no violation of old ptol, but ptol max `0.07 m` | proof slack (coefficient 45·2^-52) | `8·2^-52·v_max·T` (0.0124 m at max); observed lower bound `3.6·2^-52 v_max T` |
| `T_stop = v_max/a_max + 2a_max/j < 3.001e15 s` | `brake` | old binary returns a valid `T=1.000000000001e12 s` stop on an input still in the new limit box | real duration, crude bound | split error branch; raw arithmetic sup `<2e15+2`; accepted branch `T≤7e3`, reject `T_opt>7e3` |
| fixed `1e-8` endpoint/distances (`V_TOL`, `P_TOL`, `end_tol`, `Rest`, state accel/vel) | all | velocity f64 residual `4.88e-4`; position `9.16e-4 m`; scurve `6.67e-4 m/s`; pj `5.87e-4 m`; brake `4.70e-6`/`1.24e-6`; vstate `2.68e-7` accel / `1.93e-3` vel; pstate `3.53e-7` vel / `1.90e-3` pos; pjstate `3.72e-7` vel | unavoidable binary64 / missing scale | scale-aware bounds in each crate below |

## Per-crate analysis

### `velocity`

#### Limit allowance `A_TOL = 1e-12` in `Tolerated`

The code in `rattle/velocity/src/motion.rt` compares `a = (vf-v0)/t_f` with
`a_max * 1.0000000000005` and `a_min * 1.0000000000005`. The literal is
`1 + 563/2^50 = 1 + 5.000444502911705e-13`; the proof in `proofs/Kinematics.antt`
(`upper-pad`, `lower-pad`, `pad_inner = 4e-13`, `pad_outer = 6e-13`) records an
outer allowance of `6e-13`; the spec asks for `1e-12`.

Evidence ran 44,875 `with_duration` cases near `a_max = 1e6`:

- max accepted output `a/a_max = 1 + 5.000444502911705e-13`, achieved, for example, by
  `v0=-252477.65098805487, vf=882617.7492523778, a_max=1e6, a_min=-1e6, t_f=1.1350954002398652`
  (binary output `a=1.0000000000005e6`; exact quotient `a*/a_max-1=4.998224056862455e-13`);
- among 13,448 cases whose exact `a*` is within the limit, the max output excess was only
  `1.164153218269348e-16` (one ulp at `1e6`, about `1.05u`), for
  `(-341936.5355842241, 565152.2814768548, t=0.9070888170610789)`;
- the same behavior maps to `a_max=1e9`: scaled input `a'=976562.5, vf'=953.6743164066314, t'=9.765625e-4`
  returned `a'=9.765625000003906e5`, rescaling to `a=1e9(1+4e-13)`.

Verdict: the `1e-12` spec bound is proof slack; the `5.00044e-13` value is the code's own padding, not a
rounding requirement. The exact subtraction/division path needs about `3u` of padding to accept every exact
feasible quotient (`fl(vf-v0)` and `fl(delta/t_f)` each contribute at most `u`; multiplication of the limit
by the padding contributes another rounding). Proposed change: in `motion.rt` use padding `1 + 2^-51`
(`1 + 4u = 1 + 4.44e-16`, a representable binary64 literal), set `A_TOL`/`Tolerated` to `2^-50`
(`8u = 8.88e-16`), update `padding`/`padding-val` and `pad_inner`/`pad_outer` in `specs/Lib.antt` and
`proofs/Kinematics.antt` (the current `quotient_error = 1e-15` and `pad_inner/outer` are also far larger
than the `u` rounding of `b * padding`). If code padding is left unchanged, the tightest honest spec
constant is `6e-13` (the proof's `pad_outer`), still 1.7× smaller than `1e-12`.

#### Final velocity tolerance `V_TOL = 1e-8`

The spec `Reaches` computes `v0 + a*t - vf` in binary64 and compares with absolute `1e-8`. On wide scaled
cases (3000 fastest cases with `a` in `[1e6,1e9]`, `V_s=2^-23`, `A_s=2^-10`), 316 cases exceeded `1e-8`.
The maximum observed f64 residual was `4.8828125e-4` (exactly one ulp of `vf=-3.744746724090e12`) for
`v0=0, vf=-3744746724090, a_max=600858928.286` (scaled binary output
`c190 ok 7.607815767121863e-1 -5.867762971542969e5 -4.464085965263843e5`; exact rational product residual
also `2.5146e-4`). At `1e12` one ulp is already `2.4e-4`, so `1e-8` is about `0.084 ulp` at `1e9` and
much less at the largest accepted displacement/velocity change.

Verdict: unavoidable binary64 resolution. Proposed replacement: a scale-aware tolerance in
`specs/Lib.antt` (`Reaches`) and `proofs/Kinematics.antt` (`endpoint`), namely
`|v0 + p.a·p.t - vf| < max(1e-8, 8u·max(|v0|, |vf|))`, with the underflow term `Cη` retained; the
proof's `balanced` bound in `proofs/Arithmetic.antt` changes from the absolute `21/1e10` to a relative
multiple of `|vf-v0|` (plus tiny). The earlier `4u` proposal fails on 196 of 1,000,000 wide cases
(worst `5.5u`): subtraction, division and multiplication each cost at most `u·|Δv| ≤ 2u·V`, and the
last sum at most `u·V`. `8u` covers that while removing the unusable fixed decimal.

### `position` (rest-to-rest, velocity/acceleration limits)

#### Peak velocity allowance `k r ≤ (1 + 1e-12) v_max`

In 2466 wide trapezoid/triangle cases (`L=2^-33,T=2^-7`), exact rational replay of `k r` gave a maximum
relative excess of `1.0635368399504585e-16` (`0.958u`), for `D=19662167029.2, v=4953204.14724,
a=19565403.9816`. The proof `Fast.antt` (`triangle-profile`/`trapezoid-profile`) already carries relative
estimates: its triangle chain uses `12u` in the squared peak and `2u` on the drive bound, and the
trapezoid chain uses `2u` on `v/a`, so the existing estimates support about
`1 + 10u ≈ 1 + 1.11e-15` on the peak velocity once `margin` in `proofs/Profiles.antt` is replaced by the
actual derived constant instead of `1 + 1e-12`. The observed value is below `1u`; tightening the triangle
sqrt/quotient constants further could approach `2u`, but `10u` is the tightest value already latent in the
current proof.

Verdict: proof slack. Change `specs/Lib.antt` `Limits` and `proofs/Fast.antt`/`Profiles.antt` from
`1+1e-12` to the derived constant (e.g. an exact rational `1 + 10·2^-53`); no code change is needed.
Keeping `1+1e-12` permits `1e-3 m/s` at `v_max=1e9`.

#### Feasibility margin `1e-12 · C` in `Feasibility`

The code in `rattle/position/src/motion.rt` computes `half = 0.499999999999998 * t`, rounds
`r = min(half, v/a)`, then `upper = capacity * 1.00000000000005` (`1 + 4.9960036108132044e-14`, the
binary64 value of the decimal literal). The proof's `margin` is `1+1e-12`; its own `Threshold.outer`
chain (`ch.1` with `90ε` and `pad_hi` with `460ε`, where `ε=2^-53`) yields
`(1+90ε)(1+460ε) ≈ 1+550u = 1+6.108e-14`.

Evidence at the new extreme `t_f=7000, v=1e9, a=1e9` (`C=6.999e12`, scaled by `L=2^-33,T=2^-7`) found the
binary accepted `D=C(1+5e-14)` and rejected `D=C(1+1e-13)`; exact reconstruction of the code's float
operations on that case gives `upper/C - 1 = 4.995133233319045e-14`. The old `1e-12` margin is 20× larger
than the code's actual boundary; `C·1e-12 = 6.999 m`, while the observed boundary is about `0.35 m`.

Verdict: primarily proof slack, with a further code-side bias. Review found the earlier proposal
(margin `1+16u`, `P_TOL = 4u·D`, code padding `1+2^-49`) inconsistent: it accepts `D=C(1+12u)`
and then misses it by more than `4u·D`. **Lead decision:** use a smaller code padding with a wider
spec margin above it and `P_TOL` at least that margin, so `None whenever` holds: change the code to
`half = 0.5 * t` and padding `1 + 2^-51` (`1 + 4u ≈ 1 + 4.44e-16`), set the spec feasibility margin
to `1 + 8u = 1 + 2^-50`, and set `P_TOL(D) = max(1e-8, 12u·D)`. With padding `4u` the actual
acceptance boundary at the extreme is `C(1+3.44u)`, below the `8u` margin (so `None` holds whenever
`D > (1+8u)C`), and the largest accepted error is below `8u·C < 12u·D`. Redo `Area`/`Threshold`
estimates with the small `Half` error. A zero-margin exact dyadic comparison of `D` against `C` is
possible in principle but is a new algorithm and proof, not a constant tweak.

#### Distance tolerance `P_TOL = 1e-8` in `Reaches`

Exact rational replay of the returned profile on 2466 wide fastest cases (and 2000 `with_duration` cases)
showed errors far above `1e-8`:

- fastest: max absolute `9.155998520316034e-4 m` at `D=4.780277697730e12, v=991396843.163,
  a=40236245.0979` (about `0.938 ulp(D)`); max relative `3.0328797546961695e-16 = 2.73u`; max error/ulp
  `2.41`;
- `with_duration`: max absolute `6.629764890053352e-4 m` at `D=3.31461750070197e12,
  v=822636071.201, a=34480934.8703, t=4231.69`; 1953/2000 cases exceeded `1e-8`.

The proof `Fast.antt` already has internal relative distance estimates (for example `triangle` proves a
`Rel (12ε)` bound, `ε=2^-53`; the trapezoid chain is of the same order), so changing the contract from
`1e-8` to a relative bound is a spec/proof edit rather than a new rounding analysis. A conservative
tightened contract is `|k r (t-r) - D| < max(1e-8, 12·2^-53·D)` (about `0.0093 m` at `D=7e12`). The
observed worst relative `2.73u` is below `4u`, so after tightening the `Roots`/`Speed-quotient` error
constants in `Profiles.antt`/`Roots.antt` (the current sqrt estimate uses `9u`; correctly rounded sqrt
needs about `u`) a faster-move target is `max(1e-8, 4u·D)`; the combined `with_duration` bound needs
at least the `8u` feasibility margin and uses `max(1e-8, 12u·D)` per the lead decision. The
`with_duration` proof `Fixed.antt` `accepted` uses the same absolute `1e-8`; update its `Reaches`
tolerance too.

Verdict: the old fixed absolute tolerance is unusable at the new scale (too tight), while the arithmetic
error is genuine binary64 rounding (not a bad algorithm). `1e-8` must become relative/floored.

### `scurve` (jerk-limited velocity)

#### Peak acceleration allowance `peak_tol = 1e-12`

Across 948 wide fastest cases and the `with_duration` boundary cases, the maximum exact rational peak
excess `|k|r/a_max - 1` was `1.0151210545253749e-16` (`0.914u`), for
`v0=0, vf=308848280.51, a=1660306.83095, j=821938.69001`. `specs/Lib.antt` uses the same `peak_tol` for
both the peak guarantee (`Accepts`) and the feasibility contract (`Feasible`/`Infeasible`). In
`proofs/Fastest`/`Rate`/`Bounds` the `Tri` estimate bounds `j r²` within `8u` of `dv` and `dv` within `3u`
of `a²/j`; the resulting peak bound is about `(1+6u)a_max`, and the trapezoid branch only needs the
rounding of `a/j`, about `2u`. The observed error is within `1u`.

Verdict: proof slack, but changing the constant requires changing the feasibility margin together,
because `Infeasible` is stated as `(1+peak_tol)·C`. Proposed change: set `peak_tol` (and the feasibility
margin) to `8u = 2^-50 ≈ 8.88e-16` in `specs/Lib.antt`, update `Accepts` in the same file and the
`Tri`/`Trap`/`Rate`/`Bounds` constants; the tightest directly justified from the current `Tri` estimate is
`~6u` on peak and `8u` on feasibility. With the code change below, the peak allowance itself can be
`4u` if the `Tri` budget `8u` is tightened to `2–3u`.

#### Feasibility margin `1e-12 · C`

`motion.rt` computes `cap = j_max * 1.0000000000005` (again the binary64 literal `1 + 5.0004445e-13`)
and accepts `m = dv/(r(t-r)) ≤ cap`. The proof's `Feasible`/`Infeasible` use `peak_tol=1e-12`. At the new
extreme `t_f=7000, a=1e9, j=1e6` (`C=6e12`, scaled with `V_s=2^-32,A_s=2^-16,J_s=1,T_s=2^-16`), the
binary accepted `dv=C(1+5e-13)` and rejected `dv=C(1+1e-12)`; the code's actual margin is the padding
literal `5.00044e-13`, i.e. `~3 m/s` at `C=6e12`, versus the spec's `6 m/s`.

Verdict: proof slack plus an unnecessarily large code padding literal. Lead decision (same shape as
position): change `motion.rt` padding to `1 + 2^-51` (`1 + 4u`; covers the rounding chain with margin
below the spec margin), set the spec `Feasible`/`Infeasible` margin to `1 + 8u` (`1 + 2^-50`), and
recalibrate `Rate`, `Bounds`, `Candidate`. The review noted that margin `8u` equals the old endpoint
tolerance `2^-50·Δv`, leaving no room when `k` is clamped at the boundary; the spec therefore uses the
looser derived endpoint tolerance `2^-49·Δv = 16u·Δv` (plus the underflow term) and marks
`2^-50·Δv` as a tighter target for later proof/parameter tightening. The resulting margin is
`~0.006–0.01 m/s` at `C=6e12`, instead of `6 m/s` (and the current `1.0000000000005` `3 m/s`).

#### Endpoint tolerance `end_tol = 1e-8` and internal `Accepts ≤ 5e-9`

Exact replay of the returned `k r (t-r)` on 948 wide fastest cases gave a maximum absolute endpoint error
of `6.673873519242879e-4 m/s` at `v0=0, vf=3573642240880, a=815118358.632, j=521780.069277` (3.25 ulp
of `vf`), and a maximum relative error of `5.002004818480474e-16 dv = 4.51u·dv`. The binary output for
that case was `c821 ok 9.07346804363103e-2 2.383709119547462e-2 5.21780069277e5 8.320534231327473e2 0`
(scaled): the exact rational residual is `-6.6738735e-4` in wide units. At `dv=7e12` the old `1e-8` is
about `1.0e-5 ulp`.

The proof already knows the relative bound: `proofs/Rate.antt` proves
`|m·(r(t-r)) - dv| ≤ 2^-50·dv + 2^-900` (`2^-50 = 8u`), which is only 1.8× the observed `4.51u`.
Verdict: fixed absolute tolerance is unusable; the needed replacement is relative. Change `specs/Lib.antt`
`end_tol` to `|v0 + k r(t-r) - vf| < 2^-49·|vf-v0| + 2^-900` (`16u·Δv`; `2^-50·Δv` is a tighter
target) so the `8u` feasibility margin plus boundary rounding fits, and replace `Accepts`'s absolute
`5/1e9` by the same formula. The proof fields `Rate`, `Accepts`, `Bounds`, `Candidate`, `Optimal` then
use the relative inequality; no arithmetic code change is needed for the endpoint, only the new duration
rejection/result protocol.

### `position_jerk` (7-phase rest-to-rest position)

#### Peak limits `A ≤ (1+1e-12) a_max`, `W ≤ (1+1e-12) v_max`

In 3000 wide cases (`L=2^-33,T=2^-7`, limits `[1e6,1e9]`), exact rational replay found max relative
excesses `A/a_max - 1 = 1.0575832110851372e-16` (`0.952u`) and `W/v_max - 1 =
3.0164749154449463e-16` (`2.72u`), with `A` and `W` the exact profile `k r` and `k r(r+h)` (`k=j_max`).
The spec `Valid` uses a common `tolerance = 1+1e-12`. The proof `Optimality.antt` (`valid_of_nearby`)
actually proves the peaks through `Nearby` with `sigma = 1+2^-49 = 1+16u`: `j r ≤ sigma^5 a` and
`j r(r+h) ≤ sigma^4 v`, i.e. allowances `sigma^5 ≈ 1+8.88e-15` and `sigma^4 ≈ 1+7.11e-15`. The spec is
therefore about 100× looser than the proof already available. (The `Nearby` proof's `sigma` itself comes
from `Candidate.antt` constants `e_vel=27/2^56`, `e_dist=35/2^56`, and is conservative compared with the
observed `2.7u`; reducing it to `1+2^-50` would give peak bounds near `1+4u` to `1+5u` after tightening
`Roots`/`Candidate` error estimates.)

Verdict: proof slack. Replace `tolerance` in `specs/Lib.antt` `Valid` and in
`proofs/Optimality.antt` (`peak_a`, `peak_v`) by the exact `sigma^5`/`sigma^4` (or one exact rational
`sigma^5` for both fields). To approach the observed `3u`, also tighten `sigma` and the `e_vel`/`e_dist`
budgets in `Candidate.antt`/`Roots.antt`; the code itself is closed-form and needs no peak change.

#### Distance tolerance `|W(R+c) - D| < 1e-8`

Exact replay over the same 3000 wide cases: max absolute error `5.870684946232242e-4 m` at
`D=2713587115110.0, v=997108207.4, a=557003358.289, j=67960962.5847` (case `c518`; scaled binary
output `c518 ok 2.9924810928701508e-2 0 2.1201533224520396e1 1.6592031881030274e4 3.1590311731095437e2 0 0`),
max relative `7.163642623503773e-16 = 6.45u`, max error/ulp `5.78`. Thus the fixed `1e-8` fails at
`D` near `1e12`, while `proofs/Optimality.antt` derives `dist_q` from `Nearby` with
`j≤sigma^3 j'`, so it already proves a relative distance error `≤ (sigma^3-1)D ≈ 5.33e-15 D = 48u·D`
(`0.037 m` at `D=7e12`). That is a real scale-aware bound; the observed worst is `6.45u·D`, so a
tightened `Candidate`/direct-distance estimate can reach about `8u·D` (`0.0062 m` at `D=7e12`).

Verdict: fixed absolute tolerance unusable; error is real relative binary64 rounding from the nearby-limit
proof (quantization/closed-form rounding). Proposed change: in `specs/Lib.antt` `Valid`, replace
`1/1e8` by `(sigma^3-1)val d` (or `max(1e-8, 8u·val d)` if `Candidate` is tightened) and in
`proofs/Optimality.antt` `valid_of_nearby` replace `diff_hi/diff_lo` absolute `1e-9` with the same
relative `s3-1` bound; keep a tiny underflow floor. The `dist_err` proof's old `d≤2000` conclusion then
becomes scale-relative and no longer forces a fixed `1e-8`.

### `brake`

#### Limit allowance `1 + 1e-12`

Two batches (5000 random wide states plus 3707 targeted headroom-boundary states, limits `[1e6,1e9]`,
scaled by `L=2^-33,T=2^-7`) were replayed exactly in rational arithmetic. The maximum observed peak
`|a|/a_max - 1` and `|v|/v_max - 1` was exactly `0` in every sampled case: the downward contraction
`TIME_SCALE = 0.9999999999999991` plus the code's construction keeps the acceleration endpoints below
the limits and the velocity peaks at or below the velocity limit. The proof `Envelope.antt`/`Final.antt`
uses `tol = 1+1e-12` in `phase_limits`/`WithinLimits` because its conservative `RampError` upper bound
allows a small positive overshoot (`p_eff ≤ p + 22u·a_max` from the current bookkeeping, far below the
`1e-12` slack), not because the binary ever reaches it.

Verdict: proof slack; the tightest observable bound is `1` (no overshoot). Proposed change: replace
`allowance` by `1` in `specs/Lib.antt` `phase_limits`/`WithinLimits`, and in the proof `Envelope.antt`/
`Normal.antt`/`Final.antt` use the downward bias of `TIME_SCALE` (the multiplication path has
`TIME_SCALE < 1 - 8u` against at most two `u` roundings) to prove `p_eff ≤ p ≤ a_max` and the monotone
velocity envelope; if one wants to avoid redoing that sign/monotonicity step, the existing estimate
`1 + 22u` (`≈1+2.44e-15`) still cuts the `1e-12` slack by ~400×. The exact `1` bound remains a target
until that proof is written (the spec says it is proposed, not yet written).

#### Rest tolerances `|v_end| < 1e-8`, `|a_end| < 1e-8`

Exact rational replay of wide profiles (limits `[1e6,1e9]`) gave maximum endpoint residuals
`|v_end| = 4.701939456788438e-6` (at `v_max=1e9, a_max=1e7, j=1e9`, state
`v0=-244653959.44921392, a0=-122910163.52513914`, scaled output
`c362 ok 1.7414854081409048e-1 2.4414062500000000e3 0 0 7.8124975560075638e-2 -2.4414062500000000e3 0 0 -7.3718808835110394e-14 -2.8421709430404007e-13`)
and `|a_end| = 1.244607233275019e-6` (at `v0=322290752.05610466, a0=999999834.3209155, a_max=1e9,
j=1e9, v_max=1e9`, output `c1358 ok 1.4896892428628225e-2 -2.4414062500000000e5 0 0
7.0843937229960827e-3 2.4414062500000000e5 0 0 5.5067062021407764e-14 2.5011104298755527e-12`).
Those are `~42u·v_max` and `~11u·a_max`, respectively; both vastly exceed `1e-8` (at `v_max=1e9` one
ulp is `1.19e-7`, and the proof already derives the relative terms `75u·v` and `22u·a` in
`Envelope.antt` `CoordBounds`, lines using `vf_abs` and `af_abs`; the old `75*u*1e6 + 2e-10 < 1e-8`
replacement is what forced the constant to be fixed).

Verdict: unavoidable fixed decimal is too tight; the residual is real contraction/rounding scale.
Review verified that the tighter constants `44u·v_max` and `12u·a_max` fail on a wider sample
(102/144,662 and 12/144,662 valid states, up to about `48u` and `13u`). Proposed change: in
`specs/Lib.antt` `Rest` replace `1e-8` by the derived looser scale-aware limits
`|v_end| ≤ 75u·v_max + 4η·max(1, v_max)` and `|a_end| ≤ 22u·a_max + 4η·max(1, a_max)` (the
limit-scaled underflow terms cover subnormal durations), and mark `42u·v_max`/`44u·v_max` and
`11u·a_max`/`12u·a_max` as tighter targets for later proof/code tightening; update
`Normal.antt`/`Envelope.antt` `normal-rest` to pass the relative bounds, and keep the near-rest
`k=2^650` scaling proof with its `4η` absolute term.

#### Duration cap and `T_stop`

The old binary can be run directly on an input that is already inside the new limit box:
`brake 1e6 0 1e-6 1e-6 1e6` returns `d1=0.9999999999999991, d2=9.9999999999999915e11,
d3=0.9999999999999991`, summed `T = 1.000000000001e12 s` (output
`long0 ok 9.9999999999999911e-1 -9.9999999999999995e-7 9.9999999999999915e11 0
9.9999999999999911e-1 9.9999999999999995e-7 0 0 1.7500370740899200e-9 0`). That is a valid state with
`T_opt > 7e3`, so the new contract must return `ErrorTrajectoryDuration`; the duration error is not a
proof artefact. The proof's `T_stop < 3.001e15` is crude: maximizing `v_max/a_max + 2a_max/j` over
`v_max, a_max ≤ 1e9` and `j ≥ 1e-6` puts `v=1e9,j=1e-6` fixed and the convex function of `a` at an endpoint,
giving supremum `2e15+1` (at `a=1e9`; the `a=1e-6` endpoint gives `1e15+2`), so the current
`3.001e15` bound is at least 1.5× loose. Even with the state condition `a0² ≤ 2j(v_max-|v0|)`, a state
with `v0=v_max=1e9, a0=0, a_max=j=1e-6` reaches `T_opt ~ 1e15`, so a tighter bound is still far above
`7e3`. Proposed change: keep the real `T_opt ≤ T_stop` theorem and tighten `Time.antt:cap-bound` to
`<2.001e15` (or add the state-aware `|a0|/j + t_r(v_max)` bound); in `specs/Lib.antt` split `Duration`
into the real theorem and the solver contract: return `ErrorTrajectoryDuration` if the real least stop
time exceeds `7e3` (or use a proved rounded threshold with margin), and prove `T≤7e3` on the accepted
branch. `check_range` must stop returning `empty()` for invalid input and the result type/binary protocol
must carry `ErrorInvalidInput`/`ErrorTrajectoryDuration`.

### `velocity_state` (jerk-limited velocity from any state)

The solver uses exact dyadic search in `nat.rt`; its returned durations are adjacent binary64 words
bracketing the exact ramp times. Its errors are therefore pure binary64 grid quantization (plus the
fixed checks in `specs/Checks.antt`).

#### Acceleration cap `(1+1e-12) a_max`

Review corrected this section's earlier exact-`a_max` proposal: exact `|a| ≤ a_max` is **false**.
Each ramp time is rounded down separately, so when the end state sits at `±a_max` the exact end state
passes the limit if the first ramp loses more than the last; the built binary violated it on 163/2226
wide cases, worst excess `2.93u·a_max`. **Lead decision:** the state crates use the relative allowance
`(1 + 2⁻⁵¹)·limit` (`1 + 4u`; each ramp time is within one ulp) on both `|a|` and `|v|`. Keep the code,
change `Checks.Physical` `cap` to `(1+2^-51) a_max`, and update `Bridge.physical`/proof estimates to
justify it (the old `1+1e-12` was loose proof slack, not the true bound).

#### Final acceleration error `< 1e-8`

Maximum observed exact final acceleration error wide was `2.6813269941348904e-7` (at
`a_max=8.623e8, j=5.632e6`; case `c1354`, scaled output
`c1354 ok 2.8075712325216123e-1 4.7922213504282191e-2 7.7305916393934276e-2 -1.3749522784130859e3 -2.5169247152601820e1 -9.9301115396022752e1`),
relative `3.11e-16 = 2.80u`. The proof's `delta a=5e-16·a` is `4.50u·a` and already covers it; the old
`small=1e-8` is below one ulp at `a_max=1e9` and fails (the sample had cases above `1e-8`). Verdict:
unavoidable binary64 resolution. Change `Checks.Physical` `small` to a scale-aware bound such as
`2^-51·a_max` (`4u`, `3.83e-7` at `1e9`), and in `Bridge.antt` replace `delta=5e-16 a`/`timeBound` with
the exact `Rounded` spacing bound `2^-52·r` (or retain `5e-16 a` as the safe coefficient). No code
change beyond the new duration-error result.

#### Final velocity error `max(1e-8, 3e-15 a_max²/j_max)`

This is the largest failure in the state crates. In 2864 wide cases with accepted total time `≤7e3`
(returned duration*), 1805 had final-velocity error above `1e-8`; the maximum observed exact error was
`1.9302124560228897e-3 m/s` at `a=8.4675e8, j=8.168e6, T=5829.8` (case `c282`, wide state
`v0=0, a0=-207500250.112, vf=5101166365234.46, af=633587668.781, a_max=846750420.472, j_max=8168240.22559`,
scaled output `c282 ok 1.2604204113228348e-1 5.8133522352609566e0 2.5484895638363290e-2
1.9941992738256836e3 1.1877078482030095e3 1.5105907172703738e2`). At that case the old formula's tolerance
was `1.943e-8` (because `a_max²/j_max` was only `6.5e6` while `T` was long), so it missed by 5074×.
The error is `max 2.134·2^-52·a_max·T = 4.27u·a_max·T`; the old formula's `a²/j` term was derived for
short ramps and the old proof had an explicit `a·h≤4000` hold cap (removed by the wide input range).
The observed error is a real long-hold/ramp quantization error.

Verdict: algorithm/binary64 quantization; the proof lacked the duration-capped term. Proposed change:
replace the `tol` in `specs/Checks.antt` (`Physical`) and `Bridge.physical` by a scale-aware bound
`|v(T)-vf| ≤ 4·2^-52·a_max·T + 8·2^-1074·max(1, a_max)` (`8u·a_max·T` with a limit-scaled underflow
term; `0.00622 m/s` at the extreme `a_max=1e9,T=7e3`) or the per-instance returned duration. Review
found the fixed `4η` underflow term fails for subnormal durations (`vstate 0 700000 1e-310 700000
700000 1` has final velocity error `2.13e-318`, about `10⁵×` the fixed term), because the error is
`a_max·2^-1074`. In `Bridge.antt` replace `holdError`'s old `a*t≤4000`/absolute `1e-10` and `squares`'
`a+a+a` with `2a` and use `Rounded`: each ramp contributes at most `u·a·r`, hold at most `u·a·h`, and
total phase time is bounded by the new `T_HI=7e3` (update `timeBound` from `2.2e12` accordingly).
Code only gains the duration rejection/error result.

### `position_state` (acceleration-limited position from any state)

The solver has the same exact dyadic search structure and the same three bounds as `velocity_state`.

#### Velocity cap `(1+1e-12) v_max`

Review corrected this section's earlier exact-`v_max` proposal: exact `|v| ≤ v_max` is **false**.
Separately rounded ramp times make the exact end velocity pass `±v_max` when the start sits at the
limit; the built binary violated it on 195/2336 wide cases, worst excess `2.41u·v_max`. **Lead
decision:** use the relative allowance `(1 + 2⁻⁵¹)·limit` (`1 + 4u`) on both `|a|` and `|v|`. Change
`Checks.Physical` `cap` to `(1+2^-51) v_max` and update `Bridge.physical` to justify it (the
old `1+1e-12` was loose proof slack).

#### Final velocity error `< 1e-8`

Max observed wide error `3.5306579871804415e-7` at `v_max=9.954e8` (case `c2237`, wide
`D=4.67907050885268e12, v0=-782984690.536, vf=-924325851.126, v_max=995400520.011, a_max=3437355.29604`,
scaled output `c2237 ok 5.0524433979099348e-1 4.5171382791672956e0 5.4539976896576836e-1
3.2781174621963500e0 4.2555898370234706e0 -8.6084553145430953e-1`); 704/3000 cases exceeded `1e-8`;
relative `3.55e-16 = 3.19u`. Proof `delta=5e-16·v_max` covers this; replace `small=1e-8` in
`specs/Checks.antt` by `2^-51·v_max` (`4u`) and update `Bridge.physical`.

#### Position allowance `max(1e-8, 3e-15 v_max²/a_max)`

In 3000 wide cases, 2791 exceeded the old tolerance; max exact displacement error `1.8955926274205825e-3 m`
at `D=4.4784610297674e12, v0=-547925460.499, vf=-674028710.082, v_max=930318898.798,
a_max=279769113.173` (case `c1978`, scaled output
`c1978 ok 5.1599620513980860e-3 4.6992412031735684e0 5.6001382498147715e-3 2.6680861775684355e2
4.0731365786699811e0 -6.2773815363831831e-1`). The ratio to the old tolerance reached 6128× (because
`v²/a` can be small while the long duration/hold at high jerk still accumulates `u·v·T`), and the max
relative error was `4.23e-16` at the worst absolute case (`2.64·2^-52·v_max·T = 5.28u·v_max T` across the
sample).

Verdict: algorithm/binary64 quantization plus missing duration cap; same proof fix as
`velocity_state`: replace `tol` in `Checks.Physical` by
`4·2^-52·v_max·T + 8·2^-1074·max(1, v_max)` (or per-instance returned duration; `0.00622 m` uniform
at `T=7e3`), and in `Bridge.antt` replace `holdError` old `a*t≤10000`, absolute `1e-10`/`3e-12`,
`H≤1.1e10`, `timeBound≤2.2e12` with relative duration-capped bounds (`h,r,s≤7e3`, `2a` in `squares`).
Review found the fixed `4η` term fails for subnormal durations (`pstate 1e-310 700000 700000 700000 1`
has position error `2.13e-318`, about `10⁵×` the fixed term), so the underflow term must scale with
the limit. The final velocity bound likewise uses the scaled term `8·2^-1074·max(1, v_max)`. Code
only gains the duration error/result.

### `position_jerk_state` (jerk-limited position between moving states)

The solver is exact dyadic search (`nat.rt`); the old spec checks are in `specs/Checks.antt` and the
proof defect bounds in `Bridge.antt` (`unit=1/2^52` in `Words.antt`).

#### Acceleration/velocity caps `(1+1e-12)`

Review corrected this section's earlier exact proposal: exact `|a| ≤ a_max` and `|v| ≤ v_max` are
**false** because ramp times are rounded separately. **Lead decision:** the state crates use the
relative allowance `(1 + 2⁻⁵¹)·limit` (`1 + 4u`) on both `|a|` and `|v|`. Change `Checks.Physical`
`cap` and `capv` to `(1+2^-51) a_max` and `(1+2^-51) v_max`, and update `Bridge.physical` widening and
`q2`'s bounds to justify them. The old `1+1e-12` was loose proof slack.

#### Final velocity tolerance `2e-9`

Max exact wide error `3.721184213212748e-7` at `v_max=9.126e8` (case `c981`, wide
`D=-274665736273.501, v0=695939851.985, vf=399617301.235, v_max=912640761.706, a_max=991706397.097,
j_max=14998494.2326`, scaled output `c981 ok 1.0113410333627358e-2 0 2.8636727572399173e-1
9.1345222520500449e-3 0 -1.4646967024023437e4 -2.4980703189930939e-1 3.7217261384706990e-1 0`);
522/1000 cases exceeded `2e-9`. Relative to `v_max`, the observed error is `4.08e-16 = 3.67u =
1.84·2^-52·v_max`. The proof `Bridge.antt` proves `|q2-vf| ≤ Δ = 8·2^-52·v_max + 1e7 tiny` (using
`unit=2^-52`; old `Δsmall` converted this to `2e-9` using the old `v_max≤1e6`). Verdict: fixed decimal
is too tight; error is real binary64 grid quantization of the rounded rise/hold/cruise words. Proposed
change: in `specs/Checks.antt` replace `vtol=2e-9` by
`8·2^-52·v_max + 1e7·2^-1074·max(1, v_max)` (about `1.78e-15·v_max`, `1.78e-6` at `1e9`, with the
underflow term scaled by the limit), and in `Bridge.antt` delete `Δsmall`/`end_lo/end_hi`'s fixed
`2e-9`; if the proof's `Δ=8unit V` defect factor is tightened to `2unit V` (the observed `1.84unit` is
already below 2), the bound becomes `2·2^-52·v_max + 1e7·2^-1074·max(1, v_max)`, matching observation.

#### Position tolerance `1e-9 + 1e-14·v_max·T`

In 1000 wide cases the max exact displacement error was `1.8532972485767395e-3 m` (case `c776`, wide
`D=2457392735979.65, v0=-471082212.232, vf=57811594.3721, v_max=556497018.871, a_max=540021482.624,
j_max=14775135.0968`, scaled output `c776 ok 8.1440788923333434e-3 0 4.3048150035090860e0
5.6734554704117026e-3 0 1.4428842867968749e4 2.2349856735487701e0 5.3841242913249682e-2 0`), with
relative error `7.54e-16` (`6.79u`) and ratio to `2^-52·v_max·T` `3.586`, i.e.
`3.586·2^-52·v_max·T = 7.17u·v_max·T`. All 1000 stayed below the
old ptol in this sample, but the old coefficient `1e-14 = 45·2^-52 = 90u` is 12.5× the observed maximum
and the absolute floor makes the bound `0.07 m` at `v_max=1e9,T=7e3` (larger than small target
distances).

Verdict: proof slack/proof crude constant. In `Bridge.antt`, `slack = (1/1e14)·v·t + 1e-9` comes from
`δ≤8unit V` defect terms and the very loose `best≤2t` step (`Core` c15/c16); with the defect tightened to
`2unit V` and `unit·v·best` used directly, the slack can be reduced to `8·2^-52·v_max·T` (about
`0.0124 m` at max; the observed lower bound `3.6·2^-52·v_max·T` says no valid bound can be much below
`4·2^-52·v_max·T = 0.0062 m`). Remove the `1e-9` floor and use the limit-scaled underflow term
`8·2^-1074·max(1, v_max)`; review showed the fixed `8η` fails for subnormal durations (`pjstate
1e-310 700000 700000 700000 1 1` has position error `2.13e-318`, about `5×10⁴×` the fixed term), since
the error is `v_max·2^-1074`. Change `specs/Checks.antt` `ptol` and `Bridge.antt` `Core`/`physical` to
`8·2^-52·v_max·T + 8·2^-1074·max(1, v_max)`. Code needs only the new duration rejection (and parser
error protocol); its exact search itself already gives the returned fields.

## Shared specs and crates without binaries

- **`library-and-online-loop` / `limits-and-durations`:** the `(1+1e-12)` limit allowance in their
  guarantees uses the per-solver tight relative allowances from the solver specs (state crates
  `(1+2⁻⁵¹)·limit`; position `1+10u` peak; scurve `1+8u` peak; brake target `1`); the library spec notes
  that `(1+1e-12)` times an *input* limit is not enough when the input is already an effective limit, and
  that `E_v`/`E_p`/`E_a` are stated scale-aware functions rather than `1e-8`. The capacity feasibility
  margin in the library text carries the same `position`/`scurve` scale-aware margin (position `1+8u`
  with `4u` padding and `P_TOL=12u·D`; scurve `1+8u` with `4u` padding and endpoint `16u`). Sample
  times whose exact state overflows binary64 return `ErrorInvalidInput` instead of leaving an unbounded
  `t` range.
- **`position-jerk-general`:** its [binary](../rattle/position_jerk_general/NOTES.md) (2026-12-23) proves a relative
  `2⁻⁴³` for the speed limit and both end errors, wider than the other crates' few units of `2⁻⁵²`, and `2⁻⁵² T*` for
  the duration.
- **`sync-ndof` / `many-axes-modes`:** no verified binary yet. Their prose
  should inherit the same rules: no fixed `1e-8`/`2e-9` endpoint decimal at wide scales; use
  `max(1e-8, c·u·scale)` or the relative terms above, and the same `ErrorInvalidInput` /
  `ErrorTrajectoryDuration` split. The `1e-36`/`1e-30` Decimal thresholds in general references are
  scale-blind and need the same review when a binary is built.
- **Duration accuracy bounds** (`2^-51 T*`, `2^-52 T*`, `8·2^-52 T*`, `η`) are not loose under the new
  range: the `7e3 s` cap makes them strictly tighter (e.g. `8·2^-52·7e3 = 1.2434e-11 s`). They should be
  left as they are.

## Evidence reproducibility notes

The exact checks behind the numbers above are deliberately simple to reproduce:

1. Feed whitespace rows to the binary at `/work/rattle/bazel-bin/<crate>/<crate>_cli` in the rattle compose
   service of project `verified-trajectories` (main checkout's bind mount supplies `/work` and the
   `rattle-bazel-cache` volume supplies the binaries). All tests used batch stdin and one output line per
   case.
2. Parse each decimal with Python's round-trip `float`, convert fields with
   `Fraction.from_float` (after the inverse power-of-two map in the table above), and evaluate the exact
   real polynomial from the corresponding spec:
   - `velocity`: `a·t` and `v0+a·t`;
   - `position`: `k r (t-r)`, peak `k r`, capacity `a·min(t/2,v/a)·(t-min(t/2,v/a))`;
   - `scurve`: `k r (t-r)`, peak `|k|r`, capacity `j·min(t/2,a/j)·(t-min(t/2,a/j))`;
   - `position_jerk`: `x=((k r)(r+h))((2r+h)+c)`, peaks `k r` and `k r (r+h)`;
   - `brake`: four-phase exact affine acceleration/quadratic velocity integration;
   - `velocity_state`/`position_state`/`position_jerk_state`: exact rule from `specs/Checks.antt`
     (`p=b+j r`, `f=p-j s`, etc.; for `position_jerk_state`, the 7-phase formulas `p1=v0+k r1(r1+h1)`,
     `p2=p1-k r2(r2+h2)`, and the trapezoidal integral above).
3. Compare the exact fraction against the spec bound/ulp computed with `Fraction.from_float` and
   `math.ulp`. The observed maxima in the summary table are the maxima over the batches described in
   each section (batches were generated with fixed seeds and not cherry-picked; representative cases are
   quoted verbatim).

The sample sizes were 44,875 `velocity` `with_duration` cases, 3,000 `velocity` fastest cases, 2,466
`position` fastest and 2,000 `position` `with_duration` cases, 948 `scurve` cases, 3,000
`position_jerk` cases, 8,707 `brake` states, 2,864 `velocity_state` cases, 3,000 `position_state` cases,
and 1,000 `position_jerk_state` cases (the dyadic-search cases are slower, so fewer were run).

## Closing

The large `3e9` allowances for the state crates are not just over-conservative: at the new range the
old formulas (`3e-15·v²/a`, `3e-15·a²/j`) are not even valid because the `7e3 s` duration cap permits
long holds/ramps whose quantization error scales as `2^-52·limit·T`; the binaries actually miss by
`1e-3` to `2e-3`, not `1e-8`, and the correct replacement is a relative/ulp-floored, duration-aware bound
of order `8u·limit·T` (uniformly `~0.006` at the extreme). The `1e-12` limit/feasibility constants are
mostly proof slack: the binaries' real rounding is `1–3u`, with `velocity`/`scurve`'s `5e-13` padding
literal the only code-side floor, and the `position` feasibility boundary is already `~5e-14` from its
padding literal. `position_jerk_state`'s `1e-14 v_max T` is proof slack at coefficient 45 in `2^-52`
units (observed 3.6), while all fixed `1e-8`/`2e-9` tolerances are either below one ulp at the new scale
or miss genuine relative binary64 rounding. All changes above are specification/proof edits except the
explicit padding literals in `velocity`/`scurve`/`position` and the error/result protocol (including
rejecting `T_opt>7e3`); no verified arithmetic code was modified for this analysis.

Commit message: Document wide-limit bound classification, exact binary evidence, and proposed proof changes

TESTED: NO — analysis only, no verified code changed; binaries were run read-only in the rattle compose service for exact evidence

NOT DONE: No verified code, specs, proofs, tests, or padding literals were changed; only this report was written.
