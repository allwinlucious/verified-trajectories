import Trajectories.Position1D

/-!
# Time-optimal rest-to-rest position control with bounded jerk

The rising S-curve bounds the velocity of any admissible motion with the same peak.
Applying the bound from both ends limits the distance at a given duration (`PositionJerkState1D.Motion.peak_at`,
for any end speeds). Below it, for any limits: a motion mirrored, scaled, mixed and joined with the next one.
-/

namespace Trajectories.PositionJerk1D

open MeasureTheory

noncomputable def velocity (a : ℝ → ℝ) (t : ℝ) : ℝ := ∫ s in (0)..t, a s

end Trajectories.PositionJerk1D

namespace Trajectories.PositionJerkState1D

open PositionJerk1D

noncomputable def vel (v0 : ℝ) (a : ℝ → ℝ) (t : ℝ) : ℝ := v0 + velocity a t

end Trajectories.PositionJerkState1D

namespace Trajectories.Recovery

open MeasureTheory Set PositionJerkState1D

structure Bounds where
  vMin : ℝ
  vMax : ℝ
  aMin : ℝ
  aMax : ℝ
  j : ℝ

abbrev Bounds.symmetric (V A J : ℝ) : Bounds := ⟨-V, V, -A, A, J⟩

/-- Limits per direction. Both ranges contain zero inside them. -/
structure Limits extends Bounds where
  vMin_neg : vMin < 0
  vMax_pos : 0 < vMax
  aMin_neg : aMin < 0
  aMax_pos : 0 < aMax
  j_pos : 0 < j

/-- Limits that are the same in both directions. -/
def Limits.symmetric (V A J : ℝ) (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) : Limits :=
  ⟨.symmetric V A J, neg_lt_zero.mpr hV, hV, neg_lt_zero.mpr hA, hA, hJ⟩

instance : Coe Limits Bounds := ⟨Limits.toBounds⟩

/-- The jerk limit on `[0, T]`. -/
def Jerk (j T : ℝ) (a : ℝ → ℝ) : Prop := ∀ s ∈ Icc 0 T, ∀ t ∈ Icc 0 T, |a t - a s| ≤ j * |t - s|

/-- A motion within the limits from `(v0, a0)` to `(vf, af)` over the signed distance `D`. -/
structure Motion (L : Bounds) (D v0 a0 vf af T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  acc_end : a T = af
  jerk : Jerk L.j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc L.aMin L.aMax
  vel_bound : ∀ t ∈ Icc 0 T, vel v0 a t ∈ Icc L.vMin L.vMax
  vel_end : vel v0 a T = vf
  displacement : (∫ t in (0)..T, vel v0 a t) = D

end Trajectories.Recovery

namespace Trajectories.PositionJerkState1D

open MeasureTheory Set

abbrev BoundaryMotion (D v0 a0 vf af V A J T : ℝ) :=
  Recovery.Motion (.symmetric V A J) D v0 a0 vf af T

variable {D v0 a0 vf af V A J T : ℝ} {a : ℝ → ℝ}

lemma BoundaryMotion.abs_acc (h : BoundaryMotion D v0 a0 vf af V A J T a) (t) (ht : t ∈ Icc 0 T) :
    |a t| ≤ A := abs_le.mpr (h.acc_bound t ht)

lemma BoundaryMotion.abs_vel (h : BoundaryMotion D v0 a0 vf af V A J T a) (t) (ht : t ∈ Icc 0 T) :
    |vel v0 a t| ≤ V := abs_le.mpr (h.vel_bound t ht)

lemma BoundaryMotion.of_abs (time : 0 ≤ T) (displacement : (∫ t in (0)..T, vel v0 a t) = D)
    (last : vel v0 a T = vf) (start : a 0 = a0) (stop : a T = af)
    (speed : ∀ t ∈ Icc 0 T, |vel v0 a t| ≤ V) (acc : ∀ t ∈ Icc 0 T, |a t| ≤ A)
    (jerk : Recovery.Jerk J T a) : BoundaryMotion D v0 a0 vf af V A J T a :=
  ⟨time, start, stop, jerk, fun t ht => abs_le.mp (acc t ht), fun t ht => abs_le.mp (speed t ht),
    last, displacement⟩

end Trajectories.PositionJerkState1D

namespace Trajectories.PositionJerk1D

open MeasureTheory intervalIntegral Set

open PositionJerkState1D (vel BoundaryMotion)

/-- `a` is the acceleration of a rest-to-rest motion over `[0, T]` covering `D` within the limits. -/
abbrev Moves (D V A J T : ℝ) := BoundaryMotion D 0 0 0 0 V A J T

/-- Fastest time to change velocity by `w` with zero acceleration at both ends. -/
noncomputable abbrev tr (aMax jMax w : ℝ) : ℝ := Jerk1D.tStar w aMax jMax

/-- Peak velocity for a move without a cruise. -/
noncomputable def vPeak (D aMax jMax : ℝ) : ℝ :=
  if D ≤ 2 * aMax ^ 3 / jMax ^ 2 then
    (D * Real.sqrt jMax / 2) ^ (2 / 3 : ℝ)
  else
    (-(aMax ^ 2 / jMax) + Real.sqrt ((aMax ^ 2 / jMax) ^ 2 + 4 * aMax * D)) / 2

/-- The rise time plus the distance divided by the speed limit if there is a cruise,
or twice the rise time to the peak otherwise. -/
noncomputable def tStar (D vMax aMax jMax : ℝ) : ℝ :=
  if vMax * tr aMax jMax vMax ≤ D then tr aMax jMax vMax + D / vMax
  else 2 * tr aMax jMax (vPeak D aMax jMax)

/-- The velocity of the fastest rise to `w`, held at `w` after the rise. -/
noncomputable def rise (aMax jMax w t : ℝ) : ℝ :=
  velocity (Position1D.profile aMax jMax (tr aMax jMax w)) (min t (tr aMax jMax w))

variable {D vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

private lemma Moves.of_rest (time : 0 ≤ T) (start : a 0 = 0) (stop : a T = 0)
    (acc : ∀ t ∈ Icc 0 T, |a t| ≤ aMax) (jerk : Recovery.Jerk jMax T a)
    (speed : ∀ t ∈ Icc 0 T, |velocity a t| ≤ vMax) (last : velocity a T = 0)
    (dist : (∫ t in (0)..T, velocity a t) = D) : Moves D vMax aMax jMax T a :=
  BoundaryMotion.of_abs time (by simpa only [vel, zero_add] using dist)
    (by simpa only [vel, zero_add] using last) start stop (by simpa only [vel, zero_add] using speed) acc jerk

private lemma Moves.last (h : Moves D vMax aMax jMax T a) : velocity a T = 0 := by
  simpa only [vel, zero_add] using h.vel_end

private lemma Moves.dist (h : Moves D vMax aMax jMax T a) : (∫ t in (0)..T, velocity a t) = D := by
  simpa only [vel, zero_add] using h.displacement

private lemma Moves.speed (h : Moves D vMax aMax jMax T a) (t) (ht : t ∈ Icc 0 T) :
    |velocity a t| ≤ vMax := by simpa only [vel, zero_add] using h.abs_vel t ht

private lemma profile_moves (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax) :
    Position1D.Moves M aMax jMax (tr aMax jMax M)
      (Position1D.profile aMax jMax (tr aMax jMax M)) :=
  Position1D.moves_profile hM ha hj

lemma continuousOn_velocity (hc : ContinuousOn a (Icc 0 T)) (hT : 0 ≤ T) :
    ContinuousOn (velocity a) (Icc 0 T) := by
  rw [← uIcc_of_le hT]
  exact continuousOn_primitive_interval' (integrableOn_segment hc le_rfl hT le_rfl)
    left_mem_uIcc

lemma velocity_reverse (hc : ContinuousOn a (Icc 0 T)) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity (fun s => -a (T - s)) t = velocity a (T - t) - velocity a T := by
  have ht' : 0 ≤ T - t := sub_nonneg.mpr ht.2
  have htT : T - t ≤ T := sub_le_self _ ht.1
  have h := integral_add_adjacent_intervals (integrableOn_segment hc le_rfl ht' htT)
    (integrableOn_segment hc ht' htT le_rfl)
  unfold velocity
  rw [intervalIntegral.integral_neg, integral_comp_sub_left a T, sub_zero]
  linarith

end Trajectories.PositionJerk1D

namespace Trajectories.Recovery

/-! ### Changing and joining motions -/

open MeasureTheory intervalIntegral Set
open PositionJerk1D (velocity continuousOn_of_jerk continuousOn_velocity integrableOn_segment)
open PositionJerkState1D (vel)

variable {D v0 a0 vf af T : ℝ} {a : ℝ → ℝ}

def Bounds.mirror (L : Bounds) : Bounds := ⟨-L.vMax, -L.vMin, -L.aMax, -L.aMin, L.j⟩

lemma vel_neg (v : ℝ) (a : ℝ → ℝ) (t : ℝ) :
    vel (-v) (fun s => -a s) t = -vel v a t := by
  simp [vel, velocity, add_comm]

lemma jerk_neg {j : ℝ} (h : Jerk j T a) : Jerk j T fun t => -a t := fun s hs t ht => by
  simpa only [neg_sub_neg, abs_sub_comm] using h s hs t ht

theorem Motion.reflect {L : Bounds} (m : Motion L D v0 a0 vf af T a) :
    Motion L.mirror (-D) (-v0) (-a0) (-vf) (-af) T fun t => -a t := by
  refine ⟨m.time_nonneg, by rw [m.acc_start], by rw [m.acc_end], jerk_neg m.jerk, fun t ht => ?_,
    fun t ht => ?_, by rw [vel_neg, m.vel_end], ?_⟩
  · exact ⟨neg_le_neg (m.acc_bound t ht).2, neg_le_neg (m.acc_bound t ht).1⟩
  · rw [vel_neg]
    exact ⟨neg_le_neg (m.vel_bound t ht).2, neg_le_neg (m.vel_bound t ht).1⟩
  · simp_rw [vel_neg, intervalIntegral.integral_neg, m.displacement]

theorem _root_.Trajectories.PositionJerkGeneral1D.reflection
    {V A J : ℝ} (h : PositionJerkState1D.BoundaryMotion D v0 a0 vf af V A J T a) :
    PositionJerkState1D.BoundaryMotion (-D) (-v0) (-a0) (-vf) (-af) V A J T (fun t => -a t) := by
  simpa only [PositionJerkState1D.BoundaryMotion, Bounds.mirror, Bounds.symmetric, neg_neg] using h.reflect

/-- A motion with every value multiplied by a positive number, in the same time. -/
theorem Motion.scale {L : Bounds} {D v0 a0 vf af s : ℝ} {a : ℝ → ℝ}
    (hs : 0 < s) (h : Motion L D v0 a0 vf af T a) :
    Motion ⟨s*L.vMin, s*L.vMax, s*L.aMin, s*L.aMax, s*L.j⟩ (s*D) (s*v0) (s*a0) (s*vf) (s*af) T
      (fun t => s*a t) := by
  have hv (t) : vel (s*v0) (fun x => s*a x) t = s * vel v0 a t := by
    simp [vel, velocity, intervalIntegral.integral_const_mul, mul_add]
  have bound {x lo hi : ℝ} (m : x ∈ Icc lo hi) : s*x ∈ Icc (s*lo) (s*hi) :=
    ⟨mul_le_mul_of_nonneg_left m.1 hs.le, mul_le_mul_of_nonneg_left m.2 hs.le⟩
  refine ⟨h.time_nonneg, by rw [h.acc_start], by rw [h.acc_end], fun t ht u hu => ?_,
    fun t ht => bound (h.acc_bound t ht), fun t ht => by rw [hv]; exact bound (h.vel_bound t ht),
    by rw [hv, h.vel_end], ?_⟩
  · rw [← mul_sub, abs_mul, abs_of_pos hs, mul_assoc]
    exact mul_le_mul_of_nonneg_left (h.jerk t ht u hu) hs.le
  · simp_rw [hv, intervalIntegral.integral_const_mul, h.displacement]

/-- A convex combination of two motions with the same ends is a motion, over the combined distance. -/
theorem Motion.mix {L : Bounds} {d1 d2 v a w f x : ℝ} {b c : ℝ → ℝ}
    (hj : 0 ≤ L.j) (x0 : 0 ≤ x) (x1 : x ≤ 1)
    (hb : Motion L d1 v a w f T b) (hc : Motion L d2 v a w f T c) :
    Motion L ((1-x)*d1 + x*d2) v a w f T (fun t => (1-x)*b t + x*c t) := by
  have hy : 0 ≤ 1 - x := sub_nonneg.mpr x1
  have int_mix {g i : ℝ → ℝ} {t : ℝ} (hg : IntervalIntegrable g volume 0 t)
      (hi : IntervalIntegrable i volume 0 t) :
      (∫ s in (0)..t, ((1-x)*g s + x*i s)) = (1-x)*(∫ s in (0)..t, g s) + x*∫ s in (0)..t, i s := by
    rw [integral_add (hg.const_mul _) (hi.const_mul _), intervalIntegral.integral_const_mul,
      intervalIntegral.integral_const_mul]
  have cb := continuousOn_of_jerk hj hb.jerk
  have cc := continuousOn_of_jerk hj hc.jerk
  have hv (t) (ht : t ∈ Icc 0 T) :
      vel v (fun t => (1-x)*b t + x*c t) t = (1-x)*vel v b t + x*vel v c t := by
    unfold vel velocity
    rw [int_mix (integrableOn_segment cb le_rfl ht.1 ht.2) (integrableOn_segment cc le_rfl ht.1 ht.2)]
    ring
  have hT := hb.time_nonneg
  have vi {g : ℝ → ℝ} (hg : ContinuousOn g (Icc 0 T)) : IntervalIntegrable (vel v g) volume 0 T :=
    integrableOn_segment (continuousOn_const.add (continuousOn_velocity hg hT)) le_rfl hT le_rfl
  refine ⟨hT, by simp only [hb.acc_start, hc.acc_start]; ring,
    by simp only [hb.acc_end, hc.acc_end]; ring, fun s hs t ht => ?_, fun t ht => ?_, fun t ht => ?_,
    by rw [hv T ⟨hT, le_rfl⟩, hb.vel_end, hc.vel_end]; ring, ?_⟩
  · show |(1-x)*b t + x*c t - ((1-x)*b s + x*c s)| ≤ L.j * |t - s|
    rw [show (1-x)*b t + x*c t - ((1-x)*b s + x*c s) = (1-x)*(b t - b s) + x*(c t - c s) by ring]
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg hy]
    have b1 := mul_le_mul_of_nonneg_left (hb.jerk s hs t ht) hy
    have b2 := mul_le_mul_of_nonneg_left (hc.jerk s hs t ht) x0
    linarith
  · have b1 := hb.acc_bound t ht
    have b2 := hc.acc_bound t ht
    show L.aMin ≤ (1-x)*b t + x*c t ∧ (1-x)*b t + x*c t ≤ L.aMax
    exact ⟨by linarith [mul_nonneg hy (sub_nonneg.mpr b1.1), mul_nonneg x0 (sub_nonneg.mpr b2.1)],
      by linarith [mul_nonneg hy (sub_nonneg.mpr b1.2), mul_nonneg x0 (sub_nonneg.mpr b2.2)]⟩
  · have b1 := hb.vel_bound t ht
    have b2 := hc.vel_bound t ht
    rw [hv t ht]
    exact ⟨by linarith [mul_nonneg hy (sub_nonneg.mpr b1.1), mul_nonneg x0 (sub_nonneg.mpr b2.1)],
      by linarith [mul_nonneg hy (sub_nonneg.mpr b1.2), mul_nonneg x0 (sub_nonneg.mpr b2.2)]⟩
  · rw [integral_congr (fun t ht => hv t (uIcc_of_le hT ▸ ht)), int_mix (vi cb) (vi cc),
      hb.displacement, hc.displacement]

/-! ### Joining pieces -/

/-- `b` for a time `T1`, then `c`. -/
noncomputable def glue (T1 : ℝ) (b c : ℝ → ℝ) (t : ℝ) : ℝ := if t ≤ T1 then b t else c (t - T1)

section Glue

variable {T1 T2 j : ℝ} {b c : ℝ → ℝ}

lemma glue_left {t : ℝ} (ht : t ≤ T1) : glue T1 b c t = b t := ite_eq_left ht

lemma glue_right (e : b T1 = c 0) {t : ℝ} (ht : T1 ≤ t) : glue T1 b c t = c (t - T1) := by
  unfold glue
  split_ifs with h
  · rw [le_antisymm h ht, sub_self, e]
  · rfl

lemma glue_jerk (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hb : Jerk j T1 b) (hc : Jerk j T2 c)
    (e : b T1 = c 0) : Jerk j (T1 + T2) (glue T1 b c) := by
  have key : ∀ s ∈ Icc 0 (T1 + T2), ∀ t ∈ Icc 0 (T1 + T2), s ≤ t →
      |glue T1 b c t - glue T1 b c s| ≤ j * (t - s) := by
    intro s hs t ht st
    rcases le_total t T1 with l | l
    · rw [glue_left l, glue_left (st.trans l)]
      have := hb s ⟨hs.1, st.trans l⟩ t ⟨ht.1, l⟩
      rwa [abs_of_nonneg (sub_nonneg.mpr st)] at this
    rcases le_total T1 s with r | r
    · rw [glue_right e l, glue_right e r]
      have := hc (s - T1) ⟨sub_nonneg.mpr r, by linarith [hs.2]⟩
        (t - T1) ⟨sub_nonneg.mpr l, by linarith [ht.2]⟩
      rwa [sub_sub_sub_cancel_right, abs_of_nonneg (sub_nonneg.mpr st)] at this
    rw [glue_right e l, glue_left r]
    have p := hb s ⟨hs.1, r⟩ T1 ⟨h1, le_rfl⟩
    have q := hc 0 ⟨le_rfl, h2⟩ (t - T1) ⟨sub_nonneg.mpr l, by linarith [ht.2]⟩
    rw [abs_of_nonneg (sub_nonneg.mpr r)] at p
    rw [sub_zero, abs_of_nonneg (sub_nonneg.mpr l), ← e] at q
    refine (abs_sub_le _ (b T1) _).trans ((add_le_add q p).trans_eq (by ring))
  intro s hs t ht
  rcases le_total s t with h | h
  · rw [abs_of_nonneg (sub_nonneg.mpr h)]
    exact key s hs t ht h
  · rw [abs_sub_comm, abs_sub_comm t, abs_of_nonneg (sub_nonneg.mpr h)]
    exact key t ht s hs h

private lemma glue_int (h1 : 0 ≤ T1) (hj : 0 ≤ j) (hb : Jerk j T1 b) (hc : Jerk j T2 c)
    (h2 : 0 ≤ T2) (e : b T1 = c 0) :
    ∀ t ∈ Icc 0 (T1 + T2), IntervalIntegrable (glue T1 b c) volume 0 t := fun _ ht =>
  integrableOn_segment (continuousOn_of_jerk hj (glue_jerk h1 h2 hb hc e)) le_rfl ht.1 ht.2

private lemma glue_vel_left {t : ℝ} (t0 : 0 ≤ t) (ht : t ≤ T1) (v : ℝ) :
    vel v (glue T1 b c) t = vel v b t := by
  unfold vel velocity
  rw [integral_congr (g := b) fun s hs => ?_]
  rw [uIcc_of_le t0] at hs
  exact glue_left (hs.2.trans ht)

lemma glue_vel_right (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hj : 0 ≤ j) (hb : Jerk j T1 b)
    (hc : Jerk j T2 c) (e : b T1 = c 0) {t : ℝ} (ht : t ∈ Icc T1 (T1 + T2)) (v : ℝ) :
    vel v (glue T1 b c) t = vel (vel v b T1) c (t - T1) := by
  have i1 := glue_int h1 hj hb hc h2 e T1 ⟨h1, le_add_of_nonneg_right h2⟩
  have it := glue_int h1 hj hb hc h2 e t ⟨h1.trans ht.1, ht.2⟩
  have i2 : IntervalIntegrable (glue T1 b c) volume T1 t := i1.symm.trans it
  have second : (∫ s in T1..t, glue T1 b c s) = ∫ s in (0)..(t - T1), c s := by
    rw [integral_congr (g := fun s => c (s - T1)) fun s hs => ?_,
      intervalIntegral.integral_comp_sub_right, sub_self]
    rw [uIcc_of_le ht.1] at hs
    exact glue_right e hs.1
  have first := glue_vel_left (b := b) (c := c) h1 le_rfl v
  unfold vel velocity at first ⊢
  rw [← integral_add_adjacent_intervals i1 i2, second, ← add_assoc, first]

/-- A property of velocity and acceleration that holds on both pieces holds on the joined motion. -/
lemma glue_forall (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hj : 0 ≤ j) (hb : Jerk j T1 b)
    (hc : Jerk j T2 c) (e : b T1 = c 0) {v : ℝ} {P : ℝ → ℝ → Prop}
    (p : ∀ t ∈ Icc 0 T1, P (vel v b t) (b t))
    (q : ∀ t ∈ Icc 0 T2, P (vel (vel v b T1) c t) (c t)) :
    ∀ t ∈ Icc 0 (T1 + T2), P (vel v (glue T1 b c) t) (glue T1 b c t) := by
  intro t ht
  rcases le_total t T1 with l | l
  · rw [glue_vel_left ht.1 l, glue_left l]
    exact p t ⟨ht.1, l⟩
  · rw [glue_vel_right h1 h2 hj hb hc e ⟨l, ht.2⟩, glue_right e l]
    exact q _ ⟨sub_nonneg.mpr l, by linarith [ht.2]⟩

end Glue

/-- A piece of motion from `(v, x)` to `(w, y)` that stays within the velocity and acceleration ranges. -/
abbrev Piece (L : Bounds) (v x w y T : ℝ) (a : ℝ → ℝ) : Prop :=
  Motion L (∫ t in (0)..T, vel v a t) v x w y T a

lemma Motion.append {L : Bounds} {v x w y u z T1 T2 D E : ℝ} {b c : ℝ → ℝ}
    (h : Motion L D v x w y T1 b) (k : Motion L E w y u z T2 c) (hj : 0 ≤ L.j) :
    Motion L (D + E) v x u z (T1 + T2) (glue T1 b c) := by
  have e : b T1 = c 0 := h.acc_end.trans k.acc_start.symm
  have h1 := h.time_nonneg
  have h2 := k.time_nonneg
  have jerk := glue_jerk h1 h2 h.jerk k.jerk e
  have right : ∀ t ∈ Icc T1 (T1 + T2), vel v (glue T1 b c) t = vel w c (t - T1) := fun t ht => by
    rw [glue_vel_right h1 h2 hj h.jerk k.jerk e ht, h.vel_end]
  have endT : T1 + T2 ∈ Icc T1 (T1 + T2) := ⟨le_add_of_nonneg_right h2, le_rfl⟩
  have within := glue_forall h1 h2 hj h.jerk k.jerk e
    (P := fun v a => a ∈ Icc L.aMin L.aMax ∧ v ∈ Icc L.vMin L.vMax) (v := v)
    (fun t ht => ⟨h.acc_bound t ht, h.vel_bound t ht⟩)
    (by rw [h.vel_end]; exact fun t ht => ⟨k.acc_bound t ht, k.vel_bound t ht⟩)
  refine ⟨add_nonneg h1 h2, (glue_left h1).trans h.acc_start, ?_, jerk,
    fun t ht => (within t ht).1, fun t ht => (within t ht).2, ?_, ?_⟩
  · rw [glue_right e endT.1, add_sub_cancel_left, k.acc_end]
  · rw [right _ endT, add_sub_cancel_left, k.vel_end]
  · have cv : ContinuousOn (vel v (glue T1 b c)) (Icc 0 (T1 + T2)) :=
      continuousOn_const.add (continuousOn_velocity
        (continuousOn_of_jerk hj jerk) (add_nonneg h1 h2))
    rw [← h.displacement, ← k.displacement, ← integral_add_adjacent_intervals
      (integrableOn_segment cv le_rfl h1 (le_add_of_nonneg_right h2))
      (integrableOn_segment cv h1 (le_add_of_nonneg_right h2) le_rfl)]
    congr 1
    · refine integral_congr fun t ht => ?_
      rw [uIcc_of_le h1] at ht
      exact glue_vel_left ht.1 ht.2 v
    · rw [integral_congr (g := fun t => vel w c (t - T1)) fun t ht =>
        right t (uIcc_of_le endT.1 ▸ ht), intervalIntegral.integral_comp_sub_right, sub_self,
        add_sub_cancel_left]

end Trajectories.Recovery

namespace Trajectories.PositionJerk1D

open MeasureTheory intervalIntegral Set
open PositionJerkState1D (vel BoundaryMotion)

variable {D vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

/-! ### The fastest rise -/

/-- Even if the acceleration is already large, the velocity must leave enough room for
the rise forced by the jerk limit before that acceleration can reach zero. -/
theorem le_rise_of_changes {dv : ℝ} (h : Jerk1D.Changes dv aMax jMax T a)
    (ha : 0 < aMax) (hj : 0 < jMax)
    (hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M) {t : ℝ} (ht : t ∈ Icc 0 T) :
    velocity a t ≤ rise aMax jMax M t := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  have hp := profile_moves hM ha hj
  have harea : velocity p R = M := hp.2.2.2.2.2
  have pc := Position1D.profile_continuous aMax jMax R
  obtain ⟨hT, h0, hend, habs, hl, -⟩ := h
  have hc := continuousOn_of_jerk hj.le hl
  have hi {r s : ℝ} (hr : 0 ≤ r) (hrs : r ≤ s) (hs : s ≤ T) :=
    integrableOn_segment hc hr hrs hs
  change velocity a t ≤ velocity p (min t R)
  by_cases hlate : R ≤ t
  · rw [min_eq_right hlate, harea]
    exact hmax t ht
  have htR : t ≤ R := (lt_of_not_ge hlate).le
  rw [min_eq_left htR]
  by_cases hhigh : jMax * (R - t) ≤ a t
  · let δ := a t / jMax
    have hα : 0 ≤ a t := (mul_nonneg hj.le (sub_nonneg.mpr htR)).trans hhigh
    have hδ : 0 ≤ δ := div_nonneg hα hj.le
    have hendbound := hl T ⟨hT, le_rfl⟩ t ht
    rw [hend, sub_zero, abs_of_nonneg hα, abs_of_nonpos (sub_nonpos.mpr ht.2),
      neg_sub] at hendbound
    have hu : t + δ ≤ T := by
      have := (div_le_iff₀ hj).2 (by simpa [mul_comm] using hendbound)
      change a t / jMax ≤ T - t at this
      linarith
    have htu : t ≤ t + δ := le_add_of_nonneg_right hδ
    have hlin : (∫ s in t..(t + δ), jMax * (t + δ - s)) ≤ ∫ s in t..(t + δ), a s := by
      refine integral_mono_on htu (Position1D.ii_mul_sub _ _ _ _) (hi ht.1 htu hu) ?_
      intro s hs
      have hb := neg_le_of_abs_le (hl t ht s ⟨ht.1.trans hs.1, hs.2.trans hu⟩)
      rw [abs_of_nonneg (sub_nonneg.mpr hs.1)] at hb
      have he : jMax * δ = a t := mul_div_cancel₀ _ hj.ne'
      linarith [show jMax * (t + δ - s) = a t - jMax * (s - t) by
        calc
          _ = jMax * δ - jMax * (s - t) := by ring
          _ = _ := by rw [he]]
    rw [Position1D.integral_mul_sub, sub_self, show t + δ - t = δ by ring] at hlin
    have huarea : velocity a t + (∫ s in t..(t + δ), a s) = velocity a (t + δ) :=
      integral_add_adjacent_intervals (hi le_rfl ht.1 ht.2) (hi ht.1 htu hu)
    have htail : (∫ s in t..R, p s) ≤ ∫ s in t..R, jMax * (R - s) :=
      integral_mono_on htR (pc.intervalIntegrable _ _) (Position1D.ii_mul_sub _ _ _ _)
        fun s _ => (min_le_right _ _).trans (min_le_right _ _)
    rw [Position1D.integral_mul_sub, sub_self] at htail
    have hδlarge : R - t ≤ δ := (le_div_iff₀ hj).2 (by simpa [mul_comm] using hhigh)
    have hsq := pow_le_pow_left₀ (sub_nonneg.mpr htR) hδlarge 2
    have hcost := mul_le_mul_of_nonneg_left (div_le_div_of_nonneg_right hsq (by norm_num : (0 : ℝ) ≤ 2)) hj.le
    have hparea : velocity p t + (∫ s in t..R, p s) = M :=
      (integral_add_adjacent_intervals (pc.intervalIntegrable 0 t) (pc.intervalIntegrable t R)).trans harea
    linarith [hmax (t + δ) ⟨ht.1.trans htu, hu⟩]
  · unfold velocity
    refine integral_mono_on ht.1 (hi le_rfl ht.1 ht.2) (pc.intervalIntegrable _ _) ?_
    intro s hs
    have hsT : s ∈ Icc 0 T := ⟨hs.1, hs.2.trans ht.2⟩
    have hstart := hl 0 ⟨le_rfl, hT⟩ s hsT
    rw [h0, sub_zero, sub_zero, abs_of_nonneg hs.1] at hstart
    have hback := le_of_abs_le (hl t ht s hsT)
    rw [abs_of_nonpos (sub_nonpos.mpr hs.2), neg_sub] at hback
    refine le_min ((le_abs_self _).trans (habs s hsT))
      (le_min ((le_abs_self _).trans hstart) ?_)
    linarith [lt_of_not_ge hhigh]

private lemma rise_eq_peak (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {t : ℝ} (ht : tr aMax jMax M ≤ t) : rise aMax jMax M t = M := by
  rw [rise, min_eq_right ht]
  exact (profile_moves hM ha hj).2.2.2.2.2

lemma rise_lt_peak (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {t : ℝ} (ht : 0 ≤ t) (htR : t < tr aMax jMax M) : rise aMax jMax M t < M := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  have hc := Position1D.profile_continuous aMax jMax R
  have hpos : 0 < ∫ s in t..R, p s :=
    intervalIntegral_pos_of_pos_on (hc.intervalIntegrable t R) (fun s hs =>
      lt_min ha (lt_min (mul_pos hj (ht.trans_lt hs.1)) (mul_pos hj (sub_pos.mpr hs.2)))) htR
  have h := (integral_add_adjacent_intervals (hc.intervalIntegrable 0 t)
    (hc.intervalIntegrable t R)).trans (profile_moves hM ha hj).2.2.2.2.2
  rw [rise, min_eq_left htR.le, velocity]
  change (∫ s in (0)..t, p s) < M
  linarith

lemma rise_continuous (aMax jMax M : ℝ) : Continuous (rise aMax jMax M) :=
  (continuous_primitive
    (fun r s => (Position1D.profile_continuous aMax jMax (tr aMax jMax M)).intervalIntegrable r s) 0).comp
      (continuous_id.min continuous_const)

lemma integral_rise (hM : 0 ≤ M) (ha : 0 < aMax) (hj : 0 < jMax)
    {x : ℝ} (hx : tr aMax jMax M ≤ x) :
    (∫ t in (0)..x, rise aMax jMax M t) = M * (x - tr aMax jMax M / 2) := by
  let R := tr aMax jMax M
  let p := Position1D.profile aMax jMax R
  let S := rise aMax jMax M
  have hp := profile_moves hM ha hj
  have pc := Position1D.profile_continuous aMax jMax R
  have sc := rise_continuous aMax jMax M
  have hsym (t : ℝ) (ht : t ∈ Icc 0 R) : S t + S (R - t) = M := by
    have hflip : (∫ s in (0)..(R - t), p s) = ∫ s in t..R, p s := by
      calc
        _ = ∫ s in (0)..(R - t), p (R - s) := by
          apply integral_congr
          intro s _
          simp only [p, Position1D.profile, show R - (R - s) = s by ring, min_comm (jMax * s)]
        _ = _ := by
          rw [integral_comp_sub_left p R, show R - (R - t) = t by ring, sub_zero]
    change rise aMax jMax M t + rise aMax jMax M (R - t) = M
    rw [rise, rise, min_eq_left ht.2, min_eq_left (sub_le_self R ht.1), velocity, velocity]
    change (∫ s in (0)..t, p s) + (∫ s in (0)..(R - t), p s) = M
    rw [hflip, integral_add_adjacent_intervals (pc.intervalIntegrable 0 t)
      (pc.intervalIntegrable t R)]
    exact hp.2.2.2.2.2
  have hsum : (∫ t in (0)..R, S t + S (R - t)) = R * M := by
    calc
      _ = ∫ _ in (0)..R, M := by
        apply integral_congr
        rw [uIcc_of_le hp.1]
        exact hsym
      _ = _ := by rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul]
  have src : Continuous (fun t => S (R - t)) := sc.comp (continuous_const.sub continuous_id)
  rw [integral_add (sc.intervalIntegrable 0 R) (src.intervalIntegrable 0 R),
    integral_comp_sub_left S R, sub_self, sub_zero] at hsum
  have hflat : (∫ t in R..x, S t) = (x - R) * M := by
    calc
      _ = ∫ _ in R..x, M := by
        apply integral_congr
        rw [uIcc_of_le hx]
        exact fun _ ht => rise_eq_peak hM ha hj ht.1
      _ = _ := by rw [intervalIntegral.integral_const, smul_eq_mul]
  change (∫ t in (0)..x, S t) = M * (x - R / 2)
  rw [← integral_add_adjacent_intervals (sc.intervalIntegrable 0 R)
    (sc.intervalIntegrable R x), hflat]
  linarith

end Trajectories.PositionJerk1D

namespace Trajectories.PositionJerkState1D

open MeasureTheory intervalIntegral Set PositionJerk1D

/-! ### The motion that cruises at a peak velocity, between end accelerations 0 -/

abbrev Motion (D v0 vf vMax aMax jMax T : ℝ) :=
  BoundaryMotion D v0 0 vf 0 vMax aMax jMax T

variable {D v0 vf vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

lemma Motion.mirror (h : Motion D v0 vf vMax aMax jMax T a) :
    Motion (-D) (-v0) (-vf) vMax aMax jMax T (fun t => -a t) := by
  simpa only [neg_zero] using PositionJerkGeneral1D.reflection h

lemma BoundaryMotion.join {E R S w a0 af : ℝ} {b : ℝ → ℝ}
    (h : BoundaryMotion D v0 a0 w 0 vMax aMax jMax R a)
    (k : BoundaryMotion E w 0 vf af vMax aMax jMax S b)
    (hj : 0 ≤ jMax) :
    ∃ c, BoundaryMotion (D + E) v0 a0 vf af vMax aMax jMax (R + S) c :=
  ⟨_, h.append k hj⟩

/-- `R(M)`: time to reach a peak M and brake to the target. -/
noncomputable def ramps (v0 vf aMax jMax M : ℝ) :=
  tr aMax jMax (M - v0) + tr aMax jMax (M - vf)

/-- `F(M)` at duration T: cruising at M, less the two ramp deficits. -/
noncomputable def area (v0 vf aMax jMax M T : ℝ) :=
  M * T - ((M - v0) * tr aMax jMax (M - v0) + (M - vf) * tr aMax jMax (M - vf)) / 2

/-- A velocity increase from `v0` to `vf` in the least time, with the velocity between them throughout. -/
theorem exists_rise (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) (hm : v0 ≤ vf) :
    ∃ a, Motion ((v0 + vf) * tr aMax jMax (vf - v0) / 2) v0 vf vMax aMax jMax
      (tr aMax jMax (vf - v0)) a := by
  let R := tr aMax jMax (vf - v0)
  let f := Position1D.profile aMax jMax R
  obtain ⟨hR, hz, he, hb, hjb, hv⟩ := Position1D.moves_profile (sub_nonneg.mpr hm) ha hj
  change 0 ≤ R at hR
  have hfR : Continuous f := Position1D.profile_continuous _ _ _
  have hn (t) (ht : t ∈ Icc 0 R) : 0 ≤ f t :=
    le_min ha.le (le_min (mul_nonneg hj.le ht.1) (mul_nonneg hj.le (sub_nonneg.mpr ht.2)))
  have hvf : vel v0 f R = vf := by
    change (∫ s in (0)..R, f s) = vf - v0 at hv
    rw [vel, velocity, hv]
    ring
  refine ⟨f, BoundaryMotion.of_abs hR ?_ hvf hz he ?_ hb hjb⟩
  · have heq : (∫ t in (0)..R, vel v0 f t) =
        ∫ t in (0)..R, v0 + rise aMax jMax (vf - v0) t := by
      apply integral_congr
      rw [uIcc_of_le hR]
      intro t ht
      change v0 + velocity f t = v0 + velocity f (min t R)
      rw [min_eq_left ht.2]
    rw [heq, integral_add intervalIntegrable_const ((rise_continuous _ _ _).intervalIntegrable _ _),
      intervalIntegral.integral_const, sub_zero, smul_eq_mul,
      integral_rise (sub_nonneg.mpr hm) ha hj le_rfl]
    dsimp [R]
    ring
  intro t ht
  have hlo : v0 ≤ vel v0 f t :=
    le_add_of_nonneg_right (integral_nonneg ht.1 (fun s hs => hn s (Icc_subset_Icc le_rfl ht.2 hs)))
  have hhi : vel v0 f t ≤ vf := by
    rw [← hvf, vel, vel, velocity, velocity, ← integral_add_adjacent_intervals
      (hfR.intervalIntegrable 0 t) (hfR.intervalIntegrable t R)]
    exact add_le_add_right (le_add_of_nonneg_right (integral_nonneg ht.2
      (fun s hs => hn s (Icc_subset_Icc ht.1 le_rfl hs)))) _
  exact abs_le.mpr ⟨(neg_le_of_abs_le h0).trans hlo, hhi.trans (le_of_abs_le hf)⟩

/-- A motion that reaches the peak `M`, cruises there and brakes to the target. -/
theorem exists_peak (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) (hm : M ∈ Icc (max v0 vf) vMax)
    (ht : ramps v0 vf aMax jMax M ≤ T) :
    ∃ a, Motion (area v0 vf aMax jMax M T) v0 vf vMax aMax jMax T a := by
  obtain ⟨hl, hr⟩ := max_le_iff.mp hm.1
  have hb := abs_le.mpr ⟨(neg_le_of_abs_le h0).trans hl, hm.2⟩
  obtain ⟨_, h⟩ := exists_rise ha hj h0 hb hl
  obtain ⟨_, k⟩ := exists_rise ha hj (by simpa using hb) (by simpa using hf) (neg_le_neg hr)
  have fall := k.mirror
  rw [neg_sub_neg, neg_neg, neg_neg] at fall
  let C := T - ramps v0 vf aMax jMax M
  have cruise : Motion (C * M) M M vMax aMax jMax C (fun _ => 0) := by
    refine BoundaryMotion.of_abs (sub_nonneg.mpr ht) ?_ ?_ rfl rfl ?_ ?_ ?_ <;>
      simp [vel, velocity, hb, ha.le, Recovery.Jerk]
    intros
    positivity
  obtain ⟨_, h₁⟩ := h.join cruise hj.le
  obtain ⟨b, h₂⟩ := h₁.join fall hj.le
  refine ⟨b, ?_⟩
  convert h₂ using 1 <;> dsimp only [C, ramps, area] <;> ring

/-! ### Bounding an arbitrary motion by its actual peak -/

private lemma to_peak {s : ℝ} (ha : 0 < aMax) (hj : 0 < jMax)
    (h : Motion D v0 vf vMax aMax jMax T a)
    (hs : s ∈ Icc 0 T) (hM : vel v0 a s = M) (hb : ∀ t ∈ Icc 0 T, vel v0 a t ≤ M) :
    tr aMax jMax (M - v0) ≤ s ∧
    (∫ t in (0)..s, vel v0 a t) ≤ M * s - (M - v0) * tr aMax jMax (M - v0) / 2 := by
  have hw : 0 ≤ M - v0 := sub_nonneg.mpr (by
    simpa [vel, velocity] using hb 0 ⟨le_rfl, h.time_nonneg⟩)
  have hc : Jerk1D.Changes (velocity a T) aMax jMax T a :=
    ⟨h.time_nonneg, h.acc_start, h.acc_end, h.abs_acc, h.jerk, rfl⟩
  have bound (t) (ht : t ∈ Icc 0 T) : velocity a t ≤ rise aMax jMax (M - v0) t :=
    le_rise_of_changes hc ha hj hw (fun x hx => by
      have := hb x hx
      unfold vel at this
      linarith) ht
  have htime : tr aMax jMax (M - v0) ≤ s := by
    by_contra! hlt
    unfold vel at hM
    linarith [bound s hs, rise_lt_peak hw ha hj hs.1 hlt]
  refine ⟨htime, ?_⟩
  have hv : ContinuousOn (vel v0 a) (Icc 0 T) :=
    continuousOn_const.add (continuousOn_velocity (continuousOn_of_jerk hj.le h.jerk) h.time_nonneg)
  have hi : IntervalIntegrable (rise aMax jMax (M - v0)) volume 0 s :=
    (rise_continuous _ _ _).intervalIntegrable 0 s
  calc
    _ ≤ ∫ t in (0)..s, v0 + rise aMax jMax (M - v0) t :=
      integral_mono_on hs.1 (integrableOn_segment hv le_rfl hs.1 hs.2)
        (intervalIntegrable_const.add hi)
        (fun t ht => add_le_add_right (bound t ⟨ht.1, ht.2.trans hs.2⟩) _)
    _ = _ := by
      rw [integral_add intervalIntegrable_const hi, intervalIntegral.integral_const, sub_zero,
        smul_eq_mul, integral_rise hw ha hj htime]
      ring

/-- A motion that is fastest at the time `s` needs time for the rise to that speed and for the fall from it,
and covers at most the distance of the motion that cruises between them. -/
theorem Motion.peak_at (h : Motion D v0 vf vMax aMax jMax T a) (ha : 0 < aMax) (hj : 0 < jMax)
    {s : ℝ} (hs : s ∈ Icc 0 T) (hmax : ∀ t ∈ Icc 0 T, vel v0 a t ≤ vel v0 a s) :
    ramps v0 vf aMax jMax (vel v0 a s) ≤ T ∧ D ≤ area v0 vf aMax jMax (vel v0 a s) T := by
  have hc := continuousOn_of_jerk hj.le h.jerk
  have hv : ContinuousOn (vel v0 a) (Icc 0 T) :=
    continuousOn_const.add (continuousOn_velocity hc h.time_nonneg)
  let b (t : ℝ) := -a (T - t)
  have flip {t : ℝ} (ht : t ∈ Icc 0 T) : T - t ∈ Icc 0 T :=
    ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩
  have rev (t) (ht : t ∈ Icc 0 T) : vel vf b t = vel v0 a (T - t) := by
    rw [vel, velocity_reverse hc ht, ← h.vel_end, vel, vel]
    ring
  have back : Motion (∫ t in (0)..T, vel vf b t) vf v0 vMax aMax jMax T b := by
    refine BoundaryMotion.of_abs h.time_nonneg rfl ?_ (by simp [b, h.acc_end]) (by simp [b, h.acc_start])
      (fun t ht => by rw [rev t ht]; exact h.abs_vel _ (flip ht))
      (fun t ht => by simpa [b] using h.abs_acc _ (flip ht)) ?_
    · rw [rev _ ⟨h.time_nonneg, le_rfl⟩, sub_self]
      simp [vel, velocity]
    · intro r hr t ht
      dsimp [b]
      rw [neg_sub_neg, ← show T - r - (T - t) = t - r by ring]
      exact h.jerk _ (flip ht) _ (flip hr)
  obtain ⟨hl, dl⟩ := to_peak ha hj h hs rfl hmax
  obtain ⟨hr, dr⟩ := to_peak ha hj back (flip hs)
    (by rw [rev _ (flip hs), sub_sub_cancel] : vel vf b (T - s) = vel v0 a s)
    (fun t ht => (rev t ht).trans_le (hmax _ (flip ht)))
  have eq : (∫ t in (0)..(T - s), vel vf b t) = ∫ t in s..T, vel v0 a t := by
    rw [integral_congr (fun t ht => rev t (Icc_subset_Icc le_rfl (flip hs).2
      (uIcc_of_le (flip hs).1 ▸ ht))), integral_comp_sub_left (vel v0 a) T, sub_sub_cancel, sub_zero]
  rw [eq] at dr
  have hd := h.displacement
  rw [← integral_add_adjacent_intervals (integrableOn_segment hv le_rfl hs.1 hs.2)
    (integrableOn_segment hv hs.1 hs.2 le_rfl)] at hd
  exact ⟨by unfold ramps; linarith, by unfold area; linarith⟩

theorem Motion.peak_bounds (h : Motion D v0 vf vMax aMax jMax T a)
    (ha : 0 < aMax) (hj : 0 < jMax) :
    ∃ M ∈ Icc (max v0 vf) vMax, ramps v0 vf aMax jMax M ≤ T ∧
      D ≤ area v0 vf aMax jMax M T := by
  obtain ⟨s, hs, hmax⟩ := isCompact_Icc.exists_isMaxOn (nonempty_Icc.mpr h.time_nonneg)
    (continuousOn_const.add (continuousOn_velocity (continuousOn_of_jerk hj.le h.jerk) h.time_nonneg) :
      ContinuousOn (vel v0 a) (Icc 0 T))
  have h0 : v0 ≤ vel v0 a s := by simpa [vel, velocity] using hmax ⟨le_rfl, h.time_nonneg⟩
  have hf : vf ≤ vel v0 a s := h.vel_end ▸ hmax ⟨h.time_nonneg, le_rfl⟩
  exact ⟨_, ⟨max_le h0 hf, le_of_abs_le (h.abs_vel s hs)⟩, h.peak_at ha hj hs fun _ ht => hmax ht⟩

end Trajectories.PositionJerkState1D

namespace Trajectories.PositionJerk1D

open MeasureTheory intervalIntegral Set
open PositionJerkState1D (vel ramps area)

variable {D vMax aMax jMax T M : ℝ} {a : ℝ → ℝ}

/-- A motion that attains the peak velocity `M` needs time for a full rise and fall.
Its distance is bounded by the area of that S-curve with a cruise at `M`. -/
theorem Moves.peak_bounds (h : Moves D vMax aMax jMax T a) (ha : 0 < aMax) (hj : 0 < jMax)
    (_hM : 0 ≤ M) (hmax : ∀ s ∈ Icc 0 T, velocity a s ≤ M)
    {tm : ℝ} (htm : tm ∈ Icc 0 T) (hpeak : velocity a tm = M) :
    2 * tr aMax jMax M ≤ T ∧ D ≤ M * (T - tr aMax jMax M) := by
  have b := PositionJerkState1D.Motion.peak_at h ha hj htm (by simpa only [vel, zero_add, hpeak] using hmax)
  simp only [vel, zero_add, hpeak, ramps, area, sub_zero] at b
  exact ⟨by linarith [b.1], by linarith [b.2]⟩

/-! ### Minimization over the peak velocity -/

private lemma tr_short {w : ℝ} (hw : w ≤ aMax ^ 2 / jMax) :
    tr aMax jMax w = 2 * Real.sqrt (w / jMax) := ite_eq_left hw

private lemma tr_long {w : ℝ} (hw : aMax ^ 2 / jMax < w) :
    tr aMax jMax w = w / aMax + aMax / jMax := ite_eq_right hw.not_ge

private lemma tr_nonneg {w : ℝ} (hw : 0 ≤ w) (ha : 0 < aMax) (hj : 0 < jMax) :
    0 ≤ tr aMax jMax w :=
  Position1D.tStar_nonneg hw ha hj

lemma tr_strictMono (ha : 0 < aMax) (hj : 0 < jMax) :
    StrictMonoOn (tr aMax jMax) (Ici 0) := by
  intro u hu w _ huw
  by_cases hw : w ≤ aMax ^ 2 / jMax
  · rw [tr_short (huw.le.trans hw), tr_short hw]
    exact mul_lt_mul_of_pos_left
      (Real.sqrt_lt_sqrt (div_nonneg hu hj.le) (div_lt_div_of_pos_right huw hj)) (by norm_num)
  rw [tr_long (lt_of_not_ge hw)]
  have hlin := add_lt_add_left (div_lt_div_of_pos_right huw ha) (aMax / jMax)
  by_cases hu' : u ≤ aMax ^ 2 / jMax
  · rw [tr_short hu']
    exact (Position1D.two_sqrt_le_add_div hu ha hj).trans_lt hlin
  · rw [tr_long (lt_of_not_ge hu')]
    exact hlin

lemma tr_ratio_antitone (ha : 0 < aMax) (hj : 0 < jMax) :
    AntitoneOn (fun w => tr aMax jMax w / w) (Ioi 0) := by
  let b := aMax ^ 2 / jMax
  have hb : 0 < b := by dsimp [b]; positivity
  have short {x : ℝ} (hx : 0 < x) (hxb : x ≤ b) :
      tr aMax jMax x / x = 2 / (jMax * Real.sqrt (x / jMax)) := by
    rw [tr_short hxb]
    have hs : 0 < Real.sqrt (x / jMax) := Real.sqrt_pos.2 (div_pos hx hj)
    have hsq := Real.sq_sqrt (div_nonneg hx.le hj.le)
    field_simp [hx.ne', hj.ne', hs.ne']
    have hmul := (eq_div_iff hj.ne').mp hsq
    nlinarith
  have long {x : ℝ} (hx : 0 < x) (hbx : b ≤ x) :
      tr aMax jMax x / x = 1 / aMax + (aMax / jMax) / x := by
    rcases hbx.eq_or_lt with rfl | hbx
    · have hbs : b / jMax = (aMax / jMax) ^ 2 := by dsimp [b]; ring
      rw [tr_short (show b ≤ aMax ^ 2 / jMax from le_rfl), hbs,
        Real.sqrt_sq (div_nonneg ha.le hj.le)]
      dsimp [b]
      field_simp [ha.ne', hj.ne']
      ring
    · rw [tr_long hbx]
      field_simp [hx.ne', ha.ne', hj.ne']
  have short_mono {u w : ℝ} (hu : 0 < u) (huw : u ≤ w) (hw : w ≤ b) :
      tr aMax jMax w / w ≤ tr aMax jMax u / u := by
    rw [short hu (huw.trans hw), short (hu.trans_le huw) hw]
    exact div_le_div_of_nonneg_left (by norm_num)
      (mul_pos hj (Real.sqrt_pos.2 (div_pos hu hj)))
      (mul_le_mul_of_nonneg_left (Real.sqrt_le_sqrt (div_le_div_of_nonneg_right huw hj.le)) hj.le)
  have long_mono {u w : ℝ} (hbu : b ≤ u) (huw : u ≤ w) :
      tr aMax jMax w / w ≤ tr aMax jMax u / u := by
    have hu := hb.trans_le hbu
    rw [long hu hbu, long (hu.trans_le huw) (hbu.trans huw)]
    exact add_le_add_right (div_le_div_of_nonneg_left (div_nonneg ha.le hj.le) hu huw) _
  intro u hu w _ huw
  by_cases hw : w ≤ b
  · exact short_mono hu huw hw
  by_cases hbu : b ≤ u
  · exact long_mono hbu huw
  exact (long_mono le_rfl (le_of_not_ge hw)).trans (short_mono hu (le_of_not_ge hbu) le_rfl)

private lemma tr_area_strictMono (ha : 0 < aMax) (hj : 0 < jMax) :
    StrictMonoOn (fun w => w * tr aMax jMax w) (Ici 0) := by
  intro u hu w hw huw
  calc
    u * tr aMax jMax u ≤ w * tr aMax jMax u :=
      mul_le_mul_of_nonneg_right huw.le (tr_nonneg hu ha hj)
    _ < w * tr aMax jMax w :=
      mul_lt_mul_of_pos_left (tr_strictMono ha hj hu hw huw) (lt_of_le_of_lt hu huw)

lemma vPeak_spec (hD : 0 ≤ D) (ha : 0 < aMax) (hj : 0 < jMax) :
    0 ≤ vPeak D aMax jMax ∧ vPeak D aMax jMax * tr aMax jMax (vPeak D aMax jMax) = D := by
  unfold vPeak
  split_ifs with hshort
  · set q := Real.sqrt jMax with hqdef
    have hq : 0 < q := Real.sqrt_pos.2 hj
    have hqj : q ^ 2 = jMax := Real.sq_sqrt hj.le
    set z := D * q / 2 with hz
    have hz0 : 0 ≤ z := by dsimp [z]; positivity
    let u := z ^ (1 / 3 : ℝ)
    have hu : 0 ≤ u := Real.rpow_nonneg hz0 _
    have hu3 : u ^ 3 = z := by
      dsimp [u]
      rw [← Real.rpow_mul_natCast hz0]
      norm_num
    have he : z ^ (2 / 3 : ℝ) = u ^ 2 := by
      dsimp [u]
      rw [← Real.rpow_mul_natCast hz0]
      norm_num
    have hcorner : (aMax / q) ^ 3 = (2 * aMax ^ 3 / jMax ^ 2) * q / 2 := by
      rw [← hqj]
      field_simp [hq.ne']
    have huq : u ≤ aMax / q := by
      apply (pow_le_pow_iff_left₀ hu (div_nonneg ha.le hq.le) (by decide : 3 ≠ 0)).mp
      rw [hu3, hz, hcorner]
      exact div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_right hshort hq.le) (by norm_num)
    have hb : u ^ 2 ≤ aMax ^ 2 / jMax := by
      rw [← hqj, ← div_pow]
      exact pow_le_pow_left₀ hu huq 2
    rw [he, tr_short hb, Real.sqrt_div (sq_nonneg u), Real.sqrt_sq hu]
    refine ⟨sq_nonneg u, ?_⟩
    change u ^ 2 * (2 * (u / q)) = D
    calc
      _ = 2 * u ^ 3 / q := by ring
      _ = D := by rw [hu3, hz]; field_simp [hq.ne']
  · let b := aMax ^ 2 / jMax
    let d := b ^ 2 + 4 * aMax * D
    let w := (-b + Real.sqrt d) / 2
    have hb : 0 < b := by dsimp [b]; positivity
    have hd : 0 ≤ d := by dsimp [d]; positivity
    have hw : 0 ≤ w := by
      have hs : b ≤ Real.sqrt d := Real.le_sqrt_of_sq_le
        (le_add_of_nonneg_right (by positivity : 0 ≤ 4 * aMax * D))
      dsimp [w]
      linarith
    have hroot : w ^ 2 + b * w = aMax * D := by
      have hs := Real.sq_sqrt hd
      dsimp [w, d] at *
      nlinarith
    have hcross : b < w := by
      by_contra! hwb
      have hs := pow_le_pow_left₀ hw hwb 2
      have hm := mul_le_mul_of_nonneg_left hwb hb.le
      have hcut : 2 * b ^ 2 = aMax * (2 * aMax ^ 3 / jMax ^ 2) := by dsimp [b]; ring
      have hlt := mul_lt_mul_of_pos_left (lt_of_not_ge hshort) ha
      linarith
    change 0 ≤ w ∧ w * tr aMax jMax w = D
    refine ⟨hw, ?_⟩
    rw [tr_long hcross]
    apply (mul_left_inj' ha.ne').mp
    calc
      _ = w ^ 2 + b * w := by
        dsimp [b]
        field_simp [ha.ne', hj.ne']
      _ = _ := by simpa only [mul_comm] using hroot

private lemma tStar_zero (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    tStar 0 vMax aMax jMax = 0 := by
  have htr : tr aMax jMax 0 = 0 := by rw [tr_short (by positivity)]; simp
  have hpos : 0 < vMax * tr aMax jMax vMax := by
    have h := tr_area_strictMono ha hj (mem_Ici.mpr (le_refl (0 : ℝ))) hv.le hv
    simpa only [zero_mul] using h
  have hpeak : vPeak 0 aMax jMax = 0 := by
    rw [vPeak, ite_eq_left (by positivity)]
    simp [Real.zero_rpow (by norm_num : (2 / 3 : ℝ) ≠ 0)]
  simp [tStar, hpos.not_ge, hpeak, htr]

private lemma time_compare (ha : 0 < aMax) (hj : 0 < jMax) {u w : ℝ}
    (hu : 0 < u) (huw : u ≤ w) (hD : w * tr aMax jMax w ≤ D) :
    tr aMax jMax w + D / w ≤ tr aMax jMax u + D / u := by
  have hw := hu.trans_le huw
  have hratio := tr_ratio_antitone ha hj hu hw huw
  have hr := mul_le_mul_of_nonneg_right ((div_le_div_iff₀ hw hu).mp hratio) hu.le
  have hdist := (mul_le_mul_of_nonneg_right huw (tr_nonneg hw.le ha hj)).trans hD
  have hdiff := mul_le_mul_of_nonneg_right hdist (sub_nonneg.mpr huw)
  apply le_of_mul_le_mul_right _ (mul_pos hu hw)
  have h₁ : (tr aMax jMax w + D / w) * (u * w) = tr aMax jMax w * (u * w) + D * u := by
    field_simp [hw.ne']
  have h₂ : (tr aMax jMax u + D / u) * (u * w) = tr aMax jMax u * (u * w) + D * w := by
    field_simp [hu.ne']
  rw [h₁, h₂]
  linarith only [hr, hdiff]

/-- Every admissible rest-to-rest motion takes at least the S-curve duration. -/
theorem Moves.tStar_le (h : Moves D vMax aMax jMax T a)
    (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    tStar D vMax aMax jMax ≤ T := by
  obtain ⟨M, ⟨hM, hMv⟩, hdur, hdist⟩ := PositionJerkState1D.Motion.peak_bounds h ha hj
  rw [max_self] at hM
  simp only [ramps, area, sub_zero] at hdur hdist
  replace hdur : 2 * tr aMax jMax M ≤ T := by linarith
  replace hdist : D ≤ M * (T - tr aMax jMax M) := by linarith
  rcases hM.eq_or_lt with hzero | hM
  · have hD0 : D = 0 := by
      rw [← hzero, zero_mul] at hdist
      exact hdist.antisymm hD
    rw [hD0, tStar_zero hv ha hj]
    exact h.time_nonneg
  have htime : tr aMax jMax M + D / M ≤ T := by
    have hdiv : D / M ≤ T - tr aMax jMax M :=
      (div_le_iff₀ hM).2 (by rw [mul_comm]; exact hdist)
    linarith
  unfold tStar
  split_ifs with hcruise
  · exact (time_compare ha hj hM hMv hcruise).trans htime
  · obtain ⟨hp, hparea⟩ := vPeak_spec hD ha hj
    by_cases hpm : vPeak D aMax jMax ≤ M
    · have htr := (tr_strictMono ha hj).monotoneOn hp hM.le hpm
      linarith
    · have hlt := lt_of_not_ge hpm
      have hpp := hM.trans hlt
      have hdiv : D / vPeak D aMax jMax = tr aMax jMax (vPeak D aMax jMax) :=
        (div_eq_iff hpp.ne').2 (by simpa only [mul_comm] using hparea.symm)
      have := time_compare ha hj hM hlt.le hparea.le
      rw [hdiv] at this
      linarith

/-! ### The S-curve attains the bound -/

private lemma exists_moves_peak (hM : 0 ≤ M) (hMv : M ≤ vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hfit : 2 * tr aMax jMax M ≤ T) (hD : M * (T - tr aMax jMax M) = D) :
    ∃ a, Moves D vMax aMax jMax T a := by
  have h0 : |(0 : ℝ)| ≤ vMax := abs_zero.trans_le (hM.trans hMv)
  have h := PositionJerkState1D.exists_peak (T := T) ha hj h0 h0 ⟨(max_self _).trans_le hM, hMv⟩
    (by simpa only [ramps, sub_zero, ← two_mul] using hfit)
  rwa [show area 0 0 aMax jMax M T = D by rw [← hD]; simp only [area, sub_zero]; ring] at h

/-- An S-curve with a speed-limited cruise or a distance-limited peak attains the proposed duration. -/
theorem exists_moves_tStar (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    ∃ a, Moves D vMax aMax jMax (tStar D vMax aMax jMax) a := by
  unfold tStar
  split_ifs with hcruise
  · have hlong : tr aMax jMax vMax ≤ D / vMax :=
      (le_div_iff₀ hv).2 (by rwa [mul_comm])
    refine exists_moves_peak hv.le le_rfl ha hj (by linarith [hlong]) ?_
    rw [show tr aMax jMax vMax + D / vMax - tr aMax jMax vMax = D / vMax by ring,
      mul_div_cancel₀ _ hv.ne']
  · obtain ⟨hp, hparea⟩ := vPeak_spec hD ha hj
    have hpv : vPeak D aMax jMax ≤ vMax := by
      by_contra! h
      exact hcruise ((tr_area_strictMono ha hj hv.le hp h).le.trans_eq hparea)
    refine exists_moves_peak hp hpv ha hj le_rfl ?_
    rw [show 2 * tr aMax jMax (vPeak D aMax jMax) - tr aMax jMax (vPeak D aMax jMax) =
      tr aMax jMax (vPeak D aMax jMax) by ring]
    exact hparea

/-- The seven-phase S-curve, including the cases with zero-length phases, attains the least time. -/
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
  ⟨exists_moves_tStar hD hv ha hj, fun _ ⟨_, h⟩ => h.tStar_le hD hv ha hj⟩

/-- The rise time to the peak velocity of an S-curve with jerk phases of length `r` and holds of length `h`. -/
private lemma tr_phases {r h : ℝ} (ha : 0 < aMax) (hj : 0 < jMax) (hr : 0 ≤ r) (hh : 0 ≤ h)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0) :
    tr aMax jMax (jMax * r * (r + h)) = 2 * r + h := by
  rcases hh.eq_or_lt with rfl | hpos
  · have hle : jMax * r * (r + 0) ≤ aMax ^ 2 / jMax := by
      rw [le_div_iff₀ hj]
      nlinarith [mul_nonneg hj.le hr]
    rw [tr_short hle, show jMax * r * (r + 0) / jMax = r ^ 2 by field_simp; ring, Real.sqrt_sq hr]
    ring
  · have hfull : aMax = jMax * r := by
      rcases mul_eq_zero.mp hhold with h0 | h0 <;> linarith
    have hr' : 0 < r := pos_of_mul_pos_right (hfull ▸ ha) hj.le
    subst hfull
    have hlt : (jMax * r) ^ 2 / jMax < jMax * r * (r + h) := by
      rw [div_lt_iff₀ hj]
      nlinarith [mul_pos (mul_pos hj hj) (mul_pos hr' hpos)]
    rw [tr_long hlt]
    field_simp
    ring

/-- **The least time from the phase lengths.** An S-curve with jerk phases `r`, holds `h` and a cruise `c`
takes `4 r + 2 h + c`. That is the least time if it holds only at the acceleration limit and cruises only at
the velocity limit. This is the statement that `rattle/position_jerk` uses. -/
theorem phases_isLeast {r h c : ℝ} (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hr : 0 ≤ r) (hh : 0 ≤ h) (hc : 0 ≤ c)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0)
    (hpeak : jMax * r * (r + h) ≤ vMax) (hcruise : c * (vMax - jMax * r * (r + h)) = 0)
    (hD : jMax * r * (r + h) * (2 * r + h + c) = D) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (4 * r + 2 * h + c) := by
  have htr := tr_phases ha hj hr hh hra hhold
  set M := jMax * r * (r + h) with hMdef
  have hM : 0 ≤ M := by positivity
  have hD0 : 0 ≤ D := by rw [← hD]; positivity
  suffices tStar D vMax aMax jMax = 4 * r + 2 * h + c from this ▸ fastest_isLeast hD0 hv ha hj
  unfold tStar
  rcases mul_eq_zero.mp hcruise with hc0 | hMv
  · subst hc0
    rcases hpeak.eq_or_lt with hMv | hlt
    · rw [ite_eq_left (by rw [← hMv, htr]; linarith), ← hMv, htr, ← hD, mul_div_cancel_left₀ _ (hMv ▸ hv).ne']
      ring
    · have harea := tr_area_strictMono ha hj (mem_Ici.2 hM) (mem_Ici.2 hv.le) hlt
      simp only [htr] at harea
      obtain ⟨hp, hparea⟩ := vPeak_spec hD0 ha hj
      have hpM : vPeak D aMax jMax = M := by
        apply (tr_area_strictMono ha hj).injOn (mem_Ici.2 hp) (mem_Ici.2 hM)
        simp only [htr]
        rw [hparea, ← hD]
        ring
      rw [ite_eq_right (by linarith), hpM, htr]
      ring
  · have hMv : M = vMax := by linarith
    have hfits : vMax * tr aMax jMax vMax ≤ D := by
      rw [← hMv, htr, ← hD]
      exact mul_le_mul_of_nonneg_left (by linarith) hM
    rw [ite_eq_left hfits, ← hMv, htr, ← hD, mul_div_cancel_left₀ _ (hMv ▸ hv).ne']
    ring

/-! ### The same motions without an integral

`Travels` names the velocity and the position of a motion and ties them to the acceleration by the order
alone, as a Rattle crate states a motion. `Travels.moves` and `Moves.travels` show that it allows the same
durations as `Moves`, so `travels_isLeast` is `phases_isLeast` for it. -/

/-- `Moves` with the velocity `v` and the position `p` named, and no integral. -/
def Travels (D vMax aMax jMax T : ℝ) (a v p : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = 0 ∧ a T = 0 ∧ v 0 = 0 ∧ v T = 0 ∧ p 0 = 0 ∧ p T = D ∧
    (∀ s, 0 ≤ s → s ≤ T → -aMax ≤ a s ∧ a s ≤ aMax ∧ -vMax ≤ v s ∧ v s ≤ vMax) ∧
    (∀ r s, 0 ≤ r → r ≤ s → s ≤ T → -(jMax * (s - r)) ≤ a s - a r ∧ a s - a r ≤ jMax * (s - r)) ∧
    Primitive T a v ∧ Primitive T v p

variable {v p : ℝ → ℝ}

/-- A motion without an integral is a motion: its velocity and position are the integrals. -/
theorem Travels.moves (hj : 0 ≤ jMax) (h : Travels D vMax aMax jMax T a v p) :
    Moves D vMax aMax jMax T a := by
  obtain ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩ := h
  have haM : 0 ≤ aMax := by
    have h := (hbound 0 le_rfl hT).2.1
    rwa [a0] at h
  have hvel : ∀ t, 0 ≤ t → t ≤ T → ∫ s in (0)..t, a s = v t := by
    intro t ht0 htT
    have h := hv.eq_integral hj hlip ht0 htT
    rw [v0, sub_zero] at h
    exact h.symm
  have hvlip : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T →
      -(aMax * (s - r)) ≤ v s - v r ∧ v s - v r ≤ aMax * (s - r) := by
    intro r s hr hrs hs
    obtain ⟨l, u⟩ := hv r s hr hrs hs (-aMax) aMax fun x hx1 hx2 =>
      ⟨(hbound x (hr.trans hx1) (hx2.trans hs)).1, (hbound x (hr.trans hx1) (hx2.trans hs)).2.1⟩
    constructor <;> linarith
  have hpos : p T - p 0 = ∫ t in (0)..T, v t := hp.eq_integral haM hvlip hT le_rfl
  have hcongr : ∫ t in (0)..T, ∫ s in (0)..t, a s = ∫ t in (0)..T, v t :=
    intervalIntegral.integral_congr fun t ht => by
      rw [uIcc_of_le hT] at ht
      exact hvel t ht.1 ht.2
  refine Moves.of_rest hT a0 aT (fun s hs => abs_le.2 ⟨(hbound s hs.1 hs.2).1, (hbound s hs.1 hs.2).2.1⟩)
    (lip_abs hlip) (fun t ht => ?_) ?_ ?_
  · rw [velocity, hvel t ht.1 ht.2]
    exact abs_le.2 ⟨(hbound t ht.1 ht.2).2.2.1, (hbound t ht.1 ht.2).2.2.2⟩
  · rw [velocity, hvel T hT le_rfl, vT]
  · unfold velocity
    rw [hcongr, ← hpos, p0, sub_zero, pT]

/-- A motion is a motion without an integral, with its velocity and position named. -/
theorem Moves.travels (hj : 0 ≤ jMax) (h : Moves D vMax aMax jMax T a) :
    Travels D vMax aMax jMax T a (velocity a) (fun t => ∫ s in (0)..t, velocity a s) := by
  have hc := continuousOn_of_jerk hj h.jerk
  have hcv := continuousOn_velocity hc h.time_nonneg
  refine ⟨h.time_nonneg, h.acc_start, h.acc_end, intervalIntegral.integral_same, h.last,
    intervalIntegral.integral_same, h.dist,
    fun s hs0 hsT => ?_, fun r s hr hrs hs => ?_, primitive_integral hc, primitive_integral hcv⟩
  · have h1 := abs_le.1 (h.abs_acc s ⟨hs0, hsT⟩)
    have h2 := abs_le.1 (h.speed s ⟨hs0, hsT⟩)
    exact ⟨h1.1, h1.2, h2.1, h2.2⟩
  · have h := abs_le.1 (h.jerk r ⟨hr, hrs.trans hs⟩ s ⟨hr.trans hrs, hs⟩)
    rwa [abs_of_nonneg (sub_nonneg.2 hrs)] at h

/-- **`phases_isLeast` without an integral.** The statement that `rattle/position_jerk` can take from Lean
once its motion is said by the order alone. -/
theorem travels_isLeast {r h c : ℝ} (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (hr : 0 ≤ r) (hh : 0 ≤ h) (hc : 0 ≤ c)
    (hra : jMax * r ≤ aMax) (hhold : h * (aMax - jMax * r) = 0)
    (hpeak : jMax * r * (r + h) ≤ vMax) (hcruise : c * (vMax - jMax * r * (r + h)) = 0)
    (hD : jMax * r * (r + h) * (2 * r + h + c) = D) :
    (∃ a v p, Travels D vMax aMax jMax (4 * r + 2 * h + c) a v p) ∧
      ∀ T a v p, Travels D vMax aMax jMax T a v p → 4 * r + 2 * h + c ≤ T := by
  obtain ⟨⟨a, ha'⟩, hleast⟩ := phases_isLeast hv ha hj hr hh hc hra hhold hpeak hcruise hD
  refine ⟨⟨a, _, _, ha'.travels hj.le⟩, fun T a v p ht => ?_⟩
  have hm : T ∈ {T | ∃ a, Moves D vMax aMax jMax T a} := ⟨a, ht.moves hj.le⟩
  exact hleast hm

/-! ### In any complete ordered field

`model` is `travels_isLeast` in a complete ordered field `R` given by its operations, its order and its laws,
with nothing of Mathlib in the statement: the form that Rattle's translator turns into a theorem about AnTT's
reals (`docs/lean-translator.md`). `PrimitiveIn` and `TravelsIn` are `Primitive` and `Travels` in `R`. -/

section Field

universe u

variable {R : Type u} {zero one : R} {add mul : R → R → R} {neg : R → R} {le : R → R → Prop}
  {φ : R → ℝ} {ψ : ℝ → R}

/-- `Travels` in a field given by its operations. -/
def TravelsIn (zero : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (D vMax aMax jMax T : R) (a v p : R → R) : Prop :=
  le zero T ∧ a zero = zero ∧ a T = zero ∧ v zero = zero ∧ v T = zero ∧ p zero = zero ∧ p T = D ∧
    (∀ s, le zero s → le s T →
      le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
    (∀ x y, le zero x → le x y → le y T →
      le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
      le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
    PrimitiveIn zero add mul neg le T a v ∧ PrimitiveIn zero add mul neg le T v p

theorem travelsIn_iff (I : Model.Same zero one add mul neg le φ ψ) {D vMax aMax jMax T : R}
    {a v p : R → R} :
    TravelsIn zero add mul neg le D vMax aMax jMax T a v p ↔
      Travels (φ D) (φ vMax) (φ aMax) (φ jMax) (φ T)
        (fun x => φ (a (ψ x))) (fun x => φ (v (ψ x))) (fun x => φ (p (ψ x))) := by
  constructor
  · rintro ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩
    refine ⟨I.nonneg hT, ?_, ?_, ?_, ?_, ?_, ?_, fun s hs0 hsT => ?_, fun x y hx hxy hy => ?_,
      (primitiveIn_iff I).1 hv, (primitiveIn_iff I).1 hp⟩
    · show φ (a (ψ 0)) = 0
      rw [I.inv_zero, a0, I.map_zero]
    · show φ (a (ψ (φ T))) = 0
      rw [I.left, aT, I.map_zero]
    · show φ (v (ψ 0)) = 0
      rw [I.inv_zero, v0, I.map_zero]
    · show φ (v (ψ (φ T))) = 0
      rw [I.left, vT, I.map_zero]
    · show φ (p (ψ 0)) = 0
      rw [I.inv_zero, p0, I.map_zero]
    · show φ (p (ψ (φ T))) = φ D
      rw [I.left, pT]
    · have hs0' : le zero (ψ s) := by
        have h := I.le_inv hs0
        rwa [I.inv_zero] at h
      have hsT' : le (ψ s) T := (I.map_le _ _).2 (by rw [I.right]; exact hsT)
      obtain ⟨b1, b2, b3, b4⟩ := hbound (ψ s) hs0' hsT'
      have c1 := (I.map_le _ _).1 b1
      have c2 := (I.map_le _ _).1 b2
      have c3 := (I.map_le _ _).1 b3
      have c4 := (I.map_le _ _).1 b4
      rw [I.map_neg] at c1 c3
      exact ⟨c1, c2, c3, c4⟩
    · have hx' : le zero (ψ x) := by
        have h := I.le_inv hx
        rwa [I.inv_zero] at h
      have hy' : le (ψ y) T := (I.map_le _ _).2 (by rw [I.right]; exact hy)
      obtain ⟨l1, l2⟩ := hlip (ψ x) (ψ y) hx' (I.le_inv hxy) hy'
      have m1 := (I.map_le _ _).1 l1
      have m2 := (I.map_le _ _).1 l2
      rw [I.map_neg, I.map_mul, I.map_sub, I.map_sub, I.right, I.right] at m1
      rw [I.map_mul, I.map_sub, I.map_sub, I.right, I.right] at m2
      exact ⟨m1, m2⟩
  · rintro ⟨hT, a0, aT, v0, vT, p0, pT, hbound, hlip, hv, hp⟩
    have a0' : φ (a (ψ 0)) = 0 := a0
    have aT' : φ (a (ψ (φ T))) = 0 := aT
    have v0' : φ (v (ψ 0)) = 0 := v0
    have vT' : φ (v (ψ (φ T))) = 0 := vT
    have p0' : φ (p (ψ 0)) = 0 := p0
    have pT' : φ (p (ψ (φ T))) = φ D := pT
    rw [I.inv_zero] at a0' v0' p0'
    rw [I.left] at aT' vT' pT'
    refine ⟨I.of_nonneg hT, I.inj (a0'.trans I.map_zero.symm), I.inj (aT'.trans I.map_zero.symm),
      I.inj (v0'.trans I.map_zero.symm), I.inj (vT'.trans I.map_zero.symm),
      I.inj (p0'.trans I.map_zero.symm), I.inj pT', fun s hs0 hsT => ?_, fun x y hx hxy hy => ?_,
      (primitiveIn_iff I).2 hv, (primitiveIn_iff I).2 hp⟩
    · obtain ⟨b1, b2, b3, b4⟩ := hbound (φ s) (I.nonneg hs0) ((I.map_le _ _).1 hsT)
      simp only [I.left] at b1 b2 b3 b4
      refine ⟨(I.map_le _ _).2 ?_, (I.map_le _ _).2 b2, (I.map_le _ _).2 ?_, (I.map_le _ _).2 b4⟩
      · rw [I.map_neg]
        exact b1
      · rw [I.map_neg]
        exact b3
    · obtain ⟨l1, l2⟩ := hlip (φ x) (φ y) (I.nonneg hx) ((I.map_le _ _).1 hxy) ((I.map_le _ _).1 hy)
      simp only [I.left] at l1 l2
      constructor
      · apply (I.map_le _ _).2
        rw [I.map_neg, I.map_mul, I.map_sub, I.map_sub]
        exact l1
      · apply (I.map_le _ _).2
        rw [I.map_mul, I.map_sub, I.map_sub]
        exact l2

/-- `travels_isLeast` in any complete ordered field: `model` with the definitions folded. -/
theorem modelIn (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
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
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (D vMax aMax jMax r h c best : R)
    (hv : ¬ le vMax zero) (ha : ¬ le aMax zero) (hj : ¬ le jMax zero)
    (hr : le zero r) (hh : le zero h) (hc : le zero c)
    (hra : le (mul jMax r) aMax) (hhold : mul h (add aMax (neg (mul jMax r))) = zero)
    (hpeak : le (mul (mul jMax r) (add r h)) vMax)
    (hcruise : mul c (add vMax (neg (mul (mul jMax r) (add r h)))) = zero)
    (hD : mul (mul (mul jMax r) (add r h)) (add (add (add r r) h) c) = D)
    (hbest : best = add (add (add (add r r) (add r r)) (add h h)) c) :
    (∃ a v p, TravelsIn zero add mul neg le D vMax aMax jMax best a v p) ∧
      ∀ T a v p, TravelsIn zero add mul neg le D vMax aMax jMax T a v p → le best T := by
  obtain ⟨φ, ψ, I⟩ := Model.exists_same R zero one add mul neg le add_assoc add_comm add_zero add_neg
    mul_assoc mul_comm mul_one mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add
    mul_nonneg lub
  have hra' : φ jMax * φ r ≤ φ aMax := by
    have h1 := (I.map_le _ _).1 hra
    simp only [I.map_mul] at h1
    linarith
  have hhold' : φ h * (φ aMax - φ jMax * φ r) = 0 := by
    have h1 := congrArg φ hhold
    simp only [I.map_mul, I.map_add, I.map_neg, I.map_zero] at h1
    linear_combination h1
  have hpeak' : φ jMax * φ r * (φ r + φ h) ≤ φ vMax := by
    have h1 := (I.map_le _ _).1 hpeak
    simp only [I.map_mul, I.map_add] at h1
    linarith
  have hcruise' : φ c * (φ vMax - φ jMax * φ r * (φ r + φ h)) = 0 := by
    have h1 := congrArg φ hcruise
    simp only [I.map_mul, I.map_add, I.map_neg, I.map_zero] at h1
    linear_combination h1
  have hD' : φ jMax * φ r * (φ r + φ h) * (2 * φ r + φ h + φ c) = φ D := by
    have h1 := congrArg φ hD
    simp only [I.map_mul, I.map_add] at h1
    linear_combination h1
  have hbest' : φ best = 4 * φ r + 2 * φ h + φ c := by
    have h1 := congrArg φ hbest
    simp only [I.map_add] at h1
    linear_combination h1
  obtain ⟨⟨a, v, p, hatt⟩, hleast⟩ := travels_isLeast (I.pos hv) (I.pos ha) (I.pos hj)
    (I.nonneg hr) (I.nonneg hh) (I.nonneg hc) hra' hhold' hpeak' hcruise' hD'
  refine ⟨⟨fun x => ψ (a (φ x)), fun x => ψ (v (φ x)), fun x => ψ (p (φ x)), ?_⟩,
    fun T a v p ht => ?_⟩
  · apply (travelsIn_iff I).2
    have ea : (fun x => φ (ψ (a (φ (ψ x))))) = a := funext fun x => by rw [I.right, I.right]
    have ev : (fun x => φ (ψ (v (φ (ψ x))))) = v := funext fun x => by rw [I.right, I.right]
    have ep : (fun x => φ (ψ (p (φ (ψ x))))) = p := funext fun x => by rw [I.right, I.right]
    show Travels (φ D) (φ vMax) (φ aMax) (φ jMax) (φ best) (fun x => φ (ψ (a (φ (ψ x)))))
      (fun x => φ (ψ (v (φ (ψ x))))) (fun x => φ (ψ (p (φ (ψ x)))))
    rw [ea, ev, ep, hbest']
    exact hatt
  · have h1 := hleast _ _ _ _ ((travelsIn_iff I).1 ht)
    apply (I.map_le _ _).2
    rw [hbest']
    exact h1

/-- **The theorem that is translated to AnTT:** `travels_isLeast` in any complete ordered field `R`, with every
definition written out. Read `add x (neg y)` as `x - y`, `¬ le x zero` as `0 < x`, and `r + r + (r + r) +
(h + h) + c` as `4 r + 2 h + c`.

The first part of the conclusion says that some acceleration `a`, with velocity `v` and position `p`, moves
the axis by `D` from rest to rest in the time `best` within the limits. The second says that no motion within
the limits does it sooner. `v` is tied to `a`, and `p` to `v`, by the order alone: between any two times, `v`
changes by at least the least and at most the greatest value of `a` there, times the time between them. -/
theorem model (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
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
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (D vMax aMax jMax r h c best : R)
    (hv : ¬ le vMax zero) (ha : ¬ le aMax zero) (hj : ¬ le jMax zero)
    (hr : le zero r) (hh : le zero h) (hc : le zero c)
    (hra : le (mul jMax r) aMax) (hhold : mul h (add aMax (neg (mul jMax r))) = zero)
    (hpeak : le (mul (mul jMax r) (add r h)) vMax)
    (hcruise : mul c (add vMax (neg (mul (mul jMax r) (add r h)))) = zero)
    (hD : mul (mul (mul jMax r) (add r h)) (add (add (add r r) h) c) = D)
    (hbest : best = add (add (add (add r r) (add r r)) (add h h)) c) :
    (∃ a v p : R → R,
      le zero best ∧ a zero = zero ∧ a best = zero ∧ v zero = zero ∧ v best = zero ∧
      p zero = zero ∧ p best = D ∧
      (∀ s, le zero s → le s best →
        le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
      (∀ x y, le zero x → le x y → le y best →
        le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
        le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y best →
        ∀ m M, (∀ s, le x s → le s y → le m (a s) ∧ le (a s) M) →
          le (mul m (add y (neg x))) (add (v y) (neg (v x))) ∧
          le (add (v y) (neg (v x))) (mul M (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y best →
        ∀ m M, (∀ s, le x s → le s y → le m (v s) ∧ le (v s) M) →
          le (mul m (add y (neg x))) (add (p y) (neg (p x))) ∧
          le (add (p y) (neg (p x))) (mul M (add y (neg x))))) ∧
    ∀ (T : R) (a v p : R → R),
      (le zero T ∧ a zero = zero ∧ a T = zero ∧ v zero = zero ∧ v T = zero ∧
      p zero = zero ∧ p T = D ∧
      (∀ s, le zero s → le s T →
        le (neg aMax) (a s) ∧ le (a s) aMax ∧ le (neg vMax) (v s) ∧ le (v s) vMax) ∧
      (∀ x y, le zero x → le x y → le y T →
        le (neg (mul jMax (add y (neg x)))) (add (a y) (neg (a x))) ∧
        le (add (a y) (neg (a x))) (mul jMax (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y T →
        ∀ m M, (∀ s, le x s → le s y → le m (a s) ∧ le (a s) M) →
          le (mul m (add y (neg x))) (add (v y) (neg (v x))) ∧
          le (add (v y) (neg (v x))) (mul M (add y (neg x)))) ∧
      (∀ x y, le zero x → le x y → le y T →
        ∀ m M, (∀ s, le x s → le s y → le m (v s) ∧ le (v s) M) →
          le (mul m (add y (neg x))) (add (p y) (neg (p x))) ∧
          le (add (p y) (neg (p x))) (mul M (add y (neg x))))) →
      le best T :=
  modelIn R zero one add mul neg le add_assoc add_comm add_zero add_neg mul_assoc mul_comm mul_one
    mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add mul_nonneg lub
    D vMax aMax jMax r h c best hv ha hj hr hh hc hra hhold hpeak hcruise hD hbest

end Field

end Trajectories.PositionJerk1D
