/- Exactly when the general transverse bound is attained. -/
import Trajectories.Blends.BlendAstraStop

noncomputable section
namespace Trajectories.BlendAstra
open Set intervalIntegral

variable {θ c s V A J L M T r ω : ℝ} {p : Path}

lemma equality_vertical (hs : 0 < s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (eq : T = duration s V A J)
    {t : ℝ} (ht : t ∈ Icc 0 T) :
    p.y.v t = -(V*s) + prim (Position1D.profile A J T) t := by
  have k := h.ky.dv 0 ⟨le_rfl, h.time⟩ t ht
  have area : (∫ z in (0)..t, p.y.a z) = prim (Position1D.profile A J T) t := by
    refine integral_congr fun z hz => ?_
    rw [uIcc_of_le ht.1] at hz
    exact (equality_accel hs hv ha hj h e eq ⟨hz.1, hz.2.trans ht.2⟩).2
  rw [area, e.vy₀] at k
  linarith

theorem equality_legs (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h : Safe V A J T p) (e : Trip c s V L M T p) (eq : T = duration s V A J) :
    L = V*T/2 ∧ M = V*T/2 := by
  have pulse : Pulse (2*(V*s)) A J T (Position1D.profile A J T) := by
    rw [eq]; exact optimal_pulse (by have := g.hs; positivity) ha hj
  have zero : (0 : ℝ) ∈ Icc 0 T := ⟨le_rfl, h.time⟩
  have last : T ∈ Icc 0 T := ⟨h.time, le_rfl⟩
  let q := sweep c s V T (Position1D.profile A J T)
  have k : Safe V A J T q := sweep_safe g hv pulse
  have f : Trip c s V (V*T/2) (V*T/2) T q := sweep_trip pulse
  have dx : (∫ z in (0)..T, p.x.v z) = ∫ z in (0)..T, q.x.v z := by
    refine integral_congr fun z hz => ?_
    rw [uIcc_of_le h.time] at hz
    exact (equality_forward g hv ha hj h e eq hz).1.trans
      (equality_forward g hv ha hj k f eq hz).1.symm
  have dy : (∫ z in (0)..T, p.y.v z) = ∫ z in (0)..T, q.y.v z := by
    refine integral_congr fun z hz => ?_
    rw [uIcc_of_le h.time] at hz
    exact (equality_vertical g.hs hv ha hj h e eq hz).trans
      (equality_vertical g.hs hv ha hj k f eq hz).symm
  rw [← h.kx.dx _ zero _ last, ← k.kx.dx _ zero _ last, e.x₁, e.x₀, f.x₁, f.x₀] at dx
  rw [← h.ky.dx _ zero _ last, ← k.ky.dx _ zero _ last, e.y₁, e.y₀, f.y₁, f.y₀] at dy
  have same : M = L := mul_right_cancel₀ g.hs.ne' (by linarith : M*s = L*s)
  subst M
  constructor <;> exact mul_right_cancel₀ g.hc.ne' (by linarith : L*c = V*T/2*c)

/-- Even a slightly smaller disk precludes equality: there must be a
positive-length straight approach, whereas the sweep curves immediately. -/
theorem disk_attains_iff (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hr : 0 ≤ r) :
    duration s V A J ∈ times c s V A J L M (Disk c s L M r) ↔
      L = leg s V A J ∧ M = leg s V A J ∧ leg s V A J ≤ r := by
  constructor
  · rintro ⟨p, h, e, d⟩
    obtain ⟨l, m⟩ := equality_legs g hv ha hj h e rfl
    refine ⟨l, m, ?_⟩
    by_contra! tight
    have notFit : r < L := l.symm ▸ tight
    have hm : 0 ≤ M := by rw [m]; exact hr.trans tight.le
    obtain ⟨u, w, f⟩ := first_entry g hr notFit hm h e d
    have mem := Ioc_subset_Icc_self f.atTime
    have full : w = V := mul_right_cancel₀ g.hc.ne'
      (f.vx.symm.trans (equality_forward g hv ha hj h e rfl mem).1)
    have y := equality_vertical g.hs hv ha hj h e rfl mem
    rw [f.vy, full] at y
    have pulse : Pulse (2*(V*s)) A J (duration s V A J)
        (Position1D.profile A J (duration s V A J)) :=
      optimal_pulse (by have := g.hs; positivity) ha hj
    linarith [pulse.positive f.atTime]
  · rintro ⟨rfl, rfl, fit⟩
    exact (disk_isLeast g hv ha hj fit).1

def peak (A J T : ℝ) := min A (J*(T/2))

lemma peak_cross (g : Angle c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hω : 0 ≤ ω)
    (fit : peak A J T ≤ ω*(V*c)) :
    CrossBound ω T (sweep c s V T (Position1D.profile A J T)) := by
  intro t ht
  have hc := mul_pos hv g.hc
  have b : |Position1D.profile A J T t| ≤ peak A J T := by
    have nn : 0 ≤ Position1D.profile A J T t :=
      le_min ha.le (le_min (mul_nonneg hj.le ht.1) (mul_nonneg hj.le (sub_nonneg.mpr ht.2)))
    rw [abs_of_nonneg nn]
    refine le_min (min_le_left _ _) ((min_le_right _ _).trans ?_)
    rcases le_total t (T/2) with z | z
    · exact (min_le_left _ _).trans (mul_le_mul_of_nonneg_left z hj.le)
    exact (min_le_right _ _).trans (mul_le_mul_of_nonneg_left (by linarith) hj.le)
  simp only [sweep, ramp, zero_mul, one_mul, mul_zero, add_zero, sub_zero, abs_mul, abs_of_pos hc]
  linarith [mul_le_mul_of_nonneg_left (b.trans fit) hc.le,
    mul_nonneg hω (sq_nonneg (-(V*s) + prim (Position1D.profile A J T) t))]

/-- The peak acceleration, not necessarily A, determines the sharp rate
threshold: it is reached exactly when the transverse velocity vanishes. -/
theorem rate_attains_iff (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hω : 0 ≤ ω) :
    duration s V A J ∈ times c s V A J L M (Rate θ ω) ↔
      L = leg s V A J ∧ M = leg s V A J ∧ peak A J (duration s V A J) ≤ ω*(V*c) := by
  let τ := duration s V A J
  have pulse : Pulse (2*(V*s)) A J τ (Position1D.profile A J τ) :=
    optimal_pulse (by have := g.hs; positivity) ha hj
  constructor
  · rintro ⟨p, h, e, d⟩
    obtain ⟨l, m⟩ := equality_legs g.toAngle hv ha hj h e rfl
    refine ⟨l, m, ?_⟩
    have ht : τ/2 ∈ Icc 0 τ := ⟨by linarith [pulse.change.1], by linarith [pulse.change.1]⟩
    have half := pulse.reflect (τ/2)
    rw [show τ-τ/2 = τ/2 by ring] at half
    have z : p.y.v (τ/2) = 0 := by
      rw [equality_vertical g.hs hv ha hj h e rfl ht]
      change -(V*s) + prim (Position1D.profile A J τ) (τ/2) = 0
      linarith
    have ac : p.y.a (τ/2) = peak A J τ := by
      rw [(equality_accel g.hs hv ha hj h e rfl ht).2]
      change Position1D.profile A J τ (τ/2) = _
      simp [Position1D.profile, peak, show τ-τ/2 = τ/2 by ring]
    have b := d.cross h hω _ ht
    rw [z, ac, (equality_forward g.toAngle hv ha hj h e rfl ht).1, zero_mul, sub_zero,
      zero_pow (by decide : 2 ≠ 0), add_zero] at b
    change peak A J τ ≤ _
    apply le_of_mul_le_mul_left _ (mul_pos hv g.hc)
    linarith [(le_abs_self _).trans b]
  · rintro ⟨rfl, rfl, fit⟩
    have h := sweep_safe g.toAngle hv pulse
    exact ⟨_, h, sweep_trip pulse, rate_of_forward g hv h (sweep_trip pulse)
      (peak_cross g.toAngle hv ha hj hω fit) (fun _ _ => by
        simpa [sweep, ramp] using mul_pos hv g.hc)⟩

theorem rate_peak_isLeast (g : Turn θ c s) (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (hω : 0 ≤ ω) (fit : peak A J (duration s V A J) ≤ ω*(V*c)) :
    let l := leg s V A J
    IsLeast (times c s V A J l l (Rate θ ω)) (duration s V A J) :=
  ⟨(rate_attains_iff g hv ha hj hω).mpr ⟨rfl, rfl, fit⟩,
   fun _ ⟨_, h, e, _⟩ => transverse_bound g.hs hv ha hj h e⟩

/-- Stretched rolling sweep under a chosen smaller acceleration cap. -/
theorem rate_rolling_upper {B : ℝ} (g : Turn θ c s) (hv : 0 < V) (hb : 0 < B)
    (ha : B ≤ A) (hj : 0 < J) (hω : 0 ≤ ω) (fit : B ≤ ω*(V*c))
    (ht : duration s V B J ≤ T) :
    ∃ p, Safe V A J T p ∧ Trip c s V (V*T/2) (V*T/2) T p ∧ Rate θ ω T p ∧ rolling T p := by
  obtain ⟨a, k⟩ := pulse_at (show 0 < 2*(V*s) by have := g.hs; positivity) hb hj ht
  have h := sweep_safe g.toAngle hv k
  refine ⟨_, { h with accel := fun z hz => (h.accel z hz).trans (pow_le_pow_left₀ hb.le ha 2) },
    sweep_trip k, sweep_rate g hv k hω fit, fun t _ => ?_⟩
  simp only [sweep, ramp, zero_mul, add_zero]
  exact add_pos_of_pos_of_nonneg (pow_pos (mul_pos hv g.hc) 2) (sq_nonneg _)

/-- A rolling witness beats *all* stopped trips, also off the exact
matched family. No optimality or existence assumption on either class. -/
theorem rolling_beats_stops {B : ℝ} (g : Turn θ c s) (hv : 0 < V) (hb : 0 < B)
    (ha : B ≤ A) (hj : 0 < J) (hω : 0 ≤ ω) (fit : B ≤ ω*(V*c))
    (ht : duration s V B J ≤ T) (fast : T ≤ 2*Jerk1D.tStar V A J) :
    let l := V*T/2
    (∃ p, Safe V A J T p ∧ Trip c s V l l T p ∧ Rate θ ω T p ∧ rolling T p) ∧
    ∀ U q, Safe V A J U q → Trip c s V l l U q → Rate θ ω U q → Stopped U q → T < U :=
  ⟨rate_rolling_upper g hv hb ha hj hω fit ht, fun _ _ h e d stop =>
    fast.trans_lt (stopped_strict g hv (hb.trans_le ha) hj h e d stop)⟩

end Trajectories.BlendAstra
