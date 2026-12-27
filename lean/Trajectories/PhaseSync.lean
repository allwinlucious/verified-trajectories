/-
docs/math.md, chapter 6, "On a straight line": phase synchronization.

The axes move along a straight line in joint space: axis `i` follows `u i` times one scalar motion. Its limits
hold exactly when the scalar motion holds the tightest scaled limits `min V i / |u i|`, so the fastest
straight-line motion is the fastest scalar motion, and it is never faster than time synchronization.
-/
import Trajectories.ManyAxes
import Trajectories.Position1D

namespace Trajectories.PhaseSync

open MeasureTheory intervalIntegral Set
open Trajectories.Durations
open PositionJerkState1D (vel BoundaryMotion)

variable {ι : Type*} [Fintype ι] {u V A J : ι → ℝ} {d s0 c0 sf cf T x : ℝ}

/-- The axes that move. -/
noncomputable def support (u : ι → ℝ) : Finset ι := Finset.univ.filter fun i => u i ≠ 0

lemma mem_support {i : ι} : i ∈ support u ↔ u i ≠ 0 := by simp [support]

/-- The tightest scaled limit, `min L i / |u i|` over the axes that move. -/
noncomputable def lineLimit (u L : ι → ℝ) (h : (support u).Nonempty) : ℝ :=
  (support u).inf' h fun i => L i / |u i|

/-- A scaled bound holds on every axis exactly when the scalar holds the tightest one. -/
theorem forall_abs_mul_le_iff {L : ι → ℝ} (hu : (support u).Nonempty) (hL : ∀ i, 0 ≤ L i) :
    (∀ i, |u i * x| ≤ L i) ↔ |x| ≤ lineLimit u L hu := by
  unfold lineLimit
  rw [Finset.le_inf'_iff]
  constructor
  · intro h i hi
    rw [le_div_iff₀ (abs_pos.mpr (mem_support.mp hi)), mul_comm, ← abs_mul]
    exact h i
  · intro h i
    by_cases e : u i = 0
    · simpa [e] using hL i
    have := h i (mem_support.mpr e)
    rw [le_div_iff₀ (abs_pos.mpr e), mul_comm, ← abs_mul] at this
    exact this

/-- **A scaled bound on a change holds on every axis exactly when the scalar holds the tightest one.** This is
the form of an acceleration limit on a velocity and of a jerk limit on an acceleration. -/
theorem forall_change_le_iff {b : ℝ → ℝ} {K : ι → ℝ} (hu : (support u).Nonempty) (hK : ∀ i, 0 ≤ K i)
    (s t : ℝ) :
    (∀ i, |u i * b t - u i * b s| ≤ K i * |t - s|) ↔ |b t - b s| ≤ lineLimit u K hu * |t - s| := by
  simp_rw [← mul_sub]
  rcases (abs_nonneg (t - s)).eq_or_lt with e | pos
  · have ts : t = s := sub_eq_zero.mp (abs_eq_zero.mp e.symm)
    simp [ts]
  have scale : lineLimit u K hu * |t - s| = lineLimit u (fun i => K i * |t - s|) hu := by
    unfold lineLimit
    apply le_antisymm
    · refine Finset.le_inf' _ _ fun i hi => ?_
      rw [mul_div_right_comm]
      exact mul_le_mul_of_nonneg_right (Finset.inf'_le _ hi) pos.le
    · obtain ⟨i, hi, e⟩ := Finset.exists_mem_eq_inf' hu fun i => K i / |u i|
      rw [e, ← mul_div_right_comm]
      exact Finset.inf'_le (fun i => K i * |t - s| / |u i|) hi
  rw [scale]
  exact forall_abs_mul_le_iff hu fun i => mul_nonneg (hK i) pos.le

/-- The velocity of a scaled acceleration from a scaled start is the scaled velocity. -/
lemma vel_line (k s0 : ℝ) (b : ℝ → ℝ) (t : ℝ) :
    vel (k * s0) (fun s => k * b s) t = k * vel s0 b t := by
  simp [vel, PositionJerk1D.velocity, intervalIntegral.integral_const_mul, mul_add]

theorem line_motion_iff_of_bounds {b : ℝ → ℝ} {L : ι → Recovery.Bounds} {M : Recovery.Bounds}
    (hu : (support u).Nonempty) (hj : ∀ i, 0 ≤ (L i).j) (e : M.j = lineLimit u (fun i => (L i).j) hu)
    (hv : ∀ {y : ℝ}, (∀ i, u i * y ∈ Icc (L i).vMin (L i).vMax) ↔ y ∈ Icc M.vMin M.vMax)
    (ha : ∀ {y : ℝ}, (∀ i, u i * y ∈ Icc (L i).aMin (L i).aMax) ↔ y ∈ Icc M.aMin M.aMax) :
    (∀ i, Recovery.Motion (L i) (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) T fun t => u i * b t) ↔
      Recovery.Motion M d s0 c0 sf cf T b := by
  have hu' := hu
  obtain ⟨k, hk⟩ := hu'
  have k0 := mem_support.mp hk
  have disp (i : ι) : (∫ t in (0)..T, vel (u i * s0) (fun s => u i * b s) t) =
      u i * ∫ t in (0)..T, vel s0 b t := by
    simp_rw [vel_line, intervalIntegral.integral_const_mul]
  constructor
  · intro h
    have m := h k
    refine ⟨m.time_nonneg, mul_left_cancel₀ k0 m.acc_start, mul_left_cancel₀ k0 m.acc_end,
      fun s hs t ht => ?_, fun t ht => ha.mp fun i => (h i).acc_bound t ht,
      fun t ht => ?_, ?_, ?_⟩
    · rw [e]
      exact (forall_change_le_iff hu hj s t).mp
        fun i => (h i).jerk s hs t ht
    · exact hv.mp fun i => vel_line (u i) s0 b t ▸ (h i).vel_bound t ht
    · exact mul_left_cancel₀ k0 ((vel_line _ _ _ _).symm.trans m.vel_end)
    · exact mul_left_cancel₀ k0 ((disp k).symm.trans m.displacement)
  · intro m i
    refine ⟨m.time_nonneg, by simp only [m.acc_start], by simp only [m.acc_end],
      fun s hs t ht => ?_, fun t ht => ha.mpr (m.acc_bound t ht) i, fun t ht => ?_,
      by rw [vel_line, m.vel_end], by rw [disp, m.displacement]⟩
    · exact (forall_change_le_iff hu hj s t).mpr (by rw [← e]; exact m.jerk s hs t ht) i
    · rw [vel_line]
      exact hv.mpr (m.vel_bound t ht) i

/-- **Straight-line motions are exactly scalar motions** (position control with a jerk limit): every axis keeps
its limits following `u i` times the scalar acceleration `b` exactly when `b` keeps the scaled ones. -/
theorem line_motion_iff {b : ℝ → ℝ} (hu : (support u).Nonempty) (hV : ∀ i, 0 ≤ V i)
    (hA : ∀ i, 0 ≤ A i) (hJ : ∀ i, 0 ≤ J i) :
    (∀ i, BoundaryMotion (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) (V i) (A i) (J i) T
        fun t => u i * b t) ↔
      BoundaryMotion d s0 c0 sf cf (lineLimit u V hu) (lineLimit u A hu) (lineLimit u J hu) T b := by
  apply line_motion_iff_of_bounds (L := fun i => .symmetric (V i) (A i) (J i)) hu hJ rfl
  · intro y
    simpa only [Recovery.Bounds.symmetric, mem_Icc, ← abs_le] using forall_abs_mul_le_iff (x := y) hu hV
  · intro y
    simpa only [Recovery.Bounds.symmetric, mem_Icc, ← abs_le] using forall_abs_mul_le_iff (x := y) hu hA

/-- **Straight-line motions are exactly scalar motions** without a jerk limit: `v` is the scalar velocity. -/
theorem line_moves_iff {v : ℝ → ℝ} (hu : (support u).Nonempty) (hV : ∀ i, 0 ≤ V i)
    (hA : ∀ i, 0 ≤ A i) :
    (∀ i, PositionState1D.Moves (u i * d) (u i * s0) (u i * sf) (V i) (A i) T fun t => u i * v t) ↔
      PositionState1D.Moves d s0 sf (lineLimit u V hu) (lineLimit u A hu) T v := by
  have hu' := hu
  obtain ⟨k, hk⟩ := hu'
  have k0 := mem_support.mp hk
  have acc (r s : ℝ) := forall_change_le_iff (b := v) hu hA r s
  constructor
  · intro h
    obtain ⟨hT, h0, he, _, _, hd⟩ := h k
    refine ⟨hT, mul_left_cancel₀ k0 h0, mul_left_cancel₀ k0 he,
      fun s hs => (forall_abs_mul_le_iff hu hV).mp fun i => (h i).2.2.2.1 s hs,
      fun r hr s hs => (acc r s).mp fun i => (h i).2.2.2.2.1 r hr s hs, ?_⟩
    rw [intervalIntegral.integral_const_mul] at hd
    exact mul_left_cancel₀ k0 hd
  · rintro ⟨hT, h0, he, hv, ha, hd⟩ i
    refine ⟨hT, by simp only [h0], by simp only [he],
      fun s hs => (forall_abs_mul_le_iff hu hV).mpr (hv s hs) i,
      fun r hr s hs => (acc r s).mpr (ha r hr s hs) i, ?_⟩
    rw [intervalIntegral.integral_const_mul, hd]

/-- The durations of straight-line motions: one scalar acceleration serves every axis. -/
def LineFeasible (u V A J : ι → ℝ) (d s0 c0 sf cf : ℝ) : Set ℝ :=
  {T | ∃ b : ℝ → ℝ, ∀ i, BoundaryMotion (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) (V i) (A i)
    (J i) T fun t => u i * b t}

/-- **The straight-line durations are the scalar problem's,** so the fastest of one is the fastest of the
other. -/
theorem lineFeasible_eq (hu : (support u).Nonempty) (hV : ∀ i, 0 ≤ V i) (hA : ∀ i, 0 ≤ A i)
    (hJ : ∀ i, 0 ≤ J i) :
    LineFeasible u V A J d s0 c0 sf cf =
      {T | ∃ b, BoundaryMotion d s0 c0 sf cf (lineLimit u V hu) (lineLimit u A hu)
        (lineLimit u J hu) T b} :=
  Set.ext fun _ => exists_congr fun _ => line_motion_iff hu hV hA hJ

omit [Fintype ι] in
/-- **Phase synchronization is never faster than time synchronization:** a straight-line motion is a
synchronized motion. -/
theorem line_subset_common :
    LineFeasible u V A J d s0 c0 sf cf ⊆
      ⋂ i, {T | ∃ a, BoundaryMotion (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) (V i)
        (A i) (J i) T a} :=
  fun _ ⟨_, h⟩ => mem_iInter.mpr fun i => ⟨_, h i⟩

/-- When the collinear scalar problem and the other `Time` axes share a duration, there is a least one. -/
theorem phase_with_time_exists_isLeast {κ : Type*} {S : Set ℝ} {F : κ → Set ℝ}
    (hS : IsClosed S) (hF : ∀ k, IsClosed (F k)) (h0 : S ⊆ Ici 0)
    (hne : (S ∩ ⋂ k, F k).Nonempty) : ∃ T, IsLeast (S ∩ ⋂ k, F k) T :=
  ⟨_, (hS.inter (isClosed_iInter hF)).isLeast_csInf hne ⟨0, fun _ h => h0 h.1⟩⟩

/-! ### The collinear scalar problem can be infeasible although every axis alone is not -/

/-- Two axes with `u = (1, 1)`, `v0 = 1/2`, `a0 = 1`, at rest at the end. The first has `V = 1`, `J = 100`; the
second `V = 10`, `J = 1/10`. The scalar problem has `V = 1` and `J = 1/10`, and no motion at any duration. -/
theorem scalar_infeasible {d T : ℝ} {b : ℝ → ℝ} :
    ¬ BoundaryMotion d (1 / 2) 1 0 0 1 1 (1 / 10) T b := by
  intro h
  have j := h.jerk 0 ⟨le_rfl, h.time_nonneg⟩
  have long : 10 ≤ T := by
    have := j T ⟨h.time_nonneg, le_rfl⟩
    rw [h.acc_start, h.acc_end, sub_zero, abs_of_nonneg h.time_nonneg] at this
    norm_num at this
    linarith
  have one : (1 : ℝ) ∈ Icc 0 T := ⟨zero_le_one, by linarith⟩
  have c : ContinuousOn b (Icc 0 1) :=
    (PositionJerk1D.continuousOn_of_jerk (by norm_num) h.jerk).mono
      (Icc_subset_Icc le_rfl one.2)
  have low : (∫ _ in (0 : ℝ)..1, (9 / 10 : ℝ)) ≤ ∫ s in (0)..1, b s := by
    refine integral_mono_on zero_le_one intervalIntegrable_const
      (c.intervalIntegrable_of_Icc zero_le_one) fun s hs => ?_
    have := j s ⟨hs.1, hs.2.trans one.2⟩
    rw [h.acc_start, sub_zero, abs_of_nonneg hs.1, abs_le] at this
    linarith [this.1, hs.2]
  have v := le_of_abs_le (h.abs_vel 1 one)
  rw [vel, PositionJerk1D.velocity] at v
  rw [intervalIntegral.integral_const, smul_eq_mul] at low
  linarith

/-- Yet each axis alone reaches the target. -/
theorem each_axis_feasible {d : ℝ} :
    (∃ T a, BoundaryMotion d (1 / 2) 1 0 0 1 1 100 T a) ∧
      ∃ T a, BoundaryMotion d (1 / 2) 1 0 0 10 1 (1 / 10) T a := by
  constructor
  · have h := PositionJerkGeneral1D.fastest_isLeast (D := d) (v0 := 1 / 2) (a0 := 1) (vf := 0)
      (af := 0) (V := 1) (A := 1) (J := 100) one_pos one_pos (by norm_num) (by norm_num [abs_of_pos])
      (by norm_num) (by norm_num) (by norm_num)
      (by norm_num [PositionJerkGeneral1D.settled, abs_of_pos])
      (by norm_num [PositionJerkGeneral1D.settled])
    exact ⟨_, h.1⟩
  · have h := PositionJerkGeneral1D.fastest_isLeast (D := d) (v0 := 1 / 2) (a0 := 1) (vf := 0)
      (af := 0) (V := 10) (A := 1) (J := 1 / 10) (by norm_num) one_pos (by norm_num)
      (by norm_num [abs_of_pos]) (by norm_num) (by norm_num) (by norm_num)
      (by norm_num [PositionJerkGeneral1D.settled, abs_of_pos])
      (by norm_num [PositionJerkGeneral1D.settled])
    exact ⟨_, h.1⟩

/-! ### The example where the straight line is slower -/

/-- Time synchronization of `D = (10, 10)`, `vMax = (1, 100)`, `aMax = (10, 1/2)`, rest to rest, takes
`10.1`. -/
theorem example_time :
    IsLeast ({T | ∃ v, Position1D.Moves 10 1 10 T v} ∩ {T | ∃ v, Position1D.Moves 10 100 (1 / 2) T v})
      (101 / 10) := by
  have h1 : Position1D.tStar 10 1 10 = 101 / 10 := by
    rw [Position1D.tStar, Jerk1D.tStar, ite_eq_right (by norm_num)]; norm_num
  have h2 : Position1D.tStar 10 100 (1 / 2) ≤ 101 / 10 := by
    rw [Position1D.tStar, Jerk1D.tStar, ite_eq_left (by norm_num)]
    have : Real.sqrt (10 / (1 / 2)) ≤ 9 / 2 := by
      rw [Real.sqrt_le_left (by norm_num)]; norm_num
    linarith
  have e1 : {T | ∃ v, Position1D.Moves 10 1 10 T v} = Ici (101 / 10) := by
    ext T
    rw [← h1]
    exact Position1D.exists_moves_iff (by norm_num) one_pos (by norm_num)
  have e2 : {T | ∃ v, Position1D.Moves 10 100 (1 / 2) T v} =
      Ici (Position1D.tStar 10 100 (1 / 2)) := by
    ext T
    exact Position1D.exists_moves_iff (by norm_num) (by norm_num) (by norm_num)
  rw [e1, e2, Ici_inter_Ici, sup_of_le_left h2]
  exact isLeast_Ici

/-- The straight line of the same example is limited by `V = 1` and `A = 1/2` and takes `12`. -/
theorem example_line :
    IsLeast {T | ∃ v, Position1D.Moves 10 1 (1 / 2) T v} 12 := by
  have h : Position1D.tStar 10 1 (1 / 2) = 12 := by
    rw [Position1D.tStar, Jerk1D.tStar, ite_eq_right (by norm_num)]; norm_num
  rw [← h]
  exact Position1D.fastest_isLeast (by norm_num) one_pos (by norm_num)

end Trajectories.PhaseSync
