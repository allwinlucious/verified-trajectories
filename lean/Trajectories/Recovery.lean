/-
spec/limits-and-durations.md, sections 2 to 4, with a jerk limit: a current state outside the limits, the
minimum duration and the discrete duration.

Limits differ by direction: `vMin ≤ v ≤ vMax`, `aMin ≤ a ≤ aMax`, jerk at most `j`. A motion is its
acceleration `a` on `[0, T]`, with velocity `vel v0 a`.
-/
import Trajectories.Durations
import Trajectories.PositionJerkState1D
import Trajectories.Velocity1D

namespace Trajectories.Recovery

open MeasureTheory intervalIntegral Set
open Trajectories.Durations
open PositionJerk1D (velocity continuousOn_of_jerk integrableOn_segment)
open PositionJerkState1D (vel)

/-- Limits per direction. Both ranges contain zero inside them. -/
structure Limits where
  vMin : ℝ
  vMax : ℝ
  aMin : ℝ
  aMax : ℝ
  j : ℝ
  vMin_neg : vMin < 0
  vMax_pos : 0 < vMax
  aMin_neg : aMin < 0
  aMax_pos : 0 < aMax
  j_pos : 0 < j

variable {L : Limits} {D v0 a0 vf af T tMin δ : ℝ} {a : ℝ → ℝ}

/-- Velocity reached by taking the acceleration to zero at full jerk. -/
noncomputable def settled (L : Limits) (v x : ℝ) : ℝ := v + x * |x| / (2 * L.j)

/-- A state from which the limits can be kept. -/
def Within (L : Limits) (v x : ℝ) : Prop :=
  x ∈ Icc L.aMin L.aMax ∧ v ∈ Icc L.vMin L.vMax ∧ settled L v x ∈ Icc L.vMin L.vMax

/-- The jerk limit on `[0, T]`. -/
def Jerk (j T : ℝ) (a : ℝ → ℝ) : Prop := ∀ s ∈ Icc 0 T, ∀ t ∈ Icc 0 T, |a t - a s| ≤ j * |t - s|

/-- A recovery of duration `T` from `(v0, a0)`: conditions 1 to 4 of the spec. -/
structure Recovers (L : Limits) (v0 a0 T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  jerk : Jerk L.j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc (min L.aMin (a0 + L.j * t)) (max L.aMax (a0 - L.j * t))
  vel_bound : ∀ t ∈ Icc 0 T, vel v0 a t ∈
    Icc (min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j))) (max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)))
  ends : Within L (vel v0 a T) (a T)

/-- A motion within the limits from `(v0, a0)` to `(vf, af)` over the signed distance `D`. -/
structure Motion (L : Limits) (D v0 a0 vf af T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  acc_end : a T = af
  jerk : Jerk L.j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc L.aMin L.aMax
  vel_bound : ∀ t ∈ Icc 0 T, vel v0 a t ∈ Icc L.vMin L.vMax
  vel_end : vel v0 a T = vf
  displacement : (∫ t in (0)..T, vel v0 a t) = D

/-! ### Joining pieces -/

/-- `b` for a time `T1`, then `c`. -/
noncomputable def glue (T1 : ℝ) (b c : ℝ → ℝ) (t : ℝ) : ℝ := if t ≤ T1 then b t else c (t - T1)

section Glue

variable {T1 T2 j : ℝ} {b c : ℝ → ℝ}

private lemma glue_left {t : ℝ} (ht : t ≤ T1) : glue T1 b c t = b t := ite_eq_left ht

private lemma glue_right (e : b T1 = c 0) {t : ℝ} (ht : T1 ≤ t) : glue T1 b c t = c (t - T1) := by
  unfold glue
  split_ifs with h
  · rw [le_antisymm h ht, sub_self, e]
  · rfl

private lemma glue_jerk (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hb : Jerk j T1 b) (hc : Jerk j T2 c)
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

private lemma glue_vel_right (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hj : 0 ≤ j) (hb : Jerk j T1 b)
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
private lemma glue_forall (h1 : 0 ≤ T1) (h2 : 0 ≤ T2) (hj : 0 ≤ j) (hb : Jerk j T1 b)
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
structure Piece (L : Limits) (v x w y T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  start : a 0 = x
  stop : a T = y
  jerk : Jerk L.j T a
  within : ∀ t ∈ Icc 0 T, a t ∈ Icc L.aMin L.aMax ∧ vel v a t ∈ Icc L.vMin L.vMax
  vel_end : vel v a T = w

lemma Piece.join {v x w y u z T1 T2 : ℝ} {b c : ℝ → ℝ} (h : Piece L v x w y T1 b)
    (k : Piece L w y u z T2 c) :
    Piece L v x u z (T1 + T2) (glue T1 b c) ∧
      (∫ t in (0)..(T1 + T2), vel v (glue T1 b c) t) =
        (∫ t in (0)..T1, vel v b t) + ∫ t in (0)..T2, vel w c t := by
  have e : b T1 = c 0 := h.stop.trans k.start.symm
  have h1 := h.time_nonneg
  have h2 := k.time_nonneg
  have hj := L.j_pos.le
  have jerk := glue_jerk h1 h2 h.jerk k.jerk e
  have right : ∀ t ∈ Icc T1 (T1 + T2), vel v (glue T1 b c) t = vel w c (t - T1) := fun t ht => by
    rw [glue_vel_right h1 h2 hj h.jerk k.jerk e ht, h.vel_end]
  have endT : T1 + T2 ∈ Icc T1 (T1 + T2) := ⟨le_add_of_nonneg_right h2, le_rfl⟩
  refine ⟨⟨add_nonneg h1 h2, (glue_left h1).trans h.start, ?_, jerk, ?_, ?_⟩, ?_⟩
  · rw [glue_right e endT.1, add_sub_cancel_left, k.stop]
  · refine glue_forall h1 h2 hj h.jerk k.jerk e
      (P := fun v a => a ∈ Icc L.aMin L.aMax ∧ v ∈ Icc L.vMin L.vMax) h.within ?_
    rw [h.vel_end]
    exact k.within
  · rw [right _ endT, add_sub_cancel_left, k.vel_end]
  · have cv : ContinuousOn (vel v (glue T1 b c)) (Icc 0 (T1 + T2)) :=
      continuousOn_const.add (PositionJerk1D.continuousOn_velocity
        (continuousOn_of_jerk hj jerk) (add_nonneg h1 h2))
    rw [← integral_add_adjacent_intervals
      (integrableOn_segment cv le_rfl h1 (le_add_of_nonneg_right h2))
      (integrableOn_segment cv h1 (le_add_of_nonneg_right h2) le_rfl)]
    congr 1
    · refine integral_congr fun t ht => ?_
      rw [uIcc_of_le h1] at ht
      exact glue_vel_left ht.1 ht.2 v
    · rw [integral_congr (g := fun t => vel w c (t - T1)) fun t ht =>
        right t (uIcc_of_le endT.1 ▸ ht), intervalIntegral.integral_comp_sub_right, sub_self,
        add_sub_cancel_left]

/-! ### The pieces -/

/-- Linear acceleration from `x` with jerk `m`. -/
lemma vel_linear (v x m t : ℝ) : vel v (fun s => x + m * s) t = v + x * t + m * t ^ 2 / 2 := by
  rw [vel, velocity, intervalIntegral.integral_add intervalIntegrable_const
    ((by fun_prop : Continuous fun s : ℝ => m * s).intervalIntegrable _ _),
    intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_id, smul_eq_mul]
  ring

/-- Take the acceleration `x` to zero at full jerk: velocity goes monotonically to `settled v x`. -/
lemma ramp_down (L : Limits) (v x : ℝ) :
    ∃ a, a 0 = x ∧ a (|x| / L.j) = 0 ∧ Jerk L.j (|x| / L.j) a ∧
      (∀ t ∈ Icc 0 (|x| / L.j), a t ∈ uIcc 0 x ∧ vel v a t ∈ uIcc v (settled L v x)) ∧
      vel v a (|x| / L.j) = settled L v x := by
  have hj := L.j_pos
  set R := |x| / L.j with hR
  have R0 : 0 ≤ R := div_nonneg (abs_nonneg _) hj.le
  obtain ⟨m, hm, hx⟩ : ∃ m, |m| = L.j ∧ x + m * R = 0 := by
    rcases le_total 0 x with s | s
    · refine ⟨-L.j, by rw [abs_neg, abs_of_pos hj], ?_⟩
      rw [hR, abs_of_nonneg s]; field_simp; ring
    · refine ⟨L.j, abs_of_pos hj, ?_⟩
      rw [hR, abs_of_nonpos s]; field_simp; ring
  have xe : x = -(m * R) := by linarith
  have se : settled L v x = v + x * R / 2 := by
    rw [settled, hR]; field_simp
  have ve : vel v (fun s => x + m * s) R = settled L v x := by
    rw [vel_linear, se, xe]; ring
  refine ⟨fun s => x + m * s, by simp, hx, fun s _ t _ => ?_, fun t ht => ?_, ve⟩
  · rw [show x + m * t - (x + m * s) = m * (t - s) by ring, abs_mul, hm]
  obtain ⟨t0, tR⟩ := ht
  have acc : x + m * t = -(m * (R - t)) := by rw [xe]; ring
  have vt : vel v (fun s => x + m * s) t = v + x * t - x * t ^ 2 / (2 * R) := by
    rcases R0.eq_or_lt with e | pos
    · have t00 : t = 0 := le_antisymm (e ▸ tR) t0
      simp [t00, vel, velocity]
    rw [vel_linear]
    have : m = -x / R := by rw [eq_div_iff pos.ne']; linarith
    rw [this]; field_simp; ring
  have frac : vel v (fun s => x + m * s) t = v + x * R / 2 * (1 - ((R - t) / R) ^ 2) := by
    rcases R0.eq_or_lt with e | pos
    · have t00 : t = 0 := le_antisymm (e ▸ tR) t0
      simp [t00, vel, velocity, ← e]
    rw [vt]; field_simp; ring
  have u1 : (R - t) / R ∈ Icc (0 : ℝ) 1 :=
    ⟨div_nonneg (sub_nonneg.mpr tR) R0, div_le_one_of_le₀ (by linarith) R0⟩
  have u2 : 1 - ((R - t) / R) ^ 2 ∈ Icc (0 : ℝ) 1 :=
    ⟨sub_nonneg.mpr (pow_le_one₀ u1.1 u1.2), sub_le_self _ (sq_nonneg _)⟩
  have scaled {p q k : ℝ} (hk : k ∈ Icc (0 : ℝ) 1) : p + (q - p) * k ∈ uIcc p q := by
    rw [mem_uIcc]
    rcases le_total p q with s | s
    · left; constructor <;> nlinarith [hk.1, hk.2, mul_nonneg (sub_nonneg.mpr s) hk.1,
        mul_le_of_le_one_right (sub_nonneg.mpr s) hk.2]
    · right; constructor <;> nlinarith [hk.1, hk.2, mul_nonneg (sub_nonneg.mpr s) hk.1,
        mul_le_of_le_one_right (sub_nonneg.mpr s) hk.2]
  refine ⟨?_, ?_⟩
  · have : x + m * t = 0 + (x - 0) * ((R - t) / R) := by
      rcases R0.eq_or_lt with e | pos
      · have t00 : t = 0 := le_antisymm (e ▸ tR) t0
        have x0 : x = 0 := by rw [xe, ← e]; ring
        simp [t00, x0]
      have : m = -x / R := by rw [eq_div_iff pos.ne']; linarith
      rw [this]; field_simp; ring
    change x + m * t ∈ uIcc 0 x
    rw [this]; exact scaled u1
  · rw [frac, show x * R / 2 = settled L v x - v by rw [se]; ring]
    exact scaled u2

/-- Add the acceleration `y` from zero at full jerk: velocity goes monotonically up by `y |y| / (2 j)`. -/
private lemma ramp_up (L : Limits) (w y : ℝ) :
    ∃ a, a 0 = 0 ∧ a (|y| / L.j) = y ∧ Jerk L.j (|y| / L.j) a ∧
      (∀ t ∈ Icc 0 (|y| / L.j), a t ∈ uIcc 0 y ∧
        vel w a t ∈ uIcc w (w + y * |y| / (2 * L.j))) ∧
      vel w a (|y| / L.j) = w + y * |y| / (2 * L.j) := by
  have hj := L.j_pos
  set R := |y| / L.j with hR
  have R0 : 0 ≤ R := div_nonneg (abs_nonneg _) hj.le
  obtain ⟨m, hm, ye⟩ : ∃ m, |m| = L.j ∧ m * R = y := by
    rcases le_total 0 y with s | s
    · refine ⟨L.j, abs_of_pos hj, ?_⟩
      rw [hR, abs_of_nonneg s]; field_simp
    · refine ⟨-L.j, by rw [abs_neg, abs_of_pos hj], ?_⟩
      rw [hR, abs_of_nonpos s]; field_simp
  have ve (t : ℝ) : vel w (fun s => 0 + m * s) t = w + m * t ^ 2 / 2 := by
    rw [vel_linear]; ring
  have se : w + y * |y| / (2 * L.j) = w + y * R / 2 := by rw [hR]; field_simp
  have scaled {p q k : ℝ} (hk : k ∈ Icc (0 : ℝ) 1) : p + (q - p) * k ∈ uIcc p q := by
    rw [mem_uIcc]
    rcases le_total p q with s | s
    · left; constructor <;> nlinarith [hk.1, hk.2, mul_nonneg (sub_nonneg.mpr s) hk.1,
        mul_le_of_le_one_right (sub_nonneg.mpr s) hk.2]
    · right; constructor <;> nlinarith [hk.1, hk.2, mul_nonneg (sub_nonneg.mpr s) hk.1,
        mul_le_of_le_one_right (sub_nonneg.mpr s) hk.2]
  refine ⟨fun s => 0 + m * s, by ring, by change 0 + m * R = y; rw [zero_add, ye], fun s _ t _ => ?_, fun t ht => ?_, ?_⟩
  · rw [show 0 + m * t - (0 + m * s) = m * (t - s) by ring, abs_mul, hm]
  · obtain ⟨t0, tR⟩ := ht
    have u1 : t / R ∈ Icc (0 : ℝ) 1 := ⟨div_nonneg t0 R0, div_le_one_of_le₀ tR R0⟩
    have zero (e : 0 = R) : t = 0 := le_antisymm (e ▸ tR) t0
    refine ⟨?_, ?_⟩
    · have : 0 + m * t = 0 + (y - 0) * (t / R) := by
        rcases R0.eq_or_lt with e | pos
        · simp [zero e]
        rw [← ye]; field_simp; ring
      change 0 + m * t ∈ uIcc 0 y
      rw [this]; exact scaled u1
    · have : vel w (fun s => 0 + m * s) t =
          w + (w + y * |y| / (2 * L.j) - w) * (t / R) ^ 2 := by
        rcases R0.eq_or_lt with e | pos
        · simp [zero e, vel, velocity]
        rw [ve, se, ← ye]; field_simp; ring
      rw [this]
      exact scaled ⟨sq_nonneg _, pow_le_one₀ u1.1 u1.2⟩
  · rw [ve, se, ← ye]; ring

/-- Change the velocity from `w` to `w'` monotonically, starting and ending at zero acceleration, with the full
acceleration of that direction. -/
lemma change_fast (L : Limits) (w w' : ℝ) :
    ∃ a, 0 ≤ Position1D.tStar |w' - w| (if w ≤ w' then L.aMax else -L.aMin) L.j ∧ a 0 = 0 ∧
      a (Position1D.tStar |w' - w| (if w ≤ w' then L.aMax else -L.aMin) L.j) = 0 ∧
      Jerk L.j (Position1D.tStar |w' - w| (if w ≤ w' then L.aMax else -L.aMin) L.j) a ∧
      (∀ t ∈ Icc 0 (Position1D.tStar |w' - w| (if w ≤ w' then L.aMax else -L.aMin) L.j),
        a t ∈ Icc L.aMin L.aMax ∧ vel w a t ∈ uIcc w w') ∧
      vel w a (Position1D.tStar |w' - w| (if w ≤ w' then L.aMax else -L.aMin) L.j) = w' := by
  set A := if w ≤ w' then L.aMax else -L.aMin with hA
  have A0 : 0 < A := by
    rw [hA]; split_ifs
    · exact L.aMax_pos
    · exact neg_pos.mpr L.aMin_neg
  obtain ⟨σ, hσ, e⟩ : ∃ σ : ℝ, (σ = 1 ∧ A = L.aMax ∨ σ = -1 ∧ A = -L.aMin) ∧ w' - w = σ * |w' - w| := by
    rcases le_or_gt w w' with s | s
    · exact ⟨1, Or.inl ⟨rfl, by rw [hA, ite_eq_left s]⟩, by rw [abs_of_nonneg (sub_nonneg.mpr s), one_mul]⟩
    · exact ⟨-1, Or.inr ⟨rfl, by rw [hA, ite_eq_right (not_le.mpr s)]⟩,
        by rw [abs_of_neg (sub_neg.mpr s)]; ring⟩
  have σ1 : |σ| = 1 := by rcases hσ with ⟨h, _⟩ | ⟨h, _⟩ <;> simp [h]
  obtain ⟨R0, f0, fR, fb, fj, fi⟩ := Position1D.moves_profile (abs_nonneg (w' - w)) A0 L.j_pos
  set R := Position1D.tStar |w' - w| A L.j
  set f := Position1D.profile A L.j R with hf
  have cf : Continuous f := Position1D.profile_continuous _ _ _
  have pos (t) (ht : t ∈ Icc 0 R) : 0 ≤ f t :=
    le_min A0.le (le_min (mul_nonneg L.j_pos.le ht.1) (mul_nonneg L.j_pos.le (sub_nonneg.mpr ht.2)))
  have vv (t : ℝ) : vel w (fun s => σ * f s) t = w + σ * ∫ s in (0)..t, f s := by
    rw [vel, velocity, intervalIntegral.integral_const_mul]
  have last : vel w (fun s => σ * f s) R = w' := by rw [vv, fi, ← e]; ring
  refine ⟨fun s => σ * f s, R0, by simp [f0], by simp [fR], fun x hx y hy => ?_,
    fun t ht => ⟨?_, ?_⟩, last⟩
  · rw [← mul_sub, abs_mul, σ1, one_mul]
    exact fj x hx y hy
  · have b := (le_abs_self _).trans (fb t ht)
    have b0 := pos t ht
    rcases hσ with ⟨h, g⟩ | ⟨h, g⟩ <;> rw [h] <;> rw [g] at b
    · exact ⟨by linarith [L.aMin_neg], by linarith⟩
    · exact ⟨by linarith, by linarith [L.aMax_pos]⟩
  · have lo : 0 ≤ ∫ s in (0)..t, f s :=
      integral_nonneg ht.1 fun s hs => pos s (Icc_subset_Icc le_rfl ht.2 hs)
    have hi : (∫ s in (0)..t, f s) ≤ |w' - w| := by
      rw [← fi, ← integral_add_adjacent_intervals (cf.intervalIntegrable 0 t)
        (cf.intervalIntegrable t R)]
      exact le_add_of_nonneg_right
        (integral_nonneg ht.2 fun s hs => pos s (Icc_subset_Icc ht.1 le_rfl hs))
    rw [vv, mem_uIcc]
    rcases hσ with ⟨h, _⟩ | ⟨h, _⟩ <;> rw [h] at e ⊢
    · left; constructor <;> linarith
    · right; constructor <;> linarith

private lemma change (L : Limits) (w w' : ℝ) :
    ∃ R a, 0 ≤ R ∧ a 0 = 0 ∧ a R = 0 ∧ Jerk L.j R a ∧
      (∀ t ∈ Icc 0 R, a t ∈ Icc L.aMin L.aMax ∧ vel w a t ∈ uIcc w w') ∧ vel w a R = w' :=
  ⟨_, change_fast L w w'⟩

lemma uIcc_within {p q lo hi x : ℝ} (hp : p ∈ Icc lo hi) (hq : q ∈ Icc lo hi)
    (hx : x ∈ uIcc p q) : x ∈ Icc lo hi := by
  rcases mem_uIcc.mp hx with ⟨a, b⟩ | ⟨a, b⟩
  · exact ⟨hp.1.trans a, b.trans hq.2⟩
  · exact ⟨hq.1.trans a, b.trans hp.2⟩

/-! ### After a recovery every long enough duration is feasible -/

/-- **From a state within the limits to a valid target, every long enough duration has a motion:** take the
acceleration off, stop, wait, cover the remaining distance from rest, and add `af`. The target needs
`af ∈ [aMin, aMax]`, `vf` and `vf - af |af| / (2 j)` in `[vMin, vMax]`. -/
theorem eventually_motion (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax)
    (hvf : vf ∈ Icc L.vMin L.vMax) (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D : ℝ) :
    ∃ B, ∀ T ≥ B, ∃ a, Motion L D v0 a0 vf af T a := by
  obtain ⟨hx, hv, hs⟩ := h
  set w0 := settled L v0 a0 with hw0
  set wf := vf - af * |af| / (2 * L.j) with hwfe
  have v00 : (0 : ℝ) ∈ Icc L.vMin L.vMax := ⟨L.vMin_neg.le, L.vMax_pos.le⟩
  have a00 : (0 : ℝ) ∈ Icc L.aMin L.aMax := ⟨L.aMin_neg.le, L.aMax_pos.le⟩
  obtain ⟨b1, s1, e1, j1, w1, l1⟩ := ramp_down L v0 a0
  have p1 : Piece L v0 a0 w0 0 (|a0| / L.j) b1 :=
    ⟨div_nonneg (abs_nonneg _) L.j_pos.le, s1, e1, j1, fun t ht =>
      ⟨uIcc_within a00 hx (w1 t ht).1, uIcc_within hv hs (w1 t ht).2⟩, l1⟩
  obtain ⟨R2, b2, r2, s2, e2, j2, w2, l2⟩ := change L w0 0
  have p2 : Piece L w0 0 0 0 R2 b2 :=
    ⟨r2, s2, e2, j2, fun t ht => ⟨(w2 t ht).1, uIcc_within hs v00 (w2 t ht).2⟩, l2⟩
  obtain ⟨R5, b5, r5, s5, e5, j5, w5, l5⟩ := change L 0 wf
  have p5 : Piece L 0 0 wf 0 R5 b5 :=
    ⟨r5, s5, e5, j5, fun t ht => ⟨(w5 t ht).1, uIcc_within v00 hwf (w5 t ht).2⟩, l5⟩
  obtain ⟨b6, s6, e6, j6, w6, l6⟩ := ramp_up L wf af
  have vfe : wf + af * |af| / (2 * L.j) = vf := by rw [hwfe]; ring
  have p6 : Piece L wf 0 vf af (|af| / L.j) b6 :=
    ⟨div_nonneg (abs_nonneg _) L.j_pos.le, s6, e6, j6, fun t ht =>
      ⟨uIcc_within a00 haf (w6 t ht).1, uIcc_within hwf (vfe.symm ▸ hvf) (w6 t ht).2⟩,
      l6.trans vfe⟩
  -- The distance left for the rest-to-rest part does not depend on the waiting time.
  set d := D - (∫ t in (0)..(|a0| / L.j), vel v0 b1 t) - (∫ t in (0)..R2, vel w0 b2 t) -
    (∫ t in (0)..R5, vel 0 b5 t) - ∫ t in (0)..(|af| / L.j), vel wf b6 t with hd
  set V := min L.vMax (-L.vMin) with hV
  set A := min L.aMax (-L.aMin) with hA
  have V0 : 0 < V := lt_min L.vMax_pos (neg_pos.mpr L.vMin_neg)
  have A0 : 0 < A := lt_min L.aMax_pos (neg_pos.mpr L.aMin_neg)
  obtain ⟨b4, m4⟩ := PositionJerkState1D.exists_motion (D := d) (v0 := 0) (vf := 0) (vMax := V)
    (aMax := A) (jMax := L.j) V0 A0 L.j_pos (by simpa using V0.le) (by simpa using V0.le)
  set R4 := PositionJerkState1D.tStar d 0 0 V A L.j
  have p4 : Piece L 0 0 0 0 R4 b4 := by
    refine ⟨m4.time_nonneg, m4.acc_start, m4.acc_end, m4.jerk_bound, fun t ht => ?_, m4.vel_end⟩
    obtain ⟨a1, a2⟩ := abs_le.mp (m4.acc_bound t ht)
    obtain ⟨c1, c2⟩ := abs_le.mp (m4.vel_bound t ht)
    exact ⟨⟨le_trans (by linarith [min_le_right L.aMax (-L.aMin)]) a1, a2.trans (min_le_left _ _)⟩,
      ⟨le_trans (by linarith [min_le_right L.vMax (-L.vMin)]) c1, c2.trans (min_le_left _ _)⟩⟩
  refine ⟨|a0| / L.j + R2 + R4 + R5 + |af| / L.j, fun T hT => ?_⟩
  set W := T - (|a0| / L.j + R2 + R4 + R5 + |af| / L.j) with hW
  have p3 : Piece L 0 0 0 0 W (fun _ => 0) := by
    refine ⟨sub_nonneg.mpr hT, rfl, rfl, fun _ _ _ _ => ?_, fun t _ => ?_, ?_⟩
    · simpa using mul_nonneg L.j_pos.le (abs_nonneg _)
    · exact ⟨a00, by simpa [vel, velocity] using v00⟩
    · simp [vel, velocity]
  have i3 : (∫ t in (0)..W, vel 0 (fun _ => 0) t) = 0 := by simp [vel, velocity]
  obtain ⟨q2, d2⟩ := p1.join p2
  obtain ⟨q3, d3⟩ := q2.join p3
  obtain ⟨q4, d4⟩ := q3.join p4
  obtain ⟨q5, d5⟩ := q4.join p5
  obtain ⟨q6, d6⟩ := q5.join p6
  have total : |a0| / L.j + R2 + W + R4 + R5 + |af| / L.j = T := by rw [hW]; ring
  have dist := d6.trans (by rw [d5, d4, d3, d2, i3, m4.displacement])
  rw [total] at q6 dist
  exact ⟨_, q6.time_nonneg, q6.start, q6.stop, q6.jerk, fun t ht => (q6.within t ht).1,
    fun t ht => (q6.within t ht).2, q6.vel_end, dist.trans (by rw [hd]; ring)⟩

/-! ### A recovery exists -/

/-- **A recovery satisfying conditions 1 to 4 always exists:** take the acceleration off at full jerk, then
stop. It ends at rest. -/
theorem exists_recovery (L : Limits) (v0 a0 : ℝ) :
    ∃ T a, Recovers L v0 a0 T a ∧ vel v0 a T = 0 ∧ a T = 0 := by
  have hj := L.j_pos
  set w0 := settled L v0 a0 with hw0
  set lo := min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j)) with hlo
  set hi := max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)) with hhi
  set R1 := |a0| / L.j with hR1
  have r1 : 0 ≤ R1 := div_nonneg (abs_nonneg _) hj.le
  have q0 (x : ℝ) : 0 ≤ x ^ 2 / (2 * L.j) := div_nonneg (sq_nonneg _) (by linarith)
  have m00 : (0 : ℝ) ∈ Icc lo hi :=
    ⟨(min_le_left _ _).trans L.vMin_neg.le, L.vMax_pos.le.trans (le_max_left _ _)⟩
  have mv : v0 ∈ Icc lo hi :=
    ⟨(min_le_right _ _).trans (sub_le_self _ (q0 _)),
      (le_add_of_nonneg_right (q0 _)).trans (le_max_right _ _)⟩
  have mw : w0 ∈ Icc lo hi := by
    rcases le_total 0 a0 with s | s
    · have e : w0 = v0 + max a0 0 ^ 2 / (2 * L.j) := by
        rw [hw0, settled, abs_of_nonneg s, max_eq_left s]; ring
      exact ⟨mv.1.trans (e ▸ le_add_of_nonneg_right (q0 _)), e ▸ le_max_right _ _⟩
    · have e : w0 = v0 - max (-a0) 0 ^ 2 / (2 * L.j) := by
        rw [hw0, settled, abs_of_nonpos s, max_eq_left (neg_nonneg.mpr s)]; ring
      exact ⟨e ▸ min_le_right _ _, (e ▸ sub_le_self _ (q0 _) : w0 ≤ v0).trans mv.2⟩
  obtain ⟨b1, s1, e1, j1, w1, l1⟩ := ramp_down L v0 a0
  rw [← hR1] at e1 j1 w1 l1
  obtain ⟨R2, b2, r2, s2, e2, j2, w2, l2⟩ := change L w0 0
  have e : b1 R1 = b2 0 := e1.trans s2.symm
  have jerk := glue_jerk r1 r2 j1 j2 e
  have mem : R1 + R2 ∈ Icc R1 (R1 + R2) := ⟨le_add_of_nonneg_right r2, le_rfl⟩
  have vend : vel v0 (glue R1 b1 b2) (R1 + R2) = 0 := by
    rw [glue_vel_right r1 r2 hj.le j1 j2 e mem, l1, add_sub_cancel_left, l2]
  have aend : glue R1 b1 b2 (R1 + R2) = 0 := by
    rw [glue_right e mem.1, add_sub_cancel_left, e2]
  refine ⟨R1 + R2, _, ⟨add_nonneg r1 r2, (glue_left r1).trans s1, jerk, fun t ht => ?_, ?_, ?_⟩,
    vend, aend⟩
  · rcases le_total t R1 with l | l
    · rw [glue_left l]
      have m := (w1 t ⟨ht.1, l⟩).1
      have far := j1 t ⟨ht.1, l⟩ R1 ⟨r1, le_rfl⟩
      rw [e1, zero_sub, abs_neg, abs_of_nonneg (sub_nonneg.mpr l)] at far
      have jr : L.j * R1 = |a0| := by rw [hR1]; field_simp
      obtain ⟨f1, f2⟩ := abs_le.mp far
      rcases le_total 0 a0 with s | s
      · rw [uIcc_of_le s] at m
        rw [abs_of_nonneg s] at jr
        refine ⟨(min_le_left _ _).trans (L.aMin_neg.le.trans m.1), le_max_of_le_right ?_⟩
        linarith
      · rw [uIcc_of_ge s] at m
        rw [abs_of_nonpos s] at jr
        refine ⟨min_le_of_right_le ?_, m.2.trans (L.aMax_pos.le.trans (le_max_left _ _))⟩
        linarith
    · rw [glue_right e l]
      have m := (w2 (t - R1) ⟨sub_nonneg.mpr l, by linarith [ht.2]⟩).1
      exact ⟨(min_le_left _ _).trans m.1, m.2.trans (le_max_left _ _)⟩
  · refine glue_forall r1 r2 hj.le j1 j2 e (P := fun v _ => v ∈ Icc lo hi)
      (fun t ht => uIcc_within mv mw (w1 t ht).2) ?_
    rw [l1]
    exact fun t ht => uIcc_within mw m00 (w2 t ht).2
  · rw [vend, aend]
    have v00 : (0 : ℝ) ∈ Icc L.vMin L.vMax := ⟨L.vMin_neg.le, L.vMax_pos.le⟩
    exact ⟨⟨L.aMin_neg.le, L.aMax_pos.le⟩, v00, by simpa [settled] using v00⟩

/-! ### Closedness: the fastest recovery and the total duration are attained -/

/-- The parameters for which some motion meets closed conditions form a closed set. -/
private lemma closed_params {P : Type*} [TopologicalSpace P] {j M : ℝ} (hj : 0 < j)
    {T v : P → ℝ} (cT : Continuous T) (cv : Continuous v)
    {K : Set (P × ℝ × ℝ × ℝ)} (hK : IsClosed K)
    {E : Set (P × ℝ × ℝ × ℝ × ℝ)} (hE : IsClosed E) :
    IsClosed {p | ∃ a : ℝ → ℝ, 0 ≤ T p ∧ Jerk j (T p) a ∧ (∀ t ∈ Icc 0 (T p), |a t| ≤ M) ∧
      (∀ t ∈ Icc 0 (T p), (p, t, vel (v p) a t, a t) ∈ K) ∧
      (p, a 0, vel (v p) a (T p), a (T p), ∫ t in (0)..(T p), vel (v p) a t) ∈ E} := by
  open PositionJerkGeneral1D in
  let clip (T t : ℝ) := min (max t 0) T
  have mem {T} (hT : 0 ≤ T) (t) : clip T t ∈ Icc 0 T :=
    ⟨le_min (le_max_right ..) hT, min_le_right ..⟩
  have fix {T t} (ht : t ∈ Icc 0 T) : clip T t = t := by
    simp only [clip, max_eq_left ht.1, min_eq_left ht.2]
  let C := PositionJerkGeneral1D.controls M j
  have ev : Continuous fun q : C × ℝ => q.1.val q.2 := PositionJerkGeneral1D.eval_cont
  have vc : Continuous fun q : C × ℝ => velocity q.1.val q.2 :=
    continuous_parametric_primitive_of_continuous (f := fun a : C => a.val) ev
  have ic : Continuous fun q : C × ℝ => ∫ t in (0)..q.2, velocity q.1.val t :=
    continuous_parametric_primitive_of_continuous (f := fun a : C => velocity a.val) vc
  have dist (x : ℝ) (b : ℝ → ℝ) (hb : Continuous b) (t : ℝ) :
      (∫ s in (0)..t, vel x b s) = x * t + ∫ s in (0)..t, velocity b s := by
    have c : Continuous (velocity b) :=
      continuous_primitive (fun _ _ => hb.intervalIntegrable _ _) 0
    unfold vel
    rw [intervalIntegral.integral_add intervalIntegrable_const (c.intervalIntegrable _ _),
      intervalIntegral.integral_const, sub_zero, smul_eq_mul, mul_comm]
  have bc (b : C) : Continuous b.val := ev.comp (continuous_const.prodMk continuous_id)
  have pv : Continuous fun q : (C × P) × ℝ => vel (v q.1.2) q.1.1.val q.2 :=
    (cv.comp (continuous_snd.comp continuous_fst)).add
      (vc.comp ((continuous_fst.comp continuous_fst).prodMk continuous_snd))
  let S : Set (C × P) := {q | 0 ≤ T q.2 ∧
    (∀ t, (q.2, clip (T q.2) t, vel (v q.2) q.1.val (clip (T q.2) t),
      q.1.val (clip (T q.2) t)) ∈ K) ∧
    (q.2, q.1.val 0, vel (v q.2) q.1.val (T q.2), q.1.val (T q.2),
      v q.2 * T q.2 + ∫ t in (0)..(T q.2), velocity q.1.val t) ∈ E}
  have hS : IsClosed S := by
    have cTq : Continuous fun q : C × P => T q.2 := cT.comp continuous_snd
    have c1 : Continuous fun q : C × P => (q.1, T q.2) := continuous_fst.prodMk cTq
    simp only [S, ofPred_and, ofPred_forall]
    refine (isClosed_le continuous_const cTq).inter
      ((isClosed_iInter fun t => ?_).inter ?_)
    · have ct : Continuous fun q : C × P => clip (T q.2) t := by unfold clip; fun_prop
      exact hK.preimage (continuous_snd.prodMk (ct.prodMk
        ((pv.comp (continuous_id.prodMk ct)).prodMk (ev.comp (continuous_fst.prodMk ct)))))
    · refine hE.preimage (continuous_snd.prodMk
        ((ev.comp (continuous_fst.prodMk continuous_const)).prodMk
        ((pv.comp (continuous_id.prodMk cTq)).prodMk
        ((ev.comp c1).prodMk (((cv.comp continuous_snd).mul cTq).add (ic.comp c1))))))
  have eq : {p | ∃ a : ℝ → ℝ, 0 ≤ T p ∧ Jerk j (T p) a ∧ (∀ t ∈ Icc 0 (T p), |a t| ≤ M) ∧
      (∀ t ∈ Icc 0 (T p), (p, t, vel (v p) a t, a t) ∈ K) ∧
      (p, a 0, vel (v p) a (T p), a (T p), ∫ t in (0)..(T p), vel (v p) a t) ∈ E} =
      Prod.snd '' S := by
    ext p
    constructor
    · rintro ⟨a, hT, hjk, hM, hk, he⟩
      let b : C := ⟨a ∘ clip (T p), fun t => abs_le.mp (hM _ (mem hT t)),
        fun s t => (hjk _ (mem hT s) _ (mem hT t)).trans
          (mul_le_mul_of_nonneg_left ((abs_min_sub_min_le_max _ (T p) _ (T p)).trans
            (max_le (abs_max_sub_max_le_abs _ _ _) (by simp))) hj.le)⟩
      have same (t) (ht : t ∈ Icc 0 (T p)) : b.val t = a t := by simp [b, fix ht]
      have vb (t) (ht : t ∈ Icc 0 (T p)) : vel (v p) b.val t = vel (v p) a t := by
        unfold vel velocity
        rw [integral_congr (fun s hs => same s (Icc_subset_Icc le_rfl ht.2 (uIcc_of_le ht.1 ▸ hs)))]
      have endT : T p ∈ Icc 0 (T p) := ⟨hT, le_rfl⟩
      have it : v p * T p + (∫ t in (0)..(T p), velocity b.val t) =
          ∫ t in (0)..(T p), vel (v p) a t := by
        rw [← dist _ _ (bc b)]
        exact integral_congr fun t ht => vb t (uIcc_of_le hT ▸ ht)
      refine ⟨(b, p), ⟨hT, fun t => ?_, ?_⟩, rfl⟩
      · change (p, clip (T p) t, vel (v p) b.val (clip (T p) t), b.val (clip (T p) t)) ∈ K
        rw [vb _ (mem hT t), same _ (mem hT t)]
        exact hk _ (mem hT t)
      · change (p, b.val 0, vel (v p) b.val (T p), b.val (T p),
          v p * T p + ∫ t in (0)..(T p), velocity b.val t) ∈ E
        rw [it, vb _ endT, same _ endT, same 0 ⟨le_rfl, hT⟩]
        exact he
    · rintro ⟨⟨b, q⟩, ⟨hT, hk, he⟩, rfl⟩
      refine ⟨b.val, hT, fun s _ t _ => b.property.2 s t, fun t _ => abs_le.mpr (b.property.1 t),
        fun t ht => ?_, ?_⟩
      · simpa only [fix ht] using hk t
      · rw [dist _ _ (bc b)]
        exact he
  have : CompactSpace C := isCompact_iff_compactSpace.mp PositionJerkGeneral1D.compact_controls
  rw [eq]
  exact isClosedMap_snd_of_compactSpace S hS

private lemma cont_settled (L : Limits) : Continuous fun p : ℝ × ℝ => settled L p.1 p.2 := by
  unfold settled; fun_prop

/-- Every recovery, with its duration, distance covered and end state, forms a closed set. -/
private lemma closed_recoveries (L : Limits) (v0 a0 : ℝ) :
    IsClosed {p : ℝ × ℝ × ℝ × ℝ | ∃ a, Recovers L v0 a0 p.1 a ∧
      (∫ t in (0)..p.1, vel v0 a t) = p.2.1 ∧ vel v0 a p.1 = p.2.2.1 ∧ a p.1 = p.2.2.2} := by
  let M := |a0| - L.aMin + L.aMax
  let K : Set ((ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ) := {q |
    q.2.2.2 ∈ Icc (min L.aMin (a0 + L.j * q.2.1)) (max L.aMax (a0 - L.j * q.2.1)) ∧
    q.2.2.1 ∈ Icc (min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j)))
      (max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)))}
  let E : Set ((ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ × ℝ) := {q | q.2.1 = a0 ∧ q.2.2.1 = q.1.2.2.1 ∧
    q.2.2.2.1 = q.1.2.2.2 ∧ q.2.2.2.2 = q.1.2.1 ∧ q.2.2.2.1 ∈ Icc L.aMin L.aMax ∧
    q.2.2.1 ∈ Icc L.vMin L.vMax ∧ settled L q.2.2.1 q.2.2.2.1 ∈ Icc L.vMin L.vMax}
  have hK : IsClosed K := by
    simp only [K, mem_Icc, ofPred_and]
    refine IsClosed.inter (IsClosed.inter ?_ ?_) (IsClosed.inter ?_ ?_) <;>
      exact isClosed_le (by fun_prop) (by fun_prop)
  have hE : IsClosed E := by
    have cs : Continuous fun q : (ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ × ℝ => settled L q.2.2.1 q.2.2.2.1 :=
      (cont_settled L).comp (g := fun p => settled L p.1 p.2)
        (f := fun q : (ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ × ℝ => (q.2.2.1, q.2.2.2.1)) (by fun_prop) |> fun _ =>
      (cont_settled L).comp (by fun_prop : Continuous fun q : (ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ × ℝ =>
        (q.2.2.1, q.2.2.2.1))
    simp only [E, mem_Icc, ofPred_and]
    refine (isClosed_eq (by fun_prop) continuous_const).inter
      ((isClosed_eq (by fun_prop) (by fun_prop)).inter
      ((isClosed_eq (by fun_prop) (by fun_prop)).inter
      ((isClosed_eq (by fun_prop) (by fun_prop)).inter
      (((isClosed_le continuous_const (by fun_prop)).inter
        (isClosed_le (by fun_prop) continuous_const)).inter
      (((isClosed_le continuous_const (by fun_prop)).inter
        (isClosed_le (by fun_prop) continuous_const)).inter
      ((isClosed_le continuous_const cs).inter (isClosed_le cs continuous_const)))))))
  have h := closed_params (P := ℝ × ℝ × ℝ × ℝ) (M := M) (T := fun p => p.1) (v := fun _ => v0) L.j_pos
    continuous_fst continuous_const hK hE
  convert h using 1
  ext p
  constructor
  · rintro ⟨a, r, d, v, x⟩
    refine ⟨a, r.time_nonneg, r.jerk, fun t ht => ?_, fun t ht => ⟨r.acc_bound t ht, r.vel_bound t ht⟩,
      r.acc_start, v, x, d, r.ends.1, r.ends.2.1, r.ends.2.2⟩
    obtain ⟨lo, hi⟩ := r.acc_bound t ht
    have t0 := mul_nonneg L.j_pos.le ht.1
    have m1 : -M ≤ min L.aMin (a0 + L.j * t) :=
      le_min (by simp only [M]; linarith [abs_nonneg a0, L.aMax_pos])
        (by simp only [M]; linarith [neg_abs_le a0, L.aMax_pos, L.aMin_neg])
    have m2 : max L.aMax (a0 - L.j * t) ≤ M :=
      max_le (by simp only [M]; linarith [abs_nonneg a0, L.aMin_neg])
        (by simp only [M]; linarith [le_abs_self a0, L.aMax_pos, L.aMin_neg])
    exact abs_le.mpr ⟨m1.trans lo, hi.trans m2⟩
  · rintro ⟨a, hT, hjk, _, hk, h0, v, x, d, w1, w2, w3⟩
    exact ⟨a, ⟨hT, h0, hjk, fun t ht => (hk t ht).1, fun t ht => (hk t ht).2, w1, w2, w3⟩, d, v, x⟩

/-- Motions within the limits, over duration, distance and start state, form a closed set. -/
lemma closed_motions (L : Limits) (vf af : ℝ) :
    IsClosed {p : ℝ × ℝ × ℝ × ℝ | ∃ a, Motion L p.2.1 p.2.2.1 p.2.2.2 vf af p.1 a} := by
  let M := L.aMax - L.aMin
  let K : Set ((ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ) := {q |
    q.2.2.2 ∈ Icc L.aMin L.aMax ∧ q.2.2.1 ∈ Icc L.vMin L.vMax}
  let E : Set ((ℝ × ℝ × ℝ × ℝ) × ℝ × ℝ × ℝ × ℝ) := {q | q.2.1 = q.1.2.2.2 ∧ q.2.2.1 = vf ∧
    q.2.2.2.1 = af ∧ q.2.2.2.2 = q.1.2.1}
  have hK : IsClosed K := by
    simp only [K, mem_Icc, ofPred_and]
    refine IsClosed.inter (IsClosed.inter ?_ ?_) (IsClosed.inter ?_ ?_) <;>
      exact isClosed_le (by fun_prop) (by fun_prop)
  have hE : IsClosed E := by
    simp only [E, ofPred_and]
    refine (isClosed_eq (by fun_prop) (by fun_prop)).inter
      ((isClosed_eq (by fun_prop) continuous_const).inter
      ((isClosed_eq (by fun_prop) continuous_const).inter (isClosed_eq (by fun_prop) (by fun_prop))))
  have h := closed_params (P := ℝ × ℝ × ℝ × ℝ) (M := M) (T := fun p => p.1) (v := fun p => p.2.2.1) L.j_pos
    continuous_fst (by fun_prop) hK hE
  convert h using 1
  ext p
  constructor
  · rintro ⟨a, m⟩
    refine ⟨a, m.time_nonneg, m.jerk, fun t ht => ?_,
      fun t ht => ⟨m.acc_bound t ht, m.vel_bound t ht⟩,
      m.acc_start, m.vel_end, m.acc_end, m.displacement⟩
    obtain ⟨lo, hi⟩ := m.acc_bound t ht
    exact abs_le.mpr ⟨by simp only [M]; linarith [L.aMax_pos], by simp only [M]; linarith [L.aMin_neg]⟩
  · rintro ⟨a, hT, hjk, _, hk, h0, v, x, d⟩
    exact ⟨a, hT, h0, x, hjk, fun t ht => (hk t ht).1, fun t ht => (hk t ht).2, v, d⟩

/-- The durations of recoveries from `(v0, a0)`. -/
def recoveryTimes (L : Limits) (v0 a0 : ℝ) : Set ℝ := {T | ∃ a, Recovers L v0 a0 T a}

/-- **The fastest recovery is attained.** -/
theorem recovery_isLeast (L : Limits) (v0 a0 : ℝ) : ∃ Tr, IsLeast (recoveryTimes L v0 a0) Tr := by
  have closed : IsClosed (recoveryTimes L v0 a0) := by
    have h := closed_params (P := ℝ) (M := |a0| - L.aMin + L.aMax) (T := id) (v := fun _ => v0)
      (K := {q | q.2.2.2 ∈ Icc (min L.aMin (a0 + L.j * q.2.1)) (max L.aMax (a0 - L.j * q.2.1)) ∧
        q.2.2.1 ∈ Icc (min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j)))
          (max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)))})
      (E := {q | q.2.1 = a0 ∧ q.2.2.2.1 ∈ Icc L.aMin L.aMax ∧ q.2.2.1 ∈ Icc L.vMin L.vMax ∧
        q.2.2.1 + q.2.2.2.1 * |q.2.2.2.1| / (2 * L.j) ∈ Icc L.vMin L.vMax})
      L.j_pos continuous_id continuous_const (by
        simp only [mem_Icc, ofPred_and]
        refine IsClosed.inter (IsClosed.inter ?_ ?_) (IsClosed.inter ?_ ?_) <;>
          exact isClosed_le (by fun_prop) (by fun_prop)) (by
        simp only [mem_Icc, ofPred_and]
        refine (isClosed_eq (by fun_prop) continuous_const).inter
          (((isClosed_le continuous_const (by fun_prop)).inter
            (isClosed_le (by fun_prop) continuous_const)).inter
          (((isClosed_le continuous_const (by fun_prop)).inter
            (isClosed_le (by fun_prop) continuous_const)).inter
          ((isClosed_le continuous_const (by fun_prop)).inter
            (isClosed_le (by fun_prop) continuous_const)))))
    convert h using 1
    ext T
    constructor
    · rintro ⟨a, r⟩
      refine ⟨a, r.time_nonneg, r.jerk, fun t ht => ?_,
        fun t ht => ⟨r.acc_bound t ht, r.vel_bound t ht⟩, r.acc_start, r.ends.1, r.ends.2.1,
        r.ends.2.2⟩
      obtain ⟨lo, hi⟩ := r.acc_bound t ht
      have t0 := mul_nonneg L.j_pos.le ht.1
      exact abs_le.mpr ⟨le_trans (le_min (by linarith [abs_nonneg a0, L.aMax_pos])
          (by linarith [neg_abs_le a0, L.aMax_pos, L.aMin_neg])) lo,
        hi.trans (max_le (by linarith [abs_nonneg a0, L.aMin_neg])
          (by linarith [le_abs_self a0, L.aMax_pos, L.aMin_neg]))⟩
    · rintro ⟨a, hT, hjk, _, hk, h0, w1, w2, w3⟩
      exact ⟨a, hT, h0, hjk, fun t ht => (hk t ht).1, fun t ht => (hk t ht).2, w1, w2, w3⟩
  obtain ⟨T, a, r, _⟩ := exists_recovery L v0 a0
  exact ⟨_, closed.isLeast_csInf ⟨T, a, r⟩ ⟨0, fun _ ⟨_, r⟩ => r.time_nonneg⟩⟩

/-- **No recovery is needed exactly when the state is within the limits.** -/
theorem recovery_zero_iff : (0 : ℝ) ∈ recoveryTimes L v0 a0 ↔ Within L v0 a0 := by
  have v00 : vel v0 (fun _ => a0) 0 = v0 := by simp [vel, velocity]
  constructor
  · rintro ⟨a, r⟩
    have := r.ends
    rwa [show vel v0 a 0 = v0 by simp [vel, velocity], r.acc_start] at this
  · intro h
    refine ⟨fun _ => a0, le_rfl, rfl, fun _ _ _ _ => ?_, fun t ht => ?_, fun t ht => ?_,
      by rwa [v00]⟩
    · simpa using mul_nonneg L.j_pos.le (abs_nonneg _)
    all_goals obtain rfl : t = 0 := le_antisymm ht.2 ht.1
    · simp
    · have q (x : ℝ) : 0 ≤ x ^ 2 / (2 * L.j) := div_nonneg (sq_nonneg _) (by linarith [L.j_pos])
      rw [v00]
      exact ⟨(min_le_right _ _).trans (sub_le_self _ (q _)),
        (le_add_of_nonneg_right (q _)).trans (le_max_right _ _)⟩

/-! ### Recovery followed by the motion to the target -/

/-- The total durations: a recovery of duration `Tr`, then a motion within the limits from where it ended. -/
def totalTimes (L : Limits) (D v0 a0 vf af Tr : ℝ) : Set ℝ :=
  {T | ∃ a b, Recovers L v0 a0 Tr a ∧
    Motion L (D - ∫ t in (0)..Tr, vel v0 a t) (vel v0 a Tr) (a Tr) vf af (T - Tr) b}

/-- The total durations form a closed set, over all the end states of recoveries of duration `Tr`. -/
theorem total_closed (L : Limits) (D v0 a0 vf af Tr : ℝ) :
    IsClosed (totalTimes L D v0 a0 vf af Tr) := by
  let E : Set (ℝ × ℝ × ℝ) := {e | ∃ a, Recovers L v0 a0 Tr a ∧
    (∫ t in (0)..Tr, vel v0 a t) = e.1 ∧ vel v0 a Tr = e.2.1 ∧ a Tr = e.2.2}
  have Ec : IsClosed E := (closed_recoveries L v0 a0).preimage
    (by fun_prop : Continuous fun e : ℝ × ℝ × ℝ => (Tr, e))
  set lo := min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j))
  set hi := max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j))
  set B := max |lo| |hi|
  have bounded : E ⊆ Icc (-(B * |Tr|)) (B * |Tr|) ×ˢ Icc L.vMin L.vMax ×ˢ Icc L.aMin L.aMax := by
    rintro ⟨d, v, x⟩ ⟨a, r, hd, hv, hx⟩
    refine ⟨?_, hv ▸ r.ends.2.1, hx ▸ r.ends.1⟩
    have : ‖∫ t in (0)..Tr, vel v0 a t‖ ≤ B * |Tr - 0| := by
      apply intervalIntegral.norm_integral_le_of_norm_le_const
      rw [uIoc_of_le r.time_nonneg]
      intro t ht
      obtain ⟨p, q⟩ := r.vel_bound t (Ioc_subset_Icc_self ht)
      rw [Real.norm_eq_abs, abs_le]
      exact ⟨le_trans (by linarith [neg_abs_le lo, le_max_left |lo| |hi|]) p,
        q.trans ((le_abs_self _).trans (le_max_right _ _))⟩
    rw [hd, sub_zero, Real.norm_eq_abs] at this
    exact abs_le.mp this
  have Ek : IsCompact E :=
    (isCompact_Icc.prod (isCompact_Icc.prod isCompact_Icc)).of_isClosed_subset Ec bounded
  have : CompactSpace E := isCompact_iff_compactSpace.mp Ek
  let S : Set (E × ℝ) := {q | ∃ b, Motion L (D - q.1.val.1) q.1.val.2.1 q.1.val.2.2 vf af
    (q.2 - Tr) b}
  have Sc : IsClosed S :=
    (closed_motions L vf af).preimage (by fun_prop : Continuous fun q : E × ℝ =>
      (q.2 - Tr, D - q.1.val.1, q.1.val.2.1, q.1.val.2.2))
  have eq : totalTimes L D v0 a0 vf af Tr = Prod.snd '' S := by
    ext T
    constructor
    · rintro ⟨a, b, r, m⟩
      exact ⟨(⟨(_, _, _), a, r, rfl, rfl, rfl⟩, T), ⟨b, m⟩, rfl⟩
    · rintro ⟨⟨⟨⟨d, v, x⟩, a, r, hd, hv, hx⟩, t⟩, ⟨b, m⟩, rfl⟩
      dsimp only at hd hv hx m
      subst hd hv hx
      exact ⟨a, b, r, m⟩
  rw [eq]
  exact isClosedMap_snd_of_compactSpace S Sc

/-- **When some end state of a fastest recovery reaches the target, the least total duration is attained.** -/
theorem total_isLeast (hne : (totalTimes L D v0 a0 vf af T).Nonempty) :
    ∃ Tt, IsLeast (totalTimes L D v0 a0 vf af T) Tt :=
  ⟨_, (total_closed L D v0 a0 vf af T).isLeast_csInf hne
    ⟨T, fun _ ⟨_, _, _, m⟩ => sub_nonneg.mp m.time_nonneg⟩⟩

/-- **For a valid target every long enough total duration is feasible** after the fastest recovery. -/
theorem total_eventuallyAll {Tr : ℝ} (hr : Tr ∈ recoveryTimes L v0 a0)
    (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D : ℝ) :
    EventuallyAll (totalTimes L D v0 a0 vf af Tr) := by
  obtain ⟨a, r⟩ := hr
  obtain ⟨B, hB⟩ := eventually_motion r.ends haf hvf hwf (D - ∫ t in (0)..Tr, vel v0 a t)
  refine ⟨B + Tr, fun T hT => ?_⟩
  obtain ⟨b, m⟩ := hB (T - Tr) (by rw [mem_Ici] at hT; linarith)
  exact ⟨a, b, r, m⟩

/-- **The whole motion exists:** a fastest recovery, then for a valid target a least total duration, a least one
that is at least `tMin`, and a least cycle count for a cycle time `δ`. -/
theorem recovery_then_motion (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D v0 a0 tMin : ℝ) (hδ : 0 < δ) :
    ∃ Tr, IsLeast (recoveryTimes L v0 a0) Tr ∧
      (∃ T, IsLeast (totalTimes L D v0 a0 vf af Tr) T) ∧
      (∃ T, IsLeast (totalTimes L D v0 a0 vf af Tr ∩ Ici tMin) T) ∧
      ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ totalTimes L D v0 a0 vf af Tr ∧
        tMin ≤ (k : ℝ) * δ} k := by
  obtain ⟨Tr, hr⟩ := recovery_isLeast L v0 a0
  have all := total_eventuallyAll hr.1 haf hvf hwf D
  obtain ⟨B, hB⟩ := all
  exact ⟨Tr, hr, total_isLeast ⟨B, hB (mem_Ici.mpr le_rfl)⟩,
    exists_isLeast_ge (total_closed L D v0 a0 vf af Tr) ⟨B, hB⟩ tMin,
    exists_isLeast_cycles ⟨B, hB⟩ hδ tMin⟩

/-! ### Settled speed past a limit -/

/-- The velocity cannot settle back before the acceleration can reach zero. -/
lemma settled_stays (hjk : Jerk L.j T a) (h0 : a 0 = a0) (ha : 0 < a0)
    (hT : 0 ≤ T) (early : T < a0 / L.j) :
    0 < a T ∧ settled L v0 a0 ≤ settled L (vel v0 a T) (a T) := by
  have hj := L.j_pos
  have low (t) (ht : t ∈ Icc 0 T) : a0 - L.j * t ≤ a t := by
    have := hjk 0 ⟨le_rfl, hT⟩ t ht
    rw [h0, sub_zero, abs_of_nonneg ht.1, abs_le] at this
    linarith [this.1]
  have jT : L.j * T < a0 := by rwa [lt_div_iff₀ hj, mul_comm] at early
  have aT := low T ⟨hT, le_rfl⟩
  have pos : 0 < a T := by linarith
  have vlow : v0 + a0 * T - L.j * T ^ 2 / 2 ≤ vel v0 a T := by
    have i : (∫ t in (0)..T, (a0 + -L.j * t)) ≤ ∫ t in (0)..T, a t :=
      integral_mono_on hT ((by fun_prop : Continuous fun t : ℝ => a0 + -L.j * t).intervalIntegrable _ _)
        ((continuousOn_of_jerk hj.le hjk).intervalIntegrable_of_Icc hT)
        (fun t ht => by linarith [low t ht])
    have l := vel_linear v0 a0 (-L.j) T
    unfold vel velocity at l ⊢
    linarith
  refine ⟨pos, ?_⟩
  unfold settled
  rw [abs_of_pos ha, abs_of_pos pos]
  have sq : (a0 - L.j * T) ^ 2 ≤ a T ^ 2 := pow_le_pow_left₀ (by linarith) aT 2
  have key : a0 * a0 / (2 * L.j) = a0 * T - L.j * T ^ 2 / 2 + (a0 - L.j * T) ^ 2 / (2 * L.j) := by
    field_simp; ring
  have mono : (a0 - L.j * T) ^ 2 / (2 * L.j) ≤ a T * a T / (2 * L.j) := by
    rw [← pow_two (a T)]; exact div_le_div_of_nonneg_right sq (by linarith)
  linarith

/-- **With the settled speed past `vMax`, a recovery lasts at least `a0 / j`.** -/
theorem recovery_ge (ha : 0 < a0) (hw : L.vMax < settled L v0 a0)
    (h : T ∈ recoveryTimes L v0 a0) : a0 / L.j ≤ T := by
  obtain ⟨a, r⟩ := h
  by_contra! early
  have := settled_stays (v0 := v0) r.jerk r.acc_start ha r.time_nonneg early
  linarith [r.ends.2.2.2]

/-- **With the settled speed past `vMax`, a motion within the limits is shorter than `a0 / j`,** so a minimum
duration can rule all of them out. -/
theorem motion_short (ha : 0 < a0) (hw : L.vMax < settled L v0 a0)
    (m : Motion L D v0 a0 vf af T a) : T < a0 / L.j := by
  have hj := L.j_pos
  by_contra! late
  set R := a0 / L.j with hR
  have R0 : 0 ≤ R := div_nonneg ha.le hj.le
  have low (t) (ht : t ∈ Icc 0 R) : a0 - L.j * t ≤ a t := by
    have := m.jerk 0 ⟨le_rfl, m.time_nonneg⟩ t ⟨ht.1, ht.2.trans late⟩
    rw [m.acc_start, sub_zero, abs_of_nonneg ht.1, abs_le] at this
    linarith [this.1]
  have i : (∫ t in (0)..R, (a0 + -L.j * t)) ≤ ∫ t in (0)..R, a t :=
    integral_mono_on R0 ((by fun_prop : Continuous fun t : ℝ => a0 + -L.j * t).intervalIntegrable _ _)
      (((continuousOn_of_jerk hj.le m.jerk).mono (Icc_subset_Icc le_rfl late)).intervalIntegrable_of_Icc R0)
      (fun t ht => by linarith [low t ht])
  have l := vel_linear v0 a0 (-L.j) R
  have top := (m.vel_bound R ⟨R0, late⟩).2
  have e : v0 + a0 * R + -L.j * R ^ 2 / 2 = settled L v0 a0 := by
    rw [settled, abs_of_pos ha, hR]; field_simp; ring
  unfold vel velocity at l top
  linarith

/-! ### No jerk limit, and velocity control -/

/-- **Without a jerk limit, an excess velocity is removed in `(v0 - vMax) / -aMin`.** `u` is the
acceleration. -/
theorem recovery_no_jerk {vMin vMax aMin aMax : ℝ} (hn : aMin < 0) (hp : 0 < aMax)
    (h : vMax < v0) :
    IsLeast {T | ∃ u, Velocity1D.Reaches v0 vMax aMax aMin T u} ((v0 - vMax) / -aMin) ∧
      ∀ w ∈ Icc vMin vMax, ∀ T u, Velocity1D.Reaches v0 w aMax aMin T u →
        (v0 - vMax) / -aMin ≤ T := by
  have e (w : ℝ) (hw : w < v0) : Velocity1D.tStar v0 w aMax aMin = (v0 - w) / -aMin := by
    rw [Velocity1D.tStar, ite_eq_right (not_le.mpr hw), div_neg, ← neg_div, neg_sub]
  refine ⟨e vMax h ▸ Velocity1D.fastest_isLeast hn hp, fun w hw T u r => ?_⟩
  have := Velocity1D.tStar_le hn hp r
  rw [e w (hw.2.trans_lt h)] at this
  exact le_trans (div_le_div_of_nonneg_right (by linarith [hw.2]) (by linarith)) this

/-- **In velocity control only the acceleration can be outside, and `(a0 - aMax) / j` removes it.** -/
theorem recovery_velocity_control (h : L.aMax < a0) :
    IsLeast {T | ∃ a : ℝ → ℝ, 0 ≤ T ∧ a 0 = a0 ∧ Jerk L.j T a ∧ a T ∈ Icc L.aMin L.aMax}
      ((a0 - L.aMax) / L.j) := by
  have hj := L.j_pos
  have R0 : 0 ≤ (a0 - L.aMax) / L.j := div_nonneg (by linarith) hj.le
  constructor
  · refine ⟨fun t => a0 - L.j * t, R0, by simp, fun s _ t _ => ?_, ?_⟩
    · rw [show a0 - L.j * t - (a0 - L.j * s) = -(L.j * (t - s)) by ring, abs_neg, abs_mul,
        abs_of_pos hj]
    · have : a0 - L.j * ((a0 - L.aMax) / L.j) = L.aMax := by field_simp; ring
      simp only [this]
      exact ⟨by linarith [L.aMin_neg, L.aMax_pos], le_rfl⟩
  · rintro T ⟨a, hT, h0, hjk, hm⟩
    have := hjk 0 ⟨le_rfl, hT⟩ T ⟨hT, le_rfl⟩
    rw [h0, sub_zero, abs_of_nonneg hT, abs_le] at this
    rw [div_le_iff₀ hj, mul_comm]
    linarith [hm.2, this.1]

/-! ### The other direction, by the mirror symmetry -/

/-- The limits with every sign flipped. -/
def Limits.mirror (L : Limits) : Limits where
  vMin := -L.vMax
  vMax := -L.vMin
  aMin := -L.aMax
  aMax := -L.aMin
  j := L.j
  vMin_neg := neg_lt_zero.mpr L.vMax_pos
  vMax_pos := neg_pos.mpr L.vMin_neg
  aMin_neg := neg_lt_zero.mpr L.aMax_pos
  aMax_pos := neg_pos.mpr L.aMin_neg
  j_pos := L.j_pos

private lemma vel_neg (v : ℝ) (a : ℝ → ℝ) (t : ℝ) :
    vel (-v) (fun s => -a s) t = -vel v a t := by
  simp [vel, velocity, add_comm]

lemma jerk_neg {j : ℝ} (h : Jerk j T a) : Jerk j T fun t => -a t := fun s hs t ht => by
  simpa only [neg_sub_neg, abs_sub_comm] using h s hs t ht

lemma settled_mirror (L : Limits) (v x : ℝ) : settled L.mirror (-v) (-x) = -settled L v x := by
  unfold settled Limits.mirror
  rw [abs_neg]; ring

/-- Negating a motion gives a motion under the mirrored limits. -/
theorem Motion.mirror (m : Motion L D v0 a0 vf af T a) :
    Motion L.mirror (-D) (-v0) (-a0) (-vf) (-af) T fun t => -a t := by
  refine ⟨m.time_nonneg, by rw [m.acc_start], by rw [m.acc_end], jerk_neg m.jerk, fun t ht => ?_,
    fun t ht => ?_, by rw [vel_neg, m.vel_end], ?_⟩
  · exact ⟨neg_le_neg (m.acc_bound t ht).2, neg_le_neg (m.acc_bound t ht).1⟩
  · rw [vel_neg]
    exact ⟨neg_le_neg (m.vel_bound t ht).2, neg_le_neg (m.vel_bound t ht).1⟩
  · simp_rw [vel_neg, intervalIntegral.integral_neg, m.displacement]

/-- Negating a recovery gives a recovery under the mirrored limits. -/
theorem Recovers.mirror (r : Recovers L v0 a0 T a) :
    Recovers L.mirror (-v0) (-a0) T fun t => -a t := by
  refine ⟨r.time_nonneg, by rw [r.acc_start], jerk_neg r.jerk, fun t ht => ?_, fun t ht => ?_, ?_⟩
  · obtain ⟨p, q⟩ := r.acc_bound t ht
    have e1 : min L.mirror.aMin (-a0 + L.mirror.j * t) = -max L.aMax (a0 - L.j * t) := by
      rw [← min_neg_neg]; exact congrArg _ (by simp [Limits.mirror]; ring)
    have e2 : max L.mirror.aMax (-a0 - L.mirror.j * t) = -min L.aMin (a0 + L.j * t) := by
      rw [← max_neg_neg]; exact congrArg _ (by simp [Limits.mirror]; ring)
    exact ⟨e1 ▸ neg_le_neg q, e2 ▸ neg_le_neg p⟩
  · obtain ⟨p, q⟩ := r.vel_bound t ht
    have e1 : min L.mirror.vMin (-v0 - max (- -a0) 0 ^ 2 / (2 * L.mirror.j)) =
        -max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)) := by
      rw [← min_neg_neg, neg_neg]; exact congrArg _ (by simp [Limits.mirror]; ring)
    have e2 : max L.mirror.vMax (-v0 + max (-a0) 0 ^ 2 / (2 * L.mirror.j)) =
        -min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j)) := by
      rw [← max_neg_neg]; exact congrArg _ (by simp [Limits.mirror]; ring)
    rw [vel_neg]
    exact ⟨e1 ▸ neg_le_neg q, e2 ▸ neg_le_neg p⟩
  · obtain ⟨⟨a1, a2⟩, ⟨v1, v2⟩, ⟨s1, s2⟩⟩ := r.ends
    refine ⟨⟨neg_le_neg a2, neg_le_neg a1⟩, ?_, ?_⟩
    · rw [vel_neg]; exact ⟨neg_le_neg v2, neg_le_neg v1⟩
    · rw [vel_neg, settled_mirror]; exact ⟨neg_le_neg s2, neg_le_neg s1⟩

/-- **With the settled speed past `vMin`, a recovery lasts at least `-a0 / j`.** -/
theorem recovery_ge_neg (ha : a0 < 0) (hw : settled L v0 a0 < L.vMin)
    (h : T ∈ recoveryTimes L v0 a0) : -a0 / L.j ≤ T := by
  obtain ⟨a, r⟩ := h
  refine recovery_ge (L := L.mirror) (v0 := -v0) (neg_pos.mpr ha) ?_ ⟨_, r.mirror⟩
  rw [settled_mirror]
  exact neg_lt_neg hw

/-- **With the settled speed past `vMin`, a motion within the limits is shorter than `-a0 / j`.** -/
theorem motion_short_neg (ha : a0 < 0) (hw : settled L v0 a0 < L.vMin)
    (m : Motion L D v0 a0 vf af T a) : T < -a0 / L.j := by
  refine motion_short (L := L.mirror) (v0 := -v0) (neg_pos.mpr ha) ?_ m.mirror
  rw [settled_mirror]
  exact neg_lt_neg hw

/-- Without a jerk limit, a velocity below `vMin` is brought back in `(vMin - v0) / aMax`. -/
theorem recovery_no_jerk_neg {vMin aMin aMax : ℝ} (hn : aMin < 0) (hp : 0 < aMax) (h : v0 < vMin) :
    IsLeast {T | ∃ u, Velocity1D.Reaches v0 vMin aMax aMin T u} ((vMin - v0) / aMax) := by
  have e : Velocity1D.tStar v0 vMin aMax aMin = (vMin - v0) / aMax := by
    rw [Velocity1D.tStar, ite_eq_left h.le]
  exact e ▸ Velocity1D.fastest_isLeast hn hp

/-- In velocity control an acceleration below `aMin` is removed in `(aMin - a0) / j`. -/
theorem recovery_velocity_control_neg (h : a0 < L.aMin) :
    IsLeast {T | ∃ a : ℝ → ℝ, 0 ≤ T ∧ a 0 = a0 ∧ Jerk L.j T a ∧ a T ∈ Icc L.aMin L.aMax}
      ((L.aMin - a0) / L.j) := by
  have m := recovery_velocity_control (L := L.mirror) (a0 := -a0) (neg_lt_neg h)
  have e : (-a0 - L.mirror.aMax) / L.mirror.j = (L.aMin - a0) / L.j := by
    simp [Limits.mirror]; ring
  rw [e] at m
  have set_eq : {T | ∃ a : ℝ → ℝ, 0 ≤ T ∧ a 0 = -a0 ∧ Jerk L.mirror.j T a ∧
        a T ∈ Icc L.mirror.aMin L.mirror.aMax} =
      {T | ∃ a : ℝ → ℝ, 0 ≤ T ∧ a 0 = a0 ∧ Jerk L.j T a ∧ a T ∈ Icc L.aMin L.aMax} := by
    ext T
    constructor
    all_goals
      rintro ⟨a, hT, h0, hj, h1, h2⟩
      refine ⟨fun t => -a t, hT, by simp [h0], jerk_neg hj, ?_⟩
      simp only [Limits.mirror, mem_Icc] at h1 h2 ⊢
      exact ⟨by linarith, by linarith⟩
  rwa [set_eq] at m

/-! ### The worked recoveries of the spec, with all limits `1` -/

/-- All limits `1`, in both directions. -/
def unit : Limits := ⟨-1, 1, -1, 1, 1, by norm_num, by norm_num, by norm_num, by norm_num,
  by norm_num⟩

/-- A recovery under `unit` from `a0 ≥ 0` cannot finish before the velocity bound of `max (a0 - t) (-1)`
allows. -/
private lemma unit_low (r : Recovers unit v0 a0 T a) (ha : 0 ≤ a0) :
    (∀ t ∈ Icc 0 T, max (a0 - t) (-1) ≤ a t) ∧
      v0 + (∫ t in (0)..T, max (a0 - t) (-1)) ≤ vel v0 a T := by
  have low (t) (ht : t ∈ Icc 0 T) : max (a0 - t) (-1) ≤ a t := by
    refine max_le ?_ ?_
    · have := r.jerk 0 ⟨le_rfl, r.time_nonneg⟩ t ht
      rw [r.acc_start, sub_zero, abs_of_nonneg ht.1, abs_le] at this
      simp only [unit, one_mul] at this
      linarith [this.1]
    · refine le_trans (le_min ?_ ?_) (r.acc_bound t ht).1
      · simp [unit]
      · simp only [unit, one_mul]; linarith [ht.1]
  refine ⟨low, ?_⟩
  have i : (∫ t in (0)..T, max (a0 - t) (-1)) ≤ ∫ t in (0)..T, a t :=
    integral_mono_on r.time_nonneg
      ((by fun_prop : Continuous fun t : ℝ => max (a0 - t) (-1)).intervalIntegrable _ _)
      ((continuousOn_of_jerk unit.j_pos.le r.jerk).intervalIntegrable_of_Icc r.time_nonneg) low
  unfold vel velocity
  linarith

private lemma integral_clip (c T : ℝ) (hT : 0 ≤ T) (hc : 0 ≤ c + 1) :
    (∫ t in (0)..T, max (c - t) (-1)) =
      if T ≤ c + 1 then c * T - T ^ 2 / 2 else c * (c + 1) - (c + 1) ^ 2 / 2 - (T - (c + 1)) := by
  have line (s : ℝ) (s0 : 0 ≤ s) (sc : s ≤ c + 1) :
      (∫ t in (0)..s, max (c - t) (-1)) = c * s - s ^ 2 / 2 := by
    rw [integral_congr (g := fun t : ℝ => c - t) fun t ht => ?_,
      intervalIntegral.integral_sub intervalIntegrable_const intervalIntegrable_id,
      intervalIntegral.integral_const, integral_id, smul_eq_mul]
    · ring
    rw [uIcc_of_le s0] at ht
    exact max_eq_left (by linarith [ht.2])
  split_ifs with h
  · exact line T hT h
  have cont : Continuous fun t : ℝ => max (c - t) (-1) := by fun_prop
  rw [← integral_add_adjacent_intervals (cont.intervalIntegrable 0 (c + 1))
    (cont.intervalIntegrable (c + 1) T), line _ hc le_rfl,
    integral_congr (g := fun _ => (-1 : ℝ)) fun t ht => ?_, intervalIntegral.integral_const,
    smul_eq_mul]
  · ring
  rw [uIcc_of_le (not_le.mp h).le] at ht
  exact max_eq_right (by linarith [ht.1])

private lemma unit_motion (c T : ℝ) (_hT : 0 ≤ T) (hc : 0 ≤ c) (v : ℝ) (t : ℝ) (ht : t ∈ Icc 0 T) :
    vel v (fun s => max (c - s) (-1)) t =
      v + if t ≤ c + 1 then c * t - t ^ 2 / 2 else c * (c + 1) - (c + 1) ^ 2 / 2 - (t - (c + 1)) := by
  rw [vel, velocity, integral_clip c t ht.1 (by linarith)]

private lemma clip_jerk (c T : ℝ) : Jerk 1 T fun t => max (c - t) (-1) := fun s _ t _ => by
  rw [one_mul]
  refine (abs_max_sub_max_le_abs _ _ _).trans_eq ?_
  rw [sub_sub_sub_cancel_left, abs_sub_comm]

/-- `v0 = 2`, `a0 = 0`: the fastest recovery takes `3/2`. -/
theorem example_recovery_velocity : IsLeast (recoveryTimes unit 2 0) (3 / 2) := by
  have val := unit_motion 0 (3 / 2) (by norm_num) le_rfl 2
  constructor
  · refine ⟨fun t => max (0 - t) (-1), by norm_num, by norm_num, clip_jerk _ _, fun t ht => ?_,
      fun t ht => ?_, ?_⟩
    · simp only [unit, one_mul, zero_add, zero_sub]
      exact ⟨le_max_of_le_right (min_le_left _ _),
        max_le (le_max_of_le_right le_rfl) (le_max_of_le_left (by norm_num))⟩
    · obtain ⟨t0, t1⟩ := ht
      rw [val t ⟨t0, t1⟩]
      refine ⟨(min_le_left _ _).trans ?_, le_trans ?_ (le_max_right _ _)⟩ <;> norm_num [unit] <;>
        split_ifs <;> nlinarith
    · rw [val _ ⟨by norm_num, le_rfl⟩]
      norm_num [unit, Within, settled]
  · rintro T ⟨a, r⟩
    by_contra! hlt
    obtain ⟨_, low⟩ := unit_low r le_rfl
    rw [integral_clip 0 T r.time_nonneg (by norm_num)] at low
    have top := r.ends.2.1.2
    simp only [unit] at top
    split_ifs at low with h
    · nlinarith [r.time_nonneg]
    · linarith

/-- `v0 = 0`, `a0 = 2`: the fastest recovery takes `7/2`, through a peak velocity of `2`. -/
theorem example_recovery_acceleration : IsLeast (recoveryTimes unit 0 2) (7 / 2) := by
  have val := unit_motion 2 (7 / 2) (by norm_num) (by norm_num) 0
  constructor
  · refine ⟨fun t => max (2 - t) (-1), by norm_num, by norm_num, clip_jerk _ _, fun t ht => ?_,
      fun t ht => ?_, ?_⟩
    · simp only [unit, one_mul]
      exact ⟨le_max_of_le_right (min_le_left _ _),
        max_le (le_max_of_le_right le_rfl) (le_max_of_le_left (by norm_num))⟩
    · obtain ⟨t0, t1⟩ := ht
      rw [val t ⟨t0, t1⟩]
      refine ⟨(min_le_left _ _).trans ?_, le_trans ?_ (le_max_right _ _)⟩ <;> norm_num [unit] <;>
        split_ifs <;> nlinarith [sq_nonneg (t - 2)]
    · rw [val _ ⟨by norm_num, le_rfl⟩]
      norm_num [unit, Within, settled]
  · rintro T ⟨a, r⟩
    by_contra! hlt
    obtain ⟨lowa, low⟩ := unit_low r (by norm_num)
    rw [integral_clip 2 T r.time_nonneg (by norm_num)] at low
    have top := r.ends.2.1.2
    have acc := r.ends.1.2
    simp only [unit] at top acc
    have t1 : 1 ≤ T := by
      have := (le_max_left _ _).trans (lowa T ⟨r.time_nonneg, le_rfl⟩)
      linarith
    split_ifs at low with h
    · nlinarith
    · linarith

/-! ### Minimum and discrete durations without recovery, and groups with recoveries -/

/-- **From a state within the limits to a valid target,** the least duration at least `tMin` and the least cycle
count both exist. -/
theorem min_and_discrete_within (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax)
    (hvf : vf ∈ Icc L.vMin L.vMax) (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax)
    (D tMin : ℝ) (hδ : 0 < δ) :
    (∃ T, IsLeast ({T | ∃ a, Motion L D v0 a0 vf af T a} ∩ Ici tMin) T) ∧
      ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ {T | ∃ a, Motion L D v0 a0 vf af T a} ∧
        tMin ≤ (k : ℝ) * δ} k := by
  have closed : IsClosed {T | ∃ a, Motion L D v0 a0 vf af T a} :=
    (closed_motions L vf af).preimage
      (by fun_prop : Continuous fun T : ℝ => (T, D, v0, a0))
  have all : EventuallyAll {T | ∃ a, Motion L D v0 a0 vf af T a} :=
    eventually_motion h haf hvf hwf D
  exact ⟨exists_isLeast_ge closed all tMin, exists_isLeast_cycles all hδ tMin⟩

/-- **A group in which some axes recover has a least common duration,** when every target is valid. An axis that
needs no recovery has `Tr = 0`. -/
theorem recovery_group {ι : Type*} [Finite ι] [Nonempty ι] {L : ι → Limits}
    {D v0 a0 vf af Tr : ι → ℝ} (hr : ∀ i, Tr i ∈ recoveryTimes (L i) (v0 i) (a0 i))
    (haf : ∀ i, af i ∈ Icc (L i).aMin (L i).aMax) (hvf : ∀ i, vf i ∈ Icc (L i).vMin (L i).vMax)
    (hwf : ∀ i, vf i - af i * |af i| / (2 * (L i).j) ∈ Icc (L i).vMin (L i).vMax) :
    ∃ T, IsLeast (⋂ i, totalTimes (L i) (D i) (v0 i) (a0 i) (vf i) (af i) (Tr i)) T := by
  refine exists_isLeast_common (fun i => total_closed _ _ _ _ _ _ _)
    (fun i => total_eventuallyAll (hr i) (haf i) (hvf i) (hwf i) (D i)) fun i T ⟨_, _, r, m⟩ => ?_
  exact r.time_nonneg.trans (sub_nonneg.mp m.time_nonneg)

end Trajectories.Recovery
