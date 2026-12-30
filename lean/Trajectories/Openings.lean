/-
docs/math.md, chapter 6, "How many durations are blocked": how often a direction can block durations, with limits per
direction. The jerk limit is `1`.

As long as the furthest motion has no cruise its way, as a function of its duration, is first concave and then convex.
With a cruise the way only grows. So the durations at which it is short of the target are two intervals at most.

- `two_pieces`: the durations that one direction blocks, among those that join the end states, are two intervals.
- `blocked_four`: so a joint has a motion of every duration that joins its end states and is in none of four
  intervals.

Both are for end states that are `Safe`, the target read backwards in time; `blocked_four` also needs a lower speed limit
below `0` and an upper one above it.

Up to the level 0 only one of the two acceleration limits is ever reached, so there the lemmas of `LeastTime` for equal
limits hold as they are.
-/
import Trajectories.LeastTime

namespace Trajectories.Openings

open Set
open PositionJerkGeneral1D (base offset gain area)
open FixedDuration (ramp excess)
open Blocked (ramps dist rate ramp_low ramp_nonneg ramp_gain ramps_mono rate_mono tangent)
open Directional (Safe Fits Joins contact_fits reach reachBack joins_iff motion_iff UnitMotion)

noncomputable section

variable {P N l r m n V : ℝ}

/-! ### The rows of a direction, for `l ≤ r` -/

/-- The furthest motion of the level `y ≤ 0` takes `S` and gets `W` far, without what the ramps at the ends add. -/
private def Low (P l r y S W : ℝ) : Prop :=
  -P ≤ y ∧ y ≤ 0 ∧ S = LeastTime.time P (r-l) y ∧ 2*W = LeastTime.way P l r y

/-- The one with two ramps to the speed `m`, and the cruise `c` at `V`. -/
private def High (P N l r V m c S W : ℝ) : Prop :=
  l ≤ m ∧ r ≤ m ∧ m ≤ V ∧ 0 ≤ c ∧ (c = 0 ∨ m = V) ∧ S = ramps P N l r m + c ∧ W = dist P N l r m + m*c

/-- One of the two. -/
private def Row (P N l r V S W : ℝ) : Prop := (∃ y, Low P l r y S W) ∨ ∃ m c, High P N l r V m c S W

variable {S S' W W' c c' y u D : ℝ}

section
variable (hP : 0 < P) (hN : 0 < N) (hV : 0 < V) (lr : l ≤ r) (rV : r ≤ V)
include hP hN

private lemma high_up (hV : 0 < V) (x : High P N l r V m c S W) (x' : High P N l r V n c' S' W') (le : S ≤ S')
    (up : 0 ≤ rate P N l r m) : W ≤ W' := by
  obtain ⟨lm, rm, mV, c0, cv, rfl, rfl⟩ := x
  obtain ⟨ln, rn, nV, c0', cv', rfl, rfl⟩ := x'
  have tan := tangent hP hN lm rm ln rn
  have pz : m ≤ rate P N l r m := by
    have := mul_nonneg (ramp_nonneg hP (m-l)).1 (ramp_nonneg hN (m-r)).1
    unfold rate; linarith
  rcases cv' with rfl | rfl
  · have := mul_le_mul_of_nonneg_left (show c ≤ ramps P N l r n - ramps P N l r m by linarith) up
    nlinarith [mul_nonneg c0 (sub_nonneg.mpr pz)]
  · have mono := ramps_mono (l := l) (r := r) hP hN mV
    have := mul_nonneg up (sub_nonneg.mpr mono)
    rcases cv with rfl | rfl
    · nlinarith [mul_nonneg hV.le c0']
    · have := mul_le_mul_of_nonneg_left (show c ≤ c' by linarith) hV.le
      linarith

private lemma high_down (hV : 0 < V) (x : High P N l r V m c S W) (x' : High P N l r V n c' S' W') (le : S' ≤ S)
    (down : rate P N l r m ≤ 0) : W ≤ W' := by
  obtain ⟨lm, rm, mV, c0, cv, rfl, rfl⟩ := x
  obtain ⟨ln, rn, nV, c0', cv', rfl, rfl⟩ := x'
  have tan := tangent hP hN lm rm ln rn
  have pz : m ≤ rate P N l r m := by
    have := mul_nonneg (ramp_nonneg hP (m-l)).1 (ramp_nonneg hN (m-r)).1
    unfold rate; linarith
  obtain rfl : c = 0 := cv.resolve_right (by linarith)
  have z' : c' = 0 := by
    rcases cv' with x | rfl
    · exact x
    · have := ramps_mono (l := l) (r := r) hP hN mV
      linarith
  subst z'
  have := mul_nonneg_of_nonpos_of_nonpos down (show ramps P N l r n - ramps P N l r m ≤ 0 by linarith)
  linarith

include lr

omit lr in
private lemma turn_zero :
    LeastTime.time P (r-l) 0 = ramps P N l r r ∧ LeastTime.way P l r 0 = 2*dist P N l r r ∧
      LeastTime.wait P l r 0 = rate P N l r r := by
  have z : ramp N (r - r) = (0, 0) := by
    rw [sub_self, ramp_low hN (sq_nonneg N), Real.sqrt_zero]
  have f0 : LeastTime.fall P 0 = 0 := by rw [LeastTime.fall_low hP.le]; ring
  unfold LeastTime.time LeastTime.way LeastTime.wait LeastTime.peak LeastTime.hold ramps Blocked.dist rate
  rw [z, f0, min_eq_right hP.le, max_eq_left (by linarith : (0:ℝ) - P ≤ 0), add_zero, add_zero]
  refine ⟨by ring_nf, by ring_nf, by ring⟩

include rV

private lemma zero_high : High P N l r V r 0 (LeastTime.time P (r-l) 0) (LeastTime.way P l r 0/2) := by
  obtain ⟨t, w, -⟩ := turn_zero hP hN
  exact ⟨lr, le_rfl, rV, le_rfl, .inl rfl, by rw [t, add_zero], by rw [w]; ring⟩

omit hN lr rV in
private lemma late_zero : LeastTime.Late P (r-l) 0 := by
  rcases le_total (P^2) (r-l+0^2) with h | h
  · exact .inl ⟨h, by linarith⟩
  · exact .inr ⟨h, .inl le_rfl⟩

omit rV in
/-- A low row takes no longer than a high one. -/
private lemma low_first (x : Low P l r y S W) (x' : High P N l r V m c S' W') : S ≤ S' := by
  have t := LeastTime.time_mono hP (sub_nonneg.mpr lr) x.1 x.2.1
  rw [← x.2.2.1, (turn_zero hP hN).1] at t
  have := ramps_mono (l := l) (r := r) hP hN x'.2.1
  linarith [x'.2.2.2.2.2.1, x'.2.2.2.1]

omit rV hN in
private lemma low_order (x : Low P l r y S W) (x' : Low P l r u S' W') (lt : S < S') : y ≤ u := by
  by_contra! c
  have t := LeastTime.time_mono hP (sub_nonneg.mpr lr) x'.1 c.le
  rw [← x.2.2.1, ← x'.2.2.1] at t
  linarith

omit rV hN in
private lemma low_up (x : Low P l r y S W) (x' : Low P l r u S' W') (yu : y ≤ u) (L : LeastTime.Late P (r-l) y)
    (up : 0 ≤ LeastTime.wait P l r y) : W ≤ W' := by
  have t := LeastTime.late_tangent hP lr x.1 x'.1 L (L.mono hP lr x.1 yu)
  have := mul_nonneg up (sub_nonneg.mpr (LeastTime.time_mono hP (sub_nonneg.mpr lr) x.1 yu))
  linarith [x.2.2.2, x'.2.2.2]

omit rV hN in
private lemma low_down (x : Low P l r y S W) (x' : Low P l r u S' W') (uy : u ≤ y) (L : LeastTime.Late P (r-l) u)
    (down : LeastTime.wait P l r y ≤ 0) : W ≤ W' := by
  have t := LeastTime.late_tangent hP lr x.1 x'.1 (L.mono hP lr x'.1 uy) L
  have := mul_nonneg_of_nonpos_of_nonpos down
    (sub_nonpos.mpr (LeastTime.time_mono hP (sub_nonneg.mpr lr) x'.1 uy))
  linarith [x.2.2.2, x'.2.2.2]

omit hN lr rV in
private lemma low_zero : Low P l r 0 (LeastTime.time P (r-l) 0) (LeastTime.way P l r 0/2) :=
  ⟨by linarith, le_rfl, rfl, by ring⟩

/-- A row with two ramps at which the way does not grow is no further than any late level. -/
private lemma high_low_down (hV : 0 < V) (x : High P N l r V m c S W) (x' : Low P l r u S' W')
    (L : LeastTime.Late P (r-l) u) (down : rate P N l r m ≤ 0) : W ≤ W' := by
  have z := zero_high hP hN lr rV
  have s0 : LeastTime.wait P l r 0 ≤ 0 := by
    rw [(turn_zero hP hN).2.2]; exact (rate_mono hP hN x.2.1).trans down
  exact (high_down hP hN hV x z (low_first hP hN lr (low_zero hP) x) down).trans
    (low_down hP lr (low_zero hP) x' x'.2.1 L s0)

private lemma low_high_up (hV : 0 < V) (x : Low P l r y S W) (x' : High P N l r V m c S' W')
    (L : LeastTime.Late P (r-l) y) (up : 0 ≤ LeastTime.wait P l r y) : W ≤ W' := by
  have z := zero_high hP hN lr rV
  have s0 : 0 ≤ rate P N l r r := by
    rw [← (turn_zero hP hN).2.2]; exact up.trans (LeastTime.wait_late hP lr L x.1 x.2.1)
  exact (low_up hP lr x (low_zero hP) x.2.1 L up).trans
    (high_up hP hN hV z x' (low_first hP hN lr (low_zero hP) x') s0)

omit hP hN lr rV in
private lemma exists_turn {e : ℝ} (h : LeastTime.Early P e y) (h' : LeastTime.Late P e u) (yu : y ≤ u) :
    ∃ i ∈ Icc y u, LeastTime.Early P e i ∧ LeastTime.Late P e i := by
  have c1 : IsClosed {y | LeastTime.Early P e y} := by
    simp only [LeastTime.Early, ofPred_or, ofPred_and]
    refine IsClosed.union (IsClosed.inter ?_ ?_) (IsClosed.inter ?_ (IsClosed.inter ?_ ?_)) <;>
      exact isClosed_le (by fun_prop) (by fun_prop)
  have c2 : IsClosed {y | LeastTime.Late P e y} := by
    simp only [LeastTime.Late, ofPred_or, ofPred_and]
    refine IsClosed.union (IsClosed.inter ?_ ?_) (IsClosed.inter ?_ (IsClosed.union ?_ ?_)) <;>
      exact isClosed_le (by fun_prop) (by fun_prop)
  obtain ⟨i, hi, e1, e2⟩ := isPreconnected_closed_iff.mp (isPreconnected_Icc (a := y) (b := u)) _ _ c1 c2
    (fun x _ => LeastTime.early_or_late P e x) ⟨y, ⟨le_rfl, yu⟩, h⟩ ⟨u, ⟨yu, le_rfl⟩, h'⟩
  exact ⟨i, hi, e1, e2⟩

/-- The first piece: levels that are short of `D`, with one after them in the concave part that is not. -/
private def First (P l r D S W : ℝ) : Prop :=
  ∃ y u, Low P l r y S W ∧ y ≤ u ∧ u ≤ 0 ∧ LeastTime.Early P (r-l) u ∧ 2*D ≤ LeastTime.way P l r u

variable {S1 S2 S3 W1 W2 W3 : ℝ}

omit rV in
/-- Between two durations of the first piece no row reaches `D`. -/
private lemma first_between (f3 : First P l r D S3 W3) (b3 : W3 < D)
    (x : Row P N l r V S2 W2) (lt3 : S2 < S3) : W2 < D := by
  obtain ⟨y3, u, x3, yu, u0, E, far⟩ := f3
  have he := sub_nonneg.mpr lr
  rcases x with ⟨y2, x2⟩ | ⟨m, c, x2⟩
  swap
  · exact absurd (low_first hP hN lr x3 x2) (not_le.mpr lt3)
  have o := low_order hP lr x2 x3 lt3
  by_contra! g
  have E3 := E.mono hP lr x3.1 yu
  have t := LeastTime.early_tangent hP lr x3.1 (x3.1.trans yu) E3 E
  have t' := LeastTime.early_tangent hP lr x3.1 x2.1 E3 (E3.mono hP lr x2.1 o)
  rcases le_total 0 (LeastTime.wait P l r y3) with q | q
  · have := mul_nonneg q (sub_nonneg.mpr (LeastTime.time_mono hP he x2.1 o))
    linarith [x2.2.2.2, x3.2.2.2]
  · have := mul_nonneg_of_nonpos_of_nonpos q (sub_nonpos.mpr (LeastTime.time_mono hP he x3.1 yu))
    linarith [x2.2.2.2, x3.2.2.2]

/-- And so between two others. -/
private lemma second_between (hV : 0 < V) (x1 : Row P N l r V S1 W1) (x3 : Row P N l r V S3 W3)
    (n1 : ¬ First P l r D S1 W1) (b1 : W1 < D) (b3 : W3 < D)
    (x : Row P N l r V S2 W2) (lt1 : S1 < S2) (lt3 : S2 < S3) : W2 < D := by
  by_contra! g
  -- A row before the second one that is late and short of `D`, or the second one is early.
  rcases x with ⟨y2, x2⟩ | ⟨m, c, x2⟩
  · obtain ⟨y1, x1⟩ : ∃ y, Low P l r y S1 W1 := by
      rcases x1 with x1 | ⟨m, c, x1⟩
      · exact x1
      · exact absurd (low_first hP hN lr x2 x1) (not_le.mpr lt1)
    have o := low_order hP lr x1 x2 lt1
    have none {i : ℝ} (yi : y1 ≤ i) (i0 : i ≤ 0) (E : LeastTime.Early P (r-l) i) : LeastTime.way P l r i < 2*D := by
      by_contra! far
      exact n1 ⟨y1, i, x1, yi, i0, E, far⟩
    rcases LeastTime.early_or_late P (r-l) y2 with E | L
    · linarith [none o x2.2.1 E, x2.2.2.2]
    rcases le_total 0 (LeastTime.wait P l r y2) with q | q
    · rcases x3 with ⟨y3, x3⟩ | ⟨m, c, x3⟩
      · linarith [low_up hP lr x2 x3 (low_order hP lr x2 x3 lt3) L q]
      · linarith [low_high_up hP hN lr rV hV x2 x3 L q]
    · rcases LeastTime.early_or_late P (r-l) y1 with E1 | L1
      · obtain ⟨i, ⟨yi, iy⟩, Ei, Li⟩ := exists_turn E1 L o
        have xi : Low P l r i (LeastTime.time P (r-l) i) (LeastTime.way P l r i/2) :=
          ⟨x1.1.trans yi, iy.trans x2.2.1, rfl, by ring⟩
        linarith [low_down hP lr x2 xi iy Li q, none yi (iy.trans x2.2.1) Ei]
      · linarith [low_down hP lr x2 x1 o L1 q]
  · obtain ⟨m3, c3, x3⟩ : ∃ m c, High P N l r V m c S3 W3 := by
      rcases x3 with ⟨y3, x3⟩ | x3
      · exact absurd (low_first hP hN lr x3 x2) (not_le.mpr lt3)
      · exact x3
    rcases le_total 0 (rate P N l r m) with q | q
    · linarith [high_up hP hN hV x2 x3 lt3.le q]
    rcases x1 with ⟨y1, x1⟩ | ⟨m1, c1, x1⟩
    swap
    · linarith [high_down hP hN hV x2 x1 lt1.le q]
    rcases LeastTime.early_or_late P (r-l) y1 with E1 | L1
    · obtain ⟨i, ⟨yi, i0⟩, Ei, Li⟩ := exists_turn E1 (late_zero hP) x1.2.1
      have xi : Low P l r i (LeastTime.time P (r-l) i) (LeastTime.way P l r i/2) :=
        ⟨x1.1.trans yi, i0, rfl, by ring⟩
      have : LeastTime.way P l r i < 2*D := by
        by_contra! far
        exact n1 ⟨y1, i, x1, yi, i0, Ei, far⟩
      linarith [high_low_down hP hN lr rV hV x2 xi Li q]
    · linarith [high_low_down hP hN lr rV hV x2 x1 L1 q]

/-- The phases of a furthest motion are a row. -/
private lemma row_of {p z h k : ℝ} (pz : 0 ≤ p+z) (pP : p ≤ P) (zN : z ≤ N) (h0 : 0 ≤ h) (k0 : 0 ≤ k) (c0 : 0 ≤ c)
    (ph : h = 0 ∨ p = P) (zk : k = 0 ∨ z = N) (cr : c = 0 ∨ (0 ≤ p ∧ 0 ≤ z)) (e : l + gain p h = r + gain z k)
    (cv : c = 0 ∨ l + gain p h = V) (cap : p ≤ 0 ∨ z ≤ 0 ∨ l + gain p h ≤ V) :
    Row P N l r V (2*(p+z)+h+k+c)
      (((l + gain p h + l)*(2*p+h) + (l + gain p h + r)*(2*z+k))/2 + (l + gain p h)*c) := by
  rcases le_total z 0 with z0 | z0
  · -- one of the levels up to 0
    have p0 : 0 ≤ p := by linarith
    obtain rfl : k = 0 := zk.resolve_right (by linarith)
    have g0 : gain z 0 = z^2 := by simp [gain]
    rw [g0] at e
    by_cases c1 : c = 0
    · subst c1
      left
      have rp : ramp P (r - l + LeastTime.fall P z) = (p, h) := by
        rw [LeastTime.fall_low (by linarith), show r - l + z^2 = gain p h by linarith]
        exact ramp_gain hP p0 pP h0 ph
      refine ⟨z, by linarith, z0, ?_, ?_⟩
      · unfold LeastTime.time LeastTime.peak LeastTime.hold
        rw [rp, min_eq_right (by linarith), max_eq_left (by linarith)]; ring
      · unfold LeastTime.way LeastTime.peak LeastTime.hold
        rw [rp, min_eq_right (by linarith), max_eq_left (by linarith), LeastTime.fall_low (by linarith), e]; ring
    · obtain ⟨-, z1⟩ := cr.resolve_left c1
      obtain rfl : z = 0 := le_antisymm z0 z1
      right
      have m := cv.resolve_left c1
      have rm : r = V := by linarith
      have q : ramp N (V - r) = (0, 0) := by
        rw [rm, sub_self, ramp_low hN (sq_nonneg N), Real.sqrt_zero]
      have q' : ramp P (V - l) = (p, h) := by
        rw [show V - l = gain p h by linarith]; exact ramp_gain hP p0 pP h0 ph
      refine ⟨V, c, by linarith, rV, le_rfl, c0, .inr rfl, ?_, ?_⟩
      · unfold ramps; rw [q, q']
      · unfold Blocked.dist; rw [q, q', m]
  rcases le_total 0 p with p0 | p0
  · right
    have g1 : 0 ≤ gain p h := add_nonneg (sq_nonneg _) (mul_nonneg p0 h0)
    have g2 : 0 ≤ gain z k := add_nonneg (sq_nonneg _) (mul_nonneg z0 k0)
    have q : ramp P (l + gain p h - l) = (p, h) := by rw [add_sub_cancel_left]; exact ramp_gain hP p0 pP h0 ph
    have q' : ramp N (l + gain p h - r) = (z, k) := by rw [e, add_sub_cancel_left]; exact ramp_gain hN z0 zN k0 zk
    have top : l + gain p h ≤ V := by
      rcases cap with x | x | x
      · obtain rfl : p = 0 := le_antisymm x p0
        obtain rfl : h = 0 := ph.resolve_right hP.ne
        simp only [gain]; linarith
      · obtain rfl : z = 0 := le_antisymm x z0
        obtain rfl : k = 0 := zk.resolve_right hN.ne
        rw [e]; simp only [gain]; linarith
      · exact x
    refine ⟨_, c, by linarith, by linarith, top, c0, cv, ?_, ?_⟩
    · unfold ramps; rw [q, q']
    · unfold Blocked.dist; rw [q, q']
  · -- one rising line of no length
    obtain rfl : h = 0 := ph.resolve_right (by linarith)
    have g2 : 0 ≤ z*k := mul_nonneg z0 k0
    simp only [gain] at e ⊢
    have pz2 : p^2 ≤ z^2 := by nlinarith
    have rl : r = l := by linarith
    have zk0 : z*k = 0 := by linarith
    obtain rfl : p = -z := by nlinarith
    have hk : k = 0 := by
      rcases mul_eq_zero.mp zk0 with x | x
      · exact zk.resolve_right (by rw [x]; exact hN.ne)
      · exact x
    subst hk rl
    have hc : c = 0 ∨ z = 0 := by
      rcases cr with x | x
      · exact .inl x
      · exact .inr (le_antisymm (by linarith [x.1]) z0)
    rcases hc with rfl | rfl
    · left
      have r0 : ramp P 0 = (0, 0) := by rw [ramp_low hP (sq_nonneg P), Real.sqrt_zero]
      have f0 : LeastTime.fall P 0 = 0 := by rw [LeastTime.fall_low hP.le]; ring
      have r1 : ramp P (r - r + 0) = (0, 0) := by rw [sub_self, add_zero]; exact r0
      refine ⟨0, by linarith, le_rfl, ?_, ?_⟩
      · unfold LeastTime.time LeastTime.peak LeastTime.hold
        rw [f0, r1, min_eq_right hP.le, max_eq_left (by linarith)]; ring
      · unfold LeastTime.way LeastTime.peak LeastTime.hold
        rw [f0, r1, min_eq_right hP.le, max_eq_left (by linarith)]; ring
    · right
      have q (A : ℝ) (hA : 0 < A) : ramp A (r - r) = (0, 0) := by
        rw [sub_self, ramp_low hA (sq_nonneg A), Real.sqrt_zero]
      refine ⟨r, c, le_rfl, le_rfl, rV, c0, ?_, ?_, ?_⟩
      · exact cv.imp id fun x => by simp [gain] at x; linarith
      · unfold ramps; rw [q P hP, q N hN]; ring
      · unfold Blocked.dist; rw [q P hP, q N hN]; ring

end

/-! ### Which durations a direction blocks -/

/-- The durations between two of a set. -/
private def hull (B : Set ℝ) : Set ℝ := {T | ∃ x ∈ B, ∃ y ∈ B, x ≤ T ∧ T ≤ y}

private lemma hull_connected (B : Set ℝ) : (hull B).OrdConnected :=
  ⟨fun _ ⟨x, hx, _, _, h, _⟩ _ ⟨_, _, y, hy, _, h'⟩ _ ht => ⟨x, hx, y, hy, h.trans ht.1, ht.2.trans h'⟩⟩

/-- If the rows of a function of the duration are rows for `l ≤ r`, it is below `D` on two pieces at most. -/
private lemma pieces (hP : 0 < P) (hN : 0 < N) (hV : 0 < V) (lr : l ≤ r) (rV : r ≤ V) {J : Set ℝ} {F : ℝ → ℝ}
    {s d : ℝ} (rows : ∀ T ∈ J, Row P N l r V (T + s) (F T + d)) (D : ℝ) :
    ∃ B C : Set ℝ, B.OrdConnected ∧ C.OrdConnected ∧ ∀ T ∈ J, F T < D ↔ T ∈ B ∨ T ∈ C := by
  let B := {T | T ∈ J ∧ F T < D ∧ First P l r (D+d) (T+s) (F T + d)}
  let C := {T | T ∈ J ∧ F T < D ∧ ¬ First P l r (D+d) (T+s) (F T + d)}
  refine ⟨hull B, hull C, hull_connected _, hull_connected _, fun T hT => ⟨fun h => ?_, ?_⟩⟩
  · by_cases f : First P l r (D+d) (T+s) (F T + d)
    · exact .inl ⟨T, ⟨hT, h, f⟩, T, ⟨hT, h, f⟩, le_rfl, le_rfl⟩
    · exact .inr ⟨T, ⟨hT, h, f⟩, T, ⟨hT, h, f⟩, le_rfl, le_rfl⟩
  · rintro (⟨x, hx, y, hy, h1, h2⟩ | ⟨x, hx, y, hy, h1, h2⟩) <;>
      rcases h1.eq_or_lt with rfl | h1 <;> try exact hx.2.1
    all_goals rcases h2.eq_or_lt with rfl | h2 <;> try exact hy.2.1
    · have := first_between hP hN lr hy.2.2 (by linarith [hy.2.1]) (rows T hT) (by linarith)
      linarith
    · have := second_between hP hN lr rV hV (rows x hx.1) (rows y hy.1) hx.2.2 (by linarith [hx.2.1])
        (by linarith [hy.2.1]) (rows T hT) (by linarith) (by linarith)
      linarith

variable {v a w f lo : ℝ}

/-- **A direction blocks two pieces at most** of the durations that join the end states, for limits per direction. -/
theorem two_pieces (hP : 0 < P) (hN : 0 < N) (hV : 0 < V) (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (D : ℝ) :
    ∃ B C : Set ℝ, B.OrdConnected ∧ C.OrdConnected ∧
      ∀ T, Joins v a w f P N T → (reach v a w f V P N T < D ↔ T ∈ B ∨ T ∈ C) := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have lV : base v a ≤ V := by unfold base; linarith [hv.2.2.2.1, sq_nonneg a]
  have rV : base w f ≤ V := by unfold base; linarith [hw.2.2.2.1, sq_nonneg f]
  rcases le_total (base v a) (base w f) with lr | lr
  · refine pieces (J := {T | Joins v a w f P N T}) (s := a - f) (d := offset v a - offset w f) hP hN hV lr rV
      (fun T hT => ?_) D
    obtain ⟨⟨-, -, pz, pP, zN, h0, k0, c0, ph, zk, cr, time⟩, e, cv, cap⟩ :=
      contact_fits hP hN ((joins_iff hP hN ha hf).mp hT) hv hw
    have x := row_of hP hN lr rV pz pP zN h0 k0 c0 ph zk cr e cv cap
    convert x using 1
    · linarith
    · unfold reach area; ring
  · refine pieces (J := {T | Joins v a w f P N T}) (s := a - f) (d := offset v a - offset w f) hN hP hV lr lV
      (fun T hT => ?_) D
    obtain ⟨⟨-, -, pz, pP, zN, h0, k0, c0, ph, zk, cr, time⟩, e, cv, cap⟩ :=
      contact_fits hP hN ((joins_iff hP hN ha hf).mp hT) hv hw
    have x := row_of hN hP lr lV (by linarith) zN pP k0 h0 c0 zk ph (cr.imp id And.symm) e.symm
      (cv.imp id fun q => by rw [← e]; exact q) (by rw [← e]; tauto)
    convert x using 1
    · linarith
    · unfold reach area; rw [← e]; ring

/-- **Four blocked intervals at most:** a duration that joins the end states has a motion unless it is in one of four
intervals, two for each direction. -/
theorem blocked_four (hP : 0 < P) (hN : 0 < N) (hV : 0 < V) (h0 : lo < 0) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) (D : ℝ) :
    ∃ I : Fin 4 → Set ℝ, (∀ i, (I i).OrdConnected) ∧
      ∀ T, (∃ g, UnitMotion D v a w f lo V P N T g) ↔ Joins v a w f P N T ∧ ∀ i, T ∉ I i := by
  obtain ⟨B, C, b, c, far⟩ := two_pieces hP hN hV hv hw D
  have hw' : Safe (-V) (-lo) P N (-w) (- -f) := Directional.safe_neg hw
  obtain ⟨B', C', b', c', near⟩ := two_pieces hN hP (neg_pos.mpr h0) (Directional.safe_neg hv) hw' (-D)
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have other {T : ℝ} (hT : Joins v a w f P N T) : Joins (-v) (-a) (-w) (-f) N P T :=
    (joins_iff hN hP ⟨by linarith, by linarith⟩ ⟨by linarith, by linarith⟩).mpr
      (Directional.domain_neg ((joins_iff hP hN ha hf).mp hT) hv hw)
  refine ⟨![B, C, B', C'], by intro i; fin_cases i <;> assumption, fun T => ?_⟩
  rw [motion_iff hP hN hv hw]
  refine and_congr_right fun hT => ?_
  have x := far T hT
  have y := near T (other hT)
  have s : (∀ i, T ∉ ![B, C, B', C'] i) ↔ T ∉ B ∧ T ∉ C ∧ T ∉ B' ∧ T ∉ C' := by
    constructor
    · intro h; exact ⟨h 0, h 1, h 2, h 3⟩
    · rintro ⟨h1, h2, h3, h4⟩ i; fin_cases i <;> assumption
  rw [s]
  unfold reachBack
  constructor
  · rintro ⟨h1, h2⟩
    have nx := mt x.mpr (not_lt.mpr h2)
    have ny := mt y.mpr (not_lt.mpr (by linarith))
    push Not at nx ny
    exact ⟨nx.1, nx.2, ny.1, ny.2⟩
  · rintro ⟨h1, h2, h3, h4⟩
    have nx : ¬ reach v a w f V P N T < D := fun q => (x.mp q).elim h1 h2
    have ny : ¬ reach (-v) (-a) (-w) (-f) (-lo) N P T < -D := fun q => (y.mp q).elim h3 h4
    exact ⟨by linarith [not_lt.mp ny], not_lt.mp nx⟩

end
end Trajectories.Openings
