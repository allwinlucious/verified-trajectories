/-
docs/math.md, chapter 1: the least time without a jerk limit is what is left of that with one.

- `Motion.mono`: a motion within the limits is one within wider limits.
- `Motion.moves`: the speed of a motion is a motion of `Ramp`, without a jerk limit.
- `average`: the moving average of a motion of `Ramp` over a window `δ` has a jerk of at most `2 K / δ`, with `K` the
  larger acceleration limit. It takes `δ` longer and gets `(b + c) / 2 * δ` farther.
- `least_near`, `least_near_rest`, `tends`: so the least times under a growing jerk limit go to that without one,
  wherever that one does not jump. `alone`, `alone_tends`: where it jumps they need not.
- `way_held`, `way_free`: the way with both accelerations held is a parabola in the speed between them.
-/
import Trajectories.Ramp
import Trajectories.Directional

namespace Trajectories.Recovery

open MeasureTheory intervalIntegral Set
open PositionJerkState1D (vel)
open PositionJerk1D (velocity continuousOn_of_jerk integrableOn_segment)

variable {D v0 a0 vf af T : ℝ} {a : ℝ → ℝ}

/-! ### More limit, less time -/

/-- **More limit, less time:** a motion within the limits is one within wider limits. -/
theorem Motion.mono {L M : Bounds} (m : Motion L D v0 a0 vf af T a) (h1 : M.vMin ≤ L.vMin) (h2 : L.vMax ≤ M.vMax)
    (h3 : M.aMin ≤ L.aMin) (h4 : L.aMax ≤ M.aMax) (h5 : L.j ≤ M.j) : Motion M D v0 a0 vf af T a where
  time_nonneg := m.time_nonneg
  acc_start := m.acc_start
  acc_end := m.acc_end
  jerk s hs t ht := (m.jerk s hs t ht).trans (mul_le_mul_of_nonneg_right h5 (abs_nonneg _))
  acc_bound t ht := Icc_subset_Icc h3 h4 (m.acc_bound t ht)
  vel_bound t ht := Icc_subset_Icc h1 h2 (m.vel_bound t ht)
  vel_end := m.vel_end
  displacement := m.displacement

/-- The limits without that of the jerk. -/
def Limits.free (L : Limits) : Ramp.Limits :=
  ⟨L.vMin, L.vMax, -L.aMin, L.aMax, L.vMin_neg, L.vMax_pos, neg_pos.2 L.aMin_neg, L.aMax_pos⟩

/-- Its speed is a motion of `Ramp`, without a jerk limit. -/
theorem Motion.moves {L : Limits} (m : Motion L.toBounds D v0 a0 vf af T a) :
    Ramp.Moves L.free D v0 vf T (vel v0 a) where
  time_nonneg := m.time_nonneg
  start := by simp [vel, velocity]
  finish := m.vel_end
  bound := m.vel_bound
  rate r s h0 h hT := by
    have hc : ContinuousOn a (Icc 0 T) := continuousOn_of_jerk L.j_pos.le m.jerk
    have i1 := integrableOn_segment hc le_rfl h0 (h.trans hT)
    have i2 := integrableOn_segment hc h0 h hT
    have e : vel v0 a s - vel v0 a r = ∫ t in r..s, a t := by
      have := integral_add_adjacent_intervals i1 i2
      simp only [vel, velocity]
      linarith
    have inside : ∀ t ∈ Icc r s, a t ∈ Icc L.aMin L.aMax := fun t ht => m.acc_bound t ⟨h0.trans ht.1, ht.2.trans hT⟩
    have low := integral_mono_on h (intervalIntegrable_const (c := L.aMin)) i2 fun t ht => (inside t ht).1
    have high := integral_mono_on h i2 (intervalIntegrable_const (c := L.aMax)) fun t ht => (inside t ht).2
    simp only [intervalIntegral.integral_const, smul_eq_mul] at low high
    rw [e]
    simp only [Limits.free]
    constructor <;> nlinarith
  total := m.displacement

theorem Limits.free_symmetric {V A J : ℝ} (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) :
    (Limits.symmetric V A J hV hA hJ).free = .symmetric V A hV hA := by
  simp [free, symmetric, Ramp.Limits.symmetric]

end Trajectories.Recovery

namespace Trajectories.OneIdea

open MeasureTheory intervalIntegral Set
open Recovery (Bounds Motion Jerk)
open PositionJerkState1D (vel)
open PositionJerk1D (velocity continuousOn_of_jerk)

variable {D v0 a0 vf af T : ℝ}

/-! ### The moving average -/

/-- The motion with its two ends held before and after it. -/
def held (T : ℝ) (x : ℝ → ℝ) (s : ℝ) : ℝ := x (max 0 (min s T))

section
variable {L : Ramp.Limits} {b c : ℝ} {x : ℝ → ℝ} {δ : ℝ}

private lemma held_bound (m : Ramp.Moves L D b c T x) (s : ℝ) : held T x s ∈ Icc L.lo L.hi :=
  m.bound _ ⟨le_max_left _ _, max_le m.time_nonneg (min_le_right _ _)⟩

private lemma held_rate (m : Ramp.Moves L D b c T x) {r s : ℝ} (h : r ≤ s) :
    held T x s - held T x r ∈ Icc (-(L.down * (s - r))) (L.up * (s - r)) := by
  have h1 : max 0 (min r T) ≤ max 0 (min s T) := max_le_max le_rfl (min_le_min h le_rfl)
  have h2 : max 0 (min s T) - max 0 (min r T) ≤ s - r := by
    rcases max_cases 0 (min s T) with p | p <;> rcases max_cases 0 (min r T) with q | q <;>
      rcases min_cases s T with u | u <;> rcases min_cases r T with v | v <;> linarith
  have := m.rate _ _ (le_max_left 0 (min r T)) h1 (max_le m.time_nonneg (min_le_right _ _))
  have hu := L.up_pos
  have hd := L.down_pos
  unfold held
  constructor
  · nlinarith [this.1]
  · nlinarith [this.2]

private lemma held_lip (m : Ramp.Moves L D b c T x) (r s : ℝ) :
    |held T x s - held T x r| ≤ max L.up L.down * |s - r| := by
  have key : ∀ r s : ℝ, r ≤ s → |held T x s - held T x r| ≤ max L.up L.down * |s - r| := fun r s h => by
    have k := held_rate m h
    have h' : 0 ≤ s - r := sub_nonneg.2 h
    rw [abs_of_nonneg h', abs_le]
    constructor
    · nlinarith [k.1, le_max_right L.up L.down]
    · nlinarith [k.2, le_max_left L.up L.down]
  rcases le_total r s with h | h
  · exact key r s h
  · rw [abs_sub_comm, abs_sub_comm s r]; exact key s r h

private lemma held_continuous (m : Ramp.Moves L D b c T x) : Continuous (held T x) := by
  have : LipschitzWith (Real.toNNReal (max L.up L.down)) (held T x) := by
    refine LipschitzWith.of_dist_le_mul fun s r => ?_
    rw [Real.dist_eq, Real.dist_eq, Real.coe_toNNReal _ (le_max_of_le_left L.up_pos.le)]
    exact held_lip m r s
  exact this.continuous

private lemma held_before (m : Ramp.Moves L D b c T x) {s : ℝ} (h : s ≤ 0) : held T x s = b := by
  rw [held, min_eq_left (h.trans m.time_nonneg), max_eq_left h, m.start]

private lemma held_after (m : Ramp.Moves L D b c T x) {s : ℝ} (h : T ≤ s) : held T x s = c := by
  rw [held, min_eq_right h, max_eq_right m.time_nonneg, m.finish]

/-- The acceleration of the moving average over the last `δ` seconds. -/
noncomputable def slope (T δ : ℝ) (x : ℝ → ℝ) (t : ℝ) : ℝ := (held T x t - held T x (t - δ)) / δ

private lemma vel_slope (m : Ramp.Moves L D b c T x) (hδ : 0 < δ) (t : ℝ) :
    vel b (slope T δ x) t = (∫ s in (t - δ)..t, held T x s) / δ := by
  have hc := held_continuous m
  have i : ∀ p q : ℝ, IntervalIntegrable (held T x) volume p q := fun p q => hc.intervalIntegrable p q
  have before : (∫ s in (-δ)..0, held T x s) = δ * b := by
    rw [integral_congr (g := fun _ => b) fun s hs => held_before m ((uIcc_of_le (by linarith : -δ ≤ 0) ▸ hs).2)]
    simp
  have shift : (∫ s in (0)..t, held T x (s - δ)) = ∫ s in (-δ)..(t - δ), held T x s := by
    rw [integral_comp_sub_right (fun s => held T x s) δ, zero_sub]
  have e1 := integral_add_adjacent_intervals (i (-δ) 0) (i 0 t)
  have e2 := integral_add_adjacent_intervals (i (-δ) (t - δ)) (i (t - δ) t)
  have e3 : (∫ s in (0)..t, slope T δ x s) = ((∫ s in (0)..t, held T x s) - ∫ s in (0)..t, held T x (s - δ)) / δ := by
    unfold slope
    rw [intervalIntegral.integral_div,
      integral_sub (i 0 t) ((by fun_prop : Continuous fun s => held T x (s - δ)).intervalIntegrable 0 t)]
  rw [vel, velocity, e3, shift, eq_div_iff hδ.ne', add_mul, div_mul_cancel₀ _ hδ.ne']
  linarith

private lemma way_average (m : Ramp.Moves L D b c T x) (hδ : 0 < δ) :
    (∫ t in (0)..(T + δ), (∫ s in (t - δ)..t, held T x s) / δ) = D + (b + c) / 2 * δ := by
  have hc := held_continuous m
  have i : ∀ p q : ℝ, IntervalIntegrable (held T x) volume p q := fun p q => hc.intervalIntegrable p q
  set Y : ℝ → ℝ := fun t => ∫ s in (0)..t, held T x s with hY
  have cY : Continuous Y := continuous_primitive i 0
  have iY : ∀ p q : ℝ, IntervalIntegrable Y volume p q := fun p q => cY.intervalIntegrable p q
  have e : ∀ t, (∫ s in (t - δ)..t, held T x s) = Y t - Y (t - δ) := fun t => by
    have := integral_add_adjacent_intervals (i 0 (t - δ)) (i (t - δ) t)
    simp only [hY]; linarith
  have total : Y T = D := by
    simp only [hY]
    rw [← m.total]
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le m.time_nonneg] at hs
    simp only [held, min_eq_left hs.2, max_eq_right hs.1]
  have after : ∀ t ∈ uIcc T (T + δ), Y t = D + c * (t - T) := fun t ht => by
    rw [uIcc_of_le (by linarith)] at ht
    have h1 := integral_add_adjacent_intervals (i 0 T) (i T t)
    have h2 : (∫ s in T..t, held T x s) = c * (t - T) := by
      rw [integral_congr (g := fun _ => c) fun s hs => held_after m ((uIcc_of_le ht.1 ▸ hs).1)]
      simp [mul_comm]
    have h3 : (∫ s in (0)..T, held T x s) = D := total
    simp only [hY]; linarith
  have before : ∀ t ∈ uIcc (-δ) 0, Y t = b * t := fun t ht => by
    rw [uIcc_of_le (by linarith)] at ht
    simp only [hY]
    rw [integral_congr (g := fun _ => b) fun s hs => held_before m ((uIcc_of_ge ht.2 ▸ hs).2)]
    simp [mul_comm]
  have shift : (∫ t in (0)..(T + δ), Y (t - δ)) = ∫ t in (-δ)..T, Y t := by
    rw [integral_comp_sub_right (fun s => Y s) δ, zero_sub, add_sub_cancel_right]
  have s1 := integral_add_adjacent_intervals (iY (-δ) 0) (iY 0 (T + δ))
  have s2 := integral_add_adjacent_intervals (iY (-δ) T) (iY T (T + δ))
  have v1 : (∫ t in T..(T + δ), Y t) = D * δ + c * δ ^ 2 / 2 := by
    rw [integral_congr after,
      integral_add (by simp) ((by fun_prop : Continuous fun t : ℝ => c * (t - T)).intervalIntegrable _ _),
      intervalIntegral.integral_const_mul, integral_comp_sub_right (fun s => s) T]
    simp; ring
  have v2 : (∫ t in (-δ)..0, Y t) = -(b * δ ^ 2 / 2) := by
    rw [integral_congr before, intervalIntegral.integral_const_mul]
    simp; ring
  simp_rw [e]
  rw [intervalIntegral.integral_div,
    integral_sub (iY _ _) ((by fun_prop : Continuous fun t => Y (t - δ)).intervalIntegrable _ _), shift,
    div_eq_iff hδ.ne']
  nlinarith

/-- **The moving average** of a motion without a jerk limit over a window `δ` is a motion with one. -/
theorem average (m : Ramp.Moves L D b c T x) (hδ : 0 < δ) {j : ℝ} (hj : 2 * max L.up L.down / δ ≤ j) :
    Motion ⟨L.lo, L.hi, -L.down, L.up, j⟩ (D + (b + c) / 2 * δ) b 0 c 0 (T + δ) (slope T δ x) where
  time_nonneg := by linarith [m.time_nonneg]
  acc_start := by
    rw [slope, held_before m le_rfl, held_before m (by linarith), sub_self, zero_div]
  acc_end := by
    rw [slope, held_after m (by linarith), held_after m (by linarith), sub_self, zero_div]
  jerk s _ t _ := by
    have h1 := held_lip m s t
    have h2 := held_lip m (s - δ) (t - δ)
    rw [show t - δ - (s - δ) = t - s by ring] at h2
    have h3 : slope T δ x t - slope T δ x s =
        ((held T x t - held T x s) - (held T x (t - δ) - held T x (s - δ))) / δ := by
      unfold slope; ring
    rw [h3, abs_div, abs_of_pos hδ]
    refine le_trans ?_ (mul_le_mul_of_nonneg_right hj (abs_nonneg _))
    rw [div_mul_eq_mul_div]
    refine div_le_div_of_nonneg_right ?_ hδ.le
    have := abs_sub (held T x t - held T x s) (held T x (t - δ) - held T x (s - δ))
    linarith
  acc_bound t _ := by
    have := held_rate m (show t - δ ≤ t by linarith)
    rw [show t - (t - δ) = δ by ring] at this
    constructor
    · rw [slope, le_div_iff₀ hδ]; linarith [this.1]
    · rw [slope, div_le_iff₀ hδ]; exact this.2
  vel_bound t _ := by
    have hc := held_continuous m
    have h : t - δ ≤ t := by linarith
    have i := hc.intervalIntegrable (μ := volume) (t - δ) t
    have low := integral_mono_on h (intervalIntegrable_const (c := L.lo)) i fun s _ => (held_bound m s).1
    have high := integral_mono_on h i (intervalIntegrable_const (c := L.hi)) fun s _ => (held_bound m s).2
    simp only [intervalIntegral.integral_const, smul_eq_mul] at low high
    rw [show t - (t - δ) = δ by ring] at low high
    rw [vel_slope m hδ]
    constructor
    · rw [le_div_iff₀ hδ]; linarith
    · rw [div_le_iff₀ hδ]; linarith
  vel_end := by
    rw [vel_slope m hδ, add_sub_cancel_right,
      integral_congr (g := fun _ => c) fun s hs => held_after m ((uIcc_of_le (by linarith : T ≤ T + δ) ▸ hs).1)]
    simp [hδ.ne']
  displacement := by
    rw [← way_average m hδ]
    exact integral_congr fun t _ => vel_slope m hδ t

end

/-! ### The least times -/

/-- **Between two least times without a jerk limit.** `S` is the least time over the way `D` with the jerk limit `J`,
`T` that without one, and `T'` that without one over a way that is `(v0 + vf) / 2 * δ` shorter, with `δ = 2 K / J`. -/
theorem least_near (L : Recovery.Limits) {S T' δ : ℝ} (hδ : δ = 2 * max L.aMax (-L.aMin) / L.j)
    (hS : IsLeast (Recovery.durations L D v0 0 vf 0) S) (hT : IsLeast (Ramp.durations L.free D v0 vf) T)
    (hT' : IsLeast (Ramp.durations L.free (D - (v0 + vf) / 2 * δ) v0 vf) T') : T ≤ S ∧ S ≤ T' + δ := by
  have hK : 0 < max L.aMax (-L.aMin) := lt_max_of_lt_left L.aMax_pos
  have hj := L.j_pos
  have d0 : 0 < δ := by rw [hδ]; positivity
  refine ⟨?_, ?_⟩
  · obtain ⟨a, m⟩ := hS.1
    exact hT.2 ⟨_, m.moves⟩
  · obtain ⟨x, m⟩ := hT'.1
    refine hS.2 ⟨slope T' δ x, ?_⟩
    have k := average m d0 (j := L.j) (by rw [hδ]; simp only [Recovery.Limits.free]; field_simp; exact le_rfl)
    simpa [Recovery.Limits.free] using k

/-- From rest to rest nothing jumps: the least time is that without a jerk limit, and at most `2 K / J` more. -/
theorem least_near_rest (L : Recovery.Limits) {S : ℝ} (hS : IsLeast (Recovery.durations L D 0 0 0 0) S)
    (hT : IsLeast (Ramp.durations L.free D 0 0) T) : T ≤ S ∧ S ≤ T + 2 * max L.aMax (-L.aMin) / L.j :=
  least_near L rfl hS hT (by simpa using hT)

/-- **The limit:** where the least time without a jerk limit does not jump, the least times under a growing jerk limit
go to it. -/
theorem tends {V A v0 vf : ℝ} (hV : 0 < V) (hA : 0 < A) (h0 : v0 ∈ Icc (-V) V) (hf : vf ∈ Icc (-V) V) {S : ℝ → ℝ}
    (hS : ∀ J, ∀ hJ : 0 < J, IsLeast (Recovery.durations (.symmetric V A J hV hA hJ) D v0 0 vf 0) (S J))
    (hc : ContinuousAt (fun d => Ramp.tStar (.symmetric V A hV hA) d v0 vf) D) :
    Filter.Tendsto S Filter.atTop (nhds (Ramp.tStar (.symmetric V A hV hA) D v0 vf)) := by
  have zero : Filter.Tendsto (fun J : ℝ => 2 * A / J) Filter.atTop (nhds 0) :=
    Filter.Tendsto.const_div_atTop Filter.tendsto_id _
  have way : Filter.Tendsto (fun J : ℝ => D - (v0 + vf) / 2 * (2 * A / J)) Filter.atTop (nhds D) := by
    simpa using tendsto_const_nhds.sub (zero.const_mul ((v0 + vf) / 2))
  have high := (hc.tendsto.comp way).add zero
  rw [add_zero] at high
  have near : ∀ J, 0 < J → Ramp.tStar (.symmetric V A hV hA) D v0 vf ≤ S J ∧
      S J ≤ Ramp.tStar (.symmetric V A hV hA) (D - (v0 + vf) / 2 * (2 * A / J)) v0 vf + 2 * A / J := fun J hJ => by
    refine least_near (.symmetric V A J hV hA hJ) ?_ (hS J hJ) ?_ ?_
    · simp [Recovery.Limits.symmetric]
    · rw [Recovery.Limits.free_symmetric]; exact Ramp.fastest_isLeast h0 hf
    · rw [Recovery.Limits.free_symmetric]; exact Ramp.fastest_isLeast h0 hf
  refine tendsto_of_tendsto_of_tendsto_of_le_of_le' tendsto_const_nhds high ?_ ?_
  · filter_upwards [Filter.eventually_gt_atTop 0] with J hJ using (near J hJ).1
  · filter_upwards [Filter.eventually_gt_atTop 0] with J hJ using (near J hJ).2

/-- **Where it jumps:** from the speed 1 to the speed 2 over 3/2, with the limits 3 on the speed and 1 on the
acceleration. Without a jerk limit 1 s is possible. With one no motion takes less than 5 s, however large it is. -/
theorem alone {J : ℝ} (hJ : 0 < J) :
    (1 : ℝ) ∈ Ramp.durations (.symmetric 3 1 (by norm_num) (by norm_num)) (3 / 2) 1 2 ∧
      ∀ S ∈ Recovery.durations (.symmetric 3 1 J (by norm_num) (by norm_num) hJ) (3 / 2) 1 0 2 0, 5 ≤ S := by
  constructor
  · refine ⟨fun s => 1 + s, ⟨by norm_num, by norm_num, by norm_num, fun s hs => ?_, fun r s _ h _ => ?_, ?_⟩⟩
    · simp only [Ramp.Limits.symmetric]; constructor <;> linarith [hs.1, hs.2]
    · simp only [Ramp.Limits.symmetric]; constructor <;> linarith
    · rw [intervalIntegral.integral_add (by simp) (by simp)]; norm_num
  · rintro S ⟨a, m⟩
    have k := m.moves
    have k1 := k.tMin_le
    have k2 := k.least_le
    have hS1 : (1 : ℝ) ≤ S := by
      simp only [Ramp.tMin, Recovery.Limits.free, Recovery.Limits.symmetric] at k1
      norm_num at k1
      exact k1
    -- In the time `S` a motion gets at least as far as the one that goes down first and then up.
    by_contra n
    push Not at n
    rcases eq_or_lt_of_le hS1 with e | gt
    · -- In 1 s the acceleration would have to be 1 from the start on, and it is 0 there.
      have hc : ContinuousOn a (Icc 0 S) := continuousOn_of_jerk hJ.le m.jerk
      have lt := integral_lt_integral_of_continuousOn_of_le_of_exists_lt (a := 0) (b := S) (by linarith) hc
        (continuousOn_const (c := (1 : ℝ))) (fun t ht => (m.acc_bound t ⟨ht.1.le, ht.2⟩).2)
        ⟨0, ⟨le_rfl, m.time_nonneg⟩, by rw [m.acc_start]; norm_num⟩
      have v := m.vel_end
      simp only [vel, velocity] at v
      simp only [intervalIntegral.integral_const, smul_eq_mul] at lt
      linarith
    · have low : Ramp.least (Recovery.Limits.free (.symmetric 3 1 J (by norm_num) (by norm_num) hJ)) 1 2 S =
          -(Ramp.area (Recovery.Limits.free (.symmetric 3 1 J (by norm_num) (by norm_num) hJ)).mirror (-1) (-2) S
            ((S - 3) / 2)) := by
        rw [Ramp.least, Ramp.most]
        congr 2
        simp only [Ramp.peak, Ramp.Limits.mirror, Recovery.Limits.free, Recovery.Limits.symmetric]
        rw [min_eq_right (by norm_num; linarith)]
        ring
      rw [low] at k2
      simp only [Ramp.area, Ramp.Limits.mirror, Recovery.Limits.free, Recovery.Limits.symmetric] at k2
      norm_num at k2
      nlinarith

/-- **To 5 s and not to 1 s:** the least times of this example under a growing jerk limit. -/
theorem alone_tends {S : ℝ → ℝ} (hS : ∀ J, ∀ hJ : 0 < J, IsLeast (Recovery.durations
    (.symmetric 3 1 J (by norm_num) (by norm_num) hJ) (3 / 2) 1 0 2 0) (S J)) :
    Filter.Tendsto S Filter.atTop (nhds 5) := by
  have zero (c : ℝ) : Filter.Tendsto (fun J : ℝ => c / J) Filter.atTop (nhds 0) :=
    Filter.Tendsto.const_div_atTop Filter.tendsto_id _
  have root : Filter.Tendsto (fun J : ℝ => √(1 + 3 / J)) Filter.atTop (nhds 1) := by
    simpa using ((zero 3).const_add 1).sqrt
  have high : Filter.Tendsto (fun J : ℝ => 2 * √(1 + 3 / J) + 3 + 2 / J) Filter.atTop (nhds 5) := by
    have := ((root.const_mul 2).add_const 3).add (zero 2)
    norm_num at this
    exact this
  refine tendsto_of_tendsto_of_tendsto_of_le_of_le' tendsto_const_nhds high ?_ ?_
  · filter_upwards [Filter.eventually_gt_atTop 0] with J hJ using (alone hJ).2 _ (hS J hJ).1
  · filter_upwards [Filter.eventually_ge_atTop 1] with J h1
    have hJ : 0 < J := by linarith
    have q0 : 0 < 3 / J := by positivity
    have q3 : 3 / J ≤ 3 := by rw [div_le_iff₀ hJ]; linarith
    have near := (least_near (.symmetric 3 1 J (by norm_num) (by norm_num) hJ) (δ := 2 / J)
      (by simp [Recovery.Limits.symmetric]) (hS J hJ)
      (by rw [Recovery.Limits.free_symmetric]
          exact Ramp.fastest_isLeast (by norm_num [Ramp.Limits.symmetric]) (by norm_num [Ramp.Limits.symmetric]))
      (by rw [Recovery.Limits.free_symmetric]
          exact Ramp.fastest_isLeast (by norm_num [Ramp.Limits.symmetric]) (by norm_num [Ramp.Limits.symmetric]))).2
    refine near.trans_eq ?_
    congr 1
    -- The way is `3 / J` shorter than the ramp, so the joint goes down to the speed `-√(1 + 3 / J)` and up again.
    have way : (3 / 2 : ℝ) - (1 + 2) / 2 * (2 / J) = 3 / 2 - 3 / J := by ring
    have direct : Ramp.direct (.symmetric 3 1 (by norm_num) (by norm_num)) 1 2 = 3 / 2 := by
      norm_num [Ramp.direct, Ramp.tMin, Ramp.Limits.symmetric]
    have level : Ramp.level (Ramp.Limits.symmetric 3 1 (by norm_num) (by norm_num)).mirror (-(3 / 2 - 3 / J))
        (-1) (-2) =
        1 + 3 / J := by
      simp only [Ramp.level, Ramp.Limits.mirror, Ramp.Limits.symmetric]; ring
    have r0 : 0 < √(1 + 3 / J) := Real.sqrt_pos.mpr (by linarith)
    have r3 : √(1 + 3 / J) ≤ 3 := Real.sqrt_le_iff.mpr ⟨by norm_num, by linarith⟩
    have sq := Real.sq_sqrt (show 0 ≤ 1 + 3 / J by linarith)
    rw [way, Ramp.tStar, direct, ite_eq_right (by linarith), ite_eq_right (by linarith), Ramp.reach, level]
    simp only [Ramp.Limits.mirror, Ramp.Limits.symmetric, neg_neg, min_eq_right r3]
    rw [div_eq_iff r0.ne']
    nlinarith

/-! ### The phases -/

/-- **One parabola.** Up from the speed `v` to `w` and down to `f`, with both accelerations held at `A`, `e = 1 / J`.
The change by `w - v` takes `(w - v) / A + A * e` at the mean speed of its ends. -/
theorem way_held {A e v f w : ℝ} (hA : A ≠ 0) :
    A * ((v + w) / 2 * ((w - v) / A + A * e) + (w + f) / 2 * ((w - f) / A + A * e)) =
      w ^ 2 + A ^ 2 * e * w - (v ^ 2 + f ^ 2) / 2 + A ^ 2 * e * (v + f) / 2 := by
  field_simp; ring

/-- With ramps of the length 0 it is the way of `Ramp`, in the time of its two ramps. -/
theorem way_free {V A v f w : ℝ} (hV : 0 < V) (hA : 0 < A) :
    (v + w) / 2 * ((w - v) / A + A * 0) + (w + f) / 2 * ((w - f) / A + A * 0) =
      Ramp.area (.symmetric V A hV hA) v f ((w - v) / A + (w - f) / A) w := by
  simp only [Ramp.area, Ramp.Limits.symmetric]
  field_simp; ring

end Trajectories.OneIdea
