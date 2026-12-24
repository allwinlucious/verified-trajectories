/-
spec/limits-and-durations.md, sections 3 and 4, for synchronized groups without recovery: the minimum
duration and the cycle count of a discrete duration, and the finite candidates they come from.
-/
import Trajectories.ManyAxes
import Trajectories.DurationSearch

namespace Trajectories.MinDuration

open Set
open Trajectories.Durations Trajectories.ManyAxes

variable {n : ℕ} {D v0 a0 vf af V A J : Fin n → ℝ} {tMin δ : ℝ}

/-- Every boundary point of the durations of a valid axis is one of its candidate roots. -/
theorem _root_.Trajectories.ManyAxes.Valid.frontier_subset_roots {D v0 a0 vf af V A J : ℝ}
    (h : Valid v0 a0 vf af V A J) :
    frontier {T | ∃ a, PositionJerkGeneral1D.Motion D v0 a0 vf af V A J T a} ⊆
      PositionJerkGeneral1D.roots D v0 a0 vf af V A J :=
  PositionJerkGeneral1D.frontier_feasible_subset_roots h.v_pos h.a_pos h.j_pos h.v0_le h.a0_le h.vf_le
    h.af_le h.start h.target

/-- **Jerk-limited group:** the least common duration that is at least `tMin` exists, and it is `tMin` or a
candidate root of one axis. -/
theorem jerk_min_duration [NeZero n]
    (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) (tMin : ℝ) :
    ∃ T, IsLeast (SyncGeneral.Common D v0 a0 vf af V A J ∩ Ici tMin) T ∧
      (T = tMin ∨ ∃ i, T ∈
        PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) :=
  let ⟨T, least, cand, _⟩ := search_ge (F := SyncGeneral.Feasible D v0 a0 vf af V A J)
    (P := (· ∈ SyncGeneral.Common D v0 a0 vf af V A J))
    (fun i => SyncGeneral.feasible_closed D v0 a0 vf af V A J i (h i).j_pos)
    (fun i => (h i).eventuallyAll) (fun i => (h i).frontier_subset_roots) (fun _ => Iff.rfl) tMin
  ⟨T, least, cand⟩

/-- **Jerk-limited group, discrete duration:** a least cycle count exists, and it is `⌈x / δ⌉` for `x` equal
to `tMin` or a candidate root of one axis. -/
theorem jerk_discrete [NeZero n] (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i))
    (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ SyncGeneral.Common D v0 a0 vf af V A J ∧
        tMin ≤ (k : ℝ) * δ} k ∧
      ∃ x, (x = tMin ∨ ∃ i, x ∈
          PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) ∧
        k = ⌈x / δ⌉₊ :=
  let ⟨k, least, ⟨x, hx, e⟩, _⟩ := search_cycles (F := SyncGeneral.Feasible D v0 a0 vf af V A J)
    (P := (· ∈ SyncGeneral.Common D v0 a0 vf af V A J))
    (fun i => SyncGeneral.feasible_closed D v0 a0 vf af V A J i (h i).j_pos)
    (fun i => (h i).eventuallyAll) (fun i => (h i).frontier_subset_roots) (fun _ => Iff.rfl) h0 hδ
  ⟨k, least, x, hx.imp_right mem_iUnion.mp, e⟩

/-- **Acceleration-limited group:** the minimum duration and the cycle count come from `tMin`, a fastest time
or the right end of a blocked interval. -/
theorem accel_min_and_discrete {ι : Type*} [Finite ι] [Nonempty ι] {D v0 vf V A : ι → ℝ}
    (hV : ∀ i, 0 < V i) (hA : ∀ i, 0 < A i) (h0 : ∀ i, |v0 i| ≤ V i) (hf : ∀ i, |vf i| ≤ V i)
    (ht : 0 ≤ tMin) (hδ : 0 < δ) :
    let cand (x : ℝ) := x = tMin ∨ ∃ i, x = PositionState1D.tStar (D i) (v0 i) (vf i) (V i) (A i) ∨
      x = (v0 i + vf i + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 - A i * D i)) / A i ∨
      x = (-(v0 i + vf i) + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 + A i * D i)) / A i
    let common := ⋂ i, AccelFeasible (D i) (v0 i) (vf i) (V i) (A i)
    (∃ T, IsLeast (common ∩ Ici tMin) T ∧ cand T) ∧
      ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ common ∧ tMin ≤ (k : ℝ) * δ} k ∧
        ∃ x, cand x ∧ k = ⌈x / δ⌉₊ := by
  intro cand common
  have closed i := accel_feasible_closed (D := D i) (hV i) (hA i) (h0 i) (hf i)
  have all := eventuallyAll_iInter fun i => accel_eventuallyAll (D := D i) (hV i) (hA i) (h0 i) (hf i)
  have edge {x : ℝ} (h : x = tMin ∨ ∃ i, LeftEdge (AccelFeasible (D i) (v0 i) (vf i) (V i) (A i)) x) :
      cand x := h.imp_right fun ⟨i, hi⟩ => ⟨i, accel_leftEdge (hV i) (hA i) (h0 i) (hf i) hi⟩
  obtain ⟨T, hT⟩ := exists_isLeast_ge (isClosed_iInter closed) all tMin
  obtain ⟨k, hk⟩ := exists_isLeast_cycles all hδ tMin
  obtain ⟨x, hx, e⟩ := cycles_eq_ceil closed ht hδ hk
  exact ⟨⟨T, hT, edge (eq_tMin_or_leftEdge hT)⟩, k, hk, x, edge hx, e⟩

/-! ### The worked cases: `D = 0`, `v0 = vf = 1`, `vMax = aMax = 1` -/

/-- With `tMin = 1` the duration is `4`. -/
theorem example_min_duration : IsLeast (AccelFeasible 0 1 1 1 1 ∩ Ici 1) 4 := by
  rw [blocked_accel_first]
  refine ⟨⟨Or.inr (mem_Ici.mpr le_rfl), by norm_num⟩, ?_⟩
  rintro t ⟨h | h, h1⟩
  · rw [mem_singleton_iff] at h
    rw [mem_Ici] at h1
    linarith
  · exact h

/-- With `δ = 3/4`: `k = 0` for `tMin = 0`, and `k = 6`, a duration of `9/2`, for `tMin = 1`. -/
theorem example_discrete :
    IsLeast {k : ℕ | (k : ℝ) * (3 / 4) ∈ AccelFeasible 0 1 1 1 1 ∧ (0 : ℝ) ≤ (k : ℝ) * (3 / 4)} 0 ∧
      IsLeast {k : ℕ | (k : ℝ) * (3 / 4) ∈ AccelFeasible 0 1 1 1 1 ∧ (1 : ℝ) ≤ (k : ℝ) * (3 / 4)} 6 := by
  rw [blocked_accel_first]
  refine ⟨⟨by simp, fun k _ => Nat.zero_le k⟩, ⟨Or.inr (by norm_num), by norm_num⟩, ?_⟩
  rintro k ⟨h | h, h1⟩
  · rw [mem_singleton_iff] at h
    rw [h] at h1
    norm_num at h1
  · rw [mem_Ici] at h
    have : (5 : ℝ) < k := by linarith
    have : 5 < k := by exact_mod_cast this
    omega

end Trajectories.MinDuration
