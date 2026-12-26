/- Non-vacuous numerical instances, checked over the reals. -/
import Mathlib.Analysis.Real.Pi.Bounds
import Trajectories.Blends.BlendAstraPolynomial

noncomputable section
namespace Trajectories.BlendAstra
open Set
open scoped Real

/-- A sharp turn with a small disk: feasible, necessarily slows outside
the disk, and the transverse lower bound is strict on each path. -/
theorem tight_example :
    let c : ℝ := 7/25
    let s : ℝ := 24/25
    let l : ℝ := 5/8
    let r : ℝ := 2/25
    (587/250 : ℝ) ∈ times c s 1 1 10 l l (Disk c s l l r) ∧
    ∀ T p, Safe 1 1 10 T p → Trip c s 1 l l T p → Disk c s l l r T p →
      101/50 < T ∧ ∃ t ∈ Ioo 0 T, r^2 < p.x.x t^2+p.y.x t^2 ∧ p.x.v t^2+p.y.v t^2 < 1 := by
  have g : Angle (7/25) (24/25) := by constructor <;> norm_num
  have fit : leg (24/25) (1/4) 1 10 ≤ 2/25 := by norm_num [leg, duration, Jerk1D.tStar]
  have long : Jerk1D.tStar (1-1/4) 1 10 ≤ flank 1 (1/4) (leg (24/25) (1/4) 1 10) (5/8) := by
    norm_num [flank, leg, duration, Jerk1D.tStar]
  constructor
  · have k := disk_upper g (by norm_num) (by norm_num) (by norm_num) (by norm_num) fit long long
    norm_num [flank, leg, duration, Jerk1D.tStar] at k ⊢
    exact k
  intro T p h e d
  have hv : (0 : ℝ) < 1 := by norm_num
  have hj : (0 : ℝ) < 10 := by norm_num
  have lo := transverse_bound g.hs hv hv hj h e
  have no := (disk_attains_iff (L := 5/8) (M := 5/8) (r := 2/25) g hv hv hj (by norm_num)).not.mpr
    (by norm_num [leg, duration, Jerk1D.tStar])
  obtain ⟨u, w, f, _, t, ht, out, slow⟩ :=
    tight_disk_slows g hv hv (by norm_num) (by norm_num) (by norm_num) h e d (by norm_num)
  refine ⟨?_, t, ⟨ht.1, ht.2.trans_le f.atTime.2⟩, out, by simpa using slow⟩
  have lt := lo.lt_of_ne fun eq => no (eq.symm ▸ (show T ∈
    times (7/25) (24/25) 1 1 10 (5/8) (5/8) (Disk (7/25) (24/25) (5/8) (5/8) (2/25))
      from ⟨p, h, e, d⟩))
  norm_num [duration, Jerk1D.tStar] at lt
  exact lt

/-- Same data as the former eight-second claim. Every trip takes more
than ten seconds. The charged stopped construction takes more than 18,
and there is a rolling trip taking less than 18. -/
theorem stop_example :
    let θ := 5*π/6
    let c := Real.cos (θ/2)
    let s := Real.sin (θ/2)
    let l := 1/c+1
    let τ := 8 + θ/(1/4)
    (∀ T ∈ times c s 1 1 1 l l (Rate θ (1/4)), 10 < T) ∧
    18 < τ ∧ (∃ p, Safe 1 1 1 τ p ∧ Trip c s 1 l l τ p ∧ Rate θ (1/4) τ p ∧ Stopped τ p) ∧
    ∃ T < (18:ℝ), ∃ p, Safe 1 1 1 T p ∧ Trip c s 1 l l T p ∧ Rate θ (1/4) T p ∧ rolling T p := by
  let θ := 5*π/6
  let c := Real.cos (θ/2)
  let s := Real.sin (θ/2)
  let l := 1/c+1
  have pos : 0 < θ := by unfold θ; positivity
  have lt : θ < π := by unfold θ; linarith [Real.pi_pos]
  have g : Turn θ c s := turn_of_angle pos lt
  have hc := g.hc
  have hv : (0 : ℝ) < 1 := by norm_num
  have tau : Jerk1D.tStar 1 1 1 = 2 := by norm_num [Jerk1D.tStar]
  have time : flank 1 0 (1/c) l = 2 := by unfold l flank; ring
  have long : Jerk1D.tStar 1 1 1 ≤ flank 1 0 (1/c) l := by rw [time, tau]
  refine ⟨?_, ?_, ?_, ?_⟩
  · rintro T ⟨p, h, _, d⟩
    have k := rate_time_bound pos lt h.time d
    unfold θ at k
    linarith [Real.pi_gt_three]
  · linarith [Real.pi_gt_three]
  · have k := stopped_upper g hv hv hv (show (0 : ℝ) < 1/4 by norm_num) hv le_rfl
      (show 0 < 1/c by positivity) (by rw [tau, div_mul_cancel₀ _ hc.ne']; norm_num) long long
    rw [time, tau, show (2 : ℝ)+2*2+2 = 8 by norm_num] at k
    exact k
  · have cosθ : Real.cos θ = -(Real.sqrt 3 / 2) := by
      rw [show θ = π - π/6 by unfold θ; ring, Real.cos_pi_sub, Real.cos_pi_div_six]
    have half : Real.cos θ = 2*c^2-1 := by
      simpa only [mul_div_cancel₀ θ (by norm_num : (2 : ℝ) ≠ 0)] using Real.cos_two_mul (θ/2)
    have root : 1732/1000 ≤ Real.sqrt 3 ∧ Real.sqrt 3 ≤ 1733/1000 := by
      constructor
      · exact le_of_sq_le_sq (by rw [Real.sq_sqrt (by norm_num)]; norm_num) (by positivity)
      · rw [Real.sqrt_le_iff]; norm_num
    have cb : 8/31 < c ∧ c < 13/50 := by
      constructor <;> nlinarith [root.1, root.2]
    have unit : c^2+s^2 = 1 := g.unit
    have lo : 37/10*c ≤ s := le_of_sq_le_sq (by linarith [root.1]) g.hs.le
    have hi : s ≤ 15/4*c := le_of_sq_le_sq (by linarith [root.2]) (by positivity)
    have ll : 50/13 < 1/c := (lt_div_iff₀ hc).mpr (by linarith [cb.2])
    have lu : 1/c < 31/8 := (div_lt_iff₀ hc).mpr (by linarith [cb.1])
    have fl : Jerk1D.tStar (1-1/2) 1 1 ≤ flank 1 (1/2) (1/2*15/2) l := by
      have k : Real.sqrt ((1-1/2)/1) ≤ 71/100 := by rw [Real.sqrt_le_iff]; norm_num
      unfold Jerk1D.tStar flank l
      rw [le_div_iff₀ (by norm_num : (0 : ℝ) < 1+1/2)]
      split_ifs <;> linarith
    have small : flank 1 (1/2) (1/2*15/2) l < 3/2 := by
      unfold flank l
      rw [div_lt_iff₀ (by norm_num : (0 : ℝ) < 1+1/2)]
      linarith
    have trip := Poly.rolling_trip g lo hi fl
    exact ⟨_, by linarith, trip⟩

end Trajectories.BlendAstra
