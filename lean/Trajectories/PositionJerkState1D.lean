import Trajectories.PositionJerkGeneral1D

/-!
# Jerk-limited position control between moving states

The endpoints have zero acceleration. Time optimality is over all admissible
motions, not just piecewise-polynomial profiles.
-/

namespace Trajectories.PositionJerkState1D

open MeasureTheory intervalIntegral Set PositionJerk1D

variable {D v0 vf vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

/-- `B(M)`: displacement without cruise. -/
noncomputable def coastFree (v0 vf aMax jMax M : ℝ) :=
  area v0 vf aMax jMax M (ramps v0 vf aMax jMax M)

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

private lemma upperTime_eq (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax)
    (hd : coastFree v0 vf aMax jMax (max v0 vf) ≤ D)
    (best : IsLeast {t | ∃ a, Motion D v0 vf vMax aMax jMax t a} T) :
    T = upperTime D v0 vf vMax aMax jMax := by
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
    apply le_antisymm
    · have h := exists_peak ha hj h0 hf hm le_rfl
      unfold coastFree at he
      rw [he] at h
      exact best.2 h
    obtain ⟨a, h⟩ := best.1
    rcases le_total T (ramps v0 vf aMax jMax vMax) with ht | ht
    · obtain ⟨x, hx, ht', hb⟩ := h.peak_bounds ha hj
      obtain ⟨m, hm', htime⟩ := early ht hx ht' hb
      exact ((ramps_mono ha hj) hm.1 hm'.1.1 (hleast.2 hm')).trans htime
    · exact ((ramps_mono ha hj) hm.1 hcap.1 hm.2).trans ht
  · have hd' : coastFree v0 vf aMax jMax vMax ≤ D := by
      by_contra! hlt
      obtain ⟨m, hm, _⟩ := crossing ha hj hd hcap hlt.le
      exact hS ⟨m, hm⟩
    apply le_antisymm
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
      exact best.2 h
    obtain ⟨a, h⟩ := best.1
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

private lemma least_zero (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a}
      (PositionJerkGeneral1D.tStar D v0 0 vf 0 vMax aMax jMax) :=
  PositionJerkGeneral1D.fastest_isLeast hv ha hj h0 (by simpa using ha.le) hf
    (by simpa using ha.le) (by simpa [PositionJerkGeneral1D.settled] using h0)
    (by simpa [PositionJerkGeneral1D.settled] using hf)

theorem _root_.Trajectories.PositionJerkGeneral1D.tStar_zero_accel {D v0 vf V A J : ℝ}
    (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    PositionJerkGeneral1D.tStar D v0 0 vf 0 V A J = PositionJerkState1D.tStar D v0 vf V A J := by
  have best := least_zero (D := D) hv ha hj h0 hf
  unfold tStar
  split_ifs with hd
  · exact upperTime_eq hv ha hj h0 hf (by rwa [base_eq hj]) best
  have hn : coastFree (-v0) (-vf) A J (max (-v0) (-vf)) ≤ -D := by
    rw [base_eq hj, direct, neg_sub_neg, abs_sub_comm v0 vf]
    unfold direct at hd
    linarith
  apply upperTime_eq hv ha hj (by simpa using h0) (by simpa using hf) hn
  obtain ⟨a, h⟩ := best.1
  refine ⟨⟨_, Motion.mirror h⟩, ?_⟩
  rintro t ⟨b, hb⟩
  exact best.2 ⟨_, by simpa only [neg_neg] using hb.mirror⟩

/-- The first envelope crossing is attained and no admissible motion is faster. -/
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a} (tStar D v0 vf vMax aMax jMax) := by
  rw [← PositionJerkGeneral1D.tStar_zero_accel hv ha hj h0 hf]
  exact least_zero hv ha hj h0 hf

/-- A motion at `tStar` exists for every signed displacement and in-limit endpoint pair. -/
theorem exists_motion (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    ∃ a, Motion D v0 vf vMax aMax jMax (tStar D v0 vf vMax aMax jMax) a :=
  (fastest_isLeast hv ha hj h0 hf).1

end Trajectories.PositionJerkState1D

namespace Trajectories.PositionJerkGeneral1D

variable {D v0 vf V A J : ℝ}

theorem tClosed_zero_accel (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    tClosed D v0 0 vf 0 V A J = PositionJerkState1D.tStar D v0 vf V A J := by
  rw [← tStar_eq_tClosed hv ha hj h0 (by simpa using ha.le) hf (by simpa using ha.le)
    (by simpa [settled] using h0) (by simpa [settled] using hf)]
  exact tStar_zero_accel hv ha hj h0 hf

end Trajectories.PositionJerkGeneral1D
