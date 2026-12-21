import Trajectories.PositionJerkState1D
import Trajectories.VelocityState1D

/-! # Least time between arbitrary jerk-limited position states

Use closedness in duration, including isolated feasible times. Extend each
acceleration constantly outside its interval to use a single compact space.
-/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel)

abbrev Motion := PositionJerkState1D.BoundaryMotion

variable {D v0 a0 vf af V A J T : ℝ} {a : ℝ → ℝ}

private def controls (A J : ℝ) : Set (ℝ → ℝ) :=
  {a | ∀ t, a t ∈ Icc (-A) A} ∩ {a | ∀ s t, |a t - a s| ≤ J * |t - s|}

private lemma compact_controls : IsCompact (controls A J) := by
  refine (isCompact_pi_infinite (s := fun _ : ℝ => Icc (-A) A)
    (fun _ => isCompact_Icc)).inter_right ?_
  simp only [ofPred_forall]
  exact isClosed_iInter fun _ => isClosed_iInter fun _ =>
    isClosed_le (by fun_prop) continuous_const

-- Common jerk control upgrades pointwise convergence to joint continuity.
private lemma eval_cont : Continuous fun p : controls A J × ℝ => p.1.val p.2 := by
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

-- Vary time or distance while keeping the other fixed.
private lemma closed_feasible (hj : 0 < J) {time distance : ℝ → ℝ}
    (htime : Continuous time) (hdist : Continuous distance) :
    IsClosed {x | ∃ a, Motion (distance x) v0 a0 vf af V A J (time x) a} := by
  let clip (T t : ℝ) := min (max t 0) T
  have mem {T} (hT : 0 ≤ T) (t) : clip T t ∈ Icc 0 T :=
    ⟨le_min (le_max_right ..) hT, min_le_right ..⟩
  have fix {T t} (ht : t ∈ Icc 0 T) : clip T t = t := by
    simp only [clip, max_eq_left ht.1, min_eq_left ht.2]
  let S : Set (controls A J × ℝ) := {p | 0 ≤ time p.2 ∧ p.1.val 0 = a0 ∧ p.1.val (time p.2) = af ∧
    vel v0 p.1.val (time p.2) = vf ∧ (∫ t in (0)..time p.2, vel v0 p.1.val t) = distance p.2 ∧
    ∀ t, |vel v0 p.1.val (clip (time p.2) t)| ≤ V}
  have hv : Continuous fun p : controls A J × ℝ => vel v0 p.1.val p.2 :=
    continuous_const.add (continuous_parametric_primitive_of_continuous
      (f := fun a : controls A J => a.val) eval_cont)
  have hd : Continuous fun p : controls A J × ℝ => ∫ t in (0)..p.2, vel v0 p.1.val t :=
    continuous_parametric_primitive_of_continuous (f := fun a : controls A J => vel v0 a.val) hv
  have hS : IsClosed S := by
    simp only [S, ofPred_and, ofPred_forall]
    have hp : Continuous fun p : controls A J × ℝ => (p.1, time p.2) :=
      continuous_fst.prodMk (htime.comp continuous_snd)
    refine (isClosed_le continuous_const (htime.comp continuous_snd)).inter
      ((isClosed_eq (eval_cont.comp (continuous_fst.prodMk continuous_const)) continuous_const).inter
      ((isClosed_eq (eval_cont.comp hp) continuous_const).inter
      ((isClosed_eq (hv.comp hp) continuous_const).inter
      ((isClosed_eq (hd.comp hp) (hdist.comp continuous_snd)).inter (isClosed_iInter fun t => ?_)))))
    exact isClosed_le (hv.comp (continuous_fst.prodMk
      (show Continuous fun p : controls A J × ℝ => clip (time p.2) t by unfold clip; fun_prop))).abs
      continuous_const
  have eq : {x | ∃ a, Motion (distance x) v0 a0 vf af V A J (time x) a} = Prod.snd '' S := by
    ext x
    let T := time x
    constructor
    · rintro ⟨a, h⟩
      have hT := h.time_nonneg
      let b : controls A J := ⟨a ∘ clip T, fun t => abs_le.mp (h.acc_bound _ (mem hT t)),
        fun s t => (h.jerk_bound _ (mem hT s) _ (mem hT t)).trans
          (mul_le_mul_of_nonneg_left ((abs_min_sub_min_le_max _ T _ T).trans
            (max_le (abs_max_sub_max_le_abs _ _ _) (by simp))) hj.le)⟩
      have same (t) (ht : t ∈ Icc 0 T) : b.val t = a t := by simp [b, fix ht]
      have hvb (t) (ht : t ∈ Icc 0 T) : vel v0 b.val t = vel v0 a t := by
        unfold vel velocity
        rw [integral_congr (fun s hs => same s (Icc_subset_Icc le_rfl ht.2 (uIcc_of_le ht.1 ▸ hs)))]
      have ht : T ∈ Icc 0 T := ⟨hT, le_rfl⟩
      refine ⟨(b, x), ⟨hT, (same 0 ⟨le_rfl, hT⟩).trans h.acc_start, (same T ht).trans h.acc_end,
        (hvb T ht).trans h.vel_end, ?_, fun t => ?_⟩, rfl⟩
      · exact (integral_congr (fun t ht => hvb t (uIcc_of_le hT ▸ ht))).trans h.displacement
      · exact (congrArg abs (hvb _ (mem hT t))).trans_le (h.vel_bound _ (mem hT t))
    · rintro ⟨⟨b, t⟩, ⟨ht, h0, hf, he, hd', hb⟩, rfl⟩
      exact ⟨b.val, ht, hd', he, h0, hf, fun s hs => by simpa only [fix hs] using hb s,
        fun s _ => abs_le.mpr (b.property.1 s), fun s _ t _ => b.property.2 s t⟩
  let : CompactSpace (controls A J) := isCompact_iff_compactSpace.mp compact_controls
  rw [eq]
  exact isClosedMap_snd_of_compactSpace S hS

/-- Velocity reached by applying opposing jerk until acceleration vanishes. -/
noncomputable def settled (v a J : ℝ) := v + a * (|a| / J) / 2

private lemma ramp (hj : 0 < J) (hv : |v0| ≤ V) (ha : |a0| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) :
    ∃ D T a, Motion D v0 a0 (settled v0 a0 J) 0 V A J T a := by
  let R := |a0| / J
  let k := if 0 ≤ a0 then J else -J
  let b (t : ℝ) := k * (R - t)
  have hr : 0 ≤ R := div_nonneg (abs_nonneg _) hj.le
  have hk : |k| = J := by unfold k; split <;> simp [hj.le]
  have hkr : k * R = a0 := by
    unfold k R
    split <;> rename_i h
    · rw [abs_of_nonneg h, mul_div_cancel₀ _ hj.ne']
    · rw [abs_of_neg (not_le.mp h), neg_mul, mul_div_cancel₀ _ hj.ne', neg_neg]
  have speed (t) : vel v0 b t = v0 + k * ((R ^ 2 - (R - t) ^ 2) / 2) := by
    rw [vel, velocity]
    unfold b
    rw [Position1D.integral_mul_sub, sub_zero]
  have end_eq : settled v0 a0 J = v0 + k * (R ^ 2 / 2) := by
    change v0 + a0 * R / 2 = _
    linear_combination -(R / 2) * hkr
  refine ⟨_, R, b, hr, rfl, by rw [speed, end_eq]; simp, by simp [b, hkr], by simp [b],
    ?_, ?_, ?_⟩
  · intro t ht
    rw [speed]
    rw [end_eq] at hs
    have hu : (R ^ 2 - (R - t) ^ 2) / 2 ∈ Icc 0 (R ^ 2 / 2) :=
      ⟨by nlinarith [ht.1, ht.2], by nlinarith [sq_nonneg (R - t)]⟩
    rw [abs_le] at hv hs ⊢
    rcases le_total 0 k with h | h
    · exact ⟨hv.1.trans (le_add_of_nonneg_right (mul_nonneg h hu.1)),
        (add_le_add_right (mul_le_mul_of_nonneg_left hu.2 h) _).trans hs.2⟩
    · exact ⟨hs.1.trans (add_le_add_right (mul_le_mul_of_nonpos_left hu.2 h) _),
        (add_le_of_nonpos_right (mul_nonpos_of_nonpos_of_nonneg h hu.1)).trans hv.2⟩
  · intro t ht
    unfold b
    rw [abs_mul, abs_of_nonneg (sub_nonneg.mpr ht.2)]
    exact (mul_le_mul_of_nonneg_left (sub_le_self R ht.1) (abs_nonneg k)).trans
      (by rw [← abs_of_nonneg hr, ← abs_mul, hkr]; exact ha)
  · intro s _ t _
    unfold b
    rw [← mul_sub, sub_sub_sub_cancel_left, abs_mul, hk, abs_sub_comm s t]

private lemma nonempty (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    ∃ T a, Motion D v0 a0 vf af V A J T a := by
  obtain ⟨d, r, b, hb⟩ := ramp hj h0 ha0 hs
  obtain ⟨_, s, c, hc⟩ := ramp hj hf (by simpa using haf) he
  let f (t : ℝ) := -c (s - t)
  let w := settled vf (-af) J
  let e := ∫ t in (0)..s, vel w f t
  have flip {t} (ht : t ∈ Icc 0 s) : s - t ∈ Icc 0 s :=
    ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩
  have rev (t) (ht : t ∈ Icc 0 s) : vel w f t = vel vf c (s - t) := by
    change vel (settled vf (-af) J) _ _ = _
    rw [vel, velocity_reverse (continuousOn_of_jerk hj.le hc.jerk_bound) ht, ← hc.vel_end, vel, vel]
    ring
  have tail : Motion e w 0 vf af V A J s f := by
    refine ⟨hc.time_nonneg, rfl, ?_, by simp [f, hc.acc_end], by simp [f, hc.acc_start],
      fun t ht => by rw [rev t ht]; exact hc.vel_bound _ (flip ht),
      fun t ht => by simpa [f] using hc.acc_bound _ (flip ht), ?_⟩
    · rw [rev _ ⟨hc.time_nonneg, le_rfl⟩, sub_self]
      simp [vel, velocity]
    · intro t ht u hu
      unfold f
      rw [neg_sub_neg, ← show s - t - (s - u) = u - t by ring]
      exact hc.jerk_bound _ (flip hu) _ (flip ht)
  obtain ⟨_, mid⟩ := PositionJerkState1D.exists_motion (D := D - d - e) hv ha hj hs he
  obtain ⟨_, left⟩ := hb.join mid hj.le
  have h := left.join tail hj.le
  rw [show d + (D - d - e) + e = D by ring] at h
  exact ⟨_, h⟩

/-- The P6a lower bound and the attained displacement envelopes at time T. -/
def Allowed (D v0 a0 vf af V A J T : ℝ) : Prop :=
  let S := {d | ∃ b, Motion d v0 a0 vf af V A J T b}
  VelocityState1D.tStar v0 a0 vf af A J ≤ T ∧
  ∃ L U, IsLeast S L ∧ IsGreatest S U ∧ D ∈ Icc L U

theorem exists_motion_iff (ha : 0 < A) (hj : 0 < J) (ha0 : |a0| ≤ A) (haf : |af| ≤ A) :
    (∃ a, Motion D v0 a0 vf af V A J T a) ↔ Allowed D v0 a0 vf af V A J T := by
  constructor
  · rintro ⟨b, h⟩
    let S := {d | ∃ g, Motion d v0 a0 vf af V A J T g}
    have hc : IsClosed S := closed_feasible hj continuous_const continuous_id
    have hd : D ∈ S := ⟨b, h⟩
    have hb (d) (hm : d ∈ S) : |d| ≤ V * |T - 0| := by
      obtain ⟨g, hg⟩ := hm
      rw [← hg.displacement, ← Real.norm_eq_abs]
      apply intervalIntegral.norm_integral_le_of_norm_le_const
      rw [uIoc_of_le h.time_nonneg]
      exact fun t ht => by simpa using hg.vel_bound t (Ioc_subset_Icc_self ht)
    have hl := hc.isLeast_csInf ⟨D, hd⟩ ⟨_, fun d hm => neg_le_of_abs_le (hb d hm)⟩
    have hu := hc.isGreatest_csSup ⟨D, hd⟩ ⟨_, fun d hm => le_of_abs_le (hb d hm)⟩
    exact ⟨(VelocityState1D.fastest_isLeast ha hj ha0 haf).2
      ⟨b, h.time_nonneg, h.acc_start, h.acc_end, h.acc_bound, h.jerk_bound, h.vel_end⟩,
      _, _, hl, hu, hl.2 hd, hu.2 hd⟩
  rintro ⟨_, L, U, hL, hU, hl, hu⟩
  obtain ⟨b, h⟩ := hL.1
  obtain ⟨c, k⟩ := hU.1
  rcases hl.eq_or_lt with rfl | hlt
  · exact ⟨b, h⟩
  let x := (D - L) / (U - L)
  have hpos := sub_pos.mpr (hlt.trans_le hu)
  have hx : 0 ≤ x := div_nonneg (sub_nonneg.mpr hl) hpos.le
  have hy : 0 ≤ 1 - x := sub_nonneg.mpr ((div_le_one hpos).mpr (by linarith))
  let mix (s t : ℝ) := (1-x)*s + x*t
  have self (s) : mix s s = s := by unfold mix; ring
  have bound {s t B} (hs : |s| ≤ B) (ht : |t| ≤ B) : |mix s t| ≤ B := by
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg hx, abs_of_nonneg hy]
    exact (add_le_add (mul_le_mul_of_nonneg_left hs hy)
      (mul_le_mul_of_nonneg_left ht hx)).trans_eq (self B)
  let f (t : ℝ) := mix (b t) (c t)
  have int_mix {g i : ℝ → ℝ} {t : ℝ} (hg : IntervalIntegrable g volume 0 t)
      (hi : IntervalIntegrable i volume 0 t) :
      (∫ s in (0)..t, mix (g s) (i s)) = mix (∫ s in (0)..t, g s) (∫ s in (0)..t, i s) := by
    unfold mix
    rw [integral_add (hg.const_mul _) (hi.const_mul _), intervalIntegral.integral_const_mul,
      intervalIntegral.integral_const_mul]
  have hb := continuousOn_of_jerk hj.le h.jerk_bound
  have hc := continuousOn_of_jerk hj.le k.jerk_bound
  have hv (t) (ht : t ∈ Icc 0 T) : vel v0 f t = mix (vel v0 b t) (vel v0 c t) := by
    unfold vel velocity f
    rw [int_mix (integrableOn_segment hb le_rfl ht.1 ht.2) (integrableOn_segment hc le_rfl ht.1 ht.2)]
    unfold mix
    ring
  have hT := h.time_nonneg
  refine ⟨f, hT, ?_, by rw [hv T ⟨hT, le_rfl⟩, h.vel_end, k.vel_end, self],
    by simp [f, h.acc_start, k.acc_start, self], by simp [f, h.acc_end, k.acc_end, self],
    fun t ht => by rw [hv t ht]; exact bound (h.vel_bound t ht) (k.vel_bound t ht),
    fun t ht => bound (h.acc_bound t ht) (k.acc_bound t ht), ?_⟩
  · have vi {g : ℝ → ℝ} (hg : ContinuousOn g (Icc 0 T)) :
        IntervalIntegrable (vel v0 g) volume 0 T :=
      integrableOn_segment (continuousOn_const.add (continuousOn_velocity hg hT)) le_rfl hT le_rfl
    rw [integral_congr (fun t ht => hv t (uIcc_of_le hT ▸ ht)), int_mix (vi hb) (vi hc),
      h.displacement, k.displacement]
    unfold mix x
    field_simp
    ring
  · intro s hs t ht
    rw [show f t - f s = mix (b t - b s) (c t - c s) by unfold f mix; ring]
    exact bound (h.jerk_bound s hs t ht) (k.jerk_bound s hs t ht)

noncomputable def tStar (D v0 a0 vf af V A J : ℝ) :=
  sInf {T | Allowed D v0 a0 vf af V A J T}

/-- Whenever any motion exists, the first feasible envelope time is attained and optimal. -/
theorem fastest_isLeast_of_nonempty (ha : 0 < A) (hj : 0 < J)
    (ha0 : |a0| ≤ A) (haf : |af| ≤ A) (hne : ∃ T a, Motion D v0 a0 vf af V A J T a) :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tStar D v0 a0 vf af V A J) := by
  unfold tStar
  simp_rw [← exists_motion_iff ha hj ha0 haf]
  refine (closed_feasible hj continuous_id continuous_const).isLeast_csInf hne ⟨0, ?_⟩
  rintro T ⟨_, h⟩
  exact h.time_nonneg

/-- With the directional conditions a motion exists for every D, so the time is attained. -/
theorem fastest_isLeast (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tStar D v0 a0 vf af V A J) :=
  fastest_isLeast_of_nonempty ha hj ha0 haf (nonempty hv ha hj h0 ha0 hf haf hs he)

theorem tStar_zero_accel (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    tStar D v0 0 vf 0 V A J = PositionJerkState1D.tStar D v0 vf V A J :=
  (fastest_isLeast hv ha hj h0 (by simpa using ha.le) hf (by simpa using ha.le)
    (by simpa [settled] using h0) (by simpa [settled] using hf)).unique
    (PositionJerkState1D.fastest_isLeast hv ha hj h0 hf)

end Trajectories.PositionJerkGeneral1D
