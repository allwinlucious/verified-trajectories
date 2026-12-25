/- Full-speed corner blends with a trapezoidal turn-rate profile. -/
import Trajectories.Blends.BlendJerk

noncomputable section

namespace Trajectories.BlendJerk

open BlendAstra MeasureTheory intervalIntegral Set
open scoped Real

/-- Slope of the linear ramps for a turn-rate cap `w`. -/
def rampSlope (V w J : ℝ) : ℝ := Real.sqrt ((J / V) ^ 2 - w ^ 4)

def rampTime (w k : ℝ) : ℝ := w / k

/-- One half-turn takes two ramps and a plateau of duration `α / w - rampTime w k`. -/
def halfTime (α w k : ℝ) : ℝ := α / w + rampTime w k

/-- The first turn starts at heading `-α` and ends at heading zero. -/
def halfHeading (α w k : ℝ) (t : ℝ) : ℝ :=
  -α + prim (Position1D.profile w k (halfTime α w k)) t

/-- Twice the x displacement of the first turn. -/
def turnX (V α w k : ℝ) : ℝ :=
  2 * ∫ t in (0)..halfTime α w k, V * Real.cos (halfHeading α w k t)

def jerkZoneTime (V α w k r : ℝ) : ℝ :=
  2 * halfTime α w k + (2 * r * Real.cos α - turnX V α w k) / V

def jerkGap (V α w k : ℝ) : ℝ :=
  2 * halfTime α w k - turnX V α w k / V - (2 * α - 2 * Real.sin α) / w

private lemma prim_deriv {f : ℝ → ℝ} (hf : Continuous f) (t : ℝ) :
    HasDerivAt (prim f) (f t) t :=
  integral_hasDerivAt_right (hf.intervalIntegrable 0 t)
    hf.aestronglyMeasurable.stronglyMeasurableAtFilter hf.continuousAt

private lemma half_deriv (α w k t : ℝ) :
    HasDerivAt (halfHeading α w k) (Position1D.profile w k (halfTime α w k) t) t :=
  (prim_deriv (Position1D.profile_continuous ..) t).const_add _

private lemma half_cont (α w k : ℝ) : Continuous (halfHeading α w k) :=
  continuous_iff_continuousAt.mpr fun t => (half_deriv α w k t).continuousAt

section Profile

variable {α V A J w k : ℝ}

private lemma long_enough (hw : 0 < w) (hfit : w * rampTime w k ≤ α) :
    2 * rampTime w k ≤ halfTime α w k := by
  have := (le_div_iff₀ hw).2 (by simpa only [mul_comm] using hfit)
  unfold halfTime
  linarith

private lemma turn_area (hw : 0 < w) (hk : 0 < k) (hfit : w * rampTime w k ≤ α) :
    prim (Position1D.profile w k (halfTime α w k)) (halfTime α w k) = α := by
  rw [prim, Position1D.integral_profile_long hw hk (long_enough hw hfit)]
  unfold halfTime rampTime
  field_simp
  ring

private lemma profile_range {H t : ℝ} (hw : 0 ≤ w) (hk : 0 ≤ k) (ht : t ∈ Icc 0 H) :
    Position1D.profile w k H t ∈ Icc 0 w :=
  ⟨le_min hw (le_min (mul_nonneg hk ht.1) (mul_nonneg hk (sub_nonneg.mpr ht.2))),
    min_le_left ..⟩

private lemma half_range (hw : 0 < w) (hk : 0 < k) (hfit : w * rampTime w k ≤ α)
    {t : ℝ} (ht : t ∈ Icc 0 (halfTime α w k)) : halfHeading α w k t ∈ Icc (-α) 0 := by
  have hnon {a b : ℝ} (ha : 0 ≤ a) (hb : b ≤ halfTime α w k) (hab : a ≤ b) :
      0 ≤ ∫ z in a..b, Position1D.profile w k (halfTime α w k) z :=
    integral_nonneg hab fun z hz => (profile_range hw.le hk.le ⟨ha.trans hz.1, hz.2.trans hb⟩).1
  have h₁ := hnon le_rfl ht.2 ht.1
  have h₂ := hnon ht.1 le_rfl ht.2
  rw [← prim_step (Position1D.profile_continuous ..), turn_area hw hk hfit] at h₂
  exact ⟨le_add_of_nonneg_right h₁, by unfold halfHeading; linarith⟩

private lemma cos_half_bounds (hα : 0 ≤ α) (hπ : α ≤ π / 2)
    {φ : ℝ} (hφ : φ ∈ Icc (-α) 0) : Real.cos α ≤ Real.cos φ ∧ Real.cos φ ≤ 1 := by
  refine ⟨?_, Real.cos_le_one _⟩
  rw [← Real.cos_neg φ]
  exact Real.cos_le_cos_of_nonneg_of_le_pi (neg_nonneg.mpr hφ.2) (by linarith) (neg_le.mpr hφ.1)

private lemma sin_half_bounds (hπ : α ≤ π / 2)
    {φ : ℝ} (hφ : φ ∈ Icc (-α) 0) : -Real.sin α ≤ Real.sin φ ∧ Real.sin φ ≤ 0 := by
  have h₁ := Real.sin_le_sin_of_le_of_le_pi_div_two
    (x := -α) (y := φ) (by linarith) (by linarith [hφ.2, Real.pi_pos]) hφ.1
  have h₂ := Real.sin_le_sin_of_le_of_le_pi_div_two
    (x := φ) (y := 0) (by linarith [hφ.1]) (by positivity) hφ.2
  simpa only [Real.sin_neg, Real.sin_zero] using And.intro h₁ h₂

private def rollingPath (V x y : ℝ) (φ q : ℝ → ℝ) : Path :=
  ⟨⟨fun t => x + prim (fun u => V * Real.cos (φ u)) t, fun t => V * Real.cos (φ t),
      fun t => V * (-(Real.sin (φ t)) * q t)⟩,
   ⟨fun t => y + prim (fun u => V * Real.sin (φ u)) t, fun t => V * Real.sin (φ t),
      fun t => V * (Real.cos (φ t) * q t)⟩⟩

private lemma rolling_kin {H x y : ℝ} {φ q : ℝ → ℝ}
    (hq : Continuous q) (hφ : ∀ t, HasDerivAt φ (q t) t) (h₀ : q 0 = 0) (hH : q H = 0) :
    Kinematics H (rollingPath V x y φ q).x ∧ Kinematics H (rollingPath V x y φ q).y := by
  have hc : Continuous φ := continuous_iff_continuousAt.mpr fun t => (hφ t).continuousAt
  have mk {p v a : ℝ → ℝ} {z : ℝ} (hp : p = fun t => z + prim v t)
      (hv : Continuous v) (ha : Continuous a) (hd : ∀ t, HasDerivAt v (a t) t)
      (ha₀ : a 0 = 0) (haH : a H = 0) : Kinematics H ⟨p, v, a⟩ := by
    refine ⟨ha.continuousOn, hv.continuousOn, ?_, ?_, ha₀, haH⟩
    · intro u _ t _
      simp only [hp, add_sub_add_left_eq_sub]
      exact prim_step hv u t
    · intro u _ t _
      exact (integral_eq_sub_of_hasDerivAt (fun z _ => hd z) (ha.intervalIntegrable u t)).symm
  constructor
  · exact mk rfl ((Real.continuous_cos.comp hc).const_mul _)
      (((Real.continuous_sin.comp hc).neg.mul hq).const_mul _)
      (fun t => (hφ t).cos.const_mul _) (by simp [h₀]) (by simp [hH])
  · exact mk rfl ((Real.continuous_sin.comp hc).const_mul _)
      (((Real.continuous_cos.comp hc).mul hq).const_mul _)
      (fun t => (hφ t).sin.const_mul _) (by simp [h₀]) (by simp [hH])

private lemma rolling_speed (x y : ℝ) (φ q : ℝ → ℝ) (t : ℝ) :
    (rollingPath V x y φ q).x.v t ^ 2 + (rollingPath V x y φ q).y.v t ^ 2 = V ^ 2 := by
  unfold rollingPath
  dsimp only
  linear_combination V ^ 2 * Real.cos_sq_add_sin_sq (φ t)

private lemma rolling_accel (x y : ℝ) (φ q : ℝ → ℝ) (t : ℝ) :
    (rollingPath V x y φ q).x.a t ^ 2 + (rollingPath V x y φ q).y.a t ^ 2 = (V * q t) ^ 2 := by
  unfold rollingPath
  dsimp only
  linear_combination (V * q t) ^ 2 * Real.cos_sq_add_sin_sq (φ t)

/-- The Cartesian jerk on an interval where the angular velocity is affine. -/
private lemma affine_jerk {a b m d : ℝ} {φ q : ℝ → ℝ} (x y : ℝ)
    (hJ : 0 ≤ J) (hm : m ^ 2 ≤ k ^ 2)
    (hj : V ^ 2 * (k ^ 2 + w ^ 4) ≤ J ^ 2) (hφ : ∀ t, HasDerivAt φ (q t) t)
    (hq : ∀ t ∈ Icc a b, q t ∈ Icc 0 w)
    (haff : ∀ t ∈ Icc a b, q t = m * t + d)
    {u t : ℝ} (hu : u ∈ Icc a b) (ht : t ∈ Icc a b) :
    delta (frame (rollingPath V x y φ q) t) (frame (rollingPath V x y φ q) u) ≤
      (J * |t - u|) ^ 2 := by
  let p := rollingPath V x y φ q
  let acc (z : ℝ) : ℂ := ⟨p.x.a z, p.y.a z⟩
  let dx (z : ℝ) := V * (-(Real.cos (φ z) * q z) * q z + (-Real.sin (φ z)) * m)
  let dy (z : ℝ) := V * ((-Real.sin (φ z) * q z) * q z + Real.cos (φ z) * m)
  have deriv_acc (z : ℝ) (hz : z ∈ Icc a b) :
      HasDerivWithinAt acc (⟨dx z, dy z⟩ : ℂ) (Icc a b) z := by
    have dq : HasDerivWithinAt q m (Icc a b) z :=
      (((hasDerivAt_id z).const_mul m).add_const d).hasDerivWithinAt.congr haff (haff z hz)
        |>.congr_deriv (by simp)
    have cx := ((hφ z).sin.neg.hasDerivWithinAt.mul dq).const_mul V
    have cy := ((hφ z).cos.hasDerivWithinAt.mul dq).const_mul V
    have both := cx.hasFDerivWithinAt.prodMk cy.hasFDerivWithinAt
    have hd := Complex.equivRealProdCLM.symm.hasFDerivAt.comp_hasFDerivWithinAt z both
    convert hd.hasDerivWithinAt using 1
    · funext u
      apply Complex.ext <;> simp [acc, p, rollingPath, Function.comp_apply,
        Complex.equivRealProdCLM_symm_apply_re, Complex.equivRealProdCLM_symm_apply_im]
    · apply Complex.ext <;> simp [dx, dy, ContinuousLinearMap.comp_apply, ContinuousLinearMap.prod_apply,
        Complex.equivRealProdCLM_symm_apply_re,
        Complex.equivRealProdCLM_symm_apply_im]
  have bounded (z : ℝ) (hz : z ∈ Icc a b) : ‖(⟨dx z, dy z⟩ : ℂ)‖ ≤ J := by
    apply le_of_sq_le_sq _ hJ
    rw [Complex.sq_norm, Complex.normSq_apply]
    change dx z * dx z + dy z * dy z ≤ _
    have eq : dx z * dx z + dy z * dy z = V ^ 2 * (m ^ 2 + q z ^ 4) := by
      dsimp [dx, dy]
      linear_combination (V ^ 2 * (m ^ 2 + q z ^ 4)) * Real.cos_sq_add_sin_sq (φ z)
    rw [eq]
    exact (mul_le_mul_of_nonneg_left
      (add_le_add hm (pow_le_pow_left₀ (hq z hz).1 (hq z hz).2 4)) (sq_nonneg V)).trans hj
  have bound := (convex_Icc a b).norm_image_sub_le_of_norm_hasDerivWithin_le deriv_acc bounded hu ht
  rw [Real.norm_eq_abs] at bound
  have sq := pow_le_pow_left₀ (norm_nonneg _) bound 2
  rw [Complex.sq_norm, Complex.normSq_apply] at sq
  simpa [acc, p, delta, frame, pow_two] using sq

private lemma jerk_across {p : Path} {a b c : ℝ} (hJ : 0 ≤ J) (hab : a ≤ b) (hbc : b ≤ c)
    (l : ∀ u ∈ Icc a b, ∀ t ∈ Icc a b, delta (frame p t) (frame p u) ≤ (J * |t-u|)^2)
    (r : ∀ u ∈ Icc b c, ∀ t ∈ Icc b c, delta (frame p t) (frame p u) ≤ (J * |t-u|)^2) :
    ∀ u ∈ Icc a c, ∀ t ∈ Icc a c, delta (frame p t) (frame p u) ≤ (J * |t-u|)^2 := by
  have ordered (u t : ℝ) (hu : a ≤ u) (ht : t ≤ c) (hut : u ≤ t) :
      delta (frame p t) (frame p u) ≤ (J * |t-u|)^2 := by
    if h : t ≤ b then
      exact l u ⟨hu, hut.trans h⟩ t ⟨hu.trans hut, h⟩
    else if h' : b ≤ u then
      exact r u ⟨h', hut.trans ht⟩ t ⟨h'.trans hut, ht⟩
    else
      have hub : 0 ≤ b-u := sub_nonneg.mpr (le_of_not_ge h')
      have hbt : 0 ≤ t-b := sub_nonneg.mpr (le_of_not_ge h)
      have hl := l u ⟨hu, le_of_not_ge h'⟩ b ⟨hab, le_rfl⟩
      have hr := r b ⟨le_rfl, hbc⟩ t ⟨le_of_not_ge h, ht⟩
      rw [abs_of_nonneg hub] at hl
      rw [abs_of_nonneg hbt] at hr
      have sum := plane_triangle (mul_nonneg hJ hbt) (mul_nonneg hJ hub) hr hl
      convert sum using 1
      · unfold delta
        ring
      · rw [abs_of_nonneg (sub_nonneg.mpr hut)]
        ring
  intro u hu t ht
  rcases le_total u t with h | h
  · exact ordered u t hu.1 ht.2 h
  · have h' := ordered t u ht.1 hu.2 h
    rw [abs_sub_comm] at h'
    convert h' using 1
    unfold delta
    ring

private lemma half_jerk (x y : ℝ) (hw : 0 < w) (hk : 0 < k) (hJ : 0 ≤ J)
    (hfit : w * rampTime w k ≤ α) (hj : V ^ 2 * (k ^ 2 + w ^ 4) ≤ J ^ 2) :
    let H := halfTime α w k
    let p := rollingPath V x y (halfHeading α w k) (Position1D.profile w k H)
    ∀ u ∈ Icc 0 H, ∀ t ∈ Icc 0 H, delta (frame p t) (frame p u) ≤ (J * |t-u|)^2 := by
  let H := halfTime α w k
  let τ := rampTime w k
  have hτ : 0 ≤ τ := div_nonneg hw.le hk.le
  have hτk : k * τ = w := by dsimp [τ, rampTime]; field_simp
  have htau : τ ≤ H - τ := by linarith [long_enough hw hfit]
  have hlast : H - τ ≤ H := sub_le_self _ hτ
  have dp := half_deriv α w k
  have range {a b : ℝ} (ha : 0 ≤ a) (hb : b ≤ H) (t : ℝ) (ht : t ∈ Icc a b) :=
    profile_range hw.le hk.le (show t ∈ Icc 0 H from ⟨ha.trans ht.1, ht.2.trans hb⟩)
  apply jerk_across hJ (hτ.trans htau) hlast
  · apply jerk_across hJ hτ htau
    · intro u hu t ht
      apply affine_jerk (m := k) (d := 0) x y hJ le_rfl hj dp
        (range le_rfl (htau.trans hlast)) _ hu ht
      intro z hz
      have h₁ := mul_le_mul_of_nonneg_left hz.2 hk.le
      have h₂ : k * z ≤ k * (H-z) := mul_le_mul_of_nonneg_left (by linarith [hz.2]) hk.le
      change Position1D.profile w k H z = _
      rw [Position1D.profile, min_eq_left h₂, min_eq_right (h₁.trans_eq hτk), add_zero]
    · intro u hu t ht
      apply affine_jerk (m := 0) (d := w) x y hJ (by simpa using sq_nonneg k) hj dp
        (range hτ hlast) _ hu ht
      intro z hz
      have h₁ := mul_le_mul_of_nonneg_left hz.1 hk.le
      have h₂ : k * τ ≤ k * (H-z) := mul_le_mul_of_nonneg_left (by linarith [hz.2]) hk.le
      change Position1D.profile w k H z = _
      rw [Position1D.profile, min_eq_left (le_min (hτk.symm.trans_le h₁) (hτk.symm.trans_le h₂)),
        zero_mul, zero_add]
  · intro u hu t ht
    apply affine_jerk (m := -k) (d := k * H) x y hJ (by rw [neg_sq]) hj dp
      (range (hτ.trans htau) le_rfl) _ hu ht
    intro z hz
    have h₁ : k * (H-z) ≤ k * τ := mul_le_mul_of_nonneg_left (by linarith [hz.1]) hk.le
    have h₂ : k * (H-z) ≤ k * z := mul_le_mul_of_nonneg_left (by linarith [hz.1]) hk.le
    rw [Position1D.profile, min_eq_right h₂, min_eq_right (h₁.trans_eq hτk)]
    ring

end Profile

section Geometry

variable {α V A J w k r L M : ℝ}

private def diskFrame (c s L M r : ℝ) (z : Frame) : Prop :=
  z.x ^ 2 + z.y ^ 2 ≤ r ^ 2 ∨
    (∃ d ∈ Icc 0 L, z.x = -d * c ∧ z.y = d * s) ∨
    (∃ d ∈ Icc 0 M, z.x = d * c ∧ z.y = d * s)

private def forwardCruise (V : ℝ) (z : Frame) : Prop :=
  z.vx ^ 2 + z.vy ^ 2 = V ^ 2 ∧ 0 < z.vx

private def cruisePath (x y vx vy : ℝ) : Path :=
  ⟨⟨fun t => x + vx*t, fun _ => vx, fun _ => 0⟩,
   ⟨fun t => y + vy*t, fun _ => vy, fun _ => 0⟩⟩

private lemma cruise_via {P : Frame → Prop} {x y vx vy H : ℝ}
    (hH : 0 ≤ H) (hv : vx ^ 2 + vy ^ 2 = V ^ 2)
    (hy : ∀ t ∈ Icc 0 H, 0 < y + vy*t)
    (ok : ∀ t ∈ Icc 0 H, P ⟨x+vx*t, y+vy*t, vx, vy, 0, 0⟩) :
    Via V A J P H ⟨x, y, vx, vy, 0, 0⟩ ⟨x+vx*H, y+vy*H, vx, vy, 0, 0⟩ := by
  have kin (z v : ℝ) : Kinematics H ⟨fun t => z + v*t, fun _ => v, fun _ => 0⟩ := by
    refine ⟨continuousOn_const, continuousOn_const, ?_, ?_, rfl, rfl⟩
    · intro u _ t _
      simp [intervalIntegral.integral_const]
      ring
    · intro u _ t _
      simp
  refine ⟨cruisePath x y vx vy, ⟨hH, kin x vx, kin y vy, fun _ _ => hv.le,
    fun _ _ => by simp [cruisePath, sq_nonneg], fun _ _ _ _ => by simp [cruisePath, sq_nonneg],
    fun t ht => Or.inr (hy t ht).ne'⟩, ?_, rfl, ok⟩
  simp [cruisePath, frame]

private lemma leg_via {c s d e b : ℝ} {P : Frame → Prop}
    (hV : 0 < V) (hs : 0 < s) (hunit : c ^ 2 + s ^ 2 = 1) (hb : b = V ∨ b = -V)
    (hd : 0 < d) (he : 0 < e) (hH : 0 ≤ (e-d)/b)
    (ok : ∀ z ∈ Icc (min d e) (max d e), P (ray c s z b)) :
    Via V A J P ((e-d)/b) (ray c s d b) (ray c s e b) := by
  have hb₀ : b ≠ 0 := by rcases hb with rfl | rfl <;> simp [hV.ne']
  have hend : b * ((e-d)/b) = e-d := by field_simp
  have hrange (t : ℝ) (ht : t ∈ Icc 0 ((e-d)/b)) :
      d + b*t ∈ Icc (min d e) (max d e) := by
    rcases hb with rfl | rfl
    · have h₁ := mul_nonneg hV.le ht.1
      have h₂ := mul_le_mul_of_nonneg_left ht.2 hV.le
      exact ⟨by linarith [min_le_left d e], by linarith [le_max_right d e]⟩
    · have h₁ := mul_nonpos_of_nonpos_of_nonneg (neg_nonpos.mpr hV.le) ht.1
      have h₂ := mul_le_mul_of_nonpos_left ht.2 (neg_nonpos.mpr hV.le)
      exact ⟨by linarith [min_le_right d e], by linarith [le_max_left d e]⟩
  have hv : (c*b)^2 + (s*b)^2 = V^2 := by
    have hbSq : b^2 = V^2 := by
      rcases hb with e | e
      · rw [e]
      · rw [e, neg_sq]
    linear_combination b^2 * hunit + hbSq
  have endFrame :
      (⟨c*d+c*b*((e-d)/b), s*d+s*b*((e-d)/b), c*b, s*b, 0, 0⟩ : Frame) = ray c s e b := by
    simp [ray, Frame.mk.injEq, mul_assoc, hend]
    constructor <;> ring
  rw [← endFrame]
  refine cruise_via hH hv (fun t ht => ?_) (fun t ht => ?_)
  · rw [show s*d+s*b*t = s*(d+b*t) by ring]
    exact mul_pos hs ((lt_min hd he).trans_le (hrange t ht).1)
  · convert ok _ (hrange t ht) using 1
    simp [ray, Frame.mk.injEq]
    constructor <;> ring

private lemma half_box
    (hα : 0 ≤ α) (hπ : α ≤ π / 2) (hV : 0 < V) (hw : 0 < w) (hk : 0 < k)
    (hfit : w * rampTime w k ≤ α)
    (hr : V * halfTime α w k < r * Real.cos α) (hr' : V * halfTime α w k < r)
    (hs : 0 < Real.sin α) (hc : 0 < Real.cos α)
    {t : ℝ} (ht : t ∈ Icc 0 (halfTime α w k)) :
    let p := rollingPath V (-r * Real.cos α) (r * Real.sin α)
      (halfHeading α w k) (Position1D.profile w k (halfTime α w k))
    p.x.x t ∈ Icc (-r * Real.cos α) 0 ∧ p.y.x t ∈ Ioc 0 (r * Real.sin α) := by
  let φ := halfHeading α w k
  let f (z : ℝ) := V * Real.cos (φ z)
  let g (z : ℝ) := V * Real.sin (φ z)
  have fcont : Continuous f := (Real.continuous_cos.comp (half_cont α w k)).const_mul _
  have gcont : Continuous g := (Real.continuous_sin.comp (half_cont α w k)).const_mul _
  have hb (z : ℝ) (hz : z ∈ Icc 0 t) := half_range hw hk hfit (show z ∈ Icc 0 (halfTime α w k)
    from ⟨hz.1, hz.2.trans ht.2⟩)
  have f₁ : 0 ≤ prim f t := integral_nonneg ht.1 fun z hz =>
    mul_nonneg hV.le (hc.le.trans (cos_half_bounds hα hπ (hb z hz)).1)
  have f₂ : prim f t ≤ V*t := by
    calc
      _ ≤ ∫ _ in (0)..t, V := integral_mono_on ht.1 (fcont.intervalIntegrable ..)
        (intervalIntegrable_const) (fun z hz =>
          mul_le_of_le_one_right hV.le (cos_half_bounds hα hπ (hb z hz)).2)
      _ = _ := by simp [mul_comm]
  have g₁ : -(V * Real.sin α)*t ≤ prim g t := by
    calc
      _ = ∫ _ in (0)..t, -(V * Real.sin α) := by simp; ring
      _ ≤ _ := integral_mono_on ht.1 intervalIntegrable_const (gcont.intervalIntegrable ..)
        (fun z hz => by
          rw [← mul_neg]
          exact mul_le_mul_of_nonneg_left (sin_half_bounds hπ (hb z hz)).1 hV.le)
  have g₂ : prim g t ≤ 0 := by
    simpa [prim, intervalIntegral.integral_const] using integral_mono_on (μ := volume) (g := fun _ => 0) ht.1
      (gcont.intervalIntegrable ..) intervalIntegrable_const
      (fun z hz => mul_nonpos_of_nonneg_of_nonpos hV.le (sin_half_bounds hπ (hb z hz)).2)
  have hxt := (mul_le_mul_of_nonneg_left ht.2 hV.le).trans_lt hr
  have hyt := mul_lt_mul_of_pos_right ((mul_le_mul_of_nonneg_left ht.2 hV.le).trans_lt hr') hs
  change -r * Real.cos α + prim f t ∈ Icc _ _ ∧ r * Real.sin α + prim g t ∈ Ioc _ _
  exact ⟨⟨by linarith, by linarith⟩, ⟨by linarith, by linarith⟩⟩

set_option maxHeartbeats 800000 in
private theorem full_speed_zone
    (hθ : 0 < 2*α) (hπ : 2*α < π) (hV : 0 < V) (hw : 0 < w) (hk : 0 < k) (hJ : 0 ≤ J)
    (hfit : w * rampTime w k ≤ α) (hA : V*w ≤ A) (hj : V^2*(k^2+w^4) ≤ J^2)
    (hr : V * halfTime α w k < r * Real.cos α) (hL : r ≤ L) (hM : r ≤ M) :
    let c := Real.cos α
    let s := Real.sin α
    let T := (L+M-2*r)/V + jerkZoneTime V α w k r
    ∃ p, Safe V A J T p ∧ Trip c s V L M T p ∧ Disk c s L M r T p ∧
      ∀ t ∈ Icc 0 T, forwardCruise V (frame p t) := by
  let c := Real.cos α
  let s := Real.sin α
  let H := halfTime α w k
  let q := Position1D.profile w k H
  let φ := halfHeading α w k
  let p := rollingPath V (-r*c) (r*s) φ q
  let X := p.x.x H
  let Y := p.y.x H
  let P (z : Frame) := diskFrame c s L M r z ∧ forwardCruise V z
  have g : Angle c s := by simpa [c, s] using angle_of_turn hθ hπ
  have hH : 0 ≤ H := (mul_nonneg (by norm_num) (div_nonneg hw.le hk.le)).trans
    (long_enough hw hfit)
  have hr₀ : 0 < r := by
    have := (mul_nonneg hV.le hH).trans_lt hr
    exact pos_of_mul_pos_left this g.hc.le
  have hr' : V * H < r := hr.trans_le (mul_le_of_le_one_right hr₀.le (Real.cos_le_one _))
  have box (t : ℝ) (ht : t ∈ Icc 0 H) :
      p.x.x t ∈ Icc (-r*c) 0 ∧ p.y.x t ∈ Ioc 0 (r*s) :=
    half_box (by linarith) (by linarith) hV hw hk hfit hr hr' g.hs g.hc ht
  have hx : X ≤ 0 := (box H ⟨hH, le_rfl⟩).1.2
  have hy : 0 < Y := (box H ⟨hH, le_rfl⟩).2.1
  have q₀ : q 0 = 0 := by simp [q, Position1D.profile, min_eq_left (mul_nonneg hk.le hH), hw.le]
  have qH : q H = 0 := by simp [q, Position1D.profile, min_eq_right (mul_nonneg hk.le hH), hw.le]
  have φ₀ : φ 0 = -α := by simp [φ, halfHeading, prim_zero]
  have φH : φ H = 0 := by simp [φ, halfHeading, H, turn_area hw hk hfit]
  have p₀ : frame p 0 = ray (-c) s r (-V) := by
    simp [p, frame, ray, rollingPath, prim_zero, q₀, φ₀, c, s, mul_comm]
  have pH : frame p H = ⟨X, Y, V, 0, 0, 0⟩ := by
    simp [frame, X, Y, p, rollingPath, qH, φH]
  have mr₀ : frame (mirror H p) 0 = ⟨-X, Y, V, 0, 0, 0⟩ := by
    simpa [frame, mirror, X, Y, Frame.mk.injEq] using pH
  have mrH : frame (mirror H p) H = ray c s r V := by
    simp [frame, mirror, ray, p, rollingPath, prim_zero, q₀, φ₀, c, s, mul_comm]
  have ks := rolling_kin (V := V) (x := -r*c) (y := r*s)
    (Position1D.profile_continuous w k H) (half_deriv α w k) q₀ qH
  have speed t : p.x.v t ^ 2 + p.y.v t ^ 2 = V ^ 2 := rolling_speed (-r*c) (r*s) φ q t
  have safe : Safe V A J H p := by
    refine ⟨hH, ks.1, ks.2, fun t _ => (speed t).le, ?_, half_jerk (-r*c) (r*s) hw hk hJ hfit hj,
      fun t ht => Or.inr (box t ht).2.1.ne'⟩
    intro t ht
    change (rollingPath V (-r*c) (r*s) φ q).x.a t ^ 2 +
      (rollingPath V (-r*c) (r*s) φ q).y.a t ^ 2 ≤ _
    rw [rolling_accel]
    have hq := profile_range hw.le hk.le ht
    exact pow_le_pow_left₀ (mul_nonneg hV.le hq.1) ((mul_le_mul_of_nonneg_left hq.2 hV.le).trans hA) 2
  have inside (t : ℝ) (ht : t ∈ Icc 0 H) : p.x.x t ^ 2 + p.y.x t ^ 2 ≤ r ^ 2 := by
    obtain ⟨⟨lo, hi⟩, ⟨lo', hi'⟩⟩ := box t ht
    have xSq : p.x.x t ^ 2 ≤ (r*c)^2 := sq_le_sq' (by linarith) (hi.trans (mul_nonneg hr₀.le g.hc.le))
    have ySq : p.y.x t ^ 2 ≤ (r*s)^2 := sq_le_sq'
      ((neg_nonpos.mpr (mul_nonneg hr₀.le g.hs.le)).trans lo'.le) hi'
    nlinarith [g.unit, congrArg (fun z => r^2*z) g.unit]
  have fwd (t : ℝ) (ht : t ∈ Icc 0 H) : 0 < p.x.v t :=
    mul_pos hV (g.hc.trans_le (cos_half_bounds (by linarith) (by linarith)
      (half_range hw hk hfit ht)).1)
  have first : Via V A J P H (ray (-c) s r (-V)) ⟨X, Y, V, 0, 0, 0⟩ :=
    ⟨p, safe, p₀, pH, fun t ht => ⟨Or.inl (inside t ht), speed t, fwd t ht⟩⟩
  have second : Via V A J P H ⟨-X, Y, V, 0, 0, 0⟩ (ray c s r V) := by
    refine ⟨mirror H p, mirror_safe safe, mr₀, mrH, fun t ht => ⟨Or.inl ?_, ?_, fwd _ (rev_mem ht)⟩⟩
    · simpa [frame, mirror] using inside _ (rev_mem ht)
    · simpa [frame, mirror] using speed (H-t)
  let D := (-X-X)/V
  have mid : Via V A J P D ⟨X, Y, V, 0, 0, 0⟩ ⟨-X, Y, V, 0, 0, 0⟩ := by
    have endX : X + V*D = -X := by dsimp [D]; field_simp; ring
    have hD : 0 ≤ D := div_nonneg (by linarith) hV.le
    have m := cruise_via (V := V) (A := A) (J := J) (P := P) (x := X) (y := Y)
      (vx := V) (vy := 0) hD (by ring) (fun t _ => by simpa using hy)
    simp only [zero_mul, add_zero, endX] at m
    apply m
    intro t ht
    have lob : X ≤ X+V*t := by nlinarith [mul_nonneg hV.le ht.1]
    have hib : X+V*t ≤ -X := by
      linarith [mul_le_mul_of_nonneg_left ht.2 hV.le]
    have sqx : (X+V*t)^2 ≤ X^2 := by
      rw [← neg_sq X]
      exact sq_le_sq' (by linarith) hib
    exact ⟨Or.inl (by linarith [inside H ⟨hH, le_rfl⟩]),
      by simpa [forwardCruise] using hV⟩
  have inTime : (r-L)/(-V) = (L-r)/V := by ring
  have inbound : Via V A J P ((L-r)/V) (ray (-c) s L (-V)) (ray (-c) s r (-V)) := by
    rw [← inTime]
    refine leg_via hV g.hs (by simpa using g.unit) (Or.inr rfl)
      (hr₀.trans_le hL) hr₀ (by rw [inTime]; positivity) ?_
    intro z hz
    rw [min_eq_right hL, max_eq_left hL] at hz
    refine ⟨Or.inr (Or.inl ⟨z, ⟨hr₀.le.trans hz.1, hz.2⟩, by simp [ray, mul_comm], by simp [ray, mul_comm]⟩), ?_⟩
    exact ⟨by simp [ray]; nlinarith [congrArg (fun a => V^2*a) g.unit],
      by simpa [ray] using mul_pos g.hc hV⟩
  have outbound : Via V A J P ((M-r)/V) (ray c s r V) (ray c s M V) := by
    refine leg_via hV g.hs g.unit (Or.inl rfl) hr₀ (hr₀.trans_le hM) (by positivity) ?_
    intro z hz
    rw [min_eq_left hM, max_eq_right hM] at hz
    refine ⟨Or.inr (Or.inr ⟨z, ⟨hr₀.le.trans hz.1, hz.2⟩, by simp [ray, mul_comm], by simp [ray, mul_comm]⟩), ?_⟩
    exact ⟨by simp [ray]; nlinarith [congrArg (fun a => V^2*a) g.unit], mul_pos g.hc hV⟩
  have join := (((inbound.append hJ first).append hJ mid).append hJ second).append hJ outbound
  have duration : (L-r)/V + H + D + H + (M-r)/V =
      (L+M-2*r)/V + jerkZoneTime V α w k r := by
    dsimp [D, X, p, rollingPath, prim, H, φ, jerkZoneTime, turnX, c]
    ring
  rw [duration] at join
  obtain ⟨z, hz, trip, ok⟩ := join.trip
  exact ⟨z, hz, trip, fun t ht => (ok t ht).1, fun t ht => (ok t ht).2⟩

end Geometry

private lemma slope_budget {V w J : ℝ} (hV : 0 < V) (hJ : V * w^2 < J) :
    0 < rampSlope V w J ∧ V^2 * ((rampSlope V w J)^2 + w^4) = J^2 := by
  have h : w^2 < J/V := (lt_div_iff₀ hV).mpr (by simpa [mul_comm] using hJ)
  have diff : 0 < (J/V)^2 - w^4 := by
    have := mul_pos (sub_pos.mpr h) (show 0 < J/V + w^2 by linarith [sq_nonneg w])
    nlinarith
  refine ⟨Real.sqrt_pos.mpr diff, ?_⟩
  rw [rampSlope, Real.sq_sqrt diff.le]
  field_simp
  ring

private lemma accel_cap {V A : ℝ} (hV : 0 < V) :
    V * (A/V) = A ∧ V * (A/V)^2 = A^2/V := by
  constructor <;> field_simp

/-- A full-speed trip enters at radius `r`, makes two half-turns with a horizontal
cruise between them, and exits at radius `r`. The horizontal half-chord exceeds
the length `(V²/A) * (θ/2) + V * τ` of either half-turn. -/
theorem jerkZone_upper {θ V A J L M r : ℝ}
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J)
    (hbudget : A^2/V < J)
    (hfit : (A/V) * rampTime (A/V) (rampSlope V (A/V) J) ≤ θ/2)
    (hr : V * halfTime (θ/2) (A/V) (rampSlope V (A/V) J) < r * Real.cos (θ/2))
    (hL : r ≤ L) (hM : r ≤ M) :
    (L+M-2*r)/V + jerkZoneTime V (θ/2) (A/V) (rampSlope V (A/V) J) r ∈
      times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L M
        (Disk (Real.cos (θ/2)) (Real.sin (θ/2)) L M r) := by
  have cap := accel_cap (A := A) hV
  obtain ⟨hk, hj⟩ := slope_budget hV (cap.2 ▸ hbudget)
  obtain ⟨p, safe, trip, disk, _⟩ :=
    full_speed_zone (by linarith : 0 < 2*(θ/2)) (by linarith : 2*(θ/2) < π)
      hV (div_pos hA hV) hk hJ.le hfit cap.1.le hj.le hr hL hM
  exact ⟨p, safe, trip, disk⟩

/-- The calibration bounds every feasible time, and the explicit upper
endpoint is itself feasible. The infimum is bracketed without an attainment assumption. -/
theorem jerkZone_bracket2 {θ V A J L M r : ℝ}
    (hθ : 0 < θ) (hπ : θ < π) (hc : 1 / 2 ≤ Real.cos (θ/2))
    (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) (hbudget : A^2/V < J)
    (hfit : (A/V) * rampTime (A/V) (rampSlope V (A/V) J) ≤ θ/2)
    (hr : V * halfTime (θ/2) (A/V) (rampSlope V (A/V) J) < r * Real.cos (θ/2))
    (hL : r ≤ L) (hM : r ≤ M) :
    let S := times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L M
      (Disk (Real.cos (θ/2)) (Real.sin (θ/2)) L M r)
    let low := BlendZone.zoneTime V A θ r L M
    let up := low + jerkGap V (θ/2) (A/V) (rampSlope V (A/V) J)
    low ∈ lowerBounds S ∧ sInf S ∈ Icc low up ∧ up ∈ S := by
  let w := A/V
  let k := rampSlope V w J
  have cap := accel_cap (A := A) hV
  have hk := (slope_budget hV (cap.2 ▸ hbudget)).1
  have hH : 0 ≤ halfTime (θ/2) w k :=
    (mul_nonneg (by norm_num) (div_nonneg (div_nonneg hA.le hV.le) hk.le)).trans
      (long_enough (div_pos hA hV) hfit)
  have hr₀ : 0 ≤ r :=
    (pos_of_mul_pos_left ((mul_nonneg hV.le hH).trans_lt hr) (angle_of_turn hθ hπ).hc.le).le
  have lo : BlendZone.zoneTime V A θ r L M ∈ lowerBounds
      (times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L M
        (Disk (Real.cos (θ/2)) (Real.sin (θ/2)) L M r)) := by
    intro t ht
    obtain ⟨p, safe, trip, disk⟩ := ht
    exact jerkZone_lower hθ hπ hc hV hA hr₀ (le_min hL hM) safe trip disk
  have eq : BlendZone.zoneTime V A θ r L M + jerkGap V (θ/2) w k =
      (L+M-2*r)/V + jerkZoneTime V (θ/2) w k r := by
    unfold BlendZone.zoneTime jerkGap jerkZoneTime w
    rw [div_div_eq_mul_div]
    ring
  have up : BlendZone.zoneTime V A θ r L M + jerkGap V (θ/2) w k ∈
      times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L M
        (Disk (Real.cos (θ/2)) (Real.sin (θ/2)) L M r) := by
    rw [eq]
    exact jerkZone_upper hθ hπ hV hA hJ hbudget hfit hr hL hM
  exact ⟨lo, ⟨le_csInf ⟨_, up⟩ lo, csInf_le ⟨_, lo⟩ up⟩, up⟩

private lemma half_reflect {α w k t : ℝ} (hw : 0 < w) (hk : 0 < k)
    (hfit : w * rampTime w k ≤ α) :
    let H := halfTime α w k
    halfHeading α w k (H-t) = -α - halfHeading α w k t := by
  let H := halfTime α w k
  let q := Position1D.profile w k H
  have symm (u : ℝ) : q (H-u) = q u := by simp [q, Position1D.profile, min_comm]
  have rev : (∫ u in (0)..t, q u) = ∫ u in H-t..H, q u := by
    rw [← integral_congr (fun u _ => symm u), integral_comp_sub_left, sub_zero]
  have step := prim_step (Position1D.profile_continuous w k H) (H-t) H
  rw [← rev, turn_area hw hk hfit] at step
  change -α + prim q (H-t) = -α - (-α + prim q t)
  change α - prim q (H-t) = prim q t at step
  linarith only [step]

private lemma cos_pair {a b : ℝ} (ha : 0 ≤ a) (hb : 0 ≤ b) (h : a+b ≤ π/2) :
    1 + Real.cos (a+b) ≤ Real.cos a + Real.cos b := by
  have aux {x : ℝ} (hx : x ∈ Icc 0 (π/2)) : 1 - Real.cos x ≤ Real.sin x := by
    have hcos := Real.cos_nonneg_of_mem_Icc (show x ∈ Icc (-(π/2)) (π/2) from
      ⟨by linarith [hx.1, Real.pi_pos], hx.2⟩)
    have hsin := Real.sin_nonneg_of_nonneg_of_le_pi hx.1 (by linarith [hx.2, Real.pi_pos])
    have cs := mul_le_of_le_one_right hcos (Real.cos_le_one x)
    have ss := mul_le_of_le_one_right hsin (Real.sin_le_one x)
    linarith [Real.cos_sq_add_sin_sq x, cs, ss]
  have h₁ := aux ⟨ha, by linarith⟩
  have h₂ := aux ⟨hb, by linarith⟩
  have prod := mul_le_mul h₁ h₂ (sub_nonneg.mpr (Real.cos_le_one b))
    ((sub_nonneg.mpr (Real.cos_le_one a)).trans h₁)
  rw [Real.cos_add]
  nlinarith only [prod]

/-- Reflection pairs the slowing of the turn rate at opposite ends of each
half-turn. Their combined heading deficit is at most `1 - cos α`. -/
theorem jerk_gap_le {V α w k : ℝ} (hV : 0 < V) (hα : 0 ≤ α) (hπ : α ≤ π/2)
    (hw : 0 < w) (hk : 0 < k) (hfit : w * rampTime w k ≤ α) :
    jerkGap V α w k ≤ rampTime w k * (1 - Real.cos α) := by
  let H := halfTime α w k
  let q := Position1D.profile w k H
  let φ := halfHeading α w k
  let f (t : ℝ) := 1 - Real.cos (φ t)
  let g (t : ℝ) := 1 - q t/w
  have hH : 0 ≤ H := add_nonneg (div_nonneg hα hw.le) (div_nonneg hw.le hk.le)
  have cf : Continuous f := continuous_const.sub (Real.continuous_cos.comp (half_cont α w k))
  have cq : Continuous q := Position1D.profile_continuous ..
  have cg : Continuous g := continuous_const.sub (cq.div_const _)
  have f₁ : (∫ t in (0)..H, f t * q t) = α - Real.sin α := by
    have hd (t : ℝ) : HasDerivAt (fun z => φ z - Real.sin (φ z)) (f t * q t) t := by
      convert (half_deriv α w k t).sub (half_deriv α w k t).sin using 1
      dsimp [f]
      ring
    rw [integral_eq_sub_of_hasDerivAt (fun t _ => hd t) ((cf.mul cq).intervalIntegrable ..)]
    change φ H - Real.sin (φ H) - (φ 0 - Real.sin (φ 0)) = _
    have endHeading : φ H = 0 := by simp [φ, H, halfHeading, turn_area hw hk hfit]
    simp [endHeading, φ, halfHeading, prim_zero, sub_eq_add_neg, add_comm]
  have gx : (∫ t in (0)..H, g t) = rampTime w k := by
    rw [integral_sub intervalIntegrable_const ((cq.div_const _).intervalIntegrable ..),
      intervalIntegral.integral_const, intervalIntegral.integral_div, sub_zero, smul_eq_mul, mul_one]
    change H - prim q H / w = _
    rw [show prim q H = α from turn_area hw hk hfit]
    exact add_sub_cancel_left _ _
  have gap : jerkGap V α w k = 2 * ∫ t in (0)..H, f t * g t := by
    have eq (t : ℝ) : f t * g t = f t - (f t * q t)/w := by dsimp [g]; ring
    simp_rw [eq]
    rw [integral_sub (f := f) (g := fun t => (f t * q t)/w)
      (cf.intervalIntegrable ..) (((cf.mul cq).div_const _).intervalIntegrable ..),
      intervalIntegral.integral_div (f := fun t => f t * q t), f₁]
    change jerkGap V α w k =
      2 * ((∫ t in (0)..H, 1 - Real.cos (φ t)) - (α - Real.sin α)/w)
    have ci := (Real.continuous_cos.comp (half_cont α w k)).intervalIntegrable (μ := volume) 0 H
    rw [integral_sub (f := fun _ => 1) (g := fun t => Real.cos (φ t)) intervalIntegrable_const ci,
      intervalIntegral.integral_const, sub_zero, smul_eq_mul, mul_one]
    change 2*H - turnX V α w k/V - (2*α-2*Real.sin α)/w = _
    have disp : turnX V α w k / V = 2 * ∫ t in (0)..H, Real.cos (φ t) := by
      unfold turnX
      rw [intervalIntegral.integral_const_mul]
      field_simp
      rfl
    rw [disp]
    ring
  have reflect : (∫ t in (0)..H, f (H-t) * g t) = ∫ t in (0)..H, f t * g t := by
    have eq (t : ℝ) : g (H-t) = g t := by simp [g, q, Position1D.profile, min_comm]
    calc
      _ = ∫ t in (0)..H, (fun z => f z * g z) (H-t) := integral_congr (fun t _ => by
        change f (H-t) * g t = f (H-t) * g (H-t)
        rw [eq])
      _ = _ := by rw [integral_comp_sub_left (fun z => f z * g z), sub_self, sub_zero]
  have fcr : Continuous (fun t => f (H-t)) := cf.comp (continuous_const.sub continuous_id)
  have integralBound := integral_mono_on (μ := volume) (f := fun t => f t*g t + f (H-t)*g t)
    (g := fun t => (1 - Real.cos α)*g t) hH
    (((cf.mul cg).add (fcr.mul cg)).intervalIntegrable ..) ((cg.const_mul _).intervalIntegrable ..)
    (fun t ht => by
      have hφ := half_range hw hk hfit ht
      have hc := cos_pair (a := -φ t) (b := α+φ t) (neg_nonneg.mpr hφ.2)
        (by linarith [hφ.1]) (by linarith)
      rw [show -φ t + (α + φ t) = α by ring, Real.cos_neg] at hc
      have hr : φ (H-t) = -α - φ t := half_reflect hw hk hfit
      have sum : f t + f (H-t) ≤ 1 - Real.cos α := by
        dsimp [f]
        rw [hr, show -α - φ t = -(α+φ t) by ring, Real.cos_neg]
        linarith
      rw [← add_mul]
      exact mul_le_mul_of_nonneg_right sum (sub_nonneg.mpr ((div_le_one hw).mpr
        (profile_range hw.le hk.le ht).2)))
  rw [integral_add (f := fun t => f t*g t) (g := fun t => f (H-t)*g t)
    ((cf.mul cg).intervalIntegrable ..) ((fcr.mul cg).intervalIntegrable ..),
    reflect, intervalIntegral.integral_const_mul (f := g), gx] at integralBound
  rw [gap]
  linarith only [integralBound]

/-- For jerk budgets at least twice the constant-turn jerk, the construction's
gap is bounded directly in units of `A/J`. -/
theorem jerk_gap_le_jerkRatio {V A J α : ℝ} (hV : 0 < V) (hA : 0 < A)
    (hα : 0 ≤ α) (hπ : α ≤ π/2) (hJ : 2*(A^2/V) ≤ J)
    (hfit : (A/V) * rampTime (A/V) (rampSlope V (A/V) J) ≤ α) :
    jerkGap V α (A/V) (rampSlope V (A/V) J) ≤ (2*A/J) * (1 - Real.cos α) := by
  let w := A/V
  let k := rampSlope V w J
  have cap := accel_cap (A := A) hV
  have hw : 0 < w := div_pos hA hV
  have hbudget : 0 < A^2/V := by positivity
  have hj : 0 < J := by linarith
  obtain ⟨hk, hsq⟩ := slope_budget (w := w) (J := J) hV (by rw [cap.2]; linarith)
  have hc : V * w^2 ≤ J/2 := by rw [cap.2]; linarith
  have hcs := pow_le_pow_left₀ (mul_nonneg hV.le (sq_nonneg w)) hc 2
  have hks : J/2 ≤ V*k := by
    apply le_of_sq_le_sq _ (mul_nonneg hV.le hk.le)
    nlinarith only [hcs, hsq, sq_nonneg J]
  have hτ : rampTime w k ≤ 2*A/J := by
    apply (div_le_div_iff₀ hk hj).mpr
    have := mul_le_mul_of_nonneg_left hks hw.le
    nlinarith only [this, congrArg (fun z => z*k) cap.1]
  exact (jerk_gap_le hV hα hπ hw hk hfit).trans
    (mul_le_mul_of_nonneg_right hτ (sub_nonneg.mpr (Real.cos_le_one _)))

private lemma rate_radius {V A ω : ℝ} (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω) :
    max (V/ω) (V^2/A) = V / min ω (A/V) := by
  have he : V / (A/V) = V^2/A := by rw [div_div_eq_mul_div, pow_two]
  have hw : 0 < A/V := div_pos hA hV
  rcases le_total ω (A/V) with h | h
  · rw [min_eq_left h, ← he, max_eq_left ((div_le_div_iff_of_pos_left hV hw hω).2 h)]
  · rw [min_eq_right h, ← he, max_eq_right ((div_le_div_iff_of_pos_left hV hω hw).2 h)]

private lemma cross_of_full_speed {V ω T : ℝ} {p : Path}
    (hω : 0 ≤ ω)
    (speed : ∀ t ∈ Icc 0 T, p.x.v t ^ 2 + p.y.v t ^ 2 = V^2)
    (acc : ∀ t ∈ Icc 0 T, p.x.a t ^ 2 + p.y.a t ^ 2 ≤ (V*ω)^2) :
    CrossBound ω T p := by
  intro t ht
  rw [speed t ht]
  apply abs_le_of_sq_le_sq _ (mul_nonneg hω (sq_nonneg V))
  calc
    _ ≤ (p.x.v t ^ 2 + p.y.v t ^ 2) * (p.x.a t ^ 2 + p.y.a t ^ 2) := by
      nlinarith only [sq_nonneg (p.x.v t * p.x.a t + p.y.v t * p.y.a t)]
    _ ≤ V^2 * (V*ω)^2 := by rw [speed t ht]; exact mul_le_mul_of_nonneg_left (acc t ht) (sq_nonneg V)
    _ = _ := by ring

/-- On equal legs, the two full-speed half-turns and the intervening
horizontal cruise carry a heading of rate at most `ω`. -/
theorem jerkRate_upper {θ V A J ω L : ℝ}
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (hbudget : V * (min ω (A/V))^2 < J)
    (hfit : min ω (A/V) * rampTime (min ω (A/V)) (rampSlope V (min ω (A/V)) J) ≤ θ/2)
    (hL : V * halfTime (θ/2) (min ω (A/V)) (rampSlope V (min ω (A/V)) J) <
      L * Real.cos (θ/2)) :
    let w := min ω (A/V)
    let k := rampSlope V w J
    jerkZoneTime V (θ/2) w k L ∈ times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L L (Rate θ ω) := by
  let w := min ω (A/V)
  have hw : 0 < w := lt_min hω (div_pos hA hV)
  have hJ : 0 ≤ J := (mul_nonneg hV.le (sq_nonneg w)).trans hbudget.le
  obtain ⟨hk, hj⟩ := slope_budget hV hbudget
  obtain ⟨p, safe, trip, _, roll⟩ :=
    full_speed_zone (A := V*w) (by linarith : 0 < 2*(θ/2)) (by linarith : 2*(θ/2) < π)
      hV hw hk hJ hfit le_rfl hj.le hL le_rfl le_rfl
  have htime : (L+L-2*L)/V = 0 := by rw [show L+L-2*L = 0 by ring, zero_div]
  simp only [htime, zero_add] at safe trip roll
  have hvw : V*w ≤ A := (mul_le_mul_of_nonneg_left (min_le_right ω (A/V)) hV.le).trans_eq
    (accel_cap hV).1
  have rate := rate_of_forward (turn_of_angle hθ hπ) hV safe trip
    (cross_of_full_speed hω.le (fun t ht => (roll t ht).1) (fun t ht =>
      (safe.accel t ht).trans (pow_le_pow_left₀ (mul_nonneg hV.le hw.le)
        (mul_le_mul_of_nonneg_left (min_le_left ω (A/V)) hV.le) 2))) (fun t ht => (roll t ht).2)
  exact ⟨p, {safe with accel := fun t ht =>
    (safe.accel t ht).trans (pow_le_pow_left₀ (mul_nonneg hV.le hw.le) hvw 2)}, trip, rate⟩

/-- The symmetric rate-constrained infimum lies between the tangent
calibration and the feasible linear-ramp time. -/
theorem jerkRate_bracket2 {θ V A J ω L : ℝ}
    (hθ : 0 < θ) (hπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (hrange : V/ω ≥ V^2/A ∨ 1 / 2 ≤ Real.cos (θ/2))
    (hbudget : V * (min ω (A/V))^2 < J)
    (hfit : min ω (A/V) * rampTime (min ω (A/V)) (rampSlope V (min ω (A/V)) J) ≤ θ/2)
    (hL : V * halfTime (θ/2) (min ω (A/V)) (rampSlope V (min ω (A/V)) J) <
      L * Real.cos (θ/2)) :
    let w := min ω (A/V)
    let k := rampSlope V w J
    let S := times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L L (Rate θ ω)
    let low := Blend.tStar L θ (max (V/ω) (V^2/A)) V
    let up := low + jerkGap V (θ/2) w k
    low ∈ lowerBounds S ∧ sInf S ∈ Icc low up ∧ up ∈ S := by
  let w := min ω (A/V)
  let k := rampSlope V w J
  let S := times (Real.cos (θ/2)) (Real.sin (θ/2)) V A J L L (Rate θ ω)
  let low := Blend.tStar L θ (max (V/ω) (V^2/A)) V
  have lo : low ∈ lowerBounds S := by
    intro t ht
    obtain ⟨p, safe, trip, rate⟩ := ht
    exact jerkRate_lower hθ hπ hV hA hω hrange safe trip rate
  have eq : low + jerkGap V (θ/2) w k = jerkZoneTime V (θ/2) w k L := by
    unfold low Blend.tStar jerkGap jerkZoneTime
    rw [rate_radius hV hA hω, ← show w = min ω (A/V) from rfl]
    have hw : 0 < w := lt_min hω (div_pos hA hV)
    field_simp
    ring
  have up : low + jerkGap V (θ/2) w k ∈ S := by
    rw [eq]
    exact jerkRate_upper hθ hπ hV hA hω hbudget hfit hL
  exact ⟨lo, ⟨le_csInf ⟨_, up⟩ lo, csInf_le ⟨_, lo⟩ up⟩, up⟩

end Trajectories.BlendJerk
