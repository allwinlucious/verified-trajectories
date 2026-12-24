# Native x86-64 check of main, 2026-12-24

PC: AMD Ryzen 7 9850X3D, WSL2 (Linux 6.6), everything in Docker. Base: `cfd120b`.

## Passed
- **Rattle:** all 12 crates built and proved with CI's script (432 actions; no unproved modules, axioms or skipped proofs).
  The compiler is the checksum-pinned toolchain CI uses; it was not bootstrapped here.
- **Lean:** 9,084 jobs; 352 theorems, only `propext`, `Classical.choice`, `Quot.sound`.
- **CI's spec tests:** every Ruckig-against-spec problem, 0 unexpected differences; statements lock; all unit tests.
- **Binaries, exact checkers:** nine solvers on CI's cases, the whole-range and edge tests (`position` and `scurve` have
  no edge cases), `multi_axis` (4,036 cases), the library against Ruckig, the examples in Python, C++ and Rust.
- **714,391 cases** of `tools/readme_figures.sh`: all pass, recorded numbers unchanged.
- **`tools/ruckig_range.sh`:** same numbers as recorded; only seven binary hashes changed.

## Failed, and fixed
- `tests/test_benchmark.py` expected "emulated" on every host. It now expects "native" on x86-64. CI does not run this file.
- `jobs/bench_job.sh` and `tools/benchmark.py` left out `position_jerk_general`. Added.

## Timings (docs/benchmark.md; 5 runs, library and multi_axis 7; PC idle)
- Closed-form solvers: 8 to 31 ns a call, 0.19 to 0.45 of Ruckig's time.
- End to end against Ruckig: `velocity_state` 2.9 / 3.0 µs, `position_state` 2.9 / 2.7, `position_jerk_state` 35.5 / 3.2,
  `position_jerk_general` 25.3 / 3.8.
- `multi_axis`: 7 axes 1.2 ms (together), 0.8 (straight); 30 axes 5.8 and 3.6 ms.
- Library: plan 0.02 to 35 µs on average by kind, slowest case 70 µs.
- **To look at:** `motion_sample` takes 18 to 66 µs, often more than the plan. Not changed: larger than a small fix.

## Not done
- `tools/release` checks: not on this branch, and `origin/main` could not be fetched (the bundle is gone).
- The Lean-to-AnTT translation (`tools/lean_to_antt`), `tools/bindings_trial`, `tools/ruckig_replay.py` and the demos' rendering
  were not run. Python helper scripts ran on the host in a few places (statements check, text extraction).
- No `docs/status.toml` milestone: no cell of the matrix changed. A progress-log line was added.
- Older timings from other machines were left as they are, with their machine named.
- Left in place: Docker images, the volumes `native-check_rattle-bazel-cache` and `work_rattle-bazel-cache`, and `build/`.
