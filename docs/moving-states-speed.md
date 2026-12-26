# Moving-state jerk-limited position control: why it is slow and how to go under 50 µs

**The binary of this page is gone.** Since 2026-12-26 `position_jerk_general` [answers its inputs](../spec/position-jerk-state-1dof.md#who-answers-it), in
about half the time. The page is kept as a record of how the solver was made faster.

This is about the verified binary in [`rattle/position_jerk_state/`](https://github.com/allwinlucious/verified-trajectories/tree/39a607e7/rattle/position_jerk_state) and the spec in
[`spec/position-jerk-state-1dof.md`](../spec/position-jerk-state-1dof.md). The solver is exact and proved; the cost is
all in how it computes exact comparisons.

## What was done

The changes below describe the state before this work. Since then, in the verified crate, with every published theorem
unchanged and no axiom or unproved module:

| Step | Ranked change | Average over the 20,046 cases |
|---|---|---:|
| before | | 9,646 µs |
| no leading zero limbs | 1 | 5,351 µs |
| sums align to the larger exponent | 1 | 2,314 µs |
| searches probe floating-point guesses first | 2 | 181 µs |
| sharper guesses and bounded step growth | 2 | 171 µs |
| 64-bit limbs | 1 | about 90 µs |

Measured on a native x86-64 cloud machine (Xeon, 2.1 GHz), process startup removed; repeated runs of the last row
ranged from 82 to 97 µs. The times are not comparable with those below, which were taken under emulation. Every output
line was byte-identical to the old binary's on the generated cases, on 2,024 edge and extreme inputs and on 25,340
further inputs.

![Time per case by input class, before and after](media/pjstate-speed-light.png)

Not done: cancelling shared zero limbs against the denominator (it gained about 5% in an unproved trial), allocation-free
limb loops, removing duplicated work (change 4), the floating-point filter (change 3) and the shared arithmetic layer
(change 5). The prototype's 27 µs was not reached.

**After the wider input range (2026-12-23).** The crate now accepts limits up to `1e9`, refuses with errors and proves
the relative bounds. On the same 20,046 cases, under emulation on an Apple Silicon Mac, a call takes 53 µs on average
against 49 µs before (8% more, for the input checks and two quick tests), with byte-identical profiles. Inputs that
only the new range accepts take up to about 15 ms; see the [notes](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md#running-time).
**With the shared numbers (2026-12-23).** The arithmetic of [`ramps`](../rattle/ramps/NOTES.md#arithmetic) took the mean from 141 to
26 µs a call on generated cases and from 189 to 21 µs over the whole range (300 cases each, native Xeon Gold 5218, 2.3 GHz), with
byte-identical output.

Before that, natively, on a different machine from the one above (AMD Ryzen 7 9850X3D), the binary took 35 µs a call end
to end ([benchmark](benchmark.md)).

**After better estimates (2026-12-24).** On that machine 20,047 cases of `tests/cases.py` take 29 µs each, end to end, and
20,020 cases of `position_jerk_general` 43 µs; the Ruckig harness takes 7 and 8 µs. The slowest inputs found by search
went from 32.6 to 1.7 ms and from 6.3 to 1.2 ms. Together with the shared faster numbers and enclosures, the same cases
take 18 and 11 µs, and the slowest inputs found about 1.0 and 0.66 ms.

**The rule at a jump (2026-12-24).** Where the target may lie just past a [jump of `T*`](../spec/position-state-1dof.md#near-a-jump-of-t),
the solvers solve twice more: for the end of the direct motion, and for the number beside it. Below, "without" is the same
code with that search switched off. Same machine, µs a call, end to end, the least of nine runs. "Ordinary" are about
20,000 cases of `tests/cases.py` for each solver. "At a jump" are about 5,800 random inputs for each solver whose target lies
within 3 binary64 numbers of the direct motion's end, and whose answer is the direct motion.

| Solver | ordinary: without | with | at a jump: without | with |
|---|---:|---:|---:|---:|
| `velocity_state` | 3.0 | 3.3 | 3.1 | 12.0 |
| `position_state` | 2.6 | 3.3 | 2.8 | 9.5 |
| `position_jerk_state` | 18.0 | 18.0 | 22.6 | 58.3 |
| `position_jerk_general` | 11.1 | 11.8 | 8.8 | 49.7 |

**The second jump (2026-12-25).** `position_jerk_general` applies the rule at the first motion after a pause too. The library's `plan` before and
after, same machine, one core, median of 31 runs, ns a call:

| Inputs | before | after | answers changed |
|---|---:|---:|---:|
| 4,019 cases of `tests/cases.py position_jerk_general` | 3,695 | 3,761 | 0 |
| 4,000 ordinary robot moves between any states | 3,486 | 3,543 | 0 |
| 4,000 targets at the end of the direct motion | 7,207 | 7,558 | 5 |
| 4,000 targets at the end of the slower motion | 3,072 | 7,057 | 856 |

**All five places (2026-12-25).** `position_jerk_general` applies the rule at every [kind of motion at which `T*` jumps](../spec/position-jerk-general-1dof.md#near-a-jump-of-t). `plan` with
the rule at two kinds, before, and at all five, after. The same measurement, while other work ran on the machine:

| Inputs | before | after | answers changed |
|---|---:|---:|---:|
| 4,019 cases of `tests/cases.py position_jerk_general` | 5,544 | 5,680 | 0 |
| 4,000 ordinary robot moves between any states | 3,690 | 3,706 | 0 |
| 4,000 targets at the end of the direct motion | 8,254 | 8,556 | 3 |
| 2,590 after a pause | 8,189 | 9,786 | 36 |
| 2,038 before a pause | 4,178 | 14,479 | 848 |
| 1,518 at the furthest motion of a duration, with a hold | 4,438 | 16,651 | 749 |
| 3,778 the same without a hold | 4,479 | 16,398 | 1,852 |

The slowest inputs above were found without the rule, and no search for slow inputs was made at jumps. Three solves can
take about three times as long as one.

## Measurements

All timings below were made with the already-built verified x86-64 binary
`rattle/bazel-bin/position_jerk_state/position_jerk_state_cli` (in the rattle compose service, `-p
verified-trajectories`), without rebuilding. The container runs x86-64 under Rosetta on an Apple Silicon host, which
is the same environment in which the 20,046-case run took 209 s in the README (`209 s / 20,046 ≈ 10.4 ms/case`).

Method: cases from `tests/cases.py position_jerk_state` (20,046 cases), plus the 22 `PJSTATE_EDGES`, 2 `PJSTATE_TIGHT`, and generated
`pjstate_extremes` cases. Each class was run as one process with enough repetitions to keep solver time well above process
startup (0.4–0.8 s per class); the reported number is the median of three runs minus empty-input process startup
(about 7–20 ms here). Text parsing and printing are under 1 µs/case and negligible against the solver.

### Generator classes (baseline)

| Input class | cases | ms/case |
|---|---:|---:|
| `both_triangular` | 1 | 5.62 |
| `both_saturated` | 1 | 17.74 |
| `moving_away` | 1 | 4.30 |
| `overshoot_return` | 1 | 4.43 |
| `cruise_at_limit` | 1 | 1.20 |
| `cruise_at_negative_limit` | 1 | 1.32 |
| `just_reaches_limit` | 1 | 0.46 |
| `direct_ramp` | 1 | 0.55 |
| `zero_same_state` | 1 | 0.61 |
| `zero_rest` | 1 | 0.83 |
| `zero_displacement_loop` | 1 | 28.55 |
| `duration_gap` | 1 | 5.98 |
| `acceleration_boundary` | 1 | 54.21 |
| `away_at_limit` | 1 | 5.62 |
| `opposite_limits` | 1 | 0.46 |
| `zero_same_negative` | 1 | 0.62 |
| `zero_same_interior` | 1 | 0.63 |
| `direct_below` | 1 | 7.07 |
| `direct_above` | 1 | 11.11 |
| `rounded_direct` | 1 | 8.04 |
| `rest` | 18 | 37.44 |
| `jerk_limit` | 4 | 11.71 |
| `isolated_limit` | 4 | 9.46 |
| `random` | 20,000 (sample 250) | 10.36 |

The random class average matches the full-corpus 209 s run: about 10.4 ms/case.

### Official edge cases and selected extremes (baseline)

| Edge input `(D, v0, vf, v_max, a_max, j_max)` | ms/case |
|---|---:|
| `(0, 0, 0, 1, 1, 1)` | 0.88 |
| `(0, 1, 1, 1, 2, 1)` | 0.68 |
| `(0, 1, -1, 1, 1, 1)` | 0.59 |
| `(-3, 1, 1, 2, 1, 1)` | 7.51 |
| `(7.125, 2, 0.5, 2, 1, 1)` cruise at limit | 1.37 |
| `(3.125, 2, 0.5, 2, 1, 1)` zero cruise | 0.52 |
| `(3, 1, 2, 3, 1, 1)` direct ramp | 0.62 |
| one ulp below direct jump `(nextafter(3,0),1,2,3,1,1)` | 7.19 |
| one ulp above direct jump `(nextafter(3,4),1,2,3,1,1)` | 11.55 |
| rounded direct jump `(2/3, 0.5, 1.5, 3, 3, 9)` | 8.29 |
| subnormal rest `(5e-324, 0, 0, 1, 1, 1)` | 41.24 |
| subnormal with other limits `(-5e-324, 0, 0, 1e-6, 1e6, 1e6)` | 50.25 |
| subnormal displacement at speed `(5e-324, 1, 1, 2, 1, 1)` | 8.22 |
| tiny final velocity `(0, 0, 5e-324, 1, 1, 1)` | 30.49 |
| subnormal all `(5e-324, 0, 1e-323, 1e-6, 1e-6, 1e-6)` | 109.74 |
| `(0, 5e-324, -5e-324, 1e6, 1e-6, 1e6)` | 0.76 |
| adjacent velocities `(0, 1, nextafter(1,2), 2, 1, 1)` | 10.05 |
| longest motion `(2000, 1e-6, -1e-6, 1e-6, 1e-6, 1e-6)` | 1.93 |
| longest same negative `(-2000, 1e6, 1e6, 1e6, 1e6, 1e6)` | 1.63 |
| longest reversal `(2000, -1e6, -1e6, 1e6, 1e-6, 1e-6)` | 2.63 |
| opposite limits `(0, 1e6, -1e6, 1e6, 1e6, 1e6)` | 0.63 |
| tiny displacement `(1e-300, -1, -1, 2, 1e-6, 1e6)` | 25.72 |

### Magnitude and branch controls (baseline)

- Holding all limits at `v = 2, a = 1, j = 1` and varying only `D` (random small velocities):
  `D = 1e-300`: 15.7 ms, `1e-100`: 13.4 ms, `1e-16`: 8.3 ms, `1e-6`: 7.7 ms, `1`: 8.4 ms,
  `100`: 2.3 ms, `2000`: 2.1 ms. (The last two take the cheaper cruise branch.)
- Holding `v = 2, a = 1, j = 1`, rest-to-rest: `D = 1e-300`: 45.0 ms, `1e-12`: 39.9 ms, `1e-3`: 39.2 ms,
  `1`: 38.1 ms, `100`: 8.2 ms (the last takes the cruise branch).
- Sweeping all limits logarithmically over `[1e-6, 1e6]` gave 13–16 ms per case across six ranges.
- A direct ramp with no `b_le` predicate still costs 0.46–0.83 ms; classes with 3–7 `b_le` predicates cost
  4–6 ms; classes with ~100–190 `b_le` predicates cost 8–54 ms; subnormal inputs cost 25–110 ms.

## Where the time goes

The cost is not I/O, not startup, and not a runtime check; the solver has no acceptance test. It is two things in the
exact arithmetic and the word-space search.

### 1. Exact dyadic rationals grow redundantly on every operation

The specs ask for exact decisions on binary64 inputs, including jumps between adjacent values, so
`nat.rt` (the crate's own copy then, [`ramps`](../rattle/ramps/src/nat.rt) now) represents every value as a dyadic rational
`(number p − number n) / 2^e` using arbitrary-precision `Vec<u32>` limbs. That is the right idea, but the
representation is unnormalized:

- `plus` and `sub` put both operands over the product denominator `2^(x.e + y.e)` by shifting both numerators by the
  other's exponent, then set `e = x.e + y.e`. Nothing is cancelled. Every addition doubles the accumulated exponent
  scale, even when both operands have the same denominator.
- A binary64 input already has `e` up to 1074 for tiny/subnormal values (about 41–1074 over the allowed input range).
  Inside a predicate such as `b_le`, `sum2_le` and `term_le` multiply and square values several times (`sqof(x)`,
  `times(sqof(c), w)`, `sub`, `plus`). Because exponent scales add on both `plus` and `times`, limb counts grow
  combinatorially with expression depth. A random input takes about 2,600 limb multiplications per case and a tiny
  input reaches much larger intermediate exponents.
- `mul` is a schoolbook `O(L²)` multiply that loops over all limbs. It has an outer `if a == 0` skip, but the many
  zero limbs produced by the redundant scaling are still carried through `add_mul` and the result, and every
  recursive limb step allocates a fresh `Vec`. `shift(x, k)` recurses `k / 32` times pushing zero limbs. `copy(x)` is
  implemented as `plus(x, zero())`, another full allocation and shift.
- The exact predicate call tree is large. Instrumenting the same branch tree (with the arithmetic normalized, so
  counts reflect control flow, not time) gives for an average random case about **119 `b_le`**, **184 `term_le`**,
  **1,180 `at_most`** and **2,628 `times`** calls. The baseline spends about 10 ms doing this with unnormalized
  limbs. The subnormal cases are 25–110 ms because their starting denominators are already near 2^1074 and the
  expression depth pushes exponent sums far beyond that.

### 2. Each search bisects 64-bit float words, walking through tiny magnitudes

`find_lin`, `find_rise`, `find_hold` and `find_cruise` in
[`motion.rt`](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/src/motion.rt) all binary-search over the raw `u64` binary64 word
`[0, top]` (or `[0, full + 1]`). That is about 62 iterations per search, and the search is inside the exact
predicate:

- A `solve` calls `d0_cmp` twice (once in `solve` to choose the mirrored side, once again inside `solve_upper`),
  calls `b_le` once to choose cruise, calls `ramp` twice, and each `ramp` recomputes the same `find_lin(j, a, 0, top)`
  and runs `find_rise`, plus `find_hold` when `r == full`, plus `find_cruise` on the cruise branch.
- Raw float-word order is nonlinear. For example the midpoint of `[0, top]` has exponent field about 533, so its
  decoded value is around `2^-490`. When a search is looking for a small or zero duration (a zero phase of a direct
  ramp, a zero hold in `acceleration_boundary`, a tiny displacement, a zero cruise), the bisection halves the
  exponent field for about ten steps and then spends the remaining ~52 probes on tiny/subnormal mantissas. Those
  words decode to dyadics with `e` near 1074, which is the worst possible input to the unnormalized arithmetic above.
- `find_hold` is called on `[0, top]` whenever `r == full`. For `acceleration_boundary`, the optimum is `h = 0` at
  an exact equality `B(1) = D`; every one of the ~62 probes toward zero evaluates a `b_le` near that equality with
  huge intermediate exponents. That is why this single case takes 54.2 ms while the structurally similar
  `both_triangular` takes 5.6 ms. `zero_displacement_loop` (28.6 ms), alternate-jump cases (7–11 ms), and the
  subnormal edges (25–110 ms) are further examples of the same tiny-word probes.
- Even a direct branch with **zero** `b_le` calls still spends 0.5–0.8 ms because its four searches make ~250 exact
  comparisons with the unnormalized limb operations.

### 3. Smaller duplicated work

There are also straightforward redundancies: `find_lin(j, a)` is identical for both ramps but runs twice; `d0_cmp`
runs twice; `find_hold` re-decodes and recomputes `j * r * (r + ...)` every iteration; `side` recomputes
`times(j, w)` and `times(a, a)` for each side and branch; `sum2_le`/`term_le` recompute squares as separate
expressions. These are secondary to the two effects above (1.5–3× on their own), but they are cheap to remove.

## Ranked changes, expected gain, and proof work

The ordering is by expected payoff for getting a typical case, then every class, under 50 µs while keeping all
existing contracts unchanged. The hard analysis proofs in `Envelope.antt`, `Optimum.antt`, `Motion.antt`,
`Rad.antt` and the tight `2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` bound in `Bridge.antt` do not need to change for any of these: they
consume predicate contracts (`BLe`, `D0Cmp`, `TermLe`, `Sum2Le`, `Reaches`, `Last`, `RampPicked`,
`CruiseLast`). A change is allowed only if it keeps deciding those predicates exactly; no tolerance or weakened
bound is needed.

### 1. Normalize the dyadic representation and stop redundant limb work (largest measured gain)

In `nat.rt`:

- Store a canonical signed dyadic (`sign`, limb magnitude, denominator exponent) with common powers of two removed
  whenever `e > 0` (odd numerator), and align `plus`/`sub` to `max(e1, e2)` instead of summing exponents. Then
  multiply exponents only in `times` and cancel trailing zero bits/limbs after every operation.
- Make limb operations touch only significant limbs: skip zero limbs in `mul`/`add_mul`, strip trailing zero limbs
  first, and replace recursive per-limb `Vec` allocation/shift by iterative or in-place scratch-buffer loops. Replace
  `copy(x) = plus(x, 0)` by a value copy. Store limbs least-significant-first so stripping low zero limbs is O(1).

**Expected gain.** Measured with a C prototype of exactly the existing predicates and searches but with normalized
fixed-size limb arithmetic (same environment, no heap allocations): full 20,046-case corpus dropped from ~10.4 ms to
**153 µs/case** (**~68×**); random cases 10.36 ms → **167 µs** (**62×**); `rest` 38.3 ms → **114 µs** (**335×**);
`zero_displacement_loop` 28.7 ms → **0.19 ms** (**150×**); `acceleration_boundary` 54.8 ms → **1.01 ms** (**54×**);
`tiny_all` 112 ms → **0.71 ms** (**157×**); direct ramps only 5× because their cost is mostly search comparisons
(see change 2). A Rattle implementation using `Vec` will keep some allocation cost unless the allocation-free limb
loops are also done, so expect roughly 20–60× from the representation/normalization part plus up to the measured
factor from allocation removal. This change also benefits the shared `nat.rt` arithmetic copied in
`velocity_state`.

**Proof work.** Contained to the arithmetic layer, but not zero: the `size` clauses in `nat.rt` and every caller
currently state exact exponent sums (e.g. `result.1 ≡ x.now.1 + y.now.1`, `≤ 40000`, `≤ 6000`). Replacing them with
canonical-representation invariants and limb-length/canonicality bounds requires updating:
`nat-plus-returns`, `nat-times-returns`, `nat-sub-returns`, `nat-magnitude-returns`, `nat-minus-returns` and
`nat-nonpos-returns` in `proofs/Lib.antt`; the size measures in `proofs/Invariants.antt`
(`nat-add_mul-size`, `nat-shift-size`, etc.); and the size `requires`/`ensures` annotations on `side`, `sqof`,
`sum2_le`, `b_le`, `d0_cmp`, `copy`, the searches and `solve` in `motion.rt`, plus the arithmetic lemmas in
`proofs/Lib.antt` that unfold `number`/`dyad`. The value-correctness theorems become normalization lemmas
(`dyad` of the normalized result equals the old one); the search and envelope proofs are untouched because the
computational `D` contract still denotes the same rational. Mechanical but broad proof-term rewriting
(medium-high effort, low mathematical risk).

### 2. Replace word-space bisection with a float estimate plus exact local bracket checks

In `motion.rt`:

- Estimate `full = floor(a/j)`, the no-cruise peak root of `B(m) = D`, each ramp's `r`/`h`, and the cruise word
  `c = (D − B(V))/V` in floating point (using the `spec` closed form or a few Newton/bisection steps in the estimate
  only). Convert the estimate to a target word, test the existing exact predicate at that word and its neighbor, and
  return immediately when they form the required `Last`/`CruiseLast` bracket. Otherwise step outward locally
  (or fall back to exact bisection) so correctness never depends on the estimate being right.
- Compute the peak root once in `solve_upper` and pass it to both ramps; hoist `find_lin(j, a)` once per solve.
  Do the estimate in gap coordinates `(m − cap) = p²`, `(m − vi) = (cap − vi) + p²` so that a root a few ulps above
  the direct-ramp jump (`direct_above`, `rounded_direct`) is still resolved; a double-double estimate for that one
  root is cheap and, crucially, is not part of the correctness argument.

**Expected gain.** For a random case the exact predicate count drops from ~119 `b_le` / ~1,180 `at_most` /
~2,628 `times` to about **5.3 `b_le`** and roughly 1/15–1/20 of the comparison and multiplication work. That is
about 15–25× by itself (random baseline still ~0.4–0.6 ms because each unnormalized `b_le` is still expensive), but
it removes the catastrophic tiny-word probes: the baseline `acceleration_boundary` 54 ms and `tiny` 25–110 ms
fall to ordinary-cost searches. Combined with change 1, the prototype below reaches **27.0 µs/case on the full
corpus** (30.3 µs on random, 9–39 µs across all generator classes) — **~385×** over baseline.

**Proof work.** Localized to the search layer. If the predicate functions keep their contracts
(`Reaches`/`BLe`/`D0Cmp`/`CruiseLast`/`TermLe`/`Sum2Le`), `Rad.antt`, `Bridge.antt` and the optimality proofs are
untouched. What must be proved is that each new finder still returns a valid bracket/`Last`/`BracketLin`/
`CruiseLast`/`RampPicked` result and terminates: add the invariant that the current bracket contains the
true word and that every accepted probe shrinks it; update measures in `proofs/Invariants.antt` for the new
loop/recursion shapes (`find_lin-size`, `find_rise-size`, `find_hold-size`, `find_cruise-size`, `ramp`), and update
the corresponding proof terms in `proofs/Lib.antt` (`motion-solve_upper-returns`, `motion-solve-returns`,
`motion-reaches-returns`, and the `find_*`/`ramp` obligations). The floating-point estimate needs totality/finite
range obligations and a word-range clamp, but no rounding-error theorem is needed if the result is always checked
by the exact predicate and exact bisection covers failure. Medium effort, well isolated; the hard math proofs stay
intact.

### 3. Add a sound floating-point filter in front of the exact predicates (optional margin)

Before building arbitrary-precision values in `b_le`, `d0_cmp`, `term_le` and `sum2_le`, evaluate the same
inequality in `f64` (or a small double-double) with an explicit conservative error bound; if the sign is outside the
bound, return it; otherwise run the exact code as today.

**Expected gain.** An additional 2–10× on top of changes 1 and 2 where exact predicates remain (~5 per case), and
it can collapse the worst fallback probes on near-equalities if the filter has enough precision (double-double) to
resolve all but exact ties. It is not a substitute for change 2: a filter alone still pays ~60 search probes per
find and an exact fallback for every exact-boundary probe. On the single subnormal-peak edge case in the prototype
(see below), a log-domain/double-double filter or exact scaled bracket would remove the remaining 200 µs.

**Proof work.** Highest of the code changes: prove that whenever the filter returns a Boolean, it agrees with
`specs.BLe`/`D0Cmp`/`TermLe`/`Sum2Le` in the `rat`/`sqrt` model of the reals. That needs forward-error bounds for
the exact expression tree, including `sqrt`, in the floating-point model used by Rattle's `RattleFloats` proofs,
plus the fallback branch proof. The exact path remains the source of truth, so no optimality proof changes and no
contract weakens; only add this after changes 1 and 2 if another host/class needs margin.

### 4. Remove duplicated work with contract-preserving code changes

Hoist `find_lin(j, a)` out of the two `ramp` calls; compute `d0_cmp` once in `solve` and reuse it in `solve_upper`;
cache decoded `vi`/`vf`/`a`/`j` and decoded `r` in `find_hold` instead of rebuilding them each iteration; factor
repeated `times(2, a)`, `times(j, w)`, `sqof` subexpressions in `side`, `sum2_le` and `term_le`; make `copy` a
direct copy instead of `plus(x, zero())`; add early exact shortcuts for identical endpoints and zero phases before
running searches. Expected gain 1.5–3× on baseline, plus removes a noticeable fraction of direct-branch cost
(~250 comparisons before changes 1 and 2). Proof work: mechanical update of proof terms for the changed functions;
all contracts and measures stay the same (or become smaller); no new mathematical lemmas.

### 5. Share the arithmetic layer (and optionally add a fixed-width integer fast path)

`position_jerk_state` and `velocity_state` carry separate copies of the same `nat.rt`. After change 1, put one
normalized dyadic library in a shared crate so both binaries (and future ones) use it; or add a 128/256-bit signed
integer interval fast path with exact fallback, which avoids floating-point error proofs at the cost of an integer
bound proof. Expected gain is mostly engineering leverage (one proof update for several binaries); the fixed-width
path would give filter-like gains (change 3) without the `sqrt` floating-point proof burden. Proof work: shared crate
contracts plus the same normalization obligations (change 1), or integer-interval soundness proofs (change 3
alternative).

## Prototype (outside the verified code)

Before writing this note, a temporary C prototype was built and run in the same rattle container (gcc `-O3`,
git-ignored `build/` directory, not committed and no verified source changed). It implements exact predicates with
normalized dyadic limbs in fixed-size stacks (no `Vec` allocation) plus the candidate search from change 2, and is
only a speed/feasibility check; its output was required to match the verified binary before timing:

- **Correctness check:** byte-identical to the normalized-exact reference on all 20,046 corpus cases; matches the
  built verified binary on the first 160 corpus cases and 144 official `EDGES` + `TIGHT` + `extremes` cases
  (0 differences after parsing float fields).
- **Full corpus:** 0.549 s median minus 7.4 ms startup = **27.0 µs/case** (raw 27.4 µs/case), versus ~10.4 ms
  baseline; about **385×**. Exact predicate calls per case: ~5.45 `b_le` average (vs ~119 for random), ~128
  `times` average (vs ~2,628 for random).
- **Generator classes:** all 23 classes under 50 µs/case: 9.1–39.2 µs (random 30.3 µs, `acceleration_boundary`
  39.2 µs, `rest` 23.6 µs, direct/zero classes 9–15 µs, `rounded_direct` 27.4 µs, `direct_above` 29.8 µs).
- **Edges:** 21 of the 22 official edges are 10.7–44.2 µs. The one exception is
  `(0.0, 0.0, 5e-324, 1.0, 1.0, 1.0)`, where the peak velocity itself is below the minimum binary64 subnormal
  (`~3e-324`), so the double-double `delta = p²` candidate loses the subnormal peak and the exact fallback takes
  ~208 µs (225 `b_le`, still correct). A log-domain candidate or fixed-point scaled bracket removes this last
  case; it does not affect the proof argument because the exact bracket decides the answer.

The prototype used fixed stack arrays whereas Rattle uses `Vec`, so the normalization gain in Rattle may be
smaller than the measured 68× unless change 1 also makes limb storage/allocation linear and in-place. The candidate
search gain (about 15–25× fewer exact predicate calls) does not depend on that.

## Bottom line

The 10 ms is not the math of the motion profile; it is ~120 exact dyadic predicates per case, each evaluating
unnormalized rationals whose denominators and zero limbs grow with every `plus`/`sub`/`times`, inside a 62-step
search over raw binary64 words that visits tiny/subnormal durations where those denominators explode. Normalizing
the dyadic arithmetic and replacing the word bisection with a float estimate checked by exact neighboring words
gives the same exact answers, leaves every safety/optimality theorem intact, and takes the prototype to 27 µs/case on
the 20,046-case corpus (under 50 µs for every generator class). No proof needs to be weakened; the proof work is
concentrated in the arithmetic size/canonicality invariants and the search finder bracket/termination obligations.

## Velocity and position from any state

[`velocity_state`](../rattle/velocity_state/NOTES.md#running-time) and
`position_state` (since 2026-12-26 a part of [`velocity_state`](../rattle/velocity_state/NOTES.md#running-time)) got the first changes of the same list on 2026-12-23:
64-bit limbs, sums aligned to the larger exponent, and searches that probe floating-point guesses first. Their profiles
are simpler, so this was enough to reach a few microseconds. Output and published theorems are unchanged. The shared
code is in [`ramps`](../rattle/ramps/NOTES.md), which `position_jerk_state` uses as well since its
[numbers were rewritten](general-solver-speed.md#done-the-shared-faster-numbers).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/state-speed-dark.png">
  <img src="media/state-speed-light.png" alt="Time per case before and after for velocity and position from any state, beside the Ruckig harness on the same machine">
</picture>

| Step | Velocity from any state | Position from any state |
|---|---:|---:|
| before | 161 µs | 200 µs |
| 64-bit limbs, aligned sums | 36 µs | 42 µs |
| searches probe floating-point guesses first | 4.1 µs | 4.0 µs |
| fewer copies and reallocations | 3.2 µs | 3.2 µs |

The steps were timed on an Apple Silicon Mac with x86-64 emulated in Docker. The figure's numbers are from an x86-64
cloud machine ([`state-speed.json`](state-speed.json)).
