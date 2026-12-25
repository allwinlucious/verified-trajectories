/- The full-speed blend loses optimality above a 120 degree turn. -/
import Trajectories.Blends.BlendZone

noncomputable section

namespace Trajectories.BlendZone

open MeasureTheory intervalIntegral Set Filter
open scoped Real Topology

open private ramp rampRate ramp_continuous ramp_bounds ramp_before ramp_during ramp_after
  ramp_deriv rampRate_before rampRate_after
  from Trajectories.Blends.BlendZone

private def positiveSquare (x : ℝ) : ℝ := max 0 x ^ 2

private lemma positiveSquare_deriv (x : ℝ) :
    HasDerivAt positiveSquare (2 * max 0 x) x := by
  rcases lt_trichotomy x 0 with hx | rfl | hx
  · rw [max_eq_left hx.le, mul_zero]
    apply (hasDerivAt_const x (0 : ℝ)).congr_of_eventuallyEq
    filter_upwards [Iio_mem_nhds hx] with y hy
    simp [positiveSquare, max_eq_left (show y < 0 from hy).le]
  · simp only [max_self, mul_zero]
    rw [← hasDerivWithinAt_univ, ← (Iic_union_Ici : Iic (0 : ℝ) ∪ Ici 0 = univ)]
    apply HasDerivWithinAt.union
    · exact (hasDerivAt_const (0 : ℝ) (0 : ℝ)).hasDerivWithinAt.congr
        (fun y hy => by simp [positiveSquare, max_eq_left (show y ≤ 0 from hy)]) (by simp [positiveSquare])
    · have h : HasDerivAt (fun y : ℝ => y ^ 2) 0 0 := by
        convert (hasDerivAt_id (0 : ℝ)).pow 2 using 1 <;> norm_num [Pi.pow_def]
      exact h.hasDerivWithinAt.congr
        (fun y hy => by simp [positiveSquare, max_eq_right (show 0 ≤ y from hy)])
        (by simp [positiveSquare])
  · rw [max_eq_right hx.le]
    have h : HasDerivAt (fun y : ℝ => y ^ 2) (2 * x) x := by
      simpa [Pi.pow_def] using (hasDerivAt_id x).pow 2
    apply h.congr_of_eventuallyEq
    filter_upwards [Ioi_mem_nhds hx] with y hy
    simp [positiveSquare, max_eq_right (show 0 < y from hy).le]

/-- An inward polynomial bump, its derivative, and a time density which bounds
the speed of the perturbed velocity curve. -/
private lemma inward_bump {p : ℝ} (hp : π / 3 < p) (hpπ : p < π / 2) :
    ∃ q dq w : ℝ → ℝ,
      Continuous q ∧ Continuous dq ∧ Continuous w ∧
      (∀ x, HasDerivAt q (dq x) x) ∧
      (∀ x, 1 / 2 ≤ q x ∧ q x ≤ w x ∧ w x ≤ 1) ∧
      (∀ x, dq x ^ 2 + q x ^ 2 ≤ w x ^ 2) ∧
      q 0 = 1 ∧ q p = 1 ∧ w 0 = 1 ∧ w p = 1 ∧
      (∫ x in (0)..p, (1 - q x * Real.cos x) * w x) < p - Real.sin p := by
  let k := (π / 3 + p) / 2
  let η := (1 - 2 * Real.cos k) / 2
  let ε := η / 16
  let g (x : ℝ) := (x - k) * (p - x)
  let b (x : ℝ) := positiveSquare (g x)
  let db (x : ℝ) := (2 * max 0 (g x)) * ((p - x) - (x - k))
  let q (x : ℝ) := 1 - ε * b x
  let dq (x : ℝ) := -(ε * db x)
  let w (x : ℝ) := q x + η * (ε * b x)
  have hk : 0 < k := by dsimp [k]; linarith [Real.pi_pos]
  have hpk : k < p := by dsimp [k]; linarith
  have hcosk : Real.cos k < 1 / 2 := by
    rw [← Real.cos_pi_div_three]
    exact Real.cos_lt_cos_of_nonneg_of_le_pi (by positivity)
      (by linarith [Real.pi_pos]) (by dsimp [k]; linarith)
  have hcosk₀ : 0 < Real.cos k :=
    Real.cos_pos_of_mem_Ioo ⟨by linarith [Real.pi_pos], hpk.trans hpπ⟩
  have hη : 0 < η := by dsimp [η]; linarith
  have hη' : η ≤ 1 / 2 := by dsimp [η]; linarith
  have hε : 0 < ε := by dsimp [ε]; positivity
  have hb (x : ℝ) : 0 ≤ b x := sq_nonneg _
  have hb0 {x : ℝ} (hx : g x ≤ 0) : b x = 0 := by
    simp [b, positiveSquare, max_eq_left hx]
  have hsupport {x : ℝ} (hx : 0 < g x) : k < x ∧ x < p := by
    rcases mul_pos_iff.mp hx with h | h <;> constructor <;> linarith
  have hbounds (x : ℝ) : b x ≤ 16 ∧ db x ^ 2 ≤ 16 * b x := by
    by_cases hx : 0 < g x
    · obtain ⟨hxk, hxp⟩ := hsupport hx
      have hp₂ : p < 2 := by linarith [Real.pi_lt_four]
      have hg : g x ≤ 4 := by
        dsimp [g]
        convert mul_le_mul (show x - k ≤ 2 by linarith)
          (show p - x ≤ 2 by linarith) (by linarith) (by norm_num) using 1
        norm_num
      have hd : ((p - x) - (x - k)) ^ 2 ≤ 4 := by
        have h := abs_le.mpr (show -(2 : ℝ) ≤ (p - x) - (x - k) ∧
          (p - x) - (x - k) ≤ 2 by constructor <;> linarith)
        simpa [sq_abs] using (show |(p - x) - (x - k)| ^ 2 ≤ 4 from
          (pow_le_pow_left₀ (abs_nonneg _) h 2).trans_eq (by norm_num))
      simp only [b, db, positiveSquare, max_eq_right hx.le]
      constructor
      · exact (pow_le_pow_left₀ hx.le hg 2).trans_eq (by norm_num)
      · calc
          _ = 4 * g x ^ 2 * ((p - x) - (x - k)) ^ 2 := by ring
          _ ≤ 4 * g x ^ 2 * 4 := mul_le_mul_of_nonneg_left hd (by positivity)
          _ = _ := by ring
    · simp [hb0 (le_of_not_gt hx), db, max_eq_left (le_of_not_gt hx)]
  have hq (x : ℝ) : 1 / 2 ≤ q x ∧ q x ≤ w x ∧ w x ≤ 1 := by
    have hδ := mul_nonneg hε.le (hb x)
    have hδ' := mul_le_mul_of_nonneg_left (hbounds x).1 hε.le
    have he : ε * 16 = η := by dsimp [ε]; ring
    rw [he] at hδ'
    exact ⟨by dsimp [q]; linarith, le_add_of_nonneg_right (mul_nonneg hη.le hδ),
      by dsimp [w, q]; nlinarith [mul_nonneg (show 0 ≤ 1 - η by linarith) hδ]⟩
  have hacc (x : ℝ) : dq x ^ 2 + q x ^ 2 ≤ w x ^ 2 := by
    have hqpos : 0 < 2 * q x := by linarith [(hq x).1]
    let C := dq x ^ 2 / (2 * q x)
    have hC₀ : 0 ≤ C := div_nonneg (sq_nonneg _) hqpos.le
    have hCe : (2 * q x) * C = dq x ^ 2 := mul_div_cancel₀ _ hqpos.ne'
    have hroot : Real.sqrt (dq x ^ 2 + q x ^ 2) ≤ q x + C :=
      Real.sqrt_le_iff.mpr ⟨by linarith [(hq x).1],
        by nlinarith only [hCe, sq_nonneg C]⟩
    have hC : C ≤ dq x ^ 2 := div_le_self (sq_nonneg _) (by linarith [(hq x).1])
    have hh := mul_le_mul_of_nonneg_left (hbounds x).2 (sq_nonneg ε)
    have he : ε ^ 2 * (16 * b x) = η * (ε * b x) := by dsimp [ε]; ring
    rw [he] at hh
    have hdq' : dq x ^ 2 ≤ η * (ε * b x) := by dsimp [dq]; nlinarith only [hh]
    have hroot' : Real.sqrt (dq x ^ 2 + q x ^ 2) ≤ w x :=
      hroot.trans (add_le_add_right (hC.trans hdq') (q x))
    exact (Real.sqrt_le_iff.mp hroot').2
  have hdb (x : ℝ) : HasDerivAt b (db x) x := by
    have hg : HasDerivAt g ((p - x) - (x - k)) x := by
      convert (((hasDerivAt_id x).sub_const k).mul ((hasDerivAt_id x).const_sub p)) using 1 <;> simp [g, Pi.mul_def, sub_eq_add_neg]
    exact (positiveSquare_deriv (g x)).comp x hg
  have hdc : Continuous dq := by unfold dq db g; fun_prop
  have hbC : Continuous b := continuous_iff_continuousAt.mpr fun x => (hdb x).continuousAt
  have hqc : Continuous q := by unfold q; fun_prop
  have hwc : Continuous w := by unfold w; fun_prop
  have hz : b 0 = 0 := hb0 (by dsimp [g]; nlinarith [mul_pos hk (show 0 < p by linarith)])
  have hbp : b p = 0 := by simp [b, positiveSquare, g]
  refine ⟨q, dq, w, hqc, hdc, hwc, fun x => ?_, hq, hacc,
    by simp [q, hz], by simp [q, hbp], by simp [w, q, hz], by simp [w, q, hbp], ?_⟩
  · exact ((hdb x).const_mul ε).const_sub 1
  let f (x : ℝ) := (1 - q x * Real.cos x) * w x
  have hfc : Continuous f := by unfold f; fun_prop
  have hbase : Continuous (fun x : ℝ => 1 - Real.cos x) := by fun_prop
  have hf (x : ℝ) (hx : x ∈ Icc 0 p) :
      f x - (1 - Real.cos x) ≤ -(η * (ε * b x)) := by
    by_cases hgx : 0 < g x
    · have hcx : 0 ≤ Real.cos x :=
        (Real.cos_pos_of_mem_Ioo ⟨by linarith [hx.1, Real.pi_pos], hx.2.trans_lt hpπ⟩).le
      have hc := (Real.cos_le_cos_of_nonneg_of_le_pi hk.le (by linarith [hx.2, Real.pi_pos])
        (hsupport hgx).1.le)
      have hfirst : 2 * Real.cos x - 1 + η * (1 - Real.cos x) ≤ -η := by
        have hn := mul_nonneg hη.le hcx
        dsimp [η] at *
        linarith
      have hδ := mul_nonneg hε.le (hb x)
      have hfirst' := mul_le_mul_of_nonneg_left hfirst hδ
      have hsecond := mul_nonneg
        (mul_nonneg (show 0 ≤ 1 - η by linarith) hcx) (sq_nonneg (ε * b x))
      dsimp only [f, q, w]
      nlinarith only [hfirst', hsecond]
    · simp [f, q, w, hb0 (le_of_not_gt hgx)]
  have hlt : (∫ x in (0)..p, f x) < ∫ x in (0)..p, (1 - Real.cos x) := by
    apply integral_lt_integral_of_continuousOn_of_le_of_exists_lt
      (by linarith : 0 < p) hfc.continuousOn hbase.continuousOn
    · intro x hx
      have hh := hf x ⟨hx.1.le, hx.2⟩
      have hn : 0 ≤ η * (ε * b x) := mul_nonneg hη.le (mul_nonneg hε.le (hb x))
      linarith
    · let x := (k + p) / 2
      have hx : x ∈ Icc 0 p := ⟨by dsimp [x]; linarith, by dsimp [x]; linarith⟩
      have hgx : 0 < g x := mul_pos (by dsimp [x]; linarith) (by dsimp [x]; linarith)
      have hbpos : 0 < b x := by simpa [b, positiveSquare, max_eq_right hgx.le] using pow_pos hgx 2
      have hn : 0 < η * (ε * b x) := mul_pos hη (mul_pos hε hbpos)
      exact ⟨x, hx, by linarith [hf x hx]⟩
  rw [integral_sub intervalIntegrable_const (Real.continuous_cos.intervalIntegrable ..),
    intervalIntegral.integral_const, integral_cos] at hlt
  simpa [f] using hlt

private lemma integral_join {f : ℝ → ℝ} (hf : Continuous f) (a b c : ℝ) :
    (∫ x in a..b, f x) + (∫ x in b..c, f x) = ∫ x in a..c, f x :=
  integral_add_adjacent_intervals (hf.intervalIntegrable ..) (hf.intervalIntegrable ..)

private lemma integral_of_eqOn {f g : ℝ → ℝ} {a b : ℝ} (hab : a ≤ b)
    (h : EqOn f g (Icc a b)) : (∫ x in a..b, f x) = ∫ x in a..b, g x :=
  integral_congr (by rwa [uIcc_of_le hab])

-- Integrate a positive time density to obtain a global change of time.
private lemma clock {k : ℝ} (hk : 0 < k) {w : ℝ → ℝ} (hw : Continuous w)
    (hw₀ : ∀ x, 1 / 2 ≤ w x) :
    ∃ H : ℝ ≃o ℝ, H 0 = 0 ∧
      (∀ x, HasDerivAt H (k * w x) x) ∧
      (∀ x, HasDerivAt H.symm (k * w (H.symm x))⁻¹ x) ∧
      ∀ a b, H b - H a = k * ∫ x in a..b, w x := by
  let F (t : ℝ) := k * ∫ x in (0)..t, w x
  have hF (t : ℝ) : HasDerivAt F (k * w t) t :=
    (integral_hasDerivAt_right (hw.intervalIntegrable 0 t)
      hw.stronglyMeasurable.stronglyMeasurableAtFilter hw.continuousAt).const_mul k
  have hFc : Continuous F := continuous_iff_continuousAt.mpr fun t => (hF t).continuousAt
  have hF0 : F 0 = 0 := by simp [F]
  have hstep (a b : ℝ) : F b - F a = k * ∫ x in a..b, w x := by
    have := integral_join hw 0 a b
    dsimp [F]
    linarith only [congrArg (k * ·) this]
  have hbound {a b : ℝ} (hab : a ≤ b) : k * ((b - a) / 2) ≤ F b - F a := by
    rw [hstep]
    apply mul_le_mul_of_nonneg_left _ hk.le
    simpa [div_eq_mul_inv] using integral_mono_on hab
      (μ := volume) (f := fun _ => (1 / 2 : ℝ)) intervalIntegrable_const
      (hw.intervalIntegrable a b) (fun x _ => hw₀ x)
  have hmono : StrictMono F := by
    intro a b hab
    have hh := hbound hab.le
    have hp : 0 < k * ((b - a) / 2) := mul_pos hk (by linarith)
    linarith
  have hsurj : Function.Surjective F := by
    intro y
    let B := 2 * |y| / k
    have hB : 0 ≤ B := by dsimp [B]; positivity
    have he : k * (B / 2) = |y| := by dsimp [B]; field_simp
    have hl := hbound (neg_nonpos.mpr hB)
    have hu := hbound hB
    change k * ((B - 0) / 2) ≤ F B - F 0 at hu
    rw [hF0, sub_zero, sub_zero, he] at hu
    rw [hF0, sub_neg_eq_add, zero_add, he] at hl
    have hy : y ∈ Icc (F (-B)) (F B) := ⟨by linarith [neg_abs_le y], (le_abs_self y).trans hu⟩
    obtain ⟨x, _, hx⟩ := intermediate_value_Icc (by linarith : -B ≤ B) hFc.continuousOn hy
    exact ⟨x, hx⟩
  let H := StrictMono.orderIsoOfSurjective F hmono hsurj
  refine ⟨H, hF0, hF, ?_, hstep⟩
  intro x
  exact HasDerivAt.of_local_left_inverse H.symm.continuous.continuousAt (hF (H.symm x))
    (mul_pos hk (lt_of_lt_of_le (by norm_num) (hw₀ _))).ne'
    (Filter.Eventually.of_forall H.apply_symm_apply)

private lemma bounded_intervalIntegrable {f : ℝ → ℝ} (hf : Measurable f) {C : ℝ}
    (hC : ∀ x, |f x| ≤ C) (a b : ℝ) : IntervalIntegrable f volume a b := by
  rw [intervalIntegrable_iff]
  refine IntegrableOn.of_bound ?_ hf.aestronglyMeasurable C
    (Filter.Eventually.of_forall fun x => by simpa [Real.norm_eq_abs] using hC x)
  exact (isCompact_uIcc.measure_lt_top).trans_le' (measure_mono Ioc_subset_Icc_self)

-- Rescale the perturbed motion to speed V and acceleration A in physical time.
private lemma motion_of_clock {V A B : ℝ} (hV : 0 < V) (hA : 0 < A) (hB : 0 ≤ B)
    {q φ dq dφ w : ℝ → ℝ} (hq : Continuous q) (hφ : Continuous φ) (hw : Continuous w)
    (hdq : Measurable dq) (hdφ : Measurable dφ)
    (hqd : ∀ x, HasDerivWithinAt q (dq x) (Ioi x) x)
    (hφd : ∀ x, HasDerivWithinAt φ (dφ x) (Ioi x) x)
    (hq₀ : ∀ x, 1 / 2 ≤ q x) (hq₁ : ∀ x, q x ≤ 1) (hw₀ : ∀ x, 1 / 2 ≤ w x)
    (hacc : ∀ x, dq x ^ 2 + (q x * dφ x) ^ 2 ≤ w x ^ 2)
    (hstart : q 0 = 1) (hend : q B = 1) :
    ∃ (H : ℝ ≃o ℝ) (u ψ u' ψ' : ℝ → ℝ),
      H 0 = 0 ∧ u = (fun x => V * q (H.symm x)) ∧ ψ = φ ∘ H.symm ∧
      AccMotion V A (H B) u ψ u' ψ' ∧
      (∀ a b, H b - H a = (V / A) * ∫ x in a..b, w x) ∧
      ∀ (f : ℝ → ℝ) (a b : ℝ), Continuous f →
        (∫ t in H a..H b, u t * f (ψ t)) =
          (V ^ 2 / A) * ∫ x in a..b, q x * f (φ x) * w x := by
  let k := V / A
  have hk : 0 < k := div_pos hV hA
  obtain ⟨H, H0, Hd, Hsd, Hstep⟩ := clock hk hw hw₀
  let u (x : ℝ) := V * q (H.symm x)
  let ψ := φ ∘ H.symm
  let u' (x : ℝ) := V * (dq (H.symm x) * (k * w (H.symm x))⁻¹)
  let ψ' (x : ℝ) := dφ (H.symm x) * (k * w (H.symm x))⁻¹
  have hu : Continuous u := continuous_const.mul (hq.comp H.symm.continuous)
  have hψ : Continuous ψ := hφ.comp H.symm.continuous
  have hmap (x : ℝ) : MapsTo H.symm (Ioi x) (Ioi (H.symm x)) :=
    fun _ hy => H.symm.strictMono hy
  have hud (x : ℝ) : HasDerivWithinAt u (u' x) (Ioi x) x :=
    (((hqd (H.symm x)).comp x (Hsd x).hasDerivWithinAt (hmap x)).const_mul V)
  have hψd (x : ℝ) : HasDerivWithinAt ψ (ψ' x) (Ioi x) x :=
    (hφd (H.symm x)).comp x (Hsd x).hasDerivWithinAt (hmap x)
  have hacc' (x : ℝ) : u' x ^ 2 + (u x * ψ' x) ^ 2 ≤ A ^ 2 := by
    let z := H.symm x
    have hne : w z ≠ 0 := by linarith [hw₀ z]
    have hscale : V * (k * w z)⁻¹ = A / w z := by dsimp [k]; field_simp
    have heq : u' x ^ 2 + (u x * ψ' x) ^ 2 =
        (A / w z) ^ 2 * (dq z ^ 2 + (q z * dφ z) ^ 2) := by
      rw [← hscale]
      dsimp [u, u', ψ', z]
      ring
    rw [heq]
    calc
      _ ≤ (A / w z) ^ 2 * w z ^ 2 := mul_le_mul_of_nonneg_left (hacc z) (sq_nonneg _)
      _ = _ := by field_simp
  have hu' : Measurable u' := by
    have hm := H.symm.continuous.measurable
    exact measurable_const.mul ((hdq.comp hm).mul
      ((measurable_const.mul (hw.measurable.comp hm)).inv))
  have hψ' : Measurable ψ' := by
    have hm := H.symm.continuous.measurable
    exact (hdφ.comp hm).mul ((measurable_const.mul (hw.measurable.comp hm)).inv)
  have hu'b (x : ℝ) : |u' x| ≤ A := by
    have hh := hacc' x
    rw [← sq_abs (u' x)] at hh
    nlinarith [sq_nonneg (u x * ψ' x), abs_nonneg (u' x)]
  have hψ'b (x : ℝ) : |ψ' x| ≤ 2 * A / V := by
    have hu₀ : V / 2 ≤ u x := by
      dsimp [u]
      simpa [div_eq_mul_inv] using mul_le_mul_of_nonneg_left (hq₀ (H.symm x)) hV.le
    have habs : |u x * ψ' x| ≤ A := by
      have hh := hacc' x
      rw [← sq_abs (u x * ψ' x)] at hh
      nlinarith [sq_nonneg (u' x), abs_nonneg (u x * ψ' x)]
    rw [abs_mul, abs_of_nonneg (by linarith : 0 ≤ u x)] at habs
    rw [le_div_iff₀ hV]
    nlinarith [mul_le_mul_of_nonneg_right hu₀ (abs_nonneg (ψ' x))]
  have hS0 : H.symm 0 = 0 := by exact (congrArg H.symm H0).symm.trans (H.symm_apply_apply 0)
  refine ⟨H, u, ψ, u', ψ', H0, rfl, rfl, ?_, Hstep, ?_⟩
  · exact ⟨by simpa only [H0] using H.monotone hB, hu.continuousOn, hψ.continuousOn,
      fun x _ => hud x, fun x _ => hψd x, bounded_intervalIntegrable hu' hu'b ..,
      bounded_intervalIntegrable hψ' hψ'b .., fun x _ =>
        ⟨mul_nonneg hV.le (by linarith [hq₀ (H.symm x)]),
          mul_le_of_le_one_right hV.le (hq₁ _)⟩, fun x _ => hacc' x,
      by simp [u, hS0, hstart], by simp [u, hend]⟩
  · intro f a b hf
    let g (t : ℝ) := u t * f (ψ t)
    change (∫ t in H a..H b, g t) = _
    have hg : Continuous g := hu.mul (hf.comp hψ)
    rw [← integral_comp_mul_deriv (fun x _ => Hd x)
      (continuous_const.mul hw).continuousOn hg, ← intervalIntegral.integral_const_mul]
    apply integral_congr
    intro x _
    simp only [Function.comp_apply, g, u, ψ, H.symm_apply_apply]
    dsimp [k]
    ring

/-- For turns above 120 degrees, a sufficiently large zone admits a trip
strictly faster than the full-speed arc–straight–arc blend. The radius
condition gives each half-turn room in both bisector coordinates. -/
theorem zone_not_optimal {V A θ r L1 L2 : ℝ}
    (hθ : 2 * π / 3 < θ) (hθπ : θ < π) (hV : 0 < V) (hA : 0 < A)
    (hroom : (V ^ 2 / A) * (θ / 2) ≤ r * min (Real.cos (θ / 2)) (Real.sin (θ / 2)))
    (hL1 : r ≤ L1) (hL2 : r ≤ L2) :
    ∃ T ∈ {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Zone θ r L1 L2 T u φ},
      T < zoneTime V A θ r L1 L2 := by
  let p := θ / 2
  let c := Real.cos p
  let s := Real.sin p
  let ρ := V ^ 2 / A
  let k := V / A
  have hp : π / 3 < p := by dsimp [p]; linarith
  have hp₀ : 0 < p := by linarith [Real.pi_pos]
  have hpπ : p < π / 2 := by dsimp [p]; linarith
  have hc : 0 < c := Real.cos_pos_of_mem_Ioo ⟨by linarith [Real.pi_pos], hpπ⟩
  have hs : 0 < s := Real.sin_pos_of_pos_of_lt_pi hp₀ (by linarith [Real.pi_pos])
  have hρ : 0 < ρ := by dsimp [ρ]; positivity
  have hk : 0 < k := div_pos hV hA
  have hr : 0 ≤ r := nonneg_of_mul_nonneg_left
    ((mul_pos hρ hp₀).le.trans hroom) (lt_min hc hs)
  have hrc : ρ * p ≤ r * c := hroom.trans (mul_le_mul_of_nonneg_left (min_le_left ..) hr)
  have hrs : ρ * p ≤ r * s := hroom.trans (mul_le_mul_of_nonneg_left (min_le_right ..) hr)
  obtain ⟨q, dq, w, hq, hdq, hw, hqd, hbound, hacc, hq0, hqp, hw0, hwp, hgain⟩ :=
    inward_bump hp hpπ
  have hq₀ (x : ℝ) : 0 ≤ q x := by linarith [(hbound x).1]
  have hw₀ (x : ℝ) : 1 / 2 ≤ w x := (hbound x).1.trans (hbound x).2.1
  have hqw (x : ℝ) : q x * w x ≤ 1 :=
    (mul_le_mul_of_nonneg_right ((hbound x).2.1.trans (hbound x).2.2)
      (by linarith [hw₀ x])).trans (by simpa using (hbound x).2.2)
  let X := ∫ x in (0)..p, q x * Real.cos x * w x
  let W := ∫ x in (0)..p, w x
  have hX : X ≤ p := by
    have hh := integral_mono_on (μ := volume) hp₀.le (g := fun _ => (1 : ℝ))
      (((hq.mul Real.continuous_cos).mul hw).intervalIntegrable 0 p) intervalIntegrable_const
    calc
      X ≤ ∫ _ in (0)..p, (1 : ℝ) := by
        apply hh
        intro x _
        calc
          _ ≤ q x * 1 * w x := mul_le_mul_of_nonneg_right
            (mul_le_mul_of_nonneg_left (Real.cos_le_one x) (hq₀ x)) (by linarith [hw₀ x])
          _ ≤ _ := by simpa using hqw x
      _ = p := by simp
  have hgain' : W - X < p - s := by
    dsimp [W, X, s]
    have hi : IntervalIntegrable (fun x => q x * Real.cos x * w x) volume 0 p :=
      ((hq.mul Real.continuous_cos).mul hw).intervalIntegrable ..
    rw [← integral_sub (hw.intervalIntegrable ..) hi]
    convert hgain using 1
    apply integral_congr
    intro x _
    ring
  -- In the reference parameter each turn has length p. The straight length
  -- makes up the rest of the chord after the two perturbed turns.
  let E := 2 * r * c / ρ - 2 * X
  have hE : 0 ≤ E := by
    have hh := (le_div_iff₀ hρ).mpr (show p * ρ ≤ r * c by linarith only [hrc])
    have he : 2 * r * c / ρ = 2 * (r * c / ρ) := by ring
    dsimp [E]
    linarith
  let a := (L1 - r) / ρ
  let j := a + p
  let l := j + E
  let b := l + p
  let B := b + (L2 - r) / ρ
  have ha : 0 ≤ a := div_nonneg (sub_nonneg.mpr hL1) hρ.le
  have haj : a ≤ j := le_add_of_nonneg_right hp₀.le
  have hjl : j ≤ l := le_add_of_nonneg_right hE
  have hlb : l ≤ b := le_add_of_nonneg_right hp₀.le
  have hjb := hjl.trans hlb
  have hab := haj.trans hjb
  have hbB : b ≤ B := le_add_of_nonneg_right (div_nonneg (sub_nonneg.mpr hL2) hρ.le)
  let α (t : ℝ) := p - ramp a p t
  let β (t : ℝ) := ramp l p t
  let φ (t : ℝ) := -α t + β t
  let Q (t : ℝ) := q (α t) + q (β t) - 1
  let U (t : ℝ) := w (α t) + w (β t) - 1
  let dQ (t : ℝ) := dq (α t) * (-rampRate a p t) + dq (β t) * rampRate l p t
  let dφ (t : ℝ) := rampRate a p t + rampRate l p t
  have hα : Continuous α := continuous_const.sub (ramp_continuous a p)
  have hβ : Continuous β := ramp_continuous l p
  have hφ : Continuous φ := hα.neg.add hβ
  have hQ : Continuous Q := ((hq.comp hα).add (hq.comp hβ)).sub continuous_const
  have hU : Continuous U := ((hw.comp hα).add (hw.comp hβ)).sub continuous_const
  have hαp {t : ℝ} (ht : t ≤ a) : α t = p := by simp [α, ramp_before hp₀.le ht]
  have hα0 {t : ℝ} (ht : j ≤ t) : α t = 0 := by simp [α, ramp_after hp₀.le ht]
  have hβ0 {t : ℝ} (ht : t ≤ l) : β t = 0 := ramp_before hp₀.le ht
  have hβp {t : ℝ} (ht : b ≤ t) : β t = p := ramp_after hp₀.le ht
  have hαrange (t : ℝ) : α t ∈ Icc 0 p := by
    obtain ⟨h₁, h₂⟩ := ramp_bounds (a := a) (t := t) hp₀.le
    exact ⟨sub_nonneg.mpr h₂, sub_le_self _ h₁⟩
  have hβrange (t : ℝ) : β t ∈ Icc 0 p := ramp_bounds hp₀.le
  have hleft {t : ℝ} (ht : t ≤ l) :
      Q t = q (α t) ∧ U t = w (α t) ∧ φ t = -α t := by
    simp [Q, U, φ, hβ0 ht, hq0, hw0]
  have hright {t : ℝ} (ht : j ≤ t) :
      Q t = q (β t) ∧ U t = w (β t) ∧ φ t = β t := by
    simp [Q, U, φ, hα0 ht, hq0, hw0]
  have hstraight {t : ℝ} (ht : t ∈ Icc j l) : Q t = 1 ∧ U t = 1 ∧ φ t = 0 := by
    rw [(hleft ht.2).1, (hleft ht.2).2.1, (hleft ht.2).2.2, hα0 ht.1, hq0, hw0, neg_zero]
    exact ⟨rfl, rfl, rfl⟩
  have hleg₁ {t : ℝ} (ht : t ≤ a) : Q t = 1 ∧ U t = 1 ∧ φ t = -p := by
    obtain ⟨h₁, h₂, h₃⟩ := hleft (ht.trans (haj.trans hjl))
    exact ⟨by rw [h₁, hαp ht, hqp], by rw [h₂, hαp ht, hwp], by rw [h₃, hαp ht]⟩
  have hleg₂ {t : ℝ} (ht : b ≤ t) : Q t = 1 ∧ U t = 1 ∧ φ t = p := by
    obtain ⟨h₁, h₂, h₃⟩ := hright (hjb.trans ht)
    exact ⟨by rw [h₁, hβp ht, hqp], by rw [h₂, hβp ht, hwp], by rw [h₃, hβp ht]⟩
  have hQU (t : ℝ) : 1 / 2 ≤ Q t ∧ Q t ≤ 1 ∧ 1 / 2 ≤ U t ∧ U t ≤ 1 := by
    by_cases ht : t ≤ l
    · rw [(hleft ht).1, (hleft ht).2.1]
      exact ⟨(hbound _).1, (hbound _).2.1.trans (hbound _).2.2, hw₀ _, (hbound _).2.2⟩
    · have h := hright (hjl.trans (le_of_not_ge ht))
      rw [h.1, h.2.1]
      exact ⟨(hbound _).1, (hbound _).2.1.trans (hbound _).2.2, hw₀ _, (hbound _).2.2⟩
  have hαd (t : ℝ) : HasDerivWithinAt α (-rampRate a p t) (Ioi t) t :=
    (ramp_deriv hp₀.le t).const_sub p
  have hφd (t : ℝ) : HasDerivWithinAt φ (dφ t) (Ioi t) t := by
    simpa [φ, β, dφ, Pi.add_def, Pi.neg_def] using (hαd t).neg.add (ramp_deriv (a := l) hp₀.le t)
  have hQd (t : ℝ) : HasDerivWithinAt Q (dQ t) (Ioi t) t :=
    (((hqd (α t)).comp_hasDerivWithinAt t (hαd t)).add
      ((hqd (β t)).comp_hasDerivWithinAt t (ramp_deriv (a := l) hp₀.le t))).sub_const 1
  have hrate (z : ℝ) : Measurable (rampRate z p) :=
    measurable_const.ite measurableSet_Ico measurable_const
  have hdQ : Measurable dQ :=
    (((hdq.comp hα).measurable).mul (hrate a).neg).add (((hdq.comp hβ).measurable).mul (hrate l))
  have hdφ : Measurable dφ := (hrate a).add (hrate l)
  have hAcc (t : ℝ) : dQ t ^ 2 + (Q t * dφ t) ^ 2 ≤ U t ^ 2 := by
    by_cases ht : t < l
    · rw [(hleft ht.le).1, (hleft ht.le).2.1]
      dsimp [dQ, dφ]
      rw [rampRate_before ht]
      unfold rampRate
      split_ifs
      · simpa using hacc (α t)
      · simpa using sq_nonneg (w (α t))
    · have ht' := le_of_not_gt ht
      rw [(hright (hjl.trans ht')).1, (hright (hjl.trans ht')).2.1]
      dsimp [dQ, dφ]
      rw [rampRate_after (hjl.trans ht')]
      unfold rampRate
      split_ifs
      · simpa using hacc (β t)
      · simpa using sq_nonneg (w (β t))
  obtain ⟨H, u, ψ, u', ψ', H0, rfl, rfl, hm, Hstep, Hint⟩ :=
    motion_of_clock hV hA (ha.trans (hab.trans hbB)) hQ hφ hU hdQ hdφ hQd hφd
      (fun t => (hQU t).1) (fun t => (hQU t).2.1) (fun t => (hQU t).2.2.1)
      hAcc (hleg₁ ha).1 (hleg₂ hbB).1
  -- Either turn is the same angle integral, with opposite transverse velocity.
  have hi₁ (F : ℝ → ℝ → ℝ → ℝ) :
      (∫ t in a..j, F (Q t) (U t) (φ t)) = ∫ x in (0)..p, F (q x) (w x) (-x) := by
    calc
      _ = ∫ t in a..j, F (q (j - t)) (w (j - t)) (-(j - t)) := by
        apply integral_of_eqOn haj
        intro t ht
        obtain ⟨h₁, h₂, h₃⟩ := hleft (ht.2.trans hjl)
        have he : α t = j - t := by
          change p - ramp a p t = _
          rw [ramp_during ht]
          dsimp [j]
          ring
        dsimp only
        rw [h₁, h₂, h₃, he]
      _ = _ := by
        have h := integral_comp_sub_left (a := a) (b := j)
          (fun x => F (q x) (w x) (-x)) j
        simpa [j] using h
  have hi₂ (F : ℝ → ℝ → ℝ → ℝ) :
      (∫ t in l..b, F (Q t) (U t) (φ t)) = ∫ x in (0)..p, F (q x) (w x) x := by
    calc
      _ = ∫ t in l..b, F (q (t - l)) (w (t - l)) (t - l) := by
        apply integral_of_eqOn hlb
        intro t ht
        obtain ⟨h₁, h₂, h₃⟩ := hright (hjl.trans ht.1)
        have he : β t = t - l := ramp_during ht
        dsimp only
        rw [h₁, h₂, h₃, he]
      _ = _ := by
        have h := integral_comp_sub_right (a := l) (b := b)
          (fun x => F (q x) (w x) x) l
        simpa [b] using h
  have hiS (F : ℝ → ℝ → ℝ → ℝ) :
      (∫ t in j..l, F (Q t) (U t) (φ t)) = E * F 1 1 0 := by
    rw [integral_of_eqOn hjl (g := fun _ => F 1 1 0) (fun t ht => by
      obtain ⟨h₁, h₂, h₃⟩ := hstraight ht
      dsimp only
      rw [h₁, h₂, h₃]), intervalIntegral.integral_const, smul_eq_mul]
    simp [l]
  have hturn (F : ℝ → ℝ → ℝ → ℝ) (hF : Continuous fun t => F (Q t) (U t) (φ t)) :
      (∫ t in a..b, F (Q t) (U t) (φ t)) =
        (∫ x in (0)..p, F (q x) (w x) (-x)) + E * F 1 1 0 +
          ∫ x in (0)..p, F (q x) (w x) x := by
    rw [← integral_join hF a l b, ← integral_join hF a j l, hi₁, hiS, hi₂]
  let dx (t : ℝ) := Q t * Real.cos (φ t) * U t
  let dy (t : ℝ) := Q t * Real.sin (φ t) * U t
  have hdx : Continuous dx := (hQ.mul (Real.continuous_cos.comp hφ)).mul hU
  have hdy : Continuous dy := (hQ.mul (Real.continuous_sin.comp hφ)).mul hU
  have hx : (∫ t in a..b, dx t) = 2 * r * c / ρ := by
    change (∫ t in a..b, (fun q w x => q * Real.cos x * w) (Q t) (U t) (φ t)) = _
    rw [hturn (fun q w x => q * Real.cos x * w) hdx]
    simp only [Real.cos_neg, Real.cos_zero, mul_one]
    change X + E + X = _
    dsimp [E]
    ring
  have hy : (∫ t in a..b, dy t) = 0 := by
    change (∫ t in a..b, (fun q w x => q * Real.sin x * w) (Q t) (U t) (φ t)) = _
    rw [hturn (fun q w x => q * Real.sin x * w) hdy]
    simp only [Real.sin_zero, mul_zero, zero_mul, add_zero, Real.sin_neg, mul_neg, neg_mul,
      intervalIntegral.integral_neg, neg_add_cancel]
  have hcos₀ {x : ℝ} (hx : x ∈ Icc 0 p) : 0 ≤ Real.cos x :=
    (Real.cos_pos_of_mem_Ioo ⟨by linarith [hx.1, Real.pi_pos], hx.2.trans_lt hpπ⟩).le
  have hsin₀ {x : ℝ} (hx : x ∈ Icc 0 p) : 0 ≤ Real.sin x :=
    Real.sin_nonneg_of_nonneg_of_le_pi hx.1 (by linarith [hx.2, Real.pi_pos])
  have hQ₀ (t : ℝ) : 0 ≤ Q t := by linarith [(hQU t).1]
  have hU₀ (t : ℝ) : 0 ≤ U t := by linarith [(hQU t).2.2.1]
  have hx₀ (t : ℝ) : 0 ≤ dx t := by
    have hc' : 0 ≤ Real.cos (φ t) := by
      by_cases ht : t ≤ l
      · rw [(hleft ht).2.2, Real.cos_neg]
        exact hcos₀ (hαrange t)
      · rw [(hright (hjl.trans (le_of_not_ge ht))).2.2]
        exact hcos₀ (hβrange t)
    exact mul_nonneg (mul_nonneg (hQ₀ t) hc') (hU₀ t)
  have hy₁ {t : ℝ} (ht : t ≤ j) : dy t ≤ 0 := by
    have hs' : Real.sin (φ t) ≤ 0 := by
      rw [(hleft (ht.trans hjl)).2.2, Real.sin_neg]
      exact neg_nonpos.mpr (hsin₀ (hαrange t))
    exact mul_nonpos_of_nonpos_of_nonneg (mul_nonpos_of_nonneg_of_nonpos (hQ₀ t) hs') (hU₀ t)
  have hy₂ {t : ℝ} (ht : j ≤ t) : 0 ≤ dy t := by
    have hs' : 0 ≤ Real.sin (φ t) := by
      rw [(hright ht).2.2]
      exact hsin₀ (hβrange t)
    exact mul_nonneg (mul_nonneg (hQ₀ t) hs') (hU₀ t)
  have hyb (t : ℝ) : -1 ≤ dy t := by
    have h₁ := mul_le_mul_of_nonneg_left (Real.neg_one_le_sin (φ t)) (hQ₀ t)
    have h₂ := mul_le_mul_of_nonneg_right h₁ (hU₀ t)
    have h₃ := mul_le_mul ((hQU t).2.1) ((hQU t).2.2.2) (hU₀ t) (by norm_num)
    dsimp [dy]
    nlinarith only [h₂, h₃]
  have hYmin : -p ≤ ∫ t in a..j, dy t := by
    have hh := integral_mono_on (μ := volume) haj (f := fun _ => (-1 : ℝ))
      intervalIntegrable_const (hdy.intervalIntegrable a j) (fun t _ => hyb t)
    simpa [j, smul_eq_mul] using hh
  have hdisk {t : ℝ} (ht : t ∈ Icc a b) :
      (-(r * c) + ρ * ∫ z in a..t, dx z) ^ 2 +
        (r * s + ρ * ∫ z in a..t, dy z) ^ 2 ≤ r ^ 2 := by
    have hx₁ := integral_nonneg (μ := volume) ht.1 (fun z _ => hx₀ z)
    have hx₂ := integral_nonneg (μ := volume) ht.2 (fun z _ => hx₀ z)
    have hx₃ : ρ * (∫ z in a..t, dx z) ≤ 2 * r * c := by
      have hh := mul_le_mul_of_nonneg_left
        (show (∫ z in a..t, dx z) ≤ 2 * r * c / ρ by linarith [integral_join hdx a t b])
        hρ.le
      rwa [mul_div_cancel₀ _ hρ.ne'] at hh
    have hY : -p ≤ (∫ z in a..t, dy z) ∧ (∫ z in a..t, dy z) ≤ 0 := by
      by_cases h : t ≤ j
      · have hnon {a' b' : ℝ} (hab' : a' ≤ b') (hb' : b' ≤ j) :
            (∫ z in a'..b', dy z) ≤ 0 := by
          have hh := integral_nonneg (μ := volume) hab'
            (f := fun z => -dy z) (fun z hz => neg_nonneg.mpr (hy₁ ((mem_Icc.mp hz).2.trans hb')))
          rwa [intervalIntegral.integral_neg, neg_nonneg] at hh
        have h₁ := hnon ht.1 h
        have h₂ := hnon h le_rfl
        exact ⟨by linarith [integral_join hdy a t j], h₁⟩
      · have h := le_of_not_ge h
        have h₁ := integral_nonneg (μ := volume) h (fun z hz => hy₂ hz.1)
        have h₂ := integral_nonneg (μ := volume) ht.2 (fun z hz => hy₂ (h.trans hz.1))
        exact ⟨by linarith [integral_join hdy a j t], by linarith [integral_join hdy a t b, hy]⟩
    have hXabs : |-(r * c) + ρ * ∫ z in a..t, dx z| ≤ r * c :=
      abs_le.mpr ⟨by linarith [mul_nonneg hρ.le hx₁], by linarith⟩
    have hY₀ : 0 ≤ r * s + ρ * ∫ z in a..t, dy z := by
      linarith [mul_le_mul_of_nonneg_left hY.1 hρ.le]
    have hY₁ : r * s + ρ * ∫ z in a..t, dy z ≤ r * s := by
      linarith [mul_nonpos_of_nonneg_of_nonpos hρ.le hY.2]
    have hxx := pow_le_pow_left₀ (abs_nonneg _) hXabs 2
    rw [sq_abs] at hxx
    have hyy := pow_le_pow_left₀ hY₀ hY₁ 2
    have hrr : (r * c) ^ 2 + (r * s) ^ 2 = r ^ 2 := by
      linear_combination r ^ 2 * (Real.sin_sq_add_cos_sq p)
    exact (add_le_add hxx hyy).trans_eq hrr
  have hW : (∫ t in a..b, U t) = W + E + W := by
    exact hturn (fun _ w _ => w) hU |>.trans (by simp [W])
  have hlegr₁ : (∫ t in (0)..a, U t) = a := by
    rw [integral_of_eqOn ha (g := fun _ => 1) (fun t ht => (hleg₁ ht.2).2.1)]
    simp
  have hlegr₂ : (∫ t in b..B, U t) = B - b := by
    rw [integral_of_eqOn hbB (g := fun _ => 1) (fun t ht => (hleg₂ ht.1).2.1)]
    simp
  have htime : H B = k * (a + (W + E + W) + (B - b)) := by
    simpa only [H0, sub_zero, ← integral_join hU 0 b B, ← integral_join hU 0 a b,
      hW, hlegr₁, hlegr₂] using Hstep 0 B
  have hratio : k / ρ = 1 / V := by dsimp [k, ρ]; field_simp
  have htime' : H B = (L1 + L2 - 2 * r + 2 * r * c) / V + k * (2 * (W - X)) := by
    rw [htime]
    dsimp only [a, B, E]
    rw [add_sub_cancel_left]
    calc
      _ = (k / ρ) * (L1 + L2 - 2 * r + 2 * r * c) + k * (2 * (W - X)) := by ring
      _ = _ := by rw [hratio]; ring
  have hfast : H B < zoneTime V A θ r L1 L2 := by
    rw [htime']
    unfold zoneTime
    change _ < (L1 + L2 - 2 * r + 2 * r * c) / V + k * (θ - 2 * s)
    gcongr
    dsimp [p] at hgain'
    linarith
  refine ⟨H B, ⟨_, _, u', ψ', hm, ?_⟩, hfast⟩
  refine ⟨H a, H b, by simpa only [H0] using H.monotone ha, H.monotone hab, H.monotone hbB,
    ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro t ht
    exact (hleg₁ (H.symm.monotone ht.2 |>.trans_eq (H.symm_apply_apply a))).2.2
  · have hh := Hint (fun _ => 1) 0 a continuous_const
    simp only [H0, mul_one] at hh
    rw [hh]
    rw [integral_of_eqOn ha (g := fun _ => 1) (fun t ht => by
      obtain ⟨h₁, h₂, _⟩ := hleg₁ ht.2
      simp [h₁, h₂]), intervalIntegral.integral_const, sub_zero, smul_eq_mul, mul_one]
    exact mul_div_cancel₀ _ hρ.ne'
  · refine ⟨0, fun t ht => ?_⟩
    have ht' := H.symm.monotone ht.1
    rw [H.symm_apply_apply] at ht'
    simpa [Function.comp_def, p] using (hleg₂ ht').2.2
  · have hh := Hint (fun _ => 1) b B continuous_const
    simp only [mul_one] at hh
    rw [hh]
    rw [integral_of_eqOn hbB (g := fun _ => 1) (fun t ht => by
      obtain ⟨h₁, h₂, _⟩ := hleg₂ ht.1
      simp [h₁, h₂]), intervalIntegral.integral_const, smul_eq_mul, mul_one]
    change ρ * (B - b) = _
    rw [show B - b = (L2 - r) / ρ by simp [B], mul_div_cancel₀ _ hρ.ne']
  · rw [Hint Real.cos a b Real.continuous_cos]
    change ρ * (∫ t in a..b, dx t) = _
    rw [hx, mul_div_cancel₀ _ hρ.ne']
  · rw [Hint Real.sin a b Real.continuous_sin]
    change ρ * (∫ t in a..b, dy t) = _
    rw [hy, mul_zero]
  · intro t ht
    let z := H.symm t
    have hz : z ∈ Icc a b := by
      change a ≤ H.symm t ∧ H.symm t ≤ b
      simpa only [H.symm_apply_apply] using
        (show H.symm (H a) ≤ H.symm t ∧ H.symm t ≤ H.symm (H b) from
          ⟨H.symm.monotone ht.1, H.symm.monotone ht.2⟩)
    have ht' : H z = t := H.apply_symm_apply t
    rw [← ht', Hint Real.cos a z Real.continuous_cos, Hint Real.sin a z Real.continuous_sin]
    exact hdisk hz

/-- When the turn has room, the full-speed blend is the fastest exactly up to a
turn of 120°. -/
theorem zone_isLeast_iff_le_two_pi_div_three {V A θ r L1 L2 : ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hV : 0 < V) (hA : 0 < A)
    (hroom : (V ^ 2 / A) * (θ / 2) ≤ r * min (Real.cos (θ / 2)) (Real.sin (θ / 2)))
    (hL1 : r ≤ L1) (hL2 : r ≤ L2) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Zone θ r L1 L2 T u φ}
      (zoneTime V A θ r L1 L2) ↔ θ ≤ 2 * π / 3 := by
  refine ⟨fun h => ?_, fun h => ?_⟩
  · by_contra! hlt
    obtain ⟨T, hT, hlt'⟩ := zone_not_optimal hlt hθπ hV hA hroom hL1 hL2
    exact (h.2 hT).not_gt hlt'
  have hc : 0 < Real.cos (θ / 2) :=
    Real.cos_pos_of_mem_Ioo ⟨by linarith [Real.pi_pos], by linarith⟩
  have hhalf : 1 / 2 ≤ Real.cos (θ / 2) := by
    have := Real.cos_le_cos_of_nonneg_of_le_pi (show 0 ≤ θ / 2 by linarith)
      (show π / 3 ≤ π by linarith [Real.pi_pos]) (show θ / 2 ≤ π / 3 by linarith)
    rwa [Real.cos_pi_div_three] at this
  have hρ : 0 < V ^ 2 / A := by positivity
  have hρθ : 0 < V ^ 2 / A * (θ / 2) := mul_pos hρ (by linarith)
  have hmin : 0 ≤ min (Real.cos (θ / 2)) (Real.sin (θ / 2)) :=
    le_min hc.le (Real.sin_nonneg_of_nonneg_of_le_pi (by linarith) (by linarith))
  have hr : 0 ≤ r := by
    by_contra! hr
    exact absurd (hρθ.trans_le hroom) (not_lt.mpr (mul_nonpos_of_nonpos_of_nonneg hr.le hmin))
  have hfit : V ^ 2 / A * Real.tan (θ / 2) ≤ r := by
    rw [Real.tan_eq_sin_div_cos, mul_div_assoc', div_le_iff₀ hc]
    exact ((mul_le_mul_of_nonneg_left (Real.sin_le (by linarith)) hρ.le).trans hroom).trans
      (mul_le_mul_of_nonneg_left (min_le_left _ _) hr)
  exact zone_isLeast hθ hθπ hhalf hV hA hr hfit hL1 hL2

end Trajectories.BlendZone
