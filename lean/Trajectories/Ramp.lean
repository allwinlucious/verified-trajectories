/-
The ramp problem, with limits that differ by direction: a quantity `x` on `[0, T]` goes from `b` to `c`, stays in
`[lo, hi]`, falls at most at the rate `down`, rises at most at the rate `up`, and has the integral `D`.

It is velocity control with a jerk limit (`x` is the acceleration, `D` the change of velocity,
`VelocityState1D`), and position control without a jerk limit (`x` is the velocity, `D` the distance,
`PositionState1D`).

- `exists_moves_iff`: the values of `D` that are possible in the time `T`.
- `exists_moves_iff_gaps`: the durations that are possible for `D`: all from `tMin` on but at most one open gap for
  each direction. `gap_signs` says where a gap can lie.
- `fastest_isLeast`: the least duration is `tStar`, an explicit formula, and a motion attains it.
- `model` and `model_possible`: the least duration and the possible values of `D` in any complete ordered field,
  without an integral, a square root or a division, for the translation to AnTT.

Everything is proved for the upper side. The lower side is its mirror, `x ↦ -x`.
-/
import Trajectories.PositionJerk1D

namespace Trajectories.Ramp

open MeasureTheory intervalIntegral Set
open PositionJerk1D (Primitive PrimitiveIn primitive_integral continuousOn_of_jerk lip_abs)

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

/-- The same limits in both directions. -/
def Limits.symmetric (V A : ℝ) (hV : 0 < V) (hA : 0 < A) : Limits :=
  ⟨-V, V, A, A, neg_lt_zero.2 hV, hV, hA, hA⟩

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

/-- The integral of a rise from `b` to `p`, a hold at `p` and a fall to `c` that last `T` together. -/
noncomputable def area (L : Limits) (b c T p : ℝ) : ℝ :=
  p * T - (p - b) ^ 2 / (2 * L.up) - (p - c) ^ 2 / (2 * L.down)

/-- The value at which a rise from `b` and a fall to `c` that last `T` together meet. -/
noncomputable def peak (L : Limits) (b c T : ℝ) : ℝ :=
  (L.down * b + L.up * c + L.up * L.down * T) / (L.up + L.down)

/-- The greatest integral in the time `T`. -/
noncomputable def most (L : Limits) (b c T : ℝ) : ℝ := area L b c T (min L.hi (peak L b c T))

/-- The least integral in the time `T`. -/
noncomputable def least (L : Limits) (b c T : ℝ) : ℝ := -most L.mirror (-b) (-c) T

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

/-- The greatest value that a motion can have at the time `s`. -/
noncomputable def upper (L : Limits) (b c T s : ℝ) : ℝ :=
  min L.hi (min (b + L.up * s) (c + L.down * (T - s)))

/-- The least value that a motion can have at the time `s`. -/
noncomputable def lower (L : Limits) (b c T s : ℝ) : ℝ :=
  max L.lo (max (b - L.down * s) (c - L.up * (T - s)))

variable {L : Limits} {D b c T p h : ℝ} {x : ℝ → ℝ}

/-! ### The mirror -/

theorem Limits.mirror_mirror (L : Limits) : L.mirror.mirror = L := by
  cases L
  simp [Limits.mirror]

theorem Moves.mirror (m : Moves L D b c T x) : Moves L.mirror (-D) (-b) (-c) T fun s => -x s where
  time_nonneg := m.time_nonneg
  start := congrArg Neg.neg m.start
  finish := congrArg Neg.neg m.finish
  bound s hs := ⟨neg_le_neg (m.bound s hs).2, neg_le_neg (m.bound s hs).1⟩
  rate r s h0 h hT := by
    obtain ⟨l, u⟩ := m.rate r s h0 h hT
    show -(L.up * (s - r)) ≤ -x s - -x r ∧ -x s - -x r ≤ L.down * (s - r)
    constructor <;> linarith
  total := by rw [intervalIntegral.integral_neg, m.total]

theorem durations_mirror (L : Limits) (D b c : ℝ) :
    durations L.mirror (-D) (-b) (-c) = durations L D b c := by
  ext T
  refine ⟨fun ⟨x, m⟩ => ⟨fun s => -x s, ?_⟩, fun ⟨x, m⟩ => ⟨_, m.mirror⟩⟩
  simpa only [Limits.mirror_mirror, neg_neg] using m.mirror

theorem tMin_mirror (L : Limits) (b c : ℝ) : tMin L.mirror (-b) (-c) = tMin L b c := by
  unfold tMin Limits.mirror
  rw [max_comm]
  congr 2 <;> ring

theorem direct_mirror (L : Limits) (b c : ℝ) : direct L.mirror (-b) (-c) = -direct L b c := by
  unfold direct
  rw [tMin_mirror]
  ring

theorem lower_eq (L : Limits) (b c T s : ℝ) :
    lower L b c T s = -upper L.mirror (-b) (-c) T s := by
  simp only [lower, upper, Limits.mirror, ← max_neg_neg, neg_neg]
  congr 2 <;> ring

/-! ### Time reversal -/

/-- The limits of `x` run backwards in time. -/
def Limits.reverse (L : Limits) : Limits :=
  ⟨L.lo, L.hi, L.up, L.down, L.lo_neg, L.hi_pos, L.up_pos, L.down_pos⟩

theorem Moves.reverse (m : Moves L D b c T x) : Moves L.reverse D c b T fun s => x (T - s) where
  time_nonneg := m.time_nonneg
  start := by rw [sub_zero, m.finish]
  finish := by rw [sub_self, m.start]
  bound s hs := m.bound (T - s) ⟨sub_nonneg.2 hs.2, sub_le_self _ hs.1⟩
  rate r s h0 h hT := by
    obtain ⟨l, u⟩ := m.rate (T - s) (T - r) (sub_nonneg.2 hT) (sub_le_sub_left h T) (sub_le_self _ h0)
    rw [sub_sub_sub_cancel_left] at l u
    show -(L.up * (s - r)) ≤ x (T - s) - x (T - r) ∧ x (T - s) - x (T - r) ≤ L.down * (s - r)
    constructor <;> linarith
  total := by rw [integral_comp_sub_left x T, sub_self, sub_zero, m.total]

/-- **Time reversal:** from `c` to `b` with the two rates exchanged, the same durations are possible. -/
theorem durations_reverse (L : Limits) (D b c : ℝ) : durations L.reverse D c b = durations L D b c :=
  Set.ext fun _ => ⟨fun ⟨_, m⟩ => ⟨_, m.reverse⟩, fun ⟨_, m⟩ => ⟨_, m.reverse⟩⟩

theorem tStar_reverse (L : Limits) (D b c : ℝ) : tStar L.reverse D c b = tStar L D b c := by
  have t : tMin L.reverse c b = tMin L b c := max_comm _ _
  have d : direct L.reverse c b = direct L b c := by rw [direct, t, add_comm, direct]
  have r (L : Limits) (D b c : ℝ) : reach L.reverse D c b = reach L D b c := by
    have q : level L.reverse D c b = level L D b c := by
      simp only [level, Limits.reverse]
      congr 1 <;> ring
    simp only [reach, q]
    simp only [Limits.reverse]
    ring
  rw [tStar, t, d, r, show L.reverse.mirror = L.mirror.reverse from rfl, r, tStar]

/-! ### A rise, a hold and a fall -/

theorem tMin_le_iff : tMin L b c ≤ T ↔ c - b ≤ L.up * T ∧ b - c ≤ L.down * T := by
  rw [tMin, max_le_iff, div_le_iff₀ L.up_pos, div_le_iff₀ L.down_pos, mul_comm T, mul_comm T]

/-- The direct ramp as a rise to `max b c` and a fall from there, one of which is empty. -/
private lemma tMin_eq (L : Limits) (b c : ℝ) :
    tMin L b c = (max b c - b) / L.up + (max b c - c) / L.down := by
  have hu := L.up_pos
  have hd := L.down_pos
  unfold tMin
  rcases le_total b c with h | h
  · rw [max_eq_right h, sub_self, zero_div, add_zero, max_eq_left]
    exact (div_nonpos_of_nonpos_of_nonneg (by linarith) hd.le).trans (div_nonneg (by linarith) hu.le)
  · rw [max_eq_left h, sub_self, zero_div, zero_add, max_eq_right]
    exact (div_nonpos_of_nonpos_of_nonneg (by linarith) hu.le).trans (div_nonneg (by linarith) hd.le)

/-- A rise from `b` to `p`, a hold for `h` and a fall to `c`, lasting `T`. It holds only at `hi`. -/
private structure Shape (L : Limits) (b c T p h : ℝ) : Prop where
  b_le : b ≤ p
  c_le : c ≤ p
  p_le : p ≤ L.hi
  hold : 0 ≤ h
  full : h = 0 ∨ p = L.hi
  time : T = (p - b) / L.up + h + (p - c) / L.down

private lemma Shape.tMin_le (S : Shape L b c T p h) : tMin L b c ≤ T := by
  have hm : max b c ≤ p := max_le S.b_le S.c_le
  have h1 := div_le_div_of_nonneg_right (sub_le_sub_right hm b) L.up_pos.le
  have h2 := div_le_div_of_nonneg_right (sub_le_sub_right hm c) L.down_pos.le
  rw [tMin_eq, S.time]
  linarith [S.hold]

/-- Every duration from `tMin` on has a shape, with the peak of `most`. -/
private lemma exists_shape (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hT : tMin L b c ≤ T) :
    ∃ h, Shape L b c T (min L.hi (peak L b c T)) h := by
  have hu := L.up_pos
  have hd := L.down_pos
  obtain ⟨h1, h2⟩ := tMin_le_iff.1 hT
  have eb : peak L b c T - b = L.up * (c - b + L.down * T) / (L.up + L.down) := by
    unfold peak; field_simp; ring
  have ec : peak L b c T - c = L.down * (b - c + L.up * T) / (L.up + L.down) := by
    unfold peak; field_simp; ring
  have et : (peak L b c T - b) / L.up + (peak L b c T - c) / L.down = T := by
    rw [eb, ec]; field_simp; ring
  have b0 : b ≤ peak L b c T := by
    rw [← sub_nonneg, eb]; exact div_nonneg (mul_nonneg hu.le (by linarith)) (by positivity)
  have c0 : c ≤ peak L b c T := by
    rw [← sub_nonneg, ec]; exact div_nonneg (mul_nonneg hd.le (by linarith)) (by positivity)
  set z := peak L b c T
  refine ⟨T - (min L.hi z - b) / L.up - (min L.hi z - c) / L.down, le_min hb b0, le_min hc c0,
    min_le_left _ _, ?_, ?_, by ring⟩
  · have k1 := div_le_div_of_nonneg_right (sub_le_sub_right (min_le_right L.hi z) b) hu.le
    have k2 := div_le_div_of_nonneg_right (sub_le_sub_right (min_le_right L.hi z) c) hd.le
    linarith
  · rcases le_total L.hi z with k | k
    · exact .inr (min_eq_left k)
    · left; rw [min_eq_right k]; linarith

/-- `most` is a maximum: no other peak covers more in the time `T`. -/
private lemma area_le_most (hp : p ≤ L.hi) : area L b c T p ≤ most L b c T := by
  have hu := L.up_pos
  have hd := L.down_pos
  have top (q : ℝ) : area L b c T q = area L b c T (peak L b c T) -
      (1 / L.up + 1 / L.down) / 2 * (q - peak L b c T) ^ 2 := by
    unfold area peak; field_simp; ring
  unfold most
  rw [top p, top (min L.hi _)]
  refine sub_le_sub_left (mul_le_mul_of_nonneg_left ?_ (by positivity)) _
  rcases le_total L.hi (peak L b c T) with k | k
  · rw [min_eq_left k]; nlinarith
  · rw [min_eq_right k, sub_self]; nlinarith [sq_nonneg (p - peak L b c T)]

/-- `D ≤ most T` without the formula of the peak. -/
theorem le_most_iff_exists : D ≤ most L b c T ↔ ∃ p ≤ L.hi, D ≤ area L b c T p :=
  ⟨fun h => ⟨_, min_le_left _ _, h⟩, fun ⟨_, hp, h⟩ => h.trans (area_le_most hp)⟩

/-! ### The envelopes -/

theorem continuous_upper : Continuous (upper L b c T) := by
  unfold upper; fun_prop

private lemma upper_le (s : ℝ) : upper L b c T s ≤ L.hi ∧ upper L b c T s ≤ b + L.up * s ∧
    upper L b c T s ≤ c + L.down * (T - s) :=
  ⟨min_le_left _ _, (min_le_right _ _).trans (min_le_left _ _),
    (min_le_right _ _).trans (min_le_right _ _)⟩

private lemma integral_linear (e k r s : ℝ) :
    ∫ y in r..s, (e + k * y) = e * (s - r) + k * ((s ^ 2 - r ^ 2) / 2) := by
  rw [integral_add intervalIntegrable_const
      ((by fun_prop : Continuous fun y : ℝ => k * y).intervalIntegrable _ _),
    intervalIntegral.integral_const, smul_eq_mul, intervalIntegral.integral_const_mul, integral_id]
  ring

/-- One computation for the triangle and the trapezoid. -/
private lemma Shape.integral (S : Shape L b c T p h) :
    ∫ s in (0)..T, upper L b c T s = area L b c T p := by
  have hu := L.up_pos
  have hd := L.down_pos
  have hh := S.hold
  have hp := S.p_le
  set t := (p - b) / L.up with ht
  set f := (p - c) / L.down with hf
  have et : L.up * t = p - b := mul_div_cancel₀ _ hu.ne'
  have ef : L.down * f = p - c := mul_div_cancel₀ _ hd.ne'
  have t0 : 0 ≤ t := div_nonneg (sub_nonneg.2 S.b_le) hu.le
  have f0 : 0 ≤ f := div_nonneg (sub_nonneg.2 S.c_le) hd.le
  have hT : T = t + h + f := S.time
  have rise : ∫ s in (0)..t, upper L b c T s = ∫ s in (0)..t, (b + L.up * s) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le t0] at hs
    have k1 := mul_le_mul_of_nonneg_left hs.2 hu.le
    have k2 := mul_le_mul_of_nonneg_left (show f ≤ T - s by linarith [hs.2]) hd.le
    simp only [upper]
    rw [min_eq_left (by linarith : b + L.up * s ≤ c + L.down * (T - s)), min_eq_right (by linarith)]
  have stay : ∫ s in t..(t + h), upper L b c T s = ∫ _ in t..(t + h), p := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le (by linarith)] at hs
    have k1 := mul_le_mul_of_nonneg_left hs.1 hu.le
    have k2 := mul_le_mul_of_nonneg_left (show f ≤ T - s by linarith [hs.2]) hd.le
    refine le_antisymm ?_ (le_min hp (le_min (by linarith) (by linarith)))
    rcases S.full with e | e
    · have : s = t := le_antisymm (by linarith [hs.2]) hs.1
      have := (upper_le (L := L) (b := b) (c := c) (T := T) s).2.1
      subst s; linarith
    · exact (upper_le s).1.trans e.ge
  have fall : ∫ s in (t + h)..T, upper L b c T s =
      ∫ s in (t + h)..T, (c + L.down * T + -L.down * s) := by
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le (by linarith)] at hs
    have k1 := mul_le_mul_of_nonneg_left (show t ≤ s by linarith [hs.1]) hu.le
    have k2 := mul_le_mul_of_nonneg_left (show T - s ≤ f by linarith [hs.1]) hd.le
    simp only [upper]
    rw [min_eq_right (by linarith : c + L.down * (T - s) ≤ b + L.up * s), min_eq_right (by linarith)]
    ring
  have i := fun r s => (continuous_upper (L := L) (b := b) (c := c) (T := T)).intervalIntegrable
    (μ := volume) r s
  rw [← integral_add_adjacent_intervals (i 0 t) (i t T),
    ← integral_add_adjacent_intervals (i t (t + h)) (i (t + h) T), rise, stay, fall, integral_linear,
    integral_linear, intervalIntegral.integral_const, smul_eq_mul, hT, area, ht, hf]
  field_simp
  ring

/-- The upper envelope is a motion. -/
private lemma Shape.moves (S : Shape L b c T p h) (hb : L.lo ≤ b) (hc : L.lo ≤ c) :
    Moves L (area L b c T p) b c T (upper L b c T) := by
  have hu := L.up_pos
  have hd := L.down_pos
  obtain ⟨h1, h2⟩ := tMin_le_iff.1 S.tMin_le
  have b1 := S.b_le.trans S.p_le
  have c1 := S.c_le.trans S.p_le
  have hT : 0 ≤ T := by
    by_contra n
    have := mul_pos hu (not_le.1 n |> neg_pos.2)
    have := mul_pos hd (not_le.1 n |> neg_pos.2)
    linarith
  refine ⟨hT, ?_, ?_, fun s hs => ⟨le_min (hb.trans b1) (le_min ?_ ?_), (upper_le s).1⟩,
    fun r s _ hrs _ => ?_, S.integral⟩
  · simp only [upper, mul_zero, add_zero, sub_zero]
    rw [min_eq_left (by linarith : b ≤ c + L.down * T), min_eq_right b1]
  · simp only [upper, sub_self, mul_zero, add_zero]
    rw [min_eq_right (by linarith : c ≤ b + L.up * T), min_eq_right c1]
  · linarith [mul_nonneg hu.le hs.1]
  · linarith [mul_nonneg hd.le (sub_nonneg.2 hs.2)]
  · have k1 := mul_nonneg hu.le (sub_nonneg.2 hrs)
    have k2 := mul_nonneg hd.le (sub_nonneg.2 hrs)
    obtain ⟨r1, r2, r3⟩ := upper_le (L := L) (b := b) (c := c) (T := T) r
    obtain ⟨s1, s2, s3⟩ := upper_le (L := L) (b := b) (c := c) (T := T) s
    have down : upper L b c T r - L.down * (s - r) ≤ upper L b c T s :=
      le_min (by linarith) (le_min (by linarith) (by linarith))
    have up : upper L b c T s - L.up * (s - r) ≤ upper L b c T r :=
      le_min (by linarith) (le_min (by linarith) (by linarith))
    constructor <;> linarith

/-- The integral of the upper envelope. -/
theorem integral_upper (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hT : tMin L b c ≤ T) :
    ∫ s in (0)..T, upper L b c T s = most L b c T :=
  let ⟨_, S⟩ := exists_shape hb hc hT
  S.integral

/-- The integral of the lower envelope. -/
theorem integral_lower (hb : L.lo ≤ b) (hc : L.lo ≤ c) (hT : tMin L b c ≤ T) :
    ∫ s in (0)..T, lower L b c T s = least L b c T := by
  simp_rw [lower_eq, intervalIntegral.integral_neg]
  rw [integral_upper (neg_le_neg hb) (neg_le_neg hc) (by rwa [tMin_mirror]), least]

/-! ### The integrals that are possible in a given time -/

theorem Moves.continuousOn (m : Moves L D b c T x) : ContinuousOn x (Icc 0 T) := by
  have hu := L.up_pos
  have hd := L.down_pos
  refine continuousOn_of_jerk (add_pos hu hd).le (lip_abs fun r s h0 hrs hT => ?_)
  obtain ⟨l, u⟩ := m.rate r s h0 hrs hT
  have := mul_nonneg hu.le (sub_nonneg.2 hrs)
  have := mul_nonneg hd.le (sub_nonneg.2 hrs)
  constructor <;> linarith

private lemma Moves.integrable (m : Moves L D b c T x) : IntervalIntegrable x volume 0 T :=
  (uIcc_of_le m.time_nonneg ▸ m.continuousOn).intervalIntegrable

theorem Moves.tMin_le (m : Moves L D b c T x) : tMin L b c ≤ T := by
  obtain ⟨l, u⟩ := m.rate 0 T le_rfl m.time_nonneg le_rfl
  rw [m.start, m.finish, sub_zero] at l u
  exact tMin_le_iff.2 ⟨u, by linarith⟩

private lemma Moves.le_upper (m : Moves L D b c T x) {s : ℝ} (hs : s ∈ Icc 0 T) :
    x s ≤ upper L b c T s := by
  have k1 := (m.rate 0 s le_rfl hs.1 hs.2).2
  have k2 := (m.rate s T hs.1 hs.2 le_rfl).1
  rw [m.start] at k1
  rw [m.finish] at k2
  exact le_min (m.bound s hs).2 (le_min (by linarith) (by linarith))

private lemma Moves.ends (m : Moves L D b c T x) : b ∈ Icc L.lo L.hi ∧ c ∈ Icc L.lo L.hi :=
  ⟨m.start ▸ m.bound 0 ⟨le_rfl, m.time_nonneg⟩, m.finish ▸ m.bound T ⟨m.time_nonneg, le_rfl⟩⟩

theorem Moves.le_most (m : Moves L D b c T x) : D ≤ most L b c T := by
  rw [← m.total, ← integral_upper m.ends.1.2 m.ends.2.2 m.tMin_le]
  exact integral_mono_on m.time_nonneg m.integrable (continuous_upper.intervalIntegrable 0 T)
    fun s hs => m.le_upper hs

theorem Moves.least_le (m : Moves L D b c T x) : least L b c T ≤ D :=
  neg_le.1 m.mirror.le_most

/-- The limits are convex: a mean of two motions is a motion. -/
private lemma Moves.mix {D' u v : ℝ} {y : ℝ → ℝ} (m : Moves L D b c T x) (n : Moves L D' b c T y)
    (hu : 0 ≤ u) (hv : 0 ≤ v) (e : u + v = 1) :
    Moves L (u * D + v * D') b c T fun s => u * x s + v * y s where
  time_nonneg := m.time_nonneg
  start := by rw [m.start, n.start, ← add_mul, e, one_mul]
  finish := by rw [m.finish, n.finish, ← add_mul, e, one_mul]
  bound s hs := convex_Icc _ _ (m.bound s hs) (n.bound s hs) hu hv e
  rate r s h0 h hT := by
    have := convex_Icc _ _ (m.rate r s h0 h hT) (n.rate r s h0 h hT) hu hv e
    simp only [smul_eq_mul] at this
    rwa [show u * x s + v * y s - (u * x r + v * y r) = u * (x s - x r) + v * (y s - y r) by ring]
  total := by
    rw [integral_add (m.integrable.const_mul u) (n.integrable.const_mul v),
      intervalIntegral.integral_const_mul, intervalIntegral.integral_const_mul, m.total, n.total]

/-- **The end values that are possible in a given time:** a motion of duration `T` exists exactly when `T` is long
enough for the direct ramp and `D` lies between the least and the greatest integral, which are both attained. -/
theorem exists_moves_iff (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    (∃ x, Moves L D b c T x) ↔ tMin L b c ≤ T ∧ least L b c T ≤ D ∧ D ≤ most L b c T := by
  refine ⟨fun ⟨_, m⟩ => ⟨m.tMin_le, m.least_le, m.le_most⟩, fun ⟨hT, hl, hu⟩ => ?_⟩
  obtain ⟨_, S⟩ := exists_shape hb.2 hc.2 hT
  obtain ⟨_, S'⟩ := exists_shape (L := L.mirror) (T := T) (neg_le_neg hb.1) (neg_le_neg hc.1)
    (by rwa [tMin_mirror])
  have low := (S'.moves (neg_le_neg hb.2) (neg_le_neg hc.2)).mirror
  rw [Limits.mirror_mirror, neg_neg, neg_neg] at low
  obtain ⟨u, v, hu0, hv0, e, rfl⟩ : D ∈ segment ℝ (least L b c T) (most L b c T) := by
    rw [segment_eq_Icc (hl.trans hu)]; exact ⟨hl, hu⟩
  exact ⟨_, low.mix (S.moves hb.1 hc.1) hu0 hv0 e⟩

/-! ### The durations that are possible for a given integral -/

/-- Half of the time that a rise and a fall by one take. -/
private noncomputable def weight (L : Limits) : ℝ := (1 / L.up + 1 / L.down) / 2

private lemma weight_pos (L : Limits) : 0 < weight L := by
  have := L.up_pos
  have := L.down_pos
  unfold weight; positivity

/-- The time of a peak `p` at which `area = D`. -/
private noncomputable def timeOf (L : Limits) (D b c p : ℝ) : ℝ :=
  (D + (p - b) ^ 2 / (2 * L.up) + (p - c) ^ 2 / (2 * L.down)) / p

private lemma le_area_iff (hp : 0 < p) : D ≤ area L b c T p ↔ timeOf L D b c p ≤ T := by
  unfold area timeOf
  rw [div_le_iff₀ hp]
  constructor <;> intro <;> linarith

/-- What a shape covers beyond `D`, by its peak and its hold. -/
private lemma Shape.area_sub (S : Shape L b c T p h) :
    area L b c T p - D = weight L * (p ^ 2 - level L D b c) + p * h := by
  have hu := L.up_pos
  have hd := L.down_pos
  rw [area, S.time, weight, level]
  field_simp
  ring

private lemma Shape.time_eq (S : Shape L b c T p h) :
    T = 2 * weight L * p - b / L.up - c / L.down + h := by
  rw [S.time, weight]; ring

private lemma leave_eq (L : Limits) (D b c : ℝ) :
    leave L D b c = 2 * weight L * -√(level L D b c) - b / L.up - c / L.down := by
  rw [leave, weight]; ring

private lemma timeOf_eq (hp : 0 < p) : timeOf L D b c p =
    weight L * (level L D b c + p ^ 2) / p - b / L.up - c / L.down := by
  have hu := L.up_pos
  have hd := L.down_pos
  unfold timeOf weight level
  field_simp
  ring

private lemma tMin_weight (L : Limits) (b c : ℝ) :
    tMin L b c = 2 * weight L * max b c - b / L.up - c / L.down := by
  rw [tMin_eq, weight]; ring

/-- The shape of `most`, and what it covers beyond `D`. -/
private lemma exists_most (D : ℝ) (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hT : tMin L b c ≤ T) :
    ∃ p h, Shape L b c T p h ∧ most L b c T = area L b c T p ∧
      most L b c T - D = weight L * (p ^ 2 - level L D b c) + p * h :=
  let ⟨h, S⟩ := exists_shape hb hc hT
  ⟨_, h, S, rfl, S.area_sub⟩

/-- Among all peaks up to `hi`, the one of `reach` takes the least time. -/
private lemma reach_le_timeOf (hq : 0 < level L D b c) (hp : 0 < p) (hi : p ≤ L.hi) :
    reach L D b c ≤ timeOf L D b c p := by
  have r0 := Real.sqrt_pos.2 hq
  have r2 := Real.sq_sqrt hq.le
  have p0 : 0 < min L.hi √(level L D b c) := lt_min L.hi_pos r0
  show timeOf L D b c (min L.hi √(level L D b c)) ≤ _
  rw [timeOf_eq p0, timeOf_eq hp]
  refine sub_le_sub_right (sub_le_sub_right ?_ _) _
  rw [div_le_div_iff₀ p0 hp, mul_assoc, mul_assoc]
  refine mul_le_mul_of_nonneg_left ?_ (weight_pos L).le
  set r := √(level L D b c)
  rcases le_total L.hi r with k | k
  · rw [min_eq_left k, ← r2]
    nlinarith [mul_nonneg (sub_nonneg.2 hi)
      (sub_nonneg.2 (mul_le_mul (hi.trans k) k L.hi_pos.le r0.le))]
  · rw [min_eq_right k, ← r2]
    nlinarith [mul_nonneg r0.le (sq_nonneg (r - p))]

private lemma le_most_iff_notMem (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hT : tMin L b c ≤ T) :
    D ≤ most L b c T ↔ T ∉ gap L D b c := by
  have w := weight_pos L
  obtain ⟨p, h, S, cover, key⟩ := exists_most D hb hc hT
  have time := S.time_eq
  have hold := S.hold
  have ph : 0 < p ∨ h = 0 :=
    S.full.symm.imp_left fun e => by rw [e]; exact L.hi_pos
  have hi := S.p_le
  rcases le_or_gt (level L D b c) 0 with hq | hq
  · refine iff_of_true ?_ fun g => not_lt.2 hq g.1
    have : 0 ≤ p * h := by
      rcases ph with e | e
      · exact mul_nonneg e.le hold
      · rw [e, mul_zero]
    nlinarith [mul_nonneg w.le (sub_nonneg.2 (hq.trans (sq_nonneg p)))]
  have r0 := Real.sqrt_pos.2 hq
  have r2 := Real.sq_sqrt hq.le
  constructor
  · rintro hD ⟨-, g1, g2⟩
    rcases lt_or_ge 0 p with p0 | p0
    · exact not_lt.2 ((reach_le_timeOf hq p0 hi).trans ((le_area_iff p0).1 (cover ▸ hD))) g2
    have e := ph.resolve_left p0.not_gt
    rw [e, mul_zero, add_zero] at key
    have sq : √(level L D b c) ^ 2 ≤ (-p) ^ 2 := by
      have := nonneg_of_mul_nonneg_right (key ▸ sub_nonneg.2 hD) w
      rw [r2]; linarith [neg_sq p]
    have := (pow_le_pow_iff_left₀ r0.le (neg_nonneg.2 p0) two_ne_zero).1 sq
    rw [leave_eq, time, e] at g1
    nlinarith
  · intro g
    rcases le_or_gt (reach L D b c) T with k | k
    · exact ((le_area_iff (lt_min L.hi_pos r0)).2 k).trans (area_le_most (min_le_left _ _))
    have k' : T ≤ leave L D b c := not_lt.1 fun n => g ⟨hq, n, k⟩
    rw [leave_eq, time] at k'
    have hp : p ≤ -√(level L D b c) := by
      by_contra n
      nlinarith [mul_pos w (sub_pos.2 (not_le.1 n))]
    have e : h = 0 := ph.resolve_left (by linarith)
    rw [e, mul_zero, add_zero] at key
    have : 0 ≤ weight L * (p ^ 2 - level L D b c) := mul_nonneg w.le (by nlinarith)
    linarith

private lemma least_le_iff_notMem (hb : L.lo ≤ b) (hc : L.lo ≤ c) (hT : tMin L b c ≤ T) :
    least L b c T ≤ D ↔ T ∉ gap L.mirror (-D) (-b) (-c) := by
  rw [← le_most_iff_notMem (neg_le_neg hb) (neg_le_neg hc) (by rwa [tMin_mirror]), least, neg_le]

/-- **The durations that are possible for a given integral:** all from the direct ramp's on, but the open gap of
either direction. -/
theorem exists_moves_iff_gaps (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    (∃ x, Moves L D b c T x) ↔
      tMin L b c ≤ T ∧ T ∉ gap L D b c ∧ T ∉ gap L.mirror (-D) (-b) (-c) := by
  rw [exists_moves_iff hb hc]
  refine and_congr_right fun hT => ?_
  rw [le_most_iff_notMem hb.2 hc.2 hT, least_le_iff_notMem hb.1 hc.1 hT, and_comm]

/-! ### The least duration -/

/-- Beyond the direct ramp's integral the peak of `reach` is farther from zero than both ends. -/
theorem direct_lt_iff : direct L b c < D ↔ max b c ^ 2 < level L D b c := by
  have hu := L.up_pos
  have hd := L.down_pos
  have e : D - direct L b c = weight L * (level L D b c - max b c ^ 2) := by
    rw [direct, tMin_eq, weight, level]
    rcases le_total b c with h | h
    · rw [max_eq_right h]; field_simp; ring
    · rw [max_eq_left h]; field_simp; ring
  rw [← sub_pos, e, mul_pos_iff_of_pos_left (weight_pos L), sub_pos]

/-- An integral up to the direct ramp's is not too large if an end is not below zero, or for the direct ramp's
time. -/
private lemma le_most_of_le_direct (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hD : D ≤ direct L b c)
    (hT : tMin L b c ≤ T) (hm : 0 ≤ max b c ∨ T = tMin L b c) : D ≤ most L b c T := by
  have w := weight_pos L
  have hq : level L D b c ≤ max b c ^ 2 := not_lt.1 fun n => not_lt.2 hD (direct_lt_iff.2 n)
  obtain ⟨p, h, S, -, key⟩ := exists_most D hb hc hT
  have mp := max_le S.b_le S.c_le
  have hold := S.hold
  have time := S.time_eq
  rcases hm with m0 | e
  · have : 0 ≤ weight L * (p ^ 2 - level L D b c) := mul_nonneg w.le (by nlinarith)
    linarith [mul_nonneg (m0.trans mp) hold]
  · rw [tMin_weight] at e
    have k := mul_nonneg w.le (sub_nonneg.2 mp)
    have h0 : h = 0 := by linarith
    have : p = max b c := by
      have : weight L * (p - max b c) = 0 := by linarith
      exact sub_eq_zero.1 ((mul_eq_zero.1 this).resolve_left w.ne')
    rw [h0, mul_zero, add_zero, this] at key
    linarith [mul_nonneg w.le (sub_nonneg.2 hq)]

/-- `reach` is the duration of a shape that covers `D`. -/
private lemma shape_reach (hb : b ≤ L.hi) (hc : c ≤ L.hi) (hD : direct L b c < D) :
    ∃ h, Shape L b c (reach L D b c) (min L.hi √(level L D b c)) h ∧
      area L b c (reach L D b c) (min L.hi √(level L D b c)) = D := by
  have w := weight_pos L
  have hm := direct_lt_iff.1 hD
  have hq := (sq_nonneg _).trans_lt hm
  have r0 := Real.sqrt_pos.2 hq
  have r2 := Real.sq_sqrt hq.le
  have mr : max b c ≤ √(level L D b c) := Real.le_sqrt_of_sq_le hm.le
  have p0 : 0 < min L.hi √(level L D b c) := lt_min L.hi_pos r0
  have time : reach L D b c = timeOf L D b c (min L.hi √(level L D b c)) := rfl
  have cover : area L b c (reach L D b c) (min L.hi √(level L D b c)) = D := by
    rw [time, timeOf, area, mul_div_cancel₀ _ p0.ne']; ring
  rw [timeOf_eq p0] at time
  have mp : max b c ≤ min L.hi √(level L D b c) := le_min (max_le hb hc) mr
  have p2 : min L.hi √(level L D b c) ^ 2 ≤ level L D b c :=
    (pow_le_pow_left₀ p0.le (min_le_right _ _) 2).trans_eq r2
  have full : min L.hi √(level L D b c) ^ 2 = level L D b c ∨ min L.hi √(level L D b c) = L.hi := by
    rcases le_total L.hi √(level L D b c) with k | k
    · exact .inr (min_eq_left k)
    · left; rw [min_eq_right k, r2]
  refine ⟨weight L * (level L D b c - min L.hi √(level L D b c) ^ 2) / min L.hi √(level L D b c),
    ⟨(le_max_left _ _).trans mp, (le_max_right _ _).trans mp, min_le_left _ _,
      div_nonneg (mul_nonneg w.le (sub_nonneg.2 p2)) p0.le,
      full.imp_left fun e => by rw [e, sub_self, mul_zero, zero_div], ?_⟩, cover⟩
  rw [time]
  set p := min L.hi √(level L D b c)
  have hu := L.up_pos
  have hd := L.down_pos
  unfold weight
  field_simp
  ring

private lemma reach_isLeast (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi)
    (hD : direct L b c < D) : IsLeast (durations L D b c) (reach L D b c) := by
  obtain ⟨_, S, e⟩ := shape_reach hb.2 hc.2 hD
  refine ⟨⟨_, e ▸ S.moves hb.1 hc.1⟩, fun T hT => ?_⟩
  obtain ⟨h1, h2, -⟩ := (exists_moves_iff_gaps hb hc).1 hT
  have hm := direct_lt_iff.1 hD
  refine not_lt.1 fun n => h2 ⟨(sq_nonneg _).trans_lt hm, lt_of_lt_of_le ?_ h1, n⟩
  have : -√(level L D b c) < max b c := (abs_lt.1 (Real.lt_sqrt_of_sq_lt (by rwa [sq_abs]))).1
  rw [leave_eq, tMin_weight]
  linarith [mul_lt_mul_of_pos_left this (weight_pos L)]

/-- **The least duration is `tStar`, and a motion attains it.** -/
theorem fastest_isLeast (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    IsLeast (durations L D b c) (tStar L D b c) := by
  have hb' : -b ∈ Icc L.mirror.lo L.mirror.hi := ⟨neg_le_neg hb.2, neg_le_neg hb.1⟩
  have hc' : -c ∈ Icc L.mirror.lo L.mirror.hi := ⟨neg_le_neg hc.2, neg_le_neg hc.1⟩
  unfold tStar
  split_ifs with e k
  · refine ⟨(exists_moves_iff hb hc).2 ⟨le_rfl, ?_, ?_⟩, fun T ⟨_, m⟩ => m.tMin_le⟩
    · refine neg_le.1 (le_most_of_le_direct hb'.2 hc'.2 ?_ (tMin_mirror L b c).le (.inr ?_))
      · rw [direct_mirror, e]
      · rw [tMin_mirror]
    · exact le_most_of_le_direct hb.2 hc.2 e.le le_rfl (.inr rfl)
  · exact reach_isLeast hb hc k
  · rw [← durations_mirror]
    refine reach_isLeast hb' hc' ?_
    rw [direct_mirror]
    exact neg_lt_neg (lt_of_le_of_ne (not_lt.1 k) e)

theorem tStar_mirror (L : Limits) (D b c : ℝ) : tStar L.mirror (-D) (-b) (-c) = tStar L D b c := by
  unfold tStar
  rw [direct_mirror, tMin_mirror, Limits.mirror_mirror, neg_neg, neg_neg, neg_neg]
  rcases lt_trichotomy D (direct L b c) with k | k | k
  · simp [k, k.ne, k.not_gt]
  · simp [k]
  · simp [k, k.ne', k.not_gt]

/-- **Where a gap can lie above the least duration:** the integral is at most the direct ramp's and both ends are
below zero, so that the motion has to pass through zero and return. -/
theorem gap_signs (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) (hT : tStar L D b c ≤ T)
    (g : T ∈ gap L D b c) : b < 0 ∧ c < 0 ∧ D ≤ direct L b c := by
  have hD : D ≤ direct L b c := by
    by_contra n
    have n := not_le.1 n
    rw [tStar, ite_eq_right n.ne', ite_eq_left n] at hT
    exact not_lt.2 hT g.2.2
  obtain ⟨_, m⟩ := (fastest_isLeast (D := D) hb hc).1
  have h1 := m.tMin_le.trans hT
  have := not_le.1 fun k => (le_most_iff_notMem hb.2 hc.2 h1).1
    (le_most_of_le_direct hb.2 hc.2 hD h1 (.inl k)) g
  exact ⟨(le_max_left _ _).trans_lt this, (le_max_right _ _).trans_lt this, hD⟩

/-! ### The set of durations -/

private lemma isOpen_gap : IsOpen (gap L D b c) := by
  unfold gap
  simp only [ofPred_and]
  exact isOpen_const.inter (isOpen_Ioi.inter isOpen_Iio)

private lemma frontier_gap (hT : T ∈ frontier (gap L D b c)) :
    0 < level L D b c ∧ (T = leave L D b c ∨ T = reach L D b c) := by
  have e : gap L D b c = {_T | 0 < level L D b c} ∩ Ioo (leave L D b c) (reach L D b c) := rfl
  rw [e] at hT
  by_cases hq : 0 < level L D b c
  · refine ⟨hq, ?_⟩
    rw [show {_T : ℝ | 0 < level L D b c} = univ from eq_univ_of_forall fun _ => hq, univ_inter] at hT
    rcases lt_or_ge (leave L D b c) (reach L D b c) with k | k
    · rwa [frontier_Ioo k] at hT
    · simp [Ioo_eq_empty (not_lt.2 k)] at hT
  · simp [hq] at hT

private lemma durations_eq (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    durations L D b c =
      Ici (tMin L b c) ∩ ((gap L D b c)ᶜ ∩ (gap L.mirror (-D) (-b) (-c))ᶜ) :=
  Set.ext fun _ => exists_moves_iff_gaps hb hc

theorem durations_closed (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    IsClosed (durations L D b c) := by
  rw [durations_eq hb hc]
  exact isClosed_Ici.inter (isOpen_gap.isClosed_compl.inter isOpen_gap.isClosed_compl)

/-- Every long enough duration is possible. -/
theorem eventually_moves (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi) :
    ∃ B, ∀ T ≥ B, ∃ x, Moves L D b c T x :=
  ⟨max (tMin L b c) (max (reach L D b c) (reach L.mirror (-D) (-b) (-c))), fun T hT => by
    obtain ⟨h1, h2, h3⟩ := (max_le_iff.1 hT).imp_right max_le_iff.1
    exact (exists_moves_iff_gaps hb hc).2 ⟨h1, fun g => not_lt.2 h2 g.2.2, fun g => not_lt.2 h3 g.2.2⟩⟩

/-- Every boundary of the set of durations is one of five explicit ones: the direct ramp's, and the two ends of the
gap of either direction, if there is one. -/
theorem frontier_durations (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi)
    (hT : T ∈ frontier (durations L D b c)) :
    T = tMin L b c ∨ (0 < level L D b c ∧ (T = leave L D b c ∨ T = reach L D b c)) ∨
      (0 < level L.mirror (-D) (-b) (-c) ∧
        (T = leave L.mirror (-D) (-b) (-c) ∨ T = reach L.mirror (-D) (-b) (-c))) := by
  rw [durations_eq hb hc] at hT
  rcases frontier_inter_subset _ _ hT with ⟨h, -⟩ | ⟨-, h⟩
  · rw [frontier_Ici] at h
    exact .inl h
  · rcases frontier_inter_subset _ _ h with ⟨h, -⟩ | ⟨-, h⟩ <;> rw [frontier_compl] at h
    · exact .inr (.inl (frontier_gap h))
    · exact .inr (.inr (frontier_gap h))

/-! ### The same limits in both directions -/

theorem Limits.mirror_symmetric {V A : ℝ} (hV : 0 < V) (hA : 0 < A) :
    (Limits.symmetric V A hV hA).mirror = .symmetric V A hV hA := by
  simp [Limits.mirror, Limits.symmetric]

/-- With the same limits in both directions a motion is what `PositionState1D.Moves` says. -/
theorem moves_symmetric_iff {V A : ℝ} (hV : 0 < V) (hA : 0 < A) :
    Moves (.symmetric V A hV hA) D b c T x ↔
      0 ≤ T ∧ x 0 = b ∧ x T = c ∧ (∀ s ∈ Icc 0 T, |x s| ≤ V) ∧
        (∀ r ∈ Icc 0 T, ∀ s ∈ Icc 0 T, |x s - x r| ≤ A * |s - r|) ∧ ∫ s in (0)..T, x s = D := by
  constructor
  · rintro ⟨h1, h2, h3, h4, h5, h6⟩
    exact ⟨h1, h2, h3, fun s hs => abs_le.2 (h4 s hs), lip_abs h5, h6⟩
  · rintro ⟨h1, h2, h3, h4, h5, h6⟩
    refine ⟨h1, h2, h3, fun s hs => abs_le.1 (h4 s hs), fun r s h0 h hT => abs_le.1 ?_, h6⟩
    have := h5 r ⟨h0, h.trans hT⟩ s ⟨h0.trans h, hT⟩
    rwa [abs_of_nonneg (sub_nonneg.2 h)] at this

/-! ### In any complete ordered field -/

/-- A shape beyond the direct ramp is the fastest one. -/
private lemma Shape.isLeast (S : Shape L b c T p h) (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi)
    (e : area L b c T p = D) (hD : direct L b c < D) : IsLeast (durations L D b c) T := by
  suffices T = reach L D b c from this ▸ reach_isLeast hb hc hD
  have w := weight_pos L
  have hm := direct_lt_iff.1 hD
  have key := S.area_sub (D := D)
  rw [e, sub_self] at key
  have mp := max_le S.b_le S.c_le
  have hold := S.hold
  have p0 : 0 < p := by
    by_contra n
    have h0 : h = 0 := S.full.resolve_right fun k => n (k ▸ L.hi_pos)
    rw [h0, mul_zero, add_zero] at key
    have := (mul_eq_zero.1 key.symm).resolve_left w.ne'
    nlinarith
  have turn : min L.hi √(level L D b c) = p := by
    rcases S.full with k | k
    · rw [k, mul_zero, add_zero] at key
      have := (mul_eq_zero.1 key.symm).resolve_left w.ne'
      rw [← sub_eq_zero.1 this, Real.sqrt_sq p0.le, min_eq_right S.p_le]
    · have : p ^ 2 ≤ level L D b c := by
        by_contra n
        nlinarith [mul_pos w (sub_pos.2 (not_le.1 n)), mul_nonneg p0.le hold]
      rw [← k, min_eq_left (Real.le_sqrt_of_sq_le this)]
  show T = timeOf L D b c (min L.hi √(level L D b c))
  rw [turn, timeOf, eq_div_iff p0.ne', ← e, area]
  ring

section Field

universe u

variable {R : Type u} {zero one : R} {add mul : R → R → R} {neg : R → R} {le : R → R → Prop}
  {φ : R → ℝ} {ψ : ℝ → R}

/-- `Moves` in a field given by its operations: `y` is the integral of `x` from zero on, which the order alone
says. -/
private def MovesIn (zero : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (lo hi down up D b c T : R) (x y : R → R) : Prop :=
  le zero T ∧ x zero = b ∧ x T = c ∧ y zero = zero ∧ y T = D ∧
    (∀ s, le zero s → le s T → le lo (x s) ∧ le (x s) hi) ∧
    (∀ r s, le zero r → le r s → le s T →
      le (neg (mul down (add s (neg r)))) (add (x s) (neg (x r))) ∧
      le (add (x s) (neg (x r))) (mul up (add s (neg r)))) ∧
    PrimitiveIn zero add mul neg le T x y

private lemma forall_iff (I : Model.Same zero one add mul neg le φ ψ) {P : R → Prop} :
    (∀ x, P x) ↔ ∀ y, P (ψ y) :=
  ⟨fun h _ => h _, fun h x => I.left x ▸ h (φ x)⟩

private lemma eq_iff (I : Model.Same zero one add mul neg le φ ψ) {x y : R} : x = y ↔ φ x = φ y :=
  ⟨congrArg φ, I.inj⟩

/-- A motion in `R` is a motion in the reals. -/
private lemma movesIn_iff (I : Model.Same zero one add mul neg le φ ψ) {D b c T : R} {lo hi down up : R}
    (e1 : φ lo = L.lo) (e2 : φ hi = L.hi) (e3 : φ down = L.down) (e4 : φ up = L.up) :
    (∃ x y, MovesIn zero add mul neg le lo hi down up D b c T x y) ↔
      ∃ x, Moves L (φ D) (φ b) (φ c) (φ T) x := by
  have carry (x y : R → R) : MovesIn zero add mul neg le lo hi down up D b c T x y ↔
      0 ≤ φ T ∧ φ (x (ψ 0)) = φ b ∧ φ (x (ψ (φ T))) = φ c ∧ φ (y (ψ 0)) = 0 ∧ φ (y (ψ (φ T))) = φ D ∧
        (∀ s, 0 ≤ s → s ≤ φ T → L.lo ≤ φ (x (ψ s)) ∧ φ (x (ψ s)) ≤ L.hi) ∧
        (∀ r s, 0 ≤ r → r ≤ s → s ≤ φ T → -(L.down * (s - r)) ≤ φ (x (ψ s)) - φ (x (ψ r)) ∧
          φ (x (ψ s)) - φ (x (ψ r)) ≤ L.up * (s - r)) ∧
        Primitive (φ T) (fun s => φ (x (ψ s))) (fun s => φ (y (ψ s))) := by
    rw [← PositionJerk1D.primitiveIn_iff I]
    simp only [MovesIn, forall_iff I, eq_iff I, I.map_le, I.map_sub, I.map_mul, I.map_neg, I.map_zero,
      I.right, I.left, I.inv_zero, e1, e2, e3, e4]
  constructor
  · rintro ⟨x, y, m⟩
    obtain ⟨h1, h2, h3, h4, h5, h6, h7, h8⟩ := (carry x y).1 m
    refine ⟨_, h1, h2, h3, fun s hs => h6 s hs.1 hs.2, h7, ?_⟩
    have hu := L.up_pos
    have hd := L.down_pos
    have := h8.eq_integral (add_pos hu hd).le (fun r s h0 h hT => ?_) h1 le_rfl
    · rw [← this]
      show φ (y (ψ (φ T))) - φ (y (ψ 0)) = _
      rw [h4, h5, sub_zero]
    · obtain ⟨l, u⟩ := h7 r s h0 h hT
      have := mul_nonneg hu.le (sub_nonneg.2 h)
      have := mul_nonneg hd.le (sub_nonneg.2 h)
      constructor <;> linarith
  · rintro ⟨x, m⟩
    refine ⟨fun s => ψ (x (φ s)), fun s => ψ (∫ r in (0)..φ s, x r), (carry _ _).2 ?_⟩
    simp only [I.right]
    exact ⟨m.time_nonneg, m.start, m.finish, integral_same, m.total, fun s h0 h => m.bound s ⟨h0, h⟩,
      m.rate, primitive_integral m.continuousOn⟩

/-- The direct ramp's time by its equations. -/
private lemma tMin_of_eq {t : ℝ} (h0 : 0 ≤ t) (h : L.up * t = c - b ∨ L.down * t = b - c) :
    t = tMin L b c := by
  have hu := L.up_pos
  have hd := L.down_pos
  have k1 := mul_nonneg hu.le h0
  have k2 := mul_nonneg hd.le h0
  refine le_antisymm ?_ (tMin_le_iff.2 ?_)
  · rcases h with h | h
    · exact le_max_of_le_left ((le_div_iff₀ hu).2 (by linarith))
    · exact le_max_of_le_right ((le_div_iff₀ hd).2 (by linarith))
  · constructor <;> rcases h with h | h <;> linarith

/-- The shape of `model`'s hypotheses, in the reals. -/
private lemma isLeast_of_eq {t r f : ℝ} (hb : b ∈ Icc L.lo L.hi) (hc : c ∈ Icc L.lo L.hi)
    (ht : t = tMin L b c) (hD : (b + c) * t < D + D) (h1 : b ≤ p) (h2 : c ≤ p) (h3 : p ≤ L.hi)
    (h4 : 0 ≤ h) (h5 : h * (L.hi - p) = 0) (h6 : L.up * r = p - b) (h7 : L.down * f = p - c)
    (h8 : (b + p) * r + (p + p) * h + (p + c) * f = D + D) :
    IsLeast (durations L D b c) (r + h + f) := by
  have hu := L.up_pos
  have hd := L.down_pos
  have er : r = (p - b) / L.up := (eq_div_iff hu.ne').2 (by linarith)
  have ef : f = (p - c) / L.down := (eq_div_iff hd.ne').2 (by linarith)
  have S : Shape L b c (r + h + f) p h :=
    ⟨h1, h2, h3, h4, (mul_eq_zero.1 h5).imp_right fun e => (sub_eq_zero.1 e).symm, by rw [er, ef]⟩
  refine S.isLeast hb hc ?_ ?_
  · have : area L b c (r + h + f) p = ((b + p) * r + (p + p) * h + (p + c) * f) / 2 := by
      rw [area, er, ef]; field_simp; ring
    rw [this, h8]; ring
  · rw [direct, ← ht]; linarith

private lemma exists_peak_iff : (∃ p r f, p ≤ L.hi ∧ L.up * r = p - b ∧ L.down * f = p - c ∧
    D + D + ((p - b) * r + (p - c) * f) ≤ (p + p) * T) ↔ D ≤ most L b c T := by
  have hu := L.up_pos
  have hd := L.down_pos
  have e (p : ℝ) : (p - b) * ((p - b) / L.up) + (p - c) * ((p - c) / L.down) =
      2 * ((p - b) ^ 2 / (2 * L.up) + (p - c) ^ 2 / (2 * L.down)) := by field_simp
  rw [le_most_iff_exists]
  constructor
  · rintro ⟨p, r, f, h1, h2, h3, h4⟩
    rw [show r = (p - b) / L.up from (eq_div_iff hu.ne').2 (by linarith),
      show f = (p - c) / L.down from (eq_div_iff hd.ne').2 (by linarith), e] at h4
    exact ⟨p, h1, by rw [area]; linarith⟩
  · rintro ⟨p, h1, h2⟩
    refine ⟨p, _, _, h1, mul_div_cancel₀ _ hu.ne', mul_div_cancel₀ _ hd.ne', ?_⟩
    rw [area] at h2
    linarith [e p]

/-- **The least duration, in the form that is translated to AnTT** (`docs/lean-translator.md`): `fastest_isLeast` in
any complete ordered field `R`, with every definition written out. Read `add x (neg y)` as `x - y` and
`¬ le x zero` as `0 < x`.

The caller gives the time `t0` of the direct ramp from `b` to `c`, and `best` in one of three ways: it is `t0`, and
the direct ramp has the integral `D`; or `D` is greater, and `best` is the time of a rise to `p` in `r`, a hold for `h`
and a fall in `f`, with a hold only at `hi`; or `D` is less, and `best` is the time of the mirrored profile.

The conclusion says that a motion takes `best`, and that none is sooner. `y` is the integral of the motion `x`, tied to
it by the order alone: between any two times, `y` changes by at least the least and at most the greatest value of `x`
there, times the time between them. -/
theorem model (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
    (add_assoc : ∀ x y z, add (add x y) z = add x (add y z)) (add_comm : ∀ x y, add x y = add y x)
    (add_zero : ∀ x, add x zero = x) (add_neg : ∀ x, add x (neg x) = zero)
    (mul_assoc : ∀ x y z, mul (mul x y) z = mul x (mul y z)) (mul_comm : ∀ x y, mul x y = mul y x)
    (mul_one : ∀ x, mul x one = x) (mul_add : ∀ x y z, mul x (add y z) = add (mul x y) (mul x z))
    (zero_ne_one : ¬ zero = one) (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x)
    (add_le_add : ∀ x y z, le x y → le (add x z) (add y z))
    (mul_nonneg : ∀ x y, le zero x → le zero y → le zero (mul x y))
    (lub : ∀ S : R → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → le x c) →
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (lo hi down up D b c t0 best : R)
    (hlo : ¬ le zero lo) (hhi : ¬ le hi zero) (hdown : ¬ le down zero) (hup : ¬ le up zero)
    (hb : le lo b ∧ le b hi) (hc : le lo c ∧ le c hi)
    (ht0 : le zero t0) (hramp : mul up t0 = add c (neg b) ∨ mul down t0 = add b (neg c))
    (hbest : (mul (add b c) t0 = add D D ∧ best = t0) ∨
      (¬ le (add D D) (mul (add b c) t0) ∧ ∃ p r h f, le b p ∧ le c p ∧ le p hi ∧ le zero h ∧
        mul h (add hi (neg p)) = zero ∧ mul up r = add p (neg b) ∧ mul down f = add p (neg c) ∧
        add (add (mul (add b p) r) (mul (add p p) h)) (mul (add p c) f) = add D D ∧
        best = add (add r h) f) ∨
      (¬ le (mul (add b c) t0) (add D D) ∧ ∃ p r h f, le p b ∧ le p c ∧ le lo p ∧ le zero h ∧
        mul h (add p (neg lo)) = zero ∧ mul down r = add b (neg p) ∧ mul up f = add c (neg p) ∧
        add (add (mul (add b p) r) (mul (add p p) h)) (mul (add p c) f) = add D D ∧
        best = add (add r h) f)) :
    (∃ x y : R → R,
      le zero best ∧ x zero = b ∧ x best = c ∧ y zero = zero ∧ y best = D ∧
      (∀ s, le zero s → le s best → le lo (x s) ∧ le (x s) hi) ∧
      (∀ r s, le zero r → le r s → le s best →
        le (neg (mul down (add s (neg r)))) (add (x s) (neg (x r))) ∧
        le (add (x s) (neg (x r))) (mul up (add s (neg r)))) ∧
      (∀ r s, le zero r → le r s → le s best →
        ∀ m M, (∀ t, le r t → le t s → le m (x t) ∧ le (x t) M) →
          le (mul m (add s (neg r))) (add (y s) (neg (y r))) ∧
          le (add (y s) (neg (y r))) (mul M (add s (neg r))))) ∧
    ∀ (T : R) (x y : R → R),
      (le zero T ∧ x zero = b ∧ x T = c ∧ y zero = zero ∧ y T = D ∧
      (∀ s, le zero s → le s T → le lo (x s) ∧ le (x s) hi) ∧
      (∀ r s, le zero r → le r s → le s T →
        le (neg (mul down (add s (neg r)))) (add (x s) (neg (x r))) ∧
        le (add (x s) (neg (x r))) (mul up (add s (neg r)))) ∧
      (∀ r s, le zero r → le r s → le s T →
        ∀ m M, (∀ t, le r t → le t s → le m (x t) ∧ le (x t) M) →
          le (mul m (add s (neg r))) (add (y s) (neg (y r))) ∧
          le (add (y s) (neg (y r))) (mul M (add s (neg r))))) →
      le best T := by
  obtain ⟨φ, ψ, I⟩ := Model.exists_same R zero one add mul neg le add_assoc add_comm add_zero add_neg
    mul_assoc mul_comm mul_one mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add
    mul_nonneg lub
  let L : Limits := ⟨φ lo, φ hi, φ down, φ up, I.neg' hlo, I.pos hhi, I.pos hdown, I.pos hup⟩
  have carry (T : R) := movesIn_iff (L := L) I (D := D) (b := b) (c := c) (T := T) rfl rfl rfl rfl
  suffices IsLeast (durations L (φ D) (φ b) (φ c)) (φ best) from
    ⟨(carry best).2 this.1, fun T x y m => (I.map_le _ _).2 (this.2 ((carry T).1 ⟨x, y, m⟩))⟩
  simp only [eq_iff I, I.map_le, I.map_add, I.map_mul, I.map_neg, I.map_zero, not_le,
    ← sub_eq_add_neg] at hb hc ht0 hramp hbest
  have hb' : φ b ∈ Icc L.lo L.hi := hb
  have hc' : φ c ∈ Icc L.lo L.hi := hc
  have ht : φ t0 = tMin L (φ b) (φ c) := tMin_of_eq ht0 hramp
  rcases hbest with ⟨h1, h2⟩ | ⟨h1, p, r, h, f, k1, k2, k3, k4, k5, k6, k7, k8, k9⟩ |
    ⟨h1, p, r, h, f, k1, k2, k3, k4, k5, k6, k7, k8, k9⟩
  · have := fastest_isLeast (D := φ D) hb' hc'
    rwa [tStar, ite_eq_left (by rw [direct, ← ht]; linarith), ← ht, ← h2] at this
  · rw [k9]
    exact isLeast_of_eq hb' hc' ht h1 k1 k2 k3 k4 k5 k6 k7 k8
  · rw [k9, ← durations_mirror]
    refine isLeast_of_eq (p := -φ p) ⟨neg_le_neg hb.2, neg_le_neg hb.1⟩ ⟨neg_le_neg hc.2, neg_le_neg hc.1⟩
      (ht.trans (tMin_mirror _ _ _).symm) (by linarith) (neg_le_neg k1) (neg_le_neg k2) (neg_le_neg k3) k4
      ?_ ?_ ?_ (by linarith)
    · show φ h * (-φ lo - -φ p) = 0
      linarith
    · show φ down * φ r = -φ p - -φ b
      linarith
    · show φ up * φ f = -φ p - -φ c
      linarith

/-- **The integrals that are possible in a given time, in the form that is translated to AnTT:** `exists_moves_iff` in
any complete ordered field `R`, with the notation of `model`.

A motion of duration `T` exists exactly when `T` is at least the direct ramp's time `t0`, some peak `p` up to `hi` gives
at least `D`, and some trough `p` down to `lo` gives at most `D`. The integral for a peak `p` is
`p T - (p - b)² / (2 up) - (p - c)² / (2 down)`; `r` and `f` stand for `(p - b) / up` and `(p - c) / down`. -/
theorem model_possible (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R)
    (le : R → R → Prop)
    (add_assoc : ∀ x y z, add (add x y) z = add x (add y z)) (add_comm : ∀ x y, add x y = add y x)
    (add_zero : ∀ x, add x zero = x) (add_neg : ∀ x, add x (neg x) = zero)
    (mul_assoc : ∀ x y z, mul (mul x y) z = mul x (mul y z)) (mul_comm : ∀ x y, mul x y = mul y x)
    (mul_one : ∀ x, mul x one = x) (mul_add : ∀ x y z, mul x (add y z) = add (mul x y) (mul x z))
    (zero_ne_one : ¬ zero = one) (inv : ∀ x, ¬ x = zero → ∃ y, mul x y = one)
    (le_refl : ∀ x, le x x) (le_trans : ∀ x y z, le x y → le y z → le x z)
    (le_antisymm : ∀ x y, le x y → le y x → x = y) (le_total : ∀ x y, le x y ∨ le y x)
    (add_le_add : ∀ x y z, le x y → le (add x z) (add y z))
    (mul_nonneg : ∀ x y, le zero x → le zero y → le zero (mul x y))
    (lub : ∀ S : R → Prop, (∃ x, S x) → (∃ c, ∀ x, S x → le x c) →
      ∃ m, (∀ x, S x → le x m) ∧ ∀ c, (∀ x, S x → le x c) → le m c)
    (lo hi down up D b c t0 T : R)
    (hlo : ¬ le zero lo) (hhi : ¬ le hi zero) (hdown : ¬ le down zero) (hup : ¬ le up zero)
    (hb : le lo b ∧ le b hi) (hc : le lo c ∧ le c hi)
    (ht0 : le zero t0) (hramp : mul up t0 = add c (neg b) ∨ mul down t0 = add b (neg c)) :
    (∃ x y : R → R,
      le zero T ∧ x zero = b ∧ x T = c ∧ y zero = zero ∧ y T = D ∧
      (∀ s, le zero s → le s T → le lo (x s) ∧ le (x s) hi) ∧
      (∀ r s, le zero r → le r s → le s T →
        le (neg (mul down (add s (neg r)))) (add (x s) (neg (x r))) ∧
        le (add (x s) (neg (x r))) (mul up (add s (neg r)))) ∧
      (∀ r s, le zero r → le r s → le s T →
        ∀ m M, (∀ t, le r t → le t s → le m (x t) ∧ le (x t) M) →
          le (mul m (add s (neg r))) (add (y s) (neg (y r))) ∧
          le (add (y s) (neg (y r))) (mul M (add s (neg r))))) ↔
    le t0 T ∧
      (∃ p r f, le p hi ∧ mul up r = add p (neg b) ∧ mul down f = add p (neg c) ∧
        le (add (add D D) (add (mul (add p (neg b)) r) (mul (add p (neg c)) f))) (mul (add p p) T)) ∧
      ∃ p r f, le lo p ∧ mul down r = add b (neg p) ∧ mul up f = add c (neg p) ∧
        le (add (mul (add p p) T) (add (mul (add b (neg p)) r) (mul (add c (neg p)) f))) (add D D) := by
  obtain ⟨φ, ψ, I⟩ := Model.exists_same R zero one add mul neg le add_assoc add_comm add_zero add_neg
    mul_assoc mul_comm mul_one mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add
    mul_nonneg lub
  let L : Limits := ⟨φ lo, φ hi, φ down, φ up, I.neg' hlo, I.pos hhi, I.pos hdown, I.pos hup⟩
  have ex {P : R → Prop} : (∃ x, P x) ↔ ∃ y, P (ψ y) :=
    ⟨fun ⟨x, h⟩ => ⟨φ x, (I.left x).symm ▸ h⟩, fun ⟨_, h⟩ => ⟨_, h⟩⟩
  refine (movesIn_iff (L := L) I (D := D) (b := b) (c := c) (T := T) rfl rfl rfl rfl).trans ?_
  simp only [eq_iff I, I.map_le, I.map_add, I.map_mul, I.map_neg, I.map_zero, ex, I.right,
    ← sub_eq_add_neg] at hb hc ht0 hramp ⊢
  have ht : φ t0 = tMin L (φ b) (φ c) := tMin_of_eq ht0 hramp
  rw [exists_moves_iff (L := L) hb hc, ← ht, least, neg_le, ← exists_peak_iff, ← exists_peak_iff]
  refine and_congr_right fun _ => and_comm.trans (and_congr_right fun _ => ?_)
  constructor
  · rintro ⟨p, r, f, k1, k2, k3, k4⟩
    refine ⟨-p, r, f, le_neg.1 k1, ?_, ?_, ?_⟩
    · have : φ down * r = p - -φ b := k2
      linarith
    · have : φ up * f = p - -φ c := k3
      linarith
    · linarith
  · rintro ⟨p, r, f, k1, k2, k3, k4⟩
    refine ⟨-p, r, f, neg_le_neg k1, ?_, ?_, ?_⟩
    · show φ down * r = -p - -φ b
      linarith
    · show φ up * f = -p - -φ c
      linarith
    · linarith

end Field

end Trajectories.Ramp
