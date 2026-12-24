import Trajectories.PositionJerkState1D
import Trajectories.VelocityState1D

/-! # Upper envelope of jerk-one motions between arbitrary states

The endpoints are (v, a) and (w, f). The falling acceleration starts at p
and ends at -z. The holds last h and k and the cruise lasts c.
-/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel BoundaryMotion)
open VelocityState1D (G H)
noncomputable section

variable {D v a w f V A T p z h k c m : ℝ}

def base (v a : ℝ) := v - a^2/2
def offset (v a : ℝ) := base v a * a + a^3/6
def gain (p h : ℝ) := p^2 + p*h

def Phases (a f A T p z h k c : ℝ) : Prop :=
  a ≤ p ∧ -f ≤ z ∧ 0 ≤ p+z ∧ p ≤ A ∧ z ≤ A ∧
  0 ≤ h ∧ 0 ≤ k ∧ 0 ≤ c ∧ (h = 0 ∨ p = A) ∧ (k = 0 ∨ z = A) ∧
  (c = 0 ∨ (0 ≤ p ∧ 0 ≤ z)) ∧ T = 2*(p+z)+h+k+c+f-a

def Fits (v a w f V A T p z h k c : ℝ) : Prop :=
  let m := base v a + gain p h
  Phases a f A T p z h k c ∧ m = base w f + gain z k ∧
  (c = 0 ∨ m = V) ∧ (p ≤ 0 ∨ z ≤ 0 ∨ m ≤ V)

def area (v a w f p z h k c : ℝ) :=
  let m := base v a + gain p h
  ((m + base v a)*(2*p+h) + (m + base w f)*(2*z+k))/2 + m*c -
    offset v a + offset w f

def Upper (D v a w f V A T : ℝ) : Prop :=
  ∃ p z h k c, Fits v a w f V A T p z h k c ∧ D = area v a w f p z h k c

def Safe (v a V A : ℝ) : Prop :=
  |v| ≤ V ∧ |a| ≤ A ∧ |v + a*|a|/2| ≤ V

/-- The acceleration of an envelope contact: the falling line starts at time `b` minus its first value and is
split at zero by a cruise of length `c`. -/
def profile (a f A T b c t : ℝ) :=
  max (max (-A) (f - (T-t)))
    (min (min A (a+t)) (max (b-t) (min 0 (b+c-t))))

private lemma lip (b : ℝ) (s t : ℝ) :
    |profile a f A T b c t - profile a f A T b c s| ≤ 1 * |t-s| := by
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

private lemma pieces (ha : |a| ≤ A) (hf : |f| ≤ A)
    (hp : Phases a f A T p z h k c) {q : ℝ} (hq : -z ≤ q ∧ q ≤ p ∧ (c = 0 ∨ q = 0)) :
    let b := 2*p+h-a
    let g := profile a f A T b c
    (∀ t ∈ Icc 0 (p-a), g t = a+t) ∧
    (∀ t ∈ Icc (p-a) (b-p), g t = p) ∧
    (∀ t ∈ Icc (b-p) (b-q), g t = b-t) ∧
    (∀ t ∈ Icc (b-q) (b+c-q), g t = q) ∧
    (∀ t ∈ Icc (b+c-q) (b+c+z), g t = b+c-t) ∧
    (∀ t ∈ Icc (b+c+z) (T-f-z), g t = -z) ∧
    (∀ t ∈ Icc (T-f-z) T, g t = f-(T-t)) := by
  rw [abs_le] at ha hf
  unfold Phases at hp
  simp only [profile, mem_Icc, max_def, min_def]
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> intro t ht <;> grind

private lemma vel_cont {g : ℝ → ℝ} (hg : Continuous g) : Continuous (vel v g) :=
  continuous_const.add (continuous_primitive (hg.intervalIntegrable) 0)

private lemma speed {g : ℝ → ℝ} (hg : Continuous g) (ht : 0 ≤ T)
    (hv : |v| ≤ V) (hw : |vel v g T| ≤ V)
    (hz : ∀ t ∈ Icc 0 T, g t = 0 → |vel v g t| ≤ V) :
    ∀ t ∈ Icc 0 T, |vel v g t| ≤ V := by
  have he {t} (h : t ∈ Icc 0 T) (e : IsExtrOn (vel v g) (Icc 0 T) t) :
      |vel v g t| ≤ V := by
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
  exact fun _ h => abs_le.mpr ⟨(neg_le_of_abs_le (he hs (.inl hmin))).trans (hmin h),
    (hmax h).trans (le_of_abs_le (he hr (.inr hmax)))⟩

private lemma low (hs : Safe v a V A) (ha : a ≤ 0) : |base v a| ≤ V := by
  have h := hs.2.2
  rw [abs_of_nonpos ha] at h
  convert h using 2
  unfold base
  ring

set_option maxHeartbeats 1200000 in
private lemma integrate (ha : |a| ≤ A) (hf : |f| ≤ A) (hp : Phases a f A T p z h k c)
    (hl : m = base v a + gain p h) (hr : m = base w f + gain z k) :
    let g := profile a f A T (2*p+h-a) c
    vel v g T = w ∧ (∫ t in (0)..T, vel v g t) = area v a w f p z h k c ∧
    (c ≠ 0 → ∀ t ∈ Icc (2*p+h-a) (2*p+h-a+c), vel v g t = m) ∧
    (Safe v a V A → Safe w (-f) V A → (p ≤ 0 ∨ z ≤ 0 ∨ m ≤ V) →
      ∀ t ∈ Icc 0 T, |vel v g t| ≤ V) := by
  have hp' := hp
  obtain ⟨ap, fz, pz, _, _, hh, hk, hc, ph, zk, cp, time⟩ := hp
  -- Without cruise we can split at p even when the falling line never crosses zero.
  obtain ⟨q, hq⟩ : ∃ q, -z ≤ q ∧ q ≤ p ∧ (c = 0 ∨ q = 0) := by
    rcases cp with e | ⟨l, r⟩
    · exact ⟨p, by linarith, le_rfl, .inl e⟩
    · exact ⟨0, by linarith, l, .inr rfl⟩
  let b := 2*p+h-a
  let g := profile a f A T b c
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
  apply speed hg bt hv.1 (last ▸ hw.1)
  have peak (l : 0 ≤ p) (r : 0 ≤ z) : |m| ≤ V := by
    have lo : -V ≤ m := by
      rcases le_total a 0 with e|e
      · have ll := neg_le_of_abs_le (low hv e)
        unfold base at ll
        nlinarith only [hl, ll, sq_nonneg p, mul_nonneg l hh]
      · nlinarith only [hl, ap, e, neg_le_of_abs_le hv.1, mul_nonneg l hh]
    refine abs_le.mpr ⟨lo, ?_⟩
    rcases cap with e|e|e
    · rw [le_antisymm e l] at hl
      nlinarith only [hl, le_of_abs_le hv.1, sq_nonneg a]
    · rw [le_antisymm e r] at hr
      nlinarith only [hr, le_of_abs_le hw.1, sq_nonneg f]
    · exact e
  intro t ht zero
  change g t = 0 at zero
  have right : 0 ≤ f → |base w f| ≤ V := fun e => by
    simpa [base] using low hw (neg_nonpos.mpr e)
  rcases le_total t (p-a) with e|l
  · have eq : a+t = 0 := (e₁ t ⟨ht.1, e⟩).symm.trans zero
    rw [u₁ t ⟨ht.1, e⟩, show t = -a by linarith]
    convert low hv (by linarith [ht.1]) using 2
    unfold base
    ring
  rcases le_total t (b-p) with e|l'
  · have eq : p = 0 := (e₂ t ⟨l, e⟩).symm.trans zero
    rw [u₂ t ⟨l, e⟩, eq]
    convert low hv (by linarith) using 2
    unfold base
    ring
  rcases le_total t (b-q) with e|l
  · have eq : b-t = 0 := (e₃ t ⟨l', e⟩).symm.trans zero
    rw [u₃ t ⟨l', e⟩, show t = b by linarith]
    convert peak (by linarith) (by linarith [hq.1]) using 2
    ring
  rcases le_total t (b+c-q) with e|l'
  · have eq : q = 0 := (e₄ t ⟨l, e⟩).symm.trans zero
    rw [u₄ t ⟨l, e⟩, eq]
    convert peak (by linarith [hq.2.1]) (by linarith [hq.1]) using 2
    ring
  rcases le_total t (b+c+z) with e|l
  · have eq : b+c-t = 0 := (e₅ t ⟨l', e⟩).symm.trans zero
    rw [u₅ t ⟨l', e⟩, show t = b+c by linarith]
    convert peak (by linarith [hq.2.1]) (by linarith) using 2
    ring
  rcases le_total t (T-f-z) with e|l'
  · have eq : -z = 0 := (e₆ t ⟨l, e⟩).symm.trans zero
    rw [u₆ t ⟨l, e⟩, show z = 0 by linarith]
    convert peak (by linarith) (by linarith) using 2
    ring
  have eq : f-(T-t) = 0 := (e₇ t ⟨l', ht.2⟩).symm.trans zero
  rw [u₇ t ⟨l', ht.2⟩, show t = T-f by linarith]
  convert right (by linarith [ht.2]) using 2
  ring

private lemma dominates {g u : ℝ → ℝ} (hu : BoundaryMotion D v a w f V A 1 T u)
    (hg : Continuous g) {l r B : ℝ} (hl : 0 ≤ l) (hr : r ≤ T)
    (left : vel v u l ≤ vel v g l) (right : vel v u r ≤ vel v g r)
    (eq : ∀ t ∈ Icc l r, g t = max (max (-A) (f-(T-t))) (min (min A (a+t)) (B-t))) :
    ∀ t ∈ Icc l r, vel v u t ≤ vel v g t := by
  intro t ht
  have ht' : t ∈ Icc 0 T := Icc_subset_Icc hl hr ht
  have hu' := continuousOn_of_jerk zero_le_one hu.jerk_bound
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
      have i := hu.jerk_bound 0 ⟨le_rfl, hu.time_nonneg⟩ x hx'
      have j := hu.jerk_bound t ht' x hx'
      rw [hu.acc_start, one_mul, sub_zero, abs_of_nonneg hx'.1, abs_le] at i
      rw [one_mul, abs_of_nonpos (sub_nonpos.mpr hx.2), abs_le] at j
      rw [eq x ⟨hx.1, hx.2.trans ht.2⟩]
      exact le_max_of_le_right (le_min (le_min (le_of_abs_le (hu.acc_bound x hx'))
        (by linarith [i.2])) (by linarith [j.2]))
    linarith [diff l t hl ht.1 ht'.2]
  · have cmp : (∫ x in t..r, g x) ≤ ∫ x in t..r, u x := by
      apply integral_mono_on ht.2 (hg.intervalIntegrable _ _) (integrableOn_segment hu' ht'.1 ht.2 hr)
      intro x hx
      have hx' : x ∈ Icc 0 T := Icc_subset_Icc ht'.1 hr hx
      have i := hu.jerk_bound T ⟨hu.time_nonneg, le_rfl⟩ x hx'
      have j := hu.jerk_bound t ht' x hx'
      rw [hu.acc_end, one_mul, abs_of_nonpos (sub_nonpos.mpr hx'.2), abs_le] at i
      rw [one_mul, abs_of_nonneg (sub_nonneg.mpr hx.1), abs_le] at j
      rw [eq x ⟨ht.1.trans hx.1, hx.2⟩]
      exact max_le (max_le (neg_le_of_abs_le (hu.acc_bound x hx')) (by linarith [i.1]))
        (min_le_of_right_le (by linarith [j.1]))
    linarith [diff t r ht'.1 ht.2 hr]

/-- **A motion from its phases:** `profile` covers exactly `area` within all the limits when its peak speed is
within the speed limit. The cruise need not be at the speed limit. -/
theorem Phases.motion (hp : Phases a f A T p z h k c)
    (hr : base v a + gain p h = base w f + gain z k)
    (cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) := by
  have ha := hv.2.1
  have hf : |f| ≤ A := by simpa using hw.2.1
  obtain ⟨last, dist, _, bound⟩ := integrate (V := V) ha hf hp rfl hr
  have ends : 0 ≤ T ∧ profile a f A T (2*p+h-a) c 0 = a ∧ profile a f A T (2*p+h-a) c T = f ∧
      ∀ t ∈ Icc 0 T, |profile a f A T (2*p+h-a) c t| ≤ A := by
    unfold Phases at hp
    rw [abs_le] at ha hf
    simp only [profile, abs_le, mem_Icc, min_def, max_def]
    refine ⟨?_, ?_, ?_, fun t ht => ?_⟩ <;> grind
  exact ⟨ends.1, dist, last, ends.2.1, ends.2.2.1, bound hv hw cap, ends.2.2.2,
    fun s _ t _ => lip _ s t⟩

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits. -/
theorem Fits.motion (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) :=
  Phases.motion fit.1 fit.2.1 fit.2.2.2 hv hw

theorem Upper.greatest {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    IsGreatest {d | ∃ g, BoundaryMotion d v a w f V A 1 T g} U := by
  obtain ⟨p, z, h, k, c, fit, rfl⟩ := hU
  have motion := fit.motion hv hw
  have ht := motion.time_nonneg
  obtain ⟨hp, hr, hm, cap⟩ := fit
  let b := 2*p+h-a
  let g := profile a f A T b c
  have hg : Continuous g := by unfold g profile; fun_prop
  have ha := hv.2.1
  have hf : |f| ≤ A := by simpa using hw.2.1
  obtain ⟨last, dist, coast, _⟩ := integrate (V := V) ha hf hp rfl hr
  refine ⟨⟨g, motion⟩, ?_⟩
  rintro D ⟨u, hu⟩
  rw [← hu.displacement, ← dist]
  have hc := continuousOn_of_jerk zero_le_one hu.jerk_bound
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
    (le_of_abs_le (hu.vel_bound t (Icc_subset_Icc bc.1 bc.2.1 ht))).trans_eq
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

/-- **The phases of a contact, written out:** between the times of `breaks` its jerk is constant. -/
theorem Fits.phased (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    Phased (breaks a f T p z h c) 1 T (profile a f A T (2*p+h-a) c) := by
  obtain ⟨hp, -, -, -⟩ := fit
  let b := 2*p+h-a
  let g := profile a f A T b c
  show Phased (breaks a f T p z h c) 1 T g
  have ha := hv.2.1
  have hf : |f| ≤ A := by simpa using hw.2.1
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
  -- Each case keeps the stretch inside one of the seven pieces.
  have collapse {t : ℝ} (l : t ≤ x) (r : y ≤ t) : ∃ c m : ℝ, |m| ≤ 1 ∧ ∀ s ∈ Icc x y, g s = c + m*s :=
    ⟨g x, 0, by simp, fun s hs => by
      rw [show s = x from le_antisymm (hs.2.trans (r.trans l)) hs.1]; ring⟩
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

/-- **The extremal motion has at most seven phases.** -/
theorem Upper.exists_phased {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ g, BoundaryMotion U v a w f V A 1 T g ∧ ∃ S : Finset ℝ, S.card ≤ 6 ∧ Phased S 1 T g := by
  obtain ⟨p, z, h, k, c, fit, rfl⟩ := hU
  exact ⟨_, fit.motion hv hw, _, breaks_card a f T p z h c, fit.phased hv hw⟩

def Domain (v a w f A T : ℝ) : Prop :=
  |f-a| ≤ T ∧ (∫ t in (0)..T, H a f A 1 T t) ≤ w-v ∧
    w-v ≤ ∫ t in (0)..T, G a f A 1 T t

/-- Velocity ends that can be joined in time `T` have a contact with no speed limit and no cruise. -/
theorem Domain.phases (ha : |a| ≤ A) (hf : |f| ≤ A) (dom : Domain v a w f A T) :
    ∃ p z h k, Phases a f A T p z h k 0 ∧ base v a + gain p h = base w f + gain z k := by
  obtain ⟨dur, lo, hi⟩ := dom
  rw [abs_le] at dur
  have ht : 0 ≤ T := by linarith
  let F (b : ℝ) := ∫ t in (0)..T, profile a f A T b 0 t
  have cont : Continuous F :=
    (continuous_parametric_primitive_of_continuous
      (f := fun b => profile a f A T b 0) (by unfold profile; fun_prop)).comp
      (continuous_id.prodMk continuous_const)
  have ends : w-v ∈ Icc (F a) (F (T+f)) := by
    rw [abs_le] at ha hf
    refine ⟨le_trans (le_of_eq (integral_congr ?_)) lo, hi.trans_eq (integral_congr ?_)⟩ <;>
      rw [uIcc_of_le ht] <;> intro t h <;>
      simp only [profile, H, G, one_mul, add_zero, max_def, min_def] <;>
      rw [mem_Icc] at h <;> grind
  obtain ⟨b, hb, eq⟩ := intermediate_value_Icc (show a ≤ T+f by linarith) cont.continuousOn ends
  let p := min A ((a+b)/2)
  let z := min A ((T-b-f)/2)
  let h := b+a-2*p
  let k := T-b-f-2*z
  have hp : Phases a f A T p z h k 0 := by
    rw [abs_le] at ha hf
    rw [mem_Icc] at hb
    simp only [Phases, h, k, p, z, min_def]
    grind
  let w' := base v a + gain p h - gain z k + f^2/2
  have last := (integrate (V := 0) (v := v) (w := w') ha hf hp rfl
    (by unfold w' base; ring)).1
  rw [show 2*p+h-a = b by unfold h; ring] at last
  change v + F b = w' at last
  have ww : w = w' := by linarith
  exact ⟨p, z, h, k, hp, by rw [ww]; unfold w' base; ring⟩

private lemma shorter (hv : Safe v a V A) (ap : a ≤ p) (pos : 0 < p) (hh : 0 ≤ h)
    (sat : h = 0 ∨ p = A) (hOver : V < base v a + gain p h) :
    ∃ x y, a ≤ x ∧ 0 ≤ x ∧ x ≤ p ∧ 0 ≤ y ∧ y ≤ h ∧ (y = 0 ∨ x = A) ∧
      V = base v a + gain x y := by
  let d := V - base v a
  have hd : 0 ≤ d := by unfold d base; nlinarith [le_of_abs_le hv.1, sq_nonneg a]
  by_cases small : d ≤ p^2
  · have eq := Real.sq_sqrt hd
    have nonneg := Real.sqrt_nonneg d
    refine ⟨√d, 0, ?_, nonneg, by nlinarith, le_rfl, hh, .inl rfl, ?_⟩
    · rcases le_total a 0 with e|e
      · exact e.trans nonneg
      have h := le_of_abs_le hv.2.2
      rw [abs_of_nonneg e] at h
      have : a^2 ≤ d := by unfold d base; linarith
      nlinarith
    · rw [gain, eq]; unfold d; ring
  have sat' : p = A := sat.resolve_left (by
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

theorem Domain.upper (dom : Domain v a w f A T) (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ U, Upper U v a w f V A T := by
  obtain ⟨p, z, h, k, hp, eq⟩ := Domain.phases hv.2.1 (by simpa using hw.2.1) dom
  by_cases cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V
  · exact ⟨_, p, z, h, k, 0, ⟨hp, eq, .inl rfl, cap⟩, rfl⟩
  push Not at cap
  obtain ⟨ap, fz, _, pa, za, hh, hk, _, ph, zk, _, time⟩ := hp
  obtain ⟨x, y, ax, x0, xp, y0, yh, xy, l⟩ := shorter hv ap cap.1 hh ph cap.2.2
  have right : V < base w (-f) + gain z k := by simpa [base] using cap.2.2.trans_eq eq
  obtain ⟨u, i, fu, u0, uz, i0, ik, ui, r⟩ := shorter hw fz cap.2.1 hk zk right
  simp only [base, neg_sq] at r
  let c := T-(2*(x+u)+y+i+f-a)
  have hc : 0 ≤ c := by unfold c; linarith
  refine ⟨_, x, u, y, i, c, ⟨⟨ax, fu, add_nonneg x0 u0, xp.trans pa, uz.trans za, y0, i0, hc, xy, ui,
    .inr ⟨x0, u0⟩, by unfold c; ring⟩, l.symm.trans r, .inr l.symm, .inr (.inr l.ge)⟩, rfl⟩

end
end Trajectories.PositionJerkGeneral1D
