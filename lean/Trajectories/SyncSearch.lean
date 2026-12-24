/-
spec/many-axes-modes.md: how a program finds the common duration of jerk-limited axes and moves them.

The least common duration is the least of finitely many explicit candidates that passes an explicit test on every
axis (`tSync_isLeast_search`), and at that duration, or any other that passes, every axis has a motion that is
written down (`common_motion`).
-/
import Trajectories.FixedDuration
import Trajectories.MinDuration

namespace Trajectories.SyncSearch

open Set
open Trajectories.Durations Trajectories.ManyAxes

variable {n : ℕ} {D v0 a0 vf af V A J : Fin n → ℝ} {T tMin δ : ℝ}

/-- The candidate durations of all the axes. -/
def candidates (D v0 a0 vf af V A J : Fin n → ℝ) : Set ℝ :=
  ⋃ i, PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)

/-- The explicit test that every axis has a motion of duration `T`. -/
def Passes (D v0 a0 vf af V A J : Fin n → ℝ) (T : ℝ) : Prop :=
  ∀ i, FixedDuration.Feasible (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T

section
variable (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i))
include h

theorem candidates_finite : (candidates D v0 a0 vf af V A J).Finite :=
  finite_iUnion fun i => PositionJerkGeneral1D.roots_finite (h i).a_pos (h i).j_pos

/-- **The test is exact:** it holds at the common durations and nowhere else. -/
theorem passes_iff : Passes D v0 a0 vf af V A J T ↔ T ∈ SyncGeneral.Common D v0 a0 vf af V A J := by
  unfold Passes SyncGeneral.Common SyncGeneral.Feasible
  rw [mem_iInter]
  exact forall_congr' fun i => (FixedDuration.feasible_iff (h i).a_pos (h i).j_pos (h i).v0_le (h i).a0_le
    (h i).vf_le (h i).af_le (h i).start (h i).target).symm

/-- **The motions, written down,** at any duration that passes the test. -/
theorem common_motion (hT : Passes D v0 a0 vf af V A J T) (i : Fin n) :
    PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T
      (FixedDuration.accel (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T) :=
  FixedDuration.accel_motion (h i).a_pos (h i).j_pos (h i).v0_le (h i).a0_le (h i).vf_le (h i).af_le
    (h i).start (h i).target (hT i)

/-- **The search with a minimum duration:** the least common duration that is at least `tMin` is the least of
`tMin` and the finitely many candidates that is at least `tMin` and passes the test. -/
theorem search_isLeast [NeZero n] (tMin : ℝ) :
    ∃ T, IsLeast (SyncGeneral.Common D v0 a0 vf af V A J ∩ Ici tMin) T ∧
      IsLeast {T | T ∈ insert tMin (candidates D v0 a0 vf af V A J) ∧ tMin ≤ T ∧
        Passes D v0 a0 vf af V A J T} T := by
  obtain ⟨T, hT, hc⟩ := MinDuration.jerk_min_duration h tMin
  refine ⟨T, hT, ⟨hc.imp_right fun ⟨i, hi⟩ => mem_iUnion.mpr ⟨i, hi⟩, hT.1.2, (passes_iff h).mpr hT.1.1⟩,
    fun t ht => hT.2 ⟨(passes_iff h).mp ht.2.2, ht.2.1⟩⟩

/-- **The search for the least common duration:** `tSync` is the least of the finitely many candidates that is
at least every axis's own fastest time and passes the test. -/
theorem tSync_isLeast_search [NeZero n] :
    IsLeast {T | T ∈ candidates D v0 a0 vf af V A J ∧ (∀ i, SyncGeneral.tStar D v0 a0 vf af V A J i ≤ T) ∧
      Passes D v0 a0 vf af V A J T} (SyncGeneral.tSync D v0 a0 vf af V A J) := by
  have least := sync_exists_isLeast (D := D) h
  obtain ⟨i, _, hi⟩ := tSync_mem_roots (D := D) h
  refine ⟨⟨mem_iUnion.mpr ⟨i, hi⟩, fun k => ?_, (passes_iff h).mpr least.1⟩,
    fun t ht => least.2 ((passes_iff h).mp ht.2.2)⟩
  exact (PositionJerkGeneral1D.fastest_isLeast (h k).v_pos (h k).a_pos (h k).j_pos (h k).v0_le (h k).a0_le
    (h k).vf_le (h k).af_le (h k).start (h k).target).2 (mem_iInter.mp least.1 k)

/-- When the slowest axis's own time passes the test, it is the common duration. -/
theorem tSync_eq_of_passes [NeZero n] {i : Fin n}
    (hi : Passes D v0 a0 vf af V A J (SyncGeneral.tStar D v0 a0 vf af V A J i)) :
    SyncGeneral.tSync D v0 a0 vf af V A J = SyncGeneral.tStar D v0 a0 vf af V A J i := by
  have least := sync_exists_isLeast (D := D) h
  exact le_antisymm (least.2 ((passes_iff h).mp hi)) ((tSync_isLeast_search h).1.2.1 i)

/-- **The search for a discrete duration:** the least cycle count `k` with `k δ` at least `tMin` that passes the
test is `⌈x / δ⌉` for `x` equal to `tMin` or one of the finitely many candidates. -/
theorem discrete_search [NeZero n] (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | Passes D v0 a0 vf af V A J ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k ∧
      ∃ x ∈ insert tMin (candidates D v0 a0 vf af V A J), k = ⌈x / δ⌉₊ := by
  obtain ⟨k, hk, x, hx, e⟩ := MinDuration.jerk_discrete (D := D) h h0 hδ
  refine ⟨k, ?_, x, hx.imp_right fun ⟨i, hi⟩ => mem_iUnion.mpr ⟨i, hi⟩, e⟩
  have same : {k : ℕ | Passes D v0 a0 vf af V A J ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} =
      {k : ℕ | (k : ℝ) * δ ∈ SyncGeneral.Common D v0 a0 vf af V A J ∧ tMin ≤ (k : ℝ) * δ} := by
    ext k
    exact and_congr_left fun _ => passes_iff h
  rw [same]
  exact hk

end

/-! ### The order of the axes does not matter (guarantee 6) -/

/-- **Permuting the axes leaves the common durations unchanged.** -/
theorem common_perm (D v0 a0 vf af V A J : Fin n → ℝ) (e : Equiv.Perm (Fin n)) :
    SyncGeneral.Common (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) (V ∘ e) (A ∘ e) (J ∘ e) =
      SyncGeneral.Common D v0 a0 vf af V A J :=
  e.surjective.iInter_comp (SyncGeneral.Feasible D v0 a0 vf af V A J)

/-- **Permuting the axes leaves the common duration unchanged,** and each axis keeps its own motion: the
explicit motion of an axis depends on that axis and the duration only. -/
theorem tSync_perm (D v0 a0 vf af V A J : Fin n → ℝ) (e : Equiv.Perm (Fin n)) :
    SyncGeneral.tSync (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) (V ∘ e) (A ∘ e) (J ∘ e) =
      SyncGeneral.tSync D v0 a0 vf af V A J := by
  unfold SyncGeneral.tSync
  rw [common_perm]

end Trajectories.SyncSearch
