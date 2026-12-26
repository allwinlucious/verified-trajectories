import Trajectories.DirectionalClosed
import Trajectories.VelocityState1D

/-! # Upper envelope of jerk-one motions between arbitrary states

The endpoints are (v, a) and (w, f). The falling acceleration starts at p
and ends at -z. The holds last h and k and the cruise lasts c.

This is `DirectionalContact` with the same limits in both directions: `P = N = A` and `lo = -V`.
-/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel BoundaryMotion)
noncomputable section

variable {D v a w f V A T p z h k c : ℝ}

def Phases (a f A T p z h k c : ℝ) : Prop := Directional.Phases a f A A T p z h k c

def Fits (v a w f V A T p z h k c : ℝ) : Prop := Directional.Fits v a w f V A A T p z h k c

def Upper (D v a w f V A T : ℝ) : Prop := Directional.Upper D v a w f V A A T

abbrev Safe (v a V A : ℝ) : Prop := Directional.Safe (-V) V A A v a

/-- The acceleration of an envelope contact: the falling line starts at time `b` minus its first value and is
split at zero by a cruise of length `c`. -/
def profile (a f A T b c t : ℝ) := Directional.profile a f A A T b c t

/-! ### The same limits in both directions -/

theorem Safe.of_abs (hv : |v| ≤ V) (ha : |a| ≤ A) (hs : |v + a*|a|/2| ≤ V) : Safe v a V A :=
  ⟨(abs_le.mp ha).1, (abs_le.mp ha).2, (abs_le.mp hv).1, (abs_le.mp hv).2, abs_le.mp hs⟩

theorem unitMotion_iff {g : ℝ → ℝ} :
    Directional.UnitMotion D v a w f (-V) V A A T g ↔ BoundaryMotion D v a w f V A 1 T g :=
  Iff.rfl

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits when its
peak speed is within the speed limit. The cruise need not be at the speed limit. -/
theorem Phases.motion (hp : Phases a f A T p z h k c)
    (hr : base v a + gain p h = base w f + gain z k)
    (cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) :=
  unitMotion_iff.mp (Directional.Phases.motion hp hr cap hv hw)

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits. -/
theorem Fits.motion (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) :=
  Phases.motion fit.1 fit.2.1 fit.2.2.2 hv hw

theorem Upper.greatest {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    IsGreatest {d | ∃ g, BoundaryMotion d v a w f V A 1 T g} U := by
  simpa only [unitMotion_iff] using Directional.Upper.greatest hU hv hw

/-! ### Phase count -/

/-- **The phases of a contact, written out:** between the times of `breaks` its jerk is constant. -/
theorem Fits.phased (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    Phased (breaks a f T p z h c) 1 T (profile a f A T (2*p+h-a) c) :=
  Directional.Fits.phased fit hv hw

/-- **The extremal motion has at most seven phases.** -/
theorem Upper.exists_phased {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ g, BoundaryMotion U v a w f V A 1 T g ∧ ∃ S : Finset ℝ, S.card ≤ 6 ∧ Phased S 1 T g := by
  obtain ⟨p, z, h, k, c, fit, rfl⟩ := hU
  exact ⟨_, Fits.motion fit hv hw, _, breaks_card a f T p z h c, Fits.phased fit hv hw⟩

abbrev Domain (v a w f A T : ℝ) := Directional.Domain v a w f A A T

/-- Velocity ends that can be joined in time `T` have a contact with no speed limit and no cruise. -/
theorem Domain.phases (ha : |a| ≤ A) (hf : |f| ≤ A) (dom : Domain v a w f A T) :
    ∃ p z h k, Phases a f A T p z h k 0 ∧ base v a + gain p h = base w f + gain z k :=
  Directional.Domain.phases (abs_le.mp ha) (abs_le.mp hf) dom

theorem Domain.upper (dom : Domain v a w f A T) (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ U, Upper U v a w f V A T :=
  Directional.Domain.upper dom hv hw

def Root (D v a w f V A T : ℝ) : Prop := Directional.Root D v a w f V A A T

theorem root_iff_upper (ha : 0 < A) (hv : 0 < V) (_hs : Safe v a V A) :
    Root D v a w f V A T ↔ Upper D v a w f V A T :=
  Directional.root_iff_upper ha ha hv

theorem root_finite (ha : 0 < A) : Set.Finite {T | Root D v a w f V A T} :=
  Directional.root_finite ha ha

end

abbrev Motion := PositionJerkState1D.BoundaryMotion

/-- All speed- and phase-admissible polynomial contacts, in seconds. -/
def roots (D v0 a0 vf af V A J : ℝ) : Set ℝ :=
  {t | Root (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) t ∨
    Root (-(D/J)) (-(v0/J)) (-(a0/J)) (-(vf/J)) (-(af/J)) (V/J) (A/J) t}

noncomputable def tClosed (D v0 a0 vf af V A J : ℝ) :=
  sInf (roots D v0 a0 vf af V A J)

end Trajectories.PositionJerkGeneral1D

namespace Trajectories.DirectionalSync

open Set
open Recovery (Limits Motion Within durations)

/-- The validity conditions of one joint: its state is within the limits and passes the directional condition,
and its target passes its own. -/
structure Valid (L : Limits) (v0 a0 vf af : ℝ) : Prop where
  start : Within L v0 a0
  af_mem : af ∈ Icc L.aMin L.aMax
  vf_mem : vf ∈ Icc L.vMin L.vMax
  target : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax

variable {d s0 c0 sf cf V A J T : ℝ} {hV : 0 < V} {hA : 0 < A} {hJ : 0 < J}

/-- **A motion under symmetric limits is a motion under limits per direction that agree.** -/
theorem motion_symmetric_iff {g : ℝ → ℝ} :
    Motion (Limits.symmetric V A J hV hA hJ) d s0 c0 sf cf T g ↔
      PositionJerkGeneral1D.Motion d s0 c0 sf cf V A J T g :=
  Iff.rfl

theorem durations_symmetric :
    durations (Limits.symmetric V A J hV hA hJ) d s0 c0 sf cf =
      {T | ∃ g, PositionJerkGeneral1D.Motion d s0 c0 sf cf V A J T g} :=
  rfl

theorem roots_symmetric :
    Directional.roots (Limits.symmetric V A J hV hA hJ) d s0 c0 sf cf =
      PositionJerkGeneral1D.roots d s0 c0 sf cf V A J := by
  simp only [Directional.roots, Limits.symmetric, Recovery.Bounds.symmetric, neg_neg, neg_div, PositionJerkGeneral1D.roots,
    PositionJerkGeneral1D.Root]

end Trajectories.DirectionalSync

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel BoundaryMotion)
open Recovery (Limits)
open DirectionalSync (durations_symmetric roots_symmetric)

variable {D v0 a0 vf af V A J T : ℝ} {a : ℝ → ℝ}

-- Vary time or distance while keeping the other fixed.
lemma closed_feasible (hj : 0 < J) {time distance : ℝ → ℝ}
    (htime : Continuous time) (hdist : Continuous distance) :
    IsClosed {x | ∃ a, Motion (distance x) v0 a0 vf af V A J (time x) a} :=
  (Recovery.closed_motions_of_bounds (.symmetric V A J) hj vf af).preimage
    (show Continuous fun x => (time x, distance x, v0, a0) by fun_prop)

/-- Velocity reached by applying opposing jerk until acceleration vanishes. -/
noncomputable def settled (v a J : ℝ) := v + a * |a| / (2 * J)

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
      exact fun t ht => by simpa using hg.abs_vel t (Ioc_subset_Icc_self ht)
    have hl := hc.isLeast_csInf ⟨D, hd⟩ ⟨_, fun d hm => neg_le_of_abs_le (hb d hm)⟩
    have hu := hc.isGreatest_csSup ⟨D, hd⟩ ⟨_, fun d hm => le_of_abs_le (hb d hm)⟩
    exact ⟨(VelocityState1D.fastest_isLeast ha hj ha0 haf).2
      ⟨b, h.time_nonneg, h.acc_start, h.acc_end, h.abs_acc, h.jerk, h.vel_end⟩,
      _, _, hl, hu, hl.2 hd, hu.2 hd⟩
  rintro ⟨_, L, U, hL, hU, hl, hu⟩
  obtain ⟨b, h⟩ := hL.1
  obtain ⟨c, k⟩ := hU.1
  rcases hl.eq_or_lt with rfl | hlt
  · exact ⟨b, h⟩
  let x := (D - L) / (U - L)
  have hpos := sub_pos.mpr (hlt.trans_le hu)
  have hx : 0 ≤ x := div_nonneg (sub_nonneg.mpr hl) hpos.le
  have hx1 : x ≤ 1 := (div_le_one hpos).mpr (by linarith)
  have m := Recovery.Motion.mix hj.le hx hx1 h k
  rw [show (1-x)*L+x*U = D by unfold x; field_simp; ring] at m
  exact ⟨_, m⟩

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

theorem valid (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    DirectionalSync.Valid (Limits.symmetric V A J hv ha hj) v0 a0 vf af := by
  refine ⟨⟨abs_le.mp ha0, abs_le.mp h0, abs_le.mp hs⟩, abs_le.mp haf, abs_le.mp hf, ?_⟩
  simpa only [settled, abs_neg, neg_mul, neg_div, ← sub_eq_add_neg] using! abs_le.mp he

theorem tStar_symmetric (hv : 0 < V) (ha : 0 < A) (hj : 0 < J) (ha0 : |a0| ≤ A) (haf : |af| ≤ A) :
    Recovery.tStar (Limits.symmetric V A J hv ha hj) D v0 a0 vf af = tStar D v0 a0 vf af V A J := by
  unfold Recovery.tStar tStar
  rw [durations_symmetric]
  exact congrArg sInf (Set.ext fun _ => exists_motion_iff ha hj ha0 haf)

/-- With the directional conditions a motion exists for every D, so the time is attained. -/
theorem fastest_isLeast (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tStar D v0 a0 vf af V A J) := by
  have h := valid hv ha hj h0 ha0 hf haf hs he
  rw [← tStar_symmetric hv ha hj ha0 haf, ← durations_symmetric (hV := hv) (hA := ha) (hJ := hj)]
  exact Recovery.fastest_isLeast h.start h.af_mem h.vf_mem h.target D

/-! ### The mirror and the end speeds -/

lemma domain_of_motion (h : Motion D v0 a0 vf af V A 1 T a) :
    Domain v0 a0 vf af A T :=
  (unitMotion_iff.mpr h).domain

lemma safe_neg {v x : ℝ} (h : Safe v x V A) : Safe (-v) (-x) V A := by
  simpa only [neg_neg] using Directional.safe_neg h

/-! ### Normalize jerk without changing the time variable -/

lemma scale {s : ℝ} (hs : 0 < s) (h : Motion D v0 a0 vf af V A J T a) :
    Motion (s*D) (s*v0) (s*a0) (s*vf) (s*af) (s*V) (s*A) (s*J) T (fun t => s*a t) := by
  simpa only [Motion, BoundaryMotion, Recovery.Bounds.symmetric, mul_neg] using Recovery.Motion.scale hs h

lemma normalized (hj : 0 < J) (hv : |v0| ≤ V) (ha : |a0| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) : Safe (v0/J) (a0/J) (V/J) (A/J) := by
  refine Safe.of_abs (by rw [abs_div, abs_of_pos hj]; gcongr) (by rw [abs_div, abs_of_pos hj]; gcongr) ?_
  rw [abs_div, abs_of_pos hj, show v0/J+a0/J*(|a0|/J)/2 = settled v0 a0 J/J by
    unfold settled; field_simp, abs_div, abs_of_pos hj]
  gcongr

/-- The candidate set of the closed form is finite in both directions, so
`tClosed` is the minimum of a finite explicit set, not merely an infimum. -/
theorem roots_finite (ha : 0 < A) (hj : 0 < J) :
    (roots D v0 a0 vf af V A J).Finite :=
  (root_finite (div_pos ha hj)).union (root_finite (div_pos ha hj))

section
variable (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
include hv ha hj h0 ha0 hf haf hs he

theorem tStar_least_root :
    IsLeast (roots D v0 a0 vf af V A J) (tStar D v0 a0 vf af V A J) := by
  have h := valid hv ha hj h0 ha0 hf haf hs he
  rw [← tStar_symmetric hv ha hj ha0 haf, ← roots_symmetric (hV := hv) (hA := ha) (hJ := hj)]
  exact Directional.tStar_least_root h.start h.af_mem h.vf_mem h.target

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

/-! ### All feasible durations (spec/many-axes-modes.md) -/

/-- **Every boundary of the feasible set is an envelope contact,** so it is one of the finitely many candidate
roots, not only the first one. -/
theorem frontier_feasible_subset_roots (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    frontier {T | ∃ a, Motion D v0 a0 vf af V A J T a} ⊆ roots D v0 a0 vf af V A J := by
  have h := valid hv ha hj h0 ha0 hf haf hs he
  rw [← durations_symmetric (hV := hv) (hA := ha) (hJ := hj),
    ← roots_symmetric (hV := hv) (hA := ha) (hJ := hj)]
  exact Directional.frontier_subset_roots h.start h.af_mem h.vf_mem h.target

/-- **Every long enough duration is feasible:** remove `a0`, stop, wait any time, cover the remaining distance
from rest and add `af`. -/
theorem eventually_exists_motion (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    ∃ B, ∀ T ≥ B, ∃ a, Motion D v0 a0 vf af V A J T a := by
  have h := valid hv ha hj h0 ha0 hf haf hs he
  have all : Durations.EventuallyAll (Recovery.durations (Limits.symmetric V A J hv ha hj) D v0 a0 vf af) :=
    Recovery.eventually_motion h.start h.af_mem h.vf_mem h.target D
  rw [durations_symmetric] at all
  exact all

end Trajectories.PositionJerkGeneral1D
