/-
Time-optimal velocity control of one axis under an acceleration limit (spec/velocity-1dof.md, `fastest`, item 6).

The axis starts at velocity `v0` and must reach `vf`. Its acceleration `u s` must stay in `[aMin, aMax]`
for `0 ≤ s ≤ T`, and its velocity at time `T` is `v0 + ∫ s in 0..T, u s`.

Main result, `fastest_isLeast`: `tStar` is the least `T` for which some such `u` reaches `vf`.

About integrals: Mathlib gives a function that isn't integrable the integral 0. The theorems below
need no measurability hypothesis, and they still hold for such a `u`, so they are only stronger for it.
-/
import Mathlib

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

/-- No acceleration within the limits reaches `vf` sooner than `tStar`. -/
theorem tStar_le (hmin : aMin < 0) (hmax : 0 < aMax) (h : Reaches v0 vf aMax aMin T u) :
    tStar v0 vf aMax aMin ≤ T := by
  obtain ⟨hT, hu, hreach⟩ := h
  unfold tStar
  by_cases hi : IntervalIntegrable u volume 0 T
  · have hup : ∫ s in (0)..T, u s ≤ ∫ _ in (0)..T, aMax :=
      integral_mono_on hT hi intervalIntegrable_const fun s hs => (hu s hs).2
    have hlo : ∫ _ in (0)..T, aMin ≤ ∫ s in (0)..T, u s :=
      integral_mono_on hT intervalIntegrable_const hi fun s hs => (hu s hs).1
    simp only [intervalIntegral.integral_const, sub_zero, smul_eq_mul] at hup hlo
    split_ifs
    · rw [div_le_iff₀ hmax]; linarith
    · rw [div_le_iff_of_neg hmin]; linarith
  · rw [integral_undef hi] at hreach
    have : vf - v0 = 0 := by linarith
    split_ifs <;> simp [this, hT]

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
