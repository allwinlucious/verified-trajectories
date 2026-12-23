import Trajectories.PositionJerkRoots1D

/-! # Least time between arbitrary jerk-limited position states

Use closedness in duration, including isolated feasible times. Extend each
acceleration constantly outside its interval to use a single compact space.
-/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel)

abbrev Motion := PositionJerkState1D.BoundaryMotion

variable {D v0 a0 vf af V A J T : ℝ} {a : ℝ → ℝ}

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

-- Vary time or distance while keeping the other fixed.
lemma closed_feasible (hj : 0 < J) {time distance : ℝ → ℝ}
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

/-- The velocity-from-any-state lower bound and the attained displacement envelopes at time T. -/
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

/-! ### First contact -/

open VelocityState1D (G H)
open Filter Topology

theorem reflection (h : Motion D v0 a0 vf af V A J T a) :
    Motion (-D) (-v0) (-a0) (-vf) (-af) V A J T (fun t => -a t) := by
  have hv (t) : vel (-v0) (fun s => -a s) t = -vel v0 a t := by
    simp [vel, velocity, add_comm]
  refine ⟨h.time_nonneg, ?_, by rw [hv, h.vel_end], by simp [h.acc_start], by simp [h.acc_end],
    fun t ht => by rw [hv, abs_neg]; exact h.vel_bound t ht,
    fun t ht => by rw [abs_neg]; exact h.acc_bound t ht,
    fun s hs t ht => by simpa only [neg_sub_neg, abs_sub_comm] using h.jerk_bound s hs t ht⟩
  simp_rw [hv, intervalIntegral.integral_neg, h.displacement]

private lemma domain_of_motion (h : Motion D v0 a0 vf af V A 1 T a) :
    Domain v0 a0 vf af A T := by
  have m : VelocityState1D.Motion v0 a0 vf af A 1 T a :=
    ⟨h.time_nonneg, h.acc_start, h.acc_end, h.acc_bound, h.jerk_bound, h.vel_end⟩
  simpa only [Domain, div_one] using m.allowed zero_lt_one

-- Equality of ordered integrals forces equality even at the endpoints.
private lemma rigid {g u : ℝ → ℝ} (ht : 0 < T) (hg : ContinuousOn g (Icc 0 T))
    (hu : ContinuousOn u (Icc 0 T)) (le : ∀ t ∈ Icc 0 T, g t ≤ u t)
    (eq : (∫ t in (0)..T, g t) = ∫ t in (0)..T, u t) : EqOn g u (Icc 0 T) := by
  intro t h
  exact (le t h).eq_or_lt.resolve_right fun lt => ne_of_lt
    (integral_lt_integral_of_continuousOn_of_le_of_exists_lt ht hg hu
      (fun s hs => le s (Ioc_subset_Icc_self hs)) ⟨t, h, lt⟩) eq

private lemma interior {U : ℝ} {b : ℝ → ℝ} (h : Motion D v0 a0 vf af V A 1 T a)
    (u : Motion U v0 a0 vf af V A 1 T b) (ne : D ≠ U) :
    ∀ᶠ t in 𝓝 T, Domain v0 a0 vf af A t := by
  obtain ⟨dur, lo, hi⟩ := domain_of_motion h
  have ht := h.time_nonneg.lt_of_ne (by
    rintro rfl
    apply ne
    rw [← h.displacement, ← u.displacement, integral_same, integral_same])
  have neq : ¬ EqOn a b (Icc 0 T) := by
    intro eq
    apply ne
    rw [← h.displacement, ← u.displacement]
    apply integral_congr
    rw [uIcc_of_le ht.le]
    intro t hp
    unfold vel velocity
    rw [integral_congr (fun s hs => eq (Icc_subset_Icc le_rfl hp.2 (uIcc_of_le hp.1 ▸ hs)))]
  have bounds {d : ℝ} {g : ℝ → ℝ} (m : Motion d v0 a0 vf af V A 1 T g) (t) (e : t ∈ Icc 0 T) :
      H a0 af A 1 T t ≤ g t ∧ g t ≤ G a0 af A 1 T t := by
    have l := m.jerk_bound 0 ⟨le_rfl, ht.le⟩ t e
    have r := m.jerk_bound T ⟨ht.le, le_rfl⟩ t e
    rw [m.acc_start, one_mul, sub_zero, abs_of_nonneg e.1, abs_le] at l
    rw [m.acc_end, one_mul, abs_of_nonpos (sub_nonpos.mpr e.2), abs_le] at r
    have i := abs_le.mp (m.acc_bound t e)
    simp only [H, G, one_mul, max_le_iff, le_min_iff]
    grind
  have strict := dur.lt_of_ne (by
    intro e
    apply neq
    intro t he
    have i := bounds h t he
    have j := bounds u t he
    unfold H G at i j
    rw [abs_eq_max_neg] at e
    simp only [one_mul, max_le_iff, le_min_iff] at i j
    grind)
  have changeV {d : ℝ} {g : ℝ → ℝ} (m : Motion d v0 a0 vf af V A 1 T g) :
      (∫ t in (0)..T, g t) = vf-v0 := by
    have e := m.vel_end
    unfold vel velocity at e
    linarith
  have ca := continuousOn_of_jerk zero_le_one h.jerk_bound
  have cb := continuousOn_of_jerk zero_le_one u.jerk_bound
  have cl : Continuous (H a0 af A 1 T) := by unfold H; fun_prop
  have cr : Continuous (G a0 af A 1 T) := by unfold G; fun_prop
  have sl := lo.lt_of_ne fun e => neq
    ((rigid ht cl.continuousOn ca (fun t x => (bounds h t x).1) (e.trans (changeV h).symm)).symm.trans
      (rigid ht cl.continuousOn cb (fun t x => (bounds u t x).1) (e.trans (changeV u).symm)))
  have sr := hi.lt_of_ne fun e => neq
    ((rigid ht ca cr.continuousOn (fun t x => (bounds h t x).2) ((changeV h).trans e)).trans
      (rigid ht cb cr.continuousOn (fun t x => (bounds u t x).2) ((changeV u).trans e)).symm)
  have l : Continuous fun t => ∫ s in (0)..t, H a0 af A 1 t s :=
    (continuous_parametric_primitive_of_continuous (f := H a0 af A 1)
      (by unfold H; fun_prop)).comp (continuous_id.prodMk continuous_id)
  have r : Continuous fun t => ∫ s in (0)..t, G a0 af A 1 t s :=
    (continuous_parametric_primitive_of_continuous (f := G a0 af A 1)
      (by unfold G; fun_prop)).comp (continuous_id.prodMk continuous_id)
  filter_upwards [lt_mem_nhds strict, l.continuousAt.eventually (gt_mem_nhds sl),
    r.continuousAt.eventually (lt_mem_nhds sr)] with t x y z
  exact ⟨x.le, y.le, z.le⟩

private lemma closed_phase_set {X : Type} [TopologicalSpace X] {t p z h k c : X → ℝ}
    (ht : Continuous t) (hp : Continuous p) (hz : Continuous z)
    (hh : Continuous h) (hk : Continuous k) (hc : Continuous c) :
    IsClosed {x | Fits v0 a0 vf af V A (t x) (p x) (z x) (h x) (k x) (c x) ∧
      area v0 a0 vf af (p x) (z x) (h x) (k x) (c x) ≤ D} := by
  simp only [Fits, Phases, gain, area, ofPred_and, ofPred_or]
  repeat' first | apply IsClosed.inter | apply IsClosed.union
  all_goals first | apply isClosed_le | apply isClosed_eq
  all_goals fun_prop

-- Project the contacts on the wrong side of D from a compact box of phase parameters.
private lemma above (hv : Safe v0 a0 V A) (hw : Safe vf (-af) V A)
    (h : Motion D v0 a0 vf af V A 1 T a) (miss : ¬Upper D v0 a0 vf af V A T) :
    ∀ᶠ t in 𝓝 T, ∃ U, Upper U v0 a0 vf af V A t ∧ D < U := by
  obtain ⟨U, hu⟩ := (domain_of_motion h).upper hv hw
  obtain ⟨b, hb⟩ := (hu.greatest hv hw).1
  have dom := interior h hb (fun e => miss (e ▸ hu))
  let P := Icc (-A) A
  let C := Icc 0 (T+1)
  let Box := ↥P × ↥P × ↥C × ↥C × ↥C
  let : CompactSpace Box := by unfold Box P C; infer_instance
  let S : Set (Box × ℝ) := {x |
    let p : ℝ := x.1.1
    let z : ℝ := x.1.2.1
    let h : ℝ := x.1.2.2.1
    let k : ℝ := x.1.2.2.2.1
    let c : ℝ := x.1.2.2.2.2
    Fits v0 a0 vf af V A x.2 p z h k c ∧ area v0 a0 vf af p z h k c ≤ D}
  have closed : IsClosed S := by
    unfold S Box P C
    apply closed_phase_set <;> fun_prop
  have out : T ∈ (Prod.snd '' S)ᶜ := by
    rintro ⟨⟨⟨p, z, y, k, c⟩, t⟩, ⟨fit, le⟩, et⟩
    change t = T at et
    subst t
    have hu' : Upper (area v0 a0 vf af p z y k c) v0 a0 vf af V A T :=
      ⟨p, z, y, k, c, fit, rfl⟩
    exact miss ((le.antisymm ((hu'.greatest hv hw).2 ⟨a, h⟩)) ▸ hu')
  filter_upwards [dom, gt_mem_nhds (show T < T+1 by linarith),
    (isClosedMap_snd_of_compactSpace S closed).isOpen_compl.mem_nhds out] with t hd ht hout
  obtain ⟨d, p, z, y, k, c, fit, rfl⟩ := hd.upper hv hw
  refine ⟨_, ⟨p, z, y, k, c, fit, rfl⟩, lt_of_not_ge fun le => hout ?_⟩
  have box : p ∈ P ∧ z ∈ P ∧ y ∈ C ∧ k ∈ C ∧ c ∈ C := by
    have ph := fit.1
    unfold Phases at ph
    simp only [P, C, mem_Icc]
    grind
  obtain ⟨i, j, l, r, s⟩ := box
  exact ⟨((⟨p, i⟩, ⟨z, j⟩, ⟨y, l⟩, ⟨k, r⟩, ⟨c, s⟩), t), ⟨fit, le⟩, rfl⟩

private lemma safe_neg {v x : ℝ} (h : Safe v x V A) : Safe (-v) (-x) V A := by
  refine ⟨by simpa using h.1, by simpa using h.2.1, ?_⟩
  rw [abs_neg x, show -v + -x*|x|/2 = -(v+x*|x|/2) by ring, abs_neg]
  exact h.2.2

private lemma first_contact (ha : 0 < A) (hv : Safe v0 a0 V A) (hw : Safe vf (-af) V A)
    (least : IsLeast {t | ∃ b, Motion D v0 a0 vf af V A 1 t b} T) :
    Upper D v0 a0 vf af V A T ∨ Upper (-D) (-v0) (-a0) (-vf) (-af) V A T := by
  obtain ⟨a, h⟩ := least.1
  by_contra! miss
  have up := above hv hw h miss.1
  have down := above (safe_neg hv) (safe_neg hw) (reflection h) miss.2
  obtain ⟨t, ⟨⟨U, hu, du⟩, ⟨L, hl, dl⟩⟩, lt⟩ :=
    ((show ∀ᶠ s in 𝓝[<] T, _ from (up.and down).filter_mono nhdsWithin_le_nhds).and
      self_mem_nhdsWithin).exists
  have high := hu.greatest hv hw
  have low := hl.greatest (safe_neg hv) (safe_neg hw)
  obtain ⟨b, hb⟩ := low.1
  have bot := reflection hb
  simp only [neg_neg] at bot
  apply (not_le.mpr lt) (least.2 ?_)
  have hf : |af| ≤ A := by simpa using hw.2.1
  apply (exists_motion_iff ha zero_lt_one hv.2.1 hf).mpr
  refine ⟨((exists_motion_iff ha zero_lt_one hv.2.1 hf).mp high.1).1,
    -L, U, ⟨⟨_, bot⟩, ?_⟩, high, by linarith, du.le⟩
  rintro d ⟨c, m⟩
  exact neg_le.mp (low.2 ⟨_, reflection m⟩)

/-! ### Normalize jerk without changing the time variable -/

private lemma scale {s : ℝ} (hs : 0 < s) (h : Motion D v0 a0 vf af V A J T a) :
    Motion (s*D) (s*v0) (s*a0) (s*vf) (s*af) (s*V) (s*A) (s*J) T (fun t => s*a t) := by
  have hv (t) : vel (s*v0) (fun x => s*a x) t = s * vel v0 a t := by
    simp [vel, velocity, intervalIntegral.integral_const_mul, mul_add]
  refine ⟨h.time_nonneg, ?_, by rw [hv, h.vel_end], by rw [h.acc_start], by rw [h.acc_end],
    fun t ht => ?_, fun t ht => ?_, fun t ht u hu => ?_⟩
  · simp_rw [hv, intervalIntegral.integral_const_mul, h.displacement]
  · rw [hv, abs_mul, abs_of_pos hs]
    exact mul_le_mul_of_nonneg_left (h.vel_bound t ht) hs.le
  · rw [abs_mul, abs_of_pos hs]
    exact mul_le_mul_of_nonneg_left (h.acc_bound t ht) hs.le
  · rw [← mul_sub, abs_mul, abs_of_pos hs, mul_assoc]
    exact mul_le_mul_of_nonneg_left (h.jerk_bound t ht u hu) hs.le

private lemma normalized (hj : 0 < J) (hv : |v0| ≤ V) (ha : |a0| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) : Safe (v0/J) (a0/J) (V/J) (A/J) := by
  refine ⟨by rw [abs_div, abs_of_pos hj]; gcongr, by rw [abs_div, abs_of_pos hj]; gcongr, ?_⟩
  rw [abs_div, abs_of_pos hj, show v0/J+a0/J*(|a0|/J)/2 = settled v0 a0 J/J by
    unfold settled; field_simp, abs_div, abs_of_pos hj]
  gcongr

/-- All speed- and phase-admissible polynomial contacts, in seconds. -/
def roots (D v0 a0 vf af V A J : ℝ) : Set ℝ :=
  {t | Root (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) t ∨
    Root (-(D/J)) (-(v0/J)) (-(a0/J)) (-(vf/J)) (-(af/J)) (V/J) (A/J) t}

noncomputable def tClosed (D v0 a0 vf af V A J : ℝ) :=
  sInf (roots D v0 a0 vf af V A J)

/-- The candidate set of the closed form is finite in both directions, so
`tClosed` is the minimum of a finite explicit set, not merely an infimum. -/
theorem roots_finite (ha : 0 < A) (hj : 0 < J) :
    (roots D v0 a0 vf af V A J).Finite := by
  have h1 : Set.Finite {t | Root (D / J) (v0 / J) (a0 / J) (vf / J) (af / J)
      (V / J) (A / J) t} := root_finite (div_pos ha hj)
  have h2 : Set.Finite {t | Root (-(D / J)) (-(v0 / J)) (-(a0 / J)) (-(vf / J))
      (-(af / J)) (V / J) (A / J) t} := root_finite (div_pos ha hj)
  have hunion : roots D v0 a0 vf af V A J =
      {t | Root (D / J) (v0 / J) (a0 / J) (vf / J) (af / J) (V / J) (A / J) t} ∪
      {t | Root (-(D / J)) (-(v0 / J)) (-(a0 / J)) (-(vf / J)) (-(af / J))
        (V / J) (A / J) t} := by
    ext t
    simp only [roots, Set.mem_ofPred_eq, Set.mem_union]
  rw [hunion]
  exact h1.union h2

section
variable (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
include hv ha hj h0 ha0 hf haf hs he

theorem tStar_least_root :
    IsLeast (roots D v0 a0 vf af V A J) (tStar D v0 a0 vf af V A J) := by
  have least := fastest_isLeast (D := D) hv ha hj h0 ha0 hf haf hs he
  have back {t : ℝ} {g : ℝ → ℝ}
      (h : Motion (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) 1 t g) :
      tStar D v0 a0 vf af V A J ≤ t := by
    apply least.2
    exact ⟨_, by simpa only [mul_div_cancel₀ _ hj.ne', mul_one] using scale hj h⟩
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have pos := div_pos ha hj
  constructor
  · obtain ⟨g, hg⟩ := least.1
    have norm := scale (inv_pos.mpr hj) hg
    rw [inv_mul_cancel₀ hj.ne'] at norm
    simp only [← div_eq_inv_mul] at norm
    refine Or.imp (root_iff_upper pos (div_pos hv hj) l).mpr
      (root_iff_upper pos (div_pos hv hj) (safe_neg l)).mpr ?_
    exact first_contact pos l r ⟨⟨_, norm⟩, fun _ ⟨_, h⟩ => back h⟩
  rintro t (root|root)
  · obtain ⟨_, h⟩ := (((root_iff_upper pos (div_pos hv hj) l).mp root).greatest l r).1
    exact back h
  · obtain ⟨_, h⟩ := (((root_iff_upper pos (div_pos hv hj) (safe_neg l)).mp root).greatest
      (safe_neg l) (safe_neg r)).1
    have m := reflection h
    simp only [neg_neg] at m
    exact back m

theorem tStar_eq_tClosed :
    tStar D v0 a0 vf af V A J = tClosed D v0 a0 vf af V A J :=
  (tStar_least_root hv ha hj h0 ha0 hf haf hs he).csInf_eq.symm

theorem closed_isLeast :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tClosed D v0 a0 vf af V A J) := by
  rw [← tStar_eq_tClosed hv ha hj h0 ha0 hf haf hs he]
  exact fastest_isLeast hv ha hj h0 ha0 hf haf hs he

theorem tClosed_mem_roots :
    tClosed D v0 a0 vf af V A J ∈ roots D v0 a0 vf af V A J := by
  rw [← tStar_eq_tClosed hv ha hj h0 ha0 hf haf hs he]
  exact (tStar_least_root hv ha hj h0 ha0 hf haf hs he).1

theorem roots_nonempty : (roots D v0 a0 vf af V A J).Nonempty :=
  ⟨tClosed D v0 a0 vf af V A J,
    tClosed_mem_roots hv ha hj h0 ha0 hf haf hs he⟩

/-- `tClosed` is the minimum of the finite candidate set. -/
theorem tClosed_eq_min' :
    tClosed D v0 a0 vf af V A J =
      (roots_finite ha hj).toFinset.min'
        ⟨tClosed D v0 a0 vf af V A J, by
          rw [Set.Finite.mem_toFinset]
          exact tClosed_mem_roots hv ha hj h0 ha0 hf haf hs he⟩ := by
  apply le_antisymm
  · apply Finset.le_min'
    intro y hy
    rw [Set.Finite.mem_toFinset] at hy
    rw [← tStar_eq_tClosed hv ha hj h0 ha0 hf haf hs he]
    exact (tStar_least_root hv ha hj h0 ha0 hf haf hs he).2 hy
  · apply Finset.min'_le
    rw [Set.Finite.mem_toFinset]
    exact tClosed_mem_roots hv ha hj h0 ha0 hf haf hs he

end

theorem tClosed_zero_accel (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    tClosed D v0 0 vf 0 V A J = PositionJerkState1D.tStar D v0 vf V A J := by
  rw [← tStar_eq_tClosed hv ha hj h0 (by simpa using ha.le) hf (by simpa using ha.le)
    (by simpa [settled] using h0) (by simpa [settled] using hf)]
  exact tStar_zero_accel hv ha hj h0 hf

/-- A convex combination of two motions with the same ends is a motion, over the combined distance. -/
private lemma mix_motion {d1 d2 x : ℝ} {b c : ℝ → ℝ} (hj : 0 < J) (x0 : 0 ≤ x) (x1 : x ≤ 1)
    (h : Motion d1 v0 a0 vf af V A J T b) (k : Motion d2 v0 a0 vf af V A J T c) :
    Motion ((1-x)*d1 + x*d2) v0 a0 vf af V A J T (fun t => (1-x)*b t + x*c t) := by
  have hy : 0 ≤ 1 - x := sub_nonneg.mpr x1
  have bound {s t B : ℝ} (hs : |s| ≤ B) (ht : |t| ≤ B) : |(1-x)*s + x*t| ≤ B := by
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg hy]
    exact (add_le_add (mul_le_mul_of_nonneg_left hs hy)
      (mul_le_mul_of_nonneg_left ht x0)).trans_eq (by ring)
  have int_mix {g i : ℝ → ℝ} {t : ℝ} (hg : IntervalIntegrable g volume 0 t)
      (hi : IntervalIntegrable i volume 0 t) :
      (∫ s in (0)..t, ((1-x)*g s + x*i s)) = (1-x)*(∫ s in (0)..t, g s) + x*∫ s in (0)..t, i s := by
    rw [integral_add (hg.const_mul _) (hi.const_mul _), intervalIntegral.integral_const_mul,
      intervalIntegral.integral_const_mul]
  have hb := continuousOn_of_jerk hj.le h.jerk_bound
  have hc := continuousOn_of_jerk hj.le k.jerk_bound
  have hv (t) (ht : t ∈ Icc 0 T) :
      vel v0 (fun t => (1-x)*b t + x*c t) t = (1-x)*vel v0 b t + x*vel v0 c t := by
    unfold vel velocity
    rw [int_mix (integrableOn_segment hb le_rfl ht.1 ht.2) (integrableOn_segment hc le_rfl ht.1 ht.2)]
    ring
  have hT := h.time_nonneg
  have vi {g : ℝ → ℝ} (hg : ContinuousOn g (Icc 0 T)) : IntervalIntegrable (vel v0 g) volume 0 T :=
    integrableOn_segment (continuousOn_const.add (continuousOn_velocity hg hT)) le_rfl hT le_rfl
  refine ⟨hT, ?_, by rw [hv T ⟨hT, le_rfl⟩, h.vel_end, k.vel_end]; ring,
    by simp only [h.acc_start, k.acc_start]; ring, by simp only [h.acc_end, k.acc_end]; ring,
    fun t ht => by rw [hv t ht]; exact bound (h.vel_bound t ht) (k.vel_bound t ht),
    fun t ht => bound (h.acc_bound t ht) (k.acc_bound t ht), fun s hs t ht => ?_⟩
  · rw [integral_congr (fun t ht => hv t (uIcc_of_le hT ▸ ht)), int_mix (vi hb) (vi hc),
      h.displacement, k.displacement]
  · rw [show (1-x)*b t + x*c t - ((1-x)*b s + x*c s) = (1-x)*(b t - b s) + x*(c t - c s) by ring]
    exact bound (h.jerk_bound s hs t ht) (k.jerk_bound s hs t ht)

/-! ### All feasible durations (spec/many-axes-modes.md) -/

/-- **Every boundary of the feasible set is an envelope contact,** so it is one of the finitely many candidate
roots, not only the first one. -/
theorem frontier_feasible_subset_roots (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    frontier {T | ∃ a, Motion D v0 a0 vf af V A J T a} ⊆ roots D v0 a0 vf af V A J := by
  intro T hT
  have closed : IsClosed {T | ∃ a, Motion D v0 a0 vf af V A J T a} :=
    closed_feasible hj continuous_id continuous_const
  rw [closed.frontier_eq] at hT
  obtain ⟨⟨a, hm⟩, hi⟩ := hT
  by_contra hroot
  refine hi (mem_interior_iff_mem_nhds.mpr ?_)
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have pos := div_pos ha hj
  have norm := scale (inv_pos.mpr hj) hm
  rw [inv_mul_cancel₀ hj.ne'] at norm
  simp only [← div_eq_inv_mul] at norm
  have miss : ¬Upper (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T := fun h =>
    hroot (Or.inl ((root_iff_upper pos (div_pos hv hj) l).mpr h))
  have miss' : ¬Upper (-(D/J)) (-(v0/J)) (-(a0/J)) (-(vf/J)) (-(af/J)) (V/J) (A/J) T := fun h =>
    hroot (Or.inr ((root_iff_upper pos (div_pos hv hj) (safe_neg l)).mpr h))
  filter_upwards [above l r norm miss, above (safe_neg l) (safe_neg r) (reflection norm) miss']
    with t ⟨U, hu, du⟩ ⟨L, hl, dl⟩
  have high := hu.greatest l r
  have low := hl.greatest (safe_neg l) (safe_neg r)
  obtain ⟨b, hb⟩ := low.1
  have bot := reflection hb
  simp only [neg_neg] at bot
  have haf' : |af/J| ≤ A/J := by simpa using r.2.1
  have mid : ∃ g, Motion (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) 1 t g := by
    apply (exists_motion_iff pos zero_lt_one l.2.1 haf').mpr
    refine ⟨((exists_motion_iff pos zero_lt_one l.2.1 haf').mp high.1).1,
      -L, U, ⟨⟨_, bot⟩, ?_⟩, high, by linarith, du.le⟩
    rintro d ⟨c, m⟩
    exact neg_le.mp (low.2 ⟨_, reflection m⟩)
  obtain ⟨g, hg⟩ := mid
  exact ⟨_, by simpa only [mul_div_cancel₀ _ hj.ne', mul_one] using scale hj hg⟩

/-- **Every long enough duration is feasible:** remove `a0`, stop, wait any time, cover the remaining distance
from rest and add `af`. -/
theorem eventually_exists_motion (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    ∃ B, ∀ T ≥ B, ∃ a, Motion D v0 a0 vf af V A J T a := by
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
  have z : |(0 : ℝ)| ≤ V := by simpa using hv.le
  obtain ⟨_, m1⟩ := PositionJerkState1D.exists_motion (D := 0) hv ha hj hs z
  obtain ⟨_, m2⟩ := PositionJerkState1D.exists_motion (D := D - d - e) hv ha hj z he
  obtain ⟨_, left⟩ := hb.join m1 hj.le
  obtain ⟨_, right⟩ := m2.join tail hj.le
  set t1 := r + PositionJerkState1D.tStar 0 (settled v0 a0 J) 0 V A J with ht1
  set t2 := PositionJerkState1D.tStar (D - d - e) 0 (settled vf (-af) J) V A J + s with ht2
  refine ⟨t1 + t2, fun T hT => ?_⟩
  have wait : Motion 0 0 0 0 0 V A J (T - (t1 + t2)) (fun _ => 0) := by
    refine ⟨sub_nonneg.mpr hT, ?_, ?_, rfl, rfl, ?_, ?_, ?_⟩
    · simp [vel, velocity]
    · simp [vel, velocity]
    · intro t _; simp [vel, velocity, hv.le]
    · intro t _; simp [ha.le]
    · intro x _ y _; simp [mul_nonneg hj.le (abs_nonneg _)]
  obtain ⟨_, x⟩ := left.join wait hj.le
  obtain ⟨g, y⟩ := x.join right hj.le
  rw [show d + 0 + 0 + (D - d - e + e) = D by ring,
    show t1 + (T - (t1 + t2)) + t2 = T by ring] at y
  exact ⟨g, y⟩

/-! ### The motion at a given duration has at most thirteen phases -/

/-- **At every feasible duration there is a motion with at most thirteen phases** of constant jerk in
`[-J, J]`: the mix of the two extremal seven-phase motions. -/
theorem exists_phased_motion (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
    (hm : ∃ a, Motion D v0 a0 vf af V A J T a) :
    ∃ b, Motion D v0 a0 vf af V A J T b ∧ ∃ S : Finset ℝ, S.card ≤ 12 ∧ Phased S J T b := by
  obtain ⟨a, hm⟩ := hm
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have pos := div_pos ha hj
  have norm := scale (inv_pos.mpr hj) hm
  rw [inv_mul_cancel₀ hj.ne'] at norm
  simp only [← div_eq_inv_mul] at norm
  obtain ⟨U, hu⟩ := (domain_of_motion norm).upper l r
  obtain ⟨W, hw⟩ := (domain_of_motion (reflection norm)).upper (safe_neg l) (safe_neg r)
  obtain ⟨g, hg, S, hS, gS⟩ := hu.exists_phased l r
  obtain ⟨k, hk, R, hR, kR⟩ := hw.exists_phased (safe_neg l) (safe_neg r)
  have low := reflection hk
  simp only [neg_neg] at low
  -- The target displacement lies between the two extremal ones.
  have le_up : D/J ≤ U := (hu.greatest l r).2 ⟨_, norm⟩
  have ge_low : -W ≤ D/J :=
    neg_le.mp ((hw.greatest (safe_neg l) (safe_neg r)).2 ⟨_, reflection norm⟩)
  obtain ⟨x, x0, x1, hx⟩ : ∃ x : ℝ, 0 ≤ x ∧ x ≤ 1 ∧ (1-x)*(-W) + x*U = D/J := by
    rcases (ge_low.trans le_up).eq_or_lt with e | lt
    · exact ⟨0, le_rfl, zero_le_one, by rw [le_antisymm (e ▸ le_up) ge_low]; ring⟩
    have d : 0 < U - -W := sub_pos.mpr lt
    refine ⟨(D/J - -W)/(U - -W), div_nonneg (by linarith) d.le,
      (div_le_one d).mpr (by linarith), ?_⟩
    have d' : U + W ≠ 0 := by rw [sub_neg_eq_add] at d; exact d.ne'
    rw [sub_neg_eq_add, sub_neg_eq_add]
    field_simp
    ring
  have mixed := mix_motion zero_lt_one x0 x1 low hg
  rw [hx] at mixed
  have back := scale hj mixed
  simp only [mul_div_cancel₀ _ hj.ne', mul_one] at back
  refine ⟨_, back, S ∪ R, (Finset.card_union_le _ _).trans (add_le_add hS hR), ?_⟩
  intro u v u0 uv vT free
  obtain ⟨c, m, hm1, e1⟩ := gS u v u0 uv vT fun y hy => free y (Finset.mem_union_left _ hy)
  obtain ⟨c', m', hm2, e2⟩ := kR u v u0 uv vT fun y hy => free y (Finset.mem_union_right _ hy)
  refine ⟨J*((1-x)*(-c') + x*c), J*((1-x)*(-m') + x*m), ?_, fun s hs => ?_⟩
  · rw [abs_mul, abs_of_pos hj]
    refine mul_le_of_le_one_right hj.le ((abs_add_le _ _).trans ?_)
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg (sub_nonneg.mpr x1), abs_neg]
    exact (add_le_add (mul_le_mul_of_nonneg_left hm2 (sub_nonneg.mpr x1))
      (mul_le_mul_of_nonneg_left hm1 x0)).trans_eq (by ring)
  · simp only [e1 s hs, e2 s hs]
    ring

end Trajectories.PositionJerkGeneral1D
