# What you have to trust

The proofs are checked by machine. This page lists what they rest on and what they leave out. A longer list, kept
outside the repository, is on the
[wiki](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity).

## The statements

A proof shows that the code meets a statement, not that the statement is the right one.

- **Who wrote them.** AI agents drafted the specs and wrote the Lean theorem statements, the contracts, the checkers, the list of
  allowed axioms and the CI workflows, as well as the code and the proofs. The owner of the repository gave the direction
  and reviewed the specs.
- **What CI checks about them.** CI fails if a Rattle crate's contracts or spec definitions differ from their record in
  [`statements/`](../statements/), or if a Lean theorem statement or a definition it rests on differs from
  [`lean/statements.txt`](../lean/statements.txt) ([what that covers](lean-gates.md)). A change that rewrites a record
  with them passes: reading that diff is a person's job.
- **Definitions from outside the repository.** The contracts speak of real numbers, integrals, continuity and binary64
  values as defined in Rattle's libraries at the commit pinned in
  [`rattle.yml`](../.github/workflows/rattle.yml). The Lean theorems use Mathlib's.
- **What the statements leave open.** A motion "ends on the target" only [within a stated
  allowance](verified-code.md#how-close-to-the-target), which can exceed a very small move of a joint that is moving at the
  start or the end. The limits are
  stated at every instant in the contracts of `position_jerk_general`, `multi_axis`, `fixed_duration_general` and `moving_axes_general`.
  The library's `plan` states them at every rational time, not every real one: the speed limit in position control only,
  and only until the motion ends if the target acceleration is not zero, and the jerk limit only before the end. The
  other solvers' contracts, `brake`'s among them, bound the peaks or the phase ends of a profile of fixed shape, and
  that this bounds the whole motion is not part of their public contract. No running time is proved.

## The record of the statements

- **Reading it.** Each text is in one file of [`statements/`](../statements/). A crate's file has its own text and names
  the crates it depends on, so what a crate promises is its file and theirs, and theirs in turn; `rattle.txt` has the
  pinned Rattle commit. A folder of lemmas that no spec or contract imports from is proof and is left out. A failing
  check names the crate whose record changed and the crates that depend on it.
- **Merge conflicts in it.** Merge the sources, then run
  `docker compose run --rm py python tools/statements.py update` and `git add statements`. Never edit these files by
  hand or pick a side.

## The step from Lean to Rattle

No solver's proof uses a Lean proof. The nine one-axis solvers that answer a fastest motion each prove that optimum
again in AnTT, over a definition of a motion in their own specs. `multi_axis` rests on `position_jerk`'s definition and
theorem, and `moving_axes_general` on `position_jerk_general`'s definition with a bound on one side only; neither states Lean's
many-axis theorems again. `fixed_duration_general` claims no fastest motion and has no Lean theorem for its rows. That the two
say the same thing is argued in prose ([From Lean to AnTT](lean-to-antt.md)) and checked by no program. A binary's
guarantee is AnTT's theorem; Lean is a second formalization of the same mathematics.

## The tools

- **Lean:** its kernel, Mathlib, and Mathlib's prebuilt cache, which CI downloads and compares with a recorded digest.
  CI gives the compiled `Trajectories` modules to the same kernel a second time. No second implementation of a kernel
  checks them, and Mathlib's compiled proofs are replayed only on request ([details](lean-gates.md)).
- **Rattle and AnTT:** a research preview. Its authors write that both [have known
  holes](https://github.com/anthropics/rattle#security-considerations) and ask not to use them in production. [Rattle's threat
  model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
  says what a verdict covers: among other things, proofs are about Rattle's intermediate code, so its front end is
  trusted, and that front end is known to compile some programs differently from how they read. A proved program may
  still stop for lack of stack or memory.
- **The compiler binary.** CI uses a prebuilt one, pinned by SHA-256
  ([`rattle.yml`](../.github/workflows/rattle.yml)). Building it yourself
  ([how](reproduce.md#the-rattle-binaries)) removes the need to trust that download.

## What no contract covers

- Each program's `main.rt`, which has no contract: reading the arguments, choosing what to call, the end state that it
  computes for printing, and the printing.
- The shared library. The solver crates each have a program with a proof verdict; `motion` and `ffi`, the library over
  them and its C interface, are libraries whose theorems are checked but which no program's verdict covers. The step
  that joins the crates into `libmotion.so` (`rattle_join`) checks no proof.
- The C headers, the C++ header [`motion.hpp`](../include/motion.hpp) (a hand-written layer that calls the C functions;
  [tests](../tests/motion_hpp.cpp) compare the two bit for bit), the Python wrapper, the package files for CMake
  and pkg-config, the Rust declarations a caller writes, the packaging script, and the pointers and structs a caller passes in.
- **Two crates outside the library are built without their proofs** (`proved = False`). Nothing in `rattle/` depends on them,
  and they are in no release.
  - The test program [`tests/programs/cycle_cost`](../tests/programs/cycle_cost/BUILD.bazel) counts the requests for
    memory of a control cycle. Its allocator wraps the heap of Rattle's library, and the proof that the wrapper is
    an allocator is not written. The crates that it links (`motion`, `controller`, `joint_loop`, `joint_modes`,
    `shared_motion`) are proved by their own builds. What it prints is a test result, not a theorem.
  - [`tools/bindings_trial/velocity_lib`](../tools/bindings_trial/velocity_lib/BUILD.bazel) is a copy of the velocity solver
    from an early trial of calls from Python and C++. Only that trial uses it.

## The machine that runs it

- An x86-64-v3 processor (the proved code uses fused multiply-add) and a Linux kernel as Rattle's model assumes.
  Nothing checks this at run time.
- The default floating-point settings of the thread: round to nearest, subnormals kept, exceptions masked. A program can change them, for example by
  loading code built with `-ffast-math`, and no bound holds then.
  - **What is checked, and when:** every function of the C interface, and so every call from C++, Python and Rust, first checks the
    rounding, flush-to-zero and denormals-are-zero. Under wrong settings it changes nothing and returns a reason of its own ([spec](../spec/floating-point-settings.md)).
  - **Proved** is only that there is no false alarm. Rattle's logic knows no other settings, so that wrong ones are noticed, and that the refused call changes nothing,
    is [tested](../tests/float_settings.c) on the library: every function under each of the 15 other combinations.
  - **Still assumed:** the settings stay as they are during a call. An unmasked exception is not refused: it ends the program with `SIGFPE` where it is raised.
    A Rattle program that uses the crates without the C interface is not checked.
- That a call gives the same bits again is proved for every function that `velocity`, `position_jerk`, `multi_axis`, `brake` and `recovery` offer to other crates, and for those of `position/src/motion.rt` (their clauses `exact` name one
  result per input), and for `sample`, `duration`, `sample_cycle`, an `update` of the controller that follows its motion, and `stop` and `protective_stop` (of one joint and of several) [from every state that is not outside the limits given](../spec/determinism-and-running-time.md#stops) (`only`; private helpers without one are listed in [the table](determinism-and-running-time.md#one-result-crate-by-crate)), follows from the contracts of some others, which give their result
  outright, and is otherwise tested. **Two calls, for one joint, have a proved limit on all of their exact work:** a stop, at most 3,186,081 steps (not from a state outside the limits, and not with an infinite or a zero acceleration limit, or a zero jerk limit), and a control cycle that follows its motion, at most 1,168,340, or 2,625,235 for a motion planned with a timing, and 93,000 more with a way back ([what a step is](../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). For the rest the number of probes in each search of `recovery`, `multi_axis` and `ramps` is proved; planning and the recursions of the exact numbers of `position_jerk` have no proved bound.
  **The number proved is one that the program reports.** Rattle's logic has no steps in it, so no clause can say that a program did no more than it reports. A program that reports nothing is refused where the clauses can tell cheaply: a cycle that answers reports 15 steps or more and one for each word tried, and a stop that needed a search reports 2 words or more and a step for each. [A program that loses a part of its count](../tests/attacks/stop/src/other.rt) still meets the clauses, and so does one that reports 0 for a stop without a search. That the loops and operations on exact numbers add their steps is read from the bodies. [Tests](../tests/attacks/stop/src/other.rt) ask for the exact number of steps of 13 stops, two cycles and two questions for the end, and [the check of the costs](../tests/check_cycle_cost.py) for that of seven cycles, with the jerk and with a timing, so a count lost on their way fails. Comparing the numbers with the limits cannot show that. [Some work is no step](../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop) by definition: float code without a loop, the copies of a buffer (at most 50 of 2,760 bytes in a cycle on exact numbers, about 100 with a timing), and what the allocator does when a vector grows. That such a cycle asks for no memory is tested, not proved
  ([what is proved, assumed and tested](../spec/determinism-and-running-time.md)).

## Evidence that is not proof

CI runs every binary on generated cases and judges the answers in exact arithmetic. The larger figures that the docs
quote, such as 714,391 cases, come from [runs made by hand](reproduce.md#the-measured-figures), on binaries identified
by their SHA-256.
