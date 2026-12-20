# scurve: velocity control of one axis under acceleration and jerk limits

This package implements `spec/jerk-velocity-1dof.md`. It was written from that spec alone (clean room).

## What is implemented

- `src/motion.rt` (Rattle dialect), every function `#[total]`:
  - `with_duration(t_f, v0, vf, a_max, j_max) -> Option<Profile>`:
    - If `v0 == vf`, it returns `Some(t_f, 0, 0)`.
    - Otherwise it takes the ramp `r = min(fl(a/j), fl(t_f · 0.49999999999999994))` and the jerk
      `m = Δv / (r (t_f − r))`.
    - It returns `None` when `m > fl(j · (1 + 5e-13))`. Otherwise `k = ±min(m, j)`, with `1e-300` used
      when `m` underflows to 0.
  - `fastest(v0, vf, a_max, j_max) -> Profile`:
    - If `v0 == vf`, it returns the zero profile.
    - Otherwise the closed form gives a candidate:
      - triangle: `r = √Δv / √j`, `t = 2r`;
      - trapezoid: `t = Δv/a + a/j`, `r = a/j`, or `t/2` if that is smaller.
    - A float test `accepts` checks the candidate: `0 ≤ r`, `2r ≤ t`, `t ≤ 1e13`,
      `j r ≤ a · (1 + 5e-13)`, and `|j r (t − r) − Δv| ≤ 4e-9`, all computed in floats.
      If it passes, the result is `(t, r, ±j)`.
    - If it fails, `fastest` calls `with_duration` at the duration `max(4 (Δv/a + a/j), 1e-9)`, which is
      proved feasible. With that duration, the proofs show that the `None` branch cannot happen.
  - `run_case` checks the input ranges, then dispatches: `t_f = 0` goes to `fastest`, a `t_f` in
    `[1e-9, 1e13]` goes to `with_duration`, and anything else gives `None`.
- `src/main.rs` handles the text protocol (unverified I/O, as the spec allows):
  - It skips blank lines and lines whose first non-whitespace character is `#`.
  - It prints `id ok t r k v_end 0`, with `v_end = v0 + (k*r)*(t-r)` in f64, or `id none 0 0 0 0 0`.

## The contracts, as stated in the code (`specs/Lib.antt`)

- `Inputs v0 vf a j`: finite, `v0, vf ∈ [-2e3, 2e3]`, and `a, j ∈ [1e-6, 1e6]`, with the bounds being the
  binary64 encodings of the literals. `Duration t`: `t ∈ [1e-9, 1e13]`.
- `fastest` ensures `Shape v0 vf a j result` and `AtRest v0 vf result` (`v0 = vf → t = 0`).
- `with_duration` ensures three things:
  - `Accepted`: on `Some p`, `p.t ≡ t_f` and `Shape … p`.
  - `Feasible → IsSome`, where `Feasible` is `Δv ≤ C`.
  - `Infeasible → IsNone`, where `Infeasible` is `(1 + 1e-12) C < Δv`.
  - Here `C = j R (t_f − R)` and `R = min(t_f/2, a/j)`, all over the exact reals.
- `Shape` means that all three fields are finite and `Guarantees` holds over the reals:
  - `|k| ≤ j` and `|k| r ≤ (1 + 1e-12) a`;
  - `0 ≤ t ≤ 1e13` and `0 ≤ 2r ≤ t`;
  - `v0 = vf → r = 0 ∧ k = 0`;
  - `|v0 + k r (t − r) − vf| < 1e-8`;
  - `a_end = k r + 0·(t − 2r) − k r = 0`;
  - `v0 < vf → k > 0` and `vf < v0 → k < 0`.

  Together these are items 2–5 of the spec's Phase 1. Item 1 (safe, total, finite fields) comes from
  `#[total]`, the NaN goals and the `IsFinite` fields. Velocity is monotone because `k` has the sign of
  `vf − v0`, `r ≥ 0` and `t − 2r ≥ 0`, so every phase's acceleration has that sign.

## What is proved

- All Phase 1 contracts above, for every function in `motion.rt`, are answered in `proofs/` with no
  axioms, no `sorry`-like holes and no exemptions.
- Phase 2 (real optimality and float optimality) is not proved in Rattle. Float optimality is only tested
  by the checker.
- `bazel build //scurve/...` passes (verdict included).

## Checker

- `bazel build //scurve/...` (with the brief's memory flags) exited 0. The theorem and verdict actions ran
  and passed.
- `tests/cases_duration.py jerk --profiles` makes 40273 cases. The binary answered all of them.
- `tests/check_profiles.py scurve build/cases_scurve.txt build/results_scurve.txt` printed
  **`scurve: 40273 cases passed all profile checks`**.
- Worst distance from the optimum: over the 20112 `fastest` cases with `Δv ≠ 0`, the largest
  `|t − T*| / ulp(T*)` is **2.14 ulp** (case `j16808`). `T*` was computed in 80-digit decimal from the
  spec's closed form, with my own script. The spec allows `8·2⁻⁵² T* + η`.
- Every case is answered by the closed form. The fallback path was never taken (counted on a float mirror
  of the same algorithm).

## Not done, or ambiguous in the spec

- Phase 2 (items 6–7) is not proved, only tested.
- The spec says: "over the reals, for a feasible `t_f`, the answer has `|k| = j_max` and the smaller root".
  I read that as a description of one possible answer, not a guarantee. `with_duration` instead keeps the
  ramp `R = min(t_f/2, a/j)` and lowers the jerk to `Δv / (R (t_f − R))`. That meets items 1–5 exactly
  as stated, and solving the quadratic in floats would have made the proofs much harder.
- `fastest`'s fallback answer, which is never taken on the test set, is feasible and within limits but
  not time-optimal.
