# The same bits again, and how many steps a call takes

The statements are in [spec/determinism-and-running-time.md](../spec/determinism-and-running-time.md). This page
has the working material: every loop and recursion of the proved crates with its bounds, the loops that need a
change before a useful bound can be proved, and the order of the work that is left.

**Where it stands.** Equal bits are proved for the seven solver crates of [the table below](#one-result-crate-by-crate), for `sample`,
`duration` and `sample_cycle` of `motion`, and for a control cycle that follows its motion. The number of probes is proved for
the searches of `recovery`, `multi_axis` and those same calls of `motion`. **No clause counts the work inside a probe**; for the searches of
`motion` the length of the numbers in it is bounded. The pattern for both is a small package,
[`rattle/determinism_and_steps`](../rattle/determinism_and_steps/NOTES.md). For the rest, planning above all, equal bits are tested
([`tests/check_repeat.py`](../tests/check_repeat.py)), and the step counts below are read from the code and from a model of the search rule
([`tests/search_probes.py`](../tests/search_probes.py)).

## One result, crate by crate

A clause `exact` says that the result is the value of a function of the arguments. A crate counts here when each function
that another crate can call has one, or a contract that is proved to admit one result. Private helpers are named where they
have none.

| Crate | Equal bits | Steps |
|---|---|---|
| velocity | proved: `exact` on all five functions | no loop and no recursion |
| scurve | proved: `exact` on every function of `src/motion.rt` | no search. The recursions of the exact numbers (`src/exact.rt`, private, without `exact` clauses) have no proved bound beyond their termination measure |
| position_jerk | proved: `exact` on `fastest`, `run_case` and the functions below them; the cube root is the one number nearest to the real root | no search. The recursions of the exact numbers (`src/exact.rt`, private, without `exact` clauses) have no proved bound beyond their termination measure |
| position | proved: `exact` on `fits`, `fastest`, `with_duration` and `run_case`, the functions of `src/motion.rt`. `src/nat.rt` is public too, for the text program; its contracts give the values of the exact numbers, not their words | no search. The recursions of `src/nat.rt` have no proved bound beyond their termination measure |
| recovery | proved: `exact` on `recover`. The guesses of `src/guess.rt` (private) have no contract and cannot reach the result | proved: at most 93 probes in each search, counted by the shipped `search`; that `recover` runs at most two is read from the code. The work in each probe has no proved bound: the limb loops of `ramps` |
| multi_axis | proved: `exact` on `together`, `straight` and the functions below them | proved: at most 93 probes in each search, and the number that the shipped `last` and `first` return is the one the probe rule takes to that word (`count`). The work in each probe has no proved bound: `holds` runs over 4 caps, or `n` along a line, each with the limb loops of `ramps`. Nor have the loops over the joints, or the recursions of `position_jerk/src/exact.rt`, which `together` reaches through the fastest motion of a joint |
| brake | proved: `exact` on `stop`. Below it, the clauses of `src/guess.rt` and of the private helpers `reaches`, `sound` and `slow` of `src/quick.rt` hold up to the bits of a NaN; `nat.rt` has one on `at_most` only, and `check.rt` none on `exact_room` and `magnitude` | no search. The loops of `careful` run at most 16 and 4 times: their ranges, and the fuel of the functions that `exact` names. The recursions of `src/nat.rt` have no proved bound beyond their termination measure |
| motion | proved for `sample`, `duration` and `sample_cycle` (`only`), and for `check` and `check_axes` in [an attack package](../tests/attacks/reasons/src/only.rt). The contract of `jerk` admits one number there, not one word, and that of `shortest_times` leaves a rounding. `plan`, `stop` and `plan_axes` are open | proved for `sample`, `duration` and `sample_cycle`: at most 100 probes in each search, on enclosures (`below` in `src/near.rt`) and on exact numbers (`search` in `src/sample.rt`), and at most 600 in one call (the clauses `most` of the private `read`; 100 for `duration`). A search that finds its word returns the count of the probe rule (`count`); for one that ends because an enclosure cannot tell, only the limit is stated. A probe on enclosures has no loop; an exact probe works on numbers of bounded length (the clauses `limbs`): at most 300 limbs |
| controller | proved for `controller` (every field named), `release`, and an `update` that follows (`only`). An `update` that plans and `protective_stop` rest on `plan` and `stop`: open | a cycle that follows calls `sample_cycle` and `ended` once each (read from the code): at most 600 probes |

## The search that every solver uses

Every search over binary64 words keeps a bracket `(lo, hi)` and ends at `hi == lo + 1`. Its next probe is

- the float **guess**, if it lies strictly inside the bracket (this happens at most once: afterwards the guess is
  an end of the bracket);
- otherwise a **growing step** from the end that the guess lies beyond, while the step is smaller than the bracket;
- otherwise the **midpoint**.

The step starts at 1 and grows eightfold while it is below `2^59`, so up to `2^60` (`ramps`, `motion`, `recovery`, `multi_axis`,
`position_jerk_state`, `position_jerk_general`), or doubles up to `2^61`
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
on small brackets, and checks that the model has the constants of the pattern's counted search. That the counted
search still has the text of `ramps/src/motion.rt` is printed by `python tests/search_probes.py compare`. The
other copies of the rule were read by hand. For the first row the pattern package **proves 93** for a counted
copy of the search, for every bracket inside it.

**Inputs that reach it.** A guess of 0, or any guess at or beyond an end, with an answer far from that end. A
duration of one second in `(0, word of 2^44)` with a guess of 0 takes 84 probes. The guess functions return 0 when
their float estimate is not a number in their range: a product that underflows (changes of speed or position
near `5e-324`), overflows, or is a NaN. `ramps/NOTES.md` names the first: "The misses left are mostly changes so
small (`5e-324`) that `j · change` underflows to zero." The repeat test runs such inputs; no test measures their
time.

## Every loop and recursion

**This table describes the sources of commit `43bf257`, of 2026-12-24.** It is a record of one reading, not a
check: a loop that is added, renamed or removed later is an ordinary change and fails nothing.
`python tests/loops.py compare` prints what the sources have that the table lacks and the reverse, and CI prints
the same in its summary. The bounds are from reading; nothing checks them.

How the rows were found: [`tests/loops.py`](../tests/loops.py) reads the sources for `while`, `loop` and `for`,
for functions that call themselves, directly or through other functions of their file (no recursion of the
second kind was found), and for library calls that loop over their argument. It does not see recursion through a
function of another file, or a loop inside any other library function.
`main.rt` of each program has no contract and is left out. At that commit `controller`, `velocity`,
`velocity_state` and `position_state` had no loop and no recursion of their own.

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
| ramps | `src/limbs.rt` | `cloned` | library | 1 | none: `extend_from_slice` has a contract on its result and none on its work | `\|x\|`: the length of the slice | one copy of a limb. Runs in every `copy` and `tidy`, in `join` when one operand is zero, in `add_at` and `sub_high` |
| ramps | `src/motion.rt` | `search` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes; **93 proved for the counted copy** | `decode`, `times`, `plus`, one or two `at_most`, with `root` a square: exact numbers of sizes up to 20000 |
| motion | `src/near.rt` | `at` | loop | 1 | `7 - i` | 7 | one phase on enclosures: constant work, no allocation |
| motion | `src/near.rt` | `below` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes; **100 proved** | `decode`, `sub`, `times`, `at_most` on enclosures: constant work |
| motion | `src/sample.rt` | `search` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes; **100 proved** | `decode`, `times`, `at_most` on exact numbers |
| motion | `src/axes.rt` | `plan_axes` | loop | 2 | the range, and `length axes - i` | `n` each | exact compares, one `push` |
| ffi | `src/axes.rt` | `fill` | loop | 1 | `length planned - i` | at most 32, by the contract | one copy of a trajectory |
| recovery | `src/solve.rt` | `search` | recursion | 1 | `hi - lo`: `4.8·10^18`; **93 probes, in the contract** | 85 probes | as `ramps` (row added later on 2026-12-24) |
| multi_axis | `src/solve.rt` | `all_valid` | loop | 1 | the range | `n` | float tests |
| multi_axis | `src/solve.rt` | `longest` | loop | 1 | the range | `n` | one float compare |
| multi_axis | `src/solve.rt` | `holds` | loop | 1 | the range | the number of caps: 4, or `n` along a line | `times`, `at_most` on exact numbers |
| multi_axis | `src/solve.rt` | `last` | loop | 1 | `hi - lo`: `4.7·10^18`, or `2.2·10^17` along a line; **93 probes and the count, in the contract** | 84 probes, or 78 | `pick`, one `holds` |
| multi_axis | `src/solve.rt` | `first` | loop | 1 | `hi - lo`: `4.7·10^18`; **93 probes and the count, in the contract** | 84 probes | `decode`, `times`, `at_most` on sizes up to 20000 |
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
| fixed_duration_general | `src/check.rt` | `lower` | recursion | 1 | halvings left | 429 together with `halve`, or with `halve_middle` | one compare |
| fixed_duration_general | `src/check.rt` | `halve` | recursion | 1 | halvings left | 429 together with `lower` | a whole solve of one joint in a given duration |
| fixed_duration_general | `src/check.rt` | `halve_middle` | recursion | 1 | halvings left | 429 together with `lower`, and never beside `halve` | a whole solve of the middle |
| any_joints | `src/step.rt` | `all_valid` | loop | 1 | the range | `n` | exact compares |
| any_joints | `src/step.rt` | `step` | loop | 1 | `length joints - i` | `n` | one step of one joint |
| any_joints | `src/step.rt` | `needed` | loop | 1 | `length joints - i` | `n` | one `tighten` at most |
| durations | `src/grid.rt` | `over` | recursion | 1 | `left`: 33 | 33 | one exact compare |
| durations | `src/plan.rt` | `search` | recursion | 1 | `remaining`: `16 n` | `16 n + 1` durations asked, in the contract | one `step` of `any_joints`, one `over` |
| fixed_duration_state | `src/solve.rt` | `level` | recursion | 1 | `left`: 63 | 63 | one exact test |
| fixed_duration_state | `src/solve.rt` | `slope` | recursion | 1 | `left`: 63 | 63 | one exact test |
| fixed_duration_state | `src/solve.rt` | `release` | recursion | 1 | `left`: 63 | 63 | one exact test |
| moving_axes_general | `src/solve.rt` | `all_valid` | loop | 1 | the range | `n` | exact compares |
| moving_axes_general | `src/solve.rt` | `rows` | loop | 1 | `length joints - i` | `n` | a whole solve of one joint in a given duration |
| moving_axes_general | `src/solve.rt` | `release` | recursion | 1 | `left`: 63 | 63 | one exact test, no solve |
| moving_axes_general | `src/solve.rt` | `common` | recursion | 1 | `remaining`: `16 n` | `16 n` | `n` solves, one `release` search |
| moving_axes_general | `src/solve.rt` | `needed` | loop | 1 | `length joints - i` | `n` | one `tighten` |

Library calls that were looked for and not found in the proved crates: `clone` of a vector, `to_vec`,
`copy_from_slice`, `resize`, an `==` between vectors, iterators. `truncate` (once, in `trimmed`) drops machine
words, which is no work per word. `Vec::new`, `Vec::with_capacity` and `push` call the allocator; each vector is
made with its final capacity.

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
- `sample_cycle` runs the same way as `sample`, at the time `k·δ` as a product: enclosures first, the exact path only
  when a comparison of enclosures cannot tell.
- `ended` adds the seven phase lengths and compares them with `j·k·δ`, on enclosures first, else on exact numbers: about
  16 operations and no search. Only the exact numbers allocate.
- `duration` has no enclosure path: seven exact phase lengths and **one** exact search of up to 88 probes.
- The controller's `update`, when it follows, runs `sample_cycle` and `ended`. So a
  cycle allocates nothing while the enclosures can tell. Nothing proves how often they can. When it plans, it runs `plan` first.
- `stop` runs `brake`: float code with loops of 16 and 4, and exact arithmetic of fixed shape on narrow
  conditions. When `brake` refuses the state, it plans in velocity control.
- `plan_axes` is linear in the number of joints, which only the C function bounds (32). Along a straight line it
  runs three searches whose every probe is a loop over the joints.
- `plan_joints` plans every joint alone and then the group with `plan_axes`. Its own loops are over the joints, and one is
  over all pairs of them. It is newer than the table above.
- The loop for several joints (`joint_loop`, newer than the table too) runs what the one-joint `update` runs, for each joint. Its own loops are over the joints, and in a
  cycle that plans one is over all pairs of them. Its C functions copy 32 places in and out.
- `controller`, `release` and `halt` run no loop.

## Exact numbers

**The limb numbers of `ramps`** (used by `motion` and the moving-state solvers): a sign, limbs, and two limb
exponents. A product costs `|x|·|y|` limb steps and is `|x| + |y|` long; a sum costs and is as long as the longer
operand plus the gap between the two units. Each operation allocates one or two vectors, each with its final
capacity, so no `push` allocates again. `copy`, `tidy`, `add_at` and `sub_high` copy their operand limb by limb
through `cloned`. **Every probe of every exact search allocates.**

The value of a number carries its **window** in the contracts (since 2026-12-25): the number of whole limbs that it reaches to
either side of the point. A number has at most twice as many limbs as its window. A binary64 word has a window of at
most 17, a product at most the sum of the windows, a sum at most the larger one and one more (the clauses `limbs` in
`ramps/src/nat.rt`). The size `e`, which bounds the two exponents, adds up in sums too and reaches `2^51` in `motion`,
so it gives no useful length.

With the windows, the exact path of `motion` is bounded for every input: the state at a time has windows of at most 55, 100 and
149 (`at` in `motion/src/sample.rt`, `specs.Narrow` through the seven phases), and each exact search requires at most
150 for the number and 36 for the divisor. So an exact probe multiplies numbers of at most 34 and 72 limbs and
compares one of at most 106 with one of at most 300. That the limb loops run over the lengths of their operands is read from their
ranges and measures. One does not: `fill` runs over the gap between the units of the two operands. The length of the sum bounds that too, and no
exact probe of `motion` calls it; no function returns a count of limb steps. The solvers of `ramps` and of moving states state no
windows yet.

**The older numbers** of `brake`, `position`, `scurve` and `position_jerk`: two vectors of 32-bit words and a bit
exponent, written as recursions. Leading zeros are kept, so the lengths depend on the shape of the expression and
on the exponents, hardly on the values, and every sum is longer by the other operand's exponent over 32. For one
comparison of `brake/src/quick.rt` this was added up: numbers of about 650 words, a recursion 471 deep. These
functions run only on narrow conditions (near `7000 s`, near the capacity of a move).

**The enclosures** have fixed size: no loop, no allocation.

## Loops that need a change

| What | Why no useful bound can be proved as it is | The change |
|---|---|---|
| Every search but that of `recovery`, the two of `multi_axis` and the two of `motion`, which have it (16 recursions and 2 loops were counted, these among them) | The measure is the width of the bracket | **Program**: the search returns its count, as the pattern does, and its caller drops it. One addition per probe. Or proofs only: a measure of the pattern's kind, which then appears in no theorem. A plain bisection after a failed guess would lower 85 to about 64, at the cost of the two-probe case |
| `moving_axes::solve::settle` and `common` | Each call passes one stretch of durations that is blocked for one reason, and nothing says how many stretches there are | **Spec** (a theorem on how often the reason can change along the duration) or **program** (a counter that refuses after a fixed number). `moving_axes_general` does both parts another way: an exact test in place of the solver, and a proof that each of 16 ways to be blocked is left once |
| `fixed_duration::solve::climb`, `moving_axes::solve::release` | A search inside each probe of a search: `126 × 126` and more | Bounded once the searches are, but large. A smaller bound needs the inner search to start from the last answer |
| The limb loops of `ramps`, outside `motion`'s sampling | Each operation bounds the length of its result (`limbs`), but the solvers do not carry the bound to their searches | **Contracts and proofs**: the clause `limbs` at each use, as in `motion/src/sample.rt` |
| The older numbers | Lengths and depths follow from sizes that their users do not state; recursion uses a frame per word | **Program**: replace them by the limb numbers, as the moving-state solvers already did. Otherwise size clauses through their seven users |
| The allocator | Its work is not a step of this code, and a refusal aborts | **Program**: buffers of bounded size, as the enclosures have, or one buffer that the caller lends. First in the order below |
| `plan_axes` and the many-joint solvers | Linear in a length that only `ffi` bounds | a `requires` on the length |

## The order of the work

**The real-time control loop comes first.** What runs in every cycle needs a bound before what runs once per
motion, so the order follows a call of `update` and not the crates from the leaves up. Equal bits are not a
separate line of work: each step also states one answer for the functions it touches
([how](../spec/determinism-and-running-time.md#what-has-to-be-added-for-the-rest)).

1. **Exact numbers in buffers of bounded size, without the heap.** Every exact operation allocates one or two vectors, in
   every probe of every exact search. The lengths are bounded in the contracts of `ramps` since 2026-12-25, and at each use
   in `motion`'s sampling. To do: the same clauses at the uses in the solvers; then a fixed capacity (an array of limbs with a
   length, or a buffer that the caller lends), which takes the allocator out of the cycle, with its uncounted work and
   its abort. The bounds give the capacity: 300 limbs for sampling.
2. **Following a trajectory: `sample_cycle`, `ended`, `update`.** Done on 2026-12-25:
   the enclosure path of both (`state_at` and `ended` in `motion/src/near.rt`), so that the usual cycle runs no exact
   operation and no exact search, one answer for `sample`, `duration`, `sample_cycle`, `controller` and the `update` that follows, and the
   count of both searches: at most 100 probes each, 600 in a cycle. To do:
   - the exact path without the heap (step 1). The lengths of its numbers are bounded already.
3. **Stop**: `brake`, `stop`, `protective_stop`. The float loops of 16 and 4 are `for` loops over a range. The
   exact conditions use the older numbers (a frame per word): they move to the numbers of step 1. Where `brake`
   refuses a state, `stop` plans in velocity control through `ramps::motion::solve`: its search becomes the
   counted one, with `requires { 0 < y }` for one answer.
4. **Plan**, row by row, then `plan`, the `update` that plans, and `ffi`. `velocity` has no loop: nothing to
   count. `velocity_state` and `position_state` inherit the counted search of `ramps`. `scurve`, `position` and
   `position_jerk` need the older numbers replaced. `position_jerk_state` and `position_jerk_general` get a
   count in each of their searches (the pattern's proof with the bracket of each); the float loops are ranges.
5. **The solvers for several joints**: `multi_axis` and `plan_axes`, with the number of joints as a parameter
   of the bound and a `requires` on it where only `ffi` bounds it today.

**Last or never: `moving_axes` and `fixed_duration`.** `moving_axes_general` and `fixed_duration_general` are to replace them, and the library does not
reach them. No work goes into their loops (`settle` and `common` without a known bound, a search inside each
probe of a search) unless that plan changes.

Steps that touch a solver wait for the branches that are changing it.

A bound in seconds is a further piece of work, after the counts: the count times a measured or analysed cost per
step on a named machine.

## Checking

    docker compose run --rm py python -m unittest discover -s tests -p 'test_search_probes.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_loop_inventory.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_repeat_checker.py'
    docker compose run --rm py python tests/search_probes.py            # the worst cases of the model
    docker compose run --rm py python tests/search_probes.py compare    # the counted copy against the shipped search
    docker compose run --rm py python tests/loops.py compare            # the sources against the table above
    docker compose run --rm rattle python3 tests/check_repeat.py        # needs build/libmotion.so

The proofs of the pattern: `bazel build //determinism_and_steps` in `rattle/`, as for every crate
([reproduce.md](reproduce.md)), and `tests/pattern_refused.sh` for the wrong programs that its contracts refuse.
