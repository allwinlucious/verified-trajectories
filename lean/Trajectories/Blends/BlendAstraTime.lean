/- Projected travel times, with the time lost braking and re-accelerating. -/
import Trajectories.Blends.BlendAstraBounds

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set

variable {c s V A J L M T r u t w B : ℝ} {p : Path}

def mirror (T : ℝ) (p : Path) : Path :=
  ⟨⟨fun z => -p.x.x (T-z), fun z => p.x.v (T-z), fun z => -p.x.a (T-z)⟩,
   ⟨fun z => p.y.x (T-z), fun z => -p.y.v (T-z), fun z => p.y.a (T-z)⟩⟩

lemma rev_mem (ht : t ∈ Icc 0 T) : T-t ∈ Icc 0 T :=
  ⟨sub_nonneg.mpr ht.2, sub_le_self _ ht.1⟩

lemma mirror_safe (h : Safe V A J T p) : Safe V A J T (mirror T p) := by
  have rev {f : ℝ → ℝ} (hf : ContinuousOn f (Icc 0 T)) :
      ContinuousOn (fun z => f (T-z)) (Icc 0 T) :=
    hf.comp (continuousOn_const.sub continuousOn_id) (fun _ hz => rev_mem hz)
  refine ⟨h.time, ⟨(rev h.kx.ca).neg, rev h.kx.cv, ?_, ?_, ?_, ?_⟩,
    ⟨rev h.ky.ca, (rev h.ky.cv).neg, ?_, ?_, ?_, ?_⟩, ?_, ?_, ?_, ?_⟩
  · intro u hu t ht
    simp only [mirror, integral_comp_sub_left, ← h.kx.dx _ (rev_mem ht) _ (rev_mem hu)]
    ring
  · intro u hu t ht
    simp only [mirror, intervalIntegral.integral_neg, integral_comp_sub_left,
      ← h.kx.dv _ (rev_mem ht) _ (rev_mem hu)]
    ring
  · simp [mirror, h.kx.finish]
  · simp [mirror, h.kx.start]
  · intro u hu t ht
    simp only [mirror, intervalIntegral.integral_neg, integral_comp_sub_left,
      ← h.ky.dx _ (rev_mem ht) _ (rev_mem hu)]
    ring
  · intro u hu t ht
    simp only [mirror, integral_comp_sub_left, ← h.ky.dv _ (rev_mem ht) _ (rev_mem hu)]
    ring
  · simp [mirror, h.ky.finish]
  · simp [mirror, h.ky.start]
  · intro z hz; simpa [mirror] using h.speed _ (rev_mem hz)
  · intro z hz; simpa [mirror] using h.accel _ (rev_mem hz)
  · intro u hu t ht
    have k := h.jerk _ (rev_mem hu) _ (rev_mem ht)
    rw [show T-t-(T-u) = -(t-u) by ring, abs_neg] at k
    simp only [mirror]
    linarith
  · intro z hz; simpa [mirror] using h.avoids _ (rev_mem hz)

lemma mirror_trip (e : Trip c s V L M T p) : Trip c s V M L T (mirror T p) := by
  constructor <;> simp [mirror, e.x₀, e.x₁, e.y₀, e.y₁, e.vx₀, e.vx₁, e.vy₀, e.vy₁]

lemma mirror_disk (d : Disk c s L M r T p) : Disk c s M L r T (mirror T p) := by
  intro z hz
  rcases d _ (rev_mem hz) with b | ⟨a, ha, x, y⟩ | ⟨a, ha, x, y⟩
  · left; simpa [mirror] using b
  · exact Or.inr (Or.inr ⟨a, ha, by simp [mirror, x], y⟩)
  · exact Or.inr (Or.inl ⟨a, ha, by simp [mirror, x], y⟩)

def proj (c s : ℝ) (p : Path) : Axis :=
  ⟨fun z => c*p.x.x z + s*p.y.x z, fun z => c*p.x.v z + s*p.y.v z,
    fun z => c*p.x.a z + s*p.y.a z⟩

lemma proj_evolves {f g a b : ℝ → ℝ} (hf : Evolves T f a) (hg : Evolves T g b)
    (ca : ContinuousOn a (Icc 0 T)) (cb : ContinuousOn b (Icc 0 T)) :
    Evolves T (fun z => c*f z + s*g z) (fun z => c*a z + s*b z) := by
  intro u hu t ht
  have sub := uIcc_subset_Icc hu ht
  rw [integral_add (((ca.mono sub).intervalIntegrable).const_mul c)
    (((cb.mono sub).intervalIntegrable).const_mul s),
    intervalIntegral.integral_const_mul, intervalIntegral.integral_const_mul,
    ← hf _ hu _ ht, ← hg _ hu _ ht]
  ring

lemma proj_kin (h : Safe V A J T p) : Kinematics T (proj c s p) := by
  exact ⟨(continuousOn_const.mul h.kx.ca).add (continuousOn_const.mul h.ky.ca),
    (continuousOn_const.mul h.kx.cv).add (continuousOn_const.mul h.ky.cv),
    proj_evolves h.kx.dx h.ky.dx h.kx.cv h.ky.cv,
    proj_evolves h.kx.dv h.ky.dv h.kx.ca h.ky.ca,
    by simp [proj, h.kx.start, h.ky.start], by simp [proj, h.kx.finish, h.ky.finish]⟩

lemma proj_abs {x y : ℝ} (unit : c^2+s^2 = 1) (hb : 0 ≤ B) (k : x^2+y^2 ≤ B^2) :
    |c*x+s*y| ≤ B := by
  apply abs_le_of_sq_le_sq _ hb
  linarith [sq_nonneg (s*x-c*y), congrArg (fun z => (x^2+y^2)*z) unit]

lemma proj_time (unit : c^2+s^2 = 1) (hv : 0 < V) (h : Safe V A J T p)
    (hu : 0 ≤ u) (hut : u ≤ t) (ht : t ≤ T) :
    (proj c s p).x t - (proj c s p).x u ≤ V*(t-u) := by
  have k := proj_kin (c := c) (s := s) h
  have sub := Icc_subset_Icc hu ht
  have le := integral_mono_on (μ := volume) hut ((k.cv.mono sub).intervalIntegrable_of_Icc hut)
    (intervalIntegrable_const (c := V))
    (fun z hz => (le_abs_self _).trans (proj_abs unit hv.le (h.speed z (sub hz))))
  rw [← k.dx _ (sub (left_mem_Icc.mpr hut)) _ (sub (right_mem_Icc.mpr hut)),
    intervalIntegral.integral_const, smul_eq_mul] at le
  linarith

theorem forward_bound (hv : 0 < V) (h : Safe V A J T p) (e : Trip c s V L M T p) :
    (L+M)*c ≤ V*T := by
  have k := proj_time (c := 1) (s := 0) (by norm_num) hv h le_rfl h.time le_rfl
  simp only [proj, e.x₀, e.x₁] at k
  linarith

lemma velocity_lower {q : Axis} (k : Kinematics T q)
    (b : ∀ z ∈ Icc 0 T, -A ≤ q.a z) (hu : 0 ≤ u) (hut : u ≤ t) (ht : t ≤ T) :
    q.v u ≤ q.v t + A*(t-u) := by
  have sub := Icc_subset_Icc hu ht
  have le := integral_mono_on (μ := volume) hut (intervalIntegrable_const (c := -A))
    ((k.ca.mono sub).intervalIntegrable_of_Icc hut) (fun z hz => b z (sub hz))
  rw [← k.dv _ (sub (left_mem_Icc.mpr hut)) _ (sub (right_mem_Icc.mpr hut)),
    intervalIntegral.integral_const, smul_eq_mul] at le
  linarith

/-- Integrate the triangular deficit below V forced by ending at speed w. -/
lemma braking_loss {q : Axis} (k : Kinematics T q) (ha : 0 < A)
    (b : ∀ z ∈ Icc 0 T, -A ≤ q.a z) (v : ∀ z ∈ Icc 0 T, q.v z ≤ V)
    (start : q.v 0 = V) (ht : t ∈ Icc 0 T) (finish : q.v t = w) :
    q.x t - q.x 0 + (V-w)^2/(2*A) ≤ V*t := by
  let u := t - (V-w)/A
  have hu : 0 ≤ u := sub_nonneg.mpr ((div_le_iff₀ ha).mpr (by
    linarith [velocity_lower k b le_rfl ht.1 ht.2]))
  have hut : u ≤ t := sub_le_self _ (div_nonneg (by linarith [v t ht]) ha.le)
  have mem : u ∈ Icc 0 T := ⟨hu, hut.trans ht.2⟩
  have sub := Icc_subset_Icc hu ht.2
  have sub' := Icc_subset_Icc (le_refl (0 : ℝ)) mem.2
  have l := integral_mono_on (μ := volume) hu ((k.cv.mono sub').intervalIntegrable_of_Icc hu)
    (intervalIntegrable_const (c := V)) (fun z hz => v z (sub' hz))
  have r := integral_mono_on hut ((k.cv.mono sub).intervalIntegrable_of_Icc hut)
    ((intervalIntegrable_const (c := w)).add (Position1D.ii_mul_sub A t u t))
    (fun z hz => by simpa only [finish] using
      velocity_lower k b (hu.trans hz.1) hz.2 ht.2)
  rw [← k.dx 0 ⟨le_rfl, ht.1.trans ht.2⟩ _ mem, intervalIntegral.integral_const, smul_eq_mul] at l
  rw [← k.dx _ mem _ ht, integral_add intervalIntegrable_const (Position1D.ii_mul_sub ..),
    intervalIntegral.integral_const, smul_eq_mul, Position1D.integral_mul_sub] at r
  have eq : V*u + ((t-u)*w + A*(((t-u)^2-(t-t)^2)/2)) + (V-w)^2/(2*A) = V*t := by
    dsimp [u]; field_simp; ring
  linarith

lemma entry_time (g : Angle c s) (hv : 0 < V) (ha : 0 < A)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (f : Entry c s r T p u w)
    (cap : w ≤ B) (hb : B ≤ V) :
    L-r + (V-B)^2/(2*A) ≤ V*u := by
  have unit : c^2+(-s)^2 = 1 := by simpa using g.unit
  have k := braking_loss (proj_kin (c := c) (s := -s) h) ha
    (fun z hz => (abs_le.mp (proj_abs unit ha.le (h.accel z hz))).1)
    (fun z hz => (abs_le.mp (proj_abs unit hv.le (h.speed z hz))).2)
    (by simp only [proj, e.vx₀, e.vy₀]; linarith [congrArg (fun a => V*a) g.unit])
    (t := u) ⟨f.atTime.1.le, f.atTime.2⟩ (w := w)
    (by simp only [proj, f.vx, f.vy]; linarith [congrArg (fun a => w*a) g.unit])
  simp only [proj, f.x, f.y, e.x₀, e.y₀] at k
  have z := div_le_div_of_nonneg_right
    (pow_le_pow_left₀ (sub_nonneg.mpr hb) (sub_le_sub_left cap V) 2) (show 0 ≤ 2*A by positivity)
  linarith [congrArg (fun a => (L-r)*a) g.unit]

/-- Two outside legs plus the chord plus both unavoidable speed losses.
Take B = min V (√(2Ar(1+s))/s). No assumption on re-entry or stopping. -/
theorem disk_time_bound (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hr : 0 ≤ r)
    (hl : r < L) (hm : r < M) (h : Safe V A J T p) (e : Trip c s V L M T p)
    (d : Disk c s L M r T p) :
    let b := min V (Real.sqrt (2*A*r*(1+s))/s)
    L+M-2*r+2*r*c + (V-b)^2/A ≤ V*T := by
  let b := min V (Real.sqrt (2*A*r*(1+s))/s)
  have cap {q : Path} {z a : ℝ} (k : Safe V A J T q)
      (f : Entry c s r T q z a) (lim : (a*s)^2 ≤ 2*A*r*(1+s)) : a ≤ b := by
    have v := k.speed z ⟨f.atTime.1.le, f.atTime.2⟩
    rw [f.vx, f.vy] at v
    refine le_min (le_of_sq_le_sq (by linarith [congrArg (fun x => a^2*x) g.unit]) hv.le)
      ((le_div_iff₀ g.hs).mpr ?_)
    exact le_of_sq_le_sq (lim.trans_eq (Real.sq_sqrt (by
      have := g.hs; positivity)).symm) (Real.sqrt_nonneg _)
  obtain ⟨u, w, f, l⟩ := disk_entry_bound g hv ha hr hl (hr.trans hm.le) h e d
  obtain ⟨z, a, j, k⟩ := disk_entry_bound g hv ha hr hm (hr.trans hl.le)
    (mirror_safe h) (mirror_trip e) (mirror_disk d)
  have ltime := entry_time g hv ha h e f (cap h f l) (min_le_left ..)
  have rtime := entry_time g hv ha (mirror_safe h) (mirror_trip e) j
    (cap (mirror_safe h) j k) (min_le_left ..)
  have out : p.x.x (T-z) = r*c := by
    have hx := j.x
    simp only [mirror] at hx
    linarith
  have order : u ≤ T-z := by
    by_contra! lt
    have bx := (f.before (T-z) ⟨sub_nonneg.mpr j.atTime.2, lt⟩).1
    linarith [mul_nonneg hr g.hc.le]
  have mid := proj_time (c := 1) (s := 0) (by norm_num) hv h f.atTime.1.le order
    (sub_le_self T j.atTime.1.le)
  simp only [proj, f.x, out] at mid
  change L+M-2*r+2*r*c + (V-b)^2/A ≤ _
  rw [show (V-b)^2/A = 2*((V-b)^2/(2*A)) by ring]
  linarith

lemma initial_stop (g : Angle c s) (ha : 0 < A) (h : Safe V A J T p)
    (e : Trip c s V L M T p) (ht : t ∈ Icc 0 T) (x : p.x.v t = 0) (y : p.y.v t = 0) :
    V ≤ A*t := by
  have unit : c^2+(-s)^2 = 1 := by simpa using g.unit
  have k := velocity_lower (proj_kin (c := c) (s := -s) h)
    (fun z hz => (abs_le.mp (proj_abs unit ha.le (h.accel z hz))).1) le_rfl ht.1 ht.2
  simp only [proj, e.vx₀, e.vy₀, x, y] at k
  linarith [congrArg (fun a => V*a) g.unit]

theorem stop_bound (g : Angle c s) (ha : 0 < A) (h : Safe V A J T p)
    (e : Trip c s V L M T p) (ht : t ∈ Icc 0 T) (x : p.x.v t = 0) (y : p.y.v t = 0) :
    2*V ≤ A*T := by
  have k := initial_stop g ha (mirror_safe h) (mirror_trip e) (rev_mem ht)
    (by simp [mirror, x]) (by simp [mirror, y])
  linarith [initial_stop g ha h e ht x y]

end Trajectories.BlendAstra
