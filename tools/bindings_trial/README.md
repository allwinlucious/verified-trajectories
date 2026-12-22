# Calling Rattle from C++ and Python — trial

Reproducible prototype for `docs/calling-from-python-and-cpp.md`.

- `velocity_lib/src/lib.rt`: C-ABI shim over `rattle/velocity/src/motion.rt`.
- `velocity_lib/BUILD.bazel`: `rattle_library(proved = False)`, `rattle_exports`, C++
  image + `rattle_join`, and shared-object image + `rattle_join`.
- `cpp/caller.cpp`: minimal C++ caller (validates `fastest`/`with_duration` and times 1M
  direct calls).
- `python/caller.py`: `ctypes` caller plus fallback timings (verified binary stdin/stdout
  streaming, spawn per call, and the binary's own `--time-solver` loop).
- `run.sh`: waits for other `rattle-run` containers, stages the temporary Bazel package
  `rattle/bindings_trial/` (copying `rattle/velocity/src/motion.rt`), temporarily adds
  `rules_cc` to `rattle/MODULE.bazel`, builds and runs everything in the x86-64 `rattle`
  container, then cleans up. Generated binaries are in the git-ignored `build/` folder.
