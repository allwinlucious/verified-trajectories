/-
spec/many-axes-modes.md: the common duration of many axes.

- A common duration always exists under the validity conditions, so the least one is attained with no
  nonemptiness hypothesis (position control with and without a jerk limit, velocity control, and groups that
  mix them).
- Where it is: at an explicit candidate duration of one of the axes.
- The two examples where it is larger than every axis's own fastest time.
- An axis whose target is at rest can wait; a velocity that is linear after an axis ends is within limits when
  both of its ends are.
-/
import Trajectories.Durations
import Trajectories.SyncGeneral
import Trajectories.PositionState1D

namespace Trajectories.ManyAxes

open MeasureTheory intervalIntegral Set
open Trajectories.Durations
open PositionJerkState1D (vel BoundaryMotion)

/-! ### Position control with a jerk limit -/

section Jerk

variable {n : ℕ} {D v0 a0 vf af V A J : Fin n → ℝ}

/-- The validity conditions of one position-controlled axis, with the two directional conditions. -/
structure Valid (v0 a0 vf af V A J : ℝ) : Prop where
  v_pos : 0 < V
  a_pos : 0 < A
  j_pos : 0 < J
  v0_le : |v0| ≤ V
  a0_le : |a0| ≤ A
  vf_le : |vf| ≤ V
  af_le : |af| ≤ A
  start : |PositionJerkGeneral1D.settled v0 a0 J| ≤ V
  target : |PositionJerkGeneral1D.settled vf (-af) J| ≤ V

/-- One valid axis has every long enough duration. -/
theorem Valid.eventuallyAll {D v0 a0 vf af V A J : ℝ} (h : Valid v0 a0 vf af V A J) :
    EventuallyAll {T | ∃ a, PositionJerkGeneral1D.Motion D v0 a0 vf af V A J T a} :=
  PositionJerkGeneral1D.eventually_exists_motion h.v_pos h.a_pos h.j_pos h.v0_le h.a0_le h.vf_le
    h.af_le h.start h.target

/-- **A common duration always exists, and the least one is `tSync`.** -/
theorem sync_exists_isLeast [NeZero n] (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) :
    IsLeast (SyncGeneral.Common D v0 a0 vf af V A J) (SyncGeneral.tSync D v0 a0 vf af V A J) := by
  refine SyncGeneral.sync_isLeast D v0 a0 vf af V A J (fun i => (h i).j_pos) ?_
  obtain ⟨B, hB⟩ := eventuallyAll_iInter (F := SyncGeneral.Feasible D v0 a0 vf af V A J)
    (fun i => (h i).eventuallyAll)
  exact ⟨B, hB (mem_Ici.mpr le_rfl)⟩

/-- **The common duration is a candidate root of one axis,** and that axis has infeasible durations just
below it. So it is the least candidate, over all axes, that every axis can meet. -/
theorem tSync_mem_roots [NeZero n] (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) :
    ∃ i, LeftEdge (SyncGeneral.Feasible D v0 a0 vf af V A J i)
        (SyncGeneral.tSync D v0 a0 vf af V A J) ∧
      SyncGeneral.tSync D v0 a0 vf af V A J ∈
        PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) := by
  have : Nonempty (Fin n) := ⟨⟨0, Nat.pos_of_ne_zero (NeZero.ne n)⟩⟩
  obtain ⟨i, hi⟩ := exists_leftEdge_of_isLeast_common
    (F := SyncGeneral.Feasible D v0 a0 vf af V A J)
    (fun _ _ ⟨_, m⟩ => m.time_nonneg) (sync_exists_isLeast h)
  exact ⟨i, hi, PositionJerkGeneral1D.frontier_feasible_subset_roots (h i).v_pos (h i).a_pos
    (h i).j_pos (h i).v0_le (h i).a0_le (h i).vf_le (h i).af_le (h i).start (h i).target
    hi.mem_frontier⟩

end Jerk

/-! ### Velocity control, and groups that mix the two -/

/-- The validity conditions of one velocity-controlled axis. -/
structure ValidVelocity (a0 af A J : ℝ) : Prop where
  a_pos : 0 < A
  j_pos : 0 < J
  a0_le : |a0| ≤ A
  af_le : |af| ≤ A

/-- **Position and velocity axes in one group always have a least common duration.** -/
theorem mixed_exists_isLeast {ι κ : Type*} [Finite ι] [Finite κ] [Nonempty (ι ⊕ κ)]
    {D v0 a0 vf af V A J : ι → ℝ} {w0 b0 wf bf B K : κ → ℝ}
    (hp : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i))
    (hq : ∀ k, ValidVelocity (b0 k) (bf k) (B k) (K k)) :
    ∃ T, IsLeast
      ((⋂ i, {T | ∃ a, PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i)
          (J i) T a}) ∩
        ⋂ k, {T | ∃ a, VelocityState1D.Motion (w0 k) (b0 k) (wf k) (bf k) (B k) (K k) T a}) T := by
  let F : ι ⊕ κ → Set ℝ := Sum.elim
    (fun i => {T | ∃ a, PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i)
      (J i) T a})
    (fun k => {T | ∃ a, VelocityState1D.Motion (w0 k) (b0 k) (wf k) (bf k) (B k) (K k) T a})
  have eq : (⋂ x, F x) = (⋂ i, F (.inl i)) ∩ ⋂ k, F (.inr k) := by
    ext t
    simp only [mem_iInter, mem_inter_iff, Sum.forall]
  have main : ∃ T, IsLeast (⋂ x, F x) T := by
    refine exists_isLeast_common ?_ ?_ ?_
    · rintro (i | k)
      · exact PositionJerkGeneral1D.closed_feasible (hp i).j_pos continuous_id continuous_const
      · exact VelocityState1D.feasible_closed (hq k).a_pos (hq k).j_pos (hq k).a0_le (hq k).af_le
    · rintro (i | k)
      · exact (hp i).eventuallyAll
      · exact VelocityState1D.eventually_exists_motion (hq k).a_pos (hq k).j_pos (hq k).a0_le
          (hq k).af_le
    · rintro (i | k) t ⟨_, m⟩
      · exact m.time_nonneg
      · exact m.1
  obtain ⟨T, hT⟩ := main
  rw [eq] at hT
  exact ⟨T, hT⟩

/-! ### Position control without a jerk limit -/

/-- The feasible durations of one acceleration-limited position axis. -/
def AccelFeasible (D v0 vf V A : ℝ) : Set ℝ := {T | ∃ v, PositionState1D.Moves D v0 vf V A T v}

section Accel

variable {D v0 vf V A T : ℝ}

theorem accel_feasible_closed (hV : 0 < V) (hA : 0 < A) (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    IsClosed (AccelFeasible D v0 vf V A) := by
  have eq : AccelFeasible D v0 vf V A = {T | PositionState1D.FeasibleDuration D v0 vf V A T} :=
    Set.ext fun T => PositionState1D.exists_motion_iff hV hA h0 hf
  rw [eq]
  unfold PositionState1D.FeasibleDuration
  simp only [ofPred_and]
  refine isClosed_Ici.inter (IsClosed.inter ?_ ?_) <;>
  · refine isOpen_compl_iff.mp ?_
    simp only [compl_ofPred, not_not, ofPred_and]
    refine isOpen_const.inter (isOpen_const.inter (isOpen_const.inter (isOpen_const.inter ?_)))
    exact isOpen_Ioi.inter isOpen_Iio

theorem accel_eventuallyAll (hV : 0 < V) (hA : 0 < A) (h0 : |v0| ≤ V) (hf : |vf| ≤ V) :
    EventuallyAll (AccelFeasible D v0 vf V A) := by
  refine Filter.eventually_atTop.mp (?_ : ∀ᶠ T in Filter.atTop, T ∈ AccelFeasible D v0 vf V A)
  filter_upwards [Filter.eventually_ge_atTop (PositionState1D.tStar D v0 vf V A),
    Filter.eventually_ge_atTop ((v0 + vf + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - A * D)) / A),
    Filter.eventually_ge_atTop
      ((-(v0 + vf) + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + A * D)) / A)] with T h1 h2 h3
  exact (PositionState1D.exists_motion_iff hV hA h0 hf).mpr
    ⟨h1, fun h => not_lt.mpr h2 h.2.2.2.2.2, fun h => not_lt.mpr h3 h.2.2.2.2.2⟩

/-- **The only durations with infeasible durations just below are the fastest time and the right ends of the
two possible blocked intervals.** -/
theorem accel_leftEdge (hV : 0 < V) (hA : 0 < A) (h0 : |v0| ≤ V) (hf : |vf| ≤ V)
    (h : LeftEdge (AccelFeasible D v0 vf V A) T) :
    T = PositionState1D.tStar D v0 vf V A ∨
      T = (v0 + vf + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - A * D)) / A ∨
      T = (-(v0 + vf) + 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + A * D)) / A := by
  have F := (PositionState1D.exists_motion_iff (D := D) (T := T) hV hA h0 hf).mp h.1
  rcases F.1.eq_or_lt with e | lt
  · exact Or.inl e.symm
  right
  by_contra hn
  obtain ⟨n1, n2⟩ := not_or.mp hn
  -- A blocked interval that does not end at `T` stays clear of a neighbourhood below `T`.
  have clear {p : Prop} {l r : ℝ} (hr : T ≠ r) (hT : ¬(p ∧ l < T ∧ T < r)) :
      ∀ᶠ t in nhdsWithin T (Iio T), ¬(p ∧ l < t ∧ t < r) := by
    by_cases hp : p
    swap
    · exact Filter.Eventually.of_forall fun _ h => hp h.1
    rcases le_or_gt T l with c | c
    · filter_upwards [self_mem_nhdsWithin] with t ht h
      exact not_lt.mpr (c.trans' (le_of_lt ht)) h.2.1
    have hrT : r < T := (not_lt.mp fun x => hT ⟨hp, c, x⟩).lt_of_ne' hr
    filter_upwards [nhdsWithin_le_nhds (Ioi_mem_nhds hrT)] with t ht h
    exact lt_asymm ht h.2.2
  have c1 := clear (p := 0 < v0 ∧ 0 < vf ∧ PositionState1D.dRamp v0 vf A ≤ D ∧
      D < (v0 ^ 2 + vf ^ 2) / (2 * A))
    (l := (v0 + vf - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 - A * D)) / A) n1
    (by simpa only [and_assoc] using F.2.1)
  have c2 := clear (p := v0 < 0 ∧ vf < 0 ∧ -((v0 ^ 2 + vf ^ 2) / (2 * A)) < D ∧
      D ≤ PositionState1D.dRamp v0 vf A)
    (l := (-(v0 + vf) - 2 * Real.sqrt ((v0 ^ 2 + vf ^ 2) / 2 + A * D)) / A) n2
    (by simpa only [and_assoc] using F.2.2)
  have : ∀ᶠ t in nhdsWithin T (Iio T), t ∈ AccelFeasible D v0 vf V A := by
    filter_upwards [c1, c2, nhdsWithin_le_nhds (Ioi_mem_nhds lt)] with t x y z
    exact (PositionState1D.exists_motion_iff hV hA h0 hf).mpr
      ⟨le_of_lt z, by simpa only [and_assoc] using x, by simpa only [and_assoc] using y⟩
  obtain ⟨l, hl, hsub⟩ := mem_nhdsLT_iff_exists_Ioo_subset.mp this
  obtain ⟨t, ht, hF⟩ := h.2 (T - l) (sub_pos.mpr hl)
  rw [sub_sub_cancel] at ht
  exact hF (hsub ht)

end Accel

/-- **Acceleration-limited axes have a least common duration, and it is one axis's fastest time or the right end
of one of its blocked intervals.** -/
theorem accel_sync {ι : Type*} [Finite ι] [Nonempty ι] {D v0 vf V A : ι → ℝ} (hV : ∀ i, 0 < V i)
    (hA : ∀ i, 0 < A i) (h0 : ∀ i, |v0 i| ≤ V i) (hf : ∀ i, |vf i| ≤ V i) :
    ∃ T, IsLeast (⋂ i, AccelFeasible (D i) (v0 i) (vf i) (V i) (A i)) T ∧
      ∃ i, T = PositionState1D.tStar (D i) (v0 i) (vf i) (V i) (A i) ∨
        T = (v0 i + vf i + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 - A i * D i)) / A i ∨
        T = (-(v0 i + vf i) + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 + A i * D i)) / A i := by
  have h0F : ∀ i, AccelFeasible (D i) (v0 i) (vf i) (V i) (A i) ⊆ Ici 0 :=
    fun _ _ ⟨_, m⟩ => m.1
  obtain ⟨T, hT⟩ := exists_isLeast_common
    (fun i => accel_feasible_closed (D := D i) (hV i) (hA i) (h0 i) (hf i))
    (fun i => accel_eventuallyAll (hV i) (hA i) (h0 i) (hf i)) h0F
  obtain ⟨i, hi⟩ := exists_leftEdge_of_isLeast_common h0F hT
  exact ⟨T, hT, i, accel_leftEdge (hV i) (hA i) (h0 i) (hf i) hi⟩

/-! ### Axes that can wait, and axes that end early -/

/-- **An axis that ends at rest can wait there:** every duration above a feasible one is feasible. -/
theorem rest_target_wait {D v0 a0 V A J T T' : ℝ} {a : ℝ → ℝ} (hV : 0 ≤ V) (hA : 0 ≤ A)
    (hJ : 0 ≤ J) (h : BoundaryMotion D v0 a0 0 0 V A J T a) (hT : T ≤ T') :
    ∃ b, BoundaryMotion D v0 a0 0 0 V A J T' b := by
  have wait : BoundaryMotion 0 0 0 0 0 V A J (T' - T) (fun _ => 0) := by
    refine ⟨sub_nonneg.mpr hT, ?_, ?_, rfl, rfl, ?_, ?_, ?_⟩
    · simp [vel, PositionJerk1D.velocity]
    · simp [vel, PositionJerk1D.velocity]
    · intro t _; simp [vel, PositionJerk1D.velocity, hV]
    · intro t _; simp [hA]
    · intro x _ y _; simp [mul_nonneg hJ (abs_nonneg _)]
  obtain ⟨b, hb⟩ := h.join wait hJ
  rw [add_zero, add_sub_cancel] at hb
  exact ⟨b, hb⟩

/-- **The velocity test of an axis that ends early is exact:** a velocity that changes linearly after the end
is within `[vMin, vMax]` on all of `[0, d]` when it is at both ends. -/
theorem continuation_within {vf af vMin vMax d t : ℝ} (h0 : vf ∈ Icc vMin vMax)
    (hd : vf + af * d ∈ Icc vMin vMax) (ht : t ∈ Icc 0 d) : vf + af * t ∈ Icc vMin vMax := by
  obtain ⟨t0, td⟩ := ht
  rcases le_total 0 af with s | s
  · exact ⟨by linarith [h0.1, mul_nonneg s t0], by linarith [hd.2, mul_le_mul_of_nonneg_left td s]⟩
  · exact ⟨by linarith [hd.1, mul_le_mul_of_nonpos_left td s],
      by linarith [h0.2, mul_nonpos_of_nonpos_of_nonneg s t0]⟩

/-! ### The two examples where the common duration exceeds every fastest time -/

/-- Acceleration-limited: `{0} ∪ [4, ∞)` for the first axis. -/
theorem blocked_accel_first : AccelFeasible 0 1 1 1 1 = {0} ∪ Ici 4 := by
  ext T
  have s : Real.sqrt 1 = 1 := Real.sqrt_one
  have key := PositionState1D.exists_motion_iff (D := 0) (v0 := 1) (vf := 1) (vMax := 1) (aMax := 1)
    (T := T) one_pos one_pos (by norm_num) (by norm_num)
  refine key.trans ?_
  norm_num [PositionState1D.FeasibleDuration, PositionState1D.tStar, PositionState1D.dRamp,
    PositionState1D.tMin, s]
  constructor
  · rintro ⟨h0, h⟩
    rcases h0.eq_or_lt with e | l
    · exact Or.inl e.symm
    · exact Or.inr (h l)
  · rintro (rfl | h)
    · norm_num
    · exact ⟨by linarith, fun _ => h⟩

/-- Acceleration-limited: `[2, ∞)` for the second axis. -/
theorem blocked_accel_second : AccelFeasible 1 0 0 1 1 = Ici 2 := by
  ext T
  have key := PositionState1D.exists_motion_iff (D := 1) (v0 := 0) (vf := 0) (vMax := 1) (aMax := 1)
    (T := T) one_pos one_pos (by norm_num) (by norm_num)
  refine key.trans ?_
  norm_num [PositionState1D.FeasibleDuration, PositionState1D.tStar, PositionState1D.dRamp,
    PositionState1D.dSatPos, PositionState1D.tMin, Real.sqrt_one]

/-- **The acceleration-limited example: the common duration is `4`.** -/
theorem blocked_accel_common :
    IsLeast (AccelFeasible 0 1 1 1 1 ∩ AccelFeasible 1 0 0 1 1) 4 := by
  rw [blocked_accel_first, blocked_accel_second]
  refine ⟨⟨Or.inr (mem_Ici.mpr le_rfl), by norm_num⟩, ?_⟩
  rintro t ⟨h | h, h2⟩
  · rw [mem_singleton_iff] at h
    rw [mem_Ici] at h2
    linarith
  · exact h

/-- Jerk-limited, first axis: `D = 0`, `v0 = vf = 0`, `a0 = af = 1`, all limits `1`. No duration strictly
between `0` and `4` joins the velocities. -/
theorem blocked_jerk_gap {D T : ℝ} {a : ℝ → ℝ} (h : BoundaryMotion D 0 1 0 1 1 1 1 T a) (h0 : 0 < T) :
    4 ≤ T := by
  by_contra hlt
  have m : VelocityState1D.Motion 0 1 0 1 1 1 T a :=
    ⟨h.time_nonneg, h.acc_start, h.acc_end, h.acc_bound, h.jerk_bound, h.vel_end⟩
  have low := (m.allowed one_pos).2.1
  have c : Continuous (VelocityState1D.H 1 1 1 1 T) := by
    unfold VelocityState1D.H; fun_prop
  have left : (∫ s in (0)..T / 2, (1 - s)) ≤ ∫ s in (0)..T / 2, VelocityState1D.H 1 1 1 1 T s := by
    refine integral_mono_on (by linarith) ((by fun_prop : Continuous fun s : ℝ => 1 - s)
      |>.intervalIntegrable _ _) (c.intervalIntegrable _ _) fun s _ => ?_
    unfold VelocityState1D.H
    exact le_max_of_le_right (le_max_of_le_left (by linarith))
  have right : (∫ s in T / 2..T, (1 - (T - s))) ≤
      ∫ s in T / 2..T, VelocityState1D.H 1 1 1 1 T s := by
    refine integral_mono_on (by linarith) ((by fun_prop : Continuous fun s : ℝ => 1 - (T - s))
      |>.intervalIntegrable _ _) (c.intervalIntegrable _ _) fun s _ => ?_
    unfold VelocityState1D.H
    exact le_max_of_le_right (le_max_of_le_right (by linarith))
  have e1 : (∫ s in (0)..T / 2, (1 - s)) = T / 2 - (T / 2) ^ 2 / 2 := by
    rw [intervalIntegral.integral_sub intervalIntegrable_const intervalIntegrable_id,
      intervalIntegral.integral_const, integral_id, smul_eq_mul]
    ring
  have e2 : (∫ s in T / 2..T, (1 - (T - s))) = T / 2 - (T / 2) ^ 2 / 2 := by
    rw [intervalIntegral.integral_comp_sub_left (fun x : ℝ => 1 - x) T, sub_self, sub_half]
    exact e1
  have split := integral_add_adjacent_intervals (c.intervalIntegrable (μ := volume) 0 (T / 2))
    (c.intervalIntegrable (μ := volume) (T / 2) T)
  nlinarith [mul_pos h0 (show 0 < 4 - T by linarith)]

/-- The first axis of the jerk-limited example has a motion of duration `4`. -/
theorem blocked_jerk_first_four :
    ∃ a, BoundaryMotion 0 0 1 0 1 1 1 1 4 a := by
  let a (s : ℝ) := max (1 - s) (s - 3)
  have ca : Continuous a := by unfold a; fun_prop
  have eL (t : ℝ) (ht : t ≤ 2) : (∫ s in (0)..t, max (1 - s) (s - 3)) = t - t ^ 2 / 2 ∨ t < 0 := by
    by_cases h : t < 0
    · exact Or.inr h
    refine Or.inl ?_
    rw [integral_congr (g := fun s : ℝ => 1 - s) fun s hs => ?_,
      intervalIntegral.integral_sub intervalIntegrable_const intervalIntegrable_id,
      intervalIntegral.integral_const, integral_id, smul_eq_mul]
    · ring
    rw [uIcc_of_le (not_lt.mp h)] at hs
    exact max_eq_left (by linarith [hs.2])
  have low (t : ℝ) (t0 : 0 ≤ t) (ht : t ≤ 2) : vel 0 a t = t - t ^ 2 / 2 := by
    rw [vel, zero_add]
    exact (eL t ht).resolve_right (not_lt.mpr t0)
  have high (t : ℝ) (ht : 2 ≤ t) : vel 0 a t = (t - 3) ^ 2 / 2 - 1 / 2 := by
    have split := integral_add_adjacent_intervals (ca.intervalIntegrable (μ := volume) 0 2)
      (ca.intervalIntegrable (μ := volume) 2 t)
    have first : (∫ s in (0)..2, a s) = 0 := by
      have := low 2 (by norm_num) le_rfl
      rw [vel, zero_add] at this
      exact this.trans (by norm_num)
    have second : (∫ s in (2)..t, a s) = ∫ s in (2)..t, (s - 3) := by
      refine integral_congr fun s hs => ?_
      rw [uIcc_of_le ht] at hs
      exact max_eq_right (by linarith [hs.1])
    rw [vel, zero_add, PositionJerk1D.velocity, ← split, first, zero_add, second,
      intervalIntegral.integral_sub intervalIntegrable_id intervalIntegrable_const,
      intervalIntegral.integral_const, integral_id, smul_eq_mul]
    ring
  have cv : Continuous (vel 0 a) :=
    continuous_const.add (continuous_primitive (fun _ _ => ca.intervalIntegrable _ _) 0)
  refine ⟨a, by norm_num, ?_, ?_, by norm_num [a], by norm_num [a], ?_, ?_, ?_⟩
  · have i1 : (∫ t in (0)..2, vel 0 a t) = 2 / 3 := by
      rw [integral_congr (g := fun t : ℝ => t - t ^ 2 / 2) fun t ht => ?_,
        intervalIntegral.integral_sub intervalIntegrable_id
          ((by fun_prop : Continuous fun t : ℝ => t ^ 2 / 2).intervalIntegrable _ _),
        intervalIntegral.integral_div, integral_id, integral_pow]
      · norm_num
      rw [uIcc_of_le (by norm_num : (0 : ℝ) ≤ 2)] at ht
      exact low t ht.1 ht.2
    have i2 : (∫ t in (2)..4, vel 0 a t) = -(2 / 3) := by
      rw [integral_congr (g := fun t : ℝ => (t - 3) ^ 2 / 2 - 1 / 2) fun t ht => ?_,
        intervalIntegral.integral_sub
          ((by fun_prop : Continuous fun t : ℝ => (t - 3) ^ 2 / 2).intervalIntegrable _ _)
          intervalIntegrable_const,
        intervalIntegral.integral_div, intervalIntegral.integral_comp_sub_right (fun x : ℝ => x ^ 2),
        integral_pow, intervalIntegral.integral_const, smul_eq_mul]
      · norm_num
      rw [uIcc_of_le (by norm_num : (2 : ℝ) ≤ 4)] at ht
      exact high t ht.1
    rw [← integral_add_adjacent_intervals (cv.intervalIntegrable 0 2) (cv.intervalIntegrable 2 4),
      i1, i2, add_neg_cancel]
  · rw [high 4 (by norm_num)]; norm_num
  · intro t ht
    rcases le_total t 2 with h | h
    · rw [low t ht.1 h, abs_le]
      constructor <;> nlinarith [ht.1, sq_nonneg (t - 1)]
    · rw [high t h, abs_le]
      constructor <;> nlinarith [ht.2, sq_nonneg (t - 3)]
  · intro t ht
    rw [abs_le]
    refine ⟨?_, max_le (by linarith [ht.1]) (by linarith [ht.2])⟩
    rcases le_total t 2 with h | h
    · exact le_max_of_le_left (by linarith)
    · exact le_max_of_le_right (by linarith)
  · intro s _ t _
    rw [one_mul]
    refine (abs_max_sub_max_le_max _ _ _ _).trans (max_le ?_ ?_)
    · rw [sub_sub_sub_cancel_left, abs_sub_comm]
    · rw [sub_sub_sub_cancel_right]

/-- The second axis of the jerk-limited example, rest to rest over `1`, has a motion of duration `16/5`. -/
theorem blocked_jerk_second_fast : ∃ a, BoundaryMotion 1 0 0 0 0 1 1 1 (16 / 5) a := by
  have j : (0 : ℝ) < 125 / 128 := by norm_num
  have tr : PositionJerk1D.tr 1 (125 / 128) (5 / 8) = 8 / 5 := by
    have s : Real.sqrt (5 / 8 / (125 / 128)) = 4 / 5 := by
      rw [show (5 / 8 / (125 / 128) : ℝ) = (4 / 5) ^ 2 by norm_num, Real.sqrt_sq (by norm_num)]
    unfold PositionJerk1D.tr Jerk1D.tStar
    rw [ite_eq_left (by norm_num), s]
    norm_num
  obtain ⟨_, up⟩ := PositionJerkState1D.exists_rise (v0 := 0) (vf := 5 / 8) (vMax := 1) (aMax := 1)
    (jMax := 125 / 128) one_pos j (by norm_num) (by norm_num [abs_of_pos]) (by norm_num)
  obtain ⟨_, k⟩ := PositionJerkState1D.exists_rise (v0 := -(5 / 8)) (vf := 0) (vMax := 1)
    (aMax := 1) (jMax := 125 / 128) one_pos j (by norm_num [abs_of_pos]) (by norm_num) (by norm_num)
  have down := PositionJerkGeneral1D.reflection k
  simp only [sub_zero, zero_sub, neg_neg, neg_zero, zero_add, add_zero, tr] at up down
  obtain ⟨b, h⟩ := up.join down j.le
  refine ⟨b, ?_⟩
  have w : BoundaryMotion 1 0 0 0 0 1 1 (125 / 128) (16 / 5) b := by
    convert h using 2 <;> norm_num
  exact ⟨w.time_nonneg, w.displacement, w.vel_end, w.acc_start, w.acc_end, w.vel_bound, w.acc_bound,
    fun s hs t ht => (w.jerk_bound s hs t ht).trans
      (mul_le_mul_of_nonneg_right (by norm_num) (abs_nonneg _))⟩

/-- **The jerk-limited example: the common duration is `4`,** although the first axis can finish at `0` and
the second in `16/5`. -/
theorem blocked_jerk_common :
    IsLeast {T | (∃ a, BoundaryMotion 0 0 1 0 1 1 1 1 T a) ∧
      ∃ a, BoundaryMotion 1 0 0 0 0 1 1 1 T a} 4 ∧
    (∃ a, BoundaryMotion 0 0 1 0 1 1 1 1 0 a) := by
  obtain ⟨b, hb⟩ := blocked_jerk_second_fast
  refine ⟨⟨⟨blocked_jerk_first_four,
    rest_target_wait zero_le_one zero_le_one zero_le_one hb (by norm_num)⟩, ?_⟩, ?_⟩
  · rintro T ⟨⟨a, ha⟩, c, hc⟩
    refine blocked_jerk_gap ha (ha.time_nonneg.lt_of_ne fun e => ?_)
    have := hc.displacement
    rw [← e, intervalIntegral.integral_same] at this
    exact zero_ne_one this
  · exact ⟨fun _ => 1, le_rfl, by simp, by simp [vel, PositionJerk1D.velocity], rfl, rfl,
      fun t ht => by
        obtain rfl : t = 0 := le_antisymm ht.2 ht.1
        simp [vel, PositionJerk1D.velocity],
      fun _ _ => by simp, fun _ _ _ _ => by simp⟩

end Trajectories.ManyAxes
