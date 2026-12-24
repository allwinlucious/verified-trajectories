# The same bits again, and how many steps a call takes

The statements are in [spec/determinism-and-running-time.md](../spec/determinism-and-running-time.md). This page
has the working material: every loop and recursion of the proved crates with its bounds, the loops that need a
change before a useful bound can be proved, and the order of the work that is left.

**Where it stands.** Both properties are proved for one small package,
[`rattle/determinism_and_steps`](../rattle/determinism_and_steps/NOTES.md), as a pattern. For the shipped library
neither is proved: equal bits are tested ([`tests/check_repeat.py`](../tests/check_repeat.py)), and the step counts
below are read from the code and from a model of the search rule
([`tests/search_probes.py`](../tests/search_probes.py)).

## The search that every solver uses

Every search over binary64 words keeps a bracket `(lo, hi)` and ends at `hi == lo + 1`. Its next probe is

- the float **guess**, if it lies strictly inside the bracket (this happens at most once: afterwards the guess is
  an end of the bracket);
- otherwise a **growing step** from the end that the guess lies beyond, while the step is smaller than the bracket;
- otherwise the **midpoint**.

The step starts at 1 and grows eightfold up to `2^59` (`ramps`, `motion`, `position_jerk_state`,
`position_jerk_general`; in `multi_axis` up to `2^60`, with the same steps), or doubles up to `2^61`
(`fixed_duration`, `moving_axes`). With a right guess a search takes 2 probes. It is not a plain bisection, and its
worst case is **longer** than one (63 or 64 probes): when the guess is at an end and the answer far from it, all
growing steps are taken first.

The termination proof of each search has the measure `hi - lo`: every probe lies strictly inside. That is a proved
bound of the width of the first bracket, `2·10^17` to `9.7·10^18` probes. The real worst cases, by the model:

| Bracket of the first call | Rule | Probes at most |
|---|---|---:|
| `(0, word of 2^44)`: `ramps`, `position_jerk_state`, `position_jerk_general` | eightfold | 85 |
| `(0, word of ∞)`: `motion`'s `sample` and `duration` | eightfold | 88 |
| `(0, word of 1e9)` and `(0, word of 8192)`: `multi_axis` | eightfold | 84 |
| `(word of 1e-6, word of 1e9)`: `multi_axis`, the speed along a line | eightfold | 78 |
| `(0, word of 2^52)`: `fixed_duration`; `(t, word of 7000 + 1)`: `moving_axes` | doubling | 124 |
| `(0, full + word of 2^52)`: `fixed_duration` | doubling | 126 |

`tests/test_search_probes.py` checks these numbers, checks the model against trying every answer and every guess
on small brackets, and checks that the model has the constants of `ramps/src/motion.rt`. The other copies of the
rule were read by hand. For the first row the pattern package **proves 93** for a counted copy of the search.

**Inputs that reach it.** A guess of 0, or any guess at or beyond an end, with an answer far from that end. A
duration of one second in `(0, word of 2^44)` with a guess of 0 takes 84 probes. The guess functions return 0 when
their float estimate is not a number in their range: a product that underflows (changes of speed or position
near `5e-324`), overflows, or is a NaN. `ramps/NOTES.md` names the first: "The misses left are mostly changes so
small (`5e-324`) that `j · change` underflows to zero." The repeat test runs such inputs; no test measures their
time.

## Every loop and recursion

Read from the sources by [`tests/loops.py`](../tests/loops.py): 36 loops and 34 recursive functions.
[`tests/test_loop_inventory.py`](../tests/test_loop_inventory.py) fails when a loop or a recursion of the sources
is not in this table, or the reverse, so the table is kept when a solver changes. The bounds are not checked by
it. `main.rt` of each program has no contract and is left out.

`controller`, `velocity`, `velocity_state` and `position_state` have **no loop and no recursion** of their own.

Columns: *Proved* is what the termination proof gives, as the measure written in the crate's
`proofs/Invariants.antt` (a `for` loop has none: its count is its range). *Believed* is the bound read from the
code. `n` is the number of joints, `|x|` a length in limbs or words. Probe counts are those of the table above.

| Crate | File | Function | Kind | Count | Proved | Believed | One pass does |
|---|---|---|---|---:|---|---|---|
| ramps | `src/limbs.rt` | `add` | loop | 2 | `m - i`, `n - i`: the shorter length, then the rest of the longer | the same, exact | one add with carry, one `push` |
| ramps | `src/limbs.rt` | `take_away` | loop | 2 | `m - i`, `n - i` | the same, exact | one subtract with borrow, one `push` |
| ramps | `src/limbs.rt` | `fill` | loop | 1 | `k - i`: the gap between the units of two numbers, in limbs | the same; at most 32 between two decoded words, not bounded by any contract | one `push` |
| ramps | `src/limbs.rt` | `trimmed` | loop | 1 | `n`: the length | the zero limbs at the top, plus 1 | one compare |
| ramps | `src/limbs.rt` | `order` | loop | 1 | `i`: the longer length | the same, reached by equal numbers | two compares |
| ramps | `src/limbs.rt` | `first_row` | loop | 1 | `length y - i` | the same, exact | one multiply with carry, one `push` |
| ramps | `src/limbs.rt` | `add_row` | loop | 1 | `length y - i` | the same, exact | one multiply-add with carry |
| ramps | `src/limbs.rt` | `mul` | loop | 1 | `length x - i` | the same, exact | one `add_row`: `\|y\|` limb steps |
| ramps | `src/limbs.rt` | `zeros` | loop | 1 | `length x - k` | usually 1 | one compare |
| ramps | `src/motion.rt` | `search` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes; **93 proved for the counted copy** | `decode`, `times`, `plus`, one or two `at_most`, with `root` a square: exact numbers of sizes up to 20000 |
| motion | `src/near.rt` | `at` | loop | 1 | `7 - i` | 7 | one phase on enclosures: constant work, no allocation |
| motion | `src/near.rt` | `below` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes | `decode`, `sub`, `times`, `at_most` on enclosures: constant work |
| motion | `src/sample.rt` | `search` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes | `decode`, `times`, `at_most` on exact numbers |
| motion | `src/axes.rt` | `plan_axes` | loop | 2 | the range, and `length axes - i` | `n` each | exact compares, one `push` |
| ffi | `src/axes.rt` | `fill` | loop | 1 | `length planned - i` | at most 32, by the contract | one copy of a trajectory |
| multi_axis | `src/solve.rt` | `all_valid` | loop | 1 | the range | `n` | float tests |
| multi_axis | `src/solve.rt` | `longest` | loop | 1 | the range | `n` | one float compare |
| multi_axis | `src/solve.rt` | `holds` | loop | 1 | the range | the number of caps: 4, or `n` along a line | `times`, `at_most` on exact numbers |
| multi_axis | `src/solve.rt` | `last` | loop | 1 | `hi - lo`: `4.7·10^18`, or `2.2·10^17` along a line | 84 probes, or 78 | `pick`, one `holds` |
| multi_axis | `src/solve.rt` | `first` | loop | 1 | `hi - lo`: `4.7·10^18` | 84 probes | `decode`, `times`, `at_most` on sizes up to 20000 |
| multi_axis | `src/solve.rt` | `path` | loop | 1 | the range | `n` | float guesses, three exact operations, one `push` |
| multi_axis | `src/solve.rt` | `still` | loop | 1 | the range | `n` | one `push` |
| multi_axis | `src/solve.rt` | `straight` | loop | 1 | the range | `n` | one `last` search over 4 caps |
| multi_axis | `src/solve.rt` | `together` | loop | 2 | the range, and `length joints - i` | `n` each | the fastest motion of a joint; then up to three `first` searches and one `last` |
| position_jerk_state | `src/guess.rt` | `guesses` | loop | 1 | the range | 64 | float |
| position_jerk_state | `src/motion.rt` | `find_lin` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes | `decode`, `times`, `at_most` |
| position_jerk_state | `src/motion.rt` | `find_rise` | recursion | 1 | `hi - lo` | 85 probes | about 50 exact operations, sizes up to `2·10^7` |
| position_jerk_state | `src/motion.rt` | `find_hold` | recursion | 1 | `hi - lo` | 85 probes | about 50 exact operations |
| position_jerk_state | `src/motion.rt` | `find_cruise` | recursion | 1 | `hi - lo` | 85 probes | about 50 exact operations |
| position_jerk_general | `src/guess.rt` | `near` | loop | 1 | the range | 80 | float |
| position_jerk_general | `src/guess.rt` | `refine` | loop | 1 | the range | 60 | double-double float |
| position_jerk_general | `src/solve.rt` | `find` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes | `decode`, `times`, `sub`, and compares with squares, sizes up to `10^8` |
| position_jerk_general | `src/solve.rt` | `find_time` | recursion | 1 | `hi - lo` | 85 probes | one `arrive`: straight-line exact arithmetic, not counted |
| position_jerk_general | `src/near_solve.rt` | `find` | recursion | 1 | `hi - lo` | 85 probes | the same on enclosures: constant work |
| position_jerk_general | `src/near_solve.rt` | `find_time` | recursion | 1 | `hi - lo` | 85 probes | the same on enclosures: constant work |
| brake | `src/guess.rt` | `careful` | loop | 2 | the ranges | 16 and 4 | float |
| brake | `src/nat.rt` | `add_mul` | recursion | 1 | `length x + length y` | the longer length, plus 1; **not a jump**: one frame per word | one multiply-add, one `push` |
| brake | `src/nat.rt` | `mul` | recursion | 1 | `length x` | the same; not a jump | one `add_mul` over `y` and the partial product |
| brake | `src/nat.rt` | `le` | recursion | 1 | `length x + length y` | the longer length, plus 1 | one compare |
| brake | `src/nat.rt` | `shift` | recursion | 1 | `k` | `k / 32 + 1`; not a jump; `k` is the size of the other operand of a sum | one `push` |
| position | `src/nat.rt` | `add_mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `le` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `shift` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| scurve | `src/exact.rt` | `add_mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| scurve | `src/exact.rt` | `mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| scurve | `src/exact.rt` | `le` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| scurve | `src/exact.rt` | `shift` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position_jerk | `src/exact.rt` | `add_mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position_jerk | `src/exact.rt` | `mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position_jerk | `src/exact.rt` | `le` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position_jerk | `src/exact.rt` | `shift` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| fixed_duration | `src/guess.rt` | `climb` | loop | 1 | the range | 64 | float |
| fixed_duration | `src/solve.rt` | `longest_rise` | recursion | 1 | `hi - lo`: `4.8·10^18` | 124 probes | `decode`, `times`, `at_most` |
| fixed_duration | `src/solve.rt` | `fall_of` | recursion | 1 | `hi - lo`: below `9.7·10^18` | 126 probes | five exact operations |
| fixed_duration | `src/solve.rt` | `climb` | recursion | 1 | `hi - lo`: below `9.7·10^18` | 126 probes | about 50 exact operations **and one whole `fall_of` search** |
| fixed_duration | `src/solve.rt` | `wait` | recursion | 1 | `hi - lo`: `4.8·10^18` | 124 probes | six exact operations, sizes up to 70000 |
| moving_axes | `src/guess.rt` | `reach` | loop | 2 | the ranges | 56 each | float |
| moving_axes | `src/guess.rt` | `slowest` | loop | 1 | the range | `n` | one `reach` |
| moving_axes | `src/solve.rt` | `all_valid` | loop | 1 | the range | `n` | exact compares |
| moving_axes | `src/solve.rt` | `rows` | loop | 1 | `length joints - i` | `n` | a whole solve of one joint in a given duration |
| moving_axes | `src/solve.rt` | `release` | recursion | 1 | `hi - lo`: `4.7·10^18` | 124 probes | **a whole solve of one joint** |
| moving_axes | `src/solve.rt` | `settle` | recursion | 1 | `last - t`: `4.7·10^18` | **not known** | a solve and one `release` search |
| moving_axes | `src/solve.rt` | `common` | recursion | 1 | `last - t`: `4.7·10^18` | **not known** | `n` solves, one `release` search, one `settle` |

Whether the backend turns a recursion whose call is last into a jump was not found out. If it does not, a search
is at most 127 frames deep. Where an exact number is still alive at the call (`ramps::motion::search`, `wait`,
`find_rise`, `find_hold`), its release comes after the call, so it is not a jump in any case.

## From the public functions

What each public function can run is in the [spec](../spec/determinism-and-running-time.md#the-numbers). The
paths, read from the code:

- `plan` picks one row; each row is straight-line code around one solver. Velocity control without a jerk limit
  runs no loop and allocates nothing. The rows through `ramps::motion::solve` run 2 or 3 searches. Position
  control between moving states runs `motion::sample::search` at most once, then up to 8 searches of
  `position_jerk_state`, or the enclosure solver of `position_jerk_general` (at most 6 searches of constant work)
  and, where the enclosures cannot tell, its exact solver from the start (6 more).
- `sample` runs a loop of 7 and three searches on enclosures. Only when an enclosure comparison cannot tell does
  it run the exact path: about 100 exact operations and three exact searches.
- `duration` and the controller's `update` **always** take the exact path. So every control cycle runs three
  exact searches of up to 88 probes and allocates memory.
- `stop` runs `brake`: float code with loops of 16 and 4, and exact arithmetic of fixed shape on narrow
  conditions. When `brake` refuses the state, it plans in velocity control.
- `plan_axes` is linear in the number of joints, which only the C function bounds (32). Along a straight line it
  runs three searches whose every probe is a loop over the joints.
- `controller`, `release` and `halt` run no loop.

## Exact numbers

**The limb numbers of `ramps`** (used by `motion` and the moving-state solvers): a sign, limbs, and two limb
exponents. A product costs `|x|·|y|` limb steps and is `|x| + |y|` long; a sum costs and is as long as the longer
operand plus the gap between the two units. Each operation allocates one or two vectors, each with its final
capacity, so no `push` allocates again. **Every probe of every exact search allocates.**

No contract bounds the number of limbs. The size `e` in the contracts bounds the two exponents, and reaches `2^51`
in `motion`. A length bound would follow from a bound on the magnitude and on the unit, and neither is in a
contract. Believed, from the exponent range of binary64: at most about `33 k + 2` limbs for a polynomial of degree
`k` in the words, so about 200 limbs for a sampled position on arbitrary words, about 70 for a trajectory that
`plan` made, and about 18 limbs per degree inside the solvers.

**The older numbers** of `brake`, `position`, `scurve` and `position_jerk`: two vectors of 32-bit words and a bit
exponent, written as recursions. Leading zeros are kept, so the lengths depend on the shape of the expression and
on the exponents, hardly on the values, and every sum is longer by the other operand's exponent over 32. For one
comparison of `brake/src/quick.rt` this was added up: numbers of about 650 words, a recursion 471 deep. These
functions run only on narrow conditions (near `7000 s`, near the capacity of a move).

**The enclosures** have fixed size: no loop, no allocation.

## Loops that need a change

| What | Why no useful bound can be proved as it is | The change |
|---|---|---|
| Every search (16 recursions, 2 loops) | The measure is the width of the bracket | **Program**: the search returns its count, as the pattern does, and its caller drops it. One addition per probe. Or proofs only: a measure of the pattern's kind, which then appears in no theorem. A plain bisection after a failed guess would lower 85 to about 64, at the cost of the two-probe case |
| `moving_axes::solve::settle` and `common` | Each call passes one stretch of durations that is blocked for one reason, and nothing says how many stretches there are | **Spec** (a theorem on how often the reason can change along the duration) or **program** (a counter that refuses after a fixed number) |
| `fixed_duration::solve::climb`, `moving_axes::solve::release` | A search inside each probe of a search: `126 × 126` and more | Bounded once the searches are, but large. A smaller bound needs the inner search to start from the last answer |
| The limb loops of `ramps` | Their counts are lengths that no contract bounds | **Contracts and proofs**: a length bound in the type of the numbers or as clauses of each operation, and the resulting bound at each use |
| The older numbers | Lengths and depths follow from sizes that their users do not state; recursion uses a frame per word | **Program**: replace them by the limb numbers, as the moving-state solvers already did. Otherwise size clauses through their seven users |
| The allocator | Its work is not a step of this code, and a refusal aborts | **Program**: fixed buffers, as the enclosures have, or one buffer per call |
| `plan_axes` and the many-joint solvers | Linear in a length that only `ffi` bounds | a `requires` on the length |
| `update` | Three exact searches and allocation on every cycle | **Program**: enclosures first, as `sample` has |

## The order of the work

Determinism and steps are separate lines of work, and both go crate by crate from the leaves up, because a
caller's clause needs its callees'.

**The same bits.** For each function, one more clause that gives the result as a function of the arguments
([why](../spec/determinism-and-running-time.md#what-has-to-be-added-for-the-rest)). No body changes.

1. `velocity`: `fastest`, `with_duration` and `run_case` get the clause that `plan` and `too_long` already have
   in effect. Then `motion`'s row for it is the first whole path through `plan`.
2. `ramps`: `pick` (done in the pattern), `search` as a recursion on fuel, the guesses. `nat` and `limbs` already
   give their results as rationals; their representation (limbs) does not reach a result.
3. `motion::sample`, `duration`, `sample_cycle`: the lemma that one word fits `Toward`. No new clause.
4. `scurve`, `position`, `position_jerk`, `brake`: float code. The clause is the code again; the work is showing
   that no NaN arises in `mul_add`.
5. `velocity_state`, `position_state`, then `position_jerk_state`, `position_jerk_general`: guesses and searches.
6. `motion::plan`, `stop`, `multi_axis`, `plan_axes`, `controller`, `ffi`.
7. `fixed_duration`, `moving_axes`.

**Steps.**

1. `ramps`: a length bound for the limb numbers, and the counted search in place of `search`. Every crate above
   inherits both.
2. `motion::sample` and `duration`: counts for `search` and `below`, then a clause for each function: at most
   3 × 88 probes on enclosures and 3 × 88 on exact numbers.
3. The moving-state solvers: a count for each of their searches (the same proof as the pattern's, with the
   bracket of each).
4. The older numbers: replaced, or their sizes stated.
5. `plan`, `stop`, the controller, `ffi`: sums of the counts of their callees.
6. `multi_axis`, with the number of joints as a parameter.
7. `fixed_duration` and `moving_axes`, after `settle` and `common` have a bound.

Steps of the two lists that touch a solver wait for the branches that are changing the solvers (`brake`, the four
moving-state solvers, `moving_axes`, `fixed_duration`).

A bound in seconds is a third piece of work, after the counts: the count times a measured or analysed cost per
step on a named machine, with the allocator replaced or bounded.

## Checking

    docker compose run --rm py python -m unittest discover -s tests -p 'test_search_probes.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_loop_inventory.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_repeat_checker.py'
    docker compose run --rm py python tests/search_probes.py
    docker compose run --rm rattle python3 tests/check_repeat.py      # needs build/libmotion.so

The proofs of the pattern: `bazel build //determinism_and_steps` in `rattle/`, as for every crate
([reproduce.md](reproduce.md)).
