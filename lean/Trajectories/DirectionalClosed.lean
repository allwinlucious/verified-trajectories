/-
spec/limits-and-durations.md, section 1, with a jerk limit: limits per direction, any jerk limit, from any state
within the limits to any target that passes the directional condition.

- `feasible_iff`: a motion of duration `T` exists exactly when `Feasible` holds, a test with comparisons and
  square roots only. `accel` is such a motion (`accel_motion`), with at most twelve switch times
  (`accel_phased`).
- `closed_isLeast`: the least duration is `tClosed`, the least of the finitely many durations that the rows of
  the spec's table give (`roots`, `roots_finite`, `tClosed_eq_min'`).
- `tStar_isLeast_touch`: it is also the first duration at which the distance is exactly the furthest reach in
  one of the two directions, which needs no polynomial root to state.
- `frontier_subset_roots`: every end of an interval of feasible durations is one of those candidates.
- `rest_missing`: the table as it was written has no row for an axis that is at its target already.
- `tStar_written`: that is all it missed. A least duration that is positive is a row of the table as written.
-/
import Trajectories.DirectionalFixed
import Trajectories.DirectionalRoots

namespace Trajectories.Directional

open MeasureTheory intervalIntegral Set PositionJerk1D Filter Topology
open PositionJerkState1D (vel)
open PositionJerkGeneral1D (base offset gain area total Phased)
open Recovery (Limits Motion Within settled durations)

noncomputable section

variable {D v a w f lo V P N T : ℝ}

/-- **A contact is a duration at which `D` is the reach:** the test of a candidate duration needs comparisons
and square roots only. -/
theorem upper_iff_reach (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) :
    Upper D v a w f V P N T ↔ Joins v a w f P N T ∧ D = reach v a w f V P N T := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  constructor
  · intro hu
    have great := hu.greatest hv hw
    obtain ⟨g, hg⟩ := great.1
    have dom := hg.domain
    exact ⟨(joins_iff hP hN ha hf).mpr dom, great.unique (reach_isGreatest hP hN dom hv hw)⟩
  · rintro ⟨hT, rfl⟩
    exact ⟨_, _, _, _, _, contact_fits hP hN ((joins_iff hP hN ha hf).mp hT) hv hw, rfl⟩

/-! ### Any jerk limit -/

variable {L : Limits} {v0 a0 vf af : ℝ}

/-- A motion under `L`, divided by the jerk limit. -/
theorem unit_of_motion {g : ℝ → ℝ} (m : Motion L D v0 a0 vf af T g) :
    UnitMotion (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.vMax/L.j)
      (L.aMax/L.j) (-L.aMin/L.j) T (fun t => g t / L.j) := by
  have hj := L.j_pos
  have hv (t) : vel (v0/L.j) (fun x => g x / L.j) t = vel v0 g t / L.j := by
    simp [vel, velocity, intervalIntegral.integral_div, add_div]
  refine ⟨m.time_nonneg, ?_, ?_, fun s hs t ht => ?_, fun t ht => ?_, fun t ht => ?_,
    by rw [hv, m.vel_end], ?_⟩
  · show g 0 / L.j = a0 / L.j
    rw [m.acc_start]
  · show g T / L.j = af / L.j
    rw [m.acc_end]
  · show |g t / L.j - g s / L.j| ≤ 1 * |t - s|
    rw [← sub_div, abs_div, abs_of_pos hj, div_le_iff₀ hj, one_mul, mul_comm]
    exact m.jerk s hs t ht
  · obtain ⟨b1, b2⟩ := m.acc_bound t ht
    show -(-L.aMin/L.j) ≤ g t / L.j ∧ g t / L.j ≤ L.aMax / L.j
    refine ⟨?_, div_le_div_of_nonneg_right b2 hj.le⟩
    rw [show -(-L.aMin/L.j) = L.aMin/L.j by ring]
    exact div_le_div_of_nonneg_right b1 hj.le
  · obtain ⟨b1, b2⟩ := m.vel_bound t ht
    rw [hv]
    exact ⟨div_le_div_of_nonneg_right b1 hj.le, div_le_div_of_nonneg_right b2 hj.le⟩
  · simp_rw [hv, intervalIntegral.integral_div, m.displacement]

/-- A motion at jerk limit `1`, multiplied by the jerk limit of `L`. -/
theorem motion_of_unit {g : ℝ → ℝ}
    (m : UnitMotion (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.vMax/L.j)
      (L.aMax/L.j) (-L.aMin/L.j) T g) :
    Motion L D v0 a0 vf af T (fun t => L.j * g t) := by
  have hj := L.j_pos
  have hv (t) : vel v0 (fun x => L.j * g x) t = L.j * vel (v0/L.j) g t := by
    simp [vel, velocity, intervalIntegral.integral_const_mul, mul_add, mul_div_cancel₀ _ hj.ne']
  have back (x : ℝ) : L.j * (x / L.j) = x := mul_div_cancel₀ _ hj.ne'
  refine ⟨m.time_nonneg, ?_, ?_, fun s hs t ht => ?_, fun t ht => ?_, fun t ht => ?_, ?_, ?_⟩
  · show L.j * g 0 = a0
    rw [m.acc_start, back]
  · show L.j * g T = af
    rw [m.acc_end, back]
  · show |L.j * g t - L.j * g s| ≤ L.j * |t - s|
    rw [← mul_sub, abs_mul, abs_of_pos hj]
    have b := m.jerk s hs t ht
    rw [one_mul] at b
    exact mul_le_mul_of_nonneg_left b hj.le
  · obtain ⟨b1, b2⟩ := m.acc_bound t ht
    rw [show -(-L.aMin/L.j) = L.aMin/L.j by ring] at b1
    show L.aMin ≤ L.j * g t ∧ L.j * g t ≤ L.aMax
    exact ⟨(back _).symm.trans_le (mul_le_mul_of_nonneg_left b1 hj.le),
      (mul_le_mul_of_nonneg_left b2 hj.le).trans_eq (back _)⟩
  · obtain ⟨b1, b2⟩ := m.vel_bound t ht
    rw [hv]
    exact ⟨(back _).symm.trans_le (mul_le_mul_of_nonneg_left b1 hj.le),
      (mul_le_mul_of_nonneg_left b2 hj.le).trans_eq (back _)⟩
  · rw [hv, m.vel_end, back]
  · simp_rw [hv, intervalIntegral.integral_const_mul, m.displacement, back]

/-- A state within the limits of `L`, divided by the jerk limit. -/
theorem safe_of_within (h : Within L v0 a0) :
    Safe (L.vMin/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) (v0/L.j) (a0/L.j) := by
  have hj := L.j_pos
  obtain ⟨⟨a1, a2⟩, ⟨v1, v2⟩, s1, s2⟩ := h
  have e : v0/L.j + a0/L.j*|a0/L.j|/2 = settled L v0 a0 / L.j := by
    unfold settled
    rw [abs_div, abs_of_pos hj]
    field_simp
  refine ⟨?_, div_le_div_of_nonneg_right a2 hj.le, div_le_div_of_nonneg_right v1 hj.le,
    div_le_div_of_nonneg_right v2 hj.le, ?_, ?_⟩
  · rw [show -(-L.aMin/L.j) = L.aMin/L.j by ring]
    exact div_le_div_of_nonneg_right a1 hj.le
  · rw [e]; exact div_le_div_of_nonneg_right s1 hj.le
  · rw [e]; exact div_le_div_of_nonneg_right s2 hj.le

/-- A target that passes the directional condition of the spec, divided by the jerk limit and read backwards
in time. -/
theorem safe_of_target (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) :
    Safe (L.vMin/L.j) (L.vMax/L.j) (-L.aMin/L.j) (L.aMax/L.j) (vf/L.j) (-(af/L.j)) := by
  have hj := L.j_pos
  have e : vf/L.j + -(af/L.j)*|-(af/L.j)|/2 = (vf - af * |af| / (2 * L.j)) / L.j := by
    rw [abs_neg, abs_div, abs_of_pos hj]
    field_simp
    ring
  refine ⟨neg_le_neg (div_le_div_of_nonneg_right haf.2 hj.le), ?_,
    div_le_div_of_nonneg_right hvf.1 hj.le, div_le_div_of_nonneg_right hvf.2 hj.le, ?_, ?_⟩
  · rw [show -L.aMin/L.j = -(L.aMin/L.j) by ring]
    exact neg_le_neg (div_le_div_of_nonneg_right haf.1 hj.le)
  · rw [e]; exact div_le_div_of_nonneg_right hwf.1 hj.le
  · rw [e]; exact div_le_div_of_nonneg_right hwf.2 hj.le

/-- **The explicit test that one axis has a motion of duration `T`:** the end states can be joined in that
time, and `D` lies between the furthest reaches of the two directions. -/
def Feasible (L : Limits) (D v0 a0 vf af T : ℝ) : Prop :=
  Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ∧
    -reachBack (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ≤ D/L.j ∧
    D/L.j ≤ reach (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) T

/-- The acceleration at time `t` of the motion of duration `T`. -/
def accel (L : Limits) (D v0 a0 vf af T t : ℝ) : ℝ :=
  L.j * between (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.vMax/L.j)
    (L.aMax/L.j) (-L.aMin/L.j) T t

/-- All speed- and phase-admissible rows of the table, in seconds: those of the upper envelope and, for the
mirrored axis, those of the lower one. -/
def roots (L : Limits) (D v0 a0 vf af : ℝ) : Set ℝ :=
  {t | Root (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) t ∨
    Root (-(D/L.j)) (-(v0/L.j)) (-(a0/L.j)) (-(vf/L.j)) (-(af/L.j)) (-(L.vMin/L.j)) (-L.aMin/L.j)
      (L.aMax/L.j) t}

/-- The closed form of the least duration: the least candidate of the table. -/
def tClosed (L : Limits) (D v0 a0 vf af : ℝ) : ℝ := sInf (roots L D v0 a0 vf af)

private lemma pos_P (L : Limits) : 0 < L.aMax/L.j := div_pos L.aMax_pos L.j_pos
private lemma pos_N (L : Limits) : 0 < -L.aMin/L.j := div_pos (neg_pos.mpr L.aMin_neg) L.j_pos
private lemma pos_V (L : Limits) : 0 < L.vMax/L.j := div_pos L.vMax_pos L.j_pos
private lemma pos_V' (L : Limits) : 0 < -(L.vMin/L.j) :=
  neg_pos.mpr (div_neg_of_neg_of_pos L.vMin_neg L.j_pos)

/-- The candidate set of the closed form is finite in both directions. -/
theorem roots_finite (L : Limits) (D v0 a0 vf af : ℝ) : (roots L D v0 a0 vf af).Finite :=
  (root_finite (pos_P L) (pos_N L)).union (root_finite (pos_N L) (pos_P L))

section
variable (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax)
include h haf hvf hwf

/-- **Feasible durations with limits per direction, by explicit comparisons.** -/
theorem feasible_iff : (∃ g, Motion L D v0 a0 vf af T g) ↔ Feasible L D v0 a0 vf af T := by
  have l := safe_of_within h
  have r := safe_of_target haf hvf hwf
  refine Iff.trans ⟨?_, ?_⟩ (motion_iff (pos_P L) (pos_N L) l r)
  · rintro ⟨g, m⟩
    exact ⟨_, unit_of_motion m⟩
  · rintro ⟨g, m⟩
    exact ⟨_, motion_of_unit m⟩

/-- **The motion with limits per direction, written down.** -/
theorem accel_motion (hT : Feasible L D v0 a0 vf af T) :
    Motion L D v0 a0 vf af T (accel L D v0 a0 vf af T) :=
  motion_of_unit (motion_at (pos_P L) (pos_N L) (safe_of_within h) (safe_of_target haf hvf hwf)
    hT.1 hT.2.1 hT.2.2)

/-- **Its phases:** at most thirteen, each of constant jerk within the limit. -/
theorem accel_phased (hT : Feasible L D v0 a0 vf af T) :
    Phased (betweenBreaks (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.vMax/L.j)
      (L.aMax/L.j) (-L.aMin/L.j) T) L.j T (accel L D v0 a0 vf af T) := by
  have ph := between_phased (pos_P L) (pos_N L) (safe_of_within h) (safe_of_target haf hvf hwf)
    hT.1 hT.2.1 hT.2.2
  intro x y hx hxy hy free
  obtain ⟨c, m, hm, e⟩ := ph x y hx hxy hy free
  refine ⟨L.j*c, L.j*m, ?_, fun s hs => ?_⟩
  · rw [abs_mul, abs_of_pos L.j_pos]
    exact mul_le_of_le_one_right L.j_pos.le hm
  · unfold accel
    rw [e s hs]; ring

/-- **The least duration is the least duration that passes the explicit test.** -/
theorem tStar_isLeast_feasible :
    IsLeast {T | Feasible L D v0 a0 vf af T} (Recovery.tStar L D v0 a0 vf af) := by
  have least := Recovery.fastest_isLeast h haf hvf hwf D
  have e : {T | Feasible L D v0 a0 vf af T} = durations L D v0 a0 vf af := by
    ext T
    exact (feasible_iff h haf hvf hwf).symm
  rw [e]
  exact least

/-- The least duration of the motions at jerk limit `1` is the same. -/
private lemma unit_least :
    IsLeast {t | ∃ b, UnitMotion (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j)
      (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) t b} (Recovery.tStar L D v0 a0 vf af) := by
  have least := Recovery.fastest_isLeast h haf hvf hwf D
  obtain ⟨g, hg⟩ := least.1
  exact ⟨⟨_, unit_of_motion hg⟩, fun t ⟨_, m⟩ => least.2 ⟨_, motion_of_unit m⟩⟩

/-- **The least duration is a row of the table, and no row gives less.** -/
theorem tStar_least_root :
    IsLeast (roots L D v0 a0 vf af) (Recovery.tStar L D v0 a0 vf af) := by
  have l := safe_of_within h
  have r := safe_of_target haf hvf hwf
  have least := unit_least (D := D) h haf hvf hwf
  constructor
  · exact Or.imp (root_iff_upper (pos_P L) (pos_N L) (pos_V L)).mpr
      (root_iff_upper (pos_N L) (pos_P L) (pos_V' L)).mpr (first_contact l r least)
  rintro t (root|root)
  · exact least.2 (((root_iff_upper (pos_P L) (pos_N L) (pos_V L)).mp root).greatest l r).1
  · obtain ⟨_, m⟩ := (((root_iff_upper (pos_N L) (pos_P L) (pos_V' L)).mp root).greatest
      (safe_neg l) (safe_neg r)).1
    have m' := m.mirror
    simp only [neg_neg] at m'
    exact least.2 ⟨_, m'⟩

theorem tStar_eq_tClosed : Recovery.tStar L D v0 a0 vf af = tClosed L D v0 a0 vf af :=
  (tStar_least_root h haf hvf hwf).csInf_eq.symm

/-- **The closed form with limits per direction:** `tClosed` is attained by a motion within the limits, and no
motion is shorter. -/
theorem closed_isLeast : IsLeast (durations L D v0 a0 vf af) (tClosed L D v0 a0 vf af) := by
  rw [← tStar_eq_tClosed h haf hvf hwf]
  exact Recovery.fastest_isLeast h haf hvf hwf D

theorem tClosed_mem_roots : tClosed L D v0 a0 vf af ∈ roots L D v0 a0 vf af := by
  rw [← tStar_eq_tClosed h haf hvf hwf]
  exact (tStar_least_root h haf hvf hwf).1

/-- `tClosed` is the minimum of the finite candidate set. -/
theorem tClosed_eq_min' :
    tClosed L D v0 a0 vf af =
      (roots_finite L D v0 a0 vf af).toFinset.min'
        ⟨tClosed L D v0 a0 vf af, by
          rw [Set.Finite.mem_toFinset]
          exact tClosed_mem_roots h haf hvf hwf⟩ := by
  apply le_antisymm
  · apply Finset.le_min'
    intro y hy
    rw [Set.Finite.mem_toFinset] at hy
    rw [← tStar_eq_tClosed h haf hvf hwf]
    exact (tStar_least_root h haf hvf hwf).2 hy
  · apply Finset.min'_le
    rw [Set.Finite.mem_toFinset]
    exact tClosed_mem_roots h haf hvf hwf

/-- **A candidate is a duration at which the distance is exactly the furthest reach of one direction.** So
whether a duration is a candidate is decided with comparisons and square roots only. -/
theorem mem_roots_iff :
    T ∈ roots L D v0 a0 vf af ↔
      Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ∧
        (D/L.j = reach (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T ∨
          D/L.j = -reachBack (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T) := by
  have l := safe_of_within h
  have r := safe_of_target haf hvf hwf
  have ha : -(-L.aMin/L.j) ≤ a0/L.j ∧ a0/L.j ≤ L.aMax/L.j := ⟨l.1, l.2.1⟩
  have hf : -(-L.aMin/L.j) ≤ af/L.j ∧ af/L.j ≤ L.aMax/L.j :=
    ⟨by linarith [r.2.1], by linarith [r.1]⟩
  have back : Joins (-(v0/L.j)) (-(a0/L.j)) (-(vf/L.j)) (-(af/L.j)) (-L.aMin/L.j) (L.aMax/L.j) T ↔
      Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T := by
    rw [joins_iff (pos_N L) (pos_P L) ⟨by linarith [ha.2], by linarith [ha.1]⟩
      ⟨by linarith [hf.2], by linarith [hf.1]⟩, joins_iff (pos_P L) (pos_N L) ha hf]
    exact ⟨fun d => by simpa only [neg_neg] using domain_neg d (safe_neg l) (safe_neg r),
      fun d => domain_neg d l r⟩
  unfold roots
  rw [mem_ofPred_eq, root_iff_upper (pos_P L) (pos_N L) (pos_V L),
    root_iff_upper (pos_N L) (pos_P L) (pos_V' L), upper_iff_reach (pos_P L) (pos_N L) l r,
    upper_iff_reach (pos_N L) (pos_P L) (safe_neg l) (safe_neg r), back, ← and_or_left]
  refine and_congr_right fun _ => or_congr_right ?_
  unfold reachBack
  constructor <;> intro e <;> linarith

/-- **The least duration is the first at which the distance is exactly the furthest reach of one direction.** -/
theorem tStar_isLeast_touch :
    IsLeast {T | Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ∧
        (D/L.j = reach (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T ∨
          D/L.j = -reachBack (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T)} (Recovery.tStar L D v0 a0 vf af) := by
  have e : {T | Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ∧
        (D/L.j = reach (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T ∨
          D/L.j = -reachBack (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.aMax/L.j)
            (-L.aMin/L.j) T)} = roots L D v0 a0 vf af := by
    ext T
    exact (mem_roots_iff h haf hvf hwf).symm
  rw [e]
  exact tStar_least_root h haf hvf hwf

/-- **Every boundary of the feasible durations is a row of the table,** not only the first one. -/
theorem frontier_subset_roots :
    frontier (durations L D v0 a0 vf af) ⊆ roots L D v0 a0 vf af := by
  intro T hT
  rw [(Recovery.durations_closed L D v0 a0 vf af).frontier_eq] at hT
  obtain ⟨⟨g, hm⟩, hi⟩ := hT
  by_contra hroot
  refine hi (mem_interior_iff_mem_nhds.mpr ?_)
  have l := safe_of_within h
  have r := safe_of_target haf hvf hwf
  have miss : ¬Upper (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j)
      (-L.aMin/L.j) T := fun u =>
    hroot (Or.inl ((root_iff_upper (pos_P L) (pos_N L) (pos_V L)).mpr u))
  have miss' : ¬Upper (-(D/L.j)) (-(v0/L.j)) (-(a0/L.j)) (-(vf/L.j)) (-(af/L.j)) (-(L.vMin/L.j))
      (-L.aMin/L.j) (L.aMax/L.j) T := fun u =>
    hroot (Or.inr ((root_iff_upper (pos_N L) (pos_P L) (pos_V' L)).mpr u))
  filter_upwards [nearby l r (unit_of_motion hm) miss miss'] with t ⟨b, hb⟩
  exact ⟨_, motion_of_unit hb⟩

end

/-! ### The row that the table left out -/

/-- The rows of the table as it was first written: *no holds* asks for `x = p + z` in `(0, P + N]`, a hold row
for its switch at the limit, and the cruise row for the speed limit at acceleration zero. -/
def Written (W l r V P N p z h k c : ℝ) : Prop :=
  (p + z ∈ Ioc 0 (P+N) ∧ h = 0 ∧ k = 0 ∧ c = 0 ∧
      (p+z)^4 + 4*(l+r)*(p+z)^2 - 4*W*(p+z) - (r-l)^2 = 0) ∨
    (p = P ∧ k = 0 ∧ c = 0 ∧ OneHold W l r P N z h) ∨
    (z = N ∧ h = 0 ∧ c = 0 ∧ OneHold W r l N P p k) ∨
    (p = P ∧ z = N ∧ c = 0 ∧ TwoHolds W l r V P N (l + gain p h) h k) ∨
    (l + gain p h = V ∧ Cruise W l r V P N c)

/-- **The table had no row for an axis that is at rest at its target:** its least duration is `0`, the only
contact of that duration is the single line with every phase zero, and none of the five rows as they were
written holds for it. `NoHold` has the missing case. -/
theorem rest_missing (L : Limits) :
    Recovery.tStar L 0 0 0 0 0 = 0 ∧ (0 : ℝ) ∈ roots L 0 0 0 0 0 ∧
      ∀ V P N p z h k c : ℝ, 0 < V → 0 < P → 0 < N → Fits 0 0 0 0 V P N 0 p z h k c →
        (p = 0 ∧ z = 0 ∧ h = 0 ∧ k = 0 ∧ c = 0) ∧ ¬Written 0 0 0 V P N p z h k c := by
  have v00 : (0 : ℝ) ∈ Icc L.vMin L.vMax := ⟨L.vMin_neg.le, L.vMax_pos.le⟩
  have a00 : (0 : ℝ) ∈ Icc L.aMin L.aMax := ⟨L.aMin_neg.le, L.aMax_pos.le⟩
  have within : Within L 0 0 := ⟨a00, v00, by simpa [settled] using v00⟩
  have target : (0 : ℝ) - 0 * |0| / (2 * L.j) ∈ Icc L.vMin L.vMax := by simpa using v00
  have least := Recovery.fastest_isLeast within a00 v00 target 0
  have zero : Motion L 0 0 0 0 0 0 (fun _ => 0) := by
    refine ⟨le_rfl, rfl, rfl, fun _ _ _ _ => ?_, fun _ _ => a00, fun t _ => ?_, ?_, ?_⟩
    · simpa using mul_nonneg L.j_pos.le (abs_nonneg _)
    · simpa [vel, velocity] using v00
    · simp [vel, velocity]
    · simp
  have t0 : Recovery.tStar L 0 0 0 0 0 = 0 := by
    obtain ⟨_, m⟩ := least.1
    exact le_antisymm (least.2 ⟨_, zero⟩) m.time_nonneg
  refine ⟨t0, ?_, ?_⟩
  · have := (tStar_least_root (D := 0) within a00 v00 target).1
    rwa [t0] at this
  · intro V P N p z h k c hV hP hN fit
    obtain ⟨⟨ap, fz, pz, pP, zN, hh, hk, hc, ph, zk, cp, time⟩, eq, cv, cap⟩ := fit
    have e : p = 0 ∧ z = 0 ∧ h = 0 ∧ k = 0 ∧ c = 0 := by
      refine ⟨?_, ?_, ?_, ?_, ?_⟩ <;> linarith
    obtain ⟨rfl, rfl, rfl, rfl, rfl⟩ := e
    refine ⟨⟨rfl, rfl, rfl, rfl, rfl⟩, ?_⟩
    rintro (⟨x, -⟩ | ⟨x, -⟩ | ⟨x, -⟩ | ⟨x, -⟩ | ⟨x, -⟩)
    · simp at x
    · exact hP.ne x
    · exact hN.ne x
    · exact hP.ne x
    · simp [gain] at x
      exact hV.ne x

/-- A duration that phases fitting the end states give with a row of the table as it was written. -/
def WrittenRoot (D v a w f V P N T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
    Written (D + offset v a - offset w f) (base v a) (base w f) V P N p z h k c

/-- **Nothing else was missing:** a row of positive duration is a row of the table as it was written, for the
axis or for its mirror. The single rising line has `x = 0`, but it is the falling line of the mirrored axis,
and there `x = f - a`. -/
theorem written_of_root (hT : 0 < T) (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (root : Root D v a w f V P N T) :
    WrittenRoot D v a w f V P N T ∨ WrittenRoot (-D) (-v) (-a) (-w) (-f) (-lo) N P T := by
  obtain ⟨p, z, h, k, c, fit, eq⟩ := root
  have fit' := fit
  obtain ⟨⟨ap, fz, pz, pP, zN, hh, hk, hc, ph, zk, cp, time⟩, speed, cv, cap⟩ := fit
  unfold Equation at eq
  by_cases c0 : c = 0
  swap
  · rw [ite_eq_left c0] at eq
    exact .inl ⟨p, z, h, k, c, fit', .inr (.inr (.inr (.inr ⟨cv.resolve_left c0, eq⟩)))⟩
  rw [ite_eq_right (not_not.mpr c0)] at eq
  by_cases h0 : h = 0
  swap
  · rw [ite_eq_right h0] at eq
    by_cases k0 : k = 0
    · rw [ite_eq_left k0] at eq
      exact .inl ⟨p, z, h, k, c, fit', .inr (.inl ⟨ph.resolve_left h0, k0, c0, eq⟩)⟩
    · rw [ite_eq_right k0] at eq
      exact .inl ⟨p, z, h, k, c, fit',
        .inr (.inr (.inr (.inl ⟨ph.resolve_left h0, zk.resolve_left k0, c0, eq⟩)))⟩
  rw [ite_eq_left h0] at eq
  by_cases k0 : k = 0
  swap
  · rw [ite_eq_right k0] at eq
    exact .inl ⟨p, z, h, k, c, fit', .inr (.inr (.inl ⟨zk.resolve_left k0, h0, c0, eq⟩))⟩
  rw [ite_eq_left k0] at eq
  unfold NoHold at eq
  dsimp only at eq
  rcases eq with ⟨x0, rl, w0⟩ | ⟨x, -, -, quartic⟩
  swap
  · exact .inl ⟨p, z, h, k, c, fit', .inl ⟨x, h0, k0, c0, quartic⟩⟩
  -- The single rising line from `a` to `f`: the mirrored axis falls from `-a` to `-f`.
  have Tfa : T = f - a := by linarith
  unfold base at rl
  have ew : w = v - a^2/2 + f^2/2 := by linarith
  have eD : D = offset w f - offset v a := by linarith
  have sp : base (-v) (-a) + gain (-a) 0 = base (-w) (-f) + gain f 0 := by
    unfold base gain; rw [ew]; ring
  have xp : 0 ≤ -a + f := by linarith
  have aN : -a ≤ N := by linarith [hv.1]
  have fP : f ≤ P := by linarith [hw.1]
  have fitM : Fits (-v) (-a) (-w) (-f) (-lo) N P T (-a) f 0 0 0 := by
    refine ⟨⟨le_rfl, (neg_neg f).le, xp, aN, fP, le_rfl, le_rfl, le_rfl, .inl rfl, .inl rfl, .inl rfl,
      by rw [Tfa]; ring⟩, sp, .inl rfl, ?_⟩
    show -a ≤ 0 ∨ f ≤ 0 ∨ base (-v) (-a) + gain (-a) 0 ≤ -lo
    rcases le_total 0 a with e | e
    · exact .inl (by linarith)
    · have s := hv.2.2.2.2.1
      rw [abs_of_nonpos e] at s
      refine .inr (.inr ?_)
      unfold base gain
      nlinarith
  have row := (no_hold (W := -D + offset (-v) (-a) - offset (-w) (-f)) xp aN fP rfl sp).mpr (by
    rw [eD, ew]; unfold total offset base gain; ring)
  unfold NoHold at row
  dsimp only at row
  rcases row with ⟨x, -⟩ | ⟨x, -, -, quartic⟩
  · linarith
  · exact .inr ⟨-a, f, 0, 0, 0, fitM, .inl ⟨x, rfl, rfl, rfl, quartic⟩⟩

/-- **Apart from the move of no duration the table as it was written is complete:** a least duration that is
positive is given by one of its rows, for the axis or for its mirror. -/
theorem tStar_written (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax)
    (hvf : vf ∈ Icc L.vMin L.vMax) (hwf : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax)
    (pos : 0 < Recovery.tStar L D v0 a0 vf af) :
    WrittenRoot (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j)
        (Recovery.tStar L D v0 a0 vf af) ∨
      WrittenRoot (-(D/L.j)) (-(v0/L.j)) (-(a0/L.j)) (-(vf/L.j)) (-(af/L.j)) (-(L.vMin/L.j))
        (-L.aMin/L.j) (L.aMax/L.j) (Recovery.tStar L D v0 a0 vf af) := by
  have l := safe_of_within h
  have r := safe_of_target haf hvf hwf
  rcases (tStar_least_root (D := D) h haf hvf hwf).1 with root | root
  · exact written_of_root pos l r root
  · have m := written_of_root pos (safe_neg l) (safe_neg r) root
    simp only [neg_neg] at m
    exact m.symm

end
end Trajectories.Directional
