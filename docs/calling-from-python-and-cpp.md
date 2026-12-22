# Calling Rattle from C++ and Python

## Recommendation

Rattle can emit a callable C-ABI shared object or executable image, but the route that makes
it callable (`rattle_exports` + `rattle_join`, or `rattle imports` + `rattle link --image`)
is always built with `--unproved` and has **no verdict**.

- For speed, export a Rattle function as `#[unsafe(no_mangle)] pub extern "C" fn`, join it
  into a shared object with `rattle_join`, and call it from C++ (direct call) or Python
  (`ctypes`). In this trial the solver call itself is ~3.5 ns; the C++ call took ~12 ns and
  Python `ctypes` ~0.76 µs per call.
- To retain the standalone executable's safety verdict and solver proofs, drive it over
  stdin/stdout pipes (~11 µs/call in one long-running process, ~0.72 µs/case native file
  throughput per `docs/benchmark.md`). The verdict gives no service or protocol guarantee.
  Spawning one process per call costs milliseconds.
- For a joined library, validate inputs in the Rattle wrapper. To check function proofs,
  supply the specs and proofs, set `proved = True` and explicitly build the library target.
  Building only the joins requests code even when that flag is set.

## What Rattle can emit

The CLI's `bodies` writes MIR. `export` writes generic and inline bodies for other crates,
and `object` emits machine code. `imports` writes an ELF object naming foreign functions
for an image. `link --image` joins code to that foreign image. `build` compiles and links
without proofs, while `verdict` links the theorems and compiles their MIR.
Under Bazel, `rattle_library` produces interfaces (`.rti`),
layouts (`.rtc`), bodies (`.rtb`), objects (`.rto`/`.rts`) and a whole-program object;
`rattle_exports` builds a static `cc_library` holding only the exported names; `rattle_join`
splices the crate's code into an executable or shared-object image.

- **C ABI/FFI:** `extern "C"` blocks and `#[unsafe(no_mangle)] pub extern "C" fn` exports;
  the linker writes an adapter between Rattle's and C's calling conventions (the trial
  binary has `velocity_lib::velocity_fastest::adapter`). The FFI accepts numbers, `bool`,
  `char`, raw pointers, references, `NonNull` and `extern "C" fn`. Only references,
  `NonNull` and C function pointers may be wrapped in `Option`. It also accepts
  `#[repr(C)]` structs without `align` and enums with integer `repr`. Fields may include
  these types, arrays or slices. Another crate's private fields go unchecked. A
  `#[repr(transparent)]` wrapper is allowed only as a field and must wrap `MaybeUninit`
  if its field is private to another crate. A slice parameter takes two C arguments
  (address and length). Rattle masks incoming `bool` values and leaves enums unmasked.
  The hosted runtime rejects duplicate exports and reserves `exit`, `mprotect`,
  `pthread_create`, `pthread_detach`, `pthread_getspecific`, `pthread_key_create`,
  `pthread_self`, `pthread_setspecific` and, outside libraries, `main`.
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
  that made it, and otherwise borrows a Rattle stack of the default size. Calls can overlap.
  `velocity_fastest` returns by value, while `velocity_with_duration` writes to caller-owned
  storage. Foreign code has a 100 KiB default stack guarantee (`--foreign-stack`).

## Prototype (`tools/bindings_trial/`)

Both scripts expect the compiler at `build/rattle-src/rattle/build/rattle`. In a worktree
without that checkout, set `RATTLE_SRC` to its absolute path (the directory containing
`rattle/`). Each script stages a private Bazel workspace with its own `MODULE.bazel`
and waits for other `rattle-run` containers before invoking Bazel. Run trials one at a time
across checkouts sharing the cache. Simultaneous starts can both pass the poll, and two
runs of the same script in one checkout also share output files.

`run.sh` builds both joins and `//velocity:velocity` together, copies all three outputs
into `tools/bindings_trial/build/` and runs the callers there in the x86-64 container.
The shim uses `proved = False` and exports:

- `ProfileOut velocity_fastest(v0, vf, a_max, a_min)`
- `bool velocity_with_duration(t_f, v0, vf, a_max, a_min, ProfileOut *out)`

Rattle receives `out` as `&mut ProfileOut`. Every call, even one that returns false,
requires a non-null, properly aligned pointer to an initialized `ProfileOut` (two doubles,
`a` then `t`). Give the function exclusive writable access for the entire call. Use a
separate output for each concurrent call and read the result only on true. In Python,
create `q = Profile()` and pass `ctypes.byref(q)`. Passing `None` can crash Python.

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

`tools/bindings_trial/verified_loop/run.sh` builds `//verified_loop:verified_loop`,
runs the valid, invalid and negative cases, benchmarks, then removes its workspace.
The build passes and saves the following verdict in
`tools/bindings_trial/build/verified_loop/verified_loop.verdict.axioms`.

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
| Valid loop, wall time per process run | 41.1 ms median (37.9–101.2 ms) |
| Invalid one-step run (startup estimate) | 27.8 ms median (27.0–30.9 ms) |
| Per loop step including process startup | 41.1 ns |
| Per loop step, startup-adjusted | 13.3 ns |

A step includes both C++ calls, `run_case` validation and `fastest`. The process timing
also includes reporting three samples at process exit.

### Scope of the loop verdict

The conditional verdict covers Rattle's MIR. The proof checks that `main` is total,
returns a status at most 1, avoids panic and undefined behavior, and meets the solver
preconditions. The copied proofs establish `fastest`'s finite, limits, duration, reaches,
direction and optimal clauses and the contracts of `with_duration`. Neither the status
bound nor `run_case`'s totality specifies which profile reaches `send_result`.

- The two printed axioms require safe calls for all arguments, including concurrent calls.
  Both imports must return once with valid typed values, without panic or process exit.
  Neither promises a particular value. A false axiom invalidates the conclusion.
- Progress assumes no thread starvation, returning runtime calls and sufficient resources.
  Stack, heap, thread or generic table exhaustion can still abort a run. C++ reads the test
  mode at startup and saves three samples in lock-free memory. A C++ destructor reports
  them after `main` returns. A full pipe can delay process exit at that point.
- Foreign code must stay within its stack allowance, preserve round-to-nearest with
  subnormals enabled and traps disabled, and never unwind or jump across Rattle frames.
  Its own memory, threads and system calls fall outside the trace.
- Even with only `cc_deps`, the loop uses the Rust toolchain and links Rust's standard
  library. The loop also trusts the backend in the foreign setting, adapters, shims,
  hosted runtime, second link, system linker and loader, libc, C++ and its compiler,
  and other loaded code. No theorem covers this foreign-linked executable.

## What verification survives

Both the standalone and loop verdicts trust the logic and specs, AnTT's kernel,
elaborator and cache, the Rattle front end, driver, compiler binary and bootstrap,
Bazel, its build rules and caches, Linux and the machine. A stale proof or incorrect
build can invalidate either verdict independently of the loop's two foreign axioms.

- **Standalone velocity over pipes** retains its executable safety verdict and solver
  proofs. Its Rust-dialect `main` is unconfined and has no I/O contract. Parsing correctness,
  continued service, termination and correspondence between input and printed profile
  are unspecified. For example, an unknown case kind panics and ends the process. The
  wrapper and its interpretation of the output are outside the proof.
- **Joined exports** have no verdict. Both joins use unproved objects, even if the
  library enables proofs. The staged `velocity_lib` omits velocity's specs and proofs,
  and the shim never establishes the solver preconditions. With only `proved = True`
  changed, both joins built while the library build failed on missing definitions
  including `specs.Inputs`. Checking the contracts would require
  adding the missing specs and proofs, establishing those preconditions, enabling proofs
  and building `//bindings_trial:velocity_lib` explicitly. Library theorems remain
  conditional until a program verdict checks their assumptions and dependencies.
  The current `proved = False` build gives no memory safety guarantee. Callers must
  satisfy type invariants and any `requires`, use round-to-nearest with subnormals
  enabled and traps disabled, avoid signal-handler calls and never unwind or jump
  across Rattle frames.

Sources in the compiler tree include `rattle --help`, `compiler/backend/abi/ffi/README.md`,
`docs/REFERENCE.md`, `docs/THREAT_MODEL.md`, `docs/THREAT_MODEL_DETAILS.md`,
`docs/GUIDE.md`, `bazel/rules.bzl` and `compiler/backend/abi/ffi/hosted/src/boundary.rt`.
