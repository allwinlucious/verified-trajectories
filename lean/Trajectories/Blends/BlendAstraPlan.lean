/- Oriented phases. The outgoing phase supplies the right derivative at
each join. Neither translational nor angular time disappears at a join. -/
import Trajectories.Blends.BlendAstraUpper
import Trajectories.Blends.BlendAstraRest

noncomputable section
namespace Trajectories.BlendAstra
open Set

def Faces (α : ℝ) (z : Frame) : Prop :=
  ∃ u : ℝ, 0 ≤ u ∧ z.vx = u*Real.cos α ∧ z.vy = u*Real.sin α

structure Plan (V A J ω T : ℝ) (x y : Frame) (α β : ℝ) (p : Path) : Prop where
  safe : Safe V A J T p
  start : frame p 0 = x
  finish : frame p T = y
  steer : ∃ φ : ℝ → ℝ, ContinuousOn φ (Icc 0 T) ∧ φ 0 = α ∧ φ T = β ∧
    (∀ t ∈ Icc 0 T, Faces (φ t) (frame p t)) ∧
    ∀ t ∈ Ico 0 T, ∃ a : ℝ, |a| ≤ ω ∧ HasDerivWithinAt φ a (Ioi t) t

variable {V A J ω T H α β γ θ c s L M : ℝ} {x y z : Frame} {p q : Path}

lemma Plan.append (hj : 0 ≤ J) (l : Plan V A J ω H x y α β p)
    (r : Plan V A J ω T y z β γ q) :
    Plan V A J ω (H+T) x z α γ (joinPath H p q) := by
  have m := l.finish.trans r.start.symm
  obtain ⟨f, cf, f₀, f₁, vf, df⟩ := l.steer
  obtain ⟨g, cg, g₀, g₁, vg, dg⟩ := r.steer
  have matchAt := f₁.trans g₀.symm
  have endT := le_add_of_nonneg_right (a := H) r.safe.time
  refine ⟨join_safe hj l.safe r.safe m, (frame_left l.safe.time).trans l.start, ?_,
    glue H f g, glue_cont l.safe.time r.safe.time cf cg matchAt,
    (glue_left l.safe.time).trans f₀, ?_, ?_, ?_⟩
  · rw [frame_right m endT, add_sub_cancel_left, r.finish]
  · rw [glue_right matchAt endT, add_sub_cancel_left, g₁]
  · intro t ht
    rcases le_total t H with e | e
    · rw [frame_left e, glue_left e]; exact vf t ⟨ht.1,e⟩
    rw [frame_right m e, glue_right matchAt e]
    exact vg _ ⟨sub_nonneg.mpr e, by linarith [ht.2]⟩
  · intro t ht
    rcases lt_or_ge t H with e | e
    · obtain ⟨a, b, d⟩ := df _ ⟨ht.1, e⟩
      refine ⟨a, b, d.congr_of_eventuallyEq ?_ (glue_left e.le)⟩
      filter_upwards [Ioc_mem_nhdsGT e] with u hu using glue_left hu.2
    · obtain ⟨a, b, d⟩ := dg (t-H) ⟨sub_nonneg.mpr e, by linarith [ht.2]⟩
      have sub : HasDerivWithinAt (fun u : ℝ => u-H) 1 (Ioi t) t :=
        ((hasDerivAt_id t).sub_const H).hasDerivWithinAt
      have shifted : HasDerivWithinAt (fun u => g (u-H)) a (Ioi t) t := by
        simpa only [Function.comp_def, mul_one] using
          d.comp t sub (fun u hu => show t-H < u-H from sub_lt_sub_right hu H)
      refine ⟨a, b, shifted.congr_of_eventuallyEq ?_ (glue_right matchAt e)⟩
      filter_upwards [(self_mem_nhdsWithin : Ioi t ∈ nhdsWithin t (Ioi t))] with u hu
      exact glue_right matchAt (e.trans (le_of_lt hu))

lemma Plan.rate (h : Plan V A J ω T x y (-(θ/2)) (θ/2) p) : Rate θ ω T p := by
  obtain ⟨f, cf, f₀, f₁, vf, df⟩ := h.steer
  unfold Faces at vf
  choose! u vu using vf
  choose! a da using df
  exact ⟨f, a, u, cf, fun t ht => (da t ⟨ht.1.le, ht.2⟩).2,
    fun t ht => (da t ⟨ht.1.le, ht.2⟩).1, vu, f₀, 0, by simpa using f₁⟩

lemma Via.constant (hω : 0 ≤ ω) (h : Via V A J (Faces α) T x y) :
    ∃ p, Plan V A J ω T x y α α p := by
  obtain ⟨p, k, start, finish, face⟩ := h
  exact ⟨p, k, start, finish, fun _ => α, continuousOn_const, rfl, rfl, face,
    fun t _ => ⟨0, by simpa using hω, (hasDerivAt_const t α).hasDerivWithinAt⟩⟩

def parked (x y : ℝ) : Frame := ⟨x,y,0,0,0,0⟩

def still (x : ℝ) : Axis := ⟨fun _ => x, fun _ => 0, fun _ => 0⟩

lemma still_kin (x T : ℝ) : Kinematics T (still x) := by
  refine ⟨continuousOn_const, continuousOn_const, ?_, ?_, rfl, rfl⟩ <;>
    intro u _ t _ <;> simp [still]

/-- A stationary rotation through β−α consumes exactly (β−α)/ω. -/
theorem turn_in_place {X Y : ℝ} (hy : 0 < Y) (hω : 0 < ω) (order : α ≤ β) :
    Plan V A J ω ((β-α)/ω) (parked X Y) (parked X Y) α β ⟨still X, still Y⟩ := by
  refine ⟨⟨div_nonneg (sub_nonneg.mpr order) hω.le, still_kin .., still_kin ..,
    ?_, ?_, ?_, fun _ _ => Or.inr hy.ne'⟩, rfl, rfl, fun t => α+ω*t, by fun_prop,
    by simp, by simp only [mul_div_cancel₀ _ hω.ne']; ring, ?_, ?_⟩
  · intro t _; simp [still, sq_nonneg]
  · intro t _; simp [still, sq_nonneg]
  · intro u _ t _; simp [still, sq_nonneg]
  · intro t _
    exact ⟨0, le_rfl, by simp [frame, still], by simp [frame, still]⟩
  · intro t _
    refine ⟨ω, (abs_of_pos hω).le, HasDerivAt.hasDerivWithinAt ?_⟩
    simpa using ((hasDerivAt_id t).const_mul ω).const_add α

end Trajectories.BlendAstra
