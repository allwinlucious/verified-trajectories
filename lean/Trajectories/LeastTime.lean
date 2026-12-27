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
    time A (r-l) y = Blocked.ramps A l r (r + fall A y) ∧
      way A l r y = 2*Blocked.dist A l r (r + fall A y) ∧
      wait A l r y = Blocked.rate A l r (r + fall A y) := by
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
    exact Blocked.ramps_mono ha (by linarith [fall_mono y0 yu ha])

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

private lemma chain_early' (h1 : time A (r-l) y ≤ time A (r-l) b ∧ wait A l r b ≤ wait A l r y ∧ Below A l r b y)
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
    · rw [s, s']; exact Blocked.rate_mono ha (by linarith)
    · have := Blocked.tangent (l := l) (r := r) (m := r + fall A y) (n := r + fall A u) ha (by linarith)
        (by linarith) (by linarith) (by linarith)
      unfold Above; rw [t, t', w, w', s]; linarith
    · have := Blocked.tangent (l := l) (r := r) (m := r + fall A u) (n := r + fall A y) ha (by linarith)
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

/-- The size of the level of a crest whose peak is held. -/
def heldCrest (A r : ℝ) : ℝ := (A/2 + √(A^2/4 - 4*r))/2

/-- There is such a crest: the waiting speed turns negative while the peak is held. -/
def HeldCrest (A l r : ℝ) : Prop := 16*r ≤ A^2 ∧ A^2 ≤ r - l + heldCrest A r^2

/-- The square of the size of the level of a crest without a hold. -/
def freeCrest (l r : ℝ) : ℝ := (√((8*r - (r-l))^2 - 48*r^2) - (8*r - (r-l)))/6

/-- There is such a crest. -/
def FreeCrest (A l r : ℝ) : Prop :=
  8*r ≤ r - l ∧ 48*r^2 ≤ (8*r - (r-l))^2 ∧ 0 ≤ r + freeCrest l r ∧ r - l + freeCrest l r ≤ A^2

private lemma wait_free (ha : 0 < A) (h : y ≤ A) (g : r - l + y^2 ≤ A^2) :
    wait A l r y = r + y^2 + √(r-l+y^2)*y/2 := by
  unfold wait; rw [(row_free ha h g).1, fall_low h, min_eq_right h]

/-- **The crest with a held peak, in closed form.** -/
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

/-- **The crest without a hold, in closed form.** -/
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
  obtain ⟨Q, k1, k2, k3, k4⟩ : ∃ Q, 0 < Q ∧ Q < y^2 ∧ 0 ≤ r + Q ∧ 3*Q^2 + (8*r-(r-l))*Q + 4*r^2 ≤ 0 := by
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

/-- **Where the waiting speed is not negative, it stays so or there is a crest further on,** at one of the two levels
in closed form. -/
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

end
end Trajectories.LeastTime
