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
| `velocity position scurve position_jerk brake`, aimed at switches and edges (`tests/stress_closed_form.py`) | 7,317,898 | 0 |
| The same five, `tests/stress.py` seed 140, extended checker | 1,096,800 | 0 |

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

5. **Text programs (not proved).** `scurve` ignores the kind column (`a brake 0 1 1 1 0` is answered); `velocity`,
   `position`, `scurve`, `position_jerk` and `brake` ignore extra columns. Both tests are marked as expected failures
   until fixed. One unreadable line (`1_0`, `0x1p0`, a missing field, bytes that are not UTF-8) ends the program and
   loses the later rows; `multi_axis` loses every row. An indented comment stops `velocity`. A closed stdout loses the
   output with exit code 0. 4,185,000 decimals were parsed to the nearest binary64.
6. **Allowed by the spec, surprising.** `with_duration` can refuse the duration that `fastest` returned:
   `position 0.81 0.9 1 0 0` gives 1.8 and `t_f = 1.8` gives `none`; also `jerk 0 0.245 0.7 2`. `position` answers
   `0 < D < 2^-74` without moving.
7. **Checker blind spots, closed.** `velocity`: the reported end velocity, the limit on empty profiles, rows without a
   profile, ids and widths. `position`: a requested duration is now decided exactly.
8. **Ruckig quicker or alone, closed-form solvers.** No quicker answer is exactly valid: it stays put or ends within
   its tolerance. Ordinary examples, both for `brake`: `1.35 -0.9 0.9 0.3 3` takes 3.0000000192 s against 3 s, and
   `-0.25 0.1 0.1 0.02 0.5`, on the headroom limit in decimals and just outside in binary64, is refused.

## Not done (stopped at the usage limit)

- **Unfinished, on the local branch `pc/stress-wip`, not reviewed, results not claimed:** aimed stress of the
  moving-state solvers, the general solver, `multi_axis` and the library, its C and Python interfaces, and a change to
  `rattle/` (big-number code, estimates, sampling) that aims to remove the slow outliers. That change touches proof files
  and has not been confirmed here to build, prove or keep the answers.
- Findings 3, 4 and 5 are not fixed, and the spec does not list finding 3 yet.
- The progress log and `docs/status.toml` are unchanged. CI does not run the new test files.
