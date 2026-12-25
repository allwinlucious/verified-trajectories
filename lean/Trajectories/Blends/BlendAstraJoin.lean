/- Joining phases, including the jerk inequality across each join. -/
import Trajectories.Blends.BlendAstra

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set

variable {H T V A J : ℝ} {f g a b : ℝ → ℝ}

def glue (H : ℝ) (f g : ℝ → ℝ) (t : ℝ) := if t ≤ H then f t else g (t-H)

lemma glue_left {t : ℝ} (ht : t ≤ H) : glue H f g t = f t := ite_eq_left ht

lemma glue_right (matchAt : f H = g 0) {t : ℝ} (ht : H ≤ t) :
    glue H f g t = g (t-H) := by
  rcases ht.eq_or_lt with e | e
  · rw [← e, glue_left le_rfl, sub_self, matchAt]
  exact ite_eq_right e.not_ge

lemma glue_cont (hH : 0 ≤ H) (hT : 0 ≤ T) (hf : ContinuousOn f (Icc 0 H))
    (hg : ContinuousOn g (Icc 0 T)) (m : f H = g 0) :
    ContinuousOn (glue H f g) (Icc 0 (H+T)) := by
  rw [← Icc_union_Icc_eq_Icc hH (le_add_of_nonneg_right hT)]
  refine ContinuousOn.union_of_isClosed (hf.congr fun _ ht => glue_left ht.2)
    ?_ isClosed_Icc isClosed_Icc
  exact (hg.comp (continuousOn_id.sub continuousOn_const)
    (show MapsTo (fun x => x-H) (Icc H (H+T)) (Icc 0 T) from
      fun _ ht => ⟨sub_nonneg.mpr ht.1, by linarith [ht.2]⟩)).congr
      (fun _ ht => glue_right m ht.1)

lemma glue_evolves (hH : 0 ≤ H) (hT : 0 ≤ T) (hf : Evolves H f a) (hg : Evolves T g b)
    (ha : ContinuousOn a (Icc 0 H)) (hb : ContinuousOn b (Icc 0 T))
    (m : f H = g 0) (n : a H = b 0) : Evolves (H+T) (glue H f g) (glue H a b) := by
  have atH : H ∈ Icc 0 (H+T) := ⟨hH, le_add_of_nonneg_right hT⟩
  have mid (t : ℝ) (ht : t ∈ Icc 0 (H+T)) :
      glue H f g t - f H = ∫ z in H..t, glue H a b z := by
    rcases le_total t H with l | l
    · rw [glue_left l, hf H ⟨hH, le_rfl⟩ t ⟨ht.1, l⟩]
      refine integral_congr fun z hz => ?_
      rw [uIcc_of_ge l] at hz
      exact (glue_left hz.2).symm
    · rw [glue_right m l, m, hg 0 ⟨le_rfl, hT⟩ _ ⟨sub_nonneg.mpr l, by linarith [ht.2]⟩]
      have e : (∫ z in H..t, glue H a b z) = ∫ z in H..t, b (z-H) := by
        refine integral_congr fun z hz => ?_
        rw [uIcc_of_le l] at hz
        exact glue_right n hz.1
      rw [e, integral_comp_sub_right, sub_self]
  intro u hu t ht
  have hc := glue_cont hH hT ha hb n
  rw [← integral_add_adjacent_intervals
    ((hc.mono (uIcc_subset_Icc hu atH)).intervalIntegrable)
    ((hc.mono (uIcc_subset_Icc atH ht)).intervalIntegrable),
    integral_symm H u, ← mid u hu, ← mid t ht]
  ring

def joinAxis (H : ℝ) (q z : Axis) : Axis :=
  ⟨glue H q.x z.x, glue H q.v z.v, glue H q.a z.a⟩

lemma join_kin {q z : Axis} (hH : 0 ≤ H) (hT : 0 ≤ T)
    (k : Kinematics H q) (l : Kinematics T z) (x : q.x H = z.x 0) (v : q.v H = z.v 0) :
    Kinematics (H+T) (joinAxis H q z) := by
  have m := k.finish.trans l.start.symm
  refine ⟨glue_cont hH hT k.ca l.ca m, glue_cont hH hT k.cv l.cv v,
    glue_evolves hH hT k.dx l.dx k.cv l.cv x v,
    glue_evolves hH hT k.dv l.dv k.ca l.ca v m, ?_, ?_⟩
  · simp [joinAxis, glue_left hH, k.start]
  · simp [joinAxis, glue_right m (le_add_of_nonneg_right hT), l.finish]

structure Frame where
  x : ℝ
  y : ℝ
  vx : ℝ
  vy : ℝ
  ax : ℝ
  ay : ℝ

def frame (p : Path) (t : ℝ) : Frame :=
  ⟨p.x.x t, p.y.x t, p.x.v t, p.y.v t, p.x.a t, p.y.a t⟩

def joinPath (H : ℝ) (p q : Path) : Path := ⟨joinAxis H p.x q.x, joinAxis H p.y q.y⟩

variable {p q : Path}

lemma frame_left {t : ℝ} (ht : t ≤ H) : frame (joinPath H p q) t = frame p t := by
  simp [frame, joinPath, joinAxis, glue_left ht]

lemma frame_right (m : frame p H = frame q 0) {t : ℝ} (ht : H ≤ t) :
    frame (joinPath H p q) t = frame q (t-H) := by
  rcases ht.eq_or_lt with e | e
  · rw [← e, frame_left le_rfl, sub_self, m]
  simp [frame, joinPath, joinAxis, glue, e.not_ge]

lemma join_all {P : Frame → Prop} (m : frame p H = frame q 0)
    (l : ∀ t ∈ Icc 0 H, P (frame p t)) (r : ∀ t ∈ Icc 0 T, P (frame q t)) :
    ∀ t ∈ Icc 0 (H+T), P (frame (joinPath H p q) t) := by
  intro t ht
  rcases le_total t H with e | e
  · rw [frame_left e]; exact l t ⟨ht.1, e⟩
  rw [frame_right m e]
  exact r _ ⟨sub_nonneg.mpr e, by linarith [ht.2]⟩

lemma plane_triangle {x y u v B C : ℝ} (hb : 0 ≤ B) (hc : 0 ≤ C)
    (l : x^2 + y^2 ≤ B^2) (r : u^2 + v^2 ≤ C^2) :
    (x+u)^2 + (y+v)^2 ≤ (B+C)^2 := by
  have h : x*u + y*v ≤ B*C := by
    apply le_of_sq_le_sq _ (mul_nonneg hb hc)
    linarith [mul_le_mul l r (by positivity) (sq_nonneg B), sq_nonneg (x*v-y*u)]
  linarith

def delta (z w : Frame) := (z.ax-w.ax)^2 + (z.ay-w.ay)^2

lemma join_jerk (hj : 0 ≤ J) (l : Safe V A J H p) (r : Safe V A J T q)
    (m : frame p H = frame q 0) :
    ∀ u ∈ Icc 0 (H+T), ∀ t ∈ Icc 0 (H+T),
      delta (frame (joinPath H p q) t) (frame (joinPath H p q) u) ≤ (J*|t-u|)^2 := by
  have ordered (u t : ℝ) (hu : 0 ≤ u) (ht : t ≤ H+T) (hut : u ≤ t) :
      delta (frame (joinPath H p q) t) (frame (joinPath H p q) u) ≤ (J*|t-u|)^2 := by
    rcases le_total t H with e | e
    · rw [frame_left e, frame_left (hut.trans e)]
      exact l.jerk u ⟨hu, hut.trans e⟩ t ⟨hu.trans hut, e⟩
    rw [frame_right m e]
    have mem : t-H ∈ Icc 0 T := ⟨sub_nonneg.mpr e, by linarith⟩
    rcases le_total H u with f | f
    · rw [frame_right m f]
      have k := r.jerk (u-H) ⟨by linarith, by linarith⟩ _ mem
      rw [sub_sub_sub_cancel_right] at k
      exact k
    rw [frame_left f]
    have k := r.jerk 0 ⟨le_rfl, r.time⟩ _ mem
    have j := l.jerk u ⟨hu, f⟩ H ⟨l.time, le_rfl⟩
    rw [r.kx.start, r.ky.start, sub_zero, sub_zero, sub_zero, abs_of_nonneg mem.1] at k
    rw [l.kx.finish, l.ky.finish, zero_sub, zero_sub, abs_of_nonneg (sub_nonneg.mpr f)] at j
    have b := plane_triangle (mul_nonneg hj mem.1) (mul_nonneg hj (sub_nonneg.mpr f)) k j
    rw [show J*(t-H)+J*(H-u) = J*(t-u) by ring, ← sub_eq_add_neg, ← sub_eq_add_neg] at b
    rw [abs_of_nonneg (sub_nonneg.mpr hut)]
    exact b
  intro u hu t ht
  rcases le_total u t with e | e
  · exact ordered u t hu.1 ht.2 e
  have k := ordered t u ht.1 hu.2 e
  rw [abs_sub_comm] at k
  unfold delta at *
  linarith

theorem join_safe (hj : 0 ≤ J) (l : Safe V A J H p) (r : Safe V A J T q)
    (m : frame p H = frame q 0) : Safe V A J (H+T) (joinPath H p q) := by
  exact ⟨add_nonneg l.time r.time,
    join_kin l.time r.time l.kx r.kx (congrArg Frame.x m) (congrArg Frame.vx m),
    join_kin l.time r.time l.ky r.ky (congrArg Frame.y m) (congrArg Frame.vy m),
    join_all (P := fun z => z.vx^2 + z.vy^2 ≤ V^2) m l.speed r.speed,
    join_all (P := fun z => z.ax^2 + z.ay^2 ≤ A^2) m l.accel r.accel,
    join_jerk hj l r m, join_all (P := fun z => z.x ≠ 0 ∨ z.y ≠ 0) m l.avoids r.avoids⟩

end Trajectories.BlendAstra
