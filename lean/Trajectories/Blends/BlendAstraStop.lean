/- Two stopped rotations with their full angular cost. -/
import Trajectories.Blends.BlendAstraPlan

noncomputable section
namespace Trajectories.BlendAstra
open Set
open scoped Real

variable {θ c s V A J L M T H K U d ω : ℝ} {p : Path} {a : ℝ → ℝ}

lemma horizontal {x y v m x' v' : ℝ} (hy : 0 < y) (h : Pulse U A J H a)
    (sign : m^2 = 1) (speed : ∀ t ∈ Icc 0 H, v + m * prim a t ∈ Icc 0 V)
    (endx : x + v*H + m*(H*U/2) = x') (endv : v+m*U = v') :
    Via V A J (Faces 0) H ⟨x,y,v,0,0,0⟩ ⟨x',y,v',0,0,0⟩ := by
  let q : Path := ⟨ramp x v m a, ramp y 0 0 a⟩
  refine ⟨q, ⟨h.change.1, ramp_kin h .., ramp_kin h .., ?_, ?_, ?_, ?_⟩, ?_, ?_, ?_⟩
  · intro t ht
    obtain ⟨lo,hi⟩ := speed t ht
    simpa [q, ramp] using pow_le_pow_left₀ lo hi 2
  · intro t ht
    obtain ⟨lo,hi⟩ := abs_le.mp (h.change.2.2.2.1 t ht)
    simp only [q, ramp, zero_mul, zero_pow (by decide : 2 ≠ 0), add_zero, mul_pow, sign, one_mul]
    exact sq_le_sq' lo hi
  · intro u hu t ht
    obtain ⟨lo,hi⟩ := abs_le.mp (h.change.2.2.2.2.1 u hu t ht)
    simpa [q, ramp, ← mul_sub, mul_pow, sign] using sq_le_sq' lo hi
  · intro t _
    exact Or.inr (by simp [q, ramp, hy.ne'])
  · simp [q, frame, ramp, prim_zero, h.change.2.1]
  · simp [q, frame, ramp, h.area, h.moment, h.change.2.2.1, endx, endv]
  · intro t ht
    exact ⟨_, (speed t ht).1, by simp [frame, q, ramp], by simp [frame, q, ramp]⟩

lemma chord {a : ℝ → ℝ} (g : Angle c s) (hd : 0 < d) (hv : U ≤ V)
    (h : Pulse U A J T a) (fit : d*c = T*U/2) (hj : 0 ≤ J) :
    Via V A J (Faces 0) (T+T) (parked (-c*d) (s*d)) (parked (c*d) (s*d)) := by
  have y := mul_pos g.hs hd
  refine Via.append (y := ⟨0,s*d,U,0,0,0⟩) hj
    (horizontal (m := 1) y h (by norm_num) ?_ (by linarith) (by ring))
    (horizontal (m := -1) y h (by norm_num) ?_ (by linarith) (by ring))
  all_goals
    intro t ht
    obtain ⟨lo,hi⟩ := h.bounds ht
    constructor <;> linarith

/-- The two stationary rotations cost θ/(2ω) each, in addition to the
approach, the rest-to-rest chord and the departure. -/
theorem stopped_upper (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hω : 0 < ω) (hu : 0 < U) (cap : U ≤ V) (hd : 0 < d)
    (fit : d*c = Jerk1D.tStar U A J * U/2)
    (hl : Jerk1D.tStar V A J ≤ flank V 0 d L)
    (hr : Jerk1D.tStar V A J ≤ flank V 0 d M) :
    let τ := flank V 0 d L + 2*Jerk1D.tStar U A J + flank V 0 d M + θ/ω
    ∃ p, Safe V A J τ p ∧ Trip c s V L M τ p ∧ Rate θ ω τ p ∧ Stopped τ p := by
  obtain ⟨b, l⟩ := pulse_at hv ha hj hl
  obtain ⟨z, r⟩ := pulse_at hv ha hj hr
  obtain ⟨_, mid⟩ := (chord g.toAngle hd cap (optimal_pulse hu.le ha hj) fit hj.le).constant hω.le
  have incoming := inbound (V := V) (P := Faces (-(θ/2))) g.toAngle le_rfl hd
    (show Pulse (V-0) A J (flank V 0 d L) b by simpa using l)
    (fun _ _ u hu _ => ⟨-u, by linarith [hu.2],
      by simp [g.cos, mul_comm], by simp [g.sin, mul_comm]⟩)
  have outgoing := outbound (V := V) (P := Faces (θ/2)) g.toAngle le_rfl hd
    (show Pulse (V-0) A J (flank V 0 d M) z by simpa using r)
    (fun _ _ u hu _ => ⟨u, hu.1, by simp [g.cos, mul_comm], by simp [g.sin, mul_comm]⟩)
  have dist (X : ℝ) : outer V 0 d (flank V 0 d X) = X := by
    unfold outer flank
    simp only [add_zero]; field_simp; ring
  rw [dist, show ray (-c) s d (-0) = parked (-c*d) (s*d) by simp [ray, parked]] at incoming
  rw [dist, show ray c s d 0 = parked (c*d) (s*d) by simp [ray, parked]] at outgoing
  obtain ⟨_, ip⟩ := incoming.constant hω.le
  obtain ⟨_, op⟩ := outgoing.constant hω.le
  have first := turn_in_place (V := V) (A := A) (J := J) (X := -c*d)
    (mul_pos g.hs hd) hω (show -(θ/2) ≤ 0 by linarith [g.pos])
  have second := turn_in_place (V := V) (A := A) (J := J) (X := c*d)
    (mul_pos g.hs hd) hω (show 0 ≤ θ/2 by linarith [g.pos])
  have rest := ((first.append hj.le mid).append hj.le second).append hj.le op
  have full := ip.append hj.le rest
  dsimp only
  rw [show flank V 0 d L + 2*Jerk1D.tStar U A J + flank V 0 d M + θ/ω =
    flank V 0 d L + (((0 - -(θ/2))/ω + (Jerk1D.tStar U A J + Jerk1D.tStar U A J) +
      (θ/2-0)/ω) + flank V 0 d M) by ring]
  refine ⟨_, full.safe, ?_, full.rate, flank V 0 d L,
    ⟨ip.safe.time, le_add_of_nonneg_right rest.safe.time⟩, ?_, ?_⟩
  · have vx := full.start
    have vy := full.finish
    simp only [frame, ray, Frame.mk.injEq] at vx vy
    constructor <;> linarith
  · exact congrArg Frame.vx ((frame_left le_rfl).trans ip.finish)
  · exact congrArg Frame.vy ((frame_left le_rfl).trans ip.finish)

end Trajectories.BlendAstra
