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
import Trajectories.PositionState1D

namespace Trajectories.Jerk1D

/-- The fastest time: the S-curve. -/
noncomputable def tStar (dv aMax jMax : ℝ) : ℝ :=
  if dv ≤ aMax ^ 2 / jMax then 2 * Real.sqrt (dv / jMax) else dv / aMax + aMax / jMax

end Trajectories.Jerk1D

namespace Trajectories.Position1D

open MeasureTheory intervalIntegral Set

/-- The fastest rest-to-rest time over the distance `D`: a triangle if `vMax` is never reached,
else a trapezoid. -/
noncomputable abbrev tStar := Jerk1D.tStar

/-- `v` is a rest-to-rest motion over `[0, T]` within the limits that covers the distance `D`. -/
abbrev Moves (D : ℝ) := PositionState1D.Moves D 0 0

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

lemma Moves.continuousOn (ha : 0 ≤ aMax) : ContinuousOn v (Icc 0 T) :=
  PositionJerk1D.continuousOn_of_jerk ha h.2.2.2.2.1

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
  unfold tStar Jerk1D.tStar; split_ifs <;> positivity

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
  · unfold tStar Jerk1D.tStar
    split_ifs with hshort
    · exact integral_triangle hD hv ha hshort
    · exact integral_trapezoid hv ha hshort

/-- The AM-GM bound comparing the triangular time to the trapezoidal formula. -/
lemma two_sqrt_le_add_div (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    2 * Real.sqrt (D / aMax) ≤ D / vMax + vMax / aMax := by
  have hs : aMax * Real.sqrt (D / aMax) ^ 2 = D := by
    rw [Real.sq_sqrt (div_nonneg hD ha.le)]
    field_simp
  refine le_of_mul_le_mul_right ?_ (mul_pos hv ha)
  have he : (D / vMax + vMax / aMax) * (vMax * aMax) = D * aMax + vMax ^ 2 := by
    field_simp
  rw [he]
  nlinarith [sq_nonneg (aMax * Real.sqrt (D / aMax) - vMax),
    congrArg (fun x : ℝ => aMax * x) hs]

/-- **spec/position-1dof.md, `fastest`.** `tStar` is the least time in which a rest-to-rest motion
within the velocity and acceleration limits covers the distance `D`. -/
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    IsLeast {T | ∃ v, Moves D vMax aMax T v} (tStar D vMax aMax) := by
  have hz : |(0 : ℝ)| ≤ vMax := by simpa using hv.le
  simpa only [tStar, Jerk1D.tStar, PositionState1D.tStar_rest hD hv ha] using
    PositionState1D.fastest_isLeast (D := D) hv ha hz hz

/-- **The feasible durations are exactly `[tStar, ∞)`.** A rest-to-rest motion of duration `T` within the
limits exists if and only if `T ≥ tStar`. -/
theorem exists_moves_iff (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    (∃ v, Moves D vMax aMax T v) ↔ tStar D vMax aMax ≤ T := by
  have hz : |(0 : ℝ)| ≤ vMax := by simpa using hv.le
  simpa only [tStar, Jerk1D.tStar, PositionState1D.FeasibleDuration,
    PositionState1D.tStar_rest hD hv ha, lt_self_iff_false, false_and, not_false_eq_true, and_true] using
    PositionState1D.exists_motion_iff (D := D) (T := T) hv ha hz hz

theorem exists_moves_of_tStar_le (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax)
    (hT : tStar D vMax aMax ≤ T) : ∃ v, Moves D vMax aMax T v :=
  (exists_moves_iff hD hv ha).mpr hT

end Trajectories.Position1D

namespace Trajectories.Jerk1D

/-- `a` is the acceleration of a motion over `[0, T]` that starts and ends at zero acceleration, keeps
`|a| ≤ aMax` and `|jerk| ≤ jMax`, and changes the velocity by `dv`. -/
abbrev Changes := Position1D.Moves

variable {dv aMax jMax T : ℝ}

/-- **The S-curve is time-optimal** for a velocity change under acceleration and jerk limits. -/
theorem fastest_isLeast (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Changes dv aMax jMax T a} (tStar dv aMax jMax) :=
  Position1D.fastest_isLeast hdv ha hj

/-- **Every duration from `tStar` on is possible**, and no shorter one. -/
theorem exists_changes_iff (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    (∃ a, Changes dv aMax jMax T a) ↔ tStar dv aMax jMax ≤ T :=
  Position1D.exists_moves_iff hdv ha hj

end Trajectories.Jerk1D

namespace Trajectories.Sync

open Position1D

variable {n : ℕ} (D vMax aMax : Fin n → ℝ)

/-- Every axis has a motion within its limits that takes exactly `T`. -/
def AllMove (T : ℝ) : Prop := ∀ i, ∃ v, Moves (D i) (vMax i) (aMax i) T v

/-- **A common duration works for every axis exactly when it is at least every axis's own `tStar`.** -/
theorem allMove_iff (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) {T : ℝ} :
    AllMove D vMax aMax T ↔ ∀ i, tStar (D i) (vMax i) (aMax i) ≤ T :=
  forall_congr' fun i => exists_moves_iff (hD i) (hv i) (ha i)

/-- **The optimal common duration is the slowest axis's `tStar`.** -/
theorem allMove_isLeast [NeZero n] (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) :
    IsLeast {T | AllMove D vMax aMax T}
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar (D i) (vMax i) (aMax i)) := by
  constructor
  · exact (allMove_iff D vMax aMax hD hv ha).mpr fun i =>
      Finset.le_sup' (fun j => tStar (D j) (vMax j) (aMax j)) (Finset.mem_univ i)
  · intro T hT
    exact Finset.sup'_le _ _ fun i _ => (allMove_iff D vMax aMax hD hv ha).mp hT i

end Trajectories.Sync
