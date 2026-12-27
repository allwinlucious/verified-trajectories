/-
The main theorems of `Trajectories`, without proofs: one for each promise of `spec/motion.md` that is proved in Lean, and
two for the corners of `spec/blend.md`. Every definition that they rest on is written out here. `scripts/compare.sh`
checks that the library proves exactly these statements about exactly these definitions. Equal limits in both
directions, and end speeds or end accelerations of zero, are cases of the theorems below.
-/
import Mathlib.Algebra.Order.CompleteField
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic
import Mathlib.Data.Fintype.Lattice

open MeasureTheory intervalIntegral Set
open scoped Real

/-- Stands for a proof inside a definition. The statement of that proof is compared, as that of a theorem is. -/
private theorem omitted {p : Prop} : p := sorry

/-! ## `spec/velocity-1dof.md`: a change of speed under acceleration limits -/

namespace Trajectories.Velocity1D

/-- The duration of the fastest profile. -/
noncomputable def tStar (v0 vf aMax aMin : ℝ) : ℝ :=
  if v0 ≤ vf then (vf - v0) / aMax else (vf - v0) / aMin

/-- `u` keeps within the limits on `[0, T]`, and reaches `vf` from `v0` at time `T`. -/
def Reaches (v0 vf aMax aMin T : ℝ) (u : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ (∀ s ∈ Set.Icc 0 T, aMin ≤ u s ∧ u s ≤ aMax) ∧ v0 + ∫ s in (0)..T, u s = vf

/-- `tStar` is the least time: a motion takes it, and none takes less. -/
theorem fastest_isLeast {v0 vf aMax aMin : ℝ} (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin) := sorry

end Trajectories.Velocity1D

/-! ## `spec/position-1dof.md` and `spec/jerk-velocity-1dof.md`: from rest to rest, and one derivative higher -/

namespace Trajectories.PositionState1D

/-- `v` is a motion over `[0, T]` from velocity `v0` to `vf`, within velocity limit `vMax` and
acceleration limit `aMax`, covering signed displacement `D`. -/
def Moves (D v0 vf vMax aMax T : ℝ) (v : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ v 0 = v0 ∧ v T = vf ∧ (∀ s ∈ Icc 0 T, |v s| ≤ vMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |v s - v r| ≤ aMax * |s - r|) ∧ ∫ s in (0)..T, v s = D

end Trajectories.PositionState1D

namespace Trajectories.Jerk1D

/-- The fastest time: the S-curve. -/
noncomputable def tStar (dv aMax jMax : ℝ) : ℝ :=
  if dv ≤ aMax ^ 2 / jMax then 2 * Real.sqrt (dv / jMax) else dv / aMax + aMax / jMax

end Trajectories.Jerk1D

namespace Trajectories.Position1D

/-- The fastest rest-to-rest time over the distance `D`: a triangle if `vMax` is never reached,
else a trapezoid. -/
noncomputable abbrev tStar := Jerk1D.tStar

/-- `v` is a rest-to-rest motion over `[0, T]` within the limits that covers the distance `D`. -/
abbrev Moves (D : ℝ) := PositionState1D.Moves D 0 0

/-- A motion can take `tStar` and every longer time, and no shorter one. -/
theorem exists_moves_iff {D vMax aMax T : ℝ} (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    (∃ v, Moves D vMax aMax T v) ↔ tStar D vMax aMax ≤ T := sorry

end Trajectories.Position1D

namespace Trajectories.Jerk1D

/-- `a` is the acceleration of a motion over `[0, T]` that starts and ends at zero acceleration, keeps
`|a| ≤ aMax` and `|jerk| ≤ jMax`, and changes the velocity by `dv`. -/
abbrev Changes := Position1D.Moves

/-- The same for a change of speed under a jerk limit. -/
theorem exists_changes_iff {dv aMax jMax T : ℝ} (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    (∃ a, Changes dv aMax jMax T a) ↔ tStar dv aMax jMax ≤ T := sorry

end Trajectories.Jerk1D

/-! ## `spec/multi-axis-rest.md`: several joints from rest to rest -/

namespace Trajectories.Sync

open Position1D

variable {n : ℕ} (D vMax aMax : Fin n → ℝ)

/-- Every axis has a motion within its limits that takes exactly `T`. -/
def AllMove (T : ℝ) : Prop := ∀ i, ∃ v, Moves (D i) (vMax i) (aMax i) T v

/-- The least common time is that of the slowest joint. -/
theorem allMove_isLeast [NeZero n] (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) :
    IsLeast {T | AllMove D vMax aMax T}
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar (D i) (vMax i) (aMax i)) := sorry

end Trajectories.Sync

/-! ## `spec/limits-and-durations.md`, without a jerk limit

Also `spec/position-state-1dof.md` (`x` is the speed) and `spec/velocity-state-1dof.md` (`x` is the acceleration). -/

namespace Trajectories.Ramp

/-- The range `[lo, hi]` of the quantity, with zero inside it, and its greatest rates of fall and of rise. -/
structure Limits where
  lo : ℝ
  hi : ℝ
  down : ℝ
  up : ℝ
  lo_neg : lo < 0
  hi_pos : 0 < hi
  down_pos : 0 < down
  up_pos : 0 < up

/-- The limits of `-x`. -/
def Limits.mirror (L : Limits) : Limits where
  lo := -L.hi
  hi := -L.lo
  down := L.up
  up := L.down
  lo_neg := neg_lt_zero.2 L.hi_pos
  hi_pos := neg_pos.2 L.lo_neg
  down_pos := L.up_pos
  up_pos := L.down_pos

/-- `x` goes from `b` to `c` in the time `T` within the limits, and its integral is `D`. -/
structure Moves (L : Limits) (D b c T : ℝ) (x : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  start : x 0 = b
  finish : x T = c
  bound : ∀ s ∈ Icc 0 T, x s ∈ Icc L.lo L.hi
  rate : ∀ r s, 0 ≤ r → r ≤ s → s ≤ T → x s - x r ∈ Icc (-(L.down * (s - r))) (L.up * (s - r))
  total : (∫ s in (0)..T, x s) = D

/-- The durations of the motions from `b` to `c` with the integral `D`. -/
def durations (L : Limits) (D b c : ℝ) : Set ℝ := {T | ∃ x, Moves L D b c T x}

/-- The time of the direct ramp from `b` to `c`. -/
noncomputable def tMin (L : Limits) (b c : ℝ) : ℝ := max ((c - b) / L.up) ((b - c) / L.down)

/-- The integral of the direct ramp. -/
noncomputable def direct (L : Limits) (b c : ℝ) : ℝ := (b + c) / 2 * tMin L b c

/-- The square of the peak at which a rise and a fall without a hold have the integral `D`. -/
noncomputable def level (L : Limits) (D b c : ℝ) : ℝ :=
  (2 * L.up * L.down * D + L.down * b ^ 2 + L.up * c ^ 2) / (L.up + L.down)

/-- The duration of the motion that rises to `√level`, or to `hi` and holds there, and has the integral `D`. -/
noncomputable def reach (L : Limits) (D b c : ℝ) : ℝ :=
  let p := min L.hi √(level L D b c)
  (D + (p - b) ^ 2 / (2 * L.up) + (p - c) ^ 2 / (2 * L.down)) / p

/-- The duration of the motion from `b < 0` to `c < 0` that rises to `-√level` only. -/
noncomputable def leave (L : Limits) (D b c : ℝ) : ℝ :=
  -(√(level L D b c) * (1 / L.up + 1 / L.down)) - b / L.up - c / L.down

/-- The durations at which every motion has an integral below `D`. -/
def gap (L : Limits) (D b c : ℝ) : Set ℝ :=
  {T | 0 < level L D b c ∧ leave L D b c < T ∧ T < reach L D b c}

/-- **The least duration.** -/
noncomputable def tStar (L : Limits) (D b c : ℝ) : ℝ :=
  if D = direct L b c then tMin L b c
  else if direct L b c < D then reach L D b c
  else reach L.mirror (-D) (-b) (-c)

variable {L : Limits} {D b c T : ℝ}

/-- `tStar` is the least time. -/
theorem fastest_isLeast (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    IsLeast (durations L D b c) (tStar L D b c) := sorry

/-- A motion can take every time from the direct ramp on, except those in the two gaps. -/
theorem exists_moves_iff_gaps (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    (∃ x, Moves L D b c T x) ↔ tMin L b c ≤ T ∧ T ∉ gap L D b c ∧ T ∉ gap L.mirror (-D) (-b) (-c) := sorry

end Trajectories.Ramp

/-! ## Position control with a jerk limit: the motions -/

namespace Trajectories.PositionJerk1D

/-- The integral of `a` from 0 to `t`. -/
noncomputable def velocity (a : ℝ → ℝ) (t : ℝ) : ℝ := ∫ s in (0)..t, a s

end Trajectories.PositionJerk1D

namespace Trajectories.PositionJerkState1D

open PositionJerk1D

/-- The speed at `t`. -/
noncomputable def vel (v0 : ℝ) (a : ℝ → ℝ) (t : ℝ) : ℝ := v0 + velocity a t

end Trajectories.PositionJerkState1D

namespace Trajectories.Recovery

open PositionJerkState1D

structure Bounds where
  vMin : ℝ
  vMax : ℝ
  aMin : ℝ
  aMax : ℝ
  j : ℝ

abbrev Bounds.symmetric (V A J : ℝ) : Bounds := ⟨-V, V, -A, A, J⟩

/-- Limits per direction. Both ranges contain zero inside them. -/
structure Limits extends Bounds where
  vMin_neg : vMin < 0
  vMax_pos : 0 < vMax
  aMin_neg : aMin < 0
  aMax_pos : 0 < aMax
  j_pos : 0 < j

/-- The jerk limit on `[0, T]`. -/
def Jerk (j T : ℝ) (a : ℝ → ℝ) : Prop := ∀ s ∈ Icc 0 T, ∀ t ∈ Icc 0 T, |a t - a s| ≤ j * |t - s|

/-- A motion within the limits from `(v0, a0)` to `(vf, af)` over the signed distance `D`. -/
structure Motion (L : Bounds) (D v0 a0 vf af T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  acc_end : a T = af
  jerk : Jerk L.j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc L.aMin L.aMax
  vel_bound : ∀ t ∈ Icc 0 T, vel v0 a t ∈ Icc L.vMin L.vMax
  vel_end : vel v0 a T = vf
  displacement : (∫ t in (0)..T, vel v0 a t) = D

/-- The durations at which a motion within the limits exists. -/
def durations (L : Limits) (D v0 a0 vf af : ℝ) : Set ℝ := {T | ∃ a, Motion L.toBounds D v0 a0 vf af T a}

/-- Velocity reached by taking the acceleration to zero at full jerk. -/
noncomputable def settled (L : Limits) (v x : ℝ) : ℝ := v + x * |x| / (2 * L.j)

/-- A state from which the limits can be kept. -/
def Within (L : Limits) (v x : ℝ) : Prop :=
  x ∈ Icc L.aMin L.aMax ∧ v ∈ Icc L.vMin L.vMax ∧ settled L v x ∈ Icc L.vMin L.vMax

end Trajectories.Recovery

/-! ## No direction is special -/

namespace Trajectories.Recovery

def Bounds.mirror (L : Bounds) : Bounds := ⟨-L.vMax, -L.vMin, -L.aMax, -L.aMin, L.j⟩

/-- The limits with every sign flipped. -/
def Limits.mirror (L : Limits) : Limits where
  toBounds := L.toBounds.mirror
  vMin_neg := neg_lt_zero.mpr L.vMax_pos
  vMax_pos := neg_pos.mpr L.vMin_neg
  aMin_neg := neg_lt_zero.mpr L.aMax_pos
  aMax_pos := neg_pos.mpr L.aMin_neg
  j_pos := L.j_pos

/-- All signs turned around. -/
theorem durations_mirror (L : Limits) (D v0 a0 vf af : ℝ) :
    durations L.mirror (-D) (-v0) (-a0) (-vf) (-af) = durations L D v0 a0 vf af := sorry

end Trajectories.Recovery

/-! ### Backwards in time -/

namespace Trajectories.Recovery

/-- The limits seen backwards in time: the acceleration range is reflected, the velocity range is kept. -/
def Limits.reverse (L : Limits) : Limits where
  vMin := L.vMin
  vMax := L.vMax
  aMin := -L.aMax
  aMax := -L.aMin
  j := L.j
  vMin_neg := L.vMin_neg
  vMax_pos := L.vMax_pos
  aMin_neg := neg_lt_zero.mpr L.aMax_pos
  aMax_pos := neg_pos.mpr L.aMin_neg
  j_pos := L.j_pos

/-- A motion run backwards. -/
theorem durations_reverse (L : Limits) (D v0 a0 vf af : ℝ) :
    durations L.reverse D vf (-af) v0 (-a0) = durations L D v0 a0 vf af := sorry

end Trajectories.Recovery

/-! ## `spec/position-jerk-1dof.md`: from rest to rest -/

namespace Trajectories.PositionJerkState1D

abbrev BoundaryMotion (D v0 a0 vf af V A J T : ℝ) :=
  Recovery.Motion (.symmetric V A J) D v0 a0 vf af T

end Trajectories.PositionJerkState1D

namespace Trajectories.PositionJerk1D

open PositionJerkState1D

/-- `a` is the acceleration of a rest-to-rest motion over `[0, T]` covering `D` within the limits. -/
abbrev Moves (D V A J T : ℝ) := BoundaryMotion D 0 0 0 0 V A J T

/-- Fastest time to change velocity by `w` with zero acceleration at both ends. -/
noncomputable abbrev tr (aMax jMax w : ℝ) : ℝ := Jerk1D.tStar w aMax jMax

/-- Peak velocity for a move without a cruise. -/
noncomputable def vPeak (D aMax jMax : ℝ) : ℝ :=
  if D ≤ 2 * aMax ^ 3 / jMax ^ 2 then
    (D * Real.sqrt jMax / 2) ^ (2 / 3 : ℝ)
  else
    (-(aMax ^ 2 / jMax) + Real.sqrt ((aMax ^ 2 / jMax) ^ 2 + 4 * aMax * D)) / 2

/-- The rise time plus the distance divided by the speed limit if there is a cruise,
or twice the rise time to the peak otherwise. -/
noncomputable def tStar (D vMax aMax jMax : ℝ) : ℝ :=
  if vMax * tr aMax jMax vMax ≤ D then tr aMax jMax vMax + D / vMax
  else 2 * tr aMax jMax (vPeak D aMax jMax)

/-- `tStar` is the least time. -/
theorem fastest_isLeast {D vMax aMax jMax : ℝ} (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) := sorry

end Trajectories.PositionJerk1D

/-! ## `spec/position-jerk-directional-1dof.md`: between any two states

Also `spec/position-jerk-general-1dof.md` and `spec/position-jerk-state-1dof.md`. The least time is the least number
that the table of `spec/limits-and-durations.md` gives. Speeds, accelerations and distances are divided by the jerk
limit. -/

namespace Trajectories.PositionJerkGeneral1D

noncomputable def base (v a : ℝ) := v - a^2/2

noncomputable def offset (v a : ℝ) := base v a * a + a^3/6

noncomputable def gain (p h : ℝ) := p^2 + p*h

noncomputable def area (v a w f p z h k c : ℝ) :=
  let m := base v a + gain p h
  ((m + base v a)*(2*p+h) + (m + base w f)*(2*z+k))/2 + m*c -
    offset v a + offset w f

end Trajectories.PositionJerkGeneral1D

namespace Trajectories.Directional

open PositionJerk1D PositionJerkGeneral1D
open Recovery (Limits Motion Within durations)

noncomputable section

/-- The phases of an envelope contact of duration `T`: every duration is nonnegative, a hold is positive only at
its own limit, and a cruise only where the falling line passes acceleration zero. -/
def Phases (a f P N T p z h k c : ℝ) : Prop :=
  a ≤ p ∧ -f ≤ z ∧ 0 ≤ p+z ∧ p ≤ P ∧ z ≤ N ∧
  0 ≤ h ∧ 0 ≤ k ∧ 0 ≤ c ∧ (h = 0 ∨ p = P) ∧ (k = 0 ∨ z = N) ∧
  (c = 0 ∨ (0 ≤ p ∧ 0 ≤ z)) ∧ T = 2*(p+z)+h+k+c+f-a

/-- Phases that join the end speeds, cruise only at `V` and do not pass `V` at their peak. -/
def Fits (v a w f V P N T p z h k c : ℝ) : Prop :=
  let m := base v a + gain p h
  Phases a f P N T p z h k c ∧ m = base w f + gain z k ∧
  (c = 0 ∨ m = V) ∧ (p ≤ 0 ∨ z ≤ 0 ∨ m ≤ V)

/-! ### The rows of the table -/

/-- The row *no holds*, for `x = p + z` in `(0, P + N]`, and before it the single rising line (`x = 0`). -/
def NoHold (W l r P N p z : ℝ) : Prop :=
  let x := p+z
  (x = 0 ∧ r = l ∧ W = 0) ∨
    (x ∈ Ioc 0 (P+N) ∧ p = (x+(r-l)/x)/2 ∧ z = (x-(r-l)/x)/2 ∧
      x^4 + 4*(l+r)*x^2 - 4*W*x - (r-l)^2 = 0)

/-- A row with one hold, at the limit `A`; the other switch `z` is at most the other limit `B`. The row *top
hold* is `OneHold W l r P N z h`, the row *bottom hold* is `OneHold W r l N P p k`. -/
def OneHold (W l r A B z h : ℝ) : Prop :=
  z ∈ Icc (-A) B ∧ h = (r-l+z^2-A^2)/A ∧
  (l+r+z^2)*(A^2+(r-l)+z^2) + 2*A*z*(2*r+z^2) - 2*A*W = 0

/-- The row *both holds*, in the speed `m` at acceleration zero. -/
def TwoHolds (W l r V P N m h k : ℝ) : Prop :=
  m ≤ V ∧ h = (m-l-P^2)/P ∧ k = (m-r-N^2)/N ∧
  (P+N)*m^2 + P*N*(P+N)*m + P*N*(P*l+N*r) - N*l^2 - P*r^2 - 2*P*N*W = 0

/-- The row *cruise at `v_max`*: the first ramp uses `P`, the last one `N`. -/
def Cruise (W l r V P N c : ℝ) : Prop :=
  c = (W - ((V+l)*tr P 1 (V-l) + (V+r)*tr N 1 (V-r))/2)/V

/-- The row of the table that belongs to the phases `p z h k c`. -/
def Equation (W l r V P N p z h k c : ℝ) : Prop :=
  if c ≠ 0 then Cruise W l r V P N c
  else if h = 0 then
    if k = 0 then NoHold W l r P N p z else OneHold W r l N P p k
  else if k = 0 then OneHold W l r P N z h
  else TwoHolds W l r V P N (l + gain p h) h k

/-- `T` is the duration of phases that fit the end states and satisfy their row of the table. -/
def Root (D v a w f V P N T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V P N T p z h k c ∧
    Equation (D + offset v a - offset w f) (base v a) (base w f) V P N p z h k c

/-- All speed- and phase-admissible rows of the table, in seconds: those of the upper envelope and, for the
mirrored axis, those of the lower one. -/
def roots (L : Limits) (D v0 a0 vf af : ℝ) : Set ℝ :=
  {t | Root (D/L.j) (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) t ∨
    Root (-(D/L.j)) (-(v0/L.j)) (-(a0/L.j)) (-(vf/L.j)) (-(af/L.j)) (-(L.vMin/L.j)) (-L.aMin/L.j)
      (L.aMax/L.j) t}

/-- The closed form of the least duration: the least candidate of the table. -/
def tClosed (L : Limits) (D v0 a0 vf af : ℝ) : ℝ := sInf (roots L D v0 a0 vf af)

/-- `tClosed` is the least time. -/
theorem closed_isLeast {D : ℝ} {L : Limits} {v0 a0 vf af : ℝ} (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax)
    (hvf : vf ∈ Icc L.vMin L.vMax) (hs : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) :
    IsLeast (durations L D v0 a0 vf af) (tClosed L D v0 a0 vf af) := sorry

end

end Trajectories.Directional

/-! ## Every long enough duration -/

namespace Trajectories.Durations

/-- Every long enough duration is in `S`. -/
def EventuallyAll (S : Set ℝ) : Prop := ∃ B, Ici B ⊆ S

end Trajectories.Durations

/-! ## `spec/limits-and-durations.md`, several joints: the least common duration -/

namespace Trajectories.FixedDuration

open PositionJerkGeneral1D

noncomputable section

/-- The switches `p` and `-z` of an envelope contact, its holds `h` and `k` and its cruise `c`. -/
structure Contact where
  p : ℝ
  z : ℝ
  h : ℝ
  k : ℝ
  c : ℝ

/-- The end speeds with the end accelerations taken off differ by this much. -/
def excess (v a w f : ℝ) : ℝ := base w f - base v a

/-- The first switch and the hold of a ramp from acceleration zero that gains the speed `g`. -/
def ramp (A g : ℝ) : ℝ × ℝ := (min A √g, max 0 (g/A - A))

end

end Trajectories.FixedDuration

namespace Trajectories.Directional

open PositionJerkGeneral1D (base area gain)
open FixedDuration (Contact excess ramp)
open Recovery (Limits)

noncomputable section

/-- The contact with no speed limit, for `S = T + a - f` and `e` the difference of the extended end speeds.
The five cases are: a single rising line, no hold, both holds, a hold at `P` only, a hold at `-N` only. -/
def free (a P N S e : ℝ) : Contact :=
  if S = 0 then ⟨a, -a, 0, 0, 0⟩
  else if S^2/4 - N*S ≤ e ∧ e ≤ P*S - S^2/4 then ⟨S/4 + e/S, S/4 - e/S, 0, 0, 0⟩
  else if (P+N)^2 - N*S ≤ e ∧ e ≤ P*S - (P+N)^2 then
    ⟨P, N, (e + N*S - (P+N)^2)/(P+N), (P*S - e - (P+N)^2)/(P+N), 0⟩
  else if (P-N)*S/2 ≤ e then ⟨P, √(P*S - e) - P, S - 2*√(P*S - e), 0, 0⟩
  else ⟨√(N*S + e) - N, N, 0, S - 2*√(N*S + e), 0⟩

/-- The test that the end states can be joined in the time `T` with no speed limit and no distance to cover. -/
def Joins (v a w f P N T : ℝ) : Prop :=
  let S := T + a - f
  let e := excess v a w f
  let q := free a P N S e
  0 ≤ S ∧ (S = 0 → e = 0) ∧ -(N*S) ≤ e ∧ e ≤ P*S ∧ a ≤ q.p ∧ -f ≤ q.z

/-- The contact at duration `T`: `free`, or two ramps to the speed limit and a cruise if `free` passes it. -/
def contact (v a w f V P N T : ℝ) : Contact :=
  let q := free a P N (T + a - f) (excess v a w f)
  if 0 < q.p ∧ 0 < q.z ∧ V < base v a + gain q.p q.h then
    let l := ramp P (V - base v a)
    let r := ramp N (V - base w f)
    ⟨l.1, r.1, l.2, r.2, T + a - f - (2*(l.1 + r.1) + l.2 + r.2)⟩
  else q

/-- The furthest an axis can go in the time `T`. -/
def reach (v a w f V P N T : ℝ) : ℝ :=
  let q := contact v a w f V P N T
  area v a w f q.p q.z q.h q.k q.c

/-- The furthest motion in the other direction covers minus this much: the reach of the mirrored axis, whose
upper speed limit is `-lo` and whose acceleration limits are exchanged. -/
def reachBack (v a w f lo P N T : ℝ) : ℝ := reach (-v) (-a) (-w) (-f) (-lo) N P T

/-- **The explicit test that one axis has a motion of duration `T`:** the end states can be joined in that
time, and `D` lies between the furthest reaches of the two directions. -/
def Feasible (L : Limits) (D v0 a0 vf af T : ℝ) : Prop :=
  Joins (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ∧
    -reachBack (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMin/L.j) (L.aMax/L.j) (-L.aMin/L.j) T ≤ D/L.j ∧
    D/L.j ≤ reach (v0/L.j) (a0/L.j) (vf/L.j) (af/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j) T

/-- The test is exact. -/
theorem feasible_iff {D T : ℝ} {L : Limits} {v0 a0 vf af : ℝ} (h : Recovery.Within L v0 a0)
    (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hs : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) :
    (∃ g, Recovery.Motion L.toBounds D v0 a0 vf af T g) ↔ Feasible L D v0 a0 vf af T := sorry

end

end Trajectories.Directional

namespace Trajectories.DirectionalSync

open Recovery (Limits Motion Within durations)

/-- The validity conditions of one joint: its state is within the limits and passes the directional condition,
and its target passes its own. -/
structure Valid (L : Limits) (v0 a0 vf af : ℝ) : Prop where
  start : Within L v0 a0
  af_mem : af ∈ Icc L.aMin L.aMax
  vf_mem : vf ∈ Icc L.vMin L.vMax
  target : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax

/-- One joint can take every long enough duration. -/
theorem Valid.eventuallyAll {M : Limits} {d s0 c0 sf cf : ℝ} (h : Valid M s0 c0 sf cf) :
    Durations.EventuallyAll (durations M d s0 c0 sf cf) := sorry

variable {ι : Type*} {L : ι → Limits} {D v0 a0 vf af : ι → ℝ} {T tMin δ : ℝ}

/-- The durations at which every joint has a motion. -/
def Common (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : Set ℝ :=
  ⋂ i, durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- The least common duration. -/
noncomputable def tSync (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : ℝ := sInf (Common L D v0 a0 vf af)

/-- There is one. -/
theorem tSync_isLeast (h : ∀ i, Valid (L i) (v0 i) (a0 i) (vf i) (af i)) [Finite ι] [Nonempty ι] :
    IsLeast (Common L D v0 a0 vf af) (tSync L D v0 a0 vf af) := sorry

/-- The candidate durations of all the joints: the rows of the table, for each joint and for its mirror. -/
def candidates (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : Set ℝ :=
  ⋃ i, Directional.roots (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- The explicit test that every joint has a motion of duration `T`. -/
def Passes (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (T : ℝ) : Prop :=
  ∀ i, Directional.Feasible (L i) (D i) (v0 i) (a0 i) (vf i) (af i) T

/-- **The search with a minimum duration:** the least common duration that is at least `tMin` exists, and it is
the least of `tMin` and the finitely many candidates that is at least `tMin` and passes the test. -/
theorem search_isLeast (h : ∀ i, Valid (L i) (v0 i) (a0 i) (vf i) (af i)) [Finite ι] (tMin : ℝ) :
    ∃ T, IsLeast (Common L D v0 a0 vf af ∩ Ici tMin) T ∧
      IsLeast {T | T ∈ insert tMin (candidates L D v0 a0 vf af) ∧ tMin ≤ T ∧
        Passes L D v0 a0 vf af T} T := sorry

/-- **The search for a duration in whole cycles:** the least cycle count `k` with `k δ` at least `tMin` that
passes the test exists. It is `⌈x / δ⌉` for `x` equal to `tMin` or one of the finitely many candidates, and it
is the least of those counts that qualifies. -/
theorem discrete_search (h : ∀ i, Valid (L i) (v0 i) (a0 i) (vf i) (af i)) [Finite ι]
    (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | Passes L D v0 a0 vf af ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k ∧
      (∃ x ∈ insert tMin (candidates L D v0 a0 vf af), k = ⌈x / δ⌉₊) ∧
      IsLeast {k : ℕ | (∃ x ∈ insert tMin (candidates L D v0 a0 vf af), k = ⌈x / δ⌉₊) ∧
        Passes L D v0 a0 vf af ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k := sorry

end Trajectories.DirectionalSync

/-! ## `spec/limits-and-durations.md`, several joints from rest to rest with a jerk limit -/

namespace Trajectories.VelocityState1D

/-- Velocity change of the direct full-jerk ramp from `a0` to `af` in time `|af - a0| / j`. -/
noncomputable def dvDirect (a0 af j : ℝ) : ℝ :=
  (a0 + af) * |af - a0| / (2 * j)

/-- Closed-form optimal duration when `vf - v0 > dvDirect a0 af j` (upper envelope `G`). -/
noncomputable def tStarPos (dv a0 af aMax j : ℝ) : ℝ :=
  let q := j * dv + (a0 ^ 2 + af ^ 2) / 2
  if q ≤ aMax ^ 2 then
    (2 * Real.sqrt q - a0 - af) / j
  else
    dv / aMax + ((aMax - a0) ^ 2 + (aMax - af) ^ 2) / (2 * j * aMax)

/-- Closed-form least duration from `(v0, a0)` to `(vf, af)` under `|a| ≤ aMax` and `|jerk| ≤ j`. -/
noncomputable def tStar (v0 a0 vf af aMax j : ℝ) : ℝ :=
  let dv := vf - v0
  let dv0 := dvDirect a0 af j
  if dv = dv0 then |af - a0| / j
  else if dv0 < dv then tStarPos dv a0 af aMax j
  else tStarPos (-dv) (-a0) (-af) aMax j

end Trajectories.VelocityState1D

/-! ### One joint, and the group -/

namespace Trajectories.PositionJerkGeneral1D

abbrev Motion := PositionJerkState1D.BoundaryMotion

/-- The velocity-from-any-state lower bound and the attained displacement envelopes at time T. -/
def Allowed (D v0 a0 vf af V A J T : ℝ) : Prop :=
  let S := {d | ∃ b, Motion d v0 a0 vf af V A J T b}
  VelocityState1D.tStar v0 a0 vf af A J ≤ T ∧
  ∃ L U, IsLeast S L ∧ IsGreatest S U ∧ D ∈ Icc L U

/-- The least duration of one joint with equal limits in both directions. -/
noncomputable def tStar (D v0 a0 vf af V A J : ℝ) :=
  sInf {T | Allowed D v0 a0 vf af V A J T}

/-- Velocity reached by applying opposing jerk until acceleration vanishes. -/
noncomputable def settled (v a J : ℝ) := v + a * |a| / (2 * J)

/-- `tStar` is the least time. -/
theorem fastest_isLeast {D v0 a0 vf af V A J : ℝ} (hv : 0 < V) (ha : 0 < A) (hj : 0 < J)
    (h0 : |v0| ≤ V) (ha0 : |a0| ≤ A) (hf : |vf| ≤ V) (haf : |af| ≤ A)
    (hs : |settled v0 a0 J| ≤ V) (he : |settled vf (-af) J| ≤ V) :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tStar D v0 a0 vf af V A J) := sorry

end Trajectories.PositionJerkGeneral1D

namespace Trajectories.SyncGeneral

variable {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ)

/-- The durations for which axis `i` has a motion of exactly that duration. -/
def Feasible (i : Fin n) : Set ℝ :=
  {T | ∃ a, PositionJerkGeneral1D.Motion (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i) T a}

/-- The durations that work for every axis at once. -/
def Common : Set ℝ := ⋂ i, Feasible D v0 a0 vf af V A J i

/-- Axis `i`'s own fastest time, as in `PositionJerkGeneral1D`. -/
noncomputable def tStar (i : Fin n) : ℝ :=
  PositionJerkGeneral1D.tStar (D i) (v0 i) (a0 i) (vf i) (af i) (V i) (A i) (J i)

/-- The least common duration is that of the slowest joint. -/
theorem sync_isLeast_of_rest [NeZero n] (hV : ∀ i, 0 < V i) (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i)
    (hv0 : ∀ i, v0 i = 0) (ha0 : ∀ i, a0 i = 0) (hvf : ∀ i, vf i = 0) (haf : ∀ i, af i = 0) :
    IsLeast (Common D v0 a0 vf af V A J)
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar D v0 a0 vf af V A J i) := sorry

end Trajectories.SyncGeneral

/-! ## `spec/limits-and-durations.md`, several joints on a straight line -/

namespace Trajectories.PhaseSync

variable {ι : Type*} [Fintype ι]

/-- The axes that move. -/
noncomputable def support (u : ι → ℝ) : Finset ι := Finset.univ.filter fun i => u i ≠ 0

/-- The tightest scaled limit, `min L i / |u i|` over the axes that move. -/
noncomputable def lineLimit (u L : ι → ℝ) (h : (support u).Nonempty) : ℝ :=
  (support u).inf' h fun i => L i / |u i|

end Trajectories.PhaseSync

namespace Trajectories.DirectionalLine

open Recovery (Limits Motion)
open PhaseSync (support lineLimit)

variable {ι : Type*} [Fintype ι]

/-- The limits of the scalar motion along the line: for each limit the tightest over the joints that move. A
joint with `u i < 0` bounds the scalar speed from above by `vMin i / u i` and from below by `vMax i / u i`, and
the same for the acceleration. -/
noncomputable def lineLimits (u : ι → ℝ) (L : ι → Limits) (hu : (support u).Nonempty) : Limits where
  vMin := (support u).sup' hu fun i => min ((L i).vMin / u i) ((L i).vMax / u i)
  vMax := (support u).inf' hu fun i => max ((L i).vMin / u i) ((L i).vMax / u i)
  aMin := (support u).sup' hu fun i => min ((L i).aMin / u i) ((L i).aMax / u i)
  aMax := (support u).inf' hu fun i => max ((L i).aMin / u i) ((L i).aMax / u i)
  j := lineLimit u (fun i => (L i).j) hu
  vMin_neg := omitted
  vMax_pos := omitted
  aMin_neg := omitted
  aMax_pos := omitted
  j_pos := omitted

/-- All joints keep their limits exactly when the motion along the line keeps `lineLimits`. -/
theorem line_motion_iff {u : ι → ℝ} {L : ι → Limits} {d s0 c0 sf cf T : ℝ} {b : ℝ → ℝ} (hu : (support u).Nonempty) :
    (∀ i, Motion (L i).toBounds (u i * d) (u i * s0) (u i * c0) (u i * sf) (u i * cf) T fun t => u i * b t) ↔
      Motion (lineLimits u L hu).toBounds d s0 c0 sf cf T b := sorry

/-- The line is never faster than the group without it. -/
theorem tSync_le_line {u : ι → ℝ} {L : ι → Limits} {d s0 c0 sf cf : ℝ} (hu : (support u).Nonempty)
    (hv : DirectionalSync.Valid (lineLimits u L hu) s0 c0 sf cf) :
    DirectionalSync.tSync L (fun i => u i * d) (fun i => u i * s0) (fun i => u i * c0) (fun i => u i * sf)
      (fun i => u i * cf) ≤ Directional.tClosed (lineLimits u L hu) d s0 c0 sf cf := sorry

end Trajectories.DirectionalLine

/-! ## `spec/fixed-duration-general.md`: one joint in exactly a given duration

`side` is computed exactly in rational numbers. It is 0 if a motion of the duration cannot get as far as the
target. -/

namespace Trajectories.DirectionalTable

section Table

variable {K : Type} [Field K] [LinearOrder K] [IsStrictOrderedRing K]

def radical (q s g : K) : Bool :=
  if 0 ≤ q then if 0 ≤ s then true else decide (s*s*g ≤ q*q)
  else if 0 ≤ s then decide (q*q ≤ s*s*g) else false

def losses (q s g t h : K) : Bool :=
  decide (0 ≤ q) && radical (q*q - s*s*g - t*t*h) (-(2*s*t)) (g*h)

def flatLoss (a g : K) : K :=
  if g ≤ a*a then 0 else g*a*a + g*g

def rootLoss (a g : K) : K :=
  if g ≤ a*a then 2*a*g else 0

def cruise (Y l r V P N S : K) : ℕ :=
  let g := V-l
  let h := V-r
  let q := P*N*(6*V*S-Y) - 3*N*flatLoss P g - 3*P*flatLoss N h
  if losses q (3*N*rootLoss P g) g (3*P*rootLoss N h) h then 6 else 0

/-- Rational switches and holds with common denominator d. -/
def rational (code : ℕ) (Y l r b f V P N S d p z h : K) : ℕ :=
  let m := l*d*d + p*(p+h)
  if b*d ≤ p ∧ -(f*d) ≤ z then
    if 0 < p ∧ 0 < z ∧ V*d*d < m then cruise Y l r V P N S
    else if Y*d*d ≤ 3*((m+r*d*d)*S - (r-l)*(2*p+h)*d) then code else 0
  else 0

def top (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let g := P*S-e
  let m := l+P*P+P*S
  if b ≤ P ∧ radical (f-P) 1 g then
    if 0 < P ∧ P*P < g ∧ !radical (V-m) (2*P) g then cruise Y l r V P N S
    else if radical (3*((m+r)*S-e*(2*P+S))-Y) (-(6*g)) g then 4 else 0
  else 0

def bottom (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let g := N*S+e
  let m := l+g+N*N
  if radical (-(N+b)) 1 g ∧ -f ≤ N then
    if N*N < g ∧ 0 < N ∧ !radical (V-m) (2*N) g then cruise Y l r V P N S
    else if radical (3*((m+r)*S+e*(2*N))-Y) (-(6*g)) g then 5 else 0
  else 0

def choose (Y l r b f V P N S : K) : ℕ :=
  let e := r-l
  let U := P+N
  let x := S*S/4
  if 0 ≤ S ∧ -(N*S) ≤ e ∧ e ≤ P*S then
    if S ≤ 0 then rational 1 Y l r b f V P N S 1 b (-b) 0
    else if x-N*S ≤ e ∧ e ≤ P*S-x then rational 2 Y l r b f V P N S S (x+e) (x-e) 0
    else if U*U-N*S ≤ e ∧ e ≤ P*S-U*U then
      rational 3 Y l r b f V P N S U (P*U) (N*U) (e+N*S-U*U)
    else if (P-N)*S/2 ≤ e then top Y l r b f V P N S
    else bottom Y l r b f V P N S
  else 0

def side (D v b w f V P N T : K) : ℕ :=
  let l := v-b*b/2
  let r := w-f*f/2
  choose (6*D+6*l*b-6*r*f+b*b*b-f*f*f) l r b f V P N (T+b-f)

end Table

section Physical

open Recovery (Limits Motion Within)
open scoped Classical

variable {b f v w T : ℝ} {L : Limits} (hv : Within L v b) (hf : f ∈ Icc L.aMin L.aMax) (hw : w ∈ Icc L.vMin L.vMax)
    (hs : w - f * |f| / (2 * L.j) ∈ Icc L.vMin L.vMax)

include hv hf hw hs

/-- A direction that refuses a target refuses every target beyond it: where the furthest motion of the duration
does not reach `X`, no motion ends at `E` or beyond. `X` is a displacement times `J²`, so that a target less an
allowance is a binary fraction where the target and the allowance times `J²` are. -/
theorem side_far {X E : ℝ}
    (no : side X (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T) = 0)
    (far : X ≤ L.j*L.j*E) : ¬ ∃ a, Motion L.toBounds E v b w f T a := sorry

/-- The same for the other direction: where the least far motion ends beyond `X`, no motion ends at `E` or
before. -/
theorem side_near {X E : ℝ}
    (no : side (-X) (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T) = 0)
    (near : L.j*L.j*E ≤ X) : ¬ ∃ a, Motion L.toBounds E v b w f T a := sorry

/-- The other half of the rule: where neither direction refuses, the one asked for `X` and the other for `Y`
with `X ≤ Y`, a motion of the duration ends at a displacement between the two. `X` and `Y` are displacements
times `J²`, as in `side_far`: for a target less and plus a margin, some motion ends within the margin. -/
theorem side_within {X Y : ℝ} (xy : X ≤ Y)
    (far : 0 < side X (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T))
    (near : 0 < side (-Y) (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T)) :
    ∃ E, X ≤ L.j*L.j*E ∧ L.j*L.j*E ≤ Y ∧ ∃ a, Motion L.toBounds E v b w f T a := sorry

end Physical

end Trajectories.DirectionalTable

/-! ## `spec/brake-1dof.md`: a stop within the limits -/

namespace Trajectories.Brake

/-- A stop over `[0, T]` with bounded velocity and acceleration and a Lipschitz bound on acceleration. -/
def Stops (v0 a0 vMax aMax j T : ℝ) (a : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ a 0 = a0 ∧ a T = 0 ∧ (∀ s ∈ Icc 0 T, |a s| ≤ aMax) ∧
    (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |a s - a r| ≤ j * |s - r|) ∧
    (∀ t ∈ Icc 0 T, |v0 + ∫ s in (0)..t, a s| ≤ vMax) ∧ v0 + ∫ s in (0)..T, a s = 0

/-- The upper envelope for the acceleration of a stop. -/
noncomputable def G (a0 aMax j T s : ℝ) : ℝ :=
  min aMax (min (a0 + j * s) (j * (T - s)))

/-- The lower envelope for the acceleration of a stop. -/
noncomputable def H (a0 aMax j T s : ℝ) : ℝ :=
  max (-aMax) (max (a0 - j * s) (-(j * (T - s))))

/-- The durations the envelopes allow. -/
def Allowed (v0 a0 aMax j T : ℝ) : Prop :=
  |a0| / j ≤ T ∧ (∫ s in (0)..T, H a0 aMax j T s) ≤ -v0 ∧
    -v0 ≤ ∫ s in (0)..T, G a0 aMax j T s

variable {v0 a0 vMax aMax j : ℝ}

/-- **The condition is exact.** A stop exists from a state just when the state is within the limits and
removing its acceleration at full jerk leads to a velocity within the limit. -/
theorem exists_stop_iff (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) :
    (∃ T a, Stops v0 a0 vMax aMax j T a) ↔
      |v0| ≤ vMax ∧ |a0| ≤ aMax ∧ |v0 + a0 * |a0| / (2 * j)| ≤ vMax := sorry

/-- There is a shortest stop, and no velocity limit makes it longer. -/
theorem optimal_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax) (ha0 : |a0| ≤ aMax)
    (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ Topt, IsLeast {T | ∃ a, Stops v0 a0 vMax aMax j T a} Topt ∧ IsLeast {T | Allowed v0 a0 aMax j T} Topt := sorry

end Trajectories.Brake

namespace Trajectories.Recovery

open PositionJerkState1D

/-- A piece of motion from `(v, x)` to `(w, y)` that stays within the velocity and acceleration ranges. -/
abbrev Piece (L : Bounds) (v x w y T : ℝ) (a : ℝ → ℝ) : Prop :=
  Motion L (∫ t in (0)..T, vel v a t) v x w y T a

/-- The bound of the spec on the time of a stop from a state within the limits. -/
noncomputable def stopBound (L : Limits) : ℝ :=
  max (L.vMax / -L.aMin + -L.aMin / L.j) (-L.vMin / L.aMax + L.aMax / L.j) +
    max L.aMax (-L.aMin) / L.j

/-- The same with limits per direction, and how long it takes at most. -/
theorem exists_stop {L : Limits} {v0 a0 : ℝ} (h : Within L v0 a0) :
    ∃ T a, Piece L.toBounds v0 a0 0 0 T a ∧ T ≤ stopBound L := sorry

end Trajectories.Recovery

/-! ## `spec/recovery-1dof.md`: back from a state outside the limits -/

namespace Trajectories.Recovery

open PositionJerkState1D

/-- A recovery of duration `T` from `(v0, a0)`: conditions 1 to 4 of the spec. -/
structure Recovers (L : Limits) (v0 a0 T : ℝ) (a : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : a 0 = a0
  jerk : Jerk L.j T a
  acc_bound : ∀ t ∈ Icc 0 T, a t ∈ Icc (min L.aMin (a0 + L.j * t)) (max L.aMax (a0 - L.j * t))
  vel_bound : ∀ t ∈ Icc 0 T, vel v0 a t ∈
    Icc (min L.vMin (v0 - max (-a0) 0 ^ 2 / (2 * L.j))) (max L.vMax (v0 + max a0 0 ^ 2 / (2 * L.j)))
  ends : Within L (vel v0 a T) (a T)

/-- The durations of recoveries from `(v0, a0)`. -/
def recoveryTimes (L : Limits) (v0 a0 : ℝ) : Set ℝ := {T | ∃ a, Recovers L v0 a0 T a}

/-- The time, after the acceleration has passed zero, in which `fall` sheds the speed `Δ`: a square root if
`aMin` is not reached, else a hold at `aMin`. -/
noncomputable def shedTime (L : Limits) (Δ : ℝ) : ℝ :=
  if 2 * L.j * Δ ≤ L.aMin ^ 2 then Real.sqrt (2 * Δ / L.j) else Δ / -L.aMin + -L.aMin / (2 * L.j)

/-- The duration of the fastest recovery when the velocity or the settled speed is above `vMax` and the
acceleration is not below `aMin`: the falling line passes acceleration zero at `a0 / j` (before the start when
`a0 < 0`), and from there `shedTime` sheds the excess of the speed at that passage. -/
noncomputable def recoveryAbove (L : Limits) (v0 a0 : ℝ) : ℝ :=
  a0 / L.j + shedTime L (v0 + a0 ^ 2 / (2 * L.j) - L.vMax)

/-- The duration of the fastest recovery when the acceleration is at or below `aMin` and the velocity is still
above `vMax` when the acceleration has risen to `aMin`: the rise, then a hold at `aMin`. -/
noncomputable def recoverySteep (L : Limits) (v0 a0 : ℝ) : ℝ :=
  (L.aMin - a0) / L.j + (v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) - L.vMax) / -L.aMin

/-- The velocity range is at least the speed change of a ramp from the larger acceleration limit to zero. -/
def Wide (L : Limits) : Prop := L.vMin ≤ L.vMax - max L.aMax (-L.aMin) ^ 2 / (2 * L.j)

/-- The duration of the fastest recovery, by cases on the state: first on the acceleration (below `aMin`, above
`aMax`, or inside), then on the velocity that the profile reaches. -/
noncomputable def recoveryTime (L : Limits) (v0 a0 : ℝ) : ℝ :=
  if a0 < L.aMin then
    if L.vMax ≤ v0 + (L.aMin ^ 2 - a0 ^ 2) / (2 * L.j) then recoverySteep L v0 a0
    else if L.vMin ≤ settled L v0 a0 then (L.aMin - a0) / L.j
    else recoveryAbove L.mirror (-v0) (-a0)
  else if L.aMax < a0 then
    if v0 + (a0 ^ 2 - L.aMax ^ 2) / (2 * L.j) ≤ L.vMin then recoverySteep L.mirror (-v0) (-a0)
    else if settled L v0 a0 ≤ L.vMax then (a0 - L.aMax) / L.j
    else recoveryAbove L v0 a0
  else if L.vMax < max v0 (settled L v0 a0) then recoveryAbove L v0 a0
  else if min v0 (settled L v0 a0) < L.vMin then recoveryAbove L.mirror (-v0) (-a0)
  else 0

/-- With a wide speed range, `recoveryTime` is the least time. -/
theorem recoveryTime_isLeast {L : Limits} (w : Wide L) (v0 a0 : ℝ) :
    IsLeast (recoveryTimes L v0 a0) (recoveryTime L v0 a0) := sorry

/-- There is a way back from every state. -/
theorem exists_recovery (L : Limits) (v0 a0 : ℝ) : ∃ T a, Recovers L v0 a0 T a ∧ vel v0 a T = 0 ∧ a T = 0 := sorry

/-- There is a fastest one, for every speed range. -/
theorem recovery_isLeast (L : Limits) (v0 a0 : ℝ) : ∃ Tr, IsLeast (recoveryTimes L v0 a0) Tr := sorry

/-- The total durations: a recovery of duration `Tr`, then a motion within the limits from where it ended. -/
def totalTimes (L : Limits) (D v0 a0 vf af Tr : ℝ) : Set ℝ :=
  {T | ∃ a b, Recovers L v0 a0 Tr a ∧
    Motion L.toBounds (D - ∫ t in (0)..Tr, vel v0 a t) (vel v0 a Tr) (a Tr) vf af (T - Tr) b}

/-- After a fastest way back there is a least total time, also from `tMin` on and in whole cycles of `δ`. -/
theorem recovery_then_motion {L : Limits} {vf af δ : ℝ} (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hs : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D v0 a0 tMin : ℝ) (hδ : 0 < δ) :
    ∃ Tr, IsLeast (recoveryTimes L v0 a0) Tr ∧ (∃ T, IsLeast (totalTimes L D v0 a0 vf af Tr) T) ∧
      (∃ T, IsLeast (totalTimes L D v0 a0 vf af Tr ∩ Ici tMin) T) ∧
      ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ totalTimes L D v0 a0 vf af Tr ∧ tMin ≤ (k : ℝ) * δ} k := sorry

/-- After any way back every long enough total time is possible. -/
theorem total_eventuallyAll {L : Limits} {v0 a0 vf af Tr : ℝ} (h : Tr ∈ recoveryTimes L v0 a0)
    (haf : af ∈ Icc L.aMin L.aMax) (hvf : vf ∈ Icc L.vMin L.vMax)
    (hs : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax) (D : ℝ) :
    Durations.EventuallyAll (totalTimes L D v0 a0 vf af Tr) := sorry

end Trajectories.Recovery

/-! ## `spec/blend.md`: a corner at speed, without a jerk limit -/

namespace Trajectories.Blend

/-- The displacement from the start to the end of the corner with legs `L1` and `L2`. -/
def Corner2 (L1 L2 θ T : ℝ) (u φ : ℝ → ℝ) : Prop :=
  (∫ t in (0)..T, u t * Real.cos (φ t)) = (L1 + L2) * Real.cos (θ / 2) ∧
    (∫ t in (0)..T, u t * Real.sin (φ t)) = (L2 - L1) * Real.sin (θ / 2)

/-- The tangent between the turning circles has direction `ψ` and length `ℓ`. -/
def Tangent (L1 L2 θ ρ ψ ℓ : ℝ) : Prop :=
  0 ≤ ℓ ∧
    (L1 + L2) * Real.cos (θ / 2) - 2 * ρ * Real.sin (θ / 2) = ℓ * Real.cos ψ ∧
    (L2 - L1) * Real.sin (θ / 2) = ℓ * Real.sin ψ

def TurnRate (ω T : ℝ) (φ' : ℝ → ℝ) : Prop := ∀ t ∈ Ioo 0 T, |φ' t| ≤ ω

end Trajectories.Blend

/-! ### The corner with an acceleration limit, and a circle around it that the motion may use -/

namespace Trajectories.BlendZone

/-- Speed and heading on the motion interval, with right derivatives and
a bound on the magnitude of the acceleration. -/
def AccMotion (V A T : ℝ) (u φ u' φ' : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ ContinuousOn u (Icc 0 T) ∧ ContinuousOn φ (Icc 0 T) ∧
    (∀ t ∈ Ioo 0 T, HasDerivWithinAt u (u' t) (Ioi t) t) ∧
    (∀ t ∈ Ioo 0 T, HasDerivWithinAt φ (φ' t) (Ioi t) t) ∧
    IntervalIntegrable u' volume 0 T ∧ IntervalIntegrable φ' volume 0 T ∧
    (∀ t ∈ Icc 0 T, 0 ≤ u t ∧ u t ≤ V) ∧
    (∀ t ∈ Ioo 0 T, u' t ^ 2 + (u t * φ' t) ^ 2 ≤ A ^ 2) ∧
    u 0 = V ∧ u T = V

/-- The motion follows the incoming leg, travels within the disk, and follows
the outgoing leg. Coordinates are relative to the corner and its bisector. -/
def Zone (θ r L1 L2 T : ℝ) (u φ : ℝ → ℝ) : Prop :=
  ∃ t1 t2, 0 ≤ t1 ∧ t1 ≤ t2 ∧ t2 ≤ T ∧
    (∀ t ∈ Icc 0 t1, φ t = -(θ / 2)) ∧ (∫ t in (0)..t1, u t) = L1 - r ∧
    (∃ m : ℤ, ∀ t ∈ Icc t2 T, φ t = θ / 2 + 2 * π * m) ∧ (∫ t in t2..T, u t) = L2 - r ∧
    (∫ t in t1..t2, u t * Real.cos (φ t)) = 2 * r * Real.cos (θ / 2) ∧
    (∫ t in t1..t2, u t * Real.sin (φ t)) = 0 ∧
    ∀ t ∈ Icc t1 t2,
      (-(r * Real.cos (θ / 2)) + ∫ τ in t1..t, u τ * Real.cos (φ τ)) ^ 2 +
        (r * Real.sin (θ / 2) + ∫ τ in t1..t, u τ * Real.sin (φ τ)) ^ 2 ≤ r ^ 2

noncomputable def zoneTime (V A θ r L1 L2 : ℝ) : ℝ :=
  (L1 + L2 - 2 * r + 2 * r * Real.cos (θ / 2)) / V + V / A * (θ - 2 * Real.sin (θ / 2))

/-- The tangent blend at the larger of the two limiting radii attains the
least time for an asymmetric corner under both motion limits. -/
theorem turnAccel_isLeast2 {V A θ ω L1 L2 ψ ℓ : ℝ}
    (_hθ : 0 < θ) (_hθπ : θ < π) (hV : 0 < V) (hA : 0 < A) (hω : 0 < ω)
    (htan : Blend.Tangent L1 L2 θ (max (V / ω) (V ^ 2 / A)) ψ ℓ)
    (hψ : |ψ| ≤ θ / 2)
    (hrange : (V ^ 2 / A ≤ V / ω ∧ |ψ| ≤ π / 2 - θ / 2) ∨
      (θ / 2 - ψ ∈ Icc 0 (π / 2) ∧ θ / 2 + ψ ∈ Icc 0 (π / 2) ∧
        1 / 2 ≤ Real.cos (θ / 2 - ψ) ∧ 1 / 2 ≤ Real.cos (θ / 2 + ψ))) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Blend.TurnRate ω T φ' ∧
      φ 0 = -(θ / 2) ∧ (∃ m : ℤ, φ T = θ / 2 + 2 * π * m) ∧ Blend.Corner2 L1 L2 θ T u φ}
      ((max (V / ω) (V ^ 2 / A) * θ + ℓ) / V) := sorry

/-- When the turn has room, the full-speed blend is the fastest exactly up to a
turn of 120°. -/
theorem zone_isLeast_iff_le_two_pi_div_three {V A θ r L1 L2 : ℝ}
    (hθ : 0 < θ) (hθπ : θ < π) (hV : 0 < V) (hA : 0 < A)
    (hroom : (V ^ 2 / A) * (θ / 2) ≤ r * min (Real.cos (θ / 2)) (Real.sin (θ / 2)))
    (hL1 : r ≤ L1) (hL2 : r ≤ L2) :
    IsLeast {T | ∃ u φ u' φ', AccMotion V A T u φ u' φ' ∧ Zone θ r L1 L2 T u φ}
      (zoneTime V A θ r L1 L2) ↔ θ ≤ 2 * π / 3 := sorry

end Trajectories.BlendZone
