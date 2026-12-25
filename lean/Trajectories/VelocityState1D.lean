/-
Time-optimal velocity control of one axis from any start state `(v0, a0)` to any target `(vf, af)`
under acceleration and jerk limits (velocity from any state, spec/velocity-state-1dof.md).

With `|a0|, |af| ≤ aMax`, `aMax > 0`, `j > 0`, a motion of duration `T` is its acceleration `a` on
`[0, T]` with `a 0 = a0`, `a T = af`, `|a| ≤ aMax`, `|a s - a r| ≤ j * |s - r|`, and
`v0 + ∫₀ᵀ a = vf` (no velocity limit).

Any admissible motion on `[0, T]` satisfies `T ≥ |af - a0| / j` and lies pointwise between the two
piecewise-linear envelopes
  `H_T(s) = max (-aMax) (max (a0 - j * s) (af - j * (T - s)))`
  `G_T(s) = min aMax    (min (a0 + j * s) (af + j * (T - s)))`.
Integrating `G_T` and `H_T` in closed form yields `tStar`, attained by `G_{tStar}` or `H_{tStar}`.

This is `PositionState1D` one derivative higher: acceleration plays velocity, jerk plays acceleration, and
`vf - v0` plays the distance. Both are the case of equal limits in both directions of `Ramp`.
-/
import Trajectories.Brake
import Trajectories.PositionState1D

namespace Trajectories.VelocityState1D

open MeasureTheory intervalIntegral Set

/-- An admissible velocity transition over `[0, T]` from `(v0, a0)` to `(vf, af)` under
`|a| ≤ aMax` and `|jerk| ≤ j` (stated without derivatives as a Lipschitz bound on `a`). -/
def Motion (v0 a0 vf af aMax j T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = a0 ∧ a T = af ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r|) ∧
    v0 + ∫ s in (0)..T, a s = vf

/-- Upper acceleration envelope for duration `T` between `a0` and `af`. -/
noncomputable def G (a0 af aMax j T s : ℝ) : ℝ :=
  min aMax (min (a0 + j * s) (af + j * (T - s)))

/-- Lower acceleration envelope for duration `T` between `a0` and `af`. -/
noncomputable def H (a0 af aMax j T s : ℝ) : ℝ :=
  max (-aMax) (max (a0 - j * s) (af - j * (T - s)))

/-- Velocity change of the direct full-jerk ramp from `a0` to `af` in time `|af - a0| / j`. -/
noncomputable def dvDirect (a0 af j : ℝ) : ℝ :=
  (a0 + af) * |af - a0| / (2 * j)

/-- Closed-form optimal duration when `vf - v0 > dvDirect a0 af j` (upper envelope `G`). -/
noncomputable def tStarPos (dv a0 af aMax j : ℝ) : ℝ :=
  let q := j * dv + (a0 ^ 2 + af ^ 2) / 2
  if q ≤ aMax ^ 2 then
    (2 * Real.sqrt q - a0 - af) / j
  else
    dv / aMax + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j * aMax)

/-- Closed-form least duration from `(v0, a0)` to `(vf, af)` under `|a| ≤ aMax` and `|jerk| ≤ j`. -/
noncomputable def tStar (v0 a0 vf af aMax j : ℝ) : ℝ :=
  let dv := vf - v0
  let dv0 := dvDirect a0 af j
  if dv = dv0 then |af - a0| / j
  else if dv0 < dv then tStarPos dv a0 af aMax j
  else tStarPos (-dv) (-a0) (-af) aMax j

variable {v0 a0 vf af aMax j T : ℝ} {a : ℝ → ℝ}

/-! ### The ramp problem with equal limits -/

private lemma motion_iff :
    Motion v0 a0 vf af aMax j T a ↔ PositionState1D.Moves (vf - v0) a0 af aMax j T a := by
  unfold Motion PositionState1D.Moves
  rw [eq_sub_iff_add_eq']

private lemma ramp_iff (ha : 0 < aMax) (hj : 0 < j) : (∃ a, Motion v0 a0 vf af aMax j T a) ↔
    ∃ a, Ramp.Moves (.symmetric aMax j ha hj) (vf - v0) a0 af T a :=
  exists_congr fun _ => motion_iff.trans (Ramp.moves_symmetric_iff ha hj).symm

private lemma dvDirect_neg : dvDirect (-a0) (-af) j = -dvDirect a0 af j := by
  unfold dvDirect
  rw [neg_sub_neg, abs_sub_comm]
  ring

/-- Negating the state `(v0, a0, vf, af)` leaves `tStar` unchanged. -/
theorem tStar_mirror :
    tStar (-v0) (-a0) (-vf) (-af) aMax j = tStar v0 a0 vf af aMax j := by
  unfold tStar
  have hdv : -vf - -v0 = -(vf - v0) := by ring
  have habs : |-af - -a0| = |af - a0| := by rw [neg_sub_neg, abs_sub_comm]
  rw [hdv, dvDirect_neg, habs]
  dsimp only
  rcases lt_trichotomy (vf - v0) (dvDirect a0 af j) with k | k | k
  · simp only [neg_inj, k.ne, neg_lt_neg_iff, k, k.not_gt, ite_true, ite_false]
  · simp only [k, ite_true]
  · simp only [neg_inj, k.ne', neg_lt_neg_iff, k, k.not_gt, ite_true, ite_false, neg_neg]

private lemma tStar_eq (hj : 0 < j) :
    tStar v0 a0 vf af aMax j = PositionState1D.tStar (vf - v0) a0 af aMax j := by
  have beyond {v0 a0 vf af : ℝ} (h : dvDirect a0 af j < vf - v0) :
      tStar v0 a0 vf af aMax j = PositionState1D.tStar (vf - v0) a0 af aMax j := by
    have sat : vf - v0 ≤ PositionState1D.dSatPos a0 af aMax j ↔
        j * (vf - v0) + (a0 ^ 2 + af ^ 2) / 2 ≤ aMax ^ 2 := by
      rw [PositionState1D.dSatPos, le_div_iff₀ (by positivity)]
      constructor <;> intro <;> linarith
    unfold tStar PositionState1D.tStar tStarPos
    simp only [show PositionState1D.dRamp a0 af j = dvDirect a0 af j from rfl, h.ne', h, sat, ite_true,
      ite_false]
  rcases lt_trichotomy (vf - v0) (dvDirect a0 af j) with k | k | k
  · rw [← tStar_mirror, beyond (by rw [dvDirect_neg]; linarith), ← PositionState1D.tStar_neg]
    congr 1 <;> ring
  · rw [tStar, PositionState1D.tStar, ite_eq_left k,
      ite_eq_left (show _ = PositionState1D.dRamp a0 af j from k), PositionState1D.tMin]
  · exact beyond k

/-! ### Main theorems -/

/-- **Time optimality (spec/velocity-state-1dof.md).** `tStar` is the least duration of any
admissible motion from `(v0, a0)` to `(vf, af)` under `|a| ≤ aMax` and `|jerk| ≤ j`. -/
theorem fastest_isLeast (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsLeast {T | ∃ a, Motion v0 a0 vf af aMax j T a} (tStar v0 a0 vf af aMax j) := by
  simp_rw [motion_iff, tStar_eq hj]
  exact PositionState1D.fastest_isLeast ha hj ha0 haf

/-- **Attainment.** From any `(v0, a0)` to any `(vf, af)` with `|a0|, |af| ≤ aMax`, a motion
within the acceleration and jerk limits exists with duration `tStar`. -/
theorem exists_motion (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    ∃ a, Motion v0 a0 vf af aMax j (tStar v0 a0 vf af aMax j) a :=
  (fastest_isLeast ha hj ha0 haf).1

/-- At rest with zero accelerations and `v0 = vf`, `tStar = 0`. -/
theorem tStar_self_zero : tStar v0 0 v0 0 aMax j = 0 := by
  simp [tStar, dvDirect]

/-- With zero start and target accelerations, `tStar` equals the S-curve optimum `Jerk1D.tStar`. -/
theorem tStar_zero_accel (ha : 0 < aMax) (hj : 0 < j) :
    tStar v0 0 vf 0 aMax j = Jerk1D.tStar |vf - v0| aMax j := by
  rw [Jerk1D.tStar, ← PositionState1D.tStar_rest (abs_nonneg _) ha hj, tStar_eq hj]
  rcases abs_choice (vf - v0) with e | e <;> rw [e]
  simpa only [neg_zero] using (PositionState1D.tStar_neg (vf - v0) 0 0 aMax j).symm

/-! ### All feasible durations (spec/many-axes-modes.md, velocity control in a group) -/

/-- **A motion of duration `T` exists exactly when `T` is long enough to join the accelerations and `vf - v0`
lies between the integrals of the two envelopes.** -/
theorem exists_motion_iff (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    (∃ a, Motion v0 a0 vf af aMax j T a) ↔
      |af - a0| / j ≤ T ∧ (∫ s in (0)..T, H a0 af aMax j T s) ≤ vf - v0 ∧
        vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s := by
  have e : Ramp.tMin (.symmetric aMax j ha hj) a0 af = |af - a0| / j := by
    show max ((af - a0) / j) ((a0 - af) / j) = _
    rw [max_div_div_right hj.le, abs_eq_max_neg, neg_sub]
  rw [ramp_iff ha hj, Ramp.exists_moves_iff (abs_le.1 ha0) (abs_le.1 haf), e]
  refine and_congr_right fun hT => ?_
  rw [← Ramp.integral_lower (abs_le.1 ha0).1 (abs_le.1 haf).1 (e.trans_le hT),
    ← Ramp.integral_upper (abs_le.1 ha0).2 (abs_le.1 haf).2 (e.trans_le hT)]
  rfl

/-- Every motion satisfies the minimum duration and lies between the two envelopes. -/
theorem Motion.allowed (hj : 0 < j) (h : Motion v0 a0 vf af aMax j T a) :
    |af - a0| / j ≤ T ∧
      (∫ s in (0)..T, H a0 af aMax j T s) ≤ vf - v0 ∧
      vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s := by
  obtain ⟨hT, h0, hend, hb, -, hvel⟩ := id h
  have b0 := hb 0 ⟨le_rfl, hT⟩
  have bT := hb T ⟨hT, le_rfl⟩
  rw [h0] at b0
  rw [hend] at bT
  rcases ((abs_nonneg _).trans b0).eq_or_lt with rfl | ha
  · -- without any acceleration everything is zero
    obtain rfl := abs_nonpos_iff.1 b0
    obtain rfl := abs_nonpos_iff.1 bT
    have zero {f : ℝ → ℝ} (hf : ∀ s ∈ Icc 0 T, f s = 0) : ∫ s in (0)..T, f s = 0 := by
      rw [integral_congr (g := fun _ => 0) fun s hs => hf s (uIcc_of_le hT ▸ hs)]
      simp
    rw [zero fun s hs => abs_nonpos_iff.1 (hb s hs), add_zero] at hvel
    have low : ∀ s ∈ Icc 0 T, H 0 0 0 j T s = 0 := fun s hs => by
      simp [H, mul_nonneg hj.le hs.1, mul_nonneg hj.le (sub_nonneg.2 hs.2)]
    have high : ∀ s ∈ Icc 0 T, G 0 0 0 j T s = 0 := fun s hs => by
      simp [G, mul_nonneg hj.le hs.1, mul_nonneg hj.le (sub_nonneg.2 hs.2)]
    rw [zero low, zero high]
    simp [hvel, hT]
  · exact (exists_motion_iff ha hj b0 bT).1 ⟨a, h⟩

/-- When `vf = af = 0`, `tStar` is the least duration in `Brake.Allowed`, hence equals
`Brake.optimal_stop`'s optimal stop time. -/
theorem tStar_brake_isLeast (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) :
    IsLeast {T | Brake.Allowed v0 a0 aMax j T} (tStar v0 a0 0 0 aMax j) := by
  have h0 : |(0 : ℝ)| ≤ aMax := by simpa using ha.le
  convert fastest_isLeast (v0 := v0) (vf := 0) ha hj ha0 h0 using 3 with T
  rw [exists_motion_iff ha hj ha0 h0]
  simp [Brake.Allowed, G, H, Brake.G, Brake.H]

/-- The set of feasible durations of velocity control is closed. -/
theorem feasible_closed (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsClosed {T | ∃ a, Motion v0 a0 vf af aMax j T a} := by
  simp_rw [ramp_iff ha hj]
  exact Ramp.durations_closed (abs_le.1 ha0) (abs_le.1 haf)

/-- **Every long enough duration is feasible** (the common-duration argument for velocity control). -/
theorem eventually_exists_motion (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (haf : |af| ≤ aMax) : ∃ B, ∀ T ≥ B, ∃ a, Motion v0 a0 vf af aMax j T a := by
  simp_rw [ramp_iff ha hj]
  exact Ramp.eventually_moves (abs_le.1 ha0) (abs_le.1 haf)

/-- The three durations at which `∫ G_T` can equal `dv`: two from the triangle, one from the trapezoid. -/
noncomputable def contactTimes (dv a0 af aMax j : ℝ) : Finset ℝ :=
  {(2 * Real.sqrt (j * dv + (a0 ^ 2 + af ^ 2) / 2) - a0 - af) / j,
    (-(2 * Real.sqrt (j * dv + (a0 ^ 2 + af ^ 2) / 2)) - a0 - af) / j,
    (dv + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j)) / aMax}

/-- The candidate boundaries of the feasible durations in velocity control. -/
noncomputable def candidates (v0 a0 vf af aMax j : ℝ) : Finset ℝ :=
  insert (|af - a0| / j)
    (contactTimes (vf - v0) a0 af aMax j ∪ contactTimes (-(vf - v0)) (-a0) (-af) aMax j)

/-- The two ends of a gap are contact times. -/
private lemma mem_contactTimes (ha : 0 < aMax) (hj : 0 < j) {dv : ℝ}
    (h : 0 < Ramp.level (.symmetric aMax j ha hj) dv a0 af ∧
      (T = Ramp.leave (.symmetric aMax j ha hj) dv a0 af ∨
        T = Ramp.reach (.symmetric aMax j ha hj) dv a0 af)) : T ∈ contactTimes dv a0 af aMax j := by
  have e : Ramp.level (.symmetric aMax j ha hj) dv a0 af = j * dv + (a0 ^ 2 + af ^ 2) / 2 := by
    unfold Ramp.level Ramp.Limits.symmetric
    field_simp
    ring
  unfold Ramp.leave Ramp.reach at h
  rw [e] at h
  obtain ⟨q, h⟩ := h
  have r0 := Real.sqrt_pos.2 q
  have r2 := Real.sq_sqrt q.le
  simp only [contactTimes, Finset.mem_insert, Finset.mem_singleton]
  simp only [Ramp.Limits.symmetric] at h
  set r := √(j * dv + (a0 ^ 2 + af ^ 2) / 2)
  rcases h with rfl | rfl
  · right; left
    ring
  rcases le_total aMax r with k | k
  · right; right
    rw [min_eq_left k]
    ring
  · left
    rw [min_eq_right k]
    field_simp
    linear_combination -2 * r2

/-- **Every boundary of the feasible set of velocity control is one of at most seven explicit durations:**
`|af - a0| / j` or a duration at which an envelope integral equals `vf - v0`. -/
theorem frontier_feasible_subset_candidates (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (haf : |af| ≤ aMax) :
    frontier {T | ∃ a, Motion v0 a0 vf af aMax j T a} ⊆ candidates v0 a0 vf af aMax j := by
  intro T hT
  simp_rw [ramp_iff ha hj] at hT
  have := Ramp.frontier_durations (abs_le.1 ha0) (abs_le.1 haf) hT
  rw [Ramp.Limits.mirror_symmetric] at this
  simp only [candidates, Finset.coe_insert, Finset.coe_union, mem_insert_iff, mem_union,
    Finset.mem_coe]
  refine this.imp (fun h => ?_) (.imp (mem_contactTimes ha hj) (mem_contactTimes ha hj))
  rw [h]
  show max ((af - a0) / j) ((a0 - af) / j) = _
  rw [max_div_div_right hj.le, abs_eq_max_neg, neg_sub]

end Trajectories.VelocityState1D
