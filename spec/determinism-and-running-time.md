# Spec: the same bits again, and a limit on the steps of a call

A control loop calls the library once per cycle. It needs two things that no contract stated so far:

1. **Deterministic.** A call gives the same bits whenever it is made again with the same bits.
2. **Bounded.** A call ends within a number of steps that is known before it is made.

This file states both, says what is proved of each today, what is assumed and what is only tested. Both are
required to be proved for the whole library in the end. Today the first is proved for seven solver crates (`velocity`, `position`, `scurve`,
`position_jerk`, `brake`, `recovery`, `multi_axis`), for `sample`, `duration` and `sample_cycle`, for an `update` that follows its
motion, and for `stop` and `protective_stop` of one joint from every state ([why](#stops)). Of the second, the number of probes is proved for the searches of
`recovery`, `multi_axis` and `ramps`, and for all those calls of the library. No clause counts the work inside a probe. The length of the numbers in it
is bounded for `sample`, `duration`, `sample_cycle` and the `update` that follows its motion, but not for a stop. The pattern for both is
[`rattle/determinism_and_steps`](../rattle/determinism_and_steps/NOTES.md); the
table of every loop and the order of the remaining work are in
[docs/determinism-and-running-time.md](../docs/determinism-and-running-time.md).

The functions meant are the public ones of the library ([library-and-online-loop.md](library-and-online-loop.md)):
`plan`, `replan`, `sample`, `duration`, `jerk`, `check`, `stop`, `plan_axes`, `check_axes`, `shortest_times`, `plan_joints`, `move_sample`, `move_duration`, the
controller's `controller`, `update`, `protective_stop` and `release`, the loop for several joints'
`several.controller`, `several.update`, `several.protective_stop` and `several.release` ([many-axes-loop.md](many-axes-loop.md)), and the twenty-one C functions `motion_…` that wrap them.

## Deterministic

### The statement

> For each function above: two calls of **the same binary** with **the same input bits** and **the same stored
> state bits**, made under the floating-point settings below, return the same bits. That holds on any thread, in
> any order, and whatever other calls of the library run before, between or at the same time.

- *Input bits* are the bytes of every argument and of everything an argument points to. Two NaNs with different
  payloads, or `0.0` and `-0.0`, are different inputs.
- *Stored state* is the memory a caller hands back: the `Controller` for the controller's functions, the
  `Trajectory` for `sample` and `duration`. The library keeps nothing else between calls. Its only static is the
  allocator of `ffi`, and the statement includes that no result depends on what the allocator holds or on the
  addresses it gives out.
- *The bits returned* are the result code, every byte the call writes, and the bytes it is promised to leave alone
  (on an error the output is unchanged).
- *The same binary* means the same bytes of `libmotion.so`, or of a program built from the crates. **Nothing is
  promised across versions**: a new build may round a guess differently and return a different motion that meets
  the same contract. Nor across processors, beyond what is proved below.

This replaces the unproved guarantee 8 of [library-and-online-loop.md](library-and-online-loop.md).

### It does not come for free

In Rattle's logic a function of the program is not a function of mathematics. From the documents of the pinned
version (commit `3237c14`): "A function means a tree. Its nodes are choices, operations and calls", and "The machine
picks addresses, so a proof has to cover every placement". A contract is a statement about every run: `ensures Q`
says that whatever a run returns satisfies `Q`. Nothing in it says that two runs return the same value. A contract
`ensures { lo < result }` is met by a program that returns a different number every time.

So determinism is a theorem only where a contract **allows one result only**. Three kinds of contract do:

| Kind | Example | Why two runs agree |
|---|---|---|
| The result is given: `result ≡ specs.f arguments` | `halt`, `release`, `same`, the count of the pattern's search | `f` is a function of AnTT |
| The result is described, and one value fits | `velocity::motion::plan` (`a ≡ a_star`, `t ≡ fast_time`, an error exactly when the time is over the horizon); `sample` (each word is the exact state rounded toward zero) | a lemma that two values that fit are equal |
| Neither | every contract with an allowance: "ends within `τ` of the target", "at most `ε` longer than the fastest" | they need not: the contract does not say so |

What the choices of a run are, in the pinned version, and what each means here:

| Choice | Where it is in the semantics | What it means for the statement |
|---|---|---|
| Addresses of allocations and of the stack | "The machine picks addresses" | A proof covers every placement, so a single-valued contract holds for all of them. |
| The schedule of threads | "One machine interleaves the threads' trees"; a verdict holds "for any input and any thread schedule" | Same: a contract holds on every schedule. The library shares no memory between calls except the allocator. |
| The bits of a NaN | `Floats.antt`: "Processors agree on every result except which NaN they give." Strict arithmetic has no NaN result at all; the `maybe_nan` operations give "a NaN with no bits", and bits are chosen "only by `any_nan` arithmetic, by `choose_bits`, and when that NaN becomes bytes" | A result that is a number is fixed; a result that is a NaN has free bits. Which arithmetic is strict depends on the dialect of the file (below). In the pattern equal bits follow from `Planned`, which fixes them. |
| Running out of stack or memory | A proved program "can still abort by running out of a resource", and "the backend's theorem allows a stack overflow at any call" | Outside the statement: a call that is killed returns nothing. The statement is about calls that return. |
| What a foreign call or the system returns | the model of system calls | The crates make none, except the allocator's requests for memory. |

Operations that are **not** choices in either dialect: comparisons, `abs`, `max`; casts between integers;
`to_bits` and `from_bits` of a number; wrapping and carrying integer arithmetic. The model of a float is its bits
("A float is owned as any scalar is. Its model is its bits, so it determines the number", and
`to_bits (of_bits n) ≡ n` is a lemma of the library), so a float that is given as a value is given as bits. The
crates take no result from an address.

**Float arithmetic depends on the dialect of the file** (read in the pinned compiler and library, commit `3237c14`):

| | `#![dialect(Rattle)]` | `#![dialect(Rust)]` |
|---|---|---|
| `+`, `-`, `*`, `/` on `f64` | strict: the result is the IEEE result, and that it is not a NaN is a proof obligation at each use. No choice | done on `MaybeNan`, and then the bits are chosen (`LangItem::ChooseBits`, `compiler/elaborate/src/emit/arithmetic.rt`: "Never: it works on `MaybeNan`, and then chooses the bits"). **A choice at every operation whose result is a NaN** |
| `sqrt` | `requires { NotNan (sqrt self) }`, `ensures { result ≡ specs.f64.sqrt self }` (`library/core/src/num.rt`). No choice. 8 uses: `brake/src/motion.rt`, `position/src/motion.rt`, `scurve/src/motion.rt`, `position_jerk/src/candidate.rt` | the `rust_f64` method: `forget_nan_bits result ≡ specs.f64.sqrt self`, the square root up to the bits of a NaN. 19 uses, all in the `guess.rt` files and `brake/src/quick.rt` |
| `mul_add` (one method for both) | `forget_nan_bits result ≡ …`, and the clause `number`: equal to the fused result when that is not a NaN. 5 uses | the same. 29 uses |
| `cbrt_nearest` (one use, `position_jerk/src/candidate.rt`) | `Nearest64 (cbrt self) result`, which for an operand that is a number says that the result rounds the cube root. One float does: `Rounds-unique` is a lemma of the pinned Rattle (`logic/floats/src/Proofs/Rounds.antt`). For a NaN operand it says only that the result is a NaN. The operand here is the result of strict arithmetic, so it is a number | not used |

The files in the Rust dialect that compute with floats are the six `guess.rt` (`ramps`, `motion`, `brake`,
`multi_axis`, `position_jerk_state`, `position_jerk_general`) and
`brake/src/quick.rt`. `ffi/src/*.rt` is in the Rust dialect too but only passes floats on. **None of the guess
files has a range proof**, so nothing shows that their operations give numbers: a not-a-number can arise in
them (an overflow times zero, an infinity minus an infinity), and its bits are then free. `brake/src/quick.rt`
is written for this: "No float operation here leaves a goal: a NaN fails every test", and a comparison with a
NaN is false whatever its bits.

So the float code falls into two groups for this statement:

- **Strict code** (every closed form, every check, `velocity`, `scurve`, `position`, `position_jerk`, `brake`
  outside `quick.rt`): each operation is a function of its operands in the logic. What is missing is only a
  clause that says so about the result, where the contract has an allowance.
- **Guesses** (and `quick.rt`): their values are not functions of their arguments in the logic. A proof of equal
  bits must therefore show that **a guess does not reach the result**, not that the guess is the same. That holds
  wherever the search that takes the guess has a contract with one answer; see "What has to be added".
  `quick.rt` returns the floats it computes. Those have passed its tests, so they are numbers, and an
  operation of the Rust dialect whose result is a number gives the IEEE result (its contract fixes the result
  up to `forget_nan_bits`, which changes a NaN only); a proof of equal bits has to carry that argument through
  each operation.

### What is proved

**In the pattern package**, by `bazel build //determinism_and_steps` (no axiom, no unproved module):

- `repeat::plan_twice` calls `velocity::motion::plan` twice with the same four numbers and returns both answers.
  Its contract has three clauses, proved for all inputs that `plan` accepts from `plan`'s public contract alone:
  `each`: the first answer meets `Planned`, the clause of `plan`; `only`: every result that meets `Planned` for
  these inputs equals it; `same`: the second answer equals the first. `only` is the statement that matters: **the
  contract of `plan` admits one result per input**, as values of `Result<Profile, Error>`, which are their bits.
- `repeat::too_long_twice`: the same three clauses for `velocity::motion::too_long`.
- `counted::pick`: its two results are given as functions of its arguments (`specs.probe`, `specs.stride`).
- `counted::search`: its count is given as a function of its arguments and of the word it returns
  (`specs.probes`).

What these do and do not say. `only` and `each` are about any program that meets `plan`'s contract: on every run,
on every thread, with any placement of memory, `plan` returns that one value. They do not mention time or another
process; see "What is assumed". **The clauses are about what is returned, not about what the body does**: a body
that calls `plan` once and returns the answer twice meets all three. That two calls are made is read from the
body of `plan_twice`, not from its contract.

**For the library**, crate by crate. "Proved" means a clause in the crate's public contract that names one result, or
a lemma that the contract admits one. The other rows are read by hand from the contracts as merged on
2026-12-24, not checked by machine:

| Function | Its contract | One result only? |
|---|---|---|
| `halt`, `release`, `same`, `is_position`, `is_unlimited`, `follows` | `result ≡ specs.…` | yes, already a theorem |
| all of `velocity::motion`: `fastest`, `with_duration`, `run_case`, `plan`, `too_long` | `exact`: `result ≡ specs.…` | yes, **proved** (2026-12-24). Before, `with_duration` had two admitted results one rounding above a limit ([`shy`](../tests/attacks/velocity/src/attack.rt)) |
| `scurve::motion`: `fastest`, `with_duration`, `run_case` | `exact`: `result ≡ specs.…` | yes, **proved** (2026-12-24). Before, the sign of a zero jerk was open ([`signed_zero`](../tests/attacks/scurve/src/attack.rt)), and the ramp near `t/2` |
| `position_jerk::motion`: `fastest`, `run_case` | `exact`: `result ≡ specs.…`, with the cube root as the nearest number to the real one | yes, **proved** (2026-12-24). Before, times could be traded where the duration is flat, and the sign of a zero jerk was open ([`signed_zero`](../tests/attacks/position_jerk/src/wrong.rt)) |
| `recovery::solve::recover` | `exact`: `result ≡ specs.answered …` | yes, **proved** (2026-12-24). Before, the flag of a profile without a ramp was open ([`flipped`](../tests/attacks/recovery/src/attack.rt)) |
| `multi_axis::solve`: `together`, `straight` | `exact`: `result ≡ specs.…`, with each search as the one word that it can find | yes, **proved** (2026-12-24). Before, a joint that is not the slowest could start harder, and the sign of a zero time was open ([`signed_zero`](../tests/attacks/multi_axis/src/wrong.rt)) |
| `brake::motion::stop` | `exact`: `result ≡ specs.answered …` | yes, **proved** (2026-12-24), its float code in the Rust dialect included. Before, the times could trade a rounding, and the sign of a zero hold was open ([`signed_zero`](../tests/attacks/brake/src/wrong.rt)) |
| `position_jerk_general`: `fastest`, `fastest_between` | `found`: the result is `specs.solve` of the inputs, a function of AnTT, with no contract on `guess.rt` | yes, already a theorem |
| `velocity_state::check::fastest`; `position_state::check::fastest` and `between` | `exact`, `pinned` | yes by [the attacks](../tests/attacks/README.md): "one result per input is admitted, and no other" |
| `position_jerk_state::check::fastest` | `arrives`, `rounded` | one result per input and sign (`tests/attacks/position_jerk_state/proofs/Only.antt`); a move that is exactly the direct ramp can be written with either sign |
| `sample`, `duration`, `sample_cycle` | `Sampled`, `Lasts`, `SampledCycle`: words of the exact state rounded toward zero | yes, **proved** (2026-12-25): the clause `only` of each says that every result the contract admits is the one returned (`rattle/motion/proofs/Single.antt`) |
| `check`, `check_axes` | `Checked`, `Checks` | yes, **proved** in [an attack package](../tests/attacks/reasons/src/only.rt): whatever answer the contract admits is the one returned |
| `jerk` | `Jerked` | one number, proved in the same package. The sign of a jerk of 0 is open, so not the bits |
| `shortest_times` | `Alone` | no: each time up to a rounding of the time itself (`Close` in the same package) |
| `controller::controller` | `Built`: the new controller is `specs.unused cycle`, every field named | yes, **proved** (2026-12-25). Before, the stored motion and expected input were open ([`dirty`](../tests/attacks/controller/src/wrong.rt)) |
| `update`, when it follows (`specs.follows` is true) | `Updated`, and the clause `only`: the new controller and the output are the ones returned | yes, **proved** (2026-12-25). It rests on `sample_cycle`, on both directions of `ended`, and on `Clock`, which names the product `k·δ` of binary64 |
| `ended`, `paced` | true exactly when a statement of the spec holds | yes for `ended`, inside the proof of `update`; `paced` needs both directions joined, one short lemma |
| `position::motion`: `fits`, `fastest`, `with_duration`, `run_case` | `exact`: the result as a function of the inputs (since 2026-12-25) | yes, already a theorem |
| `stop`, `protective_stop`, for one joint | `Stops`, `Stopped`, and the clause `only` of each | yes, **proved** (2026-12-25), for every state and all limits: [below](#stops) |
| `plan`, `plan_axes`, `update` when it plans | built from the rows above | no better than their rows: not read row by row. `plan` keeps an end allowance from rest to rest (`RestKeeps`) |
| the search of `ramps` (`Bracket`) | the word returned separates "holds" from "does not hold" next to it | yes where `0 ≤ y`, for the bracket `(0, top)` from which `solve` starts it, **proved** (`once` in [`rattle/ramps/lemmas/Once.antt`](../rattle/ramps/lemmas/Once.antt)). It holds at every call in `solve` (`y` is `j` or `j a`), but the contract of `search` does not require it |

### Stops

A stop should be one motion for each state and limits, since it is what a robot does when something went wrong. `stop` has one
answer by its contract for **every** state and all limits, and `protective_stop` of one joint for the state that was commanded last:

| State and limits | Who answers | Why there is one answer |
|---|---|---|
| within the limits | `brake` | `Stops` names the profile, `specs.answered` of the state and the limits. Before, a hold time of -0.0 met it too ([`signed_zero`](../tests/attacks/stop/src/other.rt)) |
| a speed limit out of range | nobody: `InvalidInput` | no other clause applies |
| not within the limits, no jerk limit | velocity | velocity's contract, which `Planned` carries, names the acceleration (`a_star`) and the time (`fast_time`), and `Holds` every other field. An answer, a refusal for the input and one for the duration exclude each other |
| not within the limits, a jerk limit, an acceleration of 0 (or -0.0) | scurve | `Takes` in `Stops` names the trajectory: scurve's `answered` for this state and these limits. Before, the row of velocity_state met the clause too ([`ramp`](../tests/attacks/stop/src/other.rt)) |
| not within the limits, a jerk limit, another acceleration | velocity_state | its contract allows a second answer only next to a jump of the least time, and such a jump needs an acceleration at both ends. A stop ends without one |

**The solver is part of the contract of a stop, not of `plan`.** `Planned` lists every row that may answer, and for a state without
acceleration two solvers can. `stop` therefore chooses the solver itself, by the rule that `plan` uses, and its contract says which
one it takes. So no answer changed: 3,000,000 stops have the same bytes in the build before ([`tests/compare_stops.cpp`](../tests/compare_stops.cpp) with the libraries of `0a5a34b` and `d07bf76`, seed 1). The contract of `plan` is as before.

A stop outside the limits comes up in ordinary use: at a steady 6 m/s, a stop with a new speed limit of 5 m/s is one.

**The stop of the loop for several joints has more than one answer by its contract.** It calls `stop` for each joint, but if several joints cannot
stop, the contract lets the refusal name **any** of them. For two joints with `v_max = 0`, `InvalidInput` for joint 0 and `InvalidInput` for joint 1 both
meet it. The program names the first, which is read from the code. That a success has one answer follows from the clause for each joint, but it is not
stated or proved for the call.

### What has to be added for the rest

Three different things, by kind of code. In the first two no body has to change.

1. **A search gets a contract with one answer, so that its guess does not matter.** For the search of `ramps`
   this is done, for the bracket `(0, top)` that `solve` uses: the lemma `once` in [`Once.antt`](../rattle/ramps/lemmas/Once.antt),
   from the growth of `value`. Nothing about `guess.rt` or `pick` is modelled; the guess stays a hint with free bits. The same is
   to be done for the other searches whose test is monotonic. `position_jerk_general` shows the end state: its result is `specs.solve`, and its guesses have no
   contract.
2. **Strict float code with an allowance gets a clause that gives the result**: `ensures { result ≡ specs.answer
   arguments }`, where `specs.answer` is the code again over the binary64 model. The clause promises nothing about
   motions. Where the code uses `mul_add`, the proof also shows that its result is a number (the clause `number`);
   for `cbrt_nearest`, that its operand is one, and then `Rounds-unique`. The attacks on the contracts have
   already added such clauses to several crates (`full`, `even`, `exact`, `pinned`, `found`).
3. **Float code in the Rust dialect whose result is returned** (`brake/src/quick.rt`): done for `brake`
   on 2026-12-24, without a change of the body. The clauses of the float code give each result up to the bits of a NaN,
   because no operation or test tells two NaNs apart, and a time that is returned passed a test that no NaN passes, so
   there the clause gives the bits ([notes](../rattle/brake/NOTES.md#one-result-per-input)).

The pattern's `exact` clause of `pick` and `count` clause of `search` are of the second kind for integer code,
the second for a recursive function, where `specs.probes` is a recursion on a fuel number.

There is no shorter way in the pinned version: no theorem of Rattle says "a program without choices is a function"
for user code, and no statement about two runs can be written except as a program that makes both calls, or as a
clause like `only`. If Rattle gains such a theorem, the clauses become unnecessary.

The functions that such clauses name are spec definitions used by a contract, so `statements/` records them and
CI fails when they change without their record.

### What is assumed

- **The processor's floating-point settings**, as Rattle's semantics assume them ("Not modeled" in its README): it
  "rounds to nearest, keeps subnormals, masks traps and is in no alternate mode, at entry and after every foreign
  call. That rules out x87." In the terms of an x86-64 processor: `MXCSR` has rounding to nearest, flush-to-zero
  and denormals-are-zero off, every exception masked. **Nothing checks this at run time.** A caller built with
  `-ffast-math`, or one that sets flush-to-zero for speed, as audio and some control programs do, breaks the
  proofs of the limits as well as this statement. Two calls under the same wrong setting are outside every
  proof, though each instruction is still a function of its inputs and of `MXCSR`.
- **Fused multiply-add** is the fused one: the code is built for `x86-64-v3` and `mul_add` is one rounding. A
  processor without it cannot run the binary. No operation is contracted or reordered by the compiler; that is the
  compiler's theorem, part of the trusted tools.
- **The tools**: the Rattle compiler and its front end, AnTT, the semantics above being that of the processor
  ([what you have to trust](../docs/trust.md)).
- **The shared library has no verdict.** `motion`, `controller` and `ffi` are libraries whose theorems are checked,
  and `rattle_join`, which links `libmotion.so`, checks no proof. So for the C functions even a proved clause is a
  theorem about the crate, and the step to the bytes of the `.so` is trusted.
- **What the caller passes.** The C header, the structs and pointers, the Python wrapper (which converts Python
  floats, already binary64, into the structs, and results back) are outside the proofs. Padding bytes of a struct
  are not part of "the bits". On x86-64 the structs that the library writes have none; `Input` has four after
  `control`, which no field covers.
- **Memory.** A call that needs memory and gets none aborts the process. The statement is about calls that return.

### What is only tested

[`tests/check_repeat.py`](../tests/check_repeat.py) runs every C function on fixed inputs (answered and refused
plans of each kind, small moves under limits near `1e9`, changes down to `5e-324`, several joints, stops, runs of
the controllers for one and for several joints with a change of target, a protective stop and a release, and arbitrary bit patterns), once on one
thread and then on twelve threads at once, each in its own shuffled order, and compares every byte and every
result code. It fails on any difference, on a job that returns nothing, on a duplicate job, on a thread that
dies, when no two jobs ran at the same time, and when a kind of job has no job in which **every call
succeeded** (for a job of the one-joint controller: the start, each of its 40 updates, the stop and the release) or its refusals
were never refused. It takes about 14 seconds: 343 jobs of 3433 calls, each job ten times on each thread.

It tests one binary on one machine under one setting. It is evidence for the whole library where the proof covers
one crate; it says nothing about another machine, and finding no difference proves none.

## A limit on the steps of a call

### The statement

> For each function above there is a number `N`, which depends on nothing but the number of joints, such that
> every call, **accepted or refused**, ends after at most `N` steps.

A **step** is one of: one pass of a loop; one call of a recursive function; one operation of straight-line code
between them. A step works on machine words and binary64 numbers and takes a bounded number of instructions. Three
things are counted with it, because a count of passes alone would hide them:

- **Work per pass.** A pass of a search runs exact arithmetic whose cost grows with the length of the numbers. The
  statement counts **limb steps** (one 64-bit multiply-add, add or compare), so the lengths have to be bounded too.
- **Depth.** A recursion that is not a jump uses stack in proportion to its depth, and the proofs allow a stack
  overflow at any call. The statement gives the depth of each recursion.
- **Calls of the allocator.** Their number is counted. Their cost is not a step of this code.

### What it does not say

**A number of steps is not a time.** It bounds the instructions of this code, given bounded limb counts. It does
not bound the time of an instruction (caches, a division or a square root whose time depends on its operands, the
clock rate), the allocator, a page fault, or the operating system taking the processor away. A time in seconds for
a given machine needs a measurement or an analysis of that machine on top. Measured times are listed apart, with
their machine, [below](#measured-times); none is a bound.

### How a count becomes a theorem

Rattle's logic has no notion of a step: its threat model makes "no claims about time, memory usage or side
channels". A `#[total]` function is proved to end, by a measure that decreases, but the measure is a means of the
proof and appears in no theorem. So **a count is in a theorem only if the program computes it**. Three ways, in
order of strength:

1. **The shipped code counts.** Each search returns the number of its probes next to its result, with
   `ensures { count ≤ N }`, and its public caller drops the count. The theorem is about the shipped code. Cost: one
   addition per probe. This is the end state for every search.
2. **A counted copy outside the shipped crates, proved equal.** Possible only where the shipped function's contract
   allows one result, so that the copy's result is proved equal to it. The count is then a theorem about the copy,
   and "the shipped code takes the same steps" rests on the two having the same text, which a test compares.
3. **A tighter measure.** The termination proof of the shipped code is redone with the real bound as its measure.
   It changes proofs only, and no theorem states the number: it makes the bound an argument that the checker has
   seen, not a statement.

**The pattern used the second, and only half of that is a theorem.** The solver crates were being changed on other
branches, so the shipped search could not be made to count then. `counted::search` has the body
of `ramps::motion::search`, and `counted::pick` the body of `ramps::motion::pick`; `python tests/search_probes.py compare`
prints whether the texts still agree. Since 2026-12-25 the shipped search counts too (below). What is proved, about both:

- the same `Bracket` clause as the shipped search (so the copy is as correct as the original);
- `count`: the number returned equals `specs.probes` of the bracket, the guess, the first step and the word
  returned: the number of brackets that the probe rule passes through on its way to that word. Without this
  clause a program that returns 0 would pass;
- `most`: that number is **at most 93**, for every bracket `lo < hi ≤ word of 2^44`, every first step, every
  guess and every test. This is in the public contract of `search`, not only of the entry `bracket`. The
  bracket is at most 8 capped steps and a rest wide, hence 1 + 63 + 20 + 8 + 1.

**A returned count is what the program reports, not what it did.** The clauses bind the number to the
mathematical count for the word returned. They cannot say that the body did no other work: a body that finds
the word by trying every word in turn, and then works out by a second function the count that the rule would
have taken to it, meets every clause. So trusting
the count as a bound on work means **reading the body**: it adds one per call of itself, it has no loop, and
each call does one `pick` and one test. That reading is short, and it is the same for every counted search; but
it is reading, and the theorem does not replace it. The same holds for the first way above. Only a logic with
steps in it would remove it, and Rattle's has none.

Since 2026-12-25 `ramps::motion::search` is itself the counted function, with the clauses `count`, `most` and `probes`. So the 93 is
a theorem about the shipped search of `velocity_state`, `position_state` and `ramps`, and no longer rests on two texts being the same.
The gap of the paragraph above stays.

**The probes of a stop: at most 837, proved.** `stop_counted` in [`rattle/motion/src/stop.rt`](../rattle/motion/src/stop.rt) returns
the same stop and adds the probes of its searches to a counter, and `stop` is that function without the counter:

- `none`: from a state within the limits, the counter does not change. That `brake` has no search is read from its body: it does not get the counter;
- `steps`: otherwise it grows by at most 837. That is three solves next to a jump of the least time, of three searches each, of at
  most 93 probes. Only a stop from an acceleration that is not 0, under a jerk limit, outside the limits, runs any search.

What this does and does not say. The number that one search returns is tied to the probe rule by `count`. **That every search adds
its number to the counter is read from the bodies** (`solve_counted` in `ramps`, `fastest_counted` in `velocity_state`): `steps` is
an upper bound only, and a body that adds nothing meets it ([`uncounted`](../tests/attacks/stop/src/other.rt)). A test guards it: with the limits 5, 10
and 1 the stops from `v = -8, a = 4`, from `6, 1` and from `600, 1`, one for each place where `ramps` adds, count 3, 4 and 6 probes. `protective_stop` calls `stop` once and states no number. And as
everywhere, no clause bounds the work inside a probe, nor that of `brake` and `scurve` near `7000 s`, whose exact numbers are
recursions without a proved bound. So a stop has **no proved limit on its whole work**.

`recovery` is the first crate with the first way: its own `search` counts, with the clauses `only` (one word fits),
`count` and `most` (at most 93), and `recover` drops the count. The two searches of `multi_axis`, which are loops, have
the same three: `exact` (one word), `count` and `most`. `count` was added on 2026-12-25: with `most` alone a search that reports 0
passed ([`silent_first`](../tests/attacks/multi_axis/src/wrong.rt)). All three crates use one probe rule and one proof of the
93, in [`rattle/ramps`](../rattle/ramps/specs/Search.antt). For that, `pick` of `multi_axis` now stops growing its step at
`2^59` instead of `2^60`, which alters no step, since the steps are powers of 8 from 1 and `2^60` is the first past both. It writes its
midpoint as `(lo + hi) / 2`. No answer changes: `exact` names the word without
the rule.

In none of them does a clause bound **the work of one probe**, except in `motion`'s sampling, where the exact numbers have
a bounded length ([below](#the-size-of-the-numbers)). In `multi_axis` the number of caps is in no contract either.

The largest count that occurs is 85 (found by `tests/search_probes.py`, a model of the rule checked against trying
every answer and guess on small brackets): the proved 93 is 8 above it. Both are far below the bound that the
termination proof of the shipped code gives, the width of the bracket: `4.8·10^18`.

For straight-line code there is nothing to count: `velocity` has no loop and no recursion, so each of its
operations runs at most once per call and its step count is the length of its text. `python tests/loops.py`
lists none in it, in `controller`, in `velocity_state` and in `position_state`.

### The numbers

Believed bounds, from the code and the model of the search rule. Proved for the shipped code are the 93 probes per search of
`multi_axis` (in the row of `plan_axes`), of `ramps` (the rows of `plan` with 2 or 3 searches in a solve, and `stop`, with at most 837 in
a call) and of `recovery`, which the library does not reach, and 100 per search of `sample`,
`duration` and `sample_cycle`: at most 600 in a call or in a cycle that follows (the clauses `most` in `rattle/motion/src`). The
bracket of these searches reaches up to the word of infinity, so their proved limit is larger. The full
table with every loop is in the [docs page](../docs/determinism-and-running-time.md).

| Function | Searches (probes of each at most) | Other loops |
|---|---|---|
| `plan`, velocity control without a jerk limit | none | none: straight-line float code, no allocation |
| `plan`, velocity control from rest in acceleration | none | exact arithmetic of fixed shape only near `7000 s` |
| `plan`, velocity control from any state | 2 or 3 in a solve (85), so at most 9 | one loop of 8, in exact arithmetic |
| `plan`, position, no jerk limit, rest to rest | none | exact arithmetic of fixed shape near the capacity |
| `plan`, position, no jerk limit, moving | 2 or 3 in a solve (85), so at most 9 | one loop of 8, in exact arithmetic |
| `plan`, position, rest to rest | none | exact arithmetic of fixed shape only above `6999 s` |
| `plan`, position, moving, no accelerations | at most 25: one of 88 and eight of 85 in a solve | float loops of 64 and 8 in a solve; one loop of 3, in exact arithmetic |
| `plan`, position, any state | at most 37: one of 88 and twice six of 85 in a solve | float loops of 80 and 60, twice in a solve |
| `replan` | as `plan`, and where the input held asks for the same, as one `sample` | twice seven exact phase lengths, some products and one comparison; allocates |
| `sample` | 3 on enclosures (88, constant work, no allocation); only when those cannot tell, 3 more on exact numbers (88) | one loop of 7 |
| `duration` | 1 on exact numbers (88): it has no enclosure path | seven exact phase lengths; allocates |
| `move_sample` | as `sample` for a joint outside a group that moves; in one, 3 on exact numbers (88) | in such a group two loops of at most 9 phases |
| `move_duration` | as `duration` for a joint outside such a group, otherwise none | |
| `sample_cycle` | as `sample` | as `sample` |
| `ended` | none | seven phase lengths on enclosures, no allocation; only when those cannot tell, on exact numbers, which allocate |
| `stop` | none within the limits: that the counter does not change is **proved**, that `brake` has no search is read from its body. Outside them, velocity control: 2 or 3 in a solve (85), so at most 9; **at most 837 probes in a call, proved** | float loops of 16 and 4; exact arithmetic of fixed shape near `7000 s`; one loop of 8, in exact arithmetic |
| `plan_axes`, `n ≤ 32` joints | per joint at most 4 (84), plus 3 searches (78) whose every probe is a loop over the joints, for a straight line | loops over the joints |
| `plan_joints`, `n ≤ 32` joints | `plan` for each joint, then `plan_axes` for the group, or the search for a common duration of [`durations`](../rattle/durations/NOTES.md) if it moves or has a setting | loops over the joints, and one over all pairs of joints with an exact comparison. Several joints on a line that move: at most 14 passes over the joints, and for each three quotients rounded down, a search of 88 probes each |
| `jerk` | none | one loop of at most 7, in exact arithmetic |
| `check` | at most 1 on exact numbers (88), for the speed limit that applies under position control with a jerk limit | one loop of at most 20 over the rules |
| `check_axes` | none | one loop of at most 20 over the rules for each joint |
| `shortest_times` | per joint 1 on exact numbers (88; at most 100 proved, by the contract of the search), for the time rounded toward zero | `check_axes`, then a loop over the joints |
| `controller`, `release`, `halt` | none | none |
| `update` that follows | `sample_cycle` and `ended`: 3 on enclosures (88); 3 more on exact numbers (88) only when the enclosures cannot tell | as those two |
| `update` that plans | as `plan`, then as above | |
| `protective_stop` | as `stop` | |
| `several.controller`, `several.release` | none | none; in C, loops over 32 joints |
| `several.update`, `several.protective_stop`, `n ≤ 32` joints | `update` and `protective_stop` as above for each joint; when it plans, `plan_joints` for those that changed | loops over the joints, and when it plans one over all pairs with an exact comparison |
| the C functions | as the function each wraps | `motion_plan_axes`, `motion_check_axes` and `motion_shortest_times`: loops of at most 32, `motion_plan_joints`: two, `motion_joints_controller_…`: at most four; a reason: one over the 96 bytes of its text |

**A solve** is one run of the solver for one displacement or change of speed. `plan` needs one, but next to a jump of the least
time up to three: for the move, for the number at which the direct motion ends, and for the word below it. Until 2026-12-25 this
table counted one, which was wrong since the tolerance at a jump was added.

By the same reading a refused input costs no more than an accepted one: a refusal is either a check before any
search or the outcome of searches that ran their ordinary course, and the counts above are over both. Null
pointers and bad codes return at once.

The search for a common duration, in `fixed_duration_general` and `moving_axes_general`, has known bounds on its own recursions: at most 429 halvings of a limit, and for `n` joints at
most `16 n` moves of the duration, each a bisection of at most 63 steps ([notes](../rattle/moving_axes_general/NOTES.md#what-is-proved)).

### The size of the numbers

The exact numbers are a sign, a vector of 64-bit limbs and two limb exponents. Their cost per operation is the
product of the lengths for a multiplication and the longer length for a sum or a comparison. The contracts of
`ramps::nat` bound the length through the **window**, the number of whole limbs that a number reaches to either side of the
point: at most 17 for a word, the sum of the windows for a product, the larger one plus 1 for a sum. A number has at most
twice as many limbs. For sampling this is carried through (2026-12-25): on arbitrary words, no number that reaches an
exact search of `sample`, `duration` or `sample_cycle` has a window above 150, so at most 300 limbs. This is for a joint's own motion. For
the motion that a joint shares with a group no such bound is proved: its numbers are fractions with a common denominator, and longer. The size `e` that
contracts carried before bounds the exponents only, by up to `2^51`. The solvers do not state windows yet; believed, from the
degree `k` of each expression: about `33 k + 2` limbs, and about 18 per degree for inputs that `plan` accepts.
The older numbers of `brake`, `position`, `scurve` and `position_jerk` (32-bit words, recursion, leading
zeros kept) have lengths fixed by the shape of each expression; one was added up (about 650 words, depth 471).

The enclosures that `sample`, `sample_cycle`, `ended` and the general solver try first have fixed size (two 128-bit words): constant work.

## Measured times

Not bounds. Each is the slowest call seen in one run on one machine.

| What | Slowest seen | Machine, date |
|---|---|---|
| `motion_sample` between the start and the end of 1,182 planned motions | 3 µs | Modal cloud x86-64, CPU not reported, 2026-12-24 |
| `motion_sample` at ends of phases and after the end | 6.6 µs | same |
| `motion_sample` on arbitrary words that `plan` never returned | 29 µs | same |
| `motion_plan`, by kind of motion (means) | 0.04 to 10.3 µs | same |
| `motion_controller_update` that plans, 99th percentile over eight motions | 57 µs | AMD EPYC 7763, shared cloud machine, 2026-12-24 |
| `motion_controller_update` that follows, 99th percentile, before it tried enclosures first | 14 µs | same |
| the same with enclosures first: highest median of three runs over eight motions | 0.87 µs (3.0 µs before) | AMD Ryzen 7 9850X3D, under other load, 2026-12-25 |
| `motion_controller_stop`, 99th percentile | 0.26 µs | same |
| `position_jerk_general`, a one-minute random search for slow inputs | 14 ms before the faster numbers; 0.18 to 0.97 ms after | Modal cloud and Xeon Gold 5218 |
| `position_jerk_state` on edge-heavy inputs, an older version | 15 ms | x86-64 emulation on an Apple Silicon Mac |

Sources: [benchmark.md](../docs/benchmark.md), [general-solver-speed.md](../docs/general-solver-speed.md), the
notes of [`controller`](../rattle/controller/NOTES.md#time-per-call) and
[`position_jerk_state`](../rattle/position_jerk_state/NOTES.md#running-time). Random searches miss slow inputs:
the inputs that make a search longest are those whose float guess is useless (a guess of 0 for an ordinary
duration costs 84 probes where a right guess costs 2), and those are changes so small that a product underflows.

## Allowances

Neither statement has an allowance. Equal bits are equal bits, and a count is an integer compared with an integer.
Nothing here is relative to a limit, so the failure of allowances relative to limits (a wrong program passing on
small moves under huge limits) has no room. The repeat test still runs such moves, because they are where the
searches are longest and the guesses poorest.

Wrong programs that the pattern's contracts must refuse are kept as trials in
[`tests/pattern_refused.sh`](../tests/pattern_refused.sh), which fails when one is accepted
([the package's notes](../rattle/determinism_and_steps/NOTES.md#wrong-programs-that-must-be-refused)):

- a search that does not add one per probe, that reports 0, or that reports a probe where it made none: refused
  at the clause `count`;
- a bound of 84 in place of 93: refused at `most`, and 85 probes occur;
- a `pick` that grows its step fourfold, or that takes `lo + 1` for the midpoint: refused at its clause `exact`;
- a `plan_twice` whose second call has other arguments: refused at `same`;
- a `plan_twice` that answers `InvalidInput` twice, a `too_long_twice` that answers `false` twice or negates its
  answers: refused at `each`. Before `each` and `only` were added, the first two met the contract.

Two bodies are kept there because they are **accepted**: `plan_twice` and `too_long_twice` that call once and
return the answer twice. No clause can tell them from the bodies that call twice.

## Open

- Every row of "What is proved" that says "believed" or "no".
- The lengths of the exact numbers.
- A bound in seconds on a named machine: needs a measurement method that reaches the worst inputs, or a static
  analysis of the binary.
- The allocator: its steps per call are not counted, and its failure aborts.
