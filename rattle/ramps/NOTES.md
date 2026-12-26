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
| [src/fixed.rt](src/fixed.rt), [src/fixed_limbs.rt](src/fixed_limbs.rt), [src/buffer.rt](src/buffer.rt) | the same numbers in buffers of fixed size, without the heap, proved |
| [src/motion.rt](src/motion.rt) | the exact 7000 s test and the search for each phase duration, proved |
| [src/jump.rt](src/jump.rt) | the exact tests that accept an answer next to a jump of the least time, proved |
| [src/guess.rt](src/guess.rt) | floating-point guesses, **nothing claimed** |
| [specs/Lib.antt](specs/Lib.antt) | the decoding of a binary64 word, `Bracket` and `Picked`, what an enclosure says (`Close`) and an answer that may be missing (`Known`) |
| [specs/Search.antt](specs/Search.antt), [lemmas/Search.antt](lemmas/Search.antt) | the probe rule of the searches as a function, the number of its probes, and the proof that it is at most 93. `recovery`, `multi_axis` and `determinism_and_steps` use it, and so does the search of this crate, which returns its count. `solve_counted` adds up the counts of a solve |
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

`velocity_state`, `position_jerk_state` and `position_jerk_general` all use it.
[Times before and after](../../docs/general-solver-speed.md#done-the-shared-faster-numbers).

The proof is in three files: [Limbs.antt](proofs/Limbs.antt) has one step of each loop as a fact about natural numbers,
[Values.antt](proofs/Values.antt) says what these mean for rationals, and [Lib.antt](proofs/Lib.antt) applies both to the program.

## Numbers without the heap

[fixed.rt](src/fixed.rt) has the numbers of `nat.rt` on limbs that live in a buffer of 340 with a length
([buffer.rt](src/buffer.rt), [fixed_limbs.rt](src/fixed_limbs.rt)): the same values, the same clauses on value and
size, and no call of the allocator. `motion` computes its exact path on them (`sample`, `duration`, `sample_cycle`,
`ended`, `jerk`), and `shared_motion` the state of a joint in a group, so a control cycle asks for no memory. The room was 272
limbs for `motion` alone, whose longest number has 259; a shared motion needs up to 336. The solvers stay on the vectors of `nat.rt`.

**An operation writes its result into a number that the caller lends**: `set_plus(out, x, y)`, `set_times(out, x, y)`,
`set_decode(out, bits)`, with the clauses that `plus`, `times` and `decode` have in `nat.rt`, about `out.new` where
those are about `result`. `blank()` makes a number to lend, and nothing is claimed about it. The borrow rules keep
`out` apart from the operands, so no proof says that they are apart. A caller with many results makes a few numbers
once and uses them again: the walk of a sample has four for its state, four for the next one and scratch space, all
made in `motion::sample::at`.

**The limbs of a buffer are slots that are not written before they are used** (`std::slot`): `Limbs` is
`[Slot<u64>; 340]` and a length `n`, with the invariant that the first `n` slots are full, and its model is their
contents. A blank number is not set to zeros. The lemmas are in [Buffer.antt](proofs/Buffer.antt).

**Making a number still costs a copy of its 2,760 bytes.** The machine code of `let mut x = blank()` makes the result in
one place and moves it to another, whatever the bytes hold; `#[inline(always)]` and `&mut blank()` did not change that
(2026-12-25). So numbers are made once and lent on. `shared_motion` did not at first: with about 110 numbers for a sample it
took 7.4 µs, with about 60 it takes 6.3 µs, and 3.6 µs on
the heap. An exact sample of `motion` makes at most 26 of these copies, `ended` 12 more and `jerk` 12, so an exact cycle at most 50 (one for each `blank()` in the source): a part of what is
left of its time below.

**Nothing is refused and nothing aborts for lack of room.** A limb past the buffer is not a run-time case: each
operation requires that its result fits, and each caller proves that. For that a number's model carries, next to its
value and size, how far its limbs reach from the point:

    low  = down − up                limbs below the point
    high = up + length m − down     limbs above it          (both stop at 0; a number has at most low + high limbs)

    plus, sub   requires { max x.low y.low + max x.high y.high < room }
                ensures  { result.low ≤ max x.low y.low }    ensures { result.high ≤ max x.high y.high + 1 }
    times       requires { x.low + y.low + x.high + y.high ≤ room }
                ensures  { result.low ≤ x.low + y.low }      ensures { result.high ≤ x.high + y.high }
    decode      ensures  { result.low ≤ 17 }                 ensures { result.high ≤ 17 }

These are sums and maxima of small numbers, so the default tactic proves every use: `motion/src/sample.rt` states the
reach of each number of its walk by the round of the walk (after round `r`, at most `45 + r`, `90 + 2r` and `135 + 3r`
limbs above the point for the acceleration, the speed and the position, and 34, 69 and 103 below), which ends at 259
limbs for the longest number of a sample on arbitrary finite words. The size `e` could not serve: it bounds the two
exponents, by up to `2^51`, not the limbs. The proofs are [Fixed.antt](proofs/Fixed.antt): those of `Lib.antt` with the
buffer's four functions in place of the vector's, and one line per operation for the length.

**How the form was chosen, measured.** The first form returned each number by value, as `nat.rt` returns its vectors.
A number was then 2,200 bytes that were cleared when made and copied for every result. The slowest calls of the
library, natively (Intel Xeon 2.20 GHz, 2026-12-25; the four libraries in turn, three rounds, the same bits),
in microseconds:

| Slowest call | Vectors from the heap (`c2c8fd3`) | Arrays returned by value (`2c32083`) | Lent numbers (`582270fa`) | Lent, limbs not written first (`97a36939`) |
|---|---:|---:|---:|---:|
| `update` that follows | 11.0–11.2 | 68–71 | 15.9–17.5 | 14.8–15.5 |
| `update` after a protective stop | 11.2–11.4 | 32–33 | 7.2–7.9 | 6.7–7.8 |
| `sample` of a planned motion | 13.0–13.4 | 82–83 | 22.9–23.5 | 21.7–22.4 |
| `sample` on arbitrary words | 28.2–28.6 | 88.5–88.8 | 28.4–28.6 | 27.0–27.3 |
| `duration` | 2.7–2.8 | 17.0–17.2 | 4.0–4.1 | 3.5–3.8 |

- The copies were most of it: lending the place of the result made the slowest cycle 4 times shorter.
- Clearing was the next part: an exact cycle makes 33 numbers, and under the counting allocator of the test it cost 6
  to 10 µs almost whatever the length of its numbers (5 to 67 limbs). Slots took that away.
- **What stays, and is accepted**: with its code and its numbers in the caches the slowest following cycle takes 9.0 µs, against 10.4
  to 11.5 µs on the vectors, and the slowest `sample` 9.7 µs against 10.1 µs. In its place among the other calls it
  takes 15 to 19 µs, and the `sample` 22 µs: an exact cycle comes once in some 600 and its 33 numbers span 72 kB of
  stack. Shorter buffers where a shorter reach is proved, or one packed buffer for a walk, would shorten that; neither
  is done ([the measurement](../../spec/determinism-and-running-time.md#a-cycle-before-and-after-the-numbers-left-the-heap)).
- `#[inline]` on the operations changed nothing that could be measured.

A trial with one product in three forms had shown the order beforehand (x86-64 emulation, nanoseconds for a product
of two numbers of 2 to 4 limbs: 13 to 26 on a vector, 59 to 73 in an array of 288 returned by value, 9 to 12 in a
lent buffer). Its program is no longer in the repository; it was `tests/programs/buffer_trial` up to commit
`6f7d2376`.

**From a buffer to the heap.** `fixed::heap` hands a number out as one of `nat.rt`, with the same value and size and
the larger of its two reaches as its window. `motion::sample::length` uses it for callers that plan and go on with the
numbers of the heap (`replan`, the planners for several joints); no control cycle calls it.

**The solvers are not moved**: their numbers are short (2 to 40 limbs) and several are being changed on other
branches. Lent numbers are the form for them too; that work is not done
([what is left](../../docs/determinism-and-running-time.md#the-order-of-the-work)).

## The steps of the exact numbers

Every operation of `nat.rt` and `fixed.rt` has a parameter `work`, to which it adds its steps: one for each pass of a loop and one for the
operation (but none for the outer loop of a product, each pass of which holds a counted inner loop). The clause `steps` limits them by the lengths of the operands, and `least` asks for one or more. In `nat.rt` the counted forms are
`plus_counted` and so on; `plus` is the same function for callers that do not ask. `jump.rt` and `motion::solve_counted` add up in the same way: a solve
takes at most 1,382,340 steps for numbers of the lengths that a change of speed has, and a search at most 7,396 for each word that it
tries. The limits are what the shape of each expression gives, computed one operation after the other from the lengths
([Steps.antt](proofs/Steps.antt), with the lemmas of [Cost.antt](lemmas/Cost.antt)). What they are for:
[the work of a stop](../../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop) and of
[a cycle](../../spec/determinism-and-running-time.md#the-work-of-a-following-cycle).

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

`solve_counted` decides the shape of the profile exactly and tells `guesses` which it is: ramps that meet at an end value,
at `sqrt(q)`, or at the limit with a hold. `guesses` then evaluates the closed form in about twice double precision
and rounds down. For ramps that end at an end value it was exact on every input tried. The misses left are mostly
changes so small (`5e-324`) that `j · change` underflows to zero.

**Counting a search.** [specs/Search.antt](specs/Search.antt) states the rule (`probe`, `stride`), the number of words
on the way to an answer (`probes`) and the number on the way to a word that a search could not place (`stops`).
[lemmas/Search.antt](lemmas/Search.antt) proves that a search by this rule tries at most 93 words in a bracket of the
solvers and at most 100 in any bracket up to the word of `+∞`. The searches of `motion` return their counts with
these, as `search` of `src/motion.rt` does
([spec](../../spec/determinism-and-running-time.md#how-a-count-becomes-a-theorem)).
