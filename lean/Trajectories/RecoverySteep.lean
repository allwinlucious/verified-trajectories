/-
spec/limits-and-durations.md, section 2: the fastest recovery, written out, when the acceleration is outside its
limit on the side that already brings the velocity back. This is the state of an axis that brakes harder than a
limit that was just lowered allows.

- `recovery_accel_neg`: only the acceleration is below `aMin`. The mirror of `recovery_accel`.
- `recovery_steep`: the acceleration is at or below `aMin`, and the velocity is still above `vMax` when the
  acceleration has risen to `aMin` at full jerk. The fastest recovery lets it rise, then holds `aMin` until the
  velocity is `vMax` (`recoverySteep`). `recovery_steep_neg` is its mirror.
-/
import Trajectories.RecoveryExplicit

namespace Trajectories.Recovery

open MeasureTheory intervalIntegral Set
open PositionJerk1D (velocity continuousOn_of_jerk)
open PositionJerkState1D (vel)

variable {L : Limits} {v0 a0 T : ℝ} {a : ℝ → ℝ}

/-- Clear the denominators, then compare polynomials. -/
local macro "field_ring" : tactic => `(tactic| first | (field_simp; done) | (field_simp; ring))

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

end Trajectories.Recovery
