# Calling Rattle from C++ and Python — trial

Reproducible prototype for `docs/calling-from-python-and-cpp.md`.

- `velocity_lib/src/lib.rt`: C-ABI shim over `rattle/velocity/src/motion.rt`.
- `velocity_lib/BUILD.bazel`: `rattle_library(proved = False)`, `rattle_exports`, C++
  image + `rattle_join`, and shared-object image + `rattle_join`.
- `cpp/caller.cpp`: minimal C++ caller (validates `fastest`/`with_duration` and times 1M
  direct calls).
- `python/caller.py`: `ctypes` caller plus fallback timings (verified binary stdin/stdout
  streaming, spawn per call, and the binary's own `--time-solver` loop).
- `run.sh` builds both joins and the standalone velocity fallback together in a private
  Bazel workspace, then runs the callers against the copies in the ignored `build/` folder.

Run the trials one at a time, even across checkouts sharing the Bazel cache. Both scripts
poll for active `rattle-run` containers, but simultaneous launches can both pass that check.
Repeating a trial in the same checkout also replaces its output files.

Both scripts use the x86-64 `rattle` container. They expect the compiler at
`build/rattle-src/rattle/build/rattle` under the repository root.
For a worktree, set `RATTLE_SRC` to the absolute path of the compiler
checkout containing `rattle/`. Each run adds `rules_cc` only to its private module copy.
