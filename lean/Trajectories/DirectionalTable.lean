/-
The exact decision table for a given duration with limits per direction (docs/math.md, chapter 7). All tests use ordered
ring operations and dyadic constants. In particular no numerical square root is
needed. The same definitions run on rationals and are proved below over the reals.
-/
import Mathlib.Basic.Real.Basic
import Mathlib.Tactic.NormNum

namespace Trajectories.DirectionalTable

section Table
variable {K : Type} [Field K] [LinearOrder K] [IsStrictOrderedRing K]

def radical (q s g : K) : Bool :=
  if 0 ≤ q then if 0 ≤ s then true else decide (s*s*g ≤ q*q)
  else if 0 ≤ s then decide (q*q ≤ s*s*g) else false

def losses (q s g t h : K) : Bool :=
  decide (0 ≤ q) && radical (q*q - s*s*g - t*t*h) (-(2*s*t)) (g*h)

def flatLoss (a g : K) : K :=
  if g ≤ a*a then 0 else g*a*a + g*g

def rootLoss (a g : K) : K :=
  if g ≤ a*a then 2*a*g else 0

def cruise (Y l r V P N S : K) : ℕ :=
  let g := V-l
  let h := V-r
  let q := P*N*(6*V*S-Y) - 3*N*flatLoss P g - 3*P*flatLoss N h
  if losses q (3*N*rootLoss P g) g (3*P*rootLoss N h) h then 6 else 0

/-- Rational switches and holds with common denominator d. -/
def rational (code : ℕ) (Y l r b f V P N S d p z h : K) : ℕ :=
  let m := l*d*d + p*(p+h)
  if b*d ≤ p ∧ -(f*d) ≤ z then
    if 0 < p ∧ 0 < z ∧ V*d*d < m then cruise Y l r V P N S
    else if Y*d*d ≤ 3*((m+r*d*d)*S - (r-l)*(2*p+h)*d) then code else 0
  else 0

def top (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let g := P*S-e
  let m := l+P*P+P*S
  if b ≤ P ∧ radical (f-P) 1 g then
    if 0 < P ∧ P*P < g ∧ !radical (V-m) (2*P) g then cruise Y l r V P N S
    else if radical (3*((m+r)*S-e*(2*P+S))-Y) (-(6*g)) g then 4 else 0
  else 0

def bottom (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let g := N*S+e
  let m := l+g+N*N
  if radical (-(N+b)) 1 g ∧ -f ≤ N then
    if N*N < g ∧ 0 < N ∧ !radical (V-m) (2*N) g then cruise Y l r V P N S
    else if radical (3*((m+r)*S+e*(2*N))-Y) (-(6*g)) g then 5 else 0
  else 0

def choose (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let U := P+N
  let x := S*S/4
  if 0 ≤ S ∧ -(N*S) ≤ e ∧ e ≤ P*S then
    if S ≤ 0 then rational 1 Y l r b f V P N S 1 b (-b) 0
    else if x-N*S ≤ e ∧ e ≤ P*S-x then rational 2 Y l r b f V P N S S (x+e) (x-e) 0
    else if U*U-N*S ≤ e ∧ e ≤ P*S-U*U then
      rational 3 Y l r b f V P N S U (P*U) (N*U) (e+N*S-U*U)
    else if (P-N)*S/2 ≤ e then top Y l r b f V P N S
    else bottom Y l r b f V P N S
  else 0

def side (D v b w f V P N T : K) : ℕ :=
  let l := v-b*b/2
  let r := w-f*f/2
  choose (6*D+6*l*b-6*r*f+b*b*b-f*f*f) l r b f V P N (T+b-f)

def rows (D v b w f lo hi n p j T : K) : ℕ × ℕ :=
  let x := j*j*D
  (side (-x) (-(j*v)) (-b) (-(j*w)) (-f) (-(j*lo)) (-n) p (j*T),
   side x (j*v) b (j*w) f (j*hi) p (-n) (j*T))

end Table

/-- Exact rational evaluation gives the very same row numbers. -/
theorem rows_cast (D v b w f lo hi n p j T : ℚ) :
    rows D v b w f lo hi n p j T =
    rows (D : ℝ) v b w f lo hi n p j T := by
  have rad (x y z : ℚ) : radical (x : ℝ) y z = radical x y z := by
    unfold radical
    norm_cast
  have loss (x y z t u : ℚ) : losses (x : ℝ) y z t u = losses x y z t u := by
    unfold losses
    simp only [← Rat.cast_mul, ← Rat.cast_sub, ← Rat.cast_neg, ← Rat.cast_ofNat (α := ℝ), rad]
    norm_cast
  have flat (x y : ℚ) : flatLoss (x : ℝ) y = (flatLoss x y : ℚ) := by
    unfold flatLoss
    norm_cast
    split <;> simp
  have rt (x y : ℚ) : rootLoss (x : ℝ) y = (rootLoss x y : ℚ) := by
    unfold rootLoss
    norm_cast
    split <;> simp
  have cr (a b c d e f g : ℚ) : cruise (a : ℝ) b c d e f g = cruise a b c d e f g := by
    unfold cruise
    simp only [← Rat.cast_mul, ← Rat.cast_sub, ← Rat.cast_ofNat (α := ℝ), flat, rt, loss]
  have rat (i : ℕ) (a b c d e f g h s t u v w : ℚ) :
      rational i (a : ℝ) b c d e f g h s t u v w = rational i a b c d e f g h s t u v w := by
    unfold rational
    simp only [cr]
    norm_cast
  have up (a b c d e f g h s : ℚ) : top (a : ℝ) b c d e f g h s = top a b c d e f g h s := by
    unfold top
    simp only [← Rat.cast_mul, ← Rat.cast_add, ← Rat.cast_sub, ← Rat.cast_neg,
      ← Rat.cast_ofNat (α := ℝ), ← Rat.cast_one (α := ℝ), cr, rad]
    norm_cast
  have dn (a b c d e f g h s : ℚ) : bottom (a : ℝ) b c d e f g h s = bottom a b c d e f g h s := by
    unfold bottom
    simp only [← Rat.cast_mul, ← Rat.cast_add, ← Rat.cast_sub, ← Rat.cast_neg,
      ← Rat.cast_ofNat (α := ℝ), ← Rat.cast_one (α := ℝ), cr, rad]
    norm_cast
  have ch (a b c d e f g h s : ℚ) : choose (a : ℝ) b c d e f g h s = choose a b c d e f g h s := by
    unfold choose
    simp only [← Rat.cast_mul, ← Rat.cast_add, ← Rat.cast_div, ← Rat.cast_sub, ← Rat.cast_neg,
      ← Rat.cast_ofNat (α := ℝ), ← Rat.cast_one (α := ℝ), ← Rat.cast_zero (α := ℝ), rat, up, dn]
    norm_cast
  unfold rows side
  simp only [← Rat.cast_mul, ← Rat.cast_add, ← Rat.cast_div, ← Rat.cast_sub, ← Rat.cast_neg,
    ← Rat.cast_ofNat (α := ℝ), ch]

end Trajectories.DirectionalTable
