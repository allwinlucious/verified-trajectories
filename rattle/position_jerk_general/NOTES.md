# Jerk-limited transfer between arbitrary states

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `|D| ≤ 10000`, `|v0|, |vf| ≤ V`, `|a0|, |af| ≤ A`, velocity at most `(1+2⁻⁴⁰)V`, final
> velocity error `≤ 2⁻⁴⁰V`, final position error `≤ 2⁻⁴⁰(1 + V·T)` and duration bound `2⁻⁵²·T* + 2⁻¹⁰⁷⁴/J`.
> The linked spec now states the target range and relative/ulp bounds; this binary does not yet implement them.

> **Optimality is proved only for a narrow class of inputs.** See [What is proved](#what-is-proved).

## What is proved

Machine checked, for every input satisfying `Inputs`:

| Claim | Identical states, one rising line, cruise at the limit | All other inputs |
|---|---|---|
| the returned row satisfies the algebraic `Safe` contract | yes | yes: a printed contact passed `run_case`, and `bridge` proves the fallback's inequalities for every valid input |
| no fallback | yes | **no**, only tested |
| duration within the bound of the exact optimum | yes, no premise | **only if** the search's words satisfy `Cover` (**unproved**) |

"Identical states, one rising line, cruise at the limit" is the predicate `Direct`, in either direction.
`Safe` is algebraic. That it bounds the motion at every instant is argued by hand, see
[Proof boundary](#proof-boundary).

It is a measure-zero class: on the test corpora below it took 2 of 20,019 generated cases and none of the
11,565 replans. Rest-to-rest moves in general are **not** in it.

[`direct::closed_form`](src/direct.rt) is total and the binary calls it first. Its `accepts` clause says that
every `Direct` input gets a row. Its `solved` clause gives `Certified` for that row, on the reflected words
(`flip`, which keeps zero canonical) when the row is mirrored: `Contact`, `Timed`, and `Optimal`, hence an
attained real minimum in both orientations. `Cruise` asks for canonical zero accelerations, which the parser
provides.


The [spec](../../spec/position-jerk-general-1dof.md#binary64-solver)
defines both profile encodings. Positions are relative to the start.
Read `id pjgeneral D v0 a0 vf af V A J`. Each successful contact row is
`id ok sign p z h k c`. The two switch accelerations are p and −z in
the selected direction. Holds and cruise are in units of J times seconds.
`id invalid` signals a malformed row or a failed domain check, even for
identical states.
`id fallback 4398046511104` signals failure to emit a checked minimum-time
contact. The spline duration exceeds 4.39·10¹³ s. This outcome fails the
time requirement.

### The envelope proof, in progress

These theorems hold for every real input, but **the binary does not use them yet**, so they change nothing in
the table above. They replace the missing `Cover` argument (unit jerk, `l = u - b²/2`, `r = w - f²/2`, `l ≤ r`):

| Module | Theorem |
|---|---|
| `Level` | `farthest`: no motion goes further than the profile of the same duration, in every regime at once |
| `Level` | `tangent`: for z ≥ 0 the reached area lies above its tangents as a function of the duration |
| `Place` | `placed`: every motion has the duration of a profile that is allowed for its end accelerations |
| `Attain` | `crossing`, `dipping`: that profile is a motion within all the limits |
| `Cut`, `First` | the first point where a continuous function reaches a level, from a decidable question about rationals |
| `Choose`, `Orient`, `Rescale` | `answered`, `least_of`, `to_unit`: the choice of direction and search always gives the least time over **every** motion, for the problem as given |
| `Verdict`, `Judge`, `Cruising`, `Arrive` | `arrive_yes`, `arrive_no`: the exact comparisons of [`Model.arrive`](specs/Model.antt) answer whether that least time is at most t, for every rational t |
| `Steps`, `Grid` | a bisection over words with such a test ends at the last word that fails it; the words of the row are the last ones at most the lengths they stand for, within 2⁻⁵² of them |
| `Drift` | how much the area moves between two levels, against the time between them |
| `Rounding`, `Sound` | rounding an exact profile to words, with the hold or the cruise taking up the time that is lost, moves its speeds by at most 230·2⁻⁵² V and what it covers by at most 342·2⁻⁵² V T |
| `Drive` | such a row, driven phase by phase from the start, is within the limits at every instant |
| `Strict` | a level that takes no more time than another one that takes some is not above it |
| `Cells`, `Refer`, `Rows` | `row_fine`: for any time t from the least one up to 2⁻⁵² t past it, the row that [`Solve.row`](specs/Solve.antt) gives is one that `Sound` applies to, in every mode and regime |
| `Timed` | `least_close`: the word that the bisection finds is the least time of its level rounded up, by at most 2⁻⁵² of it and one unit; the exact test never answers no when the time is enough, not even at the least time itself |
| `Turned` | a row that `Sound` applies to is a list of five or seven phases within the limits, driven from its start or read backwards from its end, and ends close to the state asked for |
| `Units`, `Sides`, `Named` | phases in other units and with the opposite signs, which problem each side and direction stands for, and the input accelerations as words |
| `Home`, `Whole` | `Whole.right`: for every valid input, the answer of [`Solve.solve`](specs/Solve.antt) is right in the sense of [`Contract.antt`](specs/Contract.antt): a row is `Safe` and `Fastest`, and no row means `TooLong` |

[`Solve.antt`](specs/Solve.antt) states the whole new solver: bisect for the least word whose time is enough, then
read the row off at that time. `Whole.right` proves it
right, with no premise and no fallback, as a function of the input words. Not done yet: the binary still runs the old
program, and the new program replaces the one described below.

[`tools/pjgeneral_envelope/level.py`](../../tools/pjgeneral_envelope/level.py) is the exact model of the search that
they are for.

## Proof boundary

[The total solver](src/motion.rt) works on binary64 words in the selected
orientation. AnTT proves the input test in both directions. For valid
inputs and **any** proposed contact and word list, `run_case` proves
`Safe`. It accepts exactly when both `Contact` and `Timed` hold. The
contact checks use the same dyadic integer arithmetic as `velocity_state`.
AnTT proves the algebraic switch, peak and integrated endpoint conditions
for contacts, and only the `Bridge` inequalities for splines. The
pointwise bounds and spline construction below are arguments by hand.

* For a contact, `Shape` checks nonnegative durations, the sign of a held
  acceleration and the switch limits. Linear interpolation bounds the
  acceleration everywhere. The only possible interior velocity minima
  are on the two rising lines. The directional input tests bound these,
  allowing for the proved final velocity error on the last line. The
  only possible interior maximum is at the zero on the falling line.
  `Endpoints` checks that value when the line crosses zero. The
  [integrated endpoint proof](proofs/Lib.antt) relates the extended
  ramp areas to seven successive constant-jerk [steps](specs/Kinematics.antt).
* [The spline proof](proofs/Bridge.antt) clears the denominator of its
  cruise speed. With S = 2⁴² J, it bounds that speed by VJ and proves
  2VJ ≤ SA and 2VJ ≤ S². Each triangular pulse is monotone in velocity,
  has peak acceleration at most 2VJ/S and scaled jerk at most 2VJ/S².
  The two pulses and cruise cover S(u+w+8m) by symmetry. The definition
  of m makes that exactly the residual displacement. The initial ramp
  and reversed final ramp interpolate between each endpoint velocity
  and its inner velocity monotonically, with slope of acceleration
  bounded by one in scaled units. Both meet the pulses at zero acceleration,
  so the full motion reaches the prescribed final state.

## Exact search

### Single ramp

[The direct branch](src/direct.rt) tests whether jerk +J connects the
signed endpoints in scaled time S = f − b ≥ 0. For initial and final
speeds u and w, the exact tests are

    J(w−u) = S(b+f)/2
    6J²D = S(6Ju + S(2b+f)).

[The motion proof](proofs/Rise.antt) constructs acceleration b + Jt,
its quadratic velocity and cubic position. Endpoint quadrature for the
linear acceleration and Simpson's rule for the quadratic velocity prove
both primitive inequalities on every subinterval. Velocity is bounded
above by the larger endpoint speed. For negative b the forward headroom
test bounds the minimum by completing the square. For any competitor
the jerk condition on its full interval gives f−b ≤ JT. The constructed
motion attains equality.

[The word proof](proofs/Direct.antt) uses the verified bisection of the
scaled duration to build `Cover` for the one returned word. Switches b
and −b make the first rise and central fall empty, leaving exactly S on
the last rise. The proof gives `Contact`, `Timed` and `Optimal` from the
original word inputs and the two equations. The existing `run_case`
acceptance theorem therefore rules out rejection for this proposal.
Reflection covers the other jerk sign: `closed_form` tries both and
transports the reflected domain with `flip_inputs`. Identical states are
this case with S = 0.

### Joining phases and travelling at the speed limit

[The phase proof](proofs/Pieces.antt) constructs a real `Motion` from
any nonempty finite sequence satisfying [`Pieces`](specs/Motion.antt).
Each constant-jerk piece supplies exact endpoint equations, nonnegative
time, bounds on jerk and endpoint states, and a common weak sign for its
two endpoint accelerations. Split at zero acceleration to use this
criterion. The proof joins the two primitives and checks the jerk bound
even on intervals that cross a join. Constructing such sequences for
arbitrary isolated roots remains open.

For D ≥ 0, u = w = V and b = f = 0, [the cruise proof](proofs/Cruise.antt)
uses one piece of length D/V. The position primitive bounds any other
displacement by VT, so this motion is least. It gives `Cover` for a
singleton word q below `top` given V·F(q) ≤ DJ ≤ V·F(q+1).
`matches_cruise` decides the signed input condition on canonical zeros.
[The word proof](proofs/Direct.antt) derives both bracket inequalities
from `Linear`, including the two endpoints of the bisection. The spacing
of q bounds the rounded displacement error even at underflow. This proves
`Certified` for the actual word returned by `direct::cruise`, which
`closed_form` calls on the inputs and on their reflection.

### Remaining branches

[The search](src/candidates.rt) works in the scaled units of the
[contact equations](../../spec/position-jerk-general-1dof.md#integrating-a-contact).
It tries both orientations. Write b and f for the signed endpoint
accelerations, B = VJ, Δ = r − l and W₆ = 6W. Multiplying the polynomial
equations by three clears all odd denominators. [Compact dyadics](src/dyadic.rt)
reuse the integer addition, multiplication and shifts from [nat](src/nat.rt).
The following argument for the search is by hand.

* [Isolation](src/isolation.rt) starts with P and the remainder of P′Q
  modulo P, followed by negated remainders. Each division scales by
  positive factors, so signs are unchanged. The drop in variations
  over an open interval is the sum of sign Q over distinct roots of P.
  Indeed, cancel the common polynomial factor throughout the chain.
  At an interior zero of a middle term its neighbors have opposite signs.
  At a root t of multiplicity k, P′Q/P has principal part kQ(t)/(x−t).
  This gives the signed jump at the first term, or no jump if Q(t) = 0.
  Use the first nonzero Taylor coefficient for one-sided signs. Test
  endpoints and dyadic split points separately.
* Taking Q = 1 counts roots even at tangencies. Split until each open
  interval contains at most one. This terminates since the nonzero
  quartics and quadratic have finitely many distinct roots. When the end
  signs differ a sign test suffices to refine. Otherwise count again.
  For a quadratic query, Bernstein coefficients of one sign with strict
  endpoint signs decide the sign throughout that interval. After 16
  inconclusive steps the variation test with that Q decides the sign at
  the isolated root, including equality.
* On the no-hold branch x = p+z > 0. Multiply the switch tests by 2x.
  Substitution of the quartic gives
  12x²(m−B) = −6(l+r+2B)x² + 2W₆x + 6Δ².
  The direct branch covers x = 0. For one hold,
  intersect the free switch interval with its endpoint constraint.
  For two holds require m ≥ A² + max(l,r). In all cases test the peak
  when both switches are positive. At a zero switch the corresponding
  extended endpoint speed already bounds it.
* For cruise use the two extended ramp times at B. Their gaps are
  nonnegative, and the directional conditions ensure p ≥ b and z ≥ −f.
  The sign of 2W − (B+l)R(B−l) − (B+r)R(B−r) decides feasibility.
  For a sum of two radicals and a constant, first find the sign of the
  partial sum with one radical. Square only opposite-sign terms, reducing
  the comparison to at most one radical. This also decides equality.
* The same comparisons with a trial binary64 value subtracted give the
  floor by bisection on magnitude words. For a negative switch choose
  the smallest magnitude at least as large as its absolute value.
  The scaled times are nonnegative. Compare them before converting back
  to seconds to avoid rounding in division by J.

The Lean [least-root theorem](../../lean/Trajectories/PositionJerkGeneral1D.lean)
puts the exact optimum among these contacts. Each contact describes
an admissible motion for the exact input. In the definition of `Cover`
one may thus take the earliest contact for each distinct time word.
This reasoning uses the equivalence of the real motion descriptions.
Neither the Lean theorem nor that equivalence has been ported to AnTT.

## Time

Let S be a contact's exact scaled time, q its binary64 floor word and
F the exact decoding. Let S′ be the scaled sum of the emitted phases,
e = 2⁻⁵² and δ = 2⁻¹⁰⁷⁴.

1. For the single rising line S′ = f − b = S. Otherwise floor the switches
   and fixed holds. If the rounded switches have negative sum, raise z to
   −p. The middle duration is then zero. Since b and −f are representable,
   both outer durations remain nonnegative. The corrected switch sum is
   at most the ideal sum. This gives 0 ≤ base ≤ S ≤ F(q+1) for the phase
   sum with the reserved phase set to zero.
2. [The residual proof](proofs/Residual.antt) and `motion::fill` give
   F(q) ≤ S′ ≤ F(q+1) under these base bounds and an empty reserved phase.
   The solver puts the ceiling of max(0,F(q)−base) into that phase.
   Its rounding error cannot exceed the spacing at q, since spacings are
   nondecreasing. This step uses the full sum even when p and z nearly
   cancel. AnTT checks all three placements.
3. [Minimum](proofs/Minimum.antt) proves that the least word belongs to
   the list whenever it is below the sentinel. Distinct word intervals
   are ordered and may share an endpoint. Given `Cover`, the representative
   of this least word therefore attains the real minimum. The
   [reflection proof](proofs/Optimality.antt) transports this result to
   the other orientation. The actual sum must pass `timed` for the
   minimum word, even if several candidates tie.
4. [Word spacing](proofs/Words.antt) gives
   |S′ − JT*| ≤ F(q+1) − F(q) ≤ e F(q) + δ ≤ e JT* + δ.
   Dividing by J gives the requested bound, including subnormal times.
   The [edge tests](../../tests/position_jerk_general_optimality.py)
   show why neither term can be halved for this algorithm. With
   J = A = 1, equal speeds V and zero accelerations, T* = D/V. At V = 3
   and D the successor of 3 the binary returns 1, losing ⅔ ulp. At
   V = 1.25 and D = δ it returns 0, losing 0.8δ.

## Least time over the reals for forward long moves

A second class is proved, over the reals and **not yet connected to the binary**. It needs no search, no
`Cover` premise and no root theory.

Write `(u, b)` for the start velocity and acceleration and `(w, f)` for the target. Let `V, A, J > 0` and

* `u, w ≥ 0` and `|b|, |f| ≤ A`,
* removing the start acceleration keeps the velocity in `[0, V]`, forwards and backwards in time:
  `b² ≤ 2J(V − u)`, and `b² ≤ 2Ju` when `b < 0`,
* the same at the target with `(w, −f)`: `f² ≤ 2J(V − w)`, and `f² ≤ 2Jw` when `f > 0`.

Then there is a threshold `D0`, the displacement of the two ramps between the boundary states and `V`, such that
for every `D > D0` the least time is attained by rising to `V`, cruising and falling
([`long_moves`](proofs/Exists.antt)). Rest to rest moves longer than the two ramps are included.

* [`Compete.antt`](proofs/Compete.antt) bounds an arbitrary `Motion`: the velocity it would reach by removing its
  acceleration stays below `V`, and a velocity below a quadratic covers no more than the quadratic does.
* [`Forward.antt`](proofs/Forward.antt) applies this to both ends (the far end run backwards), so no motion
  shorter than the profile covers `D`, and builds the profile from constant-jerk pieces (`fastest`).
* [`Exists.antt`](proofs/Exists.antt) solves the ramp durations with one square root each (`ramp`).

The caps in the second bullet are stronger than the directional conditions of `Inputs`, which bound only one
side at each end. The mirrored (backward) class is not stated, and `D = D0` is excluded.

To use this in the binary one still needs exact decisions on the radicals (`D > D0`, saturation, the floor of
the duration) and the rounding argument for the emitted row. The binary is unchanged.

## What is missing for a full proof

For an input outside `Direct`, two statements about the binary have no AnTT proof:

1. **The search's words satisfy `Cover`** (no motion is faster than the returned one).
2. **Some minimum-word proposal passes `run_case`** (the fallback is unreachable).

They need, in order:

* **Completeness of the contacts over the reals.** The Lean proof
  ([`closed_isLeast`](../../lean/Trajectories/PositionJerkGeneral1D.lean), with the envelope and root files,
  about 1,400 lines on Mathlib, using compactness) has not been ported: neither the displacement envelopes for
  nonzero end accelerations nor the argument that the least time touches one.
* **Correctness of the search.** [`candidates.rt`](src/candidates.rt), [`isolation.rt`](src/isolation.rt) and
  [`dyadic.rt`](src/dyadic.rt) are in Rattle's Rust dialect: checked not to misbehave, with no contract at all.
  It needs the arithmetic's values, the radical sign tests, a Sturm–Tarski theorem for the root isolation
  (none is in the libraries used) and the word bisections.
* **The rounding argument**, now only by hand in the next section: the floored switches and holds with the
  residual phase satisfy `Shape` and `Endpoints` within their tolerances.

### A shorter route, tested but not proved

The first two items might be replaced. [A prototype](../../tools/pjgeneral_envelope/envelope.py) finds the
least time without polynomial roots of the contacts, compactness or Sturm–Tarski. In units of jerk 1, with
`l = u − b²/2`, `r = w − f²/2`, `Δ = r − l`:

1. **Windows.** Velocity-feasible durations are `[|f−b|, ∞)` minus, for each σ = ±1 with
   `K = σ(w−u) + (b²+f²)/2 > 0`, the open interval from `−2√K − σ(b+f)` to `2√K − σ(b+f)` if `K ≤ A²`, else to
   `(σ(w−u) − (2A²−b²−f²)/2)/A + 2A − σ(b+f)`.
2. **Start.** At a window's start both envelopes agree, `U = L`. If `D` equals it, that is the time. If `D` is
   above, look for the first `U(t) ≥ D`; if below, for the first `L(t) ≤ D` (the mirrored `U`).
3. **Cuts.** `U` is neither convex nor monotone: below the cap `U'(T) = m + p·z/2`. Split at `t = f − b + S`
   for `S` = `2x` with `3x⁴ + 4(l+r)x² + Δ² = 0`; `2A + 2y + (Δ + y² − A²)/A` with `y² + Ay/2 + r = 0`, and the
   same with `l`, `r` swapped; and the two-hold time at `m = −A²/2`.
4. Walk the cuts and window ends in order, and bisect before the first one where the target is reached.

With one bisection per window and no cuts the answer is wrong, for example 3.04 instead of 0.5 on the tangent
regression `-1/128 -31/128 7/8 25/128 7/8 1 1.5 1`, and on 13 of the 11,565 replans.

With the cuts, [the comparison](../../tools/pjgeneral_envelope/compare.py) found no mismatch against the exact
enclosures on the 64 edge cases, 20,019 generated cases, 11,565 replans and 4,000 adversarial cases
(`compare.py adv 4000 7`). This is evidence, not a proof: the prototype uses Decimal arithmetic with a
tolerance. A proof would need these lemmas: a motion's duration lies in a window; a motion of duration t has
`L(t) ≤ d ≤ U(t)`, and the switches attain both; `L ≤ U` on a window, equal at its start; `U` is monotone
between cuts and increasing past the cap; the first crossing is the optimum. [`Compete.antt`](proofs/Compete.antt) has the
competitor half of the second of these for one kind of envelope. It also needs exact decisions at
the cuts (one radical with a hold, nested radicals without), a test that drops extraneous cuts, and the
rounding argument unchanged.

[Pieces.antt](proofs/Pieces.antt) builds real motions from constant-jerk pieces and would serve the first
item on either route. Nothing found so far says any of the three items is false; they are not done. Parsing, the choice among equal
words in `main.rt`, and formatting are outside AnTT, as in the other crates.

### Bounds behind the search and acceptance

Here is the rounding argument by hand. Put M = √B. The endpoint
conditions give |b|, |f| ≤ 2M, hence |l|, |r| ≤ 3B. The extended peak m
is at most B for two nonnegative switches. If z < 0 then k = 0 and
|z| ≤ f, so m = r + z² ≤ vf J + f²/2 ≤ 3B. The other case is symmetric.
Thus p² + ph and z² + zk are each at most 6B, |p|, |z| ≤ √6 M,
and A(h+k) ≤ 12B because exact positive holds are saturated.

The ramp durations sum to at most 16M. Without cruise S ≤ 16M + 12B/A.
For cruise, |W| ≤ 10000 J² + 15MB, and the two extended ramps together
take at most 12M + 12B/A. As |B+l| and |B+r| are at most 4B, the cruise
takes at most |W|/B + 2(12M + 12B/A). These bounds and the input ranges
give S < 2⁸⁰, the word search sentinel.

Each switch moves by at most 3eM + δ < 4eM, and stays within 3M.
When z is raised to −p, its excess over the ideal z is at most the
rounding loss on p. Any reserved hold is at a nonnegative switch in
the p,z convention. The resulting phases therefore satisfy `Shape`.

Match equal fractions of corresponding phases, even if a phase shrinks
to zero. Keep the two halves of the falling line separate on the cruise
branch even when the rounded cruise vanishes. The sum of absolute changes
in ramp lengths is at most 16eM. Fixed holds change by at most eS + 2δ
in total. The reserved phase changes by at most this plus 16eM and
|S′−S| ≤ eS + δ. Thus the sum R of absolute changes of all lengths
is at most 34eM + 3eS.

* At matching points the acceleration discrepancy on a ramp is at most
  4eM by interpolation. On every positive ideal hold or cruise it is
  zero. Integrating over the original lengths costs at most 64eB in
  velocity. The changed ramp lengths cost at most 3M · 16eM = 48eB.
  Without cruise the holds cost at most
  min(A,3M)(18eM + 3eS) ≤ 234eB by the bound on S. With cruise they
  cost at most A(e(h+k) + 2δ) ≤ 13eB, and the cruise costs zero.
  This bounds the velocity discrepancy everywhere by 400eB, including
  at the final state and at the physical peak.
* For position, integrate that velocity discrepancy over the rounded
  lengths to get at most 400eB S′. In the remaining length terms,
  subtract the common initial velocity. Its contribution is at most
  B|S′−S|, and the rest costs at most min(2B,3MS)R ≤ 108eB S.
  Together these give 400eB S′ + 109eB S + Bδ. Since S ≤ 2(S′+δ) and
  Bδ ≤ eJ² on this domain, this is within 2⁻⁴⁰(J² + B S′).

These estimates concern rounding of an already feasible exact contact.
An endpoint residual alone cannot decide feasibility. The minimum may
jump with a change of one binary64 step in the target.

## Reproduction

Run in the indicated Docker services from the project root, with the
Rattle source mounted under `build/rattle-src`.

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_jerk_general/...)
python3 tests/position_jerk_general_optimality.py rattle/bazel-bin/position_jerk_general/position_jerk_general
# py
python tests/pjgeneral.py cases > build/cases
# rattle
rattle/bazel-bin/position_jerk_general/position_jerk_general < build/cases > build/results
# py
python tests/check_profiles.py position_jerk_general build/cases build/results --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases > build/ruckig
# py
python tests/pjgeneral.py check build/cases build/ruckig --strict
python tests/position_jerk_general_optimality.py build/cases build/results build/ruckig
python tests/position_jerk_general_optimality.py ticks > build/ticks
# rattle
rattle/bazel-bin/position_jerk_general/position_jerk_general < build/ticks > build/replans
# py
python tests/position_jerk_general_optimality.py ticks build/ticks build/replans
```

## Measurements

The strict replay passed on 20,019 generated profiles, 64 edge cases,
90 review inputs and 11,565 one-tick replans. None used the spline.
The binary also rejected 12 invalid rows and continued processing.
On the generated positive optima the largest errors, bounded using both
ends of a rational enclosure and divided by binary64 spacing at T*, were
approximately 1.91176340 ulp here (`pg11624_random`) and 10.3953441 ulp
for Ruckig (`pg04038_random`). At `pg00006_identical` the solver returned
zero and Ruckig returned four seconds.

The old search clipped a negative cruise to zero for
`-0.0019933333333333335 -0.1 0 -0.099 0.1 0.1 1 5`, giving 0.02 s.
The exact search returns about 0.82 s in both orientations. The old
search returned 86 contacts below the time bound and one fallback on
the 90 review inputs.

The `ticks` run uses seed 20261221 and targets one constant-jerk interval
ahead. The old counts use the previous, looser time bound.

| 11,565 valid replans | Fallback | Contacts | Time misses | Below bound | T < T*/2 | Above bound | Worst relative excess |
|---|---:|---:|---:|---:|---:|---:|---:|
| Before retries | 266 | 11,299 | 2,112 | 1,290 | 489 | 822 | 1.57·10⁻¹² |
| After retries | 1 | 11,564 | 2,357 | 1,535 | 734 | 822 | 1.57·10⁻¹² |
| Exact search | 0 | 11,565 | 0 | 0 | 0 | 0 | 9.28·10⁻¹⁷ |
