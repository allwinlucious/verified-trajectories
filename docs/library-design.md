# Design: one motion library from the verified crates

A proposal. A first slice of it is built: `plan`, `sample` and `duration` for one joint in
[`rattle/motion`](../rattle/motion/), over the solver crates as they are (see *The first version* in the library
spec). The module layout, the other functions and the moves of code below are still a proposal. It says how the solver crates in [`rattle/`](../rattle/) become one
library, `motion`, that does what [the library spec](../spec/library-and-online-loop.md) asks. Many axes
([modes](../spec/many-axes-modes.md)) and direction-dependent limits and duration settings
([limits](../spec/limits-and-durations.md)) come later; this design only leaves room for them.

The owner's decisions are recorded in *Open decisions* below: the accepted input range is this repository's own specification
(limits below `1e9`, duration at most `7e3 s`, anything else rejected), accuracy is relative/ulp-floored as
classified in [wide-limit-bounds.md](wide-limit-bounds.md), the library is released only after the general
any-state solver is proved, and an importable C++/Python library without a verdict ships beside the verified
control program, labelled as such. `velocity`, `position`, `scurve`, `brake`, `position_jerk`, `velocity_state` and
`position_state` have the new range and bounds, and so do `position_jerk_state` and `position_jerk_general`.

**Removed reference.** The reference answer keys and checkers for the unbuilt library are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488` and come back with the library:
- `tests/limits_reference.py`, `tests/check_limits_and_durations.py` and `tests/test_limits_durations_checker.py` are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488` and come back with the library.
- `tests/library_reference.py`, `tests/check_online_library.py` and `tests/test_online_library_checker.py` are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488` and come back with the library.

## Current state

Each solver crate is a proved library with a text program (`NAME_cli`) over it, and `motion` calls the libraries.
Each solver proves that it is within limits and time-optimal over its own input range.

| Library spec row | Existing solver | Gap |
|---|---|---|
| velocity, no jerk limit | `velocity` | none for planning |
| velocity, jerk limit | `velocity_state` (`scurve` is the case `a0 = af = 0`) | none for planning |
| position, no jerk limit | `position_state` (`position` is rest to rest) | none for planning |
| position, jerk limit | `position_jerk_general` (`position_jerk_state` is the case `a0 = af = 0`, `position_jerk` is rest to rest) | speed: 4.4 to 7.0 µs a call on average by class of input on a cloud machine, 0.6 ms on the slowest input known; the version before its last change took 12 to 15 µs on an older Xeon |
| stop | `brake` | not in the library spec |

The general solver, which the library's release waited for, is proved for every valid input
([notes](../rattle/position_jerk_general/NOTES.md)). `motion` proves that `plan` answers under the chosen solver's contract, that the exact state and every sample stay within the limits (with `2·10⁻¹²` of relative room) and end on the target within the answering solver's tolerance, and that `sample` returns the exact state of the planned phases, rounded toward zero; none proves position extrema, replanning or the library's error codes. The
new accepted range and relative/ulp-floored bounds are in the specs; `velocity`, `position`, `scurve`, `brake`,
`position_jerk`, `velocity_state`, `position_state`, `position_jerk_state` and `position_jerk_general`, all the binaries,
implement them.

### Duplication today

25,311 lines of `.rt` and `.antt`, not counting blanks and comments: 22,051 proofs, 2,084 source, 1,176 specs.
Counting 8-line blocks that appear in more than one crate, once crate names are made equal:

| | Extra copies that could go | Share |
|---|---:|---:|
| source | 627 lines | 30% |
| specs | 164 lines | 14% |
| proofs | 989 lines | 4.5% |

This is only verbatim copying, so it is a lower bound. 68 of 703 proof definition names also occur in two or more
crates; same name does not show same statement. The clearest cases:

- `nat.rt`, the exact arithmetic (183 lines), was identical in three crates, and in a fourth on the general branch.
- `velocity_state` and `position_state` are one solver one derivative apart: `motion.rt` and `lemmas/Motion.antt` are
  identical, `proofs/Lib.antt` 126 of 127 lines, `proofs/Bridge.antt` 385 of 408.
- The eight `main.rt` files of that count (606 lines) are variations of one text reader.

## Module layout

Several proved crates, one public one. A single crate would be simpler to read but would recheck every proof after
every edit.

```text
rattle/
  exact/      dyadic numbers (nat.rt), bisection over binary64 words, their proofs
  real/       real motions and least duration; rounding lemmas; shared spec definitions
  solve/
    velocity/   no jerk limit
    ramps/      three-phase solver: velocity with jerk, and position without (one code, one proof)
    jerk/       position with jerk: moving states now, general later
    brake/      protective stop
  motion/     THE LIBRARY: input, validation, planning, sampling, extrema, controller, errors
  apps/
    motion_cli/   one text program over `motion`, for the checkers (replaces the solvers' main.rt)
    motion_loop/  verified control loop calling C++
  ffi/        C ABI shim (proved: each function gives the library's answer)
include/motion.h, include/motion.hpp
python/motion/
```

`motion` contains no `extern` items. A verdict refuses a program containing an `extern "C" fn`
(Rattle's `compiler/backend/abi/ffi/README.md`), so exports live only in `ffi/`. Lemmas that another crate uses move from `proofs/` to `lemmas/`, which is the folder Rattle lets
other crates import.

## Public API

```rust
pub enum Control { Position, Velocity }
pub struct State  { pub p: f64, pub v: f64, pub a: f64 }
pub struct Limits { pub v_max: f64, pub a_max: f64, pub j_max: f64 }   // j_max = +inf: no jerk limit
pub struct Input  { pub control: Control, pub current: State, pub target: State, pub limits: Limits }

pub fn validate(input: &Input, check_current: bool, check_target: bool) -> Result<(), Reason>;
pub fn plan(input: &Input) -> Result<Trajectory, Error>;
pub fn stop(current: &State, limits: &Limits) -> Result<Trajectory, Error>;      // open decision

impl Trajectory {                       // plain data, fixed size
    pub fn duration(&self) -> f64;
    pub fn sample(&self, t: f64) -> Result<State, Error>;
    pub fn extrema(&self) -> Extrema;
    pub fn first_time_at(&self, position: f64, after: f64) -> Result<Option<f64>, Error>;
}

impl Controller {
    pub fn new(cycle: f64) -> Result<Controller, Error>;
    pub fn update(&mut self, input: &Input) -> Result<Step, Error>;   // on Err, self is unchanged
}
pub struct Step { state, finished: bool, new_calculation: bool, time: f64, min_duration: f64 }
```

**Errors** say what to fix. `Error` is `InvalidInput(Reason)` or `TrajectoryDuration` (no `Unsupported` in the first
release, which waits for the general any-state solver). `Reason` is the rule broken, the field and the axis, always 0
for now. C gets the spec's result codes plus the reason's three fields and a `motion_error_text()` string.

Every function is total: any bit pattern gives a result or an error, never a panic. That matters doubly here, since a
Rattle panic kills the host process.

`plan` allocates (the exact arithmetic uses `Vec`); `sample` must not.

**C** gets caller-owned structs and no handles to free. Null pointers are errors. The library cannot check any other
bad pointer. **C++** is a header-only wrapper over that C header. **Python** is a `ctypes` package: about 0.76 µs a
call in the bindings trial (`tools/bindings_trial/`
on branch `workflow/bindings-trial-a`), and no build dependency.

## Proved and trusted, by route

Contracts for the public functions. `plan`, `sample` and `duration` have contracts now ([what they
say](library.md#what-is-proved)), narrower than these; `validate`, `extrema`, `first_time_at`, `update` and `stop` do
not exist:

- `plan`: `Ok` implies the input is valid, the trajectory is within limits, reaches the target within stated `E_p, E_v`
  and is time-optimal. `InvalidInput` implies the named rule is broken or no motion exists.
- `sample`, `extrema`, `first_time_at`: within stated error bounds of the exact motion of the phases.
- `update`: the state machine of the spec (when it replans, what `finished` means, unchanged on error).

| Route | Proved | Trusted |
|---|---|---|
| **Verified program** (`motion_loop`): `main` calls `motion`, then C++ | Theorem and verdict on the program's MIR: it keeps `main`'s contract, and every call meets its `requires` | Rattle front end, compiler, backend, link, adapters, runtime, libc; the C++ code; its contracts as printed axioms; the machine and Linux |
| **Imported library** (C++ or Python loads the `.so`) | The contracts of `motion` and below, about MIR, checked by building them as proved crates. **No verdict on the `.so`** | All of the above, plus the whole `rattle_join` step, the header, the wrapper, and the caller: valid pointers, outputs apart from inputs, unmodified structs, round-to-nearest, no calls from signal handlers |
| **Test program** (`motion_cli`) | Verdict on the program | Also that text parsing and printing mean what the checkers think |

`rattle_join` checks no proof. So CI must build `//motion` and `//ffi:motion_ffi` proved as targets of
their own; building the `.so` alone would check nothing.

The verified program is only as strong as what it must prove at the C++ boundary. Give the outgoing function a
`requires`:

```rust
unsafe extern "C" {
    #[total] safe fn read_input(step: u32) -> Input;               // no clauses: every bit pattern is validated
    #[total] safe fn command(step: u32, p: f64, v: f64, a: f64)
        requires { /* |v|, |a| within the limits plus the sample bound */ };
}
```

Then "no commanded state breaks a limit" is a goal of the program's proof. The trial's loop had no such clause. A
negative test must show that removing validation makes the proof fail. `motion_loop` uses fixed limits, so the clause
can name them.

Outside every route: that the specs say what was meant, and the reading that links Lean's model to AnTT's.

## Moving the crates without losing proofs

Proof files name their crate and module (`Rattle.velocity.crate.needs`, `check-fastest-returns-…`), so a move renames
them. The bindings trial did this once: `velocity`'s code and proofs, copied under a new crate name, still got a
`PASSED` verdict.

One move per commit: `git mv`, rename namespaces and imports, then all of:

1. `bazel build //...` passes theorem and verdict.
2. No `sorry`, `axiom` or unproved module; the printed axiom list is unchanged.
3. The crate's case file gives byte-identical output before and after.
4. `tests/check.py … --strict` passes.
5. The mutation recorded in the crate's `NOTES.md` (tighten the proved bound) still makes the build fail.
6. The contract statements in the diff are unchanged apart from names. A change needs a spec change first.

An old copy is deleted in the commit that replaces it. Old binaries go only when `motion_cli` passes their cases.

### What each crate needs before it can go

Every row also waits for the target range and relative/ulp bounds to be proved in the newer code, and for
`motion_cli` to pass that crate's case file with byte-identical answers. The old crate may go only once the newer
code contains every function and proof listed here, proved and on `main`.

| Crate | Functions and proofs a newer crate must already contain |
|---|---|
| [`velocity`](../rattle/velocity/) | `fastest` and `with_duration`, with the safety, rounding, feasibility and `Velocity1D.fastest_isLeast` optimality proofs. Goes into `solve/velocity` and `motion`; `velocity` stays after the special-case crates according to the open decision. |
| [`position`](../rattle/position/) | `fastest` and `with_duration` for rest-to-rest position without a jerk limit, including the `with_duration` feasibility proof and `Position1D` optimality. `position_state` covers the planning case with `v0 = vf = 0`; the prescribed-duration function and its proof must join it in the shared three-phase solver and `motion` before `position` can go. |
| [`scurve`](../rattle/scurve/) | `fastest` and `with_duration` for velocity under a jerk limit, with `Jerk1D.fastest_isLeast` and `exists_changes_iff`. `velocity_state` covers planning with `a0 = af = 0`; the prescribed-duration function and proof must join it in the shared three-phase solver and `motion`. |
| [`position_jerk`](../rattle/position_jerk/) | `fastest` and `candidate::times` for rest-to-rest position under a jerk limit, with `PositionJerk1D.fastest_isLeast`. Goes only after the speed measurement decides whether it stays a fast path inside `solve/jerk` and `motion` or the general jerk solver absorbs it. |
| [`brake`](../rattle/brake/) | `stop`, with the safety proof (`Brake.exists_stop`), the optimal-stop proof (`Brake.optimal_stop`), the four-phase profile and its contracts. Goes into `motion::stop` (and later many axes through `BrakeN.all_stop`). |
| [`velocity_state`](../rattle/velocity_state/) | `fastest` from any velocity state, its exact dyadic arithmetic and bisection search, and the safety, optimality and rounding proofs for `VelocityState1D.fastest_isLeast`. Goes into the shared exact arithmetic and `solve/ramps`, then `motion`. |
| [`position_state`](../rattle/position_state/) | `fastest` from any position state, its exact arithmetic and search, and the safety, optimality, rounding and blocked-interval proofs for `PositionState1D.fastest_isLeast`. Shares one code and proof with `velocity_state` one derivative apart in `solve/ramps`, then `motion`. |
| [`position_jerk_state`](../rattle/position_jerk_state/) | `fastest` between moving states with zero end accelerations, its exact dyadic arithmetic and word search, and the safety and optimality proofs for `PositionJerkState1D.fastest_isLeast`. Goes into the shared exact arithmetic and the jerk solver in `solve/jerk` and `motion`; the library still waits for the general any-state jerk proof. |

## Order of steps

| Step | Done when |
|---|---|
| **Cross-crate proof trial** | `nat.rt` and its proofs live in `exact/`, `position_state` proves against them, and the recheck time is known |
| **Speed measurement** | time per plan for each existing solver, natively on x86-64, against the cycle times that matter |
| **Shared arithmetic** | all three state crates use `exact/`; `real/` holds the shared lemmas |
| **One three-phase solver** | `velocity_state` and `position_state` are one code and proof |
| **Velocity slice** | `motion` plans and samples velocity control without jerk limit, sample bound proved, called from C++, Python and `motion_loop` |
| **Sampling and queries** | `sample`, `extrema`, `first_time_at` proved for every phase shape |
| **The other solved rows** | velocity with jerk, position without, then position with jerk and `a0 = af = 0` |
| **Controller** | the replanning rules and the "rest of the old trajectory" rule proved; a simulated joint driven from C++ and Python |
| **General position row** | possible now that the general solver is proved; independent of the steps above |
| **Cleanup** | old programs removed, README with build, examples and trust section |

The velocity slice comes early on purpose: it meets every new risk (sample proofs, exports, contracts at the C++
boundary) on the simplest solver.

## Problems the design has to face

- **Speed.** The closed-form solvers take 8–31 ns natively ([benchmark](benchmark.md)). The four solvers from moving
  states search with exact arithmetic: 3 to 35 µs a case on average, end to end on generated cases, natively, before their [arithmetic became faster](general-solver-speed.md#done-the-shared-faster-numbers). For `position_jerk_state` the notes
  give 15 ms under emulation on the slowest input found, well over a 1 ms cycle. Measure before
  promising a loop rate.
- **Effective limits.** The library spec (proof obligation 5) needs a solver that adds no excess of its own beyond its
  tight relative allowance from its spec (the old `(1 + 1e-12)` was both too loose at `1e9` and not enough when its
  input is already an effective limit); `τ = 1e-12` remains only the state-acceptance tolerance for a measured state
  slightly past a limit. Each solver's contract has to be checked against the new relative/ulp bounds.
- **The stored state is not a binary64 number**, nor even a dyadic one (the cubic has a `/6`), and `exact/` holds only
  dyadics. It also grows with every replan.
- **Position tolerance.** The old `position_jerk_state` spec allowed about 40,000 position units of error on extreme
  long reversals, and the old fixed decimals are below one ulp at wide values. The updated spec uses relative,
  ulp-floored bounds (`8·2⁻⁵²·v_max·T` for position, `8·2⁻⁵²·v_max` for velocity; see
  [wide-limit-bounds.md](wide-limit-bounds.md)), and the library must report its `E_p`, `E_v`, `E_a`.
- **Range and accuracy are unified.** The accepted range is limits in `[1e-6, 1e9)` and duration at most `7e3 s`,
  anything else an error; accuracy is relative/ulp-floored as tight as
  [wide-limit-bounds.md](wide-limit-bounds.md) shows. The specs and all nine verified crates have them.

Spec changes come before code: `stop`, the stored state, the accepted range and the new accuracy bounds. The
library spec's "Packaging" question is answered by the bindings trial: the importable C++/Python library ships
without a verdict, labelled as such, beside the verified control program.

## Open decisions

| Decision | Decision / recommendation |
|---|---|
| **Range.** What does the library accept? | **Decided:** limits in `[1e-6, 1e9)` (lower bound kept for proofs) and duration at most `7e3 s`; anything else is rejected with an error. This is this repository's own specification. Go beyond it wherever proofs allow, never narrower at the end; every one-axis binary has them |
| **Accuracy at large values.** What do the tolerances promise? | **Decided:** relative to the value, ulp-floored, and as tight as [wide-limit-bounds.md](wide-limit-bounds.md) shows is achievable; fixed absolute decimals that binary64 cannot hold are replaced. The specs and every one-axis binary carry the new bounds |
| **Replanning state.** Exact stored state, or the rounded sample that was returned? | **Decided by the library spec:** plan from the stored exact state at `k δ` (or the held exact target after `T`), keeping the stored trajectory when nothing changed and the timing settings are not stricter. Bounded representation of the exact state remains an open problem; the rounded-sample fallback is not used |
| **General jerk-limited position.** Wait for it, or release without it? | **Decided:** wait. The library is released only after the general any-state solver is proved; do not ship a release returning `Unsupported` for nonzero `a0` or `af` |
| **Unverified `.so`.** Ship an importable library with no verdict? | **Decided:** yes. The importable C++/Python library without a verdict ships too, labelled as such, beside the verified control program (which keeps the whole-program verdict) |
| **Special-case solvers** (`position`, `scurve`, `position_jerk`) | Keep their crates until the speed measurement. Make one a fast path only if it is needed, otherwise delete it. `velocity` stays |
| **`stop` in the API** | Yes. `brake` is proved, and a protective stop is what a user wants after an error |
| **Crate count** | Several, as above. Fold them together if the cross-crate trial shows awkward proof imports |
| **Name** | `motion` |
| **Python binding** | `ctypes` first; a compiled extension only if 0.76 µs a call matters to someone |
| **ABI stability** | Promise none until many axes and the new range and bounds are implemented |
