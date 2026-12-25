/- Scenario 2: a continuous tool orientation, including through stops.
The Cartesian inequality is useful for lifting strictly forward paths only. -/
import Trajectories.Blends.BlendAstraTime

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set Filter Topology
open scoped Real

variable {θ c s V A J L M T t ω : ℝ} {p : Path} {φ φ' speed : ℝ → ℝ}

def rolling (T : ℝ) (p : Path) := ∀ t ∈ Icc 0 T, 0 < p.x.v t^2 + p.y.v t^2

/-- A bound on every subinterval, even one spent entirely at rest.
Take a right limit at the left endpoint, where no derivative is required. -/
theorem Heading.elapsed (d : Heading θ ω T p φ φ' speed) {u v : ℝ}
    (hu : 0 ≤ u) (huv : u ≤ v) (hv : v ≤ T) : |φ v - φ u| ≤ ω*(v-u) := by
  rcases huv.eq_or_lt with e | e
  · simp [e]
  have sub := Icc_subset_Icc hu hv
  have lm : Tendsto φ (𝓝[>] u) (𝓝 (φ u)) :=
    (d.cont u (sub (left_mem_Icc.mpr huv))).mono_left
      (nhdsWithin_le_of_mem (mem_of_superset (Icc_mem_nhdsGT e) sub))
  have id' : Tendsto (fun z : ℝ => z) (𝓝[>] u) (𝓝 u) := nhdsWithin_le_nhds
  apply le_of_tendsto_of_tendsto (lm.const_sub (φ v)).abs ((id'.const_sub v).const_mul ω)
  filter_upwards [Ioo_mem_nhdsGT e] with z hz
  have inner : Ico z v ⊆ Ioo 0 T := fun _ hx =>
    ⟨(hu.trans_lt hz.1).trans_le hx.1, hx.2.trans_le hv⟩
  have k := norm_image_sub_le_of_norm_deriv_right_le_segment
    (d.cont.mono (Icc_subset_Icc (hu.trans hz.1.le) hv))
    (fun x hx => (d.deriv x (inner hx)).Ici_of_Ioi)
    (C := ω) (fun x hx => by rw [Real.norm_eq_abs]; exact d.bound x (inner hx))
    v ⟨hz.2.le, le_rfl⟩
  simpa only [Real.norm_eq_abs] using k

theorem rate_time_bound (_hθ : 0 < θ) (hπ : θ < π) (hT : 0 ≤ T)
    (d : Rate θ ω T p) : θ ≤ ω*T := by
  obtain ⟨φ, φ', speed, h⟩ := d
  obtain ⟨m, finish⟩ := h.finish
  have k := h.elapsed le_rfl hT le_rfl
  rw [finish, h.start, sub_zero] at k
  obtain ⟨lo, hi⟩ := abs_le.mp k
  by_cases hm : 0 ≤ m
  · have hm' : (0 : ℝ) ≤ m := by exact_mod_cast hm
    linarith [mul_nonneg (show 0 ≤ 2*π by positivity) hm']
  · have hm' : (m : ℝ) ≤ -1 := by exact_mod_cast (show m ≤ -1 by omega)
    linarith [mul_le_mul_of_nonneg_left hm' (show 0 ≤ 2*π by positivity)]

theorem rate_time_le (hθ : 0 < θ) (hπ : θ < π) (hω : 0 < ω)
    (h : Safe V A J T p) (d : Rate θ ω T p) : θ/ω ≤ T :=
  (div_le_iff₀ hω).mpr (by linarith [rate_time_bound hθ hπ h.time d])

lemma Kinematics.acceleration {q : Axis} (h : Kinematics T q) (ht : t ∈ Ioo 0 T) :
    HasDerivAt q.v (q.a t) t := by
  have mem : t ∈ Icc 0 T := ⟨ht.1.le, ht.2.le⟩
  have := Fact.mk mem
  have d : HasDerivWithinAt (fun u => ∫ z in (0)..u, q.a z) (q.a t) (Icc 0 T) t :=
    integral_hasDerivWithinAt_right
      ((h.ca.mono (Icc_subset_Icc le_rfl mem.2)).intervalIntegrable_of_Icc mem.1)
      (h.ca.stronglyMeasurableAtFilter_nhdsWithin measurableSet_Icc t) (h.ca t mem)
  have f (u : ℝ) (hu : u ∈ Icc 0 T) : q.v u = (∫ z in (0)..u, q.a z) + q.v 0 :=
    sub_eq_iff_eq_add.mp (h.dv 0 ⟨le_rfl, ht.1.le.trans ht.2.le⟩ u hu)
  exact ((d.add_const (q.v 0)).congr f (f t mem)).hasDerivAt (Icc_mem_nhds ht.1 ht.2)

/-- Differentiate the zero normal component instead of differentiating speed. -/
lemma Heading.normal (d : Heading θ ω T p φ φ' speed) (h : Safe V A J T p)
    (ht : t ∈ Ioo 0 T) :
    p.y.a t * Real.cos (φ t) - p.x.a t * Real.sin (φ t) = speed t * φ' t := by
  have f (z : ℝ) (hz : z ∈ Icc 0 T) :
      (0 : ℝ) = p.y.v z * Real.cos (φ z) - p.x.v z * Real.sin (φ z) := by
    obtain ⟨_, x, y⟩ := d.velocity z hz
    rw [x,y]; ring
  have dx := (h.kx.acceleration ht).hasDerivWithinAt (s := Ioi t)
  have dy := (h.ky.acceleration ht).hasDerivWithinAt (s := Ioi t)
  have hd := (dy.mul (d.deriv t ht).cos).sub (dx.mul (d.deriv t ht).sin)
  have mem : t ∈ Icc 0 T := ⟨ht.1.le, ht.2.le⟩
  have zero := hd.congr_of_eventuallyEq (f₁ := fun _ => (0 : ℝ)) (by
    filter_upwards [Ioc_mem_nhdsGT ht.2] with z hz
    exact f z ⟨ht.1.le.trans hz.1.le, hz.2⟩) (f t mem)
  have eq := (zero.derivWithin (uniqueDiffWithinAt_Ioi t)).symm.trans
    ((hasDerivAt_const t (0 : ℝ)).hasDerivWithinAt.derivWithin (uniqueDiffWithinAt_Ioi t))
  obtain ⟨_, x, y⟩ := d.velocity t mem
  rw [x,y] at eq
  linarith [congrArg (fun a => speed t * φ' t * a) (Real.sin_sq_add_cos_sq (φ t))]

theorem Rate.cross (d : Rate θ ω T p) (h : Safe V A J T p) (hω : 0 ≤ ω) :
    CrossBound ω T p := by
  obtain ⟨φ, φ', u, d⟩ := d
  intro t ht
  rcases ht.1.eq_or_lt with e | e
  · rw [← e, h.kx.start, h.ky.start, mul_zero, mul_zero, sub_zero, abs_zero]; positivity
  rcases ht.2.eq_or_lt with f | f
  · rw [f, h.kx.finish, h.ky.finish, mul_zero, mul_zero, sub_zero, abs_zero]; positivity
  obtain ⟨_, x, y⟩ := d.velocity t ht
  have det : p.x.v t*p.y.a t - p.y.v t*p.x.a t = u t^2 * φ' t := by
    rw [x,y]
    linear_combination u t * d.normal h ⟨e,f⟩
  have norm : p.x.v t^2 + p.y.v t^2 = u t^2 := by
    rw [x,y]
    linear_combination u t^2 * Real.cos_sq_add_sin_sq (φ t)
  rw [det, norm, abs_mul, abs_of_nonneg (sq_nonneg _), mul_comm ω]
  exact mul_le_mul_of_nonneg_left (d.bound t ⟨e,f⟩) (sq_nonneg _)

/-- Lift a forward Cartesian path to the principal continuous arctangent.
Positivity is proved for our witnesses, not imposed on competitors. -/
theorem rate_of_forward (g : Turn θ c s) (hv : 0 < V) (h : Safe V A J T p)
    (e : Trip c s V L M T p) (b : CrossBound ω T p)
    (fwd : ∀ z ∈ Icc 0 T, 0 < p.x.v z) : Rate θ ω T p := by
  let φ (z : ℝ) := Real.arctan (p.y.v z / p.x.v z)
  let a (z : ℝ) := (p.x.v z*p.y.a z - p.y.v z*p.x.a z)/(p.x.v z^2+p.y.v z^2)
  let u (z : ℝ) := p.x.v z / Real.cos (φ z)
  have norm (z : ℝ) (hz : z ∈ Icc 0 T) : 0 < p.x.v z^2 + p.y.v z^2 :=
    add_pos_of_pos_of_nonneg (pow_pos (fwd z hz) 2) (sq_nonneg _)
  have angle : Real.arctan (V*s/(V*c)) = θ/2 := by
    rw [mul_div_mul_left _ _ hv.ne', g.sin, g.cos, ← Real.tan_eq_sin_div_cos]
    exact Real.arctan_tan (by linarith [g.pos, g.lt]) (by linarith [g.lt])
  refine ⟨φ, a, u, Real.continuous_arctan.comp_continuousOn
    (h.ky.cv.div h.kx.cv (fun z hz => (fwd z hz).ne')), ?_, ?_, ?_, ?_, ?_⟩
  · intro z hz
    have hx := fwd z ⟨hz.1.le, hz.2.le⟩
    have hd := ((h.ky.acceleration hz).div (h.kx.acceleration hz) hx.ne').arctan
    apply HasDerivAt.hasDerivWithinAt
    convert hd using 1
    simp only [a, Pi.div_apply]
    have hp := norm z ⟨hz.1.le, hz.2.le⟩
    field_simp
  · intro z hz
    have mem : z ∈ Icc 0 T := ⟨hz.1.le, hz.2.le⟩
    dsimp only [a]
    rw [abs_div, abs_of_pos (norm z mem)]
    exact (div_le_iff₀ (norm z mem)).mpr (b z mem)
  · intro z hz
    have hx := fwd z hz
    have hc : 0 < Real.cos (φ z) := Real.cos_arctan_pos _
    have tan : Real.sin (φ z) / Real.cos (φ z) = p.y.v z / p.x.v z := by
      rw [← Real.tan_eq_sin_div_cos]; exact Real.tan_arctan _
    refine ⟨(div_pos hx hc).le, (div_mul_cancel₀ _ hc.ne').symm, ?_⟩
    dsimp only [u]
    rw [div_mul_eq_mul_div, mul_div_assoc, tan, mul_div_cancel₀ _ hx.ne']
  · simp only [φ, e.vx₀, e.vy₀, neg_div, Real.arctan_neg, angle]
  · exact ⟨0, by simp [φ, e.vx₁, e.vy₁, angle]⟩

theorem sweep_rate {a : ℝ → ℝ} (g : Turn θ c s) (hv : 0 < V)
    (h : Pulse (2*(V*s)) A J T a) (hω : 0 ≤ ω) (fit : A ≤ ω*(V*c)) :
    Rate θ ω T (sweep c s V T a) :=
  rate_of_forward g hv (sweep_safe g.toAngle hv h) (sweep_trip h)
    (sweep_cross g.toAngle hv h hω fit) (fun _ _ => by simpa [sweep, ramp] using mul_pos hv g.hc)

theorem rate_isLeast (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hω : 0 ≤ ω) (fit : A ≤ ω * (V*c)) :
    let l := leg s V A J
    IsLeast (times c s V A J l l (Rate θ ω)) (duration s V A J) := by
  have h := optimal_pulse (show 0 ≤ 2 * (V*s) by have := g.hs; positivity) ha hj
  exact ⟨⟨_, sweep_safe g.toAngle hv h, sweep_trip h, sweep_rate g hv h hω fit⟩,
    fun _ ⟨_, k, e, _⟩ => transverse_bound g.hs hv ha hj k e⟩

end Trajectories.BlendAstra
