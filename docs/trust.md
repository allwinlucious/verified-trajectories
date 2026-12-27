# What you have to trust

The proofs are checked by machine. This page lists what they rest on and what they leave out. A longer list, kept
outside the repository, is on the
[wiki](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity).

## The statements

A proof shows that the code meets a statement, not that the statement is the right one.

- **What CI checks about them.** CI fails if a Rattle crate's contracts or spec definitions differ from their record in
  [`statements/`](../statements/), or if a Lean theorem statement or a definition it rests on differs from
  [`lean/statements.txt`](../lean/statements.txt) ([what that covers](lean-gates.md)). A change that rewrites a record
  with them passes: reading that diff is a person's job.
- **Definitions from outside the repository.** The contracts speak of real numbers, integrals, continuity and binary64
  values as defined in Rattle's libraries at the commit pinned in
  [`rattle.yml`](../.github/workflows/rattle.yml). The Lean theorems use Mathlib's.
- **A given duration with limits per direction: a refusal rests on a table in two languages.** Where the limits of
  the two directions differ, `ErrorImpossible` of `fixed_duration_general` is proved in AnTT to be what
  [a table written in AnTT](../rattle/fixed_duration_general/specs/DirectionalTable.antt) says of the target moved by
  half the allowance. The same holds where an answer says that the move needs the cap on its acceleration limits:
  that half the cap is not enough is what the table says of the pair under half of it, in which a limit below that
  stays as given. That the table then has no motion of the duration to a
  target that near, and that it has one where it does not refuse (`side_within`), is proved in
  [Lean](../lean/Trajectories/DirectionalExact.lean) (`side_far`, `side_near`) about the table of one direction,
  [`side`](../lean/Trajectories/DirectionalTable.lean), and [a script](../tools/directional_table.py) translates the
  one text to the other. No proof checker compares the two texts. A test regenerates the translation, and CI runs
  Lean's own table and the program on the same requests through an exact checker. A person can also read the two
  tables side by side: about a hundred lines each.
- **A given duration with limits per direction: an answer is proved to pass an exact test, not to keep the limits at
  every instant.** The rows that `fixed_duration_general` gives for different limits are proved to pass
  [a test written in the contract](../rattle/fixed_duration_general/specs/Directional.antt): the lengths, the
  duration, the accelerations and speeds at every switch and turning point, the end. That a motion which passes it
  keeps the limits between those points is no part of the contract of this program. For the motions that the library makes of these rows it is
  proved ([`shared_motion`](../rattle/shared_motion/proofs/Track.antt), `KeepsUneven`), and for one limit too.
- **Several joints with limits per direction: "no earlier duration" is said of the same table.** For a group in
  which the limits of some joint differ, `together` of `moving_axes_general` is proved in AnTT to answer with a
  duration before which, at every binary64 number, the table above has no number for one direction of some joint
  (or, for a joint with equal limits, no motion exists). That between two durations at which a direction is blocked
  in the same way it is blocked is proved in AnTT too
  ([`stays`](../rattle/moving_axes_general/lemmas/Stays.antt)), about the table that the program computes. That "no
  number" means "no motion of exactly this duration ends on the target" is again Lean's theorem about Lean's table
  and the translation between them. Not proved: a bound on the number of steps of this search, that every blocked
  duration has a way that the search knows (if one had none, the search would go on by one binary64 number at a
  time and be right), and that the answer `ErrorUndecided` of a group, which hands on that of one joint, never
  comes. For `durations`, `group_motion`, `outside_joints` and `joint_modes` a duration counts as possible for such a joint
  (`Serves`) if two things hold: the table has a number for both directions at the target itself, with no allowance, and the solver for
  one joint has a motion. The solver has none only if the solver for one limit returns an error for the narrowed limits (no motion, or
  a request that is not valid under them) and, besides, the rule refuses the target
  (the table at the target moved by half the allowance) or the search for rows finds none. That this never happens at a duration for
  which the table has both numbers at the target itself is tested, not proved
  ([what the answer promises](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction)).
- **A given duration with limits per direction: a useless answer that the contract admits.** It is kept as a
  [wrong program](../tests/attacks/fixed_duration_general/src/directional.rt), proved to meet it at one request.
  *Standing still after a large acceleration* (`stand_moving`): the allowance at the end grows with the end accelerations and
  the square of the duration, or with the speed limit and the duration, whichever is less. From the speed −16 and the acceleration 2¹⁷ over 0.85 in 7000 s, with the speed and the acceleration in [−2²⁹, 2²⁸] and the jerk limit 2²⁹, it is 0.854, so a motion
  that removes the acceleration and then stands still passes; the program ends 7.1e-5 from the target there. For one limit in both directions
  the contract refuses this.
- **Two functions for one duration.** `moving_axes_general` gives the earliest common duration by two functions, `moving` and
  `least_common_duration`, each bounded by its own contract. That the two give the same number is not stated.
- **Widened limits and a given duration.** That widening one speed or acceleration limit never turns an answer of
  `directional` into "impossible" is tested, not proved, for a request whose limits are already different or become different.
- **One stop from outside the limits.** For a stop from a start that is outside the limits given for it, or with limits that differ
  by direction, that the contract of `outside` has only one result is not proved (`Straight` of
  [`joint_loop`](../statements/joint_loop.txt)).
- **A given duration with limits per direction: when there is no answer.** `ErrorUndecided` is allowed only where the rule does not refuse,
  the search for rows finds none, and the solver for one limit returns an error for the narrowed limits. The contract has that search as a function of the input numbers
  ([`search`](../rattle/fixed_duration_general/specs/Search.antt)). The program searches only where the rule does not refuse, and there
  it is proved to find what the function gives. Where the rule refuses, the function may give rows that the program never looks for, and
  the contract says nothing of them. That `ErrorUndecided` never comes is tested, not proved.
- **What the statements leave open.** A motion "ends on the target" only [within a stated
  allowance](verified-code.md#how-close-to-the-target), which can exceed a very small move of a joint that is moving at the
  start or the end. The limits are
  stated at every instant in the contracts of `position_jerk_general`, `position_jerk_directional`, `multi_axis`,
  `fixed_duration_general` and `moving_axes_general`, in `unlimited`'s for the positions under a jerk limit that it takes
  from `position_jerk_general`, and the velocity limit also in that of `velocity_state`'s `stop_directional`.
  The library's `plan`, from a start within the limits, states them at every rational time, not every real one: the speed
  limit in position control only, and only until the motion ends if the target acceleration is not zero, and the jerk limit
  only before the end. From a start outside the limits they do not hold on the way back; `Keeps` and `Rides` of
  [`outside`](../statements/outside.txt) say what does. The
  other solvers' contracts, `brake`'s among them, bound the peaks or the phase ends of a profile of fixed shape, and
  that this bounds the whole motion is not part of their public contract. For a joint of a group that `plan_joints` gives a
  shared motion (`Keeps-shared` of [`joint_modes`](../statements/joint_modes.txt)), the acceleration and speed limits are
  stated at every rational time after 0, not at 0, and the jerk limit between any two of them before the end. The library can also take less
  than the least time for the exact inputs. `plan`, when both ends move, and `plan_joints`, when some joint starts in motion
  and some target is in motion, may raise a limit by at most 1024 steps of binary64 (`Raised` of
  [`motion`](../statements/motion.txt) and of [`group_motion`](../statements/group_motion.txt)). Next to a jump of the least
  time `plan` may answer a displacement a rounding away (`Aside` of
  [`position_jerk_general`](../statements/position_jerk_general.txt)). No running time is proved.
- **That a loop which plans in every cycle arrives is a theorem beside the contracts.** No contract of `replan` says it. `arrives` proves it from
  the contract alone: in [`motion`](../rattle/motion/proofs/Arrives.antt) for motions without a way back, and in
  [`outside`](../rattle/outside/proofs/Arrives.antt), whose `replan` the library calls, for all, with the way back counted in the time left.
  Both assume the loop that `Cycling` describes: it passes the state commanded last back, with the same request and cycle time,
  and `sample` answers in every cycle. That it does is not proved: a state can be too large for binary64.

## The record of the statements

- **Reading it.** Each text is in one file of [`statements/`](../statements/). A crate's file has its own text and names
  the crates it depends on, so what a crate promises is its file and theirs, and theirs in turn; `rattle.txt` has the
  pinned Rattle commit. A folder of lemmas that no spec or contract imports from is proof and is left out. A failing
  check names the crate whose record changed and the crates that depend on it.
- **Merge conflicts in it.** Merge the sources, then run
  `docker compose run --rm py python tools/statements.py update` and `git add statements`. Never edit these files by
  hand or pick a side.

## The step from Lean to Rattle

No solver's proof uses a Lean proof. The eight one-axis solvers that answer a fastest motion each prove that optimum
again in AnTT, over a definition of a motion in their own specs, and `unlimited`, a layer over two of them, does so
under infinite and zero limits. `multi_axis` rests on `position_jerk`'s definition and theorem, and
`moving_axes_general` on `position_jerk_general`'s definition with a bound on one side only; neither states Lean's
many-axis theorems again. `fixed_duration_general` claims no fastest motion and has no Lean theorem for its rows.
`durations` (a common duration for several joints), `fixed_duration_state` (a given duration) and `queries` (questions
about a planned motion) state their answers over their own specs. That Lean and AnTT say the same thing is argued in
prose, for six of the solvers ([From Lean to AnTT](lean-to-antt.md)), and checked by no program. A binary's guarantee
is AnTT's theorem; Lean is a second formalization of the same mathematics.

**One exception:** `directional` of `fixed_duration_general` with different limits in each direction. There AnTT
proves that a refusal is what a table says and that an answer passes an exact test. That the table has no motion
near the target is a Lean theorem, and the table is carried from Lean to AnTT by a script
([above](#the-statements)). So a refusal is as strong as the two proofs and the comparison of the two tables
together, and the comparison is a test.

## The tools

- **Lean:** its kernel, Mathlib, and Mathlib's prebuilt cache, which CI downloads and compares with a recorded digest.
  CI gives the compiled `Trajectories` modules to the same kernel a second time. A second kernel, written separately, checks
  the main theorems with all that they use from Mathlib, and that they say what [one file](../lean/Promises.lean) says. The rest of
  Mathlib's compiled proofs is replayed only on request ([details](lean-gates.md)).
- **Rattle and AnTT:** a research preview. Its authors write that both [have known
  holes](https://github.com/anthropics/rattle#security-considerations) and ask not to use them in production. [Rattle's threat
  model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
  says what a verdict covers: among other things, proofs are about Rattle's intermediate code, so its front end is
  trusted, and that front end is known to compile some programs differently from how they read. A proved program may
  still stop for lack of stack or memory.
- **The compiler binary.** CI uses a prebuilt one, pinned by SHA-256
  ([`rattle.yml`](../.github/workflows/rattle.yml)). Building it yourself
  ([how](reproduce.md#the-rattle-binaries)) removes the need to trust that download.
- **The cache of proofs, on a pull request only.** After each merge, CI proves every crate and every attack from nothing on
  `main` and leaves Bazel's outputs in a cache. A pull request reads it: a proof is made again if one of its inputs
  changed, and is taken from there if none did. The inputs are the crate's sources and options, the interfaces and
  contracts below it, the checked logic, Rattle's rules and the compiler's binary; Bazel compares their SHA-256. A pull
  request's check so rests, beyond the tools above, on the run on `main` that made the proof, on Bazel's list of a step's
  inputs, and on GitHub's store. A run of a pull request cannot write what others read: GitHub keeps its caches apart. It
  could write one that its own later runs read before `main`'s, so nothing is read while GitHub lists a cache of proofs from
  anywhere but `main` ([`only_main_left_proofs.sh`](../.github/only_main_left_proofs.sh)). The workflow itself is the pull
  request's: whoever reviews it has to read changes in `.github/`.
  What is taken is checked as if it were new: each program needs its verdict, each library its theorem, and no crate may
  have an unproved module or an axiom ([`rattle_proofs.sh`](../.github/rattle_proofs.sh)). A test of an attack whose
  program did not change is not run again either.
- **Without that cache:** each push to `main` and each run of the workflow that is started by hand.
  [`tools/release.py`](../tools/release.py), which makes the packages, has Bazel start from an empty folder and proves
  everything there, the standard library too. Only its option `--disk-cache`, with which CI tries the packages, takes
  earlier proofs; a release is made without it.

## What no contract covers

- Each program's `main.rt`, which has no contract: reading the arguments, choosing what to call, the end state that it
  computes for printing, and the printing. The same holds for `timing.rt` of `position_jerk_directional`, which times it.
- The shared library. The solver crates each have a program with a proof verdict. `motion`, the library over them,
  the crates above it, such as `outside` and `controller`, and `ffi`, its C interface, are libraries whose theorems are
  checked but which no program's verdict covers. The step
  that joins the crates into `libmotion.so` (`rattle_join`) checks no proof.
- The C headers, the C++ header [`motion.hpp`](../include/motion.hpp) (a hand-written layer that calls the C functions;
  [tests](../tests/motion_hpp.cpp) compare the two bit for bit), the Python wrapper, the package files for CMake
  and pkg-config, the Rust declarations a caller writes, the packaging script, and the pointers and structs a caller passes in.
- The arrays of the C functions for several joints, each a pointer and a length. That the two belong together is taken from
  the caller: so many elements are there, and together they are no larger than `isize` holds. **A null array with a length
  other than 0 cannot be checked by the function**, and neither Python nor C++ passes one. The step of Rattle's
  adapter from the two to a slice is trusted too.
- **One crate outside the library is built without its proofs** (`proved = False`). Nothing in `rattle/` depends on it,
  and it is in no release. The test program [`tests/programs/cycle_cost`](../tests/programs/cycle_cost/BUILD.bazel) counts the
  requests for memory of a control cycle. Its allocator wraps the heap of Rattle's library, and the proof that the wrapper is
  an allocator is not written. The crates that it links (`motion`, `controller`, `joint_loop`, `joint_modes`,
  `outside_joints`, `shared_motion`) are proved by their own builds. What it prints is a test result, not a theorem.
- **No axiom.** The crates in `rattle/` use none, which CI [checks](../.github/rattle_proofs.sh).
- Which joint the error `Line` names if several joints are not on the line with its reference, from a start within the limits (`group_motion`) or outside.
- Two choices after a start outside the limits: which joint leads a line if no joint that can lead starts outside its own limits, and the sign of
  a speed of 0 in the state between the way back and the main part.
- For an `update` of the loop for several joints: which joint is named if several would pass their speed limit after their ends.

- **That the shorter motion next to a jump of the least time is found.** There `velocity_state`, `position_jerk_general` and `position_jerk_directional`
  may answer with a motion that ends a rounding error away from the target and is much shorter ([when](../spec/motion.md#promise-a-target-next-to-a-jump)). Their contracts allow it and
  do not ask for it: [a program that always takes the detour to the exact target](../tests/attacks/velocity_state/src/counts.rt) is proved to meet every clause of `between`.
  Tests fail on such a program for the two position solvers ([`stress_direct.py`](../tests/stress_direct.py),
  [`stress_directional_near.py`](../tests/stress_directional_near.py)). For `velocity_state` that is one example, in the tests of the attack.

- **The last bits of a time in `unlimited`.** The time of a steady motion or of a jump of the position is proved to be within a share `2⁻⁵²` of the exact one, plus `3·2⁻¹⁰⁷⁴` s, and no clause
  says which of the numbers there it is, as `exact` does in the other solvers for one joint: for a change of 1 at the rate 1 a program that answers the number after 1.0 s
  meets the contract. The motion is right to rounding, but two such programs could give different bits.

## The machine that runs it

- An x86-64-v3 processor (the proved code uses fused multiply-add) and a Linux kernel as Rattle's model assumes.
  Nothing checks this at run time.
- The default floating-point settings of the thread: round to nearest, subnormals kept, exceptions masked. A program can change them, for example by
  loading code built with `-ffast-math`, and no bound holds then.
  - **What is checked, and when:** every function of the C interface, and so every call from C++, Python and Rust, first checks the
    rounding, flush-to-zero and denormals-are-zero. Under wrong settings it changes nothing and returns a reason of its own ([what is promised](../spec/motion.md#promise-changed-floating-point-settings-are-refused)).
    The settings are in the control word `MXCSR`, which belongs to one thread, and a new thread takes over those of the one that starts it. So every call checks them: they can change between two calls, and a motion
    planned in one thread is sampled in another. Rattle cannot read `MXCSR`, and a C function that does would need an axiom for a contract. So the check [computes three sums](../rattle/ffi/src/settings.rt) whose results depend on the settings.
    That the compiler leaves them in the library is tested.
  - **Proved** is only that there is no false alarm. Rattle's logic knows no other settings, so that wrong ones are noticed, and that the refused call changes nothing,
    is [tested](../tests/float_settings.c) on the library: every function under each of the 15 other combinations. No clause could say more: in that logic there is no refused call, so "a refused call changes nothing" would be true of every program.
  - **Still assumed:** the settings stay as they are during a call, which only a signal handler of the same thread could change. An unmasked exception is not refused: it ends the program with `SIGFPE` where it is raised.
    The check itself raises "inexact" and "denormal operand".
    A Rattle program that uses the crates without the C interface is not checked.
- That a call gives the same bits again is proved for every function that `velocity`, `position_jerk`, `multi_axis`, `brake` and `recovery` offer to other crates, and for those of `position/src/motion.rt` (their clauses `exact` name one
  result per input), and for `sample`, `duration`, `sample_cycle`, an `update` of the controller that follows its motion, and `stop` and `protective_stop` (of one joint and of several) [from every state that is not outside the limits given](determinism-and-running-time.md#stops) (`only`; private helpers without one are listed in [the table](determinism-and-running-time.md#one-result-crate-by-crate)), follows from the contracts of some others, which give their result
  outright, and is otherwise tested. For a motion with a way back, the one answer of `sample` and of
  `duration` follows from lemmas and from no `only` clause: [`one-sampled`](../rattle/outside/proofs/LoopGoals.antt) in the
  proofs of `outside`, and [`own-one`](../tests/attacks/outside_joints/proofs/Span.antt) in an attack package that CI builds. **Two calls, for one joint, have a proved limit on all of their exact work:** a stop, at most 3,186,081 steps (not from a state outside the limits, and not with an infinite or a zero acceleration limit, or a zero jerk limit), and a control cycle that follows its motion, at most 1,168,340, or 2,675,235 for a motion planned with a timing, and 93,000 more with a way back ([what a step is](determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). For the rest the number of probes in each search of `recovery`, `multi_axis` and `ramps` is proved; planning and the recursions of the exact numbers of `position_jerk` have no proved bound.
  **The number proved is one that the program reports.** Rattle's logic has no steps in it, so no clause can say that a program did no more than it reports. A program that reports nothing is refused where the clauses can tell cheaply: a cycle that answers reports 15 steps or more and one for each word tried, and a stop that needed a search reports 2 words or more and a step for each. [A program that loses a part of its count](../tests/attacks/stop/src/other.rt) still meets the clauses, and so does one that reports 0 for a stop without a search. The same holds for the comparison of `position` (`fits`, `fastest`, `between`) and for the exact numbers of `brake` (`stop_counted`), where a program that always reports 0 passes ([position](../tests/attacks/position/src/wrong.rt), [brake](../tests/attacks/brake/src/wrong.rt)); for `velocity_state` and `unlimited`, where one that reports 2 words, and in `velocity_state` 2 steps, for every answer and none for "more than 7000 s" does; and for the rounds of `durations`, where one that always reports 1 does. That the loops and operations on exact numbers add their steps is read from the bodies. [Tests](../tests/attacks/stop/src/other.rt) ask for the exact number of steps of 13 stops, two cycles and two questions for the end, and [the check of the costs](../tests/check_cycle_cost.py) for that of eight cycles, with the jerk and with a timing, so a count lost on their way fails. Comparing the numbers with the limits cannot show that. [Some work is no step](determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop) by definition: float code without a loop, the copies of a buffer (at most 50 of 2,760 bytes in a cycle on exact numbers, about 100 with a timing), and what the allocator does when a vector grows. That such a cycle asks for no memory is tested, not proved
  ([what is proved and tested](determinism-and-running-time.md)).

## Evidence that is not proof

CI runs every solver's program on generated cases and judges the answers in exact arithmetic. The larger figures that the docs
quote, such as 714,391 cases, come from [runs made by hand](reproduce.md#the-measured-figures), on binaries identified
by their SHA-256.
