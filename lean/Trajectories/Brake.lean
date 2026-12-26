/-
Braking one axis within velocity, acceleration, and jerk limits (ROADMAP: braking).

First ramp the initial acceleration to zero. Then use a signed S-curve to bring
the remaining velocity to zero. The ramp takes the velocity straight from `v0` to
`v0 + a0 * |a0| / (2 * j)`, so it stays within the limit when both ends do, and the
S-curve only decreases the remaining speed (`Recovery.exists_stop`). No stop exists from any other state.
The least stopping time is attained by one of the acceleration envelopes.
-/
import Trajectories.Directional
import Trajectories.VelocityState1D

namespace Trajectories.Brake

open MeasureTheory intervalIntegral Set
open PositionJerkState1D (vel BoundaryMotion)

/-- A stop over `[0, T]` with bounded velocity and acceleration and a Lipschitz bound on acceleration. -/
def Stops (v0 a0 vMax aMax j T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = a0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r|) ∧
    (∀ t ∈ Icc 0 T, |v0 + ∫ s in (0)..t, a s| ≤ vMax) ∧ v0 + ∫ s in (0)..T, a s = 0

variable {v0 a0 vMax aMax j T T' : ℝ} {a : ℝ → ℝ}

/-- A stop is a motion to rest, wherever it ends. -/
private theorem Stops.of_motion {D : ℝ} (h : BoundaryMotion D v0 a0 0 0 vMax aMax j T a) :
    Stops v0 a0 vMax aMax j T a :=
  ⟨h.time_nonneg, h.acc_start, h.acc_end, h.abs_acc, h.jerk, h.abs_vel, h.vel_end⟩

private theorem Stops.motion (h : Stops v0 a0 vMax aMax j T a) :
    BoundaryMotion (∫ t in (0)..T, vel v0 a t) v0 a0 0 0 vMax aMax j T a :=
  let ⟨hT, h0, hend, hb, hl, hv, he⟩ := h
  .of_abs hT rfl he h0 hend hv hb hl

/-- Every state within the limits, from which removing the acceleration leads to a velocity within the
limit, admits a stop within `vMax / aMax + 2 * aMax / j`. -/
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ T a, Stops v0 a0 vMax aMax j T a ∧ T ≤ vMax / aMax + 2 * aMax / j := by
  obtain ⟨T, a, h, hT⟩ := Recovery.exists_stop (L := .symmetric vMax aMax j hv ha hj)
    ⟨abs_le.mp ha0, abs_le.mp hv0, abs_le.mp hstate⟩
  refine ⟨T, a, .of_motion h, hT.trans_eq ?_⟩
  simp only [Recovery.stopBound, Recovery.Limits.symmetric, Recovery.Bounds.symmetric, neg_neg, max_self]
  ring

/-! ### The time-optimal stop -/

/-- The upper envelope for the acceleration of a stop. -/
noncomputable def G (a0 aMax j T s : ℝ) : ℝ :=
  min aMax (min (a0 + j * s) (j * (T - s)))

/-- The lower envelope for the acceleration of a stop. -/
noncomputable def H (a0 aMax j T s : ℝ) : ℝ :=
  max (-aMax) (max (a0 - j * s) (-(j * (T - s))))

/-- The durations the envelopes allow. -/
def Allowed (v0 a0 aMax j T : ℝ) : Prop :=
  |a0| / j ≤ T ∧ (∫ s in (0)..T, H a0 aMax j T s) ≤ -v0 ∧
    -v0 ≤ ∫ s in (0)..T, G a0 aMax j T s

private theorem continuous_G : Continuous fun p : ℝ × ℝ => G a0 aMax j p.1 p.2 := by
  unfold G
  fun_prop

private theorem continuous_H : Continuous fun p : ℝ × ℝ => H a0 aMax j p.1 p.2 := by
  unfold H
  fun_prop

/-- Every stop's duration is allowed. -/
theorem Stops.allowed (hj : 0 < j) (h : Stops v0 a0 vMax aMax j T a) :
    Allowed v0 a0 aMax j T := by
  let ⟨hT, h0, hend, hbound, hlip, _, harea⟩ := h
  have m : VelocityState1D.Motion v0 a0 0 0 aMax j T a := ⟨hT, h0, hend, hbound, hlip, harea⟩
  simpa [Allowed, G, H, VelocityState1D.G, VelocityState1D.H] using m.allowed hj

/-- When `vf = af = 0`, `tStar` is the least duration in `Brake.Allowed`, hence equals
`Brake.optimal_stop`'s optimal stop time. -/
theorem _root_.Trajectories.VelocityState1D.tStar_brake_isLeast (ha : 0 < aMax) (hj : 0 < j) (ha0 : |a0| ≤ aMax) :
    IsLeast {T | Allowed v0 a0 aMax j T} (VelocityState1D.tStar v0 a0 0 0 aMax j) := by
  have h0 : |(0 : ℝ)| ≤ aMax := by simpa using ha.le
  convert VelocityState1D.fastest_isLeast (v0 := v0) (vf := 0) ha hj ha0 h0 using 3 with T
  rw [VelocityState1D.exists_motion_iff ha hj ha0 h0]
  simp [Allowed, G, H, VelocityState1D.G, VelocityState1D.H]

private theorem continuous_integral_H :
    Continuous fun T : ℝ => ∫ s in (0)..T, H a0 aMax j T s :=
  continuous_parametric_intervalIntegral_of_continuous continuous_H continuous_id

private theorem continuous_integral_G :
    Continuous fun T : ℝ => ∫ s in (0)..T, G a0 aMax j T s :=
  continuous_parametric_intervalIntegral_of_continuous continuous_G continuous_id

private theorem envelopes_eq_of_min_duration (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (hT : T = |a0| / j) {s : ℝ} (hs : s ∈ Icc 0 T) :
    H a0 aMax j T s = G a0 aMax j T s := by
  have hjT : j * T = |a0| := by rw [hT, mul_div_cancel₀ _ hj.ne']
  have hjs := mul_nonneg hj.le hs.1
  have hjTs := mul_nonneg hj.le (sub_nonneg.mpr hs.2)
  rcases le_total 0 a0 with hsign | hsign
  · rw [abs_of_nonneg hsign] at hjT ha0
    have heq : a0 - j * s = j * (T - s) := by linarith only [hjT]
    rw [H, G, heq, max_eq_left (show -(j * (T - s)) ≤ j * (T - s) by linarith),
      max_eq_right (show -aMax ≤ j * (T - s) by linarith),
      min_eq_right (show j * (T - s) ≤ a0 + j * s by linarith),
      min_eq_right (show j * (T - s) ≤ aMax by linarith)]
  · rw [abs_of_nonpos hsign] at hjT ha0
    have heq : a0 + j * s = -(j * (T - s)) := by linarith only [hjT]
    rw [H, G, heq, max_eq_right (show a0 - j * s ≤ -(j * (T - s)) by linarith),
      max_eq_right (show -aMax ≤ -(j * (T - s)) by linarith),
      min_eq_left (show -(j * (T - s)) ≤ j * (T - s) by linarith),
      min_eq_right (show -(j * (T - s)) ≤ aMax by linarith)]

private theorem eq_of_isLeast_allowed (hj : 0 < j) (ha0 : |a0| ≤ aMax)
    (h : IsLeast {T | Allowed v0 a0 aMax j T} T) :
    (∫ s in (0)..T, H a0 aMax j T s) = -v0 ∨
      -v0 = ∫ s in (0)..T, G a0 aMax j T s := by
  obtain ⟨hduration, hlo, hhi⟩ := h.1
  rcases hduration.eq_or_lt with heq | hlt
  · have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) hj.le).trans hduration
    have hint : (∫ s in (0)..T, H a0 aMax j T s) = ∫ s in (0)..T, G a0 aMax j T s := by
      apply integral_congr
      rw [uIcc_of_le hT]
      exact fun _ hs => envelopes_eq_of_min_duration hj ha0 heq.symm hs
    exact Or.inl (hlo.antisymm (hhi.trans_eq hint.symm))
  · rcases hlo.eq_or_lt with hlo | hlo
    · exact Or.inl hlo
    rcases hhi.eq_or_lt with hhi | hhi
    · exact Or.inr hhi
    exfalso
    let S := Ioi (|a0| / j) ∩
      ({t | (∫ s in (0)..t, H a0 aMax j t s) < -v0} ∩
        {t | -v0 < ∫ s in (0)..t, G a0 aMax j t s})
    have hopen : IsOpen S := isOpen_Ioi.inter
      ((isOpen_lt continuous_integral_H continuous_const).inter
        (isOpen_lt continuous_const continuous_integral_G))
    obtain ⟨ε, hε, hball⟩ := Metric.isOpen_iff.mp hopen T ⟨hlt, hlo, hhi⟩
    have hmem : T - ε / 2 ∈ S := hball (by
      rw [Metric.mem_ball, Real.dist_eq, show T - ε / 2 - T = -(ε / 2) by ring,
        abs_neg, abs_of_nonneg (by positivity)]
      linarith)
    exact (not_le_of_gt (show T - ε / 2 < T by linarith))
      (h.2 (show Allowed v0 a0 aMax j (T - ε / 2) from ⟨hmem.1.le, hmem.2.1.le, hmem.2.2.le⟩))

private theorem stops_H (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax)
    (hduration : |a0| / j ≤ T) (harea : (∫ s in (0)..T, H a0 aMax j T s) = -v0) :
    Stops v0 a0 vMax aMax j T (H a0 aMax j T) := by
  have hT : 0 ≤ T := (div_nonneg (abs_nonneg _) hj.le).trans hduration
  have haT : |a0| ≤ j * T := by simpa only [mul_comm] using (div_le_iff₀ hj).1 hduration
  have h0 : H a0 aMax j T 0 = a0 := by
    rw [H, mul_zero, sub_zero, sub_zero, max_eq_left (abs_le.mp haT).1,
      max_eq_right (abs_le.mp ha0).1]
  have hend : H a0 aMax j T T = 0 := by
    rw [H, sub_self, mul_zero, neg_zero, max_eq_right (sub_nonpos.mpr (abs_le.mp haT).2),
      max_eq_right (neg_nonpos.mpr ha.le)]
  have hlip (r s : ℝ) : |H a0 aMax j T s - H a0 aMax j T r| ≤ j * |s - r| := by
    unfold H
    refine (abs_max_sub_max_le_max _ _ _ _).trans (max_le ?_ ?_)
    · simp [mul_nonneg hj.le (abs_nonneg (s - r))]
    refine (abs_max_sub_max_le_max _ _ _ _).trans (max_le ?_ ?_)
    · rw [show (a0 - j * s) - (a0 - j * r) = -(j * (s - r)) by ring,
        abs_neg, abs_mul, abs_of_pos hj]
    · rw [show -(j * (T - s)) - -(j * (T - r)) = j * (s - r) by ring, abs_mul,
        abs_of_pos hj]
  have hc : Continuous (H a0 aMax j T) :=
    continuous_H.comp (continuous_const.prodMk continuous_id)
  let t0 := max a0 0 / j
  have ht0 : 0 ≤ t0 := div_nonneg (le_max_right _ _) hj.le
  have ht0T : t0 ≤ T :=
    (div_le_div_of_nonneg_right (max_le (le_abs_self _) (abs_nonneg _)) hj.le).trans hduration
  have hjt0 : j * t0 = max a0 0 := mul_div_cancel₀ _ hj.ne'
  -- The lower envelope follows the initial ramp while it is positive.
  have hfirst (hpos : 0 ≤ a0) (s : ℝ) (hs : s ∈ Icc 0 t0) :
      H a0 aMax j T s = j * (t0 - s) := by
    have hlinear : a0 - j * s = j * (t0 - s) := by
      rw [max_eq_left hpos] at hjt0
      linarith only [hjt0]
    have hnonneg : 0 ≤ j * (t0 - s) := mul_nonneg hj.le (sub_nonneg.mpr hs.2)
    have htail : 0 ≤ j * (T - s) := mul_nonneg hj.le (sub_nonneg.mpr (hs.2.trans ht0T))
    rw [H, hlinear, max_eq_left (show -(j * (T - s)) ≤ j * (t0 - s) by linarith),
      max_eq_right (show -aMax ≤ j * (t0 - s) by linarith)]
  have hsecond (s : ℝ) (hs : s ∈ Icc t0 T) : H a0 aMax j T s ≤ 0 := by
    have h := mul_le_mul_of_nonneg_left hs.1 hj.le
    rw [hjt0] at h
    exact max_le (by linarith) (max_le (sub_nonpos.mpr ((le_max_left _ _).trans h))
      (neg_nonpos.mpr (mul_nonneg hj.le (sub_nonneg.mpr hs.2))))
  let v (t : ℝ) := v0 + ∫ s in (0)..t, H a0 aMax j T s
  have hdiff (r s : ℝ) : v s = v r + ∫ x in r..s, H a0 aMax j T x := by
    dsimp [v]
    rw [add_assoc, integral_add_adjacent_intervals (hc.intervalIntegrable 0 r) (hc.intervalIntegrable r s)]
  have hvzero : v 0 = v0 := by simp [v]
  have hvend : v T = 0 := by simp [v, harea]
  have hmono : MonotoneOn v (Icc 0 t0) := by
    intro r hr s hs hrs
    by_cases hpos : 0 ≤ a0
    · rw [hdiff r s]
      apply le_add_of_nonneg_right
      exact integral_nonneg hrs (fun x hx => by
        rw [hfirst hpos x ⟨hr.1.trans hx.1, hx.2.trans hs.2⟩]
        exact mul_nonneg hj.le (sub_nonneg.mpr (hx.2.trans hs.2)))
    · have ht : t0 = 0 := by simp [t0, max_eq_right (le_of_not_ge hpos)]
      have hsr : s ≤ r := (hs.2.trans_eq ht).trans hr.1
      exact le_of_eq (congrArg v (hrs.antisymm hsr))
  have hanti : AntitoneOn v (Icc t0 T) := by
    intro r hr s hs hrs
    have hnonpos : (∫ x in r..s, H a0 aMax j T x) ≤ 0 := by
      simpa only [intervalIntegral.integral_zero] using integral_mono_on hrs (hc.intervalIntegrable r s)
        (continuous_const.intervalIntegrable r s : IntervalIntegrable (fun _ : ℝ => (0 : ℝ)) volume r s)
        (fun x hx => hsecond x ⟨hr.1.trans hx.1, hx.2.trans hs.2⟩)
    rw [hdiff r s]
    exact add_le_of_nonpos_right hnonpos
  have hpeak : v t0 ≤ vMax := by
    by_cases hpos : 0 ≤ a0
    · have harea0 : (∫ s in (0)..t0, H a0 aMax j T s) = a0 ^ 2 / (2 * j) := by
        calc
          (∫ s in (0)..t0, H a0 aMax j T s) = ∫ s in (0)..t0, j * (t0 - s) := by
            apply integral_congr
            rw [uIcc_of_le ht0]
            exact hfirst hpos
          _ = a0 ^ 2 / (2 * j) := by
            rw [Position1D.integral_mul_sub, sub_zero, sub_self]
            simp only [zero_pow (by decide : 2 ≠ 0), sub_zero, t0, max_eq_left hpos]
            field_simp [hj.ne']
      dsimp [v]
      rw [harea0, sq]
      simpa only [abs_of_nonneg hpos] using (abs_le.mp hstate).2
    · have ht : t0 = 0 := by simp [t0, max_eq_right (le_of_not_ge hpos)]
      rw [ht, hvzero]
      exact (abs_le.mp hv0).2
  refine ⟨hT, h0, hend, ?_, fun r _ s _ => hlip r s, ?_, hvend⟩
  · intro s hs
    apply abs_le.mpr
    refine ⟨le_max_left _ _, max_le (by linarith) (max_le ?_ ?_)⟩
    · linarith [(abs_le.mp ha0).2, mul_nonneg hj.le hs.1]
    · linarith [mul_nonneg hj.le (sub_nonneg.mpr hs.2)]
  · intro t ht
    apply abs_le.mpr
    rcases le_total t t0 with htfirst | htsecond
    · have hlo := hmono ⟨le_rfl, ht0⟩ ⟨ht.1, htfirst⟩ ht.1
      rw [hvzero] at hlo
      exact ⟨(abs_le.mp hv0).1.trans hlo, (hmono ⟨ht.1, htfirst⟩ ⟨ht0, le_rfl⟩ htfirst).trans hpeak⟩
    · have hlo := hanti ⟨htsecond, ht.2⟩ ⟨ht0T, le_rfl⟩ ht.2
      rw [hvend] at hlo
      have hv : 0 ≤ vMax := (abs_nonneg v0).trans hv0
      exact ⟨(neg_nonpos.mpr hv).trans hlo,
        (hanti ⟨le_rfl, ht0T⟩ ⟨htsecond, ht.2⟩ htsecond).trans hpeak⟩

private theorem Stops.neg (h : Stops v0 a0 vMax aMax j T a) :
    Stops (-v0) (-a0) vMax aMax j T (fun s => -a s) :=
  .of_motion (by simpa only [neg_zero] using PositionJerkGeneral1D.reflection h.motion)

private theorem G_eq_neg_H : G a0 aMax j T = fun s => -H (-a0) aMax j T s := by
  funext s
  simp only [G, H, ← min_neg_neg, neg_neg, neg_sub, sub_neg_eq_add, add_comm]

/-- **The optimal stop.** Under the hypotheses of `exists_stop`, the least stopping time
exists and is the least allowed duration. -/
theorem optimal_stop (_hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ Topt, IsLeast {T | ∃ a, Stops v0 a0 vMax aMax j T a} Topt ∧
      IsLeast {T | Allowed v0 a0 aMax j T} Topt := by
  have hleast := VelocityState1D.tStar_brake_isLeast (v0 := v0) ha hj ha0
  set Topt := VelocityState1D.tStar v0 a0 0 0 aMax j
  refine ⟨Topt, ⟨?_, ?_⟩, hleast⟩
  · have hduration : |a0| / j ≤ Topt := hleast.1.1
    rcases eq_of_isLeast_allowed hj ha0 hleast with hH | hG
    · exact ⟨_, stops_H ha hj hv0 ha0 hstate hduration hH⟩
    · have harea : (∫ s in (0)..Topt, H (-a0) aMax j Topt s) = -(-v0) := by
        rw [G_eq_neg_H, intervalIntegral.integral_neg] at hG
        linarith
      have hmirror := stops_H ha hj (by simpa only [abs_neg] using hv0)
        (by simpa only [abs_neg] using ha0)
        (by rwa [abs_neg, neg_mul, neg_div, ← neg_add, abs_neg])
        (by simpa only [abs_neg] using hduration) harea
      exact ⟨G a0 aMax j Topt, by
        simpa only [G_eq_neg_H, neg_neg] using hmirror.neg⟩
  · rintro t ⟨b, hb⟩
    exact hleast.2 (hb.allowed hj)

/-- **The condition is exact.** A stop exists from a state just when the state is within the limits and
removing its acceleration at full jerk leads to a velocity within the limit. -/
theorem exists_stop_iff (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) :
    (∃ T a, Stops v0 a0 vMax aMax j T a) ↔
      |v0| ≤ vMax ∧ |a0| ≤ aMax ∧ |v0 + a0 * |a0| / (2 * j)| ≤ vMax := by
  constructor
  · rintro ⟨T, a, h⟩
    have m := h.motion
    have hT := (h.allowed hj).1
    have hv0 : |v0| ≤ vMax := by simpa [vel, PositionJerk1D.velocity] using m.abs_vel 0 ⟨le_rfl, h.1⟩
    have ha0 : |a0| ≤ aMax := m.acc_start ▸ m.abs_acc 0 ⟨le_rfl, h.1⟩
    refine ⟨hv0, ha0, abs_le.mpr ⟨?_, ?_⟩⟩
    · by_contra! hs
      have neg : a0 < 0 := by
        by_contra! hpos
        have : 0 ≤ a0 * |a0| / (2 * j) := by positivity
        linarith [(abs_le.mp hv0).1]
      rw [abs_of_neg neg] at hT
      exact hT.not_gt (Recovery.motion_short_neg (L := .symmetric vMax aMax j hv ha hj) neg hs m)
    · by_contra! hs
      have pos : 0 < a0 := by
        by_contra! hneg
        have : a0 * |a0| / (2 * j) ≤ 0 :=
          div_nonpos_of_nonpos_of_nonneg (mul_nonpos_of_nonpos_of_nonneg hneg (abs_nonneg _)) (by positivity)
        linarith [(abs_le.mp hv0).2]
      rw [abs_of_pos pos] at hT
      exact hT.not_gt (Recovery.motion_short (L := .symmetric vMax aMax j hv ha hj) pos hs m)
  · rintro ⟨hv0, ha0, hstate⟩
    obtain ⟨T, a, h, -⟩ := exists_stop hv ha hj hv0 ha0 hstate
    exact ⟨T, a, h⟩

/-- A stop can be held: staying at rest after `T` keeps it a stop, up to any later time. -/
theorem Stops.extend (hj : 0 ≤ j) (h : Stops v0 a0 vMax aMax j T a) (hT : T ≤ T') :
    Stops v0 a0 vMax aMax j T' (fun t => if t ≤ T then a t else 0) := by
  have hv := (abs_nonneg _).trans (h.motion.abs_vel 0 ⟨le_rfl, h.1⟩)
  have ha := (abs_nonneg _).trans (h.motion.abs_acc 0 ⟨le_rfl, h.1⟩)
  have rest : BoundaryMotion 0 0 0 0 0 vMax aMax j (T' - T) (fun _ => 0) := by
    refine .of_abs (sub_nonneg.mpr hT) ?_ ?_ rfl rfl ?_ ?_ ?_ <;>
      simp [vel, PositionJerk1D.velocity, hv, ha, Recovery.Jerk]
    intros
    positivity
  have m := h.motion.append rest hj
  rw [add_sub_cancel] at m
  exact .of_motion m

end Trajectories.Brake

namespace Trajectories.BrakeN

variable {n : ℕ}

/-- **All axes stop together.** From states within the limits, every axis comes to rest within its limits, and all
are at rest by the largest of their bounds. -/
theorem all_stop [NeZero n] (v0 a0 vMax aMax j : Fin n → ℝ) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i)
    (hj : ∀ i, 0 < j i) (hv0 : ∀ i, |v0 i| ≤ vMax i) (ha0 : ∀ i, |a0 i| ≤ aMax i)
    (hstate : ∀ i, |v0 i + a0 i * |a0 i| / (2 * j i)| ≤ vMax i) :
    ∃ a : Fin n → ℝ → ℝ, ∀ i, Brake.Stops (v0 i) (a0 i) (vMax i) (aMax i) (j i)
      (Finset.univ.sup' Finset.univ_nonempty fun k => vMax k / aMax k + 2 * aMax k / j k) (a i) := by
  have hstop (i : Fin n) := Brake.exists_stop (hv i) (ha i) (hj i) (hv0 i) (ha0 i) (hstate i)
  choose T a hstops hbound using hstop
  refine ⟨fun i t => if t ≤ T i then a i t else 0, fun i => (hstops i).extend (hj i).le ?_⟩
  exact (hbound i).trans
    (Finset.le_sup' (fun k => vMax k / aMax k + 2 * aMax k / j k) (Finset.mem_univ i))

end Trajectories.BrakeN
