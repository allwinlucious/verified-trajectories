/-
Time synchronization of `n` axes, rest to rest (ROADMAP: many axes).

Every axis `i` moves its own distance `D i` under its own limits, and all of them must finish at the same
time `T`. The least such `T` is the largest of the axes' own fastest times, and every axis can meet it.
-/
import Trajectories.Position1D

namespace Trajectories.Sync

open Position1D

variable {n : ℕ} (D vMax aMax : Fin n → ℝ)

/-- Every axis has a motion within its limits that takes exactly `T`. -/
def AllMove (T : ℝ) : Prop := ∀ i, ∃ v, Moves (D i) (vMax i) (aMax i) T v

/-- **A common duration works for every axis exactly when it is at least every axis's own `tStar`.** -/
theorem allMove_iff (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) {T : ℝ} :
    AllMove D vMax aMax T ↔ ∀ i, tStar (D i) (vMax i) (aMax i) ≤ T :=
  forall_congr' fun i => exists_moves_iff (hD i) (hv i) (ha i)

/-- **The optimal common duration is the slowest axis's `tStar`.** -/
theorem allMove_isLeast [NeZero n] (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) :
    IsLeast {T | AllMove D vMax aMax T}
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar (D i) (vMax i) (aMax i)) := by
  constructor
  · exact (allMove_iff D vMax aMax hD hv ha).mpr fun i =>
      Finset.le_sup' (fun j => tStar (D j) (vMax j) (aMax j)) (Finset.mem_univ i)
  · intro T hT
    exact Finset.sup'_le _ _ fun i _ => (allMove_iff D vMax aMax hD hv ha).mp hT i

end Trajectories.Sync
