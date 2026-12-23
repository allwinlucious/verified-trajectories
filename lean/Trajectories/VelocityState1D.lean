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
-/
import Trajectories.Brake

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

/-! ### Symmetry and elementary algebra -/

private lemma Motion.neg (h : Motion v0 a0 vf af aMax j T a) :
    Motion (-v0) (-a0) (-vf) (-af) aMax j T (fun s => -a s) := by
  obtain ⟨hT, h0, hend, hbound, hlip, hvel⟩ := h
  refine ⟨hT, by simp [h0], by simp [hend], ?_, ?_, ?_⟩
  · simpa only [abs_neg] using hbound
  · simpa only [neg_sub_neg, abs_sub_comm] using hlip
  · rw [intervalIntegral.integral_neg]
    linarith

private lemma H_eq_neg_G : H a0 af aMax j T = fun s => -G (-a0) (-af) aMax j T s := by
  funext s
  simp only [H, G, ← max_neg_neg, neg_neg, sub_eq_add_neg, neg_add_rev, add_comm]

private lemma dvDirect_neg : dvDirect (-a0) (-af) j = -dvDirect a0 af j := by
  unfold dvDirect
  rw [show -af - -a0 = -(af - a0) by ring, abs_neg]
  ring

private lemma dvDirect_eq_max :
    dvDirect a0 af j = (2 * (max a0 af) ^ 2 - a0 ^ 2 - af ^ 2) / (2 * j) := by
  unfold dvDirect
  rcases le_total a0 af with h | h
  · rw [max_eq_right h, abs_of_nonneg (sub_nonneg.mpr h)]
    ring
  · rw [max_eq_left h, abs_of_nonpos (sub_nonpos.mpr h)]
    ring

private lemma two_max_eq : 2 * max a0 af = a0 + af + |af - a0| := by
  rcases le_total a0 af with h | h
  · rw [max_eq_right h, abs_of_nonneg (sub_nonneg.mpr h)]; ring
  · rw [max_eq_left h, abs_of_nonpos (sub_nonpos.mpr h)]; ring

/-! ### Properties of the upper envelope `G` -/

private lemma continuous_G : Continuous (G a0 af aMax j T) := by
  unfold G
  fun_prop

private lemma G_lip (hj : 0 ≤ j) (r s : ℝ) :
    |G a0 af aMax j T s - G a0 af aMax j T r| ≤ j * |s - r| := by
  unfold G
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le (by simp; positivity) ?_)
  refine (abs_min_sub_min_le_max _ _ _ _).trans (max_le ?_ ?_)
  · rw [show (a0 + j * s) - (a0 + j * r) = j * (s - r) by ring, abs_mul, abs_of_nonneg hj]
  · rw [show (af + j * (T - s)) - (af + j * (T - r)) = -(j * (s - r)) by ring,
      abs_neg, abs_mul, abs_of_nonneg hj]

private lemma G_motion_of_integral (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (hTmin : |af - a0| / j ≤ T)
    (hint : ∫ s in (0)..T, G a0 af aMax j T s = vf - v0) :
    Motion v0 a0 vf af aMax j T (G a0 af aMax j T) := by
  have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) hj.le).trans hTmin
  have hdiff : |af - a0| ≤ j * T := by
    simpa only [mul_comm] using (div_le_iff₀ hj).1 hTmin
  obtain ⟨hdiff_lo, hdiff_hi⟩ := abs_le.mp hdiff
  obtain ⟨ha0_lo, ha0_hi⟩ := abs_le.mp ha0
  obtain ⟨haf_lo, haf_hi⟩ := abs_le.mp haf
  refine ⟨hT, ?_, ?_, ?_, fun r _ s _ => G_lip hj.le r s, by linarith⟩
  · simp only [G, mul_zero, add_zero, sub_zero]
    rw [min_eq_left (show a0 ≤ af + j * T by linarith), min_eq_right ha0_hi]
  · simp only [G, sub_self, mul_zero, add_zero]
    rw [min_eq_right (show af ≤ a0 + j * T by linarith), min_eq_right haf_hi]
  · intro s hs
    apply abs_le.mpr
    refine ⟨le_min (by linarith) (le_min ?_ ?_), min_le_left _ _⟩
    · linarith [mul_nonneg hj.le hs.1]
    · linarith [mul_nonneg hj.le (sub_nonneg.mpr hs.2)]

/-- Every motion satisfies the minimum duration and lies between the two envelopes. -/
theorem Motion.allowed (hj : 0 < j) (h : Motion v0 a0 vf af aMax j T a) :
    |af - a0| / j ≤ T ∧
      (∫ s in (0)..T, H a0 af aMax j T s) ≤ vf - v0 ∧
      vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s := by
  obtain ⟨hT, h0, hend, hbound, hlip, hvel⟩ := h
  have h0m : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, hT⟩
  have hTm : T ∈ Icc 0 T := ⟨hT, le_rfl⟩
  have hdur := hlip 0 h0m T hTm
  rw [h0, hend, sub_zero, abs_of_nonneg hT] at hdur
  have hbetween (s : ℝ) (hs : s ∈ Icc 0 T) :
      H a0 af aMax j T s ≤ a s ∧ a s ≤ G a0 af aMax j T s := by
    have hs0 := hlip 0 h0m s hs
    have hsT := hlip T hTm s hs
    rw [h0, sub_zero, abs_of_nonneg hs.1, abs_le] at hs0
    rw [hend, abs_sub_comm s T, abs_of_nonneg (sub_nonneg.mpr hs.2), abs_le] at hsT
    obtain ⟨hlo, hhi⟩ := abs_le.mp (hbound s hs)
    exact ⟨max_le hlo (max_le (by linarith [hs0.1]) (by linarith [hsT.1])),
      le_min hhi (le_min (by linarith [hs0.2]) (by linarith [hsT.2]))⟩
  have hc : ContinuousOn a (Icc 0 T) := by
    have hl : LipschitzOnWith ⟨j, hj.le⟩ a (Icc 0 T) :=
      LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
        simp only [Real.dist_eq]
        exact hlip r hr s hs
    exact hl.continuousOn
  have hi : IntervalIntegrable a volume 0 T := by
    rw [← uIcc_of_le hT] at hc
    exact hc.intervalIntegrable
  have htotal : (∫ s in (0)..T, a s) = vf - v0 := by linarith
  have hHcont : Continuous (H a0 af aMax j T) := by
    rw [H_eq_neg_G]; exact continuous_G.neg
  refine ⟨(div_le_iff₀ hj).2 (by simpa only [mul_comm] using hdur), ?_, ?_⟩ <;> rw [← htotal]
  · exact integral_mono_on hT (hHcont.intervalIntegrable 0 T) hi (fun s hs => (hbetween s hs).1)
  · exact integral_mono_on hT hi (continuous_G.intervalIntegrable 0 T) (fun s hs => (hbetween s hs).2)

/-! ### Exact integrals of the upper envelope `G` -/

private lemma integral_add_mul (c k r s : ℝ) :
    ∫ x in r..s, (c + k * x) = c * (s - r) + k * ((s ^ 2 - r ^ 2) / 2) := by
  rw [intervalIntegral.integral_add intervalIntegrable_const (Position1D.ii_mul k r s),
    intervalIntegral.integral_const, smul_eq_mul, Position1D.integral_mul_id]
  ring

private lemma integral_add_mul_sub (c k d r s : ℝ) :
    ∫ x in r..s, (c + k * (d - x)) = c * (s - r) + k * (((d - r) ^ 2 - (d - s) ^ 2) / 2) := by
  rw [intervalIntegral.integral_add intervalIntegrable_const (Position1D.ii_mul_sub k d r s),
    intervalIntegral.integral_const, smul_eq_mul, Position1D.integral_mul_sub]
  ring

/-- Unsaturated upper envelope: when the peak `(a0 + af + j * T) / 2` does not exceed `aMax`. -/
private lemma integral_G_unsat (hj : 0 < j) (hTmin : |af - a0| / j ≤ T)
    (hpeak : (a0 + af + j * T) / 2 ≤ aMax) :
    ∫ s in (0)..T, G a0 af aMax j T s =
      (2 * ((a0 + af + j * T) / 2) ^ 2 - a0 ^ 2 - af ^ 2) / (2 * j) := by
  have hdiff : |af - a0| ≤ j * T := by
    simpa only [mul_comm] using (div_le_iff₀ hj).1 hTmin
  obtain ⟨hdiff_lo, hdiff_hi⟩ := abs_le.mp hdiff
  let sm := (j * T + af - a0) / (2 * j)
  have hsm0 : 0 ≤ sm := div_nonneg (by linarith) (by positivity)
  have hsmT : sm ≤ T := by
    rw [div_le_iff₀ (by positivity)]
    linarith
  have hjsm : j * sm = (j * T + af - a0) / 2 := by
    dsimp [sm]; field_simp [hj.ne']
  have hleft : ∫ s in (0)..sm, G a0 af aMax j T s = ∫ s in (0)..sm, (a0 + j * s) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le hsm0] at hs
    have hjs : j * s ≤ j * sm := mul_le_mul_of_nonneg_left hs.2 hj.le
    simp only [G]
    rw [min_eq_left (show a0 + j * s ≤ af + j * (T - s) by linarith [hjs, hjsm]),
      min_eq_right (show a0 + j * s ≤ aMax by linarith [hjs, hjsm, hpeak])]
  have hright : ∫ s in sm..T, G a0 af aMax j T s = ∫ s in sm..T, (af + j * (T - s)) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le hsmT] at hs
    have hjs : j * sm ≤ j * s := mul_le_mul_of_nonneg_left hs.1 hj.le
    simp only [G]
    rw [min_eq_right (show af + j * (T - s) ≤ a0 + j * s by linarith [hjs, hjsm]),
      min_eq_right (show af + j * (T - s) ≤ aMax by linarith [hjs, hjsm, hpeak])]
  have hc := continuous_G (a0 := a0) (af := af) (aMax := aMax) (j := j) (T := T)
  rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 sm) (hc.intervalIntegrable sm T),
    hleft, hright, integral_add_mul, integral_add_mul_sub]
  dsimp [sm]
  field_simp [hj.ne']
  ring

/-- Saturated upper envelope: when the peak `(a0 + af + j * T) / 2` reaches or exceeds `aMax`. -/
private lemma integral_G_sat (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (hsat : aMax ≤ (a0 + af + j * T) / 2) :
    ∫ s in (0)..T, G a0 af aMax j T s =
      aMax * T - ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j) := by
  have ha0_hi : a0 ≤ aMax := (abs_le.mp ha0).2
  have haf_hi : af ≤ aMax := (abs_le.mp haf).2
  let t1 := (aMax - a0) / j
  let t2 := T - (aMax - af) / j
  have ht1 : 0 ≤ t1 := div_nonneg (sub_nonneg.mpr ha0_hi) hj.le
  have ht12 : t1 ≤ t2 := by
    dsimp [t1, t2]
    have h1 : (aMax - a0) / j + (aMax - af) / j ≤ T := by
      rw [← add_div, div_le_iff₀ hj]
      linarith
    linarith
  have ht2T : t2 ≤ T := sub_le_self _ (div_nonneg (sub_nonneg.mpr haf_hi) hj.le)
  have hjt1 : j * t1 = aMax - a0 := mul_div_cancel₀ _ hj.ne'
  have hjt2 : j * (T - t2) = aMax - af := by
    dsimp [t2]; rw [sub_sub_cancel]; exact mul_div_cancel₀ _ hj.ne'
  have h1 : ∫ s in (0)..t1, G a0 af aMax j T s = ∫ s in (0)..t1, (a0 + j * s) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le ht1] at hs
    have hjs : j * s ≤ j * t1 := mul_le_mul_of_nonneg_left hs.2 hj.le
    have hjs2 : j * (T - t2) ≤ j * (T - s) :=
      mul_le_mul_of_nonneg_left (by linarith [hs.2, ht12]) hj.le
    simp only [G]
    rw [min_eq_left (show a0 + j * s ≤ af + j * (T - s) by linarith [hjs, hjt1, hjs2, hjt2]),
      min_eq_right (show a0 + j * s ≤ aMax by linarith [hjs, hjt1])]
  have h2 : ∫ s in t1..t2, G a0 af aMax j T s = ∫ _ in t1..t2, aMax := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le ht12] at hs
    have hjs1 : j * t1 ≤ j * s := mul_le_mul_of_nonneg_left hs.1 hj.le
    have hjs2 : j * (T - t2) ≤ j * (T - s) :=
      mul_le_mul_of_nonneg_left (by linarith [hs.2]) hj.le
    simp only [G]
    exact min_eq_left (le_min (by linarith [hjs1, hjt1]) (by linarith [hjs2, hjt2]))
  have h3 : ∫ s in t2..T, G a0 af aMax j T s = ∫ s in t2..T, (af + j * (T - s)) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le ht2T] at hs
    have hjs1 : j * t1 ≤ j * s :=
      mul_le_mul_of_nonneg_left (ht12.trans hs.1) hj.le
    have hjs2 : j * (T - s) ≤ j * (T - t2) :=
      mul_le_mul_of_nonneg_left (by linarith [hs.1]) hj.le
    simp only [G]
    rw [min_eq_right (show af + j * (T - s) ≤ a0 + j * s by linarith [hjs1, hjt1, hjs2, hjt2]),
      min_eq_right (show af + j * (T - s) ≤ aMax by linarith [hjs2, hjt2])]
  have hc := continuous_G (a0 := a0) (af := af) (aMax := aMax) (j := j) (T := T)
  rw [← integral_add_adjacent_intervals (hc.intervalIntegrable 0 t1) (hc.intervalIntegrable t1 T),
    ← integral_add_adjacent_intervals (hc.intervalIntegrable t1 t2) (hc.intervalIntegrable t2 T),
    h1, h2, h3, integral_add_mul, intervalIntegral.integral_const, smul_eq_mul, integral_add_mul_sub]
  dsimp [t1, t2]
  field_simp [hj.ne']
  ring

/-! ### Positive branch (`dvDirect < vf - v0`) -/

private lemma max_sq_lt_q (hj : 0 < j) (hlt : dvDirect a0 af j < vf - v0) :
    (max a0 af) ^ 2 < j * (vf - v0) + (a0 ^ 2 + af ^ 2) / 2 := by
  rw [dvDirect_eq_max, div_lt_iff₀ (by positivity)] at hlt
  linarith

private lemma exists_motion_pos (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (hlt : dvDirect a0 af j < vf - v0) :
    ∃ a, Motion v0 a0 vf af aMax j (tStarPos (vf - v0) a0 af aMax j) a := by
  set dv := vf - v0
  set q := j * dv + (a0 ^ 2 + af ^ 2) / 2
  have hmax_lt : (max a0 af) ^ 2 < q := max_sq_lt_q hj hlt
  have hq_pos : 0 < q := lt_of_le_of_lt (sq_nonneg _) hmax_lt
  unfold tStarPos
  dsimp only
  split_ifs with hq
  · -- Unsaturated upper envelope
    set p := Real.sqrt q
    have hp_pos : 0 < p := Real.sqrt_pos.mpr hq_pos
    have hp_sq : p ^ 2 = q := Real.sq_sqrt hq_pos.le
    have hp_le : p ≤ aMax := by
      have : p ^ 2 ≤ aMax ^ 2 := by dsimp [q] at hp_sq; linarith
      exact (pow_le_pow_iff_left₀ hp_pos.le ha.le two_ne_zero).mp this
    have hmax_lt_p : max a0 af < p := by
      rcases le_total 0 (max a0 af) with hm | hm
      · exact (pow_lt_pow_iff_left₀ hm hp_pos.le two_ne_zero).mp (by linarith)
      · linarith
    set T := (2 * p - a0 - af) / j
    have hTmin : |af - a0| / j ≤ T := by
      rw [div_le_div_iff_of_pos_right hj]
      linarith [two_max_eq (a0 := a0) (af := af)]
    have hpeak : (a0 + af + j * T) / 2 = p := by
      dsimp [T]; field_simp [hj.ne']; ring
    have hint : ∫ s in (0)..T, G a0 af aMax j T s = dv := by
      rw [integral_G_unsat hj hTmin (hpeak.le.trans hp_le), hpeak, hp_sq]
      dsimp [q]
      field_simp [hj.ne']
      ring
    exact ⟨G a0 af aMax j T, G_motion_of_integral ha hj ha0 haf hTmin hint⟩
  · -- Saturated upper envelope
    have hq_gt : aMax ^ 2 < q := not_le.mp hq
    set T := dv / aMax + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j * aMax)
    have hpeak : aMax ≤ (a0 + af + j * T) / 2 := by
      have heq : (a0 + af + j * T) / 2 - aMax = (q - aMax ^ 2) / (2 * aMax) := by
        dsimp [T, q]
        field_simp [ha.ne', hj.ne']
        ring
      have hpos : 0 < (q - aMax ^ 2) / (2 * aMax) := div_pos (by linarith) (by positivity)
      linarith
    have hTmin : |af - a0| / j ≤ T := by
      have hmax_le : max a0 af ≤ aMax := max_le (abs_le.mp ha0).2 (abs_le.mp haf).2
      rw [div_le_iff₀ hj]
      linarith [two_max_eq (a0 := a0) (af := af), mul_comm T j]
    have hint : ∫ s in (0)..T, G a0 af aMax j T s = dv := by
      rw [integral_G_sat hj ha0 haf hpeak]
      dsimp [T]
      field_simp [ha.ne', hj.ne']
      ring
    exact ⟨G a0 af aMax j T, G_motion_of_integral ha hj ha0 haf hTmin hint⟩

private lemma tStarPos_le_of_G (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (hlt : dvDirect a0 af j < vf - v0)
    (hTmin : |af - a0| / j ≤ T)
    (hG : vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s) :
    tStarPos (vf - v0) a0 af aMax j ≤ T := by
  set dv := vf - v0
  set q := j * dv + (a0 ^ 2 + af ^ 2) / 2
  set ap := (a0 + af + j * T) / 2
  have hmax_lt : (max a0 af) ^ 2 < q := max_sq_lt_q hj hlt
  have hq_pos : 0 < q := lt_of_le_of_lt (sq_nonneg _) hmax_lt
  have hdiff : |af - a0| ≤ j * T := by
    simpa only [mul_comm] using (div_le_iff₀ hj).1 hTmin
  have hmax_le_ap : max a0 af ≤ ap := by
    dsimp [ap]
    linarith [two_max_eq (a0 := a0) (af := af)]
  rcases le_or_gt ap aMax with hunsat | hsat
  · -- G is unsaturated at T
    rw [integral_G_unsat hj hTmin hunsat] at hG
    have hq_le_ap2 : q ≤ ap ^ 2 := by
      rw [le_div_iff₀ (by positivity)] at hG
      dsimp [q, ap]
      linarith
    have hap_pos : 0 < ap := by
      by_contra hle
      have hle' : ap ≤ 0 := not_lt.mp hle
      have hsq : ap ^ 2 ≤ (max a0 af) ^ 2 := by
        have h1 : 0 ≤ -ap := by linarith
        have h2 : -ap ≤ -(max a0 af) := by linarith
        nlinarith
      linarith
    have hq_le : q ≤ aMax ^ 2 := hq_le_ap2.trans (by nlinarith)
    have hsqrt_le : Real.sqrt q ≤ ap := by
      rw [Real.sqrt_le_left hap_pos.le]
      exact hq_le_ap2
    unfold tStarPos
    rw [ite_eq_left hq_le, div_le_iff₀ hj]
    dsimp [ap] at hsqrt_le
    linarith
  · -- G is saturated at T
    unfold tStarPos
    dsimp only
    split_ifs with hq
    · have hsqrt_le : Real.sqrt q ≤ aMax := by
        rw [Real.sqrt_le_left ha.le]
        exact hq
      rw [div_le_iff₀ hj]
      dsimp [ap] at hsat
      linarith
    · rw [integral_G_sat hj ha0 haf hsat.le] at hG
      have hmul : aMax * (dv / aMax + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j * aMax)) ≤
          aMax * T := by
        have heq : aMax * (dv / aMax + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j * aMax)) =
            dv + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j) := by
          field_simp [ha.ne', hj.ne']
        linarith
      exact le_of_mul_le_mul_left hmul ha

/-! ### Main theorems -/

/-- **Attainment.** From any `(v0, a0)` to any `(vf, af)` with `|a0|, |af| ≤ aMax`, a motion
within the acceleration and jerk limits exists with duration `tStar`. -/
theorem exists_motion (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    ∃ a, Motion v0 a0 vf af aMax j (tStar v0 a0 vf af aMax j) a := by
  unfold tStar
  dsimp only
  split_ifs with heq hgt
  · -- Direct ramp
    set T := |af - a0| / j
    have hpeak : (a0 + af + j * T) / 2 = max a0 af := by
      dsimp [T]
      rw [mul_div_cancel₀ _ hj.ne']
      linarith [two_max_eq (a0 := a0) (af := af)]
    have hmax_le : max a0 af ≤ aMax := max_le (abs_le.mp ha0).2 (abs_le.mp haf).2
    have hint : ∫ s in (0)..T, G a0 af aMax j T s = vf - v0 := by
      rw [integral_G_unsat hj le_rfl (hpeak.le.trans hmax_le), hpeak, ← dvDirect_eq_max, ← heq]
    exact ⟨G a0 af aMax j T, G_motion_of_integral ha hj ha0 haf le_rfl hint⟩
  · exact exists_motion_pos ha hj ha0 haf hgt
  · have hlt : vf - v0 < dvDirect a0 af j := lt_of_le_of_ne (le_of_not_gt hgt) heq
    have hneg_gt : dvDirect (-a0) (-af) j < -vf - -v0 := by
      rw [dvDirect_neg]; linarith
    obtain ⟨a, hma⟩ := exists_motion_pos ha hj (by simpa) (by simpa) hneg_gt
    refine ⟨fun s => -a s, ?_⟩
    simpa only [neg_neg, show -vf - -v0 = -(vf - v0) by ring] using hma.neg

/-- Any duration admitted by both envelopes is at least `tStar`. -/
theorem tStar_le_of_envelopes (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (hTmin : |af - a0| / j ≤ T)
    (hH : (∫ s in (0)..T, H a0 af aMax j T s) ≤ vf - v0)
    (hG : vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s) :
    tStar v0 a0 vf af aMax j ≤ T := by
  unfold tStar
  dsimp only
  split_ifs with heq hgt
  · exact hTmin
  · exact tStarPos_le_of_G ha hj ha0 haf hgt hTmin hG
  · have hlt : vf - v0 < dvDirect a0 af j := lt_of_le_of_ne (le_of_not_gt hgt) heq
    have hneg_gt : dvDirect (-a0) (-af) j < -vf - -v0 := by
      rw [dvDirect_neg]; linarith
    have hTmin' : |-af - -a0| / j ≤ T := by
      simpa only [show -af - -a0 = -(af - a0) by ring, abs_neg] using hTmin
    have hG' : -vf - -v0 ≤ ∫ s in (0)..T, G (-a0) (-af) aMax j T s := by
      rw [H_eq_neg_G, intervalIntegral.integral_neg] at hH
      linarith
    simpa only [show -vf - -v0 = -(vf - v0) by ring] using
      tStarPos_le_of_G ha hj (by simpa) (by simpa) hneg_gt hTmin' hG'

/-- **Time optimality (spec/velocity-state-1dof.md).** `tStar` is the least duration of any
admissible motion from `(v0, a0)` to `(vf, af)` under `|a| ≤ aMax` and `|jerk| ≤ j`. -/
theorem fastest_isLeast (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsLeast {T | ∃ a, Motion v0 a0 vf af aMax j T a} (tStar v0 a0 vf af aMax j) := by
  refine ⟨exists_motion ha hj ha0 haf, ?_⟩
  rintro T ⟨a, hma⟩
  obtain ⟨hTmin, hH, hG⟩ := hma.allowed hj
  exact tStar_le_of_envelopes ha hj ha0 haf hTmin hH hG

/-! ### Symmetry and specializations -/

/-- Negating the state `(v0, a0, vf, af)` leaves `tStar` unchanged. -/
theorem tStar_mirror :
    tStar (-v0) (-a0) (-vf) (-af) aMax j = tStar v0 a0 vf af aMax j := by
  unfold tStar
  have hdv : -vf - -v0 = -(vf - v0) := by ring
  have habs : |-af - -a0| = |af - a0| := by
    rw [show -af - -a0 = -(af - a0) by ring, abs_neg]
  rw [hdv, dvDirect_neg, habs]
  dsimp only
  by_cases heq : vf - v0 = dvDirect a0 af j
  · rw [ite_eq_left heq, ite_eq_left (congrArg Neg.neg heq)]
  · rcases lt_or_gt_of_ne heq with hlt | hgt
    · rw [ite_eq_right (show -(vf - v0) ≠ -dvDirect a0 af j by linarith),
        ite_eq_left (show -dvDirect a0 af j < -(vf - v0) by linarith),
        ite_eq_right heq, ite_eq_right (not_lt.mpr hlt.le)]
    · rw [ite_eq_right (show -(vf - v0) ≠ -dvDirect a0 af j by linarith),
        ite_eq_right (show ¬ -dvDirect a0 af j < -(vf - v0) by linarith),
        ite_eq_right heq, ite_eq_left hgt, neg_neg, neg_neg, neg_neg]

/-- At rest with zero accelerations and `v0 = vf`, `tStar = 0`. -/
theorem tStar_self_zero : tStar v0 0 v0 0 aMax j = 0 := by
  simp [tStar, dvDirect]

/-- With zero start and target accelerations, `tStar` equals the S-curve optimum `Jerk1D.tStar`. -/
theorem tStar_zero_accel (ha : 0 < aMax) (hj : 0 < j) :
    tStar v0 0 vf 0 aMax j = Jerk1D.tStar |vf - v0| aMax j := by
  have hdv0 : dvDirect 0 0 j = 0 := by simp [dvDirect]
  unfold tStar tStarPos Jerk1D.tStar
  rw [hdv0]
  have hhelper : ∀ w : ℝ, 0 < w →
      (if j * w + (0 ^ 2 + 0 ^ 2) / 2 ≤ aMax ^ 2 then
        (2 * Real.sqrt (j * w + (0 ^ 2 + 0 ^ 2) / 2) - 0 - 0) / j
       else w / aMax + ((aMax - 0) ^ 2 + (aMax - 0) ^ 2) / (2 * j * aMax)) =
      if w ≤ aMax ^ 2 / j then 2 * Real.sqrt (w / j) else w / aMax + aMax / j := by
    intro w hw
    have hiff : j * w + (0 ^ 2 + 0 ^ 2) / 2 ≤ aMax ^ 2 ↔ w ≤ aMax ^ 2 / j := by
      simp only [zero_pow (by decide : 2 ≠ 0), add_zero, zero_div, add_zero,
        le_div_iff₀ hj, mul_comm]
    split_ifs with h1 h2 h2
    · simp only [zero_pow (by decide : 2 ≠ 0), add_zero, zero_div, add_zero, sub_zero]
      rw [Real.sqrt_mul hj.le, Real.sqrt_div hw.le]
      have hsq : Real.sqrt j * Real.sqrt j = j := Real.mul_self_sqrt hj.le
      field_simp [(Real.sqrt_pos.mpr hj).ne', hj.ne']
      nlinarith
    · exact absurd (hiff.mp h1) h2
    · exact absurd (hiff.mpr h2) h1
    · field_simp [ha.ne', hj.ne']; ring
  by_cases h0 : vf - v0 = 0
  · simp [h0, div_nonneg (sq_nonneg aMax) hj.le]
  · rcases lt_or_gt_of_ne h0 with hlt | hgt
    · rw [ite_eq_right h0, ite_eq_right (not_lt.mpr hlt.le), abs_of_neg hlt]
      simpa only [neg_zero] using hhelper (-(vf - v0)) (by linarith)
    · rw [ite_eq_right h0, ite_eq_left hgt, abs_of_pos hgt]
      exact hhelper (vf - v0) hgt

/-- When `vf = af = 0`, `tStar` is the least duration in `Brake.Allowed`, hence equals
`Brake.optimal_stop`'s optimal stop time. -/
theorem tStar_brake_isLeast (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) :
    IsLeast {T | Brake.Allowed v0 a0 aMax j T} (tStar v0 a0 0 0 aMax j) := by
  have hGeq : ∀ T s, G a0 0 aMax j T s = Brake.G a0 aMax j T s := fun T s => by
    simp [G, Brake.G]
  have hHeq : ∀ T s, H a0 0 aMax j T s = Brake.H a0 aMax j T s := fun T s => by
    simp [H, Brake.H]
  refine ⟨?_, ?_⟩
  · obtain ⟨a, hma⟩ := exists_motion (v0 := v0) (vf := 0) (af := 0) ha hj ha0 (by simpa using ha.le)
    obtain ⟨hTmin, hH, hG⟩ := hma.allowed hj
    refine ⟨by simpa using hTmin, ?_, ?_⟩
    · simpa [hHeq] using hH
    · simpa [hGeq] using hG
  · intro T ⟨hTmin, hH, hG⟩
    exact tStar_le_of_envelopes (v0 := v0) (vf := 0) (af := 0) ha hj ha0 (by simpa using ha.le)
      (by simpa using hTmin) (by simpa [hHeq] using hH) (by simpa [hGeq] using hG)

/-! ### All feasible durations (spec/many-axes-modes.md, velocity control in a group) -/

/-- **A motion of duration `T` exists exactly when `T` is long enough to join the accelerations and `vf - v0`
lies between the integrals of the two envelopes.** -/
theorem exists_motion_iff (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    (∃ a, Motion v0 a0 vf af aMax j T a) ↔
      |af - a0| / j ≤ T ∧ (∫ s in (0)..T, H a0 af aMax j T s) ≤ vf - v0 ∧
        vf - v0 ≤ ∫ s in (0)..T, G a0 af aMax j T s := by
  refine ⟨fun ⟨_, h⟩ => h.allowed hj, fun ⟨hT, hlo, hhi⟩ => ?_⟩
  set L := ∫ s in (0)..T, H a0 af aMax j T s with hL
  set U := ∫ s in (0)..T, G a0 af aMax j T s with hU
  have up : Motion v0 a0 (v0 + U) af aMax j T (G a0 af aMax j T) :=
    G_motion_of_integral ha hj ha0 haf hT (by rw [← hU]; ring)
  have low : Motion v0 a0 (v0 + L) af aMax j T (H a0 af aMax j T) := by
    have hi : (∫ s in (0)..T, G (-a0) (-af) aMax j T s) = -L := by
      rw [hL, H_eq_neg_G, intervalIntegral.integral_neg, neg_neg]
    have m := (G_motion_of_integral (v0 := -v0) (vf := -v0 + -L) ha hj
      (by simpa using ha0) (by simpa using haf)
      (by rwa [neg_sub_neg, abs_sub_comm] : |-af - -a0| / j ≤ T) (by rw [hi]; ring)).neg
    rw [H_eq_neg_G]
    simpa only [neg_neg, neg_add] using m
  rcases (hlo.trans hhi).eq_or_lt with e | hlt
  · have : v0 + U = vf := by linarith
    exact ⟨_, this ▸ up⟩
  set x := (vf - v0 - L) / (U - L) with hx
  have hpos : 0 < U - L := sub_pos.mpr hlt
  have x0 : 0 ≤ x := div_nonneg (by linarith) hpos.le
  have x1 : 0 ≤ 1 - x := sub_nonneg.mpr ((div_le_one hpos).mpr (by linarith))
  have mix {s t B : ℝ} (hs : |s| ≤ B) (ht : |t| ≤ B) : |(1 - x) * s + x * t| ≤ B := by
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg x1]
    refine (add_le_add (mul_le_mul_of_nonneg_left hs x1)
      (mul_le_mul_of_nonneg_left ht x0)).trans_eq (by ring)
  obtain ⟨t0, h0, he, hb, hlip, _⟩ := up
  obtain ⟨_, h0', he', hb', hlip', _⟩ := low
  refine ⟨fun t => (1 - x) * H a0 af aMax j T t + x * G a0 af aMax j T t, t0,
    by simp only [h0, h0']; ring, by simp only [he, he']; ring,
    fun s hs => mix (hb' s hs) (hb s hs), fun r hr s hs => ?_, ?_⟩
  · rw [show ∀ a b c d : ℝ, (1 - x) * a + x * b - ((1 - x) * c + x * d) =
      (1 - x) * (a - c) + x * (b - d) from fun _ _ _ _ => by ring]
    exact mix (hlip' r hr s hs) (hlip r hr s hs)
  · have cg : Continuous (G a0 af aMax j T) := continuous_G
    have ch : Continuous (H a0 af aMax j T) := by rw [H_eq_neg_G]; exact continuous_G.neg
    rw [intervalIntegral.integral_add ((ch.const_mul _).intervalIntegrable _ _)
      ((cg.const_mul _).intervalIntegrable _ _), intervalIntegral.integral_const_mul,
      intervalIntegral.integral_const_mul, ← hL, ← hU, hx]
    field_simp
    ring

private lemma continuous_integral_G :
    Continuous fun T => ∫ s in (0)..T, G a0 af aMax j T s := by
  refine intervalIntegral.continuous_parametric_intervalIntegral_of_continuous
    (f := fun T s => G a0 af aMax j T s) ?_ continuous_id
  unfold Function.uncurry G
  fun_prop

private lemma integral_H_eq (T : ℝ) :
    (∫ s in (0)..T, H a0 af aMax j T s) = -∫ s in (0)..T, G (-a0) (-af) aMax j T s := by
  rw [H_eq_neg_G, intervalIntegral.integral_neg]

private lemma continuous_integral_H :
    Continuous fun T => ∫ s in (0)..T, H a0 af aMax j T s := by
  simp_rw [integral_H_eq]
  exact continuous_integral_G.neg

/-- The set of feasible durations of velocity control is closed. -/
theorem feasible_closed (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsClosed {T | ∃ a, Motion v0 a0 vf af aMax j T a} := by
  simp_rw [exists_motion_iff ha hj ha0 haf, ofPred_and]
  exact (isClosed_le continuous_const continuous_id).inter
    ((isClosed_le continuous_integral_H continuous_const).inter
      (isClosed_le continuous_const continuous_integral_G))

private lemma integral_G_ge (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax)
    (dv : ℝ) : ∀ᶠ T in Filter.atTop, dv ≤ ∫ s in (0)..T, G a0 af aMax j T s := by
  filter_upwards [Filter.eventually_ge_atTop ((2 * aMax - a0 - af) / j),
    Filter.eventually_ge_atTop ((dv + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j)) / aMax)]
    with T h1 h2
  rw [div_le_iff₀ hj] at h1
  rw [div_le_iff₀ ha] at h2
  rw [integral_G_sat hj ha0 haf (by linarith)]
  linarith

/-- **Every long enough duration is feasible** (the common-duration argument for velocity control). -/
theorem eventually_exists_motion (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (haf : |af| ≤ aMax) : ∃ B, ∀ T ≥ B, ∃ a, Motion v0 a0 vf af aMax j T a := by
  refine Filter.eventually_atTop.mp ?_
  filter_upwards [Filter.eventually_ge_atTop (|af - a0| / j),
    integral_G_ge ha hj ha0 haf (vf - v0),
    integral_G_ge (a0 := -a0) (af := -af) ha hj (by simpa using ha0) (by simpa using haf)
      (-(vf - v0))] with T h1 h2 h3
  refine (exists_motion_iff ha hj ha0 haf).mpr ⟨h1, ?_, h2⟩
  rw [integral_H_eq]
  linarith

/-- The three durations at which `∫ G_T` can equal `dv`: two from the triangle, one from the trapezoid. -/
noncomputable def contactTimes (dv a0 af aMax j : ℝ) : Finset ℝ :=
  {(2 * Real.sqrt (j * dv + (a0 ^ 2 + af ^ 2) / 2) - a0 - af) / j,
    (-(2 * Real.sqrt (j * dv + (a0 ^ 2 + af ^ 2) / 2)) - a0 - af) / j,
    (dv + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j)) / aMax}

private lemma mem_contactTimes (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (haf : |af| ≤ aMax) {dv : ℝ} (hT : |af - a0| / j ≤ T)
    (h : (∫ s in (0)..T, G a0 af aMax j T s) = dv) : T ∈ contactTimes dv a0 af aMax j := by
  simp only [contactTimes, Finset.mem_insert, Finset.mem_singleton]
  rcases le_total ((a0 + af + j * T) / 2) aMax with hp | hp
  · rw [integral_G_unsat hj hT hp, div_eq_iff (by positivity)] at h
    have hq : j * dv + (a0 ^ 2 + af ^ 2) / 2 = ((a0 + af + j * T) / 2) ^ 2 := by
      linear_combination -(1 / 2 : ℝ) * h
    rw [hq, Real.sqrt_sq_eq_abs]
    rcases le_total 0 ((a0 + af + j * T) / 2) with s | s
    · left
      rw [abs_of_nonneg s, eq_div_iff hj.ne']
      ring
    · right; left
      rw [abs_of_nonpos s, eq_div_iff hj.ne']
      ring
  · rw [integral_G_sat hj ha0 haf hp] at h
    right; right
    rw [eq_div_iff ha.ne']
    linarith

/-- The candidate boundaries of the feasible durations in velocity control. -/
noncomputable def candidates (v0 a0 vf af aMax j : ℝ) : Finset ℝ :=
  insert (|af - a0| / j)
    (contactTimes (vf - v0) a0 af aMax j ∪ contactTimes (-(vf - v0)) (-a0) (-af) aMax j)

/-- **Every boundary of the feasible set of velocity control is one of at most seven explicit durations:**
`|af - a0| / j` or a duration at which an envelope integral equals `vf - v0`. -/
theorem frontier_feasible_subset_candidates (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (haf : |af| ≤ aMax) :
    frontier {T | ∃ a, Motion v0 a0 vf af aMax j T a} ⊆ candidates v0 a0 vf af aMax j := by
  intro T hT
  rw [(feasible_closed ha hj ha0 haf).frontier_eq] at hT
  obtain ⟨hm, hi⟩ := hT
  obtain ⟨h1, h2, h3⟩ := (exists_motion_iff ha hj ha0 haf).mp hm
  simp only [candidates, Finset.coe_insert, Finset.coe_union, mem_insert_iff, mem_union,
    Finset.mem_coe]
  rcases h1.eq_or_lt with e | l1
  · exact Or.inl e.symm
  rcases h3.eq_or_lt with e | l3
  · exact Or.inr (Or.inl (mem_contactTimes ha hj ha0 haf h1 e.symm))
  rcases h2.eq_or_lt with e | l2
  · refine Or.inr (Or.inr (mem_contactTimes ha hj (by simpa using ha0) (by simpa using haf)
      (by rwa [neg_sub_neg, abs_sub_comm]) ?_))
    rw [integral_H_eq] at e
    linarith
  refine absurd (mem_interior_iff_mem_nhds.mpr ?_) hi
  filter_upwards [lt_mem_nhds l1, continuous_integral_H.continuousAt.eventually (gt_mem_nhds l2),
    continuous_integral_G.continuousAt.eventually (lt_mem_nhds l3)] with t x y z
  exact (exists_motion_iff ha hj ha0 haf).mpr ⟨x.le, y.le, z.le⟩

end Trajectories.VelocityState1D
