/-
Stopping `n` axes by a common deadline (ROADMAP: braking, many axes).
Each axis holds at rest once it has stopped.
-/
import Trajectories.Brake

namespace Trajectories.Brake

open MeasureTheory intervalIntegral Set

variable {v0 a0 vMax aMax j T T' : ℝ} {a : ℝ → ℝ}

/-- A stop can be held: staying at rest after `T` keeps it a stop, up to any later time. -/
theorem Stops.extend (hj : 0 ≤ j) (h : Stops v0 a0 vMax aMax j T a) (hT : T ≤ T') :
    Stops v0 a0 vMax aMax j T' (fun t => if t ≤ T then a t else 0) := by
  obtain ⟨hT0, h0, hend, hbound, hlip, hvel, harea⟩ := h
  let b (t : ℝ) := if t ≤ T then a t else 0
  change Stops v0 a0 vMax aMax j T' b
  have b_left {t : ℝ} (ht : t ≤ T) : b t = a t := ite_eq_left ht
  have b_right {t : ℝ} (ht : T ≤ t) : b t = 0 := by
    rcases ht.eq_or_lt with rfl | ht
    · rw [b_left le_rfl, hend]
    · exact ite_eq_right (not_le.mpr ht)
  have lip_ordered {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) :
      |b s - b r| ≤ j * |s - r| := by
    by_cases hs : s ≤ T
    · rw [b_left hs, b_left (hrs.trans hs)]
      exact hlip r ⟨hr, hrs.trans hs⟩ s ⟨hr.trans hrs, hs⟩
    have hTs : T ≤ s := (not_le.mp hs).le
    rw [b_right hTs]
    by_cases hTr : T ≤ r
    · rw [b_right hTr, sub_self, abs_zero]
      exact mul_nonneg hj (abs_nonneg _)
    have hrT : r ≤ T := (not_le.mp hTr).le
    rw [b_left hrT, ← hend]
    calc
      |a T - a r| ≤ j * |T - r| := hlip r ⟨hr, hrT⟩ T ⟨hT0, le_rfl⟩
      _ ≤ j * |s - r| := by
        rw [abs_of_nonneg (sub_nonneg.mpr hrT), abs_of_nonneg (sub_nonneg.mpr hrs)]
        exact mul_le_mul_of_nonneg_left (sub_le_sub_right hTs r) hj
  have hblip (r : ℝ) (hr : r ∈ Icc 0 T') (s : ℝ) (hs : s ∈ Icc 0 T') :
      |b s - b r| ≤ j * |s - r| := by
    rcases le_total r s with hrs | hsr
    · exact lip_ordered hr.1 hrs
    · rw [abs_sub_comm (b s) (b r), abs_sub_comm s r]
      exact lip_ordered hs.1 hsr
  have hc : ContinuousOn b (Icc 0 T') := by
    have hl : LipschitzOnWith ⟨j, hj⟩ b (Icc 0 T') :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]
        exact hblip r hr s hs
    exact hl.continuousOn
  have hi {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T') :
      IntervalIntegrable b volume r s :=
    (hc.mono (by rw [uIcc_of_le hrs]; exact Icc_subset_Icc hr hs)).intervalIntegrable
  have integral_left {t : ℝ} (ht0 : 0 ≤ t) (htT : t ≤ T) :
      (∫ s in (0)..t, b s) = ∫ s in (0)..t, a s := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le ht0] at hs
    exact b_left (hs.2.trans htT)
  have velocity_right {t : ℝ} (ht : T ≤ t) (ht' : t ≤ T') :
      v0 + (∫ s in (0)..t, b s) = 0 := by
    have hrest : (∫ s in T..t, b s) = 0 := by
      calc
        _ = ∫ _ in T..t, (0 : ℝ) := by
          refine integral_congr fun s hs => ?_
          rw [uIcc_of_le ht] at hs
          exact b_right hs.1
        _ = 0 := by simp
    rw [← integral_add_adjacent_intervals (hi le_rfl hT0 hT) (hi hT0 ht ht'),
      integral_left hT0 le_rfl, hrest, add_zero, harea]
  refine ⟨hT0.trans hT, (b_left hT0).trans h0, b_right hT, ?_, hblip, ?_,
    velocity_right hT le_rfl⟩
  · intro t ht
    by_cases htT : t ≤ T
    · rw [b_left htT]
      exact hbound t ⟨ht.1, htT⟩
    · rw [b_right (not_le.mp htT).le]
      simpa only [hend] using hbound T ⟨hT0, le_rfl⟩
  · intro t ht
    by_cases htT : t ≤ T
    · rw [integral_left ht.1 htT]
      exact hvel t ⟨ht.1, htT⟩
    · rw [velocity_right (not_le.mp htT).le ht.2]
      simpa only [harea] using hvel T ⟨hT0, le_rfl⟩

end Trajectories.Brake

namespace Trajectories.BrakeN

variable {n : ℕ}

/-- **All axes stop together.** From states within the limits, every axis comes to rest within its limits, and all
are at rest by the largest of their bounds. -/
theorem all_stop [NeZero n] (v0 a0 vMax aMax j : Fin n → ℝ) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i)
    (hj : ∀ i, 0 < j i) (hv0 : ∀ i, |v0 i| ≤ vMax i) (ha0 : ∀ i, |a0 i| ≤ aMax i)
    (hstate : ∀ i, |v0 i + a0 i * |a0 i| / (2 * j i)| ≤ vMax i) :
    ∃ a : Fin n → ℝ → ℝ, ∀ i, Brake.Stops (v0 i) (a0 i) (vMax i) (aMax i) (j i)
      (Finset.univ.sup' Finset.univ_nonempty fun k => vMax k / aMax k + 2 * aMax k / j k) (a i) := by
  have hstop (i : Fin n) := Brake.exists_stop (hv i) (ha i) (hj i) (hv0 i) (ha0 i) (hstate i)
  choose T a hstops hbound using hstop
  refine ⟨fun i t => if t ≤ T i then a i t else 0, fun i => (hstops i).extend (hj i).le ?_⟩
  exact (hbound i).trans
    (Finset.le_sup' (fun k => vMax k / aMax k + 2 * aMax k / j k) (Finset.mem_univ i))

end Trajectories.BrakeN
