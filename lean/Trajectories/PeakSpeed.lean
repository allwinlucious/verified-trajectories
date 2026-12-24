/-
spec/fixed-duration.md, "Which durations are possible": one jerk-limited axis with zero acceleration at both ends
and a given duration, in the spec's own terms. The jerk limit is `1`.

- `rt` is the least time of a speed change, `R` the time of the ramps to a peak speed `m` and back, and
  `peakReach` how far the axis gets that ramps to `m`, stays there and ramps to its end speed.
- `covers_iff`: a motion of duration `T` that covers `D` or more exists exactly when some peak speed `m` between
  the larger end speed and the speed limit has `R m ≤ T` and `D ≤ peakReach m T`.
- `exact_iff`: a motion of duration `T` that covers exactly `D` exists exactly when that holds and its mirror does.
-/
import Trajectories.FixedDuration

namespace Trajectories.PeakSpeed

open Set
open PositionJerkState1D (BoundaryMotion)
open PositionJerkGeneral1D FixedDuration

noncomputable section

variable {D v w V A T g p h : ℝ}

/-- The least time of a speed change `g`: `2 √g` when `g ≤ A²`, else `g / A + A`. -/
def rt (A g : ℝ) : ℝ := 2*(ramp A g).1 + (ramp A g).2

/-- `R(m)` of the spec: the time of the ramp from `v` up to the peak speed `m` and of the ramp down to `w`. -/
def R (A v w m : ℝ) : ℝ := rt A (m - v) + rt A (m - w)

/-- `reach(m, T)` of the spec: how far an axis gets in the time `T` that ramps to the speed `m`, stays there and
ramps to `w`. -/
def peakReach (A v w m T : ℝ) : ℝ := m*T - (m - v)*rt A (m - v)/2 - (m - w)*rt A (m - w)/2

private lemma ramp_low (ha : 0 < A) (hg : g ≤ A^2) : ramp A g = (√g, 0) := by
  have : g/A ≤ A := by rw [div_le_iff₀ ha]; nlinarith
  rw [ramp, min_eq_right (Real.sqrt_le_iff.mpr ⟨ha.le, hg⟩), max_eq_left (by linarith)]

private lemma ramp_high (ha : 0 < A) (hg : A^2 ≤ g) : ramp A g = (A, g/A - A) := by
  have : A ≤ g/A := by rw [le_div_iff₀ ha]; nlinarith
  rw [ramp, min_eq_left (Real.le_sqrt_of_sq_le hg), max_eq_right (by linarith)]

/-- **`rt` is the formula of the spec.** -/
theorem rt_eq (ha : 0 < A) (g : ℝ) : rt A g = if g ≤ A^2 then 2*√g else g/A + A := by
  split_ifs with c
  · rw [rt, ramp_low ha c]
    show 2*√g + 0 = 2*√g
    ring
  · rw [rt, ramp_high ha (not_le.mp c).le]
    show 2*A + (g/A - A) = g/A + A
    ring

/-- A contact with nonnegative switches consists of ramps. -/
private lemma ramp_gain (ha : 0 < A) (p0 : 0 ≤ p) (pA : p ≤ A) (h0 : 0 ≤ h) (ph : h = 0 ∨ p = A) :
    rt A (gain p h) = 2*p + h := by
  unfold gain
  rcases ph with rfl | rfl
  · have e : ramp A (p^2 + p*0) = (p, 0) := by
      rw [show p^2 + p*0 = p^2 by ring, ramp_low ha (by nlinarith), Real.sqrt_sq p0]
    show 2*(ramp A (p^2 + p*0)).1 + (ramp A (p^2 + p*0)).2 = 2*p + 0
    rw [e]
  · have e : ramp p (p^2 + p*h) = (p, (p^2 + p*h)/p - p) :=
      ramp_high ha (by nlinarith [mul_nonneg ha.le h0])
    have d : (p^2 + p*h)/p - p = h := by
      rw [show p^2 + p*h = (p + h)*p by ring, mul_div_assoc, div_self ha.ne']
      ring
    show 2*(ramp p (p^2 + p*h)).1 + (ramp p (p^2 + p*h)).2 = 2*p + h
    rw [e, d]

/-- **Which durations reach a distance, in the terms of the spec.** With zero acceleration at both ends, a
motion of duration `T` that covers `D` or more exists exactly when some peak speed `m`, at least both end speeds
and at most the speed limit, has `R m ≤ T` and `D ≤ peakReach m T`. -/
theorem covers_iff (ha : 0 < A) (hv : |v| ≤ V) (hw : |w| ≤ V) :
    (∃ d a, D ≤ d ∧ BoundaryMotion d v 0 w 0 V A 1 T a) ↔
      ∃ m, v ≤ m ∧ w ≤ m ∧ m ≤ V ∧ R A v w m ≤ T ∧ D ≤ peakReach A v w m T := by
  have sv : Safe v 0 V A := ⟨hv, by simpa using ha.le, by simpa using hv⟩
  have sw : Safe w (-0) V A := ⟨hw, by simpa using ha.le, by simpa using hw⟩
  have bv : base v 0 = v := by simp [base]
  have bw : base w 0 = w := by simp [base]
  constructor
  · rintro ⟨d, a, hd, mo⟩
    have dom := domain_of_motion mo
    have le := (reach_isGreatest ha dom sv sw).2 ⟨a, mo⟩
    obtain ⟨p, z, h, k, c, fit, e⟩ : ∃ p z h k c, Fits v 0 w 0 V A T p z h k c ∧
        reach v 0 w 0 V A T = area v 0 w 0 p z h k c :=
      ⟨_, _, _, _, _, contact_fits ha dom sv sw, rfl⟩
    obtain ⟨⟨p0, fz, _, pA, zA, h0, k0, c0, ph, zk, _, time⟩, eq, _, cap⟩ := fit
    have z0 : 0 ≤ z := by simpa using fz
    rw [bv, bw] at eq
    rw [bv] at cap
    have x1 : 0 ≤ gain p h := add_nonneg (sq_nonneg _) (mul_nonneg p0 h0)
    have x2 : 0 ≤ gain z k := add_nonneg (sq_nonneg _) (mul_nonneg z0 k0)
    have top : v + gain p h ≤ V := by
      rcases cap with x | x | x
      · have e0 : p = 0 := le_antisymm x p0
        have e1 : h = 0 := ph.resolve_right (by rw [e0]; exact ha.ne)
        have : gain p h = 0 := by rw [e0, e1]; simp [gain]
        linarith [le_of_abs_le hv]
      · have e0 : z = 0 := le_antisymm x z0
        have e1 : k = 0 := zk.resolve_right (by rw [e0]; exact ha.ne)
        have : gain z k = 0 := by rw [e0, e1]; simp [gain]
        linarith [le_of_abs_le hw]
      · exact x
    have r1 : rt A (v + gain p h - v) = 2*p + h := by
      rw [add_sub_cancel_left]
      exact ramp_gain ha p0 pA h0 ph
    have r2 : rt A (v + gain p h - w) = 2*z + k := by
      rw [show v + gain p h - w = gain z k by linarith]
      exact ramp_gain ha z0 zA k0 zk
    have ar : area v 0 w 0 p z h k c = peakReach A v w (v + gain p h) T := by
      simp only [area, peakReach, base, offset, r1, r2]
      rw [time]
      ring
    refine ⟨v + gain p h, by linarith, by linarith, top, ?_, by linarith⟩
    unfold R
    rw [r1, r2]
    linarith
  · rintro ⟨m, vm, wm, mV, hR, hD⟩
    obtain ⟨l1, l2, l3, l4, l5⟩ := ramp_spec ha (sub_nonneg.mpr vm)
    obtain ⟨q1, q2, q3, q4, q5⟩ := ramp_spec ha (sub_nonneg.mpr wm)
    have hp : Phases 0 0 A T (ramp A (m - v)).1 (ramp A (m - w)).1 (ramp A (m - v)).2 (ramp A (m - w)).2
        (T - R A v w m) :=
      ⟨l1, by simpa using q1, add_nonneg l1 q1, l2, q2, l3, q3, sub_nonneg.mpr hR, l4, q4, .inr ⟨l1, q1⟩,
        by unfold R rt; ring⟩
    have hr : base v 0 + gain (ramp A (m - v)).1 (ramp A (m - v)).2 =
        base w 0 + gain (ramp A (m - w)).1 (ramp A (m - w)).2 := by
      rw [l5, q5, bv, bw]
      ring
    have mo := Phases.motion (V := V) hp hr (.inr (.inr (by rw [l5, bv]; linarith))) sv sw
    refine ⟨_, _, ?_, mo⟩
    have ar : area v 0 w 0 (ramp A (m - v)).1 (ramp A (m - w)).1 (ramp A (m - v)).2 (ramp A (m - w)).2
        (T - R A v w m) = peakReach A v w m T := by
      simp only [area, peakReach, R, rt, base, offset, l5]
      ring
    rw [ar]
    exact hD

/-- **Which durations are possible, in the terms of the spec.** With zero acceleration at both ends, a motion of
duration `T` that covers exactly `D` exists exactly when one of duration `T` covers `D` or more and, mirrored,
one covers `D` or less. -/
theorem exact_iff (ha : 0 < A) (hv : |v| ≤ V) (hw : |w| ≤ V) :
    (∃ a, BoundaryMotion D v 0 w 0 V A 1 T a) ↔
      (∃ m, v ≤ m ∧ w ≤ m ∧ m ≤ V ∧ R A v w m ≤ T ∧ D ≤ peakReach A v w m T) ∧
        ∃ m, -v ≤ m ∧ -w ≤ m ∧ m ≤ V ∧ R A (-v) (-w) m ≤ T ∧ -D ≤ peakReach A (-v) (-w) m T := by
  have sv : Safe v 0 V A := ⟨hv, by simpa using ha.le, by simpa using hv⟩
  have sw : Safe w (-0) V A := ⟨hw, by simpa using ha.le, by simpa using hw⟩
  have hv' : |-v| ≤ V := by rwa [abs_neg]
  have hw' : |-w| ≤ V := by rwa [abs_neg]
  constructor
  · rintro ⟨a, mo⟩
    have mo' := reflection mo
    simp only [neg_zero] at mo'
    exact ⟨(covers_iff ha hv hw).mp ⟨D, a, le_rfl, mo⟩, (covers_iff ha hv' hw').mp ⟨-D, _, le_rfl, mo'⟩⟩
  · rintro ⟨c1, c2⟩
    obtain ⟨d1, a1, h1, m1⟩ := (covers_iff ha hv hw).mpr c1
    obtain ⟨d2, a2, h2, m2⟩ := (covers_iff ha hv' hw').mpr c2
    have m2' : BoundaryMotion d2 (-v) (-0) (-w) (-0) V A 1 T a2 := by
      simpa only [neg_zero] using m2
    have dom := domain_of_motion m1
    have hi := (reach_isGreatest ha dom sv sw).2 ⟨a1, m1⟩
    have lo := (reach_isGreatest ha (domain_of_motion m2') (safe_neg sv) (safe_neg sw)).2 ⟨a2, m2'⟩
    exact (motion_iff ha sv sw).mpr ⟨(joins_iff ha sv.2.1 sv.2.1).mpr dom, by linarith, by linarith⟩

end

end Trajectories.PeakSpeed
