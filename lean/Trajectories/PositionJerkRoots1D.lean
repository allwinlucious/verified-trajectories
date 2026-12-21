import Trajectories.PositionJerkContact1D

/-! # Eliminate phase durations from the envelope contact equation -/

namespace Trajectories.PositionJerkGeneral1D

open Set PositionJerk1D
noncomputable section

variable {W l r p z h k c m A V v a w f T D : ℝ}

def NoHold (W l r A p z : ℝ) : Prop :=
  let x := p+z
  (x = 0 ∧ r = l ∧ W = 0) ∨
    (x ∈ Ioc 0 (2*A) ∧ p = (x+(r-l)/x)/2 ∧ z = (x-(r-l)/x)/2 ∧
      x^4 + 4*(l+r)*x^2 - 4*W*x - (r-l)^2 = 0)

def OneHold (W l r A z h : ℝ) : Prop :=
  z ∈ Icc (-A) A ∧ h = (r-l+z^2-A^2)/A ∧
  (l+r+z^2)*(A^2+(r-l)+z^2) + 2*A*z*(2*r+z^2) - 2*A*W = 0

def TwoHolds (W l r A V m h k : ℝ) : Prop :=
  m ∈ Icc (-V) V ∧ h = (m-l-A^2)/A ∧ k = (m-r-A^2)/A ∧
  2*m^2 + 2*A^2*m + A^2*(l+r) - l^2 - r^2 - 2*A*W = 0

def Cruise (W l r A V c : ℝ) : Prop :=
  c = (W - ((V+l)*tr A 1 (V-l) + (V+r)*tr A 1 (V-r))/2)/V

def Equation (W l r A V p z h k c : ℝ) : Prop :=
  if c ≠ 0 then Cruise W l r A V c
  else if h = 0 then
    if k = 0 then NoHold W l r A p z else OneHold W r l A p k
  else if k = 0 then OneHold W l r A z h
  else TwoHolds W l r A V (l + gain p h) h k

def Root (D v a w f V A T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V A T p z h k c ∧
    Equation (D + offset v a - offset w f) (base v a) (base w f) A V p z h k c

def total (l r m p z h k c : ℝ) :=
  ((m+l)*(2*p+h)+(m+r)*(2*z+k))/2 + m*c

theorem no_hold (xp : 0 ≤ p+z) (pa : p ≤ A) (za : z ≤ A)
    (hl : m = l + gain p 0) (hr : m = r + gain z 0) :
    NoHold W l r A p z ↔ W = total l r m p z 0 0 0 := by
  simp only [gain, mul_zero, add_zero] at hl hr
  have re : r = l+p^2-z^2 := by linarith
  unfold NoHold total
  dsimp only
  rcases xp.eq_or_lt with e|e
  · have eq : z = -p := by linarith
    have rr : r = l := by rw [re, eq]; ring
    simp [eq, rr]
  have ep : (p+z) ≠ 0 := e.ne'
  have div : (r-l)/(p+z) = p-z := (div_eq_iff ep).mpr (by rw [re]; ring)
  rw [div, or_iff_right (fun x => ep x.1)]
  refine (and_iff_right ⟨e, by linarith⟩).trans ((and_iff_right (by ring)).trans
    ((and_iff_right (by ring)).trans ?_))
  rw [re, hl]
  constructor
  · intro eq
    apply mul_left_cancel₀ (show 4*(p+z) ≠ 0 by positivity)
    linear_combination -eq
  · intro eq
    rw [eq]
    ring

theorem one_hold (ha : 0 < A) (hz : z ∈ Icc (-A) A)
    (hl : m = l + gain A h) (hr : m = r + gain z 0) :
    OneHold W l r A z h ↔ W = total l r m A z h 0 0 := by
  unfold gain at hl hr
  have he : h = (r-l+z^2-A^2)/A := (eq_div_iff ha.ne').mpr (by linarith)
  unfold OneHold total
  rw [and_iff_right hz, and_iff_right he, he, hr]
  constructor
  · intro eq
    field_simp
    linear_combination -eq
  · intro eq
    rw [eq]
    field_simp
    ring

theorem two_holds (ha : 0 < A) (hm : m ∈ Icc (-V) V)
    (hl : m = l + gain A h) (hr : m = r + gain A k) :
    TwoHolds W l r A V m h k ↔ W = total l r m A A h k 0 := by
  unfold gain at hl hr
  have he : h = (m-l-A^2)/A := (eq_div_iff ha.ne').mpr (by linarith)
  have ke : k = (m-r-A^2)/A := (eq_div_iff ha.ne').mpr (by linarith)
  unfold TwoHolds total
  rw [and_iff_right hm, and_iff_right he, and_iff_right ke, he, ke]
  constructor
  · intro eq
    field_simp
    linear_combination -eq
  · intro eq
    rw [eq]
    field_simp
    ring

private lemma ramp_time (ha : 0 < A) (hp : 0 ≤ p) (pa : p ≤ A)
    (hh : 0 ≤ h) (sat : h = 0 ∨ p = A) :
    tr A 1 (gain p h) = 2*p+h := by
  simp only [tr, Jerk1D.tStar, gain, div_one]
  rcases sat with e|e
  · rw [e, mul_zero, add_zero, add_zero, ite_eq_left (by nlinarith), Real.sqrt_sq hp]
  rw [e]
  split
  · rename_i le
    have hz : h = 0 := by nlinarith
    rw [hz, mul_zero, add_zero, add_zero, Real.sqrt_sq ha.le]
  · field_simp
    ring

theorem cruise (ha : 0 < A) (hv : 0 < V)
    (hp : 0 ≤ p) (hz : 0 ≤ z) (pa : p ≤ A) (za : z ≤ A)
    (hh : 0 ≤ h) (hk : 0 ≤ k) (ph : h = 0 ∨ p = A) (zk : k = 0 ∨ z = A)
    (hl : V = l + gain p h) (hr : V = r + gain z k) :
    Cruise W l r A V c ↔ W = total l r V p z h k c := by
  unfold Cruise total
  rw [show V-l = gain p h by linarith, show V-r = gain z k by linarith,
    ramp_time ha hp pa hh ph, ramp_time ha hz za hk zk, eq_div_iff hv.ne']
  constructor <;> intro e <;> linarith

private lemma equation_iff (ha : 0 < A) (hv : 0 < V) (hs : Safe v a V A)
    (fit : Fits v a w f V A T p z h k c) :
    Equation W (base v a) (base w f) A V p z h k c ↔
      W = total (base v a) (base w f) (base v a + gain p h) p z h k c := by
  obtain ⟨⟨ap, _, pz, pa, za, hh, hk, _, ph, zk, cp, _⟩, eq, cv, cap⟩ := fit
  unfold Equation
  by_cases cz : c = 0
  swap
  · obtain ⟨lp, lz⟩ := cp.resolve_left cz
    have e := cv.resolve_left cz
    rw [ite_eq_left cz, e]
    exact cruise ha hv lp lz pa za hh hk ph zk e.symm (e.symm.trans eq)
  subst c
  rw [ite_eq_right (not_not.mpr rfl)]
  by_cases he : h = 0
  · subst h
    rw [ite_eq_left rfl]
    by_cases ke : k = 0
    · subst k
      rw [ite_eq_left rfl]
      exact no_hold pz pa za rfl eq
    rw [ite_eq_right ke]
    have ze := zk.resolve_left ke
    subst z
    rw [one_hold ha (show p ∈ Icc (-A) A from ⟨by linarith, pa⟩) eq rfl]
    unfold total
    ring_nf
  rw [ite_eq_right he]
  have pe := ph.resolve_left he
  subst p
  by_cases ke : k = 0
  · subst k
    rw [ite_eq_left rfl]
    exact one_hold ha ⟨by linarith, za⟩ rfl eq
  have ze := zk.resolve_left ke
  subst z
  rw [ite_eq_right ke]
  apply two_holds ha _ rfl eq
  refine ⟨?_, cap.resolve_left ha.not_ge |>.resolve_left ha.not_ge⟩
  have aa := abs_le.mp hs.2.1
  unfold base gain
  nlinarith [neg_le_of_abs_le hs.1, mul_nonneg ha.le hh, mul_nonneg
    (show 0 ≤ A-a by linarith) (show 0 ≤ A+a by linarith)]

theorem root_iff_upper (ha : 0 < A) (hv : 0 < V) (hs : Safe v a V A) :
    Root D v a w f V A T ↔ Upper D v a w f V A T := by
  unfold Root Upper
  refine exists_congr fun p => exists_congr fun z => exists_congr fun h =>
    exists_congr fun k => exists_congr fun c => and_congr_right fun fit => ?_
  rw [equation_iff ha hv hs fit]
  unfold total area
  constructor <;> intro e <;> linarith

end
end Trajectories.PositionJerkGeneral1D
