/-
spec/limits-and-durations.md, section 2 and proof obligation 2: the duration of the fastest recovery from every
state, by cases, when the velocity range is wide enough.

`Wide` says that the velocity range is at least the speed change of a ramp from the larger acceleration limit
to zero. Then `recoveryTime` is the least duration of a recovery from any state (`recoveryTime_isLeast`): it is
`0` within the limits, and otherwise the duration of one of the profiles of `RecoveryExplicit` and
`RecoverySteep`, which between them cover every state outside the limits.
-/
import Trajectories.RecoverySteep

namespace Trajectories.Recovery

open Set

variable {L : Limits} {v0 a0 : ℝ}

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
