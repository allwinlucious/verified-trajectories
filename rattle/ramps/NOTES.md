# ramps: what the state solvers share

Velocity from any state and position from any state are the same problem one derivative apart, so their exact
arithmetic and their search for the three phase durations are one library. The jerk-limited solvers `position_jerk_state` and
`position_jerk_general` use its arithmetic. Building any of the four proves it too. It has no theorem about motions; each crate keeps its own spec and proofs.

| File | What it holds |
|---|---|
| [src/nat.rt](src/nat.rt) | exact dyadic rationals, proved |
| [src/limbs.rt](src/limbs.rt) | sums, differences, products and comparisons of vectors of 64-bit limbs, proved |
| [src/motion.rt](src/motion.rt) | the exact 7000 s test and the search for each phase duration, proved |
| [src/guess.rt](src/guess.rt) | floating-point guesses, **nothing claimed** |
| [specs/Lib.antt](specs/Lib.antt) | the decoding of a binary64 word, `Bracket` and `Picked` |

## Arithmetic

A number is `± m · 2^(64 up) / 2^(64 down)`: a sign, one vector `m` of 64-bit limbs with the least one first, and an
exponent that counts whole limbs. Every finite binary64 value adds and multiplies exactly. Compared with the former pair
of vectors `(positive − negative) / 2^r`:

* sums and differences need no bit shifts, only a place to start, and build one vector;
* zero limbs at the start go into the exponent (`tidy`), so a number near `1e-300` has as many limbs as one near 1;
* a comparison looks at signs and then at the limbs from the top (`order_at`), without computing a difference;
* a product adds each row in place into one buffer.

`up` and `down` are not cancelled against each other. The size `e` bounds both and adds up where they could, so
the overflow bounds of the callers are those of the former numbers, and so are the contracts of `plus`, `sub`, `times`,
`decode`, `constant`, `minus` and `at_most`. `difference` and `copy` are new here, and `lead` hands leading digits to the
guesses, with nothing claimed.

`velocity_state`, `position_state`, `position_jerk_state` and `position_jerk_general` all use it.
[Times before and after](../../docs/general-solver-speed.md#done-the-shared-faster-numbers).

The proof is in three files: [Limbs.antt](proofs/Limbs.antt) has one step of each loop as a fact about natural numbers,
[Values.antt](proofs/Values.antt) says what these mean for rationals, and [Lib.antt](proofs/Lib.antt) applies both to the program.

## Search

A phase duration is the largest binary64 word not above its ideal time, found by exact comparisons, so it has one
answer. The search keeps an interval that holds it and probes strictly inside (`pick`): the guess when it lies
inside, else a step from the end it lies beyond that grows eightfold each time, else the midpoint. The contracts of
`pick` and `search` do not mention the guess, so a wrong one costs probes and cannot change the answer. A right one
takes two probes, against about 62 for bisection.

`solve` decides the shape of the profile exactly and tells `guesses` which it is: ramps that meet at an end value,
at `sqrt(q)`, or at the limit with a hold. `guesses` then evaluates the closed form in about twice double precision
and rounds down. For ramps that end at an end value it was exact on every input tried. The misses left are mostly
changes so small (`5e-324`) that `j · change` underflows to zero.
