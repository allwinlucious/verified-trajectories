/-
Braking one axis within velocity, acceleration, and jerk limits (ROADMAP 3.1/3.2).

First ramp the initial acceleration to zero. Then use a signed S-curve to bring
the remaining velocity to zero. The initial state condition bounds the velocity
excursion during the ramp, and the S-curve only decreases the remaining speed.
-/
import Trajectories.Jerk1D

namespace Trajectories.Brake

open MeasureTheory intervalIntegral Set

/-- A stop over `[0, T]` with bounded velocity and acceleration and a Lipschitz bound on acceleration. -/
def Stops (v0 a0 vMax aMax j T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = a0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r|) ∧
    (∀ t ∈ Icc 0 T, |v0 + ∫ s in (0)..t, a s| ≤ vMax) ∧ v0 + ∫ s in (0)..T, a s = 0

variable {v0 a0 vMax aMax j : ℝ}

/-- Every state satisfying the initial limits and velocity headroom condition admits a stop
within `vMax / aMax + 2 * aMax / j`. -/
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : a0 ^ 2 ≤ 2 * j * (vMax - |v0|)) :
    ∃ T a, Stops v0 a0 vMax aMax j T a ∧ T ≤ vMax / aMax + 2 * aMax / j := by
  let t1 := |a0| / j
  let σ : ℝ := if 0 ≤ a0 then 1 else -1
  have ht1 : 0 ≤ t1 := div_nonneg (abs_nonneg _) hj.le
  have hjt1 : j * t1 = |a0| := mul_div_cancel₀ _ hj.ne'
  have hσ : |σ| = 1 := by
    by_cases h : 0 ≤ a0 <;> simp [σ, h]
  have hσa : σ * |a0| = a0 := by
    by_cases h : 0 ≤ a0
    · simp [σ, h, abs_of_nonneg h]
    · simp [σ, h, abs_of_neg (not_le.mp h)]
  let ramp (t : ℝ) := σ * (j * (t1 - t))
  -- The unsigned velocity change accumulated by the ramp.
  let area (t : ℝ) := j * ((t1 ^ 2 - (t1 - t) ^ 2) / 2)
  have hramp_end : ramp t1 = 0 := by simp [ramp]
  have harea_end : area t1 = a0 ^ 2 / (2 * j) := by
    simp only [area, sub_self, zero_pow (by decide : 2 ≠ 0), sub_zero, t1, div_pow, sq_abs]
    field_simp [hj.ne']
  have hheadroom : |v0| + area t1 ≤ vMax := by
    have harea : a0 ^ 2 / (2 * j) ≤ vMax - |v0| :=
      (div_le_iff₀ (by positivity)).2 (by simpa [mul_comm] using hstate)
    linarith [harea_end]
  let v1 := v0 + σ * area t1
  have hv1 : |v1| ≤ vMax := by
    have hnonneg : 0 ≤ area t1 := by rw [harea_end]; positivity
    calc
      |v1| ≤ |v0| + |σ * area t1| := abs_add_le _ _
      _ = |v0| + area t1 := by rw [abs_mul, hσ, abs_of_nonneg hnonneg, one_mul]
      _ ≤ vMax := hheadroom
  let dv := |v1|
  let T2 := Position1D.tStar dv aMax j
  let P := Position1D.profile aMax j T2
  have hP : Position1D.Moves dv aMax j T2 P := Position1D.moves_profile (abs_nonneg _) ha hj
  obtain ⟨hT2, hP0, hPend, hPbound, hPlip, hParea⟩ := hP
  have hPnonneg (u : ℝ) (hu : u ∈ Icc 0 T2) : 0 ≤ P u := by
    exact le_min ha.le (le_min (mul_nonneg hj.le hu.1) (mul_nonneg hj.le (sub_nonneg.mpr hu.2)))
  let s2 : ℝ := if 0 ≤ v1 then -1 else 1
  have hs2 : |s2| = 1 := by
    by_cases h : 0 ≤ v1 <;> simp [s2, h]
  have hs2v : s2 * dv = -v1 := by
    by_cases h : 0 ≤ v1
    · simp [s2, dv, h, abs_of_nonneg h]
    · simp [s2, dv, h, abs_of_neg (not_le.mp h)]
  let T := t1 + T2
  have ht1T : t1 ≤ T := le_add_of_nonneg_right hT2
  have hT : 0 ≤ T := ht1.trans ht1T
  have hshift : T - t1 = T2 := by dsimp [T]; ring
  let a (t : ℝ) := if t ≤ t1 then ramp t else s2 * P (t - t1)
  have a_left (t : ℝ) (ht : t ≤ t1) : a t = ramp t := ite_eq_left ht
  -- Both formulas apply at the join since both give zero acceleration there.
  have a_right (t : ℝ) (ht : t1 ≤ t) : a t = s2 * P (t - t1) := by
    rcases ht.eq_or_lt with rfl | ht
    · rw [a_left _ le_rfl, hramp_end, sub_self, hP0, mul_zero]
    · exact ite_eq_right (not_le.mpr ht)
  have shifted_mem (t : ℝ) (ht : t1 ≤ t) (htT : t ≤ T) : t - t1 ∈ Icc 0 T2 :=
    ⟨sub_nonneg.mpr ht, hshift ▸ sub_le_sub_right htT t1⟩
  have lip_left (r s : ℝ) (hr : r ≤ t1) (hs : s ≤ t1) :
      |a s - a r| = j * |s - r| := by
    rw [a_left _ hs, a_left _ hr, show ramp s - ramp r = σ * (j * (r - s)) by dsimp [ramp]; ring,
      abs_mul, hσ, one_mul, abs_mul, abs_of_pos hj, abs_sub_comm r s]
  have lip_right (r s : ℝ) (hr : t1 ≤ r) (hs : t1 ≤ s) (hrT : r ≤ T) (hsT : s ≤ T) :
      |a s - a r| ≤ j * |s - r| := by
    rw [a_right _ hs, a_right _ hr, ← mul_sub, abs_mul, hs2, one_mul,
      ← show (s - t1) - (r - t1) = s - r by ring]
    exact hPlip _ (shifted_mem r hr hrT) _ (shifted_mem s hs hsT)
  have lip_ordered (r s : ℝ) (hrs : r ≤ s) (hsT : s ≤ T) :
      |a s - a r| ≤ j * |s - r| := by
    by_cases hs : s ≤ t1
    · exact (lip_left _ _ (hrs.trans hs) hs).le
    by_cases hr : t1 ≤ r
    · exact lip_right _ _ hr (hr.trans hrs) (hrs.trans hsT) hsT
    have hrt : r ≤ t1 := (not_le.mp hr).le
    have hst : t1 ≤ s := (not_le.mp hs).le
    calc
      |a s - a r| ≤ |a s - a t1| + |a t1 - a r| := abs_sub_le _ _ _
      _ ≤ j * |s - t1| + j * |t1 - r| :=
        add_le_add (lip_right _ _ le_rfl hst ht1T hsT) (lip_left _ _ hrt le_rfl).le
      _ = j * |s - r| := by
        rw [abs_of_nonneg (sub_nonneg.mpr hst), abs_of_nonneg (sub_nonneg.mpr hrt),
          abs_of_nonneg (sub_nonneg.mpr hrs)]
        ring
  have hlip (r : ℝ) (hr : r ∈ Icc 0 T) (s : ℝ) (hs : s ∈ Icc 0 T) :
      |a s - a r| ≤ j * |s - r| := by
    rcases le_total r s with hrs | hsr
    · exact lip_ordered _ _ hrs hs.2
    · rw [abs_sub_comm (a s) (a r), abs_sub_comm s r]
      exact lip_ordered _ _ hsr hr.2
  have hc : ContinuousOn a (Icc 0 T) := by
    have h : LipschitzOnWith ⟨j, hj.le⟩ a (Icc 0 T) :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]
        exact hlip r hr s hs
    exact h.continuousOn
  have hi {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T) :
      IntervalIntegrable a volume r s :=
    (hc.mono (by rw [uIcc_of_le hrs]; exact Icc_subset_Icc hr hs)).intervalIntegrable
  have first_integral (t : ℝ) (ht : t ∈ Icc 0 t1) : ∫ s in (0)..t, a s = σ * area t := by
    calc
      (∫ s in (0)..t, a s) = ∫ s in (0)..t, ramp s := by
        refine integral_congr fun s hs => ?_
        rw [uIcc_of_le ht.1] at hs
        exact a_left _ (hs.2.trans ht.2)
      _ = σ * area t := by
        change (∫ s in (0)..t, σ * (j * (t1 - s))) = σ * area t
        rw [intervalIntegral.integral_const_mul, Position1D.integral_mul_sub, sub_zero]
  have second_velocity (t : ℝ) (ht : t1 ≤ t) (htT : t ≤ T) :
      v0 + (∫ s in (0)..t, a s) = v1 + s2 * (∫ s in (0)..(t - t1), P s) := by
    have hsecond : (∫ s in t1..t, a s) = ∫ s in t1..t, s2 * P (s - t1) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le ht] at hs
      exact a_right _ hs.1
    rw [← integral_add_adjacent_intervals (hi le_rfl ht1 ht1T) (hi ht1 ht htT),
      first_integral t1 ⟨ht1, le_rfl⟩, hsecond, intervalIntegral.integral_const_mul,
      intervalIntegral.integral_comp_sub_right P t1, sub_self, ← add_assoc]
  refine ⟨T, a, ⟨hT, ?_, ?_, ?_, hlip, ?_, ?_⟩, ?_⟩
  · rw [a_left _ ht1]
    simpa only [ramp, sub_zero, hjt1] using hσa
  · rw [a_right _ ht1T, hshift, hPend, mul_zero]
  · intro t ht
    by_cases h : t ≤ t1
    · rw [a_left _ h, show ramp t = σ * (j * (t1 - t)) from rfl, abs_mul, hσ, one_mul,
        abs_of_nonneg (mul_nonneg hj.le (sub_nonneg.mpr h))]
      calc
        j * (t1 - t) ≤ j * t1 := mul_le_mul_of_nonneg_left (by linarith [ht.1]) hj.le
        _ = |a0| := hjt1
        _ ≤ aMax := ha0
    · rw [a_right _ (not_le.mp h).le, abs_mul, hs2, one_mul]
      exact hPbound _ (shifted_mem t (not_le.mp h).le ht.2)
  · intro t ht
    by_cases h : t ≤ t1
    · have harea0 : 0 ≤ area t := by
        apply mul_nonneg hj.le
        have hprod := mul_nonneg ht.1 (show 0 ≤ 2 * t1 - t by linarith)
        nlinarith
      have harea_le : area t ≤ area t1 := by
        apply mul_le_mul_of_nonneg_left _ hj.le
        simp only [sub_self, zero_pow (by decide : 2 ≠ 0), sub_zero]
        linarith [sq_nonneg (t1 - t)]
      rw [first_integral t ⟨ht.1, h⟩]
      calc
        |v0 + σ * area t| ≤ |v0| + |σ * area t| := abs_add_le _ _
        _ = |v0| + area t := by rw [abs_mul, hσ, abs_of_nonneg harea0, one_mul]
        _ ≤ |v0| + area t1 := add_le_add le_rfl harea_le
        _ ≤ vMax := hheadroom
    · rw [second_velocity t (not_le.mp h).le ht.2]
      let u := t - t1
      have hu := shifted_mem t (not_le.mp h).le ht.2
      have hPc := Position1D.profile_continuous aMax j T2
      have integral_nonneg {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T2) :
          0 ≤ ∫ x in r..s, P x :=
        intervalIntegral.integral_nonneg hrs (fun x hx => hPnonneg x ⟨hr.trans hx.1, hx.2.trans hs⟩)
      have hW0 : 0 ≤ ∫ s in (0)..u, P s := integral_nonneg le_rfl hu.1 hu.2
      have hWle : (∫ s in (0)..u, P s) ≤ dv := by
        rw [← hParea, ← integral_add_adjacent_intervals
          (hPc.intervalIntegrable 0 u) (hPc.intervalIntegrable u T2)]
        exact le_add_of_nonneg_right (integral_nonneg hu.1 hu.2 le_rfl)
      change |v1 + s2 * (∫ s in (0)..u, P s)| ≤ vMax
      by_cases hv1sign : 0 ≤ v1
      · simp only [s2, ite_eq_left hv1sign, neg_one_mul]
        rw [show v1 + -(∫ s in (0)..u, P s) = v1 - (∫ s in (0)..u, P s) by ring,
          abs_of_nonneg (sub_nonneg.mpr (by simpa [dv, abs_of_nonneg hv1sign] using hWle))]
        exact (sub_le_self _ hW0).trans ((le_abs_self _).trans hv1)
      · have hv1neg := not_le.mp hv1sign
        simp only [s2, ite_eq_right hv1sign, one_mul]
        rw [abs_of_nonpos (by
          have : (∫ s in (0)..u, P s) ≤ -v1 := by simpa [dv, abs_of_neg hv1neg] using hWle
          linarith)]
        rw [abs_of_neg hv1neg] at hv1
        linarith
  · rw [second_velocity T ht1T le_rfl, hshift, hParea, hs2v, add_neg_cancel]
  · have ht1bound : t1 ≤ aMax / j := div_le_div_of_nonneg_right ha0 hj.le
    have hT2bound : T2 ≤ dv / aMax + aMax / j := by
      unfold T2 Position1D.tStar
      split_ifs
      · exact Position1D.two_sqrt_le_add_div (abs_nonneg _) ha hj
      · exact le_rfl
    have hdvbound : dv / aMax ≤ vMax / aMax := div_le_div_of_nonneg_right hv1 ha.le
    calc
      T ≤ aMax / j + (vMax / aMax + aMax / j) :=
        add_le_add ht1bound (hT2bound.trans (add_le_add hdvbound le_rfl))
      _ = vMax / aMax + 2 * aMax / j := by ring

end Trajectories.Brake
