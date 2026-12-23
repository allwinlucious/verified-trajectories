# ramps: what velocity_state and position_state share

Velocity from any state and position from any state are the same problem one derivative apart, so their exact
arithmetic and their search for the three phase durations are one library. Both binaries depend on it, and building
either of them proves it too. It has no theorem about motions; each crate keeps its own spec and proofs.

| File | What it holds |
|---|---|
| [src/nat.rt](src/nat.rt) | dyadic rationals over 64-bit limbs, proved |
| [src/motion.rt](src/motion.rt) | the exact 7000 s test and the search for each phase duration, proved |
| [src/guess.rt](src/guess.rt) | floating-point guesses, **nothing claimed** |
| [specs/Lib.antt](specs/Lib.antt) | the decoding of a binary64 word, `Bracket` and `Picked` |

## Arithmetic

Each input is a dyadic rational `(positive − negative) / 2^r` with two big-endian vectors of 64-bit limbs, so every
finite binary64 value adds and multiplies exactly. A sum aligns both numerators to the larger exponent; the old
arithmetic of these two crates added the exponents instead, which made every sum longer than the last. Operations
create no leading zero limbs, a sum with a zero side is not copied, and vectors are sized before they are filled.
The file is `position_jerk_state`'s [nat.rt](../position_jerk_state/src/nat.rt) with those last two changes.
`position_jerk_state` still has its own copy.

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
