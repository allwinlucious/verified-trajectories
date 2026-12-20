/-
Time-optimal position control of one axis from any state `(p0, v0)` to any target `(pf, vf)`,
under symmetric velocity and acceleration limits `|v| ≤ vMax`, `|a| ≤ aMax`
(spec/position-state-1dof.md).

Write `D = pf - p0` for the signed displacement. A motion of duration `T ≥ 0` is its velocity
`v` on `[0, T]`: `v 0 = v0`, `v T = vf`, `|v| ≤ vMax`, `|v s - v r| ≤ aMax * |s - r|`, and
`∫ s in 0..T, v s = D`.

Main results:
- `exists_motion`: `tStar` is attained by a valid motion (the upper or lower velocity envelope).
- `fastest_isLeast`: `tStar` is the least duration of any valid motion.
- `exists_motion_iff_envelopes` and `exists_motion_iff`: exact characterization of all feasible
  durations, including the open blocked interval `(T1, T2)` that can appear when `v0` and `vf`
  have the same strict sign.
-/
import Mathlib.MeasureTheory.Integral.IntervalIntegral.FundThmCalculus
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic
import Mathlib.Analysis.SpecialFunctions.Sqrt
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.FunProp

namespace Trajectories.PositionState1D

open MeasureTheory intervalIntegral Set

/-- `v` is a motion over `[0, T]` from velocity `v0` to `vf`, within velocity limit `vMax` and
acceleration limit `aMax`, covering signed displacement `D`. -/
def Moves (D v0 vf vMax aMax T : ℝ) (v : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ v 0 = v0 ∧ v T = vf ∧ (∀ s ∈ Icc 0 T, |v s| ≤ vMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |v s - v r| ≤ aMax * |s - r|) ∧ ∫ s in (0)..T, v s = D

/-- Minimum time required to change velocity from `v0` to `vf` at full acceleration `aMax`. -/
noncomputable def tMin (v0 vf aMax : ℝ) : ℝ := |vf - v0| / aMax

/-- Displacement covered by the single full-acceleration ramp from `v0` to `vf`. -/
noncomputable def dRamp (v0 vf aMax : ℝ) : ℝ := (v0 + vf) * |vf - v0| / (2 * aMax)

/-- Upper-envelope displacement threshold where the peak velocity reaches `+vMax`. -/
noncomputable def dSatPos (v0 vf vMax aMax : ℝ) : ℝ := (2 * vMax ^ 2 - v0 ^ 2 - vf ^ 2) / (2 * aMax)

/-- Lower-envelope displacement threshold where the trough velocity reaches `-vMax`. -/
noncomputable def dSatNeg (v0 vf vMax aMax : ℝ) : ℝ := (v0 ^ 2 + vf ^ 2 - 2 * vMax ^ 2) / (2 * aMax)

/-- Closed-form optimal duration `T*` across all five shape cases (single ramp, UP–DOWN triangle,
UP–HOLD–DOWN trapezoid, DOWN–UP triangle, DOWN–HOLD–UP trapezoid). -/
noncomputable def tStar (D v0 vf vMax aMax : ℝ) : ℝ :=
  if D = dRamp v0 vf aMax then
    tMin v0 vf aMax
  else if dRamp v0 vf aMax < D then
    if D ≤ dSatPos v0 vf vMax aMax then
      (2 * Real.sqrt (aMax * D + (v0 ^ 2 + vf ^ 2) / 2) - v0 - vf) / aMax
    else
      D / vMax + ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax * vMax)
  else
    if dSatNeg v0 vf vMax aMax ≤ D then
      (2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - aMax * D) + v0 + vf) / aMax
    else
      -D / vMax + ((vMax + v0) ^ 2 + (vMax + vf) ^ 2) / (2 * aMax * vMax)

/-- Upper velocity envelope over `[0, T]`: accelerate at `+aMax`, cap at `+vMax`, decelerate at `-aMax`. -/
noncomputable def upperEnv (v0 vf vMax aMax T s : ℝ) : ℝ :=
  min vMax (min (v0 + aMax * s) (vf + aMax * (T - s)))

/-- Lower velocity envelope over `[0, T]`: decelerate at `-aMax`, cap at `-vMax`, accelerate at `+aMax`. -/
noncomputable def lowerEnv (v0 vf vMax aMax T s : ℝ) : ℝ :=
  max (-vMax) (max (v0 - aMax * s) (vf - aMax * (T - s)))

/-- Closed-form integral of `upperEnv` on `[0, T]` (valid for `T ≥ tMin v0 vf aMax`). -/
noncomputable def dMax (v0 vf vMax aMax T : ℝ) : ℝ :=
  if T ≤ (2 * vMax - v0 - vf) / aMax then
    aMax * T ^ 2 / 4 + (v0 + vf) * T / 2 - (vf - v0) ^ 2 / (4 * aMax)
  else
    vMax * T - ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax)

/-- Closed-form integral of `lowerEnv` on `[0, T]` (valid for `T ≥ tMin v0 vf aMax`). -/
noncomputable def dMin (v0 vf vMax aMax T : ℝ) : ℝ :=
  -dMax (-v0) (-vf) vMax aMax T

/-- Explicit feasible-duration predicate: `T ≥ tStar` and `T` does not lie in the open blocked
interval `(T1, T2)` that can arise when `v0` and `vf` have the same strict sign. -/
def FeasibleDuration (D v0 vf vMax aMax T : ℝ) : Prop :=
  tStar D v0 vf vMax aMax ≤ T ∧
    ¬ (0 < v0 ∧ 0 < vf ∧ dRamp v0 vf aMax ≤ D ∧ D < (v0 ^ 2 + vf ^ 2) / (2 * aMax) ∧
        (v0 + vf - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - aMax * D)) / aMax < T ∧
        T < (v0 + vf + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - aMax * D)) / aMax) ∧
    ¬ (v0 < 0 ∧ vf < 0 ∧ -((v0 ^ 2 + vf ^ 2) / (2 * aMax)) < D ∧ D ≤ dRamp v0 vf aMax ∧
        (-(v0 + vf) - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax < T ∧
        T < (-(v0 + vf) + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax)

variable {D v0 vf vMax aMax T : ℝ} {v : ℝ → ℝ}

/-! ### Algebraic helpers and symmetries -/

lemma tMin_neg (v0 vf aMax : ℝ) : tMin (-v0) (-vf) aMax = tMin v0 vf aMax := by
  simp only [tMin, neg_sub_neg, abs_sub_comm]

lemma tMin_swap (v0 vf aMax : ℝ) : tMin vf v0 aMax = tMin v0 vf aMax := by
  simp only [tMin, abs_sub_comm]

lemma dRamp_neg (v0 vf aMax : ℝ) : dRamp (-v0) (-vf) aMax = -dRamp v0 vf aMax := by
  simp only [dRamp, neg_sub_neg, abs_sub_comm]
  ring

lemma dRamp_swap (v0 vf aMax : ℝ) : dRamp vf v0 aMax = dRamp v0 vf aMax := by
  simp only [dRamp, add_comm, abs_sub_comm]

lemma dSatNeg_eq_neg_dSatPos (v0 vf vMax aMax : ℝ) :
    dSatNeg v0 vf vMax aMax = -dSatPos (-v0) (-vf) vMax aMax := by
  simp only [dSatNeg, dSatPos]
  ring

lemma dSatPos_neg (v0 vf vMax aMax : ℝ) :
    dSatPos (-v0) (-vf) vMax aMax = dSatPos v0 vf vMax aMax := by
  simp only [dSatPos]
  ring

lemma dSatPos_swap (v0 vf vMax aMax : ℝ) :
    dSatPos vf v0 vMax aMax = dSatPos v0 vf vMax aMax := by
  simp only [dSatPos]
  ring

lemma dSatNeg_swap (v0 vf vMax aMax : ℝ) :
    dSatNeg vf v0 vMax aMax = dSatNeg v0 vf vMax aMax := by
  simp only [dSatNeg]
  ring

/-- Mirror symmetry: negating `(D, v0, vf)` leaves `tStar` unchanged. -/
theorem tStar_neg (D v0 vf vMax aMax : ℝ) :
    tStar (-D) (-v0) (-vf) vMax aMax = tStar D v0 vf vMax aMax := by
  have hdn : dSatNeg (-v0) (-vf) vMax aMax = -dSatPos v0 vf vMax aMax := by
    simp only [dSatNeg, dSatPos]; ring
  have hdp : dSatPos (-v0) (-vf) vMax aMax = -dSatNeg v0 vf vMax aMax := by
    simp only [dSatNeg, dSatPos]; ring
  rcases lt_trichotomy D (dRamp v0 vf aMax) with hlt | heq | hgt
  · have hne1 : -D ≠ dRamp (-v0) (-vf) aMax := by rw [dRamp_neg]; linarith
    have hgt1 : dRamp (-v0) (-vf) aMax < -D := by rw [dRamp_neg]; linarith
    have hne2 : D ≠ dRamp v0 vf aMax := hlt.ne
    have hngt2 : ¬ dRamp v0 vf aMax < D := not_lt.mpr hlt.le
    unfold tStar
    simp only [hne1, hgt1, hne2, hngt2, ↓reduceIte, hdp]
    by_cases hsat : dSatNeg v0 vf vMax aMax ≤ D
    · have hsat1 : -D ≤ -dSatNeg v0 vf vMax aMax := neg_le_neg hsat
      simp only [hsat, hsat1, ↓reduceIte]
      have harg : aMax * -D + ((-v0) ^ 2 + (-vf) ^ 2) / 2 = (v0 ^ 2 + vf ^ 2) / 2 - aMax * D := by ring
      rw [harg]; ring
    · have hsat1 : ¬ -D ≤ -dSatNeg v0 vf vMax aMax := fun h => hsat (neg_le_neg_iff.mp h)
      simp only [hsat, hsat1, ↓reduceIte]
      ring
  · have heq1 : -D = dRamp (-v0) (-vf) aMax := by rw [dRamp_neg, heq]
    unfold tStar
    rw [ite_eq_left heq1, ite_eq_left heq, tMin_neg]
  · have hne1 : -D ≠ dRamp (-v0) (-vf) aMax := by rw [dRamp_neg]; linarith
    have hngt1 : ¬ dRamp (-v0) (-vf) aMax < -D := by rw [dRamp_neg]; linarith
    have hne2 : D ≠ dRamp v0 vf aMax := hgt.ne'
    unfold tStar
    simp only [hne1, hngt1, hne2, hgt, ↓reduceIte, hdn]
    by_cases hsat : D ≤ dSatPos v0 vf vMax aMax
    · have hsat1 : -dSatPos v0 vf vMax aMax ≤ -D := neg_le_neg hsat
      simp only [hsat, hsat1, ↓reduceIte]
      have harg : ((-v0) ^ 2 + (-vf) ^ 2) / 2 - aMax * -D = aMax * D + (v0 ^ 2 + vf ^ 2) / 2 := by ring
      rw [harg]; ring
    · have hsat1 : ¬ -dSatPos v0 vf vMax aMax ≤ -D := fun h => hsat (neg_le_neg_iff.mp h)
      simp only [hsat, hsat1, ↓reduceIte]
      ring

/-- Time-reversal symmetry: swapping `v0` and `vf` leaves `tStar` unchanged. -/
theorem tStar_swap (D v0 vf vMax aMax : ℝ) :
    tStar D vf v0 vMax aMax = tStar D v0 vf vMax aMax := by
  unfold tStar
  rw [dRamp_swap, tMin_swap, dSatPos_swap, dSatNeg_swap]
  split_ifs
  all_goals first
    | rfl
    | (have : aMax * D + (vf ^ 2 + v0 ^ 2) / 2 = aMax * D + (v0 ^ 2 + vf ^ 2) / 2 := by ring
       rw [this]; ring)
    | (have : (vf ^ 2 + v0 ^ 2) / 2 - aMax * D = (v0 ^ 2 + vf ^ 2) / 2 - aMax * D := by ring
       rw [this]; ring)
    | ring

/-- Rest-to-rest specialization: when `v0 = vf = 0` and `0 ≤ D`, `tStar` agrees with
`Position1D.tStar`. -/
theorem tStar_rest (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    tStar D 0 0 vMax aMax =
      if D ≤ vMax ^ 2 / aMax then 2 * Real.sqrt (D / aMax) else D / vMax + vMax / aMax := by
  unfold tStar dRamp tMin dSatPos
  simp only [add_zero, sub_zero, abs_zero, mul_zero, zero_div, zero_pow (by decide : 2 ≠ 0),
    sub_self]
  have hsat : 2 * vMax ^ 2 / (2 * aMax) = vMax ^ 2 / aMax := by ring
  rw [hsat]
  rcases hD.eq_or_lt with rfl | hDpos
  · have h0 : (0 : ℝ) ≤ vMax ^ 2 / aMax := by positivity
    simp [h0]
  · have hne : D ≠ 0 := hDpos.ne'
    simp only [hne, ↓reduceIte, hDpos]
    split_ifs with hshort
    · have hsqrt : Real.sqrt (aMax * D) / aMax = Real.sqrt (D / aMax) := by
        rw [Real.sqrt_mul ha.le, Real.sqrt_div hD]
        have hs : Real.sqrt aMax * Real.sqrt aMax = aMax := Real.mul_self_sqrt ha.le
        have hpos : Real.sqrt aMax ≠ 0 := (Real.sqrt_pos.mpr ha).ne'
        field_simp [hpos, ha.ne']
        nlinarith [hs]
      calc
        2 * Real.sqrt (aMax * D) / aMax = 2 * (Real.sqrt (aMax * D) / aMax) := by ring
        _ = 2 * Real.sqrt (D / aMax) := by rw [hsqrt]
    · field_simp [ha.ne', hv.ne']
      ring

lemma Moves.neg (h : Moves D v0 vf vMax aMax T v) :
    Moves (-D) (-v0) (-vf) vMax aMax T (fun s => -v s) := by
  obtain ⟨hT, h0, hend, hbound, hlip, hint⟩ := h
  refine ⟨hT, by simp [h0], by simp [hend], ?_, ?_, ?_⟩
  · simpa only [abs_neg] using hbound
  · simpa only [neg_sub_neg, abs_sub_comm] using hlip
  · simp only [intervalIntegral.integral_neg, hint]

lemma lowerEnv_eq_neg_upperEnv (v0 vf vMax aMax T s : ℝ) :
    lowerEnv v0 vf vMax aMax T s = -upperEnv (-v0) (-vf) vMax aMax T s := by
  simp only [lowerEnv, upperEnv, max_def, min_def]
  split_ifs <;> linarith

private lemma two_mul_max_eq (a b : ℝ) : a + b + |b - a| = 2 * max a b := by
  rcases le_total a b with h | h
  · rw [abs_of_nonneg (sub_nonneg.mpr h), max_eq_right h]; ring
  · rw [abs_of_nonpos (sub_nonpos.mpr h), max_eq_left h]; ring

private lemma aMax_dRamp_add_sq (ha : 0 < aMax) (v0 vf : ℝ) :
    aMax * dRamp v0 vf aMax + (v0 ^ 2 + vf ^ 2) / 2 = max v0 vf ^ 2 := by
  unfold dRamp
  have h1 : aMax * ((v0 + vf) * |vf - v0| / (2 * aMax)) = (v0 + vf) * |vf - v0| / 2 := by
    field_simp [ha.ne']
  rw [h1]
  rcases le_total v0 vf with h | h
  · rw [abs_of_nonneg (sub_nonneg.mpr h), max_eq_right h]; ring
  · rw [abs_of_nonpos (sub_nonpos.mpr h), max_eq_left h]; ring

private lemma dMax_tri_eq (ha : 0 < aMax) (v0 vf T : ℝ) :
    aMax * T ^ 2 / 4 + (v0 + vf) * T / 2 - (vf - v0) ^ 2 / (4 * aMax) =
      ((v0 + vf + aMax * T) ^ 2 - 2 * (v0 ^ 2 + vf ^ 2)) / (4 * aMax) := by
  field_simp [ha.ne']
  ring

private lemma tMin_le_tSatPos (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    tMin v0 vf aMax ≤ (2 * vMax - v0 - vf) / aMax := by
  unfold tMin
  apply div_le_div_of_nonneg_right _ ha.le
  have h1 := (abs_le.mp hv0).2
  have h2 := (abs_le.mp hvf).2
  rcases le_total v0 vf with h | h
  · rw [abs_of_nonneg (sub_nonneg.mpr h)]; linarith
  · rw [abs_of_nonpos (sub_nonpos.mpr h)]; linarith

private lemma dRamp_le_dSatPos (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    dRamp v0 vf aMax ≤ dSatPos v0 vf vMax aMax := by
  have hmax : |max v0 vf| ≤ vMax := by
    rcases le_total v0 vf with h | h
    · rwa [max_eq_right h]
    · rwa [max_eq_left h]
  have hsq : max v0 vf ^ 2 ≤ vMax ^ 2 := by
    have hv : 0 ≤ vMax := (abs_nonneg v0).trans hv0
    have := mul_self_le_mul_self (abs_nonneg _) hmax
    simpa only [sq, abs_mul_abs_self] using this
  have hkey := aMax_dRamp_add_sq ha v0 vf
  unfold dSatPos
  rw [le_div_iff₀ (by positivity)]
  nlinarith

private lemma dMax_tMin (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    dMax v0 vf vMax aMax (tMin v0 vf aMax) = dRamp v0 vf aMax := by
  unfold dMax
  rw [ite_eq_left (tMin_le_tSatPos ha hv0 hvf)]
  unfold tMin dRamp
  have hsq : |vf - v0| ^ 2 = (vf - v0) ^ 2 := sq_abs _
  field_simp [ha.ne']
  nlinarith [hsq]

private lemma dMin_tMin (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    dMin v0 vf vMax aMax (tMin v0 vf aMax) = dRamp v0 vf aMax := by
  unfold dMin
  rw [← tMin_neg, dMax_tMin ha (by simpa using hv0) (by simpa using hvf), dRamp_neg, neg_neg]

/-! ### Properties and exact integrals of the velocity envelopes -/

private lemma integral_add_mul (c m a b : ℝ) :
    ∫ x in a..b, (c + m * x) = c * (b - a) + m * ((b ^ 2 - a ^ 2) / 2) := by
  have hi : IntervalIntegrable (fun x => m * x) volume a b :=
    (continuous_const.mul continuous_id).intervalIntegrable _ _
  rw [intervalIntegral.integral_add intervalIntegrable_const hi,
    intervalIntegral.integral_const, smul_eq_mul,
    intervalIntegral.integral_const_mul, integral_id]
  ring

private lemma integral_add_mul_sub (c m d a b : ℝ) :
    ∫ x in a..b, (c + m * (d - x)) = c * (b - a) + m * (((d - a) ^ 2 - (d - b) ^ 2) / 2) := by
  have hi : IntervalIntegrable (fun x => m * (d - x)) volume a b :=
    (continuous_const.mul (continuous_const.sub continuous_id)).intervalIntegrable _ _
  rw [intervalIntegral.integral_add intervalIntegrable_const hi,
    intervalIntegral.integral_const, smul_eq_mul,
    intervalIntegral.integral_comp_sub_left (fun x => m * x) d,
    intervalIntegral.integral_const_mul, integral_id]
  ring

lemma upperEnv_continuous (v0 vf vMax aMax T : ℝ) : Continuous (upperEnv v0 vf vMax aMax T) := by
  unfold upperEnv; fun_prop

lemma lowerEnv_continuous (v0 vf vMax aMax T : ℝ) : Continuous (lowerEnv v0 vf vMax aMax T) := by
  unfold lowerEnv; fun_prop

lemma upperEnv_lip (ha : 0 ≤ aMax) (r s : ℝ) :
    |upperEnv v0 vf vMax aMax T s - upperEnv v0 vf vMax aMax T r| ≤ aMax * |s - r| := by
  unfold upperEnv
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le (by simp; positivity) ?_)
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le ?_ ?_)
  · rw [show v0 + aMax * s - (v0 + aMax * r) = aMax * (s - r) by ring, abs_mul, abs_of_nonneg ha]
  · rw [show vf + aMax * (T - s) - (vf + aMax * (T - r)) = -(aMax * (s - r)) by ring,
      abs_neg, abs_mul, abs_of_nonneg ha]

lemma lowerEnv_lip (ha : 0 ≤ aMax) (r s : ℝ) :
    |lowerEnv v0 vf vMax aMax T s - lowerEnv v0 vf vMax aMax T r| ≤ aMax * |s - r| := by
  simp only [lowerEnv_eq_neg_upperEnv, neg_sub_neg, abs_sub_comm]
  exact upperEnv_lip ha s r

lemma upperEnv_zero (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hT : tMin v0 vf aMax ≤ T) :
    upperEnv v0 vf vMax aMax T 0 = v0 := by
  have hdv : |vf - v0| ≤ aMax * T := by
    simpa only [mul_comm] using (div_le_iff₀ ha).mp hT
  have h1 : v0 ≤ vf + aMax * T := by linarith [(abs_le.mp hdv).1]
  simp only [upperEnv, mul_zero, add_zero, sub_zero, min_eq_left h1,
    min_eq_right (abs_le.mp hv0).2]

lemma upperEnv_end (ha : 0 < aMax) (hvf : |vf| ≤ vMax) (hT : tMin v0 vf aMax ≤ T) :
    upperEnv v0 vf vMax aMax T T = vf := by
  have hdv : |vf - v0| ≤ aMax * T := by
    simpa only [mul_comm] using (div_le_iff₀ ha).mp hT
  have h1 : vf ≤ v0 + aMax * T := by linarith [(abs_le.mp hdv).2]
  simp only [upperEnv, sub_self, mul_zero, add_zero, min_eq_right h1,
    min_eq_right (abs_le.mp hvf).2]

lemma upperEnv_abs_le (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    {s : ℝ} (hs : s ∈ Icc 0 T) : |upperEnv v0 vf vMax aMax T s| ≤ vMax := by
  apply abs_le.mpr
  refine ⟨?_, min_le_left _ _⟩
  exact le_min (by linarith) (le_min (by linarith [(abs_le.mp hv0).1, mul_nonneg ha.le hs.1])
    (by linarith [(abs_le.mp hvf).1, mul_nonneg ha.le (sub_nonneg.mpr hs.2)]))

lemma lowerEnv_zero (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hT : tMin v0 vf aMax ≤ T) :
    lowerEnv v0 vf vMax aMax T 0 = v0 := by
  rw [lowerEnv_eq_neg_upperEnv, upperEnv_zero ha (by simpa using hv0) (by rwa [tMin_neg]), neg_neg]

lemma lowerEnv_end (ha : 0 < aMax) (hvf : |vf| ≤ vMax) (hT : tMin v0 vf aMax ≤ T) :
    lowerEnv v0 vf vMax aMax T T = vf := by
  rw [lowerEnv_eq_neg_upperEnv, upperEnv_end ha (by simpa using hvf) (by rwa [tMin_neg]), neg_neg]

lemma lowerEnv_abs_le (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    {s : ℝ} (hs : s ∈ Icc 0 T) : |lowerEnv v0 vf vMax aMax T s| ≤ vMax := by
  rw [lowerEnv_eq_neg_upperEnv, abs_neg]
  exact upperEnv_abs_le hv ha (by simpa using hv0) (by simpa using hvf) hs

/-- Exact integral of the upper velocity envelope `upperEnv` on `[0, T]`. -/
theorem integral_upperEnv (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hT : tMin v0 vf aMax ≤ T) :
    ∫ s in (0)..T, upperEnv v0 vf vMax aMax T s = dMax v0 vf vMax aMax T := by
  have hdv : |vf - v0| ≤ aMax * T := by
    simpa only [mul_comm] using (div_le_iff₀ ha).mp hT
  have hc := upperEnv_continuous v0 vf vMax aMax T
  unfold dMax
  split_ifs with htri
  · -- Triangle regime: peak velocity (v0 + vf + aMax * T) / 2 ≤ vMax
    have hsat : v0 + vf + aMax * T ≤ 2 * vMax := by
      have := (le_div_iff₀ ha).mp htri
      linarith
    set sp := (T + (vf - v0) / aMax) / 2 with hsp_def
    have hasp : aMax * sp = (aMax * T + vf - v0) / 2 := by rw [hsp_def]; field_simp [ha.ne']; ring
    have hsp0 : 0 ≤ sp := by
      have : -(aMax * T) ≤ vf - v0 := (abs_le.mp hdv).1
      rw [hsp_def]; apply div_nonneg _ (by norm_num)
      have : -T ≤ (vf - v0) / aMax := (le_div_iff₀ ha).mpr (by linarith)
      linarith
    have hspT : sp ≤ T := by
      have : vf - v0 ≤ aMax * T := (abs_le.mp hdv).2
      rw [hsp_def]
      have : (vf - v0) / aMax ≤ T := (div_le_iff₀ ha).mpr (by linarith)
      linarith
    have hleft : ∫ s in (0)..sp, upperEnv v0 vf vMax aMax T s = ∫ s in (0)..sp, (v0 + aMax * s) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le hsp0] at hs
      have hs1 : aMax * s ≤ aMax * sp := mul_le_mul_of_nonneg_left hs.2 ha.le
      simp only [upperEnv]
      rw [min_eq_left (show v0 + aMax * s ≤ vf + aMax * (T - s) by linarith),
        min_eq_right (show v0 + aMax * s ≤ vMax by linarith)]
    have hright : ∫ s in sp..T, upperEnv v0 vf vMax aMax T s =
        ∫ s in sp..T, (vf + aMax * (T - s)) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le hspT] at hs
      have hs1 : aMax * sp ≤ aMax * s := mul_le_mul_of_nonneg_left hs.1 ha.le
      simp only [upperEnv]
      rw [min_eq_right (show vf + aMax * (T - s) ≤ v0 + aMax * s by linarith),
        min_eq_right (show vf + aMax * (T - s) ≤ vMax by linarith)]
    rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 sp) (hc.intervalIntegrable sp T),
      hleft, hright, integral_add_mul, integral_add_mul_sub]
    rw [hsp_def]
    field_simp [ha.ne']
    ring
  · -- Trapezoid regime: cruises at +vMax on [t1, T - t3]
    have hsat : 2 * vMax < v0 + vf + aMax * T := by
      have := (div_lt_iff₀ ha).mp (not_le.mp htri)
      linarith
    set t1 := (vMax - v0) / aMax with ht1_def
    set t3 := (vMax - vf) / aMax with ht3_def
    have hat1 : aMax * t1 = vMax - v0 := mul_div_cancel₀ _ ha.ne'
    have hat3 : aMax * t3 = vMax - vf := mul_div_cancel₀ _ ha.ne'
    have ht10 : 0 ≤ t1 := div_nonneg (by linarith [(abs_le.mp hv0).2]) ha.le
    have ht30 : 0 ≤ t3 := div_nonneg (by linarith [(abs_le.mp hvf).2]) ha.le
    have hmid : t1 ≤ T - t3 := by
      have : aMax * (t1 + t3) ≤ aMax * T := by linarith
      nlinarith
    have h1 : ∫ s in (0)..t1, upperEnv v0 vf vMax aMax T s = ∫ s in (0)..t1, (v0 + aMax * s) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le ht10] at hs
      have hs1 : aMax * s ≤ aMax * t1 := mul_le_mul_of_nonneg_left hs.2 ha.le
      simp only [upperEnv]
      rw [min_eq_left (show v0 + aMax * s ≤ vf + aMax * (T - s) by nlinarith),
        min_eq_right (show v0 + aMax * s ≤ vMax by linarith)]
    have h2 : ∫ s in t1..(T - t3), upperEnv v0 vf vMax aMax T s = ∫ _ in t1..(T - t3), vMax := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le hmid] at hs
      have hs1 : aMax * t1 ≤ aMax * s := mul_le_mul_of_nonneg_left hs.1 ha.le
      have hs2 : aMax * s ≤ aMax * (T - t3) := mul_le_mul_of_nonneg_left hs.2 ha.le
      simp only [upperEnv]
      exact min_eq_left (le_min (by linarith) (by nlinarith))
    have h3 : ∫ s in (T - t3)..T, upperEnv v0 vf vMax aMax T s =
        ∫ s in (T - t3)..T, (vf + aMax * (T - s)) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le (by linarith)] at hs
      have hs1 : aMax * (T - t3) ≤ aMax * s := mul_le_mul_of_nonneg_left hs.1 ha.le
      simp only [upperEnv]
      rw [min_eq_right (show vf + aMax * (T - s) ≤ v0 + aMax * s by nlinarith),
        min_eq_right (show vf + aMax * (T - s) ≤ vMax by nlinarith)]
    rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 t1) (hc.intervalIntegrable t1 T),
      ← integral_add_adjacent_intervals (hc.intervalIntegrable t1 (T - t3))
        (hc.intervalIntegrable (T - t3) T),
      h1, h2, h3, integral_add_mul, intervalIntegral.integral_const, smul_eq_mul,
      integral_add_mul_sub]
    rw [ht1_def, ht3_def]
    field_simp [ha.ne']
    ring

/-- Exact integral of the lower velocity envelope `lowerEnv` on `[0, T]`. -/
theorem integral_lowerEnv (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hT : tMin v0 vf aMax ≤ T) :
    ∫ s in (0)..T, lowerEnv v0 vf vMax aMax T s = dMin v0 vf vMax aMax T := by
  have heq : (fun s => lowerEnv v0 vf vMax aMax T s) =
      fun s => -upperEnv (-v0) (-vf) vMax aMax T s := by
    funext s; exact lowerEnv_eq_neg_upperEnv v0 vf vMax aMax T s
  rw [heq, intervalIntegral.integral_neg,
    integral_upperEnv ha (by simpa using hv0) (by simpa using hvf) (by rwa [tMin_neg])]
  rfl

/-- At any `T ≥ tMin`, `upperEnv` is a valid motion covering `dMax T`. -/
lemma moves_upperEnv (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hT : tMin v0 vf aMax ≤ T) :
    Moves (dMax v0 vf vMax aMax T) v0 vf vMax aMax T (upperEnv v0 vf vMax aMax T) :=
  ⟨(div_nonneg (abs_nonneg _) ha.le).trans hT,
    upperEnv_zero ha hv0 hT, upperEnv_end ha hvf hT,
    fun _ hs => upperEnv_abs_le hv ha hv0 hvf hs,
    fun r _ s _ => upperEnv_lip ha.le r s,
    integral_upperEnv ha hv0 hvf hT⟩

/-- At any `T ≥ tMin`, `lowerEnv` is a valid motion covering `dMin T`. -/
lemma moves_lowerEnv (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hT : tMin v0 vf aMax ≤ T) :
    Moves (dMin v0 vf vMax aMax T) v0 vf vMax aMax T (lowerEnv v0 vf vMax aMax T) :=
  ⟨(div_nonneg (abs_nonneg _) ha.le).trans hT,
    lowerEnv_zero ha hv0 hT, lowerEnv_end ha hvf hT,
    fun _ hs => lowerEnv_abs_le hv ha hv0 hvf hs,
    fun r _ s _ => lowerEnv_lip ha.le r s,
    integral_lowerEnv ha hv0 hvf hT⟩

/-! ### Envelope necessity and sufficiency for any duration `T` -/

/-- Every valid motion has duration at least `tMin` and displacement between `dMin T` and `dMax T`. -/
theorem Moves.allowed (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (h : Moves D v0 vf vMax aMax T v) :
    tMin v0 vf aMax ≤ T ∧ dMin v0 vf vMax aMax T ≤ D ∧ D ≤ dMax v0 vf vMax aMax T := by
  obtain ⟨hT, h0, hend, hbound, hlip, hint⟩ := h
  have h0m : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, hT⟩
  have hTm : T ∈ Icc 0 T := ⟨hT, le_rfl⟩
  have hdur := hlip 0 h0m T hTm
  rw [h0, hend, sub_zero, abs_of_nonneg hT] at hdur
  have hTmin : tMin v0 vf aMax ≤ T := (div_le_iff₀ ha).mpr (by simpa only [mul_comm] using hdur)
  have hbetween (s : ℝ) (hs : s ∈ Icc 0 T) :
      lowerEnv v0 vf vMax aMax T s ≤ v s ∧ v s ≤ upperEnv v0 vf vMax aMax T s := by
    have hstart := hlip 0 h0m s hs
    have hfinish := hlip T hTm s hs
    rw [h0, sub_zero, abs_of_nonneg hs.1, abs_le] at hstart
    rw [hend, abs_sub_comm s T, abs_of_nonneg (sub_nonneg.mpr hs.2), abs_le] at hfinish
    obtain ⟨hlo, hhi⟩ := abs_le.mp (hbound s hs)
    exact ⟨max_le hlo (max_le (by linarith [hstart.1]) (by linarith [hfinish.1])),
      le_min hhi (le_min (by linarith [hstart.2]) (by linarith [hfinish.2]))⟩
  have hc : ContinuousOn v (Icc 0 T) := by
    have hl : LipschitzOnWith ⟨aMax, ha.le⟩ v (Icc 0 T) :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]; exact hlip r hr s hs
    exact hl.continuousOn
  have hi : IntervalIntegrable v volume 0 T := by
    rw [← uIcc_of_le hT] at hc; exact hc.intervalIntegrable
  refine ⟨hTmin, ?_, ?_⟩
  · rw [← integral_lowerEnv ha hv0 hvf hTmin, ← hint]
    exact integral_mono_on hT ((lowerEnv_continuous v0 vf vMax aMax T).intervalIntegrable 0 T) hi
      fun s hs => (hbetween s hs).1
  · rw [← integral_upperEnv ha hv0 hvf hTmin, ← hint]
    exact integral_mono_on hT hi ((upperEnv_continuous v0 vf vMax aMax T).intervalIntegrable 0 T)
      fun s hs => (hbetween s hs).2

/-- **Envelope characterization of feasible durations.** A motion of duration `T` exists if and only
if `T ≥ tMin` and `dMin T ≤ D ≤ dMax T` (attained by a convex combination of `lowerEnv` and
`upperEnv`). -/
theorem exists_motion_iff_envelopes (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    (∃ v, Moves D v0 vf vMax aMax T v) ↔
      tMin v0 vf aMax ≤ T ∧ dMin v0 vf vMax aMax T ≤ D ∧ D ≤ dMax v0 vf vMax aMax T := by
  refine ⟨fun ⟨_, h⟩ => h.allowed ha hv0 hvf, fun ⟨hTmin, hlo, hhi⟩ => ?_⟩
  have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) ha.le).trans hTmin
  set dL := dMin v0 vf vMax aMax T
  set dU := dMax v0 vf vMax aMax T
  rcases (hlo.trans hhi).eq_or_lt with heq | hlt
  · have hD : D = dU := le_antisymm hhi (heq ▸ hlo)
    exact ⟨upperEnv v0 vf vMax aMax T, hD ▸ moves_upperEnv hv ha hv0 hvf hTmin⟩
  · set lam := (D - dL) / (dU - dL)
    have hdenom : 0 < dU - dL := sub_pos.mpr hlt
    have hlam0 : 0 ≤ lam := div_nonneg (sub_nonneg.mpr hlo) hdenom.le
    have hlam1 : lam ≤ 1 := (div_le_one hdenom).mpr (by linarith)
    have h1lam : 0 ≤ 1 - lam := sub_nonneg.mpr hlam1
    let w (s : ℝ) := (1 - lam) * lowerEnv v0 vf vMax aMax T s + lam * upperEnv v0 vf vMax aMax T s
    refine ⟨w, hT, ?_, ?_, ?_, ?_, ?_⟩
    · simp only [w, lowerEnv_zero ha hv0 hTmin, upperEnv_zero ha hv0 hTmin]; ring
    · simp only [w, lowerEnv_end ha hvf hTmin, upperEnv_end ha hvf hTmin]; ring
    · intro s hs
      have h1 := lowerEnv_abs_le hv ha hv0 hvf hs
      have h2 := upperEnv_abs_le hv ha hv0 hvf hs
      calc
        |w s| ≤ |(1 - lam) * lowerEnv v0 vf vMax aMax T s| +
            |lam * upperEnv v0 vf vMax aMax T s| := abs_add_le _ _
        _ = (1 - lam) * |lowerEnv v0 vf vMax aMax T s| +
            lam * |upperEnv v0 vf vMax aMax T s| := by
          rw [abs_mul, abs_mul, abs_of_nonneg h1lam, abs_of_nonneg hlam0]
        _ ≤ (1 - lam) * vMax + lam * vMax := by nlinarith
        _ = vMax := by ring
    · intro r _ s _
      have hdiff : w s - w r =
          (1 - lam) * (lowerEnv v0 vf vMax aMax T s - lowerEnv v0 vf vMax aMax T r) +
          lam * (upperEnv v0 vf vMax aMax T s - upperEnv v0 vf vMax aMax T r) := by
        dsimp [w]; ring
      rw [hdiff]
      calc
        _ ≤ |(1 - lam) * (lowerEnv v0 vf vMax aMax T s - lowerEnv v0 vf vMax aMax T r)| +
            |lam * (upperEnv v0 vf vMax aMax T s - upperEnv v0 vf vMax aMax T r)| := abs_add_le _ _
        _ = (1 - lam) * |lowerEnv v0 vf vMax aMax T s - lowerEnv v0 vf vMax aMax T r| +
            lam * |upperEnv v0 vf vMax aMax T s - upperEnv v0 vf vMax aMax T r| := by
          rw [abs_mul, abs_mul, abs_of_nonneg h1lam, abs_of_nonneg hlam0]
        _ ≤ (1 - lam) * (aMax * |s - r|) + lam * (aMax * |s - r|) := by
          have hL : |lowerEnv v0 vf vMax aMax T s - lowerEnv v0 vf vMax aMax T r| ≤ aMax * |s - r| :=
            lowerEnv_lip ha.le r s
          have hU : |upperEnv v0 vf vMax aMax T s - upperEnv v0 vf vMax aMax T r| ≤ aMax * |s - r| :=
            upperEnv_lip ha.le r s
          nlinarith
        _ = aMax * |s - r| := by ring
    · have hiL : IntervalIntegrable (fun s => (1 - lam) * lowerEnv v0 vf vMax aMax T s) volume 0 T :=
        ((lowerEnv_continuous v0 vf vMax aMax T).const_mul (1 - lam)).intervalIntegrable 0 T
      have hiU : IntervalIntegrable (fun s => lam * upperEnv v0 vf vMax aMax T s) volume 0 T :=
        ((upperEnv_continuous v0 vf vMax aMax T).const_mul lam).intervalIntegrable 0 T
      change ∫ s in (0)..T,
        ((1 - lam) * lowerEnv v0 vf vMax aMax T s + lam * upperEnv v0 vf vMax aMax T s) = D
      rw [intervalIntegral.integral_add hiL hiU,
        intervalIntegral.integral_const_mul, intervalIntegral.integral_const_mul,
        integral_lowerEnv ha hv0 hvf hTmin, integral_upperEnv ha hv0 hvf hTmin]
      change (1 - lam) * dL + lam * dU = D
      simp only [lam]
      field_simp [hdenom.ne']
      ring

/-! ### Attainment and optimality of `tStar` -/

private lemma tStar_pos_props (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) (hgt : dRamp v0 vf aMax < D) :
    tMin v0 vf aMax < tStar D v0 vf vMax aMax ∧
      dMax v0 vf vMax aMax (tStar D v0 vf vMax aMax) = D ∧
      (∀ T, tMin v0 vf aMax ≤ T → T < tStar D v0 vf vMax aMax → dMax v0 vf vMax aMax T < D) ∧
      (∀ T, tStar D v0 vf vMax aMax ≤ T → D ≤ dMax v0 vf vMax aMax T) := by
  have hne : D ≠ dRamp v0 vf aMax := hgt.ne'
  set Q := aMax * D + (v0 ^ 2 + vf ^ 2) / 2 with hQ_def
  have hkey := aMax_dRamp_add_sq ha v0 vf
  have hQgt : max v0 vf ^ 2 < Q := by nlinarith [mul_lt_mul_of_pos_left hgt ha]
  have hQpos : 0 < Q := lt_of_le_of_lt (sq_nonneg _) hQgt
  set R := Real.sqrt Q with hR_def
  have hRpos : 0 < R := Real.sqrt_pos.mpr hQpos
  have hR2 : R ^ 2 = Q := Real.sq_sqrt hQpos.le
  have hRgt_abs : |max v0 vf| < R := by
    have : |max v0 vf| ^ 2 < R ^ 2 := by rw [sq_abs, hR2]; exact hQgt
    exact (pow_lt_pow_iff_left₀ (abs_nonneg _) hRpos.le two_ne_zero).mp this
  have hRgt_max : max v0 vf < R := (le_abs_self _).trans_lt hRgt_abs
  have hRgt_negmax : -max v0 vf < R := (neg_le_abs _).trans_lt hRgt_abs
  have hts_eq : tStar D v0 vf vMax aMax =
      if D ≤ dSatPos v0 vf vMax aMax then
        (2 * R - v0 - vf) / aMax
      else
        D / vMax + ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax * vMax) := by
    unfold tStar
    simp only [hne, ↓reduceIte, hgt]
    rfl
  rw [hts_eq]
  split_ifs with hsat
  · -- Subcase: UP-DOWN triangle
    have hRle : R ≤ vMax := by
      have hQle : Q ≤ vMax ^ 2 := by
        unfold dSatPos at hsat
        have := (le_div_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)).mp hsat
        linarith
      exact (pow_le_pow_iff_left₀ hRpos.le hv.le two_ne_zero).mp (hR2 ▸ hQle)
    have htmin_lt : tMin v0 vf aMax < (2 * R - v0 - vf) / aMax := by
      unfold tMin
      apply div_lt_div_of_pos_right _ ha
      linarith [two_mul_max_eq v0 vf]
    have hle_sat : (2 * R - v0 - vf) / aMax ≤ (2 * vMax - v0 - vf) / aMax :=
      div_le_div_of_nonneg_right (by linarith) ha.le
    refine ⟨htmin_lt, ?_, ?_, ?_⟩
    · unfold dMax
      rw [ite_eq_left hle_sat, dMax_tri_eq ha]
      have hlin : v0 + vf + aMax * ((2 * R - v0 - vf) / aMax) = 2 * R := by
        field_simp [ha.ne']; ring
      rw [hlin]
      have h4 : (2 * R) ^ 2 = 4 * Q := by nlinarith [hR2]
      rw [h4, hQ_def]
      field_simp [ha.ne']
      ring
    · intro T hTmin hTlt
      unfold dMax
      rw [ite_eq_left (hTlt.le.trans hle_sat), dMax_tri_eq ha]
      have hlo : -(2 * R) < v0 + vf + aMax * T := by
        have h1 : |vf - v0| ≤ aMax * T := by
          simpa only [mul_comm] using (div_le_iff₀ ha).mp hTmin
        linarith [two_mul_max_eq v0 vf]
      have hhi : v0 + vf + aMax * T < 2 * R := by
        have := (lt_div_iff₀ ha).mp hTlt
        linarith
      have hsq : (v0 + vf + aMax * T) ^ 2 < (2 * R) ^ 2 := by nlinarith
      rw [div_lt_iff₀ (by positivity)]
      nlinarith [hR2]
    · intro T hTge
      unfold dMax
      split_ifs with hTtri
      · rw [dMax_tri_eq ha, le_div_iff₀ (by positivity)]
        have h1 : 2 * R ≤ v0 + vf + aMax * T := by
          have := (div_le_iff₀ ha).mp hTge
          linarith
        nlinarith [hR2]
      · have hTsat : (2 * vMax - v0 - vf) / aMax < T := not_le.mp hTtri
        have h1 : 2 * vMax - v0 - vf < aMax * T := by
          simpa only [mul_comm] using (div_lt_iff₀ ha).mp hTsat
        unfold dSatPos at hsat
        have h2 : 2 * aMax * D ≤ 2 * vMax ^ 2 - v0 ^ 2 - vf ^ 2 := by
          have := (le_div_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)).mp hsat
          linarith
        have h3 : (2 * vMax ^ 2 - v0 ^ 2 - vf ^ 2) / (2 * aMax) ≤
            vMax * T - ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax) := by
          rw [le_sub_iff_add_le, ← add_div, div_le_iff₀ (by positivity)]
          nlinarith
        exact hsat.trans h3
  · -- Subcase: UP-HOLD-DOWN trapezoid
    have hQgtV : vMax ^ 2 < Q := by
      unfold dSatPos at hsat
      have := (div_lt_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)).mp (not_le.mp hsat)
      linarith
    have hVltR : vMax < R := by
      exact (pow_lt_pow_iff_left₀ hv.le hRpos.le two_ne_zero).mp (hR2 ▸ hQgtV)
    set ts := D / vMax + ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax * vMax) with hts_def
    have hsat_lt : (2 * vMax - v0 - vf) / aMax < ts := by
      rw [hts_def]
      have hDgt : 2 * vMax ^ 2 - v0 ^ 2 - vf ^ 2 < 2 * aMax * D := by
        unfold dSatPos at hsat
        have := (div_lt_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)).mp (not_le.mp hsat)
        linarith
      have hpos : 0 < 2 * aMax * vMax := by positivity
      refine lt_of_mul_lt_mul_right ?_ hpos.le
      have hmul : (2 * vMax - v0 - vf) / aMax * (2 * aMax * vMax) =
          (2 * vMax - v0 - vf) * (2 * vMax) := by field_simp [ha.ne']
      have hmul2 : (D / vMax + ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax * vMax)) *
          (2 * aMax * vMax) = 2 * aMax * D + (vMax - v0) ^ 2 + (vMax - vf) ^ 2 := by
        field_simp [ha.ne', hv.ne']; ring
      rw [hmul, hmul2]
      have halg : (2 * vMax - v0 - vf) * (2 * vMax) =
          (2 * vMax ^ 2 - v0 ^ 2 - vf ^ 2) + (vMax - v0) ^ 2 + (vMax - vf) ^ 2 := by ring
      linarith
    have htmin_lt : tMin v0 vf aMax < ts := (tMin_le_tSatPos ha hv0 hvf).trans_lt hsat_lt
    have hdtrap : vMax * ts - ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax) = D := by
      rw [hts_def]; field_simp [ha.ne', hv.ne']; ring
    refine ⟨htmin_lt, ?_, ?_, ?_⟩
    · unfold dMax
      rw [ite_eq_right (not_le.mpr hsat_lt)]
      exact hdtrap
    · intro T hTmin hTlt
      unfold dMax
      split_ifs with hTtri
      · rw [dMax_tri_eq ha, div_lt_iff₀ (by positivity)]
        have hlo : -(2 * R) < v0 + vf + aMax * T := by
          have h1 : |vf - v0| ≤ aMax * T := by
            simpa only [mul_comm] using (div_le_iff₀ ha).mp hTmin
          linarith [two_mul_max_eq v0 vf]
        have hhi : v0 + vf + aMax * T < 2 * R := by
          have h1 : aMax * T ≤ 2 * vMax - v0 - vf := by
            simpa only [mul_comm] using (le_div_iff₀ ha).mp hTtri
          linarith
        have hsq : (v0 + vf + aMax * T) ^ 2 < (2 * R) ^ 2 := by nlinarith only [hlo, hhi]
        nlinarith only [hsq, hR2, hQ_def]
      · nlinarith only [hv, hTlt, hdtrap]
    · intro T hTge
      unfold dMax
      rw [ite_eq_right (not_le.mpr (hsat_lt.trans_le hTge))]
      nlinarith only [hv, hTge, hdtrap]

/-- **Attainment (`spec/position-state-1dof.md`).** For every state within the velocity limits,
there exists a valid motion of duration `tStar` covering `D`. -/
theorem exists_motion (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    ∃ v, Moves D v0 vf vMax aMax (tStar D v0 vf vMax aMax) v := by
  rcases lt_trichotomy D (dRamp v0 vf aMax) with hlt | heq | hgt
  · have hgt' : dRamp (-v0) (-vf) aMax < -D := by rw [dRamp_neg]; linarith
    obtain ⟨htmin, hdmax, -, -⟩ := tStar_pos_props hv ha (by simpa using hv0) (by simpa using hvf) hgt'
    have hm := moves_upperEnv hv ha (by simpa using hv0) (by simpa using hvf) htmin.le
    rw [hdmax, tStar_neg] at hm
    exact ⟨fun s => -upperEnv (-v0) (-vf) vMax aMax (tStar D v0 vf vMax aMax) s,
      by simpa only [neg_neg] using hm.neg⟩
  · have hts : tStar D v0 vf vMax aMax = tMin v0 vf aMax := by unfold tStar; simp [heq]
    rw [hts]
    have hm := moves_upperEnv hv ha hv0 hvf le_rfl
    rw [dMax_tMin ha hv0 hvf, ← heq] at hm
    exact ⟨_, hm⟩
  · obtain ⟨htmin, hdmax, -, -⟩ := tStar_pos_props hv ha hv0 hvf hgt
    have hm := moves_upperEnv hv ha hv0 hvf htmin.le
    rw [hdmax] at hm
    exact ⟨_, hm⟩

/-- **No valid motion is faster than `tStar`.** -/
theorem Moves.tStar_le (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (h : Moves D v0 vf vMax aMax T v) : tStar D v0 vf vMax aMax ≤ T := by
  obtain ⟨hTmin, hlo, hhi⟩ := h.allowed ha hv0 hvf
  rcases lt_trichotomy D (dRamp v0 vf aMax) with hlt | heq | hgt
  · have hgt' : dRamp (-v0) (-vf) aMax < -D := by rw [dRamp_neg]; linarith
    obtain ⟨-, -, hlt_dmax, -⟩ :=
      tStar_pos_props hv ha (by simpa using hv0) (by simpa using hvf) hgt'
    by_contra hcon
    have hTlt : T < tStar (-D) (-v0) (-vf) vMax aMax := by rw [tStar_neg]; exact not_le.mp hcon
    have hbad := hlt_dmax T (by rwa [tMin_neg]) hTlt
    unfold dMin at hlo
    linarith
  · have hts : tStar D v0 vf vMax aMax = tMin v0 vf aMax := by unfold tStar; simp [heq]
    rwa [hts]
  · obtain ⟨-, -, hlt_dmax, -⟩ := tStar_pos_props hv ha hv0 hvf hgt
    by_contra hcon
    have hbad := hlt_dmax T hTmin (not_le.mp hcon)
    linarith

/-- **Optimality (`spec/position-state-1dof.md`).** `tStar` is the least duration of any valid
motion from `(p0, v0)` to `(p0 + D, vf)` within `|v| ≤ vMax` and `|a| ≤ aMax`. -/
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax) :=
  ⟨exists_motion hv ha hv0 hvf, fun _ ⟨_, h⟩ => h.tStar_le hv ha hv0 hvf⟩

/-! ### Exact interval characterization of all feasible durations -/

private lemma tMin_le_tStar (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    tMin v0 vf aMax ≤ tStar D v0 vf vMax aMax := by
  obtain ⟨v, hm⟩ := exists_motion hv ha hv0 hvf
  exact (hm.allowed ha hv0 hvf).1

private lemma dMax_lt_iff (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hTstar : tStar D v0 vf vMax aMax ≤ T) :
    dMax v0 vf vMax aMax T < D ↔
      (v0 < 0 ∧ vf < 0 ∧ -((v0 ^ 2 + vf ^ 2) / (2 * aMax)) < D ∧ D ≤ dRamp v0 vf aMax ∧
        (-(v0 + vf) - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax < T ∧
        T < (-(v0 + vf) + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax) := by
  have hTmin : tMin v0 vf aMax ≤ T := (tMin_le_tStar hv ha hv0 hvf).trans hTstar
  have hdv : |vf - v0| ≤ aMax * T := by
    simpa only [mul_comm] using (div_le_iff₀ ha).mp hTmin
  constructor
  · intro hlt
    have hDle : D ≤ dRamp v0 vf aMax := by
      by_contra hgt
      obtain ⟨-, -, -, hge⟩ := tStar_pos_props hv ha hv0 hvf (not_le.mp hgt)
      linarith [hge T hTstar]
    have hDsat : D ≤ dSatPos v0 vf vMax aMax := hDle.trans (dRamp_le_dSatPos ha hv0 hvf)
    have hTtri : T ≤ (2 * vMax - v0 - vf) / aMax := by
      by_contra hbig
      have h1 : 2 * vMax - v0 - vf < aMax * T := by
        simpa only [mul_comm] using (div_lt_iff₀ ha).mp (not_le.mp hbig)
      have htrap : dMax v0 vf vMax aMax T =
          vMax * T - ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax) := by
        unfold dMax; exact ite_eq_right hbig
      have hge : dSatPos v0 vf vMax aMax ≤ dMax v0 vf vMax aMax T := by
        rw [htrap]; unfold dSatPos
        rw [le_sub_iff_add_le, ← add_div, div_le_iff₀ (by positivity)]
        nlinarith
      linarith
    have htri_val : ((v0 + vf + aMax * T) ^ 2 - 2 * (v0 ^ 2 + vf ^ 2)) / (4 * aMax) < D := by
      unfold dMax at hlt
      rw [ite_eq_left hTtri, dMax_tri_eq ha] at hlt
      exact hlt
    have hquad : (v0 + vf + aMax * T) ^ 2 < 4 * ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D) := by
      rw [div_lt_iff₀ (by positivity)] at htri_val
      linarith
    set Q := (v0 ^ 2 + vf ^ 2) / 2 + aMax * D with hQ_def
    have hQpos : 0 < Q := by nlinarith [sq_nonneg (v0 + vf + aMax * T)]
    have hDlow : -((v0 ^ 2 + vf ^ 2) / (2 * aMax)) < D := by
      rw [neg_lt, lt_div_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)]
      linarith
    set R := Real.sqrt Q with hR_def
    have hRpos : 0 < R := Real.sqrt_pos.mpr hQpos
    have hR2 : R ^ 2 = Q := Real.sq_sqrt hQpos.le
    have hband : -(2 * R) < v0 + vf + aMax * T ∧ v0 + vf + aMax * T < 2 * R := by
      have h1 : |v0 + vf + aMax * T| ^ 2 < (2 * R) ^ 2 := by
        rw [sq_abs]; nlinarith [hR2]
      exact abs_lt.mp ((pow_lt_pow_iff_left₀ (abs_nonneg (v0 + vf + aMax * T))
        (by positivity : (0 : ℝ) ≤ 2 * R) two_ne_zero).mp h1)
    have hQle : Q ≤ max v0 vf ^ 2 := by
      have hkey := aMax_dRamp_add_sq ha v0 vf
      nlinarith [mul_le_mul_of_nonneg_left hDle ha.le]
    have hRle_abs : R ≤ |max v0 vf| := by
      exact (pow_le_pow_iff_left₀ hRpos.le (abs_nonneg _) two_ne_zero).mp (by rw [sq_abs, hR2]; exact hQle)
    have hmax_neg : max v0 vf < 0 := by
      by_contra hnonneg
      have hge0 : 0 ≤ max v0 vf := not_lt.mp hnonneg
      rw [abs_of_nonneg hge0] at hRle_abs
      have hlo : 2 * max v0 vf ≤ v0 + vf + aMax * T := by linarith [two_mul_max_eq v0 vf]
      linarith [hband.2]
    have hv0neg : v0 < 0 := lt_of_le_of_lt (le_max_left _ _) hmax_neg
    have hvfneg : vf < 0 := lt_of_le_of_lt (le_max_right _ _) hmax_neg
    refine ⟨hv0neg, hvfneg, hDlow, hDle, ?_, ?_⟩
    · rw [div_lt_iff₀ ha]; linarith [hband.1]
    · rw [lt_div_iff₀ ha]; linarith [hband.2]
  · rintro ⟨hv0neg, hvfneg, hDlow, hDle, hT1, hT2⟩
    set Q := (v0 ^ 2 + vf ^ 2) / 2 + aMax * D with hQ_def
    have hQpos : 0 < Q := by
      rw [neg_lt, lt_div_iff₀ (by positivity : (0 : ℝ) < 2 * aMax)] at hDlow
      linarith
    set R := Real.sqrt Q with hR_def
    have hRpos : 0 < R := Real.sqrt_pos.mpr hQpos
    have hR2 : R ^ 2 = Q := Real.sq_sqrt hQpos.le
    have hQle : Q ≤ max v0 vf ^ 2 := by
      have hkey := aMax_dRamp_add_sq ha v0 vf
      nlinarith [mul_le_mul_of_nonneg_left hDle ha.le]
    have hRleV : R ≤ vMax := by
      have hmax_le : |max v0 vf| ≤ vMax := by
        rcases le_total v0 vf with h | h
        · rwa [max_eq_right h]
        · rwa [max_eq_left h]
      have hsq : max v0 vf ^ 2 ≤ vMax ^ 2 := by
        have := mul_self_le_mul_self (abs_nonneg _) hmax_le
        simpa only [sq, abs_mul_abs_self] using this
      exact (pow_le_pow_iff_left₀ hRpos.le hv.le two_ne_zero).mp (hR2 ▸ hQle.trans hsq)
    have hTtri : T ≤ (2 * vMax - v0 - vf) / aMax := by
      have h1 : T < (-(v0 + vf) + 2 * R) / aMax := hT2
      have h2 : (-(v0 + vf) + 2 * R) / aMax ≤ (2 * vMax - v0 - vf) / aMax :=
        div_le_div_of_nonneg_right (by linarith) ha.le
      exact h1.le.trans h2
    unfold dMax
    rw [ite_eq_left hTtri, dMax_tri_eq ha, div_lt_iff₀ (by positivity)]
    have h1 : -(2 * R) < v0 + vf + aMax * T := by
      have := (div_lt_iff₀ ha).mp hT1; linarith
    have h2 : v0 + vf + aMax * T < 2 * R := by
      have := (lt_div_iff₀ ha).mp hT2; linarith
    nlinarith [hR2]

/-- **Exact characterization of all feasible durations (`spec/position-state-1dof.md`).**
A motion of duration `T` exists if and only if `T ≥ tStar` and `T` does not lie in the open
blocked interval `(T1, T2)` (which can occur only when `v0` and `vf` have the same strict sign). -/
theorem exists_motion_iff (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    (∃ v, Moves D v0 vf vMax aMax T v) ↔ FeasibleDuration D v0 vf vMax aMax T := by
  rw [exists_motion_iff_envelopes hv ha hv0 hvf]
  constructor
  · intro ⟨hTmin, hlo, hhi⟩
    have hm : ∃ v, Moves D v0 vf vMax aMax T v :=
      (exists_motion_iff_envelopes hv ha hv0 hvf).mpr ⟨hTmin, hlo, hhi⟩
    obtain ⟨v, hmv⟩ := hm
    have hTstar : tStar D v0 vf vMax aMax ≤ T := hmv.tStar_le hv ha hv0 hvf
    refine ⟨hTstar, ?_, ?_⟩
    · intro hblk
      have hTstar' : tStar (-D) (-v0) (-vf) vMax aMax ≤ T := by rwa [tStar_neg]
      have hlt := (dMax_lt_iff hv ha (by simpa using hv0) (by simpa using hvf) hTstar').mpr ?_
      · unfold dMin at hlo; linarith
      · refine ⟨by linarith [hblk.1], by linarith [hblk.2.1], ?_, ?_, ?_, ?_⟩
        · have : ((-v0) ^ 2 + (-vf) ^ 2) / (2 * aMax) = (v0 ^ 2 + vf ^ 2) / (2 * aMax) := by ring
          rw [this]; linarith [hblk.2.2.2.1]
        · rw [dRamp_neg]; linarith [hblk.2.2.1]
        · convert hblk.2.2.2.2.1 using 2; ring_nf
        · convert hblk.2.2.2.2.2 using 2; ring_nf
    · intro hblk
      have hlt := (dMax_lt_iff hv ha hv0 hvf hTstar).mpr hblk
      linarith
  · intro ⟨hTstar, hnob1, hnob2⟩
    have hTmin : tMin v0 vf aMax ≤ T := (tMin_le_tStar hv ha hv0 hvf).trans hTstar
    refine ⟨hTmin, ?_, ?_⟩
    · by_contra hbad
      have hTstar' : tStar (-D) (-v0) (-vf) vMax aMax ≤ T := by rwa [tStar_neg]
      have hlt : dMax (-v0) (-vf) vMax aMax T < -D := by
        unfold dMin at hbad; linarith [not_le.mp hbad]
      have hblk := (dMax_lt_iff hv ha (by simpa using hv0) (by simpa using hvf) hTstar').mp hlt
      apply hnob1
      refine ⟨by linarith [hblk.1], by linarith [hblk.2.1], ?_, ?_, ?_, ?_⟩
      · rw [dRamp_neg] at hblk; linarith [hblk.2.2.2.1]
      · have : ((-v0) ^ 2 + (-vf) ^ 2) / (2 * aMax) = (v0 ^ 2 + vf ^ 2) / (2 * aMax) := by ring
        rw [this] at hblk; linarith [hblk.2.2.1]
      · convert hblk.2.2.2.2.1 using 2; ring_nf
      · convert hblk.2.2.2.2.2 using 2; ring_nf
    · by_contra hbad
      exact hnob2 ((dMax_lt_iff hv ha hv0 hvf hTstar).mp (not_le.mp hbad))

end Trajectories.PositionState1D
