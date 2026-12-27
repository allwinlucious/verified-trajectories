# The same bits again, and how many steps a call takes

The statements are in [spec/determinism-and-running-time.md](../spec/determinism-and-running-time.md). This page
has the working material: every loop and recursion of the proved crates with its bounds, the loops that need a
change before a useful bound can be proved, and the order of the work that is left.

**Where it stands.** Equal bits are proved for the six solver crates of [the table below](#one-result-crate-by-crate), for `sample`,
`duration` and `sample_cycle` of `motion`, for a control cycle that follows its motion, and for a stop, of one joint and of several,
[from every state that is not outside the limits given](../spec/determinism-and-running-time.md#stops). The number of probes is proved for
the searches of `recovery`, `multi_axis`, `ramps` and those same calls of `motion`. **Two calls for one joint have one proved limit on all of their exact work:** a stop, from every state that is not outside the limits,
[at most 3,186,081 steps](../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop) (1,857,203 where it runs no search; for limits as they usually are, not for an infinite or a zero acceleration limit, or a zero jerk limit), and a cycle that follows its motion,
[at most 1,168,340, or 2,675,235 for a motion planned with a timing, and 93,000 more with a way back](../spec/determinism-and-running-time.md#the-work-of-a-following-cycle). Such a cycle computes in buffers of 340 limbs, on numbers of
at most 260, and asks for no memory, which is tested ([spec](../spec/determinism-and-running-time.md#a-following-cycle)). In `recovery`, `multi_axis` and `plan` no clause counts the work inside a probe. The pattern for both is a small package,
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
| position_jerk | proved: `exact` on `fastest`, `run_case` and the functions below them; the cube root is the one number nearest to the real root | no search. The recursions of the exact numbers (`src/exact.rt`, private, without `exact` clauses) have no proved bound beyond their termination measure |
| position | proved: `exact` on `fits`, `fastest`, `between`, `with_duration` and `run_case`, the functions of `src/motion.rt`. `src/nat.rt` is public too, for the text program; its contracts give the values of the exact numbers, not their words | no search. The recursions of `src/nat.rt` count their steps: at most 67,994 in `fits`, `fastest` and `between`, **proved** (`steps`). `run_case`, which compares twice for a requested duration, and `with_duration` give no number |
| recovery | proved: `exact` on `recover`. The guesses of `src/guess.rt` (private) have no contract and cannot reach the result | proved: at most 93 probes in each search, counted by the shipped `search`; that `recover` runs at most two is read from the code. The work in each probe has no proved bound: the limb loops of `ramps` |
| multi_axis | proved: `exact` on `together`, `straight` and the functions below them | proved: at most 93 probes in each search, and the number that the shipped `last` and `first` return is the one the probe rule takes to that word (`count`). The work in each probe has no proved bound: `holds` runs over 4 caps, or `n` along a line, each with the limb loops of `ramps`. Nor have the loops over the joints, or the recursions of `position_jerk/src/exact.rt`, which `together` reaches through the fastest motion of a joint |
| brake | proved: `exact` on `stop`. Below it, the clauses of `src/guess.rt` and of the private helpers `reaches`, `sound` and `slow` of `src/quick.rt` hold up to the bits of a NaN; `nat.rt` has one on `at_most` only, and `check.rt` none on `exact_room` and `magnitude` | no search. The loops of `careful` run at most 16 and 4 times: their ranges, and the fuel of the functions that `exact` names. The recursions of `src/nat.rt` count their steps: at most 1,788,924 in a stop, the 20 passes of `careful` included, **proved** (`steps` of `stop_counted`) |
| motion | proved for `sample`, `duration` and `sample_cycle` (`only`), and for `check` and `check_axes` in [an attack package](../tests/attacks/reasons/src/only.rt). The contract of `jerk` admits one number there, not one word (one word for a joint of a group, in [another](../tests/attacks/queries/src/one_jerk.rt)), and that of `shortest_times` leaves a rounding. `stop`: proved for every state and all limits ([the cases](../spec/determinism-and-running-time.md#stops)). `plan` and `plan_axes` are open | proved for `sample`, `duration` and `sample_cycle`: at most 100 probes in each search, on enclosures (`below` in `src/near.rt`) and on exact numbers (`search` in `src/sample.rt`), and at most 600 in one call (the clauses `most` of the private `read`; 100 for `duration`). A search that finds its word returns the count of the probe rule (`count`); for one that ends because an enclosure cannot tell, the count is that of some word (`stopped`), so in effect only the limit is stated. A probe on enclosures has no loop; an exact probe works on numbers of bounded length (the clauses `reach`): at most 260 limbs, in buffers. `stop`: no search within the limits, and at most 279 probes in a call elsewhere, or 837 with an infinite or a zero acceleration limit, or a zero jerk limit (the clauses `none` and `steps` of `stop_counted`; that an answer by search adds 2 or more is proved, `tries`; that each search adds its whole count is read from the code). Without such a limit all its exact numbers together take at most 3,186,081 steps (`work`), with one no clause limits them, and 1,857,203 where no search runs (`searchless`). A cycle (`sample_cycle_counted`) takes at most 1,110,000 steps (`steps`). For `plan` and `plan_axes` no clause gives a number |
| outside | without a way back the answers are those of `motion`. The way back is one: `exact` of `recover`, or one length (`one-way-back` in [an attack package](../tests/attacks/outside/proofs/Lib.antt)), and one acceleration limit (the clause `Usable`). The state between the parts is one, but for the sign of a speed of 0 (`Moved`, [`one-state`](../tests/attacks/outside/proofs/Between.antt)). The main part from there rests on `plan`: open | as `motion`, `recover` and one search (`root`, below), read from the code: no bound on the whole |
| controller | proved for `controller` (every field named), `release`, and an `update` that follows (`only`). `protective_stop`: proved from every state that is not outside the limits given (`Straight`), refusals included, also that of invalid limits and the one when nothing was commanded yet; from an acceleration past the limit as in the row `outside`. An `update` that plans rests on `plan`: open | a cycle that follows calls `sample`, `ended` and `jerk` of `outside_joints::clock`, once each: **at most 1,168,340 steps, or 2,675,235 for a motion planned with a timing, and with a way back at most 93,000 more, proved** (`steps` of `follow_counted`). `sample` tries at most 600 words, also from a start outside (the clause `most`), or 300 in a main part planned with a timing, and `follow_counted` returns this number. `ended` has no search. `jerk` has none either on a way back and for a motion planned without a timing; for one with a timing it rounds by one search of at most 100 words (proved for the search), whose words are not in that number and whose steps are. So a cycle tries at most 600, or 400 in a main part with a timing: these sums are read from the code. `protective_stop` calls `stop` once (read from the code): where that does not start outside, with the limits of `stop`; from outside it plans, which has none |
| joint_loop | proved for `protective_stop` (`only`) where no joint is outside the limits given (`Straight`), errors included; else as in the row `outside`. `controller`, `release` and `update` were not looked at for one answer | `protective_stop` calls `stop` once for each joint (read from the code): the limits of `stop` for each that is not outside. A cycle that follows has no number: the parts for one joint have one, and nothing adds them up over the joints |

## The search that every solver uses

Every search over binary64 words keeps a bracket `(lo, hi)` and ends at `hi == lo + 1`. Its next probe is

- the float **guess**, if it lies strictly inside the bracket (this happens at most once: afterwards the guess is
  an end of the bracket);
- otherwise a **growing step** from the end that the guess lies beyond, while the step is smaller than the bracket;
- otherwise the **midpoint**.

The step starts at 1 and grows eightfold while it is below `2^59`, so up to `2^60` (`ramps`, `motion`, `recovery`, `multi_axis`,
`position_jerk_general`). With a right guess a search takes 2 probes. It is not a plain bisection, and its
worst case is **longer** than one (63 or 64 probes): when the guess is at an end and the answer far from it, all
growing steps are taken first.

The termination proof of each search has the measure `hi - lo`: every probe lies strictly inside. That is a proved
bound of the width of the first bracket, `2·10^17` to `9.2·10^18` probes. The real worst cases, by the model:

| Bracket of the first call | Rule | Probes at most |
|---|---|---:|
| `(0, word of 2^44)`: `ramps`, `position_jerk_general`, `position_jerk_directional` | eightfold | 85 |
| `(0, word of ∞)`: `motion`'s `sample` and `duration` | eightfold | 88 |
| `(0, word of 1e9)` and `(0, word of 8192)`: `multi_axis` | eightfold | 84 |
| `(word of 1e-6, word of 1e9)`: `multi_axis`, the speed along a line | eightfold | 78 |

`tests/test_search_probes.py` checks these numbers, checks the model against trying every answer and every guess
on small brackets, and checks that the model has the constants of the pattern's counted search. That the pattern's
search still has the text of `ramps/src/motion.rt` is printed by `python tests/search_probes.py compare`. The
other copies of the rule were read by hand. For the first row **93 is proved**: for the shipped search of `ramps`,
which counts, and in the pattern package; for every bracket inside it.

**Inputs that reach it.** A guess of 0, or any guess at or beyond an end, with an answer far from that end. A
duration of one second in `(0, word of 2^44)` with a guess of 0 takes 84 probes. The guess functions return 0 when
their float estimate is not a number in their range: a product that underflows (changes of speed or position
near `5e-324`), overflows, or is a NaN. `ramps/NOTES.md` names the first: "The misses left are mostly changes so
small (`5e-324`) that `j · change` underflows to zero." The repeat test runs such inputs; no test measures their
time.

## Every loop and recursion

**CI checks that this table has the loops of the sources.** `python tests/loops.py compare` fails when a loop or a recursion
has no row, when a row has none, when the count differs, and when a `for` loop over a range written as a number has another
number in *Believed*. A change that adds a loop adds its row. The other bounds are from reading, last for all rows on
2026-12-25; nothing checks them.

How the rows were found: [`tests/loops.py`](../tests/loops.py) reads the sources for `while`, `loop` and `for`,
for functions that call themselves, directly or through other functions of their file (no recursion of the
second kind was found), and for library calls that loop over their argument. It does not see recursion through a
function of another file, or a loop inside any other library function.
`main.rt` of each program has no contract and is left out. `controller` and `velocity` have no loop
and no recursion of their own. `velocity_state` has one: the search for a shortened last ramp under limits per
direction.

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
| ramps | `src/fixed_limbs.rt` | `add` | loop | 2 | `m - i`, `n - i`; the result fits the buffer, so **at most 340 passes together** | the same | one add with carry, one write into the buffer |
| ramps | `src/fixed_limbs.rt` | `take_away` | loop | 2 | `m - i`, `n - i`; at most 340 together | the same | one subtract with borrow, one write |
| ramps | `src/fixed_limbs.rt` | `fill` | loop | 1 | `k - i`; at most 340, because `k` limbs have to fit | the same | one write |
| ramps | `src/fixed_limbs.rt` | `trimmed` | loop | 1 | `n`: the length, at most 340 | the zero limbs at the top, plus 1 | one compare |
| ramps | `src/fixed_limbs.rt` | `first_row` | loop | 1 | `length y - i`; at most 271 | the same, exact | one multiply with carry, one write |
| ramps | `src/fixed_limbs.rt` | `mul` | loop | 1 | `length x - i`; `length x + length y ≤ 340` is required | the same, exact | one `add_row` of `limbs.rt`: `\|y\|` limb steps |
| ramps | `src/fixed_limbs.rt` | `set` | loop | 1 | `length x - i`; at most 340 | the same, exact | one copy of a limb |
| ramps | `src/motion.rt` | `search` | recursion | 1 | `hi - lo`: `4.8·10^18`; **93 probes and the count, in the contract** | 85 probes | `decode`, `times`, `plus`, one or two `at_most`, with `root` a square: exact numbers of sizes up to 20000. In a stop at most 7,396 steps, proved |
| velocity_state | `src/check.rt` | `longest` | recursion | 1 | `hi - lo`; **at most 63 probes and the count, in the contract** (its fuel) | 62 or 63 where it runs: it halves `[0, q)` for a word `q` of a time near 1 s. It runs only where the last ramp would end past the smaller of two limits; **never with one limit, proved** (`plain`) | `decode`, `times`, one `at_most` on exact numbers of sizes up to 6000: at most 1,509 steps for each word tried, proved |
| ramps | `src/jump.rt` | `ramp_word_counted` | loop | 1 | the range | 8 | `decode`, `times`, `at_most` on exact numbers. Once in a solve that may be next to a jump of the least time |
| motion | `src/near.rt` | `at` | loop | 1 | `7 - i` | 7 | one phase on enclosures: constant work, no allocation |
| motion | `src/near.rt` | `below` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes; **100 proved, and the count also where it stops without a word** | `decode`, `sub`, `times`, `at_most` on enclosures: constant work |
| motion | `src/sample.rt` | `search` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes; **100 proved** | `fits`: `decode`, `times`, `at_most` on numbers of at most 2, 69 and 260 limbs, in buffers that the search is lent |
| motion | `src/plan.rt` | `search` | recursion | 1 | `hi - lo`: `9.2·10^18` | 88 probes; **100 proved** | the same search on the numbers of the heap: `decode`, `times`, `at_most`. Only `plan` between moving states runs it, at most once |
| motion | `src/axes.rt` | `plan_axes` | loop | 2 | the range, and `length axes - i` | `n` each | exact compares, one `push` |
| motion | `src/jerk.rt` | `turning` | loop | 1 | `7 - i` | 7, or up to the phase that holds the time | one phase, one compare and one difference on exact numbers |
| motion | `src/reason.rt` | `broken` | loop | 1 | `21 - k` | 20, or up to the first rule that is broken | one rule: compares, for some rules on exact numbers. The search for the speed limit that applies runs once, before the loop |
| motion | `src/reason.rt` | `broken_sided` | loop | 1 | `21 - k` | 20, or up to the first rule that is broken | one rule, where a limit differs by direction: compares, for some rules on exact numbers |
| motion | `src/reason.rt` | `broken_axis` | loop | 1 | `21 - k` | 20, or up to the first rule that is broken | one rule |
| motion | `src/reason.rt` | `check_axes` | loop | 1 | `length axes - i` | `n`, or up to the first joint that breaks a rule | one `broken_axis` |
| motion | `src/raise.rt` | `raised` | loop | 1 | `width`: 1024, halved | 10 | a whole solve of one joint and one exact compare. Only for a start and a target in motion, and only if the solve for 1024 saves a detour |
| motion | `src/times.rt` | `shortest_times` | loop | 1 | `length axes - i` | `n` | the fastest motion of a joint, one `search` of `src/sample.rt`, one `push` |
| ffi | `src/phases.rt` | `listed` | loop | 1 | `length all - i` | at most 18, by the contract | one copy of a phase |
| ffi | `src/more.rt` | `filled` | loop | 1 | `95 - i` | the length of the text, at most 95 | one byte |
| ffi | `src/axes.rt` | `hand_over` | loop | 1 | `length planned - i` | `n` | one copy of a trajectory |
| ffi | `src/joints.rt` | `read` | loop | 1 | `length entries - i` | `n`, or up to the first entry that is no joint | one entry, one `push` |
| ffi | `src/joints.rt` | `choices` | loop | 1 | the entries left | `n` | one compare, one `push` |
| ffi | `src/joints.rt` | `hand_over` | loop | 1 | `length motions - i` | `n` | one copy of a motion |
| ffi | `src/more.rt` | `hand_over` | loop | 1 | `length times - i` | `n` | one word |
| ffi | `src/joints_online.rt` | `motion_joints_controller_init` | loop | 1 | `length places - i` | the places of the caller | one copy of an empty place |
| ffi | `src/joints_online.rt` | `heard` | loop | 1 | `length entries - i` | `n`, or up to the first entry that is no joint | one entry |
| ffi | `src/joints_online.rt` | `hand_over` | loop | 1 | `length out - i` | `n` | one copy of an answer |
| ffi | `src/spans.rt` | `read` | loop | 1 | the moves left | `n` | one copy, one `push` |
| joint_loop | `src/several.rt` | `protective_stop` | loop | 1 | `size - i` | `n`, or up to the first joint that is refused | one `stop` |
| joint_loop | `src/several.rt` | `controller` | loop | 1 | `length places - i` | the places of the caller | one copy of an empty place |
| joint_loop | `src/several.rt` | `legible` | loop | 1 | `size - i` | `n`, or up to the first place that holds no motion | reads what one place holds |
| joint_loop | `src/several.rt` | `heard` | loop | 1 | `length joints - i` | `n`, or up to the first entry that is no joint | one entry |
| joint_loop | `src/several.rt` | `all_unchanged` | loop | 1 | `length joints - i` | `n`, or up to the first joint that changed | compares of one joint |
| joint_loop | `src/several.rt` | `all_held` | loop | 1 | `n - i` | `n`, in a cycle that plans | one copy of a joint and its motion, one `push` |
| joint_loop | `src/several.rt` | `all_asked` | loop | 1 | `length joints - i` | `n`, in a cycle that plans | one copy of a joint, one `push` |
| joint_loop | `src/several.rt` | `put` | loop | 1 | `length held - i` | `n`, in a cycle that plans | one copy of a joint and its motion |
| joint_loop | `src/several.rt` | `take_over` | loop | 1 | `n - i` | `n` | one copy of a joint and its motion |
| joint_loop | `src/several.rt` | `set_cycle` | loop | 1 | `size - i` | `n`, or up to the first joint whose time does not fit | the exact time on one motion, in two words, one copy of a joint and its motion |
| recovery | `src/solve.rt` | `search` | recursion | 1 | `hi - lo`: `4.8·10^18`; **93 probes, in the contract** | 85 probes | as `ramps` (row added later on 2026-12-24) |
| outside | `src/back.rt` | `root` | recursion | 1 | `hi - lo`: at most `2.3·10^17`, the words from 1e-6 to the acceleration limit | at most 58 probes, not in the contract | `decode`, one square, one `at_most` on exact numbers. Only from a start outside, in a narrow speed range |
| multi_axis | `src/solve.rt` | `all_valid` | loop | 1 | the range | `n` | float tests |
| multi_axis | `src/solve.rt` | `longest` | loop | 1 | the range | `n` | one float compare |
| multi_axis | `src/solve.rt` | `holds` | loop | 1 | the range | the number of caps: 4, or `n` along a line | `times`, `at_most` on exact numbers |
| multi_axis | `src/solve.rt` | `last` | loop | 1 | `hi - lo`: `4.7·10^18`, or `2.2·10^17` along a line; **93 probes and the count, in the contract** | 84 probes, or 78 | `pick`, one `holds` |
| multi_axis | `src/solve.rt` | `first` | loop | 1 | `hi - lo`: `4.7·10^18`; **93 probes and the count, in the contract** | 84 probes | `decode`, `times`, `at_most` on sizes up to 20000 |
| multi_axis | `src/solve.rt` | `path` | loop | 1 | the range | `n` | float guesses, three exact operations, one `push` |
| multi_axis | `src/solve.rt` | `still` | loop | 1 | the range | `n` | one `push` |
| multi_axis | `src/solve.rt` | `straight` | loop | 1 | the range | `n` | one `last` search over 4 caps |
| multi_axis | `src/solve.rt` | `together` | loop | 2 | the range, and `length joints - i` | `n` each | the fastest motion of a joint; then up to three `first` searches and one `last` |
| position_jerk_general | `src/guess.rt` | `near` | loop | 1 | the range | 80 | float |
| position_jerk_general | `src/guess.rt` | `refine` | loop | 1 | the range | 60 | double-double float |
| position_jerk_general | `src/solve.rt` | `find` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes | `decode`, `times`, `sub`, and compares with squares, sizes up to `10^8` |
| position_jerk_general | `src/solve.rt` | `find_time` | recursion | 1 | `hi - lo` | 85 probes | one `arrive`: straight-line exact arithmetic, not counted |
| position_jerk_general | `src/near_solve.rt` | `find` | recursion | 1 | `hi - lo` | 85 probes | the same on enclosures: constant work |
| position_jerk_general | `src/near_solve.rt` | `find_time` | recursion | 1 | `hi - lo` | 85 probes | the same on enclosures: constant work |
| position_jerk_directional | `src/check.rt` | `place` | loop | 1 | the range | 8 | one `jumps_from`: straight-line exact arithmetic, not counted |
| position_jerk_directional | `src/timing.rt` | `main` | loop | 9 | the lines read, the cases, the runs | as many as asked for | a program that measures times, not a part of the library |
| position_jerk_directional | `src/guess.rt` | `time` | loop | 1 | the range | 62 | one test in f64, straight-line |
| position_jerk_directional | `src/solve.rt` | `find` | recursion | 1 | `hi - lo`: `4.8·10^18` | 85 probes | `decode`, `times`, `sub`, and compares with squares, sizes up to `10^8` |
| position_jerk_directional | `src/solve.rt` | `find_time` | recursion | 1 | `hi - lo` | 85 probes | one `arrive`: straight-line exact arithmetic, not counted |
| brake | `src/guess.rt` | `careful` | loop | 2 | the ranges | 16 and 4 | float |
| brake | `src/nat.rt` | `add_mul` | recursion | 1 | `length x + length y` | the longer length, plus 1 (**proved**, `steps`); **not a jump**: one frame per word | one multiply-add, one `push` |
| brake | `src/nat.rt` | `mul` | recursion | 1 | `length x` | the same (`steps`, `least`: with the sums at most `1 + a (a + b + 2)`, **proved**); not a jump | one `add_mul` over `y` and the partial product |
| brake | `src/nat.rt` | `le` | recursion | 1 | `length x + length y` | the longer length, plus 1 (**proved**, `steps`) | one compare |
| brake | `src/nat.rt` | `shift` | recursion | 1 | `k` | `k / 32 + 1`, and the `add_mul` inside it: `length x + k / 32 + 2` steps in all (**proved**, `steps`); not a jump; `k` is the size of the other operand of a sum | one `push` |
| position | `src/nat.rt` | `add_mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `mul` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `le` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position | `src/nat.rt` | `shift` | recursion | 1 | as in `brake` | as in `brake` | the same text |
| position_jerk | `src/exact.rt` | `add_mul` | recursion | 1 | as in `brake` | as in `brake` | the same text, without the counter and its clauses |
| position_jerk | `src/exact.rt` | `mul` | recursion | 1 | as in `brake` | as in `brake` | the same text, without the counter and its clauses |
| position_jerk | `src/exact.rt` | `le` | recursion | 1 | as in `brake` | as in `brake` | the same text, without the counter and its clauses |
| position_jerk | `src/exact.rt` | `shift` | recursion | 1 | as in `brake` | as in `brake` | the same text, without the counter and its clauses |
| fixed_duration_general | `src/check.rt` | `lower` | recursion | 1 | halvings left | 429 together with `halve`, or with `halve_middle` | one compare |
| fixed_duration_general | `src/check.rt` | `lower_seen` | recursion | 1 | halvings left | as `lower`, which runs only if this one does not tell | one compare of enclosures: constant work |
| fixed_duration_general | `src/check.rt` | `skip` | recursion | 1 | `n`: 429 | 429 | one subtraction of words |
| fixed_duration_general | `src/guess.rt` | `halvings` | loop | 1 | the range | 429 | about 60 float operations |
| fixed_duration_general | `src/check.rt` | `halve` | recursion | 1 | halvings left | 429 together with `lower` | a whole solve of one joint in a given duration |
| fixed_duration_general | `src/check.rt` | `halve_middle` | recursion | 1 | halvings left | 429 together with `lower`, and never beside `halve` | a whole solve of the middle |
| fixed_duration_general | `src/directional.rt` | `descend` | recursion | 1 | eight times the halvings left, and the halvings at a time | 6 steps of 64 halvings, 7 of 8 and 7 of one, and one more that ends each kind: 23 | one question to the exact table of both directions |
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
| moving_axes_general | `src/solve.rt` | `narrow` | recursion | 1 | `tries`: 12 | 12 | one exact test, no solve; then one `release` |
| moving_axes_general | `src/solve.rt` | `release` | recursion | 1 | `left`: 63 | 63 | one exact test, no solve |
| moving_axes_general | `src/solve.rt` | `common` | recursion | 1 | `remaining`: `16 n` | `16 n` | `n` solves, one `narrow` search |
| moving_axes_general | `src/solve.rt` | `needed` | loop | 1 | `length joints - i` | `n` | one `tighten` |
| moving_axes_general | `src/sided.rt` | `all_accepted` | loop | 1 | the range | `n` | exact compares |
| moving_axes_general | `src/sided.rt` | `all_even` | loop | 1 | the range | `n` | four compares of words |
| moving_axes_general | `src/sided.rt` | `plains` | loop | 1 | the range | `n` | one copy |
| moving_axes_general | `src/sided.rt` | `reach` | recursion | 1 | `left`: 63 | 63 | one question to the exact table and its way, no solve |
| moving_axes_general | `src/sided.rt` | `first` | loop | 1 | `length joints - i` | `n` | for a joint with equal limits a solve and one `narrow` search, else two questions to the exact table and one `reach` |
| moving_axes_general | `src/sided.rt` | `answers` | loop | 1 | `length joints - i` | `n` | a whole solve of one joint with a limit for each direction |
| moving_axes_general | `src/sided.rt` | `search` | recursion | 1 | `last + 1 - t`: the binary64 numbers up to 7000 s | no bound is proved below that ([spec](../spec/fixed-duration-general.md#several-joints-some-with-different-limits)) | one `first` |
| shared_motion | `src/sample.rt` | `fills` | recursion | 1 | `length ps - i`; **at most 9, by the contract** | 9 | one compare and one difference on exact numbers, in buffers that it is lent |
| shared_motion | `src/sample.rt` | `walk` | recursion | 1 | `length ps - i`; **at most 9, by the contract** | 9 | one phase on exact numbers of at most 262 limbs, in buffers that it is lent |
| shared_motion | `src/jerk.rt` | `turning` | loop | 1 | `n - i` | 9, or up to the phase that holds the time | one compare and one difference on exact numbers, in buffers that it is lent |
| group_motion | `src/group.rt` | `questions` | loop | 1 | the joints left | `n` | one exact comparison, one `push` |
| group_motion | `src/group.rt` | `motions` | loop | 1 | the joints left | `n` | one motion written, no search |
| group_motion | `src/raise.rt` | `raised` | loop | 1 | `width`: 1024, halved | 10 | a whole solve of the group and one exact compare, under the same condition as in `motion` |
| group_motion | `src/raise.rt` | `lifted_all` | loop | 1 | the joints left | `n` | one copy with raised limits |
| group_motion | `src/raise.rt` | `some_starts` | loop | 1 | the joints left | `n` | one test |
| group_motion | `src/raise.rt` | `some_goes` | loop | 1 | the joints left | `n` | one test |
| group_motion | `src/raise.rt` | `some_able` | loop | 1 | the joints left | `n`, or up to the first joint that can take part in a raise | one `able` |
| group_motion | `src/wide.rt` | `narrow` | loop | 1 | the joints left | `n`, or up to the first joint that might pass a number for a missing limit | exact comparisons, no search |
| group_motion | `src/wide.rt` | `kept` | loop | 1 | the joints left | `n` | exact comparisons, one `push` |
| group_motion | `src/steady.rt` | `dates` | loop | 1 | the joints left | `n`, or up to the first joint that does not fit | for a joint that goes on as it is, one exact quotient rounded up, a search of 88 probes; for any other one test |
| group_motion | `src/line.rt` | `second` | loop | 1 | the joints left | `n` | one test |
| group_motion | `src/line.rt` | `inputs` | loop | 1 | the joints left | `n` | one copy |
| group_motion | `src/line.rt` | `eligible` | loop | 1 | the joints left | `n` | one test |
| group_motion | `src/line.rt` | `largest` | loop | 1 | the joints left | `n` | one float difference, one compare of words |
| group_motion | `src/line.rt` | `leader` | loop | 1 | `4 - c` | 4, or up to the first number that puts all on the line | one `largest` and one `stray`; a fifth call of each after the loop |
| group_motion | `src/line.rt` | `stray` | loop | 1 | the joints left | `n` | at most five exact comparisons |
| group_motion | `src/line.rt` | `least` | loop | 1 | the joints left | `n` | one exact quotient rounded down, a search of 88 probes |
| group_motion | `src/line.rt` | `uneven` | loop | 1 | the joints left | `n`, or up to the first joint on the line whose limits differ by direction | one test |
| group_motion | `src/line.rt` | `after` | loop | 1 | the joints left | `n` | one copy |
| group_motion | `src/line.rt` | `woven` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `each_alone` | loop | 1 | the joints left | `n` | `plan` for one joint |
| joint_modes | `src/joints.rt` | `all_fit` | loop | 1 | the joints left | `n` | one test |
| joint_modes | `src/joints.rt` | `members` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `crowd` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `place` | loop | 1 | the joints left | `n` | one test |
| joint_modes | `src/joints.rt` | `own_motions` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `shared_motions` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `deal` | loop | 1 | the joints left | `n` | one copy |
| joint_modes | `src/joints.rt` | `first_leaves` | loop | 2 | the joints left, inside each other | `n` each, so `n²` together | one exact comparison |
| joint_modes | `src/settle.rt` | `one_moving` | loop | 1 | the joints left | `n`, or up to the first joint that arrives moving | compares of one joint |
| joint_modes | `src/settle.rt` | `settle` | loop | 1 | `length joints - i` | `n` | one test, one copy of a joint |
| joint_modes | `src/timing.rt` | `apart` | loop | 1 | `length joints - i` | `n`, or up to the first joint without a motion | `plan_joints` for a group of one, or one copy of a motion |
| joint_loop | `src/several.rt` | `follow` | loop | 1 | `size - i` | `n`, or up to the first joint without an answer | one `sample`, one `ended` and one `jerk` of `outside_joints::clock`, of a motion with a way back or not |
| joint_loop | `src/slices.rt` | `group_stays` | loop | 1 | `length joints - i` | `n`, or up to the first joint of the group that changed | compares of one joint |
| joint_loop | `src/slices.rt` | `first_leaves` | loop | 2 | `n - i`, and `n - k` inside it | `n`, and `n` in each pass: `n²` pairs | one `leaves`: two motion lengths and about 25 exact operations for a joint that ends with an acceleration, else a compare |
| joint_loop | `src/slices.rt` | `calculate` | loop | 2 | `length joints - i` | `n` | one copy of a joint, or of a motion |
| late_durations | `src/plan.rt` | `every` | loop | 1 | the joints left | `n` | one test |
| late_durations | `src/plan.rt` | `all` | loop | 1 | `length ls - i` | `n`, or up to the first joint without a motion at that time | one `step` of `any_joints` for one joint, and the duration that the time leaves it, on exact numbers |
| late_durations | `src/plan.rt` | `settled` | loop | 1 | `length ls - i` | `n` | one `needed` of `any_joints` for one joint |
| late_durations | `src/plan.rt` | `search` | recursion | 1 | the words up to that of 7000 s: each round asks for a later time | no better bound in the contract. Each round passes one place where a joint is blocked, of which `durations` counts at most 16 for a joint; that this carries over is not proved | one `all` |
| outside_joints | `src/joints.rt` | `one_strays` | loop | 1 | the joints left | `n` | one `check` |
| outside_joints | `src/joints.rt` | `all_ready` | loop | 1 | the joints left | `n` | one way back of `outside`, for a joint outside |
| outside_joints | `src/joints.rt` | `late` | loop | 1 | the joints left | `n` | one test |
| outside_joints | `src/joints.rt` | `joined` | loop | 1 | the joints left | `n` | one copy |
| outside_joints | `src/joints.rt` | `unled` | loop | 1 | the motions left | `n` | one copy |
| outside_joints | `src/joints.rt` | `first_leaves` | loop | 2 | the joints left, inside each other | `n` each, so `n²` together | one exact comparison |
| outside_joints | `src/line.rt` | `first_out` | loop | 1 | `length members - i` | `n`, or up to the first joint on the line that starts outside | one `check` |
| outside_joints | `src/line.rt` | `pick` | loop | 1 | `length members - i` | the same, for one that can lead | one `check` |
| outside_joints | `src/line.rt` | `tell` | loop | 1 | `4 - c` | 4, or up to the first number that puts all on the line | one `stray` of `group_motion` |
| outside_joints | `src/meet.rt` | `delayed` | loop | 1 | `length inputs - i` | `n` | one test |
| outside_joints | `src/meet.rt` | `lates` | loop | 1 | `length asked - i` | `n` | one copy |
| outside_joints | `src/meet.rt` | `kept` | loop | 1 | `length inputs - i` | `n` | one test of the numbers that stand for a limit |
| outside_joints | `src/meet.rt` | `written` | loop | 1 | `length inputs - i` | `n` | one motion written |
| outside_joints | `src/together.rt` | `led` | loop | 1 | `length joints - i` | `n` | one copy |
| outside_joints | `src/together.rt` | `split_off` | loop | 1 | `length members - i` | `n`, or up to the first joint on the line that begins at another time | one comparison |
| outside_joints | `src/together.rt` | `behind` | loop | 1 | `length members - i` | `n` | one copy |
| outside_joints | `src/span.rt` | `check` | loop | 1 | `length motions - i` | `n`, or up to the first motion without a duration | one `duration` |
| outside_joints | `src/span.rt` | `latest` | loop | 1 | `length motions - i` | `n` | one exact comparison of two durations, on numbers of the heap |
| outside_joints | `src/span.rt` | `earliest` | loop | 1 | `length motions - i` | `n` | the same |
| outside_joints | `src/timing.rt` | `apart` | loop | 1 | `length joints - i` | `n`, or up to the first joint without a motion | one plan of a joint as a group of one, with its way back |
| queries | `src/leg.rt` | `forward` | loop | 1 | the legs left | 7 (18 for a joint of a group), the legs of a motion, or up to the first that ends before it starts | one compare of exact numbers |
| queries | `src/leg.rt` | `lowest` | loop | 1 | the legs left | 7 (18 for a joint of a group) | the lowest point of a leg, one compare |
| queries | `src/leg.rt` | `mirrored` | loop | 1 | the legs left | 7 (18 for a joint of a group) | one `mirror`, one `push` |
| queries | `src/leg.rt` | `covered` | loop | 1 | the legs left | 7 (18 for a joint of a group), or up to the first leg that is fast enough | at most three compares of exact numbers |
| queries | `src/leg.rt` | `speeds` | loop | 1 | the legs left | 7 for one joint, 18 for a joint of a group | three products, one `push` |
| queries | `src/phases.rt` | `listed` | loop | 1 | the legs left | 7 (18 for a joint of a group) | six roundings, one `push` |
| queries | `src/shared.rt` | `gathered` | loop | 1 | the phases left | 9: a row has at most 9 phases | one copy of a number to the heap, one `push` |
| queries | `src/shared.rt` | `weave` | recursion | 1 | `count` | 18: two rows of at most 9 phases, and each pass ends one | one compare, one `sub`, one `mix`, one `push` |
| queries | `src/shared.rt` | `ruled` | loop | 1 | the phases left | 3 | one product, one `push` |
| queries | `src/shared.rt` | `pushed` | loop | 1 | the phases left | 3 | two products, one `push` |
| queries | `src/shared.rt` | `staged` | loop | 1 | the stages left | 18 | one `enter`: the state after a phase, one `push` |
| queries | `src/number.rt` | `floor` | recursion | 1 | `hi - lo`: `9.2·10^18` | 63 probes, a plain bisection | `decode`, `times`, one compare with a root |
| queries | `src/seek.rt` | `search` | recursion | 1 | `hi - lo`: `9.2·10^18` | 63 probes, a plain bisection | `decode`, `times`, one `clear`: a height of the leg and a few compares, on exact numbers |
| queries | `src/seek.rt` | `seek` | loop | 1 | the legs left | 7 (18 for a joint of a group), or up to the leg that gets there | one `meet`: at most one `search` |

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
  runs no loop and allocates nothing. The rows through `ramps::motion::solve_counted` run 2 or 3 searches in a solve. Position
  control between moving states runs `motion::sample::search` at most once, then the enclosure solver of `position_jerk_general` (at most 6 searches of constant work)
  and, where the enclosures cannot tell, its exact solver from the start (6 more).
- With a start and a target in motion `plan` solves once more, under raised limits, and up to 10 times more if that saves a detour: at most 12 solves in all. The same
  holds for the joints that arrive together, with one solve of the group each time. From rest or to rest it is one solve.
- Next to a jump of the least time the solvers of these rows, `velocity_state` and `position_jerk_general`, solve up to three times (`nearby` in each `src/check.rt`): for the move,
  for the number at which the direct motion ends, and for the word below it. So the searches of a solve count up to three times.
- `sample` runs a loop of 7 and three searches on enclosures. Only when an enclosure comparison cannot tell does
  it run the exact path: about 100 exact operations and three exact searches, on numbers in buffers of 340
  limbs. It calls nothing that allocates.
- `sample_cycle` does the same since 2026-12-25: the time `k·δ` as an enclosure of the exact product, then the
  walk and three searches on enclosures (`near::state_at`), and the exact path only where a comparison cannot
  tell. Its searches count their words: at most 600 in a call, proved.
- `ended` asks the enclosures first too (`near::ended`: seven phase lengths, two products, one comparison), and
  adds the seven exact phase lengths only where that comparison cannot tell. No search, nothing that allocates.
- `duration` asks the enclosures first as well (`near::lasts`: seven phase lengths and one search), and adds
  seven exact phase lengths and **one** exact search, of at most 100 words, in buffers, only where they cannot
  tell.
- The controller's `update`, when it follows, runs `sample`, `ended` and `jerk` of `outside_joints::clock`. So **a control cycle that
  follows runs at most six searches of at most 100 words each, in buffers of 340 limbs, and calls
  nothing that allocates**, in at most 1,168,340 steps, proved, and 93,000 more with a way back. For a motion planned with a timing it is four: three for the state, and one that rounds the jerk, in at most 2,675,235 steps. `control::follow_counted` returns
  the words of the state's searches and the length of its longest result; it does not count the words of the search of the jerk, only its steps, in the number of steps of the whole cycle. When it plans, it runs `plan`
  first, which is not covered.
- `stop` runs `brake`: float code with loops of 16 and 4, and exact arithmetic of fixed shape on narrow
  conditions. When `brake` refuses the state, it runs the solver of `plan` for velocity control: velocity without a jerk limit, position
  from no acceleration, velocity_state from any other. Only the last one searches.
- `plan_axes` is linear in the number of joints. Along a straight line it
  runs three searches whose every probe is a loop over the joints.
- `plan_joints` plans every joint alone and then the group with `plan_axes`, or with `group_motion` if it moves or has a setting: the searches of [`durations`](../rattle/durations/NOTES.md), which end after a stated number of steps. Its own loops are over the joints, and one is
  over all pairs of them.
- With a joint that starts outside its limits `plan_joints` first asks as before, then finds each way back, and then the common time by the rounds of `late_durations`. That they end is proved. That there are at most `17 n + 1` for `n` joints is an argument in [the spec](../spec/start-outside.md), point 10, not proved.
  Where a joint has no speed or acceleration limit, or a zero limit, there can be a second such search, for the joints that surely keep below the numbers in their place. Joints on a line are one joint in both.
- The loop for several joints (`joint_loop`) runs for each joint what the one-joint `update` runs, or one sample of its motion in the group. Its own loops are over the joints, and in a
  cycle that plans one is over all pairs of them. Its C functions work in the caller's places and touch only those of the joints in use.
- `controller`, `release` and `halt` run no loop.

## Exact numbers

**The limb numbers of `ramps` in buffers** (`ramps::fixed`, used by `motion::sample` and `motion::cycles`): a
sign, a buffer of 340 limbs with a length, and two limb exponents. An operation writes its result into a number
that its caller lends, and the limbs of a buffer are not written before they are used. Each operation requires that
its result fits and says how far the limbs of its result reach below and above the unit, in limbs (`low`,
`high`); the length is at most their sum. `motion` proves the `requires` at each use from the reach of a decoded
word (17 below, 17 above): a phase time reaches at most 34 and 36, the walked position at most 103 and 156.
Nothing is allocated, and every limb loop is bounded by the capacity
([how the form was chosen](../rattle/ramps/NOTES.md#numbers-without-the-heap)).

**The limb numbers of `ramps` on the heap** (used by the moving-state solvers, `multi_axis` and the one search
of `motion::plan`): a sign, limbs, and two limb exponents. A product costs `|x|·|y|` limb steps and is `|x| + |y|` long; a sum costs and is as long as the longer
operand plus the gap between the two units. Each operation allocates one or two vectors, each with its final
capacity, so no `push` allocates again. `copy`, `tidy`, `add_at` and `sub_high` copy their operand limb by limb
through `cloned`. **Every probe of every exact search allocates.**

The value of a number of the heap carries its **window** in the contracts (since 2026-12-25): the number of whole limbs that it reaches to
either side of the point. A number has at most twice as many limbs as its window. A binary64 word has a window of at
most 17, a product at most the sum of the windows, a sum at most the larger one and one more (the clauses `limbs` in
`ramps/src/nat.rt`). The size `e`, which bounds the two exponents, adds up in sums too and reaches `2^51` in `motion`,
so it gives no useful length.

The exact path of `motion`'s sampling does not use these numbers: it computes in buffers (above), where a number states how far
it reaches below and above the point. The state at a time reaches at most 34 and 52 limbs (the acceleration), 69 and 104
(the speed) and 103 and 156 (the position), and each exact search requires at most 34 and 35 for the divisor. So an exact probe
multiplies a number of at most 2 limbs by one of at most 69 and compares the product with one of at most 260 (a magnitude: one limb more is proved for it than for the 259 of the position). That the limb
loops run over the lengths of their operands is read from their ranges and measures. One does not: `fill` runs over the gap
between the units of the two operands. The length of the sum bounds that too. The operations count these steps (the clauses `steps`),
and so do the search and the solve of `ramps`, `velocity_state`, `stop` and a cycle that follows, each with a limit. The other solvers for moving states have none yet.

**The older numbers** of `brake`, `position` and `position_jerk`: two vectors of 32-bit words and a bit
exponent, written as recursions. Leading zeros are kept, so the lengths depend on the shape of the expression and
on the exponents, hardly on the values, and every sum is longer by the other operand's exponent over 32. For one
comparison of `brake/src/quick.rt` this was added up: numbers of about 650 words, a recursion 471 deep. These
functions run only on narrow conditions (near `7000 s`, near the capacity of a move).

**The enclosures** have fixed size: no loop, no allocation.

## Loops that need a change

| What | Why no useful bound can be proved as it is | The change |
|---|---|---|
| Every search but that of `ramps`, that of `recovery`, the two of `multi_axis` and the two of `motion`, which have it (16 recursions and 2 loops were counted, these among them) | The measure is the width of the bracket | **Program**: the search returns its count, as the pattern does, and its caller drops it. One addition per probe. Or proofs only: a measure of the pattern's kind, which then appears in no theorem. A plain bisection after a failed guess would lower 85 to about 64, at the cost of the two-probe case |
| The limb loops of `ramps` on the heap | Each operation bounds the length of its result (`limbs`), but the solvers do not carry the bound to their searches. **Done for the cycle**, in buffers (`ramps::fixed`) | **Contracts and proofs**: the clause `limbs` at each use in the solvers; then numbers that the caller lends, as in the cycle ([what the forms cost](../rattle/ramps/NOTES.md#numbers-without-the-heap)) |
| The older numbers | Lengths and depths follow from sizes that their users do not state; recursion uses a frame per word | **Program**: replace them by the limb numbers, as the moving-state solvers already did. Otherwise size clauses through their seven users |
| The allocator | Its work is not a step of this code, and a refusal aborts. **Out of `sample`, `duration`, `sample_cycle`, `ended` and the `update` that follows**; still in `plan`, `stop` and the solvers | **Program**: as above |
| `plan_axes` and the many-joint solvers | Linear in a length that only `ffi` bounds | a `requires` on the length |
| `update`, `sample_cycle`, `ended` | **Done**: enclosures first, counted searches, buffers | |

## The order of the work

**The real-time control loop comes first.** What runs in every cycle needs a bound before what runs once per
motion, so the order follows a call of `update` and not the crates from the leaves up. Equal bits are not a
separate line of work: each step also states one answer for the functions it touches
([how](../spec/determinism-and-running-time.md#what-has-to-be-added-for-the-rest)).

1. **Exact numbers in buffers of bounded size, without the heap. Done for `ramps` and `motion`
   (2026-12-25).** `ramps::fixed` has the limb numbers in a buffer of 340 limbs with a length; each operation
   writes into a number that its caller lends, has
   a `requires` that its result fits and an `ensures` on how far the result reaches, and `motion` proves the
   capacity enough for every trajectory of finite words. That takes the allocator out of `sample`, `duration`,
   `sample_cycle` and `ended`, with its uncounted work and its abort, and gives every limb loop there a proved
   bound: the capacity. **Left:** the solver crates and `motion::plan` still use the vectors of `ramps::nat`.
   Most of their numbers are short (2 to 40 limbs); the form for them is the lent number of the cycle
   ([what the forms cost](../rattle/ramps/NOTES.md#numbers-without-the-heap)). They wait for the branches that
   are changing the solvers. **Measured, and accepted:** the usual `update` that follows went from 5.5 µs to
   1.4 µs, and the slowest one from 11 µs to 15 µs, 19 µs in a second run (69 µs while each exact result was an
   array returned by value). Right after the same call the slowest one takes 9 µs, less than before; in its
   place among the other calls an exact cycle is rare and finds its code and its 33 numbers of 2,200 bytes
   outside the caches
   ([the measurement](../spec/determinism-and-running-time.md#a-cycle-before-and-after-the-numbers-left-the-heap)).
   `jerk` and the samples of `shared_motion` compute in the same buffers, the latter in 6.3 µs where they took 3.6 µs
   on the heap. Since the output of a cycle has the jerk (2026-12-25), a cycle that follows also takes the exact phase lengths up to
   its time: 0.4 µs in the usual call of `jerk` alone, and the usual `update` takes 1.2 µs in a new run of the test; `replan`, the planners for several joints and the questions of `queries`
   take their phase lengths and legs from the same functions and go on with numbers of the heap, because they
   plan or hand out lists.
2. **Following a trajectory: `sample_cycle`, `ended`, `update`. Done (2026-12-25).**
   - An enclosure path for both (`state_at` and `ended` in `motion/src/near.rt`), so that the usual cycle runs no exact
     operation and no exact search; and one for `duration` (`near::lasts`).
   - One answer for `sample`, `duration`, `sample_cycle`, `controller` and the `update` that follows.
   - The count of both searches: at most 100 probes each, 600 in a cycle; the number of a search that returns a word
     is bound from both sides, that of one on enclosures that stops without a word from above only. `sample_cycle_counted` and `follow_counted` return the words that the searches of the state tried and the
     length of its longest exact result, at most 259 limbs
     ([spec](../spec/determinism-and-running-time.md#a-following-cycle)).
   - The exact path without the heap (step 1).
   - The whole work of a cycle in one number, its jerk included: at most 1,168,340 steps, or 2,675,235 for a motion planned with a timing, and 93,000 more with a way back
     ([spec](../spec/determinism-and-running-time.md#the-work-of-a-following-cycle)).
   - **Left:** one number for the cycle of the loop for several joints. The sample of a shared motion, its end and its jerk have theirs.
3. **Stop**: `brake`, `stop`, `protective_stop`. The float loops of 16 and 4 are `for` loops over a range. The
   exact conditions use the older numbers (a frame per word), with a proved number of steps; they still have to move to the numbers of step 1, for the
   heap and the depth. One answer for every
   state that is not outside the limits given, at most 279 probes where `brake` refuses the state, and at most 3,186,081 steps in all are done (2026-12-25). **Left:** a stop from a state outside the limits, which plans a way back
   first (the row `outside` [above](#one-result-crate-by-crate)): one answer and a number of steps; the steps of a stop with an infinite or a zero acceleration limit, or a zero jerk limit, which
   [`rattle/unlimited`](../rattle/unlimited/NOTES.md) answers: only its words are counted, at most 837.
4. **Plan**, row by row, then `plan`, the `update` that plans, and `ffi`. `velocity` has no loop: nothing to
   count. `velocity_state`, which answers position control without a jerk limit too, inherits the counted search of `ramps`; under limits per direction
   `velocity_state` adds its own search for a shortened last ramp, counted too (at most 63 probes after each solve). `position` and
   `position_jerk` need the older numbers replaced. `position_jerk_general` gets a
   count in each of its searches (the pattern's proof with the bracket of each); the float loops are ranges.
5. **The solvers for several joints**: `multi_axis` and `plan_axes`, with the number of joints as a parameter
   of the bound and a `requires` on it where only `ffi` bounds it today.

Steps that touch a solver wait for the branches that are changing it.

A bound in seconds is a further piece of work, after the counts: the count times a measured or analysed cost per
step on a named machine.

## Checking

    docker compose run --rm py python -m unittest discover -s tests -p 'test_search_probes.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_loop_inventory.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_repeat_checker.py'
    docker compose run --rm py python tests/search_probes.py            # the worst cases of the model
    docker compose run --rm py python tests/search_probes.py compare    # the pattern's search against the shipped one
    docker compose run --rm py python tests/loops.py compare            # the sources against the table above; fails on a difference
    docker compose run --rm rattle python3 tests/check_repeat.py        # needs build/libmotion.so
    docker compose run --rm py python -m unittest discover -s tests -p 'test_cycle_cost_checker.py'
    docker compose run --rm py python -m unittest discover -s tests -p 'test_answers_digest.py'

The cost of a cycle (requests to the allocator, words tried, lengths, times):

    docker compose run --rm rattle tests/programs/build.sh               # builds build/cycle_cost_cli
    docker compose run --rm -T py python tests/check_cycle_cost.py cases > build/cycle_cases.txt
    docker compose run --rm -T rattle sh -c 'build/cycle_cost_cli < build/cycle_cases.txt' > build/cycle_rows.txt
    docker compose run --rm py python tests/check_cycle_cost.py check build/cycle_cases.txt build/cycle_rows.txt

Times of the cycle calls of the C library, natively on x86-64 Linux (`RUNS` passes; a call counts at its fastest):

    g++ -std=c++17 -O2 -Iinclude tools/cycle_speed.cpp -Lbuild -lmotion -o build/cycle_speed
    LD_LIBRARY_PATH=build build/cycle_speed 5 < build/cycle_cases.txt

The answers of two builds of the library, bit for bit:

    MOTION_LIBRARY=build/before.so docker compose run --rm -T -e MOTION_LIBRARY rattle python3 tests/answers_digest.py write > build/before.txt
    MOTION_LIBRARY=build/libmotion.so docker compose run --rm -T -e MOTION_LIBRARY rattle python3 tests/answers_digest.py write > build/after.txt
    docker compose run --rm py python tests/answers_digest.py compare build/before.txt build/after.txt

The proofs of the pattern: `bazel build //determinism_and_steps` in `rattle/`, as for every crate
([reproduce.md](reproduce.md)), and `tests/pattern_refused.sh` for the wrong programs that its contracts refuse;
`tests/cycle_refused.sh` does the same for the contracts of a following cycle in `motion`. Both change a copy of `rattle/` in `build/refused/`, not the sources that are checked out.
