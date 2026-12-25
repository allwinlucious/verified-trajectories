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

All of it is the case of equal limits in both directions of `Ramp`, whose formulas are written out here.
-/
import Trajectories.Ramp

namespace Trajectories.PositionState1D

open MeasureTheory intervalIntegral Set
open Ramp (Limits)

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

/-- Greatest displacement in the time `T` (valid for `T ≥ tMin v0 vf aMax`). -/
noncomputable def dMax (v0 vf vMax aMax T : ℝ) : ℝ :=
  if T ≤ (2 * vMax - v0 - vf) / aMax then
    aMax * T ^ 2 / 4 + (v0 + vf) * T / 2 - (vf - v0) ^ 2 / (4 * aMax)
  else
    vMax * T - ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax)

/-- Least displacement in the time `T` (valid for `T ≥ tMin v0 vf aMax`). -/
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

/-! ### Symmetries -/

private lemma tMin_neg (v0 vf aMax : ℝ) : tMin (-v0) (-vf) aMax = tMin v0 vf aMax := by
  simp only [tMin, neg_sub_neg, abs_sub_comm]

private lemma dRamp_neg (v0 vf aMax : ℝ) : dRamp (-v0) (-vf) aMax = -dRamp v0 vf aMax := by
  simp only [dRamp, neg_sub_neg, abs_sub_comm]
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
  rw [show dRamp vf v0 aMax = dRamp v0 vf aMax by simp only [dRamp, add_comm, abs_sub_comm],
    show tMin vf v0 aMax = tMin v0 vf aMax by simp only [tMin, abs_sub_comm],
    show dSatPos vf v0 vMax aMax = dSatPos v0 vf vMax aMax by unfold dSatPos; ring,
    show dSatNeg vf v0 vMax aMax = dSatNeg v0 vf vMax aMax by unfold dSatNeg; ring]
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

/-! ### The formulas of `Ramp` with equal limits -/

section Symmetric

variable (hv : 0 < vMax) (ha : 0 < aMax)

private lemma level_eq :
    Ramp.level (.symmetric vMax aMax hv ha) D v0 vf = aMax * D + (v0 ^ 2 + vf ^ 2) / 2 := by
  unfold Ramp.level Limits.symmetric
  field_simp
  ring

private lemma tMin_eq : Ramp.tMin (.symmetric vMax aMax hv ha) v0 vf = tMin v0 vf aMax := by
  show max ((vf - v0) / aMax) ((v0 - vf) / aMax) = |vf - v0| / aMax
  rw [max_div_div_right ha.le, abs_eq_max_neg, neg_sub]

private lemma direct_eq : Ramp.direct (.symmetric vMax aMax hv ha) v0 vf = dRamp v0 vf aMax := by
  rw [Ramp.direct, tMin_eq, tMin, dRamp]
  field_simp

private lemma most_eq (T : ℝ) :
    Ramp.most (.symmetric vMax aMax hv ha) v0 vf T = dMax v0 vf vMax aMax T := by
  have e : Ramp.peak (.symmetric vMax aMax hv ha) v0 vf T = (v0 + vf + aMax * T) / 2 := by
    unfold Ramp.peak Limits.symmetric
    field_simp
    ring
  show Ramp.area _ v0 vf T (min vMax (Ramp.peak _ v0 vf T)) = _
  rw [e, dMax]
  unfold Ramp.area Limits.symmetric
  split_ifs with h <;> rw [le_div_iff₀ ha] at h
  · rw [min_eq_right (by linarith)]
    field_simp
    ring
  · rw [min_eq_left (by linarith)]
    field_simp
    ring

private lemma reach_eq (hq : 0 < aMax * D + (v0 ^ 2 + vf ^ 2) / 2) :
    Ramp.reach (.symmetric vMax aMax hv ha) D v0 vf =
      if D ≤ dSatPos v0 vf vMax aMax then
        (2 * Real.sqrt (aMax * D + (v0 ^ 2 + vf ^ 2) / 2) - v0 - vf) / aMax
      else
        D / vMax + ((vMax - v0) ^ 2 + (vMax - vf) ^ 2) / (2 * aMax * vMax) := by
  have sat : D ≤ dSatPos v0 vf vMax aMax ↔ √(aMax * D + (v0 ^ 2 + vf ^ 2) / 2) ≤ vMax := by
    rw [Real.sqrt_le_left hv.le, dSatPos, le_div_iff₀ (by positivity)]
    constructor <;> intro <;> linarith
  have r0 := Real.sqrt_pos.2 hq
  have r2 := Real.sq_sqrt hq.le
  unfold Ramp.reach
  rw [level_eq]
  show (D + (min vMax _ - v0) ^ 2 / (2 * aMax) + (min vMax _ - vf) ^ 2 / (2 * aMax)) / min vMax _ = _
  set r := √(aMax * D + (v0 ^ 2 + vf ^ 2) / 2)
  split_ifs with h
  · rw [min_eq_right (sat.1 h)]
    field_simp
    linear_combination -2 * r2
  · rw [min_eq_left (not_le.1 fun k => h (sat.2 k)).le]
    field_simp
    ring

private lemma leave_eq : Ramp.leave (.symmetric vMax aMax hv ha) D v0 vf =
    (-(v0 + vf) - 2 * √((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax := by
  rw [Ramp.leave, level_eq, add_comm (aMax * D)]
  unfold Limits.symmetric
  ring

private lemma tStar_eq : Ramp.tStar (.symmetric vMax aMax hv ha) D v0 vf = tStar D v0 vf vMax aMax := by
  have beyond {D v0 vf : ℝ} (h : dRamp v0 vf aMax < D) :
      Ramp.reach (.symmetric vMax aMax hv ha) D v0 vf = tStar D v0 vf vMax aMax := by
    have q := (sq_nonneg _).trans_lt (Ramp.direct_lt_iff.1 ((direct_eq hv ha).trans_lt h))
    rw [level_eq] at q
    rw [reach_eq hv ha q, tStar, ite_eq_right h.ne', ite_eq_left h]
  unfold Ramp.tStar
  rw [direct_eq, tMin_eq, Limits.mirror_symmetric]
  split_ifs with h k
  · rw [tStar, ite_eq_left h]
  · exact beyond k
  · rw [beyond, tStar_neg]
    rw [dRamp_neg]
    exact neg_lt_neg (lt_of_le_of_ne (not_lt.1 k) h)

end Symmetric

private lemma moves_iff (hv : 0 < vMax) (ha : 0 < aMax) : (∃ v, Moves D v0 vf vMax aMax T v) ↔
    ∃ v, Ramp.Moves (.symmetric vMax aMax hv ha) D v0 vf T v :=
  exists_congr fun _ => (Ramp.moves_symmetric_iff hv ha).symm

/-! ### The theorems -/

/-- **Envelope characterization of feasible durations.** A motion of duration `T` exists if and only
if `T ≥ tMin` and `dMin T ≤ D ≤ dMax T`. -/
theorem exists_motion_iff_envelopes (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    (∃ v, Moves D v0 vf vMax aMax T v) ↔
      tMin v0 vf aMax ≤ T ∧ dMin v0 vf vMax aMax T ≤ D ∧ D ≤ dMax v0 vf vMax aMax T := by
  rw [moves_iff hv ha, Ramp.exists_moves_iff (abs_le.1 hv0) (abs_le.1 hvf), Ramp.least,
    Limits.mirror_symmetric, tMin_eq, most_eq, most_eq, dMin]

/-- **Optimality (`spec/position-state-1dof.md`).** `tStar` is the least duration of any valid
motion from `(p0, v0)` to `(p0 + D, vf)` within `|v| ≤ vMax` and `|a| ≤ aMax`. -/
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax) := by
  simp_rw [moves_iff hv ha, ← tStar_eq hv ha]
  exact Ramp.fastest_isLeast (abs_le.1 hv0) (abs_le.1 hvf)

/-- **Attainment (`spec/position-state-1dof.md`).** For every state within the velocity limits,
there exists a valid motion of duration `tStar` covering `D`. -/
theorem exists_motion (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    ∃ v, Moves D v0 vf vMax aMax (tStar D v0 vf vMax aMax) v :=
  (fastest_isLeast hv ha hv0 hvf).1

/-- The gap of `Ramp`, from `tStar` on. -/
private lemma mem_gap_iff (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax)
    (hT : tStar D v0 vf vMax aMax ≤ T) :
    T ∈ Ramp.gap (.symmetric vMax aMax hv ha) D v0 vf ↔
      (v0 < 0 ∧ vf < 0 ∧ -((v0 ^ 2 + vf ^ 2) / (2 * aMax)) < D ∧ D ≤ dRamp v0 vf aMax ∧
        (-(v0 + vf) - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax < T ∧
        T < (-(v0 + vf) + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax) := by
  have hq : 0 < aMax * D + (v0 ^ 2 + vf ^ 2) / 2 ↔ -((v0 ^ 2 + vf ^ 2) / (2 * aMax)) < D := by
    rw [neg_lt, lt_div_iff₀ (by positivity)]
    constructor <;> intro <;> linarith
  have right (hD : D ≤ dRamp v0 vf aMax) (q : 0 < aMax * D + (v0 ^ 2 + vf ^ 2) / 2) :
      Ramp.reach (.symmetric vMax aMax hv ha) D v0 vf =
        (-(v0 + vf) + 2 * √((v0 ^ 2 + vf ^ 2) / 2 + aMax * D)) / aMax := by
    have m : max v0 vf ^ 2 ≤ vMax ^ 2 := by
      rcases max_choice v0 vf with e | e <;> rw [e]
      · exact sq_le_sq' (abs_le.1 hv0).1 (abs_le.1 hv0).2
      · exact sq_le_sq' (abs_le.1 hvf).1 (abs_le.1 hvf).2
    have l := not_lt.1 fun n => not_lt.2 (hD.trans (direct_eq hv ha).ge) (Ramp.direct_lt_iff.2 n)
    rw [level_eq] at l
    rw [reach_eq hv ha q, ite_eq_left, add_comm (aMax * D)]
    · ring
    · rw [dSatPos, le_div_iff₀ (by positivity)]
      linarith
  constructor
  · intro g
    obtain ⟨s0, sf, hD⟩ :=
      Ramp.gap_signs (abs_le.1 hv0) (abs_le.1 hvf) ((tStar_eq hv ha).trans_le hT) g
    obtain ⟨q, l, r⟩ := g
    rw [direct_eq] at hD
    rw [level_eq] at q
    rw [leave_eq] at l
    rw [right hD q] at r
    exact ⟨s0, sf, hq.1 q, hD, l, r⟩
  · rintro ⟨-, -, q, hD, l, r⟩
    refine ⟨?_, ?_, ?_⟩
    · rw [level_eq]; exact hq.2 q
    · rwa [leave_eq]
    · rwa [right hD (hq.2 q)]

/-- **Exact characterization of all feasible durations (`spec/position-state-1dof.md`).**
A motion of duration `T` exists if and only if `T ≥ tStar` and `T` does not lie in the open
blocked interval `(T1, T2)` (which can occur only when `v0` and `vf` have the same strict sign). -/
theorem exists_motion_iff (hv : 0 < vMax) (ha : 0 < aMax)
    (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    (∃ v, Moves D v0 vf vMax aMax T v) ↔ FeasibleDuration D v0 vf vMax aMax T := by
  have least := fastest_isLeast (D := D) hv ha hv0 hvf
  have start : tMin v0 vf aMax ≤ tStar D v0 vf vMax aMax :=
    ((exists_motion_iff_envelopes hv ha hv0 hvf).1 least.1).1
  have gaps := (moves_iff hv ha).trans
    (Ramp.exists_moves_iff_gaps (D := D) (T := T) (abs_le.1 hv0) (abs_le.1 hvf))
  rw [tMin_eq, Limits.mirror_symmetric] at gaps
  have key (hT : tStar D v0 vf vMax aMax ≤ T) := gaps.trans (and_congr Iff.rfl (and_congr
    (mem_gap_iff hv ha hv0 hvf hT).not (mem_gap_iff (D := -D) (v0 := -v0) (vf := -vf) hv ha
      (by rwa [abs_neg]) (by rwa [abs_neg]) (by rwa [tStar_neg])).not))
  simp only [dRamp_neg, neg_sq, neg_lt_zero, neg_lt_neg_iff, neg_le_neg_iff, mul_neg,
    ← sub_eq_add_neg, show -(-v0 - vf) = v0 + vf by ring] at key
  refine ⟨fun h => ?_, fun ⟨hT, h1, h2⟩ => (key hT).2 ⟨start.trans hT, h2, ?_⟩⟩
  · obtain ⟨-, h2, h1⟩ := (key (least.2 h)).1 h
    exact ⟨least.2 h, fun ⟨p, q, r, s, t⟩ => h1 ⟨p, q, s, r, t⟩, h2⟩
  · exact fun ⟨p, q, s, r, t⟩ => h1 ⟨p, q, r, s, t⟩

end Trajectories.PositionState1D
