/-
Time-optimal position control of one axis, rest to rest, under a velocity and an acceleration limit
(spec/position-1dof.md).

The axis covers a distance `D ≥ 0`, starting and ending at rest. A motion is its velocity `v` on `[0, T]`:
`v 0 = 0`, `v T = 0`, `|v| ≤ vMax`, and `v` changes no faster than `aMax`, i.e.
`|v s - v r| ≤ aMax * |s - r|`. For a velocity this is the same as `|acceleration| ≤ aMax` (almost
everywhere), without assuming a derivative exists. The distance covered is `∫ v`.

Main result, `fastest_isLeast`: `tStar` is the least `T` of any such motion. The fastest motion is the
trapezoid `min vMax (aMax * t) (aMax * (T - t))`: full acceleration, cruise at `vMax`, full braking; or a
triangle without the cruise when `D` is too short to reach `vMax`.
-/
import Mathlib

namespace Trajectories.Position1D

open MeasureTheory intervalIntegral Set

/-- The fastest rest-to-rest time over the distance `D`: a triangle if `vMax` is never reached,
else a trapezoid. -/
noncomputable def tStar (D vMax aMax : ℝ) : ℝ :=
  if D ≤ vMax ^ 2 / aMax then 2 * Real.sqrt (D / aMax) else D / vMax + vMax / aMax

/-- `v` is a rest-to-rest motion over `[0, T]` within the limits that covers the distance `D`. -/
def Moves (D vMax aMax T : ℝ) (v : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ v 0 = 0 ∧ v T = 0 ∧ (∀ s ∈ Icc 0 T, |v s| ≤ vMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |v s - v r| ≤ aMax * |s - r|) ∧ ∫ s in (0)..T, v s = D

/-- The trapezoid (or triangle) of duration `T`. -/
noncomputable def profile (vMax aMax T : ℝ) (t : ℝ) : ℝ :=
  min vMax (min (aMax * t) (aMax * (T - t)))

variable {D vMax aMax T : ℝ} {v : ℝ → ℝ}

/-! ### Integrals of the linear pieces -/

lemma integral_mul_id (c a b : ℝ) : ∫ x in a..b, c * x = c * ((b ^ 2 - a ^ 2) / 2) := by
  rw [intervalIntegral.integral_const_mul, integral_id]

lemma integral_mul_sub (c d a b : ℝ) :
    ∫ x in a..b, c * (d - x) = c * (((d - a) ^ 2 - (d - b) ^ 2) / 2) := by
  rw [intervalIntegral.integral_comp_sub_left (fun x => c * x) d, integral_mul_id]

lemma ii_mul (c a b : ℝ) : IntervalIntegrable (fun x => c * x) volume a b :=
  (continuous_const.mul continuous_id).intervalIntegrable _ _

lemma ii_mul_sub (c d a b : ℝ) : IntervalIntegrable (fun x => c * (d - x)) volume a b :=
  (continuous_const.mul (continuous_const.sub continuous_id)).intervalIntegrable _ _

/-! ### Every motion is slower -/

section LowerBound

variable (h : Moves D vMax aMax T v)
include h

lemma Moves.continuousOn (ha : 0 ≤ aMax) : ContinuousOn v (Icc 0 T) := by
  obtain ⟨-, -, -, -, hl, -⟩ := h
  have : LipschitzOnWith ⟨aMax, ha⟩ v (Icc 0 T) :=
    LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
      simp only [Real.dist_eq]
      exact hl r hr s hs
  exact this.continuousOn

lemma Moves.integrable (ha : 0 ≤ aMax) {a b : ℝ} (ha0 : 0 ≤ a) (hab : a ≤ b) (hbT : b ≤ T) :
    IntervalIntegrable v volume a b :=
  ((h.continuousOn ha).mono (by rw [uIcc_of_le hab]; exact Icc_subset_Icc ha0 hbT)).intervalIntegrable

/-- At every moment, the velocity is at most what the limits allow: `vMax`, what full acceleration
reaches since the start, and what full braking can still stop from by `T`. -/
lemma Moves.le_bounds {t : ℝ} (ht : t ∈ Icc 0 T) :
    v t ≤ vMax ∧ v t ≤ aMax * t ∧ v t ≤ aMax * (T - t) := by
  obtain ⟨hT, h0, hTe, hv, hl, -⟩ := h
  have h0m : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, hT⟩
  have hTm : T ∈ Icc 0 T := ⟨hT, le_rfl⟩
  refine ⟨(le_abs_self _).trans (hv t ht), ?_, ?_⟩
  · have := hl 0 h0m t ht
    rw [h0, sub_zero, sub_zero, abs_of_nonneg ht.1] at this
    exact (le_abs_self _).trans this
  · have := hl t ht T hTm
    rw [hTe, zero_sub, abs_neg, abs_of_nonneg (show 0 ≤ T - t by linarith [ht.2])] at this
    exact (le_abs_self _).trans this

/-- Whatever `T`, the distance is at most the triangle's: `aMax T² / 4`. -/
lemma Moves.le_triangle (ha : 0 < aMax) : D ≤ aMax * T ^ 2 / 4 := by
  have hT := h.1
  have hm : (0 : ℝ) ≤ T / 2 := by linarith
  have e := integral_add_adjacent_intervals (h.integrable ha.le le_rfl hm (by linarith))
    (h.integrable ha.le hm (by linarith) le_rfl)
  have h1 : ∫ s in (0)..T / 2, v s ≤ ∫ s in (0)..T / 2, aMax * s :=
    integral_mono_on hm (h.integrable ha.le le_rfl hm (by linarith)) (ii_mul _ _ _)
      fun s hs => (h.le_bounds ⟨hs.1, by linarith [hs.2]⟩).2.1
  have h2 : ∫ s in (T / 2)..T, v s ≤ ∫ s in (T / 2)..T, aMax * (T - s) :=
    integral_mono_on (by linarith) (h.integrable ha.le hm (by linarith) le_rfl) (ii_mul_sub _ _ _ _)
      fun s hs => (h.le_bounds ⟨by linarith [hs.1], hs.2⟩).2.2
  rw [integral_mul_id] at h1
  rw [integral_mul_sub] at h2
  rw [← h.2.2.2.2.2, ← e]
  nlinarith

/-- If `T ≥ 2 vMax / aMax`, the distance is at most the trapezoid's: `vMax T - vMax² / aMax`. -/
lemma Moves.le_trapezoid (hv : 0 < vMax) (ha : 0 < aMax) (hlong : 2 * (vMax / aMax) ≤ T) :
    D ≤ vMax * T - vMax ^ 2 / aMax := by
  set τ := vMax / aMax with hτ
  have hτ0 : 0 ≤ τ := div_nonneg hv.le ha.le
  have e1 := integral_add_adjacent_intervals (h.integrable ha.le le_rfl hτ0 (by linarith))
    (h.integrable ha.le hτ0 (by linarith) le_rfl)
  have e2 := integral_add_adjacent_intervals
    (h.integrable ha.le hτ0 (show τ ≤ T - τ by linarith) (show T - τ ≤ T by linarith))
    (h.integrable ha.le (show 0 ≤ T - τ by linarith) (show T - τ ≤ T by linarith) le_rfl)
  have h1 : ∫ s in (0)..τ, v s ≤ ∫ s in (0)..τ, aMax * s :=
    integral_mono_on hτ0 (h.integrable ha.le le_rfl hτ0 (by linarith)) (ii_mul _ _ _)
      fun s hs => (h.le_bounds ⟨hs.1, by linarith [hs.2]⟩).2.1
  have h2 : ∫ s in τ..(T - τ), v s ≤ ∫ _ in τ..(T - τ), vMax :=
    integral_mono_on (by linarith) (h.integrable ha.le hτ0 (by linarith) (by linarith))
      intervalIntegrable_const fun s hs => (h.le_bounds ⟨by linarith [hs.1], by linarith [hs.2]⟩).1
  have h3 : ∫ s in (T - τ)..T, v s ≤ ∫ s in (T - τ)..T, aMax * (T - s) :=
    integral_mono_on (by linarith) (h.integrable ha.le (by linarith) (by linarith) le_rfl)
      (ii_mul_sub _ _ _ _) fun s hs => (h.le_bounds ⟨by linarith [hs.1], hs.2⟩).2.2
  rw [integral_mul_id] at h1
  rw [intervalIntegral.integral_const, smul_eq_mul] at h2
  rw [integral_mul_sub] at h3
  have hτa : aMax * τ = vMax := by rw [hτ]; field_simp
  have hsq : vMax ^ 2 / aMax = vMax * τ := by rw [hτ]; ring
  rw [hsq, ← h.2.2.2.2.2, ← e1, ← e2]
  nlinarith

/-- **No motion within the limits is faster than `tStar`.** -/
theorem Moves.tStar_le (_hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) : tStar D vMax aMax ≤ T := by
  have hT := h.1
  have tri := h.le_triangle ha
  unfold tStar
  split_ifs with hshort
  · -- 2 √(D/aMax) ≤ T, from D ≤ aMax T² / 4
    have : Real.sqrt (D / aMax) ≤ T / 2 := by
      rw [Real.sqrt_le_left (by linarith), div_le_iff₀ ha]
      nlinarith
    linarith
  · have hlt : vMax ^ 2 < D * aMax := (div_lt_iff₀ ha).mp (not_le.mp hshort)
    by_cases hlong : 2 * (vMax / aMax) ≤ T
    · have trap := h.le_trapezoid hv ha hlong
      have hsq : vMax ^ 2 / aMax * aMax = vMax ^ 2 := by field_simp
      rw [div_add_div _ _ hv.ne' ha.ne', div_le_iff₀ (by positivity)]
      nlinarith [mul_pos hv ha]
    · -- then T is too short to cover more than vMax² / aMax: a contradiction
      exfalso
      have hT2 : aMax * T < 2 * vMax := by
        have := (lt_div_iff₀ ha).mp (by linarith [not_le.mp hlong] : T / 2 < vMax / aMax)
        linarith
      nlinarith [mul_nonneg ha.le hT]

end LowerBound

/-! ### The trapezoid achieves it -/

lemma profile_continuous (vMax aMax T : ℝ) : Continuous (profile vMax aMax T) := by
  unfold profile; fun_prop

lemma abs_profile_sub (ha : 0 ≤ aMax) (r s : ℝ) :
    |profile vMax aMax T s - profile vMax aMax T r| ≤ aMax * |s - r| := by
  unfold profile
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le (by simp; positivity) ?_)
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le ?_ ?_)
  · rw [← mul_sub, abs_mul, abs_of_nonneg ha]
  · rw [← mul_sub, abs_mul, abs_of_nonneg ha, show T - s - (T - r) = -(s - r) by ring, abs_neg]

lemma tStar_nonneg (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) : 0 ≤ tStar D vMax aMax := by
  unfold tStar; split_ifs <;> positivity

/-- The triangle: when `vMax` is never reached, up to the peak at `h = √(D/aMax)` and down again. -/
lemma integral_triangle (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hshort : D ≤ vMax ^ 2 / aMax) :
    ∫ t in (0)..2 * Real.sqrt (D / aMax), profile vMax aMax (2 * Real.sqrt (D / aMax)) t = D := by
  set h := Real.sqrt (D / aMax) with hh
  have hc := profile_continuous vMax aMax (2 * h)
  have h0 : 0 ≤ h := Real.sqrt_nonneg _
  have hsq : h ^ 2 = D / aMax := Real.sq_sqrt (div_nonneg hD ha.le)
  have haD : aMax * h ^ 2 = D := by rw [hsq]; field_simp
  have hpeak : aMax * h ≤ vMax := by
    have h1 : D * aMax ≤ vMax ^ 2 := (le_div_iff₀ ha).mp hshort
    have : (aMax * h) ^ 2 ≤ vMax ^ 2 := by nlinarith [haD]
    exact (pow_le_pow_iff_left₀ (by positivity) hv.le two_ne_zero).mp this
  have up : ∫ t in (0)..h, profile vMax aMax (2 * h) t = ∫ t in (0)..h, aMax * t := by
    refine integral_congr fun t ht => ?_
    rw [uIcc_of_le h0] at ht
    simp only [profile]
    rw [min_eq_left (show aMax * t ≤ aMax * (2 * h - t) by nlinarith [ht.2]),
      min_eq_right (show aMax * t ≤ vMax by nlinarith [ht.2])]
  have down : ∫ t in h..2 * h, profile vMax aMax (2 * h) t = ∫ t in h..2 * h, aMax * (2 * h - t) := by
    refine integral_congr fun t ht => ?_
    rw [uIcc_of_le (by linarith)] at ht
    simp only [profile]
    rw [min_eq_right (show aMax * (2 * h - t) ≤ aMax * t by nlinarith [ht.1]),
      min_eq_right (show aMax * (2 * h - t) ≤ vMax by nlinarith [ht.1])]
  rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 h) (hc.intervalIntegrable h (2 * h)),
    up, down, integral_mul_id, integral_mul_sub]
  nlinarith [haD]

/-- A trapezoid that cruises at `vc`, of any duration `T ≥ 2 vc / aMax`, covers `vc T - vc² / aMax`. -/
lemma integral_profile_long {vc : ℝ} (hv : 0 < vc) (ha : 0 < aMax) (hlong : 2 * (vc / aMax) ≤ T) :
    ∫ t in (0)..T, profile vc aMax T t = vc * T - vc ^ 2 / aMax := by
  set τ := vc / aMax with hτ
  have hc := profile_continuous vc aMax T
  have hτ0 : 0 ≤ τ := div_nonneg hv.le ha.le
  have hτa : aMax * τ = vc := by rw [hτ]; field_simp
  have up : ∫ t in (0)..τ, profile vc aMax T t = ∫ t in (0)..τ, aMax * t := by
    refine integral_congr fun t ht => ?_
    rw [uIcc_of_le hτ0] at ht
    simp only [profile]
    rw [min_eq_left (show aMax * t ≤ aMax * (T - t) by nlinarith [ht.2]),
      min_eq_right (show aMax * t ≤ vc by nlinarith [ht.2])]
  have cruise : ∫ t in τ..(T - τ), profile vc aMax T t = ∫ _ in τ..(T - τ), vc := by
    refine integral_congr fun t ht => ?_
    rw [uIcc_of_le (by linarith)] at ht
    simp only [profile]
    exact min_eq_left (le_min (by nlinarith [ht.1]) (by nlinarith [ht.2]))
  have down : ∫ t in (T - τ)..T, profile vc aMax T t = ∫ t in (T - τ)..T, aMax * (T - t) := by
    refine integral_congr fun t ht => ?_
    rw [uIcc_of_le (by linarith)] at ht
    simp only [profile]
    rw [min_eq_right (show aMax * (T - t) ≤ aMax * t by nlinarith [ht.1]),
      min_eq_right (show aMax * (T - t) ≤ vc by nlinarith [ht.1])]
  rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 τ) (hc.intervalIntegrable τ T),
    ← integral_add_adjacent_intervals (hc.intervalIntegrable τ (T - τ)) (hc.intervalIntegrable (T - τ) T),
    up, cruise, down, integral_mul_id, intervalIntegral.integral_const, smul_eq_mul, integral_mul_sub,
    show T - (T - τ) = τ by ring, sub_self]
  have hsq : vc ^ 2 / aMax = vc * τ := by rw [hτ]; ring
  rw [hsq]
  nlinarith [hτa]

/-- The trapezoid: when `vMax` is reached, accelerate for `τ = vMax/aMax`, cruise, brake for `τ`. -/
lemma integral_trapezoid (hv : 0 < vMax) (ha : 0 < aMax) (hlong : ¬ D ≤ vMax ^ 2 / aMax) :
    ∫ t in (0)..(D / vMax + vMax / aMax), profile vMax aMax (D / vMax + vMax / aMax) t = D := by
  have hlt : vMax ^ 2 < D * aMax := (div_lt_iff₀ ha).mp (not_le.mp hlong)
  have hcruise : vMax / aMax ≤ D / vMax := by rw [div_le_div_iff₀ ha hv]; nlinarith
  rw [integral_profile_long hv ha (by linarith)]
  have h1 : vMax * (D / vMax) = D := by field_simp
  have h2 : vMax * (vMax / aMax) = vMax ^ 2 / aMax := by ring
  nlinarith [h1, h2]

/-- The trapezoid (or triangle) of duration `tStar` is a motion within the limits that covers `D`. -/
theorem moves_profile (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    Moves D vMax aMax (tStar D vMax aMax) (profile vMax aMax (tStar D vMax aMax)) := by
  have hT := tStar_nonneg hD hv ha
  refine ⟨hT, ?_, ?_, fun s hs => ?_, fun r _ s _ => abs_profile_sub ha.le r s, ?_⟩
  · simp only [profile, mul_zero]
    rw [min_eq_left (show (0 : ℝ) ≤ aMax * (tStar D vMax aMax - 0) by rw [sub_zero]; positivity),
      min_eq_right hv.le]
  · simp only [profile, sub_self, mul_zero]
    rw [min_eq_right (show (0 : ℝ) ≤ aMax * tStar D vMax aMax by positivity), min_eq_right hv.le]
  · simp only [profile]
    rw [abs_of_nonneg (le_min hv.le (le_min (by nlinarith [hs.1]) (by nlinarith [hs.2])))]
    exact min_le_left _ _
  · unfold tStar
    split_ifs with hshort
    · exact integral_triangle hD hv ha hshort
    · exact integral_trapezoid hv ha hshort

/-- **spec/position-1dof.md, `fastest`.** `tStar` is the least time in which a rest-to-rest motion
within the velocity and acceleration limits covers the distance `D`. -/
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    IsLeast {T | ∃ v, Moves D vMax aMax T v} (tStar D vMax aMax) :=
  ⟨⟨_, moves_profile hD hv ha⟩, fun _ ⟨_, h⟩ => h.tStar_le hD hv ha⟩

/-! ### Every duration from `tStar` on is possible -/

/-- A trapezoid cruising at `vc ≤ vMax`, long enough to reach `vc`, is a motion within the limits. -/
lemma moves_profile_of {vc : ℝ} (hvc : 0 < vc) (hle : vc ≤ vMax) (ha : 0 < aMax)
    (hlong : 2 * (vc / aMax) ≤ T) (hD : vc * T - vc ^ 2 / aMax = D) :
    Moves D vMax aMax T (profile vc aMax T) := by
  have hT : 0 ≤ T := le_trans (by positivity) hlong
  refine ⟨hT, ?_, ?_, fun s hs => ?_, fun r _ s _ => abs_profile_sub ha.le r s, ?_⟩
  · simp only [profile, mul_zero, sub_zero]
    rw [min_eq_left (show (0 : ℝ) ≤ aMax * T by positivity), min_eq_right hvc.le]
  · simp only [profile, sub_self, mul_zero]
    rw [min_eq_right (show (0 : ℝ) ≤ aMax * T by positivity), min_eq_right hvc.le]
  · simp only [profile]
    rw [abs_of_nonneg (le_min hvc.le (le_min (by nlinarith [hs.1]) (by nlinarith [hs.2])))]
    exact (min_le_left _ _).trans hle
  · rw [integral_profile_long hvc ha hlong, hD]

/-- `tStar` is at least the triangle's time `2 √(D/aMax)`, in both cases. -/
lemma two_sqrt_le_tStar (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    2 * Real.sqrt (D / aMax) ≤ tStar D vMax aMax := by
  unfold tStar
  split_ifs with hshort
  · exact le_rfl
  · -- AM-GM: D/vMax + vMax/aMax ≥ 2 √(D/aMax)
    have hs := Real.sq_sqrt (div_nonneg hD ha.le)
    have h0 := Real.sqrt_nonneg (D / aMax)
    have key : (Real.sqrt (D / aMax)) * (2 * vMax) ≤ (D / vMax + vMax / aMax) * vMax := by
      have e1 : (D / vMax + vMax / aMax) * vMax = D + vMax ^ 2 / aMax := by field_simp
      have e2 : D = aMax * (D / aMax) := by field_simp
      rw [e1]
      have : 2 * vMax * Real.sqrt (D / aMax) ≤ aMax * Real.sqrt (D / aMax) ^ 2 + vMax ^ 2 / aMax := by
        have : 0 ≤ (aMax * Real.sqrt (D / aMax) - vMax) ^ 2 / aMax := by positivity
        have e3 : (aMax * Real.sqrt (D / aMax) - vMax) ^ 2 / aMax
            = aMax * Real.sqrt (D / aMax) ^ 2 - 2 * vMax * Real.sqrt (D / aMax) + vMax ^ 2 / aMax := by
          field_simp; ring
        linarith
      rw [hs] at this
      nlinarith [e2]
    nlinarith

/-- **Synchronization.** For every `T ≥ tStar`, some motion within the limits takes exactly `T`: cruise at
the smaller root `vc` of `v² - aMax T v + aMax D = 0`, which is at most `vMax`. -/
theorem exists_moves_of_tStar_le (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax)
    (hT : tStar D vMax aMax ≤ T) : ∃ v, Moves D vMax aMax T v := by
  have hT0 : 0 ≤ T := (tStar_nonneg hD hv ha).trans hT
  rcases hD.eq_or_lt with rfl | hDpos
  · -- nothing to cover: stand still
    refine ⟨fun _ => 0, hT0, rfl, rfl, fun _ _ => by simpa using hv.le, fun _ _ _ _ => by
      simp only [sub_self, abs_zero]; positivity, by simp⟩
  have htri := (two_sqrt_le_tStar hD hv ha).trans hT
  -- the discriminant is nonnegative: T² ≥ 4 D / aMax
  set disc := aMax ^ 2 * T ^ 2 - 4 * aMax * D with hdisc
  have hs := Real.sq_sqrt (div_nonneg hD ha.le)
  have hdisc0 : 0 ≤ disc := by
    have : 4 * (D / aMax) ≤ T ^ 2 := by nlinarith [Real.sqrt_nonneg (D / aMax)]
    have e : aMax * (D / aMax) = D := by field_simp
    nlinarith [mul_le_mul_of_nonneg_left this (sq_nonneg aMax)]
  set r := Real.sqrt disc with hr
  have hr0 : 0 ≤ r := Real.sqrt_nonneg _
  have hr2 : r ^ 2 = disc := Real.sq_sqrt hdisc0
  have hraT : r < aMax * T := by
    have : r ^ 2 < (aMax * T) ^ 2 := by rw [hr2, hdisc]; nlinarith [mul_pos ha hDpos]
    exact (pow_lt_pow_iff_left₀ hr0 (by positivity) two_ne_zero).mp this
  set vc := (aMax * T - r) / 2 with hvc
  have hvc0 : 0 < vc := by rw [hvc]; linarith
  have hroot : vc ^ 2 - aMax * T * vc + aMax * D = 0 := by rw [hvc]; nlinarith [hr2]
  have hlong : 2 * (vc / aMax) ≤ T := by
    rw [mul_div_assoc', div_le_iff₀ ha]; rw [hvc]; nlinarith
  have hcover : vc * T - vc ^ 2 / aMax = D := by
    have : vc * T - vc ^ 2 / aMax = (aMax * T * vc - vc ^ 2) / aMax := by field_simp
    rw [this, show aMax * T * vc - vc ^ 2 = aMax * D by linarith, mul_div_cancel_left₀ _ ha.ne']
  -- vc ≤ vMax: clear if vMax ≥ aMax T / 2; otherwise vMax lies between the roots
  have hle : vc ≤ vMax := by
    by_cases hbig : aMax * T / 2 ≤ vMax
    · rw [hvc]; linarith
    · replace hbig := not_le.mp hbig
      have hq : vMax ^ 2 - aMax * T * vMax + aMax * D ≤ 0 := by
        unfold tStar at hT
        split_ifs at hT with hshort
        · have : aMax * D ≤ vMax ^ 2 := by rw [le_div_iff₀ ha] at hshort; linarith
          nlinarith
        · have : D / vMax + vMax / aMax ≤ T := hT
          have e : (D / vMax + vMax / aMax) * (aMax * vMax) = aMax * D + vMax ^ 2 := by field_simp
          nlinarith [mul_le_mul_of_nonneg_right this (le_of_lt (mul_pos ha hv))]
      -- q(v) = (v - vc)(v - (aMax T - vc)), and vMax < aMax T / 2 ≤ aMax T - vc
      have hfac : vMax ^ 2 - aMax * T * vMax + aMax * D = (vMax - vc) * (vMax - (aMax * T - vc)) := by
        nlinarith [hroot]
      have hother : vMax < aMax * T - vc := by rw [hvc]; linarith
      by_contra hcon
      replace hcon := not_le.mp hcon
      nlinarith [mul_pos (sub_pos.mpr hcon) (sub_pos.mpr hother)]
  exact ⟨_, moves_profile_of hvc0 hle ha hlong hcover⟩

/-- **The feasible durations are exactly `[tStar, ∞)`.** A rest-to-rest motion of duration `T` within the
limits exists if and only if `T ≥ tStar`. -/
theorem exists_moves_iff (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    (∃ v, Moves D vMax aMax T v) ↔ tStar D vMax aMax ≤ T :=
  ⟨fun ⟨_, h⟩ => h.tStar_le hD hv ha, exists_moves_of_tStar_le hD hv ha⟩

end Trajectories.Position1D
