import Trajectories.DirectionalContact
import Trajectories.VelocityState1D

/-! # Upper envelope of jerk-one motions between arbitrary states

The endpoints are (v, a) and (w, f). The falling acceleration starts at p
and ends at -z. The holds last h and k and the cruise lasts c.

This is `DirectionalContact` with the same limits in both directions: `P = N = A` and `lo = -V`.
-/

namespace Trajectories.PositionJerkGeneral1D

open MeasureTheory intervalIntegral Set PositionJerk1D
open PositionJerkState1D (vel BoundaryMotion)
open VelocityState1D (G H)
noncomputable section

variable {D v a w f V A T p z h k c : ℝ}

def Phases (a f A T p z h k c : ℝ) : Prop := Directional.Phases a f A A T p z h k c

def Fits (v a w f V A T p z h k c : ℝ) : Prop := Directional.Fits v a w f V A A T p z h k c

def Upper (D v a w f V A T : ℝ) : Prop := Directional.Upper D v a w f V A A T

def Safe (v a V A : ℝ) : Prop :=
  |v| ≤ V ∧ |a| ≤ A ∧ |v + a*|a|/2| ≤ V

/-- The acceleration of an envelope contact: the falling line starts at time `b` minus its first value and is
split at zero by a cruise of length `c`. -/
def profile (a f A T b c t : ℝ) := Directional.profile a f A A T b c t

/-! ### The same limits in both directions -/

theorem Safe.directional (h : Safe v a V A) : Directional.Safe (-V) V A A v a :=
  have a' := abs_le.mp h.2.1
  have v' := abs_le.mp h.1
  have s' := abs_le.mp h.2.2
  ⟨a'.1, a'.2, v'.1, v'.2, s'.1, s'.2⟩

theorem unitMotion_iff {g : ℝ → ℝ} :
    Directional.UnitMotion D v a w f (-V) V A A T g ↔ BoundaryMotion D v a w f V A 1 T g :=
  ⟨fun m => ⟨m.time_nonneg, m.displacement, m.vel_end, m.acc_start, m.acc_end,
      fun t ht => abs_le.mpr (m.vel_bound t ht), fun t ht => abs_le.mpr (m.acc_bound t ht), m.jerk⟩,
    fun m => ⟨m.time_nonneg, m.acc_start, m.acc_end, m.jerk_bound, fun t ht => abs_le.mp (m.acc_bound t ht),
      fun t ht => abs_le.mp (m.vel_bound t ht), m.vel_end, m.displacement⟩⟩

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits when its
peak speed is within the speed limit. The cruise need not be at the speed limit. -/
theorem Phases.motion (hp : Phases a f A T p z h k c)
    (hr : base v a + gain p h = base w f + gain z k)
    (cap : p ≤ 0 ∨ z ≤ 0 ∨ base v a + gain p h ≤ V)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) :=
  unitMotion_iff.mp (Directional.Phases.motion hp hr cap hv.directional hw.directional)

/-- **The motion of a contact, written out:** `profile` covers exactly `area` within all the limits. -/
theorem Fits.motion (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    BoundaryMotion (area v a w f p z h k c) v a w f V A 1 T (profile a f A T (2*p+h-a) c) :=
  Phases.motion fit.1 fit.2.1 fit.2.2.2 hv hw

theorem Upper.greatest {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    IsGreatest {d | ∃ g, BoundaryMotion d v a w f V A 1 T g} U := by
  simpa only [unitMotion_iff] using Directional.Upper.greatest hU hv.directional hw.directional

/-! ### Phase count -/

/-- **The phases of a contact, written out:** between the times of `breaks` its jerk is constant. -/
theorem Fits.phased (fit : Fits v a w f V A T p z h k c)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    Phased (breaks a f T p z h c) 1 T (profile a f A T (2*p+h-a) c) :=
  Directional.Fits.phased fit hv.directional hw.directional

/-- **The extremal motion has at most seven phases.** -/
theorem Upper.exists_phased {U : ℝ} (hU : Upper U v a w f V A T)
    (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ g, BoundaryMotion U v a w f V A 1 T g ∧ ∃ S : Finset ℝ, S.card ≤ 6 ∧ Phased S 1 T g := by
  obtain ⟨p, z, h, k, c, fit, rfl⟩ := hU
  exact ⟨_, Fits.motion fit hv hw, _, breaks_card a f T p z h c, Fits.phased fit hv hw⟩

def Domain (v a w f A T : ℝ) : Prop :=
  |f-a| ≤ T ∧ (∫ t in (0)..T, H a f A 1 T t) ≤ w-v ∧
    w-v ≤ ∫ t in (0)..T, G a f A 1 T t

private lemma domain_iff : Domain v a w f A T ↔ Directional.Domain v a w f A A T := by
  unfold Domain Directional.Domain Directional.lowest Directional.highest H G
  simp only [one_mul]

/-- Velocity ends that can be joined in time `T` have a contact with no speed limit and no cruise. -/
theorem Domain.phases (ha : |a| ≤ A) (hf : |f| ≤ A) (dom : Domain v a w f A T) :
    ∃ p z h k, Phases a f A T p z h k 0 ∧ base v a + gain p h = base w f + gain z k :=
  Directional.Domain.phases (abs_le.mp ha) (abs_le.mp hf) (domain_iff.mp dom)

theorem Domain.upper (dom : Domain v a w f A T) (hv : Safe v a V A) (hw : Safe w (-f) V A) :
    ∃ U, Upper U v a w f V A T :=
  Directional.Domain.upper (domain_iff.mp dom) hv.directional hw.directional

end
end Trajectories.PositionJerkGeneral1D
