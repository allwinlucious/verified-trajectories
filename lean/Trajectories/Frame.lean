/-
The same request seen from a frame that accelerates along: with the constant acceleration `c` taken off, the
accelerations and their limits are less by `c`, the speed at the time `t` by `c * t` and the way by `c * T ^ 2 / 2`.
Nothing changes but the limits of the speed, and a motion so short that its acceleration cannot come back to zero
does not need them.

- `Free`: a motion without a limit of the speed. `Free.frame`, `free_frame_iff`: it is one in the frame too, and
  the other way round; `greatest_frame`: so the greatest way there is the greatest way less `c * T ^ 2 / 2`.
- `Free.speed`: if `j * T < |a0| + |af|`, the speed stays between those at the ends. `motion_iff_frame`: so such a
  motion within all the limits is one of the frame without a limit of the speed.
- `contact_frame`, `far_frame`: the closed form of the furthest motion is the same in every frame: the ramps `p - a`
  and `z + f` and both holds are equal, the levels differ by `c`.
- `cruise_late`, `reach_brief`: a cruise needs `|a| + |f|`, so before that the two forms are equal, and
  `brief_iff` tells from the form in the frame whether there is a motion of the time `T`.
- `far_centre`: with `c` in the middle of both accelerations, the way with nothing in it that is longer than the motion.

From `contact_frame` on the jerk limit is `1`, as in `DirectionalFixed`.
-/
import Trajectories.OneIdea
import Trajectories.Openings

namespace Trajectories.Frame

open MeasureTheory intervalIntegral Set
open Recovery (Bounds Motion Jerk)
open PositionJerkState1D (vel)
open PositionJerk1D (velocity continuousOn_of_jerk continuousOn_velocity)

noncomputable section

/-! ### Motions -/

/-- A motion with limits of the acceleration and the jerk, and none of the speed. -/
structure Free (lo hi j D v0 a0 vf af T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  acc_end : a T = af
  jerk : Jerk j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc lo hi
  vel_end : vel v0 a T = vf
  displacement : (∫ t in (0)..T, vel v0 a t) = D

variable {lo hi j D v0 a0 vf af T W : ℝ} {a : ℝ → ℝ}

/-- A motion within the limits is one whose speed keeps its limits too. -/
theorem motion_iff_free {L : Bounds} : Motion L D v0 a0 vf af T a ↔
    Free L.aMin L.aMax L.j D v0 a0 vf af T a ∧ ∀ t ∈ Icc 0 T, vel v0 a t ∈ Icc L.vMin L.vMax :=
  ⟨fun m => ⟨⟨m.time_nonneg, m.acc_start, m.acc_end, m.jerk, m.acc_bound, m.vel_end, m.displacement⟩, m.vel_bound⟩,
    fun ⟨m, h⟩ => ⟨m.time_nonneg, m.acc_start, m.acc_end, m.jerk, m.acc_bound, h, m.vel_end, m.displacement⟩⟩

private lemma integrable (hj : 0 ≤ j) (h : Jerk j T a) {r s : ℝ} (h0 : 0 ≤ r) (rs : r ≤ s) (sT : s ≤ T) :
    IntervalIntegrable a volume r s :=
  ((continuousOn_of_jerk hj h).mono (by rw [uIcc_of_le rs]; exact Icc_subset_Icc h0 sT)).intervalIntegrable

/-- The speed in the frame. -/
theorem vel_frame (hj : 0 ≤ j) (h : Jerk j T a) (c : ℝ) {t : ℝ} (ht : t ∈ Icc 0 T) :
    vel v0 (fun s => a s - c) t = vel v0 a t - c * t := by
  simp only [vel, velocity]
  rw [integral_sub (integrable hj h le_rfl ht.1 ht.2) (by simp)]
  simp; ring

/-- **The request seen from the frame** has the same motions, each less the constant acceleration `c`. -/
theorem Free.frame (m : Free lo hi j D v0 a0 vf af T a) (hj : 0 ≤ j) (c : ℝ) :
    Free (lo - c) (hi - c) j (D - c * T ^ 2 / 2) v0 (a0 - c) (vf - c * T) (af - c) T (fun t => a t - c) where
  time_nonneg := m.time_nonneg
  acc_start := by rw [m.acc_start]
  acc_end := by rw [m.acc_end]
  jerk s hs t ht := by rw [sub_sub_sub_cancel_right]; exact m.jerk s hs t ht
  acc_bound t ht := ⟨by linarith [(m.acc_bound t ht).1], by linarith [(m.acc_bound t ht).2]⟩
  vel_end := by rw [vel_frame hj m.jerk c ⟨m.time_nonneg, le_rfl⟩, m.vel_end]
  displacement := by
    have hc : ContinuousOn (vel v0 a) (uIcc 0 T) := by
      rw [uIcc_of_le m.time_nonneg]
      exact continuousOn_const.add (continuousOn_velocity (continuousOn_of_jerk hj m.jerk) m.time_nonneg)
    rw [integral_congr (g := fun t => vel v0 a t - c * t) fun t ht =>
      vel_frame hj m.jerk c (uIcc_of_le m.time_nonneg ▸ ht),
      integral_sub hc.intervalIntegrable ((by fun_prop : Continuous fun t : ℝ => c * t).intervalIntegrable _ _),
      m.displacement, intervalIntegral.integral_const_mul, integral_id]
    ring

/-- The other way round as well. -/
theorem free_frame_iff (hj : 0 ≤ j) (c : ℝ) : Free lo hi j D v0 a0 vf af T a ↔
    Free (lo - c) (hi - c) j (D - c * T ^ 2 / 2) v0 (a0 - c) (vf - c * T) (af - c) T (fun t => a t - c) := by
  refine ⟨fun m => m.frame hj c, fun m => ?_⟩
  have k := m.frame hj (-c)
  simpa [sub_eq_add_neg, neg_div] using k

/-- **The greatest way in the frame is the greatest way** less that of the frame itself. -/
theorem greatest_frame (hj : 0 ≤ j) (c : ℝ) :
    IsGreatest {D | ∃ a, Free lo hi j D v0 a0 vf af T a} W ↔
      IsGreatest {D | ∃ a, Free (lo - c) (hi - c) j D v0 (a0 - c) (vf - c * T) (af - c) T a} (W - c * T ^ 2 / 2) := by
  have back {E : ℝ} {b : ℝ → ℝ} (m : Free (lo - c) (hi - c) j E v0 (a0 - c) (vf - c * T) (af - c) T b) :
      Free lo hi j (E + c * T ^ 2 / 2) v0 a0 vf af T (fun t => b t + c) := by
    have k := m.frame hj (-c)
    simpa [sub_eq_add_neg, neg_div] using k
  constructor
  · rintro ⟨⟨a, m⟩, h⟩
    exact ⟨⟨_, m.frame hj c⟩, fun E ⟨b, n⟩ => by linarith [h ⟨_, back n⟩]⟩
  · rintro ⟨⟨b, m⟩, h⟩
    refine ⟨⟨_, by simpa using back m⟩, fun E ⟨a, n⟩ => by linarith [h ⟨_, n.frame hj c⟩]⟩

/-- **The speed of a short motion:** if the acceleration has no time to come back to zero, it keeps its sign, and the
speed stays between those at the ends. -/
theorem Free.speed (m : Free lo hi j D v0 a0 vf af T a) (hj : 0 ≤ j) (short : j * T < |a0| + |af|) :
    ∀ t ∈ Icc 0 T, vel v0 a t ∈ uIcc v0 vf := by
  have h0 := m.time_nonneg
  have near : ∀ t ∈ Icc 0 T, |a t - a0| ≤ j * t ∧ |af - a t| ≤ j * (T - t) := fun t ht => by
    have h1 := m.jerk 0 ⟨le_rfl, h0⟩ t ht
    have h2 := m.jerk t ht T ⟨h0, le_rfl⟩
    rw [m.acc_start, sub_zero, abs_of_nonneg ht.1] at h1
    rw [m.acc_end, abs_of_nonneg (sub_nonneg.2 ht.2)] at h2
    exact ⟨h1, h2⟩
  have parts : ∀ t ∈ Icc 0 T, vel v0 a t = v0 + (∫ s in (0)..t, a s) ∧ vf = vel v0 a t + ∫ s in t..T, a s :=
    fun t ht => by
      have := integral_add_adjacent_intervals (integrable hj m.jerk le_rfl ht.1 ht.2)
        (integrable hj m.jerk ht.1 ht.2 le_rfl)
      have e := m.vel_end
      simp only [vel, velocity] at e ⊢
      exact ⟨trivial, by linarith⟩
  have whole := (near T ⟨h0, le_rfl⟩).1
  rw [m.acc_end] at whole
  intro t ht
  obtain ⟨p1, p2⟩ := parts t ht
  rcases le_total 0 a0 with s0 | s0 <;> rcases le_total 0 af with sf | sf
  · have pos : ∀ s ∈ Icc 0 T, 0 ≤ a s := fun s hs => by
      obtain ⟨n1, n2⟩ := near s hs
      rw [abs_of_nonneg s0, abs_of_nonneg sf] at short
      by_contra! n
      nlinarith [(abs_le.1 n1).1, (abs_le.1 n2).2]
    have i1 := integral_nonneg (μ := volume) ht.1 fun s hs => pos s ⟨hs.1, hs.2.trans ht.2⟩
    have i2 := integral_nonneg (μ := volume) ht.2 fun s hs => pos s ⟨ht.1.trans hs.1, hs.2⟩
    rw [mem_uIcc]; left; constructor <;> linarith
  · rw [abs_of_nonneg s0, abs_of_nonpos sf] at short
    linarith [(abs_le.1 whole).1]
  · rw [abs_of_nonpos s0, abs_of_nonneg sf] at short
    linarith [(abs_le.1 whole).2]
  · have neg : ∀ s ∈ Icc 0 T, a s ≤ 0 := fun s hs => by
      obtain ⟨n1, n2⟩ := near s hs
      rw [abs_of_nonpos s0, abs_of_nonpos sf] at short
      by_contra! n
      nlinarith [(abs_le.1 n1).2, (abs_le.1 n2).1]
    have i1 := integral_nonneg (μ := volume) (f := fun s => -a s) ht.1 fun s hs =>
      neg_nonneg.2 (neg s ⟨hs.1, hs.2.trans ht.2⟩)
    have i2 := integral_nonneg (μ := volume) (f := fun s => -a s) ht.2 fun s hs =>
      neg_nonneg.2 (neg s ⟨ht.1.trans hs.1, hs.2⟩)
    rw [intervalIntegral.integral_neg] at i1 i2
    rw [mem_uIcc]; right; constructor <;> linarith

/-- **A short motion needs no limit of the speed:** between states whose speeds keep it, the motions within all the
limits are those of the frame. -/
theorem motion_iff_frame {L : Bounds} (hj : 0 ≤ L.j) (h0 : v0 ∈ Icc L.vMin L.vMax) (hf : vf ∈ Icc L.vMin L.vMax)
    (short : L.j * T < |a0| + |af|) (c : ℝ) : Motion L D v0 a0 vf af T a ↔
      Free (L.aMin - c) (L.aMax - c) L.j (D - c * T ^ 2 / 2) v0 (a0 - c) (vf - c * T) (af - c) T (fun t => a t - c) := by
  rw [← free_frame_iff hj c, motion_iff_free]
  exact and_iff_left_of_imp fun m t ht => uIcc_subset_Icc h0 hf (m.speed hj short t ht)

end
end Trajectories.Frame

namespace Trajectories.Frame

open Set
open PositionJerkGeneral1D (base offset gain area)
open FixedDuration (Contact excess)
open Directional (free Joins Fits Phases Safe UnitMotion contact reach reachBack joins_iff motion_iff)

noncomputable section

variable {D v a w f lo V P N T S e p z h k c : ℝ}

/-! ### The closed form -/

/-- **The phases in the frame:** the same ramps and holds, and both levels less `c`. -/
theorem contact_frame (a P N S e c : ℝ) : free (a - c) (P - c) (N + c) S (e - c * S) =
    ⟨(free a P N S e).p - c, (free a P N S e).z + c, (free a P N S e).h, (free a P N S e).k, (free a P N S e).c⟩ := by
  have s1 : P - c + (N + c) = P + N := by ring
  have r1 : (P - c) * S - (e - c * S) = P * S - e := by ring
  have r2 : (N + c) * S + (e - c * S) = N * S + e := by ring
  have c1 : (S ^ 2 / 4 - (N + c) * S ≤ e - c * S ∧ e - c * S ≤ (P - c) * S - S ^ 2 / 4) ↔
      (S ^ 2 / 4 - N * S ≤ e ∧ e ≤ P * S - S ^ 2 / 4) := by
    constructor <;> rintro ⟨x, y⟩ <;> constructor <;> linarith
  have c2 : ((P + N) ^ 2 - (N + c) * S ≤ e - c * S ∧ e - c * S ≤ (P - c) * S - (P + N) ^ 2) ↔
      ((P + N) ^ 2 - N * S ≤ e ∧ e ≤ P * S - (P + N) ^ 2) := by
    constructor <;> rintro ⟨x, y⟩ <;> constructor <;> linarith
  have c3 : ((P - c - (N + c)) * S / 2 ≤ e - c * S) ↔ ((P - N) * S / 2 ≤ e) := by
    constructor <;> intro x <;> linarith
  by_cases s0 : S = 0
  · simp only [free, s0, ite_true, Contact.mk.injEq]
    exact ⟨trivial, by ring, trivial, trivial, trivial⟩
  have q : (e - c * S) / S = e / S - c := by field_simp
  simp only [free, ite_eq_right s0, s1, r1, r2, c1, c2, c3, q]
  split_ifs <;> simp only [Contact.mk.injEq] <;> refine ⟨?_, ?_, ?_, ?_, ?_⟩ <;> first | trivial | ring

private lemma excess_frame (v a w f T c : ℝ) :
    excess v (a - c) (w - c * T) (f - c) = excess v a w f - c * (T + a - f) := by
  unfold excess base; ring

private lemma span_frame (a f T c : ℝ) : T + (a - c) - (f - c) = T + a - f := by ring

/-- The states can be joined in the frame if and only if they can. -/
theorem joins_frame (v a w f P N T c : ℝ) :
    Joins v (a - c) (w - c * T) (f - c) (P - c) (N + c) T ↔ Joins v a w f P N T := by
  simp only [Joins, excess_frame, span_frame, contact_frame]
  constructor
  · rintro ⟨x1, x2, x3, x4, x5, x6⟩
    exact ⟨x1, fun s => by have := x2 s; rw [s] at this; linarith, by linarith, by linarith, by linarith, by linarith⟩
  · rintro ⟨x1, x2, x3, x4, x5, x6⟩
    exact ⟨x1, fun s => by rw [s, x2 s]; ring, by linarith, by linarith, by linarith, by linarith⟩

/-- The way of the furthest motion in the time `T` without a limit of the speed. -/
def far (v a w f P N T : ℝ) : ℝ :=
  let q := free a P N (T + a - f) (excess v a w f)
  area v a w f q.p q.z q.h q.k 0

/-- The way of phases that join the speeds, in the frame. -/
theorem area_frame (time : T = 2 * (p + z) + h + k + f - a) (eq : base v a + gain p h = base w f + gain z k) (c : ℝ) :
    area v a w f p z h k 0 = area v (a - c) (w - c * T) (f - c) (p - c) (z + c) h k 0 + c * T ^ 2 / 2 := by
  have hw : w = v - a ^ 2 / 2 + (p ^ 2 + p * h) - (z ^ 2 + z * k) + f ^ 2 / 2 := by
    unfold base gain at eq; linarith
  subst time hw
  unfold area offset base gain
  ring

/-- **The furthest motion in the frame is the furthest motion.** -/
theorem far_frame (hP : 0 < P) (hN : 0 < N) (ha : -N ≤ a ∧ a ≤ P) (hT : Joins v a w f P N T) (c : ℝ) :
    far v a w f P N T = far v (a - c) (w - c * T) (f - c) (P - c) (N + c) T + c * T ^ 2 / 2 := by
  obtain ⟨⟨-, -, -, -, -, -, -, -, -, -, -, time⟩, eq⟩ := hT.phases hP hN ha
  simp only [far, excess_frame, span_frame, contact_frame]
  exact area_frame (by linarith) eq c

/-- **A cruise needs the time of both accelerations:** as long as it takes to bring them to zero, and itself. -/
theorem cruise_late (x : Phases a f P N T p z h k c) (hp : 0 ≤ p) (hz : 0 ≤ z) : |a| + |f| + c ≤ T := by
  obtain ⟨ap, fz, -, -, -, h0, k0, -, -, -, -, time⟩ := x
  rcases abs_cases a with ⟨x1, -⟩ | ⟨x1, -⟩ <;> rcases abs_cases f with ⟨x2, -⟩ | ⟨x2, -⟩ <;> rw [x1, x2] <;> linarith

private lemma free_c (a P N S e : ℝ) : (free a P N S e).c = 0 := by
  unfold free; split_ifs <;> rfl

/-- **The two forms are equal:** in less than that time the limit of the speed says nothing. -/
theorem contact_brief (hP : 0 < P) (hN : 0 < N) (ha : -N ≤ a ∧ a ≤ P) (hT : Joins v a w f P N T)
    (short : T < |a| + |f|) (V : ℝ) : contact v a w f V P N T = free a P N (T + a - f) (excess v a w f) := by
  have x := (hT.phases hP hN ha).1
  unfold contact
  dsimp only
  rw [ite_eq_right]
  rintro ⟨p0, z0, -⟩
  linarith [cruise_late x p0.le z0.le]

theorem reach_brief (hP : 0 < P) (hN : 0 < N) (ha : -N ≤ a ∧ a ≤ P) (hT : Joins v a w f P N T)
    (short : T < |a| + |f|) (V c : ℝ) :
    reach v a w f V P N T = far v (a - c) (w - c * T) (f - c) (P - c) (N + c) T + c * T ^ 2 / 2 := by
  rw [← far_frame hP hN ha hT c]
  simp only [reach, far, contact_brief hP hN ha hT short V, free_c]

/-- **What the search asks of a short time:** there is a motion exactly if the states can be joined in the frame and the
way there is between those of its two furthest motions. -/
theorem brief_iff (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (short : T < |a| + |f|) (c : ℝ) :
    (∃ g, UnitMotion D v a w f lo V P N T g) ↔
      Joins v (a - c) (w - c * T) (f - c) (P - c) (N + c) T ∧
        -far (-v) (-(a - c)) (-(w - c * T)) (-(f - c)) (N + c) (P - c) T ≤ D - c * T ^ 2 / 2 ∧
        D - c * T ^ 2 / 2 ≤ far v (a - c) (w - c * T) (f - c) (P - c) (N + c) T := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  rw [motion_iff hP hN hv hw, joins_frame]
  refine and_congr_right fun hT => ?_
  have other : Joins (-v) (-a) (-w) (-f) N P T :=
    (joins_iff hN hP ⟨by linarith, by linarith⟩ ⟨by linarith, by linarith⟩).mpr
      (Directional.domain_neg ((joins_iff hP hN ha hf).mp hT) hv hw)
  have r1 := reach_brief hP hN ha hT short V c
  have r2 := reach_brief hN hP ⟨by linarith, by linarith⟩ other (by rwa [abs_neg, abs_neg]) (-lo) (-c)
  rw [show -a - -c = -(a - c) by ring, show -w - -c * T = -(w - c * T) by ring, show -f - -c = -(f - c) by ring,
    show N - -c = N + c by ring, show P + -c = P - c by ring] at r2
  unfold reachBack
  constructor <;> rintro ⟨x, y⟩ <;> constructor <;> linarith

/-- **With `c` in the middle** the accelerations at the ends are `-q` and `q`, and besides the two ramps with their
holds only `(v + w) * q - 2 * q ^ 3 / 3` is left, which is no larger than they are. -/
theorem far_centre (v w q P N T : ℝ) : far v (-q) w q P N T =
    let x := free (-q) P N (T - 2 * q) (w - v)
    let m := v - q ^ 2 / 2 + gain x.p x.h
    ((m + (v - q ^ 2 / 2)) * (2 * x.p + x.h) + (m + (w - q ^ 2 / 2)) * (2 * x.z + x.k)) / 2 +
      (v + w) * q - 2 * q ^ 3 / 3 := by
  have s : T + -q - q = T - 2 * q := by ring
  have e : excess v (-q) w q = w - v := by unfold excess base; ring
  simp only [far, s, e]
  unfold area offset base
  ring

end
end Trajectories.Frame
