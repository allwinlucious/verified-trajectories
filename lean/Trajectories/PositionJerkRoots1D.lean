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

private lemma finite_quartic {a b c d : ℝ} :
    Set.Finite {x : ℝ | x ^ 4 + a * x ^ 3 + b * x ^ 2 + c * x + d = 0} := by
  let P : Polynomial ℝ := Polynomial.X ^ 4 + Polynomial.C a * Polynomial.X ^ 3 +
    Polynomial.C b * Polynomial.X ^ 2 + Polynomial.C c * Polynomial.X + Polynomial.C d
  have hP : P ≠ 0 := by
    intro h
    have hc : P.coeff 4 = 1 := by simp [P]
    rw [h] at hc
    simp at hc
  refine (Polynomial.finite_setOfPred_isRoot hP).subset ?_
  intro x hx
  have hx0 : x ^ 4 + a * x ^ 3 + b * x ^ 2 + c * x + d = 0 := hx
  show P.IsRoot x
  simp only [Polynomial.IsRoot]
  simp [P]
  linarith [hx0]

private lemma finite_quadratic {a b c : ℝ} (ha : a ≠ 0) :
    Set.Finite {x : ℝ | a * x ^ 2 + b * x + c = 0} := by
  let P : Polynomial ℝ := Polynomial.C a * Polynomial.X ^ 2 +
    Polynomial.C b * Polynomial.X + Polynomial.C c
  have hP : P ≠ 0 := by
    intro h
    have hc : P.coeff 2 = a := by simp [P]
    rw [h] at hc
    simp at hc
    exact ha hc.symm
  refine (Polynomial.finite_setOfPred_isRoot hP).subset ?_
  intro x hx
  have hx0 : a * x ^ 2 + b * x + c = 0 := hx
  show P.IsRoot x
  simp only [Polynomial.IsRoot]
  simp [P]
  linarith [hx0]

-- On a cruise leg the hold is either absent (so the switch is a square root)
-- or saturated (so the hold is forced by the gain); hence finitely many pairs.
private lemma cruise_pair_finite (ha : 0 < A) (s : ℝ) :
    Set.Finite {q : ℝ × ℝ | 0 ≤ q.1 ∧ (q.2 = 0 ∨ q.1 = A) ∧ gain q.1 q.2 = s} := by
  refine (Finset.finite_toSet {(Real.sqrt s, 0), (A, (s - A ^ 2) / A)}).subset ?_
  intro q hq
  obtain ⟨hp, hcase, hg⟩ := hq
  simp only [Finset.coe_insert, Finset.coe_singleton, Set.mem_insert_iff,
    Set.mem_singleton_iff]
  rcases hcase with hh | hh
  · have hsq : q.1 ^ 2 = s := by
      unfold gain at hg
      simpa [hh] using hg
    have h1 : q.1 = Real.sqrt s := by rw [← Real.sqrt_sq hp, hsq]
    exact Or.inl (Prod.ext h1 hh)
  · have h2 : q.2 = (s - A ^ 2) / A := by
      rw [eq_div_iff ha.ne']
      unfold gain at hg
      rw [hh] at hg
      linear_combination hg
    exact Or.inr (Prod.ext hh h2)

private lemma fits_equation_finite (ha : 0 < A) (hl : l = base v a) (hr : r = base w f) :
    Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧
      Equation W l r A V p z h k c} := by
  have hCruise : Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧ c ≠ 0 ∧
      Cruise W l r A V c} := by
    have hfin := ((cruise_pair_finite ha (V - l)).prod
      (cruise_pair_finite ha (V - r))).image
      (fun q : (ℝ × ℝ) × (ℝ × ℝ) => 2 * (q.1.1 + q.2.1) + q.1.2 + q.2.2 +
        ((W - ((V + l) * tr A 1 (V - l) + (V + r) * tr A 1 (V - r)) / 2) / V) + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, cr⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh, hk, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    have hp0 : 0 ≤ p ∧ 0 ≤ z := cp.resolve_left hc
    have hmV : base v a + gain p h = V := cv.resolve_left hc
    have hgainL : gain p h = V - l := by rw [hl]; linarith
    have hgainR : gain z k = V - r := by rw [hr]; linarith
    refine ⟨((p, h), (z, k)), ⟨⟨hp0.1, ph, hgainL⟩, ⟨hp0.2, zk, hgainR⟩⟩, ?_⟩
    show 2 * (p + z) + h + k +
        ((W - ((V + l) * tr A 1 (V - l) + (V + r) * tr A 1 (V - r)) / 2) / V) + f - a = T
    rw [time]
    unfold Cruise at cr
    rw [cr]
  have hNo : Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧
      c = 0 ∧ h = 0 ∧ k = 0 ∧ NoHold W l r A p z} := by
    have hfin := (Set.finite_singleton (f - a)).union
      ((finite_quartic (a := 0) (b := 4 * (l + r)) (c := -4 * W)
        (d := -(r - l) ^ 2)).image (fun x : ℝ => 2 * x + f - a))
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, nh⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc; subst hh; subst hk
    unfold NoHold at nh
    dsimp only at nh
    rcases nh with ⟨hx, -, -⟩ | ⟨hxI, hpe, hze, hpoly⟩
    · refine Or.inl ?_
      show T = f - a
      rw [time, hx]
      ring
    · refine Or.inr ⟨p + z, ?_, ?_⟩
      · show (p + z) ^ 4 + 0 * (p + z) ^ 3 + 4 * (l + r) * (p + z) ^ 2 +
            (-4 * W) * (p + z) + (-(r - l) ^ 2) = 0
        linear_combination hpoly
      · show 2 * (p + z) + f - a = T
        rw [time]
        ring
  have hOneSwap : Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧
      c = 0 ∧ h = 0 ∧ k ≠ 0 ∧ OneHold W r l A p k} := by
    have hfin := (finite_quartic (a := 2 * A) (b := A ^ 2 + 2 * l) (c := 4 * A * l)
      (d := (r + l) * (A ^ 2 + l - r) - 2 * A * W)).image
      (fun y : ℝ => 2 * (y + A) + (l - r + y ^ 2 - A ^ 2) / A + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, oh⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc; subst hh
    have hz : z = A := zk.resolve_left hk
    obtain ⟨hpI, hkEq, hpoly⟩ := oh
    refine ⟨p, ?_, ?_⟩
    · show p ^ 4 + 2 * A * p ^ 3 + (A ^ 2 + 2 * l) * p ^ 2 + 4 * A * l * p +
          ((r + l) * (A ^ 2 + l - r) - 2 * A * W) = 0
      linear_combination hpoly
    · show 2 * (p + A) + (l - r + p ^ 2 - A ^ 2) / A + f - a = T
      rw [time, hz, hkEq]
      ring
  have hOne : Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧
      c = 0 ∧ h ≠ 0 ∧ k = 0 ∧ OneHold W l r A z h} := by
    have hfin := (finite_quartic (a := 2 * A) (b := A ^ 2 + 2 * r) (c := 4 * A * r)
      (d := (l + r) * (A ^ 2 + r - l) - 2 * A * W)).image
      (fun y : ℝ => 2 * (A + y) + (r - l + y ^ 2 - A ^ 2) / A + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, oh⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc; subst hk
    have hp : p = A := ph.resolve_left hh
    obtain ⟨hzI, hhEq, hpoly⟩ := oh
    refine ⟨z, ?_, ?_⟩
    · show z ^ 4 + 2 * A * z ^ 3 + (A ^ 2 + 2 * r) * z ^ 2 + 4 * A * r * z +
          ((l + r) * (A ^ 2 + r - l) - 2 * A * W) = 0
      linear_combination hpoly
    · show 2 * (A + z) + (r - l + z ^ 2 - A ^ 2) / A + f - a = T
      rw [time, hp, hhEq]
      ring
  have hTwo : Set.Finite {T | ∃ p z h k c, Fits v a w f V A T p z h k c ∧
      c = 0 ∧ h ≠ 0 ∧ k ≠ 0 ∧ TwoHolds W l r A V (l + gain p h) h k} := by
    have hfin := (finite_quadratic (a := 2) (b := 2 * A ^ 2)
      (c := A ^ 2 * (l + r) - l ^ 2 - r ^ 2 - 2 * A * W) (by norm_num)).image
      (fun y : ℝ => 4 * A + (y - l - A ^ 2) / A + (y - r - A ^ 2) / A + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, th⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc
    have hp : p = A := ph.resolve_left hh
    have hz : z = A := zk.resolve_left hk
    obtain ⟨hmI, hhEq, hkEq, hpoly⟩ := th
    refine ⟨l + gain p h, ?_, ?_⟩
    · show 2 * (l + gain p h) ^ 2 + 2 * A ^ 2 * (l + gain p h) +
          (A ^ 2 * (l + r) - l ^ 2 - r ^ 2 - 2 * A * W) = 0
      linear_combination hpoly
    · show 4 * A + (l + gain p h - l - A ^ 2) / A + (l + gain p h - r - A ^ 2) / A +
          f - a = T
      rw [time, ← hhEq, ← hkEq, hp, hz]
      ring
  refine (hCruise.union (hNo.union (hOneSwap.union (hOne.union hTwo)))).subset ?_
  intro T hT
  obtain ⟨p, z, h, k, c, fit, eq⟩ := hT
  by_cases hc : c ≠ 0
  · refine Or.inl ⟨p, z, h, k, c, fit, hc, ?_⟩
    unfold Equation at eq
    rwa [ite_eq_left hc] at eq
  · have hc0 : c = 0 := by simpa using hc
    subst hc0
    by_cases hh : h = 0
    · subst hh
      by_cases hk : k = 0
      · subst hk
        refine Or.inr (Or.inl ⟨p, z, 0, 0, 0, fit, rfl, rfl, rfl, ?_⟩)
        unfold Equation at eq
        rwa [ite_eq_right hc, ite_eq_left rfl, ite_eq_left rfl] at eq
      · refine Or.inr (Or.inr (Or.inl ⟨p, z, 0, k, 0, fit, rfl, rfl, hk, ?_⟩))
        unfold Equation at eq
        rwa [ite_eq_right hc, ite_eq_left rfl, ite_eq_right hk] at eq
    · by_cases hk : k = 0
      · subst hk
        refine Or.inr (Or.inr (Or.inr (Or.inl ⟨p, z, h, 0, 0, fit, rfl, hh, rfl, ?_⟩)))
        unfold Equation at eq
        rwa [ite_eq_right hc, ite_eq_right hh, ite_eq_left rfl] at eq
      · refine Or.inr (Or.inr (Or.inr (Or.inr ⟨p, z, h, k, 0, fit, rfl, hh, hk, ?_⟩)))
        unfold Equation at eq
        rwa [ite_eq_right hc, ite_eq_right hh, ite_eq_right hk] at eq

/-- The candidate times of one direction are finite: each contact branch is
a nonzero polynomial of degree at most four in one phase variable, a fixed
cruise value, or one of finitely many saturated cruise pairs. -/
theorem root_finite (ha : 0 < A) : Set.Finite {T | Root D v a w f V A T} := by
  refine (fits_equation_finite (W := D + offset v a - offset w f) (l := base v a)
    (r := base w f) (V := V) ha rfl rfl).subset ?_
  intro T hT
  exact hT

end
end Trajectories.PositionJerkGeneral1D
