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
import Mathlib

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
