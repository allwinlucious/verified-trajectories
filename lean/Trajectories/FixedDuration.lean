/-
spec/many-axes-modes.md, "The motion at a given duration": one jerk-limited axis between arbitrary states at a
duration that is given, in closed form.

- `contact` gives the phases of the motion that goes furthest in a given time, with square roots only.
- `motion_iff` decides whether a duration is feasible, by comparisons of explicit numbers.
- `motion_at` writes a motion of that duration down.

The jerk limit is `1` until the last section.
-/
import Trajectories.PositionJerkGeneral1D
import Trajectories.DirectionalFixed

namespace Trajectories.FixedDuration

open Set
open PositionJerkState1D (BoundaryMotion)
open PositionJerkGeneral1D

noncomputable section

variable {D v a w f V A T S e p z h k : ℝ}

/-- The contact with no speed limit, for `S = T + a - f` and `e` the difference of the extended end speeds. -/
def free (a A S e : ℝ) : Contact :=
  Directional.free a A A S e

/-- **`free` is the only contact without a cruise.** -/
theorem free_unique (ha : 0 < A) (hS : 0 < S) (pz : 0 ≤ p + z) (pA : p ≤ A) (zA : z ≤ A)
    (h0 : 0 ≤ h) (k0 : 0 ≤ k) (ph : h = 0 ∨ p = A) (zk : k = 0 ∨ z = A)
    (time : S = 2*(p+z) + h + k) (speed : gain p h - gain z k = e) :
    free a A S e = ⟨p, z, h, k, 0⟩ :=
  Directional.free_unique ha ha hS pz pA zA h0 k0 ph zk time speed

/-- The contact at duration `T`: `free`, or two ramps to the speed limit and a cruise if `free` passes it. -/
def contact (v a w f V A T : ℝ) : Contact :=
  Directional.contact v a w f V A A T

/-- The furthest an axis can go in the time `T`. -/
def reach (v a w f V A T : ℝ) : ℝ :=
  Directional.reach v a w f V A A T

/-- The test that the end states can be joined in the time `T` with no speed limit and no distance to cover. -/
def Joins (v a w f A T : ℝ) : Prop :=
  Directional.Joins v a w f A A T

/-- `free` joins the end states in the time `T`, whatever speeds and distance that takes. -/
private lemma joins_motion (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) (hT : Joins v a w f A T) :
    let q := free a A (T + a - f) (excess v a w f)
    ∃ d W, BoundaryMotion d v a w f W A 1 T (profile a f A T (2*q.p + q.h - a) 0) := by
  obtain ⟨hp, eq⟩ := Directional.Joins.phases ha ha (abs_le.mp aA) hT
  let q := free a A (T + a - f) (excess v a w f)
  let W := |v| + |w| + A^2 + |base v a + gain q.p q.h|
  have sq (x : ℝ) (hx : |x| ≤ A) : |x*|x|/2| ≤ A^2 := by
    rw [abs_div, abs_mul, abs_abs, abs_two]
    nlinarith [abs_nonneg x, mul_le_mul hx hx (abs_nonneg x) ha.le]
  have safe (u x : ℝ) (hu : |u| ≤ |v| + |w|) (hx : |x| ≤ A) : Safe u x W A := by
    have m := abs_nonneg (base v a + gain q.p q.h)
    refine Safe.of_abs (by simp only [W]; nlinarith) hx ((abs_add_le _ _).trans ?_)
    simp only [W]; linarith [sq x hx]
  have fit : Fits v a w f W A T q.p q.z q.h q.k 0 :=
    ⟨hp, eq, .inl rfl,
      .inr (.inr ((le_abs_self _).trans (by
        have := abs_nonneg v
        have := abs_nonneg w
        simp only [W]; nlinarith)))⟩
  exact ⟨_, W, fit.motion (safe v a (by linarith [abs_nonneg w]) aA)
      (safe w (-f) (by linarith [abs_nonneg v]) (by simpa using fA))⟩

/-- **The velocity test is exact:** `Joins` says when some acceleration joins the end states in time `T`. -/
theorem joins_iff (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) :
    Joins v a w f A T ↔ Domain v a w f A T :=
  Directional.joins_iff ha ha (abs_le.mp aA) (abs_le.mp fA)

/-- **Velocity control at a given duration, written down:** the motion exists exactly when `Joins` holds. -/
theorem velocity_at (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) :
    let q := free a A (T + a - f) (excess v a w f)
    (Joins v a w f A T → VelocityState1D.Motion v a w f A 1 T (profile a f A T (2*q.p + q.h - a) 0)) ∧
      ((∃ g, VelocityState1D.Motion v a w f A 1 T g) → Joins v a w f A T) := by
  refine ⟨fun hT => ?_, fun ⟨g, m⟩ => (joins_iff ha aA fA).mpr ?_⟩
  · obtain ⟨_, _, m⟩ := joins_motion ha aA fA hT
    exact ⟨m.time_nonneg, m.acc_start, m.acc_end, m.abs_acc, m.jerk, m.vel_end⟩
  · simpa only [Domain, Directional.Domain, Directional.lowest, Directional.highest,
      VelocityState1D.H, VelocityState1D.G, div_one, one_mul] using m.allowed zero_lt_one

/-- A ramp to the speed limit starts at least at the acceleration that the state has. -/
theorem start_le (_ha : 0 < A) (hv : Safe v a V A) : a ≤ (ramp A (V - base v a)).1 := by
  refine le_min hv.2.1 ?_
  rcases le_total a 0 with n | n
  · exact n.trans (Real.sqrt_nonneg _)
  refine Real.le_sqrt_of_sq_le ?_
  have := hv.2.2.2.2.2
  rw [abs_of_nonneg n] at this
  unfold base; linarith

/-- **The explicit contact is an envelope contact.** -/
theorem contact_fits (ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) :
    Fits v a w f V A T (contact v a w f V A T).p (contact v a w f V A T).z (contact v a w f V A T).h
      (contact v a w f V A T).k (contact v a w f V A T).c :=
  Directional.contact_fits ha ha dom hv hw

/-- **`reach` is the greatest displacement in the time `T`.** -/
theorem reach_isGreatest (ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) :
    IsGreatest {d | ∃ g, BoundaryMotion d v a w f V A 1 T g} (reach v a w f V A T) :=
  Upper.greatest ⟨_, _, _, _, _, contact_fits ha dom hv hw, rfl⟩ hv hw

/-- The acceleration of the motion that goes furthest in the time `T`. -/
def furthest (v a w f V A T : ℝ) : ℝ → ℝ :=
  Directional.furthest v a w f V A A T

/-- The share of the furthest motion in the mix that covers `D`; the rest is the least motion. -/
def share (D v a w f V A T : ℝ) : ℝ :=
  Directional.share D v a w f (-V) V A A T

/-- An acceleration that covers `D` in the time `T`: a mix of the two extremal ones. -/
def between (D v a w f V A T t : ℝ) : ℝ :=
  Directional.between D v a w f (-V) V A A T t

/-- The mirrored end states can be joined in the same time. -/
theorem domain_neg (_ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) : Domain (-v) (-a) (-w) (-f) A T :=
  Directional.domain_neg dom hv hw

/-- **A motion of the given duration, written down.** -/
theorem motion_at (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hT : Joins v a w f A T)
    (lo : -reach (-v) (-a) (-w) (-f) V A T ≤ D) (hi : D ≤ reach v a w f V A T) :
    BoundaryMotion D v a w f V A 1 T (between D v a w f V A T) :=
  unitMotion_iff.mp (Directional.motion_at ha ha hv hw hT
    (by simpa only [Directional.reachBack, neg_neg, reach] using lo) hi)

/-- **Which durations are feasible, by explicit comparisons.** -/
theorem motion_iff (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    (∃ g, BoundaryMotion D v a w f V A 1 T g) ↔
      Joins v a w f A T ∧ -reach (-v) (-a) (-w) (-f) V A T ≤ D ∧ D ≤ reach v a w f V A T := by
  simpa only [unitMotion_iff, Directional.reachBack, neg_neg, reach, Joins] using
    Directional.motion_iff (D := D) (T := T) ha ha hv hw

/-! ### The phases of the motion -/

/-- The times at which `furthest` changes its jerk. -/
def furthestBreaks (v a w f V A T : ℝ) : Finset ℝ :=
  Directional.furthestBreaks v a w f V A A T

/-- The times at which `between` changes its jerk: at most twelve, so at most thirteen phases. -/
def betweenBreaks (v a w f V A T : ℝ) : Finset ℝ :=
  Directional.betweenBreaks v a w f (-V) V A A T

theorem betweenBreaks_card (v a w f V A T : ℝ) : (betweenBreaks v a w f V A T).card ≤ 12 :=
  Directional.betweenBreaks_card _ _ _ _ _ _ _ _ _

/-- **The phases of the motion, written out:** between the times of `betweenBreaks` the jerk of `between` is
constant and within the limit. -/
theorem between_phased (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hT : Joins v a w f A T)
    (lo : -reach (-v) (-a) (-w) (-f) V A T ≤ D) (hi : D ≤ reach v a w f V A T) :
    Phased (betweenBreaks v a w f V A T) 1 T (between D v a w f V A T) :=
  Directional.between_phased ha ha hv hw hT
    (by simpa only [Directional.reachBack, neg_neg, reach] using lo) hi

/-! ### Any jerk limit -/

variable {v0 a0 vf af J : ℝ}

/-- The explicit test that one axis has a motion of duration `T`. -/
def Feasible (D v0 a0 vf af V A J T : ℝ) : Prop :=
  Joins (v0/J) (a0/J) (vf/J) (af/J) (A/J) T ∧
    -reach (-(v0/J)) (-(a0/J)) (-(vf/J)) (-(af/J)) (V/J) (A/J) T ≤ D/J ∧
    D/J ≤ reach (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T

/-- The acceleration at time `t` of the motion of duration `T`. -/
def accel (D v0 a0 vf af V A J T t : ℝ) : ℝ :=
  J * between (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T t

section
variable (ha : 0 < A) (hj : 0 < J) (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
include ha hj h0 ha0 hf haf hs he

/-- **Feasible durations with any jerk limit, by explicit comparisons.** -/
theorem feasible_iff :
    (∃ g, Motion D v0 a0 vf af V A J T g) ↔ Feasible D v0 a0 vf af V A J T := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  refine Iff.trans ⟨?_, ?_⟩ (motion_iff (div_pos ha hj) l r)
  · rintro ⟨g, m⟩
    have norm := scale (inv_pos.mpr hj) m
    rw [inv_mul_cancel₀ hj.ne'] at norm
    simp only [← div_eq_inv_mul] at norm
    exact ⟨_, norm⟩
  · rintro ⟨g, m⟩
    exact ⟨_, by simpa only [mul_div_cancel₀ _ hj.ne', mul_one] using scale hj m⟩

/-- **The motion with any jerk limit, written down.** -/
theorem accel_motion (hT : Feasible D v0 a0 vf af V A J T) :
    Motion D v0 a0 vf af V A J T (accel D v0 a0 vf af V A J T) := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have m := scale hj (motion_at (div_pos ha hj) l r hT.1 hT.2.1 hT.2.2)
  simp only [mul_div_cancel₀ _ hj.ne', mul_one] at m
  exact m

/-- **The phases with any jerk limit:** at most thirteen, each of constant jerk within `J`. -/
theorem accel_phased (hT : Feasible D v0 a0 vf af V A J T) :
    Phased (betweenBreaks (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T) J T
      (accel D v0 a0 vf af V A J T) := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have ph := between_phased (div_pos ha hj) l r hT.1 hT.2.1 hT.2.2
  intro x y hx hxy hy free
  obtain ⟨c, m, hm, e⟩ := ph x y hx hxy hy free
  refine ⟨J*c, J*m, ?_, fun s hs => ?_⟩
  · rw [abs_mul, abs_of_pos hj]
    exact mul_le_of_le_one_right hj.le hm
  · unfold accel
    rw [e s hs]; ring

end

end

end Trajectories.FixedDuration

namespace Trajectories.PositionJerkGeneral1D

open FixedDuration

variable {D v0 a0 vf af V A J T : ℝ}

/-! ### The motion at a given duration has at most thirteen phases -/

/-- **At every feasible duration there is a motion with at most thirteen phases** of constant jerk in
`[-J, J]`: the mix of the two extremal seven-phase motions. -/
theorem exists_phased_motion (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
    (hm : ∃ a, Motion D v0 a0 vf af V A J T a) :
    ∃ b, Motion D v0 a0 vf af V A J T b ∧ ∃ S : Finset ℝ, S.card ≤ 12 ∧ Phased S J T b := by
  have pass := (feasible_iff ha hj h0 ha0 hf haf hs he).mp hm
  exact ⟨_, accel_motion ha hj h0 ha0 hf haf hs he pass, _, betweenBreaks_card _ _ _ _ _ _ _,
    accel_phased ha hj h0 ha0 hf haf hs he pass⟩

end Trajectories.PositionJerkGeneral1D
