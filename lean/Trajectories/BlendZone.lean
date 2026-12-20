/-
Acceleration-limited corner blends (spec/blend.md).
-/
import Trajectories.Blend
import Batteries.Tactic.OpenPrivate

namespace Trajectories.BlendZone

open MeasureTheory intervalIntegral Set Filter
open scoped Real Topology

/-- Speed and heading on the motion interval, with right derivatives and
a bound on the magnitude of the acceleration. -/
def AccMotion (V A T : ℝ) (u φ u' φ' : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ ContinuousOn u (Icc 0 T) ∧ ContinuousOn φ (Icc 0 T) ∧
    (∀ t ∈ Ioo 0 T, HasDerivWithinAt u (u' t) (Ioi t) t) ∧
    (∀ t ∈ Ioo 0 T, HasDerivWithinAt φ (φ' t) (Ioi t) t) ∧
    IntervalIntegrable u' volume 0 T ∧ IntervalIntegrable φ' volume 0 T ∧
    (∀ t ∈ Icc 0 T, 0 ≤ u t ∧ u t ≤ V) ∧
    (∀ t ∈ Ioo 0 T, u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2) ∧
    u 0 = V ∧ u T = V

/-- The motion follows the incoming leg, travels within the disk, and follows
the outgoing leg. Coordinates are relative to the corner and its bisector. -/
def Zone (θ r L1 L2 T : ℝ) (u φ : ℝ → ℝ) : Prop :=
  ∃ t1 t2, 0 ≤ t1 ∧ t1 ≤ t2 ∧ t2 ≤ T ∧
    (∀ t ∈ Icc 0 t1, φ t = -(θ / 2)) ∧ (∫ t in (0)..t1, u t) = L1 - r ∧
    (∃ m : ℤ, ∀ t ∈ Icc t2 T, φ t = θ / 2 + 2 * π * m) ∧ (∫ t in t2..T, u t) = L2 - r ∧
    (∫ t in t1..t2, u t * Real.cos (φ t)) = 2 * r * Real.cos (θ / 2) ∧
    (∫ t in t1..t2, u t * Real.sin (φ t)) = 0 ∧
    ∀ t ∈ Icc t1 t2,
      (-(r * Real.cos (θ / 2)) + ∫ τ in t1..t, u τ * Real.cos (φ τ)) ^ 2 +
        (r * Real.sin (θ / 2) + ∫ τ in t1..t, u τ * Real.sin (φ τ)) ^ 2 ≤ r ^ 2

noncomputable def zoneTime (V A θ r L1 L2 : ℝ) : ℝ :=
  (L1 + L2 - 2 * r + 2 * r * Real.cos (θ / 2)) / V + V / A * (θ - 2 * Real.sin (θ / 2))

noncomputable def h (q : ℝ) : ℝ := q ^ 2 * (2 - q) ^ 2

noncomputable def K (x : ℝ) : ℝ := x - Real.sin x

private theorem K_deriv (x : ℝ) : HasDerivAt K (1 - Real.cos x) x :=
  (hasDerivAt_id x).sub (Real.hasDerivAt_sin x)

private theorem K_neg (x : ℝ) : K (-x) = -K x := by simp [K, Real.sin_neg]; ring

private theorem K_nonneg {x : ℝ} (hx : 0 ≤ x) : 0 ≤ K x := sub_nonneg.mpr (Real.sin_le hx)

private theorem two_pi_pos : 0 < 2 * π := by positivity

private noncomputable def outerSlope (ap am : ℝ) : ℝ := (K ap + K am) / π

private noncomputable def Kbase (ap am x : ℝ) : ℝ :=
  K (max (-am) (min x ap)) -
    outerSlope ap am * (max 0 (x - π / 2) - max 0 (-x - π / 2))

/-- The bounded calibration in heading, with knees at `ap` and `-am`. -/
noncomputable def Kt (ap am x : ℝ) : ℝ := Kbase ap am (toIcoMod two_pi_pos (-π) x)

private theorem knee_lt_pi_div_three {x : ℝ} (hx : x ∈ Icc 0 (π / 2))
    (hc : 51 / 100 ≤ Real.cos x) : x < π / 3 := by
  by_contra! h
  have hc' := Real.cos_le_cos_of_nonneg_of_le_pi
    (show 0 ≤ π / 3 by positivity) (show x ≤ π by linarith [hx.2, Real.pi_pos]) h
  rw [Real.cos_pi_div_three] at hc'
  linarith

private theorem K_le_cos_cost {x : ℝ} (hx : |x| ≤ π / 3) :
    |K x| ≤ (2 / 5) * (1 - Real.cos x) := by
  have hpi : π < 3.24 := by linarith [Real.pi_lt_d2]
  have hx' : |x| ≤ 27 / 25 := by linarith
  let y := |x| / 2
  have hy : 0 ≤ y := by dsimp [y]; positivity
  have hy' : y ≤ 27 / 50 := by dsimp [y]; linarith
  have hs : (19 / 20) * y ≤ Real.sin y := by
    have hsq : y ^ 2 ≤ (27 / 50 : ℝ) ^ 2 :=
      pow_le_pow_left₀ hy hy' 2
    have h := mul_nonneg hy (show 0 ≤ 3 / 10 - y ^ 2 by linarith)
    linarith [Real.sin_ge_sub_cube hy]
  have hc : (361 / 800) * |x| ^ 2 ≤ 1 - Real.cos x := by
    have hsq := pow_le_pow_left₀ (show 0 ≤ (19 / 20) * y by positivity) hs 2
    have hcos := Real.cos_two_mul_eq_one_sub y
    rw [show 2 * y = |x| by dsimp [y]; ring, Real.cos_abs] at hcos
    dsimp [y] at hsq
    dsimp [y] at hcos
    nlinarith only [hcos, hsq]
  have hsmall := mul_nonneg (sq_nonneg |x|) (show 0 ≤ 27 / 25 - |x| by linarith)
  have hsin := Real.abs_sub_sin_le x
  dsimp only [K]
  nlinarith only [hc, hsmall, hsin, sq_nonneg |x|]

private theorem K_knee_bounds {x : ℝ} (hx : x ∈ Icc 0 (π / 2))
    (hc : 51 / 100 ≤ Real.cos x) : 0 ≤ K x ∧ K x ≤ 1 / 5 := by
  have h0 := K_nonneg hx.1
  have hh := K_le_cos_cost (x := x)
    (by rw [abs_of_nonneg hx.1]; exact (knee_lt_pi_div_three hx hc).le)
  rw [abs_of_nonneg h0] at hh
  exact ⟨h0, by linarith⟩

private theorem radial_coeff {q : ℝ} (hq : q ∈ Icc (0 : ℝ) 1) :
    0 ≤ q * (2 - q) ∧ q * (2 - q) ≤ 1 := by
  exact ⟨mul_nonneg hq.1 (by linarith [hq.2]), by nlinarith [sq_nonneg (1 - q)]⟩

private theorem calibration_middle_algebra {q k z : ℝ} (hq : q ∈ Icc (0 : ℝ) 1)
    (hk : k ∈ Icc (0 : ℝ) (49 / 100)) (hz : |z| ≤ (2 / 5) * k) :
    (4 * q * (2 - q) * (1 - q) * z) ^ 2 +
      (q * (2 - q) ^ 2 * k) ^ 2 ≤ (1 - q * (1 - k)) ^ 2 := by
  let w := 1 - q
  let b := q * (2 - q) ^ 2
  have hw : 0 ≤ w := sub_nonneg.mpr hq.2
  have hkhalf : k ≤ 1 / 2 := by linarith [hk.2]
  have hq3 : 0 ≤ q * (3 - q) := mul_nonneg hq.1 (by linarith [hq.2])
  have hgap : (16 / 25) * w ≤ 1 - k * q * (3 - q) := by
    have hle := mul_le_mul_of_nonneg_right hk.2 hq3
    have hsq := sq_nonneg (w - 15 / 98)
    dsimp [w] at hsq ⊢
    nlinarith
  have hsum : 2 * k ≤ w + (q + b) * k := by
    have hb : q ≤ b := by
      have hh := mul_nonneg (mul_nonneg hq.1 hw) (show 0 ≤ 3 - q by linarith [hq.2])
      dsimp [w] at hh
      dsimp [b]
      nlinarith
    have hb' := mul_le_mul_of_nonneg_right hb hk.1
    have hh := mul_nonneg hw (show 0 ≤ 1 - 2 * k by linarith)
    dsimp [w] at hh ⊢
    nlinarith
  have hfac := mul_le_mul hgap hsum (mul_nonneg (by norm_num : (0 : ℝ) ≤ 2) hk.1)
    (le_trans (by positivity : 0 ≤ (16 / 25) * w) hgap)
  have hdiff := mul_le_mul_of_nonneg_left hfac hw
  have hsqgap : (32 / 25) * w ^ 2 * k ≤ (1 - q * (1 - k)) ^ 2 - (b * k) ^ 2 := by
    calc
      _ ≤ w * ((1 - k * q * (3 - q)) * (w + (q + b) * k)) := by
        convert hdiff using 1; ring
      _ = _ := by dsimp [w, b]; ring
  obtain ⟨hr0, hr1⟩ := radial_coeff hq
  have hcoef0 : 0 ≤ 4 * (q * (2 - q)) * w := by positivity
  have hcoef : 4 * (q * (2 - q)) * w ≤ 4 * w := by
    simpa [mul_assoc] using mul_le_mul_of_nonneg_right
      (mul_le_mul_of_nonneg_left hr1 (by norm_num : (0 : ℝ) ≤ 4)) hw
  have hrad : |4 * (q * (2 - q)) * w * z| ≤ (8 / 5) * w * k := by
    rw [abs_mul, abs_of_nonneg hcoef0]
    calc
      _ ≤ (4 * w) * ((2 / 5) * k) :=
        mul_le_mul hcoef hz (abs_nonneg z) (by positivity)
      _ = _ := by ring
  have hrad2 := pow_le_pow_left₀ (abs_nonneg _) hrad 2
  rw [sq_abs] at hrad2
  have hsmall := mul_nonneg (mul_nonneg (sq_nonneg w) hk.1)
    (show 0 ≤ 1 - 2 * k by linarith)
  have hrad3 : ((8 / 5) * w * k) ^ 2 ≤ (32 / 25) * w ^ 2 * k := by nlinarith
  have hresult := (hrad2.trans (hrad3.trans hsqgap))
  dsimp [w, b] at hresult
  linarith only [hresult]


private theorem calibration_flat {q z x : ℝ} (hq : q ∈ Icc (0 : ℝ) 1) (hz : |z| ≤ 1 / 5) :
    (4 * q * (2 - q) * (1 - q) * z) ^ 2 +
      (q * (2 - q) ^ 2 * 0) ^ 2 ≤ (1 - q * Real.cos x) ^ 2 := by
  obtain ⟨hb0, hb1⟩ := radial_coeff hq
  have hw : 0 ≤ 1 - q := sub_nonneg.mpr hq.2
  have hrad : |4 * (q * (2 - q)) * (1 - q) * z| ≤ 1 - q := by
    rw [abs_mul, abs_of_nonneg (by positivity)]
    calc
      _ ≤ 4 * 1 * (1 - q) * (1 / 5) := by gcongr
      _ ≤ _ := by linarith
  have hcost : 1 - q ≤ 1 - q * Real.cos x := by
    linarith [mul_le_mul_of_nonneg_left (Real.cos_le_one x) hq.1]
  have hsq := pow_le_pow_left₀ (abs_nonneg _) (hrad.trans hcost) 2
  rw [sq_abs] at hsq
  simpa only [← mul_assoc, mul_zero, zero_pow (by decide : (2 : ℕ) ≠ 0), add_zero] using hsq

private theorem calibration_outer {q z d x : ℝ} (hq : q ∈ Icc (0 : ℝ) 1)
    (hz : |z| ≤ 1 / 5) (hd : |d| ≤ 1 / 6) (hx : Real.cos x ≤ 0) :
    (4 * q * (2 - q) * (1 - q) * z) ^ 2 +
      (q * (2 - q) ^ 2 * d) ^ 2 ≤ (1 - q * Real.cos x) ^ 2 := by
  obtain ⟨hb0, hb1⟩ := radial_coeff hq
  have hw : 0 ≤ 1 - q := sub_nonneg.mpr hq.2
  have hw' : 1 - q ≤ 1 := by linarith [hq.1]
  have hd0 : 0 ≤ 2 - q := by linarith [hq.2]
  have hd' : 2 - q ≤ 2 := by linarith [hq.1]
  have hrad : |4 * (q * (2 - q)) * (1 - q) * z| ≤ 4 / 5 := by
    rw [abs_mul, abs_of_nonneg (by positivity)]
    calc
      _ ≤ (4 : ℝ) * 1 * 1 * (1 / 5) := by gcongr
      _ = _ := by ring
  have hang : |q * (2 - q) * (2 - q) * d| ≤ 1 / 3 := by
    rw [abs_mul, abs_of_nonneg (by positivity)]
    calc
      _ ≤ (1 : ℝ) * 2 * (1 / 6) := by gcongr
      _ = _ := by ring
  have hrad2 := pow_le_pow_left₀ (abs_nonneg _) hrad 2
  have hang2 := pow_le_pow_left₀ (abs_nonneg _) hang 2
  rw [sq_abs] at hrad2 hang2
  have hcost : 1 ≤ 1 - q * Real.cos x := by
    linarith [mul_nonpos_of_nonneg_of_nonpos hq.1 hx]
  have hcost2 := pow_le_pow_left₀ (by norm_num : (0 : ℝ) ≤ 1) hcost 2
  nlinarith only [hrad2, hang2, hcost2]

private theorem Kbase_middle {ap am x : ℝ} (hp : ap ≤ π / 2) (hm : am ≤ π / 2)
    (hx : x ∈ Icc (-am) ap) : Kbase ap am x = K x := by
  have hhi : x - π / 2 ≤ 0 := by linarith [hx.2]
  have hlo : -x - π / 2 ≤ 0 := by linarith [hx.1]
  simp [Kbase, min_eq_left hx.2, max_eq_right hx.1, max_eq_left hhi, max_eq_left hlo]

private theorem Kbase_flat_right {ap am x : ℝ} (hp : 0 ≤ ap) (hm : 0 ≤ am)
    (hx : x ∈ Icc ap (π / 2)) : Kbase ap am x = K ap := by
  have hhi : x - π / 2 ≤ 0 := by linarith [hx.2]
  have hlo : -x - π / 2 ≤ 0 := by linarith [hx.1, Real.pi_pos]
  have ham : -am ≤ ap := by linarith
  simp [Kbase, min_eq_right hx.1, max_eq_right ham, max_eq_left hhi, max_eq_left hlo]

private theorem Kbase_flat_left {ap am x : ℝ} (hp : 0 ≤ ap) (hm : 0 ≤ am)
    (hx : x ∈ Icc (-(π / 2)) (-am)) : Kbase ap am x = -K am := by
  have hhi : x - π / 2 ≤ 0 := by linarith [hx.2, Real.pi_pos]
  have hlo : -x - π / 2 ≤ 0 := by linarith [hx.1]
  have hap : x ≤ ap := by linarith [hx.2]
  simp [Kbase, min_eq_left hap, max_eq_left hx.2, max_eq_left hhi, max_eq_left hlo, K_neg]

private theorem Kbase_outer_right {ap am x : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : 0 ≤ am)
    (hx : π / 2 ≤ x) : Kbase ap am x = K ap - outerSlope ap am * (x - π / 2) := by
  have hhi : 0 ≤ x - π / 2 := sub_nonneg.mpr hx
  have hlo : -x - π / 2 ≤ 0 := by linarith [Real.pi_pos]
  have ham : -am ≤ ap := by linarith [hp.1]
  simp [Kbase, min_eq_right (hp.2.trans hx), max_eq_right ham, max_eq_right hhi, max_eq_left hlo]

private theorem Kbase_outer_left {ap am x : ℝ} (hp : 0 ≤ ap) (hm : am ∈ Icc 0 (π / 2))
    (hx : x ≤ -(π / 2)) : Kbase ap am x = -K am - outerSlope ap am * (x + π / 2) := by
  have hhi : x - π / 2 ≤ 0 := by linarith [Real.pi_pos]
  have hlo : 0 ≤ -x - π / 2 := by linarith
  have hap : x ≤ ap := by linarith [Real.pi_pos]
  have ham : x ≤ -am := by linarith [hm.2]
  simp only [Kbase, min_eq_left hap, max_eq_left ham, max_eq_right hlo, max_eq_left hhi, K_neg]
  ring

private theorem Kbase_wrap {ap am : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2)) :
    Kbase ap am π = Kbase ap am (-π) := by
  rw [Kbase_outer_right hp hm.1 (by linarith [Real.pi_pos]),
    Kbase_outer_left hp.1 hm (by linarith [Real.pi_pos])]
  unfold outerSlope
  field_simp [Real.pi_ne_zero]
  ring

private theorem Kt_eq_base {ap am x : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hx : x ∈ Icc (-π) π) : Kt ap am x = Kbase ap am x := by
  rcases hx.2.lt_or_eq with hlt | rfl
  · rw [Kt, (toIcoMod_eq_self two_pi_pos).mpr ⟨hx.1, by linarith⟩]
  · have hh := toIcoMod_apply_right two_pi_pos (-π)
    rw [show -π + 2 * π = π by ring] at hh
    rw [Kt, hh, Kbase_wrap hp hm]

private theorem Kt_periodic (ap am : ℝ) : Function.Periodic (Kt ap am) (2 * π) :=
  fun x => congrArg (Kbase ap am) (toIcoMod_add_right two_pi_pos (-π) x)

private theorem Kt_add_turns (ap am x : ℝ) (m : ℤ) :
    Kt ap am (x + 2 * π * m) = Kt ap am x := by
  simpa [zsmul_eq_mul, mul_comm] using (Kt_periodic ap am).zsmul m x

private theorem Kt_middle {ap am x : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hx : x ∈ Icc (-am) ap) : Kt ap am x = K x := by
  rw [Kt_eq_base hp hm ⟨by linarith [hx.1, hm.2, Real.pi_pos],
    by linarith [hx.2, hp.2, Real.pi_pos]⟩, Kbase_middle hp.2 hm.2 hx]

private theorem Kbase_middle_data {ap am x : ℝ}
    (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am)
    (hx : x ∈ Icc (-am) ap) :
    |K x| ≤ 1 / 5 ∧ ∀ q ∈ Icc (0 : ℝ) 1,
      (4 * q * (2 - q) * (1 - q) * K x) ^ 2 +
        (q * (2 - q) ^ 2 * (1 - Real.cos x)) ^ 2 ≤ (1 - q * Real.cos x) ^ 2 := by
  have hlt : |x| ≤ max ap am := by
    apply abs_le.mpr
    exact ⟨by linarith [hx.1, le_max_right ap am], hx.2.trans (le_max_left _ _)⟩
  have hpi : max ap am ≤ π / 3 :=
    max_le (knee_lt_pi_div_three hp hcp).le (knee_lt_pi_div_three hm hcm).le
  have hcos : 51 / 100 ≤ Real.cos (max ap am) := by
    rcases le_total ap am with hh | hh
    · simpa only [max_eq_right hh] using hcm
    · simpa only [max_eq_left hh] using hcp
  have hc := (hcos.trans (Real.cos_le_cos_of_nonneg_of_le_pi (abs_nonneg x)
    (by linarith [Real.pi_pos]) hlt))
  rw [Real.cos_abs] at hc
  have hk := K_le_cos_cost (hlt.trans hpi)
  refine ⟨by linarith, fun q hq => ?_⟩
  have hc' : 1 - Real.cos x ∈ Icc (0 : ℝ) (49 / 100) :=
    ⟨sub_nonneg.mpr (Real.cos_le_one x), by linarith⟩
  simpa only [sub_sub_cancel] using calibration_middle_algebra hq hc' hk

private theorem outer_bounds {ap am y : ℝ} (hp : 0 ≤ K ap ∧ K ap ≤ 1 / 5)
    (hm : 0 ≤ K am ∧ K am ≤ 1 / 5) (hy : y ∈ Icc 0 (π / 2)) :
    0 ≤ outerSlope ap am ∧ outerSlope ap am ≤ 1 / 6 ∧
      0 ≤ outerSlope ap am * y ∧ outerSlope ap am * y ≤ (K ap + K am) / 2 := by
  have hs : 0 ≤ outerSlope ap am := div_nonneg (add_nonneg hp.1 hm.1) Real.pi_pos.le
  refine ⟨hs, ?_, mul_nonneg hs hy.1, ?_⟩
  · unfold outerSlope
    exact (div_le_iff₀ Real.pi_pos).2 (by linarith [Real.pi_gt_three, hp.2, hm.2])
  · calc
      _ ≤ outerSlope ap am * (π / 2) := mul_le_mul_of_nonneg_left hy.2 hs
      _ = _ := by unfold outerSlope; field_simp [Real.pi_ne_zero]

-- A smooth formula on a closed piece supplies its slope even at a join.
private def CalibratedPiece (ap am a b : ℝ) (F D : ℝ → ℝ) : Prop :=
  ∀ x ∈ Icc a b, Kbase ap am x = F x ∧ HasDerivAt F (D x) x ∧ |F x| ≤ 1 / 5 ∧
    ∀ q ∈ Icc (0 : ℝ) 1,
      (4 * q * (2 - q) * (1 - q) * F x) ^ 2 + (q * (2 - q) ^ 2 * D x) ^ 2 ≤
        (1 - q * Real.cos x) ^ 2

private theorem calibrated_pieces {ap am : ℝ}
    (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am) :
    CalibratedPiece ap am (-π) (-(π / 2)) (fun x => -K am - outerSlope ap am * (x + π / 2))
      (fun _ => -outerSlope ap am) ∧
    CalibratedPiece ap am (-(π / 2)) (-am) (fun _ => -K am) (fun _ => 0) ∧
    CalibratedPiece ap am (-am) ap K (fun x => 1 - Real.cos x) ∧
    CalibratedPiece ap am ap (π / 2) (fun _ => K ap) (fun _ => 0) ∧
    CalibratedPiece ap am (π / 2) π (fun x => K ap - outerSlope ap am * (x - π / 2))
      (fun _ => -outerSlope ap am) := by
  have hkp := K_knee_bounds hp hcp
  have hkm := K_knee_bounds hm hcm
  have hpa : |K ap| ≤ 1 / 5 := by simpa only [abs_of_nonneg hkp.1] using hkp.2
  have hma : |-K am| ≤ 1 / 5 := by simpa only [abs_neg, abs_of_nonneg hkm.1] using hkm.2
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro x hx
    have hh := outer_bounds hkp hkm
      (y := -x - π / 2) ⟨by linarith [hx.2], by linarith [hx.1]⟩
    have hz : |-K am - outerSlope ap am * (x + π / 2)| ≤ 1 / 5 :=
      abs_le.mpr ⟨by linarith [hh.2.2.1, hkm.2], by linarith [hh.2.2.2, hkp.2, hkm.1]⟩
    refine ⟨Kbase_outer_left hp.1 hm hx.2, ?_, hz, fun q hq => ?_⟩
    · simpa [Pi.sub_def] using (hasDerivAt_const x (-K am)).sub
        (((hasDerivAt_id x).add_const (π / 2)).const_mul (outerSlope ap am))
    · have hcos := Real.cos_nonpos_of_pi_div_two_le_of_le
        (show π / 2 ≤ -x by linarith [hx.2]) (show -x ≤ π + π / 2 by linarith [hx.1, Real.pi_pos])
      rw [Real.cos_neg] at hcos
      exact calibration_outer hq hz (by simpa only [abs_neg, abs_of_nonneg hh.1] using hh.2.1) hcos
  · exact fun x hx => ⟨Kbase_flat_left hp.1 hm.1 hx, hasDerivAt_const x _, hma,
      fun _ hq => calibration_flat hq hma⟩
  · intro x hx
    exact ⟨Kbase_middle hp.2 hm.2 hx, K_deriv x, Kbase_middle_data hp hm hcp hcm hx⟩
  · exact fun x hx => ⟨Kbase_flat_right hp.1 hm.1 hx, hasDerivAt_const x _, hpa,
      fun _ hq => calibration_flat hq hpa⟩
  · intro x hx
    have hh := outer_bounds hkp hkm
      (y := x - π / 2) ⟨by linarith [hx.1], by linarith [hx.2]⟩
    have hz : |K ap - outerSlope ap am * (x - π / 2)| ≤ 1 / 5 :=
      abs_le.mpr ⟨by linarith [hh.2.2.2, hkm.2, hkp.1], by linarith [hh.2.2.1, hkp.2]⟩
    refine ⟨Kbase_outer_right hp hm.1 hx.1, ?_, hz, fun q hq => ?_⟩
    · simpa [Pi.sub_def] using (hasDerivAt_const x (K ap)).sub
        (((hasDerivAt_id x).sub_const (π / 2)).const_mul (outerSlope ap am))
    · exact calibration_outer hq hz (by simpa only [abs_neg, abs_of_nonneg hh.1] using hh.2.1)
        (Real.cos_nonpos_of_pi_div_two_le_of_le hx.1 (by linarith [hx.2, Real.pi_pos]))


private theorem Kt_side {ap am : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am) (x : ℝ) (right : Bool) :
    ∃ d, HasDerivWithinAt (Kt ap am) d (if right then Ici x else Iic x) x ∧
      |Kt ap am x| ≤ 1 / 5 ∧ ∀ q ∈ Icc (0 : ℝ) 1,
        (4 * q * (2 - q) * (1 - q) * Kt ap am x) ^ 2 + (q * (2 - q) ^ 2 * d) ^ 2 ≤
          (1 - q * Real.cos x) ^ 2 := by
  obtain ⟨hl, hlf, hmid, hrf, hr⟩ := calibrated_pieces hp hm hcp hcm
  have hreps : ∃ (y : ℝ) (m : ℤ), x = y + 2 * π * m ∧
      (if right then y ∈ Ico (-π) π else y ∈ Ioc (-π) π) := by
    let y := toIcoMod two_pi_pos (-π) x
    have hy : y ∈ Ico (-π) π := by
      convert toIcoMod_mem_Ico two_pi_pos (-π) x using 1
      ring_nf
    obtain ⟨m, hm⟩ := ((toIcoMod_eq_iff two_pi_pos).mp (show toIcoMod two_pi_pos (-π) x = y from rfl)).2
    rw [zsmul_eq_mul, mul_comm (m : ℝ)] at hm
    cases right
    · rcases hy.1.lt_or_eq with hlt | he
      · exact ⟨y, m, hm, hlt, hy.2.le⟩
      · refine ⟨π, m - 1, ?_, by linarith [Real.pi_pos], le_rfl⟩
        rw [hm, ← he, Int.cast_sub, Int.cast_one]
        ring
    · exact ⟨y, m, hm, hy⟩
  obtain ⟨y, m, hxy, hy⟩ := hreps
  have huse {a b : ℝ} {F D : ℝ → ℝ} (hab : Icc a b ⊆ Icc (-π) π)
      (hF : CalibratedPiece ap am a b F D) (hy0 : y ∈ Icc a b)
      (hy1 : if right then y < b else a < y) :
      ∃ d, HasDerivWithinAt (Kt ap am) d (if right then Ici x else Iic x) x ∧
        |Kt ap am x| ≤ 1 / 5 ∧ ∀ q ∈ Icc (0 : ℝ) 1,
          (4 * q * (2 - q) * (1 - q) * Kt ap am x) ^ 2 + (q * (2 - q) ^ 2 * d) ^ 2 ≤
            (1 - q * Real.cos x) ^ 2 := by
    let shift : ℝ := 2 * π * m
    have hshift : x - shift = y := by dsimp [shift]; linarith
    have hxeq : ∀ t ∈ Icc (a + shift) (b + shift), Kt ap am t = F (t - shift) := by
      intro t ht
      have ht' : t - shift ∈ Icc a b := ⟨by linarith [ht.1], by linarith [ht.2]⟩
      calc
        _ = Kt ap am (t - shift) := by
          simpa only [shift, sub_add_cancel] using Kt_add_turns ap am (t - shift) m
        _ = Kbase ap am (t - shift) := Kt_eq_base hp hm (hab ht')
        _ = _ := (hF _ ht').1
    have hxs : x ∈ Icc (a + shift) (b + shift) :=
      ⟨by linarith [hy0.1], by linarith [hy0.2]⟩
    have hxe : Kt ap am x = F y := by rw [hxeq x hxs, hshift]
    have hxs' : Icc (a + shift) (b + shift) ∈ 𝓝[if right then Ici x else Iic x] x := by
      cases right
      · exact Icc_mem_nhdsLE_of_mem ⟨by linarith [show a < y from hy1], hxs.2⟩
      · exact Icc_mem_nhdsGE_of_mem ⟨hxs.1, by linarith [show y < b from hy1]⟩
    obtain ⟨_, hd, hval, hbound⟩ := hF y hy0
    have hd' : HasDerivAt (fun t => F (t - shift)) (D y) x := by
      have hd'' : HasDerivAt F (D y) (x - shift) := hshift.symm ▸ hd
      simpa only [Function.comp_def, id_eq, mul_one] using hd''.comp x ((hasDerivAt_id x).sub_const shift)
    have hcos : Real.cos x = Real.cos y := by
      rw [hxy, mul_comm (2 * π), Real.cos_add_int_mul_two_pi]
    refine ⟨D y, hd'.hasDerivWithinAt.congr_of_eventuallyEq (mem_of_superset hxs' hxeq)
      (by rw [hshift, hxe]), ?_, ?_⟩
    · rwa [hxe]
    · simpa only [hxe, hcos] using hbound
  have hbounds (a b : ℝ) (ha : -π ≤ a) (hb : b ≤ π) : Icc a b ⊆ Icc (-π) π :=
    fun _ ht => ⟨ha.trans ht.1, ht.2.trans hb⟩
  cases right
  · have hy' : y ∈ Ioc (-π) π := hy
    by_cases h1 : y ≤ -(π / 2)
    · exact huse (hbounds _ _ le_rfl (by linarith [Real.pi_pos])) hl ⟨hy'.1.le, h1⟩ hy'.1
    by_cases h2 : y ≤ -am
    · exact huse (hbounds _ _ (by linarith [Real.pi_pos]) (by linarith [hm.1, Real.pi_pos]))
        hlf ⟨(lt_of_not_ge h1).le, h2⟩ (lt_of_not_ge h1)
    by_cases h3 : y ≤ ap
    · exact huse (hbounds _ _ (by linarith [hm.2, Real.pi_pos]) (by linarith [hp.2, Real.pi_pos]))
        hmid ⟨(lt_of_not_ge h2).le, h3⟩ (lt_of_not_ge h2)
    by_cases h4 : y ≤ π / 2
    · exact huse (hbounds _ _ (by linarith [hp.1, Real.pi_pos]) (by linarith [Real.pi_pos]))
        hrf ⟨(lt_of_not_ge h3).le, h4⟩ (lt_of_not_ge h3)
    · exact huse (hbounds _ _ (by linarith [Real.pi_pos]) le_rfl)
        hr ⟨(lt_of_not_ge h4).le, hy'.2⟩ (lt_of_not_ge h4)
  · have hy' : y ∈ Ico (-π) π := hy
    by_cases h1 : y < -(π / 2)
    · exact huse (hbounds _ _ le_rfl (by linarith [Real.pi_pos])) hl ⟨hy'.1, h1.le⟩ h1
    by_cases h2 : y < -am
    · exact huse (hbounds _ _ (by linarith [Real.pi_pos]) (by linarith [hm.1, Real.pi_pos]))
        hlf ⟨le_of_not_gt h1, h2.le⟩ h2
    by_cases h3 : y < ap
    · exact huse (hbounds _ _ (by linarith [hm.2, Real.pi_pos]) (by linarith [hp.2, Real.pi_pos]))
        hmid ⟨le_of_not_gt h2, h3.le⟩ h3
    by_cases h4 : y < π / 2
    · exact huse (hbounds _ _ (by linarith [hp.1, Real.pi_pos]) (by linarith [Real.pi_pos]))
        hrf ⟨le_of_not_gt h3, h4.le⟩ h4
    · exact huse (hbounds _ _ (by linarith [Real.pi_pos]) le_rfl)
        hr ⟨le_of_not_gt h4, hy'.2.le⟩ hy'.2

/-- The polar calibration and the radial estimate for either one-sided slope. -/
theorem calibration_inequality {ap am q x d : ℝ}
    (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am)
    (hq : q ∈ Icc (0 : ℝ) 1)
    (hd : HasDerivWithinAt (Kt ap am) d (Ioi x) x ∨
      HasDerivWithinAt (Kt ap am) d (Iio x) x) :
    (4 * q * (2 - q) * (1 - q) * Kt ap am x) ^ 2 + (q * (2 - q) ^ 2 * d) ^ 2 ≤
      (1 - q * Real.cos x) ^ 2 ∧ 4 * q * (2 - q) * |Kt ap am x| ≤ 1 := by
  obtain ⟨dr, hdr, habs, hr⟩ := Kt_side hp hm hcp hcm x true
  obtain ⟨dl, hdl, _, hl⟩ := Kt_side hp hm hcp hcm x false
  refine ⟨?_, ?_⟩
  · rcases hd with hd | hd
    · have he := (hd.derivWithin (uniqueDiffWithinAt_Ioi x)).symm.trans
        ((hdr.mono Ioi_subset_Ici_self).derivWithin (uniqueDiffWithinAt_Ioi x))
      rw [he]
      exact hr q hq
    · have he := (hd.derivWithin (uniqueDiffWithinAt_Iio x)).symm.trans
        ((hdl.mono Iio_subset_Iic_self).derivWithin (uniqueDiffWithinAt_Iio x))
      rw [he]
      exact hl q hq
  · have hb := radial_coeff hq
    calc
      _ = 4 * (q * (2 - q)) * |Kt ap am x| := by ring
      _ ≤ 4 * 1 * (1 / 5) := by gcongr; exact hb.2
      _ ≤ _ := by norm_num


private theorem Kt_continuous {ap am : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am) :
    Continuous (Kt ap am) := by
  apply continuous_iff_continuousAt.mpr
  intro x
  obtain ⟨_, hr, _⟩ := Kt_side hp hm hcp hcm x true
  obtain ⟨_, hl, _⟩ := Kt_side hp hm hcp hcm x false
  rw [← continuousWithinAt_univ, ← Iic_union_Ici, continuousWithinAt_union]
  exact ⟨hl.continuousWithinAt, hr.continuousWithinAt⟩

private theorem Kt_comp_deriv {ap am : ℝ} (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am)
    {φ : ℝ → ℝ} {t v : ℝ} (hv : HasDerivWithinAt φ v (Ioi t) t) :
    ∃ d, HasDerivWithinAt (fun s => Kt ap am (φ s)) (d * v) (Ioi t) t ∧
      (HasDerivWithinAt (Kt ap am) d (Ioi (φ t)) (φ t) ∨
        HasDerivWithinAt (Kt ap am) d (Iio (φ t)) (φ t)) := by
  obtain ⟨dr, hdr, _⟩ := Kt_side hp hm hcp hcm (φ t) true
  obtain ⟨dl, hdl, _⟩ := Kt_side hp hm hcp hcm (φ t) false
  have hr {d : ℝ} {s : Set ℝ} (hd : HasDerivWithinAt (Kt ap am) d s (φ t)) :
      HasDerivWithinAt (fun z => Kt ap am (φ z)) (d * v) (Ioi t ∩ φ ⁻¹' s) t :=
    hd.comp t (hv.mono inter_subset_left) inter_subset_right
  have hlim := (hasDerivWithinAt_iff_tendsto_slope' (show t ∉ Ioi t by simp)).mp hv
  rcases lt_trichotomy 0 v with hpos | hzero | hneg
  · refine ⟨dr, (hr hdr).mono_of_mem_nhdsWithin ?_, Or.inl (hdr.mono Ioi_subset_Ici_self)⟩
    filter_upwards [self_mem_nhdsWithin, hlim.eventually (Ioi_mem_nhds hpos)] with z hz hs
    have hz' : 0 < z - t := sub_pos.mpr hz
    have hs' : 0 < (φ z - φ t) / (z - t) := by simpa only [slope_def_field] using hs
    exact ⟨hz, (sub_pos.mp ((div_pos_iff_of_pos_right hz').mp hs')).le⟩
  · refine ⟨dr, ?_, Or.inl (hdr.mono Ioi_subset_Ici_self)⟩
    rw [← hzero, mul_zero]
    have hright : HasDerivWithinAt (fun z => Kt ap am (φ z)) 0
        (Ioi t ∩ φ ⁻¹' Ici (φ t)) t := by simpa only [← hzero, mul_zero, ite_true] using hr (show HasDerivWithinAt (Kt ap am) dr (Ici (φ t)) (φ t) from hdr)
    have hleft : HasDerivWithinAt (fun z => Kt ap am (φ z)) 0
        (Ioi t ∩ φ ⁻¹' Iic (φ t)) t := by simpa only [← hzero, mul_zero] using hr (show HasDerivWithinAt (Kt ap am) dl (Iic (φ t)) (φ t) from hdl)
    convert hleft.union hright using 1
    rw [← inter_union_distrib_left, ← preimage_union, Iic_union_Ici, preimage_univ, inter_univ]
  · refine ⟨dl, (hr hdl).mono_of_mem_nhdsWithin ?_, Or.inr (hdl.mono Iio_subset_Iic_self)⟩
    filter_upwards [self_mem_nhdsWithin, hlim.eventually (Iio_mem_nhds hneg)] with z hz hs
    have hz' : 0 < z - t := sub_pos.mpr hz
    have hs' : (φ z - φ t) / (z - t) < 0 := by simpa only [slope_def_field] using hs
    exact ⟨hz, (sub_neg.mp (by have hh := (div_lt_iff₀ hz').mp hs'; simpa only [zero_mul] using hh)).le⟩

-- A continuous weight bounds an increment when it bounds the right derivative in the interior.
private theorem increment_le_integral {a b : ℝ} {F f : ℝ → ℝ} (hab : a ≤ b)
    (hF : ContinuousOn F (Icc a b)) (hf : ContinuousOn f (Icc a b))
    (hderiv : ∀ t ∈ Ioo a b, ∃ d, HasDerivWithinAt F d (Ioi t) t ∧ d ≤ f t) :
    F b - F a ≤ ∫ t in a..b, f t := by
  rcases hab.lt_or_eq with hab' | rfl
  swap
  · simp
  let g (t : ℝ) := f (projIcc a b hab t)
  have hg : Continuous g := (continuousOn_iff_continuous_domRestrict.mp hf).comp continuous_projIcc
  have heq : EqOn g f (Icc a b) := fun t ht => by simp [g, projIcc_of_mem hab ht]
  rw [← integral_congr (fun t ht => heq (by simpa only [uIcc_of_le hab] using ht))]
  let B (t : ℝ) := ∫ z in a..t, g z
  have hB (t : ℝ) : HasDerivAt B (g t) t :=
    integral_hasDerivAt_right (hg.intervalIntegrable a t)
      hg.stronglyMeasurable.stronglyMeasurableAtFilter hg.continuousAt
  have hBc : Continuous B := continuous_iff_continuousAt.mpr fun t => (hB t).continuousAt
  have hmono : ∀ x ∈ Ioo a b, F b - B b ≤ F x - B x := by
    intro x hx
    let Bx (t : ℝ) := B t + (F x - B x)
    have hBx (t : ℝ) : HasDerivAt Bx (g t) t := (hB t).add_const _
    have hBx' : Continuous Bx := hBc.add continuous_const
    have hFx := hF.mono (show Icc x b ⊆ Icc a b from fun _ ht => ⟨hx.1.le.trans ht.1, ht.2⟩)
    have hle := image_le_of_liminf_slope_right_le_deriv_boundary hFx
      (show F x ≤ Bx x by dsimp [Bx]; linarith) hBx'.continuousOn
      (fun t _ => (hBx t).hasDerivWithinAt) (fun t ht z hz => by
        have ht' : t ∈ Ioo a b := ⟨lt_of_lt_of_le hx.1 ht.1, ht.2⟩
        obtain ⟨d, hd, hdle⟩ := hderiv t ht'
        rw [heq ⟨ht'.1.le, ht'.2.le⟩] at hz
        exact ((hasDerivWithinAt_iff_tendsto_slope' (show t ∉ Ioi t by simp)).mp hd
          |>.eventually (Iio_mem_nhds (hdle.trans_lt hz))).frequently)
      (x := b) ⟨hx.2.le, le_rfl⟩
    dsimp [Bx] at hle
    linarith
  have ha : a ∈ closure (Ioo a b) := by rw [closure_Ioo hab'.ne]; exact ⟨le_rfl, hab⟩
  have hcont := (hF.sub hBc.continuousOn).continuousWithinAt
    (show a ∈ Icc a b from ⟨le_rfl, hab⟩)
  have hlim := continuousWithinAt_const.closure_le ha
    (hcont.mono Ioo_subset_Icc_self) hmono
  have hBa : B a = 0 := intervalIntegral.integral_same
  change F b - F a ≤ B b
  change F b - B b ≤ F a - B a at hlim
  linarith only [hBa, hlim]

private theorem h_deriv (q : ℝ) : HasDerivAt h (4 * q * (2 - q) * (1 - q)) q := by
  unfold h
  convert ((hasDerivAt_id q).pow 2).mul
    (((hasDerivAt_const q (2 : ℝ)).fun_sub (hasDerivAt_id q)).pow 2) using 1
  · rfl
  · simp only [Pi.pow_apply, id_eq, Nat.reduceSub, pow_one]
    ring

private theorem polar_bound {a b x y c A : ℝ} (hc : 0 ≤ c) (hA : 0 ≤ A)
    (hab : a ^ 2 + b ^ 2 ≤ c ^ 2) (hxy : x ^ 2 + y ^ 2 ≤ A ^ 2) :
    |a * x + b * y| ≤ c * A := by
  refine abs_le_of_sq_le_sq ?_ (mul_nonneg hc hA)
  calc
    _ ≤ (a ^ 2 + b ^ 2) * (x ^ 2 + y ^ 2) := by nlinarith only [sq_nonneg (a * y - b * x)]
    _ ≤ c ^ 2 * A ^ 2 := mul_le_mul hab hxy (by positivity) (sq_nonneg _)
    _ = _ := by ring

/-- The polar calibration controls the right derivative in velocity space.
When the angular component of acceleration vanishes the radial bound is stronger. -/
theorem calibration_hasDerivWithinAt {V A ap am t : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A)
    (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am)
    (hdu : HasDerivWithinAt u (u' t) (Ioi t) t)
    (hdφ : HasDerivWithinAt φ (φ' t) (Ioi t) t)
    (huV : 0 ≤ u t ∧ u t ≤ V) (ha : u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2) :
    ∃ d, HasDerivWithinAt (fun z => V ^ 2 / A * (h (u z / V) * Kt ap am (φ z))) d (Ioi t) t ∧
      |d| ≤ V - u t * Real.cos (φ t) ∧ (u t * φ' t = 0 → |d| ≤ V - u t) := by
  obtain ⟨d, hd, hd'⟩ := Kt_comp_deriv hp hm hcp hcm hdφ
  let q := u t / V
  have hq : q ∈ Icc (0 : ℝ) 1 :=
    ⟨div_nonneg huV.1 hV.le, (div_le_one hV).2 huV.2⟩
  let x := 4 * q * (2 - q) * (1 - q) * Kt ap am (φ t)
  let y := q * (2 - q) ^ 2 * d
  let c := 1 - q * Real.cos (φ t)
  have hc : 0 ≤ c := by
    dsimp [c]
    linarith [(mul_le_mul_of_nonneg_left (Real.cos_le_one (φ t)) hq.1).trans
      (show q * 1 ≤ 1 by simpa only [mul_one] using hq.2)]
  have hsq : x ^ 2 + y ^ 2 ≤ c ^ 2 := (calibration_inequality hp hm hcp hcm hq hd').1
  have hdot := polar_bound hc hA.le hsq ha
  have hdot' := mul_le_mul_of_nonneg_left hdot
    (show 0 ≤ V / A by positivity)
  have hder := ((((h_deriv q).comp_hasDerivWithinAt t (hdu.div_const V)).mul hd).const_mul
    (V ^ 2 / A))
  have heq : V ^ 2 / A *
      ((4 * q * (2 - q) * (1 - q) * (u' t / V)) * Kt ap am (φ t) +
        h q * (d * φ' t)) = V / A * (x * u' t + y * (u t * φ' t)) := by
    dsimp [h, q, x, y]
    field_simp [hV.ne']
  have hcost : V / A * (c * A) = V - u t * Real.cos (φ t) := by
    dsimp [c, q]
    field_simp [hV.ne', hA.ne']
  refine ⟨_, hder, ?_, ?_⟩
  · change |V ^ 2 / A * (_ + h q * (d * φ' t))| ≤ _
    rw [heq, ← hcost, abs_mul, abs_of_nonneg (by positivity : 0 ≤ V / A)]
    exact hdot'
  · intro hn
    have hr := (calibration_inequality hp hm hcp hcm hq hd').2
    have hw : 0 ≤ 1 - q := sub_nonneg.mpr hq.2
    have hx : |x| ≤ 1 - q := by
      dsimp [x]
      rw [show 4 * q * (2 - q) * (1 - q) * Kt ap am (φ t) =
        (1 - q) * (4 * q * (2 - q)) * Kt ap am (φ t) by ring]
      rw [abs_mul, abs_mul, abs_of_nonneg hw, abs_of_nonneg (mul_nonneg (mul_nonneg (by norm_num) hq.1)
        (by linarith [hq.2]) : 0 ≤ 4 * q * (2 - q))]
      simpa only [mul_assoc, mul_one] using mul_le_mul_of_nonneg_left hr hw
    have hduA : |u' t| ≤ A := abs_le_of_sq_le_sq
      (by simpa only [hn, zero_pow (by decide : (2 : ℕ) ≠ 0), add_zero] using ha) hA.le
    have hrad := mul_le_mul hx hduA (abs_nonneg _) hw
    change |V ^ 2 / A * (_ + h q * (d * φ' t))| ≤ _
    rw [heq, hn, mul_zero, add_zero, abs_mul, abs_of_nonneg (by positivity : 0 ≤ V / A), abs_mul]
    calc
      _ ≤ V / A * ((1 - q) * A) := mul_le_mul_of_nonneg_left hrad (by positivity)
      _ = _ := by dsimp [q]; field_simp [hV.ne', hA.ne']

private theorem calibration_increment {V A ap am a b : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A) (hab : a ≤ b)
    (hp : ap ∈ Icc 0 (π / 2)) (hm : am ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos ap) (hcm : 51 / 100 ≤ Real.cos am)
    (hu : ContinuousOn u (Icc a b)) (hφ : ContinuousOn φ (Icc a b))
    (hdu : ∀ t ∈ Ioo a b, HasDerivWithinAt u (u' t) (Ioi t) t)
    (hdφ : ∀ t ∈ Ioo a b, HasDerivWithinAt φ (φ' t) (Ioi t) t)
    (huV : ∀ t ∈ Icc a b, 0 ≤ u t ∧ u t ≤ V)
    (ha : ∀ t ∈ Ioo a b, u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2) :
    V ^ 2 / A * (h (u b / V) * Kt ap am (φ b) - h (u a / V) * Kt ap am (φ a)) ≤
      ∫ t in a..b, (V - u t * Real.cos (φ t)) := by
  let F (t : ℝ) := V ^ 2 / A * (h (u t / V) * Kt ap am (φ t))
  have hF : ContinuousOn F (Icc a b) := by
    have hh : Continuous h := by unfold h; fun_prop
    exact ((hh.comp_continuousOn (hu.div_const _)).mul
      ((Kt_continuous hp hm hcp hcm).comp_continuousOn hφ)).const_mul _
  have hweight : ContinuousOn (fun t => V - u t * Real.cos (φ t)) (Icc a b) :=
    continuousOn_const.sub (hu.mul (Real.continuous_cos.comp_continuousOn hφ))
  have hinc := increment_le_integral hab hF hweight (fun t ht => by
    obtain ⟨d, hd, hb, _⟩ := calibration_hasDerivWithinAt hV hA hp hm hcp hcm (hdu t ht)
      (hdφ t ht) (huV t ⟨ht.1.le, ht.2.le⟩) (ha t ht)
    exact ⟨d, hd, (le_abs_self _).trans hb⟩)
  dsimp only [F] at hinc
  linarith only [hinc]


private theorem leg_braking {V A a b : ℝ} {u u' : ℝ → ℝ} (hA : 0 < A) (hab : a ≤ b)
    (hu : ContinuousOn u (Icc a b))
    (hdu : ∀ t ∈ Ioo a b, HasDerivWithinAt u (u' t) (Ioi t) t)
    (huV : ∀ t ∈ Icc a b, u t ≤ V) (ha : ∀ t ∈ Ioo a b, |u' t| ≤ A) :
    |(V - u b) ^ 2 / (2 * A) - (V - u a) ^ 2 / (2 * A)| ≤ ∫ t in a..b, (V - u t) := by
  let F (t : ℝ) := (V - u t) ^ 2 / (2 * A)
  let d (t : ℝ) := -(V - u t) * (u' t / A)
  have hc : ContinuousOn (fun t => V - u t) (Icc a b) := continuousOn_const.sub hu
  have hF : ContinuousOn F (Icc a b) := (hc.pow 2).div_const _
  have hd (t : ℝ) (ht : t ∈ Ioo a b) : HasDerivWithinAt F (d t) (Ioi t) t := by
    convert ((((hasDerivWithinAt_const t (Ioi t) V).fun_sub (hdu t ht)).pow 2).div_const (2 * A))
      using 1
    dsimp [d]
    ring
  have hbound (t : ℝ) (ht : t ∈ Ioo a b) : |d t| ≤ V - u t := by
    have hu' : 0 ≤ V - u t := sub_nonneg.mpr (huV t ⟨ht.1.le, ht.2.le⟩)
    have hd' : |u' t / A| ≤ 1 := by rw [abs_div, abs_of_pos hA, div_le_one hA]; exact ha t ht
    dsimp [d]
    rw [abs_mul, abs_neg, abs_of_nonneg hu']
    simpa only [mul_one] using mul_le_mul_of_nonneg_left hd' hu'
  apply abs_le.mpr
  have hpos := increment_le_integral hab hF hc
    (fun t ht => ⟨d t, hd t ht, (le_abs_self _).trans (hbound t ht)⟩)
  have hneg := increment_le_integral hab hF.neg hc
    (fun t ht => ⟨-d t, (hd t ht).neg, (neg_le_abs _).trans (hbound t ht)⟩)
  change -F b - -F a ≤ _ at hneg
  change -_ ≤ F b - F a ∧ F b - F a ≤ _
  exact ⟨by linarith only [hneg], hpos⟩

private theorem deficit_integral {V a b : ℝ} {f : ℝ → ℝ}
    (hab : a ≤ b) (hf : ContinuousOn f (Icc a b)) :
    (∫ t in a..b, V - f t) = V * (b - a) - ∫ t in a..b, f t := by
  have hfi : IntervalIntegrable f volume a b := hf.intervalIntegrable_of_Icc hab
  rw [integral_sub intervalIntegrable_const hfi, intervalIntegral.integral_const, smul_eq_mul, mul_comm (b - a)]

private theorem h_near_one {V A u K0 : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hu : u ∈ Icc 0 V) (hK : K0 ≤ 1 / 5) :
    V ^ 2 / A * ((1 - h (u / V)) * K0) ≤ (V - u) ^ 2 / (2 * A) := by
  let w := 1 - u / V
  have hw : w ∈ Icc (0 : ℝ) 1 :=
    ⟨sub_nonneg.mpr ((div_le_one hV).2 hu.2), by dsimp [w]; linarith [div_nonneg hu.1 hV.le]⟩
  have he : 1 - h (u / V) = w ^ 2 * (2 - w ^ 2) := by dsimp [h, w]; ring
  have hw2 := pow_le_pow_left₀ hw.1 hw.2 2
  have hp0 : 0 ≤ 1 - h (u / V) := by rw [he]; exact mul_nonneg (sq_nonneg _) (by linarith)
  have hp : (1 - h (u / V)) * (1 / 5) ≤ w ^ 2 / 2 := by
    rw [he]
    nlinarith only [sq_nonneg w, sq_nonneg (w ^ 2)]
  calc
    _ ≤ V ^ 2 / A * ((1 - h (u / V)) * (1 / 5)) :=
      mul_le_mul_of_nonneg_left (mul_le_mul_of_nonneg_left hK hp0) (by positivity)
    _ ≤ V ^ 2 / A * (w ^ 2 / 2) := mul_le_mul_of_nonneg_left hp (by positivity)
    _ = _ := by dsimp [w]; field_simp [hV.ne', hA.ne']

private theorem zone_interval_costs {V A θ r L1 L2 T a b : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hc : 51 / 100 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (hmot : AccMotion V A T u φ u' φ')
    (h0 : 0 ≤ a) (hab : a ≤ b) (hT : b ≤ T)
    (hφa : φ a = -(θ / 2)) (hφb : ∃ m : ℤ, φ b = θ / 2 + 2 * π * m)
    (hleft : (∫ t in (0)..a, u t) = L1 - r)
    (hright : (∫ t in b..T, u t) = L2 - r)
    (hchord : (∫ t in a..b, u t * Real.cos (φ t)) = 2 * r * Real.cos (θ / 2)) :
    (L1 - r) + (V - u a) ^ 2 / (2 * A) ≤ V * a ∧
    (L2 - r) + (V - u b) ^ 2 / (2 * A) ≤ V * (T - b) ∧
    2 * r * Real.cos (θ / 2) + V ^ 2 / A * ((h (u a / V) + h (u b / V)) * K (θ / 2)) ≤
      V * (b - a) := by
  obtain ⟨_, hu, hφ, hdu, hdφ, _, _, hspeed, hacc, hstart, hend⟩ := hmot
  have hsub {c d : ℝ} (hl : 0 ≤ c) (hr : d ≤ T) : Icc c d ⊆ Icc 0 T :=
    fun _ ht => ⟨hl.trans ht.1, ht.2.trans hr⟩
  have hsub' {c d : ℝ} (hl : 0 ≤ c) (hr : d ≤ T) : Ioo c d ⊆ Ioo 0 T :=
    fun _ ht => ⟨lt_of_le_of_lt hl ht.1, lt_of_lt_of_le ht.2 hr⟩
  have hleg {c d : ℝ} (hl : 0 ≤ c) (hr : d ≤ T) (hcd : c ≤ d) :
      |(V - u d) ^ 2 / (2 * A) - (V - u c) ^ 2 / (2 * A)| ≤
        V * (d - c) - ∫ t in c..d, u t := by
    rw [← deficit_integral hcd (hu.mono (hsub hl hr))]
    refine leg_braking hA hcd (hu.mono (hsub hl hr)) (fun t ht => hdu t (hsub' hl hr ht))
      (fun t ht => (hspeed t (hsub hl hr ht)).2) (fun t ht => ?_)
    exact abs_le_of_sq_le_sq (by linarith [hacc t (hsub' hl hr ht), sq_nonneg (u t * φ' t)]) hA.le
  have hl := hleg le_rfl (hab.trans hT) h0
  have hr := hleg (h0.trans hab) le_rfl hT
  rw [hleft, hstart, sub_self, zero_pow (by decide : (2 : ℕ) ≠ 0), zero_div,
    sub_zero, abs_of_nonneg (by positivity), sub_zero] at hl
  rw [hright, hend, sub_self, zero_pow (by decide : (2 : ℕ) ≠ 0), zero_div,
    zero_sub, abs_neg, abs_of_nonneg (by positivity)] at hr
  refine ⟨by linarith only [hl], by linarith only [hr], ?_⟩
  have hθ' : θ / 2 ∈ Icc 0 (π / 2) := ⟨by linarith, by linarith⟩
  have hcut := hsub h0 hT
  have hcut' := hsub' h0 hT
  have hdz := calibration_increment hV hA hab hθ' hθ' hc hc (hu.mono hcut) (hφ.mono hcut)
    (fun t ht => hdu t (hcut' ht)) (fun t ht => hdφ t (hcut' ht))
    (fun t ht => hspeed t (hcut ht)) (fun t ht => hacc t (hcut' ht))
  obtain ⟨m, hm⟩ := hφb
  rw [deficit_integral (f := fun t => u t * Real.cos (φ t)) hab ((hu.mul (Real.continuous_cos.comp_continuousOn hφ)).mono hcut),
    hchord, hφa, hm, Kt_add_turns,
    Kt_middle hθ' hθ' ⟨le_rfl, by linarith⟩,
    Kt_middle hθ' hθ' ⟨by linarith, le_rfl⟩, K_neg] at hdz
  linarith only [show V ^ 2 / A * ((h (u a / V) + h (u b / V)) * K (θ / 2)) ≤
      V * (b - a) - 2 * r * Real.cos (θ / 2) by
    convert hdz using 1; ring]

/-- Every admissible zone motion takes at least the full-speed blend time. -/
theorem zone_lower_bound {V A θ r L1 L2 T : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hc : 51 / 100 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (_hr : 0 ≤ r)
    (hmot : AccMotion V A T u φ u' φ') (hz : Zone θ r L1 L2 T u φ) :
    zoneTime V A θ r L1 L2 ≤ T := by
  obtain ⟨a, b, h0, hab, hT, hφa, hl, hφb, hr, hchord, _⟩ := hz
  obtain ⟨m, hm⟩ := hφb
  obtain ⟨hb1, hb2, hb3⟩ := zone_interval_costs hθ hθπ hc hV hA hmot h0 hab hT
    (hφa a ⟨h0, le_rfl⟩) ⟨m, hm b ⟨le_rfl, hT⟩⟩ hl hr hchord
  have hθ' : θ / 2 ∈ Icc 0 (π / 2) := ⟨by linarith, by linarith⟩
  have hK := (K_knee_bounds hθ' hc).2
  obtain ⟨_, _, _, _, _, _, _, hspeed, _⟩ := hmot
  have hba := h_near_one hV hA (hspeed a ⟨h0, hab.trans hT⟩) hK
  have hbb := h_near_one hV hA (hspeed b ⟨h0.trans hab, hT⟩) hK
  have hh : L1 + L2 - 2 * r + 2 * r * Real.cos (θ / 2) + V ^ 2 / A * (2 * K (θ / 2)) ≤ V * T := by
    linarith only [hb1, hb2, hb3, hba, hbb]
  have hdiv := (div_le_iff₀ hV).2 (show _ ≤ T * V by simpa only [mul_comm T V] using hh)
  convert hdiv using 1
  unfold zoneTime K
  field_simp [hV.ne', hA.ne']


private noncomputable def ramp (a d t : ℝ) : ℝ := min (max 0 (t - a)) d

private noncomputable def rampRate (a d t : ℝ) : ℝ := if t ∈ Ico a (a + d) then 1 else 0

private theorem ramp_continuous (a d : ℝ) : Continuous (ramp a d) := by unfold ramp; fun_prop

private theorem ramp_bounds {a d t : ℝ} (hd : 0 ≤ d) : ramp a d t ∈ Icc 0 d :=
  ⟨le_min (le_max_left _ _) hd, min_le_right _ _⟩

private theorem ramp_before {a d t : ℝ} (hd : 0 ≤ d) (ht : t ≤ a) : ramp a d t = 0 := by
  simp [ramp, max_eq_left (sub_nonpos.mpr ht), min_eq_left hd]

private theorem ramp_during {a d t : ℝ} (ht : t ∈ Icc a (a + d)) : ramp a d t = t - a := by
  rw [ramp, max_eq_right (sub_nonneg.mpr ht.1), min_eq_left (by linarith [ht.2])]

private theorem ramp_after {a d t : ℝ} (_hd : 0 ≤ d) (ht : a + d ≤ t) : ramp a d t = d := by
  have hh : d ≤ t - a := by linarith
  exact min_eq_right (hh.trans (le_max_right _ _))

private theorem ramp_deriv {a d : ℝ} (hd : 0 ≤ d) (t : ℝ) :
    HasDerivWithinAt (ramp a d) (rampRate a d t) (Ioi t) t := by
  by_cases h1 : t < a
  · rw [rampRate, ite_eq_right (fun ht => (not_le_of_gt h1) ht.1)]
    refine (hasDerivAt_const t (0 : ℝ)).hasDerivWithinAt.congr_of_eventuallyEq
      ?_ (ramp_before hd h1.le)
    filter_upwards [(nhdsWithin_le_nhds (Iio_mem_nhds h1) :
      Iio a ∈ 𝓝[>] t)] with z hz using ramp_before hd hz.le
  · by_cases h2 : t < a + d
    · have h1' := le_of_not_gt h1
      rw [rampRate, ite_eq_left (show t ∈ Ico a (a + d) from ⟨h1', h2⟩)]
      refine ((hasDerivAt_id t).sub_const a).hasDerivWithinAt.congr_of_eventuallyEq
        ?_ (ramp_during ⟨h1', h2.le⟩)
      filter_upwards [self_mem_nhdsWithin, (nhdsWithin_le_nhds (Iio_mem_nhds h2) :
        Iio (a + d) ∈ 𝓝[>] t)] with z hz hz' using ramp_during ⟨h1'.trans hz.le, hz'.le⟩
    · have h2' := le_of_not_gt h2
      rw [rampRate, ite_eq_right (fun ht => h2 ht.2)]
      refine (hasDerivAt_const t d).hasDerivWithinAt.congr_of_eventuallyEq
        ?_ (ramp_after hd h2')
      filter_upwards [(self_mem_nhdsWithin : Ioi t ∈ 𝓝[>] t)] with z hz using ramp_after hd (h2'.trans hz.le)

private theorem rampRate_integrable (a d b e : ℝ) : IntervalIntegrable (rampRate a d) volume b e := by
  rw [intervalIntegrable_iff]
  have he : rampRate a d = (Ico a (a + d)).indicator (fun _ => (1 : ℝ)) := by
    funext t
    simp only [rampRate, indicator_apply]
  rw [he]
  have hconst : IntervalIntegrable (fun _ => (1 : ℝ)) volume b e := intervalIntegrable_const
  exact (intervalIntegrable_iff.mp hconst).indicator measurableSet_Ico

private theorem rampRate_before {a d t : ℝ} (ht : t < a) : rampRate a d t = 0 :=
  ite_eq_right (fun hm => ht.not_ge hm.1)

private theorem rampRate_after {a d t : ℝ} (ht : a + d ≤ t) : rampRate a d t = 0 :=
  ite_eq_right (fun hm => ht.not_gt hm.2)

private theorem rampRate_during {a d t : ℝ} (ht : t ∈ Ico a (a + d)) : rampRate a d t = 1 :=
  ite_eq_left ht

-- The two turning ramps are separated by straight travel. The position
-- coordinates are primitives of the velocity, including at the joins.
private theorem zone_heading {W ρ θ r a : ℝ}
    (hW : 0 < W) (hρ : 0 < ρ) (hθ : 0 < θ) (hθπ : θ < π)
    (hfit : ρ * Real.tan (θ / 2) ≤ r) :
    let b := a + (2 * r * Real.cos (θ / 2) - 2 * ρ * Real.sin (θ / 2) + ρ * θ) / W
    a ≤ b ∧ ∃ φ φ', Continuous φ ∧ (∀ t, HasDerivWithinAt φ (φ' t) (Ioi t) t) ∧
      (∀ c e, IntervalIntegrable φ' volume c e) ∧
      (∀ t, |φ' t| ≤ W / ρ) ∧ (∀ t, t < a ∨ b ≤ t → φ' t = 0) ∧
      (∀ t ≤ a, φ t = -(θ / 2)) ∧ (∀ t ≥ b, φ t = θ / 2) ∧
      (∫ t in a..b, W * Real.cos (φ t)) = 2 * r * Real.cos (θ / 2) ∧
      (∫ t in a..b, W * Real.sin (φ t)) = 0 ∧
      ∀ t ∈ Icc a b,
        (-(r * Real.cos (θ / 2)) + ∫ z in a..t, W * Real.cos (φ z)) ^ 2 +
          (r * Real.sin (θ / 2) + ∫ z in a..t, W * Real.sin (φ z)) ^ 2 ≤ r ^ 2 := by
  let p := θ / 2
  let c := Real.cos p
  let s := Real.sin p
  have hp : 0 < p := by dsimp [p]; positivity
  have hp' : p < π / 2 := by dsimp [p]; linarith
  have hc : 0 < c := Real.cos_pos_of_mem_Ioo ⟨by linarith [Real.pi_pos], hp'⟩
  have hc1 : c ≤ 1 := Real.cos_le_one _
  have hs : 0 < s := Real.sin_pos_of_pos_of_lt_pi hp (by linarith [Real.pi_pos])
  have hsc : s ^ 2 + c ^ 2 = 1 := Real.sin_sq_add_cos_sq p
  change ρ * Real.tan p ≤ r at hfit
  rw [Real.tan_eq_sin_div_cos, ← mul_div_assoc, div_le_iff₀ hc] at hfit
  have hrc : ρ * s ≤ r * c := hfit
  have hr : 0 ≤ r := by
    have hh := (mul_pos hρ hs).le.trans hrc
    exact nonneg_of_mul_nonneg_left hh hc
  let k := W / ρ
  let D := p / k
  let E := (2 * r * c - 2 * ρ * s) / W
  let j := a + D
  let l := j + E
  let b := l + D
  have hk : 0 < k := div_pos hW hρ
  have hD : 0 < D := div_pos hp hk
  have hE : 0 ≤ E := div_nonneg (by linarith only [hrc]) hW.le
  have haj : a ≤ j := le_add_of_nonneg_right hD.le
  have hjl : j ≤ l := le_add_of_nonneg_right hE
  have hlb : l ≤ b := le_add_of_nonneg_right hD.le
  have hab := haj.trans (hjl.trans hlb)
  have hkD : k * D = p := mul_div_cancel₀ _ hk.ne'
  have hρk : ρ * k = W := by dsimp [k]; field_simp
  have hWE : W * E = 2 * r * c - 2 * ρ * s := mul_div_cancel₀ _ hW.ne'
  have hb : b = a + (2 * r * c - 2 * ρ * s + ρ * θ) / W := by
    dsimp [b, l, j, D, E, p, k]
    field_simp [hW.ne', hρ.ne']
    ring
  change a ≤ a + (2 * r * c - 2 * ρ * s + ρ * θ) / W ∧ _
  rw [← hb]
  let α (t : ℝ) := -p + k * ramp a D t
  let β (t : ℝ) := k * ramp l D t
  let φ (t : ℝ) := α t + β t
  let φ' (t : ℝ) := k * rampRate a D t + k * rampRate l D t
  have hα : Continuous α := continuous_const.add (continuous_const.mul (ramp_continuous a D))
  have hβ : Continuous β := continuous_const.mul (ramp_continuous l D)
  have hφ : Continuous φ := hα.add hβ
  have hαd (t : ℝ) : HasDerivWithinAt α (k * rampRate a D t) (Ioi t) t := by
    simpa [α, add_comm] using ((ramp_deriv hD.le t).const_mul k).add_const (-p)
  have hβd (t : ℝ) : HasDerivWithinAt β (k * rampRate l D t) (Ioi t) t :=
    (ramp_deriv hD.le t).const_mul k
  have hα0 (t : ℝ) (ht : t ≤ a) : α t = -p := by simp [α, ramp_before hD.le ht]
  have hα1 (t : ℝ) (ht : j ≤ t) : α t = 0 := by
    simp [α, ramp_after hD.le ht, hkD]
  have hβ0 (t : ℝ) (ht : t ≤ l) : β t = 0 := by simp [β, ramp_before hD.le ht]
  have hβ1 (t : ℝ) (ht : b ≤ t) : β t = p := by simp [β, ramp_after hD.le ht, hkD]
  have hαb (t : ℝ) : α t ∈ Icc (-p) 0 := by
    have hh := ramp_bounds (a := a) (t := t) hD.le
    exact ⟨le_add_of_nonneg_right (mul_nonneg hk.le hh.1),
      by dsimp [α]; linarith [mul_le_mul_of_nonneg_left hh.2 hk.le]⟩
  have hβb (t : ℝ) : β t ∈ Icc 0 p :=
    ⟨mul_nonneg hk.le (ramp_bounds hD.le).1,
      (mul_le_mul_of_nonneg_left (ramp_bounds hD.le).2 hk.le).trans_eq hkD⟩
  have hrate (t : ℝ) : |φ' t| ≤ k := by
    by_cases ht : t < l
    · dsimp [φ']
      rw [rampRate_before ht, mul_zero, add_zero]
      unfold rampRate
      split_ifs <;> simp [abs_of_pos hk, hk.le]
    · dsimp [φ']
      rw [rampRate_after (hjl.trans (le_of_not_gt ht)), mul_zero, zero_add]
      unfold rampRate
      split_ifs <;> simp [abs_of_pos hk, hk.le]
  have hint (P F : ℝ → ℝ) (hP : ∀ x, HasDerivAt P (F x) x) (hF : Continuous F)
      (t : ℝ) (ht : t ∈ Icc a b) :
      (∫ z in a..t, W * F (φ z)) =
        ρ * (P (α t) - P (-p)) + W * ramp j E t * F 0 + ρ * (P (β t) - P 0) := by
    let B (z : ℝ) := ρ * (P (α z) - P (-p)) + W * ramp j E z * F 0 + ρ * (P (β z) - P 0)
    have hPc : Continuous P := continuous_iff_continuousAt.mpr fun x => (hP x).continuousAt
    have hR := ramp_continuous j E
    have hB : Continuous B := by unfold B; fun_prop
    have hd (z : ℝ) (hz : z ∈ Ioo a t) : HasDerivWithinAt B (W * F (φ z)) (Ioi z) z := by
      have hdα := (((hP (α z)).comp_hasDerivWithinAt z (hαd z)).sub_const (P (-p))).const_mul ρ
      have hdβ := (((hP (β z)).comp_hasDerivWithinAt z (hβd z)).sub_const (P 0)).const_mul ρ
      have hdE := ((ramp_deriv (a := j) hE z).const_mul W).mul_const (F 0)
      have hd' := (hdα.add hdE).add hdβ
      dsimp only [Function.comp_def, Pi.add_apply] at hd'
      have hmul (x : ℝ) : ρ * (x * k) = W * x := by
        calc
          _ = (ρ * k) * x := by ring
          _ = _ := by rw [hρk]
      have hzb : z < b := hz.2.trans_le ht.2
      by_cases hzj : z < j
      · rw [rampRate_during ⟨hz.1.le, hzj⟩, rampRate_before hzj,
          rampRate_before (hzj.trans_le hjl), hβ0 z (hzj.le.trans hjl)] at hd'
        simpa [B, φ, hβ0 z (hzj.le.trans hjl), Pi.add_def, hmul] using hd'
      · by_cases hzl : z < l
        · rw [rampRate_after (le_of_not_gt hzj), rampRate_during ⟨le_of_not_gt hzj, hzl⟩,
            rampRate_before hzl] at hd'
          simpa [B, φ, hα1 z (le_of_not_gt hzj), hβ0 z hzl.le, Pi.add_def] using hd'
        · rw [rampRate_after (hjl.trans (le_of_not_gt hzl)), rampRate_after (le_of_not_gt hzl),
            rampRate_during ⟨le_of_not_gt hzl, hzb⟩] at hd'
          simpa [B, φ, hα1 z (hjl.trans (le_of_not_gt hzl)), Pi.add_def, hmul] using hd'
    rw [integral_eq_sub_of_hasDeriv_right_of_le ht.1 hB.continuousOn hd
      ((continuous_const.mul (hF.comp hφ)).intervalIntegrable a t)]
    have hBa : B a = 0 := by simp [B, hα0 a le_rfl, hβ0 a (haj.trans hjl), ramp_before hE haj]
    rw [hBa, sub_zero]
  have hcos (t : ℝ) (ht : t ∈ Icc a b) :
      (∫ z in a..t, W * Real.cos (φ z)) =
        ρ * (Real.sin (α t) + s) + W * ramp j E t + ρ * Real.sin (β t) := by
    simpa [s, Real.sin_neg, sub_neg_eq_add] using
      hint Real.sin Real.cos Real.hasDerivAt_sin Real.continuous_cos t ht
  have hsin (t : ℝ) (ht : t ∈ Icc a b) :
      (∫ z in a..t, W * Real.sin (φ z)) =
        ρ * (c - Real.cos (α t)) + ρ * (1 - Real.cos (β t)) := by
    simpa [c, Real.cos_neg, neg_add_eq_sub] using hint (fun x => -Real.cos x) Real.sin
      (fun x => by simpa [Pi.neg_def] using (Real.hasDerivAt_cos x).neg) Real.continuous_sin t ht
  refine ⟨hab, φ, φ', hφ, fun t => (hαd t).add (hβd t), ?_, hrate, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro x y
    exact ((rampRate_integrable a D x y).const_mul k).add ((rampRate_integrable l D x y).const_mul k)
  · intro t ht
    rcases ht with ht | ht
    · simp [φ', rampRate_before ht, rampRate_before (ht.trans_le (haj.trans hjl))]
    · simp [φ', rampRate_after (hjl.trans (hlb.trans ht)), rampRate_after ht]
  · intro t ht
    simp [φ, hα0 t ht, hβ0 t (ht.trans (haj.trans hjl)), p]
  · intro t ht
    simp [φ, hα1 t (hjl.trans (hlb.trans ht)), hβ1 t ht, p]
  · rw [hcos b ⟨hab, le_rfl⟩, hα1 b (hjl.trans hlb), hβ1 b le_rfl, ramp_after hE hlb, hWE]
    simp only [Real.sin_zero, zero_add]
    dsimp [s, c]
    ring
  · rw [hsin b ⟨hab, le_rfl⟩, hα1 b (hjl.trans hlb), hβ1 b le_rfl, Real.cos_zero]
    dsimp [c]
    ring
  · intro t ht
    rw [hcos t ht, hsin t ht]
    have hsa0 : -s ≤ Real.sin (α t) := by
      rw [← Real.sin_neg p]
      exact Real.sin_le_sin_of_le_of_le_pi_div_two (by linarith) (by linarith [(hαb t).2, Real.pi_pos])
        (hαb t).1
    have hsa1 : Real.sin (α t) ≤ 0 := by
      rw [← Real.sin_zero]
      exact Real.sin_le_sin_of_le_of_le_pi_div_two (by linarith [(hαb t).1])
        (by positivity) (hαb t).2
    have hsb0 := Real.sin_nonneg_of_nonneg_of_le_pi (hβb t).1
      (by linarith [(hβb t).2, Real.pi_pos])
    have hsb1 := Real.sin_le_sin_of_le_of_le_pi_div_two
      (by linarith [(hβb t).1, Real.pi_pos]) hp'.le (hβb t).2
    have hE0 := mul_nonneg hW.le (ramp_bounds (a := j) (t := t) hE).1
    have hE1 := (mul_le_mul_of_nonneg_left (ramp_bounds (a := j) (t := t) hE).2 hW.le).trans_eq hWE
    have hX : |-(r * c) + (ρ * (Real.sin (α t) + s) + W * ramp j E t + ρ * Real.sin (β t))| ≤ r * c := by
      apply abs_le.mpr
      constructor
      · linarith [mul_nonneg hρ.le (by linarith only [hsa0] : 0 ≤ Real.sin (α t) + s),
          mul_nonneg hρ.le hsb0]
      · linarith [mul_le_mul_of_nonneg_left hsa1 hρ.le, mul_le_mul_of_nonneg_left hsb1 hρ.le]
    have hY0 : 0 ≤ r * s + (ρ * (c - Real.cos (α t)) + ρ * (1 - Real.cos (β t))) := by
      have he : ρ * (1 - c) ≤ r * s := by
        apply le_of_mul_le_mul_right _ hs
        calc
          _ ≤ (r * c) * (1 - c) := by
            simpa only [mul_assoc, mul_comm (1 - c) s] using
              mul_le_mul_of_nonneg_right hrc (sub_nonneg.mpr hc1)
          _ ≤ r * s * s := by
            have hh := mul_nonneg hr (show 0 ≤ 1 - c by linarith)
            nlinarith only [hsc, hh, congrArg (r * ·) hsc]
      linarith [mul_le_mul_of_nonneg_left (Real.cos_le_one (α t)) hρ.le,
        mul_nonneg hρ.le (sub_nonneg.mpr (Real.cos_le_one (β t)))]
    have hY1 : r * s + (ρ * (c - Real.cos (α t)) + ρ * (1 - Real.cos (β t))) ≤ r * s := by
      by_cases hh : t ≤ l
      · rw [hβ0 t hh, Real.cos_zero]
        have hca := Real.cos_le_cos_of_nonneg_of_le_pi
          (neg_nonneg.mpr (hαb t).2) (by linarith [Real.pi_pos] : p ≤ π)
          (by linarith [(hαb t).1] : -α t ≤ p)
        rw [Real.cos_neg] at hca
        linarith [mul_le_mul_of_nonneg_left hca hρ.le]
      · rw [hα1 t (hjl.trans (le_of_not_ge hh)), Real.cos_zero]
        have hcb := Real.cos_le_cos_of_nonneg_of_le_pi (hβb t).1
          (by linarith [Real.pi_pos] : p ≤ π) (hβb t).2
        linarith [mul_le_mul_of_nonneg_left hcb hρ.le]
    have hXX := pow_le_pow_left₀ (abs_nonneg _) hX 2
    rw [sq_abs] at hXX
    have hYY := pow_le_pow_left₀ hY0 hY1 2
    change (-(r * c) + _) ^ 2 + (r * s + _) ^ 2 ≤ _
    have hrr : (r * c) ^ 2 + (r * s) ^ 2 = r ^ 2 := by
      linear_combination r ^ 2 * hsc
    exact (add_le_add hXX hYY).trans_eq hrr


/-- When the full-speed turn fits, the two arcs and the straight attain the zone bound. -/
theorem zone_isLeast {V A θ r L1 L2 : ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hc : 51 / 100 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (hr : 0 ≤ r)
    (hfit : V ^ 2 / A * Real.tan (θ / 2) ≤ r) (hL1 : r ≤ L1) (hL2 : r ≤ L2) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Zone θ r L1 L2 T u φ}
      (zoneTime V A θ r L1 L2) := by
  let ρ := V ^ 2 / A
  let a := (L1 - r) / V
  let b := a + (2 * r * Real.cos (θ / 2) - 2 * ρ * Real.sin (θ / 2) + ρ * θ) / V
  let T := b + (L2 - r) / V
  have ha : 0 ≤ a := div_nonneg (sub_nonneg.mpr hL1) hV.le
  have hρ : 0 < ρ := by dsimp [ρ]; positivity
  obtain ⟨hab, φ, φ', hφ, hd, hi, hrate, _, hstart, hend, hx, hy, hdisk⟩ :=
    zone_heading (a := a) hV hρ hθ hθπ hfit
  have hb : b ≤ T := le_add_of_nonneg_right (div_nonneg (sub_nonneg.mpr hL2) hV.le)
  have he : T = zoneTime V A θ r L1 L2 := by
    dsimp [T, a, b, ρ, zoneTime]
    field_simp [hV.ne', hA.ne']
    ring
  refine ⟨?_, ?_⟩
  · rw [← he]
    refine ⟨fun _ => V, φ, fun _ => 0, φ', ?_, ?_⟩
    · refine ⟨ha.trans (hab.trans hb), continuousOn_const, hφ.continuousOn,
        fun t _ => (hasDerivAt_const t V).hasDerivWithinAt, fun t _ => hd t,
        intervalIntegrable_const, hi 0 T, fun _ _ => ⟨hV.le, le_rfl⟩, ?_, rfl, rfl⟩
      intro t _
      change (0 : ℝ) ^ 2 + (V * φ' t) ^ 2 ≤ A ^ 2
      have hh := mul_le_mul_of_nonneg_left (hrate t) hV.le
      have hVA : V * (V / ρ) = A := by dsimp [ρ]; field_simp
      rw [hVA, ← abs_of_pos hV, ← abs_mul] at hh
      simpa only [zero_pow (by decide : (2 : ℕ) ≠ 0), zero_add, sq_abs] using
        pow_le_pow_left₀ (abs_nonneg _) hh 2
    · refine ⟨a, b, ha, hab, hb, fun t ht => hstart t ht.2, ?_,
        ⟨0, fun t ht => by simpa using hend t ht.1⟩, ?_, hx, hy, hdisk⟩
      · rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul]
        exact div_mul_cancel₀ _ hV.ne'
      · rw [intervalIntegral.integral_const, smul_eq_mul]
        dsimp only [T]
        rw [add_sub_cancel_left, div_mul_cancel₀ _ hV.ne']
  · rintro t ⟨u, φ, u', φ', hm, hz⟩
    exact zone_lower_bound hθ hθπ hc hV hA hr hm hz


private theorem integral_ramp {a b d : ℝ} (hd : 0 ≤ d) (hb : b ≤ a) :
    (∫ t in b..(a + d), ramp a d t) = d ^ 2 / 2 := by
  rw [← integral_add_adjacent_intervals ((ramp_continuous a d).intervalIntegrable b a)
    ((ramp_continuous a d).intervalIntegrable a (a + d))]
  have h0 : (∫ t in b..a, ramp a d t) = 0 := by
    calc
      _ = ∫ _ in b..a, (0 : ℝ) :=
        integral_congr (fun t ht => ramp_before hd ((uIcc_of_le hb ▸ ht).2))
      _ = _ := by simp
  rw [h0, zero_add]
  have had : a ≤ a + d := le_add_of_nonneg_right hd
  calc
    _ = ∫ t in a..(a + d), (t - a) :=
      integral_congr (fun t ht => ramp_during (uIcc_of_le had ▸ ht))
    _ = _ := by
      have hh (t : ℝ) : HasDerivAt (fun x => (x - a) ^ 2 / 2) (t - a) t := by
        convert (((hasDerivAt_id t).sub_const a).pow 2).div_const 2 using 1
        · rfl
        · simp only [id_eq, Nat.reduceSub, pow_one, mul_one]
          ring
      rw [integral_eq_sub_of_hasDerivAt (fun t _ => hh t)
        ((continuous_id.sub continuous_const).intervalIntegrable a (a + d))]
      ring

private theorem integral_ramp_tail {b d T : ℝ} (hd : 0 ≤ d) (hb : b + d ≤ T) :
    (∫ t in b..T, ramp b d t) = d ^ 2 / 2 + (T - (b + d)) * d := by
  rw [← integral_add_adjacent_intervals ((ramp_continuous b d).intervalIntegrable b (b + d))
    ((ramp_continuous b d).intervalIntegrable (b + d) T), integral_ramp hd le_rfl]
  congr 1
  calc
    _ = ∫ _ in (b + d)..T, d :=
      integral_congr (fun t ht => ramp_after hd ((uIcc_of_le hb ▸ ht).1))
    _ = _ := by rw [intervalIntegral.integral_const, smul_eq_mul]

/-- Braking at maximum acceleration, following one arc, and accelerating back
to full speed gives an admissible time in a positive tight zone. -/
theorem slowArc_mem {V A θ r L1 L2 : ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hr : 0 < r)
    (hsmall : r < V ^ 2 / A * Real.tan (θ / 2))
    (hL1 : (V ^ 2 - (Real.sqrt (A * r / Real.tan (θ / 2))) ^ 2) / (2 * A) ≤ L1 - r)
    (hL2 : (V ^ 2 - (Real.sqrt (A * r / Real.tan (θ / 2))) ^ 2) / (2 * A) ≤ L2 - r) :
    (L1 + L2 - 2 * r) / V + (V - Real.sqrt (A * r / Real.tan (θ / 2))) ^ 2 / (A * V) +
        θ * Real.sqrt (A * r / Real.tan (θ / 2)) / A ∈
      {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Zone θ r L1 L2 T u φ} := by
  let p := θ / 2
  let W := Real.sqrt (A * r / Real.tan p)
  let ρ := W ^ 2 / A
  have hp : 0 < p := by dsimp [p]; positivity
  have hp' : p < π / 2 := by dsimp [p]; linarith
  have ht : 0 < Real.tan p := Real.tan_pos_of_pos_of_lt_pi_div_two hp hp'
  have hc : 0 < Real.cos p := Real.cos_pos_of_mem_Ioo ⟨by linarith [Real.pi_pos], hp'⟩
  have hW : 0 < W := Real.sqrt_pos.2 (by positivity)
  have hWsq : W ^ 2 = A * r / Real.tan p := Real.sq_sqrt (by positivity)
  have hWV : W < V := by
    have hh : W ^ 2 < V ^ 2 := by
      rw [hWsq, div_lt_iff₀ ht]
      change r < V ^ 2 / A * Real.tan p at hsmall
      have h := mul_lt_mul_of_pos_left hsmall hA
      have he : A * (V ^ 2 / A * Real.tan p) = V ^ 2 * Real.tan p := by field_simp
      rwa [he] at h
    exact (sq_lt_sq₀ hW.le hV.le).1 hh
  have hρ : 0 < ρ := by dsimp [ρ]; positivity
  have hfit : ρ * Real.tan p = r := by
    dsimp only [ρ]
    rw [hWsq]
    field_simp [hA.ne', ht.ne']
  have hx : 2 * r * Real.cos p - 2 * ρ * Real.sin p = 0 := by
    rw [Real.tan_eq_sin_div_cos, ← mul_div_assoc, div_eq_iff hc.ne'] at hfit
    linarith only [hfit]
  let d := (V - W) / A
  let e1 := (L1 - r - (V ^ 2 - W ^ 2) / (2 * A)) / V
  let e2 := (L2 - r - (V ^ 2 - W ^ 2) / (2 * A)) / V
  let a := e1 + d
  let b := a + (2 * r * Real.cos p - 2 * ρ * Real.sin p + ρ * θ) / W
  let T := b + d + e2
  have hd : 0 < d := div_pos (sub_pos.mpr hWV) hA
  have he1 : 0 ≤ e1 := div_nonneg (sub_nonneg.mpr hL1) hV.le
  have he2 : 0 ≤ e2 := div_nonneg (sub_nonneg.mpr hL2) hV.le
  have ha : 0 ≤ a := add_nonneg he1 hd.le
  have hbd : b + d ≤ T := le_add_of_nonneg_right he2
  have hb : b ≤ T := (le_add_of_nonneg_right hd.le).trans hbd
  have hAd : A * d = V - W := mul_div_cancel₀ _ hA.ne'
  have hAv : W * (W / ρ) = A := by dsimp [ρ]; field_simp
  have hb' : b = a + θ * W / A := by
    dsimp only [b]
    rw [hx, zero_add]
    dsimp [ρ]
    field_simp [hW.ne', hA.ne']
  have hT : T = (L1 + L2 - 2 * r) / V + (V - W) ^ 2 / (A * V) + θ * W / A := by
    dsimp only [T]
    rw [hb']
    dsimp [a, d, e1, e2]
    field_simp [hV.ne', hA.ne']
    ring
  obtain ⟨hab, φ, φ', hφ, hφd, hφi, hφrate, hφzero, hφleft, hφright, hcos, hsin, hdisk⟩ :=
    zone_heading (a := a) hW hρ hθ hθπ hfit.le
  let u (t : ℝ) := V - A * ramp e1 d t + A * ramp b d t
  let u' (t : ℝ) := -(A * rampRate e1 d t) + A * rampRate b d t
  have hu : Continuous u := by
    have hR1 := ramp_continuous e1 d
    have hR2 := ramp_continuous b d
    unfold u
    fun_prop
  have hud (t : ℝ) : HasDerivWithinAt u (u' t) (Ioi t) t := by
    simpa [u, u', Pi.sub_def, Pi.add_def] using
      (((hasDerivWithinAt_const t (Ioi t) V).sub
        ((ramp_deriv hd.le t).const_mul A)).add ((ramp_deriv hd.le t).const_mul A))
  have hue (t : ℝ) (ht : t ∈ Icc a b) : u t = W := by
    simp [u, ramp_after hd.le ht.1, ramp_before hd.le ht.2, hAd]
  have huV (t : ℝ) : 0 ≤ u t ∧ u t ≤ V := by
    have hl := ramp_bounds (a := e1) (t := t) hd.le
    have hr := ramp_bounds (a := b) (t := t) hd.le
    have h1 := mul_nonneg hA.le hl.1
    have h2 := mul_nonneg hA.le hr.1
    have h3 := (mul_le_mul_of_nonneg_left hl.2 hA.le).trans_eq hAd
    have h4 := (mul_le_mul_of_nonneg_left hr.2 hA.le).trans_eq hAd
    by_cases ht : t ≤ b
    · simp [u, ramp_before hd.le ht]
      constructor <;> linarith [hW.le]
    · rw [show u t = W + A * ramp b d t by
        dsimp [u]; rw [ramp_after hd.le (hab.trans (le_of_not_ge ht)), hAd]; ring]
      constructor <;> linarith [hW.le]
  have hz0 : 0 ≤ b := ha.trans hab
  have hleft (t : ℝ) (ht : t ≤ a) : u t = V - A * ramp e1 d t := by
    simp [u, ramp_before hd.le (show t ≤ b from ht.trans hab)]
  have hright (t : ℝ) (ht : b ≤ t) : u t = W + A * ramp b d t := by
    simp [u, ramp_after hd.le (hab.trans ht), hAd]
  have hacc (t : ℝ) : u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2 := by
    by_cases hl : t < a
    · rw [hφzero t (Or.inl hl)]
      simp only [u', rampRate_before (show t < b from hl.trans_le hab), mul_zero, add_zero, zero_pow (by decide : (2 : ℕ) ≠ 0)]
      unfold rampRate
      split_ifs <;> simp [sq_nonneg A]
    · by_cases hr : b ≤ t
      · rw [hφzero t (Or.inr hr)]
        simp only [u', rampRate_after (a := e1) (d := d) (hab.trans hr), mul_zero, neg_zero, zero_add,
          zero_pow (by decide : (2 : ℕ) ≠ 0), add_zero]
        unfold rampRate
        split_ifs <;> simp [sq_nonneg A]
      · rw [hue t ⟨le_of_not_gt hl, (lt_of_not_ge hr).le⟩]
        have hh := mul_le_mul_of_nonneg_left (hφrate t) hW.le
        rw [hAv, ← abs_of_pos hW, ← abs_mul] at hh
        simpa only [u', rampRate_after (a := e1) (d := d) (le_of_not_gt hl), rampRate_before (d := d) (lt_of_not_ge hr),
          mul_zero, neg_zero, add_zero, zero_pow (by decide : (2 : ℕ) ≠ 0), zero_add, sq_abs] using
          pow_le_pow_left₀ (abs_nonneg _) hh 2
  let S := {t | ∃ u φ u' φ', AccMotion V A t u φ u' φ' ∧ Zone θ r L1 L2 t u φ}
  change (L1 + L2 - 2 * r) / V + (V - W) ^ 2 / (A * V) + θ * W / A ∈ S
  rw [← hT]
  refine ⟨u, φ, u', φ', ?_, ?_⟩
  · refine ⟨ha.trans (hab.trans hb), hu.continuousOn, hφ.continuousOn,
      fun t _ => hud t, fun t _ => hφd t, ?_, hφi 0 T, fun t _ => huV t,
      fun t _ => hacc t, ?_, ?_⟩
    · exact (((rampRate_integrable e1 d 0 T).const_mul A).neg).add
        ((rampRate_integrable b d 0 T).const_mul A)
    · rw [hleft 0 ha]
      simp [ramp_before hd.le he1]
    · rw [hright T hb, ramp_after hd.le hbd, hAd]
      ring
  · refine ⟨a, b, ha, hab, hb, fun t ht => hφleft t ht.2, ?_,
      ⟨0, fun t ht => by simpa using hφright t ht.1⟩, ?_, ?_, ?_, ?_⟩
    · calc
        _ = ∫ t in (0 : ℝ)..a, (V - A * ramp e1 d t) :=
          integral_congr (fun t ht => hleft t (uIcc_of_le ha ▸ ht).2)
        _ = _ := by
          rw [integral_sub intervalIntegrable_const ((ramp_continuous e1 d).intervalIntegrable 0 a |>.const_mul A),
            intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_ramp hd.le he1,
            smul_eq_mul, sub_zero]
          dsimp [a, e1, d]
          field_simp [hA.ne', hV.ne']
          ring
    · calc
        _ = ∫ t in b..T, (W + A * ramp b d t) :=
          integral_congr (fun t ht => hright t (uIcc_of_le hb ▸ ht).1)
        _ = _ := by
          rw [integral_add intervalIntegrable_const ((ramp_continuous b d).intervalIntegrable b T |>.const_mul A),
            intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_ramp_tail hd.le hbd,
            smul_eq_mul]
          dsimp [T, e2, d]
          field_simp [hA.ne', hV.ne']
          ring
    · exact (integral_congr (fun t ht => congrArg (· * Real.cos (φ t)) (hue t (uIcc_of_le hab ▸ ht)))).trans hcos
    · exact (integral_congr (fun t ht => congrArg (· * Real.sin (φ t)) (hue t (uIcc_of_le hab ▸ ht)))).trans hsin
    · intro t ht
      have he (f : ℝ → ℝ) : (∫ z in a..t, u z * f z) = ∫ z in a..t, W * f z :=
        integral_congr (fun z hz => congrArg (· * f z) (hue z
          ⟨(uIcc_of_le ht.1 ▸ hz).1, (uIcc_of_le ht.1 ▸ hz).2.trans ht.2⟩))
      rw [he (fun z => Real.cos (φ z)), he (fun z => Real.sin (φ z))]
      exact hdisk t ht


private theorem velocity_change {A a b : ℝ} {u φ u' φ' : ℝ → ℝ} (hA : 0 ≤ A) (hab : a ≤ b)
    (hu : ContinuousOn u (Icc a b)) (hφ : ContinuousOn φ (Icc a b))
    (hdu : ∀ t ∈ Ioo a b, HasDerivWithinAt u (u' t) (Ioi t) t)
    (hdφ : ∀ t ∈ Ioo a b, HasDerivWithinAt φ (φ' t) (Ioi t) t)
    (ha : ∀ t ∈ Ioo a b, u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2) :
    Real.sqrt ((u b * Real.cos (φ b) - u a * Real.cos (φ a)) ^ 2 +
      (u b * Real.sin (φ b) - u a * Real.sin (φ a)) ^ 2) ≤ A * (b - a) := by
  let X (t : ℝ) := u t * Real.cos (φ t)
  let Y (t : ℝ) := u t * Real.sin (φ t)
  let dx := X b - X a
  let dy := Y b - Y a
  let D := Real.sqrt (dx ^ 2 + dy ^ 2)
  change D ≤ A * (b - a)
  have hD : 0 ≤ D := Real.sqrt_nonneg _
  rcases hD.eq_or_lt with hzero | hpos
  · rw [← hzero]
    exact mul_nonneg hA (sub_nonneg.mpr hab)
  let F (t : ℝ) := dx * X t + dy * Y t
  have hc : ContinuousOn F (Icc a b) := ((hu.mul (Real.continuous_cos.comp_continuousOn hφ)).const_mul dx).add
    ((hu.mul (Real.continuous_sin.comp_continuousOn hφ)).const_mul dy)
  have hDsq : D ^ 2 = dx ^ 2 + dy ^ 2 := Real.sq_sqrt (by positivity)
  have hinc := increment_le_integral (f := fun _ => D * A) hab hc continuousOn_const (fun t ht => by
    let x := dx * Real.cos (φ t) + dy * Real.sin (φ t)
    let y := -(dx * Real.sin (φ t)) + dy * Real.cos (φ t)
    have hxy : x ^ 2 + y ^ 2 = D ^ 2 := by
      dsimp [x, y]
      rw [hDsq]
      linear_combination (dx ^ 2 + dy ^ 2) * Real.sin_sq_add_cos_sq (φ t)
    have hg := polar_bound hD hA hxy.le (ha t ht)
    have hd := (((hdu t ht).mul ((Real.hasDerivAt_cos (φ t)).comp_hasDerivWithinAt t (hdφ t ht))).const_mul dx).add
      (((hdu t ht).mul ((Real.hasDerivAt_sin (φ t)).comp_hasDerivWithinAt t (hdφ t ht))).const_mul dy)
    refine ⟨_, hd, ?_⟩
    convert (le_abs_self _).trans hg using 1
    dsimp [x, y, Function.comp_def]
    ring)
  rw [intervalIntegral.integral_const, smul_eq_mul] at hinc
  have hdiff : F b - F a = D * D := by
    rw [← sq, hDsq]
    dsimp [F, dx, dy]
    ring
  rw [hdiff] at hinc
  exact le_of_mul_le_mul_left (by convert hinc using 1; ring) hpos

/-- The entry and exit speeds give the braking cost and two independent
lower bounds on the time spent inside a tight zone. -/
theorem zone_lower_bound_tight {V A θ r L1 L2 T : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hc : 51 / 100 ≤ Real.cos (θ / 2))
    (hV : 0 < V) (hA : 0 < A) (_hr : 0 ≤ r)
    (hmot : AccMotion V A T u φ u' φ') (hz : Zone θ r L1 L2 T u φ) :
    ∃ q0 ∈ Icc (0 : ℝ) V, ∃ q1 ∈ Icc (0 : ℝ) V,
      (∃ a b, 0 ≤ a ∧ a ≤ b ∧ b ≤ T ∧ q0 = u a ∧ q1 = u b ∧
        (∫ t in (0)..a, u t) = L1 - r ∧ (∫ t in b..T, u t) = L2 - r ∧
        (∫ t in a..b, u t * Real.cos (φ t)) = 2 * r * Real.cos (θ / 2)) ∧
      (L1 + L2 - 2 * r + 2 * r * Real.cos (θ / 2)) / V +
        ((V - q0) ^ 2 + (V - q1) ^ 2) / (2 * A * V) +
        max (V ^ 2 / A * ((h (q0 / V) + h (q1 / V)) * (θ / 2 - Real.sin (θ / 2))))
          (V * Real.sqrt (q0 ^ 2 + q1 ^ 2 - 2 * q0 * q1 * Real.cos θ) / A -
            2 * r * Real.cos (θ / 2)) / V ≤ T := by
  obtain ⟨a, b, h0, hab, hT, hφa, hl, hφb, hr, hchord, _⟩ := hz
  obtain ⟨m, hm⟩ := hφb
  have hstart := hφa a ⟨h0, le_rfl⟩
  have hend := hm b ⟨le_rfl, hT⟩
  obtain ⟨hb1, hb2, hb3⟩ := zone_interval_costs hθ hθπ hc hV hA hmot h0 hab hT
    hstart ⟨m, hend⟩ hl hr hchord
  obtain ⟨_, hu, hφ, hdu, hdφ, _, _, hspeed, hacc, _, _⟩ := hmot
  have hcut : Icc a b ⊆ Icc 0 T := fun _ ht => ⟨h0.trans ht.1, ht.2.trans hT⟩
  have hcut' : Ioo a b ⊆ Ioo 0 T :=
    fun _ ht => ⟨lt_of_le_of_lt h0 ht.1, ht.2.trans_le hT⟩
  have hvel := velocity_change hA.le hab (hu.mono hcut) (hφ.mono hcut)
    (fun t ht => hdu t (hcut' ht)) (fun t ht => hdφ t (hcut' ht)) (fun t ht => hacc t (hcut' ht))
  rw [hstart, hend, Real.cos_neg, Real.sin_neg, mul_comm (2 * π),
    Real.cos_add_int_mul_two_pi, Real.sin_add_int_mul_two_pi] at hvel
  have hnorm :
      (u b * Real.cos (θ / 2) - u a * Real.cos (θ / 2)) ^ 2 +
        (u b * Real.sin (θ / 2) - u a * -Real.sin (θ / 2)) ^ 2 =
        u a ^ 2 + u b ^ 2 - 2 * u a * u b * Real.cos θ := by
    have he := Real.cos_two_mul' (θ / 2)
    rw [show 2 * (θ / 2) = θ by ring] at he
    rw [he]
    linear_combination (u a ^ 2 + u b ^ 2) * Real.sin_sq_add_cos_sq (θ / 2)
  rw [hnorm] at hvel
  have hv := mul_le_mul_of_nonneg_left ((div_le_iff₀ hA).2
    (by simpa only [mul_comm A (b - a)] using hvel)) hV.le
  have hmax : max (V ^ 2 / A * ((h (u a / V) + h (u b / V)) * K (θ / 2)))
      (V * Real.sqrt (u a ^ 2 + u b ^ 2 - 2 * u a * u b * Real.cos θ) / A -
        2 * r * Real.cos (θ / 2)) ≤ V * (b - a) - 2 * r * Real.cos (θ / 2) := by
    apply max_le
    · linarith only [hb3]
    · rw [mul_div_assoc]
      exact sub_le_sub_right hv _
  refine ⟨u a, hspeed a ⟨h0, hab.trans hT⟩, u b, hspeed b ⟨h0.trans hab, hT⟩,
    ⟨a, b, h0, hab, hT, rfl, rfl, hl, hr, hchord⟩, ?_⟩
  let M := max (V ^ 2 / A * ((h (u a / V) + h (u b / V)) * K (θ / 2)))
    (V * Real.sqrt (u a ^ 2 + u b ^ 2 - 2 * u a * u b * Real.cos θ) / A -
      2 * r * Real.cos (θ / 2))
  change M ≤ _ at hmax
  change _ + _ + M / V ≤ T
  have hh : L1 + L2 - 2 * r + 2 * r * Real.cos (θ / 2) +
      (V - u a) ^ 2 / (2 * A) + (V - u b) ^ 2 / (2 * A) + M ≤ T * V := by
    linarith only [hb1, hb2, hmax]
  convert (div_le_iff₀ hV).2 hh using 1
  field_simp [hV.ne', hA.ne']
  ring


open private exists_blend tangent_time_le symmetric_tangent from Trajectories.Blend

private theorem accel_projection_le {V A θ T ψ : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A)
    (hp : θ / 2 - ψ ∈ Icc 0 (π / 2)) (hm : θ / 2 + ψ ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos (θ / 2 - ψ)) (hcm : 51 / 100 ≤ Real.cos (θ / 2 + ψ))
    (hacc : AccMotion V A T u φ u' φ')
    (hstart : φ 0 = -(θ / 2)) (hend : ∃ m : ℤ, φ T = θ / 2 + 2 * π * m) :
    (∫ t in (0)..T, u t * Real.cos (φ t - ψ)) +
      V ^ 2 / A * (θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ)) ≤ V * T := by
  obtain ⟨hT, hu, hφ, hdu, hdφ, _, _, hspeed, ha, hu0, huT⟩ := hacc
  let g (t : ℝ) := φ t - ψ
  have hg : ContinuousOn g (Icc 0 T) := hφ.sub continuousOn_const
  have h := calibration_increment (φ := g) hV hA hT hp hm hcp hcm hu hg hdu
    (fun t ht => (hdφ t ht).sub_const ψ) hspeed ha
  obtain ⟨m, hmend⟩ := hend
  have hg0 : g 0 = -(θ / 2 + ψ) := by dsimp [g]; rw [hstart]; ring
  have hgT : g T = (θ / 2 - ψ) + 2 * π * m := by dsimp [g]; rw [hmend]; ring
  rw [hg0, hgT, Kt_add_turns, Kt_middle hp hm ⟨by linarith [hp.1, hm.1], le_rfl⟩,
    Kt_middle hp hm ⟨le_rfl, by linarith [hp.1, hm.1]⟩, K_neg, hu0, huT,
    div_self hV.ne', deficit_integral (f := fun t => u t * Real.cos (g t)) hT
      (hu.mul (Real.continuous_cos.comp_continuousOn hg)), sub_zero] at h
  norm_num [Trajectories.BlendZone.h, K] at h
  linarith only [h]

/-- The combined rate and acceleration lower bound in a chosen projection.
It applies even when the full-speed tangent blend does not fit. -/
theorem turnAccel_projection_le {V A θ ω T ψ : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω) (hψ : |ψ| ≤ θ / 2)
    (hrange : (V ^ 2 / A ≤ V / ω ∧ |ψ| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - ψ ∈ Icc 0 (π / 2) ∧ θ / 2 + ψ ∈ Icc 0 (π / 2) ∧
        51 / 100 ≤ Real.cos (θ / 2 - ψ) ∧ 51 / 100 ≤ Real.cos (θ / 2 + ψ)))
    (hacc : AccMotion V A T u φ u' φ') (hrate : Blend.TurnRate ω T φ')
    (hstart : φ 0 = -(θ / 2)) (hend : ∃ m : ℤ, φ T = θ / 2 + 2 * π * m) :
    (∫ t in (0)..T, u t * Real.cos (φ t - ψ)) +
      max (V / ω) (V ^ 2 / A) * (θ - Real.sin (θ / 2 - ψ) - Real.sin (θ / 2 + ψ)) ≤ V * T := by
  by_cases hr : V ^ 2 / A ≤ V / ω
  · have hψ' : |ψ| ≤ π / 2 - θ / 2 := by
      rcases hrange with h | ⟨hp, hm, _, _⟩
      · exact h.2
      · exact abs_le.mpr ⟨by linarith [hp.2], by linarith [hm.2]⟩
    obtain ⟨hT, hu, hφ, _, hd, _, hi, hspeed, _⟩ := hacc
    rw [max_eq_left hr]
    refine Blend.lower_bound (div_pos hV hω).le (fun t ht => ?_)
      hψ hψ' ⟨hT, hu, hφ, hd, hi, hspeed, hstart, hend⟩
    exact (mul_le_mul_of_nonneg_left (hrate t ht) (div_pos hV hω).le).trans_eq
      (div_mul_cancel₀ _ hω.ne')
  · rw [max_eq_right (le_of_not_ge hr)]
    rcases hrange with h | ⟨hp, hm, hcp, hcm⟩
    · exact (hr h.1).elim
    · exact accel_projection_le hV hA hp hm hcp hcm hacc hstart hend

private theorem accel_tangent_time_le {V A θ L1 L2 T ψ ℓ : ℝ} {u φ u' φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A)
    (hp : θ / 2 - ψ ∈ Icc 0 (π / 2)) (hm : θ / 2 + ψ ∈ Icc 0 (π / 2))
    (hcp : 51 / 100 ≤ Real.cos (θ / 2 - ψ)) (hcm : 51 / 100 ≤ Real.cos (θ / 2 + ψ))
    (htan : Blend.Tangent L1 L2 θ (V ^ 2 / A) ψ ℓ)
    (hacc : AccMotion V A T u φ u' φ') (hcorner : Blend.Corner2 L1 L2 θ T u φ)
    (hstart : φ 0 = -(θ / 2)) (hend : ∃ m : ℤ, φ T = θ / 2 + 2 * π * m) :
    (V ^ 2 / A * θ + ℓ) / V ≤ T := by
  have bound := accel_projection_le hV hA hp hm hcp hcm hacc hstart hend
  obtain ⟨hT, hu, hφ, _⟩ := hacc
  let g (t : ℝ) := φ t - ψ
  have hcos : ContinuousOn (fun t => u t * Real.cos (φ t)) (Icc 0 T) :=
    hu.mul (Real.continuous_cos.comp_continuousOn hφ)
  have hsin : ContinuousOn (fun t => u t * Real.sin (φ t)) (Icc 0 T) :=
    hu.mul (Real.continuous_sin.comp_continuousOn hφ)
  have hi (f : ℝ → ℝ) (hf : ContinuousOn f (Icc 0 T)) : IntervalIntegrable f volume 0 T :=
    hf.intervalIntegrable_of_Icc hT
  have hproject :
      (∫ t in (0)..T, u t * Real.cos (g t)) = ℓ + 2 * (V ^ 2 / A) * Real.sin (θ / 2) * Real.cos ψ := by
    obtain ⟨hx, hy⟩ := hcorner
    obtain ⟨_, htx, hty⟩ := htan
    calc
      _ = ∫ t in (0)..T, Real.cos ψ * (u t * Real.cos (φ t)) +
          Real.sin ψ * (u t * Real.sin (φ t)) := by
        refine integral_congr (fun t _ => ?_)
        change u t * Real.cos (φ t - ψ) = _
        rw [Real.cos_sub]
        ring
      _ = _ := by
        rw [integral_add ((hi _ hcos).const_mul _) ((hi _ hsin).const_mul _),
          intervalIntegral.integral_const_mul, intervalIntegral.integral_const_mul, hx, hy,
          show (L1 + L2) * Real.cos (θ / 2) =
            ℓ * Real.cos ψ + 2 * (V ^ 2 / A) * Real.sin (θ / 2) by linarith only [htx], hty]
        linear_combination ℓ * Real.sin_sq_add_cos_sq ψ
  have hs : Real.sin (θ / 2 - ψ) + Real.sin (θ / 2 + ψ) =
      2 * Real.sin (θ / 2) * Real.cos ψ := by rw [Real.sin_sub, Real.sin_add]; ring
  change (∫ t in (0)..T, u t * Real.cos (g t)) + _ ≤ _ at bound
  rw [hproject] at bound
  have he : Real.sin (θ / 2 - ψ) + Real.sin (θ / 2 + ψ) =
      2 * Real.sin (θ / 2) * Real.cos ψ := by rw [Real.sin_sub, Real.sin_add]; ring
  apply (div_le_iff₀ hV).2
  linear_combination bound + (V ^ 2 / A) * he

private theorem full_speed_accMotion {V A θ T ρ : ℝ} {φ φ' : ℝ → ℝ}
    (hV : 0 < V) (hA : 0 < A) (hρ : 0 < ρ) (hr : V ^ 2 / A ≤ ρ)
    (hm : Blend.Motion V θ T (fun _ => V) φ φ') (hb : ∀ t, |φ' t| ≤ V / ρ) :
    AccMotion V A T (fun _ => V) φ (fun _ => 0) φ' := by
  obtain ⟨hT, hu, hφ, hd, hi, hspeed, _⟩ := hm
  refine ⟨hT, hu, hφ, fun t _ => (hasDerivAt_const t V).hasDerivWithinAt, hd,
    intervalIntegrable_const, hi, hspeed, ?_, rfl, rfl⟩
  have hVA : V * (V / ρ) ≤ A := by
    rw [← mul_div_assoc, div_le_iff₀ hρ]
    simpa [pow_two, mul_comm ρ A] using (div_le_iff₀ hA).mp hr
  intro t _
  have hh : |V * φ' t| ≤ A := by
    rw [abs_mul, abs_of_pos hV]
    exact (mul_le_mul_of_nonneg_left (hb t) hV.le).trans hVA
  simpa only [zero_pow (by decide : (2 : ℕ) ≠ 0), zero_add, sq_abs] using
    pow_le_pow_left₀ (abs_nonneg _) hh 2

/-- The tangent blend at the larger of the two limiting radii attains the
least time for an asymmetric corner under both motion limits. -/
theorem turnAccel_isLeast2 {V A θ ω L1 L2 ψ ℓ : ℝ}
    (_hθ : 0 < θ) (_hθπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (htan : Blend.Tangent L1 L2 θ (max (V / ω) (V ^ 2 / A)) ψ ℓ)
    (hψ : |ψ| ≤ θ / 2)
    (hrange : (V ^ 2 / A ≤ V / ω ∧ |ψ| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - ψ ∈ Icc 0 (π / 2) ∧ θ / 2 + ψ ∈ Icc 0 (π / 2) ∧
        51 / 100 ≤ Real.cos (θ / 2 - ψ) ∧ 51 / 100 ≤ Real.cos (θ / 2 + ψ))) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Blend.TurnRate ω T φ' ∧
      φ 0 = -(θ / 2) ∧ (∃ m : ℤ, φ T = θ / 2 + 2 * π * m) ∧ Blend.Corner2 L1 L2 θ T u φ}
      ((max (V / ω) (V ^ 2 / A) * θ + ℓ) / V) := by
  let ρ := max (V / ω) (V ^ 2 / A)
  have hrV : V / ω ≤ ρ := le_max_left _ _
  have hrA : V ^ 2 / A ≤ ρ := le_max_right _ _
  have hρ := (div_pos hV hω).trans_le hrV
  obtain ⟨φ, φ', hm, hb, hcorner⟩ := exists_blend hV hρ htan hψ
  refine ⟨?_, ?_⟩
  · have hacc := full_speed_accMotion hV hA hρ hrA hm hb
    obtain ⟨_, _, _, _, _, _, hstart, hend⟩ := hm
    refine ⟨fun _ => V, φ, fun _ => 0, φ', hacc, ?_, hstart, hend, hcorner⟩
    intro t _
    refine (hb t).trans ((div_le_iff₀ hρ).2 ?_)
    simpa only [mul_comm ω ρ] using (div_le_iff₀ hω).mp hrV
  · rintro T ⟨u, θf, u', θf', hacc, hrate, hstart, hend, hcorner⟩
    by_cases hr : V ^ 2 / A ≤ V / ω
    · have htan' : Blend.Tangent L1 L2 θ (V / ω) ψ ℓ := by simpa only [max_eq_left hr] using htan
      have hψ' : |ψ| ≤ π / 2 - θ / 2 := by
        rcases hrange with h | ⟨hp, hm, _, _⟩
        · exact h.2
        · exact abs_le.mpr ⟨by linarith [hp.2], by linarith [hm.2]⟩
      obtain ⟨hT, hu, hφ, _, hd, _, hi, hspeed, _⟩ := hacc
      have hmot : Blend.Motion V θ T u θf θf' := ⟨hT, hu, hφ, hd, hi, hspeed, hstart, hend⟩
      rw [max_eq_left hr]
      refine tangent_time_le hV (div_pos hV hω).le (fun t ht => ?_)
        htan' hψ hψ' hmot hcorner
      exact (mul_le_mul_of_nonneg_left (hrate t ht) (div_pos hV hω).le).trans_eq
        (div_mul_cancel₀ _ hω.ne')
    · have hmax := max_eq_right (le_of_not_ge hr)
      rw [hmax] at htan ⊢
      rcases hrange with h | ⟨hp, hm, hcp, hcm⟩
      · exact (hr h.1).elim
      · exact accel_tangent_time_le hV hA hp hm hcp hcm htan hacc hcorner hstart hend

/-- At the larger limiting radius, the symmetric full-speed blend attains
the least time under both a turn-rate limit and an acceleration limit. -/
theorem turnAccel_isLeast {V A θ ω L : ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (hfit : max (V / ω) (V ^ 2 / A) * Real.tan (θ / 2) ≤ L)
    (hrange : V / ω ≥ V ^ 2 / A ∨ 51 / 100 ≤ Real.cos (θ / 2)) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Blend.TurnRate ω T φ' ∧
      φ 0 = -(θ / 2) ∧ (∃ m : ℤ, φ T = θ / 2 + 2 * π * m) ∧ Blend.Corner L θ T u φ}
      (Blend.tStar L θ (max (V / ω) (V ^ 2 / A)) V) := by
  have hψ : |(0 : ℝ)| ≤ θ / 2 := by rw [abs_zero]; linarith
  have hrange' : (V ^ 2 / A ≤ V / ω ∧ |(0 : ℝ)| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - 0 ∈ Icc 0 (π / 2) ∧ θ / 2 + 0 ∈ Icc 0 (π / 2) ∧
        51 / 100 ≤ Real.cos (θ / 2 - 0) ∧ 51 / 100 ≤ Real.cos (θ / 2 + 0)) := by
    rcases hrange with h | h
    · exact Or.inl ⟨h, by rw [abs_zero]; linarith⟩
    · have ht : θ / 2 ∈ Icc (0 : ℝ) (π / 2) := ⟨by linarith, by linarith⟩
      exact Or.inr (by simpa only [sub_zero, add_zero] using ⟨ht, ht, h, h⟩)
  have h := turnAccel_isLeast2 hθ hθπ hV hA hω (symmetric_tangent hθ hθπ hfit) hψ hrange'
  simpa only [Blend.Corner, Blend.Corner2, ← two_mul, sub_self, zero_mul, Blend.tStar,
    add_comm (max (V / ω) (V ^ 2 / A) * θ)] using h

end Trajectories.BlendZone
