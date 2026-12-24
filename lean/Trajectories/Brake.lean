/-
Braking one axis within velocity, acceleration, and jerk limits (ROADMAP: braking).

First ramp the initial acceleration to zero. Then use a signed S-curve to bring
the remaining velocity to zero. The ramp takes the velocity straight from `v0` to
`v0 + a0 * |a0| / (2 * j)`, so it stays within the limit when both ends do, and the
S-curve only decreases the remaining speed. No stop exists from any other state.
The least stopping time is attained by one of the acceleration envelopes.
-/
import Trajectories.Jerk1D

namespace Trajectories.Brake

open MeasureTheory intervalIntegral Set

/-- A stop over `[0, T]` with bounded velocity and acceleration and a Lipschitz bound on acceleration. -/
def Stops (v0 a0 vMax aMax j T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = a0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r|) ∧
    (∀ t ∈ Icc 0 T, |v0 + ∫ s in (0)..t, a s| ≤ vMax) ∧ v0 + ∫ s in (0)..T, a s = 0

variable {v0 a0 vMax aMax j T : ℝ} {a : ℝ → ℝ}

/-- Every state within the limits, from which removing the acceleration leads to a velocity within the
limit, admits a stop within `vMax / aMax + 2 * aMax / j`. -/
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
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
  let v1 := v0 + σ * area t1
  have hv1 : |v1| ≤ vMax := by
    have hsq : σ * a0 ^ 2 = a0 * |a0| := by rw [← sq_abs, sq, ← mul_assoc, hσa]
    have hv1eq : v1 = v0 + a0 * |a0| / (2 * j) := by
      change v0 + σ * area t1 = _
      rw [harea_end, ← mul_div_assoc, hsq]
    rwa [hv1eq]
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
      -- The velocity is between its values at the two ends of the ramp.
      obtain ⟨hlo0, hhi0⟩ := abs_le.mp hv0
      obtain ⟨hlo1, hhi1⟩ := abs_le.mp hv1
      change -vMax ≤ v0 + σ * area t1 at hlo1
      change v0 + σ * area t1 ≤ vMax at hhi1
      by_cases hs : 0 ≤ a0
      · simp only [σ, ite_eq_left hs, one_mul] at hlo1 hhi1 ⊢
        exact abs_le.mpr ⟨by linarith, by linarith⟩
      · simp only [σ, ite_eq_right hs, neg_one_mul] at hlo1 hhi1 ⊢
        exact abs_le.mpr ⟨by linarith, by linarith⟩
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

/-! ### The time-optimal stop -/

/-- The upper envelope for the acceleration of a stop. -/
noncomputable def G (a0 aMax j T s : ℝ) : ℝ :=
  min aMax (min (a0 + j * s) (j * (T - s)))

/-- The lower envelope for the acceleration of a stop. -/
noncomputable def H (a0 aMax j T s : ℝ) : ℝ :=
  max (-aMax) (max (a0 - j * s) (-(j * (T - s))))

/-- The durations the envelopes allow. -/
def Allowed (v0 a0 aMax j T : ℝ) : Prop :=
  |a0| / j ≤ T ∧ (∫ s in (0)..T, H a0 aMax j T s) ≤ -v0 ∧
    -v0 ≤ ∫ s in (0)..T, G a0 aMax j T s

private theorem continuous_G : Continuous fun p : ℝ × ℝ => G a0 aMax j p.1 p.2 := by
  unfold G
  fun_prop

private theorem continuous_H : Continuous fun p : ℝ × ℝ => H a0 aMax j p.1 p.2 := by
  unfold H
  fun_prop

/-- Every stop's duration is allowed. -/
theorem Stops.allowed (hj : 0 < j) (h : Stops v0 a0 vMax aMax j T a) :
    Allowed v0 a0 aMax j T := by
  obtain ⟨hT, h0, hend, hbound, hlip, -, harea⟩ := h
  have zero_mem : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, hT⟩
  have end_mem : T ∈ Icc 0 T := ⟨hT, le_rfl⟩
  have hduration := hlip 0 zero_mem T end_mem
  rw [h0, hend, zero_sub, abs_neg, sub_zero, abs_of_nonneg hT] at hduration
  have hbetween (s : ℝ) (hs : s ∈ Icc 0 T) :
      H a0 aMax j T s ≤ a s ∧ a s ≤ G a0 aMax j T s := by
    have hstart := hlip 0 zero_mem s hs
    have hfinish := hlip T end_mem s hs
    rw [h0, sub_zero, abs_of_nonneg hs.1, abs_le] at hstart
    rw [hend, sub_zero, abs_sub_comm s T, abs_of_nonneg (sub_nonneg.mpr hs.2), abs_le] at hfinish
    obtain ⟨hlo, hhi⟩ := abs_le.mp (hbound s hs)
    exact ⟨max_le hlo (max_le (by linarith [hstart.1]) hfinish.1),
      le_min hhi (le_min (by linarith [hstart.2]) hfinish.2)⟩
  have hc : ContinuousOn a (Icc 0 T) := by
    have hl : LipschitzOnWith ⟨j, hj.le⟩ a (Icc 0 T) :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]
        exact hlip r hr s hs
    exact hl.continuousOn
  have hi : IntervalIntegrable a volume 0 T := by
    rw [← uIcc_of_le hT] at hc
    exact hc.intervalIntegrable
  have htotal : (∫ s in (0)..T, a s) = -v0 := by linarith
  refine ⟨(div_le_iff₀ hj).2 (by simpa only [mul_comm] using hduration), ?_, ?_⟩ <;>
    rw [← htotal]
  · exact integral_mono_on hT
      ((continuous_H.comp (continuous_const.prodMk continuous_id)).intervalIntegrable 0 T)
      hi (fun s hs => (hbetween s hs).1)
  · exact integral_mono_on hT hi
      ((continuous_G.comp (continuous_const.prodMk continuous_id)).intervalIntegrable 0 T)
      (fun s hs => (hbetween s hs).2)

private theorem continuous_integral_H :
    Continuous fun T : ℝ => ∫ s in (0)..T, H a0 aMax j T s :=
  continuous_parametric_intervalIntegral_of_continuous continuous_H continuous_id

private theorem continuous_integral_G :
    Continuous fun T : ℝ => ∫ s in (0)..T, G a0 aMax j T s :=
  continuous_parametric_intervalIntegral_of_continuous continuous_G continuous_id

private theorem isClosed_allowed : IsClosed {T : ℝ | Allowed v0 a0 aMax j T} := by
  change IsClosed (Ici (|a0| / j) ∩
    ({T | (∫ s in (0)..T, H a0 aMax j T s) ≤ -v0} ∩
      {T | -v0 ≤ ∫ s in (0)..T, G a0 aMax j T s}))
  exact isClosed_Ici.inter ((isClosed_le continuous_integral_H continuous_const).inter
    (isClosed_le continuous_const continuous_integral_G))

private theorem envelopes_eq_of_min_duration (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (hT : T = |a0| / j) {s : ℝ} (hs : s ∈ Icc 0 T) :
    H a0 aMax j T s = G a0 aMax j T s := by
  have hjT : j * T = |a0| := by rw [hT, mul_div_cancel₀ _ hj.ne']
  have hjs := mul_nonneg hj.le hs.1
  have hjTs := mul_nonneg hj.le (sub_nonneg.mpr hs.2)
  rcases le_total 0 a0 with hsign | hsign
  · rw [abs_of_nonneg hsign] at hjT ha0
    have heq : a0 - j * s = j * (T - s) := by linarith only [hjT]
    rw [H, G, heq, max_eq_left (show -(j * (T - s)) ≤ j * (T - s) by linarith),
      max_eq_right (show -aMax ≤ j * (T - s) by linarith),
      min_eq_right (show j * (T - s) ≤ a0 + j * s by linarith),
      min_eq_right (show j * (T - s) ≤ aMax by linarith)]
  · rw [abs_of_nonpos hsign] at hjT ha0
    have heq : a0 + j * s = -(j * (T - s)) := by linarith only [hjT]
    rw [H, G, heq, max_eq_right (show a0 - j * s ≤ -(j * (T - s)) by linarith),
      max_eq_right (show -aMax ≤ -(j * (T - s)) by linarith),
      min_eq_left (show -(j * (T - s)) ≤ j * (T - s) by linarith),
      min_eq_right (show -(j * (T - s)) ≤ aMax by linarith)]

private theorem eq_of_isLeast_allowed (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (h : IsLeast {T | Allowed v0 a0 aMax j T} T) :
    (∫ s in (0)..T, H a0 aMax j T s) = -v0 ∨
      -v0 = ∫ s in (0)..T, G a0 aMax j T s := by
  obtain ⟨hduration, hlo, hhi⟩ := h.1
  rcases hduration.eq_or_lt with heq | hlt
  · have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) hj.le).trans hduration
    have hint : (∫ s in (0)..T, H a0 aMax j T s) = ∫ s in (0)..T, G a0 aMax j T s := by
      apply integral_congr
      rw [uIcc_of_le hT]
      exact fun _ hs => envelopes_eq_of_min_duration hj ha0 heq.symm hs
    exact Or.inl (hlo.antisymm (hhi.trans_eq hint.symm))
  · rcases hlo.eq_or_lt with hlo | hlo
    · exact Or.inl hlo
    rcases hhi.eq_or_lt with hhi | hhi
    · exact Or.inr hhi
    exfalso
    let S := Ioi (|a0| / j) ∩
      ({t | (∫ s in (0)..t, H a0 aMax j t s) < -v0} ∩
        {t | -v0 < ∫ s in (0)..t, G a0 aMax j t s})
    have hopen : IsOpen S := isOpen_Ioi.inter
      ((isOpen_lt continuous_integral_H continuous_const).inter
        (isOpen_lt continuous_const continuous_integral_G))
    obtain ⟨ε, hε, hball⟩ := Metric.isOpen_iff.mp hopen T ⟨hlt, hlo, hhi⟩
    have hmem : T - ε / 2 ∈ S := hball (by
      rw [Metric.mem_ball, Real.dist_eq, show T - ε / 2 - T = -(ε / 2) by ring,
        abs_neg, abs_of_nonneg (by positivity)]
      linarith)
    exact (not_le_of_gt (show T - ε / 2 < T by linarith))
      (h.2 (show Allowed v0 a0 aMax j (T - ε / 2) from ⟨hmem.1.le, hmem.2.1.le, hmem.2.2.le⟩))

private theorem stops_H (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax)
    (hduration : |a0| / j ≤ T) (harea : (∫ s in (0)..T, H a0 aMax j T s) = -v0) :
    Stops v0 a0 vMax aMax j T (H a0 aMax j T) := by
  have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) hj.le).trans hduration
  have haT : |a0| ≤ j * T := by simpa only [mul_comm] using (div_le_iff₀ hj).1 hduration
  have h0 : H a0 aMax j T 0 = a0 := by
    rw [H, mul_zero, sub_zero, sub_zero, max_eq_left (abs_le.mp haT).1,
      max_eq_right (abs_le.mp ha0).1]
  have hend : H a0 aMax j T T = 0 := by
    rw [H, sub_self, mul_zero, neg_zero, max_eq_right (sub_nonpos.mpr (abs_le.mp haT).2),
      max_eq_right (neg_nonpos.mpr ha.le)]
  have hlip (r s : ℝ) : |H a0 aMax j T s - H a0 aMax j T r| ≤ j * |s - r| := by
    unfold H
    refine (abs_max_sub_max_le_max _ _ _ _).trans (max_le ?_ ?_)
    · simp [mul_nonneg hj.le (abs_nonneg (s - r))]
    refine (abs_max_sub_max_le_max _ _ _ _).trans (max_le ?_ ?_)
    · rw [show (a0 - j * s) - (a0 - j * r) = -(j * (s - r)) by ring,
        abs_neg, abs_mul, abs_of_pos hj]
    · rw [show -(j * (T - s)) - -(j * (T - r)) = j * (s - r) by ring, abs_mul,
        abs_of_pos hj]
  have hc : Continuous (H a0 aMax j T) :=
    continuous_H.comp (continuous_const.prodMk continuous_id)
  let t0 := max a0 0 / j
  have ht0 : 0 ≤ t0 := div_nonneg (le_max_right _ _) hj.le
  have ht0T : t0 ≤ T :=
    (div_le_div_of_nonneg_right (max_le (le_abs_self _) (abs_nonneg _)) hj.le).trans hduration
  have hjt0 : j * t0 = max a0 0 := mul_div_cancel₀ _ hj.ne'
  -- The lower envelope follows the initial ramp while it is positive.
  have hfirst (hpos : 0 ≤ a0) (s : ℝ) (hs : s ∈ Icc 0 t0) :
      H a0 aMax j T s = j * (t0 - s) := by
    have hlinear : a0 - j * s = j * (t0 - s) := by
      rw [max_eq_left hpos] at hjt0
      linarith only [hjt0]
    have hnonneg : 0 ≤ j * (t0 - s) := mul_nonneg hj.le (sub_nonneg.mpr hs.2)
    have htail : 0 ≤ j * (T - s) := mul_nonneg hj.le (sub_nonneg.mpr (hs.2.trans ht0T))
    rw [H, hlinear, max_eq_left (show -(j * (T - s)) ≤ j * (t0 - s) by linarith),
      max_eq_right (show -aMax ≤ j * (t0 - s) by linarith)]
  have hsecond (s : ℝ) (hs : s ∈ Icc t0 T) : H a0 aMax j T s ≤ 0 := by
    have h := mul_le_mul_of_nonneg_left hs.1 hj.le
    rw [hjt0] at h
    exact max_le (by linarith) (max_le (sub_nonpos.mpr ((le_max_left _ _).trans h))
      (neg_nonpos.mpr (mul_nonneg hj.le (sub_nonneg.mpr hs.2))))
  let v (t : ℝ) := v0 + ∫ s in (0)..t, H a0 aMax j T s
  have hdiff (r s : ℝ) : v s = v r + ∫ x in r..s, H a0 aMax j T x := by
    dsimp [v]
    rw [add_assoc, integral_add_adjacent_intervals (hc.intervalIntegrable 0 r) (hc.intervalIntegrable r s)]
  have hvzero : v 0 = v0 := by simp [v]
  have hvend : v T = 0 := by simp [v, harea]
  have hmono : MonotoneOn v (Icc 0 t0) := by
    intro r hr s hs hrs
    by_cases hpos : 0 ≤ a0
    · rw [hdiff r s]
      apply le_add_of_nonneg_right
      exact integral_nonneg hrs (fun x hx => by
        rw [hfirst hpos x ⟨hr.1.trans hx.1, hx.2.trans hs.2⟩]
        exact mul_nonneg hj.le (sub_nonneg.mpr (hx.2.trans hs.2)))
    · have ht : t0 = 0 := by simp [t0, max_eq_right (le_of_not_ge hpos)]
      have hsr : s ≤ r := (hs.2.trans_eq ht).trans hr.1
      exact le_of_eq (congrArg v (hrs.antisymm hsr))
  have hanti : AntitoneOn v (Icc t0 T) := by
    intro r hr s hs hrs
    have hnonpos : (∫ x in r..s, H a0 aMax j T x) ≤ 0 := by
      simpa only [intervalIntegral.integral_zero] using integral_mono_on hrs (hc.intervalIntegrable r s)
        (continuous_const.intervalIntegrable r s : IntervalIntegrable (fun _ : ℝ => (0 : ℝ)) volume r s)
        (fun x hx => hsecond x ⟨hr.1.trans hx.1, hx.2.trans hs.2⟩)
    rw [hdiff r s]
    exact add_le_of_nonpos_right hnonpos
  have hpeak : v t0 ≤ vMax := by
    by_cases hpos : 0 ≤ a0
    · have harea0 : (∫ s in (0)..t0, H a0 aMax j T s) = a0 ^ 2 / (2 * j) := by
        calc
          (∫ s in (0)..t0, H a0 aMax j T s) = ∫ s in (0)..t0, j * (t0 - s) := by
            apply integral_congr
            rw [uIcc_of_le ht0]
            exact hfirst hpos
          _ = a0 ^ 2 / (2 * j) := by
            rw [Position1D.integral_mul_sub, sub_zero, sub_self]
            simp only [zero_pow (by decide : 2 ≠ 0), sub_zero, t0, max_eq_left hpos]
            field_simp [hj.ne']
      dsimp [v]
      rw [harea0, sq]
      simpa only [abs_of_nonneg hpos] using (abs_le.mp hstate).2
    · have ht : t0 = 0 := by simp [t0, max_eq_right (le_of_not_ge hpos)]
      rw [ht, hvzero]
      exact (abs_le.mp hv0).2
  refine ⟨hT, h0, hend, ?_, fun r _ s _ => hlip r s, ?_, hvend⟩
  · intro s hs
    apply abs_le.mpr
    refine ⟨le_max_left _ _, max_le (by linarith) (max_le ?_ ?_)⟩
    · linarith [(abs_le.mp ha0).2, mul_nonneg hj.le hs.1]
    · linarith [mul_nonneg hj.le (sub_nonneg.mpr hs.2)]
  · intro t ht
    apply abs_le.mpr
    rcases le_total t t0 with htfirst | htsecond
    · have hlo := hmono ⟨le_rfl, ht0⟩ ⟨ht.1, htfirst⟩ ht.1
      rw [hvzero] at hlo
      exact ⟨(abs_le.mp hv0).1.trans hlo, (hmono ⟨ht.1, htfirst⟩ ⟨ht0, le_rfl⟩ htfirst).trans hpeak⟩
    · have hlo := hanti ⟨htsecond, ht.2⟩ ⟨ht0T, le_rfl⟩ ht.2
      rw [hvend] at hlo
      have hv : 0 ≤ vMax := (abs_nonneg v0).trans hv0
      exact ⟨(neg_nonpos.mpr hv).trans hlo,
        (hanti ⟨le_rfl, ht0T⟩ ⟨htsecond, ht.2⟩ htsecond).trans hpeak⟩

private theorem Stops.neg (h : Stops v0 a0 vMax aMax j T a) :
    Stops (-v0) (-a0) vMax aMax j T (fun s => -a s) := by
  obtain ⟨hT, h0, hend, hbound, hlip, hvel, harea⟩ := h
  refine ⟨hT, by simp only [h0], by simp only [hend, neg_zero], ?_, ?_, ?_, ?_⟩
  · simpa only [abs_neg] using hbound
  · simpa only [neg_sub_neg, abs_sub_comm] using hlip
  · simpa only [intervalIntegral.integral_neg, ← neg_add, abs_neg] using hvel
  · simp only [intervalIntegral.integral_neg, ← neg_add, harea, neg_zero]

private theorem G_eq_neg_H : G a0 aMax j T = fun s => -H (-a0) aMax j T s := by
  funext s
  simp only [G, H, ← min_neg_neg, neg_neg, neg_sub, sub_neg_eq_add, add_comm]

/-- **The optimal stop.** Under the hypotheses of `exists_stop`, the least stopping time
exists and is the least allowed duration. -/
theorem optimal_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ Topt, IsLeast {T | ∃ a, Stops v0 a0 vMax aMax j T a} Topt ∧
      IsLeast {T | Allowed v0 a0 aMax j T} Topt := by
  obtain ⟨T, a, hstop, -⟩ := exists_stop hv ha hj hv0 ha0 hstate
  let S := {T | Allowed v0 a0 aMax j T}
  have hne : S.Nonempty := ⟨T, hstop.allowed hj⟩
  have hbdd : BddBelow S := ⟨|a0| / j, fun _ (ht : Allowed v0 a0 aMax j _) => ht.1⟩
  have hleast : IsLeast S (sInf S) := isClosed_allowed.isLeast_csInf hne hbdd
  refine ⟨sInf S, ⟨?_, ?_⟩, hleast⟩
  · have hduration : |a0| / j ≤ sInf S := hleast.1.1
    rcases eq_of_isLeast_allowed hj ha0 hleast with hH | hG
    · exact ⟨_, stops_H ha hj hv0 ha0 hstate hduration hH⟩
    · have harea : (∫ s in (0)..sInf S, H (-a0) aMax j (sInf S) s) = -(-v0) := by
        rw [G_eq_neg_H, intervalIntegral.integral_neg] at hG
        linarith
      have hmirror := stops_H ha hj (by simpa only [abs_neg] using hv0)
        (by simpa only [abs_neg] using ha0)
        (by rwa [abs_neg, neg_mul, neg_div, ← neg_add, abs_neg])
        (by simpa only [abs_neg] using hduration) harea
      exact ⟨G a0 aMax j (sInf S), by
        simpa only [G_eq_neg_H, neg_neg] using hmirror.neg⟩
  · rintro t ⟨b, hb⟩
    exact hleast.2 (hb.allowed hj)

/-- While the initial acceleration is removed, the velocity gains at least `a0 ^ 2 / (2 * j)`. -/
private theorem Stops.settled_le (hj : 0 < j) (hpos : 0 ≤ a0) (h : Stops v0 a0 vMax aMax j T a) :
    v0 + a0 * |a0| / (2 * j) ≤ vMax := by
  obtain ⟨hT, h0, hend, -, hlip, hvel, -⟩ := h
  have zero_mem : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, hT⟩
  have hduration := hlip 0 zero_mem T ⟨hT, le_rfl⟩
  rw [h0, hend, zero_sub, abs_neg, sub_zero, abs_of_nonneg hT, abs_of_nonneg hpos] at hduration
  let t0 := a0 / j
  have ht0 : 0 ≤ t0 := div_nonneg hpos hj.le
  have hjt0 : j * t0 = a0 := mul_div_cancel₀ _ hj.ne'
  have ht0T : t0 ≤ T := (div_le_iff₀ hj).2 (by simpa only [mul_comm] using hduration)
  have hc : ContinuousOn a (Icc 0 T) := by
    have hl : LipschitzOnWith ⟨j, hj.le⟩ a (Icc 0 T) :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]
        exact hlip r hr s hs
    exact hl.continuousOn
  have hi : IntervalIntegrable a volume 0 t0 :=
    (hc.mono (by rw [uIcc_of_le ht0]; exact Icc_subset_Icc le_rfl ht0T)).intervalIntegrable
  have hramp : IntervalIntegrable (fun s => j * (t0 - s)) volume 0 t0 :=
    (by fun_prop : Continuous fun s : ℝ => j * (t0 - s)).intervalIntegrable 0 t0
  have hle : (∫ s in (0)..t0, j * (t0 - s)) ≤ ∫ s in (0)..t0, a s := by
    refine integral_mono_on ht0 hramp hi fun s hs => ?_
    have hstart := hlip 0 zero_mem s ⟨hs.1, hs.2.trans ht0T⟩
    rw [h0, sub_zero, abs_of_nonneg hs.1, abs_le] at hstart
    linarith [hstart.1]
  have harea : (∫ s in (0)..t0, j * (t0 - s)) = a0 * |a0| / (2 * j) := by
    rw [Position1D.integral_mul_sub, sub_zero, sub_self, abs_of_nonneg hpos]
    simp only [zero_pow (by decide : 2 ≠ 0), sub_zero, t0]
    field_simp [hj.ne']
  linarith [(abs_le.mp (hvel t0 ⟨ht0, ht0T⟩)).2]

/-- **The condition is exact.** A stop exists from a state just when the state is within the limits and
removing its acceleration at full jerk leads to a velocity within the limit. -/
theorem exists_stop_iff (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) :
    (∃ T a, Stops v0 a0 vMax aMax j T a) ↔
      |v0| ≤ vMax ∧ |a0| ≤ aMax ∧ |v0 + a0 * |a0| / (2 * j)| ≤ vMax := by
  constructor
  · rintro ⟨T, a, h⟩
    have zero_mem : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, h.1⟩
    have hv0 : |v0| ≤ vMax := by
      simpa only [intervalIntegral.integral_same, add_zero] using h.2.2.2.2.2.1 0 zero_mem
    have ha0 : |a0| ≤ aMax := by simpa only [h.2.1] using h.2.2.2.1 0 zero_mem
    refine ⟨hv0, ha0, ?_⟩
    rcases le_total 0 a0 with hs | hs
    · have hgain : 0 ≤ a0 * |a0| / (2 * j) := by positivity
      exact abs_le.mpr ⟨by linarith [(abs_le.mp hv0).1], h.settled_le hj hs⟩
    · have hmirror := h.neg.settled_le hj (neg_nonneg.mpr hs)
      rw [abs_neg, neg_mul, neg_div] at hmirror
      have hgain : 0 ≤ -a0 * |a0| / (2 * j) :=
        div_nonneg (mul_nonneg (neg_nonneg.mpr hs) (abs_nonneg _)) (by positivity)
      rw [neg_mul, neg_div] at hgain
      exact abs_le.mpr ⟨by linarith, by linarith [(abs_le.mp hv0).2]⟩
  · rintro ⟨hv0, ha0, hstate⟩
    obtain ⟨T, a, h, -⟩ := exists_stop hv ha hj hv0 ha0 hstate
    exact ⟨T, a, h⟩

end Trajectories.Brake
