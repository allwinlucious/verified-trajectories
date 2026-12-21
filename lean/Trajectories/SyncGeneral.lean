/-
Time synchronization of `n` axes, each between arbitrary jerk-limited states.

Every axis `i` has its own displacement and endpoint states and its own velocity,
acceleration and jerk limits, and all of them must finish at the same time `T`.
Unlike the rest-to-rest case in `Trajectories.Sync`, an axis's feasible durations
need not form an interval `[tStar, ∞)`: durations above its own fastest time can
be blocked. So the common optimum is the least element of the intersection of
the feasible sets, when that intersection is nonempty, and it can be strictly
larger than the largest single-axis fastest time.
-/
import Trajectories.PositionJerkGeneral1D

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
    IsLeast (Common D v0 a0 vf af V A J) (tSync D v0 a0 vf af V A J) := by
  refine (common_closed D v0 a0 vf af V A J hJ).isLeast_csInf hne ⟨0, ?_⟩
  intro T hT
  have hi : 0 < n := Nat.pos_of_ne_zero (NeZero.ne n)
  obtain ⟨a, ha⟩ := mem_iInter.mp hT ⟨0, hi⟩
  exact ha.time_nonneg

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
  exact hleast.2 (mem_iInter.mp hsync.1 i)

/-- **Rest to rest, the synchronized optimum is the largest single-axis fastest
time.** Here every axis starts and ends with zero velocity and acceleration, so
an axis meets any longer common duration by waiting at rest and then running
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
    have wait : PositionJerkGeneral1D.Motion 0 0 0 0 0 (V i) (A i) (J i)
        (Finset.univ.sup' Finset.univ_nonempty (fun j => tStar D v0 a0 vf af V A J j) -
          tStar D v0 a0 vf af V A J i) (fun _ => 0) := by
      refine ⟨sub_nonneg.mpr hle, ?_, ?_, rfl, rfl, ?_, ?_, ?_⟩
      · simp [PositionJerkState1D.vel, PositionJerk1D.velocity]
      · simp [PositionJerkState1D.vel, PositionJerk1D.velocity]
      · intro t _
        simp [PositionJerkState1D.vel, PositionJerk1D.velocity, (hV i).le]
      · intro t _
        simp [(hA i).le]
      · intro s _ t _
        simp [mul_nonneg (hJ i).le (abs_nonneg _)]
    obtain ⟨c, hc⟩ := PositionJerkState1D.BoundaryMotion.join wait ha (hJ i).le
    rw [zero_add, sub_add_cancel] at hc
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
