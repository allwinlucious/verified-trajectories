/-
Velocity control of one axis under an acceleration and a jerk limit (ROADMAP: S-curve).

The axis changes its velocity by `dv ≥ 0`, starting and ending at zero acceleration (at constant velocity),
with `|acceleration| ≤ aMax` and `|jerk| ≤ jMax`. A motion is its acceleration `a` on `[0, T]`: `a 0 = 0`,
`a T = 0`, `|a| ≤ aMax`, `|a s - a r| ≤ jMax * |s - r|` (jerk bounded, no derivative assumed), and
`∫ a = dv`.

This is position control (`Position1D`) one derivative higher: acceleration plays velocity, jerk plays
acceleration, and the velocity change plays the distance. So the fastest motion is the S-curve: jerk up to
`aMax`, hold, jerk down. Or, for a small `dv`, jerk up and straight back down without reaching `aMax`:

- if `dv ≤ aMax² / jMax`:  `T* = 2 √(dv / jMax)`
- otherwise:              `T* = dv / aMax + aMax / jMax`
-/
import Trajectories.Position1D

namespace Trajectories.Jerk1D

open MeasureTheory Set

/-- `a` is the acceleration of a motion over `[0, T]` that starts and ends at zero acceleration, keeps
`|a| ≤ aMax` and `|jerk| ≤ jMax`, and changes the velocity by `dv`. -/
def Changes (dv aMax jMax T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = 0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ jMax * |s - r|) ∧ ∫ s in (0)..T, a s = dv

/-- The fastest time: the S-curve. -/
noncomputable def tStar (dv aMax jMax : ℝ) : ℝ :=
  if dv ≤ aMax ^ 2 / jMax then 2 * Real.sqrt (dv / jMax) else dv / aMax + aMax / jMax

variable {dv aMax jMax T : ℝ}

/-- The jerk-limited velocity problem is the velocity-limited position problem, one derivative higher. -/
lemma changes_iff_moves {a : ℝ → ℝ} : Changes dv aMax jMax T a ↔ Position1D.Moves dv aMax jMax T a :=
  Iff.rfl

lemma tStar_eq : tStar dv aMax jMax = Position1D.tStar dv aMax jMax := rfl

/-- **The S-curve is time-optimal** for a velocity change under acceleration and jerk limits. -/
theorem fastest_isLeast (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Changes dv aMax jMax T a} (tStar dv aMax jMax) :=
  Position1D.fastest_isLeast hdv ha hj

/-- **Every duration from `tStar` on is possible**, and no shorter one. -/
theorem exists_changes_iff (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    (∃ a, Changes dv aMax jMax T a) ↔ tStar dv aMax jMax ≤ T :=
  Position1D.exists_moves_iff hdv ha hj

end Trajectories.Jerk1D
