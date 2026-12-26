/-
The corner is the origin, the two unit directions (c,-s), (c,s), where
c = cos (θ/2), s = sin (θ/2). The limits V,A,J are the segment minima.
As in Jerk1D, jerk is a Lipschitz bound, and joining cruise means zero
acceleration at both ends. We use squared Euclidean norms, not box limits.
-/
import Trajectories.Position1D

noncomputable section
namespace Trajectories.BlendAstra

open MeasureTheory intervalIntegral Set
open scoped Real

structure Angle (c s : ℝ) : Prop where
  hc : 0 < c
  hs : 0 < s
  unit : c ^ 2 + s ^ 2 = 1

theorem angle_of_turn {θ : ℝ} (h : 0 < θ) (hπ : θ < π) :
    Angle (Real.cos (θ / 2)) (Real.sin (θ / 2)) :=
  ⟨Real.cos_pos_of_mem_Ioo ⟨by linarith, by linarith⟩,
   Real.sin_pos_of_pos_of_lt_pi (by linarith) (by linarith),
   Real.cos_sq_add_sin_sq _⟩

structure Axis where
  x : ℝ → ℝ
  v : ℝ → ℝ
  a : ℝ → ℝ

structure Path where
  x : Axis
  y : Axis

def Evolves (T : ℝ) (f g : ℝ → ℝ) : Prop :=
  ∀ u ∈ Icc 0 T, ∀ t ∈ Icc 0 T, f t - f u = ∫ z in u..t, g z

structure Kinematics (T : ℝ) (q : Axis) : Prop where
  ca : ContinuousOn q.a (Icc 0 T)
  cv : ContinuousOn q.v (Icc 0 T)
  dx : Evolves T q.x q.v
  dv : Evolves T q.v q.a
  start : q.a 0 = 0
  finish : q.a T = 0

structure Safe (V A J T : ℝ) (p : Path) : Prop where
  time : 0 ≤ T
  kx : Kinematics T p.x
  ky : Kinematics T p.y
  speed : ∀ t ∈ Icc 0 T, p.x.v t ^ 2 + p.y.v t ^ 2 ≤ V ^ 2
  accel : ∀ t ∈ Icc 0 T, p.x.a t ^ 2 + p.y.a t ^ 2 ≤ A ^ 2
  jerk : ∀ u ∈ Icc 0 T, ∀ t ∈ Icc 0 T,
    (p.x.a t - p.x.a u) ^ 2 + (p.y.a t - p.y.a u) ^ 2 ≤ (J * |t - u|) ^ 2
  avoids : ∀ t ∈ Icc 0 T, p.x.x t ≠ 0 ∨ p.y.x t ≠ 0

structure Trip (c s V L M T : ℝ) (p : Path) : Prop where
  x₀ : p.x.x 0 = -L * c
  y₀ : p.y.x 0 = L * s
  x₁ : p.x.x T = M * c
  y₁ : p.y.x T = M * s
  vx₀ : p.x.v 0 = V * c
  vy₀ : p.y.v 0 = -(V * s)
  vx₁ : p.x.v T = V * c
  vy₁ : p.y.v T = V * s

/-- Outside the closed disk only points of the two finite segments are allowed. -/
def Disk (c s L M r T : ℝ) (p : Path) : Prop :=
  ∀ t ∈ Icc 0 T, p.x.x t ^ 2 + p.y.x t ^ 2 ≤ r ^ 2 ∨
    (∃ d ∈ Icc 0 L, p.x.x t = -d * c ∧ p.y.x t = d * s) ∨
    (∃ d ∈ Icc 0 M, p.x.x t = d * c ∧ p.y.x t = d * s)

/-- Relate Cartesian direction data to the requested turn, in radians. -/
structure Turn (θ c s : ℝ) : Prop extends Angle c s where
  pos : 0 < θ
  lt : θ < π
  cos : c = Real.cos (θ/2)
  sin : s = Real.sin (θ/2)

lemma turn_of_angle {θ : ℝ} (h : 0 < θ) (hπ : θ < π) :
    Turn θ (Real.cos (θ/2)) (Real.sin (θ/2)) :=
  ⟨angle_of_turn h hπ, h, hπ, rfl, rfl⟩

/-- The tool carries a continuous real orientation, even during a dwell.
Only the velocity equations become vacuous at zero speed. -/
structure Heading (θ ω T : ℝ) (p : Path) (φ φ' speed : ℝ → ℝ) : Prop where
  cont : ContinuousOn φ (Icc 0 T)
  deriv : ∀ t ∈ Ioo 0 T, HasDerivWithinAt φ (φ' t) (Ioi t) t
  bound : ∀ t ∈ Ioo 0 T, |φ' t| ≤ ω
  velocity : ∀ t ∈ Icc 0 T, 0 ≤ speed t ∧
    p.x.v t = speed t * Real.cos (φ t) ∧ p.y.v t = speed t * Real.sin (φ t)
  start : φ 0 = -(θ/2)
  finish : ∃ m : ℤ, φ T = θ/2 + 2*π*m

def Rate (θ ω T : ℝ) (p : Path) : Prop :=
  ∃ φ φ' speed, Heading θ ω T p φ φ' speed

/-- A necessary Cartesian inequality. On its own it says nothing about
orientation at rest. It is NOT the scenario-2 admissibility condition. -/
def CrossBound (ω T : ℝ) (p : Path) : Prop :=
  ∀ t ∈ Icc 0 T, |p.x.v t * p.y.a t - p.y.v t * p.x.a t| ≤
    ω * (p.x.v t ^ 2 + p.y.v t ^ 2)

def times (c s V A J L M : ℝ) (constraint : ℝ → Path → Prop) : Set ℝ :=
  {T | ∃ p, Safe V A J T p ∧ Trip c s V L M T p ∧ constraint T p}

def duration (s V A J : ℝ) := Jerk1D.tStar (2 * (V * s)) A J
def leg (s V A J : ℝ) := V * duration s V A J / 2

variable {c s V A J L M T r ω : ℝ} {p : Path}

lemma component {x y b : ℝ} (hb : 0 ≤ b) (h : x ^ 2 + y ^ 2 ≤ b ^ 2) :
    |y| ≤ b := abs_le_of_sq_le_sq (by linarith [sq_nonneg x]) hb

/-- A lower bound independent of either geometric constraint, even on unequal legs. -/
theorem transverse_bound (hs : 0 < s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) : duration s V A J ≤ T := by
  apply (Jerk1D.exists_changes_iff (by positivity) ha hj).mp
  refine ⟨p.y.a, h.time, h.ky.start, h.ky.finish,
    fun t ht => component ha.le (h.accel t ht),
    fun u hu t ht => component (by positivity) (h.jerk u hu t ht), ?_⟩
  rw [← h.ky.dv 0 ⟨le_rfl, h.time⟩ T ⟨h.time, le_rfl⟩, e.vy₁, e.vy₀]
  ring

/-! A symmetric acceleration pulse. Its integrated velocity has mean equal
to the average of its endpoint values. -/

def prim (f : ℝ → ℝ) (t : ℝ) := ∫ z in (0)..t, f z

lemma prim_zero (f : ℝ → ℝ) : prim f 0 = 0 := by simp [prim]

lemma prim_step {f : ℝ → ℝ} (hf : Continuous f) (u t : ℝ) :
    prim f t - prim f u = ∫ z in u..t, f z := by
  unfold prim
  rw [← integral_add_adjacent_intervals (hf.intervalIntegrable 0 u) (hf.intervalIntegrable u t)]
  ring

lemma prim_cont {f : ℝ → ℝ} (hf : Continuous f) : Continuous (prim f) :=
  continuous_iff_continuousAt.mpr fun t =>
    (integral_hasDerivAt_right (hf.intervalIntegrable 0 t)
      hf.stronglyMeasurable.stronglyMeasurableAtFilter hf.continuousAt).continuousAt

structure Pulse (D A J T : ℝ) (a : ℝ → ℝ) : Prop where
  change : Jerk1D.Changes D A J T a
  cont : Continuous a
  symm : ∀ t, a (T - t) = a t
  pos : ∀ t ∈ Ioo 0 T, 0 < a t

variable {D : ℝ} {a : ℝ → ℝ}

theorem optimal_pulse (hd : 0 ≤ D) (ha : 0 < A) (hj : 0 < J) :
    Pulse D A J (Jerk1D.tStar D A J) (Position1D.profile A J (Jerk1D.tStar D A J)) := by
  refine ⟨Position1D.moves_profile hd ha hj, Position1D.profile_continuous .., ?_, ?_⟩
  · intro t
    simp only [Position1D.profile, sub_sub_cancel, min_comm]
  · intro t ht
    exact lt_min ha (lt_min (mul_pos hj ht.1) (mul_pos hj (sub_pos.mpr ht.2)))

namespace Pulse
variable (h : Pulse D A J T a)
include h

lemma area : prim a T = D := h.change.2.2.2.2.2

lemma reflect (t : ℝ) : prim a (T - t) = D - prim a t := by
  have e : prim a T - prim a (T - t) = prim a t := by
    rw [prim_step h.cont]
    have k := integral_comp_sub_left (a := 0) (b := t) a T
    simp only [sub_zero, h.symm] at k
    exact k.symm
  linarith [h.area]

lemma moment : prim (prim a) T = T * D / 2 := by
  have hc := prim_cont h.cont
  have k := integral_comp_sub_left (a := 0) (b := T) (prim a) T
  simp only [sub_zero, sub_self, h.reflect] at k
  rw [integral_sub intervalIntegrable_const (hc.intervalIntegrable 0 T),
    intervalIntegral.integral_const, smul_eq_mul, sub_zero] at k
  change (∫ z in (0)..T, prim a z) = _
  linarith

lemma positive {t : ℝ} (ht : t ∈ Ioc 0 T) : 0 < prim a t := by
  refine intervalIntegral.integral_pos ht.1 h.cont.continuousOn ?_ ?_
  · intro z hz
    rcases (hz.2.trans ht.2).eq_or_lt with e | e
    · rw [e, h.change.2.2.1]
    exact (h.pos z ⟨hz.1, e⟩).le
  · exact ⟨t/2, ⟨by linarith [ht.1], by linarith [ht.1]⟩,
      h.pos _ ⟨by linarith [ht.1], by linarith [ht.1, ht.2]⟩⟩

lemma bounds {t : ℝ} (ht : t ∈ Icc 0 T) : 0 ≤ prim a t ∧ prim a t ≤ D := by
  have nn {z : ℝ} (hz : z ∈ Icc 0 T) : 0 ≤ prim a z := by
    rcases hz.1.eq_or_lt with e | e
    · rw [← e, prim_zero]
    exact (h.positive ⟨e, hz.2⟩).le
  have k := nn (z := T - t) ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩
  rw [h.reflect] at k
  exact ⟨nn ht, by linarith⟩

lemma mono : MonotoneOn (prim a) (Icc 0 T) := by
  intro u hu t ht hut
  rw [← sub_nonneg, prim_step h.cont]
  apply integral_nonneg hut
  intro z hz
  rcases (hu.1.trans hz.1).eq_or_lt with e | e
  · rw [← e, h.change.2.1]
  rcases (hz.2.trans ht.2).eq_or_lt with f | f
  · rw [f, h.change.2.2.1]
  exact (h.pos z ⟨e, f⟩).le

lemma second_pos {t : ℝ} (ht : t ∈ Ioc 0 T) : 0 < prim (prim a) t :=
  intervalIntegral.integral_pos ht.1 (prim_cont h.cont).continuousOn
    (fun _ hz => (h.positive ⟨hz.1, hz.2.trans ht.2⟩).le)
    ⟨t, ⟨ht.1.le, le_rfl⟩, h.positive ht⟩

end Pulse

/-- Apply a scalar pulse along one component of a fixed direction. -/
def ramp (x v k : ℝ) (a : ℝ → ℝ) : Axis where
  x t := x + v * t + k * prim (prim a) t
  v t := v + k * prim a t
  a t := k * a t

lemma ramp_kin (h : Pulse D A J T a) (x v k : ℝ) : Kinematics T (ramp x v k a) := by
  have hc := prim_cont h.cont
  refine ⟨(continuous_const.mul h.cont).continuousOn,
    (continuous_const.add (continuous_const.mul hc)).continuousOn, ?_, ?_, ?_, ?_⟩
  · intro u _ t _
    simp only [ramp]
    rw [integral_add intervalIntegrable_const ((hc.intervalIntegrable u t).const_mul k),
      intervalIntegral.integral_const, smul_eq_mul, intervalIntegral.integral_const_mul,
      ← prim_step hc]
    ring
  · intro u _ t _
    simp only [ramp]
    rw [intervalIntegral.integral_const_mul, ← prim_step h.cont]
    ring
  · simp [ramp, h.change.2.1]
  · simp [ramp, h.change.2.2.1]

def sweep (c s V T : ℝ) (a : ℝ → ℝ) : Path where
  x := ramp (-(V*T/2)*c) (V*c) 0 a
  y := ramp (V*T/2*s) (-(V*s)) 1 a

lemma sweep_trip (h : Pulse (2 * (V*s)) A J T a) :
    Trip c s V (V*T/2) (V*T/2) T (sweep c s V T a) := by
  constructor <;> simp [sweep, ramp, prim_zero, h.area, h.moment] <;> ring

lemma sweep_box (hs : 0 < s) (hv : 0 < V) (h : Pulse (2 * (V*s)) A J T a)
    {t : ℝ} (ht : t ∈ Icc 0 T) :
    0 < (sweep c s V T a).y.x t ∧ (sweep c s V T a).y.x t ≤ V*T/2*s := by
  let q := (sweep c s V T a).y
  have k : Kinematics T q := ramp_kin h ..
  have h0 : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, h.change.1⟩
  have hT : T ∈ Icc 0 T := ⟨h.change.1, le_rfl⟩
  have e : q.x T = V*T/2*s := (sweep_trip (c := c) h).y₁
  have e0 : q.x 0 = V*T/2*s := (sweep_trip (c := c) h).y₀
  have hm : MonotoneOn q.v (Icc 0 T) := by
    intro u hu v hv' huv
    simpa [q, sweep, ramp] using h.mono hu hv' huv
  have hmin {u : ℝ} (hu : u ∈ Icc 0 T) (f : T / 2 ≤ u) : 0 < q.x u := by
    have hTp : 0 < T := by
      rcases h.change.1.eq_or_lt with z | z
      · have w := h.area
        rw [← z, prim_zero] at w
        nlinarith [mul_pos hv hs]
      exact z
    have k' := h.second_pos (t := T/2) ⟨by linarith, by linarith⟩
    have mid : 0 < q.x (T/2) := by
      simp only [q, sweep, ramp]
      linarith
    have hh : T/2 ∈ Icc 0 T := ⟨by linarith, by linarith⟩
    have hm0 : q.v (T/2) = 0 := by
      have w := h.reflect (T/2)
      rw [show T - T/2 = T/2 by ring] at w
      simp only [q, sweep, ramp]
      linarith
    refine mid.trans_le (sub_nonneg.mp ?_)
    rw [k.dx _ hh _ hu]
    exact integral_nonneg f fun z hz => hm0 ▸ hm hh ⟨hh.1.trans hz.1, hz.2.trans hu.2⟩ hz.1
  change 0 < q.x t ∧ q.x t ≤ _
  constructor
  · rcases le_total (T/2) t with ht' | ht'
    · exact hmin ht ht'
    rcases ht.1.eq_or_lt with z | z
    · rw [← z, e0]
      have hTp : 0 < T := by
        by_contra! f
        have w := h.area
        rw [le_antisymm f h.change.1, prim_zero] at w
        nlinarith [mul_pos hv hs]
      positivity
    simp only [q, sweep, ramp]
    linarith [h.second_pos ⟨z, ht.2⟩, mul_le_mul_of_nonneg_left ht' (mul_pos hv hs).le]
  · rcases le_total 0 (q.v t) with f | f
    · rw [← e, ← sub_nonneg, k.dx _ ht _ hT]
      exact integral_nonneg ht.2 fun z hz => f.trans (hm ht ⟨ht.1.trans hz.1, hz.2⟩ hz.1)
    · rw [← e0, ← sub_nonneg, k.dx _ ht _ h0, integral_symm, ← intervalIntegral.integral_neg]
      exact integral_nonneg ht.1 fun z hz =>
        neg_nonneg.mpr ((hm ⟨hz.1, hz.2.trans ht.2⟩ ht hz.2).trans f)

theorem sweep_safe (g : Angle c s) (hv : 0 < V) (h : Pulse (2 * (V*s)) A J T a) :
    Safe V A J T (sweep c s V T a) := by
  refine ⟨h.change.1, ramp_kin h .., ramp_kin h .., ?_, ?_, ?_,
    fun t ht => Or.inr (sweep_box g.hs hv h (c := c) ht).1.ne'⟩
  · intro t ht
    obtain ⟨lo, hi⟩ := h.bounds ht
    simp only [sweep, ramp, zero_mul, one_mul, add_zero]
    have b : (-(V*s) + prim a t) ^ 2 ≤ (V*s) ^ 2 := by
      nlinarith [mul_nonneg lo (sub_nonneg.mpr hi)]
    linarith [congrArg (fun x => V^2 * x) g.unit]
  · intro t ht
    simpa [sweep, ramp] using sq_le_sq' (abs_le.mp (h.change.2.2.2.1 t ht)).1
      (abs_le.mp (h.change.2.2.2.1 t ht)).2
  · intro u hu t ht
    obtain ⟨lo, hi⟩ := abs_le.mp (h.change.2.2.2.2.1 u hu t ht)
    simpa [sweep, ramp] using sq_le_sq' lo hi

theorem sweep_disk (g : Angle c s) (hv : 0 < V) (h : Pulse (2 * (V*s)) A J T a)
    (hr : V*T/2 ≤ r) : Disk c s (V*T/2) (V*T/2) r T (sweep c s V T a) := by
  intro t ht
  left
  obtain ⟨lo, hi⟩ := sweep_box (c := c) g.hs hv h ht
  have by' := sq_le_sq' (by linarith : -(V*T/2*s) ≤ (sweep c s V T a).y.x t) hi
  have bx : (sweep c s V T a).x.x t ^ 2 ≤ (V*T/2*c) ^ 2 := by
    simp only [sweep, ramp, zero_mul, add_zero]
    apply sq_le_sq' <;> linarith [mul_le_mul_of_nonneg_left ht.2 (mul_pos hv g.hc).le,
      mul_nonneg (mul_pos hv g.hc).le ht.1]
  have hT := h.change.1
  linarith [congrArg (fun x => (V*T/2)^2 * x) g.unit,
    pow_le_pow_left₀ (by positivity) hr 2]

lemma sweep_cross (g : Angle c s) (hv : 0 < V) (h : Pulse (2 * (V*s)) A J T a)
    (hω : 0 ≤ ω) (fit : A ≤ ω * (V*c)) : CrossBound ω T (sweep c s V T a) := by
  intro t ht
  have hc := mul_pos hv g.hc
  simp only [sweep, ramp, zero_mul, one_mul, mul_zero, add_zero, sub_zero,
    abs_mul, abs_of_pos hc]
  linarith [mul_le_mul_of_nonneg_left ((h.change.2.2.2.1 t ht).trans fit) hc.le,
    mul_nonneg hω (sq_nonneg (-(V*s) + prim a t))]

/-- Exact, including jerk, on matched equal legs. -/
theorem disk_isLeast (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hr : leg s V A J ≤ r) :
    let l := leg s V A J
    IsLeast (times c s V A J l l (Disk c s l l r)) (duration s V A J) := by
  have h := optimal_pulse (show 0 ≤ 2 * (V*s) by have := g.hs; positivity) ha hj
  exact ⟨⟨_, sweep_safe g hv h, sweep_trip h, sweep_disk g hv h hr⟩,
    fun _ ⟨_, k, e, _⟩ => transverse_bound g.hs hv ha hj k e⟩

/-- Equality forces the entire acceleration budget in the transverse direction:
on the ramps the jerk ball is tight, on the plateau the acceleration ball is. -/
theorem equality_accel (hs : 0 < s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (eq : T = duration s V A J)
    {t : ℝ} (ht : t ∈ Icc 0 T) :
    p.x.a t = 0 ∧ p.y.a t = Position1D.profile A J T t := by
  have h0 : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, h.time⟩
  have hT : T ∈ Icc 0 T := ⟨h.time, le_rfl⟩
  have hp : 0 < T := by
    rcases h.time.eq_or_lt with z | z
    · have k := e.vy₁
      rw [← z, e.vy₀] at k
      nlinarith [mul_pos hv hs]
    exact z
  have env (u : ℝ) (hu : u ∈ Icc 0 T) :
      p.x.a u ^ 2 + p.y.a u ^ 2 ≤ Position1D.profile A J T u ^ 2 := by
    have k := h.jerk 0 h0 u hu
    have f := h.jerk u hu T hT
    rw [h.kx.start, h.ky.start, sub_zero, sub_zero, sub_zero, abs_of_nonneg hu.1] at k
    rw [h.kx.finish, h.ky.finish, zero_sub, zero_sub, neg_sq, neg_sq,
      abs_of_nonneg (sub_nonneg.mpr hu.2)] at f
    unfold Position1D.profile
    rcases min_choice A (min (J*u) (J*(T-u))) with z | z
    · rw [z]; exact h.accel u hu
    rw [z]
    rcases min_choice (J*u) (J*(T-u)) with w | w
    · rw [w]; exact k
    · rw [w]; exact f
  have le (u : ℝ) (hu : u ∈ Icc 0 T) : p.y.a u ≤ Position1D.profile A J T u :=
    (le_abs_self _).trans (component (le_min ha.le (le_min (mul_nonneg hj.le hu.1)
      (mul_nonneg hj.le (sub_nonneg.mpr hu.2)))) (env u hu))
  have y := le t ht
  rcases y.eq_or_lt with z | z
  · refine ⟨?_, z⟩
    have b := env t ht
    rw [z] at b
    nlinarith
  have lt := integral_lt_integral_of_continuousOn_of_le_of_exists_lt hp h.ky.ca
    (Position1D.profile_continuous A J T).continuousOn
    (fun u hu => le u ⟨hu.1.le, hu.2⟩) ⟨t, ht, z⟩
  have pulse : Pulse (2*(V*s)) A J T (Position1D.profile A J T) := by
    rw [eq]; exact optimal_pulse (by positivity) ha hj
  rw [← h.ky.dv _ h0 _ hT, e.vy₁, e.vy₀, pulse.change.2.2.2.2.2] at lt
  linarith

/-- In particular no minimizer on the matched families stops, even past 120°. -/
theorem equality_forward (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (eq : T = duration s V A J)
    {t : ℝ} (ht : t ∈ Icc 0 T) : p.x.v t = V*c ∧ 0 < p.x.v t := by
  have k := h.kx.dv 0 ⟨le_rfl, h.time⟩ t ht
  have z : (∫ u in (0)..t, p.x.a u) = ∫ _ in (0)..t, (0 : ℝ) := by
    refine integral_congr fun u hu => ?_
    rw [uIcc_of_le ht.1] at hu
    exact (equality_accel g.hs hv ha hj h e eq ⟨hu.1, hu.2.trans ht.2⟩).1
  rw [z, e.vx₀] at k
  simp only [intervalIntegral.integral_zero, sub_eq_zero] at k
  exact ⟨k, k.symm ▸ mul_pos hv g.hc⟩

end Trajectories.BlendAstra
