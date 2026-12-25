/- First contact and necessary slowdown, without a single-crossing assumption. -/
import Trajectories.Blends.BlendAstra

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set Filter Topology

variable {c s V A J L M T r : ℝ} {p : Path}

lemma Kinematics.derivative {q : Axis} (k : Kinematics T q) {u : ℝ} (hu : u ∈ Icc 0 T) :
    HasDerivWithinAt q.x (q.v u) (Icc 0 T) u := by
  have := Fact.mk hu
  have d : HasDerivWithinAt (fun t => ∫ z in (0)..t, q.v z) (q.v u) (Icc 0 T) u :=
    integral_hasDerivWithinAt_right
      ((k.cv.mono (Icc_subset_Icc le_rfl hu.2)).intervalIntegrable_of_Icc hu.1)
      (k.cv.stronglyMeasurableAtFilter_nhdsWithin measurableSet_Icc u) (k.cv u hu)
  have f (t : ℝ) (ht : t ∈ Icc 0 T) : q.x t = (∫ z in (0)..t, q.v z) + q.x 0 :=
    sub_eq_iff_eq_add.mp (k.dx 0 ⟨le_rfl, hu.1.trans hu.2⟩ t ht)
  exact (d.add_const (q.x 0)).congr f (f u hu)

lemma Kinematics.leftSlope {q : Axis} (k : Kinematics T q) {u : ℝ} (hu : u ∈ Ioc 0 T) :
    Tendsto (slope q.x u) (𝓝[<] u) (𝓝 (q.v u)) := by
  apply (hasDerivWithinAt_iff_tendsto_slope.mp (k.derivative ⟨hu.1.le, hu.2⟩)).mono_left
  apply nhdsWithin_le_of_mem
  filter_upwards [Ico_mem_nhdsLT hu.1] with z hz
  exact ⟨⟨hz.1, hz.2.le.trans hu.2⟩, hz.2.ne⟩

structure Entry (c s r T : ℝ) (p : Path) (u w : ℝ) : Prop where
  atTime : u ∈ Ioc 0 T
  before : ∀ t ∈ Ico 0 u, p.x.x t < -r*c ∧ r*s < p.y.x t
  x : p.x.x u = -r*c
  y : p.y.x u = r*s
  nonneg : 0 ≤ w
  vx : p.x.v u = w*c
  vy : p.y.v u = -(w*s)

/-- The first entrance is on the incoming ray with an inward or zero velocity.
The rectangle x < -rc, y > rs lies wholly outside the disk. -/
theorem first_entry (g : Angle c s) (hr : 0 ≤ r) (hl : r < L) (hm : 0 ≤ M)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (d : Disk c s L M r T p) :
    ∃ u w, Entry c s r T p u w := by
  have hc := g.hc
  have hs := g.hs
  let f (t : ℝ) := min (-r*c - p.x.x t) (p.y.x t - r*s)
  have cx : ContinuousOn p.x.x (Icc 0 T) := fun _ ht => (h.kx.derivative ht).continuousWithinAt
  have cy : ContinuousOn p.y.x (Icc 0 T) := fun _ ht => (h.ky.derivative ht).continuousWithinAt
  have cf : ContinuousOn f (Icc 0 T) := by unfold f; fun_prop
  let S := {t | t ∈ Icc 0 T ∧ f t ≤ 0}
  have compact : IsCompact S := isCompact_Icc.of_isClosed_subset
    (isClosed_Icc.isClosed_le cf continuousOn_const) fun _ ht => ht.1
  have endmem : T ∈ S := by
    refine ⟨⟨h.time, le_rfl⟩, (min_le_left _ _).trans ?_⟩
    rw [e.x₁]
    nlinarith
  obtain ⟨u, ⟨hu, cut⟩, first⟩ := compact.exists_isLeast ⟨T, endmem⟩
  have up : 0 < u := by
    rcases hu.1.eq_or_lt with z | z
    · exfalso
      change min _ _ ≤ _ at cut
      rw [← z, e.x₀, e.y₀] at cut
      exact (not_lt.mpr cut) (lt_min (by nlinarith) (by nlinarith))
    exact z
  have pre (t : ℝ) (ht : t ∈ Ico 0 u) : p.x.x t < -r*c ∧ r*s < p.y.x t := by
    have k : 0 < f t := not_le.mp fun z =>
      ht.2.not_ge (first (show t ∈ S from ⟨⟨ht.1, ht.2.le.trans hu.2⟩, z⟩))
    exact ⟨sub_pos.mp (lt_min_iff.mp k).1, sub_pos.mp (lt_min_iff.mp k).2⟩
  have line (t : ℝ) (ht : t ∈ Ico 0 u) : p.x.x t * s + p.y.x t * c = 0 := by
    obtain ⟨bx, by'⟩ := pre t ht
    rcases d t ⟨ht.1, ht.2.le.trans hu.2⟩ with b | ⟨a, _, x, y⟩ | ⟨a, ha, x, _⟩
    · have x2 := pow_lt_pow_left₀ (show r*c < -p.x.x t by linarith)
        (mul_nonneg hr hc.le) (n := 2) (by decide)
      have y2 := pow_lt_pow_left₀ by' (mul_nonneg hr hs.le) (n := 2) (by decide)
      linarith [congrArg (fun z => r^2 * z) g.unit]
    · rw [x, y]; ring
    · nlinarith [ha.1]
  have nb : Icc 0 T ∈ 𝓝[<] u := mem_of_superset (Icc_mem_nhdsLT up) (Icc_subset_Icc le_rfl hu.2)
  have lx := (cx u hu).mono_left (nhdsWithin_le_of_mem nb)
  have ly := (cy u hu).mono_left (nhdsWithin_le_of_mem nb)
  have onLine : p.x.x u * s + p.y.x u * c = 0 := by
    apply tendsto_nhds_unique ((lx.mul_const s).add (ly.mul_const c))
    exact tendsto_const_nhds.congr' ((eventually_mem_set.mpr (Ico_mem_nhdsLT up)).mono
      fun t ht => (line t ht).symm)
  have bx : p.x.x u ≤ -r*c :=
    le_of_tendsto lx ((eventually_mem_set.mpr (Ico_mem_nhdsLT up)).mono fun t ht => (pre t ht).1.le)
  have by' : r*s ≤ p.y.x u :=
    ge_of_tendsto ly ((eventually_mem_set.mpr (Ico_mem_nhdsLT up)).mono fun t ht => (pre t ht).2.le)
  have xy : p.x.x u = -r*c ∧ p.y.x u = r*s := by
    rcases min_le_iff.mp cut with z | z
    · have x : p.x.x u = -r*c := by linarith
      rw [x] at onLine
      exact ⟨x, mul_right_cancel₀ hc.ne' (by linarith : p.y.x u * c = r*s*c)⟩
    · have y : p.y.x u = r*s := by linarith
      rw [y] at onLine
      exact ⟨mul_right_cancel₀ hs.ne' (by linarith : p.x.x u * s = -r*c*s), y⟩
  have dx := h.kx.leftSlope (u := u) ⟨up, hu.2⟩
  have dy := h.ky.leftSlope (u := u) ⟨up, hu.2⟩
  have vline : p.x.v u * s + p.y.v u * c = 0 := by
    apply tendsto_nhds_unique ((dx.mul_const s).add (dy.mul_const c))
    apply tendsto_const_nhds.congr'
    filter_upwards [Ico_mem_nhdsLT up] with t ht
    simp only [slope_def_field]
    field_simp [sub_ne_zero.mpr ht.2.ne]
    linarith [line t ht]
  have vx : 0 ≤ p.x.v u := by
    apply ge_of_tendsto dx
    filter_upwards [Ico_mem_nhdsLT up] with t ht
    rw [slope_def_field, xy.1]
    exact div_nonneg_of_nonpos (sub_nonpos.mpr (pre t ht).1.le) (sub_nonpos.mpr ht.2.le)
  refine ⟨u, p.x.v u / c, ⟨up, hu.2⟩, pre, xy.1, xy.2, div_nonneg vx hc.le,
    (div_mul_cancel₀ _ hc.ne').symm, ?_⟩
  field_simp
  linarith

lemma velocity_upper {q : Axis} (k : Kinematics T q)
    (b : ∀ z ∈ Icc 0 T, q.a z ≤ A) {u t : ℝ} (hu : 0 ≤ u) (hut : u ≤ t) (ht : t ≤ T) :
    q.v t ≤ q.v u + A * (t-u) := by
  have sub := Icc_subset_Icc hu ht
  have le := integral_mono_on (μ := volume) hut ((k.ca.mono sub).intervalIntegrable_of_Icc hut)
    (intervalIntegrable_const (c := A)) (fun z hz => b z (sub hz))
  rw [← k.dv _ (sub (left_mem_Icc.mpr hut)) _ (sub (right_mem_Icc.mpr hut)),
    intervalIntegral.integral_const, smul_eq_mul] at le
  linarith

/-- Before a negative vertical velocity can be cancelled the height must
drop by at least v²/(2A). -/
lemma floor_brake {q : Axis} (k : Kinematics T q) (ha : 0 < A)
    (b : ∀ z ∈ Icc 0 T, q.a z ≤ A) (floor : ∀ z ∈ Icc 0 T, -r ≤ q.x z)
    (endv : 0 ≤ q.v T) {u : ℝ} (hu : u ∈ Icc 0 T) (down : q.v u ≤ 0) :
    q.v u ^ 2 ≤ 2*A*(q.x u + r) := by
  let t := u - q.v u / A
  have hut : u ≤ t := by dsimp [t]; linarith [div_nonpos_of_nonpos_of_nonneg down ha.le]
  have ht : t ≤ T := by
    dsimp [t]
    rw [sub_le_comm, le_div_iff₀ ha]
    linarith [velocity_upper k b hu.1 hu.2 le_rfl]
  have sub := Icc_subset_Icc hu.1 ht
  have le := integral_mono_on hut ((k.cv.mono sub).intervalIntegrable_of_Icc hut)
    ((intervalIntegrable_const (c := q.v u - A*u)).add (Position1D.ii_mul A u t))
    (fun z hz => by
      change q.v z ≤ q.v u - A*u + A*z
      linarith [velocity_upper k b hu.1 hz.1 (hz.2.trans ht)])
  have mem : t ∈ Icc 0 T := ⟨hu.1.trans hut, ht⟩
  rw [← k.dx _ hu _ mem, integral_add intervalIntegrable_const (Position1D.ii_mul ..),
    intervalIntegral.integral_const, smul_eq_mul, Position1D.integral_mul_id] at le
  have ar : 2*A*((t-u)*(q.v u-A*u) + A*((t^2-u^2)/2)) = -(q.v u)^2 := by
    dsimp [t]; field_simp; ring
  linarith [mul_le_mul_of_nonneg_left le ha.le, mul_le_mul_of_nonneg_left (floor t mem) ha.le]

theorem disk_entry_bound (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hr : 0 ≤ r)
    (hl : r < L) (hm : 0 ≤ M) (h : Safe V A J T p) (e : Trip c s V L M T p)
    (d : Disk c s L M r T p) :
    ∃ u w, Entry c s r T p u w ∧ (w*s)^2 ≤ 2*A*r*(1+s) := by
  obtain ⟨u, w, f⟩ := first_entry g hr hl hm h e d
  have floor (t : ℝ) (ht : t ∈ Icc 0 T) : -r ≤ p.y.x t := by
    rcases d t ht with z | ⟨a, ha', _, y⟩ | ⟨a, ha', _, y⟩
    · exact (abs_le.mp (component hr z)).1
    all_goals rw [y]; exact (neg_nonpos.mpr hr).trans (mul_nonneg ha'.1 g.hs.le)
  have k := floor_brake h.ky ha (fun z hz => (le_abs_self _).trans (component ha.le (h.accel z hz)))
    floor (by rw [e.vy₁]; exact (mul_pos hv g.hs).le) (u := u)
    ⟨f.atTime.1.le, f.atTime.2⟩ (by rw [f.vy]; exact neg_nonpos.mpr (mul_nonneg f.nonneg g.hs.le))
  rw [f.vy, f.y] at k
  exact ⟨u, w, f, by linarith⟩

theorem tight_disk_slows (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hr : 0 ≤ r)
    (hl : r < L) (hm : 0 ≤ M) (h : Safe V A J T p) (e : Trip c s V L M T p)
    (d : Disk c s L M r T p) (tight : 2*A*r*(1+s) < (V*s)^2) :
    ∃ u w, Entry c s r T p u w ∧ w < V ∧
      ∃ t ∈ Ioo 0 u, p.x.x t ^ 2 + p.y.x t ^ 2 > r^2 ∧
        p.x.v t ^ 2 + p.y.v t ^ 2 < V^2 := by
  obtain ⟨u, w, f, b⟩ := disk_entry_bound g hv ha hr hl hm h e d
  have lt : w < V := by
    by_contra! z
    exact (b.trans_lt tight).not_ge
      (pow_le_pow_left₀ (mul_pos hv g.hs).le (mul_le_mul_of_nonneg_right z g.hs.le) 2)
  refine ⟨u, w, f, lt, ?_⟩
  have hmem : u ∈ Icc 0 T := ⟨f.atTime.1.le, f.atTime.2⟩
  have nb : Icc 0 T ∈ 𝓝[<] u :=
    mem_of_superset (Icc_mem_nhdsLT f.atTime.1) (Icc_subset_Icc le_rfl f.atTime.2)
  have small : p.x.v u ^ 2 + p.y.v u ^ 2 < V^2 := by
    rw [f.vx, f.vy]
    linarith [congrArg (fun z => w^2*z) g.unit, pow_lt_pow_left₀ lt f.nonneg (n := 2) (by decide)]
  have cont := ((h.kx.cv u hmem).pow 2).add ((h.ky.cv u hmem).pow 2)
  obtain ⟨t, ht, low⟩ := ((eventually_mem_set.mpr (Ioo_mem_nhdsLT f.atTime.1)).and
    ((cont.mono_left (nhdsWithin_le_of_mem nb)).eventually (gt_mem_nhds small))).exists
  refine ⟨t, ht, ?_, low⟩
  obtain ⟨bx, by'⟩ := f.before t ⟨ht.1.le, ht.2⟩
  have x2 := pow_lt_pow_left₀ (show r*c < -p.x.x t by linarith)
    (mul_nonneg hr g.hc.le) (n := 2) (by decide)
  have y2 := pow_lt_pow_left₀ by' (mul_nonneg hr g.hs.le) (n := 2) (by decide)
  linarith [congrArg (fun z => r^2 * z) g.unit]

end Trajectories.BlendAstra
