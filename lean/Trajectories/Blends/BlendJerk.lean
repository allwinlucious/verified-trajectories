/- Lower bounds for jerk-limited corner blends (docs/blends.md). -/
import Trajectories.Blends.BlendZone
import Trajectories.Blends.BlendAstraRate
import Trajectories.Blends.BlendAstraUpper

noncomputable section

namespace Trajectories.BlendJerk

open BlendAstra MeasureTheory intervalIntegral Set Filter
open scoped Real Topology

variable {V A J θ ω c s L M T r : ℝ} {p : Path} {φ φ' u : ℝ → ℝ}

private theorem heading_speed_sq (d : Heading θ ω T p φ φ' u) {t : ℝ}
    (ht : t ∈ Icc 0 T) : p.x.v t ^ 2 + p.y.v t ^ 2 = u t ^ 2 := by
  obtain ⟨_, hx, hy⟩ := d.velocity t ht
  rw [hx, hy]
  linear_combination u t ^ 2 * Real.cos_sq_add_sin_sq (φ t)

/-- The Cartesian acceleration projects onto the tangential and normal
components of the tool frame, including at a stop. The endpoint speeds
are the cruise speeds prescribed by the trip. -/
theorem accMotion_of_heading (hV : 0 < V) (h : Safe V A J T p)
    (d : Heading θ ω T p φ φ' u) (g : Angle c s) (e : Trip c s V L M T p) :
    BlendZone.AccMotion V A T u φ
      (fun t => p.x.a t * Real.cos (φ t) + p.y.a t * Real.sin (φ t)) φ' ∧
      Blend.TurnRate ω T φ' ∧ φ 0 = -(θ / 2) ∧
      (∃ m : ℤ, φ T = θ / 2 + 2 * π * m) := by
  have project (t : ℝ) (ht : t ∈ Icc 0 T) :
      u t = p.x.v t * Real.cos (φ t) + p.y.v t * Real.sin (φ t) := by
    obtain ⟨_, hx, hy⟩ := d.velocity t ht
    rw [hx, hy]
    linear_combination -u t * Real.cos_sq_add_sin_sq (φ t)
  have hc := Real.continuous_cos.comp_continuousOn d.cont
  have hs := Real.continuous_sin.comp_continuousOn d.cont
  have cu := ((h.kx.cv.mul hc).add (h.ky.cv.mul hs)).congr project
  have hu (t : ℝ) (ht : t ∈ Ioo 0 T) :
      HasDerivWithinAt u (p.x.a t * Real.cos (φ t) + p.y.a t * Real.sin (φ t)) (Ioi t) t := by
    have mem : t ∈ Icc 0 T := ⟨ht.1.le, ht.2.le⟩
    have dx := (h.kx.acceleration ht).hasDerivWithinAt (s := Ioi t)
    have dy := (h.ky.acceleration ht).hasDerivWithinAt (s := Ioi t)
    have hd := (dx.mul (d.deriv t ht).cos).add (dy.mul (d.deriv t ht).sin)
    have coeff :
        p.x.a t * Real.cos (φ t) + p.x.v t * (-Real.sin (φ t) * φ' t) +
            (p.y.a t * Real.sin (φ t) + p.y.v t * (Real.cos (φ t) * φ' t)) =
          p.x.a t * Real.cos (φ t) + p.y.a t * Real.sin (φ t) := by
      rw [(d.velocity t mem).2.1, (d.velocity t mem).2.2]
      ring
    rw [coeff] at hd
    exact hd.congr_of_eventuallyEq (by
      filter_upwards [Ioc_mem_nhdsGT ht.2] with z hz
      exact project z ⟨ht.1.le.trans hz.1.le, hz.2⟩) (project t mem)
  have hi : IntervalIntegrable φ' volume 0 T := by
    let D (t : ℝ) := derivWithin φ (Ioi t) t
    rw [intervalIntegrable_iff_integrableOn_Ioo_of_le h.time]
    apply (integrableOn_congr_fun (g := D) (fun t ht =>
      ((d.deriv t ht).derivWithin (uniqueDiffWithinAt_Ioi t)).symm) measurableSet_Ioo).mpr
    apply Measure.integrableOn_of_bounded measure_Ioo_lt_top.ne
      (stronglyMeasurable_derivWithin_Ioi φ).aestronglyMeasurable
    filter_upwards [ae_restrict_mem measurableSet_Ioo] with t ht
    simpa [D, Real.norm_eq_abs, (d.deriv t ht).derivWithin (uniqueDiffWithinAt_Ioi t)]
      using d.bound t ht
  have endSpeed {t : ℝ} (ht : t ∈ Icc 0 T)
      (hx : p.x.v t = V * c) (hy : p.y.v t ^ 2 = (V * s) ^ 2) : u t = V := by
    have sq := heading_speed_sq d ht
    rw [hx, hy] at sq
    have eq : u t ^ 2 = V ^ 2 := by linear_combination -sq + V ^ 2 * g.unit
    exact le_antisymm (le_of_sq_le_sq eq.le hV.le)
      (le_of_sq_le_sq eq.ge (d.velocity t ht).1)
  refine ⟨⟨h.time, cu, d.cont, hu, d.deriv,
    ((h.kx.ca.mul hc).add (h.ky.ca.mul hs)).intervalIntegrable_of_Icc h.time, hi,
    fun t ht => ⟨(d.velocity t ht).1, le_of_sq_le_sq
      ((heading_speed_sq d ht).ge.trans (h.speed t ht)) hV.le⟩,
    ?_, endSpeed ⟨le_rfl, h.time⟩ e.vx₀ (by rw [e.vy₀, neg_sq]),
    endSpeed ⟨h.time, le_rfl⟩ e.vx₁ (by rw [e.vy₁])⟩, d.bound, d.start, d.finish⟩
  intro t ht
  rw [← d.normal h ht]
  calc
    _ = p.x.a t ^ 2 + p.y.a t ^ 2 := by
      linear_combination (p.x.a t ^ 2 + p.y.a t ^ 2) * Real.cos_sq_add_sin_sq (φ t)
    _ ≤ A ^ 2 := h.accel t ⟨ht.1.le, ht.2.le⟩

theorem corner2_of_heading (h : Safe V A J T p) (d : Heading θ ω T p φ φ' u)
    (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L M T p) :
    Blend.Corner2 L M θ T u φ := by
  have mem (t : ℝ) (ht : t ∈ uIcc 0 T) : t ∈ Icc 0 T := by
    simpa only [uIcc_of_le h.time] using ht
  constructor
  · rw [integral_congr (fun t ht => (d.velocity t (mem t ht)).2.1.symm),
      ← h.kx.dx 0 ⟨le_rfl, h.time⟩ T ⟨h.time, le_rfl⟩, e.x₀, e.x₁]
    ring
  · rw [integral_congr (fun t ht => (d.velocity t (mem t ht)).2.2.symm),
      ← h.ky.dx 0 ⟨le_rfl, h.time⟩ T ⟨h.time, le_rfl⟩, e.y₀, e.y₁]
    ring

theorem corner_of_heading (h : Safe V A J T p) (d : Heading θ ω T p φ φ' u)
    (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L L T p) :
    Blend.Corner L θ T u φ := by
  simpa only [Blend.Corner, Blend.Corner2, ← two_mul, sub_self, zero_mul] using
    corner2_of_heading h d e

/-- The tangent time formula bounds any rate-constrained trip. Here `ℓ`
is the signed projected length given by the tangent equations. -/
theorem jerkRate_lower2 {ψ ℓ : ℝ}
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (hx : (L + M) * Real.cos (θ / 2) - 2 * max (V / ω) (V ^ 2 / A) * Real.sin (θ / 2) =
      ℓ * Real.cos ψ)
    (hy : (M - L) * Real.sin (θ / 2) = ℓ * Real.sin ψ)
    (hψ : |ψ| ≤ θ / 2)
    (hrange : (V ^ 2 / A ≤ V / ω ∧ |ψ| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - ψ ∈ Icc 0 (π / 2) ∧ θ / 2 + ψ ∈ Icc 0 (π / 2) ∧
        1 / 2 ≤ Real.cos (θ / 2 - ψ) ∧ 1 / 2 ≤ Real.cos (θ / 2 + ψ)))
    (h : Safe V A J T p) (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L M T p)
    (d : Rate θ ω T p) :
    (max (V / ω) (V ^ 2 / A) * θ + ℓ) / V ≤ T := by
  obtain ⟨φ, φ', u, heading⟩ := d
  obtain ⟨acc, rate, start, finish⟩ :=
    accMotion_of_heading hV h heading (angle_of_turn hθ hπ) e
  have bound := BlendZone.turnAccel_projection_le hV hA hω hψ hrange acc rate start finish
  obtain ⟨ex, ey⟩ := corner2_of_heading h heading e
  let ρ := max (V / ω) (V ^ 2 / A)
  have hi (f : ℝ → ℝ) (hf : Continuous f) :
      IntervalIntegrable (fun t => u t * f (φ t)) volume 0 T :=
    (acc.2.1.mul (hf.comp_continuousOn heading.cont)).intervalIntegrable_of_Icc h.time
  have proj :
      (∫ t in (0)..T, u t * Real.cos (φ t - ψ)) = ℓ + 2 * ρ * Real.sin (θ / 2) * Real.cos ψ := by
    calc
      _ = ∫ t in (0)..T, Real.cos ψ * (u t * Real.cos (φ t)) +
          Real.sin ψ * (u t * Real.sin (φ t)) := by
        apply integral_congr
        intro t _
        dsimp only
        rw [Real.cos_sub]
        ring
      _ = _ := by
        rw [integral_add ((hi _ Real.continuous_cos).const_mul _) ((hi _ Real.continuous_sin).const_mul _),
          intervalIntegral.integral_const_mul, intervalIntegral.integral_const_mul, ex, ey, hy,
          show (L + M) * Real.cos (θ / 2) = ℓ * Real.cos ψ + 2 * ρ * Real.sin (θ / 2) by
            linarith only [hx]]
        linear_combination ℓ * Real.sin_sq_add_cos_sq ψ
  rw [proj] at bound
  have he : Real.sin (θ / 2 - ψ) + Real.sin (θ / 2 + ψ) =
      2 * Real.sin (θ / 2) * Real.cos ψ := by rw [Real.sin_sub, Real.sin_add]; ring
  apply (div_le_iff₀ hV).2
  change _ ≤ V * T at bound
  change ρ * θ + ℓ ≤ T * V
  change ℓ + 2 * ρ * Real.sin (θ / 2) * Real.cos ψ + ρ *
    (θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ)) ≤ V * T at bound
  linear_combination bound + ρ * he

theorem jerkRate_lower
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (hrange : V / ω ≥ V ^ 2 / A ∨ 1 / 2 ≤ Real.cos (θ / 2))
    (h : Safe V A J T p) (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L L T p)
    (d : Rate θ ω T p) :
    Blend.tStar L θ (max (V / ω) (V ^ 2 / A)) V ≤ T := by
  have ht : θ / 2 ∈ Icc (0 : ℝ) (π / 2) := ⟨by linarith, by linarith⟩
  have range :
      (V ^ 2 / A ≤ V / ω ∧ |(0 : ℝ)| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - 0 ∈ Icc 0 (π / 2) ∧ θ / 2 + 0 ∈ Icc 0 (π / 2) ∧
        1 / 2 ≤ Real.cos (θ / 2 - 0) ∧ 1 / 2 ≤ Real.cos (θ / 2 + 0)) := by
    rcases hrange with hr | hc
    · exact Or.inl ⟨hr, by rw [abs_zero]; linarith [ht.2]⟩
    · exact Or.inr (by simpa only [sub_zero, add_zero] using ⟨ht, ht, hc, hc⟩)
  have k := jerkRate_lower2 (ψ := 0)
    (ℓ := 2 * L * Real.cos (θ / 2) - 2 * max (V / ω) (V ^ 2 / A) * Real.sin (θ / 2))
    hθ hπ hV hA hω (by simp [← two_mul]) (by simp) (by simpa using ht.1)
    range h e d
  simpa only [Blend.tStar, add_comm] using k

theorem jerkRate_bracket
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) (hω : 0 < ω)
    (hrange : V / ω ≥ V ^ 2 / A ∨ 1 / 2 ≤ Real.cos (θ / 2))
    (h : Safe V A J T p) (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L L T p)
    (d : Rate θ ω T p) :
    max (Blend.tStar L θ (max (V / ω) (V ^ 2 / A)) V) (duration (Real.sin (θ / 2)) V A J) ≤ T ∧
      θ / ω ≤ T :=
  ⟨max_le (jerkRate_lower hθ hπ hV hA hω hrange h e d)
    (transverse_bound (angle_of_turn hθ hπ).hs hV hA hJ h e), rate_time_le hθ hπ hω h d⟩

open private Kt_side Kt_add_turns Mt_add_turns Kt_middle Mt_middle Kt_continuous K_neg M_neg
  knee_bounds increment_le_integral
  deficit_integral from Trajectories.Blends.BlendZone

open Asymptotics

private def velocity (p : Path) (t : ℝ) : ℂ := ⟨p.x.v t, p.y.v t⟩

private def calibration (V A α : ℝ) (z : ℂ) : ℝ :=
  V ^ 2 / A * BlendZone.Gt α α (‖z‖ / V) z.arg

private theorem calibration_zero : calibration V A r 0 = 0 := by
  simp [calibration, BlendZone.Gt, BlendZone.h, BlendZone.m]

private theorem Gt_angle {α q x y : ℝ} (eq : (x : Real.Angle) = y) :
    BlendZone.Gt α α q x = BlendZone.Gt α α q y := by
  obtain ⟨n, hn⟩ := Real.Angle.angle_eq_iff_two_pi_dvd_sub.mp eq
  rw [show x = y + 2 * π * n by linarith only [hn], BlendZone.Gt, Kt_add_turns, Mt_add_turns,
    BlendZone.Gt]

-- Center the angle chart at the velocity under consideration. Division
-- sends that velocity to 1, so the chart also works on the branch cut.
private def localAngle (z₀ z : ℂ) : ℝ :=
  z₀.arg + Real.arcsin ((z / z₀).im / ‖z / z₀‖)

private theorem localAngle_eq {z₀ : ℂ} (hn : z₀ ≠ 0) :
    ∀ᶠ z in 𝓝 z₀, ((localAngle z₀ z : ℝ) : Real.Angle) = z.arg := by
  have hc : Continuous (fun z : ℂ => (z / z₀).re) :=
    Complex.continuous_re.comp (continuous_id.div_const z₀)
  have hp : 0 < (z₀ / z₀).re := by simp [hn]
  filter_upwards [hc.continuousAt.eventually (Ioi_mem_nhds hp)] with z hz
  have hz₀ : z ≠ 0 := by rintro rfl; simp at hz
  rw [localAngle, ← Complex.arg_of_re_nonneg (show 0 ≤ (z / z₀).re from (mem_Ioi.mp hz).le),
    Real.Angle.coe_add, Complex.arg_div_coe_angle hz₀ hn]
  abel

private theorem norm_differentiableAt {z : ℝ → ℂ} {t : ℝ}
    (hd : DifferentiableAt ℝ z t) (hn : z t ≠ 0) :
    DifferentiableAt ℝ (fun x => ‖z x‖) t := by
  simp_rw [Complex.norm_eq_sqrt_sq_add_sq]
  apply DifferentiableAt.sqrt (by fun_prop)
  have hp := norm_pos_iff.mpr hn
  rw [Complex.norm_eq_sqrt_sq_add_sq] at hp
  exact (Real.sqrt_pos.mp hp).ne'

private theorem localAngle_differentiableAt {z : ℝ → ℂ} {t : ℝ}
    (hd : DifferentiableAt ℝ z t) (hn : z t ≠ 0) :
    DifferentiableAt ℝ (fun x => localAngle (z t) (z x)) t := by
  let w (x : ℝ) := z x / z t
  have hw : w t = 1 := div_self hn
  have dw : DifferentiableAt ℝ w t := by dsimp [w]; fun_prop
  have dn := norm_differentiableAt dw (by simp [hw])
  have dq : DifferentiableAt ℝ (fun x => (w x).im / ‖w x‖) t :=
    (show DifferentiableAt ℝ (fun x => (w x).im) t by fun_prop).div dn (by simp [hw])
  have ha := ((Real.hasDerivAt_arcsin (x := (w t).im / ‖w t‖)
    (by simp [hw]) (by simp [hw])).differentiableAt.comp t dq)
  simpa only [localAngle, w, Function.comp_apply] using ha.const_add (z t).arg

private theorem calibration_bigO {α : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : α ∈ Icc 0 (π / 2)) (hc : 1 / 2 ≤ Real.cos α) :
    calibration V A α =O[𝓝 (0 : ℂ)] Complex.normSq := by
  apply IsBigO.of_bound (5 / A)
  have near : ∀ᶠ z : ℂ in 𝓝 0, ‖z‖ < V :=
    continuous_norm.continuousAt.eventually (Iio_mem_nhds (by simpa using hV))
  filter_upwards [near] with z hz
  have hq : 0 ≤ ‖z‖ / V := by positivity
  have hq₁ : ‖z‖ / V ≤ 1 := (div_le_one hV).mpr hz.le
  have hs : (2 - ‖z‖ / V) ^ 2 ≤ 4 := by nlinarith
  have hs' : (1 - ‖z‖ / V) ^ 2 ≤ 1 := by nlinarith
  obtain ⟨_, _, _, _, hk, hm, _⟩ := Kt_side hα hα hc hc z.arg true
  have hk' : |BlendZone.Kt α α z.arg| ≤ 1 := hk.trans (by norm_num)
  have hm' : |BlendZone.Mt α α z.arg| ≤ 1 := hm.trans (by norm_num)
  have hG : |BlendZone.Gt α α (‖z‖ / V) z.arg| ≤ 5 * (‖z‖ / V) ^ 2 := by
    have c1 : 0 ≤ BlendZone.h (‖z‖ / V) := by unfold BlendZone.h; positivity
    have c2 : 0 ≤ BlendZone.m (‖z‖ / V) := by unfold BlendZone.m; positivity
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul (BlendZone.m _), abs_of_nonneg c1, abs_of_nonneg c2]
    have b1 : BlendZone.h (‖z‖ / V) * |BlendZone.Kt α α z.arg| ≤ (‖z‖ / V) ^ 2 * 4 :=
      (mul_le_of_le_one_right c1 hk').trans (mul_le_mul_of_nonneg_left hs (sq_nonneg _))
    have b2 : BlendZone.m (‖z‖ / V) * |BlendZone.Mt α α z.arg| ≤ (‖z‖ / V) ^ 2 * 1 :=
      (mul_le_of_le_one_right c2 hm').trans (mul_le_mul_of_nonneg_left hs' (sq_nonneg _))
    linarith
  rw [Real.norm_eq_abs, Real.norm_eq_abs, abs_of_nonneg (Complex.normSq_nonneg _),
    ← Complex.sq_norm, calibration, abs_mul, abs_of_nonneg (by positivity : 0 ≤ V ^ 2 / A)]
  calc
    _ ≤ V ^ 2 / A * (5 * (‖z‖ / V) ^ 2) := mul_le_mul_of_nonneg_left hG (by positivity)
    _ = _ := by field_simp [hA.ne', hV.ne']

private theorem calibration_continuous {α : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : α ∈ Icc 0 (π / 2)) (hc : 1 / 2 ≤ Real.cos α) :
    Continuous (calibration V A α) := by
  apply continuous_iff_continuousAt.mpr
  intro z
  by_cases hn : z = 0
  · subst z
    rw [ContinuousAt, calibration_zero]
    have hsq : ContinuousAt (fun w : ℂ => ‖w‖ ^ 2) 0 :=
      (continuous_norm.pow 2).continuousAt
    change Tendsto (fun w : ℂ => ‖w‖ ^ 2) (𝓝 0) (𝓝 (‖(0 : ℂ)‖ ^ 2)) at hsq
    exact (calibration_bigO hV hA hα hc).trans_tendsto
      (by simpa only [Complex.sq_norm, norm_zero, Complex.normSq_zero, zero_pow (by decide : (2 : ℕ) ≠ 0)] using hsq)
  · have hc₁ : ContinuousAt (localAngle z) z := by
      have hd : Continuous (fun w : ℂ => w / z) := continuous_id.div_const z
      have hn' : ‖z / z‖ ≠ 0 := by simp [hn]
      exact (Real.continuous_arcsin.continuousAt.comp
        ((Complex.continuous_im.comp hd).continuousAt.div
          (continuous_norm.comp hd).continuousAt hn')).const_add _
    have hh : Continuous BlendZone.h := by unfold BlendZone.h; fun_prop
    have hh' : Continuous BlendZone.m := by unfold BlendZone.m; fun_prop
    have hk := Kt_continuous hα hα hc hc
    have hq := (continuous_norm.div_const V : Continuous fun w : ℂ => ‖w‖ / V)
    have hc₂ := ((((hh.comp hq).continuousAt (x := z)).mul (hk.1.continuousAt.comp hc₁)).add
      (((hh'.comp hq).continuousAt (x := z)).mul (hk.2.continuousAt.comp hc₁))).const_mul (V ^ 2 / A)
    apply hc₂.congr
    filter_upwards [localAngle_eq hn] with w hw
    exact congrArg (fun x => V ^ 2 / A * x) (Gt_angle hw)

private theorem velocity_continuous (h : Safe V A J T p) :
    ContinuousOn (velocity p) (Icc 0 T) :=
  Complex.equivRealProdCLM.symm.continuous.comp_continuousOn (h.kx.cv.prodMk h.ky.cv)

private theorem velocity_calibration_deriv {α t : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : α ∈ Icc 0 (π / 2)) (hc : 1 / 2 ≤ Real.cos α)
    (h : Safe V A J T p) (ht : t ∈ Ioo 0 T) :
    ∃ d, HasDerivWithinAt (fun z => calibration V A α (velocity p z)) d (Ioi t) t ∧
      |d| ≤ V - p.x.v t ∧
      (p.x.v t * p.y.a t - p.y.v t * p.x.a t = 0 → |d| ≤ V - ‖velocity p t‖) := by
  let z := velocity p
  let speed (x : ℝ) := ‖z x‖
  have dx := h.kx.acceleration ht
  have dy := h.ky.acceleration ht
  have hd : DifferentiableAt ℝ z t :=
    Complex.equivRealProdCLM.symm.differentiableAt.comp t (dx.differentiableAt.prodMk dy.differentiableAt)
  by_cases hz : z t = 0
  · have hx : p.x.v t = 0 := congrArg Complex.re hz
    have hy : p.y.v t = 0 := congrArg Complex.im hz
    have sqDeriv : HasDerivAt (fun x => Complex.normSq (z x)) 0 t := by
      simpa [Complex.normSq_apply, z, velocity, ← pow_two, hx, hy] using
        (dx.fun_pow 2).fun_add (dy.fun_pow 2)
    have small : (fun x => Complex.normSq (z x)) =o[𝓝[>] t] fun x => x - t := by
      simpa only [hz, Complex.normSq_zero, sub_zero, smul_zero] using
        (sqDeriv.hasDerivWithinAt (s := Ioi t)).isLittleO
    have near : Tendsto z (𝓝[>] t) (𝓝 0) := by
      rw [← hz]
      exact hd.continuousAt.continuousWithinAt
    have small' := ((calibration_bigO hV hA hα hc).comp_tendsto near).trans_isLittleO small
    change ∃ d, HasDerivWithinAt (calibration V A α ∘ z) d (Ioi t) t ∧
      |d| ≤ V - p.x.v t ∧ (_ → |d| ≤ V - ‖z t‖)
    refine ⟨0, ?_, by simp [hx, hV.le], fun _ => by simp [hz, hV.le]⟩
    rw [hasDerivWithinAt_iff_isLittleO]
    simp only [Function.comp_apply, hz, calibration_zero, smul_zero, sub_zero]
    change (calibration V A α ∘ z) =o[𝓝[>] t] fun x => x - t
    exact small'
  · let φ (x : ℝ) := localAngle (z t) (z x)
    have polar := (localAngle_eq hz).filter_mono hd.continuousAt
    have ex : p.x.v =ᶠ[𝓝 t] fun x => speed x * Real.cos (φ x) := by
      filter_upwards [polar] with x hx
      have eq := congrArg Real.Angle.cos hx
      simp only [Real.Angle.cos_coe] at eq
      rw [eq]
      exact (Complex.norm_mul_cos_arg (z x)).symm
    have ey : p.y.v =ᶠ[𝓝 t] fun x => speed x * Real.sin (φ x) := by
      filter_upwards [polar] with x hx
      have eq := congrArg Real.Angle.sin hx
      simp only [Real.Angle.sin_coe] at eq
      rw [eq]
      exact (Complex.norm_mul_sin_arg (z x)).symm
    have du := (norm_differentiableAt hd hz).hasDerivAt
    have dφ := (localAngle_differentiableAt hd hz).hasDerivAt
    let a := deriv speed t
    let b := deriv φ t
    have ax : p.x.a t = a * Real.cos (φ t) + speed t * (-Real.sin (φ t) * b) :=
      dx.deriv.symm.trans (((du.mul dφ.cos).congr_of_eventuallyEq ex).deriv)
    have ay : p.y.a t = a * Real.sin (φ t) + speed t * (Real.cos (φ t) * b) :=
      dy.deriv.symm.trans (((du.mul dφ.sin).congr_of_eventuallyEq ey).deriv)
    have identity : a ^ 2 + (speed t * b) ^ 2 = p.x.a t ^ 2 + p.y.a t ^ 2 := by
      rw [ax, ay]
      linear_combination -(a ^ 2 + (speed t * b) ^ 2) * Real.cos_sq_add_sin_sq (φ t)
    have normal : p.x.v t * p.y.a t - p.y.v t * p.x.a t = speed t ^ 2 * b := by
      rw [ex.eq_of_nhds, ey.eq_of_nhds, ax, ay]
      linear_combination speed t ^ 2 * b * Real.cos_sq_add_sin_sq (φ t)
    have mem : t ∈ Icc 0 T := ⟨ht.1.le, ht.2.le⟩
    have speedV : speed t ≤ V := by
      apply le_of_sq_le_sq _ hV.le
      change ‖z t‖ ^ 2 ≤ V ^ 2
      rw [Complex.sq_norm]
      simpa only [z, Complex.normSq_apply, velocity, sq] using h.speed t mem
    obtain ⟨d, dd, db, dl⟩ := BlendZone.calibration_hasDerivWithinAt
      (u' := fun _ => a) (φ' := fun _ => b) hV hA hα hα hc hc du.hasDerivWithinAt dφ.hasDerivWithinAt
      ⟨norm_nonneg _, speedV⟩ (identity.trans_le (h.accel t mem))
    have same : (fun x => calibration V A α (z x)) =ᶠ[𝓝 t]
        fun x => V ^ 2 / A * BlendZone.Gt α α (speed x / V) (φ x) := by
      filter_upwards [polar] with x hx
      exact congrArg (fun q => V ^ 2 / A * q) (Gt_angle hx).symm
    refine ⟨d, dd.congr_of_eventuallyEq (same.filter_mono nhdsWithin_le_nhds) same.eq_of_nhds,
      by simpa only [ex.eq_of_nhds] using db, ?_⟩
    intro hn
    rw [normal] at hn
    exact dl (mul_eq_zero.mpr (Or.inr ((mul_eq_zero.mp hn).resolve_left
      (pow_ne_zero _ (norm_ne_zero_iff.mpr hz)))))

-- Keep only the outer pieces before first contact and after last contact.
-- The central piece can leave the disk and return arbitrarily often.
private theorem first_leg (g : Angle c s) (hr : 0 ≤ r) (hl : r ≤ L) (hm : 0 ≤ M)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (disk : Disk c s L M r T p) :
    ∃ a ∈ Icc 0 T, p.x.x a = -r * c ∧
      (∀ t ∈ Ico 0 a, p.x.x t < -r * c) ∧
      (∀ t ∈ Icc 0 a, p.x.x t * (-s) = p.y.x t * c) := by
  rcases hl.eq_or_lt with he | hl
  · refine ⟨0, ⟨le_rfl, h.time⟩, by rw [he, e.x₀], by simp, ?_⟩
    intro t ht
    have eq : t = 0 := le_antisymm ht.2 ht.1
    rw [eq, e.x₀, e.y₀]
    ring
  obtain ⟨a, w, f⟩ := first_entry g hr hl hm h e disk
  refine ⟨a, ⟨f.atTime.1.le, f.atTime.2⟩, f.x, fun t ht => (f.before t ht).1, ?_⟩
  intro t ht
  rcases ht.2.eq_or_lt with eq | lt
  · rw [eq, f.x, f.y]
    ring
  obtain ⟨bx, by'⟩ := f.before t ⟨ht.1, lt⟩
  rcases disk t ⟨ht.1, lt.le.trans f.atTime.2⟩ with b | ⟨a, _, x, y⟩ | ⟨a, ha, x, _⟩
  · exfalso
    have x2 := pow_lt_pow_left₀ (show r*c < -p.x.x t by linarith)
      (mul_nonneg hr g.hc.le) (n := 2) (by decide)
    have y2 := pow_lt_pow_left₀ by' (mul_nonneg hr g.hs.le) (n := 2) (by decide)
    linarith [congrArg (fun z => r^2 * z) g.unit]
  · rw [x, y]
    ring
  · exfalso
    linarith [mul_nonneg ha.1 g.hc.le, mul_nonneg hr g.hc.le]

private theorem leg_calibration_time {α a b k : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : α ∈ Icc 0 (π / 2)) (hcα : 1 / 2 ≤ Real.cos α)
    (h : Safe V A J T p) (ha : 0 ≤ a) (hab : a ≤ b) (hb : b ≤ T)
    (hc : 0 < c) (unit : c ^ 2 + k ^ 2 = 1)
    (line : ∀ t ∈ Icc a b, p.x.x t * k = p.y.x t * c) :
    calibration V A α (velocity p b) - calibration V A α (velocity p a) +
        (p.x.x b - p.x.x a) / c ≤ V * (b - a) := by
  have inside : Ioo a b ⊆ Ioo 0 T := fun _ ht => ⟨ha.trans_lt ht.1, ht.2.trans_le hb⟩
  have sub : Icc a b ⊆ Icc 0 T := Icc_subset_Icc ha hb
  have vline (t : ℝ) (ht : t ∈ Ioo a b) : p.x.v t * k = p.y.v t * c := by
    have n := Icc_mem_nhds ht.1 ht.2
    have dx := (h.kx.derivative (sub ⟨ht.1.le, ht.2.le⟩)).hasDerivAt
      (mem_of_superset n sub)
    have dy := (h.ky.derivative (sub ⟨ht.1.le, ht.2.le⟩)).hasDerivAt
      (mem_of_superset n sub)
    exact (dx.mul_const k).deriv.symm.trans
      (((dy.mul_const c).congr_of_eventuallyEq (eventually_mem_set.mpr n |>.mono (line ·))).deriv)
  have weight : ContinuousOn (fun t => p.x.v t / c) (Icc a b) := (h.kx.cv.mono sub).div_const c
  have Fcont := (calibration_continuous hV hA hα hcα).comp_continuousOn
    ((velocity_continuous h).mono sub)
  have bound := increment_le_integral hab Fcont (continuousOn_const.sub weight)
    (fun t ht => by
      have ln := vline t ht
      have aln : p.x.a t * k = p.y.a t * c :=
        ((h.kx.acceleration (inside ht)).mul_const k).deriv.symm.trans
          ((((h.ky.acceleration (inside ht)).mul_const c).congr_of_eventuallyEq (by
            filter_upwards [Ioo_mem_nhds ht.1 ht.2] with x hx
            exact vline x hx)).deriv)
      have proj : p.x.v t / c = c * p.x.v t + k * p.y.v t := by
        apply (div_eq_iff hc.ne').mpr
        linear_combination -p.x.v t * unit + k * ln
      have cross : p.x.v t * p.y.a t - p.y.v t * p.x.a t = 0 := by
        apply (mul_left_cancel₀ hc.ne' (c := 0))
        linear_combination p.x.a t * ln - p.x.v t * aln
      have vbound : p.x.v t / c ≤ ‖velocity p t‖ := by
        rw [proj]
        apply (le_abs_self _).trans (proj_abs unit (norm_nonneg _) _)
        rw [Complex.sq_norm]
        simp only [Complex.normSq_apply, velocity, sq, le_refl]
      obtain ⟨d, dd, _, dl⟩ := velocity_calibration_deriv hV hA hα hcα h (inside ht)
      exact ⟨d, dd, (le_abs_self _).trans ((dl cross).trans (sub_le_sub_left vbound V))⟩)
  change calibration V A α (velocity p b) - calibration V A α (velocity p a) ≤
    ∫ t in a..b, V - p.x.v t / c at bound
  rw [deficit_integral hab weight, intervalIntegral.integral_div,
    ← h.kx.dx a (sub ⟨le_rfl, hab⟩) b (sub ⟨hab, le_rfl⟩)] at bound
  linarith

private theorem bisector_calibration_time {α a b : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : α ∈ Icc 0 (π / 2)) (hc : 1 / 2 ≤ Real.cos α)
    (h : Safe V A J T p) (ha : 0 ≤ a) (hab : a ≤ b) (hb : b ≤ T) :
    calibration V A α (velocity p b) - calibration V A α (velocity p a) +
        (p.x.x b - p.x.x a) ≤ V * (b - a) := by
  have sub : Icc a b ⊆ Icc 0 T := Icc_subset_Icc ha hb
  have weight := h.kx.cv.mono sub
  have Fcont := (calibration_continuous hV hA hα hc).comp_continuousOn
    ((velocity_continuous h).mono sub)
  have bound := increment_le_integral hab Fcont (continuousOn_const.sub weight)
    (fun t ht => by
      obtain ⟨d, dd, db, _⟩ := velocity_calibration_deriv hV hA hα hc h
        ⟨ha.trans_lt ht.1, ht.2.trans_le hb⟩
      exact ⟨d, dd, (le_abs_self _).trans db⟩)
  change calibration V A α (velocity p b) - calibration V A α (velocity p a) ≤
    ∫ t in a..b, V - p.x.v t at bound
  rw [deficit_integral hab weight, ← h.kx.dx a (sub ⟨le_rfl, hab⟩) b (sub ⟨hab, le_rfl⟩)] at bound
  linarith

private theorem calibration_endpoint {α β t : ℝ} (hV : 0 < V)
    (hα : α ∈ Icc 0 (π / 2)) (hβ : β ∈ Icc (-α) α)
    (hx : p.x.v t = V * Real.cos β) (hy : p.y.v t = V * Real.sin β) :
    calibration V A α (velocity p t) = V ^ 2 / A * BlendZone.K β := by
  have eq : velocity p t = (V : ℂ) * (Complex.cos β + Complex.sin β * Complex.I) := by
    apply Complex.ext <;>
      simp [velocity, hx, hy, Complex.mul_re, Complex.mul_im, ← Complex.ofReal_cos, ← Complex.ofReal_sin]
  have range : β ∈ Ioc (-π) π := ⟨by linarith [hβ.1, hα.2, Real.pi_pos], by
    linarith [hβ.2, hα.2, Real.pi_pos]⟩
  rw [calibration, eq, norm_mul, Complex.norm_cos_add_sin_mul_I, Complex.norm_of_nonneg hV.le,
    mul_one, Complex.arg_mul_cos_add_sin_mul_I hV range, BlendZone.Gt, Kt_middle hα hα hβ,
    div_self hV.ne']
  norm_num [BlendZone.h, BlendZone.m]

/-- The velocity calibration lower bound for the full disk-and-leg model. -/
theorem jerkZone_lower
    (hθ : 0 < θ) (hπ : θ < π) (hc : 1 / 2 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (hr : 0 ≤ r) (fit : r ≤ min L M)
    (h : Safe V A J T p) (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L M T p)
    (disk : Disk (Real.cos (θ / 2)) (Real.sin (θ / 2)) L M r T p) :
    BlendZone.zoneTime V A θ r L M ≤ T := by
  let α := θ / 2
  let c := Real.cos α
  let s := Real.sin α
  have g : Angle c s := angle_of_turn hθ hπ
  have hα : α ∈ Icc 0 (π / 2) := ⟨by dsimp [α]; linarith, by dsimp [α]; linarith⟩
  obtain ⟨a, ha, xa, pre, lineA⟩ :=
    first_leg g hr (fit.trans (min_le_left ..)) (hr.trans (fit.trans (min_le_right ..))) h e disk
  obtain ⟨z, hz, xz, _, lineZ⟩ :=
    first_leg g hr (fit.trans (min_le_right ..)) (hr.trans (fit.trans (min_le_left ..)))
      (mirror_safe h) (mirror_trip e) (mirror_disk disk)
  let b := T - z
  have hb : b ∈ Icc 0 T := rev_mem hz
  have xb : p.x.x b = r * c := by
    change -p.x.x b = -r * c at xz
    linarith
  have hab : a ≤ b := by
    by_contra! hba
    have bx := pre b ⟨hb.1, hba⟩
    linarith [mul_nonneg hr g.hc.le]
  have lineB (t : ℝ) (ht : t ∈ Icc b T) : p.x.x t * s = p.y.x t * c := by
    have ln := lineZ (T - t) ⟨sub_nonneg.mpr ht.2, by dsimp [b] at ht; linarith [ht.1]⟩
    simpa [mirror] using ln
  have start := calibration_endpoint (A := A) (α := α) (β := -α) hV hα
    ⟨le_rfl, by linarith [hα.1]⟩ (by rw [Real.cos_neg, e.vx₀])
    (by rw [Real.sin_neg, e.vy₀]; ring)
  have finish := calibration_endpoint (A := A) (α := α) (β := α) hV hα
    ⟨by linarith [hα.1], le_rfl⟩ e.vx₁ e.vy₁
  have left := leg_calibration_time hV hA hα hc h le_rfl ha.1 ha.2 g.hc
    (k := -s) (by simpa using g.unit) lineA
  have mid := bisector_calibration_time hV hA hα hc h ha.1 hab hb.2
  have right := leg_calibration_time hV hA hα hc h hb.1 hb.2 le_rfl g.hc g.unit lineB
  rw [start, K_neg, xa, e.x₀, show (-r * c - -L * c) / c = L - r by
    field_simp [g.hc.ne']; ring] at left
  rw [xb, xa] at mid
  rw [finish, e.x₁, xb, show (M * c - r * c) / c = M - r by field_simp [g.hc.ne']] at right
  have sum : L + M - 2 * r + 2 * r * c + V ^ 2 / A * (θ - 2 * s) ≤ V * T := by
    unfold BlendZone.K at left right
    change _ + V ^ 2 / A * (θ - 2 * Real.sin α) ≤ _
    rw [show θ = 2 * α by dsimp [α]; ring]
    linear_combination left + mid + right
  rw [BlendZone.zoneTime, ← show
    (L + M - 2 * r + 2 * r * c + V ^ 2 / A * (θ - 2 * s)) / V =
      (L + M - 2 * r + 2 * r * Real.cos (θ / 2)) / V +
        V / A * (θ - 2 * Real.sin (θ / 2)) by
    dsimp [c, s, α]
    field_simp [hV.ne']]
  exact (div_le_iff₀ hV).mpr (by simpa only [mul_comm T V] using sum)

theorem jerkZone_bracket
    (hθ : 0 < θ) (hπ : θ < π) (hc : 1 / 2 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) (hr : 0 ≤ r) (hl : r < L) (hm : r < M)
    (h : Safe V A J T p) (e : Trip (Real.cos (θ / 2)) (Real.sin (θ / 2)) V L M T p)
    (disk : Disk (Real.cos (θ / 2)) (Real.sin (θ / 2)) L M r T p) :
    let c := Real.cos (θ / 2)
    let s := Real.sin (θ / 2)
    let b := min V (Real.sqrt (2 * A * r * (1 + s)) / s)
    max (BlendZone.zoneTime V A θ r L M)
      (max ((L + M - 2 * r + 2 * r * c + (V - b) ^ 2 / A) / V)
        (duration s V A J)) ≤ T := by
  have g := angle_of_turn hθ hπ
  refine max_le (jerkZone_lower hθ hπ hc hV hA hr (le_min hl.le hm.le) h e disk)
    (max_le ((div_le_iff₀ hV).mpr ?_) (transverse_bound g.hs hV hA hJ h e))
  simpa only [mul_comm T V] using disk_time_bound g hV hA hr hl hm h e disk

end Trajectories.BlendJerk
