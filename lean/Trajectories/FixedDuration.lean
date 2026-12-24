/-
spec/many-axes-modes.md, "The motion at a given duration": one jerk-limited axis between arbitrary states at a
duration that is given, in closed form.

- `contact` gives the phases of the motion that goes furthest in a given time, with square roots only.
- `motion_iff` decides whether a duration is feasible, by comparisons of explicit numbers.
- `motion_at` writes a motion of that duration down.

The jerk limit is `1` until the last section, as in `PositionJerkContact1D`.
-/
import Trajectories.PositionJerkGeneral1D

namespace Trajectories.FixedDuration

open Set
open PositionJerkState1D (BoundaryMotion)
open PositionJerkGeneral1D

noncomputable section

variable {D v a w f V A T S e p z h k g : ℝ}

/-- The switches `p` and `-z` of an envelope contact, its holds `h` and `k` and its cruise `c`. -/
structure Contact where
  p : ℝ
  z : ℝ
  h : ℝ
  k : ℝ
  c : ℝ

/-- The contact with no speed limit, for `S = T + a - f` and `e` the difference of the extended end speeds. -/
def free (a A S e : ℝ) : Contact :=
  if S = 0 then ⟨a, -a, 0, 0, 0⟩
  else if S/4 + |e|/S ≤ A then ⟨S/4 + e/S, S/4 - e/S, 0, 0, 0⟩
  else if |e| ≤ A*(S - 4*A) then ⟨A, A, (S - 4*A)/2 + e/(2*A), (S - 4*A)/2 - e/(2*A), 0⟩
  else if 0 ≤ e then ⟨A, √(A*S - e) - A, S - 2*√(A*S - e), 0, 0⟩
  else ⟨√(A*S + e) - A, A, 0, S - 2*√(A*S + e), 0⟩

private lemma small_iff (hS : 0 < S) : S/4 + |e|/S ≤ A ↔ S^2 + 4*|e| ≤ 4*A*S := by
  rw [show S/4 + |e|/S = (S^2 + 4*|e|)/(4*S) by field_simp, div_le_iff₀ (by positivity)]
  constructor <;> intro x <;> linarith

private lemma free_none (hS : 0 < S) (pA : p ≤ A) (zA : z ≤ A) (time : S = 2*(p+z))
    (speed : p^2 - z^2 = e) : free a A S e = ⟨p, z, 0, 0, 0⟩ := by
  have hs : e = (p - z)*(S/2) := by rw [time, ← speed]; ring
  have q : |e| = |p - z| * (S/2) := by rw [hs, abs_mul, abs_of_pos (half_pos hS)]
  have le : S^2 + 4*|e| ≤ 4*A*S := by
    rw [q]
    rcases abs_cases (p - z) with ⟨x, _⟩ | ⟨x, _⟩ <;> rw [x] <;> nlinarith
  have d : e/S = (p - z)/2 := by rw [hs]; field_simp
  rw [free, ite_eq_right hS.ne', ite_eq_left ((small_iff hS).mpr le), d]
  congr 1 <;> linarith

private lemma free_top (ha : 0 < A) (pz : 0 ≤ A + z) (zA : z ≤ A) (h0 : 0 < h)
    (time : S = 2*(A+z) + h) (speed : A^2 + A*h - z^2 = e) :
    free a A S e = ⟨A, z, h, 0, 0⟩ := by
  have hS : 0 < S := by linarith
  have sq : A*S - e = (A + z)^2 := by rw [time, ← speed]; ring
  have pos : 0 < e := by nlinarith [mul_pos ha h0]
  have big : ¬ (S/4 + |e|/S ≤ A) := by
    rw [small_iff hS, abs_of_pos pos]; nlinarith [mul_pos h0 hS]
  rw [free, ite_eq_right hS.ne', ite_eq_right big, abs_of_pos pos]
  split_ifs with g
  · obtain rfl : z = A := by nlinarith
    have d : e/(2*z) = h/2 := by rw [← speed]; field_simp; ring
    rw [d]
    congr 1 <;> linarith
  · rw [sq, Real.sqrt_sq pz]
    congr 1 <;> linarith
  · exact absurd pos.le ‹_›

private lemma free_bottom (ha : 0 < A) (pz : 0 ≤ p + A) (pA : p ≤ A) (k0 : 0 < k)
    (time : S = 2*(p+A) + k) (speed : p^2 - (A^2 + A*k) = e) :
    free a A S e = ⟨p, A, 0, k, 0⟩ := by
  have hS : 0 < S := by linarith
  have sq : A*S + e = (p + A)^2 := by rw [time, ← speed]; ring
  have neg : e < 0 := by nlinarith [mul_pos ha k0]
  have big : ¬ (S/4 + |e|/S ≤ A) := by
    rw [small_iff hS, abs_of_neg neg]; nlinarith [mul_pos k0 hS]
  rw [free, ite_eq_right hS.ne', ite_eq_right big, abs_of_neg neg]
  split_ifs with g
  · obtain rfl : p = A := by nlinarith
    have d : e/(2*p) = -(k/2) := by rw [← speed]; field_simp; ring
    rw [d]
    congr 1 <;> linarith
  · linarith
  · rw [sq, Real.sqrt_sq pz]
    congr 1 <;> linarith

private lemma free_both (ha : 0 < A) (h0 : 0 < h) (k0 : 0 < k) (time : S = 4*A + h + k)
    (speed : A*h - A*k = e) : free a A S e = ⟨A, A, h, k, 0⟩ := by
  have hS : 0 < S := by linarith
  have big : ¬ (S/4 + |e|/S ≤ A) := by
    rw [small_iff hS]; nlinarith [abs_nonneg e, mul_pos hS (add_pos h0 k0)]
  have mid : |e| ≤ A*(S - 4*A) := by
    rw [← speed, abs_le]; constructor <;> nlinarith [mul_pos ha h0, mul_pos ha k0]
  have d : e/(2*A) = (h - k)/2 := by rw [← speed]; field_simp
  rw [free, ite_eq_right hS.ne', ite_eq_right big, ite_eq_left mid, d]
  congr 1 <;> linarith

/-- **`free` is the only contact without a cruise.** -/
theorem free_unique (ha : 0 < A) (hS : 0 < S) (pz : 0 ≤ p + z) (pA : p ≤ A) (zA : z ≤ A)
    (h0 : 0 ≤ h) (k0 : 0 ≤ k) (ph : h = 0 ∨ p = A) (zk : k = 0 ∨ z = A)
    (time : S = 2*(p+z) + h + k) (speed : gain p h - gain z k = e) :
    free a A S e = ⟨p, z, h, k, 0⟩ := by
  unfold gain at speed
  rcases h0.eq_or_lt with rfl | hp <;> rcases k0.eq_or_lt with rfl | kp
  · exact free_none hS pA zA (by linarith) (by linarith)
  · obtain rfl := zk.resolve_left kp.ne'
    exact free_bottom ha pz pA kp (by linarith) (by linarith)
  · obtain rfl := ph.resolve_left hp.ne'
    exact free_top ha pz zA hp (by linarith) (by linarith)
  · obtain rfl := zk.resolve_left kp.ne'
    obtain rfl := ph.resolve_left hp.ne'
    exact free_both ha hp kp (by linarith) (by linarith)

/-- The end speeds with the end accelerations taken off differ by this much. -/
def excess (v a w f : ℝ) : ℝ := base w f - base v a

/-- The first switch and the hold of a ramp from acceleration zero that gains the speed `g`. -/
def ramp (A g : ℝ) : ℝ × ℝ := (min A √g, max 0 (g/A - A))

/-- The contact at duration `T`: `free`, or two ramps to the speed limit and a cruise if `free` passes it. -/
def contact (v a w f V A T : ℝ) : Contact :=
  let q := free a A (T + a - f) (excess v a w f)
  if 0 < q.p ∧ 0 < q.z ∧ V < base v a + gain q.p q.h then
    let l := ramp A (V - base v a)
    let r := ramp A (V - base w f)
    ⟨l.1, r.1, l.2, r.2, T + a - f - (2*(l.1 + r.1) + l.2 + r.2)⟩
  else q

/-- The furthest an axis can go in the time `T`. -/
def reach (v a w f V A T : ℝ) : ℝ :=
  let q := contact v a w f V A T
  area v a w f q.p q.z q.h q.k q.c

/-- The test that the end states can be joined in the time `T` with no speed limit and no distance to cover. -/
def Joins (v a w f A T : ℝ) : Prop :=
  let S := T + a - f
  let e := excess v a w f
  let q := free a A S e
  0 ≤ S ∧ (S = 0 → e = 0) ∧ |e| ≤ A*S ∧ a ≤ q.p ∧ -f ≤ q.z

/-- What `ramp` gives: a switch within the limit, a hold only at the limit, and the gain `g`. -/
theorem ramp_spec (ha : 0 < A) (hg : 0 ≤ g) :
    0 ≤ (ramp A g).1 ∧ (ramp A g).1 ≤ A ∧ 0 ≤ (ramp A g).2 ∧
      ((ramp A g).2 = 0 ∨ (ramp A g).1 = A) ∧ gain (ramp A g).1 (ramp A g).2 = g := by
  have s := Real.sq_sqrt hg
  have s0 := Real.sqrt_nonneg g
  refine ⟨le_min ha.le s0, min_le_left _ _, le_max_left _ _, ?_, ?_⟩
  all_goals
    simp only [ramp, gain]
    rcases le_total √g A with l | l
    · have : g/A - A ≤ 0 := by
        rw [sub_nonpos, div_le_iff₀ ha]; nlinarith
      rw [max_eq_left this, min_eq_right l]
      simp [s]
    · have : 0 ≤ g/A - A := by
        rw [sub_nonneg, le_div_iff₀ ha]; nlinarith
      rw [max_eq_right this, min_eq_left l]
      first
        | exact Or.inr rfl
        | field_simp; ring

/-- A ramp that gains `g` starts no lower than any contact that gains no more. -/
private lemma ramp_mono (ha : 0 < A) (pA : p ≤ A) (h0 : 0 ≤ h) (hg : gain p h ≤ g) :
    p ≤ (ramp A g).1 := by
  rcases le_or_gt p 0 with n | n
  · exact n.trans (le_min ha.le (Real.sqrt_nonneg _))
  refine le_min pA (Real.le_sqrt_of_sq_le ?_)
  unfold gain at hg
  nlinarith [mul_nonneg n.le h0]

/-- The same phases and speeds with no speed limit. -/
private lemma contact_free (ha : 0 < A) (aA : |a| ≤ A) (hp : Phases a f A T p z h k 0)
    (eq : base v a + gain p h = base w f + gain z k) :
    Phases a f A T (free a A (T + a - f) (excess v a w f)).p
        (free a A (T + a - f) (excess v a w f)).z (free a A (T + a - f) (excess v a w f)).h
        (free a A (T + a - f) (excess v a w f)).k 0 ∧
      base v a + gain (free a A (T + a - f) (excess v a w f)).p (free a A (T + a - f)
        (excess v a w f)).h = base w f + gain (free a A (T + a - f) (excess v a w f)).z
          (free a A (T + a - f) (excess v a w f)).k ∧
      (free a A (T + a - f) (excess v a w f)).c = 0 ∧ Joins v a w f A T := by
  have hp' := hp
  obtain ⟨ap, fz, pz, pA, zA, h0, k0, _, ph, zk, _, time⟩ := hp
  have hS : 0 ≤ T + a - f := by linarith
  have speed : gain p h - gain z k = excess v a w f := by unfold excess; linarith
  have bound : |excess v a w f| ≤ A*(T + a - f) := by
    rw [← speed, time, abs_le]
    unfold gain
    have h1 : h*p ≤ h*A := mul_le_mul_of_nonneg_left pA h0
    have k1 : k*z ≤ k*A := mul_le_mul_of_nonneg_left zA k0
    have h2 : h*p = h*A := by rcases ph with x | x <;> rw [x]; ring
    have k2 : k*z = k*A := by rcases zk with x | x <;> rw [x]; ring
    have t1 := mul_nonneg pz (show 0 ≤ 2*A - (p - z) by linarith)
    have t2 := mul_nonneg pz (show 0 ≤ 2*A + (p - z) by linarith)
    constructor <;> nlinarith [mul_nonneg ha.le h0, mul_nonneg ha.le k0]
  rcases hS.eq_or_lt with s | s
  · have hz : z = -p := by linarith
    have hh : h = 0 := by linarith
    have hk : k = 0 := by linarith
    have ez : excess v a w f = 0 := by rw [← speed, hh, hk, hz]; unfold gain; ring
    have q : free a A (T + a - f) (excess v a w f) = ⟨a, -a, 0, 0, 0⟩ := by
      rw [free, ite_eq_left s.symm]
    have af : a ≤ f := by linarith
    obtain ⟨a1, a2⟩ := abs_le.mp aA
    refine ⟨?_, ?_, ?_, hS, fun _ => ez, bound, ?_, ?_⟩ <;> rw [q]
    · exact ⟨le_rfl, by linarith, by simp, ap.trans pA, by linarith, le_rfl, le_rfl, le_rfl, .inl rfl,
        .inl rfl, .inl rfl, by simp; linarith⟩
    · unfold excess at ez
      simp only [gain]; linarith
    · simp; exact af
  · have q := free_unique (a := a) ha s pz pA zA h0 k0 ph zk (by linarith) speed
    refine ⟨?_, ?_, ?_, hS, fun x => absurd x s.ne', bound, ?_, ?_⟩ <;> rw [q]
    · exact hp'
    · exact eq
    · exact ap
    · exact fz

/-- `free` has the phases of a contact whenever the end speeds allow one. -/
private lemma free_spec (ha : 0 < A) (hS : 0 ≤ S) (h0 : S = 0 → e = 0) (he : |e| ≤ A*S) (aA : |a| ≤ A) :
    let q := free a A S e
    0 ≤ q.p + q.z ∧ q.p ≤ A ∧ q.z ≤ A ∧ 0 ≤ q.h ∧ 0 ≤ q.k ∧ q.c = 0 ∧ (q.h = 0 ∨ q.p = A) ∧
      (q.k = 0 ∨ q.z = A) ∧ S = 2*(q.p + q.z) + q.h + q.k ∧ gain q.p q.h - gain q.z q.k = e := by
  intro q
  obtain ⟨a1, a2⟩ := abs_le.mp aA
  rcases hS.eq_or_lt with s | s
  · have e0 := h0 s.symm
    have hq : q = ⟨a, -a, 0, 0, 0⟩ := by
      show free a A S e = ⟨a, -a, 0, 0, 0⟩
      rw [free, ite_eq_left s.symm]
    rw [hq, e0]
    show 0 ≤ a + -a ∧ a ≤ A ∧ -a ≤ A ∧ (0:ℝ) ≤ 0 ∧ (0:ℝ) ≤ 0 ∧ (0:ℝ) = 0 ∧ ((0:ℝ) = 0 ∨ a = A) ∧
      ((0:ℝ) = 0 ∨ -a = A) ∧ S = 2*(a + -a) + 0 + 0 ∧ gain a 0 - gain (-a) 0 = 0
    exact ⟨by simp, a2, by linarith, le_rfl, le_rfl, rfl, .inl rfl, .inl rfl, by linarith,
      by simp [gain]⟩
  obtain ⟨e1, e2⟩ := abs_le.mp he
  simp only [q, free, small_iff s, ite_eq_right s.ne', gain]
  split_ifs with g1 g2 g3
  · have d1 : e/S ≤ |e|/S := div_le_div_of_nonneg_right (le_abs_self e) s.le
    have d2 : -(|e|/S) ≤ e/S := by
      rw [← neg_div]; exact div_le_div_of_nonneg_right (neg_abs_le e) s.le
    have b := (small_iff s).mpr g1
    refine ⟨by linarith, by linarith, by linarith, le_rfl, le_rfl, rfl, .inl rfl, .inl rfl, by ring, ?_⟩
    field_simp; ring
  · obtain ⟨b1, b2⟩ := abs_le.mp g2
    have d1 : e/(2*A) ≤ (S - 4*A)/2 := by rw [div_le_iff₀ (by linarith)]; linarith
    have d2 : -((S - 4*A)/2) ≤ e/(2*A) := by rw [le_div_iff₀ (by linarith)]; linarith
    refine ⟨by linarith, le_rfl, le_rfl, by linarith, by linarith, rfl, .inr rfl, .inr rfl, by ring, ?_⟩
    field_simp; ring
  · rw [abs_of_nonneg g3] at g1 g2
    have n : 0 ≤ A*S - e := by linarith
    have sq := Real.sq_sqrt n
    have r0 := Real.sqrt_nonneg (A*S - e)
    have r1 : √(A*S - e) ≤ 2*A := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
    have r2 : √(A*S - e) ≤ S/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
    refine ⟨by linarith, le_rfl, by linarith, by linarith, le_rfl, rfl, .inr rfl, .inl rfl, by ring, ?_⟩
    nlinarith
  · rw [abs_of_neg (not_le.mp g3)] at g1 g2
    have n : 0 ≤ A*S + e := by linarith
    have sq := Real.sq_sqrt n
    have r0 := Real.sqrt_nonneg (A*S + e)
    have r1 : √(A*S + e) ≤ 2*A := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
    have r2 : √(A*S + e) ≤ S/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith⟩
    refine ⟨by linarith, by linarith, le_rfl, le_rfl, by linarith, rfl, .inl rfl, .inr rfl, by ring, ?_⟩
    nlinarith

/-- `free` joins the end states in the time `T`, whatever speeds and distance that takes. -/
private lemma joins_motion (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) (hT : Joins v a w f A T) :
    let q := free a A (T + a - f) (excess v a w f)
    ∃ d W, BoundaryMotion d v a w f W A 1 T (profile a f A T (2*q.p + q.h - a) 0) := by
  obtain ⟨hS, h0, he, ap, fz⟩ := hT
  obtain ⟨pz, pA, zA, hh, hk, _, ph, zk, time, speed⟩ := free_spec ha hS h0 he aA
  set q := free a A (T + a - f) (excess v a w f)
  unfold excess at speed
  let W := |v| + |w| + A^2 + |base v a + gain q.p q.h|
  have sq (x : ℝ) (hx : |x| ≤ A) : |x*|x|/2| ≤ A^2 := by
    rw [abs_div, abs_mul, abs_abs, abs_two]
    nlinarith [abs_nonneg x, mul_le_mul hx hx (abs_nonneg x) ha.le]
  have safe (u x : ℝ) (hu : |u| ≤ |v| + |w|) (hx : |x| ≤ A) : Safe u x W A := by
    have m := abs_nonneg (base v a + gain q.p q.h)
    refine ⟨by simp only [W]; nlinarith, hx, (abs_add_le _ _).trans ?_⟩
    simp only [W]; linarith [sq x hx]
  have fit : Fits v a w f W A T q.p q.z q.h q.k 0 :=
    ⟨⟨ap, fz, pz, pA, zA, hh, hk, le_rfl, ph, zk, .inl rfl, by linarith⟩, by linarith, .inl rfl,
      .inr (.inr ((le_abs_self _).trans (by
        have := abs_nonneg v
        have := abs_nonneg w
        simp only [W]; nlinarith)))⟩
  exact ⟨_, W, fit.motion (safe v a (by linarith [abs_nonneg w]) aA)
      (safe w (-f) (by linarith [abs_nonneg v]) (by simpa using fA))⟩

/-- **The velocity test is exact:** `Joins` says when some acceleration joins the end states in time `T`. -/
theorem joins_iff (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) :
    Joins v a w f A T ↔ Domain v a w f A T := by
  constructor
  · intro hT
    obtain ⟨_, _, m⟩ := joins_motion ha aA fA hT
    exact domain_of_motion m
  · intro dom
    obtain ⟨p, z, h, k, hp, eq⟩ := dom.phases aA fA
    exact (contact_free ha aA hp eq).2.2.2

/-- **Velocity control at a given duration, written down:** the motion exists exactly when `Joins` holds. -/
theorem velocity_at (ha : 0 < A) (aA : |a| ≤ A) (fA : |f| ≤ A) :
    let q := free a A (T + a - f) (excess v a w f)
    (Joins v a w f A T → VelocityState1D.Motion v a w f A 1 T (profile a f A T (2*q.p + q.h - a) 0)) ∧
      ((∃ g, VelocityState1D.Motion v a w f A 1 T g) → Joins v a w f A T) := by
  refine ⟨fun hT => ?_, fun ⟨g, m⟩ => (joins_iff ha aA fA).mpr ?_⟩
  · obtain ⟨_, _, m⟩ := joins_motion ha aA fA hT
    exact ⟨m.time_nonneg, m.acc_start, m.acc_end, m.acc_bound, m.jerk_bound, m.vel_end⟩
  · simpa only [Domain, div_one] using m.allowed zero_lt_one

/-- A ramp to the speed limit starts at least at the acceleration that the state has. -/
theorem start_le (_ha : 0 < A) (hv : Safe v a V A) : a ≤ (ramp A (V - base v a)).1 := by
  refine le_min (le_of_abs_le hv.2.1) ?_
  rcases le_total a 0 with n | n
  · exact n.trans (Real.sqrt_nonneg _)
  refine Real.le_sqrt_of_sq_le ?_
  have := le_of_abs_le hv.2.2
  rw [abs_of_nonneg n] at this
  unfold base; linarith

/-- A ramp takes no longer than a contact that gains at least as much. -/
private lemma ramp_time_le (ha : 0 < A) (hg : 0 ≤ g) (p0 : 0 < p) (pA : p ≤ A) (h0 : 0 ≤ h)
    (ph : h = 0 ∨ p = A) (le : g ≤ gain p h) :
    2*(ramp A g).1 + (ramp A g).2 ≤ 2*p + h := by
  unfold gain at le
  have s := Real.sq_sqrt hg
  have s0 := Real.sqrt_nonneg g
  simp only [ramp]
  rcases le_total √g A with l | l
  · have : g/A - A ≤ 0 := by rw [sub_nonpos, div_le_iff₀ ha]; nlinarith
    rw [max_eq_left this, min_eq_right l]
    have : √g ≤ p + h/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith [sq_nonneg h]⟩
    linarith
  · have : 0 ≤ g/A - A := by rw [sub_nonneg, le_div_iff₀ ha]; nlinarith
    rw [max_eq_right this, min_eq_left l]
    have e : p = A := by
      rcases ph with rfl | x
      · nlinarith
      · exact x
    have : g/A ≤ A + h := by rw [div_le_iff₀ ha]; rw [e] at le; linarith
    linarith

/-- **The explicit contact is an envelope contact.** -/
theorem contact_fits (ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) :
    Fits v a w f V A T (contact v a w f V A T).p (contact v a w f V A T).z (contact v a w f V A T).h
      (contact v a w f V A T).k (contact v a w f V A T).c := by
  have fA : |f| ≤ A := by simpa using hw.2.1
  obtain ⟨_, _, _, _, hp, eq⟩ := dom.phases hv.2.1 fA
  obtain ⟨hp, eq, c0, _⟩ := contact_free ha hv.2.1 hp eq
  unfold contact
  set q := free a A (T + a - f) (excess v a w f)
  dsimp only
  split_ifs with cap
  swap
  · rw [c0]
    refine ⟨hp, eq, .inl rfl, ?_⟩
    by_contra! n
    exact cap n
  obtain ⟨p0, z0, _⟩ := cap
  obtain ⟨ap, fz, pz, pA, zA, h0, k0, _, ph, zk, _, time⟩ := hp
  have gl : 0 ≤ V - base v a := by
    unfold base; linarith [le_of_abs_le hv.1, sq_nonneg a]
  have gr : 0 ≤ V - base w f := by
    unfold base; linarith [le_of_abs_le hw.1, sq_nonneg f]
  obtain ⟨l1, l2, l3, l4, l5⟩ := ramp_spec ha gl
  obtain ⟨r1, r2, r3, r4, r5⟩ := ramp_spec ha gr
  have sl := start_le ha hv
  have sr := start_le ha hw
  rw [show base w (-f) = base w f by simp [base]] at sr
  have tl := ramp_time_le ha gl p0 pA h0 ph (by linarith)
  have tr := ramp_time_le ha gr z0 zA k0 zk (by linarith)
  exact ⟨⟨sl, sr, by linarith, l2, r2, l3, r3, by linarith, l4, r4, .inr ⟨l1, r1⟩, by ring⟩,
    by rw [l5, r5]; ring, .inr (by rw [l5]; ring), .inr (.inr (by rw [l5]; linarith))⟩

/-- **`reach` is the greatest displacement in the time `T`.** -/
theorem reach_isGreatest (ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) :
    IsGreatest {d | ∃ g, BoundaryMotion d v a w f V A 1 T g} (reach v a w f V A T) :=
  Upper.greatest ⟨_, _, _, _, _, contact_fits ha dom hv hw, rfl⟩ hv hw

/-- The acceleration of the motion that goes furthest in the time `T`. -/
def furthest (v a w f V A T : ℝ) : ℝ → ℝ :=
  let q := contact v a w f V A T
  profile a f A T (2*q.p + q.h - a) q.c

/-- The share of the furthest motion in the mix that covers `D`; the rest is the least motion. -/
def share (D v a w f V A T : ℝ) : ℝ :=
  (D + reach (-v) (-a) (-w) (-f) V A T) / (reach v a w f V A T + reach (-v) (-a) (-w) (-f) V A T)

/-- An acceleration that covers `D` in the time `T`: a mix of the two extremal ones. -/
def between (D v a w f V A T t : ℝ) : ℝ :=
  (1 - share D v a w f V A T) * -furthest (-v) (-a) (-w) (-f) V A T t +
    share D v a w f V A T * furthest v a w f V A T t

/-- The mirrored end states can be joined in the same time. -/
theorem domain_neg (ha : 0 < A) (dom : Domain v a w f A T) (hv : Safe v a V A)
    (hw : Safe w (-f) V A) : Domain (-v) (-a) (-w) (-f) A T := by
  obtain ⟨g, m⟩ := (reach_isGreatest ha dom hv hw).1
  exact domain_of_motion (reflection m)

/-- **A motion of the given duration, written down.** -/
theorem motion_at (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hT : Joins v a w f A T)
    (lo : -reach (-v) (-a) (-w) (-f) V A T ≤ D) (hi : D ≤ reach v a w f V A T) :
    BoundaryMotion D v a w f V A 1 T (between D v a w f V A T) := by
  have fA : |f| ≤ A := by simpa using hw.2.1
  have dom := (joins_iff ha hv.2.1 fA).mp hT
  have up : BoundaryMotion (reach v a w f V A T) v a w f V A 1 T (furthest v a w f V A T) :=
    (contact_fits ha dom hv hw).motion hv hw
  have down' : BoundaryMotion (reach (-v) (-a) (-w) (-f) V A T) (-v) (-a) (-w) (-f) V A 1 T
      (furthest (-v) (-a) (-w) (-f) V A T) :=
    (contact_fits ha (domain_neg ha dom hv hw) (safe_neg hv) (safe_neg hw)).motion (safe_neg hv)
      (safe_neg hw)
  have down := reflection down'
  simp only [neg_neg] at down
  set U := reach v a w f V A T with hU
  set W := reach (-v) (-a) (-w) (-f) V A T with hW
  have width : 0 ≤ U + W := by linarith
  have x0 : 0 ≤ share D v a w f V A T := div_nonneg (by linarith) width
  have x1 : share D v a w f V A T ≤ 1 := div_le_one_of_le₀ (by linarith) width
  have mixed := mix_motion zero_lt_one x0 x1 down up
  have dist : (1 - share D v a w f V A T) * -W + share D v a w f V A T * U = D := by
    rcases width.eq_or_lt with z | z
    · have s : share D v a w f V A T = 0 := by rw [share, ← hU, ← hW, ← z, div_zero]
      rw [s]; linarith
    · rw [share, ← hU, ← hW]; field_simp; ring
  rw [dist] at mixed
  exact mixed

/-- **Which durations are feasible, by explicit comparisons.** -/
theorem motion_iff (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    (∃ g, BoundaryMotion D v a w f V A 1 T g) ↔
      Joins v a w f A T ∧ -reach (-v) (-a) (-w) (-f) V A T ≤ D ∧ D ≤ reach v a w f V A T := by
  have fA : |f| ≤ A := by simpa using hw.2.1
  constructor
  · rintro ⟨g, m⟩
    have dom := domain_of_motion m
    exact ⟨(joins_iff ha hv.2.1 fA).mpr dom,
      neg_le.mp ((reach_isGreatest ha (domain_of_motion (reflection m)) (safe_neg hv)
        (safe_neg hw)).2 ⟨_, reflection m⟩),
      (reach_isGreatest ha dom hv hw).2 ⟨g, m⟩⟩
  · rintro ⟨hT, lo, hi⟩
    exact ⟨_, motion_at ha hv hw hT lo hi⟩

/-! ### The phases of the motion -/

/-- The times at which `furthest` changes its jerk. -/
def furthestBreaks (v a w f V A T : ℝ) : Finset ℝ :=
  let q := contact v a w f V A T
  breaks a f T q.p q.z q.h q.c

/-- The times at which `between` changes its jerk: at most twelve, so at most thirteen phases. -/
def betweenBreaks (v a w f V A T : ℝ) : Finset ℝ :=
  furthestBreaks v a w f V A T ∪ furthestBreaks (-v) (-a) (-w) (-f) V A T

theorem betweenBreaks_card (v a w f V A T : ℝ) : (betweenBreaks v a w f V A T).card ≤ 12 := by
  have h1 : (furthestBreaks v a w f V A T).card ≤ 6 := breaks_card _ _ _ _ _ _ _
  have h2 : (furthestBreaks (-v) (-a) (-w) (-f) V A T).card ≤ 6 := breaks_card _ _ _ _ _ _ _
  have h3 := Finset.card_union_le (furthestBreaks v a w f V A T)
    (furthestBreaks (-v) (-a) (-w) (-f) V A T)
  unfold betweenBreaks
  omega

/-- **The phases of the motion, written out:** between the times of `betweenBreaks` the jerk of `between` is
constant and within the limit. -/
theorem between_phased (ha : 0 < A) (hv : Safe v a V A) (hw : Safe w (-f) V A) (hT : Joins v a w f A T)
    (lo : -reach (-v) (-a) (-w) (-f) V A T ≤ D) (hi : D ≤ reach v a w f V A T) :
    Phased (betweenBreaks v a w f V A T) 1 T (between D v a w f V A T) := by
  have fA : |f| ≤ A := by simpa using hw.2.1
  have dom := (joins_iff ha hv.2.1 fA).mp hT
  have up : Phased (furthestBreaks v a w f V A T) 1 T (furthest v a w f V A T) :=
    (contact_fits ha dom hv hw).phased hv hw
  have down : Phased (furthestBreaks (-v) (-a) (-w) (-f) V A T) 1 T
      (furthest (-v) (-a) (-w) (-f) V A T) :=
    (contact_fits ha (domain_neg ha dom hv hw) (safe_neg hv) (safe_neg hw)).phased (safe_neg hv)
      (safe_neg hw)
  have width : 0 ≤ reach v a w f V A T + reach (-v) (-a) (-w) (-f) V A T := by linarith
  have x0 : 0 ≤ share D v a w f V A T := div_nonneg (by linarith) width
  have x1 : share D v a w f V A T ≤ 1 := div_le_one_of_le₀ (by linarith) width
  intro x y hx hxy hy free
  obtain ⟨c, m, hm, e⟩ := up x y hx hxy hy fun t ht => free t (Finset.mem_union_left _ ht)
  obtain ⟨c', m', hm', e'⟩ := down x y hx hxy hy fun t ht => free t (Finset.mem_union_right _ ht)
  refine ⟨(1 - share D v a w f V A T) * -c' + share D v a w f V A T * c,
    (1 - share D v a w f V A T) * -m' + share D v a w f V A T * m, ?_, fun s hs => ?_⟩
  · refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg (sub_nonneg.mpr x1), abs_neg]
    have b1 := mul_le_mul_of_nonneg_left hm' (sub_nonneg.mpr x1)
    have b2 := mul_le_mul_of_nonneg_left hm x0
    linarith
  · unfold between
    rw [e s hs, e' s hs]; ring

/-! ### Any jerk limit -/

variable {v0 a0 vf af J : ℝ}

/-- The explicit test that one axis has a motion of duration `T`. -/
def Feasible (D v0 a0 vf af V A J T : ℝ) : Prop :=
  Joins (v0/J) (a0/J) (vf/J) (af/J) (A/J) T ∧
    -reach (-(v0/J)) (-(a0/J)) (-(vf/J)) (-(af/J)) (V/J) (A/J) T ≤ D/J ∧
    D/J ≤ reach (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T

/-- The acceleration at time `t` of the motion of duration `T`. -/
def accel (D v0 a0 vf af V A J T t : ℝ) : ℝ :=
  J * between (D/J) (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T t

section
variable (ha : 0 < A) (hj : 0 < J) (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V)
include ha hj h0 ha0 hf haf hs he

/-- **Feasible durations with any jerk limit, by explicit comparisons.** -/
theorem feasible_iff :
    (∃ g, Motion D v0 a0 vf af V A J T g) ↔ Feasible D v0 a0 vf af V A J T := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  refine Iff.trans ⟨?_, ?_⟩ (motion_iff (div_pos ha hj) l r)
  · rintro ⟨g, m⟩
    have norm := scale (inv_pos.mpr hj) m
    rw [inv_mul_cancel₀ hj.ne'] at norm
    simp only [← div_eq_inv_mul] at norm
    exact ⟨_, norm⟩
  · rintro ⟨g, m⟩
    exact ⟨_, by simpa only [mul_div_cancel₀ _ hj.ne', mul_one] using scale hj m⟩

/-- **The motion with any jerk limit, written down.** -/
theorem accel_motion (hT : Feasible D v0 a0 vf af V A J T) :
    Motion D v0 a0 vf af V A J T (accel D v0 a0 vf af V A J T) := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have m := scale hj (motion_at (div_pos ha hj) l r hT.1 hT.2.1 hT.2.2)
  simp only [mul_div_cancel₀ _ hj.ne', mul_one] at m
  exact m

/-- **The phases with any jerk limit:** at most thirteen, each of constant jerk within `J`. -/
theorem accel_phased (hT : Feasible D v0 a0 vf af V A J T) :
    Phased (betweenBreaks (v0/J) (a0/J) (vf/J) (af/J) (V/J) (A/J) T) J T
      (accel D v0 a0 vf af V A J T) := by
  have l := normalized hj h0 ha0 hs
  have r : Safe (vf/J) (-(af/J)) (V/J) (A/J) := by
    simpa only [neg_div] using normalized hj hf (by simpa using haf : |-af| ≤ A) he
  have ph := between_phased (div_pos ha hj) l r hT.1 hT.2.1 hT.2.2
  intro x y hx hxy hy free
  obtain ⟨c, m, hm, e⟩ := ph x y hx hxy hy free
  refine ⟨J*c, J*m, ?_, fun s hs => ?_⟩
  · rw [abs_mul, abs_of_pos hj]
    exact mul_le_of_le_one_right hj.le hm
  · unfold accel
    rw [e s hs]; ring

end

end

end Trajectories.FixedDuration
