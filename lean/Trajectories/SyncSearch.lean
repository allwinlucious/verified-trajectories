/-
spec/many-axes-modes.md: how a program finds the common duration of jerk-limited axes and moves them.

The least common duration is the least of finitely many explicit candidates that passes an explicit test on every
axis (`tSync_isLeast_search`), and at that duration, or any other that passes, every axis has a motion that is
written down (`common_motion`).
-/
import Trajectories.FixedDuration
import Trajectories.ManyAxes

namespace Trajectories.SyncGeneral

open Set

variable {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ)

/-- The durations for which axis `i` has a motion of exactly that duration. -/
def Feasible (i : Fin n) : Set ℝ :=
  {T | ∃ a, PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T a}

/-- The durations that work for every axis at once. -/
def Common : Set ℝ := ⋂ i, Feasible D v0 a0 vf af V A J i

/-- Axis `i`'s own fastest time, as in `PositionJerkGeneral1D`. -/
noncomputable def tStar (i : Fin n) : ℝ :=
  PositionJerkGeneral1D.tStar (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)

/-- The synchronized optimum: the infimum of the common durations. The theorems
below show it is a minimum whenever the common durations are nonempty. -/
noncomputable def tSync : ℝ := sInf (Common D v0 a0 vf af V A J)

/-- **Each axis's feasible-duration set is closed.** This is `closed_feasible`
with the duration as the variable and the displacement fixed. -/
theorem feasible_closed (i : Fin n) (hJ : 0 < J i) :
    IsClosed (Feasible D v0 a0 vf af V A J i) :=
  PositionJerkGeneral1D.closed_feasible (v0 := v0 i) (a0 := a0 i) (vf := vf i)
    (af := af i) (V := V i) (A := A i) (J := J i) hJ continuous_id continuous_const

/-- The common durations form a closed set, as an intersection of closed sets. -/
theorem common_closed (hJ : ∀ i, 0 < J i) : IsClosed (Common D v0 a0 vf af V A J) :=
  isClosed_iInter fun i => feasible_closed D v0 a0 vf af V A J i (hJ i)

/-- **A nonempty common feasible set has a least element.** It is the infimum
`tSync`: a closed set of durations that is bounded below by `0` attains its
infimum. -/
theorem sync_isLeast [NeZero n] (hJ : ∀ i, 0 < J i)
    (hne : (Common D v0 a0 vf af V A J).Nonempty) :
    IsLeast (Common D v0 a0 vf af V A J) (tSync D v0 a0 vf af V A J) :=
  Durations.isLeast_of_nonempty (fun i => feasible_closed D v0 a0 vf af V A J i (hJ i))
    (fun _ _ ⟨_, m⟩ => m.time_nonneg) hne

/-- The synchronized optimum is attained by a motion of every axis. -/
theorem sync_attained [NeZero n] (hJ : ∀ i, 0 < J i)
    (hne : (Common D v0 a0 vf af V A J).Nonempty) (i : Fin n) :
    ∃ a, PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i)
      (J i) (tSync D v0 a0 vf af V A J) a :=
  mem_iInter.mp (sync_isLeast D v0 a0 vf af V A J hJ hne).1 i

/-- **The synchronized optimum is at least every axis's own fastest time,**
hence at least the largest of them: a common duration is feasible for each
axis, and each axis's `tStar` is least among its feasible durations. A common
duration supplies the per-axis existence that `fastest_isLeast_of_nonempty`
needs. -/
theorem max_tStar_le_tSync [NeZero n] (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i)
    (ha0 : ∀ i, |a0 i| ≤ A i) (haf : ∀ i, |af i| ≤ A i)
    (hne : (Common D v0 a0 vf af V A J).Nonempty) :
    Finset.univ.sup' Finset.univ_nonempty (fun i => tStar D v0 a0 vf af V A J i) ≤
      tSync D v0 a0 vf af V A J := by
  have hsync := sync_isLeast D v0 a0 vf af V A J hJ hne
  obtain ⟨T, hT⟩ := hne
  refine Finset.sup'_le _ _ fun i _ => ?_
  have hleast := PositionJerkGeneral1D.fastest_isLeast_of_nonempty (D := D i)
    (v0 := v0 i) (a0 := a0 i) (vf := vf i) (af := af i) (V := V i) (A := A i)
    (J := J i) (hA i) (hJ i) (ha0 i) (haf i) ⟨T, mem_iInter.mp hT i⟩
  exact Durations.le_common (F := Feasible D v0 a0 vf af V A J) (i := i) hleast hsync.1

/-- **Rest to rest, the synchronized optimum is the largest single-axis fastest
time.** Here every axis starts and ends with zero velocity and acceleration, so
an axis meets any longer common duration by waiting at rest after
its fastest motion. This is the jerk-limited analogue of
`Trajectories.Sync.allMove_isLeast`; that result's motions have no jerk limit,
so its statements do not apply here and the equality is proved directly. -/
theorem sync_isLeast_of_rest [NeZero n] (hV : ∀ i, 0 < V i) (hA : ∀ i, 0 < A i)
    (hJ : ∀ i, 0 < J i) (hv0 : ∀ i, v0 i = 0) (ha0 : ∀ i, a0 i = 0)
    (hvf : ∀ i, vf i = 0) (haf : ∀ i, af i = 0) :
    IsLeast (Common D v0 a0 vf af V A J)
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar D v0 a0 vf af V A J i) := by
  have fast (i : Fin n) : IsLeast (Feasible D v0 a0 vf af V A J i)
      (tStar D v0 a0 vf af V A J i) :=
    PositionJerkGeneral1D.fastest_isLeast (D := D i) (v0 := v0 i) (a0 := a0 i)
      (vf := vf i) (af := af i) (V := V i) (A := A i) (J := J i) (hV i) (hA i) (hJ i)
      (by rw [hv0 i, abs_zero]; exact (hV i).le)
      (by rw [ha0 i, abs_zero]; exact (hA i).le)
      (by rw [hvf i, abs_zero]; exact (hV i).le)
      (by rw [haf i, abs_zero]; exact (hA i).le)
      (by rw [hv0 i, ha0 i]; simpa [PositionJerkGeneral1D.settled] using (hV i).le)
      (by rw [hvf i, haf i]; simpa [PositionJerkGeneral1D.settled] using (hV i).le)
  constructor
  · refine mem_iInter.mpr fun i => ?_
    obtain ⟨a, ha⟩ := (fast i).1
    rw [hv0 i, ha0 i, hvf i, haf i] at ha
    have hle : tStar D v0 a0 vf af V A J i ≤
        Finset.univ.sup' Finset.univ_nonempty fun j => tStar D v0 a0 vf af V A J j :=
      Finset.le_sup' (fun j => tStar D v0 a0 vf af V A J j) (Finset.mem_univ i)
    obtain ⟨c, hc⟩ := ManyAxes.rest_target_wait (hV i).le (hA i).le (hJ i).le ha hle
    exact ⟨c, by rwa [hv0 i, ha0 i, hvf i, haf i]⟩
  · intro T hT
    refine Finset.sup'_le _ _ fun i _ => ?_
    exact (fast i).2 (mem_iInter.mp hT i)

/-- In the rest-to-rest case `tSync` is exactly the largest fastest time. -/
theorem tSync_eq_max_of_rest [NeZero n] (hV : ∀ i, 0 < V i) (hA : ∀ i, 0 < A i)
    (hJ : ∀ i, 0 < J i) (hv0 : ∀ i, v0 i = 0) (ha0 : ∀ i, a0 i = 0)
    (hvf : ∀ i, vf i = 0) (haf : ∀ i, af i = 0) :
    tSync D v0 a0 vf af V A J =
      Finset.univ.sup' Finset.univ_nonempty fun i => tStar D v0 a0 vf af V A J i := by
  have hrest := sync_isLeast_of_rest D v0 a0 vf af V A J hV hA hJ hv0 ha0 hvf haf
  exact (sync_isLeast D v0 a0 vf af V A J hJ ⟨_, hrest.1⟩).unique hrest

end Trajectories.SyncGeneral

namespace Trajectories.DirectionalSync

open Recovery (Limits)

/-! ### The same limits in both directions are a special case -/

section Symmetric

variable {d s0 c0 sf cf V A J : ℝ}

/-- The validity conditions of the symmetric problem are those of the problem with limits per direction. -/
theorem valid_symmetric (h : ManyAxes.Valid s0 c0 sf cf V A J) :
    Valid (Limits.symmetric V A J h.v_pos h.a_pos h.j_pos) s0 c0 sf cf :=
  h.directional

end Symmetric

/-- **The common durations of joints with symmetric limits are those of the same joints with limits per
direction that agree.** With `valid_symmetric`, every theorem of this file holds for them. -/
theorem common_symmetric {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ) (hV : ∀ i, 0 < V i)
    (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i) :
    Common (fun i => Limits.symmetric (V i) (A i) (J i) (hV i) (hA i) (hJ i)) D v0 a0 vf af =
      SyncGeneral.Common D v0 a0 vf af V A J :=
  rfl

/-- **Their least common duration is the same number.** -/
theorem tSync_symmetric {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ) (hV : ∀ i, 0 < V i)
    (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i) :
    tSync (fun i => Limits.symmetric (V i) (A i) (J i) (hV i) (hA i) (hJ i)) D v0 a0 vf af =
      SyncGeneral.tSync D v0 a0 vf af V A J :=
  rfl

end Trajectories.DirectionalSync

namespace Trajectories.ManyAxes

open Set Durations

variable {n : ℕ} {D v0 a0 vf af V A J : Fin n → ℝ}

/-- **A common duration always exists, and the least one is `tSync`.** -/
theorem sync_exists_isLeast [NeZero n] (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) :
    IsLeast (SyncGeneral.Common D v0 a0 vf af V A J) (SyncGeneral.tSync D v0 a0 vf af V A J) :=
  DirectionalSync.tSync_isLeast (D := D) fun i => (h i).directional

/-- **The common duration is a candidate root of one axis,** and that axis has infeasible durations just
below it. So it is the least candidate, over all axes, that every axis can meet. -/
theorem tSync_mem_roots [NeZero n] (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)) :
    ∃ i, LeftEdge (SyncGeneral.Feasible D v0 a0 vf af V A J i)
        (SyncGeneral.tSync D v0 a0 vf af V A J) ∧
      SyncGeneral.tSync D v0 a0 vf af V A J ∈
        PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) := by
  obtain ⟨i, edge, root⟩ := DirectionalSync.tSync_mem_roots (D := D) fun i => (h i).directional
  rw [DirectionalSync.roots_symmetric] at root
  exact ⟨i, edge, root⟩

end Trajectories.ManyAxes

namespace Trajectories.MinDuration

open Set
open Trajectories.Durations Trajectories.ManyAxes

variable {tMin δ : ℝ}

/-- **Acceleration-limited group:** the minimum duration and the cycle count come from `tMin`, a fastest time
or the right end of a blocked interval. -/
theorem accel_min_and_discrete {ι : Type*} [Finite ι] [Nonempty ι] {D v0 vf V A : ι → ℝ}
    (hV : ∀ i, 0 < V i) (hA : ∀ i, 0 < A i) (h0 : ∀ i, |v0 i| ≤ V i) (hf : ∀ i, |vf i| ≤ V i)
    (ht : 0 ≤ tMin) (hδ : 0 < δ) :
    let cand (x : ℝ) := x = tMin ∨ ∃ i, x = PositionState1D.tStar (D i) (v0 i) (vf i) (V i) (A i) ∨
      x = (v0 i + vf i + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 - A i * D i)) / A i ∨
      x = (-(v0 i + vf i) + 2 * Real.sqrt ((v0 i ^ 2 + vf i ^ 2) / 2 + A i * D i)) / A i
    let common := ⋂ i, AccelFeasible (D i) (v0 i) (vf i) (V i) (A i)
    (∃ T, IsLeast (common ∩ Ici tMin) T ∧ cand T) ∧
      ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ common ∧ tMin ≤ (k : ℝ) * δ} k ∧
        ∃ x, cand x ∧ k = ⌈x / δ⌉₊ := by
  intro cand common
  have closed i := accel_feasible_closed (D := D i) (hV i) (hA i) (h0 i) (hf i)
  have all := eventuallyAll_iInter fun i => accel_eventuallyAll (D := D i) (hV i) (hA i) (h0 i) (hf i)
  have edge {x : ℝ} (h : x = tMin ∨ ∃ i, LeftEdge (AccelFeasible (D i) (v0 i) (vf i) (V i) (A i)) x) :
      cand x := h.imp_right fun ⟨i, hi⟩ => ⟨i, accel_leftEdge (hV i) (hA i) (h0 i) (hf i) hi⟩
  obtain ⟨T, hT⟩ := exists_isLeast_ge (isClosed_iInter closed) all tMin
  obtain ⟨k, hk⟩ := exists_isLeast_cycles all hδ tMin
  obtain ⟨x, hx, e⟩ := cycles_eq_ceil closed ht hδ hk
  exact ⟨⟨T, hT, edge (eq_tMin_or_leftEdge hT)⟩, k, hk, x, edge hx, e⟩

/-! ### The worked cases: `D = 0`, `v0 = vf = 1`, `vMax = aMax = 1` -/

/-- With `tMin = 1` the duration is `4`. -/
theorem example_min_duration : IsLeast (AccelFeasible 0 1 1 1 1 ∩ Ici 1) 4 := by
  rw [blocked_accel_first]
  refine ⟨⟨Or.inr (mem_Ici.mpr le_rfl), by norm_num⟩, ?_⟩
  rintro t ⟨h | h, h1⟩
  · rw [mem_singleton_iff] at h
    rw [mem_Ici] at h1
    linarith
  · exact h

/-- With `δ = 3/4`: `k = 0` for `tMin = 0`, and `k = 6`, a duration of `9/2`, for `tMin = 1`. -/
theorem example_discrete :
    IsLeast {k : ℕ | (k : ℝ) * (3 / 4) ∈ AccelFeasible 0 1 1 1 1 ∧ (0 : ℝ) ≤ (k : ℝ) * (3 / 4)} 0 ∧
      IsLeast {k : ℕ | (k : ℝ) * (3 / 4) ∈ AccelFeasible 0 1 1 1 1 ∧ (1 : ℝ) ≤ (k : ℝ) * (3 / 4)} 6 := by
  rw [blocked_accel_first]
  refine ⟨⟨by simp, fun k _ => Nat.zero_le k⟩, ⟨Or.inr (by norm_num), by norm_num⟩, ?_⟩
  rintro k ⟨h | h, h1⟩
  · rw [mem_singleton_iff] at h
    rw [h] at h1
    norm_num at h1
  · rw [mem_Ici] at h
    have : (5 : ℝ) < k := by linarith
    have : 5 < k := by exact_mod_cast this
    omega

end Trajectories.MinDuration

namespace Trajectories.SyncSearch

open Set
open Trajectories.Durations Trajectories.ManyAxes

variable {n : ℕ} {D v0 a0 vf af V A J : Fin n → ℝ} {T tMin δ : ℝ}

/-- The candidate durations of all the axes. -/
def candidates (D v0 a0 vf af V A J : Fin n → ℝ) : Set ℝ :=
  ⋃ i, PositionJerkGeneral1D.roots (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)

/-- The explicit test that every axis has a motion of duration `T`. -/
def Passes (D v0 a0 vf af V A J : Fin n → ℝ) (T : ℝ) : Prop :=
  ∀ i, FixedDuration.Feasible (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T

section
variable (h : ∀ i, Valid (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i))
include h

private abbrev limits (i : Fin n) :=
  Recovery.Limits.symmetric (V i) (A i) (J i) (h i).v_pos (h i).a_pos (h i).j_pos

private lemma candidates_symmetric :
    DirectionalSync.candidates (limits h) D v0 a0 vf af = candidates D v0 a0 vf af V A J :=
  iUnion_congr fun _ => DirectionalSync.roots_symmetric

private lemma passes_symmetric :
    DirectionalSync.Passes (limits h) D v0 a0 vf af T = Passes D v0 a0 vf af V A J T := by
  simp only [DirectionalSync.Passes, Passes, limits, Recovery.Limits.symmetric, Recovery.Bounds.symmetric,
    Directional.Feasible, FixedDuration.Feasible, FixedDuration.Joins, Directional.reachBack,
    FixedDuration.reach, neg_div, neg_neg]

theorem candidates_finite : (candidates D v0 a0 vf af V A J).Finite := by
  rw [← candidates_symmetric h]
  exact DirectionalSync.candidates_finite _ _ _ _ _ _

/-- **The test is exact:** it holds at the common durations and nowhere else. -/
theorem passes_iff : Passes D v0 a0 vf af V A J T ↔ T ∈ SyncGeneral.Common D v0 a0 vf af V A J := by
  rw [← passes_symmetric h]
  exact DirectionalSync.passes_iff fun i => (h i).directional

/-- **The motions, written down,** at any duration that passes the test. -/
theorem common_motion (hT : Passes D v0 a0 vf af V A J T) (i : Fin n) :
    PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T
      (FixedDuration.accel (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T) := by
  rw [← passes_symmetric h] at hT
  have e : FixedDuration.accel (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T =
      Directional.accel (limits h i) (D i) (v0 i) (a0 i) (vf i) (af i) T := by
    funext t
    simp only [limits, Recovery.Limits.symmetric, Recovery.Bounds.symmetric, Directional.accel,
      FixedDuration.accel, FixedDuration.between, neg_div, neg_neg]
  rw [e]
  exact DirectionalSync.common_motion (fun i => (h i).directional) hT i

/-- **The search with a minimum duration:** the least common duration that is at least `tMin` is the least of
`tMin` and the finitely many candidates that is at least `tMin` and passes the test. -/
theorem search_isLeast [NeZero n] (tMin : ℝ) :
    ∃ T, IsLeast (SyncGeneral.Common D v0 a0 vf af V A J ∩ Ici tMin) T ∧
      IsLeast {T | T ∈ insert tMin (candidates D v0 a0 vf af V A J) ∧ tMin ≤ T ∧
        Passes D v0 a0 vf af V A J T} T := by
  simpa only [candidates_symmetric h, passes_symmetric h] using!
    DirectionalSync.search_isLeast (L := limits h) (D := D) (fun i => (h i).directional) tMin

/-- **The search for the least common duration:** `tSync` is the least of the finitely many candidates that is
at least every axis's own fastest time and passes the test. -/
theorem tSync_isLeast_search [NeZero n] :
    IsLeast {T | T ∈ candidates D v0 a0 vf af V A J ∧ (∀ i, SyncGeneral.tStar D v0 a0 vf af V A J i ≤ T) ∧
      Passes D v0 a0 vf af V A J T} (SyncGeneral.tSync D v0 a0 vf af V A J) := by
  have time (i : Fin n) :
      Recovery.tStar (limits h i) (D i) (v0 i) (a0 i) (vf i) (af i) = SyncGeneral.tStar D v0 a0 vf af V A J i :=
    PositionJerkGeneral1D.tStar_symmetric (h i).v_pos (h i).a_pos (h i).j_pos
      (abs_le.mpr (h i).directional.start.1) (abs_le.mpr (h i).directional.af_mem)
  simpa only [candidates_symmetric h, passes_symmetric h, time] using!
    DirectionalSync.tSync_isLeast_search (L := limits h) (D := D) fun i => (h i).directional

/-- When the slowest axis's own time passes the test, it is the common duration. -/
theorem tSync_eq_of_passes [NeZero n] {i : Fin n}
    (hi : Passes D v0 a0 vf af V A J (SyncGeneral.tStar D v0 a0 vf af V A J i)) :
    SyncGeneral.tSync D v0 a0 vf af V A J = SyncGeneral.tStar D v0 a0 vf af V A J i := by
  have least := sync_exists_isLeast (D := D) h
  exact le_antisymm (least.2 ((passes_iff h).mp hi)) ((tSync_isLeast_search h).1.2.1 i)

/-- **The search for a discrete duration:** the least cycle count `k` with `k δ` at least `tMin` that passes the
test is `⌈x / δ⌉` for `x` equal to `tMin` or one of the finitely many candidates. -/
theorem discrete_search [NeZero n] (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | Passes D v0 a0 vf af V A J ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k ∧
      ∃ x ∈ insert tMin (candidates D v0 a0 vf af V A J), k = ⌈x / δ⌉₊ := by
  obtain ⟨k, least, cand, _⟩ := DirectionalSync.discrete_search (L := limits h) (D := D)
    (fun i => (h i).directional) h0 hδ
  simp only [candidates_symmetric h, passes_symmetric h] at least cand
  exact ⟨k, least, cand⟩

end

/-! ### The order of the axes does not matter (guarantee 6) -/

/-- **Permuting the axes leaves the common durations unchanged.** -/
theorem common_perm (D v0 a0 vf af V A J : Fin n → ℝ) (e : Equiv.Perm (Fin n)) :
    SyncGeneral.Common (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) (V ∘ e) (A ∘ e) (J ∘ e) =
      SyncGeneral.Common D v0 a0 vf af V A J :=
  e.surjective.iInter_comp (SyncGeneral.Feasible D v0 a0 vf af V A J)

/-- **Permuting the axes leaves the common duration unchanged,** and each axis keeps its own motion: the
explicit motion of an axis depends on that axis and the duration only. -/
theorem tSync_perm (D v0 a0 vf af V A J : Fin n → ℝ) (e : Equiv.Perm (Fin n)) :
    SyncGeneral.tSync (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) (V ∘ e) (A ∘ e) (J ∘ e) =
      SyncGeneral.tSync D v0 a0 vf af V A J := by
  unfold SyncGeneral.tSync
  rw [common_perm]

end Trajectories.SyncSearch
