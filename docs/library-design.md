# Design: one motion library from the verified crates

A proposal. Nothing here is built or proved. It says how the eight Rattle crates in [`rattle/`](../rattle/) become one
library, `motion`, that does what [the library spec](../spec/library-and-online-loop.md) asks. Many axes
([modes](../spec/many-axes-modes.md)) and direction-dependent limits and duration settings
([limits](../spec/limits-and-durations.md)) come later; this design only leaves room for them.

## Where we are

Each crate is a standalone program with its own text protocol. Each proves that its solver is within limits and
time-optimal over its own input range. None has a library interface.

| Library spec row | Existing solver | Gap |
|---|---|---|
| velocity, no jerk limit | `velocity` | none for planning |
| velocity, jerk limit | `velocity_state` (`scurve` is the case `a0 = af = 0`) | none for planning |
| position, no jerk limit | `position_state` (`position` is rest to rest) | none for planning |
| position, jerk limit | `position_jerk_state` (`a0 = af = 0`, `|pf − p0| ≤ 2000`; `position_jerk` is rest to rest) | **general `a0`, `af`: no finished solver** |
| stop | `brake` | not in the library spec |

The general solver is on branch `workflow/position-jerk-general-crate-a`. It proves safety, but optimality only for
identical states. No crate proves floating-point sampling, position extrema, replanning or the library's error codes.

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

- `nat.rt`, the exact arithmetic (183 lines), is identical in three crates, and in a fourth on the general branch.
- `velocity_state` and `position_state` are one solver one derivative apart: `motion.rt` and `proofs/Motion.antt` are
  identical, `proofs/Lib.antt` 126 of 127 lines, `proofs/Bridge.antt` 385 of 408.
- The eight `main.rt` files (606 lines) are variations of one text reader.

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
    motion_cli/   one text program over `motion`, for the checkers (replaces the eight main.rt)
    motion_loop/  verified control loop calling C++
  ffi/        C ABI shim (unproved build)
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

**Errors** say what to fix. `Error` is `InvalidInput(Reason)`, `TrajectoryDuration`, or `Unsupported` (see the open
decisions). `Reason` is the rule broken, the field and the axis, always 0 for now. C gets the spec's result codes plus
the reason's three fields and a `motion_error_text()` string.

Every function is total: any bit pattern gives a result or an error, never a panic. That matters doubly here, since a
Rattle panic kills the host process.

`plan` allocates (the exact arithmetic uses `Vec`); `sample` must not.

**C** gets caller-owned structs and no handles to free. Null pointers are errors. The library cannot check any other
bad pointer. **C++** is a header-only wrapper over that C header. **Python** is a `ctypes` package: about 0.76 µs a
call in the bindings trial (`tools/bindings_trial/`
on branch `workflow/bindings-trial-a`), and no build dependency.

## Proved and trusted, by route

Contracts to prove on the public functions, none of which exist yet:

- `plan`: `Ok` implies the input is valid, the trajectory is within limits, reaches the target within stated `E_p, E_v`
  and is time-optimal. `InvalidInput` implies the named rule is broken or no motion exists.
- `sample`, `extrema`, `first_time_at`: within stated error bounds of the exact motion of the phases.
- `update`: the state machine of the spec (when it replans, what `finished` means, unchanged on error).

| Route | Proved | Trusted |
|---|---|---|
| **Verified program** (`motion_loop`): `main` calls `motion`, then C++ | Theorem and verdict on the program's MIR: it keeps `main`'s contract, and every call meets its `requires` | Rattle front end, compiler, backend, link, adapters, runtime, libc; the C++ code; its contracts as printed axioms; the machine and Linux |
| **Imported library** (C++ or Python loads the `.so`) | The contracts of `motion` and below, about MIR, checked by building them as proved crates. **No verdict on the `.so`** | All of the above, plus the whole `rattle_join` step, the shim, the header, the wrapper, and the caller: valid pointers, unmodified structs, round-to-nearest, no calls from signal handlers |
| **Test program** (`motion_cli`) | Verdict on the program | Also that text parsing and printing mean what the checkers think |

`ffi/` must be `proved = False`, and `rattle_join` checks no proof. So CI must build `//motion` proved as a target of
its own; building the `.so` alone would check nothing.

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
4. `tests/check_profiles.py … --strict` passes.
5. The mutation recorded in the crate's `NOTES.md` (tighten the proved bound) still makes the build fail.
6. The contract statements in the diff are unchanged apart from names. A change needs a spec change first.

An old copy is deleted in the commit that replaces it. Old binaries go only when `motion_cli` passes their cases.

## Order of steps

| Step | Done when |
|---|---|
| **Cross-crate proof trial** | `nat.rt` and its proofs live in `exact/`, `position_state` proves against them, and the recheck time is known |
| **Speed measurement** | time per plan for each existing solver, natively on x86-64, against the cycle times we care about |
| **Shared arithmetic** | all three state crates use `exact/`; `real/` holds the shared lemmas |
| **One three-phase solver** | `velocity_state` and `position_state` are one code and proof |
| **Velocity slice** | `motion` plans and samples velocity control without jerk limit, sample bound proved, called from C++, Python and `motion_loop` |
| **Sampling and queries** | `sample`, `extrema`, `first_time_at` proved for every phase shape |
| **The other solved rows** | velocity with jerk, position without, then position with jerk and `a0 = af = 0` |
| **Controller** | the replanning rules and the "rest of the old trajectory" rule proved; a simulated joint driven from C++ and Python |
| **General position row** | after the general solver's optimality proof; independent of the steps above |
| **Cleanup** | old programs removed, README with build, examples and trust section |

The velocity slice comes early on purpose: it meets every new risk (sample proofs, exports, contracts at the C++
boundary) on the simplest solver.

## Problems the design has to face

- **Speed.** The closed-form solvers take 4–31 ns natively ([benchmark](benchmark.md)). The three solvers from moving
  states search with exact arithmetic and are not in that benchmark. `position_jerk_state`'s notes give about 10 ms a
  case, too slow to replan in a 1 ms cycle. Measure before promising a loop rate.
- **Effective limits.** The library spec (proof obligation 5) needs a solver that adds no excess of its own beyond the
  *given* limits. A promise of `(1 + 1e-12)` times the solver's input is not enough when that input is already a raised
  limit. Each solver's contract has to be checked, and some may need a new proof.
- **The stored state is not a binary64 number**, nor even a dyadic one (the cubic has a `/6`), and `exact/` holds only
  dyadics. It also grows with every replan.
- **Position tolerance.** The `position_jerk_state` spec allows about 40,000 position units of error on extreme long
  reversals. The library must report its `E_p`, and users may not accept that one.
- **Ranges differ by crate.** For example `|pf − p0| ≤ 2000` for jerk-limited position, while the spec says `1e4`.

Spec changes come before code: `Unsupported`, `stop`, the stored state and the range. The library spec's "Packaging"
question can be answered from the bindings trial.

## Open decisions

| Decision | Recommendation |
|---|---|
| **Range.** The library spec allows limits in `[1e-6, 1e6]` and `T ≤ 1e13`; the ROADMAP says limits below `1e9` and duration at most `7e3` | First release: limits `[1e-6, 1e6]`, `T ≤ 7e3`, positions as each solver proves them. Both ends are inside both documents. Widen to `1e9` later, since it means reproving |
| **Replanning state.** Exact stored state, or the rounded sample that was returned? | Plan from the rounded sample with the effective limits, and keep the stored trajectory when nothing changed. Bounded memory and no new number type. The cost: a changed target near a jump of `T*` can give a longer motion than from the exact state |
| **General jerk-limited position.** Wait for it, or release without it? | Release without it, returning `Unsupported` for nonzero `a0` or `af`. Replanning mid-ramp hits this, so say plainly that jerk-limited position control takes a new target only at zero acceleration |
| **Unverified `.so`.** Ship an importable library with no verdict? | Yes: C++ and Python users need it. Label it as above, and keep the verified program beside it |
| **Special-case solvers** (`position`, `scurve`, `position_jerk`) | Keep their crates until the speed measurement. Make one a fast path only if it is needed, otherwise delete it. `velocity` stays |
| **`stop` in the API** | Yes. `brake` is proved, and a protective stop is what a user wants after an error |
| **Crate count** | Several, as above. Fold them together if the cross-crate trial shows awkward proof imports |
| **Name** | `motion` |
| **Python binding** | `ctypes` first; a compiled extension only if 0.76 µs a call matters to someone |
| **ABI stability** | Promise none until many axes and the new limits are in |
