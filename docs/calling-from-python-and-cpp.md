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

## Removed prototypes

The C++/Python callers and the verified-loop prototype (`tools/bindings_trial/`) were removed because nothing
depends on them; they are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`. Their findings are the ones
above: joined exports have no verdict, and a proved loop can call C++ through two trusted axioms.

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
  library enables proofs. The removed staged `velocity_lib` omitted velocity's specs and proofs,
  and the shim never establishes the solver preconditions. With only `proved = True`
  changed, both joins built while the library build failed on missing definitions
  including `specs.Inputs`. Checking the contracts would require
  adding the missing specs and proofs, establishing those preconditions, enabling proofs
  and building its library target explicitly. Library theorems remain
  conditional until a program verdict checks their assumptions and dependencies.
  The current `proved = False` build gives no memory safety guarantee. Callers must
  satisfy type invariants and any `requires`, use round-to-nearest with subnormals
  enabled and traps disabled, avoid signal-handler calls and never unwind or jump
  across Rattle frames.

Sources in the compiler tree include `rattle --help`, `compiler/backend/abi/ffi/README.md`,
`docs/REFERENCE.md`, `docs/THREAT_MODEL.md`, `docs/THREAT_MODEL_DETAILS.md`,
`docs/GUIDE.md`, `bazel/rules.bzl` and `compiler/backend/abi/ffi/hosted/src/boundary.rt`.
