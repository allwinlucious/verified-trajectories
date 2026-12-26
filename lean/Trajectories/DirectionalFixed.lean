/-
spec/limits-and-durations.md, section 1, with a jerk limit: one axis with limits per direction at a duration that
is given, in closed form. The jerk limit is `1` here; `DirectionalClosed` scales it.

- `contact` gives the phases of the motion that goes furthest in a given time, with comparisons and square
  roots only.
- `motion_iff` decides whether a duration is feasible, by comparisons of explicit numbers.
- `motion_at` writes a motion of that duration down, and `between_phased` its at most twelve switch times.

The speed stays in `[lo, V]` and the acceleration in `[-N, P]`, as in `DirectionalContact`.
-/
import Trajectories.DirectionalContact

namespace Trajectories.FixedDuration

open PositionJerkGeneral1D
noncomputable section

variable {A g : ℝ}

/-- The switches `p` and `-z` of an envelope contact, its holds `h` and `k` and its cruise `c`. -/
structure Contact where
  p : ℝ
  z : ℝ
  h : ℝ
  k : ℝ
  c : ℝ

/-- The end speeds with the end accelerations taken off differ by this much. -/
def excess (v a w f : ℝ) : ℝ := base w f - base v a

/-- The first switch and the hold of a ramp from acceleration zero that gains the speed `g`. -/
def ramp (A g : ℝ) : ℝ × ℝ := (min A √g, max 0 (g/A - A))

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

end
end Trajectories.FixedDuration

namespace Trajectories.Directional

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel)
open PositionJerkGeneral1D (base offset gain area Phased breaks breaks_card)
open FixedDuration (Contact excess ramp ramp_spec)
open Recovery (Jerk)

noncomputable section

variable {D v a w f lo V P N T S e p z h k d : ℝ}

/-- The contact with no speed limit, for `S = T + a - f` and `e` the difference of the extended end speeds.
The five cases are: a single rising line, no hold, both holds, a hold at `P` only, a hold at `-N` only. -/
def free (a P N S e : ℝ) : Contact :=
  if S = 0 then ⟨a, -a, 0, 0, 0⟩
  else if S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4 then ⟨S/4 + e/S, S/4 - e/S, 0, 0, 0⟩
  else if (P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2 then
    ⟨P, N, (e + N*S - (P+N)^2)/(P+N), (P*S - e - (P+N)^2)/(P+N), 0⟩
  else if (P-N)*S/2 ≤ e then ⟨P, √(P*S - e) - P, S - 2*√(P*S - e), 0, 0⟩
  else ⟨√(N*S + e) - N, N, 0, S - 2*√(N*S + e), 0⟩

private lemma free_none (hS : 0 < S) (pP : p ≤ P) (zN : z ≤ N) (time : S = 2*(p+z))
    (speed : p^2 - z^2 = e) : free a P N S e = ⟨p, z, 0, 0, 0⟩ := by
  have pz : 0 < p + z := by linarith
  have c1 : S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4 := by
    rw [time, ← speed]
    constructor <;>
      nlinarith [mul_nonneg pz.le (sub_nonneg.mpr pP), mul_nonneg pz.le (sub_nonneg.mpr zN)]
  have ne : p + z ≠ 0 := pz.ne'
  have dv : e/S = (p - z)/2 := by rw [← speed, time]; field_simp; ring
  rw [free, ite_eq_right hS.ne', ite_eq_left c1, dv]
  congr 1 <;> linarith

private lemma free_top (hP : 0 < P) (hN : 0 < N) (pz : 0 ≤ P + z) (zN : z ≤ N) (h0 : 0 < h)
    (time : S = 2*(P+z) + h) (speed : P^2 + P*h - z^2 = e) :
    free a P N S e = ⟨P, z, h, 0, 0⟩ := by
  have hS : 0 < S := by linarith
  have PN : 0 < P + N := add_pos hP hN
  have sq : P*S - e = (P + z)^2 := by rw [time, ← speed]; ring
  have s2 : S^2 = (2*(P+z) + h)^2 := by rw [time]
  have n1 : ¬ (S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4) := by
    rintro ⟨-, x⟩
    nlinarith [mul_nonneg pz h0.le, mul_pos h0 h0]
  have e1 : (P+N)*S = 2*(P+N)*(P+z) + (P+N)*h := by rw [time]; ring
  rw [free, ite_eq_right hS.ne', ite_eq_right n1]
  rcases zN.eq_or_lt with ez | lt
  · rw [ez] at sq e1
    have c2 : (P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2 :=
      ⟨by nlinarith [mul_pos PN h0], by linarith⟩
    have hh : (e + N*S - (P+N)^2)/(P+N) = h := by
      rw [div_eq_iff PN.ne']; nlinarith
    have kk : (P*S - e - (P+N)^2)/(P+N) = 0 := by
      rw [div_eq_iff PN.ne', zero_mul]; linarith
    rw [ite_eq_left c2, hh, kk, ez]
  · have n2 : ¬ ((P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2) := by
      rintro ⟨-, x⟩
      nlinarith [mul_pos (sub_pos.mpr lt) (show 0 < 2*P + N + z by linarith)]
    have c3 : (P-N)*S/2 ≤ e := by
      nlinarith [mul_nonneg pz (sub_nonneg.mpr zN), mul_pos PN h0]
    rw [ite_eq_right n2, ite_eq_left c3, sq, Real.sqrt_sq pz]
    congr 1 <;> linarith

private lemma free_bottom (hP : 0 < P) (hN : 0 < N) (pz : 0 ≤ p + N) (pP : p ≤ P) (k0 : 0 < k)
    (time : S = 2*(p+N) + k) (speed : p^2 - (N^2 + N*k) = e) :
    free a P N S e = ⟨p, N, 0, k, 0⟩ := by
  have hS : 0 < S := by linarith
  have PN : 0 < P + N := add_pos hP hN
  have sq : N*S + e = (p + N)^2 := by rw [time, ← speed]; ring
  have s2 : S^2 = (2*(p+N) + k)^2 := by rw [time]
  have n1 : ¬ (S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4) := by
    rintro ⟨x, -⟩
    nlinarith [mul_nonneg pz k0.le, mul_pos k0 k0]
  have e1 : (P+N)*S = 2*(P+N)*(p+N) + (P+N)*k := by rw [time]; ring
  rw [free, ite_eq_right hS.ne', ite_eq_right n1]
  rcases pP.eq_or_lt with ep | lt
  · rw [ep] at sq e1
    have c2 : (P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2 :=
      ⟨by linarith, by nlinarith [mul_pos PN k0]⟩
    have hh : (e + N*S - (P+N)^2)/(P+N) = 0 := by
      rw [div_eq_iff PN.ne', zero_mul]; linarith
    have kk : (P*S - e - (P+N)^2)/(P+N) = k := by
      rw [div_eq_iff PN.ne']; nlinarith
    rw [ite_eq_left c2, hh, kk, ep]
  · have n2 : ¬ ((P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2) := by
      rintro ⟨x, -⟩
      nlinarith [mul_pos (sub_pos.mpr lt) (show 0 < P + p + 2*N by linarith)]
    have n3 : ¬ ((P-N)*S/2 ≤ e) := by
      intro x
      nlinarith [mul_nonneg pz (sub_nonneg.mpr pP), mul_pos PN k0]
    rw [ite_eq_right n2, ite_eq_right n3, sq, Real.sqrt_sq pz]
    congr 1 <;> linarith

private lemma free_both (hP : 0 < P) (hN : 0 < N) (h0 : 0 < h) (k0 : 0 < k)
    (time : S = 2*(P+N) + h + k) (speed : P^2 + P*h - (N^2 + N*k) = e) :
    free a P N S e = ⟨P, N, h, k, 0⟩ := by
  have PN : 0 < P + N := add_pos hP hN
  have hS : 0 < S := by linarith
  have e1 : S*(h+k) = S^2 - 2*(P+N)*S := by rw [time]; ring
  have n1 : ¬ (S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4) := by
    rintro ⟨x, y⟩
    nlinarith [mul_pos hS (add_pos h0 k0)]
  have e2 : e + N*S - (P+N)^2 = (P+N)*h := by rw [time, ← speed]; ring
  have e3 : P*S - e - (P+N)^2 = (P+N)*k := by rw [time, ← speed]; ring
  have c2 : (P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2 :=
    ⟨by linarith [mul_pos PN h0], by linarith [mul_pos PN k0]⟩
  rw [free, ite_eq_right hS.ne', ite_eq_right n1, ite_eq_left c2, e2, e3,
    mul_div_cancel_left₀ _ PN.ne', mul_div_cancel_left₀ _ PN.ne']

/-- **`free` is the only contact without a cruise.** -/
theorem free_unique (hP : 0 < P) (hN : 0 < N) (hS : 0 < S) (pz : 0 ≤ p + z) (pP : p ≤ P)
    (zN : z ≤ N) (h0 : 0 ≤ h) (k0 : 0 ≤ k) (ph : h = 0 ∨ p = P) (zk : k = 0 ∨ z = N)
    (time : S = 2*(p+z) + h + k) (speed : gain p h - gain z k = e) :
    free a P N S e = ⟨p, z, h, k, 0⟩ := by
  unfold gain at speed
  rcases h0.eq_or_lt with rfl | hp <;> rcases k0.eq_or_lt with rfl | kp
  · exact free_none hS pP zN (by linarith) (by linarith)
  · obtain rfl := zk.resolve_left kp.ne'
    exact free_bottom hP hN pz pP kp (by linarith) (by linarith)
  · obtain rfl := ph.resolve_left hp.ne'
    exact free_top hP hN pz zN hp (by linarith) (by linarith)
  · obtain rfl := zk.resolve_left kp.ne'
    obtain rfl := ph.resolve_left hp.ne'
    exact free_both hP hN hp kp (by linarith) (by linarith)

/-- The test that the end states can be joined in the time `T` with no speed limit and no distance to cover. -/
def Joins (v a w f P N T : ℝ) : Prop :=
  let S := T + a - f
  let e := excess v a w f
  let q := free a P N S e
  0 ≤ S ∧ (S = 0 → e = 0) ∧ -(N*S) ≤ e ∧ e ≤ P*S ∧ a ≤ q.p ∧ -f ≤ q.z

/-- `free` has the phases of a contact whenever the end speeds allow one. -/
private lemma free_spec (hP : 0 < P) (hN : 0 < N) (hS : 0 ≤ S) (h0 : S = 0 → e = 0)
    (lo1 : -(N*S) ≤ e) (hi1 : e ≤ P*S) (aN : -N ≤ a) (aP : a ≤ P) :
    let q := free a P N S e
    0 ≤ q.p + q.z ∧ q.p ≤ P ∧ q.z ≤ N ∧ 0 ≤ q.h ∧ 0 ≤ q.k ∧ q.c = 0 ∧ (q.h = 0 ∨ q.p = P) ∧
      (q.k = 0 ∨ q.z = N) ∧ S = 2*(q.p + q.z) + q.h + q.k ∧ gain q.p q.h - gain q.z q.k = e := by
  intro q
  have PN : 0 < P + N := add_pos hP hN
  rcases hS.eq_or_lt with s | s
  · have e0 := h0 s.symm
    have hq : q = ⟨a, -a, 0, 0, 0⟩ := by
      show free a P N S e = ⟨a, -a, 0, 0, 0⟩
      rw [free, ite_eq_left s.symm]
    rw [hq, e0]
    show 0 ≤ a + -a ∧ a ≤ P ∧ -a ≤ N ∧ (0:ℝ) ≤ 0 ∧ (0:ℝ) ≤ 0 ∧ (0:ℝ) = 0 ∧ ((0:ℝ) = 0 ∨ a = P) ∧
      ((0:ℝ) = 0 ∨ -a = N) ∧ S = 2*(a + -a) + 0 + 0 ∧ gain a 0 - gain (-a) 0 = 0
    exact ⟨by simp, aP, by linarith, le_rfl, le_rfl, rfl, .inl rfl, .inl rfl, by linarith,
      by simp [gain]⟩
  simp only [q, free, ite_eq_right s.ne', gain]
  split_ifs with g1 g2 g3
  · obtain ⟨b1, b2⟩ := g1
    have d1 : S/4 + e/S ≤ P := by
      rw [show S/4 + e/S = (S^2 + 4*e)/(4*S) by field_simp, div_le_iff₀ (by positivity)]
      linarith
    have d2 : S/4 - e/S ≤ N := by
      rw [show S/4 - e/S = (S^2 - 4*e)/(4*S) by field_simp, div_le_iff₀ (by positivity)]
      linarith
    refine ⟨by linarith, d1, d2, le_rfl, le_rfl, rfl, .inl rfl, .inl rfl, by ring, ?_⟩
    field_simp; ring
  · obtain ⟨b1, b2⟩ := g2
    refine ⟨by linarith, le_rfl, le_rfl, div_nonneg (by linarith) PN.le,
      div_nonneg (by linarith) PN.le, rfl, .inr rfl, .inr rfl, ?_, ?_⟩
    · field_simp; ring
    · field_simp; ring
  · have i1 : P*S - S^2/4 ≤ e := by
      by_contra hc
      push Not at hc
      exact g1 ⟨by linarith, hc.le⟩
    have i2 : P*S - (P+N)^2 ≤ e := by
      by_contra hc
      push Not at hc
      exact g2 ⟨by linarith, hc.le⟩
    have n : 0 ≤ P*S - e := by linarith
    have sq := Real.sq_sqrt n
    have r0 := Real.sqrt_nonneg (P*S - e)
    have r1 : √(P*S - e) ≤ P + N := Real.sqrt_le_iff.mpr ⟨PN.le, by linarith⟩
    have r2 : √(P*S - e) ≤ S/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by linarith⟩
    refine ⟨by linarith, le_rfl, by linarith, by linarith, le_rfl, rfl, .inr rfl, .inl rfl, by ring,
      ?_⟩
    nlinarith
  · have g3' : e < (P-N)*S/2 := not_le.mp g3
    have i1 : e ≤ S^2/4 - N*S := by
      by_contra hc
      push Not at hc
      exact g1 ⟨hc.le, by linarith⟩
    have i2 : e ≤ (P+N)^2 - N*S := by
      by_contra hc
      push Not at hc
      exact g2 ⟨hc.le, by linarith⟩
    have n : 0 ≤ N*S + e := by linarith
    have sq := Real.sq_sqrt n
    have r0 := Real.sqrt_nonneg (N*S + e)
    have r1 : √(N*S + e) ≤ P + N := Real.sqrt_le_iff.mpr ⟨PN.le, by linarith⟩
    have r2 : √(N*S + e) ≤ S/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by linarith⟩
    refine ⟨by linarith, by linarith, le_rfl, le_rfl, by linarith, rfl, .inl rfl, .inr rfl, by ring,
      ?_⟩
    nlinarith

/-- The same phases and speeds with no speed limit. -/
private lemma contact_free (hP : 0 < P) (hN : 0 < N) (aN : -N ≤ a)
    (hp : Phases a f P N T p z h k 0)
    (eq : base v a + gain p h = base w f + gain z k) :
    Phases a f P N T (free a P N (T + a - f) (excess v a w f)).p
        (free a P N (T + a - f) (excess v a w f)).z (free a P N (T + a - f) (excess v a w f)).h
        (free a P N (T + a - f) (excess v a w f)).k 0 ∧
      base v a + gain (free a P N (T + a - f) (excess v a w f)).p (free a P N (T + a - f)
        (excess v a w f)).h = base w f + gain (free a P N (T + a - f) (excess v a w f)).z
          (free a P N (T + a - f) (excess v a w f)).k ∧
      (free a P N (T + a - f) (excess v a w f)).c = 0 ∧ Joins v a w f P N T := by
  have hp' := hp
  obtain ⟨ap, fz, pz, pP, zN, h0, k0, _, ph, zk, _, time⟩ := hp
  have hS : 0 ≤ T + a - f := by linarith
  have speed : gain p h - gain z k = excess v a w f := by unfold excess; linarith
  have bound : -(N*(T + a - f)) ≤ excess v a w f ∧ excess v a w f ≤ P*(T + a - f) := by
    rw [← speed, show T + a - f = 2*(p+z) + h + k by linarith]
    unfold gain
    have h2 : h*p = h*P := by rcases ph with x | x <;> rw [x]; ring
    have k2 : k*z = k*N := by rcases zk with x | x <;> rw [x]; ring
    have t1 := mul_nonneg pz (show 0 ≤ 2*P - p + z by linarith)
    have t2 := mul_nonneg pz (show 0 ≤ 2*N + p - z by linarith)
    have t3 := mul_nonneg (show 0 ≤ P + z by linarith) k0
    have t4 := mul_nonneg (show 0 ≤ N + p by linarith) h0
    constructor <;> nlinarith
  rcases hS.eq_or_lt with s | s
  · have hz : z = -p := by linarith
    have hh : h = 0 := by linarith
    have hk : k = 0 := by linarith
    have ez : excess v a w f = 0 := by rw [← speed, hh, hk, hz]; unfold gain; ring
    have q : free a P N (T + a - f) (excess v a w f) = ⟨a, -a, 0, 0, 0⟩ := by
      rw [free, ite_eq_left s.symm]
    have af : a ≤ f := by linarith
    refine ⟨?_, ?_, ?_, hS, fun _ => ez, bound.1, bound.2, ?_, ?_⟩ <;> rw [q]
    · exact ⟨le_rfl, by linarith, by simp, ap.trans pP, by linarith, le_rfl, le_rfl, le_rfl, .inl rfl,
        .inl rfl, .inl rfl, by simp; linarith⟩
    · unfold excess at ez
      simp only [gain]; linarith
    · simp; exact af
  · have q := free_unique (a := a) hP hN s pz pP zN h0 k0 ph zk (by linarith) speed
    refine ⟨?_, ?_, ?_, hS, fun x => absurd x s.ne', bound.1, bound.2, ?_, ?_⟩ <;> rw [q]
    · exact hp'
    · exact eq
    · exact ap
    · exact fz

lemma Joins.phases (hP : 0 < P) (hN : 0 < N) (ha : -N ≤ a ∧ a ≤ P) (hT : Joins v a w f P N T) :
    let q := free a P N (T + a - f) (excess v a w f)
    Phases a f P N T q.p q.z q.h q.k 0 ∧ base v a + gain q.p q.h = base w f + gain q.z q.k := by
  obtain ⟨hS, h0, e1, e2, ap, fz⟩ := hT
  obtain ⟨pz, pP, zN, hh, hk, _, ph, zk, time, speed⟩ := free_spec hP hN hS h0 e1 e2 ha.1 ha.2
  set q := free a P N (T + a - f) (excess v a w f)
  unfold excess at speed
  exact ⟨⟨ap, fz, pz, pP, zN, hh, hk, le_rfl, ph, zk, .inl rfl, by linarith⟩, by linarith⟩

/-- **The velocity test is exact:** `Joins` says when some acceleration joins the end states in time `T`. -/
theorem joins_iff (hP : 0 < P) (hN : 0 < N) (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) :
    Joins v a w f P N T ↔ Domain v a w f P N T := by
  constructor
  · intro hT
    obtain ⟨hp, eq⟩ := hT.phases hP hN ha
    exact hp.domain ha hf eq
  · intro dom
    obtain ⟨p, z, h, k, hp, eq⟩ := dom.phases ha hf
    exact (contact_free hP hN ha.1 hp eq).2.2.2

/-- The contact at duration `T`: `free`, or two ramps to the speed limit and a cruise if `free` passes it. -/
def contact (v a w f V P N T : ℝ) : Contact :=
  let q := free a P N (T + a - f) (excess v a w f)
  if 0 < q.p ∧ 0 < q.z ∧ V < base v a + gain q.p q.h then
    let l := ramp P (V - base v a)
    let r := ramp N (V - base w f)
    ⟨l.1, r.1, l.2, r.2, T + a - f - (2*(l.1 + r.1) + l.2 + r.2)⟩
  else q

/-- The furthest an axis can go in the time `T`. -/
def reach (v a w f V P N T : ℝ) : ℝ :=
  let q := contact v a w f V P N T
  area v a w f q.p q.z q.h q.k q.c

/-- A ramp to the speed limit starts at least at the acceleration that the state has. -/
private lemma start_le (aP : a ≤ P) (hs : 0 ≤ a → v + a^2/2 ≤ V) :
    a ≤ (ramp P (V - base v a)).1 := by
  refine le_min aP ?_
  rcases le_total a 0 with n | n
  · exact n.trans (Real.sqrt_nonneg _)
  refine Real.le_sqrt_of_sq_le ?_
  have := hs n
  unfold base; linarith

/-- A ramp takes no longer than a contact that gains at least as much. -/
private lemma ramp_time_le (hP : 0 < P) (hd : 0 ≤ d) (p0 : 0 < p) (pP : p ≤ P) (h0 : 0 ≤ h)
    (ph : h = 0 ∨ p = P) (le : d ≤ gain p h) :
    2*(ramp P d).1 + (ramp P d).2 ≤ 2*p + h := by
  unfold gain at le
  have s := Real.sq_sqrt hd
  have s0 := Real.sqrt_nonneg d
  simp only [ramp]
  rcases le_total √d P with l | l
  · have : d/P - P ≤ 0 := by rw [sub_nonpos, div_le_iff₀ hP]; nlinarith
    rw [max_eq_left this, min_eq_right l]
    have : √d ≤ p + h/2 := Real.sqrt_le_iff.mpr ⟨by linarith, by nlinarith [sq_nonneg h]⟩
    linarith
  · have : 0 ≤ d/P - P := by rw [sub_nonneg, le_div_iff₀ hP]; nlinarith
    rw [max_eq_right this, min_eq_left l]
    have e : p = P := by
      rcases ph with rfl | x
      · nlinarith
      · exact x
    have : d/P ≤ P + h := by rw [div_le_iff₀ hP]; rw [e] at le; linarith
    linarith

/-- **The explicit contact is an envelope contact.** -/
theorem contact_fits (hP : 0 < P) (hN : 0 < N) (dom : Domain v a w f P N T)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    Fits v a w f V P N T (contact v a w f V P N T).p (contact v a w f V P N T).z
      (contact v a w f V P N T).h (contact v a w f V P N T).k (contact v a w f V P N T).c := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  obtain ⟨_, _, _, _, hp, eq⟩ := dom.phases ha hf
  obtain ⟨hp, eq, c0, _⟩ := contact_free hP hN ha.1 hp eq
  unfold contact
  set q := free a P N (T + a - f) (excess v a w f)
  dsimp only
  split_ifs with cap
  swap
  · rw [c0]
    refine ⟨hp, eq, .inl rfl, ?_⟩
    by_contra! n
    exact cap n
  obtain ⟨p0, z0, _⟩ := cap
  obtain ⟨ap, fz, pz, pP, zN, h0, k0, _, ph, zk, _, time⟩ := hp
  have gl : 0 ≤ V - base v a := by
    unfold base; linarith [hv.2.2.2.1, sq_nonneg a]
  have gr : 0 ≤ V - base w f := by
    unfold base; linarith [hw.2.2.2.1, sq_nonneg f]
  obtain ⟨l1, l2, l3, l4, l5⟩ := ramp_spec hP gl
  obtain ⟨r1, r2, r3, r4, r5⟩ := ramp_spec hN gr
  have sl : a ≤ (ramp P (V - base v a)).1 := start_le ha.2 fun e => by
    have := hv.2.2.2.2.2
    rw [abs_of_nonneg e] at this
    linarith
  have sr : -f ≤ (ramp N (V - base w (-f))).1 := start_le hw.2.1 fun e => by
    have := hw.2.2.2.2.2
    rw [abs_of_nonneg e] at this
    linarith
  rw [show base w (-f) = base w f by simp [base]] at sr
  have tl := ramp_time_le hP gl p0 pP h0 ph (by linarith)
  have tr := ramp_time_le hN gr z0 zN k0 zk (by linarith)
  exact ⟨⟨sl, sr, by linarith, l2, r2, l3, r3, by linarith, l4, r4, .inr ⟨l1, r1⟩, by ring⟩,
    by rw [l5, r5]; ring, .inr (by rw [l5]; ring), .inr (.inr (by rw [l5]; linarith))⟩

/-- **`reach` is the greatest displacement in the time `T`.** -/
theorem reach_isGreatest (hP : 0 < P) (hN : 0 < N) (dom : Domain v a w f P N T)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    IsGreatest {d | ∃ g, UnitMotion d v a w f lo V P N T g} (reach v a w f V P N T) :=
  Upper.greatest ⟨_, _, _, _, _, contact_fits hP hN dom hv hw, rfl⟩ hv hw

/-- The acceleration of the motion that goes furthest in the time `T`. -/
def furthest (v a w f V P N T : ℝ) : ℝ → ℝ :=
  let q := contact v a w f V P N T
  profile a f P N T (2*q.p + q.h - a) q.c

/-- The furthest motion in the other direction covers minus this much: the reach of the mirrored axis, whose
upper speed limit is `-lo` and whose acceleration limits are exchanged. -/
def reachBack (v a w f lo P N T : ℝ) : ℝ := reach (-v) (-a) (-w) (-f) (-lo) N P T

/-- The share of the furthest motion in the mix that covers `D`; the rest is the least motion. -/
def share (D v a w f lo V P N T : ℝ) : ℝ :=
  (D + reachBack v a w f lo P N T) / (reach v a w f V P N T + reachBack v a w f lo P N T)

/-- An acceleration that covers `D` in the time `T`: a mix of the two extremal ones. -/
def between (D v a w f lo V P N T t : ℝ) : ℝ :=
  (1 - share D v a w f lo V P N T) * -furthest (-v) (-a) (-w) (-f) (-lo) N P T t +
    share D v a w f lo V P N T * furthest v a w f V P N T t

/-- The mirrored end states can be joined in the same time. -/
theorem domain_neg (dom : Domain v a w f P N T) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) : Domain (-v) (-a) (-w) (-f) N P T := by
  obtain ⟨U, p, z, h, k, c, fit, rfl⟩ := dom.upper hv hw
  exact (fit.motion hv hw).mirror.domain

/-- **A motion of the given duration, written down.** -/
theorem motion_at (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (hT : Joins v a w f P N T) (lo1 : -reachBack v a w f lo P N T ≤ D)
    (hi1 : D ≤ reach v a w f V P N T) :
    UnitMotion D v a w f lo V P N T (between D v a w f lo V P N T) := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have dom := (joins_iff hP hN ha hf).mp hT
  have up : UnitMotion (reach v a w f V P N T) v a w f lo V P N T (furthest v a w f V P N T) :=
    (contact_fits hP hN dom hv hw).motion hv hw
  have down' : UnitMotion (reachBack v a w f lo P N T) (-v) (-a) (-w) (-f) (-V) (-lo) N P T
      (furthest (-v) (-a) (-w) (-f) (-lo) N P T) :=
    (contact_fits hN hP (domain_neg dom hv hw) (safe_neg hv) (safe_neg hw)).motion (safe_neg hv)
      (safe_neg hw)
  have down := down'.mirror
  simp only [neg_neg] at down
  set U := reach v a w f V P N T with hU
  set R := reachBack v a w f lo P N T with hR
  have width : 0 ≤ U + R := by linarith
  have x0 : 0 ≤ share D v a w f lo V P N T := div_nonneg (by linarith) width
  have x1 : share D v a w f lo V P N T ≤ 1 := div_le_one_of_le₀ (by linarith) width
  have mixed := UnitMotion.mix x0 x1 down up
  have dist : (1 - share D v a w f lo V P N T) * -R + share D v a w f lo V P N T * U = D := by
    rcases width.eq_or_lt with z | z
    · have s : share D v a w f lo V P N T = 0 := by rw [share, ← hU, ← hR, ← z, div_zero]
      rw [s]; linarith
    · rw [share, ← hU, ← hR]; field_simp; ring
  rw [dist] at mixed
  exact mixed

/-- **Which durations are feasible, by explicit comparisons.** -/
theorem motion_iff (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    (∃ g, UnitMotion D v a w f lo V P N T g) ↔
      Joins v a w f P N T ∧ -reachBack v a w f lo P N T ≤ D ∧ D ≤ reach v a w f V P N T := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  constructor
  · rintro ⟨g, hg⟩
    have dom := hg.domain
    exact ⟨(joins_iff hP hN ha hf).mpr dom,
      neg_le.mp ((reach_isGreatest hN hP hg.mirror.domain (safe_neg hv) (safe_neg hw)).2
        ⟨_, hg.mirror⟩),
      (reach_isGreatest hP hN dom hv hw).2 ⟨g, hg⟩⟩
  · rintro ⟨hT, lo1, hi1⟩
    exact ⟨_, motion_at hP hN hv hw hT lo1 hi1⟩

/-! ### The phases of the motion -/

/-- The times at which `furthest` changes its jerk. -/
def furthestBreaks (v a w f V P N T : ℝ) : Finset ℝ :=
  let q := contact v a w f V P N T
  breaks a f T q.p q.z q.h q.c

/-- The times at which `between` changes its jerk: at most twelve, so at most thirteen phases. -/
def betweenBreaks (v a w f lo V P N T : ℝ) : Finset ℝ :=
  furthestBreaks v a w f V P N T ∪ furthestBreaks (-v) (-a) (-w) (-f) (-lo) N P T

theorem betweenBreaks_card (v a w f lo V P N T : ℝ) : (betweenBreaks v a w f lo V P N T).card ≤ 12 := by
  have h1 : (furthestBreaks v a w f V P N T).card ≤ 6 := breaks_card _ _ _ _ _ _ _
  have h2 : (furthestBreaks (-v) (-a) (-w) (-f) (-lo) N P T).card ≤ 6 := breaks_card _ _ _ _ _ _ _
  have h3 := Finset.card_union_le (furthestBreaks v a w f V P N T)
    (furthestBreaks (-v) (-a) (-w) (-f) (-lo) N P T)
  unfold betweenBreaks
  omega

/-- **The phases of the motion, written out:** between the times of `betweenBreaks` the jerk of `between` is
constant and within the limit. -/
theorem between_phased (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) (hT : Joins v a w f P N T)
    (lo1 : -reachBack v a w f lo P N T ≤ D) (hi1 : D ≤ reach v a w f V P N T) :
    Phased (betweenBreaks v a w f lo V P N T) 1 T (between D v a w f lo V P N T) := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have dom := (joins_iff hP hN ha hf).mp hT
  have up : Phased (furthestBreaks v a w f V P N T) 1 T (furthest v a w f V P N T) :=
    (contact_fits hP hN dom hv hw).phased hv hw
  have down : Phased (furthestBreaks (-v) (-a) (-w) (-f) (-lo) N P T) 1 T
      (furthest (-v) (-a) (-w) (-f) (-lo) N P T) :=
    (contact_fits hN hP (domain_neg dom hv hw) (safe_neg hv) (safe_neg hw)).phased (safe_neg hv)
      (safe_neg hw)
  have width : 0 ≤ reach v a w f V P N T + reachBack v a w f lo P N T := by linarith
  have x0 : 0 ≤ share D v a w f lo V P N T := div_nonneg (by linarith) width
  have x1 : share D v a w f lo V P N T ≤ 1 := div_le_one_of_le₀ (by linarith) width
  intro x y hx hxy hy free
  obtain ⟨c, m, hm, e⟩ := up x y hx hxy hy fun t ht => free t (Finset.mem_union_left _ ht)
  obtain ⟨c', m', hm', e'⟩ := down x y hx hxy hy fun t ht => free t (Finset.mem_union_right _ ht)
  refine ⟨(1 - share D v a w f lo V P N T) * -c' + share D v a w f lo V P N T * c,
    (1 - share D v a w f lo V P N T) * -m' + share D v a w f lo V P N T * m, ?_, fun s hs => ?_⟩
  · refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg (sub_nonneg.mpr x1), abs_neg]
    have b1 := mul_le_mul_of_nonneg_left hm' (sub_nonneg.mpr x1)
    have b2 := mul_le_mul_of_nonneg_left hm x0
    linarith
  · unfold between
    rw [e s hs, e' s hs]; ring

end
end Trajectories.Directional
