# The general solver: why it takes milliseconds and how to reach microseconds

**Status, 2026-12-24:** all four steps of the [recommended order](#recommended-order) are in the proved binary, with the same output. On a Xeon Gold 5218 it went from
1.2–5.1 ms a call to 81–359 µs with the [first two](#done-the-first-two-steps), to 16–27 µs with the [third](#done-the-shared-faster-numbers) and to about
12–15 µs with the [fourth](#done-enclosures-first), by class of input. That last figure is of the version before the final one, whose input checks were
still exact. The final binary was only timed on a faster cloud machine, where it takes 4.4–7.0 µs.
The rest of this page is the study from before that, so "shipped" means the binary of that time.

This is about the verified binary in [`rattle/position_jerk_general/`](../rattle/position_jerk_general/NOTES.md) and its
[spec](../spec/position-jerk-general-1dof.md). It is an investigation from 2026-12-23. The prototypes were plain Rust, unproved, and are not in the repository.

**Short answer.**

* About 97% of a call is spent in searches that try 64 binary64 words one after the other, each with exact integers of
  about 34 limbs, and up to 275. Nothing in the contract asks for that.
* Two changes bring the average from about 700 µs to about 9 µs: search from a floating-point guess, and store the exact
  numbers without zero limbs. A third, trying each comparison on 128-bit integer enclosures first, brings it to about 4 µs.
* The prototypes gave the same output as the shipped binary, bit for bit, on all 12,085 test cases.
* The contract (`Answer`) stays as it is. The guess needs no proof. The rest is proof work on the arithmetic and on how
  the search result is stated, not on the theorems about motions.
* A bound on the number of steps per call can be proved. A bound in microseconds cannot, with the tools here.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/general-solver-speed-dark.png">
  <img src="media/general-solver-speed-light.png" alt="Mean time per call on a log scale: shipped binary 698 µs, its plain Rust copy 1,461, unused tests left out 1,122, guesses alone 101, faster exact numbers alone 95, guesses with the shared ramps arithmetic 51, guesses with faster exact numbers 9.3, guesses with enclosures first 4.1">
</picture>

## Done: the first two steps

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/general-solver-native-dark.png">
  <img src="media/general-solver-native-light.png" alt="Mean time per call by class of input, on a log scale: between 1.2 and 5.1 ms before, 0.9 to 3.4 ms with the unused tests left out, 81 to 359 µs with the guesses as well, 20 to 27 µs with the shared faster numbers, 12 to 15 µs with enclosures first and the input checks still exact. The edge cases have no point for the last two steps, which were timed on a larger set of them">
</picture>

Compiled binaries, on a native x86-64 machine (Xeon Gold 5218, 2.3 GHz; [data](general-solver-native.json)):

| Mean µs per call | Before | Unused tests left out | And guesses | Slowest before | Slowest now |
|---|---:|---:|---:|---:|---:|
| generated states | 1,481 | 1,103 | **93** | 17,249 | 532 |
| one constant-jerk interval ahead | 1,769 | 1,489 | **139** | 18,860 | 926 |
| gaps, speed saturation, small moves | 1,163 | 987 | **81** | 2,288 | 144 |
| near the changes of regime | 1,418 | 930 | **84** | 2,464 | 131 |
| the same over the whole range | 5,116 | 3,032 | **283** | 36,877 | 1,666 |
| least times of about 7000 s | 1,692 | 1,580 | **198** | 19,675 | 1,133 |
| the whole accepted range | 3,706 | 2,123 | **223** | 38,080 | 1,068 |
| ends of the range | 2,947 | 1,995 | **209** | 35,434 | 1,203 |
| edge cases | 4,822 | 3,416 | **359** | 13,297 | 4,824 |

First 300 cases of each class (66 edge cases). This machine is about half as fast as the one of the study. A one-minute
search for slow inputs on the new binary found 14 ms, with subnormal accelerations; nothing bounds the time of a call.

**Unused tests left out.** The functions of `model.rt` return as soon as the mode has its answer. The specs stayed, and the
existing automatic proof still went through.

**Guesses first.** The proof was less work than [expected below](#guesses-before-exact-probes). The searches now promise what
they find (`Last`), but `floor`, `least_time` and the rows did not have to become relations. Both tests fail for good from some word on, so
there is only one word to find, and it is the word of the old midpoint search (`Once.found`). So the specs still describe the answer
with `bisect`, the program is proved to give the same words, and `Rows`, `Home` and the theorems about motions did not change.
For the least time this needs an argument about motions: a time after an allowed least time is enough too. It was already
proved (`arrive_yes`, `arrive_firm`) and is now stated for the search (`Whole.settles`).

**Recorded statement.** The contract of `fastest`, `Answer`, is unchanged. The [statement](../statements/position_jerk_general.txt) covers
all of `specs/`, so it gained six definitions, and none was changed or removed:

| Definition | Why it is needed |
|---|---|
| `Last` | what a search promises: the last word that passes, whatever was probed |
| `Once` | the condition under which there is only one such word |
| `fits`, `late` | names for the two tests, for a length of the row and for the least time |
| `asked` | `late` for the side and mode that `decide` chooses |
| `Settles` | `Once` for the least-time search of a whole problem; the solver's inner contract assumes it, and `check.rt` proves it for every valid input |

## Done: the shared faster numbers

The numbers of [`ramps`](../rattle/ramps/NOTES.md#arithmetic) are now a sign, one limb vector, and an exponent that counts whole limbs and takes
up zero limbs at the start of the vector as far as it can, as proposed [below](#faster-exact-numbers). `position_jerk_general` and `position_jerk_state` gave up their own copies, so all four
state solvers use them. Compiled and proved binaries before and after, Xeon Gold 5218, 2.3 GHz ([data](general-solver-native.json)):

| General solver, mean µs per call | Before | Now | Median now |
|---|---:|---:|---:|
| generated states | 104 | **26** | 20 |
| one constant-jerk interval ahead | 166 | **26** | 20 |
| gaps, speed saturation, small moves | 93 | **25** | 20 |
| near the changes of regime | 94 | **27** | 20 |
| the same over the whole range | 292 | **24** | 18 |
| least times of about 7000 s | 233 | **20** | 11 |
| the whole accepted range | 244 | **23** | 17 |
| ends of the range | 232 | **22** | 14 |
| edge cases (129, not the 66 of the first table) | 204 | **16** | 5 |

| Other solvers, mean µs per call | Before | Now |
|---|---:|---:|
| `position_jerk_state`, generated / whole range | 141 / 189 | **26 / 21** |
| `position_state`, generated / whole range | 9.8 / 14.2 | **5.9 / 5.1** |
| `velocity_state`, generated / whole range | 10.3 / 15.9 | **6.3 / 5.1** |

* **What is timed.** 300 cases of each class (129 edge cases), whole process less the same number of refused rows, best of 7 runs. So printing the
  answer is included. "Before" was measured again in the same run; the means of the first table differ from it by up to 20%, which is
  the noise between runs on this shared machine. The median is of single rows, each repeated 40 times in
  one process and timed once. Repeating a row flatters it, because the processor learns it; but what a process spends on its first solved rows is spread over 40
  rows here and over 3,000 in the mean. So compare medians with medians only.
* **The 10 µs expected below** were for a machine about twice as fast. There (Modal, CPU not reported), an unproved copy of this step took
  12 µs on generated states, printing included.
* **Slow inputs.** A one-minute random search for slow inputs found 6.6 ms in the binary before and 0.23 ms in this one, again with
  subnormal accelerations. Nothing bounds the time of a call.
* **Same output.** Byte-identical on 23,497 cases of the general solver and 152,090 of the other three.
* **Proof.** The contracts of the arithmetic did not change, so no proof above it did, except for one copied number. No contract of a solver
  changed. The recorded [statements](../statements/position_jerk_general.txt) differ in how a number is stored: `scaled` in place of `dyad`.

## Done: enclosures first

**Decision.** An unproved prototype on top of the third step took the solver itself from 18 to 8 µs on generated states (from 28 to 15 µs with the
printing) on the Xeon. The proof cost could be kept low, because each enclosure carries the exact number that it stands for as a value that exists only in the
proofs. So the step was worth it, and it is in the proved binary.

**What it is.** [`near_model.rt`](../rattle/position_jerk_general/src/near_model.rt) and [`near_solve.rt`](../rattle/position_jerk_general/src/near_solve.rt) are the
solver over the [enclosures of `ramps`](../rattle/ramps/NOTES.md#enclosures). Every comparison answers yes, no or *not known*. After a *not known* the exact solver
answers the whole question from the start. The input checks do the same, one by one.

Mean µs per call of the compiled and proved binaries, printing included, 300 cases of each class (129 edge cases), all three in one interleaved run ([data](general-solver-native.json)).
The final binary, on a native x86-64 cloud machine (Modal, CPU not reported):

| Cases | Before step three | Step three | Enclosures first | Median now |
|---|---:|---:|---:|---:|
| generated states | 50 | 13.5 | **7.0** | 7.5 |
| one constant-jerk interval ahead | 66 | 13.3 | **5.3** | 7.0 |
| gaps, speed saturation, small moves | 46 | 13.2 | **5.9** | 6.7 |
| near the changes of regime | 47 | 13.6 | **6.1** | 6.9 |
| the same over the whole range | 105 | 12.7 | **5.8** | 6.1 |
| least times of about 7000 s | 85 | 9.1 | **4.6** | 4.5 |
| the whole accepted range | 88 | 11.1 | **4.9** | 5.8 |
| ends of the range | 83 | 10.7 | **4.4** | 4.8 |
| edge cases (129) | 69 | 8.1 | **5.0** | 3.1 |

On the Xeon Gold 5218 of the other tables, about half as fast. This is the version just before the last one, whose input checks were still exact; the final binary could not
be timed there, because the machine was not available:

| Cases | Before step three | Step three | Enclosures first, checks exact | Median |
|---|---:|---:|---:|---:|
| generated states | 105 | 26.2 | **15.4** | 10.9 |
| one constant-jerk interval ahead | 167 | 26.0 | **14.4** | 10.9 |
| gaps, speed saturation, small moves | 94 | 26.2 | **14.6** | 10.8 |
| near the changes of regime | 94 | 27.1 | **15.2** | 11.1 |
| the same over the whole range | 292 | 24.1 | **14.0** | 10.0 |
| least times of about 7000 s | 233 | 20.0 | **11.5** | 5.7 |
| the whole accepted range | 244 | 23.2 | **13.0** | 9.1 |
| ends of the range | 233 | 22.0 | **12.2** | 7.7 |
| edge cases (129) | 204 | 16.4 | **13.0** | 4.4 |

* **Against the expectation.** The study [expected](#what-speed-to-expect) 3 to 5 µs for the solver alone on a machine like Modal's. With the printing it is 4.4 to 7.0 µs.
  An earlier run there gave means for the other two binaries that differ by up to 17%.
* **Medians above the mean.** On the cloud machine the median is above the mean in seven of the nine classes. The two are [timed differently](#done-the-shared-faster-numbers):
  the cost of a process's first solved rows, which was not measured by itself, weighs more in the median the faster the solver is, and it is the likely reason. Use the means.
* **How often the exact solver is still needed**, counted in the unproved prototype, not in the final binary, which has no counter: never in the first four
  classes (2,349 to 3,019 cases each), in 30 to 56 of 3,000 cases in the next four, and in 14 of the 129 edge cases ([data](general-solver-native.json), `enclosures_fallbacks`).
* **Slow inputs did not get faster.** They need the exact solver after the enclosures have given up. On the cloud machine, four slow inputs known from random searches
  take 133, 166, 551, 589 µs with step three and 15, 169, 595, 632 µs in the final binary. A one-minute random search there found nothing above 0.18 ms in the final binary, so such a
  search misses slow inputs. On the Xeon it found 0.97 ms in the version timed there, on the last of these four inputs.
  Nothing bounds the time of a call.
* **Same output.** Byte-identical on 23,497 cases of the general solver and 152,090 of the other three state solvers. `fixed_duration` and `moving_axes`, two solvers removed since,
  used the shared numbers through `position_jerk_state` and gave the same 7,500 answers as before.
* **Proof.** `Answer` did not change. Most functions of the second solver are proved automatically, like their exact twins. By hand are the rounding of a product and
  a sum, the two searches, and that an answer which is there is the one of `specs.solve` (`Known`).
* **Found by the proof.** The prototype could turn a bound that means *nothing known* into one that means something, in a sum of numbers of very different size. All
  tests had passed. It is fixed.

## How it was measured

* **A plain Rust copy** was made from the crate's `.rt` files by deleting contracts and ghost code, nothing else. Its
  output is identical to the shipped binary's on all cases, so its counts are those of the shipped algorithm.
* **Cases:** 1,500 from each generator in [`range_test.py`](../tests/range_test.py), 1,519 generated states and 66 edge
  cases, 12,085 in all.
* **Machine:** an x86-64 cloud machine (Modal, CPU model not reported). It is faster than the one in the crate's notes, where
  generated states took 1.3 ms.
* **The copy is slower than the shipped binary:** 1.46 ms against 0.70 ms on generated states. It uses glibc's `malloc`,
  and 35% or more of its instructions are in it; Rattle has its own allocator. So compare prototypes with the copy, and
  expect less than the ratio for a change that mostly removes allocations. The enclosure path allocates nothing.

| Mean µs per call | Shipped | Rust copy | Slowest, copy |
|---|---:|---:|---:|
| generated states | 699 | 1,461 | 12,350 |
| one constant-jerk interval ahead | 771 | 1,635 | 15,151 |
| gaps, speed saturation, small moves | 585 | 1,313 | 2,762 |
| near the changes of regime | 707 | 1,655 | 3,537 |
| the same over the whole range | 1,907 | 4,402 | 30,256 |
| least times of about 7000 s | 658 | 1,442 | 15,828 |
| the whole accepted range | 1,367 | 3,065 | 29,595 |
| ends of the range | 1,098 | 2,474 | 28,671 |
| edge cases | 1,859 | 3,915 | 10,229 |

First 300 cases of each class. Refused inputs are included; they take about 0.1 ms.

## Where the time goes

### By stage

Generated states, 18.7 million instructions a call in the copy:

| Stage | Share of the time | What it does |
|---|---:|---|
| search for the least time | 74% | 64 exact tests `arrive`, one more against 7000 s |
| reading the row off | 23% | 4 searches of 64 steps each, `floor` |
| input checks, preparing the two sides | 2% | |
| choosing direction and mode (`decide`) | 1% | |

Over the whole range the first search takes 85 to 88%.

### By number

A call makes about 4,900 multiplications, 5,200 sums and 2,600 comparisons, with 33,000 allocations. Time follows the
number of limb steps almost exactly (correlation 0.999 between their logarithms, about 6 ns a step in the copy). So a call
is slow for one reason only: long numbers, many times.

| Answered cases | Cases | Mean | Slowest | Limbs in the longest number compared: median, largest |
|---|---:|---:|---:|---:|
| all inputs zero or above 1e-100 | 4,098 | 2.6 ms | 18 ms | 34, 275 |
| a tiny speed or displacement (below 1e-100) | 140 | 6.9 ms | 20 ms | 110, 209 |
| a tiny end acceleration | 33 | 14.7 ms | 31 ms | 137, 270 |

* **Ordinary inputs need a few limbs, and get 34.** The bisection is over words, so its first probe is about `2^-490` s.
  The square and fourth power of such a number has thousands of binary places.
* **Most of those limbs are zero.** Numbers keep trailing zero limbs, a positive and a negative part, and one common
  exponent. `5e-324` beside `1` costs 17 limbs before the first multiplication.
* **The slowest inputs have a subnormal end acceleration.** It is squared and cubed when the sides are prepared, and
  `cruise_ge` then squares twice more. The twelve slowest cases were all in the ramp regime with a target level at or
  above zero. A one-minute search for slow inputs found 65 ms in the copy; the [notes](../rattle/position_jerk_general/NOTES.md#running-time)
  have 89 ms.

### By regime

`mode` is what `decide` chose; the regime is that of the last probe.

| Mode, regime | Cases | Mean, copy | Share of `cruise_ge` |
|---|---:|---:|---:|
| level at or above zero, ramps without a hold | 847 | 6.3 ms | 54% |
| level at or above zero, one hold | 501 | 3.6 ms | 28% |
| level at or above zero, two holds or a cruise | 2,420 | 1.7 ms | 34% |
| level below zero, peak held (modes 3 and 4) | 244 | 1.6 ms | 20% |
| level below zero, peak not held (modes 5 and 6) | 234 | 1.8 ms | 35% |
| refused as longer than 7000 s | 1,378 | 0.1 ms | |

**A test is computed that nothing reads.** `arrive_ramp` and `arrive_held` work out all their conditions and then call
`answer`, which picks. `cruise_ge`, the most expensive one, matters only in mode 2 and only above the speed limit's level.
In the other modes it still runs 47 times a call.

## The remedies

Times are means over generated states. *All classes* is the mean of the eight classes above without the edge cases.

| Prototype | Generated | All classes | Slowest case | Instructions |
|---|---:|---:|---:|---:|
| the copy | 1,461 µs | 2,181 µs | 30 ms | 18.7 M |
| unused tests left out | 1,122 µs | 1,509 µs | 17 ms | 14.3 M |
| that, with the shared `ramps` arithmetic | 776 µs | 1,164 µs | 16 ms | 8.8 M |
| unused tests left out, faster exact numbers | 95 µs | 69 µs | 0.63 ms | 1.6 M |
| guesses alone | 101 µs | 173 µs | 11 ms | 1.26 M |
| guesses, unused tests left out, `ramps` arithmetic | 51 µs | 106 µs | 3.2 ms | 0.68 M |
| guesses, unused tests left out, faster exact numbers | 9.3 µs | 7.8 µs | 79 µs | 0.156 M |
| the last, double-double filter first | 5.1 µs | 4.7 µs | 169 µs | 0.061 M |
| the last but one, **integer enclosures first** | **4.1 µs** | **3.5 µs** | **54 µs** | **0.053 M** |

The first five rows were timed on 300 cases of each class, the others on all of them; "slowest" is over those cases, with
the edge cases. Every prototype gave the right answer on all 12,085 cases. The last one also agreed with the exact prototypes on 4.1 million
random inputs over the whole range, about half of them answered, and with the copy on 11,502.

### Guesses before exact probes

**What.** Evaluate the closed form of the regime in floating point, about twice double precision, and probe that word and
the next. If the guess is wrong, step outward and then bisect, as `pick` does in
[`ramps/src/motion.rt`](../rattle/ramps/src/motion.rt). The regime follows from a few comparisons in `f64`, since `decide` has already
fixed the mode exactly. Then the least time is linear in the target (cruise), a square root (two holds), or a root of one
quartic (a hold, or none), found by a safeguarded Newton iteration.

**Gain.** 14 times alone. Probes for the time fall from 64 to 2.00 a call, for the row from 4 × 64 to 8.

**What the guess has to get right.** All of these were misses first, at 66 to 83 probes each:

* when the area turns back just after the target (modes 4 and 6), take the first of two nearly equal roots: approach from below, and use the longer
  precision for the slope too;
* respect the lowest allowed level, also when the final acceleration is negative;
* bound the root by the coefficients, or a limit of `1e9` beside a small move uses up the iterations;
* solve tiny motions scaled by a power of two, or the coefficients underflow.

After that, 3 of the 12,085 cases needed more than 8 probes for the time. A miss costs time, never accuracy.

**Proof cost: medium.** Nothing is claimed about the guess. But the contracts now say `result ≡ specs.bisect ...`, which
names the midpoint search itself. They have to say what the search finds: the last word that passes, with the next one failing.
That is `Last` in [`Grid.antt`](../rattle/position_jerk_general/lemmas/Grid.antt), and the two theorems that use the
search (`Grid.floored` and `Timed.least_close`) already use only `Last`. The work is in
[`specs/Solve.antt`](../rattle/position_jerk_general/specs/Solve.antt), where `floor`, `least_time` and the rows are functions: they
become relations or take the found words as arguments, and `Rows`, `Home`, `Whole` and `Lib` follow. `Answer`
does not change. The recorded statement in `statements/` does, because it covers all of `specs/`.
[`ramps`](../rattle/ramps/NOTES.md) has the same search proved with such a contract (`Bracket`).

### Faster exact numbers

**What.** A sign, one limb vector without zero limbs at either end, and an exponent that counts whole limbs. Sums need no bit
shifts, comparisons need no subtraction, and products are loops over one buffer.

**Gain.** 12 times alone, and 5.5 times on top of the guesses. It also takes most of the tail away. It helps
every comparison, including those that a filter leaves over.

The [`ramps`](../rattle/ramps/src/nat.rt) arithmetic is a smaller step, 1.4 times: this crate already has 64-bit limbs and
aligned sums, and what `ramps` adds is fewer copies and reallocations. It is worth taking only as the place where the new
numbers go, so that `velocity_state`, `position_state` and `position_jerk_state` get them too.

**Proof cost: medium, and contained.** The contracts of `plus`, `times`, `sub`, `at_most` and `decode` stay. New are the loop
invariants of an in-place product and of signed subtraction, and the trimming of zero limbs. Everything above the
arithmetic is proved from those contracts and does not see the change. Not tried in Rattle.

### Unused tests left out

**What.** Return as soon as the mode has its answer, and compute `cruise_ge` only where it is read.

**Gain.** 1.3 times on generated states, 1.7 near the changes of regime. With 2 probes instead of 64 it still
counts, since each probe is then a larger part of the call.

**Proof cost: low.** `specs/Model.antt` keeps its definitions. The program's functions branch where `answer` branches, and
`model-arrive-returns` is one automatic call today (`grind_qf`). Expect a few such lines per function.

### Fixed-size numbers

Not as the only representation: the longest number compared had 275 limbs, so every number would take over 2 KB.
As a first try with a fallback they are the enclosures below.

### Integer enclosures first

**What.** Keep a number as `m · 2^e` with a 128-bit `m`, and a bound `k` on the error in units of `2^e`. Short numbers are exact (`k = 0`).
Products and sums are cut to 125 bits and add to `k`. A comparison answers *yes*, *no* or *not known*; only the last one builds the
exact numbers. Far-apart exponents cost nothing.

**Gain.** 2.3 times on top of the rest. On four classes (generated states, one interval ahead, gaps and small moves, near
the changes of regime) no case needed an exact number. The other four large classes had 21 to 45 fallbacks in 1,500 calls each,
and the 66 edge cases had 20, mostly while rounding the row, choosing the mode and probing the time.

**Proof cost: medium to high, but the main risk is settled.** A small Rattle crate was built for this question: enclosures
of unsigned 64-bit numbers with a cut product, a comparison with three answers, and a test made of both. The contracts say, for
all rationals,

    ensures { (p q : ℚ) → 𝟘 ≼ q → specs.Holds x p → specs.Holds y q → specs.Holds result (p ⊠ q) }
    ensures { (p q : ℚ) → specs.Holds x p → specs.Holds y q → specs.Tells result p q }

It builds with no axioms and no unproved modules, from about 70 lines of proof. The combined test needed no proof by hand.
Still to do: signs, sums with different exponents, a 256-bit product from 64-bit parts, a version of `arrive`, `decide` and the
row functions that can say *not known*, and the fallback. That is a second copy of `model.rt` and part of `solve.rt`, about 900
lines, unless a trait over both kinds of numbers serves.

### A floating-point filter

**What.** The same idea with double-double numbers and a running error bound.

**Gain.** Slightly less than the enclosures (5.1 µs), for two reasons. It is not exact on short numbers, so ties such as "the
switch is exactly the limit" go to the exact numbers: it fell back 967 times in the 1,519
generated calls while rounding the row. And underflow needs an extra term
in every bound.

**Proof cost: high.** Every operation needs a rounding-error theorem, with underflow. The first prototype got 3 of the 66
edge cases wrong because one conversion ignored underflow. **Not recommended**, since the integer version is faster, simpler to
prove and has no such case.

## What is left at 4 µs

The enclosure prototype on generated states, in nanoseconds:

| Decode and check | Two sides | Direction and mode | Test against 7000 s | Test at zero | Guess | Two probes | Row |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 313 | 436 | 550 | 533 | 81 | 374 | 878 | 962 |

The test against 7000 s can wait until the time is found, and is then a comparison of words, except next to 7000 s. The
row repeats two decodings per probe. These might save another microsecond; that is an estimate, not a measurement.

## Recommended order

1. **Leave out the unused tests.** *Done.* Small, and it makes everything after it cheaper to try.
2. **State the search by what it finds, and probe guesses first.** *Done.* The largest gain for its proof work. With the current
   arithmetic about 100 µs in the copy, probably less in the binary.
3. **Faster exact numbers, in `ramps`,** and move this crate and `position_jerk_state` onto them. *Done.* About 10 µs on the machine of the study.
4. **Integer enclosures first,** in `ramps` as well. *[Done](#done-enclosures-first).* About 4 µs.

Check each step with byte-identical output on the test cases, as was done for the other two state solvers.

## What speed to expect

* **After steps 1 to 3:** about 10 µs on average, and under 0.1 ms for nearly every input.
* **After step 4:** 3 to 5 µs on average, and most calls under 10 µs.
* **Below 1 µs:** not with this method. One exact-enough test costs about 0.4 µs, and a call needs at least the choice of direction,
  two probes and the row.
* **Outliers remain.** A one-minute search for slow inputs, run twice, still found 0.6 and 0.7 ms with enclosures, and 0.5 ms
  with exact numbers only. These inputs have subnormal accelerations, exact ties and a missed guess (78 probes).

These are prototype times on one machine. Rattle's compiler, allocator and bounds may shift them either way.

## Can a time bound per call be proved?

**Steps: yes.** The functions are total and the searches run on fuel, so the count is already finite by construction. Three
bounds are needed, none proved yet:

* **Probes.** The search in `pick` needed up to 83. A search that tries the guess and its neighbour and then bisects needs at most
  2 + 64, by the same fuel argument as now. The row needs at most 4 such searches.
* **Length of the numbers.** Every input is a multiple of `2^-1074` below `2^1024`, and each expression has a fixed
  degree. The contracts already bound the exponents (`size`), but loosely, and say nothing about the number of limbs. That needs a
  length clause on each operation.
* **Work per operation.** At most the product of two lengths. To state the total, the functions would return a counter, or the
  clauses would bound fuel times length.

The provable bound would be far above the real worst case: all lengths and all probes at their largest together.

**Microseconds: no.** Rattle has no contract about time, and its threat model excludes timing, and memory and stack can still
run out. A limit in time can only be measured, for a given machine, by a search for slow inputs like the one above.
With enclosures the ordinary path has a fixed number of operations on fixed-size numbers and no allocation, which makes such
a measurement far more trustworthy than today's.

## Not settled

* The worst inputs come from short random searches, not from an argument.
