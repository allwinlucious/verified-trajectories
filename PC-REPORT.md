# Report: stress test of every binary and the library

Host: native x86-64, AMD Ryzen 7 9850X3D, Docker under WSL2. Ruckig is the pinned commit, through its public API.
This file is updated as findings are committed.

## Built and proved

All crates build and prove natively: 437 Bazel actions, 10 program verdicts, `//motion`, `//ffi:motion_ffi` and the
joined `//ffi:motion_shared`. Every binary tested below is byte-identical to the file of that proved build.

## Tested

| Program | Cases | Wrong answers, crashes, hangs |
|---|---:|---:|
| Nine solver programs, first round (`tests/stress.py`, seed 1) | 1,419,600 | 0 |
| `position_jerk_general` (seeds 1, 2) | 176,000 | 0 (one false alarm of the checker, below) |
| Library (`tests/stress_library.py`, seeds 2 to 4) | 78,600 | 0 (model corrected twice, below) |

## Found

1. **Checker, false alarm.** `pjgeneral 0 1e-300 1 0 1 1 1 999999999.9999999`: the answer is `1 - 4e-300` units of
   `2^-52 T*` from the optimum, and the checker's enclosure of `T*` was too wide to tell. It now narrows the enclosure
   there. Test: `test_duration_on_the_edge_of_the_bound`.
2. **Test wrong on x86-64.** `tests/test_benchmark.py` expected the mode `emulated` on every host. CI does not run it.
3. **Library, needless refusal at the top of the range.** With `v_max = 999999999.9999999` and `v0 = 1000000000.0005`
   (inside the tolerance of `1e-12`), the raised limit reaches `1e9` and `plan` returns `ErrorInvalidInput`. The same for
   `a_max` and `a0`. The spec does not list this.
4. **Library and moving-state solvers, slow outliers.** An end velocity of `1.5e-323` takes `plan` from under 1 us to
   3.2 ms: `position 0 0 0 -> 0.38172492184260476 1.5e-323 0`, limits `0.8338240284432936 2.530982536976622
   9.216657808383825`.

## Not done

See the end of the session; this list is still open.
