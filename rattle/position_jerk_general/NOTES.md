# Jerk-limited transfer between arbitrary states

The [spec](../../spec/position-jerk-general-1dof.md#binary64-solver)
defines both profile encodings. Positions are relative to the start.
Read `id pjgeneral D v0 a0 vf af V A J`. Each successful contact row is
`id ok sign p z h k c`. The two switch accelerations are p and −z in
the selected direction. Holds and cruise are in units of J times seconds.
The other row, `id bridge 4398046511104`, selects a fixed-width spline
interpolating the given states. Decode it with the original input.

## Proof boundary

[The search](src/candidates.rt) enumerates both orientations and the
no-hold, one-hold, two-hold and cruise families. It uses a pair of floats
to keep the rounding residual during polynomial evaluation and a Newton
correction after bisection. The search, parsing, reflection and formatting
are in the Rust dialect. Search is a source of proposals outside the
total solver contract. Its comparisons can lose close or repeated roots.

[The total solver](src/motion.rt) works on binary64 words in the selected
orientation. For every valid input and **any** proposed contact, it selects
a contact or a spline and proves `Safe`. The input adapter also gives
`Inputs → Safe`. The solver uses the same dyadic integer arithmetic as
`velocity_state`. No safety decision uses the search's rounded residuals.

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
  of m makes that exactly the residual displacement. This branch is slow
  and has no near-optimality guarantee.

## Time

[Optimality.antt](proofs/Optimality.antt) proves the real minimum and
float bound for the stationary branch. On moving contacts it proves the
rounding implication in [Motion.antt](specs/Motion.antt). The hypotheses
include an attained minimum, a bound on cancellation and five separate
rounding estimates. The missing step is to isolate every relevant real
root in the binary, prove the least feasible choice and establish those
hypotheses or handle ill-conditioned cases separately.

Halving ε to 2⁻⁵¹ with η unchanged, and separately reducing η to 6δ/J,
each failed at the upper inequality of `rounded`. Restoring 2⁻⁵⁰ and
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
```

The strict replay passed on 20,019 generated profiles and 26 additional
edge cases. None of the generated rows used the spline. For positive
optima the largest errors, bounded using both ends of a rational
enclosure and divided by binary64 spacing at T*, were approximately
1.27900621 ulp here (`pg13202_random`) and 10.3953441 ulp for Ruckig
(`pg04038_random`). At `pg00006_identical` the solver returned zero
and Ruckig returned four seconds, about 8.09609 × 10³²³ ulp at zero.
