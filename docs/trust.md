# What is proved, and what you have to trust

The proofs are checked by machine. This page lists what is proved, crate by crate, what the proofs rest on and what they leave
out. The promises to a caller, with all tolerances, are in [the specification](../spec/motion.md). A longer list, kept
outside the repository, is on the
[wiki](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity).

## What is proved, crate by crate

| Crate | What it does |
|---|---|
| [`fast`](../rattle/fast/) | the planner: one joint, or joints that arrive together, from any state to any state, with a jerk limit or without. It answers in floating point and checks each answer once |
| [`recovery`](../rattle/recovery/) | the [fastest way back](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind) inside the limits from a state outside them |
| [`motion`](../rattle/motion/) | the library for one joint: `plan`, `plan_axes`, `stop`, `sample`, `duration`, the reason of a refusal |
| [`shared_motion`](../rattle/shared_motion/), [`group_motion`](../rattle/group_motion/) | a joint of a group at a time, and all joints of a group together |
| [`switches`](../rattle/switches/) | the state of four joints side by side at a time, from pairs of floats, where these tell it |
| [`joint_modes`](../rattle/joint_modes/) | several joints with a mode each |
| [`outside`](../rattle/outside/), [`outside_joints`](../rattle/outside_joints/) | a start [outside the limits](../spec/motion.md#4-starting-outside-the-limits), for one joint and for several |
| [`controller`](../rattle/controller/), [`joint_loop`](../rattle/joint_loop/) | the control loop and the protective stop, for one joint and for several |
| [`queries`](../rattle/queries/) | questions about a planned motion: how far it goes, when it is at a position or has a speed, its phases |
| [`ffi`](../rattle/ffi/) | the C interface: each C function gives the library's answer |
| [`ramps`](../rattle/ramps/), [`pairs`](../rattle/pairs/) | exact numbers, and sums and products of floats without error |

**Open today:** `fast`, and one test in `motion`. The new search is in the program, and its proof is not complete: `gaps.rt` (when a joint cannot arrive), `sided.rt` and
`sided_group.rt` (limits per direction), `passed` in `search.rt`, `rides` in `group_check.rt`, and `surely_sided` in `reason.rt` of `motion`. Until then `bazel build //fast` fails,
`bazel run //fast:fast.dev` names the open goals, and [`.github/rattle_proofs.sh`](../.github/rattle_proofs.sh) refuses it. **The others have no open goal of their own,** but they
call these two. Not every promise is one of them: what is only tested is in [chapter 12](../spec/motion.md#12-what-is-not-proved) of the specification.

What the planner promises of an answer ([its contract](../rattle/fast/specs/Clause.antt), [beside the theorems](lean-to-antt.md)):

- The motion keeps the limits at every instant, up to a `2⁻⁴³`th of the speed limit.
- It ends at the target within [the table of tolerances](../spec/motion.md#11-all-tolerances).
- No motion that ends within three quarters of these errors is shorter by more than a `2⁻³⁸`th and `2⁻⁴⁰ s`.
- It takes at most 7000 s.

It may also find no answer, and what it says then is no more than that. How rarely that happens is tested
([`stress_library.py`](../tests/random/stress_library.py), [`check_late_replans.py`](../tests/checks/check_late_replans.py)).

With limits that differ by direction the planner promises the same, each limit in its own direction, for one joint ([contract](../rattle/fast/specs/Sided.antt)) and for joints in a
group ([contract](../rattle/fast/specs/Paced.antt)). For one joint and with a jerk limit an error of the speed counts there by at most 16 times that of the smaller of the two speed limits.

**Joints of a group without a jerk limit.** Each may miss the position of its target by `8·2⁻⁵³·s·T`, where `s` is the greatest speed on its way and
`T` the common time ([contract](../rattle/fast/specs/PlainGroup.antt), [why this much](math.md#next-to-a-tie-without-a-jerk-limit)).
The speed at the end is that of the target exactly, and one joint alone may still miss up to twice as much. An example: a joint goes from rest to
rest in 2 s and at most at 1 m/s. It may miss its target by about `1.8·10⁻¹⁵ m`. A position of 1 m is itself only stored in steps of `2.2·10⁻¹⁶ m`.

## The statements

A proof shows that the code meets a statement, not that the statement is the right one.

- **What CI checks about them.** CI fails if a Rattle crate's contracts or spec definitions differ from their record in
  [`statements/`](../statements/), or if a Lean theorem statement or a definition it rests on differs from
  [`lean/statements.txt`](../lean/statements.txt) ([what that covers](reproduce.md#what-ci-checks-about-the-lean-proofs)). A change that rewrites a record
  with them passes: reading that diff is a person's job.
- **Definitions from outside the repository.** The contracts speak of real numbers, integrals, continuity and binary64
  values as defined in Rattle's libraries at the commit pinned in
  [`rattle.yml`](../.github/workflows/rattle.yml). The Lean theorems use Mathlib's.
- **One stop from outside the limits.** For a stop from an acceleration outside the limits given for it, or without a finite limit above 0 for the
  acceleration or the jerk, that the contract of `outside` has only one result is not proved (`Straight` of
  [`joint_loop`](../statements/joint_loop.txt)).
- **What the statements leave open.** A motion "ends on the target" only [within a stated allowance](../spec/motion.md#11-all-tolerances), which can
  exceed a very small move of a joint that is moving at the start or the end. The planner states the limits at every instant. The library's `plan`, from a start
  within the limits, states them at every rational time, not every real one: the speed limit in position control only, and only until the motion ends if the
  target acceleration is not zero, and the jerk limit only before the end. From a start outside the limits they do not hold on the way back; `Keeps` and
  `Rides` of [`outside`](../statements/outside.txt) say what does. For a joint of a group that `plan_joints` gives a shared motion (`Keeps-shared` of
  [`joint_modes`](../statements/joint_modes.txt)), the acceleration and speed limits are stated at every rational time after 0, not at 0, and the jerk limit
  between any two of them before the end. The library can also take less than the least time for the exact inputs: next to a jump of the least time the
  planner may raise the limits by a hair, or end a rounding error away from the target. No running time is proved.
- **What a refusal says.** `InvalidInput` says that the request breaks a rule. `TrajectoryDuration` and `LimitRange` say that the request keeps the rules and that
  no motion was found that passes the check. They do not say that none exists.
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

No Rattle proof uses a Lean proof. The planner compares its answers with every motion within the limits, over a definition of a motion in
[its own specs](../rattle/fast/specs/LeastTime/Motion.antt), and what it needs of the least time is proved again in AnTT. That Lean and AnTT say the same
thing is argued in prose ([From Lean to AnTT](lean-to-antt.md)) and checked by no program. A binary's guarantee is AnTT's theorem; Lean is a second
formalization of the same mathematics.

## The tools

- **Lean:** its kernel, Mathlib, and Mathlib's prebuilt cache, which CI downloads and compares with a recorded digest.
  CI gives the compiled `Trajectories` modules to the same kernel a second time. A second kernel, written separately, checks
  the main theorems with all that they use from Mathlib, and that they say what [one file](../lean/Promises.lean) says. The rest of
  Mathlib's compiled proofs is replayed only on request ([details](reproduce.md#what-ci-checks-about-the-lean-proofs)).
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
  [`packaging/release.py`](../packaging/release.py), which makes the packages, has Bazel start from an empty folder and proves
  everything there, the standard library too. Only its option `--disk-cache`, with which CI tries the packages, takes
  earlier proofs; a release is made without it.

## What no contract covers

- The shared library. The crates are libraries whose theorems are
  checked but which no program's verdict covers. The step
  that joins the crates into `libmotion.so` (`rattle_join`) checks no proof: it compiles the proved crates again, as one and optimized, and the
  compiler says of that machine code that no theorem covers it. The proofs are about the source and its contracts.
- The hand-written C headers ([`motion.h`](../include/motion.h), [`motion_controller.h`](../include/motion_controller.h),
  [`motion_joints_controller.h`](../include/motion_joints_controller.h), [`motion_queries.h`](../include/motion_queries.h)), the C++ header [`motion.hpp`](../include/motion.hpp) (a hand-written layer that calls the C functions;
  [tests](../tests/interfaces/motion_hpp.cpp) compare the two bit for bit), the [Python wrapper](../python/motion/), the package files for CMake
  and pkg-config, the Rust declarations a caller writes, the packaging script, and the pointers and structs a caller passes in: the contracts of the [C functions](../rattle/ffi/src/) say that
  each gives the library's answer, but take it as given that the pointers keep to the rules at the top of the header.
  [`AxesCall`](../rattle/ffi/specs/Axes.antt) says that `motion_plan_axes` gives this answer for the first `count` joints, and zeros after them.
- The arrays of the C functions for several joints, each a pointer and a length. That the two belong together is taken from
  the caller: so many elements are there, and together they are no larger than `isize` holds. **A null array with a length
  other than 0 cannot be checked by the function**, and neither Python nor C++ passes one. The step of Rattle's
  adapter from the two to a slice is trusted too.
- **Two crates are built without their proofs** (`proved = False`), both outside the library and in no release: [the planner by itself, from any start](../tests/programs/fast_any/BUILD.bazel), for its checks,
  and the test program [`tests/programs/cycle_cost`](../tests/programs/cycle_cost/BUILD.bazel), which counts the
  requests for memory of a control cycle. Its allocator wraps the heap of Rattle's library, and the proof that the wrapper is
  an allocator is not written. What it prints is a test result, not a theorem.
- **No axiom.** The crates in `rattle/` use none, which CI [checks](../.github/rattle_proofs.sh).
- Which joint the error `Line` names if several joints are not on the line with its reference, from a start within the limits (`group_motion`) or outside.
- Two choices after a start outside the limits: which joint leads a line if no joint that can lead starts outside its own limits, and the sign of
  a speed of 0 in the state between the way back and the main part.
- For an `update` of the loop for several joints: which joint is named if several would pass their speed limit after their ends.
- That a motion is found where one exists, and that the limits are raised by a hair where that saves a detour: the contracts allow both and do not ask for it.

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
    is [tested](../tests/interfaces/float_settings.c) on the library: every function under each of the 15 other combinations. No clause could say more: in that logic there is no refused call, so "a refused call changes nothing" would be true of every program.
  - **Still assumed:** the settings stay as they are during a call, which only a signal handler of the same thread could change. An unmasked exception is not refused: it ends the program with `SIGFPE` where it is raised.
    The check itself raises "inexact" and "denormal operand".
    A Rattle program that uses the crates without the C interface is not checked.
- **The same bits again.** `plan`, `plan_axes`, `plan_joints` and the stops use no table, clock or random number, so two calls on one processor give the same bits. But for the stops that have [a formula](../spec/motion.md#promise-the-shortest-stop), whose contract names every word, that is
  [tested](determinism-and-running-time.md#when-two-calls-give-the-same-bits), not proved: the contract of the planner allows more than one answer. The contracts of
  `sample`, `duration`, `sample_cycle` and of an `update` that follows its motion name one answer for each input.
- **The number of steps.** `follow_counted`, for a control cycle that follows its motion, returns a number of steps with an upper limit in its contract
  ([what a step is](determinism-and-running-time.md#a-following-cycle)). The number is one that the program reports: Rattle's logic has no steps in it, so no clause can say that a program did no more
  than it reports. That the loops add their steps is read from the bodies, and [the check of the costs](../tests/checks/check_cycle_cost.py) compares eight cycles.

## Evidence that is not proof

CI runs the library on generated cases and judges the answers in exact arithmetic: the tests check the limits and the end state at about a hundred times of each motion they plan.
