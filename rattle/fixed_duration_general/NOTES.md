# One joint in exactly the given duration, with any end accelerations

## Different limits in each direction

[`directional::directional`](src/directional.rt) takes a limit for each direction, `v_min, v_max, a_min, a_max`.
The [spec](../../spec/motion.md#promise-a-given-duration-with-limits-per-direction) has
the guarantees and the rule for "impossible", and [the mathematics](../../docs/math.md#a-limit-for-each-direction) the way to the answer. It is in this crate and not in one of its own because the
answer for equal limits is this crate's `check::fixed`, called with the same words: one crate has both contracts, and
the one for one limit is a case of the one for two.

An example with a gap in the durations: start and end at the speed 0 and the acceleration 1, no displacement, `v` in
`[−2, 4]`, `a` in `[−1, 2]`, `J = 1`.

    start fixeddirectional 0 0 1 0 1 -2 4 -1 2 1 0
    gap   fixeddirectional 0 0 1 0 1 -2 4 -1 2 1 1
    end   fixeddirectional 0 0 1 0 1 -2 4 -1 2 1 4
    held  fixeddirectional 0 0 1 0 1 -2 4 -1 2 1 5

    start ok 1.0000000000000000e0 1.0000000000000000e0 -1 0 -1.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0 1 0 1.0000000000000000e0 -1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0
    gap ErrorImpossible
    end ok 1.0000000000000000e0 1.0000000000000000e0 -1 1 1.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0 1 1 1.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0
    held ok 1.0000000000000000e0 5.0000000000000000e-1 -1 1 1.0000000000000000e0 1.0000000000000000e0 5.0000000000000000e-1 5.0000000000000000e-1 1 1 1.0000000000000000e0 1.0000000000000000e0 5.0000000000000000e-1 5.0000000000000000e-1

The words after `ok` are those of the answer for one limit: `P`, the weight, and two rows, each with its direction,
its number and four numbers. Rows of its own have the numbers 0 to 2, the form of a whole motion, and `P` is the
cap on the acceleration limits that the move needs: in all three the cap on `[−1, 2]` is halved once, to the pair
`[−1, 1]`, and not again, because the end accelerations are 1. An answer of
narrowed limits (`Narrowed`, below) is an answer for one limit in either of its forms, with its `P`.
[`phases`](../../tests/phases.py) reads both as it reads the rows for one limit.

**The program is a solver that is not trusted and a test that is.** The lengths of an extreme motion have square
roots, so no row of binary64 numbers is that motion. [directional.rt](src/directional.rt) rounds the lengths in up
to 28 ways (`seek`) and promises nothing of them. Each candidate goes through `fits`, and the answer through
`sound`: exact arithmetic on binary fractions (`ramps::nat::D`) for the lengths, the duration, the acceleration and
the speed at every switch and turning point, and the end. Only what passes is given. The functions of the test are
written a second time in [specs/Directional.antt](specs/Directional.antt) with rational numbers, and each function
of the program is proved to compute the one of the same name. So a wrong rounding cannot become a wrong answer; it
can only become no answer.

**The contract** ([specs/Lib.antt](specs/Lib.antt), `Directional`) has a case for each answer.

* `Equal`, exactly when `v_min` is `−v_max` and `a_min` is `−a_max` in their bits: the answer of `check::fixed` for
  `v_max, a_max`, with its two clauses `Fixed` and `Halved`. The text that `main` prints is the same too: 6000
  requests give the same bytes as `fixedgeneral`, and the same bytes as the program before this change.
* `Mixed (P, m, low, high)`: the limits differ, the input is valid, and `P` is the lowest cap on the acceleration
  limits (`Lowered`): at most the larger limit, and short of its word by a whole number of times `2⁵²`, which halves
  it that often. The pair under the cap is `floored n P` and `capped p P`: each limit as given where its size is at
  most the cap, and the cap in its place where it is larger. Both are at least `2⁻⁵⁰⁰` in size (`proper`); the rule
  does not refuse the pair (`refuses ≡ false`); and the cap cannot be halved again (`halvable ≡ false`: it is below
  `2⁻³⁹⁹`, or an end acceleration is outside the pair under half of it) or the rule refuses the pair under half of
  it (`refuses ≡ true`). The answer passes the test with the pair under the cap for its limits and its allowances
  (`passes ≡ true`).
* `Narrowed x`: `x` has the contract for one limit of the request with each pair of limits narrowed to the smaller
  size (`Inner`). A motion within the narrowed limits is within the limits of the request. The clause has no
  condition: that the program gives this answer only where the rule refuses or no rows pass is in the source and
  tested, not in the contract.
* `Rejected Impossible`: the rule refuses, and the solver for one limit returns an error for the narrowed request (`NoInner`: `Impossible`, or
  `InvalidInput` where it is not valid under the narrowed limits).
* `Rejected InvalidInput`: the inputs are not those of
  [position_jerk_directional](../position_jerk_directional/src/check.rt) with a duration in `[0, 7000]`.
* `Undecided` (`ErrorUndecided`): the rule does not refuse, the search finds no rows (`search ≡ none`), and the narrowed
  request gives an error, as above. `search` in [specs/Search.antt](specs/Search.antt) is the search of [directional.rt](src/directional.rt) as a function:
  the cap, the rows that are tried for each direction in their order, and the weight. The program runs it only where the rule does not
  refuse, and is proved to agree with it there. It says nothing of a motion, only that the program may not give up where its own search
  has an answer.

**The rule for "impossible"** (`beyond`) asks the exact table of [table.rt](src/table.rt) for the furthest motion at
the target `D − R/2` and for the least far one at `D + R/2`, with `R` the allowance of the spec. `R/2` is the margin
of a refusal for one limit, and the end of an answer may be `2R` off, as for one limit. `ErrorImpossible` is the
rule for the given limits, and it is said of exactly `T`: a single possible duration that is no binary64 number,
`1/3` in [the example](../../docs/verified-code.md#a-duration-that-no-binary64-number-is), is refused at both of its neighbours. That is decided.

**The cap that the move needs** (`descend`). An allowance that is a share of the given limits is no share of the
move: from rest to rest in 7000 s under limits of `9e8`, twice the allowance of the given limits is `1.43`, an
answer that stands still for a move of 1 was within it, and the program's answer for a move of `1e-4` ended `8.1e-5`
short, because the weight is one binary64 number between two motions that end `1.2e13` apart. So the larger
acceleration limit is halved, as a cap on both, while the rule, asked with the pair under half the cap and its own
allowance, does not refuse: 64 halvings at a time, then 8, then one, at most 23 questions to the table. The rows,
the test and the allowances are those of the pair under the lowest cap: `a` in `[−1.0e-7, 1.0e-7]` and the end within
`1.1e-12` for the move of 1, and `[−1.2e-11, 1.2e-11]` and `1.4e-16` for the move of `1e-4`. The table is only asked
for limits that hold both end accelerations: it has the motion of no time whatever the limits are. The speed limits
are not lowered, as for one limit.

**Why a cap on both limits** and not both halved together: halved together two limits keep their ratio, the
allowance is that of the larger one, and a move needs the smaller. With `a` in `[−1e-6, 8e8]` a move of 1 from rest
to rest in 7000 s would keep a pair `[−3.1e-8, 2.5e7]` with twice the allowance `1.43`, more than the move. Under the
cap the pair for that move is `[−8.9e-8, 8.9e-8]` and the end is within `9.9e-13`.

**What is left.** The
cap is not lowered below an end acceleration, and different limits have no form *apart*: with `a0 = 1` the move of
`1e-4` has the pair `[−1.7, 1.7]` and may end `1.9e-5` off. And next to the furthest motion, with limits far apart,
the cap stays far above the smaller limit and the allowance is a larger share of the move, up to `2.5e-6` from rest to rest in the
requests of the tests: the rule takes a cap as soon as a motion under it ends within half its allowance of the
target, so a target within about `1e-6` of the furthest motion gets the furthest motion under the cap, which ends up
to `3.4e-7` of the move before the furthest motion of the given limits. From rest to rest the share is bounded by an
inequality that is [an argument](../../docs/math.md#a-limit-for-each-direction), not a clause of the contract; the checker holds every answer to it. It
is `2⁻³⁴` of the move, as for one limit, under two conditions: `P` is at most four times the smaller acceleration
limit, and `min(P T, V) ≤ 32 v` with `v` the speed limit in the direction of the move and `V` the larger one. Without
the second, a move that a speed limit of `1e-6` holds up under another of `8e8` has `2R = 2.9e-7 |D|` with `P` far
below the acceleration limits.

[DirectionalExact.lean](../../lean/Trajectories/DirectionalExact.lean) proves that a `0` of the table for a target
means that no motion of the duration ends at that target or beyond (`side_far`, `side_near`), and that where
neither target has a `0` a motion of the duration ends between the two (`side_within`).
[specs/DirectionalTable.antt](specs/DirectionalTable.antt) is the Lean definition of one direction (`side`), translated by
[tools/directional_table.py](../../tools/directional_table.py). No proof checker compares the two texts: see
[what you have to trust](../../docs/trust.md).

**A limit that is widened.** From equal limits, widening one speed limit, one acceleration limit or one of each by
any amount keeps `ok`: the narrowed limits of the new request are the old limits, so `Narrowed` is there to give if
nothing else is. From rest to rest over
`2 + 1e-13` in 4 s with `J = 1`, `v` in `[−2, 2]`: `a` in `[−1, 1]` is `ok` as before, and `a` in
`[−1.0000000000000002, 1]`, which was `ErrorImpossible` with the exact answer of the first version, is now `ok`
with the weight 1. From different limits with rows of its own, a wider limit keeps `ok` because the motion within
the given limits that was within `R/2` of the target still is. Two cases are left: a `Narrowed` answer to different
limits when the narrower limit is widened, and equal limits of which both of a pair are widened.

**Not proved.**

* That an answer which passes the test keeps the limits *between* the tested points. The argument is
  [here](../../spec/motion.md#promise-a-given-duration-with-limits-per-direction); for one limit this step is the
  theorem `Drives`, for different limits it is not written in AnTT.
* That `Undecided` never comes. No request of the tests gets it. The requests that are hardest for the roundings
  have an end speed on a speed limit of `1e-6` and the duration at an end of the possible ones: what is left of the
  duration then has to go into a hold and not into a cruise. Four roundings are there for them (the free row with
  the second or the first hold for what is left, a row that never passes zero with the second hold, and the row of
  the speed limit with the second hold), the tests have such durations (`edge` in `hard_cases`, and `brink_cases`
  for a start that already reaches the limit), and of 550,000 requests at an end of the possible durations, made
  apart from the tests, none is without rows (200,000 of them with such a start; 120,000 went through the exact
  check). A proof needs an error analysis of the roundings, hardest where a speed limit of `1e-6` has an
  allowance of `1e-19` and the speed changes by `1e9` on the way.
* That "the rule does not refuse" means a motion within `R/2` of the target, in AnTT. It is Lean's `side_within`
  about Lean's table; the contract has the translated table, and the proof of the program does not use the theorem.
* The share of the move from rest to rest: [an argument](../../docs/math.md#a-limit-for-each-direction) that the checker holds the answers to.
* That `Narrowed` is given only where the rule refuses: tested.

**The program.** [table.rt](src/table.rt) computes the table on exact binary fractions, with denominators cleared
and with the sign of `q + s√g` decided from the signs of its terms and one comparison of squares.
[directional.rt](src/directional.rt) has the test, the candidates, the halving and the decision. The halving is its
one recursion, [counted](../../docs/determinism-and-running-time.md); the square roots of the candidates are
`position_jerk_general`'s `floor`. The 8495 test
requests take 0.37 s with reading and printing (an emulated x86-64 on an ARM laptop with nothing else running),
about 43 µs each; a program without the lowering takes 0.25 s for them. The lowering asks the table up to 23 times
more.

**Tests.** `python3 tests/check_fixed_directional.py`, in CI:

* `check`: every answer on 8495 requests: limits that are powers of two, limits that are no binary fractions of
  each other, limits anywhere in `[1e-6, 1e9)` with moving states, states on a limit, targets at the end of a
  row and one binary64 number, `R/4`, `R/2`, `R` and `3R` beyond it, and durations next to an end of the possible
  ones (where a switch of a row is on `a0` or `af`, and the single ramp), on it or a few binary64 numbers off; 600
  of them have the end speed on a speed limit of `1e-6` and a start that already reaches it (`brink_cases`). The
  checker does not use the test of the
  program. It reads the rows as the sampler does, integrates them with exact arithmetic and requires the
  guarantees of the spec; it decides the rule with the square roots of the exact rows and requires
  `ErrorImpossible` exactly where the rule refuses and the narrowed limits have no answer; and an answer where the
  rule refuses has to be the program's answer for the narrowed limits, byte for byte. For rows of its own the
  checker reads `P` as the cap, builds the pair under it itself, requires that the rule does not refuse that pair
  and that the cap cannot be halved again or the rule refuses the pair under half of it, and takes the limits and
  the allowances of that pair for the rows. From rest to rest it also requires the share of the move from [that
  argument](../../docs/math.md#a-limit-for-each-direction). 3839 answers have rows of
  their own (1108 of them for a target beyond the furthest motion, within the allowance; 816 rows have a hold for
  what is left of the duration). 3122 of them are under a cap below the larger limit, in 1455 with the smaller
  limit as given and in 1667 with both lowered, and 717 have the limits as given; the halving ends
  where the rule refuses in 1269, at an end acceleration in 2325 and at the floor `2⁻³⁹⁹` in 245 (moves
  of no distance). 83 answers are of narrowed limits, all where the rule refuses; where it does not, an answer
  that does not pass as rows fails the check (seven answers with rows are, byte for byte, also the answer of the
  narrowed limits: a cap below both limits, with speed limits of one size). 4522 requests are refused (133 in a gap
  after the least time), 0 are `ErrorUndecided`, which fails the check. Seven requests are of the kind that a review
  found without rows: the end speed on a speed limit of `1e-6`, a start whose acceleration, taken to zero, reaches
  that limit, and the duration at an end of the possible ones; a unit test shows that a cruise for what is left
  fails there on the speed limit or on the time. Four requests are those of the second review: from rest,
  and from the acceleration 1, over 1 and over `1e-4` in 7000 s under limits of `9e8`. Seven are those of the third:
  limits `8e14` apart, where the answers end within `1.1e-16` of the move, and the move of 1 with limits `1e3` to
  `1e12` apart. Eleven are next to the furthest motion with limits far apart, four of them the worst ends of the search
  below. Of 42 answers from rest to rest, 23 have an allowance within `2⁻³⁴` of the move, the bound for one limit, 9
  a larger share next to the furthest motion (up to `2.5e-6`), and 10 are moves below `1e-270`, at the floor of the
  halving, of which nothing is required. A motion below the least time of the least-time checker's
  reference fails too; that reference is not asked for durations below `1e-30 s`, where it loses the motion at
  constant speed over a displacement of `5e-321`.
* `equal`: the requests of the checker for one limit, written with two equal limits, give the same bytes.
* `widened`: each `ok` request with each of its four limits one binary64 number wider. Of 14084 such requests from
  different limits and 16896 from equal limits none is `ErrorImpossible`, and every answer goes through the whole
  of `check`: the word `ok` alone is not taken.
* `table`: Lean runs its own `rows` ([DirectionalRows.lean](../../lean/scripts/DirectionalRows.lean)) on the valid
  requests with unequal limits, and on each with the two targets of the rule. It gives the checker's two numbers,
  and a `0` exactly where the checker's rule refuses: 8428 requests, with 3311 refusals for the furthest motion and
  3353 for the least far.
* `against`: Ruckig gets the 2753 requests of moderate size with `T` as its minimum duration. Where the program has
  a motion it keeps `T` in 994 of 995 and reports an error in one. Where the program refuses it takes a longer
  duration in 1690 and reports an error in 18; an error is not counted as agreement, and more than one in twenty
  fails the comparison. 50 requests next to an end of the possible durations or displacements are not compared: a
  request is compared if a motion exists or not in the same way when `T` and `D` move by a millionth, `D = 0` too,
  and a refusal only if no duration that near stands alone. Two refusals `3e-14 s` below a least time that no
  longer motion follows showed why: Ruckig keeps such a duration, within its tolerances.
* Wrong programs, each refused by a proof in
  [tests/attacks](../../tests/attacks/fixed_duration_general/proofs/Directional.antt): the upper limits in both
  directions, a refusal without an allowance, the two rows exchanged, a solver that never refuses and so has a
  motion inside a gap, a solver that refuses the first duration after a gap, and three under limits of `9e8` in
  7000 s: one that names the given limits and stands still for a move of 1, one that names the cap that the move
  needs and stands still, and one that gives the rows of the given limits for a move of `1e-4` and ends `8.1e-5`
  short. Without `Lowered` the contract admits the first and the third. Under `a` in `[−1e-6, 8e8]` the two that
  stand still are refused again, and a ninth program with them, which names the cap `2.5e7` that two limits halved
  together would keep. Each takes the eleven inputs, and a
  test shows its answer and the program's on the request of the proof.
* Twenty-four wrong changes to the program itself: the proof build fails on each. In the table (another row
  number, a comparison of a square root turned), in the rule (no allowance in one direction, the whole allowance
  instead of half, a refusal only if both directions refuse, `ErrorImpossible` where the rule does not refuse, rows
  where it does), in the test (a weight above 1, no turning points, `a_max` for both switches), around it (rows
  given without the test, the rows exchanged, the upper limits for the narrowed ones, equal speed limits taken for
  equal limits, no check of the duration), and in the halving (never lowered; the rows under the cap named as the
  given limits; the rows of the given limits under the name of the cap; rows under half the cap that is named; no
  test that the lowered limits are within the given ones; a halving that stops at the cap 1; several halvings at
  once without asking the rule; a cap that leaves the limit upwards, or the limit downwards, as given).
* A search for the largest error against the move, run once and not in CI: 12,000 requests with limits far apart
  in acceleration, in speed and in both, moves from `1e-300` to `1e13`, speeds on a limit, and half of the targets
  next to the furthest motion. Every answer passes the checker, none is `ErrorUndecided`. The worst end against
  the exact best is `3.3e-7` of the move from rest to rest and `1.8e-6` with speeds at the ends, both where the
  answer is the furthest motion under the cap; inside what the cap reaches it is `3.0e-11` from rest to rest.

## Equal limits

[`check::fixed`](src/check.rt) moves one joint from `(0, v0, a0)` to `(D, vf, af)` in exactly the duration `T`, under limits
`V, A, J` on speed, acceleration and jerk, or says that this can't be done.
[The specification](../../spec/motion.md#one-joint-in-a-given-duration) says in words what [`specs/Contract.antt`](specs/Contract.antt)
says in AnTT. Everything is proved: no axioms, no unproved modules.

**The answer** is a limit `P` on the acceleration that the motion needs, a weight `m` in `[0, 1]`, and two rows: the motion of
the duration `T` within `P` that goes least far, and the one that goes furthest. The joint drives `1 − m` times the first plus `m`
times the second, at every instant. A row names two switch accelerations and two holds, and which length is what the others leave of `T`.

It has one of two forms. **Apart** (row numbers 3 to 5): the joint removes `a0` at the full jerk, drives a *middle* that starts and ends without
acceleration, and builds up `af` at the full jerk. `P`, `m` and the rows are those of the middle alone, and the two end ramps are exact. **Whole** (0 to 2):
they are those of the whole motion. This form is only given when no middle arrives. With `a0 = af = 0` the middle is the whole motion.

## What is proved

The function is total, so it returns on every nine binary64 words. `Fixed` in [`specs/Lib.antt`](specs/Lib.antt) says of the result:

| Result | What is proved |
|---|---|
| `Ok` | the input is valid, and the answer is `Told`: `Apart`, or `Whole` with `NoMiddle`. In both `P` is `Needed`, and the rows drive within it |
| `ErrorInvalidInput` | the input is not valid; no valid input is refused this way |
| `ErrorImpossible` | the input is valid, and `Unreached`: no motion of a duration in the step to `T` ends within `2⁻⁴⁴ a T⁺² + 2⁻⁵² (abs v0 + abs vf) T⁺` of `D`, with `a` the smaller of `A` and `max(abs a0, abs af) + J T`, or within `2⁻⁴⁴ V T⁺`, whichever is less |

`T⁺` is `T + 2⁻¹⁰²² (1 + 1/J)`. `answers` in [`specs/Solve.antt`](specs/Solve.antt) is the program's own test for `Ok`. For a valid input the contract says that the result is `Ok` exactly when it is true, so
two callers agree on it.

With `T` as a real number, an answer in the form *whole* says:

* **Exactly `T`.** The lengths of each row are nonnegative and their sum is `T`, not up to rounding.
* **Within the limits.** Both rows (`Follows`), and their mix, keep the acceleration within `P` and the speed within `(1 + 2⁻⁴³) V` at
  every instant.
* **On target.** The mix ends at the acceleration `af` exactly, at a speed within `2⁻⁴³ min(P T⁺, V)` of `vf`, and within
  `2⁻⁴² P T⁺² + 2⁻⁵⁰ (abs v0 + abs vf) T⁺` of `D`, and also within `2⁻⁴² V T⁺`.
* **`P` is needed.** `P ≤ A`, and `P/2` is no more than the jerk limit lets an acceleration become in the time `T`. And `P/2` is at most an end
  acceleration, or no motion within `P/2` arrives. `P/2 ≤ 2⁻⁴⁰⁰` is allowed too.
* **`HasRoomIn`.** Some motion takes a duration in the step to `T` between the two end speeds and accelerations. Without it, standing
  still could answer a change of speed below the tolerance.

* **`NoMiddle`.** No motion between the end ramps arrives.
* **`Alone`**, in the clause `last`. The solver finds none either, which is a little more: `NoMiddle` speaks of a quarter of the tolerance.

In the form *apart* the middle has all of these for its own distance, speeds and duration, with the acceleration `0` at both ends. `Joined` says it of the whole motion, end ramps
included: exactly `T`, within `A` and `(1 + 2⁻⁴³) V` at every instant, `af` exactly at the end, the error of the speed that of the middle, and the error of the position that of the middle
and what the error of the speed covers in the last ramp.

The *step to `T`* is `T` and the real numbers between it and the binary64 number before it. **Every error is a share of the motion,**
never of a limit alone: `P T²` and `P T` are the size of a motion that needs the acceleration `P`, and no motion is larger than `V T` and `V`. The smaller size counts. The reasons are in
[the mathematics](../../docs/math.md#exactly-the-given-duration). The first contract had only shares of `V T`, and a joint that never moves met it on small moves under limits near `1e9`. The second had only
shares of `P T²`, and such a joint met it on long cruises. The third had one `P` for the whole motion, which cannot be below an end acceleration. A program that removed `a0` in a
quarter of a millisecond and then stood still for 7000 s met it, 0.85 m off the target. The program itself missed such targets by up to 0.6 mm. That is why the end ramps are set apart.
[`tests/attacks/fixed_duration_general`](../../tests/attacks/fixed_duration_general/src/lib.rt) proves that this wrong program met the clauses from before, and that these refuse it.

**The number of steps.** `lower`, `halve` and `halve_middle` halve the limit. A halving takes 1 from the exponent of a number below `10⁹`, and none goes below
`2⁻⁴⁰⁰`. So there are at most 429 for one form, and the solver is called at most 432 times: once for the whole motion, once for the middle, once at a guessed limit, and once for each halving of one of
them. The measure of the three recursions is `halvings` in [`proofs/Invariants.antt`](proofs/Invariants.antt). Each word of a row, and
the weight, is rounded by `find` of [`position_jerk_general`](../position_jerk_general/src/solve.rt): from a guess outwards in steps that grow by 8, then by bisection. That is at most 85
tests for a word. This last count is an argument on the code and not a theorem: the measure proved there is only that the bracket shrinks.

Outside the proof, as in the other crates: [`main.rt`](src/main.rt), which parses the numbers and prints the result; the Rattle
compiler and the AnTT checker; and that the contract says what the spec means.

## How it works

The numbers are scaled as in [`position_jerk_general`](../position_jerk_general/NOTES.md#how-it-works), so that the jerk limit is 1 and
every comparison is one of exact numbers, after squaring at most one root.

1. **Two directions** (`solve`). The furthest motion is asked of the joint, and the least one of its mirror image.
2. **Is there a motion?** (`place`). Each duration has one level. It is open unless the duration is before that of the first
   level, or between those of the levels `−√g` and `√g`.
3. **The row** (`level`). The switches and holds of the level, or the ramps to the speed limit with a cruise, rounded to words. One
   length is left out, and is what the others leave of `T`.
4. **The mix** (`mix`). Where both rows end is computed exactly (`covered`). The weight is the rounded quotient. A target that
   is beyond an end by more than the tolerance is refused.
5. **Is there an answer?** (`attempt`). `A` is halved without asking, down to about `max(abs a0, abs af) + J T`, and the solver is called once.
6. **The middle** (`core` in [`middle.rt`](src/middle.rt), `tighten`). Its distance, speeds and duration are exact numbers in scaled units, and the solver is asked about it. If it finds a motion, the limit is
   halved as long as it still finds one, and the last one is `P`. If it finds none, the same is done for the whole motion.
   The clause `last` says that the solver finds nothing at `P / 2`, and for a whole motion also that it finds no middle (`Alone`).

`attempt` is the first call of the solver, for an input that is known to be valid. It also gives the reason of a refusal, `Never`, `Far` or
`Near`, and [`Refused`](specs/Contract.antt) says what each one proves. [`moving_axes_general`](../moving_axes_general/NOTES.md) asks only `attempt` during its search, and
`tighten` at the end.

### Enclosures first

Every number that decides something is there twice. [`near_rows.rt`](src/near_rows.rt) and [`near_solve.rt`](src/near_solve.rt) are [`rows.rt`](src/rows.rt) and
[`solve.rt`](src/solve.rt) over the [enclosures of `ramps`](../ramps/NOTES.md#enclosures), 128-bit integers with an error bound. Each function either gives the value of the same
function of the specs or `None`, where the enclosures do not tell, and that is its whole contract (`Known`). `within` and `middle` ask them first and take the exact solver only after a `None`,
so the answer is the same word for word, and `answers`, `Last` and the other clauses did not change. The limits (`first`, `keeps`, `first_middle`) and the middle's duration (`timed`) work in the same way.
The enclosures need no memory from the heap. The end of a row (`covered`) is computed there with fewer products and sums than in the specs, and a hold of no time is left out.
[`proofs/Steps.antt`](proofs/Steps.antt) shows that the polynomials are the same.

### The limit of the middle is guessed

`P` is a limit at which the solver finds a middle while it finds none at `P / 2`. [`halvings`](src/guess.rt) computes in binary64 how often `A` can be halved, from how far a middle gets in its time
within a limit. `skip` halves that often without asking, and the solver is asked there (`guessed`). `halve_middle` goes on from the answer, so a right guess takes two calls of the solver. If there is no motion at the
guess, `attempt_middle` starts from the top as before. Nothing is claimed about the guess. What `skip` keeps is proved: every limit on the way is one that may be tried (`Reached`).

## The proof, in reading order

It imports the lemmas of [`position_jerk_general`](../position_jerk_general/lemmas/), which are about any level and any motion.

| File | What it shows |
|---|---|
| [`lemmas/Setup`](lemmas/Setup.antt) | a joint in scaled units, for a limit on the acceleration far below that of an input |
| [`lemmas/Exact`](lemmas/Exact.antt) | rounded phases with one length left out are sound, and take exactly the duration |
| [`lemmas/Timed`](lemmas/Timed.antt) | `level` gives the words of the one level that takes the time |
| [`lemmas/Spot`](lemmas/Spot.antt) | `place` tells exactly whether that level is open, and where the gap is |
| [`lemmas/Move`](lemmas/Move.antt) | the profile of an open level is a motion, with a cruise if it needs one, and no motion of the same duration goes further |
| [`lemmas/Reach`](lemmas/Reach.antt) | no motion of a duration in the step goes further than the profile, but for a little |
| [`lemmas/Served`](lemmas/Served.antt) | so every row of `furthest` is right, and `none` means that no motion takes the duration |
| [`lemmas/Shares`](lemmas/Shares.antt), [`Cruised`](lemmas/Cruised.antt), [`Sharp`](lemmas/Sharp.antt) | the errors of a rounded row are shares of its acceleration and time, and of the speeds at its ends |
| [`lemmas/Slower`](lemmas/Slower.antt) | what a slightly shorter duration costs, in the same shares |
| [`lemmas/Final`](lemmas/Final.antt), [`Phased`](lemmas/Phased.antt), [`Placed`](lemmas/Placed.antt) | the same in the units and the direction of the input |
| [`lemmas/Covered`](lemmas/Covered.antt), [`Weight`](lemmas/Weight.antt) | the ends that the program computes are the true ones, and the weight hits the target |
| [`lemmas/Before`](lemmas/Before.antt) | the step to `T`, in scaled units |
| [`lemmas/Total`](lemmas/Total.antt) | one call of the solver is right |
| [`lemmas/Halved`](lemmas/Halved.antt), [`Lowered`](lemmas/Lowered.antt), [`proofs/Tight`](proofs/Tight.antt) | halving a limit: when it ends, what a lower limit still allows, and that `P` is needed |
| [`lemmas/Middle`](lemmas/Middle.antt), [`proofs/Inner`](proofs/Inner.antt) | the middle is a problem of the solver, with the numbers that the program computes, and its `P` is needed |
| [`lemmas/Joined`](lemmas/Joined.antt) | the end ramps and the rows of a middle are one motion of the duration `T` within the limits, and where it ends |

## Tests and time

[`tests/check_fixed_duration_general.py`](../../tests/check_fixed_duration_general.py) decides every answer on fractions, with no
tolerance but those above, every refusal at the end of the step, just after its beginning and wherever the possible durations start or
stop in it, and that the solver finds nothing at half of `P` and no middle beside a *whole* motion: no such motion ends within 7/8 of the tolerance. The last eighth is
left for the rounding of the solver's rows, so an answer that breaks `last` only there would pass. Its cases put targets at, just inside and just outside the two ends, and durations next to the least one and to
the gap. Three in ten are small moves under limits near `1e9`, one in ten is a long cruise under such limits, and one in eight has large end accelerations that last for a small part of the time. The proved program
answers 60,000 of them (seed 77) with 42,268 motions (33,670 *apart*, 8,598 *whole*), 17,721 refusals and 11 invalid inputs, and no failure. That run tested half of `P` and the middle only up to a quarter of the tolerance. The present check ran on 18,000 cases (seeds 1 and 91), with no failure.
Of the 4,224 answers of seed 1, 3,283 have a `P` that can be doubled; it refuses 3,280 of them then.

[Its tests](../../tests/test_fixed_duration_general_checker.py) show that it refuses wrong programs, each on small moves under limits of
`9e8`: one that never moves, one that moves the wrong way, one that ignores a small change of speed (from rest and at speed) or a small distance at speed, and one that
names a `P` that is not needed, also for a target just beyond reach. With large end accelerations it refuses one that only removes them and stands still, in both forms, and one that gives a *whole* motion although there is a middle, or although the solver has one just beyond its reach. On long cruises it refuses one that never moves, and one that answers a target 4 % beyond reach.

10,000 of these cases (seed 77) take 3.8 s together with reading and printing, on an AMD Ryzen 7 9850X3D in Docker with much other work on the
machine: 0.38 ms each on average, before the enclosures and the guess of `P`, when an answer needed a call of the solver for each halving. These are measured times, not bounds. What is bounded
is the number of steps.
