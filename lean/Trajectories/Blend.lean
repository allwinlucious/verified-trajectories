/-
Time-optimal blends through a symmetric corner (spec/blend.md).
The calibration bounds time in any admissible projection direction. At full
speed two arcs separated by a straight attain the bound along the bisector.
-/
import Mathlib

namespace Trajectories.Blend

open MeasureTheory intervalIntegral Set
open scoped Real

/-- Speed and heading on `[0, T]`, with a right derivative of the heading on its interior
and endpoint headings `-θ / 2` and `θ / 2` modulo full turns. -/
def Motion (vMax θ T : ℝ) (u φ φ' : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ ContinuousOn u (Icc 0 T) ∧ ContinuousOn φ (Icc 0 T) ∧
    (∀ t ∈ Ioo 0 T, HasDerivWithinAt φ (φ' t) (Ioi t) t) ∧
    IntervalIntegrable φ' volume 0 T ∧
    (∀ t ∈ Icc 0 T, 0 ≤ u t ∧ u t ≤ vMax) ∧
    φ 0 = -(θ / 2) ∧ ∃ m : ℤ, φ T = θ / 2 + 2 * π * m

/-- The displacement from the start to the end of the symmetric corner with legs `L`. -/
def Corner (L θ T : ℝ) (u φ : ℝ → ℝ) : Prop :=
  (∫ t in (0)..T, u t * Real.cos (φ t)) = 2 * L * Real.cos (θ / 2) ∧
    (∫ t in (0)..T, u t * Real.sin (φ t)) = 0

def TurnRate (ω T : ℝ) (φ' : ℝ → ℝ) : Prop := ∀ t ∈ Ioo 0 T, |φ' t| ≤ ω

def Radius (R T : ℝ) (u φ' : ℝ → ℝ) : Prop := ∀ t ∈ Ioo 0 T, R * |φ' t| ≤ u t

noncomputable def tStar (L θ ρ vMax : ℝ) : ℝ :=
  (2 * L * Real.cos (θ / 2) - 2 * ρ * Real.sin (θ / 2) + ρ * θ) / vMax

private noncomputable def k (x : ℝ) : ℝ := 1 - max (Real.cos x) 0

private noncomputable def K (x : ℝ) : ℝ := ∫ y in (0)..x, k y

private theorem k_continuous : Continuous k :=
  continuous_const.sub (Real.continuous_cos.max continuous_const)

private theorem k_nonneg (x : ℝ) : 0 ≤ k x :=
  sub_nonneg.mpr (max_le (Real.cos_le_one x) zero_le_one)

private theorem K_deriv (x : ℝ) : HasDerivAt K (k x) x :=
  integral_hasDerivAt_right (k_continuous.intervalIntegrable 0 x)
    k_continuous.stronglyMeasurable.stronglyMeasurableAtFilter k_continuous.continuousAt

private theorem K_sub (a b : ℝ) : K b - K a = ∫ y in a..b, k y := by
  unfold K
  rw [← integral_add_adjacent_intervals (k_continuous.intervalIntegrable 0 a)
    (k_continuous.intervalIntegrable a b)]
  ring

private theorem K_mono : Monotone K := by
  intro a b hab
  rw [← sub_nonneg, K_sub]
  exact integral_nonneg hab fun x _ => k_nonneg x

private theorem K_eq (x : ℝ) (hx : x ∈ Icc (-(π / 2)) (π / 2)) :
    K x = x - Real.sin x := by
  have hzero : (0 : ℝ) ∈ Icc (-(π / 2)) (π / 2) := by
    constructor <;> linarith [Real.pi_pos]
  unfold K
  calc
    (∫ y in (0 : ℝ)..x, k y) = ∫ y in (0 : ℝ)..x, 1 - Real.cos y := by
      refine integral_congr fun y hy => ?_
      have hy' := (uIcc_subset_Icc hzero hx) hy
      simp only [k, max_eq_left (Real.cos_nonneg_of_mem_Icc hy')]
    _ = x - Real.sin x := by
      rw [integral_sub (continuous_const.intervalIntegrable 0 x)
        (Real.continuous_cos.intervalIntegrable 0 x), intervalIntegral.integral_const, integral_cos]
      simp

private theorem K_negative_arc : K (-(π / 2)) - K (-π) = π / 2 := by
  have horder : -π ≤ -(π / 2) := by linarith [Real.pi_pos]
  rw [K_sub]
  calc
    (∫ x in (-π)..(-(π / 2)), k x) = ∫ _ in (-π)..(-(π / 2)), (1 : ℝ) := by
      refine integral_congr fun x hx => ?_
      rw [uIcc_of_le horder] at hx
      have hc : Real.cos x ≤ 0 := by
        rw [← Real.cos_neg x]
        exact Real.cos_nonpos_of_pi_div_two_le_of_le
          (by linarith [hx.2]) (by linarith [hx.1, Real.pi_pos])
      simp [k, max_eq_right hc]
    _ = π / 2 := by rw [intervalIntegral.integral_const]; simp; ring

-- The two signs of the calibration account for all endpoint windings.
private theorem winding_bound {θ ψ : ℝ} (hψ : |ψ| ≤ θ / 2)
    (hψ' : |ψ| ≤ π / 2 - θ / 2) (m : ℤ) :
    θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ) ≤
      |K (θ / 2 + 2 * π * m - ψ) - K (-(θ / 2) - ψ)| := by
  obtain ⟨hl, hr⟩ := abs_le.mp hψ
  obtain ⟨hl', hr'⟩ := abs_le.mp hψ'
  have ha : θ / 2 - ψ ∈ Icc (-(π / 2)) (π / 2) := by
    constructor <;> linarith [Real.pi_pos]
  have hb : -(θ / 2) - ψ ∈ Icc (-(π / 2)) (π / 2) := by
    constructor <;> linarith [Real.pi_pos]
  have htarget : K (θ / 2 - ψ) - K (-(θ / 2) - ψ) =
      θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ) := by
    rw [K_eq _ ha, K_eq _ hb, show -(θ / 2) - ψ = -(θ / 2 + ψ) by ring, Real.sin_neg]
    ring
  by_cases hm : 0 ≤ m
  · have hm' : (0 : ℝ) ≤ m := by exact_mod_cast hm
    have h := K_mono (show θ / 2 - ψ ≤ θ / 2 + 2 * π * m - ψ by
      linarith [mul_nonneg (show 0 ≤ 2 * π by positivity) hm'])
    rw [← htarget]
    exact (sub_le_sub_right h _).trans (le_abs_self _)
  · have hm' : (m : ℝ) ≤ -1 := by exact_mod_cast (show m ≤ -1 by omega)
    have hend : θ / 2 + 2 * π * m - ψ ≤ -π := by
      linarith [ha.2, Real.pi_pos, mul_le_mul_of_nonneg_left hm'
        (show 0 ≤ 2 * π by positivity)]
    have hspan : π / 2 ≤ K (-(θ / 2) - ψ) - K (θ / 2 + 2 * π * m - ψ) := by
      rw [← K_negative_arc]
      exact sub_le_sub (K_mono hb.1) (K_mono hend)
    have hcap : K (π / 2) - K (-(π / 2)) = π - 2 := by
      have hp : -(π / 2) ≤ π / 2 := by linarith [Real.pi_pos]
      rw [K_eq _ ⟨hp, le_rfl⟩, K_eq _ ⟨le_rfl, hp⟩, Real.sin_neg, Real.sin_pi_div_two]
      ring
    have hdiff := sub_le_sub (K_mono ha.2) (K_mono hb.1)
    rw [htarget, hcap] at hdiff
    have habs := neg_le_abs (K (θ / 2 + 2 * π * m - ψ) - K (-(θ / 2) - ψ))
    linarith [Real.pi_lt_four]

variable {L θ ρ vMax ω R T ψ : ℝ} {u φ φ' : ℝ → ℝ}

/-- The displacement projected along `ψ`, plus the turning cost, bounds `vMax * T` below. -/
theorem lower_bound (hρ0 : 0 ≤ ρ) (hρ : ∀ t ∈ Ioo 0 T, ρ * |φ' t| ≤ vMax)
    (hψ : |ψ| ≤ θ / 2) (hψ' : |ψ| ≤ π / 2 - θ / 2) (hm : Motion vMax θ T u φ φ') :
    (∫ t in (0)..T, u t * Real.cos (φ t - ψ)) +
      ρ * (θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ)) ≤ vMax * T := by
  obtain ⟨hT, hu, hφ, hd, hi, hspeed, hstart, m, hend⟩ := hm
  let f (t : ℝ) := u t * Real.cos (φ t - ψ)
  let g (t : ℝ) := k (φ t - ψ) * φ' t
  let D := K (φ T - ψ) - K (φ 0 - ψ)
  have hc : ContinuousOn (fun t => φ t - ψ) (Icc 0 T) := hφ.sub continuousOn_const
  have hf : IntervalIntegrable f volume 0 T := by
    apply ContinuousOn.intervalIntegrable
    rw [uIcc_of_le hT]
    exact hu.mul (Real.continuous_cos.comp_continuousOn hc)
  have hg : IntervalIntegrable g volume 0 T := by
    apply hi.continuousOn_mul
    rw [uIcc_of_le hT]
    exact k_continuous.comp_continuousOn hc
  have hK : Continuous K := continuous_iff_continuousAt.mpr fun x => (K_deriv x).continuousAt
  have hFTC : (∫ t in (0)..T, g t) = D :=
    integral_eq_sub_of_hasDeriv_right_of_le hT
      (show ContinuousOn (fun t => K (φ t - ψ)) (Icc 0 T) from hK.comp_continuousOn hc)
      (fun t ht => by
        have hd' : HasDerivWithinAt (fun x => φ x - ψ) (φ' t) (Ioi t) t :=
          (hd t ht).sub_const ψ
        exact (K_deriv (φ t - ψ)).comp_hasDerivWithinAt t hd') hg
  have hpoint (t : ℝ) (ht : t ∈ Ioo 0 T) : f t + ρ * |g t| ≤ vMax := by
    obtain ⟨hu0, huv⟩ := hspeed t ⟨ht.1.le, ht.2.le⟩
    have hturn : ρ * |g t| ≤ k (φ t - ψ) * vMax := by
      change ρ * |k (φ t - ψ) * φ' t| ≤ _
      rw [abs_mul, abs_of_nonneg (k_nonneg _), mul_left_comm]
      exact mul_le_mul_of_nonneg_left (hρ t ht) (k_nonneg _)
    by_cases hcos : 0 ≤ Real.cos (φ t - ψ)
    · have hmove := mul_le_mul_of_nonneg_right huv hcos
      rw [k, max_eq_left hcos] at hturn
      calc
        f t + ρ * |g t| ≤ vMax * Real.cos (φ t - ψ) +
            (1 - Real.cos (φ t - ψ)) * vMax := add_le_add hmove hturn
        _ = vMax := by ring
    · have hmove : f t ≤ 0 := mul_nonpos_of_nonneg_of_nonpos hu0 (le_of_not_ge hcos)
      simp [k, max_eq_right (le_of_not_ge hcos)] at hturn
      linarith
  have hplus := integral_mono_on_of_le_Ioo hT (hf.add (hg.const_mul ρ))
    (intervalIntegrable_const (c := vMax) (μ := volume) (a := 0) (b := T))
    (fun t ht => (add_le_add le_rfl (mul_le_mul_of_nonneg_left (le_abs_self (g t)) hρ0)).trans (hpoint t ht))
  have hminus := integral_mono_on_of_le_Ioo hT (hf.sub (hg.const_mul ρ))
    (intervalIntegrable_const (c := vMax) (μ := volume) (a := 0) (b := T))
    (fun t ht => calc
      f t - ρ * g t = f t + ρ * (-g t) := by ring
      _ ≤ f t + ρ * |g t| := add_le_add le_rfl
        (mul_le_mul_of_nonneg_left (neg_le_abs (g t)) hρ0)
      _ ≤ vMax := hpoint t ht)
  rw [integral_add hf (hg.const_mul ρ), intervalIntegral.integral_const_mul, hFTC, intervalIntegral.integral_const] at hplus
  rw [integral_sub hf (hg.const_mul ρ), intervalIntegral.integral_const_mul, hFTC, intervalIntegral.integral_const] at hminus
  simp only [sub_zero, smul_eq_mul, mul_comm T vMax] at hplus hminus
  have hcal : (∫ t in (0)..T, f t) + ρ * |D| ≤ vMax * T := by
    rcases le_total 0 D with hD | hD
    · simpa only [abs_of_nonneg hD] using hplus
    · rw [abs_of_nonpos hD]
      linarith
  have hwind : θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ) ≤ |D| := by
    simpa only [D, hstart, hend] using winding_bound hψ hψ' m
  exact (add_le_add le_rfl (mul_le_mul_of_nonneg_left hwind hρ0)).trans hcal

-- Each arc integrates a function of heading by an affine change of variable.
private theorem integral_arc {b e a d v : ℝ} (ha : a ≠ 0) (F : ℝ → ℝ) :
    (∫ t in b..e, v * F (a * (t - b) + d)) =
      v * a⁻¹ * (∫ x in d..(a * (e - b) + d), F x) := by
  rw [intervalIntegral.integral_const_mul,
    integral_comp_sub_right (fun x => F (a * x + d)) b, sub_self,
    integral_comp_mul_left (fun x => F (x + d)) ha,
    integral_comp_add_right F d]
  simp [mul_assoc]

private theorem exists_blend (hθ : 0 < θ) (hθπ : θ < π) (hv : 0 < vMax) (hρ : 0 < ρ)
    (hfit : ρ * Real.tan (θ / 2) ≤ L) :
    ∃ φ φ', Motion vMax θ (tStar L θ ρ vMax) (fun _ => vMax) φ φ' ∧
      (∀ t, |φ' t| ≤ vMax / ρ) ∧ Corner L θ (tStar L θ ρ vMax) (fun _ => vMax) φ := by
  let a := vMax / ρ
  let t1 := ρ * θ / (2 * vMax)
  let ℓ := 2 * L * Real.cos (θ / 2) - 2 * ρ * Real.sin (θ / 2)
  let t2 := t1 + ℓ / vMax
  let T := t2 + t1
  let φ (t : ℝ) := -(θ / 2) + a * (min t t1 + max 0 (t - t2))
  let φ' (t : ℝ) := if t < t1 ∨ t2 ≤ t then a else 0
  have ha : 0 < a := div_pos hv hρ
  have ht1 : 0 < t1 := by dsimp [t1]; positivity
  have hc : 0 < Real.cos (θ / 2) := Real.cos_pos_of_mem_Ioo
    ⟨by linarith [Real.pi_pos], by linarith⟩
  have hℓ : 0 ≤ ℓ := by
    rw [Real.tan_eq_sin_div_cos, ← mul_div_assoc, div_le_iff₀ hc] at hfit
    dsimp [ℓ]
    linarith
  have h12 : t1 ≤ t2 := le_add_of_nonneg_right (div_nonneg hℓ hv.le)
  have h2T : t2 ≤ T := le_add_of_nonneg_right ht1.le
  have hT : 0 ≤ T := ht1.le.trans (h12.trans h2T)
  have hTstar : T = tStar L θ ρ vMax := by
    dsimp [T, t2, t1, ℓ, tStar]
    field_simp [hv.ne']
    ring
  have ha1 : a * t1 = θ / 2 := by
    dsimp [a, t1]
    field_simp [hv.ne', hρ.ne']
  have harc : vMax * a⁻¹ = ρ := by
    dsimp [a]
    rw [inv_div, mul_div_cancel₀ _ hv.ne']
  have hstraight : vMax * (t2 - t1) = ℓ := by
    dsimp [t2]
    rw [add_sub_cancel_left, mul_div_cancel₀ _ hv.ne']
  have hlast : a * (T - t2) = θ / 2 := by simpa [T] using ha1
  have left (t : ℝ) (ht : t ≤ t1) : φ t = a * t + -(θ / 2) := by
    simp [φ, min_eq_left ht, max_eq_left (sub_nonpos.mpr (ht.trans h12)), add_comm]
  have middle (t : ℝ) (h1 : t1 ≤ t) (h2 : t ≤ t2) : φ t = 0 := by
    simp [φ, min_eq_right h1, max_eq_left (sub_nonpos.mpr h2), ha1]
  have right (t : ℝ) (ht : t2 ≤ t) : φ t = a * (t - t2) := by
    dsimp only [φ]
    rw [min_eq_right (h12.trans ht), max_eq_right (sub_nonneg.mpr ht), mul_add, ha1]
    ring
  have hφ : Continuous φ := by
    exact continuous_const.add (continuous_const.mul
      ((continuous_id.min continuous_const).add
        (continuous_const.max (continuous_id.sub continuous_const))))
  have hderiv (t : ℝ) : HasDerivWithinAt φ (φ' t) (Ioi t) t := by
    by_cases h1 : t < t1
    · simp only [φ', ite_eq_left (Or.inl h1)]
      have hd : HasDerivAt (fun x => a * x + -(θ / 2)) a t := by
        simpa using ((hasDerivAt_id t).const_mul a).add_const (-(θ / 2))
      refine hd.hasDerivWithinAt.congr_of_eventuallyEq ?_ (left t h1.le)
      filter_upwards [(nhdsWithin_le_nhds (Iio_mem_nhds h1) :
        Iio t1 ∈ nhdsWithin t (Ioi t))] with x hx using left x (le_of_lt hx)
    · by_cases h2 : t2 ≤ t
      · simp only [φ', ite_eq_left (Or.inr h2)]
        have hd : HasDerivAt (fun x => a * (x - t2)) a t := by
          simpa using ((hasDerivAt_id t).sub_const t2).const_mul a
        refine hd.hasDerivWithinAt.congr_of_eventuallyEq ?_ (right t h2)
        filter_upwards [(self_mem_nhdsWithin : Ioi t ∈ nhdsWithin t (Ioi t))] with x hx
        exact right x (h2.trans (le_of_lt hx))
      · simp only [φ', ite_eq_right (not_or.mpr ⟨h1, h2⟩)]
        refine (hasDerivAt_const t (0 : ℝ)).hasDerivWithinAt.congr_of_eventuallyEq
          ?_ (middle t (le_of_not_gt h1) (le_of_not_ge h2))
        filter_upwards [(self_mem_nhdsWithin : Ioi t ∈ nhdsWithin t (Ioi t)),
          (nhdsWithin_le_nhds (Iio_mem_nhds (lt_of_not_ge h2)) :
            Iio t2 ∈ nhdsWithin t (Ioi t))] with x hx hx'
        exact middle x ((le_of_not_gt h1).trans (le_of_lt hx)) (le_of_lt hx')
  have hi : IntervalIntegrable φ' volume 0 T := by
    rw [intervalIntegrable_iff]
    have hconst := (intervalIntegrable_iff.mp
      (intervalIntegrable_const (c := a) (μ := volume) (a := 0) (b := T)))
    have h := hconst.indicator (measurableSet_Iio.union measurableSet_Ici :
      MeasurableSet (Iio t1 ∪ Ici t2))
    have heq : φ' = (Iio t1 ∪ Ici t2).indicator (fun _ => a) := by
      funext t
      simp only [φ', indicator_apply, mem_union, mem_Iio, mem_Ici]
    exact heq ▸ h
  have hb (t : ℝ) : |φ' t| ≤ vMax / ρ := by
    change |φ' t| ≤ a
    dsimp only [φ']
    split_ifs <;> simp [abs_of_pos ha, ha.le]
  have hIntegral (F : ℝ → ℝ) (hF : Continuous F) :
      (∫ t in (0)..T, vMax * F (φ t)) =
        ρ * (∫ x in (-(θ / 2))..(θ / 2), F x) + ℓ * F 0 := by
    have hcF : Continuous (fun t => vMax * F (φ t)) :=
      continuous_const.mul (hF.comp hφ)
    have hfirst : (∫ t in (0 : ℝ)..t1, vMax * F (φ t)) =
        ρ * (∫ x in (-(θ / 2))..0, F x) := by
      calc
        _ = ∫ t in (0 : ℝ)..t1, vMax * F (a * (t - 0) + -(θ / 2)) := by
          refine integral_congr fun t ht => ?_
          rw [uIcc_of_le ht1.le] at ht
          rw [left t ht.2, sub_zero]
        _ = _ := by rw [integral_arc ha.ne', harc, sub_zero, ha1, add_neg_cancel]
    have hmiddle : (∫ t in t1..t2, vMax * F (φ t)) = ℓ * F 0 := by
      calc
        _ = ∫ _ in t1..t2, vMax * F 0 := by
          refine integral_congr fun t ht => ?_
          rw [uIcc_of_le h12] at ht
          rw [middle t ht.1 ht.2]
        _ = _ := by
          rw [intervalIntegral.integral_const, smul_eq_mul, ← mul_assoc, mul_comm (t2 - t1),
            hstraight]
    have hsecond : (∫ t in t2..T, vMax * F (φ t)) = ρ * (∫ x in (0 : ℝ)..(θ / 2), F x) := by
      calc
        _ = ∫ t in t2..T, vMax * F (a * (t - t2) + 0) := by
          refine integral_congr fun t ht => ?_
          rw [uIcc_of_le h2T] at ht
          rw [right t ht.1, add_zero]
        _ = _ := by rw [integral_arc ha.ne', harc, add_zero, hlast]
    rw [← integral_add_adjacent_intervals (hcF.intervalIntegrable 0 t2)
      (hcF.intervalIntegrable t2 T),
      ← integral_add_adjacent_intervals (hcF.intervalIntegrable 0 t1)
        (hcF.intervalIntegrable t1 t2), hfirst, hmiddle, hsecond,
      ← integral_add_adjacent_intervals (hF.intervalIntegrable (-(θ / 2)) 0)
        (hF.intervalIntegrable 0 (θ / 2))]
    ring
  rw [← hTstar]
  refine ⟨φ, φ', ⟨hT, continuousOn_const, hφ.continuousOn, fun t _ => hderiv t, hi,
    fun _ _ => ⟨hv.le, le_rfl⟩, ?_, ?_⟩, hb, ?_⟩
  · simpa using left 0 ht1.le
  · exact ⟨0, by simpa [hlast] using right T h2T⟩
  constructor
  · rw [hIntegral Real.cos Real.continuous_cos, integral_cos, Real.sin_neg, Real.cos_zero]
    dsimp [ℓ]
    ring
  · rw [hIntegral Real.sin Real.continuous_sin, integral_sin, Real.cos_neg, Real.sin_zero]
    ring

private theorem tStar_le (hθ : 0 < θ) (hθπ : θ < π) (hv : 0 < vMax) (hρ0 : 0 ≤ ρ)
    (hρ : ∀ t ∈ Ioo 0 T, ρ * |φ' t| ≤ vMax)
    (hm : Motion vMax θ T u φ φ') (hc : Corner L θ T u φ) : tStar L θ ρ vMax ≤ T := by
  have h := lower_bound (ψ := 0) hρ0 hρ (by rw [abs_zero]; linarith)
    (by rw [abs_zero]; linarith) hm
  simp only [sub_zero, add_zero] at h
  rw [hc.1] at h
  apply (div_le_iff₀ hv).2
  linarith

/-- At the turn-rate limit, the full-speed arc–straight–arc blend attains the least time. -/
theorem turnRate_isLeast (hθ : 0 < θ) (hθπ : θ < π) (hv : 0 < vMax) (hω : 0 < ω)
    (hfit : vMax / ω * Real.tan (θ / 2) ≤ L) :
    IsLeast {T | ∃ u φ φ', Motion vMax θ T u φ φ' ∧ TurnRate ω T φ' ∧ Corner L θ T u φ}
      (tStar L θ (vMax / ω) vMax) := by
  have hρ : 0 < vMax / ω := div_pos hv hω
  obtain ⟨φ, φ', hm, hb, hc⟩ := exists_blend hθ hθπ hv hρ hfit
  constructor
  · refine ⟨fun _ => vMax, φ, φ', hm, ?_, hc⟩
    intro t _
    simpa [div_div_eq_mul_div, mul_comm vMax ω, mul_div_cancel_right₀ _ hv.ne'] using hb t
  · rintro T ⟨u, φ, φ', hm, hr, hc⟩
    refine tStar_le hθ hθπ hv hρ.le (fun t ht => ?_) hm hc
    exact (mul_le_mul_of_nonneg_left (hr t ht) hρ.le).trans_eq
      (div_mul_cancel₀ _ hω.ne')

/-- At the radius limit, the full-speed arc–straight–arc blend attains the least time. -/
theorem radius_isLeast (hθ : 0 < θ) (hθπ : θ < π) (hv : 0 < vMax) (hR : 0 < R)
    (hfit : R * Real.tan (θ / 2) ≤ L) :
    IsLeast {T | ∃ u φ φ', Motion vMax θ T u φ φ' ∧ Radius R T u φ' ∧ Corner L θ T u φ}
      (tStar L θ R vMax) := by
  obtain ⟨φ, φ', hm, hb, hc⟩ := exists_blend hθ hθπ hv hR hfit
  constructor
  · refine ⟨fun _ => vMax, φ, φ', hm, ?_, hc⟩
    intro t _
    exact (mul_le_mul_of_nonneg_left (hb t) hR.le).trans_eq (mul_div_cancel₀ _ hR.ne')
  · rintro T ⟨u, φ, φ', hm, hr, hc⟩
    refine tStar_le hθ hθπ hv hR.le (fun t ht => ?_) hm hc
    obtain ⟨_, _, _, _, _, hspeed, _, _⟩ := hm
    exact (hr t ht).trans (hspeed t ⟨ht.1.le, ht.2.le⟩).2

end Trajectories.Blend
