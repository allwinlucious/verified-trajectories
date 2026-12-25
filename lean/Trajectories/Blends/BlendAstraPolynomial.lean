/- A rolling competitor for the old 150° example. A polynomial transverse
velocity lets acceleration increase away from the middle, where the same
angular rate allows more transverse acceleration. All constants are exact. -/
import Trajectories.Blends.BlendAstraSharp

noncomputable section
namespace Trajectories.BlendAstra.Poly
open MeasureTheory Set intervalIntegral

def f (z : ℝ) := (23*z + 25*z^3 + 56*z^5 - 54*z^7)/50
def slope (z : ℝ) := (23 + 75*z^2 + 280*z^4 - 378*z^6)/50
def bend (z : ℝ) := (150*z + 1120*z^3 - 2268*z^5)/50
def atTime (t : ℝ) := (2*t-15)/15
def acc (s t : ℝ) := s/15 * slope (atTime t)

lemma df (z : ℝ) : HasDerivAt f (slope z) z := by
  have d := hasDerivAt_id' z
  convert (((((d.const_mul 23).add ((d.pow 3).const_mul 25)).add
    ((d.pow 5).const_mul 56)).sub ((d.pow 7).const_mul 54)).div_const 50) using 1
  · rfl
  · norm_num [slope]; ring

lemma ds (z : ℝ) : HasDerivAt slope (bend z) z := by
  have d := hasDerivAt_id' z
  convert ((((((d.pow 2).const_mul 75).const_add 23).add
    ((d.pow 4).const_mul 280)).sub ((d.pow 6).const_mul 378)).div_const 50) using 1
  · rfl
  · norm_num [bend]; ring

lemma dt (t : ℝ) : HasDerivAt atTime (2/15) t := by
  change HasDerivAt (fun x : ℝ => (2*x-15)/15) (2/15) t
  simpa using ((((hasDerivAt_id' t).const_mul 2).sub_const 15).div_const 15)

lemma mem {t : ℝ} (h : t ∈ Icc 0 15) : |atTime t| ≤ 1 := by
  rw [abs_le]; unfold atTime; constructor <;> linarith [h.1,h.2]

lemma factor (z : ℝ) : slope z = (1-z^2)*(23+98*z^2+378*z^4)/50 := by
  unfold slope; ring

lemma slope_range {z : ℝ} (hz : |z| ≤ 1) : slope z ∈ Icc 0 10 := by
  have b : z^2 ≤ 1 := by simpa using sq_le_sq' (abs_le.mp hz).1 (abs_le.mp hz).2
  have b4 : z^4 ≤ 1 := by nlinarith [sq_nonneg z]
  rw [factor]
  constructor
  · exact div_nonneg (mul_nonneg (by linarith) (by positivity)) (by norm_num)
  · linarith [mul_nonneg (sq_nonneg z) (show 0 ≤ 23+98*z^2+378*z^4 by positivity)]

lemma bend_range {z : ℝ} (hz : |z| ≤ 1) : |bend z| ≤ 71 := by
  have b (n : ℕ) : |z^n| ≤ 1 := by rw [abs_pow]; exact pow_le_one₀ (abs_nonneg _) hz
  rw [abs_le]; unfold bend
  constructor <;> linarith [(abs_le.mp hz).1, (abs_le.mp hz).2,
    (abs_le.mp (b 3)).1, (abs_le.mp (b 3)).2, (abs_le.mp (b 5)).1, (abs_le.mp (b 5)).2]

/-- Bounding the angular numerator reduces to a cubic in x=z². -/
lemma ratio {z : ℝ} (hz : |z| ≤ 1) : 2*slope z ≤ 1 + (37/10:ℝ)^2 * f z^2 := by
  let x := z^2
  have hx : 0 ≤ x := sq_nonneg _
  have h1 : x ≤ 1 := by simpa [x] using sq_le_sq' (abs_le.mp hz).1 (abs_le.mp hz).2
  have low : (23+25*x+2*x^2)/50 ≤ (23+25*x+56*x^2-54*x^3)/50 := by
    linarith [mul_nonneg (sq_nonneg x) (sub_nonneg.mpr h1)]
  have lb := mul_le_mul_of_nonneg_left (pow_le_pow_left₀ (by positivity) low 2) hx
  have eq : f z^2 = x*((23+25*x+56*x^2-54*x^3)/50)^2 := by unfold f x; ring
  have sl : slope z = (23+75*x+280*x^2-378*x^3)/50 := by unfold slope x; ring
  rw [eq, sl]
  have useful := mul_nonneg (sq_nonneg (x-9/50)) (show 0 ≤ x+1/10 by positivity)
  linarith only [lb, useful, sq_nonneg (x-1/2), hx, sq_nonneg x,
    pow_nonneg hx 3, pow_nonneg hx 4, pow_nonneg hx 5]

lemma acc_cont (s : ℝ) : Continuous (acc s) := by unfold acc slope atTime; fun_prop

lemma area (s t : ℝ) : prim (acc s) t = s/2 * f (atTime t) + s/2 := by
  have d (z : ℝ) : HasDerivAt (fun u => s/2 * f (atTime u)) (acc s z) z := by
    convert ((df (atTime z)).comp z (dt z)).const_mul (s/2) using 1
    · rfl
    · unfold acc; ring
  unfold prim
  rw [integral_eq_sub_of_hasDerivAt (fun z _ => d z) ((acc_cont s).intervalIntegrable ..)]
  norm_num [atTime, f]

lemma pulse {s : ℝ} (hs : 0 < s) (hs' : s ≤ 1) :
    Pulse (2*(1/2*s)) 1 1 15 (acc s) := by
  have deriv (z : ℝ) :
      HasDerivAt (acc s) (s/15*(bend (atTime z)*(2/15))) z :=
    ((ds (atTime z)).comp z (dt z)).const_mul _
  refine ⟨⟨by norm_num, ?_, ?_, ?_, ?_, ?_⟩, acc_cont s, ?_, ?_⟩
  · norm_num [acc, atTime, slope]
  · norm_num [acc, atTime, slope]
  · intro t ht
    obtain ⟨a,b⟩ := slope_range (mem ht)
    rw [abs_of_nonneg (show 0 ≤ acc s t by unfold acc; positivity)]
    unfold acc; nlinarith
  · intro u hu t ht
    have bounded (z : ℝ) (hz : z ∈ Icc 0 15) : ‖derivWithin (acc s) (Icc 0 15) z‖ ≤ 1 := by
      rw [(deriv z).hasDerivWithinAt.derivWithin (uniqueDiffOn_Icc (by norm_num : (0 : ℝ) < 15) z hz),
        Real.norm_eq_abs, abs_mul, abs_mul, abs_of_pos (show 0 < s/15 by positivity),
        abs_of_pos (show (0:ℝ) < 2/15 by norm_num)]
      nlinarith [mul_le_mul_of_nonneg_left (bend_range (mem hz)) hs.le]
    simpa only [Real.norm_eq_abs] using (convex_Icc (0 : ℝ) 15).norm_image_sub_le_of_norm_derivWithin_le
      (f := acc s) (fun z _ => (deriv z).differentiableAt.differentiableWithinAt) bounded hu ht
  · change prim (acc s) 15 = _
    rw [area]; norm_num [atTime, f]; ring
  · intro t
    unfold acc slope atTime; ring
  · intro t ht
    rw [acc, factor]
    have b : 0 < 1 - atTime t^2 := by
      have z : -1 < atTime t ∧ atTime t < 1 := by
        unfold atTime; constructor <;> linarith [ht.1,ht.2]
      nlinarith [z.1,z.2]
    positivity

lemma cross {c s : ℝ} (g : Angle c s) (lo : 37/10*c ≤ s) (hi : s ≤ 15/4*c) :
    CrossBound (1/4) 15 (sweep c s (1/2) 15 (acc s)) := by
  intro t ht
  let z := atTime t
  have a : 0 ≤ slope z := (slope_range (mem ht)).1
  have b : 0 ≤ acc s t := mul_nonneg (by have := g.hs; positivity) a
  have y : -(1/2*s) + prim (acc s) t = s/2*f z := by rw [area]; unfold z; ring
  simp only [sweep, ramp, zero_mul, add_zero, one_mul, mul_zero, sub_zero, y, abs_mul,
    abs_of_nonneg b, abs_of_pos (mul_pos (by norm_num : (0:ℝ) < 1/2) g.hc)]
  have est := mul_le_mul_of_nonneg_left (ratio (mem ht)) (sq_nonneg c)
  have vel := mul_le_mul_of_nonneg_right (pow_le_pow_left₀
    (by have := g.hc; positivity) lo 2) (sq_nonneg (f z))
  have cap := mul_le_mul_of_nonneg_right hi (mul_nonneg g.hc.le a)
  change 1/2*c * (s/15*slope z) ≤ _
  change c^2 * (2*slope z) ≤ c^2 * (1 + (37/10:ℝ)^2*f z^2) at est
  linarith only [vel, cap, est]

theorem rolling_trip {θ c s l : ℝ} (g : Turn θ c s)
    (lo : 37/10*c ≤ s) (hi : s ≤ 15/4*c)
    (long : Jerk1D.tStar (1-1/2) 1 1 ≤ flank 1 (1/2) (1/2*15/2) l) :
    let H := flank 1 (1/2) (1/2*15/2) l
    ∃ p, Safe 1 1 1 (H+15+H) p ∧ Trip c s 1 l l (H+15+H) p ∧
      Rate θ (1/4) (H+15+H) p ∧ rolling (H+15+H) p := by
  have hv : (0 : ℝ) < 1 := by norm_num
  have hw : (0 : ℝ) < 1/2 := by norm_num
  have k := pulse g.hs (by rw [g.sin]; exact Real.sin_le_one _)
  obtain ⟨p, safe, trip, rate, fwd⟩ := rate_from_pulse g hw (by norm_num) hv hv
    (by norm_num) k (cross g.toAngle lo hi) long long
  exact ⟨p, safe, trip, rate, fun t ht =>
    add_pos_of_pos_of_nonneg (pow_pos (fwd t ht) 2) (sq_nonneg _)⟩

end Trajectories.BlendAstra.Poly
