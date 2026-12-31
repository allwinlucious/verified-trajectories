/-
docs/math.md, chapter 6, "How the program searches": how the feasible durations of one jerk-limited axis lie.

From the first duration on at which the furthest motion passes acceleration zero while it falls (`Steady`), the
distance that can be reached, as a function of the duration, first falls and then rises. So each direction blocks
at most one interval of durations, and a search by bisection finds its end. The jerk limit is `1`.
-/
import Trajectories.FixedDuration

namespace Trajectories.Blocked

open Set
open PositionJerkState1D (BoundaryMotion)
open PositionJerkGeneral1D FixedDuration

noncomputable section

variable {D v a w f V A P N T T' l r m n p z h k c : ℝ}

/-! ### Two ramps that meet at the speed `m`, from the extended end speeds `l` and `r`

The first ramp is under the limit `P`, the last one under `N`. -/

/-- How long both ramps take. -/
def ramps (P N l r m : ℝ) : ℝ :=
  2*((ramp P (m-l)).1 + (ramp N (m-r)).1) + (ramp P (m-l)).2 + (ramp N (m-r)).2

/-- How far they go. -/
def dist (P N l r m : ℝ) : ℝ :=
  ((m+l)*(2*(ramp P (m-l)).1 + (ramp P (m-l)).2) + (m+r)*(2*(ramp N (m-r)).1 + (ramp N (m-r)).2))/2

/-- How fast the distance grows with the duration. -/
def rate (P N l r m : ℝ) : ℝ := m + (ramp P (m-l)).1 * (ramp N (m-r)).1/2

lemma ramp_low {g : ℝ} (ha : 0 < A) (h : g ≤ A^2) : ramp A g = (√g, 0) := by
  have : g/A ≤ A := by rw [div_le_iff₀ ha]; nlinarith
  rw [ramp, min_eq_right (Real.sqrt_le_iff.mpr ⟨ha.le, h⟩), max_eq_left (by linarith)]

lemma ramp_high {g : ℝ} (ha : 0 < A) (h : A^2 ≤ g) : ramp A g = (A, g/A - A) := by
  have : A ≤ g/A := by rw [le_div_iff₀ ha]; nlinarith
  rw [ramp, min_eq_left (Real.le_sqrt_of_sq_le h), max_eq_right (by linarith)]

lemma ramp_nonneg (ha : 0 < A) (g : ℝ) : 0 ≤ (ramp A g).1 ∧ 0 ≤ (ramp A g).2 :=
  ⟨le_min ha.le (Real.sqrt_nonneg _), le_max_left _ _⟩

lemma ramp_le (ha : 0 < A) {g g' : ℝ} (h : g ≤ g') :
    (ramp A g).1 ≤ (ramp A g').1 ∧ (ramp A g).2 ≤ (ramp A g').2 :=
  ⟨min_le_min le_rfl (Real.sqrt_le_sqrt h),
    max_le_max le_rfl (sub_le_sub_right (div_le_div_of_nonneg_right h ha.le) _)⟩

/-- A contact with nonnegative switches consists of ramps. -/
lemma ramp_gain (ha : 0 < A) (p0 : 0 ≤ p) (pA : p ≤ A) (h0 : 0 ≤ h) (ph : h = 0 ∨ p = A) :
    ramp A (gain p h) = (p, h) := by
  unfold gain
  rcases ph with rfl | rfl
  · rw [mul_zero, add_zero, ramp_low ha (by nlinarith), Real.sqrt_sq p0]
  · rw [ramp_high ha (by nlinarith)]
    congr 1
    field_simp; ring

lemma ramps_mono (hP : 0 < P) (hN : 0 < N) (h : m ≤ n) : ramps P N l r m ≤ ramps P N l r n := by
  have x := ramp_le hP (sub_le_sub_right h l)
  have y := ramp_le hN (sub_le_sub_right h r)
  unfold ramps; linarith [x.1, x.2, y.1, y.2]

lemma rate_mono (hP : 0 < P) (hN : 0 < N) (h : m ≤ n) : rate P N l r m ≤ rate P N l r n := by
  have x := ramp_le hP (sub_le_sub_right h l)
  have y := ramp_le hN (sub_le_sub_right h r)
  have := mul_le_mul x.1 y.1 (ramp_nonneg hN _).1 (ramp_nonneg hP _).1
  unfold rate; linarith

/-- The distance lies above its tangent. -/
private def Above (P N l r m n : ℝ) : Prop :=
  rate P N l r m * (ramps P N l r n - ramps P N l r m) ≤ dist P N l r n - dist P N l r m

private lemma above_symm (h : Above N P r l m n) : Above P N l r m n := by
  unfold Above rate ramps dist at *; linarith

-- No holds: `q - p` and `s - z` are the changes of the two switches.
private lemma above_none {q s : ℝ} (p0 : 0 ≤ p) (z0 : 0 ≤ z) (q0 : 0 ≤ q) (s0 : 0 ≤ s)
    (e : q^2 - p^2 = s^2 - z^2) (pz : z ≤ p) :
    0 ≤ (q^2-p^2)*((q-p)+(s-z)) + p*(q-p)^2 + z*(s-z)^2 + (p-z)*((s-z)-(q-p))*((q-p)+(s-z))/2 := by
  have t1 : 0 ≤ (q^2-p^2)*(q-p) := by
    rw [show (q^2-p^2)*(q-p) = (q-p)^2*(q+p) by ring]; positivity
  have t2 : 0 ≤ (q^2-p^2)*(s-z) := by
    rw [e, show (s^2-z^2)*(s-z) = (s-z)^2*(s+z) by ring]; positivity
  have sq : s ≤ q := by
    refine abs_le_of_sq_le_sq' ?_ q0 |>.2
    nlinarith
  have t3 : 0 ≤ ((s-z)-(q-p))*((q-p)+(s-z)) := by
    rcases (add_nonneg s0 z0).eq_or_lt with t | t
    · have : s = 0 := by linarith
      have : z = 0 := by linarith
      subst s z
      have : q = p := by
        have : q^2 = p^2 := by linarith
        exact (sq_eq_sq₀ q0 p0).mp this
      rw [this]; simp
    · have k : (q-p)*(q+p) = (s-z)*(s+z) := by linarith
      have k2 : ((q-p)*(s+z))^2 ≤ ((s-z)*(s+z))^2 := by
        rw [← k, mul_pow, mul_pow]
        exact mul_le_mul_of_nonneg_left (pow_le_pow_left₀ t.le (by linarith) 2) (sq_nonneg _)
      rw [mul_pow, mul_pow] at k2
      have := le_of_mul_le_mul_right k2 (pow_pos t 2)
      nlinarith
  have t4 := mul_nonneg (sub_nonneg.mpr pz) t3
  have t5 := mul_nonneg p0 (sq_nonneg (q-p))
  have t6 := mul_nonneg z0 (sq_nonneg (s-z))
  nlinarith

private lemma above_low (hP : 0 < P) (hN : 0 < N) (lm : l ≤ m) (rm : r ≤ m) (ln : l ≤ n) (rn : r ≤ n)
    (h1 : m - l ≤ P^2) (h2 : n - l ≤ P^2) (h3 : m - r ≤ N^2) (h4 : n - r ≤ N^2) :
    Above P N l r m n := by
  unfold Above rate ramps dist
  rw [ramp_low hP h1, ramp_low hP h2, ramp_low hN h3, ramp_low hN h4]
  dsimp only
  have e1 := Real.sq_sqrt (sub_nonneg.mpr lm)
  have e2 := Real.sq_sqrt (sub_nonneg.mpr ln)
  have e3 := Real.sq_sqrt (sub_nonneg.mpr rm)
  have e4 := Real.sq_sqrt (sub_nonneg.mpr rn)
  have n1 := Real.sqrt_nonneg (m-l)
  have n2 := Real.sqrt_nonneg (n-l)
  have n3 := Real.sqrt_nonneg (m-r)
  have n4 := Real.sqrt_nonneg (n-r)
  generalize √(m-l) = p at e1 n1 ⊢
  generalize √(n-l) = q at e2 n2 ⊢
  generalize √(m-r) = z at e3 n3 ⊢
  generalize √(n-r) = s at e4 n4 ⊢
  obtain rfl : l = m - p^2 := by linarith
  obtain rfl : r = m - z^2 := by linarith
  obtain rfl : n = m - p^2 + q^2 := by linarith
  have e : q^2 - p^2 = s^2 - z^2 := by linarith
  rcases le_total z p with o | o
  · have := above_none n1 n3 n2 n4 e o
    have s2 : s^2 = q^2 - p^2 + z^2 := by linarith
    nlinarith
  · have := above_none n3 n1 n4 n2 e.symm o
    have s2 : s^2 = q^2 - p^2 + z^2 := by linarith
    nlinarith

private lemma above_mixed (hP : 0 < P) (hN : 0 < N) (rm : r ≤ m) (rn : r ≤ n)
    (h1 : P^2 ≤ m - l) (h2 : P^2 ≤ n - l) (h3 : m - r ≤ N^2) (h4 : n - r ≤ N^2) :
    Above P N l r m n := by
  unfold Above rate ramps dist
  rw [ramp_high hP h1, ramp_high hP h2, ramp_low hN h3, ramp_low hN h4]
  dsimp only
  have e3 := Real.sq_sqrt (sub_nonneg.mpr rm)
  have e4 := Real.sq_sqrt (sub_nonneg.mpr rn)
  have n3 := Real.sqrt_nonneg (m-r)
  have n4 := Real.sqrt_nonneg (n-r)
  obtain ⟨h, hh⟩ : ∃ h, (m-l)/P - P = h := ⟨_, rfl⟩
  obtain ⟨g, hg⟩ : ∃ g, (n-l)/P - P = g := ⟨_, rfl⟩
  rw [hh, hg]
  have eh : m - l = P*(P+h) := by rw [← hh]; field_simp; ring
  have eg : n - l = P*(P+g) := by rw [← hg]; field_simp; ring
  generalize √(m-r) = z at e3 n3 ⊢
  generalize √(n-r) = s at e4 n4 ⊢
  obtain rfl : r = m - z^2 := by linarith
  obtain rfl : l = m - P*(P+h) := by linarith
  obtain rfl : n = m + P*(g-h) := by linarith
  have e : P*(g-h) = s^2 - z^2 := by linarith
  have t1 : 0 ≤ (P+z)*(s-z)^2 := by positivity
  have t2 : 0 ≤ P*(g-h)^2 := mul_nonneg hP.le (sq_nonneg _)
  have t3 : 0 ≤ (s-z)*(P*(g-h)) := by
    rw [e, show (s-z)*(s^2-z^2) = (s-z)^2*(s+z) by ring]; positivity
  have key : (m + P*(g-h) + (m - P*(P+h)))*(2*P+g) + (m + P*(g-h) + (m - z^2))*(2*s+0)
      - ((m + (m - P*(P+h)))*(2*P+h) + (m + (m - z^2))*(2*z+0))
      - 2*((m + P*z/2)*(2*(P+s)+g+0 - (2*(P+z)+h+0))) =
      (P+z)*(s-z)^2 + P*(g-h)^2 + 2*((s-z)*(P*(g-h))) := by
    linear_combination (P + z) * e
  linarith

private lemma above_high (hP : 0 < P) (hN : 0 < N) (h1 : P^2 ≤ m - l) (h2 : P^2 ≤ n - l) (h3 : N^2 ≤ m - r)
    (h4 : N^2 ≤ n - r) : Above P N l r m n := by
  unfold Above rate ramps dist
  rw [ramp_high hP h1, ramp_high hP h2, ramp_high hN h3, ramp_high hN h4]
  dsimp only
  have t : 0 ≤ (n-m)^2/P + (n-m)^2/N := by positivity
  have id : ((n+l)*(2*P+((n-l)/P-P)) + (n+r)*(2*N+((n-r)/N-N)))/2 -
      ((m+l)*(2*P+((m-l)/P-P)) + (m+r)*(2*N+((m-r)/N-N)))/2 -
      (m+P*N/2)*(2*(P+N)+((n-l)/P-P)+((n-r)/N-N) - (2*(P+N)+((m-l)/P-P)+((m-r)/N-N))) =
      ((n-m)^2/P + (n-m)^2/N)/2 := by field_simp; ring
  linarith

/-- Tangents chain through a speed in between. -/
private lemma above_trans (hP : 0 < P) (hN : 0 < N) {b : ℝ} (bet : m ≤ b ∧ b ≤ n ∨ n ≤ b ∧ b ≤ m)
    (h1 : Above P N l r m b) (h2 : Above P N l r b n) : Above P N l r m n := by
  unfold Above at *
  have : 0 ≤ (rate P N l r b - rate P N l r m) * (ramps P N l r n - ramps P N l r b) := by
    rcases bet with ⟨x, y⟩ | ⟨x, y⟩
    · exact mul_nonneg (sub_nonneg.mpr (rate_mono hP hN x)) (sub_nonneg.mpr (ramps_mono hP hN y))
    · exact mul_nonneg_of_nonpos_of_nonpos (sub_nonpos.mpr (rate_mono hP hN y))
        (sub_nonpos.mpr (ramps_mono hP hN x))
  nlinarith

/-- **The distance of two ramps lies above all its tangents,** as a function of their duration. -/
theorem tangent (hP : 0 < P) (hN : 0 < N) (lm : l ≤ m) (rm : r ≤ m) (ln : l ≤ n) (rn : r ≤ n) :
    rate P N l r m * (ramps P N l r n - ramps P N l r m) ≤ dist P N l r n - dist P N l r m := by
  -- Pairs on one side of both speeds at which a hold starts.
  have near {m n : ℝ} (lm : l ≤ m) (rm : r ≤ m) (ln : l ≤ n) (rn : r ≤ n)
      (x : m ≤ l+P^2 ∧ n ≤ l+P^2 ∨ l+P^2 ≤ m ∧ l+P^2 ≤ n)
      (y : m ≤ r+N^2 ∧ n ≤ r+N^2 ∨ r+N^2 ≤ m ∧ r+N^2 ≤ n) : Above P N l r m n := by
    rcases x with ⟨x1, x2⟩ | ⟨x1, x2⟩ <;> rcases y with ⟨y1, y2⟩ | ⟨y1, y2⟩
    · exact above_low hP hN lm rm ln rn (by linarith) (by linarith) (by linarith) (by linarith)
    · exact above_symm (above_mixed hN hP lm ln (by linarith) (by linarith) (by linarith) (by linarith))
    · exact above_mixed hP hN rm rn (by linarith) (by linarith) (by linarith) (by linarith)
    · exact above_high hP hN (by linarith) (by linarith) (by linarith) (by linarith)
  have p0 := sq_nonneg P
  have n0 := sq_nonneg N
  -- Pairs on one side of the second speed.
  have half {m n : ℝ} (lm : l ≤ m) (rm : r ≤ m) (ln : l ≤ n) (rn : r ≤ n)
      (y : m ≤ r+N^2 ∧ n ≤ r+N^2 ∨ r+N^2 ≤ m ∧ r+N^2 ≤ n) : Above P N l r m n := by
    rcases le_total m (l+P^2) with x1 | x1 <;> rcases le_total n (l+P^2) with x2 | x2
    · exact near lm rm ln rn (.inl ⟨x1, x2⟩) y
    · refine above_trans hP hN (.inl ⟨x1, x2⟩) (near lm rm (by linarith) (by linarith) (.inl ⟨x1, le_rfl⟩) ?_)
        (near (by linarith) (by linarith) ln rn (.inr ⟨le_rfl, x2⟩) ?_)
      · exact y.imp (fun y => ⟨y.1, by linarith⟩) (fun y => ⟨y.1, by linarith⟩)
      · exact y.imp (fun y => ⟨by linarith, y.2⟩) (fun y => ⟨by linarith, y.2⟩)
    · refine above_trans hP hN (.inr ⟨x2, x1⟩) (near lm rm (by linarith) (by linarith) (.inr ⟨x1, le_rfl⟩) ?_)
        (near (by linarith) (by linarith) ln rn (.inl ⟨le_rfl, x2⟩) ?_)
      · exact y.imp (fun y => ⟨y.1, by linarith⟩) (fun y => ⟨y.1, by linarith⟩)
      · exact y.imp (fun y => ⟨by linarith, y.2⟩) (fun y => ⟨by linarith, y.2⟩)
    · exact near lm rm ln rn (.inr ⟨x1, x2⟩) y
  rcases le_total m (r+N^2) with y1 | y1 <;> rcases le_total n (r+N^2) with y2 | y2
  · exact half lm rm ln rn (.inl ⟨y1, y2⟩)
  · exact above_trans hP hN (.inl ⟨y1, y2⟩) (half lm rm (by linarith) (by linarith) (.inl ⟨y1, le_rfl⟩))
      (half (by linarith) (by linarith) ln rn (.inr ⟨le_rfl, y2⟩))
  · exact above_trans hP hN (.inr ⟨y2, y1⟩) (half lm rm (by linarith) (by linarith) (.inr ⟨y1, le_rfl⟩))
      (half (by linarith) (by linarith) ln rn (.inl ⟨le_rfl, y2⟩))
  · exact half lm rm ln rn (.inr ⟨y1, y2⟩)

/-! ### The distance that can be reached, as a function of the duration -/

/-- At this duration the furthest motion passes acceleration zero as it falls, or its falling line ends there. -/
def Steady (v a w f V A T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V A T p z h k c ∧ 0 ≤ p ∧ 0 ≤ z

/-- How fast `reach` changes with the duration, up to a positive amount once the axis cruises. -/
def slope (v a w f V A T : ℝ) : ℝ :=
  let q := contact v a w f V A T
  base v a + gain q.p q.h + q.p*q.z/2

/-- The contact as ramps to its peak speed. -/
private lemma as_ramps (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A)
    (fit : Fits v a w f V A T p z h k c) (p0 : 0 ≤ p) (z0 : 0 ≤ z) :
    ∃ m, m = base v a + gain p h ∧ base v a ≤ m ∧ base w f ≤ m ∧ m ≤ V ∧ 0 ≤ c ∧ (c = 0 ∨ m = V) ∧
      ramp A (m - base v a) = (p, h) ∧ ramp A (m - base w f) = (z, k) ∧
      T = ramps A A (base v a) (base w f) m + c + f - a ∧
      area v a w f p z h k c = dist A A (base v a) (base w f) m + m*c - offset v a + offset w f ∧
      rate A A (base v a) (base w f) m = m + p*z/2 := by
  obtain ⟨⟨_, _, _, pA, zA, h0, k0, c0, ph, zk, _, time⟩, eq, cv, cap⟩ := fit
  have x1 : 0 ≤ gain p h := add_nonneg (sq_nonneg _) (mul_nonneg p0 h0)
  have x2 : 0 ≤ gain z k := add_nonneg (sq_nonneg _) (mul_nonneg z0 k0)
  have r1 : ramp A (base v a + gain p h - base v a) = (p, h) := by
    rw [add_sub_cancel_left, ramp_gain ha p0 pA h0 ph]
  have r2 : ramp A (base v a + gain p h - base w f) = (z, k) := by
    rw [eq, add_sub_cancel_left, ramp_gain ha z0 zA k0 zk]
  have top : base v a + gain p h ≤ V := by
    have bv : base v a ≤ V := by unfold base; linarith [hv.2.2.2.1, sq_nonneg a]
    rcases cap with x | x | x
    · have : p = 0 := le_antisymm x p0
      have : h = 0 := ph.resolve_right (by rw [this]; exact ha.ne)
      simp [gain, *]
    · have : z = 0 := le_antisymm x z0
      have : k = 0 := zk.resolve_right (by rw [this]; exact ha.ne)
      have bw : base w f ≤ V := by unfold base; linarith [hw.2.2.2.1, sq_nonneg f]
      rw [eq]; simp [gain, *]
    · exact x
  refine ⟨_, rfl, by linarith, by linarith, top, c0, cv, r1, r2, ?_, ?_, ?_⟩
  · unfold ramps; rw [r1, r2, time]
  · unfold dist area; rw [r1, r2]
  · unfold rate; rw [r1, r2]

section
variable (ha : 0 < A) (hV : 0 < V) (hv : Safe v a V A) (hw : Safe w (-f) V A)
include ha hV hv hw

private lemma area_later {p' z' h' k' c' : ℝ} (fit : Fits v a w f V A T p z h k c) (p0 : 0 ≤ p)
    (z0 : 0 ≤ z) (fit' : Fits v a w f V A T' p' z' h' k' c') (p0' : 0 ≤ p') (z0' : 0 ≤ z')
    (le : T ≤ T') (up : 0 ≤ base v a + gain p h + p*z/2) :
    area v a w f p z h k c ≤ area v a w f p' z' h' k' c' := by
  obtain ⟨m, em, lm, rm, mV, c0, cv, _, _, t, d, rt⟩ := as_ramps ha hv hw fit p0 z0
  obtain ⟨n, _, ln, rn, nV, c0', cv', _, _, t', d', _⟩ := as_ramps ha hv hw fit' p0' z0'
  have tan := tangent ha ha lm rm ln rn
  rw [rt] at tan
  rw [← em] at up
  have pz : 0 ≤ p*z/2 := by positivity
  rw [d, d']
  rcases cv' with rfl | rfl
  · have : c ≤ ramps A A (base v a) (base w f) n - ramps A A (base v a) (base w f) m := by linarith
    have := mul_le_mul_of_nonneg_left this up
    nlinarith [mul_nonneg c0 pz]
  · have mono := ramps_mono (l := base v a) (r := base w f) ha ha mV
    have := mul_nonneg up (sub_nonneg.mpr mono)
    rcases cv with rfl | rfl
    · nlinarith [mul_nonneg hV.le c0']
    · have := mul_le_mul_of_nonneg_left (show c ≤ c' by linarith) hV.le
      linarith

private lemma area_earlier {p' z' h' k' c' : ℝ} (fit : Fits v a w f V A T p z h k c) (p0 : 0 ≤ p)
    (z0 : 0 ≤ z) (fit' : Fits v a w f V A T' p' z' h' k' c') (p0' : 0 ≤ p') (z0' : 0 ≤ z')
    (le : T' ≤ T) (down : base v a + gain p h + p*z/2 ≤ 0) :
    area v a w f p z h k c ≤ area v a w f p' z' h' k' c' := by
  obtain ⟨m, em, lm, rm, mV, c0, cv, _, _, t, d, rt⟩ := as_ramps ha hv hw fit p0 z0
  obtain ⟨n, _, ln, rn, nV, c0', cv', _, _, t', d', _⟩ := as_ramps ha hv hw fit' p0' z0'
  have tan := tangent ha ha lm rm ln rn
  rw [rt] at tan
  rw [← em] at down
  have pz : 0 ≤ p*z/2 := by positivity
  rw [d, d']
  obtain rfl : c = 0 := cv.resolve_right (by linarith)
  have z' : c' = 0 := by
    rcases cv' with x | rfl
    · exact x
    · have := ramps_mono (l := base v a) (r := base w f) ha ha mV
      linarith
  subst z'
  have := mul_nonneg_of_nonpos_of_nonpos down
    (show ramps A A (base v a) (base w f) n - ramps A A (base v a) (base w f) m ≤ 0 by linarith)
  linarith

omit hV in
private lemma reach_eq (fit : Fits v a w f V A T p z h k c) :
    reach v a w f V A T = area v a w f p z h k c :=
  (reach_isGreatest ha (domain_of_motion (fit.motion hv hw)) hv hw).unique
    (Upper.greatest ⟨_, _, _, _, _, fit, rfl⟩ hv hw)

omit hV in
/-- A sufficient explicit test for `Steady`: the explicit contact has nonnegative switches. It is not necessary:
when `T + a - f = 0` another contact can be steady while this one is not. -/
theorem steady_of_contact (dom : Domain v a w f A T) (p0 : 0 ≤ (contact v a w f V A T).p)
    (z0 : 0 ≤ (contact v a w f V A T).z) : Steady v a w f V A T :=
  ⟨_, _, _, _, _, contact_fits ha dom hv hw, p0, z0⟩

omit hV in
/-- **From the time of the two ramps to the speed limit on, the furthest motion is steady.** -/
theorem steady_of_ge (hT : ramps A A (base v a) (base w f) V + f - a ≤ T) : Steady v a w f V A T := by
  have gl : 0 ≤ V - base v a := by unfold base; linarith [hv.2.2.2.1, sq_nonneg a]
  have gr : 0 ≤ V - base w f := by unfold base; linarith [hw.2.2.2.1, sq_nonneg f]
  obtain ⟨l1, l2, l3, l4, l5⟩ := ramp_spec ha gl
  obtain ⟨r1, r2, r3, r4, r5⟩ := ramp_spec ha gr
  have sl := start_le hv
  have sr := start_le hw
  rw [show base w (-f) = base w f by simp [base]] at sr
  refine ⟨_, _, _, _, T - (ramps A A (base v a) (base w f) V + f - a),
    ⟨⟨sl, sr, add_nonneg l1 r1, l2, r2, l3, r3, by linarith, l4, r4, .inr ⟨l1, r1⟩, ?_⟩,
      by rw [l5, r5]; ring, .inr (by rw [l5]; ring), .inr (.inr (by rw [l5]; linarith))⟩, l1, r1⟩
  unfold ramps; ring

omit hV in
/-- **Once steady, steady at every longer duration.** -/
theorem Steady.mono (s : Steady v a w f V A T) (le : T ≤ T') : Steady v a w f V A T' := by
  by_cases late : ramps A A (base v a) (base w f) V + f - a ≤ T'
  · exact steady_of_ge ha hv hw late
  obtain ⟨p, z, h, k, c, fit, p0, z0⟩ := s
  obtain ⟨m, em, lm, rm, mV, c0, cv, r1, r2, t, _, _⟩ := as_ramps ha hv hw fit p0 z0
  have cont : Continuous (ramps A A (base v a) (base w f)) := by unfold ramps ramp; fun_prop
  obtain ⟨n, ⟨mn, nV⟩, en⟩ := intermediate_value_Icc mV cont.continuousOn
    (show T' + a - f ∈ Icc _ _ from ⟨by linarith, by linarith⟩)
  obtain ⟨l1, l2, l3, l4, l5⟩ := ramp_spec ha (show 0 ≤ n - base v a by linarith)
  obtain ⟨q1, q2, q3, q4, q5⟩ := ramp_spec ha (show 0 ≤ n - base w f by linarith)
  have up1 := (ramp_le ha (sub_le_sub_right mn (base v a))).1
  have up2 := (ramp_le ha (sub_le_sub_right mn (base w f))).1
  rw [r1] at up1
  rw [r2] at up2
  refine ⟨_, _, _, _, 0, ⟨⟨fit.1.1.trans up1, fit.1.2.1.trans up2, add_nonneg l1 q1, l2, q2, l3, q3, le_rfl,
    l4, q4, .inl rfl, ?_⟩, by rw [l5, q5]; ring, .inl rfl, .inr (.inr (by rw [l5]; linarith))⟩, l1, q1⟩
  unfold ramps at en; linarith

/-- **A direction blocks one interval at most:** a distance that is out of reach at two steady durations is out
of reach at every duration between them. -/
theorem reach_between {T₁ T₂ T₃ : ℝ} (s : Steady v a w f V A T₁) (h₁ : T₁ ≤ T₂) (h₂ : T₂ ≤ T₃) :
    reach v a w f V A T₂ ≤ max (reach v a w f V A T₁) (reach v a w f V A T₃) := by
  obtain ⟨p, z, h, k, c, fit, p0, z0⟩ := s
  obtain ⟨p2, z2, h2, k2, c2, fit2, p02, z02⟩ :=
    Steady.mono ha hv hw ⟨p, z, h, k, c, fit, p0, z0⟩ h₁
  obtain ⟨p3, z3, h3, k3, c3, fit3, p03, z03⟩ :=
    Steady.mono ha hv hw ⟨p2, z2, h2, k2, c2, fit2, p02, z02⟩ h₂
  rw [reach_eq ha hv hw fit, reach_eq ha hv hw fit2, reach_eq ha hv hw fit3]
  rcases le_total 0 (base v a + gain p2 h2 + p2*z2/2) with x | x
  · exact le_max_of_le_right (area_later ha hV hv hw fit2 p02 z02 fit3 p03 z03 h₂ x)
  · exact le_max_of_le_left (area_earlier ha hV hv hw fit2 p02 z02 fit p0 z0 h₁ x)

/-- **Where the slope is not negative, the reach only grows from there on,** so bisection finds the first
duration that reaches a distance. -/
theorem reach_monotoneOn (dom : Domain v a w f A T) (p0 : 0 ≤ (contact v a w f V A T).p)
    (z0 : 0 ≤ (contact v a w f V A T).z) (up : 0 ≤ slope v a w f V A T) :
    MonotoneOn (reach v a w f V A) (Ici T) := by
  have s := steady_of_contact ha hv hw dom p0 z0
  have first {y : ℝ} (hy : T ≤ y) : reach v a w f V A T ≤ reach v a w f V A y := by
    obtain ⟨p, z, h, k, c, fit, q0, r0⟩ := s.mono ha hv hw hy
    rw [reach_eq ha hv hw fit]
    exact area_later ha hV hv hw (contact_fits ha dom hv hw) p0 z0 fit q0 r0 hy up
  intro x hx y hy xy
  have b := reach_between ha hV hv hw s hx xy
  exact b.trans (max_le (first hy) le_rfl)

/-- **Where the slope is not positive, the reach only fell up to there.** -/
theorem reach_antitoneOn {T₀ : ℝ} (s : Steady v a w f V A T₀) (dom : Domain v a w f A T)
    (p0 : 0 ≤ (contact v a w f V A T).p) (z0 : 0 ≤ (contact v a w f V A T).z)
    (down : slope v a w f V A T ≤ 0) : AntitoneOn (reach v a w f V A) (Icc T₀ T) := by
  have last {x : ℝ} (hx : x ∈ Icc T₀ T) : reach v a w f V A T ≤ reach v a w f V A x := by
    obtain ⟨p, z, h, k, c, fit, q0, r0⟩ := s.mono ha hv hw hx.1
    rw [reach_eq ha hv hw fit]
    exact area_earlier ha hV hv hw (contact_fits ha dom hv hw) p0 z0 fit q0 r0 hx.2 down
  intro x hx y hy xy
  have b := reach_between ha hV hv hw (s.mono ha hv hw hx.1) xy hy.2
  exact b.trans (max_le le_rfl (last hx))

/-- **From a duration that is steady in both directions, the infeasible durations are two intervals at most.** -/
theorem blocked_two {T₁ : ℝ} (s : Steady v a w f V A T₁) (s' : Steady (-v) (-a) (-w) (-f) V A T₁) (D : ℝ) :
    ∃ B C : Set ℝ, B.OrdConnected ∧ C.OrdConnected ∧
      ∀ T ≥ T₁, (∃ g, BoundaryMotion D v a w f V A 1 T g) ↔ T ∉ B ∧ T ∉ C := by
  have fA : |f| ≤ A := by rw [abs_le]; constructor <;> linarith [hw.1, hw.2.1]
  refine ⟨{T | T₁ ≤ T ∧ reach v a w f V A T < D},
    {T | T₁ ≤ T ∧ reach (-v) (-a) (-w) (-f) V A T < -D}, ?_, ?_, fun T hT => ?_⟩
  · refine ⟨fun x hx y hy t ht => ⟨hx.1.trans ht.1, ?_⟩⟩
    exact (reach_between ha hV hv hw (s.mono ha hv hw hx.1) ht.1 ht.2).trans_lt (max_lt hx.2 hy.2)
  · refine ⟨fun x hx y hy t ht => ⟨hx.1.trans ht.1, ?_⟩⟩
    exact (reach_between ha hV (safe_neg hv) (safe_neg hw)
      (s'.mono ha (safe_neg hv) (safe_neg hw) hx.1) ht.1 ht.2).trans_lt (max_lt hx.2 hy.2)
  · obtain ⟨p, z, h, k, c, fit, _⟩ := s.mono ha hv hw hT
    have dom := domain_of_motion (fit.motion hv hw)
    rw [motion_iff ha hv hw, and_iff_right ((joins_iff ha (abs_le.mpr ⟨hv.1, hv.2.1⟩) fA).mpr dom)]
    simp only [mem_ofPred_eq, not_and, not_lt]
    exact ⟨fun x => ⟨fun _ => x.2, fun _ => by linarith [x.1]⟩,
      fun x => ⟨by linarith [x.2 hT], x.1 hT⟩⟩

omit hV in
/-- **With end accelerations that point apart (`0 ≤ a`, `f ≤ 0`), every duration that joins the end states is
steady in this direction.** The mirrored direction needs `a ≤ 0` and `0 ≤ f`, so both hold only when both end
accelerations are zero. -/
theorem steady_of_signs (dom : Domain v a w f A T) (a0 : 0 ≤ a) (f0 : f ≤ 0) : Steady v a w f V A T := by
  have fit := contact_fits ha dom hv hw
  exact ⟨_, _, _, _, _, fit, a0.trans fit.1.1, (neg_nonneg.mpr f0).trans fit.1.2.1⟩

end

/-! ### Zero accelerations at both ends: no gaps -/

section
variable (ha : 0 < A) (hV : 0 < V) (hv : Safe v 0 V A) (hw : Safe w 0 V A)
include ha hV hv hw

omit hV in
/-- With zero end accelerations, a duration that joins the end speeds is steady in both directions, and so is
every longer one. -/
theorem zero_steady (dom : Domain v 0 w 0 A T) (le : T ≤ T') :
    Steady v 0 w 0 V A T' ∧ Steady (-v) (-0) (-w) (-0) V A T' := by
  have hw' : Safe w (-0) V A := by simpa using hw
  have s := steady_of_signs ha hv hw' dom le_rfl le_rfl
  have s' := steady_of_signs ha (safe_neg hv) (safe_neg hw') (domain_neg dom hv hw')
    (by simp) (by simp)
  exact ⟨s.mono ha hv hw' le, s'.mono ha (safe_neg hv) (safe_neg hw') le⟩

omit hV in
/-- **Too short has no gaps:** with zero end accelerations, every duration longer than one that joins the end
speeds joins them too. -/
theorem zero_domain_mono (dom : Domain v 0 w 0 A T) (le : T ≤ T') : Domain v 0 w 0 A T' := by
  have hw' : Safe w (-0) V A := by simpa using hw
  obtain ⟨p, z, h, k, c, fit, _⟩ := (zero_steady ha hv hw dom le).1
  exact domain_of_motion (fit.motion hv hw')

/-- **Too far has no gaps:** with zero end accelerations, a distance that is out of reach at two durations that
join the end speeds is out of reach at every duration between them. -/
theorem zero_far_between {T₁ T₂ T₃ : ℝ} (dom : Domain v 0 w 0 A T₁) (h₁ : T₁ ≤ T₂) (h₂ : T₂ ≤ T₃)
    (f₁ : reach v 0 w 0 V A T₁ < D) (f₃ : reach v 0 w 0 V A T₃ < D) : reach v 0 w 0 V A T₂ < D := by
  have hw' : Safe w (-0) V A := by simpa using hw
  exact (reach_between ha hV hv hw' (zero_steady ha hv hw dom le_rfl).1 h₁ h₂).trans_lt
    (max_lt f₁ f₃)

/-- **Zero end accelerations: the durations without a motion are two intervals at most,** among those that
join the end speeds. One holds the durations that end before `D`, the other those that end beyond it. -/
theorem zero_blocked_two {T₁ : ℝ} (dom : Domain v 0 w 0 A T₁) (D : ℝ) :
    ∃ B C : Set ℝ, B.OrdConnected ∧ C.OrdConnected ∧
      ∀ T ≥ T₁, (∃ g, BoundaryMotion D v 0 w 0 V A 1 T g) ↔ T ∉ B ∧ T ∉ C := by
  have hw' : Safe w (-0) V A := by simpa using hw
  obtain ⟨s, s'⟩ := zero_steady ha hv hw dom le_rfl
  exact blocked_two ha hV hv hw' s s' D

end

end

end Trajectories.Blocked
