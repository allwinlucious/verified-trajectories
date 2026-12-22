# Calling Rattle from C++ and Python

## Recommendation

Rattle can emit a callable C-ABI shared object or executable image, but the route that makes
it callable (`rattle_exports` + `rattle_join`, or `rattle imports` + `rattle link --image`)
is always built with `--unproved` and has **no verdict**.

- For speed, export a Rattle function as `#[unsafe(no_mangle)] pub extern "C" fn`, join it
  into a shared object with `rattle_join`, and call it from C++ (direct call) or Python
  (`ctypes`). In this trial the solver call itself is ~3.5 ns; the C++ call took ~12 ns and
  Python `ctypes` ~0.76 µs per call.
- `rattle_join`'s own docs say "No verdict covers the result", and a `proved = False` build
  has no guarantee. If you need Rattle's end-to-end guarantee, keep the verified standalone
  binary and drive it over stdin/stdout pipes in one long-running process (~11 µs/call
  round-trip in this container; ~0.72 µs/case file throughput on native x86-64 per
  `docs/benchmark.md`). Spawning one process per call costs milliseconds.
- If the unproved joined library is acceptable, keep the Rattle-side contract and input
  validation inside the Rattle wrapper (the caller must still meet `requires`, type
  invariants and float mode). Setting `proved = True` on the `rattle_library` checks the
  crate's function proofs, but does not give the joined object a verdict.

## What Rattle can emit

Compiler steps (`rattle --help`): `object`/`bodies` (machine-code objects from MIR),
`imports` (an ELF object containing `main`/jumps for imports and exports), `link --image`
(joins the compiled program to a foreign ELF image), and `build`/`verdict` (unproved or
proved executable with `main`). Under Bazel, `rattle_library` produces interfaces (`.rti`),
layouts (`.rtc`), bodies (`.rtb`), objects (`.rto`/`.rts`) and a whole-program object;
`rattle_exports` builds a static `cc_library` holding only the exported names; `rattle_join`
splices the crate's code into an executable or shared-object image.

- **C ABI/FFI:** `extern "C"` blocks and `#[unsafe(no_mangle)] pub extern "C" fn` exports;
  the linker writes an adapter between Rattle's and C's calling conventions (the trial
  binary has `velocity_lib::velocity_fastest::adapter`). C-compatible types are numbers,
  `bool`, raw pointers/references, `extern "C" fn`, `Option` of pointer-like values, and
  `#[repr(C)]` structs without `align`/enums with integer repr. Slices are passed as
  address + length. `bool` is masked on entry; enums are not. Duplicate exports and names the
  hosted runtime reserves (`exit`, `mprotect`, `pthread_*`, or `main` in a non-library) are
  rejected.
- **Runtime/startup:** `cc_binary(linkshared=True)` + `rattle_join` gives a shared object
  that needs only libc (`NEEDED libc.so.6`) and is linked `-z nodelete` (verified with
  `readelf`; `FLAGS_1 NOW NODELETE`). A library starts first in the image's `.init_array`;
  calling before that (e.g. a constructor of a dependency) panics. A library has no
  arguments/environment, takes stack/table sizes from the link (`--stack-size` 8 MiB,
  `--table-space` 256 MiB), and leaves `SIGPIPE` alone. Each shared object has its own
  heap; a library using `std` must declare `#[global_allocator]` (the trial does), and
  memory must be freed through the allocator that allocated it.
- **Abort:** no unwinding exists. A panic kills the process with `SIGILL` without running
  destructors; stack overflow kills it with `SIGTRAP`; heap/thread exhaustion can abort.
  Foreign code must not unwind or `longjmp` past a Rattle frame, and a Rattle function
  cannot be called from a signal handler.
- **Threads:** foreign code may call Rattle on any thread. A foreign thread gets its thread
  locals at its first call and loses them at thread end; a call must return on the thread
  that made it, and otherwise borrows a Rattle stack of the default size. Nothing prevents
  two threads from calling at once; pure exported functions such as velocity's have no
  mutable shared state. Foreign code has a 100 KiB default stack guarantee
  (`--foreign-stack`); the trial's exported functions are pure arithmetic with no shared
  mutable state.

## Prototype (`tools/bindings_trial/`)

`run.sh` stages a temporary Bazel package `rattle/bindings_trial/` (copying
`rattle/velocity/src/motion.rt` and the C shim `velocity_lib/src/lib.rt`), builds two
targets with the existing rattle-src Bzlmod override, copies the joined artifacts, and runs
the callers in the x86-64 `rattle` container. It waits for other `rattle-run` containers
before invoking Bazel. The shim is `proved = False` and exports:

- `ProfileOut velocity_fastest(v0, vf, a_max, a_min)`
- `bool velocity_with_duration(t_f, v0, vf, a_max, a_min, ProfileOut *out)`

The trial does **not** call velocity's `run_case` domain guard, and its exports have no
`requires`, so arbitrary C/Python inputs are not checked.

Measured in the x86-64 Linux container (Ubuntu 24.04 under OrbStack on Apple silicon,
3 runs, medians and ranges):

| Route | Per-call cost |
|---|---:|
| C++ direct call into joined executable (`caller.cpp`) | 12.2 ns (11.7–18.1) |
| Verified binary's own `--time-solver` loop | 3.5 ns (3.4–3.8) |
| Python `ctypes` call into joined `.so` (`caller.py`) | 763 ns (730–763) |
| Python `ctypes` calling libc `fabs` (binding overhead reference) | 251 ns (245–286) |
| Python one-line stdin/stdout round-trip to verified binary, one process | 11.4 µs (11.2–11.7) |
| Python spawning verified binary per call | 23.6 ms (23.5–24.0) |

The container is emulated; `docs/benchmark.md` gives native x86-64 numbers (4.4 ns/call
velocity solver, 0.27 ms startup), so the spawn number is inflated here. Python 3.12 in
the image has no `Python.h` (`python3-dev` absent), so `ctypes` is the zero-dependency
Python caller; a CPython/pybind11 extension would remove most of the ~0.7 µs marshalling
cost but needs build headers installed in the image.

## Verified loop calling C++ (`tools/bindings_trial/verified_loop/`)

Here the proved Rattle program is in charge: a proved `main` runs a 1,000,000-step control
loop in one process, calling two C++ functions through the C ABI. `read_state(step) ->
State { start, target }` returns the start and target velocity for the step, and
`send_result(step, a, t)` receives the computed profile. Acceleration limits are fixed
(`A_MAX = 2.0`, `A_MIN = -2.0`). Each step passes the C++ values to velocity's proved
`run_case` domain guard from `rattle/velocity` (whose `motion.rt`, specs and proofs are
copied by `run.sh`; only the `Rattle.velocity` namespace becomes `Rattle.verified_loop`),
which checks `Inputs` before calling `fastest`. The rule is

```starlark
rattle_binary(
    name = "verified_loop",
    axioms = ["verified_loop::read_state", "verified_loop::send_result"],
    cc_deps = [":loop_cpp"],
    deps = ["@rattle//library/std"],
    o3 = True,
)
```

`tools/bindings_trial/verified_loop/run.sh` waits for a gap with no other `rattle-run`
container, stages `rattle/verified_loop/`, builds `//verified_loop:verified_loop`, runs the
valid, invalid and negative cases, benchmarks, then removes the staged package and restores
`rattle/MODULE.bazel`. The build gets a `PASSED` verdict; the axiom list it prints (also
saved as `verified_loop.verdict.axioms` in the ignored `tools/bindings_trial/build/` folder)
is:

```text
note: this verdict is conditional: the program's MIR keeps `main`'s contract if these axioms hold

axiom verified_loop::read_state, of the symbol `read_state`
    // Its type is `fn(u32) -> verified_loop::State`.
    // It relies on `#[repr(C)] struct verified_loop::State { start: f64, target: f64 }`.
    #[total]
    safe fn read_state(step: u32) -> State;

axiom verified_loop::send_result, of the symbol `send_result`
    // Its type is `fn(u32, f64, f64) -> ()`.
    #[total]
    safe fn send_result(step: u32, a: f64, t: f64);

Each also says that what it gives is valid at its type, and that it doesn't exit unless it is unconfined.
No theorem covers the executable. It also trusts the backend, the link, libc and all other code in the image.
```

The C++ contracts are as weak as the total loop allows: no `requires` or `ensures` clauses,
only `safe` and `#[total]`, so nothing is assumed about the values returned. Every returned
bit pattern is still validated before `fastest` uses it: an out-of-range velocity or a NaN
makes `run_case` return `None`, `main` returns status 1, and `send_result` is not called
(`VERIFIED_LOOP_BAD_INPUT=1` and `=n` exercise those checks). The valid run exits 0 and
prints the first, falling and last steps: `step=0 a=2 t=5`, `step=3 a=-2 t=10`,
`step=999999 a=-2 t=84.375`.

Two negative cases fail as expected:

- Calling `motion::fastest` directly on `read_state`'s result without validation
  (`negative/unvalidated.rt`) fails the theorem with `` `main` has goals that its tactic
  doesn't prove `` and the open goal `fastest-profile-requires ... ⟦specs.Inputs ...⟧`.
- Removing `verified_loop::send_result` from `axioms` fails the verdict with "the program
  takes the contract of `verified_loop::send_result` as an axiom, and no `--axiom` allows
  that".

Measured in the x86-64 Linux container (Ubuntu 24.04 under OrbStack emulation on Apple
silicon; `bench.py`, 15 runs, 1,000,000 steps):

| Quantity | Time |
|---|---:|
| Valid loop, wall time per process run | 41.0 ms median (38.1–105.2 ms) |
| Invalid one-step run (startup estimate) | 27.4 ms median (26.1–28.9 ms) |
| Per loop step including process startup | 41.0 ns |
| Per loop step, startup-adjusted | 13.6 ns |

A step includes both C++ calls, `run_case` validation, `fastest` and `send_result` (which
prints at three of the million steps). The container is emulated, so these are not native
timings.

**What the verdict covers and what is trusted.** The verdict is about the proved Rattle
program's MIR: `main` terminates, meets `result ≤ 1`, does not panic or have undefined
behavior, and every call into velocity meets its `requires`, with velocity's contracts
(including `fastest`'s finite, limits, duration, reaches, direction and optimal clauses and
`with_duration`'s clauses) proved from the copied specs and proofs. It is conditional on
the two printed axioms, which assume `read_state` and `send_result` are safe, return without
exiting or panicking, and give valid values of their types (all `f64` bit patterns, hence
validation). It does not cover the executable: as printed, it trusts the front end, the
compiler, backend, proof steps, link, adapters/shims, hosted runtime, system linker, libc,
the C++ source and compiler, the machine and Linux; and C++'s own memory, threads and
system calls (including `send_result`'s stdio output) are outside the trace. A false C++
axiom voids the verdict.

## What verification survives

- **Verified binary over pipes:** keeps the full Rattle verdict for the standalone
  executable (its `main`, text parsing and solver). The Python/C++ wrapper, the pipe
  protocol and the OS are outside the proof. No proof checks the wrapper's interpretation
  of the output. Cost: ~11 µs/call latency, or file-batch throughput ~0.72 µs/case native.
- **Exported shared object / `rattle_join`:** loses the verdict. The rules force an
  unproved build (`--unproved`) and the threat model states a `proved = False` build
  guarantees nothing (safe code in it can corrupt memory); `rattle_join` checks no proof
  even if the crate does not set `proved = False`. At best, if the `rattle_library` is
  `proved = True`, the crate's function contracts are checked about MIR; the result still
  trusts the front end, backend objects, linker/join step, FFI adapters, hosted runtime,
  libc and the foreign caller. C/Python callers do not prove the exported functions'
  `requires`, type invariants or float-mode assumptions (round-to-nearest, no traps), and
  must keep calls off signal handlers and not unwind across Rattle frames. The trial sets
  `proved = False`, so even those library proofs were not checked; only the source matches
  the earlier verified velocity crate.

Sources in the read-only compiler tree: `compiler/backend/abi/ffi/README.md`,
`docs/THREAT_MODEL.md`, `docs/THREAT_MODEL_DETAILS.md`, `docs/GUIDE.md`, `bazel/rules.bzl`,
and `compiler/backend/abi/ffi/hosted/src/enter.rt`.
