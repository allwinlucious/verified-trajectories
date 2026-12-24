/-
Time-optimal velocity control of one axis under an acceleration limit (spec/velocity-1dof.md, `fastest`, item 6).

The axis starts at velocity `v0` and must reach `vf`. Its acceleration `u s` must stay in `[aMin, aMax]`
for `0 ≤ s ≤ T`, and its velocity at time `T` is `v0 + ∫ s in 0..T, u s`.

Main result, `fastest_isLeast`: `tStar` is the least `T` for which some such `u` reaches `vf`.

The proof works on the velocity itself. `Path` says that a velocity `v` changes between any two times by at
least `aMin` and at most `aMax` times the time between them, which needs no integral and no derivative.
`exists_reaches_iff_path` shows that both models allow the same durations. `path_isLeast` is the theorem
that the Rattle crate states (`rattle/velocity/specs/Motion.antt`).

About integrals: Mathlib gives a function that isn't integrable the integral 0. The theorems below
need no measurability hypothesis, and they still hold for such a `u`, so they are only stronger for it.
-/
import Mathlib
import Trajectories.Model

namespace Trajectories.Velocity1D

open MeasureTheory intervalIntegral

/-- The acceleration of the fastest profile: full acceleration up, or full braking down. -/
noncomputable def aStar (v0 vf aMax aMin : ℝ) : ℝ :=
  if v0 ≤ vf then aMax else aMin

/-- The duration of the fastest profile. -/
noncomputable def tStar (v0 vf aMax aMin : ℝ) : ℝ :=
  if v0 ≤ vf then (vf - v0) / aMax else (vf - v0) / aMin

/-- `u` keeps within the limits on `[0, T]`, and reaches `vf` from `v0` at time `T`. -/
def Reaches (v0 vf aMax aMin T : ℝ) (u : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ (∀ s ∈ Set.Icc 0 T, aMin ≤ u s ∧ u s ≤ aMax) ∧ v0 + ∫ s in (0)..T, u s = vf

variable {v0 vf aMax aMin T : ℝ} {u : ℝ → ℝ}

/-- `v` goes from `v0` to `vf` in `[0, T]`, and changes no faster than the limits allow. -/
def Path (v0 vf aMax aMin T : ℝ) (v : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ v 0 = v0 ∧ v T = vf ∧
    ∀ s r, 0 ≤ s → s ≤ r → r ≤ T → aMin * (r - s) ≤ v r - v s ∧ v r - v s ≤ aMax * (r - s)

/-- No velocity path within the limits reaches `vf` sooner than `tStar`. -/
theorem Path.tStar_le {v : ℝ → ℝ} (hmin : aMin < 0) (hmax : 0 < aMax)
    (h : Path v0 vf aMax aMin T v) : tStar v0 vf aMax aMin ≤ T := by
  obtain ⟨hT, h0, hend, hlip⟩ := h
  obtain ⟨hlo, hup⟩ := hlip 0 T le_rfl hT le_rfl
  rw [h0, hend, sub_zero] at hlo hup
  unfold tStar
  split_ifs
  · rw [div_le_iff₀ hmax]; linarith
  · rw [div_le_iff_of_neg hmin]; linarith

/-- The velocity of an acceleration within the limits is a path. An acceleration that is not integrable
has the integral 0, so there `v0 = vf`, and standing still is a path. -/
theorem Reaches.exists_path (hmin : aMin < 0) (hmax : 0 < aMax) (h : Reaches v0 vf aMax aMin T u) :
    ∃ v, Path v0 vf aMax aMin T v := by
  obtain ⟨hT, hu, hreach⟩ := h
  by_cases hi : IntervalIntegrable u volume 0 T
  · refine ⟨fun t => v0 + ∫ s in (0)..t, u s, hT, by simp, hreach, fun s r hs hsr hr => ?_⟩
    have sub {a b : ℝ} (ha : 0 ≤ a) (hab : a ≤ b) (hb : b ≤ T) : IntervalIntegrable u volume a b :=
      hi.mono_set (by rw [Set.uIcc_of_le hab, Set.uIcc_of_le hT]; exact Set.Icc_subset_Icc ha hb)
    have hsplit := integral_add_adjacent_intervals (sub le_rfl hs (hsr.trans hr)) (sub hs hsr hr)
    have hup : ∫ x in s..r, u x ≤ ∫ _ in s..r, aMax :=
      integral_mono_on hsr (sub hs hsr hr) intervalIntegrable_const
        fun x hx => (hu x ⟨hs.trans hx.1, hx.2.trans hr⟩).2
    have hlo : ∫ _ in s..r, aMin ≤ ∫ x in s..r, u x :=
      integral_mono_on hsr intervalIntegrable_const (sub hs hsr hr)
        fun x hx => (hu x ⟨hs.trans hx.1, hx.2.trans hr⟩).1
    simp only [intervalIntegral.integral_const, smul_eq_mul] at hup hlo
    constructor <;> linarith
  · rw [integral_undef hi, add_zero] at hreach
    exact ⟨fun _ => v0, hT, rfl, hreach, fun s r _ hsr _ => by constructor <;> nlinarith⟩

/-- No acceleration within the limits reaches `vf` sooner than `tStar`. -/
theorem tStar_le (hmin : aMin < 0) (hmax : 0 < aMax) (h : Reaches v0 vf aMax aMin T u) :
    tStar v0 vf aMax aMin ≤ T :=
  let ⟨_, hv⟩ := h.exists_path hmin hmax
  hv.tStar_le hmin hmax

/-- The constant acceleration `aStar`, held for `tStar`, keeps within the limits and reaches `vf`. -/
theorem reaches_aStar (hmin : aMin < 0) (hmax : 0 < aMax) :
    Reaches v0 vf aMax aMin (tStar v0 vf aMax aMin) fun _ => aStar v0 vf aMax aMin := by
  unfold Reaches tStar aStar
  split_ifs with h
  · refine ⟨div_nonneg (by linarith) hmax.le, fun _ _ => ⟨by linarith, le_rfl⟩, ?_⟩
    rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul, div_mul_cancel₀ _ hmax.ne']
    ring
  · refine ⟨div_nonneg_of_nonpos (by linarith) hmin.le, fun _ _ => ⟨le_rfl, by linarith⟩, ?_⟩
    rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul, div_mul_cancel₀ _ hmin.ne]
    ring

/-- **spec/velocity-1dof.md, `fastest`, item 6.** `tStar` is the least time in which an acceleration
within `[aMin, aMax]` takes the velocity from `v0` to `vf`. -/
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin) :=
  ⟨⟨_, reaches_aStar hmin hmax⟩, fun _ ⟨_, h⟩ => tStar_le hmin hmax h⟩

/-- An acceleration within the limits and a velocity path within them reach `vf` in the same durations. -/
theorem exists_reaches_iff_path (hmin : aMin < 0) (hmax : 0 < aMax) :
    (∃ u, Reaches v0 vf aMax aMin T u) ↔ ∃ v, Path v0 vf aMax aMin T v := by
  refine ⟨fun ⟨_, h⟩ => h.exists_path hmin hmax, fun ⟨v, hT, h0, hend, hlip⟩ => ?_⟩
  obtain ⟨hlo, hup⟩ := hlip 0 T le_rfl hT le_rfl
  rw [h0, hend, sub_zero] at hlo hup
  rcases hT.eq_or_lt with rfl | hpos
  · exact ⟨fun _ => 0, le_rfl, fun _ _ => ⟨hmin.le, hmax.le⟩, by simp; linarith⟩
  · refine ⟨fun _ => (vf - v0) / T, hT, fun _ _ => ⟨(le_div_iff₀ hpos).2 hlo, (div_le_iff₀ hpos).2 hup⟩, ?_⟩
    rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul, mul_div_cancel₀ _ hpos.ne']
    ring

/-- `fastest_isLeast` for velocity paths: the statement of `rattle/velocity/specs/Motion.antt`. -/
theorem path_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ v, Path v0 vf aMax aMin T v} (tStar v0 vf aMax aMin) := by
  simpa only [exists_reaches_iff_path hmin hmax] using
    fastest_isLeast (v0 := v0) (vf := vf) hmin hmax

/-- `path_isLeast` with the path written out, and the fastest time and its acceleration given by
equations, as `rattle/velocity/proofs/Motion.antt` takes them: the acceleration `a` is the limit in the
direction of the move, and `best * a = vf - v0`, which says `best = tStar` without a division. -/
theorem path_isLeast_of_eq {a best : ℝ} (hmin : aMin < 0) (hmax : 0 < aMax)
    (hdir : (v0 ≤ vf ∧ a = aMax) ∨ (vf ≤ v0 ∧ a = aMin)) (hbest : best * a = vf - v0) :
    Path v0 vf aMax aMin best (fun t => v0 + a * t) ∧ ∀ T v, Path v0 vf aMax aMin T v → best ≤ T := by
  have ha : aMin ≤ a ∧ a ≤ aMax := by
    rcases hdir with ⟨_, rfl⟩ | ⟨_, rfl⟩ <;> constructor <;> linarith
  have hstar : best = tStar v0 vf aMax aMin := by
    unfold tStar
    rcases hdir with ⟨h, ha'⟩ | ⟨h, ha'⟩
    · simp only [h, ↓reduceIte]
      rw [eq_div_iff hmax.ne', ← ha']
      exact hbest
    · rw [ha'] at hbest
      split_ifs with h'
      · have e : vf - v0 = 0 := by linarith
        rw [e] at hbest
        rw [e, zero_div]
        exact (mul_eq_zero.1 hbest).resolve_right hmin.ne
      · rw [eq_div_iff hmin.ne]
        exact hbest
  have hbest0 : 0 ≤ best := by
    rw [hstar]
    unfold tStar
    split_ifs with h
    · exact div_nonneg (by linarith) hmax.le
    · exact div_nonneg_of_nonpos (by linarith) hmin.le
  refine ⟨⟨hbest0, by simp, ?_, fun s r _ hsr _ => ?_⟩,
    fun T v h => le_of_eq_of_le hstar (h.tStar_le hmin hmax)⟩
  · show v0 + a * best = vf
    linarith [mul_comm best a]
  · have hrs : 0 ≤ r - s := sub_nonneg.2 hsr
    show aMin * (r - s) ≤ v0 + a * r - (v0 + a * s) ∧ v0 + a * r - (v0 + a * s) ≤ aMax * (r - s)
    constructor <;>
      nlinarith [mul_le_mul_of_nonneg_right ha.1 hrs, mul_le_mul_of_nonneg_right ha.2 hrs]

/-- **The theorem that is translated to AnTT** (`docs/lean-translator.md`): `path_isLeast_of_eq` in any
complete ordered field `R`, given by its operations, its order and its laws, with nothing of Mathlib in the
statement. `Model.exists_same` identifies `R` with the reals, and the proof carries `path_isLeast_of_eq`
across. Read `add x (neg y)` as `x - y`, `¬ le x zero` as `0 < x` and `¬ le zero x` as `x < 0`.

The first part of the conclusion says that the velocity `t ↦ v0 + a t` reaches `vf` in the time `best`
within the limits. The second says that no velocity within the limits reaches it sooner. Together they
are `IsLeast` of `rattle/velocity/specs/Motion.antt`, with `R` AnTT's reals. -/
theorem model.{u} (R : Type u) (zero one : R) (add mul : R → R → R) (neg : R → R) (le : R → R → Prop)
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
    (v0 vf hi lo a best : R) (hhi : ¬ le hi zero) (hlo : ¬ le zero lo)
    (hdir : (le v0 vf ∧ a = hi) ∨ (le vf v0 ∧ a = lo))
    (hbest : mul best a = add vf (neg v0)) :
    (le zero best ∧ add v0 (mul a zero) = v0 ∧ add v0 (mul a best) = vf ∧
      ∀ s r, le zero s → le s r → le r best →
        le (mul lo (add r (neg s))) (add (add v0 (mul a r)) (neg (add v0 (mul a s)))) ∧
        le (add (add v0 (mul a r)) (neg (add v0 (mul a s)))) (mul hi (add r (neg s)))) ∧
    ∀ (t : R) (v : R → R), le zero t → v zero = v0 → v t = vf →
      (∀ s r, le zero s → le s r → le r t →
        le (mul lo (add r (neg s))) (add (v r) (neg (v s))) ∧
        le (add (v r) (neg (v s))) (mul hi (add r (neg s)))) →
      le best t := by
  obtain ⟨φ, ψ, I⟩ := Model.exists_same R zero one add mul neg le add_assoc add_comm add_zero add_neg
    mul_assoc mul_comm mul_one mul_add zero_ne_one inv le_refl le_trans le_antisymm le_total add_le_add
    mul_nonneg lub
  have hdir' : (φ v0 ≤ φ vf ∧ φ a = φ hi) ∨ (φ vf ≤ φ v0 ∧ φ a = φ lo) :=
    hdir.imp (fun h => ⟨(I.map_le _ _).1 h.1, congrArg φ h.2⟩)
      (fun h => ⟨(I.map_le _ _).1 h.1, congrArg φ h.2⟩)
  have hb : φ best * φ a = φ vf - φ v0 := by rw [← I.map_mul, hbest, I.map_sub]
  obtain ⟨⟨hbest0, -, hend, hstep⟩, hleast⟩ := path_isLeast_of_eq (I.neg' hlo) (I.pos hhi) hdir' hb
  refine ⟨⟨I.of_nonneg hbest0, ?_, ?_, fun s r hs hsr hr => ?_⟩, fun t v ht h0 hT hlip => ?_⟩
  · apply I.inj
    rw [I.map_add, I.map_mul, I.map_zero]
    ring
  · apply I.inj
    rw [I.map_add, I.map_mul]
    exact hend
  · have k := hstep (φ s) (φ r) (I.nonneg hs) ((I.map_le _ _).1 hsr) ((I.map_le _ _).1 hr)
    constructor
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub, I.map_add, I.map_add, I.map_mul, I.map_mul]
      exact k.1
    · apply (I.map_le _ _).2
      rw [I.map_mul, I.map_sub, I.map_sub, I.map_add, I.map_add, I.map_mul, I.map_mul]
      exact k.2
  · have hpath : Path (φ v0) (φ vf) (φ hi) (φ lo) (φ t) (fun x => φ (v (ψ x))) := by
      refine ⟨I.nonneg ht, ?_, ?_, fun s r hs hsr hr => ?_⟩
      · show φ (v (ψ 0)) = φ v0
        rw [I.inv_zero, h0]
      · show φ (v (ψ (φ t))) = φ vf
        rw [I.left, hT]
      · have hs0 : le zero (ψ s) := by
          have h := I.le_inv hs
          rwa [I.inv_zero] at h
        have key := hlip (ψ s) (ψ r) hs0 (I.le_inv hsr)
          ((I.map_le _ _).2 (by rw [I.right]; exact hr))
        have k1 := (I.map_le _ _).1 key.1
        have k2 := (I.map_le _ _).1 key.2
        rw [I.map_mul, I.map_sub, I.map_sub, I.right, I.right] at k1 k2
        exact ⟨k1, k2⟩
    exact (I.map_le _ _).2 (hleast _ _ hpath)

/-- **spec/velocity-1dof.md, `with_duration`, items 5 and 6, over the reals.** For a duration `tf > 0`,
the one constant acceleration that arrives at exactly `tf` is within the limits if and only if `tf` is no
shorter than the fastest time. So synchronizing several axes to the slowest one always succeeds. -/
theorem withDuration_within_iff (hmin : aMin < 0) (hmax : 0 < aMax) {tf : ℝ} (htf : 0 < tf) :
    (aMin ≤ (vf - v0) / tf ∧ (vf - v0) / tf ≤ aMax) ↔ tStar v0 vf aMax aMin ≤ tf := by
  unfold tStar
  split_ifs with h
  · rw [div_le_iff₀ hmax, div_le_iff₀ htf, le_div_iff₀ htf]
    constructor
    · rintro ⟨_, h2⟩; linarith
    · intro h2; constructor <;> nlinarith
  · rw [div_le_iff_of_neg hmin, div_le_iff₀ htf, le_div_iff₀ htf]
    constructor
    · rintro ⟨h1, _⟩; linarith
    · intro h1; constructor <;> nlinarith

/-- The constant acceleration `(vf - v0) / tf`, held for `tf`, reaches `vf`. -/
theorem withDuration_reaches {tf : ℝ} (htf : 0 < tf) : v0 + (vf - v0) / tf * tf = vf := by
  rw [div_mul_cancel₀ _ htf.ne']; ring

end Trajectories.Velocity1D
