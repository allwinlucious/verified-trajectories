# Jerk-limited transfer between arbitrary states

The [spec](../../spec/position-jerk-general-1dof.md#binary64-solver)
defines both profile encodings. Positions are relative to the start.
Read `id pjgeneral D v0 a0 vf af V A J`. Each successful contact row is
`id ok sign p z h k c`. The two switch accelerations are p and −z in
the selected direction. Holds and cruise are in units of J times seconds.
`id invalid` signals a malformed row or a failed domain check, even for
identical states. The proof covers `inputs = true → Inputs` only.
`id fallback 4398046511104` means **no practical contact found**. Decode
the spline with the original input. Its duration exceeds 4.39·10¹³ s.
This realistic case still reaches it after retries.

```text
track_edge_25044 pjgeneral -0.0028628417546078914 -2.8629935258528825 0 -2.8625382121179093 0.9106274699460213 2.8629935258528825 1.3466589754458342 910.6274699460213
```

## Proof boundary

[The search](src/candidates.rt) enumerates both orientations and the
no-hold, one-hold, two-hold and cruise families. It uses a pair of floats
to keep the rounding residual during polynomial evaluation and a Newton
correction after bisection. The search, parsing, reflection and formatting
are in the Rust dialect. Search is a source of proposals outside the
total solver contract. Its comparisons can lose close or repeated roots.
After a rejected first choice, the search retries in time order. It clips
switch and hold parameters up to A·2⁻⁴⁴ outside their bounds. Every
attempt must pass the same solver checks.

[The total solver](src/motion.rt) works on binary64 words in the selected
orientation. For every valid input and **any** proposed contact, it selects
a contact or a spline and proves `Safe`. The input adapter also gives
`Inputs → Safe`. The solver uses the same dyadic integer arithmetic as
`velocity_state`. AnTT proves the algebraic switch, peak and integrated
endpoint conditions for contacts, and only the `Bridge` inequalities
for splines. The pointwise bounds and spline construction below are
arguments by hand.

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

## Time

[Optimality.antt](proofs/Optimality.antt) proves the real minimum and
float bound only for identical states. Phase 2 is open for moving states.
Acceptance gives no time guarantee. The former solver proof ignored
both acceptance and `IsLeast`. The standalone `error_sum_bound` lemma
adds five assumed rounding errors under a bound on cancellation for
any reference sum. The binary still lacks proofs of root isolation,
least feasible choice and those rounding hypotheses.

Halving ε to 2⁻⁵¹ with η unchanged, and separately reducing η to 6δ/J,
each failed at the upper inequality of `error_sum_bound`. Restoring 2⁻⁵⁰ and
7δ/J passed. These experiments concern the conditional rounding theorem.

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

The strict replay passed on 20,019 generated profiles and 28 additional
edge cases. None used the spline. For positive
optima the largest errors, bounded using both ends of a rational
enclosure and divided by binary64 spacing at T*, were approximately
1.27900621 ulp here (`pg13202_random`) and 10.3953441 ulp for Ruckig
(`pg04038_random`). At `pg00006_identical` the solver returned zero
and Ruckig returned four seconds, about 8.09609 × 10³²³ ulp at zero.

On the 90 supplied spline cases, retries produced 89 contacts and one
fallback. All passed Phase 1 replay. Of the contacts, 86 fell below
the time bound. Both orientations of
`-0.0019933333333333335 -0.1 0 -0.099 0.1 0.1 1 5` have slightly
negative cruise proposals. Clipping admits a 0.02 s contact before
the 0.82 s one, while T* is about 0.82 s.

The review measured 2,777 misses among 13,571 positive-optimum `ok`
rows one control tick ahead (0.1 to 10 ms of constant jerk). It reported
640 far below T* (e.g. 0.001 s versus 0.801 s) and a worst relative
excess of 7.3·10⁻¹³. It supplied neither the total low-side count nor
the seed. The separate `ticks` run above uses seed 20261221 and measures
the time bound while requiring Phase 1 on every row.

| 11,565 valid replans | Fallback | Contacts | Time misses | Below bound | T < T*/2 | Above bound | Worst relative excess |
|---|---:|---:|---:|---:|---:|---:|---:|
| Before retries | 266 | 11,299 | 2,112 | 1,290 | 489 | 822 | 1.57·10⁻¹² |
| After retries | 1 | 11,564 | 2,357 | 1,535 | 734 | 822 | 1.57·10⁻¹² |

Alongside cancellation and fallback, endpoint tolerance is a third
obstacle. The exact minimum can jump across nearby targets. In rational
replay, `tick3704` took 0.0005 s against T* ≈ 0.01432 s with normalized
endpoint error only 7.92·10⁻²¹ (the larger of |Δv|/V and |Δx|/(1+VT)).
A 2⁻⁵² cutoff would retain 1,420 short misses and reject 169 of the
9,207 contacts meeting the time bound. At 2⁻⁷⁰ it would reject all
short misses but also 9,199 of those 9,207. These counts filter the
contacts returned with retries; they do not model the further retries a
tighter cutoff would cause. We kept 2⁻⁴⁰.
