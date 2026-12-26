/-
spec/limits-and-durations.md, section 2 and proof obligation 2: the duration of the fastest recovery from every
state, by cases, when the velocity range is wide enough.

`Wide` says that the velocity range is at least the speed change of a ramp from the larger acceleration limit
to zero. Then `recoveryTime` is the least duration of a recovery from any state (`recoveryTime_isLeast`): it is
`0` within the limits, and otherwise the duration of one of the profiles below.
-/
import Trajectories.Recovery

namespace Trajectories.Recovery

open MeasureTheory intervalIntegral Set
open PositionJerk1D (velocity continuousOn_of_jerk)
open PositionJerkState1D (vel)

variable {L : Limits} {v0 a0 T : ℝ} {a : ℝ → ℝ}

/-- Clear the denominators, then compare polynomials. -/
local macro "field_ring" : tactic => `(tactic| first | (field_simp; done) | (field_simp; ring))

private lemma cancel_lt {j x y : ℝ} (hj : 0 < j) (h : 2 * j * x < 2 * j * y) : x < y :=
  lt_of_mul_lt_mul_left h (by linarith)

private lemma two_q (L : Limits) : 2 * L.j * (L.aMin ^ 2 / (2 * L.j)) = L.aMin ^ 2 :=
  mul_div_cancel₀ _ (mul_pos two_pos L.j_pos).ne'

/-! ### The acceleration that falls at full jerk and then holds `aMin` -/

/-- The acceleration that falls from `a0` at full jerk and then holds `aMin`. -/
def fall (L : Limits) (a0 t : ℝ) : ℝ := max (a0 - L.j * t) L.aMin

theorem fall_jerk (L : Limits) (a0 T : ℝ) : Jerk L.j T (fall L a0) := fun s _ t _ => by
  show |max (a0 - L.j * t) L.aMin - max (a0 - L.j * s) L.aMin| ≤ L.j * |t - s|
  refine (abs_max_sub_max_le_abs _ _ _).trans_eq ?_
  rw [show a0 - L.j * t - (a0 - L.j * s) = -(L.j * (t - s)) by ring, abs_neg, abs_mul,
    abs_of_pos L.j_pos]

private lemma fall_cont (L : Limits) (a0 : ℝ) : Continuous (fall L a0) := by
  show Continuous fun t : ℝ => max (a0 - L.j * t) L.aMin
  fun_prop

/-- The change of velocity under `fall`. -/
private lemma integral_fall (L : Limits) (a0 t : ℝ) (ht : 0 ≤ t) (h0 : L.aMin ≤ a0) :
    (∫ s in (0)..t, fall L a0 s) =
      if t ≤ (a0 - L.aMin) / L.j then a0 * t - L.j * t ^ 2 / 2
      else a0 * ((a0 - L.aMin) / L.j) - L.j * ((a0 - L.aMin) / L.j) ^ 2 / 2 +
        L.aMin * (t - (a0 - L.aMin) / L.j) := by
  have hj := L.j_pos
  have t10 : 0 ≤ (a0 - L.aMin) / L.j := div_nonneg (sub_nonneg.mpr h0) hj.le
  have jt1 : L.j * ((a0 - L.aMin) / L.j) = a0 - L.aMin := mul_div_cancel₀ _ hj.ne'
  have line (s : ℝ) (s0 : 0 ≤ s) (sc : s ≤ (a0 - L.aMin) / L.j) :
      (∫ x in (0)..s, fall L a0 x) = a0 * s - L.j * s ^ 2 / 2 := by
    rw [integral_congr (g := fun x : ℝ => a0 - L.j * x) fun x hx => ?_,
      intervalIntegral.integral_sub intervalIntegrable_const
        ((by fun_prop : Continuous fun x : ℝ => L.j * x).intervalIntegrable _ _),
      intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_id, smul_eq_mul]
    · ring
    rw [uIcc_of_le s0] at hx
    have := mul_le_mul_of_nonneg_left (hx.2.trans sc) hj.le
    exact max_eq_left (by linarith)
  split_ifs with h
  · exact line t ht h
  have cont := fall_cont L a0
  rw [← integral_add_adjacent_intervals (cont.intervalIntegrable 0 ((a0 - L.aMin) / L.j))
    (cont.intervalIntegrable ((a0 - L.aMin) / L.j) t), line _ t10 le_rfl,
    integral_congr (g := fun _ => L.aMin) fun x hx => ?_, intervalIntegral.integral_const,
    smul_eq_mul]
  · ring
  rw [uIcc_of_le (not_le.mp h).le] at hx
  have := mul_le_mul_of_nonneg_left hx.1 hj.le
  exact max_eq_right (by linarith)

/-- The speed that `fall` sheds in the time `σ` after the acceleration has passed zero. -/
noncomputable def shed (L : Limits) (σ : ℝ) : ℝ :=
  if L.j * σ ≤ -L.aMin then L.j * σ ^ 2 / 2 else -L.aMin * σ - L.aMin ^ 2 / (2 * L.j)

private lemma shed_zero (L : Limits) : shed L 0 = 0 := by
  have c : L.j * 0 ≤ -L.aMin := by rw [mul_zero]; exact (neg_pos.mpr L.aMin_neg).le
  rw [shed, ite_eq_left c]
  norm_num

private lemma shed_lt (L : Limits) {σ σ' : ℝ} (h0 : 0 ≤ σ) (h : σ < σ') : shed L σ < shed L σ' := by
  have hj := L.j_pos
  have hN : 0 < -L.aMin := neg_pos.mpr L.aMin_neg
  have q := two_q L
  have js : L.j * σ < L.j * σ' := mul_lt_mul_of_pos_left h hj
  have j0 : 0 ≤ L.j * σ := mul_nonneg hj.le h0
  by_cases c : L.j * σ ≤ -L.aMin <;> by_cases c' : L.j * σ' ≤ -L.aMin
  · rw [shed, shed, ite_eq_left c, ite_eq_left c']
    have d : 0 < (σ' - σ) * (σ' + σ) := mul_pos (sub_pos.mpr h) (by linarith)
    have := mul_pos hj d
    nlinarith
  · rw [shed, shed, ite_eq_left c, ite_eq_right c']
    refine cancel_lt hj ?_
    have s1 := mul_nonneg (sub_nonneg.mpr c) (show 0 ≤ -L.aMin + L.j * σ by linarith)
    have s2 := mul_pos hN (sub_pos.mpr (not_le.mp c'))
    nlinarith
  · exact absurd (js.le.trans c') c
  · rw [shed, shed, ite_eq_right c, ite_eq_right c']
    have := mul_lt_mul_of_pos_left h hN
    linarith

private lemma shed_nonneg (L : Limits) {σ : ℝ} (h0 : 0 ≤ σ) : 0 ≤ shed L σ := by
  rcases h0.eq_or_lt with e | p
  · rw [← e, shed_zero]
  · have lt := shed_lt L le_rfl p
    rw [shed_zero] at lt
    exact lt.le

private lemma shed_le (L : Limits) {σ σ' : ℝ} (h0 : 0 ≤ σ) (h : σ ≤ σ') : shed L σ ≤ shed L σ' := by
  rcases h.eq_or_lt with e | p
  · rw [e]
  · exact (shed_lt L h0 p).le

/-- The time, after the acceleration has passed zero, in which `fall` sheds the speed `Δ`: a square root if
`aMin` is not reached, else a hold at `aMin`. -/
noncomputable def shedTime (L : Limits) (Δ : ℝ) : ℝ :=
  if 2 * L.j * Δ ≤ L.aMin ^ 2 then Real.sqrt (2 * Δ / L.j) else Δ / -L.aMin + -L.aMin / (2 * L.j)

private lemma shed_shedTime (L : Limits) {Δ : ℝ} (hΔ : 0 < Δ) :
    0 < shedTime L Δ ∧ shed L (shedTime L Δ) = Δ := by
  have hj := L.j_pos
  have hN : 0 < -L.aMin := neg_pos.mpr L.aMin_neg
  have q := two_q L
  by_cases small : 2 * L.j * Δ ≤ L.aMin ^ 2
  · rw [shedTime, ite_eq_left small]
    have pos : 0 < 2 * Δ / L.j := div_pos (by linarith) hj
    have e : L.j * Real.sqrt (2 * Δ / L.j) ^ 2 = 2 * Δ := by
      rw [Real.sq_sqrt pos.le, mul_div_cancel₀ _ hj.ne']
    have τ0 : 0 < Real.sqrt (2 * Δ / L.j) := Real.sqrt_pos.mpr pos
    have c : L.j * Real.sqrt (2 * Δ / L.j) ≤ -L.aMin := by
      by_contra n
      have big := mul_lt_mul'' (not_le.mp n) (not_le.mp n) hN.le hN.le
      have e2 : L.j * Real.sqrt (2 * Δ / L.j) * (L.j * Real.sqrt (2 * Δ / L.j)) = L.j * (2 * Δ) := by
        linear_combination L.j * e
      nlinarith
    refine ⟨τ0, ?_⟩
    rw [shed, ite_eq_left c]
    linarith
  · rw [shedTime, ite_eq_right small]
    have h1 : -L.aMin * (Δ / -L.aMin + -L.aMin / (2 * L.j)) = Δ + L.aMin ^ 2 / (2 * L.j) := by
      rw [mul_add, mul_div_cancel₀ _ hN.ne', ← mul_div_assoc, neg_mul_neg, ← pow_two]
    have c : ¬ L.j * (Δ / -L.aMin + -L.aMin / (2 * L.j)) ≤ -L.aMin := by
      intro n
      have m := mul_le_mul_of_nonneg_left n hN.le
      have h2 : L.j * (-L.aMin * (Δ / -L.aMin + -L.aMin / (2 * L.j))) =
          L.j * (Δ + L.aMin ^ 2 / (2 * L.j)) := by rw [h1]
      nlinarith
    refine ⟨add_pos (div_pos hΔ hN) (div_pos hN (by linarith)), ?_⟩
    rw [shed, ite_eq_right c]
    linarith

/-- The speed shed up to the start, when the start lies after the time at which the falling line passes zero. -/
private lemma shed_start (L : Limits) (h : L.aMin ≤ a0) :
    shed L (-(a0 / L.j)) = a0 ^ 2 / (2 * L.j) := by
  have hj := L.j_pos
  have e : L.j * -(a0 / L.j) = -a0 := by rw [mul_neg, mul_div_cancel₀ _ hj.ne']
  have c : L.j * -(a0 / L.j) ≤ -L.aMin := by rw [e]; linarith
  rw [shed, ite_eq_left c]
  field_ring

/-- The velocity under `fall`, the time `σ` after its falling line passes acceleration zero. With `a0 < 0` the
line passes zero before the start, and with `σ < 0` the time is before the passage. -/
private lemma vel_fall (ha : L.aMin ≤ a0) {σ : ℝ} (ht : 0 ≤ a0 / L.j + σ) :
    vel v0 (fall L a0) (a0 / L.j + σ) = v0 + a0 ^ 2 / (2 * L.j) - shed L σ := by
  have hj := L.j_pos
  have e : (a0 / L.j + σ) * L.j = a0 + L.j * σ := by
    rw [add_mul, div_mul_cancel₀ _ hj.ne', mul_comm]
  have c : a0 / L.j + σ ≤ (a0 - L.aMin) / L.j ↔ L.j * σ ≤ -L.aMin := by
    rw [le_div_iff₀ hj, e]
    constructor <;> intro h <;> linarith
  rw [vel, velocity, integral_fall L a0 _ ht ha, shed]
  by_cases h : L.j * σ ≤ -L.aMin
  · rw [ite_eq_left h, ite_eq_left (c.mpr h)]
    field_ring
  · rw [ite_eq_right h, ite_eq_right (mt c.mp h)]
    field_ring

/-- No recovery from `a0 ≥ aMin` brings the velocity down faster than `fall`. -/
theorem Recovers.fall_le (r : Recovers L v0 a0 T a) (ha : L.aMin ≤ a0) :
    (∀ t ∈ Icc 0 T, fall L a0 t ≤ a t) ∧ vel v0 (fall L a0) T ≤ vel v0 a T := by
  have hj := L.j_pos
  have low (t) (ht : t ∈ Icc 0 T) : fall L a0 t ≤ a t := by
    show max (a0 - L.j * t) L.aMin ≤ a t
    refine max_le ?_ ?_
    · have := r.jerk 0 ⟨le_rfl, r.time_nonneg⟩ t ht
      rw [r.acc_start, sub_zero, abs_of_nonneg ht.1, abs_le] at this
      linarith [this.1]
    · refine le_trans (le_min le_rfl ?_) (r.acc_bound t ht).1
      linarith [mul_nonneg hj.le ht.1]
  refine ⟨low, ?_⟩
  have i : (∫ t in (0)..T, fall L a0 t) ≤ ∫ t in (0)..T, a t :=
    integral_mono_on r.time_nonneg
      ((fall_cont L a0).intervalIntegrable _ _)
      ((continuousOn_of_jerk hj.le r.jerk).intervalIntegrable_of_Icc r.time_nonneg) low
  unfold vel velocity
  linarith

/-! ### The velocity, or the settled speed, above `vMax` -/

/-- The duration of the fastest recovery when the velocity or the settled speed is above `vMax` and the
acceleration is not below `aMin`: the falling line passes acceleration zero at `a0 / j` (before the start when
`a0 < 0`), and from there `shedTime` sheds the excess of the speed at that passage. -/
noncomputable def recoveryAbove (L : Limits) (v0 a0 : ℝ) : ℝ :=
  a0 / L.j + shedTime L (v0 + a0 ^ 2 / (2 * L.j) - L.vMax)

/-- **The fastest recovery above `vMax`, written out.** With `a0 ≥ aMin` and the velocity or the settled speed
above `vMax`, the acceleration `fall` is a recovery of duration `recoveryAbove`, it ends at the velocity `vMax`,
and no recovery is shorter. `wide` says that the state at its end keeps the lower velocity limit. -/
theorem recovery_above (ha : L.aMin ≤ a0) (hw : L.vMax < max v0 (settled L v0 a0))
    (wide : L.vMin ≤ L.vMax -
      min (L.j * shedTime L (v0 + a0 ^ 2 / (2 * L.j) - L.vMax)) (-L.aMin) ^ 2 / (2 * L.j)) :
    IsLeast (recoveryTimes L v0 a0) (recoveryAbove L v0 a0) ∧
      Recovers L v0 a0 (recoveryAbove L v0 a0) (fall L a0) ∧
      vel v0 (fall L a0) (recoveryAbove L v0 a0) = L.vMax := by
  have hj := L.j_pos
  have hn := L.aMin_neg
  have hN : 0 < -L.aMin := neg_pos.mpr hn
  have q2 : 0 ≤ a0 ^ 2 / (2 * L.j) := div_nonneg (sq_nonneg _) (by linarith)
  have sp (p : 0 ≤ a0) : settled L v0 a0 = v0 + a0 ^ 2 / (2 * L.j) := by
    rw [settled, abs_of_nonneg p]; ring
  -- with `a0 ≤ 0` the velocity itself is above `vMax`
  have above (n : a0 ≤ 0) : L.vMax < v0 := by
    have s : settled L v0 a0 = v0 - a0 ^ 2 / (2 * L.j) := by rw [settled, abs_of_nonpos n]; ring
    rw [s] at hw
    have := max_le (le_refl v0) (show v0 - a0 ^ 2 / (2 * L.j) ≤ v0 by linarith)
    linarith
  have hΔ : 0 < v0 + a0 ^ 2 / (2 * L.j) - L.vMax := by
    rcases le_total 0 a0 with p | n
    · rw [sp p] at hw
      have := max_le (show v0 ≤ v0 + a0 ^ 2 / (2 * L.j) by linarith) le_rfl
      linarith
    · linarith [above n]
  obtain ⟨τ0, sτ⟩ := shed_shedTime L hΔ
  have hT : recoveryAbove L v0 a0 = a0 / L.j + shedTime L (v0 + a0 ^ 2 / (2 * L.j) - L.vMax) := rfl
  rw [hT]
  generalize shedTime L (v0 + a0 ^ 2 / (2 * L.j) - L.vMax) = τ at wide τ0 sτ ⊢
  -- the recovery ends after its start
  have start : 0 ≤ a0 / L.j + τ := by
    rcases le_total 0 a0 with p | n
    · exact add_nonneg (div_nonneg p hj.le) τ0.le
    · by_contra! neg
      have le := shed_le L τ0.le (show τ ≤ -(a0 / L.j) by linarith)
      rw [sτ, shed_start L ha] at le
      linarith [above n]
  have vend : vel v0 (fall L a0) (a0 / L.j + τ) = L.vMax := by
    rw [vel_fall ha start, sτ]
    ring
  have recov : Recovers L v0 a0 (a0 / L.j + τ) (fall L a0) := by
    refine ⟨start, ?_, fall_jerk L a0 _, fun t _ => ⟨?_, ?_⟩, fun t ht => ?_, ?_⟩
    · show max (a0 - L.j * 0) L.aMin = a0
      rw [mul_zero, sub_zero]
      exact max_eq_left ha
    · show min L.aMin (a0 + L.j * t) ≤ max (a0 - L.j * t) L.aMin
      exact (min_le_left _ _).trans (le_max_right _ _)
    · show max (a0 - L.j * t) L.aMin ≤ max L.aMax (a0 - L.j * t)
      exact max_le (le_max_right _ _) (hn.le.trans (L.aMax_pos.le.trans (le_max_left _ _)))
    · obtain ⟨σ, rfl⟩ : ∃ σ, t = a0 / L.j + σ := ⟨t - a0 / L.j, by ring⟩
      have στ : σ ≤ τ := by linarith [ht.2]
      rw [vel_fall ha ht.1]
      rcases le_total 0 a0 with p | n
      · have m0 : max (-a0) 0 = 0 := max_eq_right (neg_nonpos.mpr p)
        have m1 : max a0 0 = a0 := max_eq_left p
        have z : v0 - (0 : ℝ) ^ 2 / (2 * L.j) = v0 := by norm_num
        rw [m0, m1, z]
        rcases le_total 0 σ with s | s
        · have up := shed_le L s στ
          rw [sτ] at up
          have low := shed_nonneg L s
          exact ⟨(min_le_left _ _).trans (by linarith [L.vMin_neg, L.vMax_pos]),
            le_max_of_le_right (by linarith)⟩
        · have s2 : L.j * σ ≤ 0 := by nlinarith
          have c : L.j * σ ≤ -L.aMin := s2.trans hN.le
          have s1 : 0 ≤ a0 + L.j * σ := by
            have := mul_nonneg hj.le ht.1
            rwa [mul_add, mul_div_cancel₀ _ hj.ne'] at this
          have e : shed L σ = L.j * σ ^ 2 / 2 := by rw [shed, ite_eq_left c]
          have b : L.j * σ ^ 2 / 2 ≤ a0 ^ 2 / (2 * L.j) := by
            rw [le_div_iff₀ (by linarith)]
            nlinarith [mul_nonneg s1 (sub_nonneg.mpr (s2.trans p))]
          have n0 : 0 ≤ L.j * σ ^ 2 / 2 := div_nonneg (mul_nonneg hj.le (sq_nonneg σ)) (by norm_num)
          rw [e]
          exact ⟨(min_le_right _ _).trans (by linarith), le_max_of_le_right (by linarith)⟩
      · have m0 : max (-a0) 0 = -a0 := max_eq_left (neg_nonneg.mpr n)
        have m1 : max a0 0 = 0 := max_eq_right n
        have z : v0 + (0 : ℝ) ^ 2 / (2 * L.j) = v0 := by norm_num
        rw [m0, m1, z]
        have d0 : a0 / L.j ≤ 0 := by rw [div_le_iff₀ hj]; linarith
        have σ0 : -(a0 / L.j) ≤ σ := by linarith [ht.1]
        have up := shed_le L (show 0 ≤ σ by linarith) στ
        rw [sτ] at up
        have low := shed_le L (show 0 ≤ -(a0 / L.j) by linarith) σ0
        rw [shed_start L ha] at low
        exact ⟨(min_le_left _ _).trans (by linarith [L.vMin_neg, L.vMax_pos]),
          le_max_of_le_right (by linarith)⟩
    · rw [vend]
      have fe : fall L a0 (a0 / L.j + τ) = -min (L.j * τ) (-L.aMin) := by
        show max (a0 - L.j * (a0 / L.j + τ)) L.aMin = -min (L.j * τ) (-L.aMin)
        rw [← max_neg_neg, neg_neg, mul_add, mul_div_cancel₀ _ hj.ne']
        congr 1
        ring
      have m_nonneg : 0 ≤ min (L.j * τ) (-L.aMin) := le_min (mul_nonneg hj.le τ0.le) hN.le
      have m_le : min (L.j * τ) (-L.aMin) ≤ -L.aMin := min_le_right _ _
      rw [fe]
      have s : settled L L.vMax (-min (L.j * τ) (-L.aMin)) =
          L.vMax - min (L.j * τ) (-L.aMin) ^ 2 / (2 * L.j) := by
        rw [settled, abs_neg, abs_of_nonneg m_nonneg]
        ring
      refine ⟨⟨by linarith, by linarith [L.aMax_pos]⟩, ⟨L.vMin_neg.le.trans L.vMax_pos.le, le_rfl⟩, ?_⟩
      rw [s]
      exact ⟨wide, sub_le_self _ (div_nonneg (sq_nonneg _) (by linarith))⟩
  refine ⟨⟨⟨_, recov⟩, fun T' hT' => ?_⟩, recov, vend⟩
  obtain ⟨b, r⟩ := hT'
  by_contra! early
  obtain ⟨σ, rfl⟩ : ∃ σ, T' = a0 / L.j + σ := ⟨T' - a0 / L.j, by ring⟩
  have σ0 : 0 ≤ σ := by
    rcases lt_or_ge 0 a0 with p | n
    · have := recovery_ge (L := L) (v0 := v0) p (by rw [sp p.le]; linarith) ⟨b, r⟩
      linarith
    · have d0 : a0 / L.j ≤ 0 := by rw [div_le_iff₀ hj]; linarith
      linarith [r.time_nonneg]
  have low := (r.fall_le ha).2
  rw [vel_fall ha r.time_nonneg] at low
  have lt := shed_lt L σ0 (show σ < τ by linarith)
  rw [sτ] at lt
  linarith [r.ends.2.1.2]

private lemma mirror_twice (L : Limits) : L.mirror.mirror = L := by
  rcases L with ⟨⟨_, _, _, _, _⟩, _, _, _, _, _⟩
  simp [Limits.mirror, Bounds.mirror]

/-- Negating a recovery: the recovery times under the mirrored limits are the same. -/
theorem recoveryTimes_mirror (L : Limits) (v0 a0 : ℝ) :
    recoveryTimes L.mirror (-v0) (-a0) = recoveryTimes L v0 a0 := by
  ext T
  constructor
  · rintro ⟨a, r⟩
    have m := r.mirror
    simp only [mirror_twice, neg_neg] at m
    exact ⟨_, m⟩
  · rintro ⟨a, r⟩
    exact ⟨_, r.mirror⟩

/-- **The fastest recovery below `vMin`, written out:** the mirror of `recovery_above`, with the acceleration
rising at full jerk to `aMax`. `wide` is the condition of `recovery_above` for the mirrored limits and state. -/
theorem recovery_below (ha : a0 ≤ L.aMax) (hw : min v0 (settled L v0 a0) < L.vMin)
    (wide : L.mirror.vMin ≤ L.mirror.vMax -
      min (L.mirror.j * shedTime L.mirror (-v0 + (-a0) ^ 2 / (2 * L.mirror.j) - L.mirror.vMax))
        (-L.mirror.aMin) ^ 2 / (2 * L.mirror.j)) :
    IsLeast (recoveryTimes L v0 a0) (recoveryAbove L.mirror (-v0) (-a0)) := by
  rw [← recoveryTimes_mirror]
  refine (recovery_above (L := L.mirror) (neg_le_neg ha) ?_ wide).1
  rw [settled_mirror, max_neg_neg]
  exact neg_lt_neg hw

/-! ### Only the acceleration above its limit -/

/-- **Only the acceleration is outside:** with `a0 > aMax`, a settled speed that is not above `vMax` and a
velocity that stays above `vMin`, the fastest recovery lets the acceleration fall at full jerk to `aMax` and
takes `(a0 - aMax) / j`. -/
theorem recovery_accel (h : L.aMax < a0) (hs : settled L v0 a0 ≤ L.vMax)
    (hv : L.vMin ≤ v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j)) :
    IsLeast (recoveryTimes L v0 a0) ((a0 - L.aMax) / L.j) := by
  have hj := L.j_pos
  have hp := L.aMax_pos
  have a0p : 0 < a0 := hp.trans h
  have R0 : 0 ≤ (a0 - L.aMax) / L.j := div_nonneg (by linarith) hj.le
  have jR : L.j * ((a0 - L.aMax) / L.j) = a0 - L.aMax := mul_div_cancel₀ _ hj.ne'
  have se : settled L v0 a0 = v0 + a0 ^ 2 / (2 * L.j) := by
    rw [settled, abs_of_pos a0p, pow_two]
  -- the velocity under the falling acceleration, and its bounds
  have val (t : ℝ) : vel v0 (fun s => a0 + -L.j * s) t = v0 + a0 * t + -L.j * t ^ 2 / 2 :=
    vel_linear v0 a0 (-L.j) t
  have bounds (t : ℝ) (t0 : 0 ≤ t) (tR : t ≤ (a0 - L.aMax) / L.j) :
      v0 ≤ v0 + a0 * t + -L.j * t ^ 2 / 2 ∧
        v0 + a0 * t + -L.j * t ^ 2 / 2 ≤ v0 + a0 ^ 2 / (2 * L.j) := by
    have jt : L.j * t ≤ a0 - L.aMax := by
      have := mul_le_mul_of_nonneg_left tR hj.le
      linarith
    have p1 := mul_nonneg t0 (show 0 ≤ a0 - L.j * t by linarith)
    have p2 := mul_nonneg hj.le (sq_nonneg t)
    refine ⟨by nlinarith, ?_⟩
    have top : a0 * t + -L.j * t ^ 2 / 2 ≤ a0 ^ 2 / (2 * L.j) := by
      rw [le_div_iff₀ (by linarith)]
      nlinarith [sq_nonneg (a0 - L.j * t)]
    linarith
  constructor
  · refine ⟨fun s => a0 + -L.j * s, R0, by simp, fun s _ t _ => ?_, fun t ht => ⟨?_, ?_⟩,
      fun t ht => ?_, ?_⟩
    · show |a0 + -L.j * t - (a0 + -L.j * s)| ≤ L.j * |t - s|
      rw [show a0 + -L.j * t - (a0 + -L.j * s) = -(L.j * (t - s)) by ring, abs_neg, abs_mul,
        abs_of_pos hj]
    · show min L.aMin (a0 + L.j * t) ≤ a0 + -L.j * t
      have := mul_le_mul_of_nonneg_left ht.2 hj.le
      exact (min_le_left _ _).trans (by linarith [L.aMin_neg])
    · show a0 + -L.j * t ≤ max L.aMax (a0 - L.j * t)
      exact le_max_of_le_right (by linarith)
    · rw [val t]
      obtain ⟨b1, b2⟩ := bounds t ht.1 ht.2
      have m1 : max a0 0 = a0 := max_eq_left a0p.le
      rw [m1]
      exact ⟨(min_le_right _ _).trans ((sub_le_self _ (div_nonneg (sq_nonneg _) (by linarith))).trans b1),
        b2.trans (le_max_right _ _)⟩
    · have ae : a0 + -L.j * ((a0 - L.aMax) / L.j) = L.aMax := by
        rw [neg_mul, jR]
        ring
      have ve : vel v0 (fun s => a0 + -L.j * s) ((a0 - L.aMax) / L.j) =
          v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j) := by
        rw [val]
        field_ring
      show Within L (vel v0 (fun s => a0 + -L.j * s) ((a0 - L.aMax) / L.j))
        (a0 + -L.j * ((a0 - L.aMax) / L.j))
      rw [ae, ve]
      have sm : settled L (v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j)) L.aMax = settled L v0 a0 := by
        rw [se, settled, abs_of_pos hp]
        ring
      have up : v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j) ≤ settled L v0 a0 := by
        rw [← sm, settled, abs_of_pos hp]
        have : 0 ≤ L.aMax * L.aMax / (2 * L.j) := div_nonneg (mul_nonneg hp.le hp.le) (by linarith)
        linarith
      refine ⟨⟨by linarith [L.aMin_neg], le_rfl⟩, ⟨hv, up.trans hs⟩, ?_⟩
      rw [sm]
      exact ⟨hv.trans up, hs⟩
  · rintro T ⟨b, r⟩
    have := r.jerk 0 ⟨le_rfl, r.time_nonneg⟩ T ⟨r.time_nonneg, le_rfl⟩
    rw [r.acc_start, sub_zero, abs_of_nonneg r.time_nonneg, abs_le] at this
    rw [div_le_iff₀ hj, mul_comm]
    linarith [r.ends.1.2, this.1]

/-- **Only the acceleration is below its limit:** with `a0 < aMin`, a settled speed that is not below `vMin` and a
velocity that stays below `vMax`, the fastest recovery lets the acceleration rise at full jerk to `aMin` and takes
`(aMin - a0) / j`. The mirror of `recovery_accel`. -/
theorem recovery_accel_neg (h : a0 < L.aMin) (hs : L.vMin ≤ settled L v0 a0)
    (hv : v0 - (a0 ^ 2 - L.aMin ^ 2) / (2 * L.j) ≤ L.vMax) :
    IsLeast (recoveryTimes L v0 a0) ((L.aMin - a0) / L.j) := by
  have e : (-a0 - L.mirror.aMax) / L.mirror.j = (L.aMin - a0) / L.j := by
    show (-a0 - -L.aMin) / L.j = (L.aMin - a0) / L.j
    ring
  rw [← recoveryTimes_mirror, ← e]
  refine recovery_accel (neg_lt_neg h) ?_ ?_
  · rw [settled_mirror]
    exact neg_le_neg hs
  · show -L.vMax ≤ -v0 + ((-a0) ^ 2 - (-L.aMin) ^ 2) / (2 * L.j)
    rw [neg_sq, neg_sq]
    linarith

/-! ### Braking harder than the limit allows -/

/-- The acceleration that rises at full jerk to `aMin` and then holds it. -/
def rise (L : Limits) (a0 t : ℝ) : ℝ := min (a0 + L.j * t) L.aMin

theorem rise_jerk (L : Limits) (a0 T : ℝ) : Jerk L.j T (rise L a0) := fun s _ t _ => by
  show |min (a0 + L.j * t) L.aMin - min (a0 + L.j * s) L.aMin| ≤ L.j * |t - s|
  have b := abs_min_sub_min_le_max (a0 + L.j * t) L.aMin (a0 + L.j * s) L.aMin
  rw [sub_self, abs_zero, max_eq_left (abs_nonneg _),
    show a0 + L.j * t - (a0 + L.j * s) = L.j * (t - s) by ring, abs_mul, abs_of_pos L.j_pos] at b
  exact b

private lemma rise_cont (L : Limits) (a0 : ℝ) : Continuous (rise L a0) := by
  show Continuous fun t : ℝ => min (a0 + L.j * t) L.aMin
  fun_prop

/-- The change of velocity under `rise`. -/
private lemma integral_rise (L : Limits) (a0 t : ℝ) (ht : 0 ≤ t) (h0 : a0 ≤ L.aMin) :
    (∫ s in (0)..t, rise L a0 s) =
      if t ≤ (L.aMin - a0) / L.j then a0 * t + L.j * t ^ 2 / 2
      else a0 * ((L.aMin - a0) / L.j) + L.j * ((L.aMin - a0) / L.j) ^ 2 / 2 +
        L.aMin * (t - (L.aMin - a0) / L.j) := by
  have hj := L.j_pos
  have t10 : 0 ≤ (L.aMin - a0) / L.j := div_nonneg (sub_nonneg.mpr h0) hj.le
  have jt1 : L.j * ((L.aMin - a0) / L.j) = L.aMin - a0 := mul_div_cancel₀ _ hj.ne'
  have line (s : ℝ) (s0 : 0 ≤ s) (sc : s ≤ (L.aMin - a0) / L.j) :
      (∫ x in (0)..s, rise L a0 x) = a0 * s + L.j * s ^ 2 / 2 := by
    rw [integral_congr (g := fun x : ℝ => a0 + L.j * x) fun x hx => ?_,
      intervalIntegral.integral_add intervalIntegrable_const
        ((by fun_prop : Continuous fun x : ℝ => L.j * x).intervalIntegrable _ _),
      intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_id, smul_eq_mul]
    · ring
    rw [uIcc_of_le s0] at hx
    have := mul_le_mul_of_nonneg_left (hx.2.trans sc) hj.le
    exact min_eq_left (by linarith)
  split_ifs with h
  · exact line t ht h
  have cont := rise_cont L a0
  rw [← integral_add_adjacent_intervals (cont.intervalIntegrable 0 ((L.aMin - a0) / L.j))
    (cont.intervalIntegrable ((L.aMin - a0) / L.j) t), line _ t10 le_rfl,
    integral_congr (g := fun _ => L.aMin) fun x hx => ?_, intervalIntegral.integral_const,
    smul_eq_mul]
  · ring
  rw [uIcc_of_le (not_le.mp h).le] at hx
  have := mul_le_mul_of_nonneg_left hx.1 hj.le
  exact min_eq_right (by linarith)

/-- The velocity under `rise` while the acceleration rises: it depends on the acceleration reached. -/
private lemma vel_rise_early (h0 : a0 ≤ L.aMin) {t : ℝ} (t0 : 0 ≤ t) (ht : t ≤ (L.aMin - a0) / L.j) :
    vel v0 (rise L a0) t = v0 + ((a0 + L.j * t) ^ 2 - a0 ^ 2) / (2 * L.j) := by
  have hj := L.j_pos
  rw [vel, velocity, integral_rise L a0 t t0 h0, ite_eq_left ht]
  field_ring

/-- The velocity under `rise`, the time `σ` after the acceleration has reached `aMin`. -/
private lemma vel_rise_late (h0 : a0 ≤ L.aMin) {σ : ℝ} (hσ : 0 ≤ σ) :
    vel v0 (rise L a0) ((L.aMin - a0) / L.j + σ) =
      v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) + L.aMin * σ := by
  have hj := L.j_pos
  have t10 : 0 ≤ (L.aMin - a0) / L.j := div_nonneg (sub_nonneg.mpr h0) hj.le
  rw [vel, velocity, integral_rise L a0 _ (add_nonneg t10 hσ) h0]
  split_ifs with c
  · obtain rfl : σ = 0 := by linarith
    field_ring
  · field_ring

/-- The duration of the fastest recovery when the acceleration is at or below `aMin` and the velocity is still
above `vMax` when the acceleration has risen to `aMin`: the rise, then a hold at `aMin`. -/
noncomputable def recoverySteep (L : Limits) (v0 a0 : ℝ) : ℝ :=
  (L.aMin - a0) / L.j + (v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) - L.vMax) / -L.aMin

/-- **The fastest recovery of an axis that brakes harder than `aMin`, written out.** With `a0 ≤ aMin` and a
velocity that is still at least `vMax` when the acceleration has risen to `aMin`, the acceleration `rise` is a
recovery of duration `recoverySteep`, it ends at the velocity `vMax`, and no recovery is shorter. `wide` says that
the state at its end keeps the lower velocity limit. -/
theorem recovery_steep (ha : a0 ≤ L.aMin)
    (hv : L.vMax ≤ v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j))
    (wide : L.vMin ≤ L.vMax - L.aMin ^ 2 / (2 * L.j)) :
    IsLeast (recoveryTimes L v0 a0) (recoverySteep L v0 a0) ∧
      Recovers L v0 a0 (recoverySteep L v0 a0) (rise L a0) ∧
      vel v0 (rise L a0) (recoverySteep L v0 a0) = L.vMax := by
  have hj := L.j_pos
  have hn := L.aMin_neg
  have hN : 0 < -L.aMin := neg_pos.mpr hn
  have j2 : 0 < 2 * L.j := by linarith
  have t10 : 0 ≤ (L.aMin - a0) / L.j := div_nonneg (sub_nonneg.mpr ha) hj.le
  have jt1 : L.j * ((L.aMin - a0) / L.j) = L.aMin - a0 := mul_div_cancel₀ _ hj.ne'
  -- the hold at `aMin`
  obtain ⟨τ, hτ⟩ : ∃ τ, τ = (v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) - L.vMax) / -L.aMin := ⟨_, rfl⟩
  have τ0 : 0 ≤ τ := by
    rw [hτ]
    exact div_nonneg (sub_nonneg.mpr hv) hN.le
  have eτ : -L.aMin * τ = v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) - L.vMax := by
    rw [hτ]
    exact mul_div_cancel₀ _ hN.ne'
  have hT : recoverySteep L v0 a0 = (L.aMin - a0) / L.j + τ := by
    rw [hτ]
    rfl
  rw [hT]
  -- squares of accelerations between `a0` and `aMin`
  have sq_le {u : ℝ} (au : a0 ≤ u) (uA : u ≤ L.aMin) : L.aMin ^ 2 ≤ u ^ 2 ∧ u ^ 2 ≤ a0 ^ 2 := by
    have p1 := mul_nonneg_of_nonpos_of_nonpos (sub_nonpos.mpr uA) (show u + L.aMin ≤ 0 by linarith)
    have p2 := mul_nonneg_of_nonpos_of_nonpos (sub_nonpos.mpr au) (show a0 + u ≤ 0 by linarith)
    constructor <;> nlinarith
  have down : (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) ≤ 0 :=
    div_nonpos_of_nonpos_of_nonneg (by linarith [(sq_le ha le_rfl).2]) j2.le
  have vend : vel v0 (rise L a0) ((L.aMin - a0) / L.j + τ) = L.vMax := by
    rw [vel_rise_late ha τ0]
    linarith
  -- between the start and the end the velocity only falls, from `v0` to `vMax`
  have mid (t : ℝ) (ht : t ∈ Icc 0 ((L.aMin - a0) / L.j + τ)) :
      L.vMax ≤ vel v0 (rise L a0) t ∧ vel v0 (rise L a0) t ≤ v0 := by
    rcases le_total t ((L.aMin - a0) / L.j) with early | late
    · have jt := mul_le_mul_of_nonneg_left early hj.le
      have j0 := mul_nonneg hj.le ht.1
      obtain ⟨s1, s2⟩ := sq_le (u := a0 + L.j * t) (by linarith) (by linarith)
      rw [vel_rise_early ha ht.1 early]
      have b1 : (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) ≤ ((a0 + L.j * t) ^ 2 - a0 ^ 2) / (2 * L.j) :=
        div_le_div_of_nonneg_right (by linarith) j2.le
      have b2 : ((a0 + L.j * t) ^ 2 - a0 ^ 2) / (2 * L.j) ≤ 0 :=
        div_nonpos_of_nonpos_of_nonneg (by linarith) j2.le
      exact ⟨by linarith, by linarith⟩
    · obtain ⟨σ, rfl⟩ : ∃ σ, t = (L.aMin - a0) / L.j + σ := ⟨t - (L.aMin - a0) / L.j, by ring⟩
      have σ0 : 0 ≤ σ := by linarith
      have στ : σ ≤ τ := by linarith [ht.2]
      rw [vel_rise_late ha σ0]
      have p1 := mul_nonneg hN.le σ0
      have p2 := mul_nonneg hN.le (sub_nonneg.mpr στ)
      exact ⟨by nlinarith, by nlinarith⟩
  have recov : Recovers L v0 a0 ((L.aMin - a0) / L.j + τ) (rise L a0) := by
    refine ⟨add_nonneg t10 τ0, ?_, rise_jerk L a0 _, fun t _ => ⟨?_, ?_⟩, fun t ht => ?_, ?_⟩
    · show min (a0 + L.j * 0) L.aMin = a0
      rw [mul_zero, add_zero]
      exact min_eq_left ha
    · show min L.aMin (a0 + L.j * t) ≤ min (a0 + L.j * t) L.aMin
      exact (min_comm _ _).le
    · show min (a0 + L.j * t) L.aMin ≤ max L.aMax (a0 - L.j * t)
      exact (min_le_right _ _).trans (hn.le.trans (L.aMax_pos.le.trans (le_max_left _ _)))
    · obtain ⟨lo, hi⟩ := mid t ht
      have m1 : max a0 0 = 0 := max_eq_right (ha.trans hn.le)
      have z : v0 + (0 : ℝ) ^ 2 / (2 * L.j) = v0 := by norm_num
      rw [m1, z]
      exact ⟨(min_le_left _ _).trans (by linarith [L.vMin_neg, L.vMax_pos]), le_max_of_le_right hi⟩
    · rw [vend]
      have fe : rise L a0 ((L.aMin - a0) / L.j + τ) = L.aMin := by
        show min (a0 + L.j * ((L.aMin - a0) / L.j + τ)) L.aMin = L.aMin
        have := mul_nonneg hj.le τ0
        exact min_eq_right (by rw [mul_add, jt1]; linarith)
      rw [fe]
      have s : settled L L.vMax L.aMin = L.vMax - L.aMin ^ 2 / (2 * L.j) := by
        rw [settled, abs_of_neg hn]
        ring
      refine ⟨⟨le_rfl, hn.le.trans L.aMax_pos.le⟩, ⟨L.vMin_neg.le.trans L.vMax_pos.le, le_rfl⟩, ?_⟩
      rw [s]
      exact ⟨wide, sub_le_self _ (div_nonneg (sq_nonneg _) j2.le)⟩
  refine ⟨⟨⟨_, recov⟩, fun T' hT' => ?_⟩, recov, vend⟩
  obtain ⟨b, r⟩ := hT'
  by_contra! early
  -- the acceleration cannot be back at `aMin` sooner than the full jerk allows
  have ge : (L.aMin - a0) / L.j ≤ T' := by
    have up := r.jerk 0 ⟨le_rfl, r.time_nonneg⟩ T' ⟨r.time_nonneg, le_rfl⟩
    rw [r.acc_start, sub_zero, abs_of_nonneg r.time_nonneg, abs_le] at up
    rw [div_le_iff₀ hj]
    linarith [r.ends.1.1, up.2]
  obtain ⟨σ, rfl⟩ : ∃ σ, T' = (L.aMin - a0) / L.j + σ := ⟨T' - (L.aMin - a0) / L.j, by ring⟩
  have σ0 : 0 ≤ σ := by linarith
  -- no recovery brings the velocity down faster than `rise`
  have low (t) (ht : t ∈ Icc 0 ((L.aMin - a0) / L.j + σ)) : rise L a0 t ≤ b t := by
    show min (a0 + L.j * t) L.aMin ≤ b t
    rw [min_comm]
    exact (r.acc_bound t ht).1
  have i : (∫ t in (0)..((L.aMin - a0) / L.j + σ), rise L a0 t) ≤
      ∫ t in (0)..((L.aMin - a0) / L.j + σ), b t :=
    integral_mono_on r.time_nonneg ((rise_cont L a0).intervalIntegrable _ _)
      ((continuousOn_of_jerk hj.le r.jerk).intervalIntegrable_of_Icc r.time_nonneg) low
  have cmp : vel v0 (rise L a0) ((L.aMin - a0) / L.j + σ) ≤ vel v0 b ((L.aMin - a0) / L.j + σ) := by
    unfold vel velocity
    linarith
  rw [vel_rise_late ha σ0] at cmp
  have p := mul_pos hN (show 0 < τ - σ by linarith)
  nlinarith [r.ends.2.1.2]

/-- **The mirror of `recovery_steep`:** the acceleration is at or above `aMax` and the velocity is still below
`vMin` when the acceleration has fallen to `aMax`. The conditions are those of `recovery_steep` for the mirrored
limits and state. -/
theorem recovery_steep_neg (ha : L.aMax ≤ a0)
    (hv : L.mirror.vMax ≤ -v0 + (L.mirror.aMin ^ 2 - (-a0) ^ 2) / (2 * L.mirror.j))
    (wide : L.mirror.vMin ≤ L.mirror.vMax - L.mirror.aMin ^ 2 / (2 * L.mirror.j)) :
    IsLeast (recoveryTimes L v0 a0) (recoverySteep L.mirror (-v0) (-a0)) := by
  rw [← recoveryTimes_mirror]
  exact (recovery_steep (L := L.mirror) (neg_le_neg ha) hv wide).1

/-- The velocity range is at least the speed change of a ramp from the larger acceleration limit to zero. -/
def Wide (L : Limits) : Prop := L.vMin ≤ L.vMax - max L.aMax (-L.aMin) ^ 2 / (2 * L.j)

theorem Wide.mirror (w : Wide L) : Wide L.mirror := by
  show -L.vMax ≤ -L.vMin - max (-L.aMin) (- -L.aMax) ^ 2 / (2 * L.j)
  rw [neg_neg, max_comm]
  unfold Wide at w
  linarith

private lemma shedTime_nonneg (L : Limits) (Δ : ℝ) : 0 ≤ shedTime L Δ := by
  have hj := L.j_pos
  have hN : 0 < -L.aMin := neg_pos.mpr L.aMin_neg
  unfold shedTime
  split_ifs with c
  · exact Real.sqrt_nonneg _
  · have pos : 0 < Δ := by
      by_contra n
      have : 2 * L.j * Δ ≤ 0 := by nlinarith [mul_nonneg hj.le (neg_nonneg.mpr (not_lt.mp n))]
      exact c (this.trans (sq_nonneg _))
    exact add_nonneg (div_nonneg pos.le hN.le) (div_nonneg hN.le (by linarith))

/-- The condition of `recovery_above` on the velocity range. -/
theorem Wide.above (w : Wide L) (Δ : ℝ) :
    L.vMin ≤ L.vMax - min (L.j * shedTime L Δ) (-L.aMin) ^ 2 / (2 * L.j) := by
  have hj := L.j_pos
  have hN : 0 < -L.aMin := neg_pos.mpr L.aMin_neg
  have m0 : 0 ≤ min (L.j * shedTime L Δ) (-L.aMin) :=
    le_min (mul_nonneg hj.le (shedTime_nonneg L Δ)) hN.le
  have mle : min (L.j * shedTime L Δ) (-L.aMin) ≤ max L.aMax (-L.aMin) :=
    (min_le_right _ _).trans (le_max_right _ _)
  have sq := pow_le_pow_left₀ m0 mle 2
  have := div_le_div_of_nonneg_right sq (show 0 ≤ 2 * L.j by linarith)
  unfold Wide at w
  linarith

/-- The condition of `recovery_steep` on the velocity range. -/
theorem Wide.steep (w : Wide L) : L.vMin ≤ L.vMax - L.aMin ^ 2 / (2 * L.j) := by
  have hj := L.j_pos
  have hN : 0 < -L.aMin := neg_pos.mpr L.aMin_neg
  have sq := pow_le_pow_left₀ hN.le (le_max_right L.aMax (-L.aMin)) 2
  rw [neg_sq] at sq
  have := div_le_div_of_nonneg_right sq (show 0 ≤ 2 * L.j by linarith)
  unfold Wide at w
  linarith

/-- The duration of the fastest recovery, by cases on the state: first on the acceleration (below `aMin`, above
`aMax`, or inside), then on the velocity that the profile reaches. -/
noncomputable def recoveryTime (L : Limits) (v0 a0 : ℝ) : ℝ :=
  if a0 < L.aMin then
    if L.vMax ≤ v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) then recoverySteep L v0 a0
    else if L.vMin ≤ settled L v0 a0 then (L.aMin - a0) / L.j
    else recoveryAbove L.mirror (-v0) (-a0)
  else if L.aMax < a0 then
    if v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j) ≤ L.vMin then recoverySteep L.mirror (-v0) (-a0)
    else if settled L v0 a0 ≤ L.vMax then (a0 - L.aMax) / L.j
    else recoveryAbove L v0 a0
  else if L.vMax < max v0 (settled L v0 a0) then recoveryAbove L v0 a0
  else if min v0 (settled L v0 a0) < L.vMin then recoveryAbove L.mirror (-v0) (-a0)
  else 0

/-- **The fastest recovery from every state, by cases.** When the velocity range is `Wide`, `recoveryTime` is
the least duration of a recovery, whatever the state: the explicit profiles cover every state outside the
limits. -/
theorem recoveryTime_isLeast (w : Wide L) (v0 a0 : ℝ) :
    IsLeast (recoveryTimes L v0 a0) (recoveryTime L v0 a0) := by
  have aa : L.aMin ≤ L.aMax := L.aMin_neg.le.trans L.aMax_pos.le
  by_cases c1 : a0 < L.aMin
  · by_cases c2 : L.vMax ≤ v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j)
    · rw [recoveryTime, ite_eq_left c1, ite_eq_left c2]
      exact (recovery_steep c1.le c2 w.steep).1
    · by_cases c3 : L.vMin ≤ settled L v0 a0
      · rw [recoveryTime, ite_eq_left c1, ite_eq_right c2, ite_eq_left c3]
        refine recovery_accel_neg c1 c3 ?_
        have e : (a0 ^ 2 - L.aMin ^ 2) / (2 * L.j) = -((L.aMin ^ 2 - a0 ^ 2) / (2 * L.j)) := by ring
        rw [e]
        linarith [not_le.mp c2]
      · rw [recoveryTime, ite_eq_left c1, ite_eq_right c2, ite_eq_right c3]
        exact recovery_below (c1.le.trans aa) ((min_le_right _ _).trans_lt (not_le.mp c3))
          (w.mirror.above _)
  · by_cases c4 : L.aMax < a0
    · by_cases c5 : v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j) ≤ L.vMin
      · rw [recoveryTime, ite_eq_right c1, ite_eq_left c4, ite_eq_left c5]
        refine recovery_steep_neg c4.le ?_ w.mirror.steep
        show -L.vMin ≤ -v0 + ((-L.aMax) ^ 2 - (-a0) ^ 2) / (2 * L.j)
        have e : ((-L.aMax) ^ 2 - (-a0) ^ 2) / (2 * L.j) = -((a0 ^ 2 - L.aMax ^ 2) / (2 * L.j)) := by
          ring
        rw [e]
        linarith
      · by_cases c6 : settled L v0 a0 ≤ L.vMax
        · rw [recoveryTime, ite_eq_right c1, ite_eq_left c4, ite_eq_right c5, ite_eq_left c6]
          exact recovery_accel c4 c6 (not_le.mp c5).le
        · rw [recoveryTime, ite_eq_right c1, ite_eq_left c4, ite_eq_right c5, ite_eq_right c6]
          exact (recovery_above (not_lt.mp c1) (lt_max_of_lt_right (not_le.mp c6)) (w.above _)).1
    · by_cases c7 : L.vMax < max v0 (settled L v0 a0)
      · rw [recoveryTime, ite_eq_right c1, ite_eq_right c4, ite_eq_left c7]
        exact (recovery_above (not_lt.mp c1) c7 (w.above _)).1
      · by_cases c8 : min v0 (settled L v0 a0) < L.vMin
        · rw [recoveryTime, ite_eq_right c1, ite_eq_right c4, ite_eq_right c7, ite_eq_left c8]
          exact recovery_below (not_lt.mp c4) c8 (w.mirror.above _)
        · rw [recoveryTime, ite_eq_right c1, ite_eq_right c4, ite_eq_right c7, ite_eq_right c8]
          have hi := max_le_iff.mp (not_lt.mp c7)
          have lo := le_min_iff.mp (not_lt.mp c8)
          have inside : Within L v0 a0 :=
            ⟨⟨not_lt.mp c1, not_lt.mp c4⟩, ⟨lo.1, hi.1⟩, ⟨lo.2, hi.2⟩⟩
          exact ⟨recovery_zero_iff.mpr inside, fun T ⟨_, r⟩ => r.time_nonneg⟩

end Trajectories.Recovery
