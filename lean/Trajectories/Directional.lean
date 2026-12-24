/-
spec/limits-and-durations.md, section 1, with a jerk limit: limits that differ by direction.

- `durations_mirror` and `durations_reverse`: the two symmetries of the spec leave the feasible durations, and
  so the least one, unchanged.
- `fastest_isLeast`: under the directional conditions the least duration is attained.
- `exists_stop`: from a state within the limits there is a stop within `stopBound`.
-/
import Trajectories.Recovery

namespace Trajectories.Recovery

open MeasureTheory intervalIntegral Set
open Trajectories.Durations
open PositionJerk1D (velocity continuousOn_of_jerk velocity_reverse)
open PositionJerkState1D (vel)

variable {L : Limits} {D v0 a0 vf af T : ℝ} {a : ℝ → ℝ}

/-! ### The feasible durations and the two symmetries -/

/-- The durations at which a motion within the limits exists. -/
def durations (L : Limits) (D v0 a0 vf af : ℝ) : Set ℝ := {T | ∃ a, Motion L D v0 a0 vf af T a}

/-- The least duration of a motion: the infimum, which `fastest_isLeast` shows is attained. -/
noncomputable def tStar (L : Limits) (D v0 a0 vf af : ℝ) : ℝ := sInf (durations L D v0 a0 vf af)

/-- The limits seen backwards in time: the acceleration range is reflected, the velocity range is kept. -/
def Limits.reverse (L : Limits) : Limits where
  vMin := L.vMin
  vMax := L.vMax
  aMin := -L.aMax
  aMax := -L.aMin
  j := L.j
  vMin_neg := L.vMin_neg
  vMax_pos := L.vMax_pos
  aMin_neg := neg_lt_zero.mpr L.aMax_pos
  aMax_pos := neg_pos.mpr L.aMin_neg
  j_pos := L.j_pos

theorem Limits.reverse_reverse (L : Limits) : L.reverse.reverse = L := by
  cases L
  simp [Limits.reverse]

theorem Limits.mirror_mirror (L : Limits) : L.mirror.mirror = L := by
  cases L
  simp [Limits.mirror]

/-- **Time reversal:** a motion run backwards is a motion from `(vf, -af)` to `(v0, -a0)` over the same
distance, under the reversed limits. -/
theorem Motion.reverse (m : Motion L D v0 a0 vf af T a) :
    Motion L.reverse D vf (-af) v0 (-a0) T fun t => -a (T - t) := by
  have hT := m.time_nonneg
  have hc := continuousOn_of_jerk L.j_pos.le m.jerk
  have flip {t : ℝ} (ht : t ∈ Icc 0 T) : T - t ∈ Icc 0 T :=
    ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩
  have rev (t) (ht : t ∈ Icc 0 T) : vel vf (fun s => -a (T - s)) t = vel v0 a (T - t) := by
    rw [vel, velocity_reverse hc ht, ← m.vel_end, vel, vel]
    ring
  refine ⟨hT, by simp [m.acc_end], by simp [m.acc_start], fun r hr t ht => ?_, fun t ht => ?_,
    fun t ht => ?_, ?_, ?_⟩
  · show |(-a (T - t)) - (-a (T - r))| ≤ L.j * |t - r|
    rw [neg_sub_neg, ← show T - r - (T - t) = t - r by ring]
    exact m.jerk _ (flip ht) _ (flip hr)
  · exact ⟨neg_le_neg (m.acc_bound _ (flip ht)).2, neg_le_neg (m.acc_bound _ (flip ht)).1⟩
  · rw [rev t ht]
    exact m.vel_bound _ (flip ht)
  · rw [rev T ⟨hT, le_rfl⟩, sub_self]
    simp [vel, velocity]
  · have e : (∫ t in (0)..T, vel vf (fun s => -a (T - s)) t) = ∫ t in (0)..T, vel v0 a (T - t) :=
      integral_congr fun t ht => rev t (by rwa [uIcc_of_le hT] at ht)
    rw [e, integral_comp_sub_left (vel v0 a) T, sub_self, sub_zero]
    exact m.displacement

/-- **Time reversal leaves the feasible durations unchanged:** `(D, v0, a0, vf, af) → (D, vf, -af, v0, -a0)`
with the acceleration limits `(-aMax, -aMin)`. -/
theorem durations_reverse (L : Limits) (D v0 a0 vf af : ℝ) :
    durations L.reverse D vf (-af) v0 (-a0) = durations L D v0 a0 vf af := by
  ext T
  constructor
  · rintro ⟨a, m⟩
    have r := m.reverse
    simp only [Limits.reverse_reverse, neg_neg] at r
    exact ⟨_, r⟩
  · rintro ⟨a, m⟩
    exact ⟨_, m.reverse⟩

/-- **The mirror leaves the feasible durations unchanged:** every sign flipped, with the limits
`(-vMax, -vMin, -aMax, -aMin)`. -/
theorem durations_mirror (L : Limits) (D v0 a0 vf af : ℝ) :
    durations L.mirror (-D) (-v0) (-a0) (-vf) (-af) = durations L D v0 a0 vf af := by
  ext T
  constructor
  · rintro ⟨a, m⟩
    have r := m.mirror
    simp only [Limits.mirror_mirror, neg_neg] at r
    exact ⟨_, r⟩
  · rintro ⟨a, m⟩
    exact ⟨_, m.mirror⟩

/-- Time reversal leaves the least duration unchanged. -/
theorem tStar_reverse (L : Limits) (D v0 a0 vf af : ℝ) :
    tStar L.reverse D vf (-af) v0 (-a0) = tStar L D v0 a0 vf af := by
  unfold tStar
  rw [durations_reverse]

/-- The mirror leaves the least duration unchanged. -/
theorem tStar_mirror (L : Limits) (D v0 a0 vf af : ℝ) :
    tStar L.mirror (-D) (-v0) (-a0) (-vf) (-af) = tStar L D v0 a0 vf af := by
  unfold tStar
  rw [durations_mirror]

/-! ### The least duration is attained -/

theorem durations_closed (L : Limits) (D v0 a0 vf af : ℝ) : IsClosed (durations L D v0 a0 vf af) :=
  (closed_motions L vf af).preimage (by fun_prop : Continuous fun T : ℝ => (T, D, v0, a0))

/-- **With limits per direction the least duration is attained,** from a state within the limits to a target
that passes the directional condition: some motion takes `tStar`, and none is shorter. -/
theorem fastest_isLeast (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax)
    (hvf : vf ∈ Icc L.vMin L.vMax) (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D : ℝ) :
    IsLeast (durations L D v0 a0 vf af) (tStar L D v0 a0 vf af) := by
  obtain ⟨B, hB⟩ := eventually_motion h haf hvf hwf D
  exact (durations_closed L D v0 a0 vf af).isLeast_csInf ⟨B, hB B le_rfl⟩
    ⟨0, fun T hT => by
      obtain ⟨_, m⟩ := hT
      exact m.time_nonneg⟩

/-! ### Braking -/

/-- The bound of the spec on the time of a stop from a state within the limits. -/
noncomputable def stopBound (L : Limits) : ℝ :=
  max (L.vMax / -L.aMin + -L.aMin / L.j) (-L.vMin / L.aMax + L.aMax / L.j) +
    max L.aMax (-L.aMin) / L.j

/-- A velocity change of `d` with the acceleration `A'` takes at most `d / A' + A' / j`. -/
private lemma change_time_le {d A' : ℝ} (L : Limits) (hd : 0 ≤ d) (hA : 0 < A') :
    Position1D.tStar d A' L.j ≤ d / A' + A' / L.j := by
  have hj := L.j_pos
  unfold Position1D.tStar
  split_ifs with c
  · have xy : d / A' * (A' / L.j) = d / L.j := by
      rw [div_mul_div_comm, mul_comm d A', mul_div_mul_left _ _ hA.ne']
    have x0 : 0 ≤ d / A' := div_nonneg hd hA.le
    have y0 : 0 ≤ A' / L.j := div_nonneg hA.le hj.le
    have root : Real.sqrt (d / L.j) ≤ (d / A' + A' / L.j) / 2 := by
      rw [Real.sqrt_le_iff]
      refine ⟨by linarith, ?_⟩
      rw [← xy]
      nlinarith [sq_nonneg (d / A' - A' / L.j)]
    linarith
  · exact le_rfl

/-- **Braking with limits per direction:** from a state within the limits there is a stop that stays within the
limits and takes at most `stopBound`. It takes the acceleration off at full jerk and then stops with the full
deceleration of its direction. -/
theorem exists_stop (h : Within L v0 a0) :
    ∃ T a, Piece L v0 a0 0 0 T a ∧ T ≤ stopBound L := by
  obtain ⟨hx, hv, hs⟩ := h
  have hj := L.j_pos
  have v00 : (0 : ℝ) ∈ Icc L.vMin L.vMax := ⟨L.vMin_neg.le, L.vMax_pos.le⟩
  have a00 : (0 : ℝ) ∈ Icc L.aMin L.aMax := ⟨L.aMin_neg.le, L.aMax_pos.le⟩
  obtain ⟨b1, s1, e1, j1, w1, l1⟩ := ramp_down L v0 a0
  have p1 : Piece L v0 a0 (settled L v0 a0) 0 (|a0| / L.j) b1 :=
    ⟨div_nonneg (abs_nonneg _) hj.le, s1, e1, j1, fun t ht =>
      ⟨uIcc_within a00 hx (w1 t ht).1, uIcc_within hv hs (w1 t ht).2⟩, l1⟩
  obtain ⟨b2, r2, s2, e2, j2, w2, l2⟩ := change_fast L (settled L v0 a0) 0
  have p2 : Piece L (settled L v0 a0) 0 0 0
      (Position1D.tStar |0 - settled L v0 a0|
        (if settled L v0 a0 ≤ 0 then L.aMax else -L.aMin) L.j) b2 :=
    ⟨r2, s2, e2, j2, fun t ht => ⟨(w2 t ht).1, uIcc_within hs v00 (w2 t ht).2⟩, l2⟩
  refine ⟨_, _, (p1.join p2).1, ?_⟩
  have first : |a0| / L.j ≤ max L.aMax (-L.aMin) / L.j :=
    div_le_div_of_nonneg_right
      (abs_le'.mpr ⟨hx.2.trans (le_max_left _ _), (neg_le_neg hx.1).trans (le_max_right _ _)⟩) hj.le
  have second : Position1D.tStar |0 - settled L v0 a0|
      (if settled L v0 a0 ≤ 0 then L.aMax else -L.aMin) L.j ≤
        max (L.vMax / -L.aMin + -L.aMin / L.j) (-L.vMin / L.aMax + L.aMax / L.j) := by
    rcases le_or_gt (settled L v0 a0) 0 with n | p
    · rw [ite_eq_left n, zero_sub, abs_neg, abs_of_nonpos n]
      refine (change_time_le L (neg_nonneg.mpr n) L.aMax_pos).trans (le_max_of_le_right ?_)
      have := div_le_div_of_nonneg_right (neg_le_neg hs.1) L.aMax_pos.le
      linarith
    · rw [ite_eq_right (not_le.mpr p), zero_sub, abs_neg, abs_of_pos p]
      refine (change_time_le L p.le (neg_pos.mpr L.aMin_neg)).trans (le_max_of_le_left ?_)
      have := div_le_div_of_nonneg_right hs.2 (neg_pos.mpr L.aMin_neg).le
      linarith
  unfold stopBound
  linarith

end Trajectories.Recovery
