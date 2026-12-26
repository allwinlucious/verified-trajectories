import Trajectories.PositionJerk1D

/-!
# Jerk-limited position control between moving states

The endpoints have zero acceleration. Time optimality is over all admissible
motions, not just piecewise-polynomial profiles.
-/

namespace Trajectories.PositionJerkState1D

open MeasureTheory intervalIntegral Set PositionJerk1D

noncomputable def vel (v0 : ℝ) (a : ℝ → ℝ) (t : ℝ) : ℝ := v0 + velocity a t

/-- As in `PositionJerk1D`, acceleration determines velocity and position by integration.
The position origin cancels out of the displacement `D`. -/
structure BoundaryMotion (D v0 a0 vf af vMax aMax jMax T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  displacement : (∫ t in (0)..T, vel v0 a t) = D
  vel_end : vel v0 a T = vf
  acc_start : a 0 = a0
  acc_end : a T = af
  vel_bound : ∀ t ∈ Icc 0 T, |vel v0 a t| ≤ vMax
  acc_bound : ∀ t ∈ Icc 0 T, |a t| ≤ aMax
  jerk_bound : ∀ s ∈ Icc 0 T, ∀ t ∈ Icc 0 T, |a t - a s| ≤ jMax * |t - s|

abbrev Motion (D v0 vf vMax aMax jMax T : ℝ) :=
  BoundaryMotion D v0 0 vf 0 vMax aMax jMax T

variable {D v0 vf vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

private lemma vel_cont (hc : ContinuousOn a (Icc 0 T)) (hT : 0 ≤ T) :
    ContinuousOn (vel v0 a) (Icc 0 T) :=
  continuousOn_const.add (continuousOn_velocity hc hT)

private lemma Motion.mirror (h : Motion D v0 vf vMax aMax jMax T a) :
    Motion (-D) (-v0) (-vf) vMax aMax jMax T (fun t => -a t) := by
  have hv (t) : vel (-v0) (fun s => -a s) t = -vel v0 a t := by
    simp [vel, velocity, add_comm]
  refine ⟨h.time_nonneg, ?_, by rw [hv, h.vel_end], by simp [h.acc_start], by simp [h.acc_end],
    fun t ht => by rw [hv, abs_neg]; exact h.vel_bound t ht,
    fun t ht => by rw [abs_neg]; exact h.acc_bound t ht,
    fun s hs t ht => by simpa only [neg_sub_neg, abs_sub_comm] using h.jerk_bound s hs t ht⟩
  simp_rw [hv, intervalIntegral.integral_neg, h.displacement]

lemma BoundaryMotion.join {E R S w a0 af : ℝ} {b : ℝ → ℝ}
    (h : BoundaryMotion D v0 a0 w 0 vMax aMax jMax R a)
    (k : BoundaryMotion E w 0 vf af vMax aMax jMax S b)
    (hj : 0 ≤ jMax) :
    ∃ c, BoundaryMotion (D + E) v0 a0 vf af vMax aMax jMax (R + S) c := by
  let c (t : ℝ) := if t ≤ R then a t else b (t - R)
  have hR := h.time_nonneg
  have hS := k.time_nonneg
  have hRS : R ≤ R + S := by linarith
  have hor (t : ℝ) (ht : t ≤ R) : c t = a t := ite_eq_left ht
  have her (t : ℝ) (ht : R ≤ t) : c t = b (t - R) := by
    rcases eq_or_lt_of_le ht with rfl | hh
    · simp [c, h.acc_end, k.acc_start]
    · exact ite_eq_right hh.not_ge
  have right_mem {t : ℝ} (ht : t ∈ Icc R (R + S)) : t - R ∈ Icc 0 S :=
    ⟨by linarith [ht.1], by linarith [ht.2]⟩
  have hlip₀ {s t : ℝ} (hs : s ∈ Icc 0 (R + S)) (ht : t ∈ Icc 0 (R + S))
      (hst : s ≤ t) : |c t - c s| ≤ jMax * |t - s| := by
    by_cases htr : t ≤ R
    · rw [hor t htr, hor s (hst.trans htr)]
      exact h.jerk_bound s ⟨hs.1, hst.trans htr⟩ t ⟨ht.1, htr⟩
    have hrt : R ≤ t := (lt_of_not_ge htr).le
    by_cases hrs : R ≤ s
    · rw [her s hrs, her t hrt, ← sub_sub_sub_cancel_right t s R]
      exact k.jerk_bound _ (right_mem ⟨hrs, hs.2⟩) _ (right_mem ⟨hrt, ht.2⟩)
    have hsr : s ≤ R := (lt_of_not_ge hrs).le
    have hb := k.jerk_bound 0 ⟨le_rfl, hS⟩ _ (right_mem ⟨hrt, ht.2⟩)
    rw [k.acc_start, sub_zero, sub_zero] at hb
    have ha := h.jerk_bound s ⟨hs.1, hsr⟩ R ⟨hR, le_rfl⟩
    rw [h.acc_end, zero_sub, abs_neg] at ha
    rw [her t hrt, hor s hsr]
    calc
      _ ≤ |b (t - R)| + |a s| := abs_sub _ _
      _ ≤ jMax * |t - R| + jMax * |R - s| := add_le_add hb ha
      _ = _ := by
        rw [abs_of_nonneg (sub_nonneg.mpr hrt), abs_of_nonneg (sub_nonneg.mpr hsr),
          abs_of_nonneg (sub_nonneg.mpr hst)]
        ring
  have hlip (s) (hs : s ∈ Icc 0 (R + S)) (t) (ht : t ∈ Icc 0 (R + S)) :
      |c t - c s| ≤ jMax * |t - s| := by
    rcases le_total s t with hst | hts
    · exact hlip₀ hs ht hst
    · rw [abs_sub_comm (c t), abs_sub_comm t]
      exact hlip₀ ht hs hts
  have hc := continuousOn_of_jerk hj hlip
  have left_int {f g : ℝ → ℝ} {t : ℝ} (ht : t ∈ Icc 0 R)
      (heq : EqOn f g (Icc 0 R)) :
      (∫ x in (0)..t, f x) = ∫ x in (0)..t, g x :=
    integral_congr fun x hx => heq (Icc_subset_Icc le_rfl ht.2 (uIcc_of_le ht.1 ▸ hx))
  have right_int {f g : ℝ → ℝ} {t : ℝ} (ht : t ∈ Icc R (R + S))
      (hf : ContinuousOn f (Icc 0 (R + S))) (heq : EqOn f (fun x => g (x - R)) (Icc R (R + S))) :
      (∫ x in (0)..t, f x) = (∫ x in (0)..R, f x) + ∫ x in (0)..(t - R), g x := by
    have eq : (∫ x in R..t, f x) = ∫ x in R..t, g (x - R) :=
      integral_congr fun x hx => heq (Icc_subset_Icc le_rfl ht.2 (uIcc_of_le ht.1 ▸ hx))
    rw [← integral_add_adjacent_intervals (integrableOn_segment hf le_rfl hR hRS)
      (integrableOn_segment hf hR ht.1 ht.2), eq, integral_comp_sub_right, sub_self]
  have hv₁ (t) (ht : t ∈ Icc 0 R) : vel v0 c t = vel v0 a t := by
    rw [vel, vel, velocity, velocity, left_int ht (fun x hx => hor x hx.2)]
  have hv₂ (t) (ht : t ∈ Icc R (R + S)) : vel v0 c t = vel w b (t - R) := by
    have hw : v0 + (∫ x in (0)..R, c x) = w := (hv₁ R ⟨hR, le_rfl⟩).trans h.vel_end
    rw [vel, velocity, right_int ht hc (fun x hx => her x hx.1), ← add_assoc, hw, vel, velocity]
  have hsub : R + S - R = S := by ring
  refine ⟨c, hR.trans hRS, ?_, ?_, (hor 0 hR).trans h.acc_start,
    by rw [her _ hRS, hsub, k.acc_end], ?_, ?_, hlip⟩
  · rw [right_int ⟨hRS, le_rfl⟩ (vel_cont hc (hR.trans hRS)) hv₂, hsub,
      left_int ⟨hR, le_rfl⟩ hv₁, h.displacement, k.displacement]
  · rw [hv₂ _ ⟨hRS, le_rfl⟩, hsub, k.vel_end]
  · intro t ht
    rcases le_total t R with hl | hr
    · rw [hv₁ t ⟨ht.1, hl⟩]
      exact h.vel_bound t ⟨ht.1, hl⟩
    · rw [hv₂ t ⟨hr, ht.2⟩]
      exact k.vel_bound _ (right_mem ⟨hr, ht.2⟩)
  · intro t ht
    rcases le_total t R with hl | hr
    · rw [hor t hl]
      exact h.acc_bound t ⟨ht.1, hl⟩
    · rw [her t hr]
      exact k.acc_bound _ (right_mem ⟨hr, ht.2⟩)

/-- `R(M)`: time to reach a peak M and brake to the target. -/
noncomputable def ramps (v0 vf aMax jMax M : ℝ) :=
  tr aMax jMax (M - v0) + tr aMax jMax (M - vf)

/-- `F(M)` at duration T: cruising at M, less the two ramp deficits. -/
noncomputable def area (v0 vf aMax jMax M T : ℝ) :=
  M * T - ((M - v0) * tr aMax jMax (M - v0) + (M - vf) * tr aMax jMax (M - vf)) / 2

/-- `B(M)`: displacement without cruise. -/
noncomputable def coastFree (v0 vf aMax jMax M : ℝ) :=
  area v0 vf aMax jMax M (ramps v0 vf aMax jMax M)

/-- A velocity increase from `v0` to `vf` in the least time, with the velocity between them throughout. -/
theorem exists_rise (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) (hm : v0 ≤ vf) :
    ∃ a, Motion ((v0 + vf) * tr aMax jMax (vf - v0) / 2) v0 vf vMax aMax jMax
      (tr aMax jMax (vf - v0)) a := by
  let R := tr aMax jMax (vf - v0)
  let f := Position1D.profile aMax jMax R
  obtain ⟨hR, hz, he, hb, hjb, hv⟩ := Position1D.moves_profile (sub_nonneg.mpr hm) ha hj
  change 0 ≤ R at hR
  have hfR : Continuous f := Position1D.profile_continuous _ _ _
  have hn (t) (ht : t ∈ Icc 0 R) : 0 ≤ f t :=
    le_min ha.le (le_min (mul_nonneg hj.le ht.1) (mul_nonneg hj.le (sub_nonneg.mpr ht.2)))
  have hvf : vel v0 f R = vf := by
    change (∫ s in (0)..R, f s) = vf - v0 at hv
    rw [vel, velocity, hv]
    ring
  refine ⟨f, hR, ?_, hvf, hz, he, ?_, hb, hjb⟩
  · have heq : (∫ t in (0)..R, vel v0 f t) =
        ∫ t in (0)..R, v0 + rise aMax jMax (vf - v0) t := by
      apply integral_congr
      rw [uIcc_of_le hR]
      intro t ht
      change v0 + velocity f t = v0 + velocity f (min t R)
      rw [min_eq_left ht.2]
    rw [heq, integral_add intervalIntegrable_const ((rise_continuous _ _ _).intervalIntegrable _ _),
      intervalIntegral.integral_const, sub_zero, smul_eq_mul,
      integral_rise (sub_nonneg.mpr hm) ha hj le_rfl]
    dsimp [R]
    ring
  intro t ht
  have hlo : v0 ≤ vel v0 f t :=
    le_add_of_nonneg_right (integral_nonneg ht.1 (fun s hs => hn s (Icc_subset_Icc le_rfl ht.2 hs)))
  have hhi : vel v0 f t ≤ vf := by
    rw [← hvf, vel, vel, velocity, velocity, ← integral_add_adjacent_intervals
      (hfR.intervalIntegrable 0 t) (hfR.intervalIntegrable t R)]
    exact add_le_add_right (le_add_of_nonneg_right (integral_nonneg ht.2
      (fun s hs => hn s (Icc_subset_Icc ht.1 le_rfl hs)))) _
  exact abs_le.mpr ⟨(neg_le_of_abs_le h0).trans hlo, hhi.trans (le_of_abs_le hf)⟩

private lemma exists_peak (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) (hm : M ∈ Icc (max v0 vf) vMax)
    (ht : ramps v0 vf aMax jMax M ≤ T) :
    ∃ a, Motion (area v0 vf aMax jMax M T) v0 vf vMax aMax jMax T a := by
  obtain ⟨hl, hr⟩ := max_le_iff.mp hm.1
  have hb := abs_le.mpr ⟨(neg_le_of_abs_le h0).trans hl, hm.2⟩
  obtain ⟨_, h⟩ := exists_rise ha hj h0 hb hl
  obtain ⟨_, k⟩ := exists_rise ha hj (by simpa using hb) (by simpa using hf) (neg_le_neg hr)
  have fall := k.mirror
  rw [neg_sub_neg, neg_neg, neg_neg] at fall
  let C := T - ramps v0 vf aMax jMax M
  have cruise : Motion (C * M) M M vMax aMax jMax C (fun _ => 0) := by
    refine ⟨sub_nonneg.mpr ht, ?_, ?_, rfl, rfl, ?_, ?_, ?_⟩ <;>
      simp [vel, velocity, hb, ha.le]
    intros
    positivity
  obtain ⟨_, h₁⟩ := h.join cruise hj.le
  obtain ⟨b, h₂⟩ := h₁.join fall hj.le
  refine ⟨b, ?_⟩
  convert h₂ using 1 <;> dsimp only [C, ramps, area] <;> ring

/-! ### Bounding an arbitrary motion by its actual peak -/

private lemma to_peak {s : ℝ} (ha : 0 < aMax) (hj : 0 < jMax)
    (h : Motion D v0 vf vMax aMax jMax T a)
    (hs : s ∈ Icc 0 T) (hM : vel v0 a s = M) (hb : ∀ t ∈ Icc 0 T, vel v0 a t ≤ M) :
    tr aMax jMax (M - v0) ≤ s ∧
    (∫ t in (0)..s, vel v0 a t) ≤ M * s - (M - v0) * tr aMax jMax (M - v0) / 2 := by
  have hw : 0 ≤ M - v0 := sub_nonneg.mpr (by
    simpa [vel, velocity] using hb 0 ⟨le_rfl, h.time_nonneg⟩)
  have hc : Jerk1D.Changes (velocity a T) aMax jMax T a :=
    ⟨h.time_nonneg, h.acc_start, h.acc_end, h.acc_bound, h.jerk_bound, rfl⟩
  have bound (t) (ht : t ∈ Icc 0 T) : velocity a t ≤ rise aMax jMax (M - v0) t :=
    le_rise_of_changes hc ha hj hw (fun x hx => by
      have := hb x hx
      unfold vel at this
      linarith) ht
  have htime : tr aMax jMax (M - v0) ≤ s := by
    by_contra! hlt
    unfold vel at hM
    linarith [bound s hs, rise_lt_peak hw ha hj hs.1 hlt]
  refine ⟨htime, ?_⟩
  have hv := vel_cont (v0 := v0) (continuousOn_of_jerk hj.le h.jerk_bound) h.time_nonneg
  have hi : IntervalIntegrable (rise aMax jMax (M - v0)) volume 0 s :=
    (rise_continuous _ _ _).intervalIntegrable 0 s
  calc
    _ ≤ ∫ t in (0)..s, v0 + rise aMax jMax (M - v0) t :=
      integral_mono_on hs.1 (integrableOn_segment hv le_rfl hs.1 hs.2)
        (intervalIntegrable_const.add hi)
        (fun t ht => add_le_add_right (bound t ⟨ht.1, ht.2.trans hs.2⟩) _)
    _ = _ := by
      rw [integral_add intervalIntegrable_const hi, intervalIntegral.integral_const, sub_zero,
        smul_eq_mul, integral_rise hw ha hj htime]
      ring

private lemma Motion.peak_bounds (h : Motion D v0 vf vMax aMax jMax T a)
    (ha : 0 < aMax) (hj : 0 < jMax) :
    ∃ M ∈ Icc (max v0 vf) vMax, ramps v0 vf aMax jMax M ≤ T ∧
      D ≤ area v0 vf aMax jMax M T := by
  have hc := continuousOn_of_jerk hj.le h.jerk_bound
  have hv := vel_cont (v0 := v0) hc h.time_nonneg
  obtain ⟨s, hs, hmax⟩ := isCompact_Icc.exists_isMaxOn (nonempty_Icc.mpr h.time_nonneg) hv
  let M := vel v0 a s
  have hb (t) (ht : t ∈ Icc 0 T) : vel v0 a t ≤ M := hmax ht
  have h0 : v0 ≤ M := by simpa [vel, velocity] using hb 0 ⟨le_rfl, h.time_nonneg⟩
  have hf : vf ≤ M := h.vel_end ▸ hb T ⟨h.time_nonneg, le_rfl⟩
  refine ⟨M, ⟨max_le h0 hf, le_of_abs_le (h.vel_bound s hs)⟩, ?_⟩
  let b (t : ℝ) := -a (T - t)
  have flip {t : ℝ} (ht : t ∈ Icc 0 T) : T - t ∈ Icc 0 T :=
    ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩
  have rev (t) (ht : t ∈ Icc 0 T) : vel vf b t = vel v0 a (T - t) := by
    rw [vel, velocity_reverse hc ht, ← h.vel_end, vel, vel]
    ring
  have back : Motion (∫ t in (0)..T, vel vf b t) vf v0 vMax aMax jMax T b := by
    refine ⟨h.time_nonneg, rfl, ?_, by simp [b, h.acc_end], by simp [b, h.acc_start],
      fun t ht => by rw [rev t ht]; exact h.vel_bound _ (flip ht),
      fun t ht => by simpa [b] using h.acc_bound _ (flip ht), ?_⟩
    · rw [rev _ ⟨h.time_nonneg, le_rfl⟩, sub_self]
      simp [vel, velocity]
    · intro r hr t ht
      dsimp [b]
      rw [neg_sub_neg, ← show T - r - (T - t) = t - r by ring]
      exact h.jerk_bound _ (flip ht) _ (flip hr)
  obtain ⟨hl, dl⟩ := to_peak ha hj h hs rfl hb
  obtain ⟨hr, dr⟩ := to_peak ha hj back (flip hs)
    (by rw [rev _ (flip hs), sub_sub_cancel] : vel vf b (T - s) = M)
    (fun t ht => (rev t ht).trans_le (hb _ (flip ht)))
  have eq : (∫ t in (0)..(T - s), vel vf b t) = ∫ t in s..T, vel v0 a t := by
    rw [integral_congr (fun t ht => rev t (Icc_subset_Icc le_rfl (flip hs).2
      (uIcc_of_le (flip hs).1 ▸ ht))), integral_comp_sub_left (vel v0 a) T, sub_sub_cancel, sub_zero]
  rw [eq] at dr
  have hd := h.displacement
  rw [← integral_add_adjacent_intervals (integrableOn_segment hv le_rfl hs.1 hs.2)
    (integrableOn_segment hv hs.1 hs.2 le_rfl)] at hd
  exact ⟨by unfold ramps; linarith, by unfold area; linarith⟩

/-! ### Crossing the upper envelope -/

private lemma tr_cont (ha : 0 < aMax) (hj : 0 < jMax) : Continuous (tr aMax jMax) := by
  unfold tr Jerk1D.tStar
  apply continuous_if_le continuous_id continuous_const
  · fun_prop
  · fun_prop
  intro x hx
  change x = aMax ^ 2 / jMax at hx
  rw [hx, show aMax ^ 2 / jMax / jMax = (aMax / jMax) ^ 2 by ring,
    Real.sqrt_sq (div_nonneg ha.le hj.le)]
  field_simp
  ring

private lemma ramps_cont (ha : 0 < aMax) (hj : 0 < jMax) :
    Continuous (ramps v0 vf aMax jMax) :=
  ((tr_cont ha hj).comp (continuous_id.sub continuous_const)).add
    ((tr_cont ha hj).comp (continuous_id.sub continuous_const))

private lemma distance_cont (ha : 0 < aMax) (hj : 0 < jMax) :
    Continuous (coastFree v0 vf aMax jMax) := by
  have hc := tr_cont ha hj
  have hr := ramps_cont (v0 := v0) (vf := vf) ha hj
  unfold coastFree area
  fun_prop

private lemma ramps_mono (ha : 0 < aMax) (hj : 0 < jMax) :
    MonotoneOn (ramps v0 vf aMax jMax) (Ici (max v0 vf)) := by
  intro x hx y hy hxy
  obtain ⟨hx₀, hxf⟩ := max_le_iff.mp (mem_Ici.mp hx)
  have hm := (tr_strictMono ha hj).monotoneOn
  exact add_le_add
    (hm (sub_nonneg.mpr hx₀) (sub_nonneg.mpr (hx₀.trans hxy)) (sub_le_sub_right hxy _))
    (hm (sub_nonneg.mpr hxf) (sub_nonneg.mpr (hxf.trans hxy)) (sub_le_sub_right hxy _))

-- The ramp deficit grows by at most the peak increment times the longer ramp time.
private lemma deficit {x y : ℝ} (ha : 0 < aMax) (hj : 0 < jMax) (hx : 0 ≤ x) (hxy : x ≤ y) :
    y * tr aMax jMax y - x * tr aMax jMax x ≤ 2 * (y - x) * tr aMax jMax y := by
  have hm := (tr_strictMono ha hj).monotoneOn hx (hx.trans hxy) hxy
  have hr : tr aMax jMax y * x ≤ tr aMax jMax x * y := by
    rcases hx.eq_or_lt with h | h
    · rw [← h, mul_zero]
      exact mul_nonneg (Position1D.tStar_nonneg le_rfl ha hj) (hx.trans hxy)
    exact (div_le_div_iff₀ (h.trans_le hxy) h).mp (tr_ratio_antitone ha hj h (h.trans_le hxy) hxy)
  linarith only [hr, mul_le_mul_of_nonneg_left hm (sub_nonneg.mpr hxy)]

private lemma area_mono {x y : ℝ} (ha : 0 < aMax) (hj : 0 < jMax)
    (hx : max v0 vf ≤ x) (hxy : x ≤ y) (ht : ramps v0 vf aMax jMax y ≤ T) :
    area v0 vf aMax jMax x T ≤ area v0 vf aMax jMax y T := by
  obtain ⟨hl, hr⟩ := max_le_iff.mp hx
  have d₀ := deficit ha hj (sub_nonneg.mpr hl) (show x - v0 ≤ y - v0 by linarith)
  have df := deficit ha hj (sub_nonneg.mpr hr) (show x - vf ≤ y - vf by linarith)
  unfold ramps at ht
  unfold area
  linarith only [d₀, df, mul_le_mul_of_nonneg_left ht (sub_nonneg.mpr hxy)]

def roots (D v0 vf vMax aMax jMax : ℝ) : Set ℝ :=
  Icc (max v0 vf) vMax ∩ {m | coastFree v0 vf aMax jMax m = D}

/-- First no-cruise root, or a cruise at the speed limit if no such root exists. -/
noncomputable def upperTime (D v0 vf vMax aMax jMax : ℝ) : ℝ := by
  classical
  exact if (roots D v0 vf vMax aMax jMax).Nonempty then
    ramps v0 vf aMax jMax (sInf (roots D v0 vf vMax aMax jMax))
  else ramps v0 vf aMax jMax vMax + (D - coastFree v0 vf aMax jMax vMax) / vMax

private lemma crossing (ha : 0 < aMax) (hj : 0 < jMax)
    (hd : coastFree v0 vf aMax jMax (max v0 vf) ≤ D)
    (hm : M ∈ Icc (max v0 vf) vMax) (hdm : D ≤ coastFree v0 vf aMax jMax M) :
    ∃ m ∈ roots D v0 vf vMax aMax jMax, m ≤ M := by
  obtain ⟨m, hm', he⟩ := intermediate_value_Icc hm.1 (distance_cont ha hj).continuousOn
    (show D ∈ Icc _ _ from ⟨hd, hdm⟩)
  exact ⟨m, ⟨⟨hm'.1, hm'.2.trans hm.2⟩, he⟩, hm'.2⟩

private lemma upper_least (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax)
    (hd : coastFree v0 vf aMax jMax (max v0 vf) ≤ D) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a}
      (upperTime D v0 vf vMax aMax jMax) := by
  let S := roots D v0 vf vMax aMax jMax
  have hcap : vMax ∈ Icc (max v0 vf) vMax :=
    ⟨max_le (le_of_abs_le h0) (le_of_abs_le hf), le_rfl⟩
  -- Below the cap a feasible duration must already bracket a root.
  have early {T} (hT : T ≤ ramps v0 vf aMax jMax vMax) {M}
      (hm : M ∈ Icc (max v0 vf) vMax) (ht : ramps v0 vf aMax jMax M ≤ T)
      (hb : D ≤ area v0 vf aMax jMax M T) : ∃ m ∈ S, ramps v0 vf aMax jMax m ≤ T := by
    obtain ⟨y, hy, he⟩ := intermediate_value_Icc hm.2 (ramps_cont ha hj).continuousOn
      (show T ∈ Icc _ _ from ⟨ht, hT⟩)
    have hy' : y ∈ Icc (max v0 vf) vMax := ⟨hm.1.trans hy.1, hy.2⟩
    have hd' : D ≤ coastFree v0 vf aMax jMax y := by
      rw [coastFree, he]
      exact hb.trans (area_mono ha hj hm.1 hy.1 he.le)
    obtain ⟨m, hm', hmy⟩ := crossing ha hj hd hy' hd'
    exact ⟨m, hm', ((ramps_mono ha hj) hm'.1.1 hy'.1 hmy).trans_eq he⟩
  unfold upperTime
  split_ifs with hS
  · have closed : IsClosed S := isClosed_Icc.inter (isClosed_eq (distance_cont ha hj) continuous_const)
    have hleast := closed.isLeast_csInf hS ⟨max v0 vf, fun _ h => h.1.1⟩
    have hm := hleast.1.1
    have he : coastFree v0 vf aMax jMax (sInf S) = D := hleast.1.2
    refine ⟨?_, ?_⟩
    · have h := exists_peak ha hj h0 hf hm le_rfl
      unfold coastFree at he
      rw [he] at h
      exact h
    rintro T ⟨a, h⟩
    rcases le_total T (ramps v0 vf aMax jMax vMax) with ht | ht
    · obtain ⟨x, hx, ht', hb⟩ := h.peak_bounds ha hj
      obtain ⟨m, hm', htime⟩ := early ht hx ht' hb
      exact ((ramps_mono ha hj) hm.1 hm'.1.1 (hleast.2 hm')).trans htime
    · exact ((ramps_mono ha hj) hm.1 hcap.1 hm.2).trans ht
  · have hd' : coastFree v0 vf aMax jMax vMax ≤ D := by
      by_contra! hlt
      obtain ⟨m, hm, _⟩ := crossing ha hj hd hcap hlt.le
      exact hS ⟨m, hm⟩
    refine ⟨?_, ?_⟩
    · have fit : ramps v0 vf aMax jMax vMax ≤ ramps v0 vf aMax jMax vMax +
          (D - coastFree v0 vf aMax jMax vMax) / vMax :=
        le_add_of_nonneg_right (div_nonneg (sub_nonneg.mpr hd') hv.le)
      have h := exists_peak ha hj h0 hf hcap fit
      have eq : area v0 vf aMax jMax vMax (ramps v0 vf aMax jMax vMax +
          (D - coastFree v0 vf aMax jMax vMax) / vMax) = D := by
        unfold coastFree area
        rw [mul_add, mul_div_cancel₀ _ hv.ne']
        ring
      rw [eq] at h
      exact h
    rintro T ⟨a, h⟩
    obtain ⟨m, hm, ht, hb⟩ := h.peak_bounds ha hj
    have fit : ramps v0 vf aMax jMax vMax ≤ T := by
      by_contra! hlt
      obtain ⟨x, hx, _⟩ := early hlt.le hm ht hb
      exact hS ⟨x, hx⟩
    have hbound := hb.trans (area_mono ha hj hm.1 hm.2 fit)
    rw [add_comm, ← le_sub_iff_add_le, div_le_iff₀ hv]
    unfold coastFree area
    unfold area at hbound
    linarith

/-- Displacement of the direct velocity change, with no intervening cruise. -/
noncomputable def direct (v0 vf aMax jMax : ℝ) :=
  (v0 + vf) * tr aMax jMax |vf - v0| / 2

private lemma base_eq (hj : 0 < jMax) :
    coastFree v0 vf aMax jMax (max v0 vf) = direct v0 vf aMax jMax := by
  have hz : tr aMax jMax 0 = 0 := by
    simp [tr, Jerk1D.tStar, div_nonneg (sq_nonneg aMax) hj.le]
  unfold coastFree area ramps direct
  rcases le_total v0 vf with h | h
  · rw [max_eq_right h, abs_of_nonneg (sub_nonneg.mpr h), sub_self, hz]
    ring
  · rw [max_eq_left h, abs_of_nonpos (sub_nonpos.mpr h), neg_sub, sub_self, hz]
    ring

/-- Select the peak or trough side of the direct ramp. Equality selects the first
root at the endpoint, including duration zero for identical states. -/
noncomputable def tStar (D v0 vf vMax aMax jMax : ℝ) : ℝ :=
  if direct v0 vf aMax jMax ≤ D then upperTime D v0 vf vMax aMax jMax
  else upperTime (-D) (-v0) (-vf) vMax aMax jMax

/-- The first envelope crossing is attained and no admissible motion is faster. -/
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a} (tStar D v0 vf vMax aMax jMax) := by
  unfold tStar
  split_ifs with hd
  · exact upper_least hv ha hj h0 hf (by rwa [base_eq hj])
  have hn : coastFree (-v0) (-vf) aMax jMax (max (-v0) (-vf)) ≤ -D := by
    rw [base_eq hj, direct, neg_sub_neg, abs_sub_comm v0 vf]
    unfold direct at hd
    linarith
  have h := upper_least hv ha hj (by simpa using h0) (by simpa using hf) hn
  refine ⟨?_, ?_⟩
  · obtain ⟨a, hm⟩ := h.1
    exact ⟨_, by simpa only [neg_neg] using hm.mirror⟩
  rintro T ⟨a, hm⟩
  exact h.2 ⟨_, hm.mirror⟩

/-- A motion at `tStar` exists for every signed displacement and in-limit endpoint pair. -/
theorem exists_motion (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    ∃ a, Motion D v0 vf vMax aMax jMax (tStar D v0 vf vMax aMax jMax) a :=
  (fastest_isLeast hv ha hj h0 hf).1

end Trajectories.PositionJerkState1D

/-! ### The accelerations form a compact set

Extend each acceleration constantly outside its interval, to use one space for every duration. -/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel)

variable {v0 A J : ℝ}

/-- Accelerations bounded by `A` with jerk at most `J`, on the whole line. -/
def controls (A J : ℝ) : Set (ℝ → ℝ) :=
  {a | ∀ t, a t ∈ Icc (-A) A} ∩ {a | ∀ s t, |a t - a s| ≤ J * |t - s|}

lemma compact_controls : IsCompact (controls A J) := by
  refine (isCompact_pi_infinite (s := fun _ : ℝ => Icc (-A) A)
    (fun _ => isCompact_Icc)).inter_right ?_
  simp only [ofPred_forall]
  exact isClosed_iInter fun _ => isClosed_iInter fun _ =>
    isClosed_le (by fun_prop) continuous_const

-- Common jerk control upgrades pointwise convergence to joint continuity.
lemma eval_cont : Continuous fun p : controls A J × ℝ => p.1.val p.2 := by
  rw [continuous_iff_continuousAt]
  intro p
  have hc : Continuous fun q : controls A J × ℝ =>
      J * |q.2 - p.2| + |q.1.val p.2 - p.1.val p.2| :=
    (continuous_const.mul (continuous_snd.sub continuous_const).abs).add
      (((continuous_apply p.2).comp (continuous_subtype_val.comp continuous_fst)).sub
        continuous_const).abs
  apply Metric.continuousAt_iff'.mpr
  intro ε hε
  filter_upwards [hc.continuousAt.eventually (gt_mem_nhds
    (show J * |p.2 - p.2| + |p.1.val p.2 - p.1.val p.2| < ε by simpa))] with q hq
  rw [Real.dist_eq]
  exact lt_of_le_of_lt ((abs_sub_le _ (q.1.val p.2) _).trans
    (add_le_add_left (q.1.property.2 p.2 q.2) _)) hq

end Trajectories.PositionJerkGeneral1D
