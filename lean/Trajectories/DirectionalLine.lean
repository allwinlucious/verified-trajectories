/-
spec/many-axes-modes.md, *Phase synchronization*, with the limits per direction of
spec/limits-and-durations.md, section 1: several joints along a straight line.

Joint `i` follows `u i` times one scalar motion. Its limits hold exactly when the scalar motion holds the limits
`lineLimits`: for each limit the tightest over the joints that move, where a joint with `u i < 0` gives its
lower limits to the upper side and its upper limits to the lower side (`line_motion_iff`). So a straight line of
several joints is one joint with limits per direction, and `Directional*.lean` applies to it.

- When the states allow it. The scalar state has to be within `lineLimits`, which asks more than every joint's
  own condition: each joint must stay within its speed limits while the acceleration is taken off at the jerk
  limit of the line, the tightest of all (`within_line_iff`). Then every joint alone is valid too
  (`valid_of_line`). If the scalar settled speed is past a limit, a straight line is shorter than `|c0| / j`
  (`line_short`, `line_short_neg`).
- Then the least duration of a straight line is attained and is the closed form of the scalar joint
  (`line_isLeast`), whether a straight line of a given duration exists is one explicit test
  (`line_feasible_iff`), and the motion of every joint is written down (`line_motion`).
- When it is as fast as the synchronized motion. Never faster (`tSync_le_line`). As fast exactly when the least
  common duration passes the test of the line (`line_fast_iff`), which is also when no candidate of the joints
  below the line's duration passes the test of every joint (`line_fast_iff_candidates`). When one joint sets
  all five limits of the line, every common duration is a duration of a straight line
  (`common_eq_line_of_joint`, `line_fast_of_joint`).
- `example_direction`: a joint that moves against the line gives its lower speed limit to the upper side.
-/
import Trajectories.DirectionalSync
import Trajectories.PhaseSync

namespace Trajectories.DirectionalLine

open MeasureTheory intervalIntegral Set
open Trajectories.Durations
open Recovery (Limits Motion Within durations settled)
open PositionJerkState1D (vel)
open PhaseSync (support mem_support lineLimit vel_line)
open DirectionalSync (Valid Common tSync Passes candidates)

/-! ### An interval divided by a factor -/

/-- For `u ≠ 0`, `u x` lies in an interval exactly when `x` lies in the interval divided by `u`, whose ends
change places when `u` is negative. -/
theorem mul_mem_Icc_iff {u lo hi x : ℝ} (hu : u ≠ 0) (h : lo ≤ hi) :
    u * x ∈ Icc lo hi ↔ x ∈ Icc (min (lo / u) (hi / u)) (max (lo / u) (hi / u)) := by
  rcases lt_or_gt_of_ne hu with n | p
  · have le : hi / u ≤ lo / u := div_le_div_of_nonpos_of_le n.le h
    rw [min_eq_right le, max_eq_left le, mem_Icc, mem_Icc, div_le_iff_of_neg' n, le_div_iff_of_neg' n]
    exact and_comm
  · have le : lo / u ≤ hi / u := div_le_div_of_nonneg_right h p.le
    rw [min_eq_left le, max_eq_right le, mem_Icc, mem_Icc, div_le_iff₀' p, le_div_iff₀' p]

private lemma min_div_neg {u lo hi : ℝ} (hu : u ≠ 0) (l : lo < 0) (r : 0 < hi) :
    min (lo / u) (hi / u) < 0 := by
  rcases lt_or_gt_of_ne hu with n | p
  · exact min_lt_iff.mpr (Or.inr (div_neg_of_pos_of_neg r n))
  · exact min_lt_iff.mpr (Or.inl (div_neg_of_neg_of_pos l p))

private lemma max_div_pos {u lo hi : ℝ} (hu : u ≠ 0) (l : lo < 0) (r : 0 < hi) :
    0 < max (lo / u) (hi / u) := by
  rcases lt_or_gt_of_ne hu with n | p
  · exact lt_max_of_lt_left (div_pos_of_neg_of_neg l n)
  · exact lt_max_of_lt_right (div_pos r p)

variable {ι : Type*} [Fintype ι] {u : ι → ℝ} {L : ι → Limits} {d s0 c0 sf cf T x : ℝ}

/-- **Bounds scaled by `u i` hold on every joint exactly when the scalar is in the tightest interval.** -/
theorem forall_mul_mem_Icc_iff {lo hi : ι → ℝ} (hu : (support u).Nonempty)
    (h : ∀ i, lo i ≤ 0 ∧ 0 ≤ hi i) :
    (∀ i, u i * x ∈ Icc (lo i) (hi i)) ↔
      x ∈ Icc ((support u).sup' hu fun i => min (lo i / u i) (hi i / u i))
        ((support u).inf' hu fun i => max (lo i / u i) (hi i / u i)) := by
  rw [mem_Icc, Finset.sup'_le_iff, Finset.le_inf'_iff]
  constructor
  · intro a
    exact ⟨fun i hi => ((mul_mem_Icc_iff (mem_support.mp hi) ((h i).1.trans (h i).2)).mp (a i)).1,
      fun i hi => ((mul_mem_Icc_iff (mem_support.mp hi) ((h i).1.trans (h i).2)).mp (a i)).2⟩
  · rintro ⟨a, b⟩ i
    by_cases e : u i = 0
    · rw [e, zero_mul]
      exact h i
    · exact (mul_mem_Icc_iff e ((h i).1.trans (h i).2)).mpr
        ⟨a i (mem_support.mpr e), b i (mem_support.mpr e)⟩

/-! ### The limits of the line -/

/-- The limits of the scalar motion along the line: for each limit the tightest over the joints that move. A
joint with `u i < 0` bounds the scalar speed from above by `vMin i / u i` and from below by `vMax i / u i`, and
the same for the acceleration. -/
noncomputable def lineLimits (u : ι → ℝ) (L : ι → Limits) (hu : (support u).Nonempty) : Limits where
  vMin := (support u).sup' hu fun i => min ((L i).vMin / u i) ((L i).vMax / u i)
  vMax := (support u).inf' hu fun i => max ((L i).vMin / u i) ((L i).vMax / u i)
  aMin := (support u).sup' hu fun i => min ((L i).aMin / u i) ((L i).aMax / u i)
  aMax := (support u).inf' hu fun i => max ((L i).aMin / u i) ((L i).aMax / u i)
  j := lineLimit u (fun i => (L i).j) hu
  vMin_neg := by
    rw [Finset.sup'_lt_iff]
    exact fun i hi => min_div_neg (mem_support.mp hi) (L i).vMin_neg (L i).vMax_pos
  vMax_pos := by
    rw [Finset.lt_inf'_iff]
    exact fun i hi => max_div_pos (mem_support.mp hi) (L i).vMin_neg (L i).vMax_pos
  aMin_neg := by
    rw [Finset.sup'_lt_iff]
    exact fun i hi => min_div_neg (mem_support.mp hi) (L i).aMin_neg (L i).aMax_pos
  aMax_pos := by
    rw [Finset.lt_inf'_iff]
    exact fun i hi => max_div_pos (mem_support.mp hi) (L i).aMin_neg (L i).aMax_pos
  j_pos := by
    unfold lineLimit
    rw [Finset.lt_inf'_iff]
    exact fun i hi => div_pos (L i).j_pos (abs_pos.mpr (mem_support.mp hi))

/-- Every joint keeps its speed limits at `u i y` exactly when `y` keeps those of the line. -/
theorem vel_mem_iff (hu : (support u).Nonempty) {y : ℝ} :
    (∀ i, u i * y ∈ Icc (L i).vMin (L i).vMax) ↔
      y ∈ Icc (lineLimits u L hu).vMin (lineLimits u L hu).vMax :=
  forall_mul_mem_Icc_iff hu fun i => ⟨(L i).vMin_neg.le, (L i).vMax_pos.le⟩

/-- Every joint keeps its acceleration limits at `u i y` exactly when `y` keeps those of the line. -/
theorem acc_mem_iff (hu : (support u).Nonempty) {y : ℝ} :
    (∀ i, u i * y ∈ Icc (L i).aMin (L i).aMax) ↔
      y ∈ Icc (lineLimits u L hu).aMin (lineLimits u L hu).aMax :=
  forall_mul_mem_Icc_iff hu fun i => ⟨(L i).aMin_neg.le, (L i).aMax_pos.le⟩

/-- **Straight-line motions are exactly the motions of one scalar joint with limits per direction:** every
joint keeps its limits following `u i` times the scalar acceleration `b` exactly when `b` keeps `lineLimits`. -/
theorem line_motion_iff {b : ℝ → ℝ} (hu : (support u).Nonempty) :
    (∀ i, Motion (L i) (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) T fun t => u i * b t) ↔
      Motion (lineLimits u L hu) d s0 c0 sf cf T b := by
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
      fun s hs t ht => ?_, fun t ht => (acc_mem_iff hu).mp fun i => (h i).acc_bound t ht,
      fun t ht => ?_, ?_, ?_⟩
    · exact (PhaseSync.forall_change_le_iff hu (fun i => (L i).j_pos.le) s t).mp
        fun i => (h i).jerk s hs t ht
    · exact (vel_mem_iff hu).mp fun i => vel_line (u i) s0 b t ▸ (h i).vel_bound t ht
    · exact mul_left_cancel₀ k0 ((vel_line _ _ _ _).symm.trans m.vel_end)
    · exact mul_left_cancel₀ k0 ((disp k).symm.trans m.displacement)
  · intro m i
    refine ⟨m.time_nonneg, by simp only [m.acc_start], by simp only [m.acc_end],
      fun s hs t ht => ?_, fun t ht => (acc_mem_iff hu).mpr (m.acc_bound t ht) i, fun t ht => ?_,
      by rw [vel_line, m.vel_end], by rw [disp, m.displacement]⟩
    · exact (PhaseSync.forall_change_le_iff hu (fun i => (L i).j_pos.le) s t).mpr (m.jerk s hs t ht) i
    · rw [vel_line]
      exact (vel_mem_iff hu).mpr (m.vel_bound t ht) i

/-- The durations of straight-line motions: one scalar acceleration serves every joint. -/
def LineFeasible (u : ι → ℝ) (L : ι → Limits) (d s0 c0 sf cf : ℝ) : Set ℝ :=
  {T | ∃ b : ℝ → ℝ, ∀ i, Motion (L i) (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) T
    fun t => u i * b t}

/-- **The durations of a straight line are those of the scalar joint.** -/
theorem lineFeasible_eq (hu : (support u).Nonempty) :
    LineFeasible u L d s0 c0 sf cf = durations (lineLimits u L hu) d s0 c0 sf cf :=
  Set.ext fun _ => exists_congr fun _ => line_motion_iff hu

omit [Fintype ι] in
/-- **A straight-line motion is a synchronized motion.** -/
theorem line_subset_common :
    LineFeasible u L d s0 c0 sf cf ⊆ Common L (fun i => u i * d) (fun i => u i * s0)
      (fun i => u i * c0) (fun i => u i * sf) (fun i => u i * cf) :=
  fun _ ⟨_, h⟩ => mem_iInter.mpr fun i => ⟨_, h i⟩

/-! ### When the states allow a straight line -/

/-- **The scalar state is within the limits of the line exactly when** every joint is within its acceleration
and speed limits now, and within its speed limits after the acceleration has been taken off at the jerk limit
of the line. -/
theorem within_line_iff (hu : (support u).Nonempty) :
    Within (lineLimits u L hu) s0 c0 ↔
      ∀ i, u i * c0 ∈ Icc (L i).aMin (L i).aMax ∧ u i * s0 ∈ Icc (L i).vMin (L i).vMax ∧
        u i * settled (lineLimits u L hu) s0 c0 ∈ Icc (L i).vMin (L i).vMax := by
  rw [Within, ← acc_mem_iff hu, ← vel_mem_iff hu, ← vel_mem_iff hu]
  exact ⟨fun ⟨a, b, c⟩ i => ⟨a i, b i, c i⟩, fun h => ⟨fun i => (h i).1, fun i => (h i).2.1, fun i => (h i).2.2⟩⟩

/-- Taking an acceleration off under a larger jerk limit changes the speed in the same direction, by no more. -/
private lemma settle_between {s c jl ji lo hi : ℝ} (hl : 0 < jl) (le : jl ≤ ji) (hs : s ∈ Icc lo hi)
    (hw : s + c * |c| / (2 * jl) ∈ Icc lo hi) : s + c * |c| / (2 * ji) ∈ Icc lo hi := by
  have pos : 0 < ji := hl.trans_le le
  have key : c * |c| / (2 * ji) = jl / ji * (c * |c| / (2 * jl)) := by
    field_simp
  have r0 : 0 ≤ jl / ji := (div_pos hl pos).le
  have r1 : jl / ji ≤ 1 := (div_le_one pos).mpr le
  rw [key]
  obtain ⟨s1, s2⟩ := hs
  obtain ⟨w1, w2⟩ := hw
  constructor
  · nlinarith [mul_nonneg (sub_nonneg.mpr r1) (sub_nonneg.mpr s1), mul_nonneg r0 (sub_nonneg.mpr w1)]
  · nlinarith [mul_nonneg (sub_nonneg.mpr r1) (sub_nonneg.mpr s2), mul_nonneg r0 (sub_nonneg.mpr w2)]

/-- The settled speed of a joint is within its limits when that of the scalar is within those of the line. -/
private lemma settled_line (hu : (support u).Nonempty) (i : ι) {s c : ℝ}
    (hs : s ∈ Icc (lineLimits u L hu).vMin (lineLimits u L hu).vMax)
    (hw : s + c * |c| / (2 * (lineLimits u L hu).j) ∈
      Icc (lineLimits u L hu).vMin (lineLimits u L hu).vMax) :
    u i * s + u i * c * |u i * c| / (2 * (L i).j) ∈ Icc (L i).vMin (L i).vMax := by
  by_cases e : u i = 0
  · rw [e]
    simpa using And.intro (L i).vMin_neg.le (L i).vMax_pos.le
  have ui : 0 < |u i| := abs_pos.mpr e
  have ji := (L i).j_pos
  have le : (lineLimits u L hu).j ≤ (L i).j / |u i| :=
    Finset.inf'_le (fun i => (L i).j / |u i|) (mem_support.mpr e)
  have eq : u i * s + u i * c * |u i * c| / (2 * (L i).j) =
      u i * (s + c * |c| / (2 * ((L i).j / |u i|))) := by
    rw [abs_mul]
    field_simp
  rw [eq]
  exact (vel_mem_iff hu).mpr (settle_between (lineLimits u L hu).j_pos le hs hw) i

/-- **When the scalar problem is valid, every joint alone is valid.** The converse fails: the tightest speed
limit and the tightest jerk limit may come from different joints (`PhaseSync.scalar_infeasible`). -/
theorem valid_of_line (hu : (support u).Nonempty) (hv : Valid (lineLimits u L hu) s0 c0 sf cf) (i : ι) :
    Valid (L i) (u i * s0) (u i * c0) (u i * sf) (u i * cf) := by
  obtain ⟨⟨hc, hs, hw⟩, hf, hg, ht⟩ := hv
  refine ⟨⟨(acc_mem_iff hu).mpr hc i, (vel_mem_iff hu).mpr hs i, settled_line hu i hs hw⟩,
    (acc_mem_iff hu).mpr hf i, (vel_mem_iff hu).mpr hg i, ?_⟩
  have t := settled_line hu i (s := sf) (c := -cf) hg
    (by rwa [abs_neg, neg_mul, neg_div, ← sub_eq_add_neg])
  rwa [mul_neg, abs_neg, neg_mul, neg_div, ← sub_eq_add_neg] at t

/-- With the scalar settled speed above the limit of the line, a straight line is shorter than `c0 / j`. -/
theorem line_short (hu : (support u).Nonempty) (hc : 0 < c0)
    (hw : (lineLimits u L hu).vMax < settled (lineLimits u L hu) s0 c0)
    (hT : T ∈ LineFeasible u L d s0 c0 sf cf) : T < c0 / (lineLimits u L hu).j := by
  rw [lineFeasible_eq hu] at hT
  obtain ⟨b, m⟩ := hT
  exact Recovery.motion_short hc hw m

/-- The same below the lower limit of the line. -/
theorem line_short_neg (hu : (support u).Nonempty) (hc : c0 < 0)
    (hw : settled (lineLimits u L hu) s0 c0 < (lineLimits u L hu).vMin)
    (hT : T ∈ LineFeasible u L d s0 c0 sf cf) : T < -c0 / (lineLimits u L hu).j := by
  rw [lineFeasible_eq hu] at hT
  obtain ⟨b, m⟩ := hT
  exact Recovery.motion_short_neg hc hw m

/-! ### The fastest straight line, the test and the motion -/

section
variable (hu : (support u).Nonempty) (hv : Valid (lineLimits u L hu) s0 c0 sf cf)
include hv

/-- **Whether a straight line of duration `T` exists is the explicit test of the scalar joint.** -/
theorem line_feasible_iff :
    T ∈ LineFeasible u L d s0 c0 sf cf ↔ Directional.Feasible (lineLimits u L hu) d s0 c0 sf cf T := by
  rw [lineFeasible_eq hu]
  exact Directional.feasible_iff hv.start hv.af_mem hv.vf_mem hv.target

/-- **The fastest straight line:** its duration is the closed form of the scalar joint, the least of finitely
many durations that the rows of the table give. -/
theorem line_isLeast :
    IsLeast (LineFeasible u L d s0 c0 sf cf) (Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf) := by
  rw [lineFeasible_eq hu]
  exact Directional.closed_isLeast hv.start hv.af_mem hv.vf_mem hv.target

/-- **The straight-line motion, written down:** joint `i` follows `u i` times the motion of the scalar joint. -/
theorem line_motion (hT : Directional.Feasible (lineLimits u L hu) d s0 c0 sf cf T) (i : ι) :
    Motion (L i) (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) T
      fun t => u i * Directional.accel (lineLimits u L hu) d s0 c0 sf cf T t :=
  (line_motion_iff hu).mpr (Directional.accel_motion hv.start hv.af_mem hv.vf_mem hv.target hT) i

/-! ### When the straight line is as fast as the synchronized motion -/

/-- **A straight line is never faster than the synchronized motion.** -/
theorem tSync_le_line :
    tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
        (fun i => u i * cf) ≤ Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf :=
  haveI : Nonempty ι := ⟨hu.choose⟩
  (DirectionalSync.tSync_isLeast fun i => valid_of_line hu hv i).2
    (line_subset_common (line_isLeast hu hv).1)

/-- **The straight line is as fast as the synchronized motion exactly when the least common duration passes the
test of the line:** one test at one duration. -/
theorem line_fast_iff :
    Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf =
        tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
          (fun i => u i * cf) ↔
      Directional.Feasible (lineLimits u L hu) d s0 c0 sf cf
        (tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
          (fun i => u i * cf)) :=
  ⟨fun e => e ▸ (line_feasible_iff hu hv).mp (line_isLeast hu hv).1,
    fun p => le_antisymm ((line_isLeast hu hv).2 ((line_feasible_iff hu hv).mpr p)) (tSync_le_line hu hv)⟩

/-- **The same with the candidates of the joints:** the straight line is as fast exactly when no candidate
duration below the line's passes the test of every joint. -/
theorem line_fast_iff_candidates :
    Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf =
        tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
          (fun i => u i * cf) ↔
      ∀ t ∈ candidates L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0)
          (fun i => u i * sf) (fun i => u i * cf),
        t < Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf →
          ¬Passes L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
            (fun i => u i * cf) t := by
  have : Nonempty ι := ⟨hu.choose⟩
  have valid := fun i => valid_of_line hu hv i
  have search := DirectionalSync.tSync_isLeast_search (D := fun i => u i * d) valid
  constructor
  · intro e t _ lt p
    rw [e] at lt
    exact not_le.mpr lt ((DirectionalSync.tSync_isLeast valid).2 ((DirectionalSync.passes_iff valid).mp p))
  · intro none
    refine le_antisymm (not_lt.mp fun lt => none _ search.1.1 lt search.1.2.2) (tSync_le_line hu hv)

end

/-! ### One joint sets the limits of the line -/

/-- The limits that joint `k` alone puts on the scalar motion. -/
noncomputable def jointLimits (u : ι → ℝ) (L : ι → Limits) (k : ι) (hk : u k ≠ 0) : Limits :=
  lineLimits (fun _ : Unit => u k) (fun _ => L k) ⟨(), mem_support.mpr hk⟩

omit [Fintype ι] in
/-- One joint follows `u k` times a scalar motion exactly when the scalar keeps that joint's scaled limits. -/
theorem joint_motion_iff {k : ι} (hk : u k ≠ 0) {b : ℝ → ℝ} :
    Motion (L k) (u k * d) (u k * s0) (u k * c0) (u k * sf) (u k * cf) T (fun t => u k * b t) ↔
      Motion (jointLimits u L k hk) d s0 c0 sf cf T b :=
  ⟨fun m => (line_motion_iff (u := fun _ : Unit => u k) (L := fun _ => L k)
      ⟨(), mem_support.mpr hk⟩).mp fun _ => m,
    fun m => (line_motion_iff (u := fun _ : Unit => u k) (L := fun _ => L k)
      ⟨(), mem_support.mpr hk⟩).mpr m ()⟩

omit [Fintype ι] in
/-- The durations of joint `k` alone are those of the scalar under that joint's scaled limits. -/
theorem durations_joint {k : ι} (hk : u k ≠ 0) :
    durations (jointLimits u L k hk) d s0 c0 sf cf =
      durations (L k) (u k * d) (u k * s0) (u k * c0) (u k * sf) (u k * cf) := by
  ext T
  constructor
  · rintro ⟨b, m⟩
    exact ⟨_, (joint_motion_iff hk).mpr m⟩
  · rintro ⟨g, m⟩
    refine ⟨fun t => g t / u k, (joint_motion_iff hk).mp ?_⟩
    have e : (fun t => u k * (g t / u k)) = g := funext fun t => mul_div_cancel₀ _ hk
    rw [e]
    exact m

/-- **When one joint sets all five limits of the line, every common duration is a duration of a straight
line,** and both are the durations of that joint alone. -/
theorem common_eq_line_of_joint (hu : (support u).Nonempty) {k : ι} (hk : u k ≠ 0)
    (e : lineLimits u L hu = jointLimits u L k hk) :
    Common L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
        (fun i => u i * cf) = LineFeasible u L d s0 c0 sf cf ∧
      LineFeasible u L d s0 c0 sf cf =
        durations (L k) (u k * d) (u k * s0) (u k * c0) (u k * sf) (u k * cf) := by
  have line : LineFeasible u L d s0 c0 sf cf =
      durations (L k) (u k * d) (u k * s0) (u k * c0) (u k * sf) (u k * cf) := by
    rw [lineFeasible_eq hu, e, durations_joint]
  refine ⟨Subset.antisymm ?_ line_subset_common, line⟩
  rw [line]
  exact iInter_subset (fun i => durations (L i) (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf)) k

/-- **Then the straight line is as fast as the synchronized motion.** -/
theorem line_fast_of_joint (hu : (support u).Nonempty) {k : ι} (hk : u k ≠ 0)
    (e : lineLimits u L hu = jointLimits u L k hk) (hv : Valid (lineLimits u L hu) s0 c0 sf cf) :
    Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf =
      tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
        (fun i => u i * cf) := by
  have least := line_isLeast (d := d) hu hv
  rw [← (common_eq_line_of_joint (d := d) (s0 := s0) (c0 := c0) (sf := sf) (cf := cf) hu hk e).1] at least
  exact least.csInf_eq.symm

/-! ### An example: the direction of a joint matters -/

/-- The first joint of the example: its speed stays in `[-1, 2]`. -/
def exampleFirst : Limits :=
  ⟨-1, 2, -1, 1, 1, by norm_num, by norm_num, by norm_num, by norm_num, by norm_num⟩

/-- The second joint of the example: its speed stays in `[-2, 6]`. -/
def exampleSecond : Limits :=
  ⟨-2, 6, -1, 1, 1, by norm_num, by norm_num, by norm_num, by norm_num, by norm_num⟩

/-- **A joint that moves against the line gives its lower limit to the upper side.** With `u = (1, -2)` the
second joint moves twice as fast as the scalar and the other way. The scalar speed must stay in `[-1, 1]`:
`-1` is the lower limit of the first joint, and `1` is the lower limit `-2` of the second joint divided by `-2`.
A program that divided the upper limits only would allow `2`. -/
theorem example_direction (hu : (support fun i : Bool => if i then (-2 : ℝ) else 1).Nonempty) :
    (lineLimits (fun i : Bool => if i then (-2 : ℝ) else 1)
        (fun i => if i then exampleSecond else exampleFirst) hu).vMin = -1 ∧
      (lineLimits (fun i : Bool => if i then (-2 : ℝ) else 1)
        (fun i => if i then exampleSecond else exampleFirst) hu).vMax = 1 := by
  set M := lineLimits (fun i : Bool => if i then (-2 : ℝ) else 1)
    (fun i => if i then exampleSecond else exampleFirst) hu
  have key (y : ℝ) := vel_mem_iff (L := fun i : Bool => if i then exampleSecond else exampleFirst) hu
    (y := y)
  have one := (key 1).mp fun i => by cases i <;> norm_num [exampleFirst, exampleSecond]
  have neg := (key (-1)).mp fun i => by cases i <;> norm_num [exampleFirst, exampleSecond]
  have order : M.vMin ≤ M.vMax := (M.vMin_neg.trans M.vMax_pos).le
  have top : (-2 : ℝ) * M.vMax ∈ Icc (-2 : ℝ) 6 := (key M.vMax).mpr ⟨order, le_rfl⟩ true
  have bot : (1 : ℝ) * M.vMin ∈ Icc (-1 : ℝ) 2 := (key M.vMin).mpr ⟨le_rfl, order⟩ false
  constructor <;> linarith [one.1, one.2, neg.1, neg.2, top.1, top.2, bot.1, bot.2]

end Trajectories.DirectionalLine
