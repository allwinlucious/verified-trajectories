/-
spec/limits-and-durations.md, section 1, with a jerk limit: the motion that goes furthest in a given time when
the limits differ by direction. The jerk limit is `1` here; `DirectionalClosed` scales it.

The speed stays in `[lo, V]` and the acceleration in `[-N, P]`. The end states are `(v, a)` and `(w, f)`. The
falling acceleration starts at `p` and ends at `-z`, the holds at `P` and `-N` last `h` and `k`, and the cruise
at `V` lasts `c`.

- `Phases.motion`: the acceleration `profile` of such phases is a motion within all the limits and covers `area`.
- `Upper.greatest`: no motion of the same duration goes further.
- `Domain.upper`: there is such a contact whenever the end states can be joined in that time.
- `first_contact`: the least duration over `D` is that of such a contact; `nearby`: a motion that touches
  neither envelope has neighbours of every duration close to its own.
-/
import Trajectories.Directional

namespace Trajectories.PositionJerkGeneral1D

open Set
noncomputable section

variable {v a w f T p z h k c : ℝ}

/-! ### The distance of a contact -/

def base (v a : ℝ) := v - a^2/2
def offset (v a : ℝ) := base v a * a + a^3/6
def gain (p h : ℝ) := p^2 + p*h

def area (v a w f p z h k c : ℝ) :=
  let m := base v a + gain p h
  ((m + base v a)*(2*p+h) + (m + base w f)*(2*z+k))/2 + m*c -
    offset v a + offset w f

/-! ### Phase count -/

/-- `a` has constant jerk, at most `J` in size, between consecutive times of `S ∪ {0, T}`: on every stretch of
`[0, T]` with no point of `S` inside it, `a` is affine. So `a` has at most `S.card + 1` phases. -/
def Phased (S : Finset ℝ) (J T : ℝ) (a : ℝ → ℝ) : Prop :=
  ∀ u v, 0 ≤ u → u ≤ v → v ≤ T → (∀ x ∈ S, x ∉ Ioo u v) →
    ∃ c m : ℝ, |m| ≤ J ∧ ∀ s ∈ Icc u v, a s = c + m*s

/-- The times at which the acceleration of a contact changes its jerk. -/
def breaks (a f T p z h c : ℝ) : Finset ℝ :=
  {p-a, 2*p+h-a-p, 2*p+h-a, 2*p+h-a+c, 2*p+h-a+c+z, T-f-z}

theorem breaks_card (a f T p z h c : ℝ) : (breaks a f T p z h c).card ≤ 6 := by
  unfold breaks
  refine (Finset.card_insert_le _ _).trans (Nat.succ_le_succ ?_)
  refine (Finset.card_insert_le _ _).trans (Nat.succ_le_succ ?_)
  refine (Finset.card_insert_le _ _).trans (Nat.succ_le_succ ?_)
  refine (Finset.card_insert_le _ _).trans (Nat.succ_le_succ ?_)
  refine (Finset.card_insert_le _ _).trans (Nat.succ_le_succ ?_)
  simp

/-- Adding times keeps the phases. -/
theorem Phased.mono {S R : Finset ℝ} {J : ℝ} {g : ℝ → ℝ} (h : Phased S J T g) (sub : S ⊆ R) :
    Phased R J T g :=
  fun u v u0 uv vT free => h u v u0 uv vT fun x hx => free x (sub hx)

end
end Trajectories.PositionJerkGeneral1D

namespace Trajectories.Directional

open MeasureTheory intervalIntegral Set PositionJerk1D Filter Topology
open PositionJerkState1D (vel)
open PositionJerkGeneral1D (base offset gain area Phased breaks breaks_card)
open Recovery (Jerk)

noncomputable section

variable {D v a w f lo V P N T p z h k c m : ℝ}

/-- A motion at jerk limit `1` from `(v, a)` to `(w, f)` over the distance `D`, with the speed in `[lo, V]` and
the acceleration in `[-N, P]`. -/
structure UnitMotion (D v a w f lo V P N T : ℝ) (g : ℝ → ℝ) : Prop where
  time_nonneg : 0 ≤ T
  acc_start : g 0 = a
  acc_end : g T = f
  jerk : Jerk 1 T g
  acc_bound : ∀ t ∈ Icc 0 T, -N ≤ g t ∧ g t ≤ P
  vel_bound : ∀ t ∈ Icc 0 T, lo ≤ vel v g t ∧ vel v g t ≤ V
  vel_end : vel v g T = w
  displacement : (∫ t in (0)..T, vel v g t) = D

/-- A state from which the limits can be kept: the acceleration is in `[-N, P]`, and the speed is in `[lo, V]`
now and after the acceleration has been taken off at full jerk. For a target `(w, f)` it is read backwards in
time, `Safe lo V N P w (-f)`. -/
def Safe (lo V P N v a : ℝ) : Prop :=
  -N ≤ a ∧ a ≤ P ∧ lo ≤ v ∧ v ≤ V ∧ lo ≤ v + a*|a|/2 ∧ v + a*|a|/2 ≤ V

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

/-- `D` is the distance of an envelope contact of duration `T`. -/
def Upper (D v a w f V P N T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V P N T p z h k c ∧ D = area v a w f p z h k c

/-- The acceleration of an envelope contact: the falling line starts at time `b` minus its first value and is
split at zero by a cruise of length `c`. -/
def profile (a f P N T b c t : ℝ) :=
  max (max (-N) (f - (T-t)))
    (min (min P (a+t)) (max (b-t) (min 0 (b+c-t))))

private lemma lip (b : ℝ) (s t : ℝ) :
    |profile a f P N T b c t - profile a f P N T b c s| ≤ 1 * |t-s| := by
  unfold profile
  rw [one_mul]
  have sub (x : ℝ) : |x-t-(x-s)| ≤ |t-s| := by rw [sub_sub_sub_cancel_left, abs_sub_comm]
  repeat' first
    | apply (abs_max_sub_max_le_max ..).trans; apply max_le
    | apply (abs_min_sub_min_le_max ..).trans; apply max_le
    | exact sub _
    | simp only [sub_self, abs_zero]; exact abs_nonneg _
  · rw [show f-(T-t)-(f-(T-s)) = t-s by ring]
  · rw [add_sub_add_left_eq_sub]

private lemma segment {g : ℝ → ℝ} (hg : Continuous g) {s t u j x : ℝ}
    (hst : s ≤ t) (hx : vel v g s = x)
    (eq : ∀ r ∈ Icc s t, g r = u + j*(r-s)) :
    vel v g t = x + u*(t-s) + j*(t-s)^2/2 ∧
    (∫ r in s..t, vel v g r) = x*(t-s) + u*(t-s)^2/2 + j*(t-s)^3/6 ∧
    ∀ r ∈ Icc s t, vel v g r = x + u*(r-s) + j*(r-s)^2/2 := by
  have int (n : ℕ) (r : ℝ) :
      (∫ y in s..r, (y-s)^n) = (r-s)^(n+1)/(n+1) := by
    rw [integral_comp_sub_right (fun y : ℝ => y^n), integral_pow]
    simp
  have val (r) (hr : r ∈ Icc s t) : vel v g r = x + u*(r-s) + j*(r-s)^2/2 := by
    have e : (∫ y in s..r, g y) = ∫ y in s..r, u + j*(y-s)^1 :=
      integral_congr fun y hy => by rw [pow_one]; exact eq _ (Icc_subset_Icc le_rfl hr.2
        (uIcc_of_le hr.1 ▸ hy))
    unfold vel velocity at hx ⊢
    rw [← integral_add_adjacent_intervals (hg.intervalIntegrable 0 s) (hg.intervalIntegrable s r),
      ← add_assoc, hx, e, integral_add intervalIntegrable_const
        ((by fun_prop : Continuous fun y : ℝ => j*(y-s)^1).intervalIntegrable _ _),
      intervalIntegral.integral_const, intervalIntegral.integral_const_mul, int, smul_eq_mul]
    norm_num
    ring
  refine ⟨val t ⟨hst, le_rfl⟩, ?_, val⟩
  have e : (∫ r in s..t, vel v g r) = ∫ r in s..t, (x + u*(r-s)^1) + j/2*(r-s)^2 :=
    integral_congr fun y hy => by rw [val _ (uIcc_of_le hst ▸ hy)]; ring
  rw [e, integral_add ((by fun_prop : Continuous fun y : ℝ => x+u*(y-s)^1).intervalIntegrable _ _)
      ((by fun_prop : Continuous fun y : ℝ => j/2*(y-s)^2).intervalIntegrable _ _),
    integral_add intervalIntegrable_const
      ((by fun_prop : Continuous fun y : ℝ => u*(y-s)^1).intervalIntegrable _ _),
    intervalIntegral.integral_const, smul_eq_mul, intervalIntegral.integral_const_mul,
    intervalIntegral.integral_const_mul, int, int]
  norm_num
  ring

private lemma pieces (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P)
    (hp : Phases a f P N T p z h k c) {q : ℝ} (hq : -z ≤ q ∧ q ≤ p ∧ (c = 0 ∨ q = 0)) :
    let b := 2*p+h-a
    let g := profile a f P N T b c
    (∀ t ∈ Icc 0 (p-a), g t = a+t) ∧
    (∀ t ∈ Icc (p-a) (b-p), g t = p) ∧
    (∀ t ∈ Icc (b-p) (b-q), g t = b-t) ∧
    (∀ t ∈ Icc (b-q) (b+c-q), g t = q) ∧
    (∀ t ∈ Icc (b+c-q) (b+c+z), g t = b+c-t) ∧
    (∀ t ∈ Icc (b+c+z) (T-f-z), g t = -z) ∧
    (∀ t ∈ Icc (T-f-z) T, g t = f-(T-t)) := by
  unfold Phases at hp
  simp only [profile, mem_Icc, max_def, min_def]
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> intro t ht <;> grind

private lemma vel_cont {g : ℝ → ℝ} (hg : Continuous g) : Continuous (vel v g) :=
  continuous_const.add (continuous_primitive (hg.intervalIntegrable) 0)

/-- A speed that is within `[lo, V]` at both ends and wherever the acceleration is zero stays within it. -/
private lemma speed {g : ℝ → ℝ} (hg : Continuous g) (ht : 0 ≤ T)
    (hv : lo ≤ v ∧ v ≤ V) (hw : lo ≤ vel v g T ∧ vel v g T ≤ V)
    (hz : ∀ t ∈ Icc 0 T, g t = 0 → lo ≤ vel v g t ∧ vel v g t ≤ V) :
    ∀ t ∈ Icc 0 T, lo ≤ vel v g t ∧ vel v g t ≤ V := by
  have he {t} (h : t ∈ Icc 0 T) (e : IsExtrOn (vel v g) (Icc 0 T) t) :
      lo ≤ vel v g t ∧ vel v g t ≤ V := by
    rcases h.1.eq_or_lt with rfl | hl
    · simpa [vel, velocity] using hv
    rcases h.2.eq_or_lt with rfl | hr
    · exact hw
    apply hz t h
    apply (e.isLocalExtr (Icc_mem_nhds hl hr)).hasDerivAt_eq_zero
    exact (integral_hasDerivAt_right (hg.intervalIntegrable 0 t)
      (hg.stronglyMeasurableAtFilter _ _) hg.continuousAt).const_add v
  obtain ⟨s, hs, hmin⟩ := isCompact_Icc.exists_isMinOn (nonempty_Icc.mpr ht)
    (vel_cont (v := v) hg).continuousOn
  obtain ⟨r, hr, hmax⟩ := isCompact_Icc.exists_isMaxOn (nonempty_Icc.mpr ht)
    (vel_cont (v := v) hg).continuousOn
  exact fun _ h => ⟨(he hs (.inl hmin)).1.trans (hmin h), (hmax h).trans (he hr (.inr hmax)).2⟩

/-- With a nonpositive acceleration, the speed at acceleration zero is the settled one. -/
private lemma low (hs : Safe lo V P N v a) (ha : a ≤ 0) : lo ≤ base v a ∧ base v a ≤ V := by
  have h1 := hs.2.2.2.2.1
  have h2 := hs.2.2.2.2.2
  rw [abs_of_nonpos ha] at h1 h2
  unfold base
  constructor <;> nlinarith

private lemma within_of_eq {x y : ℝ} (e : x = y) (hy : lo ≤ y ∧ y ≤ V) : lo ≤ x ∧ x ≤ V := by
  rw [e]; exact hy

set_option maxHeartbeats 1200000 in
private lemma integrate (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P)
    (hp : Phases a f P N T p z h k c)
    (hl : m = base v a + gain p h) (hr : m = base w f + gain z k) :
    let g := profile a f P N T (2*p+h-a) c
    vel v g T = w ∧ (∫ t in (0)..T, vel v g t) = area v a w f p z h k c ∧
    (c ≠ 0 → ∀ t ∈ Icc (2*p+h-a) (2*p+h-a+c), vel v g t = m) ∧
    (Safe lo V P N v a → Safe lo V N P w (-f) → (p ≤ 0 ∨ z ≤ 0 ∨ m ≤ V) →
      ∀ t ∈ Icc 0 T, lo ≤ vel v g t ∧ vel v g t ≤ V) := by
  have hp' := hp
  obtain ⟨ap, fz, pz, _, _, hh, hk, hc, ph, zk, cp, time⟩ := hp
  -- Without a cruise the split can be at p, even when the falling line never crosses zero.
  obtain ⟨q, hq⟩ : ∃ q, -z ≤ q ∧ q ≤ p ∧ (c = 0 ∨ q = 0) := by
    rcases cp with e | ⟨l, r⟩
    · exact ⟨p, by linarith, le_rfl, .inl e⟩
    · exact ⟨0, by linarith, l, .inr rfl⟩
  let b := 2*p+h-a
  let g := profile a f P N T b c
  have hg : Continuous g := by unfold g profile; fun_prop
  obtain ⟨e₁, e₂, e₃, e₄, e₅, e₆, e₇⟩ := pieces ha hf hp' hq
  have b1 : 0 ≤ p-a := by linarith
  have b2 : p-a ≤ b-p := by unfold b; linarith
  have b3 : b-p ≤ b-q := by linarith [hq.2.1]
  have b4 : b-q ≤ b+c-q := by linarith
  have b5 : b+c-q ≤ b+c+z := by linarith [hq.1]
  have bk : T-f-z = b+c+z+k := by unfold b; linarith
  have b6 : b+c+z ≤ T-f-z := by linarith
  have b7 : T-f-z ≤ T := by linarith
  have bt : 0 ≤ T := by linarith
  unfold gain base at hl hr
  obtain ⟨y₁, d₁, u₁⟩ := segment (v := v) hg b1 (by simp [vel, velocity] : vel v g 0 = v)
    (u := a) (j := 1) (fun t ht => by rw [show g t = _ from e₁ t ht]; ring)
  obtain ⟨y₂, d₂, u₂⟩ := segment hg b2 y₁ (u := p) (j := 0)
    (fun t ht => by rw [show g t = _ from e₂ t ht]; ring)
  have s₂ : vel v g (b-p) = m - p^2/2 := by rw [y₂, hl]; unfold b; ring
  obtain ⟨y₃, d₃, u₃⟩ := segment hg b3 s₂ (u := p) (j := -1)
    (fun t ht => by rw [show g t = _ from e₃ t ht]; unfold b; ring)
  have s₃ : vel v g (b-q) = m - q^2/2 := by rw [y₃]; ring
  obtain ⟨y₄, d₄, u₄⟩ := segment hg b4 s₃ (u := q) (j := 0)
    (fun t ht => by rw [show g t = _ from e₄ t ht]; ring)
  have s₄ : vel v g (b+c-q) = m - q^2/2 := by rw [y₄]; rcases hq.2.2 with e|e <;> rw [e] <;> ring
  obtain ⟨y₅, d₅, u₅⟩ := segment hg b5 s₄ (u := q) (j := -1)
    (fun t ht => by rw [show g t = _ from e₅ t ht]; unfold b; ring)
  have s₅ : vel v g (b+c+z) = m - z^2/2 := by rw [y₅]; ring
  obtain ⟨y₆, d₆, u₆⟩ := segment hg b6 s₅ (u := -z) (j := 0)
    (fun t ht => by rw [show g t = _ from e₆ t ht]; ring)
  have s₆ : vel v g (T-f-z) = base w f + z^2/2 := by rw [y₆, hr, bk]; unfold base; ring
  obtain ⟨y₇, d₇, u₇⟩ := segment hg b7 s₆ (u := -z) (j := 1)
    (fun t ht => by rw [show g t = _ from e₇ t ht]; ring)
  have last : vel v g T = w := by rw [y₇]; unfold base; ring
  refine ⟨last, ?_, ?_, ?_⟩
  · have hi := (vel_cont (v := v) hg).intervalIntegrable (μ := volume)
    change (∫ t in (0)..T, vel v g t) = _
    rw [← integral_add_adjacent_intervals (hi 0 (T-f-z)) (hi _ T),
      ← integral_add_adjacent_intervals (hi 0 (b+c+z)) (hi _ (T-f-z)),
      ← integral_add_adjacent_intervals (hi 0 (b+c-q)) (hi _ (b+c+z)),
      ← integral_add_adjacent_intervals (hi 0 (b-q)) (hi _ (b+c-q)),
      ← integral_add_adjacent_intervals (hi 0 (b-p)) (hi _ (b-q)),
      ← integral_add_adjacent_intervals (hi 0 (p-a)) (hi _ (b-p)), d₁, d₂, d₃, d₄, d₅, d₆, d₇]
    unfold area gain offset base
    rw [← hl, show b-p-(p-a) = h by unfold b; ring, show b-q-(b-p) = p-q by ring,
      show b+c-q-(b-q) = c by ring, show b+c+z-(b+c-q) = z+q by ring,
      show T-f-z-(b+c+z) = k by rw [bk]; ring, show T-(T-f-z) = f+z by ring]
    have cq : c*q = 0 := mul_eq_zero.mpr hq.2.2
    linear_combination -(h/2)*hl + (k/2)*hr + ((c-q)/2)*cq
  · intro hn t ht
    have eq := hq.2.2.resolve_left hn
    rw [eq, sub_zero, sub_zero] at u₄
    rw [u₄ t ht]; ring
  intro hv hw cap
  have endT : lo ≤ vel v g T ∧ vel v g T ≤ V := within_of_eq last ⟨hw.2.2.1, hw.2.2.2.1⟩
  apply speed hg bt ⟨hv.2.2.1, hv.2.2.2.1⟩ endT
  have peak (l : 0 ≤ p) (r : 0 ≤ z) : lo ≤ m ∧ m ≤ V := by
    have below : lo ≤ m := by
      rcases le_total a 0 with e|e
      · have ll := (low hv e).1
        unfold base at ll
        nlinarith only [hl, ll, sq_nonneg p, mul_nonneg l hh]
      · nlinarith only [hl, ap, e, hv.2.2.1, mul_nonneg l hh]
    refine ⟨below, ?_⟩
    rcases cap with e|e|e
    · rw [le_antisymm e l] at hl
      nlinarith only [hl, hv.2.2.2.1, sq_nonneg a]
    · rw [le_antisymm e r] at hr
      nlinarith only [hr, hw.2.2.2.1, sq_nonneg f]
    · exact e
  intro t ht zero
  change g t = 0 at zero
  have right : 0 ≤ f → lo ≤ base w f ∧ base w f ≤ V := fun e => by
    simpa [base] using low hw (neg_nonpos.mpr e)
  rcases le_total t (p-a) with e|l
  · have eq : a+t = 0 := (e₁ t ⟨ht.1, e⟩).symm.trans zero
    rw [u₁ t ⟨ht.1, e⟩, show t = -a by linarith]
    exact within_of_eq (by unfold base; ring) (low hv (by linarith [ht.1]))
  rcases le_total t (b-p) with e|l'
  · have eq : p = 0 := (e₂ t ⟨l, e⟩).symm.trans zero
    rw [u₂ t ⟨l, e⟩, eq]
    exact within_of_eq (by unfold base; ring) (low hv (by linarith))
  rcases le_total t (b-q) with e|l
  · have eq : b-t = 0 := (e₃ t ⟨l', e⟩).symm.trans zero
    rw [u₃ t ⟨l', e⟩, show t = b by linarith]
    exact within_of_eq (by ring) (peak (by linarith) (by linarith [hq.1]))
  rcases le_total t (b+c-q) with e|l'
  · have eq : q = 0 := (e₄ t ⟨l, e⟩).symm.trans zero
    rw [u₄ t ⟨l, e⟩, eq]
    exact within_of_eq (by ring) (peak (by linarith [hq.2.1]) (by linarith [hq.1]))
  rcases le_total t (b+c+z) with e|l
  · have eq : b+c-t = 0 := (e₅ t ⟨l', e⟩).symm.trans zero
    rw [u₅ t ⟨l', e⟩, show t = b+c by linarith]
    exact within_of_eq (by ring) (peak (by linarith [hq.2.1]) (by linarith))
  rcases le_total t (T-f-z) with e|l'
  · have eq : -z = 0 := (e₆ t ⟨l, e⟩).symm.trans zero
    rw [u₆ t ⟨l, e⟩, show z = 0 by linarith]
    exact within_of_eq (by ring) (peak (by linarith) (by linarith))
  have eq : f-(T-t) = 0 := (e₇ t ⟨l', ht.2⟩).symm.trans zero
  rw [u₇ t ⟨l', ht.2⟩, show t = T-f by linarith]
  exact within_of_eq (by ring) (right (by linarith [ht.2]))

/-- The least and the greatest acceleration at time `t` of anything that joins `a` to `f` in the time `T`. -/
def lowest (a f N T t : ℝ) : ℝ := max (-N) (max (a - t) (f - (T - t)))

/-- See `lowest`. -/
def highest (a f P T t : ℝ) : ℝ := min P (min (a + t) (f + (T - t)))

/-- The acceleration of a motion lies between the two envelopes. -/
theorem UnitMotion.between {g : ℝ → ℝ} (hu : UnitMotion D v a w f lo V P N T g) (t : ℝ)
    (e : t ∈ Icc 0 T) : lowest a f N T t ≤ g t ∧ g t ≤ highest a f P T t := by
  have l := hu.jerk 0 ⟨le_rfl, hu.time_nonneg⟩ t e
  have r := hu.jerk T ⟨hu.time_nonneg, le_rfl⟩ t e
  rw [hu.acc_start, one_mul, sub_zero, abs_of_nonneg e.1, abs_le] at l
  rw [hu.acc_end, one_mul, abs_of_nonpos (sub_nonpos.mpr e.2), abs_le] at r
  have i := hu.acc_bound t e
  simp only [lowest, highest, max_le_iff, le_min_iff]
  refine ⟨⟨?_, ?_, ?_⟩, ?_, ?_, ?_⟩ <;> linarith [l.1, l.2, r.1, r.2, i.1, i.2]

private lemma dominates {g u : ℝ → ℝ} (hu : UnitMotion D v a w f lo V P N T u)
    (hg : Continuous g) {l r B : ℝ} (hl : 0 ≤ l) (hr : r ≤ T)
    (left : vel v u l ≤ vel v g l) (right : vel v u r ≤ vel v g r)
    (eq : ∀ t ∈ Icc l r, g t = max (max (-N) (f-(T-t))) (min (min P (a+t)) (B-t))) :
    ∀ t ∈ Icc l r, vel v u t ≤ vel v g t := by
  intro t ht
  have ht' : t ∈ Icc 0 T := Icc_subset_Icc hl hr ht
  have hu' := continuousOn_of_jerk zero_le_one hu.jerk
  have diff (s t) (hs : 0 ≤ s) (hst : s ≤ t) (ht : t ≤ T) :
      vel v u t - vel v g t = vel v u s - vel v g s +
        ((∫ x in s..t, u x) - ∫ x in s..t, g x) := by
    unfold vel velocity
    rw [← integral_add_adjacent_intervals (integrableOn_segment hu' le_rfl hs (hst.trans ht))
      (integrableOn_segment hu' hs hst ht),
      ← integral_add_adjacent_intervals (hg.intervalIntegrable 0 s) (hg.intervalIntegrable s t)]
    ring
  -- The sign relative to the falling line decides which endpoint to integrate from.
  rcases le_total (u t) (B-t) with e|e
  · have cmp : (∫ x in l..t, u x) ≤ ∫ x in l..t, g x := by
      apply integral_mono_on ht.1 (integrableOn_segment hu' hl ht.1 ht'.2) (hg.intervalIntegrable _ _)
      intro x hx
      have hx' : x ∈ Icc 0 T := Icc_subset_Icc hl ht'.2 hx
      have i := hu.jerk 0 ⟨le_rfl, hu.time_nonneg⟩ x hx'
      have j := hu.jerk t ht' x hx'
      rw [hu.acc_start, one_mul, sub_zero, abs_of_nonneg hx'.1, abs_le] at i
      rw [one_mul, abs_of_nonpos (sub_nonpos.mpr hx.2), abs_le] at j
      rw [eq x ⟨hx.1, hx.2.trans ht.2⟩]
      exact le_max_of_le_right (le_min (le_min (hu.acc_bound x hx').2
        (by linarith [i.2])) (by linarith [j.2]))
    linarith [diff l t hl ht.1 ht'.2]
  · have cmp : (∫ x in t..r, g x) ≤ ∫ x in t..r, u x := by
      apply integral_mono_on ht.2 (hg.intervalIntegrable _ _) (integrableOn_segment hu' ht'.1 ht.2 hr)
      intro x hx
      have hx' : x ∈ Icc 0 T := Icc_subset_Icc ht'.1 hr hx
      have i := hu.jerk T ⟨hu.time_nonneg, le_rfl⟩ x hx'
      have j := hu.jerk t ht' x hx'
      rw [hu.acc_end, one_mul, abs_of_nonpos (sub_nonpos.mpr hx'.2), abs_le] at i
      rw [one_mul, abs_of_nonneg (sub_nonneg.mpr hx.1), abs_le] at j
      rw [eq x ⟨ht.1.trans hx.1, hx.2⟩]
      exact max_le (max_le (hu.acc_bound x hx').1 (by linarith [i.1]))
        (min_le_of_right_le (by linarith [j.1]))
    linarith [diff t r ht'.1 ht.2 hr]

/-- **A motion from its phases:** `profile` covers exactly `area` within all the limits when its peak speed is
within the speed limit. The cruise need not be at the speed limit. -/
theorem Phases.motion (hp : Phases a f P N T p z h k c)
    (hr : base v a + gain p h = base w f + gain z k)
    (cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    UnitMotion (area v a w f p z h k c) v a w f lo V P N T (profile a f P N T (2*p+h-a) c) := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  obtain ⟨last, dist, _, bound⟩ := integrate (lo := lo) (V := V) ha hf hp rfl hr
  have ends : 0 ≤ T ∧ profile a f P N T (2*p+h-a) c 0 = a ∧ profile a f P N T (2*p+h-a) c T = f ∧
      ∀ t ∈ Icc 0 T, -N ≤ profile a f P N T (2*p+h-a) c t ∧
        profile a f P N T (2*p+h-a) c t ≤ P := by
    unfold Phases at hp
    simp only [profile, mem_Icc, min_def, max_def]
    refine ⟨?_, ?_, ?_, fun t ht => ?_⟩ <;> grind
  exact ⟨ends.1, ends.2.1, ends.2.2.1, fun s _ t _ => lip _ s t, ends.2.2.2, bound hv hw cap, last,
    dist⟩

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits. -/
theorem Fits.motion (fit : Fits v a w f V P N T p z h k c)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    UnitMotion (area v a w f p z h k c) v a w f lo V P N T (profile a f P N T (2*p+h-a) c) :=
  Phases.motion fit.1 fit.2.1 fit.2.2.2 hv hw

/-- **An envelope contact goes furthest:** no motion of the same duration covers more. -/
theorem Upper.greatest {U : ℝ} (hU : Upper U v a w f V P N T)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    IsGreatest {d | ∃ g, UnitMotion d v a w f lo V P N T g} U := by
  obtain ⟨p, z, h, k, c, fit, rfl⟩ := hU
  have motion := fit.motion hv hw
  have ht := motion.time_nonneg
  obtain ⟨hp, hr, hm, cap⟩ := fit
  let b := 2*p+h-a
  let g := profile a f P N T b c
  have hg : Continuous g := by unfold g profile; fun_prop
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  obtain ⟨last, dist, coast, _⟩ := integrate (lo := lo) (V := V) ha hf hp rfl hr
  refine ⟨⟨g, motion⟩, ?_⟩
  rintro D ⟨u, hu⟩
  rw [← hu.displacement, ← dist]
  have hc := continuousOn_of_jerk zero_le_one hu.jerk
  apply integral_mono_on ht ((continuousOn_const.add
    (continuousOn_velocity hc ht)).intervalIntegrable_of_Icc ht)
    ((vel_cont hg).intervalIntegrable _ _)
  have left : vel v u 0 ≤ vel v g 0 := by simp [vel, velocity]
  have right : vel v u T ≤ vel v g T := by rw [hu.vel_end, show vel v g T = w from last]
  by_cases cz : c = 0
  · apply dominates hu hg (B := b) le_rfl le_rfl left right
    intro t _
    simp [g, profile, cz]
  have bc : 0 ≤ b ∧ b+c ≤ T ∧ 0 ≤ c := by unfold b; unfold Phases at hp; grind
  have mid (t) (ht : t ∈ Icc b (b+c)) : vel v u t ≤ vel v g t :=
    ((hu.vel_bound t (Icc_subset_Icc bc.1 bc.2.1 ht)).2).trans_eq
      ((hm.resolve_left cz).symm.trans (coast cz t ht).symm)
  intro t ht
  rcases le_total t b with e|e
  · refine dominates hu hg (B := b) le_rfl (by linarith [bc.2.1, bc.2.2]) left
      (mid b ⟨le_rfl, le_add_of_nonneg_right bc.2.2⟩) ?_ t ⟨ht.1, e⟩
    intro s hs
    simp only [g, profile, max_eq_left ((min_le_left _ _).trans (sub_nonneg.mpr hs.2))]
  rcases le_total t (b+c) with r|r
  · exact mid t ⟨e, r⟩
  refine dominates hu hg (B := b+c) (add_nonneg bc.1 bc.2.2) le_rfl
    (mid _ ⟨le_add_of_nonneg_right bc.2.2, le_rfl⟩) right ?_ t ⟨r, ht.2⟩
  intro s hs
  simp only [g, profile, min_eq_right (sub_nonpos.mpr hs.1),
    max_eq_right (show b-s ≤ b+c-s by linarith [bc.2.2])]

/-! ### Phase count -/

/-- **The phases of a contact, written out:** between the times of `breaks` its jerk is constant. -/
theorem Fits.phased (fit : Fits v a w f V P N T p z h k c)
    (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f)) :
    Phased (breaks a f T p z h c) 1 T (profile a f P N T (2*p+h-a) c) := by
  obtain ⟨hp, -, -, -⟩ := fit
  let b := 2*p+h-a
  let g := profile a f P N T b c
  show Phased (breaks a f T p z h c) 1 T g
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have hp' := hp
  obtain ⟨-, -, pz, -, -, -, -, -, -, -, cp, -⟩ := hp
  have m1 : p-a ∈ breaks a f T p z h c := by unfold breaks; simp
  have m2 : b-p ∈ breaks a f T p z h c := by unfold breaks; simp [b]
  have m5 : b+c+z ∈ breaks a f T p z h c := by unfold breaks; simp [b]
  have m6 : T-f-z ∈ breaks a f T p z h c := by unfold breaks; simp
  obtain ⟨q, hq, m3, m4⟩ : ∃ q, (-z ≤ q ∧ q ≤ p ∧ (c = 0 ∨ q = 0)) ∧
      b-q ∈ breaks a f T p z h c ∧ b+c-q ∈ breaks a f T p z h c := by
    rcases cp with e | ⟨l, r⟩
    · refine ⟨p, ⟨by linarith, le_rfl, .inl e⟩, m2, ?_⟩
      rw [show b+c-p = b-p by rw [e, add_zero]]
      exact m2
    · refine ⟨0, ⟨by linarith, l, .inr rfl⟩, ?_, ?_⟩
      · rw [sub_zero]; unfold breaks; simp [b]
      · rw [sub_zero]; unfold breaks; simp [b]
  obtain ⟨e₁, e₂, e₃, e₄, e₅, e₆, e₇⟩ := pieces ha hf hp' hq
  intro x y x0 xy yT free
  have side (t : ℝ) (ht : t ∈ breaks a f T p z h c) : t ≤ x ∨ y ≤ t := by
    rcases le_or_gt t x with l | l
    · exact Or.inl l
    exact Or.inr (not_lt.mp fun r => free t ht ⟨l, r⟩)
  have sub {l r : ℝ} (hl : l ≤ x) (hr : y ≤ r) (s) (hs : s ∈ Icc x y) : s ∈ Icc l r :=
    ⟨hl.trans hs.1, hs.2.trans hr⟩
  have s1 := side (p-a) m1
  have s2 := side (b-p) m2
  have s3 := side (b-q) m3
  have s4 := side (b+c-q) m4
  have s5 := side (b+c+z) m5
  have s6 := side (T-f-z) m6
  rcases s1 with l1 | r1
  swap
  · exact ⟨a, 1, by simp, fun s hs => by
      rw [show g s = _ from e₁ s (sub x0 r1 s hs)]; ring⟩
  rcases s2 with l2 | r2
  swap
  · exact ⟨p, 0, by simp, fun s hs => by
      rw [show g s = _ from e₂ s (sub l1 r2 s hs)]; ring⟩
  rcases s3 with l3 | r3
  swap
  · exact ⟨b, -1, by simp, fun s hs => by
      rw [show g s = _ from e₃ s (sub l2 r3 s hs)]; ring⟩
  rcases s4 with l4 | r4
  swap
  · exact ⟨q, 0, by simp, fun s hs => by
      rw [show g s = _ from e₄ s (sub l3 r4 s hs)]; ring⟩
  rcases s5 with l5 | r5
  swap
  · exact ⟨b+c, -1, by simp, fun s hs => by
      rw [show g s = _ from e₅ s (sub l4 r5 s hs)]; ring⟩
  rcases s6 with l6 | r6
  swap
  · exact ⟨-z, 0, by simp, fun s hs => by
      rw [show g s = _ from e₆ s (sub l5 r6 s hs)]; ring⟩
  exact ⟨f-T, 1, by simp, fun s hs => by
    rw [show g s = _ from e₇ s (sub l6 yT s hs)]; ring⟩

/-! ### When the end states can be joined -/

/-- The end states can be joined in the time `T`: the time has room for the change of acceleration, and the
change of speed lies between what the lowest and the highest accelerations give. -/
def Domain (v a w f P N T : ℝ) : Prop :=
  |f-a| ≤ T ∧ (∫ t in (0)..T, lowest a f N T t) ≤ w-v ∧
    w-v ≤ ∫ t in (0)..T, highest a f P T t

/-- A motion joins its end states. -/
theorem UnitMotion.domain {g : ℝ → ℝ} (hu : UnitMotion D v a w f lo V P N T g) :
    Domain v a w f P N T := by
  have hT := hu.time_nonneg
  have dur := hu.jerk 0 ⟨le_rfl, hT⟩ T ⟨hT, le_rfl⟩
  rw [hu.acc_start, hu.acc_end, one_mul, sub_zero, abs_of_nonneg hT] at dur
  have cg := continuousOn_of_jerk zero_le_one hu.jerk
  have ig : IntervalIntegrable g volume 0 T := integrableOn_segment cg le_rfl hT le_rfl
  have change : (∫ t in (0)..T, g t) = w - v := by
    have e := hu.vel_end
    unfold vel velocity at e
    linarith
  have cl : Continuous (lowest a f N T) := by unfold lowest; fun_prop
  have ch : Continuous (highest a f P T) := by unfold highest; fun_prop
  refine ⟨dur, ?_, ?_⟩
  · rw [← change]
    exact integral_mono_on hT (cl.intervalIntegrable _ _) ig fun t ht => (hu.between t ht).1
  · rw [← change]
    exact integral_mono_on hT ig (ch.intervalIntegrable _ _) fun t ht => (hu.between t ht).2

/-- The acceleration of a contact lies between the two envelopes. -/
private lemma profile_between (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P)
    (hp : Phases a f P N T p z h k c) (t : ℝ) (ht : t ∈ Icc 0 T) :
    lowest a f N T t ≤ profile a f P N T (2*p+h-a) c t ∧
      profile a f P N T (2*p+h-a) c t ≤ highest a f P T t := by
  unfold Phases at hp
  rw [mem_Icc] at ht
  simp only [profile, lowest, highest, max_def, min_def]
  grind

/-- Phases that join the end speeds show that the end states can be joined in their time. -/
theorem Phases.domain (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P)
    (hp : Phases a f P N T p z h k c) (eq : base v a + gain p h = base w f + gain z k) :
    Domain v a w f P N T := by
  have last := (integrate (lo := 0) (V := 0) (v := v) (w := w) ha hf hp rfl eq).1
  have hp' := hp
  obtain ⟨ap, fz, pz, _, _, hh, hk, hc, _, _, _, time⟩ := hp
  have hT : 0 ≤ T := by linarith
  have dur : |f - a| ≤ T := by rw [abs_le]; constructor <;> linarith
  have cg : Continuous (profile a f P N T (2*p+h-a) c) := by unfold profile; fun_prop
  have change : (∫ t in (0)..T, profile a f P N T (2*p+h-a) c t) = w - v := by
    have e : v + ∫ t in (0)..T, profile a f P N T (2*p+h-a) c t = w := last
    linarith
  have cl : Continuous (lowest a f N T) := by unfold lowest; fun_prop
  have ch : Continuous (highest a f P T) := by unfold highest; fun_prop
  refine ⟨dur, ?_, ?_⟩
  · rw [← change]
    exact integral_mono_on hT (cl.intervalIntegrable _ _) (cg.intervalIntegrable _ _)
      fun t ht => (profile_between ha hf hp' t ht).1
  · rw [← change]
    exact integral_mono_on hT (cg.intervalIntegrable _ _) (ch.intervalIntegrable _ _)
      fun t ht => (profile_between ha hf hp' t ht).2

/-! ### The mirror and mixtures -/

/-- Negating a motion gives a motion of the mirrored axis: the limits change places. -/
theorem UnitMotion.mirror {g : ℝ → ℝ} (hu : UnitMotion D v a w f lo V P N T g) :
    UnitMotion (-D) (-v) (-a) (-w) (-f) (-V) (-lo) N P T (fun t => -g t) := by
  have hv (t) : vel (-v) (fun s => -g s) t = -vel v g t := by
    simp [vel, velocity, add_comm]
  refine ⟨hu.time_nonneg, by rw [hu.acc_start], by rw [hu.acc_end], Recovery.jerk_neg hu.jerk,
    fun t ht => ?_, fun t ht => ?_, by rw [hv, hu.vel_end], ?_⟩
  · have b := hu.acc_bound t ht
    exact ⟨by linarith [b.2], by linarith [b.1]⟩
  · have b := hu.vel_bound t ht
    rw [hv]
    exact ⟨by linarith [b.2], by linarith [b.1]⟩
  · simp_rw [hv, intervalIntegral.integral_neg, hu.displacement]

/-- The mirror of a safe state is safe for the mirrored axis. -/
theorem safe_neg (hs : Safe lo V P N v a) : Safe (-V) (-lo) N P (-v) (-a) := by
  obtain ⟨h1, h2, h3, h4, h5, h6⟩ := hs
  refine ⟨by linarith, by linarith, by linarith, by linarith, ?_, ?_⟩ <;>
    rw [abs_neg] <;> linarith

/-- A convex combination of two motions with the same ends is a motion, over the combined distance. -/
theorem UnitMotion.mix {d1 d2 x : ℝ} {b c : ℝ → ℝ} (x0 : 0 ≤ x) (x1 : x ≤ 1)
    (hb : UnitMotion d1 v a w f lo V P N T b) (hc : UnitMotion d2 v a w f lo V P N T c) :
    UnitMotion ((1-x)*d1 + x*d2) v a w f lo V P N T (fun t => (1-x)*b t + x*c t) := by
  have hy : 0 ≤ 1 - x := sub_nonneg.mpr x1
  have int_mix {g i : ℝ → ℝ} {t : ℝ} (hg : IntervalIntegrable g volume 0 t)
      (hi : IntervalIntegrable i volume 0 t) :
      (∫ s in (0)..t, ((1-x)*g s + x*i s)) = (1-x)*(∫ s in (0)..t, g s) + x*∫ s in (0)..t, i s := by
    rw [integral_add (hg.const_mul _) (hi.const_mul _), intervalIntegral.integral_const_mul,
      intervalIntegral.integral_const_mul]
  have cb := continuousOn_of_jerk zero_le_one hb.jerk
  have cc := continuousOn_of_jerk zero_le_one hc.jerk
  have hv (t) (ht : t ∈ Icc 0 T) :
      vel v (fun t => (1-x)*b t + x*c t) t = (1-x)*vel v b t + x*vel v c t := by
    unfold vel velocity
    rw [int_mix (integrableOn_segment cb le_rfl ht.1 ht.2) (integrableOn_segment cc le_rfl ht.1 ht.2)]
    ring
  have hT := hb.time_nonneg
  have vi {g : ℝ → ℝ} (hg : ContinuousOn g (Icc 0 T)) : IntervalIntegrable (vel v g) volume 0 T :=
    integrableOn_segment (continuousOn_const.add (continuousOn_velocity hg hT)) le_rfl hT le_rfl
  refine ⟨hT, by simp only [hb.acc_start, hc.acc_start]; ring,
    by simp only [hb.acc_end, hc.acc_end]; ring, fun s hs t ht => ?_, fun t ht => ?_, fun t ht => ?_,
    by rw [hv T ⟨hT, le_rfl⟩, hb.vel_end, hc.vel_end]; ring, ?_⟩
  · show |(1-x)*b t + x*c t - ((1-x)*b s + x*c s)| ≤ 1 * |t - s|
    rw [show (1-x)*b t + x*c t - ((1-x)*b s + x*c s) = (1-x)*(b t - b s) + x*(c t - c s) by ring]
    refine (abs_add_le _ _).trans ?_
    rw [abs_mul, abs_mul, abs_of_nonneg x0, abs_of_nonneg hy]
    have b1 := mul_le_mul_of_nonneg_left (hb.jerk s hs t ht) hy
    have b2 := mul_le_mul_of_nonneg_left (hc.jerk s hs t ht) x0
    linarith
  · have b1 := hb.acc_bound t ht
    have b2 := hc.acc_bound t ht
    show -N ≤ (1-x)*b t + x*c t ∧ (1-x)*b t + x*c t ≤ P
    exact ⟨by linarith [mul_nonneg hy (sub_nonneg.mpr b1.1), mul_nonneg x0 (sub_nonneg.mpr b2.1)],
      by linarith [mul_nonneg hy (sub_nonneg.mpr b1.2), mul_nonneg x0 (sub_nonneg.mpr b2.2)]⟩
  · have b1 := hb.vel_bound t ht
    have b2 := hc.vel_bound t ht
    rw [hv t ht]
    exact ⟨by linarith [mul_nonneg hy (sub_nonneg.mpr b1.1), mul_nonneg x0 (sub_nonneg.mpr b2.1)],
      by linarith [mul_nonneg hy (sub_nonneg.mpr b1.2), mul_nonneg x0 (sub_nonneg.mpr b2.2)]⟩
  · rw [integral_congr (fun t ht => hv t (uIcc_of_le hT ▸ ht)), int_mix (vi cb) (vi cc),
      hb.displacement, hc.displacement]

/-- Velocity ends that can be joined in time `T` have a contact with no speed limit and no cruise. -/
theorem Domain.phases (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (dom : Domain v a w f P N T) :
    ∃ p z h k, Phases a f P N T p z h k 0 ∧ base v a + gain p h = base w f + gain z k := by
  obtain ⟨dur, below, above⟩ := dom
  rw [abs_le] at dur
  have ht : 0 ≤ T := by linarith
  let F (b : ℝ) := ∫ t in (0)..T, profile a f P N T b 0 t
  have cont : Continuous F :=
    (continuous_parametric_primitive_of_continuous
      (f := fun b => profile a f P N T b 0) (by unfold profile; fun_prop)).comp
      (continuous_id.prodMk continuous_const)
  have ends : w-v ∈ Icc (F a) (F (T+f)) := by
    refine ⟨le_trans (le_of_eq (integral_congr ?_)) below, above.trans_eq (integral_congr ?_)⟩ <;>
      rw [uIcc_of_le ht] <;> intro t h <;>
      simp only [profile, lowest, highest, add_zero, max_def, min_def] <;>
      rw [mem_Icc] at h <;> grind
  obtain ⟨b, hb, eq⟩ := intermediate_value_Icc (show a ≤ T+f by linarith) cont.continuousOn ends
  let p := min P ((a+b)/2)
  let z := min N ((T-b-f)/2)
  let h := b+a-2*p
  let k := T-b-f-2*z
  have hp : Phases a f P N T p z h k 0 := by
    rw [mem_Icc] at hb
    simp only [Phases, h, k, p, z, min_def]
    grind
  let w' := base v a + gain p h - gain z k + f^2/2
  have last := (integrate (lo := 0) (V := 0) (v := v) (w := w') ha hf hp rfl
    (by unfold w' base; ring)).1
  rw [show 2*p+h-a = b by unfold h; ring] at last
  change v + F b = w' at last
  have ww : w = w' := by linarith
  exact ⟨p, z, h, k, hp, by rw [ww]; unfold w' base; ring⟩

/-- A contact whose peak is above `V` has a shorter first ramp that ends at `V`. -/
private lemma shorter (hv : v ≤ V) (hs : 0 ≤ a → v + a^2/2 ≤ V) (ap : a ≤ p) (pos : 0 < p)
    (hh : 0 ≤ h) (sat : h = 0 ∨ p = P) (hOver : V < base v a + gain p h) :
    ∃ x y, a ≤ x ∧ 0 ≤ x ∧ x ≤ p ∧ 0 ≤ y ∧ y ≤ h ∧ (y = 0 ∨ x = P) ∧
      V = base v a + gain x y := by
  let d := V - base v a
  have hd : 0 ≤ d := by unfold d base; nlinarith [sq_nonneg a]
  by_cases small : d ≤ p^2
  · have eq := Real.sq_sqrt hd
    have nonneg := Real.sqrt_nonneg d
    refine ⟨√d, 0, ?_, nonneg, by nlinarith, le_rfl, hh, .inl rfl, ?_⟩
    · rcases le_total a 0 with e|e
      · exact e.trans nonneg
      have hse := hs e
      exact Real.le_sqrt_of_sq_le (by unfold d base; linarith)
    · rw [gain, eq]; unfold d; ring
  have sat' : p = P := sat.resolve_left (by
    intro e
    unfold d at small
    rw [e] at hOver
    unfold gain at hOver
    linarith)
  refine ⟨p, (d-p^2)/p, ap, pos.le, le_rfl, div_nonneg (by linarith) pos.le,
    (div_le_iff₀ pos).mpr ?_, .inr sat', ?_⟩
  · unfold gain at hOver
    unfold d
    linarith
  · rw [gain, mul_div_cancel₀ _ pos.ne']
    unfold d
    ring

/-- **There is an envelope contact whenever the end states can be joined:** the contact with no speed limit, or
two ramps to `V` with a cruise between them. -/
theorem Domain.upper (dom : Domain v a w f P N T) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) : ∃ U, Upper U v a w f V P N T := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  obtain ⟨p, z, h, k, hp, eq⟩ := Domain.phases ha hf dom
  by_cases cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V
  · exact ⟨_, p, z, h, k, 0, ⟨hp, eq, .inl rfl, cap⟩, rfl⟩
  push Not at cap
  obtain ⟨ap, fz, _, pa, za, hh, hk, _, ph, zk, _, time⟩ := hp
  have sl : 0 ≤ a → v + a^2/2 ≤ V := fun e => by
    have := hv.2.2.2.2.2
    rw [abs_of_nonneg e] at this
    linarith
  have sr : 0 ≤ -f → w + (-f)^2/2 ≤ V := fun e => by
    have := hw.2.2.2.2.2
    rw [abs_of_nonneg e] at this
    linarith
  obtain ⟨x, y, ax, x0, xp, y0, yh, xy, l⟩ := shorter hv.2.2.2.1 sl ap cap.1 hh ph cap.2.2
  have right : V < base w (-f) + gain z k := by simpa [base] using cap.2.2.trans_eq eq
  obtain ⟨u, i, fu, u0, uz, i0, ik, ui, r⟩ := shorter hw.2.2.2.1 sr fz cap.2.1 hk zk right
  simp only [base, neg_sq] at r
  let c := T-(2*(x+u)+y+i+f-a)
  have hc : 0 ≤ c := by unfold c; linarith
  refine ⟨_, x, u, y, i, c, ⟨⟨ax, fu, add_nonneg x0 u0, xp.trans pa, uz.trans za, y0, i0, hc, xy, ui,
    .inr ⟨x0, u0⟩, by unfold c; ring⟩, l.symm.trans r, .inr l.symm, .inr (.inr l.ge)⟩, rfl⟩

/-! ### The first feasible duration touches an envelope (jerk limit 1) -/

-- Equality of ordered integrals forces equality even at the endpoints.
private lemma rigid {g u : ℝ → ℝ} (ht : 0 < T) (hg : ContinuousOn g (Icc 0 T))
    (hu : ContinuousOn u (Icc 0 T)) (le : ∀ t ∈ Icc 0 T, g t ≤ u t)
    (eq : (∫ t in (0)..T, g t) = ∫ t in (0)..T, u t) : EqOn g u (Icc 0 T) := by
  intro t h
  exact (le t h).eq_or_lt.resolve_right fun lt => ne_of_lt
    (integral_lt_integral_of_continuousOn_of_le_of_exists_lt ht hg hu
      (fun s hs => le s (Ioc_subset_Icc_self hs)) ⟨t, h, lt⟩) eq

/-- Two motions of the same duration over different distances leave room: nearby durations join the end
states too. -/
private lemma interior {U : ℝ} {g b : ℝ → ℝ} (h : UnitMotion D v a w f lo V P N T g)
    (u : UnitMotion U v a w f lo V P N T b) (ne : D ≠ U) :
    ∀ᶠ t in 𝓝 T, Domain v a w f P N t := by
  obtain ⟨dur, below, above⟩ := h.domain
  have ht := h.time_nonneg.lt_of_ne (by
    rintro rfl
    apply ne
    rw [← h.displacement, ← u.displacement, integral_same, integral_same])
  have neq : ¬ EqOn g b (Icc 0 T) := by
    intro eq
    apply ne
    rw [← h.displacement, ← u.displacement]
    apply integral_congr
    rw [uIcc_of_le ht.le]
    intro t hp
    unfold vel velocity
    rw [integral_congr (fun s hs => eq (Icc_subset_Icc le_rfl hp.2 (uIcc_of_le hp.1 ▸ hs)))]
  have strict := dur.lt_of_ne (by
    intro e
    apply neq
    intro t he
    have i := h.between t he
    have j := u.between t he
    unfold lowest highest at i j
    rw [abs_eq_max_neg] at e
    simp only [max_le_iff, le_min_iff] at i j
    grind)
  have changeV {d : ℝ} {g : ℝ → ℝ} (m : UnitMotion d v a w f lo V P N T g) :
      (∫ t in (0)..T, g t) = w-v := by
    have e := m.vel_end
    unfold vel velocity at e
    linarith
  have ca := continuousOn_of_jerk zero_le_one h.jerk
  have cb := continuousOn_of_jerk zero_le_one u.jerk
  have cl : Continuous (lowest a f N T) := by unfold lowest; fun_prop
  have cr : Continuous (highest a f P T) := by unfold highest; fun_prop
  have sl := below.lt_of_ne fun e => neq
    ((rigid ht cl.continuousOn ca (fun t x => (h.between t x).1) (e.trans (changeV h).symm)).symm.trans
      (rigid ht cl.continuousOn cb (fun t x => (u.between t x).1) (e.trans (changeV u).symm)))
  have sr := above.lt_of_ne fun e => neq
    ((rigid ht ca cr.continuousOn (fun t x => (h.between t x).2) ((changeV h).trans e)).trans
      (rigid ht cb cr.continuousOn (fun t x => (u.between t x).2) ((changeV u).trans e)).symm)
  have l : Continuous fun t => ∫ s in (0)..t, lowest a f N t s :=
    (continuous_parametric_primitive_of_continuous (f := lowest a f N)
      (by unfold lowest; fun_prop)).comp (continuous_id.prodMk continuous_id)
  have r : Continuous fun t => ∫ s in (0)..t, highest a f P t s :=
    (continuous_parametric_primitive_of_continuous (f := highest a f P)
      (by unfold highest; fun_prop)).comp (continuous_id.prodMk continuous_id)
  filter_upwards [lt_mem_nhds strict, l.continuousAt.eventually (gt_mem_nhds sl),
    r.continuousAt.eventually (lt_mem_nhds sr)] with t x y z
  exact ⟨x.le, y.le, z.le⟩

private lemma closed_phase_set {X : Type} [TopologicalSpace X] {t p z h k c : X → ℝ}
    (ht : Continuous t) (hp : Continuous p) (hz : Continuous z)
    (hh : Continuous h) (hk : Continuous k) (hc : Continuous c) :
    IsClosed {x | Fits v a w f V P N (t x) (p x) (z x) (h x) (k x) (c x) ∧
      area v a w f (p x) (z x) (h x) (k x) (c x) ≤ D} := by
  simp only [Fits, Phases, gain, area, ofPred_and, ofPred_or]
  repeat' first | apply IsClosed.inter | apply IsClosed.union
  all_goals first | apply isClosed_le | apply isClosed_eq
  all_goals fun_prop

/-- If a motion of duration `T` does not go as far as the envelope, the envelope stays beyond its distance at
nearby durations: project the contacts on the wrong side of `D` from a compact box of phase parameters. -/
private lemma above {g : ℝ → ℝ} (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (h : UnitMotion D v a w f lo V P N T g) (miss : ¬Upper D v a w f V P N T) :
    ∀ᶠ t in 𝓝 T, ∃ U, Upper U v a w f V P N t ∧ D < U := by
  obtain ⟨U, hu⟩ := h.domain.upper hv hw
  obtain ⟨b, hb⟩ := (hu.greatest hv hw).1
  have dom := interior h hb (fun e => miss (e ▸ hu))
  let Bp := Icc (-N) P
  let Bz := Icc (-P) N
  let C := Icc 0 (T+1)
  let Box := ↥Bp × ↥Bz × ↥C × ↥C × ↥C
  let : CompactSpace Box := by unfold Box Bp Bz C; infer_instance
  let S : Set (Box × ℝ) := {x |
    let p : ℝ := x.1.1
    let z : ℝ := x.1.2.1
    let h : ℝ := x.1.2.2.1
    let k : ℝ := x.1.2.2.2.1
    let c : ℝ := x.1.2.2.2.2
    Fits v a w f V P N x.2 p z h k c ∧ area v a w f p z h k c ≤ D}
  have closed : IsClosed S := by
    unfold S Box Bp Bz C
    apply closed_phase_set <;> fun_prop
  have out : T ∈ (Prod.snd '' S)ᶜ := by
    rintro ⟨⟨⟨p, z, y, k, c⟩, t⟩, ⟨fit, le⟩, et⟩
    change t = T at et
    subst t
    have hu' : Upper (area v a w f p z y k c) v a w f V P N T :=
      ⟨p, z, y, k, c, fit, rfl⟩
    exact miss ((le.antisymm ((hu'.greatest hv hw).2 ⟨g, h⟩)) ▸ hu')
  filter_upwards [dom, gt_mem_nhds (show T < T+1 by linarith),
    (isClosedMap_snd_of_compactSpace S closed).isOpen_compl.mem_nhds out] with t hd ht hout
  obtain ⟨d, p, z, y, k, c, fit, rfl⟩ := hd.upper hv hw
  refine ⟨_, ⟨p, z, y, k, c, fit, rfl⟩, lt_of_not_ge fun le => hout ?_⟩
  have box : p ∈ Bp ∧ z ∈ Bz ∧ y ∈ C ∧ k ∈ C ∧ c ∈ C := by
    have ph := fit.1
    unfold Phases at ph
    have a1 := hv.1
    have f1 := hw.1
    simp only [Bp, Bz, C, mem_Icc]
    grind
  obtain ⟨i, j, l, r, s⟩ := box
  exact ⟨((⟨p, i⟩, ⟨z, j⟩, ⟨y, l⟩, ⟨k, r⟩, ⟨c, s⟩), t), ⟨fit, le⟩, rfl⟩

/-- Between a motion that covers less and one that covers more there is one that covers `D`. -/
private lemma exists_between {d1 d2 : ℝ} {b c : ℝ → ℝ} (h1 : UnitMotion d1 v a w f lo V P N T b)
    (h2 : UnitMotion d2 v a w f lo V P N T c) (l : d1 < D) (r : D < d2) :
    ∃ g, UnitMotion D v a w f lo V P N T g := by
  have width : 0 < d2 - d1 := by linarith
  have ne : d2 - d1 ≠ 0 := width.ne'
  have mixed := UnitMotion.mix (x := (D - d1)/(d2 - d1)) (div_nonneg (by linarith) width.le)
    (div_le_one_of_le₀ (by linarith) width.le) h1 h2
  have dist : (1 - (D - d1)/(d2 - d1)) * d1 + (D - d1)/(d2 - d1) * d2 = D := by
    field_simp
    ring
  rw [dist] at mixed
  exact ⟨_, mixed⟩

/-- At nearby durations a motion that touches neither envelope stays strictly between them, so a motion over
`D` exists there too. -/
theorem nearby {g : ℝ → ℝ} (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (h : UnitMotion D v a w f lo V P N T g) (miss : ¬Upper D v a w f V P N T)
    (miss' : ¬Upper (-D) (-v) (-a) (-w) (-f) (-lo) N P T) :
    ∀ᶠ t in 𝓝 T, ∃ b, UnitMotion D v a w f lo V P N t b := by
  filter_upwards [above hv hw h miss, above (safe_neg hv) (safe_neg hw) h.mirror miss']
    with t ⟨U, hu, du⟩ ⟨L, hl, dl⟩
  obtain ⟨c, hc⟩ := (hu.greatest hv hw).1
  obtain ⟨b, hb⟩ := (hl.greatest (safe_neg hv) (safe_neg hw)).1
  have bot := hb.mirror
  simp only [neg_neg] at bot
  exact exists_between bot hc (by linarith) du

/-- **The least duration touches an envelope:** its distance is the furthest of one of the two directions. -/
theorem first_contact (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (least : IsLeast {t | ∃ b, UnitMotion D v a w f lo V P N t b} T) :
    Upper D v a w f V P N T ∨ Upper (-D) (-v) (-a) (-w) (-f) (-lo) N P T := by
  obtain ⟨g, h⟩ := least.1
  by_contra! miss
  obtain ⟨t, ht, lt⟩ :=
    ((show ∀ᶠ s in 𝓝[<] T, _ from (nearby hv hw h miss.1 miss.2).filter_mono
      nhdsWithin_le_nhds).and self_mem_nhdsWithin).exists
  exact (not_le.mpr lt) (least.2 ht)

end
end Trajectories.Directional
