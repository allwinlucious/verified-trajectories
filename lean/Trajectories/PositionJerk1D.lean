import Trajectories.Jerk1D
import Trajectories.Model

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

/-- The rise time to the peak velocity of an S-curve with jerk phases of length `r` and holds of length `h`. -/
private lemma tr_phases {r h : ℝ} (ha : 0 < aMax) (hj : 0 < jMax) (hr : 0 ≤ r) (hh : 0 ≤ h)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0) :
    tr aMax jMax (jMax * r * (r + h)) = 2 * r + h := by
  rcases hh.eq_or_lt with rfl | hpos
  · have hle : jMax * r * (r + 0) ≤ aMax ^ 2 / jMax := by
      rw [le_div_iff₀ hj]
      nlinarith [mul_nonneg hj.le hr]
    rw [tr_short hle, show jMax * r * (r + 0) / jMax = r ^ 2 by field_simp; ring, Real.sqrt_sq hr]
    ring
  · have hfull : aMax = jMax * r := by
      rcases mul_eq_zero.mp hhold with h0 | h0 <;> linarith
    have hr' : 0 < r := pos_of_mul_pos_right (hfull ▸ ha) hj.le
    subst hfull
    have hlt : (jMax * r) ^ 2 / jMax < jMax * r * (r + h) := by
      rw [div_lt_iff₀ hj]
      nlinarith [mul_pos (mul_pos hj hj) (mul_pos hr' hpos)]
    rw [tr_long hlt]
    field_simp
    ring

/-- **The least time from the phase lengths.** An S-curve with jerk phases `r`, holds `h` and a cruise `c`
takes `4 r + 2 h + c`. That is the least time if it holds only at the acceleration limit and cruises only at
the velocity limit. This is the statement that `rattle/position_jerk` uses. -/
theorem phases_isLeast {r h c : ℝ} (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hr : 0 ≤ r) (hh : 0 ≤ h) (hc : 0 ≤ c)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0)
    (hpeak : jMax * r * (r + h) ≤ vMax) (hcruise : c * (vMax - jMax * r * (r + h)) = 0)
    (hD : jMax * r * (r + h) * (2 * r + h + c) = D) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (4 * r + 2 * h + c) := by
  have htr := tr_phases ha hj hr hh hra hhold
  set M := jMax * r * (r + h) with hMdef
  have hM : 0 ≤ M := by positivity
  have hD0 : 0 ≤ D := by rw [← hD]; positivity
  suffices tStar D vMax aMax jMax = 4 * r + 2 * h + c from this ▸ fastest_isLeast hD0 hv ha hj
  unfold tStar
  rcases mul_eq_zero.mp hcruise with hc0 | hMv
  · subst hc0
    rcases hpeak.eq_or_lt with hMv | hlt
    · rw [ite_eq_left (by rw [← hMv, htr]; linarith), ← hMv, htr, ← hD, mul_div_cancel_left₀ _ (hMv ▸ hv).ne']
      ring
    · have harea := tr_area_strictMono ha hj (mem_Ici.2 hM) (mem_Ici.2 hv.le) hlt
      simp only [htr] at harea
      obtain ⟨hp, hparea⟩ := vPeak_spec hD0 ha hj
      have hpM : vPeak D aMax jMax = M := by
        apply (tr_area_strictMono ha hj).injOn (mem_Ici.2 hp) (mem_Ici.2 hM)
        simp only [htr]
        rw [hparea, ← hD]
        ring
      rw [ite_eq_right (by linarith), hpM, htr]
      ring
  · have hMv : M = vMax := by linarith
    have hfits : vMax * tr aMax jMax vMax ≤ D := by
      rw [← hMv, htr, ← hD]
      exact mul_le_mul_of_nonneg_left (by linarith) hM
    rw [ite_eq_left hfits, ← hMv, htr, ← hD, mul_div_cancel_left₀ _ (hMv ▸ hv).ne']
    ring

/-! ### The same motions without an integral

`Travels` names the velocity and the position of a motion and ties them to the acceleration by the order
alone, as a Rattle crate states a motion. `Travels.moves` and `Moves.travels` show that it allows the same
durations as `Moves`, so `travels_isLeast` is `phases_isLeast` for it. -/

/-- `v` is a primitive of `a` on `[0, T]`, said by the order alone: between any two times, `v` changes by at
least the least and at most the greatest value of `a` there, times the time between them. -/
def Primitive (T : ℝ) (a v : ℝ → ℝ) : Prop :=
  ∀ x y, 0 ≤ x → x ≤ y → y ≤ T → ∀ m M, (∀ s, x ≤ s → s ≤ y → m ≤ a s ∧ a s ≤ M) →
    m * (y - x) ≤ v y - v x ∧ v y - v x ≤ M * (y - x)

/-- `Moves` with the velocity `v` and the position `p` named, and no integral. -/
def Travels (D vMax aMax jMax T : ℝ) (a v p : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = 0 ∧ a T = 0 ∧ v 0 = 0 ∧ v T = 0 ∧ p 0 = 0 ∧ p T = D ∧
    (∀ s, 0 ≤ s → s ≤ T → -aMax ≤ a s ∧ a s ≤ aMax ∧ -vMax ≤ v s ∧ v s ≤ vMax) ∧
    (∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(jMax * (s - r)) ≤ a s - a r ∧ a s - a r ≤ jMax * (s - r)) ∧
    Primitive T a v ∧ Primitive T v p

/-- A function that changes by at most a multiple of the square of the step is constant. -/
lemma eq_of_sq_bound {w : ℝ → ℝ} {C t : ℝ} (ht : 0 ≤ t)
    (H : ∀ x y, 0 ≤ x → x ≤ y → y ≤ t → |w y - w x| ≤ C * (y - x) ^ 2) : w t = w 0 := by
  have hC : 0 ≤ C * t ^ 2 := by
    have h := H 0 t le_rfl ht le_rfl
    rw [sub_zero] at h
    exact (abs_nonneg _).trans h
  have key : ∀ n : ℕ, 0 < n → |w t - w 0| ≤ C * t ^ 2 / n := by
    intro n hn
    have hn' : (0 : ℝ) < n := Nat.cast_pos.2 hn
    let f : ℕ → ℝ := fun k => w (t * k / n)
    have hfn : f n = w t := by
      show w (t * (n : ℝ) / n) = w t
      rw [mul_div_assoc, div_self hn'.ne', mul_one]
    have hf0 : f 0 = w 0 := by
      show w (t * ((0 : ℕ) : ℝ) / n) = w 0
      rw [Nat.cast_zero, mul_zero, zero_div]
    have hstep : ∀ k ∈ Finset.range n, |f (k + 1) - f k| ≤ C * (t / n) ^ 2 := by
      intro k hk
      have e1 : ((k + 1 : ℕ) : ℝ) = (k : ℝ) + 1 := Nat.cast_succ k
      have hk' : (k : ℝ) + 1 ≤ n := by
        rw [← e1]
        exact_mod_cast Nat.succ_le_of_lt (Finset.mem_range.1 hk)
      have hk0 : (0 : ℝ) ≤ k := Nat.cast_nonneg k
      have h1 : 0 ≤ t * (k : ℝ) / n := div_nonneg (mul_nonneg ht hk0) hn'.le
      have h2 : t * (k : ℝ) / n ≤ t * ((k : ℝ) + 1) / n :=
        div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left (by linarith) ht) hn'.le
      have h3 : t * ((k : ℝ) + 1) / n ≤ t := by
        rw [div_le_iff₀ hn']
        exact mul_le_mul_of_nonneg_left hk' ht
      have h4 := H _ _ h1 h2 h3
      have e2 : t * ((k : ℝ) + 1) / n - t * (k : ℝ) / n = t / n := by
        rw [← sub_div]
        congr 1
        ring
      rw [e2] at h4
      show |w (t * ((k + 1 : ℕ) : ℝ) / n) - w (t * (k : ℝ) / n)| ≤ C * (t / n) ^ 2
      rw [e1]
      exact h4
    have hsum : ∑ k ∈ Finset.range n, (f (k + 1) - f k) = w t - w 0 := by
      rw [Finset.sum_range_sub, hfn, hf0]
    have hconst : ∑ _k ∈ Finset.range n, C * (t / n) ^ 2 = C * t ^ 2 / n := by
      rw [Finset.sum_const, Finset.card_range, nsmul_eq_mul]
      field_simp
    calc |w t - w 0| = |∑ k ∈ Finset.range n, (f (k + 1) - f k)| := by rw [hsum]
      _ ≤ ∑ k ∈ Finset.range n, |f (k + 1) - f k| := Finset.abs_sum_le_sum_abs _ _
      _ ≤ ∑ _k ∈ Finset.range n, C * (t / n) ^ 2 := Finset.sum_le_sum hstep
      _ = C * t ^ 2 / n := hconst
  have h0 : |w t - w 0| ≤ 0 := by
    by_contra hpos
    rw [not_le] at hpos
    obtain ⟨n, hn⟩ := exists_nat_gt (C * t ^ 2 / |w t - w 0|)
    have hq : 0 ≤ C * t ^ 2 / |w t - w 0| := div_nonneg hC hpos.le
    have hn' : (0 : ℝ) < n := lt_of_le_of_lt hq hn
    have hk := key n (Nat.cast_pos.1 hn')
    rw [div_lt_iff₀ hpos] at hn
    rw [le_div_iff₀ hn'] at hk
    nlinarith
  exact sub_eq_zero.1 (abs_nonpos_iff.1 h0)

/-- A two-sided bound on the change of `a` between ordered times is a bound on its absolute value. -/
lemma lip_abs {j : ℝ}
    (h : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(j * (s - r)) ≤ a s - a r ∧ a s - a r ≤ j * (s - r)) :
    ∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r| := by
  intro r hr s hs
  rcases le_total r s with hrs | hsr
  · rw [abs_of_nonneg (sub_nonneg.2 hrs)]
    exact abs_le.2 (h r s hr.1 hrs hs.2)
  · rw [abs_sub_comm (a s) (a r), abs_sub_comm s r, abs_of_nonneg (sub_nonneg.2 hsr)]
    exact abs_le.2 (h s r hs.1 hsr hr.2)

/-- The integral of a continuous function is a primitive of it. -/
lemma primitive_integral {f : ℝ → ℝ} (hc : ContinuousOn f (Icc 0 T)) :
    Primitive T f (fun t => ∫ s in (0)..t, f s) := by
  intro x y hx hxy hy m M hb
  have int := integrableOn_segment hc hx hxy hy
  have hsplit := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl hx (hxy.trans hy)) int
  have hup : ∫ s in x..y, f s ≤ ∫ _ in x..y, M :=
    integral_mono_on hxy int intervalIntegrable_const fun s hs => (hb s hs.1 hs.2).2
  have hlo : ∫ _ in x..y, m ≤ ∫ s in x..y, f s :=
    integral_mono_on hxy intervalIntegrable_const int fun s hs => (hb s hs.1 hs.2).1
  simp only [intervalIntegral.integral_const, smul_eq_mul] at hup hlo
  show m * (y - x) ≤ (∫ s in (0)..y, f s) - (∫ s in (0)..x, f s) ∧
    (∫ s in (0)..y, f s) - (∫ s in (0)..x, f s) ≤ M * (y - x)
  constructor <;> linarith

/-- A primitive, in the sense of `Primitive`, of a function with a bounded rate of change is its integral. -/
lemma Primitive.eq_integral {j : ℝ} {v : ℝ → ℝ} (hj : 0 ≤ j)
    (hlip : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(j * (s - r)) ≤ a s - a r ∧ a s - a r ≤ j * (s - r))
    (h : Primitive T a v) {t : ℝ} (ht0 : 0 ≤ t) (htT : t ≤ T) :
    v t - v 0 = ∫ s in (0)..t, a s := by
  have hc : ContinuousOn a (Icc 0 T) := continuousOn_of_jerk hj (lip_abs hlip)
  let w : ℝ → ℝ := fun x => v x - ∫ s in (0)..x, a s
  have H : ∀ x y, 0 ≤ x → x ≤ y → y ≤ t → |w y - w x| ≤ 2 * j * (y - x) ^ 2 := by
    intro x y hx hxy hy
    have hyT := hy.trans htT
    have hb : ∀ s, x ≤ s → s ≤ y → a x - j * (y - x) ≤ a s ∧ a s ≤ a x + j * (y - x) := by
      intro s hxs hsy
      obtain ⟨l, u⟩ := hlip x s hx hxs (hsy.trans hyT)
      have hjs : j * (s - x) ≤ j * (y - x) := mul_le_mul_of_nonneg_left (by linarith) hj
      constructor <;> linarith
    obtain ⟨pl, pu⟩ := h x y hx hxy hyT _ _ hb
    have int := integrableOn_segment hc hx hxy hyT
    have hsplit := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl hx (hxy.trans hyT)) int
    have hup : ∫ s in x..y, a s ≤ ∫ _ in x..y, (a x + j * (y - x)) :=
      integral_mono_on hxy int intervalIntegrable_const fun s hs => (hb s hs.1 hs.2).2
    have hlo : ∫ _ in x..y, (a x - j * (y - x)) ≤ ∫ s in x..y, a s :=
      integral_mono_on hxy intervalIntegrable_const int fun s hs => (hb s hs.1 hs.2).1
    simp only [intervalIntegral.integral_const, smul_eq_mul] at hup hlo
    show |v y - (∫ s in (0)..y, a s) - (v x - ∫ s in (0)..x, a s)| ≤ 2 * j * (y - x) ^ 2
    rw [abs_le]
    constructor <;> nlinarith [pl, pu, hup, hlo, hsplit]
  have e0 : w t = w 0 := eq_of_sq_bound ht0 H
  have e : v t - (∫ s in (0)..t, a s) = v 0 - ∫ s in (0)..(0 : ℝ), a s := e0
  rw [intervalIntegral.integral_same] at e
  linarith

variable {v p : ℝ → ℝ}

/-- A motion without an integral is a motion: its velocity and position are the integrals. -/
theorem Travels.moves (hj : 0 ≤ jMax) (h : Travels D vMax aMax jMax T a v p) :
    Moves D vMax aMax jMax T a := by
  obtain ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩ := h
  have haM : 0 ≤ aMax := by
    have h := (hbound 0 le_rfl hT).2.1
    rwa [a0] at h
  have hvel : ∀ t, 0 ≤ t → t ≤ T → ∫ s in (0)..t, a s = v t := by
    intro t ht0 htT
    have h := hv.eq_integral hj hlip ht0 htT
    rw [v0, sub_zero] at h
    exact h.symm
  have hvlip : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T →
      -(aMax * (s - r)) ≤ v s - v r ∧ v s - v r ≤ aMax * (s - r) := by
    intro r s hr hrs hs
    obtain ⟨l, u⟩ := hv r s hr hrs hs (-aMax) aMax fun x hx1 hx2 =>
      ⟨(hbound x (hr.trans hx1) (hx2.trans hs)).1, (hbound x (hr.trans hx1) (hx2.trans hs)).2.1⟩
    constructor <;> linarith
  have hpos : p T - p 0 = ∫ t in (0)..T, v t := hp.eq_integral haM hvlip hT le_rfl
  have hcongr : ∫ t in (0)..T, ∫ s in (0)..t, a s = ∫ t in (0)..T, v t :=
    intervalIntegral.integral_congr fun t ht => by
      rw [uIcc_of_le hT] at ht
      exact hvel t ht.1 ht.2
  refine ⟨hT, a0, aT, fun s hs => abs_le.2 ⟨(hbound s hs.1 hs.2).1, (hbound s hs.1 hs.2).2.1⟩,
    lip_abs hlip, fun t ht => ?_, ?_, ?_⟩
  · rw [hvel t ht.1 ht.2]
    exact abs_le.2 ⟨(hbound t ht.1 ht.2).2.2.1, (hbound t ht.1 ht.2).2.2.2⟩
  · rw [hvel T hT le_rfl, vT]
  · rw [hcongr, ← hpos, p0, sub_zero, pT]

/-- A motion is a motion without an integral, with its velocity and position named. -/
theorem Moves.travels (hj : 0 ≤ jMax) (h : Moves D vMax aMax jMax T a) :
    Travels D vMax aMax jMax T a (velocity a) (fun t => ∫ s in (0)..t, velocity a s) := by
  obtain ⟨hT, a0, aT, habs, hlip, hvel, hvend, hdist⟩ := h
  have hc := continuousOn_of_jerk hj hlip
  have hcv := continuousOn_velocity hc hT
  refine ⟨hT, a0, aT, intervalIntegral.integral_same, hvend, intervalIntegral.integral_same, hdist,
    fun s hs0 hsT => ?_, fun r s hr hrs hs => ?_, primitive_integral hc, primitive_integral hcv⟩
  · have h1 := abs_le.1 (habs s ⟨hs0, hsT⟩)
    have h2 := abs_le.1 (hvel s ⟨hs0, hsT⟩)
    exact ⟨h1.1, h1.2, h2.1, h2.2⟩
  · have h := abs_le.1 (hlip r ⟨hr, hrs.trans hs⟩ s ⟨hr.trans hrs, hs⟩)
    rwa [abs_of_nonneg (sub_nonneg.2 hrs)] at h

/-- **`phases_isLeast` without an integral.** The statement that `rattle/position_jerk` can take from Lean
once its motion is said by the order alone. -/
theorem travels_isLeast {r h c : ℝ} (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hr : 0 ≤ r) (hh : 0 ≤ h) (hc : 0 ≤ c)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0)
    (hpeak : jMax * r * (r + h) ≤ vMax) (hcruise : c * (vMax - jMax * r * (r + h)) = 0)
    (hD : jMax * r * (r + h) * (2 * r + h + c) = D) :
    (∃ a v p, Travels D vMax aMax jMax (4 * r + 2 * h + c) a v p) ∧
      ∀ T a v p, Travels D vMax aMax jMax T a v p → 4 * r + 2 * h + c ≤ T := by
  obtain ⟨⟨a, ha'⟩, hleast⟩ := phases_isLeast hv ha hj hr hh hc hra hhold hpeak hcruise hD
  refine ⟨⟨a, _, _, ha'.travels hj.le⟩, fun T a v p ht => ?_⟩
  have hm : T ∈ {T | ∃ a, Moves D vMax aMax jMax T a} := ⟨a, ht.moves hj.le⟩
  exact hleast hm

/-! ### In any complete ordered field

`model` is `travels_isLeast` in a complete ordered field `R` given by its operations, its order and its laws,
with nothing of Mathlib in the statement: the form that Rattle's translator turns into a theorem about AnTT's
reals (`docs/lean-translator.md`). `PrimitiveIn` and `TravelsIn` are `Primitive` and `Travels` in `R`. -/

section Field

universe u

variable {R : Type u} {zero one : R} {add mul : R → R → R} {neg : R → R} {le : R → R → Prop}
  {φ : R → ℝ} {ψ : ℝ → R}

/-- `Primitive` in a field given by its operations. -/
def PrimitiveIn (zero : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop) (T : R)
    (f g : R → R) : Prop :=
  ∀ x y, le zero x → le x y → le y T → ∀ m M, (∀ s, le x s → le s y → le m (f s) ∧ le (f s) M) →
    le (mul m (add y (neg x))) (add (g y) (neg (g x))) ∧
    le (add (g y) (neg (g x))) (mul M (add y (neg x)))

/-- `Travels` in a field given by its operations. -/
def TravelsIn (zero : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (D vMax aMax jMax T : R) (a v p : R → R) : Prop :=
  le zero T ∧ a zero = zero ∧ a T = zero ∧ v zero = zero ∧ v T = zero ∧ p zero = zero ∧ p T = D ∧
    (∀ s, le zero s → le s T →
      le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
    (∀ x y, le zero x → le x y → le y T →
      le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
      le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
    PrimitiveIn zero add mul neg le T a v ∧ PrimitiveIn zero add mul neg le T v p

theorem primitiveIn_iff (I : Model.Same zero one add mul neg le φ ψ) {T : R} {f g : R → R} :
    PrimitiveIn zero add mul neg le T f g ↔
      Primitive (φ T) (fun x => φ (f (ψ x))) (fun x => φ (g (ψ x))) := by
  constructor
  · intro H x y hx hxy hy m M hb
    have hx' : le zero (ψ x) := by
      have h := I.le_inv hx
      rwa [I.inv_zero] at h
    have hy' : le (ψ y) T := (I.map_le _ _).2 (by rw [I.right]; exact hy)
    have hb' : ∀ s, le (ψ x) s → le s (ψ y) → le (ψ m) (f s) ∧ le (f s) (ψ M) := by
      intro s hxs hsy
      have h1 := (I.map_le _ _).1 hxs
      have h2 := (I.map_le _ _).1 hsy
      rw [I.right] at h1 h2
      have h3 := hb (φ s) h1 h2
      simp only [I.left] at h3
      exact ⟨(I.map_le _ _).2 (by rw [I.right]; exact h3.1),
        (I.map_le _ _).2 (by rw [I.right]; exact h3.2)⟩
    obtain ⟨k1, k2⟩ := H (ψ x) (ψ y) hx' (I.le_inv hxy) hy' (ψ m) (ψ M) hb'
    have k1' := (I.map_le _ _).1 k1
    have k2' := (I.map_le _ _).1 k2
    rw [I.map_mul, I.map_sub, I.map_sub, I.right, I.right, I.right] at k1' k2'
    exact ⟨k1', k2'⟩
  · intro P x y hx hxy hy m M hb
    have hb' : ∀ s, φ x ≤ s → s ≤ φ y → φ m ≤ φ (f (ψ s)) ∧ φ (f (ψ s)) ≤ φ M := by
      intro s hxs hsy
      have h3 := hb (ψ s) ((I.map_le _ _).2 (by rw [I.right]; exact hxs))
        ((I.map_le _ _).2 (by rw [I.right]; exact hsy))
      exact ⟨(I.map_le _ _).1 h3.1, (I.map_le _ _).1 h3.2⟩
    obtain ⟨k1, k2⟩ := P (φ x) (φ y) (I.nonneg hx) ((I.map_le _ _).1 hxy) ((I.map_le _ _).1 hy)
      (φ m) (φ M) hb'
    simp only [I.left] at k1 k2
    constructor
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub]
      exact k1
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub]
      exact k2

theorem travelsIn_iff (I : Model.Same zero one add mul neg le φ ψ) {D vMax aMax jMax T : R}
    {a v p : R → R} :
    TravelsIn zero add mul neg le D vMax aMax jMax T a v p ↔
      Travels (φ D) (φ vMax) (φ aMax) (φ jMax) (φ T)
        (fun x => φ (a (ψ x))) (fun x => φ (v (ψ x))) (fun x => φ (p (ψ x))) := by
  constructor
  · rintro ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩
    refine ⟨I.nonneg hT, ?_, ?_, ?_, ?_, ?_, ?_, fun s hs0 hsT => ?_, fun x y hx hxy hy => ?_,
      (primitiveIn_iff I).1 hv, (primitiveIn_iff I).1 hp⟩
    · show φ (a (ψ 0)) = 0
      rw [I.inv_zero, a0, I.map_zero]
    · show φ (a (ψ (φ T))) = 0
      rw [I.left, aT, I.map_zero]
    · show φ (v (ψ 0)) = 0
      rw [I.inv_zero, v0, I.map_zero]
    · show φ (v (ψ (φ T))) = 0
      rw [I.left, vT, I.map_zero]
    · show φ (p (ψ 0)) = 0
      rw [I.inv_zero, p0, I.map_zero]
    · show φ (p (ψ (φ T))) = φ D
      rw [I.left, pT]
    · have hs0' : le zero (ψ s) := by
        have h := I.le_inv hs0
        rwa [I.inv_zero] at h
      have hsT' : le (ψ s) T := (I.map_le _ _).2 (by rw [I.right]; exact hsT)
      obtain ⟨b1, b2, b3, b4⟩ := hbound (ψ s) hs0' hsT'
      have c1 := (I.map_le _ _).1 b1
      have c2 := (I.map_le _ _).1 b2
      have c3 := (I.map_le _ _).1 b3
      have c4 := (I.map_le _ _).1 b4
      rw [I.map_neg] at c1 c3
      exact ⟨c1, c2, c3, c4⟩
    · have hx' : le zero (ψ x) := by
        have h := I.le_inv hx
        rwa [I.inv_zero] at h
      have hy' : le (ψ y) T := (I.map_le _ _).2 (by rw [I.right]; exact hy)
      obtain ⟨l1, l2⟩ := hlip (ψ x) (ψ y) hx' (I.le_inv hxy) hy'
      have m1 := (I.map_le _ _).1 l1
      have m2 := (I.map_le _ _).1 l2
      rw [I.map_neg, I.map_mul, I.map_sub, I.map_sub, I.right, I.right] at m1
      rw [I.map_mul, I.map_sub, I.map_sub, I.right, I.right] at m2
      exact ⟨m1, m2⟩
  · rintro ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩
    have a0' : φ (a (ψ 0)) = 0 := a0
    have aT' : φ (a (ψ (φ T))) = 0 := aT
    have v0' : φ (v (ψ 0)) = 0 := v0
    have vT' : φ (v (ψ (φ T))) = 0 := vT
    have p0' : φ (p (ψ 0)) = 0 := p0
    have pT' : φ (p (ψ (φ T))) = φ D := pT
    rw [I.inv_zero] at a0' v0' p0'
    rw [I.left] at aT' vT' pT'
    refine ⟨I.of_nonneg hT, I.inj (a0'.trans I.map_zero.symm), I.inj (aT'.trans I.map_zero.symm),
      I.inj (v0'.trans I.map_zero.symm), I.inj (vT'.trans I.map_zero.symm),
      I.inj (p0'.trans I.map_zero.symm), I.inj pT', fun s hs0 hsT => ?_, fun x y hx hxy hy => ?_,
      (primitiveIn_iff I).2 hv, (primitiveIn_iff I).2 hp⟩
    · obtain ⟨b1, b2, b3, b4⟩ := hbound (φ s) (I.nonneg hs0) ((I.map_le _ _).1 hsT)
      simp only [I.left] at b1 b2 b3 b4
      refine ⟨(I.map_le _ _).2 ?_, (I.map_le _ _).2 b2, (I.map_le _ _).2 ?_, (I.map_le _ _).2 b4⟩
      · rw [I.map_neg]
        exact b1
      · rw [I.map_neg]
        exact b3
    · obtain ⟨l1, l2⟩ := hlip (φ x) (φ y) (I.nonneg hx) ((I.map_le _ _).1 hxy) ((I.map_le _ _).1 hy)
      simp only [I.left] at l1 l2
      constructor
      · apply (I.map_le _ _).2
        rw [I.map_neg, I.map_mul, I.map_sub, I.map_sub]
        exact l1
      · apply (I.map_le _ _).2
        rw [I.map_mul, I.map_sub, I.map_sub]
        exact l2

/-- `travels_isLeast` in any complete ordered field: `model` with the definitions folded. -/
theorem modelIn (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (add_assoc : ∀ x y z, add (add x y) z = add x (add y z)) (add_comm : ∀ x y, add x y = add y x)
    (add_zero : ∀ x, add x zero = x) (add_neg : ∀ x, add x (neg x) = zero)
    (mul_assoc : ∀ x y z, mul (mul x y) z = mul x (mul y z)) (mul_comm : ∀ x y, mul x y = mul y x)
    (mul_one : ∀ x, mul x one = x) (mul_add : ∀ x y z, mul x (add y z) = add (mul x y) (mul x z))
    (zero_ne_one : ¬ zero = one) (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x)
    (add_le_add : ∀ x y z, le x y → le (add x z) (add y z))
    (mul_nonneg : ∀ x y, le zero x → le zero y → le zero (mul x y))
    (lub : ∀ S : R → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → le x c) →
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (D vMax aMax jMax r h c best : R)
    (hv : ¬ le vMax zero) (ha : ¬ le aMax zero) (hj : ¬ le jMax zero)
    (hr : le zero r) (hh : le zero h) (hc : le zero c)
    (hra : le (mul jMax r) aMax) (hhold : mul h (add aMax (neg (mul jMax r))) = zero)
    (hpeak : le (mul (mul jMax r) (add r h)) vMax)
    (hcruise : mul c (add vMax (neg (mul (mul jMax r) (add r h)))) = zero)
    (hD : mul (mul (mul jMax r) (add r h)) (add (add (add r r) h) c) = D)
    (hbest : best = add (add (add (add r r) (add r r)) (add h h)) c) :
    (∃ a v p, TravelsIn zero add mul neg le D vMax aMax jMax best a v p) ∧
      ∀ T a v p, TravelsIn zero add mul neg le D vMax aMax jMax T a v p → le best T := by
  obtain ⟨φ, ψ, I⟩ := Model.exists_same R zero one add mul neg le add_assoc add_comm add_zero add_neg
    mul_assoc mul_comm mul_one mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add
    mul_nonneg lub
  have hra' : φ jMax * φ r ≤ φ aMax := by
    have h1 := (I.map_le _ _).1 hra
    simp only [I.map_mul] at h1
    linarith
  have hhold' : φ h * (φ aMax - φ jMax * φ r) = 0 := by
    have h1 := congrArg φ hhold
    simp only [I.map_mul, I.map_add, I.map_neg, I.map_zero] at h1
    linear_combination h1
  have hpeak' : φ jMax * φ r * (φ r + φ h) ≤ φ vMax := by
    have h1 := (I.map_le _ _).1 hpeak
    simp only [I.map_mul, I.map_add] at h1
    linarith
  have hcruise' : φ c * (φ vMax - φ jMax * φ r * (φ r + φ h)) = 0 := by
    have h1 := congrArg φ hcruise
    simp only [I.map_mul, I.map_add, I.map_neg, I.map_zero] at h1
    linear_combination h1
  have hD' : φ jMax * φ r * (φ r + φ h) * (2 * φ r + φ h + φ c) = φ D := by
    have h1 := congrArg φ hD
    simp only [I.map_mul, I.map_add] at h1
    linear_combination h1
  have hbest' : φ best = 4 * φ r + 2 * φ h + φ c := by
    have h1 := congrArg φ hbest
    simp only [I.map_add] at h1
    linear_combination h1
  obtain ⟨⟨a, v, p, hatt⟩, hleast⟩ := travels_isLeast (I.pos hv) (I.pos ha) (I.pos hj)
    (I.nonneg hr) (I.nonneg hh) (I.nonneg hc) hra' hhold' hpeak' hcruise' hD'
  refine ⟨⟨fun x => ψ (a (φ x)), fun x => ψ (v (φ x)), fun x => ψ (p (φ x)), ?_⟩,
    fun T a v p ht => ?_⟩
  · apply (travelsIn_iff I).2
    have ea : (fun x => φ (ψ (a (φ (ψ x))))) = a := funext fun x => by rw [I.right, I.right]
    have ev : (fun x => φ (ψ (v (φ (ψ x))))) = v := funext fun x => by rw [I.right, I.right]
    have ep : (fun x => φ (ψ (p (φ (ψ x))))) = p := funext fun x => by rw [I.right, I.right]
    show Travels (φ D) (φ vMax) (φ aMax) (φ jMax) (φ best) (fun x => φ (ψ (a (φ (ψ x)))))
      (fun x => φ (ψ (v (φ (ψ x))))) (fun x => φ (ψ (p (φ (ψ x)))))
    rw [ea, ev, ep, hbest']
    exact hatt
  · have h1 := hleast _ _ _ _ ((travelsIn_iff I).1 ht)
    apply (I.map_le _ _).2
    rw [hbest']
    exact h1

/-- **The theorem that is translated to AnTT:** `travels_isLeast` in any complete ordered field `R`, with every
definition written out. Read `add x (neg y)` as `x - y`, `¬ le x zero` as `0 < x`, and `r + r + (r + r) +
(h + h) + c` as `4 r + 2 h + c`.

The first part of the conclusion says that some acceleration `a`, with velocity `v` and position `p`, moves
the axis by `D` from rest to rest in the time `best` within the limits. The second says that no motion within
the limits does it sooner. `v` is tied to `a`, and `p` to `v`, by the order alone: between any two times, `v`
changes by at least the least and at most the greatest value of `a` there, times the time between them. -/
theorem model (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (add_assoc : ∀ x y z, add (add x y) z = add x (add y z)) (add_comm : ∀ x y, add x y = add y x)
    (add_zero : ∀ x, add x zero = x) (add_neg : ∀ x, add x (neg x) = zero)
    (mul_assoc : ∀ x y z, mul (mul x y) z = mul x (mul y z)) (mul_comm : ∀ x y, mul x y = mul y x)
    (mul_one : ∀ x, mul x one = x) (mul_add : ∀ x y z, mul x (add y z) = add (mul x y) (mul x z))
    (zero_ne_one : ¬ zero = one) (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x)
    (add_le_add : ∀ x y z, le x y → le (add x z) (add y z))
    (mul_nonneg : ∀ x y, le zero x → le zero y → le zero (mul x y))
    (lub : ∀ S : R → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → le x c) →
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (D vMax aMax jMax r h c best : R)
    (hv : ¬ le vMax zero) (ha : ¬ le aMax zero) (hj : ¬ le jMax zero)
    (hr : le zero r) (hh : le zero h) (hc : le zero c)
    (hra : le (mul jMax r) aMax) (hhold : mul h (add aMax (neg (mul jMax r))) = zero)
    (hpeak : le (mul (mul jMax r) (add r h)) vMax)
    (hcruise : mul c (add vMax (neg (mul (mul jMax r) (add r h)))) = zero)
    (hD : mul (mul (mul jMax r) (add r h)) (add (add (add r r) h) c) = D)
    (hbest : best = add (add (add (add r r) (add r r)) (add h h)) c) :
    (∃ a v p : R → R,
      le zero best ∧ a zero = zero ∧ a best = zero ∧ v zero = zero ∧ v best = zero ∧
      p zero = zero ∧ p best = D ∧
      (∀ s, le zero s → le s best →
        le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
      (∀ x y, le zero x → le x y → le y best →
        le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
        le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y best →
        ∀ m M, (∀ s, le x s → le s y → le m (a s) ∧ le (a s) M) →
          le (mul m (add y (neg x))) (add (v y) (neg (v x))) ∧
          le (add (v y) (neg (v x))) (mul M (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y best →
        ∀ m M, (∀ s, le x s → le s y → le m (v s) ∧ le (v s) M) →
          le (mul m (add y (neg x))) (add (p y) (neg (p x))) ∧
          le (add (p y) (neg (p x))) (mul M (add y (neg x))))) ∧
    ∀ (T : R) (a v p : R → R),
      (le zero T ∧ a zero = zero ∧ a T = zero ∧ v zero = zero ∧ v T = zero ∧
      p zero = zero ∧ p T = D ∧
      (∀ s, le zero s → le s T →
        le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
      (∀ x y, le zero x → le x y → le y T →
        le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
        le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y T →
        ∀ m M, (∀ s, le x s → le s y → le m (a s) ∧ le (a s) M) →
          le (mul m (add y (neg x))) (add (v y) (neg (v x))) ∧
          le (add (v y) (neg (v x))) (mul M (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y T →
        ∀ m M, (∀ s, le x s → le s y → le m (v s) ∧ le (v s) M) →
          le (mul m (add y (neg x))) (add (p y) (neg (p x))) ∧
          le (add (p y) (neg (p x))) (mul M (add y (neg x))))) →
      le best T :=
  modelIn R zero one add mul neg le add_assoc add_comm add_zero add_neg mul_assoc mul_comm mul_one
    mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add mul_nonneg lub
    D vMax aMax jMax r h c best hv ha hj hr hh hc hra hhold hpeak hcruise hD hbest

end Field

end Trajectories.PositionJerk1D
