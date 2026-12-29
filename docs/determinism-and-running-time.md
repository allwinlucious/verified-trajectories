# The same bits again, and how many steps a call takes

[The specification](../spec/motion.md#10-the-same-bits-again-and-limits-on-work) says what the library promises: the same input
gives the same bits, and the work of some calls has a bound. This page says what lies behind that: when a contract admits one
answer only, what a step is and how a number of steps becomes a theorem, every loop and recursion of the proved crates with its
bounds, and what has no bound. Measured times are on [the page on performance](performance.md#the-control-loop).

**Where it stands.** Equal bits of the answers, not of the counters of steps, are proved for the six solver crates of [the table below](#one-result-crate-by-crate), for `sample`,
`duration` and `sample_cycle` of `motion`, for a control cycle that follows its motion, and for a stop under limits that are equal in both directions, of one joint and of several,
[from every state that is not outside the limits given](#stops). The number of probes is proved for
the searches of `recovery`, `multi_axis`, `ramps` and those same calls of `motion`. **For two calls for one joint, `stop_counted` and `follow_counted` return a number of steps with a proved limit** ([the numbers](../spec/motion.md#promise-the-work-is-bounded)): [a stop](#the-work-of-the-exact-numbers-in-a-stop), from every state, without the work of a way back
(for equal limits as they usually are, not for an infinite or a zero acceleration limit, or a zero jerk limit), and [a cycle that follows its motion](#the-work-of-a-following-cycle). Such a cycle computes in buffers of 340 limbs, on numbers of
at most 260, or 336 with a timing, and asks for no memory, which is [tested](#the-allocator-counted). In `recovery`, `multi_axis` and `plan` no clause counts the work inside a probe. For the rest, planning above all, equal bits are tested
([`tests/checks/check_repeat.py`](../tests/checks/check_repeat.py)), and the step counts below are read from the code and from a model of the search rule
([`tests/checks/search_probes.py`](../tests/checks/search_probes.py)).

The functions meant are the public ones of the library:
`plan`, `replan`, `sample`, `duration`, `recovery`, `jerk`, `check`, `stop`, `plan_axes`, `check_axes`, `shortest_times`, `plan_joints`, `move_sample`, `move_duration`, `move_recovery`, `move_jerk`, `moves_duration`, the
controller's `controller`, `update`, `update_timed`, `set_cycle`, `protective_stop` and `release`, the loop for several joints'
`several.controller`, `several.update`, `several.set_cycle`, `several.protective_stop` and `several.release`, the questions about a motion `extrema`, `first_time_at`, `first_time_at_speed`, `phases`, and `move_extrema`, `move_first_time_at`,
`move_first_time_at_speed`, `move_phases` for a joint among several, and the thirty-six C functions `motion_…` that wrap them.

## When two calls give the same bits

- *Input bits* are the bytes of every argument and of everything an argument points to.
- *Stored bits* are the memory that a caller hands back: the controller, or the motion for `sample` and `duration`. The library keeps
  nothing else between calls. Its only static is the allocator of `ffi`, and no result may depend on what the allocator holds or
  on the addresses it gives out.
- *The bits returned* are the result code, every byte that the call writes, and the bytes that it leaves alone, as it does with the
  output after an error.
- *The same binary* means the same bytes of `libmotion.so`, or of a program built from the crates.

**A contract does not give this for free.** A contract in Rattle speaks of every run: whatever a run returns satisfies it. It does
not say that two runs return the same value: `ensures { lo < result }` is met by a program that returns another number every time.
So equal bits are a theorem only where a contract **admits one result only**:

| Kind of contract | Example | Why two runs agree |
|---|---|---|
| The result is given: `result ≡ specs.f arguments` | `halt`, `release`, the clauses `exact` below | `specs.f` is a function of AnTT |
| The result is described, and one value fits | `sample`: each word is the exact state rounded toward zero | a lemma that two values that fit are equal, or a clause `only` |
| Neither: the contract has an allowance | "ends within `τ` of the target" | they need not |

What can differ from run to run in Rattle's semantics, and what it means here:

| Choice | What it means |
|---|---|
| the addresses of allocations and of the stack | A proof covers every placement, so a contract with one result holds for all of them. |
| the schedule of threads | The same. The library shares no memory between calls but the allocator. |
| the bits of a NaN | Processors agree on every result but on which NaN they give. A result that is a number is fixed, one that is a NaN has free bits. |
| running out of stack or memory | Such a call is ended and returns nothing. The statement is about calls that return. |
| what the system answers | The crates ask it for nothing but memory. |

**Float arithmetic depends on the dialect of a file.** Under `#![dialect(Rattle)]`, which every closed form and every check uses,
`+ − · /` and `sqrt` have to be proved to give a number, so they leave no choice. Under `#![dialect(Rust)]` an operation may give a
NaN with free bits. The float code there is the files `guess.rt` and `brake/src/quick.rt`. Nothing shows that the operations of a
guess give numbers, so equal bits are proved by showing that **a guess does not reach the result**: a search whose contract admits
one word gives that word from every guess. `quick.rt` returns the floats that it computes. They have passed its tests, which no NaN
passes, so they are numbers.

## One result, crate by crate

A clause `exact` says that the result is the value of a function of the arguments. A crate counts here when each function
that another crate can call has one, or a contract that is proved to admit one result. Private helpers are named where they
have none.

| Crate | Equal bits | Steps |
|---|---|---|
| velocity | proved: `exact` on all five functions. That the contracts of `plan` and `too_long` admit one result per input is a theorem about any program that meets them ([`one-plan`, `one-answer`](../rattle/velocity/proofs/Unique.antt)) | no loop and no recursion |
| position_jerk | proved: `exact` on `fastest`, `run_case` and the functions below them; the cube root is the one number nearest to the real root | no search. The recursions of the exact numbers (`src/exact.rt`, private, without `exact` clauses) have no proved bound beyond their termination measure |
| position | proved: `exact` on `fits`, `fastest`, `between`, `with_duration` and `run_case`, the functions of `src/motion.rt`. `src/nat.rt` is public too, for the text program; its contracts give the values of the exact numbers, not their words | no search. The recursions of `src/nat.rt` count their steps: at most 67,994 in `fits`, `fastest` and `between`, **proved** (`steps`). `run_case`, which compares twice for a requested duration, and `with_duration` give no number |
| recovery | proved: `exact` on `recover`. The guesses of `src/guess.rt` have no contract and cannot reach the result: `quick` checks each before it answers, or gives no answer, and then `search` runs | proved: at most 93 probes in each search, counted by the shipped `search`; that `recover` runs at most two is read from the code. The work in each probe has no proved bound: the limb loops of `ramps` |
| multi_axis | proved: `exact` on `together`, `straight` and the functions below them | proved: at most 93 probes in each search, and the number that the shipped `last` and `first` return is the one the probe rule takes to that word (`count`). The work in each probe has no proved bound: `holds` runs over 4 caps, or `n` along a line, each with the limb loops of `ramps`. Nor have the loops over the joints, or the recursions of `position_jerk/src/exact.rt`, which `together` reaches through the fastest motion of a joint |
| brake | proved: `exact` on `stop`. Below it, the clauses of `src/guess.rt` and of the private helpers `reaches`, `sound` and `slow` of `src/quick.rt` hold up to the bits of a NaN; `nat.rt` has one on `at_most` only, and `check.rt` none on `exact_room` and `magnitude` | no search. The loops of `careful` run at most 16 and 4 times: their ranges, and the fuel of the functions that `exact` names. The recursions of `src/nat.rt` count their steps: at most 1,788,924 in a stop, the 20 passes of `careful` included, **proved** (`steps` of `stop_counted`) |
| motion | proved for `sample`, `duration` and `sample_cycle` (`only`), and for `check` and `check_axes` in [an attack package](../tests/attacks/reasons/src/only.rt). The contract of `jerk` admits one number there, not one word (one word for a joint of a group, in [another](../tests/attacks/queries/src/one_jerk.rt)), and that of `shortest_times` leaves a rounding. `stop`: proved for every state and all limits that are equal in both directions ([the cases](#stops)). `plan` and `plan_axes` are open | proved for `sample`, `duration` and `sample_cycle`: at most 100 probes in each search, on enclosures (`below` in `src/near.rt`) and on exact numbers (`search` in `src/sample.rt`), and at most 600 in one call (the clauses `most` of the private `read`; 100 for `duration`). A search that finds its word returns the count of the probe rule (`count`); for one that ends because an enclosure cannot tell, the count is that of some word (`stopped`), so in effect only the limit is stated. A probe on enclosures has no loop; an exact probe works on numbers of bounded length (the clauses `reach`): at most 260 limbs, in buffers. `stop` of this crate, which plans no way back: no search within limits that are equal in both directions, and at most 279 probes in a call elsewhere under such limits, or 837 with an infinite or a zero acceleration limit, a zero jerk limit, or limits per direction (the clauses `none` and `steps` of `stop_counted`; that an answer by search adds 2 or more is proved, `tries`; that each search adds its whole count is read from the code). Without such a limit all its exact numbers together have [a limit](../spec/motion.md#promise-the-work-is-bounded) (`work`, and `searchless` where no search runs), with one no clause limits them. A cycle (`sample_cycle_counted`) has one too (`steps`). For `plan` and `plan_axes` no clause gives a number |
| outside | without a way back the answers are those of `motion`. The way back is one: `exact` of `recover`, or one length (`one-way-back` in [an attack package](../tests/attacks/outside/proofs/Lib.antt)), and one acceleration limit (the clause `Usable`). The state between the parts is one, also the sign of a speed of 0 (`Moved`, [`one-state`](../tests/attacks/outside/proofs/Between.antt)). The main part from there rests on `plan`: open | as `motion`, `recover` and one search (`root`, below), read from the code: no bound on the whole |
| controller | proved for `controller` (every field named), `release`, and an `update` that follows (`only`). `protective_stop`: proved for limits that are equal in both directions, from every state that is not outside the limits given (`Straight`), refusals included, also that of invalid limits and the one when nothing was commanded yet; from an acceleration past the limit as in the row `outside`. An `update` that plans rests on `plan`: open | a cycle that follows calls `command` of `outside_joints::clock`, which reads everything from pairs of floats or else calls `sample`, `ended` and `jerk`, once each: **[a limit on the steps](../spec/motion.md#promise-the-work-is-bounded) is proved**, one for a motion of its own, one for a motion planned with a timing, and more with a way back (`steps` of `follow_counted`). The searches for the state in `sample` try at most 600 words, also from a start outside (the clause `most`), and `follow_counted` returns this number. `ended` has no search and `jerk` has none on a way back and for a motion planned without a timing, but for the end below; for one with a timing it rounds by one search on enclosures and, where they cannot tell, one on exact numbers, each of at most 100 words (proved for the search), whose words are not in that number and whose steps are. For a motion with a way back in whole cycles, `sample`, `ended` and `jerk` can each run one more exact search, for its end rounded up: at most 100 words each, proved, also only in the steps. So a cycle tries at most 600 words, 800 with a timing, or 900 with a way back in whole cycles: these sums are read from the code. `protective_stop` calls `stop` once (read from the code): where that does not start outside, with the limits of `stop`; from outside it plans, which has none |
| joint_loop | proved for `protective_stop` (`only`) where all limits given are equal in both directions and no joint is outside them (`Straight`), errors included; else as in the row `outside`. a new `controller` (`Makes`) and `release` too: the contract names every field. For `update` and `set_cycle` none is proved | `protective_stop` calls `stop` once for each joint (read from the code): the limits of `stop` for each that is not outside. A cycle that follows has no number: the parts for one joint have one, and nothing adds them up over the joints |

Three more crates that the library plans with, and what `joint_modes` adds, admit one result too: `position_jerk_general` (`found`: the result is the
value of a function of the inputs), `velocity_state` ([its attacks](../tests/attacks/README.md): "one result per input is admitted, and no other"), and the samples and
durations of `joint_modes`, for a motion of a joint's own and for one that it shares with a group ([proof](../tests/attacks/joint_modes/proofs/Samples.antt)). In
`ramps` the word that the search returns is the only one between "holds" and "does not hold" for the bracket from which `solve_counted` starts it (the lemma `once` in
[`Once.antt`](../rattle/ramps/lemmas/Once.antt)). The contract of `plan` is built from its rows and is no better than they are: from rest to rest it has an allowance.

### Stops

A stop should be one motion for each state and limits, since it is what a robot does when something went wrong. `stop` of `motion` has one
answer by its contract for every state and all limits that are equal in both directions (`only`). For limits per direction [that is not proved](../spec/motion.md#promise-a-stop-under-limits-per-direction). That of the library (crate `outside`) gives that answer wherever `motion` does not refuse the state as invalid:

| State and limits | Who answers | Why there is one answer |
|---|---|---|
| within the limits | `brake` | the clause names the profile, `specs.answered` of the state and the limits |
| a speed limit out of range | nobody: `InvalidInput` | no other clause applies |
| not within the limits, no jerk limit | `velocity` | its contract names the acceleration and the time |
| not within the limits, a jerk limit, an acceleration of 0 (or −0.0) | `position`, between two velocities | `Takes` in `Stops` names the trajectory |
| not within the limits, a jerk limit, another acceleration | `velocity_state` | its contract allows a second answer only next to a jump of the least time, which needs an acceleration at both ends. A stop ends without one |
| an infinite or a zero limit, other than an infinite jerk limit alone | [`rattle/unlimited`](../rattle/unlimited/) | the contract gives an input one kind, and a kind one answer to a target acceleration of 0 ([`velocity-rest`](../rattle/unlimited/lemmas/Rest.antt)) |

**The solver is part of the contract of a stop, not of `plan`.** For a state without acceleration two solvers can answer, and the contract of `plan` allows both.
`stop` chooses by the rule that `plan` uses, and its contract says which one it takes.

A stop outside the limits comes up in ordinary use: at a steady 6 m/s, a stop with a new speed limit of 5 m/s is one. From an
acceleration past its limit the joint [gets back first](../spec/motion.md#4-starting-outside-the-limits). There the contract names the state between the two parts. That the whole
answer is one is not proved.

**The stop of the loop for several joints** has one answer for every controller and every list of limits that are equal in both directions and from which no joint is outside (`Straight`): one new controller, and success
or one error, which names the first joint that cannot stop ([`last_refused`](../tests/attacks/last_joint/src/wrong.rt) names another and is refused).

No theorem of the pinned version of Rattle says that a program without choices is a function, and a statement about two runs can be written only as a program that makes both calls, or as a
clause like `only`. The functions that such clauses name are definitions of a contract, so [`statements/`](../statements/) records them.

## How a count becomes a theorem

**What is counted.** A **step** is one pass of a loop or one call of a recursion that works on the limbs of exact numbers ([exactly](#the-work-of-the-exact-numbers-in-a-stop)). Apart from it are counted the words that a search
tries, its **probes**, and the length of the longest exact number. Two things matter as well and are in the tables below: how deep a recursion is that is not a jump, since a proof allows a stack overflow at any call, and
the calls of the allocator.

**A number of steps is not a time.** It bounds the instructions of this code. It does not bound the time of an instruction (caches, a
division whose time depends on its operands, the clock rate), the allocator, a page fault, or the system taking the processor away.
A bound in seconds needs an analysis of one machine on top. [The times](performance.md#the-control-loop) are measurements.

Rattle's logic has no notion of a step: its threat model makes "no claims about time, memory usage or side channels". The measure that proves that a loop ends is a means of the proof and appears in no theorem. So **a count is in a
theorem only if the program computes it**:

1. **The shipped code counts.** A search returns the number of its probes next to its result, with `ensures { count ≤ N }`, and its public caller drops the count. This costs one addition for each probe. The searches of `ramps`,
   `recovery`, `multi_axis` and `motion` do it.
2. **A counted copy outside the shipped crates.** It needs a contract that admits one result, so that the copy is proved equal, and that both take the same steps rests on their texts. No crate has one.
3. **A tighter measure.** It changes proofs only, and no theorem states the number.

**A returned count is what the program reports, not what it did.** The clause `count` binds the number of a search to the word returned: it is the number of brackets that the probe rule passes on its way to that word, so a
program that returns 0 is refused. No clause can say that the body did no other work. So trusting a count means **reading the body**: it adds one for each call of itself, has no loop, and each call does one `pick` and one test.

**Where the 93 comes from.** For every bracket `lo < hi ≤ word of 2^44`, every first step and every guess a search of `ramps` tries at most `1 + 63 + 20 + 8 + 1` words: the bracket is at most 8 steps of the greatest size and a rest wide. `recovery` and `multi_axis` use the same rule and the same proof
([`Search.antt`](../rattle/ramps/specs/Search.antt)). In `motion` the bracket reaches up to the word of `+∞`, and the number is `1 + 63 + 20 + 15 + 1 = 100`.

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

`tests/unit/test_search_probes.py` checks these numbers, checks the model against trying every answer and every guess
on small brackets, and checks that the model has the constants of the search of `ramps/src/motion.rt`. The
other copies of the rule were read by hand. For the first row **93 is proved**: for the shipped search of `ramps`,
which counts; for every bracket inside it.

**In `fixed_duration_state` 63 tests are always enough, as many as halving its widest bracket can take.** Its three searches start from a guess too, but `pick` moves a word that would leave more than
`2^(left − 1)` words on one side to the nearest one that does not, where `left` is the number of tests that remain. The measure `left` proves the 63, whatever the guess is. For one
answer a search can take more tests than halving would: 63 in place of 62 for a level of `2^-511` with a guess of 0. While the words below the guess are many, `pick` asks for the word
`2^20` below it first, to leave room for the steps around the guess. The cap holds for this word too: from 0 on, the first test is at most at the word `2^62`, which is the number 2, also for a guess of 4.
A guess that is the answer takes at most 3 tests where the answer is above `1e-67`, and can take more below (4 near `2^-511`), by a model of the rule. Where the enclosures tell at no word, as for a level that is tiny beside the start and the end, every test is an exact one too.

**Inputs that reach it.** A guess of 0, or any guess at or beyond an end, with an answer far from that end. A
duration of one second in `(0, word of 2^44)` with a guess of 0 takes 84 probes. The guess functions return 0 when
their float estimate is not a number in their range: a product that underflows (changes of speed or position
near `5e-324`), overflows, or is a NaN. A guess of `ramps` misses mostly where a change is so small (`5e-324`)
that `j · change` underflows to zero. The repeat test runs such inputs; no test measures their
time.

## Every loop and recursion

**CI checks that this table has the loops of the sources.** `python tests/checks/loops.py compare` fails when a loop or a recursion
has no row, when a row has none, when the count differs, and when a `for` loop over a range written as a number has another
number in *Believed*. A change that adds a loop adds its row. The other bounds are from reading, last for all rows on
2026-12-25; nothing checks them.

How the rows were found: [`tests/checks/loops.py`](../tests/checks/loops.py) reads the sources for `while`, `loop` and `for`,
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
| ramps | `src/near_motion.rt` | `search` | recursion | 1 | `hi - lo`; **93 probes, in the contract**, also where it stops without a word | 85 probes | as `motion.rt`, on enclosures: constant work. It tries the same words |
| ramps | `src/nat.rt` | `whole` | recursion | 1 | `length m - i` | the limbs of the number, at most 36 for a difference of two binary64 numbers | two products and one sum of enclosures: constant work |
| velocity_state | `src/check.rt` | `longest` | recursion | 1 | `hi - lo`; **at most 63 probes and the count, in the contract** (its fuel) | 62 or 63 where it runs: it halves `[0, q)` for a word `q` of a time near 1 s. It runs only where the last ramp would end past the smaller of two limits; **never with one limit, proved** (`plain`) | `decode`, `times`, one `at_most` on exact numbers of sizes up to 6000: at most 1,509 steps for each word tried, proved |
| ramps | `src/jump.rt` | `ramp_word_counted` | loop | 1 | the range | 8 | `decode`, `times`, `at_most` on exact numbers. Once in a solve that may be next to a jump of the least time |
| fast | `src/c.rt` | `fast_group_unbeaten` | loop | 1 | the range | `n` | one joint copied, for the tests |
| fast | `src/c.rt` | `fast_judge_plain_group` | loop | 2 | the range | `n`, twice | one copy or one compare. Only the measurements call this file |
| fast | `src/c.rt` | `fast_mixed_group` | loop | 2 | the range | `n`, twice | one copy |
| fast | `src/c.rt` | `ramps` | loop | 1 | the range | `n` | the times of one motion |
| fast | `src/group.rt` | `whole_at` | loop | 2 | the range | 2, each with up to 2 inside | one motion in a given time, with its check, in floats |
| fast | `src/group_all.rt` | `copy` | loop | 1 | the joints left | `n` | one copy |
| fast | `src/group_all.rt` | `guessed` | loop | 1 | the guesses left | at most 3 | one guess, checked like any answer |
| fast | `src/group_all.rt` | `judge_group` | loop | 1 | the range | `n` | one check of a joint, in floats |
| fast | `src/group_all.rt` | `landed` | loop | 1 | the joints left | `n` | one motion checked, in floats |
| fast | `src/group_all.rt` | `moves` | loop | 1 | the joints left | `n`, or up to the first joint that needs longer | one answer of a joint in a given time, with its check, in floats |
| fast | `src/group_all.rt` | `quickly` | loop | 1 | the rounds left | at most 49 | one `moves` |
| fast | `src/group_all.rt` | `read` | loop | 1 | the joints left | `n` | one joint checked, and a guess of its time, in floats |
| fast | `src/group_all.rt` | `slowest` | loop | 3 | the range | at most 16 rounds of `2 n` | one compare, and at most `n` certified roots in all, in floats |
| fast | `src/group_answer.rt` | `gentle` | loop | 1 | the range | at most 64 | one motion in a given time under a peak that doubles, in floats |
| fast | `src/group_near.rt` | `back` | loop | 3 | the rounds left | at most 64, each with 4 and up to 9 inside | four tests of a joint for the times between two, in floats |
| fast | `src/group_near.rt` | `corners` | loop | 2 | the range | 4, each with up to 3 inside | one motion to a corner of what is allowed, in floats |
| fast | `src/group_near.rt` | `firsts` | loop | 5 | the range | 2, each with up to 6 and up to 8 inside, then 2 with 8 inside | one motion and the `corners` next to it, or one time, in floats |
| fast | `src/group_near.rt` | `leaps` | loop | 1 | the range | the arrivals listed for one joint | two compares, and one `shut` in all |
| fast | `src/group_near.rt` | `mixed_closely` | loop | 3 | the range | 2, each with up to 5, each of these with up to 2 inside | two motions in a given time, with their check, in floats |
| fast | `src/group_near.rt` | `never` | recursion | 1 | none | 1: the method asks the function of the same name | three motions in a given time, in floats |
| fast | `src/group_near.rt` | `next` | loop | 1 | the range | the arrivals listed for one joint | two compares |
| fast | `src/group_near.rt` | `opened` | loop | 3 | the range | `n`, then `n` with `n` inside | two compares, and one `back` for each joint |
| fast | `src/group_near.rt` | `opens` | loop | 3 | the times of the list left | at most 136, each with the list and up to 4 `shut` inside | one compare, or one `shut` |
| fast | `src/group_near.rt` | `opens` | recursion | 1 | none | 1: the method asks the function of the same name | the times next to the arrivals listed for one joint, in floats |
| fast | `src/group_near.rt` | `own` | loop | 1 | the range | the arrivals listed for one joint | one compare; next to the time asked for, one check |
| fast | `src/group_near.rt` | `shut` | recursion | 1 | none | 1: the method asks the function of the same name | one test, in floats |
| fast | `src/group_near.rt` | `soonest` | loop | 1 | the range | at most 4 | one compare |
| fast | `src/group_near.rt` | `surely` | loop | 1 | the rounds left | at most 16, 2 or 3 as a rule | one `opened` |
| fast | `src/group_near.rt` | `unbeaten` | loop | 3 | the rounds left, then the joints | at most 64, each with `n` and `n` inside | one `shut`, and one `opens` |
| fast | `src/guesses.rt` | `guess` | loop | 2 | the range | `n`, twice | one compare |
| fast | `src/guesses.rt` | `hidden` | loop | 4 | the range | `n`, three times, the last with 2 inside | two compares |
| fast | `src/guesses.rt` | `meet_near` | loop | 1 | the range | at most 4 | one `meet` |
| fast | `src/guesses.rt` | `meet` | loop | 1 | the range | `n`, or up to the first joint that has no motion then | one motion in a given time, with its check, in floats |
| fast | `src/guesses.rt` | `shared` | loop | 2 | the range | `n`, each with `n` inside | one compare |
| fast | `src/guesses.rt` | `tied` | loop | 3 | the range | `n`, each with `n` twice inside | three compares |
| fast | `src/mixed.rt` | `plan_many` | library | 1 | none | `n`: the length of the slice | one copy of a motion |
| fast | `src/mixed.rt` | `together` | loop | 1 | the range | `n`, or up to the first joint that is refused | one joint checked, in floats |
| fast | `src/near.rt` | `closest` | loop | 2 | the range | 2, each with up to 8 inside | one motion with two peaks, in floats |
| fast | `src/near.rt` | `crossing` | loop | 1 | the steps left | at most 256: it ends within 1e-6 of the root, and of any two steps one halves what is left | one value of a function, in floats |
| fast | `src/near.rt` | `finer` | loop | 1 | the range | at most 2 | what a motion misses, in pairs of floats |
| fast | `src/near.rt` | `list` | loop | 5 | the range | 2, each with up to 6 inside, then 4 corners with up to 5 shares of at most 3 steps | one motion compared with the best, in floats |
| fast | `src/near.rt` | `polish` | loop | 1 | the steps left | at most 64: each step but two halves what the motion misses | one step of Newton's rule, in pairs of floats |
| fast | `src/near.rt` | `soonest` | loop | 1 | the range | 2 | one root, in floats |
| fast | `src/one_answer.rt` | `closer` | loop | 1 | the range | at most 8 | one step towards a root, in pairs of floats |
| fast | `src/one_answer.rt` | `held` | loop | 1 | the range | at most 40 | one step towards a root, in floats |
| fast | `src/one_answer.rt` | `quartic` | loop | 1 | the range | at most 40 | one step towards a root, in floats |
| fast | `src/one_check.rt` | `brief` | loop | 1 | the range | 8 | one sweep of exact sums over nine floats |
| fast | `src/one_check.rt` | `crest_closely` | loop | 1 | the range | 60 | one step towards a root, in pairs of floats |
| fast | `src/pace.rt` | `ends` | loop | 1 | the steps left | 3 | one compare, in pairs of floats |
| fast | `src/pace.rt` | `from` | loop | 1 | the steps left | at most 5, 1 or 2 as a rule: the quotient is off by a rounding | two products and compares, exact |
| fast | `src/pace.rt` | `lasts` | loop | 1 | the steps left | 2 | one compare, in pairs of floats |
| fast | `src/plain_group.rt` | `copy` | loop | 1 | the joints left | `n` | one copy |
| fast | `src/plain_group.rt` | `judge_group` | loop | 1 | the range | `n` | one check of a joint, in floats |
| fast | `src/plain_group.rt` | `landed` | loop | 1 | the joints left | `n`, or up to the first joint that does not land | one check of a joint, in floats |
| fast | `src/plain_group.rt` | `quickly` | loop | 1 | the rounds left | at most `n + 1` | one `turns` |
| fast | `src/plain_group.rt` | `read` | loop | 1 | the joints left | `n` | one joint checked, in floats |
| fast | `src/plain_group.rt` | `slowest` | loop | 4 | the range | at most 16 rounds of `2 n` | one compare, and at most `n` certified roots in all, in floats |
| fast | `src/plain_group.rt` | `turns` | loop | 1 | the joints left | `n`, or up to the first joint that needs longer | one answer of a joint in a given time, with its check, in floats |
| fast | `src/search.rt` | `landed` | loop | 1 | the joints left | `n`, or up to the first joint that does not land | one check of a joint, in floats |
| fast | `src/plain_group_near.rt` | `arrives` | loop | 2 | the range | 2, each with up to 3 inside | one check, in floats |
| fast | `src/plain_group_near.rt` | `arrives` | recursion | 1 | none | 1: it asks the functions `speed` and `lands`, and a method `lands` asks it | one speed for a given time, in floats |
| fast | `src/plain_group_near.rt` | `firsts` | loop | 3 | the range | 3, each with 2 and 2 inside | one arrival, in pairs of floats |
| fast | `src/plain_group_near.rt` | `lands` | recursion | 1 | none | 1: the method asks `arrives`, which asks the function of the same name | one check, in floats |
| fast | `src/plain_group_near.rt` | `next` | loop | 1 | the range | 48 | two compares |
| fast | `src/plain_group_near.rt` | `opens` | recursion | 1 | none | 1: the method asks the function of the same name | five arrivals, in pairs of floats |
| fast | `src/plain_group_near.rt` | `shut` | recursion | 1 | none | 1: the method asks the function of the same name | one test, in pairs of floats |
| fast | `src/plain_group_near.rt` | `opens` | loop | 1 | the range | 5 | two compares, in pairs of floats |
| fast | `src/plain_group_near.rt` | `take` | loop | 1 | the range | at most 3 | one write into the buffer |
| fast | `src/plain_group_near.rt` | `unbeaten` | loop | 2 | the rounds left, and the joints left | at most 64 rounds of `n`; a joint shuts at most twice | at most two tests of a joint, in pairs of floats |
| fast | `src/search.rt` | `unbeaten` | loop | 2 | the rounds left, and the joints left | at most 2048 rounds of `n`, one for each arrival in question; a joint shuts at most twice | at most three tests of a joint, in pairs of floats |
| fast | `src/plain_near.rt` | `any` | loop | 2 | the range | 4, then 8 | one test, in floats |
| fast | `src/raise_all.rt` | `under_way` | loop | 1 | the joints left | `n`, or up to the first joint in motion | a few compares |
| fast | `src/raise_all.rt` | `widen` | loop | 1 | the joints left | `n` | three limits raised by some words |
| fast | `src/search.rt` | `all_land` | loop | 1 | the range | `n`, or up to the first joint that does not land | one motion in a given time, with its check, in floats |
| fast | `src/search.rt` | `later` | loop | 1 | what is left up to 131072 | at most 16: it doubles from 2 to 65536 | one compare |
| fast | `src/search.rt` | `search` | loop | 3 | the times left to try, then the joints left | `n`, then at most 65,536 times of `n`, then `n`; none of the checks tries 256 times | one motion of a joint in a given time, with its check, in floats; where that fails, the list of its arrivals |
| fast | `src/waiting.rt` | `at_once` | loop | 1 | the joints left | `n` | two compares |
| fast | `src/waiting.rt` | `placed` | loop | 1 | the range | `n` | one joint checked, in floats |
| fast | `src/waiting.rt` | `plain_group` | loop | 1 | the range | `n` | one joint checked, in floats |
| fast | `src/waiting.rt` | `sought` | loop | 1 | the range | 2 | two writes |
| fast | `src/waiting.rt` | `timed` | loop | 1 | the range | `n` | a few compares |
| motion | `src/checked.rt` | `jerk` | loop | 1 | `left + (2 - finer)` | at most 5 | one plan of a joint, in floats |
| motion | `src/checked.rt` | `briefly` | loop | 1 | `left` | at most 8 | one plan of a joint, in floats |
| motion | `src/checked.rt` | `slid` | loop | 1 | `left` | at most 3, for each of at most 2 units | one plan of a joint without a jerk limit, in floats |
| motion | `src/curve.rt` | `steps` | loop | 1 | `7 - i` | 7 | one phase on pairs of floats: constant work, no allocation; run at most twice in a call |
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
| durations | `src/guess.rt` | `slowest` | loop | 1 | the range | `n`, or up to the first joint with a jerk limit in position control | float |
| durations | `src/step.rt` | `all_valid` | loop | 1 | the range | `n` | exact compares |
| durations | `src/step.rt` | `step` | loop | 1 | `length joints - i` | `n` | one step of one joint |
| durations | `src/step.rt` | `needed` | loop | 1 | `length joints - i` | `n` | one `tighten` at most |
| durations | `src/grid.rt` | `over` | recursion | 1 | `left`: 33 | 33 | one exact compare |
| durations | `src/plan.rt` | `search` | recursion | 1 | `remaining`: `16 n` | `16 n + 1` durations asked, in the contract | one `step` of `durations::step`, one `over` |
| fixed_duration_state | `src/solve.rt` | `level` | recursion | 1 | `left`: 63 | 63; at most 3 if the guess is the answer and above `1e-67` | one `pick` and one test on enclosures: constant work; one exact test where that does not tell |
| fixed_duration_state | `src/solve.rt` | `slope` | recursion | 1 | `left`: 63 | 63; at most 3 if the guess is the answer and above `1e-67` | one `pick` and one test on enclosures: constant work; one exact test where that does not tell |
| fixed_duration_state | `src/solve.rt` | `release` | recursion | 1 | `left`: 63 | 63; at most 3 if the guess is the answer and above `1e-67` | one `pick` and one test on enclosures: constant work; one exact test where that does not tell |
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
| moving_axes_general | `src/sided.rt` | `search` | recursion | 1 | `last + 1 - t`: the binary64 numbers up to 7000 s | no bound is proved below that | one `first` |
| shared_motion | `src/quick.rt` | `walk` | loop | 1 | the phases left | 9 | one phase on pairs of floats: constant work, no allocation; run at most four times in a call, for two rows and two passes |
| shared_motion | `src/quick.rt` | `through` | loop | 1 | the phases left | 3 | the same over a whole level; run at most twice in a call |
| shared_motion | `src/sample.rt` | `fills` | recursion | 1 | `length ps - i`; **at most 9, by the contract** | 9 | one compare and one difference on exact numbers, in buffers that it is lent |
| shared_motion | `src/sample.rt` | `walk` | recursion | 1 | `length ps - i`; **at most 9, by the contract** | 9 | one phase on exact numbers of at most 262 limbs, in buffers that it is lent |
| shared_motion | `src/jerk.rt` | `turning` | loop | 1 | `n - i` | 9, or up to the phase that holds the time | one compare and one difference on exact numbers, in buffers that it is lent |
| group_motion | `src/group.rt` | `questions` | loop | 1 | the joints left | `n` | one exact comparison, one `push` |
| group_motion | `src/group.rt` | `motions` | loop | 1 | the joints left | `n` | one motion written, no search |
| group_motion | `src/quick.rt` | `quick` | loop | 1 | the joints left | `n`, or up to the first joint that the planner does not take | a few compares |
| group_motion | `src/quick.rt` | `turned` | loop | 1 | `left` | at most 4 | one motion written and checked |
| group_motion | `src/quick.rt` | `solved` | loop | 3 | `again`, and the joints left | at most 2, with up to `n` in all in each | one plan of the group, in floats |
| group_motion | `src/quick.rt` | `tried` | loop | 1 | the joints left | `n` | three places filled |
| group_motion | `src/quick.rt` | `alone` | loop | 1 | the joints left | `n` | one place filled |
| group_motion | `src/quick.rt` | `kind_of` | loop | 1 | the joints left | `n` | one compare |
| group_motion | `src/quick.rt` | `written` | loop | 1 | the joints left | `n` | one motion written |
| group_motion | `src/quick.rt` | `lasting` | loop | 1 | the joints left | `n` | two divisions, in floats |
| group_motion | `src/quick.rt` | `when` | loop | 3 | the joints left | at most `2 n` | three divisions, in floats |
| group_motion | `src/quick.rt` | `plan` | loop | 4 | the joints left, and `left` | at most 3 rounds of `2 n`, after one of `n` | one plan of the group, in floats; a second one where the largest limit stands in for a missing one |
| group_motion | `src/quick.rt` | `unit_of` | loop | 1 | the joints left | `n`, or up to the first joint that is not tiny | a few operations on floats |
| group_motion | `src/raise.rt` | `too_late` | recursion | 1 | `remaining`: `16 n`; the binary64 numbers up to 7000 s if limits differ by direction in position control with a jerk limit | `16 n + 1` rounds, or up to the first time that is too late to count | one exact compare, one common time asked of up to `n` joints, and with a control cycle one `next` |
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
| durations | `src/late.rt` | `every` | loop | 1 | the joints left | `n` | one test |
| durations | `src/late.rt` | `all` | loop | 1 | `length ls - i` | `n`, or up to the first joint without a motion at that time | one `step` of `durations::step` for one joint, and the duration that the time leaves it, on exact numbers |
| durations | `src/late.rt` | `settled` | loop | 1 | `length ls - i` | `n` | one `needed` of `durations::step` for one joint |
| durations | `src/late.rt` | `search` | recursion | 1 | the words up to that of 7000 s: each round asks for a later time | no better bound in the contract. Each round passes one place where a joint is blocked, of which `durations` counts at most 16 for a joint; that this carries over is not proved | one `all` |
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

### The numbers

Believed bounds, from the code and the model of the search rule. Proved for the shipped code are the 93 probes per search of
`multi_axis` (in the row of `plan_axes`), of `ramps` (the rows of `plan` with 2 or 3 searches in a solve, and `stop_counted`, the first attempt of `stop`, with at most 279 in
a call, or 837 with an infinite or a zero acceleration limit, a zero jerk limit, or limits per direction, and as many again on [enclosures that do not tell](#the-work-of-the-exact-numbers-in-a-stop)) and of `recovery`, which the library reaches from a start outside the limits, and 100 per search of `sample`,
`duration` and `sample_cycle`: at most 600 in a call or for the state of a cycle that follows (the clauses `most` in `rattle/motion/src`). The
bracket of these searches reaches up to the word of infinity, so their proved limit is larger. The table with every loop is [above](#every-loop-and-recursion).

| Function | Searches (probes of each at most) | Other loops |
|---|---|---|
| `plan`, velocity control without a jerk limit | none | none: straight-line float code, no allocation |
| `plan`, velocity control from rest in acceleration | none | exact arithmetic of fixed shape only near `7000 s` |
| `plan`, velocity control from any state | 2 or 3 in a solve (85), so at most 9, on enclosures; where those cannot tell, as many again on exact numbers | one loop of 8, in exact arithmetic |
| `plan`, position, no jerk limit, rest to rest | none | exact arithmetic of fixed shape near the capacity |
| `plan`, position, no jerk limit, moving | the same | one loop of 8, in exact arithmetic |
| `plan`, position, rest to rest | none | exact arithmetic of fixed shape only above `6999 s` |
| `plan`, position, moving, no accelerations | at most 25: one of 88 and eight of 85 in a solve | float loops of 64 and 8 in a solve; one loop of 3, in exact arithmetic |
| `plan`, position, any state | at most 37: one of 88 and twice six of 85 in a solve | float loops of 80 and 60, twice in a solve |
| `plan`, an infinite or a zero limit | where a limit is zero none, or 2 or 3 (85) for the time in which a joint goes on as it is; else as the row for any state (position with a jerk limit) or for a moving state (the others) | exact arithmetic of fixed shape for the kind of the input and for the largest number below `1e9` in place of a missing limit |
| `replan` | as `plan`, and where the input held asks for the same, as one `sample` | twice seven exact phase lengths in buffers, then some products and one comparison on numbers of the heap; allocates |
| `sample` | none where pairs of floats tell the state; else 3 on enclosures; only when those cannot tell, 3 more on exact numbers. **Proved: at most 100 words in each, 600 in a call** (88 occur in the model) | one loop of 7; exact numbers in buffers, nothing allocates |
| `duration` | 1 on enclosures; only when those cannot tell, 1 more on exact numbers. **Proved: at most 100 words in each** | seven phase lengths; exact numbers in buffers, nothing allocates |
| `move_sample` | as `sample`, **proved: at most 600 words** also for a joint in a group that moves, before and after a way back | in such a group two walks over at most 9 phases: without a way back on pairs of floats, at most twice, and only when those cannot tell on enclosures, after a way back on enclosures at once; only when those cannot tell, the same on numbers of at most 337 limbs in buffers (the results have at most 336); nothing allocates |
| `move_duration` | as `duration` for a joint outside such a group, otherwise none; in one after a way back, one on exact numbers for the sum rounded toward zero | |
| `move_recovery` | as `recovery` | none |
| `move_jerk` | none for a joint outside a group that moves; in one, 1 on enclosures to round the jerk, and only when those cannot tell 1 more on exact numbers (88). **Proved: at most 100 words** in each; no function reports the number | as `jerk` for a joint outside such a group; in one, a walk over at most 9 phases for each of the two rows, on enclosures, and only when those cannot tell on exact numbers in buffers; nothing allocates |
| `moves_duration`, `n` joints | `duration` for each joint, then for the first and the last one again | two loops over the joints with an exact comparison each; allocates |
| `sample_cycle` | as `sample`. **Proved: at most 600 words in a call**, reported by `sample_cycle_counted` | as `sample`, **[a limit on all steps](../spec/motion.md#promise-the-work-is-bounded) is proved**; the longest exact result has **at most 259 limbs, proved** |
| `jerk` | none | seven phase lengths and a comparison for each, on exact numbers in buffers; nothing allocates |
| `ended` | none | on enclosures: seven phase lengths, two products, one comparison; where that cannot tell, the same on exact numbers in buffers |
| `stop`: only its first attempt, `stop_counted`. If that refuses an acceleration outside its limit, with a jerk limit, the call looks for a way back or refuses too, and that work has no bound | none within limits that are equal in both directions: that the counter does not change is **proved**, that `brake` has no search is read from its body. From another state, velocity control: 2 or 3 (85), in one solve, and as many before them if [the enclosures do not tell](#the-work-of-the-exact-numbers-in-a-stop); **at most 279 probes in a call on the path that answers, proved** for limits that are equal in both directions. With an infinite or a zero acceleration limit, or a zero jerk limit, the velocity solver of `rattle/unlimited` answers: **at most 837 on the path that answers, proved**, and no smaller number under limits per direction | float loops of 16 and 4; all exact numbers and those loops together have **[a proved limit](../spec/motion.md#promise-the-work-is-bounded)**, and a smaller one without a search. With an infinite or a zero acceleration limit, a zero jerk limit, or limits per direction, steps are counted too, but **no limit on them is proved** |
| `plan_axes`, `n` joints | per joint at most 4 (84), plus 3 searches (78) whose every probe is a loop over the joints, for a straight line | loops over the joints |
| `plan_joints`, `n` joints | `plan` for each joint, then `plan_axes` for the group, or the search for a common duration of [`durations`](../rattle/durations/) if it moves or has a setting | loops over the joints, and one over all pairs of joints with an exact comparison. Several joints on a line that move: at most 14 passes over the joints, and for each three quotients rounded down, a search of 88 probes each |
| `extrema`, `move_extrema` | 4 on exact numbers, by halving (63) | loops over the phases, 7 for a trajectory and at most 18 for a joint of a group, exact and allocating |
| `first_time_at`, `first_time_at_speed`, `move_first_time_at`, `move_first_time_at_speed` | at most 1 on exact numbers, by halving (63): on the phase that is there first, or of the end | as `extrema` |
| `phases`, `move_phases` | 6 on exact numbers (88; at most 100 proved, by the contract of the search) for each phase that takes time | as `extrema` |
| `check` | at most 1 on exact numbers (88), for the speed limit that applies under position control with a jerk limit | one loop of at most 20 over the rules |
| from a start outside: `plan`, `replan`, and `stop` with a jerk limit from an acceleration past its limit | as `plan` without a solve, then `check` and at most three searches for the way back: two in `recover` or one for a quotient, one for the usable acceleration limit; then two of `sample` for the state between the parts, and `plan` from there | as those |
| `recovery` | one on exact numbers, for the sum rounded toward zero; none without a way back | none |
| `check_axes` | none | one loop of at most 20 over the rules for each joint |
| `shortest_times` | per joint 1 on exact numbers (88; at most 100 proved, by the contract of the search), for the time rounded toward zero | `check_axes`, then a loop over the joints |
| `controller`, `set_cycle`, `release`, `halt` | none | none |
| `update` that follows | none where pairs of floats tell all; else `sample`, `ended` and `jerk` of `outside_joints::clock`. **Proved: at most 600 words for the state, with results of at most 259 limbs, or 336 for a motion with a minimum duration or in whole cycles**, reported by `follow_counted`. For such a motion `jerk` has two more searches, to round it (none on the way back), the second only where enclosures cannot tell: at most 100 words each, proved for the search and not counted by `follow_counted`. So a cycle of it tries at most 800 words in all, by reading the code, or 900 with a way back in whole cycles, whose end is [a search too](#the-paths). For the other motions `jerk` has no search. The time in the answer has no search, before a change of the cycle time and after it: one product, or one conversion of 128 bits and one product | where pairs of floats tell all, one walk in one pass or two; else as those two, and the exact phase lengths of `jerk`; **[a limit on all steps](../spec/motion.md#promise-the-work-is-bounded) is proved**; nothing allocates |
| `update_timed` | as `update`; when it plans with a timing, `plan_joints` for a group of one | as those |
| `update` that plans | as `plan`, then as above | |
| `protective_stop` | as `stop` | |
| `several.controller`, `several.set_cycle`, `several.release` | none | `several.controller`: a loop over the places given; `several.set_cycle`: three over the joints; `several.release`: none |
| `several.update`, `several.protective_stop`, `n` joints | `update` and `protective_stop` as above for each joint; when it plans, `plan_joints` for those that changed | loops over the joints, and when it plans one over all pairs with an exact comparison |
| the C functions | as the function each wraps | `motion_plan_axes`, `motion_check_axes` and `motion_shortest_times`: one loop over the joints more, or none, `motion_plan_joints`: five, two of them in `settle`, `motion_moves_duration`: one, `motion_joints_controller_…`: at most two; a reason: one over the 96 bytes of its text |

**A solve** is one run of the solver for one displacement or change of speed. `plan` needs one, but next to a jump of the least
time up to three: for the move, for the number at which the direct motion ends, and for the word below it.

By the same reading a refused input costs no more than an accepted one: a refusal is either a check before any
search or the outcome of searches that ran their ordinary course, and the counts above are over both. Null
pointers and bad codes return at once.

The search for a common duration, in `fixed_duration_general` and `moving_axes_general`, has known bounds on its own recursions: at most 429 halvings of a limit, and for `n` joints at
most `16 n` moves of the duration, each a search of at most 12 tests from a guess and a bisection of at most 63 steps. For a group in which the limits of some joint differ between the directions (`together`) the bisection has 63 steps too, but the number of moves of the duration has no proved bound: only that every move goes forward, so that the search ends.

### The paths

Read from the code:

- `plan` asks one planner in floating point ([`fast`](../rattle/fast/src/lib.rt), called by `motion::checked`), whose work has no proved bound: one to three times for a request, each with at most one more try
  under raised limits, and once more in finer units where a motion of less than 1 s has no answer. Velocity control without a jerk limit runs no loop and allocates nothing. Limits per
  direction go to a solver of their own, and a limit of 0 to a formula.
- Where the limits [may be raised](../spec/motion.md#promise-a-start-next-to-a-jump), a group that the exact solvers plan is solved at most once more, under raised limits: at most two
  solves in all (**proved**: `few` of `solves`). Before the second solve a search for a common time (`too_late`) runs once, and if the group cannot arrive early enough for that solve
  to count, there is only the first. From rest or to rest it is one solve.
- Next to a jump of the least time the solvers of these rows, `velocity_state` and `position_jerk_general`, solve up to three times (`nearby` in each `src/check.rt`): for the move,
  for the number at which the direct motion ends, and for the word below it. So the searches of a solve count up to three times.
- `sample` of a motion without a jerk limit first takes [pairs of floats](math.md#decide-exactly-round-once), if its scale
  `j` is 1, the time is from 0 to `2¹⁰⁰` and not −0.0, and none of `p0`, `v0`, `a0`, `pf`, `vf`, `af`, `lim`, `w0`, `w1` and `w2`
  is beyond `2¹⁰⁰` in size; `w3` and `w4`, which these motions do not use, are not looked at. That is a fixed number of
  float operations, in one pass or two, with no loop and no search. Where they tell the state, that is all.
- With a jerk limit it takes the pairs first too, if `j` is from `2⁻⁶⁰` to `2⁶⁰`, the time is from 0 to `2⁶⁰` and not −0.0, and
  none of the other words but `lim` is beyond `2⁶⁰` in size: one pass or two, each a loop of 7 with no search.
- A sample of a joint of a group that moves, without a way back, takes them first too, for [the words and times named there](math.md#decide-exactly-round-once):
  one pass or two, each with at most two walks over at most 9 phases, with no search.
- Otherwise, `sample` runs a loop of 7 and three searches on enclosures. Only when an enclosure comparison cannot tell does
  it run the exact path: about 100 exact operations and three exact searches, on numbers in buffers of 340
  limbs. It calls nothing that allocates.
- `sample_cycle` does not take the pairs of floats. It starts with the time `k·δ` as an enclosure of the exact product, then the
  walk and three searches on enclosures (`near::state_at`), and the exact path only where a comparison cannot
  tell. Its searches count their words: at most 600 in a call, proved.
- `ended` asks the enclosures first too (`near::ended`: seven phase lengths, two products, one comparison), and
  adds the seven exact phase lengths only where that comparison cannot tell. No search, nothing that allocates.
- `duration` asks the enclosures first as well (`near::lasts`: seven phase lengths and one search), and adds
  seven exact phase lengths and **one** exact search, of at most 100 words, in buffers, only where they cannot
  tell.
- The controller's `update`, when it follows, first takes [pairs of floats](math.md#decide-exactly-round-once) for the state, the end and the jerk
  together, on a motion without a way back whose cycle time has not changed. That is one walk in one pass or two, as for a sample, with no search. Where they do not
  tell all three, it runs `sample`, `ended` and `jerk` of `outside_joints::clock`. So **a control cycle that
  follows runs at most six searches of at most 100 words each, or nine for a motion planned with a timing, in buffers of 340 limbs, and calls
  nothing that allocates**, in [a proved number of steps](../spec/motion.md#promise-the-work-is-bounded). With a timing it is at most eight without a way back: six for the state and two that round the jerk, half of them on enclosures and the other half only where those cannot tell. A motion with a way back in whole cycles can also need its end rounded up, one search in each of `sample`, `ended` and `jerk`. That runs only where the enclosures do not tell the time, and then the main part is read on exact numbers alone: seven searches, or on the way back itself, whose state asks the enclosures and whose jerk has no search, nine. `control::follow_counted` returns
  the words of the state's searches and the length of its longest result; it does not count the words of the searches for the jerk and for the end, only their steps, in the number of steps of the whole cycle. When it plans, it runs `plan`
  first, which is not covered.
- `stop` runs `brake`: float code with loops of 16 and 4, and exact arithmetic of fixed shape on narrow
  conditions. When `brake` refuses the state, it runs the solver of `plan` for velocity control: velocity without a jerk limit, position
  from no acceleration, velocity_state from any other. Only the last one searches.
- `plan_axes` is linear in the number of joints. Along a straight line it
  runs three searches whose every probe is a loop over the joints.
- `plan_joints` plans every joint alone and then the group with `plan_axes`, or with `group_motion` if it moves or has a setting: the searches of [`durations`](../rattle/durations/), which end after a stated number of steps. Its own loops are over the joints, and one is
  over all pairs of them.
- With a joint that starts outside its limits `plan_joints` first asks as before, then finds each way back, and then the common time by the rounds of `durations::late`. That they end is proved. That there are at most `17 n + 1` for `n` joints is [an argument](math.md#at-least-so-long-and-whole-cycles), not proved.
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
Nothing is allocated, and every limb loop is bounded by the capacity.

**The limb numbers of `ramps` on the heap** (used by the moving-state solvers, `multi_axis` and the one search
of `motion::plan`): a sign, limbs, and two limb exponents. A product costs `|x|·|y|` limb steps and is `|x| + |y|` long; a sum costs and is as long as the longer
operand plus the gap between the two units. Each operation allocates one or two vectors, each with its final
capacity, so no `push` allocates again. `copy`, `tidy`, `add_at` and `sub_high` copy their operand limb by limb
through `cloned`. **Every probe of every exact search allocates.**

The value of a number of the heap carries its **window** in the contracts: the number of whole limbs that it reaches to
either side of the point. A number has at most twice as many limbs as its window. A binary64 word has a window of at
most 17, a product at most the sum of the windows, a sum at most the larger one and one more (the clauses `limbs` in
`ramps/src/nat.rt`). The size `e`, which bounds the two exponents, adds up in sums too and reaches `2^51` in `motion`,
so it gives no useful length. The sum of the phase lengths that `replan` and the planners for several joints compare has a window of at most 43. The numbers of `velocity_state` and of
the solve in `ramps` have their windows in the contracts. For the other solvers and for `plan` the lengths are believed, from the degree `k` of each expression: about `33 k + 2` limbs, and about 18 for each
degree for inputs that `plan` accepts.

The exact path of `motion`'s sampling does not use these numbers: it computes in buffers (above), where a number states how far
it reaches below and above the point. The state at a time reaches at most 34 and 52 limbs (the acceleration), 69 and 104
(the speed) and 103 and 156 (the position), and each exact search requires at most 34 and 35 for the divisor. So an exact probe
multiplies a number of at most 2 limbs by one of at most 69 and compares the product with one of at most 260 (a magnitude: one limb more is proved for it than for the 259 of the position). The numbers of a motion that a joint shares with a group are times the weight of two rows and a scale, and reach at most 137 below and 199 above: 336 limbs. That the limb
loops run over the lengths of their operands is read from their ranges and measures. One does not: `fill` runs over the gap
between the units of the two operands. The length of the sum bounds that too. The operations count these steps (the clauses `steps`),
and so do the search and the solve of `ramps`, `velocity_state`, `stop` and a cycle that follows, each with a limit. The other solvers for moving states have none yet.

**The older numbers** of `brake`, `position` and `position_jerk`: two vectors of 32-bit words and a bit
exponent, written as recursions. Leading zeros are kept, so the lengths depend on the shape of the expression and
on the exponents, hardly on the values, and every sum is longer by the other operand's exponent over 32. For one
comparison of `brake/src/quick.rt` this was added up: a recursion 471 deep. In `brake` and `position` the contracts give the lengths (the clauses `length`), at most 679 words; in `position_jerk` none does. These
functions run only on narrow conditions (near `7000 s`, near the capacity of a move).

**The enclosures** have fixed size: no loop, no allocation. Only the one of a number of the heap is made limb by limb (`whole` in `ramps/src/nat.rt`).

## The work of the exact numbers in a stop

The exact numbers count their work in a parameter `work`, on which no answer depends. In `brake` ([`src/nat.rt`](../rattle/brake/src/nat.rt)) and `position`
([`src/nat.rt`](../rattle/position/src/nat.rt)) **a step is one call of one of their four recursions** (`add_mul`, `mul`,
`le`, `shift`): it takes at most one 32-bit word of each operand, does at most one multiply-add or compare, and writes at most one word.
In `ramps` ([`src/nat.rt`](../rattle/ramps/src/nat.rt), [`src/fixed.rt`](../rattle/ramps/src/fixed.rt)) a step is one pass of a loop, which
takes at most one 64-bit limb of each operand, and one more for each operation, also for one without a loop, such as a sign that is turned.
The check of a number against its limits is one step, and so is each limb of a number that is turned into an enclosure. In `brake` and `position` a constant
and a turned sign are one step too, and so is each ramp that `careful` of `brake` tries, at most 20. Each word that a search tries costs one step more, except in `longest` of `velocity_state`,
which shortens a last ramp under limits per direction and counts only the operations of each probe.

| Clause | What it says |
|---|---|
| `steps` of `add_mul`, `le` and `shift` | the **exact** number of steps, from the lengths of the operands: the longer length plus 1, and for a shift by `k` bits the length plus `k / 32 + 2` |
| `steps` and `least` of `mul` | at most `1 + a (a + b + 2)` steps for `a` and `b` words, and at least `a + 1` |
| `size`, `length` of every operation | how long the result is at most |
| `steps` of each comparison | at most 50,895 for the headroom, 132,548 for the 7000 s, 1,605,461 for the phases of a stop, 67,994 for `exact_fits` of `position` |
| `steps` of `brake::motion::stop_counted` | at most **1,788,924** in a call |
| `steps` of `limit_counted`, `within_counted`, `inside_counted` of `ramps::input` | at most 95 to check that a limit is in the range, 154 that a number is within a limit, 1 that it is within two |
| `steps` of `position::motion::between`, `fastest` and `fits` | at most 67,994: one comparison. A stop asks `between` |
| `steps` and `least` of the operations of `ramps` | at most a formula in the lengths of the operands, such as `4 a b + 6 (a + b) + 1` for a product on the heap; at least 1 |
| `work` of `ramps::motion::search`, `solve_counted` | at most `7396 n + 1` for `n` words tried, and 1,382,340 in a solve, for numbers of the lengths that a change of speed has |
| `work` of `velocity_state::check::fastest_counted` | at most **4,241,982**: the checks of the input, up to three solves and the checks next to a jump of the least time |
| `single` of the same | at most 279 words and **1,395,792** steps if the target has no acceleration: one solve |
| `work` of `velocity_state::check::between_counted` | at most **4,241,172** for an exact change of at most 18 limbs, as the difference of two binary64 numbers has; nothing is stated for a longer one |
| `work` and `single` of `velocity_state::check::fastest_directional_counted` | at most **4,527,183**; at most 342 words and 1,490,859 steps if the target has no acceleration |
| `searchless` of `motion::stop::stop_counted` | at most 1,857,203 in a stop without a search: 95 to check the speed limit, `brake`'s 1,788,924, 190 to see that no limit is infinite or zero, and `position`'s 67,994 |
| `work` of the same | at most **3,186,081**: in place of `position`'s, 1,080 to check the acceleration limit and the state against it, and `velocity_state`'s 1,395,792, since only one of the two runs |
| `tries` of `between_counted` and `stop_counted` | 2 words or more with every answer that needed a search. Without it a body that adds nothing to the counters would meet the contract ([`silent`](../tests/attacks/velocity_state/src/counts.rt), [`uncounted`](../tests/attacks/stop/src/other.rt)) |
| `onward`, `grows` | no counter goes down. `tries` speaks only of an answer, so without them a body could set the counter to 0 before a refusal ([`forgets`](../tests/attacks/velocity_state/src/counts.rt)) |

The proofs ([brake](../rattle/brake/proofs/Work.antt), [position](../rattle/position/proofs/Work.antt), [ramps](../rattle/ramps/proofs/Steps.antt), [velocity_state](../rattle/velocity_state/proofs/Steps.antt)) go from
operation to operation with one lemma for a sum, one for a product and one for a comparison. They use the lengths only.

**The enclosures before a solve.** `velocity_state` tries a solve on enclosures before the one on exact numbers. `work` counts one step for each limb of the change that is turned into an enclosure and one more, at most 37,
and one for each word that the enclosures try, at most 279, whether they answer or not. In each solve `tried` counts the words of the path that answers. So the words of enclosures that did not tell, at most 279 in a solve, are steps and not in
`tried`: both paths together try at most 558 words in a solve. The limits on the steps above hold for both together, and the numbers of words above and below are those of `tried`.

**The words that `tried` counts in a stop: none, at most 279, or at most 837.** `Counted` in [`specs/Stop.antt`](../rattle/motion/specs/Stop.antt) names the stops that run no search, under limits that are equal in both directions: from every state within the limits, from
every state without acceleration, and without a jerk limit. Another stop under such limits is one solve of three searches with at most 93 probes each. With an infinite or a zero acceleration limit, or a zero jerk limit, it is one call of
`rattle/unlimited`, whose bound is that of three solves. A stop ends without acceleration, where the least time has no jump, so `velocity_state` needs no second and third solve there; a change of speed in general can take all three.

**With limits per direction** `longest` of [`velocity_state`](../rattle/velocity_state/src/check.rt) adds at most 63 probes to each solve, by halving, where the last ramp would end past the smaller of the two limits. So `tried` grows by at
most `279 + 63 = 342` in a solve, and by at most `3 · 342 = 1026` in `fastest_directional_counted`. With equal limits that search does not run (`plain`).

**Without a limit on the steps:** a stop with an infinite or a zero acceleration limit, or a zero jerk limit. `rattle/unlimited` counts the words that its search tries and not the work of its exact numbers. So the clauses `single`, `work`, `searchless`, `counted` and `tries` ask for `Ordinary`
limits; an infinite speed limit and an infinite jerk limit are among those. `Ordinary` limits are equal in both directions, so a stop under limits per direction has no number either. A stop of several joints is one stop for each: no clause gives their sum.

**What is read from the code and not proved:** that each operation passes its whole counter on. The limits of a call are upper bounds, and a body that loses only a part of its count meets them ([`undercounted`](../tests/attacks/stop/src/other.rt)).
In `brake` and `position` one that always reports 0 does ([brake](../tests/attacks/brake/src/wrong.rt), [position](../tests/attacks/position/src/wrong.rt)). [Tests](../tests/attacks/stop/src/other.rt) guard it with exact numbers of steps for stops, cycles and questions for the end.

**What a step leaves out**, on purpose. All of it is a constant for each operation or each call, or is bounded by the steps:

- float code, tests on words and the arithmetic of the enclosures inside one phase or one word tried: straight-line code;
- the passes of the outer loop of a product in `ramps` (`mul` in [`limbs.rt`](../rattle/ramps/src/limbs.rt) and [`fixed_limbs.rt`](../rattle/ramps/src/fixed_limbs.rt)). Each holds at least one counted pass of an inner loop, so they are fewer
  than the steps;
- **the copies of buffers in a cycle.** Making a buffer costs one copy of its 2,760 bytes, 345 words, whatever it holds. A cycle on exact numbers makes at most 50, about
  17,000 words, more than the steps of the longest sample tested. Where the enclosures decide the state and the end, 12 are left, for the jerk. A motion with a timing takes about 100 on exact numbers, and none where the enclosures decide. These numbers are counted in the source, one for each `blank()`;
- the copies of a vector that grows, in a stop: the numbers of `brake`, `position` and `ramps::nat` are on the heap and grow by `push`. The calls of the allocator are not counted;
- `rotate_left` of the standard library, which drops the low zero limbs of a number in a buffer. It is counted as one step for each limb of the number, which is an assumption:
  the contract of the library does not say how much it does.

The bounds are far above what occurs, because they take the longest number of every word and count leading zeros. Most stops count only
the check of the speed limit: one step.

## A following cycle

The searches of `motion` count by the rule and the lemmas of `ramps`. What is proved:

| Function | Clause | It says |
|---|---|---|
| `motion::sample::search` (exact numbers), `motion::near::below` (enclosures), `motion::plan::search` (the heap numbers of `plan`) | `count` | the number returned is the number of brackets on the way to the word returned |
| `motion::near::below` | `stopped` | where an enclosure cannot tell, the search ends without a word, and the number returned is that of **some** word inside the bracket. Which word it is, no clause says |
| the three | `most` | that is **at most 100** |
| `motion::cycles::sample_cycle_counted` | `most` | the words that all its searches tried are **at most 600** |
| the same | `limbs` | its longest exact result has **at most 259** limbs of 64 bits |
| the same | `steps` | its work is **at most 1,110,000** steps |
| the same | `least`, `passes` | a step or more for each word reported, and with an answer 7 more |
| `shared_motion::sample::sample_cycle_counted` | `most`, `limbs`, `steps` | **600** words, **336** limbs and **2,433,185** steps at most |
| `controller::control::follow_counted` | `most`, `limbs`, `steps` | the same numbers for the state of an `update` that follows, whose whole work, jerk included, is **at most 1,168,340** steps, or **2,675,671** for a motion planned with a timing, and 93,000 more with a way back |

`sample_cycle` is the same private function as `sample_cycle_counted` with the three numbers dropped, and the
`update` of the controller runs the same `follow` as `follow_counted` and drops them too.

**Where the 600 comes from.** A cycle asks the enclosures first (`near::state_at`: the time `count · cycle` as an
enclosure of the exact product, the seven phases, three searches, which all run). Only where an enclosure
comparison cannot tell does it compute on exact numbers: the walk through the phases and three more searches. Six
searches of at most 100 words. `ended` runs no search on either path, but for the end of a motion with a way back in whole cycles, nor does the jerk of a motion planned without a timing.

**A motion planned with a timing is a shared one**, as in a group (`shared_motion`). It has enclosures too (`near::state`, `near::jerk`), also after a way back: a cycle walks the at most nine phases
of one or two rows on them and runs three searches for the state and one for the jerk, whose words `follow_counted` does not count. Where they cannot tell, it does the same on exact numbers.

**Every exact number of the cycle is in a buffer of 340 limbs** (`ramps::buffer`, `ramps::fixed`), and an operation writes its result into a number that the caller lends, because
a number that is returned is copied. Each operation requires that its result fits; the proofs of `motion` show that for every
trajectory of finite words, the ones that `sample` accepts, so nothing is refused for its length and nothing aborts.

### The work of a following cycle

The steps are those of [a stop](#the-work-of-the-exact-numbers-in-a-stop), counted by the operations of `ramps::fixed`. The enclosures have no loop
inside an operation: a cycle adds one step for each word that they try and one for each of the seven phases, for the state and again for the question whether the motion has ended. With a timing it adds 18 for the phases of two rows, for the state and for the jerk, and 5 for the question, which has no loop on enclosures: an operation on them is no step.
A cycle has three parts, in [`rattle/joint_modes/src/clock.rt`](../rattle/joint_modes/src/clock.rt):

| Part | Steps at most, a motion of its own | With a timing |
|---|---:|---:|
| the time, on exact numbers: `count · cycle`, or 128 bits of the clock after a change of the cycle time | 180 | 425, with the choice of the end |
| the state (`read` and the time; `sample` of the clock) | 1,102,419; the clause says 1,110,000 | 2,433,354 |
| whether the motion has ended (`ended`) | 28,193 | 530 |
| the jerk, its rounding included (`jerk`) | 30,147 | 241,787 |
| **the cycle (`follow_counted`)** | **1,168,340** | **2,675,671** |
| the same for a motion with a way back: 31,000 more for each of the last three parts | 1,261,340 | 2,768,671 |

Which of them applies is `steps-of` in [`rattle/controller/specs/Lib.antt`](../rattle/controller/specs/Lib.antt). A motion with a way back is
followed by [`rattle/outside_joints/src/clock.rt`](../rattle/outside_joints/src/clock.rt), which asks each time whether the main part has begun. For a motion with a timing the enclosures are asked first. On exact numbers it takes at most 29,300 steps, nearly all of them one search
for the end of the whole rounded up, which only a motion in whole cycles needs. The rest up to 31,000 is for the times of the main part, which can be one limb longer.

The limits come from the lengths of the numbers alone and hold for every trajectory of finite words. In [the test](#the-allocator-counted) a
following cycle took at most 2,091 steps, or 4,765 with a timing, and a sample of arbitrary words at most 6,449, or 7,779 for a shared motion. A stop took at most
2,549 there, and 23,438 in the test of its counts.

### What these clauses do not say

- `most`, `limbs` and `steps` say "at most". A `sample_cycle_counted` that reports 0 words, a length
  of 0 and 7 steps meets the clauses, and so does an exact path that leaves out the words of one search, or a search on enclosures that reports 1 wherever it stops without a word: the three are kept as **accepted** trials in
  [`tests/refused/cycle_refused.sh`](../tests/refused/cycle_refused.sh). Only the number of a search that returns a word is
  bound from both sides.
- That the cycle's number of words is the sum of the searches for its state is read from
  the bodies of `cycles::read`, `near::given` and the two `toward`, and for a shared motion of `shared_motion::sample::read`, `near::state` and the two `toward`.
- The length that a cycle reports is that of the longest of its three results, not of the numbers on the way
  to them: those are bound by the buffer. It is 0 where the enclosures answered, and also
  where exact numbers decided and all three results are 0.
- **No theorem says that the cycle does not call the allocator.** Rattle's logic cannot state it. It is read
  from the sources, which have no vector on the way of a cycle, and tested.

## The allocator, counted

[`tests/programs/cycle_cost`](../tests/programs/cycle_cost/src/main.rt) is a test program with its own allocator, which counts
every request and passes it on. It runs the functions below on the cases that
[`tests/checks/check_cycle_cost.py`](../tests/checks/check_cycle_cost.py) writes: the cases of the library's own checks,
small moves under limits near `1e9`, changes down to `5e-324`, trajectories of arbitrary finite words that
`plan` never returned, and every motion stopped within its first cycles. The checker fails on **any request** in a row that has to be free of them, and also when a
row is missing, when a counter is stuck, when a cycle reports more than its proved limit, or when no counted cycle ran on exact numbers, which are the rare case.

Result (2026-12-27; 6,792 cases, 40,689 rows; natively on x86-64):

| Part | Cases | Calls | Requests for memory | Counted cycles that reported an exact number |
|---|---:|---:|---:|---:|
| `update` that follows | 2,818 | 200,598 | **0** | 1,367 |
| `update` that follows after a protective stop | 1,906 | 71,480 | **0** | 734 |
| a cycle of the loop for several joints that follows, three joints, each on its own motion | 2,818 | 200,598 | **0** | not reported |
| the same, three joints that are to arrive together | 2,818 | 199,159 | **0** | 914 |
| a sample of a shared motion of arbitrary words | 1,081 | 5,405 | **0** | 450 |
| a cycle of a motion with a way back, planned in whole cycles, at its end and with a jerk past the largest number | 2 | 10 | **0** | 5 |
| `sample_cycle` | 1,654 | 77,240 | **0** | 340 |
| `ended`, and the same number of `sample` | 1,654 | 77,240 | **0** | not reported |
| `jerk` | 1,654 | 77,240 | **0** | every call: it has no enclosures |
| `duration` | 1,654 | 3,254 | **0** | not reported |
| `protective_stop` (reported, not required) | 2,614 | 5,158 | 150,665, at most 1,707 in a call | |
| `plan` (reported, not required) | 255 | 1,275 | 108,880, at most 211 in a call | |

The same test limits how often the [way back into the limits](math.md#decide-exactly-round-once) needs exact numbers (the part `way`): in 1 of 1000 of its steps at
most, on 3,000 random starts, 1,000 round ones, 1,000 a hair past a limit and 1,000 at positions up to `1e15`. `back_counted` counts them in the call itself. It was 20 of 26,784 on
2026-12-29: 18 at far positions and 2 from round numbers.

Loops with a minimum duration, in whole cycles, and after a change of the cycle time are among the cases as well, with 0 requests too. One line that asks for memory, put into the exact path of a cycle in a trial, made the test fail.

**What asks for memory, by design**: `plan`, `stop` and `protective_stop`, `replan`, the planners for
several joints, the cycle of a loop that plans, `shortest_times`, and the questions
of `queries`, whose legs are handed out in vectors.

## What has no proved bound

- **Searches without a count.** A search for which no number is given above has its termination measure only, which is the
  width of its bracket.
- **Numbers on the heap.** The solver crates and `motion::plan` compute with the vectors of `ramps::nat`. Each operation bounds
  the length of its result (`limbs`), but the solvers do not carry that bound to their searches. The allocator's work is no step,
  and a refusal by it aborts. `sample`, `duration`, `sample_cycle`, `ended` and an `update` that follows do not use it.
- **The older exact numbers** of `position` and `position_jerk`: their lengths and depths follow from sizes that their users do
  not state, and a recursion uses a frame for each word. The exact conditions of a stop use such numbers, with a proved number of
  steps.
- **Several joints.** `plan_axes` and the solvers for several joints are linear in a length that only `ffi` bounds, and no one
  number is given for a cycle of the loop for several joints.
- **Stops.** The numbers are those of `stop_counted`, the first attempt of a stop. With a jerk limit, from an acceleration outside its limit, the call then looks for a way back, and that has no number of steps, whether it finds one or not. With an infinite or a zero
  acceleration limit, a zero jerk limit, or limits per direction, only the words that it tries have a proved limit, 837, and the steps that it counts have none.
- **Time.** No bound in seconds is given.

Open work is in [the issue on the work of a call](https://github.com/allwinlucious/verified-trajectories/issues/161).

## Checking

    docker compose run --rm py python -m unittest discover -s tests/unit -p 'test_search_probes.py'
    docker compose run --rm py python -m unittest discover -s tests/unit -p 'test_loop_inventory.py'
    docker compose run --rm py python -m unittest discover -s tests/unit -p 'test_repeat_checker.py'
    docker compose run --rm py python tests/checks/search_probes.py            # the worst cases of the model
    docker compose run --rm py python tests/checks/loops.py compare            # the sources against the table above; fails on a difference
    docker compose run --rm rattle python3 tests/checks/check_repeat.py        # needs build/libmotion.so
    docker compose run --rm py python -m unittest discover -s tests/unit -p 'test_cycle_cost_checker.py'
    docker compose run --rm py python -m unittest discover -s tests/unit -p 'test_answers_digest.py'

The cost of a cycle (requests to the allocator, words tried, lengths, times):

    docker compose run --rm rattle tests/programs/build.sh               # builds build/cycle_cost_cli
    docker compose run --rm -T py python tests/checks/check_cycle_cost.py cases > build/cycle_cases.txt
    docker compose run --rm -T rattle sh -c 'build/cycle_cost_cli < build/cycle_cases.txt' > build/cycle_rows.txt
    docker compose run --rm py python tests/checks/check_cycle_cost.py check build/cycle_cases.txt build/cycle_rows.txt

Times of the cycle calls of the C library, natively on x86-64 Linux (`RUNS` passes; a call counts at its fastest):

    g++ -std=c++17 -O2 -Iinclude tools/cycle_speed.cpp -Lbuild -lmotion -o build/cycle_speed
    LD_LIBRARY_PATH=build build/cycle_speed 5 < build/cycle_cases.txt

The answers of two builds of the library, bit for bit:

    MOTION_LIBRARY=build/before.so docker compose run --rm -T -e MOTION_LIBRARY rattle python3 tests/checks/answers_digest.py write > build/before.txt
    MOTION_LIBRARY=build/libmotion.so docker compose run --rm -T -e MOTION_LIBRARY rattle python3 tests/checks/answers_digest.py write > build/after.txt
    docker compose run --rm py python tests/checks/answers_digest.py compare build/before.txt build/after.txt

The proofs of the two theorems of `velocity`: `bazel build //velocity` in `rattle/`, as for every crate
([reproduce.md](reproduce.md)).
`tests/refused/cycle_refused.sh` keeps wrong programs that the contracts of a following cycle in `motion`, of the search of
`ramps`, of `velocity` and of the searches of `fixed_duration_state` refuse. It changes a copy of `rattle/` in `build/refused/`, not the sources that are checked out.
