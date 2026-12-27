/-
docs/math.md, chapter 3, "The least time": the table of the closed form with limits per direction, at jerk limit 1.

The phase durations are eliminated from the distance of an envelope contact (`DirectionalContact`). What is left
is one row of the table for each kind of contact: `NoHold`, `OneHold` (top hold, and bottom hold with the ends
exchanged), `TwoHolds` and `Cruise`. `root_iff_upper` says that the rows are exactly the contacts, and
`root_finite` that they give finitely many durations.

The table had no row for a contact whose falling line has no length, a single rising line from `a` to `f`.
`NoHold` has it as its first case. A rising line of positive length is also a row of the mirrored axis; the case is
needed for a move of no duration (`DirectionalClosed.rest_missing`).
-/
import Mathlib.Algebra.Polynomial.Roots
import Trajectories.DirectionalContact

namespace Trajectories.PositionJerkGeneral1D

/-- The distance of a contact with peak speed `m` between the speeds `l` and `r` at acceleration zero. -/
noncomputable def total (l r m p z h k c : ℝ) :=
  ((m+l)*(2*p+h)+(m+r)*(2*z+k))/2 + m*c

end Trajectories.PositionJerkGeneral1D

namespace Trajectories.Directional

open Set PositionJerk1D
open PositionJerkGeneral1D (base offset gain area total)
noncomputable section

variable {W l r p z h k c m A B V P N v a w f T D : ℝ}

/-- The row *no holds*, for `x = p + z` in `(0, P + N]`, and before it the single rising line (`x = 0`). -/
def NoHold (W l r P N p z : ℝ) : Prop :=
  let x := p+z
  (x = 0 ∧ r = l ∧ W = 0) ∨
    (x ∈ Ioc 0 (P+N) ∧ p = (x+(r-l)/x)/2 ∧ z = (x-(r-l)/x)/2 ∧
      x^4 + 4*(l+r)*x^2 - 4*W*x - (r-l)^2 = 0)

/-- A row with one hold, at the limit `A`; the other switch `z` is at most the other limit `B`. The row *top
hold* is `OneHold W l r P N z h`, the row *bottom hold* is `OneHold W r l N P p k`. -/
def OneHold (W l r A B z h : ℝ) : Prop :=
  z ∈ Icc (-A) B ∧ h = (r-l+z^2-A^2)/A ∧
  (l+r+z^2)*(A^2+(r-l)+z^2) + 2*A*z*(2*r+z^2) - 2*A*W = 0

/-- The row *both holds*, in the speed `m` at acceleration zero. -/
def TwoHolds (W l r V P N m h k : ℝ) : Prop :=
  m ≤ V ∧ h = (m-l-P^2)/P ∧ k = (m-r-N^2)/N ∧
  (P+N)*m^2 + P*N*(P+N)*m + P*N*(P*l+N*r) - N*l^2 - P*r^2 - 2*P*N*W = 0

/-- The row *cruise at `v_max`*: the first ramp uses `P`, the last one `N`. -/
def Cruise (W l r V P N c : ℝ) : Prop :=
  c = (W - ((V+l)*tr P 1 (V-l) + (V+r)*tr N 1 (V-r))/2)/V

/-- The row of the table that belongs to the phases `p z h k c`. -/
def Equation (W l r V P N p z h k c : ℝ) : Prop :=
  if c ≠ 0 then Cruise W l r V P N c
  else if h = 0 then
    if k = 0 then NoHold W l r P N p z else OneHold W r l N P p k
  else if k = 0 then OneHold W l r P N z h
  else TwoHolds W l r V P N (l + gain p h) h k

/-- `T` is the duration of phases that fit the end states and satisfy their row of the table. -/
def Root (D v a w f V P N T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
    Equation (D + offset v a - offset w f) (base v a) (base w f) V P N p z h k c

theorem no_hold (xp : 0 ≤ p+z) (pa : p ≤ P) (za : z ≤ N)
    (hl : m = l + gain p 0) (hr : m = r + gain z 0) :
    NoHold W l r P N p z ↔ W = total l r m p z 0 0 0 := by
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

theorem one_hold (ha : 0 < A) (hz : z ∈ Icc (-A) B)
    (hl : m = l + gain A h) (hr : m = r + gain z 0) :
    OneHold W l r A B z h ↔ W = total l r m A z h 0 0 := by
  unfold gain at hl hr
  have hm : m = r + z^2 := by rw [hr]; ring
  have e1 : A*h = r + z^2 - l - A^2 := by linarith
  have he : h = (r-l+z^2-A^2)/A := (eq_div_iff ha.ne').mpr (by linarith)
  have key : 2*A * total l r m A z h 0 0 =
      (l+r+z^2)*(A^2+(r-l)+z^2) + 2*A*z*(2*r+z^2) := by
    unfold total
    rw [hm]
    linear_combination (l + r + z^2) * e1
  unfold OneHold
  rw [and_iff_right hz, and_iff_right he]
  constructor
  · intro eq
    have e2 : 2*A * W = 2*A * total l r m A z h 0 0 := by rw [key]; linarith
    exact mul_left_cancel₀ (by positivity) e2
  · intro eq
    rw [← eq] at key
    linarith

theorem two_holds (hP : 0 < P) (hN : 0 < N) (hm : m ≤ V)
    (hl : m = l + gain P h) (hr : m = r + gain N k) :
    TwoHolds W l r V P N m h k ↔ W = total l r m P N h k 0 := by
  unfold gain at hl hr
  have e1 : P*h = m - l - P^2 := by linarith
  have e2 : N*k = m - r - N^2 := by linarith
  have he : h = (m-l-P^2)/P := (eq_div_iff hP.ne').mpr (by linarith)
  have ke : k = (m-r-N^2)/N := (eq_div_iff hN.ne').mpr (by linarith)
  have key : 2*P*N * total l r m P N h k 0 =
      (P+N)*m^2 + P*N*(P+N)*m + P*N*(P*l+N*r) - N*l^2 - P*r^2 := by
    unfold total
    linear_combination (N*(m+l)) * e1 + (P*(m+r)) * e2
  unfold TwoHolds
  rw [and_iff_right hm, and_iff_right he, and_iff_right ke]
  constructor
  · intro eq
    have e3 : 2*P*N * W = 2*P*N * total l r m P N h k 0 := by rw [key]; linarith
    exact mul_left_cancel₀ (by positivity) e3
  · intro eq
    rw [← eq] at key
    linarith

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

theorem cruise (hP : 0 < P) (hN : 0 < N) (hv : 0 < V)
    (hp : 0 ≤ p) (hz : 0 ≤ z) (pa : p ≤ P) (za : z ≤ N)
    (hh : 0 ≤ h) (hk : 0 ≤ k) (ph : h = 0 ∨ p = P) (zk : k = 0 ∨ z = N)
    (hl : V = l + gain p h) (hr : V = r + gain z k) :
    Cruise W l r V P N c ↔ W = total l r V p z h k c := by
  unfold Cruise total
  rw [show V-l = gain p h by linarith, show V-r = gain z k by linarith,
    ramp_time hP hp pa hh ph, ramp_time hN hz za hk zk, eq_div_iff hv.ne']
  constructor <;> intro e <;> linarith

private lemma equation_iff (hP : 0 < P) (hN : 0 < N) (hv : 0 < V)
    (fit : Fits v a w f V P N T p z h k c) :
    Equation W (base v a) (base w f) V P N p z h k c ↔
      W = total (base v a) (base w f) (base v a + gain p h) p z h k c := by
  obtain ⟨⟨ap, fz, pz, pa, za, hh, hk, _, ph, zk, cp, _⟩, eq, cv, cap⟩ := fit
  unfold Equation
  by_cases cz : c = 0
  swap
  · obtain ⟨lp, lz⟩ := cp.resolve_left cz
    have e := cv.resolve_left cz
    rw [ite_eq_left cz, e]
    exact cruise hP hN hv lp lz pa za hh hk ph zk e.symm (e.symm.trans eq)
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
    rw [one_hold hN (show p ∈ Icc (-N) P from ⟨by linarith, pa⟩) eq rfl]
    unfold total
    ring_nf
  rw [ite_eq_right he]
  have pe := ph.resolve_left he
  subst p
  by_cases ke : k = 0
  · subst k
    rw [ite_eq_left rfl]
    exact one_hold hP ⟨by linarith, za⟩ rfl eq
  have ze := zk.resolve_left ke
  subst z
  rw [ite_eq_right ke]
  exact two_holds hP hN (cap.resolve_left hP.not_ge |>.resolve_left hN.not_ge) rfl eq

/-- **The rows of the table are exactly the envelope contacts.** -/
theorem root_iff_upper (hP : 0 < P) (hN : 0 < N) (hv : 0 < V) :
    Root D v a w f V P N T ↔ Upper D v a w f V P N T := by
  unfold Root Upper
  refine exists_congr fun p => exists_congr fun z => exists_congr fun h =>
    exists_congr fun k => exists_congr fun c => and_congr_right fun fit => ?_
  rw [equation_iff hP hN hv fit]
  unfold total area
  constructor <;> intro e <;> linarith

private lemma finite_quartic {a b c d : ℝ} :
    Set.Finite {x : ℝ | x ^ 4 + a * x ^ 3 + b * x ^ 2 + c * x + d = 0} := by
  let Q : Polynomial ℝ := Polynomial.X ^ 4 + Polynomial.C a * Polynomial.X ^ 3 +
    Polynomial.C b * Polynomial.X ^ 2 + Polynomial.C c * Polynomial.X + Polynomial.C d
  have hQ : Q ≠ 0 := by
    intro h
    have hc : Q.coeff 4 = 1 := by simp [Q]
    rw [h] at hc
    simp at hc
  refine (Polynomial.finite_setOfPred_isRoot hQ).subset ?_
  intro x hx
  have hx0 : x ^ 4 + a * x ^ 3 + b * x ^ 2 + c * x + d = 0 := hx
  show Q.IsRoot x
  simp only [Polynomial.IsRoot]
  simp [Q]
  linarith [hx0]

private lemma finite_quadratic {a b c : ℝ} (ha : a ≠ 0) :
    Set.Finite {x : ℝ | a * x ^ 2 + b * x + c = 0} := by
  let Q : Polynomial ℝ := Polynomial.C a * Polynomial.X ^ 2 +
    Polynomial.C b * Polynomial.X + Polynomial.C c
  have hQ : Q ≠ 0 := by
    intro h
    have hc : Q.coeff 2 = a := by simp [Q]
    rw [h] at hc
    simp at hc
    exact ha hc.symm
  refine (Polynomial.finite_setOfPred_isRoot hQ).subset ?_
  intro x hx
  have hx0 : a * x ^ 2 + b * x + c = 0 := hx
  show Q.IsRoot x
  simp only [Polynomial.IsRoot]
  simp [Q]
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

private lemma fits_equation_finite (hP : 0 < P) (hN : 0 < N) (hl : l = base v a)
    (hr : r = base w f) :
    Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
      Equation W l r V P N p z h k c} := by
  have hCruise : Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧ c ≠ 0 ∧
      Cruise W l r V P N c} := by
    have hfin := ((cruise_pair_finite hP (V - l)).prod
      (cruise_pair_finite hN (V - r))).image
      (fun q : (ℝ × ℝ) × (ℝ × ℝ) => 2 * (q.1.1 + q.2.1) + q.1.2 + q.2.2 +
        ((W - ((V + l) * tr P 1 (V - l) + (V + r) * tr N 1 (V - r)) / 2) / V) + f - a)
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
        ((W - ((V + l) * tr P 1 (V - l) + (V + r) * tr N 1 (V - r)) / 2) / V) + f - a = T
    rw [time]
    unfold Cruise at cr
    rw [cr]
  have hNo : Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
      c = 0 ∧ h = 0 ∧ k = 0 ∧ NoHold W l r P N p z} := by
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
  have hBottom : Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
      c = 0 ∧ h = 0 ∧ k ≠ 0 ∧ OneHold W r l N P p k} := by
    have hfin := (finite_quartic (a := 2 * N) (b := N ^ 2 + 2 * l) (c := 4 * N * l)
      (d := (r + l) * (N ^ 2 + l - r) - 2 * N * W)).image
      (fun y : ℝ => 2 * (y + N) + (l - r + y ^ 2 - N ^ 2) / N + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, oh⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc; subst hh
    have hz : z = N := zk.resolve_left hk
    obtain ⟨hpI, hkEq, hpoly⟩ := oh
    refine ⟨p, ?_, ?_⟩
    · show p ^ 4 + 2 * N * p ^ 3 + (N ^ 2 + 2 * l) * p ^ 2 + 4 * N * l * p +
          ((r + l) * (N ^ 2 + l - r) - 2 * N * W) = 0
      linear_combination hpoly
    · show 2 * (p + N) + (l - r + p ^ 2 - N ^ 2) / N + f - a = T
      rw [time, hz, hkEq]
      ring
  have hTop : Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
      c = 0 ∧ h ≠ 0 ∧ k = 0 ∧ OneHold W l r P N z h} := by
    have hfin := (finite_quartic (a := 2 * P) (b := P ^ 2 + 2 * r) (c := 4 * P * r)
      (d := (l + r) * (P ^ 2 + r - l) - 2 * P * W)).image
      (fun y : ℝ => 2 * (P + y) + (r - l + y ^ 2 - P ^ 2) / P + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, oh⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc; subst hk
    have hp : p = P := ph.resolve_left hh
    obtain ⟨hzI, hhEq, hpoly⟩ := oh
    refine ⟨z, ?_, ?_⟩
    · show z ^ 4 + 2 * P * z ^ 3 + (P ^ 2 + 2 * r) * z ^ 2 + 4 * P * r * z +
          ((l + r) * (P ^ 2 + r - l) - 2 * P * W) = 0
      linear_combination hpoly
    · show 2 * (P + z) + (r - l + z ^ 2 - P ^ 2) / P + f - a = T
      rw [time, hp, hhEq]
      ring
  have hTwo : Set.Finite {T | ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
      c = 0 ∧ h ≠ 0 ∧ k ≠ 0 ∧ TwoHolds W l r V P N (l + gain p h) h k} := by
    have hfin := (finite_quadratic (a := P + N) (b := P * N * (P + N))
      (c := P * N * (P * l + N * r) - N * l ^ 2 - P * r ^ 2 - 2 * P * N * W)
      (by positivity)).image
      (fun y : ℝ => 2 * (P + N) + (y - l - P ^ 2) / P + (y - r - N ^ 2) / N + f - a)
    refine hfin.subset ?_
    intro T hT
    obtain ⟨p, z, h, k, c, fit, hc, hh, hk, th⟩ := hT
    obtain ⟨⟨ap, fz, pz, pa, za, hh0, hk0, hc0, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    subst hc
    have hp : p = P := ph.resolve_left hh
    have hz : z = N := zk.resolve_left hk
    obtain ⟨hmI, hhEq, hkEq, hpoly⟩ := th
    refine ⟨l + gain p h, ?_, ?_⟩
    · show (P + N) * (l + gain p h) ^ 2 + P * N * (P + N) * (l + gain p h) +
          (P * N * (P * l + N * r) - N * l ^ 2 - P * r ^ 2 - 2 * P * N * W) = 0
      linear_combination hpoly
    · show 2 * (P + N) + (l + gain p h - l - P ^ 2) / P + (l + gain p h - r - N ^ 2) / N +
          f - a = T
      rw [time, ← hhEq, ← hkEq, hp, hz]
      ring
  refine (hCruise.union (hNo.union (hBottom.union (hTop.union hTwo)))).subset ?_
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

/-- The candidate times of one direction are finite: each row is a nonzero polynomial of degree at most four
in one phase variable, a fixed cruise value, or one of finitely many saturated cruise pairs. -/
theorem root_finite (hP : 0 < P) (hN : 0 < N) : Set.Finite {T | Root D v a w f V P N T} := by
  refine (fits_equation_finite (W := D + offset v a - offset w f) (l := base v a)
    (r := base w f) (V := V) hP hN rfl rfl).subset ?_
  intro T hT
  exact hT

end
end Trajectories.Directional
