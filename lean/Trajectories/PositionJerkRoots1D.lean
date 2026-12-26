import Trajectories.PositionJerkContact1D
import Trajectories.DirectionalRoots

/-! # Eliminate phase durations from the envelope contact equation

The table of `DirectionalRoots` with the same limits in both directions.
-/

namespace Trajectories.PositionJerkGeneral1D

variable {A V v a w f T D : ℝ}

def Root (D v a w f V A T : ℝ) : Prop := Directional.Root D v a w f V A A T

theorem root_iff_upper (ha : 0 < A) (hv : 0 < V) (_hs : Safe v a V A) :
    Root D v a w f V A T ↔ Upper D v a w f V A T :=
  Directional.root_iff_upper ha ha hv

theorem root_finite (ha : 0 < A) : Set.Finite {T | Root D v a w f V A T} :=
  Directional.root_finite ha ha

end Trajectories.PositionJerkGeneral1D
