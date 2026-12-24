# Report: limits that are infinite, large or zero, for one joint

Branch `pc/unlimited`, from main as of `b33c35e`. It does not need `pc/durations` or `pc/moving-joints`.

`rattle/unlimited` is a layer over `position_state` and `position_jerk_general`, neither of which is changed. In place of a speed or acceleration limit that is infinite
or from 1e9 on, the solver gets the largest binary64 number below 1e9. The layer then checks that no motion as fast as the answer can reach it. With a zero limit it
decides exactly. Spec: `spec/unlimited-and-zero-limits.md`, with a table of every combination. Notes: `rattle/unlimited/NOTES.md`.

**To decide.**

- With neither an acceleration nor a jerk limit there is no fastest motion, so the answer is `Unbounded`. Ruckig answers `|pf − p0| / v` there, with a speed that jumps at
  both ends. If users expect that, it needs a mode of its own.
- A jerk limit from 1e9 on is `LimitRange`, and so is such an acceleration limit without a jerk limit: there the limit is always reached, so nothing can stand for it.

## PROVED

`//unlimited:unlimited` and its text program build. No axioms, no unproved modules.

- An answered motion has its solver's whole contract, and its duration is the least under the **real** limits within that solver's rounding.
- `NoMotion`: no motion of any duration exists. `TrajectoryDuration`: motions exist, all above 7000 s. 0 s is answered only where the state is the target.
- `LimitRange` names the check that failed, so a move that passes it cannot be refused.
- Total on any binary64 words. One solver call.
- Four wrong programs (`tests/attacks/unlimited`) meet the contract without one clause, and the whole contract refuses them: refuse everything, call everything
  impossible, say that every joint is there, plan with a speed limit of 1 where there is none.

## TESTED

- 18,000 cases (seeds 1 to 3) with the exact checker `tests/check_unlimited.py`, which computes the least time on its own: 0 failures. Among them are every combination of
  kinds of limits, small moves under limits near 1e9, long cruises, and moves on both sides of where a missing limit is refused.
- The checker refuses wrong answers (`tests/test_unlimited_checker.py`).
- Three broken copies of the program do not prove: each of the two checks made too weak, and a stand-in used only from 2e9 on.
- Ruckig through its public interface, with `inf` and 0 as limits: of 8,246 answered cases the same duration to 1e-9 in 7,257, an end missed by more than 1e-9 of the motion in 565, an
  error in 413, longer in 11, never shorter in a motion that reaches the target. Whether Ruckig keeps the limits on the way was not measured.
- On this branch: `.github/rattle_proofs.sh check`, `.github/test_rattle_proofs.sh`, the build of every crate with `//ffi:motion_shared`, and `tests/attacks/run.sh` exit
  with 0. The Python tests for statements, links, benchmark, loops, the oracle checker and this checker pass; `tools/statements.py check` matches 19 crates.

## NOT DONE

- `NeedsSolver`: a joint that cruises with `a = 0`, or keeps its acceleration with `j = 0`, and has its target on that line. A motion exists (`T = d/u`, or `(w − u)/b`), and
  no proved solver returns it. It does not come up for a joint that must not move.
- With a jerk limit and no speed limit, moves whose peak speed is between about 1/8 of 1e9 and 1e9 are refused with `LimitRange`, although they could be answered.
- That `Unbounded` has no fastest motion is argued in the spec, not proved.
- Several joints, limits per direction, a given duration, states outside the limits.
- Not wired into the library, C or Python: they still refuse such limits.
- CI has not run: nothing is pushed. No bound on the running time in seconds.
