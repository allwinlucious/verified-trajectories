/-
A complete ordered field without type classes, for the translation to AnTT.

Rattle's Lean-to-AnTT translator turns Mathlib's `ℝ` into a translated copy of Mathlib's real numbers. The
Rattle crates state their contracts over AnTT's own Dedekind reals, which are another type. A theorem can
cross from one to the other if its statement names nothing of Mathlib: it takes any type `R` with a zero, a
one, an addition, a multiplication, a negation and an order as plain arguments, and the laws of a complete
ordered field as hypotheses. AnTT's reals meet those laws with lemmas that its library already has.

This file proves that such an `R` is the reals (`exists_same`), and gives the lemmas that carry a statement
from `ℝ` to `R`. A solver's file then states its theorem once more over `R` (`Velocity1D.model`), and that
statement is the one that is translated.

The method and the list of laws are those of the Generalized Riemann Hypothesis example that ships with
Rattle (`antt/mathlib/grh/Bridge.lean`, Copyright 2026 Anthropic PBC, Apache-2.0), so that the same AnTT
lemmas discharge them. `linearOrder`, `exists_orderHom` and `exists_same` follow that file closely.
-/
import Mathlib.Algebra.Field.MinimalAxioms
import Mathlib.Algebra.Order.CompleteField
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic

namespace Trajectories.Model

universe u

/-- Inverse maps between a bare ordered field and the reals that keep the operations and the order. -/
structure Same {R : Type u} (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (φ : R → ℝ) (ψ : ℝ → R) : Prop where
  map_zero : φ zero = 0
  map_one : φ one = 1
  map_add : ∀ x y, φ (add x y) = φ x + φ y
  map_mul : ∀ x y, φ (mul x y) = φ x * φ y
  map_neg : ∀ x, φ (neg x) = -φ x
  map_le : ∀ x y, le x y ↔ φ x ≤ φ y
  right : ∀ y, φ (ψ y) = y
  left : ∀ x, ψ (φ x) = x

/-! ### A complete ordered field is the reals -/

/-- An ordered field in the sense of the two laws below is strictly ordered. -/
theorem strictOrdered {K : Type u} [Field K] [LinearOrder K]
    (hadd : ∀ x y z : K, x ≤ y → x + z ≤ y + z) (hmul : ∀ x y : K, 0 ≤ x → 0 ≤ y → 0 ≤ x * y) :
    IsStrictOrderedRing K := by
  have : IsOrderedAddMonoid K := { add_le_add_left := fun a b h c => hadd a b c h }
  have : ZeroLEOneClass K := ⟨(le_total (0 : K) 1).elim id fun h => by
    have h3 := hmul (-1) (-1) (neg_nonneg.2 h) (neg_nonneg.2 h)
    rwa [neg_mul_neg, mul_one] at h3⟩
  exact IsStrictOrderedRing.of_mul_pos fun a b ha hb =>
    lt_of_le_of_ne (hmul a b ha.le hb.le) (mul_ne_zero ha.ne' hb.ne').symm

/-- With least upper bounds, the natural numbers are not bounded. -/
theorem archimedean {K : Type u} [Field K] [LinearOrder K] [IsStrictOrderedRing K]
    (lub : ∀ S : K → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → x ≤ c) →
      ∃ m, (∀ x, S x → x ≤ m) ∧ ∀ c, (∀ x, S x → x ≤ c) → m ≤ c) : Archimedean K := by
  refine archimedean_iff_nat_lt.2 fun x => ?_
  by_contra hx
  have hbound : ∀ y : K, (∃ n : ℕ, (n : K) = y) → y ≤ x := by
    rintro y ⟨n, rfl⟩
    exact not_lt.1 fun h => hx ⟨n, h⟩
  obtain ⟨m, hm, hleast⟩ := lub (fun y => ∃ n : ℕ, (n : K) = y) ⟨0, 0, Nat.cast_zero⟩ ⟨x, hbound⟩
  have hless : m ≤ m - 1 := hleast _ (by
    rintro y ⟨n, rfl⟩
    have h := hm _ ⟨n + 1, rfl⟩
    push_cast at h
    linarith)
  linarith

/-- A map into the reals that keeps the order and the rational numbers reaches every real, if its domain
has least upper bounds. -/
theorem surjective {K : Type u} [Field K] [LinearOrder K]
    (lub : ∀ S : K → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → x ≤ c) →
      ∃ m, (∀ x, S x → x ≤ m) ∧ ∀ c, (∀ x, S x → x ≤ c) → m ≤ c)
    (φ : K → ℝ) (hle : ∀ x y, x ≤ y ↔ φ x ≤ φ y) (hq : ∀ q : ℚ, φ (q : K) = (q : ℝ)) (y : ℝ) :
    ∃ x, φ x = y := by
  obtain ⟨q₀, hq₀⟩ := exists_rat_lt y
  obtain ⟨q₁, hq₁⟩ := exists_rat_gt y
  -- the least upper bound of what `φ` sends to `y` or below
  obtain ⟨m, hm, hleast⟩ := lub (fun x => φ x ≤ y) ⟨(q₀ : K), (hq q₀).le.trans hq₀.le⟩
    ⟨(q₁ : K), fun x (hx : φ x ≤ y) => (hle _ _).2 ((hx.trans hq₁.le).trans (hq q₁).ge)⟩
  refine ⟨m, le_antisymm (not_lt.1 fun h => ?_) (not_lt.1 fun h => ?_)⟩
  · obtain ⟨q, hyq, hqm⟩ := exists_rat_btwn h
    have h1 : m ≤ (q : K) :=
      hleast _ fun x (hx : φ x ≤ y) => (hle _ _).2 ((hx.trans hyq.le).trans (hq q).ge)
    have h2 := (hle _ _).1 h1
    rw [hq] at h2
    linarith
  · obtain ⟨q, hmq, hqy⟩ := exists_rat_btwn h
    have h1 : (q : K) ≤ m := hm _ ((hq q).le.trans hqy.le)
    have h2 := (hle _ _).1 h1
    rw [hq] at h2
    linarith

/-- An Archimedean ordered field maps into the reals, keeping the operations and the order. -/
theorem exists_orderHom (K : Type u) [Field K] [LinearOrder K] [IsStrictOrderedRing K] [Archimedean K] :
    ∃ φ : K →+* ℝ, ∀ x y, x ≤ y ↔ φ x ≤ φ y :=
  ⟨(ConditionallyCompleteLinearOrderedField.inducedOrderRingHom K ℝ).toRingHom, fun _ _ =>
    (((ConditionallyCompleteLinearOrderedField.inducedOrderRingHom K ℝ).monotone'.strictMono_of_injective
      (RingHom.injective _)).le_iff_le).symm⟩

/-- A field with a linear order, the two laws that join them and least upper bounds is the reals. -/
theorem same_of_field {K : Type u} [Field K] [LinearOrder K]
    (hadd : ∀ x y z : K, x ≤ y → x + z ≤ y + z) (hmul : ∀ x y : K, 0 ≤ x → 0 ≤ y → 0 ≤ x * y)
    (lub : ∀ S : K → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → x ≤ c) →
      ∃ m, (∀ x, S x → x ≤ m) ∧ ∀ c, (∀ x, S x → x ≤ c) → m ≤ c) :
    ∃ φ ψ, Same (0 : K) 1 (fun x y => x + y) (fun x y => x * y) (fun x => -x) (fun x y => x ≤ y) φ ψ := by
  have := strictOrdered hadd hmul
  have := archimedean lub
  obtain ⟨φ, hle⟩ := exists_orderHom K
  choose ψ hψ using surjective lub φ hle (map_ratCast φ)
  exact ⟨φ, ψ, φ.map_zero, φ.map_one, φ.map_add, φ.map_mul, φ.map_neg, hle, hψ,
    fun x => φ.injective (hψ (φ x))⟩

/-- A bare total order as a linear order. -/
@[reducible] noncomputable def linearOrder {R : Type u} (le : R → R → Prop)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x) :
    LinearOrder R where
  le := le
  le_refl := le_refl
  le_trans := le_trans
  le_antisymm := le_antisymm
  le_total := le_total
  toDecidableLE := Classical.decRel _

/-- An inverse that is defined everywhere, from one that merely exists away from zero. -/
theorem exists_inv {R : Type u} (zero one : R) (mul : R → R → R)
    (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one) :
    ∃ i : R → R, ∀ x, (¬ x = zero → mul x (i x) = one) ∧ (x = zero → i x = zero) := by
  classical
  have h : ∀ x, ∃ y, (¬ x = zero → mul x y = one) ∧ (x = zero → y = zero) := fun x => by
    by_cases hx : x = zero
    · exact ⟨zero, fun h' => absurd hx h', fun _ => rfl⟩
    · obtain ⟨y, hy⟩ := inv x hx
      exact ⟨y, fun _ => hy, fun h' => absurd h' hx⟩
  choose i hi using h
  exact ⟨i, hi⟩

/-- **A complete ordered field is the reals.** The field is given by its operations and its order alone, and
the laws are the ones that AnTT's library proves of its reals. -/
theorem exists_same (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (add_assoc : ∀ x y z, add (add x y) z = add x (add y z)) (add_comm : ∀ x y, add x y = add y x)
    (add_zero : ∀ x, add x zero = x) (add_neg : ∀ x, add x (neg x) = zero)
    (mul_assoc : ∀ x y z, mul (mul x y) z = mul x (mul y z)) (mul_comm : ∀ x y, mul x y = mul y x)
    (mul_one : ∀ x, mul x one = x) (mul_add : ∀ x y z, mul x (add y z) = add (mul x y) (mul x z))
    (zero_ne_one : ¬ zero = one) (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x)
    (add_le_add : ∀ x y z, le x y → le (add x z) (add y z))
    (mul_nonneg : ∀ x y, le zero x → le zero y → le zero (mul x y))
    (lub : ∀ S : R → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → le x c) →
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c) :
    ∃ φ ψ, Same zero one add mul neg le φ ψ :=
  (exists_inv zero one mul inv).elim fun i hi =>
    @same_of_field R
      (@Field.ofMinimalAxioms R ⟨add⟩ ⟨mul⟩ ⟨neg⟩ ⟨i⟩ ⟨zero⟩ ⟨one⟩ add_assoc
        (fun x => (add_comm zero x).trans (add_zero x)) (fun x => (add_comm (neg x) x).trans (add_neg x))
        mul_assoc mul_comm (fun x => (mul_comm one x).trans (mul_one x)) (fun x => (hi x).1)
        ((hi zero).2 rfl) mul_add ⟨zero, one, zero_ne_one⟩)
      (linearOrder le le_refl le_trans le_antisymm le_total) add_le_add mul_nonneg lub

/-! ### Carrying a statement along the two maps -/

namespace Same

variable {R : Type u} {zero one : R} {add mul : R → R → R} {neg : R → R} {le : R → R → Prop}
  {φ : R → ℝ} {ψ : ℝ → R}

theorem inj (I : Same zero one add mul neg le φ ψ) {x y : R} (h : φ x = φ y) : x = y := by
  rw [← I.left x, h, I.left]

theorem map_sub (I : Same zero one add mul neg le φ ψ) (x y : R) :
    φ (add x (neg y)) = φ x - φ y := by
  rw [I.map_add, I.map_neg, sub_eq_add_neg]

/-- `0 ≤ x` in the reals, from the same in `R`. -/
theorem nonneg (I : Same zero one add mul neg le φ ψ) {x : R} (h : le zero x) : 0 ≤ φ x := by
  have h' := (I.map_le zero x).1 h
  rwa [I.map_zero] at h'

/-- `0 ≤ x` in `R`, from the same in the reals. -/
theorem of_nonneg (I : Same zero one add mul neg le φ ψ) {x : R} (h : 0 ≤ φ x) : le zero x :=
  (I.map_le zero x).2 (by rw [I.map_zero]; exact h)

/-- `0 < x`, which a bare order says as `¬ x ≤ 0`. -/
theorem pos (I : Same zero one add mul neg le φ ψ) {x : R} (h : ¬ le x zero) : 0 < φ x := by
  have h' := (I.map_le x zero).not.1 h
  rw [I.map_zero] at h'
  exact not_le.1 h'

/-- `x < 0`, which a bare order says as `¬ 0 ≤ x`. -/
theorem neg' (I : Same zero one add mul neg le φ ψ) {x : R} (h : ¬ le zero x) : φ x < 0 := by
  have h' := (I.map_le zero x).not.1 h
  rw [I.map_zero] at h'
  exact not_le.1 h'

/-- An order between two reals, said in `R` of the points that `ψ` sends them to. -/
theorem le_inv (I : Same zero one add mul neg le φ ψ) {x y : ℝ} (h : x ≤ y) : le (ψ x) (ψ y) :=
  (I.map_le _ _).2 (by rw [I.right, I.right]; exact h)

theorem inv_zero (I : Same zero one add mul neg le φ ψ) : ψ 0 = zero := by
  rw [← I.map_zero, I.left]

end Same

end Trajectories.Model

namespace Trajectories.PositionJerk1D

open MeasureTheory intervalIntegral Set

variable {T jMax : ℝ} {a : ℝ → ℝ}

lemma continuousOn_of_jerk (hj : 0 ≤ jMax)
    (hl : ∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ jMax * |s - r|) :
    ContinuousOn a (Icc 0 T) := by
  have h : LipschitzOnWith ⟨jMax, hj⟩ a (Icc 0 T) :=
    LipschitzOnWith.of_dist_le_mul fun s hs r hr => by
      simp only [Real.dist_eq]
      exact hl r hr s hs
  exact h.continuousOn

lemma integrableOn_segment (hc : ContinuousOn a (Icc 0 T))
    {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T) :
    IntervalIntegrable a volume r s :=
  (hc.mono (by rw [uIcc_of_le hrs]; exact Icc_subset_Icc hr hs)).intervalIntegrable

/-- `v` is a primitive of `a` on `[0, T]`, said by the order alone: between any two times, `v` changes by at
least the least and at most the greatest value of `a` there, times the time between them. -/
def Primitive (T : ℝ) (a v : ℝ → ℝ) : Prop :=
  ∀ x y, 0 ≤ x → x ≤ y → y ≤ T → ∀ m M, (∀ s, x ≤ s → s ≤ y → m ≤ a s ∧ a s ≤ M) →
    m * (y - x) ≤ v y - v x ∧ v y - v x ≤ M * (y - x)

/-- A function that changes by at most a multiple of the square of the step is constant. -/
lemma eq_of_sq_bound {w : ℝ → ℝ} {C t : ℝ} (ht : 0 ≤ t)
    (H : ∀ x y, 0 ≤ x → x ≤ y → y ≤ t → |w y - w x| ≤ C * (y - x) ^ 2) : w t = w 0 := by
  have hC : 0 ≤ C * t ^ 2 := by
    have h := H 0 t le_rfl ht le_rfl
    rw [sub_zero] at h
    exact (abs_nonneg _).trans h
  have key : ∀ n : ℕ, 0 < n → |w t - w 0| ≤ C * t ^ 2 / n := by
    intro n hn
    have hn' : (0 : ℝ) < n := Nat.cast_pos.2 hn
    let f : ℕ → ℝ := fun k => w (t * k / n)
    have hfn : f n = w t := by
      show w (t * (n : ℝ) / n) = w t
      rw [mul_div_assoc, div_self hn'.ne', mul_one]
    have hf0 : f 0 = w 0 := by
      show w (t * ((0 : ℕ) : ℝ) / n) = w 0
      rw [Nat.cast_zero, mul_zero, zero_div]
    have hstep : ∀ k ∈ Finset.range n, |f (k + 1) - f k| ≤ C * (t / n) ^ 2 := by
      intro k hk
      have e1 : ((k + 1 : ℕ) : ℝ) = (k : ℝ) + 1 := Nat.cast_succ k
      have hk' : (k : ℝ) + 1 ≤ n := by
        rw [← e1]
        exact_mod_cast Nat.succ_le_of_lt (Finset.mem_range.1 hk)
      have hk0 : (0 : ℝ) ≤ k := Nat.cast_nonneg k
      have h1 : 0 ≤ t * (k : ℝ) / n := div_nonneg (mul_nonneg ht hk0) hn'.le
      have h2 : t * (k : ℝ) / n ≤ t * ((k : ℝ) + 1) / n :=
        div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left (by linarith) ht) hn'.le
      have h3 : t * ((k : ℝ) + 1) / n ≤ t := by
        rw [div_le_iff₀ hn']
        exact mul_le_mul_of_nonneg_left hk' ht
      have h4 := H _ _ h1 h2 h3
      have e2 : t * ((k : ℝ) + 1) / n - t * (k : ℝ) / n = t / n := by
        rw [← sub_div]
        congr 1
        ring
      rw [e2] at h4
      show |w (t * ((k + 1 : ℕ) : ℝ) / n) - w (t * (k : ℝ) / n)| ≤ C * (t / n) ^ 2
      rw [e1]
      exact h4
    have hsum : ∑ k ∈ Finset.range n, (f (k + 1) - f k) = w t - w 0 := by
      rw [Finset.sum_range_sub, hfn, hf0]
    have hconst : ∑ _k ∈ Finset.range n, C * (t / n) ^ 2 = C * t ^ 2 / n := by
      rw [Finset.sum_const, Finset.card_range, nsmul_eq_mul]
      field_simp
    calc |w t - w 0| = |∑ k ∈ Finset.range n, (f (k + 1) - f k)| := by rw [hsum]
      _ ≤ ∑ k ∈ Finset.range n, |f (k + 1) - f k| := Finset.abs_sum_le_sum_abs _ _
      _ ≤ ∑ _k ∈ Finset.range n, C * (t / n) ^ 2 := Finset.sum_le_sum hstep
      _ = C * t ^ 2 / n := hconst
  have h0 : |w t - w 0| ≤ 0 := by
    by_contra hpos
    rw [not_le] at hpos
    obtain ⟨n, hn⟩ := exists_nat_gt (C * t ^ 2 / |w t - w 0|)
    have hq : 0 ≤ C * t ^ 2 / |w t - w 0| := div_nonneg hC hpos.le
    have hn' : (0 : ℝ) < n := lt_of_le_of_lt hq hn
    have hk := key n (Nat.cast_pos.1 hn')
    rw [div_lt_iff₀ hpos] at hn
    rw [le_div_iff₀ hn'] at hk
    nlinarith
  exact sub_eq_zero.1 (abs_nonpos_iff.1 h0)

/-- A two-sided bound on the change of `a` between ordered times is a bound on its absolute value. -/
lemma lip_abs {j : ℝ}
    (h : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(j * (s - r)) ≤ a s - a r ∧ a s - a r ≤ j * (s - r)) :
    ∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r| := by
  intro r hr s hs
  rcases le_total r s with hrs | hsr
  · rw [abs_of_nonneg (sub_nonneg.2 hrs)]
    exact abs_le.2 (h r s hr.1 hrs hs.2)
  · rw [abs_sub_comm (a s) (a r), abs_sub_comm s r, abs_of_nonneg (sub_nonneg.2 hsr)]
    exact abs_le.2 (h s r hs.1 hsr hr.2)

/-- The integral of a continuous function is a primitive of it. -/
lemma primitive_integral {f : ℝ → ℝ} (hc : ContinuousOn f (Icc 0 T)) :
    Primitive T f (fun t => ∫ s in (0)..t, f s) := by
  intro x y hx hxy hy m M hb
  have int := integrableOn_segment hc hx hxy hy
  have hsplit := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl hx (hxy.trans hy)) int
  have hup : ∫ s in x..y, f s ≤ ∫ _ in x..y, M :=
    integral_mono_on hxy int intervalIntegrable_const fun s hs => (hb s hs.1 hs.2).2
  have hlo : ∫ _ in x..y, m ≤ ∫ s in x..y, f s :=
    integral_mono_on hxy intervalIntegrable_const int fun s hs => (hb s hs.1 hs.2).1
  simp only [intervalIntegral.integral_const, smul_eq_mul] at hup hlo
  show m * (y - x) ≤ (∫ s in (0)..y, f s) - (∫ s in (0)..x, f s) ∧
    (∫ s in (0)..y, f s) - (∫ s in (0)..x, f s) ≤ M * (y - x)
  constructor <;> linarith

/-- A primitive, in the sense of `Primitive`, of a function with a bounded rate of change is its integral. -/
lemma Primitive.eq_integral {j : ℝ} {v : ℝ → ℝ} (hj : 0 ≤ j)
    (hlip : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(j * (s - r)) ≤ a s - a r ∧ a s - a r ≤ j * (s - r))
    (h : Primitive T a v) {t : ℝ} (ht0 : 0 ≤ t) (htT : t ≤ T) :
    v t - v 0 = ∫ s in (0)..t, a s := by
  have hc : ContinuousOn a (Icc 0 T) := continuousOn_of_jerk hj (lip_abs hlip)
  let w : ℝ → ℝ := fun x => v x - ∫ s in (0)..x, a s
  have H : ∀ x y, 0 ≤ x → x ≤ y → y ≤ t → |w y - w x| ≤ 2 * j * (y - x) ^ 2 := by
    intro x y hx hxy hy
    have hyT := hy.trans htT
    have hb : ∀ s, x ≤ s → s ≤ y → a x - j * (y - x) ≤ a s ∧ a s ≤ a x + j * (y - x) := by
      intro s hxs hsy
      obtain ⟨l, u⟩ := hlip x s hx hxs (hsy.trans hyT)
      have hjs : j * (s - x) ≤ j * (y - x) := mul_le_mul_of_nonneg_left (by linarith) hj
      constructor <;> linarith
    obtain ⟨pl, pu⟩ := h x y hx hxy hyT _ _ hb
    have int := integrableOn_segment hc hx hxy hyT
    have hsplit := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl hx (hxy.trans hyT)) int
    have hup : ∫ s in x..y, a s ≤ ∫ _ in x..y, (a x + j * (y - x)) :=
      integral_mono_on hxy int intervalIntegrable_const fun s hs => (hb s hs.1 hs.2).2
    have hlo : ∫ _ in x..y, (a x - j * (y - x)) ≤ ∫ s in x..y, a s :=
      integral_mono_on hxy intervalIntegrable_const int fun s hs => (hb s hs.1 hs.2).1
    simp only [intervalIntegral.integral_const, smul_eq_mul] at hup hlo
    show |v y - (∫ s in (0)..y, a s) - (v x - ∫ s in (0)..x, a s)| ≤ 2 * j * (y - x) ^ 2
    rw [abs_le]
    constructor <;> nlinarith [pl, pu, hup, hlo, hsplit]
  have e0 : w t = w 0 := eq_of_sq_bound ht0 H
  have e : v t - (∫ s in (0)..t, a s) = v 0 - ∫ s in (0)..(0 : ℝ), a s := e0
  rw [intervalIntegral.integral_same] at e
  linarith

section Field

universe u

variable {R : Type u} {zero one : R} {add mul : R → R → R} {neg : R → R} {le : R → R → Prop}
  {φ : R → ℝ} {ψ : ℝ → R}

/-- `Primitive` in a field given by its operations. -/
def PrimitiveIn (zero : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop) (T : R)
    (f g : R → R) : Prop :=
  ∀ x y, le zero x → le x y → le y T → ∀ m M, (∀ s, le x s → le s y → le m (f s) ∧ le (f s) M) →
    le (mul m (add y (neg x))) (add (g y) (neg (g x))) ∧
    le (add (g y) (neg (g x))) (mul M (add y (neg x)))

theorem primitiveIn_iff (I : Model.Same zero one add mul neg le φ ψ) {T : R} {f g : R → R} :
    PrimitiveIn zero add mul neg le T f g ↔
      Primitive (φ T) (fun x => φ (f (ψ x))) (fun x => φ (g (ψ x))) := by
  constructor
  · intro H x y hx hxy hy m M hb
    have hx' : le zero (ψ x) := by
      have h := I.le_inv hx
      rwa [I.inv_zero] at h
    have hy' : le (ψ y) T := (I.map_le _ _).2 (by rw [I.right]; exact hy)
    have hb' : ∀ s, le (ψ x) s → le s (ψ y) → le (ψ m) (f s) ∧ le (f s) (ψ M) := by
      intro s hxs hsy
      have h1 := (I.map_le _ _).1 hxs
      have h2 := (I.map_le _ _).1 hsy
      rw [I.right] at h1 h2
      have h3 := hb (φ s) h1 h2
      simp only [I.left] at h3
      exact ⟨(I.map_le _ _).2 (by rw [I.right]; exact h3.1),
        (I.map_le _ _).2 (by rw [I.right]; exact h3.2)⟩
    obtain ⟨k1, k2⟩ := H (ψ x) (ψ y) hx' (I.le_inv hxy) hy' (ψ m) (ψ M) hb'
    have k1' := (I.map_le _ _).1 k1
    have k2' := (I.map_le _ _).1 k2
    rw [I.map_mul, I.map_sub, I.map_sub, I.right, I.right, I.right] at k1' k2'
    exact ⟨k1', k2'⟩
  · intro P x y hx hxy hy m M hb
    have hb' : ∀ s, φ x ≤ s → s ≤ φ y → φ m ≤ φ (f (ψ s)) ∧ φ (f (ψ s)) ≤ φ M := by
      intro s hxs hsy
      have h3 := hb (ψ s) ((I.map_le _ _).2 (by rw [I.right]; exact hxs))
        ((I.map_le _ _).2 (by rw [I.right]; exact hsy))
      exact ⟨(I.map_le _ _).1 h3.1, (I.map_le _ _).1 h3.2⟩
    obtain ⟨k1, k2⟩ := P (φ x) (φ y) (I.nonneg hx) ((I.map_le _ _).1 hxy) ((I.map_le _ _).1 hy)
      (φ m) (φ M) hb'
    simp only [I.left] at k1 k2
    constructor
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub]
      exact k1
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub]
      exact k2

end Field

end Trajectories.PositionJerk1D
