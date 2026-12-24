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
| `velocity_state position_state position_jerk_state`, aimed (`tests/stress_states.py`) | 2,200,529 | 0 |
| The same three, targets around the jump of `T*` | 782,300 | 0 |
| `multi_axis`, aimed (`tests/stress_multi_axis.py`) and mixed | 405,412 | 0 |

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

5. **Text programs, fixed.** `scurve` ignored the kind column (`a brake 0 1 1 1 0` was answered); `velocity`,
   `position`, `scurve`, `position_jerk` and `brake` ignored extra columns; an indented comment stopped `velocity`.
   The specs now say what stops a program, the five are built and proved again, and 2,414,000 answers are identical
   before and after. Kept on purpose: one unreadable line ends a program with an error, and the later rows get no
   answer. A closed stdout still loses the output with exit code 0. 4,185,000 decimals were parsed to the nearest
   binary64.
6. **Allowed by the spec, surprising.** `with_duration` can refuse the duration that `fastest` returned:
   `position 0.81 0.9 1 0 0` gives 1.8 and `t_f = 1.8` gives `none`; also `jerk 0 0.245 0.7 2`. `position` answers
   `0 < D < 2^-74` without moving.
7. **Checker blind spots, closed.** `velocity`: the reported end velocity, the limit on empty profiles, rows without a
   profile, ids and widths. `position`: a requested duration is now decided exactly.
8. **Ruckig quicker or alone, closed-form solvers.** No quicker answer is exactly valid: it stays put or ends within
   its tolerance. Ordinary examples, both for `brake`: `1.35 -0.9 0.9 0.3 3` takes 3.0000000192 s against 3 s, and
   `-0.25 0.1 0.1 0.02 0.5`, on the headroom limit in decimals and just outside in binary64, is refused.

9. **Moving states: long answers just past the jump of `T*`. The largest practical gap to Ruckig.** `T*` jumps at the
   displacement of the direct ramp. A target computed in floats often lands a rounding error on the far side, and the
   exact answer is then a detour, while Ruckig returns the short ramp and misses by a rounding error:

   | Input | Here | Ruckig | Least miss of a motion that short |
   |---|---:|---:|---:|
   | `pstate 0.015 0.1 0.2 1 1` | 0.5 s | 0.1 s | 2.2e-18 |
   | `vstate 0 0.1 0.015 0.2 1 1` | 0.5 s | 0.1 s | 2.2e-18 |
   | `pjstate 0.3 0.1 0.2 1 0.1 0.1` | 6.236 s | 2 s | 2.8e-17 |
   | `pstate 210 1 1.1 2 0.0005` | `ErrorTrajectoryDuration` | 200 s | shorter than the direct ramp |

   For targets computed from the direct ramp with ordinary magnitudes this happens in 43 %, 43 % and 28 % of cases
   (velocity, position, jerk-limited position), with a median of 5.2, 5.2 and 3.2 times the time. The answers meet
   the contract: the exact comparator finds no motion as short as Ruckig's. A target tolerance would be a change of the
   spec, so it is left to the owner.
10. **`position_jerk_state`, widest needless refusal below 7000 s:** 1.540e-12 s, inside the documented 1.6e-12 s:
    `pjstate 23.365020751959076 0 0 1 1.9073486328129866e-06 536870912.0001369`.
11. **`position_jerk_state`, slowest input:** `pjstate 5e-324 -1 1 2 1 1` takes 17.7 ms, the worst found 30 to 36 ms.
12. **Ruckig fails where these solvers answer:** 40,467 aimed cases, for example `pjstate 0.6245 0.8 0.5 0.8 0.8 1.3`
    (error -110), and it crashes on `pjstate 286.8125069609106 0.234375 10.796875 10.796875 0.40625 0.015625`.

13. **`multi_axis` checker, three gaps closed.** It accepted a still axis with a jerk or a `-0.0`, a common duration up to
    `7000 (1 + 2^-52)`, and times that differ in the sign of zero. The contract rules these out; the binary never did it.
14. **`multi_axis` was 25 to 450 times slower than Ruckig; now 14 to 26 times faster than it was.** At least 97 % of the
    time was in word-by-word bisections. They now start from estimates (`rattle/multi_axis/src/guess.rt`), and the
    slowest axis skips its search. The crate is proved again with `specs/` and every existing `requires` and `ensures`
    unchanged, no axioms and no unproved modules. Output byte-identical on 142,113 cases, and on 46,500 more in a second
    check; 194,306 cases checked exactly on the new binary, 0 failures. `together`, ordinary moves, busy PC: 1 axis 137
    to 6.4 us, 7 axes 1,197 to 72 us, 30 axes 5,483 to 321 us. Ruckig, timed in another run with setup and printing:
    3.7, 18 and 35 us, so it is still faster. `statements/multi_axis.txt` changed by two lines, the private module.
15. **`multi_axis` against Ruckig, 194,236 comparisons:** the same time in 154,566; Ruckig gives no answer in 5,392
    (`0.006 0.3 0.3 3` is an ordinary one); it is quicker in 2,713, always by leaving an axis at its start. It alone
    answers 12,712, all with a least time above 7000 s or limits outside the range. `straight` refuses some moves inside
    the documented rounding band at 7000 s.

## Not done

- **Unfinished, on the local branch `pc/stress-wip`, not reviewed, results not claimed:** aimed stress of the
  general solver and the library, its C and Python interfaces, and a change to
  `rattle/` (big-number code, estimates, sampling) that aims to remove the slow outliers. That change touches proof files
  and has not been confirmed here to build, prove or keep the answers.
- Findings 3 and 4 are not fixed, and the spec does not list finding 3 yet.
- The progress log and `docs/status.toml` are unchanged. CI does not run the new test files.
