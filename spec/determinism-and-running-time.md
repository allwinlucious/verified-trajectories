# Spec: the same bits again, and a limit on the steps of a call

A control loop calls the library once per cycle. It needs two things that no contract stated so far:

1. **Deterministic.** A call gives the same bits whenever it is made again with the same bits.
2. **Bounded.** A call ends within a number of steps that is known before it is made.

This file states both, says what is proved of each today, what is assumed and what is only tested. Both are
required to be proved for the whole library in the end. Today the first is proved for six solver crates (`velocity`, `position`,
`position_jerk`, `brake`, `recovery`, `multi_axis`), for `sample`, `duration` and `sample_cycle`, for an `update` that follows its
motion, and for `stop` and `protective_stop`, of one joint and of several, from every state that is not outside the limits given ([why](#stops)). Of the second, the number of probes is proved for the searches of
`recovery`, `multi_axis` and `ramps`, and for all those calls of the library. **Two calls have one proved limit on all of their exact work:
a stop, at most 3,186,081 steps unless the acceleration limit is infinite or zero or the jerk limit is zero, and not from a state outside the limits, where it plans ([what a step is](#the-work-of-the-exact-numbers-in-a-stop)), and a control cycle that follows its
motion, at most 1,168,340, or 2,675,235 if it was planned with a timing, and 93,000 more if it has a way back ([where it comes from](#the-work-of-a-following-cycle)).** Both are for one joint. No clause counts the work inside a probe of
`recovery` and `multi_axis`, nor that of `plan`. [A control cycle that follows a
trajectory](#a-following-cycle) computes in buffers of fixed size and asks for no memory. The pattern for both is
[`rattle/determinism_and_steps`](../rattle/determinism_and_steps/NOTES.md); the
table of every loop and the order of the remaining work are in
[docs/determinism-and-running-time.md](../docs/determinism-and-running-time.md).

The functions meant are the public ones of the library ([library-and-online-loop.md](library-and-online-loop.md)):
`plan`, `replan`, `sample`, `duration`, `recovery`, `jerk`, `check`, `stop`, `plan_axes`, `check_axes`, `shortest_times`, `plan_joints`, `move_sample`, `move_duration`, `move_recovery`, `move_jerk`, `moves_duration`, the
controller's `controller`, `update`, `update_timed`, `set_cycle`, `protective_stop` and `release`, the loop for several joints'
`several.controller`, `several.update`, `several.set_cycle`, `several.protective_stop` and `several.release` ([many-axes-loop.md](many-axes-loop.md)), the questions about a motion `extrema`, `first_time_at`, `first_time_at_speed`, `phases`, and `move_extrema`, `move_first_time_at`,
`move_first_time_at_speed`, `move_phases` for a joint among several, and the thirty-six C functions `motion_…` that wrap them.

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
| `sqrt` | `requires { NotNan (sqrt self) }`, `ensures { result ≡ specs.f64.sqrt self }` (`library/core/src/num.rt`). No choice. 6 uses: `brake/src/motion.rt`, `position/src/motion.rt`, `position_jerk/src/candidate.rt` | the `rust_f64` method: `forget_nan_bits result ≡ specs.f64.sqrt self`, the square root up to the bits of a NaN. 19 uses, all in the `guess.rt` files and `brake/src/quick.rt` |
| `mul_add` (one method for both) | `forget_nan_bits result ≡ …`, and the clause `number`: equal to the fused result when that is not a NaN. 5 uses | the same. 29 uses |
| `cbrt_nearest` (one use, `position_jerk/src/candidate.rt`) | `Nearest64 (cbrt self) result`, which for an operand that is a number says that the result rounds the cube root. One float does: `Rounds-unique` is a lemma of the pinned Rattle (`logic/floats/src/Proofs/Rounds.antt`). For a NaN operand it says only that the result is a NaN. The operand here is the result of strict arithmetic, so it is a number | not used |

The files in the Rust dialect that compute with floats are the `guess.rt` of `ramps`, `motion`, `brake`,
`multi_axis` and `position_jerk_general` and
`brake/src/quick.rt`. `ffi/src/*.rt` is in the Rust dialect too but only passes floats on. **None of the guess
files has a range proof**, so nothing shows that their operations give numbers: a not-a-number can arise in
them (an overflow times zero, an infinity minus an infinity), and its bits are then free. `brake/src/quick.rt`
is written for this: "No float operation here leaves a goal: a NaN fails every test", and a comparison with a
NaN is false whatever its bits.

So the float code falls into two groups for this statement:

- **Strict code** (every closed form, every check, `velocity`, `position`, `position_jerk`, `brake`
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
| `position_jerk::motion`: `fastest`, `run_case` | `exact`: `result ≡ specs.…`, with the cube root as the nearest number to the real one | yes, **proved** (2026-12-24). Before, times could be traded where the duration is flat, and the sign of a zero jerk was open ([`signed_zero`](../tests/attacks/position_jerk/src/wrong.rt)) |
| `recovery::solve::recover` | `exact`: `result ≡ specs.answered …` | yes, **proved** (2026-12-24). Before, the flag of a profile without a ramp was open ([`flipped`](../tests/attacks/recovery/src/attack.rt)) |
| `multi_axis::solve`: `together`, `straight` | `exact`: `result ≡ specs.…`, with each search as the one word that it can find | yes, **proved** (2026-12-24). Before, a joint that is not the slowest could start harder, and the sign of a zero time was open ([`signed_zero`](../tests/attacks/multi_axis/src/wrong.rt)) |
| `brake::motion::stop` | `exact`: `result ≡ specs.answered …` | yes, **proved** (2026-12-24), its float code in the Rust dialect included. Before, the times could trade a rounding, and the sign of a zero hold was open ([`signed_zero`](../tests/attacks/brake/src/wrong.rt)) |
| `position_jerk_general`: `fastest`, `fastest_between` | `found`: the result is `specs.solve` of the inputs, a function of AnTT, with no contract on `guess.rt` | yes, already a theorem |
| `velocity_state::check::fastest` and `between`, which is also position control without a jerk limit | `exact`, `pinned` | yes by [the attacks](../tests/attacks/README.md): "one result per input is admitted, and no other" |
| `sample`, `duration`, `sample_cycle` | `Sampled`, `Lasts`, `SampledCycle`: words of the exact state rounded toward zero | yes, **proved** (2026-12-25): the clause `only` of each says that every result the contract admits is the one returned (`rattle/motion/proofs/Single.antt`) |
| the same of `joint_modes`, for a joint's own motion and for the one that it takes in a group | `Sampled`, `Lasts`, `SampledCycle` | yes, **proved** in [an attack package](../tests/attacks/joint_modes/proofs/Samples.antt) (2026-12-25). Before, a time out of range could get another error for a motion in a group ([`late`](../tests/attacks/group_motion/src/lib.rt)) |
| `check`, `check_axes` | `Checked`, `Checks` | yes, **proved** in [an attack package](../tests/attacks/reasons/src/only.rt): whatever answer the contract admits is the one returned |
| `jerk` | `Jerked` | one number, proved in the same package. The sign of a jerk of 0 is open, so not the bits |
| `shortest_times` | `Alone` | no: each time up to a rounding of the time itself (`Close` in the same package) |
| `controller::controller` | `Built`: the new controller is `specs.unused cycle`, every field named | yes, **proved** (2026-12-25). Before, the stored motion and expected input were open ([`dirty`](../tests/attacks/controller/src/wrong.rt)) |
| `controller` of `joint_loop` | `Built`: the new controller is `specs.vacant cycle`, every field named | yes, by that equation (2026-12-25). Before, the places without a joint were open ([`dirty`](../tests/attacks/new_joint_loop/src/wrong.rt)) |
| `update`, when it follows (`specs.follows` is true) | `Updated`, and the clause `only`: the new controller and the output are the ones returned | yes, **proved** (2026-12-25). It rests on `sample_cycle`, on both directions of `ended`, and on `Clock`, which names the product `k·δ` of binary64 |
| `ended`, `paced` | true exactly when a statement of the spec holds | yes for `ended`, inside the proof of `update`; `paced` needs both directions joined, one short lemma |
| `position::motion`: `fits`, `fastest`, `between`, `with_duration`, `run_case` | `exact`: the result as a function of the inputs (since 2026-12-25) | yes, already a theorem |
| `stop`, `protective_stop`, for one joint | `Stops`, `Stopped`, and the clause `only` of each | yes, **proved** (2026-12-25), for `motion`'s `stop` for every state and all limits, and for the library's where that one does not refuse the state: [below](#stops). From an acceleration past the limit: open, as `plan` from outside |
| `several::protective_stop` | `Stopped` of `joint_loop`, and the clause `only` | yes, **proved** (2026-12-25), for every controller and all limits from which no joint is outside its own (`Straight` of `joint_loop`), refusals included: [below](#stops). With a joint outside: open, as for one joint |
| `plan`, `plan_axes`, `update` when it plans | built from the rows above | no better than their rows: not read row by row. `plan` keeps an end allowance from rest to rest (`RestKeeps`) |
| the search of `ramps` (`Bracket`) | the word returned separates "holds" from "does not hold" next to it | yes where `0 ≤ y`, for the bracket `(0, top)` from which `solve_counted` starts it, **proved** (`once` in [`rattle/ramps/lemmas/Once.antt`](../rattle/ramps/lemmas/Once.antt)). It holds at every call in `solve_counted` (`y` is `j` or `j a`), but the contract of `search` does not require it |

### Stops

A stop should be one motion for each state and limits, since it is what a robot does when something went wrong. `stop` has one
answer by its contract for **every** state and all limits, and `protective_stop` of one joint for the state that was commanded last. This is about `motion`'s `stop`. The library's (crate `outside`) gives
that answer wherever it is not `InvalidInput`. From an acceleration past the limit it first gets back ([start-outside.md](start-outside.md)), and there the contract names the state between the parts, but for the sign of a speed of 0. That the whole answer is one is not proved:

| State and limits | Who answers | Why there is one answer |
|---|---|---|
| within the limits | `brake` | `Stops` names the profile, `specs.answered` of the state and the limits. Before, a hold time of -0.0 met it too ([`signed_zero`](../tests/attacks/stop/src/other.rt)) |
| a speed limit out of range | nobody: `InvalidInput` | no other clause applies |
| not within the limits, no jerk limit | velocity | velocity's contract, which `Planned` carries, names the acceleration (`a_star`) and the time (`fast_time`), and `Holds` every other field. An answer, a refusal for the input and one for the duration exclude each other |
| not within the limits, a jerk limit, an acceleration of 0 (or -0.0) | position, between two velocities | `Takes` in `Stops` names the trajectory: position's `joined` for this state and these limits. Before, the row of velocity_state met the clause too ([`ramp`](../tests/attacks/stop/src/other.rt)) |
| not within the limits, a jerk limit, another acceleration | velocity_state | its contract allows a second answer only next to a jump of the least time, and such a jump needs an acceleration at both ends. A stop ends without one |
| an infinite or a zero limit, other than an infinite jerk limit alone | [`rattle/unlimited`](../rattle/unlimited/NOTES.md) | the contract gives an input one kind, and a kind one answer to a target acceleration of 0 ([`velocity-rest`](../rattle/unlimited/lemmas/Rest.antt)): the search is that of `velocity_state` over a displacement, with the same argument about jumps |

**The solver is part of the contract of a stop, not of `plan`.** `Planned` lists every row that may answer, and for a state without
acceleration two solvers can. `stop` therefore chooses the solver itself, by the rule that `plan` uses, and its contract says which
one it takes. So no answer changed: 3,000,000 stops have the same bytes in the build before ([`tests/compare_stops.cpp`](../tests/compare_stops.cpp) with the libraries of `0a5a34b` and `d07bf76`, seed 1). The contract of `plan` is as before.

A stop outside the limits comes up in ordinary use: at a steady 6 m/s, a stop with a new speed limit of 5 m/s is one.

**The stop of the loop for several joints** has one answer too, for every controller and every list of limits from which no joint is outside (`Straight`): one new controller, and success
or one error (the clause `only` of `several::protective_stop`). Each joint has its one `stop`. For the errors the contract had to change: it
named a joint that cannot stop, and now it names the first one ([`last_refused`](../tests/attacks/last_joint/src/wrong.rt)). With a joint
outside, its stop is the one of the crate `outside`, for which one answer is not proved, as for one joint.

### What has to be added for the rest

Three different things, by kind of code. In the first two no body has to change.

1. **A search gets a contract with one answer, so that its guess does not matter.** For the search of `ramps`
   this is done, for the bracket `(0, top)` that `solve_counted` uses: the lemma `once` in [`Once.antt`](../rattle/ramps/lemmas/Once.antt),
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
  and denormals-are-zero off, every exception masked. A caller built with
  `-ffast-math`, or one that sets flush-to-zero for speed, as audio and some control programs do, breaks the
  proofs of the limits as well as this statement. **Each C function checks the rounding and the two flags first and refuses the call**
  ([spec](floating-point-settings.md)); the masks are not checked. That wrong settings are refused is tested, not proved.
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
plans of each kind, small moves under limits near `1e9`, changes down to `5e-324`, infinite and zero limits, several joints, stops, runs of
the controllers for one and for several joints with a change of target, a protective stop and a release, and arbitrary bit patterns), once on one
thread and then on twelve threads at once, each in its own shuffled order, and compares every byte and every
result code. It fails on any difference, on a job that returns nothing, on a duplicate job, on a thread that
dies, when no two jobs ran at the same time, and when a kind of job has no job in which **every call
succeeded** (for a job of the one-joint controller: the start, each of its 40 updates, the stop and the release) or its refusals
were never refused. Then it puts other bits, NaN among them, into every field that is documented as not read, for one joint, for several and in both
loops, and compares the bytes of the answers. It takes about 40 seconds on a desktop PC: 500 jobs of 6438 calls, each job ten times on each thread.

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
   addition per probe. This is the end state for every search, and what the searches of `motion` do
   ([a following cycle](#a-following-cycle)).
2. **A counted copy outside the shipped crates, proved equal.** Possible only where the shipped function's contract
   allows one result, so that the copy's result is proved equal to it. The count is then a theorem about the copy,
   and "the shipped code takes the same steps" rests on the two having the same text, which a test compares.
3. **A tighter measure.** The termination proof of the shipped code is redone with the real bound as its measure.
   It changes proofs only, and no theorem states the number: it makes the bound an argument that the checker has
   seen, not a statement.

**The pattern used the second, and only half of that is a theorem.** The solver crates were being changed on other
branches, so the shipped search could not be made to count then. `counted::search` has the body
of `ramps::motion::search` without its counter of steps, and `counted::pick` the body of `ramps::motion::pick`;
`python tests/search_probes.py compare` prints whether the texts still agree. Since 2026-12-25 the shipped search counts too (below). What is proved, about both:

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
a theorem about the shipped search of `velocity_state` and `ramps`, and no longer rests on two texts being the same.
The gap of the paragraph above stays.

**The probes of a stop: at most 279, proved, and 837 with an infinite or a zero acceleration limit, or a zero jerk limit.** `stop_counted` in [`rattle/motion/src/stop.rt`](../rattle/motion/src/stop.rt) returns
the same stop and adds the probes of its searches to a counter, and `stop` is that function without the counter:

- `none`: from a state within the limits, the counter does not change. That `brake` has no search is read from its body: it does not get the counter;
- `steps`: otherwise it grows by at most 279. That is one solve, of three searches of at most 93 probes. Only a stop from an acceleration that is
  not 0, under a jerk limit, outside the limits, runs any search.
  With an infinite or a zero acceleration limit, or a zero jerk limit, it is one call of [`rattle/unlimited`](../rattle/unlimited/src/plan.rt), whose search is
  that of `velocity_state` over a displacement: **there the counter grows by at most 837** (`steps`), and the 279 (`single`) is for the other limits (`Ordinary` in
  [`specs/Stop.antt`](../rattle/motion/specs/Stop.antt)).

A change of speed in general can take three solves, at most 837 probes: next to a jump of the least time `velocity_state` looks at a second answer.
A stop ends without acceleration, where the least time has no jump. Until 2026-12-25 the clause of a stop said 837, which was true and loose. Now
`velocity_state` tests the target's acceleration before it asks its guess, and its clause `single` says that a target acceleration of 0 takes one solve. The guess
answered 0 in the same case, so no answer changed.

**Velocity control with limits per direction: at most 1026, proved.** Where the last ramp would end past the smaller
of the two limits it is shortened ([velocity-state-1dof.md](velocity-state-1dof.md#limits-per-direction)), and the
shortened word is found by halving the words below the rounded one: `longest` in
[`rattle/velocity_state/src/check.rt`](../rattle/velocity_state/src/check.rt), at most 63 probes (`count`, by its fuel:
every phase time is a word below `2^63`). Each probe is one exact product and one exact comparison, at most 1,509 steps. So a solve tries at
most `279 + 63` words and `fastest_directional_counted` at most `3 · 342 = 1026` (`steps`). With the same limit in both
directions no ramp is shortened and the search does not run: the clause `plain` of `sides_counted` gives the 837 from
which `fastest_counted`, and with it the bound of a stop above, is proved. `stop_directional` makes its tests of
the start without a search and then calls `sides_counted` once, to an acceleration of 0: at most 342 words and 1,490,859 steps in that call. The
steps of its tests come on top, and its own contract states no number.

**The steps of the same calls, proved:** `fastest_counted` takes at most 4,241,982, and 1,395,792 to an acceleration of 0. `fastest_directional_counted` takes at most
4,527,183, and to an acceleration of 0 one solve: at most 342 words and 1,490,859 steps. As for the other solvers these are upper limits on the number that the
program reports. In the library `plan` and the stop call them where the acceleration limits differ by direction. The steps of such a stop are not bounded by a clause: those bounds are stated for limits that are the same
in both directions (`Ordinary`). A cycle that follows its motion has the same limits as ever, since its trajectory is one of the rows 1 and 3.

What this does and does not say. The number that one search returns is tied to the probe rule by `count`. Since the clause `tries`, under those other limits an answer that needed a
search comes with a counter that grew by 2 or more, so a body that adds nothing is refused ([`uncounted`](../tests/attacks/stop/src/other.rt)).
**The counter never goes down** (`onward`, in `velocity_state`, `unlimited` and the stop). Reason: `tries` speaks only of an answer, so a body that set the counter to 0 for a
change of more than 7000 s met the contract ([`forgets`](../tests/attacks/velocity_state/src/counts.rt)). In `unlimited` an answer that moves has tried 2 words or more too (`tries`, `crosses`); before,
its only clause on the counter was the upper limit.
**That every search adds its whole number to the counter is read from the bodies** (`solve_counted` in `ramps`, `fastest_counted` and `between_counted` in `velocity_state`, `velocity_counted` in `unlimited`):
`steps` is an upper bound, and a body that adds 2 where 6 words were tried meets every clause
([`undercounted`](../tests/attacks/stop/src/other.rt)). Tests guard it: with the limits 5, 10
and 1 the stops from `v = -8, a = 4`, from `6, 1` and from `600, 1`, one for each place where `ramps` adds, count 3, 4 and 6 probes, and exactly 327, 402 and 393 steps. `protective_stop` calls `stop` once and states no number.

### The work of the exact numbers in a stop

Since 2026-12-25 the exact numbers of `brake` ([`src/nat.rt`](../rattle/brake/src/nat.rt)) and `position`
([`src/nat.rt`](../rattle/position/src/nat.rt)) count their work. **A step is one call of one of their four recursions** (`add_mul`, `mul`,
`le`, `shift`): it takes at most one 32-bit word of each operand, does at most one multiply-add or compare, and writes at most one word.
The exact numbers of `ramps` ([`src/nat.rt`](../rattle/ramps/src/nat.rt), [`src/fixed.rt`](../rattle/ramps/src/fixed.rt)) count too, and there a step is one pass of a loop, which
takes at most one 64-bit limb of each operand, and one more for each operation, also for one without a loop, such as a sign that is turned. In `brake` and `position` a constant
and a turned sign are one step too, and so is each ramp that `careful` of `brake` tries, at most 20. Each word that a search tries costs one step more, except in `longest`,
which shortens a last ramp under [limits per direction](velocity-state-1dof.md#limits-per-direction) and counts only the operations of each probe.
The counter is a parameter `work`, and no answer depends on it.

| Clause | What it says |
|---|---|
| `steps` of `add_mul`, `le` and `shift` | the **exact** number of steps, from the lengths of the operands: the longer length plus 1, and for a shift by `k` bits the length plus `k / 32 + 2` |
| `steps` and `least` of `mul` | at most `1 + a (a + b + 2)` steps for `a` and `b` words, and at least `a + 1` |
| `size`, `length` of every operation | how long the result is at most |
| `steps` of each comparison | at most 50,895 for the headroom, 132,548 for the 7000 s, 1,605,461 for the phases of a stop, 67,994 for `exact_fits` of `position` |
| `steps` of `brake::motion::stop_counted` | at most **1,788,924** in a call. There is no lower limit: a body that always reports 0 [is not refused](../tests/attacks/brake/src/wrong.rt) |
| `steps` of `limit_counted`, `within_counted` of `ramps::input` | at most 95 to check that a limit is in the range, 154 that a number is within a limit |
| `steps` of `position::motion::between`, `fastest` and `fits` | at most 67,994: one comparison. A stop asks `between`. There is no lower limit: where floating-point numbers decide the comparison, 0 is the right number, and a body that always reports 0 [is not refused](../tests/attacks/position/src/wrong.rt) |
| `steps` and `least` of the operations of `ramps` | at most a formula in the lengths of the operands, such as `4 a b + 6 (a + b) + 1` for a product on the heap; at least 1 |
| `work` of `ramps::motion::search`, `solve_counted` | at most `7396 n + 1` for `n` words tried, and 1,382,340 in a solve, for numbers of the lengths that a change of speed has |
| `work` of `velocity_state::check::fastest_counted` | at most **4,241,982**: the checks of the input, up to three solves and the checks next to a jump of the least time |
| `single` of `velocity_state::check::fastest_counted` | at most 279 words and **1,395,792** steps if the target has no acceleration: one solve |
| `work` of `velocity_state::check::between_counted` | at most **4,241,172** for an exact change of at most 18 limbs, as the difference of two binary64 numbers has; nothing is stated for a longer one |
| `tries` of `velocity_state::check::between_counted` | 2 words or more with every answer, as `fastest_counted` says. Reason: without it a body that adds nothing to the counters met the contract ([`silent`](../tests/attacks/velocity_state/src/counts.rt)) |
| `work` and `single` of `velocity_state::check::fastest_directional_counted` | at most **4,527,183**; at most 342 words and 1,490,859 steps if the target has no acceleration |
| `searchless` of `motion::stop::stop_counted` | at most 1,857,203 in a stop without a search: 95 to check the speed limit, `brake`'s 1,788,924, 190 to see that no limit is infinite or zero, and `position`'s 67,994 |
| `work` of the same | at most **3,186,081** in any stop under such limits: in place of `position`'s, 1,080 to check the acceleration limit and the state against it, and `velocity_state`'s 1,395,792, since only one of the two runs |
| `least` and `tries` of the same | a step or more for each word reported, and 2 words or more with an answer that needed a search |

The proofs ([brake](../rattle/brake/proofs/Work.antt), [position](../rattle/position/proofs/Work.antt), [ramps](../rattle/ramps/proofs/Steps.antt), [velocity_state](../rattle/velocity_state/proofs/Steps.antt)) go from
operation to operation with one lemma for a sum, one for a product and one for a comparison. They use the lengths only, not how a number is stored.

**Which stops run no search:** `Counted` in [`specs/Stop.antt`](../rattle/motion/specs/Stop.antt), that is from every state within the limits, from
every state without acceleration, and without a jerk limit. For these the clause `counted` proves that the counter of the searches
does not move. The other stops, from an acceleration under a jerk limit outside the limits, also run up to 279 probes on the numbers of `ramps`, and the
3,186,081 is for them. A stop of several joints is one stop for each: no clause gives their sum.

**Not limited: the steps of a stop with an infinite or a zero acceleration limit, or a zero jerk limit.** `rattle/unlimited` counts the words that its search tries, and
the stop adds one step for each, but the work of its exact numbers is not counted. Its one call of `velocity_state` has a limit since 2026-12-26 (`work` of
`between_counted`, at most 4,241,172 steps); `unlimited` does not pass that count on, and its own checks have none. So the clauses `single`, `work`, `searchless`, `counted` and `tries` ask for `Ordinary`
limits. An infinite speed limit and an infinite jerk limit are among those.

What is read from the code and not proved:

- that each operation passes its whole counter on. The limits of a call are upper bounds. From below a clause gives at least one step for each operation and each word
  tried (in `brake` the operations on exact numbers have only `grows`, so there nothing), and that a counter never goes down (`grows`, and `onward` for the words tried), so a body that loses only a part of its count meets them ([`undercounted`](../tests/attacks/stop/src/other.rt)).
  Without a search no clause says anything from below.
  [Tests](../tests/attacks/stop/src/other.rt) guard it with exact numbers of steps, so a count that is lost or added twice changes them: four stops, one for each
  comparison, take 279, 22,181, 23,449 and 1,628, two ordinary ones 12, the four ways in which a check of the limits ends 12, 83, 117 and 422, three with a search 327, 402 and 393, two cycles on exact numbers 823 and 6,461, and an end that only
  the exact sum decides 96. One more compares a positive with a negative number.
  In a trial (2026-12-25) 17 places that hand on or add a count in `ramps::nat`, `ramps::fixed` and `ended_counted` were made to lose it, one at a time: a test
  failed for 14 of them, and a proof for the other three. The tests see what those cases run, and nothing else.

**What a step leaves out**, on purpose. All of it is a constant for each operation or each call, or is bounded by the steps:

- float code, tests on words and the arithmetic of the enclosures inside one phase or one word tried: straight-line code;
- the passes of the outer loop of a product in `ramps` (`mul` in [`limbs.rt`](../rattle/ramps/src/limbs.rt) and [`fixed_limbs.rt`](../rattle/ramps/src/fixed_limbs.rt)):
  a product of `a` by `b` limbs passes it `a − 1` times without a step of its own. Each pass holds at least one counted pass of an inner loop, so the passes are fewer
  than the steps;
- **the copies of buffers in a cycle.** Making a buffer costs one copy of its 2,760 bytes, 345 words, whatever it holds. A cycle on exact numbers makes at most 50, about
  17,000 words, more than the 6,449 steps of the longest sample tested of a motion without a timing. Where the enclosures decide the state and the end, 12 are left, for the jerk. These numbers are counted in the source, one for each `blank()`. A motion with a timing takes about 100;
- the copies of a vector that grows, in a stop: the numbers of `brake`, `position` and `ramps::nat` are on the heap and grow by `push`. The calls of the allocator are not counted;
- `rotate_left` of the standard library, which drops the low zero limbs of a number in a buffer. It is counted as one step for each limb of the number, which is an assumption:
  the contract of the library does not say how much it does.

The bounds are far above what occurs, because they take the longest number of every word and count leading zeros. Most stops run exact numbers only
to check the speed limit: 12 steps with a limit of 5.

Until 2026-12-26 the checks of the limits were not counted, though they compare exact numbers: a stop that took these 12 steps reported none. They run as before, so no answer changed,
only the count and with it the limit, by 1,863 steps. The limit without a search is lower than before (1,929,280), because it no longer allows for a requested duration, which a stop never has.

It went down once more, from 1,859,387 to 1,857,203, when `position` took over from the solver `scurve` ([who answers an S-curve](jerk-velocity-1dof.md#who-answers-it)):
its one comparison near 7000 s takes at most 67,994 steps, where that of `scurve` took 70,178. The 3,186,081 does not depend on it.

The limit rose once more, by 4,304 steps, with [limits per direction](velocity-state-1dof.md#limits-per-direction): the solver for a change of speed now compares the end of
its last ramp with the limit there, also where both limits are the same, and checks and reads the limit of each direction.

No answer changed: 3,000,000 stops ([`tests/compare_stops.cpp`](../tests/compare_stops.cpp), seed 7) and 1,500 control loops have the same bytes in the library of `d07bf76`. On the
development PC an ordinary stop takes as long as before (55 ns), and one with an exact comparison of the headroom 934 ns instead of 876 ns.

Nor did an answer change when the numbers of `ramps` began to count: the same 3,000,000 stops and 1,500 loops have the same bytes in the library of `9595ffd`. Against the library
just before (`fec1119f`), on the same PC, an ordinary stop takes 1 to 3 ns more, a stop with an exact comparison 957 instead of 938 ns, and a cycle that follows the same 0.48 µs.

`recovery` is the first crate with the first way: its own `search` counts, with the clauses `only` (one word fits),
`count` and `most` (at most 93), and `recover` drops the count. The two searches of `multi_axis`, which are loops, have
the same three: `exact` (one word), `count` and `most`. `count` was added on 2026-12-25: with `most` alone a search that reports 0
passed ([`silent_first`](../tests/attacks/multi_axis/src/wrong.rt)). All three crates use one probe rule and one proof of the
93, in [`rattle/ramps`](../rattle/ramps/specs/Search.antt). For that, `pick` of `multi_axis` now stops growing its step at
`2^59` instead of `2^60`, which alters no step, since the steps are powers of 8 from 1 and `2^60` is the first past both. It writes its
midpoint as `(lo + hi) / 2`. No answer changes: `exact` names the word without
the rule.

A clause bounds **the work of one probe** in two places only: the search of `ramps`, with at most 7,396 steps for each word tried on numbers of the lengths that a change of
speed has ([below](#the-work-of-the-exact-numbers-in-a-stop)), and the sampling of `motion` and of shared motions, whose whole work is limited ([below](#the-work-of-a-following-cycle)). No clause does so for `recovery`, `multi_axis` and `plan`. In `multi_axis` the number of caps is in no contract either.

The largest count that occurs is 85 (found by `tests/search_probes.py`, a model of the rule checked against trying
every answer and guess on small brackets): the proved 93 is 8 above it. Both are far below the bound that the
termination proof of the shipped code gives, the width of the bracket: `4.8·10^18`.

For straight-line code there is nothing to count: `velocity` has no loop and no recursion, so each of its
operations runs at most once per call and its step count is the length of its text. `python tests/loops.py`
lists none in it and in `controller`, and one in `velocity_state`: `longest`, below.

### A following cycle

**The first way is used where a control cycle follows a trajectory.** The searches of `motion` are the shipped
code and return their count; nothing here is a copy, and they count by the rule and the lemmas of `ramps`
([`specs/Search.antt`](../rattle/ramps/specs/Search.antt), [`lemmas/Search.antt`](../rattle/ramps/lemmas/Search.antt)),
as `recovery`, `multi_axis` and the solvers do. What is proved, by `bazel build //ramps //motion //controller`:

| Function | Clause | It says |
|---|---|---|
| `motion::sample::search` (exact numbers), `motion::near::below` (enclosures), `motion::plan::search` (the heap numbers of `plan`) | `count` | the number returned equals `probes` of the bracket, the guess, the first step and the word returned: the number of brackets on the way to that word |
| `motion::near::below` | `stopped` | where an enclosure cannot tell, the search ends without a word, and the number returned equals `stops` of **some** word inside the bracket: the brackets on the way to that word, its own included. Which word it is, no clause says |
| the three | `most` | that is **at most 100**, for every bracket up to the word of `+∞`, every guess, every first step and every outcome of the test: 1 + 63 + 20 + 15 + 1 |
| `motion::cycles::sample_cycle_counted` | `most` | its second result, the words that all its searches tried, is **at most 600** |
| the same | `limbs` | its third result, the length of its longest exact result, is **at most 259** limbs of 64 bits |
| the same | `steps` | its fourth result, the work of the cycle, is **at most 1,110,000** steps ([below](#the-work-of-a-following-cycle)) |
| the same | `least`, `passes` | a step or more for each word reported, and with an answer 7 more |
| the same | `exact`, `bounds`, `arrives`, `only` | the clauses of `sample_cycle`, unchanged, on its first result |
| `controller::control::follow_counted` | `most`, `limbs`, `steps` | the same numbers for an `update` that follows, whose whole work, jerk included, is **at most 1,168,340** steps, or **2,675,235** for a motion planned with a timing, and 93,000 more with a way back (the words of the search that rounds the jerk of such a motion are not in the first number), next to the clauses `Followed`, `Kept`, `Ending` and `only` of the private `follow` that `update` runs |

`sample_cycle` is the same private function as `sample_cycle_counted` with the three numbers dropped, and the
`update` of the controller runs the same `follow` as `follow_counted` and drops them too. The C functions are
unchanged and report nothing.

**Where the 600 comes from.** A cycle asks the enclosures first (`near::state_at`: the time `count · cycle` as an
enclosure of the exact product, the seven phases, three searches, which all run). Only where an enclosure
comparison cannot tell does it compute on exact numbers: the walk through the phases and three more searches. Six
searches of at most 100 words. `ended` asks the enclosures first too (`near::ended`) and runs no search on either
path. The jerk of a motion planned without a timing has no search. With a timing the motion is a [shared one](#a-cycle-on-a-shared-motion): three searches for the state, and one
for the jerk, which `follow_counted` does not count. `duration` is not part of a cycle; it asks the enclosures first as well (`near::lasts`: the seven phase
lengths and one search), and runs one more search on exact numbers where they cannot tell.

**Every exact number of the cycle is in a buffer of 340 limbs** (`ramps::buffer`, `ramps::fixed`; 272 until the
[shared motions](#a-cycle-on-a-shared-motion) were moved there too), not in memory
from the allocator. Each operation of `ramps::fixed` requires that its result fits the buffer, and states how
far the limbs of its result reach below and above the unit; the proofs of `motion` show the `requires` for every
trajectory of finite words, the ones that `sample` accepts, so **nothing is refused that was answered before
and nothing aborts**. The reach of a phase time is at most 70 limbs, of the walked position at most 259. So
every limb loop of the cycle runs at most 340 times: that bound is the type's invariant, and the number 259
that a cycle reports is the length of the longest of its three results.

**An exact number is written into a number that the caller lends** (since commit `582270fa`). An operation of
`ramps::fixed` takes the place of its result as its first argument, `set_plus(out, x, y)` where it was
`plus(x, y) -> F`, and its clauses are the ones it had, about `out.new` where they were about `result`: this is
the whole change in [`statements/ramps.txt`](../statements/ramps.txt). The reason is time: a number was 2,200
bytes then (2,750 now), and returned by value it was copied for every result
([measured](#a-cycle-before-and-after-the-numbers-left-the-heap)). The walk of a sample makes its numbers once
(`motion::sample::at`) and lends them to every phase. The borrow rules keep a lent result apart from the
operands, so nothing is proved about that. The limbs of a buffer are slots of `std::slot` that are not written
before they are used; the invariant of `ramps::buffer::Limbs` says that the first `n` are full. The functions
that answer (`sample`, `duration`, `sample_cycle`, `ended`, `jerk`, `length`, `update`, `stop`) have the signatures
and the clauses that they had. The functions of `motion::sample` that hand out exact numbers changed with the
numbers: `phase` and `advance` write into lent ones, `advance` has a new `requires reach`, `initial` is public for
`queries`, and `below` is private (public again since 2026-12-26, for the crate `outside`).

#### The work of a following cycle

The steps are those of [a stop](#the-work-of-the-exact-numbers-in-a-stop), counted by the operations of `ramps::fixed` in the parameter `work`. The enclosures have no loop
inside an operation: a cycle adds one step for each word that they try and one for each of the seven phases, for the state and again for the question whether the motion has ended.
A cycle has three parts, in [`rattle/joint_modes/src/clock.rt`](../rattle/joint_modes/src/clock.rt): the state, the question for the end, and the jerk. A motion planned with a timing is a
[shared one](#a-cycle-on-a-shared-motion), without enclosures and with up to nine phases in two rows, so its limit is higher:

| Part | Steps at most, a motion of its own | With a timing |
|---|---:|---:|
| the time, on exact numbers: `count · cycle`, or 128 bits of the clock after a change of the cycle time | 180 | 425, with the choice of the end |
| the state (`read` and the time; `sample` of the clock) | 1,102,419; the clause says 1,110,000 | 2,433,036 |
| whether the motion has ended (`ended`) | 28,193 | 530 |
| the jerk, its rounding included (`jerk`) | 30,147 | 241,669 |
| **the cycle (`follow_counted`)** | **1,168,340** | **2,675,235** |
| the same for a motion with a way back: 31,000 more for each of the last three parts | 1,261,340 | 2,768,235 |

Which of them applies is `steps-of` in [`rattle/controller/specs/Lib.antt`](../rattle/controller/specs/Lib.antt). A motion with a [way back](start-outside.md) is
followed by [`rattle/outside_joints/src/clock.rt`](../rattle/outside_joints/src/clock.rt), which asks each time whether the main part has begun: at most 29,300 steps, nearly all of them one search
for the end of the whole rounded up, which only a motion in whole cycles needs. The rest up to 31,000 is for the times of the main part, which can be one limb longer. The clause `passes` says that a cycle with an answer reports 15 steps or more, and one for each word tried.

The limits come from the lengths of the numbers alone and hold for every trajectory of finite words. In [the test](#the-allocator-counted) a
following cycle took at most 2,091 steps, or 5,231 with a timing, and a sample of arbitrary words at most 6,449, or 4,488 for a shared motion. A stop took at most
2,560 there, and 23,449 in the test of its counts. A step is not a time: the times are [measured](#a-cycle-before-and-after-the-numbers-left-the-heap).
A cycle of the loop for several joints has no such number: each joint keeps to these limits, but no clause adds them up.

#### A cycle on a shared motion

The loop for several joints samples the motion that a joint shares with its group with
`shared_motion::sample::sample_cycle`. It computes in the same buffers since 2026-12-25, so **such a cycle asks for no
memory either** (tested, [below](#the-allocator-counted)). It has no enclosures: every cycle walks the at most nine phases
of one or two rows on exact numbers and runs three exact searches.

| Function | Clause | It says |
|---|---|---|
| `shared_motion::sample::sample_cycle_counted` | `most` | the words that its three searches tried are **at most 300** |
| the same | `limbs` | the longest of its three exact results has **at most 336** limbs |
| the same | `steps` | its whole work is **at most 2,432,867** steps |
| the same | `exact` | the clause of `sample_cycle`, unchanged, on its first result |

The phases are in a list with room for nine, in the caller's stack. `shared_motion::sample::walk` calls itself once for each and has no
buffer of its own: it is lent two states and hands them on. Before it, the test of the words adds up the phases of each row
(`fills`, once for each phase) and refuses a negative one. Whether the motion has ended is one comparison of the duration
with `count · cycle`, in buffers too. The counts are those of [the clauses above](#a-following-cycle): what they do not
say holds here too. That `sample_cycle` has one answer for a shared motion is not a clause of it, but it follows from `exact`:
[`Samples.antt`](../tests/attacks/joint_modes/proofs/Samples.antt).

**What these clauses do not say.**

- `most`, `limbs` and `steps` say "at most". `passes` refuses a `sample_cycle_counted` that reports 0 for everything, but one that reports 0 words, a length
  of 0 and 7 steps meets the clauses, and so does an exact path that leaves out the words of one search: both are kept as **accepted** trials in
  [`tests/cycle_refused.sh`](../tests/cycle_refused.sh). Only the number of a search that returns a word is
  bound from both sides, by `count`.
- **Where a search on enclosures ends without a word, its number is bound from above only.** `stopped` excludes 0
  and every number that no word of the bracket gives, but it does not name the word that could not be placed: the
  comparison of two enclosures claims nothing where it does not tell, so no clause of the search can. A search
  that gives up after 20 words and reports 1 meets every clause; it is the third **accepted** trial. It would
  undercount in just the cycles that go on to the exact numbers.
- That the cycle's number is the sum of its searches is read from
  the bodies of `cycles::read`, `near::given` and the two `toward`: each adds up what its searches return, and
  no other loop of the cycle runs more than seven times. For a shared motion the bodies are `shared_motion::sample::read` and
  `toward`, and `walk` calls itself at most nine times for a row, for two rows at most.
- The length that a cycle reports is that of the longest of its **three results**, not of the numbers on the way
  to them: those are bound by the invariant of the buffer, 340. It is 0 where the enclosures answered, and also
  where exact numbers decided and all three results are 0. So a 0 does not say that the enclosures answered; a
  length above 0 says that they did not.
- As for the pattern, the number is what the program reports. That each word tried costs one test, and that a
  test is a fixed list of operations on numbers of bounded length, is read from the bodies of the two searches.
- **No theorem says that the cycle does not call the allocator.** Rattle's logic cannot state it. It is read
  from the sources (no vector in `ramps::buffer`, `ramps::fixed_limbs`, `ramps::near`, `motion::near`,
  `motion::cycles`, `shared_motion::sample`, `shared_motion::phases`, `joint_modes::motion` and `controller::control::follow`, and in `ramps::fixed` and `motion::sample` only in the
  two functions that hand a number to the heap, `fixed::heap` and `sample::length`, which no cycle calls) and
  **tested**: see [below](#the-allocator-counted).
- **What still asks for memory, by design**: `plan`, `stop` and `protective_stop`, `replan`, the planners for
  several joints (`joint_modes`, `group_motion`, and the cycle of `joint_loop` that plans), `shortest_times`, and the questions
  of `queries` (extrema, first passage), whose legs are computed in buffers and handed out in vectors. Their
  exact phase lengths come from the same functions as the cycle's, through `sample::length`.
- The steps are a limit from above, computed from the longest numbers that the clauses allow. From below they are tied to the words tried
  and the seven phases only, not to the operations on exact numbers.
- Nothing here covers an `update` that plans or `plan`. For `stop` and `protective_stop` see [above](#the-work-of-the-exact-numbers-in-a-stop).

### The allocator, counted

[`tests/programs/cycle_cost`](../tests/programs/cycle_cost/src/main.rt) is a test program with its own allocator, which counts
every request and passes it on. It runs the functions below on the cases that
[`tests/check_cycle_cost.py`](../tests/check_cycle_cost.py) writes (the cases of the library's own checks,
small moves under limits near `1e9`, changes down to `5e-324`, trajectories of arbitrary finite words that
`plan` never returned, and every motion stopped within its first cycles) and prints, for each, the requests
during the calls, the numbers that the counted cycle reported, and times. The checker fails when a row is
missing, twice there or unasked for; when the case that makes one vector is not counted as one request (a
counter that is stuck); when a part has no case that was answered; when the replay through `follow_counted`
gives other bits than `update` did; when one of seven fixed cases did not run or reports another number of steps than the one written down; when a cycle reports more steps, words or limbs than its proved limit, or a stop more steps or words; on **any request during** `sample`, `jerk`, `duration`, `sample_cycle`,
`ended`, an `update` that follows, before or after a protective stop, or a cycle that follows of the loop for
several joints (three joints with the request of the case, on motions of their own and as a group); and when **no
counted cycle reported an exact number** in `update` that follows, in `update` after a stop, in `sample_cycle`, or in
a shared motion, or in one at its start, where the exact state has a branch of its own. Without the last, every row
could come from the enclosures, which never ask for memory.

A stop made after its motion has ended never needs an exact number (0 of 59,850 cycles in the cases before), so
the stops within a motion were added, at a cycle time of 0.25 s: 7 of these 1,254 stops are followed by a cycle
on exact numbers. In a search of 28,800 stops within a motion with cycle times from 0.001 s to 3 s, the 91 that
were all had 0.25 s.

Since the loops have a minimum duration, whole cycles and a cycle time that can change ([loop-durations.md](loop-durations.md)), the same is counted
for them, and was **0** in each of these cases too: one joint with a duration in whole cycles, 60 of them or more (100,845 cycles, 100,029 of them on
exact numbers), the same after its cycle time has changed (100,845), and three joints, by themselves and as a group, with such a
duration and a change of the cycle time halfway.

**Result** (2026-12-25, the library with shared motions in buffers; 6,148 cases, 21,050 rows; the same counts under
x86-64 emulation on an Apple-silicon Mac and natively on an Intel Xeon, but for the 40 shared motions at their start, which were added after and ran on an AMD Ryzen):

| Part | Cases | Calls | Requests for memory | Most in one call | Counted cycles that reported an exact number |
|---|---:|---:|---:|---:|---:|
| `update` that follows | 2,508 | 197,549 | **0** | 0 | 322 |
| `update` that follows after a protective stop | 1,599 | 68,881 | **0** | 0 | 10 |
| a cycle of the loop for several joints that follows, three joints, each on its own motion | 2,508 | 197,549 | **0** | 0 | not reported |
| the same, three joints that are to arrive together | 2,508 | 197,233 | **0** | 0 | 528,063 samples of shared motions |
| a sample of a shared motion of arbitrary words, 40 of them at its start | 1,040 | 5,200 | **0** | 0 | 5,180 |
| `sample_cycle` | 1,654 | 77,240 | **0** | 0 | 475 |
| `ended` | 1,654 | 77,240 | **0** | 0 | not reported |
| `sample` | 1,654 | 77,240 | **0** | 0 | not reported |
| `jerk` | 1,654 | 77,240 | **0** | 0 | every call: it has no enclosures |
| `duration` | 1,654 | 3,254 | **0** | 0 | not reported |
| `protective_stop` (reported, not required) | 2,307 | 4,851 | 103,322 | 1,707 | |
| `plan` (reported, not required) | 255 | 1,275 | 104,975 | 554 | |

The most words that a counted cycle reported was 23, against the proved 600, and its longest exact result had
67 limbs, against the proved 259 (on arbitrary words; 19 limbs on planned motions). The last column is a lower
bound: an exact cycle whose three results are 0 reports a length of 0. `sample` and `duration` have no
counted form and `ended_counted` gives its steps only, so the test does not know which of their calls were on exact numbers; the last trial below does. The
samples of shared motions reported at most 14 words and 96 limbs, against the proved 300 and 336, and each gave the
same bits as its counted form. In 274 of the 2,508 groups no joint shared a motion: they go from rest to rest, or
were refused.

**The test fails when it should.** Six trials, each taken out again:

- One line that makes an empty vector with room for four numbers, put into `cycles::ended` (on the library of
  `2c32083`): 3,307 failures, one request in every call of `update` that follows and of `ended`.
- The same line put into `cycles::read` **after** the enclosures, where only the exact numbers run: 255 failures,
  with 322, 10 and 675 requests in `update` that follows, `update` after a stop and `sample_cycle`. So a
  request in the exact path alone is seen in all three.
- The cases without the stops within a motion: 1 failure, `after: no counted cycle reported an exact number`.
- The same line put after the enclosures into `cycles::ended`, `sample` and `duration`, which do not report whether
  they ran on exact numbers: 20, 772 and 556 requests, in 4, 211 and 112 rows. So the cases do reach the exact
  numbers of all three. For `ended` these are four of the trajectories of arbitrary words; no `update` that follows
  a planned motion reached them, and a case that no longer does would not be noticed.
- The same line put into `shared_motion::sample::read`: 3,274 failures, one request in each of the 528,063 samples of the groups
  and of the 5,200 of arbitrary words, and none elsewhere.
- The same line put into the branch of `shared_motion::sample::exact` for the start of a motion: 40 failures, in the 40 cases at the
  start and in no other. Before these cases were added that branch was never run, and the test would have passed.

The first three were run on the library of `97a36939`, before the merge, the fourth after it, the last two with shared motions in buffers. So the test does not prove that a cycle is
free of the allocator; it shows that on these cases none of 978,626 calls asked for memory, that it sees a single
request, and that the exact numbers were among what it ran.

The program is not proved (`proved = False`): its allocator wraps the heap of Rattle's library without the proof
that the wrapper is an allocator. It links the proved crates, nothing links it, and it is kept outside `rattle/`,
where every target has to be proved ([what you have to trust](../docs/trust.md#what-no-contract-covers)).

### The numbers

Believed bounds, from the code and the model of the search rule. Proved for the shipped code are the 93 probes per search of
`multi_axis` (in the row of `plan_axes`), of `ramps` (the rows of `plan` with 2 or 3 searches in a solve, and `stop`, with at most 279 in
a call, or 837 with an infinite or a zero acceleration limit, or a zero jerk limit) and of `recovery`, which the library reaches from a start outside the limits, and 100 per search of `sample`,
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
| `plan`, an infinite or a zero limit | where a limit is zero none, or 2 or 3 (85) for the time in which a joint goes on as it is; else as the row for any state (position with a jerk limit) or for a moving state (the others) | exact arithmetic of fixed shape for the kind of the input and for the largest number below `1e9` in place of a missing limit |
| `replan` | as `plan`, and where the input held asks for the same, as one `sample` | twice seven exact phase lengths in buffers, then some products and one comparison on numbers of the heap; allocates |
| `sample` | 3 on enclosures; only when those cannot tell, 3 more on exact numbers. **Proved: at most 100 words in each, 600 in a call** (88 occur in the model) | one loop of 7; exact numbers in buffers, nothing allocates |
| `duration` | 1 on enclosures; only when those cannot tell, 1 more on exact numbers. **Proved: at most 100 words in each** | seven phase lengths; exact numbers in buffers, nothing allocates |
| `move_sample` | as `sample` for a joint outside a group that moves; in one, 3 on exact numbers (88), **proved: at most 300 words** | in such a group two walks over at most 9 phases, on numbers of at most 337 limbs in buffers (the results have at most 336); nothing allocates |
| `move_duration` | as `duration` for a joint outside such a group, otherwise none; in one after a way back, one on exact numbers for the sum rounded toward zero | |
| `move_recovery` | as `recovery` | none |
| `move_jerk` | none for a joint outside a group that moves; in one, 1 on exact numbers (88), to round the jerk. **Proved: at most 100 words** in the search; no function reports the number | as `jerk` for a joint outside such a group; in one, a walk over at most 9 phases for each of the two rows, on exact numbers in buffers; nothing allocates |
| `moves_duration`, `n` joints | `duration` for each joint, then for the first and the last one again | two loops over the joints with an exact comparison each; allocates |
| `sample_cycle` | as `sample`. **Proved: at most 600 words in a call**, reported by `sample_cycle_counted` | as `sample`, **at most 1,110,000 steps in all, proved**; the longest exact result has **at most 259 limbs, proved** |
| `jerk` | none | seven phase lengths and a comparison for each, on exact numbers in buffers; nothing allocates |
| `ended` | none | on enclosures: seven phase lengths, two products, one comparison; where that cannot tell, the same on exact numbers in buffers |
| `stop` | none within the limits: that the counter does not change is **proved**, that `brake` has no search is read from its body. Outside them, velocity control: 2 or 3 (85), in one solve; **at most 279 probes in a call, proved**. With an infinite or a zero acceleration limit, or a zero jerk limit, position control's solver answers: **at most 837, proved** | float loops of 16 and 4; all exact numbers and those loops together **at most 3,186,081 steps, proved**, and 1,857,203 without a search. With an infinite or a zero acceleration limit, or a zero jerk limit, **no limit on the steps is proved** |
| `plan_axes`, `n` joints | per joint at most 4 (84), plus 3 searches (78) whose every probe is a loop over the joints, for a straight line | loops over the joints |
| `plan_joints`, `n` joints | `plan` for each joint, then `plan_axes` for the group, or the search for a common duration of [`durations`](../rattle/durations/NOTES.md) if it moves or has a setting | loops over the joints, and one over all pairs of joints with an exact comparison. Several joints on a line that move: at most 14 passes over the joints, and for each three quotients rounded down, a search of 88 probes each |
| `extrema`, `move_extrema` | 4 on exact numbers, by halving (63) | loops over the phases, 7 for a trajectory and at most 18 for a joint of a group, exact and allocating |
| `first_time_at`, `first_time_at_speed`, `move_first_time_at`, `move_first_time_at_speed` | at most 1 on exact numbers, by halving (63): on the phase that is there first, or of the end | as `extrema` |
| `phases`, `move_phases` | 6 on exact numbers (88; at most 100 proved, by the contract of the search) for each phase that takes time | as `extrema` |
| `check` | at most 1 on exact numbers (88), for the speed limit that applies under position control with a jerk limit | one loop of at most 20 over the rules |
| from a start outside: `plan`, `replan`, `stop` | as `plan` without a solve, then `check` and at most three searches for the way back: two in `recover` or one for a quotient, one for the usable acceleration limit; then two of `sample` for the state between the parts, and `plan` from there | as those |
| `recovery` | one on exact numbers, for the sum rounded toward zero; none without a way back | none |
| `check_axes` | none | one loop of at most 20 over the rules for each joint |
| `shortest_times` | per joint 1 on exact numbers (88; at most 100 proved, by the contract of the search), for the time rounded toward zero | `check_axes`, then a loop over the joints |
| `controller`, `set_cycle`, `release`, `halt` | none | none |
| `update` that follows | `sample`, `ended` and `jerk` of `outside_joints::clock`. **Proved: at most 600 words for the state, with results of at most 259 limbs, or 336 for a motion with a minimum duration or in whole cycles**, reported by `follow_counted`. For such a motion the state takes at most 300 words after a way back, and `jerk` has one more search, to round it (none on the way back): at most 100 words, proved for the search and not counted by `follow_counted`. So a cycle tries at most 600 words in all, by reading the code. For the other motions `jerk` has no search. The time in the answer has no search, before a change of the cycle time and after it: one product, or one conversion of 128 bits and one product | as those two, and the exact phase lengths of `jerk` in every cycle, **at most 1,168,340 steps in all, or 2,675,235 for a motion with a minimum duration or in whole cycles, and with a way back at most 93,000 more, proved**; nothing allocates |
| `update_timed` | as `update`; when it plans with a timing, `plan_joints` for a group of one | as those |
| `update` that plans | as `plan`, then as above | |
| `protective_stop` | as `stop` | |
| `several.controller`, `several.set_cycle`, `several.release` | none | `several.controller`: a loop over the places given; `several.set_cycle`: three over the joints; `several.release`: none |
| `several.update`, `several.protective_stop`, `n` joints | `update` and `protective_stop` as above for each joint; when it plans, `plan_joints` for those that changed | loops over the joints, and when it plans one over all pairs with an exact comparison |
| the C functions | as the function each wraps | `motion_plan_axes`, `motion_check_axes` and `motion_shortest_times`: one loop over the joints more, or none, `motion_plan_joints`: five, two of them in `settle`, `motion_moves_duration`: one, `motion_joints_controller_…`: at most two; a reason: one over the 96 bytes of its text |

**A solve** is one run of the solver for one displacement or change of speed. `plan` needs one, but next to a jump of the least
time up to three: for the move, for the number at which the direct motion ends, and for the word below it. Until 2026-12-25 this
table counted one, which was wrong since the tolerance at a jump was added.

By the same reading a refused input costs no more than an accepted one: a refusal is either a check before any
search or the outcome of searches that ran their ordinary course, and the counts above are over both. Null
pointers and bad codes return at once.

The search for a common duration, in `fixed_duration_general` and `moving_axes_general`, has known bounds on its own recursions: at most 429 halvings of a limit, and for `n` joints at
most `16 n` moves of the duration, each a search of at most 12 tests from a guess and a bisection of at most 63 steps ([notes](../rattle/moving_axes_general/NOTES.md#what-is-proved)). For a group in which the limits of some joint differ between the directions (`together`) the bisection has 63 steps too, but the number of moves of the duration has no proved bound: only that every move goes forward, so that the search ends ([spec](fixed-duration-general.md#several-joints-some-with-different-limits)).

### The size of the numbers

The exact numbers are a sign, 64-bit limbs and two limb exponents. Their cost per operation is the product of
the lengths for a multiplication and the longer length for a sum or a comparison.

**In `sample`, `duration`, `sample_cycle`, `ended` and `jerk` the length is bounded by a theorem.** Their numbers
(`ramps::fixed`) have the limbs in a buffer of 340 with a length. Each operation requires that its result fits and
states how far the result reaches below and above the point (`low`, `high`); `motion` proves each `requires` for
every trajectory of finite words. The longest number, the position of a sample times `6 j²`, reaches at most 103
limbs below the point and 156 above it: 259 limbs. The motion that a joint shares with a group is in the same
buffers: its numbers are times the weight of two rows and the numerator and the denominator of a scale, and the
longest reaches at most 137 below and 199 above: 336 limbs. The size `e` that contracts carried before could not serve for
this: it bounds the exponents, by up to `2^51`, not the limbs.

**The numbers of the heap (`ramps::nat`) state a window**, the number of whole limbs that a number reaches to
either side of the point: at most 17 for a word, the sum of the windows for a product, the larger one plus 1 for a
sum. A number has at most twice as many limbs as its window. A number in a buffer that is handed to the heap
(`ramps::fixed::heap`) has the larger of its two reaches as its window, so the sum of the phase lengths that
`replan` and the planners for several joints compare has a window of at most 43. The other solvers and `plan` do not state windows yet: only the numbers of `velocity_state` and of the solve in `ramps` have them, by the clauses `limbs`; believed for the others, from the degree `k` of each expression: about `33 k + 2` limbs, and about 18 per
degree for inputs that `plan` accepts.
The older numbers of `brake`, `position` and `position_jerk` (32-bit words, recursion, leading
zeros kept) have lengths fixed by the shape of each expression. In `brake` and `position` the contracts give them (the clauses `length`), and the proofs add
them up: at most 679 words. For `position_jerk` no clause does.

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
| the former `position_jerk_state` on edge-heavy inputs, an older version | 15 ms | x86-64 emulation on an Apple Silicon Mac |

### A cycle before and after the numbers left the heap

[`tools/cycle_speed.cpp`](../tools/cycle_speed.cpp) times every call of the cases of the allocator test through
the C library, five passes, each call at its fastest pass, so that what is left is the work of the call and not
an interruption. Four libraries in turn, three rounds, all with the same bits: the one before this work (commit
`c2c8fd3`), the one with the exact numbers in arrays returned by value (`2c32083`), the one with lent numbers
(`582270fa`), and the one whose limbs are not written before they are used (`97a36939`, **now**). Native x86-64,
Intel Xeon 2.20 GHz, two cores of a shared cloud machine, 2026-12-25. Microseconds; where the rounds differ,
their range ([data](../docs/cycle-speed.json)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/media/cycle-speed-dark.png">
  <img src="../docs/media/cycle-speed-light.png" alt="The usual and the slowest call of update, sample and duration in three libraries, on a logarithmic axis: the usual update that follows fell from 5.5 to 1.4 microseconds; its slowest call was 11 microseconds before, 69 with arrays returned by value and 15 now">
</picture>

| Call | Calls | Usual (median): before → by value → now | 99th percentile | **Slowest**: before → by value → lent → now |
|---|---:|---:|---:|---:|
| `update` that follows | 197,549 | 5.5 → 1.4 → **1.4** | 9.0 → 2.9 → 2.8 | 11.0–11.2 → 68–71 → 15.9–17.5 → **14.8–15.5** |
| `update` after a protective stop | 68,881 | 5.1 → 1.3 → 1.3 | 7.4 → 2.0 → 2.0 | 11.2–11.4 → 32–33 → 7.2–7.9 → **6.7–7.8** |
| `sample` of a planned motion | 75,240 | 1.25 → 1.22 → 1.22 | 2.7 → 2.6 → 2.6 | 13.0–13.4 → 82–83 → 22.9–23.5 → **21.7–22.4** |
| `sample` on arbitrary words | 2,000 | 1.65 → 1.64 → 1.63 | 19.9 → 78 → 20.7 | 28.2–28.6 → 88.5–88.8 → 28.4–28.6 → **27.0–27.3** |
| `duration` | 1,254 | 1.52 → 0.52 → 0.47 | 2.5 → 0.90 → 0.87 | 2.7–2.8 → 17.0–17.2 → 4.0–4.1 → **3.5–3.8** |

**The usual cycle is 3.9 times shorter than before this work**: it is answered by the enclosures, as `sample`
already was, and `duration` too. **The slowest calls are those where an enclosure cannot tell**, which compute on
exact numbers: 322 of the 197,549 following cycles.

- Returned by value, an exact number was an array of 2,200 bytes that was cleared when made and copied for every
  result. The slowest cycle was 6 times as long as before this work.
- Written into numbers that the caller lends, nothing is copied: 68–71 µs fell to 15.9–17.5 µs. A blank number
  still had its 2,200 bytes cleared, 33 times in an exact cycle; with limbs that are not written before they
  are used that went too.
- **What stays, and is accepted: as the calls come in this test, the slowest `update` that follows takes 14.8 to
  15.5 µs, against 11.0 to 11.2 µs before this work; the slowest `sample` of a planned motion 21.7 to 22.4 µs
  against 13.0 to 13.4 µs; the slowest `duration` 3.5 to 3.8 µs against 2.7 to 2.8 µs.** The slowest `update`
  after a stop and the slowest `sample` on arbitrary words are not slower.

**Where the rest is.** A second job on the same kind of machine timed the libraries before and now again, and a
second time with every timed call right after the same call, made untimed on a copy of its controller, so that
its code and its numbers are in the caches. Each call at its fastest of 15 passes, compared call by call:

| Call | Slowest as the calls come: before → now | Calls now above the slowest before | Slowest right after the same call: before → now |
|---|---:|---:|---:|
| `update` that follows | 10.6–10.7 → 17.5–19.4 | 5 of 197,549 | 10.4–11.5 → **9.0–9.1** |
| `update` after a protective stop | 11.0–11.2 → 6.8–7.3 | 0 | 8.5 → 5.0 |
| `sample` of a planned motion | 12.5–12.7 → 22.2–22.7 | 14 of 75,240 | 10.1 → **9.7** |
| `sample` on arbitrary words | 27.4–27.9 → 26.0–31.2 | 0 | 22.2–22.4 → 22.1–22.5 |
| `duration` | 2.6–2.8 → 3.6–3.9 | 1 of 1,254 | 2.3 → 2.5–2.6 |

With its code and its numbers in the caches, the slowest following cycle and the slowest `sample` are no slower
than before this work. As the calls come they are: the following cycle that takes 9.0 µs right after itself takes
17.5 µs in its place among the others, and the same call took 8.8 µs before this work. An exact cycle comes once
in some 600 and finds its code and its numbers outside the caches. Before this work every cycle and every `plan`
computed on the exact numbers of the heap, so that code was in use all the time. **A control loop is the first
column, not the last**: there the rare exact cycle is 4 to 9 µs longer than the slowest cycle was: 15 to 19 µs
against 11 µs in the two jobs. **That is accepted**, for a cycle that asks for no memory and whose usual time
fell from 5.5 to 1.4 µs. How much of
that is the code and how much the numbers was not separated: an exact cycle has 33 numbers of 2,200 bytes on
its stack, 72 kB, of which it touches the first limbs of each. What would shorten it, and is not planned: shorter
buffers where a shorter reach is proved (a phase time has at most 70 limbs, 560 bytes), or the numbers of a walk
packed into one buffer.

These times are of the library before it was merged with the work on one answer (`97a36939`). That work had put
the enclosures first too, with its exact numbers on the heap. **The merged library against it**, which gives the
same bits, timed in turn on the same kind of machine (three rounds, microseconds, usual / slowest):

| Call | Enclosures first, exact numbers on the heap | Merged: exact numbers in buffers | Slowest right after the same call: heap → merged |
|---|---:|---:|---:|
| `update` that follows | 1.36–1.37 / 14.1–14.9 | 1.37–1.38 / 14.3–16.4 | 9.7–10.1 → 9.1–9.3 |
| `update` after a protective stop | 1.25–1.26 / 6.2–6.4 | 1.26–1.27 / 6.9–7.1 | 4.7–4.8 → 5.0–5.1 |
| `sample` of a planned motion | 1.18–1.19 / 15.5–15.8 | 1.19–1.20 / 22.5–22.8 | 11.1–11.2 → 9.6–9.8 |
| `sample` on arbitrary words | 1.57–1.59 / 27.1–27.4 | 1.59–1.61 / 28.0–28.1 | 22.3–22.7 → 24.1–24.8 |
| `duration` | 1.46–1.48 / 3.4–3.8 | 0.46–0.49 / 3.6–3.7 | 2.2–2.3 → 2.6 |

So the rare cycle on exact numbers costs the same in buffers as on the heap, 14 to 16 µs as the calls come; the
slowest `sample` of a planned motion is 7 µs longer in buffers as the calls come and 1.4 µs shorter right after
itself; and `duration` is three times faster in the usual case, because it asks the enclosures first now. In the
merged library the three exact searches of a sample all run where the first finds no word.

**With shared motions in buffers too, of 340 limbs** (three libraries in turn, the same bits, the same kind of
machine; microseconds, usual / slowest as the calls come):

| Call | All exact numbers on the heap | Own motions in buffers of 272, shared on the heap | All in buffers of 340 |
|---|---:|---:|---:|
| `update` that follows | 1.41 / 16.1–16.7 | 1.42 / 18.1–18.9 | 1.42 / 18.5–20.9 |
| `sample` of a planned motion | 1.25 / 16.2–16.6 | 1.25 / 22.3–24.2 | 1.25 / 16.1–17.2 |
| sample of a shared motion | 3.6 / 17.6–19.7 | 3.7 / 17.9–21.4 | **6.3 / 25.6–28.3** |
| the same, arbitrary words | 5.1 / 51.8–53.6 | 5.3 / 52.4–53.9 | 7.5 / 57.4–58.1 |

The larger room costs a joint's own motion nothing in the usual cycle. **A shared motion takes 1.8 times as long in the
usual sample as it did on the heap**, and up to 28 µs instead of 20; at the 99th percentile it is the same, 12 µs. It has no
enclosures, so every sample makes some 60 exact numbers, and making one copies its 2,760 bytes
([why](../rattle/ramps/NOTES.md#numbers-without-the-heap)). Enclosures for shared motions, or a smaller room for the
short numbers, would shorten it; neither is done.

Before this work the slowest cycle also called the allocator, whose time has no bound in this library and whose
refusal aborts; these numbers do not show that. They are still measurements of 2,508 runs of the controller,
1,254 sampled motions and 400 trajectories of arbitrary words on one machine, not bounds: single passes of a
call were seen at 9 ms now and at 3 ms before, when the machine interrupted them.

Sources of the first table: [speed.md](../docs/speed.md), the
notes of [`controller`](../rattle/controller/NOTES.md#time-per-call) and
the former [`position_jerk_state`](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md#running-time). Random searches miss slow inputs:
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

The contracts of a following cycle have their own trials in
[`tests/cycle_refused.sh`](../tests/cycle_refused.sh), against the proofs of `motion`. The enclosure path of
`sample_cycle` and `ended` adds no clause and no allowance: it is proved against the published clauses, whose
time is the exact product `count · cycle`. Refused:

- a search, on exact numbers (in buffers or, for `plan`, on the heap) or on enclosures, that does not add one per word
  tried, or that adds two: at `count`;
- a bound of 87 words in place of 100: at `most`, and 88 occur in the model;
- a `probe` that grows its step fourfold: at its clause `exact`;
- a cycle on enclosures at the rounded time `(count as f64) * cycle`; one that takes a negative cycle time (at
  count 0 the time is 0 whatever the sign): at the clause of `near::state_at`;
- an end that leaves out the last phase (it says "ended" too early); an end that says yes where the enclosures
  cannot tell: at the clauses of `near::ended` and `ended`;
- an exact cycle that stands still at the start, and one that writes the scale of the position into the number
  that the search then uses as scratch space (a mistake that lent numbers make possible): at the clause of
  `cycles::read`;
- a `duration` on enclosures that leaves out the last phase, one that returns the float guess without the
  search, one that answers for a scale that is not positive: at the clauses of `near::lasts`; an exact
  `duration` of zero where the enclosures cannot tell: at the clause `exact` of `duration`; an exact sum of
  the phase lengths that takes the sixth phase twice and leaves out the last: at the clause of
  `sample::length`;
- a `sample_cycle_counted` that reports 0 for everything: at the clause `passes`.

Accepted, and kept there as such: a `sample_cycle_counted` that reports 0 words, a length of 0 and 7 steps, an exact
cycle that leaves out the words of one search, and a search on enclosures that reports 1 wherever it stops without a
word ([why](#a-following-cycle)).

Small moves under limits near `1e9` are among the cases of the two tests of this work: the answers before and
after are compared on them bit for bit, and the cost of their cycles is measured.

## Open

- Every row of "What is proved" that says "believed" or "no".
- The counts of the searches of the solvers other than `velocity_state`, and of an `update` that plans and `plan`.
- One number for a cycle and a stop of several joints: each joint has its limits, and no clause sums the joints.
- The steps of a stop with an infinite or a zero acceleration limit, or a zero jerk limit.
- A limit from below on every count: a program that loses only a part of its steps meets the clauses.
- The lengths of the exact numbers of `plan` and of the solvers other than `velocity_state`.
- Accepted, not open: the slowest following cycle of one joint takes 15 to 21 µs where it took 11 µs with its exact numbers
  on the heap, and the slowest `sample` 22 µs where it took 13 µs, because the exact numbers are rarely used now
  and cold when they are ([measured](#a-cycle-before-and-after-the-numbers-left-the-heap)).
- A sample of a shared motion takes 6.3 µs without the heap where it took 3.6 µs on it (6% less since two tests use the numbers that they are lent, [measured](../rattle/shared_motion/NOTES.md#memory-and-time)): no enclosures, and each of its
  numbers costs a copy when it is made.
- `sample`, `ended`, `duration` and the cycle of the loop for several joints do not report whether a call ran on
  exact numbers, so the allocation test requires the exact numbers only where a counted cycle reports them. That
  its cases reach those of the first three was seen in [a trial](#the-allocator-counted), once.
- A clause that names the word at which a search on enclosures gave up: it needs one for the comparison of two
  enclosures that does not tell.
- A bound in seconds on a named machine: needs a measurement method that reaches the worst inputs, or a static
  analysis of the binary.
- The allocator: its steps per call are not counted, and its failure aborts. A cycle that follows does not
  call it, which is tested and not proved; `plan`, `stop` and an `update` that plans do.
