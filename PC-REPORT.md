# Report: limits that are infinite, large or zero, for one joint

Branch `pc/unlimited`, with main as of `780cde7`. It does not need `pc/durations` or `pc/moving-joints`. This is the state after the review of `c5a4504`.

`rattle/unlimited` is a layer over `position_state` and `position_jerk_general`, neither of which is changed. In place of a speed or acceleration limit that is infinite
or from 1e9 on, the solver gets the largest binary64 number below 1e9. The layer then checks that no motion as fast as the answer can reach it. With a zero limit it
decides exactly. Spec: `spec/unlimited-and-zero-limits.md`. Notes: `rattle/unlimited/NOTES.md`.

**What the review asked for**

| Finding | Now |
|---|---|
| 1 to 5, the contract allowed answers of another kind | The spec decides the kind of an input once, by ordered tables, and every clause names its kind. Proved: no input has two kinds, and only the answers of its kind are allowed, for `position`, `rate`, `trapezoid` and `velocity` |
| 6, `LimitRange` for a settled speed past the speed limit | `InvalidInput`, for every `v` that is not infinite; also in the checker |
| 7, the checker let `LimitRange` pass for every move above 7000 s | It has to fail the check at 7000 s |
| 8, cruises without an acceleration limit refused | The speed limit bounds the acceleration too: `g² ≤ 2 v j + (a0² + af²)/2`. The three inputs of the review are motions, the one with 10,000 m is `TrajectoryDuration`. From rest to rest a refusal needs `v·j` above about 5e17. The wrong factor (1/8) is now 1/4 |
| 9, the target acceleration was not compared with Ruckig's; order of errors | Compared; `InvalidInput` comes before `WithoutJerk` everywhere |
| 10, counts and wording | Fourteen crates; the bounds name their solvers; what `v = 0` answers is said exactly. README is main's, unchanged |
| 11, attacks | Six wrong programs for `position` and six for `rate`; a theorem for all four calls and all inputs; seven of the review's inputs |

**How large was the gap of `NeedsSolver`?** Every joint that cruises with `a = 0`, or keeps its acceleration with `j = 0`, towards a target on its line. It is closed for constant
speeds and accelerations from 1e-6 to below 1e9, with `position_state`; outside that range it is `LimitRange`. The error is gone.

**To decide.** With neither an acceleration nor a jerk limit the answer stays `Unbounded`, as you wrote. A jerk limit from 1e9 on is `LimitRange`, and so is such an acceleration limit
without a jerk limit: there the limit is always reached, so nothing can stand for it.

## PROVED

`//unlimited:unlimited` and its text program build. No axioms, no unproved modules.

- Every answer is of the one kind that the input has.
- A motion has its solver's whole contract, and its duration is the least under the **real** limits within that solver's rounding. Next to a jump of the least time it is the least
  for the displacement that the solver's tolerance allows, and every motion for the asked one takes longer by `2⁻¹⁰`.
- A steady motion is the only one there is, and its time is within the solver's rounding.
- `NoMotion`: no motion of any duration exists. `TrajectoryDuration`: motions exist, all above 7000 s. `LimitRange` for a missing limit names the check that failed.
- Total on any binary64 words. One solver call.
- Twelve wrong programs meet the contract without one clause, and the whole contract refuses them.

## TESTED

- 18,000 cases (seeds 1 to 3) with the exact checker `tests/check_unlimited.py`, which computes the least time on its own: 0 failures.
- The checker refuses wrong answers (`tests/test_unlimited_checker.py`).
- Five broken copies of the program do not prove.
- Ruckig through its public interface, with `inf` and 0 as limits: of 9,222 answered cases the same duration to 1e-9 in 8,137, an end missed by more than 1e-9 of the motion in 522, an
  error in 546, longer in 17, never shorter in a motion that reaches the target. Whether Ruckig keeps the limits on the way was not measured.
- With main as of `780cde7` merged: `.github/rattle_proofs.sh check`, `.github/test_rattle_proofs.sh`, the build of every crate with `//ffi:motion_shared`, and
  `tests/attacks/run.sh` (11 tests) exit with 0. The Python tests for statements, links, benchmark, loops, the oracle checker and this checker pass; `tools/statements.py check` matches 19 crates.

## NOT DONE

- Steady motions slower than 1e-6 or from 1e9 on.
- With a jerk limit and neither a speed nor an acceleration limit, moves whose peak speed is between about 1/4 of 1e9 and 1e9 are refused with `LimitRange`, although they could be answered.
- That `Unbounded` has no fastest motion is argued in the spec, not proved.
- Several joints, limits per direction, a given duration, states outside the limits.
- Not wired into the library, C or Python: they still refuse such limits.
- CI has not run: nothing is pushed. No bound on the running time in seconds.
