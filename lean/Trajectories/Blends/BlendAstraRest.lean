/- At a stop the tool orientation is continuous, so the acceleration
must vanish. Two time-optimal scalar speed changes would meet at B. -/
import Trajectories.Blends.BlendAstraRate

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set Filter Topology

variable {θ c s V A J L M T t ω : ℝ} {p : Path}

def Stopped (T : ℝ) (p : Path) := ∃ t ∈ Icc 0 T, p.x.v t = 0 ∧ p.y.v t = 0

/-- The forward component in the *fixed* direction φ(t) has a local
minimum at the stop. The normal component of acceleration is zero too. -/
theorem stop_acceleration (h : Safe V A J T p) (d : Rate θ ω T p)
    (ht : t ∈ Icc 0 T) (x : p.x.v t = 0) (y : p.y.v t = 0) :
    p.x.a t = 0 ∧ p.y.a t = 0 := by
  rcases ht.1.eq_or_lt with z | z
  · rw [← z]; exact ⟨h.kx.start, h.ky.start⟩
  rcases ht.2.eq_or_lt with w | w
  · rw [w]; exact ⟨h.kx.finish, h.ky.finish⟩
  obtain ⟨φ, φ', u, d⟩ := d
  have mem := Icc_mem_nhds z w
  have cont : ContinuousAt φ t := (d.cont t ht).continuousAt mem
  have pos : ∀ᶠ r in 𝓝 t, 0 < Real.cos (φ r - φ t) :=
    (Real.continuous_cos.continuousAt.tendsto.comp (cont.sub_const (φ t))).eventually
      (lt_mem_nhds (by simp))
  let f (r : ℝ) := p.x.v r * Real.cos (φ t) + p.y.v r * Real.sin (φ t)
  have low : IsLocalMin f t := by
    filter_upwards [mem, pos] with r hr hp
    obtain ⟨nn, vx, vy⟩ := d.velocity r hr
    simp only [f, x, y, zero_mul, add_zero, vx, vy]
    rw [Real.cos_sub] at hp
    linarith [mul_nonneg nn hp.le]
  have tang := low.hasDerivAt_eq_zero
    (((h.kx.acceleration ⟨z,w⟩).mul_const (Real.cos (φ t))).add
      ((h.ky.acceleration ⟨z,w⟩).mul_const (Real.sin (φ t))))
  have normal := d.normal h ⟨z,w⟩
  obtain ⟨_, vx, vy⟩ := d.velocity t ht
  have unit := Real.cos_sq_add_sin_sq (φ t)
  have zero : u t = 0 := by
    rw [x] at vx
    rw [y] at vy
    linear_combination -Real.cos (φ t) * vx - Real.sin (φ t) * vy - u t * unit
  rw [zero, zero_mul] at normal
  constructor
  · linear_combination Real.cos (φ t) * tang - Real.sin (φ t) * normal - p.x.a t * unit
  · linear_combination Real.sin (φ t) * tang + Real.cos (φ t) * normal - p.y.a t * unit

/-- If the earliest possible stop is achieved, it must lie on the
incoming line: the entire acceleration envelope is spent braking. -/
lemma earliest_stop (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p)
    (ht : t ∈ Icc 0 T) (x : p.x.v t = 0) (y : p.y.v t = 0)
    (ax : p.x.a t = 0) (ay : p.y.a t = 0) :
    Jerk1D.tStar V A J ≤ t ∧
    (t = Jerk1D.tStar V A J → s*p.x.x t + c*p.y.x t = 0) := by
  let q := proj (-c) s p
  let n := proj s c p
  have k : Kinematics T q := proj_kin h
  have kn : Kinematics T n := proj_kin h
  have h0 : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, h.time⟩
  have tp : 0 < t := by
    rcases ht.1.eq_or_lt with z | z
    · rw [← z, e.vx₀] at x
      exact absurd x (mul_pos hv g.hc).ne'
    exact z
  have sub : Icc 0 t ⊆ Icc 0 T := Icc_subset_Icc le_rfl ht.2
  have unit : (-c)^2 + s^2 = 1 := by simpa using g.unit
  have change : Jerk1D.Changes V A J t q.a := by
    refine ⟨ht.1, k.start, by simp [q, proj, ax, ay], ?_, ?_, ?_⟩
    · exact fun r hr => proj_abs unit ha.le (h.accel _ (sub hr))
    · intro u hu v hv'
      have b := proj_abs unit (mul_nonneg hj.le (abs_nonneg _)) (h.jerk _ (sub hu) _ (sub hv'))
      simp only [q, proj]
      convert b using 2
      ring
    · rw [← k.dv _ h0 _ ht]
      simp only [q, proj, x, y, e.vx₀, e.vy₀]
      linarith [congrArg (fun r => V*r) g.unit]
  refine ⟨(Jerk1D.exists_changes_iff hv.le ha hj).mp ⟨_, change⟩, ?_⟩
  intro eq
  have pulse : Pulse V A J t (Position1D.profile A J t) := by
    rw [eq]; exact optimal_pulse hv.le ha hj
  have le (r : ℝ) (hr : r ∈ Icc 0 t) : q.a r ≤ Position1D.profile A J t r := by
    obtain ⟨a,b,d⟩ := Position1D.Moves.le_bounds change hr
    exact le_min a (le_min b d)
  have nz (r : ℝ) (hr : r ∈ Icc 0 t) : n.a r = 0 := by
    have sat : q.a r = Position1D.profile A J t r := by
      rcases (le r hr).eq_or_lt with z | z
      · exact z
      have lt := integral_lt_integral_of_continuousOn_of_le_of_exists_lt tp
        (k.ca.mono sub) pulse.cont.continuousOn (fun a ha' => le a ⟨ha'.1.le,ha'.2⟩)
        ⟨r, hr, z⟩
      rw [change.2.2.2.2.2, pulse.change.2.2.2.2.2] at lt
      exact (lt_irrefl _ lt).elim
    have env : p.x.a r^2 + p.y.a r^2 ≤ Position1D.profile A J t r ^ 2 := by
      have l := h.jerk _ h0 _ (sub hr)
      have b := h.jerk _ (sub hr) _ ht
      rw [h.kx.start, h.ky.start, sub_zero, sub_zero, sub_zero, abs_of_nonneg hr.1] at l
      rw [ax, ay, zero_sub, zero_sub, neg_sq, neg_sq, abs_of_nonneg (sub_nonneg.mpr hr.2)] at b
      unfold Position1D.profile
      rcases min_choice A (min (J*r) (J*(t-r))) with z | z
      · rw [z]; exact h.accel _ (sub hr)
      rw [z]
      rcases min_choice (J*r) (J*(t-r)) with w | w
      · rw [w]; exact l
      · rw [w]; exact b
    have decomp : q.a r^2 + n.a r^2 = p.x.a r^2 + p.y.a r^2 := by
      simp only [q, n, proj]
      linear_combination (p.x.a r^2 + p.y.a r^2) * g.unit
    rw [sat] at decomp
    nlinarith
  have nv (r : ℝ) (hr : r ∈ Icc 0 t) : n.v r = 0 := by
    have b := kn.dv _ h0 _ (sub hr)
    have z : (∫ a in (0)..r, n.a a) = ∫ _ in (0)..r, (0 : ℝ) := by
      refine integral_congr fun a ha' => ?_
      rw [uIcc_of_le hr.1] at ha'
      exact nz a ⟨ha'.1, ha'.2.trans hr.2⟩
    rw [z, intervalIntegral.integral_zero] at b
    simp only [n, proj, e.vx₀, e.vy₀] at b ⊢
    linarith
  have b := kn.dx _ h0 _ ht
  have z : (∫ r in (0)..t, n.v r) = ∫ _ in (0)..t, (0 : ℝ) :=
    integral_congr (by rw [uIcc_of_le ht.1]; exact nv)
  rw [z, intervalIntegral.integral_zero] at b
  simp only [n, proj, e.x₀, e.y₀] at b
  linarith

/-- Time outside a dwell. Equality would put its location on both lines,
hence at forbidden B. Only the endpoints of the dwell need to be checked. -/
lemma outside_dwell {u : ℝ} (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (d : Rate θ ω T p)
    (hu : u ∈ Icc 0 T) (ux : p.x.v u = 0) (uy : p.y.v u = 0)
    (ht : t ∈ Icc 0 T) (x : p.x.v t = 0) (y : p.y.v t = 0)
    (ex : p.x.x u = p.x.x t) (ey : p.y.x u = p.y.x t) :
    2 * Jerk1D.tStar V A J + (t-u) < T := by
  obtain ⟨au, bu⟩ := stop_acceleration h d hu ux uy
  obtain ⟨ax, ay⟩ := stop_acceleration h d ht x y
  obtain ⟨l, left⟩ := earliest_stop g.toAngle hv ha hj h e hu ux uy au bu
  obtain ⟨r, right⟩ := earliest_stop g.toAngle hv ha hj (mirror_safe h) (mirror_trip e)
    (rev_mem ht) (by simp [mirror,x]) (by simp [mirror,y]) (by simp [mirror,ax]) (by simp [mirror,ay])
  by_contra! bad
  have f := left (by linarith)
  have b := right (by linarith)
  rw [ex, ey] at f
  simp only [mirror, sub_sub_cancel] at b
  rcases h.avoids t ht with z | z
  · exact z (mul_left_cancel₀ g.hs.ne' (by linarith : s*p.x.x t = s*0))
  · exact z (mul_left_cancel₀ g.hc.ne' (by linarith : c*p.y.x t = c*0))

theorem stopped_strict (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (d : Rate θ ω T p)
    (stop : Stopped T p) : 2 * Jerk1D.tStar V A J < T := by
  obtain ⟨t, ht, x, y⟩ := stop
  simpa using outside_dwell g hv ha hj h e d ht x y ht x y rfl rfl

/-- The angular cost of an in-place turn adds to the two translational
speed changes. This does not charge turning done while moving twice. -/
theorem dwell_bound {u : ℝ} {φ φ' speed : ℝ → ℝ} (g : Turn θ c s)
    (hv : 0 < V) (ha : 0 < A) (hj : 0 < J) (hω : 0 < ω)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (d : Heading θ ω T p φ φ' speed)
    (hu : 0 ≤ u) (ord : u ≤ t) (ht : t ≤ T)
    (rest : ∀ z ∈ Icc u t, p.x.v z = 0 ∧ p.y.v z = 0) :
    2 * Jerk1D.tStar V A J + |φ t - φ u|/ω < T := by
  have a := rest u (left_mem_Icc.mpr ord)
  have b := rest t (right_mem_Icc.mpr ord)
  have same {q : Axis} (k : Kinematics T q) (z : ∀ r ∈ Icc u t, q.v r = 0) :
      q.x u = q.x t := by
    have eq := k.dx u ⟨hu, ord.trans ht⟩ t ⟨hu.trans ord, ht⟩
    have zero : (∫ r in u..t, q.v r) = ∫ _ in u..t, (0 : ℝ) :=
      integral_congr (by rw [uIcc_of_le ord]; exact z)
    rw [zero, intervalIntegral.integral_zero] at eq
    exact (sub_eq_zero.mp eq).symm
  have k := outside_dwell g hv ha hj h e ⟨_, _, _, d⟩ ⟨hu, ord.trans ht⟩ a.1 a.2
    ⟨hu.trans ord, ht⟩ b.1 b.2 (same h.kx fun z hz => (rest z hz).1)
    (same h.ky fun z hz => (rest z hz).2)
  exact lt_of_le_of_lt (add_le_add le_rfl ((div_le_iff₀ hω).mpr
    (by linarith [d.elapsed hu ord ht]))) k

/-- The old either/or is replaced by a universal angular bound AND
an additional strict lower bound whenever there is a stop. -/
theorem rate_or_stop (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (d : Rate θ ω T p) :
    θ ≤ ω*T ∧ (rolling T p ∨ 2 * Jerk1D.tStar V A J < T) := by
  refine ⟨rate_time_bound g.pos g.lt h.time d, ?_⟩
  by_cases move : rolling T p
  · exact Or.inl move
  unfold rolling at move
  push Not at move
  obtain ⟨z, hz, k⟩ := move
  exact Or.inr (stopped_strict g hv ha hj h e d ⟨z, hz, by nlinarith, by nlinarith⟩)

end Trajectories.BlendAstra
