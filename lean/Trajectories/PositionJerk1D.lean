import Trajectories.Jerk1D

/-!
# Time-optimal rest-to-rest position control with bounded jerk

The rising S-curve bounds the velocity of any admissible motion with the same peak.
Applying the bound from both ends limits the distance at a given duration.
-/

namespace Trajectories.PositionJerk1D

open MeasureTheory intervalIntegral Set

/-- `a` is the acceleration of a rest-to-rest motion over `[0, T]` covering `D` within the limits. -/
def Moves (D vMax aMax jMax T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = 0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ jMax * |s - r|) ∧
    (∀ t ∈ Icc 0 T, |∫ s in (0)..t, a s| ≤ vMax) ∧ (∫ s in (0)..T, a s) = 0 ∧
    (∫ t in (0)..T, ∫ s in (0)..t, a s) = D

/-- Fastest time to change velocity by `w` with zero acceleration at both ends. -/
noncomputable abbrev tr (aMax jMax w : ℝ) : ℝ := Jerk1D.tStar w aMax jMax

/-- Peak velocity for a move without a cruise. -/
noncomputable def vPeak (D aMax jMax : ℝ) : ℝ :=
  if D ≤ 2 * aMax ^ 3 / jMax ^ 2 then
    (D * Real.sqrt jMax / 2) ^ (2 / 3 : ℝ)
  else
    (-(aMax ^ 2 / jMax) + Real.sqrt ((aMax ^ 2 / jMax) ^ 2 + 4 * aMax * D)) / 2

/-- The rise time plus the distance divided by the speed limit if there is a cruise,
or twice the rise time to the peak otherwise. -/
noncomputable def tStar (D vMax aMax jMax : ℝ) : ℝ :=
  if vMax * tr aMax jMax vMax ≤ D then tr aMax jMax vMax + D / vMax
  else 2 * tr aMax jMax (vPeak D aMax jMax)

noncomputable def velocity (a : ℝ → ℝ) (t : ℝ) : ℝ := ∫ s in (0)..t, a s

/-- The velocity of the fastest rise to `w`, held at `w` after the rise. -/
noncomputable def rise (aMax jMax w t : ℝ) : ℝ :=
  velocity (Position1D.profile aMax jMax (tr aMax jMax w)) (min t (tr aMax jMax w))

variable {D vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

private lemma profile_moves (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax) :
    Position1D.Moves M aMax jMax (tr aMax jMax M)
      (Position1D.profile aMax jMax (tr aMax jMax M)) :=
  Position1D.moves_profile hM ha hj

lemma continuousOn_of_jerk (hj : 0 ≤ jMax)
    (hl : ∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ jMax * |s - r|) :
    ContinuousOn a (Icc 0 T) := by
  have h : LipschitzOnWith ⟨jMax, hj⟩ a (Icc 0 T) :=
    LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
      simp only [Real.dist_eq]
      exact hl r hr s hs
  exact h.continuousOn

lemma integrableOn_segment (hc : ContinuousOn a (Icc 0 T))
    {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T) :
    IntervalIntegrable a volume r s :=
  (hc.mono (by rw [uIcc_of_le hrs]; exact Icc_subset_Icc hr hs)).intervalIntegrable

lemma continuousOn_velocity (hc : ContinuousOn a (Icc 0 T)) (hT : 0 ≤ T) :
    ContinuousOn (velocity a) (Icc 0 T) := by
  rw [← uIcc_of_le hT]
  exact continuousOn_primitive_interval' (integrableOn_segment hc le_rfl hT le_rfl)
    left_mem_uIcc

/-- Even if the acceleration is already large, the velocity must leave enough room for
the rise forced by the jerk limit before that acceleration can reach zero. -/
theorem le_rise_of_changes {dv : ℝ} (h : Jerk1D.Changes dv aMax jMax T a)
    (ha : 0 < aMax) (hj : 0 < jMax)
    (hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity a t ≤ rise aMax jMax M t := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  have hp := profile_moves hM ha hj
  have harea : velocity p R = M := hp.2.2.2.2.2
  have pc := Position1D.profile_continuous aMax jMax R
  obtain ⟨hT, h0, hend, habs, hl, -⟩ := h
  have hc := continuousOn_of_jerk hj.le hl
  have hi {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T) :=
    integrableOn_segment hc hr hrs hs
  change velocity a t ≤ velocity p (min t R)
  by_cases hlate : R ≤ t
  · rw [min_eq_right hlate, harea]
    exact hmax t ht
  have htR : t ≤ R := (lt_of_not_ge hlate).le
  rw [min_eq_left htR]
  by_cases hhigh : jMax * (R - t) ≤ a t
  · let δ := a t / jMax
    have hα : 0 ≤ a t := (mul_nonneg hj.le (sub_nonneg.mpr htR)).trans hhigh
    have hδ : 0 ≤ δ := div_nonneg hα hj.le
    have hendbound := hl T ⟨hT, le_rfl⟩ t ht
    rw [hend, sub_zero, abs_of_nonneg hα, abs_of_nonpos (sub_nonpos.mpr ht.2),
      neg_sub] at hendbound
    have hu : t + δ ≤ T := by
      have := (div_le_iff₀ hj).2 (by simpa [mul_comm] using hendbound)
      change a t / jMax ≤ T - t at this
      linarith
    have htu : t ≤ t + δ := le_add_of_nonneg_right hδ
    have hlin : (∫ s in t..(t + δ), jMax * (t + δ - s)) ≤ ∫ s in t..(t + δ), a s := by
      refine integral_mono_on htu (Position1D.ii_mul_sub _ _ _ _) (hi ht.1 htu hu) ?_
      intro s hs
      have hb := neg_le_of_abs_le (hl t ht s ⟨ht.1.trans hs.1, hs.2.trans hu⟩)
      rw [abs_of_nonneg (sub_nonneg.mpr hs.1)] at hb
      have he : jMax * δ = a t := mul_div_cancel₀ _ hj.ne'
      linarith [show jMax * (t + δ - s) = a t - jMax * (s - t) by
        calc
          _ = jMax * δ - jMax * (s - t) := by ring
          _ = _ := by rw [he]]
    rw [Position1D.integral_mul_sub, sub_self, show t + δ - t = δ by ring] at hlin
    have huarea : velocity a t + (∫ s in t..(t + δ), a s) = velocity a (t + δ) :=
      integral_add_adjacent_intervals (hi le_rfl ht.1 ht.2) (hi ht.1 htu hu)
    have htail : (∫ s in t..R, p s) ≤ ∫ s in t..R, jMax * (R - s) :=
      integral_mono_on htR (pc.intervalIntegrable _ _) (Position1D.ii_mul_sub _ _ _ _)
        fun s _ => (min_le_right _ _).trans (min_le_right _ _)
    rw [Position1D.integral_mul_sub, sub_self] at htail
    have hδlarge : R - t ≤ δ := (le_div_iff₀ hj).2 (by simpa [mul_comm] using hhigh)
    have hsq := pow_le_pow_left₀ (sub_nonneg.mpr htR) hδlarge 2
    have hcost := mul_le_mul_of_nonneg_left (div_le_div_of_nonneg_right hsq (by norm_num : (0 : ℝ) ≤ 2)) hj.le
    have hparea : velocity p t + (∫ s in t..R, p s) = M :=
      (integral_add_adjacent_intervals (pc.intervalIntegrable 0 t) (pc.intervalIntegrable t R)).trans harea
    linarith [hmax (t + δ) ⟨ht.1.trans htu, hu⟩]
  · unfold velocity
    refine integral_mono_on ht.1 (hi le_rfl ht.1 ht.2) (pc.intervalIntegrable _ _) ?_
    intro s hs
    have hsT : s ∈ Icc 0 T := ⟨hs.1, hs.2.trans ht.2⟩
    have hstart := hl 0 ⟨le_rfl, hT⟩ s hsT
    rw [h0, sub_zero, sub_zero, abs_of_nonneg hs.1] at hstart
    have hback := le_of_abs_le (hl t ht s hsT)
    rw [abs_of_nonpos (sub_nonpos.mpr hs.2), neg_sub] at hback
    refine le_min ((le_abs_self _).trans (habs s hsT))
      (le_min ((le_abs_self _).trans hstart) ?_)
    linarith [lt_of_not_ge hhigh]

theorem Moves.le_rise (h : Moves D vMax aMax jMax T a) (ha : 0 < aMax) (hj : 0 < jMax)
    (hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity a t ≤ rise aMax jMax M t := by
  obtain ⟨hT, h0, hend, habs, hl, -, hrest, -⟩ := h
  exact le_rise_of_changes ⟨hT, h0, hend, habs, hl, hrest⟩ ha hj hM hmax ht

lemma velocity_reverse (hc : ContinuousOn a (Icc 0 T)) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity (fun s => -a (T - s)) t = velocity a (T - t) - velocity a T := by
  have ht' : 0 ≤ T - t := sub_nonneg.mpr ht.2
  have htT : T - t ≤ T := sub_le_self _ ht.1
  have h := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl ht' htT)
    (integrableOn_segment hc ht' htT le_rfl)
  unfold velocity
  rw [intervalIntegral.integral_neg, integral_comp_sub_left a T, sub_zero]
  linarith

private lemma Moves.reverse (h : Moves D vMax aMax jMax T a) (hj : 0 ≤ jMax) :
    Moves D vMax aMax jMax T (fun s => -a (T - s)) := by
  obtain ⟨hT, h0, hend, habs, hl, hv, hrest, hD⟩ := h
  have hc := continuousOn_of_jerk hj hl
  have flip {s : ℝ} (hs : s ∈ Icc 0 T) : T - s ∈ Icc 0 T :=
    ⟨sub_nonneg.mpr hs.2, sub_le_self _ hs.1⟩
  have hrev (t : ℝ) (ht : t ∈ Icc 0 T) :
      velocity (fun s => -a (T - s)) t = velocity a (T - t) := by
    rw [velocity_reverse hc ht, show velocity a T = 0 from hrest, sub_zero]
  refine ⟨hT, by simp [hend], by simp [h0], ?_, ?_, ?_, ?_, ?_⟩
  · intro s hs
    simpa only [abs_neg] using habs _ (flip hs)
  · intro r hr s hs
    rw [neg_sub_neg, ← show (T - r) - (T - s) = s - r by ring]
    exact hl _ (flip hs) _ (flip hr)
  · intro t ht
    change |velocity (fun s => -a (T - s)) t| ≤ vMax
    rw [hrev t ht]
    exact hv _ (flip ht)
  · change velocity (fun s => -a (T - s)) T = 0
    rw [hrev T ⟨hT, le_rfl⟩, sub_self]
    simp [velocity]
  · change (∫ t in (0)..T, velocity (fun s => -a (T - s)) t) = D
    calc
      _ = ∫ t in (0)..T, velocity a (T - t) := by
        apply integral_congr
        rw [uIcc_of_le hT]
        exact hrev
      _ = D := by rw [integral_comp_sub_left (velocity a) T, sub_self, sub_zero]; exact hD

/-- Starting from the final rest state gives the same velocity bound in reverse time. -/
theorem Moves.le_rise_reverse (h : Moves D vMax aMax jMax T a) (ha : 0 < aMax) (hj : 0 < jMax)
    (hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity a t ≤ rise aMax jMax M (T - t) := by
  have hc := continuousOn_of_jerk hj.le h.2.2.2.2.1
  have hrest : velocity a T = 0 := h.2.2.2.2.2.2.1
  have flip {s : ℝ} (hs : s ∈ Icc 0 T) : T - s ∈ Icc 0 T :=
    ⟨sub_nonneg.mpr hs.2, sub_le_self _ hs.1⟩
  have hrev (s : ℝ) (hs : s ∈ Icc 0 T) :
      velocity (fun r => -a (T - r)) s = velocity a (T - s) := by
    rw [velocity_reverse hc hs, hrest, sub_zero]
  have hb := (h.reverse hj.le).le_rise ha hj hM (fun s hs => by
    rw [hrev s hs]
    exact hmax _ (flip hs)) (flip ht)
  rwa [hrev _ (flip ht), show T - (T - t) = t by ring] at hb

private lemma profile_nonneg (ha : 0 ≤ aMax) (hj : 0 ≤ jMax) {R s : ℝ} (hs : s ∈ Icc 0 R) :
    0 ≤ Position1D.profile aMax jMax R s :=
  le_min ha (le_min (mul_nonneg hj hs.1) (mul_nonneg hj (sub_nonneg.mpr hs.2)))

private lemma rise_eq_peak (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {t : ℝ} (ht : tr aMax jMax M ≤ t) : rise aMax jMax M t = M := by
  rw [rise, min_eq_right ht]
  exact (profile_moves hM ha hj).2.2.2.2.2

lemma rise_lt_peak (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {t : ℝ} (ht : 0 ≤ t) (htR : t < tr aMax jMax M) : rise aMax jMax M t < M := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  have hc := Position1D.profile_continuous aMax jMax R
  have hpos : 0 < ∫ s in t..R, p s :=
    intervalIntegral_pos_of_pos_on (hc.intervalIntegrable t R) (fun s hs =>
      lt_min ha (lt_min (mul_pos hj (ht.trans_lt hs.1)) (mul_pos hj (sub_pos.mpr hs.2)))) htR
  have h := (integral_add_adjacent_intervals (hc.intervalIntegrable 0 t)
    (hc.intervalIntegrable t R)).trans (profile_moves hM ha hj).2.2.2.2.2
  rw [rise, min_eq_left htR.le, velocity]
  change (∫ s in (0)..t, p s) < M
  linarith

lemma rise_continuous (aMax jMax M : ℝ) : Continuous (rise aMax jMax M) :=
  (continuous_primitive
    (fun r s => (Position1D.profile_continuous aMax jMax (tr aMax jMax M)).intervalIntegrable r s) 0).comp
      (continuous_id.min continuous_const)

lemma integral_rise (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {x : ℝ} (hx : tr aMax jMax M ≤ x) :
    (∫ t in (0)..x, rise aMax jMax M t) = M * (x - tr aMax jMax M / 2) := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  let S := rise aMax jMax M
  have hp := profile_moves hM ha hj
  have pc := Position1D.profile_continuous aMax jMax R
  have sc := rise_continuous aMax jMax M
  have hsym (t : ℝ) (ht : t ∈ Icc 0 R) : S t + S (R - t) = M := by
    have hflip : (∫ s in (0)..(R - t), p s) = ∫ s in t..R, p s := by
      calc
        _ = ∫ s in (0)..(R - t), p (R - s) := by
          apply integral_congr
          intro s _
          simp only [p, Position1D.profile, show R - (R - s) = s by ring, min_comm (jMax * s)]
        _ = _ := by
          rw [integral_comp_sub_left p R, show R - (R - t) = t by ring, sub_zero]
    change rise aMax jMax M t + rise aMax jMax M (R - t) = M
    rw [rise, rise, min_eq_left ht.2, min_eq_left (sub_le_self R ht.1), velocity, velocity]
    change (∫ s in (0)..t, p s) + (∫ s in (0)..(R - t), p s) = M
    rw [hflip, integral_add_adjacent_intervals (pc.intervalIntegrable 0 t)
      (pc.intervalIntegrable t R)]
    exact hp.2.2.2.2.2
  have hsum : (∫ t in (0)..R, S t + S (R - t)) = R * M := by
    calc
      _ = ∫ _ in (0)..R, M := by
        apply integral_congr
        rw [uIcc_of_le hp.1]
        exact hsym
      _ = _ := by rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul]
  have src : Continuous (fun t => S (R - t)) := sc.comp (continuous_const.sub continuous_id)
  rw [integral_add (sc.intervalIntegrable 0 R) (src.intervalIntegrable 0 R),
    integral_comp_sub_left S R, sub_self, sub_zero] at hsum
  have hflat : (∫ t in R..x, S t) = (x - R) * M := by
    calc
      _ = ∫ _ in R..x, M := by
        apply integral_congr
        rw [uIcc_of_le hx]
        exact fun _ ht => rise_eq_peak hM ha hj ht.1
      _ = _ := by rw [intervalIntegral.integral_const, smul_eq_mul]
  change (∫ t in (0)..x, S t) = M * (x - R / 2)
  rw [← integral_add_adjacent_intervals (sc.intervalIntegrable 0 R)
    (sc.intervalIntegrable R x), hflat]
  linarith

/-- A motion that attains the peak velocity `M` needs time for a full rise and fall.
Its distance is bounded by the area of that S-curve with a cruise at `M`. -/
theorem Moves.peak_bounds (h : Moves D vMax aMax jMax T a) (ha : 0 < aMax) (hj : 0 < jMax)
    (hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M)
    {tm : ℝ} (htm : tm ∈ Icc 0 T) (hpeak : velocity a tm = M) :
    2 * tr aMax jMax M ≤ T ∧ D ≤ M * (T - tr aMax jMax M) := by
  let R := tr aMax jMax M
  let S := rise aMax jMax M
  have hleft := h.le_rise ha hj hM hmax htm
  have hright := h.le_rise_reverse ha hj hM hmax htm
  rw [hpeak] at hleft hright
  have hl : R ≤ tm := le_of_not_gt fun hlt =>
    (not_lt_of_ge hleft) (rise_lt_peak hM ha hj htm.1 hlt)
  have hr : R ≤ T - tm := le_of_not_gt fun hlt =>
    (not_lt_of_ge hright) (rise_lt_peak hM ha hj (sub_nonneg.mpr htm.2) hlt)
  have hlong : 2 * R ≤ T := by linarith
  refine ⟨hlong, ?_⟩
  have hmid : 0 ≤ T / 2 := by linarith [h.1]
  have hmidT : T / 2 ≤ T := by linarith [h.1]
  have hvc := continuousOn_velocity (continuousOn_of_jerk hj.le h.2.2.2.2.1) h.1
  have hi₁ := integrableOn_segment hvc le_rfl hmid hmidT
  have hi₂ := integrableOn_segment hvc hmid hmidT le_rfl
  have sc := rise_continuous aMax jMax M
  have hb₁ := integral_mono_on hmid hi₁ (sc.intervalIntegrable 0 (T / 2))
    (fun t ht => h.le_rise ha hj hM hmax ⟨ht.1, ht.2.trans hmidT⟩)
  have hb₂ := integral_mono_on hmidT hi₂ ((sc.comp (continuous_const.sub continuous_id)).intervalIntegrable (T / 2) T)
    (fun t ht => h.le_rise_reverse ha hj hM hmax ⟨hmid.trans ht.1, ht.2⟩)
  change (∫ t in T / 2..T, velocity a t) ≤ (∫ t in T / 2..T, S (T - t)) at hb₂
  rw [integral_comp_sub_left S T, sub_self, show T - T / 2 = T / 2 by ring] at hb₂
  have hS : (∫ t in (0)..T / 2, S t) = M * (T / 2 - R / 2) :=
    integral_rise hM ha hj (by linarith)
  change (∫ t in (0)..T / 2, velocity a t) ≤ (∫ t in (0)..T / 2, S t) at hb₁
  rw [hS] at hb₁ hb₂
  have hdist : (∫ t in (0)..T, velocity a t) = D := h.2.2.2.2.2.2.2
  rw [← integral_add_adjacent_intervals hi₁ hi₂] at hdist
  change D ≤ M * (T - R)
  linarith

/-! ### Minimization over the peak velocity -/

private lemma tr_short {w : ℝ} (hw : w ≤ aMax ^ 2 / jMax) :
    tr aMax jMax w = 2 * Real.sqrt (w / jMax) := ite_eq_left hw

private lemma tr_long {w : ℝ} (hw : aMax ^ 2 / jMax < w) :
    tr aMax jMax w = w / aMax + aMax / jMax := ite_eq_right hw.not_ge

private lemma tr_nonneg {w : ℝ} (hw : 0 ≤ w) (ha : 0 < aMax) (hj : 0 < jMax) :
    0 ≤ tr aMax jMax w :=
  Position1D.tStar_nonneg hw ha hj

lemma tr_strictMono (ha : 0 < aMax) (hj : 0 < jMax) :
    StrictMonoOn (tr aMax jMax) (Ici 0) := by
  intro u hu w _ huw
  by_cases hw : w ≤ aMax ^ 2 / jMax
  · rw [tr_short (huw.le.trans hw), tr_short hw]
    exact mul_lt_mul_of_pos_left
      (Real.sqrt_lt_sqrt (div_nonneg hu hj.le) (div_lt_div_of_pos_right huw hj)) (by norm_num)
  rw [tr_long (lt_of_not_ge hw)]
  have hlin := add_lt_add_left (div_lt_div_of_pos_right huw ha) (aMax / jMax)
  by_cases hu' : u ≤ aMax ^ 2 / jMax
  · rw [tr_short hu']
    exact (Position1D.two_sqrt_le_add_div hu ha hj).trans_lt hlin
  · rw [tr_long (lt_of_not_ge hu')]
    exact hlin

lemma tr_ratio_antitone (ha : 0 < aMax) (hj : 0 < jMax) :
    AntitoneOn (fun w => tr aMax jMax w / w) (Ioi 0) := by
  let b := aMax ^ 2 / jMax
  have hb : 0 < b := by dsimp [b]; positivity
  have short {x : ℝ} (hx : 0 < x) (hxb : x ≤ b) :
      tr aMax jMax x / x = 2 / (jMax * Real.sqrt (x / jMax)) := by
    rw [tr_short hxb]
    have hs : 0 < Real.sqrt (x / jMax) := Real.sqrt_pos.2 (div_pos hx hj)
    have hsq := Real.sq_sqrt (div_nonneg hx.le hj.le)
    field_simp [hx.ne', hj.ne', hs.ne']
    have hmul := (eq_div_iff hj.ne').mp hsq
    nlinarith
  have long {x : ℝ} (hx : 0 < x) (hbx : b ≤ x) :
      tr aMax jMax x / x = 1 / aMax + (aMax / jMax) / x := by
    rcases hbx.eq_or_lt with rfl | hbx
    · have hbs : b / jMax = (aMax / jMax) ^ 2 := by dsimp [b]; ring
      rw [tr_short (show b ≤ aMax ^ 2 / jMax from le_rfl), hbs,
        Real.sqrt_sq (div_nonneg ha.le hj.le)]
      dsimp [b]
      field_simp [ha.ne', hj.ne']
      ring
    · rw [tr_long hbx]
      field_simp [hx.ne', ha.ne', hj.ne']
  have short_mono {u w : ℝ} (hu : 0 < u) (huw : u ≤ w) (hw : w ≤ b) :
      tr aMax jMax w / w ≤ tr aMax jMax u / u := by
    rw [short hu (huw.trans hw), short (hu.trans_le huw) hw]
    exact div_le_div_of_nonneg_left (by norm_num)
      (mul_pos hj (Real.sqrt_pos.2 (div_pos hu hj)))
      (mul_le_mul_of_nonneg_left (Real.sqrt_le_sqrt (div_le_div_of_nonneg_right huw hj.le)) hj.le)
  have long_mono {u w : ℝ} (hbu : b ≤ u) (huw : u ≤ w) :
      tr aMax jMax w / w ≤ tr aMax jMax u / u := by
    have hu := hb.trans_le hbu
    rw [long hu hbu, long (hu.trans_le huw) (hbu.trans huw)]
    exact add_le_add_right (div_le_div_of_nonneg_left (div_nonneg ha.le hj.le) hu huw) _
  intro u hu w _ huw
  by_cases hw : w ≤ b
  · exact short_mono hu huw hw
  by_cases hbu : b ≤ u
  · exact long_mono hbu huw
  exact (long_mono le_rfl (le_of_not_ge hw)).trans (short_mono hu (le_of_not_ge hbu) le_rfl)

private lemma tr_area_strictMono (ha : 0 < aMax) (hj : 0 < jMax) :
    StrictMonoOn (fun w => w * tr aMax jMax w) (Ici 0) := by
  intro u hu w hw huw
  calc
    u * tr aMax jMax u ≤ w * tr aMax jMax u :=
      mul_le_mul_of_nonneg_right huw.le (tr_nonneg hu ha hj)
    _ < w * tr aMax jMax w :=
      mul_lt_mul_of_pos_left (tr_strictMono ha hj hu hw huw) (lt_of_le_of_lt hu huw)

lemma vPeak_spec (hD : 0 ≤ D) (ha : 0 < aMax) (hj : 0 < jMax) :
    0 ≤ vPeak D aMax jMax ∧ vPeak D aMax jMax * tr aMax jMax (vPeak D aMax jMax) = D := by
  unfold vPeak
  split_ifs with hshort
  · set q := Real.sqrt jMax with hqdef
    have hq : 0 < q := Real.sqrt_pos.2 hj
    have hqj : q ^ 2 = jMax := Real.sq_sqrt hj.le
    set z := D * q / 2 with hz
    have hz0 : 0 ≤ z := by dsimp [z]; positivity
    let u := z ^ (1 / 3 : ℝ)
    have hu : 0 ≤ u := Real.rpow_nonneg hz0 _
    have hu3 : u ^ 3 = z := by
      dsimp [u]
      rw [← Real.rpow_mul_natCast hz0]
      norm_num
    have he : z ^ (2 / 3 : ℝ) = u ^ 2 := by
      dsimp [u]
      rw [← Real.rpow_mul_natCast hz0]
      norm_num
    have hcorner : (aMax / q) ^ 3 = (2 * aMax ^ 3 / jMax ^ 2) * q / 2 := by
      rw [← hqj]
      field_simp [hq.ne']
    have huq : u ≤ aMax / q := by
      apply (pow_le_pow_iff_left₀ hu (div_nonneg ha.le hq.le) (by decide : 3 ≠ 0)).mp
      rw [hu3, hz, hcorner]
      exact div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_right hshort hq.le) (by norm_num)
    have hb : u ^ 2 ≤ aMax ^ 2 / jMax := by
      rw [← hqj, ← div_pow]
      exact pow_le_pow_left₀ hu huq 2
    rw [he, tr_short hb, Real.sqrt_div (sq_nonneg u), Real.sqrt_sq hu]
    refine ⟨sq_nonneg u, ?_⟩
    change u ^ 2 * (2 * (u / q)) = D
    calc
      _ = 2 * u ^ 3 / q := by ring
      _ = D := by rw [hu3, hz]; field_simp [hq.ne']
  · let b := aMax ^ 2 / jMax
    let d := b ^ 2 + 4 * aMax * D
    let w := (-b + Real.sqrt d) / 2
    have hb : 0 < b := by dsimp [b]; positivity
    have hd : 0 ≤ d := by dsimp [d]; positivity
    have hw : 0 ≤ w := by
      have hs : b ≤ Real.sqrt d := Real.le_sqrt_of_sq_le
        (le_add_of_nonneg_right (by positivity : 0 ≤ 4 * aMax * D))
      dsimp [w]
      linarith
    have hroot : w ^ 2 + b * w = aMax * D := by
      have hs := Real.sq_sqrt hd
      dsimp [w, d] at *
      nlinarith
    have hcross : b < w := by
      by_contra! hwb
      have hs := pow_le_pow_left₀ hw hwb 2
      have hm := mul_le_mul_of_nonneg_left hwb hb.le
      have hcut : 2 * b ^ 2 = aMax * (2 * aMax ^ 3 / jMax ^ 2) := by dsimp [b]; ring
      have hlt := mul_lt_mul_of_pos_left (lt_of_not_ge hshort) ha
      linarith
    change 0 ≤ w ∧ w * tr aMax jMax w = D
    refine ⟨hw, ?_⟩
    rw [tr_long hcross]
    apply (mul_left_inj' ha.ne').mp
    calc
      _ = w ^ 2 + b * w := by
        dsimp [b]
        field_simp [ha.ne', hj.ne']
      _ = _ := by simpa only [mul_comm] using hroot

private lemma tStar_zero (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    tStar 0 vMax aMax jMax = 0 := by
  have htr : tr aMax jMax 0 = 0 := by rw [tr_short (by positivity)]; simp
  have hpos : 0 < vMax * tr aMax jMax vMax := by
    have h := tr_area_strictMono ha hj (mem_Ici.mpr (le_refl (0 : ℝ))) hv.le hv
    simpa only [zero_mul] using h
  have hpeak : vPeak 0 aMax jMax = 0 := by
    rw [vPeak, ite_eq_left (by positivity)]
    simp [Real.zero_rpow (by norm_num : (2 / 3 : ℝ) ≠ 0)]
  simp [tStar, hpos.not_ge, hpeak, htr]

private lemma time_compare (ha : 0 < aMax) (hj : 0 < jMax) {u w : ℝ}
    (hu : 0 < u) (huw : u ≤ w) (hD : w * tr aMax jMax w ≤ D) :
    tr aMax jMax w + D / w ≤ tr aMax jMax u + D / u := by
  have hw := hu.trans_le huw
  have hratio := tr_ratio_antitone ha hj hu hw huw
  have hr := mul_le_mul_of_nonneg_right ((div_le_div_iff₀ hw hu).mp hratio) hu.le
  have hdist := (mul_le_mul_of_nonneg_right huw (tr_nonneg hw.le ha hj)).trans hD
  have hdiff := mul_le_mul_of_nonneg_right hdist (sub_nonneg.mpr huw)
  apply le_of_mul_le_mul_right _ (mul_pos hu hw)
  have h₁ : (tr aMax jMax w + D / w) * (u * w) = tr aMax jMax w * (u * w) + D * u := by
    field_simp [hw.ne']
  have h₂ : (tr aMax jMax u + D / u) * (u * w) = tr aMax jMax u * (u * w) + D * w := by
    field_simp [hu.ne']
  rw [h₁, h₂]
  linarith only [hr, hdiff]

/-- Every admissible rest-to-rest motion takes at least the S-curve duration. -/
theorem Moves.tStar_le (h : Moves D vMax aMax jMax T a)
    (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    tStar D vMax aMax jMax ≤ T := by
  have hvc := continuousOn_velocity (continuousOn_of_jerk hj.le h.2.2.2.2.1) h.1
  obtain ⟨tm, htm, hmax⟩ := isCompact_Icc.exists_isMaxOn (nonempty_Icc.2 h.1) hvc
  let M := velocity a tm
  have hbound (t : ℝ) (ht : t ∈ Icc 0 T) : velocity a t ≤ M := hmax ht
  have hM : 0 ≤ M := by simpa [velocity] using hbound 0 ⟨le_rfl, h.1⟩
  have hMv : M ≤ vMax := (le_abs_self _).trans (h.2.2.2.2.2.1 tm htm)
  obtain ⟨hdur, hdist⟩ := h.peak_bounds ha hj hM hbound htm rfl
  rcases hM.eq_or_lt with hzero | hM
  · have hD0 : D = 0 := by
      rw [← hzero, zero_mul] at hdist
      exact hdist.antisymm hD
    rw [hD0, tStar_zero hv ha hj]
    exact h.1
  have htime : tr aMax jMax M + D / M ≤ T := by
    have hdiv : D / M ≤ T - tr aMax jMax M :=
      (div_le_iff₀ hM).2 (by rw [mul_comm]; exact hdist)
    linarith
  unfold tStar
  split_ifs with hcruise
  · exact (time_compare ha hj hM hMv hcruise).trans htime
  · obtain ⟨hp, hparea⟩ := vPeak_spec hD ha hj
    by_cases hpm : vPeak D aMax jMax ≤ M
    · have htr := (tr_strictMono ha hj).monotoneOn hp hM.le hpm
      linarith
    · have hlt := lt_of_not_ge hpm
      have hpp := hM.trans hlt
      have hdiv : D / vPeak D aMax jMax = tr aMax jMax (vPeak D aMax jMax) :=
        (div_eq_iff hpp.ne').2 (by simpa only [mul_comm] using hparea.symm)
      have := time_compare ha hj hM hlt.le hparea.le
      rw [hdiv] at this
      linarith

/-! ### The S-curve attains the bound -/

private noncomputable def pulse (aMax jMax w t : ℝ) : ℝ :=
  max 0 (Position1D.profile aMax jMax (tr aMax jMax w) t)

/-- The acceleration of a full rise, a cruise, and a reflected fall. -/
noncomputable def profile (aMax jMax w T t : ℝ) : ℝ :=
  pulse aMax jMax w t - pulse aMax jMax w (T - t)

private lemma pulse_continuous (aMax jMax w : ℝ) : Continuous (pulse aMax jMax w) :=
  continuous_const.max (Position1D.profile_continuous aMax jMax (tr aMax jMax w))

private lemma pulse_eq_zero (hj : 0 ≤ jMax) {t : ℝ} (ht : tr aMax jMax M ≤ t) :
    pulse aMax jMax M t = 0 :=
  max_eq_left ((min_le_right _ _).trans ((min_le_right _ _).trans
    (mul_nonpos_of_nonneg_of_nonpos hj (sub_nonpos.mpr ht))))

private lemma pulse_zero : pulse aMax jMax M 0 = 0 :=
  max_eq_left ((min_le_right _ _).trans ((min_le_left _ _).trans_eq (mul_zero _)))

private lemma pulse_lip (hj : 0 ≤ jMax) (r s : ℝ) :
    |pulse aMax jMax M s - pulse aMax jMax M r| ≤ jMax * |s - r| := by
  unfold pulse
  exact (abs_max_sub_max_le_max _ _ _ _).trans (max_le (by simp; positivity)
    (Position1D.abs_profile_sub hj _ _))

private lemma velocity_pulse (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {t : ℝ} (ht : 0 ≤ t) :
    velocity (pulse aMax jMax M) t = rise aMax jMax M t := by
  let R := tr aMax jMax M
  let q := pulse aMax jMax M
  let p := Position1D.profile aMax jMax R
  have hc := pulse_continuous aMax jMax M
  have hR : 0 ≤ R := tr_nonneg hM ha hj
  have he (x : ℝ) (hx : x ∈ Icc 0 R) : velocity q x = velocity p x := by
    unfold velocity
    apply integral_congr
    rw [uIcc_of_le hx.1]
    exact fun s hs => max_eq_right (profile_nonneg ha.le hj.le ⟨hs.1, hs.2.trans hx.2⟩)
  change velocity q t = velocity p (min t R)
  rcases le_total t R with htR | hRt
  · rw [min_eq_left htR, he t ⟨ht, htR⟩]
  · have htail : (∫ s in R..t, q s) = 0 := by
      calc
        _ = ∫ _ in R..t, (0 : ℝ) := by
          apply integral_congr
          rw [uIcc_of_le hRt]
          exact fun s hs => pulse_eq_zero hj.le hs.1
        _ = 0 := by simp
    rw [min_eq_right hRt, velocity, ← integral_add_adjacent_intervals
      (hc.intervalIntegrable 0 R) (hc.intervalIntegrable R t), htail, add_zero]
    exact he R ⟨hR, le_rfl⟩

private lemma rise_bounds (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax) {t : ℝ} (ht : 0 ≤ t) :
    0 ≤ rise aMax jMax M t ∧ rise aMax jMax M t ≤ M := by
  rw [← velocity_pulse hM ha hj ht]
  have hq (s : ℝ) : 0 ≤ pulse aMax jMax M s := le_max_left _ _
  refine ⟨integral_nonneg ht (fun s _ => hq s), ?_⟩
  let R := tr aMax jMax M
  rcases le_total t R with htR | hRt
  · have hc := pulse_continuous aMax jMax M
    have hh : velocity (pulse aMax jMax M) t + (∫ s in t..R, pulse aMax jMax M s) =
        velocity (pulse aMax jMax M) R :=
      integral_add_adjacent_intervals (hc.intervalIntegrable 0 t) (hc.intervalIntegrable t R)
    have harea : velocity (pulse aMax jMax M) R = M :=
      (velocity_pulse hM ha hj (tr_nonneg hM ha hj)).trans (rise_eq_peak hM ha hj le_rfl)
    have htail : 0 ≤ ∫ s in t..R, pulse aMax jMax M s :=
      integral_nonneg htR (fun s _ => hq s)
    linarith
  · rw [velocity_pulse hM ha hj ht, rise_eq_peak hM ha hj hRt]

/-- With room for both ramps and a cruise, the S-curve covers `M * (T - tr aMax jMax M)`. -/
theorem moves_profile_of (hM : 0 ≤ M) (hMv : M ≤ vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hfit : 2 * tr aMax jMax M ≤ T) (hD : M * (T - tr aMax jMax M) = D) :
    Moves D vMax aMax jMax T (profile aMax jMax M T) := by
  let R := tr aMax jMax M
  let q := pulse aMax jMax M
  let S := rise aMax jMax M
  let A := profile aMax jMax M T
  have hR : 0 ≤ R := tr_nonneg hM ha hj
  have hmid : R ≤ T / 2 := by linarith
  have hT : 0 ≤ T := by linarith
  have hRT : R ≤ T := by linarith
  have qc := pulse_continuous aMax jMax M
  have sc := rise_continuous aMax jMax M
  have left_eq (t : ℝ) (ht : t ≤ T / 2) : A t = q t := by
    change q t - q (T - t) = q t
    have hqz : q (T - t) = 0 := pulse_eq_zero hj.le (show R ≤ T - t by linarith)
    rw [hqz, sub_zero]
  have right_eq (t : ℝ) (ht : T / 2 ≤ t) : A t = -q (T - t) := by
    change q t - q (T - t) = -q (T - t)
    have hqz : q t = 0 := pulse_eq_zero hj.le (hmid.trans ht)
    rw [hqz, zero_sub]
  have lip_left {r s : ℝ} (hr : r ≤ T / 2) (hs : s ≤ T / 2) :
      |A s - A r| ≤ jMax * |s - r| := by
    rw [left_eq r hr, left_eq s hs]
    exact pulse_lip hj.le r s
  have lip_right {r s : ℝ} (hr : T / 2 ≤ r) (hs : T / 2 ≤ s) :
      |A s - A r| ≤ jMax * |s - r| := by
    rw [right_eq r hr, right_eq s hs, neg_sub_neg,
      ← show (T - r) - (T - s) = s - r by ring]
    exact pulse_lip hj.le (T - s) (T - r)
  have lip_ordered {r s : ℝ} (hrs : r ≤ s) : |A s - A r| ≤ jMax * |s - r| := by
    by_cases hs : s ≤ T / 2
    · exact lip_left (hrs.trans hs) hs
    by_cases hr : T / 2 ≤ r
    · exact lip_right hr (hr.trans hrs)
    have hr' : r ≤ T / 2 := (lt_of_not_ge hr).le
    have hs' : T / 2 ≤ s := (lt_of_not_ge hs).le
    calc
      _ ≤ |A s - A (T / 2)| + |A (T / 2) - A r| := abs_sub_le _ _ _
      _ ≤ jMax * |s - T / 2| + jMax * |T / 2 - r| :=
        add_le_add (lip_right le_rfl hs') (lip_left hr' le_rfl)
      _ = _ := by
        rw [abs_of_nonneg (sub_nonneg.mpr hs'), abs_of_nonneg (sub_nonneg.mpr hr'),
          abs_of_nonneg (sub_nonneg.mpr hrs)]
        ring
  have hqbound (s : ℝ) : |q s| ≤ aMax := by
    rw [abs_of_nonneg (le_max_left _ _)]
    exact max_le ha.le (min_le_left _ _)
  have hvel (t : ℝ) (ht : t ∈ Icc 0 T) : velocity A t = S t + S (T - t) - M := by
    have hsum : velocity A t = velocity q t + velocity (fun s => -q (T - s)) t := by
      have qrev : Continuous (fun s => -q (T - s)) := (qc.comp (continuous_const.sub continuous_id)).neg
      unfold velocity
      rw [← integral_add (qc.intervalIntegrable 0 t) (qrev.intervalIntegrable 0 t)]
      exact integral_congr fun s _ => sub_eq_add_neg (q s) (q (T - s))
    rw [hsum, velocity_reverse qc.continuousOn ht, velocity_pulse hM ha hj ht.1,
      velocity_pulse hM ha hj (sub_nonneg.mpr ht.2), velocity_pulse hM ha hj hT,
      rise_eq_peak hM ha hj hRT]
    change S t + (S (T - t) - M) = S t + S (T - t) - M
    ring
  have hq0 : q 0 = 0 := pulse_zero
  refine ⟨hT, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · change A 0 = 0
    rw [left_eq 0 (by linarith), hq0]
  · change A T = 0
    rw [right_eq T (by linarith), sub_self, hq0, neg_zero]
  · intro s _
    change |A s| ≤ aMax
    rcases le_total s (T / 2) with hs | hs
    · rw [left_eq s hs]
      exact hqbound s
    · rw [right_eq s hs, abs_neg]
      exact hqbound (T - s)
  · intro r _ s _
    change |A s - A r| ≤ jMax * |s - r|
    rcases le_total r s with hrs | hrs
    · exact lip_ordered hrs
    · rw [abs_sub_comm (A s), abs_sub_comm s]
      exact lip_ordered hrs
  · intro t ht
    change |velocity A t| ≤ vMax
    rw [hvel t ht]
    rcases le_total t (T / 2) with hs | hs
    · have hsat : S (T - t) = M := rise_eq_peak hM ha hj (by linarith)
      rw [hsat, add_sub_cancel_right]
      obtain ⟨hlo, hhi⟩ := rise_bounds hM ha hj ht.1
      exact (abs_of_nonneg hlo).trans_le (hhi.trans hMv)
    · have hsat : S t = M := rise_eq_peak hM ha hj (hmid.trans hs)
      rw [hsat, add_sub_cancel_left]
      obtain ⟨hlo, hhi⟩ := rise_bounds hM ha hj (sub_nonneg.mpr ht.2)
      exact (abs_of_nonneg hlo).trans_le (hhi.trans hMv)
  · change velocity A T = 0
    have hz : S 0 = 0 := by
      change velocity (Position1D.profile aMax jMax R) (min 0 R) = 0
      rw [min_eq_left hR]
      simp [velocity]
    rw [hvel T ⟨hT, le_rfl⟩, sub_self, hz, show S T = M from rise_eq_peak hM ha hj hRT]
    ring
  · change (∫ t in (0)..T, velocity A t) = D
    have hcalc : (∫ t in (0)..T, velocity A t) = ∫ t in (0)..T, S t + S (T - t) - M := by
      apply integral_congr
      rw [uIcc_of_le hT]
      exact hvel
    have src : Continuous (fun t => S (T - t)) := sc.comp (continuous_const.sub continuous_id)
    have hs₁ : IntervalIntegrable S volume 0 T := sc.intervalIntegrable 0 T
    have hs₂ : IntervalIntegrable (fun t => S (T - t)) volume 0 T := src.intervalIntegrable 0 T
    have hsarea : (∫ t in (0)..T, S t) = M * (T - R / 2) := integral_rise hM ha hj hRT
    rw [hcalc, integral_sub (hs₁.add hs₂) intervalIntegrable_const, integral_add hs₁ hs₂,
      integral_comp_sub_left S T, sub_self, sub_zero, hsarea,
      intervalIntegral.integral_const, sub_zero, smul_eq_mul, ← hD]
    ring

/-- An S-curve with a speed-limited cruise or a distance-limited peak attains the proposed duration. -/
theorem exists_moves_tStar (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    ∃ a, Moves D vMax aMax jMax (tStar D vMax aMax jMax) a := by
  unfold tStar
  split_ifs with hcruise
  · have hlong : tr aMax jMax vMax ≤ D / vMax :=
      (le_div_iff₀ hv).2 (by rwa [mul_comm])
    refine ⟨_, moves_profile_of hv.le le_rfl ha hj (by linarith [hlong]) ?_⟩
    rw [show tr aMax jMax vMax + D / vMax - tr aMax jMax vMax = D / vMax by ring,
      mul_div_cancel₀ _ hv.ne']
  · obtain ⟨hp, hparea⟩ := vPeak_spec hD ha hj
    have hpv : vPeak D aMax jMax ≤ vMax := by
      by_contra! h
      exact hcruise ((tr_area_strictMono ha hj hv.le hp h).le.trans_eq hparea)
    refine ⟨_, moves_profile_of hp hpv ha hj le_rfl ?_⟩
    rw [show 2 * tr aMax jMax (vPeak D aMax jMax) - tr aMax jMax (vPeak D aMax jMax) =
      tr aMax jMax (vPeak D aMax jMax) by ring]
    exact hparea

/-- The seven-phase S-curve, including the cases with zero-length phases, attains the least time. -/
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
  ⟨exists_moves_tStar hD hv ha hj, fun _ ⟨_, h⟩ => h.tStar_le hD hv ha hj⟩

end Trajectories.PositionJerk1D
