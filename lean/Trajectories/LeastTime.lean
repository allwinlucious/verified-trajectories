/-
docs/math.md, chapter 3, "The least time" and "One check of the least time": what a few evaluations beside an answer
prove, at jerk limit 1 (`units_iff` has the other jerk limits) and with equal limits in both directions.

No motion is shorter than a level that misses its target, if the first level and the crest miss it too:
`nothing_earlier`, and past a gap `nothing_earlier_gap`. The crest is in closed form (`held_crest`, `free_crest`,
`clear_closed`), or any level near it will do (`clear_probe`). `root_least`, and before the crest `root_least_early`:
the first root is the least time. `first_le`, `first_answer`: nothing is shorter than the first motion. `root_near`: a
computed value near zero is near the root, with the four polynomials of the levels and lower bounds of their slopes.
-/
import Trajectories.Blocked

namespace Trajectories.LeastTime

open Set
open PositionJerkState1D (BoundaryMotion)
open PositionJerkGeneral1D FixedDuration

noncomputable section

variable {A l r y u b e : ℝ}

/-! ### The row of a level -/

/-- The speed that the phases after the peak speed shed at the level `y`. -/
def fall (A y : ℝ) : ℝ := gain (min A y) (max 0 (y-A))

/-- The first switch of the level `y`, for `e = r - l`. -/
def peak (A e y : ℝ) : ℝ := (ramp A (e + fall A y)).1

/-- The first hold of the level `y`. -/
def hold (A e y : ℝ) : ℝ := (ramp A (e + fall A y)).2

/-- The duration of the level `y` without a cruise, less `f - a`. -/
def time (A e y : ℝ) : ℝ := 2*(peak A e y + min A y) + hold A e y + max 0 (y-A)

/-- Twice the way of the level `y` without a cruise, to be compared with `goal`. -/
def way (A l r y : ℝ) : ℝ :=
  let m := r + fall A y
  (m+l)*(2*peak A (r-l) y + hold A (r-l) y) + (m+r)*(2*min A y + max 0 (y-A))

/-- The waiting speed of the level `y`: `way` changes by twice this for each unit of `time`. -/
def wait (A l r y : ℝ) : ℝ := r + fall A y + peak A (r-l) y * min A y/2

/-- The levels up to which the waiting speed falls. -/
def Early (A e y : ℝ) : Prop :=
  (A^2 ≤ e + y^2 ∧ 4*y ≤ -A) ∨ (e + y^2 ≤ A^2 ∧ y ≤ 0 ∧ e^2 ≤ 12*y^2*(y^2+e))

/-- The levels from which on the waiting speed grows. -/
def Late (A e y : ℝ) : Prop :=
  (A^2 ≤ e + y^2 ∧ -A ≤ 4*y) ∨ (e + y^2 ≤ A^2 ∧ (0 ≤ y ∨ 12*y^2*(y^2+e) ≤ e^2))

theorem early_or_late (A e y : ℝ) : Early A e y ∨ Late A e y := by
  unfold Early Late
  rcases le_total (A^2) (e+y^2) with h | h
  · rcases le_total (4*y) (-A) with k | k
    · exact .inl (.inl ⟨h, k⟩)
    · exact .inr (.inl ⟨h, k⟩)
  · rcases le_total y 0 with k | k
    · rcases le_total (e^2) (12*y^2*(y^2+e)) with q | q
      · exact .inl (.inr ⟨h, k, q⟩)
      · exact .inr (.inr ⟨h, .inr q⟩)
    · exact .inr (.inr ⟨h, .inl k⟩)

lemma fall_low (h : y ≤ A) : fall A y = y^2 := by
  unfold fall gain
  rw [min_eq_right h, max_eq_left (by linarith)]; ring

private lemma row_free (ha : 0 < A) (h : y ≤ A) (g : e + y^2 ≤ A^2) :
    peak A e y = √(e+y^2) ∧ hold A e y = 0 := by
  unfold peak hold
  rw [fall_low h, Blocked.ramp_low ha g]; exact ⟨rfl, rfl⟩

private lemma row_held (ha : 0 < A) (h : y ≤ A) (g : A^2 ≤ e + y^2) :
    peak A e y = A ∧ hold A e y = (e+y^2)/A - A := by
  unfold peak hold
  rw [fall_low h, Blocked.ramp_high ha g]; exact ⟨rfl, rfl⟩

/-- Without a hold, in the terms `x = p + z` and `n = p - z`. -/
private lemma free_row (ha : 0 < A) (h : y ≤ 0) (lr : l ≤ r) (g : r - l + y^2 ≤ A^2) :
    ∃ x n, 0 ≤ x ∧ x ≤ n ∧ x*n = r - l ∧ y = (x-n)/2 ∧ time A (r-l) y = 2*x ∧
      way A l r y = 2*(l+r)*x + x^3/2 - (r-l)*n/2 ∧
      wait A l r y = (l+r)/2 + 3*x^2/8 + n^2/8 := by
  have yA : y ≤ A := by linarith
  obtain ⟨e1, e2⟩ := row_free ha yA g
  have n0 : 0 ≤ r - l + y^2 := by nlinarith [sq_nonneg y]
  have s := Real.sq_sqrt n0
  have k : -y ≤ √(r-l+y^2) := Real.le_sqrt_of_sq_le (by nlinarith)
  unfold time way wait
  rw [e1, e2, fall_low yA, min_eq_right yA, max_eq_left (by linarith : y - A ≤ 0)]
  generalize √(r-l+y^2) = p at s k ⊢
  have d : r - l = (p+y)*(p-y) := by linarith
  refine ⟨p+y, p-y, by linarith, by linarith, by linarith, by ring, by ring, ?_, ?_⟩
  · obtain rfl : r = l + (p+y)*(p-y) := by linarith
    ring
  · obtain rfl : r = l + (p+y)*(p-y) := by linarith
    ring

/-- With the peak held. -/
private lemma held_row (ha : 0 < A) (h : y ≤ A) (g : A^2 ≤ r - l + y^2) :
    time A (r-l) y = ((y+A)^2 + (r-l))/A ∧
      way A l r y = ((r+y^2+l)*(A^2 + (r-l+y^2)) + 2*A*y*(2*r+y^2))/A ∧
      wait A l r y = r + y^2 + A*y/2 := by
  obtain ⟨e1, e2⟩ := row_held ha h g
  unfold time way wait
  rw [e1, e2, fall_low h, min_eq_right h, max_eq_left (by linarith : y - A ≤ 0)]
  refine ⟨?_, ?_, rfl⟩ <;> field_simp <;> ring

/-- From level zero on the row consists of two ramps to the speed `r + fall A y`. -/
private lemma up_row (ha : 0 < A) (h : 0 ≤ y) :
    time A (r-l) y = Blocked.ramps A A l r (r + fall A y) ∧
      way A l r y = 2*Blocked.dist A A l r (r + fall A y) ∧
      wait A l r y = Blocked.rate A A l r (r + fall A y) := by
  have k := Blocked.ramp_gain (p := min A y) (h := max 0 (y-A)) ha (le_min ha.le h) (min_le_left _ _)
    (le_max_left _ _) (by
      rcases le_total y A with q | q
      · exact .inl (max_eq_left (by linarith))
      · exact .inr (min_eq_left q))
  have k1 : ramp A (r + fall A y - r) = (min A y, max 0 (y-A)) := by
    rw [add_sub_cancel_left]; exact k
  have k2 : ramp A (r + fall A y - l) = (peak A (r-l) y, hold A (r-l) y) := by
    unfold peak hold; rw [show r + fall A y - l = r - l + fall A y by ring]
  unfold time way wait Blocked.ramps Blocked.dist Blocked.rate
  rw [k1, k2]
  refine ⟨by ring, by ring, rfl⟩

lemma fall_nonneg (h : 0 ≤ y) (ha : 0 < A) : 0 ≤ fall A y :=
  add_nonneg (sq_nonneg _) (mul_nonneg (le_min ha.le h) (le_max_left _ _))

lemma fall_mono (h : 0 ≤ y) (yu : y ≤ u) (ha : 0 < A) : fall A y ≤ fall A u := by
  have h1 : min A y ≤ min A u := min_le_min le_rfl yu
  have h2 : max 0 (y-A) ≤ max 0 (u-A) := max_le_max le_rfl (by linarith)
  have h0 : 0 ≤ min A y := le_min ha.le h
  have h3 : 0 ≤ max 0 (y-A) := le_max_left _ _
  have h4 : 0 ≤ min A u := h0.trans h1
  unfold fall gain
  gcongr

/-! ### Two levels -/

/-- `way` at `u` is not below its tangent at `y`, as a function of `time`. -/
private def Above (A l r y u : ℝ) : Prop :=
  2*wait A l r y*(time A (r-l) u - time A (r-l) y) ≤ way A l r u - way A l r y

private def Below (A l r y u : ℝ) : Prop :=
  way A l r u - way A l r y ≤ 2*wait A l r y*(time A (r-l) u - time A (r-l) y)

/-- What holds for two levels with a hold, for two without one and for two from zero on, and passes on through a
level between, holds for all. -/
private lemma by_parts {R : ℝ → ℝ → Prop}
    (held : ∀ y u, -A ≤ y → y ≤ u → u ≤ 0 → A^2 ≤ r - l + u^2 → R y u)
    (free : ∀ y u, y ≤ u → u ≤ 0 → r - l + y^2 ≤ A^2 → R y u)
    (up : ∀ y u, 0 ≤ y → y ≤ u → R y u)
    (chain : ∀ y b u, -A ≤ y → y ≤ b → b ≤ u → R y b → R b u → R y u)
    (y u : ℝ) (hy : -A ≤ y) (yu : y ≤ u) : R y u := by
  have neg (y u : ℝ) (hy : -A ≤ y) (yu : y ≤ u) (u0 : u ≤ 0) : R y u := by
    rcases le_total (A^2) (r-l+u^2) with g | g
    · exact held y u hy yu u0 g
    rcases le_total (r-l+y^2) (A^2) with g' | g'
    · exact free y u yu u0 g'
    have n : 0 ≤ A^2 - (r-l) := by nlinarith [sq_nonneg u]
    have s := Real.sq_sqrt n
    have s0 := Real.sqrt_nonneg (A^2 - (r-l))
    have b1 : y ≤ -√(A^2-(r-l)) := by
      have : √(A^2-(r-l)) ≤ -y := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
      linarith
    have b2 : -√(A^2-(r-l)) ≤ u := by
      have : -u ≤ √(A^2-(r-l)) := Real.le_sqrt_of_sq_le (by nlinarith)
      linarith
    exact chain y _ u hy b1 b2 (held _ _ hy b1 (by linarith) (by rw [neg_sq, s]; linarith))
      (free _ _ b2 u0 (by rw [neg_sq, s]; linarith))
  rcases le_total u 0 with h | h
  · exact neg y u hy yu h
  rcases le_total 0 y with h' | h'
  · exact up y u h' yu
  · exact chain y 0 u hy h' h (neg y 0 hy h' le_rfl) (up 0 u le_rfl h)

/-- **A higher level takes at least as long.** -/
theorem time_mono (ha : 0 < A) (he : 0 ≤ e) (hy : -A ≤ y) (yu : y ≤ u) : time A e y ≤ time A e u := by
  have key := by_parts (l := 0) (r := e) (R := fun y u => time A e y ≤ time A e u)
    ?_ ?_ ?_ (fun _ _ _ _ _ _ => le_trans) y u hy yu
  · exact key
  · intro y u hy yu u0 g
    have g' : A^2 ≤ e - 0 + y^2 := by nlinarith
    have t1 := (held_row ha (by linarith) g).1
    have t2 := (held_row ha (by linarith) g').1
    rw [sub_zero] at t1 t2
    rw [t1, t2]
    gcongr; linarith
  · intro y u yu u0 g
    have g' : e - 0 + u^2 ≤ A^2 := by nlinarith
    obtain ⟨x, n, x0, xn, en, yy, t, -, -⟩ := free_row ha (yu.trans u0) he g
    obtain ⟨x', n', x0', xn', en', yy', t', -, -⟩ := free_row ha u0 he g'
    rw [sub_zero] at t t'
    rw [t, t']
    by_contra! c
    nlinarith
  · intro y u y0 yu
    have t1 := (up_row (l := 0) (r := e) ha y0).1
    have t2 := (up_row (l := 0) (r := e) ha (y0.trans yu)).1
    rw [sub_zero] at t1 t2
    rw [t1, t2]
    exact Blocked.ramps_mono ha ha (by linarith [fall_mono y0 yu ha])

/-- Above level zero it takes longer. -/
theorem time_strict (ha : 0 < A) (he : 0 ≤ e) (hy : -A ≤ y) (yu : y < u) (u0 : 0 < u) :
    time A e y < time A e u := by
  have h1 : time A e y ≤ time A e (max y 0) := time_mono ha he hy (le_max_left _ _)
  refine h1.trans_lt ?_
  have k : max y 0 < u := max_lt yu u0
  have k0 : 0 ≤ max y 0 := le_max_right _ _
  generalize max y 0 = x at k k0
  have q := Blocked.ramp_le ha (add_le_add_right (fall_mono k0 k.le ha) e)
  unfold time peak hold
  have : 2*min A x + max 0 (x-A) < 2*min A u + max 0 (u-A) := by
    rcases le_total u A with v | v
    · rw [min_eq_right v, min_eq_right (k.le.trans v), max_eq_left (by linarith), max_eq_left (by linarith)]
      linarith
    · rw [min_eq_left v, max_eq_right (by linarith : 0 ≤ u - A)]
      rcases le_total x A with w | w
      · rw [min_eq_right w, max_eq_left (by linarith)]
        rcases w.eq_or_lt with rfl | w <;> linarith
      · rw [min_eq_left w, max_eq_right (by linarith)]; linarith
  linarith [q.1, q.2]

/-- Where a hold starts, both ways to say `Late` and both ways to say `Early` go together. -/
private lemma late_free (g : e + y^2 = A^2) (y0 : y ≤ 0) (h : -A ≤ 4*y) (he : 0 ≤ e) :
    12*y^2*(y^2+e) ≤ e^2 := by
  have k : 16*y^2 ≤ A^2 := by nlinarith
  have k2 : 15*y^2 ≤ e := by linarith
  nlinarith [mul_nonneg (sq_nonneg y) he, mul_nonneg (sub_nonneg.mpr k2) (add_nonneg he (sq_nonneg y))]

private lemma early_held (ha : 0 < A) (g : e + y^2 = A^2) (y0 : y ≤ 0) (h : e^2 ≤ 12*y^2*(y^2+e)) :
    4*y ≤ -A := by
  by_contra! c
  have k : 16*y^2 < A^2 := by nlinarith
  have k2 : 15*y^2 < e := by linarith
  nlinarith [mul_pos (sub_pos.mpr k2) (show 0 < e + y^2 by nlinarith), sq_nonneg y]

private lemma chain_late (h1 : time A (r-l) y ≤ time A (r-l) b ∧ wait A l r y ≤ wait A l r b ∧ Above A l r y b)
    (h2 : time A (r-l) b ≤ time A (r-l) u ∧ wait A l r b ≤ wait A l r u ∧ Above A l r b u) :
    Above A l r y u := by
  unfold Above at *
  nlinarith [mul_nonneg (sub_nonneg.mpr h1.2.1) (sub_nonneg.mpr h2.1)]

private lemma chain_late' (h1 : time A (r-l) y ≤ time A (r-l) b ∧ wait A l r y ≤ wait A l r b ∧ Above A l r b y)
    (h2 : time A (r-l) b ≤ time A (r-l) u ∧ wait A l r b ≤ wait A l r u ∧ Above A l r u b) :
    Above A l r u y := by
  unfold Above at *
  nlinarith [mul_nonneg (sub_nonneg.mpr h2.2.1) (sub_nonneg.mpr h1.1)]

private lemma chain_early (h1 : time A (r-l) y ≤ time A (r-l) b ∧ wait A l r b ≤ wait A l r y ∧ Below A l r y b)
    (h2 : time A (r-l) b ≤ time A (r-l) u ∧ wait A l r u ≤ wait A l r b ∧ Below A l r b u) :
    Below A l r y u := by
  unfold Below at *
  nlinarith [mul_nonneg (sub_nonneg.mpr h1.2.1) (sub_nonneg.mpr h2.1)]

private lemma chain_early'
    (h1 : time A (r-l) y ≤ time A (r-l) b ∧ wait A l r b ≤ wait A l r y ∧ Below A l r b y)
    (h2 : time A (r-l) b ≤ time A (r-l) u ∧ wait A l r u ≤ wait A l r b ∧ Below A l r u b) :
    Below A l r u y := by
  unfold Below at *
  nlinarith [mul_nonneg (sub_nonneg.mpr h2.2.1) (sub_nonneg.mpr h1.1)]

private lemma above_refl : Above A l r y y := by unfold Above; simp
private lemma below_refl : Below A l r y y := by unfold Below; simp

/-- The tangent of a row with the peak held. -/
private lemma held_tangent (ha : 0 < A) (hy : y ≤ A) (hu : u ≤ A) (g : A^2 ≤ r - l + y^2)
    (g' : A^2 ≤ r - l + u^2) :
    way A l r u - way A l r y - 2*wait A l r y*(time A (r-l) u - time A (r-l) y) =
      (u-y)^2/A*((u+y)^2 + 2*A*u + 3*A*y + A^2) := by
  obtain ⟨t, w, s⟩ := held_row ha hy g
  obtain ⟨t', w', s'⟩ := held_row ha hu g'
  rw [t, w, s, t', w']
  field_simp; ring

/-- The tangent of a row without a hold. -/
private lemma free_tangent {x n x' n' : ℝ} (h : x*n = r-l) (h' : x'*n' = r-l) :
    x' * ((2*(l+r)*x' + x'^3/2 - (r-l)*n'/2) - (2*(l+r)*x + x^3/2 - (r-l)*n/2) -
      2*((l+r)/2 + 3*x^2/8 + n^2/8)*(2*x' - 2*x)) =
      (x'-x)^2/2*(x'^2 + 2*x*x' - n^2) := by
  have e : r - l = x*n := h.symm
  have k : x'*n' = x*n := by rw [h, h']
  have : x' * ((2*(l+r)*x' + x'^3/2 - (x*n)*n'/2) - (2*(l+r)*x + x^3/2 - (x*n)*n/2) -
      2*((l+r)/2 + 3*x^2/8 + n^2/8)*(2*x' - 2*x)) =
      (x'-x)^2/2*(x'^2 + 2*x*x' - n^2) := by
    linear_combination (-(x*n)/2) * k
  rw [e]; exact this

/-- In the terms `x` and `n` the waiting speed grows from `n ^ 2 = 3 * x ^ 2` on. -/
private lemma zone_late {x n : ℝ} (x0 : 0 ≤ x) (xn : x ≤ n) (h : 12*((x-n)/2)^2*(((x-n)/2)^2+x*n) ≤ (x*n)^2) :
    n^2 ≤ 3*x^2 := by
  by_contra! c
  have k : x^2 ≤ n^2 := pow_le_pow_left₀ x0 xn 2
  have k2 : 0 < 3*n^2 - x^2 := by nlinarith [sq_nonneg x]
  nlinarith [mul_pos k2 (sub_pos.mpr c)]

private lemma zone_early {x n : ℝ} (x0 : 0 ≤ x) (xn : x ≤ n) (h : (x*n)^2 ≤ 12*((x-n)/2)^2*(((x-n)/2)^2+x*n)) :
    3*x^2 ≤ n^2 := by
  by_contra! c
  have k : x^2 ≤ n^2 := pow_le_pow_left₀ x0 xn 2
  have k2 : 0 < 3*n^2 - x^2 := by nlinarith [sq_nonneg x]
  nlinarith [mul_pos k2 (sub_pos.mpr c)]

private lemma free_signs {x n x' n' : ℝ} (x0 : 0 ≤ x) (x0' : 0 ≤ x') (k : x*n = x'*n') :
    (n^2 ≤ 3*x^2 → n'^2 ≤ 3*x'^2 → n^2 ≤ x'^2 + 2*x*x') ∧
      (3*x^2 ≤ n^2 → 3*x'^2 ≤ n'^2 → x'^2 + 2*x*x' ≤ n^2) := by
  have kk : x^2*n^2 = x'^2*n'^2 := by rw [← mul_pow, ← mul_pow, k]
  constructor <;> intro h h'
  · rcases le_total x x' with c | c
    · nlinarith
    · rcases x0.eq_or_lt with rfl | xp
      · nlinarith
      have : x^2*n^2 ≤ x^2*(3*x'^2) := by
        rw [kk]
        have := mul_le_mul_of_nonneg_left h' (sq_nonneg x')
        have := mul_le_mul_of_nonneg_right (pow_le_pow_left₀ x0' c 2) (show 0 ≤ 3*x'^2 by positivity)
        linarith
      have := le_of_mul_le_mul_left this (by positivity)
      nlinarith
  · rcases le_total x' x with c | c
    · nlinarith
    · rcases x0.eq_or_lt with rfl | xp
      · have z : x'*n' = 0 := by rw [← k, zero_mul]
        have : x' = 0 := by
          rcases mul_eq_zero.mp z with z | z
          · exact z
          · subst z; nlinarith
        subst this; nlinarith
      have : x^2*(3*x'^2) ≤ x^2*n^2 := by
        rw [kk]
        have := mul_le_mul_of_nonneg_left h' (sq_nonneg x')
        have := mul_le_mul_of_nonneg_right (pow_le_pow_left₀ x0 c 2) (show 0 ≤ 3*x'^2 by positivity)
        linarith
      have := le_of_mul_le_mul_left this (by positivity)
      nlinarith

private lemma free_order {x n x' n' : ℝ} (x0 : 0 ≤ x) (n0 : 0 ≤ n) (xx : x ≤ x') (yu : (x-n)/2 ≤ (x'-n')/2)
    (k : x*n = x'*n') : n' ≤ n := by
  by_contra! c
  rcases (x0.trans xx).eq_or_lt with q | q
  · linarith
  · nlinarith [mul_pos q (sub_pos.mpr c), mul_nonneg (sub_nonneg.mpr xx) n0]

private lemma free_wait {x n x' n' : ℝ} (x0 : 0 ≤ x) (xx : x ≤ x') (k : x*n = x'*n') :
    (0 < x' → n^2 ≤ 3*x^2 → 3*x^2 + n^2 ≤ 3*x'^2 + n'^2) ∧
      (0 < x → 3*x'^2 ≤ n'^2 → 3*x'^2 + n'^2 ≤ 3*x^2 + n^2) := by
  have kk : x^2*n^2 = x'^2*n'^2 := by rw [← mul_pow, ← mul_pow, k]
  have s := pow_le_pow_left₀ x0 xx 2
  constructor <;> intro p z
  · have : 0 ≤ x'^2*(3*x'^2 + n'^2 - (3*x^2 + n^2)) := by
      have e : x'^2*(3*x'^2 + n'^2 - (3*x^2 + n^2)) = (x'^2-x^2)*(3*x'^2-n^2) := by linear_combination -kk
      rw [e]; exact mul_nonneg (by linarith) (by linarith)
    linarith [nonneg_of_mul_nonneg_right this (by positivity)]
  · have : 0 ≤ x^2*(3*x^2 + n^2 - (3*x'^2 + n'^2)) := by
      have e : x^2*(3*x^2 + n^2 - (3*x'^2 + n'^2)) = (x'^2-x^2)*(n'^2-3*x^2) := by linear_combination kk
      rw [e]; exact mul_nonneg (by linarith) (by linarith)
    linarith [nonneg_of_mul_nonneg_right this (by positivity)]

/-- What `free_tangent` says without the factor in front. -/
private lemma free_sign {x n x' n' : ℝ} (x0' : 0 ≤ x') (nx : x' = 0 → x = 0)
    (h : x*n = r-l) (h' : x'*n' = r-l) :
    let d := (2*(l+r)*x' + x'^3/2 - (r-l)*n'/2) - (2*(l+r)*x + x^3/2 - (r-l)*n/2) -
      2*((l+r)/2 + 3*x^2/8 + n^2/8)*(2*x' - 2*x)
    (n^2 ≤ x'^2 + 2*x*x' → 0 ≤ d) ∧ (x'^2 + 2*x*x' ≤ n^2 → d ≤ 0) := by
  intro d
  have t : x'*d = _ := free_tangent h h'
  rcases x0'.eq_or_lt with z | z
  · have x0 := nx z.symm
    have e0 : r - l = 0 := by rw [← h, x0, zero_mul]
    have : d = 0 := by simp only [d]; rw [e0, x0, ← z]; ring
    simp [this]
  · constructor <;> intro k
    · have : 0 ≤ x'*d := by rw [t]; exact mul_nonneg (by positivity) (by linarith)
      exact nonneg_of_mul_nonneg_right this z
    · have : x'*d ≤ 0 := by rw [t]; exact mul_nonpos_of_nonneg_of_nonpos (by positivity) (by linarith)
      by_contra! c
      nlinarith [mul_pos z c]

private lemma late_free_all (ha : 0 < A) (lr : l ≤ r) (yu : y ≤ u) (u0 : u ≤ 0) (g : r - l + y^2 ≤ A^2)
    (L : Late A (r-l) y) :
    Late A (r-l) u ∧ time A (r-l) y ≤ time A (r-l) u ∧ wait A l r y ≤ wait A l r u ∧ Above A l r y u ∧
      Above A l r u y := by
  have he : 0 ≤ r - l := sub_nonneg.mpr lr
  have g' : r - l + u^2 ≤ A^2 := by nlinarith
  have y0 := yu.trans u0
  have T : time A (r-l) y ≤ time A (r-l) u := time_mono ha he (by nlinarith) yu
  obtain ⟨x, n, x0, xn, en, yy, t, w, s⟩ := free_row ha y0 lr g
  obtain ⟨x', n', x0', xn', en', yy', t', w', s'⟩ := free_row ha u0 lr g'
  have k : x*n = x'*n' := by rw [en, en']
  have xx : x ≤ x' := by linarith
  have z : n^2 ≤ 3*x^2 := by
    have : 12*y^2*(y^2+(r-l)) ≤ (r-l)^2 := by
      rcases L with ⟨k, k'⟩ | ⟨-, k | k⟩
      · exact late_free (by linarith) y0 k' he
      · obtain rfl : y = 0 := le_antisymm y0 k
        have := sq_nonneg (r-l)
        linarith
      · exact k
    rw [yy, ← en] at this
    exact zone_late x0 xn this
  have n0 := x0.trans xn
  have n0' := x0'.trans xn'
  have nn : n'^2 ≤ n^2 := pow_le_pow_left₀ n0' (free_order x0 n0 xx (by linarith) k) 2
  have xs := pow_le_pow_left₀ x0 xx 2
  have z' : n'^2 ≤ 3*x'^2 := by linarith
  have zero (q : x = 0) : n = 0 := by
    subst q; exact pow_eq_zero_iff two_ne_zero |>.mp (le_antisymm (by linarith) (sq_nonneg n))
  refine ⟨.inr ⟨g', .inr ?_⟩, T, ?_, ?_, ?_⟩
  · rw [yy', ← en']
    have e : (x'*n')^2 - 12*((x'-n')/2)^2*(((x'-n')/2)^2+x'*n') = (3*n'^2 - x'^2)*(3*x'^2 - n'^2)/4 := by ring
    have : x'^2 ≤ n'^2 := pow_le_pow_left₀ x0' xn' 2
    have : 0 ≤ (3*n'^2 - x'^2)*(3*x'^2 - n'^2) := mul_nonneg (by linarith [sq_nonneg n']) (by linarith)
    linarith
  · rw [s, s']
    rcases x0'.eq_or_lt with q | q
    · have x0 : x = 0 := by linarith
      rw [x0, zero x0]
      have := sq_nonneg n'
      have := sq_nonneg x'
      linarith
    · linarith [(free_wait x0 xx k).1 q z]
  · have q := (free_sign (r := r) (l := l) x0' (fun q => by linarith) en en').1
      ((free_signs x0 x0' k).1 z z')
    unfold Above; rw [t, t', w, w', s]; linarith
  · have q := (free_sign (r := r) (l := l) (x := x') (n := n') (x' := x) (n' := n) x0 (fun q => by
        have : x'*n' = 0 := by rw [← k, q, zero_mul]
        rcases mul_eq_zero.mp this with q' | q'
        · exact q'
        · linarith) en' en).1
      ((free_signs x0' x0 k.symm).1 z' z)
    unfold Above; rw [t, t', w, w', s']; linarith

/-- **From a late level on the waiting speed grows, and the way is above its tangents.** -/
private lemma late_all (ha : 0 < A) (lr : l ≤ r) (hy : -A ≤ y) (yu : y ≤ u) (h : Late A (r-l) y) :
    Late A (r-l) u ∧ time A (r-l) y ≤ time A (r-l) u ∧ wait A l r y ≤ wait A l r u ∧ Above A l r y u ∧
      Above A l r u y := by
  have he : 0 ≤ r - l := sub_nonneg.mpr lr
  refine by_parts (l := l) (r := r) (A := A) (R := fun y u => Late A (r-l) y → Late A (r-l) u ∧
    time A (r-l) y ≤ time A (r-l) u ∧ wait A l r y ≤ wait A l r u ∧ Above A l r y u ∧ Above A l r u y)
    ?_ ?_ ?_ ?_ y u hy yu h
  · intro y u hy yu u0 g L
    have g' : A^2 ≤ r - l + y^2 := by nlinarith
    have L4 : y = u ∨ -A ≤ 4*y := by
      rcases L with ⟨-, k⟩ | ⟨k, -⟩
      · exact .inr k
      · exact .inl (by nlinarith)
    rcases L4 with rfl | L4
    · exact ⟨L, le_rfl, le_rfl, above_refl, above_refl⟩
    have w := (held_row ha (by linarith) g).2.2
    have w' := (held_row ha (by linarith) g').2.2
    have t := held_tangent (l := l) (r := r) (y := y) (u := u) ha (by linarith) (by linarith) g' g
    have t' := held_tangent (l := l) (r := r) (y := u) (u := y) ha (by linarith) (by linarith) g g'
    have pos {y u : ℝ} (h1 : -A ≤ 4*y) (h2 : -A ≤ 4*u) : 0 ≤ (u-y)^2/A*((u+y)^2 + 2*A*u + 3*A*y + A^2) := by
      refine mul_nonneg (by positivity) ?_
      nlinarith [sq_nonneg (y+u+A/2), mul_nonneg ha.le (show 0 ≤ u + A/4 by linarith),
        mul_nonneg ha.le (show 0 ≤ y + A/4 by linarith)]
    refine ⟨.inl ⟨g, by linarith⟩, time_mono ha he hy yu, ?_, ?_, ?_⟩
    · rw [w, w']; nlinarith
    · have := pos L4 (show -A ≤ 4*u by linarith)
      unfold Above; linarith
    · have := pos (show -A ≤ 4*u by linarith) L4
      unfold Above; linarith
  · exact fun y u yu u0 g L => late_free_all ha lr yu u0 g L
  · intro y u y0 yu L
    have u0 := y0.trans yu
    have LL : Late A (r-l) u := by
      rcases le_total (A^2) (r-l+u^2) with k | k
      · exact .inl ⟨k, by linarith⟩
      · exact .inr ⟨k, .inl u0⟩
    obtain ⟨t, w, s⟩ := up_row (l := l) (r := r) ha y0
    obtain ⟨t', w', s'⟩ := up_row (l := l) (r := r) ha u0
    have f0 := fall_nonneg y0 ha
    have f0' := fall_nonneg u0 ha
    have ff := fall_mono y0 yu ha
    refine ⟨LL, time_mono ha he (by linarith) yu, ?_, ?_, ?_⟩
    · rw [s, s']; exact Blocked.rate_mono ha ha (by linarith)
    · have := Blocked.tangent (l := l) (r := r) (m := r + fall A y) (n := r + fall A u) ha ha (by linarith)
        (by linarith) (by linarith) (by linarith)
      unfold Above; rw [t, t', w, w', s]; linarith
    · have := Blocked.tangent (l := l) (r := r) (m := r + fall A u) (n := r + fall A y) ha ha (by linarith)
        (by linarith) (by linarith) (by linarith)
      unfold Above; rw [t, t', w, w', s']; linarith
  · intro y b u _ _ _ h1 h2 L
    obtain ⟨L1, t1, s1, a1, a1'⟩ := h1 L
    obtain ⟨L2, t2, s2, a2, a2'⟩ := h2 L1
    exact ⟨L2, t1.trans t2, s1.trans s2, chain_late ⟨t1, s1, a1⟩ ⟨t2, s2, a2⟩,
      chain_late' ⟨t1, s1, a1'⟩ ⟨t2, s2, a2'⟩⟩

private lemma early_free_all (ha : 0 < A) (lr : l ≤ r) (yu : y ≤ u) (u0 : u ≤ 0) (g : r - l + y^2 ≤ A^2)
    (L : Early A (r-l) u) :
    Early A (r-l) y ∧ time A (r-l) y ≤ time A (r-l) u ∧ wait A l r u ≤ wait A l r y ∧ Below A l r y u ∧
      Below A l r u y := by
  have he : 0 ≤ r - l := sub_nonneg.mpr lr
  have g' : r - l + u^2 ≤ A^2 := by nlinarith
  have y0 := yu.trans u0
  have T : time A (r-l) y ≤ time A (r-l) u := time_mono ha he (by nlinarith) yu
  rcases L with ⟨k, k'⟩ | ⟨-, -, L⟩
  · obtain rfl : y = u := by nlinarith
    exact ⟨.inl ⟨k, k'⟩, le_rfl, le_rfl, below_refl, below_refl⟩
  obtain ⟨x, n, x0, xn, en, yy, t, w, s⟩ := free_row ha y0 lr g
  obtain ⟨x', n', x0', xn', en', yy', t', w', s'⟩ := free_row ha u0 lr g'
  have k : x*n = x'*n' := by rw [en, en']
  have xx : x ≤ x' := by linarith
  have z' : 3*x'^2 ≤ n'^2 := by
    rw [yy', ← en'] at L
    exact zone_early x0' xn' L
  have n0 := x0.trans xn
  have n0' := x0'.trans xn'
  have nn : n'^2 ≤ n^2 := pow_le_pow_left₀ n0' (free_order x0 n0 xx (by linarith) k) 2
  have xs := pow_le_pow_left₀ x0 xx 2
  have z : 3*x^2 ≤ n^2 := by linarith
  have zero (q : x = 0) : x' = 0 := by
    have : x'*n' = 0 := by rw [← k, q, zero_mul]
    rcases mul_eq_zero.mp this with q | q
    · exact q
    · subst q; exact pow_eq_zero_iff two_ne_zero |>.mp (le_antisymm (by linarith) (sq_nonneg x'))
  refine ⟨.inr ⟨g, y0, ?_⟩, T, ?_, ?_, ?_⟩
  · rw [yy, ← en]
    have e : 12*((x-n)/2)^2*(((x-n)/2)^2+x*n) - (x*n)^2 = (3*n^2 - x^2)*(n^2 - 3*x^2)/4 := by ring
    have : x^2 ≤ n^2 := pow_le_pow_left₀ x0 xn 2
    have : 0 ≤ (3*n^2 - x^2)*(n^2 - 3*x^2) := mul_nonneg (by linarith [sq_nonneg n]) (by linarith)
    linarith
  · rw [s, s']
    rcases x0.eq_or_lt with q | q
    · rw [zero q.symm, ← q]; linarith
    · linarith [(free_wait x0 xx k).2 q z']
  · have q := (free_sign (r := r) (l := l) x0' (fun q => by linarith) en en').2
      ((free_signs x0 x0' k).2 z z')
    unfold Below; rw [t, t', w, w', s]; linarith
  · have q := (free_sign (r := r) (l := l) (x := x') (n := n') (x' := x) (n' := n) x0 zero en' en).2
      ((free_signs x0' x0 k.symm).2 z' z)
    unfold Below; rw [t, t', w, w', s']; linarith

/-- **Up to an early level the waiting speed falls, and the way is below its tangents.** -/
private lemma early_all (ha : 0 < A) (lr : l ≤ r) (hy : -A ≤ y) (yu : y ≤ u) (h : Early A (r-l) u) :
    Early A (r-l) y ∧ time A (r-l) y ≤ time A (r-l) u ∧ wait A l r u ≤ wait A l r y ∧ Below A l r y u ∧
      Below A l r u y := by
  have he : 0 ≤ r - l := sub_nonneg.mpr lr
  refine by_parts (l := l) (r := r) (A := A) (R := fun y u => Early A (r-l) u → Early A (r-l) y ∧
    time A (r-l) y ≤ time A (r-l) u ∧ wait A l r u ≤ wait A l r y ∧ Below A l r y u ∧ Below A l r u y)
    ?_ ?_ ?_ ?_ y u hy yu h
  · intro y u hy yu u0 g L
    have g' : A^2 ≤ r - l + y^2 := by nlinarith
    have L4 : 4*u ≤ -A := by
      rcases L with ⟨-, k⟩ | ⟨k, -, k'⟩
      · exact k
      · exact early_held ha (by linarith) u0 k'
    have w := (held_row ha (by linarith) g).2.2
    have w' := (held_row ha (by linarith) g').2.2
    have t := held_tangent (l := l) (r := r) (y := y) (u := u) ha (by linarith) (by linarith) g' g
    have t' := held_tangent (l := l) (r := r) (y := u) (u := y) ha (by linarith) (by linarith) g g'
    have neg {y u : ℝ} (h1 : 4*y ≤ -A) (h2 : 4*u ≤ -A) (h3 : -A ≤ y) (h4 : -A ≤ u) :
        (u-y)^2/A*((u+y)^2 + 2*A*u + 3*A*y + A^2) ≤ 0 := by
      refine mul_nonpos_of_nonneg_of_nonpos (by positivity) ?_
      nlinarith [mul_nonneg (show 0 ≤ y + A by linarith) (show 0 ≤ -A - 4*y by linarith),
        mul_nonneg (show 0 ≤ u + A by linarith) (show 0 ≤ -A - 4*u by linarith),
        mul_nonneg (show 0 ≤ y + A by linarith) (show 0 ≤ -A - 4*u by linarith),
        mul_nonneg (show 0 ≤ u + A by linarith) (show 0 ≤ -A - 4*y by linarith)]
    refine ⟨.inl ⟨g', by linarith⟩, time_mono ha he hy yu, ?_, ?_, ?_⟩
    · rw [w, w']; nlinarith
    · have := neg (y := y) (u := u) (by linarith) L4 hy (by linarith)
      unfold Below; linarith
    · have := neg (y := u) (u := y) L4 (by linarith) (by linarith) hy
      unfold Below; linarith
  · exact fun y u yu u0 g L => early_free_all ha lr yu u0 g L
  · intro y u y0 yu L
    have : u ≤ 0 := by
      rcases L with ⟨-, k⟩ | ⟨-, k, -⟩ <;> linarith
    obtain rfl : y = u := by linarith
    exact ⟨L, le_rfl, le_rfl, below_refl, below_refl⟩
  · intro y b u _ _ _ h1 h2 L
    obtain ⟨L2, t2, s2, a2, a2'⟩ := h2 L
    obtain ⟨L1, t1, s1, a1, a1'⟩ := h1 L2
    exact ⟨L1, t1.trans t2, s2.trans s1, chain_early ⟨t1, s1, a1⟩ ⟨t2, s2, a2⟩,
      chain_early' ⟨t1, s1, a1'⟩ ⟨t2, s2, a2'⟩⟩

/-- At `l = r` the levels up to zero are one and the same row, which takes no time. -/
private lemma time_zero (ha : 0 < A) (hy : -A ≤ y) (y0 : y ≤ 0) : time A 0 y = 0 := by
  have g : (0:ℝ) - 0 + y^2 ≤ A^2 := by nlinarith
  obtain ⟨x, n, x0, xn, en, -, t, -, -⟩ := free_row (l := 0) (r := 0) ha y0 le_rfl g
  rw [sub_zero] at t en
  have : x = 0 := by
    rcases mul_eq_zero.mp en with q | q <;> linarith
  rw [t, this, mul_zero]

/-- **A higher level takes longer,** but for the levels up to zero at `l = r`. -/
theorem time_lt (ha : 0 < A) (he : 0 ≤ e) (hy : -A ≤ y) (yu : y < u) (h : 0 < e ∨ 0 < u) :
    time A e y < time A e u := by
  rcases h with h | h
  swap
  · exact time_strict ha he hy yu h
  refine by_parts (l := 0) (r := e) (A := A) (R := fun y u => y < u → time A e y < time A e u)
    ?_ ?_ ?_ ?_ y u hy yu.le yu
  · intro y u hy yu u0 g lt
    have g' : A^2 ≤ e - 0 + y^2 := by nlinarith
    have t1 := (held_row ha (by linarith) g).1
    have t2 := (held_row ha (by linarith) g').1
    rw [sub_zero] at t1 t2
    rw [t1, t2]
    have : (y+A)^2 < (u+A)^2 := pow_lt_pow_left₀ (by linarith) (by linarith) two_ne_zero
    gcongr
  · intro y u yu u0 g lt
    have g' : e - 0 + u^2 ≤ A^2 := by nlinarith
    obtain ⟨x, n, x0, xn, en, yy, t, -, -⟩ := free_row ha (yu.trans u0) he g
    obtain ⟨x', n', x0', xn', en', yy', t', -, -⟩ := free_row ha u0 he g'
    rw [sub_zero] at t t' en en'
    rw [t, t']
    by_contra! c
    have xp : 0 < x := by
      by_contra! q
      nlinarith [mul_nonneg (sub_nonneg.mpr q) (x0.trans xn)]
    nlinarith [mul_pos xp (show 0 < n - n' by linarith), mul_nonneg (show 0 ≤ x - x' by linarith) (x0'.trans xn')]
  · exact fun y u y0 _ lt => time_strict ha he (by linarith) lt (y0.trans_lt lt)
  · intro y b u hy yb bu h1 h2 lt
    rcases yb.eq_or_lt with rfl | q
    · exact h2 lt
    · exact (h1 q).trans_le (time_mono ha he (by linarith) bu)

section
variable (ha : 0 < A) (lr : l ≤ r)
include ha lr

/-- **On the late levels the way lies above its tangents.** -/
theorem late_tangent (hy : -A ≤ y) (hu : -A ≤ u) (h : Late A (r-l) y) (h' : Late A (r-l) u) :
    way A l r y + 2*wait A l r y*(time A (r-l) u - time A (r-l) y) ≤ way A l r u := by
  rcases le_total y u with q | q
  · have := (late_all ha lr hy q h).2.2.2.1
    unfold Above at this; linarith
  · have := (late_all ha lr hu q h').2.2.2.2
    unfold Above at this; linarith

/-- **On the early levels the way lies below its tangents.** -/
theorem early_tangent (hy : -A ≤ y) (hu : -A ≤ u) (h : Early A (r-l) y) (h' : Early A (r-l) u) :
    way A l r u ≤ way A l r y + 2*wait A l r y*(time A (r-l) u - time A (r-l) y) := by
  rcases le_total y u with q | q
  · have := (early_all ha lr hy q h').2.2.2.1
    unfold Below at this; linarith
  · have := (early_all ha lr hu q h).2.2.2.2
    unfold Below at this; linarith

theorem Late.mono (h : Late A (r-l) y) (hy : -A ≤ y) (yu : y ≤ u) : Late A (r-l) u :=
  (late_all ha lr hy yu h).1

theorem Early.mono (h : Early A (r-l) u) (hy : -A ≤ y) (yu : y ≤ u) : Early A (r-l) y :=
  (early_all ha lr hy yu h).1

theorem wait_late (h : Late A (r-l) y) (hy : -A ≤ y) (yu : y ≤ u) : wait A l r y ≤ wait A l r u :=
  (late_all ha lr hy yu h).2.2.1

theorem wait_early (h : Early A (r-l) u) (hy : -A ≤ y) (yu : y ≤ u) : wait A l r u ≤ wait A l r y :=
  (early_all ha lr hy yu h).2.2.1

omit ha lr in
/-- Between an early and a late level there is one that is both. -/
private lemma exists_turn (h : Early A e y) (h' : Late A e u) (yu : y ≤ u) :
    ∃ i ∈ Icc y u, Early A e i ∧ Late A e i := by
  have c1 : IsClosed {y | Early A e y} := by
    unfold Early
    simp only [ofPred_or, ofPred_and]
    refine .union (.inter ?_ ?_) (.inter ?_ (.inter ?_ ?_)) <;> exact isClosed_le (by fun_prop) (by fun_prop)
  have c2 : IsClosed {y | Late A e y} := by
    unfold Late
    simp only [ofPred_or, ofPred_and]
    refine .union (.inter ?_ ?_) (.inter ?_ (.union ?_ ?_)) <;> exact isClosed_le (by fun_prop) (by fun_prop)
  obtain ⟨i, hi, k⟩ := isPreconnected_closed_iff.mp (isPreconnected_Icc (a := y) (b := u)) _ _ c1 c2
    (fun i _ => early_or_late A e i) ⟨y, ⟨le_rfl, yu⟩, h⟩ ⟨u, ⟨yu, le_rfl⟩, h'⟩
  exact ⟨i, hi, k⟩

/-! ### Stretches of levels that miss the target -/

omit ha lr in
/-- **A computed miss:** `m` is what the way misses the target by, up to the error `d`, and is larger than `d`. -/
theorem misses {x m d : ℝ} (h : |m - (x - way A l r y)| ≤ d) (lt : d < m) : way A l r y < x := by
  linarith [(abs_le.mp h).2]

omit ha lr in
/-- No level from `y` to `b` gets as far as `x`. -/
def Clear (A l r x y b : ℝ) : Prop := ∀ u ∈ Icc y b, way A l r u < x

variable {x c : ℝ}

omit ha lr in
theorem Clear.trans (h : Clear A l r x y c) (h' : Clear A l r x c b) : Clear A l r x y b := fun u hu =>
  (le_total u c).elim (fun q => h u ⟨hu.1, q⟩) fun q => h' u ⟨q, hu.2⟩

/-- **From a late level on, two misses are enough.** -/
theorem clear_late (hy : -A ≤ y) (h : Late A (r-l) y) (m : way A l r y < x) (m' : way A l r b < x) :
    Clear A l r x y b := by
  intro u ⟨yu, ub⟩
  have hu := hy.trans yu
  have L := h.mono ha lr hy yu
  have L' := h.mono ha lr hy (yu.trans ub)
  rcases le_total 0 (wait A l r u) with q | q
  · have t := late_tangent ha lr hu (hu.trans ub) L L'
    have := mul_nonneg q (sub_nonneg.mpr (time_mono ha (sub_nonneg.mpr lr) hu ub))
    linarith
  · have t := late_tangent ha lr hu hy L h
    have := mul_nonneg_of_nonpos_of_nonpos q (sub_nonpos.mpr (time_mono ha (sub_nonneg.mpr lr) hy yu))
    linarith

/-- **Before an early level that reaches the target, one miss is enough:** everything below it misses too. -/
theorem clear_rise (h : Early A (r-l) c) (hb : -A ≤ b) (bc : b ≤ c) (m : way A l r b < x)
    (far : x ≤ way A l r c) : Clear A l r x (-A) b := by
  intro u ⟨hu, ub⟩
  have E := h.mono ha lr hb bc
  have E' := h.mono ha lr hu (ub.trans bc)
  have t := early_tangent ha lr hb (hb.trans bc) E h
  have t' := early_tangent ha lr hb hu E E'
  rcases le_total 0 (wait A l r b) with q | q
  · have := mul_nonneg q (sub_nonneg.mpr (time_mono ha (sub_nonneg.mpr lr) hu ub))
    linarith
  · have := mul_nonneg_of_nonpos_of_nonpos q
      (sub_nonpos.mpr (time_mono ha (sub_nonneg.mpr lr) hb bc))
    linarith

/-- **Where the waiting speed is not negative, a miss at the end is enough.** -/
theorem clear_rising (hy : -A ≤ y) (h : ∀ u ∈ Icc y b, 0 ≤ wait A l r u) (m : way A l r b < x) :
    Clear A l r x y b := by
  have late {u : ℝ} (hu : u ∈ Icc y b) (L : Late A (r-l) u) : way A l r u ≤ way A l r b := by
    have k := hy.trans hu.1
    have t := late_tangent ha lr k (k.trans hu.2) L (L.mono ha lr k hu.2)
    have := mul_nonneg (h u hu) (sub_nonneg.mpr (time_mono ha (sub_nonneg.mpr lr) k hu.2))
    linarith
  have early {u i : ℝ} (hu : u ∈ Icc y b) (hi : i ∈ Icc y b) (ui : u ≤ i) (E : Early A (r-l) i) :
      way A l r u ≤ way A l r i := by
    have k := hy.trans hu.1
    have t := early_tangent ha lr (k.trans ui) k E (E.mono ha lr k ui)
    have := mul_nonneg (h i hi) (sub_nonneg.mpr (time_mono ha (sub_nonneg.mpr lr) k ui))
    linarith
  intro u hu
  refine lt_of_le_of_lt ?_ m
  rcases early_or_late A (r-l) u with E | L
  swap
  · exact late hu L
  rcases early_or_late A (r-l) b with E' | L'
  · exact early hu ⟨hu.1.trans hu.2, le_rfl⟩ hu.2 E'
  · obtain ⟨i, hi, e1, l1⟩ := exists_turn E L' hu.2
    have hi' : i ∈ Icc y b := ⟨hu.1.trans hi.1, hi.2⟩
    exact (early hu hi' hi.1 e1).trans (late hi' l1)

/-- **One level near the crest stands for all of them:** `c` is any early level, and what its waiting speed
is off zero is paid for with the time to the ends of the stretch. -/
theorem clear_probe (hy : -A ≤ y) (h : Early A (r-l) c) (yc : y ≤ c) (cb : c ≤ b)
    (m : way A l r c + 2*max 0 (wait A l r c)*(time A (r-l) b - time A (r-l) c) +
      2*max 0 (-wait A l r c)*(time A (r-l) c - time A (r-l) y) < x)
    (m' : way A l r b < x) : Clear A l r x y b := by
  have he := sub_nonneg.mpr lr
  have hc := hy.trans yc
  have t1 := sub_nonneg.mpr (time_mono ha he hc cb)
  have t2 := sub_nonneg.mpr (time_mono ha he hy yc)
  have p1 := mul_nonneg (le_max_left 0 (wait A l r c)) t1
  have p2 := mul_nonneg (le_max_left 0 (-wait A l r c)) t2
  have early {u : ℝ} (hu : u ∈ Icc y b) (E : Early A (r-l) u) : way A l r u < x := by
    have hu' := hy.trans hu.1
    have t := early_tangent ha lr hc hu' h E
    rcases le_total u c with q | q
    · have k1 := sub_nonneg.mpr (time_mono ha he hu' q)
      have k2 := time_mono ha he hy hu.1
      have := mul_le_mul_of_nonneg_right (le_max_right 0 (-wait A l r c)) k1
      have := mul_le_mul_of_nonneg_left (show time A (r-l) c - time A (r-l) u ≤
        time A (r-l) c - time A (r-l) y by linarith) (le_max_left 0 (-wait A l r c))
      linarith
    · have k1 := sub_nonneg.mpr (time_mono ha he hc q)
      have k2 := time_mono ha he hu' hu.2
      have := mul_le_mul_of_nonneg_right (le_max_right 0 (wait A l r c)) k1
      have := mul_le_mul_of_nonneg_left (show time A (r-l) u - time A (r-l) c ≤
        time A (r-l) b - time A (r-l) c by linarith) (le_max_left 0 (wait A l r c))
      linarith
  intro u hu
  rcases early_or_late A (r-l) u with E | L
  · exact early hu E
  rcases le_total u c with q | q
  · exact early hu (h.mono ha lr (hy.trans hu.1) q)
  obtain ⟨i, hi, e1, l1⟩ := exists_turn h L q
  exact clear_late ha lr (hc.trans hi.1) l1 (early ⟨yc.trans hi.1, hi.2.trans hu.2⟩ e1) m' u ⟨hi.2, hu.2⟩

/-- **`clear_probe` for computed numbers:** `m` and `m'` are what the levels `c` and `b` miss the target by, up to the
errors `d` and `d'`. The waiting speed at `c` is at most `s` in size, and the stretch takes at most the time `t`. -/
theorem clear_computed {m m' d d' s t : ℝ} (hy : -A ≤ y) (h : Early A (r-l) c) (yc : y ≤ c) (cb : c ≤ b)
    (hm : |m - (x - way A l r c)| ≤ d) (hs : |wait A l r c| ≤ s) (ht : time A (r-l) b - time A (r-l) y ≤ t)
    (lt : d + 2*s*t < m) (hm' : |m' - (x - way A l r b)| ≤ d') (lt' : d' < m') : Clear A l r x y b := by
  refine clear_probe ha lr hy h yc cb ?_ (misses hm' lt')
  have he := sub_nonneg.mpr lr
  have t1 := sub_nonneg.mpr (time_mono ha he (hy.trans yc) cb)
  have t2 := sub_nonneg.mpr (time_mono ha he hy yc)
  have s0 := (abs_nonneg _).trans hs
  have k1 := mul_le_mul_of_nonneg_right (max_le s0 ((le_abs_self _).trans hs)) t1
  have k2 := mul_le_mul_of_nonneg_right (max_le s0 ((neg_le_abs _).trans hs)) t2
  have k3 := mul_le_mul_of_nonneg_left ht s0
  linarith [(abs_le.mp hm).2]

/-- **After a miss the way meets the target once,** from a late level on and from one on whose waiting speed is not
positive: every level before a root misses. -/
theorem before_root (hy : -A ≤ y) (h : Late A (r-l) y ∨ wait A l r y ≤ 0) (m : way A l r y < x)
    (root : way A l r b ≤ x) : ∀ u ∈ Ico y b, way A l r u < x := by
  have he := sub_nonneg.mpr lr
  have late {y : ℝ} (hy : -A ≤ y) (h : Late A (r-l) y) (m : way A l r y < x) (u : ℝ) (hu : u ∈ Ico y b) :
      way A l r u < x := by
    by_contra! far
    have k := hy.trans hu.1
    have L := h.mono ha lr hy hu.1
    have t := late_tangent ha lr k hy L h
    have t' := late_tangent ha lr k (k.trans hu.2.le) L (L.mono ha lr k hu.2.le)
    have pos : 0 < wait A l r u := by
      by_contra! q
      have := mul_nonneg_of_nonpos_of_nonpos q (sub_nonpos.mpr (time_mono ha he hy hu.1))
      linarith
    have lt : time A (r-l) u < time A (r-l) b := by
      refine time_lt ha he k hu.2 ?_
      rcases he.eq_or_lt with q | q
      · right
        by_contra! b0
        have u0 : u < 0 := hu.2.trans_le b0
        rcases L with ⟨g, g'⟩ | ⟨-, g | g⟩
        · rw [← q] at g; nlinarith
        · linarith
        · rw [← q] at g
          nlinarith [pow_pos (show 0 < u^2 by nlinarith) 2]
      · exact .inl q
    nlinarith [mul_pos pos (sub_pos.mpr lt)]
  rcases h with h | h
  · exact late hy h m
  intro u hu
  rcases early_or_late A (r-l) y with E | L
  swap
  · exact late hy L m u hu
  have early {u : ℝ} (yu : y ≤ u) (E' : Early A (r-l) u) : way A l r u < x := by
    have t := early_tangent ha lr hy (hy.trans yu) E E'
    have := mul_nonpos_of_nonpos_of_nonneg h (sub_nonneg.mpr (time_mono ha he hy yu))
    linarith
  rcases early_or_late A (r-l) u with E' | L'
  · exact early hu.1 E'
  · obtain ⟨i, hi, e1, l1⟩ := exists_turn E L' hu.1
    exact late (hy.trans hi.1) l1 (early hi.1 e1) u ⟨hi.2, hu.2⟩

/-- **Before an early level beyond the target the way meets the target once:** every level before a root misses. -/
theorem before_root_early (h : Early A (r-l) c) (hb : -A ≤ b) (bc : b ≤ c) (root : way A l r b ≤ x)
    (far : x < way A l r c) : ∀ u ∈ Ico (-A) b, way A l r u < x := by
  intro u hu
  have he := sub_nonneg.mpr lr
  have E := h.mono ha lr hb bc
  have t := early_tangent ha lr hb (hb.trans bc) E h
  have t' := early_tangent ha lr hb hu.1 E (E.mono ha lr hu.1 hu.2.le)
  have k := sub_nonneg.mpr (time_mono ha he hb bc)
  have pos : 0 < wait A l r b := by
    by_contra! q
    have := mul_nonpos_of_nonpos_of_nonneg q k
    linarith
  have e0 : 0 < r - l := by
    rcases he.eq_or_lt with q | q
    · have c0 : c ≤ 0 := by
        rcases h with ⟨-, k⟩ | ⟨-, k, -⟩ <;> linarith
      rw [← q, time_zero ha hb (bc.trans c0), time_zero ha (hb.trans bc) c0] at t
      linarith
    · exact q
  nlinarith [mul_pos pos (sub_pos.mpr (time_lt ha he hu.1 hu.2 (.inl e0)))]

end

/-! ### The crest -/

/-- The size of the level at which the waiting speed is zero on the early levels, with a held peak. -/
def heldCrest (A r : ℝ) : ℝ := (A/2 + √(A^2/4 - 4*r))/2

/-- There is such a level. It is a crest if `16 * r < A ^ 2`; at `16 * r = A ^ 2` the waiting speed only touches zero
there, and the way grows on. -/
def HeldCrest (A l r : ℝ) : Prop := 16*r ≤ A^2 ∧ A^2 ≤ r - l + heldCrest A r^2

/-- The square of the size of the level at which the waiting speed is zero on the early levels, without a hold. -/
def freeCrest (l r : ℝ) : ℝ := (√((8*r - (r-l))^2 - 48*r^2) - (8*r - (r-l)))/6

/-- There is such a level. It is a crest but where the root in `freeCrest` is zero: there the waiting speed only
touches zero. -/
def FreeCrest (A l r : ℝ) : Prop :=
  8*r ≤ r - l ∧ 48*r^2 ≤ (8*r - (r-l))^2 ∧ 0 ≤ r + freeCrest l r ∧ r - l + freeCrest l r ≤ A^2

private lemma wait_free (ha : 0 < A) (h : y ≤ A) (g : r - l + y^2 ≤ A^2) :
    wait A l r y = r + y^2 + √(r-l+y^2)*y/2 := by
  unfold wait; rw [(row_free ha h g).1, fall_low h, min_eq_right h]

/-- **The crest with a held peak, in closed form:** an early level with the waiting speed zero. -/
theorem held_crest (ha : 0 < A) (h : HeldCrest A l r) :
    Early A (r-l) (-heldCrest A r) ∧ wait A l r (-heldCrest A r) = 0 := by
  obtain ⟨h1, h2⟩ := h
  have s := Real.sq_sqrt (show 0 ≤ A^2/4 - 4*r by linarith)
  have s0 := Real.sqrt_nonneg (A^2/4 - 4*r)
  have low : A/4 ≤ heldCrest A r := by unfold heldCrest; linarith
  have g : A^2 ≤ r - l + (-heldCrest A r)^2 := by rw [neg_sq]; exact h2
  refine ⟨.inl ⟨g, by linarith⟩, ?_⟩
  rw [(held_row ha (by linarith) g).2.2]
  unfold heldCrest; nlinarith

/-- **The crest without a hold, in closed form:** an early level with the waiting speed zero. -/
theorem free_crest (ha : 0 < A) (lr : l ≤ r) (h : FreeCrest A l r) :
    Early A (r-l) (-√(freeCrest l r)) ∧ wait A l r (-√(freeCrest l r)) = 0 := by
  obtain ⟨h1, h2, h3, h4⟩ := h
  have s := Real.sq_sqrt (show 0 ≤ (8*r - (r-l))^2 - 48*r^2 by linarith)
  have s0 := Real.sqrt_nonneg ((8*r - (r-l))^2 - 48*r^2)
  have e6 : 6*freeCrest l r = √((8*r - (r-l))^2 - 48*r^2) - (8*r - (r-l)) := by unfold freeCrest; ring
  have q0 : 0 ≤ freeCrest l r := by linarith
  generalize freeCrest l r = Q at *
  have root : 3*Q^2 + (8*r-(r-l))*Q + 4*r^2 = 0 := by
    rw [show √((8*r - (r-l))^2 - 48*r^2) = 6*Q + (8*r - (r-l)) by linarith] at s
    linarith
  have six : 0 ≤ 6*Q + (8*r-(r-l)) := by linarith
  have sq := Real.sq_sqrt q0
  have he : 0 ≤ r - l := sub_nonneg.mpr lr
  have prod : (2*(r+Q))^2 = (r-l+Q)*Q := by linarith
  have g : r - l + (-√Q)^2 ≤ A^2 := by rw [neg_sq, sq]; exact h4
  refine ⟨.inr ⟨g, by simp, ?_⟩, ?_⟩
  · rw [neg_sq, sq]
    have k : 2*Q + (r-l) ≤ 4*(2*(r+Q)) := by linarith
    have := pow_le_pow_left₀ (by linarith) k 2
    rw [mul_pow, prod] at this
    linarith
  · rw [wait_free ha (by linarith [Real.sqrt_nonneg Q]) g, neg_sq, sq]
    have : √(r-l+Q)*√Q = 2*(r+Q) := by
      rw [← Real.sqrt_mul (by linarith), ← prod, Real.sqrt_sq (by linarith)]
    linarith

private lemma held_found (ha : 0 < A) (yu : y ≤ u) (u0 : u ≤ 0) (g : A^2 ≤ r - l + u^2)
    (up : 0 ≤ wait A l r y) (down : wait A l r u < 0) : HeldCrest A l r ∧ y ≤ -heldCrest A r := by
  have g' : A^2 ≤ r - l + y^2 := by nlinarith
  rw [(held_row ha (by linarith) g).2.2] at down
  rw [(held_row ha (by linarith) g').2.2] at up
  have d : 16*r ≤ A^2 := by nlinarith [sq_nonneg (u + A/4)]
  have s := Real.sq_sqrt (show 0 ≤ A^2/4 - 4*r by linarith)
  have s0 := Real.sqrt_nonneg (A^2/4 - 4*r)
  have up' : -u ≤ heldCrest A r := by
    unfold heldCrest
    by_contra! c
    nlinarith
  have low : heldCrest A r ≤ -y := by
    unfold heldCrest at up' ⊢
    by_contra! c
    have k : -y ≤ (A/2 - √(A^2/4 - 4*r))/2 := by
      by_contra! c'
      nlinarith [mul_pos (sub_pos.mpr c) (sub_pos.mpr c')]
    nlinarith [mul_nonneg (show 0 ≤ (A/2 - √(A^2/4 - 4*r))/2 + u by linarith)
      (show 0 ≤ (A/2 + √(A^2/4 - 4*r))/2 + u by linarith)]
  exact ⟨⟨d, by nlinarith⟩, by linarith⟩

private lemma free_found (ha : 0 < A) (yu : y ≤ u) (u0 : u ≤ 0) (g : r - l + y^2 ≤ A^2) (lr : l ≤ r)
    (up : 0 ≤ wait A l r y) (down : wait A l r u < 0) : FreeCrest A l r ∧ y ≤ -√(freeCrest l r) := by
  have g' : r - l + u^2 ≤ A^2 := by nlinarith
  have he := sub_nonneg.mpr lr
  rw [wait_free ha (by linarith) g'] at down
  rw [wait_free ha (by linarith) g] at up
  have n := Real.sq_sqrt (show 0 ≤ r-l+y^2 by positivity)
  have n' := Real.sq_sqrt (show 0 ≤ r-l+u^2 by positivity)
  have n0 := Real.sqrt_nonneg (r-l+y^2)
  have n0' := Real.sqrt_nonneg (r-l+u^2)
  generalize √(r-l+y^2) = p at *
  generalize √(r-l+u^2) = q at *
  have py : 0 ≤ p*(-y) := mul_nonneg n0 (by linarith)
  have qu : 0 ≤ q*(-u) := mul_nonneg n0' (by linarith)
  have far : 0 ≤ 3*(y^2)^2 + (8*r-(r-l))*y^2 + 4*r^2 := by
    have : (p*(-y))^2 ≤ (2*(r+y^2))^2 := pow_le_pow_left₀ py (by linarith) 2
    rw [mul_pow, n, neg_sq] at this
    linarith
  have uy : u^2 < y^2 := by
    have : y < u := yu.lt_of_ne fun e => by
      subst e
      have : p = q := (sq_eq_sq₀ n0 n0').mp (by rw [n, n'])
      rw [this] at up; linarith
    nlinarith
  have y2 : 0 < y^2 := (sq_nonneg u).trans_lt uy
  have ry : 0 < r + y^2 := by
    have : 0 < p := n0.lt_of_ne fun e => by rw [← e] at n; linarith
    have : 0 < -y := by nlinarith
    linarith [mul_pos ‹0 < p› this]
  obtain ⟨Q, k1, k2, k3, k4⟩ :
      ∃ Q, 0 < Q ∧ Q < y^2 ∧ 0 ≤ r + Q ∧ 3*Q^2 + (8*r-(r-l))*Q + 4*r^2 ≤ 0 := by
    have u2 : 0 < u^2 ∨ r < 0 := by
      rcases (sq_nonneg u).eq_or_lt with z | z
      · have : u = 0 := pow_eq_zero_iff two_ne_zero |>.mp z.symm
        rw [this] at down; exact .inr (by linarith)
      · exact .inl z
    rcases le_total 0 (r+u^2) with c | c
    · have : (2*(r+u^2))^2 < (q*(-u))^2 := pow_lt_pow_left₀ (by linarith) (by linarith) two_ne_zero
      rw [mul_pow q, n', neg_sq] at this
      exact ⟨u^2, by rcases u2 with k | k <;> linarith, uy, c, by linarith⟩
    · have r0 : r < 0 := by rcases u2 with k | k <;> linarith
      exact ⟨-r, by linarith, by linarith, by simp, by nlinarith⟩
  have c0 : 8*r-(r-l) ≤ 0 := by
    by_contra! c
    nlinarith [mul_pos c k1, sq_nonneg r, pow_pos k1 2]
  have d : (6*Q + (8*r-(r-l)))^2 ≤ (8*r-(r-l))^2 - 48*r^2 := by linarith
  have low : Q ≤ freeCrest l r := by
    have := Real.le_sqrt_of_sq_le d
    unfold freeCrest; linarith
  have top : freeCrest l r ≤ y^2 := by
    have s6 : 0 ≤ 6*y^2 + (8*r-(r-l)) := by
      have : 0 ≤ (y^2 - Q)*(3*(y^2+Q) + (8*r-(r-l))) := by linarith
      have := nonneg_of_mul_nonneg_right this (sub_pos.mpr k2)
      linarith
    have : √((8*r - (r-l))^2 - 48*r^2) ≤ 6*y^2 + (8*r-(r-l)) := Real.sqrt_le_iff.mpr ⟨s6, by linarith⟩
    unfold freeCrest; linarith
  refine ⟨⟨by linarith, by linarith [sq_nonneg (6*Q + (8*r-(r-l)))], by linarith, by linarith⟩, ?_⟩
  have : √(freeCrest l r) ≤ -y := Real.sqrt_le_iff.mpr ⟨by linarith, by rw [neg_sq]; exact top⟩
  linarith

/-- **Where the waiting speed is not negative, it stays so or is zero further on,** at one of the two early levels in
closed form. -/
theorem crest_or_rise (ha : 0 < A) (lr : l ≤ r) (hy : -A ≤ y) (up : 0 ≤ wait A l r y) :
    (HeldCrest A l r ∧ y ≤ -heldCrest A r) ∨ (FreeCrest A l r ∧ y ≤ -√(freeCrest l r)) ∨
      ∀ u, y ≤ u → 0 ≤ wait A l r u := by
  by_contra! h
  obtain ⟨h1, h2, u, yu, down⟩ := h
  have zero : Late A (r-l) 0 := by
    rcases le_total (A^2) (r-l+0^2) with k | k
    · exact .inl ⟨k, by linarith⟩
    · exact .inr ⟨k, .inl le_rfl⟩
  have y0 : y ≤ 0 := by
    by_contra! c
    linarith [wait_late ha lr (zero.mono ha lr (by linarith) c.le) hy yu]
  obtain ⟨u, yu, u0, down⟩ : ∃ u, y ≤ u ∧ u ≤ 0 ∧ wait A l r u < 0 := by
    rcases le_total u 0 with k | k
    · exact ⟨u, yu, k, down⟩
    · exact ⟨0, y0, le_rfl, (wait_late ha lr zero (by linarith) k).trans_lt down⟩
  rcases le_total (A^2) (r-l+u^2) with g | g
  · obtain ⟨k, k'⟩ := held_found ha yu u0 g up down
    linarith [h1 k]
  rcases le_total (r-l+y^2) (A^2) with g' | g'
  · obtain ⟨k, k'⟩ := free_found ha yu u0 g' lr up down
    linarith [h2 k]
  have s := Real.sq_sqrt (show 0 ≤ A^2 - (r-l) by nlinarith)
  have s0 := Real.sqrt_nonneg (A^2 - (r-l))
  have b1 : y ≤ -√(A^2-(r-l)) := by
    have : √(A^2-(r-l)) ≤ -y := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
    linarith
  have b2 : -√(A^2-(r-l)) ≤ u := by
    have : -u ≤ √(A^2-(r-l)) := Real.le_sqrt_of_sq_le (by nlinarith)
    linarith
  rcases lt_or_ge (wait A l r (-√(A^2-(r-l)))) 0 with k | k
  · obtain ⟨k, k'⟩ := held_found ha b1 (by linarith) (by rw [neg_sq, s]; linarith) up k
    linarith [h1 k]
  · obtain ⟨k, k'⟩ := free_found ha b2 u0 (by rw [neg_sq, s]; linarith) lr k down
    linarith [h2 k]

/-- **Up to the crest the way grows:** every level below an early one whose waiting speed is not negative gets less far.
At `l = r` the early levels are one motion. -/
theorem before_crest (ha : 0 < A) (lr : l < r) (h : Early A (r-l) b) (hu : -A ≤ u) (ub : u < b)
    (up : 0 ≤ wait A l r b) : way A l r u < way A l r b := by
  by_contra! far
  have he := sub_pos.mpr lr
  have hb := hu.trans ub.le
  have b0 : b ≤ 0 := by rcases h with ⟨-, k⟩ | ⟨-, k, -⟩ <;> linarith
  have E {v : ℝ} (hv : v ∈ Ioc u b) := h.mono ha lr.le (hu.trans hv.1.le) hv.2
  have zero {v : ℝ} (hv : v ∈ Ioc u b) : wait A l r v = 0 := by
    have k := hu.trans hv.1.le
    have w := up.trans (wait_early ha lr.le h k hv.2)
    have t := early_tangent ha lr.le k hu (E hv) (h.mono ha lr.le hu ub.le)
    have t' := early_tangent ha lr.le hb k h (E hv)
    have := mul_nonneg up (sub_nonneg.mpr (time_mono ha he.le k hv.2))
    have lt := time_lt ha he.le hu hv.1 (.inl he)
    by_contra q
    nlinarith [mul_pos (lt_of_le_of_ne w (Ne.symm q)) (sub_pos.mpr lt)]
  obtain ⟨s, s0, hs⟩ : ∃ s, 0 < s ∧ b = u + 4*s := ⟨(b-u)/4, by linarith, by ring⟩
  have m1 : u + s ∈ Ioc u b := ⟨by linarith, by linarith⟩
  have m2 : u + 2*s ∈ Ioc u b := ⟨by linarith, by linarith⟩
  have m3 : u + 3*s ∈ Ioc u b := ⟨by linarith, by linarith⟩
  have m4 : b ∈ Ioc u b := ⟨ub, le_rfl⟩
  rcases le_total (A^2) (r - l + (u+2*s)^2) with g | g
  · have g1 : A^2 ≤ r - l + (u+s)^2 := by nlinarith
    have z1 := zero m1
    have z2 := zero m2
    rw [(held_row ha (by linarith) g1).2.2] at z1
    rw [(held_row ha (by linarith) g).2.2] at z2
    have low : 4*(u+2*s) ≤ -A := by
      rcases E m2 with ⟨-, k⟩ | ⟨k, k', j⟩
      · exact k
      by_contra! q
      have small : 16*(u+2*s)^2 < A^2 := by nlinarith
      rw [show (u+2*s)^2 + (r-l) = A^2 by linarith] at j
      have big : 15*A^2 < 16*(r-l) := by linarith
      nlinarith [mul_pos (pow_pos ha 2) (sub_pos.mpr small), mul_pos (sub_pos.mpr big) (sub_pos.mpr big),
        mul_pos (pow_pos ha 2) (sub_pos.mpr big)]
    nlinarith
  · have free {v : ℝ} (hv : v ∈ Ioc u b) (k : u + 2*s ≤ v) : 3*(v^2)^2 + (8*r-(r-l))*v^2 + 4*r^2 = 0 := by
      have v0 := hv.2.trans b0
      have g' : r - l + v^2 ≤ A^2 := by nlinarith
      have z := zero hv
      rw [wait_free ha (by linarith) g'] at z
      have q := Real.sq_sqrt (show 0 ≤ r - l + v^2 by positivity)
      have z' : (√(r-l+v^2)*v)^2 = (2*(r+v^2))^2 := by
        rw [show √(r-l+v^2)*v = -(2*(r+v^2)) by linarith]; ring
      rw [mul_pow, q] at z'
      linarith
    have z2 := free m2 le_rfl
    have z3 := free m3 (by linarith)
    have z4 := free m4 (by linarith)
    have o3 : (u+3*s)^2 < (u+2*s)^2 := by nlinarith
    have o4 : b^2 < (u+3*s)^2 := by nlinarith
    generalize (u+2*s)^2 = P at *
    generalize (u+3*s)^2 = Q at *
    generalize b^2 = R at *
    have k1 : 3*(P+Q) + (8*r-(r-l)) = 0 :=
      (mul_eq_zero.mp (show (P-Q)*(3*(P+Q) + (8*r-(r-l))) = 0 by linarith)).resolve_left (by linarith)
    have k2 : 3*(Q+R) + (8*r-(r-l)) = 0 :=
      (mul_eq_zero.mp (show (Q-R)*(3*(Q+R) + (8*r-(r-l))) = 0 by linarith)).resolve_left (by linarith)
    linarith

/-- **The two ends and the crest are enough:** where they miss the target, everything between them does. -/
theorem clear_closed {x : ℝ} (ha : 0 < A) (lr : l ≤ r) (hy : -A ≤ y) (m : way A l r y < x) (m' : way A l r b < x)
    (c : HeldCrest A l r → -heldCrest A r ∈ Icc y b → way A l r (-heldCrest A r) < x)
    (c' : FreeCrest A l r → -√(freeCrest l r) ∈ Icc y b → way A l r (-√(freeCrest l r)) < x) :
    Clear A l r x y b := by
  rcases lt_or_ge b y with q | yb
  · exact fun u hu => absurd (hu.1.trans hu.2) q.not_ge
  rcases le_total (wait A l r y) 0 with k | k
  · rcases early_or_late A (r-l) y with E | L
    · refine clear_probe ha lr hy E le_rfl yb ?_ m'
      rw [max_eq_left k, sub_self]; linarith
    · exact clear_late ha lr hy L m m'
  have key {q : ℝ} (yq : y ≤ q) (E : Early A (r-l) q) (z : wait A l r q = 0)
      (m : q ∈ Icc y b → way A l r q < x) : Clear A l r x y b := by
    rcases le_total q b with j | j
    · refine clear_probe ha lr hy E yq j ?_ m'
      rw [z]; simpa using m ⟨yq, j⟩
    · refine clear_rising ha lr hy (fun u hu => ?_) m'
      rw [← z]; exact wait_early ha lr E (hy.trans hu.1) (hu.2.trans j)
  rcases crest_or_rise ha lr hy k with ⟨j, j'⟩ | ⟨j, j'⟩ | j
  · exact key j' (held_crest ha j).1 (held_crest ha j).2 (c j)
  · exact key j' (free_crest ha lr j).1 (free_crest ha lr j).2 (c' j)
  · exact clear_rising ha lr hy (fun u hu => j u hu.1) m'

/-! ### Levels and motions -/

variable {D v a w f V T c g x : ℝ}

/-- Twice the way that a level has to go for the displacement `D`: `2 * W` in `docs/math.md`. -/
def goal (D v a w f : ℝ) : ℝ := 2*(D + offset v a - offset w f)

/-- The furthest motion of the duration `T` has the level `y` and the cruise `c`. -/
def Row (v a w f V A T y c : ℝ) : Prop :=
  -f ≤ y ∧ -A ≤ y ∧ a ≤ peak A (base w f - base v a) y ∧ 0 ≤ c ∧
    (c = 0 ∨ (0 ≤ y ∧ base w f + fall A y = V)) ∧ (y ≤ 0 ∨ base w f + fall A y ≤ V) ∧
    T + a - f = time A (base w f - base v a) y + c

/-- The speeds are read so that `r` is not below `l`. At `l = r` a single rising line from `a` to `f` may be a
motion; the last part says that it has a level, which it has not where `a ≤ f < 0`. The other reading, backwards in
time, then passes. -/
def Reads (v a w f : ℝ) : Prop :=
  base v a ≤ base w f ∧ (base v a < base w f ∨ 0 ≤ f ∨ f < a)

/-- One of the two readings always passes. -/
theorem reads_or (v a w f : ℝ) : Reads v a w f ∨ Reads w (-f) v (-a) := by
  unfold Reads base
  rcases lt_trichotomy (v - a^2/2) (w - f^2/2) with h | h | h
  · exact .inl ⟨h.le, .inl h⟩
  · rcases le_or_gt 0 f with k | k
    · exact .inl ⟨h.le, .inr (.inl k)⟩
    rcases le_or_gt a 0 with j | j
    · exact .inr ⟨by simpa using h.ge, .inr (.inl (by linarith))⟩
    · exact .inl ⟨h.le, .inr (.inr (by linarith))⟩
  · exact .inr ⟨by simpa using h.le, .inl (by simpa using h)⟩

/-- A contact has a level. -/
private lemma level_of_fits (ha : 0 < A) (hs : Reads v a w f) (sv : base v a ≤ V) {p z h k : ℝ}
    (fit : Fits v a w f V A T p z h k c) :
    ∃ y, Row v a w f V A T y c ∧ way A (base v a) (base w f) y + 2*V*c = goal (area v a w f p z h k c) v a w f := by
  obtain ⟨⟨ap, fz, pz, pA, zA, h0, k0, c0, ph, zk, cp, ht⟩, eq, cv, cap⟩ := fit
  have ex : ∃ m, m = base v a + gain p h := ⟨_, rfl⟩
  obtain ⟨m, hm⟩ := ex
  rw [← hm] at eq cv cap
  have goal_eq : goal (area v a w f p z h k c) v a w f =
      (m + base v a)*(2*p+h) + (m + base w f)*(2*z+k) + 2*m*c := by
    unfold goal area; rw [← hm]; ring
  rcases lt_or_ge p 0 with pn | p0
  · -- A single line that rises through its whole length.
    obtain rfl : h = 0 := ph.resolve_right (by linarith)
    have z0 : 0 < z := by linarith
    have zkn := mul_nonneg z0.le k0
    unfold gain at hm eq
    have e0 : base w f - base v a = 0 := by nlinarith [hs.1]
    have zk0 : z*k = 0 := by nlinarith
    obtain rfl : k = 0 := by
      rcases mul_eq_zero.mp zk0 with q | q
      · linarith
      · exact q
    have zp : z = -p := by nlinarith
    obtain rfl : c = 0 := cp.resolve_right (by rintro ⟨q, -⟩; linarith)
    have f0 : 0 ≤ f := by
      rcases hs.2 with q | q | q
      · linarith
      · exact q
      · linarith
    have g0 : fall A 0 = 0 := by rw [fall_low ha.le]; ring
    have t0 : time A (base w f - base v a) 0 = 0 := by rw [e0]; exact time_zero ha (by linarith) le_rfl
    have p0' : peak A (base w f - base v a) 0 = 0 := by
      rw [e0, (row_free ha ha.le (by nlinarith)).1]; simp
    refine ⟨0, ⟨by linarith, by linarith, by rw [p0']; linarith, le_rfl, .inl rfl, .inl le_rfl, ?_⟩, ?_⟩
    · rw [t0]; linarith
    · rw [goal_eq]
      unfold way
      rw [p0', g0, e0, show hold A 0 0 = 0 from (row_free ha ha.le (by nlinarith)).2, min_eq_right ha.le,
        max_eq_left (by linarith), zp]
      obtain rfl : m = base w f + p^2 := by rw [eq, zp]; ring
      have : base v a = base w f := by linarith
      rw [this]; ring
  have mz : min A (z+k) = z ∧ max 0 (z+k-A) = k := by
    rcases zk with rfl | rfl
    · rw [add_zero]; exact ⟨min_eq_right zA, max_eq_left (by linarith)⟩
    · exact ⟨min_eq_left (by linarith), by rw [add_sub_cancel_left]; exact max_eq_right k0⟩
  have fz' : fall A (z+k) = gain z k := by unfold fall; rw [mz.1, mz.2]
  have pk : peak A (base w f - base v a) (z+k) = p ∧ hold A (base w f - base v a) (z+k) = h := by
    unfold peak hold
    rw [fz', show base w f - base v a + gain z k = gain p h by linarith, Blocked.ramp_gain ha p0 pA h0 ph]
    exact ⟨rfl, rfl⟩
  refine ⟨z+k, ⟨by linarith, ?_, by rw [pk.1]; exact ap, c0, ?_, ?_, ?_⟩, ?_⟩
  · linarith
  · rcases cv with q | q
    · exact .inl q
    rcases cp with q' | q'
    · exact .inl q'
    · exact .inr ⟨by linarith [q'.2], by rw [fz', ← eq, q]⟩
  · rw [fz', ← eq]
    rcases cap with q | q | q
    · right
      have p00 : p = 0 := le_antisymm q p0
      have : h = 0 := ph.resolve_right (by rw [p00]; exact ha.ne)
      rw [hm, p00, this]; unfold gain; linarith
    · rcases zk with q' | q'
      · left; linarith
      · linarith
    · exact .inr q
  · unfold time; rw [pk.1, pk.2, mz.1, mz.2]; linarith
  · unfold way
    rw [pk.1, pk.2, mz.1, mz.2, goal_eq, fz', ← eq]
    rcases cv with q | q
    · rw [q]; ring
    · rw [q]

lemma safe_base (hv : Safe v a V A) : base v a ≤ V := by
  unfold base; linarith [hv.2.2.2.1, sq_nonneg a]

/-- **Every motion has a level that goes at least as far.** -/
theorem exists_level (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hs : Reads v a w f)
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) :
    ∃ y c, Row v a w f V A T y c ∧ goal D v a w f ≤ way A (base v a) (base w f) y + 2*V*c := by
  obtain ⟨_, m⟩ := hm
  obtain ⟨U, p, z, h, k, c, fit, rfl⟩ := (domain_of_motion m).upper hv hw
  obtain ⟨y, row, e⟩ := level_of_fits ha hs (safe_base hv) fit
  refine ⟨y, c, row, ?_⟩
  have := (Upper.greatest ⟨p, z, h, k, c, fit, rfl⟩ hv hw).2 ⟨_, m⟩
  rw [e]; unfold goal; linarith

/-- **The row of a level is a motion.** -/
theorem Row.motion (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (lr : base v a ≤ base w f)
    (row : Row v a w f V A T y c) (e : way A (base v a) (base w f) y + 2*V*c = goal D v a w f) :
    ∃ g, BoundaryMotion D v a w f V A 1 T g := by
  obtain ⟨fy, Ay, ap, c0, cv, cap, t⟩ := row
  have he : 0 ≤ base w f - base v a := sub_nonneg.mpr lr
  have fn : 0 ≤ fall A y := by
    rcases le_total 0 y with q | q
    · exact fall_nonneg q ha
    · rw [fall_low (by linarith)]; positivity
  obtain ⟨p0, pA, h0, ph, gp⟩ := ramp_spec (g := base w f - base v a + fall A y) ha (by linarith)
  have zk : max 0 (y-A) = 0 ∨ min A y = A := by
    rcases le_total y A with q | q
    · exact .inl (max_eq_left (by linarith))
    · exact .inr (min_eq_left q)
  have pz : 0 ≤ peak A (base w f - base v a) y + min A y := by
    rcases le_total 0 y with q | q
    · exact add_nonneg p0 (le_min ha.le q)
    · have : -y ≤ peak A (base w f - base v a) y := by
        refine le_min (by linarith) (Real.le_sqrt_of_sq_le ?_)
        rw [fall_low (by linarith)]; nlinarith
      rw [min_eq_right (by linarith)]; linarith
  have eq : base v a + gain (peak A (base w f - base v a) y) (hold A (base w f - base v a) y) =
      base w f + gain (min A y) (max 0 (y-A)) := by
    have : gain (peak A (base w f - base v a) y) (hold A (base w f - base v a) y) = _ := gp
    rw [this]; unfold fall; ring
  have fit : Fits v a w f V A T (peak A (base w f - base v a) y) (min A y) (hold A (base w f - base v a) y)
      (max 0 (y-A)) c := by
    refine ⟨⟨ap, le_min (by linarith [hw.2.1]) fy, pz, pA, min_le_left _ _, h0, le_max_left _ _, c0, ph, zk, ?_,
      by unfold time at t; linarith⟩, eq, ?_, ?_⟩
    · rcases cv with q | q
      · exact .inl q
      · exact .inr ⟨p0, le_min ha.le q.1⟩
    · rcases cv with q | q
      · exact .inl q
      · right; rw [eq]; exact q.2
    · rcases cap with q | q
      · exact .inr (.inl ((min_le_right _ _).trans q))
      · right; right; rw [eq]; exact q
  have m := fit.motion hv hw
  have : area v a w f (peak A (base w f - base v a) y) (min A y) (hold A (base w f - base v a) y)
      (max 0 (y-A)) c = D := by
    unfold area
    rw [eq]
    unfold goal way fall at e
    rcases cv with q | ⟨-, q⟩
    · rw [q] at e ⊢; linarith
    · unfold fall at q; rw [q] at e ⊢; linarith
  rw [this] at m
  exact ⟨_, m⟩

lemma fall_lt (ha : 0 < A) (h : 0 ≤ y) (yu : y < u) : fall A y < fall A u := by
  have f1 {t : ℝ} (q : A ≤ t) : fall A t = A*t := by
    unfold fall gain; rw [min_eq_left q, max_eq_right (by linarith)]; ring
  rcases le_total u A with q | q
  · rw [fall_low (yu.le.trans q), fall_low q]; nlinarith
  rcases le_total y A with q' | q'
  · rw [fall_low q', f1 q]
    rcases q'.eq_or_lt with rfl | k <;> nlinarith
  · rw [f1 q', f1 q]; nlinarith

section
variable (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hs : Reads v a w f)
include ha hv hw hs

/-! ### The first motion -/

omit ha hv hw hs in
/-- **Every motion takes at least the change of its acceleration.** -/
theorem change_le (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) : |f-a| ≤ T :=
  (domain_of_motion hm.choose_spec).1

omit ha hv hw hs in
private lemma row_gap {y c : ℝ} (row : Row v a w f V A T y c) (a0 : 0 ≤ a) (aA : a ≤ A)
    (lr : base v a ≤ base w f) (hg : g^2 ≤ a^2 - (base w f - base v a)) : y ≤ -g ∨ g ≤ y := by
  obtain ⟨-, -, ap, -⟩ := row
  rcases le_total A y with q | q
  · right
    have : g ≤ a := by nlinarith
    linarith
  have n : 0 ≤ base w f - base v a + y^2 := by nlinarith [sq_nonneg y]
  have : a ≤ √(base w f - base v a + y^2) := by
    unfold peak ramp at ap
    rw [fall_low q] at ap
    exact ap.trans (min_le_right _ _)
  have := pow_le_pow_left₀ a0 this 2
  rw [Real.sq_sqrt n] at this
  by_contra! h
  nlinarith

omit ha in
/-- The levels before `y` are no motions: they are below `-f`, or have a peak below `a`. -/
def First (v a w f y : ℝ) : Prop :=
  y ≤ -f ∨ (0 ≤ a ∧ 0 ≤ y ∧ f < y ∧ y^2 ≤ a^2 - (base w f - base v a))

omit ha hv hw in
private lemma first_level {y b c : ℝ} (aA : a ≤ A) (h : First v a w f y)
    (row : Row v a w f V A T b c) : y ≤ b := by
  rcases h with q | ⟨a0, y0, fy, q⟩
  · exact q.trans row.1
  · rcases row_gap row a0 aA hs.1 q with k | k
    · linarith [row.1]
    · exact k

omit hv hw hs in
private lemma time_change (he : e ≤ b) : time A e y ≤ time A b y := by
  have := Blocked.ramp_le ha (add_le_add_left he (fall A y))
  unfold time peak hold
  linarith [this.1, this.2]

/-- **Nothing is shorter than the first motion,** wherever it ends. Where the end speeds are met up to an error, `e`
is a lower bound of the difference `r - l`. -/
theorem first_le (h : First v a w f y) (hy : -A ≤ y) (he : e ≤ base w f - base v a)
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) : time A e y ≤ T + a - f := by
  obtain ⟨b, c, row, -⟩ := exists_level ha hv hw hs hm
  have := time_mono ha (sub_nonneg.mpr hs.1) hy (first_level hs hv.2.1 h row)
  have t := time_change ha (y := y) he
  obtain ⟨-, -, -, c0, -, -, e⟩ := row
  linarith

/-- **The first motion is the answer to every target that it ends near enough to.** -/
theorem first_answer {t : ℝ} (h : First v a w f y) (row : Row v a w f V A T y 0)
    (near : |way A (base v a) (base w f) y - goal D v a w f| ≤ 2*t) :
    (∃ d g, |d - D| ≤ t ∧ BoundaryMotion d v a w f V A 1 T g) ∧
      ∀ T', (∃ g, BoundaryMotion D v a w f V A 1 T' g) → T ≤ T' := by
  constructor
  · obtain ⟨g, m⟩ := row.motion (D := way A (base v a) (base w f) y/2 - offset v a + offset w f) ha hv hw hs.1
      (by unfold goal; ring)
    refine ⟨_, g, ?_, m⟩
    unfold goal at near
    rw [abs_le] at near ⊢
    constructor <;> linarith [near.1, near.2]
  · intro T' hm
    have := first_le ha hv hw hs h row.2.1 le_rfl hm
    linarith [row.2.2.2.2.2.2]

/-! ### Nothing earlier -/

/-- **Past a gap:** if the levels up to `-g` miss the target and those between `-g` and `g` have a peak below `a`,
a motion takes at least the time of the level `g`. -/
theorem past_gap (hy : y ≤ -f) (a0 : 0 ≤ a) (g0 : 0 ≤ g) (hg : g^2 ≤ a^2 - (base w f - base v a))
    (miss : Clear A (base v a) (base w f) (goal D v a w f) y (-g))
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) : time A (base w f - base v a) g ≤ T + a - f := by
  obtain ⟨b, c, row, far⟩ := exists_level ha hv hw hs hm
  have he : 0 ≤ base w f - base v a := sub_nonneg.mpr hs.1
  rcases row_gap row a0 hv.2.1 hs.1 hg with k | k
  · rcases row.2.2.2.2.1 with q | q
    · rw [q, mul_zero, add_zero] at far
      exact absurd (miss b ⟨hy.trans row.1, k⟩) far.not_gt
    · -- A cruise is at a level from zero on.
      have b0 : b = g := by linarith [q.1]
      obtain ⟨-, -, -, c0, -, -, e⟩ := row
      rw [← b0]; linarith
  · have := time_mono ha he (by linarith) k
    obtain ⟨-, -, -, c0, -, -, e⟩ := row
    linarith

/-- **Onward:** from a level `y` that no motion is below, every level before `b` misses the target. Then a motion takes
at least the time of the level `b` and, at the speed limit, of the cruise that is still short of the target. -/
theorem onward {b q : ℝ} (hV : 0 < V)
    (start : First v a w f y ∨ (time A (base w f - base v a) y ≤ T + a - f ∧
      (0 < base w f - base v a ∨ 0 < y) ∧ (y ≤ 0 ∨ base w f + fall A y ≤ V)))
    (hb : -A ≤ b) (miss : ∀ u ∈ Ico y b, way A (base v a) (base w f) u < goal D v a w f)
    (cruise : q = 0 ∨ (0 ≤ b ∧ base w f + fall A b = V))
    (last : way A (base v a) (base w f) b + 2*V*q ≤ goal D v a w f)
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) :
    time A (base w f - base v a) b + q ≤ T + a - f := by
  obtain ⟨u, c, row, far⟩ := exists_level ha hv hw hs hm
  have he : 0 ≤ base w f - base v a := sub_nonneg.mpr hs.1
  have row' := row
  obtain ⟨fu, Au, ap, c0, cv, cap, t⟩ := row'
  by_contra! short
  have yu : y ≤ u := by
    rcases start with h | ⟨h1, h2, h3⟩
    · exact first_level hs hv.2.1 h row
    by_contra! uy
    have lt := time_lt ha he Au uy h2
    rcases cv with z | ⟨z, z'⟩
    · linarith
    · have := fall_lt ha z uy
      rcases h3 with k | k <;> linarith
  rcases lt_or_ge u b with ub | bu
  · have m := miss u ⟨yu, ub⟩
    rcases cv with z | ⟨z, z'⟩
    · rw [z] at far; linarith
    rcases cruise with k | ⟨-, k⟩
    swap
    · linarith [fall_lt ha z ub]
    have L : Late A (base w f - base v a) u := by
      rcases le_total (A^2) (base w f - base v a + u^2) with j | j
      · exact .inl ⟨j, by linarith⟩
      · exact .inr ⟨j, .inl z⟩
    have tan := late_tangent ha hs.1 Au hb L (L.mono ha hs.1 Au ub.le)
    have fast : V ≤ wait A (base v a) (base w f) u := by
      unfold wait
      have p0 : 0 ≤ peak A (base w f - base v a) u := (Blocked.ramp_nonneg ha _).1
      have := mul_nonneg p0 (le_min ha.le z)
      linarith
    rw [k] at short last
    have lt : c < time A (base w f - base v a) b - time A (base w f - base v a) u := by linarith
    nlinarith [mul_lt_mul_of_pos_left lt hV, mul_nonneg (sub_nonneg.mpr fast) (c0.trans lt.le)]
  · have tm := time_mono ha he hb bu
    rcases cruise with k | ⟨k, k'⟩
    · linarith
    have ub : u = b := by
      rcases bu.eq_or_lt with j | j
      · exact j.symm
      · rcases cap with i | i
        · linarith
        · linarith [fall_lt ha k j]
    rw [ub] at far t
    have : c < q := by linarith
    nlinarith [mul_pos hV (sub_pos.mpr this)]

/-- **The least time:** a row that reaches the target and that no motion is shorter than. -/
theorem least_of_row (row : Row v a w f V A T y c)
    (reach : way A (base v a) (base w f) y + 2*V*c = goal D v a w f)
    (none : ∀ T', (∃ g, BoundaryMotion D v a w f V A 1 T' g) →
      time A (base w f - base v a) y + c ≤ T' + a - f) :
    IsLeast {T | ∃ g, BoundaryMotion D v a w f V A 1 T g} T :=
  ⟨row.motion ha hv hw hs.1 reach, fun T' hm => by linarith [none T' hm, row.2.2.2.2.2.2]⟩

end

/-- **The root is the least time:** no motion is below the level `y`, the levels from `y` to `c` miss the target, the
waiting speed has turned at `c`, and the row of a later level `b` reaches the target. -/
theorem root_least {b : ℝ} (ha : 0 < A) (hV : 0 < V) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hs : Reads v a w f)
    (start : ∀ T', (∃ g, BoundaryMotion D v a w f V A 1 T' g) → First v a w f y ∨
      (time A (base w f - base v a) y ≤ T' + a - f ∧ (0 < base w f - base v a ∨ 0 < y) ∧
        (y ≤ 0 ∨ base w f + fall A y ≤ V)))
    (hc : -A ≤ c) (yc : y ≤ c) (miss : Clear A (base v a) (base w f) (goal D v a w f) y c)
    (turn : Late A (base w f - base v a) c ∨ wait A (base v a) (base w f) c ≤ 0)
    (row : Row v a w f V A T b 0) (root : way A (base v a) (base w f) b = goal D v a w f) :
    IsLeast {T | ∃ g, BoundaryMotion D v a w f V A 1 T g} T := by
  refine least_of_row ha hv hw hs row (by rw [root]; ring) fun T' hm => ?_
  refine onward ha hv hw hs hV (start T' hm) row.2.1 (fun u hu => ?_) (.inl rfl) (by rw [root]; simp) hm
  rcases le_total u c with q | q
  · exact miss u ⟨hu.1, q⟩
  · exact before_root ha hs.1 hc turn (miss c ⟨yc, le_rfl⟩) root.le u ⟨q, hu.2⟩

/-- **The root before the crest is the least time:** no motion is below the level `y`, and the row of the level `b`
reaches the target. Either an early level at or after `b` is beyond the target, or `b` is early itself and its waiting
speed is not negative, as at the crest; with `l = r` such a `b` is the first motion (`first_answer`). -/
theorem root_least_early {b : ℝ} (ha : 0 < A) (hV : 0 < V) (hv : Safe v a V A) (hw : Safe w (-f) V A)
    (hs : Reads v a w f) (hy : -A ≤ y)
    (start : ∀ T', (∃ g, BoundaryMotion D v a w f V A 1 T' g) → First v a w f y ∨
      (time A (base w f - base v a) y ≤ T' + a - f ∧ (0 < base w f - base v a ∨ 0 < y) ∧
        (y ≤ 0 ∨ base w f + fall A y ≤ V)))
    (rising : (∃ c, b ≤ c ∧ Early A (base w f - base v a) c ∧
        goal D v a w f < way A (base v a) (base w f) c) ∨
      (base v a < base w f ∧ Early A (base w f - base v a) b ∧ 0 ≤ wait A (base v a) (base w f) b))
    (row : Row v a w f V A T b 0) (root : way A (base v a) (base w f) b = goal D v a w f) :
    IsLeast {T | ∃ g, BoundaryMotion D v a w f V A 1 T g} T := by
  refine least_of_row ha hv hw hs row (by rw [root]; ring) fun T' hm => ?_
  refine onward ha hv hw hs hV (start T' hm) row.2.1 (fun u hu => ?_) (.inl rfl) (by rw [root]; simp) hm
  rcases rising with ⟨c, bc, E, far⟩ | ⟨lr, E, up⟩
  · exact before_root_early ha hs.1 E row.2.1 bc root.le far u ⟨hy.trans hu.1, hu.2⟩
  · exact root ▸ before_crest ha lr E (hy.trans hu.1) hu.2 up

/-- **Nothing earlier, without a gap:** the first level, the crest if it lies between, and the level `b` miss the
target. No motion takes less time than `b`, with a cruise that is still too short. -/
theorem nothing_earlier {b q : ℝ} (ha : 0 < A) (hV : 0 < V) (hv : Safe v a V A) (hw : Safe w (-f) V A)
    (hs : Reads v a w f) (hy : -A ≤ y) (hb : -A ≤ b) (first : First v a w f y)
    (m : way A (base v a) (base w f) y < goal D v a w f) (m' : way A (base v a) (base w f) b < goal D v a w f)
    (c1 : HeldCrest A (base v a) (base w f) → -heldCrest A (base w f) ∈ Icc y b →
      way A (base v a) (base w f) (-heldCrest A (base w f)) < goal D v a w f)
    (c2 : FreeCrest A (base v a) (base w f) → -√(freeCrest (base v a) (base w f)) ∈ Icc y b →
      way A (base v a) (base w f) (-√(freeCrest (base v a) (base w f))) < goal D v a w f)
    (cruise : q = 0 ∨ (0 ≤ b ∧ base w f + fall A b = V ∧
      way A (base v a) (base w f) b + 2*V*q ≤ goal D v a w f))
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) :
    time A (base w f - base v a) b + q ≤ T + a - f := by
  have k := clear_closed ha hs.1 hy m m' c1 c2
  refine onward ha hv hw hs hV (.inl first) hb (fun u hu => k u ⟨hu.1, hu.2.le⟩)
    (cruise.imp id fun h => ⟨h.1, h.2.1⟩) ?_ hm
  rcases cruise with h | h
  · rw [h]; linarith
  · exact h.2.2

/-- **Nothing earlier, past a gap:** up to the gap as in `nothing_earlier`. Behind the gap the same direction or the
other one is short of its target: `D'` to `f'` is any reading of the same joint, and `y'` one of its levels that takes
no longer than the end of the gap. -/
theorem nothing_earlier_gap {b q D' v' a' w' f' y' : ℝ} (ha : 0 < A) (hV : 0 < V) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) (hs : Reads v a w f) (fA : f ≤ A) (a0 : 0 ≤ a) (g0 : 0 ≤ g)
    (hg : g^2 ≤ a^2 - (base w f - base v a))
    (m : way A (base v a) (base w f) (-f) < goal D v a w f)
    (m' : way A (base v a) (base w f) (-g) < goal D v a w f)
    (c1 : HeldCrest A (base v a) (base w f) → -heldCrest A (base w f) ∈ Icc (-f) (-g) →
      way A (base v a) (base w f) (-heldCrest A (base w f)) < goal D v a w f)
    (c2 : FreeCrest A (base v a) (base w f) → -√(freeCrest (base v a) (base w f)) ∈ Icc (-f) (-g) →
      way A (base v a) (base w f) (-√(freeCrest (base v a) (base w f))) < goal D v a w f)
    (hv' : Safe v' a' V A) (hw' : Safe w' (-f') V A) (hs' : Reads v' a' w' f')
    (same : ∀ T, (∃ g, BoundaryMotion D v a w f V A 1 T g) → ∃ g, BoundaryMotion D' v' a' w' f' V A 1 T g)
    (y0 : 0 < y') (hb : y' ≤ b) (slow : base w' f' + fall A y' ≤ V)
    (behind : time A (base w' f' - base v' a') y' + f' - a' ≤ time A (base w f - base v a) g + f - a)
    (n : way A (base v' a') (base w' f') y' < goal D' v' a' w' f')
    (n' : way A (base v' a') (base w' f') b < goal D' v' a' w' f')
    (cruise : q = 0 ∨ (base w' f' + fall A b = V ∧
      way A (base v' a') (base w' f') b + 2*V*q ≤ goal D' v' a' w' f'))
    (hm : ∃ g, BoundaryMotion D v a w f V A 1 T g) :
    time A (base w' f' - base v' a') b + q ≤ T + a' - f' := by
  have p := past_gap ha hv hw hs le_rfl a0 g0 hg
    (clear_closed ha hs.1 (by linarith) m m' c1 c2) hm
  have L : Late A (base w' f' - base v' a') y' := by
    rcases le_total (A^2) (base w' f' - base v' a' + y'^2) with j | j
    · exact .inl ⟨j, by linarith⟩
    · exact .inr ⟨j, .inl y0.le⟩
  have k := clear_late ha hs'.1 (by linarith) L n n'
  refine onward ha hv' hw' hs' hV (.inr ⟨by linarith, .inr y0, .inr slow⟩) (by linarith)
    (fun u hu => k u ⟨hu.1, hu.2.le⟩) (cruise.imp id fun h => ⟨by linarith, h.1⟩) ?_ (same T hm)
  rcases cruise with h | h
  · rw [h]; linarith
  · exact h.2

/-! ### The four readings of a joint, and its units -/

/-- **Mirrored,** a joint has the same durations: this is the other direction. -/
theorem mirror_iff {J : ℝ} : (∃ g, BoundaryMotion (-D) (-v) (-a) (-w) (-f) V A J T g) ↔
    ∃ g, BoundaryMotion D v a w f V A J T g := by
  have one {D v a w f : ℝ} (h : ∃ g, BoundaryMotion D v a w f V A J T g) :
      ∃ g, BoundaryMotion (-D) (-v) (-a) (-w) (-f) V A J T g := by
    obtain ⟨g, m⟩ := h
    exact ⟨_, by simpa only [Recovery.Bounds.mirror, Recovery.Bounds.symmetric, neg_neg] using
      Recovery.Motion.reflect m⟩
  exact ⟨fun h => by simpa only [neg_neg] using one h, one⟩

/-- **Backwards in time** a joint has the same durations: this is the reading for `r < l`. -/
theorem back_iff {J : ℝ} (hV : 0 < V) (ha : 0 < A) (hJ : 0 < J) :
    (∃ g, BoundaryMotion D w (-f) v (-a) V A J T g) ↔ ∃ g, BoundaryMotion D v a w f V A J T g := by
  have one {D v a w f : ℝ} (h : ∃ g, BoundaryMotion D v a w f V A J T g) :
      ∃ g, BoundaryMotion D w (-f) v (-a) V A J T g := by
    obtain ⟨g, m⟩ := h
    have r := Recovery.Motion.reverse (L := .symmetric V A J hV ha hJ) m
    exact ⟨_, by simpa only [Recovery.Limits.reverse, Recovery.Limits.symmetric,
      Recovery.Bounds.symmetric, neg_neg] using r⟩
  exact ⟨fun h => by simpa only [neg_neg] using one h, one⟩

private lemma stretch {J s : ℝ} (hs : 0 < s) {g : ℝ → ℝ} (m : BoundaryMotion D v a w f V A J T g) :
    BoundaryMotion (s^2*D) (s*v) a (s*w) f (s*V) A (J/s) (s*T) (fun t => g (t/s)) := by
  have inside {t : ℝ} (ht : t ∈ Icc 0 (s*T)) : t/s ∈ Icc 0 T :=
    ⟨div_nonneg ht.1 hs.le, by rw [div_le_iff₀ hs]; linarith [ht.2]⟩
  have speed (t : ℝ) : PositionJerkState1D.vel (s*v) (fun t => g (t/s)) t = s*PositionJerkState1D.vel v g (t/s) := by
    unfold PositionJerkState1D.vel PositionJerk1D.velocity
    rw [intervalIntegral.integral_comp_div (fun t => g t) hs.ne', zero_div, smul_eq_mul]; ring
  have cancel : s*T/s = T := by field_simp
  refine ⟨mul_nonneg hs.le m.time_nonneg, by simpa using m.acc_start, by simpa only [cancel] using m.acc_end,
    fun x hx t ht => ?_, fun t ht => m.acc_bound _ (inside ht), fun t ht => ?_, ?_, ?_⟩
  · refine (m.jerk _ (inside hx) _ (inside ht)).trans (le_of_eq ?_)
    rw [← sub_div, abs_div, abs_of_pos hs]
    ring
  · rw [speed]
    have := m.vel_bound _ (inside ht)
    simp only [mem_Icc] at this ⊢
    constructor <;> nlinarith [this.1, this.2]
  · rw [speed, cancel, m.vel_end]
  · have := m.displacement
    simp_rw [speed]
    rw [intervalIntegral.integral_const_mul,
      intervalIntegral.integral_comp_div (fun t => PositionJerkState1D.vel v g t) hs.ne', zero_div, cancel, this,
      smul_eq_mul]
    ring

/-- **Units in which the jerk limit is 1 and accelerations stay as they are:** speeds and times are multiplied by
`J`, distances by `J ^ 2`. -/
theorem units_iff {J : ℝ} (hJ : 0 < J) : (∃ g, BoundaryMotion (J^2*D) (J*v) a (J*w) f (J*V) A 1 (J*T) g) ↔
    ∃ g, BoundaryMotion D v a w f V A J T g := by
  constructor
  · rintro ⟨g, m⟩
    have := stretch (inv_pos.mpr hJ) m
    refine ⟨fun t => g (t / J⁻¹), ?_⟩
    convert this using 1 <;> field_simp
  · rintro ⟨g, m⟩
    have := stretch hJ m
    rw [div_self hJ.ne'] at this
    exact ⟨_, this⟩

/-! ### Near a root -/

section
variable {F F' : ℝ → ℝ} {d s t z δ : ℝ}

private lemma root_grow (hF : ∀ z ∈ Icc y b, HasDerivAt F (F' z) z) (slope : ∀ z ∈ Icc y b, s ≤ F' z)
    {p q : ℝ} (hp : p ∈ Icc y b) (hq : q ∈ Icc y b) (pq : p ≤ q) : s*(q-p) ≤ F q - F p := by
  refine (convex_Icc y b).mul_sub_le_image_sub_of_le_deriv (fun z hz => (hF z hz).continuousAt.continuousWithinAt)
    (fun z hz => (hF z (interior_subset hz)).differentiableAt.differentiableWithinAt)
    (fun z hz => ?_) p hp q hq pq
  rw [(hF z (interior_subset hz)).deriv]; exact slope z (interior_subset hz)

/-- **A small value is near the root,** where the slope is at least `s`. -/
theorem root_close (hF : ∀ z ∈ Icc y b, HasDerivAt F (F' z) z) (hs : 0 < s) (slope : ∀ z ∈ Icc y b, s ≤ F' z)
    (hx : x ∈ Icc y b) (hz : z ∈ Icc y b) (root : F z = 0) (small : |F x| ≤ d) : |x-z| ≤ d/s := by
  rw [abs_le] at small
  rw [le_div_iff₀ hs]
  rcases le_total x z with h | h
  · have := root_grow hF slope hx hz h
    rw [abs_of_nonpos (by linarith)]; linarith
  · have := root_grow hF slope hz hx h
    rw [abs_of_nonneg (by linarith)]; linarith

/-- **There is a root near a small value,** and it is the only one near it. Before it `F` is negative. -/
theorem root_near (hF : ∀ z ∈ Icc (x-δ) (x+δ), HasDerivAt F (F' z) z) (hs : 0 < s)
    (slope : ∀ z ∈ Icc (x-δ) (x+δ), s ≤ F' z) (small : |F x| ≤ d) (room : d ≤ s*δ) :
    ∃ z, |x-z| ≤ d/s ∧ F z = 0 ∧ (∀ u ∈ Ico (x-δ) z, F u < 0) ∧ ∀ u ∈ Ioc z (x+δ), 0 < F u := by
  have d0 : 0 ≤ d := (abs_nonneg _).trans small
  have δ0 : 0 ≤ δ := by by_contra! c; nlinarith
  have mono : StrictMonoOn F (Icc (x-δ) (x+δ)) := by
    refine strictMonoOn_of_deriv_pos (convex_Icc _ _) (fun z hz => (hF z hz).continuousAt.continuousWithinAt)
      fun z hz => ?_
    rw [(hF z (interior_subset hz)).deriv]; exact hs.trans_le (slope z (interior_subset hz))
  have hx : x ∈ Icc (x-δ) (x+δ) := ⟨by linarith, by linarith⟩
  have hl : x-δ ∈ Icc (x-δ) (x+δ) := ⟨le_rfl, by linarith⟩
  have hr : x+δ ∈ Icc (x-δ) (x+δ) := ⟨by linarith, le_rfl⟩
  have k1 := root_grow hF slope hl hx hx.1
  have k2 := root_grow hF slope hx hr hx.2
  have sm := abs_le.mp small
  obtain ⟨z, hz, root⟩ := intermediate_value_Icc (show x-δ ≤ x+δ by linarith)
    (fun z hz => (hF z hz).continuousAt.continuousWithinAt)
    (show (0:ℝ) ∈ Icc _ _ from ⟨by linarith, by linarith⟩)
  exact ⟨z, root_close hF hs slope hx hz root small, root,
    fun u hu => root ▸ mono ⟨hu.1, hu.2.le.trans hz.2⟩ hz hu.2,
    fun u hu => root ▸ mono hz ⟨hz.1.trans hu.1.le, hu.2⟩ hu.1⟩

end

/-! ### The four equations of the last step

`x` is what `goal` is, `t` the unknown. Each is the miss of a level times a positive factor. The last lemma of each
group bounds the slope within `δ` of a computed `t` by numbers at `t`. -/

/-- No hold, in `t = p + z`. -/
def freePoly (l r x t : ℝ) : ℝ := t^4 + 4*(l+r)*t^2 - 2*x*t - (r-l)^2

def freeSlope (l r x t : ℝ) : ℝ := 4*t^3 + 8*(l+r)*t - 2*x

/-- A held peak, in the level `t`. -/
def heldPoly (A l r x t : ℝ) : ℝ := (l+r+t^2)*(A^2+(r-l)+t^2) + 2*A*t*(2*r+t^2) - A*x

def heldSlope (A l r t : ℝ) : ℝ := 2*t*(A^2 + (r-l) + (l+r) + 2*t^2) + 2*A*(2*r+3*t^2)

/-- Both held, in the peak speed `t`. -/
def bothPoly (A l r x t : ℝ) : ℝ := t^2 + A^2*t + (A^2*(l+r) - l^2 - r^2 - A*x)/2

def bothSlope (A t : ℝ) : ℝ := 2*t + A^2

/-- At the speed limit, in the cruise `t` after the level `y`. -/
def cruisePoly (A l r x V y t : ℝ) : ℝ := way A l r y + 2*V*t - x

variable {t z δ : ℝ}

theorem free_deriv : HasDerivAt (freePoly l r x) (freeSlope l r x t) t := by
  have := (((hasDerivAt_pow 4 t).add ((hasDerivAt_pow 2 t).const_mul (4*(l+r)))).sub
    ((hasDerivAt_id t).const_mul (2*x))).sub_const ((r-l)^2)
  refine this.congr_deriv ?_
  unfold freeSlope; norm_num; ring

theorem held_deriv : HasDerivAt (heldPoly A l r x) (heldSlope A l r t) t := by
  have h2 := hasDerivAt_pow 2 t
  have := (((h2.const_add (l+r)).mul (h2.const_add (A^2+(r-l)))).add
    (((hasDerivAt_id t).const_mul (2*A)).mul (h2.const_add (2*r)))).sub_const (A*x)
  refine this.congr_deriv ?_
  unfold heldSlope; norm_num; ring

theorem both_deriv : HasDerivAt (bothPoly A l r x) (bothSlope A t) t := by
  have := ((hasDerivAt_pow 2 t).add ((hasDerivAt_id t).const_mul (A^2))).add_const ((A^2*(l+r) - l^2 - r^2 - A*x)/2)
  refine this.congr_deriv ?_
  unfold bothSlope; norm_num

theorem cruise_deriv : HasDerivAt (cruisePoly A l r x V y) (2*V) t := by
  have := (((hasDerivAt_id t).const_mul (2*V)).const_add (way A l r y)).sub_const x
  exact this.congr_deriv (by simp)

/-- **The slope without a hold.** -/
theorem free_slope (h : |z-t| ≤ δ) :
    freeSlope l r x t - δ*(12*(|t|+δ)^2 + 8*|l+r|) ≤ freeSlope l r x z := by
  have δ0 := (abs_nonneg _).trans h
  have hz : |z| ≤ |t| + δ := by linarith [abs_sub_abs_le_abs_sub z t]
  have ht : |t| ≤ |t| + δ := by linarith
  have e : freeSlope l r x t - freeSlope l r x z = -((z-t)*(4*(z^2+z*t+t^2) + 8*(l+r))) := by unfold freeSlope; ring
  have b1 : |4*(z^2+z*t+t^2) + 8*(l+r)| ≤ 12*(|t|+δ)^2 + 8*|l+r| := by
    have m (p q : ℝ) (hp : |p| ≤ |t|+δ) (hq : |q| ≤ |t|+δ) : |p*q| ≤ (|t|+δ)^2 := by
      rw [abs_mul, sq]; exact mul_le_mul hp hq (abs_nonneg _) ((abs_nonneg _).trans hp)
    have m1 := abs_le.mp (m z z hz hz)
    have m2 := abs_le.mp (m z t hz ht)
    have m3 := abs_le.mp (m t t ht ht)
    have m4 := abs_le.mp (le_refl |l+r|)
    rw [abs_le]; constructor <;> linarith [m1.1, m1.2, m2.1, m2.2, m3.1, m3.2, m4.1, m4.2]
  have := (neg_le_abs _).trans ((abs_mul _ _).le.trans (mul_le_mul h b1 (abs_nonneg _) δ0))
  linarith

/-- **The slope with a held peak.** -/
theorem held_slope (ha : 0 < A) (h : |z-t| ≤ δ) :
    heldSlope A l r t - δ*(2*|A^2 + 2*r| + 12*(|t|+δ)^2 + 12*A*(|t|+δ)) ≤ heldSlope A l r z := by
  have δ0 := (abs_nonneg _).trans h
  have hz : |z| ≤ |t| + δ := by linarith [abs_sub_abs_le_abs_sub z t]
  have ht : |t| ≤ |t| + δ := by linarith
  have e : heldSlope A l r t - heldSlope A l r z =
      -((z-t)*(2*(A^2+2*r) + 4*(z^2+z*t+t^2) + 6*A*(z+t))) := by unfold heldSlope; ring
  have b1 : |2*(A^2+2*r) + 4*(z^2+z*t+t^2) + 6*A*(z+t)| ≤ 2*|A^2 + 2*r| + 12*(|t|+δ)^2 + 12*A*(|t|+δ) := by
    have m (p q : ℝ) (hp : |p| ≤ |t|+δ) (hq : |q| ≤ |t|+δ) : |p*q| ≤ (|t|+δ)^2 := by
      rw [abs_mul, sq]; exact mul_le_mul hp hq (abs_nonneg _) ((abs_nonneg _).trans hp)
    have m1 := abs_le.mp (m z z hz hz)
    have m2 := abs_le.mp (m z t hz ht)
    have m3 := abs_le.mp (m t t ht ht)
    have m4 := abs_le.mp (le_refl |A^2+2*r|)
    have hz' := abs_le.mp hz
    have ht' := abs_le.mp ht
    have n1 := mul_le_mul_of_nonneg_left (show z + t ≤ 2*(|t|+δ) by linarith [hz'.2, ht'.2]) ha.le
    have n2 := mul_le_mul_of_nonneg_left (show -(2*(|t|+δ)) ≤ z + t by linarith [hz'.1, ht'.1]) ha.le
    rw [abs_le]; constructor <;> linarith [m1.1, m1.2, m2.1, m2.2, m3.1, m3.2, m4.1, m4.2]
  have := (neg_le_abs _).trans ((abs_mul _ _).le.trans (mul_le_mul h b1 (abs_nonneg _) δ0))
  linarith

/-- **The slope with both holds.** At the speed limit the slope is `2 * V` everywhere. -/
theorem both_slope (h : |z-t| ≤ δ) : bothSlope A t - 2*δ ≤ bothSlope A z := by
  unfold bothSlope; linarith [(abs_le.mp h).1]

/-- **The level of a sum `t` without a hold,** its duration and what it misses. -/
theorem free_level (ha : 0 < A) (lr : l ≤ r) (ht : 0 < t) (top : (t + (r-l)/t)/2 ≤ A) :
    time A (r-l) ((t - (r-l)/t)/2) = 2*t ∧ freePoly l r x t = 2*t*(way A l r ((t - (r-l)/t)/2) - x) := by
  obtain ⟨n, hn⟩ : ∃ n, (r-l)/t = n := ⟨_, rfl⟩
  have e : r - l = t*n := by rw [← hn]; field_simp
  have n0 : 0 ≤ n := by rw [← hn]; exact div_nonneg (sub_nonneg.mpr lr) ht.le
  rw [hn] at top ⊢
  have sq : r - l + ((t-n)/2)^2 = ((t+n)/2)^2 := by rw [e]; ring
  have yA : (t-n)/2 ≤ A := by linarith
  obtain ⟨p, h⟩ := row_free (e := r-l) ha yA (by rw [sq]; exact pow_le_pow_left₀ (by linarith) top 2)
  rw [sq, Real.sqrt_sq (by linarith)] at p
  obtain rfl : r = l + t*n := by linarith
  unfold time way freePoly
  rw [p, h, fall_low yA, min_eq_right yA, max_eq_left (by linarith)]
  constructor <;> ring

/-- **A level with a held peak,** its duration and what it misses. -/
theorem held_level (ha : 0 < A) (h : t ≤ A) (g : A^2 ≤ r - l + t^2) :
    time A (r-l) t = ((t+A)^2 + (r-l))/A ∧ heldPoly A l r x t = A*(way A l r t - x) := by
  obtain ⟨p, q, -⟩ := held_row ha h g
  refine ⟨p, ?_⟩
  rw [q]; unfold heldPoly; field_simp; ring

/-- **A level with both holds,** its duration and what it misses, in terms of its peak speed. -/
theorem both_level (ha : 0 < A) (h : A ≤ y) (g : A^2 ≤ r - l + fall A y) :
    time A (r-l) y = (2*(r + fall A y) - l - r)/A + 2*A ∧
      2*bothPoly A l r x (r + fall A y) = A*(way A l r y - x) := by
  have f1 : fall A y = A*y := by unfold fall gain; rw [min_eq_left h, max_eq_right (by linarith)]; ring
  have p : peak A (r-l) y = A ∧ hold A (r-l) y = (r - l + fall A y)/A - A := by
    unfold peak hold; rw [Blocked.ramp_high ha g]; exact ⟨rfl, rfl⟩
  unfold time way bothPoly
  rw [p.1, p.2, f1, min_eq_left h, max_eq_right (by linarith)]
  constructor <;> field_simp <;> ring

/-- Near a held peak the duration changes at most four times as much as the level. -/
theorem held_time (ha : 0 < A) (yu : y ≤ u) (hu : u ≤ A) (g : A^2 ≤ r - l + y^2)
    (g' : A^2 ≤ r - l + u^2) : time A (r-l) u - time A (r-l) y ≤ 4*(u-y) := by
  rw [(held_row ha hu g').1, (held_row ha (yu.trans hu) g).1, ← sub_div, div_le_iff₀ ha]
  nlinarith [mul_nonneg (sub_nonneg.mpr yu) (show 0 ≤ 2*A - u - y by linarith)]

end
end Trajectories.LeastTime
