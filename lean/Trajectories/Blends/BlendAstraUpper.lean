/- Constructive upper bounds. Brake along AB, sweep at reduced endpoint
speed, accelerate along BC. No acceleration discontinuity at either join. -/
import Trajectories.Blends.BlendAstraJoin
import Trajectories.Blends.BlendAstraRate

noncomputable section
namespace Trajectories.BlendAstra
open MeasureTheory intervalIntegral Set

variable {c s V A J L M H T K r ω w : ℝ} {p : Path} {a : ℝ → ℝ}

def Via (V A J : ℝ) (P : Frame → Prop) (T : ℝ) (x y : Frame) : Prop :=
  ∃ p, Safe V A J T p ∧ frame p 0 = x ∧ frame p T = y ∧ ∀ t ∈ Icc 0 T, P (frame p t)

lemma Via.append {P : Frame → Prop} {x y z : Frame} (hj : 0 ≤ J)
    (l : Via V A J P H x y) (r : Via V A J P T y z) : Via V A J P (H+T) x z := by
  obtain ⟨p, hp, p0, pH, pl⟩ := l
  obtain ⟨q, hq, q0, qT, qr⟩ := r
  have m := pH.trans q0.symm
  refine ⟨_, join_safe hj hp hq m, (frame_left hp.time).trans p0, ?_, join_all m pl qr⟩
  rw [frame_right m (le_add_of_nonneg_right hq.time), add_sub_cancel_left, qT]

def ray (b s d v : ℝ) : Frame := ⟨b*d, s*d, b*v, s*v, 0, 0⟩

def straight (b s d v : ℝ) (a : ℝ → ℝ) : Path :=
  ⟨ramp (b*d) (b*v) b a, ramp (s*d) (s*v) s a⟩

lemma straight_frame (b s d v t : ℝ) (a : ℝ → ℝ) :
    frame (straight b s d v a) t =
    ⟨b * (ramp d v 1 a).x t, s * (ramp d v 1 a).x t, b * (v + prim a t),
      s * (v + prim a t), b * a t, s * a t⟩ := by
  simp only [frame, straight, ramp, Frame.mk.injEq]
  exact ⟨by ring, by ring, by ring, by ring, trivial, trivial⟩

lemma scaled_sq {b s x B : ℝ} (unit : b^2+s^2 = 1) (h : |x| ≤ B) :
    (b*x)^2 + (s*x)^2 ≤ B^2 := by
  linarith [congrArg (fun z => x^2*z) unit, sq_le_sq' (abs_le.mp h).1 (abs_le.mp h).2]

/-- A straight segment preserves the scalar limits and has zero angular numerator. -/
lemma straight_via {P : Frame → Prop} {b d v d' v' D : ℝ}
    (unit : b^2+s^2 = 1) (hs : 0 < s) (h : Pulse D A J H a)
    (endx : d + v*H + H*D/2 = d') (endv : v+D = v')
    (range : ∀ t ∈ Icc 0 H, (ramp d v 1 a).x t ∈ Icc w L)
    (pos : 0 < w) (speed : ∀ t ∈ Icc 0 H, |v + prim a t| ≤ V)
    (ok : ∀ x ∈ Icc w L, ∀ u ∈ Icc v v', ∀ z, P ⟨b*x, s*x, b*u, s*u, b*z, s*z⟩) :
    Via V A J P H (ray b s d v) (ray b s d' v') := by
  refine ⟨straight b s d v a, ⟨h.change.1, ramp_kin h .., ramp_kin h .., ?_, ?_, ?_, ?_⟩,
    ?_, ?_, ?_⟩
  · intro t ht
    simpa only [straight, ramp, mul_add] using scaled_sq unit (speed t ht)
  · exact fun t ht => scaled_sq unit (h.change.2.2.2.1 t ht)
  · intro u hu t ht
    simpa only [straight, ramp, mul_sub] using scaled_sq unit (h.change.2.2.2.2.1 u hu t ht)
  · intro t ht
    right
    change (frame (straight b s d v a) t).y ≠ 0
    rw [straight_frame]
    exact (mul_pos hs (pos.trans_le (range t ht).1)).ne'
  · simp [straight_frame, ramp, ray, prim_zero, h.change.2.1]
  · simp [straight_frame, ramp, ray, h.area, h.moment, endx, endv, h.change.2.2.1]
  · intro t ht
    rw [straight_frame]
    obtain ⟨lo, hi⟩ := h.bounds ht
    exact ok _ (range t ht) _ ⟨by linarith, by linarith⟩ _

def outer (V w l H : ℝ) := l + (V+w)*H/2

lemma inbound {P : Frame → Prop} {l : ℝ} (g : Angle c s) (hw : 0 ≤ w) (hl : 0 < l)
    (h : Pulse (V-w) A J H a)
    (ok : ∀ x ∈ Icc l (outer V w l H), ∀ u ∈ Icc (-V) (-w), ∀ z,
      P ⟨-c*x, s*x, -c*u, s*u, -c*z, s*z⟩) :
    Via V A J P H (ray (-c) s (outer V w l H) (-V)) (ray (-c) s l (-w)) := by
  let d := outer V w l H
  let q := ramp d (-V) 1 a
  have k : Kinematics H q := ramp_kin h ..
  have lo : (0 : ℝ) ∈ Icc 0 H := ⟨le_rfl, h.change.1⟩
  have hi : H ∈ Icc 0 H := ⟨h.change.1, le_rfl⟩
  have neg (t : ℝ) (ht : t ∈ Icc 0 H) : q.v t ≤ 0 := by
    simp only [q, ramp]; linarith [(h.bounds ht).2]
  have mono : AntitoneOn q.x (Icc 0 H) := by
    intro u hu t ht hut
    rw [← sub_nonneg, k.dx t ht u hu, integral_symm, ← intervalIntegral.integral_neg]
    exact integral_nonneg hut fun z hz =>
      neg_nonneg.mpr (neg z (Icc_subset_Icc hu.1 ht.2 hz))
  have start : q.x 0 = d := by simp [q, ramp, prim_zero]
  have finish : q.x H = l := by simp [q, ramp, h.moment, d, outer]; ring
  refine straight_via (by simpa using g.unit) g.hs h (by unfold outer; ring) (by ring)
    (fun t ht => ⟨finish.ge.trans (mono ht hi ht.2), (mono lo ht ht.1).trans start.le⟩) hl ?_ ok
  intro t ht
  obtain ⟨lb, ub⟩ := h.bounds ht
  rw [abs_le]; constructor <;> linarith

lemma outbound {P : Frame → Prop} {l : ℝ} (g : Angle c s) (hw : 0 ≤ w) (hl : 0 < l)
    (h : Pulse (V-w) A J H a)
    (ok : ∀ x ∈ Icc l (outer V w l H), ∀ u ∈ Icc w V, ∀ z, P ⟨c*x, s*x, c*u, s*u, c*z, s*z⟩) :
    Via V A J P H (ray c s l w) (ray c s (outer V w l H) V) := by
  let q := ramp l w 1 a
  have k : Kinematics H q := ramp_kin h ..
  have lo : (0 : ℝ) ∈ Icc 0 H := ⟨le_rfl, h.change.1⟩
  have hi : H ∈ Icc 0 H := ⟨h.change.1, le_rfl⟩
  have mono : MonotoneOn q.x (Icc 0 H) := by
    intro u hu t ht hut
    rw [← sub_nonneg, k.dx u hu t ht]
    refine integral_nonneg hut fun z hz => ?_
    simp only [q, ramp]
    linarith [(h.bounds (Icc_subset_Icc hu.1 ht.2 hz)).1]
  have start : q.x 0 = l := by simp [q, ramp, prim_zero]
  have finish : q.x H = outer V w l H := by simp [q, ramp, h.moment, outer]; ring
  refine straight_via g.unit g.hs h (by unfold outer; ring) (by ring)
    (fun t ht => ⟨start.ge.trans (mono lo ht ht.1), (mono ht hi ht.2).trans finish.le⟩) hl ?_ ok
  intro t ht
  obtain ⟨lb, ub⟩ := h.bounds ht
  rw [abs_le]; constructor <;> linarith

lemma Via.trip {P : Frame → Prop} (k : Via V A J P T (ray (-c) s L (-V)) (ray c s M V)) :
    ∃ p, Safe V A J T p ∧ Trip c s V L M T p ∧ ∀ t ∈ Icc 0 T, P (frame p t) := by
  obtain ⟨p, h, a, b, f⟩ := k
  simp only [frame, ray, Frame.mk.injEq] at a b
  refine ⟨p, h, ?_, f⟩
  constructor <;> linarith

lemma three_phase {P : Frame → Prop} {b z : ℝ → ℝ}
    (g : Angle c s) (hw : 0 < w) (hv : w ≤ V) (hj : 0 < J)
    (h : Pulse (2*(w*s)) A J T a) (l : Pulse (V-w) A J H b) (r : Pulse (V-w) A J K z)
    (left : ∀ x ∈ Icc (w*T/2) (outer V w (w*T/2) H), ∀ u ∈ Icc (-V) (-w), ∀ y,
      P ⟨-c*x, s*x, -c*u, s*u, -c*y, s*y⟩)
    (mid : ∀ t ∈ Icc 0 T, P (frame (sweep c s w T a) t))
    (right : ∀ x ∈ Icc (w*T/2) (outer V w (w*T/2) K), ∀ u ∈ Icc w V, ∀ y,
      P ⟨c*x, s*x, c*u, s*u, c*y, s*y⟩) :
    Via V A J P (H+T+K) (ray (-c) s (outer V w (w*T/2) H) (-V))
      (ray c s (outer V w (w*T/2) K) V) := by
  have ht : 0 < T := by
    rcases h.change.1.eq_or_lt with e | e
    · have k := h.area
      rw [← e, prim_zero] at k
      nlinarith [mul_pos hw g.hs]
    exact e
  have hl : 0 < w*T/2 := by positivity
  refine ((inbound g hw.le hl l left).append hj.le ?_).append hj.le (outbound g hw.le hl r right)
  have safe := sweep_safe g hw h
  refine ⟨_, { safe with speed := fun t ht' =>
    (safe.speed t ht').trans (pow_le_pow_left₀ hw.le hv 2) }, ?_, ?_, mid⟩
  · simp [frame, ray, sweep, ramp, prim_zero, h.change.2.1]
    repeat' first | constructor | ring
  · simp [frame, ray, sweep, ramp, h.area, h.moment, h.change.2.2.1]
    repeat' first | constructor | ring

/-- Scale the symmetric acceleration envelope to fill a specified time. -/
theorem pulse_at {D : ℝ} (hd : 0 < D) (ha : 0 < A) (hj : 0 < J)
    (fit : Jerk1D.tStar D A J ≤ H) : ∃ a, Pulse D A J H a := by
  obtain ⟨u, hu⟩ := Position1D.exists_moves_of_tStar_le hd.le ha hj fit
  let f := Position1D.profile A J H
  have cont : Continuous f := Position1D.profile_continuous ..
  have low : D ≤ prim f H := by
    rw [← hu.2.2.2.2.2]
    refine integral_mono_on hu.1 (hu.integrable hj.le le_rfl hu.1 le_rfl)
      (cont.intervalIntegrable ..) ?_
    intro t ht
    obtain ⟨b, e, r⟩ := hu.le_bounds ht
    exact le_min b (le_min e r)
  let k := D / prim f H
  have pos := hd.trans_le low
  have kp : 0 < k := div_pos hd pos
  have kb : k ≤ 1 := (div_le_one pos).mpr low
  have nn (t : ℝ) (ht : t ∈ Icc 0 H) : 0 ≤ f t :=
    le_min ha.le (le_min (mul_nonneg hj.le ht.1) (mul_nonneg hj.le (sub_nonneg.mpr ht.2)))
  have small (x : ℝ) : |k*x| ≤ |x| := by
    rw [abs_mul, abs_of_pos kp]
    exact mul_le_of_le_one_left (abs_nonneg _) kb
  refine ⟨fun t => k*f t, ⟨hu.1, ?_, ?_, ?_, ?_, ?_⟩,
    continuous_const.mul cont, ?_, ?_⟩
  · have z := nn 0 ⟨le_rfl, hu.1⟩
    have b : f 0 ≤ J*0 := (min_le_right _ _).trans (min_le_left _ _)
    simp only [show f 0 = 0 by linarith, mul_zero]
  · have z := nn H ⟨hu.1, le_rfl⟩
    have b : f H ≤ J*(H-H) := (min_le_right _ _).trans (min_le_right _ _)
    simp only [show f H = 0 by linarith, mul_zero]
  · intro t ht
    refine (small _).trans ?_
    rw [abs_of_nonneg (nn t ht)]
    exact min_le_left _ _
  · intro t _ u _
    rw [← mul_sub]
    exact (small _).trans (Position1D.abs_profile_sub hj.le t u)
  · rw [intervalIntegral.integral_const_mul]
    exact div_mul_cancel₀ _ pos.ne'
  · intro t
    simp only [f, Position1D.profile, sub_sub_cancel, min_comm]
  · intro t ht
    exact mul_pos kp (lt_min ha (lt_min (mul_pos hj ht.1) (mul_pos hj (sub_pos.mpr ht.2))))

def flank (V w l L : ℝ) := 2*(L-l)/(V+w)

lemma flank_fit (hv : 0 < V) (hw : 0 < w) {l : ℝ} :
    outer V w l (flank V w l L) = L := by
  unfold outer flank
  field_simp
  ring

/-- An explicit feasible time for arbitrarily small disks, provided the
two straight legs are long enough for the prescribed reduction to w. -/
theorem disk_upper (g : Angle c s) (hw : 0 < w) (hv : w < V) (ha : 0 < A) (hj : 0 < J)
    (fit : leg s w A J ≤ r)
    (hl : Jerk1D.tStar (V-w) A J ≤ flank V w (leg s w A J) L)
    (hr : Jerk1D.tStar (V-w) A J ≤ flank V w (leg s w A J) M) :
    flank V w (leg s w A J) L + duration s w A J + flank V w (leg s w A J) M ∈
      times c s V A J L M (Disk c s L M r) := by
  have h := optimal_pulse (show 0 ≤ 2*(w*s) by have := g.hs; positivity) ha hj
  obtain ⟨_, l⟩ := pulse_at (sub_pos.mpr hv) ha hj hl
  obtain ⟨_, k⟩ := pulse_at (sub_pos.mpr hv) ha hj hr
  let P (z : Frame) := z.x^2+z.y^2 ≤ r^2 ∨
    (∃ d ∈ Icc 0 L, z.x = -d*c ∧ z.y = d*s) ∨ (∃ d ∈ Icc 0 M, z.x = d*c ∧ z.y = d*s)
  have hp := hw.trans hv
  have mid : ∀ t ∈ Icc 0 (duration s w A J),
      P (frame (sweep c s w (duration s w A J)
        (Position1D.profile A J (duration s w A J))) t) := by
    intro t ht
    have z := sweep_disk g hw h fit t ht
    rcases z with z | ⟨d, hd, x, y⟩ | ⟨d, hd, x, y⟩
    · exact Or.inl z
    all_goals
      left
      simp only [frame, duration, x, y]
      linarith [congrArg (fun b => d^2*b) g.unit, pow_le_pow_left₀ hd.1 (hd.2.trans fit) 2]
  have ht := h.change.1
  have inn : 0 ≤ leg s w A J := div_nonneg (mul_nonneg hw.le ht) (by norm_num)
  have via := three_phase g hw hv.le hj h l k (P := P)
    (fun x hx _ _ _ => Or.inr (Or.inl ⟨x, ⟨inn.trans hx.1,
      hx.2.trans (flank_fit hp hw).le⟩, by dsimp; ring, by dsimp; ring⟩)) mid
    (fun x hx _ _ _ => Or.inr (Or.inr ⟨x, ⟨inn.trans hx.1,
      hx.2.trans (flank_fit hp hw).le⟩, by dsimp; ring, by dsimp; ring⟩))
  have zl := flank_fit (L := L) (l := leg s w A J) hp hw
  have zr := flank_fit (L := M) (l := leg s w A J) hp hw
  unfold leg duration at zl zr
  unfold leg duration at via
  rw [zl, zr] at via
  exact via.trip

/-- Lift any symmetric central pulse with a verified Cartesian angular
bound to a three-phase trip with a continuous tool heading. -/
lemma rate_from_pulse {θ : ℝ} (g : Turn θ c s) (hw : 0 < w) (hv : w < V)
    (ha : 0 < A) (hj : 0 < J) (hω : 0 ≤ ω)
    (pulse : Pulse (2*(w*s)) A J T a) (cross : CrossBound ω T (sweep c s w T a))
    (hl : Jerk1D.tStar (V-w) A J ≤ flank V w (w*T/2) L)
    (hr : Jerk1D.tStar (V-w) A J ≤ flank V w (w*T/2) M) :
    let τ := flank V w (w*T/2) L + T + flank V w (w*T/2) M
    ∃ p, Safe V A J τ p ∧ Trip c s V L M τ p ∧ Rate θ ω τ p ∧ ∀ t ∈ Icc 0 τ, 0 < p.x.v t := by
  obtain ⟨_, l⟩ := pulse_at (sub_pos.mpr hv) ha hj hl
  obtain ⟨_, k⟩ := pulse_at (sub_pos.mpr hv) ha hj hr
  let P (z : Frame) := |z.vx*z.ay-z.vy*z.ax| ≤ ω*(z.vx^2+z.vy^2) ∧ 0 < z.vx
  have ok (b d u y : ℝ) (pos : 0 < b*u) : P ⟨b*d, s*d, b*u, s*u, b*y, s*y⟩ := by
    refine ⟨?_, pos⟩
    simp only [show b*u*(s*y)-s*u*(b*y) = 0 by ring, abs_zero]
    positivity
  have via := three_phase g.toAngle hw hv.le hj pulse l k (P := P)
    (fun x _ u hu y => ok _ x u y
      (mul_pos_of_neg_of_neg (neg_neg_of_pos g.hc) (hu.2.trans_lt (neg_neg_of_pos hw))))
    (fun z hz => ⟨cross z hz, by
      simpa [frame, sweep, ramp] using mul_pos hw g.hc⟩)
    (fun x _ u hu y => ok _ x u y (mul_pos g.hc (hw.trans_le hu.1)))
  rw [flank_fit (hw.trans hv) hw, flank_fit (hw.trans hv) hw] at via
  obtain ⟨p, safe, trip, prop⟩ := via.trip
  exact ⟨p, safe, trip, rate_of_forward g (hw.trans hv) safe trip
    (fun t ht => (prop t ht).1) (fun t ht => (prop t ht).2), fun t ht => (prop t ht).2⟩

/-- Use the full acceleration budget outside and a smaller cap inside. -/
theorem rate_upper {θ B : ℝ} (g : Turn θ c s) (hw : 0 < w) (hv : w < V)
    (hb : 0 < B) (ha : B ≤ A) (hj : 0 < J) (hω : 0 ≤ ω) (fit : B ≤ ω*(w*c))
    (ht : duration s w B J ≤ T)
    (hl : Jerk1D.tStar (V-w) A J ≤ flank V w (w*T/2) L)
    (hr : Jerk1D.tStar (V-w) A J ≤ flank V w (w*T/2) M) :
    let τ := flank V w (w*T/2) L + T + flank V w (w*T/2) M
    ∃ p, Safe V A J τ p ∧ Trip c s V L M τ p ∧ Rate θ ω τ p ∧ ∀ t ∈ Icc 0 τ, 0 < p.x.v t := by
  obtain ⟨a, h⟩ := pulse_at (show 0 < 2*(w*s) by have := g.hs; positivity) hb hj ht
  obtain ⟨hT, h0, h1, acc, jerk, area⟩ := h.change
  have pulse : Pulse (2*(w*s)) A J T a :=
    ⟨⟨hT, h0, h1, fun z hz => (acc z hz).trans ha, jerk, area⟩, h.cont, h.symm, h.pos⟩
  exact rate_from_pulse g hw hv (hb.trans_le ha) hj hω pulse (sweep_cross g.toAngle hw h hω fit) hl hr

end Trajectories.BlendAstra
