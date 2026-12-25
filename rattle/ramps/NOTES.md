# ramps: what the state solvers share

Velocity from any state and position from any state are the same problem one derivative apart, so their exact
arithmetic and their search for the three phase durations are one library. The jerk-limited solvers `position_jerk_state` and
`position_jerk_general` use its arithmetic. Building any of the four proves it too. It has no theorem about motions; each crate keeps its own spec and proofs.

| File | What it holds |
|---|---|
| [src/nat.rt](src/nat.rt) | exact dyadic rationals, proved |
| [src/near.rt](src/near.rt) | enclosures of such numbers in 128-bit integers, proved |
| [src/exact.rt](src/exact.rt) | the exact number behind an enclosure, for the proofs only: it takes no space at run time, proved |
| [src/limbs.rt](src/limbs.rt) | sums, differences, products and comparisons of vectors of 64-bit limbs, proved |
| [src/motion.rt](src/motion.rt) | the exact 7000 s test and the search for each phase duration, proved |
| [src/jump.rt](src/jump.rt) | the exact tests that accept an answer next to a jump of the least time, proved |
| [src/guess.rt](src/guess.rt) | floating-point guesses, **nothing claimed** |
| [specs/Lib.antt](specs/Lib.antt) | the decoding of a binary64 word, `Bracket` and `Picked`, what an enclosure says (`Close`) and an answer that may be missing (`Known`) |
| [specs/Search.antt](specs/Search.antt), [lemmas/Search.antt](lemmas/Search.antt) | the probe rule of the searches as a function, the number of its probes, and the proof that it is at most 93. `recovery`, `multi_axis` and `determinism_and_steps` use it, and so does the search of this crate, which returns its count. `solve_counted` adds up the counts of a solve; `solve` drops them |
| [lemmas/Once.antt](lemmas/Once.antt) | a bracket holds one word, so `Picked` and `Chosen` leave one answer |

## Arithmetic

The contracts bound its length: `limbs` gives the window of each result, the whole limbs that it reaches to either side of the
point, and a number has at most twice as many limbs (`within-window` in `proofs/Limbs.antt`).

A number is `± m · 2^(64 up) / 2^(64 down)`: a sign, one vector `m` of 64-bit limbs with the least one first, and an
exponent that counts whole limbs. Every finite binary64 value adds and multiplies exactly. Compared with the former pair
of vectors `(positive − negative) / 2^r`:

* sums and differences need no bit shifts, only a place to start, and build one vector;
* zero limbs at the start go into the exponent (`tidy`), so a number near `1e-300` has as many limbs as one near 1. They only cancel
  against `down`: once it is 0, the ones that are left stay;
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

## Enclosures

A number `N` of [near.rt](src/near.rt) is `± m · 2^up / 2^down` with `m` below `2^125`, and a bound `k`: the exact number is at most `k` units
away. From `k = 2^126` on, nothing is known. Decoded words and small constants have `k = 0`. A product or a sum that gets too long is cut to 125 bits, and `k` grows
by what that loses. No operation allocates or loops.

`at_most` answers `Some(true)`, `Some(false)` or `None` for *not known*. It is never wrong, which is all that is promised. That it seldom says `None` is measured.

**The proofs see exact numbers.** Each `N` also carries the exact number that it stands for (`Exact`), which has a value in the proofs and no
bytes in the program. So the contracts read like those of the exact arithmetic,

    plus      ensures { result ≡ x.now ⊞ y.now }
    times     ensures { result ≡ x.now ⊠ y.now }
    at_most   ensures { Known result (qleb x.now y.now) }      Known r x = (r ≡ none) ⊎ (r ≡ some x)

and code over enclosures is proved almost as if it were exact. Only the inside of `near.rt` deals with `m`, `k` and rounding ([Near.antt](proofs/Near.antt)).

The proof found a mistake that no test case had shown: in a sum of numbers of very different size, a bound that means *nothing known* could be shifted
down into one that means something.

`position_jerk_general` tries these first and takes the exact numbers where the answer is `None`.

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
